#!/usr/bin/env python
"""LLM-07. The frozen-evidence evaluation harness, tier 1.

Four roadmap items each name a measurement that cannot currently be taken. This
is the instrument that takes them. Tier 1 only: a frozen evidence set loaded from
stored records, no retrieval and no extraction, k repetitions per arm, and three
scored tasks — rating agreement under repetition, deterministic invariance, and
citation binding.

    make eval ARM_A=<sha> ARM_B=<sha>
    python scripts/eval_harness.py --fixtures tests/fixtures/eval \
        --arm-a <sha> --arm-b <sha> --k 5 --out eval_report.json

**An arm is the triple (prompt_bundle_sha, model ids by role, cap bundle).** The
harness refuses to compare two arms whose bundle sha is equal while their
per-prompt hashes differ: until the bundle hash covers every system instruction,
two genuinely different arms can present as one, and the comparison would
attribute a prompt change to a model change.

**Raters.** ``--rater replay:<file>`` reads recorded replies and makes no network
call; it is what CI runs. ``--rater live`` requires a configured provider and is
what ``make eval`` runs. There is no third option: a harness that silently
degrades from live to stub would publish a stub's agreement as a measurement.

Exit status: 0 both arms ran and every deterministic quantity held; 1 a
deterministic quantity moved or an arm was refused; 2 usage.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.eval.arms import ArmMismatch, arm_from_fingerprint   # noqa: E402
from backend.eval.frozen import FrozenFixture, invariants, replay  # noqa: E402
from backend.eval.harness import eval_report                       # noqa: E402

AXES = ("biological_plausibility", "empirical_support", "quantitative_understanding")


class ReplayRater:
    """Replies read from a recorded file. Deterministic, offline, auditable.

    The file is ``{arm_id: {fixture_id: {axis: [reply, ...]}}}``. A missing reply
    is an ERROR, not an empty rating: a harness that invents a reply when its
    recording runs out is measuring itself.
    """

    def __init__(self, path: Path, arm_id: str):
        self._data = json.loads(Path(path).read_text())
        self._arm = arm_id

    def __call__(self, *, axis: str, statement_ids, replicate: int,
                 fixture_id: str) -> dict:
        try:
            return self._data[self._arm][fixture_id][axis][replicate]
        except (KeyError, IndexError) as exc:
            raise KeyError(
                f"the replay file has no reply for arm {self._arm}, fixture "
                f"{fixture_id}, axis {axis}, replicate {replicate}. Record it or "
                f"lower --k; the harness will not invent one.") from exc


def live_rater(arm_id: str):
    """A live provider call. Refuses to start without a configured key."""
    import os
    if not (os.getenv("ANTHROPIC_API_KEY") or "").strip():
        raise SystemExit(
            "refused: --rater live needs a configured provider key and none is set. "
            "No rating can be produced without one, and a stub's agreement is not a "
            "measurement. Use --rater replay:<file> for an offline run.")

    from backend.assessment import verdict_engine   # imported late: it pulls the stack

    def rate(*, axis: str, statement_ids, replicate: int, fixture_id: str) -> dict:
        raise SystemExit(
            "refused: the live rating path needs the frozen-evidence context builder "
            "that NL-37's replay harness owns. Wire it here when NL-37 lands; until "
            "then this harness runs offline against --rater replay. "
            f"(arm {arm_id}, axis {axis}, fixture {fixture_id}, replicate {replicate}, "
            f"{len(statement_ids)} selected statement(s), verdict_engine "
            f"{verdict_engine.__name__} present.)")
    return rate


def load_fixtures(path: Path) -> list[FrozenFixture]:
    """Every frozen fixture under *path*, and nothing else.

    A file in the directory that is not a fixture is SKIPPED rather than coerced:
    a recorded-replies file living beside the fixtures must not become a fixture
    with a plausible-looking empty statement list.
    """
    out: list[FrozenFixture] = []
    for f in sorted(Path(path).glob("*.json")):
        try:
            if json.loads(f.read_text()).get("schema") != "ponder.frozen_fixture/1":
                continue
        except Exception:
            continue
        out.append(FrozenFixture.load(f))
    if not out:
        raise SystemExit(f"refused: no frozen fixture found under {path}.")
    return out


def run_arm(fixtures, *, arm_id: str, rater, k: int, axes):
    outcomes, invs, = [], {}
    for fx in fixtures:
        invs[fx.fixture_id] = invariants(fx)
        outcomes.extend(replay(fx, rate=rater, axes=list(axes), k=k, arm_id=arm_id,
                               run_prefix=f"{arm_id}-"))
    return outcomes, invs


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fixtures", default="tests/fixtures/eval")
    ap.add_argument("--arm-a", required=True, help="prompt_bundle_sha of arm A")
    ap.add_argument("--arm-b", required=True, help="prompt_bundle_sha of arm B")
    ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--axes", nargs="*", default=list(AXES))
    ap.add_argument("--rater", default="replay:tests/fixtures/eval_replies.json")
    ap.add_argument("--out", default="eval_report.json")
    ap.add_argument("--bootstrap", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=20261210)
    args = ap.parse_args()

    fixtures = load_fixtures(Path(args.fixtures))
    if len(fixtures) < 3:
        print(f"refused: {len(fixtures)} fixture(s) under {args.fixtures}; the item "
              f"names at least three stored KER fixtures.", file=sys.stderr)
        return 1

    arm_a = arm_from_fingerprint({**fixtures[0].fingerprint,
                                  "prompt_bundle_sha": args.arm_a})
    arm_b = arm_from_fingerprint({**fixtures[0].fingerprint,
                                  "prompt_bundle_sha": args.arm_b})

    def make_rater(arm_id: str):
        if args.rater.startswith("replay:"):
            return ReplayRater(Path(args.rater.split(":", 1)[1]), arm_id)
        if args.rater == "live":
            return live_rater(arm_id)
        raise SystemExit(f"refused: unknown rater {args.rater!r}.")

    try:
        out_a, inv_a = run_arm(fixtures, arm_id=arm_a.arm_id,
                               rater=make_rater(arm_a.arm_id), k=args.k, axes=args.axes)
        out_b, inv_b = run_arm(fixtures, arm_id=arm_b.arm_id,
                               rater=make_rater(arm_b.arm_id), k=args.k, axes=args.axes)
        report = eval_report(arm_a=arm_a, arm_b=arm_b, outcomes_a=out_a,
                             outcomes_b=out_b, invariants_a=inv_a, invariants_b=inv_b,
                             k=args.k, fixtures=fixtures, b=args.bootstrap,
                             seed=args.seed)
    except ArmMismatch as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 1

    Path(args.out).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    inv = report["deterministic_invariance"]
    print(f"{args.out}: N={report['N_fixtures']} fixtures, k={report['k']}, "
          f"arms {report['arms']['A']['id']} and {report['arms']['B']['id']}")
    print(f"deterministic invariance: "
          f"{'PASS' if inv['passed'] else 'FAIL'} "
          f"({len(inv['moved'])} quantity/quantities moved)")
    for change in report["summary"]["largest_changes"]:
        print(f"  {change['axis']}: delta concordance "
              f"{change['delta_concordance']:+.3f} ({change['direction']})")
    return 0 if inv["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
