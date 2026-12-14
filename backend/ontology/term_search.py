"""
NO-05: taxonomy, sex and life stage stored as terms, and filtered through the
ontology.

The "not cosmetic" rule in the plan is the whole point of this module: an
annotation earns its place by making a query possible that free text cannot
answer. The query here is **filtering by a parent term**. A study recorded as
``NCBITaxon:10116`` (Rattus norvegicus) is returned by a filter on
``NCBITaxon:9989`` (Rodentia) and by one on ``NCBITaxon:40674`` (Mammalia),
and a study recorded as "rat" in free text is returned by neither, which is the
difference the annotation buys.

The closure the filter walks is ``ontology_ancestor``, materialised at load by
Phase 5's loader. A recursive query over a columnar engine would answer the
same question slowly; a materialised closure makes it one equality join.
"""

from __future__ import annotations

from backend.ontology import term_validator as tv
from backend.ontology.loader import descendants_of
from backend.store.annotations_db import ensure_annotation_tables

#: The fields 7G asks to be stored as terms, with the entity kinds that carry
#: them. Used by the reports, and by the audit that says what is still free text.
TERM_FIELDS: dict[str, tuple[str, ...]] = {
    "taxonomy": ("key_event", "test_system", "method"),
    "sex": ("key_event", "test_system"),
    "life_stage": ("key_event", "test_system"),
    "stressor": ("key_event", "test_system", "method"),
}


def annotate(conn, entity_kind: str, entity_id: str, field: str, value: str, *,
             release: str | None = None, source: str = "curator") -> dict:
    """Validate one value for one field and store what it turned out to be.

    A CURIE nothing can resolve raises; free text is stored unmapped. That is
    NO-09's gate, used here so there is one path into ``entity_term``.
    """
    record = tv.validate_term(conn, field, value, release=release, source=source)
    return tv.store_annotation(conn, entity_kind, entity_id, record)


def annotate_free_text(conn, entity_kind: str, entity_id: str, field: str,
                       text: str, *, source: str = "import") -> dict:
    """Store a value that is known to be free text, without pretending otherwise."""
    record = tv._unmapped(field, (text or "").strip(), source)
    return tv.store_annotation(conn, entity_kind, entity_id, record)


def entities_annotated_with(conn, curie: str, *, field: str | None = None,
                            entity_kind: str | None = None,
                            include_descendants: bool = True,
                            release: str | None = None) -> list[dict]:
    """Every entity annotated with ``curie`` or, by default, anything below it."""
    ensure_annotation_tables(conn)
    wanted = [curie]
    if include_descendants:
        below = descendants_of(conn, curie, release)
        wanted = sorted(set(below) | {curie})
    marks = ", ".join("?" for _ in wanted)
    where = f"curie IN ({marks}) AND mapped = TRUE"
    params: list = list(wanted)
    if field:
        where += " AND field=?"
        params.append(field)
    if entity_kind:
        where += " AND entity_kind=?"
        params.append(entity_kind)
    cols = ("entity_kind", "entity_id", "field", "curie", "label", "free_text")
    rows = conn.execute(
        f"SELECT {', '.join(cols)} FROM entity_term WHERE {where} "
        "ORDER BY entity_kind, entity_id", params).fetchall()
    return [dict(zip(cols, r)) for r in rows]


def filter_by_term(conn, curie: str, *, field: str = "taxonomy",
                   include_descendants: bool = True) -> dict:
    """NO-05's acceptance, as one call.

    Returns the key events and the study records annotated with ``curie`` or
    with any term below it. "Study records" are the catalogue's test systems:
    one row per system a method was run in, which is where a study's taxonomy,
    sex and life stage live.
    """
    hits = entities_annotated_with(conn, curie, field=field,
                                   include_descendants=include_descendants)
    key_events = sorted({h["entity_id"] for h in hits if h["entity_kind"] == "key_event"})
    systems = sorted({h["entity_id"] for h in hits if h["entity_kind"] == "test_system"})
    methods = sorted({h["entity_id"] for h in hits if h["entity_kind"] == "method"})
    return {"term": curie, "field": field, "key_events": key_events,
            "study_records": systems, "methods": methods,
            "matched_terms": sorted({h["curie"] for h in hits})}


def coverage(conn, field: str) -> dict:
    """How much of one field is a term and how much is still free text."""
    ensure_annotation_tables(conn)
    mapped = conn.execute(
        "SELECT COUNT(*) FROM entity_term WHERE field=? AND mapped = TRUE",
        [field]).fetchone()[0]
    unmapped = conn.execute(
        "SELECT COUNT(*) FROM entity_term WHERE field=? AND mapped = FALSE",
        [field]).fetchone()[0]
    return {"field": field, "mapped": mapped, "unmapped": unmapped,
            "total": mapped + unmapped}
