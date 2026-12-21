"""Section-complete evidence extraction (ENABLE_FULL_PAPER_EXTRACTION) + full passages.

Two changes are covered:

  1. ``_tool_retrieve`` returns each passage's FULL paragraph text. It used to send
     ``text[:400]``, so a paragraph could rank top-8 and still reach the model with the
     sentence holding the dose or incidence cut off.
  2. ``_full_paper_extraction`` reads every indexed paper in full, one paper per LLM
     call, and grounds statements from it before the retrieve-driven gather runs — so
     coverage no longer depends on which queries the gather agent happens to write.

The grounding contract must be identical on this path: a quote that is not verbatim is
still rejected, per-axis caps still apply, and the pmcid is fixed by the caller rather
than taken from the model.
"""

from __future__ import annotations

import json
import uuid

import pytest

from backend.assessment.assessor import KERAssessor
from backend.models import (
    EvaluationRecord, KERDetailLevel, KERStructure,
)
from backend.models.xsd_types import KeyEventStructure
from backend.retrieval.jats import Paragraph
from backend.retrieval.passage_store import PassageStore

QUOTE_A = "exposure caused a dose-dependent increase in hepatocyte apoptosis"
QUOTE_B = "apoptosis preceded the rise in serum ALT by 24 h"


def _para(pmcid: str, idx: int, text: str, section: str = "body/sec[1]/p[1]",
          title: str = "Results") -> Paragraph:
    return Paragraph(pmcid=pmcid, section_xpath=section, section_title=title,
                     paragraph_index=idx, text=text, unit_kind="paragraph")


def _record(pmcids: list[str]) -> EvaluationRecord:
    rec = EvaluationRecord(
        id=str(uuid.uuid4()), ker_id="31", version=1, aop_wiki_snapshot_version="t",
        ker_structure=KERStructure(id="k", upstream_ke_id="ke1", downstream_ke_id="ke2",
                                   detail_level=KERDetailLevel.HYPOTHETICAL),
        upstream_ke=KeyEventStructure(id="ke1", title="Oxidative stress", short_name="ke1",
                                      description="d"),
        downstream_ke=KeyEventStructure(id="ke2", title="Hepatocyte apoptosis",
                                        short_name="ke2", description="d"),
        statements=[], topics_selected=["biological_plausibility"],
    )
    rec.pmcids_retrieved = list(pmcids)
    return rec


class _Resp:
    def __init__(self, text): self.text = text


class _Models:
    """Returns a per-paper JSON payload and records every prompt it was sent."""

    def __init__(self, payload_for: dict[str, dict]):
        self._payload_for = payload_for
        self.prompts: list[str] = []

    def generate_content(self, **kw):
        prompt = kw.get("contents", "")
        self.prompts.append(prompt)
        for pmcid, payload in self._payload_for.items():
            if f"PAPER {pmcid}" in prompt:
                return _Resp(json.dumps(payload))
        return _Resp(json.dumps({"statements": []}))


class _Client:
    def __init__(self, payload_for): self.models = _Models(payload_for)


def _assessor(paras, client) -> KERAssessor:
    return KERAssessor(api_key="k", passage_store=PassageStore(paras), client=client,
                       extraction_model="claude-haiku-5-5", verdict_model="claude-sonnet-5-5")


def _stmt(idx: int, quote: str, key: str = "empirical_support", supports: bool = True) -> dict:
    return {
        "consideration_key": key, "claim": "claim", "paragraph_index": idx,
        "section_xpath": "body/sec[1]/p[1]", "verbatim_quote": quote,
        "stance": "supports" if supports else "contradicts",
        "counter_reason": None if supports else "no_effect", "study_type": "Experimental — in vivo",
    }


# ── 1. full paragraph text reaches the model ────────────────────────────────

def test_retrieve_returns_full_paragraph_not_a_400_char_preview(monkeypatch):
    long_tail = "Filler sentence. " * 40          # pushes the finding past char 400
    text = long_tail + QUOTE_A + "."
    assert len(long_tail) > 400                   # the old cap would have cut the quote
    store = PassageStore([_para("PMC1", 0, text)])
    # retrieve() would otherwise build real MiniLM embeddings; score deterministically
    monkeypatch.setattr(store, "retrieve", lambda query, top_k=8: _fake_hits(store))
    assessor = KERAssessor(api_key="k", passage_store=store, client=object())

    payload = assessor._tool_retrieve({"query": "apoptosis", "top_k": 8})
    passage = payload["passages"][0]
    assert passage["text"] == text                       # whole paragraph
    assert QUOTE_A in passage["text"]                    # the finding survived
    assert "text_preview" not in passage
    assert "truncated" not in passage


def _fake_hits(store):
    from backend.models import PassageSpan
    from backend.retrieval.passage_store import RetrievedPassage
    p = store._paragraphs[0]
    start = p.text.find(QUOTE_A)
    return [RetrievedPassage(
        paragraph=p, hybrid_score=0.9, quote=QUOTE_A,
        span=PassageSpan(pmcid=p.pmcid, section_xpath=p.section_xpath,
                         paragraph_index=p.paragraph_index, char_start=start,
                         char_end=start + len(QUOTE_A), verbatim_quote=QUOTE_A),
    )]


def test_oversized_table_unit_is_capped_and_flagged(monkeypatch):
    from backend.assessment import assessor as A
    huge = "x" * (A._MAX_PASSAGE_CHARS + 500)
    store = PassageStore([_para("PMC1", 0, huge)])
    monkeypatch.setattr(store, "retrieve", lambda query, top_k=8: _fake_hits(store))
    monkeypatch.setattr(A, "_MAX_PASSAGE_CHARS", A._MAX_PASSAGE_CHARS)
    assessor = KERAssessor(api_key="k", passage_store=store, client=object())
    passage = assessor._tool_retrieve({"query": "x"})["passages"][0]
    assert len(passage["text"]) == A._MAX_PASSAGE_CHARS
    assert passage["truncated"] is True
    assert passage["full_length_chars"] == len(huge)


# ── 2. per-paper extraction pass ────────────────────────────────────────────

def test_every_indexed_paper_is_read_in_full_exactly_once():
    paras = [
        _para("PMC1", 0, f"Methods: rats were exposed. {QUOTE_A}."),
        _para("PMC1", 1, f"Results: {QUOTE_B}.", section="body/sec[2]/p[1]"),
        _para("PMC2", 0, f"Discussion: {QUOTE_A}."),
    ]
    client = _Client({
        "PMC1": {"statements": [_stmt(0, QUOTE_A), _stmt(1, QUOTE_B)]},
        "PMC2": {"statements": [_stmt(0, QUOTE_A, key="biological_plausibility")]},
    })
    assessor = _assessor(paras, client)
    record = _record(["PMC1", "PMC2"])
    statements: list = []

    assessor._full_paper_extraction(record, statements, None, None, None)

    # one reading call per paper, no more; the log-only entailment check adds one
    # batched call per paper that grounded statements
    reads = [p for p in client.models.prompts if "FULL TEXT" in p]
    assert len(reads) == 2
    assert len(client.models.prompts) - len(reads) == 2
    assert sum("PAPER PMC1" in p for p in client.models.prompts) == 1
    assert sum("PAPER PMC2" in p for p in client.models.prompts) == 1
    # every paragraph of the paper is in its prompt, with its address
    pmc1_prompt = next(p for p in client.models.prompts if "PAPER PMC1" in p)
    assert "§0" in pmc1_prompt and "§1" in pmc1_prompt
    assert "Methods: rats were exposed" in pmc1_prompt
    assert QUOTE_B in pmc1_prompt
    # all three statements grounded, across both papers and both axes
    assert len(statements) == 3
    assert {s.span.pmcid for s in statements} == {"PMC1", "PMC2"}
    assert {s.consideration_key for s in statements} == {
        "empirical_support", "biological_plausibility"}
    assert record.prisma_counts["full_paper_statements"] == 3


def test_non_verbatim_quote_is_rejected_on_this_path_too():
    paras = [_para("PMC1", 0, f"Results: {QUOTE_A}.")]
    client = _Client({"PMC1": {"statements": [
        _stmt(0, QUOTE_A),                                  # verbatim → kept
        _stmt(0, "exposure probably caused some apoptosis"),  # paraphrase → rejected
    ]}})
    assessor = _assessor(paras, client)
    record = _record(["PMC1"])
    statements: list = []

    assessor._full_paper_extraction(record, statements, None, None, None)

    assert len(statements) == 1
    assert assessor._reject_quote_not_found == 1
    # The stored span is canonicalised to the sentence that contains the verified
    # quote (plan step 2.2), so the stored quote is the whole sentence rather than
    # the model's trim of it. What must still hold — and does — is that the stored
    # text is verbatim source text and that the paraphrase was rejected.
    span = statements[0].span
    para_text = paras[0].text
    assert span.verbatim_quote == para_text[span.char_start:span.char_end]
    assert span.verbatim_quote in para_text
    assert QUOTE_A in span.verbatim_quote
    # and the model's own trim is kept, so the widening is auditable
    assert span.model_quote == QUOTE_A
    assert (span.segmenter or "").startswith("pysbd ")


def test_model_cannot_attribute_a_quote_to_another_paper():
    """The pmcid is fixed by the caller; a hallucinated one must not pass through."""
    paras = [_para("PMC1", 0, f"Results: {QUOTE_A}."), _para("PMC2", 0, "Unrelated text.")]
    bad = _stmt(0, QUOTE_A)
    bad["pmcid"] = "PMC2"            # model claims the quote came from the other paper
    client = _Client({"PMC1": {"statements": [bad]}})
    assessor = _assessor(paras, client)
    record = _record(["PMC1", "PMC2"])
    statements: list = []

    assessor._full_paper_extraction(record, statements, None, None, None)

    assert [s.span.pmcid for s in statements] == ["PMC1"]


def test_paper_with_no_relevant_evidence_yields_nothing():
    paras = [_para("PMC1", 0, "This paper is about an unrelated topic.")]
    client = _Client({"PMC1": {"statements": []}})
    assessor = _assessor(paras, client)
    statements: list = []
    assessor._full_paper_extraction(_record(["PMC1"]), statements, None, None, None)
    assert statements == []


def test_one_failing_paper_does_not_abort_the_pass():
    paras = [_para("PMC1", 0, f"Results: {QUOTE_A}."), _para("PMC2", 0, f"Results: {QUOTE_A}.")]

    class _FlakyModels(_Models):
        def generate_content(self, **kw):
            if "PAPER PMC1" in kw.get("contents", ""):
                raise RuntimeError("503 UNAVAILABLE")
            return super().generate_content(**kw)

    client = _Client({"PMC2": {"statements": [_stmt(0, QUOTE_A)]}})
    client.models = _FlakyModels({"PMC2": {"statements": [_stmt(0, QUOTE_A)]}})
    assessor = _assessor(paras, client)
    statements: list = []
    assessor._full_paper_extraction(_record(["PMC1", "PMC2"]), statements, None, None, None)
    assert [s.span.pmcid for s in statements] == ["PMC2"]


def test_truncated_paper_is_declared_to_the_model(monkeypatch):
    """The per-paper budget is the cap MAX_PAPER_CHARS, and the truncation it causes
    is declared to the model with the figure it was truncated at.

    It used to be the module constant ``full_text.MAX_PAPER_CHARS``, which made it
    the one budget a stored run could not report: a paper over the ceiling loses its
    tail before the extraction ever sees it, so two runs under different ceilings
    read different papers while recording identical caps (R-18).
    """
    monkeypatch.setenv("MAX_PAPER_CHARS", "1000")
    paras = [_para("PMC1", i, "y" * 400) for i in range(4)]
    client = _Client({"PMC1": {"statements": []}})
    _assessor(paras, client)._full_paper_extraction(
        _record(["PMC1"]), [], None, None, None)
    assert "truncated" in client.models.prompts[0]
    assert "1,000 characters" in client.models.prompts[0]


def test_the_paper_character_budget_is_a_recorded_cap(monkeypatch):
    from backend.api.settings_mgr import RECOMMENDED_CAPS, get_cap
    from backend.assessment import full_text as F
    from backend.assessment.assessor import KERAssessor
    from backend.assessment.run_provenance import _CAP_KEYS

    assert RECOMMENDED_CAPS["MAX_PAPER_CHARS"] == F.MAX_PAPER_CHARS   # same default
    assert "MAX_PAPER_CHARS" in _CAP_KEYS                             # in the fingerprint
    monkeypatch.setenv("MAX_PAPER_CHARS", "12345")
    assert get_cap("MAX_PAPER_CHARS") == 12345
    assert KERAssessor._max_paper_chars() == 12345


def test_a_long_paper_is_cut_at_the_configured_budget(monkeypatch):
    """Not only declared: the body the model receives is actually shorter."""
    paras = [_para("PMC1", i, "y" * 400) for i in range(10)]
    client = _Client({"PMC1": {"statements": []}})
    monkeypatch.setenv("MAX_PAPER_CHARS", "1000")
    _assessor(paras, client)._full_paper_extraction(_record(["PMC1"]), [], None, None, None)
    short = len(client.models.prompts[0])

    client2 = _Client({"PMC1": {"statements": []}})
    monkeypatch.setenv("MAX_PAPER_CHARS", "100000")
    _assessor(paras, client2)._full_paper_extraction(_record(["PMC1"]), [], None, None, None)
    assert len(client2.models.prompts[0]) > short
    assert "truncated" not in client2.models.prompts[0]


def test_cancel_check_stops_the_pass():
    paras = [_para("PMC1", 0, f"Results: {QUOTE_A}.")]
    client = _Client({"PMC1": {"statements": [_stmt(0, QUOTE_A)]}})
    statements: list = []
    _assessor(paras, client)._full_paper_extraction(
        _record(["PMC1"]), statements, None, lambda: True, None)
    assert client.models.prompts == []
    assert statements == []


def test_papers_ordered_by_retrieval_rank_and_index_extras_included():
    paras = [_para("PMC_extra", 0, "text"), _para("PMC1", 0, "text"), _para("PMC2", 0, "text")]
    assessor = _assessor(paras, _Client({}))
    order = [pm for pm, _ in assessor._papers_in_index(_record(["PMC2", "PMC1"]))]
    assert order[:2] == ["PMC2", "PMC1"]          # EPMC rank first
    assert order[2] == "PMC_extra"                # indexed-but-unranked still read


# ── 3. per-species study records read from full papers ──────────────────────

def _study_payload(para_idx: int, quote: str, species: str = "Rattus norvegicus") -> dict:
    return {"records": [{
        "species": species, "sex": "male", "life_stage": "adult", "stressor": "CCl4",
        "up_effect": True,
        "up_dose": {"value": "0.5 mg/kg", "paragraph_index": para_idx,
                    "verbatim_quote": quote},
        "dn_effect": True,
    }]}


def _ingest(record, pmcid, dossier, paras):
    """Drive the real register ingest with a minimal stand-in for the assessor.

    The method needs only the passage store, and calling it unbound keeps the test
    on the production code path rather than a reimplementation of it.
    """
    import threading
    from types import SimpleNamespace

    from backend.assessment.assessor import KERAssessor
    KERAssessor._ingest_dossier_registers(
        SimpleNamespace(_ps=PassageStore(paras)), record, pmcid, dossier,
        threading.Lock(),
    )
    return record


def test_study_records_come_from_the_dossier_register(monkeypatch):
    """Register 3 of the dossier IS the study-record extraction.

    What used to be a second pass over all 60 papers is now a register of the one
    read that already has the paper in front of it. The grounding contract is
    unchanged: every numeric field carries its own verified span.
    """
    monkeypatch.setenv("ENABLE_FULL_PAPER_EXTRACTION", "true")
    quote = "BMD 0.5 mg/kg"
    paras = [_para("PMC1", 0, f"Methods: male adult rats, CCl4. {quote}."),
             _para("PMC2", 0, f"Methods: mice were dosed. {quote}.")]
    rec = _record(["PMC1", "PMC2"])
    _ingest(rec, "PMC1", {"study_records": _study_payload(0, quote)["records"]}, paras)
    _ingest(rec, "PMC2",
            {"study_records": _study_payload(0, quote, species="Mus musculus")["records"]},
            paras)

    assert {r.species for r in rec.study_records} == {"Rattus norvegicus", "Mus musculus"}
    assert {r.pmcid for r in rec.study_records} == {"PMC1", "PMC2"}
    for r in rec.study_records:
        assert r.up_dose == "0.5 mg/kg"
        assert r.up_dose_span is not None
        assert r.up_dose_span.verbatim_quote == quote


def test_study_record_quote_from_the_wrong_paper_is_pinned_and_dropped(monkeypatch):
    """A field pmcid is forced to the paper being read, so a mis-attribution can't pass."""
    monkeypatch.setenv("ENABLE_FULL_PAPER_EXTRACTION", "true")
    paras = [_para("PMC1", 0, "Methods: rats dosed at BMD 0.5 mg/kg."),
             _para("PMC2", 0, "Unrelated methods text with no numbers.")]
    payload = _study_payload(0, "BMD 0.5 mg/kg")
    payload["records"][0]["up_dose"]["pmcid"] = "PMC2"    # model mis-attributes it
    rec = _ingest(_record(["PMC1", "PMC2"]), "PMC1",
                  {"study_records": payload["records"]}, paras)

    assert len(rec.study_records) == 1
    assert rec.study_records[0].up_dose_span.pmcid == "PMC1"   # pinned to the paper read


def test_ungrounded_study_value_is_still_dropped(monkeypatch):
    """The record survives; the value that is not in the text does not — and the
    drop is counted, because a null dose and an unverifiable dose are different
    findings to an empirical rating."""
    monkeypatch.setenv("ENABLE_FULL_PAPER_EXTRACTION", "true")
    paras = [_para("PMC1", 0, "Methods: rats dosed at BMD 0.5 mg/kg.")]
    payload = _study_payload(0, "BMD 9.9 mg/kg")         # not in the text
    rec = _ingest(_record(["PMC1"]), "PMC1", {"study_records": payload["records"]}, paras)
    assert len(rec.study_records) == 1
    assert rec.study_records[0].up_dose is None
    assert rec.study_records[0].up_dose_span is None
    assert rec.grounding_funnel.study_fields_dropped == 1


def test_the_other_registers_are_ingested_and_address_verified(monkeypatch):
    """Systems, quantitative, modulators, limitations and coverage.

    Sex and life stage were null on most study records of the 20-run study not
    because the papers were silent but because no prompt asked; these registers are
    the asking. A row whose address does not resolve keeps its fields and loses its
    span — the fields are facts about the study, not transcriptions of a sentence.
    """
    monkeypatch.setenv("ENABLE_FULL_PAPER_EXTRACTION", "true")
    paras = [_para("PMC1", 0, "Methods: male adult rats. Dosing was daily."),
             _para("PMC1", 1, "AhR induction preceded CYP1A1 by 2 h.")]
    dossier = {
        "systems": [{"species": "Rattus norvegicus", "sex": "male",
                     "life_stage": "adult", "test_system": "in vivo",
                     "paragraph_index": 0, "sentence_index": 0}],
        "quantitative": [{"kind": "time_scale", "statement": "induction precedes CYP1A1",
                          "value": "2 h", "paragraph_index": 1, "sentence_index": 0}],
        "modulators_and_feedback": [{"kind": "modulator", "factor": "fasting",
                                     "direction": "increases", "effect": "larger response",
                                     "paragraph_index": 99}],   # address does not resolve
        "limitations": [{"limitation": "single time point", "paragraph_index": 0,
                         "sentence_index": 1}],
        "section_coverage": {"sections_read": ["Methods", "Results"],
                             "sections_unusable": [{"section": "Table 2",
                                                    "reason": "not indexed"}]},
    }
    rec = _ingest(_record(["PMC1"]), "PMC1", dossier, paras)

    assert [(s.species, s.sex, s.life_stage) for s in rec.paper_systems] == [
        ("Rattus norvegicus", "male", "adult")]
    assert rec.paper_systems[0].span.verbatim_quote.startswith("Methods: male adult rats.")
    assert [(q.kind, q.value) for q in rec.quantitative_findings] == [("time_scale", "2 h")]
    assert [m.factor for m in rec.modulator_findings] == ["fasting"]
    assert rec.modulator_findings[0].span is None        # unresolved address, kept
    assert [l.limitation for l in rec.paper_limitations] == ["single time point"]
    cov = rec.section_coverage[0]
    assert cov.sections_read == ["Methods", "Results"]
    assert cov.sections_unusable[0]["section"] == "Table 2"
    assert cov.carries_no_evidence is False


def test_a_paper_with_no_evidence_still_declares_its_coverage(monkeypatch):
    """The distinction the empirical rating depends on: a paper that was read and
    carries nothing, versus a paper whose sections were never seen."""
    monkeypatch.setenv("ENABLE_FULL_PAPER_EXTRACTION", "true")
    paras = [_para("PMC1", 0, "A review of unrelated matters.")]
    rec = _ingest(_record(["PMC1"]), "PMC1", {
        "statements": [],
        "section_coverage": {"sections_read": ["Introduction", "Discussion"],
                             "paper_carries_no_evidence_for_this_ker": True}}, paras)
    assert rec.study_records == []
    assert rec.section_coverage[0].carries_no_evidence is True
    assert rec.section_coverage[0].sections_read == ["Introduction", "Discussion"]


def test_flag_off_keeps_the_single_call_retrieval_path(monkeypatch):
    from backend.assessment.study_extractor import extract_study_records

    monkeypatch.setenv("ENABLE_FULL_PAPER_EXTRACTION", "false")
    # table units are pooled without retrieval, so the legacy path needs no embeddings
    paras = [
        Paragraph(pmcid="PMC1", section_xpath="body/table-wrap", section_title="T",
                  paragraph_index=0, text="Rat BMD 0.5 mg/kg", unit_kind="table"),
        Paragraph(pmcid="PMC2", section_xpath="body/table-wrap", section_title="T",
                  paragraph_index=0, text="Mouse BMD 0.5 mg/kg", unit_kind="table"),
    ]
    store = PassageStore(paras)
    monkeypatch.setattr(store, "retrieve", lambda q, top_k=6: [])
    client = _Client({})
    extract_study_records(_record(["PMC1", "PMC2"]), store, client)
    assert len(client.models.prompts) == 1          # one pooled call, not one per paper


# ── 3b. applicability full-text scan ────────────────────────────────────────

def test_applicability_scan_renders_whole_paragraphs_not_the_ranked_quote():
    """Species / sex / life-stage sit in the sentences AROUND the ranked quote."""
    from backend.assessment.topic_engine import _format_passages
    from backend.models import PassageSpan
    from backend.retrieval.passage_store import RetrievedPassage

    para = _para("PMC1", 0,
                 "Methods: adult male Sprague-Dawley rats (n=25, 8 weeks) were dosed; "
                 "the key event was measured at 24 h.", title="Methods")
    hit = RetrievedPassage(
        paragraph=para, hybrid_score=0.8, quote="the key event was measured at 24 h",
        span=PassageSpan(pmcid="PMC1", section_xpath=para.section_xpath, paragraph_index=0,
                         char_start=0, char_end=10, verbatim_quote="Methods: a"),
    )
    record = _record(["PMC1"])
    record.articles_metadata = [{"pmcid": "PMC1", "authors": ["Smith J", "Doe A"],
                                "year": "2024"}]
    block = _format_passages([hit], record)

    assert "adult male Sprague-Dawley rats (n=25, 8 weeks)" in block   # was invisible
    # Europe PMC writes "Surname Initials", so the surname is the FIRST token here —
    # taking the last one rendered citations as "J et al., 2024".
    assert "Smith et al., 2024" in block
    assert "Methods" in block                                          # section labelled


@pytest.mark.parametrize("authors,expected", [
    (["Smith J"], "Smith, 2024"),
    (["Smith J", "Doe A"], "Smith et al., 2024"),
    # Multi-word surname: drop the trailing initials, keep the whole surname.
    # This used to assert "van et al., 2024" — taking the first token alone
    # truncated "van der Berg" to "van".
    (["van der Berg AB", "Doe A"], "van der Berg et al., 2024"),
    (["John Smith"], "Smith, 2024"),                      # "Given Surname" form
    ([], "PMC1 (record not retrieved)"),
])
def test_citation_surname_handling(authors, expected):
    from backend.assessment.topic_engine import _format_passages
    from backend.models import PassageSpan
    from backend.retrieval.passage_store import RetrievedPassage

    para = _para("PMC1", 0, "Methods: adult male rats were dosed for 28 days.", title="Methods")
    hit = RetrievedPassage(
        paragraph=para, hybrid_score=0.8, quote="adult male rats",
        span=PassageSpan(pmcid="PMC1", section_xpath=para.section_xpath, paragraph_index=0,
                         char_start=0, char_end=5, verbatim_quote="Metho"),
    )
    record = _record(["PMC1"])
    record.articles_metadata = [{"pmcid": "PMC1", "authors": authors, "year": "2024"}]
    assert expected in _format_passages([hit], record)


# ── 4. the flag ─────────────────────────────────────────────────────────────

@pytest.mark.parametrize("enabled", [True, False])
def test_assess_runs_the_pass_only_when_the_flag_is_on(monkeypatch, enabled):
    """Wiring check: assess() must honour the flag, and run the pass BEFORE the gather."""
    import backend.api.settings_mgr as sm
    monkeypatch.setenv("ENABLE_FULL_PAPER_EXTRACTION", "true" if enabled else "false")
    assert sm.get_flag("ENABLE_FULL_PAPER_EXTRACTION") is enabled

    assessor = _assessor([_para("PMC1", 0, f"Results: {QUOTE_A}.")], _Client({}))
    order: list[str] = []
    monkeypatch.setattr(assessor, "_full_paper_extraction",
                        lambda *a, **k: order.append("full_paper"))
    monkeypatch.setattr(assessor, "_gather", lambda *a, **k: order.append("gather"))
    monkeypatch.setattr(assessor, "_ensure_floor_axes", lambda *a, **k: None)
    # stop assess() after the gather stage (study extraction / verdict need an LLM)
    monkeypatch.setattr("backend.assessment.assessor.derive_ratings",
                        lambda *a, **k: (_ for _ in ()).throw(_Stop()))
    record = _record(["PMC1"])
    try:
        assessor.assess(record)
    except _Stop:
        pass

    assert order == (["full_paper", "gather"] if enabled else ["gather"])


class _Stop(Exception):
    """Sentinel used to end assess() once the gather stages have run."""


def test_the_dossier_defines_what_an_incidence_is():
    """Found by the reference run: 41 of 43 incidence values in the archived KER302
    records are hormone concentrations, not incidences. The field was being filled
    with the thing it is not, which makes a record say the study counted affected
    individuals when it measured a level. The register now says what an incidence is
    and that null is the correct answer for a continuous endpoint.
    """
    from backend.assessment import prompts
    p = prompts.build_paper_dossier_prompt(
        up="U", dn="D", ker_id="1", pmcid="PMC1",
        paper_body="x", truncated=False, citation=None)
    assert "COUNT or PROPORTION of affected units" in p
    assert "NOT an incidence" in p
    assert "Leaving it null is correct" in p


# ── the shape the model actually returns ─────────────────────────────────────

def test_a_plain_field_returned_as_a_grounded_object_does_not_kill_the_run():
    """A live run died on exactly this input.

    The dossier prompt asks for grounded fields as objects carrying a value
    plus the sentence it came from, and the model generalises that shape to
    the plain fields too. ``n_subjects`` came back as
    ``{"value": "Twenty", "paragraph_index": 7, "sentence_index": 0}`` where a
    string was declared, and the Pydantic error propagated out of the thread
    pool and aborted the whole assessment on paper 23 of 60 — forty minutes of
    retrieval discarded over one field.
    """
    import types

    from backend.assessment import study_extractor as sx
    from backend.models.evaluation import EvaluationRecord
    from backend.models.xsd_types import KERStructure, KeyEventStructure

    def _ke(n):
        return KeyEventStructure(id=f"ke-{n}", title=f"KE {n}",
                                 short_name=f"KE{n}", description="-")

    rec = EvaluationRecord(
        id="e1", ker_id="302", version=1, aop_wiki_snapshot_version="t",
        ker_structure=KERStructure(id="302", upstream_ke_id="u",
                                   downstream_ke_id="d"),
        upstream_ke=_ke("u"), downstream_ke=_ke("d"))
    item = {
        "species": {"value": "Rattus norvegicus"},
        "pmcid": "PMC123",
        "n_subjects": {"value": "Twenty", "paragraph_index": 7, "sentence_index": 0},
        "sex": {"value": "female"},
        "life_stage": "adult",
        "up_effect": True, "dn_effect": True,
    }
    store = types.SimpleNamespace(paragraph_at=lambda *a, **k: None)
    built, _dropped = sx._build_grounded_record(item, rec, store)

    assert built is not None
    assert built.n_subjects == "Twenty"
    assert built.sex == "female"
    assert built.species == "Rattus norvegicus"
    assert built.life_stage == "adult"


def test_an_empty_grounded_object_reads_as_absent_not_as_the_word_none():
    from backend.assessment.study_extractor import _plain
    assert _plain({"value": None}) is None
    assert _plain({}) is None
    assert _plain("") is None
    assert _plain(20) == "20"


# ── R-18: what the retrieve-driven gather adds on top of the dossier pass ────

#: One committed offline fixture, driving BOTH passes of the production pipeline in
#: the order assess() runs them, with a stubbed model on each. Four papers, each
#: carrying two findings; the dossier reads every paper and grounds both findings in
#: three of them, missing the fourth paper entirely. The gather then re-proposes
#: three spans the dossier already holds and one the dossier never reached.
#:
#: The fixture answers a STRUCTURAL question, not an empirical one: whether the two
#: passes' contributions are separately attributable and whether the gather's
#: duplicates are counted as duplicates of the dossier rather than disappearing into
#: the shared counter. It cannot estimate the real gather's marginal yield, which
#: depends on what a live model proposes.
_FIXTURE_FINDINGS = {
    "PMC1": ("exposure caused a dose-dependent increase in hepatocyte apoptosis",
             "apoptosis preceded the rise in serum ALT by 24 h"),
    "PMC2": ("caspase-3 activation was detected in exposed hepatocytes",
             "the effect was abolished by a caspase inhibitor"),
    "PMC3": ("serum ALT rose in a dose-dependent manner",
             "apoptotic index correlated with ALT at every dose"),
    "PMC4": ("mitochondrial membrane potential fell before apoptosis",
             "no apoptosis was seen in the vehicle group"),
}


def _fixture_paragraphs():
    out = []
    for pmcid, (a, b) in _FIXTURE_FINDINGS.items():
        out.append(_para(pmcid, 0, f"Results: {a}."))
        out.append(_para(pmcid, 1, f"Results: {b}.", section="body/sec[2]/p[1]"))
    return out


def _dossier_payloads():
    """What the dossier pass returns: both findings for PMC1-PMC3, nothing for PMC4."""
    payloads = {}
    for pmcid, (a, b) in _FIXTURE_FINDINGS.items():
        if pmcid == "PMC4":
            payloads[pmcid] = {"statements": []}
            continue
        payloads[pmcid] = {"statements": [
            _stmt(0, a, key="empirical_support"),
            dict(_stmt(1, b, key="biological_plausibility"),
                 section_xpath="body/sec[2]/p[1]"),
        ]}
    return payloads


def _gather_adds():
    """What the gather proposes: three spans the dossier already has, one it has not."""
    adds = []
    for pmcid in ("PMC1", "PMC2", "PMC3"):
        adds.append({"pmcid": pmcid, "paragraph_index": 0,
                     "section_xpath": "body/sec[1]/p[1]",
                     "verbatim_quote": _FIXTURE_FINDINGS[pmcid][0],
                     "consideration_key": "empirical_support",
                     "claim": f"gather restatement of {pmcid}", "stance": "supports",
                     "study_type": "Experimental — in vivo"})
    adds.append({"pmcid": "PMC4", "paragraph_index": 0,
                 "section_xpath": "body/sec[1]/p[1]",
                 "verbatim_quote": _FIXTURE_FINDINGS["PMC4"][0],
                 "consideration_key": "empirical_support",
                 "claim": "gather-only finding", "stance": "supports",
                 "study_type": "Experimental — in vivo"})
    return adds


class _GatherModels:
    """Proposes the add-batch on turn 1, concludes on turn 2 (as test_sharded_gather)."""

    def __init__(self, adds):
        self.adds = adds

    def generate_content(self, **kw):
        from backend import llm_types as types
        contents = kw.get("contents", [])
        concluded = any(getattr(c, "role", None) == "model" for c in contents)
        if concluded:
            parts = [types.Part(text="DONE")]
        else:
            parts = [types.Part(function_call=types.FunctionCall(
                name="add_grounded_statement", args=dict(a))) for a in self.adds]
        cand = type("C", (), {"content": types.Content(role="model", parts=parts),
                              "finish_reason": "STOP"})()
        return type("R", (), {"candidates": [cand]})()


def measure_gather_contribution():
    """Run both passes over the fixture and return the attribution counts.

    Reachable from the test below and from a console; it is the measurement the
    keep-or-remove decision on the gather needs, taken on the post-R-17 code (the
    gather's termination counters changed with that item, so a measurement taken
    before it would not describe this pipeline).
    """
    from backend.assessment.assessor import KERAssessor
    from backend.retrieval.passage_store import PassageStore

    paras = _fixture_paragraphs()
    record = _record(list(_FIXTURE_FINDINGS))
    assessor = KERAssessor(api_key="k", passage_store=PassageStore(paras),
                           client=_Client(_dossier_payloads()),
                           extraction_model="stub-extraction", verdict_model="stub-verdict")
    statements: list = []
    assessor._full_paper_extraction(record, statements, None, None, None)
    n_dossier = len(statements)
    assessor._dossier_statement_ids = {st.id for st in statements}

    assessor._client.models = _GatherModels(_gather_adds())
    assessor._gather(record, statements, None, None, None, target_per_key=6)

    return {
        "papers": len(_FIXTURE_FINDINGS),
        "dossier_statements": n_dossier,
        "gather_statements": len(statements) - n_dossier,
        "gather_proposals": len(_gather_adds()),
        "gather_duplicates_of_dossier": assessor._gather_dupes_of_dossier,
        "admitted_total": len(statements),
    }


def test_the_gathers_marginal_contribution_is_attributable(monkeypatch):
    from backend.assessment import assessor as A
    monkeypatch.setattr(A, "get_cap",
                        lambda k: {"MAX_ITER": 3, "MAX_STMTS_PER_KEY": 30}.get(k, 30))

    m = measure_gather_contribution()

    assert m["dossier_statements"] == 6           # 2 findings x 3 papers read usefully
    assert m["gather_proposals"] == 4
    assert m["gather_duplicates_of_dossier"] == 3  # re-proposed a dossier span
    assert m["gather_statements"] == 1             # one paper the dossier never reached
    assert m["admitted_total"] == 7
