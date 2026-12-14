"""
CURIE ↔ IRI for the ontologies the AOP-Wiki components use (NM-02, OD-09).

Owner decision OD-09 is pinned local subsets with OLS as a lookup helper only,
so the prefix map is a pinned table in this file and not a lookup. A prefix
resolved over the network would make the same CURIE expand to different IRIs on
two instances, and NL-32's deterministic query and NRL-03's build identity both
require that it cannot.

The prefixes are exactly those present in ``docs/data/aop_ke_ec.tsv``, counted
from the file: object ontologies PR 675, CHEBI 598, GO 328, CL 223, MESH 203,
UBERON 188, FMA 108, PCO 72; process ontologies GO 2141, MP 383, MESH 190,
HP 104, PCO 67, VT 53, NBO 29, RBO 17, NCI 13, MI 9, IDO 2, TAIR 1. Two rows
spell the object source ``N/A``, which is a curator's note and not an ontology;
it stays unpinned, so those rows carry a recorded absence rather than an
invented IRI. A prefix outside the table is refused
rather than guessed: an invented IRI is worse than a missing one, because it
resolves to nothing and looks like an annotation.
"""

from __future__ import annotations

#: OBO Foundry prefixes expand under the OBO purl base.
_OBO_BASE = "http://purl.obolibrary.org/obo/"

#: Prefix → IRI base. Pinned; see the module docstring.
PREFIX_BASES: dict[str, str] = {
    "GO": _OBO_BASE,
    "PR": _OBO_BASE,
    "CHEBI": _OBO_BASE,
    "CL": _OBO_BASE,
    "UBERON": _OBO_BASE,
    "FMA": _OBO_BASE,
    "PCO": _OBO_BASE,
    "MP": _OBO_BASE,
    "HP": _OBO_BASE,
    "VT": _OBO_BASE,
    "NBO": _OBO_BASE,
    "RBO": _OBO_BASE,
    "MI": _OBO_BASE,
    "MMO": _OBO_BASE,
    "IDO": _OBO_BASE,
    "NCBITaxon": _OBO_BASE,
    # The component table writes NCI Thesaurus ids as "NCI"; the OBO Foundry
    # prefix is NCIT, so the alias below maps one onto the other rather than
    # minting an IRI under a prefix the registry does not have.
    "NCIT": _OBO_BASE,
    # ── 7G additions (NO-05, NO-06, NO-09) ──────────────────────────────────
    # The component table does not use these, so Phase 5 had no reason to pin
    # them. 7G does: the plan's ontology-per-field table names PATO for action
    # and sex, OBI and CLO for study type and assay, UO for units, and EFO and
    # ENVO appear in the Methods2AOP field list. Each is an OBO Foundry prefix
    # and expands under the same base; nothing here is guessed.
    "PATO": _OBO_BASE,
    "OBI": _OBO_BASE,
    "CLO": _OBO_BASE,
    "UO": _OBO_BASE,
    "ENVO": _OBO_BASE,
    "COB": _OBO_BASE,
    "IAO": _OBO_BASE,
    "RO": _OBO_BASE,
    "VO": _OBO_BASE,
    # EFO is not an OBO purl: it has its own namespace at the EBI.
    "EFO": "http://www.ebi.ac.uk/efo/",
    # Neither of these is an OBO ontology, and each has its own namespace.
    "MESH": "http://id.nlm.nih.gov/mesh/",
    "TAIR": "https://identifiers.org/tair.locus:",
}

#: Prefixes as the component table spells them, mapped onto the canonical form.
_ALIASES: dict[str, str] = {
    "MESH": "MESH", "MeSH": "MESH", "MSH": "MESH",
    "CHEBI": "CHEBI", "ChEBI": "CHEBI",
    "NCBITAXON": "NCBITaxon",
    "NCI": "NCIT",
}


class UnknownPrefix(KeyError):
    """A CURIE prefix outside the pinned table. Never guessed."""


def canonical_prefix(prefix: str) -> str:
    """The canonical spelling of a prefix as the component table writes it."""
    text = (prefix or "").strip()
    if text in PREFIX_BASES:
        return text
    if text in _ALIASES:
        return _ALIASES[text]
    upper = text.upper()
    if upper in PREFIX_BASES:
        return upper
    if upper in _ALIASES:
        return _ALIASES[upper]
    raise UnknownPrefix(
        f"{prefix!r} is not a pinned ontology prefix; pinned: "
        f"{', '.join(sorted(PREFIX_BASES))}")


def to_curie(prefix: str, local_id: str) -> str:
    """``('GO', 'GO:0008283') -> 'GO:0008283'``; ``('MESH', 'D006965') -> 'MESH:D006965'``.

    The component table writes OBO ids already prefixed (``GO:0008283``) and
    MeSH ids bare (``D006965``), so the local part is normalised here rather
    than at each caller.
    """
    pre = canonical_prefix(prefix)
    local = (local_id or "").strip()
    if not local:
        return ""
    if ":" in local:
        head, tail = local.split(":", 1)
        try:
            if canonical_prefix(head) == pre:
                return f"{pre}:{tail}"
        except UnknownPrefix:
            pass
    return f"{pre}:{local}"


def to_iri(curie: str) -> str:
    """``'GO:0008283' -> 'http://purl.obolibrary.org/obo/GO_0008283'``.

    OBO IRIs use an underscore, not a colon, after the prefix. MeSH appends the
    bare id to its own namespace.
    """
    text = (curie or "").strip()
    if not text or ":" not in text:
        return ""
    prefix, local = text.split(":", 1)
    pre = canonical_prefix(prefix)
    base = PREFIX_BASES[pre]
    if base is _OBO_BASE or base == _OBO_BASE:
        return f"{base}{pre}_{local}"
    return f"{base}{local}"


def from_iri(iri: str) -> str:
    """The CURIE for an IRI this module could have produced. ``''`` otherwise."""
    text = (iri or "").strip()
    if text.startswith(_OBO_BASE):
        tail = text[len(_OBO_BASE):]
        if "_" in tail:
            prefix, local = tail.split("_", 1)
            try:
                return f"{canonical_prefix(prefix)}:{local}"
            except UnknownPrefix:
                return ""
    mesh = PREFIX_BASES["MESH"]
    if text.startswith(mesh):
        return f"MESH:{text[len(mesh):]}"
    return ""
