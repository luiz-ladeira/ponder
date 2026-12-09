"""NCBI Taxonomy resolution for taxonomic-applicability rows."""

from __future__ import annotations

import backend.retrieval.taxonomy as tx


def setup_function(_):
    tx._esearch_taxonomy.cache_clear()


def test_browser_url_format():
    assert tx.taxon_browser_url("10116") == (
        "https://www.ncbi.nlm.nih.gov/Taxonomy/Browser/wwwtax.cgi?mode=Info&id=10116")


def test_resolve_prefers_scientific_name(monkeypatch):
    seen = []
    def _fake(term, api_key):
        seen.append(term)
        return "10116" if term == "Rattus norvegicus[Scientific Name]" else None
    monkeypatch.setattr(tx, "_esearch_taxonomy", _fake)
    assert tx.resolve_taxon_id("Rattus norvegicus") == "10116"
    assert seen == ["Rattus norvegicus[Scientific Name]"]  # stopped at first hit


def test_resolve_falls_back_to_common_name(monkeypatch):
    def _fake(term, api_key):
        return "7955" if term == "zebrafish" else None  # no [Scientific Name] hit
    monkeypatch.setattr(tx, "_esearch_taxonomy", _fake)
    assert tx.resolve_taxon_id("zebrafish") == "7955"


def test_resolve_none_on_miss_and_error(monkeypatch):
    monkeypatch.setattr(tx, "_esearch_taxonomy", lambda term, api_key: None)
    assert tx.resolve_taxon_id("not a species") is None
    def _boom(term, api_key):
        raise RuntimeError("network down")
    monkeypatch.setattr(tx, "_esearch_taxonomy", _boom)
    assert tx.resolve_taxon_id("anything") is None  # best-effort, never raises
    assert tx.resolve_taxon_id("") is None           # blank short-circuits


def test_fill_taxon_ids_fills_blank_preserves_existing(monkeypatch):
    monkeypatch.setattr(tx, "resolve_taxon_id",
                        lambda name, api_key="": {"Homo sapiens": "9606"}.get(name))
    rows = [
        {"term": "Homo sapiens", "ncbi_id": None},   # resolved
        {"term": "Mus musculus", "ncbi_id": "10090"},  # preserved, not re-resolved
        {"term": "male"},                              # unresolved → left blank
    ]
    out = tx.fill_taxon_ids(rows, api_key="")
    assert out[0]["ncbi_id"] == "9606"
    assert out[0]["ncbi_url"].endswith("id=9606")
    assert out[1]["ncbi_id"] == "10090" and out[1]["ncbi_url"].endswith("id=10090")
    assert "ncbi_id" not in out[2] or not out[2].get("ncbi_id")
    assert "ncbi_url" not in out[2]
