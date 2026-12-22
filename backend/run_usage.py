"""Token spend, cost estimate and timing for each run (platform performance).

One :class:`RunMeter` lives for one run (an assessment, a re-assessment, an AOP
derivation, a methods extraction, a search-query preview). The model client is
bound to the meter when it is built (``llm_provider.make_client``), so the
per-paper and per-axis thread pools, which do not inherit contextvars, still
count against the right run. ``llm_concurrency.gated_generate`` is the one place
that reports calls, retries and errors.

Dollars are never stored. A row holds token counts; the estimate is computed at
query time from :data:`PRICES`, so a corrected price corrects the history too.
"""
from __future__ import annotations

import json
import logging
import math
import threading
import time
import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone
from typing import Any, Iterator

log = logging.getLogger(__name__)

#: The meter of the run this context belongs to (None outside a run).
CURRENT_RUN: ContextVar["RunMeter | None"] = ContextVar("ponder_current_run", default=None)

KINDS = ("ker_evaluation", "aop_derive", "ke_evaluation", "reassess",
         "catalogue_extract", "query_preview")
FINISHED = ("done", "failed", "cancelled", "interrupted")

# ── prices ────────────────────────────────────────────────────────────────────

PRICES_AS_OF = "2026-11-03"
#: USD per million tokens. Input tokens do not include cache tokens, so the
#: three input figures are priced separately; thinking tokens are inside output.
#: The Haiku 5.5 cache figures are ASSUMPTIONS (0.1x and 1.25x the input price),
#: not published prices. Nothing sends cache_control today, so they read zero.
PRICES: dict[str, dict[str, float]] = {
    "claude-sonnet-5-5": {"input": 2.00, "output": 10.00, "cache_read": 0.10, "cache_write": 2.50},
    "claude-haiku-5-5": {"input": 0.10, "output": 0.50, "cache_read": 0.01, "cache_write": 0.125},
    "claude-opus-5-5": {"input": 4.00, "output": 20.00, "cache_read": 0.20, "cache_write": 5.00},
    "claude-sonnet-5": {"input": 2.00, "output": 10.00, "cache_read": 0.10, "cache_write": 2.50},
    "claude-opus-5": {"input": 5.00, "output": 25.00, "cache_read": 0.50, "cache_write": 6.25},
    "claude-fable-5-2": {"input": 8.00, "output": 40.00, "cache_read": 0.80, "cache_write": 10.00},
}
PRICE_NOTE = ("Estimates from list prices in USD per million tokens, computed from stored "
              "token counts. Cache prices for Haiku 5.5 are assumed. A model with no "
              "price shows no estimate.")


def canonical_model(model: str | None) -> str:
    """The price-table key a model name belongs to (dated names are matched by
    prefix, the longest key winning), else the name itself."""
    name = (model or "").strip() or "unknown"
    hits = [k for k in PRICES if name == k or name.startswith(k + "-")]
    return max(hits, key=len) if hits else name


def cost_usd(model: str | None, input_tokens: int = 0, output_tokens: int = 0,
             cache_read_tokens: int = 0, cache_write_tokens: int = 0) -> float | None:
    """Estimated dollars, or None when the model has no price (never 0)."""
    price = PRICES.get(canonical_model(model))
    if price is None:
        return None
    return (input_tokens * price["input"] + output_tokens * price["output"]
            + cache_read_tokens * price["cache_read"]
            + cache_write_tokens * price["cache_write"]) / 1_000_000


def sum_costs(costs: list[float | None]) -> float | None:
    """Total of per-model estimates; unknown if any part is unknown."""
    if any(c is None for c in costs):
        return None
    return float(sum(costs))


# ── the meter ─────────────────────────────────────────────────────────────────

_TOKEN_KEYS = ("calls", "input_tokens", "output_tokens", "cache_read_tokens",
               "cache_write_tokens", "retries", "errors")


def _usage_ints(resp: Any) -> tuple[int, int, int, int, str | None]:
    usage = getattr(resp, "usage_metadata", None)

    def num(name: str) -> int:
        v = getattr(usage, name, 0)
        return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0
    model = getattr(usage, "model", None)
    return (num("prompt_token_count"), num("candidates_token_count"),
            num("cache_read_tokens"), num("cache_write_tokens"),
            model if isinstance(model, str) else None)


class RunMeter:
    """Thread-safe counters for one run."""

    def __init__(self, kind: str, user_id: str | None = None, *, run_id: str | None = None,
                 evaluation_id: str | None = None, aop_eval_id: str | None = None,
                 ker_id: str | None = None, queue_wait_s: float | None = None) -> None:
        self.run_id = run_id or str(uuid.uuid4())
        self.kind = kind
        self.user_id = user_id
        self.evaluation_id = evaluation_id
        self.aop_eval_id = aop_eval_id
        self.ker_id = ker_id
        self.queue_wait_s = queue_wait_s
        #: Set by the job when it knows how it ended (done, failed, cancelled).
        self.status: str | None = None
        #: The job's stop signal; ``gated_generate`` reads it through the client.
        self.cancel_check: Any = None
        self.started_at = datetime.now(timezone.utc)
        self._t0 = time.monotonic()
        self._lock = threading.Lock()
        self._rows: dict[tuple[str, str], dict[str, int]] = {}
        self._stage_seconds: dict[str, float] = {}
        self._open: dict[str, float] = {}
        self._current: str | None = None
        self._last_change = time.monotonic()

    # counting -----------------------------------------------------------------
    def _row(self, model: str | None, stage: str | None) -> dict[str, int]:
        key = (canonical_model(model), stage or "unlabelled")
        return self._rows.setdefault(key, dict.fromkeys(_TOKEN_KEYS, 0))

    def add_call(self, stage: str | None, resp: Any, model: str | None = None) -> None:
        """Count one answered call. Error responses carry no usage."""
        inp, out, cread, cwrite, served = _usage_ints(resp)
        with self._lock:
            row = self._row(served or model, stage)
            row["calls"] += 1
            row["input_tokens"] += inp
            row["output_tokens"] += out
            row["cache_read_tokens"] += cread
            row["cache_write_tokens"] += cwrite
            self._last_change = time.monotonic()

    def add_retry(self, stage: str | None = None, model: str | None = None) -> None:
        with self._lock:
            self._row(model, stage)["retries"] += 1

    def add_error(self, stage: str | None = None, model: str | None = None) -> None:
        with self._lock:
            self._row(model, stage)["errors"] += 1

    # timing -------------------------------------------------------------------
    def mark(self, stage_key: str, state: str = "running") -> None:
        """A progress step: ``running`` opens a stage, anything else closes it."""
        now = time.monotonic()
        with self._lock:
            if state == "running":
                self._open.setdefault(stage_key, now)
                self._current = stage_key
            elif stage_key in self._open:
                self._stage_seconds[stage_key] = (
                    self._stage_seconds.get(stage_key, 0.0) + now - self._open.pop(stage_key))
                if self._current == stage_key:
                    self._current = next(reversed(self._open), None)
            self._last_change = now

    def close(self) -> None:
        for key in list(self._open):
            self.mark(key, "done")

    # reading ------------------------------------------------------------------
    def rows(self) -> list[dict[str, Any]]:
        with self._lock:
            return [{"model": m, "stage": s, **v} for (m, s), v in sorted(self._rows.items())]

    def totals(self) -> dict[str, int]:
        out = dict.fromkeys(_TOKEN_KEYS, 0)
        for row in self.rows():
            for k in _TOKEN_KEYS:
                out[k] += row[k]
        return out

    def dominant_model(self) -> str | None:
        by_model: dict[str, int] = {}
        for row in self.rows():
            by_model[row["model"]] = (by_model.get(row["model"], 0)
                                      + row["input_tokens"] + row["output_tokens"])
        return max(by_model, key=by_model.get) if by_model else None

    def stage_seconds(self) -> dict[str, float]:
        now = time.monotonic()
        with self._lock:
            out = dict(self._stage_seconds)
            for key, t0 in self._open.items():
                out[key] = out.get(key, 0.0) + now - t0
        return {k: round(v, 2) for k, v in out.items()}

    def elapsed_s(self) -> float:
        return time.monotonic() - self._t0

    def idle_s(self) -> float:
        return time.monotonic() - self._last_change

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            stage = self._current
        return {"run_id": self.run_id, "kind": self.kind, "user_id": self.user_id,
                "started_at": self.started_at.isoformat(),
                "elapsed_s": round(self.elapsed_s(), 1), "idle_s": round(self.idle_s(), 1),
                "stage": stage, "stage_seconds": self.stage_seconds(),
                "rows": self.rows(), "totals": self.totals(),
                "model": self.dominant_model()}


# ── calls with no meter ───────────────────────────────────────────────────────

STARTED_AT = datetime.now(timezone.utc)
_unattributed = 0
_unattributed_lock = threading.Lock()
#: run_ids metered by this process; a 'running' row outside it is a lost run.
_active: set[str] = set()
_faults = {"runs_not_recorded": 0, "calls_not_counted": 0}


def unattributed_calls() -> int:
    return _unattributed


def _fault(name: str) -> int:
    with _unattributed_lock:
        _faults[name] += 1
        return _faults[name]


def metering_counts() -> dict[str, Any]:
    """What metering has lost since this process started."""
    with _unattributed_lock:
        return {"since": STARTED_AT.isoformat(), "calls_unattributed": _unattributed,
                **_faults}


def lost_runs(conn: Any) -> int:
    """Rows still 'running' that no run in this process is metering."""
    ids = [r[0] for r in conn.execute(
        "SELECT run_id FROM run_usage WHERE status='running'").fetchall()]
    return sum(1 for i in ids if i not in _active)


def _note_unattributed() -> None:
    global _unattributed
    with _unattributed_lock:
        _unattributed += 1
        first = _unattributed == 1
    if first:
        log.warning("An LLM call was made outside any metered run; it is counted "
                    "as unattributed in the performance payload.")


def _meter_of(client: Any) -> "RunMeter | None":
    meter = getattr(client, "meter", None)
    return meter if isinstance(meter, RunMeter) else None


def cancel_check_of(client: Any) -> Any:
    """The job's cancel check for the run this client belongs to, or None."""
    meter = _meter_of(client)
    return meter.cancel_check if meter is not None else None


def call_made(client: Any, stage: str | None, resp: Any, model: str | None) -> None:
    """Called by ``gated_generate`` for every answered call. Never raises."""
    try:
        meter = _meter_of(client)
        if meter is None:
            _note_unattributed()
        else:
            meter.add_call(stage, resp, model)
    except Exception as exc:    # noqa: BLE001 - accounting never fails a call
        if _fault("calls_not_counted") == 1:
            log.warning("run meter add_call failed (first fault): %s", exc)


def call_retried(client: Any, stage: str | None, model: str | None) -> None:
    meter = _meter_of(client)
    if meter is not None:
        meter.add_retry(stage, model)


def call_failed(client: Any, stage: str | None, model: str | None) -> None:
    meter = _meter_of(client)
    if meter is not None:
        meter.add_error(stage, model)


# ── persistence ───────────────────────────────────────────────────────────────

def _write_start(store: Any, meter: RunMeter) -> None:
    store.conn.execute(
        "INSERT INTO run_usage (run_id, kind, user_id, evaluation_id, aop_eval_id, "
        "ker_id, status, started_at, queue_wait_s) VALUES (?,?,?,?,?,?,?,?,?)",
        [meter.run_id, meter.kind, meter.user_id, meter.evaluation_id,
         meter.aop_eval_id, meter.ker_id, "running", meter.started_at,
         meter.queue_wait_s])


def _write_end(store: Any, meter: RunMeter, status: str) -> None:
    """Close the run's rows in one transaction: all of them or none."""
    meter.close()
    conn = store.conn
    conn.begin()
    try:
        conn.execute("DELETE FROM run_llm_usage WHERE run_id=?", [meter.run_id])
        for r in meter.rows():
            conn.execute(
                "INSERT INTO run_llm_usage (run_id, model, stage, calls, input_tokens, "
                "output_tokens, cache_read_tokens, cache_write_tokens, retries, errors) "
                "VALUES (?,?,?,?,?,?,?,?,?,?)",
                [meter.run_id, r["model"], r["stage"], *(r[k] for k in _TOKEN_KEYS)])
        conn.execute(
            "UPDATE run_usage SET status=?, ended_at=?, duration_s=?, stage_seconds=?, "
            "model=?, evaluation_id=?, aop_eval_id=?, ker_id=?, queue_wait_s=? WHERE run_id=?",
            [status, datetime.now(timezone.utc), round(meter.elapsed_s(), 2),
             json.dumps(meter.stage_seconds()), meter.dominant_model(),
             meter.evaluation_id, meter.aop_eval_id, meter.ker_id, meter.queue_wait_s,
             meter.run_id])
        conn.commit()
    except BaseException:
        conn.rollback()
        raise


def _status_for(exc: BaseException | None, meter: RunMeter) -> str:
    if exc is None:
        return meter.status if meter.status in FINISHED else "done"
    from backend.agent.cancellation import JobCancelled
    return "cancelled" if isinstance(exc, JobCancelled) else "failed"


@contextmanager
def metered_run(kind: str, user_id: str | None = None, *, store: Any = None,
                **fields: Any) -> Iterator[RunMeter]:
    """Meter one run: a ``running`` row at the start, the totals in ``finally``,
    so a failed or cancelled run is kept too.

    ``fields`` are RunMeter keywords (evaluation_id, ker_id, queue_wait_s, ...).
    Nested inside another run (an AOP relationship that goes through the custom
    pipeline), the outer meter is reused and no second row is written. Storage
    trouble is logged and never stops the run.
    """
    outer = CURRENT_RUN.get()
    if outer is not None:
        yield outer
        return
    meter = RunMeter(kind, user_id, **fields)
    stored = False
    if store is not None:
        try:
            _write_start(store, meter)
            stored = True
            _active.add(meter.run_id)
        except Exception as exc:    # noqa: BLE001
            _fault("runs_not_recorded")
            log.warning("could not record the start of run %s: %s", meter.run_id, exc)
    token = CURRENT_RUN.set(meter)
    failure: BaseException | None = None
    try:
        yield meter
    except BaseException as exc:    # noqa: BLE001 - recorded, then re-raised
        failure = exc
        raise
    finally:
        CURRENT_RUN.reset(token)
        if stored:
            try:
                _write_end(store, meter, _status_for(failure, meter))
            except Exception as exc:    # noqa: BLE001
                _fault("runs_not_recorded")
                log.warning("could not record the end of run %s: %s", meter.run_id, exc)
            finally:
                _active.discard(meter.run_id)


def sweep_interrupted(conn: Any) -> int:
    """At start-up, a row still ``running`` belongs to a process that died."""
    n = conn.execute("SELECT count(*) FROM run_usage WHERE status='running'").fetchone()[0]
    if n:
        conn.execute("UPDATE run_usage SET status='interrupted', ended_at=? "
                     "WHERE status='running'", [datetime.now(timezone.utc)])
    return int(n)


def detach_user(conn: Any, user_id: str) -> None:
    """Erasing a user keeps their runs but not the link to them."""
    conn.execute("UPDATE run_usage SET user_id=NULL WHERE user_id=?", [user_id])


# ── ranges and statistics (pure) ──────────────────────────────────────────────

RANGES = {"24h": timedelta(hours=24), "7d": timedelta(days=7),
          "30d": timedelta(days=30), "all": None}
DEFAULT_RANGE = "7d"


def parse_range(value: str | None, now: datetime | None = None
                ) -> tuple[str, datetime | None, datetime | None]:
    """``(name, since, previous_since)``; an unknown name is the default; ``all``
    has no start and no previous period."""
    name = value if value in RANGES else DEFAULT_RANGE
    span = RANGES[name]
    if span is None:
        return name, None, None
    now = now or datetime.now(timezone.utc)
    return name, now - span, now - 2 * span


def percentile(values: list[float], p: float) -> float | None:
    """Nearest-rank percentile; None for no values."""
    if not values:
        return None
    ordered = sorted(values)
    rank = max(1, math.ceil(p / 100 * len(ordered)))
    return ordered[min(rank, len(ordered)) - 1]


def median(values: list[float]) -> float | None:
    """Middle value, the mean of the two middle ones for an even count."""
    if not values:
        return None
    ordered = sorted(values)
    mid = len(ordered) // 2
    return float(ordered[mid]) if len(ordered) % 2 else (ordered[mid - 1] + ordered[mid]) / 2
