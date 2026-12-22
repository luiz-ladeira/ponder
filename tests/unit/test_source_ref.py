"""NA-20: a ``SourceRef`` on every derived record, and the snapshot register.

Three things are asserted, in the order the tracker states them: a new record
carries every field, a legacy record renders the "snapshot checksum not
recorded" sentence, and exporting a stub-based record is refused.
"""

from __future__ import annotations

import duckdb
import pytest

from backend.ingestion import fetch_ke, fetch_ker, is_stub
from backend.sources import snapshot_releases
from backend.sources.source_ref import (
    LEGACY_CHECKSUM_NOTE,
    SourceKind,
    SourceRef,
    StubNotExportable,
)
from backend.synthesis.source_labels import label_text
from tests.unit.conftest import FIXTURE_RELEASE, FIXTURE_RETRIEVED, FIXTURE_URL

#: The five facts NA-20 requires on every derived record.
REQUIRED = ("release_date", "sha256", "source", "platform_version", "retrieved_at")


# ── a new record carries every field ─────────────────────────────────────────

def test_a_record_read_from_a_snapshot_carries_all_five_fields(pinned_snapshot):
    ker = fetch_ker("1688", pinned_snapshot)
    ref = ker.source_ref
    assert ref is not None, "a structure read from a snapshot carries its source"
    for field in REQUIRED:
        assert getattr(ref, field), f"{field} is empty on a freshly read record"
    assert ref.source is SourceKind.AOPWIKI_SNAPSHOT
    assert ref.release_date == FIXTURE_RELEASE
    assert ref.sha256 == pinned_snapshot.sha256
    assert len(ref.sha256) == 64, "the full digest is kept, not the 12-char id"
    assert ref.retrieved_at.isoformat() == FIXTURE_RETRIEVED
    assert ref.source_url == FIXTURE_URL


def test_key_events_and_the_aop_carry_the_same_block(pinned_snapshot, wiki_aop_record):
    ke = fetch_ke("100", pinned_snapshot)
    assert ke.source_ref is not None and ke.source_ref.sha256 == pinned_snapshot.sha256
    assert wiki_aop_record.source_ref is not None
    assert wiki_aop_record.source_ref.release_date == FIXTURE_RELEASE
    assert all(k.structure.source_ref is not None
               for k in wiki_aop_record.key_events), \
        "every key event in the AOP carries its own provenance"


def test_the_wiki_and_ponder_statuses_are_two_fields_and_stay_two(pinned_snapshot):
    ref = pinned_snapshot.source_ref()
    wiki, ponder = ref.wiki_status, ref.ponder_status
    assert wiki is not ponder
    assert "wiki status" in label_text(ref) and "Ponder status" in label_text(ref)
    dumped = ref.model_dump()
    assert isinstance(dumped["wiki_status"], dict)
    assert isinstance(dumped["ponder_status"], dict)


# ── a legacy record says the checksum was not recorded ───────────────────────

def test_a_legacy_record_renders_the_not_recorded_sentence():
    ref = SourceRef.legacy("abc123def456")
    assert ref.is_legacy
    assert ref.checksum_display() == LEGACY_CHECKSUM_NOTE
    assert LEGACY_CHECKSUM_NOTE in label_text(ref)
    assert ref.legacy_content_id == "abc123def456", \
        "the old content id is kept, but never presented as a checksum"


def test_a_record_with_no_block_at_all_renders_the_same_sentence():
    class Row:  # a row stored before the field existed
        source_ref = None

    assert LEGACY_CHECKSUM_NOTE in label_text(Row())


# ── a stub cannot be exported ────────────────────────────────────────────────

def test_a_stub_structure_is_marked_as_one(monkeypatch):
    def fail(_):
        raise RuntimeError("no network in the test environment")

    monkeypatch.setattr("backend.sources.aopwiki.snapshot._fetch_ker_rest", fail)
    ker = fetch_ker("999999", None)
    assert is_stub(ker)
    assert ker.source_ref is not None and ker.source_ref.is_stub
    assert not ker.source_ref.exportable()


# ── the snapshot_releases table ──────────────────────────────────────────────

def test_the_register_resolves_a_checksum_a_record_quotes(pinned_snapshot):
    conn = duckdb.connect()
    ref = pinned_snapshot.source_ref()
    assert snapshot_releases.register(
        conn, ref, file_bytes=pinned_snapshot.path.stat().st_size,
        counts=pinned_snapshot.entity_counts()) is True
    assert snapshot_releases.register(conn, ref) is False, "registered once only"

    found = snapshot_releases.lookup(conn, ref.sha256)
    assert found is not None and found.release_date == FIXTURE_RELEASE
    rows = snapshot_releases.known_releases(conn)
    assert len(rows) == 1
    assert rows[0]["n_key_events"] == 3 and rows[0]["n_relationships"] == 2
    assert snapshot_releases.lookup(conn, "not-a-digest") is None
