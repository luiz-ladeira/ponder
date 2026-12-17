"""The blind second pass on stance.

LLM stance judgements are least reliable on contradictions and null results, so
only those are rechecked: one batched call per paper, on the quotes alone. The
second reader sees the quote and the hypothesis, never the first stance, claim or
reason. A disagreement does not overwrite anything; it sets
``stance_status = "check"`` and a person decides.

Pure functions here; the model call is made by the assessor.
"""

from __future__ import annotations

import re
from typing import Any

from backend.models.evaluation import Stance

#: Phrases that mark a null result in a quote. Narrow on purpose: a bare "not"
#: appears in most sentences and would recheck everything.
NULL_RESULT = re.compile(
    r"\b(no (significant|detectable|observable|measurable|apparent)\b"
    r"|no (change|effect|difference|association|increase|decrease|evidence)\b"
    r"|not significant(ly)?\b"
    r"|did not (change|alter|affect|increase|decrease|differ|induce|cause|show|result|lead)\b"
    r"|failed to\b|unchanged\b|unaffected\b|without (any )?(change|effect)\b"
    r"|(was|were) absent\b)",
    re.IGNORECASE,
)


def needs_recheck(stmt: Any) -> bool:
    """Contradictions and null results are rechecked; everything else is not."""
    if stmt.stance is Stance.CONTRADICTS:
        return True
    return bool(NULL_RESULT.search(stmt.span.verbatim_quote or ""))


def select_for_recheck(statements: list) -> list:
    return [s for s in statements if needs_recheck(s)]


def render_evidence(statements: list) -> str:
    """One numbered passage per line. Refs are positions in ``statements``."""
    return "\n".join(
        f'[{i}] "{" ".join((s.span.verbatim_quote or "").split())}"'
        for i, s in enumerate(statements))


def apply_recheck(statements: list, payload: dict) -> int:
    """Mark ``stance_status = "check"`` where the blind reading disagrees.

    ``payload`` is the parsed reply (``{"stances": [{"ref", "stance", ...}]}``).
    A statement the reply omits, or answers with an unknown stance, is marked
    ``check`` too: a recheck that did not return a usable answer has not
    confirmed anything. Statements already ``confirmed`` by a person are left alone.
    Returns how many statements were marked.
    """
    answers: dict[int, str] = {}
    for item in (payload or {}).get("stances") or []:
        try:
            ref = int(item.get("ref"))
        except (TypeError, ValueError, AttributeError):
            continue
        answers[ref] = str(item.get("stance") or "").strip().lower()
    marked = 0
    for i, s in enumerate(statements):
        if s.stance_status == "confirmed":
            continue
        if answers.get(i) != s.stance.value:
            s.stance_status = "check"
            marked += 1
    return marked
