"""
Storage for AOP evaluations.

Two tables, in the same JSON-payload pattern as ``evaluations``:

``aop_evaluations``
    one row per assembled AOP, versioned per ``aop_id``.
``aop_ker_links``
    which relationships an AOP contains, in order, with the adjacency the AOP
    declares for each and the ``evaluations`` row that assessed it.

**Each KER inside an AOP stays an ordinary ``evaluations`` row.** The link table
holds the membership, not the assessment: a relationship assessed as part of an
AOP appears in PonderDB, in the statement bank and in the KER network graph
exactly as a standalone assessment does, and can be opened on its own KER page.
That is deliberate and is why the link table is the only new relational
structure.

The DDL is written as a numbered migration (``MIGRATIONS``) so the migration
runner being added to ``db.py`` this round can adopt it without rewriting it;
``ensure_aop_tables`` applies the same statements idempotently in the meantime.
"""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime

from backend.models.aop import AopEvaluationRecord, AopKerLink

log = logging.getLogger(__name__)


#: ``(number, name, sql)``. Append-only: a number is never reused and a shipped
#: statement is never edited, because a database that has already applied it
#: will not apply it again.
MIGRATIONS: tuple[tuple[int, str, str], ...] = (
    (1, "aop_evaluations", """
CREATE TABLE IF NOT EXISTS aop_evaluations (
    id             VARCHAR PRIMARY KEY,
    aop_id         VARCHAR NOT NULL,
    version        INTEGER NOT NULL,
    snapshot_ver   VARCHAR NOT NULL,
    payload        JSON NOT NULL,          -- full AopEvaluationRecord JSON
    created_at     TIMESTAMPTZ NOT NULL,
    UNIQUE (aop_id, version)
);
"""),
    (2, "aop_ker_links", """
CREATE TABLE IF NOT EXISTS aop_ker_links (
    aop_eval_id    VARCHAR NOT NULL,
    ker_id         VARCHAR NOT NULL,
    evaluation_id  VARCHAR,                -- the ordinary evaluations row, once assessed
    order_index    INTEGER NOT NULL DEFAULT 0,
    adjacency      VARCHAR NOT NULL,       -- 'adjacent' | 'non-adjacent'; never defaulted
    PRIMARY KEY (aop_eval_id, ker_id)
);
"""),
)

AOP_DDL: str = "\n".join(sql for _n, _name, sql in MIGRATIONS)


def ensure_aop_tables(conn) -> None:
    """Create the AOP tables if they are absent. Idempotent; safe on every open."""
    conn.execute(AOP_DDL)


#: Where this module's migrations sit in the store-wide numbering. Migrations
#: 1-3 belong to ``db.py`` (post-creation columns, the content-addressed JATS
#: cache, the corpus manifest), so the AOP tables enter as 4 and 5.
_GLOBAL_MIGRATION_BASE = 3


def _register_global_migrations() -> None:
    """Hand this module's DDL to the store-wide migration runner.

    The AOP tables are applied as recorded migrations rather than as an
    unconditional ``CREATE TABLE IF NOT EXISTS`` on every open, so a database
    carries evidence of having them and a future key change can be expressed.
    Imported lazily: ``db.py`` reaches this module through
    ``MIGRATION_MODULES``, and importing it eagerly would close that loop.
    """
    from backend.store.db import register_migration
    from backend.store.catalogue_map import ASSESSMENTS

    for number, name, sql in MIGRATIONS:
        def _apply(conn, _sql: str = sql) -> None:
            conn.execute(_sql)

        register_migration(
            _GLOBAL_MIGRATION_BASE + number, f"{name} (AOP layer)", _apply,
            dbs=(ASSESSMENTS,))


_register_global_migrations()


class AopStore:
    """AOP persistence over an existing DuckDB connection.

    Wraps a :class:`backend.store.db.CausalityStore` rather than subclassing it:
    the AOP layer calls the KER engine and never replaces it, and the same
    separation in the store keeps a KER row reachable without going through an
    AOP.
    """

    def __init__(self, store) -> None:
        self.store = store
        ensure_aop_tables(self.conn)

    @property
    def conn(self):
        """The calling thread's cursor, resolved per call (CS-03).

        Binding ``self.conn = store.conn`` once in ``__init__`` would hand every
        later caller the cursor of whichever thread happened to construct the
        AopStore, which is the shared-connection defect with an extra step. The
        property defers to ``CausalityStore.conn``, so an AopStore built on the
        event loop and used inside ``asyncio.to_thread`` is still correct.
        """
        return self.store.conn

    def _forms(self, entity_id: str) -> list[str]:
        """Every stored spelling of an id (``PA0003``, its ``user:`` alias, ...)."""
        from backend.store.entity_ids import equivalent_ids
        return equivalent_ids(self.conn, str(entity_id)) or [str(entity_id)]

    def _in(self, entity_id: str) -> tuple[str, list[str]]:
        forms = self._forms(entity_id)
        return ",".join("?" * len(forms)), forms

    # ── versions ──────────────────────────────────────────────────────────────

    def next_version(self, aop_id: str) -> int:
        marks, forms = self._in(aop_id)
        row = self.conn.execute(
            f"SELECT COALESCE(MAX(version), 0) FROM aop_evaluations "
            f"WHERE aop_id IN ({marks})", forms).fetchone()
        return int(row[0] or 0) + 1

    # ── write ─────────────────────────────────────────────────────────────────

    def save(self, record: AopEvaluationRecord) -> None:
        """Insert a new AOP evaluation, or overwrite the stored payload of one.

        Overwriting is the normal case here, unlike on the KER side: the record
        is created with every link pending and is then written again after each
        relationship is assessed and after each recompute. The VERSION is what
        separates two assessments of the same AOP; the payload of one version is
        the current state of that assembly.
        """
        existing = self.conn.execute(
            "SELECT 1 FROM aop_evaluations WHERE id=?", [record.id]).fetchone()
        record.last_recomputed_at = datetime.now(UTC)
        if existing:
            self.conn.execute(
                "UPDATE aop_evaluations SET payload=?, snapshot_ver=? WHERE id=?",
                [record.model_dump_json(), record.snapshot_version, record.id])
        else:
            taken = self.conn.execute(
                "SELECT 1 FROM aop_evaluations WHERE aop_id=? AND version=?",
                [record.aop_id, record.version]).fetchone()
            if taken:
                moved = self.next_version(record.aop_id)
                log.warning("Version %s of AOP %s was taken; storing as version %s.",
                            record.version, record.aop_id, moved)
                record.version = moved
            self.conn.execute(
                "INSERT INTO aop_evaluations (id,aop_id,version,snapshot_ver,"
                "payload,created_at) VALUES (?,?,?,?,?,?)",
                [record.id, record.aop_id, record.version, record.snapshot_version,
                 record.model_dump_json(), record.created_at])
        self._sync_links(record)
        self._sync_authored_uses(record)
        log.info("Saved AOP evaluation %s (AOP %s v%s, %d/%d relationships assessed)",
                 record.id, record.aop_id, record.version,
                 record.n_done(), len(record.ker_links))

    def _sync_authored_uses(self, record: AopEvaluationRecord) -> None:
        """Keep ``authored_usage`` in step with what this AOP uses (NA-07).

        Here rather than in the route, because every writer of an AOP record
        goes through ``save`` and only some of them go through a route. The
        import is local: the authored layer reads this module's tables, and an
        import at module scope would close the loop.
        """
        try:
            from backend.store.authored_db import AuthoredStore
        except ImportError:                     # pragma: no cover - layer absent
            return
        try:
            AuthoredStore(self.store).sync_uses(record)
        except Exception as exc:                # noqa: BLE001
            # A failure to index a use must not lose the AOP that was being
            # saved; it is reported and the save stands.
            log.warning("could not sync authored uses for %s: %s",
                        record.id, exc)

    def _sync_links(self, record: AopEvaluationRecord) -> None:
        self.conn.execute("DELETE FROM aop_ker_links WHERE aop_eval_id=?", [record.id])
        for link in record.ker_links:
            self.conn.execute(
                "INSERT INTO aop_ker_links (aop_eval_id,ker_id,evaluation_id,"
                "order_index,adjacency) VALUES (?,?,?,?,?)",
                [record.id, link.ker_id, link.evaluation_id, link.order_index,
                 link.adjacency.value])

    # ── read ──────────────────────────────────────────────────────────────────

    def resolve_eval_id(self, value: str) -> str:
        """The evaluation row id for ``value``, which may be an AOP id instead.

        A row id is returned as is. A ``PA`` code or its ``user:`` alias names
        the AOP, not one assembly of it, so it resolves to the latest version.
        An unknown value comes back unchanged and finds nothing downstream.
        """
        text = str(value or "")
        if self.conn.execute("SELECT 1 FROM aop_evaluations WHERE id=?",
                             [text]).fetchone():
            return text
        marks, forms = self._in(text)
        row = self.conn.execute(
            f"SELECT id FROM aop_evaluations WHERE aop_id IN ({marks}) "
            f"ORDER BY version DESC LIMIT 1", forms).fetchone()
        return row[0] if row else text

    def get(self, aop_eval_id: str) -> AopEvaluationRecord | None:
        aop_eval_id = self.resolve_eval_id(aop_eval_id)
        row = self.conn.execute(
            "SELECT payload FROM aop_evaluations WHERE id=?", [aop_eval_id]).fetchone()
        return AopEvaluationRecord.model_validate_json(row[0]) if row else None

    def list_for_aop(self, aop_id: str) -> list[AopEvaluationRecord]:
        marks, forms = self._in(aop_id)
        rows = self.conn.execute(
            f"SELECT payload FROM aop_evaluations WHERE aop_id IN ({marks}) "
            f"ORDER BY version", forms).fetchall()
        return [AopEvaluationRecord.model_validate_json(r[0]) for r in rows]

    def list_all(self) -> list[dict]:
        """Summary rows for the AOP list, without loading every payload in full."""
        # created_at is CAST here for the same reason it is in
        # ``CausalityStore.list_all_evaluations``: DuckDB needs pytz to hand a
        # TIMESTAMPTZ back to Python, and this listing must not depend on it.
        rows = self.conn.execute(
            "SELECT id, aop_id, version, payload, CAST(created_at AS VARCHAR) "
            "FROM aop_evaluations ORDER BY created_at DESC").fetchall()
        out: list[dict] = []
        for eval_id, aop_id, version, payload, created_at in rows:
            data = json.loads(payload) if isinstance(payload, str) else (payload or {})
            links = data.get("ker_links", []) or []
            out.append({
                "id": eval_id,
                "aop_id": aop_id,
                "title": data.get("title", ""),
                "version": version,
                "created_at": str(created_at),
                "n_kers": len(links),
                "n_done": sum(1 for link in links
                              if link.get("status") == "done" and link.get("evaluation_id")),
            })
        return out

    def links(self, aop_eval_id: str) -> list[dict]:
        """The link rows as stored, for anything that needs them relationally."""
        rows = self.conn.execute(
            "SELECT ker_id, evaluation_id, order_index, adjacency FROM aop_ker_links "
            "WHERE aop_eval_id=? ORDER BY order_index", [aop_eval_id]).fetchall()
        return [{"ker_id": r[0], "evaluation_id": r[1], "order_index": r[2],
                 "adjacency": r[3]} for r in rows]

    def aops_containing_ker(self, ker_id: str) -> list[dict]:
        """Which stored AOP assemblies contain this relationship, and how.

        The answer a KER page needs in order to say "this relationship is
        non-adjacent in AOP 42": adjacency is a property of the membership, so
        it can only be answered from here.
        """
        marks, forms = self._in(ker_id)
        rows = self.conn.execute(
            "SELECT l.aop_eval_id, e.aop_id, l.adjacency, l.evaluation_id "
            "FROM aop_ker_links l JOIN aop_evaluations e ON e.id = l.aop_eval_id "
            f"WHERE l.ker_id IN ({marks})", forms).fetchall()
        return [{"aop_eval_id": r[0], "aop_id": r[1], "adjacency": r[2],
                 "evaluation_id": r[3]} for r in rows]

    def link_for(self, aop_eval_id: str, ker_id: str) -> AopKerLink | None:
        record = self.get(aop_eval_id)
        return record.link(ker_id) if record else None
