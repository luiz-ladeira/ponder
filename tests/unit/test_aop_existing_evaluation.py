"""``GET /aop/{id}`` names, per relationship, the newest evaluation the caller may open.

``existing_evaluation_id`` is separate from ``evaluation_id`` (the one made
inside this AOP): it is what an earlier standalone or New KER assessment left,
so the workspace can offer Open for it. A caller sees only evaluations in their
own projects.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from backend.agent import aop_orchestrator as orch
from backend.api.aop_routes import make_aop_router
from backend.sources.aopwiki import AopWikiSnapshot, fetch_aop
from backend.store.aop_db import AopStore
from tests.unit.test_aop_layer import _child_record

FIXTURES = Path(__file__).parent.parent / "fixtures" / "aop"


@pytest.fixture()
def snapshot():
    return AopWikiSnapshot(FIXTURES / "two_ker_aop.xml")


@pytest.fixture()
def store(tmp_path, monkeypatch):
    monkeypatch.setenv("PONDER_DATA_DIR", str(tmp_path))
    from backend.store import CausalityStore
    s = CausalityStore(str(tmp_path / "t.duckdb"))
    yield s
    s.close()


@pytest.fixture()
def record(snapshot, store):
    rec = orch.build_record_from_structure(fetch_aop("42", snapshot), snapshot=snapshot)
    AopStore(store).save(rec)
    return rec


def _client(store, snapshot, visible=None):
    app = FastAPI()
    app.include_router(make_aop_router(lambda: store, lambda: snapshot, {}))
    if visible is not None:
        store.visible_project_ids = lambda caller: visible

        @app.middleware("http")
        async def _caller(request: Request, call_next):
            request.state.caller = SimpleNamespace(is_admin=False, user_id="u1")
            return await call_next(request)
    return TestClient(app)


def _evaluate(record, store, project_id, version=1):
    link = record.ker_links[0]
    child = _child_record(link.ker_id, record.ke(link.upstream_ke_id),
                          record.ke(link.downstream_ke_id))
    child.id = f"eval-{link.ker_id}-v{version}"
    child.version = version
    store.save_evaluation(child, project_id=project_id)
    return link.ker_id, child.id


def _existing(client, record):
    links = client.get(f"/aop/{record.id}").json()["ker_links"]
    return {lk["ker_id"]: lk["existing_evaluation_id"] for lk in links}


def test_a_link_with_no_evaluation_has_none(store, snapshot, record):
    got = _existing(_client(store, snapshot), record)
    assert set(got.values()) == {None}


def test_the_newest_visible_evaluation_is_named(store, snapshot, record):
    ker_id, _first = _evaluate(record, store, "p1", version=1)
    _evaluate(record, store, "p1", version=2)
    got = _existing(_client(store, snapshot), record)
    assert got[ker_id] == f"eval-{ker_id}-v2"


def test_only_evaluations_in_the_callers_projects_are_named(store, snapshot, record):
    ker_id, eval_id = _evaluate(record, store, "p1")
    assert _existing(_client(store, snapshot, visible=["p1"]), record)[ker_id] == eval_id
    assert _existing(_client(store, snapshot, visible=["p2"]), record)[ker_id] is None
    assert _existing(_client(store, snapshot, visible=[]), record)[ker_id] is None
