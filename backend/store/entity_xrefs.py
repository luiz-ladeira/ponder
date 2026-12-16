"""
NA-24: the crosswalk between one source's identifiers and another's.

An alias (NA-04, ``entity_aliases``) says "this id USED to name this entity".
A cross-reference says something different: "this entity in source A is the
entity source B calls X". The two cannot share a table, because an alias is a
history and a cross-reference is an assertion about two living systems, made by
somebody, under a stated confidence, and revisable.

So a crosswalk row names both sides in full — source and id each — and carries
who asserted it. Loading an ``aopwiki2 → aopkb3`` crosswalk then makes either
id resolve to the other, which is NA-24's whole acceptance.

This module's is migration 12.

Migration numbering after the merge: 1-3 ``db.py``, 4-5 the AOP layer,
6 the entities layer (NA-05), 7 ``entity_aliases`` (NA-04), 8-9 the
ontology layer, 10-11 the methods catalogue, 12 ``entity_xrefs``,
13 polymorphic statements, 14 authored entities, 15 key-event
evaluations, 16 Ponder snapshots, 17-23 the KE-to-methods catalogue,
24-26 term annotations. 27 is RESERVED for NRL-03's build-identity
columns (owner decision D-10); it held 6 until the owner gave 6 to the
entities layer.
"""

from __future__ import annotations

import csv
import logging
from datetime import datetime, timezone
from pathlib import Path

log = logging.getLogger(__name__)

ENTITY_XREFS_DDL = """
-- One asserted correspondence between an entity in one source and an entity in
-- another. Symmetric in meaning, stored once and read both ways: storing both
-- directions would let the two halves disagree after an edit.
CREATE TABLE IF NOT EXISTS entity_xrefs (
    left_source   VARCHAR NOT NULL,     -- 'aopwiki2'
    left_id       VARCHAR NOT NULL,
    right_source  VARCHAR NOT NULL,     -- 'aopkb3'
    right_id      VARCHAR NOT NULL,
    entity_kind   VARCHAR NOT NULL,     -- 'ke' | 'ker' | 'aop'
    relation      VARCHAR NOT NULL DEFAULT 'exact',  -- exact|broader|narrower|related
    asserted_by   VARCHAR NOT NULL DEFAULT '',       -- user id, or the crosswalk's name
    asserted_at   TIMESTAMPTZ NOT NULL,
    note          VARCHAR NOT NULL DEFAULT '',
    PRIMARY KEY (left_source, left_id, right_source, right_id, relation)
);
"""

#: Columns of a crosswalk file, which has a header row.
CROSSWALK_COLUMNS = ("left_source", "left_id", "right_source", "right_id",
                     "entity_kind", "relation", "note")


def ensure_xref_table(conn) -> None:
    """Create ``entity_xrefs`` if absent. Idempotent."""
    conn.execute(ENTITY_XREFS_DDL)


def add_xref(conn, *, left_source: str, left_id: str, right_source: str,
             right_id: str, entity_kind: str, relation: str = "exact",
             asserted_by: str = "", note: str = "") -> None:
    """Assert one correspondence. Idempotent on the key."""
    ensure_xref_table(conn)
    conn.execute(
        "INSERT OR REPLACE INTO entity_xrefs "
        "(left_source, left_id, right_source, right_id, entity_kind, relation, "
        " asserted_by, asserted_at, note) VALUES (?,?,?,?,?,?,?,?,?)",
        [left_source, str(left_id), right_source, str(right_id), entity_kind,
         relation, asserted_by, datetime.now(timezone.utc), note])


def load_crosswalk(conn, path: str | Path, *, asserted_by: str = "") -> int:
    """Load a crosswalk file (TSV or CSV with a header). Returns the row count.

    ``asserted_by`` defaults to the file's own name, so a crosswalk loaded from
    a file is attributable without a curator having to be named for every row.
    """
    ensure_xref_table(conn)
    path = Path(path)
    delimiter = "\t" if path.suffix.lower() in (".tsv", ".tab") else ","
    who = asserted_by or path.name
    count = 0
    with open(path, newline="", encoding="utf-8") as handle:
        for rec in csv.DictReader(handle, delimiter=delimiter):
            missing = [c for c in CROSSWALK_COLUMNS[:5] if not (rec.get(c) or "").strip()]
            if missing:
                log.warning("skipping crosswalk row missing %s: %r", missing, rec)
                continue
            add_xref(conn,
                     left_source=rec["left_source"].strip(),
                     left_id=rec["left_id"].strip(),
                     right_source=rec["right_source"].strip(),
                     right_id=rec["right_id"].strip(),
                     entity_kind=rec["entity_kind"].strip(),
                     relation=(rec.get("relation") or "exact").strip() or "exact",
                     asserted_by=who,
                     note=(rec.get("note") or "").strip())
            count += 1
    log.info("Loaded %d crosswalk rows from %s", count, path)
    return count


def resolve_xref(conn, source: str, entity_id: str, *,
                 to_source: str | None = None,
                 relation: str = "exact") -> list[dict]:
    """Every entity the crosswalk says corresponds to this one.

    Read in BOTH directions off one stored row, so loading ``aopwiki2 → aopkb3``
    makes either id resolve without a second insert that could drift from the
    first.
    """
    ensure_xref_table(conn)
    out: list[dict] = []
    params: list = [source, str(entity_id), relation]
    extra = ""
    if to_source:
        extra = " AND right_source=?"
    rows = conn.execute(
        "SELECT right_source, right_id, entity_kind, relation, asserted_by, note "
        f"FROM entity_xrefs WHERE left_source=? AND left_id=? AND relation=?{extra}",
        params + ([to_source] if to_source else [])).fetchall()
    out.extend(dict(zip(("source", "id", "entity_kind", "relation", "asserted_by",
                         "note"), r)) for r in rows)
    extra = " AND left_source=?" if to_source else ""
    rows = conn.execute(
        "SELECT left_source, left_id, entity_kind, relation, asserted_by, note "
        f"FROM entity_xrefs WHERE right_source=? AND right_id=? AND relation=?{extra}",
        params + ([to_source] if to_source else [])).fetchall()
    out.extend(dict(zip(("source", "id", "entity_kind", "relation", "asserted_by",
                         "note"), r)) for r in rows)
    return sorted(out, key=lambda r: (r["source"], r["id"]))


def _apply_migration_12(conn) -> None:
    conn.execute(ENTITY_XREFS_DDL)


def register_store_migrations() -> None:
    from backend.store.db import register_migration

    register_migration(
        12, "entity_xrefs: cross-source identifier crosswalk (NA-24)",
        _apply_migration_12, dbs=("assessments",))


register_store_migrations()
