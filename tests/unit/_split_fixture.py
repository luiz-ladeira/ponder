"""A legacy single-file database for the split tests (rollout step 4).

Built with the flag OFF through the real store, so every table, constraint and
migration record is exactly what a legacy installation has. Temporary files
only; nothing here opens anything under data/.
"""
from __future__ import annotations

import hashlib
import os
from datetime import datetime, timezone
from pathlib import Path

import duckdb

from backend.models import UserValidation
from backend.store import accounts as acc
from backend.store.db import CausalityStore
from tests.unit.test_statement_bank import _record, _stmt

TABLE_PROBE = ("users", "projects", "evaluations",
               "statement_bank", "user_validations", "evaluation_projects",
               "statement_id_seq", "schema_meta", "sessions",
               "statement", "evidence_item", "statement_use",
               "claim_links", "claim_judgement", "statement_embedding",
               "source_relations")


def build_legacy(tmp_path: Path, name: str = "causality.duckdb") -> dict:
    """Create and populate a legacy file; returns ids useful to the tests."""
    # The caller pins the escape hatch: a legacy file is built through the real store.
    assert os.getenv("PONDER_SPLIT_DB", "") == "0"
    path = tmp_path / name
    s = CausalityStore(str(path))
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
