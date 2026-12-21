"""Shared fixtures for the provenance tests (Phase 3: NA-20, NA-21, NH-22).

The point of these fixtures is that nothing is hand-built: the snapshot is a
real AOP-Wiki XML file read through ``AopWikiSnapshot``, with the ``.meta.json``
sidecar the downloader writes beside it, so a test that asserts a release date
in a rendered page is asserting the whole path from the file to the renderer.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent.parent / "fixtures" / "aop"

#: The release the fixture snapshot claims, and the day it claims to have been
#: retrieved. Fixed values, so a rendered label can be asserted literally.
FIXTURE_RELEASE = "2026-10-01"
FIXTURE_RETRIEVED = "2026-10-26T08:00:00+00:00"
FIXTURE_URL = "https://aopwiki.org/downloads/aop-wiki-xml-2026-10-01.gz"


@pytest.fixture(autouse=True)
def no_live_reference_lookup(monkeypatch):
    """Reviewer references are looked up in Europe PMC; a test never asks the network."""
    from backend.assessment import reviewer_refs
    monkeypatch.setattr(reviewer_refs, "lookup", lambda ref: None)


@pytest.fixture()
def pinned_snapshot(tmp_path):
    """A loaded snapshot whose quarterly release and retrieval time are known."""
    from backend.ingestion import AopWikiSnapshot

    dst = tmp_path / "aop-wiki-snapshot.xml"
    shutil.copy(FIXTURES / "two_ker_aop.xml", dst)
    digest = hashlib.sha256(dst.read_bytes()).hexdigest()
    Path(str(dst) + ".meta.json").write_text(json.dumps({
        "release": FIXTURE_RELEASE,
        "url": FIXTURE_URL,
        "sha256": digest,
        "downloaded_at": FIXTURE_RETRIEVED,
    }))
    return AopWikiSnapshot(dst)


@pytest.fixture()
def wiki_ker_record(pinned_snapshot):
    """One assessed relationship, read from the pinned snapshot."""
    from backend.ingestion import fetch_ke, fetch_ker
    from backend.models.evaluation import (
        ConsiderationResult,
        EvaluationRecord,
        EvidenceConfidence,
        TailoredBHAssessment,
        TopicResult,
    )
    from backend.models.xsd_types import ConfidenceLevel

    ker = fetch_ker("1688", pinned_snapshot)
    up = fetch_ke("100", pinned_snapshot)
    dn = fetch_ke("200", pinned_snapshot)

    def consideration(rating: str) -> ConsiderationResult:
        return ConsiderationResult(
            rating=ConfidenceLevel(rating),
            evidence_confidence=EvidenceConfidence.MODERATE,
            narrative=f"Drafted in Ponder: a {rating} narrative.",
            uncertainties="What is unresolved here.",
            supporting_statement_ids=["PSSBV00001"],
        )

    return EvaluationRecord(
        id="eval-1688", ker_id="1688", version=1,
        aop_wiki_snapshot_version=pinned_snapshot.version,
        source_ref=pinned_snapshot.source_ref(),
        ker_structure=ker, upstream_ke=up, downstream_ke=dn,
        topic_results={
            "ker_description": TopicResult(
                topic_key="ker_description", kind="narrative",
                narrative="Drafted in Ponder from the retrieved literature."),
            "biological_plausibility": TopicResult(
                topic_key="biological_plausibility", kind="rated", rating=ConfidenceLevel.HIGH,
                narrative="Drafted in Ponder: mechanism is established."),
        },
        tailored_bh=TailoredBHAssessment(
            biological_plausibility=consideration("High"),
            empirical_support=consideration("Moderate"),
            quantitative_understanding=consideration("Low"),
            overall_ker_woe=ConfidenceLevel.MODERATE,
            rollup_rationale="Derived by the KER engine.",
        ),
    )


@pytest.fixture()
def wiki_aop_record(pinned_snapshot):
    """One AOP assembled from the pinned snapshot's structure."""
    from backend.agent import aop_orchestrator as orch
    from backend.ingestion import fetch_aop

    return orch.build_record_from_structure(fetch_aop("42", pinned_snapshot),
                                            snapshot=pinned_snapshot)
