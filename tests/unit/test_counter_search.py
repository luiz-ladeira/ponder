"""The counter-intent Europe PMC pass: queries, corpus labelling, caps, the record."""
from __future__ import annotations

import asyncio
import inspect
from types import SimpleNamespace

from backend.retrieval.counter_search import (
    NEGATION_CLAUSES, build_counter_query, count_counter_findings, counter_pass_finding,
)
from backend.retrieval.licence import Licence
from backend.retrieval.fulltext import (
    build_manifest_rows, counter_slots, fetch_full_texts, reserve_secondary_slots,
)


class _Art:
    def __init__(self, pmcid):
        self.pmcid = pmcid
        self.pmid = None
        self.doi = None
        self.licence = Licence.CC_BY
        self.licence_url = None


class _Epmc:
    def fetch_fulltext_xml(self, pmcid):
        return f"<xml>{pmcid}</xml>"


class _Chunker:
    def chunk(self, pmcid, xml):
        return [f"{pmcid}-p1"]


def test_the_query_ands_both_events_with_negation_wording():
    q = build_counter_query("Increase, Oxidative stress", "Decrease: cell viability")
    assert "Oxidative stress" in q and "cell viability" in q
    assert "," not in q.split(")) AND")[0] and ":" not in q
    for clause in NEGATION_CLAUSES:
        assert clause in q
    for phrase in ("no effect", "failed to", "unchanged", "not altered", "did not",
                   "knockout", "no significant"):
        assert phrase in q


def test_no_query_without_two_event_names():
    assert build_counter_query("", "Cell death") is None
    assert build_counter_query("Oxidative stress", "  ") is None


def test_counter_papers_enter_the_corpus_labelled_and_are_read():
    main = [_Art(f"PMC{i}") for i in range(80)]
    counter = [_Art(f"CT{i}") for i in range(3)]
    candidates, sources = reserve_secondary_slots(main, [], [], 60, counter_candidates=counter)
    assert len(candidates) == 83
    assert {sources[a.pmcid] for a in counter} == {"epmc-counter"}
    res = asyncio.run(fetch_full_texts(candidates, _Epmc(), _Chunker(), 60))
    rows = build_manifest_rows(candidates, res, sources)
    read = {r["pmcid"] for r in rows if r["fulltext_status"] == "retrieved"}
    assert {"CT0", "CT1", "CT2"} <= read
    assert all(r["source"] == "epmc-counter" for r in rows if r["pmcid"].startswith("CT"))


def test_the_pass_never_exceeds_its_share_of_the_full_text_cap():
    counter = [_Art(f"CT{i}") for i in range(40)]
    main = [_Art(f"PMC{i}") for i in range(80)]
    candidates, _ = reserve_secondary_slots(main, [], [], 60, counter_candidates=counter[:counter_slots(60)])
    res = asyncio.run(fetch_full_texts(candidates, _Epmc(), _Chunker(), 60))
    assert res.fetched == 60
    assert sum(1 for p in res.pmcids_retrieved if p.startswith("CT")) == counter_slots(60) == 9


def test_without_a_counter_pass_the_ordering_is_unchanged():
    main = [_Art(f"PMC{i}") for i in range(10)]
    candidates, sources = reserve_secondary_slots(main, [], [], 5)
    assert candidates == main and set(sources.values()) == {"epmc-search"}


def _stmt(pmcid, counter):
    return SimpleNamespace(counter=counter, span=SimpleNamespace(pmcid=pmcid))


def test_a_contradiction_only_in_a_new_paper_is_counted_with_the_pass():
    from backend.models.evaluation import GroundedStatement  # noqa: F401  (model unchanged)
    stmts = [_stmt("PMC1", True), _stmt("CT0", True), _stmt("CT0", False)]
    assert count_counter_findings(stmts, {"CT0"}) == 1


def test_an_empty_pass_reads_as_searched_and_found_none():
    assert "returned no further" in counter_pass_finding(0, 0)
    assert "none yielded" in counter_pass_finding(3, 0)
    assert "2 verified contradiction" in counter_pass_finding(3, 2)


def test_stance_rules_still_govern_what_a_new_paper_may_contradict():
    """The pass adds papers only; admission stays with the existing stance rules and
    the recheck, which the extraction prompts carry."""
    from backend.assessment import assessor
    assert "counter_reason" in inspect.getsource(assessor)
