"""The backup history and the 90-day retention.

``<backups dir>/history.jsonl`` is an append-only record, one JSON line per
event: a backup (ok or failed), a prune, a zip download, a KEK download and a
failed re-authentication. It sits BESIDE the backup directories, never inside
one and never in a restorable set, and holds only ``actor_id`` (no name, no
e-mail): it lives outside the database, so an erasure cannot reach it. Names
are resolved when the history is shown.

``take_backup`` is the one place a backup is made on behalf of an admin: take it,
verify it, prune what is older than ``BACKUP_RETENTION_DAYS``, record the
outcome. A failure is recorded first and then re-raised.
"""
from __future__ import annotations

import json
import logging
import os
import re
import shutil
from datetime import datetime, timedelta, timezone

from backend.store import backup_set as bs

log = logging.getLogger(__name__)

BACKUP_RETENTION_DAYS = 90
HISTORY = "history.jsonl"
EVENTS = ("backup", "backup_failed", "prune", "download", "kek_download",
          "reauth_failed")


def record(dest: str | None, event: str, actor_id: str | None = None,
           backup: str | None = None, detail: str | None = None) -> None:
    """Append one event (fsynced, mode 0600). Raises on an I/O error: callers
    that must not lose the audit trail (downloads) let it refuse the action."""
    if not dest:
        return
    assert event in EVENTS, event
    os.makedirs(dest, mode=0o700, exist_ok=True)
    line = json.dumps({"at": datetime.now(timezone.utc).isoformat(), "event": event,
                       "actor_id": actor_id, "backup": backup, "detail": detail})
    fd = os.open(os.path.join(dest, HISTORY),
                 os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    try:
        os.write(fd, (line + "\n").encode("utf-8"))
        os.fsync(fd)
    finally:
        os.close(fd)


def read(dest: str | None) -> list[dict]:
    """Every event, oldest first. Unreadable lines are skipped."""
    out: list[dict] = []
    if not dest:
        return out
    try:
        fh = open(os.path.join(dest, HISTORY), encoding="utf-8")
    except OSError:
        return out
    with fh:
        for raw in fh:
            try:
                row = json.loads(raw)
            except ValueError:
                continue
            if isinstance(row, dict) and row.get("event") in EVENTS and row.get("at"):
                out.append(row)
    return out


def last_attempt(events: list[dict], newest_backup_at: datetime | None = None
                 ) -> dict | None:
    """The newest backup attempt (ok or failed) from ``read``'s output. A backup
    directory newer than the last recorded attempt (its record was lost) counts
    as an ok attempt, so it does not hide behind an older failure."""
    row = next((r for r in reversed(events)
                if r["event"] in ("backup", "backup_failed")), None)
    if newest_backup_at is not None:
        try:
            at = datetime.fromisoformat(row["at"]) if row else None
        except ValueError:
            at = None
        if at is None or newest_backup_at > at:
            return {"at": newest_backup_at.isoformat(), "event": "backup",
                    "actor_id": None, "backup": None, "detail": None}
    return row


_BACKUP_NAME = re.compile(r"^[a-z0-9_]+-\d{8}T\d{6}Z(-\d+)?$")


def _remove(dest: str, name: str) -> None:
    """Delete one backup directory, manifest first: a half-deleted directory is
    then no longer a backup (it is swept by the next prune), never a manifest
    over missing files."""
    path = os.path.join(dest, name)
    try:
        os.unlink(os.path.join(path, bs.MANIFEST))
    except FileNotFoundError:
        pass
    shutil.rmtree(path)


def prune(dest: str, days: int = BACKUP_RETENTION_DAYS,
          now: datetime | None = None, actor_id: str | None = None) -> list[str]:
    """Delete backup directories older than ``days``, never the newest one that
    has a manifest, and sweep manifest-less leftovers of an interrupted delete
    that are older than the cutoff. Each removal is recorded as a ``prune`` event
    at once; a failure is recorded too (detail starts "failed") and re-raised.
    Returns the names removed."""
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(days=days)
    dated = []
    listed = set()
    for name, m in bs.list_backup_dirs(dest):
        listed.add(name)
        at = datetime.fromisoformat(m["created_at"])
        dated.append((at if at.tzinfo else at.replace(tzinfo=timezone.utc), name))
    dated.sort()
    todo = [name for at, name in dated[:-1] if at < cutoff]
    try:
        for ent in os.scandir(dest):
            if (ent.is_dir() and ent.name not in listed and _BACKUP_NAME.match(ent.name)
                    and datetime.fromtimestamp(ent.stat().st_mtime, timezone.utc) < cutoff):
                todo.append(ent.name)
    except OSError:
        pass
    removed: list[str] = []
    for name in todo:
        try:
            _remove(dest, name)
        except Exception as exc:
            record(dest, "prune", actor_id, name, f"failed: {type(exc).__name__}: {exc}")
            raise
        removed.append(name)
        record(dest, "prune", actor_id, name, "removed")
    return removed


def take_backup(store, actor_id: str | None, gate_timeout: float = 60.0,
                days: int = BACKUP_RETENTION_DAYS) -> dict:
    """Backup, verify, prune, record. On ANY failure (busy gate, error, a backup
    that does not verify) the failure is recorded as ``backup_failed`` and the
    exception is re-raised for the route to turn into a status."""
    dest = bs.backups_dir(store)
    made = None
    try:
        res = bs.backup_set(store, dest, label="manual", gate_timeout=gate_timeout)
        made = res.directory
        bs.verify_backup(made)
    except Exception as exc:
        if made:                       # a backup that does not verify is not one
            shutil.rmtree(made, ignore_errors=True)
        text = str(exc) if isinstance(exc, (bs.BackupError, bs.BackupBusy)) \
            else f"{type(exc).__name__}: {exc}"
        try:
            record(dest, "backup_failed", actor_id, detail=text)
        except Exception:    # noqa: BLE001 - the original failure is what matters
            log.exception("could not record the failed backup")
        raise
    name = os.path.basename(made)
    size = sum(e["size"] for e in res.manifest["files"])
    out = {"ok": True, "directory": name,
           "files": [e["name"] for e in res.manifest["files"]],
           "created_at": res.manifest.get("created_at"), "size_bytes": size,
           "pruned": []}
    try:
        record(dest, "backup", actor_id, name,
               f"{len(res.manifest['files'])} files, {size} bytes")
    except Exception as exc:    # noqa: BLE001 - the backup exists and verified
        log.exception("the backup %s was made but could not be recorded", name)
        out["history_error"] = f"{type(exc).__name__}: {exc}"
    try:
        out["pruned"] = prune(dest, days, actor_id=actor_id)
    except Exception:    # noqa: BLE001 - the backup itself succeeded; prune recorded why
        log.exception("retention pruning failed")
    return out
