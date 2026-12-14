"""
The register of AOP-Wiki snapshots this instance has read (NA-20).

A record says which snapshot it was built from. This table says what that
snapshot was: its release date, its full sha256, where it came from, when it
was retrieved, how large it was and how many entities it held. Without it, a
checksum on a record is a number nobody can resolve; with it, a reader can ask
whether two records were built from the same release and whether that release
is still the pinned quarterly.

Rows are append-only and keyed on the sha256, because the digest IS the
identity of a snapshot file. Two downloads of the same quarterly produce one
row; a re-download of a changed nightly produces a second, and the records
built from each keep pointing at the right one.

The DDL lives here rather than in ``backend/store/db.py`` so the register
travels with the provenance code that writes it; the store opens it with the
same unconditional ``CREATE TABLE IF NOT EXISTS`` it uses for every other
table (see ``ensure_table``).
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from .source_ref import SourceKind, SourceRef

SNAPSHOT_RELEASES_DDL = """
CREATE TABLE IF NOT EXISTS snapshot_releases (
    sha256              VARCHAR PRIMARY KEY,
    release_date        VARCHAR,
    source              VARCHAR NOT NULL,
    source_url          VARCHAR,
    retrieved_at        TIMESTAMP,
    platform_version    VARCHAR,
    file_bytes          BIGINT,
    n_key_events        INTEGER,
    n_relationships     INTEGER,
    n_aops              INTEGER,
    first_registered_at TIMESTAMP
)
"""


def ensure_table(conn) -> None:
    conn.execute(SNAPSHOT_RELEASES_DDL)


def register(conn, ref: SourceRef, *, file_bytes: int | None = None,
             counts: dict[str, int] | None = None) -> bool:
    """Record this snapshot, once. Returns True when a row was inserted.

    A second call for the same digest updates nothing: the file is what it is,
    and a later retrieval of an identical file does not change what the records
    built from the first retrieval were built from.
    """
    if not ref.sha256:
        return False
    ensure_table(conn)
    seen = conn.execute("SELECT 1 FROM snapshot_releases WHERE sha256=?",
                        [ref.sha256]).fetchone()
    if seen:
        return False
    c = counts or {}
    conn.execute(
        "INSERT INTO snapshot_releases (sha256, release_date, source, source_url, "
        "retrieved_at, platform_version, file_bytes, n_key_events, "
        "n_relationships, n_aops, first_registered_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        [ref.sha256, ref.release_date, ref.source.value, ref.source_url,
         ref.retrieved_at, ref.platform_version, file_bytes,
         c.get("key_events"), c.get("relationships"), c.get("aops"),
         datetime.now(UTC)],
    )
    return True


def lookup(conn, sha256: str) -> SourceRef | None:
    """The ref for a digest a record quotes, or ``None`` if unregistered."""
    if not sha256:
        return None
    ensure_table(conn)
    row = conn.execute(
        "SELECT sha256, release_date, source, source_url, retrieved_at, "
        "platform_version FROM snapshot_releases WHERE sha256=?",
        [sha256]).fetchone()
    if not row:
        return None
    return SourceRef(
        sha256=row[0], release_date=row[1] or "",
        source=SourceKind(row[2]), source_url=row[3] or "",
        retrieved_at=row[4], platform_version=row[5] or "",
    )


def known_releases(conn) -> list[dict[str, Any]]:
    """Every snapshot this instance has read, newest retrieval first."""
    ensure_table(conn)
    rows = conn.execute(
        "SELECT sha256, release_date, source, source_url, retrieved_at, "
        "platform_version, file_bytes, n_key_events, n_relationships, n_aops, "
        "first_registered_at FROM snapshot_releases "
        "ORDER BY COALESCE(retrieved_at, first_registered_at) DESC").fetchall()
    keys = ("sha256", "release_date", "source", "source_url", "retrieved_at",
            "platform_version", "file_bytes", "n_key_events", "n_relationships",
            "n_aops", "first_registered_at")
    return [dict(zip(keys, r)) for r in rows]


__all__ = ["SNAPSHOT_RELEASES_DDL", "ensure_table", "known_releases", "lookup",
           "register"]
