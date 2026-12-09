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
    h, _ = _login(c, "lcladeira@uliege.be", "adminponder")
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
    _, body = _login(client, "lcladeira@uliege.be", "adminponder")
    assert body["user"]["must_change_password"] is True, (
        "a default credential that ships in source is one everybody has")


def test_login_does_not_reveal_whether_an_account_exists(client):
    unknown = client.post("/auth/login",
                          json={"email": "nobody@x.org", "password": "x"})
    wrong = client.post("/auth/login",
                        json={"email": "lcladeira@uliege.be", "password": "x"})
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
    """Its own data directory: the secret lives on disk, so a sibling fixture
    tearing down a shared one would make this fail for the wrong reason."""
    with tempfile.TemporaryDirectory() as d:
        monkeypatch.setenv("PONDER_DATA_DIR", d)
        blob = acc.encrypt_key("sk-abc123")
        assert "sk-abc123" not in blob
        assert acc.decrypt_key(blob) == "sk-abc123"


def test_a_secret_whose_edge_bytes_are_whitespace_still_round_trips(monkeypatch):
    """A regression with a 5% hit rate, which is the worst kind.

    server_secret() used to .strip() the file it read. The call that CREATES
    the file returns the raw 32 bytes; every later call re-read and stripped
    them. When the random secret began or ended with one of the six
    whitespace bytes the two disagreed, and every key stored under the long
    form decrypted to nothing \u2014 on roughly one installation in twenty, with
    no error anywhere. Written as a fixed secret so it fails every time
    rather than one run in twenty.
    """
    with tempfile.TemporaryDirectory() as d:
        monkeypatch.setenv("PONDER_DATA_DIR", d)
        with open(os.path.join(d, "secret.key"), "wb") as fh:
            fh.write(b"\r" + bytes(range(30)) + b" ")
        assert acc.decrypt_key(acc.encrypt_key("sk-abc123")) == "sk-abc123"


def test_losing_the_server_secret_makes_stored_keys_unreadable_not_wrong(monkeypatch):
    """An operational property worth stating rather than discovering.

    The keys are encrypted under a per-installation secret in data/secret.key.
    Lose that file and every stored key is gone \u2014 decryption returns empty
    rather than garbage, so the app asks for the key again instead of sending
    nonsense to the provider. Back up the file or expect users to re-enter.
    """
    with tempfile.TemporaryDirectory() as d:
        monkeypatch.setenv("PONDER_DATA_DIR", d)
        blob = acc.encrypt_key("sk-abc123")
    with tempfile.TemporaryDirectory() as d2:
        monkeypatch.setenv("PONDER_DATA_DIR", d2)   # a different installation
        assert acc.decrypt_key(blob) == ""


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
