"""
The Methods tab's read routes (phase 1) and the method writer's authority rule
(phase 2).

Decisions under test: a user reads the rows of the key events assessed in projects
the user belongs to (D1 C, narrowed on 2026-12-17; an administrator reads all), a
quote is cut for a reader outside the project that assessed the key event, the
catalogue starts empty and lists only assessed key events, the Methods2AOP
reference methods are a separate list tied to no key event (D2), rows built from
Methods2AOP carry the "Adapted by Ponder" line (D8), and a method row is never
``aopwiki_authoritative``, and neither is its link to a key event.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from backend.api.catalogue_routes import make_catalogue_router
from backend.catalogue import authority as auth
from backend.catalogue import methods as m
from backend.catalogue import seed_methods2aop as seed
from backend.catalogue.store import add_method, link_method_to_ke
from backend.export.source_licence import EXPORT_QUOTE_MAX_CHARS
from backend.store.db import CausalityStore
from backend.store.methods_db import ensure_methods_tables

_SEED_FILE = Path(__file__).resolve().parents[2] / "docs" / "data" / "methods2aop" / "fields.tsv"
LONG_QUOTE = ("The assay reads the fluorescence of the reporter after one hour. " * 8).strip()


class _Caller:
    def __init__(self, user_id: str, is_admin: bool = False):
        self.user_id = user_id
        self.is_admin = is_admin


@pytest.fixture()
def world(tmp_path: Path):
    if not _SEED_FILE.exists():
        pytest.skip("Methods2AOP seed TSVs are missing")
    store = CausalityStore(str(tmp_path / "tab.duckdb"))
    ensure_methods_tables(store.conn)
    seed.seed(store.conn)
    owner = store.create_user(name="Member", email="member@example.test", password="pw-12345678")
    rival = store.create_user(name="Other", email="other@example.test", password="pw-12345678")
    member = store.create_project(name="Mine", owner_id=owner["id"])
    other = store.create_project(name="Other", owner_id=rival["id"])
    app = FastAPI()

    @app.middleware("http")
    async def _who(request: Request, call_next):
        user = request.headers.get("x-user")
        request.state.caller = _Caller(user, request.headers.get("x-admin") == "1") if user else None
        request.state.rights = request.headers.get("x-rights") or None
        return await call_next(request)

    app.include_router(make_catalogue_router(lambda: store))
    with TestClient(app) as client:
        client.store, client.member, client.other = store, member["id"], other["id"]
        client.MEMBER = {"x-user": owner["id"], "x-rights": "full"}
        client.RIVAL = {"x-user": rival["id"], "x-rights": "full"}
        yield client
    store.close()


def _assess(store, project_id: str, ke_id: str, title: str = "Cell activation",
            level: str = "Cellular") -> None:
    payload = {"structure": {"title": title, "biological_organization_level": level}}
    eid = f"ke-{project_id}-{ke_id}"
    store.conn.execute(
        "INSERT INTO ke_evaluations (id, ke_id, version, snapshot_ver, complete, payload, "
        "created_at) VALUES (?,?,?,?,?,?,?)",
        [eid, ke_id, 1, "s", True, json.dumps(payload), datetime.now(timezone.utc)])
    store.conn.execute(
        "INSERT INTO project_items (project_id, item_kind, item_id, added_at, added_by) "
        "VALUES (?,?,?,?,?)", [project_id, "ke_eval", eid, datetime.now(timezone.utc), "x"])


def _paper_method(store, ke_id: str, title: str = "Reporter assay") -> str:
    row = add_method(store.conn, {
        "title": title, "description": "Reads a reporter.", "method_kind": "assay",
        "quote": LONG_QUOTE, "paragraph_id": "p1", "source_pmcid": "PMC1"})
    m.set_emod_fields(store.conn, row["id"], {
        "authority": "ponder_curated", "study_type": "in vitro",
        "detection_technology": "luminescence", "test_guideline": "OECD TG 455",
        "_agent": "curator"})
    store.conn.execute("UPDATE catalogue_method SET curated_by='curator' WHERE id=?", [row["id"]])
    link_method_to_ke(store.conn, row["id"], ke_id)
    return row["id"]


OUTSIDER = {"x-user": "u-stranger"}


# ── starts empty ──────────────────────────────────────────────────────────────

def test_the_explorer_starts_empty_although_the_seed_has_rows(world):
    body = world.get("/catalogue/explore", headers=OUTSIDER).json()
    assert body["methods"] == [] and body["total"] == 0


def test_the_project_view_starts_empty(world):
    body = world.get(f"/catalogue/projects/{world.member}/methods", headers=world.MEMBER).json()
    assert body["key_events"] == []


def test_a_seeded_row_shows_under_a_key_event_only_after_it_is_assessed(world):
    _assess(world.store, world.member, "398")
    body = world.get("/catalogue/explore", headers=world.MEMBER).json()
    assert [r["title"] for r in body["methods"]] == [
        r["title"] for r in body["methods"] if "hCLAT" in r["title"]]
    assert len(body["methods"]) == 1
    link = body["methods"][0]["links"][0]
    assert (link["ke_id"], link["ke_title"], link["ke_level"]) == (
        "398", "Cell activation", "Cellular")
    assert body["facets"]["levels"] == ["Cellular"]


# ── D2: the two consoles ──────────────────────────────────────────────────────

def test_the_reference_list_is_links_not_tied_to_key_events(world):
    body = world.get("/catalogue/reference-methods", headers=OUTSIDER).json()
    assert len(body["methods"]) == 4
    assert body["record_url"] == "https://doi.org/10.5281/zenodo.18400991"
    for row in body["methods"]:
        assert "links" not in row and "ke_id" not in row and "key_events" not in row
        assert row["locator"].startswith("methods2aop:")
    assert "CC BY 4.0" in body["attribution"]["credit"]
    assert body["attribution"]["adaptation"].startswith("Adapted by Ponder")


def test_the_project_view_shows_only_that_projects_assessed_key_events(world):
    _assess(world.store, world.member, "398")
    _assess(world.store, world.other, "1496", "Other event", "Tissue")
    mine = world.get(f"/catalogue/projects/{world.member}/methods", headers=world.MEMBER).json()
    assert [k["ke_id"] for k in mine["key_events"]] == ["398"]
    assert len(mine["key_events"][0]["methods"]) == 1
    theirs = world.get(f"/catalogue/projects/{world.other}/methods", headers=world.MEMBER).json()
    assert [k["ke_id"] for k in theirs["key_events"]] == ["1496"]
    assert theirs["key_events"][0]["methods"] == []   # assessed, no method on record


def test_a_row_built_from_methods2aop_carries_the_adapted_line(world):
    _assess(world.store, world.member, "398")
    row = world.get("/catalogue/explore", headers=world.MEMBER).json()["methods"][0]
    assert "CC BY 4.0" in row["attribution"]["credit"]
    assert row["attribution"]["adaptation"].startswith("Adapted by Ponder")
    detail = world.get(f"/catalogue/methods/{row['id']}", headers=world.MEMBER).json()
    assert detail["method"]["attribution"]["adaptation"].startswith("Adapted by Ponder")
    assert detail["links"][0]["ke_title"] == "Cell activation"
    assert detail["method"]["source_licence"] == "CC-BY-4.0"
    # The console links a method by its public id.
    by_public = world.get(f"/catalogue/methods/{row['public_id']}", headers=world.MEMBER).json()
    assert by_public["method"]["id"] == row["id"]


def test_the_manifest_carries_the_second_attribution_string():
    info = seed.manifest()
    assert "content unchanged" in info["attribution"]
    assert info["adaptation"].startswith("Adapted by Ponder")
    assert seed.attribution_lines()["adaptation"] == info["adaptation"]


# ── visibility: member projects only (D1 C narrowed, 2026-12-17) ──────────────

def test_a_member_reads_the_whole_quote_and_a_stranger_reads_nothing(world):
    _assess(world.store, world.member, "5")
    _paper_method(world.store, "5")
    outside = world.get("/catalogue/explore?ke=5", headers=OUTSIDER).json()
    inside = world.get("/catalogue/explore?ke=5", headers=world.MEMBER).json()["methods"][0]
    assert outside["methods"] == [] and outside["total"] == 0
    assert len(LONG_QUOTE) > EXPORT_QUOTE_MAX_CHARS
    assert inside["quote"] == LONG_QUOTE
    stored = world.store.conn.execute(
        "SELECT quote FROM catalogue_method WHERE id=?", [inside["id"]]).fetchone()[0]
    assert stored == LONG_QUOTE


def test_a_key_event_assessed_only_in_another_project_is_not_listed(world):
    _assess(world.store, world.other, "1496", "Other event", "Tissue")
    mine = world.get("/catalogue/explore", headers=world.MEMBER).json()
    assert mine["methods"] == []
    assert all("1496" not in json.dumps(r) for r in mine["methods"])
    rival = world.get("/catalogue/explore", headers=world.RIVAL).json()
    assert [l["ke_id"] for r in rival["methods"] for l in r["links"]] == ["1496"] or rival["methods"] == []


def test_an_administrator_reads_the_whole_catalogue(world):
    admin = {"x-user": "boss", "x-admin": "1"}
    # Nothing is assessed yet: a member sees nothing, the administrator sees the
    # seeded rows (Methods2AOP-derived, credited) under their key events.
    assert world.get("/catalogue/explore", headers=world.MEMBER).json()["methods"] == []
    whole = world.get("/catalogue/explore", headers=admin).json()
    assert whole["total"] > 1
    assert any(r.get("attribution") for r in whole["methods"])
    # Once a project assesses a key event, a member sees that key event only.
    _assess(world.store, world.member, "398")
    mine = world.get("/catalogue/explore", headers=world.MEMBER).json()
    assert len(mine["methods"]) == 1 < world.get("/catalogue/explore", headers=admin).json()["total"]

def test_the_project_view_cuts_the_quote_for_a_non_member_reader(world):
    _assess(world.store, world.member, "5")
    _paper_method(world.store, "5")
    url = f"/catalogue/projects/{world.member}/methods"
    member = world.get(url, headers=world.MEMBER).json()["key_events"][0]["methods"][0]
    reader = world.get(url, headers=OUTSIDER).json()["key_events"][0]["methods"][0]
    assert member["quote"] == LONG_QUOTE
    assert reader["quote"].endswith("[…]")


def test_the_older_routes_hold_the_same_rule(world):
    row_id = _paper_method(world.store, "5")
    # Not assessed anywhere: nobody sees the row, the key event or its census.
    assert world.get("/catalogue/methods", headers=world.MEMBER).json()["methods"] == []
    assert world.get(f"/catalogue/methods/{row_id}", headers=world.MEMBER).status_code == 404
    assert world.get("/catalogue/key-events/5/methods", headers=world.MEMBER).status_code == 404
    _assess(world.store, world.member, "5")
    listed = world.get("/catalogue/methods", headers=world.MEMBER).json()["methods"]
    assert [r["title"] for r in listed] == ["Reporter assay"] and listed[0]["quote"] == LONG_QUOTE
    detail = world.get(f"/catalogue/methods/{row_id}", headers=world.MEMBER).json()
    assert detail["key_events"] == ["5"]
    by_ke = world.get("/catalogue/key-events/5/methods", headers=world.MEMBER).json()["methods"]
    assert by_ke[0]["quote"] == LONG_QUOTE
    # A user of another project sees none of it.
    assert world.get("/catalogue/methods", headers=world.RIVAL).json()["methods"] == []
    assert world.get(f"/catalogue/methods/{row_id}", headers=world.RIVAL).status_code == 404
    assert world.get("/catalogue/key-events/5/methods", headers=world.RIVAL).status_code == 404

# ── filters ───────────────────────────────────────────────────────────────────

def test_the_explorer_filters_are_applied_on_the_server(world):
    _assess(world.store, world.member, "398")
    _assess(world.store, world.member, "5", "Reporter event", "Tissue")
    _paper_method(world.store, "5")
    get = lambda q: world.get(f"/catalogue/explore?{q}", headers=world.MEMBER).json()["methods"]  # noqa: E731
    assert len(get("")) == 2
    assert [r["title"] for r in get("ke=5")] == ["Reporter assay"]
    assert [r["title"] for r in get("ke=reporter")] == ["Reporter assay"]
    assert [r["title"] for r in get("level=tissue")] == ["Reporter assay"]
    assert len(get("study_type=in vitro")) == 2
    assert len(get("system=THP-1")) == 1
    assert [r["title"] for r in get("guideline=true")] != []
    assert get("method_kind=imaging") == []


# ── drafts (D3) ───────────────────────────────────────────────────────────────

def test_a_model_drafted_row_is_hidden_unless_the_caller_may_see_drafts(world):
    _assess(world.store, world.member, "5")
    row = add_method(world.store.conn, {
        "title": "Drafted", "quote": "q", "paragraph_id": "p", "source_pmcid": "PMC2",
        "model": "some-model"})
    link_method_to_ke(world.store.conn, row["id"], "5")
    assert world.get("/catalogue/explore", headers=world.MEMBER).json()["methods"] == []
    assert world.get("/catalogue/explore?include_drafts=true", headers=OUTSIDER).status_code == 403
    seen = world.get("/catalogue/explore?include_drafts=true", headers=world.MEMBER).json()["methods"]
    assert [r["title"] for r in seen] == ["Drafted"]
    assert seen[0]["authority"] == "ponder_llm_proposed"


# ── no AOP-Wiki text ──────────────────────────────────────────────────────────

def test_no_response_carries_an_aopwiki_text_field(world):
    _assess(world.store, world.member, "398")
    bodies = [
        world.get("/catalogue/explore", headers=world.MEMBER).text,
        world.get("/catalogue/reference-methods", headers=OUTSIDER).text,
        world.get(f"/catalogue/projects/{world.member}/methods", headers=world.MEMBER).text,
        world.get("/catalogue/methods", headers=world.MEMBER).text,
    ]
    for text in bodies:
        for word in ("measurement_methodology", "measurement-methodology", "wiki_span"):
            assert word not in text


# ── phase 2: the writer refuses the wiki's authority ──────────────────────────

def test_the_emod_writer_refuses_aopwiki_authoritative(world):
    row = add_method(world.store.conn, {
        "title": "t", "quote": "q", "paragraph_id": "p", "source_pmcid": "PMC3"})
    with pytest.raises(auth.ForbiddenAuthority):
        m.set_emod_fields(world.store.conn, row["id"], {"authority": "aopwiki_authoritative"})
    stored = world.store.conn.execute(
        "SELECT authority FROM catalogue_method WHERE id=?", [row["id"]]).fetchone()[0]
    assert stored != "aopwiki_authoritative"


def test_add_method_refuses_aopwiki_authoritative(world):
    with pytest.raises(auth.ForbiddenAuthority):
        add_method(world.store.conn, {
            "title": "t", "quote": "q", "paragraph_id": "p", "source_pmcid": "PMC4",
            "authority": "aopwiki_authoritative"})


def test_other_authorities_still_pass_the_method_writer(world):
    row = add_method(world.store.conn, {
        "title": "t", "quote": "q", "paragraph_id": "p", "source_pmcid": "PMC5"})
    for value in ("ponder_curated", "ponder_proposed", "ponder_llm_proposed"):
        m.set_emod_fields(world.store.conn, row["id"], {"authority": value})


def test_the_link_writer_refuses_aopwiki_authoritative(world):
    row = add_method(world.store.conn, {
        "title": "t", "quote": "q", "paragraph_id": "p", "source_pmcid": "PMC6"})
    with pytest.raises(auth.ForbiddenAuthority):
        m.record_observation(world.store.conn, row["id"], "5",
                             authority="aopwiki_authoritative")
    assert m.observation(world.store.conn, row["id"], "5") is None
    m.record_observation(world.store.conn, row["id"], "5", authority="ponder_proposed")
    assert m.observation(world.store.conn, row["id"], "5") is not None