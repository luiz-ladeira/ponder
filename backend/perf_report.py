"""The platform health payloads for ``GET /admin/performance``.

Two parts, one endpoint. :func:`build_status` is the live part the page polls:
sources, capacity, the queue, the last 24 hours, spend today and the alerts. Every
window in it is fixed, none follows the period select. :func:`build_period` is the
aggregate part for one range (outcomes, time, spend, tokens), loaded on demand.

Dollars are computed here from token counts. Nothing in either payload carries an
e-mail address, a key or paper text; users appear by display name only. A figure
that cannot be judged is None (or named in ``not_evaluated``), never 0.
"""
from __future__ import annotations

import json
import logging
import math
import time
from datetime import datetime, timedelta, timezone
from typing import Any

from backend import run_usage as ru

log = logging.getLogger(__name__)

# ── thresholds, in one place ──────────────────────────────────────────────────

STUCK_FACTOR = 3.0            # running longer than this times the p90 of its kind
STUCK_MIN_FINISHED = 5        # finished runs of that kind needed to judge
STUCK_IDLE_FACTOR = 1.0       # and no progress for at least this times the p90
STUCK_HISTORY_DAYS = 30
SPIKE_FACTOR = 2.0            # today's dollars over this times the usual day
SPIKE_MIN_DAYS = 3            # earlier days needed to judge
USUAL_DAYS = 7                # earlier days with data that make "the usual day"
FAIL_WARN = 0.10              # failed + interrupted over finished, last 24 h
FAIL_CRITICAL = 0.25
MIN_RUNS = 5                  # runs needed before a rate or a percentile is shown
LATENCY_LIMIT = 1.5           # KER p50 over its baseline p50
LATENCY_DAYS = 7
BASELINE_FROM_DAYS, BASELINE_TO_DAYS = 37, 8
QUEUE_WAIT_LIMIT_S = 300.0
SOURCE_OLD_S = 300.0
PRICE_STALE_DAYS = 90
FULLTEXT_MIN = 10
COSTLIEST_LIMIT = 10
LIMITER_THROTTLED = 0.8

_KIND_LABELS = {
    "ker_evaluation": "KER assessment", "aop_derive": "AOP derivation",
    "ke_evaluation": "Key event assessment", "reassess": "Re-assessment",
    "catalogue_extract": "Methods extraction", "query_preview": "Search query preview",
}


def run_label(kind: str | None, ker_id: str | None) -> str:
    base = _KIND_LABELS.get(kind or "", kind or "Run")
    if not ker_id:
        return base
    return f"KER {ker_id}" if kind == "ker_evaluation" else f"{base} (KER {ker_id})"


# ── pure helpers ──────────────────────────────────────────────────────────────

def _tokens(agg: dict[str, int]) -> int:
    return agg["input_tokens"] + agg["output_tokens"] + agg["cache_read_tokens"] + agg["cache_write_tokens"]


def _empty() -> dict[str, int]:
    return {"input_tokens": 0, "output_tokens": 0, "cache_read_tokens": 0,
            "cache_write_tokens": 0, "calls": 0, "retries": 0, "errors": 0}


def add_usage(into: dict[str, dict[str, int]], row: dict[str, Any]) -> None:
    """Add one run_llm_usage-shaped row into ``{model: totals}``."""
    agg = into.setdefault(ru.canonical_model(row["model"]), _empty())
    for k in agg:
        agg[k] += int(row.get(k) or 0)


def totals_of(by_model: dict[str, dict[str, int]]) -> dict[str, Any]:
    """Token totals and the dollar estimate over a ``{model: totals}`` mapping.

    ``est_usd`` is the sum over the priced models; the tokens of models with no
    price are in ``unpriced_tokens``. It is None when nothing is metered or no
    model is priced, never 0.0 for those.
    """
    out = _empty()
    est, priced, unpriced = 0.0, False, 0
    for model, agg in by_model.items():
        for k in out:
            out[k] += agg[k]
        cost = ru.cost_usd(model, agg["input_tokens"], agg["output_tokens"],
                           agg["cache_read_tokens"], agg["cache_write_tokens"])
        if cost is None:
            unpriced += _tokens(agg)
        else:
            est, priced = est + cost, True
    return {**out, "total_tokens": _tokens(out), "est_usd": est if priced else None,
            "unpriced_tokens": unpriced}


def _day(epoch: float) -> str:
    return datetime.fromtimestamp(epoch, timezone.utc).strftime("%Y-%m-%d")


def _iso(epoch: float) -> str:
    return datetime.fromtimestamp(epoch, timezone.utc).isoformat()


def _parse_time(value: Any) -> datetime | None:
    try:
        t = datetime.fromisoformat(str(value))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def limiter_summary(snap: dict[str, Any]) -> dict[str, Any]:
    """The four figures the page shows from the limiter snapshot. ``budget_use``
    is the highest used share of any budget (input, output, requests) over all
    models, or None when nothing is used."""
    shares = []
    for model, budget in (snap.get("effective_budgets") or {}).items():
        for used_key, limit_key in (("tpm_used", "input"), ("otpm_used", "output"),
                                    ("rpm_used", "requests")):
            used, limit = (snap.get(used_key) or {}).get(model), budget.get(limit_key)
            if used and limit:
                shares.append(used / limit)
    return {"max_concurrent": snap.get("max_concurrent"), "inflight": snap.get("inflight"),
            "blocked": snap.get("blocked"), "budget_use": max(shares) if shares else None}


def _limiter() -> dict[str, Any] | None:
    try:
        from backend.llm_concurrency import get_limiter
        return limiter_summary(get_limiter().snapshot())
    except Exception:    # noqa: BLE001 - a limiter fault must not hide the rest
        log.warning("The limiter snapshot failed; capacity is not reported.", exc_info=True)
        return None


def stuck_runs(live: list[dict[str, Any]], finished_by_kind: dict[str, list[float]]
               ) -> list[dict[str, Any]]:
    """Live rows (``kind``, ``running_for_s``, ``idle_s``) that ran far longer than
    their kind usually does and have shown no progress."""
    out = []
    for row in live:
        history = finished_by_kind.get(row["kind"], [])
        if row.get("status") != "running" or len(history) < STUCK_MIN_FINISHED:
            continue
        p90 = ru.percentile(history, 90)
        if (row["running_for_s"] > STUCK_FACTOR * p90
                and row.get("idle_s", 0) > STUCK_IDLE_FACTOR * p90):
            out.append(row)
    return out


def source_problems(status: dict[str, Any]) -> list[dict[str, Any]]:
    """A source that is down is critical, slow Europe PMC full text a warning. The
    status cache keeps only the latest check, so one result is reported."""
    epmc = status.get("europe_pmc") or {}
    found = []
    if epmc.get("search") == "down":
        found.append(("critical", "source_epmc_search_down", "Europe PMC search is down"))
    if epmc.get("fulltext") == "down":
        found.append(("critical", "source_epmc_fulltext_down", "Europe PMC full text is down"))
    if (status.get("ncbi_pmc") or {}).get("fulltext") == "down":
        found.append(("critical", "source_ncbi_down", "NCBI PMC full text is down"))
    if epmc.get("fulltext") == "degraded":
        found.append(("warning", "source_epmc_fulltext_degraded",
                      "Europe PMC full text is slow; downloads may go to NCBI PMC"))
    return [{"severity": s, "code": c, "label": t, "link": None} for s, c, t in found]


def usual_day(daily_usd: dict[str, float], today: str) -> tuple[float | None, int]:
    """``(median dollars of the latest earlier days with data, how many)``."""
    earlier = sorted((d for d in daily_usd if d < today), reverse=True)[:USUAL_DAYS]
    return ru.median([daily_usd[d] for d in earlier]), len(earlier)


def cost_spike(daily_usd: dict[str, float], today: str) -> bool:
    """Today's dollars above SPIKE_FACTOR times the usual day, given at least
    SPIKE_MIN_DAYS earlier days with data."""
    usual, n = usual_day(daily_usd, today)
    return (n >= SPIKE_MIN_DAYS and today in daily_usd
            and daily_usd[today] > SPIKE_FACTOR * usual)


def _item(severity: str, code: str, label: str) -> dict[str, Any]:
    return {"severity": severity, "code": code, "label": label, "link": None}


def attention_items(*, sources: dict[str, Any] | None, live: list[dict[str, Any]],
                    finished_by_kind: dict[str, list[float]], daily_usd: dict[str, float],
                    today: str, last_24h: dict[str, Any], latency: dict[str, Any],
                    metering: dict[str, Any], price_table: dict[str, Any],
                    now: datetime, backup_failed_at: str | None = None,
                    ) -> tuple[list[dict[str, Any]], list[str]]:
    """``(items, not_evaluated)``. The limit of each rule is in its label; a rule
    that has too little data to judge is named in ``not_evaluated``."""
    items: list[dict[str, Any]] = []
    skipped: list[str] = []

    if sources is None:
        skipped.append("Source status: not checked yet")
    else:
        items += source_problems(sources)
        checked = _parse_time(sources.get("checked_at"))
        if checked and (now - checked).total_seconds() > SOURCE_OLD_S:
            items.append(_item("warning", "source_status_old", "Source status last checked "
                               f"{int((now - checked).total_seconds() // 60)} min ago"))

    for row in stuck_runs(live, finished_by_kind):
        items.append(_item("critical", "run_stuck",
                           f"{row['label']} has been running for "
                           f"{int(row['running_for_s'] // 60)} min with no progress"))
    for kind in sorted({r["kind"] for r in live if r.get("status") == "running"}, key=str):
        if len(finished_by_kind.get(kind, [])) < STUCK_MIN_FINISHED:
            skipped.append(f"Stuck check for {run_label(kind, None)}: fewer than "
                           f"{STUCK_MIN_FINISHED} finished runs in {STUCK_HISTORY_DAYS} days")

    waits = [r for r in live if (r.get("wait_s") or 0) > QUEUE_WAIT_LIMIT_S]
    if waits:
        items.append(_item("warning", "queue_wait",
                           f"{len(waits)} run(s) waited over {int(QUEUE_WAIT_LIMIT_S // 60)} min to start"))

    failed = last_24h["failed"] + last_24h["interrupted"]
    finished = failed + last_24h["done"]
    if finished < MIN_RUNS:
        skipped.append(f"Failure rate: fewer than {MIN_RUNS} runs in the last 24 h")
    elif failed / finished > FAIL_WARN:
        critical = failed / finished > FAIL_CRITICAL
        items.append(_item(
            "critical" if critical else "warning", "failure_rate",
            f"{failed} of {finished} runs failed in the last 24 h "
            f"(limit {round((FAIL_CRITICAL if critical else FAIL_WARN) * 100)}%)"))
    n_int = last_24h["interrupted"]
    if n_int:
        items.append(_item("warning", "interrupted",
                           f"{n_int} run{' was' if n_int == 1 else 's were'} interrupted "
                           "by a restart in the last 24 h"))

    if latency.get("ratio") is None:
        skipped.append(f"Run time trend: fewer than {MIN_RUNS} KER assessments in a window")
    elif latency["ratio"] > LATENCY_LIMIT:
        items.append(_item("warning", "latency_slow",
                           f"KER assessments take {latency['ratio']:.1f}x their usual time "
                           f"(limit {LATENCY_LIMIT:g}x)"))

    usual, n_days = usual_day(daily_usd, today)
    if n_days < SPIKE_MIN_DAYS:
        skipped.append(f"Spend spike: fewer than {SPIKE_MIN_DAYS} earlier days")
    elif cost_spike(daily_usd, today):
        items.append(_item("warning", "cost_spike",
                           f"Spend today ${daily_usd[today]:.2f} is over twice the usual day "
                           f"(${usual:.2f})"))

    lost = [f"{metering[k]} {text}" for k, text in (
        ("runs_not_recorded", "run(s) not recorded"), ("calls_not_counted", "call(s) not counted"),
        ("calls_unattributed", "call(s) unattributed"), ("lost_runs", "lost run(s)"))
        if metering.get(k)]
    if lost:
        since = _parse_time(metering.get("since"))
        items.append(_item("warning", "metering",
                           "Metering lost data since restart "
                           f"{since.strftime('%H:%M') if since else '?'}: {', '.join(lost)}"))

    if backup_failed_at:
        items.append(_item("critical", "backup_failed",
                           f"The last backup failed ({backup_failed_at[:16].replace('T', ' ')} UTC). "
                           "See Maintenance."))

    if price_table["stale"]:
        items.append(_item("warning", "prices_stale",
                           f"The price table is from {price_table['as_of']}; estimates may be off"))
    return items, skipped


# ── reading the store ─────────────────────────────────────────────────────────

def _read_usage(conn, lo: float | None, hi: float | None,
                include_running: bool = False) -> list[dict]:
    """Usage per run and model, grouped in SQL. Running rows are left out unless
    asked for: live spend comes from the meters."""
    where, args = [], []
    if not include_running:
        where.append("u.status <> 'running'")
    if lo is not None:
        where.append("u.started_at >= to_timestamp(?)")
        args.append(lo)
    if hi is not None:
        where.append("u.started_at < to_timestamp(?)")
        args.append(hi)
    rows = conn.execute(
        "SELECT u.run_id, epoch(u.started_at), l.model, sum(l.calls), sum(l.input_tokens), "
        "sum(l.output_tokens), sum(l.cache_read_tokens), sum(l.cache_write_tokens), "
        "sum(l.retries), sum(l.errors) FROM run_llm_usage l JOIN run_usage u USING (run_id) "
        f"{'WHERE ' + ' AND '.join(where) if where else ''} "
        "GROUP BY u.run_id, u.started_at, l.model", args).fetchall()
    keys = ("run_id", "started", "model", "calls", "input_tokens", "output_tokens",
            "cache_read_tokens", "cache_write_tokens", "retries", "errors")
    return [dict(zip(keys, r)) for r in rows]


def _read_runs(conn, lo: float | None) -> list[dict]:
    """Finished runs started at or after ``lo`` (all of them for None)."""
    where, args = "", []
    if lo is not None:
        where, args = "AND started_at >= to_timestamp(?) ", [lo]
    rows = conn.execute(
        "SELECT run_id, kind, ker_id, status, epoch(started_at), duration_s, model, "
        "CAST(stage_seconds AS VARCHAR) FROM run_usage "
        f"WHERE status <> 'running' {where}ORDER BY started_at DESC", args).fetchall()
    keys = ("run_id", "kind", "ker_id", "status", "started", "duration_s", "model",
            "stage_seconds")
    return [dict(zip(keys, r)) for r in rows]


def _by_model(rows: list[dict]) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for u in rows:
        add_usage(out, u)
    return out


def _live_rows(store, jobs: dict) -> list[dict[str, Any]]:
    """Queued and running jobs. Rows carry private ``idle_s``, ``wait_s`` and
    ``_usage`` for the rules and the spend; ``build_status`` drops them."""
    projects = {p["id"]: p["name"] for p in store.list_projects(None)}
    names: dict[str, str] = {}

    def display(uid: str | None) -> str | None:
        if not uid:
            return None
        if uid not in names:
            names[uid] = (store.get_user(uid) or {}).get("name") or "a deleted user"
        return names[uid]

    now = time.time()
    rows = []
    for job_id, job in list(jobs.items()):
        if job.get("status") not in ("queued", "running"):
            continue
        meter = job.get("meter")
        snap = meter.snapshot() if meter is not None else None
        kind = (snap or {}).get("kind") or job.get("kind")
        created = job.get("started_at") or now
        usage = _by_model([{**r} for r in (snap or {}).get("rows", [])])
        t = totals_of(usage)
        queued = job.get("status") == "queued"
        qwait = getattr(meter, "queue_wait_s", None)
        rows.append({
            "job_id": job_id, "kind": kind,
            "label": run_label(kind, job.get("ker_id") or (meter.ker_id if meter else None)),
            "project_name": projects.get(job.get("project_id")),
            "run_by": display(job.get("owner_id")),
            "status": "queued" if queued else "running",
            "stage": (snap or {}).get("stage"),
            "running_for_s": round(snap["elapsed_s"] if snap and not queued else now - created, 1),
            "queue_wait_s": qwait,
            "tokens_total": t["total_tokens"], "est_usd": t["est_usd"],
            "model": (snap or {}).get("model"),
            "idle_s": (snap or {}).get("idle_s", 0.0),
            "wait_s": qwait if qwait is not None else (now - created if queued else 0.0),
            "_usage": usage,
        })
    return rows


# ── the live part ─────────────────────────────────────────────────────────────

def _latency(durations: list[tuple[float, float]], ts: float) -> dict[str, Any]:
    """KER assessment run time: p50 and p90 of the last week against the p50 of
    the 8 to 37 days before. ``durations`` is ``(started epoch, seconds)``."""
    recent = [d for t, d in durations if t >= ts - LATENCY_DAYS * 86400]
    base = [d for t, d in durations
            if ts - BASELINE_FROM_DAYS * 86400 <= t < ts - BASELINE_TO_DAYS * 86400]
    p50 = ru.percentile(recent, 50) if len(recent) >= MIN_RUNS else None
    p90 = ru.percentile(recent, 90) if len(recent) >= MIN_RUNS else None
    base_p50 = ru.percentile(base, 50) if len(base) >= MIN_RUNS else None
    ratio = p50 / base_p50 if p50 is not None and base_p50 else None
    return {"kind": "ker_evaluation", "n": len(recent), "p50_s": p50, "p90_s": p90,
            "baseline_p50_s": base_p50, "baseline_n": len(base), "ratio": ratio}


def price_table_of(now: datetime) -> dict[str, Any]:
    """When the price table is from, and whether it is older than PRICE_STALE_DAYS."""
    as_of = datetime.strptime(ru.PRICES_AS_OF, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    return {"as_of": ru.PRICES_AS_OF,
            "stale": (now - as_of) > timedelta(days=PRICE_STALE_DAYS)}


def build_status(store, jobs: dict) -> dict[str, Any]:
    """The part the page polls. Every window is fixed."""
    from backend.retrieval import source_status

    conn = store.conn
    now = datetime.now(timezone.utc)
    ts = now.timestamp()
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    today = midnight.strftime("%Y-%m-%d")

    try:
        sources = source_status.get_cached()
    except Exception:    # noqa: BLE001 - a source fault must not hide the rest
        log.warning("The source status could not be read.", exc_info=True)
        sources = None

    live = _live_rows(store, jobs)
    queued = [r for r in live if r["status"] == "queued"]

    # last 24 h, all kinds except query previews
    counts = dict(conn.execute(
        "SELECT status, count(*) FROM run_usage WHERE kind IS DISTINCT FROM 'query_preview' "
        "AND status <> 'running' AND started_at >= to_timestamp(?) GROUP BY status",
        [ts - 86400]).fetchall())
    last_24h = {k: int(counts.get(k, 0)) for k in ("done", "failed", "interrupted", "cancelled")}
    finished = last_24h["done"] + last_24h["failed"] + last_24h["interrupted"]
    last_24h["failure_rate"] = ((last_24h["failed"] + last_24h["interrupted"]) / finished
                                if finished >= MIN_RUNS else None)

    # done-run history: stuck check over 30 days, KER latency over 37
    history = conn.execute(
        "SELECT kind, epoch(started_at), duration_s FROM run_usage WHERE status='done' "
        "AND duration_s IS NOT NULL AND started_at >= to_timestamp(?)",
        [ts - BASELINE_FROM_DAYS * 86400]).fetchall()
    finished_by_kind: dict[str, list[float]] = {}
    for kind, started, secs in history:
        if started >= ts - STUCK_HISTORY_DAYS * 86400:
            finished_by_kind.setdefault(kind, []).append(secs)
    latency = _latency([(s, d) for k, s, d in history if k == "ker_evaluation"], ts)

    last = conn.execute(
        "SELECT epoch(ended_at), kind, ker_id FROM run_usage WHERE status='done' "
        "AND kind IS DISTINCT FROM 'query_preview' AND ended_at IS NOT NULL "
        "ORDER BY ended_at DESC LIMIT 1").fetchone()
    last_success = ({"ended_at": _iso(last[0]), "label": run_label(last[1], last[2])}
                    if last else None)

    # spend: finished runs by UTC day, plus the live meters for today
    by_day: dict[str, dict[str, dict[str, int]]] = {}
    for u in _read_usage(conn, midnight.timestamp() - (USUAL_DAYS + 1) * 86400, None):
        add_usage(by_day.setdefault(_day(u["started"]), {}), u)
    for row in live:
        for model, agg in row["_usage"].items():
            add_usage(by_day.setdefault(today, {}), {"model": model, **agg})
    today_totals = totals_of(by_day.get(today, {}))
    daily_usd = {d: t["est_usd"] for d, m in by_day.items()
                 if (t := totals_of(m))["est_usd"] is not None}
    usual, _ = usual_day(daily_usd, today)
    spend = {"today_usd": today_totals["est_usd"],
             "today_unpriced_tokens": today_totals["unpriced_tokens"], "usual_day_usd": usual}

    metering = {**ru.metering_counts(), "lost_runs": ru.lost_runs(conn)}
    price_table = price_table_of(now)

    backup_failed_at = None
    try:
        from backend.store import backup_log, backup_set
        dest = backup_set.backups_dir(store)
        made = [at.replace(tzinfo=at.tzinfo or timezone.utc) for at in
                (datetime.fromisoformat(m["created_at"])
                 for _n, m in backup_set.list_backup_dirs(dest))] if dest else []
        last_try = backup_log.last_attempt(backup_log.read(dest), max(made, default=None))
        if last_try and last_try["event"] == "backup_failed":
            backup_failed_at = last_try["at"]
    except Exception:    # noqa: BLE001 - a log fault must not hide the rest
        log.warning("The backup history could not be read.", exc_info=True)

    attention, not_evaluated = attention_items(
        sources=sources, live=live, finished_by_kind=finished_by_kind, daily_usd=daily_usd,
        today=today, last_24h=last_24h, latency=latency, metering=metering,
        price_table=price_table, now=now, backup_failed_at=backup_failed_at)
    rows = [{k: v for k, v in r.items() if k not in ("idle_s", "wait_s", "_usage")} for r in live]
    return {
        "generated_at": now.isoformat(),
        "sources": sources,
        "limiter": _limiter(),
        "running": {"running": len(live) - len(queued), "queued": len(queued),
                    "oldest_queued_s": max((r["wait_s"] for r in queued), default=None),
                    "since": ru.STARTED_AT.isoformat(), "rows": rows},
        "last_24h": last_24h, "latency": latency, "last_success": last_success,
        "spend": spend, "metering": metering, "price_table": price_table,
        "attention": attention, "not_evaluated": not_evaluated,
    }


# ── the period part ───────────────────────────────────────────────────────────

def _stage_times(runs: list[dict]) -> tuple[dict[str, list[float]], int]:
    """Seconds per stage over done runs, and how many runs had unreadable timing."""
    times: dict[str, list[float]] = {}
    skipped = 0
    for r in runs:
        if r["status"] != "done" or not r["stage_seconds"]:
            continue
        try:
            stages = {k: float(v) for k, v in json.loads(r["stage_seconds"]).items()}
            if not all(math.isfinite(v) for v in stages.values()):
                raise ValueError("not finite")
        except (ValueError, TypeError, AttributeError):
            skipped += 1
            log.warning("run %s has unreadable stage timing", r["run_id"])
            continue
        for key, secs in stages.items():
            times.setdefault(key, []).append(secs)
    return times, skipped


def _outcomes(runs: list[dict]) -> list[dict[str, Any]]:
    kinds: dict[str, dict[str, Any]] = {}
    for r in runs:
        k = kinds.setdefault(r["kind"], {"done": 0, "failed": 0, "interrupted": 0,
                                         "cancelled": 0, "secs": []})
        k[r["status"]] += 1
        if r["status"] == "done" and r["duration_s"] is not None:
            k["secs"].append(r["duration_s"])
    order = {kind: i for i, kind in enumerate(ru.KINDS)}
    out = []
    for kind in sorted(kinds, key=lambda x: (order.get(x, len(order)), str(x))):
        k = kinds[kind]
        den = k["done"] + k["failed"] + k["interrupted"]
        out.append({"kind": kind, "label": run_label(kind, None),
                    **{s: k[s] for s in ("done", "failed", "interrupted", "cancelled")},
                    "success_rate": k["done"] / den if den >= MIN_RUNS else None,
                    "p50_s": ru.percentile(k["secs"], 50)})
    return out


def _daily(runs: list[dict], usage: list[dict]) -> list[dict[str, Any]]:
    days: dict[str, dict[str, Any]] = {}

    def slot(day: str) -> dict[str, Any]:
        return days.setdefault(day, {"done": 0, "failed": 0, "cancelled": 0, "secs": [],
                                     "usage": {}})
    for r in runs:
        if r["kind"] == "query_preview":
            continue
        d = slot(_day(r["started"]))
        d["failed" if r["status"] in ("failed", "interrupted") else r["status"]] += 1
        if r["status"] == "done" and r["kind"] == "ker_evaluation" and r["duration_s"] is not None:
            d["secs"].append(r["duration_s"])
    for u in usage:
        add_usage(slot(_day(u["started"]))["usage"], u)
    out = []
    for day in sorted(days):
        d, t = days[day], totals_of(days[day]["usage"])
        timed = len(d["secs"]) >= MIN_RUNS
        out.append({"day": day, "done": d["done"], "failed": d["failed"],
                    "cancelled": d["cancelled"], "est_usd": t["est_usd"],
                    "unpriced_tokens": t["unpriced_tokens"],
                    "p50_s": ru.percentile(d["secs"], 50) if timed else None,
                    "p90_s": ru.percentile(d["secs"], 90) if timed else None,
                    "n_timed": len(d["secs"])})
    return out


def _fulltext(conn, lo: float | None) -> dict[str, Any]:
    where, args = "", []
    if lo is not None:
        where, args = "AND started_at >= to_timestamp(?) ", [lo]
    counts = {"europepmc": 0, "pmc": 0, "other": 0, "failed": 0}
    for source, status, n in conn.execute(
            "SELECT fulltext_source, fulltext_status, count(*) FROM corpus_manifest "
            "WHERE evaluation_id IN (SELECT evaluation_id FROM run_usage WHERE "
            f"kind='ker_evaluation' AND status <> 'running' {where}) "
            "GROUP BY fulltext_source, fulltext_status", args).fetchall():
        if status == "retrieved":
            counts[source if source in ("europepmc", "pmc") else "other"] += int(n)
        elif status == "upstream_error":
            counts["failed"] += int(n)
    got = counts["europepmc"] + counts["pmc"] + counts["other"]
    judged = got + counts["failed"]
    return {**counts, "success_rate": got / judged if judged >= FULLTEXT_MIN else None}


def build_period(store, range_name: str | None) -> dict[str, Any]:
    """Aggregates for one range, loaded on demand."""
    conn = store.conn
    now = datetime.now(timezone.utc)
    name, since, prev_since = ru.parse_range(range_name, now)
    lo = since.timestamp() if since else None

    runs = _read_runs(conn, lo)
    usage = _read_usage(conn, lo, None)
    by_model = _by_model(usage)
    total = totals_of(by_model)
    previous = None
    if prev_since is not None:
        previous = totals_of(_by_model(_read_usage(conn, prev_since.timestamp(), lo)))["est_usd"]

    stage_times, skipped = _stage_times(runs)
    by_stage = [{"stage": k, "runs": len(v), "p50_s": ru.percentile(v, 50),
                 "p90_s": ru.percentile(v, 90), "max_s": max(v)}
                for k, v in sorted(stage_times.items())]

    per_run: dict[str, dict[str, dict[str, int]]] = {}
    for u in usage:
        add_usage(per_run.setdefault(u["run_id"], {}), u)
    ranked = []
    for r in runs:
        t = totals_of(per_run.get(r["run_id"], {}))
        ranked.append({"run_id": r["run_id"], "label": run_label(r["kind"], r["ker_id"]),
                       "kind": r["kind"], "status": r["status"], "model": r["model"],
                       "started_at": _iso(r["started"]), "duration_s": r["duration_s"],
                       "total_tokens": t["total_tokens"], "est_usd": t["est_usd"]})
    ranked.sort(key=lambda x: (x["est_usd"] is None, -(x["est_usd"] or 0.0)))

    return {
        "generated_at": now.isoformat(), "range": name,
        "outcomes": _outcomes(runs),
        "daily": _daily(runs, usage),
        "spend": {"est_usd": total["est_usd"], "unpriced_tokens": total["unpriced_tokens"],
                  "previous_est_usd": previous},
        "by_stage": by_stage, "stage_rows_skipped": skipped,
        "by_model": [{"model": m, **{k: a[k] for k in (
            "calls", "retries", "errors", "input_tokens", "output_tokens",
            "cache_read_tokens", "cache_write_tokens")},
            "total_tokens": _tokens(a), "est_usd": totals_of({m: a})["est_usd"]}
            for m, a in sorted(by_model.items())],
        "costliest": {"rows": ranked[:COSTLIEST_LIMIT], "total_runs": len(runs),
                      "total_usd": total["est_usd"]},
        "fulltext": _fulltext(conn, lo),
        "price_table": {"as_of": ru.PRICES_AS_OF, "note": ru.PRICE_NOTE},
    }
