"""
Key-event content read by the KER run (PC-3: read-through, no KE run of its own).

For each end of the relationship, one model call over the corpus the run already
indexed produces two fields of the AOP-Wiki key event page:

* the Handbook 2I measurability call per group (Key-Event descriptors), and
* the assay, endpoint and test system the papers name for measuring the event (2H).

Neither is a rating of the event (PC-5) and neither can be overridden. Every
measurement item carries a quote that is checked against the retrieved text;
an item whose quote is not found is dropped and counted. Nothing here models or
quantifies anything: it extracts what the papers say, with the paper.
"""

from __future__ import annotations

import logging
from typing import Any

from backend.models.evaluation import EvaluationRecord, KeEndContent

from . import prompts

log = logging.getLogger(__name__)

#: Vocabulary for the semantic passage search, in the spirit of the KE run's
#: "how it is measured" query clause (``agent/ke_orchestrator.py``).
_MEASURE_TERMS = ("assay measurement measured quantification detection method "
                  "immunoassay staining imaging endpoint in vitro in vivo "
                  "species sex life stage")
_CALLS = {"high": "High", "moderate": "Moderate", "low": "Low"}
_DIMENSIONS = ("taxon", "life_stage", "sex")


def _norm(text: str) -> str:
    return " ".join(str(text or "").split())


def _passage_texts(hits: list) -> dict[str, list[str]]:
    """Normalised paragraph text of every retrieved passage, by pmcid."""
    from .topic_engine import _passage_pmcid
    out: dict[str, list[str]] = {}
    for p in hits:
        para = getattr(p, "paragraph", None)
        text = getattr(para, "text", None) or getattr(p, "quote", "") or ""
        if text.strip():
            out.setdefault(_passage_pmcid(p), []).append(_norm(text))
    return out


def verified_measurements(items: Any, texts: dict[str, list[str]]) -> tuple[list[dict], int]:
    """Keep items whose quote is verbatim in a retrieved passage of that paper."""
    kept, dropped = [], 0
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            dropped += 1
            continue
        pmcid, quote = str(item.get("pmcid") or ""), _norm(item.get("quote"))
        if not (quote and any(quote in t for t in texts.get(pmcid, []))):
            dropped += 1
            continue
        kept.append({"assay": str(item.get("assay") or ""),
                     "endpoint": str(item.get("endpoint") or ""),
                     "test_system": str(item.get("test_system") or ""),
                     "pmcid": pmcid, "quote": quote})
    return kept, dropped


def _group_rows(rows: Any) -> list[dict]:
    out = []
    for r in rows if isinstance(rows, list) else []:
        if not isinstance(r, dict) or not str(r.get("term") or "").strip():
            continue
        dim = str(r.get("dimension") or "").strip().lower().replace(" ", "_").replace("-", "_")
        if dim not in _DIMENSIONS:
            continue
        out.append({**r, "dimension": dim,
                    "evidence": _CALLS.get(str(r.get("evidence") or "").strip().lower(), "")})
    return out


def _end_content(side: str, ke, other, record: EvaluationRecord, passage_store: Any,
                 client: Any | None) -> KeEndContent:
    from .topic_engine import _format_passages, _llm_json, _str
    content = KeEndContent(side=side)
    if passage_store is None:
        content.methods = "No indexed full text was available, so nothing was read."
        return content
    try:
        hits = passage_store.retrieve(f"{ke.title} {_MEASURE_TERMS}", top_k=15)
    except Exception as exc:  # noqa: BLE001 — degrade, never fail the run
        log.warning("key-event passage retrieve failed for %s: %s", side, exc)
        hits = []
    content.methods = (f"Read through {len(hits)} passage(s) retrieved from the corpus "
                       f"this run had already indexed; no separate search was made.")
    if not hits:
        return content
    out = _llm_json(client, prompts.build_ke_content_prompt(
        side, ke.title, other.title, ke.description or "", _format_passages(hits, record)))
    if not out:
        content.methods += " The model returned nothing usable."
        return content
    content.groups = _group_rows(out.get("groups"))
    content.no_evidence = bool(out.get("no_evidence", not content.groups)) or not content.groups
    content.measurability_call = None if content.no_evidence else _CALLS.get(
        str(out.get("overall_rating") or "").strip().lower())
    content.narrative = _str(out.get("narrative")) or ""
    content.uncertainties = _str(out.get("uncertainties")) or ""
    content.measurements, content.measurements_dropped = verified_measurements(
        out.get("measurements"), _passage_texts(hits))
    return content


def run_ke_content(record: EvaluationRecord, passage_store: Any, client: Any | None,
                   log_cb) -> None:
    """Fill ``record.ke_content`` for both ends of the relationship."""
    for side, ke, other in (("upstream", record.upstream_ke, record.downstream_ke),
                            ("downstream", record.downstream_ke, record.upstream_ke)):
        log_cb(f"  topic: key event content, {side} (measurability, how measured)…")
        record.ke_content[side] = _end_content(side, ke, other, record, passage_store, client)
