"""Essentiality evidence is extracted only when the user asks for it.

The derive job reads the KER results (and whatever essentiality evidence is
already stored) and issues no Europe PMC query. The separate extraction route
reads the papers the KER assessments cite, re-fetching by PMCID only what the
cache does not hold, makes one model call per key event, and stores the verified
rows and their statements on ``record.essentiality``.

Offline: Europe PMC, the chunker, the passage store and the model are fakes.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from backend.agent import aop_orchestrator as orch
from backend.api import aop_routes
from backend.api.aop_routes import make_aop_router
from backend.assessment.essentiality import (
    EssentialityCall,
    KerEvidenceExtractor,
    StoredEssentialityCollector,
)
from backend.models.aop import KeEssentialityEvidence
from backend.models.evaluation import GroundedStatement, PassageSpan
from backend.models.xsd_types import ConfidenceLevel
from backend.retrieval.jats import Paragraph
from backend.sources.aopwiki import AopWikiSnapshot, fetch_aop
from backend.store.aop_db import AopStore
from tests.unit.test_aop_layer import _stub_llm

FIXTURES = Path(__file__).parent.parent / "fixtures" / "aop"
QUOTE = "Knockdown of the receptor prevented the downstream response."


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


def _job_fn(router, name):
    for route in router.routes:
        for cell in getattr(route.endpoint, "__closure__", None) or ():
            if getattr(cell.cell_contents, "__name__", "") == name:
                return cell.cell_contents
    raise AssertionError(name)


def _forbid_retrieval(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("a retrieval ran")

    monkeypatch.setattr("backend.retrieval.search_articles", boom)
    monkeypatch.setattr("backend.retrieval.EpmcClient", boom)
    monkeypatch.setattr("backend.assessment.essentiality.KerEvidenceExtractor", boom)
    monkeypatch.setattr("backend.assessment.essentiality.LiveEssentialityCollector", boom)


def _rater(rubric, rows):
    return EssentialityCall(confidence=ConfidenceLevel.MODERATE, rationale="One.",
                            uncertainties="Open.")


def test_derive_makes_no_retrieval_and_rates_the_stored_evidence(record, store, monkeypatch):
    _forbid_retrieval(monkeypatch)
    ke = record.key_events[1]
    record.essentiality.evidence = [KeEssentialityEvidence(
        ke_id=ke.id, ke_title=ke.title, study_type="knock-out model",
        what_was_manipulated="Knockdown", observed_impact="Prevented", statement_ids=["s1"])]
    rated: list[list] = []

    def rater(rubric, rows):
        rated.append(rows)
        return _rater(rubric, rows)

    rec = orch.derive_aop_assessment(record, store=store, llm_json=_stub_llm(),
                                     essentiality_rater=rater)
    assert rec.essentiality.confidence is ConfidenceLevel.MODERATE
    assert [r.ke_id for r in rated[0] if not r.has_no_data] == [ke.id]


def test_derive_with_nothing_stored_abstains_without_a_retrieval(record, store, monkeypatch):
    _forbid_retrieval(monkeypatch)
    rec = orch.derive_aop_assessment(record, store=store, llm_json=_stub_llm(),
                                     essentiality_rater=_rater)
    assert rec.essentiality.confidence is ConfidenceLevel.NOT_SPECIFIED
    assert rec.essentiality.abstention_kind == "no_evidence"


async def test_the_derive_job_never_starts_an_extraction(record, store, snapshot, monkeypatch):
    _forbid_retrieval(monkeypatch)
    monkeypatch.setattr(aop_routes, "_llm_client", lambda: object())
    monkeypatch.setattr("backend.assessment.topic_engine._llm_json",
                        lambda client, prompt: _stub_llm()(prompt))
    monkeypatch.setattr("backend.assessment.essentiality.make_llm_rater",
                        lambda client: _rater)
    jobs = {"d1": {"status": "queued", "progress": [], "evaluation_id": None,
                   "aop_eval_id": record.id, "error": None, "cancelled": False}}
    router = make_aop_router(lambda: store, lambda: snapshot, jobs)
    await _job_fn(router, "_run_derive_job")("d1", record.id)
    assert jobs["d1"]["status"] == "done", jobs["d1"]["error"]


def test_the_stored_collector_hands_back_what_is_on_the_record(record):
    row = KeEssentialityEvidence(ke_id="100", ke_title="x", statement_ids=["s1"])
    record.essentiality.evidence = [row]
    collector = StoredEssentialityCollector(record.essentiality)
    assert [r.ke_id for r in collector(record)] == ["100"]
    assert collector.statements == record.essentiality.statements


# ── the user-triggered extraction ─────────────────────────────────────────────

def _child_with_statement(pmcid="PMC111", licence="CC BY"):
    stmt = GroundedStatement(
        id="k1", evaluation_id="e1", consideration_key="empirical_support",
        claim="A claim.",
        span=PassageSpan(pmcid=pmcid, section_xpath="/a", paragraph_index=0,
                         char_start=0, char_end=10, verbatim_quote="A quote."),
        supports=True, source_licence=licence)
    return SimpleNamespace(id="e1", statements=[stmt])


class _FakeEpmc:
    fetched: list[str] = []

    def __init__(self, cache=None):
        self.text_licences = {}
        self.registered: list = []

    def register_licences(self, articles):
        self.registered.extend(articles)

    def fetch_fulltext_xml(self, pmcid):
        _FakeEpmc.fetched.append(pmcid)
        return "<article/>"


class _FakeChunker:
    def chunk(self, pmcid, xml):
        return [Paragraph(pmcid=pmcid, section_xpath="/body/sec", section_title="Results",
                          paragraph_index=3, text=f"Intro. {QUOTE} Outro.")]


class _FakeStore:
    def __init__(self, paragraphs):
        self.paragraphs = paragraphs

    def retrieve(self, query, top_k=10):
        return [SimpleNamespace(paragraph=p) for p in self.paragraphs]


def _fake_model(monkeypatch, answer):
    _FakeEpmc.fetched = []
    monkeypatch.setattr("backend.retrieval.EpmcClient", _FakeEpmc)
    monkeypatch.setattr("backend.retrieval.JatsChunker", _FakeChunker)
    monkeypatch.setattr("backend.retrieval.passage_store.PassageStore", _FakeStore)
    monkeypatch.setattr("backend.retrieval.search_articles",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("searched")))
    monkeypatch.setattr("backend.assessment.topic_engine._llm_json",
                        lambda client, prompt: answer)


def test_the_extractor_reads_only_the_papers_the_kers_cite(record, monkeypatch):
    row = {"study_type": "knock-out model", "what_was_manipulated": "Knockdown",
           "observed_impact": "Prevented the response", "discordant": False,
           "pmcid": "PMC111", "paragraph_index": 3, "verbatim_quote": QUOTE}
    _fake_model(monkeypatch, {"rows": [row]})
    extractor = KerEvidenceExtractor(children={"e1": _child_with_statement()}, client=object())
    rows = extractor(record)
    assert _FakeEpmc.fetched == ["PMC111"], "no search, only the cited paper"
    assert len(rows) == len(record.key_events)
    verified = [r for r in rows if not r.has_no_data]
    assert verified and all(r.statement_ids for r in verified)
    assert extractor.statements and extractor.statements[0].span.verbatim_quote == QUOTE


def test_a_quote_that_does_not_verify_is_dropped(record, monkeypatch):
    row = {"study_type": "x", "what_was_manipulated": "y", "observed_impact": "z",
           "pmcid": "PMC111", "paragraph_index": 3, "verbatim_quote": "Never written."}
    _fake_model(monkeypatch, {"rows": [row]})
    extractor = KerEvidenceExtractor(children={"e1": _child_with_statement()}, client=object())
    rows = extractor(record)
    assert all(r.has_no_data for r in rows) and extractor.statements == []


def test_a_cancelled_extraction_raises(record, monkeypatch):
    from backend.agent.cancellation import JobCancelled

    _fake_model(monkeypatch, {"rows": []})
    extractor = KerEvidenceExtractor(children={"e1": _child_with_statement()},
                                     client=object(), cancel_check=lambda: True)
    with pytest.raises(JobCancelled):
        extractor(record)


async def test_the_extract_job_stores_the_rows_and_statements(record, store, snapshot, monkeypatch):
    row = {"study_type": "knock-out model", "what_was_manipulated": "Knockdown",
           "observed_impact": "Prevented", "discordant": False,
           "pmcid": "PMC111", "paragraph_index": 3, "verbatim_quote": QUOTE}
    _fake_model(monkeypatch, {"rows": [row]})
    monkeypatch.setattr(aop_routes, "_llm_client", lambda: object())
    # the AOP's first relationship is assessed, citing a cached paper
    link = record.ker_links[0]
    from tests.unit.test_aop_layer import _child_record
    child = _child_record(link.ker_id, record.ke(link.upstream_ke_id),
                          record.ke(link.downstream_ke_id))
    child.statements = _child_with_statement().statements
    child.statements[0].evaluation_id = child.id
    store.save_evaluation(child)
    record = orch.attach_ker_evaluation(record.id, link.ker_id, child.id, store=store)

    jobs = {"x1": {"status": "queued", "progress": [], "evaluation_id": None,
                   "aop_eval_id": record.id, "error": None, "cancelled": False}}
    router = make_aop_router(lambda: store, lambda: snapshot, jobs)
    await _job_fn(router, "_run_extract_job")("x1", record.id)

    assert jobs["x1"]["status"] == "done", jobs["x1"]["error"]
    saved = AopStore(store).get(record.id)
    assert saved.essentiality.statements
    assert any(not r.has_no_data for r in saved.essentiality.evidence)
    assert saved.essentiality.queries_issued == {}
    assert _FakeEpmc.fetched == ["PMC111"]
