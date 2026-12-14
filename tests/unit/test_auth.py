"""Accounts, sessions and the rights model.

What is checked here is the part that cannot be checked by looking: that a
refusal happens on the server. Every control the SPA hides is a courtesy; the
tests below are the lock.
"""
from __future__ import annotations

import os
import tempfile

import pytest
from fastapi.testclient import TestClient

from backend.store import accounts as acc


@pytest.fixture()
def client(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        db = os.path.join(tmp, "t.duckdb")
        monkeypatch.setenv("DB_PATH", db)
        monkeypatch.setenv("PONDER_DATA_DIR", tmp)
        import importlib

        import backend.api.app as app_mod
        importlib.reload(app_mod)
        with TestClient(app_mod.app) as c:
            yield c


def _admin(c):
    h, _ = _login(c, "admin@ponder.test", "ponder-test-admin-pw")
    return h


def _invite(c, email="jo@x.org", name="Jo", password="longenough1", **kw):
    """Create an account the way the product does: an admin invites."""
    return c.post("/auth/register", headers=_admin(c),
                  json={"name": name, "email": email, "password": password, **kw})


def _login(c, email, password, **kw):
    r = c.post("/auth/login", json={"email": email, "password": password, **kw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}, r.json()


# ── passwords ────────────────────────────────────────────────────────────────

def test_a_password_is_never_stored_in_a_recoverable_form():
    h, s, prm = acc.hash_password("correct horse battery staple")
    assert "correct" not in h and "correct" not in s
    assert prm.startswith("scrypt:")
    assert acc.verify_password("correct horse battery staple", h, s, prm)
    assert not acc.verify_password("Correct horse battery staple", h, s, prm)


def test_the_cost_parameters_travel_with_the_hash():
    """So the work factor can be raised later without locking anyone out."""
    h, s, prm = acc.hash_password("pw")
    n = int(prm.split(":")[1])
    assert n >= 2 ** 14
    assert acc.verify_password("pw", h, s, prm)
    # a hash made at a different cost still verifies under ITS own parameters
    assert not acc.verify_password("pw", h, s, "scrypt:1024:8:1")


def test_a_malformed_parameter_string_fails_closed():
    assert not acc.verify_password("pw", "aa", "bb", "not-a-scheme")


# ── the rights model ─────────────────────────────────────────────────────────

@pytest.mark.parametrize("rights,capability,allowed", [
    (acc.FULL,      "read",      True),
    (acc.FULL,      "validate",  True),
    (acc.FULL,      "assess",    True),
    (acc.CURATOR,   "read",      True),
    (acc.CURATOR,   "validate",  True),
    # The one that matters: re-assessment rewrites every rating and narrative,
    # so a reviewer who could trigger it could overwrite what they are reviewing.
    (acc.CURATOR,   "assess",    False),
    (acc.READ_ONLY, "read",      True),
    (acc.READ_ONLY, "validate",  False),
    (acc.READ_ONLY, "assess",    False),
    (None,          "read",      False),
])
def test_rights_table(rights, capability, allowed):
    user = acc.Caller("u", "u@x", "U", "user", "tok")
    assert user.may(capability, rights) is allowed


def test_an_admin_may_act_on_a_project_they_do_not_belong_to():
    """That is what the console is for; it is stated rather than implied."""
    admin = acc.Caller("a", "a@x", "A", "admin", "tok")
    assert admin.may("assess", None)


# ── the API surface ──────────────────────────────────────────────────────────

def test_the_seeded_admin_must_change_its_password(client):
    _, body = _login(client, "admin@ponder.test", "ponder-test-admin-pw")
    assert body["user"]["must_change_password"] is True, (
        "a default credential that ships in source is one everybody has")


def test_login_does_not_reveal_whether_an_account_exists(client):
    unknown = client.post("/auth/login",
                          json={"email": "nobody@x.org", "password": "x"})
    wrong = client.post("/auth/login",
                        json={"email": "admin@ponder.test", "password": "x"})
    assert unknown.status_code == wrong.status_code == 401
    assert unknown.json()["detail"] == wrong.json()["detail"]


def test_an_unauthenticated_request_is_401_not_403(client):
    """Unidentified is not forbidden, and conflating them makes an expired
    session look like a permissions bug."""
    assert client.get("/auth/me").status_code == 401
    assert client.get("/auth/me",
                      headers={"Authorization": "Bearer nonsense"}).status_code == 401


def test_registration_requires_a_usable_password(client):
    r = client.post("/auth/register", headers=_admin(client),
                    json={"name": "A", "email": "a@b.org", "password": "short"})
    assert r.status_code == 400


def test_a_user_payload_never_carries_a_secret(client):
    """Built by naming what may leave, so a column added later is excluded by
    default rather than leaking until someone notices."""
    r = _invite(client, affiliation="ULiege")
    assert r.status_code == 200
    assert not {"password_hash", "password_salt", "password_params",
                "api_key_encrypted"} & set(r.json())
    assert r.json()["has_saved_api_key"] is False


def test_email_is_folded_so_one_address_is_one_account(client):
    _invite(client, email="JO@x.org")
    dup = _invite(client, email="jo@X.ORG", name="Other")
    assert dup.status_code == 400


def test_an_api_key_is_not_persisted_unless_the_user_asks(client):
    _invite(client)
    h, body = _login(client, "jo@x.org", "longenough1",
                     api_key="sk-ephemeral", remember_api_key=False)
    assert body["user"]["has_saved_api_key"] is False
    client.post("/auth/api-key", json={"api_key": "sk-kept", "remember": True},
                headers=h)
    assert client.get("/auth/me", headers=h).json()["has_saved_api_key"] is True
    # and the value itself is never returned, to anyone
    assert "api_key" not in client.get("/auth/me", headers=h).json()


def test_logging_out_revokes_the_session_server_side(client):
    """A self-contained token would make logout a lie — there would be no
    server state to revoke."""
    _invite(client)
    h, _ = _login(client, "jo@x.org", "longenough1")
    assert client.post("/auth/logout", headers=h).status_code == 200
    assert client.get("/auth/me", headers=h).status_code == 401


def test_changing_a_password_invalidates_the_old_one(client):
    _invite(client)
    h, _ = _login(client, "jo@x.org", "longenough1")
    assert client.post("/auth/password", headers=h, json={
        "current_password": "wrong", "new_password": "anotherlong1"}).status_code == 403
    assert client.post("/auth/password", headers=h, json={
        "current_password": "longenough1", "new_password": "anotherlong1"}).status_code == 200
    assert client.post("/auth/login", json={
        "email": "jo@x.org", "password": "longenough1"}).status_code == 401


def test_a_stored_key_round_trips_but_is_not_plaintext_in_the_database(monkeypatch):
    """The replacement for the old keystream test (NS-06).

    The property that matters is unchanged — the plaintext is not in the blob —
    but the scheme now authenticates and binds, so the round trip has to name
    the record the value belongs to.
    """
    monkeypatch.setenv("PONDER_KEK", "a-long-key-encryption-key-for-tests")
    blob = acc.encrypt_key("sk-abc123", aad="user-1")
    assert "sk-abc123" not in blob
    assert blob.startswith("v2:")
    assert acc.decrypt_key(blob, aad="user-1") == "sk-abc123"


def test_a_modified_ciphertext_is_refused_rather_than_decrypted(monkeypatch):
    """One flipped byte raises. The old scheme returned a different key.

    Unauthenticated encryption has no way to tell a corrupted value from a
    valid one, so a mangled key was sent to the provider and the failure
    surfaced as an authentication error from Anthropic, three layers from the
    byte that caused it.
    """
    monkeypatch.setenv("PONDER_KEK", "a-long-key-encryption-key-for-tests")
    blob = acc.encrypt_key("sk-abc123", aad="user-1")
    head, kid, body = blob.split(":", 2)
    flipped = body[:-2] + ("AA" if body[-2:] != "AA" else "AB")
    with pytest.raises(acc.SecretUnreadable):
        acc.decrypt_key(f"{head}:{kid}:{flipped}", aad="user-1")


def test_a_ciphertext_moved_to_another_row_fails(monkeypatch):
    """The binding, which is the half the old scheme did not have at all.

    Without it, copying one user's stored key into another user's row gave the
    second user the first one's provider account, and every run they started
    was billed to it.
    """
    monkeypatch.setenv("PONDER_KEK", "a-long-key-encryption-key-for-tests")
    blob = acc.encrypt_key("sk-abc123", aad="user-1")
    with pytest.raises(acc.SecretUnreadable):
        acc.decrypt_key(blob, aad="user-2")


def test_losing_the_key_encryption_key_raises_rather_than_returning_nothing(monkeypatch):
    """An operational property worth stating rather than discovering.

    Lose the KEK and every stored provider key is gone. It now says so: the old
    code returned "" for anything it could not read, which is also what it
    returned for a user who never saved a key, so a lost key file looked like
    an empty field and the installation silently fell back to the shared key.
    """
    monkeypatch.setenv("PONDER_KEK", "the-first-key-encryption-key-000001")
    blob = acc.encrypt_key("sk-abc123", aad="user-1")
    monkeypatch.setenv("PONDER_KEK", "a-different-key-encryption-key-0002")
    with pytest.raises(acc.SecretUnreadable) as exc:
        acc.decrypt_key(blob, aad="user-1")
    assert "rotate_kek" in str(exc.value) or "wrapped under key" in str(exc.value)


def test_production_will_not_start_without_a_key_encryption_key(monkeypatch):
    """NS-06's last clause: the refusal names the variable to set."""
    monkeypatch.setenv("PONDER_ENV", "production")
    monkeypatch.delenv("PONDER_KEK", raising=False)
    monkeypatch.delenv("PONDER_KEK_FILE", raising=False)
    with pytest.raises(acc.KEKMissing) as exc:
        acc.require_kek_at_startup()
    assert "PONDER_KEK" in str(exc.value)


def test_the_key_file_may_not_live_inside_the_data_directory(monkeypatch, tmp_path):
    """LS-32. A key inside the directory that gets backed up is not a key."""
    monkeypatch.setenv("PONDER_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("PONDER_KEK_FILE", str(tmp_path / "kek"))
    with pytest.raises(RuntimeError) as exc:
        acc.kek_file_path()
    assert "outside the data directory" in str(exc.value)
    monkeypatch.setenv("PONDER_KEK_FILE", str(tmp_path.parent / "kek"))
    assert acc.kek_file_path() == str(tmp_path.parent / "kek")


def test_a_session_token_is_stored_only_as_a_digest(monkeypatch):
    """NS-07. The row holds a hash, so a copied table opens nothing."""
    token = acc.new_session_token()
    digest = acc.token_digest(token)
    assert digest != token and len(digest) == 64
    assert acc.token_digest(token) == digest, "the digest must be stable"


def test_registration_is_closed_to_everyone_but_an_admin():
    """Invitation only. Open registration on a tool holding unpublished
    assessments means anyone who reaches the URL gets an account."""


def test_an_anonymous_visitor_cannot_create_an_account(client):
    r = client.post("/auth/register", json={
        "name": "Walk In", "email": "walkin@x.org", "password": "longenough1"})
    assert r.status_code == 401


def test_a_normal_user_cannot_create_an_account(client):
    _invite(client)
    h, _ = _login(client, "jo@x.org", "longenough1")
    r = client.post("/auth/register", headers=h, json={
        "name": "Friend", "email": "friend@x.org", "password": "longenough1"})
    assert r.status_code == 403


def test_an_invited_account_must_change_its_password_at_first_login(client):
    """The admin sets the first password, so it is a credential two people know
    until the user replaces it."""
    _invite(client)
    _, body = _login(client, "jo@x.org", "longenough1")
    assert body["user"]["must_change_password"] is True
