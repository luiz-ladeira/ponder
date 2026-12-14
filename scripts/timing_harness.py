#!/usr/bin/env python3
"""Wall-clock timing harness for a Ponder KER assessment (latency work, Phase 5).

Drives a RUNNING Ponder backend over HTTP: POSTs /evaluate, streams the job's
progress events, timestamps each one locally, and reports total time plus the
slowest stages (largest gaps between consecutive progress messages). Stdlib only.

The sandbox has no provider key and no network, so run this on the machine hosting
the backend, with the LLM provider's API key configured in Ponder:

    python scripts/timing_harness.py --ker 31 --force-new
    python scripts/timing_harness.py --ker 31 --url http://127.0.0.1:8010 --top 12

Compare presets by setting Fast/Balanced/Thorough in Settings between runs, or
toggle ENABLE_SHARDED_GATHER / EXTRACTION_MODEL / VERDICT_MODEL and re-run.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request


def _post(url: str, payload: dict) -> dict:
    data = json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data, method="POST",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())


def _stream(url: str):
    """Yield successive SSE `data:` payloads from a Ponder job stream."""
    with urllib.request.urlopen(url, timeout=3600) as r:
        for raw in r:
            line = raw.decode("utf-8", "replace").rstrip("\n").rstrip("\r")
            if line.startswith("data:"):
                yield line[5:].lstrip(" ")


def main() -> int:
    ap = argparse.ArgumentParser(description="Ponder assessment timing harness")
    ap.add_argument("--url", default="http://127.0.0.1:8010", help="backend base URL")
    ap.add_argument("--ker", required=True, help="KER id to assess (e.g. 31)")
    ap.add_argument("--force-new", action="store_true", help="force a fresh run (ignore cache)")
    ap.add_argument("--top", type=int, default=10, help="how many slowest stages to report")
    args = ap.parse_args()

    base = args.url.rstrip("/")
    print(f"POST {base}/evaluate  ker_id={args.ker}  force_new={args.force_new}")
    resp = _post(f"{base}/evaluate", {"ker_id": str(args.ker), "force_new": args.force_new})
    if resp.get("status") == "existing":
        print(f"Evaluation already cached (id={resp.get('evaluation_id')}). "
              f"Re-run with --force-new to time a fresh assessment.")
        return 0
    job_id = resp["job_id"]
    print(f"job_id={job_id}\n--- progress (elapsed | Δ since previous) ---")

    t0 = time.monotonic()
    prev = t0
    events: list[tuple[float, float, str]] = []  # (elapsed, delta, msg)
    eval_id = None
    status = "running"
    for msg in _stream(f"{base}/jobs/{job_id}/stream"):
        now = time.monotonic()
        elapsed, delta = now - t0, now - prev
        prev = now
        if msg.startswith("[DONE]"):
            eval_id = msg[6:].strip()
            status = "done"
            break
        if msg.startswith("[ERROR]"):
            status = "error: " + msg[7:].strip()
            break
        if msg.startswith("[CANCELLED]"):
            status = "cancelled"
            break
        events.append((elapsed, delta, msg))
        print(f"  {elapsed:7.1f}s | +{delta:6.1f}s | {msg}")

    total = time.monotonic() - t0
    print(f"\n--- result: {status}" + (f"  eval_id={eval_id}" if eval_id else "") + " ---")
    print(f"TOTAL wall-clock: {total:.1f}s  ({len(events)} progress events)")

    if events:
        slowest = sorted(events, key=lambda e: e[1], reverse=True)[:args.top]
        print(f"\n--- {len(slowest)} slowest stages (Δ between consecutive messages) ---")
        for elapsed, delta, msg in slowest:
            print(f"  +{delta:6.1f}s  at {elapsed:7.1f}s  | {msg[:90]}")
    return 0 if status == "done" else 1


if __name__ == "__main__":
    sys.exit(main())
