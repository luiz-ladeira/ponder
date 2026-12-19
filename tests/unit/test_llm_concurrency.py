"""Token-aware LLM limiter: concurrency cap plus a cross-process rolling window
over input tokens, output tokens and request count (Ponder plan, step 0.1)."""

from __future__ import annotations

import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from backend.llm_concurrency import (
    LLMLimiter, MemoryWindow, SqliteWindow, estimate_tokens, _budget_key,
    gated_generate, get_limiter, reset_limiter,
)


def test_estimate_tokens_handles_str_and_list():
    assert estimate_tokens("a" * 400) == 100
    assert estimate_tokens(["ab" * 200, "cd" * 200]) >= 100
    assert estimate_tokens(None) == 0


def test_budget_key_mapping():
    assert _budget_key("gemini-2.5-flash-lite") == "flash-lite"
    assert _budget_key("gemini-2.5-flash") == "flash"
    assert _budget_key("gemini-2.5-pro") == "pro"
    assert _budget_key("something-unknown") == "flash"  # conservative


def test_budget_key_mapping_claude():
    assert _budget_key("claude-haiku-5-5") == "claude-haiku"
    assert _budget_key("claude-sonnet-5-5") == "claude-sonnet"
    assert _budget_key("claude-opus-5-5") == "claude-opus"
    assert _budget_key("claude-fable-5-1") == "claude-fable"
    assert _budget_key("claude-mythos-5-1") == "claude-fable"   # shared budget class
    assert _budget_key("claude-something-new") == "claude-sonnet"


def test_max_concurrent_enforced():
    lim = LLMLimiter(max_concurrent=2, tpm_budgets={"flash": 10_000_000},
                     otpm_budgets={"flash": 10_000_000}, window=MemoryWindow(), safety=1.0)
    peak = 0
    cur = 0
    lock = threading.Lock()
    release = threading.Event()

    def worker():
        nonlocal peak, cur
        with lim.gate("gemini-2.5-flash", 10, est_output=1):
            with lock:
                cur += 1
                peak = max(peak, cur)
            release.wait(2.0)
            with lock:
                cur -= 1

    threads = [threading.Thread(target=worker) for _ in range(5)]
    for t in threads:
        t.start()
    time.sleep(0.4)
    assert peak <= 2, f"peak inflight {peak} exceeded max_concurrent=2"
    release.set()
    for t in threads:
        t.join(3.0)
    assert peak == 2


def test_single_oversized_call_never_deadlocks():
    # est far exceeds budget, but with nothing in flight it must still be admitted.
    lim = LLMLimiter(max_concurrent=4, tpm_budgets={"flash": 100},
                     window=MemoryWindow(), safety=1.0)
    entered = []
    with lim.gate("gemini-2.5-flash", 10_000, est_output=1):
        entered.append(True)
    assert entered == [True]


def test_window_blocks_and_releases_only_when_the_window_expires():
    """The old limiter admitted any call whenever THIS process was idle
    (``or self._inflight == 0``), which let four processes each admit against a
    full private budget. Admission must now follow the window, not inflight."""
    win = MemoryWindow(window_s=1.0)
    lim = LLMLimiter(max_concurrent=8, tpm_budgets={"flash": 150}, window=win,
                     safety=1.0)
    in_a = threading.Event(); release_a = threading.Event(); in_b = threading.Event()

    def a():
        with lim.gate("gemini-2.5-flash", 100, est_output=1):
            in_a.set()
            release_a.wait(3.0)

    def b():
        with lim.gate("gemini-2.5-flash", 100, est_output=1):  # 100+100 > 150 -> blocks
            in_b.set()

    ta = threading.Thread(target=a); tb = threading.Thread(target=b)
    ta.start()
    assert in_a.wait(2.0)
    tb.start()
    assert not in_b.wait(0.3), "B admitted despite exceeding the input budget"
    release_a.set()
    ta.join(3.0)
    # A has released, so this process is idle — under the OLD escape hatch B would
    # be admitted immediately. It must still wait for A's tokens to leave the window.
    assert not in_b.wait(0.3), "B admitted on an idle process while A's tokens were live"
    assert in_b.wait(3.0), "B never admitted after the window expired"
    tb.join(3.0)


def test_output_budget_blocks_independently_of_input():
    """OTPM is metered separately: a call with trivial input but a large output
    reservation must wait on the output budget."""
    win = MemoryWindow(window_s=1.0)
    lim = LLMLimiter(max_concurrent=8, tpm_budgets={"flash": 10_000_000},
                     otpm_budgets={"flash": 5_000}, window=win, safety=1.0)
    with lim.gate("gemini-2.5-flash", 10, est_output=4_000):
        pass
    blocked = threading.Event()

    def b():
        with lim.gate("gemini-2.5-flash", 10, est_output=4_000):  # 8000 > 5000
            blocked.set()

    tb = threading.Thread(target=b); tb.start()
    assert not blocked.wait(0.3), "second call admitted past the output budget"
    assert blocked.wait(3.0), "second call never admitted after the window expired"
    tb.join(3.0)


def test_request_budget_is_counted_separately():
    win = MemoryWindow(window_s=1.0)
    lim = LLMLimiter(max_concurrent=8, tpm_budgets={"flash": 10_000_000},
                     otpm_budgets={"flash": 10_000_000}, rpm_budgets={"flash": 2},
                     window=win, safety=1.0)
    for _ in range(2):
        with lim.gate("gemini-2.5-flash", 1, est_output=1):
            pass
    third = threading.Event()

    def b():
        with lim.gate("gemini-2.5-flash", 1, est_output=1):
            third.set()

    tb = threading.Thread(target=b); tb.start()
    assert not third.wait(0.3), "third request admitted past an RPM budget of 2"
    assert third.wait(3.0)
    tb.join(3.0)


def test_safety_factor_shrinks_the_effective_budget():
    lim = LLMLimiter(max_concurrent=4, tpm_budgets={"flash": 1_000},
                     otpm_budgets={"flash": 1_000}, rpm_budgets={"flash": 100},
                     window=MemoryWindow(window_s=60.0), safety=0.8)
    assert lim._budgets("flash") == (800, 800, 80)


def test_reconcile_replaces_the_reservation_with_real_usage():
    win = MemoryWindow(window_s=60.0)
    lim = LLMLimiter(max_concurrent=4, window=win, safety=1.0)
    with lim.gate("claude-haiku-5-5", 1_000, est_output=4_000) as h:
        assert win.used("claude-haiku", time.time())[1] == 4_000
        h.reconcile(input_tokens=1_234, output_tokens=777)
    used_in, used_out, used_req = win.used("claude-haiku", time.time())
    assert (used_in, used_out, used_req) == (1_234, 777, 1)


def test_output_reserve_learns_from_observed_usage():
    win = MemoryWindow(window_s=60.0)
    lim = LLMLimiter(max_concurrent=4, window=win, safety=1.0)
    assert lim.output_reserve("claude-haiku") == 4_000      # bootstrap
    for _ in range(5):
        with lim.gate("claude-haiku-5-5", 10, est_output=4_000) as h:
            h.reconcile(output_tokens=8_000)
    # mean 8000 x 1.25 headroom
    assert lim.output_reserve("claude-haiku") == 10_000


def test_output_reserve_never_exceeds_max_output_tokens():
    lim = LLMLimiter(max_concurrent=4, window=MemoryWindow(), safety=1.0)

    class _Cfg:
        max_output_tokens = 2_000

    assert lim.output_reserve("claude-haiku", config=_Cfg()) == 2_000


def test_estimate_tokens_counts_system_and_tools():
    """The old estimator saw only ``contents``; system text and tool schemas are
    billed as input too, and the gather loop's schemas are thousands of tokens."""
    class _Cfg:
        system_instruction = "s" * 400
        tools = [{"name": "t" * 400}]
        response_schema = None

    bare = estimate_tokens("x" * 400)
    withcfg = estimate_tokens("x" * 400, config=_Cfg())
    assert bare == 100
    assert withcfg >= 100 + 100 + 100


def test_sqlite_window_is_shared_across_processes(tmp_path):
    """Two independent limiters over one ledger file see each other's tokens —
    the property the per-process singleton lacked."""
    path = tmp_path / "ledger.sqlite"
    a = LLMLimiter(max_concurrent=8, tpm_budgets={"claude-haiku": 1_000},
                   window=SqliteWindow(path, window_s=60.0), safety=1.0)
    b = LLMLimiter(max_concurrent=8, tpm_budgets={"claude-haiku": 1_000},
                   window=SqliteWindow(path, window_s=60.0), safety=1.0)
    with a.gate("claude-haiku-5-5", 900, est_output=1):
        pass
    assert b.window.used("claude-haiku", time.time())[0] == 900
    got_in = threading.Event()

    def worker():
        with b.gate("claude-haiku-5-5", 900, est_output=1):
            got_in.set()

    t = threading.Thread(target=worker, daemon=True); t.start()
    assert not got_in.wait(0.5), "second process admitted against a private budget"


def test_sqlite_window_survives_a_separate_os_process(tmp_path):
    """The real cross-process case: a child process writes, the parent sees it."""
    path = tmp_path / "ledger.sqlite"
    win = SqliteWindow(path, window_s=60.0)
    code = (
        "import sys; sys.path.insert(0, %r)\n"
        "from backend.llm_concurrency import LLMLimiter, SqliteWindow\n"
        "lim = LLMLimiter(max_concurrent=4, window=SqliteWindow(%r, window_s=60.0), safety=1.0)\n"
        "with lim.gate('claude-haiku-5-5', 4242, est_output=7):\n"
        "    pass\n" % (str(Path(__file__).resolve().parents[2]), str(path))
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    used_in, used_out, used_req = win.used("claude-haiku", time.time())
    assert (used_in, used_out, used_req) == (4242, 7, 1)


class _FakeModels:
    def __init__(self): self.calls = []
    def generate_content(self, **kwargs):
        self.calls.append(kwargs)
        class _R: text = "{}"
        return _R()


class _FakeClient:
    def __init__(self): self.models = _FakeModels()


def test_gated_generate_passes_through_and_counts_tokens():
    reset_limiter()
    c = _FakeClient()
    r = gated_generate(c, model="gemini-2.5-flash", contents="x" * 800, config=None)
    assert r.text == "{}"
    assert c.models.calls[0]["model"] == "gemini-2.5-flash"
    snap = get_limiter().snapshot()
    assert snap["tpm_used"].get("flash", 0) >= 200   # 800 chars // 4
    reset_limiter()


# ── one retry policy at every call site (step 1.1) ───────────────────────────

class _FlakyModels:
    """Fails `fail_times` times with `exc`, then succeeds."""

    def __init__(self, exc, fail_times):
        self.exc = exc
        self.fail_times = fail_times
        self.calls = 0

    def generate_content(self, **kwargs):
        self.calls += 1
        if self.calls <= self.fail_times:
            raise self.exc
        class _R:
            text = "{}"
            usage_metadata = None
        return _R()


class _FlakyClient:
    def __init__(self, exc, fail_times):
        self.models = _FlakyModels(exc, fail_times)


def _no_sleep(monkeypatch):
    monkeypatch.setattr("backend.llm_concurrency.time.sleep", lambda s: None)


def test_transient_failure_is_retried_then_succeeds(monkeypatch):
    """The per-paper extraction fan-out — 94% of all accepted statements — had no
    retry at all, which is how 252 rate-limit responses removed 0-19 papers per
    run from the 20-run study."""
    from backend.llm_provider import LLMTransientError
    reset_limiter()
    _no_sleep(monkeypatch)
    monkeypatch.setenv("LLM_LEDGER_PATH", ":memory:")
    c = _FlakyClient(LLMTransientError("503 UNAVAILABLE"), fail_times=2)
    notes: list = []
    r = gated_generate(c, model="claude-haiku-5-5", contents="x", config=None,
                       progress_cb=notes.append, stage="extraction PMC1")
    assert r.text == "{}"
    assert c.models.calls == 3
    assert len(notes) == 2 and "retrying" in notes[0]
    assert "extraction PMC1" in notes[0]
    reset_limiter()


def test_exhausted_retries_raise_a_distinct_exception(monkeypatch):
    """An exhausted call must be a recorded failure, not a silent absence."""
    from backend.llm_provider import LLMCallExhausted, LLMTransientError
    reset_limiter()
    _no_sleep(monkeypatch)
    monkeypatch.setenv("LLM_LEDGER_PATH", ":memory:")
    c = _FlakyClient(LLMTransientError("429 rate limit"), fail_times=99)
    with pytest.raises(LLMCallExhausted) as exc:
        gated_generate(c, model="claude-haiku-5-5", contents="x", config=None)
    assert exc.value.attempts == 4
    assert isinstance(exc.value.last_error, LLMTransientError)
    assert c.models.calls == 4
    reset_limiter()


def test_non_retryable_provider_error_is_not_retried(monkeypatch):
    """A bad request or an auth failure must surface at once — retrying it wastes
    quota and delays the error by the whole ladder."""
    from backend.llm_provider import LLMProviderError
    reset_limiter()
    _no_sleep(monkeypatch)
    monkeypatch.setenv("LLM_LEDGER_PATH", ":memory:")
    c = _FlakyClient(LLMProviderError("400 invalid_request"), fail_times=99)
    with pytest.raises(LLMProviderError):
        gated_generate(c, model="claude-haiku-5-5", contents="x", config=None)
    assert c.models.calls == 1
    reset_limiter()


def test_a_genuine_bug_is_not_retried(monkeypatch):
    """The old ladder matched on the substring '503' in str(exc), so an unrelated
    error could be retried three times before surfacing."""
    reset_limiter()
    _no_sleep(monkeypatch)
    monkeypatch.setenv("LLM_LEDGER_PATH", ":memory:")
    c = _FlakyClient(KeyError("statements"), fail_times=99)
    with pytest.raises(KeyError):
        gated_generate(c, model="claude-haiku-5-5", contents="x", config=None)
    assert c.models.calls == 1
    reset_limiter()


def test_server_retry_after_overrides_the_ladder(monkeypatch):
    """A 429 means the limiter's estimate was optimistic; the server knows how long
    to wait better than a fixed ladder does."""
    from backend.llm_provider import LLMTransientError
    reset_limiter()
    monkeypatch.setenv("LLM_LEDGER_PATH", ":memory:")
    slept: list = []
    monkeypatch.setattr("backend.llm_concurrency.time.sleep", slept.append)
    c = _FlakyClient(LLMTransientError("429", retry_after=42.0), fail_times=1)
    gated_generate(c, model="claude-haiku-5-5", contents="x", config=None)
    assert slept == [42.0]          # not the ladder's 5s
    reset_limiter()


def test_retry_wait_is_capped(monkeypatch):
    from backend.llm_provider import LLMTransientError
    reset_limiter()
    monkeypatch.setenv("LLM_LEDGER_PATH", ":memory:")
    slept: list = []
    monkeypatch.setattr("backend.llm_concurrency.time.sleep", slept.append)
    c = _FlakyClient(LLMTransientError("429", retry_after=99999.0), fail_times=1)
    gated_generate(c, model="claude-haiku-5-5", contents="x", config=None)
    assert slept == [120.0]
    reset_limiter()


def test_each_retry_is_metered_separately(monkeypatch):
    """A retry consumes a second call's worth of quota. Counting it once is how the
    limiter came to admit more than the account allows."""
    from backend.llm_provider import LLMTransientError
    reset_limiter()
    _no_sleep(monkeypatch)
    win = MemoryWindow(window_s=60.0)
    lim = LLMLimiter(max_concurrent=4, window=win, safety=1.0)
    monkeypatch.setattr("backend.llm_concurrency.get_limiter", lambda: lim)
    c = _FlakyClient(LLMTransientError("503"), fail_times=2)
    gated_generate(c, model="claude-haiku-5-5", contents="x" * 400, config=None)
    # three attempts admitted, so three requests in the window
    assert win.used("claude-haiku", time.time())[2] == 3
    reset_limiter()


# ── cancel aborts definitively: pauses, gate waits and in-flight calls ───────

class _JobClient:
    """A fake client bound to a run meter whose cancel check is ``flag.is_set``."""

    def __init__(self, models, flag):
        from backend.run_usage import RunMeter
        self.models = models
        self.meter = RunMeter("reassess")
        self.meter.cancel_check = flag.is_set


class _BlockingModels:
    """generate_content stays in flight until ``release`` is set."""

    def __init__(self):
        self.started = threading.Event()
        self.release = threading.Event()
        self.calls = 0

    def generate_content(self, **kwargs):
        self.calls += 1
        self.started.set()
        self.release.wait(timeout=20)

        class _R:
            text = "late"
            usage_metadata = None
        return _R()


def _fresh_limiter(monkeypatch, max_concurrent=None):
    monkeypatch.setenv("LLM_LEDGER_PATH", ":memory:")
    if max_concurrent:
        monkeypatch.setenv("LLM_MAX_CONCURRENT", str(max_concurrent))
    reset_limiter()


def test_cancel_during_backoff_pause_stops_at_once_and_does_not_retry(monkeypatch):
    from backend.agent.cancellation import JobCancelled
    from backend.llm_provider import LLMTransientError
    _fresh_limiter(monkeypatch)
    flag = threading.Event()
    c = _JobClient(_FlakyModels(LLMTransientError("503 UNAVAILABLE"), fail_times=9), flag)
    threading.Timer(0.3, flag.set).start()          # cancel lands inside the 5 s pause
    t0 = time.perf_counter()
    with pytest.raises(JobCancelled):
        gated_generate(c, model="claude-haiku-5-5", contents="x")
    assert time.perf_counter() - t0 < 1.5
    assert c.models.calls == 1, "a cancelled job went on to retry"
    reset_limiter()


def test_cancel_before_the_first_attempt_makes_no_call(monkeypatch):
    from backend.agent.cancellation import JobCancelled
    _fresh_limiter(monkeypatch)
    flag = threading.Event()
    flag.set()
    c = _JobClient(_FlakyModels(RuntimeError("x"), fail_times=0), flag)
    with pytest.raises(JobCancelled):
        gated_generate(c, model="claude-haiku-5-5", contents="x")
    assert c.models.calls == 0
    reset_limiter()


def test_cancel_while_call_in_flight_returns_at_once_and_discards_late_result(monkeypatch):
    from backend.agent.cancellation import JobCancelled
    _fresh_limiter(monkeypatch)
    flag = threading.Event()
    models = _BlockingModels()
    c = _JobClient(models, flag)
    seen = []
    c.meter.add_call = lambda *a, **k: seen.append("call_made")
    reconciled = []
    lim = get_limiter()
    orig = lim.reconcile
    lim.reconcile = lambda *a, **k: (reconciled.append(a), orig(*a, **k))

    def run():
        with pytest.raises(JobCancelled):
            gated_generate(c, model="claude-haiku-5-5", contents="x")

    worker = threading.Thread(target=run, daemon=True)
    worker.start()
    assert models.started.wait(5)
    t0 = time.perf_counter()
    flag.set()
    worker.join(2)
    assert not worker.is_alive() and time.perf_counter() - t0 < 1.0
    models.release.set()                            # the abandoned call now finishes
    time.sleep(0.3)
    assert seen == [] and reconciled == [], "a discarded result was recorded"
    reset_limiter()


def test_cancel_releases_the_gate_slot(monkeypatch):
    from backend.agent.cancellation import JobCancelled
    _fresh_limiter(monkeypatch, max_concurrent=1)
    flag = threading.Event()
    models = _BlockingModels()
    c = _JobClient(models, flag)
    errs = []

    def run():
        try:
            gated_generate(c, model="claude-haiku-5-5", contents="x")
        except JobCancelled:
            errs.append("cancelled")
    worker = threading.Thread(target=run, daemon=True)
    worker.start()
    assert models.started.wait(5)
    assert get_limiter().snapshot()["inflight"] == 1
    flag.set()
    worker.join(2)
    assert errs == ["cancelled"]
    assert get_limiter().snapshot()["inflight"] == 0
    with get_limiter().gate("claude-haiku-5-5", 1, est_output=1):   # admitted again
        pass
    models.release.set()
    reset_limiter()


def test_cancel_while_waiting_for_a_gate_slot(monkeypatch):
    from backend.agent.cancellation import JobCancelled
    _fresh_limiter(monkeypatch, max_concurrent=1)
    flag = threading.Event()
    c = _JobClient(_FlakyModels(RuntimeError("x"), fail_times=0), flag)
    hold = threading.Event()
    got = threading.Event()

    def occupy():
        with get_limiter().gate("claude-haiku-5-5", 1, est_output=1):
            got.set()
            hold.wait(10)
    threading.Thread(target=occupy, daemon=True).start()
    assert got.wait(5)
    threading.Timer(0.3, flag.set).start()
    t0 = time.perf_counter()
    with pytest.raises(JobCancelled):
        gated_generate(c, model="claude-haiku-5-5", contents="x")
    assert time.perf_counter() - t0 < 1.5
    assert c.models.calls == 0
    hold.set()
    reset_limiter()


def test_without_a_cancel_check_retry_still_happens(monkeypatch):
    from backend.llm_provider import LLMTransientError
    _fresh_limiter(monkeypatch)
    _no_sleep(monkeypatch)
    c = _FlakyClient(LLMTransientError("503 UNAVAILABLE"), fail_times=1)   # no meter at all
    assert gated_generate(c, model="claude-haiku-5-5", contents="x").text == "{}"
    assert c.models.calls == 2
    reset_limiter()


def test_a_cancel_passes_through_a_swallowing_except_exception_site(monkeypatch):
    """A stop raised inside a model call must not be recorded as a failed call.

    _call_llm turns every ordinary error into an empty result plus an
    on_failure report; a cancel has to leave it untouched.
    """
    from backend.agent.cancellation import JobCancelled
    from backend.assessment import study_extractor

    def cancelled(*a, **k):
        raise JobCancelled()

    monkeypatch.setattr(study_extractor, "gated_generate", cancelled)
    failures = []
    with pytest.raises(JobCancelled):
        study_extractor._call_llm(object(), "p", "m", on_failure=failures.append)
    assert failures == [], "the cancel was recorded as a failure"
    assert not isinstance(JobCancelled(), Exception)
