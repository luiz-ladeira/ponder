"""PRISMA counts are plumbed from record.prisma_counts and rendered consistently
across the HTML report and the Markdown report (and the same numbers the frontend
ReviewPanel reads from the API payload)."""

from __future__ import annotations

import uuid

from backend.models import (
    EvaluationRecord, KeyEventStructure, KERStructure, KERDetailLevel,
    GroundedStatement, PassageSpan,
)
from backend.synthesis.prisma import populate_prisma_counts
from backend.synthesis.report import render_report
from backend.api.app import _build_html_report


class _Art:
    def __init__(self, pmcid):
        self.pmcid = pmcid


def _ke(i):
    return KeyEventStructure(id=i, title=f"KE {i}", short_name=i, description="")


def _record():
    return EvaluationRecord(
        id=str(uuid.uuid4()), ker_id="123", version=1,
        aop_wiki_snapshot_version="test",
        ker_structure=KERStructure(id="ker1", upstream_ke_id="ke1",
                                   downstream_ke_id="ke2",
                                   detail_level=KERDetailLevel.HYPOTHETICAL),
        upstream_ke=_ke("ke1"), downstream_ke=_ke("ke2"),
    )


def test_prisma_counts_populated_and_consistent():
    rec = _record()
    articles = [_Art(f"PMC{i}") for i in range(10)]
    populate_prisma_counts(rec, identified=200, articles=articles,
                           screened=8, fulltext_retrieved=6)

    pc = rec.prisma_counts
    assert pc["identified"] == 200
    assert pc["after_date_oa_filter"] == 10
    assert pc["screened"] == 8
    assert pc["fulltext_retrieved"] == 6
    # No statements → with_statement / total_statements are 0.
    assert pc["with_statement"] == 0
    assert pc["total_statements"] == 0

    # Exclusion deltas are non-negative and consistent. The first arm was called
    # ``by_date_oa_filter`` and carried a reason saying these records had been
    # excluded by the open-access and date criteria. That was false — those
    # clauses are inside the query that produced ``identified`` — so the key is
    # renamed and the reason rewritten; see backend/synthesis/prisma.py.
    assert rec.prisma_excluded["not_retrieved_within_search_ceiling"] == 190
    assert rec.prisma_excluded["fulltext_unavailable"] == 2
    _reason = rec.prisma_exclusion_reasons["not_retrieved_within_search_ceiling"]
    assert "result ceiling" in _reason
    assert "date filter" not in _reason
    assert "Excluded by Europe PMC OA" not in _reason

    # Both renderers surface the SAME identified count from prisma_counts.
    html = _build_html_report(rec)
    md = render_report(rec)
    assert "200" in html and "records identified" in html.lower()
    assert "200" in md and "Records identified" in md
    # The after-filter box says what it is. It used to say "After OA + 15-year
    # date filter", which named a criterion every record in the box above had
    # already met.
    assert "Records downloaded and de-duplicated" in md
    assert "date filter" not in md
    # The HTML report still carries the old card label at backend/api/app.py:2800
    # ("after OA + date filter"). That file is not this cluster's to edit; the
    # replacement string is in docs/PRISMA.md's wording register, so this test
    # deliberately asserts nothing about it rather than pinning the wrong words.


def _stmt(rec, pmcid: str, origin: str, n: int):
    """A minimal admitted statement grounded in ``pmcid``."""
    return GroundedStatement(
        id=f"s{n}", evaluation_id=rec.id,
        consideration_key="tbh_biological_plausibility",
        claim=f"claim {n}", supports=True, origin=origin,
        span=PassageSpan(
            pmcid=pmcid, section_xpath="body/sec[1]/p[1]", paragraph_index=0,
            char_start=0, char_end=10, verbatim_quote="some quote",
        ),
    )


def test_bank_statements_do_not_inflate_with_statement():
    """A statement reused from the bank is grounded in a paper THIS RUN never
    fetched, so it cannot count towards ``with_statement``.

    This is the regression for the KER 1164 loss: counting bank papers in the
    last box let it exceed ``fulltext_retrieved`` (61 > 60), and
    ``assert_flow_on_write`` is fatal — a 32-minute assessment was discarded at
    the final write with the retrieval and rating cost already paid.
    """
    from backend.store.prisma_compat import check_flow, assert_flow_on_write

    rec = _record()
    articles = [_Art(f"PMC{i}") for i in range(10)]
    # Two papers this run read, plus three reused from the bank — one of which is
    # a paper this run also read, so the two sets are not disjoint.
    rec.statements = [
        _stmt(rec, "PMC1", "epmc", 1),
        _stmt(rec, "PMC2", "epmc", 2),
        _stmt(rec, "PMC50", "bank", 3),
        _stmt(rec, "PMC51", "bank", 4),
        _stmt(rec, "PMC1", "bank", 5),
    ]
    populate_prisma_counts(rec, identified=200, articles=articles,
                           screened=4, fulltext_retrieved=2)

    pc = rec.prisma_counts
    assert pc["with_statement"] == 2            # PMC1, PMC2 — this run's papers
    assert pc["papers_reused_from_bank"] == 3   # PMC50, PMC51, PMC1
    assert pc["total_statements"] == 5          # nothing is hidden

    # The funnel is a funnel, and the record is saveable.
    assert check_flow(pc) == []
    assert_flow_on_write(rec)

    # The bank count is reported BESIDE the flow, never as a stage of it:
    # comparing it monotonically is the false comparison this fix removed.
    from backend.store.prisma_compat import CANONICAL_FLOW
    assert "papers_reused_from_bank" not in CANONICAL_FLOW

    # No paper this run read failed to produce evidence.
    assert rec.prisma_excluded["no_grounded_statement"] == 0


def test_bank_only_run_keeps_the_flow_consistent():
    """Every statement from the bank: the last box is 0, not the bank count."""
    from backend.store.prisma_compat import check_flow

    rec = _record()
    rec.statements = [_stmt(rec, f"PMC{i}", "bank", i) for i in range(5)]
    populate_prisma_counts(rec, identified=50, articles=[_Art("PMC1")],
                           screened=1, fulltext_retrieved=0)

    assert rec.prisma_counts["with_statement"] == 0
    assert rec.prisma_counts["papers_reused_from_bank"] == 5
    assert check_flow(rec.prisma_counts) == []
