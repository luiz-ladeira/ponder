"""Cross-file reconciliation, its repair rules and its route (rollout step 4).

Run in both layouts: the same checks work on the single file and on the split
set. Temporary files only.
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from backend.store import reconcile as rec
from backend.store.db import CausalityStore
from tests.unit.test_accounts_e2e import _a_project, _admin, _make_user
from tests.unit.test_statement_bank import _record, _stmt


@pytest.fixture(autouse=True)
def _free_the_temp_dir(tmp_path):
    """Each case writes several copies of a database; /tmp can be a small
    tmpfs, so a passing case removes its directory at once."""
    yield
    shutil.rmtree(tmp_path, ignore_errors=True)


@pytest.fixture(params=["split", "single"])
def store(request, tmp_path, monkeypatch):
    if request.param == "split":
        monkeypatch.setenv("PONDER_SPLIT_DB", "1")
    else:
        monkeypatch.setenv("PONDER_SPLIT_DB", "0")
    s = CausalityStore(str(tmp_path / "causality.duckdb"))
    admin = s.get_user_by_email("admin@ponder.test")
    s.pid = s.create_project(name="P", owner_id=admin["id"])["id"]
    s.admin_id = admin["id"]
    s.save_evaluation(_record("e1", "100", statements=[_stmt("e1"), _stmt("e1")]),
                      project_id=s.pid)
    yield s
    s.close()


def _kinds(report):
    return report.counts


def test_a_clean_store_is_consistent(store):
    r = rec.reconcile(store, min_age_s=0)
    assert r.consistent and not r.actionable
    assert rec.assert_consistent(store, min_age_s=0).consistent


def test_orphan_statement_is_found_and_never_auto_deleted(store):
    store.conn.execute(
        "INSERT INTO grounded_statements (id,evaluation_id,subject_kind,"
        "subject_id,consideration,status,payload,public_id) VALUES "
        "('orph','gone','ker','1','plausibility','pending','{}','X1')")
    r = rec.reconcile(store, min_age_s=0)
    assert r.counts["orphan_statement"] == 1
    r2 = rec.reconcile(store, min_age_s=0, mode="repair")
    assert store.conn.execute(
        "SELECT count(*) FROM grounded_statements WHERE id='orph'"
    ).fetchone()[0] == 1
    assert all(f.action == "" for f in r2.findings if f.kind == "orphan_statement")


def test_orphan_statement_can_be_moved_in_the_split_layout(store):
    store.conn.execute(
        "INSERT INTO grounded_statements (id,evaluation_id,subject_kind,"
        "subject_id,consideration,status,payload,public_id) VALUES "
        "('orph','gone','ker','1','plausibility','pending','{}','X1')")
    if not store._split:
        with pytest.raises(rec.ReconcileError):
            rec.reconcile(store, min_age_s=0, mode="repair", move_orphans=True)
        return
    r = rec.reconcile(store, min_age_s=0, mode="repair", move_orphans=True)
    assert [f.action for f in r.findings if f.kind == "orphan_statement"] == ["moved"]
    assert store.conn.execute(
        "SELECT count(*) FROM grounded_statements WHERE id='orph'"
    ).fetchone()[0] == 0
    assert store.conn.execute(
        "SELECT reason FROM orphan_statements WHERE id='orph'").fetchone()[0]
    assert rec.reconcile(store, min_age_s=0).consistent
    again = rec.reconcile(store, min_age_s=0, mode="repair", move_orphans=True)
    assert again.repaired == 0


def test_bank_without_statement_and_the_survivor_difference(store):
    sid = store.get_statements("e1")[0].id
    store.conn.execute("DELETE FROM grounded_statements WHERE id=?", [sid])
    r = rec.reconcile(store, min_age_s=0)
    assert r.counts["bank_without_statement"] == 1
    # Admin delete (child first) keeps the bank: survivors, by design.
    store.conn.execute("DELETE FROM evaluation_projects WHERE evaluation_id='e1'")
    store.conn.execute("DELETE FROM statement_use WHERE evaluation_id='e1'")
    store.conn.execute("DELETE FROM grounded_statements WHERE evaluation_id='e1'")
    store.conn.execute("DELETE FROM evaluations WHERE id='e1'")
    r = rec.reconcile(store, min_age_s=0)
    assert r.counts.get("bank_without_statement", 0) == 0
    assert r.counts["bank_survivor"] == 2
    assert r.consistent
    rec.reconcile(store, min_age_s=0, mode="repair",
                  repair={"dangling_links", "relink_from_origin"},
                  move_orphans=True)
    assert store.conn.execute(
        "SELECT count(*) FROM statement_bank").fetchone()[0] == 2


def test_dangling_links_and_items_are_found_and_removed(store):
    store.conn.execute(
        "INSERT INTO evaluation_projects (evaluation_id,project_id,added_at,"
        "added_by) VALUES ('ghost',?,now(),NULL)", [store.pid])
    store.conn.execute(
        "INSERT INTO project_items (project_id,item_kind,item_id,added_at,"
        "added_by) VALUES (?, 'aop_eval', 'no-such-aop', now(), NULL)",
        [store.pid])
    r = rec.reconcile(store, min_age_s=0)
    assert r.counts["dangling_link"] == 1 and r.counts["dangling_item"] == 1
    assert not r.consistent
    with pytest.raises(rec.ReconcileFailed) as err:
        rec.assert_consistent(store, min_age_s=0)
    assert set(err.value.kinds) == {"dangling_link", "dangling_item"}
    fixed = rec.reconcile(store, min_age_s=0, mode="repair")
    assert fixed.repaired == 2
    assert rec.reconcile(store, min_age_s=0).consistent
    # never touches an assessment
    assert store.conn.execute("SELECT count(*) FROM evaluations").fetchone()[0] == 1
    assert rec.reconcile(store, min_age_s=0, mode="repair").repaired == 0
    assert store.conn.execute(
        "SELECT count(*) FROM admin_audit WHERE action='reconcile.repair'"
    ).fetchone()[0] == 1


def test_repair_is_opt_in_per_rule(store):
    store.conn.execute(
        "INSERT INTO evaluation_projects (evaluation_id,project_id,added_at,"
        "added_by) VALUES ('ghost',?,now(),NULL)", [store.pid])
    r = rec.reconcile(store, min_age_s=0, mode="repair", repair=set())
    assert r.repaired == 0 and r.counts["dangling_link"] == 1
    with pytest.raises(ValueError):
        rec.reconcile(store, mode="repair", repair={"delete_everything"})


def test_unlinked_assessment_is_reported_and_relinkable(store):
    store.conn.execute("DELETE FROM evaluation_projects WHERE evaluation_id='e1'")
    r = rec.reconcile(store, min_age_s=0)
    assert r.counts["unlinked_assessment"] == 1
    # default repair does not relink
    rec.reconcile(store, min_age_s=0, mode="repair")
    assert store.projects_of_evaluation("e1") == []
    r = rec.reconcile(store, min_age_s=0, mode="repair",
                      repair={"relink_from_origin"})
    assert [f.action for f in r.findings] == ["relinked"]
    assert store.projects_of_evaluation("e1") == [store.pid]
    assert rec.reconcile(store, min_age_s=0).consistent


def test_young_rows_are_skipped(store):
    store.conn.execute("DELETE FROM evaluation_projects WHERE evaluation_id='e1'")
    sid = store.get_statements("e1")[0].id
    store.conn.execute("DELETE FROM grounded_statements WHERE id=?", [sid])
    earlier = datetime.now(timezone.utc) - timedelta(days=30)
    r = rec.reconcile(store, min_age_s=3600, now=earlier)
    assert r.consistent and r.skipped_young >= 2
    later = datetime.now(timezone.utc) + timedelta(days=30)
    r = rec.reconcile(store, min_age_s=3600, now=later)
    assert {"unlinked_assessment", "bank_without_statement"} <= set(r.counts)


def test_user_ids_that_are_not_users_are_reported_but_legacy_labels_are_not_errors(store):
    store.conn.execute("UPDATE evaluations SET project_id='nope' WHERE id='e1'")
    sid = store.get_statements("e1")[0].id
    ghost = "11111111-2222-3333-4444-555555555555"
    for vid, who in (("v1", ghost), ("v2", "ui-user"), ("v3", store.admin_id)):
        store.conn.execute(
            "INSERT INTO user_validations (id,evaluation_id,user_session,"
            "statement_id,action,rationale,timestamp) VALUES "
            "(?,?,?,?,?,?,now())", [vid, "e1", who, sid, "accepted", "r"])
    r = rec.reconcile(store, min_age_s=0)
    unknown = [f.id for f in r.findings if f.kind == "unknown_user_id"]
    assert "user_validations.user_session" in unknown
    assert "evaluations.project_id" in unknown
    assert any(f.kind == "non_user_label" for f in r.findings)
    assert r.consistent         # information only: never blocks
    if store._split:
        store.conn.execute("UPDATE user_validations SET legacy_session = "
                           "user_session WHERE id = 'v1'")
        r = rec.reconcile(store, min_age_s=0)
        assert "user_validations.user_session" not in [
            f.id for f in r.findings if f.kind == "unknown_user_id"]


def test_the_report_is_serialisable_and_carries_no_email(store):
    out = rec.reconcile(store, min_age_s=0).as_dict()
    assert "@" not in json.dumps(out)
    assert out["consistent"] is True


def test_after_restore_nothing_is_skipped_for_youth(store):
    store.conn.execute("DELETE FROM evaluation_projects WHERE evaluation_id='e1'")
    assert rec.reconcile(
        store, now=datetime.now(timezone.utc) - timedelta(days=30)
    ).consistent                                                # too young

    assert not rec.reconcile_after_restore(store).consistent    # restore: no writers


# -- an interrupted save leaves findings reconcile can see --------------------

def test_an_interrupted_save_is_reported_and_completed(store, monkeypatch):
    rec_ = _record("e9", "109", statements=[_stmt("e9"), _stmt("e9"), _stmt("e9")])
    calls = {"n": 0}
    real = store._upsert_bank_entry

    def flaky(*a, **kw):
        calls["n"] += 1
        if calls["n"] == 2:
            raise RuntimeError("crash between two writes")
        return real(*a, **kw)

    monkeypatch.setattr(store, "_upsert_bank_entry", flaky)
    with pytest.raises(RuntimeError):
        store.save_evaluation(rec_, project_id=store.pid)
    monkeypatch.setattr(store, "_upsert_bank_entry", real)
    # the users-side link was never written; give it back, as _seed_admin would
    store.conn.execute(
        "INSERT OR IGNORE INTO evaluation_projects (evaluation_id, project_id,"
        " added_at, added_by) VALUES ('e9', ?, now(), NULL)", [store.pid])
    r = rec.reconcile(store, min_age_s=0)
    kinds = _kinds(r)
    assert kinds.get("statement_missing") == 1, kinds
    assert kinds.get("bank_missing") == 1, kinds
    assert not r.consistent
    with pytest.raises(rec.ReconcileFailed):
        rec.assert_consistent(store, min_age_s=0)
    # default repair leaves it; the opt-in rule completes it from the payload
    rec.reconcile(store, min_age_s=0, mode="repair")
    assert not rec.reconcile(store, min_age_s=0).consistent
    out = rec.reconcile(store, min_age_s=0, mode="repair",
                        repair={"complete_saves"})
    assert {f.action for f in out.findings
            if f.kind in ("statement_missing", "bank_missing")} == {"completed"}
    assert rec.reconcile(store, min_age_s=0).consistent
    n = store.conn.execute("SELECT count(*) FROM grounded_statements WHERE "
                           "evaluation_id='e9'").fetchone()[0]
    assert n == 3


def test_a_reused_statement_needs_no_bank_row(store):
    s = _stmt("e8")
    s.origin = "bank"
    store.save_evaluation(_record("e8", "108", statements=[s]),
                          project_id=store.pid)
    assert rec.reconcile(store, min_age_s=0).consistent


# -- the route and the fail-closed rule ---------------------------------------

@pytest.fixture(params=["split", "single"])
def client(request, monkeypatch):
    if request.param == "split":
        monkeypatch.setenv("PONDER_SPLIT_DB", "1")
    else:
        monkeypatch.setenv("PONDER_SPLIT_DB", "0")
    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
        monkeypatch.setenv("PONDER_DATA_DIR", tmp)
        monkeypatch.setenv("PONDER_AUTH", "on")
        import importlib

        import backend.api.app as app_mod
        importlib.reload(app_mod)
        with TestClient(app_mod.app) as c:
            c.store = app_mod._store        # type: ignore[attr-defined]
            yield c


def test_the_route_is_gated_with_a_named_refusal(client):
    admin = _admin(client)
    pid = _a_project(client, admin)
    _uid, member = _make_user(client, admin, "m@x.org", "Mo",
                              rights="full", project_id=pid)
    r = client.get("/admin/reconcile", headers=member)
    assert r.status_code == 403
    assert "integrity" in r.json()["detail"] and "system administrators" in r.json()["detail"]
    assert client.post("/admin/reconcile/repair", headers=member, json={}
                       ).status_code == 403
    assert client.get("/admin/reconcile").status_code in (401, 403)
    ok = client.get("/admin/reconcile?min_age_s=0", headers=admin)
    assert ok.status_code == 200, ok.text
    assert ok.json()["consistent"] is True


def test_the_repair_route_removes_a_dangling_link_and_audits_it(client):
    admin = _admin(client)
    pid = _a_project(client, admin)
    client.store.conn.execute(
        "INSERT INTO evaluation_projects (evaluation_id,project_id,added_at,"
        "added_by) VALUES ('ghost',?,now(),NULL)", [pid])
    out = client.post("/admin/reconcile/repair", headers=admin,
                      json={"min_age_s": 0, "repair": ["dangling_links"]})
    assert out.status_code == 200, out.text
    assert out.json()["repaired"] == 1
    bad = client.post("/admin/reconcile/repair", headers=admin,
                      json={"repair": ["wipe"]})
    assert bad.status_code == 400
    audit = client.get("/admin/audit", headers=admin).json()
    assert "reconcile.repair" in str(audit)


def test_the_backup_route_is_gated_and_writes_a_set(client):
    admin = _admin(client)
    pid = _a_project(client, admin)
    _uid, member = _make_user(client, admin, "m2@x.org", "Mo",
                              rights="full", project_id=pid)
    r = client.post("/admin/backup", headers=member, json={})
    assert r.status_code == 403 and "integrity" in r.json()["detail"]
    ok = client.post("/admin/backup", headers=admin, json={})
    assert ok.status_code == 200, ok.text
    assert any(n.endswith(".duckdb") for n in ok.json()["files"])


def test_an_assessment_without_a_link_is_invisible(client):
    admin = _admin(client)
    pid = _a_project(client, admin)
    uid, member = _make_user(client, admin, "m3@x.org", "Mo",
                             rights="full", project_id=pid)
    st = client.store
    st.save_evaluation(_record("e-hidden", "300", statements=[_stmt("e-hidden")]),
                       project_id=pid)
    assert client.get("/evaluation/e-hidden", headers=member).status_code == 200
    st.conn.execute("DELETE FROM evaluation_projects WHERE evaluation_id='e-hidden'")
    assert client.get("/evaluation/e-hidden", headers=member).status_code == 404
    assert "e-hidden" not in [r["id"] for r in st.list_all_evaluations(project_ids=[pid])]
    assert st.list_evaluations_for_ker("300", project_ids=[pid]) == []
    # an unrestricted caller still lists it, and reconcile names it
    assert "e-hidden" in [r["id"] for r in st.list_all_evaluations()]
    assert rec.reconcile(st, min_age_s=0).counts["unlinked_assessment"] == 1


def test_admin_deletes_leave_no_orphans_and_span_no_transaction(client):
    admin = _admin(client)
    pid = _a_project(client, admin)
    st = client.store
    for eid, ker in (("ea", "401"), ("eb", "402")):
        st.save_evaluation(_record(eid, ker, statements=[_stmt(eid)]),
                           project_id=pid)
    st.save_corpus_manifest("ea", [{"rank": 1, "source": "epmc-search",
                                    "fulltext_status": "retrieved"}])
    assert client.delete("/admin/evaluations/ea", headers=admin).status_code == 200
    assert client.delete("/admin/kers/402", headers=admin).status_code == 200
    r = rec.reconcile(st, min_age_s=0)
    assert r.consistent
    assert st.conn.execute("SELECT count(*) FROM corpus_manifest").fetchone()[0] == 0
    assert r.counts["bank_survivor"] == 2
