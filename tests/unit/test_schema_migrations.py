"""
D-01: the store has a schema version and a numbered migration runner.

What stood here before was a hard-coded list of (table, column, type) triples
replayed with ADD COLUMN IF NOT EXISTS on every open. It could express nothing
else — no type change, no key change, no backfill, no drop — every failure went
to log.debug, and with no recorded version an older and a newer database were
indistinguishable at open time.
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import importlib
import pytest

from backend.store import db as store_db
from backend.store.db import (
    CausalityStore,
    Migration,
    MigrationError,
    SchemaVersionTooNew,
    code_schema_version,
    register_migration,
    run_migrations,
    schema_version,
)


@pytest.fixture()
def conn(tmp_path: Path):
    c = duckdb.connect(str(tmp_path / "m.duckdb"))
    yield c
    c.close()


def _adds_table(name: str):
    def _apply(conn) -> None:
        conn.execute(f"CREATE TABLE IF NOT EXISTS {name} (x INTEGER)")
    return _apply


def test_applying_a_migration_records_one_row_and_reopening_is_a_no_op(conn):
    mig = [Migration(1, "add widgets", _adds_table("widgets"))]
    assert schema_version(conn) == 0

    assert run_migrations(conn, mig) == [1]
    assert schema_version(conn) == 1
    assert conn.execute("SELECT count(*) FROM schema_meta").fetchone()[0] == 1
    assert conn.execute("SELECT count(*) FROM widgets").fetchone()[0] == 0

    # Second open: nothing applied, nothing recorded twice.
    assert run_migrations(conn, mig) == []
    assert conn.execute("SELECT count(*) FROM schema_meta").fetchone()[0] == 1


def test_a_pending_migration_is_applied_on_top_of_an_existing_version(conn):
    run_migrations(conn, [Migration(1, "add widgets", _adds_table("widgets"))])
    applied = run_migrations(conn, [
        Migration(1, "add widgets", _adds_table("widgets")),
        Migration(2, "add gadgets", _adds_table("gadgets")),
    ])
    assert applied == [2]
    assert schema_version(conn) == 2
    assert conn.execute("SELECT count(*) FROM schema_meta").fetchone()[0] == 2


def test_a_database_ahead_of_the_code_is_refused(conn):
    """A DB stamped N+1 opened by code that knows only N raises, naming both."""
    mig = [Migration(1, "add widgets", _adds_table("widgets"))]
    run_migrations(conn, mig)
    conn.execute(
        "INSERT INTO schema_meta (version, applied_at, description) "
        "VALUES (2, now(), 'written by a newer Ponder')")
    with pytest.raises(SchemaVersionTooNew) as exc:
        run_migrations(conn, mig)
    assert "2" in str(exc.value) and "1" in str(exc.value)


def test_a_failing_migration_raises_instead_of_being_logged(conn, caplog):
    def _boom(conn) -> None:
        conn.execute("CREATE TABLE broken (x INTEGER)")
        raise RuntimeError("backfill could not complete")

    with pytest.raises(MigrationError) as exc:
        run_migrations(conn, [Migration(1, "deliberately broken", _boom)])
    assert "deliberately broken" in str(exc.value)
    assert "backfill could not complete" in str(exc.value)
    # The failure is NOT recorded as applied, so the next open retries it.
    assert schema_version(conn) == 0
    assert conn.execute("SELECT count(*) FROM schema_meta").fetchone()[0] == 0


def test_store_refuses_to_open_a_database_from_a_newer_schema(tmp_path: Path):
    path = str(tmp_path / "future.duckdb")
    store = CausalityStore(path)
    future = code_schema_version() + 1
    store.conn.execute(
        "INSERT INTO schema_meta (version, applied_at, description) VALUES (?, now(), ?)",
        [future, "from the future"])
    store.close()
    with pytest.raises(SchemaVersionTooNew) as exc:
        CausalityStore(path)
    assert str(future) in str(exc.value)
    # The ceiling is per file (a statements-only migration does not raise the
    # assessments file's), so the message names that file's own ceiling.
    assert "knows only up to version" in str(exc.value)


def test_registered_migrations_are_ordered_and_versions_unique():
    versions = [m.version for m in store_db._MIGRATIONS]
    assert versions == sorted(versions)
    assert len(versions) == len(set(versions))
    assert code_schema_version() == max(versions)
    with pytest.raises(ValueError):
        register_migration(versions[0], "clashing version", _adds_table("nope"))


def test_a_fresh_store_records_every_shipped_migration(tmp_path: Path):
    store = CausalityStore(str(tmp_path / "fresh.duckdb"))
    try:
        # Versions are recorded per file: each file holds the migrations that touch it.
        rows = []
        for logical, cat in store._catalog.items():
            got = store.conn.execute(
                f'SELECT version, description FROM "{cat}".main.schema_meta '
                "ORDER BY version").fetchall()
            assert [r[0] for r in got] == [
                m.version for m in store_db._MIGRATIONS if logical in m.dbs]
            rows += got
        assert all(r[1] for r in rows), "every applied version records what it did"
    finally:
        store.close()


def test_a_database_this_code_migrated_can_be_reopened(tmp_path):
    """The regression that broke every sign-in on 2026-12-01.

    ``check_schema_version()`` runs before ``_migrate()``, and the AOP layer
    registers migrations 4 and 5 from an extension module named in
    ``MIGRATION_MODULES``. While those modules were imported only inside
    ``_migrate()``, the first open saw a ceiling of 3, applied 1-5 and stamped
    5 — and every open afterwards compared a recorded 5 against a ceiling of 3
    and refused the database this very code had just written. The store could
    not open at all, which surfaced far away as a KeyError on the caller's
    role.
    """
    path = str(tmp_path / "reopen.duckdb")
    first = CausalityStore(path)
    stamped = schema_version(first.conn, first._catalog["assessments"])
    first.close()

    assert stamped == code_schema_version(db="assessments"), (
        "the first open must leave the database at the code's own ceiling")

    second = CausalityStore(path)          # must not raise SchemaVersionTooNew
    assert schema_version(second.conn, second._catalog["assessments"]) == stamped, (
        "reopening must apply nothing")
    second.close()


def test_the_version_ceiling_covers_extension_migrations():
    """The ceiling must count migrations registered by MIGRATION_MODULES.

    Asserted on the module's public arithmetic rather than on a literal, so
    adding migration 6 does not need this test edited; what it pins is that the
    extension modules are loaded before the comparison, not after.
    """
    import backend.store.db as db

    assert db.MIGRATION_MODULES, "this test is meaningless with no extension modules"
    db.load_migration_modules()
    registered = {m.version for m in db._MIGRATIONS}
    assert db.code_schema_version() == max(registered)
    for module in db.MIGRATION_MODULES:
        mod = importlib.import_module(module)
        # A module that declares its migrations as a (number, name, sql) table
        # is checked against that table. A module that calls register_migration
        # directly (backend.store.entity_ids) has no such table; importing it is
        # what registers its versions, and the ceiling assertion above covers it.
        table = getattr(mod, "MIGRATIONS", None)
        base = getattr(mod, "_GLOBAL_MIGRATION_BASE", None)
        if table is None or base is None:
            continue
        own = {n + base for n, _name, _sql in table}
        assert own <= registered, f"{module} registered {own - registered} nowhere"

    # Migration 27 is RESERVED for NRL-03's build-identity columns (owner
    # decision D-10): the store lane numbers from 7, and a lane that took 6
    # would make the two uncombinable.
    assert 7 in registered, "entity_aliases (NA-04) is migration 7"
    assert db.code_schema_version() >= 7
