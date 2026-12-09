"""
R-07: the JATS cache is content-addressed, so a revision cannot overwrite the
body an earlier evaluation was grounded against.

Before this, pmcid_cache was keyed on the PMCID alone with INSERT OR REPLACE, so
re-fetching a paper PMC had re-typeset silently replaced the text a stored
evaluation's spans point into — and PONDER_REPLAY, which raises on a cache miss,
served the replacement without complaint because a hit is a hit.
"""

from __future__ import annotations

import datetime as dt
import tempfile
from pathlib import Path

import duckdb
import pytest

from backend.store import db as store_db
from backend.store.db import CausalityStore
from backend.store.digest import jats_digest

_BODY_V1 = (
    "<article><body><sec><p>Exposure increased receptor occupancy by 40%.</p>"
    "<p>Downstream signalling followed within 2 h.</p></sec></body></article>"
)
# The same paper, re-typeset: one paragraph rewritten, the other untouched.
_BODY_V2 = (
    "<article><body><sec><p>Exposure increased receptor occupancy by 42%.</p>"
    "<p>Downstream signalling followed within 2 h.</p></sec></body></article>"
)


@pytest.fixture()
def store(tmp_path: Path):
    s = CausalityStore(str(tmp_path / "cache.duckdb"))
    yield s
    s.close()


def _utc(day: int) -> dt.datetime:
    return dt.datetime(2026, 1, day, 12, 0, tzinfo=dt.timezone.utc)


def test_two_bodies_for_one_pmcid_coexist(store):
    sha1 = store.cache_jats("PMC100", _BODY_V1, _utc(1))
    sha2 = store.cache_jats("PMC100", _BODY_V2, _utc(2))
    assert sha1 != sha2
    rows = store.conn.execute(
        "SELECT count(*) FROM pmcid_cache WHERE pmcid='PMC100'").fetchone()
    assert rows[0] == 2, "the second fetch replaced the first instead of adding a revision"
    assert {r["jats_sha256"] for r in store.list_jats_revisions("PMC100")} == {sha1, sha2}


def test_fetch_by_sha_returns_that_revision_and_default_is_newest(store):
    sha1 = store.cache_jats("PMC100", _BODY_V1, _utc(1))
    sha2 = store.cache_jats("PMC100", _BODY_V2, _utc(2))
    assert store.get_cached_jats("PMC100", sha1) == _BODY_V1
    assert store.get_cached_jats("PMC100", sha2) == _BODY_V2
    assert store.get_cached_jats("PMC100") == _BODY_V2       # newest by default
    assert store.get_cached_jats("PMC100", "0" * 64) is None  # unknown revision


def test_digest_matches_the_corpus_digest_definition(store):
    """The cache's key and EvaluationRecord.corpus_digest are the same hash."""
    sha = store.cache_jats("PMC100", _BODY_V1, _utc(1))
    assert sha == jats_digest(_BODY_V1)
    from backend.retrieval import fulltext as ft
    assert ft.jats_digest is jats_digest


def test_replay_keyed_on_the_first_sha_reproduces_paragraph_text_and_offsets(store):
    """A replay pinned to the first revision reads the first revision's text.

    The offsets matter as much as the text: a stored span names a paragraph
    index and a sentence offset range inside that paragraph, so a re-typeset
    body can leave a span pointing at text its claim never came from. Chunking
    both revisions shows the replay reproducing the original paragraph text and
    offsets rather than today's.
    """
    sha1 = store.cache_jats("PMC100", _BODY_V1, _utc(1))
    store.cache_jats("PMC100", _BODY_V2, _utc(2))

    from backend.retrieval.epmc import EpmcClient
    from backend.retrieval.jats import JatsChunker

    def _chunk(xml: str):
        return [
            (p.paragraph_index, p.text, p.char_count, tuple(p.sentence_offsets))
            for p in JatsChunker().chunk("PMC100", xml)
        ]

    pinned = EpmcClient(store=store).fetch_fulltext_xml("PMC100", pinned_sha=sha1)
    assert pinned == _BODY_V1
    assert _chunk(pinned) == _chunk(_BODY_V1)
    # And the unpinned fetch is the current body, which is NOT the same text.
    assert EpmcClient(store=store).fetch_fulltext_xml("PMC100") == _BODY_V2
    assert _chunk(_BODY_V2) != _chunk(_BODY_V1)


def test_replay_raises_when_the_pinned_revision_is_absent(store, monkeypatch):
    store.cache_jats("PMC100", _BODY_V2, _utc(2))
    monkeypatch.setenv("PONDER_REPLAY", "1")
    from backend.retrieval.epmc import EpmcClient, ReplayCacheMiss
    with pytest.raises(ReplayCacheMiss):
        EpmcClient(store=store).fetch_fulltext_xml("PMC100", pinned_sha=jats_digest(_BODY_V1))


# ── migration of a database created before the re-key ─────────────────────────

def test_existing_rows_are_backfilled_by_hashing_in_place():
    with tempfile.TemporaryDirectory() as tmp:
        path = str(Path(tmp) / "legacy.duckdb")
        conn = duckdb.connect(path)
        conn.execute(
            "CREATE TABLE pmcid_cache (pmcid VARCHAR PRIMARY KEY, "
            "jats_xml VARCHAR NOT NULL, fetched_at TIMESTAMPTZ NOT NULL)"
        )
        conn.execute("INSERT INTO pmcid_cache VALUES ('PMC7', ?, now())", [_BODY_V1])
        conn.close()

        store = CausalityStore(path)
        try:
            cols = store_db._table_columns(store.conn, "pmcid_cache")
            assert "jats_sha256" in cols
            row = store.conn.execute(
                "SELECT jats_sha256, jats_xml FROM pmcid_cache WHERE pmcid='PMC7'"
            ).fetchone()
            assert row[0] == jats_digest(_BODY_V1)   # hashed, not invented
            assert row[1] == _BODY_V1                # body preserved verbatim
            # And the re-keyed table now accepts a second revision.
            store.cache_jats("PMC7", _BODY_V2, _utc(3))
            assert len(store.list_jats_revisions("PMC7")) == 2
        finally:
            store.close()
