"""
Readable, stable identities for grounded statements.

A statement's ``id`` is a UUID: unique, but it says nothing and reads as noise in
a review. ``public_id`` is the identity a reviewer cites:

    PS S B V 00042
    │  │ │ │ └── sequence, five digits, counted per prefix
    │  │ │ └──── paper type of the source  (V = experimental, in vivo)
    │  │ └────── topic the statement was grounded for (B = biological plausibility)
    │  └──────── direction: S = supporting, C = counter-evidence
    └─────────── Ponder statement

The code is assigned once, on first persist, and never changes: a statement
reused in a later KER keeps the code it was first given. That stability is what
makes "every KER this statement appears in" a lookup rather than a guess.

The letters are a reading aid, not a key — ``public_id`` is unique on its own.
Two statements differing only in paper type get different prefixes and therefore
independent sequences, so a code is never re-issued.
"""

from __future__ import annotations

# Topic → letter. Keys are the canonical topic keys (``backend.assessment.topics``).
# Legacy ``tbh_`` / ``bh_`` prefixes are stripped before lookup.
_TOPIC_LETTERS: dict[str, str] = {
    "biological_plausibility": "B",
    "empirical_support": "E",
    "quantitative_understanding": "Q",
    "uncertainties_inconsistencies": "U",
    "modulating_factors": "M",
    "response_response_relationship": "R",
    "time_scale": "S",
    "feedback_loops": "F",
    "domain_of_applicability": "O",
    "overall_ker_woe": "W",
    "ker_description": "D",
    "evidence_strategy": "V",
    "aops_referencing": "A",
    "taxonomic_applicability": "T",
    "sex_applicability": "X",
    "life_stage_applicability": "L",
}

# Source paper type → letter. Labels are the canonical ``study_type`` values
# (Europe PMC publication types via ``study_type_from_pubtypes``, falling back to
# the model's full-text classification).
_PAPER_LETTERS: dict[str, str] = {
    "experimental — randomized controlled trial": "R",
    "experimental — clinical trial": "T",
    "practice guideline": "G",
    "meta-analysis": "M",
    "systematic review": "S",
    "narrative review": "N",
    "case report": "C",
    "observational": "O",
    "experimental — in vivo": "V",
    "experimental — in vitro": "I",
    "in silico": "L",
}

UNKNOWN_LETTER = "Z"   # topic not in the catalog
OTHER_PAPER_LETTER = "X"   # paper type absent, "Other", or unrecognised

_TOPIC_NAMES = {v: k for k, v in _TOPIC_LETTERS.items()}
_PAPER_NAMES = {v: k for k, v in _PAPER_LETTERS.items()}


def normalise_topic_key(consideration_key: str) -> str:
    """Strip the legacy ``tbh_`` / ``bh_`` prefixes off a consideration key."""
    key = (consideration_key or "").strip().lower()
    for legacy in ("tbh_", "bh_"):
        if key.startswith(legacy):
            return key[len(legacy):]
    return key


def topic_letter(consideration_key: str) -> str:
    return _TOPIC_LETTERS.get(normalise_topic_key(consideration_key), UNKNOWN_LETTER)


def paper_letter(study_type: str | None) -> str:
    label = (study_type or "").strip().lower()
    if not label:
        return OTHER_PAPER_LETTER
    if label in _PAPER_LETTERS:
        return _PAPER_LETTERS[label]
    # Tolerate dash variants ("Experimental - in vivo", "Experimental -- in vivo")
    # and any later label that still names its design.
    norm = label.replace("—", "-").replace("–", "-")
    norm = " ".join(norm.replace("--", "-").split())
    for key, letter in _PAPER_LETTERS.items():
        k = " ".join(key.replace("—", "-").split())
        if norm == k:
            return letter
    if "randomi" in norm:
        return "R"
    if "clinical trial" in norm:
        return "T"
    if "guideline" in norm:
        return "G"
    if "meta-analysis" in norm:
        return "M"
    if "systematic review" in norm:
        return "S"
    if "review" in norm:
        return "N"
    if "case report" in norm:
        return "C"
    if "in vivo" in norm:
        return "V"
    if "in vitro" in norm:
        return "I"
    if "silico" in norm:
        return "L"
    if "observational" in norm or "cohort" in norm or "case-control" in norm:
        return "O"
    return OTHER_PAPER_LETTER


def prefix_for(*, supports: bool, consideration_key: str, study_type: str | None) -> str:
    """The 5-character prefix a statement's sequence is counted under."""
    return "PS" + ("S" if supports else "C") + topic_letter(consideration_key) + paper_letter(study_type)


def format_public_id(prefix: str, sequence: int) -> str:
    """``prefix`` + the sequence, zero-padded to five digits (wider past 99999)."""
    return f"{prefix}{sequence:05d}"


def parse_public_id(public_id: str) -> dict | None:
    """Explain a code: direction, topic and paper type, for display. None if malformed.

    Accepts a lower-case ``ps`` prefix as well: codes issued before the prefix was
    capitalised are still valid identities and must keep resolving.
    """
    pid = (public_id or "").strip()
    if len(pid) < 8 or not pid.lower().startswith("ps"):
        return None
    direction, topic, paper = pid[2].upper(), pid[3].upper(), pid[4].upper()
    digits = pid[5:]
    if not digits.isdigit() or direction not in ("S", "C"):
        return None
    return {
        "public_id": pid,
        "direction": "supporting" if direction == "S" else "counter",
        "topic_key": _TOPIC_NAMES.get(topic),
        "paper_type": _PAPER_NAMES.get(paper),
        "sequence": int(digits),
    }
