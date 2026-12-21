"""NP-01, NP-02, NP-05 and NP-06. Who may read something that is not theirs.

The owner's decision REVERSES the plan's rule on one point and the tests say so
plainly: a component may be set MORE OPEN than the project it sits in, with an
explicit confirmation that is recorded. The plan said the opposite. The rule
tested here is the owner's.

The second property is the one that makes a privacy control worth having: it is
decided in the policy middleware, once, for every route. A level the interface
honours and the server does not is a lock drawn on the door.
"""
from __future__ import annotations

import os
import tempfile
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from backend.api import visibility as vis
from backend.store import accounts as acc


@pytest.fixture(autouse=True)
def _sharing_on(monkeypatch):
    """These tests cover the kept sharing mechanism (QL-1: off by default)."""
    monkeypatch.setenv("PONDER_ENABLE_SHARING", "1")


@pytest.fixture()
def world(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
        monkeypatch.setenv("PONDER_DATA_DIR", tmp)
        monkeypatch.setenv("PONDER_ADMIN_EMAIL", "root@example.test")
        monkeypatch.setenv("PONDER_ADMIN_PASSWORD", "seededadminpassword")
        monkeypatch.setenv("PONDER_THROTTLE", "off")
        import importlib

        import backend.api.app as app_mod
        importlib.reload(app_mod)
        with TestClient(app_mod.app) as c:
            admin = _login(c, "root@example.test", "seededadminpassword")
            root = _uid(c, admin, "root@example.test")
            owner_id, owner = _member(c, admin, "owner@example.test")
            out_id, outsider = _member(c, admin, "out@example.test")
            pid = c.post("/admin/projects", headers=admin,
                         json={"name": "Owned", "owner_id": root}).json()["id"]
            c.post(f"/admin/projects/{pid}/members", headers=admin,
                   json={"user_id": owner_id, "rights": acc.FULL})
            yield {"app": app_mod, "c": c, "admin": admin, "pid": pid,
                   "owner": owner, "owner_id": owner_id,
                   "outsider": outsider, "out_id": out_id}


def _login(c, email, password, **kw):
    r = c.post("/auth/login", json={"email": email, "password": password, **kw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _uid(c, admin, email):
    for u in c.get("/admin/overview", headers=admin).json()["users"]:
        if u["email"] == email:
            return u["id"]
    raise AssertionError(email)


def _member(c, admin, email):
    c.post("/admin/users", headers=admin,
           json={"name": email.split("@")[0], "email": email,
                 "password": "memberpassword1", "role": "user"})
    uid = _uid(c, admin, email)
    c.patch(f"/admin/users/{uid}", headers=admin,
            json={"password": "memberpassword1"})
    return uid, _login(c, email, "memberpassword1")


def _an_evaluation(world, eval_id="EV-1", visibility=None):
    """A row in ``evaluations`` placed in the project, written the long way.

    DELETE then INSERT rather than INSERT OR REPLACE: ``evaluations`` has more
    than one unique constraint and DuckDB refuses the upsert without a named
    conflict target.
    """
    store = world["app"]._store
    store.conn.execute("DELETE FROM evaluations WHERE id=?", [eval_id])
    store.conn.execute(
        "INSERT INTO evaluations (id, ker_id, version, snapshot_ver, payload, "
        "created_at, visibility) VALUES (?,?,?,?,?,?,?)",
        [eval_id, "1688", 1, "test", "{}", datetime.now(timezone.utc),
         visibility])
    store.conn.execute(
        "DELETE FROM evaluation_projects WHERE evaluation_id=?", [eval_id])
    store.conn.execute(
        "INSERT INTO evaluation_projects VALUES (?,?,?,?)",
        [eval_id, world["pid"], datetime.now(timezone.utc), None])
    return eval_id


# ── the level comparison itself ──────────────────────────────────────────────

def test_an_absent_level_reads_as_private(world):
    assert vis.project_visibility(world["app"]._store.conn,
                                  world["pid"]) == vis.PRIVATE


def test_the_most_open_project_wins_for_a_shared_component(world):
    """NP-02 asks for this rule to be documented and tested.

    A component in several projects is readable by members of any of them, so
    taking the most restrictive parent would promise a confidentiality the
    membership rule does not give.
    """
    store = world["app"]._store
    second = world["c"].post("/admin/projects", headers=world["admin"],
                             json={"name": "Open one",
                                   "owner_id": world["owner_id"]}).json()["id"]
    store.conn.execute("UPDATE projects SET visibility=? WHERE id=?",
                       [vis.PLATFORM, second])
    level = vis.effective(store.conn, project_ids=[world["pid"], second])
    assert level == vis.PLATFORM


def test_a_components_own_setting_wins_over_its_projects(world):
    store = world["app"]._store
    eid = _an_evaluation(world, visibility=vis.PLATFORM)
    assert vis.effective(store.conn, project_ids=[world["pid"]],
                         table="evaluations", item_id=eid) == vis.PLATFORM


# ── NP-01: enforcement in the middleware ─────────────────────────────────────

def test_a_private_project_is_invisible_to_a_non_member(world):
    assert world["c"].get(f"/projects/{world['pid']}/members",
                          headers=world["outsider"]).status_code == 404


def test_platform_lets_an_approved_non_member_read(world):
    c = world["c"]
    assert c.get(f"/projects/{world['pid']}/members",
                 headers=world["outsider"]).status_code == 404
    r = c.patch(f"/projects/{world['pid']}/visibility", headers=world["owner"],
                json={"visibility": vis.PLATFORM})
    assert r.status_code == 200, r.text
    # The interface calls it "Evidence" (owner, 2026-12-21), not "Evidence bank".
    assert "shared in Evidence whatever" in r.json()["note"]
    assert "Evidence bank" not in r.text
    assert c.get(f"/projects/{world['pid']}/summary",
                 headers=world["outsider"]).status_code == 200
    # Step 5: visibility shares the work, not the people; names stay with members.
    assert c.get(f"/projects/{world['pid']}/members",
                 headers=world["outsider"]).status_code == 404


def test_platform_does_not_let_a_non_member_write(world):
    """A privacy level is not a permissions level.

    ``platform`` means every approved user may READ. A level that silently
    granted authoring would be a privacy control that hands out write access.
    """
    c = world["c"]
    c.patch(f"/projects/{world['pid']}/visibility", headers=world["owner"],
            json={"visibility": vis.PLATFORM})
    eid = _an_evaluation(world)
    r = c.post(f"/evaluation/{eid}/reassess", headers=world["outsider"])
    assert r.status_code in (403, 404), r.status_code


def test_changing_a_project_level_writes_an_audit_row(world):
    c, admin = world["c"], world["admin"]
    c.patch(f"/projects/{world['pid']}/visibility", headers=world["owner"],
            json={"visibility": vis.PLATFORM})
    rows = c.get("/admin/audit", headers=admin,
                 params={"subject_id": world["pid"]}).json()["entries"]
    row = [r for r in rows if r["action"] == "visibility.change"][0]
    assert row["before"] == vis.PRIVATE and row["after"] == vis.PLATFORM


def test_a_non_member_cannot_change_a_projects_level(world):
    r = world["c"].patch(f"/projects/{world['pid']}/visibility",
                         headers=world["outsider"],
                         json={"visibility": vis.PLATFORM})
    assert r.status_code == 404


# ── NP-06: public is the tool administrator's ────────────────────────────────

def test_a_project_administrator_cannot_publish(world):
    r = world["c"].patch(f"/projects/{world['pid']}/visibility",
                         headers=world["owner"],
                         json={"visibility": vis.PUBLIC})
    assert r.status_code == 400
    assert "administrator" in r.json()["detail"]


def test_a_tool_administrator_can(world):
    r = world["c"].patch(f"/projects/{world['pid']}/visibility",
                         headers=world["admin"],
                         json={"visibility": vis.PUBLIC})
    assert r.status_code == 200, r.text
    assert r.json()["visibility"] == vis.PUBLIC


# ── NP-05: a component may be more open, with a confirmation ─────────────────

def test_more_open_than_the_project_needs_an_explicit_confirmation(world):
    """The owner's answer, which reverses the plan's text."""
    c = world["c"]
    eid = _an_evaluation(world)
    r = c.patch(f"/evaluation/{eid}/visibility", headers=world["owner"],
                json={"visibility": vis.PLATFORM})
    assert r.status_code == 400
    assert "confirm_more_open" in r.json()["detail"]

    ok = c.patch(f"/evaluation/{eid}/visibility", headers=world["owner"],
                 json={"visibility": vis.PLATFORM, "confirm_more_open": True})
    assert ok.status_code == 200, ok.text
    assert ok.json()["more_open_than_project"] is True


def test_the_confirmation_is_recorded_against_a_person(world):
    """A dialog is a thing that happened in a browser. The question a year
    later is who opened this."""
    c = world["c"]
    eid = _an_evaluation(world)
    c.patch(f"/evaluation/{eid}/visibility", headers=world["owner"],
            json={"visibility": vis.PLATFORM, "confirm_more_open": True})
    row = world["app"]._store.conn.execute(
        "SELECT visibility_confirmed_by, "
        "CAST(visibility_confirmed_at AS VARCHAR) "
        "FROM evaluations WHERE id=?", [eid]).fetchone()
    assert row[0] == world["owner_id"]
    assert row[1] is not None


def test_more_restrictive_needs_no_confirmation(world):
    c = world["c"]
    c.patch(f"/projects/{world['pid']}/visibility", headers=world["admin"],
            json={"visibility": vis.PLATFORM})
    eid = _an_evaluation(world)
    r = c.patch(f"/evaluation/{eid}/visibility", headers=world["owner"],
                json={"visibility": vis.PRIVATE})
    assert r.status_code == 200, r.text
    assert r.json()["more_open_than_project"] is False


def test_a_component_cannot_be_made_public_by_its_project_owner(world):
    c = world["c"]
    eid = _an_evaluation(world)
    r = c.patch(f"/evaluation/{eid}/visibility", headers=world["owner"],
                json={"visibility": vis.PUBLIC, "confirm_more_open": True})
    assert r.status_code == 400
    assert "administrator" in r.json()["detail"]


# ── NS-09 ────────────────────────────────────────────────────────────────────

def test_the_console_says_how_many_accounts_are_waiting(world):
    c, admin = world["c"], world["admin"]
    assert c.get("/admin/overview", headers=admin
                 ).json()["pending_accounts"] == 0
    c.patch(f"/admin/users/{world['out_id']}", headers=admin,
            json={"role": acc.PENDING})
    body = c.get("/admin/overview", headers=admin).json()
    assert body["pending_accounts"] == 1
    assert "waiting for approval" in body["pending_notice"]
