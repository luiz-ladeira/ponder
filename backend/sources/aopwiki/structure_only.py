"""AOP-Wiki serves as STRUCTURE only: ids, adjacency, titles, level, MIE/AO flags.

Its free text (descriptions, evidence prose, ratings, references, stressor
descriptions, abstract, background) is never content or evidence for Ponder.
The parsers do not read it at all. This module is the second line: it empties
those fields on a structure that carries them (a record stored before the rule,
a fork source), and every fetch function and reader applies it. The model
fields stay, because authored (Ponder's own) entities use them.
"""

from __future__ import annotations

from typing import TypeVar

from backend.models.aop import AopStructure
from backend.models.xsd_types import KERStructure, KeyEventStructure
from backend.sources.source_ref import SourceKind

T = TypeVar("T", KeyEventStructure, KERStructure, AopStructure)

#: Fields blanked per model: the explicit list of AOP-Wiki free text.
KE_FREE_TEXT = {"description": "", "measurement_methodology": None,
                "evidence_supporting_taxonomic_applicability": None,
                "references": None, "associated_tests": None}
KER_FREE_TEXT = {"description": None, "evidence_collection_strategy": None,
                 "weight_of_evidence": None, "quantitative_understanding": None,
                 "evidence_supporting_taxonomic_applicability": None,
                 "references": None}
AOP_FREE_TEXT = {"abstract": "", "background": "", "potential_applications": ""}
#: Owner decision: applicability terms, components, organ/cell terms and
#: stressor names are not read from AOP-Wiki files either.
KE_TERMS = {"applicability": None, "organ_term": None, "cell_term": None,
            "components": [], "stressors": []}
KER_TERMS = {"applicability": None}

#: A stub's description is Ponder's own "structure unavailable" notice.
_STUB = "stub"


def _is_ponder_text(obj) -> bool:
    """User-entered (custom, ``source="user"``) and forked entities hold Ponder's text."""
    ref = getattr(obj, "source_ref", None)
    return (getattr(obj, "origin", "") == "custom" or getattr(obj, "source", "") == "user"
            or getattr(ref, "source", None) is SourceKind.PONDER_FORK)


def strip_to_structure(obj: T) -> T:
    """Blank every AOP-Wiki free-text field on *obj* (in place) and return it."""
    if not isinstance(obj, AopStructure) and _is_ponder_text(obj):
        return obj
    if isinstance(obj, KeyEventStructure):
        if obj.aop_wiki_snapshot_version != _STUB:
            _blank(obj, KE_FREE_TEXT)
        else:
            _blank(obj, {k: v for k, v in KE_FREE_TEXT.items() if k != "description"})
        _blank(obj, KE_TERMS)
    elif isinstance(obj, KERStructure):
        if obj.aop_wiki_snapshot_version != _STUB:
            _blank(obj, KER_FREE_TEXT)
        else:
            _blank(obj, {k: v for k, v in KER_FREE_TEXT.items() if k != "description"})
        _blank(obj, KER_TERMS)
    elif isinstance(obj, AopStructure):
        _blank(obj, AOP_FREE_TEXT)
        obj.overall_assessment = {}
        obj.stressors = []
    return obj


def structure_view(obj: T) -> T:
    """A stripped deep copy, for a reader that must not see AOP-Wiki terms."""
    return strip_to_structure(obj.model_copy(deep=True))


def _blank(obj, blanks: dict) -> None:
    for name, empty in blanks.items():
        setattr(obj, name, empty)
