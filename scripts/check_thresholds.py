#!/usr/bin/env python
"""NL-64. Apply the committed acceptance criteria to a campaign. Pass or fail.

    python scripts/check_thresholds.py --plan docs/benchmark/rating_thresholds.json \
        --measurement eval/campaign_replacement.json --arm replacement

Exit status is the gate: 0 every criterion passed, 1 any criterion failed or
failed closed, 2 usage or an unusable threshold file. There is no third outcome,
and a thin slice is a failure rather than a skip.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.eval.thresholds import ThresholdError, evaluate, load  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plan", default="docs/benchmark/rating_thresholds.json")
    ap.add_argument("--measurement", required=True)
    ap.add_argument("--arm", default="replacement", choices=("baseline", "replacement"))
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    try:
        spec = load(args.plan)
    except (ThresholdError, OSError) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2

    measurement = json.loads(Path(args.measurement).read_text())
    if measurement.get("undersized"):
        print(f"note: {measurement.get('warning')}", file=sys.stderr)

    result = evaluate(spec, measurement, arm=args.arm)
    for c in result.criteria:
        mark = "PASS" if c.passed else "FAIL"
        print(f"{mark}  {c.id:<34} {c.name}")
        print(f"      {c.reason}")
    for note in result.notes:
        print(f"note: {note}")
    print(f"\ngate: {'PASS' if result.passed else 'FAIL'} "
          f"({sum(1 for c in result.criteria if not c.passed)} of "
          f"{len(result.criteria)} criteria failed)")
    if args.out:
        Path(args.out).write_text(json.dumps(result.to_dict(), indent=2) + "\n")
    return 0 if result.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
