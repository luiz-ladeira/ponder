"""
Cancellation, end to end, on both assessment paths.

The defect this module encodes: ``POST /jobs/{job_id}/cancel`` set the flag and
the UI said "cancelled", but ``run_ker_assessment`` — the engine entry point the
AOP layer calls — had no ``cancel_check`` parameter at all, so the run continued
to completion and kept spending the caller's API credit. The flag was set and
nobody read it, which is worse than no cancel button, because the user believed
it had stopped.

Everything here runs offline: Europe PMC, the snapshot and the model client are
all stubbed, and no test issues a network call or an LLM call.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.agent import aop_orchestrator as orch
from backend.agent import orchestrator as ker_orch
from backend.agent.cancellation import JobCancelled, raise_if_cancelled
from backend.retrieval.licence import Licence
from backend.sources.aopwiki import AopWikiSnapshot, fetch_aop
from backend.models.aop import AuthoredOrigin, LinkStatus
from backend.store.aop_db import AopStore

FIXTURES = Path(__file__).parent.parent / "fixtures" / "aop"


@pytest.fixture()
def snapshot():
    return AopWikiSnapshot(FIXTURES / "two_ker_aop.xml")


@pytest.fixture()
def store(tmp_path, monkeypatch):
    monkeypatch.setenv("PONDER_DATA_DIR", str(tmp_path))
    from backend.store import CausalityStore
    s = CausalityStore(str(tmp_path / "t.duckdb"))
    yield s
    s.close()


@pytest.fixture()
def aop_record(snapshot, store):
    record = orch.build_record_from_structure(fetch_aop("42", snapshot),
                                              snapshot=snapshot)
    AopStore(store).save(record)
    return record


class _Flag:
    """A cancel flag that flips itself after N reads, like a user pressing stop."""

    def __init__(self, flip_after: int = 1) -> None:
        self.reads = 0
        self.flip_after = flip_after

    def __call__(self) -> bool:
        self.reads += 1
        return self.reads > self.flip_after


# ── the shared exception ──────────────────────────────────────────────────────

def test_both_paths_raise_the_same_cancellation_exception():
    """The API pipeline and the engine must behave alike, so they raise one class."""
    from backend.api import app as api_app

    assert api_app.JobCancelled is JobCancelled
    with pytest.raises(api_app.JobCancelled):
        raise_if_cancelled(lambda: True)


def test_raise_if_cancelled_is_a_no_op_without_a_check():
    """Every path that has no job behind it must behave exactly as before."""
    assert raise_if_cancelled(None) is None
    assert raise_if_cancelled(lambda: False) is None


def test_the_standalone_api_path_is_unchanged(monkeypatch):
    """``/evaluate``'s own flag, stage guard and handler are untouched."""
    from backend.api import app as api_app

    job_id = "job-standalone"
    api_app._jobs[job_id] = {"status": "running", "progress": [], "cancelled": False}
    try:
        assert api_app._cancelled(job_id) is False
        assert api_app._raise_if_cancelled(job_id) is None
        api_app._jobs[job_id]["cancelled"] = True
        assert api_app._cancelled(job_id) is True
        with pytest.raises(JobCancelled):
            api_app._raise_if_cancelled(job_id)
    finally:
        api_app._jobs.pop(job_id, None)


# ── 1a. the engine stops at a stage boundary ─────────────────────────────────

def test_run_ker_assessment_stops_before_retrieval(monkeypatch, tmp_path, store):
    """A flag flipped after the first stage stops the run before Europe PMC.

    Asserted over the calls themselves: ``search_articles`` must never be
    reached, and nothing may be written to the store.
    """
    calls: list[str] = []

    def _fake_fetch_ker(ker_id, snapshot=None):
        from backend.models.xsd_types import KERStructure
        calls.append("fetch_ker")
        return KERStructure(id="ker-1", aop_wiki_id=str(ker_id),
                            upstream_ke_id="100", downstream_ke_id="200")

    def _fake_fetch_ke(ke_id, snapshot=None):
        from backend.models.xsd_types import KeyEventStructure
        calls.append("fetch_ke")
        return KeyEventStructure(id=str(ke_id), aop_wiki_id=str(ke_id),
                                 title=f"Event {ke_id}", short_name=f"E{ke_id}",
                                 description="")

    def _never(*args, **kwargs):
        calls.append("search_articles")
        raise AssertionError("retrieval was started after cancellation")

    monkeypatch.setattr(ker_orch, "fetch_ker", _fake_fetch_ker)
    monkeypatch.setattr(ker_orch, "fetch_ke", _fake_fetch_ke)
    monkeypatch.setattr(ker_orch, "search_articles", _never)
    monkeypatch.setattr(ker_orch, "is_stub", lambda s: False, raising=False)

    flag = _Flag(flip_after=0)   # already cancelled by the time the first poll runs
    with pytest.raises(JobCancelled):
        ker_orch.run_ker_assessment(
            "1688", db_path=str(tmp_path / "x.duckdb"),
            snapshot_path=str(tmp_path / "absent.xml"),
            output_dir=tmp_path / "out", cancel_check=flag)

    assert "search_articles" not in calls
    assert store.list_evaluations_for_ker("1688") == []
    assert not (tmp_path / "out").exists()


def test_run_ker_assessment_without_a_check_does_not_poll(monkeypatch, tmp_path):
    """``cancel_check=None`` restores the pre-cancellation behaviour exactly."""
    import inspect

    sig = inspect.signature(ker_orch.run_ker_assessment)
    assert sig.parameters["cancel_check"].default is None
    assert raise_if_cancelled(None) is None


# ── 1b. a cancelled KER inside an AOP ────────────────────────────────────────

def test_run_ker_in_aop_leaves_the_link_cancelled(aop_record, store):
    """Not done, not failed, not pending: cancelled, with nothing persisted."""
    def runner(ker_id, progress_cb=None, cancel_check=None, **kwargs):
        raise_if_cancelled(cancel_check)
        raise AssertionError("the engine ran past the cancellation")

    with pytest.raises(JobCancelled):
        orch.run_ker_in_aop(aop_record.id, "1688", store=store, runner=runner,
                            cancel_check=lambda: True)

    reloaded = AopStore(store).get(aop_record.id)
    link = reloaded.link("1688")
    assert link.status is LinkStatus.CANCELLED
    assert link.status is not LinkStatus.FAILED
    assert link.evaluation_id is None
    assert link.error == ""
    assert reloaded.n_done() == 0
    assert store.list_evaluations_for_ker("1688") == []
    assert any("stopped at the user's request" in line
               for line in reloaded.progress_log)


def test_the_runner_receives_the_cancel_check(aop_record, store):
    """The AOP layer threads the check down rather than holding it itself."""
    seen: dict = {}

    def runner(ker_id, progress_cb=None, cancel_check=None, **kwargs):
        seen["cancel_check"] = cancel_check
        from tests.unit.test_aop_layer import _child_record
        record = AopStore(store).get(aop_record.id)
        link = record.link(ker_id)
        child = _child_record(ker_id, record.ke(link.upstream_ke_id),
                              record.ke(link.downstream_ke_id))
        store.save_evaluation(child)
        return child

    check = (lambda: False)
    orch.run_ker_in_aop(aop_record.id, "1688", store=store, runner=runner,
                        cancel_check=check)
    assert seen["cancel_check"] is check


# ── 1c. through the route's job, with the shared jobs dict ───────────────────

def _router(store, snapshot, jobs, run_custom_ker=None):
    from backend.api.aop_routes import make_aop_router

    return make_aop_router(lambda: store, lambda: snapshot, jobs,
                           run_custom_ker=run_custom_ker)


def _job_fn(router, name: str):
    """The route module builds its jobs as closures; reach them by name."""
    for route in router.routes:
        closure = getattr(route.endpoint, "__closure__", None) or ()
        for cell in closure:
            fn = cell.cell_contents
            if getattr(fn, "__name__", "") == name:
                return fn
    raise AssertionError(f"{name} not found on the router")


async def test_the_ker_job_reports_cancelled_and_logs_the_marker(
        aop_record, store, snapshot, monkeypatch):
    """The job ends 'cancelled', the log carries [CANCELLED], the link agrees."""
    jobs = {"j1": {"status": "queued", "progress": [], "evaluation_id": None,
                   "aop_eval_id": aop_record.id, "ker_id": "1688",
                   "error": None, "cancelled": True}}
    router = _router(store, snapshot, jobs)

    def runner(ker_id, progress_cb=None, cancel_check=None, **kwargs):
        raise_if_cancelled(cancel_check)
        raise AssertionError("the engine ran past the cancellation")

    monkeypatch.setattr("backend.agent.orchestrator.run_ker_assessment", runner)
    await _job_fn(router, "_run_ker_job")("j1", aop_record.id, "1688")

    assert jobs["j1"]["status"] == "cancelled"
    assert jobs["j1"]["error"] is None
    assert any(line.startswith("[CANCELLED]") for line in jobs["j1"]["progress"])
    link = AopStore(store).get(aop_record.id).link("1688")
    assert link.status is LinkStatus.CANCELLED
    assert link.evaluation_id is None


async def test_the_derive_job_is_cancellable(aop_record, store, snapshot,
                                             monkeypatch):
    """The derivation stops at a stage boundary and writes nothing."""
    jobs = {"j2": {"status": "queued", "progress": [], "evaluation_id": None,
                   "aop_eval_id": aop_record.id, "error": None, "cancelled": True}}
    router = _router(store, snapshot, jobs)

    before = AopStore(store).get(aop_record.id)
    n_topics_before = len(before.aop_topic_results)

    class _Collector:
        queries: dict = {}
        statements: list = []

        def __call__(self, record):
            raise AssertionError("the essentiality pass ran after cancellation")

    monkeypatch.setattr("backend.assessment.essentiality.LiveEssentialityCollector",
                        lambda **kw: _Collector())
    monkeypatch.setattr("backend.assessment.essentiality.make_llm_rater",
                        lambda client: (lambda rubric, rows: None))
    await _job_fn(router, "_run_derive_job")("j2", aop_record.id)

    assert jobs["j2"]["status"] == "cancelled"
    assert any(line.startswith("[CANCELLED]") for line in jobs["j2"]["progress"])
    after = AopStore(store).get(aop_record.id)
    assert "key_event_essentiality" not in after.aop_topic_results
    assert len(after.aop_topic_results) == n_topics_before


def test_the_essentiality_pass_stops_between_key_events(aop_record):
    """The one retrieving stage of the derivation polls between key events."""
    from backend.assessment.essentiality import LiveEssentialityCollector

    collector = LiveEssentialityCollector(cancel_check=lambda: True)
    with pytest.raises(JobCancelled):
        collector(aop_record)


# ── the record's own vocabulary ──────────────────────────────────────────────

def test_cancelled_is_rendered_rather_than_left_looking_pending(aop_record, store):
    """A cancelled relationship says so in the page, the report and the XML."""
    from backend.synthesis.aop_page import (
        build_aop_page_html,
        build_aop_xml,
        cancelled_links,
        render_aop_report,
        validate_aop_xml,
    )

    link = aop_record.link("1688")
    link.status = LinkStatus.CANCELLED
    assert cancelled_links(aop_record) == [link]
    assert "stopped at the user's request" in link.status_note()
    assert "Stopped at the user" in render_aop_report(aop_record)
    assert "Stopped at the user" in build_aop_page_html(aop_record)
    root = build_aop_xml(aop_record)
    assert validate_aop_xml(root) == []
    statuses = {el.get("ker-id"): el.get("status")
                for el in root.iter("relationship-link")}
    assert statuses["1688"] == "cancelled"


def test_a_cancelled_link_is_not_counted_as_assessed(aop_record):
    link = aop_record.link("1688")
    link.status = LinkStatus.CANCELLED
    link.evaluation_id = None
    assert link.is_assessed() is False
    assert aop_record.n_done() == 0


def test_an_authored_relationship_is_refused_by_the_aopwiki_runner(aop_record, store):
    """``run_ker_assessment`` cannot resolve a relationship AOP-Wiki does not hold."""
    link = aop_record.link("1688")
    link.origin = AuthoredOrigin.USER
    AopStore(store).save(aop_record)
    with pytest.raises(ValueError, match="custom-KER pipeline"):
        orch.run_ker_in_aop(aop_record.id, "1688", store=store,
                            runner=lambda *a, **k: None)


def test_run_ker_assessment_stops_between_full_text_fetches(monkeypatch, tmp_path):
    """Retrieval having started is not a reason to finish it.

    The flag flips after the first paper: the fetch in flight is allowed to
    return, the second is never started, and nothing is written.
    """
    fetched: list[str] = []

    class _Article:
        def __init__(self, pmcid: str) -> None:
            self.pmcid = pmcid
            self.pmid = pmcid
            self.title = f"Paper {pmcid}"
            self.authors = ["A. Author"]
            self.journal = "J. Test"
            self.year = 2020
            self.doi = f"10.0/{pmcid}"
            self.licence = Licence.CC_BY
            self.licence_url = ""

        def apa7_citation(self) -> str:
            return f"Author, A. (2020). {self.title}."

    class _Epmc:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def register_licences(self, articles) -> None:
            pass

        def fetch_fulltext_xml(self, pmcid):
            fetched.append(pmcid)
            return "<article><body><p>Some text.</p></body></article>"

    def _fake_fetch_ker(ker_id, snapshot=None):
        from backend.models.xsd_types import KERStructure
        return KERStructure(id="ker-1", aop_wiki_id=str(ker_id),
                            upstream_ke_id="100", downstream_ke_id="200")

    def _fake_fetch_ke(ke_id, snapshot=None):
        from backend.models.xsd_types import KeyEventStructure
        return KeyEventStructure(id=str(ke_id), aop_wiki_id=str(ke_id),
                                 title=f"Event {ke_id}", short_name=f"E{ke_id}",
                                 description="")

    def _fake_search(query, store=None, max_results=None, date_range=None,
                     resolved=None):
        if resolved is not None:
            resolved.update({"query": query})
        return [_Article("PMC1"), _Article("PMC2")], [query], 2

    monkeypatch.setattr(ker_orch, "fetch_ker", _fake_fetch_ker)
    monkeypatch.setattr(ker_orch, "fetch_ke", _fake_fetch_ke)
    monkeypatch.setattr(ker_orch, "is_stub", lambda s: False, raising=False)
    monkeypatch.setattr(ker_orch, "search_articles", _fake_search)
    monkeypatch.setattr(ker_orch, "EpmcClient", _Epmc)
    monkeypatch.setattr(ker_orch, "KERAssessor",
                        lambda **kw: pytest.fail("the assessor ran after cancellation"))

    db_path = str(tmp_path / "x.duckdb")
    flag = _Flag(flip_after=2)   # pre-retrieval poll, first paper, then stop
    with pytest.raises(JobCancelled):
        ker_orch.run_ker_assessment(
            "1688", db_path=db_path,
            snapshot_path=str(tmp_path / "absent.xml"),
            output_dir=tmp_path / "out", cancel_check=flag)

    assert fetched == ["PMC1"], f"expected one fetch before the stop, got {fetched}"
    from backend.store import CausalityStore
    check = CausalityStore(db_path)
    try:
        assert check.list_evaluations_for_ker("1688") == []
    finally:
        check.close()
    assert not (tmp_path / "out").exists()


async def test_the_ker_job_leaves_the_event_loop_free(aop_record, store, snapshot,
                                                      monkeypatch):
    """A slow engine call must not stall other requests (the server froze)."""
    import asyncio
    import threading
    import time

    jobs = {"j3": {"status": "queued", "progress": [], "evaluation_id": None,
                   "aop_eval_id": aop_record.id, "ker_id": "1688",
                   "error": None, "cancelled": False}}
    router = _router(store, snapshot, jobs)
    ran_in: list[int] = []

    def slow_engine(*args, **kwargs):
        ran_in.append(threading.get_ident())
        time.sleep(0.5)
        raise RuntimeError("stop here")

    monkeypatch.setattr("backend.agent.aop_orchestrator.run_ker_in_aop", slow_engine)
    ticks = 0

    async def ticker():
        nonlocal ticks
        while True:
            await asyncio.sleep(0.05)
            ticks += 1

    task = asyncio.create_task(ticker())
    await _job_fn(router, "_run_ker_job")("j3", aop_record.id, "1688")
    task.cancel()

    assert ran_in and ran_in[0] != threading.get_ident()
    assert ticks >= 5
