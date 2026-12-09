"""Canonical external article links.

Paper links across Ponder point to PubMed when a PMID is known, falling back to
DOI, then to the Europe PMC article page (which is always available for OA full
texts we retrieved). AOP-Wiki event/AOP links are handled separately and are not
affected by these helpers.
"""

from __future__ import annotations


def pubmed_url(pmid: str | None) -> str | None:
    pid = (pmid or "").strip()
    return f"https://pubmed.ncbi.nlm.nih.gov/{pid}/" if pid else None


def doi_url(doi: str | None) -> str | None:
    d = (doi or "").strip()
    if not d:
        return None
    if d.lower().startswith("http"):
        return d
    return f"https://doi.org/{d}"


def europepmc_url(pmcid: str | None) -> str | None:
    pid = (pmcid or "").strip()
    if not pid:
        return None
    if pid.upper().startswith("PMC"):
        pid = pid[3:]
    return f"https://europepmc.org/article/PMC/{pid}"


def paper_url(
    pmcid: str | None = None,
    pmid: str | None = None,
    doi: str | None = None,
) -> str:
    """Best paper link: PubMed (PMID) → DOI → Europe PMC (PMCID). Never empty for
    a paper we retrieved (PMCID always resolves)."""
    return (
        pubmed_url(pmid)
        or doi_url(doi)
        or europepmc_url(pmcid)
        or ""
    )
