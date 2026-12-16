"""NS-06, NS-07 and LS-32. What is on the disk when the process is not running.

The acceptance test the plan asks for is a byte search, not an API assertion:
seed a provider key and a session token, drive the application the way a user
would, then read the database file, its write-ahead log and ``settings.json``
as bytes and look for them. An endpoint that returns the right thing while the
file beside it holds the plaintext is a tidy response, nothing more.

Three separate properties are at stake and only the first is about the cipher.

1. **Confidentiality under file disclosure.** A copied ``data/`` directory, a
   backup, a tarball attached to a bug report.
2. **Integrity.** A modified ciphertext must be refused. Without a tag, a
   corrupted provider key is sent to the provider and the failure arrives from
   somewhere else entirely.
3. **Binding.** A value lifted from one row into another must fail. This is the
   one the previous scheme could not do at all, and it is the one that decides
   whose account a run is billed to.
"""
from __future__ import annotations

import json
import os
import tempfile

import pytest
from fastapi.testclient import TestClient

from backend.store import accounts as acc

SEEDED_KEY = "sk-ant-ATRESTseededUSERkey000000000000"
SEEDED_INSTALLATION_KEY = "sk-ant-ATRESTinstallationKEY00000000"
KEK = "a-long-key-encryption-key-for-at-rest-tests"


@pytest.fixture()
def live(monkeypatch):
    tmp = tempfile.mkdtemp()
    monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
    monkeypatch.setenv("PONDER_DATA_DIR", tmp)
    monkeypatch.setenv("PONDER_KEK", KEK)
    monkeypatch.setenv("PONDER_ADMIN_EMAIL", "root@example.test")
    monkeypatch.setenv("PONDER_ADMIN_PASSWORD", "seededadminpassword")
    monkeypatch.setenv("PONDER_THROTTLE", "off")
    import importlib

    import backend.api.settings_mgr as sm
    monkeypatch.setattr(sm, "_SETTINGS_PATH",
                        __import__("pathlib").Path(tmp) / "settings.json")
    import backend.api.app as app_mod
    importlib.reload(app_mod)
    with TestClient(app_mod.app) as c:
        yield {"app": app_mod, "c": c, "dir": tmp, "sm": sm}


def _login(c, email, password, **kw):
    r = c.post("/auth/login", json={"email": email, "password": password, **kw})
    assert r.status_code == 200, r.text
    return r.json()["token"]


def _bytes_under(directory: str) -> bytes:
    """Every byte of every file in the data directory, concatenated."""
    blob = b""
    for root, _dirs, files in os.walk(directory):
        for name in files:
            with open(os.path.join(root, name), "rb") as fh:
                blob += fh.read()
    return blob


# ── NS-07: the byte search ───────────────────────────────────────────────────

def test_no_seeded_key_or_token_is_on_disk_in_the_clear(live):
    c, app_mod = live["c"], live["app"]
    token = _login(c, "root@example.test", "seededadminpassword")
    headers = {"Authorization": f"Bearer {token}"}
    # A saved key, a per-session key, and an installation key in settings.json.
    assert c.post("/auth/api-key", headers=headers,
                  json={"api_key": SEEDED_KEY, "remember": True}
                  ).status_code == 200
    session_token = _login(c, "root@example.test", "seededadminpassword",
                           api_key=SEEDED_KEY + "-session")
    live["sm"].save_settings({"ANTHROPIC_API_KEY": SEEDED_INSTALLATION_KEY})
    c.post("/auth/stream-ticket", headers=headers)
    app_mod._store.conn.execute("CHECKPOINT")

    blob = _bytes_under(live["dir"])
    for name, needle in (("saved user key", SEEDED_KEY),
                         ("per-session key", SEEDED_KEY + "-session"),
                         ("installation key", SEEDED_INSTALLATION_KEY),
                         ("session token", token),
                         ("second session token", session_token)):
        assert needle.encode() not in blob, (
            f"{name} is on disk in the clear under {live['dir']}")


def test_the_search_would_find_a_plaintext_value(live):
    """The guard on the guard: the haystack really is being read.

    Without this, a walk over an empty directory passes every assertion above.
    """
    canary = "PLAINTEXT-CANARY-0001"
    with open(os.path.join(live["dir"], "canary.txt"), "w") as fh:
        fh.write(canary)
    assert canary.encode() in _bytes_under(live["dir"])


def test_the_session_row_holds_a_digest_not_the_token(live):
    c, app_mod = live["c"], live["app"]
    token = _login(c, "root@example.test", "seededadminpassword")
    rows = app_mod._store.conn.execute("SELECT token FROM sessions").fetchall()
    stored = {r[0] for r in rows}
    assert token not in stored
    assert acc.token_digest(token) in stored


def test_a_digested_token_still_signs_in(live):
    """Hashing the stored value must not cost the session its function."""
    c = live["c"]
    token = _login(c, "root@example.test", "seededadminpassword")
    r = c.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200, r.text
    assert c.get("/auth/me", headers={"Authorization": "Bearer " + "x" * 43}
                 ).status_code == 401


def test_a_stream_ticket_is_stored_as_a_digest_and_still_works(live):
    c, app_mod = live["c"], live["app"]
    token = _login(c, "root@example.test", "seededadminpassword")
    t = c.post("/auth/stream-ticket",
               headers={"Authorization": f"Bearer {token}"}).json()["ticket"]
    stored = {r[0] for r in app_mod._store.conn.execute(
        "SELECT ticket FROM stream_tickets").fetchall()}
    assert t not in stored and acc.token_digest(t) in stored
    assert app_mod._store.user_for_stream_ticket(t) is not None


def test_settings_keys_are_stored_encrypted_and_stay_out_of_the_environment(live):
    sm = live["sm"]
    sm.save_settings({"ANTHROPIC_API_KEY": SEEDED_INSTALLATION_KEY})
    raw = json.loads(sm._SETTINGS_PATH.read_text())
    assert raw["ANTHROPIC_API_KEY"].startswith("enc:v2:")
    assert SEEDED_INSTALLATION_KEY not in sm._SETTINGS_PATH.read_text()
    # Readable through the accessor…
    assert sm.get_setting("ANTHROPIC_API_KEY") == SEEDED_INSTALLATION_KEY
    # …and not through the process environment, which every subprocess sees.
    assert os.environ.get("ANTHROPIC_API_KEY") != SEEDED_INSTALLATION_KEY


def test_the_settings_file_is_private(live):
    sm = live["sm"]
    sm.save_settings({"ANTHROPIC_API_KEY": SEEDED_INSTALLATION_KEY})
    mode = os.stat(sm._SETTINGS_PATH).st_mode & 0o777
    assert mode & 0o077 == 0, f"settings.json is mode {mode:04o}"


# ── LS-32: file modes ────────────────────────────────────────────────────────

def test_a_world_readable_data_file_is_reported_and_fixed(live):
    path = os.path.join(live["dir"], "settings.json")
    with open(path, "w") as fh:
        fh.write("{}")
    os.chmod(path, 0o644)
    assert any("settings.json" in p for p in acc.audit_data_dir_modes(live["dir"]))
    acc.harden_data_dir(live["dir"])
    assert acc.audit_data_dir_modes(live["dir"]) == []


def test_the_write_ahead_log_is_covered_by_the_mode_audit(live):
    wal = os.path.join(live["dir"], "t.duckdb.wal")
    with open(wal, "wb") as fh:
        fh.write(b"x")
    os.chmod(wal, 0o666)
    assert any(wal in p for p in acc.audit_data_dir_modes(live["dir"]))


# ── NS-06: round trip, tamper, move, rotate ──────────────────────────────────

def test_round_trip(monkeypatch):
    monkeypatch.setenv("PONDER_KEK", KEK)
    blob = acc.encrypt_secret("value", aad="row-1")
    assert acc.decrypt_secret(blob, aad="row-1") == "value"


def test_one_flipped_byte_raises(monkeypatch):
    monkeypatch.setenv("PONDER_KEK", KEK)
    import base64
    blob = acc.encrypt_secret("value", aad="row-1")
    head, kid, body = blob.split(":", 2)
    raw = bytearray(base64.b64decode(body))
    raw[-1] ^= 0x01
    tampered = f"{head}:{kid}:{base64.b64encode(bytes(raw)).decode()}"
    with pytest.raises(acc.SecretUnreadable):
        acc.decrypt_secret(tampered, aad="row-1")


def test_a_ciphertext_moved_to_another_row_fails(monkeypatch):
    monkeypatch.setenv("PONDER_KEK", KEK)
    blob = acc.encrypt_secret("value", aad="row-1")
    with pytest.raises(acc.SecretUnreadable):
        acc.decrypt_secret(blob, aad="row-2")


def test_an_unbound_secret_is_refused_at_write_time(monkeypatch):
    """A binding the caller may omit is a binding that will be omitted."""
    monkeypatch.setenv("PONDER_KEK", KEK)
    with pytest.raises(ValueError):
        acc.encrypt_secret("value", aad="")


def test_rotation_rewraps_every_row(live, monkeypatch):
    from scripts.rotate_kek import rotate
    c, app_mod = live["c"], live["app"]
    token = _login(c, "root@example.test", "seededadminpassword")
    c.post("/auth/api-key", headers={"Authorization": f"Bearer {token}"},
           json={"api_key": SEEDED_KEY, "remember": True})
    _login(c, "root@example.test", "seededadminpassword",
           api_key=SEEDED_KEY + "-session")

    old, new = KEK.encode(), b"the-second-key-encryption-key-00002"
    report = rotate(app_mod._store, old, new, apply=True)
    assert report["rewrapped"] >= 2, report
    assert report["unreadable"] == 0, report
    assert report["to_key"] == acc.kek_id(new)

    # Under the new key every value reads back; under the old one none do.
    monkeypatch.setenv("PONDER_KEK", new.decode())
    uid = app_mod._store.get_user_by_email("root@example.test")["id"]
    # Step 3: the saved key is in the secrets store, not the users column.
    blob = app_mod._store.secrets.get(uid)
    assert acc.decrypt_key(blob, aad=uid) == SEEDED_KEY
    monkeypatch.setenv("PONDER_KEK", KEK)
    with pytest.raises(acc.SecretUnreadable):
        acc.decrypt_key(blob, aad=uid)


def test_rotation_is_idempotent(live):
    from scripts.rotate_kek import rotate
    c, app_mod = live["c"], live["app"]
    token = _login(c, "root@example.test", "seededadminpassword")
    c.post("/auth/api-key", headers={"Authorization": f"Bearer {token}"},
           json={"api_key": SEEDED_KEY, "remember": True})
    old, new = KEK.encode(), b"the-second-key-encryption-key-00002"
    first = rotate(app_mod._store, old, new, apply=True)
    second = rotate(app_mod._store, old, new, apply=True)
    assert first["rewrapped"] >= 1
    assert second["rewrapped"] == 0, "a second rotation must be a no-op"
    assert second["already_new"] >= 1


def test_the_migration_is_a_no_op_on_an_already_migrated_store(live):
    from scripts.migrate_secrets import (migrate_sessions, migrate_settings,
                                         migrate_tickets, migrate_user_keys)
    c, app_mod = live["c"], live["app"]
    token = _login(c, "root@example.test", "seededadminpassword")
    c.post("/auth/api-key", headers={"Authorization": f"Bearer {token}"},
           json={"api_key": SEEDED_KEY, "remember": True})
    c.post("/auth/stream-ticket", headers={"Authorization": f"Bearer {token}"})
    live["sm"].save_settings({"ANTHROPIC_API_KEY": SEEDED_INSTALLATION_KEY})
    first = {
        "users": migrate_user_keys(app_mod._store, True),
        "sessions": migrate_sessions(app_mod._store, True),
        "tickets": migrate_tickets(app_mod._store, True),
        "settings": migrate_settings(True),
    }
    assert first["users"]["already"] >= 1
    assert first["sessions"]["tokens_digested"] == 0
    assert first["settings"]["already"] >= 1
    second = {
        "users": migrate_user_keys(app_mod._store, True),
        "sessions": migrate_sessions(app_mod._store, True),
        "tickets": migrate_tickets(app_mod._store, True),
        "settings": migrate_settings(True),
    }
    assert second == first, "a second migration run must change nothing"


def test_a_legacy_row_is_migrated_and_then_reads(live, monkeypatch):
    """The upgrade path for an installation that predates v2."""
    from scripts.migrate_secrets import migrate_user_keys
    app_mod = live["app"]
    # Write what the old keystream scheme would have written.
    with open(os.path.join(live["dir"], "secret.key"), "wb") as fh:
        fh.write(b"0123456789abcdef0123456789abcdef")
    os.chmod(os.path.join(live["dir"], "secret.key"), 0o600)
    import hashlib
    import secrets as _s
    nonce = _s.token_bytes(16)
    data = SEEDED_KEY.encode()
    stream = b""
    while len(stream) < len(data):
        stream += hashlib.sha256(b"0123456789abcdef0123456789abcdef" + nonce
                                 + len(stream).to_bytes(4, "big")).digest()
    legacy = (nonce + bytes(a ^ b for a, b in zip(data, stream))).hex()
    uid = app_mod._store.get_user_by_email("root@example.test")["id"]
    app_mod._store.conn.execute(
        "UPDATE users SET api_key_encrypted=? WHERE id=?", [legacy, uid])

    report = migrate_user_keys(app_mod._store, True)
    assert report["from_legacy"] == 1, report
    # Converted to v2 and moved into the secrets store; the column is emptied.
    blob = app_mod._store.secrets.get(uid)
    assert app_mod._store.conn.execute(
        "SELECT api_key_encrypted FROM users WHERE id=?", [uid]).fetchone()[0] is None
    assert acc.is_encrypted(blob)
    assert acc.decrypt_key(blob, aad=uid) == SEEDED_KEY
