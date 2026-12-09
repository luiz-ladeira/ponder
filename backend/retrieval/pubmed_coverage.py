"""
PubMed coverage audit — counts only.

Ponder grounds every claim in a verbatim passage, so a record without
retrievable full text cannot produce evidence: there is no passage to cut a
quotation from. That is why the assessment rests on the Open Access subset. But
reporting only what was read invites the reader to mistake it for the literature,
so this module asks PubMed how many records the same question reaches, and the
answer is reported next to how many of them Ponder could actually ground in.

What this module does NOT do, by design:

* it never retrieves PubMed record text — no titles, no abstracts, no bodies;
* nothing it returns enters the passage store or can become a statement;
* it never changes a rating, a count in the evidence flow, or a search result.

It uses E-utilities ``esearch`` with ``rettype=count``, which returns a single
number. A failure is recorded as a failure (``error``) rather than as a zero: "we
could not check" and "there is nothing there" are different claims.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone

import httpx

from backend.models import PubMedCoverage

log = logging.getLogger(__name__)

_ESEARCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
_TIMEOUT = 20.0

# Europe PMC field syntax that has no PubMed equivalent. These express the
# open-access restriction itself, which is exactly what the audit measures
# against, so they are dropped rather than translated.
_EPMC_ONLY = (
    "OPEN_ACCESS:Y", "IN_EPMC:Y", "HAS_FT:Y", "SRC:PPR", "SRC:MED",
)


def translate_query(epmc_query: str) -> str:
    """
    The same question in PubMed syntax.

    Deliberately conservative: the open-access and Europe-PMC-index clauses are
    removed (they are the restriction being measured), the publication-date range
    is rewritten to PubMed's date field, and everything else is left as typed.
    No synonym expansion and no re-ranking — a cleverer translation would measure
    a different question, and the number would stop being comparable.
    """
    q = " ".join((epmc_query or "").split())
    for token in _EPMC_ONLY:
        q = re.sub(rf"\bNOT\s+{re.escape(token)}\b", " ", q, flags=re.I)
        q = re.sub(rf"\bAND\s+{re.escape(token)}\b", " ", q, flags=re.I)
        q = re.sub(rf"\b{re.escape(token)}\b", " ", q, flags=re.I)
    # FIRST_PDATE:[2010-01-01 TO 2026-12-31] → ("2010/01/01"[dp] : "2026/12/31"[dp])
    def _dates(m: re.Match) -> str:
        lo = m.group(1).replace("-", "/")
        hi = m.group(2).replace("-", "/")
        return f'("{lo}"[dp] : "{hi}"[dp])'
    q = re.sub(
        r"FIRST_PDATE:\[\s*([\d-]+)\s+TO\s+([\d-]+)\s*\]", _dates, q, flags=re.I,
    )
    q = re.sub(r"PUB_TYPE:\s*\"([^\"]+)\"", r'"\1"[pt]', q, flags=re.I)
    # Dropping the open-access clauses leaves empty groups and dangling operators
    # ("( AND )", "AND AND"). PubMed rejects those outright, so the residue is
    # cleaned until the string stops changing.
    for _ in range(6):
        before = q
        q = re.sub(r"\(\s*(?:AND|OR|NOT)?\s*\)", " ", q, flags=re.I)      # empty group
        q = re.sub(r"\(\s*(?:AND|OR|NOT)\s+", "(", q, flags=re.I)          # "( AND x"
        q = re.sub(r"\s+(?:AND|OR|NOT)\s*\)", ")", q, flags=re.I)          # "x AND )"
        q = re.sub(r"\b(AND|OR)\s+(?:AND|OR)\b", r"\1", q, flags=re.I)     # "AND AND"
        q = re.sub(r"\bAND\s+NOT\s+(?=AND\b|OR\b|\)|$)", " ", q, flags=re.I)
        q = re.sub(r"^\s*(?:AND|OR|NOT)\s+", "", q, flags=re.I)
        q = re.sub(r"\s+(?:AND|OR|NOT)\s*$", "", q, flags=re.I)
        q = " ".join(q.split())
        if q == before:
            break
    return q


def pubmed_count(query: str, *, contact_email: str | None = None) -> int:
    """How many PubMed records the query reaches. Raises on a failed request."""
    params: dict[str, str] = {
        "db": "pubmed",
        "term": query,
        "rettype": "count",
        "retmode": "json",
        "tool": "ponder",
    }
    if contact_email:
        params["email"] = contact_email
    with httpx.Client(timeout=_TIMEOUT) as client:
        response = client.get(_ESEARCH, params=params)
        response.raise_for_status()
        payload = response.json()
    return int(payload["esearchresult"]["count"])


def audit_coverage(
    record, epmc_query: str, *, contact_email: str | None = None,
) -> PubMedCoverage:
    """
    Record how much of the literature on this question Ponder could ground in.

    ``oa_full_text_available`` is the Europe PMC hit count the run already has —
    the records that passed the open-access and date filters — and ``assessed``
    is how many full texts it actually read. The three numbers together say what
    the assessment covers without implying it covers everything.
    """
    pc = record.prisma_counts or {}
    translated = translate_query(epmc_query)
    coverage = PubMedCoverage(
        query=translated,
        oa_full_text_available=pc.get("after_date_oa_filter"),
        assessed=pc.get("fulltext_retrieved"),
        checked_at=datetime.now(timezone.utc),
    )
    if not translated:
        coverage.error = "No query was available to translate, so coverage was not checked."
        return coverage
    try:
        coverage.identified = pubmed_count(translated, contact_email=contact_email)
    except Exception as exc:   # noqa: BLE001 — an audit failure must never fail a run
        coverage.error = f"The PubMed count could not be retrieved ({exc.__class__.__name__})."
        log.warning("PubMed coverage audit failed: %s", exc)
    return coverage
