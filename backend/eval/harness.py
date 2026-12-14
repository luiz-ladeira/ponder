"""Assemble a campaign or an arm comparison into the report the gate reads.

Two products, one set of statistics:

* :func:`campaign_report` — one arm, K KERs by n replicates, per axis. This is
  what NL-62 produces and what :mod:`backend.eval.thresholds` evaluates.
* :func:`eval_report` — two arms over the same fixtures: the deterministic
  invariance result as a pass/fail list naming every quantity that moved, then
  the sampled quantities with their signed per-axis delta and a paired interval.

The order is not cosmetic. A delta in a sampled quantity is uninterpretable while
a deterministic quantity is moving, because the two arms were then not reading the
same evidence, and the report puts the invariance result first for that reason.
"""
from __future__ import annotations

import math
import random
from collections import defaultdict
from typing import Any, Sequence

from backend.eval.arms import Arm, check_comparable
from backend.eval.frozen import ReplayOutcome, compare_invariants
from backend.eval.metrics import (
    AxisRun, exact_sign_test, modal_level, pairwise_concordance, stability_block,
    variance_components,
)


def _as_axis_runs(outcomes: Sequence[ReplayOutcome]) -> list[AxisRun]:
    return [AxisRun(ker_id=o.ker_id, axis=o.axis, run_id=o.run_id, level=o.level,
                    abstention_kind=o.abstention_kind, vote_levels=o.vote_levels,
                    arm=o.arm_id)
            for o in outcomes]


def _levels_by_ker(runs: Sequence[AxisRun], axis: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = defaultdict(list)
    for r in runs:
        if r.axis == axis and r.counts_toward_agreement:
            out[r.ker_id].append(r.level)
    return dict(out)


def paired_concordance_delta(base: dict[str, list[str]], new: dict[str, list[str]],
                             *, b: int = 2000, seed: int = 20261210,
                             alpha: float = 0.05) -> dict:
    """KER-cluster bootstrap on the PAIRED difference in concordance.

    Paired, because the two arms run the same KERs: the between-KER variance is
    common to both and differencing within a KER removes it. An unpaired interval
    over the same data is wider for no reason and would make C2 harder to pass
    than its margin says.
    """
    keys = sorted(set(base) & set(new))
    if len(keys) < 2:
        return {"point": None, "lo": None, "hi": None, "n_clusters": len(keys),
                "note": "fewer than two shared KERs: no paired interval is estimable."}

    def delta(ks: Sequence[str]) -> float | None:
        diffs = []
        for k in ks:
            a, bb = pairwise_concordance(base[k]), pairwise_concordance(new[k])
            if a is not None and bb is not None:
                diffs.append(bb - a)
        return (sum(diffs) / len(diffs)) if diffs else None

    point = delta(keys)
    rng = random.Random(seed)
    draws = []
    for _ in range(b):
        d = delta(rng.choices(keys, k=len(keys)))
        if d is not None:
            draws.append(d)
    if not draws:
        return {"point": point, "lo": None, "hi": None, "n_clusters": len(keys)}
    draws.sort()
    lo = draws[max(0, int(math.floor((alpha / 2) * len(draws))))]
    hi = draws[min(len(draws) - 1, int(math.ceil((1 - alpha / 2) * len(draws))) - 1)]
    return {"point": point, "lo": lo, "hi": hi, "n_clusters": len(keys),
            "b": b, "seed": seed}


def campaign_report(outcomes: Sequence[ReplayOutcome], *, arm: Arm | None = None,
                    axes: Sequence[str] | None = None, b: int = 2000,
                    seed: int = 20261210, cost: dict | None = None) -> dict:
    """One arm's measurement, in the shape the threshold checker consumes."""
    runs = _as_axis_runs(outcomes)
    axis_list = list(axes) if axes else sorted({r.axis for r in runs})
    report: dict = {
        "arm": (arm.triple if arm else None),
        "arm_id": (arm.arm_id if arm else None),
        "n_outcomes": len(runs),
        "axes": {},
        "variance": {},
        "cost": cost or {},
    }
    for axis in axis_list:
        block = stability_block(runs, axis=axis, b=b, seed=seed)
        report["axes"][axis] = block.to_dict()
        report["variance"][axis] = variance_components(runs, axis=axis)
    return report


def eval_report(*, arm_a: Arm, arm_b: Arm,
                outcomes_a: Sequence[ReplayOutcome],
                outcomes_b: Sequence[ReplayOutcome],
                invariants_a: dict[str, dict], invariants_b: dict[str, dict],
                k: int, fixtures: Sequence[Any],
                b: int = 2000, seed: int = 20261210,
                cost_a: dict | None = None, cost_b: dict | None = None) -> dict:
    """The LLM-07 before/after report over a shared fixture set."""
    check_comparable(arm_a, arm_b)

    moved: list[dict] = []
    for fixture_id in sorted(set(invariants_a) | set(invariants_b)):
        if fixture_id not in invariants_a or fixture_id not in invariants_b:
            moved.append({"fixture": fixture_id, "quantity": "fixture presence",
                          "arm_a": fixture_id in invariants_a,
                          "arm_b": fixture_id in invariants_b})
            continue
        for item in compare_invariants(invariants_a[fixture_id],
                                       invariants_b[fixture_id]):
            moved.append({"fixture": fixture_id, **item})

    runs_a, runs_b = _as_axis_runs(outcomes_a), _as_axis_runs(outcomes_b)
    axis_list = sorted({r.axis for r in runs_a} | {r.axis for r in runs_b})

    per_axis: dict[str, dict] = {}
    sign: dict[str, dict] = {}
    for axis in axis_list:
        la, lb = _levels_by_ker(runs_a, axis), _levels_by_ker(runs_b, axis)
        block_a = stability_block(runs_a, axis=axis, b=b, seed=seed).to_dict()
        block_b = stability_block(runs_b, axis=axis, b=b, seed=seed).to_dict()
        delta = paired_concordance_delta(la, lb, b=b, seed=seed)
        pairs = []
        for ker in sorted(set(la) & set(lb)):
            ma, _ = modal_level(la[ker])
            mb, _ = modal_level(lb[ker])
            if ma and mb:
                pairs.append((ma, mb))
        sign[axis] = exact_sign_test(pairs)
        per_axis[axis] = {
            "arm_a": block_a, "arm_b": block_b,
            "delta_concordance": {
                "point": _sub(block_b["pooled_concordance"].get("point"),
                              block_a["pooled_concordance"].get("point")),
                "paired_ci": delta},
            "delta_modal": {
                "point": _sub(block_b["pooled_modal"].get("point"),
                              block_a["pooled_modal"].get("point"))},
            "max_ordinal_distance": {"arm_a": block_a["max_ordinal_distance"],
                                     "arm_b": block_b["max_ordinal_distance"]},
            "abstention_flips": {"arm_a": block_a["abstention_flips"]["total"],
                                 "arm_b": block_b["abstention_flips"]["total"]},
            "sign_test": sign[axis],
        }

    return {
        "schema": "ponder.eval_report/1",
        "arms": {"A": {"id": arm_a.arm_id, **arm_a.triple},
                 "B": {"id": arm_b.arm_id, **arm_b.triple}},
        "N_fixtures": len(fixtures),
        "fixtures": [getattr(f, "fixture_id", str(f)) for f in fixtures],
        "k": k,
        "deterministic_invariance": {
            "passed": not moved,
            "moved": moved,
            "checked": list(sorted({m["quantity"] for m in moved})) or "all equal",
            "read_this_first": (
                "A delta in a sampled quantity is uninterpretable while a "
                "deterministic quantity is moving: the two arms were not reading "
                "the same evidence."),
        },
        "axes": per_axis,
        "sign_test": sign,
        "cost": {"arm_a": cost_a or {}, "arm_b": cost_b or {}},
        "summary": _summary(per_axis, moved),
    }


def _sub(a: float | None, b: float | None) -> float | None:
    return None if a is None or b is None else a - b


def _summary(per_axis: dict, moved: list[dict]) -> dict:
    """The three largest changes, each with the axis it is on."""
    ranked = sorted(
        ((axis, v["delta_concordance"]["point"]) for axis, v in per_axis.items()
         if v["delta_concordance"]["point"] is not None),
        key=lambda t: abs(t[1]), reverse=True)
    return {
        "invariants_moved": len(moved),
        "largest_changes": [
            {"axis": axis, "delta_concordance": value,
             "direction": "arm B more reproducible" if value > 0
                          else ("arm B less reproducible" if value < 0 else "no change")}
            for axis, value in ranked[:3]],
    }
