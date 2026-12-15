"""New custom entities get Ponder ids, never title-derived ones; old ids still resolve."""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.agent import aop_orchestrator as orch
from backend.sources.aopwiki import AopWikiSnapshot
from backend.store.aop_db import AopStore
from backend.store.entity_ids import (
    entity_origin, equivalent_ids, is_custom_ker_id, resolve_entity_id)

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


def _ke(local_id, title):
    return {"id": local_id, "title": title, "short_name": title[:30],
            "description": f"About {title}.", "role": "KE", "level": None,
            "origin": "user", "custom_justification": "Not in the wiki.",
            "match_offered": []}


def _ker(up, dn):
    return {"upstream_ke_id": up, "downstream_ke_id": dn, "adjacency": "adjacent",
            "origin": "user", "custom_justification": "Not linked in the wiki."}


def _author(store, snapshot, user):
    rec = orch.author_aop("Same title", store=store, authored_by=user)
    return orch.apply_structure(
        rec, [_ke("a", "Upstream event"), _ke("b", "Downstream event")],
        [_ker("a", "b")], store=store, snapshot=snapshot)


def test_two_users_authoring_the_same_titles_get_distinct_ids(store, snapshot):
    one, two = _author(store, snapshot, "u1"), _author(store, snapshot, "u2")
    assert one.aop_id != two.aop_id
    assert {k.id for k in one.key_events}.isdisjoint(k.id for k in two.key_events)
    assert one.ker_links[0].ker_id != two.ker_links[0].ker_id
    for link in (one.ker_links[0], two.ker_links[0]):
        assert not link.ker_id.startswith("custom:")
        assert is_custom_ker_id(link.ker_id)


def test_new_aop_gets_a_pa_id_and_its_user_alias_resolves(store):
    rec = orch.author_aop("An AOP", store=store)
    assert rec.aop_id.startswith("PA")
    assert entity_origin(rec.aop_id) == "ponder"
    alias = [a for a in equivalent_ids(store.conn, rec.aop_id)
             if a.startswith("user:")]
    assert len(alias) == 1
    assert resolve_entity_id(store.conn, alias[0]) == rec.aop_id
    aops = AopStore(store)
    assert aops.get(alias[0]).id == rec.id
    assert aops.get(rec.aop_id).id == rec.id


def test_legacy_ids_still_resolve(store, snapshot):
    assert is_custom_ker_id("custom:ke25--x-slug")
    assert not is_custom_ker_id("17")
    assert entity_origin("custom:ke25--x-slug") == "legacy-custom"
    assert equivalent_ids(store.conn, "custom:ke25--x-slug") == ["custom:ke25--x-slug"]
    # A stored legacy event and link keep their ids when the AOP is re-saved.
    rec = _author(store, snapshot, "u1")
    ke0 = rec.key_events[0]
    ke0.structure.id = "custom-ke:old-slug"
    rec.ker_links[0].upstream_ke_id = "custom-ke:old-slug"
    rec.ker_links[0].ker_id = "custom:ke25--x-slug"
    again = orch.apply_structure(
        rec, [_ke("custom-ke:old-slug", "Upstream event"), _ke("b", "Downstream event")],
        [{**_ker("custom-ke:old-slug", "b"), "ker_id": "custom:ke25--x-slug"}],
        store=store, snapshot=snapshot)
    assert again.key_events[0].id == "custom-ke:old-slug"
    assert again.ker_links[0].ker_id == "custom:ke25--x-slug"
