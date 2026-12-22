"""NCBI PMC as the fallback full-text source, the source status and the preflight.

Offline: every HTTP call is mocked. ``tests/conftest.py`` already stops the status
probes and the NCBI download from reaching the network.
"""

from __future__ import annotations

import os
import tempfile
from types import SimpleNamespace

import httpx
import pytest
import tenacity
from fastapi.testclient import TestClient

from backend.retrieval import epmc as epmc_mod
from backend.retrieval import ncbi_pmc, source_status
from backend.retrieval.epmc import (
    BREAKER, DigestChanged, EpmcClient, EpmcUnavailable, FullTextUnrenderable,
)
from backend.retrieval.fulltext import FetchResult, build_manifest_rows, fetch_full_texts
from backend.retrieval.licence import Licence, LicenceRefused
from backend.store.digest import jats_digest

L = Licence
_real_get_once = ncbi_pmc.get_once    # conftest replaces the module attribute per test

_BY = ('<license xlink:href="https://creativecommons.org/licenses/by/4.0/">'
       '<license-p>CC BY</license-p></license>')
_ND = ('<license xlink:href="https://creativecommons.org/licenses/by-nc-nd/4.0/">'
       '<license-p>CC BY-NC-ND</license-p></license>')


def _jats(licence: str = _BY, text: str = "Text.") -> str:
    return ('<pmc-articleset><article xmlns:xlink="http://www.w3.org/1999/xlink">'
            f'<front><article-meta><permissions>{licence}</permissions></article-meta>'
            f'</front><body><p>{text}</p></body></article></pmc-articleset>')


def _down(*a, **k):
    raise tenacity.RetryError(last_attempt=None)


class _Cache:
    def __init__(self):
        self.puts = []

    def get(self, pmcid, sha=None):
        return None

    def put(self, pmcid, xml, licence, **kw):
        self.puts.append((pmcid, kw.get("source")))


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.delenv("PMC_FALLBACK", raising=False)
    c = EpmcClient(cache=_Cache())
    monkeypatch.setattr(c, "_throttle", lambda: None)
    c._licences["PMC1"] = L.CC_BY
    return c


def _ncbi_returns(monkeypatch, body, calls=None):
    def fake(pmcid, timeout=0):
        if calls is not None:
            calls.append(pmcid)
        return body
    monkeypatch.setattr(ncbi_pmc, "get_once", fake)


# ── the fallback ─────────────────────────────────────────────────────────────

def test_europe_pmc_outage_falls_back_to_ncbi_with_the_same_checks(client, monkeypatch):
    monkeypatch.setattr(client, "_fetch_fulltext_xml", _down)
    calls: list[str] = []
    _ncbi_returns(monkeypatch, _jats(), calls)
    assert "Text." in client.fetch_fulltext_xml("PMC1")
    assert calls == ["PMC1"]
    assert client.fulltext_sources["PMC1"] == "pmc"
    assert client.text_licences["PMC1"] is L.CC_BY
    assert client._cache.puts == [("PMC1", "fulltext-pmc")]
    assert BREAKER.state()["failures"] == 1


def test_a_body_from_ncbi_is_refused_when_it_states_a_restrictive_licence(client, monkeypatch):
    monkeypatch.setattr(client, "_fetch_fulltext_xml", _down)
    _ncbi_returns(monkeypatch, _jats(_ND))
    with pytest.raises(LicenceRefused):
        client.fetch_fulltext_xml("PMC1")
    assert client._cache.puts == []


def test_a_body_from_ncbi_with_no_licence_is_refused(client, monkeypatch):
    monkeypatch.setattr(client, "_fetch_fulltext_xml", _down)
    _ncbi_returns(monkeypatch, _jats(""))
    with pytest.raises(LicenceRefused):
        client.fetch_fulltext_xml("PMC1")


def test_a_registered_licence_off_the_list_never_reaches_ncbi(client, monkeypatch):
    client._licences["PMC2"] = L.CC_BY_NC_ND
    calls: list[str] = []
    _ncbi_returns(monkeypatch, _jats(), calls)
    monkeypatch.setattr(client, "_fetch_fulltext_xml", _down)
    with pytest.raises(LicenceRefused):
        client.fetch_fulltext_xml("PMC2")
    assert calls == []


@pytest.mark.parametrize("answer", [None, FullTextUnrenderable("HTTP 500"),
                                    LicenceRefused("PMC1", L.CC_BY_ND, "body")])
def test_a_404_an_unrenderable_record_and_a_refusal_do_not_fall_back(
        client, monkeypatch, answer):
    def europe_pmc(*a, **k):
        if isinstance(answer, Exception):
            raise answer
        return answer
    monkeypatch.setattr(client, "_fetch_fulltext_xml", europe_pmc)
    calls: list[str] = []
    _ncbi_returns(monkeypatch, _jats(), calls)
    if isinstance(answer, Exception):
        with pytest.raises(type(answer)):
            client.fetch_fulltext_xml("PMC1")
    else:
        assert client.fetch_fulltext_xml("PMC1") is None
    assert calls == []
    assert BREAKER.state()["failures"] == 0


def test_ncbi_error_body_means_no_full_text(client, monkeypatch):
    monkeypatch.setattr(client, "_fetch_fulltext_xml", _down)
    _ncbi_returns(monkeypatch, None)
    assert client.fetch_fulltext_xml("PMC1") is None


def test_an_ncbi_miss_gets_one_look_at_europe_pmc_when_the_breaker_sent_it_there(client, monkeypatch):
    for _ in range(3):
        BREAKER.failure()
    europe: list[str] = []

    def europe_has_it(pmcid, **kwargs):
        europe.append(pmcid)
        return "<article/>"

    monkeypatch.setattr(client, "_fetch_fulltext_xml", europe_has_it)
    _ncbi_returns(monkeypatch, None)
    assert client.fetch_fulltext_xml("PMC1") == "<article/>"
    assert europe == ["PMC1"]


def test_both_sources_failing_says_so(client, monkeypatch):
    monkeypatch.setattr(client, "_fetch_fulltext_xml", _down)
    with pytest.raises(EpmcUnavailable) as exc:
        client.fetch_fulltext_xml("PMC1")
    assert "Europe PMC and NCBI PMC both failed" in str(exc.value)


def test_fallback_switched_off_keeps_europe_pmc_only(client, monkeypatch):
    monkeypatch.setenv("PMC_FALLBACK", "0")
    monkeypatch.setattr(client, "_fetch_fulltext_xml", _down)
    calls: list[str] = []
    _ncbi_returns(monkeypatch, _jats(), calls)
    with pytest.raises(EpmcUnavailable):
        client.fetch_fulltext_xml("PMC1")
    assert calls == []


def test_ncbi_body_over_the_cap_is_unrenderable(client, monkeypatch):
    monkeypatch.setattr(client, "_fetch_fulltext_xml", _down)

    def too_large(pmcid, timeout=0):
        raise ncbi_pmc.NcbiTooLarge("over the cap")
    monkeypatch.setattr(ncbi_pmc, "get_once", too_large)
    with pytest.raises(FullTextUnrenderable):
        client.fetch_fulltext_xml("PMC1")


def test_digest_pin_is_kept_per_source(client, monkeypatch):
    monkeypatch.setattr(client, "_fetch_fulltext_xml", _down)
    body = _jats()
    _ncbi_returns(monkeypatch, body)
    other = "a" * 64
    # The original run read Europe PMC: a different body from NCBI is not tampering.
    assert client.fetch_fulltext_xml(
        "PMC1", pinned_sha=other, pinned_source="europepmc") == body
    # The original run read NCBI too: a different digest is reported.
    with pytest.raises(DigestChanged):
        client.fetch_fulltext_xml("PMC1", pinned_sha=other, pinned_source="pmc")
    assert client.fetch_fulltext_xml(
        "PMC1", pinned_sha=jats_digest(body), pinned_source="pmc") == body


def test_cache_hit_keeps_the_recorded_source(monkeypatch):
    class Cached(_Cache):
        def get(self, pmcid, sha=None): return "<article/>"
        def licence(self, pmcid): return L.CC_BY
        def source(self, pmcid): return "fulltext-pmc"
    c = EpmcClient(cache=Cached())
    c._licences["PMC1"] = L.CC_BY
    c.fetch_fulltext_xml("PMC1")
    assert c.fulltext_sources["PMC1"] == "pmc"


# ── the circuit breaker and the retry budget ─────────────────────────────────

def test_three_exhaustions_route_straight_to_ncbi_then_probe_europe_pmc_again(
        client, monkeypatch):
    europe_calls: list[str] = []

    def europe_pmc(pmcid, **k):
        europe_calls.append(pmcid)
        raise tenacity.RetryError(last_attempt=None)
    monkeypatch.setattr(client, "_fetch_fulltext_xml", europe_pmc)
    _ncbi_returns(monkeypatch, _jats())
    for _ in range(3):
        client.fetch_fulltext_xml("PMC1")
    assert len(europe_calls) == 3 and BREAKER.state()["open"]
    client.fetch_fulltext_xml("PMC1")
    assert len(europe_calls) == 3                      # skipped while open
    clock = {"now": 10_000.0}
    monkeypatch.setattr(epmc_mod.time, "monotonic", lambda: clock["now"])
    BREAKER.until = clock["now"] - 1                   # the five minutes are over
    client.fetch_fulltext_xml("PMC1")
    assert len(europe_calls) == 4                      # one probe...
    client.fetch_fulltext_xml("PMC1")
    assert len(europe_calls) == 4                      # ...and the rest stay on NCBI


def test_a_europe_pmc_answer_closes_the_breaker(client, monkeypatch):
    for _ in range(3):
        BREAKER.failure()
    BREAKER.until = 0.0
    monkeypatch.setattr(client, "_fetch_fulltext_xml", lambda *a, **k: _jats())
    client.fetch_fulltext_xml("PMC1")
    BREAKER.success()
    assert BREAKER.state() == {"open": False, "failures": 0, "retry_in": 0}


def _attempts(monkeypatch, client) -> int:
    seen = []

    class _Http:
        def __init__(self, **kw): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def stream(self, method, url):
            seen.append(url)
            raise httpx.ReadTimeout("t")
    monkeypatch.setattr(epmc_mod.httpx, "Client", _Http)
    monkeypatch.setattr(client._fetch_fulltext_xml.retry, "sleep", lambda s: None)
    with pytest.raises(tenacity.RetryError):
        client._fetch_fulltext_xml("PMC1")
    return len(seen)


def test_retry_budget_is_short_with_a_fallback_and_original_without(client, monkeypatch):
    assert _attempts(monkeypatch, client) == 3
    monkeypatch.setenv("PMC_FALLBACK", "0")
    assert _attempts(monkeypatch, client) == 8


def test_waits_are_short_with_a_fallback(monkeypatch):
    state = SimpleNamespace(attempt_number=8)
    monkeypatch.delenv("PMC_FALLBACK", raising=False)
    assert max(epmc_mod._fulltext_wait(state) for _ in range(200)) <= 20
    monkeypatch.setenv("PMC_FALLBACK", "0")
    assert max(epmc_mod._fulltext_wait(state) for _ in range(200)) > 20


# ── the NCBI client ──────────────────────────────────────────────────────────

class _Stream:
    status_code, encoding = 200, "utf-8"

    def __init__(self, body): self.body = body
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def raise_for_status(self): pass
    def iter_bytes(self): yield self.body


def _capture(monkeypatch, body: bytes = b"<article/>"):
    sent: list[dict] = []

    class _Http:
        def __init__(self, **kw): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def stream(self, method, url, params=None):
            sent.append({"url": url, "params": dict(params or {})})
            return _Stream(body)
    monkeypatch.setattr(ncbi_pmc.httpx, "Client", _Http)
    monkeypatch.setattr(ncbi_pmc, "_throttle", lambda has_key: None)
    return sent


def test_default_request_has_tool_and_nothing_personal(monkeypatch):
    for k in ("NCBI_API_KEY", "NCBI_EMAIL"):
        monkeypatch.delenv(k, raising=False)
    sent = _capture(monkeypatch)
    assert _real_get_once("PMC123") == "<article/>"
    assert sent[0]["url"].startswith("https://eutils.ncbi.nlm.nih.gov/")
    assert sent[0]["params"] == {"db": "pmc", "id": "123", "rettype": "xml",
                                 "tool": "ponder"}


def test_key_and_email_are_sent_only_when_set(monkeypatch):
    monkeypatch.setenv("NCBI_API_KEY", "k-123")
    monkeypatch.setenv("NCBI_EMAIL", "admin@example.org")
    sent = _capture(monkeypatch)
    _real_get_once("PMC9")
    assert sent[0]["params"]["api_key"] == "k-123"
    assert sent[0]["params"]["email"] == "admin@example.org"
    assert sent[0]["params"]["tool"] == "ponder"


def test_error_body_is_none_not_an_article(monkeypatch):
    _capture(monkeypatch, b"<?xml version='1.0'?><eFetchResult><ERROR>x</ERROR>"
                          b"<error>no such id</error></eFetchResult>")
    assert _real_get_once("PMC5") is None


@pytest.mark.parametrize("has_key, low, high", [(False, 0.3, 0.4), (True, 0.0, 0.12)])
def test_throttle_gap(monkeypatch, has_key, low, high):
    slept: list[float] = []
    monkeypatch.setattr(ncbi_pmc.time, "sleep", slept.append)
    ncbi_pmc._throttle(has_key)          # the first call may wait for an older request
    slept.clear()
    ncbi_pmc._throttle(has_key)
    assert len(slept) == 1 and low < slept[0] <= high


def test_host_allowlist():
    assert ncbi_pmc.checked_ncbi_base(None).startswith("https://eutils.ncbi.nlm.nih.gov")
    for bad in ("http://eutils.ncbi.nlm.nih.gov/entrez/eutils",
                "https://evil.example.org/entrez/eutils",
                "https://eutils.ncbi.nlm.nih.gov.evil.org/x"):
        with pytest.raises(RuntimeError):
            ncbi_pmc.checked_ncbi_base(bad)


def test_failure_text_holds_neither_key_nor_email(monkeypatch):
    monkeypatch.setenv("NCBI_API_KEY", "secret-key")
    monkeypatch.setenv("NCBI_EMAIL", "admin@example.org")
    monkeypatch.setattr(ncbi_pmc, "_throttle", lambda has_key: None)

    class _Http:
        def __init__(self, **kw): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def stream(self, method, url, params=None):
            req = httpx.Request("GET", url, params=params)
            raise httpx.HTTPStatusError(
                "bad", request=req, response=httpx.Response(503, request=req))
    monkeypatch.setattr(ncbi_pmc.httpx, "Client", _Http)
    monkeypatch.setattr(ncbi_pmc, "get_once", _real_get_once)
    import tenacity.nap as nap
    monkeypatch.setattr(nap.time, "sleep", lambda s: None)
    with pytest.raises(ncbi_pmc.NcbiUnavailable) as exc:
        ncbi_pmc.fetch_pmc_xml("PMC7")
    text = str(exc.value)
    assert "secret-key" not in text and "admin@example.org" not in text
    assert exc.value.__cause__ is None and exc.value.__suppress_context__


# ── provenance ───────────────────────────────────────────────────────────────

class _Art:
    def __init__(self, pmcid):
        self.pmcid, self.licence = pmcid, L.CC_BY
        self.pmid = self.doi = self.licence_url = None
        self.licence_source = "search_result"


class _Chunker:
    def chunk(self, pmcid, xml): return [pmcid]


class _TwoSourceEpmc:
    def __init__(self):
        self.fulltext_sources = {}

    def fetch_fulltext_xml(self, pmcid):
        self.fulltext_sources[pmcid] = "pmc" if pmcid == "PMC2" else "europepmc"
        return _jats()


def test_manifest_and_counts_record_the_full_text_source():
    import asyncio
    arts = [_Art("PMC1"), _Art("PMC2")]
    res = asyncio.run(fetch_full_texts(arts, _TwoSourceEpmc(), _Chunker(), 5))
    assert res.ft_pmc_fallback == 1
    rows = build_manifest_rows(arts, res, {"PMC1": "epmc-axis", "PMC2": "epmc-search"})
    assert [(r["pmcid"], r["source"], r["fulltext_source"]) for r in rows] == [
        ("PMC1", "epmc-axis", "europepmc"), ("PMC2", "epmc-search", "pmc")]


def test_a_paper_never_downloaded_has_no_full_text_source():
    rows = build_manifest_rows([_Art("PMC3")], FetchResult())
    assert rows[0]["fulltext_source"] is None


def test_manifest_saves_and_reads_the_source(tmp_path):
    from backend.store import CausalityStore
    store = CausalityStore(tmp_path / "t.duckdb")
    try:
        rows = build_manifest_rows(
            [_Art("PMC2")],
            FetchResult(pmcids_retrieved=["PMC2"], fulltext_sources={"PMC2": "pmc"}))
        store.save_corpus_manifest("e1", rows)
        assert store.get_corpus_manifest("e1")[0]["fulltext_source"] == "pmc"
    finally:
        store.close()


# ── the source status ────────────────────────────────────────────────────────

UP = (True, "answering", 0.2)
DOWN = (False, "HTTP 503", 0.2)


def _probes(monkeypatch, search=UP, ft=UP, ncbi=UP, count=None):
    def wrap(name, answer):
        def probe():
            if count is not None:
                count.append(name)
            return answer
        return probe
    monkeypatch.setattr(source_status, "_probe_epmc_search", wrap("search", search))
    monkeypatch.setattr(source_status, "_probe_epmc_fulltext", wrap("ft", ft))
    monkeypatch.setattr(source_status, "_probe_ncbi", wrap("ncbi", ncbi))
    source_status.clear_cache()


def test_status_all_up(monkeypatch):
    _probes(monkeypatch)
    st = source_status.get_status()
    assert st["europe_pmc"]["search"] == "up" and st["europe_pmc"]["fulltext"] == "up"
    assert st["ncbi_pmc"]["fulltext"] == "up"
    assert st["fallback_enabled"] and st["assessment_possible"]
    assert set(st) == {"checked_at", "europe_pmc", "ncbi_pmc", "fallback_enabled",
                       "probe_seconds", "assessment_possible", "message"}


def test_status_europe_pmc_full_text_down_with_the_fallback(monkeypatch):
    _probes(monkeypatch, ft=DOWN)
    st = source_status.get_status()
    assert st["europe_pmc"]["fulltext"] == "down" and st["assessment_possible"]
    assert st["message"] == ("Europe PMC full text is having trouble, so papers are "
                             "downloading from NCBI PMC, an equivalent source. Ponder "
                             "switches back by itself when Europe PMC recovers. Your "
                             "assessments are not affected.")


def test_status_both_full_text_sources_down(monkeypatch):
    _probes(monkeypatch, ft=DOWN, ncbi=DOWN)
    st = source_status.get_status()
    assert st["ncbi_pmc"]["fulltext"] == "down" and not st["assessment_possible"]


def test_status_search_down_blocks_everything(monkeypatch):
    _probes(monkeypatch, search=DOWN)
    st = source_status.get_status()
    assert st["europe_pmc"]["search"] == "down" and not st["assessment_possible"]
    assert st["message"].startswith("Can't start right now: Europe PMC search is unavailable")


def test_status_fallback_disabled(monkeypatch):
    monkeypatch.setenv("PMC_FALLBACK", "0")
    calls: list[str] = []
    _probes(monkeypatch, ft=DOWN, count=calls)
    st = source_status.get_status()
    assert st["ncbi_pmc"]["fulltext"] == "disabled" and not st["fallback_enabled"]
    assert not st["assessment_possible"] and "ncbi" not in calls


def test_status_reports_the_breaker_and_degraded_full_text(monkeypatch):
    _probes(monkeypatch)
    for _ in range(3):
        BREAKER.failure()
    st = source_status.get_status()
    assert st["europe_pmc"]["fulltext"] == "degraded"
    assert "NCBI PMC for another" in st["europe_pmc"]["detail"]
    assert st["assessment_possible"]


SLOW = (True, "answering", 30.0)


def test_a_check_switch_is_undone_when_ncbi_stops_answering(monkeypatch):
    _probes(monkeypatch, ft=SLOW)
    source_status.get_status()
    assert BREAKER.state()["open"]
    _probes(monkeypatch, ft=SLOW, ncbi=DOWN)
    source_status.get_status()
    assert not BREAKER.state()["open"]


def test_a_start_accepts_a_status_up_to_five_minutes_old(monkeypatch):
    calls: list[str] = []
    _probes(monkeypatch, count=calls)
    clock = {"now": 1_000.0}
    monkeypatch.setattr(source_status.time, "monotonic", lambda: clock["now"])
    source_status.get_status()
    clock["now"] += 200
    source_status.get_status(False, source_status.START_MAX_AGE)
    assert len(calls) == 3                        # no new check
    clock["now"] += 200
    source_status.get_status(False, source_status.START_MAX_AGE)
    assert len(calls) == 6                        # over five minutes: checked again


def test_a_caller_gets_the_cached_status_while_another_is_checking(monkeypatch):
    _probes(monkeypatch)
    first = source_status.get_status()
    assert source_status._lock.acquire(blocking=False)      # a check is under way
    try:
        clock = source_status.time.monotonic() + 1000
        monkeypatch.setattr(source_status.time, "monotonic", lambda: clock)
        assert source_status.get_status() is first           # stale, but at once
    finally:
        source_status._lock.release()


def test_connection_errors_count_as_an_outage():
    from backend.retrieval.epmc import _is_retryable
    assert _is_retryable(httpx.ConnectError("x"))
    assert _is_retryable(httpx.ReadError("x"))
    assert _is_retryable(httpx.RemoteProtocolError("x"))
    assert not _is_retryable(ValueError("x"))


def test_a_probe_is_down_only_after_three_failures(monkeypatch):
    monkeypatch.setattr(source_status, "RETRY_PAUSE", 0.0)
    calls = {"n": 0}

    def flaky() -> str:
        calls["n"] += 1
        if calls["n"] < 3:
            raise httpx.ReadTimeout("slow")
        return "answering"

    ok, detail, _ = source_status._timed(flaky, 3)
    assert ok and calls["n"] == 3

    def dead() -> str:
        raise httpx.ReadTimeout("slow")

    ok, detail, _ = source_status._timed(dead, 3)
    assert not ok and detail == "timed out (3 attempts)"
    assert source_status._timed(dead)[1] == "timed out"       # NCBI: one attempt


def test_slow_full_text_is_degraded_and_sends_downloads_to_ncbi(monkeypatch):
    _probes(monkeypatch, ft=SLOW)
    st = source_status.get_status()
    assert st["europe_pmc"]["fulltext"] == "degraded" and st["assessment_possible"]
    assert st["message"] == ("Europe PMC full text is having trouble, so papers are "
                             "downloading from NCBI PMC, an equivalent source. Ponder "
                             "switches back by itself when Europe PMC recovers. Your "
                             "assessments are not affected.")
    assert BREAKER.state()["open"]


def test_down_full_text_opens_the_switch_to_ncbi(monkeypatch):
    _probes(monkeypatch, ft=DOWN)
    source_status.get_status()
    assert BREAKER.state()["open"]


def test_a_healthy_check_undoes_its_own_switch_but_not_one_from_failed_downloads(monkeypatch):
    _probes(monkeypatch, ft=SLOW)
    source_status.get_status()
    assert BREAKER.state()["open"]
    _probes(monkeypatch)
    source_status.get_status()
    assert not BREAKER.state()["open"] and BREAKER.state()["failures"] == 0
    for _ in range(3):
        BREAKER.failure()
    _probes(monkeypatch)
    source_status.get_status()
    assert BREAKER.state()["open"]


def test_no_switch_when_ncbi_is_not_answering_or_is_off(monkeypatch):
    _probes(monkeypatch, ft=SLOW, ncbi=DOWN)
    source_status.get_status()
    assert not BREAKER.state()["open"]
    monkeypatch.setenv("PMC_FALLBACK", "0")
    _probes(monkeypatch, ft=SLOW)
    source_status.get_status()
    assert not BREAKER.state()["open"]


def test_status_is_cached_and_refresh_is_rate_limited(monkeypatch):
    calls: list[str] = []
    _probes(monkeypatch, count=calls)
    clock = {"now": 1_000.0}
    monkeypatch.setattr(source_status.time, "monotonic", lambda: clock["now"])
    source_status.get_status()
    source_status.get_status()
    assert len(calls) == 3                         # one round of three probes
    clock["now"] += 5
    source_status.get_status(refresh=True)
    assert len(calls) == 3                         # under 10 s: refused
    clock["now"] += 6
    source_status.get_status(refresh=True)
    assert len(calls) == 6                         # over 10 s: probed again
    clock["now"] += 61
    source_status.get_status()
    assert len(calls) == 9                         # cache expired


def test_a_failing_probe_never_raises(monkeypatch):
    def boom():
        raise httpx.ConnectError("https://x/?api_key=secret")
    ok, detail, _ = source_status._timed(boom)
    assert not ok and detail == "ConnectError" and "secret" not in detail


# ── the routes: status, preflight and settings ───────────────────────────────

@pytest.fixture()
def api(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
        monkeypatch.setenv("PONDER_DATA_DIR", tmp)
        monkeypatch.setenv("PONDER_AUTH", "off")
        for k in ("PMC_FALLBACK", "NCBI_EMAIL"):
            monkeypatch.setenv(k, "x")
            monkeypatch.delenv(k)
        import importlib

        import backend.api.app as app_mod
        importlib.reload(app_mod)
        with TestClient(app_mod.app) as c:
            yield c


def test_sources_status_route(api, monkeypatch):
    _probes(monkeypatch, ft=DOWN)
    body = api.get("/sources/status").json()
    assert body["europe_pmc"]["fulltext"] == "down"
    assert body["ncbi_pmc"]["fulltext"] == "up"
    assert api.get("/sources/status?refresh=1").status_code == 200


def test_evaluate_is_refused_when_the_sources_are_down(api, monkeypatch):
    _probes(monkeypatch, search=DOWN)
    r = api.post("/evaluate", json={"ker_id": "302", "force_new": True})
    assert r.status_code == 503
    assert r.json()["detail"] == ("Can't start right now: Europe PMC search is "
                                  "unavailable. Nothing was lost. Try again in a few minutes.")
    _probes(monkeypatch, ft=DOWN, ncbi=DOWN)
    assert api.post("/evaluate", json={"ker_id": "302", "force_new": True}).status_code == 503


def test_preflight_notice_when_the_fallback_will_serve(monkeypatch):
    import asyncio

    from backend.api.source_preflight import FALLBACK_NOTICE, preflight_sources
    _probes(monkeypatch, ft=DOWN)
    assert asyncio.run(preflight_sources()) == FALLBACK_NOTICE
    _probes(monkeypatch)
    assert asyncio.run(preflight_sources()) is None


def test_preflight_is_skipped_in_replay_mode(monkeypatch):
    import asyncio

    from backend.api.source_preflight import preflight_sources
    monkeypatch.setenv("PONDER_REPLAY", "1")
    _probes(monkeypatch, search=DOWN)
    assert asyncio.run(preflight_sources()) is None


def test_settings_carry_the_email_and_the_switch(api):
    st = api.get("/settings/status").json()
    assert st["ncbi_email_set"] is False and st["pmc_fallback_enabled"] is True
    r = api.post("/settings", json={"ncbi_email": "admin@example.org",
                                    "pmc_fallback": False})
    assert r.status_code == 200
    body = r.json()
    assert body["ncbi_email_set"] is True and body["pmc_fallback_enabled"] is False
    assert "admin@example.org" not in r.text
    cleared = api.post("/settings", json={"ncbi_email": ""}).json()
    assert cleared["ncbi_email_set"] is False
    assert api.post("/settings", json={"ncbi_email": "not an address"}).status_code == 400


def test_known_down_probe_is_one_short_try(monkeypatch):
    """While downloads already run on NCBI PMC, the status check tries Europe PMC
    full text once, not three times at full length."""
    import httpx
    from backend.retrieval import epmc, source_status

    monkeypatch.undo()      # the suite's stubs stand in for this very probe
    seen = {"calls": 0, "timeout": None}

    def fake_get(url, timeout):
        seen["calls"] += 1
        seen["timeout"] = timeout
        raise httpx.ReadTimeout("slow")

    monkeypatch.setattr(source_status.httpx, "get", fake_get)
    monkeypatch.setattr(source_status.time, "sleep", lambda s: None)
    epmc.BREAKER.success()
    try:
        epmc.BREAKER.trip()
        ok, _detail, _secs = source_status._probe_epmc_fulltext()
        assert not ok
        assert seen == {"calls": 1, "timeout": source_status.KNOWN_DOWN_TIMEOUT}

        epmc.BREAKER.success()
        seen["calls"] = 0
        source_status._probe_epmc_fulltext()
        assert seen["calls"] == source_status.EPMC_ATTEMPTS
        assert seen["timeout"] == source_status.FULLTEXT_TIMEOUT
    finally:
        epmc.BREAKER.success()
