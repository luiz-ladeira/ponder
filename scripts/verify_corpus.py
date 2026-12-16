#!/usr/bin/env python
"""Verify that a stored evaluation's corpus still holds the text it was read from.

Ponder keeps no article text: the full-text cache lives in memory for one login
session only. ``record.corpus_digest`` holds a sha256 per JATS body, taken at
chunk time. This script re-fetches each paper from Europe PMC, through the same
licence gate as a run (a paper that is not on the full-text allow list is never
downloaded and is reported as unverifiable), and reports which bodies changed.

    python scripts/verify_corpus.py <evaluation_id> --refetch

Exit status is 0 when every body matches, 1 when any differs, 2 on a usage or
lookup error. It can gate a replay in a Makefile or CI step.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("evaluation_id", help="id of a stored evaluation")
    ap.add_argument("--refetch", action="store_true", required=True,
                    help="re-fetch each body from Europe PMC (the only source: Ponder keeps no cache)")
    ap.add_argument("--quiet", action="store_true", help="print only the summary line")
    args = ap.parse_args()

    from backend.store.db import CausalityStore

    store = CausalityStore()
    record = store.get_evaluation(args.evaluation_id)
    if record is None:
        print(f"No evaluation with id {args.evaluation_id!r}.", file=sys.stderr)
        return 2

    digests: dict[str, str] = dict(getattr(record, "corpus_digest", {}) or {})
    if not digests:
        print(
            f"Evaluation {args.evaluation_id} carries no corpus_digest. It was produced "
            f"before per-body hashing was added (Ponder plan, step 0.3), so what it read "
            f"cannot be verified \u2014 only re-run.",
            file=sys.stderr,
        )
        return 2

    from backend.retrieval import EpmcClient
    from backend.retrieval.epmc import fetch_metadata_for_pmcids
    epmc = EpmcClient()     # no cache: nothing is kept
    epmc.register_licences(fetch_metadata_for_pmcids(list(digests)))

    changed: list[str] = []
    missing: list[str] = []
    unchanged = 0
    for pmcid, recorded in sorted(digests.items()):
        try:
            body = epmc.fetch_fulltext_xml(pmcid)
        except Exception as exc:   # noqa: BLE001 \u2014 a fetch failure is "cannot verify"
            # A refused paper names its state (not_open_licence, licence_unknown);
            # anything else is reported by class only, never by message.
            missing.append(f"{pmcid} ({getattr(exc, 'status', exc.__class__.__name__)})")
            continue
        if not body:
            missing.append(f"{pmcid} (absent)")
            continue
        now = _sha(body)
        if now == recorded:
            unchanged += 1
        else:
            changed.append(pmcid)
            if not args.quiet:
                print(f"CHANGED {pmcid}")
                print(f"        recorded {recorded[:16]}")
                print(f"        now      {now[:16]}")

    if missing and not args.quiet:
        for m in missing:
            print(f"MISSING {m}")

    source = "Europe PMC"
    print(f"{len(digests)} body/bodies recorded; {unchanged} unchanged, "
          f"{len(changed)} changed, {len(missing)} unverifiable (against {source}).")
    return 1 if (changed or missing) else 0


if __name__ == "__main__":
    raise SystemExit(main())
