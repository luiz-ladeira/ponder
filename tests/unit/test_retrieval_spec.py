"""
R-05: the resolved retrieval spec and the corpus manifest.

A stored ``date_window_years`` could not identify a search — the clause it
produced depended on the day it ran — and only the main pass reported anything
at all, so the axis and plausibility corpora were unaccounted for. One
``RetrievalSpec`` per issued arm records the query as sent, the filters inside
it and the ceilings that bounded it; ``corpus_manifest`` records one row per
candidate, with where its full text got to.

Also covers the second half of R-08: the CLI orchestrator stamps a run
fingerprint and writes a manifest, which the API path has done for some time and
this path did not.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path

from backend.retrieval.licence import Licence

import pytest

from backend.models import (
    EvaluationRecord, KERDetailLevel, KERStructure, KeyEventStructure,
)
from backend.models.evaluation import RetrievalSpec
from backend.retrieval.fulltext import FetchResult, build_manifest_rows
from backend.retrieval.spec import SOURCE_BP_RELAXED, SOURCE_MAIN, axis_source, spec_from_resolved
from backend.store.db import CausalityStore


def _record() -> EvaluationRecord:
    return EvaluationRecord(
        id=str(uuid.uuid4()), ker_id="1", version=1, aop_wiki_snapshot_version="x",
        ker_structure=KERStructure(id="k", upstream_ke_id="u", downstream_ke_id="d",
                                   detail_level=KERDetailLevel.HYPOTHETICAL),
        upstream_ke=KeyEventStructure(id="u", title="U", short_name="U", description=""),
        downstream_ke=KeyEventStructure(id="d", title="D", short_name="D", description=""),
    )


class _Art:
    def __init__(self, pmcid, pmid="", doi=None):
        self.pmcid, self.pmid, self.doi = pmcid, pmid, doi
        self.title, self.authors, self.journal, self.year = "T", [], "J", "2020"
        self.abstract, self.pub_types = "", []
        self.licence, self.licence_url, self.licence_source = Licence.CC_BY, None, "search_result"

    def apa7_citation(self):
        return "A (2020). T. J."


# ── the issued query, recorded as issued ─────────────────────────────────────

#: A recorded Europe PMC exchange: the settings a run was configured with, and
#: the response the service gave. Two runs against this fixture must produce the
#: same spec hash whatever day they run on.
_FIXTURE_SETTINGS = {
    "query": "AhR activation AND hepatic steatosis",
    "max_results": 150,
    "article_types": ["Journal Article"],
    "date_range": (2011, 2026),
}
_FIXTURE_RESPONSE = {
    "hitCount": 412,
    "resultList": {"result": [
        {"pmcid": "PMC1", "pmid": "1", "title": "T1", "pubYear": "2020"},
        {"pmcid": "PMC2", "pmid": "2", "title": "T2", "pubYear": "2021"},
    ]},
    "nextCursorMark": None,
}


def _issue_search(monkeypatch, **overrides):
    """Run search_articles against the recorded fixture; return (resolved, hits)."""
    import backend.retrieval.epmc as epmc

    settings = {**_FIXTURE_SETTINGS, **overrides}
    sent: dict = {}

    class _Resp:
        status_code = 200
        def raise_for_status(self): pass
        def json(self): return _FIXTURE_RESPONSE

    class _Client:
        def __init__(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def get(self, url, params=None, **k):
            sent.update(params or {})
            return _Resp()

    monkeypatch.setattr(epmc.httpx, "Client", _Client)
    resolved: dict = {}
    articles, _terms, hits = epmc.search_articles(
        settings["query"], max_results=settings["max_results"],
        article_types=settings["article_types"], date_range=settings["date_range"],
        resolved=resolved,
    )
    assert [a.pmcid for a in articles] == ["PMC1", "PMC2"]
    return resolved, hits, sent


def test_issued_query_round_trips_onto_the_record(monkeypatch):
    resolved, hits, sent = _issue_search(monkeypatch)
    record = _record()
    record.retrieval_specs.append(
        spec_from_resolved(resolved, source=SOURCE_MAIN, epmc_total_hit_count=hits))

    spec = record.retrieval_specs[0]
    assert spec.issued_query == sent["query"], "the spec is not what was sent"
    assert "FIRST_PDATE:[2011 TO 2026]" in spec.issued_query
    assert spec.date_filter_absolute == "FIRST_PDATE:[2011 TO 2026]"
    assert spec.oa_filter and "OPEN_ACCESS:Y" in spec.oa_filter
    assert spec.article_types == ["Journal Article"]
    assert spec.max_results == 150
    assert spec.page_size == 25
    assert spec.epmc_total_hit_count == 412
    assert spec.source == SOURCE_MAIN
    assert spec.spec_sha256 and len(spec.spec_sha256) == 64

    # And it survives a serialisation round trip of the record.
    reloaded = EvaluationRecord.model_validate_json(record.model_dump_json())
    assert reloaded.retrieval_specs[0].issued_query == spec.issued_query
    assert reloaded.retrieval_specs[0].spec_sha256 == spec.spec_sha256


def test_spec_sha_is_identical_across_two_runs_of_identical_settings(monkeypatch):
    """Two runs, different wall-clock and different hit counts, same hash."""
    first, _hits, _sent = _issue_search(monkeypatch)
    spec_a = spec_from_resolved(
        first, source=SOURCE_MAIN, epmc_total_hit_count=412,
        retrieved_at=datetime(2026, 3, 1, tzinfo=timezone.utc))
    second, _hits2, _sent2 = _issue_search(monkeypatch)
    spec_b = spec_from_resolved(
        second, source=SOURCE_MAIN, epmc_total_hit_count=99,
        retrieved_at=datetime(2027, 11, 4, tzinfo=timezone.utc))
    assert spec_a.spec_sha256 == spec_b.spec_sha256
    # The excluded fields really are excluded, not merely equal by luck.
    assert spec_a.retrieved_at != spec_b.retrieved_at
    assert spec_a.epmc_total_hit_count != spec_b.epmc_total_hit_count


@pytest.mark.parametrize("overrides", [
    {"date_range": (2016, 2026)},                      # narrower window
    {"article_types": ["Review"]},                     # different type filter
    {"max_results": 60},                               # different ceiling
])
def test_spec_sha_changes_when_the_search_changes(monkeypatch, overrides):
    base, _h, _s = _issue_search(monkeypatch)
    changed, _h2, _s2 = _issue_search(monkeypatch, **overrides)
    assert (spec_from_resolved(base, source=SOURCE_MAIN).spec_sha256
            != spec_from_resolved(changed, source=SOURCE_MAIN).spec_sha256)


def test_each_arm_gets_its_own_spec_and_hash(monkeypatch):
    main, _h, _s = _issue_search(monkeypatch)
    relaxed, _h2, _s2 = _issue_search(monkeypatch, date_range=None)
    specs = [
        spec_from_resolved(main, source=SOURCE_MAIN),
        spec_from_resolved(relaxed, source=SOURCE_BP_RELAXED),
        spec_from_resolved(main, source=axis_source("taxonomic_applicability")),
    ]
    assert len({s.spec_sha256 for s in specs}) == 3
    assert specs[1].date_filter_absolute is None
    assert specs[2].source == "epmc-axis:taxonomic_applicability"


def test_sha_is_stable_against_article_type_ordering():
    """Two runs that asked for the same types in a different order are one search."""
    a = RetrievalSpec(issued_query="q", article_types=["Review", "Journal Article"])
    b = RetrievalSpec(issued_query="q", article_types=["Journal Article", "Review"])
    assert a.compute_sha256() == b.compute_sha256()


# ── corpus manifest ──────────────────────────────────────────────────────────

def _fetch_result(retrieved, failures=None) -> FetchResult:
    res = FetchResult()
    for pmcid in retrieved:
        res.pmcids_retrieved.append(pmcid)
        res.body_digests[pmcid] = "f" * 64
        res.paragraph_counts[pmcid] = 12
        res.fetched_at[pmcid] = datetime(2026, 5, 1, tzinfo=timezone.utc)
        res.fetched += 1
    res.failures.update(failures or {})
    return res


def test_one_manifest_row_per_candidate_each_with_a_status(tmp_path: Path):
    candidates = [_Art(f"PMC{i}", pmid=str(i), doi=f"10.1/{i}") for i in range(6)]
    result = _fetch_result(
        ["PMC0", "PMC1"],
        failures={"PMC2": ("no_fulltext", "404"),
                  "PMC3": ("unrenderable", "500"),
                  "PMC4": ("upstream_error", "timeout")},
    )
    rows = build_manifest_rows(candidates, result,
                               {"PMC1": SOURCE_BP_RELAXED})

    assert len(rows) == len(candidates)
    assert [r["rank"] for r in rows] == list(range(6))
    assert all(r["fulltext_status"] for r in rows), "a row with no status says nothing"
    assert [r["fulltext_status"] for r in rows] == [
        "retrieved", "retrieved", "no_fulltext", "unrenderable", "upstream_error",
        # PMC5 was queued and never reached: not a failure, and not a success.
        "not_attempted",
    ]
    assert rows[0]["jats_sha256"] == "f" * 64 and rows[0]["paragraph_count"] == 12
    assert rows[5]["jats_sha256"] is None
    assert rows[1]["source"] == SOURCE_BP_RELAXED
    assert rows[0]["source"] == SOURCE_MAIN
    assert rows[2]["pmid"] == "2" and rows[2]["doi"] == "10.1/2"

    store = CausalityStore(str(tmp_path / "manifest.duckdb"))
    try:
        assert store.save_corpus_manifest("E1", rows) == 6
        stored = store.get_corpus_manifest("E1")
        assert len(stored) == 6
        assert all(r["fulltext_status"] for r in stored)
        assert [r["rank"] for r in stored] == list(range(6))
        # Re-saving replaces rather than duplicating: one corpus per evaluation.
        store.save_corpus_manifest("E1", rows[:2])
        assert len(store.get_corpus_manifest("E1")) == 2
    finally:
        store.close()


# ── the rendered Evidence Collection Strategy topic ──────────────────────────

def test_strategy_topic_renders_the_verbatim_issued_query(monkeypatch):
    from backend.assessment.topic_engine import _evidence_strategy_topic

    resolved, hits, sent = _issue_search(monkeypatch)
    record = _record()
    record.topic_queries = {"search": _FIXTURE_SETTINGS["query"]}
    record.retrieval_specs.append(
        spec_from_resolved(resolved, source=SOURCE_MAIN, epmc_total_hit_count=hits))

    narrative = _evidence_strategy_topic(record, None).narrative
    assert sent["query"] in narrative, "the query as issued is not in the topic"
    assert SOURCE_MAIN in narrative


# ── R-08: the CLI entry point stamps the fingerprint too ─────────────────────

def test_orchestrator_path_carries_a_complete_fingerprint(tmp_path: Path, monkeypatch):
    """A record produced through run_ker_assessment has a fingerprint and a manifest."""
    import backend.agent.orchestrator as orch
    import backend.synthesis.xml_builder as xml_builder

    ker = KERStructure(id="KER:1", upstream_ke_id="u", downstream_ke_id="d",
                       detail_level=KERDetailLevel.HYPOTHETICAL,
                       aop_wiki_snapshot_version="snapshot-test")
    up = KeyEventStructure(id="u", title="Upstream", short_name="U", description="",
                           aop_wiki_snapshot_version="snapshot-test")
    dn = KeyEventStructure(id="d", title="Downstream", short_name="D", description="",
                           aop_wiki_snapshot_version="snapshot-test")
    monkeypatch.setattr(orch, "fetch_ker", lambda ker_id, snap=None: ker)
    monkeypatch.setattr(orch, "fetch_ke", lambda ke_id, snap=None: up if ke_id == "u" else dn)

    def _fake_search(query, store=None, max_results=50, date_window_years=None,
                     article_types=None, resolved=None, *, date_range=None):
        if resolved is not None:
            resolved.update({
                "issued_query": f"({query}) AND OPEN_ACCESS:Y",
                "oa_filter": "OPEN_ACCESS:Y",
                "date_filter_absolute": (
                    f"FIRST_PDATE:[{date_range[0]} TO {date_range[1]}]" if date_range else None),
                "page_size": 25, "max_results": max_results,
                "article_types": article_types,
                "mesh_expand": False, "mesh_terms_resolved": [],
            })
        return [_Art("PMC1", pmid="11"), _Art("PMC2", pmid="22")], [query], 31

    class _FakeEpmc:
        def __init__(self, store=None, cache=None): pass
        def register_licences(self, articles): pass
        def fetch_fulltext_xml(self, pmcid, **kw):
            return "<article><body><sec><p>Body text.</p></sec></body></article>" \
                if pmcid == "PMC1" else None

    class _FakeChunker:
        def chunk(self, pmcid, xml):
            return [f"{pmcid}::p1", f"{pmcid}::p2"]

    class _FakeAssessor:
        # ``assess`` takes ``cancel_check`` because the real assessor does, and
        # because the orchestrator now threads one through to it: an assessment
        # started inside an AOP has to stop when the user presses stop.
        seen: dict = {}

        def __init__(self, **kw): pass
        def assess(self, record, progress_cb=None, cancel_check=None):
            _FakeAssessor.seen["cancel_check"] = cancel_check
            return record

        def match_claims(self, store, evaluation_id, progress_cb=None):
            return {}

    monkeypatch.setattr(orch, "search_articles", _fake_search)
    monkeypatch.setattr(orch, "EpmcClient", _FakeEpmc)
    monkeypatch.setattr(orch, "JatsChunker", _FakeChunker)
    monkeypatch.setattr(orch, "KERAssessor", _FakeAssessor)
    monkeypatch.setattr(orch, "PassageStore", lambda paragraphs: object())
    monkeypatch.setattr(orch, "render_report", lambda record: "# report")
    monkeypatch.setattr(xml_builder, "export_to_file", lambda record, path: [])

    record = orch.run_ker_assessment(
        "KER:1", force_new=True,
        db_path=str(tmp_path / "cli.duckdb"),
        snapshot_path=str(tmp_path / "absent-snapshot.xml"),
        output_dir=tmp_path / "out",
        max_articles=5,
    )
    # The CLI path passes no job, so nothing is polled and the behaviour is
    # exactly what it was before cancellation existed.
    assert _FakeAssessor.seen["cancel_check"] is None

    fp = record.run_fingerprint
    assert fp is not None, "the CLI path stored no fingerprint"
    assert set(fp.models) >= {"extraction", "verdict"}
    assert all(fp.models[role] for role in ("extraction", "verdict"))
    assert fp.llm_provider and fp.code_version
    assert fp.caps and fp.aopwiki_snapshot == "snapshot-test"
    assert fp.corpus_hash, "the corpus this run read is not pinned"

    # The retrieval spec and the manifest are written on this path too.
    assert len(record.retrieval_specs) == 1
    assert record.retrieval_specs[0].issued_query.startswith("(Upstream Downstream)")
    assert record.retrieval_specs[0].spec_sha256
    assert record.corpus_digest.keys() == {"PMC1"}

    store = CausalityStore(str(tmp_path / "cli.duckdb"))
    try:
        rows = store.get_corpus_manifest(record.id)
    finally:
        store.close()
    assert len(rows) == 2
    assert {r["pmcid"]: r["fulltext_status"] for r in rows} == {
        "PMC1": "retrieved", "PMC2": "no_fulltext"}
    assert all(r["source"] == SOURCE_MAIN for r in rows)
    assert [r["paragraph_count"] for r in rows if r["pmcid"] == "PMC1"] == [2]
