"""The two syntheses and the overall narrative, to Handbook A.3.6 / A.3.11 / A.3.12
(plan step 4.7).

Each of the three had a specific, observed defect: the uncertainties section was a
free synthesis with no way to tell an empty class from an unexamined one; the KER
description never asked how MUCH change in the upstream event is needed, and lost
ten of twenty runs to a parse error; and the overall narrative was never told which
axes abstained, so it characterised a missing input as if it had been rated.
"""
from __future__ import annotations

from backend.assessment import prompts
from backend.assessment.topic_engine import (
    _append_uncertainty_classes, _disconfirming_effort, _join_paragraphs,
)
from backend.assessment.verdict_engine import _axis_status_block
from backend.models import (
    ConfidenceLevel, EvaluationRecord, KERDetailLevel, KERStructure,
    KeyEventStructure,
)
from backend.models.evaluation import ConsiderationResult, EvidenceConfidence


def _record():
    return EvaluationRecord(
        id="e1", ker_id="1", version=1, aop_wiki_snapshot_version="x",
        ker_structure=KERStructure(id="k", upstream_ke_id="u", downstream_ke_id="d",
                                   detail_level=KERDetailLevel.HYPOTHETICAL),
        upstream_ke=KeyEventStructure(id="u", title="KEup", short_name="u", description=""),
        downstream_ke=KeyEventStructure(id="d", title="KEdown", short_name="d", description=""),
    )


def _axis(rating, empty_reason=None):
    return ConsiderationResult(
        rating=rating, evidence_confidence=EvidenceConfidence.INSUFFICIENT,
        narrative="n", uncertainties="u",
        **({"empty_reason": empty_reason} if empty_reason else {}))


# ── A.3.11 uncertainties ─────────────────────────────────────────────────────

def test_the_four_handbook_classes_are_named_and_an_empty_one_says_so():
    p = prompts.build_uncertainties_synthesis_prompt("U", "D", "per-topic")
    assert "EMPIRICAL CONTRADICTION" in p
    assert "GAPS IN BIOLOGICAL UNDERSTANDING" in p
    assert "EXPERIMENTAL DETAILS EXPLAINING APPARENT DEVIATIONS" in p
    assert "VARIABLES BOUNDING HOW WELL CONCORDANCE CAN BE ASSESSED" in p
    assert "indistinguishable from an unexamined one" in p
    assert '"none_found"' in p


def test_the_regulatory_impact_filter_is_applied_visibly_not_silently():
    """§3G-ii directs that academic-interest uncertainties need not be described.
    Brevity is the intended result — so the exclusions are listed, or a reader
    cannot tell a filtered section from a thin one."""
    p = prompts.build_uncertainties_synthesis_prompt("U", "D", "per-topic")
    assert "REGULATORY-IMPACT FILTER" in p
    assert "excluded_as_low_impact" in p
    assert "Brevity here is the\nintended result, not thinness." in p

    rendered = _append_uncertainty_classes("Synthesis.", {
        "by_class": [{"class": "empirical_contradiction", "items": []},
                     {"class": "biological_gap", "items": ["regulation unknown"]}],
        "excluded_as_low_impact": [
            {"uncertainty": "assay nomenclature", "reason": "no regulatory bearing"}],
    })
    assert "none found in the literature read for this run" in rendered
    assert "regulation unknown" in rendered
    assert "assay nomenclature" in rendered
    assert "the filter is visible rather than silent" in rendered


def test_an_absence_of_counter_evidence_is_reported_against_the_effort():
    """"No contradicting evidence was found" is unfalsifiable on its own; an axis
    the run never queried is unexamined, not clear."""
    rec = _record()
    assert _disconfirming_effort(rec) == ""            # nothing recorded → say nothing
    rec.prisma_counts = {"counter_retrieval_calls": 4,
                         "counter_queries_empirical_support": 4}
    block = _disconfirming_effort(rec)
    assert "Disconfirming queries issued across all axes: 4" in block
    assert "empirical support: 4 disconfirming quer(ies)" in block
    assert "biological plausibility: not recorded" in block

    p = prompts.build_uncertainties_synthesis_prompt(
        "U", "D", "per-topic", disconfirming_effort=block)
    assert "unexamined rather than established" in p


def test_the_authors_own_limitations_are_offered_first_hand():
    p = prompts.build_uncertainties_synthesis_prompt(
        "U", "D", "per-topic", limitations="- [PMC1] single time point")
    assert "- [PMC1] single time point" in p
    assert "WHAT THE PAPERS' OWN AUTHORS SAY" in p


# ── A.3.12 KER description ───────────────────────────────────────────────────

def test_the_description_asks_how_much_change_is_needed():
    """§3E. A description asserting that one event leads to another without saying
    how much of it is not a KER description."""
    p = prompts.build_ker_description_prompt("U", "D", "EV")
    assert "PERTURBATION SPECIFICITY" in p
    assert '"perturbation_magnitude"' in p and '"perturbation_duration"' in p
    assert "do NOT substitute a plausible-sounding" in p
    # not established is a finding about the evidence, not a failure
    assert "honest answer for most relationships" in p


def test_the_narrative_returns_as_paragraphs_so_a_newline_cannot_break_it():
    p = prompts.build_ker_description_prompt("U", "D", "EV")
    assert '"narrative":["<paragraph 1>"' in p
    assert _join_paragraphs(["one", "two"]) == "one\n\ntwo"
    assert _join_paragraphs(["one", "  ", ""]) == "one"
    # a plain string still renders, for stored records
    assert _join_paragraphs("single") == "single"
    assert _join_paragraphs(None) == ""


# ── A.3.6 overall narrative ──────────────────────────────────────────────────

def test_an_abstaining_axis_is_named_not_characterised():
    """Observed on KER302 replicate 5: the narrative described an abstaining axis
    as if it had been rated. The empty_reason was on the record all along."""
    block = _axis_status_block(
        ("Biological plausibility", _axis(ConfidenceLevel.HIGH)),
        ("Empirical support", _axis(ConfidenceLevel.NOT_SPECIFIED,
                                    "no admissible evidence was grounded")),
    )
    assert "Biological plausibility: rated High" in block
    assert "Empirical support: NOT ASSESSED" in block
    assert "no admissible evidence was grounded" in block

    p = prompts.build_overall_woe_prompt("U", "D", "High", "bp", "Not Specified",
                                         "emp", "Low", "qu", axis_status=block)
    assert "do NOT characterise its strength" in p
    assert "are different claims" in p


def test_an_abstention_with_no_recorded_reason_is_marked_unknown():
    """Silence about why an axis abstained is itself reported, rather than being
    filled in with a plausible reason."""
    block = _axis_status_block(
        ("Quantitative understanding", _axis(ConfidenceLevel.NOT_SPECIFIED)))
    assert "no reason was recorded" in block


def test_the_status_block_is_absent_rather_than_empty_when_nothing_abstained():
    p = prompts.build_overall_woe_prompt("U", "D", "High", "b", "High", "e",
                                         "High", "q")
    assert "AXIS STATUS" not in p
