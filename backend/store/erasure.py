"""Erasing a user: the tombstone, its ledger and its replay (rollout step 5).

Deleting an account keeps its ``users`` row as a tombstone (id and
``deleted_at`` only), so ids written into records keep resolving to "a deleted
user" and never to a person. Everything that identified the person is cleared
or deleted.

THE LEDGER. A restore brings back the people who were erased since the backup,
and the restored files cannot say who was erased. So each erasure is appended
(id and time only, no personal data) to ``<main database file>.erasures``.
The ledger is part of the backup set (manifest role ``erasures``): if the
volume is lost, the backup still knows who had been erased when it was taken.
On restore ``merge_ledgers`` unites the backup's ledger with any ledger already
at the target (de-duplicated by user id) and ``replay_erasures`` re-applies it
(registered with ``backup_set.ERASURE_REPLAY_HOOKS``). Limits, stated plainly:
erasures made AFTER the last backup are lost with the volume, so the people
erased since then come back and must be erased again; the ledger is found
beside the restored main file; and copies taken before an erasure (backups,
pre-migration copies) still hold the person until they are destroyed.
"""
from __future__ import annotations

import json
import logging
import os
import shutil
from datetime import datetime, timezone

log = logging.getLogger(__name__)

LEDGER_SUFFIX = ".erasures"
DELETED_NAME = "a deleted user"


def placeholder_email(user_id: str) -> str:
    """Unique, non-identifying, and not a deliverable address (.invalid)."""
    return f"deleted+{user_id}@deleted.invalid"


def tombstone_rows(conn, user_id: str, on_session_ended=None) -> None:
    """Clear the person from the users file. Idempotent.

    Plain autocommit statements, in this order: the rows that reference the
    user go first and are committed BEFORE the update, because a UNIQUE column
    of an FK-referenced row cannot be updated otherwise (the same limit as
    ``CausalityStore.set_email``). Never wrap these in an explicit transaction.
    A user who owns a project cannot be tombstoned (projects.owner_id FK); the
    admin route refuses that case first.
    """
    from backend.store import accounts as acc
    acc.end_sessions(conn, on_session_ended, user_id=user_id)
    for table in ("stream_tickets", "project_members",
                  "membership_requests"):
        conn.execute(f"DELETE FROM {table} WHERE user_id=?", [user_id])
    conn.execute(
        "UPDATE users SET name=?, email=?, orcid=NULL, orcid_name=NULL, "
        "affiliation=NULL, password_hash=?, password_salt='', "
        "password_params='', api_key_encrypted=NULL, preferred_model=NULL, "
        "preferred_preset=NULL, disabled=TRUE, role='rejected', "
        "deleted_at=COALESCE(deleted_at, ?) WHERE id=?",
        [DELETED_NAME, placeholder_email(user_id), acc.NO_PASSWORD,
         datetime.now(timezone.utc), user_id])
    # The ONE deliberate exception to "admin_audit is append-only": the trail
    # keeps the actor id, but a copy of the person's name, e-mail and ORCID
    # must not outlive the person.
    conn.execute("UPDATE admin_audit SET actor_name=NULL, actor_email=NULL, "
                 "actor_orcid=NULL WHERE actor_id=?", [user_id])
    conn.execute(
        "UPDATE admin_audit SET before_value=NULL, after_value=NULL, note=NULL "
        "WHERE subject_kind='user' AND subject_id=? "
        "AND field IN ('email','name','affiliation','orcid')", [user_id])


def _ledger_path(main_path: str) -> str:
    return main_path + LEDGER_SUFFIX


def _append_ledger(main_path: str, user_id: str) -> None:
    if not main_path or main_path == ":memory:":
        return
    line = json.dumps({"user_id": user_id,
                       "deleted_at": datetime.now(timezone.utc).isoformat()})
    fd = os.open(_ledger_path(main_path), os.O_WRONLY | os.O_APPEND | os.O_CREAT,
                 0o600)
    try:
        os.write(fd, (line + "\n").encode("utf-8"))
        os.fsync(fd)
    finally:
        os.close(fd)


def _read_ledger(path: str) -> tuple[list[dict], int]:
    """The valid lines of a ledger and the number of lines that were skipped."""
    out: list[dict] = []
    skipped = 0
    try:
        fh = open(path, encoding="utf-8")
    except OSError:
        return out, skipped
    with fh:
        for raw in fh:
            if not raw.strip():
                continue
            try:
                row = json.loads(raw)
                if isinstance(row, dict) and isinstance(row["user_id"], str):
                    out.append(row)
                    continue
            except (ValueError, KeyError):
                pass
            skipped += 1
    return out, skipped


def merge_ledgers(sources: list[str], dest: str) -> tuple[int, int]:
    """Union the ledgers at ``sources`` (missing ones are skipped) into ``dest``,
    de-duplicated by user id, the earliest line of an id winning. Written to a
    temp file, fsynced and renamed, mode 0600. Returns ``(ids, skipped lines)``.
    When a line was skipped as unreadable, the old ``dest`` is kept as
    ``<dest>.premerge`` so nothing the merge dropped is lost for good."""
    seen: dict[str, dict] = {}
    skipped = 0
    for path in sources:
        rows, bad = _read_ledger(path)
        skipped += bad
        for row in rows:
            seen.setdefault(row["user_id"], row)
    if skipped:
        log.warning("the erasure ledger merge skipped %d unreadable line(s) in %s",
                    skipped, ", ".join(sources))
        if os.path.exists(dest):
            shutil.copy2(dest, dest + ".premerge")
    if not seen:
        return 0, skipped
    tmp = dest + ".merging"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        for row in seen.values():
            fh.write(json.dumps(row) + "\n")
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, dest)
    return len(seen), skipped


def _main_path(store) -> str:
    return store._paths.assessments if getattr(store, "_split", False) else store._path


def tombstone_user(store, user_id: str) -> None:
    """Erase one user: ledger line first (intent), then the secrets entry
    (allowed to raise, as before: a key must never outlive its owner), then the
    rows."""
    _append_ledger(_main_path(store), user_id)
    store.delete_user_secrets(user_id)
    tombstone_rows(store.conn, user_id, store.on_session_ended)
    from backend.run_usage import detach_user
    detach_user(store.conn, user_id)    # their runs stay, the link to them does not


def replay_erasures(restored: dict[str, str]) -> list[str]:
    """Re-apply every ledgered erasure to freshly restored files. Returns notes
    (never raises for a single user: an owner of a project cannot be
    tombstoned and is reported instead)."""
    import duckdb

    from backend.store.secrets_store import SecretsStore
    main = restored.get("assessments")
    users_file = restored.get("users") or main
    ledger = _ledger_path(main) if main else None
    if not ledger or not os.path.exists(ledger):
        return []
    ids: list[str] = []
    with open(ledger, encoding="utf-8") as fh:
        for raw in fh:
            try:
                uid = json.loads(raw)["user_id"]
            except (ValueError, KeyError, TypeError):
                continue
            if uid not in ids:
                ids.append(uid)
    notes: list[str] = []
    con = duckdb.connect(users_file)
    try:
        for uid in ids:
            try:
                if con.execute("SELECT 1 FROM users WHERE id=?", [uid]).fetchone():
                    tombstone_rows(con, uid)
            except Exception as exc:    # noqa: BLE001 - reported, not fatal
                notes.append(f"Erasure of user {uid} could not be replayed "
                             f"({type(exc).__name__}); erase it by hand.")
        con.execute("CHECKPOINT")
    finally:
        con.close()
    if main:
        # run_usage lives in the assessments file, which may be another file.
        con = duckdb.connect(main)
        try:
            from backend.run_usage import detach_user
            for uid in ids:
                try:
                    detach_user(con, uid)
                except Exception as exc:    # noqa: BLE001 - reported, not fatal
                    notes.append(f"Runs of erased user {uid} could not be "
                                 f"detached ({type(exc).__name__}).")
            con.execute("CHECKPOINT")
        finally:
            con.close()
    if restored.get("secrets"):
        store = SecretsStore(restored["secrets"])
        for uid in ids:
            try:
                store.delete(uid)
            except Exception as exc:    # noqa: BLE001
                notes.append(f"Could not remove the saved key of erased user "
                             f"{uid} ({type(exc).__name__}).")
    log.info("replayed %d erasure(s) after a restore", len(ids))
    return notes


def _register() -> None:
    from backend.store import backup_set
    if replay_erasures not in backup_set.ERASURE_REPLAY_HOOKS:
        backup_set.ERASURE_REPLAY_HOOKS.append(replay_erasures)


_register()
