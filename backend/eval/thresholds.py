"""Pre-committed acceptance criteria, and the rule that they fail closed.

The defect this replaces. OD-53's rating clause reads "no lower than the
baseline's own replicate agreement". It has three faults and all three are
structural rather than numerical:

1. the comparator is estimated from the same campaign the test uses, so the
   threshold moves with the data and no number can be committed in advance —
   which the plan's own rule requires;
2. the incentive runs backwards, because a noisier baseline lowers the bar, so a
   replacement is easiest to accept exactly when the thing it replaces is worst;
3. it conflates test-retest reproducibility of one arm with agreement between
   arms. A replacement can reproduce itself perfectly, disagree with the baseline
   on every KER, and pass.

The replacement is four criteria. C1 is absolute and is the one that stops two
equally unreproducible arms from both passing. C2 is non-inferiority against a
number MEASURED FIRST and written into the file before the replacement runs. C3
is a direction test. C4 is the instrument-failure ceiling.

Fail closed is not a style choice. A criterion whose slice is thinner than its
stated minimum returns ``False`` with a reason, never ``True`` and never
``None``: an arm accepted on a slice that was too thin to test is an arm accepted
on no evidence.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SCHEMA = "ponder.rating_thresholds/1"

#: Written into the file as a named blank until the baseline campaign fills it.
#: A literal ``null`` would be read as "no constraint"; this is read as "not
#: measured yet", and the checker refuses to evaluate C2 against it.
UNMEASURED = "UNMEASURED"


class ThresholdError(Exception):
    """The threshold file cannot be used as a gate."""


@dataclass
class CriterionResult:
    id: str
    name: str
    passed: bool
    value: Any
    threshold: Any
    reason: str
    slice_n: int = 0
    slice_minimum: int = 0

    def to_dict(self) -> dict:
        from dataclasses import asdict
        return asdict(self)


@dataclass
class GateResult:
    passed: bool
    criteria: list[CriterionResult] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"passed": self.passed,
                "criteria": [c.to_dict() for c in self.criteria],
                "notes": list(self.notes)}


def load(path: Path | str) -> dict:
    spec = json.loads(Path(path).read_text())
    if spec.get("schema") != SCHEMA:
        raise ThresholdError(
            f"{path} carries schema {spec.get('schema')!r}, expected {SCHEMA!r}.")
    for key in ("estimand", "design", "criteria", "stopping_rule"):
        if key not in spec:
            raise ThresholdError(f"{path} has no {key!r} section. A threshold file "
                                 f"without it is not a pre-registration.")
    return spec


def evaluate(spec: dict, measurement: dict, *, arm: str = "replacement") -> GateResult:
    """Apply the four criteria to one campaign's measurement.

    ``measurement`` is the shape :func:`backend.eval.harness.campaign_report`
    writes: ``{"axes": {axis: {...stability block...}}, "baseline": {...}}``.
    """
    criteria: list[CriterionResult] = []
    notes: list[str] = []
    design = spec["design"]
    c = spec["criteria"]
    min_kers = int(design.get("K_minimum", 0))
    min_runs = int(design.get("n_minimum_per_ker", 0))

    axes = measurement.get("axes") or {}
    if not axes:
        return GateResult(passed=False, criteria=[], notes=[
            "No axis was measured. The gate fails closed: an arm with no "
            "measurement is not an arm that passed."])

    for axis, block in sorted(axes.items()):
        n_kers = int(block.get("n_kers") or 0)
        thin = n_kers < min_kers
        per_ker = block.get("per_ker") or {}
        thin_kers = [k for k, v in per_ker.items() if int(v.get("n", 0)) < min_runs]

        # ── C1, absolute reproducibility floor ───────────────────────────────
        floor = float(c["C1"]["lower_bound_at_least"])
        lo = (block.get("pooled_concordance") or {}).get("lo")
        if thin or thin_kers:
            criteria.append(CriterionResult(
                id=f"C1[{axis}]", name=c["C1"]["name"], passed=False, value=lo,
                threshold=floor, slice_n=n_kers, slice_minimum=min_kers,
                reason=(f"FAIL CLOSED: {n_kers} KER(s) against a minimum of "
                        f"{min_kers}" + (f"; {len(thin_kers)} KER(s) below "
                        f"{min_runs} runs" if thin_kers else "") +
                        ". A slice too thin to test is not a slice that passed.")))
        elif lo is None:
            criteria.append(CriterionResult(
                id=f"C1[{axis}]", name=c["C1"]["name"], passed=False, value=None,
                threshold=floor, slice_n=n_kers, slice_minimum=min_kers,
                reason="FAIL CLOSED: no interval was estimable. Undefined is not a pass."))
        else:
            criteria.append(CriterionResult(
                id=f"C1[{axis}]", name=c["C1"]["name"], passed=bool(lo >= floor),
                value=lo, threshold=floor, slice_n=n_kers, slice_minimum=min_kers,
                reason=(f"lower bound of the 95% KER-cluster-bootstrap interval on "
                        f"pairwise concordance is {lo:.3f}, floor {floor:.2f}.")))
        if block.get("constant"):
            notes.append(
                f"{axis} was constant across every rated replicate. C1 can pass on "
                f"an axis that returns one level for every input; the discrimination "
                f"check in the protocol, not C1, is what rules that out.")

        # ── C2, non-inferiority against a locked baseline ────────────────────
        margin = float(c["C2"]["margin"])
        base = (spec.get("baseline") or {}).get(axis, {}).get("concordance", UNMEASURED)
        point = (block.get("pooled_concordance") or {}).get("point")
        if arm == "baseline":
            # The baseline arm is not asked to beat itself. It is still subject to
            # C1: an absolute floor that only a replacement had to clear would let
            # the first arm set the standard by being the first arm.
            criteria.append(CriterionResult(
                id=f"C2[{axis}]", name=c["C2"]["name"], passed=True, value=point,
                threshold=base, slice_n=n_kers, slice_minimum=min_kers,
                reason="not applicable: this arm IS the baseline."))
        elif base == UNMEASURED or base is None:
            criteria.append(CriterionResult(
                id=f"C2[{axis}]", name=c["C2"]["name"], passed=False, value=point,
                threshold=f"baseline {UNMEASURED}", slice_n=n_kers,
                slice_minimum=min_kers,
                reason=("FAIL CLOSED: the baseline number for this axis is a named "
                        "blank. C2 compares against a number measured and LOCKED "
                        "before this arm ran; there is nothing to compare to.")))
        elif point is None or thin or thin_kers:
            criteria.append(CriterionResult(
                id=f"C2[{axis}]", name=c["C2"]["name"], passed=False, value=point,
                threshold=base, slice_n=n_kers, slice_minimum=min_kers,
                reason="FAIL CLOSED: the slice is below its minimum or no point "
                       "estimate was returned."))
        else:
            delta = point - float(base)
            diff_lo = (block.get("paired_delta") or {}).get("lo")
            if diff_lo is None:
                criteria.append(CriterionResult(
                    id=f"C2[{axis}]", name=c["C2"]["name"], passed=False, value=delta,
                    threshold=-margin, slice_n=n_kers, slice_minimum=min_kers,
                    reason=("FAIL CLOSED: C2 is a TOST on the paired cluster-bootstrap "
                            "difference and no paired difference interval was supplied. "
                            "A point delta is not a non-inferiority test.")))
            else:
                criteria.append(CriterionResult(
                    id=f"C2[{axis}]", name=c["C2"]["name"],
                    passed=bool(diff_lo > -margin), value=delta, threshold=-margin,
                    slice_n=n_kers, slice_minimum=min_kers,
                    reason=(f"paired delta {delta:+.3f}, lower bound {diff_lo:+.3f}, "
                            f"margin {-margin:+.2f}.")))

        # ── C4 is NOT evaluated per axis. See below. ─────────────────────────

    # ── C3, ordinal shift, over all axes at once ─────────────────────────────
    sign = measurement.get("sign_test") or {}
    alpha = float(c["C3"]["alpha"])
    if not sign:
        criteria.append(CriterionResult(
            id="C3", name=c["C3"]["name"], passed=False, value=None, threshold=alpha,
            reason="FAIL CLOSED: no sign test was supplied. C3 is not optional."))
    else:
        for axis, result in sorted(sign.items()):
            p = result.get("p_value")
            if p is None:
                criteria.append(CriterionResult(
                    id=f"C3[{axis}]", name=c["C3"]["name"], passed=True, value=None,
                    threshold=alpha,
                    reason=(f"no discordant pair over {result.get('n_pairs')} KER(s): "
                            f"no shift to test. Direction "
                            f"{result.get('direction')}.")))
            else:
                criteria.append(CriterionResult(
                    id=f"C3[{axis}]", name=c["C3"]["name"], passed=bool(p >= alpha),
                    value=p, threshold=alpha,
                    reason=(f"exact two-sided sign test p = {p:.4f} over "
                            f"{result.get('n_discordant')} discordant pair(s); "
                            f"direction {result.get('direction')} "
                            f"({result.get('up')} up, {result.get('down')} down). "
                            f"The direction is reported whatever the p-value.")))

    # ── C4, instrument failure, POOLED over axes ─────────────────────────────
    #
    # A parse failure is a property of the verdict CALL, not of the axis: all
    # three axes go through one call path and one reply parser. Evaluating the
    # ceiling per axis also makes it unattainable at the committed design — at
    # K=20 and n=5 an axis has 100 observations, and even ZERO failures leave an
    # exact upper bound of 0.036, above the stated 0.03. Pooled over three axes
    # the same campaign has 300 observations, where zero failures bound at 0.012
    # and two at 0.024. So the ceiling is applied once, to the pooled rate, and
    # the per-axis rates are reported beside it as context.
    ceiling = float(c["C4"]["parse_failure_rate_at_most"])
    upper = float(c["C4"]["parse_failure_upper_bound_at_most"])
    pooled_k = sum(int((b.get("parse_failure_rate") or {}).get("count") or 0)
                   for b in axes.values())
    pooled_n = sum(int((b.get("parse_failure_rate") or {}).get("n") or 0)
                   for b in axes.values())
    if pooled_n == 0:
        criteria.append(CriterionResult(
            id="C4", name=c["C4"]["name"], passed=False, value=None,
            threshold=ceiling, slice_n=0, slice_minimum=min_kers * min_runs * len(axes),
            reason="FAIL CLOSED: no rating observation carried a parse-failure "
                   "record. An unmeasured failure rate is not a zero failure rate."))
    else:
        from backend.eval.metrics import clopper_pearson
        rate = pooled_k / pooled_n
        hi = clopper_pearson(pooled_k, pooled_n)[1]
        expected_n = min_kers * min_runs * len(axes)
        thin = pooled_n < expected_n
        passed = (not thin) and rate <= ceiling and hi <= upper
        criteria.append(CriterionResult(
            id="C4", name=c["C4"]["name"], passed=bool(passed), value=rate,
            threshold=ceiling, slice_n=pooled_n, slice_minimum=expected_n,
            reason=(("FAIL CLOSED: " if thin else "") +
                    f"{pooled_k} parse failure(s) in {pooled_n} rating(s), rate "
                    f"{rate:.4f} (ceiling {ceiling:.3f}), upper 95% bound {hi:.4f} "
                    f"(ceiling {upper:.3f})" +
                    (f"; {pooled_n} observations against an expected {expected_n}."
                     if thin else "."))))
        notes.append(
            "Per-axis parse-failure rates: " + ", ".join(
                f"{a} {((b.get('parse_failure_rate') or {}).get('count') or 0)}"
                f"/{((b.get('parse_failure_rate') or {}).get('n') or 0)}"
                for a, b in sorted(axes.items())) +
            ". The ceiling is applied to the pooled rate; these are context.")

    return GateResult(passed=all(c.passed for c in criteria), criteria=criteria,
                      notes=notes)
