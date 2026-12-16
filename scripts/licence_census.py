#!/usr/bin/env python
"""Count the papers of past runs by licence class (metadata lookups only).

Reports, for the PMCIDs in the stored corpus manifests (or in a file named with
``--pmcids``), how many papers each licence class holds, and how many of them the
full-text gate would refuse. No full text is downloaded and nothing is written.
Run it before decision D1 of PLAN_fulltext_cache is final.

    python scripts/licence_census.py
    python scripts/licence_census.py --pmcids ids.txt
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.retrieval.licence import (  # noqa: E402
    ALLOWED_FOR_FULLTEXT, ALLOWED_FOR_VERBATIM_RELEASE, Licence, valid_pmcid,
)


def census(pmcids, lookup) -> Counter:
    """Licence class -> paper count. An id the lookup does not answer for is UNKNOWN."""
    wanted = [p for p in dict.fromkeys(valid_pmcid(p) for p in pmcids) if p]
    answered = {m.pmcid: m.licence for m in lookup(wanted)}
    return Counter(answered.get(p, Licence.UNKNOWN) for p in wanted)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pmcids", help="text file with one PMCID per line (default: all manifests)")
    args = ap.parse_args()

    if args.pmcids:
        pmcids = Path(args.pmcids).read_text(encoding="utf-8").split()
    else:
        from backend.store.db import CausalityStore
        store = CausalityStore()
        pmcids = [r[0] for r in store.conn.execute(
            "SELECT DISTINCT pmcid FROM corpus_manifest WHERE pmcid IS NOT NULL").fetchall()]
    if not pmcids:
        print("No PMCIDs to look up.", file=sys.stderr)
        return 2

    from backend.retrieval.epmc import fetch_metadata_for_pmcids
    counts = census(pmcids, fetch_metadata_for_pmcids)
    total = sum(counts.values())
    for lic, n in counts.most_common():
        print(f"{lic.value:<12} {n:>6}  ({n / total:.1%})")
    cached = sum(n for lic, n in counts.items() if lic in ALLOWED_FOR_FULLTEXT)
    verbatim = sum(n for lic, n in counts.items() if lic in ALLOWED_FOR_VERBATIM_RELEASE)
    print(f"\n{total} paper(s): {cached} allowed for full text, {total - cached} refused, "
          f"{verbatim} allowed for verbatim release.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
