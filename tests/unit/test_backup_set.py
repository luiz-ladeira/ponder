"""Backup set, write gate and restore (rollout step 4). Temporary files only."""
from __future__ import annotations

import json
import os
import stat
import threading
import time

import shutil

import pytest

from backend.store import backup_set as bs
from backend.store import catalogue_map as cmap
from backend.store.db import CausalityStore
from backend.store.reconcile import reconcile
from backend.store.write_gate import BackupBusy, WriteGate, is_write
from tests.unit.test_statement_bank import _record, _stmt


@pytest.fixture(autouse=True)
def _free_the_temp_dir(tmp_path):
    """Each case writes several copies of a database; /tmp can be a small
    tmpfs, so a passing case removes its directory at once."""
    yield
    shutil.rmtree(tmp_path, ignore_errors=True)


@pytest.fixture(params=["split", "single"])
def store(request, tmp_path, monkeypatch):
    if request.param == "split":
        monkeypatch.setenv("PONDER_SPLIT_DB", "1")
    else:
        monkeypatch.setenv("PONDER_SPLIT_DB", "0")
    s = CausalityStore(str(tmp_path / "live" / "causality.duckdb"))
    admin = s.get_user_by_email("admin@ponder.test")
    pid = s.create_project(name="P", owner_id=admin["id"])["id"]
    s.save_evaluation(_record("e1", "100", statements=[_stmt("e1")]),
                      project_id=pid)
    s.user_pid = pid
    yield s
    try:
        s.close()
    except Exception:
        pass


def _count(s, table="evaluations"):
    return s.conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


# ── the gate ─────────────────────────────────────────────────────────────────

def test_the_classifier_treats_only_clear_reads_as_reads():
    for q in ("SELECT 1", "  -- c\n select * from t", "WITH a AS (SELECT 1) SELECT * FROM a",
              "SHOW TABLES", "CHECKPOINT x", "SET search_path='a'"):
        assert not is_write(q), q
    for q in ("INSERT INTO t VALUES (1)", "update t set a=1", "DELETE FROM t",
              "WITH a AS (SELECT 1) INSERT INTO t SELECT * FROM a",
              "SELECT nextval('s')", "CREATE TABLE x(a int)", "ALTER TABLE x ADD COLUMN b int",
              "COPY t TO 'f'", "weird statement"):
        assert is_write(q), q


def test_the_gate_blocks_a_writer_until_released(store):
    done = threading.Event()
    started = threading.Event()

    def writer():
        started.set()
        store.conn.execute("UPDATE users SET name = name")
        done.set()

    with store._gate.exclusive():
        t = threading.Thread(target=writer)
        t.start()
        assert started.wait(2)
        assert not done.wait(0.4)                 # blocked
        # a reader is NOT blocked
        assert _count(store) == 1
    assert done.wait(5)
    t.join()


def test_an_open_transaction_makes_the_backup_wait_then_refuse(store):
    started = threading.Event()
    release = threading.Event()

    def txn():
        c = store.conn
        c.begin()
        try:
            c.execute("UPDATE users SET name = name")
            started.set()
            release.wait(10)
        finally:
            c.commit()

    t = threading.Thread(target=txn)
    t.start()
    assert started.wait(5)
    with pytest.raises(BackupBusy):
        with store._gate.exclusive(timeout=0.3):
            pass
    release.set()
    t.join()
    with store._gate.exclusive(timeout=2):        # free again
        pass


def test_a_transaction_may_keep_writing_while_a_backup_waits():
    gate = WriteGate()
    gate.acquire_shared()
    got = []

    def waiter():
        try:
            with gate.exclusive(timeout=1):
                got.append("ok")
        except BackupBusy:
            got.append("busy")
    t = threading.Thread(target=waiter)
    t.start()
    time.sleep(0.2)
    gate.acquire_shared()                         # re-entrant: no deadlock
    gate.release_shared()
    gate.release_shared()
    t.join()
    assert got == ["ok"]


# ── backup ───────────────────────────────────────────────────────────────────

def test_backup_writes_the_whole_set_with_a_manifest(store, tmp_path):
    res = bs.backup_set(store, str(tmp_path / "bk"))
    d = res.directory
    assert stat.S_IMODE(os.stat(d).st_mode) == 0o700
    m = json.load(open(os.path.join(d, "manifest.json")))
    roles = {e["role"] for e in m["files"]}
    assert cmap.ASSESSMENTS in roles
    if store._split:
        assert {cmap.STATEMENTS, cmap.USERS} <= roles and m["split"] is True
        assert set(m["schema_versions"]) == set(cmap.ALL_DBS)
    assert m["row_counts"]
    for e in m["files"]:
        p = os.path.join(d, e["name"])
        assert stat.S_IMODE(os.stat(p).st_mode) == 0o600
        assert bs.sha256_file(p) == e["sha256"]
    assert bs.verify_backup(d)["format"] == 1
    # no .wal: the checkpoint folded everything into the files
    assert not [e for e in m["files"] if e["name"].endswith(".wal")]


def test_a_failed_backup_leaves_no_partial_directory(store, tmp_path, monkeypatch):
    calls = {"n": 0}
    real = bs.sha256_file

    def failing(path):
        calls["n"] += 1
        if calls["n"] == 2:
            raise OSError("disk went away")
        return real(path)
    monkeypatch.setattr(bs, "sha256_file", failing)
    dest = tmp_path / "bk"
    with pytest.raises(OSError):
        bs.backup_set(store, str(dest))
    assert not [p for p in dest.iterdir()]


def test_a_backup_refuses_while_a_writer_holds_the_gate(store, tmp_path):
    store._gate.acquire_shared()
    try:
        with pytest.raises(BackupBusy):
            bs.backup_set(store, str(tmp_path / "bk"), gate_timeout=0.3)
    finally:
        store._gate.release_shared()
    assert not (tmp_path / "bk").exists() or not list((tmp_path / "bk").iterdir())


# ── restore ──────────────────────────────────────────────────────────────────

def test_backup_and_restore_round_trip(store, tmp_path, monkeypatch):
    res = bs.backup_set(store, str(tmp_path / "bk"))
    before = {t: _count(store, t) for t in ("evaluations", "statement_use",
                                            "statement_bank", "users")}
    # later changes that the restore must undo
    store.save_evaluation(_record("e2", "200", statements=[_stmt("e2")]),
                          project_id=store.user_pid)
    assert _count(store) == 2
    main = store._path
    store.close()
    ran = []
    out = bs.restore_set(res.directory, os.path.dirname(main),
                         replay_hook=lambda paths: ran.append(sorted(paths)),
                         force=True)
    assert ran and out.replay_hooks_run == 2   # the test hook + the erasure replay (step 5)
    assert out.moved_aside and all(os.path.exists(p) for p in out.moved_aside)
    # step 5: the erasure replay is registered, so no "apply by hand" note
    assert not any("by hand" in n.lower() for n in out.notes)
    assert out.reconcile is not None and out.reconcile.consistent
    s = CausalityStore(main)
    try:
        after = {t: _count(s, t) for t in before}
        assert after == before
        assert s.get_evaluation("e2") is None
        assert reconcile(s, min_age_s=0).consistent
    finally:
        s.close()


def test_restore_refuses_to_overwrite_without_force(store, tmp_path):
    res = bs.backup_set(store, str(tmp_path / "bk"))
    main = store._path
    store.close()
    with pytest.raises(bs.BackupError, match="force"):
        bs.restore_set(res.directory, os.path.dirname(main))


def test_restore_refuses_a_tampered_file_and_copies_nothing(store, tmp_path):
    res = bs.backup_set(store, str(tmp_path / "bk"))
    main = store._path
    store.close()
    victim = os.path.join(res.directory, os.path.basename(main))
    with open(victim, "r+b") as fh:
        fh.seek(4096)
        fh.write(b"tamper")
    target = tmp_path / "elsewhere"
    with pytest.raises(bs.BackupError, match="hash"):
        bs.restore_set(res.directory, str(target))
    assert not target.exists() or not list(target.iterdir())


def test_restore_never_restores_a_single_file(store, tmp_path):
    if not store._split:
        pytest.skip("single-file backups have one file by definition")
    res = bs.backup_set(store, str(tmp_path / "bk"))
    mpath = os.path.join(res.directory, "manifest.json")
    m = json.load(open(mpath))
    m["files"] = [e for e in m["files"] if e["role"] != cmap.USERS]
    json.dump(m, open(mpath, "w"))
    with pytest.raises(bs.BackupError, match="every database file"):
        bs.restore_set(res.directory, str(tmp_path / "t2"))


def test_a_registered_erasure_hook_runs_on_restore(store, tmp_path, monkeypatch):
    res = bs.backup_set(store, str(tmp_path / "bk"))
    main = store._path
    store.close()
    seen = []
    monkeypatch.setattr(bs, "ERASURE_REPLAY_HOOKS", [lambda p: seen.append(p)])
    out = bs.restore_set(res.directory, os.path.dirname(main), force=True,
                         check=False)
    assert len(seen) == 1 and out.replay_hooks_run == 1
    # The hook added no note. The only one is the loud "no KEK supplied".
    assert [n for n in out.notes if "KEK" not in n] == []
    assert any("No KEK was supplied" in n for n in out.notes)


def test_restore_leaves_private_files_in_a_private_directory(store, tmp_path):
    res = bs.backup_set(store, str(tmp_path / "bk"))
    store.close()
    target = tmp_path / "fresh" / "nested"
    bs.restore_set(res.directory, str(target), check=False)
    assert stat.S_IMODE(target.stat().st_mode) == 0o700
    for p in target.iterdir():
        assert stat.S_IMODE(p.stat().st_mode) == 0o600, p


def test_the_post_restore_check_sees_a_lost_link_and_leaves_hashes_alone(
        store, tmp_path):
    store.conn.execute("DELETE FROM evaluation_projects WHERE evaluation_id='e1'")
    res = bs.backup_set(store, str(tmp_path / "bk"))
    store.close()
    target = tmp_path / "restored"
    out = bs.restore_set(res.directory, str(target))
    assert out.reconcile is not None
    assert out.reconcile.counts.get("unlinked_assessment") == 1
    # nothing opened a store on the files, so they still match the manifest
    for e in res.manifest["files"]:
        assert bs.sha256_file(target / e["name"]) == e["sha256"]
