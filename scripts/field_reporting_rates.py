"""Print, per quoted catalogue field, the share of extracted methods that carry a verified quote.

    python scripts/field_reporting_rates.py --db data/assessments.duckdb
    python scripts/field_reporting_rates.py --db data/assessments.duckdb --json --gate 0.05

This is the measuring half of the 5% gate (plan point 15): run it after a real extraction over
the AOP 277 papers. A field whose share is below the gate stays unbuilt in the "useful" tier.
The script only reads. It calls no model and no network.

The denominator is every method an extraction has read (``extraction_version`` above 0) and that
is not withdrawn. A quote is stored only after the extractor found it verbatim in the paper, so a
stored quote is a verified one. Hand-entered and seeded rows are not extracted and are left out.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.catalogue import field_lists  # noqa: E402

GATE = 0.05


def rates(conn, gate: float = GATE) -> dict:
    """``{methods, gate, fields: [{field, methods_with_quote, share, below_gate}]}``."""
    total = conn.execute(
        "SELECT COUNT(*) FROM catalogue_method WHERE extraction_version > 0 "
        "AND origin = 'extracted' AND share_state <> 'rejected'").fetchone()[0]
    counts = dict(conn.execute(
        "SELECT f.field, COUNT(DISTINCT f.method_id) FROM catalogue_method_field f "
        "JOIN catalogue_method m ON m.id = f.method_id "
        "WHERE f.quote <> '' AND m.extraction_version > 0 AND m.origin = 'extracted' "
        "AND m.share_state <> 'rejected' GROUP BY f.field").fetchall())
    fields = []
    for name in field_lists.QUOTED_FIELDS:
        n = counts.get(name, 0)
        share = n / total if total else 0.0
        fields.append({"field": name, "methods_with_quote": n, "share": round(share, 4),
                       "below_gate": share < gate})
    return {"methods": total, "gate": gate, "fields": fields}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", required=True, help="the DuckDB file that holds catalogue_method")
    ap.add_argument("--gate", type=float, default=GATE, help="share below which a field stays unbuilt")
    ap.add_argument("--json", action="store_true", help="print JSON instead of a table")
    args = ap.parse_args(argv)
    import duckdb
    conn = duckdb.connect(args.db, read_only=True)
    try:
        result = rates(conn, args.gate)
    finally:
        conn.close()
    if args.json:
        print(json.dumps(result, indent=2))
        return 0
    print(f"{result['methods']} extracted methods; gate {args.gate:.0%}")
    for r in sorted(result["fields"], key=lambda r: -r["share"]):
        mark = "below gate" if r["below_gate"] else ""
        print(f"  {r['field']:<26} {r['methods_with_quote']:>4}  {r['share']:>6.1%}  {mark}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
