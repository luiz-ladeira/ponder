"""Ontology-term annotators for the project console (step 5).

An annotator suggests terms for what a user types; the user picks the ontology
from a FIXED list and picks the term from the suggestions. Nothing here calls a
model or the network: the one annotator, ``local-ranker``, ranks terms already
loaded from the pinned subsets (``ontology_term``), so a suggestion is always a
term that can be stored (``term_validator.validate_term`` re-checks it on save).

The fixed list is the pinned prefix table (``ontology.curies.PREFIX_BASES``);
an ontology whose subset is not loaded is listed as such and suggests nothing.
"""
from __future__ import annotations

from backend.ontology.curies import PREFIX_BASES, canonical_prefix, UnknownPrefix

ANNOTATOR = "local-ranker"
MAX_QUERY_CHARS = 100
MAX_LIMIT = 25


def list_ontologies(conn) -> list[dict]:
    """The fixed ontology list, each with how many terms are loaded locally."""
    from backend.store.ontology_db import ensure_ontology_tables
    ensure_ontology_tables(conn)
    loaded = dict(conn.execute(
        "SELECT ontology, SUM(term_count) FROM ontology_release GROUP BY ontology"
    ).fetchall())
    out = [{"id": p, "loaded": bool(loaded.get(p)),
            "term_count": int(loaded.get(p) or 0)} for p in PREFIX_BASES]
    return sorted(out, key=lambda o: (not o["loaded"], o["id"]))


def _like(text: str) -> str:
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def suggest(conn, ontology: str, q: str, limit: int = 10) -> list[dict]:
    """Up to ``limit`` terms of one ontology for ``q``, best first.

    Rank: exact label, label prefix, a word of the label starting with ``q``,
    label substring, CURIE substring; shorter labels first within a rank.
    Obsolete terms are never suggested. Raises ``ValueError`` for an ontology
    outside the fixed list.
    """
    try:
        prefix = canonical_prefix(ontology)
    except UnknownPrefix:
        raise ValueError(f"unknown ontology {ontology!r}") from None
    needle = (q or "").strip().lower()[:MAX_QUERY_CHARS]
    if not needle:
        return []
    from backend.store.ontology_db import ensure_ontology_tables
    ensure_ontology_tables(conn)
    n = _like(needle)
    rows = conn.execute(
        "SELECT curie, label, iri, rank FROM ("
        " SELECT DISTINCT curie, label, iri, CASE"
        "  WHEN lower(label) = ? THEN 0"
        "  WHEN lower(label) LIKE ? ESCAPE '\\' THEN 1"
        "  WHEN lower(label) LIKE ? ESCAPE '\\' THEN 2"
        "  WHEN lower(label) LIKE ? ESCAPE '\\' THEN 3"
        "  ELSE 4 END AS rank"
        " FROM ontology_term WHERE NOT obsolete AND curie LIKE ? ESCAPE '\\'"
        " AND (lower(label) LIKE ? ESCAPE '\\' OR lower(curie) LIKE ? ESCAPE '\\')"
        ") ORDER BY rank, length(label), label, curie LIMIT ?",
        [needle, n + "%", "% " + n + "%", "%" + n + "%", prefix + ":%",
         "%" + n + "%", "%" + n + "%",
         max(1, min(int(limit), MAX_LIMIT))]).fetchall()
    return [{"curie": c, "label": lab, "iri": iri, "ontology": prefix,
             "annotator": ANNOTATOR} for c, lab, iri, _ in rows]
