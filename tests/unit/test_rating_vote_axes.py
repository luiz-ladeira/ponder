"""NL-60 and NL-61. A vote on every rated axis, and a parse failure that is not a level.

NL-60: the k = 3 vote was specific to biological plausibility. Vote members read
an identical evidence set by construction, so the within-run spread is the only
estimate of rating-stage variance with the evidence held fixed — and the
2026-10-23 records cannot produce it for the other two axes, because no two of
their replicates share an evidence set.

NL-61: ``Not Specified`` arrived from two different events. The model answering
Not Specified is a judgement the Handbook allows. A reply that carried no
parseable rating is an instrument failure. Both published the same level, with
``empty_reason`` null, and both abstained the whole indicator through rollup
guardrails 1 and 1b.
"""
from __future__ import annotations

import uuid

import pytest

from backend.assessment import verdict_engine as VE
from backend.models import ConfidenceLevel


class _Replies:
    """A rating client that returns a scripted reply per call."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = 0

    def __call__(self, axis, ctx, client, progress_cb, model):
        self.calls += 1
        return dict(self.replies[min(self.calls - 1, len(self.replies) - 1)])


@pytest.fixture()
def record():
    from backend.models import (
        EvaluationRecord, KERDetailLevel, KERStructure, KeyEventStructure,
    )
    return EvaluationRecord(
        id=str(uuid.uuid4()), ker_id="302", version=1,
        aop_wiki_snapshot_version="68d69ec06e92",
        ker_structure=KERStructure(id="k", aop_wiki_id="302", upstream_ke_id="u",
                                   downstream_ke_id="d",
                                   detail_level=KERDetailLevel.HYPOTHETICAL),
        upstream_ke=KeyEventStructure(id="u", aop_wiki_id="1", title="Up",
                                      short_name="u", description=""),
        downstream_ke=KeyEventStructure(id="d", aop_wiki_id="2", title="Down",
                                        short_name="d", description=""))


# ── NL-60 ────────────────────────────────────────────────────────────────────

def test_the_vote_k_is_no_longer_specific_to_one_axis():
    assert VE._RATING_VOTE_K == 3
    assert VE._BP_VOTE_K == VE._RATING_VOTE_K


@pytest.mark.parametrize("axis", VE.RATED_AXES)
def test_every_rated_axis_is_voted_and_records_its_block(axis, record, monkeypatch):
    replies = _Replies([{"rating": "High", "narrative": "n"},
                        {"rating": "Moderate", "narrative": "n"},
                        {"rating": "High", "narrative": "n"}])
    monkeypatch.setattr(VE, "_llm_topic_verdict", replies)
    chosen, outcome = VE._vote_topic_verdict(axis, {}, object(), None, None, record)
    assert replies.calls == 3
    assert outcome.k == 3 and outcome.counted == 3
    assert outcome.rating == "High"
    assert outcome.agreement == pytest.approx(2 / 3)
    assert outcome.low_agreement is True
    assert chosen["rating"] == "High"


def test_the_vote_cost_and_latency_are_recorded_per_axis(record, monkeypatch):
    monkeypatch.setattr(VE, "_llm_topic_verdict",
                        _Replies([{"rating": "Low", "narrative": "n"}]))
    for axis in VE.RATED_AXES:
        VE._vote_topic_verdict(axis, {}, object(), None, None, record)
    for axis in VE.RATED_AXES:
        assert record.prisma_counts[f"rating_vote_calls_{axis}"] == 3
        assert f"rating_vote_ms_{axis}" in record.prisma_counts
    assert record.prisma_counts["rating_vote_calls_total"] == 9


def test_prisma_counts_stay_a_ledger_of_integers(record, monkeypatch):
    """``prisma_counts`` is typed ``dict[str, int]``; a nested block breaks the store."""
    monkeypatch.setattr(VE, "_llm_topic_verdict",
                        _Replies([{"rating": "Low", "narrative": "n"}]))
    VE._vote_topic_verdict("empirical_support", {}, object(), None, None, record)
    assert all(isinstance(v, int) for v in record.prisma_counts.values())


def test_a_failed_member_is_retried_and_never_counted(record, monkeypatch):
    replies = _Replies([{"__call_failed__": "timeout"},
                        {"rating": "Moderate", "narrative": "n"},
                        {"rating": "Moderate", "narrative": "n"},
                        {"rating": "Moderate", "narrative": "n"}])
    monkeypatch.setattr(VE, "_llm_topic_verdict", replies)
    _, outcome = VE._vote_topic_verdict("empirical_support", {}, object(), None,
                                        None, record)
    assert outcome.failures == 0
    assert outcome.counted == 3
    assert record.prisma_counts["rating_vote_calls_empirical_support"] == 4


def test_two_abstentions_of_three_abstain_the_axis(record, monkeypatch):
    replies = _Replies([{"rating": "Not Specified"}, {"rating": "Not Specified"},
                        {"rating": "High"}])
    monkeypatch.setattr(VE, "_llm_topic_verdict", replies)
    _, outcome = VE._vote_topic_verdict("quantitative_understanding", {}, object(),
                                        None, None, record)
    assert outcome.rating is None
    assert outcome.model_abstentions == 2


# ── NL-61 ────────────────────────────────────────────────────────────────────

def test_an_explicit_not_specified_is_an_abstention_not_a_parse_failure():
    from backend.eval.frozen import classify_reply
    assert classify_reply({"rating": "Not Specified"}) == ("Not Specified",
                                                           "model_abstained")


def test_a_reply_with_no_readable_rating_is_an_instrument_failure():
    from backend.eval.frozen import classify_reply
    assert classify_reply({"narrative": "it depends"}) == ("Not Specified",
                                                           "unparseable")
    assert classify_reply({"rating": "fairly strong"}) == ("Not Specified",
                                                           "unparseable")


def test_a_failed_call_is_neither_of_those():
    from backend.eval.frozen import classify_reply
    assert classify_reply({"__call_failed__": "timeout"})[1] == "call_failed"


def test_the_four_kinds_are_distinguishable_in_agreement_statistics():
    from backend.eval.metrics import AxisRun, stability_block

    runs = [AxisRun("302", "empirical_support", f"r{i}", level, kind)
            for i, (level, kind) in enumerate([
                ("Low", None), ("Low", None), ("Not Specified", "model_abstained"),
                ("Not Specified", "unparseable"), ("Not Specified", "call_failed")])]
    block = stability_block(runs, axis="empirical_support", b=200)
    assert block.call_failure_count == 1
    assert block.parse_failure_rate["count"] == 1
    assert block.not_specified_rate["count"] == 2
    assert block.n_runs == 4
    assert block.abstention_flips["total"] == 2


def test_the_rollup_still_abstains_on_either_kind_and_says_why():
    """The guardrail treats them alike; a reader must not."""
    for kind in ("model_abstained", "unparseable"):
        result = VE.priority_rollup({
            "biological_plausibility": ConfidenceLevel.NOT_SPECIFIED,
            "empirical_support": ConfidenceLevel.HIGH})
        assert result == ConfidenceLevel.NOT_SPECIFIED, kind
    import inspect

    source = inspect.getsource(VE.priority_rollup)
    assert "abstention_kind" in source
    assert "different claims about the same output" in source
