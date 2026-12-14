"""
NO-11: what an ontology release change does to the annotations already made.

When a pinned subset is replaced by a newer release, some terms become
obsolete. Ponder does not rewrite the annotations: an annotation made against a
term that was later obsoleted is a fact about the annotation, and rewriting it
would erase the fact (the same rule Phase 5's loader states for resolution).

What Ponder does instead is produce a report: which annotations point at a term
the new release marks obsolete, what the release says to use instead, and which
of those have a replacement at all. A curator decides. Re-annotating is a
curation action with a named agent, which :func:`reannotate` records.
"""

from __future__ import annotations

from datetime import datetime, timezone

from backend.catalogue.methods import record_provenance
from backend.ontology.loader import resolve_term
from backend.store.annotations_db import ensure_annotation_tables


def affected_annotations(conn, *, release: str) -> list[dict]:
    """Annotations whose term is obsolete in ``release``.

    Each entry carries the entity, the term as annotated, and what the release
    says: ``replaced_by`` when it names a replacement, ``None`` when it does
    not. An obsolete term with no replacement is the case that needs a person:
    there is nothing to move the annotation to.
    """
    ensure_annotation_tables(conn)
    rows = conn.execute(
        "SELECT entity_kind, entity_id, field, curie, label, release_id "
        "FROM entity_term WHERE mapped = TRUE AND curie IS NOT NULL "
        "ORDER BY entity_kind, entity_id, field").fetchall()
    out = []
    for entity_kind, entity_id, field, curie, label, old_release in rows:
        try:
            term = resolve_term(conn, curie, release)
        except LookupError:
            out.append({"entity_kind": entity_kind, "entity_id": entity_id,
                        "field": field, "curie": curie, "label": label,
                        "old_release": old_release, "new_release": release,
                        "state": "absent", "replaced_by": None,
                        "replacement_label": ""})
            continue
        if not term["obsolete"]:
            continue
        replacement = term["resolved_to"] if term["resolved_to"] != curie else None
        out.append({"entity_kind": entity_kind, "entity_id": entity_id,
                    "field": field, "curie": curie, "label": label,
                    "old_release": old_release, "new_release": term["release_id"],
                    "state": "obsolete", "replaced_by": replacement,
                    "replacement_label": term["resolved_label"]})
    return out


def report(conn, *, release: str) -> dict:
    affected = affected_annotations(conn, release=release)
    return {
        "release": release,
        "affected": affected,
        "with_replacement": [a for a in affected if a["replaced_by"]],
        "without_replacement": [a for a in affected if not a["replaced_by"]],
    }


def as_markdown(result: dict) -> str:
    lines = [f"# Obsolete-term re-annotation report ({result['release']})", "",
             f"- annotations affected: {len(result['affected'])}",
             f"- with a replacement the release names: {len(result['with_replacement'])}",
             f"- with no replacement, needing a curator: "
             f"{len(result['without_replacement'])}", ""]
    if result["affected"]:
        lines += ["| entity | field | annotated term | state | replacement |",
                  "|---|---|---|---|---|"]
        for item in result["affected"]:
            lines.append(
                f"| {item['entity_kind']} {item['entity_id']} | {item['field']} | "
                f"{item['curie']} ({item['label']}) | {item['state']} | "
                f"{item['replaced_by'] or '—'} |")
        lines.append("")
    lines.append("Nothing here has been changed. Re-annotation is a curation "
                 "decision and is recorded with the curator who made it.")
    return "\n".join(lines) + "\n"


def reannotate(conn, entry: dict, *, curator_id: str, release: str) -> dict:
    """Move one annotation to the replacement the release names.

    Refuses without a curator, and refuses when the release names no
    replacement: there is nowhere to move it to, and inventing a target is the
    thing this whole module exists to avoid.
    """
    if not (curator_id or "").strip():
        raise ValueError("re-annotation is a curation decision and names its curator")
    if not entry.get("replaced_by"):
        raise ValueError(
            f"{entry.get('curie')} is obsolete in {release} and the release names "
            "no replacement; a curator must choose a term, and this function "
            "will not choose one")
    ensure_annotation_tables(conn)
    term = resolve_term(conn, entry["replaced_by"], release)
    conn.execute(
        "UPDATE entity_term SET curie=?, iri=?, label=?, release_id=?, source=? "
        "WHERE entity_kind=? AND entity_id=? AND field=? AND curie=?",
        [term["curie"], term["iri"], term["label"], term["release_id"], "curator",
         entry["entity_kind"], entry["entity_id"], entry["field"], entry["curie"]])
    record_provenance(conn, entity_table="entity_term",
                      entity_id=f"{entry['entity_kind']}|{entry['entity_id']}|{entry['field']}",
                      activity="curation", agent=curator_id, agent_kind="prov:Person",
                      used=release, derived_from=entry["curie"],
                      note=f"re-annotated {entry['curie']} to {term['curie']}")
    return {"from": entry["curie"], "to": term["curie"], "release": term["release_id"],
            "curator": curator_id, "at": datetime.now(timezone.utc).isoformat()}
