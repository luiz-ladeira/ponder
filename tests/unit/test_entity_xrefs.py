"""
NA-24: loading a synthetic ``aopwiki2 → aopkb3`` crosswalk makes either id resolve.

A cross-reference is not an alias. An alias (NA-04) is this store's own history
of one entity's identifiers; a cross-reference is an assertion that two living
systems name the same thing, made by somebody and revisable. The tests below
pin the difference as well as the resolution.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.store.db import CausalityStore
from backend.store.entity_xrefs import add_xref, load_crosswalk, resolve_xref

CROSSWALK = (Path(__file__).resolve().parents[1] / "fixtures" / "crosswalk"
             / "aopwiki2_aopkb3.tsv")


@pytest.fixture()
def store(tmp_path: Path):
    s = CausalityStore(str(tmp_path / "xrefs.duckdb"))
    yield s
    s.close()


def test_loading_the_crosswalk_makes_either_id_resolve(store):
    loaded = load_crosswalk(store.conn, CROSSWALK)
    assert loaded == 4, "the incomplete row is skipped, not loaded half"

    forward = resolve_xref(store.conn, "aopwiki2", "1496")
    assert forward == [{"source": "aopkb3", "id": "KE:1496", "entity_kind": "ke",
                        "relation": "exact",
                        "asserted_by": "aopwiki2_aopkb3.tsv",
                        "note": "synthetic fixture, not a real AOP-KB mapping"}]

    backward = resolve_xref(store.conn, "aopkb3", "KE:1496")
    assert [r["source"] for r in backward] == ["aopwiki2"]
    assert [r["id"] for r in backward] == ["1496"]


def test_a_relationship_and_an_aop_resolve_too(store):
    load_crosswalk(store.conn, CROSSWALK)
    assert resolve_xref(store.conn, "aopwiki2", "2039")[0]["id"] == "KER:2039"
    assert resolve_xref(store.conn, "aopkb3", "AOP:42")[0]["id"] == "42"


def test_an_unmapped_id_resolves_to_nothing_rather_than_guessing(store):
    load_crosswalk(store.conn, CROSSWALK)
    assert resolve_xref(store.conn, "aopwiki2", "1") == []
    assert resolve_xref(store.conn, "aopwiki2", "999") == []


def test_a_crosswalk_row_names_who_asserted_it(store):
    add_xref(store.conn, left_source="aopwiki2", left_id="77",
             right_source="aopkb3", right_id="KE:77", entity_kind="ke",
             asserted_by="user-3", note="checked by hand")
    row = resolve_xref(store.conn, "aopwiki2", "77")[0]
    assert row["asserted_by"] == "user-3"
    assert row["note"] == "checked by hand"


def test_loading_the_same_crosswalk_twice_changes_nothing(store):
    first = load_crosswalk(store.conn, CROSSWALK)
    before = store.conn.execute("SELECT COUNT(*) FROM entity_xrefs").fetchone()[0]
    again = load_crosswalk(store.conn, CROSSWALK)
    after = store.conn.execute("SELECT COUNT(*) FROM entity_xrefs").fetchone()[0]
    assert (first, before) == (again, after)


def test_a_non_exact_correspondence_is_not_returned_as_exact(store):
    add_xref(store.conn, left_source="aopwiki2", left_id="500",
             right_source="aopkb3", right_id="KE:501", entity_kind="ke",
             relation="broader", asserted_by="user-3")
    assert resolve_xref(store.conn, "aopwiki2", "500") == []
    broader = resolve_xref(store.conn, "aopwiki2", "500", relation="broader")
    assert broader[0]["id"] == "KE:501"


def test_a_crosswalk_is_not_an_alias(store):
    """An id from another source does not become this store's own id."""
    from backend.store.entity_ids import resolve_entity_id

    load_crosswalk(store.conn, CROSSWALK)
    assert resolve_entity_id(store.conn, "KE:1496") is None
    assert resolve_entity_id(store.conn, "1496") == "1496"


def test_migration_12_is_recorded(store):
    taken = {r[0] for r in store.conn.execute(
        "SELECT version FROM schema_meta").fetchall()}
    assert 12 in taken
    # The owner resolved the double claim on 6: the entities layer (NA-05)
    # keeps it and NRL-03's reservation moved to 27. Both halves are
    # asserted, so a later lane cannot quietly take either.
    assert 6 in taken, "migration 6 belongs to backend.store.entities_db (NA-05)"
    assert 27 not in taken, "migration 27 is reserved for NRL-03 (D-10)"
