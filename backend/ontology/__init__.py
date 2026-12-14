"""Ponder's ontology layer: pinned local subsets, with OLS as a lookup helper (OD-09).

Three modules and one rule. :mod:`curies` holds the pinned prefix table,
:mod:`obo` reads a subset file, :mod:`loader` loads it under a recorded release
and resolves terms against it, and :mod:`components` fills and queries the
key-event component table (NO-03). The rule: nothing writes a term that did not
come from a loaded file, so the mapping a query sees is the mapping a checksum
names.
"""

from backend.ontology.curies import UnknownPrefix, from_iri, to_curie, to_iri
from backend.ontology.loader import (
    TermNotPinned,
    descendants_of,
    load_subset,
    loaded_releases,
    lookup_via_ols,
    resolve_term,
)

__all__ = [
    "UnknownPrefix", "from_iri", "to_curie", "to_iri",
    "TermNotPinned", "descendants_of", "load_subset", "loaded_releases",
    "lookup_via_ols", "resolve_term",
]
