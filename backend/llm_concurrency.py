"""
Cross-process, token-aware gate for every LLM ``generate_content`` call.

A single assessment fans many LLM calls across threads (parallel rated/applicability
axes, sharded gather, full-paper extraction, study extraction), and several
assessments may run as separate OS processes. The binding limits are per-minute
*token* ceilings, not request count: on Claude Haiku 5.5 the account allows
2,000,000 input tokens/min, 400,000 output tokens/min and 1,000 requests/min.

This gate admits a call only when ALL of the following hold, counted across every
process sharing the ledger:

  (a) in-flight concurrent calls in this process < ``max_concurrent``;
  (b) estimated input tokens fit the rolling 60-second ITPM budget;
  (c) reserved output tokens fit the rolling 60-second OTPM budget;
  (d) the request count fits the rolling 60-second RPM budget.

It is the *proactive* throttle; the reactive 429/503 backoff at the call sites
remains the fallback.

Why this module was rewritten (Ponder plan, step 0.1)
----------------------------------------------------
The previous implementation was a **per-process singleton** holding a private
in-memory window. Four concurrent assessment processes therefore each admitted
against a private 2,000,000-ITPM budget — 8M of admissions against a 2M account
ceiling — which is what generated the 252 rate-limit responses observed in the
20-run reproducibility study, silently dropping 0-19 papers per run. It also
carried an escape hatch (``or self._inflight == 0``) that admitted any call
whenever *this* process happened to be idle, regardless of the global window.

Two deliberate deviations from the plan as written, both forced by facts in the
codebase:

1. **SQLite (WAL), not DuckDB, backs the shared ledger.** DuckDB takes a single
   writer lock per database file, so a second process opening it for writing
   fails — this project has already hit "Conflicting lock is held in PID 0" on
   its own DuckDBs. SQLite in WAL mode is built for exactly this access pattern
   (many short write transactions from many processes) and is in the standard
   library, so the ledger adds no dependency.

2. **The output reservation is a learned estimate reconciled against actuals,
   not ``max_tokens``.** ``llm_provider`` documents (and the Messages API
   confirms) that ``max_tokens`` is a ceiling, not a reservation: billing and
   OTPM count only tokens actually produced. Reserving the ``_MIN_MAX_TOKENS``
   floor of 16,384 would admit 320,000/16,384 = 19 calls/min and stall a
   60-paper fan-out for over three minutes in admission alone. Instead each call
   reserves a per-budget-key rolling estimate of observed output, and the
   reservation is replaced by the true ``usage.output_tokens`` as soon as the
   response returns.
"""

from __future__ import annotations

import contextvars
import logging
import os
import sqlite3
import threading
import time
import uuid
from collections import defaultdict, deque
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable

from backend import run_usage

log = logging.getLogger(__name__)

# Per-model input-tokens-per-minute (ITPM) ceilings — the raw account quota, before
# the safety factor. Overridable via env (ANTHROPIC_ITPM_<HAIKU|SONNET|OPUS|FABLE>,
# GEMINI_TPM_<FLASH_LITE|FLASH|PRO>).
_DEFAULT_TPM = {
    "flash-lite": 4_000_000,
    "flash": 1_000_000,
    "pro": 2_000_000,
    "claude-haiku": 2_000_000,
    "claude-sonnet": 2_000_000,
    "claude-opus": 2_000_000,
    "claude-fable": 500_000,
}
# Per-model output-tokens-per-minute (OTPM) ceilings. Read from the Anthropic
# Console on 2026-10-23: 400,000/min for Haiku/Sonnet/Opus 5.x, 100,000 for Fable.
# OTPM is the ceiling that binds once each call returns more (the per-paper dossier
# triples output per paper), so it is metered here alongside ITPM.
# Overridable via ANTHROPIC_OTPM_<HAIKU|SONNET|OPUS|FABLE>.
_DEFAULT_OTPM = {
    "flash-lite": 1_000_000,
    "flash": 1_000_000,
    "pro": 1_000_000,
    "claude-haiku": 400_000,
    "claude-sonnet": 400_000,
    "claude-opus": 400_000,
    "claude-fable": 100_000,
}
# Per-model requests-per-minute ceilings. Measured peak use during the 20-run study
# was 159/1000 (16%), so RPM does not bind today — but it is counted rather than
# assumed, because the directed per-topic extraction path triples call count.
_DEFAULT_RPM = {
    "flash-lite": 1_000,
    "flash": 1_000,
    "pro": 1_000,
    "claude-haiku": 1_000,
    "claude-sonnet": 1_000,
    "claude-opus": 1_000,
    "claude-fable": 1_000,
}
_DEFAULT_MAX_CONCURRENT = 8
_WINDOW_S = 60.0
#: Fraction of the account quota the limiter will spend. The estimator is
#: approximate (chars/4) and the account is shared with anything else using the
#: same key, so the ledger aims below the ceiling. Env: LLM_RATE_SAFETY.
_DEFAULT_SAFETY = 0.8
#: Output reservation floor and bootstrap value, used until the ledger has observed
#: real output volumes for a budget key. Env: LLM_EST_OUTPUT_TOKENS.
_BOOTSTRAP_OUTPUT_RESERVE = 4_000
_MIN_OUTPUT_RESERVE = 1_000
#: Multiplier applied to observed mean output when sizing a reservation.
_OUTPUT_RESERVE_HEADROOM = 1.25
#: Rows older than this are deleted from the shared ledger on each prune.
_LEDGER_RETENTION_S = 300.0
#: How long a blocked call waits before it logs that it is starving.
_STARVATION_LOG_S = 30.0


def estimate_tokens(contents: Any, *, config: Any = None) -> int:
    """Cheap input-token estimate (~chars/4).

    Counts the user content plus — when ``config`` is supplied — the system
    instruction and any tool schemas, both of which are billed as input tokens and
    were omitted by the previous estimator. The gather loop's tool schemas alone
    are several thousand tokens on every turn.
    """
    if contents is None and config is None:
        return 0
    text = _as_text(contents) if contents is not None else ""
    if config is not None:
        extra = [_as_text(getattr(config, "system_instruction", None) or "")]
        tools = getattr(config, "tools", None)
        if tools:
            extra.append(_as_text(tools))
        schema = getattr(config, "response_schema", None)
        if schema is not None:
            extra.append(_as_text(schema))
        text = " ".join([text, *extra])
    return max(1 if (contents is not None or config is not None) else 0, len(text) // 4)


def _as_text(p: Any) -> str:
    if p is None:
        return ""
    if isinstance(p, str):
        return p
    if isinstance(p, (list, tuple)):
        return " ".join(_as_text(x) for x in p)
    if isinstance(p, dict):
        return " ".join(f"{k} {_as_text(v)}" for k, v in p.items())
    txt = getattr(p, "text", None)
    if isinstance(txt, str):
        return txt
    parts = getattr(p, "parts", None)
    if parts:
        return " ".join(_as_text(x) for x in parts)
    return str(p)


# Kept as a private alias: external callers (tests) import _part_text.
_part_text = _as_text


def _budget_key(model: str | None) -> str:
    m = (model or "").lower()
    if m.startswith("claude"):
        for family in ("haiku", "sonnet", "opus", "fable", "mythos"):
            if family in m:
                # Mythos shares the Fable-class budget.
                return f"claude-{'fable' if family == 'mythos' else family}"
        return "claude-sonnet"  # unknown Claude id -> mid-tier budget
    if "flash-lite" in m or "flash_lite" in m:
        return "flash-lite"
    if "pro" in m:
        return "pro"
    if "flash" in m:
        return "flash"
    return "flash"  # unknown -> conservative (1M)


# ── Rolling windows ──────────────────────────────────────────────────────────
#
# Both implementations expose the same four operations. ``used()`` returns the
# (input_tokens, output_tokens, requests) totals over the trailing window,
# summed across every writer sharing the window.


class MemoryWindow:
    """In-process rolling window. Used by directly-constructed limiters (unit
    tests, single-process embedding) where cross-process accounting is not
    wanted."""

    kind = "memory"

    def __init__(self, window_s: float = _WINDOW_S) -> None:
        self.window_s = window_s
        self._lock = threading.Lock()
        self._rows: dict[str, deque[list[Any]]] = defaultdict(deque)
        self._by_call: dict[str, list[Any]] = {}

    def add(self, key: str, call_id: str, inp: int, out_reserved: int, now: float) -> None:
        row = [now, inp, out_reserved, False]  # ts, input, output, reconciled
        with self._lock:
            self._rows[key].append(row)
            self._by_call[call_id] = row

    def reconcile(self, call_id: str, inp: int | None, out: int | None) -> None:
        with self._lock:
            row = self._by_call.pop(call_id, None)
            if row is None:
                return
            if inp is not None:
                row[1] = inp
            if out is not None:
                row[2] = out
            row[3] = True

    def used(self, key: str, now: float) -> tuple[int, int, int]:
        with self._lock:
            dq = self._rows[key]
            while dq and now - dq[0][0] > self.window_s:
                dq.popleft()
            return (sum(r[1] for r in dq), sum(r[2] for r in dq), len(dq))

    def observed_output_mean(self, key: str, now: float) -> float | None:
        with self._lock:
            rows = [r for r in self._rows[key] if r[3] and now - r[0] <= self.window_s * 4]
        return (sum(r[2] for r in rows) / len(rows)) if rows else None


class SqliteWindow:
    """Cross-process rolling window backed by SQLite in WAL mode.

    One row per admitted call. Timestamps are wall clock (``time.time()``) so that
    rows written by different processes are comparable — ``time.monotonic()`` has
    no cross-process meaning, which is a second reason the old in-memory window
    could not be shared.
    """

    kind = "sqlite"

    _DDL = """
        CREATE TABLE IF NOT EXISTS admissions (
            call_id       TEXT PRIMARY KEY,
            ts            REAL NOT NULL,
            pid           INTEGER NOT NULL,
            budget_key    TEXT NOT NULL,
            input_tokens  INTEGER NOT NULL,
            output_tokens INTEGER NOT NULL,
            reconciled    INTEGER NOT NULL DEFAULT 0
        );
        CREATE INDEX IF NOT EXISTS idx_admissions_key_ts ON admissions (budget_key, ts);
    """

    def __init__(self, path: str | Path, window_s: float = _WINDOW_S) -> None:
        self.path = str(path)
        self.window_s = window_s
        self._local = threading.local()
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self._conn_for_setup() as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.executescript(self._DDL)

    def _conn_for_setup(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=30.0)

    @property
    def _conn(self) -> sqlite3.Connection:
        conn = getattr(self._local, "conn", None)
        if conn is None:
            conn = sqlite3.connect(self.path, timeout=30.0, isolation_level=None)
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            conn.execute("PRAGMA busy_timeout=30000")
            self._local.conn = conn
        return conn

    def add(self, key: str, call_id: str, inp: int, out_reserved: int, now: float) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO admissions "
            "(call_id, ts, pid, budget_key, input_tokens, output_tokens, reconciled) "
            "VALUES (?,?,?,?,?,?,0)",
            (call_id, now, os.getpid(), key, int(inp), int(out_reserved)),
        )

    def reconcile(self, call_id: str, inp: int | None, out: int | None) -> None:
        sets, args = ["reconciled = 1"], []
        if inp is not None:
            sets.append("input_tokens = ?")
            args.append(int(inp))
        if out is not None:
            sets.append("output_tokens = ?")
            args.append(int(out))
        args.append(call_id)
        self._conn.execute(f"UPDATE admissions SET {', '.join(sets)} WHERE call_id = ?", args)

    def used(self, key: str, now: float) -> tuple[int, int, int]:
        cur = self._conn.execute(
            "SELECT COALESCE(SUM(input_tokens),0), COALESCE(SUM(output_tokens),0), COUNT(*) "
            "FROM admissions WHERE budget_key = ? AND ts > ?",
            (key, now - self.window_s),
        )
        row = cur.fetchone() or (0, 0, 0)
        return (int(row[0]), int(row[1]), int(row[2]))

    def observed_output_mean(self, key: str, now: float) -> float | None:
        cur = self._conn.execute(
            "SELECT AVG(output_tokens) FROM admissions "
            "WHERE budget_key = ? AND reconciled = 1 AND ts > ?",
            (key, now - self.window_s * 4),
        )
        row = cur.fetchone()
        return float(row[0]) if row and row[0] is not None else None

    def prune(self, now: float) -> None:
        self._conn.execute("DELETE FROM admissions WHERE ts < ?", (now - _LEDGER_RETENTION_S,))


# ── Limiter ──────────────────────────────────────────────────────────────────


class LLMLimiter:
    def __init__(self, max_concurrent: int = _DEFAULT_MAX_CONCURRENT,
                 tpm_budgets: dict[str, int] | None = None,
                 otpm_budgets: dict[str, int] | None = None,
                 rpm_budgets: dict[str, int] | None = None,
                 window: Any | None = None,
                 window_s: float = _WINDOW_S,
                 safety: float | None = None) -> None:
        self.max_concurrent = max(1, int(max_concurrent))
        self.safety = _DEFAULT_SAFETY if safety is None else max(0.05, min(1.0, float(safety)))
        self._tpm = dict(_DEFAULT_TPM)
        self._otpm = dict(_DEFAULT_OTPM)
        self._rpm = dict(_DEFAULT_RPM)
        if tpm_budgets:
            self._tpm.update(tpm_budgets)
        if otpm_budgets:
            self._otpm.update(otpm_budgets)
        if rpm_budgets:
            self._rpm.update(rpm_budgets)
        self.window = window if window is not None else MemoryWindow(window_s)
        self._cond = threading.Condition()
        self._inflight = 0
        self._blocked = 0
        self._admissions = 0
        self._waits = 0

    # -- budgets ------------------------------------------------------------

    def _budgets(self, key: str) -> tuple[int, int, int]:
        """Effective (input, output, request) budgets for the window, after safety."""
        itpm = self._tpm.get(key, _DEFAULT_TPM["flash"])
        otpm = self._otpm.get(key, _DEFAULT_OTPM["flash"])
        rpm = self._rpm.get(key, _DEFAULT_RPM["flash"])
        return (max(1, int(itpm * self.safety)),
                max(1, int(otpm * self.safety)),
                max(1, int(rpm * self.safety)))

    def output_reserve(self, key: str, *, config: Any = None, now: float | None = None) -> int:
        """Tokens to reserve against OTPM for one call.

        NOT ``max_tokens``: that is a ceiling, not a reservation (see module
        docstring). A rolling mean of reconciled output for this budget key, with
        headroom, falling back to the bootstrap value until observations exist.
        """
        env = (os.environ.get("LLM_EST_OUTPUT_TOKENS") or "").strip()
        if env.isdigit() and int(env) > 0:
            return int(env)
        observed = None
        try:
            observed = self.window.observed_output_mean(key, now if now is not None else time.time())
        except Exception:  # noqa: BLE001 — ledger unavailable -> bootstrap
            observed = None
        reserve = int(observed * _OUTPUT_RESERVE_HEADROOM) if observed else _BOOTSTRAP_OUTPUT_RESERVE
        # Never reserve more than the call could possibly emit.
        ceiling = int(getattr(config, "max_output_tokens", 0) or 0) if config is not None else 0
        if ceiling:
            reserve = min(reserve, ceiling)
        return max(_MIN_OUTPUT_RESERVE, reserve)

    # -- gate ---------------------------------------------------------------

    @contextmanager
    def gate(self, model: str | None, est_tokens: int, *,
             est_output: int | None = None, config: Any = None,
             cancel_check: Callable[[], bool] | None = None):
        key = _budget_key(model)
        in_budget, out_budget, req_budget = self._budgets(key)
        now = time.time()
        reserve = (est_output if est_output is not None
                   else self.output_reserve(key, config=config, now=now))
        call_id = f"{os.getpid()}-{uuid.uuid4().hex}"
        waited_from = now
        logged_starvation = False

        with self._cond:
            while True:
                _stop_if_cancelled(cancel_check)    # a stopped job takes no slot
                now = time.time()
                used_in, used_out, used_req = self.window.used(key, now)
                conc_ok = self._inflight < self.max_concurrent
                in_ok = used_in + est_tokens <= in_budget
                out_ok = used_out + reserve <= out_budget
                req_ok = used_req + 1 <= req_budget
                # A single call larger than the entire budget must still run, but
                # only when the GLOBAL window is empty — not merely when this
                # process is idle, which was the old escape hatch and is how four
                # processes each admitted against a full private budget.
                oversized = est_tokens > in_budget or reserve > out_budget
                floor_ok = oversized and used_req == 0
                if conc_ok and ((in_ok and out_ok and req_ok) or floor_ok):
                    self._inflight += 1
                    self._admissions += 1
                    if floor_ok:
                        log.warning(
                            "Admitting oversized call on %s against an empty window: "
                            "est_in=%d (budget %d), reserve=%d (budget %d).",
                            key, est_tokens, in_budget, reserve, out_budget)
                    try:
                        self.window.add(key, call_id, est_tokens, reserve, now)
                    except Exception as exc:  # noqa: BLE001 — never fail a call on the ledger
                        log.warning("Token ledger write failed (%s); call proceeds unmetered.", exc)
                    break
                self._blocked += 1
                self._waits += 1
                if not logged_starvation and now - waited_from > _STARVATION_LOG_S:
                    logged_starvation = True
                    log.warning(
                        "LLM call waiting %.0fs on %s: in %d/%d, out %d/%d, req %d/%d, "
                        "inflight %d/%d.", now - waited_from, key, used_in, in_budget,
                        used_out, out_budget, used_req, req_budget,
                        self._inflight, self.max_concurrent)
                self._cond.wait(timeout=0.25)
                self._blocked -= 1
        try:
            yield _CallHandle(self, call_id, key)
        finally:
            with self._cond:
                self._inflight -= 1
                self._cond.notify_all()

    def reconcile(self, call_id: str, *, input_tokens: int | None = None,
                  output_tokens: int | None = None) -> None:
        """Replace a call's reserved figures with the usage the API reported."""
        try:
            self.window.reconcile(call_id, input_tokens, output_tokens)
        except Exception as exc:  # noqa: BLE001
            log.debug("Token ledger reconcile failed for %s: %s", call_id, exc)
        with self._cond:
            self._cond.notify_all()

    def prune(self) -> None:
        prune = getattr(self.window, "prune", None)
        if prune is not None:
            try:
                prune(time.time())
            except Exception as exc:  # noqa: BLE001
                log.debug("Token ledger prune failed: %s", exc)

    def snapshot(self) -> dict[str, Any]:
        now = time.time()
        keys = set(self._tpm) | set(self._otpm)
        used = {}
        for k in keys:
            try:
                used[k] = self.window.used(k, now)
            except Exception:  # noqa: BLE001
                continue
        with self._cond:
            inflight, blocked, admissions = self._inflight, self._blocked, self._admissions
        return {
            "max_concurrent": self.max_concurrent,
            "inflight": inflight,
            "blocked": blocked,
            "admissions": admissions,
            "safety": self.safety,
            "window_kind": getattr(self.window, "kind", "unknown"),
            "tpm_budgets": dict(self._tpm),
            "otpm_budgets": dict(self._otpm),
            "rpm_budgets": dict(self._rpm),
            "effective_budgets": {k: dict(zip(("input", "output", "requests"), self._budgets(k)))
                                  for k in sorted(keys)},
            # Back-compat: tpm_used kept as the input-token figure it always was.
            "tpm_used": {k: v[0] for k, v in used.items() if v[2]},
            "otpm_used": {k: v[1] for k, v in used.items() if v[2]},
            "rpm_used": {k: v[2] for k, v in used.items() if v[2]},
        }


class _CallHandle:
    """Yielded by ``gate``; lets a call site post the usage the API reported."""

    __slots__ = ("_limiter", "call_id", "budget_key")

    def __init__(self, limiter: LLMLimiter, call_id: str, budget_key: str) -> None:
        self._limiter = limiter
        self.call_id = call_id
        self.budget_key = budget_key

    def reconcile(self, *, input_tokens: int | None = None,
                  output_tokens: int | None = None) -> None:
        self._limiter.reconcile(self.call_id, input_tokens=input_tokens,
                                output_tokens=output_tokens)

    def reconcile_from_response(self, response: Any) -> tuple[int | None, int | None]:
        """Read ``usage_metadata`` off a provider response and post it.

        The Anthropic adapter already parses the API's ``usage`` block into
        ``usage_metadata.prompt_token_count`` / ``.candidates_token_count`` and
        then discards it; this is where it becomes load-bearing.
        """
        usage = getattr(response, "usage_metadata", None)
        if usage is None:
            return (None, None)
        inp = getattr(usage, "prompt_token_count", None)
        out = getattr(usage, "candidates_token_count", None)
        inp = int(inp) if isinstance(inp, (int, float)) and inp else None
        out = int(out) if isinstance(out, (int, float)) and out else None
        if inp is not None or out is not None:
            self.reconcile(input_tokens=inp, output_tokens=out)
        return (inp, out)


_LIMITER: LLMLimiter | None = None
_LIMITER_LOCK = threading.Lock()


def _ints_from_env(mapping: dict[str, str]) -> dict[str, int]:
    out: dict[str, int] = {}
    for key, env in mapping.items():
        v = os.environ.get(env)
        if v and v.strip().isdigit():
            out[key] = int(v)
    return out


def _tpm_from_env() -> dict[str, int]:
    return _ints_from_env({
        "flash-lite": "GEMINI_TPM_FLASH_LITE", "flash": "GEMINI_TPM_FLASH",
        "pro": "GEMINI_TPM_PRO", "claude-haiku": "ANTHROPIC_ITPM_HAIKU",
        "claude-sonnet": "ANTHROPIC_ITPM_SONNET", "claude-opus": "ANTHROPIC_ITPM_OPUS",
        "claude-fable": "ANTHROPIC_ITPM_FABLE",
    })


def _otpm_from_env() -> dict[str, int]:
    return _ints_from_env({
        "claude-haiku": "ANTHROPIC_OTPM_HAIKU", "claude-sonnet": "ANTHROPIC_OTPM_SONNET",
        "claude-opus": "ANTHROPIC_OTPM_OPUS", "claude-fable": "ANTHROPIC_OTPM_FABLE",
    })


def _rpm_from_env() -> dict[str, int]:
    return _ints_from_env({
        "claude-haiku": "ANTHROPIC_RPM_HAIKU", "claude-sonnet": "ANTHROPIC_RPM_SONNET",
        "claude-opus": "ANTHROPIC_RPM_OPUS", "claude-fable": "ANTHROPIC_RPM_FABLE",
    })


def _safety_from_env() -> float:
    for env in ("LLM_RATE_SAFETY", "ANTHROPIC_ITPM_SAFETY"):
        raw = (os.environ.get(env) or "").strip()
        if raw:
            try:
                v = float(raw)
            except ValueError:
                log.warning("Ignoring %s=%r — not a number.", env, raw)
                continue
            if 0.05 <= v <= 1.0:
                return v
            log.warning("Ignoring %s=%r — expected 0.05..1.0.", env, raw)
    return _DEFAULT_SAFETY


def ledger_path() -> str:
    """Path of the shared token ledger. ``LLM_LEDGER_PATH=:memory:`` disables
    cross-process accounting (single-process use, tests)."""
    raw = (os.environ.get("LLM_LEDGER_PATH") or "").strip()
    if raw:
        return raw
    from backend.store.catalogue_map import primary_db_path
    db = primary_db_path()
    return str(Path(db).parent / "llm_token_ledger.sqlite")


def _max_concurrent_setting() -> int:
    # Prefer the Settings cap LLM_MAX_CONCURRENT when available; fall back to env/default.
    try:
        from backend.api.settings_mgr import get_cap
        return get_cap("LLM_MAX_CONCURRENT")
    except Exception:  # noqa: BLE001 — settings not importable (tests) -> default
        v = os.environ.get("LLM_MAX_CONCURRENT")
        return int(v) if (v and v.strip().isdigit()) else _DEFAULT_MAX_CONCURRENT


def _build_window() -> Any:
    path = ledger_path()
    if path == ":memory:":
        return MemoryWindow()
    try:
        return SqliteWindow(path)
    except Exception as exc:  # noqa: BLE001 — unwritable path -> degrade, do not crash
        log.warning("Shared token ledger at %s unavailable (%s); falling back to a "
                    "PER-PROCESS window. Concurrent assessment processes will each "
                    "admit against a private budget.", path, exc)
        return MemoryWindow()


def get_limiter() -> LLMLimiter:
    """Cross-process limiter singleton, built from current Settings on first use."""
    global _LIMITER
    if _LIMITER is None:
        with _LIMITER_LOCK:
            if _LIMITER is None:
                _LIMITER = LLMLimiter(max_concurrent=_max_concurrent_setting(),
                                      tpm_budgets=_tpm_from_env(),
                                      otpm_budgets=_otpm_from_env(),
                                      rpm_budgets=_rpm_from_env(),
                                      window=_build_window(),
                                      safety=_safety_from_env())
                _LIMITER.prune()
    return _LIMITER


def reset_limiter() -> None:
    """Drop the singleton so the next get_limiter() rebuilds from current Settings
    (used by tests, and after a Settings change to max_concurrent)."""
    global _LIMITER
    with _LIMITER_LOCK:
        _LIMITER = None


@contextmanager
def gate(model: str | None, contents: Any = None, est_tokens: int | None = None,
         config: Any = None):
    """Convenience context manager wrapping the global limiter: estimate tokens from
    ``contents`` (plus the system instruction and tool schemas in ``config``) unless
    ``est_tokens`` is given, then gate on the model's budgets. Yields a handle whose
    ``reconcile_from_response`` posts the API's real usage back to the ledger."""
    tokens = est_tokens if est_tokens is not None else estimate_tokens(contents, config=config)
    with get_limiter().gate(model, tokens, config=config) as handle:
        yield handle


#: Backoff ladder for a retryable upstream condition. One attempt plus three
#: retries; a server-supplied retry-after overrides the ladder entry when longer.
_RETRY_DELAYS: tuple[float, ...] = (5.0, 15.0, 30.0)
#: Longest a single retry will wait, however large the server's retry-after.
_MAX_RETRY_WAIT_S = 120.0


def _is_transient(exc: BaseException) -> bool:
    """Whether a failed call is worth retrying.

    The type is the primary signal. The substring check is kept for test doubles
    and for any path that raises a plain error carrying an upstream status —
    narrow enough not to retry a genuine bug, which must surface immediately.
    """
    try:
        from backend.llm_provider import LLMProviderError, LLMTransientError
    except Exception:  # noqa: BLE001 — provider not importable (unit tests)
        LLMTransientError = ()          # type: ignore[assignment]
        LLMProviderError = ()           # type: ignore[assignment]
    if LLMProviderError and isinstance(exc, LLMProviderError):
        return False                     # bad request / auth / unsupported model
    if LLMTransientError and isinstance(exc, LLMTransientError):
        return True
    text = str(exc)
    return any(tok in text for tok in ("503", "UNAVAILABLE", "429", "overloaded", "529"))


_POLL_S = 0.25


# backend.agent's package init imports the assessor, which imports this module,
# so the cancellation module is imported at call time.
def _stop_if_cancelled(cancel_check: Callable[[], bool] | None) -> None:
    from backend.agent.cancellation import raise_if_cancelled
    raise_if_cancelled(cancel_check)


def _job_cancelled() -> type[BaseException]:
    from backend.agent.cancellation import JobCancelled
    return JobCancelled


def _pause(delay: float, cancel_check: Callable[[], bool] | None) -> None:
    """Sleep ``delay`` seconds; a job's stop ends the pause with JobCancelled."""
    if cancel_check is None:
        time.sleep(delay)
        return
    end = time.monotonic() + delay
    while (left := end - time.monotonic()) > 0:
        _stop_if_cancelled(cancel_check)
        time.sleep(min(_POLL_S, left))
    _stop_if_cancelled(cancel_check)


def _call(client: Any, kwargs: dict, cancel_check: Callable[[], bool] | None) -> Any:
    """``generate_content``; for a job, run on a daemon thread so a stop need not
    wait for the reply. The thread only returns the reply (the caller records it),
    so an abandoned call that finishes later writes nothing."""
    if cancel_check is None:
        return client.models.generate_content(**kwargs)
    box: dict[str, Any] = {}
    done = threading.Event()

    def run() -> None:
        try:
            box["resp"] = client.models.generate_content(**kwargs)
        except BaseException as exc:      # noqa: BLE001 — re-raised in the caller
            box["exc"] = exc
        finally:
            done.set()

    threading.Thread(target=contextvars.copy_context().run, args=(run,),
                     daemon=True).start()
    while not done.wait(_POLL_S):
        _stop_if_cancelled(cancel_check)
    if "exc" in box:
        raise box["exc"]
    return box["resp"]


def gated_generate(client: Any, *, model: str, contents: Any, config: Any = None,
                   est_tokens: int | None = None,
                   max_attempts: int | None = None,
                   progress_cb: Callable[[str], None] | None = None,
                   stage: str | None = None) -> Any:
    """Run ``client.models.generate_content`` through the gate, with retry.

    Every LLM call site in the pipeline reaches the provider through this
    function, so this is where the one retry policy lives (Ponder plan, step 1.1).
    Previously only two of the nine call sites retried — each with its own copy of
    a ``[5,15,30]s`` ladder that matched on the substring ``"503"`` — and the
    per-paper extraction fan-out had none at all, which is how 252 rate-limit
    responses silently removed 0-19 papers per run from the 20-run study.

    Each attempt is admitted through the gate separately and metered separately: a
    retry genuinely consumes a second call's worth of quota, and pretending
    otherwise is how the limiter came to admit more than the account allows.

    Raises :class:`~backend.llm_provider.LLMCallExhausted` when every attempt
    fails, so an exhausted call is a recorded failure rather than a silent
    absence. Non-retryable provider errors propagate unchanged on the first
    attempt.
    """
    tokens = est_tokens if est_tokens is not None else estimate_tokens(contents, config=config)
    attempts = max_attempts if max_attempts is not None else len(_RETRY_DELAYS) + 1
    attempts = max(1, int(attempts))
    label = f"{stage} " if stage else ""
    last_exc: BaseException | None = None
    cancel_check = run_usage.cancel_check_of(client)   # None outside a job

    for attempt in range(attempts):
        if attempt:
            delay = _RETRY_DELAYS[min(attempt - 1, len(_RETRY_DELAYS) - 1)]
            server_wait = getattr(last_exc, "retry_after", None)
            if isinstance(server_wait, (int, float)) and server_wait > 0:
                delay = max(delay, float(server_wait))
            delay = min(delay, _MAX_RETRY_WAIT_S)
            if progress_cb:
                progress_cb(
                    f"  \u26a0 {label}LLM call failed ({last_exc.__class__.__name__}); "
                    f"retrying in {delay:.0f}s (attempt {attempt + 1}/{attempts})\u2026"
                )
            log.warning("Retrying %sLLM call in %.0fs after %s: %s",
                        label, delay, last_exc.__class__.__name__, last_exc)
            _pause(delay, cancel_check)
        _stop_if_cancelled(cancel_check)
        try:
            with get_limiter().gate(model, tokens, config=config,
                                    cancel_check=cancel_check) as handle:
                kwargs = {"model": model, "contents": contents}
                if config is not None:
                    kwargs["config"] = config
                resp = _call(client, kwargs, cancel_check)
                _stop_if_cancelled(cancel_check)    # a late reply is discarded
                try:
                    handle.reconcile_from_response(resp)
                except Exception as exc:  # noqa: BLE001 — never fail a call on accounting
                    log.debug("Usage reconcile failed: %s", exc)
                # Every answered call is billed once, including one the caller
                # later rejects (MAX_TOKENS, bad JSON).
                run_usage.call_made(client, stage, resp, model)
                return resp
        except _job_cancelled():
            raise                         # a stop is not a failed call
        except BaseException as exc:      # noqa: BLE001 — classified immediately below
            if not _is_transient(exc):
                run_usage.call_failed(client, stage, model)
                raise
            last_exc = exc
            if attempt + 1 < attempts:
                run_usage.call_retried(client, stage, model)

    from backend.llm_provider import LLMCallExhausted
    run_usage.call_failed(client, stage, model)
    raise LLMCallExhausted(
        f"{label}LLM call failed after {attempts} attempt(s): {last_exc}",
        attempts=attempts, last_error=last_exc,
    ) from last_exc
