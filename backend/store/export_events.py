"""Downloads served, counted for the platform dashboard.

One row per successful download: when, and which route template (for example
``/evaluation/{eval_id}/export.zip``). No user, no item id and no address, so
erasing a user needs nothing here. The count starts when this migration was
applied; earlier downloads were not recorded.
"""
from __future__ import annotations

from datetime import datetime, timezone

VERSION = 53

DDL = """
-- One row per download served. Owning file: assessments.
CREATE TABLE IF NOT EXISTS export_event (
    occurred_at TIMESTAMPTZ NOT NULL,   -- when the response was sent
    route       VARCHAR NOT NULL        -- the route template, never the path with ids
);
"""


def register_store_migrations() -> None:
    from backend.store import catalogue_map as cmap
    from backend.store.db import register_migration

    def _apply(conn) -> None:
        conn.execute(DDL)

    register_migration(
        VERSION, "export_event: downloads served (platform dashboard)",
        _apply, dbs=(cmap.ASSESSMENTS,))


register_store_migrations()


def record(store, template: str) -> None:
    """Add one download of ``template``. Goes through the store's gated cursor,
    so it waits for a backup instead of racing it."""
    store.conn.execute("INSERT INTO export_event (occurred_at, route) VALUES (?, ?)",
                       [datetime.now(timezone.utc), template])
