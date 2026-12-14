#!/usr/bin/env python
"""Mint a frozen-evidence fixture from a stored run record.

The fixture carries span COORDINATES, not quote text, unless ``--with-claims`` is
passed. That is a licensing decision rather than a size one: a statement's claim
is a verbatim quote from an open-access paper, and a fixture committed to the
repository should locate the quote rather than copy it. A replay that needs the
text reads it from the JATS cache the corpus digest pins.

    python scripts/mint_eval_fixture.py test_runs/KER302_r1_record.json \
        --cap 30 --out tests/fixtures/eval/
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.eval.frozen import invariants, invariants_from_record, mint_fixture  # noqa: E402
from backend.models.evaluation import EvaluationRecord                            # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("records", nargs="+")
    ap.add_argument("--cap", type=int, default=30, help="MAX_STMTS_PER_KEY in force")
    ap.add_argument("--out", default="tests/fixtures/eval")
    ap.add_argument("--with-claims", action="store_true")
    ap.add_argument("--id", default=None, help="fixture id (single record only)")
    args = ap.parse_args()

    out = Path(args.out)
    for path in args.records:
        record = EvaluationRecord.model_validate(json.loads(Path(path).read_text()))
        fixture = mint_fixture(record, cap=args.cap, fixture_id=args.id,
                               keep_claim_text=args.with_claims)
        # The fixture's own arithmetic must agree with the live selection code, or
        # the fixture is measuring itself rather than the pipeline.
        mine = invariants(fixture)
        live = invariants_from_record(record, cap=args.cap)
        if mine["selected_ids"] != live["selected_ids"]:
            print(f"refused: {path} — the fixture's selected set differs from "
                  f"statement_selection.select_for_rating "
                  f"({len(mine['selected_ids'])} against "
                  f"{len(live['selected_ids'])}).", file=sys.stderr)
            return 1
        target = fixture.save(out / f"{fixture.fixture_id}.json")
        print(f"{target}: KER {fixture.ker_id}, {len(fixture.statements)} statement(s), "
              f"{len(mine['selected_ids'])} selected, "
              f"{len(fixture.corpus_order)} paper(s), "
              f"{target.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
