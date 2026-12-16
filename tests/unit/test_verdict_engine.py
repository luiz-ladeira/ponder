"""
Tests for the per-topic qualitative verdict engine (Handbook-aligned).

The LLM client is mocked in every test (no network in CI). The engine now runs
one reasoning call per rated topic; the fake client returns the same per-topic
JSON payload for each call. The deterministic parts — admissibility, the
supporting-evidence gate, the ordinal cross-check, the BP-anchored roll-up,
sticky overrides, and the stale flag — are exercised directly.

Essentiality has been removed from KER scope; the third rated axis is now
quantitative understanding.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from backend.models import (
    ConfidenceLevel,
    EvidenceConfidence,
    EvaluationRecord,
    GroundedStatement,
    KeyEventStructure,
    KERStructure,
    KERDetailLevel,
    PassageSpan,
    RatingOverride,
    StatementStatus,
)
from backend.assessment.verdict_engine import (
    derive_ratings,
    build_evidence_context,
    ordinal_cross_check,
    priority_rollup,
    normalize_key,
)

BP = "biological_plausibility"
EMP = "empirical_support"
QU = "quantitative_understanding"
AXES = (BP, EMP, QU)


# ── mock LLM client ───────────────────────────────────────────────────────────

class _FakeResp:
    def __init__(self, text: str):
        self.text = text


class _FakeModels:
    """Returns a per-topic payload keyed off the rating values requested.

    Because the engine calls once per topic, we map each topic prompt to its
    rating by inspecting the prompt text for the axis name.
    """
    def __init__(self, ratings: dict[str, str], recorder: list | None = None):
        self._ratings = ratings
        self._recorder = recorder if recorder is not None else []

    def generate_content(self, **kwargs):
        self._recorder.append(kwargs)
        prompt = kwargs.get("contents", "")
        # overall narrative call → no rating field needed
        if "overall Weight of Evidence narrative" in prompt:
            return _FakeResp(json.dumps({"narrative": "combined", "uncertainties": "resid"}))
        # Disambiguate on each prompt's UNIQUE system-line marker (the BP descriptor
        # text itself contains the words "empirical support", so match precisely).
        if "quantitative understanding of ONE KER" in prompt:
            rating = self._ratings.get(QU, "High")
        elif "Empirical support for ONE KER" in prompt or "CONCORDANCE between the two KEs" in prompt:
            rating = self._ratings.get(EMP, "High")
        else:
            rating = self._ratings.get(BP, "High")
        return _FakeResp(json.dumps({
            "rating": rating, "narrative": "n", "uncertainties": "u",
            "response_response": "linear", "time_scale": "hours",
            "feedback_loops": "none reported",
        }))


class _FakeClient:
    def __init__(self, ratings: dict[str, str] | None = None, recorder: list | None = None):
        self.models = _FakeModels(ratings or {}, recorder)


def _ratings(bp="High", emp="High", qu="High") -> dict[str, str]:
    return {BP: bp, EMP: emp, QU: qu}


# ── fixtures ──────────────────────────────────────────────────────────────────

def _span(pmcid: str) -> PassageSpan:
    return PassageSpan(pmcid=pmcid, section_xpath="body/sec[1]/p[1]", paragraph_index=0,
                       char_start=0, char_end=20, verbatim_quote="verbatim test quote here")


def _ke(i: str) -> KeyEventStructure:
    return KeyEventStructure(id=i, title=f"KE {i}", short_name=i, description="")


def _record(statements, overrides=None) -> EvaluationRecord:
    return EvaluationRecord(
        id=str(uuid.uuid4()),
        ker_id="123",
        version=1,
        aop_wiki_snapshot_version="test",
        ker_structure=KERStructure(id="ker1", upstream_ke_id="ke1", downstream_ke_id="ke2",
                                   detail_level=KERDetailLevel.HYPOTHETICAL),
        upstream_ke=_ke("ke1"),
        downstream_ke=_ke("ke2"),
        statements=statements,
        rating_overrides=overrides or [],
    )


def _stmt(key, supports, status=StatementStatus.ACCEPTED, pmcid="PMC1") -> GroundedStatement:
    return GroundedStatement(
        id=str(uuid.uuid4()), evaluation_id="e", consideration_key=key, claim="claim",
        span=_span(pmcid), study_design_tier=2, supports=supports, status=status,
    )


def _full_evidence(key, n_sources=3):
    out = [_stmt(key, True, pmcid=f"PMC_{key[:3]}_{i}") for i in range(n_sources)]
    out.append(_stmt(key, False, pmcid=f"PMC_{key[:3]}_ctr"))
    return out


def _all_axes_full(n=3):
    stmts = []
    for key in AXES:
        stmts += _full_evidence(key, n)
    return stmts


# ── introspection invariants ──────────────────────────────────────────────────

def test_no_score_field_exists():
    import backend.models.evaluation as m
    assert "score" not in m.ConsiderationResult.model_fields
    assert "overall_score" not in m.TailoredBHAssessment.model_fields
    assert "score" not in m.TopicResult.model_fields


def test_essentiality_removed_from_scope():
    assert normalize_key("tbh_essentiality") is None
    # the three rated axes are BP / empirical / quantitative understanding
    from backend.assessment.verdict_engine import RATED_AXES
    assert RATED_AXES == [BP, EMP, QU]


def test_legacy_keys_normalised():
    assert normalize_key("tbh_biological_plausibility") == BP
    assert normalize_key("tbh_empirical_support") == EMP
    assert normalize_key("biological_plausibility") == BP


def test_rating_is_categorical():
    rec = _record(_all_axes_full())
    tbh = derive_ratings(rec, api_key="x", client=_FakeClient(_ratings()))
    valid = {ConfidenceLevel.HIGH, ConfidenceLevel.MODERATE,
             ConfidenceLevel.LOW, ConfidenceLevel.NOT_SPECIFIED}
    for cr in (tbh.biological_plausibility, tbh.empirical_support, tbh.quantitative_understanding):
        assert cr.rating in valid
    assert tbh.overall_ker_woe in valid


def test_topic_results_populated():
    rec = _record(_all_axes_full())
    derive_ratings(rec, api_key="x", client=_FakeClient(_ratings()))
    for axis in AXES + ("overall_ker_woe",):
        assert axis in rec.topic_results
        assert rec.topic_results[axis].uncertainties  # mandatory


# ── admissibility ─────────────────────────────────────────────────────────────

def test_rejected_excluded_from_reasoning_input():
    stmts = _all_axes_full()
    stmts.append(_stmt(BP, True, status=StatementStatus.REJECTED, pmcid="PMC_REJECTED"))
    rec = _record(stmts)
    ctx = build_evidence_context(rec)
    all_pmcids = {x["pmcid"] for c in ctx["considerations"].values()
                  for x in c["supporting"] + c["counter"]}
    assert "PMC_REJECTED" not in all_pmcids


def test_pending_included():
    stmts = [_stmt(BP, True, status=StatementStatus.PENDING, pmcid="PMC_PEND"),
             _stmt(BP, False, pmcid="PMC_C")]
    rec = _record(stmts)
    ctx = build_evidence_context(rec)
    pmcids = {x["pmcid"] for x in ctx["considerations"][BP]["supporting"]}
    assert "PMC_PEND" in pmcids


def test_legacy_statements_still_read():
    # An old record whose statements use tbh_* keys must still feed the axes.
    stmts = [
        _stmt("tbh_biological_plausibility", True, pmcid="PMC_a"),
        _stmt("tbh_biological_plausibility", True, pmcid="PMC_b"),
        _stmt("tbh_empirical_support", True, pmcid="PMC_c"),
    ]
    rec = _record(stmts)
    ctx = build_evidence_context(rec)
    assert ctx["considerations"][BP]["n_sources"] == 2
    assert ctx["considerations"][EMP]["n_sources"] == 1


def test_no_accepted_statements_returns_not_specified():
    rec = _record([])
    tbh = derive_ratings(rec, api_key="x", client=_FakeClient(_ratings()))
    assert tbh.biological_plausibility.rating == ConfidenceLevel.NOT_SPECIFIED
    assert tbh.overall_ker_woe == ConfidenceLevel.NOT_SPECIFIED


def test_overall_not_specified_when_bp_missing():
    stmts = _full_evidence(EMP) + _full_evidence(QU)  # BP empty
    rec = _record(stmts)
    tbh = derive_ratings(rec, api_key="x", client=_FakeClient(_ratings()))
    assert tbh.biological_plausibility.rating == ConfidenceLevel.NOT_SPECIFIED
    assert tbh.overall_ker_woe == ConfidenceLevel.NOT_SPECIFIED


# ── counter-evidence gate ─────────────────────────────────────────────────────

def test_no_counter_still_rated():
    stmts = [_stmt(BP, True, pmcid=f"PMC_{i}") for i in range(3)]  # no counter
    stmts += _full_evidence(EMP) + _full_evidence(QU)
    rec = _record(stmts)
    tbh = derive_ratings(rec, api_key="x", client=_FakeClient(_ratings()))
    assert tbh.biological_plausibility.rating == ConfidenceLevel.HIGH


# ── priority roll-up ──────────────────────────────────────────────────────────

def test_priority_rollup_abstains_when_empirical_abstains():
    """An abstaining empirical axis makes the indicator abstain (D14).

    "No empirical data was found" is not "the empirical data is weak": reporting
    Moderate over an abstaining axis asserts a confidence the evidence never
    supported.
    """
    ratings = {BP: ConfidenceLevel.HIGH, EMP: ConfidenceLevel.NOT_SPECIFIED,
               QU: ConfidenceLevel.HIGH}
    assert priority_rollup(ratings) == ConfidenceLevel.NOT_SPECIFIED


def test_priority_rollup_low_bp_caps_the_indicator():
    """BP Low caps the indicator at Low whatever the empirical column says (D9).

    The indicator is anchored on biological plausibility; a value above its own
    anchor cannot be defended against the Low plausibility descriptor. The
    empirical rating itself is reported unmodified elsewhere.
    """
    ratings = {BP: ConfidenceLevel.LOW, EMP: ConfidenceLevel.HIGH, QU: ConfidenceLevel.HIGH}
    assert priority_rollup(ratings) == ConfidenceLevel.LOW


def test_priority_rollup_semantics():
    # Integrated matrix: strong plausibility + weak empirical → Moderate (Becker KER7),
    # not High (the old "overall = BP" rule) and not Low (min()).
    ratings = {BP: ConfidenceLevel.HIGH, EMP: ConfidenceLevel.LOW, QU: ConfidenceLevel.LOW}
    assert priority_rollup(ratings) == ConfidenceLevel.MODERATE


def test_priority_rollup_bp_not_specified_dominates():
    ratings = {BP: ConfidenceLevel.NOT_SPECIFIED, EMP: ConfidenceLevel.HIGH, QU: ConfidenceLevel.HIGH}
    assert priority_rollup(ratings) == ConfidenceLevel.NOT_SPECIFIED


def test_priority_rollup_accepts_legacy_keys():
    # Legacy key with no empirical axis at all → the empirical axis abstains, so
    # the indicator abstains with it (guardrail 1b, decision D14).
    ratings = {"tbh_biological_plausibility": ConfidenceLevel.MODERATE}
    assert priority_rollup(ratings) == ConfidenceLevel.NOT_SPECIFIED
    # legacy keys with both axes present
    ratings2 = {"tbh_biological_plausibility": ConfidenceLevel.HIGH,
                "tbh_empirical_support": ConfidenceLevel.HIGH}
    assert priority_rollup(ratings2) == ConfidenceLevel.HIGH


def test_overall_integrated_matrix_demotes_high_bp_low_emp():
    stmts = _all_axes_full()
    rec = _record(stmts)
    tbh = derive_ratings(rec, api_key="x", client=_FakeClient(_ratings(bp="High", emp="Low", qu="Low")))
    # High BP + Low empirical → Moderate (integrated matrix); old rule gave High, min() gives Low.
    assert tbh.overall_ker_woe == ConfidenceLevel.MODERATE


# ── sticky overrides ──────────────────────────────────────────────────────────

def _override(key, rating, released=False) -> RatingOverride:
    return RatingOverride(consideration_key=key, rating=rating, rationale="expert call",
                          overridden_by="user1", timestamp=datetime.now(timezone.utc),
                          released=released)


def test_human_override_survives_reassess():
    stmts = _all_axes_full()
    rec = _record(stmts, overrides=[_override(BP, ConfidenceLevel.LOW)])
    tbh = derive_ratings(rec, api_key="x", client=_FakeClient(_ratings(bp="High")))
    assert tbh.biological_plausibility.rating == ConfidenceLevel.LOW  # override wins


def test_legacy_override_key_still_applies():
    stmts = _all_axes_full()
    rec = _record(stmts, overrides=[_override("tbh_biological_plausibility", ConfidenceLevel.LOW)])
    tbh = derive_ratings(rec, api_key="x", client=_FakeClient(_ratings(bp="High")))
    assert tbh.biological_plausibility.rating == ConfidenceLevel.LOW


def test_override_recorded_in_rollup():
    stmts = _all_axes_full()
    rec = _record(stmts, overrides=[_override(BP, ConfidenceLevel.LOW)])
    tbh = derive_ratings(rec, api_key="x", client=_FakeClient(_ratings(bp="High")))
    assert "OVERRIDE" in tbh.rollup_rationale.upper()
    assert "by a reviewer" in tbh.rollup_rationale   # step 5: no person in narrative text


def test_released_override_does_not_apply():
    stmts = _all_axes_full()
    rec = _record(stmts, overrides=[_override(BP, ConfidenceLevel.LOW, released=True)])
    tbh = derive_ratings(rec, api_key="x", client=_FakeClient(_ratings(bp="High")))
    assert tbh.biological_plausibility.rating == ConfidenceLevel.HIGH  # released → LLM wins


# ── ordinal cross-check characterization ──────────────────────────────────────

def test_ordinal_cross_check_only_counts_for_empirical_support():
    """The count applies to empirical support alone (decision D10).

    Only the empirical-support descriptors contain a quantity. Counting for
    biological plausibility or quantitative understanding is a category error,
    so neither gets an entry at all.
    """
    stmts = (
        [_stmt(BP, True, pmcid=f"PMC_bp_{i}") for i in range(3)]
        + [_stmt(EMP, True, pmcid=f"PMC_es_{i}") for i in range(2)]
        + [_stmt(QU, True, pmcid="PMC_qu_1")]
    )
    rec = _record(stmts)
    cc = ordinal_cross_check(build_evidence_context(rec), rec)
    assert BP not in cc
    assert QU not in cc
    # A COUNT, never a grade. The thresholds that used to turn this into
    # High/Moderate/Low are not in the Handbook, and publishing a derived grade
    # beside the model's call presented an invented scale as a rival rating.
    assert cc == {"__n_stressors__": 0}
    assert not any(isinstance(v, ConfidenceLevel) for v in cc.values())


def test_ordinal_cross_check_counts_dependent_change_in_both():
    """The unit is studies with a dependent change in BOTH key events, in domain."""
    from backend.assessment.domain_scope import IN_DOMAIN
    from backend.models import StudyEvidenceRecord

    rec = _record([_stmt(EMP, True, pmcid="PMC_es_1")])
    rec.study_records = [
        StudyEvidenceRecord(
            id=f"sr{i}", evaluation_id=rec.id, species="rat", stressor=f"stressor {i}",
            up_effect=True, dn_effect=True, pmcid=f"PMC{i}", domain_scope=IN_DOMAIN,
            up_arm="high dose", dn_arm="high dose",
        )
        for i in range(2)
    ] + [
        # Measured only the downstream event: does not count.
        StudyEvidenceRecord(
            id="sr_partial", evaluation_id=rec.id, species="rat", stressor="stressor 9",
            up_effect=False, dn_effect=True, pmcid="PMC9", domain_scope=IN_DOMAIN,
            up_arm="high dose", dn_arm="high dose",
        ),
    ]
    cc = ordinal_cross_check(build_evidence_context(rec), rec)
    assert cc == {"__n_stressors__": 2}   # two distinct stressors, not three


def test_ordinal_cross_check_without_record_is_empty():
    """No record, no count — never a count-derived stand-in."""
    rec = _record([_stmt(EMP, True, pmcid="PMC_es_1")])
    assert ordinal_cross_check(build_evidence_context(rec)) == {}


# ── graceful degradation when the LLM fails ───────────────────────────────────

def test_llm_failure_abstains_rating_to_not_specified():
    """F8: on verdict-LLM failure the RATING abstains to Not Specified — never
    backfilled from the source count. The orthogonal, count-based evidence_confidence
    axis still reflects the source count (3 sources → High)."""
    class _BoomModels:
        def generate_content(self, **kwargs):
            raise RuntimeError("network down")

    class _BoomClient:
        models = _BoomModels()

    stmts = _all_axes_full()
    rec = _record(stmts)
    tbh = derive_ratings(rec, api_key="x", client=_BoomClient())
    assert tbh.biological_plausibility.rating == ConfidenceLevel.NOT_SPECIFIED
    assert tbh.biological_plausibility.evidence_confidence == EvidenceConfidence.HIGH


def test_no_client_abstains_rating_to_not_specified():
    """F8: with no LLM client the rating abstains to Not Specified (never counted);
    evidence_confidence still reflects the source count."""
    stmts = _all_axes_full()
    rec = _record(stmts)
    tbh = derive_ratings(rec, api_key="", client=None)
    assert tbh.biological_plausibility.rating == ConfidenceLevel.NOT_SPECIFIED
    assert tbh.biological_plausibility.evidence_confidence == EvidenceConfidence.HIGH


# ── verdict variance contract ─────────────────────────────────────────────────

def test_verdict_variance():
    stmts = _all_axes_full()
    ratings = []
    for _ in range(5):
        rec = _record(stmts)
        tbh = derive_ratings(rec, api_key="x", client=_FakeClient(_ratings(bp="High")))
        ratings.append(tbh.biological_plausibility.rating)
    agreement = ratings.count(ratings[0]) / len(ratings)
    assert 0.0 <= agreement <= 1.0
    assert agreement == 1.0  # mock is deterministic


# ── stale flag (store-level) ──────────────────────────────────────────────────

def test_stale_flag_set_after_validate(tmp_path):
    from backend.store import CausalityStore
    from backend.models import UserValidation
    store = CausalityStore(db_path=str(tmp_path / "t.duckdb"))
    rec = _record(_all_axes_full())
    rec.ratings_stale = False
    for s in rec.statements:
        s.evaluation_id = rec.id
    store.save_evaluation(rec)
    stmt = rec.statements[0]
    store.save_validation(UserValidation(
        id=str(uuid.uuid4()), evaluation_id=rec.id, user_session="u",
        statement_id=stmt.id, action=StatementStatus.REJECTED,
        rationale=None, timestamp=datetime.now(timezone.utc),
    ))
    store.mark_stale(rec.id)
    assert store.get_evaluation(rec.id).ratings_stale is True
    store.close()


def test_stale_flag_cleared_after_reassess(tmp_path):
    from backend.store import CausalityStore
    store = CausalityStore(db_path=str(tmp_path / "t2.duckdb"))
    rec = _record(_all_axes_full())
    rec.ratings_stale = True
    for s in rec.statements:
        s.evaluation_id = rec.id
    store.save_evaluation(rec)
    store.mark_stale(rec.id)
    fresh = store.get_evaluation(rec.id)
    fresh.statements = store.get_statements(rec.id)
    fresh.tailored_bh = derive_ratings(fresh, api_key="x", client=_FakeClient(_ratings()))
    fresh.ratings_stale = False
    store.update_evaluation(fresh)
    assert store.get_evaluation(rec.id).ratings_stale is False
    store.close()


# ── overall override + disagreement ───────────────────────────────────────────

def test_overall_recomputed_after_override():
    stmts = _all_axes_full()
    rec = _record(
        stmts,
        overrides=[_override(EMP, ConfidenceLevel.HIGH), _override(QU, ConfidenceLevel.HIGH)],
    )
    tbh = derive_ratings(rec, api_key="x", client=_FakeClient(_ratings(bp="High", emp="Low", qu="Moderate")))
    assert tbh.overall_ker_woe == ConfidenceLevel.HIGH  # BP-anchored High


def test_overall_demoted_when_empirical_weak():
    stmts = _all_axes_full()
    rec = _record(stmts)
    tbh = derive_ratings(rec, api_key="x", client=_FakeClient(_ratings(bp="High", emp="Low", qu="Low")))
    assert tbh.overall_ker_woe == ConfidenceLevel.MODERATE
    # High BP + High empirical → High
    tbh2 = derive_ratings(_record(_all_axes_full()), api_key="x",
                          client=_FakeClient(_ratings(bp="High", emp="High", qu="Low")))
    assert tbh2.overall_ker_woe == ConfidenceLevel.HIGH


# ── LLM free-text fields returned as arrays must be coerced (regression) ─────────

def test_as_text_coerces_list_and_dict():
    from backend.assessment.verdict_engine import _as_text
    assert _as_text(["a", "b"]) == "a; b"
    assert _as_text("plain") == "plain"
    assert _as_text(None) is None
    assert _as_text([]) is None
    assert _as_text({"x": "1", "y": "2"}) == "1; 2"


class _ListModels(_FakeModels):
    """Fake client that returns free-text fields as JSON arrays (as Gemini sometimes does)."""
    def generate_content(self, **kwargs):
        self._recorder.append(kwargs)
        prompt = kwargs.get("contents", "")
        if "overall Weight of Evidence narrative" in prompt:
            return _FakeResp(json.dumps({"narrative": "c", "uncertainties": ["ra", "rb"]}))
        return _FakeResp(json.dumps({
            "rating": "Low", "narrative": ["n1", "n2"], "uncertainties": ["u1", "u2"],
            "response_response": ["linear", "sigmoidal"], "time_scale": "hours",
            "feedback_loops": "none reported",
        }))


def test_list_valued_llm_fields_are_coerced_not_crash():
    rec = _record(_all_axes_full())
    client = _FakeClient(_ratings())
    client.models = _ListModels({})
    tbh = derive_ratings(rec, api_key="x", client=client)
    for cr in (tbh.biological_plausibility, tbh.empirical_support, tbh.quantitative_understanding):
        assert isinstance(cr.uncertainties, str) and cr.uncertainties
        assert isinstance(cr.narrative, str) and cr.narrative
    qu_extra = rec.topic_results["quantitative_understanding"].extra
    assert isinstance(qu_extra.get("response_response"), str)


# ── model routing (configured GEMINI_MODEL reaches the verdict LLM calls) ────────

def test_verdict_uses_configured_model_explicit():
    rec = _record(_full_evidence(BP) + _full_evidence(EMP) + _full_evidence(QU))
    recorder: list = []
    client = _FakeClient(_ratings(), recorder=recorder)
    derive_ratings(rec, api_key="x", client=client, model="sentinel-model-pro")
    models_used = {k.get("model") for k in recorder}
    assert models_used == {"sentinel-model-pro"}, models_used


def test_verdict_falls_back_to_env_model(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_MODEL", "claude-env-sentinel")
    rec = _record(_full_evidence(BP) + _full_evidence(EMP) + _full_evidence(QU))
    recorder: list = []
    client = _FakeClient(_ratings(), recorder=recorder)
    derive_ratings(rec, api_key="x", client=client)  # no explicit model → env
    models_used = {k.get("model") for k in recorder}
    assert models_used == {"claude-env-sentinel"}, models_used


# ── Phase-2: concurrent rated axes produce identical results to serial ─────────

def test_concurrent_rated_axes_match_serial(monkeypatch):
    """derive_ratings with ENABLE_CONCURRENT_AXES on/off yields identical ratings,
    calls each axis exactly once, and still computes overall after all three."""
    def _run(flag):
        monkeypatch.setenv("ENABLE_CONCURRENT_AXES", flag)
        rec = _record(_all_axes_full())
        rec_calls: list = []
        tbh = derive_ratings(
            rec, api_key="x",
            client=_FakeClient(_ratings(bp="High", emp="Moderate", qu="Low"), recorder=rec_calls),
        )
        return tbh, rec_calls

    tbh_par, calls_par = _run("1")
    tbh_ser, calls_ser = _run("0")

    # identical per-axis + overall ratings
    assert tbh_par.biological_plausibility.rating == tbh_ser.biological_plausibility.rating
    assert tbh_par.empirical_support.rating == tbh_ser.empirical_support.rating
    assert tbh_par.quantitative_understanding.rating == tbh_ser.quantitative_understanding.rating
    assert tbh_par.overall_ker_woe == tbh_ser.overall_ker_woe
    # same number of LLM calls regardless of scheduling (3 rated + 1 overall narrative)
    assert len(calls_par) == len(calls_ser)


# ── Workstream A: integrated BP×empirical confidence matrix ───────────────────

import pytest as _pytest
from backend.assessment.verdict_engine import priority_rollup as _rollup
from backend.models import ConfidenceLevel as _CL

_HI, _MO, _LO, _NS = _CL.HIGH, _CL.MODERATE, _CL.LOW, _CL.NOT_SPECIFIED


def _r(bp, emp):
    return {"biological_plausibility": bp, "empirical_support": emp}


# An empirical rating of Not Specified abstains the indicator (guardrail 1b) rather
# than sharing the Low column, and a Low plausibility call caps the indicator at Low
# however strong the empirical column — see _WOE_MATRIX for the Handbook descriptor
# that makes the second one a definition rather than a policy.
@_pytest.mark.parametrize("bp,emp,expected", [
    (_HI, _HI, _HI), (_HI, _MO, _MO), (_HI, _LO, _MO), (_HI, _NS, _NS),
    (_MO, _HI, _MO), (_MO, _MO, _MO), (_MO, _LO, _LO), (_MO, _NS, _NS),
    (_LO, _HI, _LO), (_LO, _MO, _LO), (_LO, _LO, _LO), (_LO, _NS, _NS),
    (_NS, _HI, _NS), (_NS, _NS, _NS),
])
def test_woe_matrix_cells(bp, emp, expected):
    assert _rollup(_r(bp, emp)) == expected


def test_becker_ker7_strong_plausibility_weak_empirical_is_moderate():
    """Becker et al. 2015 KER7: strong plausibility does not carry a High overall on
    its own. Weak empirical support caps it at Moderate — the case the former
    "overall = BP verbatim" rule got wrong.

    Where Ponder departs from Becker is the ABSENT case, not the weak one. Becker's
    experts knew the literature carried no empirical data for KER7 and published
    Moderate; a run that merely retrieved none cannot make that claim, so the
    indicator abstains and the axis records why.
    """
    assert _rollup(_r(_HI, _LO)) == _MO
    assert _rollup(_r(_HI, _NS)) == _NS


def test_a_low_plausibility_call_is_not_promoted_by_strong_empirical_support():
    """The Handbook defines Low biological plausibility as empirical support for a
    statistical association WITHOUT an understood structural or functional
    relationship (ENV/JM/MONO(2016)12 p.53). Strong empirical support is therefore
    part of that descriptor, and a rule promoting Low+High to Moderate could never
    report the descriptor's own archetype."""
    assert _rollup(_r(_LO, _HI)) == _LO
    assert _rollup(_r(_LO, _MO)) == _LO


def test_no_high_unless_bp_high_and_emp_at_least_moderate():
    for bp in (_HI, _MO, _LO, _NS):
        for emp in (_HI, _MO, _LO, _NS):
            if _rollup(_r(bp, emp)) == _HI:
                assert bp == _HI and emp in (_HI, _MO)


def test_genuine_inconsistency_downgrades_one_level():
    assert _rollup(_r(_HI, _HI), has_genuine_inconsistency=True) == _MO   # High→Moderate
    assert _rollup(_r(_MO, _MO), has_genuine_inconsistency=True) == _LO   # Moderate→Low
    assert _rollup(_r(_LO, _LO), has_genuine_inconsistency=True) == _LO   # Low unchanged
    assert _rollup(_r(_NS, _HI), has_genuine_inconsistency=True) == _NS   # NS unchanged


def test_bp_not_specified_dominates_regardless_of_emp():
    for emp in (_HI, _MO, _LO, _NS):
        assert _rollup(_r(_NS, emp)) == _NS


def test_legacy_tbh_keys_accepted_by_matrix():
    assert _rollup({"tbh_biological_plausibility": _HI, "tbh_empirical_support": _LO}) == _MO
    assert _rollup({"tbh_biological_plausibility": _NS, "tbh_empirical_support": _HI}) == _NS


def test_qu_not_specified_narrative_points_to_subsections():
    """QU with no grounded statements: the rated narrative must explain the Not-Specified
    rating and reference the descriptive subsections (not a bare 'No admissible evidence')."""
    stmts = _full_evidence(BP) + _full_evidence(EMP)   # BP + empirical only, no QU
    rec = _record(stmts)
    derive_ratings(rec, api_key="x", client=_FakeClient(_ratings()))
    qu_tr = rec.topic_results["quantitative_understanding"]
    assert qu_tr.rating == ConfidenceLevel.NOT_SPECIFIED
    assert "not graded evidence" in qu_tr.narrative
    assert "subsections below" in qu_tr.narrative
    # the other axes keep the plain wording
    assert rec.topic_results["biological_plausibility"].narrative != qu_tr.narrative


# ── §3G-iii downgrade narrative must match what actually happened ──────────────
# _downgrade_one floors at Low, so when the BP×empirical matrix already returns
# Low the guardrail is a no-op. The rollup rationale previously asserted a
# downgrade unconditionally whenever the flag was set, producing a false claim.

def test_genuine_inconsistency_noop_when_already_at_floor():
    """BP=Moderate × empirical=Low is already Low; the guardrail cannot lower it."""
    pre = _rollup(_r(_MO, _LO), has_genuine_inconsistency=False)
    post = _rollup(_r(_MO, _LO), has_genuine_inconsistency=True)
    assert pre == _LO and post == _LO
    assert pre == post, "guardrail 3 is a no-op here; the report must not claim a downgrade"


def test_genuine_inconsistency_actually_moves_value_above_the_floor():
    pre = _rollup(_r(_HI, _HI), has_genuine_inconsistency=False)
    post = _rollup(_r(_HI, _HI), has_genuine_inconsistency=True)
    assert pre == _HI and post == _MO
    assert pre != post, "a real downgrade; the report should name both levels"


def test_rollup_rationale_does_not_claim_an_unapplied_downgrade():
    """The KER 31 configuration: flag set, value already at the floor."""
    from backend.assessment.verdict_engine import _resolve_overall
    from backend.models.evaluation import ConsiderationResult, EvidenceConfidence

    def _cr(level):
        return ConsiderationResult(
            rating=level, evidence_confidence=EvidenceConfidence.HIGH,
            narrative="n", uncertainties="u",
        )

    rating, note = _resolve_overall(
        # client=None short-circuits _llm_overall_narrative before record is read.
        _cr(_MO), _cr(_LO), _cr(_LO), record=None, client=None,
        has_genuine_inconsistency=True,
    )
    assert rating == _LO
    assert "downgrading the indicator by one level" not in note
    assert "already at Low" in note or "no further downgrade" in note
