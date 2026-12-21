"""Every route is classified, and the classification is enforced on the server.

The failure mode this guards against is omission, not error. A route added next
month without a guard is open, and nothing complains — so the check is an
enumeration of what the app actually registered, never a list of endpoints
someone remembered to add.
"""
from __future__ import annotations

import os
import tempfile

import pytest
from fastapi.testclient import TestClient

from backend.api.policy import ROUTE_POLICY, is_exempt, policy_for
from backend.store import accounts as acc


def iter_api_routes(app):
    """Every (method, path) the app serves. Delegates to the one implementation
    the middleware also uses, so the audit cannot drift from the enforcement."""
    from backend.api.policy import iter_routes
    return [(m, p) for m, p, _ in iter_routes(app)]


@pytest.fixture()
def app_and_client(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
        monkeypatch.setenv("PONDER_DATA_DIR", tmp)
        import importlib

        import backend.api.app as app_mod
        importlib.reload(app_mod)
        with TestClient(app_mod.app) as c:
            yield app_mod.app, c


def test_the_enumeration_actually_finds_the_included_routes(app_and_client):
    """A guard on the guard: if this ever returns a flat list again, every
    other test here becomes vacuous."""
    app, _ = app_and_client
    found = iter_api_routes(app)
    assert ("POST", "/auth/login") in found, (
        "the auth router's routes were not enumerated, so the audit below "
        "would pass while checking nothing")
    assert len(found) > 40


def test_every_registered_route_is_classified(app_and_client):
    """Default-deny only works if nothing is missing from the table."""
    app, _ = app_and_client
    unclassified = [
        (m, p) for m, p in iter_api_routes(app)
        if not is_exempt(p) and policy_for(m, p) is None
    ]
    assert not unclassified, (
        "These routes have no ROUTE_POLICY entry and are refused by default. "
        f"Classify them: {unclassified}")


def test_the_table_has_no_entries_for_routes_that_no_longer_exist(app_and_client):
    """A stale entry is a rule nobody enforces, and it hides a renamed route."""
    app, _ = app_and_client
    registered = set(iter_api_routes(app))
    stale = [k for k in ROUTE_POLICY if k not in registered]
    assert not stale, f"ROUTE_POLICY names routes the app does not serve: {stale}"


def test_the_docs_page_is_not_swallowed_by_the_docs_exemption():
    """'/docs' as a loose prefix also exempted '/docs-page', a real route."""
    assert is_exempt("/docs")
    assert not is_exempt("/docs-page")


def test_no_mutating_route_is_merely_signed_in_when_it_touches_an_assessment():
    """A route addressing an evaluation must be project-scoped, not just
    authenticated: 'any logged-in user' over someone else's assessment is the
    same hole as no auth at all."""
    offenders = [
        (m, p) for (m, p), cap in ROUTE_POLICY.items()
        if "{eval_id}" in p and cap in ("public", "signed_in")
    ]
    assert not offenders, offenders


def test_unauthenticated_requests_are_refused_on_a_protected_route(app_and_client):
    _, c = app_and_client
    assert c.get("/evaluations").status_code == 401
    assert c.get("/evaluation/does-not-exist").status_code == 401


def test_public_routes_stay_reachable_without_a_session(app_and_client):
    _, c = app_and_client
    assert c.get("/health").status_code == 200


@pytest.mark.parametrize("capability,expected", [
    ("read", {acc.FULL, acc.CURATOR, acc.READ_ONLY}),
    # Cumulative, per the owner's decision of 2026-10-26: every member reads
    # the assessment AND its reports; a curator adds validation; full access
    # adds authoring and project administration. The earlier model had a
    # curator unable to export — that crossed pair is gone.
    ("export", {acc.FULL, acc.CURATOR, acc.READ_ONLY}),
    ("validate", {acc.FULL, acc.CURATOR}),
    ("assess", {acc.FULL}),
    ("administer", {acc.FULL}),
])
def test_the_default_capability_table_matches_the_stated_roles(capability, expected):
    """The DEFAULTS. An administrator can edit the matrix in the console, and
    what is stored there is what the middleware enforces."""
    assert set(acc.DEFAULT_CAN[capability]) == expected


# ── the refusals, exercised against real endpoints ───────────────────────────

def _seed(app, c):
    """An admin, a project, and one user at each rights level."""
    import backend.api.app as app_mod
    store = app_mod._store
    admin = store.get_user_by_email("admin@ponder.test")
    pr = store.create_project(name="P", owner_id=admin["id"])
    tokens = {}
    for rights in (acc.FULL, acc.CURATOR, acc.READ_ONLY):
        u = store.create_user(name=rights, email=f"{rights}@x.org",
                              password="longenough1")
        store.set_membership(project_id=pr["id"], user_id=u["id"],
                             rights=rights, granted_by=admin["id"])
        r = c.post("/auth/login",
                   json={"email": f"{rights}@x.org", "password": "longenough1"})
        tokens[rights] = {"Authorization": f"Bearer {r.json()['token']}"}
    # A user with no membership at all.
    store.create_user(name="out", email="out@x.org", password="longenough1")
    r = c.post("/auth/login", json={"email": "out@x.org", "password": "longenough1"})
    tokens["outsider"] = {"Authorization": f"Bearer {r.json()['token']}"}
    # One real (if minimal) evaluation. A stub payload would make the handlers
    # raise on deserialisation and every assertion below would fail for a
    # reason that has nothing to do with the guard being tested.
    from backend.models import EvaluationRecord
    from backend.models.xsd_types import KERStructure, KeyEventStructure

    def _ke(i):
        return KeyEventStructure(id=i, title=f"KE {i}", short_name=i,
                                 description="")
    rec = EvaluationRecord(
        id="e1", ker_id="302", version=1, aop_wiki_snapshot_version="s",
        ker_structure=KERStructure(id="302", upstream_ke_id="up",
                                   downstream_ke_id="dn"),
        upstream_ke=_ke("up"), downstream_ke=_ke("dn"),
    )
    store.conn.execute(
        "INSERT INTO evaluations (id,ker_id,version,snapshot_ver,is_canonical,"
        "payload,created_at,project_id) VALUES ('e1','302',1,'s',FALSE,?,now(),?)",
        [rec.model_dump_json(), pr["id"]])
    # Visibility is decided by evaluation_projects, not by the column above:
    # an assessment can be shared into several projects. A fixture that sets
    # only the column is invisible to everyone, including its owner.
    store.conn.execute(
        "INSERT INTO evaluation_projects (evaluation_id,project_id,added_at,"
        "added_by) VALUES ('e1',?,now(),NULL)", [pr["id"]])
    return pr, tokens


#: What a refusal by the guard looks like. The handler may still fail for its
#: own reasons — the stub record below is not a valid EvaluationRecord — and
#: this file is about the guard, so it asserts the request got PAST it.
_REFUSED = (401, 403, 404)


@pytest.mark.parametrize("rights", [acc.FULL, acc.CURATOR, acc.READ_ONLY])
def test_every_member_may_open_the_assessment(app_and_client, rights):
    app, c = app_and_client
    _, tok = _seed(app, c)
    assert c.get("/evaluation/e1", headers=tok[rights]).status_code == 200


def test_a_curator_may_validate_but_not_reassess(app_and_client):
    """The whole point of the role: review the evidence, never rewrite the
    assessment that rests on it."""
    app, c = app_and_client
    _, tok = _seed(app, c)
    h = tok[acc.CURATOR]
    # refused for rights, not for any other reason
    assert c.post("/evaluation/e1/reassess", headers=h).status_code == 403
    assert "full access" in c.post("/evaluation/e1/reassess", headers=h).json()["detail"].lower()
    # validate passes the guard; the handler is free to reject the statement id
    assert c.post("/evaluation/e1/validate", headers=h,
                  json={"statement_id": "nope", "action": "accepted"}
                  ).status_code not in (401, 403)


def test_a_curator_may_read_the_reports_too(app_and_client):
    """Reversed on 2026-10-26 at the owner's instruction.

    The rights model is cumulative: reading what the assessment says is part
    of judging the evidence under it, so a curator holds everything a
    read-only member holds and adds validation. The previous rule — curator
    may validate but not export — is gone.
    """
    app, c = app_and_client
    _, tok = _seed(app, c)
    for path in ("/evaluation/e1/report", "/evaluation/e1/xml",
                 "/evaluation/e1/session-log", "/evaluation/e1/prompts"):
        assert c.get(path, headers=tok[acc.CURATOR]).status_code != 403, path


NEW_EXPORT_ROUTES = [
    ("GET", "/evaluation/{eval_id}/report.pdf"),
    ("GET", "/evaluation/{eval_id}/export.zip"),
    ("GET", "/ke-eval/{eval_id}/report.html"),
    ("GET", "/ke-eval/{eval_id}/report.pdf"),
    ("GET", "/ke-eval/{eval_id}/export.zip"),
    ("GET", "/aop/{aop_eval_id}/report.html"),
    ("GET", "/aop/{aop_eval_id}/report.pdf"),
    ("GET", "/aop/{aop_eval_id}/export.zip"),
]


def test_the_workspace_export_routes_need_the_export_right(app_and_client):
    """Report, PDF and ZIP carry the whole report, so they sit with the other
    export routes, and the retired submission-proposal routes are gone."""
    app, _ = app_and_client
    served = set(iter_api_routes(app))
    for route in NEW_EXPORT_ROUTES:
        assert route in served, route
        assert policy_for(*route) == "export", route
    assert ("GET", "/evaluation/{eval_id}/report.html") in served
    for gone in ("/evaluation/{eval_id}/aopwiki.html", "/evaluation/{eval_id}/aopwiki.zip",
                 "/ke-eval/{eval_id}/proposal.zip", "/aop/{aop_eval_id}/aopwiki.zip"):
        assert ("GET", gone) not in served, gone


def test_a_read_only_user_may_download_the_workspace_zip_and_a_stranger_may_not(app_and_client):
    app, c = app_and_client
    _, tok = _seed(app, c)
    for path in ("/evaluation/e1/export.zip", "/evaluation/e1/report.pdf"):
        assert c.get(path, headers=tok[acc.READ_ONLY]).status_code in (200, 501), path
        assert c.get(path, headers=tok["outsider"]).status_code == 404, path


def test_a_read_only_user_may_look_and_export_but_not_touch(app_and_client):
    app, c = app_and_client
    _, tok = _seed(app, c)
    h = tok[acc.READ_ONLY]
    assert c.post("/evaluation/e1/validate", headers=h,
                  json={"statement_id": "x", "action": "accepted"}).status_code == 403
    assert c.post("/evaluation/e1/reassess", headers=h).status_code == 403


def test_a_read_only_member_may_open_but_not_change(app_and_client):
    """Review and Visualise became one "Open" (owner, 2026-12-21). Opening
    needs only ``read``; nothing a reader may DO inside was widened."""
    app, c = app_and_client
    pr, tok = _seed(app, c)
    h = tok[acc.READ_ONLY]
    assert c.get("/evaluation/e1", headers=h).status_code == 200
    assert c.get("/evaluation/e1/statements", headers=h).status_code == 200
    # The rest of what "Open" loads needs the same ``read`` the two calls above
    # just proved a read-only member holds.
    for path in ("/evaluation/{eval_id}/anchors", "/ke-eval/{eval_id}",
                 "/aop/{aop_eval_id}"):
        assert policy_for("GET", path) == "read", path
    ker = c.get(f"/projects/{pr['id']}/summary", headers=h).json()["kers"][0]
    assert "open" in ker["actions"]
    assert c.post("/evaluation/e1/validate", headers=h,
                  json={"statement_id": "x", "action": "accepted"}).status_code == 403
    assert c.post("/evaluation/e1/reassess", headers=h).status_code == 403
    assert c.post("/evaluation/e1/override", headers=h,
                  json={"consideration_key": "overall", "rating": "High",
                        "justification": "x"}).status_code == 403
    assert c.post(f"/projects/{pr['id']}/items/ker/302/notes", headers=h,
                  json={"text": "a note"}).status_code == 403


def test_a_non_member_is_told_the_assessment_does_not_exist(app_and_client):
    """404, not 403. Telling a stranger an id exists but is not theirs turns
    the API into an existence oracle."""
    app, c = app_and_client
    _, tok = _seed(app, c)
    r = c.get("/evaluation/e1", headers=tok["outsider"])
    assert r.status_code == 404


def test_only_an_admin_may_change_installation_settings(app_and_client):
    app, c = app_and_client
    _, tok = _seed(app, c)
    assert c.post("/settings", headers=tok[acc.FULL], json={}).status_code == 403
    assert c.post("/statements/backfill-ids",
                  headers=tok[acc.FULL]).status_code == 403


# ── read scoping ─────────────────────────────────────────────────────────────

def test_a_listing_shows_only_the_callers_own_projects(app_and_client):
    """The quiet failure. A missing guard returns a 403 somebody notices; an
    unscoped list silently shows one user another's assessments."""
    app, c = app_and_client
    _, tok = _seed(app, c)
    assert any(e["id"] == "e1"
               for e in c.get("/evaluations", headers=tok[acc.FULL]).json())
    assert c.get("/evaluations", headers=tok["outsider"]).json() == []
    assert c.get("/evaluations/302", headers=tok["outsider"]).json() == []
    assert c.get("/evaluations/302", headers=tok[acc.CURATOR]).json()


def test_an_admin_sees_every_project(app_and_client):
    app, c = app_and_client
    _seed(app, c)
    r = c.post("/auth/login",
               json={"email": "admin@ponder.test", "password": "ponder-test-admin-pw"})
    h = {"Authorization": f"Bearer {r.json()['token']}"}
    assert any(e["id"] == "e1" for e in c.get("/evaluations", headers=h).json())
