"""Parallel full-text fetch (Item 1): equivalence with the serial walk + backfill + bail."""

from __future__ import annotations

import asyncio

import pytest

from backend.retrieval.epmc import EpmcUnavailable, FullTextUnrenderable
from backend.retrieval.fulltext import fetch_full_texts
from backend.retrieval.licence import Licence


class _Art:
    licence = Licence.CC_BY

    def __init__(self, pmcid): self.pmcid = pmcid


class _FakeEpmc:
    """fetch_map: pmcid -> xml string (success) | None (404) | "RAISE"
    (EpmcUnavailable) | "500" (FullTextUnrenderable) | "BOOM" (anything else)."""
    def __init__(self, fetch_map): self.fetch_map = fetch_map
    def fetch_fulltext_xml(self, pmcid):
        v = self.fetch_map[pmcid]
        if v == "RAISE":
            raise EpmcUnavailable("down")
        if v == "500":
            raise FullTextUnrenderable(f"no servable full text for {pmcid} (HTTP 500).")
        if v == "BOOM":
            raise ValueError("unexpected failure inside this paper's fetch")
        return v


class _FakeChunker:
    def chunk(self, pmcid, xml):
        return [f"{pmcid}::p1", f"{pmcid}::p2"]


def _serial_reference(candidates, fetch_map, target_ft):
    """Byte-for-byte the former serial Step-2 semantics, as a test oracle."""
    paras, pmcids = [], []
    fetched = attempted = ft_404 = backfilled = 0
    consec = 0
    for a in candidates:
        if fetched >= target_ft:
            break
        attempted += 1
        v = fetch_map[a.pmcid]
        if v == "RAISE":
            consec += 1
            if consec >= 5:
                raise EpmcUnavailable("down")
            continue
        consec = 0
        if v is not None:
            paras += [f"{a.pmcid}::p1", f"{a.pmcid}::p2"]
            pmcids.append(a.pmcid)
            fetched += 1
            if attempted > target_ft:
                backfilled += 1
        else:
            ft_404 += 1
    return paras, pmcids, fetched, attempted, ft_404, backfilled


def _run(candidates, fetch_map, target_ft, concurrency=8):
    res = asyncio.run(fetch_full_texts(
        candidates, _FakeEpmc(fetch_map), _FakeChunker(), target_ft, concurrency=concurrency))
    return (res.paragraphs, res.pmcids_retrieved, res.fetched, res.attempted, res.ft_404, res.backfilled)


def test_parallel_matches_serial_clean_pool():
    cands = [_Art(f"PMC{i}") for i in range(20)]
    fmap = {f"PMC{i}": f"<xml{i}>" for i in range(20)}
    for conc in (1, 3, 8):
        assert _run(cands, fmap, 10, conc) == _serial_reference(cands, fmap, 10)


def test_parallel_matches_serial_with_404_backfill():
    cands = [_Art(f"PMC{i}") for i in range(20)]
    fmap = {}
    for i in range(20):
        fmap[f"PMC{i}"] = None if i in (1, 3, 4, 9) else f"<xml{i}>"   # scattered 404s
    for conc in (1, 4, 8):
        got = _run(cands, fmap, 10, conc)
        assert got == _serial_reference(cands, fmap, 10)
    # exactly 10 successes indexed despite the 404s, with backfills counted
    got = _run(cands, fmap, 10, 8)
    assert got[2] == 10 and got[4] == 4 and got[5] > 0


def test_bails_on_five_consecutive_unavailable():
    cands = [_Art(f"PMC{i}") for i in range(10)]
    fmap = {f"PMC{i}": ("RAISE" if i < 5 else f"<xml{i}>") for i in range(10)}
    with pytest.raises(EpmcUnavailable):
        _run(cands, fmap, 5, 8)


def test_non_consecutive_unavailable_does_not_bail():
    cands = [_Art(f"PMC{i}") for i in range(12)]
    # unavailable at 0,2,4,6 (never 5 in a row) interleaved with successes
    fmap = {f"PMC{i}": ("RAISE" if i in (0, 2, 4, 6) else f"<xml{i}>") for i in range(12)}
    for conc in (1, 4, 8):
        assert _run(cands, fmap, 5, conc) == _serial_reference(cands, fmap, 5)


# ── A paper the source cannot serve must not end the run ──────────────────────
# Europe PMC answers 500, not 404, for a record it holds no servable full text
# for. That response used to escape the wave's gather() and fail the whole
# evaluation job; it is now a per-paper miss, backfilled like a 404.

def test_unrenderable_record_is_skipped_and_backfilled():
    cands = [_Art(f"PMC{i}") for i in range(20)]
    fmap = {f"PMC{i}": ("500" if i in (2, 7) else f"<xml{i}>") for i in range(20)}
    res = asyncio.run(fetch_full_texts(
        cands, _FakeEpmc(fmap), _FakeChunker(), 10, concurrency=8))
    assert res.fetched == 10                       # the target is still reached
    assert res.ft_unrenderable == 2                # counted apart from the 404s
    assert res.ft_404 == 0
    assert res.backfilled == 2                     # two later papers took the slots
    assert "PMC2" not in res.pmcids_retrieved and "PMC7" not in res.pmcids_retrieved


def test_unexpected_error_in_one_fetch_does_not_end_the_run():
    cands = [_Art(f"PMC{i}") for i in range(20)]
    fmap = {f"PMC{i}": ("BOOM" if i == 3 else f"<xml{i}>") for i in range(20)}
    res = asyncio.run(fetch_full_texts(
        cands, _FakeEpmc(fmap), _FakeChunker(), 10, concurrency=8))
    assert res.fetched == 10
    assert "PMC3" not in res.pmcids_retrieved


def test_unrenderable_records_do_not_trip_the_outage_ceiling_below_ten():
    # Nine in a row is still "these papers"; the run completes.
    cands = [_Art(f"PMC{i}") for i in range(25)]
    fmap = {f"PMC{i}": ("500" if i < 9 else f"<xml{i}>") for i in range(25)}
    res = asyncio.run(fetch_full_texts(
        cands, _FakeEpmc(fmap), _FakeChunker(), 5, concurrency=8))
    assert res.fetched == 5 and res.ft_unrenderable == 9


def test_ten_consecutive_unrenderable_is_reported_as_an_outage():
    cands = [_Art(f"PMC{i}") for i in range(30)]
    fmap = {f"PMC{i}": "500" for i in range(30)}
    with pytest.raises(EpmcUnavailable):
        asyncio.run(fetch_full_texts(
            cands, _FakeEpmc(fmap), _FakeChunker(), 5, concurrency=8))


# ── R-13: the secondary passes keep a protected share of the budget ──────────
#
# Appending a pass behind the main pool is the same as not running it: the walk
# starts at rank 0 and stops at target_ft successes, so a date-relaxed
# biological-plausibility source merged at index 150 was never fetched, chunked
# or grounded while the log said the pass had run.

def _ordered(main, axis, bp, target_ft, progress=None):
    from backend.retrieval.fulltext import reserve_secondary_slots
    return reserve_secondary_slots(main, axis, bp, target_ft, progress=progress)


def test_bp_relaxed_sources_are_fetched_and_tagged_in_the_manifest():
    """150 main + 10 BP-relaxed, target_ft=60: the relaxed pass is read."""
    from backend.retrieval.fulltext import build_manifest_rows

    main = [_Art(f"PMC{i}") for i in range(150)]
    bp = [_Art(f"BP{i}") for i in range(10)]
    fmap = {a.pmcid: f"<xml>{a.pmcid}</xml>" for a in main + bp}

    candidates, sources = _ordered(main, [], bp, 60)
    assert len(candidates) == 160, "no candidate may be dropped by the reordering"

    res = asyncio.run(fetch_full_texts(
        candidates, _FakeEpmc(fmap), _FakeChunker(), 60, concurrency=8))
    assert res.fetched == 60
    fetched = set(res.pmcids_retrieved)
    bp_fetched = {p for p in fetched if p.startswith("BP")}
    assert bp_fetched, "the date-relaxed plausibility pass contributed nothing"
    # The main pass keeps the rest of the budget, minus the reserved head.
    assert len(fetched) == 60 and len(bp_fetched) == 10

    rows = build_manifest_rows(candidates, res, sources)
    assert len(rows) == 160
    by_pmcid = {r["pmcid"]: r for r in rows}
    assert all(by_pmcid[p]["source"] == "epmc-bp-relaxed" for p in bp_fetched)
    assert all(by_pmcid[p]["fulltext_status"] == "retrieved" for p in bp_fetched)
    assert by_pmcid["PMC0"]["source"] == "epmc-search"
    # Everything past the cap is recorded as queued-but-never-asked-for, not as
    # a retrieval failure.
    assert sum(1 for r in rows if r["fulltext_status"] == "not_attempted") == 100


def test_axis_and_bp_passes_both_reserve_from_their_own_ranked_heads():
    main = [_Art(f"PMC{i}") for i in range(150)]
    axis = [_Art(f"AX{i}") for i in range(40)]
    bp = [_Art(f"BP{i}") for i in range(40)]
    notes = []
    candidates, sources = _ordered(main, axis, bp, 60, progress=notes.append)

    head = candidates[:60]
    # 25% of 60 for the axis pass, 20% for the date-relaxed pass, taken from the
    # head of each pass's OWN ranked list.
    assert [a.pmcid for a in head if a.pmcid.startswith("AX")] == [f"AX{i}" for i in range(15)]
    assert [a.pmcid for a in head if a.pmcid.startswith("BP")] == [f"BP{i}" for i in range(12)]
    assert [a.pmcid for a in head if a.pmcid.startswith("PMC")] == [f"PMC{i}" for i in range(33)]
    assert len(candidates) == 230          # nothing dropped, only reordered
    assert sources["AX0"] == "epmc-axis" and sources["BP0"] == "epmc-bp-relaxed"
    assert len(notes) == 2                 # each reservation is reported


def test_no_secondary_pass_leaves_the_main_pool_untouched():
    main = [_Art(f"PMC{i}") for i in range(20)]
    candidates, sources = _ordered(main, [], [], 10)
    assert [a.pmcid for a in candidates] == [a.pmcid for a in main]
    assert set(sources.values()) == {"epmc-search"}
