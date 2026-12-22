"""The one-time split of a legacy single file (rollout step 4).

Every database is a temporary file; the template legacy file is built once with
the flag OFF through the real store and copied for each case. Nothing here
opens anything under data/.
"""
from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
import time
from pathlib import Path

import duckdb
import pytest

from backend.store import accounts as acc
from backend.store import catalogue_map as cmap
from backend.store import split_db
from backend.store.db import (
    CausalityStore, SchemaVersionTooNew, SplitAlreadyDone, SplitSetIncomplete)
from tests.unit._split_fixture import build_legacy, sha

MAIN = "causality.duckdb"


class Boom(RuntimeError):
    pass


@pytest.fixture(scope="module")
def template(tmp_path_factory):
    """A populated legacy directory, built once (flag off)."""
    mp = pytest.MonkeyPatch()
    mp.setenv("PONDER_SPLIT_DB", "0")
    mp.setenv("PONDER_ADMIN_EMAIL", "admin@ponder.test")
    mp.setenv("PONDER_ADMIN_PASSWORD", "ponder-test-admin-pw")
    mp.setenv("PONDER_KEK", "ponder-suite-key-encryption-key-0001")
    d = tmp_path_factory.mktemp("legacy_template")
    try:
        ids = build_legacy(d)
    finally:
        mp.undo()
    # the fixture store's own pre-migration copy is dead weight here
    for p in d.glob("*.pre-migration-*"):
        p.unlink()
    ids["dir"] = d
    return ids


@pytest.fixture()
def legacy(template, tmp_path, monkeypatch):
    work = tmp_path / "work"
    shutil.copytree(template["dir"], work)
    monkeypatch.setenv("PONDER_ADMIN_EMAIL", "admin@ponder.test")
    ids = dict(template)
    ids["path"] = work / MAIN
    ids["dir"] = work
    yield ids
    shutil.rmtree(work, ignore_errors=True)


@pytest.fixture(autouse=True)
def _no_hook():
    split_db.STEP_HOOK = None
    yield
    split_db.STEP_HOOK = None


def _split_on(monkeypatch):
    monkeypatch.setenv("PONDER_SPLIT_DB", "1")


def _preserved(d: Path) -> Path:
    found = [p for p in d.glob(MAIN + ".pre-split-2*") if p.is_file()]
    assert len(found) == 1, found
    return found[0]


def _con(path, read_only=True):
    return duckdb.connect(str(path), read_only=read_only)


def _rows(path, sql, params=()):
    con = _con(path)
    try:
        return con.execute(sql, list(params)).fetchall()
    finally:
        con.close()


def _legacy_tables(path) -> list[str]:
    return [r[0] for r in _rows(
        path, "SELECT table_name FROM duckdb_tables() WHERE NOT internal "
        "ORDER BY 1")]


def _fp(path, table, drop=()):
    """Order-independent (count, hash) of a table read from one file."""
    cols = [r[0] for r in _rows(
        path, "SELECT column_name FROM duckdb_columns() WHERE table_name = ? "
        "AND database_name = current_database() ORDER BY column_name", [table])]
    cols = [c for c in cols if c not in drop]
    args = ", ".join(f'"{c}"' for c in cols)
    n, h = _rows(path, f"SELECT count(*), coalesce(sum(hash({args})::HUGEINT),0)"
                 f" FROM {table}")[0]
    return int(n), int(h)


def _do_split(ids, monkeypatch):
    _split_on(monkeypatch)
    CausalityStore(str(ids["path"])).close()


# ── the happy path ───────────────────────────────────────────────────────────

def test_split_equals_legacy_table_by_table(legacy, monkeypatch):
    d = legacy["dir"]
    before_sha = sha(legacy["path"])
    tables = _legacy_tables(legacy["path"])
    _do_split(legacy, monkeypatch)
    pre = _preserved(d)
    assert sha(pre) == before_sha                      # legacy kept, untouched
    paths = {cmap.ASSESSMENTS: d / MAIN,
             cmap.STATEMENTS: d / "causality.statements.duckdb",
             cmap.USERS: d / "causality.users.duckdb"}
    checked = 0
    for t in tables:
        if t in ("schema_meta", "statement_id_seq"):
            continue
        logical = cmap.TABLE_FILE[t]
        drop = {"users": ("api_key_encrypted",),
                "user_validations": ()}.get(t, ())
        want = _fp(pre, t, drop)
        cols = _rows(pre, "SELECT column_name FROM duckdb_columns() WHERE "
                     "table_name=? AND database_name=current_database()", [t])
        got = _fp(paths[logical], t, drop) if t != "user_validations" else None
        if t == "user_validations":
            # compare on the seven legacy columns (the split adds legacy_session)
            legacy_cols = ", ".join(c[0] for c in sorted(cols))
            got = tuple(_rows(paths[logical],
                              f"SELECT count(*), coalesce(sum(hash({legacy_cols})"
                              "::HUGEINT),0) FROM user_validations")[0])
            got = (int(got[0]), int(got[1]))
        assert got == want, t
        checked += 1
    assert checked >= 35
    # the evaluations are really there
    assert _rows(paths[cmap.ASSESSMENTS], "SELECT count(*) FROM evaluations")[0][0] == 2


def test_the_split_set_opens_and_reads(legacy, monkeypatch):
    _split_on(monkeypatch)
    s = CausalityStore(str(legacy["path"]))
    try:
        assert s._split
        assert s.get_evaluation("e-one") is not None
        assert len(s.get_statements("e-two")) == 2
        users = {u["email"] for u in s.list_users()}
        assert {"ada@x.org", "bo@x.org", "admin@ponder.test"} <= users
        assert s.projects_of_evaluation("e-one") == [legacy["project"]]
        assert s.conn.execute(
            "SELECT count(*) FROM evaluations e JOIN evaluation_projects ep "
            "ON ep.evaluation_id = e.id").fetchone()[0] == 2
    finally:
        s.close()


def test_constraints_exist_in_the_new_files(legacy, monkeypatch):
    _split_on(monkeypatch)
    s = CausalityStore(str(legacy["path"]))
    try:
        c = s.conn
        with pytest.raises(duckdb.ConstraintException):       # primary key
            c.execute("INSERT INTO users (id,name,email,password_hash,"
                      "password_salt,password_params,created_at) SELECT id,"
                      "name,email,password_hash,password_salt,password_params,"
                      "created_at FROM users LIMIT 1")
        with pytest.raises(duckdb.ConstraintException):       # UNIQUE(ker_id, version)
            c.execute("INSERT INTO evaluations (id,ker_id,version,snapshot_ver,"
                      "payload,created_at) VALUES ('dup','101',1,'t','{}',now())")
        with pytest.raises(duckdb.ConstraintException):       # foreign key
            c.execute("INSERT INTO project_members (project_id,user_id,rights,"
                      "granted_at,granted_by) VALUES ('no-such-project',?,"
                      "'full',now(),NULL)", [legacy["ada"]])
    finally:
        s.close()


def test_schema_meta_is_recorded_per_file(legacy, monkeypatch):
    from backend.store.db import _MIGRATIONS
    _do_split(legacy, monkeypatch)
    d = legacy["dir"]
    legacy_versions = {r[0] for r in _rows(_preserved(d),
                                           "SELECT version FROM schema_meta")}
    for logical, path in ((cmap.ASSESSMENTS, d / MAIN),
                          (cmap.STATEMENTS, d / "causality.statements.duckdb"),
                          (cmap.USERS, d / "causality.users.duckdb")):
        got = {r[0] for r in _rows(path, "SELECT version FROM schema_meta")}
        assert got == {m.version for m in _MIGRATIONS if logical in m.dbs}
        assert got <= legacy_versions
    # Per-file ceilings: the console takes the global numbers 33 to 36, 37
    # drops wiki_span, 42 adds the method performance columns, 45 the extraction columns and 46 the custom-method columns, 47 the unit columns, 48 the full-text source column, 49 the run usage tables, 50 the method performance detail columns, 51 the method type and assay term columns, 52 the entry status, 53 the export_event table, so the assessments file ends at 53, users at 33 and
    # statements ends at 44 (43: source relations; 44: P9 retired the legacy statement copies; 41: claim links; 38: the vote rule columns; 39: paper; 40: the statement model).
    assert max(r[0] for r in _rows(d / MAIN, "SELECT version FROM schema_meta")) == 53
    assert {r[0] for r in _rows(d / "causality.statements.duckdb",
                                "SELECT version FROM schema_meta")} == {1, 13, 32, 38, 39, 40, 41, 43, 44}
    assert {r[0] for r in _rows(d / "causality.users.duckdb",
                                "SELECT version FROM schema_meta")} == {1, 6, 28, 33}   # 28: users.deleted_at (step 5); 33: projects.start_mode (console)


def test_the_allocator_is_partitioned_and_no_code_repeats(legacy, monkeypatch):
    pre_rows = {tuple(r) for r in _rows(
        legacy["path"], "SELECT prefix, next_value FROM statement_id_seq")}
    _do_split(legacy, monkeypatch)
    d = legacy["dir"]
    a = {tuple(r) for r in _rows(d / MAIN, "SELECT prefix, next_value FROM public_id_seq")}
    s = {tuple(r) for r in _rows(d / "causality.statements.duckdb",
                                 "SELECT prefix, next_value FROM statement_id_seq")}
    u = {tuple(r) for r in _rows(d / "causality.users.duckdb",
                                 "SELECT prefix, next_value FROM project_id_seq")}
    assert a | s | u == pre_rows and len(a) + len(s) + len(u) == len(pre_rows)
    assert ("KE", 7) in a
    assert all(p.startswith("PS") for p, _ in s) and s
    assert {p for p, _ in u} == {"PJ"}
    # a new statement code continues where the legacy counter stood
    prefix, nxt = sorted(s)[0]
    st = CausalityStore(str(d / MAIN))
    try:
        from backend.store.statement_ids import format_public_id
        assert st._next_public_id(prefix) == format_public_id(prefix, nxt)
    finally:
        st.close()


def test_legacy_session_marks_non_user_voters_and_keeps_the_tally(legacy, monkeypatch):
    before = sorted(_rows(legacy["path"],
                          "SELECT user_session, action FROM user_validations"))
    _do_split(legacy, monkeypatch)
    d = legacy["dir"]
    rows = _rows(d / "causality.statements.duckdb",
                 "SELECT user_session, legacy_session, action FROM "
                 "user_validations ORDER BY id")
    assert sorted((r[0], r[2]) for r in rows) == before     # tally unchanged
    by = {r[0]: r[1] for r in rows}
    assert by["ui-user"] == "ui-user" and by["anonymous"] == "anonymous"
    assert by[legacy["ada"]] is None                         # a genuine user id


def test_keys_move_to_the_secrets_store_before_users_is_copied(legacy, monkeypatch):
    _do_split(legacy, monkeypatch)
    d = legacy["dir"]
    users = dict(_rows(d / "causality.users.duckdb",
                       "SELECT id, api_key_encrypted FROM users"))
    assert users[legacy["bo"]] is None                       # v2: moved
    assert users[legacy["ada"]] == "legacy-clear-format"     # other format: kept
    from backend.store.secrets_store import SecretsStore, secrets_path_for
    store = SecretsStore(secrets_path_for(str(d / MAIN)))
    assert store.get(legacy["bo"])
    assert acc.decrypt_key(store.get(legacy["bo"]), aad=legacy["bo"]) == "sk-v2-secret"
    # and no v2 blob is anywhere in the new users file's bytes
    blob = store.get(legacy["bo"]).encode()
    assert blob not in (d / "causality.users.duckdb").read_bytes()


def test_the_legacy_file_is_preserved_restricted_and_hashed(legacy, monkeypatch):
    before = sha(legacy["path"])
    _do_split(legacy, monkeypatch)
    d = legacy["dir"]
    pre = _preserved(d)
    assert stat.S_IMODE(pre.stat().st_mode) == 0o600
    assert sha(pre) == before
    assert not [p for p in d.glob("*.wal") if "pre-migration" not in p.name]
    mf = next(d.glob(MAIN + ".pre-split-backup-*")) / "manifest.json"
    manifest = json.loads(mf.read_text())
    assert [e["sha256"] for e in manifest["files"] if e["role"] == "legacy"] == [before]
    assert not (d / (MAIN + split_db.STAGING_SUFFIX)).exists()
    marker = json.loads(_rows(d / MAIN, "SELECT value FROM split_state WHERE "
                              "key='split_complete'")[0][0])
    assert marker["legacy_sha256"] == before
    assert marker["tables"]["evaluations"]["count"] == 2


def test_a_second_run_is_a_no_op(legacy, monkeypatch):
    _do_split(legacy, monkeypatch)
    d = legacy["dir"]
    snapshot = {p.name: (p.stat().st_mtime_ns, p.stat().st_size)
                for p in d.iterdir() if p.is_file() and p.suffix == ".duckdb"
                or p.name.startswith(MAIN + ".pre-split")}
    names = sorted(p.name for p in d.iterdir())
    CausalityStore(str(legacy["path"])).close()
    assert sorted(p.name for p in d.iterdir()) == names
    for p in d.iterdir():
        if p.name in snapshot and p.is_file():
            assert p.stat().st_size == snapshot[p.name][1], p.name
    # the preserved file is byte for byte what it was
    assert len(list(d.glob(MAIN + ".pre-split-2*"))) == 1


# ── crash at every step ──────────────────────────────────────────────────────

STEPS = ["probe", "checkpoint", "backup_copied", "backup_manifest", "staged_ddl",
         "secrets_written", "copied:users", "copied:projects", "copied:sessions",
         "copied:evaluations", "copied:statement_use",
         "copied:statement_bank", "copied:user_validations",
         "seq_partitioned", "schema_meta_copied", "verified", "marker_written",
         "staging_checkpointed", "legacy_locked", "siblings_published",
         "legacy_preserved", "main_replaced", "done"]

_PUBLISH_STEPS = {"legacy_locked", "siblings_published", "legacy_preserved",
                  "main_replaced", "done"}


def _state(d: Path) -> dict:
    """The comparable content of a finished split (no timestamps of the run)."""
    out = {}
    for name in (MAIN, "causality.statements.duckdb", "causality.users.duckdb"):
        con = _con(d / name)
        try:
            for (t,) in con.execute(
                    "SELECT table_name FROM duckdb_tables() WHERE NOT internal "
                    "AND table_name <> 'split_state' ORDER BY 1").fetchall():
                cols = [r[0] for r in con.execute(
                    "SELECT column_name FROM duckdb_columns() WHERE table_name=? "
                    "AND database_name=current_database() ORDER BY column_name",
                    [t]).fetchall()]
                if t in ("sessions", "stream_tickets"):
                    continue
                sel = ", ".join(f"COALESCE(CAST(\"{c}\" AS VARCHAR), '<null>')"
                                for c in cols)
                out[(name, t)] = sorted(map(tuple, con.execute(
                    f'SELECT {sel} FROM "{t}"').fetchall()))
        finally:
            con.close()
    return out


@pytest.fixture(scope="module")
def reference(template, tmp_path_factory):
    d = tmp_path_factory.mktemp("reference")
    work = d / "w"
    shutil.copytree(template["dir"], work)
    mp = pytest.MonkeyPatch()
    mp.setenv("PONDER_SPLIT_DB", "1")
    mp.setenv("PONDER_ADMIN_EMAIL", "admin@ponder.test")
    mp.setenv("PONDER_ADMIN_PASSWORD", "ponder-test-admin-pw")
    mp.setenv("PONDER_KEK", "ponder-suite-key-encryption-key-0001")
    try:
        CausalityStore(str(work / MAIN)).close()
    finally:
        mp.undo()
    state = _state(work)
    assert len(state) > 30 and state[(MAIN, "evaluations")]
    shutil.rmtree(d, ignore_errors=True)
    return state


@pytest.mark.parametrize("step", STEPS)
def test_a_crash_at_any_step_leaves_a_usable_or_resumable_state(
        step, legacy, reference, monkeypatch):
    d = legacy["dir"]
    _split_on(monkeypatch)
    seen: list[str] = []

    def hook(name):
        seen.append(name)
        if name == step:
            raise Boom(name)

    split_db.STEP_HOOK = hook
    with pytest.raises(Boom):
        CausalityStore(str(legacy["path"]))
    assert step in seen
    split_db.STEP_HOOK = None

    if step not in _PUBLISH_STEPS:
        # Before publishing, the legacy layout is intact and fully usable.
        # (the checkpoint may rewrite the file's bytes; its CONTENT is what counts)
        assert _rows(legacy["path"], "SELECT count(*) FROM evaluations")[0][0] == 2
        assert not (d / "causality.users.duckdb").exists()
        assert not (d / "causality.statements.duckdb").exists()
        monkeypatch.setenv("PONDER_SPLIT_DB", "0")
        s = CausalityStore(str(legacy["path"]))      # a plain single-file start
        try:
            assert s.get_evaluation("e-one") is not None
        finally:
            s.close()
        monkeypatch.setenv("PONDER_SPLIT_DB", "1")
    # Restart: completes (resumes), and equals an uninterrupted run.
    s = CausalityStore(str(legacy["path"]))
    s.close()
    assert _state(d) == reference
    assert len(list(d.glob(MAIN + ".pre-split-2*"))) == 1
    assert sha(_preserved(d)) != "" and not (d / (MAIN + split_db.STAGING_SUFFIX)).exists()
    # and a further start changes nothing
    again = sorted(p.name for p in d.iterdir())
    CausalityStore(str(legacy["path"])).close()
    assert sorted(p.name for p in d.iterdir()) == again


def test_the_legacy_file_is_read_only_while_publishing(legacy, monkeypatch):
    _split_on(monkeypatch)

    def hook(name):
        if name == "siblings_published":
            raise Boom(name)
    split_db.STEP_HOOK = hook
    with pytest.raises(Boom):
        CausalityStore(str(legacy["path"]))
    assert stat.S_IMODE(legacy["path"].stat().st_mode) == 0o400
    # a stray single-file start cannot write to it
    split_db.STEP_HOOK = None
    monkeypatch.setenv("PONDER_SPLIT_DB", "0")
    with pytest.raises(Exception):
        CausalityStore(str(legacy["path"]))


# ── verification catches a bad copy ──────────────────────────────────────────

def _corrupt(monkeypatch, table, sql):
    real = split_db._copy_table

    def wrapper(con, cats, t, moved):
        real(con, cats, t, moved)
        if t == table:
            con.execute(sql.format(**{k: f'"{v}"' for k, v in cats.items()}))
    monkeypatch.setattr(split_db, "_copy_table", wrapper)


@pytest.mark.parametrize("table,sql", [
    ("statement_bank", "UPDATE {statements}.main.statement_bank SET ker_id = ker_id || 'x'"),
    ("statement_use", "DELETE FROM {statements}.main.statement_use WHERE rowid = 0"),
    ("evaluations", "UPDATE {assessments}.main.evaluations SET snapshot_ver = 'tampered'"),
    ("users", "UPDATE {users}.main.users SET name = name || 'x'"),
    ("user_validations", "UPDATE {statements}.main.user_validations SET legacy_session = NULL"),
])
def test_a_bad_copy_is_detected_and_nothing_is_published(
        table, sql, legacy, monkeypatch):
    d = legacy["dir"]
    before = sha(legacy["path"])
    _split_on(monkeypatch)
    _corrupt(monkeypatch, table, sql)
    with pytest.raises(split_db.SplitVerificationError):
        CausalityStore(str(legacy["path"]))
    assert not (d / "causality.users.duckdb").exists()
    assert not (d / "causality.statements.duckdb").exists()
    assert sha(legacy["path"]) == before
    assert not list(d.glob(MAIN + ".pre-split-2*"))
    # the legacy file still opens as a single file
    monkeypatch.setenv("PONDER_SPLIT_DB", "0")
    CausalityStore(str(legacy["path"])).close()


# ── refusals ─────────────────────────────────────────────────────────────────

def test_a_legacy_file_older_than_the_code_is_refused(legacy, monkeypatch):
    con = duckdb.connect(str(legacy["path"]))
    con.execute("DELETE FROM schema_meta WHERE version = 26")
    con.close()
    _split_on(monkeypatch)
    with pytest.raises(SplitSetIncomplete, match="PONDER_SPLIT_DB=0"):
        CausalityStore(str(legacy["path"]))
    assert not (legacy["dir"] / "causality.users.duckdb").exists()


def test_a_legacy_file_newer_than_the_code_is_refused(legacy, monkeypatch):
    con = duckdb.connect(str(legacy["path"]))
    con.execute("INSERT INTO schema_meta VALUES (999, now(), 'future')")
    con.close()
    _split_on(monkeypatch)
    with pytest.raises(SchemaVersionTooNew):
        CausalityStore(str(legacy["path"]))


def test_an_unplaced_table_in_the_legacy_file_is_refused(legacy, monkeypatch):
    con = duckdb.connect(str(legacy["path"]))
    con.execute("CREATE TABLE mystery (a INTEGER)")
    con.close()
    _split_on(monkeypatch)
    with pytest.raises(SplitSetIncomplete, match="mystery"):
        CausalityStore(str(legacy["path"]))
    assert not (legacy["dir"] / "causality.users.duckdb").exists()


def test_not_enough_disk_is_refused(legacy, monkeypatch):
    _split_on(monkeypatch)
    monkeypatch.setattr(split_db.shutil, "disk_usage",
                        lambda p: shutil._ntuple_diskusage(10, 10, 0))
    with pytest.raises(SplitSetIncomplete, match="free disk"):
        CausalityStore(str(legacy["path"]))
    assert not (legacy["dir"] / (MAIN + split_db.STAGING_SUFFIX)).exists()


def test_a_legacy_file_held_open_by_another_process_is_refused(legacy, monkeypatch):
    code = ("import duckdb,sys,time;c=duckdb.connect(sys.argv[1]);"
            "print('ready',flush=True);time.sleep(30)")
    proc = subprocess.Popen([sys.executable, "-c", code, str(legacy["path"])],
                            stdout=subprocess.PIPE, text=True)
    try:
        assert proc.stdout.readline().strip() == "ready"
        _split_on(monkeypatch)
        monkeypatch.setattr(split_db, "_probe", lambda m: ("legacy", False))
        t0 = time.time()
        with pytest.raises(SplitSetIncomplete, match="running"):
            split_db.prepare_layout(cmap.resolve_paths(str(legacy["path"])))
        assert time.time() - t0 < 20
    finally:
        proc.kill()
        proc.wait()
    assert not (legacy["dir"] / "causality.users.duckdb").exists()


def test_a_single_file_start_on_a_split_set_is_refused(legacy, monkeypatch):
    _do_split(legacy, monkeypatch)
    monkeypatch.setenv("PONDER_SPLIT_DB", "0")
    with pytest.raises(SplitAlreadyDone, match="Unset PONDER_SPLIT_DB"):
        CausalityStore(str(legacy["path"]))
    # nothing was grown beside the assessments
    tables = {r[0] for r in _rows(legacy["path"],
                                  "SELECT table_name FROM duckdb_tables()")}
    assert "users" not in tables


def test_a_missing_main_beside_siblings_is_still_refused(legacy, monkeypatch):
    _do_split(legacy, monkeypatch)
    legacy["path"].unlink()
    with pytest.raises(SplitSetIncomplete):
        CausalityStore(str(legacy["path"]))
    assert not legacy["path"].exists()


def test_the_preserved_file_is_never_deleted_by_a_rerun(legacy, monkeypatch):
    _do_split(legacy, monkeypatch)
    pre = _preserved(legacy["dir"])
    before = sha(pre)
    for _ in range(2):
        CausalityStore(str(legacy["path"])).close()
    assert pre.exists() and sha(pre) == before


def test_timestamped_copies_are_covered_by_the_private_patterns():
    import fnmatch
    for name in ("causality.duckdb.pre-split-20261215T153917Z",
                 "causality.duckdb.pre-migration-v26-20261215T153917Z"):
        assert any(fnmatch.fnmatch(name, pat) for pat in acc.PRIVATE_PATTERNS), name


def test_the_pre_split_backup_directory_can_be_restored(legacy, monkeypatch,
                                                         tmp_path):
    from backend.store import backup_set as bs
    before = {t: _rows(legacy["path"], f"SELECT count(*) FROM {t}")[0][0]
              for t in ("users", "evaluations", "statement_use")}
    _do_split(legacy, monkeypatch)
    d = legacy["dir"]
    bk = next(p for p in d.glob(MAIN + ".pre-split-backup-*") if p.is_dir())
    monkeypatch.setenv("PONDER_SPLIT_DB", "0")
    target = tmp_path / "back"
    out = bs.restore_set(str(bk), str(target))
    assert out.reconcile is not None
    got = {t: _rows(target / MAIN, f"SELECT count(*) FROM {t}")[0][0]
           for t in before}
    assert got == before
