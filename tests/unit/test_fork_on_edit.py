"""NH-11 (OD-14): editing an AOP-Wiki entity forks it.

The fork carries ``derived_from=<wiki id>``, a new GUID, ``source=Other`` and
the note "proposed revision of Event N (snapshot X)". The tracker's acceptance
criterion is the last line: the ingested structure stays byte-identical.
"""

from __future__ import annotations

from lxml import etree

from backend.ingestion import fetch_ke, fetch_ker
from backend.sources.forking import (
    FORK_SOURCE, fork_key_event, fork_note, fork_relationship, is_fork,
)
from backend.sources.identifiers import EntityKind, format_local_id, guid_for
from backend.sources.source_ref import SourceKind
from tests.unit.conftest import FIXTURE_RELEASE

LOCAL_KE = format_local_id(EntityKind.KEY_EVENT, 1)
LOCAL_KER = format_local_id(EntityKind.RELATIONSHIP, 1)


def test_the_ingested_structure_stays_byte_identical(pinned_snapshot):
    """The acceptance criterion. Serialise, fork, edit the fork, compare."""
    ke = fetch_ke("100", pinned_snapshot)
    before = ke.model_dump_json()

    forked = fork_key_event(ke, local_id=LOCAL_KE, by="L. Ladeira")
    forked.title = "A revised title the user typed"
    forked.description = "Revised description."

    assert ke.model_dump_json() == before, "the fork edited the ingested structure"
    assert ke.model_dump_json().encode() == before.encode()
    assert fetch_ke("100", pinned_snapshot).model_dump_json() == before, \
        "re-reading the snapshot gives the same bytes after a fork"


def test_the_fork_carries_derived_from_a_new_guid_and_source_other(pinned_snapshot):
    ke = fetch_ke("100", pinned_snapshot)
    forked = fork_key_event(ke, local_id=LOCAL_KE, by="L. Ladeira")

    assert is_fork(forked)
    assert forked.source_ref.source is SourceKind.PONDER_FORK
    assert forked.source_ref.derived_from == "100"
    assert forked.source == FORK_SOURCE == "Other"
    assert forked.id == guid_for(LOCAL_KE) != ke.id, "a new GUID, not the wiki's"
    assert forked.aop_wiki_id is None, "a fork carries no AOP-Wiki number"
    assert forked.source_internal_id == LOCAL_KE
    assert forked.uri == "urn:ponder:ke:PK0001"


def test_the_fork_keeps_the_snapshot_it_was_forked_from(pinned_snapshot):
    ke = fetch_ke("100", pinned_snapshot)
    forked = fork_key_event(ke, local_id=LOCAL_KE)
    assert forked.source_ref.sha256 == pinned_snapshot.sha256
    assert forked.source_ref.release_date == FIXTURE_RELEASE


def test_the_vendor_note_names_the_entity_and_the_snapshot(pinned_snapshot):
    ke = fetch_ke("100", pinned_snapshot)
    forked = fork_key_event(ke, local_id=LOCAL_KE)
    assert fork_note(forked) == (
        f"proposed revision of Event 100 (snapshot {FIXTURE_RELEASE})")

    ker = fetch_ker("1688", pinned_snapshot)
    forked_ker = fork_relationship(ker, local_id=LOCAL_KER)
    assert fork_note(forked_ker) == (
        f"proposed revision of Relationship 1688 (snapshot {FIXTURE_RELEASE})")


def test_the_note_travels_into_the_xml_export(wiki_ker_record, pinned_snapshot):
    from backend.synthesis.xml_builder import build_ker_xml

    forked = fork_key_event(wiki_ker_record.upstream_ke, local_id=LOCAL_KE)
    wiki_ker_record.upstream_ke = forked
    xml = etree.tostring(build_ker_xml(wiki_ker_record), encoding="unicode")
    assert "proposed revision of Event 100" in xml
    assert 'derived-from="100"' in xml
    assert "ponder-fork" in xml


def test_a_fork_of_a_legacy_structure_still_says_what_it_proposes():
    """A structure with no provenance block can still be forked; the note says
    the snapshot was not recorded rather than inventing one."""
    from backend.models.xsd_types import KeyEventStructure

    legacy = KeyEventStructure(id="386", aop_wiki_id="386", title="t",
                               short_name="s", description="d")
    forked = fork_key_event(legacy, local_id=LOCAL_KE)
    assert fork_note(forked) == (
        "proposed revision of Event 386 (snapshot snapshot not recorded)")
