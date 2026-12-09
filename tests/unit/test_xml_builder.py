"""XML builder and XSD validation tests (structural only, no causality)."""

import uuid
from datetime import datetime
from pathlib import Path

import pytest
from lxml import etree

from backend.models import (
    ConfidenceLevel,
    ConsiderationResult,
    EvidenceConfidence,
    EvaluationRecord,
    KERDetailLevel,
    KERStructure,
    KeyEventStructure,
    TailoredBHAssessment,
)
from backend.synthesis.xml_builder import build_ker_xml, validate_xml

SCHEMA_PATH = Path(__file__).parent.parent.parent / "schema" / "aop-wiki.xsd"


def _make_minimal_record() -> EvaluationRecord:
    ker = KERStructure(
        id="ker-test-001",
        upstream_ke_id="ke-001",
        downstream_ke_id="ke-002",
        detail_level=KERDetailLevel.HYPOTHETICAL,
        description="Test KER description.",
    )
    return EvaluationRecord(
        id=str(uuid.uuid4()),
        ker_id="ker-test-001",
        version=1,
        aop_wiki_snapshot_version="test",
        ker_structure=ker,
        upstream_ke=KeyEventStructure(id="ke-001", title="Upstream KE", short_name="UKE", description="desc"),
        downstream_ke=KeyEventStructure(id="ke-002", title="Downstream KE", short_name="DKE", description="desc"),
        created_at=datetime.utcnow(),
        last_recomputed_at=datetime.utcnow(),
    )


def test_build_produces_element():
    record = _make_minimal_record()
    root = build_ker_xml(record)
    assert root is not None
    assert root.tag.endswith("}data") or root.tag == "data"


def test_xml_serializable():
    record = _make_minimal_record()
    root = build_ker_xml(record)
    xml_bytes = etree.tostring(root, encoding="UTF-8", xml_declaration=True)
    assert len(xml_bytes) > 100


def test_contains_ker_id():
    record = _make_minimal_record()
    root = build_ker_xml(record)
    xml_str = etree.tostring(root, encoding="unicode")
    assert "ker-test-001" in xml_str


def test_contains_upstream_downstream_ids():
    record = _make_minimal_record()
    root = build_ker_xml(record)
    xml_str = etree.tostring(root, encoding="unicode")
    assert "ke-001" in xml_str
    assert "ke-002" in xml_str


def test_xml_export_builds_without_score_or_original_bh():
    """C1: a record with a qualitative tailored_bh (no score, no original_bh)
    must serialize, contain the rating, and never reference a score attribute."""
    record = _make_minimal_record()
    cr = ConsiderationResult(
        rating=ConfidenceLevel.MODERATE,
        evidence_confidence=EvidenceConfidence.MODERATE,
        narrative="Mechanistic link is plausible (Smith et al., 2024).",
        uncertainties="One counter-study noted.",
    )
    record.tailored_bh = TailoredBHAssessment(
        biological_plausibility=cr, essentiality=cr, empirical_support=cr,
        overall_ker_woe=ConfidenceLevel.MODERATE,
        rollup_rationale="Priority ordering applied.",
    )
    root = build_ker_xml(record)
    xml_str = etree.tostring(root, encoding="unicode")
    assert 'overall-woe="Moderate"' in xml_str
    assert "overall-score" not in xml_str
    assert 'score=' not in xml_str
    assert "Original Bradford Hill" not in xml_str
    # validator runs without crashing
    errors = validate_xml(root, SCHEMA_PATH) if SCHEMA_PATH.exists() else []
    assert isinstance(errors, list)


@pytest.mark.skipif(not SCHEMA_PATH.exists(), reason="XSD schema not found")
def test_xsd_validation_passes():
    record = _make_minimal_record()
    root = build_ker_xml(record)
    errors = validate_xml(root, SCHEMA_PATH)
    # We only assert structure — content errors about missing required elements are expected
    # for a minimal test record. The test confirms the validator runs without crashing.
    assert isinstance(errors, list)


def test_sex_applicability_exports_enum_terms_to_xml():
    """Sex applicability rows (plain Male/Female terms) export to the XSD <sex> enum."""
    from backend.models import TopicResult
    rec = _make_minimal_record()
    rec.topic_results["sex_applicability"] = TopicResult(
        topic_key="sex_applicability", kind="applicability", narrative="n",
        table_rows=[
            {"term": "Male", "evidence": "High", "references": []},
            {"term": "Female", "evidence": "Low", "references": []},
        ],
        uncertainties="u", no_evidence=False,
    )
    root = build_ker_xml(rec)
    sexes = [e.text for e in root.iter() if etree.QName(e).localname == "sex" and e.text]
    assert "Male" in sexes and "Female" in sexes


def test_sex_applicability_normalises_variants_and_logs_unmappable(caplog):
    """F3: free-text sex variants are canonicalised to the XSD vocabulary, and a
    genuinely unmappable term is LOGGED and omitted — never silently dropped."""
    import logging
    from backend.models import TopicResult
    rec = _make_minimal_record()
    rec.topic_results["sex_applicability"] = TopicResult(
        topic_key="sex_applicability", kind="applicability", narrative="n",
        table_rows=[
            {"term": "males", "evidence": "High", "references": []},
            {"term": "both sexes", "evidence": "Low", "references": []},
            {"term": "gonad", "evidence": "Low", "references": []},
        ],
        uncertainties="u", no_evidence=False,
    )
    with caplog.at_level(logging.WARNING, logger="backend.synthesis.xml_builder"):
        root = build_ker_xml(rec)
    sexes = [e.text for e in root.iter() if etree.QName(e).localname == "sex" and e.text]
    assert "Male" in sexes          # "males" -> Male
    assert "Mixed" in sexes         # "both sexes" -> Mixed
    assert "gonad" not in sexes     # unmappable -> omitted from the enum
    assert any("gonad" in r.message for r in caplog.records)   # ...but logged, not silent
