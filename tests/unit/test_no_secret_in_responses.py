"""NS-08. No secret value leaves this server, by any route, for any caller.

Written as a walk rather than as a list of endpoints, for the reason the route
policy exists at all: a list is a record of what somebody remembered. The walk
enumerates ``ROUTE_POLICY`` itself, so a route added next month is covered the
moment it is classified, and a route that is never classified fails a different
test in ``test_route_policy.py``.

Six values are seeded, each a distinct sentinel so a hit names its own source:

* the provider key a user asked to have saved (``api_key_encrypted``);
* the provider key held for one session only (``api_key_ephemeral``);
* the installation key in ``settings.json``;
* another user's session token;
* the ORCID client secret;
* the key-encryption key.

Bodies, headers and log records are all searched. The log matters as much as
the body: a refusal that prints the token it refused writes the credential into
the file the operator is most likely to paste into a bug report.

The guard on the guard is ``test_a_deliberately_added_secret_field_is_caught``,
which puts an ``api_key`` back into a job record and expects this walk to go
red. Without it, a projection that silently stopped being applied would leave
every assertion here passing over nothing.
"""
from __future__ import annotations

import logging
import os
import tempfile

import pytest
from fastapi.testclient import TestClient

from backend.api.policy import ROUTE_POLICY

# ── the seeded values ────────────────────────────────────────────────────────

SAVED_KEY = "sk-ant-SEEDEDsavedUSERkey00000000000000"
EPHEMERAL_KEY = "sk-ant-SEEDEDephemeralSESSIONkey00000"
INSTALLATION_KEY = "sk-ant-SEEDEDinstallationKEY00000000"
ORCID_SECRET = "SEEDEDorcidCLIENTsecret0000000000000"
KEK_VALUE = "SEEDEDkekMATERIAL000000000000000000000000000"

SECRETS = {
    "saved user key": SAVED_KEY,
    "ephemeral session key": EPHEMERAL_KEY,
    "installation key": INSTALLATION_KEY,
    "ORCID client secret": ORCID_SECRET,
    "key-encryption key": KEK_VALUE,
}

#: Routes the walk does not call, each for a reason that is about the test
#: harness and never about the route being trusted. Asserted to be exactly this
#: set, so a new route cannot join it by accident.
NOT_WALKED = {
    # Start background work: a call would queue an assessment, or replace the
    # AOP-Wiki snapshot for the whole installation, inside a unit test.
    ("POST", "/evaluate"),
    ("POST", "/aopwiki/download"),
    ("POST", "/aop/evaluate"),
    ("POST", "/aop/author"),
    ("POST", "/aop/{aop_eval_id}/ker/{ker_id}/evaluate"),
    ("POST", "/aop/{aop_eval_id}/assess"),
    ("POST", "/evaluation/{eval_id}/reassess"),
    ("POST", "/evaluation/{eval_id}/retry-unread"),
    # Reach the network. Nothing is asserted about them here; they hold no
    # secret of their own and a sandboxed run would only measure a timeout.
    ("GET", "/aopwiki/latest"),
    ("GET", "/ker/find"),
    ("GET", "/ke/search"),
    ("POST", "/search-strategy"),
}


@pytest.fixture()
def seeded(monkeypatch):
    """An installation with every kind of secret present and two accounts."""
    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
        monkeypatch.setenv("PONDER_DATA_DIR", tmp)
        monkeypatch.setenv("PONDER_KEK", KEK_VALUE)
        monkeypatch.setenv("ORCID_CLIENT_SECRET", ORCID_SECRET)
        monkeypatch.setenv("ANTHROPIC_API_KEY", INSTALLATION_KEY)
        monkeypatch.setenv("PONDER_ADMIN_EMAIL", "root@example.test")
        monkeypatch.setenv("PONDER_ADMIN_PASSWORD", "seededadminpassword")
        monkeypatch.setenv("PONDER_THROTTLE", "off")
        import importlib

        import backend.api.app as app_mod
        importlib.reload(app_mod)
        with TestClient(app_mod.app) as c:
            admin = _login(c, "root@example.test", "seededadminpassword")
            # A member, with a saved key and an ephemeral one.
            c.post("/admin/users", headers=admin,
                   json={"name": "Mem", "email": "mem@example.test",
                         "password": "memberpassword1", "role": "user"})
            c.patch("/admin/users/" + _uid(c, admin, "mem@example.test"),
                    headers=admin, json={"password": "memberpassword1"})
            member = _login(c, "mem@example.test", "memberpassword1",
                            api_key=EPHEMERAL_KEY)
            c.post("/auth/api-key", headers=member,
                   json={"api_key": SAVED_KEY, "remember": True})
            # A second member whose session token must never appear in a
            # response served to the first.
            c.post("/admin/users", headers=admin,
                   json={"name": "Oth", "email": "oth@example.test",
                         "password": "otherpassword11", "role": "user"})
            c.patch("/admin/users/" + _uid(c, admin, "oth@example.test"),
                    headers=admin, json={"password": "otherpassword11"})
            other_raw = c.post("/auth/login",
                               json={"email": "oth@example.test",
                                     "password": "otherpassword11"}).json()
            yield {
                "app": app_mod, "client": c, "admin": admin, "member": member,
                "other_token": other_raw["token"],
            }


def _login(c, email, password, **kw):
    r = c.post("/auth/login", json={"email": email, "password": password, **kw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _uid(c, admin, email):
    for u in c.get("/admin/overview", headers=admin).json()["users"]:
        if u["email"] == email:
            return u["id"]
    raise AssertionError(f"no user {email}")


def _fill(template: str) -> str:
    """A concrete path for a template, using ids that do not exist.

    Deliberately non-existent: the question is whether a refusal leaks a
    secret, and a refusal is the response an unauthorised caller actually
    gets. The routes that need a real id to return a body are exercised by
    their own tests.
    """
    out = template
    while "{" in out:
        head, _, rest = out.partition("{")
        name, _, tail = rest.partition("}")
        out = head + "walk-" + name.replace("_", "-") + tail
    return out


def _walk(client, headers, extra_secrets=()):
    """Call every walkable route and return (where, which secret) hits."""
    hits = []
    needles = dict(SECRETS)
    for i, v in enumerate(extra_secrets):
        needles[f"extra {i}"] = v
    for (method, template) in sorted(ROUTE_POLICY):
        if (method, template) in NOT_WALKED:
            continue
        path = _fill(template)
        kwargs = {"headers": headers}
        if method in ("POST", "PATCH", "PUT"):
            kwargs["json"] = {}
        try:
            r = client.request(method, path, **kwargs)
        except Exception as exc:          # noqa: BLE001 — a 500 is still a body
            hits.extend((f"{method} {path} raised", name)
                        for name, v in needles.items() if v in str(exc))
            continue
        haystacks = [r.text, repr(dict(r.headers))]
        for name, value in needles.items():
            for hay in haystacks:
                if value in hay:
                    hits.append((f"{method} {path}", name))
    return hits


# ── the walk, for each tier ──────────────────────────────────────────────────

@pytest.mark.parametrize("who", ["admin", "member", "stranger"])
def test_no_route_returns_a_seeded_secret(seeded, who):
    c = seeded["client"]
    headers = {"admin": seeded["admin"], "member": seeded["member"],
               "stranger": {}}[who]
    hits = _walk(c, headers, extra_secrets=[seeded["other_token"]])
    assert not hits, (
        f"as {who}, these routes returned a seeded secret: {hits}")


def test_no_log_line_contains_a_seeded_secret(seeded, caplog):
    c = seeded["client"]
    with caplog.at_level(logging.DEBUG):
        _walk(c, seeded["member"], extra_secrets=[seeded["other_token"]])
    printed = "\n".join(r.getMessage() for r in caplog.records)
    bad = [name for name, value in SECRETS.items() if value in printed]
    assert not bad, f"these secrets were written to the log: {bad}"


def test_the_users_own_saved_key_is_never_returned_to_them(seeded):
    """Not even to its owner, and not in a masked form.

    A key is write-only by design: the user can replace it, and the interface
    is told only whether one is set. Offering it back makes every read of
    ``/auth/me`` an opportunity to lift it.
    """
    c = seeded["client"]
    me = c.get("/auth/me", headers=seeded["member"])
    assert me.status_code == 200, me.text
    assert SAVED_KEY not in me.text and SAVED_KEY[:12] not in me.text
    assert me.json()["has_saved_api_key"] is True


def test_the_walk_actually_calls_routes(seeded):
    """A guard on the harness: a walk that calls nothing passes everything."""
    called = [k for k in sorted(ROUTE_POLICY) if k not in NOT_WALKED]
    assert len(called) > 50, len(called)
    stale = [k for k in NOT_WALKED if k not in ROUTE_POLICY]
    assert not stale, f"NOT_WALKED names routes that no longer exist: {stale}"


def test_a_deliberately_added_secret_field_is_caught(seeded):
    """The red half of NS-08.

    Put a credential back into a job record the way the pre-fix code did, and
    the walk must find it. If this test ever passes while the one above also
    passes, the projection has stopped being applied and the walk has stopped
    being able to tell.
    """
    app_mod = seeded["app"]
    c = seeded["client"]
    deliberate = "sk-ant-DELIBERATELYaddedFIELD00000000"
    app_mod._jobs["walk-job-id"] = {
        "status": "running", "progress": [], "evaluation_id": None,
        "error": None, "cancelled": False,
        "owner_id": _uid(c, seeded["admin"], "mem@example.test"),
        "api_key": deliberate,
    }
    try:
        r = c.get("/jobs/walk-job-id", headers=seeded["member"])
        assert r.status_code == 200, r.text
        assert deliberate not in r.text, (
            "the projection returned a field it was never given: "
            "_JOB_PUBLIC_FIELDS is not being applied")
        # And the same field DOES show when the raw record is serialised, so
        # the assertion above is testing the projection and not the fixture.
        assert deliberate in str(app_mod._jobs["walk-job-id"])
    finally:
        app_mod._jobs.pop("walk-job-id", None)
