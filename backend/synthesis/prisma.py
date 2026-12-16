"""PRISMA-style review accounting — single source of truth for the flow counts.

All renderers (HTML report, Markdown report, frontend ReviewPanel) read from
EvaluationRecord.prisma_counts rather than re-deriving the numbers.
"""

from __future__ import annotations

from backend.store.prisma_compat import derive_arms


def populate_prisma_counts(
    record,
    *,
    identified: int,
    articles,
    screened: int,
    fulltext_retrieved: int,
) -> None:
    """Populate record.prisma_counts / prisma_excluded / prisma_exclusion_reasons.

    ``with_statement`` counts papers THIS RUN retrieved, which means statements
    reused from the statement bank are excluded from it.

    A bank statement is grounded in a paper some earlier run read; this run may
    never have fetched it, and ``fulltext_retrieved`` counts only what this run
    fetched. Counting bank papers here therefore let the last box of the flow
    exceed the box above it, and ``assert_flow_on_write`` refuses to save a
    funnel that grows — so a complete assessment was discarded at the final
    write, after the whole retrieval and rating cost had been paid, with
    ``with_statement=61 exceeds fulltext_retrieved=60``. The run was sound; the
    accounting was not.

    This is the rule the grounding funnel already follows one layer down (see
    ``_merge_bank_seeds`` in backend/assessment/assessor.py, where ``admitted``
    counts freshly grounded statements only, because "a bank statement was never
    proposed to this run"). PRISMA describes this run's search and screening, so
    evidence that arrived by another route does not belong in its boxes. It is
    not hidden either: it is reported beside the flow as
    ``papers_reused_from_bank``.

    ``sources_cited`` is the union over BOTH origins — the number of distinct
    papers the reference list actually has. It is neither ``with_statement`` nor
    ``with_statement + papers_reused_from_bank``, because the two sets overlap: a
    paper this run read can also be the source of a bank statement. Without it
    the report's "sources cited" figure would contradict the reference list
    printed beneath it on any run with bank reuse.
    """
    def _is_bank(s) -> bool:
        return getattr(s, "origin", "epmc") == "bank"

    after_filter = len(articles)
    with_statement = len({
        s.span.pmcid for s in record.statements if s.span and not _is_bank(s)
    })
    reused_from_bank = len({
        s.span.pmcid for s in record.statements if s.span and _is_bank(s)
    })
    sources_cited = len({s.span.pmcid for s in record.statements if s.span})
    total_statements = len(record.statements)

    record.prisma_counts.update({
        "identified": int(identified),
        "after_date_oa_filter": after_filter,
        "screened": int(screened),
        "fulltext_retrieved": int(fulltext_retrieved),
        "with_statement": with_statement,
        "total_statements": total_statements,
        # Reported beside the flow, deliberately NOT a stage of it: these papers
        # were never searched for, screened or fetched by this run, so they belong
        # to no box. Adding the key to CANONICAL_FLOW would make check_flow compare
        # it monotonically against fulltext_retrieved, which is exactly the false
        # comparison this fix removes.
        "papers_reused_from_bank": reused_from_bank,
        # Also beside the flow: the reference list's own length.
        "sources_cited": sources_cited,
    })

    # The exclusion arms, derived from adjacent PRESENT stages rather than from
    # hard-coded pairs. The hard-coded version computed
    # ``not_screened_for_fulltext = after_date_oa_filter - fulltext_attempted``,
    # which spans two transitions and so double-counted anything the
    # publication-type post-filter had already removed: on
    # ``test_runs/KER31_r1_record.json`` it stored 90 where the queue actually
    # lost 88, because ``review_excluded=2`` was counted on both arms and the
    # boxes did not add up. ``derive_arms`` guarantees that every arm plus the
    # downstream box equals the upstream box.
    for arm in derive_arms(record.prisma_counts, record.prisma_excluded):
        for item in arm["items"]:
            # setdefault would be wrong: a count the pipeline already wrote for a
            # NAMED arm (review_excluded, fulltext_404) is authoritative and
            # derive_arms returns it unchanged, while a residual must be written
            # even if a stale value from the previous key vocabulary is present.
            record.prisma_excluded[item["key"]] = item["n"]

    record.prisma_exclusion_reasons.setdefault(
        "not_retrieved_within_search_ceiling",
        # The sentence this replaces read: "Excluded by Europe PMC OA + 15-year
        # date filter (not OA full text, preprint, or out of window)." It was
        # false, and it was the single most misleading sentence on the PRISMA
        # surface, because this is the largest box in the funnel — 4278 of 4429
        # records (96.6%) on test_runs/KER302_r1_record.json. The open-access,
        # full-text, non-preprint and date clauses are built INTO the query
        # string (backend/retrieval/epmc.py:331-356) and ``identified`` is the
        # hitCount of that already-filtered query (:390-395), so every identified
        # record had already met those criteria and none of them could be
        # excluded by them afterwards.
        "Not examined. These records matched the search, including its "
        "open-access, full-text, publication-type and date criteria, but were "
        "never downloaded: the per-arm result ceiling (MAX_ARTICLES) stopped the "
        "walk through the Europe PMC relevance ranking. This is a resource "
        "limit, not an eligibility criterion, and the records behind it cannot "
        "be listed individually because they were never fetched.",
    )
    record.prisma_exclusion_reasons.setdefault(
        "duplicates_removed",
        "Returned by more than one search arm and merged into a single record.",
    )
    record.prisma_exclusion_reasons.setdefault(
        "not_queued_unexplained",
        "Dropped between de-duplication and the full-text queue without the "
        "pipeline recording why. A non-zero count here means the accounting is "
        "incomplete, not that the records were ineligible.",
    )
    record.prisma_exclusion_reasons.setdefault(
        "not_screened_for_fulltext",
        "Beyond the full-text retrieval cap (MAX_FULL_TEXT): queued, lower in "
        "the Europe PMC relevance ranking, and never requested. No relevance "
        "judgement was made about these reports.",
    )
    record.prisma_exclusion_reasons.setdefault(
        "fulltext_unavailable",
        "Full-text JATS XML could not be fetched (404 or parse failure).",
    )
    record.prisma_exclusion_reasons.setdefault(
        "no_grounded_statement",
        "Indexed but yielded no verifiable grounded statement.",
    )
