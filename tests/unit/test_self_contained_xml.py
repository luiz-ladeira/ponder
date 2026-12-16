"""NA-12 and NA-22: the export is one self-contained document, framed as a proposal.

Three clauses from the tracker are tested here, each as its own function:

* exporting and then re-ingesting reproduces the fields;
* XSD validation passes;
* every ``key-event-id`` resolves within the same document.

and two from NA-22, which the Phase 4 lane left open:

* the ``vendor-specific`` block carries ``status="proposal"``;
* there is an origin entry for every field written.

Everything runs offline against the committed two-KER fixture. Nothing here
contacts AOP-Wiki, and nothing calls a model.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from lxml import etree

from backend.agent import aop_orchestrator as orch
from backend.ingestion import AopWikiSnapshot, fetch_aop, fetch_ke, fetch_ker
from backend.synthesis.aop_page import build_aop_xml, validate_aop_xml
from backend.synthesis.aopwiki_xml import (
    DOCUMENT_ORDER,
    Origin,
    OriginMap,
    build_key_event_element,
    document_origins,
    is_guid,
    unmapped_fields,
    unresolved_key_event_ids,
)

FIXTURES = Path(__file__).parent.parent / "fixtures" / "aop"
_NS = {"a": "http://www.aopkb.org/aop-xml"}


@pytest.fixture()
def snapshot():
    return AopWikiSnapshot(FIXTURES / "two_ker_aop.xml")


@pytest.fixture()
def record(snapshot):
    return orch.build_record_from_structure(fetch_aop("42", snapshot), snapshot=snapshot)


@pytest.fixture()
def document(record):
    return build_aop_xml(record)


# ── the document ──────────────────────────────────────────────────────────────

def test_xsd_validation_passes(document):
    assert validate_aop_xml(document) == []


def test_every_key_event_id_resolves_in_the_same_document(document):
    """The clause the old export failed: its GUIDs pointed at nothing."""
    assert unresolved_key_event_ids(document) == []


def test_the_document_defines_one_entity_per_key_event_and_relationship(record, document):
    kes = document.findall("a:key-event", _NS)
    kers = document.findall("a:key-event-relationship", _NS)
    assert len(kes) == len(record.key_events)
    assert len(kers) == len(record.ker_links)
    assert all(is_guid(el.get("id")) for el in kes + kers)


def test_children_follow_the_xsd_sequence(document):
    seen = [etree.QName(el).localname for el in document]
    order = [DOCUMENT_ORDER.index(tag) for tag in seen if tag in DOCUMENT_ORDER]
    assert order == sorted(order), seen
    assert etree.QName(document[-1]).localname == "vendor-specific"


def test_exactly_one_vendor_specific_block(document):
    """The XSD allows one. Two builders each emitting their own would be invalid."""
    assert len(document.findall("a:vendor-specific", _NS)) == 1


# ── round trip ────────────────────────────────────────────────────────────────

def _reingest(document, tmp_path: Path) -> AopWikiSnapshot:
    out = tmp_path / "exported.xml"
    etree.ElementTree(document).write(str(out), encoding="UTF-8",
                                      xml_declaration=True, pretty_print=True)
    return AopWikiSnapshot(out)


def test_reingesting_the_export_reproduces_the_key_event_fields(
        record, document, snapshot, tmp_path):
    again = _reingest(document, tmp_path)
    for ke in record.key_events:
        guid = ke.structure.id
        back = fetch_ke(guid, again)
        assert back.title == ke.structure.title
        assert back.short_name == ke.structure.short_name
        assert back.description == ke.structure.description
        assert back.measurement_methodology == ke.structure.measurement_methodology
        assert (back.biological_organization_level
                == ke.structure.biological_organization_level)


def test_reingesting_the_export_reproduces_the_relationship_endpoints(
        record, document, tmp_path):
    again = _reingest(document, tmp_path)
    kes = {el.get("id") for el in document.findall("a:key-event", _NS)}
    for el in document.findall("a:key-event-relationship", _NS):
        back = fetch_ker(el.get("id"), again)
        assert back.upstream_ke_id in kes
        assert back.downstream_ke_id in kes
        assert back.detail_level is not None


def test_a_reingested_relationship_keeps_its_rated_axes(record, snapshot, tmp_path):
    """NA-12: per-axis rationales go in ``weight-of-evidence/*``."""
    from backend.models.evaluation import (
        ConsiderationResult, EvaluationRecord, EvidenceConfidence,
        TailoredBHAssessment,
    )
    from backend.models.xsd_types import ConfidenceLevel

    def _axis(text: str, rating: str) -> ConsiderationResult:
        return ConsiderationResult(
            rating=ConfidenceLevel(rating),
            evidence_confidence=EvidenceConfidence.MODERATE,
            narrative=text, uncertainties="What is unresolved.")

    link = record.ker_links[0]
    child = EvaluationRecord(
        id="eval-x", ker_id=link.ker_id, version=1,
        aop_wiki_snapshot_version=record.snapshot_version,
        ker_structure=fetch_ker(link.ker_id, snapshot),
        upstream_ke=record.key_events[0].structure,
        downstream_ke=record.key_events[1].structure,
        tailored_bh=TailoredBHAssessment(
            biological_plausibility=_axis("The plausibility narrative.", "High"),
            empirical_support=_axis("The empirical narrative.", "Moderate"),
            quantitative_understanding=_axis("The quantitative narrative.", "Low"),
            overall_ker_woe=ConfidenceLevel.MODERATE,
            rollup_rationale="Why those three combine as they do."),
    )
    doc = build_aop_xml(record, children={link.ker_id: child})
    assert validate_aop_xml(doc) == []
    again = _reingest(doc, tmp_path)
    el = next(e for e in doc.findall("a:key-event-relationship", _NS)
              if e.find("a:weight-of-evidence", _NS) is not None)
    # AOP-Wiki ratings never serve (fetch_ker blanks them); the document itself
    # still carries them, which is what this re-ingest check reads.
    from backend.sources.aopwiki.snapshot import _parse_ker
    assert fetch_ker(el.get("id"), again).weight_of_evidence is None
    back = _parse_ker(again.find_ker(el.get("id")), again.version,
                      again._taxonomy_map, source_ref=again.source_ref())
    assert back.weight_of_evidence is not None
    assert back.weight_of_evidence.biological_plausibility == "The plausibility narrative."
    assert back.weight_of_evidence.emperical_support_linkage == "The empirical narrative."
    assert back.quantitative_understanding.description == "The quantitative narrative."


# ── NA-22: the framing ────────────────────────────────────────────────────────

def test_the_vendor_block_says_this_is_a_proposal(document):
    block = document.find(".//ponder-export")
    assert block is not None
    assert block.get("status") == "proposal"
    assert block.get("writes-to-aop-wiki") == "false"
    assert "does not write to AOP-Wiki" in block.findtext("export-status")


def test_every_field_written_has_an_origin_entry(document):
    origins = OriginMap()
    origins.rows = [
        {"field": path, "origin": origin, "detail": "", "release": "", "retrieved": ""}
        for path, origin in document_origins(document).items()
    ]
    assert origins.rows, "the document carries no origin map at all"
    assert unmapped_fields(document, origins) == []


def test_the_three_submitter_fields_are_declared_not_transferred(document):
    origins = document_origins(document)
    declared = {path.rsplit("/", 1)[-1]: origin for path, origin in origins.items()}
    for field in ("authors", "point-of-contact", "wiki-license"):
        assert declared.get(field) == Origin.NOT_TRANSFERRED, field


def test_an_origin_is_one_of_the_five_known_values(document):
    assert set(document_origins(document).values()) <= set(Origin.ALL)


# ── NA-12: a Ponder-minted entity never claims to be an AOP-Wiki record ───────

def test_a_user_authored_key_event_exports_as_source_other():
    from backend.models.xsd_types import KeyEventStructure

    ke = KeyEventStructure(id="custom-ke:x", title="An event a user entered",
                           short_name="user event", description="Why it is here.",
                           origin="custom")
    holder = etree.Element("{http://www.aopkb.org/aop-xml}holder")
    origins = OriginMap()
    el = build_key_event_element(holder, ke, origins=origins)
    assert el.findtext("a:source", namespaces=_NS) == "Other"
    assert el.findtext("a:source-internal-id", namespaces=_NS) == "custom-ke:x"
    assert el.findtext("a:uri", namespaces=_NS).startswith("urn:ponder:")
    assert is_guid(el.get("id"))


def test_the_same_entity_exports_under_the_same_guid_every_time(record):
    first = build_aop_xml(record)
    second = build_aop_xml(record)
    ids = lambda d: [el.get("id") for el in d.findall("a:key-event", _NS)]  # noqa: E731
    assert ids(first) == ids(second)
