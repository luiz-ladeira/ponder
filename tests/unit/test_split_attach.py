"""The attach machinery behind PONDER_SPLIT_DB (database separation, step 2).

Every database here is a temporary file under pytest's tmp_path. Nothing opens
the live files under data/. Flag off, the store is the single file it always
was; flag on, it opens the assessments file and ATTACHes statements (``stm``)
and users (``usr``).
"""
from __future__ import annotations

import os
import re
import threading
from pathlib import Path

import duckdb
import pytest

from backend.store import catalogue_map as cmap
from backend.store import db as store_db
from backend.store.db import (
    CausalityStore, SchemaVersionTooNew, SplitSetIncomplete,
    code_schema_version, load_migration_modules, run_split_migrations)

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture()
def split_on(monkeypatch):
    monkeypatch.setenv("PONDER_SPLIT_DB", "1")


def _clear_path_env(monkeypatch):
    for name in ("ASSESSMENTS_DB_PATH", "STATEMENTS_DB_PATH", "USERS_DB_PATH",
                 "DB_PATH"):
        monkeypatch.delenv(name, raising=False)


def _tables(store, kind="BASE TABLE"):
    rows = store.conn.execute(
        "SELECT table_catalog, table_name FROM information_schema.tables "
        "WHERE table_schema = 'main' AND table_type = ?", [kind]).fetchall()
    return {(c, t) for c, t in rows}


def _catalogue_of(store, logical):
    return store._catalog[logical]


# ── flag off ─────────────────────────────────────────────────────────────────

def test_flag_off_is_the_single_file_it_always_was(tmp_path, monkeypatch):
    monkeypatch.setenv("PONDER_SPLIT_DB", "0")
    store = CausalityStore(str(tmp_path / "t.duckdb"))
    try:
        assert store._split is False
        tables = _tables(store)
        assert {c for c, _ in tables} == {"t"}
        names = {t for _, t in tables}
        assert {"evaluations", "statement_use", "users",
                "statement_id_seq", "schema_meta"} <= names
        assert "public_id_seq" not in names and "project_id_seq" not in names
    finally:
        store.close()
    assert sorted(p.name for p in tmp_path.iterdir()
                  if ".pre-migration" not in p.name) == ["t.duckdb"]


@pytest.mark.parametrize("value", ["0", "false", "no", "off", " OFF "])
def test_flag_values_that_mean_off(monkeypatch, value):
    monkeypatch.setenv("PONDER_SPLIT_DB", value)
    assert cmap.split_enabled() is False


@pytest.mark.parametrize("value", [None, "", "1", "yes", "on", "true"])
def test_split_is_the_default(monkeypatch, value):
    # Rollout step 6: unset is the three-file layout; 0 is the escape hatch.
    if value is None:
        monkeypatch.delenv("PONDER_SPLIT_DB", raising=False)
    else:
        monkeypatch.setenv("PONDER_SPLIT_DB", value)
    assert cmap.split_enabled() is True


def test_the_escape_hatch_makes_one_file_and_the_default_three(tmp_path, monkeypatch):
    one, three = tmp_path / "one", tmp_path / "three"
    one.mkdir(); three.mkdir()
    monkeypatch.setenv("PONDER_SPLIT_DB", "0")
    s = CausalityStore(str(one / "t.duckdb")); s.close()
    monkeypatch.delenv("PONDER_SPLIT_DB", raising=False)
    s = CausalityStore(str(three / "t.duckdb")); s.close()
    keep = lambda d: sorted(p.name for p in d.iterdir()
                            if p.suffix == ".duckdb")
    assert keep(one) == ["t.duckdb"]
    assert keep(three) == ["t.duckdb", "t.statements.duckdb", "t.users.duckdb"]


def test_flag_off_allocators_share_the_one_table(monkeypatch):
    monkeypatch.setenv("PONDER_SPLIT_DB", "0")
    assert {cmap.allocator_table(k)
            for k in ("statement", "assessment", "project")} == {"statement_id_seq"}


# ── flag on, fresh install ───────────────────────────────────────────────────

def test_fresh_install_creates_three_files_with_tables_in_the_mapped_catalogue(
        tmp_path, split_on):
    store = CausalityStore(str(tmp_path / "t.duckdb"))
    try:
        for name in ("t.duckdb", "t.statements.duckdb", "t.users.duckdb"):
            assert (tmp_path / name).exists(), name
        found = _tables(store)
        views = _tables(store, "VIEW")
        by_name: dict[str, set[str]] = {}
        for catalog, table in found:
            by_name.setdefault(table, set()).add(catalog)
        for table, catalogs in by_name.items():
            if table in cmap.PER_FILE_TABLES:
                assert catalogs == set(store._catalog.values())
                continue
            logical = cmap.TABLE_FILE[table]
            assert catalogs == {_catalogue_of(store, logical)}, table
        # Every mapped table is there, except the ones created lazily by their
        # ensure_table helper (snapshot_releases).
        lazy = {"snapshot_releases"}
        assert set(cmap.TABLE_FILE) - lazy <= set(by_name)
        # The lazy one lands in the main (assessments) file.
        from backend.sources import snapshot_releases
        snapshot_releases.ensure_table(store.conn)
        landed = {c for c, t in _tables(store) if t == "snapshot_releases"}
        assert landed == {_catalogue_of(store, cmap.ASSESSMENTS)}
        # Views stay with their tables.
        assert {t for _, t in views} == set(cmap.VIEW_FILE)
        assert {c for c, _ in views} == {_catalogue_of(store, cmap.ASSESSMENTS)}
    finally:
        store.close()


def test_every_mapped_table_has_one_logical_file():
    assert set(cmap.TABLE_FILE.values()) <= set(cmap.ALL_DBS)
    assert not (set(cmap.TABLE_FILE) & cmap.PER_FILE_TABLES)
    assert not (set(cmap.TABLE_FILE) & cmap.TRANSIENT)


def test_unqualified_names_resolve_from_a_worker_thread(tmp_path, split_on):
    store = CausalityStore(str(tmp_path / "t.duckdb"))
    out: list = []

    def work():
        cur = store.conn
        out.append(cur.execute(
            "SELECT (SELECT count(*) FROM evaluations),"
            "       (SELECT count(*) FROM statement_use),"
            "       (SELECT count(*) FROM users),"
            "       (SELECT count(*) FROM evaluations e "
            "          JOIN evaluation_projects ep ON ep.evaluation_id = e.id)"
        ).fetchone())
        cur.execute(
            # Columns named: the split table also has legacy_session (step 4).
            "INSERT INTO user_validations (id,evaluation_id,user_session,"
            "statement_id,action,rationale,timestamp) VALUES "
            "('v1','e','u','s','accepted',NULL, now())")
        out.append(cur.execute(
            "SELECT count(*) FROM user_validations").fetchone()[0])

    try:
        t = threading.Thread(target=work)
        t.start()
        t.join()
        assert out[0][2] >= 1          # the seeded administrator, from usr
        assert out[0][0] == 0 and out[0][1] == 0 and out[0][3] == 0
        assert out[1] == 1
        # The row went to the statements file, nowhere else.
        stm = store.conn.execute(
            'SELECT count(*) FROM stm.main.user_validations').fetchone()[0]
        assert stm == 1
    finally:
        store.close()


def test_search_path_is_per_cursor_and_names_the_catalogue(tmp_path, split_on):
    store = CausalityStore(str(tmp_path / "my-db.v1.duckdb"))
    try:
        assert store._catalog[cmap.ASSESSMENTS] == "my-db"
        cur = store._cursor_for(cmap.STATEMENTS)
        try:
            assert cur.execute("SELECT current_database()").fetchone()[0] == "stm"
        finally:
            cur.close()
        assert store.conn.execute(
            "SELECT current_database()").fetchone()[0] == "my-db"
    finally:
        store.close()


# ── the duplicate-name guard ─────────────────────────────────────────────────

def _duplicates(store) -> dict[str, set[str]]:
    by_name: dict[str, set[str]] = {}
    for catalog, table in _tables(store) | _tables(store, "VIEW"):
        by_name.setdefault(table, set()).add(catalog)
    return {t: c for t, c in by_name.items()
            if len(c) > 1 and t not in cmap.PER_FILE_TABLES}


def test_no_table_name_exists_in_two_catalogues(tmp_path, split_on):
    store = CausalityStore(str(tmp_path / "t.duckdb"))
    try:
        assert _duplicates(store) == {}
    finally:
        store.close()


def test_the_duplicate_guard_fires_on_a_duplicated_name(tmp_path, split_on):
    store = CausalityStore(str(tmp_path / "t.duckdb"))
    try:
        # The mistake the guard exists for: CREATE TABLE IF NOT EXISTS run on
        # the wrong first catalogue silently makes a second table.
        cur = store._cursor_for(cmap.STATEMENTS)
        try:
            cur.execute("CREATE TABLE IF NOT EXISTS evaluations (id VARCHAR)")
        finally:
            cur.close()
        assert set(_duplicates(store)) == {"evaluations"}
    finally:
        store.close()


# ── fail closed ──────────────────────────────────────────────────────────────

def _fresh_set(tmp_path):
    store = CausalityStore(str(tmp_path / "t.duckdb"))
    store.close()
    return tmp_path / "t.duckdb"


def test_a_missing_users_file_next_to_data_fails_closed(tmp_path, split_on):
    main = _fresh_set(tmp_path)
    users = tmp_path / "t.users.duckdb"
    users.unlink()
    with pytest.raises(SplitSetIncomplete):
        CausalityStore(str(main))
    assert not users.exists()           # never silently recreated
    duckdb.connect(str(main)).close()    # and the lock was released


def test_a_missing_main_file_beside_siblings_fails_closed(tmp_path, split_on):
    main = _fresh_set(tmp_path)
    main.unlink()
    with pytest.raises(SplitSetIncomplete):
        CausalityStore(str(main))
    assert not main.exists()


def test_a_legacy_single_file_database_is_split_with_the_flag_on(
        tmp_path, monkeypatch):
    """Rollout step 4 replaced the step 2 refusal: the legacy file is split
    (tests/unit/test_split_migration.py covers the details)."""
    monkeypatch.setenv("PONDER_SPLIT_DB", "0")
    legacy = CausalityStore(str(tmp_path / "t.duckdb"))
    legacy.close()
    monkeypatch.setenv("PONDER_SPLIT_DB", "1")
    CausalityStore(str(tmp_path / "t.duckdb")).close()
    assert (tmp_path / "t.users.duckdb").exists()
    assert (tmp_path / "t.statements.duckdb").exists()
    assert list(tmp_path.glob("t.duckdb.pre-split-2*"))


def test_a_stray_sibling_beside_a_legacy_file_is_still_refused(
        tmp_path, monkeypatch):
    monkeypatch.setenv("PONDER_SPLIT_DB", "0")
    CausalityStore(str(tmp_path / "t.duckdb")).close()
    duckdb.connect(str(tmp_path / "t.users.duckdb")).close()
    monkeypatch.setenv("PONDER_SPLIT_DB", "1")
    with pytest.raises(SplitSetIncomplete):
        CausalityStore(str(tmp_path / "t.duckdb"))
    assert not (tmp_path / "t.statements.duckdb").exists()


def test_an_empty_main_file_may_be_completed(tmp_path, split_on):
    """A crash during the very first creation leaves an empty main file."""
    main = tmp_path / "t.duckdb"
    duckdb.connect(str(main)).close()
    store = CausalityStore(str(main))
    store.close()
    assert (tmp_path / "t.users.duckdb").exists()


def test_an_empty_main_file_beside_a_populated_sibling_fails_closed(
        tmp_path, split_on):
    """Main empty, statements populated, users missing: never invent users."""
    duckdb.connect(str(tmp_path / "t.duckdb")).close()
    con = duckdb.connect(str(tmp_path / "t.statements.duckdb"))
    con.execute("CREATE TABLE x (a INTEGER)")
    con.close()
    with pytest.raises(SplitSetIncomplete):
        CausalityStore(str(tmp_path / "t.duckdb"))
    assert not (tmp_path / "t.users.duckdb").exists()


def test_a_second_store_on_the_same_path_is_the_known_limitation_of_attach(
        tmp_path, split_on):
    """Documents why run_ker_assessment now takes the caller's store."""
    import inspect

    from backend.agent.orchestrator import run_ker_assessment
    assert "store" in inspect.signature(run_ker_assessment).parameters


def test_a_catalogue_name_that_collides_with_an_alias_is_refused(
        tmp_path, split_on):
    with pytest.raises(RuntimeError, match="collides"):
        CausalityStore(str(tmp_path / "usr.duckdb"))


# ── per-file schema_meta and ceiling ─────────────────────────────────────────

def _recorded(store, logical):
    return {r[0] for r in store.conn.execute(
        f'SELECT version FROM "{store._catalog[logical]}".main.schema_meta'
    ).fetchall()}


def test_each_file_records_what_touched_it(tmp_path, split_on):
    store = CausalityStore(str(tmp_path / "t.duckdb"))
    try:
        load_migration_modules()
        for logical in cmap.ALL_DBS:
            recorded = _recorded(store, logical)
            assert max(recorded) == code_schema_version(db=logical), logical
            expected = {m.version for m in store_db._MIGRATIONS
                        if logical in m.dbs}
            assert recorded == expected, logical
        assert 13 in _recorded(store, cmap.STATEMENTS)
        assert 13 not in (_recorded(store, cmap.ASSESSMENTS)
                          | _recorded(store, cmap.USERS))
        assert 6 in _recorded(store, cmap.USERS)
        assert 6 in _recorded(store, cmap.ASSESSMENTS)
        assert 6 not in _recorded(store, cmap.STATEMENTS)
        for logical in cmap.ALL_DBS:
            assert 1 in _recorded(store, logical)
    finally:
        store.close()


def test_a_second_open_applies_nothing_and_is_not_refused(tmp_path, split_on):
    _fresh_set(tmp_path)
    store = CausalityStore(str(tmp_path / "t.duckdb"))
    try:
        assert store._pending_versions() == []
        assert run_split_migrations(store) == []
    finally:
        store.close()


def test_a_file_ahead_of_its_own_ceiling_is_refused_by_name(tmp_path, split_on):
    main = _fresh_set(tmp_path)
    raw = duckdb.connect(str(tmp_path / "t.statements.duckdb"))
    raw.execute("INSERT INTO schema_meta VALUES (999, now(), 'from the future')")
    raw.close()
    with pytest.raises(SchemaVersionTooNew, match="statements"):
        CausalityStore(str(main))
    duckdb.connect(str(main)).close()    # lock released


def test_every_registered_migration_names_a_valid_home():
    load_migration_modules()
    for mig in store_db._MIGRATIONS:
        assert mig.dbs and set(mig.dbs) <= set(cmap.ALL_DBS), mig.version
    with pytest.raises(ValueError):
        store_db.register_migration(10_000, "bad", lambda c: None, dbs=("nope",))


def test_migrations_that_span_files_can_run_twice(tmp_path, split_on):
    store = CausalityStore(str(tmp_path / "t.duckdb"))
    try:
        before = _tables(store)
        for version in (1, 6, 13):
            mig = next(m for m in store_db._MIGRATIONS if m.version == version)
            for _ in range(2):
                cur = store._cursor_for(mig.dbs[0])
                try:
                    mig.apply(cur)
                finally:
                    cur.close()
        assert _tables(store) == before
    finally:
        store.close()


def test_migration_13_rebuilds_a_legacy_statements_table_in_its_own_file(
        tmp_path, split_on):
    """The rebuild creates, drops and renames on the statements file and reads
    evaluations (another file) through a join."""
    main = tmp_path / "t.duckdb"
    store = CausalityStore(str(main))
    store.conn.execute(
        "INSERT INTO evaluations (id, ker_id, version, snapshot_ver, "
        "is_canonical, payload, created_at) "
        "VALUES ('e1','KER-9',1,'s',FALSE,'{}', now())")
    store.conn.execute("DROP TABLE IF EXISTS stm.main.grounded_statements")
    store.conn.execute(
        "CREATE TABLE stm.main.grounded_statements (id VARCHAR PRIMARY KEY, "
        "evaluation_id VARCHAR, consideration VARCHAR NOT NULL, "
        "status VARCHAR NOT NULL DEFAULT 'pending', payload JSON NOT NULL, "
        "public_id VARCHAR)")
    store.conn.execute(
        "INSERT INTO stm.main.grounded_statements VALUES "
        "('s1','e1','c','pending','{}',NULL)")
    store.conn.execute("DELETE FROM stm.main.schema_meta WHERE version = 13")
    store.close()
    store = CausalityStore(str(main))
    try:
        row = store.conn.execute(
            "SELECT subject_kind, subject_id FROM grounded_statements "
            "WHERE id='s1'").fetchone()
        assert row == ("ker", "KER-9")
        assert _duplicates(store) == {}
        assert 13 in _recorded(store, cmap.STATEMENTS)
    finally:
        store.close()


# ── the pre-migration copy and the checkpoint ────────────────────────────────

def test_the_pre_migration_copy_is_one_set_under_one_timestamp(
        tmp_path, split_on):
    store = CausalityStore(str(tmp_path / "t.duckdb"))
    store.close()
    copies = sorted(p.name for p in tmp_path.iterdir()
                    if ".pre-migration-v" in p.name and not p.name.endswith(".wal"))
    assert len(copies) == 3
    stamps = {re.search(r"-(\d{8}T\d{6}Z)$", n).group(1) for n in copies}
    assert len(stamps) == 1
    assert {n.split(".pre-migration")[0] for n in copies} == {
        "t.duckdb", "t.statements.duckdb", "t.users.duckdb"}


def test_close_checkpoints_every_catalogue(tmp_path, split_on):
    store = CausalityStore(str(tmp_path / "t.duckdb"))
    store.conn.execute(
        "INSERT INTO user_validations (id,evaluation_id,user_session,"
        "statement_id,action,rationale,timestamp) VALUES "
        "('v1','e','u','s','accepted',NULL, now())")
    store.close()
    assert not [p for p in tmp_path.iterdir() if p.name.endswith(".wal")]
    raw = duckdb.connect(str(tmp_path / "t.statements.duckdb"))
    try:
        assert raw.execute("SELECT count(*) FROM user_validations").fetchone()[0] == 1
    finally:
        raw.close()


def test_in_memory_split_store_opens(split_on):
    store = CausalityStore(":memory:")
    try:
        assert {t for _, t in _tables(store)} >= {"evaluations", "users"}
    finally:
        store.close()


# ── configuration ────────────────────────────────────────────────────────────

def test_siblings_derive_from_the_stem(monkeypatch):
    _clear_path_env(monkeypatch)
    p = cmap.resolve_paths(str(Path("x") / "t.duckdb"))
    assert Path(p.assessments).name == "t.duckdb"
    assert Path(p.statements).name == "t.statements.duckdb"
    assert Path(p.users).name == "t.users.duckdb"
    assert Path(p.users).parent == Path("x")


def test_db_path_alone_still_works(monkeypatch):
    _clear_path_env(monkeypatch)
    monkeypatch.setenv("DB_PATH", str(Path("d") / "old.duckdb"))
    p = cmap.resolve_paths()
    assert Path(p.assessments).name == "old.duckdb"
    assert Path(p.users).name == "old.users.duckdb"
    assert cmap.primary_db_path() == str(Path("d") / "old.duckdb")


def test_assessments_db_path_wins_over_db_path(monkeypatch):
    _clear_path_env(monkeypatch)
    monkeypatch.setenv("DB_PATH", "old.duckdb")
    monkeypatch.setenv("ASSESSMENTS_DB_PATH", "new.duckdb")
    assert cmap.resolve_paths().assessments == "new.duckdb"
    assert cmap.primary_db_path() == "new.duckdb"


def test_explicit_sibling_paths_are_honoured(monkeypatch):
    _clear_path_env(monkeypatch)
    monkeypatch.setenv("ASSESSMENTS_DB_PATH", "a.duckdb")
    monkeypatch.setenv("STATEMENTS_DB_PATH", "elsewhere/s.duckdb")
    monkeypatch.setenv("USERS_DB_PATH", "elsewhere/u.duckdb")
    p = cmap.resolve_paths()
    assert (p.statements, p.users) == ("elsewhere/s.duckdb", "elsewhere/u.duckdb")
    # A path handed to the constructor always derives its siblings.
    q = cmap.resolve_paths("t.duckdb")
    assert (q.statements, q.users) == ("t.statements.duckdb", "t.users.duckdb")


def test_memory_stays_memory(monkeypatch):
    _clear_path_env(monkeypatch)
    p = cmap.resolve_paths(":memory:")
    assert (p.assessments, p.statements, p.users) == (":memory:",) * 3


def test_the_env_alone_opens_a_split_store(tmp_path, monkeypatch, split_on):
    _clear_path_env(monkeypatch)
    monkeypatch.setenv("DB_PATH", str(tmp_path / "e.duckdb"))
    store = CausalityStore()
    store.close()
    assert (tmp_path / "e.users.duckdb").exists()


# ── allocators ───────────────────────────────────────────────────────────────

def _seq_rows(store, table):
    return {r[0] for r in store.conn.execute(
        f"SELECT prefix FROM {table}").fetchall()}


def test_allocators_write_one_catalogue_each(tmp_path, split_on):
    from backend.catalogue.method_ids import allocate_method_id
    from backend.store.entity_ids import mint_canonical_id
    from backend.store.project_ids import next_project_id
    store = CausalityStore(str(tmp_path / "t.duckdb"))
    try:
        conn = store.conn
        next_project_id(conn)
        allocate_method_id(conn, "assay")
        mint_canonical_id(conn, "ke")
        store._next_public_id("PSXYZ")
        assert "PJ" in _seq_rows(store, "usr.main.project_id_seq")
        assert not any(p.startswith("PJ") for p in
                       _seq_rows(store, "statement_id_seq")
                       | _seq_rows(store, "public_id_seq"))
        pub = _seq_rows(store, "public_id_seq")
        assert any(p.startswith("PM") for p in pub) and len(pub) == 2
        assert _seq_rows(store, "statement_id_seq") == {"PSXYZ"}
        assert _seq_rows(store, "usr.main.project_id_seq") == {"PJ"}
    finally:
        store.close()


def test_flag_off_allocators_still_use_statement_id_seq(tmp_path, monkeypatch):
    monkeypatch.setenv("PONDER_SPLIT_DB", "0")
    from backend.catalogue.method_ids import allocate_method_id
    from backend.store.entity_ids import mint_canonical_id
    from backend.store.project_ids import next_project_id
    store = CausalityStore(str(tmp_path / "t.duckdb"))
    try:
        next_project_id(store.conn)
        allocate_method_id(store.conn, "assay")
        mint_canonical_id(store.conn, "ker")
        assert len(_seq_rows(store, "statement_id_seq")) == 3
    finally:
        store.close()


# ── static guards over the source ────────────────────────────────────────────

def _backend_sources():
    for path in sorted((ROOT / "backend").rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        yield path, path.read_text(encoding="utf-8")


_CREATE = re.compile(
    r"CREATE (?:OR REPLACE )?(?:TABLE|VIEW)(?: IF NOT EXISTS)? ([a-z_][a-z0-9_]*)")


def test_no_created_table_or_view_is_unmapped():
    known = (set(cmap.TABLE_FILE) | set(cmap.VIEW_FILE) | cmap.TRANSIENT | cmap.DROPPED_TABLES
             | cmap.PER_FILE_TABLES)
    unmapped = {}
    for path, text in _backend_sources():
        if path.name == "llm_concurrency.py":      # SQLite, not DuckDB
            continue
        for name in _CREATE.findall(text):
            if name not in known:
                unmapped.setdefault(name, path.name)
    assert unmapped == {}, (
        "assign these to a file in backend/store/catalogue_map.py: "
        f"{unmapped}")


def test_the_base_ddl_splits_without_loss():
    parts = cmap.split_base_ddl(store_db.DDL)
    names = [n for block in parts.values()
             for n in re.findall(r"CREATE TABLE IF NOT EXISTS (\w+)", block)]
    assert sorted(names) == sorted(
        re.findall(r"CREATE TABLE IF NOT EXISTS (\w+)", store_db.DDL))
    assert "evaluations" in parts[cmap.ASSESSMENTS]
    assert "statement_bank" in parts[cmap.STATEMENTS]


#: The explicit transactions that exist today and the one file each writes.
#: A new ``.begin(`` must be added here with its file, after checking it.
_TRANSACTIONS = {"backend/api/admin.py": (3, cmap.USERS),
                 "backend/run_usage.py": (1, cmap.ASSESSMENTS)}      # run_llm_usage rows

_WRITE = re.compile(
    r"(?:INSERT(?: OR \w+)? INTO|UPDATE|DELETE FROM)\s+([a-z_][a-z0-9_]*)")


def test_no_explicit_transaction_writes_two_catalogues():
    """Best effort. DuckDB refuses a transaction that writes two attached
    databases; this checks the SQL literals between each begin() and its
    commit(), and that no new begin() has appeared unreviewed. Helpers called
    inside a transaction hide their SQL, so the allowlist records by hand the
    one file each site is known to write."""
    seen: dict[str, int] = {}
    for path, text in _backend_sources():
        rel = path.relative_to(ROOT).as_posix()
        if rel == "backend/store/write_gate.py":
            continue        # the cursor proxy passes begin() through; it opens none
        lines = text.splitlines()
        for i, line in enumerate(lines):
            if ".conn.begin(" not in line and ".begin()" not in line:
                continue
            seen[rel] = seen.get(rel, 0) + 1
            assert rel in _TRANSACTIONS, (
                f"{rel}:{i + 1} opens a transaction; review which catalogues "
                "it writes and list it in _TRANSACTIONS")
            end = next((j for j in range(i, len(lines))
                        if ".commit()" in lines[j]), len(lines) - 1)
            files = {cmap.TABLE_FILE[t] for t in
                     _WRITE.findall("\n".join(lines[i:end + 1]))
                     if t in cmap.TABLE_FILE}
            assert files <= {_TRANSACTIONS[rel][1]}, (rel, i + 1, files)
    assert seen == {k: v[0] for k, v in _TRANSACTIONS.items()}


def test_duckdb_refuses_a_transaction_that_writes_two_catalogues(
        tmp_path, split_on):
    store = CausalityStore(str(tmp_path / "t.duckdb"))
    try:
        conn = store.conn
        conn.begin()
        conn.execute("UPDATE users SET name = name")
        with pytest.raises(duckdb.TransactionException,
                           match="single transaction can only write to a single "
                                 "attached database"):
            conn.execute("INSERT INTO user_validations (id,evaluation_id,"
                         "user_session,statement_id,action,rationale,timestamp)"
                         " VALUES ('v','e','u','s','accepted',NULL, now())")
        conn.rollback()
    finally:
        store.close()


def test_standard_file_names_give_plain_sibling_names():
    q = cmap.resolve_paths("data/assessments.duckdb")
    assert (q.statements, q.users) == ("data/statements.duckdb", "data/users.duckdb")
    assert cmap.DEFAULT_DB_PATH == "data/assessments.duckdb"
