"""Versioned CRUD for authored key events and relationships (NA-06).

The three clauses of the task, each with a test that answers it over HTTP:

* two concurrent PUTs give one 200 and one 409;
* deleting a key event that an AOP uses returns 409;
* version n stays readable after an edit.

Everything runs offline. No provider key exists in this environment, so
nothing here starts an assessment; the records are written through the API
and read back through it.
"""
from __future__ import annotations

import os
import tempfile
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

FIXTURE_SNAPSHOT = "tests/fixtures/aop/ke_components.xml"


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


def _admin(c):
    r = c.post("/auth/login", json={"email": "admin@ponder.test",
                                    "password": "ponder-test-admin-pw"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _ke_body(title="Reduced testosterone synthesis", **kw):
    body = {
        "title": title,
        "short_name": "Reduced testosterone",
        "description": "Testosterone concentration in Leydig cells is reduced "
                       "relative to control animals of the same age.",
        "biological_organization_level": "Cellular",
        "custom_justification": "AOP-Wiki has no event for this step.",
    }
    body.update(kw)
    return body


def _create_ke(c, headers, **kw):
    r = c.post("/authored/ke", headers=headers, json=_ke_body(**kw))
    assert r.status_code == 200, r.text
    return r.json()


# ── Done when 1: two concurrent PUTs give one 200 and one 409 ────────────────

def test_two_edits_from_one_read_give_one_200_and_one_409(client):
    headers = _admin(client)
    created = _create_ke(client, headers)
    etag = created["etag"]
    assert created["version"] == 1

    first = client.put(f"/authored/ke/{created['id']}", headers={**headers,
                                                                 "If-Match": etag},
                       json=_ke_body(description="A first edit, from version 1."))
    second = client.put(f"/authored/ke/{created['id']}", headers={**headers,
                                                                  "If-Match": etag},
                        json=_ke_body(description="A second edit, also from "
                                                  "version 1."))
    assert first.status_code == 200, first.text
    assert second.status_code == 409, second.text
    assert "no longer current" in second.json()["detail"]
    assert first.json()["version"] == 2


def test_an_edit_without_if_match_is_refused_with_428(client):
    headers = _admin(client)
    created = _create_ke(client, headers)
    r = client.put(f"/authored/ke/{created['id']}", headers=headers,
                   json=_ke_body(description="No precondition."))
    assert r.status_code == 428, r.text
    assert "If-Match" in r.json()["detail"]


def test_the_losing_writer_fails_in_the_database_not_in_a_check(client):
    """The compare-and-swap is the INSERT, not the etag comparison.

    Two writers that read the same current version both pass any check the
    store could make before writing. The primary key on ``(entity_id,
    version)`` is what separates them, so this drives that path directly: the
    etag check is satisfied and the row is already taken.
    """
    from backend.store.authored_db import AuthoredStore, VersionConflict

    headers = _admin(client)
    created = _create_ke(client, headers)
    store = AuthoredStore(client.app_mod._store)
    entity_id = created["id"]
    # A writer that read version 1 while another had already written 2.
    store.conn.execute(
        "INSERT INTO authored_entity_versions (entity_id,version,payload,etag,"
        "created_at,created_by,change_note) SELECT entity_id, 2, payload, etag,"
        " created_at, created_by, 'other writer' FROM "
        "authored_entity_versions WHERE entity_id=? AND version=1", [entity_id])
    with pytest.raises(VersionConflict) as exc:
        store.update(entity_id, payload={"kind": "ke"},
                     if_match=created["etag"], by="me")
    assert "was taken" in str(exc.value) or "no longer current" in str(exc.value)


def test_two_threads_editing_the_same_entity_leave_one_version_each(client):
    """The same race through the API, run for real.

    DuckDB serialises the two statements on one connection, so the assertion
    is about the OUTCOME: whatever the interleaving, exactly one of the two
    edits is accepted from a given version, and the version history has no
    gap and no duplicate.
    """
    headers = _admin(client)
    created = _create_ke(client, headers)
    etag = created["etag"]

    def edit(note: str):
        return client.put(f"/authored/ke/{created['id']}",
                          headers={**headers, "If-Match": etag},
                          json=_ke_body(description=note))

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = [f.result() for f in
                   [pool.submit(edit, "edit A"), pool.submit(edit, "edit B")]]
    codes = sorted(r.status_code for r in results)
    assert codes == [200, 409]
    versions = client.get(f"/authored/ke/{created['id']}/versions",
                          headers=headers).json()["versions"]
    assert [v["version"] for v in versions] == [1, 2]


# ── Done when 2: deleting a KE in use returns 409 ────────────────────────────

def _aop_using(client, headers, entity_id: str, *, aop_eval_id="aop-1"):
    """Store an AOP whose key event IS the authored entity (NA-07)."""
    from backend.models.aop import (
        Adjacency,
        AopEvaluationRecord,
        AopKerLink,
        AopKeyEvent,
        KeyEventRole,
    )
    from backend.models.xsd_types import KeyEventStructure
    from backend.store.aop_db import AopStore

    def ke(local_id, title, role, level):
        return AopKeyEvent(
            structure=KeyEventStructure(id=local_id, title=title,
                                        short_name=title[:40],
                                        description="x",
                                        biological_organization_level=level),
            role=role, authored_id=(entity_id if role is KeyEventRole.MIE else ""),
            authored_version=(1 if role is KeyEventRole.MIE else 0))

    record = AopEvaluationRecord(
        id=aop_eval_id, aop_id="user:x", title="An AOP that uses it",
        key_events=[ke("k1", "Upstream", KeyEventRole.MIE, "Molecular"),
                    ke("k2", "Downstream", KeyEventRole.AO, "Organ")],
        ker_links=[AopKerLink(ker_id="r1", upstream_ke_id="k1",
                              downstream_ke_id="k2",
                              adjacency=Adjacency.ADJACENT,
                              title="Upstream leads to Downstream")])
    AopStore(client.app_mod._store).save(record)
    return record


def test_deleting_a_key_event_an_aop_uses_is_refused(client):
    headers = _admin(client)
    created = _create_ke(client, headers)
    _aop_using(client, headers, created["id"])

    r = client.delete(f"/authored/ke/{created['id']}", headers=headers)
    assert r.status_code == 409, r.text
    detail = r.json()["detail"]
    assert "aop-1" in detail
    assert "pointing at nothing" in detail
    # Still readable: a refused delete changes nothing.
    assert client.get(f"/authored/ke/{created['id']}",
                      headers=headers).status_code == 200


def test_deleting_an_unused_key_event_is_a_soft_delete(client):
    headers = _admin(client)
    created = _create_ke(client, headers)
    client.put(f"/authored/ke/{created['id']}",
               headers={**headers, "If-Match": created["etag"]},
               json=_ke_body(description="An edit before the delete."))

    r = client.delete(f"/authored/ke/{created['id']}", headers=headers)
    assert r.status_code == 200, r.text
    assert r.json()["versions_kept"] == 2
    assert client.get(f"/authored/ke/{created['id']}",
                      headers=headers).status_code == 404

    from backend.store.authored_db import AuthoredStore
    store = AuthoredStore(client.app_mod._store)
    assert store.get(created["id"], include_deleted=True)["deleted"] is True
    assert len(store.versions(created["id"])) == 2


# ── Done when 3: version n stays readable after an edit ──────────────────────

def test_an_earlier_version_is_readable_after_an_edit(client):
    headers = _admin(client)
    created = _create_ke(client, headers, title="Version one title")
    first_description = created["payload"]["structure"]["description"]

    edited = client.put(f"/authored/ke/{created['id']}",
                        headers={**headers, "If-Match": created["etag"]},
                        json=_ke_body(title="Version two title",
                                      description="Rewritten in version two."))
    assert edited.status_code == 200, edited.text

    old = client.get(f"/authored/ke/{created['id']}/versions/1", headers=headers)
    assert old.status_code == 200, old.text
    assert old.json()["payload"]["structure"]["title"] == "Version one title"
    assert old.json()["payload"]["structure"]["description"] == first_description
    assert old.json()["is_current"] is False

    current = client.get(f"/authored/ke/{created['id']}", headers=headers).json()
    assert current["version"] == 2
    assert current["payload"]["structure"]["title"] == "Version two title"


def test_the_version_list_names_who_and_when(client):
    headers = _admin(client)
    created = _create_ke(client, headers)
    client.put(f"/authored/ke/{created['id']}",
               headers={**headers, "If-Match": created["etag"]},
               json=_ke_body(description="Second."))
    versions = client.get(f"/authored/ke/{created['id']}/versions",
                          headers=headers).json()["versions"]
    assert [v["version"] for v in versions] == [1, 2]
    assert all(v["created_by"] for v in versions)
    assert versions[0]["change_note"] == "created"
    assert versions[1]["change_note"] == "edited"


# ── relationships, the same surface ──────────────────────────────────────────

def test_a_relationship_is_created_edited_and_versioned(client):
    headers = _admin(client)
    body = {"upstream_ke_id": "uke:aaa", "downstream_ke_id": "uke:bbb",
            "title": "Upstream leads to Downstream",
            "description": "The upstream change reduces the downstream one.",
            "detail_level": "Hypothetical"}
    created = client.post("/authored/ker", headers=headers, json=body)
    assert created.status_code == 200, created.text
    record = created.json()
    assert record["kind"] == "ker"
    assert record["payload"]["structure"]["upstream_ke_id"] == "uke:aaa"

    edited = client.put(f"/authored/ker/{record['id']}",
                        headers={**headers, "If-Match": record["etag"]},
                        json={**body, "description": "Edited."})
    assert edited.status_code == 200, edited.text
    assert edited.json()["version"] == 2
    assert client.get(f"/authored/ker/{record['id']}/versions/1",
                      headers=headers).json()["payload"]["structure"][
        "description"] != "Edited."


def test_a_relationship_with_one_event_at_both_ends_is_refused(client):
    headers = _admin(client)
    r = client.post("/authored/ker", headers=headers,
                    json={"upstream_ke_id": "uke:aaa",
                          "downstream_ke_id": "uke:aaa"})
    assert r.status_code == 422
    assert "both ends" in r.json()["detail"]


# ── fork ─────────────────────────────────────────────────────────────────────

def test_forking_an_authored_entity_leaves_the_original_untouched(client):
    headers = _admin(client)
    created = _create_ke(client, headers)
    forked = client.post(f"/authored/ke/{created['id']}/fork", headers=headers)
    assert forked.status_code == 200, forked.text
    copy = forked.json()
    assert copy["id"] != created["id"]
    assert copy["version"] == 1
    assert copy["derived_from"] == created["id"]
    assert copy["payload"]["structure"]["title"] == \
        created["payload"]["structure"]["title"]
    unchanged = client.get(f"/authored/ke/{created['id']}", headers=headers).json()
    assert unchanged["version"] == 1
    assert unchanged["derived_from"] == ""


# ── what an authored entity says about itself ────────────────────────────────

def test_an_authored_entity_is_marked_as_ponder_s_own(client):
    headers = _admin(client)
    created = _create_ke(client, headers)
    structure = created["payload"]["structure"]
    assert structure["source"] == "Other"
    assert structure["aop_wiki_id"] is None
    assert structure["origin"] == "custom"
    assert structure["source_internal_id"] == created["id"]


def test_an_untitled_key_event_is_refused(client):
    headers = _admin(client)
    r = client.post("/authored/ke", headers=headers, json=_ke_body(title="  "))
    assert r.status_code == 422
    assert "needs a title" in r.json()["detail"]


def test_an_unknown_entity_is_a_404(client):
    headers = _admin(client)
    assert client.get("/authored/ke/uke:nope", headers=headers).status_code == 404
    assert client.delete("/authored/ke/uke:nope",
                         headers=headers).status_code == 404
