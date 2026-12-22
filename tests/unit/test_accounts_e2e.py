"""The accounts feature walked end to end, the way a person would use it.

The unit tests next door check each rule in isolation. This file checks that
the rules compose: that an invited curator can do the one thing curators are
for and is refused the three they are not, that a read-only account cannot
write, that a stranger cannot see a project exists, and that one user's runs
are charged to their own key rather than the administrator's.

Everything here goes through HTTP. A check that calls the store directly
would pass while the route above it was open.
"""
from __future__ import annotations

import os
import tempfile

import pytest
from fastapi.testclient import TestClient

from backend.api.caller_key import effective_api_key
from backend.store import accounts as acc


@pytest.fixture()
def client(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
        monkeypatch.setenv("PONDER_DATA_DIR", tmp)
        monkeypatch.setenv("PONDER_AUTH", "on")
        import importlib

        import backend.api.app as app_mod
        importlib.reload(app_mod)
        with TestClient(app_mod.app) as c:
            c.store = app_mod._store        # type: ignore[attr-defined]
            yield c


def _login(c, email, password):
    r = c.post("/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _admin(c):
    return _login(c, "admin@ponder.test", "ponder-test-admin-pw")


def _make_user(c, admin, email, name, rights=None, project_id=None):
    r = c.post("/admin/users", headers=admin, json={
        "name": name, "email": email, "password": "longenough1",
        "affiliation": "ULiège"})
    assert r.status_code == 200, r.text
    uid = r.json()["id"]
    if rights and project_id:
        g = c.post(f"/admin/projects/{project_id}/members", headers=admin,
                   json={"user_id": uid, "rights": rights})
        assert g.status_code == 200, g.text
    # The admin set the password, so it must be changed before anything else.
    h = _login(c, email, "longenough1")
    c.post("/auth/password", headers=h,
           json={"current_password": "longenough1", "new_password": "theirown123"})
    return uid, _login(c, email, "theirown123")


def _a_project(c, admin, name="Thyroid AOPs"):
    r = c.post("/admin/projects", headers=admin, json={"name": name})
    assert r.status_code == 200, r.text
    return r.json()["id"]


_SEQ = {"n": 0}


def _an_evaluation(c, project_id, eval_id="e-ker-302"):
    """A stored assessment in one project.

    The payload is a VALID EvaluationRecord, minimal but complete. A skeleton
    row looks like it would do — the access rules only read project_id — but
    the handler parses the payload before any of them are reached, so a
    half-built record turns every expected 403 into a 500 and the test passes
    or fails for the wrong reason.
    """
    from datetime import datetime, timezone

    from backend.models.evaluation import EvaluationRecord
    from backend.models.xsd_types import KERStructure, KeyEventStructure

    def _ke(n):
        return KeyEventStructure(id=f"ke-{n}", title=f"Key event {n}",
                                 short_name=f"KE{n}", description="—")

    # (ker_id, version) is unique, so each fixture row gets its own version.
    _SEQ["n"] += 1
    version = _SEQ["n"]
    record = EvaluationRecord(
        id=eval_id, ker_id="302", version=version, aop_wiki_snapshot_version="test",
        ker_structure=KERStructure(id="302", upstream_ke_id="ke-up",
                                   downstream_ke_id="ke-dn"),
        upstream_ke=_ke("up"), downstream_ke=_ke("dn"),
    )
    c.store.conn.execute(
        "INSERT INTO evaluations (id,ker_id,version,snapshot_ver,is_canonical,"
        "payload,created_at,project_id) VALUES (?,?,?,?,?,?,?,?)",
        [eval_id, "302", version, "test", True, record.model_dump_json(),
         datetime.now(timezone.utc), project_id])
    # The join table is what decides who may see it; the column records only
    # where the run started.
    c.store.conn.execute(
        "INSERT INTO evaluation_projects (evaluation_id,project_id,added_at,"
        "added_by) VALUES (?,?,?,NULL)",
        [eval_id, project_id, datetime.now(timezone.utc)])
    return eval_id


# ── the curator, who is the reason the rights model exists ───────────────────

def test_a_curator_may_review_evidence_but_not_author_it(client):
    admin = _admin(client)
    pid = _a_project(client, admin)
    _uid, curator = _make_user(client, admin, "cur@x.org", "Cura",
                               rights=acc.CURATOR, project_id=pid)
    eid = _an_evaluation(client, pid)

    # Sees the assessment and its evidence.
    assert client.get(f"/evaluation/{eid}", headers=curator).status_code != 403
    assert client.get(f"/evaluation/{eid}/statements",
                      headers=curator).status_code != 403

    # Re-assessment rewrites every rating, so it is refused — with a reason
    # that says why rather than a bare 403.
    r = client.post(f"/evaluation/{eid}/reassess", headers=curator)
    assert r.status_code == 403
    assert "full access" in r.json()["detail"].lower()

    # So is overriding a rating.
    assert client.post(f"/evaluation/{eid}/override", headers=curator,
                       json={}).status_code == 403
    # The reports are NOT refused: the model is cumulative, so a curator holds
    # everything a read-only member holds and adds validation on top.
    assert client.get(f"/evaluation/{eid}/report", headers=curator).status_code != 403


def test_a_read_only_account_can_read_and_export_but_not_write(client):
    admin = _admin(client)
    pid = _a_project(client, admin)
    _uid, reader = _make_user(client, admin, "ro@x.org", "Reed",
                              rights=acc.READ_ONLY, project_id=pid)
    eid = _an_evaluation(client, pid)

    assert client.get(f"/evaluation/{eid}", headers=reader).status_code != 403
    assert client.get(f"/evaluation/{eid}/report", headers=reader).status_code != 403
    # Validation is a write. A reader who could accept evidence would be
    # changing the assessment, which is the whole distinction.
    assert client.post(f"/evaluation/{eid}/validate", headers=reader,
                       json={}).status_code == 403
    assert client.post(f"/evaluation/{eid}/reassess",
                       headers=reader).status_code == 403


# ── the stranger ─────────────────────────────────────────────────────────────

def test_a_non_member_cannot_tell_whether_an_assessment_exists(client):
    """404, not 403. A 403 on a real id and a 404 on a made-up one together
    let anyone enumerate which assessments exist by guessing."""
    admin = _admin(client)
    pid = _a_project(client, admin)
    eid = _an_evaluation(client, pid)
    _uid, stranger = _make_user(client, admin, "out@x.org", "Outsider")

    real = client.get(f"/evaluation/{eid}", headers=stranger)
    invented = client.get("/evaluation/e-does-not-exist", headers=stranger)
    assert real.status_code == 404
    assert invented.status_code == 404


def test_listings_show_only_the_caller_s_own_projects(client):
    admin = _admin(client)
    mine = _a_project(client, admin, "Mine")
    theirs = _a_project(client, admin, "Theirs")
    _an_evaluation(client, mine, "e-mine")
    _an_evaluation(client, theirs, "e-theirs")
    _uid, user = _make_user(client, admin, "one@x.org", "One",
                            rights=acc.FULL, project_id=mine)

    ids = {e["id"] for e in client.get("/evaluations", headers=user).json()}
    assert "e-mine" in ids
    assert "e-theirs" not in ids

    names = {p["name"] for p in client.get("/projects", headers=user).json()["projects"]}
    assert names == {"Mine"}


# ── keys ─────────────────────────────────────────────────────────────────────

def test_a_user_s_runs_are_charged_to_their_own_key(client):
    """The session key wins over a saved one, and both over the installation."""
    admin = _admin(client)
    _uid, user = _make_user(client, admin, "k@x.org", "Kay")

    # Saved key: persists across sessions.
    client.post("/auth/api-key", headers=user,
                json={"api_key": "sk-saved", "remember": True})
    token = user["Authorization"].split()[1]
    uid = client.store.get_user_by_email("k@x.org")["id"]
    assert effective_api_key(client.store, uid, token) == "sk-saved"

    # Session key: typed for this session, not persisted, and it takes
    # precedence — it is the more recent statement of intent.
    client.post("/auth/api-key", headers=user,
                json={"api_key": "sk-session", "remember": False})
    assert effective_api_key(client.store, uid, token) == "sk-session"


def test_the_admin_console_never_exposes_a_key(client):
    admin = _admin(client)
    _uid, user = _make_user(client, admin, "k2@x.org", "Kay Two")
    client.post("/auth/api-key", headers=user,
                json={"api_key": "sk-secret-value", "remember": True})

    body = client.get("/admin/overview", headers=admin).text
    assert "sk-secret-value" not in body
    row = [u for u in client.get("/admin/overview", headers=admin).json()["users"]
           if u["email"] == "k2@x.org"][0]
    assert row["has_saved_api_key"] is True
    assert "api_key" not in row and "api_key_encrypted" not in row


# ── the console itself ───────────────────────────────────────────────────────

def test_only_an_admin_reaches_the_console(client):
    admin = _admin(client)
    _uid, user = _make_user(client, admin, "plain@x.org", "Plain")
    assert client.get("/admin/overview", headers=user).status_code == 403
    assert client.get("/admin/overview", headers=admin).status_code == 200
    assert client.get("/admin/overview").status_code == 401


def test_an_admin_cannot_lock_themselves_out(client):
    """Demoting or disabling the last way in is unrecoverable from the UI."""
    admin = _admin(client)
    me = client.get("/auth/me", headers=admin).json()
    assert client.patch(f"/admin/users/{me['id']}", headers=admin,
                        json={"role": "user"}).status_code == 400
    assert client.patch(f"/admin/users/{me['id']}", headers=admin,
                        json={"disabled": True}).status_code == 400


def test_disabling_an_account_ends_its_live_sessions(client):
    """Otherwise a disabled account keeps working until its token expires."""
    admin = _admin(client)
    uid, user = _make_user(client, admin, "gone@x.org", "Gone")
    assert client.get("/auth/me", headers=user).status_code == 200
    client.patch(f"/admin/users/{uid}", headers=admin, json={"disabled": True})
    assert client.get("/auth/me", headers=user).status_code == 401
    r = client.post("/auth/login", json={"email": "gone@x.org",
                                         "password": "theirown123"})
    assert r.status_code == 401


def test_the_owner_of_a_project_cannot_be_revoked(client):
    admin = _admin(client)
    pid = _a_project(client, admin, "Owned")
    me = client.get("/auth/me", headers=admin).json()
    r = client.delete(f"/admin/projects/{pid}/members/{me['id']}", headers=admin)
    assert r.status_code == 400
    assert "owner" in r.json()["detail"].lower()


# ── the dependency that is not there ─────────────────────────────────────────

def test_the_account_tables_can_be_read_without_pytz(monkeypatch):
    """DuckDB needs pytz to hand a TIMESTAMPTZ back to Python. The production
    venv does not have it and is read-only, so it cannot be added.

    Every sign-in returned 500 with "Required module 'pytz' failed to import"
    while this suite passed, because the development venv happens to have
    pytz pulled in by something else. A test that only runs where the
    dependency exists cannot see the bug, so this one removes it first.

    The fix is to cast timestamps to text IN SQL, which is what the
    evaluations table already did. This test fails the moment a new query
    selects a raw TIMESTAMPTZ from the account tables.
    """
    import sys
    from importlib.abc import MetaPathFinder

    class Blocker(MetaPathFinder):
        def find_spec(self, name, path=None, target=None):
            if name == "pytz" or name.startswith("pytz."):
                raise ModuleNotFoundError("No module named 'pytz'")
            return None

    blocker = Blocker()
    sys.meta_path.insert(0, blocker)
    saved = {k: v for k, v in sys.modules.items() if k.split(".")[0] == "pytz"}
    for k in saved:
        del sys.modules[k]
    try:
        import importlib
        import tempfile

        from fastapi.testclient import TestClient
        with tempfile.TemporaryDirectory() as tmp:
            monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
            monkeypatch.setenv("PONDER_DATA_DIR", tmp)
            monkeypatch.setenv("PONDER_AUTH", "on")
            import backend.api.app as app_mod
            importlib.reload(app_mod)
            with TestClient(app_mod.app) as c:
                r = c.post("/auth/login", json={"email": "admin@ponder.test",
                                                "password": "ponder-test-admin-pw"})
                assert r.status_code == 200, r.text
                h = {"Authorization": f"Bearer {r.json()['token']}"}
                for path in ("/auth/me", "/projects", "/admin/overview",
                             "/evaluations"):
                    assert c.get(path, headers=h).status_code == 200, path
    finally:
        sys.meta_path.remove(blocker)
        sys.modules.update(saved)


# ── removing accounts and projects ───────────────────────────────────────────

def test_deleting_a_project_keeps_a_shared_assessment_in_legacy(client):
    """An assessment that is not private is not destroyed with its project: it
    moves to Legacy, so it stays reachable."""
    admin = _admin(client)
    pid = _a_project(client, admin, "Holds work")
    _an_evaluation(client, pid, "e-held")

    r = client.delete(f"/admin/projects/{pid}", headers=admin)
    assert r.status_code == 200
    assert r.json()["items"]["kept"] == 1
    names = {p["name"] for p in client.get("/admin/overview",
                                           headers=admin).json()["projects"]}
    assert "Holds work" not in names


def test_the_legacy_project_cannot_be_deleted(client):
    """It is where an assessment with no project of its own lands."""
    admin = _admin(client)
    legacy = [p for p in client.get("/admin/overview", headers=admin).json()["projects"]
              if p["name"] == "Legacy"][0]
    r = client.delete(f"/admin/projects/{legacy['id']}", headers=admin)
    assert r.status_code == 400
    assert "Legacy" in r.json()["detail"]


def test_deleting_a_user_removes_the_account_but_keeps_the_audit_trail(client):
    admin = _admin(client)
    pid = _a_project(client, admin)
    uid, user = _make_user(client, admin, "bye@x.org", "Bye",
                           rights=acc.CURATOR, project_id=pid)
    # A review they performed, recorded against the assessment.
    client.store.conn.execute(
        "INSERT INTO user_validations "
        "(id,evaluation_id,user_session,statement_id,action,rationale,timestamp) VALUES (?,?,?,?,?,?,now())",
        ["v1", "e-any", uid, "s1", "accepted", "looks right"])

    assert client.delete(f"/admin/users/{uid}", headers=admin).status_code == 200
    assert client.get("/auth/me", headers=user).status_code == 401
    assert client.store.get_user(uid) is None
    assert not client.store.conn.execute(
        "SELECT 1 FROM project_members WHERE user_id=?", [uid]).fetchone()
    # The review survives: it is part of the assessment's history, not the
    # account's.
    assert client.store.conn.execute(
        "SELECT COUNT(*) FROM user_validations WHERE user_session=?",
        [uid]).fetchone()[0] == 1


def test_a_user_who_owns_a_project_cannot_be_deleted(client):
    """The project would be left with nobody responsible for it."""
    admin = _admin(client)
    uid, _user = _make_user(client, admin, "owner@x.org", "Owner")
    r = client.post("/admin/projects", headers=admin,
                    json={"name": "Theirs", "owner_id": uid})
    assert r.status_code == 200
    d = client.delete(f"/admin/users/{uid}", headers=admin)
    assert d.status_code == 400
    assert "owns 1 project" in d.json()["detail"]
    assert "Theirs" in d.json()["detail"]


def test_an_admin_cannot_delete_their_own_account(client):
    admin = _admin(client)
    me = client.get("/auth/me", headers=admin).json()
    r = client.delete(f"/admin/users/{me['id']}", headers=admin)
    assert r.status_code == 400


def test_a_member_may_read_the_roster_of_their_own_project_only(client):
    """People sharing a project need to know who they are sharing it with."""
    admin = _admin(client)
    mine = _a_project(client, admin, "Shared")
    theirs = _a_project(client, admin, "Not shared")
    _uid, user = _make_user(client, admin, "mem@x.org", "Mem",
                            rights=acc.CURATOR, project_id=mine)

    ok = client.get(f"/projects/{mine}/members", headers=user)
    assert ok.status_code == 200
    assert {m["email"] for m in ok.json()["members"]} == {"admin@ponder.test",
                                                          "mem@x.org"}
    assert client.get(f"/projects/{theirs}/members", headers=user).status_code == 404


def test_an_admin_can_correct_a_user_s_details(client):
    """A misspelt email locks someone out of their own account; fixing it
    should not require a database client."""
    admin = _admin(client)
    uid, _user = _make_user(client, admin, "typo@x.org", "Jon Smiht")

    r = client.patch(f"/admin/users/{uid}", headers=admin, json={
        "name": "Jon Smith", "email": "jon@x.org", "affiliation": "ULiège"})
    assert r.status_code == 200, r.text
    assert r.json()["name"] == "Jon Smith"
    assert r.json()["email"] == "jon@x.org"
    assert r.json()["affiliation"] == "ULiège"
    # The new address is the login handle; the old one is gone.
    assert client.post("/auth/login", json={"email": "typo@x.org",
                                            "password": "theirown123"}).status_code == 401
    assert client.post("/auth/login", json={"email": "jon@x.org",
                                            "password": "theirown123"}).status_code == 200


def test_an_email_already_in_use_is_refused(client):
    admin = _admin(client)
    _a, _ = _make_user(client, admin, "one@x.org", "One")
    uid, _b = _make_user(client, admin, "two@x.org", "Two")
    r = client.patch(f"/admin/users/{uid}", headers=admin,
                     json={"email": "one@x.org"})
    assert r.status_code == 400
    assert "already exists" in r.json()["detail"]


def test_an_admin_set_password_signs_the_user_out_and_must_be_changed(client):
    """It is a credential two people now know, so it cannot be the one they
    keep using."""
    admin = _admin(client)
    uid, user = _make_user(client, admin, "reset@x.org", "Reset")
    assert client.get("/auth/me", headers=user).status_code == 200

    r = client.patch(f"/admin/users/{uid}", headers=admin,
                     json={"password": "temporary12345"})
    assert r.status_code == 200
    assert r.json()["must_change_password"] is True
    # Live sessions end immediately.
    assert client.get("/auth/me", headers=user).status_code == 401
    # The old password is dead; the new one works and demands a change.
    assert client.post("/auth/login", json={"email": "reset@x.org",
                                            "password": "theirown123"}).status_code == 401
    fresh = client.post("/auth/login", json={"email": "reset@x.org",
                                             "password": "temporary12345"})
    assert fresh.status_code == 200
    assert fresh.json()["user"]["must_change_password"] is True


def test_a_short_password_is_refused_for_someone_else_too(client):
    admin = _admin(client)
    uid, _user = _make_user(client, admin, "short@x.org", "Short")
    r = client.patch(f"/admin/users/{uid}", headers=admin, json={"password": "abc"})
    assert r.status_code == 400


# ── an assessment shared into more than one project ──────────────────────────

def test_an_assessment_can_be_available_in_several_projects(client):
    """One record, visible from each — not a copy per project, which would
    give each its own drifting version of the same evidence."""
    admin = _admin(client)
    a = _a_project(client, admin, "Thyroid")
    b = _a_project(client, admin, "Repro")
    eid = _an_evaluation(client, a, "e-shared")

    r = client.patch(f"/admin/evaluations/{eid}/project", headers=admin,
                     json={"project_ids": [a, b]})
    assert r.status_code == 200, r.text
    assert set(r.json()["project_ids"]) == {a, b}

    # A member of EITHER project sees it.
    _u1, one = _make_user(client, admin, "a@x.org", "A", rights=acc.FULL, project_id=a)
    _u2, two = _make_user(client, admin, "b@x.org", "B", rights=acc.CURATOR, project_id=b)
    for who in (one, two):
        ids = {e["id"] for e in client.get("/evaluations", headers=who).json()}
        assert "e-shared" in ids
        assert client.get(f"/evaluation/{eid}", headers=who).status_code != 404


def test_the_strongest_rights_across_shared_projects_win(client):
    """Read-only in a project something was shared INTO must not take away
    the full access already held where it came from."""
    admin = _admin(client)
    home = _a_project(client, admin, "Home")
    shared = _a_project(client, admin, "Shared into")
    eid = _an_evaluation(client, home, "e-rights")
    client.patch(f"/admin/evaluations/{eid}/project", headers=admin,
                 json={"project_ids": [home, shared]})

    uid, who = _make_user(client, admin, "both@x.org", "Both",
                          rights=acc.FULL, project_id=home)
    client.post(f"/admin/projects/{shared}/members", headers=admin,
                json={"user_id": uid, "rights": acc.READ_ONLY})
    # 'assess' is full-access only, and they hold full access in one of the two.
    assert client.post(f"/evaluation/{eid}/reassess", headers=who).status_code != 403


def test_an_assessment_cannot_be_left_in_no_project(client):
    admin = _admin(client)
    pid = _a_project(client, admin, "Only one")
    eid = _an_evaluation(client, pid, "e-orphan")
    r = client.patch(f"/admin/evaluations/{eid}/project", headers=admin,
                     json={"project_ids": []})
    assert r.status_code == 400
    assert "at least one project" in r.json()["detail"]


def test_sharing_is_applied_to_every_version_of_a_relationship(client):
    """The card in PonderDB is a relationship, not a run."""
    admin = _admin(client)
    a = _a_project(client, admin, "A")
    b = _a_project(client, admin, "B")
    _an_evaluation(client, a, "e-v1")
    _an_evaluation(client, a, "e-v2")

    r = client.patch("/admin/kers/302/projects", headers=admin,
                     json={"project_ids": [a, b]})
    assert r.status_code == 200, r.text
    assert r.json()["versions"] == 2
    for eid in ("e-v1", "e-v2"):
        assert set(client.store.projects_of_evaluation(eid)) == {a, b}


def test_deleting_an_assessment_keeps_its_statements(client):
    """Stated as a rule: statements are evidence read out of a published
    paper, and the paper does not stop existing because an assessment did."""
    admin = _admin(client)
    pid = _a_project(client, admin)
    eid = _an_evaluation(client, pid, "e-gone")
    client.store.conn.execute(
        "INSERT INTO statement_bank (statement_id,evaluation_id,ker_id,"
        "validation_status,created_at) "
        "VALUES ('s-keep',?,'302','accepted',now())", [eid])
    client.store.conn.execute(
        "INSERT INTO user_validations "
        "(id,evaluation_id,user_session,statement_id,action,rationale,timestamp) VALUES ('v-keep',?,'u','s-keep',"
        "'accepted',NULL,now())", [eid])

    r = client.delete(f"/admin/evaluations/{eid}", headers=admin)
    assert r.status_code == 200, r.text
    assert r.json()["kept"]["bank_statements"] == 1
    assert client.store.conn.execute(
        "SELECT COUNT(*) FROM statement_bank WHERE statement_id='s-keep'"
    ).fetchone()[0] == 1
    assert client.store.conn.execute(
        "SELECT COUNT(*) FROM user_validations WHERE id='v-keep'"
    ).fetchone()[0] == 1
    assert client.store.conn.execute(
        "SELECT COUNT(*) FROM evaluations WHERE id=?", [eid]).fetchone()[0] == 0


def test_deleting_a_relationship_removes_every_version_and_keeps_statements(client):
    admin = _admin(client)
    pid = _a_project(client, admin)
    _an_evaluation(client, pid, "e-a")
    _an_evaluation(client, pid, "e-b")
    client.store.conn.execute(
        "INSERT INTO statement_bank (statement_id,evaluation_id,ker_id,"
        "validation_status,created_at) VALUES ('s-live','e-a','302','accepted',now())")

    r = client.delete("/admin/kers/302", headers=admin)
    assert r.status_code == 200, r.text
    assert r.json()["deleted_versions"] == 2
    assert client.store.conn.execute(
        "SELECT COUNT(*) FROM evaluations WHERE ker_id='302'").fetchone()[0] == 0
    assert client.store.conn.execute(
        "SELECT COUNT(*) FROM statement_bank WHERE statement_id='s-live'"
    ).fetchone()[0] == 1


# ── project administrators, and the editable matrix ──────────────────────────

def test_an_approved_user_creates_and_owns_a_project(client):
    """NS-05. OD-02 is reversed: any approved user creates a project.

    The creator is its owner and a full member. Joining someone else's project
    is still a request an administrator decides (next test), so creating does
    not let anyone add strangers by email address.
    """
    admin = _admin(client)
    uid, user = _make_user(client, admin, "founder@x.org", "Founder")
    assert client.post("/projects", headers=user, json={}).status_code == 400
    # A client that still sends the retired start_mode is not refused.
    r = client.post("/projects", headers=user, json={
        "name": " Mine ", "description": "d", "start_mode": "ker"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["owner_id"] == uid and body["name"] == "Mine"
    assert "start_mode" not in body and body["is_owner"] is True
    mine = {p["id"]: p for p in client.get(
        "/projects", headers=user).json()["projects"]}[body["id"]]
    assert mine["rights"] == acc.FULL and mine["is_owner"] is True
    assert "start_mode" not in mine and mine["owner_id"] == uid
    audit = client.get("/admin/audit", headers=admin).json()["entries"]
    assert any(e["action"] == "project.create" and e["subject_id"] == body["id"]
               for e in audit)
    # The administrator's route still works.
    created = client.post("/admin/projects", headers=admin,
                          json={"name": "Mine", "owner_id": uid})
    assert created.status_code == 200, created.text


def test_only_the_owner_edits_or_transfers_a_project(client):
    admin = _admin(client)
    owner_id, owner = _make_user(client, admin, "own@x.org", "Owner")
    pid = client.post("/projects", headers=owner,
                      json={"name": "P"}).json()["id"]
    full_id, full = _make_user(client, admin, "full@x.org", "Full", acc.FULL, pid)
    _ro_id, ro = _make_user(client, admin, "ro@x.org", "RO", acc.READ_ONLY, pid)
    _sid, stranger = _make_user(client, admin, "str@x.org", "Stranger")

    # A full member who is not the owner, a read-only member: refused. A
    # non-member: the project does not exist for them.
    for who, code in ((full, 403), (ro, 403), (stranger, 404)):
        assert client.patch(f"/projects/{pid}", headers=who,
                            json={"name": "X"}).status_code == code
        assert client.post(f"/projects/{pid}/transfer-owner", headers=who,
                           json={"user_id": full_id}).status_code == code

    r = client.patch(f"/projects/{pid}", headers=owner, json={
        "name": "Renamed", "description": "new"})
    assert r.status_code == 200, r.text
    row = client.get("/projects", headers=owner).json()["projects"][0]
    assert (row["name"], row["description"]) == ("Renamed", "new")
    assert client.patch(f"/projects/{pid}", headers=owner,
                        json={"name": " "}).status_code == 400

    # The target must be an existing FULL member.
    for target in (_ro_id, _sid, "nobody"):
        assert client.post(f"/projects/{pid}/transfer-owner", headers=owner,
                           json={"user_id": target}).status_code == 400
    ok = client.post(f"/projects/{pid}/transfer-owner", headers=owner,
                     json={"user_id": full_id})
    assert ok.status_code == 200, ok.text
    # Roles are per project: the old owner stays a full member but can no
    # longer edit; the new owner can, and is flagged as owner.
    assert client.patch(f"/projects/{pid}", headers=owner,
                        json={"name": "Back"}).status_code == 403
    assert client.patch(f"/projects/{pid}", headers=full,
                        json={"name": "Theirs"}).status_code == 200
    assert client.get("/projects", headers=full).json()["projects"][0]["is_owner"]
    assert not client.get("/projects", headers=owner).json()["projects"][0]["is_owner"]
    # A tool administrator may edit any project.
    assert client.patch(f"/projects/{pid}", headers=admin,
                        json={"name": "Admin"}).status_code == 200
    actions = [e["action"] for e in
               client.get("/admin/audit", headers=admin).json()["entries"]]
    assert "project.update" in actions and "project.transfer" in actions


def test_a_member_asks_and_an_administrator_decides(client):
    """The replacement path, end to end."""
    admin = _admin(client)
    uid, user = _make_user(client, admin, "asker@x.org", "Asker")
    pid = _a_project(client, admin, "Shared")

    asked = client.post("/projects/request-membership", headers=user,
                        json={"project_id": pid, "rights": acc.CURATOR,
                              "reason": "reviewing the evidence"})
    assert asked.status_code == 200, asked.text
    assert asked.json()["status"] == "pending"
    # Until it is granted, the project does not exist as far as they know.
    assert client.get(f"/projects/{pid}/members", headers=user
                      ).status_code == 404

    pending = client.get("/admin/membership-requests", headers=admin).json()
    req = [r for r in pending["requests"] if r["user_id"] == uid][0]
    assert req["rights_asked"] == acc.CURATOR
    assert client.post(f"/admin/membership-requests/{req['id']}",
                       headers=admin, json={"grant": True}).status_code == 200
    assert client.get(f"/projects/{pid}/members", headers=user
                      ).status_code == 200


def test_a_refused_request_grants_nothing(client):
    admin = _admin(client)
    uid, user = _make_user(client, admin, "refused@x.org", "Refused")
    pid = _a_project(client, admin, "Closed")
    rid = client.post("/projects/request-membership", headers=user,
                      json={"project_id": pid}).json()["request_id"]
    assert client.post(f"/admin/membership-requests/{rid}", headers=admin,
                       json={"grant": False}).status_code == 200
    assert client.get(f"/projects/{pid}/members", headers=user
                      ).status_code == 404
    # And it cannot be decided twice.
    assert client.post(f"/admin/membership-requests/{rid}", headers=admin,
                       json={"grant": True}).status_code == 409


def test_asking_about_an_invented_project_says_nothing(client):
    """A request route that distinguishes a real id from an invented one is
    the same oracle the member route was."""
    admin = _admin(client)
    _uid, user = _make_user(client, admin, "prober@x.org", "Prober")
    pid = _a_project(client, admin, "Real")
    real = client.post("/projects/request-membership", headers=user,
                       json={"project_id": pid})
    # A real project the caller is not in: accepted as a request.
    assert real.status_code == 200
    invented = client.post("/projects/request-membership", headers=user,
                           json={"project_id": "no-such-project"})
    assert invented.status_code == 404
    assert invented.json()["detail"] == "Not found"


def test_a_member_is_not_a_system_administrator(client):
    """Holding full rights on a project carries nothing outside it."""
    admin = _admin(client)
    uid, user = _make_user(client, admin, "pa@x.org", "PA")
    pid = _a_project(client, admin, "Theirs")
    client.post(f"/admin/projects/{pid}/members", headers=admin,
                json={"user_id": uid, "rights": acc.FULL})

    assert client.get("/admin/overview", headers=user).status_code == 403
    assert client.get("/admin/rights", headers=user).status_code == 403
    assert client.post("/admin/users", headers=user, json={
        "name": "X", "email": "x@x.org", "password": "longenough1"
    }).status_code == 403
    other = _a_project(client, admin, "Not theirs")
    assert client.get(f"/projects/{other}/members", headers=user
                      ).status_code == 404
    assert client.get(f"/projects/{pid}/members", headers=user
                      ).status_code == 200


def test_editing_the_matrix_changes_what_the_server_enforces(client):
    """The point of the editor: one table, read by the middleware on every
    request, so a change is not merely cosmetic."""
    admin = _admin(client)
    pid = _a_project(client, admin)
    eid = _an_evaluation(client, pid, "e-matrix")
    _uid, curator = _make_user(client, admin, "cur2@x.org", "Cur",
                               rights=acc.CURATOR, project_id=pid)

    # Out of the box a curator may not re-assess.
    assert client.post(f"/evaluation/{eid}/reassess",
                       headers=curator).status_code == 403

    current = client.get("/admin/rights", headers=admin).json()["matrix"]
    current["assess"] = sorted(set(current["assess"]) | {acc.CURATOR})
    assert client.put("/admin/rights", headers=admin,
                      json={"matrix": current}).status_code == 200

    # Same caller, same token, same endpoint — now permitted.
    assert client.post(f"/evaluation/{eid}/reassess",
                       headers=curator).status_code != 403


def test_every_cell_of_the_matrix_can_be_changed(client):
    """No cell is locked. The two settings the editor used to refuse are saved,
    and the editor is told what they mean instead."""
    admin = _admin(client)
    current = client.get("/admin/rights", headers=admin).json()
    assert "locked" not in current
    assert current["warnings"] == []          # the shipped defaults are coherent
    m = current["matrix"]

    stripped = {**m, "administer": [acc.CURATOR]}
    r = client.put("/admin/rights", headers=admin, json={"matrix": stripped})
    assert r.status_code == 200, r.text
    assert any("project creators could not manage" in w for w in r.json()["warnings"])

    no_read = {**m, "read": [acc.FULL]}
    r2 = client.put("/admin/rights", headers=admin, json={"matrix": no_read})
    assert r2.status_code == 200, r2.text
    assert any("cannot read" in w for w in r2.json()["warnings"])
    assert client.get("/admin/rights", headers=admin).json()["matrix"]["read"] == [acc.FULL]

    # Malformed input is still refused: shape is checked, meaning is not.
    assert client.put("/admin/rights", headers=admin,
                      json={"matrix": {**m, "fly": [acc.FULL]}}).status_code == 400


def test_a_dry_run_reports_warnings_and_saves_nothing(client):
    admin = _admin(client)
    before = client.get("/admin/rights", headers=admin).json()["matrix"]
    draft = {**before, "validate": []}
    r = client.put("/admin/rights", headers=admin,
                   json={"matrix": draft, "dry_run": True})
    assert r.status_code == 200 and r.json()["saved"] is False
    assert any("only a system administrator" in w for w in r.json()["warnings"])
    assert client.get("/admin/rights", headers=admin).json()["matrix"] == before


def test_an_emptied_matrix_stays_empty_and_the_admin_can_restore_it(client):
    """An empty table used to be read as "never seeded" and silently refilled
    with the defaults, so clearing every tick undid itself on the next request."""
    admin = _admin(client)
    pid = _a_project(client, admin)
    eid = _an_evaluation(client, pid, "e-empty")
    _uid, reader = _make_user(client, admin, "ro@x.org", "RO",
                              rights=acc.READ_ONLY, project_id=pid)
    defaults = client.get("/admin/rights", headers=admin).json()["defaults"]
    empty = {k: [] for k in defaults}
    assert client.put("/admin/rights", headers=admin,
                      json={"matrix": empty}).status_code == 200
    assert client.get("/admin/rights", headers=admin).json()["matrix"] == empty
    assert client.get(f"/evaluation/{eid}", headers=reader).status_code == 403
    # The system administrator is not governed by the table, so nothing saved
    # there can lock them out of undoing it.
    assert client.get(f"/evaluation/{eid}", headers=admin).status_code == 200
    assert client.put("/admin/rights", headers=admin,
                      json={"matrix": defaults}).status_code == 200
    assert client.get(f"/evaluation/{eid}", headers=reader).status_code == 200


def test_rights_from_every_sharing_project_count_together(client):
    """With an editable matrix the levels need not nest. Someone holding full
    access in one project and curator in another, on an assessment shared into
    both, gets what EITHER level grants — not only what the higher-ranked one
    does."""
    admin = _admin(client)
    pa = _a_project(client, admin, "A")
    pb = _a_project(client, admin, "B")
    eid = _an_evaluation(client, pa, "e-shared")
    client.store.set_evaluation_projects(eid, [pa, pb])
    uid, user = _make_user(client, admin, "two@x.org", "Two",
                           rights=acc.FULL, project_id=pa)
    g = client.post(f"/admin/projects/{pb}/members", headers=admin,
                    json={"user_id": uid, "rights": acc.CURATOR})
    assert g.status_code == 200, g.text

    m = client.get("/admin/rights", headers=admin).json()["matrix"]
    m["validate"] = [acc.CURATOR]             # full access no longer validates
    assert client.put("/admin/rights", headers=admin,
                      json={"matrix": m}).status_code == 200
    r = client.post(f"/evaluation/{eid}/validate", headers=user, json={})
    assert r.status_code != 403, r.text


def test_a_refusal_names_who_does_hold_the_capability(client):
    admin = _admin(client)
    pid = _a_project(client, admin)
    eid = _an_evaluation(client, pid, "e-why")
    _uid, curator = _make_user(client, admin, "c3@x.org", "C3",
                               rights=acc.CURATOR, project_id=pid)
    r = client.post(f"/evaluation/{eid}/reassess", headers=curator)
    assert r.status_code == 403
    assert "Full access" in r.json()["detail"]
    assert "Curator" in r.json()["detail"]


def test_any_signed_in_user_can_read_the_rule_in_force(client):
    """So the interface offers only what the server will allow."""
    admin = _admin(client)
    _uid, user = _make_user(client, admin, "reader@x.org", "Reader")
    r = client.get("/capabilities", headers=user)
    assert r.status_code == 200
    assert acc.CURATOR in r.json()["matrix"]["validate"]
    assert r.json()["is_admin"] is False


# ── what every user controls for themselves ──────────────────────────────────

def test_every_user_can_change_their_own_details_and_model(client):
    admin = _admin(client)
    _uid, user = _make_user(client, admin, "self@x.org", "Self")

    r = client.patch("/auth/profile", headers=user,
                     json={"name": "Self Edited", "affiliation": "ULiège"})
    assert r.status_code == 200, r.text
    assert r.json()["name"] == "Self Edited"

    choices = client.get("/auth/models", headers=user).json()["choices"]
    assert choices, "the model picker needs something to pick"
    m = client.patch("/auth/profile", headers=user,
                     json={"preferred_model": choices[-1]})
    assert m.status_code == 200
    assert m.json()["preferred_model"] == choices[-1]

    # Cleared again means the installation default.
    back = client.patch("/auth/profile", headers=user,
                        json={"preferred_model": ""})
    assert back.json()["preferred_model"] == ""


def test_a_user_cannot_change_their_own_email_or_anyone_else(client):
    """The email is the login handle, and editing accounts is the system
    administrator's job."""
    admin = _admin(client)
    uid, user = _make_user(client, admin, "fixed@x.org", "Fixed")
    _other, _o = _make_user(client, admin, "other@x.org", "Other")

    client.patch("/auth/profile", headers=user, json={"email": "new@x.org"})
    assert client.store.get_user(uid)["email"] == "fixed@x.org"
    assert client.patch(f"/admin/users/{_other}", headers=user,
                        json={"name": "Hacked"}).status_code == 403


def test_a_model_outside_the_offered_list_is_refused(client):
    admin = _admin(client)
    _uid, user = _make_user(client, admin, "model@x.org", "Model")
    r = client.patch("/auth/profile", headers=user,
                     json={"preferred_model": "gpt-4"})
    assert r.status_code == 400
    assert "Choose one of" in r.json()["detail"]


def test_a_users_model_choice_drives_their_runs(client):
    """It is their key being spent, so the model is theirs to choose."""
    from backend.api.caller_key import CURRENT_MODEL, effective_model
    admin = _admin(client)
    uid, user = _make_user(client, admin, "spender@x.org", "Spender")
    choices = client.get("/auth/models", headers=user).json()["choices"]
    client.patch("/auth/profile", headers=user,
                 json={"preferred_model": choices[-1]})

    assert effective_model(client.store, uid) == choices[-1]
    token = CURRENT_MODEL.set(effective_model(client.store, uid))
    try:
        from backend.api.settings_mgr import get_model
        assert get_model("verdict") == choices[-1]
    finally:
        CURRENT_MODEL.reset(token)


# ── the run settings a user owns, and the ones they do not ───────────────────

def test_a_user_sets_their_own_preset_not_the_installations(client):
    """The preset decides how far a run reads, and the run is charged to that
    user's key — so it is theirs. POST /settings stays administrator-only
    because it writes the shared keys and the AOP-Wiki snapshot."""
    from backend.api.caller_key import CURRENT_PRESET, effective_preset
    from backend.api.settings_mgr import get_cap

    admin = _admin(client)
    uid, user = _make_user(client, admin, "runner@x.org", "Runner")

    # The installation screen is refused, with the message Luiz saw.
    r = client.post("/settings", headers=user, json={"preset": "fast"})
    assert r.status_code == 403
    assert "administrators" in r.json()["detail"]

    # Their own preset is not.
    ok = client.patch("/auth/profile", headers=user,
                      json={"preferred_preset": "fast"})
    assert ok.status_code == 200, ok.text
    assert ok.json()["preferred_preset"] == "fast"
    assert effective_preset(client.store, uid) == "fast"

    # And it actually changes the caps their run would use.
    token = CURRENT_PRESET.set("fast")
    try:
        assert get_cap("MAX_FULL_TEXT") == 25
    finally:
        CURRENT_PRESET.reset(token)


def test_an_unknown_preset_is_refused(client):
    admin = _admin(client)
    _uid, user = _make_user(client, admin, "pre@x.org", "Pre")
    r = client.patch("/auth/profile", headers=user,
                     json={"preferred_preset": "ludicrous"})
    assert r.status_code == 400
    assert "Choose one of" in r.json()["detail"]


# ── project identity ─────────────────────────────────────────────────────────

def test_every_project_carries_a_readable_permanent_code(client):
    admin = _admin(client)
    a = _a_project(client, admin, "First")
    b = _a_project(client, admin, "Second")
    codes = {p["name"]: p["public_id"]
             for p in client.get("/projects", headers=admin).json()["projects"]}
    # Legacy is created at first open, so it holds the first code.
    assert codes["Legacy"] == "PJ0001"
    assert codes["First"] < codes["Second"]
    assert all(c.startswith("PJ") and len(c) == 6 for c in codes.values())

    # A code is never re-issued, even after the project it belonged to is gone.
    before = codes["Second"]
    assert client.delete(f"/admin/projects/{b}", headers=admin).status_code == 200
    c = client.post("/admin/projects", headers=admin, json={"name": "Third"})
    assert c.json()["public_id"] != before
    assert a  # the first project is untouched


def test_a_project_code_survives_a_rename(client):
    """It is allocated, not derived: a name is editable and two projects may
    share one, so a code built from the name would move and collide."""
    admin = _admin(client)
    pid = _a_project(client, admin, "Original name")
    before = [p for p in client.get("/projects", headers=admin).json()["projects"]
              if p["id"] == pid][0]["public_id"]
    client.patch(f"/admin/projects/{pid}", headers=admin,
                 json={"name": "Renamed entirely"})
    after = [p for p in client.get("/projects", headers=admin).json()["projects"]
             if p["id"] == pid][0]
    assert after["name"] == "Renamed entirely"
    assert after["public_id"] == before


# ── progress streams, which cannot send a header ─────────────────────────────

def test_a_stream_ticket_opens_a_stream_and_nothing_else(client):
    """EventSource takes a URL and no headers, so a progress stream had no way
    to authenticate and every one returned 401 while the polling request
    beside it succeeded. A ticket is a separate, short-lived credential: it
    opens streams only, because the full URL of every request lands in the
    access log and a session token there stays valid for days.
    """
    admin = _admin(client)
    _uid, user = _make_user(client, admin, "watcher@x.org", "Watcher")

    r = client.post("/auth/stream-ticket", headers=user)
    assert r.status_code == 200, r.text
    ticket = r.json()["ticket"]
    assert r.json()["expires_in_minutes"] > 0

    # It authenticates a stream: not a 401 (the job itself may not exist).
    streamed = client.get(f"/jobs/whatever/stream?ticket={ticket}")
    assert streamed.status_code != 401

    # It is useless anywhere else, including on another GET.
    assert client.get(f"/evaluations?ticket={ticket}").status_code == 401
    assert client.get(f"/auth/me?ticket={ticket}").status_code == 401


def test_an_unknown_or_expired_ticket_is_refused_with_a_usable_message(client):
    r = client.get("/jobs/x/stream?ticket=not-a-real-ticket")
    assert r.status_code == 401
    assert "expired" in r.json()["detail"].lower()


def test_a_ticket_belongs_to_one_user(client):
    """It carries that user's identity into the stream, so project scoping
    and their own API key still apply to whatever the stream reports on."""
    admin = _admin(client)
    uid, user = _make_user(client, admin, "owner2@x.org", "Owner2")
    ticket = client.post("/auth/stream-ticket", headers=user).json()["ticket"]
    assert client.store.user_for_stream_ticket(ticket) == uid


# ── a completed run must not be lost at the last step ────────────────────────

def test_a_version_taken_mid_run_does_not_destroy_the_assessment(client):
    """KER 31 version 11, 2026-10-26.

    The version is allocated when a run STARTS and written when it finishes,
    often forty minutes later. Anything that stored a version of the same
    relationship in between — a concurrent run, or an earlier attempt that
    landed late — took the number, and the unique constraint rejected the
    insert at the very last step. A finished assessment was thrown away for a
    clash over an integer.
    """
    from backend.models.evaluation import EvaluationRecord
    from backend.models.xsd_types import KERStructure, KeyEventStructure

    def _ke(n):
        return KeyEventStructure(id=f"ke-{n}", title=f"KE {n}",
                                 short_name=f"KE{n}", description="-")

    def rec(eid, version):
        return EvaluationRecord(
            id=eid, ker_id="31", version=version,
            aop_wiki_snapshot_version="t",
            ker_structure=KERStructure(id="31", upstream_ke_id="u",
                                       downstream_ke_id="d"),
            upstream_ke=_ke("u"), downstream_ke=_ke("d"))

    store = client.store
    store.save_evaluation(rec("first", 11))
    late = rec("second", 11)          # this run also allocated 11
    store.save_evaluation(late)        # must not raise

    assert late.version == 12, "the clashing run should have been moved on"
    stored = dict(store.conn.execute(
        "SELECT id, version FROM evaluations WHERE ker_id='31'").fetchall())
    assert stored == {"first": 11, "second": 12}


def test_a_new_user_does_not_inherit_the_installation_or_another_users_key(client, monkeypatch):
    """Issue #7: the notice and the runs must agree, and neither may use a key that is not the caller's."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-installation")
    admin = _admin(client)
    _a, first = _make_user(client, admin, "one@x.org", "One")
    _b, second = _make_user(client, admin, "two@x.org", "Two")
    client.post("/auth/api-key", headers=first, json={"api_key": "sk-first", "remember": True})

    assert client.get("/settings/status", headers=first).json()["key_ready"] is True
    seen = client.get("/settings/status", headers=second).json()
    assert seen["key_ready"] is False and seen["caller_key_set"] is False
    # Nobody, the administrator included, runs on an installation key.
    assert client.get("/settings/status", headers=admin).json()["key_ready"] is False

    assert "sk-" not in client.get("/settings/status", headers=second).text


def test_a_run_is_refused_without_the_callers_own_key(monkeypatch):
    from fastapi import HTTPException

    from backend.api import caller_key as ck
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-installation")
    assert ck.llm_key() == ""
    with pytest.raises(HTTPException) as exc:
        ck.require_run_key()
    assert exc.value.status_code == 409
    k = ck.CURRENT_API_KEY.set("sk-own")
    try:
        assert ck.llm_key() == "sk-own"
        ck.require_run_key()
    finally:
        ck.CURRENT_API_KEY.reset(k)


def test_with_sign_in_off_the_browsers_own_key_is_the_one_in_force(monkeypatch):
    import importlib
    import tempfile

    monkeypatch.setenv("PONDER_AUTH", "off")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-installation")
    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
        monkeypatch.setenv("PONDER_DATA_DIR", tmp)
        import backend.api.app as app_mod
        importlib.reload(app_mod)
        with TestClient(app_mod.app) as c:
            assert c.get("/settings/status").json()["key_ready"] is False
            r = c.get("/settings/status", headers={"X-Ponder-Api-Key": "sk-mine"})
            assert r.json()["key_ready"] is True and "sk-mine" not in r.text


def test_settings_no_longer_stores_an_installation_key(client, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    admin = _admin(client)
    # The field no longer exists, so a payload with only it saves nothing.
    r = client.post("/settings", headers=admin, json={"anthropic_api_key": "sk-ignored"})
    assert r.status_code == 400, r.text
    from backend.api.settings_mgr import load_settings
    assert not load_settings().get("ANTHROPIC_API_KEY")
    status = client.get("/settings/status", headers=admin).json()
    assert "anthropic_api_key_set" not in status and "is_configured" not in status
