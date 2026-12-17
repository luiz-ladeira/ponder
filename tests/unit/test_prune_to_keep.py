"""scripts/prune_to_keep.py on a small synthetic split store.

Two users, two AOPs (189 and 22) over four key-relationship assessments, a
fifth assessment in the other user's project. Temporary files only.
"""
from __future__ import annotations

import hashlib
import os
import shutil

import duckdb
import pytest

from backend.store import reconcile as rec
from backend.store.db import CausalityStore
from scripts import prune_to_keep as prune
from tests.unit.test_statement_bank import _record, _stmt


def _sha(path) -> str:
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def _aop(s, eval_id, aop_id, kers, project_id):
    s.conn.execute(
        "INSERT INTO aop_evaluations (id,aop_id,version,snapshot_ver,payload,"
        "created_at) VALUES (?,?,1,'t','{}',now())", [eval_id, aop_id])
    for i, k in enumerate(kers):
        s.conn.execute(
            "INSERT INTO aop_ker_links (aop_eval_id,ker_id,evaluation_id,"
            "order_index,adjacency) VALUES (?,?,?,?,'adjacent')",
            [eval_id, k, k, i])
    s.conn.execute(
        "INSERT INTO project_items (project_id,item_kind,item_id,added_at) "
        "VALUES (?,'aop_eval',?,now())", [project_id, eval_id])


@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setenv("PONDER_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("PONDER_SPLIT_DB", raising=False)
    s = CausalityStore(str(tmp_path / "assessments.duckdb"))
    admin = s.get_user_by_email("admin@ponder.test")["id"]
    other = s.create_user(name="Other Person", email="other@elsewhere.test",
                          password="longenough1")["id"]
    keep_p = s.create_project(name="Legacy", owner_id=admin)["id"]
    other_p = s.create_project(name="Theirs", owner_id=other)["id"]
    for ker, project in (("k1", keep_p), ("k2", keep_p), ("k3", keep_p),
                         ("k4", keep_p), ("k5", other_p)):
        s.save_evaluation(_record(ker, ker, statements=[_stmt(ker), _stmt(ker)]),
                          project_id=project)
    _aop(s, "A189", "189", ["k1", "k2"], keep_p)
    _aop(s, "A22", "22", ["k3", "k4"], keep_p)
    # A fresh split install has no marker; the real store was split from a legacy file.
    s.conn.execute("INSERT INTO split_state VALUES ('split_complete','{}',now())")
    s.save_user_key(other, "sk-not-a-real-key")
    s.save_user_key(admin, "sk-also-not-real")
    s.ids = {"admin": admin, "other": other, "keep_p": keep_p}
    s.close()
    yield tmp_path, s.ids
    shutil.rmtree(tmp_path, ignore_errors=True)


def _count(path, table, where="true"):
    con = duckdb.connect(str(path), read_only=True)
    try:
        return con.execute(f"SELECT count(*) FROM {table} WHERE {where}").fetchone()[0]
    finally:
        con.close()


def test_dry_run_changes_nothing(data):
    d, _ = data
    names = sorted(p for p in os.listdir(d))
    before = {n: _sha(d / n) for n in names if n.endswith(".duckdb")}
    prune.run(str(d), apply=False)
    assert sorted(os.listdir(d)) == names
    assert {n: _sha(d / n) for n in before} == before


def test_apply_keeps_the_aop189_set_and_archives_the_rest(data):
    d, ids = data
    out = prune.run(str(d), apply=True)
    assert out["plan"]["evals"] == ["k1", "k2"]

    main = d / "assessments.duckdb"
    stm = d / "statements.duckdb"
    usr = d / "users.duckdb"
    assert _count(main, "evaluations") == 2
    assert _count(main, "aop_evaluations") == 1
    assert _count(main, "aop_evaluations", "aop_id = '189'") == 1
    assert _count(main, "aop_ker_links") == 2
    assert _count(stm, "statement_use", "evaluation_id IN ('k1','k2')") == 4
    assert _count(stm, "statement_use") == 4
    assert _count(stm, "evidence_item") == 4
    assert _count(stm, "statement") == 4
    assert _count(stm, "statement_bank") == 4
    assert _count(usr, "projects") == 1
    assert _count(usr, "evaluation_projects") == 2
    assert _count(usr, "project_items") == 1

    # The other user is a tombstone; the admin is untouched and has no key.
    con = duckdb.connect(str(usr), read_only=True)
    try:
        row = con.execute("SELECT name, email, deleted_at IS NOT NULL FROM users "
                          "WHERE id = ?", [ids["other"]]).fetchone()
        assert row[0] == "a deleted user" and "elsewhere" not in row[1] and row[2]
        assert con.execute("SELECT deleted_at IS NULL, api_key_encrypted IS NULL "
                           "FROM users WHERE id = ?", [ids["admin"]]).fetchone() == (True, True)
    finally:
        con.close()
    for f in (main, stm, usr):
        assert b"Other Person" not in f.read_bytes()
        assert b"elsewhere.test" not in f.read_bytes()

    # The archive: both files as they were, no users table, a README.
    legacy = d / "legacy"
    assert _count(legacy / "assessments.duckdb", "evaluations") == 5
    assert _count(legacy / "assessments.duckdb", "aop_evaluations") == 2
    assert _count(legacy / "statements.duckdb", "statement_use") == 10
    con = duckdb.connect(str(legacy / "assessments.duckdb"), read_only=True)
    try:
        assert not con.execute("SELECT count(*) FROM duckdb_tables() WHERE "
                               "table_name IN ('users','sessions','pmcid_cache')"
                               ).fetchone()[0]
    finally:
        con.close()
    assert not (legacy / "users.duckdb").exists()
    assert "reference only, not used by ponder" in (legacy / "README.txt").read_text().lower()

    # Reconcile is clean, a backup set exists, and the admin's key is gone.
    assert out["reconcile"].consistent and not out["reconcile"].actionable
    assert os.path.exists(os.path.join(out["backup"], "manifest.json"))
    s = CausalityStore(str(main))
    try:
        assert rec.reconcile(s, min_age_s=0).consistent
        assert s.secrets.get(ids["admin"]) is None
        assert s.secrets.get(ids["other"]) is None
    finally:
        s.close()


def test_refuses_while_a_server_holds_the_files(data):
    d, _ = data
    held = duckdb.connect(str(d / "assessments.duckdb"))
    try:
        with pytest.raises(prune.Refused):
            prune.run(str(d), apply=False)
    finally:
        held.close()
