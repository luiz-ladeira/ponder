"""Token spend, cost and timing per run, and the platform performance endpoint.

Offline: every model call is a stub and no network is used.
"""
from __future__ import annotations

import os
import tempfile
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


def test_attention_rules():
    live = [{"kind": "ker_evaluation", "label": "KER 1", "status": "running",
             "running_for_s": 4000.0, "idle_s": 2000.0}]
    history = {"ker_evaluation": [100.0, 110, 120, 130, 140]}       # p90 = 140
    assert pr.stuck_runs(live, history) == live
    assert pr.stuck_runs(live, {"ker_evaluation": [100.0] * 4}) == []     # too few finished
    assert pr.stuck_runs([{**live[0], "idle_s": 5.0}], history) == []     # still moving

    days = {"2026-12-10": 100, "2026-12-11": 120, "2026-12-12": 110, "2026-12-18": 300}
    assert pr.cost_spike(days, "2026-12-18") is True
    assert pr.cost_spike({**days, "2026-12-18": 200}, "2026-12-18") is False
    assert pr.cost_spike({"2026-12-17": 1, "2026-12-18": 99}, "2026-12-18") is False   # no history

    down = {"europe_pmc": {"search": "down", "fulltext": "up"}, "ncbi_pmc": {"fulltext": "disabled"}}
    items = pr.attention_items(
        status=down, live=[{**live[0], "wait_s": 301.0}], finished_by_kind=history,
        daily_tokens=days, today="2026-12-18", runs=10, failed=2)
    codes = {i["code"] for i in items}
    assert {"source_epmc_search_down", "run_stuck", "cost_spike", "error_rate",
            "queue_wait"} <= codes
    assert {i["severity"] for i in items if i["code"].startswith("source_")} == {"critical"}
    quiet = pr.attention_items(
        status={"europe_pmc": {"search": "up", "fulltext": "up"}, "ncbi_pmc": {"fulltext": "up"}},
        live=[], finished_by_kind={}, daily_tokens={}, today="2026-12-18", runs=4, failed=4)
    assert quiet == []                                                 # fewer than 5 runs


# ── the endpoint ──────────────────────────────────────────────────────────────

_TOP_KEYS = {"generated_at", "range", "sources", "users", "running", "kpis", "time", "cost",
             "sources_usage", "attention", "price_table", "unattributed", "limiter"}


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
            "backend.retrieval.source_status.get_status",
            lambda refresh=False: {"checked_at": "now", "europe_pmc": {"search": "up", "fulltext": "up",
                                   "detail": "x"}, "ncbi_pmc": {"fulltext": "up", "detail": "y"},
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
    assert c.get("/admin/performance").status_code == 401
    assert c.get("/admin/performance", headers=world["user"]).status_code == 403
    assert c.get("/admin/performance", headers=world["admin"]).status_code == 200


def test_the_payload_contract_and_figures(world):
    _seed_runs(world["app"], world["uid"])
    world["app"]._jobs["J-live"] = {"status": "running", "progress": [], "owner_id": world["uid"],
                                    "kind": "ker", "evaluation_id": None, "error": None,
                                    "cancelled": False}
    r = world["c"].get("/admin/performance?range=30d", headers=world["admin"])
    assert r.status_code == 200, r.text
    p = r.json()
    assert set(p) == _TOP_KEYS and p["range"] == "30d"
    assert p["users"]["signed_in_now"] >= 1
    assert {"display_name", "role", "signed_in_since", "last_active"} <= set(p["users"]["rows"][0])
    assert p["running"]["running"] == 1
    live = p["running"]["rows"][0]
    assert live["job_id"] == "J-live" and live["run_by"] == "Ordinary" and "idle_s" not in live
    k = p["kpis"]
    assert k["runs"] == 2 and k["failed"] == 0 and k["error_rate"] == 0.0
    assert k["tokens_total"] == 1_100_020
    assert k["est_usd"] is None                       # one model has no price
    assert set(k["previous"]) == {"runs", "tokens_total", "est_usd", "median_duration_s",
                                  "error_rate"}
    by_model = {m["model"]: m for m in p["cost"]["by_model"]}
    assert by_model["claude-haiku-5-5"]["est_usd"] == pytest.approx(0.10 + 0.05)
    assert by_model["claude-unpriced-1"]["est_usd"] is None
    day = p["cost"]["by_day"][0]
    assert day["total_tokens"] == 1_100_020 and len(day["model_breakdown"]) == 2
    run = next(x for x in p["cost"]["by_run"] if x["kind"] == "ker_evaluation")
    assert run["calls"] == 1 and run["label"] == "KER 7" and run["papers_read"] is None
    assert any(s["stage"] == "fetch" for s in p["time"]["by_stage"])
    assert p["price_table"]["as_of"] == ru.PRICES_AS_OF
    assert p["unattributed"]["calls"] >= 0
    assert [x["source"] for x in p["sources_usage"]["rows"]] == ["europepmc", "pmc"]


def test_the_payload_holds_no_address_key_or_hash(world):
    _seed_runs(world["app"], world["uid"])
    text = world["c"].get("/admin/performance", headers=world["admin"]).text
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
