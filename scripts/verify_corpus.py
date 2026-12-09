#!/usr/bin/env python
"""Verify that a stored evaluation's corpus still holds the text it was read from.

Ponder's JATS cache never expires. That is deliberate — it is what made the 20
replicates of the reproducibility study comparable — but it means a stored run
depends on an unversioned cache: if a paper is re-fetched later, Europe PMC may
return a corrected or re-typeset body under the same PMCID, and nothing in the
record would show that the evidence no longer matches its source.

``record.corpus_digest`` records a sha256 per JATS body at chunk time. This script
compares those digests against what the cache (or, with ``--refetch``, Europe PMC)
holds now, and reports which bodies changed.

    python scripts/verify_corpus.py <evaluation_id>
    python scripts/verify_corpus.py <evaluation_id> --refetch

Exit status is 0 when every body matches, 1 when any differs, 2 on a usage or
lookup error — so it can gate a replay in a Makefile or CI step.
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
    ap.add_argument("--refetch", action="store_true",
                    help="re-fetch each body from Europe PMC instead of reading the cache")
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

    epmc = None
    if args.refetch:
        from backend.retrieval import EpmcClient
        epmc = EpmcClient(store=store)

    changed: list[str] = []
    missing: list[str] = []
    unchanged = 0
    for pmcid, recorded in sorted(digests.items()):
        try:
            body = epmc.fetch_fulltext(pmcid) if epmc else store.get_cached_jats(pmcid)
        except Exception as exc:   # noqa: BLE001 \u2014 a fetch failure is "cannot verify"
            missing.append(f"{pmcid} ({exc.__class__.__name__})")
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

    source = "Europe PMC" if args.refetch else "the local JATS cache"
    print(f"{len(digests)} body/bodies recorded; {unchanged} unchanged, "
          f"{len(changed)} changed, {len(missing)} unverifiable (against {source}).")
    return 1 if (changed or missing) else 0


if __name__ == "__main__":
    raise SystemExit(main())
