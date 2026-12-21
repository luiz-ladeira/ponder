"""The AOP assessment screen in AOP-Wiki order 4A-4E (NH-17).

The two acceptance clauses:

* there is no AOP-wide High/Moderate/Low element \u2014 asserted over the
  payload the screen is built from, and in the frontend test over the DOM;
* every block shows the KER evaluation id and version it rests on.

Plus the properties that make those two mean something: the sections are in
the Handbook's order, a KER call is read-only here, a re-assessed KER is
flagged stale, and the independence banner is present.
"""
from __future__ import annotations

import os
import tempfile

import pytest
from fastapi.testclient import TestClient

from backend.models.aop import (
    Adjacency,
    AopEssentiality,
    AopEvaluationRecord,
    AopKerLink,
    AopKeyEvent,
    KeyEventRole,
    LinkStatus,
)
from backend.models.evaluation import EvaluationRecord, TopicResult
from backend.models.xsd_types import (
    ConfidenceLevel,
    KERStructure,
    KeyEventStructure,
)
from backend.synthesis.aop_assessment_view import (
    SECTION_ORDER,
    aop_wide_call_fields,
    build_assessment_view,
)


def _ke(ke_id, title, role, level):
    return AopKeyEvent(
        structure=KeyEventStructure(id=ke_id, title=title, short_name=title[:40],
                                    description=f"{title}.",
                                    biological_organization_level=level),
        role=role)


def _child(eval_id, ker_id, bp, es, *, version=4, ratings_stale=False):
    return EvaluationRecord(
        id=eval_id, ker_id=ker_id, version=version,
        aop_wiki_snapshot_version="test", ratings_stale=ratings_stale,
        ker_structure=KERStructure(id=ker_id, upstream_ke_id="k1",
                                   downstream_ke_id="k2"),
        upstream_ke=KeyEventStructure(id="k1", title="Up", short_name="Up",
                                      description="."),
        downstream_ke=KeyEventStructure(id="k2", title="Dn", short_name="Dn",
                                        description="."),
        topic_results={
            "biological_plausibility": TopicResult(
                topic_key="biological_plausibility", kind="rated", rating=bp,
                narrative="Established mechanism.", uncertainties="None."),
            "empirical_support": TopicResult(
                topic_key="empirical_support", kind="rated", rating=es,
                narrative="Concordant in two species.",
                uncertainties="One discordant study."),
        },
        articles_metadata=[{"pmcid": "PMC100", "title": "A study",
                            "year": "2019"}])


def _record(**kw):
    mie = _ke("k1", "Inhibition of CYP17", KeyEventRole.MIE, "Molecular")
    mid = _ke("k2", "Reduced testosterone synthesis", KeyEventRole.KE, "Cellular")
    ao = _ke("k3", "Impaired fertility", KeyEventRole.AO, "Individual")
    links = [
        AopKerLink(ker_id="1688", upstream_ke_id="k1", downstream_ke_id="k2",
                   adjacency=Adjacency.ADJACENT, evaluation_id="e1",
                   status=LinkStatus.DONE, ratings=kw.pop("ratings1", {}),
                   title="Inhibition of CYP17 leads to Reduced testosterone synthesis"),
        AopKerLink(ker_id="1689", upstream_ke_id="k2", downstream_ke_id="k3",
                   adjacency=Adjacency.ADJACENT, evaluation_id="e2",
                   status=LinkStatus.DONE,
                   title="Reduced testosterone synthesis leads to Impaired fertility"),
    ]
    return AopEvaluationRecord(
        id="aop-eval-1", aop_id="42",
        title="CYP17 inhibition leading to impaired fertility",
        key_events=[mie, mid, ao], ker_links=links,
        essentiality=AopEssentiality(confidence=ConfidenceLevel.MODERATE,
                                     rationale="Knock-down prevents the outcome.",
                                     uncertainties="One event untested."),
        **kw)


def _children(**kw):
    return {"e1": _child("e1", "1688", ConfidenceLevel.HIGH,
                         ConfidenceLevel.MODERATE, **kw),
            "e2": _child("e2", "1689", ConfidenceLevel.LOW,
                         ConfidenceLevel.LOW)}


# ── Done when 1: no AOP-wide High/Moderate/Low ───────────────────────────────

def test_the_payload_carries_no_aop_wide_confidence_call():
    view = build_assessment_view(_record(), _children())
    assert aop_wide_call_fields(view) == []


def test_the_only_rated_block_is_essentiality():
    view = build_assessment_view(_record(), _children())
    rated = [s["section"] for s in view["sections"] if s.get("rating")]
    assert rated in ([], ["4B"])
    assert view["essentiality_is_the_only_rated_topic"] is True


def test_the_summary_table_states_that_no_aggregate_is_produced():
    view = build_assessment_view(_record(), _children())
    assert "No AOP-wide confidence value" in view["tables"]["table5"]["note"]


# ── Done when 2: every block names the evaluation and version ────────────────

def test_every_section_names_the_evaluations_and_versions_it_rests_on():
    view = build_assessment_view(_record(), _children())
    assert view["sections"]
    for section in view["sections"]:
        assert section["rests_on"], section["section"]
        for entry in section["rests_on"]:
            assert entry["evaluation_id"]
            assert entry["evaluation_version"] == 4


def test_every_table_row_names_its_evaluation():
    view = build_assessment_view(_record(), _children())
    for name in ("table1", "table3", "table5"):
        for row in view["tables"][name]["rows"]:
            assert row["evaluation_id"]
            assert row["evaluation_version"] == 4


# ── the Handbook order ───────────────────────────────────────────────────────

def test_the_sections_are_the_overall_assessment_elements_only():
    view = build_assessment_view(_record(), _children())
    assert [s["section"] for s in view["sections"]] == ["4A", "4B", "4C", "4D", "4E"]
    assert [s["topic_key"] for s in view["sections"]] == [
        "aop_domain_of_applicability", "key_event_essentiality",
        "aop_weight_of_evidence", "aop_known_modulating_factors",
        "aop_quantitative_considerations"]
    assert [s["label"] for s in view["sections"]] == [
        "Domain of applicability", "Essentiality of the Key Events",
        "Evidence assessment (weight of evidence)", "Known Modulating Factors",
        "Quantitative Understanding"]
    assert [s[0] for s in SECTION_ORDER] == [s["section"] for s in view["sections"]]


def test_the_tables_sit_under_the_sections_they_belong_to():
    view = build_assessment_view(_record(), _children())
    by_section = {s["section"]: [t["id"] for t in s["tables"]]
                  for s in view["sections"]}
    assert by_section["4B"] == ["table2"]
    assert by_section["4C"] == ["table1", "table3", "table5", "table6"]
    assert by_section["4D"] == ["table7"]
    assert by_section["4A"] == []


def test_potential_applications_and_references_are_not_on_this_screen():
    view = build_assessment_view(_record(), _children())
    assert not any("references" in s for s in view["sections"])
    assert "potential_applications" not in [s["topic_key"] for s in view["sections"]]


# ── read-only calls, staleness, the banner ───────────────────────────────────

def test_ker_calls_are_read_only_on_this_screen():
    view = build_assessment_view(_record(), _children())
    assert view["ker_calls_editable_here"] is False
    for row in view["tables"]["table1"]["rows"]:
        assert row["editable"] is False


def test_a_reassessed_relationship_is_flagged_stale():
    record = _record(ratings1={"biological_plausibility": "Low"})
    view = build_assessment_view(record, _children())
    stale = view["stale_kers"]
    assert [s["ker_id"] for s in stale] == ["1688"]


def test_a_child_whose_ratings_are_stale_is_flagged_too():
    view = build_assessment_view(_record(), _children(ratings_stale=True))
    assert [s["ker_id"] for s in view["stale_kers"]] == ["1688"]


def test_nothing_is_stale_when_the_copies_agree():
    record = _record(ratings1={"biological_plausibility": "High"})
    assert build_assessment_view(record, _children())["stale_kers"] == []


def test_the_independence_banner_is_present_and_says_where_it_came_from():
    view = build_assessment_view(_record(), _children())
    assert view["banner"]["text"]
    # NH-22 (Phase 3) owns the wording of the independence statement and
    # ``test_independence_statement.py`` holds every surface to it. The
    # clause asserted here is the one that says what Ponder is not.
    assert "not part of AOP-Wiki" in view["banner"]["text"]
    assert view["banner"]["source"]


def test_the_structural_report_travels_with_the_screen():
    view = build_assessment_view(_record(), _children())
    assert view["structure"]["valid"] is True


# ── the route ────────────────────────────────────────────────────────────────

@pytest.fixture()
def client(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
        monkeypatch.setenv("PONDER_DATA_DIR", tmp)
        monkeypatch.setenv("PONDER_AUTH", "on")
        import importlib

        import backend.api.app as app_mod
        importlib.reload(app_mod)
        with TestClient(app_mod.app) as c:
            c.app_mod = app_mod               # type: ignore[attr-defined]
            yield c


def test_the_route_serves_the_screen_in_order(client):
    from backend.store.aop_db import AopStore

    r = client.post("/auth/login", json={"email": "admin@ponder.test",
                                         "password": "ponder-test-admin-pw"})
    headers = {"Authorization": f"Bearer {r.json()['token']}"}
    store = client.app_mod._store
    AopStore(store).save(_record())

    # QL-1: the route needs "read" in a project that holds the AOP, so an AOP
    # in no project is not found, even for an approved user.
    assert client.get("/aop/aop-eval-1/assessment",
                      headers=headers).status_code == 404

    from backend.store import entities_db
    admin_id = next(u["id"] for u in client.get("/admin/overview", headers=headers)
                    .json()["users"] if u["email"] == "admin@ponder.test")
    pid = client.post("/admin/projects", headers=headers,
                      json={"name": "P", "owner_id": admin_id}).json()["id"]
    entities_db.add_item_to_project(store.conn, project_id=pid, kind="aop_eval",
                                    item_id="aop-eval-1", allow_share=True)
    got = client.get("/aop/aop-eval-1/assessment", headers=headers)
    assert got.status_code == 200, got.text
    payload = got.json()
    assert [s["section"] for s in payload["sections"]] == \
        ["4A", "4B", "4C", "4D", "4E"]
    assert aop_wide_call_fields(payload) == []


def test_an_unknown_aop_is_a_404(client):
    r = client.post("/auth/login", json={"email": "admin@ponder.test",
                                         "password": "ponder-test-admin-pw"})
    headers = {"Authorization": f"Bearer {r.json()['token']}"}
    assert client.get("/aop/nope/assessment",
                      headers=headers).status_code == 404
