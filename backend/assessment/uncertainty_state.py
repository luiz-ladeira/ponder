"""The three states of an uncertainty statement (PLAN_uncertainty_statements.md, item 31).

``uncertainties`` is optional. What a reader needs is to tell apart a topic that was
never drafted from one that was drafted and found nothing, so the state is stored
beside the text and the engine never writes a sentence to fill an empty field.
"""

from __future__ import annotations

NOT_DRAFTED = "not_drafted"
NONE_IDENTIFIED = "none_identified"
TEXT = "text"
NOT_APPLICABLE = "not_applicable"      # a topic the plan gives no statement


def uncertainty_fields(text: str | None, *, drafted: bool,
                       counts: dict[str, int] | None = None) -> dict:
    """The ``uncertainties`` / ``uncertainty_state`` / ``uncertainty_counts`` kwargs.

    ``drafted`` is True when a model call returned something for the topic. Counts
    are kept only for ``none_identified``, where they say what "none" was read over.
    """
    text = (text or "").strip()
    if text:
        return {"uncertainties": text, "uncertainty_state": TEXT}
    if drafted:
        return {"uncertainties": "", "uncertainty_state": NONE_IDENTIFIED,
                "uncertainty_counts": dict(counts or {})}
    return {"uncertainties": "", "uncertainty_state": NOT_DRAFTED}


def no_statement() -> dict:
    return {"uncertainties": "", "uncertainty_state": NOT_APPLICABLE}
