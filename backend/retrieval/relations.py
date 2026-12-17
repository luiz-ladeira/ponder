"""Relations between two papers, read from Europe PMC only (statement engine P8).

Per paper two calls: the core record (``search``, ``PMCID:`` query) and the
references endpoint. No PDF and no full text is read. The rules, all deliberately
plain:

* ``cites``         the reference list of one paper names the other (by PMID,
                    PMCID or DOI).
* ``preprint_of``   the record's preprint link points at the other paper.
* ``same_dataset``  both records list the same accession in the same database.
* ``same_group``    the last author has the same surname and first initial in both
                    papers and the two affiliation texts match (equal, or one
                    contains the other once case and punctuation are removed).
                    A name alone is never enough: "Wang L" is two hundred people.

A relation is a reason to look twice, not a verdict: nothing here feeds a rating.
The core-record fields used (``commentCorrectionList``, ``dbCrossReferenceList``,
author affiliations) follow the public Europe PMC JSON; the parsers accept a missing
or differently shaped field and then simply find no edge.
"""

from __future__ import annotations

import logging
import re
from typing import Callable

import httpx
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_random_exponential

from backend.retrieval import epmc

log = logging.getLogger(__name__)

GetJson = Callable[[str, dict], dict]
_throttle_client = epmc.EpmcClient()


@retry(stop=stop_after_attempt(3), wait=wait_random_exponential(min=3, max=30),
       retry=retry_if_exception(epmc._is_retryable), reraise=True)
def get_json(path: str, params: dict) -> dict:
    """One Europe PMC JSON call, at the client's own pace and retry rules."""
    _throttle_client._throttle()
    with httpx.Client(timeout=60) as client:
        r = client.get(f"{epmc._EPMC_BASE}/{path.lstrip('/')}", params={**params, "format": "json"})
    r.raise_for_status()
    return r.json()


# ── reading one paper ────────────────────────────────────────────────────────

def _norm(text: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


def _ids(pmid=None, pmcid=None, doi=None) -> set[str]:
    out = set()
    if pmid:
        out.add(f"pmid:{str(pmid).strip()}")
    if pmcid:
        out.add(f"pmcid:{str(pmcid).strip().upper()}")
    if doi:
        out.add(f"doi:{str(doi).strip().lower()}")
    return out


def _listed(node, *keys) -> list:
    for k in keys:
        node = (node or {}).get(k) if isinstance(node, dict) else None
    return node if isinstance(node, list) else []


def _reference_ids(ref: dict) -> set[str]:
    source, rid = ref.get("source"), ref.get("id")
    pmid = ref.get("pmid") or (rid if source == "MED" else None)
    pmcid = ref.get("pmcid")
    if not pmcid and source == "PMC" and rid:
        pmcid = rid if str(rid).upper().startswith("PMC") else f"PMC{rid}"
    return _ids(pmid, pmcid, ref.get("doi"))


def _last_author(record: dict) -> tuple[str, str] | None:
    authors = _listed(record, "authorList", "author")
    if not authors:
        return None
    last = authors[-1]
    name = _norm(last.get("lastName") or (last.get("fullName") or "").split(" ")[0])
    initial = _norm(last.get("initials") or last.get("firstName"))[:1]
    affs = [a.get("affiliation") for a in _listed(last, "authorAffiliationDetailsList", "authorAffiliation")]
    affs.append(last.get("affiliation"))
    affiliation = " ".join(_norm(a) for a in affs if a)
    if not name or not affiliation:
        return None
    return f"{name} {initial}".strip(), affiliation


def _datasets(record: dict) -> set[tuple[str, str]]:
    out = set()
    for ref in _listed(record, "dbCrossReferenceList", "dbCrossReference"):
        db = _norm(ref.get("dbName"))
        for info in ref.get("dbCrossReferenceInfo") or []:
            acc = _norm(info.get("info1") if isinstance(info, dict) else info)
            if db and acc:
                out.add((db, acc))
    return out


def paper_facts(pmcid: str, get: GetJson | None = None) -> dict:
    """Everything the rules need about one paper. Raises when Europe PMC fails."""
    get = get or get_json
    hits = _listed(get("search", {"query": f"PMCID:{pmcid}", "resultType": "core",
                                  "pageSize": 1}), "resultList", "result")
    record = next((h for h in hits if (h.get("pmcid") or "").upper() == pmcid.upper()), {})
    own = _ids(record.get("pmid"), pmcid, record.get("doi"))
    counterpart: set[str] = set()
    for c in _listed(record, "commentCorrectionList", "commentCorrection"):
        if "preprint" in str(c.get("type") or "").lower():
            counterpart |= _ids(pmid=c.get("id") if c.get("source") == "MED" else None,
                                pmcid=c.get("pmcid") or (c.get("id") if c.get("source") == "PMC" else None))
    refs: set[str] = set()
    for ref in _listed(get(f"PMC/{pmcid}/references", {"pageSize": 1000}), "referenceList", "reference"):
        refs |= _reference_ids(ref)
    pub_types = {str(p).lower() for p in _listed(record, "pubTypeList", "pubType")}
    return {"pmcid": pmcid, "ids": own, "refs": refs, "counterpart": counterpart,
            "is_preprint": record.get("source") == "PPR" or "preprint" in pub_types,
            "datasets": _datasets(record), "last": _last_author(record)}


# ── comparing two papers ─────────────────────────────────────────────────────

def _same_affiliation(x: str, y: str) -> bool:
    return x == y or (min(len(x), len(y)) >= 12 and (x in y or y in x))


def edges_between(fa: dict, fb: dict) -> list[dict]:
    """The edges between two papers' facts. Pure; each edge is
    ``{a, b, kind, evidence}``."""
    a, b = fa["pmcid"], fb["pmcid"]
    out = []
    if fa["refs"] & fb["ids"]:
        out.append({"a": a, "b": b, "kind": "cites", "evidence": "reference list of the first names the second"})
    if fb["refs"] & fa["ids"]:
        out.append({"a": b, "b": a, "kind": "cites", "evidence": "reference list of the first names the second"})
    if fa["counterpart"] & fb["ids"] or fb["counterpart"] & fa["ids"]:
        pre, pub = (b, a) if fb["is_preprint"] and not fa["is_preprint"] else (a, b)
        out.append({"a": pre, "b": pub, "kind": "preprint_of", "evidence": "Europe PMC links the preprint and the published version"})
    shared = sorted(fa["datasets"] & fb["datasets"])
    if shared:
        db, acc = shared[0]
        out.append({"a": a, "b": b, "kind": "same_dataset", "evidence": f"both name {acc.upper()} in {db.upper()}"})
    la, lb = fa["last"], fb["last"]
    if la and lb and la[0] == lb[0] and _same_affiliation(la[1], lb[1]):
        out.append({"a": a, "b": b, "kind": "same_group", "evidence": "same last author and affiliation"})
    return out


def make_fetcher(get: GetJson | None = None) -> Callable[[str, str], list[dict]]:
    """A ``fetch(a, b)`` for ``source_relations.ensure_pairs``. It remembers each
    paper it has read, so one new paper compared with several others is fetched
    once. It raises when Europe PMC fails, so nothing is stored and a later call
    tries again."""
    seen: dict[str, dict] = {}

    def fetch(a: str, b: str) -> list[dict]:
        for p in (a, b):
            if p not in seen:
                seen[p] = paper_facts(p, get)
        return edges_between(seen[a], seen[b])

    return fetch
