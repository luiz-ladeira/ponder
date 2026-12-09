"""PRISMA-style review accounting — single source of truth for the flow counts.

All renderers (HTML report, Markdown report, frontend ReviewPanel) read from
EvaluationRecord.prisma_counts rather than re-deriving the numbers.
"""

from __future__ import annotations


def populate_prisma_counts(
    record,
    *,
    identified: int,
    articles,
    screened: int,
    fulltext_retrieved: int,
) -> None:
    """Populate record.prisma_counts / prisma_excluded / prisma_exclusion_reasons."""
    after_filter = len(articles)
    with_statement = len({s.span.pmcid for s in record.statements if s.span})
    total_statements = len(record.statements)

    record.prisma_counts.update({
        "identified": int(identified),
        "after_date_oa_filter": after_filter,
        "screened": int(screened),
        "fulltext_retrieved": int(fulltext_retrieved),
        "with_statement": with_statement,
        "total_statements": total_statements,
    })

    def _d(a: int, b: int) -> int:
        return max(0, a - b)

    record.prisma_excluded.update({
        "by_date_oa_filter": _d(int(identified), after_filter),
        "not_screened_for_fulltext": _d(after_filter, int(screened)),
        "fulltext_unavailable": _d(int(screened), int(fulltext_retrieved)),
        "no_grounded_statement": _d(int(fulltext_retrieved), with_statement),
    })

    record.prisma_exclusion_reasons.setdefault(
        "by_date_oa_filter",
        "Excluded by Europe PMC OA + 15-year date filter (not OA full text, preprint, or out of window).",
    )
    record.prisma_exclusion_reasons.setdefault(
        "not_screened_for_fulltext",
        "Beyond the full-text retrieval cap (lower search rank).",
    )
    record.prisma_exclusion_reasons.setdefault(
        "fulltext_unavailable",
        "Full-text JATS XML could not be fetched (404 or parse failure).",
    )
    record.prisma_exclusion_reasons.setdefault(
        "no_grounded_statement",
        "Indexed but yielded no verifiable grounded statement.",
    )
