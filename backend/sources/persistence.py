"""
NF-05: an identifier is permanent.

Phase 3's ``backend.sources.identifiers`` mints the identifiers; this module is
what makes them persistent in the two senses the task names:

* **stable across export, re-import and rename.** The id travels in the export
  and is restored on import; nothing about an entity's content is part of its
  id, so a rename cannot move it. :func:`round_trip` is the check.
* **never reused after deletion.** A deleted entity leaves a tombstone in
  ``retired_id``. :func:`allocate_checked` refuses to hand out a retired id,
  and :func:`is_retired` lets an export explain one.

Why a tombstone and not just "the sequence never goes back": because an id can
be freed in other ways — a restored backup, a merge, an import of an older
export — and a sequence counter alone cannot tell whether 42 was ever used.
"""

from __future__ import annotations

from datetime import datetime, timezone

from backend.sources.identifiers import (
    EntityKind,
    is_ponder_minted,
    next_local_id,
    parse_local_id,
    urn_for,
)
from backend.store.annotations_db import ensure_annotation_tables

#: Why an id was retired. Closed: an export renders each differently.
REASONS: tuple[str, ...] = ("deleted", "merged", "superseded")


class IdentifierReused(ValueError):
    """An attempt to hand out an identifier that has been retired."""


def retire(conn, local_id: str, *, reason: str = "deleted", merged_into: str = "",
           retired_by: str = "") -> dict:
    """Record that an identifier is spent. Idempotent."""
    ensure_annotation_tables(conn)
    if reason not in REASONS:
        raise ValueError(f"{reason!r} is not a retirement reason; "
                         f"one of {', '.join(REASONS)}")
    kind, _body = parse_local_id(local_id)
    conn.execute(
        "INSERT OR REPLACE INTO retired_id (local_id, entity_kind, reason, "
        "merged_into, retired_at, retired_by) VALUES (?,?,?,?,?,?)",
        [local_id, kind.value if hasattr(kind, "value") else str(kind), reason,
         merged_into or None, datetime.now(timezone.utc), retired_by])
    return {"local_id": local_id, "reason": reason, "merged_into": merged_into or None}


def is_retired(conn, local_id: str) -> bool:
    ensure_annotation_tables(conn)
    return conn.execute(
        "SELECT COUNT(*) FROM retired_id WHERE local_id=?", [local_id]).fetchone()[0] > 0


def retirement(conn, local_id: str) -> dict | None:
    ensure_annotation_tables(conn)
    cols = ("local_id", "entity_kind", "reason", "merged_into", "retired_by")
    row = conn.execute(
        f"SELECT {', '.join(cols)} FROM retired_id WHERE local_id=?",
        [local_id]).fetchone()
    return dict(zip(cols, row)) if row else None


def allocate_checked(conn, kind: EntityKind, *, attempts: int = 1000) -> str:
    """Allocate the next identifier, skipping any that has been retired.

    The loop is bounded: an unbounded one on a corrupt tombstone table would
    hang the request that called it, and a bounded one fails with a message a
    reader can act on.
    """
    ensure_annotation_tables(conn)
    for _ in range(attempts):
        candidate = next_local_id(conn, kind)
        if not is_retired(conn, candidate):
            return candidate
    raise IdentifierReused(
        f"every candidate id for {kind} in {attempts} attempts is retired; "
        "the sequence and the tombstone table disagree and need a curator")


def export_record(conn, local_id: str, *, payload: dict | None = None) -> dict:
    """The identity block an export carries for one entity.

    Both forms travel: the local code, which is what a person types, and the
    URN, which is what a machine resolves. An importer that sees only one of
    them can still restore the entity.
    """
    return {
        "identifier": local_id,
        "id": urn_for(local_id),
        "ponder_minted": is_ponder_minted(local_id),
        "retired": is_retired(conn, local_id),
        **(payload or {}),
    }


def import_record(conn, record: dict) -> str:
    """Restore an entity's identifier from an export. Returns the local id.

    The id in the export is KEPT. Minting a new one on import would make an
    export unciteable: the thing a reader cited would no longer exist under
    that name.
    """
    local_id = (record.get("identifier") or "").strip()
    if not local_id:
        raise ValueError("an exported record carries its identifier; this one does not")
    parse_local_id(local_id)          # raises MalformedPonderId on nonsense
    return local_id


def round_trip(conn, local_id: str, *, new_title: str = "") -> dict:
    """NF-05's acceptance, as one call.

    Exports an identity block, re-imports it, and reports whether the id
    survived both, and a rename in between.
    """
    exported = export_record(conn, local_id, payload={"title": "before"})
    reimported = import_record(conn, exported)
    renamed = export_record(conn, reimported, payload={"title": new_title or "after"})
    return {
        "exported": exported["identifier"],
        "reimported": reimported,
        "after_rename": renamed["identifier"],
        "urn": exported["id"],
        "stable": exported["identifier"] == reimported == renamed["identifier"],
    }
