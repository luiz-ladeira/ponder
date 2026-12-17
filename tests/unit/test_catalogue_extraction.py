"""
Catalogue phases 3 to 5: extraction from papers, curation, coverage, export.

No network: the model is a stub that returns a canned reply, and the paper text is
a handful of fake paragraphs. What runs is Ponder's own logic: verbatim quote
checks, the licence gate, drafts, the reviewer's decision, coverage arithmetic and
the licence cut on export.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from backend.api import catalogue_routes
from backend.api.catalogue_routes import make_catalogue_router
from backend.catalogue import coverage as coverage_view
from backend.catalogue import curation
from backend.catalogue import methods as m
from backend.catalogue import paper_extraction as pe
from backend.catalogue import prompt as methods_prompt
from backend.catalogue import scope
from backend.export import catalogue_export as export
from backend.store.db import CausalityStore
from backend.store.methods_db import ensure_methods_tables

KEY_EVENTS = [{"id": "279", "title": "Thyroperoxidase, Inhibition"},
              {"id": "281", "title": "Thyroxine (T4) in serum, Decreased"}]

TEXTS = [
    "Thyroperoxidase activity was measured by the guaiac assay in rat thyroid "
    "microsomes, with absorbance read at 470 nm.",
    "The limit of detection was 0.5 nM and the assay followed OECD TG 456 closely.",
    "Serum T4 was quantified by radioimmunoassay in the same animals.",
]


def _paragraph(i: int, text: str, section: str = "Methods"):
    return SimpleNamespace(pmcid="PMC123", paragraph_index=i, text=text,
                           unit_kind="paragraph", section_type=section)


def _paper(licence: str = "CC BY") -> dict:
    return {"pmcid": "PMC123", "pmid": "111", "doi": "10.1/x", "title": "A thyroid paper",
            "licence": licence, "xml": "<article/>",
            "paragraphs": [_paragraph(i, t) for i, t in enumerate(TEXTS)]}


def _reply(**over) -> str:
    method = {
        "title": "Guaiac thyroperoxidase assay", "method_kind": "assay",
        "study_type": "in vitro", "endpoint": "thyroperoxidase activity",
        "test_system": "rat thyroid microsomes", "detection_technology": "absorbance at 470 nm",
        "description": "Absorbance-based measurement of thyroperoxidase activity.",
        "quote": "Thyroperoxidase activity was measured by the guaiac assay in rat thyroid microsomes",
        "paragraph_id": "§0", "confidence": "high",
        "fields": [
            {"field": "limit_of_detection", "value": "0.5 nM",
             "quote": "The limit of detection was 0.5 nM", "paragraph_id": "§1"},
            {"field": "test_guideline", "value": "OECD TG 456",
             "quote": "the assay followed OECD TG 456 closely", "paragraph_id": "§1"}],
        "key_events": [{"ke_id": "279", "relation": "measures",
                        "quote": "Thyroperoxidase activity was measured by the guaiac assay",
                        "paragraph_id": "§0"}],
    }
    method.update(over)
    return json.dumps({"methods": [method]})


@pytest.fixture()
def store(tmp_path: Path):
    s = CausalityStore(str(tmp_path / "extraction.duckdb"))
    ensure_methods_tables(s.conn)
    yield s
    s.close()


def _assess(store, ke_ids=("279", "281"), project_name="Mine"):
    """A project that assessed these key events (as key-event assessments)."""
    owner = store.create_user(name="Owner", email=f"o{project_name}@example.test", password="pw-12345678")
    project = store.create_project(name=project_name, owner_id=owner["id"])
    for ke_id in ke_ids:
        payload = json.dumps({"structure": {"title": f"KE {ke_id}",
                                            "biological_organization_level": "Cellular"}})
        store.conn.execute(
            "INSERT INTO ke_evaluations (id, ke_id, version, snapshot_ver, complete, payload, created_at) "
            "VALUES (?,?,?,?,?,?,?)", [f"ke-{ke_id}-{project_name}", ke_id, 1, "s", True, payload,
                                       datetime.now(timezone.utc)])
        store.conn.execute(
            "INSERT INTO project_items (project_id, item_kind, item_id, added_at, added_by) "
            "VALUES (?,?,?,?,?)", [project["id"], "ke_eval", f"ke-{ke_id}-{project_name}",
                                   datetime.now(timezone.utc), "x"])
    return project["id"]


def _propose(store, reply=None, licence="CC BY") -> dict:
    return pe.extract_paper(store.conn, paper=_paper(licence), key_events=KEY_EVENTS,
                            call_model=lambda prompt: reply or _reply(), model_name="stub-model")


# ── the prompt and its schema ────────────────────────────────────────────────

def test_the_prompt_carries_the_paper_and_names_key_events_by_id_and_title_only():
    text = methods_prompt.render(key_events=KEY_EVENTS, paper_text="[§0] Some text.")
    assert "[§0] Some text." in text
    assert "279: Thyroperoxidase, Inhibition" in text
    assert "measurement-methodology" not in text.lower()


def test_every_object_in_the_reply_schema_is_closed_by_the_provider_helper():
    from backend.llm_provider import _closed_objects
    from backend.llm_provider import schema_to_json_schema
    closed = _closed_objects(schema_to_json_schema(methods_prompt.response_schema()))

    def objects(node):
        if isinstance(node, dict):
            if node.get("type") == "object":
                yield node
            for v in node.values():
                yield from objects(v)
        elif isinstance(node, list):
            for v in node:
                yield from objects(v)

    found = list(objects(closed))
    assert len(found) == 4          # reply, method, detail, key event link
    assert all(o["additionalProperties"] is False for o in found)
    assert all(set(o["required"]) == set(o["properties"]) for o in found)


# ── phase 3: extraction ──────────────────────────────────────────────────────

def test_a_method_enters_as_a_draft_with_a_quote_for_each_detail(store):
    report = _propose(store)
    assert report["methods"] == 1 and report["licence"] == "CC BY"
    row = m.read_method(store.conn, report["stored"][0]["method_id"])
    assert row["share_state"] == "draft"
    assert row["authority"] == "ponder_llm_proposed"
    assert row["effective_authority"] == "ponder_llm_proposed"
    assert row["limit_of_detection"] == "0.5 nM" and row["test_guideline"] == "OECD TG 456"
    assert row["extractor_confidence"] == "high"          # a word, never a number
    assert row["extraction_version"] == methods_prompt.PROMPT_VERSION
    assert len(row["quote_sha256"]) == 64 and row["prompt_sha256"]
    quotes = m.field_quotes_of(store.conn, row["id"])
    assert quotes["limit_of_detection"]["quote"] == "The limit of detection was 0.5 nM"
    assert quotes["limit_of_detection"]["paragraph_id"] == "§1"
    assert [(p["activity"], p["agent_kind"]) for p in
            m.provenance_of(store.conn, "catalogue_method", row["id"])] == [
        ("extraction", "prov:SoftwareAgent")]


def test_the_paper_is_registered_with_the_licence_its_text_carried(store):
    report = _propose(store, licence="CC BY-NC")
    method_id = report["stored"][0]["method_id"]
    assert scope.source_licence_of(store.conn, method_id) == "CC BY-NC"


def test_a_detail_whose_quote_is_not_in_the_paper_stays_empty_and_the_method_stays(store):
    reply = json.loads(_reply())
    reply["methods"][0]["fields"][0]["quote"] = "The limit of detection was 9 nM"
    report = _propose(store, json.dumps(reply))
    assert report["methods"] == 1 and report["dropped_fields_not_found"] == 1
    row = m.read_method(store.conn, report["stored"][0]["method_id"])
    assert row["limit_of_detection"] == ""
    assert "limit_of_detection" not in m.field_quotes_of(store.conn, row["id"])


def test_a_method_whose_quote_is_not_in_the_paper_is_dropped(store):
    report = _propose(store, _reply(quote="A mass spectrometry panel was run on every sample"))
    assert report["methods"] == 0 and report["dropped_quote_not_found"] == 1
    assert store.conn.execute("SELECT COUNT(*) FROM catalogue_method").fetchone()[0] == 0


def test_a_link_to_a_key_event_the_call_was_not_given_is_dropped(store):
    reply = json.loads(_reply())
    reply["methods"][0]["key_events"][0]["ke_id"] = "999"
    report = _propose(store, json.dumps(reply))
    assert report["dropped_links_invalid"] == 1
    assert report["stored"][0]["key_events"] == []


def test_a_cc_by_nd_paper_is_never_read(store):
    calls = []
    out = pe.extract_paper(store.conn, paper=_paper("CC BY-ND"), key_events=KEY_EVENTS,
                           call_model=lambda p: calls.append(p) or _reply())
    assert "allow list" in out["skipped"] and calls == []


def test_a_failing_model_call_is_reported_and_the_next_paper_still_runs(store):
    def call(prompt):
        raise RuntimeError("provider down")

    report = pe.extract_papers(store.conn, papers=[_paper()], key_events=KEY_EVENTS, call_model=call)
    # The extractor records a bad reply; it does not raise, and nothing is written.
    assert report["proposed"] == 0
    assert report["papers"][0]["parse_error"].startswith("RuntimeError")


def test_a_second_paper_reuses_the_method_and_adds_its_reference(store):
    first = _propose(store)
    second = _propose(store)
    assert second["stored"][0]["reused"] is True
    assert store.conn.execute("SELECT COUNT(*) FROM catalogue_method").fetchone()[0] == 1
    assert first["stored"][0]["method_id"] == second["stored"][0]["method_id"]


def test_migration_45_runs_twice_with_the_same_result(store):
    from backend.store.methods_db import _migrate_45
    store.conn.execute(
        "INSERT INTO catalogue_method (id, title, quote, extracted_at) VALUES ('old','Old','a quote',now())")
    before = store.conn.execute("SELECT quote_sha256 FROM catalogue_method").fetchone()[0]
    _migrate_45(store.conn)
    _migrate_45(store.conn)
    after = store.conn.execute("SELECT quote_sha256 FROM catalogue_method").fetchone()[0]
    assert len(after) == 64 and before in ("", after)


# ── phase 3: curation ────────────────────────────────────────────────────────

def test_accept_is_refused_until_the_required_tier_is_complete_then_names_the_person(store):
    project = _assess(store)
    method_id = _propose(store, _reply(detection_technology=""))["stored"][0]["method_id"]
    kes = set(scope.assessed_kes(store.conn, [project]))
    with pytest.raises(m.IncompleteMethod, match="detection_technology"):
        curation.decide(store.conn, method_id, kes, decision="accept", user_id="u-1", relevance="direct")
    row = curation.decide(store.conn, method_id, kes, decision="accept", user_id="u-1",
                          relevance="direct", edits={"detection_technology": "absorbance"})
    assert row["share_state"] == "approved" and row["curated_by"] == "u-1"
    assert row["effective_authority"] == "ponder_curated"
    link = m.observation(store.conn, method_id, "279")
    assert link["status"] == "confirmed" and link["confirmed_by"] == "u-1"
    assert any(p["activity"] == "edit" and p["agent"] == "u-1"
               for p in m.provenance_of(store.conn, "catalogue_method", method_id))


def test_an_edit_keeps_the_row_a_draft_and_refuses_what_is_not_editable(store):
    project = _assess(store)
    method_id = _propose(store)["stored"][0]["method_id"]
    kes = set(scope.assessed_kes(store.conn, [project]))
    row = curation.decide(store.conn, method_id, kes, decision="edit", user_id="u-1",
                          edits={"limit_of_detection": "0.4 nM", "validation_state": "OECD TG 456"})
    assert row["share_state"] == "draft"
    assert row["limit_of_detection"] == "0.4 nM" and row["validation_state"] == "OECD TG 456"
    assert m.field_quotes_of(store.conn, method_id)["limit_of_detection"]["value"] == "0.4 nM"
    with pytest.raises(ValueError, match="not editable"):
        curation.decide(store.conn, method_id, kes, decision="edit", user_id="u-1", edits={"quote": "x"})
    with pytest.raises(m.UnknownTerm):
        curation.decide(store.conn, method_id, kes, decision="edit", user_id="u-1",
                        edits={"study_type": "dreamt"})
    with pytest.raises(ValueError, match="name the person"):
        curation.decide(store.conn, method_id, kes, decision="accept", user_id="")


def test_a_reject_leaves_a_row_another_project_still_relies_on(store):
    mine = _assess(store, ("279",), "Mine")
    other = _assess(store, ("281",), "Other")
    method_id = _propose(store)["stored"][0]["method_id"]
    m.record_observation(store.conn, method_id, "281", authority="ponder_llm_proposed")
    curation.decide(store.conn, method_id, set(scope.assessed_kes(store.conn, [mine])),
                    decision="reject", user_id="u-1")
    assert m.read_method(store.conn, method_id)["share_state"] == "draft"      # 281 still stands
    curation.decide(store.conn, method_id, set(scope.assessed_kes(store.conn, [other])),
                    decision="reject", user_id="u-2")
    assert m.read_method(store.conn, method_id)["share_state"] == "rejected"


def test_a_decision_outside_the_project_is_refused(store):
    project = _assess(store, ("281",))
    method_id = _propose(store)["stored"][0]["method_id"]          # linked to 279 only
    with pytest.raises(LookupError):
        curation.decide(store.conn, method_id, set(scope.assessed_kes(store.conn, [project])),
                        decision="reject", user_id="u-1")


# ── phase 5: coverage ────────────────────────────────────────────────────────

def test_coverage_names_gaps_drafts_and_covered_key_events_by_level(store):
    project = _assess(store)
    ke_scope = scope.assessed_kes(store.conn, [project])
    assert coverage_view.coverage(store.conn, ke_scope)["totals"] == {
        "key_events": 2, "covered": 0, "proposed_only": 0, "gap": 2}
    method_id = _propose(store)["stored"][0]["method_id"]
    states = {e["ke_id"]: e["state"] for e in coverage_view.coverage(store.conn, ke_scope)["key_events"]}
    assert states == {"279": "proposed_only", "281": "gap"}
    curation.decide(store.conn, method_id, set(ke_scope), decision="accept", user_id="u-1",
                    relevance="direct")
    report = coverage_view.coverage(store.conn, ke_scope)
    assert {e["ke_id"]: e["state"] for e in report["key_events"]} == {"279": "covered", "281": "gap"}
    assert report["levels"] == [{"level": "Cellular", "key_events": 2, "covered": 1,
                                 "proposed_only": 0, "gap": 1}]


def test_a_rejected_method_counts_for_nothing(store):
    project = _assess(store)
    ke_scope = scope.assessed_kes(store.conn, [project])
    method_id = _propose(store)["stored"][0]["method_id"]
    curation.decide(store.conn, method_id, set(ke_scope), decision="reject", user_id="u-1")
    assert coverage_view.coverage(store.conn, ke_scope)["totals"]["gap"] == 2


# ── phase 5: export ──────────────────────────────────────────────────────────

LONG = "Thyroperoxidase activity was measured by the guaiac assay in rat thyroid microsomes. " * 4


def test_an_export_cuts_a_quote_by_licence_and_leaves_drafts_out_by_default(store):
    project = _assess(store)
    ke_scope = scope.assessed_kes(store.conn, [project])
    reply = _reply(quote=LONG.strip()[:150])
    texts = [LONG.strip()] + TEXTS[1:]
    paper = dict(_paper("CC BY-NC"), paragraphs=[_paragraph(i, t) for i, t in enumerate(texts)])
    method_id = pe.extract_paper(store.conn, paper=paper, key_events=KEY_EVENTS,
                                 call_model=lambda p: reply, model_name="stub")["stored"][0]["method_id"]
    assert export.project_rows(store.conn, ke_scope) == []
    store.conn.execute("UPDATE catalogue_method SET quote=? WHERE id=?", ["x" * 300 + ". end.", method_id])
    rows = export.project_rows(store.conn, ke_scope, include_drafts=True)
    assert len(rows) == 1 and rows[0]["source_licence"] == "CC BY-NC"
    assert rows[0]["authority"] == "ponder_llm_proposed"
    assert len(rows[0]["quote"]) <= 245          # cut to the release limit, with the ellipsis
    csv_text = export.project_csv(rows)
    assert csv_text.splitlines()[0].startswith("method_public_id,method_title")
    assert "source_licence" in csv_text.splitlines()[0]
    emod = export.project_emod(store.conn, rows)
    assert emod["assays"][0]["authority"] == "ponder_llm_proposed"
    assert emod["observations"][0]["event_id"] == "279"


def test_a_formula_in_a_cell_is_neutralised_in_the_csv():
    assert export._safe("=HYPERLINK(1)") == "'=HYPERLINK(1)"
    assert export._safe(None) == ""


# ── the routes ───────────────────────────────────────────────────────────────

class _Caller:
    def __init__(self, admin=True):
        self.id = self.user_id = "u-7"
        self.is_authenticated = True
        self.is_admin = admin


class _Store:
    """The real store's connection with a stub assessment record."""
    def __init__(self, store):
        self.conn = store.conn

    def get_evaluation(self, eval_id):
        if eval_id != "e1":
            return None
        ke = lambda i: SimpleNamespace(aop_wiki_id=i, id=f"uuid-{i}", title=f"KE {i}")
        return SimpleNamespace(upstream_ke=ke("279"), downstream_ke=ke("281"),
                               articles_metadata=[{"pmcid": "PMC123", "pmid": "111", "doi": "10.1/x",
                                                   "title": "A thyroid paper"}])

    def get_statements(self, eval_id):
        return []

    def visible_project_ids(self, caller):
        return None

    def list_projects(self, user_id):
        return [{"rights": "full"}]


@pytest.fixture()
def client(store, monkeypatch):
    project = _assess(store)
    monkeypatch.setattr(catalogue_routes, "_cited_pmcids", lambda *a: ["PMC123", "PMC404"])
    monkeypatch.setattr(catalogue_routes, "_read_papers",
                        lambda pmcids, md: [_paper()] if "PMC123" in pmcids else [])
    app = FastAPI()

    @app.middleware("http")
    async def _who(request: Request, call_next):
        request.state.caller = _Caller()
        return await call_next(request)

    model = [(lambda prompt: _reply(), "stub-model")]
    app.include_router(make_catalogue_router(lambda: _Store(store), _Caller(),
                                             get_call_model=lambda: model[0]))
    with TestClient(app) as c:
        c.project, c.store, c.model = project, store, model
        yield c


def test_the_extract_route_proposes_and_lists_what_it_could_not_read(client):
    body = client.post("/catalogue/evaluations/e1/extract").json()
    assert body["proposed"] == 1 and body["unavailable"] == ["PMC404"]
    assert body["key_events"] == ["279", "281"]
    assert client.post("/catalogue/evaluations/nope/extract").status_code == 404


def test_the_extract_route_says_so_when_no_model_is_configured(client):
    client.model[0] = None
    assert client.post("/catalogue/evaluations/e1/extract").status_code == 503


def test_proposals_decision_coverage_and_export_end_to_end(client):
    client.post("/catalogue/evaluations/e1/extract")
    proposals = client.get(f"/catalogue/projects/{client.project}/drafts").json()["proposals"]
    assert len(proposals) == 1
    method_id = proposals[0]["method"]["public_id"]
    assert proposals[0]["field_quotes"]["limit_of_detection"]["quote"]
    assert proposals[0]["source_licence"] == "CC BY"

    url = f"/catalogue/projects/{client.project}/methods/{method_id}/decision"
    refused = client.post(url, json={"decision": "accept"})          # relevance never set
    assert refused.status_code == 422
    assert "ke_link_with_relevance" in refused.json()["detail"]["missing_required"]
    assert client.post(url, json={"decision": "maybe"}).status_code == 400
    ok = client.post(url, json={"decision": "accept", "relevance": "direct"})
    assert ok.status_code == 200 and ok.json()["method"]["curated_by"] == "u-7"
    assert client.get(f"/catalogue/projects/{client.project}/drafts").json()["proposals"] == []

    cov = client.get(f"/catalogue/projects/{client.project}/coverage").json()
    assert cov["totals"] == {"key_events": 2, "covered": 1, "proposed_only": 0, "gap": 1}

    csv_response = client.get(f"/catalogue/projects/{client.project}/export?format=csv")
    assert csv_response.headers["content-type"].startswith("text/csv")
    assert method_id in csv_response.text
    assert client.get(f"/catalogue/projects/{client.project}/export?format=json").json()["methods"]
    assert client.get(f"/catalogue/projects/{client.project}/export?format=emod").json()["assays"]
    assert client.get(f"/catalogue/projects/{client.project}/export?format=xml").status_code == 400
    assert client.get(f"/catalogue/methods/{method_id}").json()["method"]["field_quotes"]


def test_a_non_curator_cannot_export_drafts(client):
    app = FastAPI()

    class _Reader(_Caller):
        pass

    store = _Store(client.store)
    store.list_projects = lambda user_id: [{"rights": "read"}]

    @app.middleware("http")
    async def _who(request: Request, call_next):
        request.state.caller = _Reader(admin=False)
        return await call_next(request)

    app.include_router(make_catalogue_router(lambda: store, _Caller()))
    with TestClient(app) as c:
        assert c.get(f"/catalogue/projects/{client.project}/export?include_drafts=true").status_code == 403


def test_the_policy_classifies_every_new_route():
    from backend.api.policy import ROUTE_POLICY
    for key in (("POST", "/catalogue/evaluations/{eval_id}/extract"),
                ("GET", "/catalogue/projects/{project_id}/drafts"),
                ("POST", "/catalogue/projects/{project_id}/methods/{method_id}/decision"),
                ("GET", "/catalogue/projects/{project_id}/coverage"),
                ("GET", "/catalogue/projects/{project_id}/export")):
        assert key in ROUTE_POLICY
    assert ROUTE_POLICY[("POST", "/catalogue/evaluations/{eval_id}/extract")] == "assess"
    assert ROUTE_POLICY[("POST", "/catalogue/projects/{project_id}/methods/{method_id}/decision")] == "validate"
