"""
NA-10: storage for key-event evaluations.

One table, in the same JSON-payload pattern as ``evaluations`` and
``aop_evaluations``: one row per completed key event, versioned per ``ke_id``.

This module holds migration 15, and NH-09's snapshot table 16. The brief
named 14 and 15; 14 went to the authored-entity layer in the merge.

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

import json
import logging
from datetime import UTC, datetime

from backend.models.ke import KeEvaluationRecord

log = logging.getLogger(__name__)

MIGRATIONS: tuple[tuple[int, str, str], ...] = (
    (15, "ke_evaluations", """
CREATE TABLE IF NOT EXISTS ke_evaluations (
    id             VARCHAR PRIMARY KEY,
    ke_id          VARCHAR NOT NULL,
    version        INTEGER NOT NULL,
    snapshot_ver   VARCHAR NOT NULL,
    complete       BOOLEAN NOT NULL DEFAULT FALSE,
    payload        JSON NOT NULL,          -- full KeEvaluationRecord JSON
    created_at     TIMESTAMP NOT NULL,
    UNIQUE (ke_id, version)
);
"""),
)

KE_DDL: str = "\n".join(sql for _n, _name, sql in MIGRATIONS)


def _naive(value: datetime | None) -> datetime:
    """UTC, without a tzinfo.

    DuckDB's TIMESTAMPTZ reader needs ``pytz``, which is not a dependency of
    this project; storing naive UTC keeps the column readable with the pinned
    dependency set and loses nothing, because every timestamp Ponder writes is
    UTC.
    """
    value = value or datetime.now(UTC)
    return value.astimezone(UTC).replace(tzinfo=None) if value.tzinfo else value


def ensure_ke_tables(conn) -> None:
    conn.execute(KE_DDL)


#: This module's migrations already carry store-wide numbers, so the offset the
#: migration-ceiling test adds is zero. ``aop_db`` numbers its own 1-2 and adds
#: 3; numbering globally from the start is simpler, and the constant is kept so
#: the ceiling test can read every extension module the same way.
_GLOBAL_MIGRATION_BASE = 0


def _register_global_migrations() -> None:
    from backend.store.db import register_migration

    for number, name, sql in MIGRATIONS:
        def _apply(conn, _sql: str = sql) -> None:
            conn.execute(_sql)

        register_migration(number, f"{name} (key-event layer)", _apply,
                           dbs=("assessments",))


_register_global_migrations()


class KeStore:
    """Key-event persistence over an existing DuckDB connection."""

    def __init__(self, store) -> None:
        self.store = store
        self.conn = store.conn
        ensure_ke_tables(self.conn)

    def next_version(self, ke_id: str) -> int:
        row = self.conn.execute(
            "SELECT COALESCE(MAX(version), 0) FROM ke_evaluations WHERE ke_id=?",
            [str(ke_id)]).fetchone()
        return int(row[0] or 0) + 1

    def save(self, record: KeEvaluationRecord) -> None:
        complete, _why = record.is_complete()
        # Two UNIQUE constraints (the primary key and (ke_id, version)) make
        # ``INSERT OR REPLACE`` ambiguous in DuckDB, so the row is removed by
        # both keys first. One statement per key, not a MERGE, because the
        # store is single-writer per connection.
        self.conn.execute("DELETE FROM ke_evaluations WHERE id=? "
                          "OR (ke_id=? AND version=?)",
                          [record.id, str(record.ke_id), int(record.version)])
        self.conn.execute(
            "INSERT INTO ke_evaluations "
            "(id, ke_id, version, snapshot_ver, complete, payload, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            [record.id, str(record.ke_id), int(record.version),
             record.aop_wiki_snapshot_version, bool(complete),
             record.model_dump_json(), _naive(record.created_at)])

    def get(self, eval_id: str) -> KeEvaluationRecord | None:
        row = self.conn.execute(
            "SELECT payload FROM ke_evaluations WHERE id=?", [eval_id]).fetchone()
        if not row:
            return None
        return KeEvaluationRecord.model_validate(json.loads(row[0]))

    def latest(self, ke_id: str) -> KeEvaluationRecord | None:
        row = self.conn.execute(
            "SELECT payload FROM ke_evaluations WHERE ke_id=? "
            "ORDER BY version DESC LIMIT 1", [str(ke_id)]).fetchone()
        if not row:
            return None
        return KeEvaluationRecord.model_validate(json.loads(row[0]))

    def list_records(self) -> list[dict]:
        rows = self.conn.execute(
            "SELECT id, ke_id, version, complete, created_at FROM ke_evaluations "
            "ORDER BY created_at DESC").fetchall()
        return [{"id": r[0], "ke_id": r[1], "version": r[2],
                 "complete": bool(r[3]), "created_at": str(r[4])} for r in rows]


__all__ = ["KE_DDL", "KeStore", "MIGRATIONS", "ensure_ke_tables"]
