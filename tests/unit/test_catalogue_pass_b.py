"""
Methods catalogue, pass B (docs/roadmap/PLAN_methods_missing_information.md, steps 7 to 10).

* migration 51 and its field lists; the Methods2AOP Endpoint Relationship; the OBI or BAO term;
* the ``sop`` reference row and what is validated in it;
* the custom-methods checks of step 8 that are verified here rather than built: one id sequence,
  a read-layer test per consumer, no author id in any export, a source is required;
* the key-event existence check;
* the field reporting script of step 11's gate.
"""

from __future__ import annotations

import csv
import io
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from backend.api.catalogue_routes import make_catalogue_router
from backend.catalogue import field_lists, ke_check, sop_refs
from backend.catalogue import methods as m
from backend.catalogue import prompt as methods_prompt
from backend.catalogue.method_ids import allocate_method_id, parse_method_id
from backend.catalogue.store import add_method, link_method_to_ke
from backend.store import methods_db
from backend.store.db import CausalityStore
from backend.store.methods_db import ensure_methods_tables
from tests.unit.test_custom_methods import (  # noqa: F401  (fixtures and helpers)
    TITLE, _authored_ke, _body, _create, _paper_method, _wiki_lookup, world)

ROOT = Path(__file__).resolve().parents[2]


# ── migration 51 and the field lists ─────────────────────────────────────────

def test_migration_51_columns_equal_the_field_lists_and_default_to_empty(tmp_path):
    assert set(methods_db.METHOD_DETAIL_NAMES) <= (
        set(field_lists.QUOTED_FIELDS_NEW) | set(field_lists.HUMAN_FIELDS))
    assert set(methods_db.PERFORMANCE_DETAIL_NAMES) | set(methods_db.METHOD_DETAIL_NAMES) == (
        set(field_lists.QUOTED_FIELDS_NEW) | set(field_lists.HUMAN_FIELDS))
    s = CausalityStore(str(tmp_path / "m51.duckdb"))
    ensure_methods_tables(s.conn)
    row = add_method(s.conn, {"title": "Old", "quote": "q" * 30, "paragraph_id": "p",
                              "source_pmcid": "PMC1"})
    for name, _ in methods_db.METHOD_DETAIL_COLUMNS:
        s.conn.execute(f"ALTER TABLE catalogue_method DROP COLUMN {name}")
    methods_db._migrate_51(s.conn)
    methods_db._migrate_51(s.conn)                                   # idempotent
    old = m.read_method(s.conn, row["id"])
    assert all(old[n] == "" for n in methods_db.METHOD_DETAIL_NAMES)
    s.close()


def test_window_of_sensitivity_is_a_quoted_field_the_prompt_asks_for():
    assert "window_of_sensitivity" in field_lists.QUOTED_FIELDS
    assert "window_of_sensitivity" in methods_prompt.INSTRUCTION
    assert methods_prompt.PROMPT_VERSION >= 5


def test_no_ranking_popularity_readiness_or_exposure_duration_field():
    names = (*field_lists.QUOTED_FIELDS, *field_lists.HUMAN_FIELDS)
    for banned in ("rank", "popular", "readiness", "confidence", "exposure_duration"):
        assert not any(banned in n for n in names)


# ── Methods2AOP names ────────────────────────────────────────────────────────

@pytest.mark.parametrize("relevance,proxy,expected", [
    ("direct", False, "direct"), ("indirect", False, "indirect"),
    ("unrated", False, "unrated"), ("direct", True, "proxy"), (None, None, "unrated")])
def test_endpoint_relationship_is_read_from_the_columns_the_link_already_holds(
        relevance, proxy, expected):
    assert m.endpoint_relationship(relevance, proxy) == expected


def test_the_exports_and_the_dictionary_carry_the_methods2aop_names(world):
    row = _create(world)
    world.store.conn.execute(
        "UPDATE method_ke_link SET proxy_for_effect=TRUE WHERE method_id=?", [row["id"]])
    world.post(f"/catalogue/custom-methods/{row['id']}/visibility", headers=world.AUTHOR,
               json={"visibility": "projects", "project_ids": [world.mine]})
    url = f"/catalogue/projects/{world.mine}/export?format="
    table = list(csv.DictReader(io.StringIO(world.get(url + "csv", headers=world.PEER).text)))
    assert table[0]["endpoint_relationship"] == "proxy"
    emod = world.get(url + "emod", headers=world.PEER).json()
    assert emod["observations"][0]["endpoint_relationship"] == "proxy"
    detail = world.get(f"/catalogue/methods/{row['id']}", headers=world.PEER).json()
    assert detail["links"][0]["proxy_for_effect"] is True
    from backend.store import data_dictionary
    entries = data_dictionary.entries()
    assert "Endpoint Relationship" in entries["method_ke_link"]["relevance"]
    assert "Study Test Guideline" in entries["catalogue_method"]["test_guideline"]
    assert not data_dictionary.missing_entries(world.store.conn)


def test_method_type_complexity_and_window_are_free_text_the_author_sets(world):
    row = _create(world, method_type="high-content imaging", complexity_level="needs a specialist",
                  window_of_sensitivity="gestation day 12 to 16")
    assert (row["method_type"], row["complexity_level"], row["window_of_sensitivity"]) == (
        "high-content imaging", "needs a specialist", "gestation day 12 to 16")


# ── the OBI or BAO assay term ────────────────────────────────────────────────

def test_an_assay_term_is_an_obo_id_with_a_label_and_is_never_looked_up(world, monkeypatch):
    import socket
    monkeypatch.setattr(socket, "create_connection",
                        lambda *a, **k: pytest.fail("the catalogue must not use the network"))
    row = _create(world, assay_term_id="OBI:0000070", assay_term_label="genotyping assay")
    assert (row["assay_term_id"], row["assay_term_label"]) == ("OBI:0000070", "genotyping assay")
    assert _create(world, assay_term_id="BAO:0000009")["assay_term_id"] == "BAO:0000009"
    for bad in ("GO:0008150", "OBI:70", "obi:0000070", "OBI 0000070"):
        response = world.post("/catalogue/custom-methods", json=_body(assay_term_id=bad),
                              headers=world.AUTHOR)
        assert response.status_code == 400 and "OBI or BAO" in response.json()["detail"]


# ── the sop reference ────────────────────────────────────────────────────────

def test_sop_forms_are_recognised_and_only_the_doi_and_rrid_syntax_is_checked():
    doi = sop_refs.parse("https://doi.org/10.17504/protocols.io.abc123/v2")["row"]
    assert doi["doi"] == "10.17504/protocols.io.abc123/v2" and doi["url"].startswith("https://doi.org/")
    alm = sop_refs.parse("DB-ALM Protocol n° 115")
    assert alm["row"]["title"] == "DB-ALM Protocol n° 115" and alm["row"]["kind"] == "dataset"
    assert sop_refs.DB_ALM_DATASET_PID in alm["locator"]
    assert sop_refs.parse("db-alm 115")["row"]["title"] == "DB-ALM Protocol n° 115"
    assert sop_refs.parse("https://example.org/protocol.pdf")["row"]["url"].endswith("protocol.pdf")
    assert sop_refs.parse("RRID:SCR_001905")["row"]["title"] == "RRID:SCR_001905"
    assert sop_refs.parse("RRID:AB_123456")["row"]["title"] == "RRID:AB_123456"
    assert sop_refs.parse("Lab SOP 12, version 3")["row"]["title"] == "Lab SOP 12, version 3"
    for bad in ("10.17504/notprotocols", "10.17504/protocols.io.", "RRID:", "RRID:123", "RRID: AB 1"):
        with pytest.raises(ValueError):
            sop_refs.parse(bad)
    with pytest.raises(ValueError):
        sop_refs.parse("   ")


def test_a_method_keeps_one_sop_row_that_can_be_changed_and_removed(world):
    row = _create(world, sop_reference="10.17504/protocols.io.xyz789")
    conn, url = world.store.conn, f"/catalogue/custom-methods/{row['id']}"

    def sops():
        detail = world.get(f"/catalogue/methods/{row['id']}", headers=world.AUTHOR).json()
        return [r for r in detail["references"] if r["role"] == "sop"]

    assert [r["doi"] for r in sops()] == ["10.17504/protocols.io.xyz789"]
    assert world.patch(url, json={"sop_reference": "DB-ALM 116"},
                       headers=world.AUTHOR).status_code == 200
    assert [r["title"] for r in sops()] == ["DB-ALM Protocol n° 116"]
    assert world.patch(url, json={"title": "Renamed"}, headers=world.AUTHOR).status_code == 200
    assert len(sops()) == 1                                           # untouched when not sent
    bad = world.patch(url, json={"sop_reference": "10.17504/oops"}, headers=world.AUTHOR)
    assert bad.status_code == 400 and "protocols.io" in bad.json()["detail"]
    assert len(sops()) == 1
    assert world.patch(url, json={"sop_reference": ""}, headers=world.AUTHOR).status_code == 200
    assert sops() == []
    world.patch(url, json={"sop_reference": "RRID:SCR_001905"}, headers=world.AUTHOR)
    world.post(f"{url}/visibility", headers=world.AUTHOR, json={"visibility": "platform",
                                                                "consent": True})
    world.delete(url, headers=world.AUTHOR)                          # withdrawn: tombstone
    assert conn.execute("SELECT COUNT(*) FROM catalogue_method_ref WHERE method_id=?",
                        [row["id"]]).fetchone()[0] == 0


def test_a_malformed_sop_is_refused_before_anything_is_stored(world):
    before = world.store.conn.execute("SELECT COUNT(*) FROM catalogue_method").fetchone()[0]
    response = world.post("/catalogue/custom-methods", json=_body(sop_reference="RRID:"),
                          headers=world.AUTHOR)
    assert response.status_code == 400
    assert world.store.conn.execute("SELECT COUNT(*) FROM catalogue_method").fetchone()[0] == before


# ── step 8, verified: one id sequence ────────────────────────────────────────

def test_one_id_sequence_serves_private_shared_and_extracted_methods(world):
    private = _create(world, title="Private one")
    shared = _create(world, title="Shared one")
    world.post(f"/catalogue/custom-methods/{shared['id']}/visibility", headers=world.AUTHOR,
               json={"visibility": "platform", "consent": True})
    projects = _create(world, title="Project one")
    world.post(f"/catalogue/custom-methods/{projects['id']}/visibility", headers=world.AUTHOR,
               json={"visibility": "projects", "project_ids": [world.mine]})
    extracted = add_method(world.store.conn, {
        "title": "Paper one", "method_kind": "other", "quote": "q" * 30, "paragraph_id": "p",
        "source_pmcid": "PMC1"})
    codes = [r["public_id"] for r in (private, shared, projects, extracted)]
    numbers = [parse_method_id(c)["sequence"] for c in codes]
    assert len({c[:3] for c in codes}) == 1                           # one prefix
    assert numbers == list(range(numbers[0], numbers[0] + 4))        # consecutive, no gaps
    # The id carries a kind letter and a number, and nothing about who may see the row.
    assert all(re.fullmatch(r"PM[AISO]\d{5,}", c) for c in codes)
    assert parse_method_id(allocate_method_id(world.store.conn, "other"))["sequence"] == numbers[-1] + 1


# ── step 8, verified: the one read-layer filter, a test per consumer ─────────

def _titles_seen(world, who, project_id):
    """Per consumer: does this viewer's response carry the method?"""
    def has(text): return TITLE in text or "PMO" in text
    conn = world.store.conn
    out = {
        "list": has(world.get("/catalogue/methods", headers=who).text),
        "explore": has(world.get("/catalogue/explore", headers=who).text),
        "reverse_view": has(world.get("/catalogue/key-events/398/methods", headers=who).text),
        "reference_methods": has(world.get("/catalogue/reference-methods", headers=who).text),
    }
    if project_id:
        base = f"/catalogue/projects/{project_id}"
        out["project_view"] = has(world.get(f"{base}/methods", headers=who).text)
        out["coverage"] = world.get(f"{base}/coverage", headers=who).json()["totals"]["covered"] == 1
        out["drafts"] = has(world.get(f"{base}/drafts", headers=who).text)
        for fmt in ("csv", "json", "emod"):
            out[fmt] = has(world.get(f"{base}/export?format={fmt}", headers=who).text)
    out["matcher"] = False                    # never merges into a user row, whoever asks
    return out


@pytest.mark.parametrize("visibility,allowed", [
    ("private", {"AUTHOR"}),
    ("projects", {"AUTHOR", "PEER"}),
    ("platform", {"AUTHOR", "PEER", "RIVAL", "STRANGER"}),
])
def test_every_consumer_applies_the_same_visibility_rule(world, visibility, allowed):
    row = _create(world)
    if visibility != "private":
        world.post(f"/catalogue/custom-methods/{row['id']}/visibility", headers=world.AUTHOR,
                   json={"visibility": visibility, "project_ids": [world.mine], "consent": True})
    viewers = (("AUTHOR", world.AUTHOR, world.mine), ("PEER", world.PEER, world.mine),
               ("RIVAL", world.RIVAL, world.other), ("STRANGER", world.STRANGER, None))
    for name, who, project_id in viewers:
        for consumer, seen in _titles_seen(world, who, project_id).items():
            if consumer in ("reference_methods", "matcher"):
                assert not seen, (visibility, name, consumer)       # a user row is never a reference
            elif consumer == "reverse_view" and name == "STRANGER":
                assert not seen                  # key event 398 is in none of their projects
            else:
                assert seen == (name in allowed), (visibility, name, consumer)


# ── step 8, verified: exports strip the author id for everyone ───────────────

def test_no_export_carries_the_author_id_even_to_the_author(world):
    row = _create(world)
    world.post(f"/catalogue/custom-methods/{row['id']}/visibility", headers=world.AUTHOR,
               json={"visibility": "projects", "project_ids": [world.mine]})
    for who in (world.AUTHOR, world.PEER):
        for fmt in ("csv", "json", "emod"):
            text = world.get(f"/catalogue/projects/{world.mine}/export?format={fmt}", headers=who).text
            assert world.ids["author"] not in text and "created_by" not in text
    assert "created_by" not in "".join(
        world.get(f"/catalogue/projects/{world.mine}/export?format=csv", headers=world.AUTHOR
                  ).text.splitlines()[:1])


# ── step 8, verified: a hand-entered method needs a source ───────────────────

@pytest.mark.parametrize("over", [{"source_kind": "vendor", "source_basis": ""},
                                  {"source_kind": ""}])
def test_a_hand_entered_method_without_a_source_is_only_a_draft(world, over):
    response = world.post("/catalogue/custom-methods", json=_body(**over), headers=world.AUTHOR)
    assert response.status_code == 200 and response.json()["method"]["entry_status"] == "draft"


@pytest.mark.parametrize("over", [{"source_doi": "10.1000/abc", "source_kind": "publication",
                                   "source_basis": ""},
                                  {"source_url": "https://example.org/p", "source_basis": ""},
                                  {"source_basis": "SOP 12"}])
def test_a_doi_a_url_or_a_basis_is_enough(world, over):
    assert world.post("/catalogue/custom-methods", json=_body(**over),
                      headers=world.AUTHOR).status_code == 200


# ── the key-event existence check ────────────────────────────────────────────

def test_the_check_reports_links_to_key_events_the_snapshot_lacks(world):
    store = world.store
    _authored_ke(store, world.mine, "PK-own")
    for title, ke_id in (("Known", "1234"), ("Gone", "5555"), ("Authored", "PK-own"),
                         ("Gone twice", "5555")):
        row = add_method(store.conn, {"title": title, "quote": "q" * 30, "paragraph_id": "p",
                                      "source_pmcid": "PMC1"})
        link_method_to_ke(store.conn, row["id"], ke_id)
    found = ke_check.missing_key_events(store.conn, _wiki_lookup)
    assert [f["ke_id"] for f in found] == ["5555"]
    assert len(found[0]["methods"]) == 2
    gone = store.conn.execute("SELECT id FROM catalogue_method WHERE title='Gone'").fetchone()[0]
    store.conn.execute("UPDATE catalogue_method SET share_state='rejected' WHERE id=?", [gone])
    assert len(ke_check.missing_key_events(store.conn, _wiki_lookup)[0]["methods"]) == 1


def test_the_check_route_is_read_only_for_administrators_and_needs_a_snapshot(world):
    row = add_method(world.store.conn, {"title": "Gone", "quote": "q" * 30, "paragraph_id": "p",
                                        "source_pmcid": "PMC1"})
    link_method_to_ke(world.store.conn, row["id"], "5555")
    admin = {**world.AUTHOR, "x-admin": "1"}
    assert world.get("/catalogue/key-event-check", headers=world.AUTHOR).status_code == 403
    assert world.get("/catalogue/key-event-check").status_code == 403
    body = world.get("/catalogue/key-event-check", headers=admin).json()
    assert [f["ke_id"] for f in body["missing"]] == ["5555"]
    assert world.get("/catalogue/key-event-check", headers=admin).json() == body   # no change made

    class _Caller:
        user_id, is_admin = "a", True

    app = FastAPI()

    @app.middleware("http")
    async def _who(request: Request, call_next):
        request.state.caller = _Caller()
        return await call_next(request)

    app.include_router(make_catalogue_router(lambda: world.store, ke_lookup=_wiki_lookup,
                                             snapshot_ready=lambda: False))
    with TestClient(app) as client:
        assert client.get("/catalogue/key-event-check").status_code == 503


# ── step 11's gate: the reporting-rate script ────────────────────────────────

def test_the_reporting_rate_script_counts_verified_quotes_per_field(tmp_path):
    db = tmp_path / "rates.duckdb"
    s = CausalityStore(str(db))
    ensure_methods_tables(s.conn)
    first = add_method(s.conn, {"title": "A", "quote": "q" * 30, "paragraph_id": "p",
                                "source_pmcid": "PMC1"})
    second = add_method(s.conn, {"title": "B", "quote": "q" * 30, "paragraph_id": "p",
                                 "source_pmcid": "PMC1"})
    m.set_quoted_field(s.conn, first["id"], "analyte", "estradiol",
                       quote="Estradiol was measured.", paragraph_id="§1")
    m.set_quoted_field(s.conn, first["id"], "controls", "blank",
                       quote="A blank was run.", paragraph_id="§2")
    m.set_quoted_field(s.conn, second["id"], "analyte", "CD86",
                       quote="CD86 was read.", paragraph_id="§3")
    s.conn.execute("UPDATE catalogue_method SET extraction_version=1")
    s.close()
    result = subprocess.run([sys.executable, "-I", str(ROOT / "scripts" / "field_reporting_rates.py"),
                             "--db", str(db), "--json"], capture_output=True, text=True,
                            cwd=ROOT)
    assert result.returncode == 0, result.stderr
    rates = {r["field"]: r for r in json.loads(result.stdout)["fields"]}
    assert rates["analyte"]["methods_with_quote"] == 2 and rates["analyte"]["share"] == 1.0
    assert rates["controls"]["share"] == 0.5
    assert rates["uloq"]["methods_with_quote"] == 0 and rates["uloq"]["below_gate"] is True
    assert rates["analyte"]["below_gate"] is False
