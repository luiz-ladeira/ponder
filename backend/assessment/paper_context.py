"""
Re-export shim for the section-tagged full-text chunk models.

The pydantic models live in ``backend.models.paper_context`` (so ``EvaluationRecord``
can reference them without an import cycle). This module re-exports them under the
``backend.assessment.paper_context`` path for convenience.
"""

from __future__ import annotations

from backend.models.paper_context import (
    QuotableChunk,
    SectionType,
)
from backend.models.evaluation import PassageSpan

__all__ = [
    "PassageSpan",
    "QuotableChunk",
    "SectionType",
]
