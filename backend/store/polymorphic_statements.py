"""
NA-09: a grounded statement about a KEY EVENT, not only about a relationship.

``grounded_statements`` was keyed to ``evaluations`` by a foreign key
(``db.py:45``), and ``evaluations`` is a table of KER assessments. So a
statement could only ever be about a relationship. Everything Ponder learns
about a key event — what it is, how it is measured, in what system — had
nowhere to go, and the AOP layer worked around it by storing key-event text
inside the AOP payload where no sweep could reach it.

The rebuild adds two columns and removes one constraint:

  ``subject_kind``  'ker' | 'ke'      what the statement is about
  ``subject_id``    the KER id or the key-event id
  (the foreign key to ``evaluations`` is dropped)

``evaluation_id`` stays and stays populated for every KER statement, because
every query and every export reads it; it becomes nullable so that a key-event
statement, which belongs to no single KER assessment, is not forced to borrow
one. Backfill is exact and derivable: every existing row is a KER statement,
and its subject is the ``ker_id`` of the evaluation it points at.

DuckDB cannot drop a foreign key in place, so the migration is the standard
four-step rebuild: create the new table, copy, drop the old, rename. A row
count is taken before and after and the migration RAISES if they differ, which
is NA-09's third *Done when* made into a precondition instead of a hope.

This module's is migration 13. Statement engine P9 dropped ``grounded_statements``
(migration 44) and the base DDL no longer creates it, so this rebuild only runs on a
store that still has the table; the statements now live in ``statement`` and
``statement_use`` (subject_kind and subject_id sit on the use).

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

import logging

log = logging.getLogger(__name__)

#: What a statement can be about. Closed: a third kind is a schema change, not
#: a new string, because every sweep and every export enumerates these.
SUBJECT_KINDS: tuple[str, ...] = ("ker", "ke")

POLYMORPHIC_DDL = """
CREATE TABLE IF NOT EXISTS grounded_statements (
    id              VARCHAR PRIMARY KEY,
    evaluation_id   VARCHAR,               -- the KER assessment, when there is one
    subject_kind    VARCHAR NOT NULL DEFAULT 'ker',   -- 'ker' | 'ke'
    subject_id      VARCHAR NOT NULL DEFAULT '',      -- the KER id or the KE id
    consideration   VARCHAR NOT NULL,
    status          VARCHAR NOT NULL DEFAULT 'pending',
    payload         JSON NOT NULL,
    public_id       VARCHAR
);
"""

_NEW_COLUMNS = ("id", "evaluation_id", "subject_kind", "subject_id",
                "consideration", "status", "payload", "public_id")


def _row_count(conn, table: str) -> int:
    return int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])


def _columns(conn, table: str) -> set[str]:
    try:
        return {r[1] for r in conn.execute(f"PRAGMA table_info('{table}')").fetchall()}
    except Exception:   # noqa: BLE001 — an absent table has no columns
        return set()


def _apply_migration_13(conn) -> None:
    """Rebuild ``grounded_statements`` polymorphically, preserving every row.

    Idempotent: a database whose table already carries ``subject_kind`` is left
    alone, so a second run is a no-op and a half-finished run is impossible —
    the rename is the last step, and a failure before it leaves the original
    table untouched under its own name.
    """
    existing = _columns(conn, "grounded_statements")
    if not existing:
        return      # a store created since P9 never had the table
    if {"subject_kind", "subject_id"} <= existing:
        return

    before = _row_count(conn, "grounded_statements")
    conn.execute("DROP TABLE IF EXISTS grounded_statements_na09")
    conn.execute(POLYMORPHIC_DDL.replace(
        "grounded_statements", "grounded_statements_na09"))
    # Every existing row is a KER statement; its subject is the relationship
    # the evaluation it points at was about. A LEFT JOIN, so a row whose
    # evaluation is missing is carried over with an empty subject rather than
    # dropped — losing a statement to repair a key would be the worse trade.
    conn.execute(
        "INSERT INTO grounded_statements_na09 "
        "(id, evaluation_id, subject_kind, subject_id, consideration, status, "
        " payload, public_id) "
        "SELECT gs.id, gs.evaluation_id, 'ker', COALESCE(e.ker_id, ''), "
        "       gs.consideration, gs.status, gs.payload, gs.public_id "
        "  FROM grounded_statements gs "
        "  LEFT JOIN evaluations e ON e.id = gs.evaluation_id")
    after = _row_count(conn, "grounded_statements_na09")
    if after != before:
        conn.execute("DROP TABLE IF EXISTS grounded_statements_na09")
        raise RuntimeError(
            f"NA-09 rebuild would change the row count: {before} before, "
            f"{after} after. Nothing was replaced.")
    conn.execute("DROP TABLE grounded_statements")
    conn.execute("ALTER TABLE grounded_statements_na09 "
                 "RENAME TO grounded_statements")
    log.info("NA-09: grounded_statements rebuilt polymorphically, %d rows preserved",
             after)


def subject_of(record) -> tuple[str, str]:
    """``(subject_kind, subject_id)`` for a statement's parent record.

    A record carrying a ``ker_id`` is a relationship assessment; one carrying a
    ``ke_id`` is a key-event one. Asked of the record rather than guessed from
    the statement, because a statement does not know what it was gathered for.
    """
    ker_id = getattr(record, "ker_id", None)
    if ker_id:
        return "ker", str(ker_id)
    ke_id = getattr(record, "ke_id", None) or getattr(record, "key_event_id", None)
    if ke_id:
        return "ke", str(ke_id)
    return "ker", ""


def register_store_migrations() -> None:
    from backend.store.db import register_migration

    register_migration(
        13, "grounded_statements: polymorphic subject, no FK to evaluations (NA-09)",
        _apply_migration_13, dbs=("statements",))


register_store_migrations()
