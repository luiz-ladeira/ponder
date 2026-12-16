"""One-off backfills for stored statements (QL-2 and QL-4). Dry run by default.

    python scripts/backfill_statements.py hashes             # report only
    python scripts/backfill_statements.py hashes --apply
    python scripts/backfill_statements.py licences --aop <aop_eval_id> [--apply]
    python scripts/backfill_statements.py licences --evaluation-id <id> ... [--apply]
    python scripts/backfill_statements.py licences --all-unknown [--apply]

``hashes`` fills ``quote_sha256`` from the stored quote. ``licences`` looks up
each paper's licence ONCE at Europe PMC and stamps the stricter of that and any
licence already recorded, on statements whose licence is UNKNOWN, in the
statement table, the statement bank and the evaluation payload. It changes
licence fields only, never statement text, ratings or timestamps, and writes one
audit row.

Take a backup first (``scripts/backup_set.py``). Nothing is written without
``--apply``. Both actions are idempotent.
"""
from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def europe_pmc_lookup(pmcids: list[str]) -> dict:
    """{pmcid: (Licence, licence_url)} from one batched metadata lookup."""
    from backend.retrieval.epmc import fetch_metadata_for_pmcids
    return {m.pmcid: (m.licence, m.licence_url)
            for m in fetch_metadata_for_pmcids(pmcids)}


def evaluation_ids_of_aop(conn, aop_eval_id: str) -> list[str]:
    rows = conn.execute("SELECT evaluation_id FROM aop_ker_links WHERE "
                        "aop_eval_id=? AND evaluation_id IS NOT NULL",
                        [aop_eval_id]).fetchall()
    return [r[0] for r in rows]


def main(argv=None, *, store=None, lookup=europe_pmc_lookup) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="action", required=True)
    sub.add_parser("hashes", help="fill quote_sha256 from the stored quote")
    lic = sub.add_parser("licences", help="stamp the stricter licence on UNKNOWN rows")
    lic.add_argument("--aop", help="AOP assessment id: its assessed KERs")
    lic.add_argument("--evaluation-id", action="append", default=[],
                     help="a KER assessment id (repeatable)")
    lic.add_argument("--all-unknown", action="store_true",
                     help="every statement whose licence is UNKNOWN")
    for p in sub.choices.values():
        p.add_argument("--apply", action="store_true",
                       help="write the changes (the default is a dry run)")
    args = ap.parse_args(argv)

    if store is None:
        from backend.store.db import CausalityStore
        store = CausalityStore()
    from backend.store import backfill

    if args.action == "hashes":
        report = backfill.backfill_quote_hashes(store.conn, apply=args.apply)
    else:
        ids = list(args.evaluation_id)
        if args.aop:
            ids += evaluation_ids_of_aop(store.conn, args.aop)
        if not ids and not args.all_unknown:
            print("Name what to cover: --aop, --evaluation-id or --all-unknown.",
                  file=sys.stderr)
            return 2
        report = backfill.backfill_licences(
            store.conn, lookup=lookup, evaluation_ids=ids or None,
            apply=args.apply)
    print(("APPLIED" if args.apply else "DRY RUN (nothing written)"), report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
