"""Deleting a KER assessment, a key event assessment or an AOP, and deleting a project.

The three levels are independent; a project's deletion removes only the private
items that belong to it alone. Sharing is left off (the default), so the stored
level is what decides, not the effective one.
"""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from backend.models.aop import (Adjacency, AopEvaluationRecord, AopKerLink,
                                LinkStatus)
from backend.store import entities_db
from backend.store.aop_db import AopStore
from tests.unit.test_project_privacy import _aop_row, _member, world  # noqa: F401
from tests.unit.test_statement_bank import _record


def _project(world, name, owner_id):
    return world["c"].post("/admin/projects", headers=world["admin"],
                           json={"name": name, "owner_id": owner_id}).json()["id"]


def _ke(world, ke_eval_id, project, added_by=None):
    conn = world["store"].conn
    conn.execute(
        "INSERT INTO ke_evaluations (id,ke_id,version,snapshot_ver,complete,"
        "payload,created_at) VALUES (?, '1496',1,'t',FALSE,'{}',?)",
        [ke_eval_id, datetime.now(timezone.utc).replace(tzinfo=None)])
    entities_db.add_item_to_project(conn, project_id=project, kind="ke_eval",
                                    item_id=ke_eval_id, added_by=added_by)
    return ke_eval_id


def _ker(world, eval_id, project, added_by=None):
    world["store"].save_evaluation(_record(eval_id, "1198"), project_id=project)
    world["store"].conn.execute(
        "UPDATE evaluation_projects SET added_by=? WHERE evaluation_id=?",
        [added_by, eval_id])
    return eval_id


def _aop_with_ker(world, aop_eval_id, ker_eval_id, project):
    record = AopEvaluationRecord(
        id=aop_eval_id, aop_id="277", title="T", ker_links=[AopKerLink(
            ker_id="1198", adjacency=Adjacency.ADJACENT, evaluation_id=ker_eval_id,
            status=LinkStatus.DONE)])
    AopStore(world["store"]).save(record)
    entities_db.add_item_to_project(world["store"].conn, project_id=project,
                                    kind="aop_eval", item_id=aop_eval_id,
                                    allow_share=True)


def _count(world, table, col, value):
    return world["store"].conn.execute(
        f"SELECT COUNT(*) FROM {table} WHERE {col}=?", [value]).fetchone()[0]


@pytest.fixture()
def mine(world):
    """A project owned by the ordinary user 'owner', who is not an administrator."""
    return _project(world, "Mine", world["owner_id"])


# ── who may delete ───────────────────────────────────────────────────────────

def test_the_project_owner_may_delete_a_key_event_assessment(world, mine):
    _ke(world, "KE-1", mine)
    r = world["c"].delete("/items/ke_eval/KE-1", headers=world["owner"])
    assert r.status_code == 200, r.text
    assert _count(world, "ke_evaluations", "id", "KE-1") == 0
    assert _count(world, "project_items", "item_id", "KE-1") == 0


def test_the_author_may_delete_without_owning_the_project(world, mine):
    author_id, author = _member(world["c"], world["admin"], "author@example.test")
    world["c"].post(f"/admin/projects/{mine}/members", headers=world["admin"],
                    json={"user_id": author_id, "rights": "full"})
    _ke(world, "KE-2", mine, added_by=author_id)
    assert world["c"].delete("/items/ke_eval/KE-2", headers=author).status_code == 200


def test_a_member_who_is_neither_owner_nor_author_is_refused(world, mine):
    other_id, other = _member(world["c"], world["admin"], "member@example.test")
    world["c"].post(f"/admin/projects/{mine}/members", headers=world["admin"],
                    json={"user_id": other_id, "rights": "full"})
    _ke(world, "KE-3", mine, added_by=world["owner_id"])
    assert world["c"].delete("/items/ke_eval/KE-3", headers=other).status_code == 403
    assert _count(world, "ke_evaluations", "id", "KE-3") == 1


def test_a_stranger_gets_the_same_404_as_for_a_missing_id(world, mine):
    _ke(world, "KE-4", mine)
    gone = world["c"].delete("/items/ke_eval/NOPE", headers=world["outsider"])
    held = world["c"].delete("/items/ke_eval/KE-4", headers=world["outsider"])
    assert gone.status_code == held.status_code == 404
    assert _count(world, "ke_evaluations", "id", "KE-4") == 1


def test_an_administrator_may_delete(world, mine):
    _ke(world, "KE-5", mine)
    assert world["c"].delete("/items/ke_eval/KE-5",
                             headers=world["admin"]).status_code == 200


def test_an_assessment_is_authored_by_the_person_who_ran_it(world):
    from backend.api.caller_key import CURRENT_USER_ID
    token = CURRENT_USER_ID.set(world["owner_id"])
    try:
        world["store"].save_evaluation(_record("EV-RAN", "1198"),
                                       project_id=world["pid"])
    finally:
        CURRENT_USER_ID.reset(token)
    row = world["store"].conn.execute(
        "SELECT added_by FROM evaluation_projects WHERE evaluation_id='EV-RAN'"
    ).fetchone()
    assert row[0] == world["owner_id"]


# ── the levels are independent ───────────────────────────────────────────────

def test_deleting_a_ker_leaves_the_aop_which_still_loads_with_the_link_unassessed(
        world, mine):
    _ker(world, "EV-K", mine)
    _aop_with_ker(world, "AE-K", "EV-K", mine)
    _ke(world, "KE-K", mine)
    r = world["c"].delete("/items/evaluation/EV-K", headers=world["owner"])
    assert r.status_code == 200, r.text
    assert _count(world, "evaluations", "id", "EV-K") == 0
    assert _count(world, "evaluation_projects", "evaluation_id", "EV-K") == 0
    assert _count(world, "aop_evaluations", "id", "AE-K") == 1
    assert _count(world, "ke_evaluations", "id", "KE-K") == 1
    link = AopStore(world["store"]).get("AE-K").ker_links[0]
    assert link.evaluation_id is None and link.status == LinkStatus.PENDING
    assert world["c"].get("/aop/AE-K/assessment", headers=world["owner"]).status_code == 200


def test_deleting_an_aop_leaves_its_kers_and_key_events(world, mine):
    _ker(world, "EV-A", mine)
    _aop_with_ker(world, "AE-A", "EV-A", mine)
    _ke(world, "KE-A", mine)
    assert world["c"].delete("/items/aop_eval/AE-A",
                             headers=world["owner"]).status_code == 200
    assert _count(world, "aop_evaluations", "id", "AE-A") == 0
    assert _count(world, "aop_ker_links", "aop_eval_id", "AE-A") == 0
    assert _count(world, "evaluations", "id", "EV-A") == 1
    assert _count(world, "ke_evaluations", "id", "KE-A") == 1


def test_deleting_a_key_event_leaves_kers_and_aops(world, mine):
    _ker(world, "EV-B", mine)
    _aop_with_ker(world, "AE-B", "EV-B", mine)
    _ke(world, "KE-B", mine)
    assert world["c"].delete("/items/ke_eval/KE-B",
                             headers=world["owner"]).status_code == 200
    assert _count(world, "evaluations", "id", "EV-B") == 1
    assert _count(world, "aop_evaluations", "id", "AE-B") == 1
    assert AopStore(world["store"]).get("AE-B").ker_links[0].evaluation_id == "EV-B"


def test_an_aop_is_found_by_its_pa_code(world, mine):
    _aop_row(world, "PA0042", "AE-PA", project=mine)
    assert world["c"].delete("/items/aop_eval/PA0042",
                             headers=world["owner"]).status_code == 200
    assert _count(world, "aop_evaluations", "id", "AE-PA") == 0


# ── the state the pages read ─────────────────────────────────────────────────

def test_the_state_route_reports_level_and_rights(world, mine):
    _ker(world, "EV-S", mine)
    world["store"].conn.execute("UPDATE evaluations SET visibility='private' WHERE id='EV-S'")
    mine_state = world["c"].get("/items/evaluation/EV-S", headers=world["owner"]).json()
    assert mine_state["visibility"] == "private" and mine_state["can_manage"] is True
    assert world["c"].get("/items/evaluation/EV-S",
                          headers=world["outsider"]).status_code == 404


# ── deleting a project ───────────────────────────────────────────────────────

def _delete_project(world, pid):
    r = world["c"].delete(f"/admin/projects/{pid}", headers=world["admin"])
    assert r.status_code == 200, r.text
    return r.json()["items"]


def test_a_private_item_that_belongs_only_to_the_project_is_deleted(world, mine):
    _ker(world, "EV-P", mine)
    world["store"].conn.execute("UPDATE evaluations SET visibility='private' WHERE id='EV-P'")
    _ke(world, "KE-P", mine)
    world["store"].conn.execute("UPDATE ke_evaluations SET visibility='private' WHERE id='KE-P'")
    counts = _delete_project(world, mine)
    assert counts["deleted"] == 2
    assert _count(world, "evaluations", "id", "EV-P") == 0
    assert _count(world, "ke_evaluations", "id", "KE-P") == 0


def test_a_shared_item_stays_and_moves_to_legacy(world, mine):
    _ker(world, "EV-SH", mine)           # inherit: it follows the project, so it is shared
    legacy = world["store"].conn.execute(
        "SELECT id FROM projects WHERE name='Legacy'").fetchone()[0]
    counts = _delete_project(world, mine)
    assert counts["kept"] == 1
    assert world["store"].projects_of_evaluation("EV-SH") == [legacy]


def test_a_private_item_also_held_by_another_project_only_loses_the_link(world, mine):
    _ker(world, "EV-TWO", mine)
    world["store"].conn.execute("UPDATE evaluations SET visibility='private' WHERE id='EV-TWO'")
    world["store"].set_evaluation_projects("EV-TWO", [mine, world["pid"]], allow_share=True)
    counts = _delete_project(world, mine)
    assert counts["unlinked"] == 1
    assert world["store"].projects_of_evaluation("EV-TWO") == [world["pid"]]


def test_deleting_a_project_deletes_a_private_ker_and_the_aop_that_listed_it_survives(
        world, mine):
    other = world["pid"]
    _ker(world, "EV-X", mine)
    world["store"].conn.execute("UPDATE evaluations SET visibility='private' WHERE id='EV-X'")
    _aop_with_ker(world, "AE-X", "EV-X", other)
    _delete_project(world, mine)
    assert _count(world, "evaluations", "id", "EV-X") == 0
    link = AopStore(world["store"]).get("AE-X").ker_links[0]
    assert link.evaluation_id is None
    assert _count(world, "aop_evaluations", "id", "AE-X") == 1


# ── the lists tell the interface who may edit ────────────────────────────────

def test_the_lists_carry_can_manage_for_owner_and_not_for_a_plain_member(world, mine):
    _aop_row(world, "PA0050", "AE-L", project=mine)
    _ke(world, "KE-L", mine)
    plain_id, plain = _member(world["c"], world["admin"], "plain@example.test")
    world["c"].post(f"/admin/projects/{mine}/members", headers=world["admin"],
                    json={"user_id": plain_id, "rights": "full"})
    as_owner = {r["id"]: r["can_manage"]
                for r in world["c"].get("/aops", headers=world["owner"]).json()}
    as_plain = {r["id"]: r["can_manage"]
                for r in world["c"].get("/aops", headers=plain).json()}
    assert as_owner["AE-L"] is True and as_plain["AE-L"] is False
