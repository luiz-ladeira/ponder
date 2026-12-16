"""Project console, step 4: ``GET /projects/{id}/summary``.

Sections, per-rights actions, custom items (origin ponder, private), the
anonymised public demo and a query count that does not grow with the items.
"""
from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from backend.store import accounts as acc
from backend.store import entities_db
from tests.unit.test_project_privacy import (
    PII_NAME,
    _create_authored_ke,
    _login,
    _member,
    _uid,
)
from tests.unit.test_statement_bank import _record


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
            _, outsider = _member(c, admin, "out@example.test", name=PII_NAME)
            ro_id, reader = _member(c, admin, "reader@example.test")
            cur_id, curator = _member(c, admin, "cur@example.test")
            pid = c.post("/admin/projects", headers=admin,
                         json={"name": "Owned", "owner_id": root}).json()["id"]
            for uid, rights in ((owner_id, acc.FULL), (ro_id, acc.READ_ONLY),
                                (cur_id, acc.CURATOR)):
                c.post(f"/admin/projects/{pid}/members", headers=admin,
                       json={"user_id": uid, "rights": rights})
            yield {"app": app_mod, "c": c, "admin": admin, "pid": pid,
                   "owner": owner, "reader": reader, "curator": curator,
                   "outsider": outsider, "store": app_mod._store}


def _aop(world, n, aop_id="42"):
    conn = world["store"].conn
    eid = f"AE-{n}"
    conn.execute(
        "INSERT INTO aop_evaluations (id,aop_id,version,snapshot_ver,payload,"
        "created_at) VALUES (?,?,?,?,?,?)",
        [eid, aop_id, n, "test", json.dumps({
            "title": f"AOP {n}", "key_events": [{"role": "MIE"}, {"role": "AO"}],
            "ker_links": [{"ker_id": "1", "status": "pending"}]}),
         datetime.now(timezone.utc)])
    entities_db.add_item_to_project(conn, project_id=world["pid"],
                                    kind="aop_eval", item_id=eid,
                                    allow_share=True)


def _ker(world, n, ker_id=None):
    world["store"].save_evaluation(_record(f"EV-{n}", ker_id or str(1000 + n)),
                                   project_id=world["pid"])


def _summary(world, who="owner"):
    return world["c"].get(f"/projects/{world['pid']}/summary",
                          headers=world[who])


def test_sections_rows_and_ke_read_through_from_kers(world):
    _aop(world, 1)
    _ker(world, 1, "1688")
    body = _summary(world).json()
    assert body["project"]["name"] == "Owned"
    assert body["rights"] == "full" and body["is_owner"] is False
    aop = body["aops"][0]
    assert aop["ponder_id"] == "42" and aop["origin"] == "aopwiki"
    assert aop["title"] == "AOP 1" and aop["n_done"] == 0
    assert any("not assessed" in b for b in aop["blockers"])
    ker = body["kers"][0]
    assert ker["ponder_id"] == "1688" and ker["id"] == "EV-1"
    assert ker["last_run"] and ker["title"].count("→") == 1
    assert {k["ponder_id"] for k in body["kes"]} == {"ke1", "ke2"}
    for ke in body["kes"]:
        assert ke["from_kers"] == [{"evaluation_id": "EV-1", "ker_id": "1688"}]
        assert "run" not in ke["actions"] and "reassess" not in ke["actions"]


def test_actions_follow_the_rights_matrix(world):
    _ker(world, 1)
    acts = {who: set(_summary(world, who).json()["kers"][0]["actions"])
            for who in ("owner", "curator", "reader")}
    assert {"reassess", "review", "annotate", "override", "visualise", "export",
            "share"} <= acts["owner"]
    assert acts["curator"] == {"review", "annotate", "visualise", "export"}
    assert acts["reader"] == {"visualise", "export"}


def test_custom_items_show_origin_ponder_and_private(world):
    ke_id = _create_authored_ke(world)
    _ker(world, 2, "PR0001")
    body = _summary(world).json()
    ke = next(k for k in body["kes"] if k["ponder_id"] == ke_id)
    assert ke["origin"] == "ponder" and ke["visibility"] == "private"
    assert "edit" in ke["actions"]
    ker = next(k for k in body["kers"] if k["ponder_id"] == "PR0001")
    assert ker["origin"] == "ponder" and ker["own_visibility"] == "private"


def test_non_member_gets_404_and_platform_reader_only_reads(world):
    c, pid = world["c"], world["pid"]
    _ker(world, 1)
    assert _summary(world, "outsider").status_code == 404
    world["store"].conn.execute(
        "UPDATE projects SET visibility='platform' WHERE id=?", [pid])
    body = _summary(world, "outsider").json()
    assert set(body["kers"][0]["actions"]) <= {"visualise", "export"}
    assert body["project"]["owner_id"] is None and body["rights"] is None


def test_public_demo_is_anonymised(world):
    pid = world["pid"]
    conn = world["store"].conn
    conn.execute("UPDATE projects SET visibility='public', description=? "
                 "WHERE id=?", [f"Run by {PII_NAME}", pid])
    _ker(world, 1)
    r = _summary(world, "outsider")
    assert r.status_code == 200, r.text
    assert PII_NAME not in r.text
    body = r.json()
    assert body["project"].get("owner_id") is None
    assert set(body["kers"][0]["actions"]) <= {"visualise", "export"}
    # A write is still refused to a non-member of a public project.
    assert world["c"].patch(f"/projects/{pid}", headers=world["outsider"],
                            json={"name": "x"}).status_code in (403, 404)


class _Counting:
    def __init__(self, inner):
        self._inner, self.count = inner, 0

    def execute(self, *a, **k):
        self.count += 1
        return self._inner.execute(*a, **k)

    def __getattr__(self, name):
        return getattr(self._inner, name)


def _statements(world) -> int:
    world["c"].get(f"/projects/{world['pid']}/summary", headers=world["owner"])
    real = world["store"].conn
    counting = _Counting(real)
    world["store"]._local.cursor = counting
    try:
        assert _summary(world).status_code == 200
        return counting.count
    finally:
        world["store"]._local.cursor = real


def test_the_query_count_does_not_grow_with_the_items(world):
    _aop(world, 1)
    _ker(world, 1)
    few = _statements(world)
    for n in range(2, 14):
        _aop(world, n, aop_id=str(n))
        _ker(world, n)
        _create_authored_ke(world)
    assert _statements(world) == few


def test_private_items_are_hidden_from_a_non_member_reader(world):
    ke_id = _create_authored_ke(world)          # private by default
    world["store"].conn.execute(
        "UPDATE projects SET visibility='platform' WHERE id=?", [world["pid"]])
    pid = world["pid"]
    out = world["c"].get(f"/projects/{pid}/summary", headers=world["outsider"])
    assert ke_id not in out.text
    assert ke_id in _summary(world, "owner").text
    items = world["c"].get(f"/projects/{pid}/items", headers=world["outsider"])
    assert ke_id not in items.text
    items = world["c"].get(f"/projects/{pid}/items", headers=world["owner"])
    assert ke_id in items.text


def test_member_list_is_for_members_only(world):
    pid = world["pid"]
    world["store"].conn.execute(
        "UPDATE projects SET visibility='platform' WHERE id=?", [pid])
    assert world["c"].get(f"/projects/{pid}/members",
                          headers=world["outsider"]).status_code == 404
    assert world["c"].get(f"/projects/{pid}/members",
                          headers=world["reader"]).status_code == 200


def test_evaluate_needs_a_project_and_own_authored_ids(world):
    c, admin = world["c"], world["admin"]
    owner_id = next(u["id"] for u in c.get("/admin/overview", headers=admin)
                    .json()["users"] if u["email"] == "owner@example.test")
    other = c.post("/admin/projects", headers=admin,
                   json={"name": "Second", "owner_id": owner_id}).json()["id"]
    # In two projects with no header: refused before anything is minted.
    spec = {"custom_ker": {"upstream": {"origin": "custom"},
                           "downstream": {"origin": "custom"}}}
    r = c.post("/evaluate", headers=world["owner"], json=spec)
    assert r.status_code == 400 and "project" in r.text.lower()
    # A member of another project cannot name this project's authored KE.
    ke_id = _create_authored_ke(world)
    _, stranger = _member(c, admin, "stranger@example.test")
    sid = next(u["id"] for u in c.get("/admin/overview", headers=admin)
               .json()["users"] if u["email"] == "stranger@example.test")
    c.post(f"/admin/projects/{other}/members", headers=admin,
           json={"user_id": sid, "rights": acc.FULL})
    spec["custom_ker"]["upstream"]["authored_id"] = ke_id
    r = c.post("/evaluate", json=spec, headers=stranger)
    assert r.status_code == 404 and "your projects" in r.text, r.text
