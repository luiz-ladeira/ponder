"""Rollout step 3: saved per-user provider keys live in the secrets store.

Every test works on temporary files; nothing under data/ is opened.

What is pinned: the round trip and its binding to the user id, the file mode,
the atomic and locked write, the one-time move out of ``users.api_key_encrypted``
(idempotent, resumable, never losing a key), the rotation of the store, the
deletion of an entry with its user, and that no key material reaches a log, a
response or a DuckDB file.
"""
from __future__ import annotations

import json
import logging
import multiprocessing
import os
import stat
import tempfile
import threading

import pytest
from fastapi.testclient import TestClient

from backend.store import accounts as acc
from backend.store import secrets_store as ss
from backend.store.db import CausalityStore

KEK = "a-long-key-encryption-key-for-the-secrets-store-tests"
KEY_A = "sk-ant-SECRETSstoreUSERa000000000000000"
KEY_B = "sk-ant-SECRETSstoreUSERb000000000000000"


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.setenv("PONDER_KEK", KEK)
    monkeypatch.setenv("PONDER_ADMIN_EMAIL", "root@example.test")
    monkeypatch.setenv("PONDER_ADMIN_PASSWORD", "seededadminpassword")
    monkeypatch.delenv("ASSESSMENTS_DB_PATH", raising=False)


@pytest.fixture()
def tmp():
    with tempfile.TemporaryDirectory() as d:
        yield d


@pytest.fixture()
def store(tmp):
    s = CausalityStore(os.path.join(tmp, "t.duckdb"))
    try:
        yield s
    finally:
        s.close()


def _user(store, n="una"):
    return store.create_user(name=n, email=f"{n}@example.test",
                             password="a-good-password-1")["id"]


# ── round trip, binding ─────────────────────────────────────────────────────

def test_round_trip_and_the_file_is_beside_the_database(store, tmp):
    uid = _user(store)
    store.save_user_key(uid, KEY_A)
    assert store.user_key_plain(uid) == KEY_A
    assert store.secrets.path == os.path.join(tmp, "t.duckdb.secrets")
    raw = open(store.secrets.path, "rb").read()
    assert KEY_A.encode() not in raw and acc.is_encrypted(store.secrets.get(uid))
    assert store.get_user(uid)["api_key_encrypted"]          # has_saved_api_key
    store.clear_user_key(uid)
    assert store.user_key_plain(uid) == ""
    assert not store.get_user(uid)["api_key_encrypted"]


def test_a_blob_copied_to_another_user_is_refused(store, caplog):
    from backend.api.caller_key import effective_api_key
    a, b = _user(store, "ann"), _user(store, "bob")
    store.save_user_key(a, KEY_A)
    store.secrets.set(b, store.secrets.get(a))               # the spoof
    with pytest.raises(acc.SecretUnreadable):
        store.user_key_plain(b)
    with pytest.raises(acc.SecretUnreadable):
        acc.decrypt_key(store.secrets.get(a), aad=b)
    with caplog.at_level(logging.DEBUG):
        assert effective_api_key(store, b, "no-session") == ""
    assert KEY_A not in caplog.text
    assert any(b in r.getMessage() for r in caplog.records)  # names the id only


def test_the_effective_key_comes_from_the_store(store):
    from backend.api.caller_key import effective_api_key
    uid = _user(store)
    store.save_user_key(uid, KEY_A)
    assert effective_api_key(store, uid, "no-session") == KEY_A


# ── the file ────────────────────────────────────────────────────────────────

def test_modes_are_0600(store):
    uid = _user(store)
    store.save_user_key(uid, KEY_A)
    for p in (store.secrets.path, store.secrets.path + ".lock"):
        assert stat.S_IMODE(os.stat(p).st_mode) == 0o600, p


def test_the_new_names_are_in_private_patterns_and_audited(tmp):
    assert "*.secrets" in acc.PRIVATE_PATTERNS
    p = os.path.join(tmp, "x.secrets")
    open(p, "w").write("{}")
    os.chmod(p, 0o644)
    os.chmod(tmp, 0o700)
    assert any("x.secrets" in line for line in acc.audit_data_dir_modes(tmp))


def test_a_missing_file_is_an_empty_store(tmp):
    s = ss.SecretsStore(os.path.join(tmp, "none.secrets"))
    assert s.get("u") is None and s.items() == {} and not s.delete("u")
    assert not os.path.exists(s.path)          # reading and a no-op delete create nothing


@pytest.mark.parametrize("content", [b"", b"not json", b'{"version": 9, "entries": {}}'])
def test_a_corrupt_file_is_an_error_and_is_never_overwritten(tmp, content):
    p = os.path.join(tmp, "c.secrets")
    open(p, "wb").write(content)
    s = ss.SecretsStore(p)
    with pytest.raises(ss.SecretsStoreError):
        s.items()
    with pytest.raises(ss.SecretsStoreError):
        s.set("u", "v2:x:y")
    assert open(p, "rb").read() == content


@pytest.mark.parametrize("target", ["_replace", "_fsync"])
def test_a_failed_write_leaves_the_old_file_and_no_temp(tmp, monkeypatch, target):
    s = ss.SecretsStore(os.path.join(tmp, "a.secrets"))
    s.set("u1", "v2:k:one")
    before = open(s.path, "rb").read()

    def boom(*a, **k):
        raise OSError("disk full")
    with monkeypatch.context() as m:
        m.setattr(ss, target, boom)
        with pytest.raises(OSError):
            s.set("u2", "v2:k:two")
    assert open(s.path, "rb").read() == before
    assert sorted(os.listdir(tmp)) == ["a.secrets", "a.secrets.lock"]
    assert s.items() == {"u1": "v2:k:one"}


def test_concurrent_threads_lose_no_update(tmp):
    path = os.path.join(tmp, "t.duckdb.secrets")
    stores = [ss.SecretsStore(path) for _ in range(8)]
    errs = []

    def work(i):
        try:
            for j in range(5):
                stores[i].set(f"u{i}-{j}", f"v2:k:{i}-{j}")
        except Exception as exc:       # noqa: BLE001
            errs.append(exc)
    ts = [threading.Thread(target=work, args=(i,)) for i in range(8)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert not errs and len(ss.SecretsStore(path).items()) == 40


def _proc_work(path, i):
    s = ss.SecretsStore(path)
    for j in range(5):
        s.set(f"p{i}-{j}", f"v2:k:{i}-{j}")


def test_concurrent_processes_lose_no_update(tmp):
    path = os.path.join(tmp, "p.secrets")
    ctx = multiprocessing.get_context("fork")
    ps = [ctx.Process(target=_proc_work, args=(path, i)) for i in range(4)]
    [p.start() for p in ps]
    [p.join(60) for p in ps]
    assert all(p.exitcode == 0 for p in ps)
    assert len(ss.SecretsStore(path).items()) == 20


def test_memory_mode_has_no_file():
    s = ss.SecretsStore(ss.secrets_path_for(":memory:"))
    s.set("u", "v2:k:x")
    assert s.get("u") == "v2:k:x" and s.path is None
    st = CausalityStore(":memory:")
    try:
        uid = _user(st)
        st.save_user_key(uid, KEY_A)
        assert st.user_key_plain(uid) == KEY_A
    finally:
        st.close()


# ── the move out of the column ──────────────────────────────────────────────

def _plant(path, uid, blob):
    """Put a ciphertext in the legacy column of a closed store's file."""
    import duckdb

    from tests.unit._split_fixture import file_of
    con = duckdb.connect(file_of(path, "users"))
    con.execute("UPDATE users SET api_key_encrypted=? WHERE id=?", [blob, uid])
    con.close()


def _column(path, uid):
    import duckdb

    from tests.unit._split_fixture import file_of
    con = duckdb.connect(file_of(path, "users"), read_only=True)
    try:
        return con.execute("SELECT api_key_encrypted FROM users WHERE id=?",
                           [uid]).fetchone()[0]
    finally:
        con.close()


def _setup_unmoved(tmp):
    path = os.path.join(tmp, "m.duckdb")
    s = CausalityStore(path)
    uid = _user(s)
    s.close()
    blob = acc.encrypt_key(KEY_A, aad=uid)
    _plant(path, uid, blob)
    return path, uid, blob


def test_opening_moves_the_key_and_nulls_the_column(tmp):
    path, uid, blob = _setup_unmoved(tmp)
    s = CausalityStore(path)
    s.close()
    assert ss.SecretsStore(os.path.join(tmp, "m.duckdb.secrets")).get(uid) == blob
    assert _column(path, uid) is None


def test_the_move_is_idempotent(tmp):
    path, uid, blob = _setup_unmoved(tmp)
    CausalityStore(path).close()
    first = open(os.path.join(tmp, "m.duckdb.secrets"), "rb").read()
    CausalityStore(path).close()
    assert open(os.path.join(tmp, "m.duckdb.secrets"), "rb").read() == first
    s = CausalityStore(path)
    try:
        assert s.user_key_plain(uid) == KEY_A
    finally:
        s.close()


def test_a_crash_between_the_write_and_the_null_is_resumed(tmp, monkeypatch):
    path, uid, blob = _setup_unmoved(tmp)
    real = ss.SecretsStore.add_missing

    def write_then_die(self, entries):
        real(self, entries)
        raise RuntimeError("process died after the store write")
    with monkeypatch.context() as m:
        m.setattr(ss.SecretsStore, "add_missing", write_then_die)
        s = CausalityStore(path)
        try:
            assert s.secrets.get(uid) == blob
            assert s.conn.execute("SELECT api_key_encrypted FROM users WHERE id=?",
                                  [uid]).fetchone()[0] == blob      # not yet nulled
            assert s.user_key_plain(uid) == KEY_A
        finally:
            s.close()
    s = CausalityStore(path)                                    # the resume
    try:
        assert s.conn.execute("SELECT api_key_encrypted FROM users WHERE id=?",
                              [uid]).fetchone()[0] is None
        assert s.user_key_plain(uid) == KEY_A
    finally:
        s.close()


def test_a_failed_store_write_leaves_the_column_and_the_key_readable(tmp, monkeypatch):
    path, uid, blob = _setup_unmoved(tmp)

    def boom(self, entries):
        raise OSError("read-only file system")
    monkeypatch.setattr(ss.SecretsStore, "add_missing", boom)
    s = CausalityStore(path)
    try:
        assert s.conn.execute("SELECT api_key_encrypted FROM users WHERE id=?",
                              [uid]).fetchone()[0] == blob
        assert s.user_key_plain(uid) == KEY_A
        assert not os.path.exists(os.path.join(tmp, "m.duckdb.secrets"))
    finally:
        s.close()


def test_the_store_wins_over_a_stale_column_copy(tmp):
    path, uid, blob = _setup_unmoved(tmp)
    newer = acc.encrypt_key(KEY_B, aad=uid)
    ss.SecretsStore(os.path.join(tmp, "m.duckdb.secrets")).set(uid, newer)
    s = CausalityStore(path)
    try:
        assert s.user_key_plain(uid) == KEY_B
        assert s.conn.execute("SELECT api_key_encrypted FROM users WHERE id=?",
                              [uid]).fetchone()[0] is None
    finally:
        s.close()


def test_a_legacy_format_value_is_left_for_the_script(tmp):
    path = os.path.join(tmp, "l.duckdb")
    s = CausalityStore(path)
    uid = _user(s)
    s.close()
    _plant(path, uid, "00" * 40)
    s = CausalityStore(path)
    try:
        assert s.conn.execute("SELECT api_key_encrypted FROM users WHERE id=?",
                              [uid]).fetchone()[0] == "00" * 40
        assert s.secrets.items() == {}
    finally:
        s.close()


def test_the_split_layout_gets_the_same_move(tmp):
    path = os.path.join(tmp, "s.duckdb")
    s = CausalityStore(path)
    uid = _user(s)
    s.save_user_key(uid, KEY_A)
    blob = s.secrets.get(uid)
    s.conn.execute("UPDATE users SET api_key_encrypted=? WHERE id=?", [blob, uid])
    s.close()
    s = CausalityStore(path)
    try:
        assert s.secrets.path == os.path.join(tmp, "s.duckdb.secrets")
        assert s.conn.execute("SELECT api_key_encrypted FROM users WHERE id=?",
                              [uid]).fetchone()[0] is None
        assert s.user_key_plain(uid) == KEY_A
    finally:
        s.close()


def test_no_key_material_reaches_a_duckdb_file(tmp):
    store = CausalityStore(os.path.join(tmp, "t.duckdb"))
    uid = _user(store)
    store.save_user_key(uid, KEY_A)
    blob = store.secrets.get(uid)
    store.close()
    for name in os.listdir(tmp):
        if name.endswith((".duckdb", ".wal")):
            data = open(os.path.join(tmp, name), "rb").read()
            assert KEY_A.encode() not in data and blob.encode() not in data, name


def test_the_pre_migration_set_includes_the_secrets_file(tmp):
    path = os.path.join(tmp, "b.duckdb")
    s = CausalityStore(path)
    uid = _user(s)
    s.save_user_key(uid, KEY_A)
    target = s._pre_migration_copy([99])
    s.close()
    copy = str(target) + ".secrets"
    assert os.path.exists(copy) and stat.S_IMODE(os.stat(copy).st_mode) == 0o600


# ── rotation ────────────────────────────────────────────────────────────────

def test_rotate_kek_covers_the_store(store, monkeypatch):
    from scripts.rotate_kek import rotate
    a, b = _user(store, "ann"), _user(store, "bob")
    store.save_user_key(a, KEY_A)
    store.save_user_key(b, KEY_B)
    garbage = "v2:deadbeef:AAAA"
    store.secrets.set("ghost", garbage)                         # unreadable, kept
    old, new = KEK.encode(), b"the-second-key-encryption-key-00002"
    dry = rotate(store, old, new, apply=False)
    assert dry["rewrapped"] == 2 and store.user_key_plain(a) == KEY_A
    rep = rotate(store, old, new, apply=True)
    assert rep["rewrapped"] == 2 and rep["unreadable"] == 1, rep
    assert store.secrets.get("ghost") == garbage
    monkeypatch.setenv("PONDER_KEK", new.decode())
    assert store.user_key_plain(a) == KEY_A and store.user_key_plain(b) == KEY_B
    again = rotate(store, old, new, apply=True)
    assert again["rewrapped"] == 0 and again["already_new"] >= 2
    monkeypatch.setenv("PONDER_KEK", KEK)
    with pytest.raises(acc.SecretUnreadable):
        store.user_key_plain(a)


def test_migrate_secrets_moves_a_legacy_key_into_the_store(store, tmp):
    from scripts.migrate_secrets import migrate_user_keys
    uid = _user(store)
    store.conn.execute("UPDATE users SET api_key_encrypted=? WHERE id=?",
                       [KEY_A, uid])                            # clear text
    assert migrate_user_keys(store, False)["from_clear"] == 1
    assert store.secrets.get(uid) is None                       # report only
    rep = migrate_user_keys(store, True)
    assert rep["from_clear"] == 1
    assert store.user_key_plain(uid) == KEY_A
    assert store.conn.execute("SELECT api_key_encrypted FROM users WHERE id=?",
                              [uid]).fetchone()[0] is None
    assert migrate_user_keys(store, True)["from_clear"] == 0


# ── through the API ─────────────────────────────────────────────────────────

@pytest.fixture()
def live(monkeypatch, tmp):
    monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
    monkeypatch.setenv("PONDER_DATA_DIR", tmp)
    monkeypatch.setenv("PONDER_THROTTLE", "off")
    import importlib

    import backend.api.app as app_mod
    importlib.reload(app_mod)
    with TestClient(app_mod.app) as c:
        r = c.post("/auth/login", json={"email": "root@example.test",
                                        "password": "seededadminpassword"})
        assert r.status_code == 200, r.text
        yield {"c": c, "app": app_mod, "h": {"Authorization":
               f"Bearer {r.json()['token']}"}, "tmp": tmp}


def test_save_and_clear_through_the_api(live, caplog):
    c, h, st = live["c"], live["h"], live["app"]._store
    uid = st.get_user_by_email("root@example.test")["id"]
    with caplog.at_level(logging.DEBUG):
        r = c.post("/auth/api-key", headers=h, json={"api_key": KEY_A, "remember": True})
        assert r.status_code == 200 and KEY_A not in r.text
        assert st.user_key_plain(uid) == KEY_A
        assert st.conn.execute("SELECT api_key_encrypted FROM users WHERE id=?",
                               [uid]).fetchone()[0] is None
        me = c.get("/auth/me", headers=h)
        assert me.json().get("has_saved_api_key") is True
        assert KEY_A not in me.text
        r = c.post("/auth/api-key", headers=h, json={"api_key": "", "remember": False})
        assert r.status_code == 200
        assert st.secrets.get(uid) is None
        assert c.get("/auth/me", headers=h).json().get("has_saved_api_key") is False
    assert KEY_A not in caplog.text


def test_deleting_a_user_removes_their_entry(live):
    c, h, st = live["c"], live["h"], live["app"]._store
    r = c.post("/admin/users", headers=h,
               json={"name": "Una", "email": "una@example.test",
                     "password": "unapassword12", "role": "user"})
    uid = r.json()["id"]
    st.save_user_key(uid, KEY_B)
    assert st.secrets.has(uid)
    assert c.delete(f"/admin/users/{uid}", headers=h).status_code == 200
    assert not st.secrets.has(uid)
    assert KEY_B.encode() not in open(st.secrets.path, "rb").read()


def test_a_failed_entry_delete_stops_the_user_delete(live, monkeypatch):
    c, h, st = live["c"], live["h"], live["app"]._store
    uid = c.post("/admin/users", headers=h,
                 json={"name": "Una", "email": "una@example.test",
                       "password": "unapassword12", "role": "user"}).json()["id"]
    st.save_user_key(uid, KEY_B)

    def boom(self, user_id):
        raise OSError("cannot write")
    monkeypatch.setattr(ss.SecretsStore, "delete", boom)
    with pytest.raises(OSError):
        c.delete(f"/admin/users/{uid}", headers=h)
    assert st.get_user(uid) is not None                          # still there


def test_the_secrets_file_json_shape(store):
    uid = _user(store)
    store.save_user_key(uid, KEY_A)
    doc = json.load(open(store.secrets.path))
    assert doc["version"] == 1 and list(doc["entries"]) == [uid]


# ── review fixes ────────────────────────────────────────────────────────────

def test_a_copy_of_the_database_has_its_own_secrets_path(tmp):
    live = ss.secrets_path_for(os.path.join(tmp, "causality.duckdb"))
    copy = ss.secrets_path_for(
        os.path.join(tmp, "causality.duckdb.pre-migration-v1-X"))
    assert live != copy
    assert copy.endswith("causality.duckdb.pre-migration-v1-X.secrets")


def test_a_corrupt_secrets_file_is_reported_not_silent(tmp, caplog):
    from backend.api.caller_key import effective_api_key
    s = CausalityStore(os.path.join(tmp, "t.duckdb"))
    try:
        uid = _user(s)
        s.save_user_key(uid, KEY_A)
        with open(s.secrets.path, "wb") as fh:
            fh.write(b"")
        with caplog.at_level(logging.WARNING):
            assert effective_api_key(s, uid, "no-session") == ""
        assert "secrets store is unreadable" in caplog.text
        assert KEY_A not in caplog.text
    finally:
        s.close()
