"""Does the claim follow from its own quote? One batched call per paper.

The reader sees the claim and the quote of each statement and nothing else, and
answers entails, partial, contradicts or unrelated. The answer is recorded on the
statement (``entailment``) and counted in the log. It blocks nothing: it is
measured against human labels first (owner decision 12 A).

Pure functions here; the model call is made by the assessor.
"""

from __future__ import annotations

from typing import Any

VERDICTS = ("entails", "partial", "contradicts", "unrelated")


def render_pairs(statements: list[Any]) -> str:
    """One numbered claim and quote per block. Refs are positions in ``statements``."""
    return "\n".join(
        f'[{i}] CLAIM: {" ".join((s.claim or "").split())}\n'
        f'    QUOTE: "{" ".join((s.span.verbatim_quote or "").split())}"'
        for i, s in enumerate(statements))


def apply_entailment(statements: list[Any], payload: dict) -> dict[str, int]:
    """Record each verdict on its statement; return the count per verdict.

    ``payload`` is the parsed reply (``{"entailment": [{"ref", "verdict"}]}``). A
    statement the reply omits, or answers with an unknown verdict, keeps
    ``entailment = None`` and is counted as ``unchecked``.
    """
    answers: dict[int, str] = {}
    for item in (payload or {}).get("entailment") or []:
        try:
            ref = int(item.get("ref"))
        except (TypeError, ValueError, AttributeError):
            continue
        answers[ref] = str(item.get("verdict") or "").strip().lower()
    counts = {v: 0 for v in (*VERDICTS, "unchecked")}
    for i, s in enumerate(statements):
        verdict = answers.get(i)
        if verdict in VERDICTS:
            s.entailment = verdict
            counts[verdict] += 1
        else:
            counts["unchecked"] += 1
    return counts
