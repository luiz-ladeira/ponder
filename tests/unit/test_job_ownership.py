"""LS-31. A job id is not an authorisation mechanism.

Progress, cancel and stream endpoints are keyed by a UUID, which is where an
ownership check is most often skipped: the identifier feels unguessable, so it
gets treated as a capability. It is not one. It is written to the browser's
network log, to the server's access log, and to any proxy in between, and the
record it opens holds the caller's provider API key.

Two properties are checked here, and they are independent:

* the record a job route returns carries no credential, whoever asks;
* a job belongs to the account that started it, and every other account —
  including one with no membership anywhere, and a pending account — gets the
  same 404 as for a job that does not exist.

The second is why the refusal is 404 and not 403: a 403 on a job id is a
confirmation that the id is real, which is the half of the answer an attacker
walking ids is looking for.
"""
from __future__ import annotations

import os
import tempfile

import pytest
from fastapi.testclient import TestClient

CALLER_KEY = "sk-ant-OWNERSHIPtestKEY000000000000"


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
            for name, email in (("One", "one@example.test"),
                                ("Two", "two@example.test")):
                c.post("/admin/users", headers=admin,
                       json={"name": name, "email": email,
                             "password": "memberpassword1", "role": "user"})
                c.patch("/admin/users/" + _uid(c, admin, email), headers=admin,
                        json={"password": "memberpassword1"})
            yield {
                "app": app_mod, "c": c, "admin": admin,
                "one": _login(c, "one@example.test", "memberpassword1"),
                "two": _login(c, "two@example.test", "memberpassword1"),
                "one_id": _uid(c, admin, "one@example.test"),
            }


def _login(c, email, password, **kw):
    r = c.post("/auth/login", json={"email": email, "password": password, **kw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _uid(c, admin, email):
    for u in c.get("/admin/overview", headers=admin).json()["users"]:
        if u["email"] == email:
            return u["id"]
    raise AssertionError(email)


def _job(world, owner_id):
    world["app"]._jobs["J1"] = {
        "status": "running", "progress": ["step one"], "evaluation_id": None,
        "error": None, "cancelled": False, "owner_id": owner_id,
        "api_key": CALLER_KEY, "model": "claude-x", "preset": "thorough",
    }
    return "J1"


# ── CS-04: the projection ────────────────────────────────────────────────────

def test_the_job_record_returned_holds_no_credential(world):
    jid = _job(world, world["one_id"])
    r = world["c"].get(f"/jobs/{jid}", headers=world["one"])
    assert r.status_code == 200, r.text
    assert CALLER_KEY not in r.text
    assert "api_key" not in r.json()
    assert set(r.json()) <= set(world["app"]._JOB_PUBLIC_FIELDS)


def test_the_projection_is_an_allowlist_not_a_deletion(world):
    """A field nobody anticipated must be absent by default.

    The distinction is the whole point: a deny-list has to be edited by
    whoever adds the next credential to a job record, and they will not.
    """
    jid = _job(world, world["one_id"])
    world["app"]._jobs[jid]["provider_refresh_token"] = "SEEDED-refresh-0001"
    r = world["c"].get(f"/jobs/{jid}", headers=world["one"])
    assert "SEEDED-refresh-0001" not in r.text
    assert "provider_refresh_token" not in r.json()


# ── the owner check ──────────────────────────────────────────────────────────

@pytest.mark.parametrize("method,suffix", [
    ("GET", ""), ("GET", "/stream"), ("POST", "/cancel"),
])
def test_another_account_gets_404_on_someone_elses_job(world, method, suffix):
    jid = _job(world, world["one_id"])
    r = world["c"].request(method, f"/jobs/{jid}{suffix}", headers=world["two"])
    assert r.status_code == 404, (method, suffix, r.status_code, r.text)


def test_the_refusal_is_the_same_for_a_real_and_an_invented_id(world):
    jid = _job(world, world["one_id"])
    mine = world["c"].get(f"/jobs/{jid}", headers=world["two"])
    invented = world["c"].get("/jobs/does-not-exist", headers=world["two"])
    assert mine.status_code == invented.status_code == 404
    assert mine.json() == invented.json()


def test_a_job_with_no_owner_is_refused_including_to_an_admin(world):
    """A missing owner is deny, not 'anybody'.

    A record written outside a request has no owner to compare against. Taking
    that as permission is how a route that forgot to record one becomes open.
    """
    world["app"]._jobs["ORPHAN"] = {"status": "running", "progress": [],
                                    "owner_id": None}
    for who in ("one", "two", "admin"):
        r = world["c"].get("/jobs/ORPHAN", headers=world[who])
        assert r.status_code == 404, (who, r.status_code)


def test_an_unauthenticated_caller_gets_401_not_the_record(world):
    jid = _job(world, world["one_id"])
    r = world["c"].get(f"/jobs/{jid}")
    assert r.status_code == 401
    assert CALLER_KEY not in r.text


def test_the_owner_may_cancel_and_a_stranger_may_not(world):
    jid = _job(world, world["one_id"])
    assert world["c"].post(f"/jobs/{jid}/cancel",
                           headers=world["two"]).status_code == 404
    assert world["app"]._jobs[jid]["cancelled"] is False
    assert world["c"].post(f"/jobs/{jid}/cancel",
                           headers=world["one"]).status_code == 200
    assert world["app"]._jobs[jid]["cancelled"] is True


def test_every_job_creating_route_stamps_an_owner(world):
    """The stamp is on insertion, so no creation site can forget it.

    Asserted against the registry type rather than against each route, because
    the five creation sites live in two modules and the sixth will be written
    by somebody who has not read this file.
    """
    from backend.api.caller_key import CURRENT_USER_ID
    reg = type(world["app"]._jobs)()
    token = CURRENT_USER_ID.set("u-42")
    try:
        reg["x"] = {"status": "queued"}
    finally:
        CURRENT_USER_ID.reset(token)
    assert reg["x"]["owner_id"] == "u-42"
    reg["y"] = {"status": "queued"}          # outside any request
    assert reg["y"]["owner_id"] is None


def test_the_aop_lane_writes_into_the_same_stamped_registry(world):
    """The AOP router is handed this mapping, so it inherits the stamp."""
    assert isinstance(world["app"]._jobs, world["app"]._JobRegistry)
    assert isinstance(world["app"]._download_jobs, world["app"]._JobRegistry)


def test_the_download_stream_is_owner_checked_too(world):
    world["app"]._download_jobs["D1"] = {
        "status": "running", "progress": [], "result": None,
        "owner_id": world["one_id"]}
    r = world["c"].get("/aopwiki/download/D1/stream", headers=world["two"])
    assert r.status_code in (403, 404), r.status_code


# ── the platform status list: a run belongs to its project ───────────────────

def test_members_see_a_running_job_with_who_and_where_and_others_do_not(world):
    c, admin = world["c"], world["admin"]
    root = _uid(c, admin, "root@example.test")
    two_id = _uid(c, admin, "two@example.test")
    pid = c.post("/admin/projects", headers=admin,
                 json={"name": "Liver AOPs", "owner_id": root}).json()["id"]
    for uid in (world["one_id"], two_id):
        c.post(f"/admin/projects/{pid}/members", headers=admin,
               json={"user_id": uid, "rights": "full"})
    # a third account that is in no project
    c.post("/admin/users", headers=admin,
           json={"name": "Three", "email": "three@example.test",
                 "password": "memberpassword1", "role": "user"})
    c.patch("/admin/users/" + _uid(c, admin, "three@example.test"), headers=admin,
            json={"password": "memberpassword1"})
    three = _login(c, "three@example.test", "memberpassword1")

    jid = _job(world, world["one_id"])
    world["app"]._jobs[jid].update(project_id=pid, kind="reassess",
                                   started_at=__import__("time").time())

    mine = c.get("/jobs", headers=world["one"]).json()["jobs"]
    peer = c.get("/jobs", headers=world["two"]).json()["jobs"]
    assert [j["id"] for j in mine] == [jid] and mine[0]["mine"] is True
    assert [j["id"] for j in peer] == [jid]
    assert peer[0]["mine"] is False
    assert peer[0]["started_by"] == "One" and peer[0]["project_name"] == "Liver AOPs"
    assert peer[0]["kind"] == "reassess"
    assert CALLER_KEY not in str(peer) and "progress" not in peer[0]
    assert c.get("/jobs", headers=three).json()["jobs"] == []


def test_signing_out_aborts_the_users_running_jobs_and_only_theirs(world):
    c = world["c"]
    mine = _job(world, world["one_id"])
    world["app"]._jobs["J2"] = {"status": "running", "progress": [], "error": None,
                                "cancelled": False, "evaluation_id": None,
                                "owner_id": _uid(c, world["admin"], "two@example.test")}
    assert c.post("/auth/logout", headers=world["one"]).status_code == 200
    assert world["app"]._jobs[mine]["cancelled"] is True
    assert world["app"]._jobs[mine]["status"] == "cancelled"
    assert world["app"]._jobs["J2"]["status"] == "running"


def test_the_average_time_counts_only_completed_assessments(world):
    """Only a stored run carries a duration; the average ignores everything else."""
    import json
    c = world["c"]
    app = world["app"]
    assert c.get("/jobs", headers=world["admin"]).json()["avg_seconds"] is None
    con = app._store.conn
    for i, d in enumerate((600.0, 1200.0, None)):
        payload = {"duration_seconds": d} if d is not None else {}
        con.execute(
            "INSERT INTO evaluations (id, ker_id, version, snapshot_ver, payload, created_at) "
            "VALUES (?, ?, 1, 's', ?, now())", [f"T{i}", f"K{i}", json.dumps(payload)])
    body = c.get("/jobs", headers=world["admin"]).json()
    assert body["n_timed"] == 2 and body["avg_seconds"] == 900.0


def _reassess(world, monkeypatch, eval_id, *, cancel=False):
    import asyncio

    import backend.assessment as assessment
    app = world["app"]
    monkeypatch.setattr(assessment, "derive_ratings", lambda record, **_k: None)
    monkeypatch.setattr(assessment, "run_topics", lambda record, **_k: None)
    app._jobs["R1"] = {"status": "queued", "progress": [], "error": None,
                       "cancelled": cancel, "evaluation_id": eval_id}
    asyncio.run(app._run_reassess_job("R1", eval_id))
    return app._store.get_evaluation(eval_id).duration_seconds


def test_a_completed_reassessment_replaces_the_stored_duration(world, monkeypatch):
    from tests.unit.test_statement_bank import _record
    store = world["app"]._store
    rec = _record("EV-D", "1688")
    rec.duration_seconds = 9999.0
    store.save_evaluation(rec)
    new = _reassess(world, monkeypatch, "EV-D")
    assert new is not None and new < 60
    avg = world["c"].get("/jobs", headers=world["admin"]).json()
    assert avg["n_timed"] == 1 and avg["avg_seconds"] == round(new, 1)


def test_a_cancelled_reassessment_keeps_the_old_duration(world, monkeypatch):
    from tests.unit.test_statement_bank import _record
    rec = _record("EV-E", "1688")
    rec.duration_seconds = 500.0
    world["app"]._store.save_evaluation(rec)
    assert _reassess(world, monkeypatch, "EV-E", cancel=True) == 500.0


# ── a run's address survives a restart (#/run/<job id>) ──────────────────────

def _finished_then_restarted(world, monkeypatch):
    """One's reassessment runs to the end; then the in-memory registry is lost."""
    import asyncio

    import backend.assessment as assessment
    from tests.unit.test_statement_bank import _record
    app = world["app"]
    app._store.save_evaluation(_record("EV-R", "1688"))
    monkeypatch.setattr(assessment, "derive_ratings", lambda record, **_k: None)
    monkeypatch.setattr(assessment, "run_topics", lambda record, **_k: None)
    app._jobs["R1"] = {"status": "queued", "progress": [], "error": None,
                       "cancelled": False, "evaluation_id": "EV-R",
                       "owner_id": world["one_id"]}
    asyncio.run(app._run_reassess_job("R1", "EV-R"))
    assert app._jobs["R1"]["status"] == "done"
    eval_id = app._jobs["R1"]["evaluation_id"]
    app._jobs.clear()                       # the server restarted
    return "R1", eval_id


def test_the_run_is_stored_under_its_job_id(world, monkeypatch):
    jid, _ = _finished_then_restarted(world, monkeypatch)
    rows = world["app"]._store.conn.execute(
        "SELECT run_id, status FROM run_usage WHERE user_id=?",
        [world["one_id"]]).fetchall()
    assert rows == [(jid, "done")]


def test_a_finished_job_is_found_after_a_restart_by_its_owner(world, monkeypatch):
    jid, eval_id = _finished_then_restarted(world, monkeypatch)
    for who in ("one", "admin"):
        r = world["c"].get(f"/jobs/{jid}", headers=world[who])
        assert r.status_code == 200, (who, r.text)
        body = r.json()
        assert body["status"] == "done" and body["evaluation_id"] == eval_id
        assert body["kind"] == "reassess"
        assert set(body) <= set(world["app"]._JOB_PUBLIC_FIELDS)


def test_a_remembered_job_is_the_same_404_to_anyone_else(world, monkeypatch):
    jid, _ = _finished_then_restarted(world, monkeypatch)
    c = world["c"]
    theirs = c.get(f"/jobs/{jid}", headers=world["two"])
    invented = c.get("/jobs/never-was", headers=world["one"])
    assert theirs.status_code == invented.status_code == 404
    assert theirs.json() == invented.json()
    # Only the status read remembers it: there is nothing left to stream or stop.
    assert c.post(f"/jobs/{jid}/cancel", headers=world["one"]).status_code == 404
    assert c.get(f"/jobs/{jid}/stream", headers=world["one"]).status_code == 404


STARTED = "2026-12-01 12:00:00+00"
STARTED_EPOCH = 1796126400.0      # the same instant in epoch seconds


def _stored_run(world, run_id, *, user_id="one", kind="reassess", status="done",
                evaluation_id=None, aop_eval_id=None, ker_id=None):
    """A run_usage row for a job the registry no longer holds."""
    world["app"]._store.conn.execute(
        "INSERT INTO run_usage (run_id, kind, user_id, evaluation_id, aop_eval_id, "
        "ker_id, status, started_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [run_id, kind, world["one_id"] if user_id == "one" else user_id,
         evaluation_id, aop_eval_id, ker_id, status, STARTED])
    return run_id


def _remembered(world, run_id, who="one"):
    r = world["c"].get(f"/jobs/{run_id}", headers=world[who])
    assert r.status_code == 200, r.text
    return r.json()


def test_an_erased_owners_run_is_404_even_to_an_admin(world):
    jid = _stored_run(world, "R-ERASED", user_id=None)
    assert world["c"].get(f"/jobs/{jid}", headers=world["admin"]).status_code == 404


@pytest.mark.parametrize("status", ["failed", "cancelled"])
def test_an_unfinished_run_keeps_its_status_and_has_no_assessment(world, status):
    body = _remembered(world, _stored_run(world, "R-" + status, status=status))
    assert body["status"] == status and body["evaluation_id"] is None


def test_an_aop_derive_run_keeps_its_kind_and_aop(world):
    body = _remembered(world, _stored_run(world, "R-D", kind="aop_derive",
                                          aop_eval_id="AOPE-1"))
    assert body["kind"] == "aop_derive" and body["aop_eval_id"] == "AOPE-1"


def test_a_ker_evaluation_run_takes_the_registry_kind(world):
    alone = _remembered(world, _stored_run(world, "R-K", kind="ker_evaluation",
                                           ker_id="KER-1"))
    in_aop = _remembered(world, _stored_run(world, "R-AK", kind="ker_evaluation",
                                            ker_id="KER-1", aop_eval_id="AOPE-1"))
    assert alone["kind"] == "ker" and alone["aop_eval_id"] is None
    assert in_aop["kind"] == "aop_ker" and in_aop["aop_eval_id"] == "AOPE-1"


def test_started_at_is_epoch_seconds(world):
    started = _remembered(world, _stored_run(world, "R-T"))["started_at"]
    assert isinstance(started, (int, float))
    assert started == pytest.approx(STARTED_EPOCH, abs=1)
