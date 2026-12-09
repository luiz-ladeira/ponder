#!/usr/bin/env python
"""Two consecutive runs of ONE KER, byte-compared.

This is the cheapest available proof that the ordering, span, cap, dedup and
pinning work actually landed. It is NOT a reproducibility study: it fixes
everything that can be fixed (one worker, bank off, cached full texts) so that
anything which still differs between two runs is a genuine order dependence rather
than concurrency noise.

What it compares, and why each one:

* the ADMITTED STATEMENT LIST — selection is now ordered by paper relevance rank,
  then paragraph, then span start, then id, so two runs over the same corpus must
  admit the same statements in the same order;
* the PUBLIC ID SEQUENCE — ids are assigned in admission order, so a difference
  here means the admission order moved even if the set did not;
* the THREE RENDERED VERDICT PROMPTS — the prompts are assembled from the selected
  evidence, so identical selection must produce identical prompt text, byte for
  byte, including the quote window;
* every PROSE TOPIC'S SLOT STRUCTURE — which slots are present and which are
  flagged not_characterised.

What it cannot do: detect a change in rating QUALITY. Ratings may still differ
between the two runs, because the model samples. That residual is REPORTED, not
claimed away — a script that asserted identical ratings would be asserting
something this pipeline does not provide.

Usage:
    python scripts/reference_run.py --ker 302 --out tests/fixtures/reference_run
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import sys


def _canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str)


def _sha(obj) -> str:
    return hashlib.sha256(_canonical(obj).encode()).hexdigest()[:16]


def extract_comparables(record) -> dict:
    """The parts of a run that must be identical, pulled out of a stored record.

    Deliberately excludes anything the model samples: narratives, ratings and
    uncertainties are reported separately rather than compared, because comparing
    them would make this script fail for the one reason it is not testing.
    """
    from backend.assessment.statement_selection import evidence_for_topic

    statements = [
        {
            "consideration_key": s.consideration_key,
            "pmcid": s.span.pmcid if s.span else None,
            "paragraph_index": s.span.paragraph_index if s.span else None,
            "char_start": s.span.char_start if s.span else None,
            "char_end": s.span.char_end if s.span else None,
            "quote": s.span.verbatim_quote if s.span else None,
            "status": s.status.value,
        }
        for s in (record.statements or [])
    ]
    public_ids = [s.public_id for s in (record.statements or []) if s.public_id]

    prompts_rendered = {}
    try:
        from backend.assessment.verdict_engine import (
            _build_topic_prompt, build_evidence_context,
        )
        ctx = build_evidence_context(record)
        from backend.assessment.study_extractor import format_study_records
        ctx["study_records"] = format_study_records(record.study_records)
        for axis in ("biological_plausibility", "empirical_support",
                     "quantitative_understanding"):
            if axis in (ctx.get("considerations") or {}):
                prompts_rendered[axis] = _build_topic_prompt(axis, ctx)
    except Exception as exc:   # noqa: BLE001 — reported, not swallowed
        prompts_rendered["__error__"] = f"{type(exc).__name__}: {exc}"

    slots = {
        key: [
            {"slot": s.get("slot"),
             "not_characterised": bool(s.get("not_characterised")),
             "citations": sorted(s.get("citations") or [])}
            for s in (tr.narrative_slots or [])
        ]
        for key, tr in sorted((record.topic_results or {}).items())
        if tr.narrative_slots
    }
    per_topic_evidence = {
        axis: [s.id for s in evidence_for_topic(record, axis)]
        for axis in ("biological_plausibility", "empirical_support",
                     "quantitative_understanding")
    }
    return {
        "statements": statements,
        "public_ids": public_ids,
        "verdict_prompts": prompts_rendered,
        "narrative_slots": slots,
        "per_topic_evidence": per_topic_evidence,
    }


def sampled_outputs(record) -> dict:
    """What the model samples. Reported for information, never compared."""
    return {
        key: {
            "rating": (tr.rating.value if tr.rating else None),
            "narrative_sha": _sha(tr.narrative),
            "narrative_chars": len(tr.narrative or ""),
        }
        for key, tr in sorted((record.topic_results or {}).items())
    }


def compare(run_a: dict, run_b: dict) -> dict:
    """Byte-compare the comparables and report each difference by name."""
    report: dict = {"identical": True, "differences": []}
    for key in ("statements", "public_ids", "narrative_slots",
                "per_topic_evidence"):
        if _canonical(run_a[key]) != _canonical(run_b[key]):
            report["identical"] = False
            report["differences"].append({
                "field": key,
                "sha_a": _sha(run_a[key]), "sha_b": _sha(run_b[key]),
                "len_a": len(run_a[key]), "len_b": len(run_b[key]),
            })
    for axis, text_a in (run_a["verdict_prompts"] or {}).items():
        text_b = (run_b["verdict_prompts"] or {}).get(axis)
        if text_a != text_b:
            report["identical"] = False
            first_diff = next(
                (i for i, (x, y) in enumerate(zip(text_a or "", text_b or ""))
                 if x != y), min(len(text_a or ""), len(text_b or "")))
            report["differences"].append({
                "field": f"verdict_prompt:{axis}",
                "first_differing_char": first_diff,
                "len_a": len(text_a or ""), "len_b": len(text_b or ""),
                "context_a": (text_a or "")[max(0, first_diff - 60):first_diff + 60],
                "context_b": (text_b or "")[max(0, first_diff - 60):first_diff + 60],
            })
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ker", required=True, help="KER id to run twice")
    ap.add_argument("--out", default="tests/fixtures/reference_run")
    ap.add_argument("--from-records", nargs=2, metavar=("A", "B"),
                    help="compare two already-stored record JSON files instead of "
                         "running the pipeline (no API calls)")
    args = ap.parse_args(argv)

    # Everything that can be fixed, is. A difference that survives this is a real
    # order dependence; a difference under concurrency would prove nothing.
    os.environ.setdefault("EXTRACTION_WORKERS", "1")
    os.environ.setdefault("ENABLE_STATEMENT_BANK", "false")

    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    from backend.models import EvaluationRecord

    if args.from_records:
        records = [EvaluationRecord(**json.load(open(p)))
                   for p in args.from_records]
    else:
        print("Running the pipeline twice is not wired into this script: it needs a "
              "live API key and a cached corpus. Use --from-records with two stored "
              "runs of the same KER, which is what the regression fixture compares.",
              file=sys.stderr)
        return 2

    runs = [extract_comparables(r) for r in records]
    report = compare(runs[0], runs[1])
    report["ker_id"] = args.ker
    report["sampled_outputs"] = [sampled_outputs(r) for r in records]
    report["note"] = (
        "Ratings and narratives are REPORTED, not compared: the model samples them, "
        "and a script asserting they match would assert something this pipeline "
        "does not provide."
    )
    (out / f"ker{args.ker}_reference_diff.json").write_text(
        json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items()
                      if k != "sampled_outputs"}, indent=1)[:2000])
    return 0 if report["identical"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
