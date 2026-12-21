"""``PUT /aop/{id}/ke/{ke_id}/annotations``: annotations only, written to the KE entry.

An AOP-Wiki key event is edited through shared ``entity_term`` rows and the
structure of its stored key-event assessments (what the KE workspace reads); an
authored key event gets a new version from the authored store. Neither route to
the entry can reach textual content.

Offline: the AOP and the key events come from the committed fixture snapshot.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.agent import aop_orchestrator as orch
from backend.agent.ke_orchestrator import build_ke_record
from backend.api.aop_routes import make_aop_router
from backend.models.aop import AopKeyEvent, AuthoredOrigin, LevelOrigin
from backend.models.xsd_types import KeyEventStructure
from backend.sources.aopwiki import AopWikiSnapshot, fetch_aop
from backend.store.aop_db import AopStore
from backend.store.authored_db import AuthoredStore
from backend.store.ke_db import KeStore

FIXTURES = Path(__file__).parent.parent / "fixtures" / "aop"


@pytest.fixture()
def snapshot():
    return AopWikiSnapshot(FIXTURES / "two_ker_aop.xml")


@pytest.fixture()
def store(tmp_path, monkeypatch):
    monkeypatch.setenv("PONDER_DATA_DIR", str(tmp_path))
    from backend.store import CausalityStore
    s = CausalityStore(str(tmp_path / "t.duckdb"))
    yield s
    s.close()


@pytest.fixture()
def record(snapshot, store):
    rec = orch.build_record_from_structure(fetch_aop("42", snapshot), snapshot=snapshot)
    AopStore(store).save(rec)
    return rec


@pytest.fixture()
def client(store, snapshot):
    app = FastAPI()
    app.include_router(make_aop_router(lambda: store, lambda: snapshot, {}))
    return TestClient(app)


def _url(record, ke_id):
    return f"/aop/{record.id}/ke/{ke_id}/annotations"


def test_downloads_of_an_unassessed_key_event_carry_the_users_edits(
        client, record, store, snapshot):
    from backend.api.ke_routes import apply_user_edits
    from backend.store import entities_db
    from backend.synthesis.workspace_export import report_text

    ke = record.key_events[0]
    r = client.put(_url(record, ke.id), json={
        "level": "Tissue", "organ_term": "liver", "cell_term": "hepatocyte"})
    assert r.status_code == 200, r.text

    # no assessment of this key event exists: the downloads start from the structure
    fresh = build_ke_record(ke.aopwiki_ke_id, snapshot=snapshot)
    apply_user_edits(fresh, entities_db.ke_user_edits(store.conn, ke.aopwiki_ke_id))
    assert fresh.structure.organ_term.name == "liver"
    assert fresh.structure.biological_organization_level.value == "Tissue"
    assert fresh.fields["cell_term"].author_kind == "user"
    text = report_text("ke", fresh)
    assert "liver" in text and "hepatocyte" in text and "Tissue" in text


def test_a_wiki_key_event_edit_lands_in_the_aop_and_the_entry(
        client, record, store, snapshot):
    ke = record.key_events[0]
    title = ke.title
    KeStore(store).save(build_ke_record(ke.aopwiki_ke_id, snapshot=snapshot))

    r = client.put(_url(record, ke.id), json={
        "level": "Tissue", "organ_term": "liver", "cell_term": "hepatocyte",
        "title": "A rewritten title"})
    assert r.status_code == 200, r.text

    # in this AOP: attributed as the user's placement; text untouched
    saved = AopStore(store).get(record.id).ke(ke.id)
    assert saved.level == "Tissue" and saved.level_origin is LevelOrigin.USER
    assert saved.organ_term == "liver" and saved.cell_term == "hepatocyte"
    assert saved.title == title

    # in the key event's entry: shared rows, and the KE workspace's structure
    rows = dict(store.conn.execute(
        "SELECT field, label FROM entity_term WHERE entity_kind='key_event' "
        "AND entity_id=?", [ke.aopwiki_ke_id]).fetchall())
    assert rows == {"level": "Tissue", "organ_term": "liver", "cell_term": "hepatocyte"}
    entry = KeStore(store).latest(ke.aopwiki_ke_id)
    assert entry.structure.organ_term.name == "liver"
    assert entry.structure.biological_organization_level.value == "Tissue"
    assert entry.fields["cell_term"].text == "hepatocyte"
    assert entry.structure.title == title


def test_only_the_sent_fields_change_and_empty_clears(client, record, store):
    ke = record.key_events[0]
    client.put(_url(record, ke.id), json={"organ_term": "liver", "cell_term": "x"})
    r = client.put(_url(record, ke.id), json={"cell_term": ""})
    assert r.status_code == 200, r.text
    saved = AopStore(store).get(record.id).ke(ke.id)
    assert saved.organ_term == "liver" and saved.cell_term is None
    left = [f for (f,) in store.conn.execute(
        "SELECT field FROM entity_term WHERE entity_kind='key_event' AND entity_id=?",
        [ke.aopwiki_ke_id]).fetchall()]
    assert left == ["organ_term"]


def test_a_level_outside_the_enumeration_is_refused_and_nothing_is_written(
        client, record, store):
    ke = record.key_events[0]
    r = client.put(_url(record, ke.id), json={"level": "Molecule", "organ_term": "liver"})
    assert r.status_code == 422
    assert AopStore(store).get(record.id).ke(ke.id).organ_term is None
    assert store.conn.execute("SELECT COUNT(*) FROM entity_term").fetchone()[0] == 0


def test_an_unknown_key_event_is_404(client, record):
    assert client.put(_url(record, "999999"), json={"organ_term": "x"}).status_code == 404


def test_a_term_no_loaded_ontology_resolves_is_refused(client, record, store):
    ke = record.key_events[0]
    r = client.put(_url(record, ke.id), json={
        "organ_term": "liver", "terms": [{"ontology": "GO", "curie": "GO:0000001"}]})
    assert r.status_code == 422
    assert AopStore(store).get(record.id).ke(ke.id).organ_term is None


def test_an_authored_key_event_gets_a_new_version(client, record, store):
    structure = KeyEventStructure(
        id="PK0001", aop_wiki_id=None, title="Authored event", short_name="Authored",
        description="Written by a person.", origin="custom",
        custom_justification="Not in AOP-Wiki.")
    authored = AuthoredStore(store).create(
        kind="ke", entity_id="PK0001", by="u1",
        payload={"kind": "ke", "structure": structure.model_dump(mode="json")})
    ke = AopKeyEvent(structure=structure, origin=AuthoredOrigin.USER,
                     authored_id="PK0001", authored_version=authored["version"],
                     order_index=9)
    record.key_events.append(ke)
    AopStore(store).save(record)

    r = client.put(_url(record, ke.id), json={"organ_term": "liver", "level": "Organ"})
    assert r.status_code == 200, r.text

    current = AuthoredStore(store).get("PK0001")
    assert current["version"] == 2
    assert current["payload"]["structure"]["organ_term"]["name"] == "liver"
    assert current["payload"]["structure"]["biological_organization_level"] == "Organ"
    assert current["payload"]["structure"]["description"] == "Written by a person."
    # the AOP rests on the version it just made, so it is not reported stale
    saved = AopStore(store).get(record.id).ke(ke.id)
    assert saved.authored_version == 2 and saved.organ_term == "liver"
    assert AuthoredStore(store).stale_in(AopStore(store).get(record.id)) == []
    # and no shared AOP-Wiki rows were written for it
    assert store.conn.execute("SELECT COUNT(*) FROM entity_term").fetchone()[0] == 0


def test_an_event_local_to_the_aop_is_edited_in_the_aop_only(client, record, store):
    local = AopKeyEvent(
        structure=KeyEventStructure(id="user:ke-1", aop_wiki_id=None, title="Local",
                                    short_name="Local", description="d", origin="custom"),
        origin=AuthoredOrigin.USER, order_index=9)
    record.key_events.append(local)
    AopStore(store).save(record)
    r = client.put(_url(record, local.id), json={"organ_term": "liver"})
    assert r.status_code == 200, r.text
    assert AopStore(store).get(record.id).ke(local.id).organ_term == "liver"
    assert store.conn.execute("SELECT COUNT(*) FROM entity_term").fetchone()[0] == 0
