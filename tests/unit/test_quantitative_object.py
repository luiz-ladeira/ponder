"""The quantitative-object detector and the QU reachability note (plan step 4.9).

Quantitative understanding read Low in 20 of 20 runs of the study. Two explanations
fit that and they call for opposite fixes: either the Annex 2 rubric is unreachable
from verbatim-quotable literature, or the corpus never held a quantitative object
to cite. Nothing in the record distinguished them. The detector answers the second
question deterministically; the reachability note states the first.
"""
from __future__ import annotations

from backend.assessment.quantitative_object import (
    REACHABILITY_NOTE, detect,
)
from backend.models import (
    EvaluationRecord, GroundedStatement, KERDetailLevel, KERStructure,
    KeyEventStructure, PassageSpan, StatementStatus, StudyEvidenceRecord,
)
from backend.models.evaluation import QuantitativeFinding


def _record():
    return EvaluationRecord(
        id="e1", ker_id="1", version=1, aop_wiki_snapshot_version="x",
        ker_structure=KERStructure(id="k", upstream_ke_id="u", downstream_ke_id="d",
                                   detail_level=KERDetailLevel.HYPOTHETICAL),
        upstream_ke=KeyEventStructure(id="u", title="KEup", short_name="u", description=""),
        downstream_ke=KeyEventStructure(id="d", title="KEdown", short_name="d", description=""),
    )


def _stmt(quote, pmcid="PMC1", status=StatementStatus.ACCEPTED):
    return GroundedStatement(
        id=f"s-{abs(hash(quote)) % 9999}", evaluation_id="e1",
        consideration_key="quantitative_understanding", claim="claim",
        supports=True, status=status,
        span=PassageSpan(pmcid=pmcid, section_xpath="x", paragraph_index=0,
                         char_start=0, char_end=len(quote), verbatim_quote=quote),
    )


# ── what counts as a quantitative object ─────────────────────────────────────

def test_a_point_estimate_with_units_counts():
    rec = _record()
    rec.statements = [_stmt("Receptor activation gave an EC50 = 12 uM in this assay.")]
    q = detect(rec)
    assert q.found is True and q.has_point_estimate is True
    assert q.evidence[0][0] == "point_estimate"


def test_a_direction_without_a_quantity_does_not_count_and_is_counted():
    """"Increased in a dose-dependent manner" is a direction, not a quantity.
    Treating it as one is how a Low rating comes to look unjustified; reporting how
    many such statements there were is the answer to "the detector missed the
    obvious"."""
    rec = _record()
    rec.statements = [_stmt("CYP1A1 increased in a dose-dependent manner.")]
    q = detect(rec)
    assert q.found is False
    assert q.direction_only_count == 1
    assert "describe a dose- or time-dependent DIRECTION" in q.summary()


def test_a_fitted_model_counts():
    rec = _record()
    rec.statements = [_stmt("The data were fitted to a Hill model (R2 = 0.97).")]
    assert detect(rec).has_equation is True


def test_a_measured_lag_counts():
    rec = _record()
    rec.statements = [_stmt("Induction was detected within 2 h of exposure.")]
    assert detect(rec).has_measured_lag is True


def test_the_quote_is_scanned_not_the_models_paraphrase():
    """A number in the claim that is not in the quote is not grounded, so the claim
    is not what the detector reads."""
    rec = _record()
    s = _stmt("The response rose with concentration.")
    s.claim = "The EC50 was 12 uM."          # paraphrase, ungrounded
    rec.statements = [s]
    assert detect(rec).found is False


def test_a_rejected_statement_contributes_nothing():
    rec = _record()
    rec.statements = [_stmt("EC50 = 12 uM", status=StatementStatus.REJECTED)]
    assert detect(rec).found is False


def test_the_dossier_register_is_scanned_too():
    """The two sources fail in opposite directions: a statement carries the claim
    but may paraphrase the number away, a register row carries the number but only
    where a paper was asked."""
    rec = _record()
    rec.quantitative_findings = [QuantitativeFinding(
        pmcid="PMC2", kind="response_response",
        statement="half-maximal induction", value="IC50 4.2 nM")]
    assert detect(rec).has_point_estimate is True


def test_a_study_record_with_both_doses_grounded_is_a_quantitative_object():
    """Each dose is span-verified and the record pairs them, so the relationship is
    measured even where no single sentence states it as one."""
    rec = _record()
    span = PassageSpan(pmcid="PMC3", section_xpath="x", paragraph_index=0,
                       char_start=0, char_end=4, verbatim_quote="0.5 mg/kg")
    rec.study_records = [StudyEvidenceRecord(
        id="r1", evaluation_id="e1", pmcid="PMC3", species="Rattus norvegicus",
        up_effect=True, dn_effect=True, up_dose="0.5 mg/kg", up_dose_span=span,
        dn_dose="2.0 mg/kg", dn_dose_span=span)]
    q = detect(rec)
    assert q.has_point_estimate is True
    assert q.evidence[0][0] == "paired_doses"


# ── what the absence is reported as ──────────────────────────────────────────

def test_an_empty_result_is_stated_as_a_finding_about_the_citable_evidence():
    q = detect(_record())
    assert q.found is False
    assert "No quantitative object was found" in q.summary()
    assert "no benchmark dose, EC/IC value or threshold with units" in q.summary()
    # the note says why Low may be about the corpus rather than the relationship
    assert "reports the state of the citable evidence" in REACHABILITY_NOTE
    assert "predictable from a measured value" in REACHABILITY_NOTE


def test_detection_is_pure():
    rec = _record()
    rec.statements = [_stmt("EC50 = 12 uM")]
    before = rec.model_dump_json()
    detect(rec)
    assert rec.model_dump_json() == before


# ── the axis finally has a corpus pass of its own ────────────────────────────

def test_quantitative_understanding_gets_its_own_corpus_pass():
    """It had an empty clause and kind=SYNTHESIS, and the pass filter keyed on kind
    — so every paper the axis reasoned over had been retrieved for the mechanism or
    concordance queries."""
    from backend.assessment.assessor import build_topic_queries
    q = build_topic_queries("(AHR) AND (ARNT)", ["quantitative_understanding"])
    assert "quantitative_understanding" in q
    assert "benchmark dose" in q["quantitative_understanding"]
    assert "EC50" in q["quantitative_understanding"]


def test_the_quantitative_pass_has_its_own_budget():
    """Sharing MAX_FULL_TEXT would let this pass displace the mechanism papers the
    plausibility axis depends on."""
    from backend.api.settings_mgr import get_cap
    assert int(get_cap("MAX_QUANT_FULL_TEXT")) == 15

    from backend.assessment.run_provenance import capture_fingerprint
    assert "MAX_QUANT_FULL_TEXT" in capture_fingerprint("x").caps

    import inspect

    from backend.api import app
    src = inspect.getsource(app)
    assert 'get_cap("MAX_QUANT_FULL_TEXT")' in src
