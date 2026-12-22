"""Platform dashboard figures: stored work, usage and maintenance (admin only).

Offline: rows are written straight into the tables, and time is frozen so a row
exactly on a window bound can be checked.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from backend import platform_report as pr
from backend.store import backup_set, claim_links
from tests.unit.test_run_usage import world  # noqa: F401  (fixture)

NOW = datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc)      # a Wednesday
DAY = timedelta(days=1)


@pytest.fixture()
def store(tmp_path, monkeypatch):
    monkeypatch.setenv("PONDER_DATA_DIR", str(tmp_path))
    from backend.store import CausalityStore
    s = CausalityStore(str(tmp_path / "t.duckdb"))
    monkeypatch.setattr(pr, "time", SimpleNamespace(time=lambda: NOW.timestamp()))
    yield s
    s.close()


_FILL = {"VARCHAR": "x", "BOOLEAN": False, "INTEGER": 0, "BIGINT": 0, "DOUBLE": 0.0,
         "JSON": "{}", "TIMESTAMP": NOW, "TIMESTAMP WITH TIME ZONE": NOW}


def put(store, table, **cols):
    """Insert a row; every other required column gets a placeholder of its type."""
    conn = store.conn
    required = conn.execute(
        "SELECT column_name, data_type FROM duckdb_columns() WHERE table_name = ? "
        "AND schema_name = 'main' AND NOT is_nullable AND column_default IS NULL",
        [table]).fetchall()
    row = {name: _FILL[kind] for name, kind in required}
    row.update(cols)
    conn.execute(f"INSERT INTO {table} ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})",
                 list(row.values()))


def user(store, email, role="user"):
    return store.create_user(name=email.split("@")[0], email=email + "@example.test",
                             password="a-long-password-1", role=role)["id"]


# ── indicators ───────────────────────────────────────────────────────────────

def test_an_empty_store_has_true_zeros_and_unknown_references(store):
    p = pr.build_indicators(store)
    a, e = p["assessments"], p["evidence"]
    assert a["ker"] == {"entities": 0, "versions": 0, "added_30d": 0, "reference": None}
    assert a["ke"]["incomplete"] == 0 and a["aop"]["entities"] == 0
    assert a["reference_release"] is None
    assert a["authored"] == {"ke": 0, "ker": 0}
    assert e["banked"] == 0 and e["rejection_pct"] is None and e["merge_oldest_at"] is None
    assert e["merge_queue"] == 0
    assert p["exports"]["total"] == 0 and p["exports"]["by_format"] == []
    assert p["generated_at"] == NOW.isoformat()


def test_versions_entities_and_the_window_bound(store):
    put(store, "evaluations", id="E1", ker_id="1", version=1, created_at=NOW - 30 * DAY)
    put(store, "evaluations", id="E2", ker_id="1", version=2, created_at=NOW - 30 * DAY - timedelta(seconds=1))
    a = pr.build_indicators(store)["assessments"]["ker"]
    assert a["entities"] == 1 and a["versions"] == 2
    assert a["added_30d"] == 1                      # the row exactly on the bound is in


def test_an_incomplete_key_event_is_counted_only_as_incomplete(store):
    put(store, "ke_evaluations", id="K1", ke_id="5", version=1, complete=True,
        created_at=NOW.replace(tzinfo=None))
    put(store, "ke_evaluations", id="K2", ke_id="6", version=1, complete=False,
        created_at=NOW.replace(tzinfo=None))
    ke = pr.build_indicators(store)["assessments"]["ke"]
    assert (ke["entities"], ke["versions"], ke["added_30d"], ke["incomplete"]) == (1, 1, 1, 1)


def test_the_reference_comes_from_the_latest_release(store):
    from backend.sources import snapshot_releases
    snapshot_releases.ensure_table(store.conn)
    for date, rel, n in (("2026-07-01", NOW - 100 * DAY, 10), ("2026-10-01", NOW - 10 * DAY, 20)):
        put(store, "snapshot_releases", sha256=date, release_date=date, source="t",
            retrieved_at=rel.replace(tzinfo=None), n_relationships=n, n_key_events=n + 1, n_aops=n + 2)
    a = pr.build_indicators(store)["assessments"]
    assert a["ker"]["reference"] == 20 and a["ke"]["reference"] == 21 and a["aop"]["reference"] == 22
    assert a["reference_release"]["release_date"] == "2026-10-01"


def test_the_bank_buckets_add_up(store):
    for i, status in enumerate(("accepted", "pending", "unresolved", "rejected")):
        put(store, "statement_bank", statement_id=f"S{i}", validation_status=status)
    e = pr.build_indicators(store)["evidence"]
    assert (e["banked"], e["validated"], e["unvalidated"], e["unresolved"], e["rejected"]) == (4, 1, 2, 1, 1)
    assert e["decided"] == 2 and e["rejection_pct"] == 50.0
    assert e["validated"] + e["unvalidated"] + e["rejected"] == e["banked"]


def test_the_merge_count_matches_the_queue_rules(store):
    conn = store.conn
    put(store, "statement", id="S1")
    put(store, "statement", id="S2")
    put(store, "evidence_item", id="I1", statement_id="S1")
    base = dict(kind="same", item_id="I1", statement_id="S1", from_statement_id="S2")
    put(store, "claim_links", id="L1", created_at=NOW - DAY, **base)
    put(store, "claim_links", id="L2", created_at=NOW, **{**base, "item_id": "GONE"})   # item gone
    put(store, "claim_links", id="L3", created_at=NOW, decided_at=NOW, **base)           # decided
    put(store, "claim_links", id="L4", created_at=NOW, undone_at=NOW, **base)            # undone
    put(store, "claim_links", id="L5", created_at=NOW, **{**base, "kind": "related"})    # other kind
    n, oldest = claim_links.count_queue(conn)
    assert n == 1 and oldest == (NOW - DAY).timestamp()
    ev = pr.build_indicators(store)["evidence"]
    assert ev["merge_queue"] == 1 and ev["merge_oldest_at"] == (NOW - DAY).isoformat()


def test_methods_are_counted_by_curation_state(store):
    assert pr.build_indicators(store)["methods"] == {
        "total": 0, "approved": 0, "draft": 0, "rejected": 0, "added_30d": 0}
    for i, (state, age) in enumerate((("approved", 1), ("draft", 2), ("draft", 31), ("rejected", 3))):
        put(store, "catalogue_method", id=f"M{i}", share_state=state,
            extracted_at=NOW - age * DAY)
    m = pr.build_indicators(store)["methods"]
    assert (m["total"], m["approved"], m["draft"], m["rejected"]) == (4, 1, 2, 1)
    assert m["added_30d"] == 3                       # the 31-day-old draft is outside the window
    assert m["approved"] + m["draft"] + m["rejected"] == m["total"]


def test_methods_are_null_when_the_table_is_missing(store):
    store.conn.execute("DROP TABLE catalogue_method")
    assert pr.build_indicators(store)["methods"] is None


# ── exports (the table; the middleware is in test_export_events) ──────────────

def test_exports_group_and_label_the_rows(store):
    from backend.store import export_events
    for route in ("/evaluation/{eval_id}/export.zip", "/evaluation/{eval_id}/export.zip",
                  "/ke/{ke_id}/report", "/ke-eval/{eval_id}/report", "/gone/{x}"):
        export_events.record(store, route)
    ex = pr.build_indicators(store)["exports"]
    assert ex["total"] == 5 and ex["counting_since"] is not None
    formats = {f["format"]: f["downloads"] for f in ex["by_format"]}
    assert formats == {"KER zip": 2, "KE report (text/md)": 2, "other": 1}
    assert ex["by_format"][0]["downloads"] == 2


def test_exports_are_null_when_the_table_is_missing(store):
    store.conn.execute("DROP TABLE export_event")
    assert pr.build_indicators(store)["exports"] is None


# ── usage ────────────────────────────────────────────────────────────────────

def test_accounts_and_sign_ins(store):
    before = pr.build_usage(store)["accounts"]       # the store seeds its own admin
    a, b, gone, pend = (user(store, "a"), user(store, "b"), user(store, "gone"),
                        user(store, "pend", role="pending"))
    admin = user(store, "adm", role="admin")
    conn = store.conn
    for uid in (a, b, gone, pend, admin):
        store.open_session(uid)
    conn.execute("UPDATE sessions SET expires_at = ? WHERE user_id = ?", [NOW - DAY, b])  # expired
    conn.execute("UPDATE users SET deleted_at = ? WHERE id = ?", [NOW, gone])
    p = pr.build_usage(store)
    acc = p["accounts"]
    assert acc["approved"] - before["approved"] == 3       # a, b, the new admin
    assert acc["admins"] - before["admins"] == 1
    assert acc["pending"] - before["pending"] == 1 and acc["oldest_pending_at"] is not None
    assert acc["signups_30d"] - before["signups_30d"] == 4  # the deleted account is not counted
    # a and the new admin; b expired, gone is deleted, pend is not approved
    assert p["signed_in"] == {"users": 2, "session_days": 14}


def test_runs_per_user_and_per_week(store):
    a, b = user(store, "a"), user(store, "b")
    conn = store.conn
    conn.execute(f"UPDATE {pr._meta_table(store)} SET applied_at = ? WHERE version = 49",
                 [datetime(2026, 12, 1, tzinfo=timezone.utc)])

    def run(rid, uid, when, kind="ker_evaluation"):
        put(store, "run_usage", run_id=rid, user_id=uid, started_at=when, kind=kind)
    run("r1", a, datetime(2026, 12, 13, 23, 30, tzinfo=timezone.utc))      # Sunday: week of Dec 7
    run("r2", b, datetime(2026, 12, 14, 0, 0, tzinfo=timezone.utc))        # Monday: week of Dec 14
    run("r3", a, datetime(2026, 12, 15, tzinfo=timezone.utc))
    run("r4", a, datetime(2026, 12, 22, tzinfo=timezone.utc), kind="query_preview")   # excluded
    run("r5", None, datetime(2026, 12, 22, tzinfo=timezone.utc))                      # erased user
    run("r6", b, datetime(2026, 11, 20, tzinfo=timezone.utc))              # before metering began
    p = pr.build_usage(store)
    assert p["weekly_users"] == [
        {"week": "2026-11-30", "users": 0}, {"week": "2026-12-07", "users": 1},
        {"week": "2026-12-14", "users": 2}, {"week": "2026-12-21", "users": 0}]
    assert p["ran"] == {"d7": 0, "d30": 2}          # r5 and the preview are not counted
    assert p["metered_since"] == "2026-12-01T00:00:00+00:00"


def test_without_the_metering_row_there_is_no_chart(store):
    store.conn.execute(f"DELETE FROM {pr._meta_table(store)} WHERE version = 49")
    p = pr.build_usage(store)
    assert p["metered_since"] is None and p["weekly_users"] == []


def test_votes_count_once_and_skip_withdrawals_and_deleted_voters(store):
    a, gone = user(store, "a"), user(store, "gone")
    store.conn.execute("UPDATE users SET deleted_at = ? WHERE id = ?", [NOW, gone])
    put(store, "statement_bank", statement_id="S1")
    def vote(vid, who, action, sid="S1"):
        put(store, "user_validations", id=vid, user_session=who, statement_id=sid,
            action=action, timestamp=NOW - DAY)
    vote("v1", a, "accepted")
    vote("v2", a, "rejected")
    vote("v3", a, "pending")                 # a withdrawal
    vote("v4", gone, "accepted")             # erased voter
    vote("v5", a, "accepted", sid="COPY")    # a reused copy: not a banked statement
    p = pr.build_usage(store)
    assert p["votes_30d"] == {"cast": 2, "accepted": 1, "rejected": 1}
    assert p["voters_30d"] == 1


def test_projects_and_join_requests(store):
    before = pr.build_usage(store)["projects"]
    a, gone = user(store, "a"), user(store, "gone")
    store.conn.execute("UPDATE users SET deleted_at = ? WHERE id = ?", [NOW, gone])
    put(store, "projects", id="P1", owner_id=a, created_at=NOW - DAY)
    put(store, "projects", id="P2", owner_id=a, created_at=NOW - 90 * DAY)
    put(store, "membership_requests", id="M1", user_id=a, status="pending", requested_at=NOW - 3 * DAY)
    put(store, "membership_requests", id="M2", user_id=gone, status="pending", requested_at=NOW - 9 * DAY)
    put(store, "membership_requests", id="M3", user_id=a, status="approved", requested_at=NOW - 9 * DAY)
    p = pr.build_usage(store)["projects"]
    assert p["total"] - before["total"] == 2 and p["new_30d"] - before["new_30d"] == 1
    assert p["join_requests_pending"] == 1
    assert p["oldest_request_at"] == (NOW - 3 * DAY).isoformat()


# ── maintenance ──────────────────────────────────────────────────────────────

def _backup(store, name, created_at, *, manifest=True, size=10):
    d = backup_set.backups_dir(store)
    path = f"{d}/{name}"
    import os
    os.makedirs(path)
    if manifest is True:
        manifest = json.dumps({"created_at": created_at.isoformat(), "label": name,
                               "files": [{"name": "a", "size": size}]})
    if manifest:
        open(f"{path}/manifest.json", "w").write(manifest)


def test_no_backups_directory_is_bad(store):
    b = pr.build_maintenance(store)["backup"]
    assert b["last"] is None and b["count"] == 0 and b["level"] == "bad"


def test_only_a_parseable_manifest_counts_and_the_newest_wins(store, monkeypatch):
    def refuse(*_a, **_k):
        raise AssertionError("verify_backup must not be called")
    monkeypatch.setattr(backup_set, "verify_backup", refuse)
    _backup(store, "old", NOW - 3 * DAY)
    _backup(store, "new", NOW - timedelta(hours=2), size=42)
    _backup(store, "nomanifest", NOW, manifest=False)
    _backup(store, "broken", NOW, manifest="{not json")
    _backup(store, "nodate", NOW, manifest=json.dumps({"label": "x"}))
    b = pr.build_maintenance(store)["backup"]
    assert b["count"] == 2 and b["last"]["label"] == "new"
    assert b["last"]["size_bytes"] == 42 and b["last"]["files"] == 1
    assert b["last"]["age_s"] == 7200 and b["level"] == "ok"


@pytest.mark.parametrize("age_days, level", [(7, "ok"), (7.01, "warn"), (30, "warn"), (30.01, "bad")])
def test_the_backup_thresholds(store, age_days, level):
    _backup(store, "b", NOW - timedelta(days=age_days))
    assert pr.build_maintenance(store)["backup"]["level"] == level


def test_the_payload_holds_no_path_and_reports_sizes(store, tmp_path):
    _backup(store, "b", NOW - DAY)
    p = pr.build_maintenance(store)
    assert str(tmp_path) not in json.dumps(p)
    roles = {f["role"] for f in p["database"]["files"]}
    assert "wal" in roles and p["database"]["total_bytes"] > 0
    assert p["snapshot"] is None and p["price_table"]["as_of"]


def test_an_in_memory_store_has_no_database_block(monkeypatch):
    from backend.store import CausalityStore
    s = CausalityStore(":memory:")
    try:
        monkeypatch.setattr(pr, "time", SimpleNamespace(time=lambda: NOW.timestamp()))
        p = pr.build_maintenance(s)
        assert p["database"] is None and p["backup"]["last"] is None
    finally:
        s.close()


# ── the endpoint ─────────────────────────────────────────────────────────────

def test_the_new_parts_are_admin_only(world):
    c = world["c"]
    for part in ("indicators", "usage", "maintenance"):
        url = "/admin/performance?part=" + part
        assert c.get(url).status_code == 401
        assert c.get(url, headers=world["user"]).status_code == 403
        r = c.get(url, headers=world["admin"])
        assert r.status_code == 200, r.text
        assert r.json()["generated_at"]
    assert c.get("/admin/performance?part=bogus", headers=world["admin"]).status_code == 422
