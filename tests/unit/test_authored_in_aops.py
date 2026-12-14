"""Authored entities inside AOPs (NA-07).

``authored_id`` and ``authored_version`` on the AOP's key events and
relationships, a stale flag when the entity has moved on, a "used in N AOPs"
count, and the one property that decides whether any of it can ship: an AOP
payload written before these fields existed still loads.
"""
from __future__ import annotations

import pytest

from backend.models.aop import (
    Adjacency,
    AopEvaluationRecord,
    AopKerLink,
    AopKeyEvent,
    KeyEventRole,
)
from backend.models.xsd_types import KeyEventStructure
from backend.store.authored_db import AuthoredStore


@pytest.fixture()
def store(tmp_path, monkeypatch):
    monkeypatch.setenv("PONDER_DATA_DIR", str(tmp_path))
    from backend.store import CausalityStore

    s = CausalityStore(str(tmp_path / "t.duckdb"))
    yield s
    s.close()


def _ke(local_id, title, role, level, *, authored_id="", authored_version=0):
    return AopKeyEvent(
        structure=KeyEventStructure(id=local_id, title=title,
                                    short_name=title[:40], description=".",
                                    biological_organization_level=level),
        role=role, authored_id=authored_id, authored_version=authored_version)


def _record(eval_id, *, ke_authored=("", 0), ker_authored=("", 0)):
    return AopEvaluationRecord(
        id=eval_id, aop_id="user:1", title="An authored AOP",
        key_events=[_ke("k1", "Up", KeyEventRole.MIE, "Molecular",
                        authored_id=ke_authored[0],
                        authored_version=ke_authored[1]),
                    _ke("k2", "Dn", KeyEventRole.AO, "Organ")],
        ker_links=[AopKerLink(ker_id="r1", upstream_ke_id="k1",
                              downstream_ke_id="k2",
                              adjacency=Adjacency.ADJACENT,
                              title="Up leads to Dn",
                              authored_id=ker_authored[0],
                              authored_version=ker_authored[1])])


def _authored(store, kind="ke"):
    authored = AuthoredStore(store)
    return authored, authored.create(kind=kind,
                                     payload={"kind": kind, "structure": {}},
                                     by="an author")


# ── the fields ───────────────────────────────────────────────────────────────

def test_a_key_event_and_a_link_carry_the_entity_and_the_version(store):
    authored, entity = _authored(store)
    record = _record("aop-1", ke_authored=(entity["id"], 1))
    refs = record.authored_refs()
    assert refs == [{"entity_id": entity["id"], "kind": "ke",
                     "element_id": "k1", "version": 1, "title": "Up"}]


def test_both_kinds_are_reported_together(store):
    authored, ke_entity = _authored(store, "ke")
    _a, ker_entity = _authored(store, "ker")
    record = _record("aop-1", ke_authored=(ke_entity["id"], 1),
                     ker_authored=(ker_entity["id"], 1))
    assert {r["kind"] for r in record.authored_refs()} == {"ke", "ker"}


# ── old payloads still load ──────────────────────────────────────────────────

def test_an_aop_payload_without_the_fields_still_loads():
    """The field defaults are the migration: there is no backfill to get wrong."""
    legacy = {
        "id": "aop-old", "aop_id": "42", "title": "An AOP from before",
        "key_events": [{
            "structure": {"id": "k1", "title": "Up", "short_name": "Up",
                          "description": "."},
            "role": "MIE"}],
        "ker_links": [{"ker_id": "r1", "upstream_ke_id": "k1",
                       "downstream_ke_id": "k2", "adjacency": "adjacent"}],
    }
    record = AopEvaluationRecord.model_validate(legacy)
    assert record.key_events[0].authored_id == ""
    assert record.ker_links[0].authored_version == 0
    assert record.authored_refs() == []


# ── the stale flag ───────────────────────────────────────────────────────────

def test_an_entity_that_has_moved_on_marks_the_element_stale(store):
    authored, entity = _authored(store)
    record = _record("aop-1", ke_authored=(entity["id"], 1))
    assert authored.stale_in(record) == []

    authored.update(entity["id"], payload={"kind": "ke", "structure": {"v": 2}},
                    if_match=entity["etag"], by="someone else")
    stale = authored.stale_in(record)
    assert len(stale) == 1
    assert stale[0]["entity_id"] == entity["id"]
    assert stale[0]["current_version"] == 2
    assert stale[0]["behind_by"] == 1


def test_an_element_is_not_upgraded_silently(store):
    authored, entity = _authored(store)
    record = _record("aop-1", ke_authored=(entity["id"], 1))
    authored.update(entity["id"], payload={"kind": "ke", "structure": {"v": 2}},
                    if_match=entity["etag"], by="someone else")
    assert record.key_events[0].authored_version == 1


# ── used in N AOPs ───────────────────────────────────────────────────────────

def test_the_use_count_follows_the_aops_that_use_it(store):
    from backend.store.aop_db import AopStore

    authored, entity = _authored(store)
    aop_store = AopStore(store)
    aop_store.save(_record("aop-1", ke_authored=(entity["id"], 1)))
    aop_store.save(_record("aop-2", ke_authored=(entity["id"], 1)))

    assert authored.usage_count(entity["id"]) == 2
    assert authored.aops_using(entity["id"]) == ["aop-1", "aop-2"]
    assert authored.get(entity["id"])["used_in_aops"] == 2


def test_removing_an_element_from_an_aop_releases_the_entity(store):
    from backend.store.aop_db import AopStore
    from backend.store.authored_db import EntityInUse

    authored, entity = _authored(store)
    aop_store = AopStore(store)
    record = _record("aop-1", ke_authored=(entity["id"], 1))
    aop_store.save(record)
    with pytest.raises(EntityInUse):
        authored.soft_delete(entity["id"])

    record.key_events[0].authored_id = ""
    aop_store.save(record)
    assert authored.usage_count(entity["id"]) == 0
    assert authored.soft_delete(entity["id"])["deleted"] is True


def test_the_version_in_use_is_the_one_recorded_not_the_newest(store):
    from backend.store.aop_db import AopStore

    authored, entity = _authored(store)
    authored.update(entity["id"], payload={"kind": "ke", "structure": {"v": 2}},
                    if_match=entity["etag"], by="an author")
    AopStore(store).save(_record("aop-1", ke_authored=(entity["id"], 1)))
    row = store.conn.execute(
        "SELECT used_ver FROM authored_usage WHERE entity_id=? AND "
        "aop_eval_id='aop-1'", [entity["id"]]).fetchone()
    assert row[0] == 1
