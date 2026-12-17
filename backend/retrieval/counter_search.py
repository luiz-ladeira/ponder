"""
The counter-intent Europe PMC pass.

The gather's disconfirming queries only search papers already in the corpus, so a
paper that reports the KER's link failing, and that the mechanism queries never
returned, is never read. This pass searches for such papers: the two event names
ANDed with negation wording. What it retrieves enters the corpus through the
ordinary full-text path, tagged ``epmc-counter``; the usual extraction, quote
verification, stance rules and stance recheck then decide whether any of it
contradicts. Nothing here judges the evidence.
"""

from __future__ import annotations

import re

#: Negation wording as Europe PMC query clauses. Phrases are quoted; the
#: knockout clause is a pair, because "knockout ... normal" is not a phrase.
NEGATION_CLAUSES = (
    '"no effect"',
    '"failed to"',
    "unchanged",
    '"not altered"',
    '"did not"',
    "(knockout AND normal)",
    '"no significant"',
)

_NON_WORD = re.compile(r"[^\w\s]+")


def _words(title: str) -> str:
    """An event title as plain words: punctuation would otherwise be read as
    query syntax."""
    return _NON_WORD.sub(" ", title or "").strip()


def build_counter_query(upstream_title: str, downstream_title: str) -> str | None:
    """The counter-pass query, or ``None`` when an event has no usable name."""
    up, dn = _words(upstream_title), _words(downstream_title)
    if not up or not dn:
        return None
    return f"(({up}) AND ({dn})) AND ({' OR '.join(NEGATION_CLAUSES)})"


def count_counter_findings(statements, counter_pmcids: set[str]) -> int:
    """Contradicting statements whose span sits in a paper the counter pass found."""
    return sum(
        1 for s in statements
        if getattr(s, "counter", False)
        and getattr(getattr(s, "span", None), "pmcid", None) in counter_pmcids
    )


def counter_pass_finding(sources: int, contradictions: int) -> str:
    """The record's sentence for the pass, so 'none' reads as 'searched, found none'."""
    if not sources:
        return ("A counter-intent Europe PMC search (negation wording on the two "
                "event names) returned no further open-access papers.")
    if not contradictions:
        return (f"A counter-intent Europe PMC search added {sources} paper(s); "
                "none yielded a verified contradiction.")
    return (f"A counter-intent Europe PMC search added {sources} paper(s); "
            f"{contradictions} verified contradiction(s) came from them.")
