"""Versioned storage for user-authored key events and relationships (NA-06).

A key event or relationship a user writes in Ponder is not a draft inside one
AOP: the same authored event is used by several AOPs, it is edited after those
AOPs exist, and an export has to be able to say which version of it an AOP
rests on. So it is stored once, versioned, and referenced — the same shape
``aop_ker_links`` already uses for AOP-Wiki relationships.

Three properties the task names, and where each lives:

* **An edit creates a version, it never overwrites one.** ``update`` inserts
  ``(entity_id, version + 1)``; the primary key on that pair is what makes two
  simultaneous edits resolve, because the second insert of the same number
  fails in the database rather than in a check that two workers can both pass.
* **An edit requires ``If-Match``.** The caller states which version it read.
  A mismatch is :class:`VersionConflict`, which the route turns into 409.
  Without it the second writer silently discards the first writer's edit, and
  the loss is invisible because the record still looks well-formed.
* **A delete is a soft delete, and is refused while an AOP uses the entity.**
  ``authored_usage`` records which AOP uses which version, so the refusal is a
  lookup and not a scan of every stored AOP payload, and the same row answers
  "used in N AOPs" (NH-16) and the NA-07 stale-version flag.

Migrations 1-5 belong to ``db.py`` and ``aop_db.py``, 6 is the entities layer's
(NA-05) and 7-13 are the store lane's (NA-04, NM-02, NM-11, NA-24, NA-09), so
this module's first global migration is 14.
"""
from __future__ import annotations

import hashlib
import json
import logging
import uuid
from datetime import UTC, datetime

from backend.store.db import register_migration

log = logging.getLogger(__name__)

#: The two kinds this module versions. Spelled as the route's path segment, so
#: a URL, a row and a policy entry all say the same word.
KINDS: tuple[str, ...] = ("ke", "ker")

#: ``project_items`` item kinds, by authored kind (NA-05's vocabulary).
ITEM_KIND = {"ke": "authored_ke", "ker": "authored_ker"}


class AuthoredError(RuntimeError):
    """Base for the refusals this store makes, each with its own HTTP meaning."""


class NotFound(AuthoredError):
    """No such entity, or it has been deleted."""


class VersionConflict(AuthoredError):
    """The caller edited a version that is no longer current (409)."""


class EntityInUse(AuthoredError):
    """A delete was refused because an AOP still uses the entity (409)."""


class PreconditionRequired(AuthoredError):
    """An edit arrived without ``If-Match`` (428)."""


MIGRATIONS: tuple[tuple[int, str, str], ...] = (
    (1, "authored entities, their versions and their use", """
CREATE TABLE IF NOT EXISTS authored_entities (
    id            VARCHAR PRIMARY KEY,
    kind          VARCHAR NOT NULL,          -- 'ke' | 'ker'
    current_ver   INTEGER NOT NULL,
    created_at    TIMESTAMPTZ NOT NULL,
    created_by    VARCHAR,
    -- The AOP-Wiki entity this was forked from (NH-11, OD-14). Null for an
    -- entity written from scratch. The link lives here and on the payload's
    -- SourceRef; this column exists so "what did we fork" is one query.
    derived_from  VARCHAR,
    deleted_at    TIMESTAMPTZ,
    deleted_by    VARCHAR
);

CREATE TABLE IF NOT EXISTS authored_entity_versions (
    entity_id   VARCHAR NOT NULL,
    version     INTEGER NOT NULL,
    payload     JSON NOT NULL,
    etag        VARCHAR NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL,
    created_by  VARCHAR,
    change_note VARCHAR,
    PRIMARY KEY (entity_id, version)
);

-- Which AOP uses which authored entity, at which version. Written when an AOP
-- record is saved. Without it, "is this in use" is a scan of every AOP payload
-- in the installation, and the delete check would get slower as the tool got
-- more useful.
CREATE TABLE IF NOT EXISTS authored_usage (
    entity_id   VARCHAR NOT NULL,
    aop_eval_id VARCHAR NOT NULL,
    used_ver    INTEGER NOT NULL,
    PRIMARY KEY (entity_id, aop_eval_id)
);
"""),
)

AUTHORED_DDL: str = "\n".join(sql for _n, _name, sql in MIGRATIONS)

#: 1-3 are ``db.py``'s, 4-5 the AOP layer's, 6 the entities layer's (NA-05) and
#: 7-13 the store lane's (Phase 5), so this module's first is 14.
_GLOBAL_MIGRATION_BASE = 13


def ensure_authored_tables(conn) -> None:
    """Create the tables if absent. Idempotent; safe on every open."""
    conn.execute(AUTHORED_DDL)


def _register_global_migrations() -> None:
    for number, name, sql in MIGRATIONS:
        def _apply(conn, _sql: str = sql) -> None:
            conn.execute(_sql)

        register_migration(_GLOBAL_MIGRATION_BASE + number,
                           f"{name} (authored layer)", _apply,
                           dbs=("assessments",))


UNKNOWN_USER = "unknown_user"


def _m029_authors_to_ids(conn) -> None:
    """Rollout step 5: authorship is a user id, not a name or e-mail.

    A stored name or e-mail becomes the matching account's id; a value that is
    already an id stays; anything else (including a name two accounts share)
    becomes the neutral marker. Idempotent. The stored etag is left alone: it
    stays a valid If-Match token and the next update recomputes it. Plain
    autocommit statements: users and authored_* may be different files.
    """
    try:
        users = conn.execute("SELECT id, name, email FROM users").fetchall()
    except Exception:          # noqa: BLE001 - no users table here: nothing to map
        users = []
    ids = {u[0] for u in users}
    by_email = {(u[2] or "").strip().lower(): u[0] for u in users if u[2]}
    names: dict[str, str | None] = {}
    for uid, name, _e in users:
        key = (name or "").strip().lower()
        if key:
            names[key] = None if key in names else uid      # ambiguous -> none

    def to_id(value):
        if not value or value == UNKNOWN_USER or value in ids:
            return value
        key = str(value).strip().lower()
        return by_email.get(key) or names.get(key) or UNKNOWN_USER

    for table, cols in (("authored_entities", ("created_by", "deleted_by")),
                        ("authored_entity_versions", ("created_by",))):
        key = "id" if table == "authored_entities" else "entity_id, version"
        for col in cols:
            for row in conn.execute(
                    f"SELECT {key}, {col} FROM {table} "
                    f"WHERE {col} IS NOT NULL").fetchall():
                new = to_id(row[-1])
                if new != row[-1]:
                    where = ("id=?" if table == "authored_entities"
                             else "entity_id=? AND version=?")
                    conn.execute(f"UPDATE {table} SET {col}=? WHERE {where}",
                                 [new, *row[:-1]])
    for ent, ver, payload in conn.execute(
            "SELECT entity_id, version, CAST(payload AS VARCHAR) "
            "FROM authored_entity_versions").fetchall():
        try:
            data = json.loads(payload)
        except (TypeError, ValueError):
            continue
        if isinstance(data, dict) and data.get("authored_by"):
            new = to_id(data["authored_by"])
            if new != data["authored_by"]:
                data["authored_by"] = new
                conn.execute(
                    "UPDATE authored_entity_versions SET payload=? "
                    "WHERE entity_id=? AND version=?",
                    [json.dumps(data), ent, ver])


register_migration(29, "authorship as user ids (authored layer)",
                   _m029_authors_to_ids, dbs=("assessments",))

_register_global_migrations()


# ── identifiers ──────────────────────────────────────────────────────────────

def mint_id(conn, kind: str) -> str:
    """A new identifier for an authored entity.

    Two identifier schemes landed at once — NA-04's ``uke:``/``uker:`` entity
    ids (store lane) and NF-12's ``PK…``/``PR…`` Ponder-minted ids (Phase 3).
    The owner resolved it on 2026-12-11: **NF-12 is canonical and the NA-04
    forms are kept as aliases that still resolve.** ``mint_canonical_id``
    allocates the NF-12 id and writes the NA-04 alias beside it, so this
    module has one minting path and ``backend.sources.forking`` is handed an
    id it recognises.
    """
    from backend.store.entity_ids import mint_canonical_id

    return mint_canonical_id(conn, kind)


def etag_for(entity_id: str, version: int, payload: dict) -> str:
    """A strong validator over the stored bytes, not over a timestamp.

    A timestamp-derived etag collides whenever two edits land inside its
    resolution, which is exactly the case this value exists to separate.
    """
    body = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                      default=str).encode("utf-8")
    digest = hashlib.sha256(body).hexdigest()[:16]
    return f'"{entity_id}.{version}.{digest}"'


# ── the store ────────────────────────────────────────────────────────────────

class AuthoredStore:
    """Versioned CRUD over an existing DuckDB connection."""

    def __init__(self, store) -> None:
        self.store = store
        self.conn = store.conn
        ensure_authored_tables(self.conn)

    # ── create ───────────────────────────────────────────────────────────

    def create(self, *, kind: str, payload: dict, by: str = "",
               derived_from: str | None = None,
               entity_id: str | None = None,
               change_note: str = "") -> dict:
        if kind not in KINDS:
            raise ValueError(f"unknown authored kind: {kind}")
        entity_id = entity_id or mint_id(self.conn, kind)
        now = datetime.now(UTC)
        etag = etag_for(entity_id, 1, payload)
        self.conn.execute(
            "INSERT INTO authored_entities (id,kind,current_ver,created_at,"
            "created_by,derived_from) VALUES (?,?,?,?,?,?)",
            [entity_id, kind, 1, now, by or None, derived_from])
        self.conn.execute(
            "INSERT INTO authored_entity_versions (entity_id,version,payload,"
            "etag,created_at,created_by,change_note) VALUES (?,?,?,?,?,?,?)",
            [entity_id, 1, json.dumps(payload, default=str), etag, now,
             by or None, change_note or "created"])
        log.info("authored %s %s created", kind, entity_id)
        return self.get(entity_id)

    # ── read ─────────────────────────────────────────────────────────────

    def _row(self, entity_id: str) -> tuple | None:
        return self.conn.execute(
            "SELECT id,kind,current_ver,CAST(created_at AS VARCHAR),created_by,"
            "derived_from,CAST(deleted_at AS VARCHAR),deleted_by "
            "FROM authored_entities WHERE id=?", [entity_id]).fetchone()

    def get(self, entity_id: str, *, include_deleted: bool = False) -> dict:
        row = self._row(entity_id)
        if not row:
            raise NotFound(f"No authored entity {entity_id}")
        if row[6] and not include_deleted:
            raise NotFound(f"Authored entity {entity_id} was deleted")
        return self._payload_of(row, int(row[2]))

    def get_version(self, entity_id: str, version: int) -> dict:
        row = self._row(entity_id)
        if not row:
            raise NotFound(f"No authored entity {entity_id}")
        return self._payload_of(row, int(version))

    def _payload_of(self, row, version: int) -> dict:
        ver = self.conn.execute(
            "SELECT payload,etag,CAST(created_at AS VARCHAR),created_by,"
            "change_note FROM authored_entity_versions WHERE entity_id=? "
            "AND version=?", [row[0], int(version)]).fetchone()
        if not ver:
            raise NotFound(f"No version {version} of {row[0]}")
        payload = json.loads(ver[0]) if isinstance(ver[0], str) else ver[0]
        return {
            "id": row[0],
            "kind": row[1],
            "version": int(version),
            "current_version": int(row[2]),
            "is_current": int(version) == int(row[2]),
            "etag": ver[1],
            "payload": payload,
            "created_at": str(row[3]),
            "created_by": row[4] or "",
            "derived_from": row[5] or "",
            "deleted": bool(row[6]),
            "deleted_at": str(row[6]) if row[6] else "",
            "deleted_by": row[7] or "",
            "version_created_at": str(ver[2]),
            "version_created_by": ver[3] or "",
            "change_note": ver[4] or "",
            "used_in_aops": self.usage_count(row[0]),
        }

    def versions(self, entity_id: str) -> list[dict]:
        """Every version, oldest first. Version n stays readable after an edit."""
        if not self._row(entity_id):
            raise NotFound(f"No authored entity {entity_id}")
        rows = self.conn.execute(
            "SELECT version,etag,CAST(created_at AS VARCHAR),created_by,"
            "change_note FROM authored_entity_versions WHERE entity_id=? "
            "ORDER BY version", [entity_id]).fetchall()
        return [{"version": int(r[0]), "etag": r[1], "created_at": str(r[2]),
                 "created_by": r[3] or "", "change_note": r[4] or ""}
                for r in rows]

    def list(self, *, kind: str | None = None, ids: list[str] | None = None,
             include_deleted: bool = False) -> list[dict]:
        """Summary rows. One query, whatever the number of entities."""
        sql = ("SELECT e.id,e.kind,e.current_ver,CAST(e.created_at AS VARCHAR),"
               "e.created_by,e.derived_from,CAST(e.deleted_at AS VARCHAR),"
               "(SELECT COUNT(*) FROM authored_usage u WHERE u.entity_id=e.id) "
               "FROM authored_entities e")
        where, args = [], []
        if kind:
            where.append("e.kind=?")
            args.append(kind)
        if not include_deleted:
            where.append("e.deleted_at IS NULL")
        if ids is not None:
            if not ids:
                return []
            where.append(f"e.id IN ({','.join('?' for _ in ids)})")
            args.extend(ids)
        if where:
            sql += " WHERE " + " AND ".join(where)
        rows = self.conn.execute(sql + " ORDER BY e.created_at DESC",
                                 args).fetchall()
        return [{"id": r[0], "kind": r[1], "current_version": int(r[2]),
                 "created_at": str(r[3]), "created_by": r[4] or "",
                 "derived_from": r[5] or "", "deleted": bool(r[6]),
                 "used_in_aops": int(r[7] or 0)} for r in rows]

    # ── update ───────────────────────────────────────────────────────────

    def update(self, entity_id: str, *, payload: dict, if_match: str | None,
               by: str = "", change_note: str = "") -> dict:
        """A new version, or a refusal naming which version the caller missed.

        The compare-and-swap is the INSERT itself. Reading the current version
        and then writing ``current + 1`` is a check-then-act that two requests
        pass together; the primary key on ``(entity_id, version)`` makes the
        loser fail in the database, which is the only place both can be seen.
        """
        if if_match is None or not str(if_match).strip():
            raise PreconditionRequired(
                "An edit must say which version it is based on. Send the "
                "If-Match header with the etag you read.")
        row = self._row(entity_id)
        if not row:
            raise NotFound(f"No authored entity {entity_id}")
        if row[6]:
            raise NotFound(f"Authored entity {entity_id} was deleted")
        current = int(row[2])
        current_etag = self.conn.execute(
            "SELECT etag FROM authored_entity_versions WHERE entity_id=? AND "
            "version=?", [entity_id, current]).fetchone()
        held = str(if_match).strip()
        if current_etag and held not in (current_etag[0], current_etag[0].strip('"')):
            raise VersionConflict(
                f"This {row[1].upper()} has moved on since you loaded it: you "
                f"edited a version that is no longer current (now version "
                f"{current}). Reload it, re-apply your change and save again.")
        new_version = current + 1
        etag = etag_for(entity_id, new_version, payload)
        now = datetime.now(UTC)
        try:
            self.conn.execute(
                "INSERT INTO authored_entity_versions (entity_id,version,"
                "payload,etag,created_at,created_by,change_note) "
                "VALUES (?,?,?,?,?,?,?)",
                [entity_id, new_version, json.dumps(payload, default=str),
                 etag, now, by or None, change_note or "edited"])
        except Exception as exc:            # noqa: BLE001 — the losing writer
            raise VersionConflict(
                f"Another edit of this {row[1].upper()} was saved while yours "
                f"was in flight (version {new_version} was taken). Reload it, "
                f"re-apply your change and save again.") from exc
        self.conn.execute(
            "UPDATE authored_entities SET current_ver=? WHERE id=?",
            [new_version, entity_id])
        log.info("authored %s %s edited to version %d", row[1], entity_id,
                 new_version)
        return self.get(entity_id)

    # ── fork (NH-11 / OD-14) ─────────────────────────────────────────────

    def fork(self, entity_id: str, *, by: str = "",
             change_note: str = "") -> dict:
        """A new entity carrying this one's content and naming its parent.

        Forking an authored entity, not an AOP-Wiki one: the AOP-Wiki case is
        ``backend.sources.forking`` (NH-11), which re-identifies the structure
        before it reaches this store. Both end here, which is why
        ``derived_from`` is a column and not a flag.
        """
        source = self.get(entity_id, include_deleted=True)
        return self.create(kind=source["kind"], payload=source["payload"],
                           by=by, derived_from=entity_id,
                           change_note=change_note or f"forked from {entity_id}")

    # ── delete ───────────────────────────────────────────────────────────

    def soft_delete(self, entity_id: str, *, by: str = "") -> dict:
        row = self._row(entity_id)
        if not row:
            raise NotFound(f"No authored entity {entity_id}")
        users = self.aops_using(entity_id)
        if users:
            raise EntityInUse(
                f"This {row[1].upper()} is used by {len(users)} AOP"
                f"{'s' if len(users) != 1 else ''} "
                f"({', '.join(users[:5])}). Remove it from them first — "
                f"deleting it here would leave those AOPs pointing at nothing.")
        self.conn.execute(
            "UPDATE authored_entities SET deleted_at=?, deleted_by=? WHERE id=?",
            [datetime.now(UTC), by or None, entity_id])
        log.info("authored %s %s soft-deleted by %s", row[1], entity_id, by)
        return {"id": entity_id, "deleted": True,
                "versions_kept": len(self.versions(entity_id))}

    def restore(self, entity_id: str) -> dict:
        self.conn.execute(
            "UPDATE authored_entities SET deleted_at=NULL, deleted_by=NULL "
            "WHERE id=?", [entity_id])
        return self.get(entity_id)

    # ── use by AOPs (NA-07, NH-16) ───────────────────────────────────────

    def record_use(self, *, entity_id: str, aop_eval_id: str,
                   used_version: int) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO authored_usage (entity_id,aop_eval_id,"
            "used_ver) VALUES (?,?,?)",
            [entity_id, aop_eval_id, int(used_version)])

    def clear_uses(self, aop_eval_id: str) -> None:
        self.conn.execute("DELETE FROM authored_usage WHERE aop_eval_id=?",
                          [aop_eval_id])

    def aops_using(self, entity_id: str) -> list[str]:
        rows = self.conn.execute(
            "SELECT aop_eval_id FROM authored_usage WHERE entity_id=? "
            "ORDER BY aop_eval_id", [entity_id]).fetchall()
        return [r[0] for r in rows]

    def usage_count(self, entity_id: str) -> int:
        row = self.conn.execute(
            "SELECT COUNT(*) FROM authored_usage WHERE entity_id=?",
            [entity_id]).fetchone()
        return int(row[0] or 0)

    def sync_uses(self, record) -> int:
        """Record which authored entities this AOP uses, at which version.

        Called when an AOP record is saved. Rewritten rather than merged: an
        element removed from the AOP must stop counting as a use, or the
        entity can never be deleted again and nobody can see why.
        """
        refs = record.authored_refs() if hasattr(record, "authored_refs") else []
        self.clear_uses(record.id)
        for ref in refs:
            self.record_use(entity_id=ref["entity_id"], aop_eval_id=record.id,
                            used_version=ref["version"])
        return len(refs)

    def stale_in(self, record) -> list[dict]:
        """The AOP's authored elements whose entity has a newer version."""
        refs = record.authored_refs() if hasattr(record, "authored_refs") else []
        current = self.current_versions([r["entity_id"] for r in refs])
        return record.stale_authored(current)

    def current_versions(self, entity_ids: list[str]) -> dict[str, int]:
        """Current version of each id, in ONE query.

        The stale-version flag is drawn per key event and per relationship on
        an AOP screen; a lookup per element would make the number of queries a
        function of how large the pathway is.
        """
        if not entity_ids:
            return {}
        marks = ",".join("?" for _ in entity_ids)
        rows = self.conn.execute(
            f"SELECT id,current_ver FROM authored_entities WHERE id IN ({marks})",
            list(entity_ids)).fetchall()
        return {r[0]: int(r[1]) for r in rows}
