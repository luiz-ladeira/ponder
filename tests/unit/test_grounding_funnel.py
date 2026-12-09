"""The instrument's self-report must mean what it says (plan step 3.1).

The acceptance rate printed 100% while 42.7% of proposed statements had been
discarded; the PRISMA keys drifted; and nothing checked that a flow diagram's
stages decreased.
"""

from __future__ import annotations

import pytest

from backend.models.evaluation import GroundingFunnel
from backend.store.prisma_compat import (
    CANONICAL_FLOW, PRISMA_SCHEMA_VERSION, assert_flow_on_write, canonical_counts,
    check_flow, warn_flow_on_read,
)


# ── the funnel ───────────────────────────────────────────────────────────────

def test_every_exit_is_its_own_count():
    """Summing the exits into one 'rejected' number is how the instrument came to
    misreport itself: a failed span is a quality signal, a duplicate is a
    redundancy signal, and a cap overflow is a configuration signal."""
    f = GroundingFunnel(
        proposed=231, rejected_quote_not_found=9, rejected_paragraph_not_found=2,
        duplicate_skipped=27, admitted=193, reanchored=12,
        selected_for_rating=120, admitted_not_selected=73,
    )
    s = f.sentence()
    assert "231 proposed" in s
    assert "9 span not verbatim" in s
    assert "27 duplicate span(s)" in s
    assert "193 admitted" in s
    assert "120 read by a rating call" in s
    assert "73 admitted but over the per-axis prompt budget" in s


def test_the_rate_is_now_only_a_span_verification_rate():
    """It must NOT be readable as 'proposed became evidence'. With 231 proposed and
    193 admitted, the old reading would be 84%; the honest span figure is 94.6%,
    and the 27 duplicates and 73 unselected are reported separately rather than
    folded into either number."""
    f = GroundingFunnel(proposed=231, rejected_quote_not_found=9,
                        rejected_paragraph_not_found=2, duplicate_skipped=27,
                        admitted=193, selected_for_rating=120, admitted_not_selected=73)
    rate = f.span_verification_rate
    assert rate == pytest.approx(193 / 204)
    assert rate != pytest.approx(193 / 231)


def test_rate_is_none_when_no_span_was_checked():
    """None, not 0.0 and not 100%: 'nothing was checked' is a different statement
    from 'nothing verified'."""
    assert GroundingFunnel().span_verification_rate is None


def test_a_clean_run_says_so_without_listing_empty_exits():
    f = GroundingFunnel(proposed=10, admitted=10, selected_for_rating=10)
    s = f.sentence()
    assert "duplicate" not in s and "not verbatim" not in s
    assert "10 proposed" in s and "10 admitted" in s


# ── canonical keys ───────────────────────────────────────────────────────────

def test_historical_keys_map_onto_the_canonical_set():
    """The 20 archived study records and the production DuckDB must still render."""
    assert canonical_counts({"screened": 42}) == {"fulltext_attempted": 42}
    assert canonical_counts({"candidate_statements": 300}) == {"statements_proposed": 300}


def test_a_canonical_key_wins_over_its_alias():
    """A record written by the current pipeline is authoritative about itself."""
    out = canonical_counts({"screened": 42, "fulltext_attempted": 57})
    assert out == {"fulltext_attempted": 57}


def test_canonical_counts_tolerates_none_and_empty():
    assert canonical_counts(None) == {}
    assert canonical_counts({}) == {}


# ── flow assertions ──────────────────────────────────────────────────────────

def test_a_real_funnel_passes():
    assert check_flow({
        "identified": 788, "after_date_oa_filter": 150, "fulltext_queued": 150,
        "fulltext_attempted": 77, "fulltext_retrieved": 60, "with_statement": 57,
    }) == []


def test_a_stage_that_grows_is_reported():
    """A flow diagram whose stages can grow is not a flow diagram."""
    problems = check_flow({"identified": 10, "after_date_oa_filter": 50})
    assert len(problems) == 1
    assert "exceeds" in problems[0]


def test_absent_stages_are_not_reported_as_broken():
    """A record written before a stage existed is incomplete, not inconsistent."""
    assert check_flow({"identified": 100, "fulltext_retrieved": 60}) == []


def test_write_is_fatal_and_read_is_advisory():
    """An old record with a broken funnel must still DISPLAY — refusing to render it
    would hide the very problem a reader needs to see — but a new run must not
    persist one."""
    class _Rec:
        id = "e1"
        prisma_counts = {"identified": 5, "after_date_oa_filter": 50}

    with pytest.raises(ValueError, match="PRISMA flow is inconsistent"):
        assert_flow_on_write(_Rec())
    assert len(warn_flow_on_read(_Rec())) == 1      # logged, not raised


def test_the_store_only_enforces_on_current_vocabulary(tmp_path, monkeypatch):
    """Re-saving an older record (a re-assess, a human override) must not be blocked
    by counts from a vocabulary whose stages never lined up."""
    from backend.store.db import _assert_prisma_flow

    class _Old:
        id = "old"
        prisma_schema_version = None
        prisma_counts = {"identified": 5, "after_date_oa_filter": 50}

    class _New:
        id = "new"
        prisma_schema_version = PRISMA_SCHEMA_VERSION
        prisma_counts = {"identified": 5, "after_date_oa_filter": 50}

    _assert_prisma_flow(_Old())                      # tolerated
    with pytest.raises(ValueError):
        _assert_prisma_flow(_New())


def test_canonical_flow_is_ordered_widest_first():
    assert CANONICAL_FLOW[0] == "identified"
    assert CANONICAL_FLOW[-1] == "with_statement"
