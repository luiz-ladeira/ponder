"""NA-05. An AOP belongs to a project, like everything else that holds work.

The gap this closes was documented rather than fixed: the policy middleware
could resolve a project from ``eval_id``, ``project_id`` and ``statement_id``,
and the AOP routes carry ``aop_eval_id``, which resolved to nothing. All
fourteen were therefore classified "any signed-in user", so every AOP in the
installation — including the titles of key events somebody had authored by hand
and not published — was readable by anyone who held an account anywhere in it.

``project_items`` is a join table rather than a column for the same reason
``evaluation_projects`` is one: the same pathway is legitimately worked on from
several projects, and a copy per project would give each its own drifting
assessment of the same biology.
"""
from __future__ import annotations

import os
import tempfile
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from backend.models.aop import AopEvaluationRecord
from backend.store import accounts as acc
from backend.store import entities_db
from backend.store.aop_db import AopStore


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
            out = {"app": app_mod, "c": c, "admin": admin, "root": root}
            for tag in ("a", "b"):
                uid, headers = _member(c, admin, f"{tag}@example.test")
                pid = c.post("/admin/projects", headers=admin,
                             json={"name": f"Project {tag.upper()}",
                                   "owner_id": root}).json()["id"]
                c.post(f"/admin/projects/{pid}/members", headers=admin,
                       json={"user_id": uid, "rights": acc.FULL})
                out[tag] = {"uid": uid, "headers": headers, "pid": pid}
            yield out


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


def _an_aop(world, project_id: str | None, aop_id="42", title="A pathway"):
    """An AOP evaluation row, optionally placed in a project."""
    store = world["app"]._store
    record = AopEvaluationRecord(
        id=acc.new_id(), aop_id=aop_id, title=title, version=1,
        snapshot_version="test", created_at=datetime.now(timezone.utc))
    AopStore(store).save(record)
    if project_id:
        entities_db.add_item_to_project(
            store.conn, project_id=project_id, kind="aop_eval",
            item_id=record.id, added_by=None)
    return record.id


# ── the three clauses of the Done when ───────────────────────────────────────

def test_a_non_member_gets_404_and_the_same_body_as_for_an_invented_id(world):
    aid = _an_aop(world, world["a"]["pid"])
    real = world["c"].get(f"/aop/{aid}", headers=world["b"]["headers"])
    invented = world["c"].get("/aop/no-such-aop-id",
                              headers=world["b"]["headers"])
    assert real.status_code == 404, real.text
    assert invented.status_code == 404
    assert real.json() == invented.json(), (
        "the refusal differs, so the route reports whether an id exists")


def test_a_member_of_project_a_cannot_read_an_aop_only_in_project_b(world):
    aid = _an_aop(world, world["b"]["pid"], aop_id="99")
    assert world["c"].get(f"/aop/{aid}",
                          headers=world["a"]["headers"]).status_code == 404
    assert world["c"].get(f"/aop/{aid}",
                          headers=world["b"]["headers"]).status_code == 200


def test_every_aop_route_has_a_policy_entry(world):
    from backend.api.policy import ROUTE_POLICY, is_exempt, iter_routes
    missing = [(m, p) for m, p, _ in iter_routes(world["app"].app)
               if p.startswith("/aop") and not is_exempt(p)
               and (m, p) not in ROUTE_POLICY]
    assert not missing, missing


# ── the properties that make the three above mean something ──────────────────

def test_the_list_route_shows_only_what_the_caller_may_open(world):
    """A list route names no resource, so the middleware cannot scope it.

    Returning the whole table leaks exactly what the read route was fixed to
    stop leaking, and more conveniently.
    """
    mine = _an_aop(world, world["a"]["pid"], aop_id="11", title="Mine")
    theirs = _an_aop(world, world["b"]["pid"], aop_id="22", title="Theirs")
    body = world["c"].get("/aops", headers=world["a"]["headers"])
    assert body.status_code == 200, body.text
    ids = {r["id"] for r in body.json()}
    assert mine in ids and theirs not in ids
    assert "Theirs" not in body.text, "a title leaked through the list route"


def test_each_listed_aop_names_the_project_it_sits_in(world):
    """The console opens an AOP inside its project, so the row must say which."""
    mine = _an_aop(world, world["a"]["pid"], aop_id="12", title="Mine")
    rows = world["c"].get("/aops", headers=world["a"]["headers"]).json()
    row = next(r for r in rows if r["id"] == mine)
    assert row["project_id"] == world["a"]["pid"] and row["project_name"]


def test_an_aop_in_no_project_is_refused_rather_than_open(world):
    """Unscoped must mean refused, not visible to everyone.

    This is the failure mode the default-deny table exists for, moved one layer
    down: a resource that resolves to no project has to be a 404, because the
    alternative — treating "no project" as "no restriction" — is how the whole
    AOP surface was open in the first place.
    """
    orphan = _an_aop(world, None, aop_id="77")
    assert world["c"].get(f"/aop/{orphan}",
                          headers=world["a"]["headers"]).status_code == 404


def test_the_backfill_puts_pre_existing_aops_in_legacy(world):
    """Scoping must not make somebody's existing work unreachable."""
    store = world["app"]._store
    orphan = _an_aop(world, None, aop_id="88")
    moved = entities_db.backfill_unassigned(
        store.conn, kind="aop_eval", table="aop_evaluations")
    assert moved >= 1
    legacy = store.conn.execute(
        "SELECT id FROM projects WHERE name='Legacy'").fetchone()[0]
    assert legacy in entities_db.projects_of_item(store.conn, "aop_eval",
                                                  orphan)
    # And running it again moves nothing.
    assert entities_db.backfill_unassigned(
        store.conn, kind="aop_eval", table="aop_evaluations") == 0


def test_an_admin_sees_every_aop(world):
    _an_aop(world, world["a"]["pid"], aop_id="31")
    _an_aop(world, world["b"]["pid"], aop_id="32")
    rows = world["c"].get("/aops", headers=world["admin"]).json()
    assert len(rows) >= 2


def test_the_read_capability_is_not_the_assess_capability(world):
    """Two axes, not one. A read-only member reads and does not rewrite."""
    uid, headers = _member(world["c"], world["admin"], "ro@example.test")
    world["c"].post(f"/admin/projects/{world['a']['pid']}/members",
                    headers=world["admin"],
                    json={"user_id": uid, "rights": acc.READ_ONLY})
    aid = _an_aop(world, world["a"]["pid"], aop_id="41")
    assert world["c"].get(f"/aop/{aid}", headers=headers).status_code == 200
    r = world["c"].put(f"/aop/{aid}/levels", headers=headers,
                       json={"placements": []})
    assert r.status_code == 403, r.status_code


# ── UX-06: a repeat assembly is a 409 that lists only VISIBLE versions ───────

def test_a_repeat_assembly_is_409_and_lists_only_versions_the_caller_may_open(world):
    """``list_for_aop`` is keyed on the AOP-Wiki id alone, so unfiltered it
    would hand project A's member the id of project B's version of the same AOP
    and offer a link that 404s."""
    mine = _an_aop(world, world["a"]["pid"], aop_id="77", title="Mine")
    theirs = _an_aop(world, world["b"]["pid"], aop_id="77", title="Theirs")
    r = world["c"].post("/aop/evaluate", json={"aop_id": "77"},
                        headers=world["a"]["headers"])
    assert r.status_code == 409, r.text
    detail = r.json()["detail"]
    assert detail["code"] == "aop_already_assembled"
    ids = {e["id"] for e in detail["evaluations"]}
    assert ids == {mine}
    assert theirs not in r.text, "an id from another project leaked"
    # Every id offered must actually open for this caller.
    for i in ids:
        assert world["c"].get(f"/aop/{i}",
                              headers=world["a"]["headers"]).status_code == 200


def test_an_admin_is_offered_every_version(world):
    a = _an_aop(world, world["a"]["pid"], aop_id="78")
    b = _an_aop(world, world["b"]["pid"], aop_id="78")
    r = world["c"].post("/aop/evaluate", json={"aop_id": "78"},
                        headers=world["admin"])
    assert r.status_code == 409
    assert {e["id"] for e in r.json()["detail"]["evaluations"]} == {a, b}
