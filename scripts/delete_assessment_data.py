"""One-off: delete every assessment and every statement from a data directory.

Owner decision 2026-12-17: AOP 189, KERs 1198 and 1164 and all their statements go,
and the platform starts fresh with AOP 277. This removes the assessment records
(KER, KE and AOP), their project links and the whole statement store. Users,
projects, the catalogue, the ontology and saved keys stay.

    python scripts/delete_assessment_data.py <assessments.duckdb>           # dry run
    python scripts/delete_assessment_data.py <assessments.duckdb> --apply

Stop the server first. It opens the store the way the app does, so the split
files, migrations and write order are the app's own. Take a backup before --apply.
"""
from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.store.db import CausalityStore  # noqa: E402

# Child first: users-file links, statements file, then the assessments file.
ORDER = (
    "claim_links", "claim_judgement", "statement_embedding", "source_relations",
    "statement_use", "evidence_item", "statement", "paper",
    "user_validations", "statement_bank",
    "evaluation_projects", "corpus_manifest",
    "aop_ker_links", "aop_evaluations", "ke_evaluations", "evaluations",
)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("db")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    store = CausalityStore(args.db)
    con = store.conn
    have = {r[0] for r in con.execute(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema='main'").fetchall()}
    for t in ORDER:
        if t not in have:
            print(f"{t:22s} (absent)")
            continue
        n = con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        print(f"{t:22s} {n} rows" + ("  -> deleted" if args.apply else ""))
        if args.apply:
            con.execute(f"DELETE FROM {t}")
    # Project items that pointed at an assessment run (aop_eval, ker_eval...) go
    # too; items that name a catalogue entry (a KE, a KER, a method) stay.
    where = "item_kind LIKE '%\\_eval' ESCAPE '\\'"
    n = con.execute(f"SELECT COUNT(*) FROM project_items WHERE {where}").fetchone()[0]
    print(f"{'project_items':22s} {n} rows" + ("  -> deleted" if args.apply else ""))
    if args.apply:
        con.execute(f"DELETE FROM project_items WHERE {where}")
        con.execute("CHECKPOINT")
    print("done" if args.apply else "dry run, nothing written (use --apply)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
