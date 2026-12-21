"""A New KER assessment started from an AOP attaches itself to the AOP on completion.

``KerRequest.aop_eval_id`` carries the AOP; the job attaches the finished
evaluation to that AOP's link through ``attach_ker_evaluation``. The existing
``POST /aop/{id}/ker/{k}/evaluate`` route and ``run_ker_in_aop`` are untouched.
Offline: no model, no network.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi import HTTPException

from backend.agent import aop_orchestrator as orch
from backend.models.aop import LinkStatus
from backend.sources.aopwiki import AopWikiSnapshot, fetch_aop
from backend.store import entities_db
from backend.store.aop_db import AopStore
from tests.unit.test_aop_layer import _child_record

FIXTURES = Path(__file__).parent.parent / "fixtures" / "aop"


@pytest.fixture()
def api_app(tmp_path, monkeypatch):
    monkeypatch.setenv("PONDER_DATA_DIR", str(tmp_path))
    from backend.api import app as module
    from backend.store import CausalityStore
    s = CausalityStore(str(tmp_path / "t.duckdb"))
    monkeypatch.setattr(module, "_store", s)
    yield module
    s.close()


@pytest.fixture()
def record(api_app):
    snap = AopWikiSnapshot(FIXTURES / "two_ker_aop.xml")
    rec = orch.build_record_from_structure(fetch_aop("42", snap), snapshot=snap)
    AopStore(api_app._store).save(rec)
    return rec


def _job(api_app, job_id="j1"):
    api_app._jobs[job_id] = {"status": "running", "progress": []}
    return job_id


def test_the_request_accepts_an_aop_and_defaults_to_none(api_app):
    assert api_app.KerRequest(ker_id="1688").aop_eval_id is None
    assert api_app.KerRequest(ker_id="1688", aop_eval_id="abc").aop_eval_id == "abc"


async def test_a_completed_job_attaches_the_evaluation_to_the_link(api_app, record):
    link = record.ker_links[0]
    up, dn = record.ke(link.upstream_ke_id), record.ke(link.downstream_ke_id)
    child = _child_record(link.ker_id, up, dn)
    api_app._store.save_evaluation(child)
    req = api_app.KerRequest(ker_id=link.ker_id, aop_eval_id=record.id)
    job_id = _job(api_app)

    await api_app._attach_to_aop(job_id, req, child.id)

    again = AopStore(api_app._store).get(record.id).link(link.ker_id)
    assert again.status is LinkStatus.DONE and again.evaluation_id == child.id
    assert again.ratings["biological_plausibility"] == "High"
    assert "Attached to the AOP." in api_app._jobs[job_id]["progress"]


async def test_a_failed_attach_is_reported_on_the_job(api_app, record):
    req = api_app.KerRequest(ker_id=record.ker_links[0].ker_id, aop_eval_id=record.id)
    job_id = _job(api_app)
    await api_app._attach_to_aop(job_id, req, "no-such-evaluation")
    # attach_ker_evaluation marks the link failed rather than raising for a
    # missing evaluation; an unknown AOP raises and the job says so.
    assert (AopStore(api_app._store).get(record.id).link(req.ker_id).status
            is LinkStatus.FAILED)
    gone = api_app.KerRequest(ker_id=req.ker_id, aop_eval_id="no-such-aop")
    await api_app._attach_to_aop(job_id, gone, "x")
    assert any("could not be attached" in line
               for line in api_app._jobs[job_id]["progress"])


def test_start_refuses_an_unknown_aop_or_relationship(api_app, record):
    with pytest.raises(HTTPException) as unknown:
        api_app._require_aop_link(
            api_app.KerRequest(ker_id="1688", aop_eval_id="nope"), None)
    assert unknown.value.status_code == 404
    with pytest.raises(HTTPException) as missing:
        api_app._require_aop_link(
            api_app.KerRequest(ker_id="not-in-this-aop", aop_eval_id=record.id), None)
    assert missing.value.status_code == 422
    api_app._require_aop_link(
        api_app.KerRequest(ker_id=record.ker_links[0].ker_id, aop_eval_id=record.id),
        None)


def test_start_refuses_an_aop_outside_the_callers_projects(api_app, record):
    store = api_app._store
    entities_db.add_item_to_project(store.conn, project_id="p1", kind="aop_eval",
                                    item_id=record.id, added_by=None)
    req = api_app.KerRequest(ker_id=record.ker_links[0].ker_id, aop_eval_id=record.id)
    api_app._require_aop_link(req, ["p1"])
    with pytest.raises(HTTPException) as foreign:
        api_app._require_aop_link(req, ["p2"])
    assert foreign.value.status_code == 404
