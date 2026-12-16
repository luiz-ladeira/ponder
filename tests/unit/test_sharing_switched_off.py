"""QL-1 (2026-12-16): sharing beyond a project is switched off.

Nothing is readable by a non-member. Rows already marked platform or public stay
stored and behave as private. ``PONDER_ENABLE_SHARING=1`` brings the mechanism
back (covered by the privacy test modules, which turn it on).
"""
from __future__ import annotations

import pytest

from backend.api import visibility as vis
from tests.unit.test_privacy_levels import _an_evaluation, world  # noqa: F401


def test_the_switch_is_off_by_default_and_on_with_the_flag(monkeypatch):
    monkeypatch.delenv("PONDER_ENABLE_SHARING", raising=False)
    assert vis.sharing_enabled() is False
    monkeypatch.setenv("PONDER_ENABLE_SHARING", "1")
    assert vis.sharing_enabled() is True


@pytest.mark.parametrize("level", [vis.PLATFORM, vis.PUBLIC])
def test_a_stored_open_level_behaves_as_private(world, level):          # noqa: F811
    store = world["app"]._store
    store.conn.execute("UPDATE projects SET visibility=? WHERE id=?",
                       [level, world["pid"]])
    eid = _an_evaluation(world, visibility=level)
    assert vis.project_visibility(store.conn, world["pid"]) == vis.PRIVATE
    assert vis.effective(store.conn, project_ids=[world["pid"]], table="evaluations",
                         item_id=eid) == vis.PRIVATE
    assert vis.may_read(level, object()) is False


@pytest.mark.parametrize("level", [vis.PLATFORM, vis.PUBLIC])
def test_a_non_member_reads_nothing_of_a_project_marked_open(world, level):   # noqa: F811
    c = world["c"]
    world["app"]._store.conn.execute(
        "UPDATE projects SET visibility=? WHERE id=?", [level, world["pid"]])
    eid = _an_evaluation(world, visibility=level)
    for path in (f"/projects/{world['pid']}/aops", f"/projects/{world['pid']}/summary",
                 f"/evaluation/{eid}"):
        assert c.get(path, headers=world["outsider"]).status_code == 404, path
    # A member still reads their own project, and sees it as private.
    summary = c.get(f"/projects/{world['pid']}/summary", headers=world["owner"])
    assert summary.status_code == 200
    assert summary.json()["project"]["visibility"] == vis.PRIVATE
    assert summary.json()["sharing_enabled"] is False


@pytest.mark.parametrize("level", ["platform", "public"])
def test_no_route_will_set_a_project_or_item_open(world, level):        # noqa: F811
    c = world["c"]
    eid = _an_evaluation(world)
    r = c.patch(f"/projects/{world['pid']}/visibility", headers=world["admin"],
                json={"visibility": level})
    assert r.status_code == 400 and "switched off" in r.json()["detail"]
    r = c.patch(f"/evaluation/{eid}/visibility", headers=world["admin"],
                json={"visibility": level, "confirm_more_open": True})
    assert r.status_code == 400
    # Private is still accepted.
    assert c.patch(f"/projects/{world['pid']}/visibility", headers=world["admin"],
                   json={"visibility": "private"}).status_code == 200


def test_the_aop_assessment_needs_membership_of_a_project_holding_it(world):   # noqa: F811
    """GET /aop/{id}/assessment is 'read', no longer 'approved'."""
    from backend.api.aop_policy import AOP_ROUTE_POLICY as AOP_POLICY
    assert AOP_POLICY[("GET", "/aop/{aop_eval_id}/assessment")] == "read"
    # An approved user outside every project holding it is told it does not exist.
    import json
    from datetime import datetime, timezone

    from backend.store import entities_db
    conn = world["app"]._store.conn
    conn.execute(
        "INSERT INTO aop_evaluations (id,aop_id,version,snapshot_ver,payload,"
        "created_at) VALUES (?,?,?,?,?,?)",
        ["AE-1", "1", 1, "t", json.dumps({"title": "T"}), datetime.now(timezone.utc)])
    entities_db.add_item_to_project(conn, project_id=world["pid"], kind="aop_eval",
                                    item_id="AE-1", allow_share=True)
    r = world["c"].get("/aop/AE-1/assessment", headers=world["outsider"])
    assert r.status_code == 404
