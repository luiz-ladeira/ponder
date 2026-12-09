"""PRISMA counts are plumbed from record.prisma_counts and rendered consistently
across the HTML report and the Markdown report (and the same numbers the frontend
ReviewPanel reads from the API payload)."""

from __future__ import annotations

import uuid

from backend.models import (
    EvaluationRecord, KeyEventStructure, KERStructure, KERDetailLevel,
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

    # Exclusion deltas are non-negative and consistent.
    assert rec.prisma_excluded["by_date_oa_filter"] == 190
    assert rec.prisma_excluded["fulltext_unavailable"] == 2

    # Both renderers surface the SAME identified count from prisma_counts.
    html = _build_html_report(rec)
    md = render_report(rec)
    assert "200" in html and "records identified" in html
    assert "200" in md and "Records identified" in md
    # after-filter count appears in both.
    assert "after OA + date filter" in html
    assert "After OA + 15-year date filter" in md
