"""Deterministic NCBI Taxonomy resolution for taxonomic-applicability rows.

The applicability LLM is asked for an ``ncbi_id`` but routinely omits it, so the
column rendered empty. This module resolves the real NCBI Taxonomy ID from the
row's term (scientific binomial OR common name) via NCBI E-utilities and builds
the taxonomy-browser link AOP-Wiki uses. Best-effort: any failure leaves the row
untouched and never fails a run. Results are cached per (name, api_key).
"""

from __future__ import annotations

import logging
import os
from functools import lru_cache

import httpx

log = logging.getLogger(__name__)

_ESEARCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"


def taxon_browser_url(taxon_id: str) -> str:
    """NCBI Taxonomy Browser URL for a taxon id (same target AOP-Wiki links to)."""
    return f"https://www.ncbi.nlm.nih.gov/Taxonomy/Browser/wwwtax.cgi?mode=Info&id={taxon_id}"


@lru_cache(maxsize=2048)
def _esearch_taxonomy(term: str, api_key: str) -> str | None:
    params = {"db": "taxonomy", "term": term, "retmode": "json", "retmax": "1"}
    if api_key:
        params["api_key"] = api_key
    with httpx.Client(timeout=10) as client:
        r = client.get(_ESEARCH, params=params)
        r.raise_for_status()
        ids = r.json().get("esearchresult", {}).get("idlist", [])
    return ids[0] if ids else None


def resolve_taxon_id(name: str, api_key: str = "") -> str | None:
    """Resolve a species name to its NCBI Taxonomy ID, or None.

    Tries a scientific-name match first (precise), then a general taxonomy search
    (catches common names like 'rat', 'zebrafish'). Best-effort — returns None on
    any network/parse error or no hit.
    """
    name = (name or "").strip()
    if not name:
        return None
    for term in (f"{name}[Scientific Name]", name):
        try:
            tid = _esearch_taxonomy(term, api_key)
        except Exception as exc:  # noqa: BLE001 — resolution must never fail a run
            log.debug("taxon resolve failed for %r (%s): %s", name, term, exc)
            return None
        if tid:
            return tid
    return None


def fill_taxon_ids(rows: list[dict], api_key: str | None = None, name_key: str = "term") -> list[dict]:
    """Populate ``ncbi_id`` + ``ncbi_url`` on applicability rows in place, resolving
    the taxon from ``row[name_key]`` (``"term"`` for taxonomic rows where the term IS
    the species; ``"species"`` for sex/life-stage rows that name the organism the
    measurement was made in). Only fills rows whose ``ncbi_id`` is missing/blank, so
    a model-supplied id is preserved. Mutates and returns ``rows``.
    """
    if api_key is None:
        api_key = os.environ.get("NCBI_API_KEY", "")
    for row in rows or []:
        existing = str(row.get("ncbi_id") or "").strip()
        name = str(row.get(name_key) or "").strip()
        tid = existing or (resolve_taxon_id(name, api_key) or "")
        if tid:
            row["ncbi_id"] = tid
            row["ncbi_url"] = taxon_browser_url(tid)
    return rows
