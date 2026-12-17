#!/usr/bin/env python
"""Measure the length and fidelity of stored statements (statement engine P5, protocol A).

Reads the grounded statements of a store and reports, with no model call:

  M1  quote length: median and 95th percentile in characters, and the share above
      240, 360 and 400 characters; the median number of sentences
  M2  claims of at most 25 words
  M3  numbers in the claim that appear in the quote
  M4  claims that start with a pronoun or demonstrative
  M8  statements per paper, and the share that fails at least one gate check

The gate checks are re-run on every statement, so the report is a baseline for
statements written before the caps existed as well as a measure of new ones.

    python scripts/statement_length_report.py [--db PATH] [--evaluation-id ID ...]

It only SELECTs, but it opens the store the way the app does, and the app applies
pending migrations on open: point ``--db`` at a copy of a live file.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.assessment import statement_gate as gate  # noqa: E402


def load_payloads(store, evaluation_ids: list[str] | None = None) -> list[dict]:
    sql = "SELECT payload FROM grounded_statements"
    params: list = []
    if evaluation_ids:
        sql += " WHERE evaluation_id IN (" + ", ".join("?" for _ in evaluation_ids) + ")"
        params = list(evaluation_ids)
    return [json.loads(r[0]) for r in store.conn.execute(sql, params).fetchall()]


def _share(n: int, total: int) -> float | None:
    return n / total if total else None


def _percentile(values: list[int], q: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return float(ordered[min(len(ordered) - 1, int(q * len(ordered)))])


def measure(payloads: list[dict]) -> dict:
    """The metrics over a list of stored statement payloads."""
    quotes, sentences, claim_words = [], [], []
    pronoun = numbers_total = numbers_found = 0
    failing = 0
    checks: Counter = Counter()
    per_paper: Counter = Counter()
    entailment: Counter = Counter()
    for p in payloads:
        span = p.get("span") or {}
        quote = span.get("verbatim_quote") or ""
        claim = (p.get("claim") or "").strip()
        quotes.append(len(quote))
        sentences.append(gate.sentence_count(quote) if quote else 0)
        claim_words.append(len(claim.split()))
        pronoun += gate.starts_with_pronoun(claim)
        nq = gate.norm(quote)
        for tok in gate.digit_tokens(claim):
            numbers_total += 1
            numbers_found += gate.norm(tok) in nq
        failed = gate.check_statement(
            claim, quote, key_text=p.get("key_text"), table_ref=p.get("table_ref"),
            is_table="table" in (span.get("section_xpath") or "").lower())
        failing += bool(failed)
        checks.update(failed)
        per_paper[(p.get("evaluation_id"), span.get("pmcid"))] += 1
        if p.get("entailment"):
            entailment[p["entailment"]] += 1
    n = len(payloads)
    return {
        "statements": n,
        "papers": len(per_paper),
        "m1_quote_chars_median": statistics.median(quotes) if quotes else None,
        "m1_quote_chars_p95": _percentile(quotes, 0.95),
        "m1_quote_sentences_median": statistics.median(sentences) if sentences else None,
        "m1_share_above": {t: _share(sum(q > t for q in quotes), n) for t in (240, 360, 400)},
        "m2_claim_at_most_25_words": _share(sum(w <= gate.CLAIM_MAX_WORDS for w in claim_words), n),
        "m3_numbers_in_claim": numbers_total,
        "m3_numbers_found_in_quote": _share(numbers_found, numbers_total),
        "m4_pronoun_initial": _share(pronoun, n),
        "m8_statements_per_paper_median": (
            statistics.median(per_paper.values()) if per_paper else None),
        "m8_gate_failure_share": _share(failing, n),
        "gate_failures_by_check": dict(sorted(checks.items())),
        "entailment": dict(sorted(entailment.items())),
    }


def _pct(x: float | None) -> str:
    return "n/a" if x is None else f"{x:.1%}"


def format_report(r: dict) -> str:
    above = r["m1_share_above"]
    lines = [
        f"{r['statements']} statement(s) from {r['papers']} paper(s)",
        f"M1 quote length: median {r['m1_quote_chars_median']} chars, 95th percentile "
        f"{r['m1_quote_chars_p95']} chars, median {r['m1_quote_sentences_median']} sentence(s)",
        "   share above 240 / 360 / 400 chars: "
        f"{_pct(above[240])} / {_pct(above[360])} / {_pct(above[400])}",
        f"M2 claims of at most 25 words: {_pct(r['m2_claim_at_most_25_words'])}",
        f"M3 numbers in the claim found in the quote: {_pct(r['m3_numbers_found_in_quote'])} "
        f"({r['m3_numbers_in_claim']} numbers)",
        f"M4 pronoun-initial claims: {_pct(r['m4_pronoun_initial'])}",
        f"M8 statements per paper (median): {r['m8_statements_per_paper_median']}; "
        f"gate-failure share: {_pct(r['m8_gate_failure_share'])}",
    ]
    if r["gate_failures_by_check"]:
        lines.append("   failures by check: " + ", ".join(
            f"{k} {v}" for k, v in r["gate_failures_by_check"].items()))
    if r["entailment"]:
        lines.append("   entailment (log-only): " + ", ".join(
            f"{k} {v}" for k, v in r["entailment"].items()))
    return "\n".join(lines)


def main(argv=None, *, store=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", help="the assessments DuckDB file (default: the app's own)")
    ap.add_argument("--evaluation-id", action="append", default=[],
                    help="limit to one assessment (repeatable)")
    args = ap.parse_args(argv)
    if store is None:
        from backend.store.db import CausalityStore
        store = CausalityStore(args.db)
    payloads = load_payloads(store, args.evaluation_id)
    if not payloads:
        print("No statements found.", file=sys.stderr)
        return 2
    print(format_report(measure(payloads)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
