"""LS-33 and LS-34. What a browser and an unauthenticated caller may do.

Two separate questions that share a fixture.

**Headers and CORS (LS-34).** The API answered every origin with
``Access-Control-Allow-Origin: *``. The list is now exact and comes from the
environment, with no wildcard and no pattern: a pattern is how
``https://ponder.example.com.attacker.test`` is admitted. Ordering matters as
much as the list — the CORS layer has to sit OUTSIDE the policy middleware, or
a 401 produced by the policy layer reaches the browser without CORS headers and
is reported as a network failure instead of as the refusal it is.

**Throttling (LS-33).** Counted by account and by address, with a refusal that
says nothing about whether the account exists. The last property is the one
worth testing, because it is the one a limiter normally breaks: a limiter that
only fires for real accounts is an account-enumeration oracle wearing a
different status code.
"""
from __future__ import annotations

import os
import tempfile

import pytest
from fastapi.testclient import TestClient

from backend.api import throttle


@pytest.fixture()
def client(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
        monkeypatch.setenv("PONDER_DATA_DIR", tmp)
        monkeypatch.setenv("PONDER_ADMIN_EMAIL", "root@example.test")
        monkeypatch.setenv("PONDER_ADMIN_PASSWORD", "seededadminpassword")
        monkeypatch.setenv("PONDER_ALLOWED_ORIGINS",
                           "https://ponder.example.test,http://localhost:5173")
        import importlib

        import backend.api.app as app_mod
        importlib.reload(app_mod)
        with TestClient(app_mod.app) as c:
            yield c


# ── LS-34: CORS ──────────────────────────────────────────────────────────────

def test_an_allowed_origin_is_echoed_exactly(client):
    r = client.get("/health", headers={"Origin": "https://ponder.example.test"})
    assert r.headers.get("access-control-allow-origin") == \
        "https://ponder.example.test"


def test_an_unlisted_origin_gets_no_grant(client):
    r = client.get("/health", headers={"Origin": "https://attacker.test"})
    assert "access-control-allow-origin" not in {k.lower() for k in r.headers}


def test_a_suffix_of_an_allowed_origin_is_not_allowed(client):
    """The case a regex allowlist gets wrong."""
    r = client.get("/health",
                   headers={"Origin": "https://ponder.example.test.attacker.test"})
    assert "access-control-allow-origin" not in {k.lower() for k in r.headers}


def test_the_wildcard_is_gone(client):
    r = client.get("/health", headers={"Origin": "https://ponder.example.test"})
    assert r.headers.get("access-control-allow-origin") != "*"


def test_production_refuses_to_guess_the_origin_list(monkeypatch):
    import backend.api.app as app_mod
    monkeypatch.setenv("PONDER_ENV", "production")
    monkeypatch.delenv("PONDER_ALLOWED_ORIGINS", raising=False)
    with pytest.raises(RuntimeError) as exc:
        app_mod.allowed_origins()
    assert "PONDER_ALLOWED_ORIGINS" in str(exc.value)


def test_a_policy_refusal_still_carries_cors_headers(client):
    """The ordering property.

    A 401 from the policy middleware must reach the browser as a 401. Without
    the CORS layer outside it, the response has no ``Access-Control-Allow-Origin``
    and the SPA sees an opaque failure, which is how an expired session gets
    reported as 'the server is down'.
    """
    r = client.get("/projects", headers={"Origin": "https://ponder.example.test"})
    assert r.status_code == 401
    assert r.headers.get("access-control-allow-origin") == \
        "https://ponder.example.test"


# ── LS-34: headers ───────────────────────────────────────────────────────────

def test_framing_is_refused(client):
    r = client.get("/health")
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
    assert r.headers["x-frame-options"] == "DENY"


def test_form_action_allows_the_orcid_host_and_nothing_else(client):
    csp = client.get("/health").headers["content-security-policy"]
    form = [p for p in csp.split(";") if p.strip().startswith("form-action")][0]
    assert "'self'" in form
    assert "https://orcid.org" in form
    assert "https://sandbox.orcid.org" in form
    assert "*" not in form


def test_auth_responses_are_never_cached(client):
    for path, method in (("/auth/mode", "GET"), ("/auth/me", "GET"),
                         ("/auth/login", "POST")):
        r = client.request(method, path, json={})
        assert r.headers.get("cache-control") == "no-store", path


def test_sniffing_and_referrer_are_closed(client):
    r = client.get("/health")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["referrer-policy"] == "no-referrer"


# ── LS-33: throttling ────────────────────────────────────────────────────────

def test_repeated_sign_in_attempts_are_refused(client):
    throttle.reset_for_tests()
    limit = throttle.LIMITS["login"][0]
    codes = [client.post("/auth/login",
                         json={"email": "root@example.test",
                               "password": "wrong"}).status_code
             for _ in range(limit + 3)]
    assert 429 in codes
    assert codes[0] == 401, "the first attempt must still be answered normally"


def test_the_refusal_does_not_say_whether_the_account_exists(client):
    """The property that makes a limiter safe to deploy on a login form."""
    throttle.reset_for_tests()
    limit = throttle.LIMITS["login"][0]
    real, invented = None, None
    for i in range(limit + 3):
        r = client.post("/auth/login",
                        json={"email": "root@example.test", "password": "no"})
        if r.status_code == 429:
            real = r
            break
    throttle.reset_for_tests()
    for i in range(limit + 3):
        r = client.post("/auth/login",
                        json={"email": "nobody@example.test", "password": "no"})
        if r.status_code == 429:
            invented = r
            break
    assert real is not None and invented is not None
    assert real.status_code == invented.status_code
    assert real.json() == invented.json()
    assert real.headers.get("retry-after") == invented.headers.get("retry-after")


def test_the_account_is_counted_as_well_as_the_address():
    """One address per attempt still spends the account's budget."""
    throttle.reset_for_tests()
    limit, _ = throttle.LIMITS["login"]
    allowed = [throttle.check("login", account="victim@example.test").allowed
               for _ in range(limit + 2)]
    assert allowed[:limit] == [True] * limit
    assert allowed[limit] is False


def test_the_address_is_counted_as_well_as_the_account():
    """One account per attempt still spends the address's budget."""
    throttle.reset_for_tests()

    class _Req:
        headers: dict = {}
        client = type("C", (), {"host": "198.51.100.7"})()

    limit, _ = throttle.LIMITS["login"]
    allowed = [throttle.check("login", request=_Req(),
                              account=f"u{i}@example.test").allowed
               for i in range(limit + 2)]
    assert allowed[limit] is False


def test_a_forwarded_header_is_ignored_unless_the_deployment_trusts_it(monkeypatch):
    """A header the client sets is not an identity."""
    class _Req:
        headers = {"x-forwarded-for": "203.0.113.9"}
        client = type("C", (), {"host": "10.0.0.1"})()

    monkeypatch.delenv("PONDER_TRUST_PROXY", raising=False)
    assert throttle.client_address(_Req()) == "10.0.0.1"
    monkeypatch.setenv("PONDER_TRUST_PROXY", "1")
    assert throttle.client_address(_Req()) == "203.0.113.9"


def test_the_counter_table_does_not_store_addresses_in_the_clear():
    throttle.reset_for_tests()
    throttle.check("login", account="private@example.test")
    stored = str(throttle._COUNTERS._hits.keys())
    assert "private@example.test" not in stored
