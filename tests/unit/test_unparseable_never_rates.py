"""NL-61 on the k=3 vote path, and the model's own rating under an override.

An unreadable verdict reply is an instrument failure. On the vote path, which is
the default, it used to be filed as a model abstention, could be overturned by a
fourth post-vote call, and left no ledger entry. These tests hold that it can
never become a level, however the replies are arranged.
"""
from __future__ import annotations

import itertools

import pytest

from backend.assessment import verdict_engine as VE
from backend.models import ConfidenceLevel
from tests.unit.test_rating_vote_axes import _Replies, record  # noqa: F401
from tests.unit.test_verdict_engine import (
    BP, _FakeClient, _all_axes_full, _override, _ratings, _record,
)

GOOD = {"rating": "High", "narrative": "n"}
GARBLED = {"rating": "fairly strong", "narrative": "n"}
MISSING = {"narrative": "it depends"}
ABSTAIN = {"rating": "Not Specified", "narrative": "n"}


def test_unparseable_is_in_the_documented_abstention_vocabulary():
    from backend.models.evaluation import ConsiderationResult
    import inspect
    import backend.models.evaluation as mod
    assert "unparseable" in inspect.getsource(mod.ConsiderationResult)
    assert ConsiderationResult.model_fields["abstention_kind"].default is None


@pytest.mark.parametrize("bad", [GARBLED, MISSING])
def test_two_unreadable_members_publish_no_level_and_are_recorded(bad, record, monkeypatch):
    # Each unreadable member is retried once, so every call keeps being unreadable.
    replies = _Replies([bad, bad, bad, bad, GOOD])
    monkeypatch.setattr(VE, "_llm_topic_verdict", replies)
    chosen, outcome = VE._vote_topic_verdict("empirical_support", {}, object(),
                                             None, None, record)
    assert outcome.rating is None
    assert outcome.abstention_kind == "unparseable"
    assert outcome.parse_failures >= 2
    assert "rating" not in chosen
    assert record.prisma_counts["rating_parse_failures"] >= 2
    assert record.prisma_counts["rating_parse_retries"] >= 2


def test_an_unreadable_member_is_retried_inside_the_vote(record, monkeypatch):
    replies = _Replies([GOOD, GARBLED, GOOD, GOOD])
    monkeypatch.setattr(VE, "_llm_topic_verdict", replies)
    _, outcome = VE._vote_topic_verdict("empirical_support", {}, object(), None,
                                        None, record)
    assert outcome.parse_failures == 0 and outcome.counted == 3
    assert record.prisma_counts["rating_vote_calls_empirical_support"] == 4
    assert record.prisma_counts["rating_parse_retries"] == 1
    assert "rating_parse_failures" not in record.prisma_counts


def test_a_model_abstention_stays_distinct_from_an_unreadable_reply(record, monkeypatch):
    monkeypatch.setattr(VE, "_llm_topic_verdict",
                        _Replies([ABSTAIN, ABSTAIN, GOOD]))
    chosen, outcome = VE._vote_topic_verdict("empirical_support", {}, object(),
                                             None, None, record)
    assert outcome.abstention_kind == "model_abstained"
    assert chosen["rating"] == "Not Specified"
    assert "rating_parse_failures" not in record.prisma_counts


@pytest.mark.parametrize("seq", list(itertools.product(
    [GOOD, GARBLED, MISSING, ABSTAIN], repeat=3)))
def test_an_unreadable_reply_never_becomes_a_level(seq, record, monkeypatch):
    """Whatever the arrangement, a published level is one some member actually said."""
    monkeypatch.setattr(VE, "_llm_topic_verdict", _Replies(list(seq)))
    chosen, outcome = VE._vote_topic_verdict("empirical_support", {}, object(),
                                             None, None, record)
    said = {s["rating"] for s in seq if s.get("rating") in {"High", "Moderate", "Low"}}
    if outcome.rating is not None:
        assert outcome.rating in said
        assert outcome.abstention_kind is None
    else:
        assert chosen.get("rating") in (None, "Not Specified")
        assert outcome.abstention_kind in {"unparseable", "model_abstained"}


def test_no_post_vote_call_can_overturn_the_vote(monkeypatch):
    """Three unreadable members, each retried once, is six calls and no seventh.

    The engine used to follow a vote with a further single call whenever the
    result did not parse, and a good reply to that call replaced the vote.
    """
    rec = _record(_all_axes_full())
    calls = {"n": 0}

    def fake(axis, ctx, client, progress_cb, model):
        if axis != BP:
            return dict(GOOD)
        calls["n"] += 1
        # Only a reply beyond the vote's own six would be readable.
        return dict(MISSING) if calls["n"] <= 6 else dict(GOOD)

    monkeypatch.setattr(VE, "_llm_topic_verdict", fake)
    tbh = VE.derive_ratings(rec, api_key="x", client=_FakeClient(_ratings()))
    assert calls["n"] == 6
    bp = tbh.biological_plausibility
    assert bp.rating == ConfidenceLevel.NOT_SPECIFIED
    assert bp.abstention_kind == "unparseable"
    assert rec.prisma_counts["rating_parse_failures"] >= 3


def test_an_override_keeps_the_models_own_rating():
    rec = _record(_all_axes_full(), overrides=[_override(BP, ConfidenceLevel.LOW)])
    tbh = VE.derive_ratings(rec, api_key="x", client=_FakeClient(_ratings(bp="High")))
    bp = tbh.biological_plausibility
    assert bp.rating == ConfidenceLevel.LOW
    assert bp.model_rating == ConfidenceLevel.HIGH


def test_without_an_override_model_rating_is_absent():
    rec = _record(_all_axes_full())
    tbh = VE.derive_ratings(rec, api_key="x", client=_FakeClient(_ratings(bp="High")))
    assert tbh.biological_plausibility.model_rating is None


# ── the verdict a reader is SHOWN, not only the one that is stored ───────────
#
# Rewriting `rating` is not enough. The payload the vote publishes also carries
# the prose, and the prose is a verdict too: an axis that stores
# abstention_kind='unparseable' while printing "Strong mechanistic support
# throughout; rated High." has told the reader the opposite of what it recorded.
# Found in review, after the first fix rewrote only the rating key.

_HIGH_PROSE = {"rating": "High",
               "narrative": "Strong mechanistic support throughout; rated High.",
               "narrative_claims": [{"text": "x"}]}
_ABSTAIN_PROSE = {"rating": "Not Specified",
                  "narrative": "The rubric's upper cells are unreachable here.",
                  "narrative_claims": [{"text": "y"}]}


@pytest.mark.parametrize("bad", [GARBLED, MISSING])
def test_an_unreadable_vote_publishes_no_prose_either(bad, record, monkeypatch):
    """Two unreadable members and one that argued High: the High prose must go.

    The first member's payload is what `next()` falls back to when no member
    matches a null rating, so this is the exact shape that leaked.
    """
    replies = _Replies([_HIGH_PROSE, bad, bad, bad, bad])
    monkeypatch.setattr(VE, "_llm_topic_verdict", replies)
    chosen, outcome = VE._vote_topic_verdict("empirical_support", {}, object(),
                                             None, None, record)
    assert outcome.rating is None
    assert outcome.abstention_kind == "unparseable"
    assert "rating" not in chosen
    assert "narrative" not in chosen, (
        "an instrument failure must not publish a member's narrative")
    assert "narrative_claims" not in chosen


def test_a_model_abstention_publishes_the_abstaining_members_prose(record, monkeypatch):
    """An explicit Not Specified IS a finding, so it keeps prose — but the right prose.

    The member that abstained wrote the sentence explaining why. Publishing the
    High member's narrative under a Not Specified rating would argue for a level
    the vote threw out.
    """
    replies = _Replies([_HIGH_PROSE, _ABSTAIN_PROSE, _ABSTAIN_PROSE])
    monkeypatch.setattr(VE, "_llm_topic_verdict", replies)
    chosen, outcome = VE._vote_topic_verdict("empirical_support", {}, object(),
                                             None, None, record)
    assert outcome.rating is None
    assert outcome.abstention_kind == "model_abstained"
    assert chosen["rating"] == ConfidenceLevel.NOT_SPECIFIED.value
    assert chosen["narrative"] == _ABSTAIN_PROSE["narrative"]
    assert "rated High" not in chosen["narrative"]
