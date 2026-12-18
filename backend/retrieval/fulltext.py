"""
Concurrent full-text fetch for the assessment Step-2 loop.

Fetches JATS full texts for a relevance-ranked candidate pool in bounded concurrent
waves (``asyncio`` + a semaphore; the per-call EPMC fetch is sync/blocking, run via
``asyncio.to_thread``). This is NOT an LLM call, so the Item-0 token limiter does
not apply.

Semantics are byte-for-byte those of the former serial walk: fetch down the ranked
pool until ``target_ft`` SUCCESSFUL full texts (or the pool is exhausted), counting
404s and backfills exactly, consuming each wave's results in ranked order, and
raising ``EpmcUnavailable`` only after >= 5 CONSECUTIVE unavailable responses
(or >= 10 consecutive records the source holds no servable full text for). The
returned paragraph list is in ranked order of the successful papers — the identical
set/order the serial loop produced for a fixed pool.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable

from backend.retrieval.epmc import EpmcUnavailable, FullTextUnrenderable
from backend.retrieval.licence import Licence, LicenceRefused, partition_by_licence
from backend.store.digest import jats_digest

#: Consecutive unservable records that stop meaning "these papers" and start
#: meaning "this source". Deliberately well above the ceiling for genuine
#: outage responses (5): a 500 here is normally a property of one record, and
#: none of fifteen ranked candidates checked against the live service returned
#: one, so an unbroken run of ten is an outage rather than bad luck.
_UNRENDERABLE_CEILING = 10


@dataclass
class FetchResult:
    paragraphs: list = field(default_factory=list)
    pmcids_retrieved: list[str] = field(default_factory=list)
    #: pmcid -> sha256 of the JATS body this run actually chunked. Hashed here, at
    #: chunk time, because this is the only point where the exact bytes the run
    #: read are in hand: the JATS cache never expires, so a later re-fetch may
    #: return a corrected or re-typeset version of the same paper. Two runs with
    #: the same corpus_hash but different digests read different text.
    body_digests: dict[str, str] = field(default_factory=dict)
    #: pmcid -> when this run read the body. The manifest needs the moment the
    #: text entered THIS run, which is not the moment the cache first stored it.
    fetched_at: dict[str, datetime] = field(default_factory=dict)
    #: pmcid -> "europepmc" or "pmc": the full-text source that served the body.
    #: Apart from the manifest's ``source``, which names the search arm.
    fulltext_sources: dict[str, str] = field(default_factory=dict)
    #: pmcid -> how many paragraphs the chunker produced from it. A paper that
    #: was retrieved and chunked into nothing is unusable evidence, and only a
    #: per-paper count distinguishes it from one that was never read.
    paragraph_counts: dict[str, int] = field(default_factory=dict)
    #: pmcid -> (kind, detail) for every paper this fetch could not deliver.
    #: The counts above say how many; this says which, which is what an operator
    #: needs in order to judge whether the missing papers mattered.
    failures: dict[str, tuple[str, str]] = field(default_factory=dict)
    fetched: int = 0
    attempted: int = 0
    ft_404: int = 0
    #: Records Europe PMC answered 500 for — no servable full text for that
    #: paper. Counted apart from the 404s so a report never calls a server-side
    #: miss an absent open-access text.
    ft_unrenderable: int = 0
    #: Papers whose body came from NCBI PMC because Europe PMC would not serve it.
    ft_pmc_fallback: int = 0
    backfilled: int = 0


async def fetch_full_texts(
    candidates: list,
    epmc: Any,
    chunker: Any,
    target_ft: int,
    *,
    progress: Callable[[str], None] | None = None,
    concurrency: int = 8,
    cancel_check: Callable[[], bool] | None = None,
) -> FetchResult:
    """Fetch up to ``target_ft`` successful full texts from the ranked ``candidates``
    (each has a ``.pmcid``), chunking each via ``chunker.chunk(pmcid, xml)``.

    Raises ``EpmcUnavailable`` on >= 5 consecutive unavailable responses.
    """
    def _log(msg: str) -> None:
        if progress:
            progress(msg)

    res = FetchResult()
    # The licence gate: refused papers never reach the network, take no walk slot
    # and add nothing to the failure counters below, so a run of them cannot end
    # the walk. They are recorded so the manifest can say why.
    candidates, refused = partition_by_licence(candidates)
    for cand, status in refused:
        lic = getattr(cand, "licence", Licence.UNKNOWN)
        res.failures[getattr(cand, "pmcid", "") or ""] = (
            status, f"Licence {getattr(lic, 'value', lic)} is not on the full-text allow list.")
    if refused:
        _log(f"  {len(refused)} candidate(s) skipped: licence not on the full-text allow list.")
    register = getattr(epmc, "register_licences", None)
    if register is not None:
        register(candidates)
    sem = asyncio.Semaphore(max(1, concurrency))
    consecutive_unavailable = 0
    consecutive_unrenderable = 0

    async def _fetch_one(pmcid: str):
        async with sem:
            try:
                return pmcid, await asyncio.to_thread(epmc.fetch_fulltext_xml, pmcid), None
            except (EpmcUnavailable, FullTextUnrenderable) as exc:
                return pmcid, None, exc
            except Exception as exc:  # noqa: BLE001 — one paper must not end the run
                # Anything else this paper's fetch raises is its own failure: it
                # is reported, counted against the consecutive-failure ceiling
                # like any other unavailable response, and the walk moves on to
                # the next ranked paper. Before this, a single unexpected error
                # propagated out of the wave's gather() and killed the job.
                return pmcid, None, exc

    idx = 0
    bail: EpmcUnavailable | None = None
    while res.fetched < target_ft and idx < len(candidates) and bail is None:
        # Cooperative cancellation: finish the wave in flight, start no new one.
        if cancel_check is not None and cancel_check():
            if progress:
                progress('⛔ Full-text retrieval stopped at the user\'s request.')
            break
        wave = candidates[idx:idx + max(1, concurrency)]
        idx += len(wave)
        results = await asyncio.gather(*[_fetch_one(a.pmcid) for a in wave])
        for pmcid, xml_text, exc in results:  # ranked order within the wave
            if res.fetched >= target_ft:
                break
            if isinstance(exc, LicenceRefused):
                # Refused after the gate (the JATS stated a different licence): same
                # treatment as a paper refused before it, so no counter moves.
                res.failures[pmcid] = (exc.status, str(exc))
                _log(f"  \u26a0 {exc}")
                continue
            res.attempted += 1
            if isinstance(exc, FullTextUnrenderable):
                # Handled as a 404 is: this paper has no full text to read, so
                # the next ranked paper takes its slot. One such record is not
                # evidence that the source is down, so it does not advance the
                # outage count — but an unbroken run of them is, and that is
                # caught by the ceiling below.
                consecutive_unavailable = 0
                consecutive_unrenderable += 1
                res.ft_unrenderable += 1
                res.failures[pmcid] = ("unrenderable", str(exc))
                _log(
                    f"  \u26a0 no servable full text for {pmcid} (full-text source server "
                    "error) \u2014 pulling next ranked paper."
                )
                if consecutive_unrenderable >= _UNRENDERABLE_CEILING:
                    bail = EpmcUnavailable(
                        f"The full-text source returned a server error for "
                        f"{consecutive_unrenderable} consecutive full texts \u2014 "
                        "treating the source as temporarily unavailable."
                    )
                    break
                continue
            if exc is not None:
                consecutive_unavailable += 1
                # The class only: an exception's text can carry part of a body.
                res.failures[pmcid] = ("upstream_error", exc.__class__.__name__)
                _log(f"  \u26a0 full-text fetch failed for {pmcid} ({exc.__class__.__name__}).")
                if consecutive_unavailable >= 5:
                    bail = exc
                    break
                continue
            consecutive_unavailable = 0
            consecutive_unrenderable = 0
            if xml_text:
                _chunks = chunker.chunk(pmcid, xml_text)
                res.paragraphs.extend(_chunks)
                res.pmcids_retrieved.append(pmcid)
                res.body_digests[pmcid] = jats_digest(xml_text)
                res.paragraph_counts[pmcid] = len(_chunks)
                res.fetched_at[pmcid] = datetime.now(timezone.utc)
                src = getattr(epmc, "fulltext_sources", {}).get(pmcid, "europepmc")
                res.fulltext_sources[pmcid] = src
                res.ft_pmc_fallback += src == "pmc"
                res.fetched += 1
                if res.attempted > target_ft:
                    res.backfilled += 1  # this success replaced an earlier 404 miss
                if res.fetched % 5 == 0:
                    _log(f"  Fetched {res.fetched}/{target_ft} full texts\u2026")
            else:
                res.ft_404 += 1
                res.failures[pmcid] = ("no_fulltext", "The full-text source has no open-access full text (HTTP 404).")
                _log(f"  \u26a0 full text unavailable (404) for {pmcid} \u2014 pulling next ranked paper.")
    if bail is not None:
        raise bail
    return res


# ── Budget reservation and the corpus manifest ───────────────────────────────

#: Share of the full-text budget reserved for the per-axis passes, and for the
#: date-relaxed biological-plausibility pass. Appending a secondary pass behind
#: the main pool is the same as not running it: the fetch walks from rank 0 and
#: stops at ``target_ft`` successes, so a source merged at index 150 is never
#: fetched, chunked or grounded while the log says the pass ran.
AXIS_RESERVE_FRACTION = 0.25
BP_RELAXED_RESERVE_FRACTION = 0.20
#: The counter-intent pass: genuine counters are rare, so a small share.
COUNTER_RESERVE_FRACTION = 0.15


def counter_slots(target_ft: int) -> int:
    """Full-text slots the counter pass may take, out of the MAX_FULL_TEXT budget."""
    return max(1, int(target_ft * COUNTER_RESERVE_FRACTION))


def reserve_secondary_slots(
    main_candidates: list,
    axis_candidates: list,
    bp_candidates: list,
    target_ft: int,
    *,
    progress: Callable[[str], None] | None = None,
    counter_candidates: list | None = None,
) -> tuple[list, dict[str, str]]:
    """Order the candidate pool so every search arm reaches the fetch.

    Returns ``(ordered_candidates, sources)``: the pool in fetch order, and the
    pmcid -> search-arm tag that the corpus manifest records, so a paper read
    because its axis pass was protected is distinguishable from one the main
    query would have found anyway.

    The reserved heads are taken from the head of each pass's OWN ranked list
    and interleaved ahead of the main tail, so the main pass keeps the first
    ``target_ft - len(reserved)`` slots and loses only its tail.
    """
    from backend.retrieval.spec import (
        SOURCE_AXIS, SOURCE_BP_RELAXED, SOURCE_COUNTER, SOURCE_MAIN,
    )

    sources: dict[str, str] = {}
    for pool, tag in ((main_candidates, SOURCE_MAIN),
                      (axis_candidates, SOURCE_AXIS),
                      (bp_candidates, SOURCE_BP_RELAXED),
                      (counter_candidates, SOURCE_COUNTER)):
        for cand in pool or []:
            pmcid = getattr(cand, "pmcid", None)
            if pmcid:
                sources.setdefault(pmcid, tag)

    reserved: list[tuple[str, list, int]] = []
    if axis_candidates:
        reserved.append(("per-axis", axis_candidates,
                         max(1, int(target_ft * AXIS_RESERVE_FRACTION))))
    if bp_candidates:
        reserved.append(("date-relaxed plausibility", bp_candidates,
                         max(1, int(target_ft * BP_RELAXED_RESERVE_FRACTION))))
    if counter_candidates:
        reserved.append(("counter-intent", counter_candidates,
                         counter_slots(target_ft)))
    if not reserved:
        return list(main_candidates), sources

    front: list = []
    back: list = []
    for name, pool, share in reserved:
        front.extend(pool[:share])
        back.extend(pool[share:])
        if progress:
            progress(
                f"  Reserved up to {share} of {target_ft} full-text slot(s) for the "
                f"{name} pass."
            )
    head = max(0, target_ft - len(front))
    ordered = (list(main_candidates[:head]) + front
               + list(main_candidates[head:]) + back)
    return ordered, sources


#: fetch-failure kind (``FetchResult.failures``) -> manifest fulltext_status.
_FAILURE_STATUS = {
    "not_open_licence": "not_open_licence",
    "licence_unknown": "licence_unknown",
    "no_fulltext": "no_fulltext",
    "unrenderable": "unrenderable",
    "upstream_error": "upstream_error",
}


def build_manifest_rows(
    candidates: list,
    result: FetchResult,
    sources: dict[str, str] | None = None,
) -> list[dict]:
    """One manifest row per candidate, in fetch order (R-05).

    Every row carries a ``fulltext_status``: a candidate the walk never reached
    is ``not_attempted``, which is the state a count of 404s cannot express and
    the one a reader most needs in order to tell a corpus bounded by the cap
    from a corpus bounded by what Europe PMC could serve.
    """
    tags = sources or {}
    retrieved = set(result.pmcids_retrieved)
    rows: list[dict] = []
    for rank, cand in enumerate(candidates):
        pmcid = getattr(cand, "pmcid", None) or ""
        if pmcid in retrieved:
            status = "retrieved"
        elif pmcid in (result.failures or {}):
            status = _FAILURE_STATUS.get(result.failures[pmcid][0], "upstream_error")
        else:
            status = "not_attempted"
        rows.append({
            "rank": rank,
            "source": tags.get(pmcid, "epmc-search"),
            "pmcid": pmcid or None,
            "pmid": getattr(cand, "pmid", None) or None,
            "doi": getattr(cand, "doi", None) or None,
            "licence": getattr(getattr(cand, "licence", None), "value", None),
            "licence_url": getattr(cand, "licence_url", None),
            "licence_source": getattr(cand, "licence_source", None),
            "fulltext_status": status,
            "fetched_at": result.fetched_at.get(pmcid),
            "jats_sha256": result.body_digests.get(pmcid),
            "fulltext_source": result.fulltext_sources.get(pmcid),
            "paragraph_count": result.paragraph_counts.get(pmcid),
        })
    return rows
