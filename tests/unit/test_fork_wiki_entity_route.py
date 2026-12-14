"""Editing an AOP-Wiki entity forks it, through the API (NH-11, OD-14).

Phase 3 built the fork (``backend/sources/forking.py``) and recorded that the
route calling it was not built (its D3-08). This covers that route.

Where Phase 3's module is absent, as it is in this tree, the route applies the
same re-identification inline and SAYS SO in the stored payload, so a fork
made before the merge can be told from one made after it. The clause that
matters either way is the one asserted here: the ingested structure is
untouched.
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

FIXTURES = Path(__file__).parent.parent / "fixtures" / "aop"


@pytest.fixture()
def client(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
        monkeypatch.setenv("PONDER_DATA_DIR", tmp)
        monkeypatch.setenv("PONDER_AUTH", "on")
        import importlib

        import backend.api.app as app_mod
        importlib.reload(app_mod)
        from backend.ingestion import AopWikiSnapshot

        with TestClient(app_mod.app) as c:
            app_mod._snapshot = AopWikiSnapshot(FIXTURES / "two_ker_aop.xml")
            c.app_mod = app_mod               # type: ignore[attr-defined]
            yield c


def _admin(c):
    r = c.post("/auth/login", json={"email": "admin@ponder.test",
                                    "password": "ponder-test-admin-pw"})
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_forking_a_wiki_key_event_leaves_the_snapshot_structure_identical(client):
    from backend.ingestion import fetch_ke

    headers = _admin(client)
    before = fetch_ke("100", client.app_mod._snapshot).model_dump_json()

    r = client.post("/authored/ke/from-wiki", headers=headers,
                    json={"wiki_id": "100"})
    assert r.status_code == 200, r.text

    after = fetch_ke("100", client.app_mod._snapshot).model_dump_json()
    assert after == before


def test_the_fork_is_a_ponder_entity_that_names_what_it_proposes(client):
    headers = _admin(client)
    r = client.post("/authored/ke/from-wiki", headers=headers,
                    json={"wiki_id": "100"})
    record = r.json()
    structure = record["payload"]["structure"]

    assert record["derived_from"] == "100"
    assert structure["aop_wiki_id"] is None
    assert structure["source"] == "Other"
    assert structure["source_internal_id"] == record["id"]
    # NF-12 (Phase 3) is canonical: the XSD ``@id`` is a GUID of Ponder's
    # own, derived from the local id, and the local id travels in
    # ``source_internal_id``. Two entities carrying one GUID is what that
    # separation prevents, so the relation is asserted rather than equality.
    from backend.sources.identifiers import guid_for
    assert structure["id"] == guid_for(record["id"])
    assert "proposed revision of Event 100" in record["payload"]["fork_note"]
    # The route says which module produced the fork, so a fork made before
    # NH-11 merges is distinguishable from one made after.
    assert record["payload"]["forked_by_module"]


def test_the_fork_keeps_the_title_and_description_it_proposes_to_revise(client):
    from backend.ingestion import fetch_ke

    headers = _admin(client)
    source = fetch_ke("100", client.app_mod._snapshot)
    record = client.post("/authored/ke/from-wiki", headers=headers,
                         json={"wiki_id": "100"}).json()
    assert record["payload"]["structure"]["title"] == source.title
    assert record["payload"]["structure"]["description"] == source.description


def test_a_relationship_forks_the_same_way(client):
    headers = _admin(client)
    r = client.post("/authored/ker/from-wiki", headers=headers,
                    json={"wiki_id": "1688"})
    assert r.status_code == 200, r.text
    record = r.json()
    assert record["kind"] == "ker"
    assert record["derived_from"] == "1688"
    assert "proposed revision of Relationship 1688" in record["payload"]["fork_note"]


def test_a_fork_is_editable_where_the_wiki_entity_was_not(client):
    headers = _admin(client)
    forked = client.post("/authored/ke/from-wiki", headers=headers,
                         json={"wiki_id": "100"}).json()
    edited = client.put(f"/authored/ke/{forked['id']}",
                        headers={**headers, "If-Match": forked["etag"]},
                        json={"title": "A proposed revision of the title",
                              "description": "Rewritten by the author."})
    assert edited.status_code == 200, edited.text
    assert edited.json()["version"] == 2
    assert edited.json()["payload"]["structure"]["title"] == \
        "A proposed revision of the title"
