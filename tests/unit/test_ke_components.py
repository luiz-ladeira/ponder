"""Key event components: the action is required, the terms are looked up (NH-12).

The two clauses the task names:

* a component without an action is rejected;
* a term the lookup did not resolve is rejected.

Both are asserted at the save path as well as at the validator, because a
rule enforced only in the editor is a rule the API does not have.
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.models.ke_components import (
    ComponentRejected,
    ComponentVocabulary,
    validate_component,
    validate_components,
    vocabulary_from_snapshot,
)

FIXTURES = Path(__file__).parent.parent / "fixtures" / "aop"


@pytest.fixture()
def snapshot():
    from backend.ingestion import AopWikiSnapshot

    return AopWikiSnapshot(FIXTURES / "ke_components.xml")


@pytest.fixture()
def vocab(snapshot):
    return vocabulary_from_snapshot(snapshot, release="fixture")


# ── the vocabulary comes from the snapshot, not from a constant ──────────────

def test_the_three_vocabularies_are_read_from_the_snapshot(vocab):
    assert vocab.size("action") == 2
    assert vocab.size("process") == 2
    assert vocab.size("object") == 2
    assert [t.name for t in vocab.actions()] == ["decreased", "increased"]


def test_a_term_resolves_by_guid_by_curie_and_by_label(vocab):
    by_guid = vocab.resolve("process", "prc-0000-4000-8000-000000000001")
    by_curie = vocab.resolve("process", "GO:0061370")
    by_label = vocab.resolve("process", "Testosterone Biosynthetic Process")
    assert by_guid is not None
    assert by_guid.term_id == by_curie.term_id == by_label.term_id
    assert by_guid.source == "GO"


# ── Done when 1: a component without an action is rejected ───────────────────

def test_a_component_without_an_action_is_rejected(vocab):
    with pytest.raises(ComponentRejected) as exc:
        validate_component({"process": "GO:0061370",
                            "object": "CHEBI:17347"}, vocab)
    assert "no action" in str(exc.value)
    assert "aop-wiki.xsd" in str(exc.value)


def test_an_empty_action_string_is_rejected_too(vocab):
    with pytest.raises(ComponentRejected):
        validate_component({"action": "   ", "process": "GO:0061370"}, vocab)


# ── Done when 2: an unresolved term is rejected ──────────────────────────────

def test_an_action_outside_the_fixed_list_is_rejected(vocab):
    with pytest.raises(ComponentRejected) as exc:
        validate_component({"action": "abolished"}, vocab)
    assert "not an action in the loaded AOP-Wiki release" in str(exc.value)


def test_a_model_emitted_curie_that_resolves_to_nothing_is_rejected(vocab):
    with pytest.raises(ComponentRejected) as exc:
        validate_component({"action": "decreased",
                            "process": "GO:9999999"}, vocab)
    assert "did not resolve" in str(exc.value)
    assert "never from text a model wrote" in str(exc.value)


def test_an_object_that_resolves_to_nothing_is_rejected(vocab):
    with pytest.raises(ComponentRejected):
        validate_component({"action": "decreased",
                            "object": "CHEBI:00000"}, vocab)


def test_a_resolved_component_keeps_the_identifier_and_the_label(vocab):
    component = validate_component(
        {"action": "decreased", "process": "GO:0061370",
         "object": "CHEBI:17347"}, vocab)
    assert component.action.name == "decreased"
    assert component.process.source_id == "GO:0061370"
    assert component.object.name == "testosterone"
    assert component.label() == ("testosterone, testosterone biosynthetic "
                                 "process, decreased")


def test_one_bad_component_refuses_the_whole_list(vocab):
    with pytest.raises(ComponentRejected) as exc:
        validate_components([{"action": "decreased"},
                             {"process": "GO:0061370"}], vocab)
    assert str(exc.value).startswith("Component 2:")


def test_an_empty_vocabulary_resolves_nothing(vocab):
    empty = ComponentVocabulary(release="")
    with pytest.raises(ComponentRejected):
        validate_component({"action": "decreased"}, empty)


# ── the same two rules, at the save path ─────────────────────────────────────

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

        app_mod._snapshot = AopWikiSnapshot(FIXTURES / "ke_components.xml")
        with TestClient(app_mod.app) as c:
            app_mod._snapshot = AopWikiSnapshot(FIXTURES / "ke_components.xml")
            c.app_mod = app_mod               # type: ignore[attr-defined]
            yield c


def _admin(c):
    r = c.post("/auth/login", json={"email": "admin@ponder.test",
                                    "password": "ponder-test-admin-pw"})
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _body(components):
    return {"title": "Reduced testosterone synthesis",
            "short_name": "Reduced testosterone",
            "description": "Leydig cells produce less testosterone.",
            "biological_organization_level": "Cellular",
            "components": components}


def test_the_save_path_accepts_a_resolved_component(client):
    headers = _admin(client)
    r = client.post("/authored/ke", headers=headers,
                    json=_body([{"action": "decreased",
                                 "process": "GO:0061370",
                                 "object": "CHEBI:17347"}]))
    assert r.status_code == 200, r.text
    stored = r.json()["payload"]["event_components"]
    assert stored[0]["action"]["term_id"] == "act-0000-4000-8000-000000000001"
    assert stored[0]["process"]["source_id"] == "GO:0061370"


def test_the_save_path_rejects_a_component_without_an_action(client):
    headers = _admin(client)
    r = client.post("/authored/ke", headers=headers,
                    json=_body([{"process": "GO:0061370"}]))
    assert r.status_code == 422, r.text
    assert "no action" in r.json()["detail"]


def test_the_save_path_rejects_an_unresolved_term(client):
    headers = _admin(client)
    r = client.post("/authored/ke", headers=headers,
                    json=_body([{"action": "decreased",
                                 "process": "GO:1234567"}]))
    assert r.status_code == 422, r.text
    assert "did not resolve" in r.json()["detail"]


def test_the_picker_reads_the_fixed_action_list(client):
    headers = _admin(client)
    r = client.get("/authored/components/vocabulary", headers=headers)
    assert r.status_code == 200, r.text
    payload = r.json()
    assert [a["name"] for a in payload["actions"]] == ["decreased", "increased"]
    assert payload["process_terms"] == 2
    assert payload["object_terms"] == 2
