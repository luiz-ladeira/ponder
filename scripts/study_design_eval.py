"""Compare stored study designs with a gold set (statement engine P4, protocol D).

No model calls and no database access: two tab-separated files in, a report out.

    python scripts/study_design_eval.py gold.tsv paper_export.tsv

``gold.tsv`` has the columns pmcid, record_type, system, design (codes). The
export is the ``paper`` table as TSV (``COPY paper TO 'paper_export.tsv'`` with a
header); only the same four columns are read. Per field the report gives the
number of papers compared, the agreement, Cohen's kappa, and the gold papers the
store has no row for. Bars from the plan: record_type and system at least 0.90
agreement. An empty ``system`` or ``design`` is read as the code ``NA``.
"""

from __future__ import annotations

import csv
import sys
from collections import Counter

FIELDS = ("record_type", "system", "design")


def read_tsv(path: str) -> dict[str, dict[str, str]]:
    with open(path, newline="", encoding="utf-8") as fh:
        rows = csv.DictReader(fh, delimiter="\t")
        return {r["pmcid"].strip(): {f: (r.get(f) or "").strip().upper() or "NA"
                                     for f in FIELDS}
                for r in rows if (r.get("pmcid") or "").strip()}


def cohen_kappa(pairs: list[tuple[str, str]]) -> float | None:
    """Cohen's kappa over (gold, stored) pairs, or None when it is undefined
    (no pairs, or chance agreement of 1)."""
    n = len(pairs)
    if not n:
        return None
    observed = sum(a == b for a, b in pairs) / n
    gold = Counter(a for a, _ in pairs)
    stored = Counter(b for _, b in pairs)
    chance = sum(gold[c] * stored[c] for c in gold) / (n * n)
    if chance == 1:
        return None
    return (observed - chance) / (1 - chance)


def evaluate(gold: dict[str, dict], stored: dict[str, dict]) -> dict:
    shared = sorted(set(gold) & set(stored))
    report: dict = {"compared": len(shared),
                    "missing_in_store": sorted(set(gold) - set(stored)),
                    "fields": {}}
    for f in FIELDS:
        pairs = [(gold[p][f], stored[p][f]) for p in shared]
        agree = sum(a == b for a, b in pairs) / len(pairs) if pairs else None
        report["fields"][f] = {"n": len(pairs), "agreement": agree,
                               "kappa": cohen_kappa(pairs)}
    return report


def format_report(report: dict) -> str:
    def num(x):
        return "n/a" if x is None else f"{x:.3f}"

    lines = [f"papers compared: {report['compared']}",
             f"gold papers with no stored row: {len(report['missing_in_store'])}"]
    for f, r in report["fields"].items():
        lines.append(f"{f:12s} n={r['n']:4d}  agreement={num(r['agreement'])}  "
                     f"kappa={num(r['kappa'])}")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    print(format_report(evaluate(read_tsv(argv[1]), read_tsv(argv[2]))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
