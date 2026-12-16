"""Run the one-time split on a COPY of a real database and report.

    python scripts/validate_split.py /path/to/COPY/assessments.duckdb

Never point this at a live file. The script refuses a path under the
repository's data/ directory, splits the copy with PONDER_SPLIT_DB=1, prints the
table-by-table row counts and content hashes (legacy vs the split files), then
starts the store on the split set and reads through the main read paths. Copy
the live file and its .wal with a plain file copy first; this opens only what
it is given.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    path = Path(argv[1]).resolve()
    live = (ROOT / "data").resolve()
    if live in path.parents or path.parent == live:
        print(f"refusing: {path} is under {live}; give it a COPY", file=sys.stderr)
        return 2
    if not path.exists():
        print(f"no such file: {path}", file=sys.stderr)
        return 2
    os.environ["PONDER_SPLIT_DB"] = "1"
    os.environ.setdefault("PONDER_ADMIN_EMAIL", "validate@example.invalid")

    from backend.store import split_db
    from backend.store.db import CausalityStore
    from backend.store.reconcile import reconcile

    store = CausalityStore(str(path))
    try:
        main_path = str(path)
        marker = json.loads(store.conn.execute(
            "SELECT value FROM split_state WHERE key = 'split_complete'"
        ).fetchone()[0])
        print("== legacy sha256:", marker["legacy_sha256"])
        print("== backup set   :", marker["backup_dir"])
        print(f"{'table':32s} {'rows':>8s}  content hash (legacy == split, verified)")
        for t, info in sorted(marker["tables"].items()):
            print(f"{t:32s} {info['count']:8d}  {info.get('hash', '')}"
                  + (f"  legacy_session set on {info['legacy_session']}"
                     if "legacy_session" in info else ""))
        print("== read paths on the split store")
        print("users            :", len(store.list_users()))
        print("projects         :", len(store.list_projects()))
        evals = store.list_all_evaluations()
        print("evaluations      :", len(evals))
        ok = sum(1 for e in evals if store.get_evaluation(e["id"]) is not None)
        print("get_evaluation ok:", ok)
        print("statements read  :", sum(len(store.get_statements(e["id"]))
                                        for e in evals))
        print("bank stats       :", store.bank_stats())
        print("schema_meta rows :", store.conn.execute(
            "SELECT count(*) FROM schema_meta").fetchone()[0], "(main file)")
        rep = reconcile(store, min_age_s=0)
        print("reconcile        :", rep.counts or "consistent")
        print("files            :", sorted(p.name for p in
                                           Path(main_path).parent.iterdir()))
    finally:
        store.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
