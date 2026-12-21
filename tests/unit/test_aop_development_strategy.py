"""The development strategy: free text, and a draft only when every KER is assessed.

The draft is the one user-triggered action that may write the Context half with
a model (it overrides the earlier human-only rule), and the text stays labelled a
model draft until the user saves their own. Offline: the model call is a stub.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.agent import aop_orchestrator as orch
from backend.api import aop_routes
from backend.api.aop_routes import make_aop_router
from backend.sources.aopwiki import AopWikiSnapshot, fetch_aop
from backend.store.aop_db import AopStore
from tests.unit.test_aop_layer import _stub_runner

FIXTURES = Path(__file__).parent.parent / "fixtures" / "aop"

DRAFT = {"context": "The pathway concerns a cellular route to an adverse outcome.",
         "strategy": "Both relationships were assessed; plausibility is strongest."}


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


def _assess(record, store, only: list[str] | None = None):
    run = _stub_runner(record, store)
    for link in list(record.ker_links):
        if only is None or link.ker_id in only:
            record = orch.run_ker_in_aop(record.id, link.ker_id, store=store, runner=run)
    return record


def _children(record, store):
    return {lk.evaluation_id: store.get_evaluation(lk.evaluation_id)
            for lk in record.ker_links if lk.evaluation_id}


@pytest.fixture()
def client(store, snapshot, monkeypatch):
    monkeypatch.setattr(aop_routes, "_llm_client", lambda: object())
    monkeypatch.setattr("backend.assessment.topic_engine._llm_json",
                        lambda client, prompt: dict(DRAFT))
    app = FastAPI()
    app.include_router(make_aop_router(lambda: store, lambda: snapshot, {}))
    return TestClient(app)


def test_the_record_starts_with_no_strategy_and_never_copies_one(record):
    assert record.development_strategy == ""
    assert record.development_strategy_origin == ""


def test_the_draft_is_refused_until_every_ker_is_assessed(record, store):
    record = _assess(record, store, only=[record.ker_links[0].ker_id])
    with pytest.raises(orch.NotAllAssessed) as exc:
        orch.draft_development_strategy(
            record, _children(record, store), llm_json=lambda p: dict(DRAFT))
    assert record.ker_links[1].ker_id in str(exc.value)
    assert record.development_strategy == ""


def test_the_draft_writes_labelled_context_and_strategy(record, store):
    record = _assess(record, store)
    prompts: list[str] = []

    def llm(prompt):
        prompts.append(prompt)
        return dict(DRAFT)

    text = orch.draft_development_strategy(
        record, _children(record, store), llm_json=llm, store=store)
    assert len(prompts) == 1, "one model call"
    assert "Context" in text and "Strategy" in text
    assert DRAFT["context"] in text and DRAFT["strategy"] in text
    saved = AopStore(store).get(record.id)
    assert saved.development_strategy == text
    assert saved.development_strategy_origin == "model_draft"
    # built from the child KER results: the digest carries their ratings
    assert any("biological plausibility" in p for p in prompts)


def test_an_empty_model_answer_writes_nothing(record, store):
    record = _assess(record, store)
    with pytest.raises(RuntimeError):
        orch.draft_development_strategy(
            record, _children(record, store), llm_json=lambda p: {})
    assert record.development_strategy == ""


def test_the_draft_route_is_409_with_a_message_until_all_are_assessed(client, record):
    r = client.post(f"/aop/{record.id}/development-strategy/draft")
    assert r.status_code == 409
    assert "every relationship" in r.json()["detail"]


def test_the_draft_route_stores_and_returns_the_draft(client, record, store):
    _assess(record, store)
    r = client.post(f"/aop/{record.id}/development-strategy/draft")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["development_strategy_origin"] == "model_draft"
    assert AopStore(store).get(record.id).development_strategy == body["development_strategy"]


def test_the_overview_route_saves_the_users_text_as_theirs(client, record, store):
    _assess(record, store)
    client.post(f"/aop/{record.id}/development-strategy/draft")
    r = client.put(f"/aop/{record.id}/overview",
                   json={"development_strategy": "Context\nMine.\n\nStrategy\nAlso mine."})
    assert r.status_code == 200, r.text
    saved = AopStore(store).get(record.id)
    assert saved.development_strategy.startswith("Context\nMine.")
    assert saved.development_strategy_origin == "user"
    assert r.json()["development_strategy"] == saved.development_strategy


def test_the_overview_route_leaves_an_unsent_field_alone(client, record, store):
    client.put(f"/aop/{record.id}/overview", json={"development_strategy": "Kept."})
    client.put(f"/aop/{record.id}/overview", json={})
    assert AopStore(store).get(record.id).development_strategy == "Kept."


def test_the_draft_route_needs_a_model_key(store, snapshot, record, monkeypatch):
    monkeypatch.setattr(aop_routes, "_llm_client", lambda: None)
    app = FastAPI()
    app.include_router(make_aop_router(lambda: store, lambda: snapshot, {}))
    _assess(record, store)
    r = TestClient(app).post(f"/aop/{record.id}/development-strategy/draft")
    assert r.status_code == 400
