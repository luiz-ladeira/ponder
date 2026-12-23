"""A legacy single-file database for the split tests (rollout step 4).

Built by ``LegacyStore``, which runs the same DDL, migrations and seeding the
single-file store ran before the three-file layout became the only one, so every
table, constraint and migration record is what a legacy installation has.
Temporary files only; nothing here opens anything under data/.
"""
from __future__ import annotations

import hashlib
import threading
import weakref
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pytest

from backend.models import UserValidation
from backend.store import accounts as acc
from backend.store import catalogue_map as cmap
from backend.store.db import (
    DDL, CausalityStore, load_migration_modules, run_migrations)
from backend.store.write_gate import GatedCursor, WriteGate
from tests.unit.test_statement_bank import _record, _stmt

TABLE_PROBE = ("users", "projects", "evaluations",
               "statement_bank", "user_validations", "evaluation_projects",
               "statement_id_seq", "schema_meta", "sessions",
               "statement", "evidence_item", "statement_use",
               "claim_links", "claim_judgement", "statement_embedding",
               "source_relations")


class LegacyStore(CausalityStore):
    """The store as it was in single-file mode: one file, one allocator table."""

    def __init__(self, db_path: str) -> None:
        self._gate = WriteGate()
        self._search_path_sql = None
        self._path = db_path
        self._init_secrets(db_path)
        self._local = threading.local()
        self._cursors: weakref.WeakSet = weakref.WeakSet()
        self._cursor_lock = threading.Lock()
        self._conn = duckdb.connect(db_path)
        load_migration_modules()
        self._conn.execute(DDL)
        self._conn.execute(acc.ACCOUNTS_DDL)
        run_migrations(self._conn)
        self._seed_admin()
        self._migrate_user_keys_to_secrets_store()

    @property
    def conn(self):
        cur = getattr(self._local, "cursor", None)
        if cur is None:
            raw = self._conn.cursor()
            cur = GatedCursor(raw, self._gate)
            self._local.cursor = cur
            self._cursors.add(raw)
        return cur

    def close(self) -> None:
        self._conn.close()


@contextmanager
def single_allocator():
    """Every code allocator is the one ``statement_id_seq``, as in a legacy file."""
    from backend.store import project_ids
    mp = pytest.MonkeyPatch()
    mp.setattr(cmap, "allocator_table", lambda kind: "statement_id_seq")
    mp.setattr(project_ids, "allocator_table", lambda kind: "statement_id_seq")
    try:
        yield
    finally:
        mp.undo()


def make_legacy(path) -> None:
    """An empty legacy single file (admin seeded, every migration applied)."""
    with single_allocator():
        LegacyStore(str(path)).close()


def build_legacy(tmp_path: Path, name: str = "causality.duckdb") -> dict:
    """Create and populate a legacy file; returns ids useful to the tests."""
    with single_allocator():
        return _build_legacy(tmp_path, name)


def _build_legacy(tmp_path: Path, name: str) -> dict:
    path = tmp_path / name
    s = LegacyStore(str(path))
    try:
        admin = s.get_user_by_email("admin@ponder.test")
        u2 = s.create_user(name="Ada Reviewer", email="ada@x.org",
                           password="a-long-enough-password-1")
        v2 = s.create_user(name="Bo Keyed", email="bo@x.org",
                           password="a-long-enough-password-2")
        proj = s.create_project(name="Alpha", owner_id=admin["id"])
        pid = proj["id"]
        s.set_membership(project_id=pid, user_id=u2["id"], rights=acc.CURATOR,
                         granted_by=admin["id"])
        stmts = {}
        for n, (eid, ker) in enumerate((("e-one", "101"), ("e-two", "102"))):
            st = [_stmt(eid, claim=f"claim {eid} {i}") for i in range(2)]
            s.save_evaluation(_record(eid, ker, statements=st), project_id=pid)
            stmts[eid] = [x.id for x in st]
        now = datetime.now(timezone.utc)
        sid = stmts["e-one"][0]
        for vid, who, action in (("v1", "ui-user", "accepted"),
                                 ("v2", u2["id"], "rejected"),
                                 ("v3", "anonymous", "accepted")):
            s.save_validation(UserValidation(
                id=vid, evaluation_id="e-one", user_session=who,
                statement_id=sid, action=action, rationale="r", timestamp=now))
        # allocators of other prefixes (the single legacy allocator).
        s.conn.execute("INSERT INTO statement_id_seq VALUES ('KE', 7)")
        # A pre-step-3 file: a v2 blob and a legacy-format key in the column.
        s.conn.execute("UPDATE users SET api_key_encrypted=? WHERE id=?",
                       [acc.encrypt_key("sk-v2-secret", aad=v2["id"]), v2["id"]])
        s.conn.execute("UPDATE users SET api_key_encrypted=? WHERE id=?",
                       ["legacy-clear-format", u2["id"]])
        ids = {"admin": admin["id"], "ada": u2["id"], "bo": v2["id"],
               "project": pid, "stmts": stmts}
    finally:
        s.close()
    ids["path"] = path
    return ids


def file_of(db_path, table: str) -> str:
    """The file of a three-file set that holds ``table``, for tests that edit
    one file by hand between two opens."""
    from backend.store import catalogue_map as cmap
    return cmap.resolve_paths(str(db_path)).for_file(cmap.TABLE_FILE[table])


def sha(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def table_dump(path, tables=TABLE_PROBE) -> dict:
    """{table: sorted rows as text} of a single file, read-only."""
    con = duckdb.connect(str(path), read_only=True)
    try:
        out = {}
        for t in tables:
            cols = [r[0] for r in con.execute(
                "SELECT column_name FROM duckdb_columns() WHERE table_name=? "
                "AND database_name=current_database() ORDER BY column_name",
                [t]).fetchall()]
            if not cols:
                continue
            sel = ", ".join(f"CAST({c} AS VARCHAR)" for c in cols)
            out[t] = sorted(map(tuple, con.execute(
                f"SELECT {sel} FROM {t}").fetchall()))
        return out
    finally:
        con.close()
