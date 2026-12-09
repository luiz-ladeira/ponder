"""The abstract screen's selection is a SET in relevance rank, not a model-ordered list.

The screen is not wired into the live assessment path (it made the corpus size
non-reproducible and held it below MAX_FULL_TEXT), but the two defects fixed
here are the ones that would bite anything re-enabling it: the selection used
to come back in the order the model emitted its indices, and a repeated index
queued the same paper twice.
"""

from __future__ import annotations

import pytest

from backend.retrieval.epmc import ArticleMetadata, screen_articles_for_relevance


def _articles(n: int) -> list[ArticleMetadata]:
    return [
        ArticleMetadata(pmcid=f"PMC{i}", pmid=str(i), title=f"Paper {i}", authors=["A B"],
                        journal="J", year="2024", doi=None, abstract=f"Abstract {i}")
        for i in range(n)
    ]


class _Resp:
    def __init__(self, text): self.text = text


def _client_returning(text, monkeypatch):
    """Stub the one model call the screen makes."""
    import backend.retrieval.epmc as epmc_mod

    def _fake_gated_generate(client, **kwargs):
        return _Resp(text)

    # The function imports these lazily, so patch where they are looked up.
    monkeypatch.setitem(
        __import__("sys").modules, "google.genai",
        type("M", (), {"types": type("T", (), {"GenerateContentConfig": lambda **k: None})})(),
    )
    monkeypatch.setattr("backend.llm_concurrency.gated_generate", _fake_gated_generate,
                        raising=False)
    monkeypatch.setattr(epmc_mod, "_re", epmc_mod._re)
    return object()


def test_selection_is_returned_in_relevance_rank(monkeypatch):
    arts = _articles(10)
    client = _client_returning("[7, 1, 4]", monkeypatch)
    kept = screen_articles_for_relevance(
        arts, "up", "dn", "desc", model_client=client, max_selected=5,
    )
    # Rank order (1, 4, 7) — NOT the model's emission order (7, 1, 4).
    assert [a.pmcid for a in kept] == ["PMC1", "PMC4", "PMC7"]


def test_repeated_indices_do_not_queue_a_paper_twice(monkeypatch):
    arts = _articles(10)
    client = _client_returning("[3, 3, 5, 3]", monkeypatch)
    kept = screen_articles_for_relevance(
        arts, "up", "dn", "desc", model_client=client, max_selected=5,
    )
    assert [a.pmcid for a in kept] == ["PMC3", "PMC5"]


def test_out_of_range_indices_are_discarded(monkeypatch):
    # The pool must exceed max_selected or the screen short-circuits and
    # returns everything without calling the model at all.
    arts = _articles(10)
    client = _client_returning("[0, 99, 2]", monkeypatch)
    kept = screen_articles_for_relevance(
        arts, "up", "dn", "desc", model_client=client, max_selected=4,
    )
    assert [a.pmcid for a in kept] == ["PMC0", "PMC2"]


def test_pool_at_or_below_the_quota_is_returned_whole(monkeypatch):
    arts = _articles(4)
    kept = screen_articles_for_relevance(
        arts, "up", "dn", "desc", model_client=object(), max_selected=4,
    )
    assert [a.pmcid for a in kept] == ["PMC0", "PMC1", "PMC2", "PMC3"]
