"""
Empirical-support concordance tests (design §3, §5.2):
  - grounded per-species study-record extraction (no-quote-without-span)
  - per-species concordance reasoning fed by real study records
  - per-topic query construction + biological-plausibility relaxed window (§2)
"""

from __future__ import annotations

import json

import pytest
import uuid

from backend.models import (
    EvaluationRecord, KeyEventStructure, KERStructure, KERDetailLevel,
    StudyEvidenceRecord, PassageSpan,
)
from backend.retrieval.jats import Paragraph
from backend.assessment.study_extractor import (
    extract_study_records, format_study_records,
)
from backend.assessment.assessor import build_topic_queries, topic_date_window


# ── a tiny in-memory passage store ────────────────────────────────────────────

class _Store:
    def __init__(self, paras):
        self._paragraphs = paras

    def retrieve(self, query, top_k=6):
        class _RP:
            def __init__(self, p): self.paragraph = p
        return [_RP(p) for p in self._paragraphs[:top_k]]


def _para(pmcid, idx, text, kind="table"):
    return Paragraph(pmcid=pmcid, section_xpath="body/table-wrap", section_title="T",
                     paragraph_index=idx, text=text, unit_kind=kind)


def _record():
    return EvaluationRecord(
        id="eval1", ker_id="1", version=1, aop_wiki_snapshot_version="x",
        ker_structure=KERStructure(id="k", upstream_ke_id="u", downstream_ke_id="d",
                                   detail_level=KERDetailLevel.HYPOTHETICAL),
        upstream_ke=KeyEventStructure(id="u", title="KEup", short_name="u", description=""),
        downstream_ke=KeyEventStructure(id="d", title="KEdown", short_name="d", description=""),
    )


# ── extraction fake LLM ────────────────────────────────────────────────────────

class _FakeModels:
    def __init__(self, payload): self._payload = payload; self.calls = 0
    def generate_content(self, **kwargs):
        self.calls += 1
        class _R: text = json.dumps(self._payload)
        return _R()


class _FakeClient:
    def __init__(self, payload): self.models = _FakeModels(payload)


# ── tests ──────────────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def _retrieval_path(monkeypatch):
    """These tests cover the retrieval-driven fallback, so the flag is off.

    In section-complete mode the study records come from the paper dossier
    (one read per paper, register 3) and ``extract_study_records`` defers to it —
    that behaviour is pinned separately below.
    """
    monkeypatch.setenv("ENABLE_FULL_PAPER_EXTRACTION", "false")


def test_dossier_mode_defers_to_the_dossier_register(monkeypatch):
    """No second per-paper pass: in section-complete mode this extractor makes no
    call at all, because the dossier read already compiled register 3."""
    monkeypatch.setenv("ENABLE_FULL_PAPER_EXTRACTION", "true")
    store = _Store([_para("PMC1", 0, "Rat BMD 0.5 mg/kg")])
    client = _FakeClient({"records": [{"species": "Rattus norvegicus", "pmcid": "PMC1"}]})
    assert extract_study_records(_record(), store, client) == []
    assert client.models.calls == 0


def test_extraction_grounds_each_field_and_drops_ungrounded():
    paras = [
        _para("PMC1", 0, "Rat KEup BMD 0.5 mg/kg incidence 40%"),
        _para("PMC1", 1, "Rat KEdown BMD 2.0 mg/kg incidence 20%"),
    ]
    store = _Store(paras)
    payload = {"records": [{
        "species": "Rattus norvegicus", "pmcid": "PMC1",
        "up_effect": True,
        "up_dose": {"value": "0.5 mg/kg", "pmcid": "PMC1", "paragraph_index": 0,
                    "verbatim_quote": "BMD 0.5 mg/kg"},
        "up_incidence": {"value": "40%", "pmcid": "PMC1", "paragraph_index": 0,
                         "verbatim_quote": "incidence 40%"},
        "dn_effect": True,
        "dn_dose": {"value": "2.0 mg/kg", "pmcid": "PMC1", "paragraph_index": 1,
                    "verbatim_quote": "BMD 2.0 mg/kg"},
        # This one is NOT present verbatim → must be dropped (no-quote-without-span).
        "dn_incidence": {"value": "99%", "pmcid": "PMC1", "paragraph_index": 1,
                         "verbatim_quote": "incidence 99% NOT IN TEXT"},
    }]}
    recs = extract_study_records(_record(), store, _FakeClient(payload))
    assert len(recs) == 1
    r = recs[0]
    assert r.species == "Rattus norvegicus"
    # grounded fields kept with spans
    assert r.up_dose == "0.5 mg/kg" and isinstance(r.up_dose_span, PassageSpan)
    assert r.up_incidence == "40%" and r.up_incidence_span is not None
    assert r.dn_dose == "2.0 mg/kg" and r.dn_dose_span is not None
    # ungrounded field dropped (value None, span None)
    assert r.dn_incidence is None and r.dn_incidence_span is None


def test_extraction_no_client_returns_empty():
    store = _Store([_para("PMC1", 0, "x")])
    assert extract_study_records(_record(), store, None) == []


def test_extraction_skips_record_without_species():
    store = _Store([_para("PMC1", 0, "Rat BMD 0.5 mg/kg")])
    payload = {"records": [{"species": "", "pmcid": "PMC1"}]}
    assert extract_study_records(_record(), store, _FakeClient(payload)) == []


def test_format_study_records_for_prompt():
    span = PassageSpan(pmcid="PMC1", section_xpath="b", paragraph_index=0,
                       char_start=0, char_end=5, verbatim_quote="x")
    rec = StudyEvidenceRecord(
        id="s", evaluation_id="e", species="Rat", pmcid="PMC1",
        up_effect=True, up_dose="0.5 mg/kg", up_dose_span=span,
        dn_effect=True, dn_dose="2.0 mg/kg", dn_dose_span=span,
    )
    txt = format_study_records([rec])
    assert "Rat" in txt and "0.5 mg/kg" in txt and "2.0 mg/kg" in txt
    assert "KEup" in txt and "KEdown" in txt


def test_format_empty_study_records():
    assert "no per-species study records" in format_study_records([])


# ── per-topic queries + BP relaxed window (design §2) ──────────────────────────

def test_build_topic_queries_builds_a_pass_only_where_one_runs():
    """
    A pass is built ONLY for the axes whose corpus the mechanism query cannot
    produce: the three applicability axes and empirical support. Biological
    plausibility uses the base query (plus the date-relaxed pass), so it gets no
    entry — a key here would claim a search the run does not make (A5/A11).
    """
    q = build_topic_queries("AhR signalling", ["biological_plausibility", "empirical_support"])
    assert "empirical_support" in q
    assert "AhR signalling" in q["empirical_support"]
    assert "concordance" in q["empirical_support"].lower()
    assert "biological_plausibility" not in q


def test_build_topic_queries_only_axes_with_their_own_corpus():
    q = build_topic_queries("base", ["ker_description", "taxonomic_applicability",
                                      "evidence_strategy", "biological_plausibility"])
    assert "taxonomic_applicability" in q
    assert "conservation" in q["taxonomic_applicability"].lower()
    # prose/meta topics and BP get no dedicated pass
    assert "ker_description" not in q
    assert "evidence_strategy" not in q
    assert "biological_plausibility" not in q


def test_bp_relaxes_date_window():
    assert topic_date_window("biological_plausibility") is None
    assert topic_date_window("empirical_support") == 15
    assert topic_date_window("quantitative_understanding") == 15


def test_empirical_prompt_includes_study_records():
    # End-to-end: study records flow into the verdict prompt via the engine ctx.
    from backend.assessment import verdict_engine as VE
    span = PassageSpan(pmcid="PMC1", section_xpath="b", paragraph_index=0,
                       char_start=0, char_end=5, verbatim_quote="x")
    rec = _record()
    rec.study_records = [StudyEvidenceRecord(
        id="s", evaluation_id=rec.id, species="Zebrafish", pmcid="PMC1",
        up_effect=True, up_dose="1 uM", up_dose_span=span,
        dn_effect=True, dn_time="48 h", dn_time_span=span,
    )]
    ctx = VE.build_evidence_context(rec)
    ctx["study_records"] = format_study_records(rec.study_records)
    # The builder now also returns the handle map its evidence block printed,
    # so a rating can name the statements each claim rests on.
    prompt, refs = VE._build_topic_prompt("empirical_support", ctx)
    assert isinstance(refs, dict)
    assert "Zebrafish" in prompt
    assert "CONCORDANCE" in prompt  # §5.2 verbatim defining text
