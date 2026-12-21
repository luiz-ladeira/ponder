"""
Custom methods: a method typed by hand, private until the author shares it.

Decisions under test (owner request of 2026-12-17, data steward's safeguards):

* a hand-entered row is the user's statement: ``origin = user_entered``, never above
  ``ponder_proposed``, ``draft`` ("not reviewed") until a curator decides, a closed
  ``validation_state`` list, a recorded source kind;
* it is private by default; sharing with projects or all users is explicit,
  and the platform needs a consent to the contribution licence;
* ONE read-layer filter: a private row reaches no consumer of a non-author, not the
  lists, the detail, the by-key-event view, coverage, the three exports, the EMOD
  assay view, the reference list, the per-field quotes or the reuse matcher;
* the author or the owner of a project it is shared into may change or remove it; a
  row somebody else linked is withdrawn (content removed), not deleted.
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
from backend.catalogue import coverage as coverage_view
from backend.catalogue import extractor
from backend.catalogue import methods as m
from backend.catalogue import scope
from backend.catalogue import visibility as vis
from backend.catalogue.store import add_method, link_method_to_ke
from backend.export import catalogue_export as export
from backend.export.source_licence import EXPORT_QUOTE_MAX_CHARS
from backend.store import methods_db
from backend.store.db import CausalityStore
from backend.store.methods_db import ensure_methods_tables

TITLE = "Private aromatase read-out"


class _Caller:
    def __init__(self, user_id: str, is_admin: bool = False):
        self.user_id = user_id
        self.is_admin = is_admin


@pytest.fixture()
def world(tmp_path: Path):
    store = CausalityStore(str(tmp_path / "custom.duckdb"))
    ensure_methods_tables(store.conn)
    author = store.create_user(name="Author", email="author@example.test", password="pw-12345678")
    peer = store.create_user(name="Peer", email="peer@example.test", password="pw-12345678")
    rival = store.create_user(name="Rival", email="rival@example.test", password="pw-12345678")
    stranger = store.create_user(name="Stranger", email="stranger@example.test",
                                 password="pw-12345678")
    mine = store.create_project(name="Mine", owner_id=author["id"])
    shared = store.create_project(name="Shared", owner_id=peer["id"])
    other = store.create_project(name="Other", owner_id=rival["id"])
    store.set_membership(project_id=mine["id"], user_id=peer["id"], rights="full",
                         granted_by=author["id"])
    store.set_membership(project_id=shared["id"], user_id=author["id"], rights="full",
                         granted_by=peer["id"])
    _assess(store, [mine["id"], shared["id"], other["id"]], "398")
    app = FastAPI()

    @app.middleware("http")
    async def _who(request: Request, call_next):
        user = request.headers.get("x-user")
        request.state.caller = _Caller(user, request.headers.get("x-admin") == "1") if user else None
        request.state.rights = request.headers.get("x-rights") or None
        return await call_next(request)

    app.include_router(make_catalogue_router(lambda: store, ke_lookup=_wiki_lookup))
    with TestClient(app) as client:
        client.store = store
        client.mine, client.shared, client.other = mine["id"], shared["id"], other["id"]
        client.AUTHOR = {"x-user": author["id"], "x-rights": "full"}
        client.PEER = {"x-user": peer["id"], "x-rights": "full"}       # in Mine and Shared
        client.RIVAL = {"x-user": rival["id"], "x-rights": "full"}     # in Other only
        client.STRANGER = {"x-user": stranger["id"]}                   # in no project
        client.ids = {"author": author["id"], "peer": peer["id"], "rival": rival["id"]}
        yield client
    store.close()


def _assess(store, project_ids: list[str], ke_id: str) -> None:
    """One key-event assessment, held by every project in ``project_ids``."""
    payload = {"structure": {"title": "Cell activation", "biological_organization_level": "Cellular"}}
    eid = f"ke-{ke_id}"
    store.conn.execute(
        "INSERT INTO ke_evaluations (id, ke_id, version, snapshot_ver, complete, payload, "
        "created_at) VALUES (?,?,?,?,?,?,?)",
        [eid, ke_id, 1, "s", True, json.dumps(payload), datetime.now(timezone.utc)])
    for pid in project_ids:
        store.conn.execute(
            "INSERT INTO project_items (project_id, item_kind, item_id, added_at, added_by) "
            "VALUES (?,?,?,?,?)", [pid, "ke_eval", eid, datetime.now(timezone.utc), "x"])


class _Snapshot:
    """An AOP-Wiki snapshot that knows one key event, 1234, which no project has assessed."""

    def ke_summary(self, ke_id):
        return {"title": "Aromatase inhibition", "level": "Molecular"} if ke_id == "1234" else None


def _wiki_lookup(ke_id: str):
    found = _Snapshot().ke_summary(ke_id)
    return {"ke_id": ke_id, **found} if found else None


def _authored_ke(store, project_id: str, ke_id: str) -> None:
    now = datetime.now(timezone.utc)
    store.conn.execute(
        "INSERT INTO authored_entities (id, kind, current_ver, created_at) VALUES (?,?,?,?)",
        [ke_id, "ke", 1, now])
    store.conn.execute(
        "INSERT INTO authored_entity_versions (entity_id, version, payload, etag, created_at) "
        "VALUES (?,?,?,?,?)",
        [ke_id, 1, json.dumps({"structure": {"title": "My own event",
                                              "biological_organization_level": "Tissue"}}), "e", now])
    store.conn.execute(
        "INSERT INTO project_items (project_id, item_kind, item_id, added_at, added_by) "
        "VALUES (?,?,?,?,?)", [project_id, "authored_ke", ke_id, now, "x"])


def _body(**over) -> dict:
    body = {"title": TITLE, "description": "Reads oestrogen output.", "analyte": "estradiol",
            "sample_matrix": "cell medium", "measurement_principle": "ELISA",
            "limit_of_detection": "0.1 nM",
            "controls": "letrozole", "source_kind": "in_house_sop",
            "source_basis": "Our lab SOP 12", "validation_state": "single_use",
            "ke_ids": ["398"]}
    body.update(over)
    return body


def _create(client, who=None, **over) -> dict:
    response = client.post("/catalogue/custom-methods",
                           json=_body(**over), headers=who or client.AUTHOR)
    assert response.status_code == 200, response.text
    return response.json()["method"]


def _paper_method(store, ke_id: str = "398") -> str:
    row = add_method(store.conn, {
        "title": "Reporter assay", "description": "x", "method_kind": "assay",
        "quote": "The assay reads a reporter after one hour of exposure.",
        "paragraph_id": "p1", "source_pmcid": "PMC1"})
    m.set_emod_fields(store.conn, row["id"], {
        "authority": "ponder_curated", "study_type": "in vitro",
        "detection_technology": "luminescence", "_agent": "curator"})
    store.conn.execute("UPDATE catalogue_method SET curated_by='curator' WHERE id=?", [row["id"]])
    link_method_to_ke(store.conn, row["id"], ke_id)
    return row["id"]


def _everything_a_viewer_can_reach(client, who, project_id) -> str:
    """Every route that lists or shows methods, as one string to search."""
    pid = project_id
    parts = [
        client.get("/catalogue/explore", headers=who).text,
        client.get("/catalogue/methods", headers=who).text,
        client.get("/catalogue/key-events/398/methods", headers=who).text,
        client.get("/catalogue/reference-methods", headers=who).text,
        client.get(f"/catalogue/projects/{pid}/methods", headers=who).text,
        client.get(f"/catalogue/projects/{pid}/coverage", headers=who).text,
        client.get(f"/catalogue/projects/{pid}/drafts", headers=who).text,
    ]
    for fmt in ("csv", "json", "emod"):
        parts.append(client.get(f"/catalogue/projects/{pid}/export?format={fmt}", headers=who).text)
    return "\n".join(parts)


# ── the schema ────────────────────────────────────────────────────────────────

def test_migration_46_adds_the_columns_and_backfills_origin(tmp_path):
    store = CausalityStore(str(tmp_path / "m.duckdb"))
    ensure_methods_tables(store.conn)
    cols = methods_db._columns(store.conn, "catalogue_method")
    assert {n for n, _ in methods_db.USER_COLUMNS} <= cols
    row = add_method(store.conn, {"title": "Seeded", "quote": "q" * 30, "paragraph_id": "p",
                                  "source_pmcid": "PMC1"})
    m.set_emod_fields(store.conn, row["id"], {"seed_key": "m2a:1"})
    methods_db._migrate_46(store.conn)
    assert store.conn.execute("SELECT origin, visibility FROM catalogue_method WHERE id=?",
                              [row["id"]]).fetchone() == ("seeded", "catalogue")
    store.close()


# ── entering a method ─────────────────────────────────────────────────────────

def test_a_typed_method_is_private_draft_and_the_users_statement(world):
    row = _create(world)
    assert row["origin"] == "user_entered" and row["visibility"] == "private"
    assert row["share_state"] == "draft" and row["authority"] == "ponder_proposed"
    assert row["validation_state"] == "single_use" and row["source_kind"] == "in_house_sop"
    assert row["own"] is True and row["created_by"] == world.ids["author"]
    assert row["public_id"].startswith("PM")
    # No quote and no paragraph: the "quote or empty" rule is for extracted rows.
    assert row["quote"] == "" and row["paragraph_id"] == ""


def test_authority_never_rises_above_proposed(world):
    row = _create(world)
    world.store.conn.execute(
        "UPDATE catalogue_method SET authority='ponder_curated', curated_by='curator' WHERE id=?",
        [row["id"]])
    assert auth.effective_authority(m.read_method(world.store.conn, row["id"])) == "ponder_proposed"


def test_the_creation_is_logged(world):
    row = _create(world)
    notes = [p["note"] for p in m.provenance_of(world.store.conn, "catalogue_method", row["id"])]
    assert any("created" in n for n in notes)


@pytest.mark.parametrize("over,needle", [
    ({"validation_state": "excellent"}, "validation_state"),
    ({"source_kind": "rumour"}, "source_kind"),
    ({"title": "  "}, "needs a name"),
    ({"source_url": "javascript:alert(1)"}, "http"),
    ({"source_doi": "not-a-doi"}, "DOI"),
    ({"study_type": "in silico?"}, "study_type"),
    ({"quote": "x" * (EXPORT_QUOTE_MAX_CHARS + 1), "source_kind": "publication",
      "source_doi": "10.1000/abc"}, "limited to"),
    ({"quote": "short quote", "source_kind": "vendor"}, "publication"),
    ({"ke_ids": []}, "key event"),
])
def test_invalid_entries_are_refused(world, over, needle):
    response = world.post("/catalogue/custom-methods",
                          json=_body(**over), headers=world.AUTHOR)
    assert response.status_code == 400 and needle in response.json()["detail"]


@pytest.mark.parametrize("over", [{"source_basis": "", "source_kind": "vendor"},
                                  {"source_kind": ""},
                                  {"source_kind": "other", "source_basis": "", "source_doi": "10.1000/abc"},
                                  {"measurement_principle": ""}])
def test_an_entry_missing_a_required_field_is_saved_as_a_draft(world, over):
    row = _create(world, **over)
    assert row["entry_status"] == "draft"


def test_other_is_a_source_kind_and_needs_its_basis_text(world):
    assert _create(world, source_kind="other", source_basis="Colleague's bench protocol")["source_kind"] == "other"


def test_none_is_a_recorded_source_and_needs_no_text(world):
    row = _create(world, source_kind="none", source_basis="")
    assert row["source_kind"] == "none"


def test_a_key_event_outside_the_callers_projects_is_refused(world):
    response = world.post("/catalogue/custom-methods",
                          json=_body(ke_ids=["9999"]), headers=world.AUTHOR)
    assert response.status_code == 400


def test_an_unassessed_aop_wiki_key_event_is_accepted_and_shown_with_its_title(world):
    row = _create(world, ke_ids=["1234"])
    world.post(f"/catalogue/custom-methods/{row['id']}/visibility", headers=world.AUTHOR,
               json={"visibility": "platform", "consent": True})
    body = world.get("/catalogue/explore", headers=world.STRANGER).json()
    link = body["methods"][0]["links"][0]
    assert (link["ke_id"], link["ke_title"], link["ke_level"]) == ("1234", "Aromatase inhibition", "Molecular")
    assert world.get(f"/catalogue/methods/{row['id']}", headers=world.STRANGER).status_code == 200


def test_an_authored_key_event_of_the_callers_project_is_accepted(world):
    _authored_ke(world.store, world.mine, "PK0001")
    assert _create(world, ke_ids=["PK0001"])["visibility"] == "private"


def test_an_unknown_key_event_is_refused_with_a_clear_message(world):
    response = world.post("/catalogue/custom-methods",
                          json=_body(ke_ids=["398", "777777"]), headers=world.AUTHOR)
    assert response.status_code == 400 and "777777" in response.json()["detail"]
    assert "AOP-Wiki" in response.json()["detail"]


def test_a_private_authored_key_event_of_another_project_is_refused(world):
    _authored_ke(world.store, world.other, "PK0002")
    response = world.post("/catalogue/custom-methods", json=_body(ke_ids=["PK0002"]),
                          headers=world.AUTHOR)
    assert response.status_code == 400
    row = _create(world)
    edit = world.patch(f"/catalogue/custom-methods/{row['id']}", json={"ke_ids": ["PK0002"]},
                       headers=world.AUTHOR)
    assert edit.status_code == 400


def test_edit_accepts_an_unassessed_wiki_key_event(world):
    row = _create(world)
    done = world.patch(f"/catalogue/custom-methods/{row['id']}", json={"ke_ids": ["398", "1234"]},
                       headers=world.AUTHOR)
    assert done.status_code == 200


# ── a method entered by a user who belongs to no project ────────────────────────────────

def test_a_user_in_no_project_may_enter_a_method_for_all_users_and_owns_it(world):
    refused = world.post("/catalogue/custom-methods", json=_body(ke_ids=["1234"], visibility="platform"), headers=world.STRANGER)
    assert refused.status_code == 400 and "consent" in refused.json()["detail"]
    # A user in no project may enter one: the author owns the row.
    row = world.post("/catalogue/custom-methods", headers=world.STRANGER,
                     json=_body(ke_ids=["1234"], consent=True, visibility="platform")).json()["method"]
    assert row["visibility"] == "platform" and row["licence_consent"] is True
    for who in (world.AUTHOR, world.RIVAL):
        assert [r["title"] for r in world.get("/catalogue/explore", headers=who).json()["methods"]] == [TITLE]
    assert world.store.conn.execute(
        "SELECT COUNT(*) FROM project_items WHERE item_kind='catalogue_row' AND item_id=?",
        [row["id"]]).fetchone()[0] == 0
    url = f"/catalogue/custom-methods/{row['id']}"
    assert world.patch(url, json={"title": "Hijack"}, headers=world.AUTHOR).status_code == 404
    assert world.patch(url, json={"title": "Mine"}, headers=world.STRANGER).status_code == 200
    assert world.delete(url, headers=world.STRANGER).json() == {"outcome": "withdrawn"}


def test_sharing_into_a_project_needs_membership_of_that_project(world):
    refused = world.post("/catalogue/custom-methods", headers=world.AUTHOR,
                         json=_body(visibility="projects", project_ids=[world.other]))
    assert refused.status_code == 403
    ok = world.post("/catalogue/custom-methods", headers=world.AUTHOR,
                    json=_body(visibility="projects", project_ids=[world.shared]))
    assert ok.status_code == 200 and ok.json()["method"]["visibility"] == "projects"


def test_the_create_route_needs_a_signed_in_user(world):
    assert world.post("/catalogue/custom-methods", json=_body(consent=True)).status_code == 401


# ── private means private: every consumer ─────────────────────────────────────

def test_a_private_row_reaches_no_consumer_of_anybody_else(world):
    row = _create(world)
    world.store.conn.execute(
        "INSERT INTO catalogue_method_field (method_id, field, value, quote, paragraph_id, "
        "quote_sha256, recorded_at) VALUES (?,?,?,?,?,?,?)",
        [row["id"], "analyte", "estradiol", "SECRETQUOTE", "p1", "h", datetime.now(timezone.utc)])
    seen_by_author = _everything_a_viewer_can_reach(world, world.AUTHOR, world.mine)
    assert TITLE in seen_by_author
    for who, pid in ((world.PEER, world.mine), (world.PEER, world.shared),
                     (world.RIVAL, world.other), (world.STRANGER, world.other)):
        blob = _everything_a_viewer_can_reach(world, who, pid)
        assert TITLE not in blob and "SECRETQUOTE" not in blob and row["public_id"] not in blob
        assert world.get(f"/catalogue/methods/{row['id']}", headers=who).status_code == 404
        assert world.get(f"/catalogue/methods/{row['public_id']}", headers=who).status_code == 404


def test_the_read_layer_hides_a_private_row_from_the_library_consumers(world):
    row = _create(world)
    conn, rival = world.store.conn, vis.Viewer(world.ids["rival"], (world.other,))
    author = vis.Viewer(world.ids["author"], (world.mine, world.shared))
    ke_scope = scope.assessed_kes(conn, None)
    assert [r["id"] for r in m.methods_for_ke(conn, "398", viewer=author)] == [row["id"]]
    assert m.methods_for_ke(conn, "398", viewer=rival) == []
    assert m.methods_for_ke(conn, "398") == []                    # no viewer: anonymous
    assert sum(m.polarity_census(conn, "398", rival).values()) == 0
    assert sum(m.polarity_census(conn, "398", author).values()) == 1
    assert m.field_quotes_of(conn, row["id"], rival) == {}
    assert coverage_view.coverage(conn, ke_scope, rival)["totals"]["covered"] == 0
    assert coverage_view.coverage(conn, ke_scope, author)["totals"]["covered"] == 1
    assert export.project_rows(conn, ke_scope, viewer=rival) == []
    assert len(export.project_rows(conn, ke_scope, viewer=author)) == 1
    assert TITLE not in export.csv_export(conn, ["398"], viewer=rival)
    assert TITLE not in json.dumps(export.graph_for_key_event(conn, "398", viewer=rival))
    assert TITLE not in export.csv_export(conn, ["398"])
    assert TITLE in export.csv_export(conn, ["398"], viewer=author)
    # The EMOD view carries no private row at all, whoever asks.
    titles = [r[0] for r in conn.execute("SELECT title FROM catalogue_assay").fetchall()]
    assert TITLE not in titles


def test_the_reuse_matcher_never_merges_into_a_user_row(world):
    row = _create(world, test_system="MCF-7")
    found = extractor._default_reuse_matcher(
        world.store.conn, {"title": TITLE.upper(), "test_system": "mcf-7"})
    assert found is None


def test_extracted_rows_stay_visible_as_before(world):
    _paper_method(world.store)
    for who, pid in ((world.AUTHOR, world.mine), (world.RIVAL, world.other)):
        body = world.get(f"/catalogue/projects/{pid}/methods", headers=who).json()
        assert [x["title"] for g in body["key_events"] for x in g["methods"]] == ["Reporter assay"]
    assert world.get("/catalogue/methods", headers=world.STRANGER).json()["methods"] == []


def test_exports_never_carry_who_typed_a_row(world):
    row = _create(world)
    world.post(f"/catalogue/custom-methods/{row['id']}/visibility", headers=world.AUTHOR,
               json={"visibility": "projects", "project_ids": [world.mine]})
    for fmt in ("csv", "json", "emod"):
        text = world.get(f"/catalogue/projects/{world.mine}/export?format={fmt}",
                         headers=world.PEER).text
        assert TITLE in text or fmt == "emod"
        assert world.ids["author"] not in text and "created_by" not in text


# ── sharing ───────────────────────────────────────────────────────────────────

def test_project_sharing_reaches_the_members_of_that_project_only(world):
    row = _create(world)
    response = world.post(f"/catalogue/custom-methods/{row['id']}/visibility",
                          headers=world.AUTHOR,
                          json={"visibility": "projects", "project_ids": [world.shared]})
    assert response.status_code == 200
    assert response.json()["method"]["visibility"] == "projects"
    assert TITLE in world.get("/catalogue/explore", headers=world.PEER).text
    detail = world.get(f"/catalogue/methods/{row['id']}", headers=world.PEER).json()
    assert "created_by" not in detail["method"] and detail["method"]["own"] is False
    assert all(p["agent"] == "" for p in detail["provenance"])
    for who in (world.RIVAL, world.STRANGER):
        assert TITLE not in world.get("/catalogue/explore", headers=who).text
        assert world.get(f"/catalogue/methods/{row['id']}", headers=who).status_code == 404
    items = world.store.conn.execute(
        "SELECT project_id FROM project_items WHERE item_kind='catalogue_row' AND item_id=?",
        [row["id"]]).fetchall()
    assert items == [(world.shared,)]


def test_a_user_can_share_only_into_projects_they_belong_to(world):
    row = _create(world)
    response = world.post(f"/catalogue/custom-methods/{row['id']}/visibility",
                          headers=world.AUTHOR,
                          json={"visibility": "projects", "project_ids": [world.other]})
    assert response.status_code == 403
    response = world.post(f"/catalogue/custom-methods/{row['id']}/visibility",
                          headers=world.AUTHOR, json={"visibility": "projects", "project_ids": []})
    assert response.status_code == 400


def test_platform_sharing_needs_consent_and_reaches_every_approved_user(world):
    row = _create(world)
    refused = world.post(f"/catalogue/custom-methods/{row['id']}/visibility",
                         headers=world.AUTHOR, json={"visibility": "platform"})
    assert refused.status_code == 400 and "consent" in refused.json()["detail"]
    ok = world.post(f"/catalogue/custom-methods/{row['id']}/visibility", headers=world.AUTHOR,
                    json={"visibility": "platform", "consent": True}).json()["method"]
    assert ok["contribution_licence"] == "CC-BY-4.0" and ok["licence_consent"] is True
    for who in (world.PEER, world.RIVAL, world.STRANGER):
        body = world.get("/catalogue/explore", headers=who).json()
        assert [r["title"] for r in body["methods"]] == [TITLE]
        assert body["methods"][0]["links"][0]["ke_id"] == "398"
        assert "created_by" not in body["methods"][0]
        assert world.get(f"/catalogue/methods/{row['id']}", headers=who).status_code == 200
        assert TITLE in world.get("/catalogue/methods", headers=who).text
    notes = [p["note"] for p in m.provenance_of(world.store.conn, "catalogue_method", row["id"])]
    assert any("consent" in n for n in notes)
    # Going back to private takes it away from everybody else again.
    world.post(f"/catalogue/custom-methods/{row['id']}/visibility", headers=world.AUTHOR,
               json={"visibility": "private"})
    assert world.get("/catalogue/explore", headers=world.RIVAL).json()["methods"] == []
    assert world.store.conn.execute(
        "SELECT licence_consent FROM catalogue_method WHERE id=?", [row["id"]]).fetchone() == (False,)


def test_create_with_platform_visibility_checks_consent_before_storing(world):
    response = world.post("/catalogue/custom-methods",
                          json=_body(visibility="platform"), headers=world.AUTHOR)
    assert response.status_code == 400
    assert world.store.conn.execute(
        "SELECT COUNT(*) FROM catalogue_method WHERE origin='user_entered'").fetchone()[0] == 0
    row = world.post("/catalogue/custom-methods",
                     json=_body(visibility="platform", consent=True),
                     headers=world.AUTHOR).json()["method"]
    assert row["visibility"] == "platform"


# ── editing ───────────────────────────────────────────────────────────────────

def test_only_the_author_or_a_project_owner_may_edit(world):
    row = _create(world)
    url = f"/catalogue/custom-methods/{row['id']}"
    assert world.patch(url, json={"title": "Hijacked"}, headers=world.PEER).status_code == 404
    assert world.patch(url, json={"title": "Hijacked"}, headers=world.RIVAL).status_code == 404
    done = world.patch(url, json={"title": "Renamed", "validation_state": "oecd_tg"},
                       headers=world.AUTHOR).json()["method"]
    assert done["title"] == "Renamed" and done["validation_state"] == "oecd_tg"
    # The owner of a project it is shared into may edit it too.
    world.post(f"{url}/visibility", headers=world.AUTHOR,
               json={"visibility": "projects", "project_ids": [world.shared]})
    assert world.patch(url, json={"controls": "DMSO"}, headers=world.PEER).status_code == 200
    assert world.patch(url, json={"validation_state": "nonsense"},
                       headers=world.AUTHOR).status_code == 400


# ── deleting ──────────────────────────────────────────────────────────────────

def test_a_private_unlinked_row_is_deleted_for_real(world):
    row = _create(world)
    url = f"/catalogue/custom-methods/{row['id']}"
    assert world.delete(url, headers=world.PEER).status_code == 404
    assert world.delete(url, headers=world.AUTHOR).json() == {"outcome": "deleted"}
    conn = world.store.conn
    assert conn.execute("SELECT COUNT(*) FROM catalogue_method WHERE id=?", [row["id"]]).fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM method_ke_link WHERE method_id=?",
                        [row["id"]]).fetchone()[0] == 0


def test_a_shared_row_is_withdrawn_with_a_content_free_tombstone(world):
    row = _create(world)
    url = f"/catalogue/custom-methods/{row['id']}"
    world.post(f"{url}/visibility", headers=world.AUTHOR,
               json={"visibility": "platform", "consent": True})
    assert world.delete(url, headers=world.AUTHOR).json() == {"outcome": "withdrawn"}
    kept = world.store.conn.execute(
        "SELECT title, description, analyte, created_by, visibility, share_state "
        "FROM catalogue_method WHERE id=?", [row["id"]]).fetchone()
    assert kept == ("[withdrawn]", "", "", "", "private", "rejected")
    for who in (world.AUTHOR, world.PEER, world.RIVAL, world.STRANGER):
        assert TITLE not in _everything_a_viewer_can_reach(world, who, world.mine if who is not world.RIVAL else world.other)
        assert world.get(f"/catalogue/methods/{row['id']}", headers=who).status_code == 404


def test_a_row_somebody_else_linked_is_withdrawn_not_deleted(world):
    row = _create(world)
    link_method_to_ke(world.store.conn, row["id"], "400", linked_by=world.ids["peer"])
    assert world.delete(f"/catalogue/custom-methods/{row['id']}",
                        headers=world.AUTHOR).json() == {"outcome": "withdrawn"}
    assert world.store.conn.execute(
        "SELECT COUNT(*) FROM catalogue_method WHERE id=?", [row["id"]]).fetchone()[0] == 1


def test_a_project_owner_may_remove_a_row_shared_into_their_project(world):
    row = _create(world)
    url = f"/catalogue/custom-methods/{row['id']}"
    world.post(f"{url}/visibility", headers=world.AUTHOR,
               json={"visibility": "projects", "project_ids": [world.shared]})
    assert world.delete(url, headers=world.PEER).json() == {"outcome": "withdrawn"}   # PEER owns Shared


# ── reviewing ─────────────────────────────────────────────────────────────────

def test_the_author_cannot_accept_their_own_method(world):
    row = _create(world)
    world.post(f"/catalogue/custom-methods/{row['id']}/visibility", headers=world.AUTHOR,
               json={"visibility": "projects", "project_ids": [world.mine]})
    drafts = world.get(f"/catalogue/projects/{world.mine}/drafts", headers=world.PEER).json()
    assert [p["method"]["title"] for p in drafts["proposals"]] == [TITLE]
    assert "created_by" not in drafts["proposals"][0]["method"]
    url = f"/catalogue/projects/{world.mine}/methods/{row['id']}/decision"
    assert world.post(url, json={"decision": "accept"}, headers=world.AUTHOR).status_code == 403
    assert world.post(url, json={"decision": "edit", "edits": {"controls": "x"}},
                      headers=world.RIVAL).status_code == 404


# ── draft and complete ───────────────────────────────────────────────────────

def _draft_store(tmp_path):
    from backend.store.db import CausalityStore
    return CausalityStore(str(tmp_path / "draft.duckdb"))


def test_a_method_missing_a_required_field_is_saved_as_a_draft(tmp_path):
    from backend.catalogue import user_methods as um
    store = _draft_store(tmp_path)
    row = um.create(store.conn, {"title": "Half-typed ELISA"}, user_id="u1", ke_ids=["1"])
    assert row["entry_status"] == "draft" and row["visibility"] == "private"
    with pytest.raises(ValueError, match="mark the method complete before sharing"):
        um.set_visibility(store.conn, row["id"], "platform", user_id="u1", consent=True)
    store.close()


def test_filling_the_required_fields_makes_it_complete_and_shareable(tmp_path):
    from backend.catalogue import user_methods as um
    store = _draft_store(tmp_path)
    row = um.create(store.conn, {"title": "ELISA"}, user_id="u1", ke_ids=["1"])
    done = um.edit(store.conn, row["id"], {"measurement_principle": "sandwich immunoassay",
                                           "source_kind": "none"}, user_id="u1")
    assert done["entry_status"] == "complete"
    shared = um.set_visibility(store.conn, row["id"], "projects", user_id="u1",
                               project_ids=["p1"])
    assert shared["visibility"] == "projects"
    with pytest.raises(ValueError, match="keep its required fields"):
        um.edit(store.conn, row["id"], {"measurement_principle": ""}, user_id="u1")
    store.close()


def test_the_required_list_names_what_is_missing():
    from backend.catalogue import user_methods as um
    assert um.missing_required({"title": "x"}, 0) == ["key_event", "measurement_principle", "source"]
    assert um.missing_required({"title": "x", "measurement_principle": "p",
                                "source_kind": "other"}, 1) == ["source"]
    assert um.missing_required({"title": "x", "measurement_principle": "p",
                                "source_kind": "none"}, 1) == []


# ── study type: the closed list ──────────────────────────────────────────────

STUDY_TYPES = ["in vitro", "in vivo", "ex vivo", "in silico", "in chemico",
               "human observational", "clinical", "other/unclear"]


@pytest.mark.parametrize("value", STUDY_TYPES)
def test_every_study_type_on_the_list_is_accepted(world, value):
    assert _create(world, study_type=value)["study_type"] == value


def test_a_study_type_off_the_list_is_refused_on_create_and_update(world):
    bad = world.post("/catalogue/custom-methods", json=_body(study_type="in cellulo"),
                     headers=world.AUTHOR)
    assert bad.status_code == 400
    made = _create(world)
    assert made["study_type"] == ""                     # not stated until somebody says
    edit = world.patch(f"/catalogue/custom-methods/{made['id']}",
                       json={"study_type": "clinical"}, headers=world.AUTHOR)
    assert edit.status_code == 200 and edit.json()["method"]["study_type"] == "clinical"
    bad = world.patch(f"/catalogue/custom-methods/{made['id']}",
                      json={"study_type": "wet lab"}, headers=world.AUTHOR)
    assert bad.status_code == 400


def test_the_list_route_filters_by_study_type(world):
    _create(world, title="A", study_type="ex vivo")
    _create(world, title="B", study_type="in vivo")
    got = world.get("/catalogue/methods?study_type=ex vivo", headers=world.AUTHOR)
    assert [r["title"] for r in got.json()["methods"]] == ["A"]
    assert world.get("/catalogue/methods?study_type=bogus", headers=world.AUTHOR).status_code == 400


def test_the_extraction_prompt_offers_the_same_list():
    from backend.catalogue import prompt
    from backend.vocab.terms import notations
    line = next(l for l in prompt.INSTRUCTION.splitlines() if l.strip().startswith("study_type"))
    assert all(v in line for v in notations("m2a_study_type") if v != "human")
