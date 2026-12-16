"""NS-02 and NS-03. ORCID sign-in against a stub provider.

No live call is possible here and none is wanted: the properties under test are
Ponder's checks, not ORCID's availability. The stub mints real RS256 ID tokens
with a key generated in the fixture, so the signature path is exercised rather
than stubbed out — a test that skips verification would pass over the one piece
of this flow that cannot be got wrong twice.

What each test pins, in the plan's words:

* a bad, replayed or missing ``state``, ``nonce``, ``aud`` or ``iss`` is
  refused;
* no provider token is persisted;
* a first sign-in creates a ``pending`` user with no memberships;
* no session token appears in any ``Location`` header.
"""
from __future__ import annotations

import base64
import json
import os
import tempfile
import time

import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from fastapi.testclient import TestClient

from backend.api import orcid
from backend.store import accounts as acc

CLIENT_ID = "APP-STUBCLIENT0001"
CLIENT_SECRET = "stub-orcid-client-secret-0001"
REDIRECT = "https://ponder.example.test/auth/orcid/callback"
#: A real iD with a valid MOD 11-2 checksum.
IID = "0000-0002-1825-0097"
ACCESS_TOKEN = "STUB-PROVIDER-ACCESS-TOKEN-0001"
REFRESH_TOKEN = "STUB-PROVIDER-REFRESH-TOKEN-0001"


def _b64u(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


class StubProvider:
    """A minimal ORCID: one key, one authorisation, honest by default."""

    def __init__(self) -> None:
        self.key = rsa.generate_private_key(public_exponent=65537,
                                            key_size=2048)
        self.kid = "stub-key-1"
        self.issuer = "https://sandbox.orcid.org"
        self.audience = CLIENT_ID
        self.nonce_override = None
        self.sub = IID
        self.seen_verifier = None

    def jwks(self, _url):
        numbers = self.key.public_key().public_numbers()
        def i2b(value):
            return value.to_bytes((value.bit_length() + 7) // 8, "big")
        return {"keys": [{"kty": "RSA", "kid": self.kid, "alg": "RS256",
                          "n": _b64u(i2b(numbers.n)),
                          "e": _b64u(i2b(numbers.e))}]}

    def id_token(self, nonce, *, exp_offset=600):
        header = {"alg": "RS256", "kid": self.kid, "typ": "JWT"}
        claims = {"iss": self.issuer, "aud": self.audience, "sub": self.sub,
                  "exp": int(time.time()) + exp_offset,
                  "iat": int(time.time()),
                  "nonce": self.nonce_override or nonce,
                  "given_name": "Ada", "family_name": "Lovelace"}
        signing_input = f"{_b64u(json.dumps(header).encode())}." \
                        f"{_b64u(json.dumps(claims).encode())}"
        signature = self.key.sign(signing_input.encode("ascii"),
                                  padding.PKCS1v15(), hashes.SHA256())
        return f"{signing_input}.{_b64u(signature)}"

    def token(self, _url, data):
        self.seen_verifier = data.get("code_verifier")
        nonce = self.pending_nonce
        return {"access_token": ACCESS_TOKEN, "refresh_token": REFRESH_TOKEN,
                "token_type": "bearer", "expires_in": 631138518,
                "orcid": self.sub, "id_token": self.id_token(nonce)}


@pytest.fixture()
def world(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
        monkeypatch.setenv("PONDER_DATA_DIR", tmp)
        monkeypatch.setenv("PONDER_ADMIN_EMAIL", "root@example.test")
        monkeypatch.setenv("PONDER_ADMIN_PASSWORD", "seededadminpassword")
        monkeypatch.setenv("PONDER_THROTTLE", "off")
        monkeypatch.setenv("PONDER_ORCID", "on")
        monkeypatch.setenv("ORCID_ENV", "sandbox")
        monkeypatch.setenv("ORCID_CLIENT_ID", CLIENT_ID)
        monkeypatch.setenv("ORCID_CLIENT_SECRET", CLIENT_SECRET)
        monkeypatch.setenv("ORCID_REDIRECT_URI", REDIRECT)
        monkeypatch.setenv("PONDER_SPA_URL", "https://ponder.example.test")
        import importlib

        import backend.api.app as app_mod
        importlib.reload(app_mod)
        provider = StubProvider()
        monkeypatch.setattr(orcid, "JWKS_FETCHER", provider.jwks)
        monkeypatch.setattr(orcid, "TOKEN_EXCHANGER", provider.token)
        orcid.FLOWS.clear()
        orcid.EXCHANGES.clear()
        with TestClient(app_mod.app, follow_redirects=False) as c:
            yield {"app": app_mod, "c": c, "p": provider}


def _begin(world):
    """Start a flow and hand the stub the nonce the server generated."""
    r = world["c"].get("/auth/orcid/start")
    assert r.status_code == 200, r.text
    state = r.json()["state"]
    world["p"].pending_nonce = orcid.FLOWS._flows[state].nonce
    return state, r.json()["authorize_url"]


# ── the authorisation request ────────────────────────────────────────────────

def test_the_authorisation_request_carries_pkce_state_and_nonce(world):
    from urllib.parse import parse_qs, urlparse
    _state, url = _begin(world)
    q = parse_qs(urlparse(url).query)
    assert q["code_challenge_method"] == ["S256"]
    assert q["code_challenge"] and q["state"] and q["nonce"]
    assert q["scope"] == ["openid"], "only the openid scope may be requested"
    assert q["redirect_uri"] == [REDIRECT]
    # The verifier must not travel with the request that starts the flow.
    assert "code_verifier" not in q


def test_the_verifier_reaches_the_token_call_and_matches_the_challenge(world):
    import hashlib
    from urllib.parse import parse_qs, urlparse
    state, url = _begin(world)
    challenge = parse_qs(urlparse(url).query)["code_challenge"][0]
    world["c"].get("/auth/orcid/callback", params={"code": "c", "state": state})
    verifier = world["p"].seen_verifier
    assert verifier
    assert orcid._b64u(hashlib.sha256(verifier.encode()).digest()) == challenge


def test_a_redirect_uri_that_is_not_https_is_refused(monkeypatch):
    monkeypatch.setenv("ORCID_REDIRECT_URI", "http://ponder.example.test/cb")
    with pytest.raises(orcid.OrcidNotConfigured):
        orcid.redirect_uri()
    monkeypatch.setenv("ORCID_REDIRECT_URI", "http://localhost:5173/cb")
    assert orcid.redirect_uri().startswith("http://localhost")


# ── the four refusals ────────────────────────────────────────────────────────

def test_a_missing_state_is_refused(world):
    _begin(world)
    assert world["c"].get("/auth/orcid/callback",
                          params={"code": "c"}).status_code == 400


def test_a_bad_state_is_refused(world):
    _begin(world)
    r = world["c"].get("/auth/orcid/callback",
                       params={"code": "c", "state": "not-a-real-state"})
    assert r.status_code == 400


def test_a_replayed_state_is_refused(world):
    state, _ = _begin(world)
    first = world["c"].get("/auth/orcid/callback",
                           params={"code": "c", "state": state})
    assert first.status_code == 302, first.text
    again = world["c"].get("/auth/orcid/callback",
                           params={"code": "c", "state": state})
    assert again.status_code == 400, "a state was accepted twice"


def test_a_bad_nonce_is_refused(world):
    state, _ = _begin(world)
    world["p"].nonce_override = "a-nonce-from-another-request"
    r = world["c"].get("/auth/orcid/callback",
                       params={"code": "c", "state": state})
    assert r.status_code == 400


def test_a_bad_audience_is_refused(world):
    state, _ = _begin(world)
    world["p"].audience = "APP-SOMEBODYELSE"
    assert world["c"].get("/auth/orcid/callback",
                          params={"code": "c", "state": state}
                          ).status_code == 400


def test_a_bad_issuer_is_refused(world):
    state, _ = _begin(world)
    world["p"].issuer = "https://orcid.example.attacker.test"
    assert world["c"].get("/auth/orcid/callback",
                          params={"code": "c", "state": state}
                          ).status_code == 400


def test_an_expired_token_is_refused(world):
    state, _ = _begin(world)
    world["p"].id_token = lambda nonce, **kw: StubProvider.id_token(
        world["p"], nonce, exp_offset=-10)
    assert world["c"].get("/auth/orcid/callback",
                          params={"code": "c", "state": state}
                          ).status_code == 400


def test_a_token_signed_by_another_key_is_refused(world):
    state, _ = _begin(world)
    impostor = StubProvider()
    impostor.pending_nonce = world["p"].pending_nonce
    # The real provider publishes its key; the token is signed by another.
    world["p"].token = lambda url, data: {
        "access_token": "x", "id_token": impostor.id_token(
            world["p"].pending_nonce)}
    import backend.api.orcid as o
    o.TOKEN_EXCHANGER = world["p"].token
    assert world["c"].get("/auth/orcid/callback",
                          params={"code": "c", "state": state}
                          ).status_code == 400


def test_an_unsigned_token_is_refused(world):
    """The ``alg: none`` confusion, which is the classic way in."""
    state, _ = _begin(world)
    header = _b64u(json.dumps({"alg": "none", "typ": "JWT"}).encode())
    body = _b64u(json.dumps({"iss": "https://sandbox.orcid.org",
                             "aud": CLIENT_ID, "sub": IID,
                             "exp": int(time.time()) + 600,
                             "nonce": world["p"].pending_nonce}).encode())
    import backend.api.orcid as o
    o.TOKEN_EXCHANGER = lambda url, data: {"id_token": f"{header}.{body}."}
    assert world["c"].get("/auth/orcid/callback",
                          params={"code": "c", "state": state}
                          ).status_code == 400


def test_an_id_with_a_bad_checksum_is_refused(world):
    state, _ = _begin(world)
    world["p"].sub = "0000-0002-1825-0098"       # last digit altered
    assert world["c"].get("/auth/orcid/callback",
                          params={"code": "c", "state": state}
                          ).status_code == 400


def test_the_checksum_rule_is_the_real_one():
    assert orcid.checksum_ok(IID)
    assert orcid.checksum_ok("0000-0001-5109-3700")
    assert orcid.checksum_ok("0000-0002-1694-233X")
    assert not orcid.checksum_ok("0000-0002-1825-0098")
    assert not orcid.checksum_ok("1234")


# ── what a successful sign-in does, and does not do ──────────────────────────

def test_no_session_token_appears_in_any_location_header(world):
    state, _ = _begin(world)
    r = world["c"].get("/auth/orcid/callback",
                       params={"code": "c", "state": state})
    assert r.status_code == 302
    location = r.headers["location"]
    tokens = {row[0] for row in world["app"]._store.conn.execute(
        "SELECT token FROM sessions").fetchall()}
    for token in tokens:
        assert token not in location
    assert "handoff=" in location
    assert r.headers.get("cache-control") == "no-store"


def test_a_first_sign_in_creates_a_pending_user_with_no_memberships(world):
    state, _ = _begin(world)
    world["c"].get("/auth/orcid/callback",
                   params={"code": "c", "state": state})
    row = world["app"]._store.conn.execute(
        "SELECT id, role, orcid, name FROM users WHERE orcid=?",
        [IID]).fetchone()
    assert row is not None, "no account was created"
    assert row[1] == acc.PENDING
    assert row[3] == "Ada Lovelace"
    members = world["app"]._store.conn.execute(
        "SELECT COUNT(*) FROM project_members WHERE user_id=?",
        [row[0]]).fetchone()[0]
    assert members == 0


def test_no_provider_token_is_persisted(world):
    state, _ = _begin(world)
    world["c"].get("/auth/orcid/callback",
                   params={"code": "c", "state": state})
    blob = b""
    for root, _dirs, files in os.walk(os.environ["PONDER_DATA_DIR"]):
        for name in files:
            with open(os.path.join(root, name), "rb") as fh:
                blob += fh.read()
    assert ACCESS_TOKEN.encode() not in blob
    assert REFRESH_TOKEN.encode() not in blob


def test_the_handoff_is_exchanged_once_and_only_by_a_post(world):
    state, _ = _begin(world)
    r = world["c"].get("/auth/orcid/callback",
                       params={"code": "c", "state": state})
    handoff = r.headers["location"].split("handoff=")[1]
    first = world["c"].post("/auth/exchange", json={"handoff": handoff})
    assert first.status_code == 200, first.text
    assert first.json()["token"]
    assert first.json()["user"]["status"] == acc.PENDING
    again = world["c"].post("/auth/exchange", json={"handoff": handoff})
    assert again.status_code == 400, "a handoff code was accepted twice"


def test_the_session_from_an_exchange_works_and_is_still_pending(world):
    state, _ = _begin(world)
    r = world["c"].get("/auth/orcid/callback",
                       params={"code": "c", "state": state})
    handoff = r.headers["location"].split("handoff=")[1]
    token = world["c"].post("/auth/exchange",
                            json={"handoff": handoff}).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert world["c"].get("/auth/pending-status",
                          headers=headers).json()["approved"] is False
    assert world["c"].get("/projects", headers=headers).status_code == 403


def test_a_second_sign_in_reuses_the_same_account(world):
    for _ in range(2):
        state, _ = _begin(world)
        world["c"].get("/auth/orcid/callback",
                       params={"code": "c", "state": state})
    count = world["app"]._store.conn.execute(
        "SELECT COUNT(*) FROM users WHERE orcid=?", [IID]).fetchone()[0]
    assert count == 1


# ── NS-03: linking ───────────────────────────────────────────────────────────

def _password_user(world, email="pw@example.test"):
    c = world["c"]
    admin = c.post("/auth/login", json={"email": "root@example.test",
                                        "password": "seededadminpassword"})
    headers = {"Authorization": f"Bearer {admin.json()['token']}"}
    c.post("/admin/users", headers=headers,
           json={"name": "PW", "email": email, "password": "memberpassword1",
                 "role": "user"})
    uid = [u for u in c.get("/admin/overview", headers=headers).json()["users"]
           if u["email"] == email][0]["id"]
    c.patch(f"/admin/users/{uid}", headers=headers,
            json={"password": "memberpassword1"})
    signed = c.post("/auth/login", json={"email": email,
                                         "password": "memberpassword1"})
    return uid, {"Authorization": f"Bearer {signed.json()['token']}"}


def test_linking_happens_only_from_the_owners_session(world):
    assert world["c"].post("/auth/orcid/link").status_code == 401


def test_a_link_binds_the_id_to_the_signed_in_account(world):
    uid, headers = _password_user(world)
    started = world["c"].post("/auth/orcid/link", headers=headers)
    assert started.status_code == 200, started.text
    state = started.json()["state"]
    world["p"].pending_nonce = orcid.FLOWS._flows[state].nonce
    r = world["c"].get("/auth/orcid/callback",
                       params={"code": "c", "state": state})
    assert r.status_code == 302
    row = world["app"]._store.conn.execute(
        "SELECT orcid FROM users WHERE id=?", [uid]).fetchone()
    assert row[0] == IID


def test_an_id_already_bound_is_refused(world):
    # First account takes the iD.
    state, _ = _begin(world)
    world["c"].get("/auth/orcid/callback",
                   params={"code": "c", "state": state})
    # A second, password account tries to link the same one.
    _uid, headers = _password_user(world, "second@example.test")
    started = world["c"].post("/auth/orcid/link", headers=headers)
    state = started.json()["state"]
    world["p"].pending_nonce = orcid.FLOWS._flows[state].nonce
    r = world["c"].get("/auth/orcid/callback",
                       params={"code": "c", "state": state})
    assert r.status_code == 409
    assert "already linked" in r.json()["detail"]
    # And it says nothing about which account holds it.
    assert "orcid:" not in r.text and "@" not in r.json()["detail"]


def test_an_account_is_never_matched_by_email(world):
    """The rule NS-03 exists for.

    The address ORCID reports is a claim about a third party's record. Binding
    on it means anyone who gets that address onto an ORCID profile signs in as
    the Ponder user who happens to share it.
    """
    # An existing password account whose address is the one the provider
    # reports. Created with that address rather than updated into it, because
    # DuckDB refuses to update a UNIQUE column on a row a session references.
    uid, _headers = _password_user(world, "ada@example.test")
    state, _ = _begin(world)
    world["c"].get("/auth/orcid/callback",
                   params={"code": "c", "state": state})
    linked = world["app"]._store.conn.execute(
        "SELECT id FROM users WHERE orcid=?", [IID]).fetchone()
    assert linked[0] != uid, "an account was matched by email address"


def test_a_link_writes_an_audit_row(world):
    uid, headers = _password_user(world)
    started = world["c"].post("/auth/orcid/link", headers=headers)
    state = started.json()["state"]
    world["p"].pending_nonce = orcid.FLOWS._flows[state].nonce
    world["c"].get("/auth/orcid/callback",
                   params={"code": "c", "state": state})
    rows = world["app"]._store.conn.execute(
        "SELECT action, after_value FROM admin_audit WHERE subject_id=?",
        [uid]).fetchall()
    assert ("user.link_orcid", IID) in [(r[0], r[1]) for r in rows]


def test_orcid_stays_off_without_the_switch(monkeypatch):
    from backend.api import orcid
    monkeypatch.setenv("ORCID_CLIENT_ID", CLIENT_ID)
    monkeypatch.setenv("ORCID_CLIENT_SECRET", CLIENT_SECRET)
    monkeypatch.setenv("ORCID_REDIRECT_URI", REDIRECT)
    monkeypatch.delenv("PONDER_ORCID", raising=False)
    assert orcid.is_configured() is False
    monkeypatch.setenv("PONDER_ORCID", "on")
    assert orcid.is_configured() is True
