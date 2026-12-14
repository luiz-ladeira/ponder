"""
DuckDB causality store.
- Evaluations: shared, versioned, immutable records.
- UserValidations: private per (evaluation_id, user_session).
- GroundedStatements: stored per evaluation; status is mutable via validations.
"""

from __future__ import annotations

import json
import logging
import os
import threading
import weakref
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import duckdb

from backend.models import (
    EvaluationRecord,
    GroundedStatement,
    StatementStatus,
    UserValidation,
)
from backend.store.digest import jats_digest

log = logging.getLogger(__name__)

DDL = """
CREATE TABLE IF NOT EXISTS evaluations (
    id             VARCHAR PRIMARY KEY,
    ker_id         VARCHAR NOT NULL,
    version        INTEGER NOT NULL,
    snapshot_ver   VARCHAR NOT NULL,
    is_canonical   BOOLEAN NOT NULL DEFAULT FALSE,
    payload        JSON NOT NULL,          -- full EvaluationRecord JSON
    created_at     TIMESTAMPTZ NOT NULL,
    UNIQUE (ker_id, version)
);

-- NA-09: a statement is about a SUBJECT, which is a relationship or a key
-- event. The foreign key to evaluations is gone: it made "about a KER" the only
-- thing a statement could be, and a key-event statement had nowhere to go.
-- evaluation_id stays, and stays populated for every KER statement, because
-- every query and every export reads it.
CREATE TABLE IF NOT EXISTS grounded_statements (
    id              VARCHAR PRIMARY KEY,
    evaluation_id   VARCHAR,               -- the KER assessment, when there is one
    subject_kind    VARCHAR NOT NULL DEFAULT 'ker',   -- 'ker' | 'ke'
    subject_id      VARCHAR NOT NULL DEFAULT '',      -- the KER id or the KE id
    consideration   VARCHAR NOT NULL,
    status          VARCHAR NOT NULL DEFAULT 'pending',
    payload         JSON NOT NULL,         -- full GroundedStatement JSON
    public_id       VARCHAR                -- readable, reuse-stable code (statement_ids)
);

-- One sequence per public_id prefix (direction + topic + paper type). The table
-- IS the allocator: a code is handed out once and never re-issued, which a hash
-- of the content could not guarantee.
CREATE TABLE IF NOT EXISTS statement_id_seq (
    prefix          VARCHAR PRIMARY KEY,
    next_value      INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS user_validations (
    id              VARCHAR PRIMARY KEY,
    evaluation_id   VARCHAR NOT NULL,
    user_session    VARCHAR NOT NULL,
    statement_id    VARCHAR NOT NULL,
    action          VARCHAR NOT NULL,      -- 'accepted' | 'rejected'
    rationale       VARCHAR,
    timestamp       TIMESTAMPTZ NOT NULL
);

-- The JATS cache is CONTENT-ADDRESSED: one row per (paper, body), not per
-- paper. PMC revises open-access full text, and an evaluation is grounded in
-- the exact bytes it read, so a later fetch must add a revision instead of
-- overwriting the body an earlier evaluation was grounded against (which a
-- PRIMARY KEY on pmcid alone made it do, silently). jats_sha256 is
-- store.digest.jats_digest of jats_xml — the same digest the full-text fetch
-- records in EvaluationRecord.corpus_digest.
CREATE TABLE IF NOT EXISTS pmcid_cache (
    pmcid           VARCHAR NOT NULL,
    jats_sha256     VARCHAR NOT NULL,      -- content address of jats_xml
    jats_xml        VARCHAR NOT NULL,      -- raw XML text
    fetched_at      TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (pmcid, jats_sha256)
);

-- Cross-evaluation statement bank: a reusable, mechanism-searchable knowledge
-- base of every originally-grounded statement (origin='epmc'), denormalised with
-- the KER context + mechanism needed to reuse it in a later assessment. Reused
-- copies (origin='bank') are NOT re-banked. validation_status mirrors
-- grounded_statements.status ('pending'=unvalidated, 'accepted'=human-validated,
-- 'rejected'=human-rejected; rejected statements are never reused).
CREATE TABLE IF NOT EXISTS statement_bank (
    statement_id      VARCHAR PRIMARY KEY,
    evaluation_id     VARCHAR NOT NULL,
    ker_id            VARCHAR NOT NULL,
    upstream_title    VARCHAR,
    downstream_title  VARCHAR,
    consideration     VARCHAR NOT NULL,
    claim             VARCHAR NOT NULL,
    supports          BOOLEAN NOT NULL,
    study_type        VARCHAR,
    pmcid             VARCHAR,
    mechanism         VARCHAR,               -- KER mechanism rationale (for similarity match)
    validation_status VARCHAR NOT NULL DEFAULT 'pending',
    payload           JSON NOT NULL,         -- full GroundedStatement JSON (carries the span)
    created_at        TIMESTAMPTZ NOT NULL,
    public_id         VARCHAR,               -- readable code, stable across reuse
    pmid              VARCHAR                -- so the bank can link straight to PubMed
);
"""


CORPUS_MANIFEST_DDL = """-- The corpus an evaluation was built from, one row per retrieval candidate
-- (not per paper read): which search arm produced it, where its full text got
-- to, and the content address of the body that was chunked. A candidate the
-- run never reached is a row with fulltext_status='not_attempted' — the
-- distinction between "no open-access body" and "the cap stopped first" is
-- exactly what a reader cannot otherwise recover.
CREATE TABLE IF NOT EXISTS corpus_manifest (
    evaluation_id   VARCHAR NOT NULL,
    rank            INTEGER NOT NULL,      -- position in the fetch-ordered pool
    source          VARCHAR NOT NULL,      -- search arm: epmc-search | epmc-bp-relaxed | epmc-axis
    pmcid           VARCHAR,
    pmid            VARCHAR,
    doi             VARCHAR,
    fulltext_status VARCHAR NOT NULL,      -- retrieved | no_fulltext | unrenderable | upstream_error | not_attempted
    fetched_at      TIMESTAMPTZ,
    jats_sha256     VARCHAR,
    paragraph_count INTEGER
);
"""


# ── Schema version and numbered migrations ────────────────────────────────────
#
# Every change made to a database after its creation is a NUMBERED migration:
# an idempotent function over the open connection, plus a row in ``schema_meta``
# recording that it ran. What stood here before was a hard-coded list of
# (table, column, type) triples replayed with ADD COLUMN IF NOT EXISTS on every
# open. It could express nothing else — no type change, no key change, no
# backfill, no drop — and it swallowed every failure into ``log.debug``, so a
# migration that did not apply was invisible. With no recorded version an older
# and a newer database were also indistinguishable at open time.
#
# Adding one: write the function, then call ``register_migration()`` at import
# time from the module that owns it and name that module in
# ``MIGRATION_MODULES``. Appending never requires editing an existing entry, so
# two lanes can add tables without touching each other's migrations.

SCHEMA_META_DDL = """
CREATE TABLE IF NOT EXISTS schema_meta (
    version     INTEGER PRIMARY KEY,
    applied_at  TIMESTAMPTZ NOT NULL,
    description VARCHAR NOT NULL
);
"""

#: Modules that register further migrations at import time. Imported once, in
#: order, before the pending migrations are applied.
MIGRATION_MODULES: tuple[str, ...] = (
    "backend.store.aop_db",        # migrations 4-5: aop_evaluations, aop_ker_links
    "backend.store.entities_db",   # migration 6: project_items, membership (NA-05)
    "backend.store.entity_ids",    # migration 7: entity_aliases (NA-04)
    "backend.store.ontology_db",   # migrations 8-9: ontology tables, ke_component
    "backend.store.catalogue_db",  # migrations 10-11: methods catalogue (NM-11..14)
    "backend.store.entity_xrefs",  # migration 12: cross-source crosswalk (NA-24)
    "backend.store.polymorphic_statements",  # migration 13: KE statements (NA-09)
    "backend.store.authored_db",   # migration 14: authored KEs and KERs (NA-06)
    "backend.store.ke_db",         # migration 15: ke_evaluations (NA-10)
    "backend.store.ponder_snapshots",  # migration 16: ponder_snapshots (NH-09)
    "backend.store.methods_db",    # migrations 17-23: KE-to-methods catalogue (NM-03)
    "backend.store.annotations_db",  # migrations 24-26: terms, stressors, retired ids (7G)
    # 27 is RESERVED for NRL-03's build-identity columns (owner decision D-10).
    # It was 6 until the merge: the owner's resolution gives 6 to the entities
    # layer, so the reservation moved to the end of the numbering rather than
    # leaving a gap two lanes would race for. It is not registered here; the
    # runner applies what it is given and a reserved number is simply unused.
)


class SchemaVersionTooNew(RuntimeError):
    """The database records a schema version this code does not know.

    Raised instead of opening it: the newer schema may have re-keyed or dropped
    something this code still reads, and a half-understood database is worse
    than a refused one.
    """


class MigrationError(RuntimeError):
    """A numbered migration failed; its version is NOT recorded as applied."""


@dataclass(frozen=True)
class Migration:
    """One numbered, idempotent schema change."""
    version: int
    description: str
    apply: Callable[[Any], None]


_MIGRATIONS: list[Migration] = []


def register_migration(
    version: int, description: str, apply: Callable[[Any], None],
) -> Migration:
    """Register a numbered migration, keeping the list ordered by version."""
    clash = next((m for m in _MIGRATIONS if m.version == version), None)
    if clash is not None:
        raise ValueError(
            f"schema migration {version} is already registered ({clash.description!r}); "
            "pick the next free version rather than renumbering an applied one."
        )
    mig = Migration(version=version, description=description, apply=apply)
    _MIGRATIONS.append(mig)
    _MIGRATIONS.sort(key=lambda m: m.version)
    return mig


_MIGRATION_MODULES_LOADED = False


def load_migration_modules() -> None:
    """Import every module in ``MIGRATION_MODULES``, once.

    This must happen **before any version arithmetic**, not merely before the
    migrations run. ``code_schema_version()`` is the ceiling a database is
    refused against, so a migration registered by an extension module has to be
    known at that comparison. Importing the modules late — inside ``_migrate()``
    only — made a database this very code had migrated to version 5 unopenable
    on its next start: the first open saw ceiling 3, applied 1-5 and stamped 5,
    and every open afterwards compared 5 against a ceiling of 3 and raised
    ``SchemaVersionTooNew``.
    """
    global _MIGRATION_MODULES_LOADED
    if _MIGRATION_MODULES_LOADED:
        return
    # Set before importing: an extension module imports this one to call
    # register_migration(), and must not re-enter the loop.
    _MIGRATION_MODULES_LOADED = True
    import importlib
    for module in MIGRATION_MODULES:
        importlib.import_module(module)


def code_schema_version(migrations: list[Migration] | None = None) -> int:
    """The highest migration version this code knows how to apply."""
    if migrations is None:
        load_migration_modules()
    return max((m.version for m in (_MIGRATIONS if migrations is None else migrations)),
               default=0)


def schema_version(conn) -> int:
    """The highest migration version recorded in this database (0 when none)."""
    conn.execute(SCHEMA_META_DDL)
    row = conn.execute("SELECT max(version) FROM schema_meta").fetchone()
    return int(row[0]) if row and row[0] is not None else 0


def check_schema_version(conn, migrations: list[Migration] | None = None) -> int:
    """Refuse a database written by a newer schema than this code knows.

    Returns the recorded version so the caller can log it.
    """
    recorded = schema_version(conn)
    ceiling = code_schema_version(migrations)
    if recorded > ceiling:
        raise SchemaVersionTooNew(
            f"This database is at schema version {recorded}, but this code knows "
            f"only up to version {ceiling}. It was written by a newer Ponder; "
            "upgrade the application rather than opening it with this one."
        )
    return recorded


def run_migrations(conn, migrations: list[Migration] | None = None) -> list[int]:
    """Apply every registered migration this database has not recorded.

    Returns the versions applied (empty on a second open — the runner is a
    no-op once a version is recorded). Raises ``MigrationError`` on the first
    failure, leaving that version unrecorded, and ``SchemaVersionTooNew`` when
    the database is ahead of the code.
    """
    if migrations is None:
        load_migration_modules()
    pending = sorted(_MIGRATIONS if migrations is None else migrations,
                     key=lambda m: m.version)
    check_schema_version(conn, pending)
    recorded = {int(r[0]) for r in
                conn.execute("SELECT version FROM schema_meta").fetchall()}
    applied: list[int] = []
    for mig in pending:
        if mig.version in recorded:
            continue
        try:
            mig.apply(conn)
        except Exception as exc:
            raise MigrationError(
                f"schema migration {mig.version} ({mig.description}) failed: {exc}"
            ) from exc
        conn.execute(
            "INSERT INTO schema_meta (version, applied_at, description) VALUES (?,?,?)",
            [mig.version, datetime.now(timezone.utc), mig.description],
        )
        applied.append(mig.version)
    return applied


def _table_columns(conn, table: str) -> set[str]:
    """Column names of ``table``; an empty set when it does not exist."""
    try:
        rows = conn.execute(f"PRAGMA table_info('{table}')").fetchall()
    except Exception as exc:   # noqa: BLE001 — an absent table has no columns
        log.debug("table_info(%s) unavailable: %s", table, exc)
        return set()
    return {str(r[1]) for r in rows}


def _m001_post_creation_columns(conn) -> None:
    """Columns added to their tables after those tables had shipped.

    This is the pre-D-01 ALTER set, unchanged, so a database created before
    schema versioning existed adopts the new mechanism without being rebuilt.
    """
    for table, column, coltype in (
        ("grounded_statements", "public_id", "VARCHAR"),
        ("statement_bank", "public_id", "VARCHAR"),
        ("statement_bank", "pmid", "VARCHAR"),
        # Tenancy. Nullable on purpose: every row written before accounts
        # existed belongs to the Legacy project, and _seed_admin assigns it
        # rather than a DEFAULT, so the backfill is visible in one place.
        ("evaluations", "project_id", "VARCHAR"),
        # Per-user model choice; NULL means the installation default.
        ("users", "preferred_model", "VARCHAR"),
        ("users", "preferred_preset", "VARCHAR"),
        ("projects", "public_id", "VARCHAR"),
    ):
        conn.execute(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {column} {coltype}")


def _m002_content_address_jats_cache(conn) -> None:
    """Re-key ``pmcid_cache`` to (pmcid, jats_sha256) and backfill the digests.

    Rows are hashed one at a time rather than in a single SELECT: a cache holds
    whole JATS bodies, and reading every one of them into memory to migrate a
    key would make the upgrade itself the heaviest thing the process ever did.
    """
    if "jats_sha256" in _table_columns(conn, "pmcid_cache"):
        return   # fresh database: the DDL already created the keyed shape
    # Hash in place first, then re-key in SQL. Only jats_xml crosses into
    # Python: DuckDB 2.0 needs pytz to convert a TIMESTAMPTZ and pytz is not a
    # declared dependency, so a migration that read fetched_at back would fail
    # on exactly the installations it has to run on.
    conn.execute("ALTER TABLE pmcid_cache ADD COLUMN IF NOT EXISTS jats_sha256 VARCHAR")
    pmcids = [r[0] for r in conn.execute(
        "SELECT pmcid FROM pmcid_cache WHERE jats_sha256 IS NULL").fetchall()]
    for pmcid in pmcids:
        row = conn.execute(
            "SELECT jats_xml FROM pmcid_cache WHERE pmcid=?", [pmcid]).fetchone()
        if row is None:
            continue
        conn.execute(
            "UPDATE pmcid_cache SET jats_sha256=? WHERE pmcid=?",
            [jats_digest(row[0]), pmcid],
        )
    conn.execute(
        "CREATE TABLE pmcid_cache_migrated ("
        "pmcid VARCHAR NOT NULL, jats_sha256 VARCHAR NOT NULL, "
        "jats_xml VARCHAR NOT NULL, fetched_at TIMESTAMPTZ NOT NULL, "
        "PRIMARY KEY (pmcid, jats_sha256))"
    )
    conn.execute(
        "INSERT INTO pmcid_cache_migrated (pmcid, jats_sha256, jats_xml, fetched_at) "
        "SELECT pmcid, jats_sha256, jats_xml, fetched_at FROM pmcid_cache"
    )
    conn.execute("DROP TABLE pmcid_cache")
    conn.execute("ALTER TABLE pmcid_cache_migrated RENAME TO pmcid_cache")


def _m003_corpus_manifest(conn) -> None:
    """The per-candidate corpus manifest (R-05)."""
    conn.execute(CORPUS_MANIFEST_DDL)


register_migration(
    1, "columns added to their tables after those tables shipped",
    _m001_post_creation_columns)
register_migration(
    2, "content-address the JATS cache: PRIMARY KEY (pmcid, jats_sha256)",
    _m002_content_address_jats_cache)
register_migration(
    3, "corpus_manifest: one row per retrieval candidate",
    _m003_corpus_manifest)


def _assert_prisma_flow(record) -> None:
    """Refuse to persist a record whose PRISMA flow is impossible.

    Fatal only for records written in the CURRENT key vocabulary. An older record
    being re-saved (a re-assess, a human override) may legitimately carry counts
    from a vocabulary whose stages did not line up, and refusing to save it would
    make the record uneditable — hiding the problem instead of surfacing it. Those
    are logged by ``prisma_compat.warn_flow_on_read`` when they are displayed.
    """
    try:
        from backend.store.prisma_compat import PRISMA_SCHEMA_VERSION, assert_flow_on_write
    except Exception:   # noqa: BLE001 — never block a write on the checker itself
        return
    if getattr(record, "prisma_schema_version", None) == PRISMA_SCHEMA_VERSION:
        assert_flow_on_write(record)


class CausalityStore:
    """The DuckDB store, with one cursor per calling thread (CS-03).

    ``self._conn`` is the single owning connection to the database file.
    ``self.conn`` is a **property** handing the calling thread its own
    ``_conn.cursor()``, created on first use and kept in thread-local storage.
    Every caller — the event loop, the background job's ``asyncio.to_thread``
    stages, the eight-wide full-text wave and the four nested thread pools in
    the assessor — therefore reaches the database through a cursor it does not
    share, which is DuckDB's documented remedy for a connection that is not
    thread-safe.

    It is a property rather than a renamed attribute so that the ~140
    ``store.conn.execute(...)`` call sites inside and outside this package move
    to per-thread cursors without being edited; a call site that is added later
    is correct by default. Code that genuinely needs the owning connection (the
    file-level operations: close, backup, a pre-migration copy) uses
    ``_conn`` explicitly.

    What this does NOT change: one process still holds the write lock on the
    file, so ``--workers 2`` and reading the live file from a second process
    both still fail. Cursors remove the in-process races, not the single-writer
    property of an embedded engine.
    """

    def __init__(self, db_path: str | None = None) -> None:
        path = db_path or os.getenv("DB_PATH", "data/causality.duckdb")
        #: The database file, kept so the pre-migration copy knows what to copy.
        self._path = path
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        # Set before the first ``self.conn`` access below: the property reads them.
        self._local = threading.local()
        self._cursors: weakref.WeakSet = weakref.WeakSet()
        self._cursor_lock = threading.Lock()
        import time
        last_exc = None
        for attempt in range(5):
            try:
                self._conn = duckdb.connect(path)
                break
            except Exception as exc:
                last_exc = exc
                log.warning(
                    "DuckDB open failed (attempt %d/5): %s — "
                    "another process may have the file locked. Retrying in 2 s…",
                    attempt + 1, exc,
                )
                time.sleep(2)
        else:
            raise RuntimeError(
                f"Cannot open DuckDB at '{path}' after 5 attempts.\n"
                f"Last error: {last_exc}\n"
                "Fix: close any process that has the file open "
                "(check Task Manager for file-indexers, document viewers, or a previous server instance). "
                "Or set DB_PATH env var to a path outside your project folder "
                "(e.g. DB_PATH=%USERPROFILE%\\AppData\\Local\\bh_agents\\causality.duckdb)."
            ) from last_exc
        try:
            # Before any DDL: a database ahead of this code may have re-keyed or
            # dropped something the statements below still assume.
            check_schema_version(self.conn)
            self.conn.execute(DDL)
            from backend.store.accounts import ACCOUNTS_DDL
            self.conn.execute(ACCOUNTS_DDL)
            self._migrate()
            self._seed_admin()
        except Exception:
            # Do not hold the file open behind a refused or failed open — the
            # next process would then fail for a second, unrelated reason.
            # Close the OWNING connection, not this thread's cursor: closing a
            # cursor would leave the file lock held.
            try:
                self._conn.close()
            except Exception as close_exc:   # noqa: BLE001 — the open error is the one to report
                log.debug("closing the connection after a failed open: %s", close_exc)
            raise
        log.info("CausalityStore opened at %s", path)

    @property
    def conn(self):
        """This thread's cursor onto the store (CS-03).

        Created on first use per thread and kept in thread-local storage, so a
        thread that makes many calls pays for one cursor. The cursor dies with
        the thread; ``close()`` closes the owning connection, which invalidates
        every cursor taken from it.
        """
        cur = getattr(self._local, "cursor", None)
        if cur is None:
            with self._cursor_lock:
                cur = self._conn.cursor()
            self._local.cursor = cur
            self._cursors.add(cur)
        return cur

    def open_cursor_count(self) -> int:
        """How many per-thread cursors are currently alive. Diagnostics only."""
        return len(self._cursors)

    def _migrate(self) -> None:
        """Apply every registered schema migration this database has not recorded.

        A no-op on a database already at the code's version. A failure raises:
        the previous mechanism logged it at debug, so a column that never
        arrived looked exactly like one that had.

        Before anything is applied, a copy of the file is taken (NA-28's second
        safety net, after the deploy script's own backup). The numbered
        migrations are forward-only, so a migration that half-applies leaves a
        database no earlier image can open; the copy is what makes that
        recoverable on a host where the deploy script was not the thing that
        started the container.
        """
        load_migration_modules()
        pending = self._pending_versions()
        if pending:
            self._pre_migration_copy(pending)
        applied = run_migrations(self.conn)
        if applied:
            log.info("Applied schema migration(s): %s",
                     ", ".join(str(v) for v in applied))

    def _pending_versions(self) -> list[int]:
        """Migration versions this database has not recorded."""
        recorded = {int(r[0]) for r in
                    self.conn.execute("SELECT version FROM schema_meta").fetchall()}
        return sorted(m.version for m in _MIGRATIONS if m.version not in recorded)

    def _pre_migration_copy(self, pending: list[int]) -> Path | None:
        """Copy the database file before migrating it. Never blocks the open.

        The copy sits beside the database, named for the schema version it was
        taken at, so a restore is a rename and not a guess. An in-memory
        database has no file and is skipped. A failure to copy is logged and
        the migration proceeds: refusing to start because a backup could not be
        written would make a full disk an outage rather than a warning, and the
        deploy script has already taken its own backup by this point.
        """
        import shutil

        path = Path(self._path)
        if not path.exists() or str(path) == ":memory:":
            return None
        current = schema_version(self.conn)
        target = path.with_name(
            f"{path.name}.pre-migration-v{current}-"
            f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}")
        try:
            shutil.copy2(path, target)
            # DuckDB's write-ahead log holds writes not yet checkpointed into
            # the file; a copy without it can be missing the most recent ones.
            wal = path.with_name(path.name + ".wal")
            if wal.exists():
                shutil.copy2(wal, target.with_name(target.name + ".wal"))
        except Exception as exc:   # noqa: BLE001 — a backup failure is not an outage
            log.warning(
                "Could not copy %s before applying migration(s) %s: %s. "
                "Proceeding; the deploy script's own backup is the first net.",
                path, pending, exc)
            return None
        log.info("Copied %s to %s before applying migration(s) %s",
                 path, target.name, pending)
        return target

    def _seed_admin(self) -> None:
        """Create the admin account and adopt every pre-existing evaluation.

        Runs on every open and does nothing once applied. Two things it
        guarantees. There is always exactly one way in, so a fresh install is
        usable; and no assessment is ever unreachable \u2014 the 61 records written
        before tenancy existed are adopted into a Legacy project owned by the
        admin, instead of being invisible to every query that now filters by
        project.

        The seeded password is marked ``must_change_password``. A default
        credential that ships in source is a credential everyone has, and the
        only honest way to ship one is to refuse to let it persist.
        """
        from datetime import datetime, timezone

        from backend.store import accounts as _acc

        now = datetime.now(timezone.utc)
        email = (os.getenv("PONDER_ADMIN_EMAIL") or "").strip().lower()
        row = self.conn.execute(
            "SELECT id FROM users WHERE role='admin' LIMIT 1").fetchone()
        if row:
            admin_id = row[0]
        else:
            admin_id = _acc.new_id()
            if not email:
                raise RuntimeError(
                    "PONDER_ADMIN_EMAIL is not set. The first administrator's "
                    "address has to be chosen by whoever runs this "
                    "installation; it used to default to one person's "
                    "university address, which every copy of this source then "
                    "carried as the account to attack.")
            # A password nobody chose, printed once and never again. The
            # previous default shipped in source, which means it was not a
            # password: every copy of the repository knew it, and an
            # installation that was reachable before its first sign-in was
            # reachable by anyone who had read this file.
            chosen = os.getenv("PONDER_ADMIN_PASSWORD")
            generated = chosen is None
            password = chosen if chosen is not None else _acc.new_admin_password()
            h, s, prm = _acc.hash_password(password)
            self.conn.execute(
                "INSERT INTO users (id,name,email,password_hash,password_salt,"
                "password_params,affiliation,role,must_change_password,"
                "api_key_encrypted,created_at,disabled) "
                "VALUES (?,?,?,?,?,?,?,'admin',TRUE,NULL,?,FALSE)",
                [admin_id, "Administrator", email, h, s, prm, "", now],
            )
            if generated:
                # Printed to the console, not logged: a log file is read later,
                # by more people, and archived. stdout at first start is read
                # by the one person standing there.
                import sys
                print(
                    "\n" + "=" * 68
                    + f"\n  Ponder created the first administrator account."
                      f"\n  Address:  {email}"
                      f"\n  Password: {password}"
                      "\n\n  This is the only time it is shown. It must be "
                      "changed at first sign-in."
                    + "\n" + "=" * 68 + "\n",
                    file=sys.stderr, flush=True)
            log.info("Seeded the admin account (%s); password change is "
                     "required at first login. The password was %s.", email,
                     "generated and printed once" if generated
                     else "taken from PONDER_ADMIN_PASSWORD")

        legacy = self.conn.execute(
            "SELECT id FROM projects WHERE name='Legacy' LIMIT 1").fetchone()
        if not legacy:
            legacy_id = _acc.new_id()
            self.conn.execute(
                "INSERT INTO projects (id,name,description,owner_id,created_at) "
                "VALUES (?,?,?,?,?)",
                [legacy_id, "Legacy",
                 "Assessments created before projects existed.", admin_id, now],
            )
            self.conn.execute(
                "INSERT INTO project_members VALUES (?,?,?,?,?)",
                [legacy_id, admin_id, _acc.FULL, now, admin_id],
            )
        else:
            legacy_id = legacy[0]
        # Adopt orphans on every open, so a record restored from a backup taken
        # before tenancy does not silently vanish from every list.
        self.conn.execute(
            "UPDATE evaluations SET project_id=? WHERE project_id IS NULL",
            [legacy_id],
        )
        # A project created before public_id existed still needs a code, and
        # so does the Legacy project created just above. Allocated in creation
        # order, so the oldest project is PJ0001.
        from .project_ids import next_project_id
        for (orphan,) in self.conn.execute(
                "SELECT id FROM projects WHERE public_id IS NULL OR public_id='' "
                "ORDER BY created_at").fetchall():
            self.conn.execute("UPDATE projects SET public_id=? WHERE id=?",
                              [next_project_id(self.conn), orphan])
        # Every assessment is available in at least the project it was run
        # from. Idempotent, and it also adopts records restored from a backup
        # taken before assessments could be shared.
        self.conn.execute(
            "INSERT OR IGNORE INTO evaluation_projects "
            "(evaluation_id, project_id, added_at, added_by) "
            "SELECT id, project_id, ?, NULL FROM evaluations "
            "WHERE project_id IS NOT NULL", [now])

    # ── accounts, sessions, projects ──────────────────────────────────────────

    def create_user(self, *, name: str, email: str, password: str,
                    affiliation: str = "", role: str = "user") -> dict:
        """Register a user. Email is the login handle, so it is unique and folded.

        Raises ValueError on a duplicate rather than returning None: a caller
        that ignores a None would create a second account silently.
        """
        from datetime import datetime, timezone

        from backend.store import accounts as _acc

        email = (email or "").strip().lower()
        if not (name or "").strip() or not email or not password:
            raise ValueError("name, email and password are required")
        if self.get_user_by_email(email):
            raise ValueError("An account with that email already exists")
        h, s, prm = _acc.hash_password(password)
        uid = _acc.new_id()
        self.conn.execute(
            "INSERT INTO users (id,name,email,password_hash,password_salt,"
            "password_params,affiliation,role,must_change_password,"
            "api_key_encrypted,created_at,disabled) VALUES (?,?,?,?,?,?,?,?,FALSE,NULL,?,FALSE)",
            [uid, name.strip(), email, h, s, prm, (affiliation or "").strip(),
             role, datetime.now(timezone.utc)],
        )
        return self.get_user(uid)

    #: Column NAMES, used to key the returned dict.
    _USER_COLS = ("id,name,email,password_hash,password_salt,password_params,"
                  "affiliation,role,must_change_password,api_key_encrypted,"
                  "created_at,disabled,preferred_model,preferred_preset")
    #: The SELECT projection. created_at is cast to text in SQL because
    #: materialising a TIMESTAMPTZ into Python makes DuckDB import pytz, which
    #: is NOT in the production venv — and that venv is read-only, so it
    #: cannot be added. Reading a user then raised
    #: "Required module 'pytz' failed to import" and every sign-in 500'd,
    #: while the dev venv (which happens to have pytz) passed every test.
    #: The same cast is already used for evaluations.created_at; any new
    #: TIMESTAMPTZ read must follow it.
    _USER_SELECT = ("id,name,email,password_hash,password_salt,password_params,"
                    "affiliation,role,must_change_password,api_key_encrypted,"
                    "CAST(created_at AS VARCHAR),disabled,preferred_model,"
                    "preferred_preset")

    def _user_row(self, row) -> dict | None:
        if not row:
            return None
        keys = self._USER_COLS.split(",")
        return dict(zip(keys, row))

    def get_user(self, user_id: str) -> dict | None:
        return self._user_row(self.conn.execute(
            f"SELECT {self._USER_SELECT} FROM users WHERE id=?", [user_id]).fetchone())

    def get_user_by_email(self, email: str) -> dict | None:
        return self._user_row(self.conn.execute(
            f"SELECT {self._USER_SELECT} FROM users WHERE email=?",
            [(email or "").strip().lower()]).fetchone())

    def list_users(self) -> list[dict]:
        rows = self.conn.execute(
            f"SELECT {self._USER_SELECT} FROM users ORDER BY created_at").fetchall()
        return [self._user_row(r) for r in rows]

    def set_password(self, user_id: str, password: str) -> None:
        from backend.store import accounts as _acc
        h, s, prm = _acc.hash_password(password)
        self.conn.execute(
            "UPDATE users SET password_hash=?, password_salt=?, password_params=?,"
            " must_change_password=FALSE WHERE id=?", [h, s, prm, user_id])

    def set_email(self, user_id: str, email: str) -> None:
        """Change the login handle.

        Not a plain UPDATE, because of a DuckDB limitation (verified on 2.0.0):
        updating a UNIQUE-indexed column on a row that a foreign key references
        is rejected with "Violates foreign key constraint", even though the
        primary key is untouched. ``email`` is UNIQUE and both sessions and
        project_members reference the user, so the straightforward statement
        failed for every account that had ever signed in or joined a project
        — which is every real account. Updating a non-indexed column
        (``name``, ``disabled``) is unaffected.

        So the references are lifted and restored inside one transaction.
        Memberships are put back exactly as they were; sessions are NOT, which
        is the right outcome anyway: the handle someone signed in with no
        longer exists, so they should sign in again with the new one.
        """
        email = (email or "").strip().lower()
        existing = self.get_user_by_email(email)
        if existing and existing["id"] != user_id:
            raise ValueError("An account with that email already exists")
        current = self.conn.execute(
            "SELECT email FROM users WHERE id=?", [user_id]).fetchone()
        if not current or current[0] == email:
            return
        members = self.conn.execute(
            "SELECT project_id,user_id,rights,granted_at,granted_by "
            "FROM project_members WHERE user_id=?", [user_id]).fetchall()
        # NOT wrapped in an explicit transaction, and that is the whole point:
        # DuckDB validates the foreign key against the state at transaction
        # start, so deleting the referencing rows and updating in one
        # transaction still fails. The deletes have to be committed first.
        # The memberships are restored in a finally, so a refused update
        # (a duplicate address) cannot cost someone their project access.
        try:
            self.conn.execute("DELETE FROM sessions WHERE user_id=?", [user_id])
            self.conn.execute("DELETE FROM project_members WHERE user_id=?",
                              [user_id])
            self.conn.execute("UPDATE users SET email=? WHERE id=?",
                              [email, user_id])
        finally:
            for row in members:
                self.conn.execute(
                    "INSERT OR REPLACE INTO project_members VALUES (?,?,?,?,?)",
                    list(row))

    # ── sessions ──────────────────────────────────────────────────────────────

    def open_session(self, user_id: str, api_key: str | None = None) -> str:
        from datetime import datetime, timezone

        from backend.store import accounts as _acc
        token = _acc.new_session_token()
        # The DIGEST is stored, never the token. A session token is a bearer
        # credential: whoever reads the row can use it, so a leaked database
        # file, backup or write-ahead log used to be a set of live sessions.
        # The lookup hashes the presented token, which costs one SHA-256 per
        # request and makes the table useless to anyone who copies it.
        self.conn.execute(
            "INSERT INTO sessions (token,user_id,created_at,expires_at,"
            "api_key_ephemeral) VALUES (?,?,?,?,?)",
            [_acc.token_digest(token), user_id, datetime.now(timezone.utc),
             _acc.session_expiry(), None],
        )
        if api_key:
            self.conn.execute(
                "UPDATE sessions SET api_key_ephemeral=? WHERE token=?",
                [_acc.encrypt_secret(
                    api_key, aad="session:" + _acc.token_digest(token)),
                 _acc.token_digest(token)])
        return token

    def get_session(self, token: str) -> dict | None:
        """The live session behind a token, or None if absent or expired.

        An expired row is deleted on sight rather than merely ignored, so the
        table does not accumulate credentials that are still readable.
        """
        # Expiry is decided BY DUCKDB, in the WHERE clause. Comparing in
        # Python would mean fetching a TIMESTAMPTZ, which needs pytz — absent
        # from the read-only production venv. The timestamps come back as
        # text for display only.
        from backend.store import accounts as _acc
        digest = _acc.token_digest(token or "")
        row = self.conn.execute(
            "SELECT token,user_id,CAST(created_at AS VARCHAR),"
            "CAST(expires_at AS VARCHAR),api_key_ephemeral,"
            "(expires_at IS NOT NULL AND expires_at < now()) AS expired "
            "FROM sessions WHERE token=?", [digest]).fetchone()
        if not row:
            return None
        if row[5]:
            # Deleted on sight rather than merely ignored, so the table does
            # not accumulate credentials that are still readable.
            self.close_session(token)
            return None
        # ``token`` is the digest, deliberately: nothing downstream needs the
        # bearer value back, and returning it would put it in every caller's
        # locals again.
        return {"token": row[0], "user_id": row[1], "created_at": row[2],
                "expires_at": row[3], "api_key_ephemeral": row[4]}

    def create_stream_ticket(self, user_id: str) -> str:
        """A short-lived credential that opens Server-Sent Event streams."""
        from datetime import datetime, timezone

        from backend.store import accounts as _acc
        ticket = _acc.new_stream_ticket()
        # Digest, for the same reason as a session token: a ticket in a table
        # is a credential someone can present.
        self.conn.execute(
            "INSERT INTO stream_tickets (ticket,user_id,created_at,expires_at) "
            "VALUES (?,?,?,?)",
            [_acc.token_digest(ticket), user_id, datetime.now(timezone.utc),
             _acc.stream_ticket_expiry()])
        # Opportunistic cleanup: expired tickets are useless and should not
        # accumulate as a table of once-valid credentials.
        self.conn.execute("DELETE FROM stream_tickets WHERE expires_at < now()")
        return ticket

    def user_for_stream_ticket(self, ticket: str) -> str | None:
        """The user a ticket belongs to, or None if unknown or expired.

        Expiry is decided in SQL for the same reason as session expiry: a
        TIMESTAMPTZ materialised into Python needs pytz, which the production
        venv does not have.
        """
        from backend.store import accounts as _acc
        row = self.conn.execute(
            "SELECT user_id FROM stream_tickets "
            "WHERE ticket=? AND expires_at > now()",
            [_acc.token_digest(ticket or "")]).fetchone()
        return row[0] if row else None

    def close_session(self, token: str) -> None:
        from backend.store import accounts as _acc
        self.conn.execute("DELETE FROM sessions WHERE token=?",
                          [_acc.token_digest(token or "")])

    # ── projects and membership ───────────────────────────────────────────────

    def create_project(self, *, name: str, owner_id: str,
                       description: str = "") -> dict:
        from datetime import datetime, timezone

        from backend.store import accounts as _acc
        from .project_ids import next_project_id
        now = datetime.now(timezone.utc)
        pid = _acc.new_id()
        public_id = next_project_id(self.conn)
        self.conn.execute(
            "INSERT INTO projects (id,public_id,name,description,owner_id,"
            "created_at) VALUES (?,?,?,?,?,?)",
            [pid, public_id, name.strip(), description, owner_id, now])
        # The owner is a member with full rights, written explicitly so every
        # permission check reads one table instead of also special-casing owner.
        self.conn.execute("INSERT INTO project_members VALUES (?,?,?,?,?)",
                          [pid, owner_id, _acc.FULL, now, owner_id])
        return {"id": pid, "public_id": public_id, "name": name.strip(),
                "description": description, "owner_id": owner_id,
                "created_at": now}

    def list_projects(self, user_id: str | None = None) -> list[dict]:
        """Projects a user belongs to; every project when ``user_id`` is None."""
        if user_id is None:
            rows = self.conn.execute(
                "SELECT id,name,description,owner_id,"
                "CAST(created_at AS VARCHAR),public_id FROM projects "
                "ORDER BY created_at").fetchall()
            return [{"id": r[0], "name": r[1], "description": r[2],
                     "owner_id": r[3], "created_at": r[4], "rights": "full",
                     "public_id": r[5] or ""}
                    for r in rows]
        rows = self.conn.execute(
            "SELECT p.id,p.name,p.description,p.owner_id,"
            "CAST(p.created_at AS VARCHAR),m.rights,p.public_id "
            "FROM projects p JOIN project_members m ON m.project_id=p.id "
            "WHERE m.user_id=? ORDER BY p.created_at", [user_id]).fetchall()
        return [{"id": r[0], "name": r[1], "description": r[2], "owner_id": r[3],
                 "created_at": r[4], "rights": r[5], "public_id": r[6] or ""}
                for r in rows]

    def rights_for(self, user_id: str, project_id: str | None) -> str | None:
        """The caller's rights on one project, or None when not a member."""
        if not project_id:
            return None
        row = self.conn.execute(
            "SELECT rights FROM project_members WHERE project_id=? AND user_id=?",
            [project_id, user_id]).fetchone()
        return row[0] if row else None

    def set_membership(self, *, project_id: str, user_id: str, rights: str,
                       granted_by: str) -> None:
        from datetime import datetime, timezone

        from backend.store import accounts as _acc
        if rights not in _acc.RIGHTS:
            raise ValueError(f"rights must be one of {_acc.RIGHTS}")
        self.conn.execute(
            "INSERT OR REPLACE INTO project_members VALUES (?,?,?,?,?)",
            [project_id, user_id, rights, datetime.now(timezone.utc), granted_by])

    def revoke_membership(self, project_id: str, user_id: str) -> None:
        self.conn.execute(
            "DELETE FROM project_members WHERE project_id=? AND user_id=?",
            [project_id, user_id])

    def list_members(self, project_id: str) -> list[dict]:
        rows = self.conn.execute(
            "SELECT m.user_id,u.name,u.email,u.affiliation,m.rights "
            "FROM project_members m JOIN users u ON u.id=m.user_id "
            "WHERE m.project_id=?", [project_id]).fetchall()
        return [{"user_id": r[0], "name": r[1], "email": r[2],
                 "affiliation": r[3], "rights": r[4]} for r in rows]

    # ── the capability matrix ─────────────────────────────────────────────

    def capability_matrix(self) -> dict:
        """The matrix in force: ``capability -> frozenset(rights)``.

        Read from the database on every call rather than cached. The whole
        point of making it editable is that a change takes effect at once; a
        cache would mean "reflected everywhere in the app" held only until
        someone noticed it did not. The table is five rows by three levels.

        Seeds itself from the shipped defaults once, when it has never been
        saved, so an installation that predates the table behaves as it always
        did. "Never saved" is recorded in ``rights_matrix_state``, not inferred
        from an empty table: with no locked cells an administrator may clear
        every tick, and that must stay cleared rather than quietly revert.
        """
        from backend.store import accounts as _acc
        rows = self.conn.execute(
            "SELECT rights, capability FROM rights_capabilities").fetchall()
        saved = self.conn.execute(
            "SELECT 1 FROM rights_matrix_state WHERE id=1").fetchone()
        if not saved:
            if rows:
                # Saved before the state table existed: adopt it as it stands.
                self._mark_matrix_saved(None)
            else:
                self.set_capability_matrix(
                    {c: sorted(r) for c, r in _acc.DEFAULT_CAN.items()},
                    updated_by=None)
                rows = self.conn.execute(
                    "SELECT rights, capability FROM rights_capabilities").fetchall()
        out: dict = {}
        for rights, capability in rows:
            out.setdefault(capability, set()).add(rights)
        # A capability nobody has yet is still a capability: return it empty
        # rather than missing, so `.get(cap)` cannot read as "not a thing".
        for cap, _label in _acc.CAPABILITIES:
            out.setdefault(cap, set())
        return {k: frozenset(v) for k, v in out.items()}

    def set_capability_matrix(self, matrix: dict,
                              *, updated_by: str | None) -> dict:
        """Replace the matrix wholesale. Validated before anything is written.

        Wholesale rather than per-cell: the editor shows the whole grid and
        saves it, and applying a partial update would let two administrators
        each save half a matrix and produce a third one neither chose.
        """
        from datetime import datetime, timezone

        from backend.store import accounts as _acc
        checked = _acc.validate_matrix(matrix)
        now = datetime.now(timezone.utc)
        # Only the cells that change are written. Deleting the table and
        # refilling it left a moment in which a request on another thread saw
        # an empty matrix and was refused everything (the store shares one
        # connection, so there is no transaction to hide it in).
        want = {(r, c) for c, levels in checked.items() for r in levels}
        have = {(r, c) for r, c in self.conn.execute(
            "SELECT rights, capability FROM rights_capabilities").fetchall()}
        for rights, capability in sorted(want - have):
            self.conn.execute(
                "INSERT INTO rights_capabilities "
                "(rights, capability, updated_at, updated_by) "
                "VALUES (?,?,?,?)", [rights, capability, now, updated_by])
        for rights, capability in sorted(have - want):
            self.conn.execute(
                "DELETE FROM rights_capabilities WHERE rights=? AND capability=?",
                [rights, capability])
        self._mark_matrix_saved(updated_by)
        log.info("capability matrix updated by %s", updated_by or "seed")
        return {k: sorted(v) for k, v in checked.items()}

    def _mark_matrix_saved(self, by: str | None) -> None:
        from datetime import datetime, timezone
        self.conn.execute(
            "INSERT INTO rights_matrix_state (id, saved_at, saved_by) "
            "VALUES (1, ?, ?) ON CONFLICT (id) DO UPDATE SET "
            "saved_at=excluded.saved_at, saved_by=excluded.saved_by",
            [datetime.now(timezone.utc), by])

    def _share(self, eval_id: str, project_id: str | None) -> None:
        """Record that an assessment is available in a project. Idempotent."""
        if not project_id:
            return
        from datetime import datetime, timezone
        self.conn.execute(
            "INSERT OR IGNORE INTO evaluation_projects "
            "(evaluation_id, project_id, added_at, added_by) VALUES (?,?,?,NULL)",
            [eval_id, project_id, datetime.now(timezone.utc)])

    def projects_of_evaluation(self, eval_id: str) -> list[str]:
        """Every project this assessment is available in.

        The join table is the authority. ``evaluations.project_id`` records
        only where the run started, and reading access off it would hide a
        shared assessment from the people it was shared with.
        """
        rows = self.conn.execute(
            "SELECT project_id FROM evaluation_projects WHERE evaluation_id=?",
            [eval_id]).fetchall()
        return [r[0] for r in rows]

    def project_of_evaluation(self, eval_id: str) -> str | None:
        """The project an assessment was run from. Provenance, NOT access.

        Kept for the places that genuinely mean "where did this come from".
        Anything deciding what a caller may see must use
        ``projects_of_evaluation`` — this one answers a different question and
        returns one project where there may be several.
        """
        row = self.conn.execute(
            "SELECT project_id FROM evaluations WHERE id=?", [eval_id]).fetchone()
        return row[0] if row else None

    def set_evaluation_projects(self, eval_id: str, project_ids: list[str],
                                *, added_by: str | None = None) -> None:
        """Replace the set of projects an assessment is available in.

        Refuses an empty set: an assessment in no project is visible to
        nobody and reachable only by editing the database, which is a slower
        way of deleting it.
        """
        from datetime import datetime, timezone
        wanted = [p for p in dict.fromkeys(project_ids) if p]
        if not wanted:
            raise ValueError(
                "An assessment must be available in at least one project.")
        now = datetime.now(timezone.utc)
        self.conn.execute(
            "DELETE FROM evaluation_projects WHERE evaluation_id=?", [eval_id])
        for pid in wanted:
            self.conn.execute(
                "INSERT INTO evaluation_projects "
                "(evaluation_id, project_id, added_at, added_by) "
                "VALUES (?,?,?,?)", [eval_id, pid, now, added_by])
        # Keep the origin column pointing somewhere real: if the project the
        # run started from is no longer one of these, the first of the new set
        # becomes the home.
        row = self.conn.execute(
            "SELECT project_id FROM evaluations WHERE id=?", [eval_id]).fetchone()
        if row and row[0] not in wanted:
            self.conn.execute("UPDATE evaluations SET project_id=? WHERE id=?",
                              [wanted[0], eval_id])

    def set_evaluation_project(self, eval_id: str, project_id: str) -> None:
        """Make this the only project the assessment is available in."""
        self.set_evaluation_projects(eval_id, [project_id])

    # ── evaluations ───────────────────────────────────────────────────────────

    def save_evaluation(self, record: EvaluationRecord,
                        project_id: str | None = None) -> None:
        _assert_prisma_flow(record)
        existing = self.get_evaluation(record.id)
        if existing is not None:
            log.debug("Evaluation %s already stored \u2014 skipping.", record.id)
            return
        # Columns NAMED, not positional. A positional insert breaks silently
        # the next time the table gains a column, which is exactly what adding
        # project_id did — nine tests failed on a column-count mismatch rather
        # than on anything to do with what they were testing.
        if project_id is None:
            row = self.conn.execute(
                "SELECT id FROM projects WHERE name='Legacy' LIMIT 1").fetchone()
            project_id = row[0] if row else None
        # The version was allocated when the run STARTED, often forty minutes
        # earlier. If anything else stored a version of this relationship in
        # the meantime — a concurrent run, or an earlier attempt that finished
        # after this one began — the number is taken, and the unique
        # constraint rejects the insert at the very last step, throwing away a
        # completed assessment. That happened on KER 31 version 11.
        #
        # So the number is re-checked here, against the table, immediately
        # before the insert. Moving the version is loud and harmless: the
        # record's identity is its UUID, the public code is derived from
        # (ker_id, version) at render time, and nothing has cited it yet
        # because it has never been stored.
        taken = self.conn.execute(
            "SELECT 1 FROM evaluations WHERE ker_id=? AND version=?",
            [record.ker_id, record.version]).fetchone()
        if taken:
            moved_to = self.next_version(record.ker_id)
            log.warning(
                "Version %s of KER %s was taken while this run was in flight; "
                "storing it as version %s instead.",
                record.version, record.ker_id, moved_to)
            record.version = moved_to
        self._share(record.id, project_id)
        self.conn.execute(
            "INSERT INTO evaluations (id,ker_id,version,snapshot_ver,"
            "is_canonical,payload,created_at,project_id) "
            "VALUES (?,?,?,?,?,?,?,?)",
            [
                record.id,
                record.ker_id,
                record.version,
                record.aop_wiki_snapshot_version,
                record.is_canonical,
                record.model_dump_json(),
                record.created_at,
                project_id,
            ],
        )
        # NA-09: the subject comes from the RECORD, not from the statement — a
        # statement does not know what it was gathered for, and reading it off
        # the parent is what lets a key-event statement be stored beside a
        # relationship one without a second table.
        from backend.store.polymorphic_statements import subject_of
        subject_kind, subject_id = subject_of(record)
        for stmt in record.statements:
            self._upsert_statement(stmt, subject_kind=subject_kind,
                                   subject_id=subject_id)
            # Bank only ORIGINALLY-grounded statements; reused copies (origin='bank')
            # already have their original in the bank, so re-banking would duplicate.
            if getattr(stmt, "origin", "epmc") != "bank":
                self._upsert_bank_entry(record, stmt)
        log.info("Saved evaluation %s (KER %s v%s)", record.id, record.ker_id, record.version)

    def update_evaluation(self, record: EvaluationRecord) -> None:
        """Overwrite payload after re-assessment or override (statements unchanged)."""
        _assert_prisma_flow(record)
        self.conn.execute(
            "UPDATE evaluations SET payload=? WHERE id=?",
            [record.model_dump_json(), record.id],
        )

    def mark_stale(self, eval_id: str) -> None:
        """Flag the stored verdict as out of date (evidence set changed)."""
        record = self.get_evaluation(eval_id)
        if record is None:
            return
        record.ratings_stale = True
        self.update_evaluation(record)

    def get_evaluation(self, eval_id: str) -> EvaluationRecord | None:
        row = self.conn.execute(
            "SELECT payload FROM evaluations WHERE id=?", [eval_id]
        ).fetchone()
        return EvaluationRecord.model_validate_json(row[0]) if row else None

    def visible_project_ids(self, caller) -> list[str] | None:
        """Projects this caller may read. None means "all" (an admin).

        Returned as an explicit list rather than applied inside each query, so
        a caller with NO memberships yields an empty list and every listing
        returns nothing \u2014 the failure mode of an implicit filter is that an
        empty membership set silently means "no WHERE clause".
        """
        if getattr(caller, "is_admin", False):
            return None
        return [p["id"] for p in self.list_projects(caller.user_id)]

    def list_all_evaluations(self, project_ids: list[str] | None = None) -> list[dict]:
        """Lightweight listing — summary dicts, not full records.

        ``project_ids`` None means unrestricted (admin); a list restricts, and
        an EMPTY list returns nothing. A missing guard produces a 403 somebody
        notices; an unscoped list quietly shows one user another\u2019s work.
        """
        import json as _json

        from .evaluation_ids import evaluation_public_id

        count_row = self.conn.execute("SELECT COUNT(*) FROM evaluations").fetchone()
        total = count_row[0] if count_row else 0
        log.info("list_all_evaluations: %d rows in evaluations table", total)

        if project_ids is None:
            rows = self.conn.execute(
                "SELECT id, ker_id, version, CAST(created_at AS VARCHAR), payload, "
                "project_id FROM evaluations ORDER BY created_at DESC").fetchall()
        elif not project_ids:
            rows = []
        else:
            marks = ",".join("?" * len(project_ids))
            rows = self.conn.execute(
                "SELECT id, ker_id, version, CAST(created_at AS VARCHAR), payload, "
                "project_id "
                "FROM evaluations WHERE id IN (SELECT evaluation_id FROM "
                f"evaluation_projects WHERE project_id IN ({marks})) "
                "ORDER BY created_at DESC", project_ids).fetchall()

        results = []
        for row in rows:
            eval_id, ker_id, version, created_at, payload_raw, project_id = row
            try:
                # DuckDB may return JSON column as str or already-parsed dict
                if isinstance(payload_raw, str):
                    p = _json.loads(payload_raw)
                elif isinstance(payload_raw, dict):
                    p = payload_raw
                else:
                    p = _json.loads(str(payload_raw))

                tbh = p.get("tailored_bh") or {}
                woe = tbh.get("overall_ker_woe", "Not Specified")
                up = p.get("upstream_ke", {})
                dn = p.get("downstream_ke", {})
                ker = p.get("ker_structure", {})
                results.append({
                    "id": eval_id,
                    "ker_id": ker_id,
                    "ker_aop_wiki_id": ker.get("aop_wiki_id") or ker_id,
                    # Readable, derived identity for this stored version
                    # (backend.store.evaluation_ids).
                    "public_id": evaluation_public_id(
                        ker_id, version, ker.get("aop_wiki_id"),
                    ),
                    "version": version,
                    "created_at": str(created_at),
                    "upstream_title": up.get("title", ""),
                    "upstream_aop_wiki_id": up.get("aop_wiki_id"),
                    "downstream_title": dn.get("title", ""),
                    "downstream_aop_wiki_id": dn.get("aop_wiki_id"),
                    "overall_woe": woe,
                    "ratings_stale": p.get("ratings_stale", False),
                    "n_statements": len(p.get("statements", [])),
                    # So a console can group assessments under their project
                    # without a second, admin-only call.
                    "project_id": project_id,
                })
            except Exception as exc:
                log.warning("list_all_evaluations: skipped row %s — %s", eval_id, exc)
        return results

    def list_evaluations_for_ker(self, ker_id: str,
                                 project_ids: list[str] | None = None,
                                 ) -> list[EvaluationRecord]:
        """Versions of one KER. ``project_ids`` restricts; empty returns none."""
        if project_ids is None:
            rows = self.conn.execute(
                "SELECT payload FROM evaluations WHERE ker_id=? ORDER BY version",
                [ker_id]).fetchall()
        elif not project_ids:
            rows = []
        else:
            marks = ",".join("?" * len(project_ids))
            rows = self.conn.execute(
                "SELECT payload FROM evaluations WHERE ker_id=? AND id IN "
                "(SELECT evaluation_id FROM evaluation_projects WHERE "
                f"project_id IN ({marks})) ORDER BY version",
                [ker_id, *project_ids]).fetchall()
        return [EvaluationRecord.model_validate_json(r[0]) for r in rows]

    def next_version(self, ker_id: str) -> int:
        row = self.conn.execute(
            "SELECT COALESCE(MAX(version),0)+1 FROM evaluations WHERE ker_id=?",
            [ker_id],
        ).fetchone()
        return row[0]

    # ── statements ────────────────────────────────────────────────────────────

    def _next_public_id(self, prefix: str) -> str:
        """Allocate the next code under *prefix*. The table is the allocator, so a
        code is issued once and never re-issued."""
        from .statement_ids import format_public_id

        row = self.conn.execute(
            "SELECT next_value FROM statement_id_seq WHERE prefix=?", [prefix],
        ).fetchone()
        n = int(row[0]) if row else 1
        self.conn.execute(
            "INSERT INTO statement_id_seq VALUES (?,?) "
            "ON CONFLICT(prefix) DO UPDATE SET next_value=excluded.next_value",
            [prefix, n + 1],
        )
        return format_public_id(prefix, n)

    def _ensure_public_id(self, stmt: GroundedStatement) -> None:
        """Give a statement its readable code, once.

        A statement reused from the bank arrives carrying the code it was first
        given, and keeps it — that stability is what makes "every relationship
        this statement appears in" a lookup rather than a guess.
        """
        if getattr(stmt, "public_id", None):
            return
        from .statement_ids import prefix_for

        prefix = prefix_for(
            supports=stmt.supports,
            consideration_key=stmt.consideration_key,
            study_type=stmt.study_type,
        )
        stmt.public_id = self._next_public_id(prefix)

    def _upsert_statement(self, stmt: GroundedStatement, *,
                          subject_kind: str = "", subject_id: str = "") -> None:
        self._ensure_public_id(stmt)
        # The caller's subject wins; a statement carrying its own (a future
        # model field) is honoured next; 'ker' is the backfill default, which is
        # what every row written before NA-09 is.
        subject_kind = (subject_kind or getattr(stmt, "subject_kind", None)
                        or "ker")
        subject_id = (subject_id or getattr(stmt, "subject_id", None) or "")
        self.conn.execute(
            """INSERT INTO grounded_statements
                   (id, evaluation_id, subject_kind, subject_id, consideration,
                    status, payload, public_id)
               VALUES (?,?,?,?,?,?,?,?)
               ON CONFLICT(id) DO UPDATE SET
                   subject_kind=excluded.subject_kind,
                   subject_id=excluded.subject_id,
                   status=excluded.status,
                   payload=excluded.payload,
                   public_id=COALESCE(grounded_statements.public_id, excluded.public_id)""",
            [stmt.id, stmt.evaluation_id, subject_kind, str(subject_id),
             stmt.consideration_key, stmt.status.value, stmt.model_dump_json(),
             stmt.public_id],
        )

    def kers_for_public_ids(self, public_ids: list[str]) -> dict[str, list[dict]]:
        """
        public_id → every relationship the statement appears in, as
        ``{"ker_id": ..., "evaluation_id": ...}`` so each one can be opened.

        A statement reused from the bank keeps its code, so this is a real
        lookup over the relationships it was used in, not an inference from the
        reuse provenance of one copy. The evaluation id travels with the KER id
        because a KER can have several versions and the row is the one this
        statement actually appeared in.
        """
        ids = [p for p in dict.fromkeys(public_ids) if p]
        if not ids:
            return {}
        placeholders = ",".join("?" for _ in ids)
        rows = self.conn.execute(
            f"""SELECT gs.public_id, e.ker_id, e.id, e.version
                  FROM grounded_statements gs
                  JOIN evaluations e ON e.id = gs.evaluation_id
                 WHERE gs.public_id IN ({placeholders})
                 ORDER BY e.ker_id, e.version DESC""",
            ids,
        ).fetchall()
        out: dict[str, list[dict]] = {}
        for public_id, ker_id, eval_id, version in rows:
            bucket = out.setdefault(public_id, [])
            if any(entry["ker_id"] == ker_id for entry in bucket):
                continue   # the newest version of that KER is already in
            bucket.append({"ker_id": ker_id, "evaluation_id": eval_id, "version": version})
        return out

    def normalise_public_id_prefixes(self) -> int:
        """
        Upper-case the ``ps`` prefix on codes issued before it was capitalised.

        The allocator has to move with them. A sequence counted under ``psSBV``
        and one counted under ``PSSBV`` are the same series: leaving both would
        let ``PSSBV00001`` be issued a second time after ``psSBV00001`` had been
        renamed to it, so the sequence rows are merged on the higher next value
        before any code is rewritten.
        """
        rows = self.conn.execute(
            "SELECT prefix, next_value FROM statement_id_seq "
            "WHERE prefix LIKE 'ps%' AND prefix <> UPPER(SUBSTR(prefix, 1, 2)) || SUBSTR(prefix, 3)",
        ).fetchall()
        for prefix, next_value in rows:
            upper = prefix[:2].upper() + prefix[2:]
            existing = self.conn.execute(
                "SELECT next_value FROM statement_id_seq WHERE prefix=?", [upper],
            ).fetchone()
            merged = max(int(next_value), int(existing[0])) if existing else int(next_value)
            self.conn.execute(
                "INSERT INTO statement_id_seq VALUES (?,?) "
                "ON CONFLICT(prefix) DO UPDATE SET next_value=excluded.next_value",
                [upper, merged],
            )
            self.conn.execute("DELETE FROM statement_id_seq WHERE prefix=?", [prefix])

        renamed = 0
        stored = self.conn.execute(
            "SELECT id, public_id, payload FROM grounded_statements "
            "WHERE public_id IS NOT NULL AND SUBSTR(public_id, 1, 2) = 'ps'",
        ).fetchall()
        for stmt_id, public_id, payload in stored:
            upper = public_id[:2].upper() + public_id[2:]
            new_payload = payload
            try:
                data = json.loads(payload or "{}")
                data["public_id"] = upper
                new_payload = json.dumps(data)
            except Exception as exc:   # noqa: BLE001 — the column still gets fixed
                log.warning("could not rewrite the payload of %s: %s", stmt_id, exc)
            self.conn.execute(
                "UPDATE grounded_statements SET public_id=?, payload=? WHERE id=?",
                [upper, new_payload, stmt_id],
            )
            self.conn.execute(
                "UPDATE statement_bank SET public_id=?, payload=? WHERE statement_id=?",
                [upper, new_payload, stmt_id],
            )
            renamed += 1
        # A bank row whose grounded_statements twin is gone still needs fixing.
        orphans = self.conn.execute(
            "SELECT statement_id, public_id FROM statement_bank "
            "WHERE public_id IS NOT NULL AND SUBSTR(public_id, 1, 2) = 'ps'",
        ).fetchall()
        for stmt_id, public_id in orphans:
            self.conn.execute(
                "UPDATE statement_bank SET public_id=? WHERE statement_id=?",
                [public_id[:2].upper() + public_id[2:], stmt_id],
            )
            renamed += 1
        if renamed:
            log.info("statement codes re-prefixed to PS: %d", renamed)
        return renamed

    def backfill_public_ids(self) -> int:
        """
        Give codes to statements stored before the scheme existed, and upper-case
        any issued before the prefix was capitalised.

        Runs on demand rather than at startup: it rewrites rows, and a migration
        that rewrites rows should be something the operator triggers. Returns the
        number of statements given a code (re-prefixed rows are counted separately
        in the log).
        """
        self.normalise_public_id_prefixes()
        rows = self.conn.execute(
            "SELECT id, payload FROM grounded_statements "
            "WHERE public_id IS NULL ORDER BY id",
        ).fetchall()
        done = 0
        for stmt_id, payload in rows:
            try:
                stmt = GroundedStatement.model_validate_json(payload)
            except Exception as exc:   # noqa: BLE001 — a bad row must not stop the rest
                log.warning("backfill skipped statement %s: %s", stmt_id, exc)
                continue
            stmt.public_id = None
            self._ensure_public_id(stmt)
            self.conn.execute(
                "UPDATE grounded_statements SET public_id=?, payload=? WHERE id=?",
                [stmt.public_id, stmt.model_dump_json(), stmt_id],
            )
            self.conn.execute(
                "UPDATE statement_bank SET public_id=?, payload=? WHERE statement_id=?",
                [stmt.public_id, stmt.model_dump_json(), stmt_id],
            )
            done += 1
        log.info("public_id backfill: %d statement(s) coded", done)
        return done

    def get_statements(self, evaluation_id: str) -> list[GroundedStatement]:
        rows = self.conn.execute(
            "SELECT payload, status FROM grounded_statements WHERE evaluation_id=?",
            [evaluation_id],
        ).fetchall()
        stmts = []
        for payload_json, status_col in rows:
            s = GroundedStatement.model_validate_json(payload_json)
            # status column is the source of truth (updated by save_validation)
            try:
                s.status = StatementStatus(status_col)
            except ValueError:
                pass
            stmts.append(s)
        return stmts

    def get_accepted_statements(self, evaluation_id: str) -> list[GroundedStatement]:
        rows = self.conn.execute(
            "SELECT payload FROM grounded_statements WHERE evaluation_id=? AND status='accepted'",
            [evaluation_id],
        ).fetchall()
        return [GroundedStatement.model_validate_json(r[0]) for r in rows]

    # ── statement bank (cross-evaluation reuse) ─────────────────────────────────

    def _upsert_bank_entry(self, record: EvaluationRecord, stmt: GroundedStatement) -> None:
        """Denormalise one originally-grounded statement into the reusable bank."""
        pmid = None
        if stmt.span:
            meta = next(
                (m for m in (record.articles_metadata or [])
                 if m.get("pmcid") == stmt.span.pmcid),
                None,
            )
            pmid = (meta or {}).get("pmid") or None
        self.conn.execute(
            """INSERT INTO statement_bank
                   (statement_id, evaluation_id, ker_id, upstream_title, downstream_title,
                    consideration, claim, supports, study_type, pmcid, mechanism,
                    validation_status, payload, created_at, public_id, pmid)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(statement_id) DO UPDATE SET
                 validation_status=excluded.validation_status,
                 payload=excluded.payload,
                 public_id=COALESCE(statement_bank.public_id, excluded.public_id),
                 pmid=COALESCE(statement_bank.pmid, excluded.pmid)""",
            [
                stmt.id,
                record.id,
                record.ker_id,
                record.upstream_ke.title,
                record.downstream_ke.title,
                stmt.consideration_key,
                stmt.claim,
                stmt.supports,
                stmt.study_type or None,
                stmt.span.pmcid if stmt.span else None,
                record.query_mechanism_rationale or None,
                stmt.status.value,
                stmt.model_dump_json(),
                record.created_at,
                getattr(stmt, "public_id", None),
                pmid,
            ],
        )

    def query_bank_candidates(
        self,
        *,
        exclude_evaluation_id: str | None = None,
        include_unvalidated: bool = True,
        limit: int = 2000,
    ) -> list[dict]:
        """Return reusable bank rows (never 'rejected'). Ranking by mechanism
        similarity happens in ``assessment.statement_bank`` (this stays dumb SQL).
        ``include_unvalidated`` keeps pending (non-validated) statements as flagged
        candidates; set False for validated-only reuse."""
        statuses = ["accepted"] + (["pending"] if include_unvalidated else [])
        placeholders = ",".join("?" for _ in statuses)
        params: list = list(statuses)
        sql = (
            "SELECT statement_id, evaluation_id, ker_id, upstream_title, downstream_title, "
            "consideration, claim, supports, study_type, pmcid, mechanism, "
            "validation_status, payload FROM statement_bank "
            f"WHERE validation_status IN ({placeholders})"
        )
        if exclude_evaluation_id:
            sql += " AND evaluation_id != ?"
            params.append(exclude_evaluation_id)
        sql += " LIMIT ?"
        params.append(limit)
        rows = self.conn.execute(sql, params).fetchall()
        cols = [
            "statement_id", "evaluation_id", "ker_id", "upstream_title", "downstream_title",
            "consideration", "claim", "supports", "study_type", "pmcid", "mechanism",
            "validation_status", "payload",
        ]
        return [dict(zip(cols, r)) for r in rows]

    def bank_ids_reused_into(self, project_ids: list[str] | None) -> set[str]:
        """Bank statement ids that were REUSED into any of these projects.

        The other half of the bank's visibility rule. A project sees what it
        generated and what it carried in; this answers the second half.

        ``reused_from_statement_id`` lives inside the stored payload rather
        than in a column, so this reads the JSON. Copies written before that
        field existed carry no link and are therefore not matched, which keeps
        the rule fail-closed on historical data: an unlinked copy leaves the
        bank row visible only inside the project that generated it.

        ``None`` (an administrator) returns an empty set: an admin reaches the
        whole bank through its own route, not by widening this one.
        """
        if not project_ids:
            return set()
        marks = ",".join("?" * len(project_ids))
        rows = self.conn.execute(
            "SELECT DISTINCT json_extract_string(s.payload, "
            "'$.reused_from_statement_id') "
            "FROM grounded_statements s "
            "WHERE s.evaluation_id IN (SELECT evaluation_id FROM "
            f"evaluation_projects WHERE project_id IN ({marks}))",
            list(project_ids)).fetchall()
        return {r[0] for r in rows if r[0]}

    def list_bank_statements(
        self, *, status: str | None = None, search: str | None = None,
        limit: int = 500, project_ids: list[str] | None = None,
        also_statement_ids: set[str] | None = None,
    ) -> list[dict]:
        """Summary listing for the bank UI panel.

        ``project_ids`` restricts to the evaluations those projects own; None
        is unrestricted (admin) and an empty list returns nothing. The bank
        spans KERs by design, which is exactly why it needs scoping: without
        it, one user's evidence is browsable by everyone with an account.
        """
        sql = (
            "SELECT statement_id, evaluation_id, ker_id, upstream_title, downstream_title, "
            "consideration, claim, supports, study_type, pmcid, validation_status, "
            "CAST(created_at AS VARCHAR), public_id, pmid, payload FROM statement_bank"
        )
        clauses: list[str] = []
        params: list = []
        if project_ids is not None:
            marks = ",".join("?" * len(project_ids)) if project_ids else ""
            owned = (("evaluation_id IN (SELECT evaluation_id FROM "
                      f"evaluation_projects WHERE project_id IN ({marks}))")
                     if project_ids else "")
            carried = ""
            if also_statement_ids:
                ids = sorted(also_statement_ids)
                carried = ("statement_id IN ("
                           + ",".join("?" * len(ids)) + ")")
            if not owned and not carried:
                return []
            # Generated here OR carried in by reuse. One clause, because the
            # two are the same question from a reader's side: is this row part
            # of my project's evidence.
            both = " OR ".join(c for c in (owned, carried) if c)
            clauses.append(f"({both})")
            if project_ids:
                params.extend(project_ids)
            if carried:
                params.extend(sorted(also_statement_ids))
        if status in ("pending", "accepted", "rejected"):
            clauses.append("validation_status = ?")
            params.append(status)
        if search:
            # Every field a reader would reasonably search by, matched
            # case-insensitively: a statement code, a PMCID and a KER id are all
            # things people paste in, and matching only the claim text made the
            # box look broken when they did.
            clauses.append(
                "("
                "LOWER(claim) LIKE ? "
                "OR LOWER(COALESCE(upstream_title, '')) LIKE ? "
                "OR LOWER(COALESCE(downstream_title, '')) LIKE ? "
                "OR LOWER(COALESCE(ker_id, '')) LIKE ? "
                "OR LOWER(COALESCE(public_id, '')) LIKE ? "
                "OR LOWER(COALESCE(pmcid, '')) LIKE ? "
                "OR LOWER(COALESCE(study_type, '')) LIKE ? "
                "OR LOWER(COALESCE(consideration, '')) LIKE ? "
                # The interface prints topics with spaces ("empirical support"),
                # so a user typing what they see must match the stored key.
                "OR LOWER(REPLACE(COALESCE(consideration, ''), '_', ' ')) LIKE ?"
                ")"
            )
            like = f"%{search.strip().lower()}%"
            params += [like] * 9
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY validation_status = 'accepted' DESC, created_at DESC LIMIT ?"
        params.append(limit)
        rows = self.conn.execute(sql, params).fetchall()
        cols = [
            "statement_id", "evaluation_id", "ker_id", "upstream_title", "downstream_title",
            "consideration", "claim", "supports", "study_type", "pmcid",
            "validation_status", "created_at", "public_id", "pmid", "payload",
        ]
        out = [dict(zip(cols, r)) for r in rows]
        # The verbatim quotation is the evidence; the claim is the reading of it.
        # It lives in the payload, so it is lifted out here rather than leaving the
        # panel to parse stored JSON.
        for d in out:
            quote, xpath = "", ""
            try:
                span = (json.loads(d.pop("payload") or "{}") or {}).get("span") or {}
                quote = span.get("verbatim_quote") or ""
                xpath = span.get("section_xpath") or ""
            except Exception as exc:   # noqa: BLE001 — a bad row must not break the list
                log.debug("could not read the span of %s: %s", d.get("statement_id"), exc)
                d.pop("payload", None)
            d["quote"] = quote
            d["section_xpath"] = xpath
        # Every relationship each statement appears in, not only the one it was
        # first grounded for.
        appears = self.kers_for_public_ids([d.get("public_id") for d in out])
        for d in out:
            d["appears_in_kers"] = appears.get(d.get("public_id") or "") or [
                {"ker_id": d["ker_id"], "evaluation_id": d["evaluation_id"], "version": None}
            ]
        return out

    def bank_stats(self) -> dict:
        row = self.conn.execute(
            "SELECT COUNT(*), "
            "COUNT(*) FILTER (WHERE validation_status='accepted'), "
            "COUNT(*) FILTER (WHERE validation_status='pending'), "
            "COUNT(*) FILTER (WHERE validation_status='rejected'), "
            "COUNT(DISTINCT ker_id) FROM statement_bank"
        ).fetchone()
        total, accepted, pending, rejected, kers = row if row else (0, 0, 0, 0, 0)
        return {
            "total": total, "validated": accepted, "unvalidated": pending,
            "rejected": rejected, "distinct_kers": kers,
        }

    def get_bank_entry(self, statement_id: str) -> dict | None:
        row = self.conn.execute(
            "SELECT statement_id, evaluation_id, ker_id, validation_status "
            "FROM statement_bank WHERE statement_id=?",
            [statement_id],
        ).fetchone()
        if not row:
            return None
        return {
            "statement_id": row[0], "evaluation_id": row[1],
            "ker_id": row[2], "validation_status": row[3],
        }

    # ── user validations ──────────────────────────────────────────────────────

    def save_validation(self, v: UserValidation) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO user_validations VALUES (?,?,?,?,?,?,?)",
            [v.id, v.evaluation_id, v.user_session,
             v.statement_id, v.action.value if hasattr(v.action, 'value') else v.action,
             v.rationale, v.timestamp],
        )
        # Update statement status in shared table based on most-recent action
        action_val = v.action.value if hasattr(v.action, 'value') else v.action
        self.conn.execute(
            "UPDATE grounded_statements SET status=? WHERE id=?",
            [action_val, v.statement_id],
        )
        # Keep the reusable bank in sync so the validated/non-validated tag (and the
        # never-reuse-rejected rule) reflect the latest human decision.
        self.conn.execute(
            "UPDATE statement_bank SET validation_status=? WHERE statement_id=?",
            [action_val, v.statement_id],
        )

    def get_validations(self, evaluation_id: str, user_session: str) -> list[UserValidation]:
        rows = self.conn.execute(
            "SELECT id,evaluation_id,user_session,statement_id,action,rationale,timestamp "
            "FROM user_validations WHERE evaluation_id=? AND user_session=?",
            [evaluation_id, user_session],
        ).fetchall()
        return [
            UserValidation(
                id=r[0], evaluation_id=r[1], user_session=r[2],
                statement_id=r[3], action=r[4], rationale=r[5], timestamp=r[6],
            )
            for r in rows
        ]

    # ── JATS cache ────────────────────────────────────────────────────────────

    def cache_jats(self, pmcid: str, xml_text: str, fetched_at,
                   *, sha256: str | None = None) -> str:
        """Store ONE revision of a paper's JATS body; return its content address.

        A later fetch of the same PMCID adds a revision instead of replacing the
        stored body: PMC revises open-access full text, and an evaluation is
        grounded in the exact bytes it read. Keyed on (pmcid, jats_sha256),
        INSERT OR REPLACE can therefore only ever rewrite bytes identical to
        those already there.
        """
        sha = sha256 or jats_digest(xml_text)
        self.conn.execute(
            "INSERT OR REPLACE INTO pmcid_cache "
            "(pmcid, jats_sha256, jats_xml, fetched_at) VALUES (?,?,?,?)",
            [pmcid, sha, xml_text, fetched_at],
        )
        return sha

    def get_cached_jats(self, pmcid: str, sha: str | None = None) -> str | None:
        """The cached body: the newest revision, or the exact one named by ``sha``.

        Newest-by-default keeps a routine run on the current text. A replay
        passes the sha the original run recorded, which is the only way to read
        the same text twice once a paper has more than one revision.
        """
        if sha:
            row = self.conn.execute(
                "SELECT jats_xml FROM pmcid_cache WHERE pmcid=? AND jats_sha256=?",
                [pmcid, sha],
            ).fetchone()
        else:
            row = self.conn.execute(
                "SELECT jats_xml FROM pmcid_cache WHERE pmcid=? "
                "ORDER BY fetched_at DESC, jats_sha256 DESC LIMIT 1",
                [pmcid],
            ).fetchone()
        return row[0] if row else None

    def list_jats_revisions(self, pmcid: str) -> list[dict]:
        """Every stored revision of one paper, newest first."""
        rows = self.conn.execute(
            # CAST: DuckDB 2.0 needs pytz to hand a TIMESTAMPTZ back to Python and
            # pytz is not a declared dependency of this project, so every
            # timestamp this module returns is an ISO-8601 string.
            "SELECT jats_sha256, CAST(fetched_at AS VARCHAR), length(jats_xml) "
            "FROM pmcid_cache "
            "WHERE pmcid=? ORDER BY fetched_at DESC, jats_sha256 DESC",
            [pmcid],
        ).fetchall()
        return [{"jats_sha256": r[0], "fetched_at": r[1], "length": r[2]} for r in rows]

    # ── Corpus manifest ───────────────────────────────────────────────────────

    #: Column order of ``corpus_manifest``, used by both helpers below so the
    #: two cannot drift apart.
    MANIFEST_COLUMNS: tuple[str, ...] = (
        "evaluation_id", "rank", "source", "pmcid", "pmid", "doi",
        "fulltext_status", "fetched_at", "jats_sha256", "paragraph_count",
    )

    def save_corpus_manifest(self, evaluation_id: str, rows: list[dict]) -> int:
        """Replace this evaluation's manifest with ``rows``; return how many.

        Replaced rather than appended: a re-assessment of the same evaluation
        id has a new corpus, and two manifests for one evaluation would make
        every count read off it ambiguous.
        """
        self.conn.execute(
            "DELETE FROM corpus_manifest WHERE evaluation_id=?", [evaluation_id])
        cols = ",".join(self.MANIFEST_COLUMNS)
        marks = ",".join("?" for _ in self.MANIFEST_COLUMNS)
        for row in rows:
            payload = dict(row)
            payload["evaluation_id"] = evaluation_id
            self.conn.execute(
                f"INSERT INTO corpus_manifest ({cols}) VALUES ({marks})",
                [payload.get(c) for c in self.MANIFEST_COLUMNS],
            )
        return len(rows)

    def get_corpus_manifest(self, evaluation_id: str) -> list[dict]:
        """This evaluation's manifest in fetch order."""
        # fetched_at is cast for the reason given in list_jats_revisions.
        cols = ",".join(
            f"CAST({c} AS VARCHAR)" if c == "fetched_at" else c
            for c in self.MANIFEST_COLUMNS
        )
        rows = self.conn.execute(
            f"SELECT {cols} FROM corpus_manifest WHERE evaluation_id=? ORDER BY rank",
            [evaluation_id],
        ).fetchall()
        return [dict(zip(self.MANIFEST_COLUMNS, r)) for r in rows]

    def close(self) -> None:
        """Close the owning connection, releasing the file lock.

        Closing the OWNING connection is what matters: every per-thread cursor
        taken from it becomes unusable, and the thread-locals holding them die
        with their threads. Closing ``self.conn`` here would close only the
        calling thread's cursor and leave the file locked.
        """
        self._conn.close()
