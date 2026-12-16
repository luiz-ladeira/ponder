"""Licence gate (PLAN_fulltext_cache, step 7a). Offline: Europe PMC is mocked."""

from __future__ import annotations

import asyncio

import httpx
import pytest

from backend.retrieval import epmc as epmc_mod
from backend.retrieval.epmc import (
    EpmcClient, FullTextUnrenderable, _parse_metadata, checked_epmc_base,
    fetch_metadata_for_pmcids,
)
from backend.retrieval.fulltext import build_manifest_rows, fetch_full_texts
from backend.retrieval.licence import (
    ALLOWED_FOR_FULLTEXT, ALLOWED_FOR_VERBATIM_RELEASE, Licence, LicenceRefused,
    classify, jats_licence, partition_by_licence, valid_pmcid,
)

L = Licence


# ── normaliser ───────────────────────────────────────────────────────────────

@pytest.mark.parametrize("text, expected", [
    ("cc by", L.CC_BY), ("CC BY 4.0", L.CC_BY), ("cc-by", L.CC_BY),
    ("cc by-nc", L.CC_BY_NC), ("CC BY-NC-SA 4.0", L.CC_BY_NC_SA), ("cc_by_nc_sa", L.CC_BY_NC_SA),
    ("cc by-sa", L.CC_BY_SA), ("cc by-nd", L.CC_BY_ND), ("cc by-nc-nd", L.CC_BY_NC_ND),
    ("cc0", L.CC0), ("CC0 1.0", L.CC0), ("pd", L.PD), ("public domain", L.PD),
    ("https://creativecommons.org/licenses/by/4.0/", L.CC_BY),
    ("http://creativecommons.org/licenses/by-nc/3.0/", L.CC_BY_NC),
    ("https://creativecommons.org/licenses/by-nc-sa/4.0/igo", L.CC_BY_NC_SA),
    ("https://creativecommons.org/publicdomain/zero/1.0/", L.CC0),
    ("https://creativecommons.org/publicdomain/mark/1.0/", L.PD),
    ("Creative Commons Attribution-NonCommercial 4.0 International", L.CC_BY_NC),
    ("Creative Commons Attribution License", L.CC_BY),
    # never a prefix match: a restrictive licence must not read as a looser one
    ("cc by-nc-nd 4.0", L.CC_BY_NC_ND),
    ("cc by-sa-nd", L.UNKNOWN),
    ("cc by-ndx", L.UNKNOWN), ("cc by-ncfoo", L.UNKNOWN),
    # garbage, empty and conflicting inputs default to UNKNOWN
    ("", L.UNKNOWN), (None, L.UNKNOWN), ("all rights reserved", L.UNKNOWN),
    ("cc bylaw", L.UNKNOWN), ("other", L.UNKNOWN), ("cc by and cc by-nc", L.UNKNOWN),
])
def test_normaliser(text, expected):
    assert classify(text) is expected


def test_allow_lists():
    assert ALLOWED_FOR_FULLTEXT == {L.CC0, L.PD, L.CC_BY, L.CC_BY_SA, L.CC_BY_NC, L.CC_BY_NC_SA}
    assert ALLOWED_FOR_VERBATIM_RELEASE == {L.CC0, L.PD, L.CC_BY}


@pytest.mark.parametrize("value, expected", [
    ("PMC123", "PMC123"), (" pmc9 ", "PMC9"), ("PMC1234567890", "PMC1234567890"),
    ("PMC0", None), ("PMC", None), ("PMC12345678901", None), ("12345", None),
    ("PMC1/../x", None), ("PMC1?x=1", None), ("PMC1\n", "PMC1"), (None, None), (5, None),
])
def test_valid_pmcid(value, expected):
    assert valid_pmcid(value) == expected


# ── JATS check ───────────────────────────────────────────────────────────────

def _jats(*license_xml: str) -> str:
    return ('<article xmlns:xlink="http://www.w3.org/1999/xlink" '
            'xmlns:ali="http://www.niso.org/schemas/ali/1.0/"><front><article-meta>'
            f'<permissions>{"".join(license_xml)}</permissions></article-meta></front>'
            '<body><p>Text.</p></body></article>')


_BY = ('<license xlink:href="https://creativecommons.org/licenses/by/4.0/">'
       '<license-p>CC BY</license-p></license>')
_ND = ('<license><ali:license_ref>https://creativecommons.org/licenses/by-nc-nd/4.0/'
       '</ali:license_ref><license-p>No derivatives.</license-p></license>')


def test_jats_licence_reads_permissions_only():
    assert jats_licence(_jats(_BY)) is L.CC_BY
    assert jats_licence(_jats(_ND)) is L.CC_BY_NC_ND


def test_one_restrictive_element_discards_the_body():
    assert jats_licence(_jats(_BY, _ND)) is L.CC_BY_NC_ND


def test_signals_inside_one_element_that_disagree_are_refused():
    mixed = ('<license xlink:href="https://creativecommons.org/licenses/by/4.0/">'
             '<license-p>CC BY-ND</license-p></license>')
    assert jats_licence(_jats(mixed)) is L.CC_BY_ND


def test_missing_licence_and_parse_failure_are_unknown():
    assert jats_licence(_jats()) is L.UNKNOWN
    assert jats_licence("<article><body>not closed") is L.UNKNOWN
    # A CC URL in the body text, outside permissions, is not a licence statement.
    body_only = ('<article><front><article-meta/></front><body><p>'
                 'https://creativecommons.org/licenses/by/4.0/</p></body></article>')
    assert jats_licence(body_only) is L.UNKNOWN


def test_entity_declarations_are_refused():
    bomb = '<!DOCTYPE a [<!ENTITY x "boom">]>' + _jats(_BY)
    assert jats_licence(bomb) is L.UNKNOWN


# ── metadata parsing ─────────────────────────────────────────────────────────

def test_parse_metadata_reads_licence_and_requires_a_real_pmcid():
    m = _parse_metadata({"pmcid": "PMC77", "license": "cc by-nc", "title": "T"})
    assert (m.licence, m.licence_source) == (L.CC_BY_NC, "search_result")
    assert _parse_metadata({"pmcid": "PMC77"}).licence is L.UNKNOWN
    # ``id`` is a PMID or a preprint id: never promoted to a PMCID
    assert _parse_metadata({"id": "12345678", "source": "MED"}) is None
    assert _parse_metadata({"id": "PPR123", "pmcid": "../etc"}) is None


def test_batch_lookup_tags_source_and_drops_unasked_ids(monkeypatch):
    hits = [{"pmcid": "PMC5", "license": "cc by"}, {"pmcid": "PMC6", "license": "cc by"}]

    class _Client:
        def __init__(self, **kw): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def get(self, url, params=None):
            return httpx.Response(200, json={"resultList": {"result": hits}},
                                  request=httpx.Request("GET", url))
    monkeypatch.setattr(epmc_mod.httpx, "Client", _Client)
    out = fetch_metadata_for_pmcids(["PMC5", "bad id"])
    assert [(m.pmcid, m.licence_source) for m in out] == [("PMC5", "batch_lookup")]


# ── base URL ─────────────────────────────────────────────────────────────────

def test_epmc_base_must_be_https_on_the_allowlist(monkeypatch):
    monkeypatch.delenv("PONDER_DEV_EPMC_BASE", raising=False)
    assert checked_epmc_base(None).startswith("https://www.ebi.ac.uk/")
    for bad in ("http://www.ebi.ac.uk/europepmc/webservices/rest",
                "https://evil.example/rest", "https://www.ebi.ac.uk.evil.example/rest",
                "file:///etc/passwd"):
        with pytest.raises(RuntimeError):
            checked_epmc_base(bad)
    monkeypatch.setenv("PONDER_DEV_EPMC_BASE", "1")
    assert checked_epmc_base("http://localhost:9/rest") == "http://localhost:9/rest"


# ── partition and walker ─────────────────────────────────────────────────────

class _Art:
    def __init__(self, pmcid, licence):
        self.pmcid, self.licence = pmcid, licence
        self.pmid = self.doi = None
        self.licence_url = None
        self.licence_source = "search_result"


class _FakeEpmc:
    def __init__(self, refuse_after_download=()):
        self.calls, self.refuse = [], set(refuse_after_download)

    def fetch_fulltext_xml(self, pmcid):
        self.calls.append(pmcid)
        if pmcid in self.refuse:
            raise LicenceRefused(pmcid, L.CC_BY_ND, "licence stated in the JATS body")
        return "<article/>"


class _Chunker:
    def chunk(self, pmcid, xml): return [pmcid]


def test_partition_splits_and_statuses():
    arts = [_Art("PMC1", L.CC_BY), _Art("PMC2", L.CC_BY_ND), _Art("PMC3", L.UNKNOWN),
            _Art("PMC4", L.OTHER_OA)]
    allowed, refused = partition_by_licence(arts)
    assert [a.pmcid for a in allowed] == ["PMC1"]
    assert [(a.pmcid, s) for a, s in refused] == [
        ("PMC2", "not_open_licence"), ("PMC3", "licence_unknown"),
        ("PMC4", "not_open_licence")]
    assert partition_by_licence([object()])[1][0][1] == "licence_unknown"


def test_refused_papers_are_never_fetched_and_do_not_end_the_walk():
    # Twenty refused papers precede the allowed ones: more than the ten-unrenderable
    # ceiling, so any counting of them would stop the run.
    refused = [_Art(f"PMC{i}", L.CC_BY_ND) for i in range(1, 21)]
    ok = [_Art("PMC100", L.CC_BY), _Art("PMC101", L.CC_BY_NC)]
    epmc = _FakeEpmc()
    res = asyncio.run(fetch_full_texts(refused + ok, epmc, _Chunker(), 2))
    assert epmc.calls == ["PMC100", "PMC101"]
    assert res.pmcids_retrieved == ["PMC100", "PMC101"]
    assert res.ft_unrenderable == 0 and res.attempted == 2
    assert res.failures["PMC1"][0] == "not_open_licence"


def test_licence_refused_after_download_moves_no_counter():
    arts = [_Art(f"PMC{i}", L.CC_BY) for i in range(1, 16)]
    epmc = _FakeEpmc(refuse_after_download={f"PMC{i}" for i in range(1, 13)})
    res = asyncio.run(fetch_full_texts(arts, epmc, _Chunker(), 3, concurrency=4))
    assert res.pmcids_retrieved == ["PMC13", "PMC14", "PMC15"]
    assert res.failures["PMC1"][0] == "not_open_licence"
    assert res.ft_unrenderable == 0 and res.ft_404 == 0


def test_manifest_rows_carry_licence_and_status():
    arts = [_Art("PMC1", L.CC_BY), _Art("PMC2", L.UNKNOWN)]
    res = asyncio.run(fetch_full_texts(arts, _FakeEpmc(), _Chunker(), 5))
    rows = build_manifest_rows(arts, res)
    assert [(r["pmcid"], r["fulltext_status"], r["licence"]) for r in rows] == [
        ("PMC1", "retrieved", "CC BY"), ("PMC2", "licence_unknown", "UNKNOWN")]


def test_completeness_treats_refused_like_not_requested():
    from backend.assessment.failure_ledger import NOT_ATTEMPTED_KINDS
    from backend.models.evaluation import FAILURE_KINDS
    for kind in ("not_open_licence", "licence_unknown"):
        assert kind in FAILURE_KINDS and kind in NOT_ATTEMPTED_KINDS


# ── the client ───────────────────────────────────────────────────────────────

class _Stream:
    def __init__(self, body: bytes, status=200):
        self.body, self.status_code, self.encoding = body, status, "utf-8"
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def raise_for_status(self): pass
    def iter_bytes(self):
        for i in range(0, len(self.body), 1024):
            yield self.body[i:i + 1024]


def _client_with(monkeypatch, body: bytes, urls=None):
    class _Http:
        def __init__(self, **kw): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def stream(self, method, url):
            if urls is not None:
                urls.append(url)
            return _Stream(body)
    monkeypatch.setattr(epmc_mod.httpx, "Client", _Http)
    client = EpmcClient()
    monkeypatch.setattr(client, "_throttle", lambda: None)
    return client


def test_unregistered_or_restricted_paper_is_refused_before_any_request(monkeypatch):
    urls: list[str] = []
    client = _client_with(monkeypatch, b"<article/>", urls)
    with pytest.raises(LicenceRefused) as unknown:
        client.fetch_fulltext_xml("PMC1")
    assert unknown.value.status == "licence_unknown"
    client.register_licences([_Art("PMC2", L.CC_BY_NC_ND)])
    with pytest.raises(LicenceRefused) as restricted:
        client.fetch_fulltext_xml("PMC2")
    assert restricted.value.status == "not_open_licence"
    assert urls == []


def test_replay_and_pinned_digest_go_through_the_gate(monkeypatch):
    monkeypatch.setenv("PONDER_REPLAY", "1")
    client = EpmcClient()
    with pytest.raises(LicenceRefused):
        client.fetch_fulltext_xml("PMC1", pinned_sha="a" * 64)


def test_malformed_pmcid_never_reaches_the_url(monkeypatch):
    urls: list[str] = []
    client = _client_with(monkeypatch, b"<article/>", urls)
    for bad in ("PMC1/../../x", "PMC0", "", "PMC1?q=1"):
        with pytest.raises(ValueError):
            client.fetch_fulltext_xml(bad)
    assert urls == []


def test_allowed_download_passes_the_jats_check_and_url_is_quoted(monkeypatch):
    urls: list[str] = []
    client = _client_with(monkeypatch, _jats(_BY).encode(), urls)
    client.register_licences([_Art("PMC3", L.CC_BY)])
    assert "Text." in client.fetch_fulltext_xml(" pmc3 ")
    assert urls == [f"{epmc_mod._EPMC_BASE}/PMC3/fullTextXML"]


def test_body_with_restrictive_licence_is_discarded_and_not_cached(monkeypatch):
    class _Cache:
        cached = []
        def get(self, pmcid, sha=None): return None
        def put(self, *a, **k): self.cached.append(a)
    client = _client_with(monkeypatch, _jats(_BY, _ND).encode())
    client._cache = _Cache()
    client.register_licences([_Art("PMC4", L.CC_BY)])   # metadata said open
    with pytest.raises(LicenceRefused) as exc:
        client.fetch_fulltext_xml("PMC4")
    assert exc.value.status == "not_open_licence"
    assert _Cache.cached == []


def test_body_with_no_licence_is_discarded(monkeypatch):
    client = _client_with(monkeypatch, _jats().encode())
    client.register_licences([_Art("PMC5", L.CC_BY)])
    with pytest.raises(LicenceRefused) as exc:
        client.fetch_fulltext_xml("PMC5")
    assert exc.value.status == "licence_unknown"


def test_byte_cap(monkeypatch):
    monkeypatch.setattr(epmc_mod, "MAX_FULLTEXT_BYTES", 4096)
    client = _client_with(monkeypatch, b"x" * 5000)
    client.register_licences([_Art("PMC6", L.CC_BY)])
    with pytest.raises(FullTextUnrenderable):
        client.fetch_fulltext_xml("PMC6")


# ── census script ────────────────────────────────────────────────────────────

def test_census_counts_by_class_and_unanswered_ids_are_unknown():
    import importlib.util
    from pathlib import Path
    path = Path(__file__).resolve().parents[2] / "scripts" / "licence_census.py"
    spec = importlib.util.spec_from_file_location("licence_census", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    lookup = lambda ids: [_Art("PMC1", L.CC_BY), _Art("PMC2", L.CC_BY)]   # noqa: E731
    counts = mod.census(["PMC1", "PMC2", "PMC3", "junk", "pmc1"], lookup)
    assert counts == {L.CC_BY: 2, L.UNKNOWN: 1}


# ── retry-unread route ───────────────────────────────────────────────────────

def _retry(monkeypatch, pmcids, unread=(), retrieved=()):
    from types import SimpleNamespace

    from fastapi import HTTPException

    from backend.api import app as app_mod
    record = SimpleNamespace(
        unread_papers=[SimpleNamespace(pmcid=p, kind=k) for p, k in unread],
        pmcids_retrieved=list(retrieved))
    started: list[list[str]] = []

    async def _job(job_id, eval_id, targets):
        started.append(targets)

    monkeypatch.setattr(app_mod, "_require_segmenter", lambda: None)
    monkeypatch.setattr(app_mod, "_store", SimpleNamespace(get_evaluation=lambda _id: record))
    monkeypatch.setattr(app_mod, "_run_retry_unread_job", _job)

    async def _go():
        out = await app_mod.retry_unread("e1", pmcids)
        await asyncio.sleep(0)
        return out
    try:
        return asyncio.run(_go()), started
    except HTTPException as exc:
        return exc, started


def test_retry_unread_rejects_malformed_and_foreign_pmcids(monkeypatch):
    unread = [("PMC1", "upstream_error")]
    for bad in (["PMC1/../x"], ["PMC0"], ["PMC1", "nonsense"]):
        exc, started = _retry(monkeypatch, bad, unread)
        assert getattr(exc, "status_code", None) == 422 and started == []
    exc, started = _retry(monkeypatch, ["PMC999"], unread)
    assert exc.status_code == 422 and started == []
    exc, _ = _retry(monkeypatch, [f"PMC{i}" for i in range(1, 202)], unread)
    assert exc.status_code == 422


def test_retry_unread_default_targets_skip_refused_and_not_requested(monkeypatch):
    unread = [("PMC1", "upstream_error"), ("PMC2", "not_open_licence"),
              ("PMC3", "licence_unknown"), ("PMC4", "not_requested")]
    out, started = _retry(monkeypatch, None, unread)
    assert out["pmcids"] == ["PMC1"] and started == [["PMC1"]]
    # A named, valid id from the corpus is normalised and accepted.
    out, _ = _retry(monkeypatch, [" pmc4 "], unread)
    assert out["pmcids"] == ["PMC4"]
