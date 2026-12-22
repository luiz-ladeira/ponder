"""Europe PMC robustness tests (Step 6): persistent 503/timeout surfaces as a
user-facing EpmcUnavailable, not an uncaught RetryError."""

from __future__ import annotations

import httpx
import pytest

from backend.retrieval.licence import Licence

from backend.retrieval.epmc import (
    EpmcClient, EpmcUnavailable, _is_retryable, _parse_metadata, design_from_pubtypes,
)


def _resp(code: int) -> httpx.Response:
    return httpx.Response(code, request=httpx.Request("GET", "https://x"))


def test_503_and_timeout_are_retryable():
    assert _is_retryable(httpx.HTTPStatusError("x", request=None, response=_resp(503)))
    assert _is_retryable(httpx.ReadTimeout("t"))
    assert not _is_retryable(httpx.HTTPStatusError("x", request=None, response=_resp(400)))


def test_search_raises_epmc_unavailable_on_persistent_503(monkeypatch):
    client = EpmcClient()
    # Make the underlying retried call always raise a retryable 503.
    def _boom(*a, **k):
        raise httpx.HTTPStatusError("503", request=None, response=_resp(503))
    monkeypatch.setattr(client, "_search", lambda *a, **k: (_ for _ in ()).throw(
        __import__("tenacity").RetryError(last_attempt=None)))
    with pytest.raises(EpmcUnavailable):
        client.search("query", max_results=5)


def test_fetch_raises_epmc_unavailable_on_persistent_failure(monkeypatch):
    import tenacity
    monkeypatch.setenv("PMC_FALLBACK", "0")
    client = EpmcClient()
    client._licences["PMC1"] = Licence.CC_BY
    monkeypatch.setattr(client, "_fetch_fulltext_xml",
                        lambda *a, **k: (_ for _ in ()).throw(tenacity.RetryError(last_attempt=None)))
    with pytest.raises(EpmcUnavailable):
        client.fetch_fulltext_xml("PMC1")


def test_retry_ceiling_raised_and_jittered():
    # The decorated internal methods should use a higher attempt ceiling (8) with jitter.
    import inspect
    src = inspect.getsource(__import__("backend.retrieval.epmc", fromlist=["x"]))
    assert "stop_after_attempt(8)" in src
    assert "wait_random_exponential" in src


# ── publication-type filter construction (verified vs live Europe PMC) ───────────

def _capture_query(monkeypatch, article_types):
    """Run EpmcClient._search with a fake transport and return the built query."""
    import backend.retrieval.epmc as epmc
    cap = {}

    class _Resp:
        status_code = 200
        def raise_for_status(self): pass
        def json(self): return {"hitCount": 0, "resultList": {"result": []}, "nextCursorMark": None}

    class _Client:
        def __init__(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def get(self, url, params=None, **k):
            cap["q"] = params.get("query"); return _Resp()

    monkeypatch.setattr(epmc.httpx, "Client", _Client)
    # date_range=None: no publication-date clause at all. The engine takes an
    # already-resolved absolute window (R-06), never a relative one.
    EpmcClient().\
        _search("BASE", max_results=1, date_range=None, article_types=article_types)
    return cap["q"]


# ── R-06: the publication window is frozen at job start, not at query time ────

class _FrozenDatetime:
    """A datetime whose ``now()`` is whatever day the test says it is."""
    _today = None

    @classmethod
    def now(cls, tz=None):
        return cls._today


def _freeze(monkeypatch, year, month=6, day=15):
    import backend.retrieval.epmc as epmc
    import datetime as _std

    class _Frozen(_FrozenDatetime):
        _today = _std.datetime(year, month, day, tzinfo=_std.timezone.utc)

    monkeypatch.setattr(epmc, "datetime", _Frozen)


def _query_for(monkeypatch, date_range):
    """The query string built for an already-resolved window."""
    import backend.retrieval.epmc as epmc
    cap = {}

    class _Resp:
        status_code = 200
        def raise_for_status(self): pass
        def json(self): return {"hitCount": 0, "resultList": {"result": []},
                                "nextCursorMark": None}

    class _Client:
        def __init__(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def get(self, url, params=None, **k):
            cap["q"] = params.get("query"); return _Resp()

    monkeypatch.setattr(epmc.httpx, "Client", _Client)
    EpmcClient()._search("BASE", max_results=1, date_range=date_range)
    return cap["q"]


def test_one_resolved_spec_builds_one_query_under_two_system_dates(monkeypatch):
    """The frozen-clock pair: same spec, two system dates, identical query.

    Query construction used to read ``datetime.now()`` twice on every call, so
    the same stored settings searched different literature depending on the day
    they ran — and a replay could not reproduce the corpus it claimed.
    """
    from backend.retrieval.epmc import resolve_date_range

    _freeze(monkeypatch, 2026)
    frozen = resolve_date_range(15)              # resolved ONCE, at job start
    assert frozen == (2011, 2026)
    first = _query_for(monkeypatch, frozen)

    _freeze(monkeypatch, 2031)                   # five years later
    second = _query_for(monkeypatch, frozen)

    assert first == second
    assert "FIRST_PDATE:[2011 TO 2026]" in first
    # The clock still matters where it should: resolving the SAME window on the
    # later date gives a later range, which is why it is resolved only once.
    assert resolve_date_range(15) == (2016, 2031)


def test_relaxed_window_is_distinguishable_from_an_omitted_one(monkeypatch):
    """``date_range=None`` relaxes the window; omitting it applies the default."""
    from backend.retrieval.epmc import resolve_date_range

    _freeze(monkeypatch, 2026)
    assert resolve_date_range(None) is None
    assert "FIRST_PDATE" not in _query_for(monkeypatch, None)
    assert "FIRST_PDATE:[2011 TO 2026]" in _query_for(
        monkeypatch, resolve_date_range(15))


def test_query_construction_never_reads_the_clock():
    """No clock read below the job boundary — checked in the source itself."""
    import inspect

    from backend.retrieval.epmc import EpmcClient, resolve_date_range

    src = inspect.getsource(EpmcClient._search)
    assert "now(" not in src and "today(" not in src
    # The one place that does read it is the resolver, called once per job.
    assert "now(" in inspect.getsource(resolve_date_range)


def test_research_only_uses_research_article_and_excludes_reviews(monkeypatch):
    q = _capture_query(monkeypatch, ["Journal Article"])
    assert 'PUB_TYPE:"research-article"' in q
    assert 'NOT (PUB_TYPE:"Review"' in q          # reviews explicitly excluded
    assert "NOT SRC:PPR" in q                       # preprints excluded


def test_research_only_also_drops_untagged_reviews_by_title(monkeypatch):
    """Europe PMC tags some reviews only as research-article (about 2-3% of a
    research-only list); the title terms and 'Evidence Synthesis' catch them in
    the query itself, so the result count is still filled to the cap."""
    q = _capture_query(monkeypatch, ["Journal Article"])
    assert 'PUB_TYPE:"Evidence Synthesis"' in q
    assert 'NOT (TITLE:"review" OR TITLE:"overview" OR TITLE:"meta-analysis")' in q
    assert "perspective" not in q          # measured: removes research articles too


def test_review_option_includes_reviews_and_no_exclusion(monkeypatch):
    q = _capture_query(monkeypatch, ["Review"])
    assert 'PUB_TYPE:"Review"' in q
    assert "NOT (PUB_TYPE:" not in q                # reviews NOT excluded when requested
    assert "TITLE:" not in q


def test_preprint_option_drops_not_src_ppr(monkeypatch):
    q = _capture_query(monkeypatch, ["Preprint"])
    assert "SRC:PPR" in q
    assert "NOT SRC:PPR" not in q                   # the core bug fix


def test_book_option_maps_to_book_sources(monkeypatch):
    q = _capture_query(monkeypatch, ["Book Chapter"])
    assert "SRC:CBA" in q and 'PUB_TYPE:"Book"' in q


def test_research_plus_review_keeps_both_no_exclusion(monkeypatch):
    q = _capture_query(monkeypatch, ["Journal Article", "Review"])
    assert 'PUB_TYPE:"research-article"' in q and 'PUB_TYPE:"Review"' in q
    assert "NOT (PUB_TYPE:" not in q                # reviews wanted → not excluded


def test_no_filter_keeps_default_oa(monkeypatch):
    q = _capture_query(monkeypatch, None)
    assert "NOT SRC:PPR" in q and "PUB_TYPE:" not in q


# ── study design from Europe PMC publication types (statement engine P4) ──────────
# Metadata decides only what it knows; "Journal Article" alone decides nothing.

def test_rct_is_primary_human_rct():
    assert design_from_pubtypes(["Journal Article", "Randomized Controlled Trial"]) == {
        "record_type": "PRI", "system": "HUM", "design": "RCT"}
    assert design_from_pubtypes(["Journal Article", "Randomised Controlled Trial"]) == {
        "record_type": "PRI", "system": "HUM", "design": "RCT"}


def test_clinical_trial_protocol_is_other_not_a_trial():
    assert design_from_pubtypes(["Clinical Trial Protocol"]) == {"record_type": "OTH"}
    assert design_from_pubtypes(["Clinical Trial", "Clinical Trial Protocol"]) == {
        "record_type": "OTH"}


def test_scoping_review_is_a_narrative_review():
    assert design_from_pubtypes(["Scoping Review"]) == {"record_type": "NAR"}
    assert design_from_pubtypes(["Review"]) == {"record_type": "NAR"}


def test_observational_study_has_no_design():
    out = design_from_pubtypes(["Observational Study"])
    assert out == {"record_type": "PRI"}
    assert "design" not in out and "system" not in out


def test_review_kinds_and_guidelines():
    assert design_from_pubtypes(["Meta-Analysis", "Systematic Review"]) == {"record_type": "MAN"}
    assert design_from_pubtypes(["Systematic Review", "Review"]) == {"record_type": "SYS"}
    assert design_from_pubtypes(["Practice Guideline"]) == {"record_type": "GDL"}
    assert design_from_pubtypes(["Case Reports"]) == {
        "record_type": "PRI", "system": "HUM", "design": "CAS"}
    assert design_from_pubtypes(["Editorial"]) == {"record_type": "OTH"}


def test_journal_article_alone_decides_nothing():
    assert design_from_pubtypes(["Journal Article"]) is None
    assert design_from_pubtypes([]) is None
    assert design_from_pubtypes(None) is None


def test_parse_metadata_captures_pub_types():
    meta = _parse_metadata({
        "pmcid": "PMC1", "pmid": "1", "title": "T", "pubYear": "2020",
        "pubTypeList": {"pubType": ["Journal Article", "Randomized Controlled Trial"]},
    })
    assert meta is not None
    assert "Randomized Controlled Trial" in meta.pub_types


# ── review/guideline exclusion when reviews are not selected ──────────────────

def test_reviews_selected_predicate():
    from backend.retrieval.epmc import reviews_selected
    assert reviews_selected(["Journal Article"]) is False
    assert reviews_selected(["Journal Article", "Review"]) is True
    assert reviews_selected(["Systematic Review"]) is True
    assert reviews_selected(["Meta-Analysis"]) is True
    assert reviews_selected(None) is False
    assert reviews_selected([]) is False


def test_is_review_source_by_pubtypes():
    from backend.retrieval.epmc import is_review_source
    assert is_review_source(["Practice Guideline"]) is True
    assert is_review_source(["Review"]) is True
    assert is_review_source(["Systematic Review"]) is True
    assert is_review_source(["Meta-Analysis"]) is True
    assert is_review_source(["research-article", "Evidence Synthesis", "Journal Article"]) is True
    # genuine research / trial sources are NOT reviews
    assert is_review_source(["Randomized Controlled Trial"]) is False
    assert is_review_source(["Journal Article"]) is False      # generic → None → not review
    assert is_review_source(["Observational Study"]) is False
    assert is_review_source(None) is False
