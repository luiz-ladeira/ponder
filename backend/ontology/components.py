"""
NO-03: key-event components, resolved to ontology IRIs, and searchable by parent.

A key event's ``<biological-events>`` (``reference/aop-wiki.xsd:308-320``) is an
action plus an object term plus a process term. The parser read them and threw
them away, so "which key events are annotated with a child of GO:0008150" could
not be asked at all.

Two entry points fill the table: the AOP-Wiki XML through the source adapter,
and the shipped component table ``docs/data/aop_ke_ec.tsv`` — 3,379 rows over
899 key events, with 978 rows carrying no object term. The counts are asserted
by the tests, so a silently truncated file fails loudly.

The parent search goes through ``ontology_ancestor``, materialised at load.
Searching for a parent term therefore returns the key events annotated with its
children without a recursive query, which an embedded columnar engine answers
badly.
"""

from __future__ import annotations

import csv
import logging
from pathlib import Path

from backend.ontology.curies import UnknownPrefix, to_curie, to_iri
from backend.store.ontology_db import ensure_ontology_tables

log = logging.getLogger(__name__)

#: Columns of ``docs/data/aop_ke_ec.tsv``, which has no header row.
TSV_COLUMNS = (
    "aop", "event", "action",
    "object_source", "object_id", "object_label",
    "process_source", "process_id", "process_label",
)


def _entity_number(token: str) -> str:
    """``'Event:142' -> '142'``; a bare id passes through."""
    text = (token or "").strip()
    return text.split(":", 1)[1] if ":" in text else text


def _term(source: str, local_id: str) -> tuple[str | None, str | None, str]:
    """``(curie, iri, status)`` for one term.

    ``status`` is ``"present"``, ``"absent"`` (the file gives no term) or
    ``"unpinned"`` (it gives one whose prefix is not in the pinned table). The
    three are counted separately: a key event with no process term and one
    annotated with a prefix Ponder cannot expand are different facts, and a
    census that merged them would report the second as the first.
    """
    if not (source or "").strip() or not (local_id or "").strip():
        return None, None, "absent"
    try:
        curie = to_curie(source, local_id)
        return curie, to_iri(curie), "present"
    except UnknownPrefix:
        log.warning("component term %s:%s uses an unpinned prefix", source, local_id)
        return None, None, "unpinned"


def load_component_table(conn, path: str | Path, *,
                         release_id: str | None = None) -> dict:
    """Load ``aop_ke_ec.tsv`` into ``ke_component``. Returns a census.

    Idempotent on ``(ke_id, ordinal)``: a second load of the same file replaces
    identical rows. The ordinal is the row's position within its key event in
    file order, which is the only ordering the file carries.
    """
    ensure_ontology_tables(conn)
    path = Path(path)
    per_ke: dict[str, int] = {}
    rows: list[list] = []
    no_object = 0
    no_process = 0
    unpinned = 0
    with open(path, newline="", encoding="utf-8") as handle:
        for raw in csv.reader(handle, delimiter="\t"):
            if not raw or len(raw) < len(TSV_COLUMNS):
                continue
            rec = dict(zip(TSV_COLUMNS, raw))
            ke_id = _entity_number(rec["event"])
            if not ke_id:
                continue
            ordinal = per_ke.get(ke_id, 0)
            per_ke[ke_id] = ordinal + 1
            obj_curie, obj_iri, obj_status = _term(
                rec["object_source"], rec["object_id"])
            proc_curie, proc_iri, proc_status = _term(
                rec["process_source"], rec["process_id"])
            no_object += obj_status == "absent"
            no_process += proc_status == "absent"
            unpinned += (obj_status == "unpinned") + (proc_status == "unpinned")
            rows.append([
                ke_id, ordinal, rec["action"].strip(),
                obj_curie, obj_iri, rec["object_label"].strip() or None,
                proc_curie, proc_iri, rec["process_label"].strip() or None,
                _entity_number(rec["aop"]) or None, release_id,
            ])
    if rows:
        conn.executemany(
            "INSERT OR REPLACE INTO ke_component "
            "(ke_id, ordinal, action, object_curie, object_iri, object_label, "
            " process_curie, process_iri, process_label, aop_id, release_id) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?)", rows)
    census = {"rows": len(rows), "key_events": len(per_ke),
              "no_object_term": no_object, "no_process_term": no_process,
              "unpinned_terms": unpinned}
    log.info("Loaded %(rows)d components over %(key_events)d key events "
             "(%(no_object_term)d with no object term, %(no_process_term)d with "
             "no process term, %(unpinned_terms)d unpinned)", census)
    return census


def components_from_source(record) -> list[dict]:
    """The components of a :class:`backend.sources.base.SourceKeyEvent`.

    The source hands them through as the adapter found them; the IRIs are added
    here so that a source never has to know Ponder's prefix table.
    """
    out: list[dict] = []
    for ordinal, raw in enumerate(getattr(record, "components", ()) or ()):
        obj_curie, obj_iri, _ = _term(
            raw.get("object_source", ""), raw.get("object_id", ""))
        proc_curie, proc_iri, _ = _term(
            raw.get("process_source", ""), raw.get("process_id", ""))
        out.append({
            "ke_id": record.id, "ordinal": ordinal,
            "action": (raw.get("action") or "").strip(),
            "object_curie": obj_curie, "object_iri": obj_iri,
            "object_label": raw.get("object_label") or None,
            "process_curie": proc_curie, "process_iri": proc_iri,
            "process_label": raw.get("process_label") or None,
        })
    return out


def store_components(conn, components: list[dict], *,
                     release_id: str | None = None) -> int:
    """Write components for one key event. Returns the number of rows."""
    ensure_ontology_tables(conn)
    rows = [[
        c["ke_id"], c["ordinal"], c.get("action", ""),
        c.get("object_curie"), c.get("object_iri"), c.get("object_label"),
        c.get("process_curie"), c.get("process_iri"), c.get("process_label"),
        c.get("aop_id"), release_id,
    ] for c in components]
    if rows:
        conn.executemany(
            "INSERT OR REPLACE INTO ke_component "
            "(ke_id, ordinal, action, object_curie, object_iri, object_label, "
            " process_curie, process_iri, process_label, aop_id, release_id) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?)", rows)
    return len(rows)


def components_of(conn, ke_id: str) -> list[dict]:
    """Every component of one key event, in file order."""
    ensure_ontology_tables(conn)
    cols = ("ke_id", "ordinal", "action", "object_curie", "object_iri",
            "object_label", "process_curie", "process_iri", "process_label",
            "aop_id", "release_id")
    rows = conn.execute(
        f"SELECT {', '.join(cols)} FROM ke_component WHERE ke_id=? ORDER BY ordinal",
        [str(ke_id)]).fetchall()
    return [dict(zip(cols, r)) for r in rows]


def key_events_annotated_with(conn, curie: str, *,
                              include_descendants: bool = True,
                              release: str | None = None) -> list[str]:
    """Key events annotated with ``curie``, or with any of its descendants.

    This is NO-03's second *Done when*: a search for a GO parent term returns
    the key events annotated with its children. The descendant set comes from
    ``ontology_ancestor``, so the query is a join on an equality, and a term
    outside the pinned subset matches only itself rather than silently matching
    nothing.
    """
    ensure_ontology_tables(conn)
    targets = [curie]
    if include_descendants:
        from backend.ontology.loader import descendants_of
        found = descendants_of(conn, curie, release)
        targets = found or [curie]
    placeholders = ",".join("?" for _ in targets)
    rows = conn.execute(
        f"SELECT DISTINCT ke_id FROM ke_component "
        f"WHERE object_curie IN ({placeholders}) "
        f"   OR process_curie IN ({placeholders}) "
        f"ORDER BY ke_id",
        targets + targets).fetchall()
    return [r[0] for r in rows]
