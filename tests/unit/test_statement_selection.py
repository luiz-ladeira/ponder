"""Admission vs selection: a prompt budget is not a rule about what is evidence.

The 20-run study measured the cost of conflating them: 1,971 of 4,620 proposed
statements (42.7%) never reached any prompt, only 9 of those for a failed span
check, and 51 of 120 axis x polarity buckets sat at exactly the cap value.
"""

from __future__ import annotations

import pytest

from backend.assessment.statement_selection import select_for_rating, selection_sentence
from backend.models.evaluation import (
    GroundedStatement, PassageSpan, StatementStatus,
)


def _stmt(sid: str, pmcid: str, para: int, start: int = 0, *,
          key: str = "biological_plausibility", supports: bool = True,
          status: StatementStatus = StatementStatus.PENDING) -> GroundedStatement:
    return GroundedStatement(
        id=sid, evaluation_id="e1", consideration_key=key, claim=f"claim {sid}",
        span=PassageSpan(pmcid=pmcid, section_xpath="/body/sec[1]/p[1]",
                         paragraph_index=para, char_start=start, char_end=start + 10,
                         verbatim_quote="x" * 10),
        supports=supports, status=status,
    )


class _Rec:
    def __init__(self, statements, pmcids):
        self.statements = statements
        self.pmcids_retrieved = pmcids
        self.prisma_counts = {}


def test_everything_admitted_is_kept_even_when_the_budget_cuts_it():
    """The cut statements must still exist: they are evidence that did not fit a
    prompt, not claims that failed verification."""
    stmts = [_stmt(f"s{i}", "PMC1", i) for i in range(10)]
    rec = _Rec(stmts, ["PMC1"])
    report = select_for_rating(rec, cap=3)
    assert len(rec.statements) == 10                    # nothing discarded
    assert sum(s.selected_for_rating for s in stmts) == 3
    assert report["admitted"] == 10 and report["selected"] == 3 and report["cut"] == 7


def test_selection_order_is_paper_rank_then_reading_order():
    """Not arrival order. The old cap was filled by whichever HTTP call returned
    first, so on KER 302 the empirical call read a sample whose source papers
    agreed only 53% between replicates of an identical query."""
    stmts = [
        _stmt("c", "PMC3", 1),      # third-ranked paper
        _stmt("a", "PMC1", 5),      # first-ranked paper, later paragraph
        _stmt("b", "PMC1", 2),      # first-ranked paper, earlier paragraph
    ]
    rec = _Rec(stmts, ["PMC1", "PMC2", "PMC3"])
    select_for_rating(rec, cap=2)
    chosen = sorted((s.id for s in stmts if s.selected_for_rating))
    assert chosen == ["a", "b"]                         # both from the top-ranked paper
    assert {s.id: s.selection_rank for s in stmts} == {"b": 0, "a": 1, "c": 2}


def test_selection_is_independent_of_insertion_order():
    """The property the thread pool destroyed: the same evidence set must select
    the same statements however the calls happened to return."""
    base = [_stmt("a", "PMC1", 1), _stmt("b", "PMC1", 2), _stmt("c", "PMC2", 1)]
    first = _Rec(list(base), ["PMC1", "PMC2"])
    select_for_rating(first, cap=2)
    picked_1 = {s.id for s in first.statements if s.selected_for_rating}

    shuffled = _Rec(list(reversed(base)), ["PMC1", "PMC2"])
    select_for_rating(shuffled, cap=2)
    picked_2 = {s.id for s in shuffled.statements if s.selected_for_rating}
    assert picked_1 == picked_2 == {"a", "b"}


def test_buckets_are_per_axis_and_per_polarity():
    stmts = (
        [_stmt(f"sup{i}", "PMC1", i) for i in range(4)]
        + [_stmt(f"cnt{i}", "PMC1", 10 + i, supports=False) for i in range(4)]
        + [_stmt(f"emp{i}", "PMC1", 20 + i, key="empirical_support") for i in range(4)]
    )
    rec = _Rec(stmts, ["PMC1"])
    report = select_for_rating(rec, cap=2)
    assert report["selected"] == 6          # 2 per bucket x 3 buckets
    assert set(report["buckets"]) == {
        "biological_plausibility+", "biological_plausibility-", "empirical_support+",
    }


def test_rejected_statements_are_in_neither_population():
    """A failed span check is not an unselected statement."""
    stmts = [
        _stmt("ok", "PMC1", 1),
        _stmt("bad", "PMC1", 2, status=StatementStatus.REJECTED),
    ]
    rec = _Rec(stmts, ["PMC1"])
    report = select_for_rating(rec, cap=10)
    assert report["admitted"] == 1
    bad = next(s for s in stmts if s.id == "bad")
    assert bad.selected_for_rating is False and bad.selection_rank is None


def test_cap_of_zero_selects_everything():
    """How a run is configured to put the whole admitted set in front of the ratings."""
    stmts = [_stmt(f"s{i}", "PMC1", i) for i in range(50)]
    rec = _Rec(stmts, ["PMC1"])
    report = select_for_rating(rec, cap=0)
    assert report["selected"] == 50 and report["cut"] == 0


def test_unranked_paper_sorts_after_ranked_ones():
    """A bank-reused statement was not retrieved for this question, so it must not
    displace evidence that was."""
    stmts = [_stmt("bank", "PMC999", 1), _stmt("fresh", "PMC1", 9)]
    rec = _Rec(stmts, ["PMC1"])
    select_for_rating(rec, cap=1)
    assert [s.id for s in stmts if s.selected_for_rating] == ["fresh"]


def test_saturated_buckets_are_named_not_hidden():
    stmts = [_stmt(f"s{i}", "PMC1", i) for i in range(30)]
    rec = _Rec(stmts, ["PMC1"])
    report = select_for_rating(rec, cap=30)
    assert report["buckets"]["biological_plausibility+"]["saturated"] is True
    s = selection_sentence(report)
    assert "No bucket was cut" in s        # exactly at the cap, nothing lost


def test_sentence_reports_the_cut_and_what_to_do_about_it():
    stmts = [_stmt(f"s{i}", "PMC1", i) for i in range(40)]
    rec = _Rec(stmts, ["PMC1"])
    report = select_for_rating(rec, cap=30)
    s = selection_sentence(report)
    assert "40 statement(s) admitted" in s and "30 selected" in s
    assert "10 admitted statement(s) did not fit" in s
    assert "MAX_STMTS_PER_KEY" in s
    assert "some" not in s.lower()


def test_admission_ceiling_is_far_above_the_prompt_budget():
    """The runaway guard must not double as the evidence cap."""
    from backend.assessment.assessor import _ADMISSION_CEILING
    from backend.api.settings_mgr import RECOMMENDED_CAPS
    assert _ADMISSION_CEILING >= 10 * RECOMMENDED_CAPS["MAX_STMTS_PER_KEY"]


def test_legacy_records_read_as_fully_selected():
    """Records written before the split carry no flag; they must render exactly as
    they did, since for them admitted and selected were the same set."""
    s = _stmt("legacy", "PMC1", 1)
    assert s.selected_for_rating is True
