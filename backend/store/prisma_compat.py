"""PRISMA counts: one canonical key set, and assertions that the flow is a flow.

Four problems the 20-run study exposed, all of them in the accounting rather than
in the science:

1. The keys drifted. ``screened`` meant "full texts attempted" in one place and
   "abstracts reviewed" in another; ``abstract_screen_selected`` and
   ``abstract_screened`` both existed and meant different things depending on which
   version of the pipeline wrote the record.
2. ``identified`` mixed units — a Europe PMC hit count plus a count of merged
   articles — so the first box of the flow was not a number of anything.
3. Nothing checked that the boxes decreased. A flow diagram whose stages can grow
   is not a flow diagram, and no code noticed.
4. The largest exclusion box was labelled with a criterion that had already been
   applied inside the query. On ``test_runs/KER302_r1_record.json`` the funnel
   reads ``identified=4429``, ``after_date_oa_filter=151`` and
   ``by_date_oa_filter=4278`` — 96.6% of every record identified — under the
   reason "Excluded by Europe PMC OA + 15-year date filter". The open-access,
   full-text, non-preprint and date clauses are inside the query string that
   produced that hit count (``backend/retrieval/epmc.py:331-356``, and
   ``:390-395`` reads ``hitCount`` for that same query), so all 4429 records met
   those criteria. The 4278 were never downloaded: the per-arm result ceiling
   stopped the cursor walk. That is a resource limit, not an eligibility
   criterion, and the key is renamed here to say so.

``canonical_counts`` maps any stored record's keys onto the canonical set, so the
20 archived study records and the production DuckDB still render.
``canonical_excluded`` does the same for the exclusion arms. ``check_flow``
reports monotonicity violations; it is advisory on read (an old record must still
display) and fatal on write (a new record must not be saved with an impossible
funnel).
"""

from __future__ import annotations

import logging

log = logging.getLogger(__name__)

#: Bumped when the canonical key set changes. Stored on each record so a reader
#: knows which vocabulary its counts are in.
#:
#: 2 -> 3 renames the first exclusion arm (``by_date_oa_filter`` ->
#: ``not_retrieved_within_search_ceiling``; see problem 4 above). Note the
#: interaction with ``backend/store/db.py:419``: the fatal write check fires only
#: when a record's stamped version EQUALS this constant, so bumping it makes
#: pre-bump records non-fatal when they are re-saved and keeps newly written ones
#: guarded. That is the intended behaviour — db.py's own docstring argues for it —
#: but it is written down here because a future reader could otherwise mistake a
#: version bump for a way of switching the guard off.
PRISMA_SCHEMA_VERSION = 3

#: The canonical flow, in order. Each stage must be <= the one before it.
CANONICAL_FLOW: tuple[str, ...] = (
    "identified",            # records returned by the searches, summed across passes
    "after_date_oa_filter",  # survived the open-access / date / type filters
    "fulltext_queued",       # put on the full-text fetch queue
    "fulltext_attempted",    # actually requested from Europe PMC
    "fulltext_retrieved",    # a body came back and was chunked
    "with_statement",        # yielded at least one admitted statement
)

#: Historical key -> canonical key. Every entry here is a name that appeared in a
#: stored record; none is speculative.
_ALIASES: dict[str, str] = {
    "screened": "fulltext_attempted",
    "abstract_screen_reviewed": "abstract_screen_reviewed",
    "abstract_screened": "abstract_screen_selected",
    "candidate_statements": "statements_proposed",
    "full_paper_statements": "statements_from_full_paper",
}

#: Historical exclusion key -> canonical exclusion key. One entry, and it is the
#: rename of problem 4: every record written before schema version 3 carries
#: ``by_date_oa_filter`` for records that the search matched and the run never
#: downloaded. The name is kept readable rather than corrected in place, because
#: the stored records are evidence and rewriting them would destroy it.
EXCLUSION_ALIASES: dict[str, str] = {
    "by_date_oa_filter": "not_retrieved_within_search_ceiling",
}

#: Reader-facing phrase for each flow stage. No renderer should ever print a raw
#: dict key at a human: the HTML report, the Markdown report and the screen all
#: used to, and ``by_date_oa_filter`` is not English.
FLOW_PHRASES: dict[str, str] = {
    "identified": "Records identified by the search (Europe PMC open-access subset)",
    "after_date_oa_filter": "Records downloaded and de-duplicated",
    "fulltext_queued": "Reports sought for retrieval",
    "fulltext_attempted": "Reports requested from the full-text source",
    "fulltext_retrieved": "Reports retrieved and indexed",
    "with_statement": "Reports contributing at least one grounded statement",
}

#: Reader-facing phrase for each exclusion arm.
EXCLUSION_PHRASES: dict[str, str] = {
    "duplicates_removed": "Duplicate records removed across search arms",
    "not_retrieved_within_search_ceiling":
        "Records matching the search that were never downloaded (per-arm result ceiling)",
    "review_excluded": "Reviews, guidelines and meta-analyses removed by the publication-type filter",
    "not_queued_unexplained": "Records dropped before the full-text queue for a reason the run did not record",
    "not_screened_for_fulltext": "Reports not requested (full-text retrieval cap reached)",
    "fulltext_404": "Full text not available (the full-text source returned 404)",
    "fulltext_unrenderable": "Full text not servable (the full-text source returned a server error)",
    "fulltext_unavailable": "Full text could not be retrieved or parsed",
    "no_grounded_statement": "Indexed, but yielded no verifiable grounded quotation",
}

#: Which exclusion arms hang off which transition of the flow, as
#: ``(upstream_stage, downstream_stage, named_arms, residual_arm)``.
#:
#: ``named_arms`` are counts the pipeline records explicitly; ``residual_arm`` is
#: whatever the transition loses that the named arms do not explain. Deriving the
#: residual rather than hard-coding ``upstream - downstream`` is what makes the
#: arms tile, and today they do not: on ``test_runs/KER31_r1_record.json``
#: ``after_date_oa_filter=150``, ``review_excluded=2``, ``fulltext_queued=148``,
#: ``fulltext_attempted=60`` and the stored ``not_screened_for_fulltext=90`` —
#: which is ``150 - 60``, so the two review exclusions are counted twice and the
#: boxes do not add up.
ARMS: tuple[tuple[str, str, tuple[str, ...], str], ...] = (
    # ``duplicates_removed`` is in the same unit as ``identified`` (both are
    # per-arm counts, summed before the arms are merged), so it does subtract
    # here; ``after_date_oa_filter`` is the merged, de-duplicated list.
    ("identified", "after_date_oa_filter",
     ("duplicates_removed",), "not_retrieved_within_search_ceiling"),
    ("after_date_oa_filter", "fulltext_queued",
     ("review_excluded",), "not_queued_unexplained"),
    ("fulltext_queued", "fulltext_attempted",
     (), "not_screened_for_fulltext"),
    ("fulltext_attempted", "fulltext_retrieved",
     ("fulltext_404", "fulltext_unrenderable"), "fulltext_unavailable"),
    # The last transition has no separately recorded arm: whatever was indexed
    # and did not contribute IS "no grounded statement", so that key is the
    # residual rather than a named arm. Naming it as well would leave the
    # pipeline deriving an "unexplained" arm for a loss that is fully explained.
    ("fulltext_retrieved", "with_statement", (), "no_grounded_statement"),
)


def canonical_counts(counts: dict[str, int] | None) -> dict[str, int]:
    """A record's PRISMA counts under the canonical key set.

    Aliases are mapped; a canonical key already present always wins over an alias,
    because a record written by the current pipeline is authoritative about itself.
    """
    raw = dict(counts or {})
    out: dict[str, int] = {}
    for key, value in raw.items():
        canon = _ALIASES.get(key, key)
        if canon in raw and canon != key:
            continue            # the canonical key is present; ignore the alias
        out[canon] = value
    return out


def canonical_excluded(excluded: dict[str, int] | None) -> dict[str, int]:
    """A record's exclusion arms under the canonical key set.

    Same precedence rule as :func:`canonical_counts`, for the same reason.
    """
    raw = dict(excluded or {})
    out: dict[str, int] = {}
    for key, value in raw.items():
        canon = EXCLUSION_ALIASES.get(key, key)
        if canon in raw and canon != key:
            continue
        out[canon] = value
    return out


def derive_arms(
    counts: dict[str, int] | None,
    excluded: dict[str, int] | None = None,
) -> list[dict]:
    """The exclusion arms of the flow, derived so that they tile.

    Returns one entry per transition between ADJACENT PRESENT stages::

        {"from": str, "to": str, "lost": int, "tiles": bool,
         "items": [{"key": str, "n": int}, ...]}

    ``sum(item n) == lost`` whenever ``tiles`` is True, which is every case the
    pipeline can produce today, so a renderer can draw the arms without
    producing boxes that do not add up. ``tiles`` is False in exactly one
    situation: a NAMED arm the pipeline recorded is larger than the whole
    transition. The recorded number is then reported unchanged rather than
    clamped — altering a count to make a picture add up is how accounting
    defects get hidden — and the caller is told the arms do not tile so the
    figure can say so out loud.

    Stages absent from the record (an old record, or the orchestrator path which
    never writes ``fulltext_queued``) are skipped and their transitions collapse
    into one. When a span collapses, the named arms of every transition it covers
    are kept and the residual takes the name of the LAST transition in the span —
    the one nearest the downstream box — because that is the constraint that
    actually bound the count that survived.

    Named arm counts are looked up in ``excluded`` first and then in ``counts``:
    the pipeline writes ``review_excluded`` to ``prisma_excluded`` but
    ``duplicates_removed``, ``fulltext_404`` and ``fulltext_unrenderable`` to
    ``prisma_counts``, and a reader of the flow should not have to know which.
    """
    c = canonical_counts(counts)
    e = canonical_excluded(excluded)

    def _named(key: str) -> int:
        for src in (e, c):
            v = src.get(key)
            if isinstance(v, int):
                return max(0, v)
        return 0

    present = [k for k in CANONICAL_FLOW if isinstance(c.get(k), int)]
    index = {k: i for i, k in enumerate(CANONICAL_FLOW)}
    out: list[dict] = []
    for upstream, downstream in zip(present, present[1:]):
        lo, hi = index[upstream], index[downstream]
        spanned = [a for a in ARMS if lo <= index[a[0]] and index[a[1]] <= hi]
        named_keys: list[str] = []
        for arm in spanned:
            for key in arm[2]:
                if key not in named_keys:
                    named_keys.append(key)
        residual_key = spanned[-1][3] if spanned else "unaccounted"
        lost = max(0, c[upstream] - c[downstream])
        items = [{"key": k, "n": _named(k)} for k in named_keys if _named(k) > 0]
        # Clamp the RESIDUAL at zero rather than reporting a negative one: a
        # named arm larger than the whole transition means the pipeline wrote a
        # count this module cannot reconcile. The named count itself is left
        # alone and ``tiles`` goes False, so the inconsistency is reported
        # instead of being absorbed into an impossible negative box.
        named_total = sum(i["n"] for i in items)
        residual = max(0, lost - named_total)
        if residual > 0 or not items:
            items.append({"key": residual_key, "n": residual})
        out.append({
            "from": upstream, "to": downstream, "lost": lost,
            "tiles": sum(i["n"] for i in items) == lost,
            "items": items,
        })
    return out


def check_flow(counts: dict[str, int] | None) -> list[str]:
    """Stages that grew. Empty list means the funnel is a funnel.

    Only stages actually present are compared, so a partially populated record (one
    written before a stage existed) is not reported as broken.
    """
    c = canonical_counts(counts)
    problems: list[str] = []
    present = [(k, c[k]) for k in CANONICAL_FLOW if isinstance(c.get(k), int)]
    for (prev_key, prev), (key, value) in zip(present, present[1:]):
        if value > prev:
            problems.append(
                f"{key}={value} exceeds {prev_key}={prev}: a later stage of the flow "
                f"cannot hold more records than the stage it came from."
            )
    return problems


def assert_flow_on_write(record) -> None:
    """Fatal check before a record is saved. A new run must not persist an
    impossible funnel — that is how the accounting drifted in the first place.

    It stays fatal. Making it record-and-save was proposed (a completed
    assessment was once discarded here over an accounting bug in a box that was
    not part of the science), but that reverses a decision this module's own
    docstring argues for, so it is the owner's to take and not a reviewer's.
    """
    problems = check_flow(getattr(record, "prisma_counts", None))
    if problems:
        raise ValueError(
            "PRISMA flow is inconsistent for evaluation "
            f"{getattr(record, 'id', '?')}: " + " ".join(problems)
        )


def warn_flow_on_read(record) -> list[str]:
    """Advisory check when a stored record is read. An old record with a broken
    funnel must still render — refusing to display it would hide the very problem
    a reader needs to see."""
    problems = check_flow(getattr(record, "prisma_counts", None))
    for p in problems:
        log.warning("stored PRISMA flow inconsistent for %s: %s",
                    getattr(record, "id", "?"), p)
    return problems
