"""
Section-tagged full-text chunk models.

The JATS chunker emits ``QuotableChunk``s tagged with a ``SectionType`` (Methods /
Results / Discussion / …) that the PassageStore indexes and the applicability
full-text scan retrieves over. These carry only the spannable, quotable units —
the no-quote-without-span invariant is enforced against them.

Kept in ``backend/models/`` (not ``backend/assessment/``) so ``EvaluationRecord``
can reference them without an import cycle.
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class SectionType(str, Enum):
    METHODS = "Methods"
    RESULTS = "Results"
    DISCUSSION = "Discussion"
    CONCLUSION = "Conclusion"
    TABLE = "Table"
    FIGURE = "Figure"
    OTHER = "Other"


class QuotableChunk(BaseModel):
    """A section-tagged, spannable unit of text from a paper.

    The ``span`` field carries a ``PassageSpan`` instance. Typed as ``Any`` here
    to avoid a circular import with ``backend.models.evaluation`` which already
    imports from this module.
    """
    id: str              # e.g. "PMC1234567:results.p5"
    text: str
    section_type: SectionType
    span: Any            # PassageSpan from backend.models.evaluation
    position: int = 0    # ordinal position in paper
