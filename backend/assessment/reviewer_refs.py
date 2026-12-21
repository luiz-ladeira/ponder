"""References that reviewers add to an assessment: checking, looking up, reading.

A reference is ``{"type": "doi" | "pmid", "value": str}``. It reaches the record
in two ways: attached to a rating override (the literature the expert relied on)
and added to the Evidence Collection Strategy. Both are validated here, once.

Reading follows the pipeline's own rules. A reference is resolved to a PMCID
through Europe PMC, its full text comes through the usual licence-gated fetch
(Europe PMC, then NCBI PMC), and a reference with no open full text stays
"abstract/metadata only". No PDF is ever read.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone

log = logging.getLogger(__name__)

MAX_REFERENCES = 20
DOI_RE = re.compile(r"^10\.\d{4,9}/\S+$")
PMID_RE = re.compile(r"^\d{1,9}$")
_DOI_PREFIX = re.compile(r"^(?:https?://)?(?:dx\.)?doi\.org/|^doi:\s*", re.I)

FULL_TEXT = "full text"
METADATA_ONLY = "abstract/metadata only"


def clean_reference(item) -> dict:
    """``{"type", "value"}`` from one request item, or ``ValueError`` saying why not.

    A bare string is classified by shape (digits are a PMID, anything else a
    DOI), so an older client that posts identifiers as text keeps working.
    """
    if isinstance(item, str):
        item = {"type": "pmid" if PMID_RE.match(item.strip()) else "doi", "value": item}
    if not isinstance(item, dict):
        raise ValueError("A reference is {type, value}.")
    kind = str(item.get("type") or "").strip().lower()
    value = str(item.get("value") or "").strip()
    if kind == "doi":
        value = _DOI_PREFIX.sub("", value).strip()
        if not DOI_RE.match(value):
            raise ValueError(f"'{value}' is not a DOI (expected 10.xxxx/...).")
    elif kind == "pmid":
        if not PMID_RE.match(value):
            raise ValueError(f"'{value}' is not a PMID (1 to 9 digits).")
    else:
        raise ValueError("A reference type is 'doi' or 'pmid'.")
    return {"type": kind, "value": value}


def clean_references(items, *, existing: list[dict] | None = None) -> list[dict]:
    """The validated list. Duplicates (case-insensitive) and more than 20 are refused.

    ``existing`` are references already held, counted against the limit and the
    duplicate check.
    """
    held = [(r["type"], r["value"].lower()) for r in (existing or [])]
    out: list[dict] = []
    for item in items or []:
        ref = clean_reference(item)
        key = (ref["type"], ref["value"].lower())
        if key in held:
            raise ValueError(f"{ref['type'].upper()} {ref['value']} is listed twice.")
        held.append(key)
        out.append(ref)
    if len(held) > MAX_REFERENCES:
        raise ValueError(f"At most {MAX_REFERENCES} references are allowed.")
    return out


def lookup(ref: dict):
    """The Europe PMC record for a reference: ArticleMetadata, or None when not found.

    Raises on a network or HTTP failure, so the caller can say "error".
    """
    from backend.retrieval.epmc import lookup_reference_record
    return lookup_reference_record(ref["type"], ref["value"])


def check_reference(ref: dict) -> dict:
    """``{status: found | not_found | error, citation}`` for the check endpoint."""
    try:
        meta = lookup(ref)
    except Exception as exc:  # noqa: BLE001  (reported as a status, never raised)
        log.warning("reference check failed: %s", exc.__class__.__name__)
        return {"status": "error", "citation": ""}
    if meta is None:
        return {"status": "not_found", "citation": ""}
    return {"status": "found", "citation": meta.apa7_citation()}


# ── reading the references at reassessment ───────────────────────────────────

def _live_references(record) -> list[dict]:
    """Every reviewer reference still in force, each with the context it was given in."""
    rows = []
    for o in record.rating_overrides:
        if o.released:
            continue
        for r in o.references:
            if r.get("type") in ("doi", "pmid"):
                rows.append({**{k: r[k] for k in ("type", "value")},
                             "rating": o.rating.value, "rationale": o.rationale,
                             "added_by": r.get("added_by") or o.overridden_by,
                             "added_at": r.get("added_at") or o.timestamp.isoformat(),
                             "consideration_key": o.consideration_key})
    for r in record.added_references:
        rows.append({**r, "rating": "", "rationale": ""})
    return rows


async def read_reviewer_references(record, fetch, progress=None, units=None) -> list[dict]:
    """Resolve and read every live reviewer reference; keep the outcome on the record.

    ``fetch(meta)`` is the licence-gated full-text fetch for one resolved paper
    and returns True when open full text was retrieved. A paper joins the
    record's article metadata, so the citation resolves in the report.
    """
    out = []
    refs = _live_references(record)
    for i, ref in enumerate(refs, 1):
        row = {**ref, "pmcid": "", "citation": "", "access": METADATA_ONLY}
        try:
            meta = await _to_thread(lookup, ref)
        except Exception as exc:  # noqa: BLE001  (one reference must not end the reassessment)
            log.warning("reviewer reference lookup failed: %s", exc.__class__.__name__)
            meta = None
        if meta is not None:
            row["citation"] = meta.apa7_citation()
            row["abstract"] = (meta.abstract or "")[:800]
            if meta.pmcid:
                row["pmcid"] = meta.pmcid
                _hold_metadata(record, meta)
                if await fetch(meta):
                    row["access"] = FULL_TEXT
        out.append(row)
        if progress:
            progress(f"  Reviewer reference {ref['type'].upper()} {ref['value']}: {row['access']}.")
        if units:
            units(i, len(refs))
    record.reviewer_references = out
    return out


async def _to_thread(fn, *args):
    import asyncio
    return await asyncio.to_thread(fn, *args)


def _hold_metadata(record, a) -> None:
    if any(m.get("pmcid") == a.pmcid for m in record.articles_metadata):
        return
    record.articles_metadata.append({
        "pmcid": a.pmcid, "pmid": a.pmid, "title": a.title, "authors": a.authors,
        "journal": a.journal, "year": a.year, "doi": a.doi, "apa7": a.apa7_citation(),
        "pub_types": a.pub_types, "licence": a.licence.value, "licence_url": a.licence_url,
    })


def prompt_lines(record) -> list[str]:
    """The lines the verdict and topic prompts read for each reviewer reference."""
    lines = []
    for r in getattr(record, "reviewer_references", None) or []:
        cite = r.get("citation") or f"{r['type'].upper()} {r['value']}"
        if r.get("rating"):
            lead = (f"reviewer-supplied reference supporting an override to {r['rating']}, "
                    f"rationale: {r.get('rationale', '')}")
        else:
            lead = "reviewer-supplied reference added to the evidence collection"
        lines.append(f"{lead}; {cite} [{r.get('access', METADATA_ONLY)}]"
                     + (f"; abstract: {r['abstract']}" if r.get("abstract") else ""))
    return lines


def stamp(reference: dict, who: str) -> dict:
    """The reference with who added it and when."""
    return {**reference, "added_by": who, "added_at": datetime.now(timezone.utc).isoformat()}
