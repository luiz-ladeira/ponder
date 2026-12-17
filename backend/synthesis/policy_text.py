"""
The fixed statements Ponder renders about what it is (NH-22, TX-01).

One constant, rendered on every page, report and XML ``vendor-specific`` block,
and one scanner that holds the rule the constant exists to protect: the words
that carry authority in the AOP-KB — endorsed, reviewed, approved, validated —
appear in Ponder output only inside a value quoted from AOP-Wiki, or qualified
with "in Ponder". A Ponder sign-off is local quality control and says nothing
about the AOP-KB process (plan §3.4).

This module holds TEXT, not behaviour. It lives under ``synthesis`` because
every renderer imports it; TX-01 may move it beside the rest of the policy
copy, and nothing here depends on where it sits.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence

#: NH-22. Rendered verbatim, on every surface. Not reworded per renderer.
INDEPENDENCE_STATEMENT = (
    "Ponder is an independent third-party tool, not part of AOP-Wiki or the "
    "AOP-KB. AI-generated or AI-assisted content here has no authoritative "
    "status unless it goes through expert review in the AOP-KB process."
)

#: What an export is. Ponder never writes to AOP-Wiki (plan §3.5, NA-22).
EXPORT_IS_A_PROPOSAL = (
    "This export is a proposal for a human to submit through AOP-Wiki's own "
    "author interface. Ponder does not write to AOP-Wiki."
)

#: The words that must never stand unqualified over Ponder-produced content.
AUTHORITY_WORDS: tuple[str, ...] = ("endorsed", "reviewed", "approved", "validated")

#: What qualifies an occurrence: Ponder's own scope, stated right beside it.
QUALIFIER = "in ponder"

#: How far after the word the qualifier may sit ("checked in Ponder by X" has
#: the qualifier immediately after; "approved in Ponder on 2026-12-09" too).
_QUALIFIER_WINDOW = 24

#: A negated occurrence makes the opposite claim and is always admissible:
#: "AI-drafted, not expert reviewed" is the sentence NA-23 mandates.
_NEGATORS = ("not ", "never ", "no ", "without ", "cannot be ", "is not ")
_NEGATOR_WINDOW = 28

_WORD = re.compile("|".join(rf"\b{w}\b" for w in AUTHORITY_WORDS), re.IGNORECASE)


def _is_quoted_value(text: str, start: int, end: int,
                     quoted_values: Iterable[str]) -> bool:
    """True when the occurrence falls inside a value quoted from AOP-Wiki."""
    for value in quoted_values:
        v = (value or "").strip()
        if not v:
            continue
        idx = text.find(v)
        while idx != -1:
            if idx <= start and end <= idx + len(v):
                return True
            idx = text.find(v, idx + 1)
    return False


def unqualified_authority_words(
    text: str, *, quoted_values: Sequence[str] = (),
) -> list[tuple[str, str]]:
    """Every occurrence that claims authority Ponder does not have.

    Returns ``(word, context)`` pairs, empty when the text is compliant. An
    occurrence is admissible when it is negated, when "in Ponder" follows it
    closely, or when it sits inside one of ``quoted_values`` — the AOP-Wiki
    status strings the caller ingested and is quoting.
    """
    body = text or ""
    low = body.lower()
    findings: list[tuple[str, str]] = []
    for m in _WORD.finditer(body):
        start, end = m.start(), m.end()
        after = low[end:end + _QUALIFIER_WINDOW]
        if QUALIFIER in after:
            continue
        before = low[max(0, start - _NEGATOR_WINDOW):start]
        if any(n in before for n in _NEGATORS):
            continue
        if _is_quoted_value(body, start, end, quoted_values):
            continue
        findings.append((m.group(0), body[max(0, start - 60):end + 60].strip()))
    return findings


def assert_no_unqualified_authority_words(
    text: str, *, quoted_values: Sequence[str] = (), where: str = "output",
) -> None:
    """Raise when *text* claims AOP-KB authority for Ponder content."""
    bad = unqualified_authority_words(text, quoted_values=quoted_values)
    if bad:
        detail = "; ".join(f"{w!r} in …{ctx}…" for w, ctx in bad)
        raise AssertionError(
            f"{where} uses an authority word without 'in Ponder' and outside a "
            f"quoted AOP-Wiki value: {detail}")


#: OD-57 (NH-27, NH-28). Ponder adopted no study-quality appraisal instrument,
#: so it reports none. Named instruments were considered and each was set aside
#: for a reason stated here, because "no grade" and "a grade we did not show"
#: read the same to anybody downstream unless the difference is written down.
NO_APPRAISAL_PERFORMED = (
    "No study-quality appraisal was performed. Ponder records, for each "
    "grounded statement, the verbatim span, its paper and its section, and "
    "its stance (supports, contradicts or context) toward the consideration "
    "it is filed under. It does not grade the study the span came from. The instruments "
    "considered were OHAT risk of bias, SciRAP, ToxRTool and the Klimisch "
    "codes; none was adopted, because each scores a study against a question "
    "it was designed for, and the evidence here is read at the level of a "
    "sentence rather than of a study, so a study-level score would be "
    "attributed to a span that did not earn it. Any quality judgement in a "
    "report that cites this assessment is the reader's own."
)


def no_appraisal_statement() -> str:
    """The sentence every evidence-collection narrative carries (OD-57)."""
    return NO_APPRAISAL_PERFORMED


__all__ = [
    "NO_APPRAISAL_PERFORMED", "no_appraisal_statement",
    "AUTHORITY_WORDS", "EXPORT_IS_A_PROPOSAL", "INDEPENDENCE_STATEMENT",
    "QUALIFIER", "assert_no_unqualified_authority_words",
    "unqualified_authority_words",
]
