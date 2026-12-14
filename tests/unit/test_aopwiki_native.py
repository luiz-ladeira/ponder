"""AOP-Wiki native content-negotiated JSON client tests (design §6).

All HTTP access is injected (no network in CI) via a fake ``get_json`` keyed off
captured-representative JSON fixtures.
"""

from __future__ import annotations

import pytest

from backend.sources.aopwiki import native_json as N
from backend.sources.aopwiki.snapshot import _fetch_ker_rest, _fetch_ke_rest, is_stub, fetch_ker


# ── representative native JSON fixtures ──────────────────────────────────────────

REL_JSON = {
    "id": 500, "title": "KER 500",
    "upstream_event": {"id": 100}, "downstream_event": {"id": 200},
    "adjacency": "Hypothetical", "description": "CYP17 → testosterone",
}
EVENT_100 = {"id": 100, "title": "Inhibition of CYP17", "aops": [{"id": 7}, {"id": 21}]}
EVENT_200 = {"id": 200, "title": "Decreased testosterone", "aops": [{"id": 7}]}
AOP_7 = {"id": 7, "title": "CYP17 inhibition leading to reproductive failure"}
AOP_21 = {"id": 21, "title": "Androgen receptor antagonism"}


def _fake_get(url: str):
    table = {
        "https://aopwiki.org/relationships/500.json": REL_JSON,
        "https://aopwiki.org/events/100.json": EVENT_100,
        "https://aopwiki.org/events/200.json": EVENT_200,
        "https://aopwiki.org/aops/7.json": AOP_7,
        "https://aopwiki.org/aops/21.json": AOP_21,
    }
    return table.get(url)  # None → 404-equivalent


# ── id helpers ───────────────────────────────────────────────────────────────────

def test_num_strips_prefixes():
    assert N._num("Relationship:500") == "500"
    assert N._num("KER 500") == "500"
    assert N._num("https://aopwiki.org/relationships/500") == "500"
    assert N._num("500") == "500"


# ── mappers ──────────────────────────────────────────────────────────────────────

def test_ker_from_native_json():
    ker = N.ker_from_native_json("500", REL_JSON)
    assert ker.upstream_ke_id == "100"
    assert ker.downstream_ke_id == "200"
    assert ker.detail_level.value == "Hypothetical"
    assert ker.aop_wiki_snapshot_version == "native-json"


def test_ke_from_native_json():
    ke = N.ke_from_native_json("100", EVENT_100)
    assert ke.title == "Inhibition of CYP17"
    assert ke.aop_wiki_snapshot_version == "native-json"


def test_fetch_relationship_uses_native_endpoint():
    data = N.fetch_relationship_json("500", get_json=_fake_get)
    assert data["id"] == 500


# ── aops_referencing resolution ──────────────────────────────────────────────────

def test_resolve_referencing_aops_via_native():
    rows, method = N.resolve_referencing_aops("500", get_json=_fake_get)
    ids = {r["aop_id"] for r in rows}
    assert ids == {"7", "21"}
    titles = {r["title"] for r in rows}
    assert "CYP17 inhibition leading to reproductive failure" in titles
    for r in rows:
        assert r["url"] == f"https://aopwiki.org/aops/{r['aop_id']}"
    assert "native" in method.lower()


def test_resolve_falls_back_to_sparql_when_native_empty():
    def _empty_get(url: str):
        # relationship resolves but has no linked AOPs
        if url.endswith("relationships/500.json"):
            return {"id": 500, "upstream_event": {"id": 100}}
        if url.endswith("events/100.json"):
            return {"id": 100, "title": "KE", "aops": []}
        if url.endswith("aops/9.json"):
            return {"id": 9, "title": "From SPARQL"}
        return None

    def _sparql(ker_id: str):
        return [{"aop_id": "9"}]

    rows, method = N.resolve_referencing_aops("500", get_json=_empty_get, sparql_query=_sparql)
    assert {r["aop_id"] for r in rows} == {"9"}
    assert "sparql" in method.lower()
    assert "snapshot" in method.lower()  # snapshot-lag noted


def test_resolve_handles_total_unavailability():
    def _down(url: str):
        raise RuntimeError("network down")
    rows, method = N.resolve_referencing_aops("500", get_json=_down)
    assert rows == []
    assert "no source" in method.lower() or "unreachable" in method.lower()


# ── repoint of the dead REST path ────────────────────────────────────────────────

def test_fetch_ker_rest_uses_native(monkeypatch):
    monkeypatch.setattr(N, "_default_get_json", _fake_get)
    ker = _fetch_ker_rest("500")
    assert ker.upstream_ke_id == "100"
    assert ker.aop_wiki_snapshot_version == "native-json"


def test_fetch_ke_rest_uses_native(monkeypatch):
    monkeypatch.setattr(N, "_default_get_json", _fake_get)
    ke = _fetch_ke_rest("100")
    assert ke.title == "Inhibition of CYP17"


# ── stub detection ───────────────────────────────────────────────────────────────

def test_stub_detection_and_no_network(tmp_path, monkeypatch):
    # No snapshot, native feed unreachable → stub (is_stub True). The JOB raises on
    # this; fetch_ker itself returns the stub for diagnostics.
    # Simulate the native feed being down deterministically (network-independent):
    import backend.sources.aopwiki.native_json as NN
    def _down(url: str):
        raise RuntimeError("no network")
    monkeypatch.setattr(NN, "_default_get_json", _down)
    ker = fetch_ker("nonexistent-999", None)
    assert is_stub(ker)
