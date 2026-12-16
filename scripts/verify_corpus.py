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

A cut quote in an export carries a locator (paper, section, paragraph, offsets)
and ``quote_sha256``. To confirm the FULL quote at those offsets against the
hash, with the paper fetched afresh from Europe PMC (QL-2):

    python scripts/verify_corpus.py --refetch --quote PMC123456 \\
        --paragraph 4 --offsets 120:360 --sha256 <quote_sha256>

Exit status is 0 on a match, 1 when the text at those offsets does not hash to
the value, 2 when the paper or paragraph cannot be read.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()


def verify_quote(paragraphs, paragraph_index: int, offsets: str, sha256: str,
                 section: str | None = None) -> tuple[int, str]:
    """Hash the text at ``offsets`` of one paragraph against ``sha256``.

    Returns (exit status, message): 0 match, 1 mismatch, 2 unreadable.
    """
    from backend.assessment.source_stamp import sha256_normalised
    try:
        start, end = (int(x) for x in offsets.split(":"))
    except ValueError:
        return 2, f"offsets must look like START:END, not {offsets!r}"
    para = next((p for p in paragraphs if p.paragraph_index == paragraph_index
                 and (not section or p.section_xpath == section)), None)
    if para is None:
        return 2, f"paragraph {paragraph_index} not found in the paper"
    if sha256_normalised(para.text[start:end]) == sha256.strip().lower():
        return 0, "MATCH: the full quote at those offsets has the recorded hash."
    return 1, "MISMATCH: the text at those offsets does not have the recorded hash."


def _main_quote(args) -> int:
    from backend.retrieval import EpmcClient
    from backend.retrieval.epmc import fetch_metadata_for_pmcids
    from backend.retrieval.jats import JatsChunker
    missing = [n for n in ("paragraph", "offsets", "sha256")
               if getattr(args, n) in (None, "")]
    if missing:
        print("--quote needs --" + ", --".join(missing), file=sys.stderr)
        return 2
    epmc = EpmcClient()
    epmc.register_licences(fetch_metadata_for_pmcids([args.quote]))
    try:
        body = epmc.fetch_fulltext_xml(args.quote)
    except Exception as exc:   # noqa: BLE001 - "cannot verify", named by class
        print(f"{args.quote}: cannot be fetched "
              f"({getattr(exc, 'status', exc.__class__.__name__)}).", file=sys.stderr)
        return 2
    if not body:
        print(f"{args.quote}: no full text available.", file=sys.stderr)
        return 2
    status, message = verify_quote(JatsChunker().chunk(args.quote, body),
                                   args.paragraph, args.offsets, args.sha256,
                                   args.section)
    print(message, file=sys.stderr if status == 2 else sys.stdout)
    return status


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("evaluation_id", nargs="?", help="id of a stored evaluation")
    ap.add_argument("--quote", metavar="PMCID",
                    help="verify one quote of this paper instead of a corpus")
    ap.add_argument("--paragraph", type=int, help="paragraph index of the quote")
    ap.add_argument("--section", help="section path of the quote (optional check)")
    ap.add_argument("--offsets", help="START:END of the quote in the paragraph")
    ap.add_argument("--sha256", help="quote_sha256 shipped with the quote")
    ap.add_argument("--refetch", action="store_true", required=True,
                    help="re-fetch each body from Europe PMC (the only source: Ponder keeps no cache)")
    ap.add_argument("--quiet", action="store_true", help="print only the summary line")
    args = ap.parse_args()
    if args.quote:
        return _main_quote(args)
    if not args.evaluation_id:
        ap.error("give an evaluation id, or --quote PMCID")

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
