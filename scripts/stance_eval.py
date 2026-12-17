#!/usr/bin/env python
"""Measure stance labels against hand labels (statement engine plan, protocol C).

Input is a tab-separated file with a header row and these columns:

    statement   the claim text (for the reader; not sent to a model)
    quote       the verbatim quote the stance rests on
    hypothesis  the hypothesis the stance is judged against
    gold        the adjudicated stance: supports | contradicts | context
    predicted   the stance under test (optional; see --predict)

It reports Cohen's kappa between ``gold`` and ``predicted`` (bar: at least 0.7),
the precision of ``contradicts`` (bar: above 0.9), and the confusion counts.

    python scripts/stance_eval.py labelled.tsv
    python scripts/stance_eval.py labelled.tsv --predict    # one live call per row

Without a ``predicted`` column, ``--predict`` asks the configured model for the
stance with the same blind prompt the pipeline's second pass uses (quote and
hypothesis only). That is the only path here that makes a model call.

Exit status: 0 both bars met; 1 a bar missed; 2 usage or bad input.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

STANCES = ("supports", "contradicts", "context")
KAPPA_BAR = 0.7
CONTRADICTS_PRECISION_BAR = 0.9


def cohen_kappa(gold: list[str], pred: list[str]) -> float:
    """Cohen's kappa for two raters over the same items (1.0 when chance is 1)."""
    n = len(gold)
    if n == 0 or n != len(pred):
        raise ValueError("gold and predicted must be non-empty and the same length")
    observed = sum(g == p for g, p in zip(gold, pred)) / n
    g_count, p_count = Counter(gold), Counter(pred)
    expected = sum(g_count[c] * p_count[c] for c in set(g_count) | set(p_count)) / (n * n)
    return 1.0 if expected == 1 else (observed - expected) / (1 - expected)


def contradicts_precision(gold: list[str], pred: list[str]) -> float | None:
    """Of the rows predicted ``contradicts``, the share the gold also calls so."""
    flagged = [g for g, p in zip(gold, pred) if p == "contradicts"]
    return None if not flagged else sum(g == "contradicts" for g in flagged) / len(flagged)


def read_rows(path: Path) -> list[dict]:
    with open(path, encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))
    for col in ("statement", "quote", "hypothesis", "gold"):
        if rows and col not in rows[0]:
            raise ValueError(f"column {col!r} is missing")
    for r in rows:
        r["gold"] = (r["gold"] or "").strip().lower()
        if r["gold"] not in STANCES:
            raise ValueError(f"gold stance {r['gold']!r} is not one of {STANCES}")
        r["predicted"] = (r.get("predicted") or "").strip().lower()
    return rows


def predict(rows: list[dict]) -> None:
    """Fill ``predicted`` with a live blind reading, one call per row."""
    from backend.assessment import json_salvage, prompts
    from backend.llm_concurrency import gated_generate
    from backend.llm_provider import default_model, make_client
    from backend import llm_types as types

    client = make_client()
    if client is None:
        raise SystemExit("no API key configured: --predict needs a live client")
    model = default_model("extraction")
    for r in rows:
        prompt = prompts.build_stance_recheck_prompt(
            r["hypothesis"], "the effect named in the hypothesis",
            f'[0] "{" ".join(r["quote"].split())}"')
        resp = gated_generate(
            client, model=model, contents=prompt,
            config=types.GenerateContentConfig(
                max_output_tokens=1024, response_mime_type="application/json",
                system_instruction=prompts.STANCE_RECHECK_SYSTEM))
        parsed = json_salvage.parse_json_payload(resp.text, list_key="stances").payload or {}
        answers = parsed.get("stances") or [{}]
        r["predicted"] = str(answers[0].get("stance") or "").strip().lower()


def report(rows: list[dict]) -> dict:
    gold = [r["gold"] for r in rows]
    pred = [r["predicted"] if r["predicted"] in STANCES else "context" for r in rows]
    kappa = cohen_kappa(gold, pred)
    precision = contradicts_precision(gold, pred)
    return {
        "n": len(rows),
        "kappa": round(kappa, 3),
        "contradicts_precision": None if precision is None else round(precision, 3),
        "confusion": {f"{g}->{p}": c for (g, p), c in sorted(Counter(zip(gold, pred)).items())},
        "bars": {"kappa": KAPPA_BAR, "contradicts_precision": CONTRADICTS_PRECISION_BAR},
        "kappa_met": kappa >= KAPPA_BAR,
        "contradicts_precision_met": precision is not None and precision > CONTRADICTS_PRECISION_BAR,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("tsv", type=Path)
    ap.add_argument("--predict", action="store_true",
                    help="fill the predicted column with live blind readings")
    args = ap.parse_args(argv)
    try:
        rows = read_rows(args.tsv)
        if not rows:
            raise ValueError("the file has no rows")
        if args.predict:
            predict(rows)
        elif not all(r["predicted"] for r in rows):
            raise ValueError("a predicted column is needed (or pass --predict)")
        out = report(rows)
    except (OSError, ValueError) as exc:
        print(f"stance_eval: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(out, indent=2))
    return 0 if out["kappa_met"] and out["contradicts_precision_met"] else 1


if __name__ == "__main__":
    sys.exit(main())
