"""NS-01, NS-04 and NS-05. Who is admitted, who decides, and what is recorded.

The question Ponder did not previously ask is whether an account that EXISTS is
an account that may ACT. Once sign-in can create an account — which ORCID makes
possible without an administrator doing anything — the two stop being the same
question, and every route classified "any signed-in user" becomes reachable by
anyone who can authenticate anywhere.

Three acceptance tests, each stated as the plan states it:

* a walk of every route as a pending user, refused everywhere outside a
  four-route allowlist;
* a route classified ``signed_in`` without being placed in that allowlist fails
  a test, so the next person to write "this one just needs a session" is told;
* every administrative mutation writes one audit row with before and after, a
  failing PATCH changes nothing, the last administrator cannot be removed, and
  the trail has no route that edits it.
"""
from __future__ import annotations

import os
import tempfile

import pytest
from fastapi.testclient import TestClient

from backend.api.policy import PENDING_ALLOWLIST, ROUTE_POLICY
from backend.store import accounts as acc


@pytest.fixture()
def world(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
        monkeypatch.setenv("PONDER_DATA_DIR", tmp)
        monkeypatch.setenv("PONDER_ADMIN_EMAIL", "root@example.test")
        monkeypatch.setenv("PONDER_ADMIN_PASSWORD", "seededadminpassword")
        monkeypatch.setenv("PONDER_THROTTLE", "off")
        import importlib

        import backend.api.app as app_mod
        importlib.reload(app_mod)
        with TestClient(app_mod.app) as c:
            admin = _login(c, "root@example.test", "seededadminpassword")
            c.post("/admin/users", headers=admin,
                   json={"name": "Pend", "email": "pend@example.test",
                         "password": "pendingpassword1", "role": "user"})
            uid = _uid(c, admin, "pend@example.test")
            c.patch(f"/admin/users/{uid}", headers=admin,
                    json={"password": "pendingpassword1"})
            pending_headers = _login(c, "pend@example.test", "pendingpassword1")
            # Demote to pending AFTER signing in, so the walk below exercises a
            # live session belonging to an unapproved account — which is the
            # state an ORCID sign-in produces.
            app_mod._store.conn.execute(
                "UPDATE users SET role=? WHERE id=?", [acc.PENDING, uid])
            yield {"app": app_mod, "c": c, "admin": admin, "uid": uid,
                   "pending": pending_headers}


def _login(c, email, password, **kw):
    r = c.post("/auth/login", json={"email": email, "password": password, **kw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _uid(c, admin, email):
    for u in c.get("/admin/overview", headers=admin).json()["users"]:
        if u["email"] == email:
            return u["id"]
    raise AssertionError(email)


def _fill(template: str) -> str:
    out = template
    while "{" in out:
        head, _, rest = out.partition("{")
        name, _, tail = rest.partition("}")
        out = head + "probe-" + name.replace("_", "-") + tail
    return out


#: Routes the walk does not call, because calling them starts background work
#: or reaches the network. Each is still covered by the allowlist assertion
#: below, which is a property of the TABLE and needs no request.
NOT_WALKED = {
    ("POST", "/evaluate"), ("POST", "/aopwiki/download"),
    ("POST", "/aop/evaluate"), ("POST", "/aop/author"),
    ("POST", "/aop/{aop_eval_id}/ker/{ker_id}/evaluate"),
    ("POST", "/aop/{aop_eval_id}/assess"),
    ("POST", "/evaluation/{eval_id}/reassess"),
    ("POST", "/evaluation/{eval_id}/retry-unread"),
    ("GET", "/aopwiki/latest"), ("GET", "/ker/find"), ("GET", "/ke/search"),
    ("POST", "/search-strategy"),
}


# ── NS-01 ────────────────────────────────────────────────────────────────────

def test_a_pending_account_is_refused_everywhere_outside_the_allowlist(world):
    c = world["c"]
    reached = []
    for (method, template), capability in sorted(ROUTE_POLICY.items()):
        if (method, template) in NOT_WALKED or capability == "public":
            continue
        if (method, template) in PENDING_ALLOWLIST:
            continue
        kwargs = {"headers": world["pending"]}
        if method in ("POST", "PATCH", "PUT"):
            kwargs["json"] = {}
        r = c.request(method, _fill(template), **kwargs)
        if r.status_code not in (403, 404):
            reached.append((method, template, r.status_code))
    assert not reached, (
        "a pending account was not refused on these routes: " + str(reached))


def test_the_refusal_on_a_route_naming_no_resource_is_403_and_says_why(world):
    r = world["c"].get("/projects", headers=world["pending"])
    assert r.status_code == 403
    assert "approve" in r.json()["detail"].lower()


def test_the_refusal_on_a_route_naming_a_resource_is_404(world):
    """A 403 on an id confirms the id. The pending tier must not become the
    existence oracle the rest of the API is careful not to be."""
    r = world["c"].get("/evaluation/probe-eval-id", headers=world["pending"])
    assert r.status_code == 404


def test_the_allowlist_is_reachable(world):
    c = world["c"]
    assert c.get("/auth/me", headers=world["pending"]).status_code == 200
    status = c.get("/auth/pending-status", headers=world["pending"])
    assert status.status_code == 200
    assert status.json()["status"] == acc.PENDING
    assert status.json()["approved"] is False


def test_a_pending_account_sees_only_its_own_status_and_orcid(world):
    """Owner decision. Not the model list, not its memberships, not the
    installation's settings — it has not been admitted to any of them."""
    body = world["c"].get("/auth/me", headers=world["pending"]).json()
    assert set(body) <= {"id", "name", "role", "status", "orcid",
                         "created_at", "note"}
    assert "email" not in body and "has_saved_api_key" not in body


def test_adding_a_route_as_signed_in_without_placing_it_in_a_tier_fails(world):
    """The plan's second clause, enforced on the TABLE.

    ``signed_in`` now means "including an account nobody has approved". There
    are four such routes and they are named; anything else written as
    ``signed_in`` because it "just needs a session" fails here rather than
    admitting an unapproved account quietly.
    """
    loose = {k for k, v in ROUTE_POLICY.items() if v == "signed_in"}
    assert loose == set(PENDING_ALLOWLIST), (
        "these routes are open to an unapproved account without being in "
        f"PENDING_ALLOWLIST: {sorted(loose - set(PENDING_ALLOWLIST))}; "
        f"and these are listed but not classified signed_in: "
        f"{sorted(set(PENDING_ALLOWLIST) - loose)}")


def test_an_approved_account_reaches_what_a_pending_one_cannot(world):
    """The tier has to be a tier, not a universal refusal."""
    c = world["c"]
    assert c.get("/projects", headers=world["pending"]).status_code == 403
    c.post(f"/admin/users/{world['uid']}/approve", headers=world["admin"])
    assert c.get("/projects", headers=world["pending"]).status_code == 200


def test_a_rejected_account_can_still_log_out(world):
    c = world["c"]
    c.post(f"/admin/users/{world['uid']}/reject", headers=world["admin"])
    # Rejection ends its sessions, so sign in again is impossible; the point
    # here is that the route is not refused on tier grounds.
    assert c.post("/auth/logout", headers=world["pending"]).status_code in (
        200, 401)


# ── NS-04 ────────────────────────────────────────────────────────────────────

def _audit(c, admin, **params):
    return c.get("/admin/audit", headers=admin, params=params).json()["entries"]


def test_each_mutation_writes_one_row_with_before_and_after(world):
    c, admin, uid = world["c"], world["admin"], world["uid"]
    assert c.patch(f"/admin/users/{uid}", headers=admin,
                   json={"name": "Renamed"}).status_code == 200
    rows = [r for r in _audit(c, admin, subject_id=uid)
            if r["field"] == "name"]
    assert len(rows) == 1, rows
    assert rows[0]["before"] == "Pend" and rows[0]["after"] == "Renamed"
    assert rows[0]["actor_email"] == "root@example.test"
    assert rows[0]["action"] == "user.profile"


def test_a_password_change_is_recorded_without_the_password(world):
    c, admin, uid = world["c"], world["admin"], world["uid"]
    c.patch(f"/admin/users/{uid}", headers=admin,
            json={"password": "a-brand-new-password"})
    rows = [r for r in _audit(c, admin, subject_id=uid)
            if r["action"] == "user.password"]
    assert rows, "a password reset wrote no audit row"
    body = str(rows)
    assert "a-brand-new-password" not in body
    assert rows[0]["after"] == "changed"


def test_a_failing_patch_leaves_the_user_unchanged(world):
    """One transaction. The old handler applied fields as it went, so a request
    that set a role and then failed on the email left the role changed."""
    c, admin, uid = world["c"], world["admin"], world["uid"]
    before = c.get("/admin/overview", headers=admin).json()
    before_user = [u for u in before["users"] if u["id"] == uid][0]
    r = c.patch(f"/admin/users/{uid}", headers=admin,
                json={"name": "Half Applied", "email": "root@example.test"})
    assert r.status_code == 400, r.text
    after = c.get("/admin/overview", headers=admin).json()
    after_user = [u for u in after["users"] if u["id"] == uid][0]
    assert after_user == before_user, "a refused PATCH changed something"
    assert not [x for x in _audit(c, admin, subject_id=uid)
                if x["after"] == "Half Applied"]


def test_demoting_the_last_administrator_is_refused(world):
    """The old guard refused only your OWN demotion, which stopped nothing:
    two administrators could demote each other in either order."""
    c, admin = world["c"], world["admin"]
    root = _uid(c, admin, "root@example.test")
    # A second administrator, so the first can be demoted by someone.
    c.post("/admin/users", headers=admin,
           json={"name": "Two", "email": "two@example.test",
                 "password": "secondadminpass1", "role": "admin"})
    second_id = _uid(c, admin, "two@example.test")
    c.patch(f"/admin/users/{second_id}", headers=admin,
            json={"password": "secondadminpass1"})
    second = _login(c, "two@example.test", "secondadminpass1")
    # The second demotes the first: allowed, two remain minus one.
    assert c.patch(f"/admin/users/{root}", headers=second,
                   json={"role": "user"}).status_code == 200
    # Now the second is the last one, and nobody can demote it.
    r = c.patch(f"/admin/users/{second_id}", headers=second,
                json={"role": "user"})
    assert r.status_code == 400
    assert "last" in r.json()["detail"].lower() or "own" in \
        r.json()["detail"].lower()


def test_disabling_the_last_administrator_is_refused(world):
    c, admin = world["c"], world["admin"]
    root = _uid(c, admin, "root@example.test")
    c.post("/admin/users", headers=admin,
           json={"name": "Two", "email": "two@example.test",
                 "password": "secondadminpass1", "role": "admin"})
    second_id = _uid(c, admin, "two@example.test")
    assert c.patch(f"/admin/users/{second_id}", headers=admin,
                   json={"disabled": True}).status_code == 200
    r = c.patch(f"/admin/users/{root}", headers=admin,
                json={"disabled": True})
    assert r.status_code == 400
    assert "last" in r.json()["detail"].lower() or "own" in \
        r.json()["detail"].lower()


def test_the_audit_table_has_no_update_or_delete_route(world):
    """A trail an administrator can edit records what they were willing to
    leave behind, which is not an audit trail."""
    from backend.api.policy import iter_routes
    paths = [(m, p) for m, p, _ in iter_routes(world["app"].app)
             if "/audit" in p]
    assert ("GET", "/admin/audit") in paths
    assert not [x for x in paths if x[0] in ("PATCH", "PUT", "DELETE", "POST")]


def test_approval_and_rejection_are_both_recorded(world):
    c, admin, uid = world["c"], world["admin"], world["uid"]
    c.post(f"/admin/users/{uid}/approve", headers=admin)
    c.post(f"/admin/users/{uid}/reject", headers=admin)
    actions = [r["action"] for r in _audit(c, admin, subject_id=uid)]
    assert "user.approve" in actions and "user.reject" in actions


def test_rejection_revokes_every_membership_and_session(world):
    """NS-05's last clause: a revoked member loses access immediately, even
    with an existing session."""
    c, admin, app_mod = world["c"], world["admin"], world["app"]
    uid = world["uid"]
    c.post(f"/admin/users/{uid}/approve", headers=admin)
    pid = c.post("/admin/projects", headers=admin,
                 json={"name": "Shared", "owner_id":
                       _uid(c, admin, "root@example.test")}).json()["id"]
    c.post(f"/admin/projects/{pid}/members", headers=admin,
           json={"user_id": uid, "rights": acc.FULL})
    live = _login(c, "pend@example.test", "pendingpassword1")
    assert c.get(f"/projects/{pid}/members", headers=live).status_code == 200

    c.post(f"/admin/users/{uid}/reject", headers=admin)
    # Same token, same endpoint, immediately.
    assert c.get(f"/projects/{pid}/members", headers=live).status_code == 401
    assert app_mod._store.rights_for(uid, pid) is None


def test_disabling_an_account_also_revokes_its_memberships(world):
    c, admin, app_mod = world["c"], world["admin"], world["app"]
    uid = world["uid"]
    c.post(f"/admin/users/{uid}/approve", headers=admin)
    pid = c.post("/admin/projects", headers=admin,
                 json={"name": "P2", "owner_id":
                       _uid(c, admin, "root@example.test")}).json()["id"]
    c.post(f"/admin/projects/{pid}/members", headers=admin,
           json={"user_id": uid, "rights": acc.READ_ONLY})
    c.patch(f"/admin/users/{uid}", headers=admin, json={"disabled": True})
    assert app_mod._store.rights_for(uid, pid) is None
    revocations = [r for r in _audit(c, admin)
                   if r["action"] == "membership.revoke"]
    assert revocations and revocations[0]["before"] == acc.READ_ONLY
