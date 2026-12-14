"""NA-13, NA-22 and NH-25: what travels beside an export, and whether it closes.

* NA-13 — *all fields appear in MD, HTML and XML, and the ZIP contains
  PROVENANCE.txt.*
* NA-22 (the two clauses the Phase 4 lane left open) — *every ZIP contains the
  README*, and the XML carries ``status="proposal"`` with an origin entry for
  every field.
* NH-25 — *every ``wasDerivedFrom`` resolves to a snapshot entity and every
  ``wasGeneratedBy`` to a run fingerprint.*

All offline. No model call, no network.
"""

from __future__ import annotations

import io
import json
import zipfile
from datetime import datetime
from pathlib import Path

import pytest
from lxml import etree

from backend.agent import aop_orchestrator as orch
from backend.ingestion import AopWikiSnapshot, fetch_aop, fetch_ker
from backend.models.evaluation import (
    ConsiderationResult,
    EvaluationRecord,
    EvidenceConfidence,
    RunFingerprint,
    TailoredBHAssessment,
)
from backend.models.xsd_types import ConfidenceLevel
from backend.synthesis.aop_page import (
    build_aop_page_bundle,
    build_aop_page_html,
    build_aop_page_zip,
    build_aop_xml,
    render_aop_report,
)
from backend.synthesis.aopwiki_page import build_aopwiki_page_bundle, build_aopwiki_page_html
from backend.synthesis.export_bundle import (
    PROVENANCE_FIELDS,
    build_prov_jsonld,
    prov_dangling_references,
    provenance_facts,
    provenance_lines,
    run_fingerprint_id,
)
from backend.synthesis.report import render_report
from backend.synthesis.xml_builder import build_ker_xml

FIXTURES = Path(__file__).parent.parent / "fixtures" / "aop"


@pytest.fixture()
def snapshot():
    return AopWikiSnapshot(FIXTURES / "two_ker_aop.xml")


@pytest.fixture()
def aop_record(snapshot):
    return orch.build_record_from_structure(fetch_aop("42", snapshot), snapshot=snapshot)


def _axis(text: str, rating: str) -> ConsiderationResult:
    return ConsiderationResult(
        rating=ConfidenceLevel(rating),
        evidence_confidence=EvidenceConfidence.MODERATE,
        narrative=text, uncertainties="What is unresolved.")


@pytest.fixture()
def ker_record(aop_record, snapshot):
    link = aop_record.ker_links[0]
    return EvaluationRecord(
        id="11111111-2222-4333-8444-555555555555",
        ker_id=link.ker_id, version=1,
        aop_wiki_snapshot_version=aop_record.snapshot_version,
        ker_structure=fetch_ker(link.ker_id, snapshot),
        upstream_ke=aop_record.key_events[0].structure,
        downstream_ke=aop_record.key_events[1].structure,
        tailored_bh=TailoredBHAssessment(
            biological_plausibility=_axis("Plausibility.", "High"),
            empirical_support=_axis("Empirical.", "Moderate"),
            quantitative_understanding=_axis("Quantitative.", "Low"),
            overall_ker_woe=ConfidenceLevel.MODERATE,
            rollup_rationale="Why they combine."),
        run_fingerprint=RunFingerprint(
            llm_provider="anthropic", models={"extraction": "m-1", "verdict": "m-2"},
            code_version="0.3.0", git_commit="c74c6b7",
            recorded_at=datetime(2026, 12, 10, 9, 0, 0)),
    )


# ── NA-13: the same fields on all three surfaces ──────────────────────────────

def test_the_provenance_block_names_all_five_fields(ker_record):
    labels = [k for k, _ in provenance_lines(ker_record)]
    assert labels[:5] == ["Source", "AOP-Wiki release", "Snapshot checksum",
                          "Retrieved at", "Ponder version"]
    assert set(PROVENANCE_FIELDS) <= set(provenance_facts(ker_record))


@pytest.mark.parametrize("surface", ["md", "html", "xml"])
def test_every_provenance_field_appears_on_every_surface(ker_record, surface):
    if surface == "md":
        text = render_report(ker_record)
    elif surface == "html":
        text = build_aopwiki_page_html(ker_record)
    else:
        text = etree.tostring(build_ker_xml(ker_record), encoding="unicode")
    for label, value in provenance_lines(ker_record):
        assert label in text, f"{label} missing from {surface}"


@pytest.mark.parametrize("surface", ["md", "html"])
def test_the_aop_surfaces_carry_the_provenance_block_too(aop_record, surface):
    text = render_aop_report(aop_record) if surface == "md" else build_aop_page_html(aop_record)
    for label, _ in provenance_lines(aop_record):
        assert label in text, f"{label} missing from the AOP {surface}"


def test_the_aop_zip_contains_provenance_and_readme(aop_record):
    data = build_aop_page_zip(aop_record)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = set(z.namelist())
        assert "PROVENANCE.txt" in names
        assert "README.md" in names
        assert "origins.csv" in names
        assert "prov.jsonld" in names
        body = z.read("PROVENANCE.txt").decode()
    assert "does not write to AOP-Wiki" in body


def test_the_ker_zip_contains_provenance_and_readme(ker_record):
    bundle = build_aopwiki_page_bundle(ker_record)
    for name in ("PROVENANCE.txt", "README.md", "origins.csv", "prov.jsonld"):
        assert name in bundle, name


# ── NA-22: the README, and what the README promises is in the ZIP ────────────

@pytest.mark.parametrize("which", ["aop", "ker"])
def test_the_readme_lists_files_that_are_actually_in_the_bundle(
        aop_record, ker_record, which):
    bundle = (build_aop_page_bundle(aop_record) if which == "aop"
              else build_aopwiki_page_bundle(ker_record))
    readme = bundle["README.md"]
    for path in bundle:
        assert f"`{path}`" in readme, f"{path} is in the bundle but not in the README"


@pytest.mark.parametrize("which", ["aop", "ker"])
def test_the_readme_says_what_the_export_is_not(aop_record, ker_record, which):
    bundle = (build_aop_page_bundle(aop_record) if which == "aop"
              else build_aopwiki_page_bundle(ker_record))
    readme = bundle["README.md"]
    assert "not a submission" in readme
    assert "not an AOP-Wiki page" in readme
    assert "aopwiki.org" in readme
    for field in ("`authors`", "`point-of-contact`", "`wiki-license`"):
        assert field in readme


def test_origins_csv_has_one_header_and_one_row_per_field(aop_record):
    import csv

    bundle = build_aop_page_bundle(aop_record)
    rows = list(csv.reader(io.StringIO(bundle["origins.csv"])))
    assert rows[0] == ["field", "origin", "detail", "aop_wiki_release", "retrieved_at"]
    assert len(rows) > 10
    from backend.synthesis.aopwiki_xml import document_origins
    xml = etree.fromstring(bundle[
        f"aop_{aop_record.aop_id}_v{aop_record.version}.xml"].encode())
    in_xml = set(document_origins(xml))
    assert {r[0] for r in rows[1:]} == in_xml


def test_the_ker_xml_is_framed_as_a_proposal_with_an_origin_map(ker_record):
    root = build_ker_xml(ker_record)
    block = root.find(".//ponder-export")
    assert block is not None and block.get("status") == "proposal"
    origins = root.find(".//field-origins")
    assert origins is not None and int(origins.get("count")) > 0


# ── NH-25: the PROV-O sidecar closes ─────────────────────────────────────────

def test_the_prov_graph_has_no_dangling_reference(ker_record):
    doc = build_prov_jsonld(ker_record, artefacts={"proposal.htm": "<html></html>"})
    assert prov_dangling_references(doc) == []


def test_every_artefact_is_derived_from_the_snapshot_and_generated_by_the_run(
        aop_record):
    bundle = build_aop_page_bundle(aop_record)
    doc = json.loads(bundle["prov.jsonld"])
    nodes = {n["@id"]: n for n in doc["@graph"]}
    activities = [n for n in doc["@graph"] if "prov:Activity" in _types(n)]
    assert len(activities) == 1
    assert activities[0]["@id"] == run_fingerprint_id(aop_record)
    artefacts = [n for n in doc["@graph"]
                 if n.get("title") in bundle and n.get("wasGeneratedBy")]
    assert artefacts, "no bundle file appears in the graph"
    for node in artefacts:
        assert node["wasGeneratedBy"] == activities[0]["@id"]
        assert node["wasDerivedFrom"] in nodes
    assert prov_dangling_references(doc) == []


def test_the_snapshot_entity_is_the_root_of_derivation(aop_record):
    doc = build_prov_jsonld(aop_record)
    snap = [n for n in doc["@graph"] if "prov:Collection" in _types(n)]
    assert len(snap) == 1
    assert "not written to by ponder" in snap[0]["ponder:note"].lower()
    assert snap[0].get("wasDerivedFrom") is None


def test_a_missing_run_fingerprint_is_stated_not_invented(aop_record):
    facts = provenance_facts(aop_record)
    assert "not expert reviewed" in facts["ponder_status"]
    doc = build_prov_jsonld(aop_record)
    assert prov_dangling_references(doc) == []


def _types(node) -> list[str]:
    t = node.get("@type")
    return t if isinstance(t, list) else [t]
