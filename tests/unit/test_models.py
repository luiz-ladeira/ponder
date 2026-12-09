"""Phase 1 model tests — qualitative rating model and the no-span invariant."""

import pytest
from pydantic import ValidationError

from backend.models import (
    ConfidenceLevel,
    ConsiderationResult,
    EvidenceConfidence,
    GroundedStatement,
    PassageSpan,
    TailoredBHAssessment,
)


# ── ConsiderationResult (qualitative — no score field) ────────────────────────

def test_consideration_result_valid():
    cr = ConsiderationResult(
        rating=ConfidenceLevel.HIGH,
        evidence_confidence=EvidenceConfidence.HIGH,
        narrative="Test narrative.",
        uncertainties="None identified.",
    )
    assert cr.rating == ConfidenceLevel.HIGH


def test_consideration_result_has_no_score_field():
    cr = ConsiderationResult(
        rating=ConfidenceLevel.NOT_SPECIFIED,
        evidence_confidence=EvidenceConfidence.INSUFFICIENT,
        narrative="No evidence.",
        uncertainties="Unknown.",
    )
    assert not hasattr(cr, "score")


def test_tailored_bh_has_no_overall_score_field():
    cr = ConsiderationResult(
        rating=ConfidenceLevel.LOW,
        evidence_confidence=EvidenceConfidence.LOW,
        narrative="x", uncertainties="y",
    )
    tbh = TailoredBHAssessment(
        biological_plausibility=cr,
        essentiality=cr,
        empirical_support=cr,
        overall_ker_woe=ConfidenceLevel.LOW,
        rollup_rationale="r",
    )
    assert not hasattr(tbh, "overall_score")


# ── GroundedStatement — no-span invariant ────────────────────────────────────

def test_grounded_statement_requires_span():
    span = PassageSpan(
        pmcid="PMC123",
        section_xpath="body/sec[1]/p[1]",
        paragraph_index=0,
        char_start=10,
        char_end=50,
        verbatim_quote="this is a test quote",
    )
    stmt = GroundedStatement(
        id="abc",
        evaluation_id="eval1",
        consideration_key="tbh_biological_plausibility",
        claim="Test claim.",
        span=span,
        study_design_tier=2,
        supports=True,
    )
    assert stmt.span.pmcid == "PMC123"


def test_grounded_statement_tier_bounds():
    with pytest.raises(ValidationError):
        GroundedStatement(
            id="x",
            evaluation_id="e",
            consideration_key="k",
            claim="c",
            span=PassageSpan(pmcid="P", section_xpath="s", paragraph_index=0,
                             char_start=0, char_end=5, verbatim_quote="hello"),
            study_design_tier=7,  # out of range (valid is 1..6)
            supports=True,
        )


# ── R-16: corroboration provenance on GroundedStatement ────────────────────

def _span() -> PassageSpan:
    return PassageSpan(pmcid="PMC123", section_xpath="body/sec[1]/p[1]", paragraph_index=0,
                       char_start=0, char_end=5, verbatim_quote="hello")


def test_legacy_stored_statement_defaults_to_one_corroboration():
    """Statements persist as JSON payloads, so a row written before the fields exist
    must still load — and must read as 'grounded once', never as zero."""
    legacy = {
        "id": "legacy-1",
        "evaluation_id": "e1",
        "consideration_key": "biological_plausibility",
        "claim": "Legacy claim.",
        "span": _span().model_dump(),
        "supports": True,
    }
    stmt = GroundedStatement.model_validate(legacy)
    assert stmt.corroboration_count == 1
    assert stmt.corroborated_by_evaluation_ids == []


def test_corroboration_count_cannot_fall_below_one():
    with pytest.raises(ValidationError):
        GroundedStatement(id="x", evaluation_id="e", consideration_key="k", claim="c",
                          span=_span(), supports=True, corroboration_count=0)


def test_store_round_trip_preserves_an_incremented_corroboration_count(tmp_path):
    """The increment survives persistence: the payload is JSON, so this is the whole
    of the storage contract for the two fields (no DDL change)."""
    import uuid

    from backend.models import EvaluationRecord, KERDetailLevel, KERStructure
    from backend.models.xsd_types import KeyEventStructure
    from backend.store import CausalityStore

    stmt = GroundedStatement(
        id=str(uuid.uuid4()), evaluation_id="e1",
        consideration_key="biological_plausibility", claim="Corroborated claim.",
        span=_span(), supports=True,
        corroboration_count=3, corroborated_by_evaluation_ids=["e_old_1", "e_old_2"],
    )
    rec = EvaluationRecord(
        id="e1", ker_id="100", version=1, aop_wiki_snapshot_version="t",
        ker_structure=KERStructure(id="k", upstream_ke_id="ke1", downstream_ke_id="ke2",
                                   detail_level=KERDetailLevel.HYPOTHETICAL),
        upstream_ke=KeyEventStructure(id="ke1", title="up", short_name="ke1", description=""),
        downstream_ke=KeyEventStructure(id="ke2", title="dn", short_name="ke2", description=""),
        statements=[stmt],
    )
    store = CausalityStore(str(tmp_path / "rt.duckdb"))
    try:
        store.save_evaluation(rec)
        loaded = store.get_evaluation("e1")
    finally:
        store.close()

    assert loaded is not None
    [back] = loaded.statements
    assert back.corroboration_count == 3
    assert back.corroborated_by_evaluation_ids == ["e_old_1", "e_old_2"]
