"""The Evidence Collection Strategy as data and as one short paragraph.

Everything here is derived from the record on each read, so the paragraph and
the lists change when a reviewer adds a search or a reference. A number the
record does not hold is left out of the paragraph, never filled in.
"""

from __future__ import annotations

import re

from backend.models.evaluation import StatementStatus

_WINDOW = re.compile(r"\[\s*(\d{4})\s+TO\s+(\d{4})\s*\]")
_COUNTER = "counter"


def _plural(n: int, noun: str, plural: str = "") -> str:
    return f"{n} {noun}" if n == 1 else f"{n} {plural or noun + 's'}"


def _window(spec) -> tuple[str, str] | None:
    found = _WINDOW.search(spec.date_filter_absolute or "")
    return (found.group(1), found.group(2)) if found else None


def _spec_row(spec) -> dict:
    window = _window(spec)
    return {
        "query": spec.issued_query,
        "database": "Europe PMC",
        "filters": "; ".join(x for x in (spec.oa_filter, ", ".join(spec.article_types or [])) if x),
        "date_window": f"{window[0]} to {window[1]}" if window else None,
        "records_returned": spec.epmc_total_hit_count,
        "run_date": spec.retrieved_at.date().isoformat() if spec.retrieved_at else None,
        "source": "ponder",
    }


def _user_search_row(s: dict) -> dict:
    window = f"{s['date_from']} to {s['date_to']}" if s.get("date_from") and s.get("date_to") else None
    return {"query": s["query"], "database": s.get("database") or "Europe PMC",
            "filters": s.get("filters") or "", "date_window": window,
            "records_returned": s.get("records_returned"), "run_date": s.get("run_date"),
            "source": "user"}


def added_lines(record) -> list[str]:
    """The "Added by reviewers" list as text lines: what, who, when."""
    return [f"{r['kind'].capitalize()}: {r['value']}"
            + (f" ({r['access']})" if r.get("access") else "")
            + ", added by a reviewer" + (f" on {r['when'][:10]}" if r.get("when") else "")
            for r in _added(record)]


def _added(record) -> list[dict]:
    read = {(r["type"], r["value"].lower()): r["access"] for r in record.reviewer_references}
    rows = [{"kind": "search", "value": s["query"], "who": s.get("added_by", ""),
             "when": s.get("added_at", "")} for s in record.complementary_searches]
    refs = [(r, r.get("added_by", ""), r.get("added_at", "")) for r in record.added_references]
    for o in record.rating_overrides:
        if not o.released:
            refs += [(r, r.get("added_by") or o.overridden_by,
                      r.get("added_at") or o.timestamp.isoformat())
                     for r in o.references if r.get("type") in ("doi", "pmid")]
    for r, who, when in refs:
        rows.append({"kind": "reference", "value": f"{r['type'].upper()} {r['value']}",
                     "who": who, "when": when,
                     "access": read.get((r["type"], r["value"].lower()), "")})
    return rows


def narrative(record) -> str:
    """One paragraph, British English, built only from counts the record holds."""
    pc = record.prisma_counts or {}
    specs = list(record.retrieval_specs or [])
    own = [s for s in specs if not s.source.startswith(f"epmc-{_COUNTER}")]
    counter = [s for s in specs if s.source.startswith(f"epmc-{_COUNTER}")]
    window = next((w for w in map(_window, own) if w), None)

    sentences = []
    if own or pc.get("identified") is not None:
        where = "open-access full text" + (f", {window[0]} to {window[1]}" if window else "")
        text = f"Literature was searched in Europe PMC ({where})"
        if own:
            up, dn = record.upstream_ke.title, record.downstream_ke.title
            text += f" with {_plural(len(own), 'query', 'queries')} covering {up} and {dn}"
        sentences.append(text + ".")

    counts = [(pc.get("identified"), "{} were identified", "record"),
              (pc.get("after_date_oa_filter"), "{} remained after the date and open-access filters",
               "record"),
              (pc.get("fulltext_retrieved"), "{} were read", "full text")]
    parts = [tmpl.format(_plural(n, noun)) for n, tmpl, noun in counts if n is not None]
    if parts:
        joined = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + ", and " + parts[-1]
        sentences.append(joined[0].upper() + joined[1:] + ".")

    statements = record.statements or []
    if statements:
        accepted = sum(s.status == StatementStatus.ACCEPTED for s in statements)
        sentences.append(f"{_plural(len(statements), 'statement')} were extracted, of which "
                         f"{accepted} were accepted after review.")

    returned = [s.epmc_total_hit_count for s in counter if s.epmc_total_hit_count is not None]
    if returned:
        sentences.append("A counter-evidence search ran separately and returned "
                         f"{_plural(sum(returned), 'record')}.")

    added = [(len(record.complementary_searches), "complementary search"),
             (sum(r["kind"] == "reference" for r in _added(record)), "reference")]
    shown = [_plural(n, noun) for n, noun in added if n]
    if shown:
        sentences.append(" and ".join(shown) + " were added by reviewers.")
    return " ".join(sentences)


def strategy_payload(record, names: dict[str, str] | None = None) -> dict:
    """The strategy as the workspace shows it, derived on every read.

    The record holds reviewer ids. ``names`` (id to name) is passed for a viewer
    who may see names; without it the ids are what comes back.
    """
    names = names or {}
    specs = list(record.retrieval_specs or [])
    added = [{**r, "who": names.get(r["who"], r["who"])} for r in _added(record)]
    return {
        "narrative": narrative(record),
        "searches": ([_spec_row(s) for s in specs if not s.source.startswith(f"epmc-{_COUNTER}")]
                     + [_user_search_row(s) for s in record.complementary_searches]),
        "counter_evidence": [_spec_row(s) for s in specs
                             if s.source.startswith(f"epmc-{_COUNTER}")],
        "added_by_reviewers": added,
    }
