"""The secrets store: saved per-user provider keys, kept out of the database files.

Database separation, rollout step 3 (docs/roadmap/PLAN_database_separation.md,
"Secrets store"). A saved key used to sit in ``users.api_key_encrypted``, so a
copy of the users file, a backup of it or a release export taken from it carried
every user's wrapped key. It now lives in one small file of its own, backed up
and permissioned separately from the DuckDB files, holding ``{user_id: blob}``.

The blob is the existing v2 envelope, ``acc.encrypt_secret(plain, aad=user_id)``,
under the external key-encryption key. Nothing about the cryptography changed:
this module stores and returns opaque strings and never decrypts, so a blob
copied under another user's id still fails authentication where it is read
(``acc.decrypt_key(blob, aad=user_id)``).

Where it lives: beside the primary database file, named ``<file name>.secrets``
(``assessments.duckdb.secrets``), so a backup or restored copy of the database
under another name never shares the live secrets file.
In production the database is under the data volume, so so is this file; in a
test the temp directory that holds the database holds it too.

File: JSON, ``{"version": 1, "entries": {user_id: blob}}``. A MISSING file is an
empty store. An empty or unparseable file is an ERROR, never an empty store:
reading it as empty would let the next save write a file holding one key and
silently drop every other user's.

Writes: take the lock, re-read the file, change it, write a temporary file in
the same directory (created 0600), flush, fsync, rename over the old one, fsync
the directory. A crash leaves the old file or the new one, never a mixture. The
lock is an ``flock`` on a sidecar ``<file>.lock`` (across processes) plus a
process-wide re-entrant lock per path (across threads), and the re-read inside
the lock is what stops two writers from losing each other's update.

Values are never logged; error messages name the file, never an entry.
"""
from __future__ import annotations

import json
import logging
import os
import tempfile
import threading
from typing import Callable

try:                                    # POSIX. The production target is Linux.
    import fcntl
except ImportError:                     # pragma: no cover - Windows development
    fcntl = None                        # type: ignore[assignment]

log = logging.getLogger("ponder.secrets_store")

SUFFIX = ".secrets"
_VERSION = 1


class SecretsStoreError(RuntimeError):
    """The secrets file exists but cannot be trusted. Never carries a value."""


def secrets_path_for(primary_db_path: str | None) -> str | None:
    """``<dir>/<file name>.secrets`` for a database path; None for ``:memory:``."""
    if not primary_db_path or primary_db_path == ":memory:":
        return None
    directory, name = os.path.split(os.path.abspath(primary_db_path))
    # The FULL file name, not the stem: a pre-migration copy
    # (``assessments.duckdb.pre-migration-v1-<ts>``) must find its own
    # ``<copy>.secrets`` (which is what the backup writes), never the live file.
    return os.path.join(directory, name + SUFFIX)


# One re-entrant lock per absolute path, shared by every SecretsStore on it.
_THREAD_LOCKS: dict[str, threading.RLock] = {}
_THREAD_LOCKS_GUARD = threading.Lock()


def _thread_lock(path: str) -> threading.RLock:
    with _THREAD_LOCKS_GUARD:
        return _THREAD_LOCKS.setdefault(path, threading.RLock())


# Small module-level steps, so a test can make exactly one of them fail.
def _write_temp(directory: str, payload: bytes) -> str:
    """Write ``payload`` to a new 0600 file in ``directory``, durably."""
    fd, tmp = tempfile.mkstemp(prefix=".secrets-", suffix=".tmp", dir=directory)
    try:
        try:
            os.fchmod(fd, 0o600)
        except (AttributeError, OSError):           # pragma: no cover - Windows
            pass
        with os.fdopen(fd, "wb") as fh:
            fh.write(payload)
            fh.flush()
            _fsync(fh.fileno())
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return tmp


def _fsync(fd: int) -> None:
    os.fsync(fd)


def _replace(src: str, dst: str) -> None:
    os.replace(src, dst)


def _fsync_dir(directory: str) -> None:
    try:
        fd = os.open(directory, os.O_RDONLY)
    except OSError:                                 # pragma: no cover - Windows
        return
    try:
        _fsync(fd)
    except OSError:                                 # pragma: no cover
        pass
    finally:
        os.close(fd)


class SecretsStore:
    """``{user_id: ciphertext}``, in a file (or in memory when ``path`` is None)."""

    def __init__(self, path: str | None) -> None:
        self.path = os.path.abspath(path) if path else None
        self._mem: dict[str, str] = {}
        self._mem_lock = threading.RLock()

    # ── reading ──────────────────────────────────────────────────────────────

    def _read(self) -> dict[str, str]:
        if self.path is None:
            return dict(self._mem)
        try:
            with open(self.path, "rb") as fh:
                raw = fh.read()
        except FileNotFoundError:
            return {}
        try:
            doc = json.loads(raw.decode("utf-8"))
            entries = doc["entries"]
            if not isinstance(entries, dict) or doc.get("version") != _VERSION:
                raise ValueError("unexpected shape")
            return {str(k): str(v) for k, v in entries.items()}
        except Exception as exc:    # noqa: BLE001 - one answer, no content
            raise SecretsStoreError(
                f"{self.path} exists but is empty or unreadable. It was NOT "
                f"treated as an empty store, because the next save would then "
                f"drop every saved key. Restore it from the backup taken with "
                f"the database set.") from exc

    def items(self) -> dict[str, str]:
        return self._read()

    def get(self, user_id: str) -> str | None:
        return self._read().get(user_id)

    def has(self, user_id: str) -> bool:
        return user_id in self._read()

    # ── writing ──────────────────────────────────────────────────────────────

    def update(self, fn: Callable[[dict[str, str]], object]) -> bool:
        """Read-modify-write under the locks. ``fn`` mutates the dict it is
        given; the file is rewritten only if the result differs. Returns
        whether it was."""
        if self.path is None:
            with self._mem_lock:
                before = dict(self._mem)
                fn(self._mem)
                return before != self._mem
        directory = os.path.dirname(self.path)
        os.makedirs(directory, exist_ok=True)
        with _thread_lock(self.path):
            lock_fd = self._lock_file()
            try:
                current = self._read()
                updated = dict(current)
                fn(updated)
                if updated == current:
                    return False
                payload = json.dumps(
                    {"version": _VERSION, "entries": updated},
                    sort_keys=True).encode("utf-8")
                tmp = _write_temp(directory, payload)
                try:
                    _replace(tmp, self.path)
                except BaseException:
                    try:
                        os.unlink(tmp)
                    except OSError:
                        pass
                    raise
                _fsync_dir(directory)
                return True
            finally:
                self._unlock_file(lock_fd)

    def _lock_file(self):
        if fcntl is None:                           # pragma: no cover
            return None
        fd = os.open(self.path + ".lock", os.O_RDWR | os.O_CREAT, 0o600)
        try:
            os.fchmod(fd, 0o600)
            fcntl.flock(fd, fcntl.LOCK_EX)
        except BaseException:
            os.close(fd)
            raise
        return fd

    @staticmethod
    def _unlock_file(fd) -> None:
        if fd is None:                              # pragma: no cover
            return
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)

    def set(self, user_id: str, blob: str) -> None:
        if not user_id or not blob:
            raise ValueError("a secrets entry needs a user id and a value")
        self.update(lambda d: d.__setitem__(user_id, blob))

    def delete(self, user_id: str) -> bool:
        """Remove an entry. True if there was one. A missing file is fine."""
        hit = []

        def _drop(d: dict[str, str]) -> None:
            if user_id in d:
                hit.append(True)
                del d[user_id]
        self.update(_drop)
        return bool(hit)

    def replace_all(self, mapping: dict[str, str]) -> None:
        def _swap(d: dict[str, str]) -> None:
            d.clear()
            d.update(mapping)
        self.update(_swap)

    def add_missing(self, entries: dict[str, str]) -> None:
        """Add entries that are not there yet; an existing entry always wins,
        because it is the newer write. One atomic file write."""
        def _add(d: dict[str, str]) -> None:
            for k, v in entries.items():
                d.setdefault(k, v)
        self.update(_add)


def copy_beside(store: SecretsStore, dst: str) -> str | None:
    """Copy the secrets file to ``dst`` at mode 0600, for the pre-migration
    set. None when there is no file to copy."""
    if store.path is None or not os.path.exists(store.path):
        return None
    import shutil
    shutil.copyfile(store.path, dst)
    os.chmod(dst, 0o600)
    return dst
