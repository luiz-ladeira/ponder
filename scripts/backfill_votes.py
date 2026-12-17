"""Report, then apply, the move of stored bank statuses to the vote rule (P2).

    python scripts/backfill_votes.py            # dry run: counts by class
    python scripts/backfill_votes.py --apply    # write, with audit rows

Classes (see ``backend.store.backfill.backfill_votes``): (a) consistent,
(b) status rewritten from the votes, (c) a legacy status with no votes, kept as
an audited admin override, (d) votes on reused copies copied under the origin
statement. ``newly_reusable`` must be empty before applying: no row refused
before may become reusable. Votes are never deleted or edited.

Take a backup first (``scripts/backup_set.py``). Nothing is written without
``--apply``. Safe to run twice.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main(argv=None, *, store=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true",
                    help="write the changes (the default is a dry run)")
    args = ap.parse_args(argv)
    if store is None:
        from backend.store.db import CausalityStore
        store = CausalityStore()
    from backend.store import backfill
    report = backfill.backfill_votes(store, apply=args.apply)
    print("APPLIED" if args.apply else "DRY RUN (nothing written)")
    print(json.dumps(report, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
