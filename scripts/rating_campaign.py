#!/usr/bin/env python
"""NL-62. Run K KERs by n replicates and write the per-axis vote block.

This is the campaign driver. It owns the DESIGN — which KERs, how many
replicates, which arm, what is recorded — and nothing else: the pipeline call is
injected, so the driver runs offline in a test and against a live key under
``make campaign``.

    python scripts/rating_campaign.py --plan docs/benchmark/rating_thresholds.json \
        --fixtures tests/fixtures/eval --out eval/campaign_baseline.json \
        --arm baseline --runner replay:recorded.json

What it records per (KER, run, axis), and why each field is not optional:

* the published level and its ``abstention_kind`` — a parse failure is not a
  level, and an evidence-gate abstention is not a parse failure;
* the ``k`` vote members (NL-60). Vote members read an identical evidence set by
  construction, so this is the only field that identifies rating-stage variance
  with the evidence fixed. Without it the variance decomposition is NOT
  identified and the driver says so in the output rather than reporting a number;
* the selected supporting spans and their source papers, so NL-63's evidence-set
  reproducibility is computed from the same campaign rather than a second one;
* the arm fingerprint of every run. A run whose fingerprint differs from the
  locked arm is EXCLUDED by name.

The driver refuses to start when the threshold file has not been committed, and
refuses to run fewer KERs or replicates than the committed design: a campaign
sized after the fact is not the campaign that was pre-registered.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.eval.arms import arm_from_fingerprint              # noqa: E402
from backend.eval.frozen import FrozenFixture, replay           # noqa: E402
from backend.eval.harness import campaign_report                # noqa: E402
from backend.eval.metrics import jaccard                        # noqa: E402
from backend.eval.thresholds import load as load_thresholds     # noqa: E402

#: Measured on the 21 archived runs and the 2026-12-02 cost envelope. Printed
#: before any live campaign starts, because the owner authorises the spend.
COST_PER_FULL_RUN = {
    "calls": 117,
    "input_tokens": 3_100_000,
    "output_tokens": 380_000,
    "wall_seconds_mean": 931,
    "wall_seconds_median": 770,
    "source": ("call count and tokens from the 2026-12-02 LLM lane cost envelope "
               "(default caps, P=60); wall time from the 21 archived run summaries. "
               "Both provisional: the token means come from one 2.5-minute ledger "
               "window on one model family."),
}


def estimate_cost(k_kers: int, n_runs: int, *, tier: str) -> dict:
    """What the owner is being asked to authorise, before anything runs."""
    runs = k_kers * n_runs
    if tier == "full":
        per = COST_PER_FULL_RUN
        return {"tier": "full pipeline (NL-62)", "runs": runs,
                "calls": runs * per["calls"],
                "input_tokens": runs * per["input_tokens"],
                "output_tokens": runs * per["output_tokens"],
                "wall_seconds_serial": runs * per["wall_seconds_mean"],
                "note": per["source"]}
    # tier 1: rating calls only, 3 axes, k vote members each
    per_run_calls = 3 * 3
    return {"tier": "frozen-evidence replay (LLM-07 tier 1)", "runs": runs,
            "calls": runs * per_run_calls,
            "input_tokens": runs * per_run_calls * 26_376,
            "output_tokens": runs * per_run_calls * 3_242,
            "note": ("rating calls only, three axes at k=3; token means from the "
                     "same provisional ledger window.")}


class ReplayRunner:
    """A recorded pipeline. Offline, deterministic, and never invents a reply."""

    def __init__(self, path: Path):
        self._data = json.loads(Path(path).read_text())

    def __call__(self, *, axis: str, statement_ids, replicate: int,
                 fixture_id: str) -> dict:
        try:
            return self._data[fixture_id][axis][replicate]
        except (KeyError, IndexError) as exc:
            raise KeyError(f"no recorded reply for {fixture_id}/{axis}/"
                           f"replicate {replicate}.") from exc


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plan", default="docs/benchmark/rating_thresholds.json")
    ap.add_argument("--fixtures", default="tests/fixtures/eval")
    ap.add_argument("--out", required=True)
    ap.add_argument("--arm", default="replacement", choices=("baseline", "replacement"))
    ap.add_argument("--runner", default=None,
                    help="replay:<file>, or omit to print the cost and stop")
    ap.add_argument("--k", type=int, default=None, help="replicates per KER")
    ap.add_argument("--allow-undersized", action="store_true",
                    help="run below the committed K or n. The output is marked "
                         "UNDERSIZED and every criterion on it fails closed.")
    ap.add_argument("--bootstrap", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=20261210)
    args = ap.parse_args()

    spec = load_thresholds(args.plan)
    design = spec["design"]
    k_target, n_target = int(design["K"]), int(design["n_per_ker"])
    n_runs = args.k or n_target

    files = []
    for f in sorted(Path(args.fixtures).glob("*.json")):
        try:
            if json.loads(f.read_text()).get("schema") == "ponder.frozen_fixture/1":
                files.append(f)
        except Exception:
            continue
    fixtures = [FrozenFixture.load(f) for f in files]

    cost = estimate_cost(len(fixtures), n_runs, tier="full")
    print(f"design: K={k_target}, n={n_target} (committed in {args.plan})")
    print(f"this run: K={len(fixtures)}, n={n_runs}")
    print(f"estimated spend: {cost['runs']} runs, {cost['calls']:,} calls, "
          f"{cost['input_tokens'] / 1e6:.1f} M input tokens, "
          f"{cost['output_tokens'] / 1e6:.2f} M output tokens, "
          f"{cost['wall_seconds_serial'] / 3600:.1f} h serial wall time.")
    print(f"  {cost['note']}")

    committed = estimate_cost(k_target, n_target, tier="full")
    tier1 = estimate_cost(k_target, n_target, tier="tier1")
    print(f"\nTHE COMMITTED DESIGN, K={k_target} by n={n_target} — what the owner "
          f"is asked to authorise:")
    print(f"  full pipeline: {committed['runs']} runs, {committed['calls']:,} calls, "
          f"{committed['input_tokens'] / 1e6:.0f} M input tokens, "
          f"{committed['output_tokens'] / 1e6:.1f} M output tokens, "
          f"{committed['wall_seconds_serial'] / 3600:.0f} h serial wall time.")
    print(f"  frozen-evidence replay only: {tier1['calls']:,} calls, "
          f"{tier1['input_tokens'] / 1e6:.0f} M input tokens.")
    print("  Both figures are PROVISIONAL. Nothing here has been run: no provider "
          "key is configured, so no rating can be produced.\n")

    undersized = len(fixtures) < k_target or n_runs < n_target
    if not args.runner:
        print("no --runner given: cost printed, nothing run.")
        return 0
    if undersized and not args.allow_undersized:
        print(f"refused: the committed design is K={k_target}, n={n_target} and this "
              f"would run K={len(fixtures)}, n={n_runs}. A campaign sized after the "
              f"fact is not the campaign that was pre-registered. Pass "
              f"--allow-undersized to produce a report marked UNDERSIZED, on which "
              f"every criterion fails closed.", file=sys.stderr)
        return 1

    if not args.runner.startswith("replay:"):
        print(f"refused: unknown runner {args.runner!r}. A live campaign needs a "
              f"configured provider and is started by `make campaign`.",
              file=sys.stderr)
        return 2

    runner = ReplayRunner(Path(args.runner.split(":", 1)[1]))
    arm = arm_from_fingerprint(fixtures[0].fingerprint) if fixtures else None
    outcomes = []
    evidence_overlap = {}
    for fx in fixtures:
        outcomes.extend(replay(fx, rate=runner, axes=list(design["axes"]),
                               k=n_runs, arm_id=arm.arm_id if arm else "",
                               run_prefix="run"))
        evidence_overlap[fx.ker_id] = _selected_overlap(fx)

    report = campaign_report(outcomes, arm=arm, axes=design["axes"],
                             b=args.bootstrap, seed=args.seed, cost=cost)
    report["undersized"] = undersized
    report["arm_role"] = args.arm
    report["evidence_set_overlap"] = evidence_overlap
    if undersized:
        report["warning"] = (
            f"UNDERSIZED: K={len(fixtures)} against a committed {k_target}, "
            f"n={n_runs} against a committed {n_target}. Every criterion read off "
            f"this report fails closed.")
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(f"written: {args.out}")
    for axis, block in sorted(report["axes"].items()):
        pc = block["pooled_concordance"]
        print(f"  {axis}: concordance {pc['point']} "
              f"[{pc['lo']}, {pc['hi']}] over {pc['n_clusters']} KER(s)")
    return 0


def _selected_overlap(fixture: FrozenFixture) -> dict:
    """NL-63 on a frozen fixture: the selected set is one set, so overlap is 1.0.

    Recorded anyway, and recorded as a degenerate case rather than omitted: the
    quantity NL-63 publishes is the overlap of the ADMITTED set between full
    replicate runs, which a frozen fixture holds constant by construction. A
    campaign that replays one fixture must not report 1.0 as a measurement of the
    extraction layer.
    """
    from backend.eval.frozen import invariants
    inv = invariants(fixture)
    by_paper = {s["pmcid"] for s in fixture.statements if s["id"] in set(inv["selected_ids"])}
    return {
        "selected_span_jaccard": 1.0,
        "source_paper_jaccard": 1.0,
        "n_selected": len(inv["selected_ids"]),
        "n_source_papers": len(by_paper),
        "degenerate": True,
        "note": ("A frozen fixture holds the admitted set constant, so these are 1.0 "
                 "by construction and measure the replay path, not the extraction "
                 "layer. The NL-63 figure to publish comes from full replicate runs: "
                 "the 2026-10-23 baseline on retired code was 0.16 to 0.27 on "
                 "selected supporting spans and 0.53 to 0.80 on their source papers."),
    }


if __name__ == "__main__":
    raise SystemExit(main())
