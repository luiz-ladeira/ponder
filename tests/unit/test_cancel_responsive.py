"""Cancelling a running job is immediate, and the API stays responsive meanwhile.

The defect: the re-assessment job ran its model passes (``derive_ratings``,
``run_topics``) directly inside an ``async def``, so every one of those
synchronous calls held the event loop. While one was in flight nothing else was
served, not the cancel request, not the status poll, not any page. After the
user pressed stop the job also overwrote its own "cancelled" status with "done"
and saved a half-run record.

Everything is offline: the model passes are fakes held "in flight" with a
``threading.Event``. The fake never returns until the test lets it, so a loop
that is blocked by it shows up as a request that does not come back.
"""
from __future__ import annotations

import os
import tempfile
import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.agent.cancellation import JobCancelled

FIXTURES = Path(__file__).parent.parent / "fixtures" / "aop"
FAST = 1.0          # seconds: "at once", with room for a slow CI machine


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

        async def _no_preflight():
            return None
        monkeypatch.setattr("backend.api.source_preflight.preflight_sources",
                            _no_preflight)
        with TestClient(app_mod.app) as c:
            r = c.post("/auth/login", json={"email": "root@example.test",
                                            "password": "seededadminpassword"})
            assert r.status_code == 200, r.text
            headers = {"Authorization": f"Bearer {r.json()['token']}"}
            # No installation key exists: a run is charged to its caller's own.
            k = c.post("/auth/api-key", headers=headers,
                       json={"api_key": "sk-test-own", "remember": False})
            assert k.status_code == 200, k.text
            yield app_mod, c, headers


class _Held:
    """A fake model call that stays in flight until the test releases it."""

    def __init__(self) -> None:
        self.started = threading.Event()
        self.release = threading.Event()
        self.calls = 0

    def call(self) -> None:
        self.calls += 1
        self.started.set()
        # Safety net: a loop-blocking bug must fail the test, not hang it.
        self.release.wait(timeout=20)


def _post_in_thread(c, url, headers):
    """The job routes return only when the background task is over."""
    out = {}
    t = threading.Thread(
        target=lambda: out.update(r=c.post(url, headers=headers)), daemon=True)
    t.start()
    return t, out


def _find_job(app_mod, kind_key):
    deadline = time.time() + 5
    while time.time() < deadline:
        for jid, job in list(app_mod._jobs.items()):
            if kind_key(job):
                return jid
        time.sleep(0.02)
    raise AssertionError("job was not created")


def _timed(fn):
    t0 = time.perf_counter()
    r = fn()
    return r, time.perf_counter() - t0


def _assert_cancel_is_immediate(app_mod, c, headers, job_id, held, thread, out):
    assert held.started.wait(5), ("the fake model call never started", app_mod._jobs[job_id].get("error"))
    # (2) other requests are served while the call is in flight
    r, dt = _timed(lambda: c.get(f"/jobs/{job_id}", headers=headers))
    assert r.status_code == 200 and dt < FAST, (r.status_code, dt)
    r, dt = _timed(lambda: c.get("/jobs", headers=headers))
    assert r.status_code == 200 and dt < FAST, (r.status_code, dt)
    # (1) cancel returns at once
    r, dt = _timed(lambda: c.post(f"/jobs/{job_id}/cancel", headers=headers))
    assert r.status_code == 200 and dt < FAST, (r.status_code, dt)
    r, dt = _timed(lambda: c.get(f"/jobs/{job_id}", headers=headers))
    assert dt < FAST and r.json()["status"] == "cancelled"
    # (3) the held call returns; the job stops and stays cancelled
    held.release.set()
    thread.join(10)
    assert not thread.is_alive()
    assert app_mod._jobs[job_id]["status"] == "cancelled"


def test_reassess_cancel_is_immediate_and_api_stays_responsive(world, monkeypatch):
    app_mod, c, headers = world
    held = _Held()
    later_calls = []

    from backend.models.evaluation import EvaluationRecord
    from backend.models.xsd_types import KERStructure, KeyEventStructure

    def _ke(n):
        return KeyEventStructure(id=f"ke-{n}", title=f"Key event {n}",
                                 short_name=f"KE{n}", description="-")
    pid = c.post("/admin/projects", headers=headers, json={"name": "P"}).json()["id"]
    app_mod._store.save_evaluation(EvaluationRecord(
        id="E1", ker_id="302", version=1, aop_wiki_snapshot_version="test",
        ker_structure=KERStructure(id="302", upstream_ke_id="ke-up",
                                   downstream_ke_id="ke-dn"),
        upstream_ke=_ke("up"), downstream_ke=_ke("dn")), project_id=pid)
    monkeypatch.setattr(app_mod._store, "update_evaluation",
                        lambda rec: later_calls.append("saved"))
    monkeypatch.setattr("backend.assessment.derive_ratings",
                        lambda *a, **k: held.call())
    monkeypatch.setattr("backend.assessment.run_topics",
                        lambda *a, **k: later_calls.append("topics"))

    t, out = _post_in_thread(c, "/evaluation/E1/reassess", headers)
    job_id = _find_job(app_mod, lambda j: j.get("evaluation_id") == "E1")
    _assert_cancel_is_immediate(app_mod, c, headers, job_id, held, t, out)
    assert later_calls == [], "a cancelled re-assessment started more work or saved"
    assert held.calls == 1


def test_aop_ker_job_cancel_is_immediate_and_api_stays_responsive(world, monkeypatch):
    from backend.agent import aop_orchestrator as orch
    from backend.sources.aopwiki import AopWikiSnapshot, fetch_aop
    from backend.store.aop_db import AopStore

    app_mod, c, headers = world
    snap = AopWikiSnapshot(FIXTURES / "two_ker_aop.xml")
    record = orch.build_record_from_structure(fetch_aop("42", snap), snapshot=snap)
    AopStore(app_mod._store).save(record)
    from backend.store import entities_db
    pid = c.post("/admin/projects", headers=headers, json={"name": "P"}).json()["id"]
    entities_db.add_item_to_project(app_mod._store.conn, project_id=pid,
                                    kind="aop_eval", item_id=record.id,
                                    allow_share=True)
    ker_id = record.ker_links[0].ker_id
    held = _Held()

    async def fake_pipeline(job_id, req):
        # The /evaluate pipeline: the model call runs off the event loop.
        import asyncio
        await asyncio.to_thread(held.call)

    monkeypatch.setattr(app_mod, "_run_evaluation_job", fake_pipeline)
    t, out = _post_in_thread(
        c, f"/aop/{record.id}/ker/{ker_id}/evaluate",
        {**headers, "X-Ponder-Project": pid})
    job_id = _find_job(app_mod, lambda j: j.get("aop_eval_id") == record.id)
    # The assessment is placed like a panel-started one: in the caller's project.
    assert app_mod._jobs[job_id]["project_id"] == pid
    _assert_cancel_is_immediate(app_mod, c, headers, job_id, held, t, out)
    assert held.calls == 1


# ── /evaluate: a cancelled run is not overwritten by "done" ───────────────────

def _seed_evaluation(app_mod, c, headers):
    from backend.models.evaluation import EvaluationRecord
    from backend.models.xsd_types import KERStructure, KeyEventStructure

    def _ke(n):
        return KeyEventStructure(id=f"ke-{n}", title=f"Key event {n}",
                                 short_name=f"KE{n}", description="-")
    pid = c.post("/admin/projects", headers=headers, json={"name": "P"}).json()["id"]
    ker = KERStructure(id="302", upstream_ke_id="ke-up", downstream_ke_id="ke-dn")
    rec = EvaluationRecord(
        id="E1", ker_id="302", version=1, aop_wiki_snapshot_version="test",
        ker_structure=ker, upstream_ke=_ke("up"), downstream_ke=_ke("dn"))
    app_mod._store.save_evaluation(rec, project_id=pid)
    return pid, rec


def _new_job(app_mod, c, headers, **extra):
    job_id = "J-" + str(time.time_ns())
    extra.setdefault("owner_id", c.get("/auth/me", headers=headers).json()["id"])
    app_mod._jobs[job_id] = {"status": "queued", "progress": [], "error": None,
                             "evaluation_id": None, "cancelled": False, **extra}
    return job_id


def _run_on_app_loop(c, fn, *args):
    t = threading.Thread(target=lambda: c.portal.call(fn, *args), daemon=True)
    t.start()
    return t


def test_evaluate_cancelled_during_assess_stays_cancelled_and_saves_nothing(
        world, monkeypatch):
    app_mod, c, headers = world
    _pid, rec = _seed_evaluation(app_mod, c, headers)
    held = _Held()
    saved = []

    monkeypatch.setattr(app_mod, "_resolve_ker_inputs",
                        lambda req, mint=False: (rec.ker_structure, rec.upstream_ke,
                                                 rec.downstream_ke, "999"))
    monkeypatch.setattr(app_mod, "search_articles",
                        lambda *a, **k: ([], [], 0))

    async def fake_fetch(*a, **k):
        from backend.retrieval.fulltext import FetchResult
        return FetchResult()
    monkeypatch.setattr("backend.retrieval.fulltext.fetch_full_texts", fake_fetch)

    def fake_assess(self, record, **kw):
        held.call()                      # in flight; returns quietly on cancel
        return record
    monkeypatch.setattr("backend.assessment.assessor.KERAssessor.assess", fake_assess)
    monkeypatch.setattr(app_mod._store, "save_evaluation",
                        lambda *a, **k: saved.append("saved"))
    monkeypatch.setattr("backend.assessment.assessor.KERAssessor.match_claims",
                        lambda *a, **k: saved.append("matched"))

    job_id = _new_job(app_mod, c, headers, project_id=None)
    req = app_mod.KerRequest(ker_id="999", search_query="x y", force_new=True)
    t = _run_on_app_loop(c, app_mod._evaluation_body, job_id, req)
    _assert_cancel_is_immediate(app_mod, c, headers, job_id, held, t, {})
    assert saved == [], "a cancelled run was saved or matched"


# ── retry-unread: a cancelled retry stays cancelled ───────────────────────────

def test_retry_unread_cancelled_stays_cancelled_and_saves_nothing(world, monkeypatch):
    app_mod, c, headers = world
    _seed_evaluation(app_mod, c, headers)
    saved = []
    job_id = _new_job(app_mod, c, headers)

    monkeypatch.setattr("backend.retrieval.epmc.fetch_metadata_for_pmcids",
                        lambda pmcids: [])

    async def fake_fetch(*a, **k):
        # What the user's stop does, then fetch_full_texts returning early.
        app_mod._jobs[job_id]["cancelled"] = True
        app_mod._jobs[job_id]["status"] = "cancelled"
        from backend.retrieval.fulltext import FetchResult
        return FetchResult()
    monkeypatch.setattr("backend.retrieval.fulltext.fetch_full_texts", fake_fetch)
    monkeypatch.setattr(app_mod._store, "update_evaluation",
                        lambda rec: saved.append("saved"))

    c.portal.call(app_mod._run_retry_unread_job, job_id, "E1", ["PMC1"])
    assert app_mod._jobs[job_id]["status"] == "cancelled"
    assert saved == []


# ── AOP-Wiki download: the 50 MB download is off the event loop ───────────────

def test_aopwiki_download_does_not_block_the_api(world, monkeypatch):
    app_mod, c, headers = world
    held = _Held()
    loaded = []

    def fake_download(progress_cb=None):
        held.call()
        return {"ok": True, "path": "x"}
    monkeypatch.setattr(app_mod, "download_aopwiki_snapshot", fake_download)
    monkeypatch.setattr(app_mod, "_try_load_snapshot", lambda: loaded.append(1))

    t, _out = _post_in_thread(c, "/aopwiki/download", headers)
    assert held.started.wait(5)
    r, dt = _timed(lambda: c.get("/jobs", headers=headers))
    held.release.set()
    t.join(10)
    assert r.status_code == 200 and dt < FAST, (r.status_code, dt)
    assert loaded == [1]


# ── a model call in flight is abandoned at once, not waited for ───────────────

def test_reassess_cancel_abandons_a_model_call_in_flight(world, monkeypatch):
    """The fake call is never released before the job ends: the job must finish
    as cancelled without waiting for it, and save nothing."""
    from backend.llm_concurrency import gated_generate
    from backend.models.evaluation import EvaluationRecord
    from backend.models.xsd_types import KERStructure, KeyEventStructure
    from backend.run_usage import CURRENT_RUN

    app_mod, c, headers = world
    held = _Held()
    later_calls = []

    class _Models:
        def generate_content(self, **kw):
            held.call()                  # blocks until released (never, here)

    class _Client:
        models = _Models()

    def _ke(n):
        return KeyEventStructure(id=f"ke-{n}", title=f"Key event {n}",
                                 short_name=f"KE{n}", description="-")
    pid = c.post("/admin/projects", headers=headers, json={"name": "P"}).json()["id"]
    app_mod._store.save_evaluation(EvaluationRecord(
        id="E1", ker_id="302", version=1, aop_wiki_snapshot_version="test",
        ker_structure=KERStructure(id="302", upstream_ke_id="ke-up",
                                   downstream_ke_id="ke-dn"),
        upstream_ke=_ke("up"), downstream_ke=_ke("dn")), project_id=pid)
    monkeypatch.setattr(app_mod._store, "update_evaluation",
                        lambda rec: later_calls.append("saved"))
    monkeypatch.setattr("backend.assessment.run_topics",
                        lambda *a, **k: later_calls.append("topics"))

    def fake_derive(*a, **k):
        client = _Client()
        client.meter = CURRENT_RUN.get()     # what make_client does in a real run
        gated_generate(client, model="claude-haiku-5-5", contents="x")
        later_calls.append("derived")
    monkeypatch.setattr("backend.assessment.derive_ratings", fake_derive)

    t, out = _post_in_thread(c, "/evaluation/E1/reassess", headers)
    job_id = _find_job(app_mod, lambda j: j.get("evaluation_id") == "E1")
    assert held.started.wait(5)
    r, dt = _timed(lambda: c.post(f"/jobs/{job_id}/cancel", headers=headers))
    assert r.status_code == 200 and dt < FAST
    t.join(FAST + 1)                      # the held call is still NOT released
    assert not t.is_alive(), "the job waited for the in-flight model call"
    assert app_mod._jobs[job_id]["status"] == "cancelled"
    held.release.set()
    time.sleep(0.3)
    assert later_calls == [], "a cancelled job saved or went on"


# ── /evaluate: a stop after the last stage is not turned into "done" ──────────
#
# The pipeline checked the flag after assess() and again before the coverage
# audit, then ran the audit (a PubMed request), the save and the claim matching
# with no check, and ended by setting the status to "done" whatever it was. A
# stop pressed in that window showed "cancelled", and a moment later the run
# saved its assessment, attached it to the AOP and read "done".

def _late_window_world(app_mod, c, headers, monkeypatch, saved):
    _pid, rec = _seed_evaluation(app_mod, c, headers)
    monkeypatch.setattr(app_mod, "_resolve_ker_inputs",
                        lambda req, mint=False: (rec.ker_structure, rec.upstream_ke,
                                                 rec.downstream_ke, "999"))
    monkeypatch.setattr(app_mod, "search_articles", lambda *a, **k: ([], [], 0))

    async def fake_fetch(*a, **k):
        from backend.retrieval.fulltext import FetchResult
        return FetchResult()
    monkeypatch.setattr("backend.retrieval.fulltext.fetch_full_texts", fake_fetch)
    monkeypatch.setattr("backend.assessment.assessor.KERAssessor.assess",
                        lambda self, record, **kw: record)
    monkeypatch.setattr(app_mod._store, "save_evaluation",
                        lambda *a, **k: saved.append("saved"))


def test_evaluate_cancelled_during_coverage_audit_saves_nothing(world, monkeypatch):
    app_mod, c, headers = world
    held, saved = _Held(), []
    _late_window_world(app_mod, c, headers, monkeypatch, saved)
    monkeypatch.setattr("backend.assessment.assessor.KERAssessor.match_claims",
                        lambda *a, **k: saved.append("matched"))
    monkeypatch.setattr("backend.retrieval.pubmed_coverage.audit_coverage",
                        lambda *a, **k: held.call())

    job_id = _new_job(app_mod, c, headers, project_id=None)
    req = app_mod.KerRequest(ker_id="999", search_query="x y", force_new=True)
    t = _run_on_app_loop(c, app_mod._evaluation_body, job_id, req)
    _assert_cancel_is_immediate(app_mod, c, headers, job_id, held, t, {})
    assert saved == [], "a run stopped during the coverage audit was saved"


def test_evaluate_cancelled_during_claim_matching_does_not_become_done(world, monkeypatch):
    app_mod, c, headers = world
    held, saved = _Held(), []
    _late_window_world(app_mod, c, headers, monkeypatch, saved)
    monkeypatch.setattr("backend.retrieval.pubmed_coverage.audit_coverage",
                        lambda *a, **k: type("C", (), {"identified": None, "error": ""})())
    monkeypatch.setattr("backend.assessment.assessor.KERAssessor.match_claims",
                        lambda *a, **k: held.call())

    job_id = _new_job(app_mod, c, headers, project_id=None)
    req = app_mod.KerRequest(ker_id="999", search_query="x y", force_new=True)
    t = _run_on_app_loop(c, app_mod._evaluation_body, job_id, req)
    _assert_cancel_is_immediate(app_mod, c, headers, job_id, held, t, {})
    assert app_mod._jobs[job_id]["status"] == "cancelled"
