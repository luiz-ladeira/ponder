"""TX-03. The AOP-Wiki export gate measures evidence adequacy, not retrieval.

The run these tests are written against is real: KER 31 v11 passed the old gate
with 16,749 records identified, 25 full texts read, 125 beyond the cap, 7 papers
contributing a statement, zero in-domain study records and zero human-validated
statements. ``partial`` was False, and the gate was correct about what it
measured.
"""
from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient

from backend.assessment.export_fitness import compute_export_fitness, page_block
from backend.models import (
    ConfidenceLevel, ConsiderationResult, EvaluationRecord, KERDetailLevel,
    KERStructure, KeyEventStructure,
)
from backend.models.evaluation import RunCompleteness


def _ke(i, title, wid):
    return KeyEventStructure(id=i, aop_wiki_id=wid, title=title, short_name=i,
                             description="")


def _axis(rating, *, admissible, accepted, sources):
    from backend.models.evaluation import EvidenceConfidence
    return ConsiderationResult(
        rating=rating, evidence_confidence=EvidenceConfidence.INSUFFICIENT,
        narrative="n", uncertainties="u",
        n_admissible=admissible, n_accepted=accepted, n_distinct_sources=sources)


def _record(*, accepted=0, identified=16749, retrieved=25, contributing=7,
            beyond_cap=125, study_records=None, qu_rating=ConfidenceLevel.LOW):
    rec = EvaluationRecord(
        id=str(uuid.uuid4()), ker_id="31", version=11,
        aop_wiki_snapshot_version="68d69ec06e92",
        ker_structure=KERStructure(id="k", aop_wiki_id="31", upstream_ke_id="u",
                                   downstream_ke_id="d",
                                   detail_level=KERDetailLevel.HYPOTHETICAL),
        upstream_ke=_ke("u", "Up", "1"), downstream_ke=_ke("d", "Down", "2"))
    rec.prisma_counts.update({"identified": identified,
                              "fulltext_retrieved": retrieved,
                              "with_statement": contributing})
    rec.completeness = RunCompleteness(queued=150, indexed=retrieved,
                                       contributed=contributing, unread=0,
                                       full_text_cap=60, beyond_cap=beyond_cap,
                                       retrieval_failed=0, threshold_fraction=0.05)
    rec.completeness.partial = False
    rec.tailored_bh = {
        "biological_plausibility": _axis(ConfidenceLevel.MODERATE, admissible=12,
                                         accepted=accepted, sources=3),
        "empirical_support": _axis(ConfidenceLevel.LOW, admissible=9,
                                   accepted=accepted, sources=5),
        "quantitative_understanding": _axis(qu_rating, admissible=6,
                                            accepted=accepted, sources=7),
        "overall_ker_woe": ConfidenceLevel.LOW,
        "rollup_rationale": "matrix",
    }
    rec.study_records = study_records or []
    return rec


@pytest.fixture()
def client(monkeypatch):
    """The app with its store replaced by one record.

    The app module resolves ``_store`` during start-up, so the client is entered
    as a context manager and the store is replaced afterwards. Patching before
    start-up would be overwritten by it.
    """
    import os
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
        monkeypatch.setenv("PONDER_DATA_DIR", tmp)
        import importlib

        import backend.api.app as app_module
        importlib.reload(app_module)
        with TestClient(app_module.app) as api:
            login = api.post("/auth/login", json={"email": "admin@ponder.test",
                                                  "password": "ponder-test-admin-pw"})
            assert login.status_code == 200, login.text
            api.headers.update(
                {"Authorization": f"Bearer {login.json()['token']}"})
            yield app_module, api


def _serve(app_module, record):
    """Persist the record in the running app's own store.

    Replacing ``_store`` wholesale is not enough: the request middleware resolves
    a project from the evaluation id before the handler runs, so the record has
    to exist where the middleware looks for it.
    """
    app_module._store.save_evaluation(record)
    return record


# ── the quantities ───────────────────────────────────────────────────────────

def test_read_to_identified_comes_from_prisma_counts():
    fitness = compute_export_fitness(_record()).to_dict()
    assert fitness["read_to_identified"]["identified"] == 16749
    assert fitness["read_to_identified"]["fulltext_retrieved"] == 25
    assert fitness["read_to_identified"]["ratio"] == pytest.approx(25 / 16749)
    assert fitness["read_to_identified"]["beyond_cap"] == 125


def test_per_axis_source_counts_and_validated_fraction_are_reported():
    fitness = compute_export_fitness(_record(accepted=2)).to_dict()
    by_axis = {a["axis"]: a for a in fitness["per_axis"]}
    assert by_axis["empirical_support"]["n_distinct_sources"] == 5
    assert by_axis["empirical_support"]["human_validated_fraction"] == pytest.approx(2 / 9)
    assert fitness["human_validated"]["accepted"] == 6
    assert fitness["human_validated"]["admissible"] == 27


def test_no_composite_score_is_published():
    """A single number would be ranked, thresholded and quoted. There is none."""
    fitness = compute_export_fitness(_record(accepted=1)).to_dict()
    assert fitness["composite_score"] is None
    assert "no defensible weighting" in fitness["composite_note"]


def test_partial_is_untouched_and_reported_with_its_own_meaning():
    fitness = compute_export_fitness(_record()).to_dict()
    assert fitness["partial"] is False
    assert "retrieval-failure measure" in fitness["partial_note"]


def test_it_is_a_safety_check_and_never_an_approval_status():
    fitness = compute_export_fitness(_record(accepted=4)).to_dict()
    assert fitness["may_export"] is True
    assert "never an approval status" in fitness["status_note"]
    assert "validation, endorsement or approval" in fitness["status_note"]


# ── the gate ─────────────────────────────────────────────────────────────────

def test_zero_accepted_on_any_rated_axis_refuses_the_export():
    fitness = compute_export_fitness(_record(accepted=0))
    assert fitness.may_export is False
    assert any("validated by a person" in r for r in fitness.block_reasons)


def test_aopwiki_page_route_returns_403_naming_the_reason(client, monkeypatch):
    app_module, api = client
    record = _record(accepted=0)
    _serve(app_module, record)
    response = api.get(f"/evaluation/{record.id}/aopwiki.html")
    assert response.status_code == 403
    detail = response.json()["detail"]
    assert detail["error"] == "export_refused"
    assert any("validated by a person" in r for r in detail["reasons"])
    assert detail["export_fitness"]["read_to_identified"]["identified"] == 16749


def test_aopwiki_zip_route_is_gated_on_the_same_condition(client, monkeypatch):
    app_module, api = client
    record = _record(accepted=0)
    _serve(app_module, record)
    assert api.get(f"/evaluation/{record.id}/aopwiki.zip").status_code == 403


def test_a_validated_record_exports(client, monkeypatch):
    app_module, api = client
    record = _record(accepted=3)
    _serve(app_module, record)
    assert api.get(f"/evaluation/{record.id}/aopwiki.html").status_code == 200


# ── the page block ───────────────────────────────────────────────────────────

def test_zero_in_domain_study_records_renders_an_explicit_zero():
    """Exports, and says 0. Absent is not the same claim as zero."""
    record = _record(accepted=1)
    block = "\n".join(page_block(compute_export_fitness(record)))
    assert "0 study record(s)" in block or "0 of 0" in block
    assert "applicability" in block


def test_the_block_renders_whether_or_not_the_export_proceeds():
    refused = page_block(compute_export_fitness(_record(accepted=0)))
    allowed = page_block(compute_export_fitness(_record(accepted=3)))
    for lines in (refused, allowed):
        text = "\n".join(lines)
        assert "identified record(s) were read as full text" in text
        assert "validated by a person" in text
        assert "biological plausibility" in text


def test_export_fitness_route_is_available_on_a_refused_record(client, monkeypatch):
    app_module, api = client
    record = _record(accepted=0)
    _serve(app_module, record)
    response = api.get(f"/evaluation/{record.id}/export-fitness")
    assert response.status_code == 200
    assert response.json()["export_fitness"]["may_export"] is False


def test_completeness_route_no_longer_equates_may_export_with_not_partial(
        client, monkeypatch):
    app_module, api = client
    record = _record(accepted=0)
    assert record.completeness.partial is False
    _serve(app_module, record)
    payload = api.get(f"/evaluation/{record.id}/completeness").json()
    assert payload["may_export_aopwiki"] is False
    assert payload["export_fitness"]["partial"] is False
