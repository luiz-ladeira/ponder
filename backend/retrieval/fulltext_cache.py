"""Full-text articles held in memory for one login session, and nowhere else.

Nothing here touches a database or a file, so no backup, copy or export can
hold article text and a restart empties it. A purge means dropping every
reference; Python gives no stronger guarantee than that.

A workspace belongs to one login session (found by the session digest, never
by user id), so two sessions of one user have two workspaces and text is never
shared between users. Auth-disabled mode uses the fixed key ``local``.

Limits: a cap per session, per user and for the process; an absolute maximum
age (8 h) and an idle limit (60 min). A write that would break a cap is
refused and the job carries on from its own copy. Nothing is evicted, so one
user's writes can never remove another user's entries.

``close_session`` and ``revoke_user_sessions`` in the store are the only code
that ends a session; they call ``end_sessions`` / ``purge_user`` through
``store.on_session_ended`` (wired in ``backend/api/app.py``).
"""
from __future__ import annotations

import logging
import os
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

from backend.retrieval.licence import ALLOWED_FOR_FULLTEXT, Licence
from backend.store.digest import jats_digest

log = logging.getLogger(__name__)

MAX_AGE_SECONDS = 8 * 3600
IDLE_SECONDS = 60 * 60
_MB = 1024 * 1024


def _env_mb(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, "")) * _MB
    except ValueError:
        return default * _MB


@dataclass
class _Entry:
    xml: str
    licence: Licence
    licence_url: str | None
    source: str | None
    fetched_at: float
    size: int


class Workspace:
    """One session's articles. Obtained from ``FulltextCache.workspace``."""

    def __init__(self, cache: FulltextCache, key: str, user_id: str) -> None:
        self._cache = cache
        self.key = key
        self.user_id = user_id
        self.created = self.last_access = cache._clock()
        self.closed = False
        self.size = 0
        self._entries: dict[tuple[str, str], _Entry] = {}

    def _usable(self) -> bool:
        """Open and within its limits. Called with the cache lock held.

        A job keeps the ``Workspace`` it was given, so the 8 h and idle limits
        are enforced here as well as by the sweep: an expired workspace purges
        itself and refuses the call.
        """
        if self.closed:
            return False
        if self._cache._expired(self):
            self._cache._purge(self.key, self)
            return False
        return True

    def licence(self, pmcid: str) -> Licence:
        """The licence the newest cached body of ``pmcid`` states (UNKNOWN if none)."""
        with self._cache._lock:
            revs = [e for (p, _), e in self._entries.items() if p == pmcid]
            if not revs or not self._usable():
                return Licence.UNKNOWN
            return max(revs, key=lambda e: e.fetched_at).licence

    def source(self, pmcid: str) -> str | None:
        """The source label of the newest cached body of ``pmcid`` (None if none)."""
        with self._cache._lock:
            revs = [e for (p, _), e in self._entries.items() if p == pmcid]
            if not revs or not self._usable():
                return None
            return max(revs, key=lambda e: e.fetched_at).source

    def get(self, pmcid: str, sha: str | None = None) -> str | None:
        """The cached body: the newest revision, or the one named by ``sha``."""
        with self._cache._lock:
            if not self._usable():
                return None
            self.last_access = self._cache._clock()
            if sha:
                hit = self._entries.get((pmcid, sha))
                return hit.xml if hit else None
            revs = [e for (p, _), e in self._entries.items() if p == pmcid]
            return max(revs, key=lambda e: e.fetched_at).xml if revs else None

    def put(self, pmcid: str, xml: str, licence: Licence, *,
            licence_url: str | None = None, source: str | None = None) -> str | None:
        """Store one body and return its digest, or None when the budget is full
        or the workspace is closed. A licence off the allow list raises."""
        if licence not in ALLOWED_FOR_FULLTEXT:
            raise ValueError(f"licence {licence} may not be cached")
        sha = jats_digest(xml)
        size = sys.getsizeof(xml)
        cache = self._cache
        with cache._lock:
            if not self._usable():
                return None
            if (pmcid, sha) in self._entries:
                return sha
            if (self.size + size > cache.session_cap
                    or cache._user_bytes(self.user_id) + size > cache.user_cap
                    or cache._total_bytes() + size > cache.process_cap):
                log.info("full-text cache full: %s not cached", pmcid)
                return None
            self._entries[(pmcid, sha)] = _Entry(
                xml, licence, licence_url, source, cache._clock(), size)
            self.size += size
            self.last_access = cache._clock()
        return sha

    def _clear(self) -> None:
        """Empty in place (a running job holds this object) and refuse writes."""
        self.closed = True
        self._entries.clear()
        self.size = 0


class FulltextCache:
    def __init__(self, *, session_cap: int | None = None, user_cap: int | None = None,
                 process_cap: int | None = None, max_age: float = MAX_AGE_SECONDS,
                 idle: float = IDLE_SECONDS,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self.session_cap = session_cap or _env_mb("PONDER_FULLTEXT_SESSION_MB", 128)
        self.user_cap = user_cap or _env_mb("PONDER_FULLTEXT_USER_MB", 256)
        self.process_cap = process_cap or _env_mb("PONDER_FULLTEXT_PROCESS_MB", 512)
        self.max_age = max_age
        self.idle = idle
        self._clock = clock
        self._lock = threading.RLock()
        self._spaces: dict[str, Workspace] = {}
        #: Wall-clock time of the last completed sweep, for a health display.
        self.last_sweep: float | None = None

    def workspace(self, key: str, user_id: str) -> Workspace:
        """The session's workspace, created on first use. One that has outlived
        its limits is purged and replaced."""
        with self._lock:
            ws = self._spaces.get(key)
            if ws is not None and ws.user_id != user_id:
                # A session digest belongs to one user. Never hand its text to
                # anybody else, and never destroy it on their say-so.
                raise PermissionError("full-text workspace belongs to another user")
            if ws is not None and not self._expired(ws):
                return ws
            if ws is not None:
                self._purge(key, ws)
            ws = self._spaces[key] = Workspace(self, key, user_id)
            return ws

    def end_sessions(self, keys) -> None:
        with self._lock:
            for key in keys:
                self._purge(key)

    def purge_user(self, user_id: str) -> None:
        with self._lock:
            for key in [k for k, w in self._spaces.items() if w.user_id == user_id]:
                self._purge(key)

    def sweep(self, is_live: Callable[[str], bool]) -> int:
        """Purge every workspace whose session is gone, idle or too old.

        ``is_live`` may query the database, so it runs outside the lock: take
        the keys, ask about them, then purge the dead ones under the lock."""
        with self._lock:
            keys = list(self._spaces)
        dead = {k for k in keys if not is_live(k)}
        with self._lock:
            gone = [k for k, w in self._spaces.items() if k in dead or self._expired(w)]
            for key in gone:
                self._purge(key)
            self.last_sweep = time.time()
            return len(gone)

    def _expired(self, ws: Workspace) -> bool:
        now = self._clock()
        return now - ws.created > self.max_age or now - ws.last_access > self.idle

    def _purge(self, key: str, only: Workspace | None = None) -> None:
        """Drop one workspace. With ``only``, drop it only if it is still the one
        registered under ``key``: a job holding an old object must not purge
        the fresh workspace that replaced it."""
        ws = self._spaces.get(key)
        if ws is None or (only is not None and ws is not only):
            if only is not None:
                only._clear()
            return
        del self._spaces[key]
        ws._clear()

    def _user_bytes(self, user_id: str) -> int:
        return sum(w.size for w in self._spaces.values() if w.user_id == user_id)

    def _total_bytes(self) -> int:
        return sum(w.size for w in self._spaces.values())


#: The process-wide cache. One worker only: a purge here cannot empty another
#: process's memory.
CACHE = FulltextCache()

LOCAL_KEY = "local"

#: Set by ``backend/api/app.py``: is this session digest still live? Until it
#: is set every digest counts as live.
_is_live: Callable[[str], bool] | None = None


def set_liveness(is_live: Callable[[str], bool]) -> None:
    global _is_live
    _is_live = is_live


def workspace_for(session_digest: str | None, user_id: str | None) -> Workspace | None:
    """The workspace for a job stamped with a session digest, or None when the
    job has no session or a dead one (it then fetches without caching)."""
    if not session_digest:
        return None
    if _is_live is not None and not _is_live(session_digest):
        return None
    try:
        return CACHE.workspace(session_digest, user_id or "")
    except PermissionError:
        log.error("full-text workspace refused: session digest held by another user")
        return None


async def sweeper(is_live: Callable[[str], bool], interval: float = 300.0) -> None:
    """Run ``CACHE.sweep`` every ``interval`` seconds, logging and surviving errors."""
    import asyncio
    while True:
        await asyncio.sleep(interval)
        try:
            await asyncio.to_thread(CACHE.sweep, is_live)
        except Exception:    # noqa: BLE001 - the sweeper must not die
            log.exception("full-text cache sweep failed")
