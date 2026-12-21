"""POST /projects with visibility and members, and GET /people/known.

A creator may add only people they already share a project with, at read_only
or curator. Every refused person gets the same answer, and a refusal leaves no
project behind.
"""
from __future__ import annotations

import os
import tempfile

import pytest
from fastapi.testclient import TestClient

from backend.store import accounts as acc
from tests.unit.test_project_privacy import _login, _member


@pytest.fixture()
def world(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
        monkeypatch.setenv("PONDER_DATA_DIR", tmp)
        monkeypatch.setenv("PONDER_ADMIN_EMAIL", "root@example.test")
        monkeypatch.setenv("PONDER_ADMIN_PASSWORD", "seededadminpassword")
        monkeypatch.setenv("PONDER_THROTTLE", "off")
        monkeypatch.setenv("PONDER_ENABLE_SHARING", "1")
        import importlib

        import backend.api.app as app_mod
        importlib.reload(app_mod)
        with TestClient(app_mod.app) as c:
            admin = _login(c, "root@example.test", "seededadminpassword")
            me_id, me = _member(c, admin, "me@example.test")
            mate_id, _ = _member(c, admin, "mate@example.test", name="Mate")
            stranger_id, _ = _member(c, admin, "str@example.test")
            reader_id, _ = _member(c, admin, "rdr@example.test")
            shared = c.post("/admin/projects", headers=admin,
                            json={"name": "Shared", "owner_id": me_id}).json()["id"]
            c.post(f"/admin/projects/{shared}/members", headers=admin,
                   json={"user_id": mate_id, "rights": acc.CURATOR})
            # A platform-visible project the stranger owns: reading it through
            # visibility does not make its people known to me.
            other = c.post("/admin/projects", headers=admin,
                           json={"name": "Open", "owner_id": stranger_id}).json()["id"]
            assert c.patch(f"/projects/{other}/visibility", headers=admin,
                           json={"visibility": "platform"}).status_code == 200
            yield {"c": c, "admin": admin, "me": me, "me_id": me_id,
                   "mate_id": mate_id, "stranger_id": stranger_id,
                   "reader_id": reader_id, "shared": shared,
                   "store": app_mod._store}


def _count(world):
    return world["store"].conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0]


def _create(world, **body):
    return world["c"].post("/projects", headers=world["me"],
                           json={"name": "New", **body})


def test_known_people_lists_only_shared_people_without_emails(world):
    r = world["c"].get("/people/known", headers=world["me"])
    assert r.status_code == 200
    people = r.json()["people"]
    assert [p["id"] for p in people] == [world["mate_id"]]
    assert set(people[0]) == {"id", "name", "affiliation"}
    assert "@" not in r.text


def test_creation_adds_a_shared_person_and_audits(world):
    r = _create(world, members=[{"user_id": world["mate_id"], "rights": "read_only"}])
    assert r.status_code == 200, r.text
    body = r.json()
    rights = {m["user_id"]: m["rights"] for m in body["members"]}
    assert rights == {world["me_id"]: acc.FULL, world["mate_id"]: acc.READ_ONLY}
    assert world["store"].rights_for(world["mate_id"], body["id"]) == acc.READ_ONLY
    audit = world["c"].get("/admin/audit", headers=world["admin"]).json()["entries"]
    grants = [e for e in audit if e["action"] == "membership.grant"
              and e["subject_id"] == f"{body['id']}:{world['mate_id']}"]
    assert len(grants) == 1 and grants[0]["note"] == "at creation by owner"
    assert sum(1 for e in audit if e["action"] == "project.create"
               and e["subject_id"] == body["id"]) == 1


def test_stranger_and_nonexistent_id_get_identical_refusals_and_no_project(world):
    before = _count(world)
    a = _create(world, members=[{"user_id": world["stranger_id"], "rights": "read_only"}])
    b = _create(world, members=[{"user_id": "no-such-id", "rights": "read_only"}])
    assert a.status_code == b.status_code == 400
    assert a.content == b.content
    assert "share a project with" in a.text
    # One bad entry among good ones stops the lot.
    c = _create(world, members=[{"user_id": world["mate_id"], "rights": "curator"},
                                {"user_id": world["stranger_id"], "rights": "curator"}])
    assert c.status_code == 400 and c.content == a.content
    assert _count(world) == before


def test_full_rights_and_too_many_members_are_refused(world):
    before = _count(world)
    assert _create(world, members=[{"user_id": world["mate_id"],
                                    "rights": "full"}]).status_code == 400
    assert _create(world, members=[{"user_id": world["mate_id"],
                                    "rights": "read_only"}] * 21).status_code == 400
    assert _count(world) == before


@pytest.mark.parametrize("change", [{"role": "pending"}, {"role": "rejected"},
                                    {"disabled": True}])
def test_unapproved_or_disabled_people_are_not_offered_or_accepted(world, change):
    world["c"].patch(f"/admin/users/{world['mate_id']}", headers=world["admin"],
                     json=change)
    assert world["c"].get("/people/known", headers=world["me"]).json()["people"] == []
    r = _create(world, members=[{"user_id": world["mate_id"], "rights": "read_only"}])
    assert r.status_code == 400 and "share a project with" in r.text


def test_erased_account_is_refused(world):
    world["c"].delete(f"/admin/users/{world['mate_id']}", headers=world["admin"])
    r = _create(world, members=[{"user_id": world["mate_id"], "rights": "read_only"}])
    assert r.status_code == 400 and "share a project with" in r.text


def test_platform_visibility_is_applied_and_audited(world):
    r = _create(world, visibility="platform")
    assert r.status_code == 200, r.text
    pid = r.json()["id"]
    assert r.json()["visibility"] == "platform"
    assert world["store"].conn.execute(
        "SELECT visibility FROM projects WHERE id=?", [pid]).fetchone()[0] == "platform"
    audit = world["c"].get("/admin/audit", headers=world["admin"]).json()["entries"]
    assert any(e["action"] == "visibility.change" and e["subject_id"] == pid
               and e["after"] == "platform" for e in audit)


def test_default_is_private_and_public_or_bad_levels_leave_no_project(world):
    assert _create(world).json()["visibility"] == "private"
    before = _count(world)
    assert _create(world, visibility="public").status_code == 400
    assert _create(world, visibility="nonsense").status_code == 400
    assert _count(world) == before
