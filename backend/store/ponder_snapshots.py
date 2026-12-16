"""
NH-09: immutable Ponder snapshots.

A Ponder snapshot is a frozen view of one assessment at one moment: the bytes
of the rendered document, the KER versions it pinned, the AOP-Wiki release it
was read from and the rubric edition it was rated under. It is content-hashed,
and the hash is its identity, so re-assessing a relationship afterwards cannot
change it — a new assessment produces a NEW snapshot with a different hash and
leaves the old row's bytes exactly as they were.

**It is not an AOP-KB snapshot.** The AOP-KB publishes its own snapshots of
AOP-Wiki, and a reader who sees the word in a Ponder interface will assume that
is what this is. Every row therefore carries :data:`NOT_AN_AOP_KB_SNAPSHOT` as
a stored label, not as a UI string that a second renderer could omit.

Migration 15, per the numbering note in ``ke_db.py``.
"""

from __future__ import annotations

import hashlib
import json
import logging
from datetime import UTC, datetime

log = logging.getLogger(__name__)

#: Stored on every row. Not a UI string: a label that lives only in a template
#: is a label the next renderer forgets.
NOT_AN_AOP_KB_SNAPSHOT = (
    "Ponder snapshot. This is NOT an AOP-KB snapshot and not an AOP-Wiki "
    "release: it is a frozen copy of one Ponder assessment.")

MIGRATIONS: tuple[tuple[int, str, str], ...] = (
    (16, "ponder_snapshots", """
CREATE TABLE IF NOT EXISTS ponder_snapshots (
    content_hash   VARCHAR PRIMARY KEY,    -- sha256 over the frozen payload
    kind           VARCHAR NOT NULL,       -- 'ker' | 'ke' | 'aop'
    subject_id     VARCHAR NOT NULL,       -- ker_id / ke_id / aop_id
    label          VARCHAR NOT NULL,       -- NOT_AN_AOP_KB_SNAPSHOT
    aopwiki_release VARCHAR NOT NULL,
    rubric_edition VARCHAR NOT NULL,
    pinned         JSON NOT NULL,          -- {ker_id: version, ...}
    payload        JSON NOT NULL,          -- the frozen bytes, as stored
    created_at     TIMESTAMP NOT NULL
);
"""),
)

SNAPSHOT_DDL: str = "\n".join(sql for _n, _name, sql in MIGRATIONS)

#: The rubric these assessments were rated under. Pinned in the snapshot
#: because a rubric change re-reads every rating in it.
RUBRIC_EDITION = "OECD AOP Developers' Handbook, Annex 1 descriptors"


def ensure_snapshot_tables(conn) -> None:
    conn.execute(SNAPSHOT_DDL)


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

        register_migration(number, f"{name} (NH-09)", _apply,
                           dbs=("assessments",))


_register_global_migrations()


def content_hash(payload: dict) -> str:
    """The snapshot's identity: sha256 over its canonical JSON."""
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                      default=str).encode()
    return hashlib.sha256(blob).hexdigest()


def freeze(record, *, kind: str, documents: dict[str, str] | None = None) -> dict:
    """The frozen payload for one record.

    Deterministic: the same record freezes to the same bytes, so taking a
    snapshot twice stores one row and not two. Timestamps that move on every
    read (``last_recomputed_at``) are deliberately excluded, and the ones that
    identify the material (the pinned versions, the release) are kept.
    """
    from backend.synthesis.export_bundle import provenance_facts

    facts = provenance_facts(record)
    pinned = _pinned_versions(record)
    payload = {
        "kind": kind,
        "subject_id": _subject_id(record, kind),
        "label": NOT_AN_AOP_KB_SNAPSHOT,
        "aopwiki_release": facts["release"],
        "aopwiki_content_id": facts["content_id"],
        "rubric_edition": RUBRIC_EDITION,
        "pinned_versions": pinned,
        "documents": dict(documents or {}),
    }
    return payload


def _subject_id(record, kind: str) -> str:
    return str(getattr(record, {"ker": "ker_id", "ke": "ke_id",
                                "aop": "aop_id"}[kind], ""))


def _pinned_versions(record) -> dict[str, int]:
    """Which assessed version of each relationship the snapshot holds.

    An AOP pins the version of every child evaluation it contains; a KER or KE
    record pins its own. Pinning the id alone would not do: the id is stable
    across a re-assessment, and the version is the part that moves.
    """
    links = getattr(record, "ker_links", None)
    if links:
        return {str(link.ker_id): int(getattr(link, "version", 0) or 0)
                for link in links}
    key = getattr(record, "ker_id", None) or getattr(record, "ke_id", None)
    return {str(key): int(getattr(record, "version", 1) or 1)} if key else {}


class SnapshotStore:
    """Append-only storage. There is no update and no delete path."""

    def __init__(self, store) -> None:
        self.store = store
        self.conn = store.conn
        ensure_snapshot_tables(self.conn)

    def take(self, record, *, kind: str,
             documents: dict[str, str] | None = None) -> str:
        """Freeze *record* and store it. Returns the content hash.

        Idempotent on content: freezing the same record twice returns the same
        hash and writes nothing the second time.
        """
        payload = freeze(record, kind=kind, documents=documents)
        digest = content_hash(payload)
        existing = self.conn.execute(
            "SELECT 1 FROM ponder_snapshots WHERE content_hash=?", [digest]).fetchone()
        if existing:
            return digest
        self.conn.execute(
            "INSERT INTO ponder_snapshots (content_hash, kind, subject_id, label, "
            "aopwiki_release, rubric_edition, pinned, payload, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [digest, kind, payload["subject_id"], NOT_AN_AOP_KB_SNAPSHOT,
             payload["aopwiki_release"], RUBRIC_EDITION,
             json.dumps(payload["pinned_versions"]),
             json.dumps(payload, sort_keys=True, default=str),
             datetime.now(UTC).replace(tzinfo=None)])
        return digest

    def get(self, digest: str) -> dict | None:
        row = self.conn.execute(
            "SELECT payload FROM ponder_snapshots WHERE content_hash=?",
            [digest]).fetchone()
        return json.loads(row[0]) if row else None

    def bytes_of(self, digest: str) -> bytes:
        row = self.conn.execute(
            "SELECT payload FROM ponder_snapshots WHERE content_hash=?",
            [digest]).fetchone()
        if not row:
            raise KeyError(digest)
        return row[0].encode()

    def list_for(self, kind: str, subject_id: str) -> list[dict]:
        rows = self.conn.execute(
            "SELECT content_hash, aopwiki_release, rubric_edition, created_at "
            "FROM ponder_snapshots WHERE kind=? AND subject_id=? "
            "ORDER BY created_at DESC", [kind, str(subject_id)]).fetchall()
        return [{"content_hash": r[0], "aopwiki_release": r[1],
                 "rubric_edition": r[2], "created_at": str(r[3]),
                 "label": NOT_AN_AOP_KB_SNAPSHOT} for r in rows]


__all__ = [
    "MIGRATIONS", "NOT_AN_AOP_KB_SNAPSHOT", "RUBRIC_EDITION", "SNAPSHOT_DDL",
    "SnapshotStore", "content_hash", "ensure_snapshot_tables", "freeze",
]
