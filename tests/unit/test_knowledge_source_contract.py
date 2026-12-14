"""
NA-25: the ``KnowledgeSource`` contract, run against every implementation.

OD-12 answered B and ruled federation out, so this is not a step towards
federating with another knowledge base. What it is, and what the plan's 7H is
worth without federation, is **adapter hygiene**: a protocol satisfied by one
class is a description of that class. The same suite runs here against three
implementations —

* ``aopwiki2``, the 2.x adapter, over a small XML fixture, offline;
* ``emod3-stub``, a stub 3.0 source over an EMOD-shaped JSON fixture;
* ``fake``, the in-memory source Phase 5 added for the offline assessment test —

and each one answers the same questions.

Running it the first time found two defects in the 2.x adapter, both of which
had been invisible while it was the only implementation: relationships came
back with empty endpoint ids, and AOPs came back with empty membership. Both
are fixed in this lane's diff and are pinned by the tests below.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.sources.base import (
    EntityNotFound,
    KnowledgeSource,
    SourceAop,
    SourceIdentity,
    SourceKeyEvent,
    SourceRelationship,
    available_sources,
    get_source,
)

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def _aopwiki_source():
    from backend.sources.aopwiki.adapter import AopWikiSource
    from backend.sources.aopwiki.snapshot import AopWikiSnapshot
    snapshot = AopWikiSnapshot(FIXTURES / "aopwiki" / "contract_source.xml")
    return AopWikiSource(snapshot)


def _emod_source():
    from backend.sources.emod_stub import EmodStubSource
    return EmodStubSource()


def _fake_source():
    from backend.sources.fake import FakeSource
    return FakeSource()


#: (name, factory, known key event, known relationship, known AOP).
IMPLEMENTATIONS = [
    ("aopwiki2", _aopwiki_source, "90101", "90201", "90001"),
    ("emod3-stub", _emod_source, "9101", "9201", "9001"),
    ("fake", _fake_source, "F-KE-1", "F-KER-1", "F-AOP-1"),
]

CASES = [pytest.param(case[1:], id=case[0]) for case in IMPLEMENTATIONS]


@pytest.fixture(params=CASES)
def implementation(request):
    factory, ke_id, ker_id, aop_id = request.param
    return factory(), ke_id, ker_id, aop_id


# ── the contract ─────────────────────────────────────────────────────────────

def test_it_satisfies_the_protocol(implementation):
    source, _ke, _ker, _aop = implementation
    assert isinstance(source, KnowledgeSource)
    assert isinstance(source.name, str) and source.name


def test_identity_is_complete_and_never_raises(implementation):
    source, _ke, _ker, _aop = implementation
    identity = source.source_identity()
    assert isinstance(identity, SourceIdentity)
    assert identity.name, "a source that cannot name itself records no provenance"
    assert set(identity.as_dict()) == {
        "name", "release", "content_sha256", "retrieved_at", "licence", "base_url"}


def test_a_key_event_comes_back_with_its_own_id_and_a_title(implementation):
    source, ke_id, _ker, _aop = implementation
    event = source.get_key_event(ke_id)
    assert isinstance(event, SourceKeyEvent)
    assert event.id == ke_id
    assert event.title.strip()
    assert isinstance(event.components, tuple)


def test_a_relationship_names_both_of_its_endpoints(implementation):
    """The first defect this suite found, now pinned.

    An endpoint that comes back empty makes the relationship unusable: nothing
    downstream can tell which key events it joins.
    """
    source, _ke, ker_id, _aop = implementation
    relationship = source.get_relationship(ker_id)
    assert isinstance(relationship, SourceRelationship)
    assert relationship.id == ker_id
    assert relationship.upstream_id.strip(), "upstream endpoint is empty"
    assert relationship.downstream_id.strip(), "downstream endpoint is empty"
    assert relationship.upstream_id != relationship.downstream_id


def test_both_endpoints_resolve_as_key_events(implementation):
    source, _ke, ker_id, _aop = implementation
    relationship = source.get_relationship(ker_id)
    for endpoint in (relationship.upstream_id, relationship.downstream_id):
        event = source.get_key_event(endpoint)
        assert event.title.strip()


def test_an_aop_lists_its_key_events_and_relationships(implementation):
    """The second defect this suite found, now pinned."""
    source, ke_id, ker_id, aop_id = implementation
    aop = source.get_aop(aop_id)
    assert isinstance(aop, SourceAop)
    assert aop.id == aop_id
    assert ke_id in aop.key_event_ids, "the AOP does not list its own key event"
    assert ker_id in aop.relationship_ids
    for member in aop.key_event_ids:
        assert source.get_key_event(member).title.strip()


def test_an_unknown_entity_raises_entity_not_found(implementation):
    source, _ke, _ker, _aop = implementation
    for lookup in ("get_key_event", "get_relationship", "get_aop"):
        with pytest.raises(EntityNotFound):
            getattr(source, lookup)("no-such-entity-99999999")


def test_a_lookup_is_repeatable(implementation):
    """Two calls return the same thing: a source is a reader, not a generator."""
    source, ke_id, _ker, _aop = implementation
    first, second = source.get_key_event(ke_id), source.get_key_event(ke_id)
    assert (first.id, first.title, first.description) == (
        second.id, second.title, second.description)


# ── what the stub adds, and what it does not claim ───────────────────────────

def test_the_stub_is_registered_and_selectable():
    assert "emod3-stub" in available_sources()
    assert get_source("emod3-stub").name == "emod3-stub"


def test_the_stub_never_claims_to_be_the_wiki():
    source = _emod_source()
    identity = source.source_identity()
    assert "stub" in identity.name.lower()
    assert "aopwiki" not in identity.name.lower()
    assert source.get_key_event("9101").url == ""


def test_the_stub_renders_emod_assays_into_the_methodology_field():
    """Where a 3.0 adapter has to make a choice, the stub shows the choice."""
    event = _emod_source().get_key_event("9101")
    assert "absorbance" in event.measurement_methodology
    assert event.raw["assays"][0]["detection_technology"] == "absorbance"
    assert event.raw["key_event_type"] == "MolecularInitiatingEvent"


def test_the_stub_keeps_emod_structure_the_protocol_cannot_carry():
    source = _emod_source()
    assays = source.assays_for_event("9101")
    assert [a["title"] for a in assays] == ["EMOD fixture absorbance assay"]
    assert not hasattr(KnowledgeSource, "assays_for_event"), (
        "the protocol has three lookups; a fourth would make every other "
        "source implement a method it cannot answer (OD7H-01)")


def test_the_emod_fixture_uses_emod_class_names():
    import json
    data = json.loads(
        (FIXTURES / "emod" / "emod3_source.json").read_text(encoding="utf-8"))
    inventory = json.loads(
        (FIXTURES / "emod" / "emod_names.json").read_text(encoding="utf-8"))
    for klass in ("Aop", "Event", "KeRelationship", "Assay", "Observation",
                  "TestGuideline", "Citation"):
        assert klass in data, f"the fixture has no {klass} rows"
        assert klass in inventory["classes"], f"{klass} is not an EMOD class"
    for row in data["Assay"]:
        for attribute in row:
            assert attribute in inventory["classes"]["Assay"], (
                f"Assay.{attribute} is not in the published EMOD schema")
