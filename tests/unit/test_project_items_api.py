"""What a project holds, in one request (NA-16).

The three clauses:

* one request lists N AOPs with their counts and export readiness;
* the query count does not grow with N;
* a non-member gets 404.

``project_items`` is NA-05's table and that lane has not merged, so the rows
are created here through ``_project_items_fixture``, which quotes that
module's DDL and defers to the module when it is present. Declared in the
lane report as a substitution.
"""
from __future__ import annotations

import os
import tempfile
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from backend.models.aop import (
    Adjacency,
    AopEvaluationRecord,
    AopKerLink,
    AopKeyEvent,
    KeyEventRole,
    LinkStatus,
)
from backend.models.xsd_types import KeyEventStructure
from backend.store.aop_db import AopStore

from ._project_items_fixture import add_item, ensure_project_items


@pytest.fixture()
def client(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
        monkeypatch.setenv("PONDER_DATA_DIR", tmp)
        monkeypatch.setenv("PONDER_AUTH", "on")
        import importlib

        import backend.api.app as app_mod
        importlib.reload(app_mod)
        with TestClient(app_mod.app) as c:
            c.app_mod = app_mod               # type: ignore[attr-defined]
            c.store = app_mod._store          # type: ignore[attr-defined]
            ensure_project_items(c.store.conn)
            yield c


def _login(c, email, password):
    r = c.post("/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _admin(c):
    return _login(c, "admin@ponder.test", "ponder-test-admin-pw")


def _a_project(c, admin, name="Thyroid AOPs"):
    r = c.post("/admin/projects", headers=admin, json={"name": name})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def _a_user(c, admin, email="other@x.org"):
    r = c.post("/admin/users", headers=admin, json={
        "name": "Other", "email": email, "password": "longenough1",
        "affiliation": "ULi\u00e8ge"})
    assert r.status_code == 200, r.text
    h = _login(c, email, "longenough1")
    c.post("/auth/password", headers=h,
           json={"current_password": "longenough1", "new_password": "theirown123"})
    return r.json()["id"], _login(c, email, "theirown123")


def _an_aop(c, project_id, eval_id, *, assessed=True, aop_id="42"):
    def ke(local, title, role, level):
        return AopKeyEvent(
            structure=KeyEventStructure(id=local, title=title,
                                        short_name=title[:40], description=".",
                                        biological_organization_level=level),
            role=role)

    record = AopEvaluationRecord(
        id=eval_id, aop_id=aop_id, title=f"AOP {eval_id}",
        key_events=[ke("k1", "Up", KeyEventRole.MIE, "Molecular"),
                    ke("k2", "Dn", KeyEventRole.AO, "Organ")],
        ker_links=[AopKerLink(
            ker_id=f"r-{eval_id}", upstream_ke_id="k1", downstream_ke_id="k2",
            adjacency=Adjacency.ADJACENT, title="Up leads to Dn",
            status=LinkStatus.DONE if assessed else LinkStatus.PENDING,
            evaluation_id=f"e-{eval_id}" if assessed else None)])
    AopStore(c.store).save(record)
    add_item(c.store.conn, project_id=project_id, kind="aop_eval",
             item_id=eval_id, added_by="admin")
    return eval_id


class _CountingConn:
    """A connection that counts the statements a request issues."""

    def __init__(self, inner):
        self._inner = inner
        self.count = 0

    def execute(self, *args, **kwargs):
        self.count += 1
        return self._inner.execute(*args, **kwargs)

    def __getattr__(self, name):
        return getattr(self._inner, name)


# ── Done when 1: one request, with counts and export readiness ───────────────

def test_one_request_lists_the_aops_with_counts_and_readiness(client):
    admin = _admin(client)
    pid = _a_project(client, admin)
    _an_aop(client, pid, "aop-1", assessed=True)
    _an_aop(client, pid, "aop-2", assessed=False)

    r = client.get(f"/projects/{pid}/aops", headers=admin)
    assert r.status_code == 200, r.text
    payload = r.json()
    assert payload["count"] == 2
    by_id = {a["id"]: a for a in payload["aops"]}
    assert by_id["aop-1"]["n_kers"] == 1
    assert by_id["aop-1"]["n_done"] == 1
    assert by_id["aop-1"]["n_key_events"] == 2
    assert by_id["aop-1"]["export_ready"] is True
    assert by_id["aop-2"]["export_ready"] is False
    assert any("not assessed" in b for b in by_id["aop-2"]["export_blockers"])


def test_an_aop_in_another_project_is_not_listed(client):
    admin = _admin(client)
    mine = _a_project(client, admin, "Mine")
    theirs = _a_project(client, admin, "Theirs")
    _an_aop(client, mine, "aop-mine")
    _an_aop(client, theirs, "aop-theirs")

    listed = client.get(f"/projects/{mine}/aops", headers=admin).json()["aops"]
    assert [a["id"] for a in listed] == ["aop-mine"]


# ── Done when 2: the query count does not grow with N ────────────────────────

def _count_for(client, headers, pid, n: int) -> int:
    """Statements issued by one request, measured on a warm application.

    The first request of a session populates the capability matrix and the
    session lookup, so a cold measurement counts the warm-up rather than the
    handler. The warm request below is what makes the two numbers comparable.
    """
    for index in range(n):
        _an_aop(client, pid, f"aop-{pid[:4]}-{index}")
    assert client.get(f"/projects/{pid}/aops",
                      headers=headers).status_code == 200
    real = client.store.conn
    counting = _CountingConn(real)
    client.app_mod._store._local.cursor = counting
    try:
        r = client.get(f"/projects/{pid}/aops", headers=headers)
        assert r.status_code == 200, r.text
        assert r.json()["count"] == n
        return counting.count
    finally:
        client.app_mod._store._local.cursor = real


def test_the_query_count_is_the_same_for_one_aop_and_for_twelve(client):
    from backend.api.project_items_routes import QUERY_BUDGET

    admin = _admin(client)
    small = _a_project(client, admin, "Small")
    large = _a_project(client, admin, "Large")
    one = _count_for(client, admin, small, 1)
    twelve = _count_for(client, admin, large, 12)
    assert one == twelve, (one, twelve)
    # The budget counts the handler's own statements; the middleware's
    # session and capability lookups are on every request whatever it serves.
    assert twelve - one == 0


def test_the_items_route_is_flat_in_the_number_of_items(client):
    """Three items and nine items cost the same number of statements.

    Measured as a difference rather than against an absolute number: every
    request also pays for the middleware's session and capability lookups,
    which are not this handler's and not what the clause is about.
    """
    admin = _admin(client)

    def count(name: str, n: int) -> int:
        pid = _a_project(client, admin, name)
        for index in range(n):
            _an_aop(client, pid, f"aop-{name}-{index}")
        assert client.get(f"/projects/{pid}/items",
                          headers=admin).status_code == 200
        real = client.store.conn
        counting = _CountingConn(real)
        # CS-03 (Phase 5) made ``CausalityStore.conn`` a read-only property
        # that hands out this thread's cursor. The counting wrapper therefore
        # goes into the thread-local the property reads, which is the same
        # interception point the attribute assignment used to be.
        client.app_mod._store._local.cursor = counting
        try:
            r = client.get(f"/projects/{pid}/items", headers=admin)
            assert r.status_code == 200, r.text
            assert r.json()["counts"]["aop_eval"] == n
            assert all(item["label"] for item in r.json()["items"]["aop_eval"])
            return counting.count
        finally:
            client.app_mod._store._local.cursor = real

    assert count("Three", 3) == count("Nine", 9)


# ── Done when 3: a non-member gets 404 ───────────────────────────────────────

def test_a_non_member_gets_404_on_both_routes(client):
    admin = _admin(client)
    pid = _a_project(client, admin, "Private work")
    _an_aop(client, pid, "aop-private")
    _uid, stranger = _a_user(client, admin)

    for path in (f"/projects/{pid}/aops", f"/projects/{pid}/items"):
        r = client.get(path, headers=stranger)
        assert r.status_code == 404, (path, r.status_code, r.text)
        assert "Not found" in r.json()["detail"]


def test_an_invented_project_id_answers_the_same_way(client):
    admin = _admin(client)
    _uid, stranger = _a_user(client, admin, "another@x.org")
    real = _a_project(client, admin, "Real")
    invented = client.get("/projects/does-not-exist/aops", headers=stranger)
    existing = client.get(f"/projects/{real}/aops", headers=stranger)
    assert invented.status_code == existing.status_code == 404
    assert invented.json() == existing.json()


def test_a_member_sees_the_project_they_belong_to(client):
    admin = _admin(client)
    pid = _a_project(client, admin, "Shared")
    _an_aop(client, pid, "aop-shared")
    uid, member = _a_user(client, admin, "member@x.org")
    from backend.store import accounts as acc

    g = client.post(f"/admin/projects/{pid}/members", headers=admin,
                    json={"user_id": uid, "rights": acc.READ_ONLY})
    assert g.status_code == 200, g.text

    r = client.get(f"/projects/{pid}/aops", headers=member)
    assert r.status_code == 200, r.text
    assert [a["id"] for a in r.json()["aops"]] == ["aop-shared"]


# ── the items route reports every kind ───────────────────────────────────────

def test_the_items_route_groups_by_kind(client):
    admin = _admin(client)
    pid = _a_project(client, admin, "Mixed")
    _an_aop(client, pid, "aop-mixed")
    add_item(client.store.conn, project_id=pid, kind="ke_eval",
             item_id="e-ke-1")
    add_item(client.store.conn, project_id=pid, kind="authored_ke",
             item_id="uke:1")

    r = client.get(f"/projects/{pid}/items", headers=admin)
    assert r.status_code == 200, r.text
    payload = r.json()
    assert payload["total"] == 3
    assert payload["counts"] == {"aop_eval": 1, "ke_eval": 1, "authored_ke": 1}
    assert payload["items"]["aop_eval"][0]["label"] == "AOP aop-mixed"
