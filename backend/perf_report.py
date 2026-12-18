"""The platform performance payload for ``GET /admin/performance``.

Reads the ``run_usage`` tables (finished runs), the live meters (running runs),
the source status cache, the sessions and the limiter, and shapes them into one
JSON document. Dollars are computed here from token counts; nothing in the
payload carries an e-mail address, a key or paper text. Users appear by display
name only.
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from typing import Any

from backend import run_usage as ru

# ── attention thresholds, in one place ────────────────────────────────────────

STUCK_FACTOR = 3.0            # running longer than this times the p90 of its kind
STUCK_MIN_FINISHED = 5        # finished runs of that kind needed to judge
STUCK_IDLE_FACTOR = 1.0       # and no progress for at least this times the p90
SPIKE_FACTOR = 2.0            # today's tokens over this times the 7-day daily median
SPIKE_MIN_DAYS = 3            # days of history needed to judge
ERROR_RATE_LIMIT = 0.10       # failed runs over runs in range
ERROR_MIN_RUNS = 5
QUEUE_WAIT_LIMIT_S = 300.0
BY_RUN_LIMIT = 200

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
    """Token totals and the dollar estimate over a ``{model: totals}`` mapping."""
    out = _empty()
    costs: list[float | None] = []
    for model, agg in by_model.items():
        for k in out:
            out[k] += agg[k]
        costs.append(ru.cost_usd(model, agg["input_tokens"], agg["output_tokens"],
                                 agg["cache_read_tokens"], agg["cache_write_tokens"]))
    return {**out, "total_tokens": _tokens(out),
            "est_usd": ru.sum_costs(costs) if costs else 0.0}


def _row(label_key: str, key: str, by_model: dict[str, dict[str, int]]) -> dict[str, Any]:
    t = totals_of(by_model)
    return {label_key: key, "input_tokens": t["input_tokens"], "output_tokens": t["output_tokens"],
            "cache_read_tokens": t["cache_read_tokens"],
            "cache_write_tokens": t["cache_write_tokens"],
            "total_tokens": t["total_tokens"], "est_usd": t["est_usd"]}


def duration_stats(values: list[float]) -> dict[str, float]:
    return {"runs": len(values), "mean_s": sum(values) / len(values),
            "p50_s": ru.percentile(values, 50), "p90_s": ru.percentile(values, 90),
            "max_s": max(values)}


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
    """A source that is down is critical. The status cache keeps only the latest
    check, so two consecutive checks cannot be compared; one down is reported."""
    found = []
    epmc = status.get("europe_pmc") or {}
    if epmc.get("search") == "down":
        found.append(("source_epmc_search_down", "Europe PMC search is down"))
    if epmc.get("fulltext") == "down":
        found.append(("source_epmc_fulltext_down", "Europe PMC full text is down"))
    if (status.get("ncbi_pmc") or {}).get("fulltext") == "down":
        found.append(("source_ncbi_down", "NCBI PMC full text is down"))
    return [{"severity": "critical", "code": c, "label": t, "link": None} for c, t in found]


def cost_spike(daily_tokens: dict[str, int], today: str) -> bool:
    """Today's tokens above SPIKE_FACTOR times the median of the earlier days with
    data (at most 7), given at least SPIKE_MIN_DAYS of them."""
    earlier = sorted((d for d in daily_tokens if d < today), reverse=True)[:7]
    if len(earlier) < SPIKE_MIN_DAYS:
        return False
    return daily_tokens.get(today, 0) > SPIKE_FACTOR * ru.median([daily_tokens[d] for d in earlier])


def attention_items(*, status: dict[str, Any], live: list[dict[str, Any]],
                    finished_by_kind: dict[str, list[float]], daily_tokens: dict[str, int],
                    today: str, runs: int, failed: int) -> list[dict[str, Any]]:
    items = source_problems(status)
    for row in stuck_runs(live, finished_by_kind):
        items.append({"severity": "warning", "code": "run_stuck",
                      "label": f"{row['label']} has been running for "
                               f"{int(row['running_for_s'] // 60)} min with no progress",
                      "link": None})
    if cost_spike(daily_tokens, today):
        items.append({"severity": "warning", "code": "cost_spike",
                      "label": "Token use today is more than twice the usual day", "link": None})
    if runs >= ERROR_MIN_RUNS and failed / runs > ERROR_RATE_LIMIT:
        items.append({"severity": "warning", "code": "error_rate",
                      "label": f"{failed} of {runs} runs failed in this range", "link": None})
    waits = [r for r in live if (r.get("wait_s") or 0) > QUEUE_WAIT_LIMIT_S]
    if waits:
        items.append({"severity": "warning", "code": "queue_wait",
                      "label": f"{len(waits)} run(s) waited over {int(QUEUE_WAIT_LIMIT_S // 60)} min to start",
                      "link": None})
    return items


# ── reading the store ─────────────────────────────────────────────────────────

def _day(epoch: float) -> str:
    return datetime.fromtimestamp(epoch, timezone.utc).strftime("%Y-%m-%d")


def _kpis(runs: list[dict], usage_by_model: dict[str, dict[str, int]]) -> dict[str, Any]:
    finished = [r for r in runs if r["status"] in ru.FINISHED]
    failed = sum(1 for r in finished if r["status"] == "failed")
    t = totals_of(usage_by_model)
    return {"runs": len(finished), "failed": failed,
            "error_rate": (failed / len(finished)) if finished else None,
            "tokens_total": t["total_tokens"], "est_usd": t["est_usd"],
            "median_duration_s": ru.median([r["duration_s"] for r in finished
                                            if r["duration_s"] is not None])}


def _read_runs(conn, lo: float | None, hi: float | None) -> list[dict]:
    where, args = ["1=1"], []
    if lo is not None:
        where.append("epoch(started_at) >= ?")
        args.append(lo)
    if hi is not None:
        where.append("epoch(started_at) < ?")
        args.append(hi)
    rows = conn.execute(
        "SELECT run_id, kind, user_id, evaluation_id, aop_eval_id, ker_id, status, "
        "epoch(started_at), duration_s, queue_wait_s, CAST(stage_seconds AS VARCHAR), model "
        f"FROM run_usage WHERE {' AND '.join(where)} AND status <> 'running' "
        "ORDER BY started_at DESC", args).fetchall()
    keys = ("run_id", "kind", "user_id", "evaluation_id", "aop_eval_id", "ker_id", "status",
            "started", "duration_s", "queue_wait_s", "stage_seconds", "model")
    return [dict(zip(keys, r)) for r in rows]


def _read_usage(conn, lo: float | None, hi: float | None) -> list[dict]:
    where, args = ["u.status <> 'running'"], []
    if lo is not None:
        where.append("epoch(u.started_at) >= ?")
        args.append(lo)
    if hi is not None:
        where.append("epoch(u.started_at) < ?")
        args.append(hi)
    rows = conn.execute(
        "SELECT u.run_id, epoch(u.started_at), l.model, l.stage, l.calls, l.input_tokens, "
        "l.output_tokens, l.cache_read_tokens, l.cache_write_tokens, l.retries, l.errors "
        f"FROM run_llm_usage l JOIN run_usage u USING (run_id) WHERE {' AND '.join(where)}",
        args).fetchall()
    keys = ("run_id", "started", "model", "stage", "calls", "input_tokens", "output_tokens",
            "cache_read_tokens", "cache_write_tokens", "retries", "errors")
    return [dict(zip(keys, r)) for r in rows]


def _papers_read(conn, evaluation_ids: list[str]) -> dict[str, int]:
    if not evaluation_ids:
        return {}
    marks = ", ".join("?" for _ in evaluation_ids)
    rows = conn.execute(
        "SELECT evaluation_id, count(*) FROM corpus_manifest WHERE fulltext_status='retrieved' "
        f"AND evaluation_id IN ({marks}) GROUP BY evaluation_id", evaluation_ids).fetchall()
    return {e: int(n) for e, n in rows}


def _source_rows(conn, evaluation_ids: list[str]) -> list[dict[str, Any]]:
    counts = {"europepmc": 0, "pmc": 0}
    failures = 0
    if evaluation_ids:
        marks = ", ".join("?" for _ in evaluation_ids)
        for source, status, n in conn.execute(
                "SELECT fulltext_source, fulltext_status, count(*) FROM corpus_manifest "
                f"WHERE evaluation_id IN ({marks}) GROUP BY fulltext_source, fulltext_status",
                evaluation_ids).fetchall():
            if status == "retrieved" and source in counts:
                counts[source] += int(n)
            elif status == "upstream_error":
                failures += int(n)
    total = sum(counts.values())
    # A failed download records no source, so failures are shown against the
    # primary source, Europe PMC; NCBI PMC is only tried after it.
    return [{"source": s, "fulltexts": counts[s],
             "share": (counts[s] / total) if total else 0.0,
             "failures": failures if s == "europepmc" else 0} for s in ("europepmc", "pmc")]


def _signed_in(conn) -> dict[str, Any]:
    rows = conn.execute(
        "SELECT u.id, u.name, u.role, epoch(max(s.created_at)) FROM sessions s "
        "JOIN users u ON u.id = s.user_id WHERE s.expires_at > now() AND u.deleted_at IS NULL "
        "GROUP BY u.id, u.name, u.role ORDER BY max(s.created_at) DESC").fetchall()
    last = dict(conn.execute(
        "SELECT user_id, epoch(max(started_at)) FROM run_usage WHERE user_id IS NOT NULL "
        "GROUP BY user_id").fetchall())
    iso = lambda e: datetime.fromtimestamp(e, timezone.utc).isoformat()   # noqa: E731
    return {"signed_in_now": len(rows),
            "rows": [{"display_name": name, "role": role, "signed_in_since": iso(since),
                      "last_active": iso(max(since, last.get(uid) or 0))}
                     for uid, name, role, since in rows]}


def _live_rows(store, jobs: dict, names: dict[str, str]) -> list[dict[str, Any]]:
    projects = {p["id"]: p["name"] for p in store.list_projects(None)}
    now = time.time()
    rows = []
    for job_id, job in list(jobs.items()):
        if job.get("status") not in ("queued", "running"):
            continue
        meter = job.get("meter")
        snap = meter.snapshot() if meter is not None else None
        kind = (snap or {}).get("kind") or {"ker": "ker_evaluation", "aop_ker": "ker_evaluation",
                                            "aop_derive": "aop_derive",
                                            "reassess": "reassess"}.get(job.get("kind"), "ker_evaluation")
        created = job.get("started_at") or now
        by_model = {}
        for r in (snap or {}).get("rows", []):
            add_usage(by_model, r)
        t = totals_of(by_model)
        uid = job.get("owner_id")
        queued = job.get("status") == "queued"
        qwait = getattr(meter, "queue_wait_s", None)
        rows.append({
            "job_id": job_id, "kind": kind,
            "label": run_label(kind, job.get("ker_id") or (meter.ker_id if meter else None)),
            "project_name": projects.get(job.get("project_id")),
            "run_by": names.get(uid) if uid else None,
            "status": "queued" if queued else "running",
            "stage": (snap or {}).get("stage"),
            "progress_done": None, "progress_total": None,
            "running_for_s": round(snap["elapsed_s"] if snap and not queued else now - created, 1),
            "queue_wait_s": qwait,
            "tokens_input": t["input_tokens"] + t["cache_read_tokens"] + t["cache_write_tokens"],
            "tokens_output": t["output_tokens"], "est_usd": t["est_usd"],
            "model": (snap or {}).get("model"),
            # Used by the attention rules only; dropped before the payload leaves.
            "idle_s": (snap or {}).get("idle_s", 0.0),
            "wait_s": qwait if qwait is not None else (now - created if queued else 0.0),
        })
    return rows


def build_payload(store, jobs: dict, range_name: str | None) -> dict[str, Any]:
    from backend.llm_concurrency import get_limiter
    from backend.retrieval import source_status

    conn = store.conn
    now = datetime.now(timezone.utc)
    name, since, prev_since = ru.parse_range(range_name, now)
    lo = since.timestamp() if since else None
    prev_lo = prev_since.timestamp() if prev_since else None

    runs = _read_runs(conn, lo, None)
    usage = _read_usage(conn, lo, None)
    prev_runs = _read_runs(conn, prev_lo, lo) if lo is not None else []
    prev_usage = _read_usage(conn, prev_lo, lo) if lo is not None else []

    names: dict[str, str] = {}
    def display(uid: str | None) -> str | None:
        if not uid:
            return None
        if uid not in names:
            user = store.get_user(uid)
            names[uid] = (user or {}).get("name") or "a deleted user"
        return names[uid]
    for job in jobs.values():
        display(job.get("owner_id"))

    by_model: dict[str, dict[str, int]] = {}
    by_run: dict[str, dict[str, dict[str, int]]] = {}
    by_day: dict[str, dict[str, dict[str, int]]] = {}
    for u in usage:
        add_usage(by_model, u)
        add_usage(by_run.setdefault(u["run_id"], {}), u)
        add_usage(by_day.setdefault(_day(u["started"]), {}), u)
    prev_by_model: dict[str, dict[str, int]] = {}
    for u in prev_usage:
        add_usage(prev_by_model, u)

    kpis = _kpis(runs, by_model)
    prev_k = _kpis(prev_runs, prev_by_model)
    finished = [r for r in runs if r["status"] in ru.FINISHED]
    kers = [r for r in finished if r["kind"] == "ker_evaluation" and r["evaluation_id"]]
    papers = _papers_read(conn, [r["evaluation_id"] for r in kers])
    kpis["median_papers_per_ker"] = ru.median([papers.get(r["evaluation_id"], 0) for r in kers])
    kpis["previous"] = {k: prev_k[k] for k in
                        ("runs", "tokens_total", "est_usd", "median_duration_s", "error_rate")}

    # time
    stage_times: dict[str, list[float]] = {}
    for r in finished:
        try:
            stages = json.loads(r["stage_seconds"]) if r["stage_seconds"] else {}
        except ValueError:
            stages = {}
        for key, secs in stages.items():
            stage_times.setdefault(key, []).append(float(secs))
    ker_times: dict[str, list[float]] = {}
    for r in finished:
        if r["kind"] == "ker_evaluation" and r["ker_id"] and r["duration_s"] is not None:
            ker_times.setdefault(r["ker_id"], []).append(r["duration_s"])
    time_block = {
        "by_stage": [{"stage": k, **duration_stats(v)} for k, v in sorted(stage_times.items())],
        "by_ker": [{"ker_id": k, **duration_stats(v)} for k, v in sorted(ker_times.items())],
        "run_durations_s": [r["duration_s"] for r in reversed(finished) if r["duration_s"] is not None],
    }

    # cost
    by_run_rows = []
    for r in runs[:BY_RUN_LIMIT]:
        agg = by_run.get(r["run_id"], {})
        t = totals_of(agg)
        by_run_rows.append({
            **_row("run_id", r["run_id"], agg), "kind": r["kind"],
            "label": run_label(r["kind"], r["ker_id"]), "model": r["model"],
            "started_at": datetime.fromtimestamp(r["started"], timezone.utc).isoformat(),
            "duration_s": r["duration_s"], "status": r["status"],
            "papers_read": papers.get(r["evaluation_id"]) if r["kind"] == "ker_evaluation" else None,
            "calls": t["calls"], "retries": t["retries"], "errors": t["errors"]})
    cost_block = {
        "by_model": [_row("model", m, {m: a}) for m, a in sorted(by_model.items())],
        "by_day": [{**_row("day", d, mm), "model_breakdown": [
            {"model": m, "input_tokens": a["input_tokens"] + a["cache_read_tokens"] + a["cache_write_tokens"],
             "output_tokens": a["output_tokens"],
             "est_usd": ru.cost_usd(m, a["input_tokens"], a["output_tokens"],
                                    a["cache_read_tokens"], a["cache_write_tokens"])}
            for m, a in sorted(mm.items())]} for d, mm in sorted(by_day.items())],
        "by_run": by_run_rows,
    }

    # live runs and attention
    live = _live_rows(store, jobs, names)
    finished_by_kind: dict[str, list[float]] = {}
    for r in finished:
        if r["status"] == "done" and r["duration_s"] is not None:
            finished_by_kind.setdefault(r["kind"], []).append(r["duration_s"])
    week = _read_usage(conn, (now.timestamp() - 8 * 86400), None)
    daily: dict[str, int] = {}
    for u in week:
        daily[_day(u["started"])] = daily.get(_day(u["started"]), 0) + _tokens(u)
    status = source_status.get_status()
    attention = attention_items(
        status=status, live=live, finished_by_kind=finished_by_kind, daily_tokens=daily,
        today=now.strftime("%Y-%m-%d"), runs=kpis["runs"], failed=kpis["failed"])
    for row in live:
        for private in ("idle_s", "wait_s"):
            row.pop(private)

    try:
        limiter = get_limiter().snapshot()
    except Exception:    # noqa: BLE001 - a limiter fault must not hide the rest
        limiter = {}
    return {
        "generated_at": now.isoformat(), "range": name, "sources": status,
        "users": _signed_in(conn),
        "running": {"running": sum(1 for r in live if r["status"] == "running"),
                    "queued": sum(1 for r in live if r["status"] == "queued"),
                    "rows": live},
        "kpis": kpis, "time": time_block, "cost": cost_block,
        "sources_usage": {"rows": _source_rows(conn, [r["evaluation_id"] for r in kers])},
        "attention": attention,
        "price_table": {"as_of": ru.PRICES_AS_OF, "models": ru.PRICES, "note": ru.PRICE_NOTE},
        "unattributed": {"calls": ru.unattributed_calls()},
        "limiter": limiter,
    }
