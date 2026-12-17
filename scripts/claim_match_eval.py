"""Score the claim judge against a hand-labelled gold set. No model calls.

The gold file is a TSV with the columns ``item_id``, ``statement_id`` and ``label``
(SAME, RELATED or DIFFERENT), one row per pair a person labelled. The judge's
answers are read from ``claim_judgement``, where every verdict is stored; a pair
the judge never saw is counted as unjudged and never as a miss.

    python scripts/claim_match_eval.py gold.tsv --db data/statements.duckdb

Reported: precision of SAME at high confidence (the figure auto-merge waits on,
which should be near 100% on about 200 pairs before ``AUTO_MERGE_SAME`` is turned
on) and recall of SAME. A SAME counts only when the judge also said the
conditions match.
"""

from __future__ import annotations

import argparse
import csv
import sys

LABELS = ("SAME", "RELATED", "DIFFERENT")
_RELATED = {"NARROWER", "BROADER", "CONFLICT"}


def read_gold(path: str) -> list[dict]:
    with open(path, encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))
    for r in rows:
        r["label"] = (r.get("label") or "").strip().upper()
        if r["label"] not in LABELS:
            raise ValueError(f"label {r['label']!r} is not one of {LABELS}")
    return rows


def read_judgements(conn) -> dict[tuple[str, str], dict]:
    """The newest stored verdict per (item, statement)."""
    rows = conn.execute(
        "SELECT item_id, statement_id, verdict, conditions_match, confidence "
        "FROM claim_judgement ORDER BY judged_at").fetchall()
    return {(i, s): {"verdict": v, "conditions_match": bool(c), "confidence": conf}
            for i, s, v, c, conf in rows}


def _predicted(j: dict | None, *, high_only: bool) -> str | None:
    if j is None:
        return None
    if j["verdict"] == "SAME" and j["conditions_match"] and (
            j["confidence"] == "high" or not high_only):
        return "SAME"
    return "RELATED" if j["verdict"] in _RELATED else "DIFFERENT"


def evaluate(gold: list[dict], judgements: dict) -> dict:
    """Counts, precision and recall of SAME, with and without the high-confidence bar."""
    out = {"pairs": len(gold), "unjudged": 0, "gold_same": 0}
    for name, high in (("high", True), ("any", False)):
        tp = fp = fn = 0
        for g in gold:
            j = judgements.get((g["item_id"], g["statement_id"]))
            pred = _predicted(j, high_only=high)
            if pred is None:
                continue
            if pred == "SAME":
                tp, fp = (tp + 1, fp) if g["label"] == "SAME" else (tp, fp + 1)
            elif g["label"] == "SAME":
                fn += 1
        out[f"{name}_tp"], out[f"{name}_fp"], out[f"{name}_fn"] = tp, fp, fn
        out[f"{name}_precision"] = tp / (tp + fp) if tp + fp else None
        out[f"{name}_recall"] = tp / (tp + fn) if tp + fn else None
    for g in gold:
        out["gold_same"] += g["label"] == "SAME"
        out["unjudged"] += (g["item_id"], g["statement_id"]) not in judgements
    return out


def _pct(x) -> str:
    return "n/a" if x is None else f"{100 * x:.1f}%"


def report(result: dict) -> str:
    return "\n".join([
        f"pairs {result['pairs']} (gold SAME {result['gold_same']}, "
        f"never judged {result['unjudged']})",
        f"SAME at high confidence: precision {_pct(result['high_precision'])} "
        f"({result['high_tp']} right, {result['high_fp']} wrong), "
        f"recall {_pct(result['high_recall'])}",
        f"SAME at any confidence:  precision {_pct(result['any_precision'])} "
        f"({result['any_tp']} right, {result['any_fp']} wrong), "
        f"recall {_pct(result['any_recall'])}",
    ])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("gold", help="TSV with item_id, statement_id, label")
    ap.add_argument("--db", required=True, help="the statements database file (opened read-only)")
    args = ap.parse_args(argv)
    import duckdb
    conn = duckdb.connect(args.db, read_only=True)
    try:
        print(report(evaluate(read_gold(args.gold), read_judgements(conn))))
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
