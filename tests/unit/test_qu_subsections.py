"""The three QU subsections and modulating factors, to Handbook A.3.8 / A.3.10
(plan step 4.4).

These subsections are the substantive quantitative output of an assessment: the
rating itself is one word, and Annex 2 defines that word in terms of exactly the
characteristics tested here. Each requirement below is a property of the STRUCTURE
rather than of the paragraph, so it can be checked without reading prose.
"""
from __future__ import annotations

from backend.assessment import prompts
from backend.assessment.topic_engine import (
    _qu_structured, _render_registers, _verified_rows,
)
from backend.models import (
    EvaluationRecord, KERDetailLevel, KERStructure, KeyEventStructure,
)
from backend.models.evaluation import ModulatorFinding, QuantitativeFinding
from backend.retrieval.jats import Paragraph


def _record():
    return EvaluationRecord(
        id="e1", ker_id="1", version=1, aop_wiki_snapshot_version="x",
        ker_structure=KERStructure(id="k", upstream_ke_id="u", downstream_ke_id="d",
                                   detail_level=KERDetailLevel.HYPOTHETICAL),
        upstream_ke=KeyEventStructure(id="u", title="KEup", short_name="u", description=""),
        downstream_ke=KeyEventStructure(id="d", title="KEdown", short_name="d", description=""),
    )


class _Store:
    def __init__(self, paras): self._paragraphs = paras


def _para(pmcid, idx, text):
    return Paragraph(pmcid=pmcid, section_xpath="body/sec[1]", section_title="Results",
                     paragraph_index=idx, text=text, unit_kind="paragraph")


# ── A.3.10: what each subsection must state ──────────────────────────────────

def test_response_response_never_leaves_precision_blank():
    """A blank precision field reads as an oversight; "not reported" is a finding
    about the relationship, and Annex 2 is read against it."""
    out = _qu_structured("response_response_relationship", {})
    assert out["certainty"] == "precision is not reported"
    assert out["form"] == "not characterised"
    assert out["validated_out_of_sample"] == "not stated"


def test_every_lag_declares_measured_or_inferred():
    """An inferred lag used as a measured one is how temporal concordance gets
    over-claimed, so an unstated basis is marked rather than assumed."""
    out = _qu_structured("time_scale", {"lags": [
        {"lag": "2 h", "basis": "measured"},
        {"lag": "24 h", "basis": "guessed"},     # not one of the two
        {"lag": "6 h"},                          # omitted entirely
        {"basis": "measured"},                   # no lag at all → not a row
    ]})
    assert [r["basis"] for r in out["lags"]] == ["measured", "not stated", "not stated"]
    assert all(r["sampling_interval"] for r in out["lags"])


def test_every_feedback_loop_carries_a_sign():
    out = _qu_structured("feedback_loops", {"loops": [
        {"loop": "HPA axis", "sign": "NEGATIVE"},
        {"loop": "receptor down-regulation", "sign": "maybe"},
        {"sign": "positive"},                     # unnamed → not a loop
    ]})
    assert [r["sign"] for r in out["loops"]] == ["negative", "unresolved"]
    assert all(r["homeostatic_limit"] for r in out["loops"])


def test_the_prompts_name_the_handbook_characteristics():
    rr = prompts.build_qu_subtopic_prompt("response_response_relationship", "U", "D", "E")
    assert "VALIDATION CONTEXT" in rr and "factor of N" in rr
    ts = prompts.build_qu_subtopic_prompt("time_scale", "U", "D", "E")
    assert "SAMPLING INTERVAL" in ts and "MEASURED OR INFERRED" in ts
    # the consequence, not just the field: a 24 h sample cannot resolve a 2 h lag
    assert "NOT evidence" in ts
    fb = prompts.build_qu_subtopic_prompt("feedback_loops", "U", "D", "E")
    assert "HOMEOSTATIC LIMIT" in fb and "WHAT IT ACTS ON" in fb


def test_an_absent_characteristic_is_named_rather_than_skipped():
    p = prompts.build_qu_subtopic_prompt("time_scale", "U", "D", "E")
    assert "An absent characteristic is NAMED, not skipped" in p


# ── the registers reach the right subsection ─────────────────────────────────

def test_each_subsection_receives_only_its_own_register():
    rec = _record()
    rec.quantitative_findings = [
        QuantitativeFinding(pmcid="PMC1", kind="response_response",
                            statement="sigmoidal over 1-100 nM", value="EC50 10 nM"),
        QuantitativeFinding(pmcid="PMC2", kind="time_scale",
                            statement="induction at 2 h", value="2 h"),
        QuantitativeFinding(pmcid="PMC3", kind="", statement="untagged finding"),
    ]
    rec.modulator_findings = [
        ModulatorFinding(pmcid="PMC4", kind="feedback", factor="receptor down-regulation",
                         direction="negative", effect="damps response"),
        ModulatorFinding(pmcid="PMC5", kind="modulator", factor="fasting",
                         direction="increases", effect="larger response"),
    ]
    rr = _render_registers(rec, "response_response_relationship")
    ts = _render_registers(rec, "time_scale")
    fb = _render_registers(rec, "feedback_loops")

    assert "EC50 10 nM" in rr and "induction at 2 h" not in rr
    assert "induction at 2 h" in ts and "sigmoidal" not in ts
    # an untagged quantitative finding is shown to both rather than lost: its
    # absence would make the register's emptiness an artefact of the tagging
    assert "untagged finding" in rr and "untagged finding" in ts
    # feedback and modulators are different sections
    assert "receptor down-regulation" in fb and "fasting" not in fb


# ── A.3.8: modulating factors, verified or not published ─────────────────────

def test_a_row_whose_quote_does_not_verify_never_reaches_the_table():
    paras = [_para("PMC1", 0, "Fasting increased the response four-fold.")]
    rows = [
        {"factor": "Fasting", "pmcid": "PMC1",
         "verbatim_quote": "increased the response four-fold"},
        {"factor": "Invented", "pmcid": "PMC1",
         "verbatim_quote": "decreased the response ten-fold"},   # not in the text
        {"factor": "No quote", "pmcid": "PMC1"},                 # uncheckable
        {"factor": "No paper", "verbatim_quote": "Fasting increased"},
    ]
    kept, dropped = _verified_rows(rows, _record(), _Store(paras))
    assert [r["factor"] for r in kept] == ["Fasting"]
    assert kept[0]["span_verified"] is True
    assert dropped == 3


def test_rows_are_kept_when_there_is_nothing_to_verify_against():
    """No passage store means no verification is possible. Rows are kept and the
    caller says they are unverified — silently deleting them would misreport the
    evidence as absent."""
    rows = [{"factor": "Fasting", "pmcid": "PMC1", "verbatim_quote": "x"}]
    kept, dropped = _verified_rows(rows, _record(), None)
    assert len(kept) == 1 and dropped == 0


def test_the_prompt_states_the_exclusions_and_offers_a_rejected_list():
    """Naming what a prompt wants produces more of it. The exclusions and the
    rejected list are the controls on that."""
    p = prompts.build_modulating_factors_prompt("U", "D", "E")
    assert "NOT a modulating factor" in p
    assert "that is applicability" in p          # species/sex/life-stage excluded
    assert "DIFFERENT pathway" in p              # a separate causal route excluded
    assert "plausible, expected, or likely" in p
    assert '"rejected"' in p
    assert "DROPS any row whose quote does not verify" in p
    assert "An\nempty table is a legitimate result" in p
