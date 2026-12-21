"""Evidence anchors over the union of an AOP's child KER evaluations."""
from __future__ import annotations

import os
import tempfile
import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.assessment.aop_anchors import aop_evidence
from backend.models import GroundedStatement, PassageSpan, StatementStatus
from backend.models.evaluation import TopicResult
from tests.unit.test_aop_assessment_view import _child, _record


def _statement(eval_id, pmcid, *, status=StatementStatus.ACCEPTED):
    span = PassageSpan(pmcid=pmcid, section_xpath="b", paragraph_index=0,
                       char_start=0, char_end=5, verbatim_quote="xxxxx")
    return GroundedStatement(
        id=str(uuid.uuid4()), evaluation_id=eval_id, consideration_key="empirical_support",
        claim="a claim", span=span, study_design_tier=2, supports=True, status=status)


def _setup():
    record = _record()
    kids = {"e1": _child("e1", "1688", None, None), "e2": _child("e2", "1689", None, None)}
    for eid, pmcid, author in (("e1", "PMC100", "Andersen"), ("e2", "PMC200", "Berg")):
        kids[eid].statements = [_statement(eid, pmcid)]
        kids[eid].articles_metadata = [{
            "pmcid": pmcid, "title": "T", "year": "2020", "authors": [f"{author} A"]}]
    stmts = {k: v.statements[0] for k, v in kids.items()}
    record.aop_topic_results["aop_weight_of_evidence"] = TopicResult(
        topic_key="aop_weight_of_evidence", kind="synthesis",
        narrative="Both links hold (Andersen et al., 2020; Berg et al., 2020).")
    return record, kids, stmts


def test_cards_carry_the_owning_evaluation_id():
    record, kids, stmts = _setup()
    out = aop_evidence(record, kids)
    cards = out["cards"]
    assert cards[stmts["e1"].id]["evaluation_id"] == "e1"
    assert cards[stmts["e2"].id]["evaluation_id"] == "e2"
    assert {c["owner"] for c in cards.values()} == {"ker"}
    bound = {sid for a in out["anchors"] for sid in a["statement_ids"]}
    assert bound == {stmts["e1"].id, stmts["e2"].id}


def test_essentiality_statements_are_the_aops_own():
    record, kids, _ = _setup()
    own = _statement("aop", "PMC300")
    record.essentiality.statements = [own]
    record.aop_topic_results["key_event_essentiality"] = TopicResult(
        topic_key="key_event_essentiality", kind="rated", narrative="Knock-out data.",
        supporting_statement_ids=[own.id])
    out = aop_evidence(record, kids)
    assert out["unanchored"]["key_event_essentiality"] == [own.id]
    assert out["cards"][own.id]["evaluation_id"] is None
    assert out["cards"][own.id]["owner"] == "aop"


def test_a_child_linked_twice_is_read_once_and_rejected_statements_do_not_anchor():
    record, kids, stmts = _setup()
    kids["e1"].statements[0].status = StatementStatus.REJECTED
    out = aop_evidence(record, list(kids.values()) + [kids["e1"]])
    anchor = next(a for a in out["anchors"] if a["pmcid"] == "PMC100")
    assert anchor["statement_ids"] == []
    assert anchor["rejected_statement_ids"] == [stmts["e1"].id]


@pytest.fixture()
def client(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
        monkeypatch.setenv("PONDER_DATA_DIR", tmp)
        import importlib

        import backend.api.app as app_mod
        importlib.reload(app_mod)
        from types import SimpleNamespace

        from backend.api.aop_evidence_routes import make_aop_evidence_router

        with TestClient(app_mod.app):
            app = FastAPI()

            @app.middleware("http")
            async def caller(request, call_next):
                request.state.caller = SimpleNamespace(is_admin=True, user_id="u")
                return await call_next(request)

            app.include_router(make_aop_evidence_router(lambda: app_mod._store))
            c = TestClient(app)
            c.store = app_mod._store          # type: ignore[attr-defined]
            yield c


def test_the_routes_serve_page_anchors_and_statements(client):
    from backend.store.aop_db import AopStore

    record, kids, stmts = _setup()
    for eid, child in kids.items():
        client.store.save_evaluation(child)
    record.aop_topic_results["aop_weight_of_evidence"].supporting_statement_ids = []
    AopStore(client.store).save(record)

    page = client.get(f"/aop/{record.id}/page")
    assert page.status_code == 200
    assert [s["id"] for s in page.json()["sections"]] == ["aop_summary", "aop_references"]

    anchors = client.get(f"/aop/{record.id}/anchors").json()
    assert {c["evaluation_id"] for c in anchors["cards"].values()} == {"e1", "e2"}

    rows = client.get(f"/aop/{record.id}/statements").json()
    assert {(r["evaluation_id"], r["ker_id"]) for r in rows} == {
        ("e1", "1688"), ("e2", "1689")}

    assert client.get("/aop/nope/page").status_code == 404
