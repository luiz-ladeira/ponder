"""The k=3 ordinal-median combiner, in isolation from the engine.

NL-61 is covered end to end in ``test_unparseable_never_rates.py``; this file
holds the combiner's own arithmetic so a change to it fails here first.
"""
from __future__ import annotations

import pytest

from backend.assessment.rating_vote import UNPARSEABLE, combine


def test_odd_votes_take_the_median():
    out = combine(["High", "Low", "Moderate"])
    assert out.rating == "Moderate" and out.counted == 3


def test_adjacent_tie_resolves_downward():
    assert combine(["High", "Moderate"], failures=1, k=3).rating == "Moderate"


def test_two_model_abstentions_abstain_the_axis():
    out = combine([None, None, "High"])
    assert out.rating is None and out.abstention_kind == "model_abstained"


def test_deterministic_abstention_wins_outright():
    out = combine(["High"] * 3, deterministic_abstention=True)
    assert out.rating is None and out.abstention_kind == "no_evidence"


def test_one_unreadable_reply_is_excluded_not_counted_as_an_abstention():
    out = combine(["High", "High", UNPARSEABLE])
    assert out.rating == "High"
    assert out.parse_failures == 1 and out.model_abstentions == 0
    assert out.counted == 2
    assert "unreadable" in out.summary()


@pytest.mark.parametrize("levels", [
    [UNPARSEABLE, UNPARSEABLE, "High"],
    [UNPARSEABLE, None, "High"],
    [UNPARSEABLE, UNPARSEABLE, UNPARSEABLE],
])
def test_two_or_more_unreadable_or_abstained_publish_no_level(levels):
    out = combine(levels)
    assert out.rating is None
    assert out.abstention_kind == "unparseable"
    assert out.parse_failures == sum(1 for x in levels if x == UNPARSEABLE)


def test_the_sentinel_is_never_a_member_of_levels():
    out = combine(["Low", "Low", UNPARSEABLE])
    assert UNPARSEABLE not in out.levels
