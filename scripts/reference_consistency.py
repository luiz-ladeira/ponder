#!/usr/bin/env python
"""ST-03. The reference's own internal consistency, as the measured ceiling.

Every agreement target this project might set is currently set against nothing.
Before recruiting assessors to establish a ceiling (S-04), a first estimate is
already derivable from the pinned snapshot, because the AOP-Wiki grades the same
key event relationship more than once: a KER that appears in two endorsed AOPs
carries two independent ``evidence`` grades, written by two author teams.

That number is the ceiling in the strict sense. A tool cannot agree with the
reference more reliably than the reference agrees with itself, so an agreement
target above this figure is a target to beat the data.

**It has two readings and the file carries both.** Shared authorship INFLATES it:
AOP author teams overlap, and a grade copied from a sibling AOP is not an
independent second judgement. Legitimate contextual difference DEFLATES it: the
Handbook grades a relationship *within* an AOP, so the same KER can honestly carry
different grades in two AOPs with different stressors or life stages. Neither
reading can be separated from the other in this snapshot, and the figure should be
quoted with both.

    python scripts/reference_consistency.py
    python scripts/reference_consistency.py --snapshot data/aop-wiki-snapshot.xml \
        --out docs/benchmark/reference_consistency.json
    python scripts/reference_consistency.py --check      # regenerate and diff

Exit status: 0 on success, 1 when ``--check`` finds the committed file stale, 2 on
a usage or lookup error.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.benchmark.agreement import (          # noqa: E402
    Grading, RANK, agreement_block,
)
from backend.benchmark.reference_reader import (   # noqa: E402
    ENDORSED, GRADED_FIELDS, UNDER_REVIEW, default_snapshot_path, read_gradings,
    snapshot_identity, universe_census,
)

#: Bootstrap settings are constants, not flags: a figure the project cites must be
#: regenerable byte for byte, and a seed that can be passed on the command line is
#: a seed that can be searched over.
BOOTSTRAP_B = 2000
BOOTSTRAP_SEED = 20261210

_READINGS = [
    "Shared authorship inflates this figure: AOP author teams overlap, and a grade "
    "copied from a sibling AOP is not an independent second judgement.",
    "Legitimate contextual difference deflates it: the Handbook grades a "
    "relationship within an AOP, so the same KER can honestly carry different "
    "grades in two AOPs with different stressors, species or life stages.",
    "The two cannot be separated in this snapshot. Quote the figure with both "
    "readings or do not quote it.",
]


def _multi_graded(gradings, field: str) -> list[Grading]:
    """Gradings of KERs that more than one AOP graded on a RATED level."""
    rows = [g for g in gradings if g.field == field]
    rated_per_ker = Counter(g.ker_id for g in rows if g.level in RANK)
    return [
        Grading(item=g.ker_id, rater=f"AOP:{g.aop_id}", level=g.level, cluster=g.ker_id)
        for g in rows if rated_per_ker[g.ker_id] > 1
    ]


def build(snapshot: Path, *, statuses: tuple[str, ...]) -> dict:
    identity = snapshot_identity(snapshot)
    gradings = read_gradings(snapshot, statuses=statuses)
    out: dict = {
        "schema": "ponder.reference_consistency/1",
        "snapshot": {
            "release": identity.release,
            "sha256": identity.sha256,
            "size_bytes": identity.size_bytes,
            "filename": Path(identity.path).name,
        },
        "strata": list(statuses),
        "bootstrap": {"b": BOOTSTRAP_B, "seed": BOOTSTRAP_SEED,
                      "cluster": "key event relationship id"},
        "universe": universe_census(gradings),
        "readings": _READINGS,
        "fields": {},
    }
    for field in GRADED_FIELDS:
        subset = _multi_graded(gradings, field)
        block = agreement_block(subset, b=BOOTSTRAP_B, seed=BOOTSTRAP_SEED)
        disagreeing = sum(
            1 for ker in {g.item for g in subset}
            if len({g.level for g in subset if g.item == ker and g.level in RANK}) > 1
        )
        out["fields"][field] = {
            "n_kers_graded_more_than_once": block.n_items,
            "n_pairwise_gradings": block.n_pairs,
            "n_kers_with_a_disagreement": disagreeing,
            "block": block.to_dict(),
            "ceiling_statement": (
                f"Over {block.n_items} endorsed key event relationships graded by more "
                f"than one endorsed AOP ({block.n_pairs} pairwise gradings), the "
                f"{field} grade has raw agreement "
                f"{_fmt(block.raw_agreement)}, Krippendorff's ordinal alpha "
                f"{_fmt(block.krippendorff_ordinal)} and linear-weighted kappa "
                f"{_fmt(block.kappa_linear)} with a KER-bootstrap 95% interval of "
                f"[{_fmt(block.kappa_linear_ci.get('lo'))}, "
                f"{_fmt(block.kappa_linear_ci.get('hi'))}]."
            ),
        }
    return out


def _fmt(x) -> str:
    return "undefined" if x is None else f"{x:.3f}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--snapshot", default=None,
                    help="path to the pinned AOP-Wiki XML (default AOPWIKI_DUMP_PATH)")
    ap.add_argument("--out", default="docs/benchmark/reference_consistency.json")
    ap.add_argument("--include-under-review", action="store_true",
                    help="add the Under Review tier as a SECOND stratum, reported "
                         "separately; never merged into the endorsed figure")
    ap.add_argument("--check", action="store_true",
                    help="regenerate and compare against the committed file")
    args = ap.parse_args()

    snapshot = Path(args.snapshot) if args.snapshot else default_snapshot_path()
    if not snapshot.exists():
        print(f"snapshot not found: {snapshot}\n"
              f"Set AOPWIKI_DUMP_PATH or pass --snapshot. This figure is a property "
              f"of a PINNED release and is not computable without it.", file=sys.stderr)
        return 2

    statuses = (ENDORSED, UNDER_REVIEW) if args.include_under_review else (ENDORSED,)
    payload = build(snapshot, statuses=statuses)
    text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    out = Path(args.out)

    if args.check:
        if not out.exists():
            print(f"{out} does not exist; run without --check to create it.",
                  file=sys.stderr)
            return 1
        if out.read_text() != text:
            print(f"{out} does not match a regeneration from "
                  f"{payload['snapshot']['sha256'][:12]}.", file=sys.stderr)
            return 1
        print(f"{out} reproduces exactly from snapshot "
              f"{payload['snapshot']['release']} ({payload['snapshot']['sha256'][:12]}).")
        return 0

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text)
    for field, blk in payload["fields"].items():
        print(blk["ceiling_statement"])
    print(f"written: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
