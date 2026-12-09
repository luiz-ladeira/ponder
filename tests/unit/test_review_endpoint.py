"""The review is non-mutating, re-runnable, and stored as its own object
(plan step 6.3).

The design rests on one guarantee: a review changes no rating, no narrative and no
statement. That is asserted rather than trusted — the endpoint hashes the
assessment before and after and refuses to store a review that moved anything, so a
future edit breaking the rule fails loudly instead of silently acquiring a second
verdict with no provenance.
"""
from __future__ import annotations

import json

from backend.api.app import _assessment_signature
from backend.assessment.reviewers import run_review
from backend.models import (
    ConfidenceLevel, EvaluationRecord, GroundedStatement, KERDetailLevel,
    KERStructure, KeyEventStructure, PassageSpan, StatementStatus,
)
from backend.models.evaluation import TopicResult


class _Models:
    """A client that answers both reviewer contracts."""
    def __init__(self):
        self.prompts: list[str] = []

    def generate_content(self, **kwargs):
        prompt = kwargs.get("contents", "")
        self.prompts.append(prompt if isinstance(prompt, str) else "")
        if "one verdict per statement" in str(prompt):
            data = {"findings": [
                {"statement_id": "s1", "verdict": "opposite-perturbation",
                 "reason": "antagonist, not agonist"},
                {"statement_id": "s2", "verdict": "on-mechanism"},
            ]}
        else:
            data = {"findings": [
                {"question": "traceability", "finding": "a claim with no statement",
                 "quote": "the link is well established", "severity": "blocking"},
            ], "no_findings": False}

        class _R:
            text = json.dumps(data)
            candidates = []
        return _R()


class _Client:
    def __init__(self):
        self.models = _Models()


def _record():
    rec = EvaluationRecord(
        id="e1", ker_id="1", version=1, aop_wiki_snapshot_version="x",
        ker_structure=KERStructure(id="k", upstream_ke_id="u", downstream_ke_id="d",
                                   detail_level=KERDetailLevel.HYPOTHETICAL),
        upstream_ke=KeyEventStructure(id="u", title="KEup", short_name="u", description=""),
        downstream_ke=KeyEventStructure(id="d", title="KEdown", short_name="d", description=""),
    )
    rec.statements = [
        GroundedStatement(
            id=sid, evaluation_id="e1", consideration_key="biological_plausibility",
            claim="claim", supports=True, status=StatementStatus.ACCEPTED,
            span=PassageSpan(pmcid="PMC1", section_xpath="x", paragraph_index=0,
                             char_start=0, char_end=5, verbatim_quote="quote"),
        ) for sid in ("s1", "s2")
    ]
    rec.topic_results["biological_plausibility"] = TopicResult(
        topic_key="biological_plausibility", kind="rated",
        rating=ConfidenceLevel.HIGH, narrative="the link is well established",
        uncertainties="u", supporting_statement_ids=["s1", "s2"],
    )
    return rec


def test_a_review_changes_no_rating_narrative_or_statement():
    rec = _record()
    before = _assessment_signature(rec)
    result = run_review(rec, _Client(), scope="all")
    assert _assessment_signature(rec) == before
    assert result.mutated_assessment is False
    # the rating and the prose are untouched
    tr = rec.topic_results["biological_plausibility"]
    assert tr.rating == ConfidenceLevel.HIGH
    assert tr.narrative == "the link is well established"
    assert [s.status for s in rec.statements] == [StatementStatus.ACCEPTED] * 2


def test_the_signature_ignores_the_scope_marks_it_is_meant_to_allow():
    """The scope mark is what the scope reviewer is FOR. It is additive, and the
    rating does not read it while exclusion is off — so it must not trip the
    non-mutation check, while a rating change must."""
    rec = _record()
    before = _assessment_signature(rec)
    rec.statements[0].scope_verdict = "different-node"
    assert _assessment_signature(rec) == before

    rec.topic_results["biological_plausibility"].rating = ConfidenceLevel.LOW
    assert _assessment_signature(rec) != before


def test_the_review_runs_both_contracts():
    rec = _record()
    client = _Client()
    result = run_review(rec, client, scope="all")
    joined = " ".join(client.models.prompts)
    assert "one verdict per statement" in joined       # scope reviewer
    assert "RATING GIVEN" in joined                     # rubric reviewer
    questions = {f.question for f in result.findings}
    assert "scope" in questions and "traceability" in questions


def test_an_on_mechanism_verdict_produces_no_finding():
    """Finding something wrong is not the goal; a manufactured objection costs a
    grounded statement."""
    rec = _record()
    result = run_review(rec, _Client(), scope="topic")
    subjects = [f.subject for f in result.findings]
    assert "s1" in subjects            # flagged
    assert "s2" not in subjects        # on-mechanism, nothing to report


def test_two_reviews_are_two_stored_objects():
    """Re-runnable, and each run stored separately: "what did the reviewer say last
    time" stays answerable."""
    rec = _record()
    first = run_review(rec, _Client(), scope="axis")
    second = run_review(rec, _Client(), scope="axis")
    assert first.id != second.id
    rec.reviews = [first, second]
    assert len(rec.reviews) == 2
    assert all(r.evaluation_id == "e1" for r in rec.reviews)


def test_a_review_without_a_client_reports_nothing_rather_than_guessing():
    rec = _record()
    result = run_review(rec, None, scope="all")
    assert result.no_findings is True
    assert result.findings == []


def test_the_scope_review_is_reflected_in_the_funnel():
    from backend.models.evaluation import GroundingFunnel
    rec = _record()
    rec.grounding_funnel = GroundingFunnel()
    run_review(rec, _Client(), scope="topic")
    assert rec.grounding_funnel.scope_flagged == 1
    # flagged but not withheld: the exclusion is opt-in until precision is measured
    assert rec.grounding_funnel.scope_excluded == 0
