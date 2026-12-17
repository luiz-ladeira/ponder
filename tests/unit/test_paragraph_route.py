"""GET /evaluation/{id}/paragraph: the sentences around a cited quote.

The text comes from the caller's session cache only. A member gets the sentences
with the cited ones marked, an outsider is refused, a paragraph nobody cited or a
text that has left the cache is a 404, and a paper whose licence does not allow
verbatim release returns only the cited sentences and one neighbour each side.
"""
from __future__ import annotations

import pytest

from backend.models.evaluation import PassageSpan, StatementStatus
from backend.retrieval.jats import JatsChunker
from backend.retrieval.licence import Licence
from tests.unit.test_project_privacy import world  # noqa: F401  (fixture)
from tests.unit.test_statement_bank import _record, _stmt

SENTENCES = ["First sentence of the paragraph is here.",
             "Second sentence sets the scene for the work.",
             "Inhibition of X lowered Y in treated animals.",
             "Fourth sentence reports a later time point.",
             "Fifth sentence closes the paragraph for good."]
QUOTE = SENTENCES[2]
XML = ("<article><body><sec><title>Results</title><p>" + " ".join(SENTENCES)
       + "</p></sec></body></article>")


class _Workspace:
    def __init__(self, xml, licence):
        self._xml, self._licence = xml, licence

    def get(self, pmcid):
        return self._xml

    def licence(self, pmcid):
        return self._licence


def _store_evaluation(world):
    para = JatsChunker().chunk("PMC1", XML)[0]
    stmt = _stmt("EV-P", pmcid="PMC1")
    stmt.status = StatementStatus.PENDING
    stmt.span = PassageSpan(pmcid="PMC1", section_xpath=para.section_xpath,
                            paragraph_index=para.paragraph_index, char_start=0,
                            char_end=len(QUOTE), verbatim_quote=QUOTE)
    world["store"].save_evaluation(_record("EV-P", "1688", statements=[stmt]),
                                   project_id=world["pid"])
    return para.paragraph_index


def _ask(world, headers, index, pmcid="PMC1"):
    return world["c"].get("/evaluation/EV-P/paragraph", headers=headers,
                          params={"pmcid": pmcid, "paragraph_index": index})


def _cache(monkeypatch, world, xml, licence=Licence.CC_BY):
    monkeypatch.setattr(world["app"].fulltext_cache, "workspace_for",
                        lambda *_a, **_k: _Workspace(xml, licence) if xml else None)


def test_a_member_gets_every_sentence_with_the_cited_one_marked(world, monkeypatch):
    idx = _store_evaluation(world)
    _cache(monkeypatch, world, XML)
    r = _ask(world, world["owner"], idx)
    assert r.status_code == 200, r.text
    body = r.json()
    assert [s["text"] for s in body["sentences"]] == SENTENCES
    assert (body["cited_first"], body["cited_last"]) == (2, 2)


def test_a_restricted_licence_returns_the_cited_sentence_and_one_neighbour_each_side(
        world, monkeypatch):
    sentences = SENTENCES + ["Sixth sentence is far away.", "Seventh is further still."]
    xml = XML.replace(SENTENCES[-1], " ".join(sentences[4:]))
    idx = _store_evaluation(world)
    _cache(monkeypatch, world, xml, Licence.CC_BY_ND)
    body = _ask(world, world["owner"], idx).json()
    assert [s["text"] for s in body["sentences"]] == SENTENCES[1:4]
    assert [s["index"] for s in body["sentences"]] == [1, 2, 3]


def test_an_outsider_is_refused(world, monkeypatch):
    idx = _store_evaluation(world)
    _cache(monkeypatch, world, XML)
    assert _ask(world, world["outsider"], idx).status_code in (403, 404)


def test_text_that_has_left_the_cache_is_a_404_with_a_clear_message(world, monkeypatch):
    idx = _store_evaluation(world)
    _cache(monkeypatch, world, None)
    r = _ask(world, world["owner"], idx)
    assert r.status_code == 404
    assert r.json()["detail"] == (
        "Neighbouring sentences are not available for this paper any more.")


def test_a_paragraph_the_assessment_does_not_cite_is_a_404(world, monkeypatch):
    idx = _store_evaluation(world)
    _cache(monkeypatch, world, XML)
    assert _ask(world, world["owner"], idx + 5).status_code == 404
    assert _ask(world, world["owner"], idx, pmcid="PMC2").status_code == 404
