"""Platform dashboard figures beyond live status and period aggregates.

Three read-only builders for the admin "Platform health" page: ``build_indicators``
(what is stored), ``build_usage`` (who uses it) and ``build_maintenance`` (is it
looked after). They run counts over plain columns on the store's cursor, never
read payload JSON, and put no id, name, address, token or path in the answer.

Rules: one ``now`` per payload, every window a bound parameter (``epoch(col) >= ?``
works for TIMESTAMPTZ and naive-UTC columns alike); a measured empty table is a
true 0; unknown or unmeasured is None, never 0.
"""
from __future__ import annotations

import os
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import duckdb

from backend import perf_report
from backend.store import accounts, backup_log, backup_set, claim_links, export_events
from backend.store import catalogue_map as cmap
from backend.store.db import _q
from backend.api.policy import EXPORT_ROUTES

DAY = 86400
WINDOW_DAYS = 30
WEEKS = 12
#: Provisional: the owner has not confirmed these. Age of the last backup.
BACKUP_WARN_DAYS = 7
BACKUP_BAD_DAYS = 30
#: The migration that created run_usage; its date is when metering started.
RUN_USAGE_VERSION = 49


def _iso(epoch: float | None) -> str | None:
    return None if epoch is None else perf_report._iso(epoch)


def _fetch(conn, sql: str, params: list | None = None):
    """One row, or None when a table of an older schema is missing."""
    try:
        return conn.execute(sql, params or []).fetchone()
    except duckdb.CatalogException:
        return None


def _meta_table(store) -> str:
    """The assessments file's own ``schema_meta`` (every split file has one)."""
    if getattr(store, "_split", False):
        return f"{_q(store._catalog[cmap.ASSESSMENTS])}.main.schema_meta"
    return "schema_meta"


def _applied_at(store, version: int) -> float | None:
    """Epoch seconds when a migration was applied in the assessments file."""
    row = _fetch(store.conn,
                 f"SELECT epoch(applied_at) FROM {_meta_table(store)} WHERE version = ?",
                 [version])
    return row[0] if row else None


def _latest_release(conn) -> tuple | None:
    return _fetch(conn, "SELECT release_date, epoch(retrieved_at), n_relationships, "
                        "n_key_events, n_aops FROM snapshot_releases "
                        "ORDER BY retrieved_at DESC NULLS LAST LIMIT 1")


# ── indicators ────────────────────────────────────────────────────────────────

def _assessments(conn, since: float) -> dict[str, Any]:
    rel = _latest_release(conn)
    n_ker, n_ke, n_aop = (rel[2], rel[3], rel[4]) if rel else (None, None, None)

    e, v, new = conn.execute(
        "SELECT count(DISTINCT ker_id), count(*), count(*) FILTER (WHERE epoch(created_at) >= ?) "
        "FROM evaluations", [since]).fetchone()
    ker = {"entities": e, "versions": v, "added_30d": new, "reference": n_ker}

    e, v, new, incomplete = conn.execute(
        "SELECT count(DISTINCT ke_id) FILTER (WHERE complete), "
        "count(*) FILTER (WHERE complete), "
        "count(*) FILTER (WHERE complete AND epoch(created_at) >= ?), "
        "count(*) FILTER (WHERE NOT complete) FROM ke_evaluations", [since]).fetchone()
    ke = {"entities": e, "versions": v, "incomplete": incomplete,
          "added_30d": new, "reference": n_ke}

    e, v, new = conn.execute(
        "SELECT count(DISTINCT aop_id), count(*), count(*) FILTER (WHERE epoch(created_at) >= ?) "
        "FROM aop_evaluations", [since]).fetchone()
    aop = {"entities": e, "versions": v, "added_30d": new, "reference": n_aop}

    authored = None
    try:
        kinds = dict(conn.execute("SELECT kind, count(*) FROM authored_entities "
                                  "WHERE deleted_at IS NULL GROUP BY kind").fetchall())
        authored = {"ke": kinds.get("ke", 0), "ker": kinds.get("ker", 0)}
    except duckdb.CatalogException:
        pass
    return {"ker": ker, "ke": ke, "aop": aop, "authored": authored,
            "reference_release": ({"release_date": rel[0], "retrieved_at": _iso(rel[1])}
                                  if rel else None)}


def _evidence(conn) -> dict[str, Any]:
    banked, validated, unresolved, rejected = conn.execute(
        "SELECT count(*), count(*) FILTER (WHERE validation_status = 'accepted'), "
        "count(*) FILTER (WHERE validation_status = 'unresolved'), "
        "count(*) FILTER (WHERE validation_status = 'rejected') FROM statement_bank").fetchone()
    decided = validated + rejected
    queued, oldest = claim_links.count_queue(conn)
    return {"banked": banked, "validated": validated,
            "unvalidated": banked - validated - rejected, "unresolved": unresolved,
            "rejected": rejected, "decided": decided,
            "rejection_pct": round(100 * rejected / decided, 1) if decided else None,
            "merge_queue": queued, "merge_oldest_at": _iso(oldest)}


def _methods(conn, since: float) -> dict[str, Any] | None:
    """Catalogue methods by curation state: 'draft' until a curator approves or rejects."""
    row = _fetch(conn,
                 "SELECT count(*), count(*) FILTER (WHERE share_state = 'approved'), "
                 "count(*) FILTER (WHERE share_state = 'draft'), "
                 "count(*) FILTER (WHERE share_state = 'rejected'), "
                 "count(*) FILTER (WHERE epoch(extracted_at) >= ?) FROM catalogue_method", [since])
    if row is None:
        return None
    total, approved, draft, rejected, added = row
    return {"total": total, "approved": approved, "draft": draft,
            "rejected": rejected, "added_30d": added}


def _exports(store, since: float) -> dict[str, Any] | None:
    conn = store.conn
    try:
        total, last = conn.execute(
            "SELECT count(*), count(*) FILTER (WHERE epoch(occurred_at) >= ?) "
            "FROM export_event", [since]).fetchone()
        rows = conn.execute("SELECT route, count(*) FROM export_event GROUP BY route").fetchall()
    except duckdb.CatalogException:
        return None
    labels = {template: label for (_method, template), label in EXPORT_ROUTES.items()}
    by_format: dict[str, int] = {}
    for route, n in rows:
        label = labels.get(route, "other")
        by_format[label] = by_format.get(label, 0) + n
    return {"counting_since": _iso(_applied_at(store, export_events.VERSION)),
            "total": total, "last_30d": last,
            "by_format": [{"format": f, "downloads": n} for f, n in
                          sorted(by_format.items(), key=lambda kv: (-kv[1], kv[0]))]}


def build_indicators(store) -> dict[str, Any]:
    now = time.time()
    conn = store.conn
    return {"generated_at": _iso(now),
            "assessments": _assessments(conn, now - WINDOW_DAYS * DAY),
            "evidence": _evidence(conn),
            "methods": _methods(conn, now - WINDOW_DAYS * DAY),
            "exports": _exports(store, now - WINDOW_DAYS * DAY)}


# ── usage ─────────────────────────────────────────────────────────────────────

def _monday(epoch: float) -> datetime:
    d = datetime.fromtimestamp(epoch, timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0)
    return d - timedelta(days=d.weekday())


def _weekly_users(conn, now: float, metered_since: float | None) -> list[dict[str, Any]]:
    """Distinct users who started a run, per UTC week (Monday start), for the last
    WEEKS weeks and never before metering began. Weeks with no run are 0."""
    if metered_since is None:
        return []
    this_week = _monday(now)
    first = max(_monday(metered_since), this_week - timedelta(weeks=WEEKS - 1))
    rows = conn.execute(
        "SELECT epoch(started_at), user_id FROM run_usage "
        "WHERE kind IS DISTINCT FROM 'query_preview' AND user_id IS NOT NULL "
        "AND epoch(started_at) >= ?", [first.timestamp()]).fetchall()
    users: dict[str, set] = {}
    for started, user_id in rows:
        users.setdefault(_monday(started).strftime("%Y-%m-%d"), set()).add(user_id)
    out, week = [], first
    while week <= this_week:
        key = week.strftime("%Y-%m-%d")
        out.append({"week": key, "users": len(users.get(key, ()))})
        week += timedelta(weeks=1)
    return out


def build_usage(store) -> dict[str, Any]:
    now = time.time()
    since = now - WINDOW_DAYS * DAY
    conn = store.conn

    approved, admins, pending, oldest_pending, signups = conn.execute(
        "SELECT count(*) FILTER (WHERE role IN ('user','admin') AND NOT disabled), "
        "count(*) FILTER (WHERE role = 'admin' AND NOT disabled), "
        "count(*) FILTER (WHERE role = 'pending'), "
        "min(epoch(created_at)) FILTER (WHERE role = 'pending'), "
        "count(*) FILTER (WHERE epoch(created_at) >= ?) "
        "FROM users WHERE deleted_at IS NULL", [since]).fetchone()

    signed_in = conn.execute(
        "SELECT count(DISTINCT s.user_id) FROM sessions s JOIN users u ON u.id = s.user_id "
        "WHERE epoch(s.expires_at) > ? AND u.deleted_at IS NULL "
        "AND u.role IN ('user','admin')", [now]).fetchone()[0]

    d7, d30 = conn.execute(
        "SELECT count(DISTINCT user_id) FILTER (WHERE epoch(started_at) >= ?), "
        "count(DISTINCT user_id) FILTER (WHERE epoch(started_at) >= ?) "
        "FROM run_usage WHERE kind IS DISTINCT FROM 'query_preview'",
        [now - 7 * DAY, since]).fetchone()

    cast, accepted, rejected, voters = conn.execute(
        "SELECT count(*), count(*) FILTER (WHERE v.action = 'accepted'), "
        "count(*) FILTER (WHERE v.action = 'rejected'), count(DISTINCT v.user_session) "
        "FROM user_validations v WHERE v.action IN ('accepted','rejected') "
        "AND epoch(v.timestamp) >= ? "
        "AND v.statement_id IN (SELECT statement_id FROM statement_bank) "
        "AND v.user_session NOT IN (SELECT id FROM users WHERE deleted_at IS NOT NULL)",
        [since]).fetchone()

    projects, new_projects = conn.execute(
        "SELECT count(*), count(*) FILTER (WHERE epoch(created_at) >= ?) FROM projects",
        [since]).fetchone()
    requests, oldest_request = conn.execute(
        "SELECT count(*), min(epoch(r.requested_at)) FROM membership_requests r "
        "JOIN users u ON u.id = r.user_id "
        "WHERE r.status = 'pending' AND u.deleted_at IS NULL").fetchone()

    metered_since = _applied_at(store, RUN_USAGE_VERSION)
    return {
        "generated_at": _iso(now),
        "accounts": {"approved": approved, "admins": admins, "pending": pending,
                     "oldest_pending_at": _iso(oldest_pending), "signups_30d": signups},
        "signed_in": {"users": signed_in, "session_days": accounts._SESSION_DAYS},
        "ran": {"d7": d7, "d30": d30}, "voters_30d": voters,
        "votes_30d": {"cast": cast, "accepted": accepted, "rejected": rejected},
        "projects": {"total": projects, "new_30d": new_projects,
                     "join_requests_pending": requests,
                     "oldest_request_at": _iso(oldest_request)},
        "metered_since": _iso(metered_since),
        "weekly_users": _weekly_users(conn, now, metered_since),
    }


# ── maintenance ───────────────────────────────────────────────────────────────

def _created(manifest: dict) -> float:
    at = datetime.fromisoformat(manifest["created_at"])
    return (at if at.tzinfo else at.replace(tzinfo=timezone.utc)).timestamp()


def _backups(store, now: float) -> dict[str, Any]:
    dest = backup_set.backups_dir(store)
    dirs = backup_set.list_backup_dirs(dest) if dest else []
    manifests = [m for _n, m in dirs]
    events = backup_log.read(dest)
    last = None
    if manifests:
        m = max(manifests, key=_created)
        files = m.get("files") if isinstance(m.get("files"), list) else []
        last = {"at": _iso(_created(m)), "age_s": max(0.0, now - _created(m)),
                "label": m.get("label"),
                "size_bytes": sum(f.get("size", 0) for f in files if isinstance(f, dict)),
                "files": len(files)}
    attempt = backup_log.last_attempt(
        events, datetime.fromtimestamp(_created(max(manifests, key=_created)), timezone.utc)
        if manifests else None)
    if last is None or last["age_s"] > BACKUP_BAD_DAYS * DAY \
            or (attempt and attempt["event"] == "backup_failed"):
        level = "bad"
    elif last["age_s"] > BACKUP_WARN_DAYS * DAY:
        level = "warn"
    else:
        level = "ok"
    ids = {e.get("actor_id") for e in events if e.get("actor_id")}
    names = store.display_names(ids)

    def who(uid: str | None) -> dict | None:
        if not uid:
            return None
        return {"id": uid, "name": (names.get(uid) or {}).get("name") or "a deleted user"}

    downloads: dict[str, list[dict]] = {}
    for e in events:
        if e["event"] == "download" and e.get("backup"):
            downloads.setdefault(e["backup"], []).append(e)
    items = []
    for name, m in sorted(dirs, key=lambda d: _created(d[1]), reverse=True):
        files = m.get("files") if isinstance(m.get("files"), list) else []
        got = downloads.get(name, [])
        items.append({
            "name": name, "created_at": m["created_at"], "label": m.get("label"),
            "size_bytes": sum(f.get("size", 0) for f in files if isinstance(f, dict)),
            "files": len(files), "kek_id": m.get("kek_id"),
            "download_count": len(got),
            "last_downloaded_at": got[-1]["at"] if got else None,
            "last_downloaded_by": who(got[-1].get("actor_id")) if got else None})
    return {
        "last": last, "count": len(manifests), "level": level,
        "warn_days": BACKUP_WARN_DAYS, "bad_days": BACKUP_BAD_DAYS,
        "retention_days": backup_log.BACKUP_RETENTION_DAYS,
        "last_attempt": ({"at": attempt["at"], "ok": attempt["event"] == "backup",
                          "error": attempt.get("detail") if attempt["event"] == "backup_failed" else None,
                          "trigger": "manual", "actor": who(attempt.get("actor_id"))}
                         if attempt else None),
        "items": items,
        "history": [{"at": e["at"], "event": e["event"], "actor": who(e.get("actor_id")),
                     "backup": e.get("backup"), "detail": e.get("detail")}
                    for e in reversed(events[-50:])],
    }


def _size(path: str) -> int | None:
    try:
        return os.path.getsize(path)
    except OSError:
        return None


def _database(store) -> dict[str, Any] | None:
    main, roles = backup_set._db_files(store)
    if main == ":memory:":
        return None
    files = [{"role": role, "size_bytes": _size(path)} for role, path in roles]
    # A missing .wal means nothing is waiting to be folded in: a true 0.
    files.append({"role": "wal", "size_bytes": sum(_size(p + ".wal") or 0 for _r, p in roles)})
    known = [f["size_bytes"] for f in files if f["size_bytes"] is not None]
    return {"files": files, "total_bytes": sum(known) if known else None}


def build_maintenance(store) -> dict[str, Any]:
    now = time.time()
    rel = _latest_release(store.conn)
    return {
        "generated_at": _iso(now),
        "backup": _backups(store, now),
        "database": _database(store),
        "snapshot": ({"release_date": rel[0], "retrieved_at": _iso(rel[1])} if rel else None),
        "price_table": perf_report.price_table_of(datetime.fromtimestamp(now, timezone.utc)),
    }
