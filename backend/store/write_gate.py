"""The store-level write gate (database separation, rollout step 4).

A backup of a three-file set has to be taken while nothing is writing: a
``CHECKPOINT`` issued while another cursor holds an uncommitted transaction
returns without error and simply leaves that transaction out (verified on
duckdb 2.0.0), so the three files could be copied at three different logical
moments. The gate is how the backup waits for writers and keeps new ones out.

It is a writer-preference reader/writer lock:

* every WRITING statement (and every explicit transaction, from ``begin()`` to
  ``commit()``/``rollback()``) holds the SHARED side while it runs;
* ``WriteGate.exclusive()`` waits for the shared holders to finish, blocks new
  ones and holds the EXCLUSIVE side, with a timeout that raises ``BackupBusy``
  rather than hanging a server.

``GatedCursor`` is the thin proxy the store hands out in place of the raw
cursor, so the roughly 400 ``store.conn.execute(...)`` call sites are not
edited. It classifies the SQL by its first keyword; everything that is not
clearly a read counts as a write, so a misclassification can only make a read
wait, never let a write through. All other attributes (``fetchall``, ``df``,
``description``...) pass straight through to the cursor.

A thread that already holds the shared side (inside ``begin()``) is let through
without waiting even while a backup is queued, otherwise a transaction that
issues a second statement would deadlock against the very backup waiting for
it.
"""
from __future__ import annotations

import contextlib
import re
import threading
import time
from functools import lru_cache


class BackupBusy(RuntimeError):
    """The write gate could not be taken in time: a writer is still running
    (or a transaction was left open). Nothing was copied."""


class WriteGate:
    def __init__(self) -> None:
        self._cond = threading.Condition()
        self._shared = 0
        self._exclusive = False
        self._waiting = 0
        self._local = threading.local()

    # ── the shared (writer) side ─────────────────────────────────────────────
    def _depth(self) -> int:
        return getattr(self._local, "depth", 0)

    def acquire_shared(self) -> None:
        if self._depth() > 0:                 # re-entrant: never wait on ourselves
            self._local.depth += 1
            return
        with self._cond:
            while self._exclusive or self._waiting:
                self._cond.wait()
            self._shared += 1
        self._local.depth = 1

    def release_shared(self) -> None:
        depth = self._depth()
        if depth <= 0:
            return
        self._local.depth = depth - 1
        if depth == 1:
            with self._cond:
                self._shared -= 1
                self._cond.notify_all()

    @contextlib.contextmanager
    def shared(self):
        self.acquire_shared()
        try:
            yield
        finally:
            self.release_shared()

    # ── the exclusive (backup) side ──────────────────────────────────────────
    @contextlib.contextmanager
    def exclusive(self, timeout: float = 60.0):
        if self._depth() > 0:
            raise BackupBusy("this thread holds an open transaction; commit "
                             "or roll it back before taking a backup")
        deadline = time.monotonic() + timeout
        with self._cond:
            self._waiting += 1
            try:
                while self._shared or self._exclusive:
                    left = deadline - time.monotonic()
                    if left <= 0:
                        raise BackupBusy(
                            f"{self._shared} writer(s) or open transaction(s) "
                            f"did not finish within {timeout:g} s; nothing was "
                            "copied. Try again when the installation is quiet.")
                    self._cond.wait(left)
                self._exclusive = True
            finally:
                self._waiting -= 1
        try:
            yield
        finally:
            with self._cond:
                self._exclusive = False
                self._cond.notify_all()

    @property
    def writers(self) -> int:
        return self._shared


_READ_FIRST = frozenset({
    "select", "show", "describe", "explain", "pragma", "set", "checkpoint",
    "values", "from", "summarize", "table"})
_WRITE_WORD = re.compile(
    r"\b(insert|update|delete|create|drop|alter|copy|merge|truncate|nextval|"
    r"attach|detach|import|export|vacuum|call|load|install)\b", re.I)
_COMMENT = re.compile(r"^(?:\s+|--[^\n]*\n?|/\*.*?\*/)+", re.S)


@lru_cache(maxsize=4096)
def is_write(sql: str) -> bool:
    """True unless ``sql`` is clearly a read. Conservative by design."""
    text = _COMMENT.sub("", sql).lstrip("( \t\r\n")
    word = re.match(r"[A-Za-z]+", text)
    first = word.group(0).lower() if word else ""
    if first == "with":
        return bool(_WRITE_WORD.search(text))
    if first in _READ_FIRST:
        # PRAGMA with an assignment and a SELECT calling nextval() write.
        return bool(first in ("select", "from", "table", "values")
                    and re.search(r"\bnextval\b", text, re.I)
                    ) or (first == "pragma" and "=" in text)
    return True


class GatedCursor:
    """A cursor that takes the gate's shared side around a writing statement."""
    __slots__ = ("_cur", "_gate")

    def __init__(self, cur, gate: WriteGate) -> None:
        object.__setattr__(self, "_cur", cur)
        object.__setattr__(self, "_gate", gate)

    def execute(self, query, *args, **kwargs):
        if isinstance(query, str) and not is_write(query):
            self._cur.execute(query, *args, **kwargs)
        else:
            with self._gate.shared():
                self._cur.execute(query, *args, **kwargs)
        return self

    def executemany(self, query, *args, **kwargs):
        with self._gate.shared():
            self._cur.executemany(query, *args, **kwargs)
        return self

    def begin(self):
        self._gate.acquire_shared()
        try:
            self._cur.begin()
        except BaseException:
            self._gate.release_shared()
            raise
        return self

    def commit(self):
        try:
            return self._cur.commit()
        finally:
            self._gate.release_shared()

    def rollback(self):
        try:
            return self._cur.rollback()
        finally:
            self._gate.release_shared()

    def __getattr__(self, name):
        return getattr(self._cur, name)

    def __iter__(self):
        return iter(self._cur)
