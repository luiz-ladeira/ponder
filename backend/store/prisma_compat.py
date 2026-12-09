"""PRISMA counts: one canonical key set, and assertions that the flow is a flow.

Three problems the 20-run study exposed, all of them in the accounting rather than
in the science:

1. The keys drifted. ``screened`` meant "full texts attempted" in one place and
   "abstracts reviewed" in another; ``abstract_screen_selected`` and
   ``abstract_screened`` both existed and meant different things depending on which
   version of the pipeline wrote the record.
2. ``identified`` mixed units — a Europe PMC hit count plus a count of merged
   articles — so the first box of the flow was not a number of anything.
3. Nothing checked that the boxes decreased. A flow diagram whose stages can grow
   is not a flow diagram, and no code noticed.

``canonical_counts`` maps any stored record's keys onto the canonical set, so the
20 archived study records and the production DuckDB still render. ``check_flow``
reports monotonicity violations; it is advisory on read (an old record must still
display) and fatal on write (a new record must not be saved with an impossible
funnel).
"""

from __future__ import annotations

import logging

log = logging.getLogger(__name__)

#: Bumped when the canonical key set changes. Stored on each record so a reader
#: knows which vocabulary its counts are in.
PRISMA_SCHEMA_VERSION = 2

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
    impossible funnel — that is how the accounting drifted in the first place."""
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
