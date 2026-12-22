"""The essentiality search takes the same publication-type option as the KER search."""

from types import SimpleNamespace

import pytest

from backend.assessment.essentiality import LiveEssentialityCollector


def _record():
    ke = SimpleNamespace(id="KE1", title="oxidative stress", role=SimpleNamespace(value="MIE"))
    return SimpleNamespace(key_events=[ke])


@pytest.mark.parametrize("types", [["Journal Article"], ["Journal Article", "Review"], None])
def test_collector_passes_article_types_to_the_search(monkeypatch, types):
    seen = {}

    def fake_search(query, **kwargs):
        seen.update(kwargs)
        raise RuntimeError("stop after the call")   # one KE failing leaves a no-data row

    monkeypatch.setattr("backend.retrieval.search_articles", fake_search)
    rows = LiveEssentialityCollector(article_types=types)(_record())
    assert seen["article_types"] == types
    assert rows[0].has_no_data


def test_collector_defaults_to_all_types(monkeypatch):
    seen = {}

    def fake_search(query, **kwargs):
        seen.update(kwargs)
        raise RuntimeError("stop")

    monkeypatch.setattr("backend.retrieval.search_articles", fake_search)
    LiveEssentialityCollector()(_record())
    assert seen["article_types"] is None
