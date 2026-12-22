"""Token spend, cost and timing per run, and the platform performance endpoint.

Offline: every model call is a stub and no network is used.
"""
from __future__ import annotations

import json
import os
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from backend import perf_report as pr
from backend import run_usage as ru
from backend.agent.cancellation import JobCancelled
from backend.llm_concurrency import gated_generate, reset_limiter
from backend.llm_provider import (
    AnthropicResponse, LLMCallExhausted, LLMProviderError, LLMTransientError, make_client)


def _resp(inp=100, out=50, cache_read=0, cache_write=0, model="claude-haiku-5-5",
          stop="end_turn"):
    return AnthropicResponse({
        "model": model, "stop_reason": stop,
        "content": [{"type": "text", "text": "{}"}],
        "usage": {"input_tokens": inp, "output_tokens": out,
                  "cache_read_input_tokens": cache_read,
                  "cache_creation_input_tokens": cache_write}})


class _Models:
    def __init__(self, script):
        self.script = list(script)
        self.calls = 0

    def generate_content(self, **_kw):
        self.calls += 1
        item = self.script.pop(0)
        if isinstance(item, BaseException):
            raise item
        return item


class _Client:
    def __init__(self, script, meter=None):
        self.models = _Models(script)
        self.meter = meter


@pytest.fixture(autouse=True)
def _quiet(monkeypatch):
    reset_limiter()
    monkeypatch.setenv("LLM_LEDGER_PATH", ":memory:")
    monkeypatch.setattr("backend.llm_concurrency.time.sleep", lambda _s: None)
    monkeypatch.setattr(ru, "_unattributed", 0)
    monkeypatch.setattr(ru, "_faults", {"runs_not_recorded": 0, "calls_not_counted": 0})
    monkeypatch.setattr(ru, "_active", set())
    yield
    reset_limiter()


@pytest.fixture()
def store(tmp_path, monkeypatch):
    monkeypatch.setenv("PONDER_DATA_DIR", str(tmp_path))
    from backend.store import CausalityStore
    s = CausalityStore(str(tmp_path / "t.duckdb"))
    yield s
    s.close()


# ── price maths ───────────────────────────────────────────────────────────────

def test_haiku_worked_example():
    # 2M input at 0.10, 1M output at 0.50, 1M cache read at 0.01, 1M write at 0.125
    assert ru.cost_usd("claude-haiku-5-5", 2_000_000, 1_000_000, 1_000_000, 1_000_000) \
        == pytest.approx(0.20 + 0.50 + 0.01 + 0.125)


def test_sonnet_worked_example():
    assert ru.cost_usd("claude-sonnet-5-5", 1_000_000, 100_000) == pytest.approx(2.00 + 1.00)


def test_unknown_model_is_unknown_not_zero():
    assert ru.cost_usd("claude-mystery-9", 1000, 1000) is None
    assert ru.sum_costs([0.5, None]) is None
    assert ru.sum_costs([0.5, 0.25]) == 0.75


def test_dated_model_names_use_the_price_of_their_family():
    assert ru.canonical_model("claude-haiku-5-5-20261101") == "claude-haiku-5-5"
    assert ru.canonical_model("claude-sonnet-5-5") == "claude-sonnet-5-5"   # not claude-sonnet-5
    assert ru.cost_usd("claude-haiku-5-5-20261101", 1_000_000) == pytest.approx(0.10)


# ── the meter ─────────────────────────────────────────────────────────────────

def test_meter_counts_cache_tokens_separately_and_keeps_the_model():
    m = ru.RunMeter("ker_evaluation")
    m.add_call("rating", _resp(inp=100, out=50, cache_read=300, cache_write=40,
                               model="claude-haiku-5-5-20261101"))
    (row,) = m.rows()
    assert row["model"] == "claude-haiku-5-5" and row["stage"] == "rating"
    assert (row["input_tokens"], row["output_tokens"], row["cache_read_tokens"],
            row["cache_write_tokens"], row["calls"]) == (100, 50, 300, 40, 1)


def test_gated_generate_counts_one_call_and_a_rejected_200_too():
    m = ru.RunMeter("ker_evaluation")
    truncated = _resp(inp=10, out=4096, stop="max_tokens")      # billed, later rejected
    c = _Client([truncated], meter=m)
    r = gated_generate(c, model="claude-haiku-5-5", contents="x", stage="extraction")
    assert str(r.candidates[0].finish_reason).endswith("MAX_TOKENS")
    assert m.totals()["calls"] == 1 and m.totals()["output_tokens"] == 4096


def test_retries_and_errors_are_counted():
    m = ru.RunMeter("ker_evaluation")
    c = _Client([LLMTransientError("503"), LLMTransientError("503"), _resp()], meter=m)
    gated_generate(c, model="claude-haiku-5-5", contents="x", stage="rating")
    t = m.totals()
    assert (t["calls"], t["retries"], t["errors"]) == (1, 2, 0)

    m2 = ru.RunMeter("ker_evaluation")
    c2 = _Client([LLMTransientError("429")] * 4, meter=m2)
    with pytest.raises(LLMCallExhausted):
        gated_generate(c2, model="claude-haiku-5-5", contents="x", stage="rating")
    t2 = m2.totals()
    assert (t2["calls"], t2["retries"], t2["errors"]) == (0, 3, 1)
    assert t2["input_tokens"] == 0          # error responses carry no usage

    m3 = ru.RunMeter("ker_evaluation")
    c3 = _Client([LLMProviderError("400")], meter=m3)
    with pytest.raises(LLMProviderError):
        gated_generate(c3, model="claude-haiku-5-5", contents="x")
    assert m3.totals()["errors"] == 1 and m3.rows()[0]["stage"] == "unlabelled"


def test_a_call_with_no_meter_is_unattributed(caplog):
    c = _Client([_resp(), _resp()])
    with caplog.at_level("WARNING", logger="backend.run_usage"):
        gated_generate(c, model="claude-haiku-5-5", contents="x")
        gated_generate(c, model="claude-haiku-5-5", contents="x")
    assert ru.unattributed_calls() == 2
    assert sum("outside any metered run" in r.message for r in caplog.records) == 1


def test_meter_bound_to_the_client_survives_a_thread_pool():
    """A ThreadPoolExecutor thread does not inherit the contextvar, so the meter
    travels on the client."""
    with ru.metered_run("ker_evaluation") as meter:
        client = make_client("sk-test-not-a-real-key")
        assert client.meter is meter
        client.models = _Models([_resp(), _resp(), _resp()])

        def work(_):
            assert ru.CURRENT_RUN.get() is None          # the pool lost the context
            gated_generate(client, model="claude-haiku-5-5", contents="x", stage="fulltext")

        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(work, range(3)))
    assert meter.totals()["calls"] == 3 and ru.unattributed_calls() == 0


def test_stage_marks_accumulate_seconds():
    m = ru.RunMeter("reassess")
    m.mark("ratings", "running")
    assert m.snapshot()["stage"] == "ratings"
    m.mark("ratings", "done")
    m.mark("topics", "running")
    m.close()
    assert set(m.stage_seconds()) == {"ratings", "topics"}


# ── run lifecycle ─────────────────────────────────────────────────────────────

def _row(store, run_id):
    return store.conn.execute(
        "SELECT status, kind, user_id, duration_s, model, CAST(stage_seconds AS VARCHAR), "
        "ended_at IS NOT NULL FROM run_usage WHERE run_id=?", [run_id]).fetchone()


def test_a_finished_run_is_kept_with_its_totals(store):
    with ru.metered_run("ker_evaluation", "u1", store=store, ker_id="42") as m:
        assert _row(store, m.run_id)[0] == "running"
        m.add_call("rating", _resp(inp=100, out=50, cache_read=7))
        m.mark("fetch", "running")
        m.mark("fetch", "done")
    status, kind, user, duration, model, stages, ended = _row(store, m.run_id)
    assert (status, kind, user, model, ended) == ("done", "ker_evaluation", "u1",
                                                  "claude-haiku-5-5", True)
    assert duration >= 0 and "fetch" in stages
    assert store.conn.execute(
        "SELECT calls, input_tokens, output_tokens, cache_read_tokens FROM run_llm_usage "
        "WHERE run_id=?", [m.run_id]).fetchone() == (1, 100, 50, 7)


def test_failed_and_cancelled_runs_are_kept(store):
    with pytest.raises(RuntimeError):
        with ru.metered_run("reassess", "u1", store=store) as failed:
            failed.add_call("x", _resp())
            raise RuntimeError("boom")
    with pytest.raises(JobCancelled):
        with ru.metered_run("reassess", "u1", store=store) as cancelled:
            raise JobCancelled()
    assert _row(store, failed.run_id)[0] == "failed"
    assert _row(store, cancelled.run_id)[0] == "cancelled"
    assert store.conn.execute("SELECT count(*) FROM run_llm_usage WHERE run_id=?",
                              [failed.run_id]).fetchone()[0] == 1


def test_the_job_can_set_the_status_itself(store):
    with ru.metered_run("ker_evaluation", store=store) as m:
        m.status = "failed"            # a job body that catches its own errors
    assert _row(store, m.run_id)[0] == "failed"


def test_a_nested_run_reuses_the_outer_meter(store):
    with ru.metered_run("ker_evaluation", store=store) as outer:
        with ru.metered_run("ker_evaluation", store=store) as inner:
            assert inner is outer
    assert store.conn.execute("SELECT count(*) FROM run_usage").fetchone()[0] == 1


def test_startup_marks_leftover_running_rows_interrupted(store):
    store.conn.execute("INSERT INTO run_usage (run_id, kind, status, started_at) "
                       "VALUES ('r1', 'ker_evaluation', 'running', now())")
    store.conn.execute("INSERT INTO run_usage (run_id, kind, status, started_at) "
                       "VALUES ('r2', 'ker_evaluation', 'done', now())")
    assert ru.sweep_interrupted(store.conn) == 1
    assert _row(store, "r1")[0] == "interrupted" and _row(store, "r2")[0] == "done"


# ── migration ─────────────────────────────────────────────────────────────────

def test_migration_49_creates_the_tables_fresh_and_on_upgrade(tmp_path, monkeypatch):
    monkeypatch.setenv("PONDER_DATA_DIR", str(tmp_path))
    from backend.store import CausalityStore
    path = str(tmp_path / "m.duckdb")
    s = CausalityStore(path)
    assert s.conn.execute("SELECT count(*) FROM schema_meta WHERE version=49").fetchone()[0] == 1
    s.conn.execute("DROP TABLE run_usage")
    s.conn.execute("DROP TABLE run_llm_usage")
    s.conn.execute("DELETE FROM schema_meta WHERE version=49")
    s.close()
    s = CausalityStore(path)               # an older file is brought up to date
    try:
        assert s.conn.execute("SELECT count(*) FROM run_usage").fetchone()[0] == 0
        assert s.conn.execute("SELECT count(*) FROM run_llm_usage").fetchone()[0] == 0
        assert s.conn.execute("SELECT count(*) FROM schema_meta WHERE version=49").fetchone()[0] == 1
    finally:
        s.close()


# ── pure helpers ──────────────────────────────────────────────────────────────

def test_percentile_is_nearest_rank():
    v = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
    assert ru.percentile(v, 50) == 5 and ru.percentile(v, 90) == 9
    assert ru.percentile(v, 100) == 10 and ru.percentile([7], 90) == 7
    assert ru.percentile([], 50) is None
    assert ru.median([1, 2, 3, 4]) == 2.5 and ru.median([]) is None


def test_range_parsing():
    now = datetime(2026, 12, 18, tzinfo=timezone.utc)
    assert ru.parse_range("24h", now) == ("24h", now - timedelta(hours=24), now - timedelta(hours=48))
    assert ru.parse_range("nonsense", now)[0] == "7d"
    assert ru.parse_range(None, now)[0] == "7d"
    assert ru.parse_range("all", now) == ("all", None, None)


def _att(**over):
    """attention_items with every input quiet unless overridden."""
    now = datetime.now(timezone.utc)
    args = dict(
        sources={"checked_at": now.isoformat(),
                 "europe_pmc": {"search": "up", "fulltext": "up"},
                 "ncbi_pmc": {"fulltext": "up"}},
        live=[], finished_by_kind={}, daily_usd={}, today="2026-12-18",
        last_24h={"done": 10, "failed": 0, "interrupted": 0, "cancelled": 0},
        latency={"ratio": 1.0},
        metering={"since": now.isoformat(), "calls_unattributed": 0, "runs_not_recorded": 0,
                  "calls_not_counted": 0, "lost_runs": 0},
        price_table={"as_of": "2026-11-03", "stale": False}, now=now)
    args.update(over)
    return pr.attention_items(**args)


def _codes(items):
    return {i["code"] for i in items}


def test_attention_rules():
    live = [{"kind": "ker_evaluation", "label": "KER 1", "status": "running",
             "running_for_s": 4000.0, "idle_s": 2000.0}]
    history = {"ker_evaluation": [100.0, 110, 120, 130, 140]}       # p90 = 140
    assert pr.stuck_runs(live, history) == live
    assert pr.stuck_runs(live, {"ker_evaluation": [100.0] * 4}) == []     # too few finished
    assert pr.stuck_runs([{**live[0], "idle_s": 5.0}], history) == []     # still moving

    days = {"2026-12-10": 1.0, "2026-12-11": 1.2, "2026-12-12": 1.1, "2026-12-18": 3.0}
    assert pr.cost_spike(days, "2026-12-18") is True
    assert pr.cost_spike({**days, "2026-12-18": 2.0}, "2026-12-18") is False
    assert pr.cost_spike({"2026-12-17": 1.0, "2026-12-18": 99.0}, "2026-12-18") is False   # no history

    down = {"checked_at": datetime.now(timezone.utc).isoformat(),
            "europe_pmc": {"search": "down", "fulltext": "up"}, "ncbi_pmc": {"fulltext": "disabled"}}
    items, _ = _att(sources=down, live=[{**live[0], "wait_s": 301.0}], finished_by_kind=history,
                    daily_usd=days,
                    last_24h={"done": 8, "failed": 2, "interrupted": 0, "cancelled": 0})
    assert {"source_epmc_search_down", "run_stuck", "cost_spike", "failure_rate",
            "queue_wait"} <= _codes(items)
    sev = {i["code"]: i["severity"] for i in items}
    assert sev["source_epmc_search_down"] == "critical" and sev["run_stuck"] == "critical"
    assert sev["failure_rate"] == "warning"
    quiet, skipped = _att()
    assert quiet == [] and "Source status: not checked yet" not in skipped


def test_totals_of_never_reads_nothing_or_unpriced_as_zero():
    assert pr.totals_of({})["est_usd"] is None
    assert pr.totals_of({"claude-unpriced-1": pr._empty()})["est_usd"] is None
    priced = {**pr._empty(), "input_tokens": 1_000_000}
    unpriced = {**pr._empty(), "input_tokens": 7, "output_tokens": 3}
    t = pr.totals_of({"claude-haiku-5-5": priced, "claude-unpriced-1": unpriced})
    assert t["est_usd"] == pytest.approx(0.10) and t["unpriced_tokens"] == 10
    assert t["total_tokens"] == 1_000_010


def test_failure_rule_counts_interrupted_and_leaves_out_cancelled():
    items, skipped = _att(last_24h={"done": 7, "failed": 1, "interrupted": 2, "cancelled": 50})
    (item,) = (i for i in items if i["code"] == "failure_rate")
    assert item["severity"] == "critical" and item["label"].startswith("3 of 10 runs failed")
    assert "(limit 25%)" in item["label"] and "interrupted" in _codes(items)
    items, skipped = _att(last_24h={"done": 2, "failed": 2, "interrupted": 0, "cancelled": 0})
    assert "failure_rate" not in _codes(items)
    assert "Failure rate: fewer than 5 runs in the last 24 h" in skipped


def test_source_rules_degraded_and_old():
    now = datetime.now(timezone.utc)
    items, _ = _att(sources={"checked_at": now.isoformat(),
                             "europe_pmc": {"search": "up", "fulltext": "degraded"},
                             "ncbi_pmc": {"fulltext": "up"}})
    assert {(i["code"], i["severity"]) for i in items} == {
        ("source_epmc_fulltext_degraded", "warning")}
    items, _ = _att(sources={"checked_at": (now - timedelta(minutes=7)).isoformat(),
                             "europe_pmc": {"search": "up", "fulltext": "up"},
                             "ncbi_pmc": {"fulltext": "up"}})
    assert _codes(items) == {"source_status_old"}
    items, skipped = _att(sources=None)
    assert items == [] and "Source status: not checked yet" in skipped


def test_metering_and_price_rules():
    now = datetime.now(timezone.utc)
    items, _ = _att(metering={"since": now.isoformat(), "calls_unattributed": 2,
                              "runs_not_recorded": 0, "calls_not_counted": 0, "lost_runs": 1},
                    price_table={"as_of": "2026-01-01", "stale": True})
    assert _codes(items) == {"metering", "prices_stale"}
    (m,) = (i for i in items if i["code"] == "metering")
    assert "2 call(s) unattributed" in m["label"] and "1 lost run(s)" in m["label"]


# ── the live part against a store ─────────────────────────────────────────────

@pytest.fixture()
def no_sources(monkeypatch):
    monkeypatch.setattr("backend.retrieval.source_status.get_cached", lambda *a, **k: None)


def _insert(store, rid, kind="ker_evaluation", status="done", started=None, dur=100.0,
            usage=None, stage_seconds=None):
    started = started or datetime.now(timezone.utc)
    store.conn.execute(
        "INSERT INTO run_usage (run_id, kind, status, started_at, ended_at, duration_s, "
        "stage_seconds) VALUES (?,?,?,?,?,?,?)",
        [rid, kind, status, started, started, dur, stage_seconds])
    for model, (inp, out) in (usage or {}).items():
        store.conn.execute(
            "INSERT INTO run_llm_usage VALUES (?,?,?,?,?,?,?,?,?,?)",
            [rid, model, "rating", 1, inp, out, 0, 0, 0, 0])


def _live_job(kind="ker_evaluation", seconds=1000.0):
    m = ru.RunMeter(kind)
    m._t0 -= seconds
    m._last_change -= seconds
    return m, {"status": "running", "meter": m, "kind": "ker", "owner_id": None}


def test_status_last_24h_counts_interrupted_and_leaves_out_previews(store, no_sources):
    for i, st in enumerate(["done", "done", "failed", "interrupted", "cancelled"]):
        _insert(store, f"r{i}", status=st)
    _insert(store, "p", kind="query_preview", status="failed")
    _insert(store, "old", status="failed", started=datetime.now(timezone.utc) - timedelta(hours=30))
    p = pr.build_status(store, {})
    assert {k: p["last_24h"][k] for k in ("done", "failed", "interrupted", "cancelled")} == {
        "done": 2, "failed": 1, "interrupted": 1, "cancelled": 1}
    assert p["last_24h"]["failure_rate"] is None            # four finished runs
    assert "Failure rate: fewer than 5 runs in the last 24 h" in p["not_evaluated"]
    assert p["sources"] is None and "Source status: not checked yet" in p["not_evaluated"]
    assert p["last_success"]["label"] == "KER assessment"


def test_stuck_history_is_30_days_whatever_the_period(store, no_sources):
    old = datetime.now(timezone.utc) - timedelta(days=20)        # outside any 7 day view
    for i in range(5):
        _insert(store, f"h{i}", started=old, dur=100.0)
    _, job = _live_job()
    p = pr.build_status(store, {"J": job})
    assert "run_stuck" in _codes(p["attention"])
    assert "idle_s" not in p["running"]["rows"][0] and "_usage" not in p["running"]["rows"][0]
    store.conn.execute("UPDATE run_usage SET started_at = ?",
                       [datetime.now(timezone.utc) - timedelta(days=40)])
    p = pr.build_status(store, {"J": job})
    assert "run_stuck" not in _codes(p["attention"])
    assert any(s.startswith("Stuck check for KER assessment") for s in p["not_evaluated"])


def test_spend_spike_counts_live_meters_from_utc_midnight(store, no_sources):
    midnight = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    for d in (1, 2, 3):
        _insert(store, f"d{d}", started=midnight - timedelta(days=d) + timedelta(hours=12),
                usage={"claude-haiku-5-5": (1_000_000, 0)})          # $0.10 each
    m, job = _live_job()
    m.add_call("rating", _resp(inp=1_000_000, out=0, model="claude-sonnet-5-5"))   # $2.00
    p = pr.build_status(store, {"J": job})
    assert p["spend"]["today_usd"] == pytest.approx(2.0)
    assert p["spend"]["usual_day_usd"] == pytest.approx(0.10)
    assert "cost_spike" in _codes(p["attention"])
    assert p["running"]["rows"][0]["tokens_total"] == 1_000_000


def test_get_cached_never_probes_inline(monkeypatch):
    from backend.retrieval import source_status as ss
    ss.clear_cache()
    gate, entered = threading.Event(), threading.Event()

    def slow():
        entered.set()
        gate.wait(10)
        return {"checked_at": "x"}
    monkeypatch.setattr(ss, "probe_all", slow)

    def probes():
        return [t for t in threading.enumerate() if t.name == "source-probe"]
    try:
        assert ss.get_cached() is None                      # returns at once
        assert entered.wait(5)
        assert ss.get_cached() is None and len(probes()) == 1   # lock held: no second probe
        gate.set()
        for t in probes():
            t.join(5)
        assert ss.get_cached() == {"checked_at": "x"}
    finally:
        gate.set()
        ss.clear_cache()


def test_a_failed_end_write_rolls_back_and_is_counted(store):
    with ru.metered_run("ker_evaluation", store=store) as m:
        row = {"model": "m", "stage": "s", **dict.fromkeys(ru._TOKEN_KEYS, 0)}
        m.rows = lambda: [row, row]                          # the second insert breaks the key
    assert _row(store, m.run_id)[0] == "running"
    assert store.conn.execute("SELECT count(*) FROM run_llm_usage WHERE run_id=?",
                              [m.run_id]).fetchone()[0] == 0
    c = ru.metering_counts()
    assert c["runs_not_recorded"] == 1 and ru.lost_runs(store.conn) == 1
    with ru.metered_run("reassess", store=store) as live:     # a metered run is not lost
        assert ru.lost_runs(store.conn) == 1 and live.run_id in ru._active


def test_a_failed_start_write_is_counted(store, monkeypatch):
    monkeypatch.setattr(ru, "_write_start", lambda *_: (_ for _ in ()).throw(RuntimeError("x")))
    with ru.metered_run("reassess", store=store):
        pass
    assert ru.metering_counts()["runs_not_recorded"] == 1


def test_a_meter_fault_is_counted_and_warned_once(caplog):
    class Broken(ru.RunMeter):
        def add_call(self, *a, **k):
            raise RuntimeError("boom")
    c = _Client([], meter=Broken("ker_evaluation"))
    with caplog.at_level("WARNING", logger="backend.run_usage"):
        ru.call_made(c, "s", _resp(), "claude-haiku-5-5")
        ru.call_made(c, "s", _resp(), "claude-haiku-5-5")
    assert ru.metering_counts()["calls_not_counted"] == 2
    assert sum("add_call failed" in r.message for r in caplog.records) == 1


def test_unreadable_stage_timing_is_skipped_and_counted(store):
    _insert(store, "ok", stage_seconds='{"fetch": 2.5}')
    _insert(store, "bad", stage_seconds='{"fetch": "abc"}')
    _insert(store, "worse", stage_seconds='[1, 2]')
    p = pr.build_period(store, "30d")
    assert p["stage_rows_skipped"] == 2
    assert p["by_stage"] == [{"stage": "fetch", "runs": 1, "p50_s": 2.5, "p90_s": 2.5, "max_s": 2.5}]


def test_fulltext_line_is_scoped_by_a_join_and_needs_ten_papers(store):
    _insert(store, "k1")
    store.conn.execute("UPDATE run_usage SET evaluation_id='e1' WHERE run_id='k1'")
    rows = [{"rank": i, "source": "epmc-search", "fulltext_status": "retrieved",
             "fulltext_source": "europepmc"} for i in range(1, 4)]
    rows.append({"rank": 4, "source": "epmc-search", "fulltext_status": "upstream_error"})
    store.save_corpus_manifest("e1", rows)
    ft = pr.build_period(store, "7d")["fulltext"]
    assert (ft["europepmc"], ft["failed"], ft["success_rate"]) == (3, 1, None)
    store.save_corpus_manifest("e1", rows + [
        {"rank": 10 + i, "source": "epmc-search", "fulltext_status": "retrieved",
         "fulltext_source": "pmc"} for i in range(8)])
    ft = pr.build_period(store, "all")["fulltext"]
    assert ft["pmc"] == 8 and ft["success_rate"] == pytest.approx(11 / 12)


def test_a_limiter_that_raises_gives_none_and_a_warning(store, no_sources, monkeypatch, caplog):
    class Boom:
        def snapshot(self):
            raise RuntimeError("boom")
    monkeypatch.setattr("backend.llm_concurrency.get_limiter", lambda: Boom())
    with caplog.at_level("WARNING", logger="backend.perf_report"):
        assert pr.build_status(store, {})["limiter"] is None
    assert any("limiter" in r.message for r in caplog.records)


def test_limiter_summary_is_the_highest_budget_share():
    snap = {"max_concurrent": 4, "inflight": 2, "blocked": 1, "admissions": 9,
            "effective_budgets": {"m": {"input": 1000, "output": 500, "requests": 10}},
            "tpm_used": {"m": 100}, "otpm_used": {"m": 400}, "rpm_used": {"m": 1}}
    assert pr.limiter_summary(snap) == {"max_concurrent": 4, "inflight": 2, "blocked": 1,
                                        "budget_use": 0.8}
    assert pr.limiter_summary({"effective_budgets": {}})["budget_use"] is None


def test_latency_needs_five_runs_in_each_window():
    ts = time.time()
    day = 86400
    recent = [(ts - day, 200.0)] * 5
    base = [(ts - 20 * day, 100.0)] * 5
    assert pr._latency(recent + base, ts)["ratio"] == 2.0
    assert pr._latency(recent + base[:4], ts)["ratio"] is None
    assert pr._latency(recent[:4] + base, ts)["p50_s"] is None


# ── the endpoint ──────────────────────────────────────────────────────────────

_STATUS_KEYS = {"generated_at", "sources", "limiter", "running", "last_24h", "latency",
                "last_success", "spend", "metering", "price_table", "attention",
                "not_evaluated"}
_PERIOD_KEYS = {"generated_at", "range", "outcomes", "daily", "spend", "by_stage",
                "stage_rows_skipped", "by_model", "costliest", "fulltext", "price_table"}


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
        monkeypatch.setattr(
            "backend.retrieval.source_status.get_cached",
            lambda *a, **k: {"checked_at": datetime.now(timezone.utc).isoformat(),
                             "europe_pmc": {"search": "up", "fulltext": "up", "detail": "x"},
                             "ncbi_pmc": {"fulltext": "up", "detail": "y"},
                             "fallback_enabled": True, "assessment_possible": True,
                             "message": "ok"})
        with TestClient(app_mod.app) as c:
            def login(email, password):
                r = c.post("/auth/login", json={"email": email, "password": password})
                assert r.status_code == 200, r.text
                return {"Authorization": f"Bearer {r.json()['token']}"}
            admin = login("root@example.test", "seededadminpassword")
            c.post("/admin/users", headers=admin, json={
                "name": "Ordinary", "email": "ordinary@example.test",
                "password": "memberpassword1", "role": "user"})
            uid = next(u["id"] for u in c.get("/admin/overview", headers=admin).json()["users"]
                       if u["email"] == "ordinary@example.test")
            c.patch("/admin/users/" + uid, headers=admin, json={"password": "memberpassword1"})
            yield {"app": app_mod, "c": c, "admin": admin, "uid": uid,
                   "user": login("ordinary@example.test", "memberpassword1")}


def _seed_runs(app_mod, uid):
    """Two finished runs and one running row, one on a model with no price."""
    store = app_mod._store
    with ru.metered_run("ker_evaluation", uid, store=store, ker_id="7") as a:
        a.add_call("rating", _resp(inp=1_000_000, out=100_000, model="claude-haiku-5-5"))
        a.mark("fetch", "running")
        a.mark("fetch", "done")
    with ru.metered_run("reassess", uid, store=store) as b:
        b.add_call("rating", _resp(inp=10, out=10, model="claude-unpriced-1"))
    return a, b


def test_the_endpoint_is_admin_only(world):
    c = world["c"]
    for part in ("status", "period"):
        url = "/admin/performance?part=" + part
        assert c.get(url).status_code == 401
        assert c.get(url, headers=world["user"]).status_code == 403
        assert c.get(url, headers=world["admin"]).status_code == 200
    assert c.get("/admin/performance?part=other", headers=world["admin"]).status_code == 422


def test_the_status_contract_and_figures(world):
    _seed_runs(world["app"], world["uid"])
    world["app"]._jobs["J-live"] = {"status": "running", "progress": [], "owner_id": world["uid"],
                                    "kind": "ker", "evaluation_id": None, "error": None,
                                    "cancelled": False}
    r = world["c"].get("/admin/performance?part=status", headers=world["admin"])
    assert r.status_code == 200, r.text
    p = r.json()
    assert set(p) == _STATUS_KEYS
    assert p["running"]["running"] == 1 and p["running"]["queued"] == 0
    live = p["running"]["rows"][0]
    assert live["job_id"] == "J-live" and live["run_by"] == "Ordinary"
    assert live["label"] == "ker"                              # the job's own kind
    assert not {"idle_s", "wait_s", "progress_done", "progress_total", "_usage"} & set(live)
    assert p["last_24h"]["done"] == 2 and p["last_24h"]["failure_rate"] is None
    assert p["spend"]["today_usd"] == pytest.approx(0.15) and p["spend"]["today_unpriced_tokens"] == 20
    assert p["metering"]["lost_runs"] == 0 and p["price_table"]["as_of"] == ru.PRICES_AS_OF
    assert p["sources"]["europe_pmc"]["search"] == "up"
    assert set(p["limiter"]) == {"max_concurrent", "inflight", "blocked", "budget_use"}


def test_the_period_contract_and_figures(world):
    _seed_runs(world["app"], world["uid"])
    r = world["c"].get("/admin/performance?range=30d", headers=world["admin"])
    assert r.status_code == 200, r.text
    p = r.json()
    assert set(p) == _PERIOD_KEYS and p["range"] == "30d"
    assert not {"users", "by_ker", "run_durations_s", "kpis", "cost", "time"} & set(p)
    assert p["spend"]["est_usd"] == pytest.approx(0.15) and p["spend"]["unpriced_tokens"] == 20
    assert p["spend"]["previous_est_usd"] is None
    kinds = {o["kind"]: o for o in p["outcomes"]}
    assert kinds["ker_evaluation"]["done"] == 1 and kinds["ker_evaluation"]["success_rate"] is None
    by_model = {m["model"]: m for m in p["by_model"]}
    assert by_model["claude-haiku-5-5"]["est_usd"] == pytest.approx(0.10 + 0.05)
    assert by_model["claude-haiku-5-5"]["total_tokens"] == 1_100_000
    assert by_model["claude-unpriced-1"]["est_usd"] is None
    assert len(p["daily"]) == 1 and p["daily"][0]["done"] == 2
    assert p["daily"][0]["est_usd"] == pytest.approx(0.15) and p["daily"][0]["p50_s"] is None
    cost = p["costliest"]
    assert cost["total_runs"] == 2 and cost["total_usd"] == pytest.approx(0.15)
    assert [x["label"] for x in cost["rows"]] == ["KER 7", "Re-assessment"]
    assert cost["rows"][1]["est_usd"] is None
    assert any(s["stage"] == "fetch" for s in p["by_stage"])
    assert p["fulltext"]["success_rate"] is None


def test_the_payload_holds_no_address_key_or_hash(world):
    _seed_runs(world["app"], world["uid"])
    for part in ("status", "period"):
        text = world["c"].get("/admin/performance?part=" + part, headers=world["admin"]).text
        for secret in ("@example.test", "ordinary@", "root@", "password", "api_key", "sk-ant"):
            assert secret not in text.lower().replace("api_key_", "")


def test_a_bad_range_is_refused_and_the_default_is_a_week(world):
    c, h = world["c"], world["admin"]
    assert c.get("/admin/performance?range=forever", headers=h).status_code == 422
    assert c.get("/admin/performance", headers=h).json()["range"] == "7d"


def test_erasing_a_user_nulls_user_id_on_their_runs(world):
    a, _ = _seed_runs(world["app"], world["uid"])
    r = world["c"].delete("/admin/users/" + world["uid"], headers=world["admin"])
    assert r.status_code == 200, r.text
    store = world["app"]._store
    assert store.conn.execute("SELECT user_id FROM run_usage WHERE run_id=?",
                              [a.run_id]).fetchone() == (None,)
    assert store.conn.execute("SELECT count(*) FROM run_usage").fetchone()[0] == 2


def test_the_live_meter_stays_out_of_the_public_job_fields(world):
    assert "meter" not in world["app"]._JOB_PUBLIC_FIELDS


def test_replaying_an_erasure_after_a_restore_detaches_the_runs(tmp_path, monkeypatch):
    monkeypatch.setenv("PONDER_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("PONDER_SPLIT_DB", "0")
    from backend.store import CausalityStore, erasure
    path = str(tmp_path / "r.duckdb")
    s = CausalityStore(path)
    user = s.create_user(name="Gone", email="gone@example.test", password="longenough1")
    with ru.metered_run("reassess", user["id"], store=s) as m:
        pass
    s.close()
    with open(path + erasure.LEDGER_SUFFIX, "w", encoding="utf-8") as fh:
        fh.write('{"user_id": "%s", "deleted_at": "2026-12-18T00:00:00+00:00"}\n' % user["id"])
    assert erasure.replay_erasures({"assessments": path, "users": path}) == []
    s = CausalityStore(path)
    try:
        assert s.conn.execute("SELECT user_id FROM run_usage WHERE run_id=?",
                              [m.run_id]).fetchone() == (None,)
    finally:
        s.close()
