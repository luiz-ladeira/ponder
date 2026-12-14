"""The ``project_items`` table, for tests that run before NA-05 merges.

Phase 2 owns ``backend/store/entities_db.py``, which creates this table as
part of migration 6 and is not in this tree. The DDL below is that module's,
quoted, so a test here exercises the same shape the merged code will create;
when the module is present it is used instead and this file does nothing.

A test fixture rather than a second implementation: nothing in
``backend/`` imports it.
"""
from __future__ import annotations

from datetime import UTC, datetime

PROJECT_ITEMS_DDL = """
CREATE TABLE IF NOT EXISTS project_items (
    project_id VARCHAR NOT NULL,
    item_kind  VARCHAR NOT NULL,
    item_id    VARCHAR NOT NULL,
    added_at   TIMESTAMPTZ NOT NULL,
    added_by   VARCHAR,
    PRIMARY KEY (project_id, item_kind, item_id)
);
"""


def ensure_project_items(conn) -> None:
    try:
        from backend.store import entities_db        # NA-05, once merged

        conn.execute(entities_db.PROJECT_ITEMS_DDL)
    except ImportError:
        conn.execute(PROJECT_ITEMS_DDL)


def add_item(conn, *, project_id: str, kind: str, item_id: str,
             added_by: str | None = None) -> None:
    ensure_project_items(conn)
    conn.execute(
        "INSERT OR REPLACE INTO project_items (project_id,item_kind,item_id,"
        "added_at,added_by) VALUES (?,?,?,?,?)",
        [project_id, kind, item_id, datetime.now(UTC), added_by])
