#!/usr/bin/env python
"""ST-02. Agreement between the graded reference and Ponder, on the unit that exists.

The unit is one ``(AOP, KER, field)`` reference grading, with the KER as a
clustering variable. Three things force that choice and the script enforces all
three.

1. **The reference grades a relationship inside an AOP, not a relationship.** In
   the pinned snapshot, 56 of the 259 distinct endorsed KERs are graded by more
   than one endorsed AOP, and a quarter of those carry different grades. Treating
   a KER as one row throws away real gradings; treating the rows as independent
   understates the variance. So: (AOP, KER, field) is the row, KER is the cluster,
   and every interval resamples clusters.
2. **Only two fields have a graded counterpart.** ``evidence`` and
   ``quantitative-understanding-value`` are typed ``confidence-level-type``
   (`reference/aop-wiki.xsd:507-508`); biological plausibility and empirical support
   are ``xs:string`` prose (`:385-386`). Those two axes need a human arm and this
   script refuses to pretend otherwise.
3. **The integrated indicator is a Ponder construct.** Comparing Ponder's roll-up
   against ``evidence`` measures a Ponder convenience quantity against a Handbook
   one. That is worth doing and is not a validation of a Handbook element; the
   output says so in every report it writes.

    python scripts/benchmark_agreement.py --field evidence --table bench.csv
    python scripts/benchmark_agreement.py --field evidence --table bench.csv \
        --plan docs/benchmark/ANALYSIS_PLAN_ST02.md --out eval/agreement.json

The table is CSV with the columns ``aop_id, ker_id, field, reference_level,
ponder_level``. Exit status: 0 pass, 1 the criterion fails or the table is
refused, 2 usage.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.benchmark.agreement import (          # noqa: E402
    Grading, RANK, agreement_block, cluster_bootstrap, weighted_kappa,
)
from backend.benchmark.reference_reader import GRADED_FIELDS   # noqa: E402

REFERENCE_RATER = "reference"
PONDER_RATER = "ponder"

#: Fields with no graded counterpart in the snapshot. Naming them here, with the
#: reason, is what stops the refusal reading as a missing feature.
PROSE_ONLY = {
    "biological-plausibility": "xs:string prose in the snapshot (aop-wiki.xsd:385)",
    "emperical-support-linkage": "xs:string prose in the snapshot (aop-wiki.xsd:386)",
    "biological_plausibility": "no graded counterpart; needs the human arm (S-04)",
    "empirical_support": "no graded counterpart; needs the human arm (S-04)",
}


class Refused(Exception):
    """The table cannot be analysed as asked. Never downgraded to a warning."""


def load_table(path: Path, field: str) -> list[Grading]:
    rows = list(csv.DictReader(path.open(newline="")))
    required = {"aop_id", "ker_id", "field", "reference_level", "ponder_level"}
    if not rows:
        raise Refused(f"{path} is empty.")
    missing = required - set(rows[0])
    if missing:
        raise Refused(f"{path} is missing column(s): {', '.join(sorted(missing))}")
    gradings: list[Grading] = []
    for r in rows:
        if r["field"] != field:
            continue
        item = f"{r['aop_id']}|{r['ker_id']}"
        gradings.append(Grading(item=item, rater=REFERENCE_RATER,
                                level=r["reference_level"].strip(), cluster=r["ker_id"]))
        gradings.append(Grading(item=item, rater=PONDER_RATER,
                                level=r["ponder_level"].strip(), cluster=r["ker_id"]))
    if not gradings:
        raise Refused(f"{path} carries no rows for field {field!r}.")
    return gradings


def guard(gradings: list[Grading], *, cluster_adjusted: bool) -> None:
    """Refuse a clustered table analysed as if it were independent.

    This is the whole point of the item. A table in which the same KER appears
    twice has correlated rows; an interval computed from row resampling is too
    narrow, and a criterion read off that interval passes more often than its
    stated error rate. The script will not emit such a number.
    """
    per_cluster = Counter(g.cluster_key for g in gradings)
    repeated = sorted(k for k, n in per_cluster.items() if n > 2)
    if repeated and not cluster_adjusted:
        raise Refused(
            f"{len(repeated)} key event relationship(s) appear in more than one row "
            f"({', '.join(repeated[:5])}{'...' if len(repeated) > 5 else ''}) and the "
            f"variance was not cluster-adjusted. Rows within a KER are not "
            f"independent: the same relationship graded by two AOPs is one cluster, "
            f"not two observations. Re-run with clustering on, or drop to one row "
            f"per KER and say in the plan which one was kept and why."
        )


def analyse(gradings: list[Grading], *, field: str, b: int, seed: int,
            criterion_lower_bound: float | None) -> dict:
    block = agreement_block(gradings, rater_a=REFERENCE_RATER, rater_b=PONDER_RATER,
                            b=b, seed=seed)
    signed_ci = cluster_bootstrap(
        gradings,
        lambda gs: _mean_signed(gs),
        b=b, seed=seed,
    )
    criterion: dict = {"stated": criterion_lower_bound, "passed": None, "why": []}
    if criterion_lower_bound is not None:
        lo = block.kappa_linear_ci.get("lo")
        if lo is None:
            criterion["passed"] = False
            criterion["why"].append(
                "The weighted coefficient is undefined on this table, so the "
                "criterion fails closed. Undefined is not a pass.")
        else:
            ok = lo > criterion_lower_bound
            criterion["passed"] = bool(ok)
            criterion["why"].append(
                f"lower bound of the 95% cluster-bootstrap interval on linear-weighted "
                f"kappa is {lo:.3f}, criterion > {criterion_lower_bound:.2f}.")
        if block.degenerate_rater:
            criterion["passed"] = False
            criterion["why"].append(
                f"Marginal clause: {', '.join(block.degenerate_rater)} answered one "
                f"rated level for every item. A constant rater fails on the marginals "
                f"whatever the coefficient says.")
    return {
        "schema": "ponder.benchmark_agreement/1",
        "field": field,
        "unit": "(AOP, KER, field) reference grading",
        "cluster": "key event relationship id",
        "construct_note": (
            "Ponder's integrated indicator is a Ponder convenience quantity, not a "
            "Handbook element. Agreement with the AOP-Wiki `evidence` grade measures "
            "Ponder's own construct against a Handbook one; it does not validate a "
            "Handbook quantity."
        ) if field == "evidence" else "",
        "block": block.to_dict(),
        "mean_signed_difference_ci": signed_ci,
        "criterion": criterion,
    }


def _mean_signed(gradings) -> float | None:
    by_item: dict[str, dict[str, str]] = {}
    for g in gradings:
        if g.level in RANK:
            by_item.setdefault(g.item, {})[g.rater] = g.level
    diffs = [RANK[v[PONDER_RATER]] - RANK[v[REFERENCE_RATER]]
             for v in by_item.values()
             if REFERENCE_RATER in v and PONDER_RATER in v]
    return (sum(diffs) / len(diffs)) if diffs else None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--field", required=True)
    ap.add_argument("--table", required=True)
    ap.add_argument("--out", default=None)
    ap.add_argument("--plan", default="docs/benchmark/ANALYSIS_PLAN_ST02.md",
                    help="the committed analysis plan; its absence is refused")
    ap.add_argument("--no-cluster", action="store_true",
                    help="analyse rows as independent (refused when a KER repeats)")
    ap.add_argument("--bootstrap", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=20261210)
    ap.add_argument("--criterion-lower-bound", type=float, default=None,
                    help="the pre-registered lower bound the interval must clear")
    args = ap.parse_args()

    if args.field in PROSE_ONLY:
        print(f"refused: {args.field} has no graded counterpart in the snapshot "
              f"({PROSE_ONLY[args.field]}). Comparing it needs the human arm, not this "
              f"script.", file=sys.stderr)
        return 1
    if args.field not in GRADED_FIELDS:
        print(f"refused: {args.field!r} is not a graded snapshot field. "
              f"Graded fields: {', '.join(GRADED_FIELDS)}.", file=sys.stderr)
        return 2
    if not Path(args.plan).exists():
        print(f"refused: no committed analysis plan at {args.plan}. A criterion read "
              f"off a table with no pre-registered plan is not a pre-registration.",
              file=sys.stderr)
        return 1

    try:
        gradings = load_table(Path(args.table), args.field)
        guard(gradings, cluster_adjusted=not args.no_cluster)
    except Refused as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 1

    result = analyse(gradings, field=args.field, b=args.bootstrap, seed=args.seed,
                     criterion_lower_bound=args.criterion_lower_bound)
    text = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text)
    else:
        print(text)
    block = result["block"]
    print(f"{args.field}: n={block['n_items']} items over {block['n_clusters']} "
          f"cluster(s); raw {block['raw_agreement']}; kappa_linear "
          f"{block['kappa_linear']} CI {block['kappa_linear_ci']['lo']} to "
          f"{block['kappa_linear_ci']['hi']}", file=sys.stderr)
    for note in block["notes"]:
        print(f"note: {note}", file=sys.stderr)
    if result["criterion"]["stated"] is not None and not result["criterion"]["passed"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
