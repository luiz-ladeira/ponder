"""
The JATS cache is a per-session workspace in memory (full-text plan 7b): a
revision cannot overwrite the body an earlier evaluation was grounded against,
and no database table holds article text any more.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from backend.retrieval.fulltext_cache import FulltextCache
from backend.retrieval.licence import Licence
from backend.store.db import CausalityStore
from backend.store.digest import jats_digest

_BODY_V1 = (
    "<article><body><sec><p>Exposure increased receptor occupancy by 40%.</p>"
    "<p>Downstream signalling followed within 2 h.</p></sec></body></article>"
)
# The same paper, re-typeset: one paragraph rewritten, the other untouched.
_BODY_V2 = _BODY_V1.replace("40%", "42%")


class _Tick:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        self.t += 1
        return self.t


@pytest.fixture()
def space():
    return FulltextCache(clock=_Tick()).workspace("s1", "u1")


def test_digest_matches_the_corpus_digest_definition(space):
    assert space.put("PMC100", _BODY_V1, Licence.CC_BY) == jats_digest(_BODY_V1)


def test_replay_keyed_on_the_first_sha_reproduces_paragraph_text_and_offsets(space):
    sha1 = space.put("PMC100", _BODY_V1, Licence.CC_BY)
    space.put("PMC100", _BODY_V2, Licence.CC_BY)

    from backend.retrieval.jats import JatsChunker

    def _chunk(xml: str):
        return [(p.paragraph_index, p.text, p.char_count, tuple(p.sentence_offsets))
                for p in JatsChunker().chunk("PMC100", xml)]

    pinned = space.get("PMC100", sha1)
    assert pinned == _BODY_V1
    assert _chunk(pinned) == _chunk(_BODY_V1)
    assert space.get("PMC100") == _BODY_V2   # newest by default
    assert _chunk(_BODY_V2) != _chunk(_BODY_V1)


def test_a_fresh_store_has_no_pmcid_cache():
    with tempfile.TemporaryDirectory() as tmp:
        store = CausalityStore(str(Path(tmp) / "fresh.duckdb"))
        try:
            tables = {r[0] for r in store.conn.execute(
                "SELECT table_name FROM information_schema.tables").fetchall()}
            assert not tables & {"pmcid_cache", "pmcid_cache_migrated"}
        finally:
            store.close()
