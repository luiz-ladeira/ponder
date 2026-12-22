"""
The biological-organisation ladder, and what evidence typically speaks at each rung.

Two different kinds of constant live here, and the difference matters:

* **The ladder itself** is the XSD enumeration
  (``reference/aop-wiki.xsd``, ``biological-organization-level-type``), in order.
  It is a controlled vocabulary, not a judgement, and nothing may extend it.

* **The evidence-type map** is ADVISORY. It says which experimental approaches
  usually speak at a given rung, and what bridges a relationship that crosses
  rungs. It feeds the Evidence Collection Strategy topic and the per-KER
  retrieval query hint, and it annotates the empirical-support assessment.
  It NEVER gates a rating: Ponder rates on what the grounded evidence actually
  shows, not on what the map expected to find. ``tests/unit/test_aop_layer.py``
  holds that property by test — an advisory hint that could move a rating would
  be a rubric nobody wrote.

Kept as an immutable table, in the same discipline as the Handbook rubric
constants: a recommendation that can be edited from the interface is a
recommendation whose runs can no longer be reconstructed.
"""

from __future__ import annotations

from backend.models.xsd_types import BiologicalOrganizationLevel as _Level
from backend.vocab.terms import scheme as _vocab_scheme

#: The ladder, in order, from ``reference/aop-wiki.xsd``.
#:
#: Read from the one vocabulary (``backend.vocab.terms``) rather than retyped:
#: the enumeration lived here as a literal tuple AND in
#: :class:`~backend.models.xsd_types.BiologicalOrganizationLevel`, so the same
#: closed XSD vocabulary had two editable copies (NO-02).
LEVEL_LADDER: tuple[str, ...] = tuple(
    c.notation for c in _vocab_scheme("biological_level").concepts)

#: Level name → rung index. The only ordering in the module.
LEVEL_INDEX: dict[str, int] = {name: i for i, name in enumerate(LEVEL_LADDER)}

#: A KER skipping this many rungs or more is called out separately: the
#: inferential gap grows with the span, and a two-rung jump is a different
#: proposition from a step to the next rung.
WIDE_SPAN_THRESHOLD: int = 2


#: ADVISORY. Evidence types that typically speak at each rung.
EVIDENCE_TYPES_BY_LEVEL: dict[str, tuple[str, ...]] = {
    "Molecular": (
        "in chemico assays",
        "enzyme and receptor binding assays",
        "enzyme and receptor activity assays",
        "omics (transcriptomics, proteomics, metabolomics)",
    ),
    "Organelle": (
        "subcellular fractionation assays",
        "organelle-specific functional assays (e.g. mitochondrial respiration)",
        "high-resolution imaging",
    ),
    "Cellular": (
        "in vitro cell assays",
        "reporter assays",
        "high-content imaging",
    ),
    "Tissue": (
        "histopathology",
        "ex vivo tissue preparations",
        "organotypic and organ-on-chip models",
    ),
    "Organ": (
        "in vivo organ endpoints",
        "imaging",
        "clinical chemistry",
    ),
    "Organ System": (
        "in vivo organ-system endpoints",
        "imaging",
        "clinical chemistry",
    ),
    "Individual": (
        "in vivo apical endpoints",
        "clinical observation",
        "observational studies",
    ),
    "Population": (
        "epidemiological field data",
        "ecological field data",
        "population modelling",
    ),
    "Species": (
        "ecological field data",
        "population and species-level modelling",
    ),
    "Communities": (
        "community-level field surveys",
        "mesocosm studies",
    ),
    "Ecosystem": (
        "ecosystem-level field surveys",
        "ecosystem modelling",
    ),
    "Biosphere": (
        "large-scale monitoring programmes",
        "global-scale modelling",
    ),
}

#: ADVISORY. What bridges a relationship whose two key events sit at different
#: rungs. A cross-level KER cannot be established by evidence from either rung
#: alone — something has to carry the inference across the gap.
CROSS_LEVEL_BRIDGING_EVIDENCE: tuple[str, ...] = (
    "quantitative in vitro-to-in vivo extrapolation (QIVIVE / IVIVE)",
    "quantitative or mechanistic models linking the two levels",
    "read-across from an analogous, better-characterised pathway",
)

#: ADVISORY. What a cross-level KER's empirical support needs closer scrutiny on.
CROSS_LEVEL_SCRUTINY: tuple[str, ...] = (
    ("dose concordance across the two levels (are the concentrations comparable "
    "once extrapolated?)"),
    "temporal concordance (does the downstream change follow the upstream one?)",
    "incidence concordance (do the frequencies track?)",
)


class UnknownBiologicalLevel(ValueError):
    """A level outside the XSD enumeration. Never silently coerced."""


def normalise_level(level: str | _Level | None) -> str | None:
    """A level name as the XSD spells it, or None when it is not stated.

    Raises :class:`UnknownBiologicalLevel` for a non-empty value outside the
    enumeration, rather than dropping it: a mistyped level that silently became
    "not stated" would make a KER look un-levelled instead of mis-levelled.
    """
    if level is None:
        return None
    name = level.value if isinstance(level, _Level) else str(level).strip()
    if not name:
        return None
    if name not in LEVEL_INDEX:
        raise UnknownBiologicalLevel(
            f"{name!r} is not a value of the AOP-Wiki biological-organization-level "
            f"enumeration. Allowed: {', '.join(LEVEL_LADDER)}.")
    return name


def level_rank(level: str | _Level | None) -> int | None:
    name = normalise_level(level)
    return LEVEL_INDEX[name] if name is not None else None


def level_span(upstream: str | _Level | None, downstream: str | _Level | None) -> int:
    """How many rungs the relationship spans. 0 when either level is unknown."""
    a, b = level_rank(upstream), level_rank(downstream)
    if a is None or b is None:
        return 0
    return abs(b - a)


def crosses_levels(upstream: str | _Level | None, downstream: str | _Level | None) -> bool:
    """True when the two key events sit at different rungs."""
    return level_span(upstream, downstream) > 0


def is_wide_span(upstream: str | _Level | None, downstream: str | _Level | None) -> bool:
    """True when the relationship skips two rungs or more."""
    return level_span(upstream, downstream) >= WIDE_SPAN_THRESHOLD


def evidence_types_for(level: str | _Level | None) -> tuple[str, ...]:
    """ADVISORY evidence types for one rung. Empty when the level is unknown."""
    name = normalise_level(level)
    return EVIDENCE_TYPES_BY_LEVEL.get(name, ()) if name else ()


def evidence_advice(upstream: str | _Level | None,
                    downstream: str | _Level | None) -> dict:
    """The ADVISORY evidence picture for one relationship.

    Returns ``{crosses_levels, level_span, wide_span, upstream_level,
    downstream_level, evidence_types, bridging_evidence, scrutiny, advisory,
    note}``. ``advisory`` is always True: it is in the payload so that no caller
    can read this as a constraint by accident, and so the flag survives into the
    stored record and the report.
    """
    up = normalise_level(upstream)
    dn = normalise_level(downstream)
    span = level_span(up, dn)
    crossing = span > 0
    types = tuple(dict.fromkeys(evidence_types_for(up) + evidence_types_for(dn)))
    out = {
        "advisory": True,
        "upstream_level": up,
        "downstream_level": dn,
        "crosses_levels": crossing,
        "level_span": span,
        "wide_span": span >= WIDE_SPAN_THRESHOLD,
        "evidence_types": list(types),
        "bridging_evidence": list(CROSS_LEVEL_BRIDGING_EVIDENCE) if crossing else [],
        "scrutiny": list(CROSS_LEVEL_SCRUTINY) if crossing else [],
    }
    out["note"] = _advice_note(out)
    return out


def _advice_note(advice: dict) -> str:
    up, dn = advice["upstream_level"], advice["downstream_level"]
    if up is None or dn is None:
        return ("The biological level of at least one key event is not stated, so no "
                "evidence-type guidance is offered. This is advisory guidance only "
                "and never constrains a rating.")
    if not advice["crosses_levels"]:
        return (f"Both key events sit at the {up} level. Evidence of this kind "
                f"typically speaks to it: {'; '.join(advice['evidence_types'])}. "
                "Advisory only — the rating follows the grounded evidence.")
    span_phrase = (f"{advice['level_span']} rungs of the ladder"
                   if advice["level_span"] > 1 else "one rung of the ladder")
    text = (f"This relationship crosses {span_phrase}, from {up} to {dn}. Evidence "
            f"from either level alone does not close the gap; bridging evidence is "
            f"what carries the inference across it: "
            f"{'; '.join(advice['bridging_evidence'])}. ")
    if advice["wide_span"]:
        text += ("A span of two rungs or more carries larger uncertainty, and the "
                 "empirical-concordance evidence warrants closer scrutiny on "
                 f"{'; '.join(advice['scrutiny'])}. ")
    text += "Advisory only — the rating follows the grounded evidence."
    return text


def retrieval_hint(upstream: str | _Level | None,
                   downstream: str | _Level | None) -> str:
    """A Europe PMC clause for a cross-level relationship, or "" .

    Added to the per-KER retrieval query as a HINT: it widens what the search
    reaches, and nothing downstream requires a hit.
    """
    if not crosses_levels(upstream, downstream):
        return ""
    return ('("in vitro to in vivo extrapolation" OR IVIVE OR QIVIVE OR '
            '"quantitative extrapolation" OR "read-across" OR '
            '"physiologically based" OR "mechanistic model")')
