"""Agent profiles, the two reviewers, and the anchoring-axis vote (Phase 6).

Three roles do genuinely different work and differed only by a model id read from
a setting; reasoning effort was one process-wide variable for all of them. The
reviewers exist to find things without changing anything, which is a property that
has to be enforced rather than intended. And the plausibility rating anchors the
integrated indicator, so publishing it as a point estimate hid whether the
instrument reproduced it.
"""
from __future__ import annotations

from backend import llm_profiles
from backend.assessment import reviewers
from backend.assessment.rating_vote import combine
from backend.models import (
    EvaluationRecord, GroundedStatement, KERDetailLevel, KERStructure,
    KeyEventStructure, PassageSpan, StatementStatus,
)


def _record(statements=()):
    rec = EvaluationRecord(
        id="e1", ker_id="1", version=1, aop_wiki_snapshot_version="x",
        ker_structure=KERStructure(id="k", upstream_ke_id="u", downstream_ke_id="d",
                                   detail_level=KERDetailLevel.HYPOTHETICAL),
        upstream_ke=KeyEventStructure(id="u", title="KEup", short_name="u", description=""),
        downstream_ke=KeyEventStructure(id="d", title="KEdown", short_name="d", description=""),
    )
    rec.statements = list(statements)
    return rec


def _stmt(sid, key="biological_plausibility", status=StatementStatus.ACCEPTED):
    return GroundedStatement(
        id=sid, evaluation_id="e1", consideration_key=key, claim="claim",
        supports=True, status=status,
        span=PassageSpan(pmcid="PMC1", section_xpath="x", paragraph_index=0,
                         char_start=0, char_end=5, verbatim_quote="quote"),
    )


# ── 6.1 profiles ─────────────────────────────────────────────────────────────

def test_each_stage_is_a_named_bundle_not_just_a_model_id():
    profiles = llm_profiles.resolve_all()
    assert set(profiles) == {"extractor", "appraiser", "reviewer"}
    for p in profiles.values():
        assert p.model and p.max_output_tokens > 0 and p.system_instruction
    # the extractor is the only stage that may call tools
    assert profiles["extractor"].allows_tools is True
    assert profiles["appraiser"].allows_tools is False
    assert profiles["reviewer"].allows_tools is False
    # and the only one that needs a whole paper's dossier in one reply
    assert profiles["extractor"].max_output_tokens == 32768


def test_the_extractor_is_told_it_is_not_an_assessor():
    """A judgement formed in extraction enters the record with no rubric behind it
    and no way to review it."""
    text = llm_profiles.EXTRACTOR_INSTRUCTION
    assert "NOT an assessor" in text
    assert "do not rate, weigh, conclude" in text
    assert "VERBATIM DISCIPLINE" in text


def test_the_reviewer_is_told_what_it_may_not_do():
    text = llm_profiles.REVIEWER_INSTRUCTION
    assert "may not add a claim" in text
    assert "second extractor with no grounding contract" in text
    assert "'No finding' is a" in text


def test_effort_is_per_profile_and_recorded(monkeypatch):
    """One process-wide variable cannot express "be careful quoting and quick
    summarising", which is the actual shape of this pipeline."""
    monkeypatch.setenv("EXTRACTOR_EFFORT", "low")
    monkeypatch.delenv("ANTHROPIC_EFFORT", raising=False)
    assert llm_profiles.extractor().effort == "low"
    assert llm_profiles.appraiser().effort is None       # model default

    from backend.llm_provider import _effort
    assert _effort("extractor") == "low"
    assert _effort("appraiser") is None

    from backend.assessment.run_provenance import capture_fingerprint
    recorded = capture_fingerprint("x").agent_profiles
    assert recorded["extractor"]["effort"] == "low"
    assert recorded["appraiser"]["effort"] == "model-default"


def test_an_invalid_effort_is_ignored_rather_than_passed_through(monkeypatch):
    monkeypatch.setenv("EXTRACTOR_EFFORT", "maximum")
    monkeypatch.delenv("ANTHROPIC_EFFORT", raising=False)
    assert llm_profiles.extractor().effort is None


# ── 6.2 reviewers mark, never delete ─────────────────────────────────────────

def test_a_scope_flag_marks_and_does_not_delete():
    rec = _record([_stmt("s1"), _stmt("s2")])
    tally = reviewers.apply_scope_findings(rec, [
        {"statement_id": "s1", "verdict": "opposite-perturbation",
         "reason": "antagonist, not agonist"},
        {"statement_id": "s2", "verdict": "on-mechanism"},
    ])
    assert len(rec.statements) == 2                      # nothing deleted
    assert rec.statements[0].scope_verdict == "opposite-perturbation"
    assert rec.statements[0].scope_excluded is False     # inert by default
    assert tally["off_scope_marked"] == 1
    assert tally["excluded_from_selection"] == 0


def test_exclusion_is_opt_in_until_precision_is_measured():
    """Excluding grounded evidence on an unmeasured classifier loses it invisibly,
    so the flag ships visible and inert."""
    rec = _record([_stmt("s1")])
    reviewers.apply_scope_findings(
        rec, [{"statement_id": "s1", "verdict": "different-node"}], exclude=True)
    assert rec.statements[0].scope_excluded is True
    assert rec.statements[0].status != StatementStatus.REJECTED   # still not deleted


def test_an_unknown_verdict_is_counted_as_unmatched_not_as_off_scope():
    """A new verdict has to be classified deliberately rather than defaulting to
    exclusion."""
    rec = _record([_stmt("s1")])
    tally = reviewers.apply_scope_findings(
        rec, [{"statement_id": "s1", "verdict": "looks-odd"}])
    assert tally["unmatched"] == 1
    assert rec.statements[0].scope_verdict is None


def test_rejected_statements_are_not_sent_for_scope_review():
    rec = _record([_stmt("s1"), _stmt("s2", status=StatementStatus.REJECTED)])
    batches = reviewers.scope_batches(rec)
    assert [s.id for b in batches for s in b] == ["s1"]


def test_batching_keeps_the_reviewer_within_what_it_can_attend_to():
    rec = _record([_stmt(f"s{i}") for i in range(60)])
    batches = reviewers.scope_batches(rec)
    assert [len(b) for b in batches] == [25, 25, 10]


# ── 6.4 the anchoring-axis vote ──────────────────────────────────────────────

def test_a_unanimous_vote_and_a_split_are_distinguishable():
    """The twenty-run study found KER302 split and KER972/KER3356 unanimous. A point
    estimate hides which one a reader is looking at."""
    unanimous = combine(["High", "High", "High"])
    split = combine(["High", "High", "Low"])
    assert unanimous.rating == "High" and unanimous.agreement == 1.0
    assert unanimous.spread == 0 and unanimous.low_agreement is False
    assert split.rating == "High" and round(split.agreement, 2) == 0.67
    assert split.spread == 2 and split.low_agreement is True


def test_an_adjacent_tie_resolves_downward():
    """Over-claiming confidence in a causal relationship is the more costly error,
    so the asymmetry is deliberate."""
    assert combine(["High", "Moderate"]).rating == "Moderate"
    assert combine(["Moderate", "Low"]).rating == "Low"


def test_two_model_abstentions_abstain_the_axis():
    """A majority that cannot rate is not a rating, and one surviving vote must not
    be published under a k=3 label."""
    out = combine(["High", None, None])
    assert out.rating is None
    assert out.model_abstentions == 2
    assert "majority that cannot rate" in out.summary()


def test_one_abstention_is_excluded_from_the_median_and_counted():
    out = combine(["High", "Moderate", None])
    assert out.rating == "Moderate"          # adjacent tie over the two that rated
    assert out.model_abstentions == 1
    assert out.counted == 2
    assert "1 abstention(s) excluded" in out.summary()


def test_a_deterministic_abstention_cannot_be_overridden_by_a_vote():
    """A vote over no admissible evidence is not a measurement."""
    out = combine(["High", "High", "High"], deterministic_abstention=True)
    assert out.rating is None
    assert out.abstained_deterministically is True
    assert "not a measurement" in out.summary()


def test_a_failed_call_is_not_a_vote_for_anything():
    """Counting failures would make the agreement fraction a function of the error
    rate."""
    out = combine(["High", "High"], failures=1, k=3)
    assert out.rating == "High"
    assert out.counted == 2 and out.failures == 1
    assert out.agreement == 1.0              # of the votes actually cast
