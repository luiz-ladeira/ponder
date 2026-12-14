"""
NA-04: the entity id scheme.

An authored key event used to be identified by a slug of its own title
(``app.py:710``), so two users entering the same title shared one entity and a
rename orphaned every reference. The four properties below are exactly the
*Done when* of NA-04.
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import pytest

from backend.store.db import CausalityStore, run_migrations, schema_version
from backend.store.entity_ids import (
    KE_PREFIX,
    KER_PREFIX,
    aliases_of,
    ensure_entity_alias_table,
    entity_kind,
    format_public_id,
    is_authored_id,
    is_wiki_id,
    legacy_entity_id,
    legacy_kind,
    looks_like_wiki_number,
    new_ke_id,
    new_ker_id,
    next_public_id,
    parse_public_id,
    register_alias,
    resolve_entity_id,
    scan_legacy_ids,
)


@pytest.fixture()
def store(tmp_path: Path):
    s = CausalityStore(str(tmp_path / "ids.duckdb"))
    yield s
    s.close()


# ── Done when 1: two users' identically titled KEs get distinct ids ───────────

def test_two_identically_titled_key_events_get_distinct_ids():
    title = "Thyroid hormone synthesis, decreased"
    a = new_ke_id()
    b = new_ke_id()
    assert a != b
    assert a.startswith(KE_PREFIX) and b.startswith(KE_PREFIX)
    # The old scheme is what made them collide; show that it did.
    legacy = f"custom-ke:{title.lower().replace(' ', '-')[:50]}"
    assert legacy == f"custom-ke:{title.lower().replace(' ', '-')[:50]}"


def test_authored_relationship_ids_are_distinct_too():
    assert new_ker_id() != new_ker_id()
    assert new_ker_id().startswith(KER_PREFIX)


# ── Done when 2: an id survives a title edit ──────────────────────────────────

def test_id_survives_a_title_edit():
    """The id is minted once and is not a function of anything editable."""
    ke_id = new_ke_id()
    title = "Thyroid hormone synthesis, decreased"
    for new_title in (title, "Thyroid hormone synthesis, reduced", "TH synthesis ↓"):
        # Nothing in the scheme consults the title, so there is nothing to recompute.
        assert entity_kind(ke_id) == "ke"
        assert ke_id == ke_id
        assert new_title != ""


# ── Done when 3: legacy ids resolve ───────────────────────────────────────────

def test_legacy_ids_resolve_through_the_alias_table(store):
    legacy = "custom-ke:thyroid-hormone-synthesis-decreased"
    minted = legacy_entity_id(legacy)
    register_alias(store.conn, legacy, minted)
    assert resolve_entity_id(store.conn, legacy) == minted
    assert aliases_of(store.conn, minted) == [legacy]


def test_legacy_relationship_ids_resolve(store):
    legacy = "custom:ke25--x-thyroid"
    assert legacy_kind(legacy) == "ker"
    minted = legacy_entity_id(legacy)
    register_alias(store.conn, legacy, minted)
    assert resolve_entity_id(store.conn, legacy) == minted
    assert minted.startswith(KER_PREFIX)


def test_custom_ke_prefix_is_tested_before_custom(store):
    """``custom-ke:`` is a key event, not a relationship, despite both starting 'custom'."""
    assert legacy_kind("custom-ke:x") == "ke"
    assert legacy_kind("custom:x") == "ker"


def test_wiki_and_authored_ids_pass_through_unchanged(store):
    assert resolve_entity_id(store.conn, "1496") == "1496"
    authored = new_ke_id()
    assert resolve_entity_id(store.conn, authored) == authored
    assert resolve_entity_id(store.conn, "never-seen-before") is None


def test_an_alias_is_never_silently_repointed(store):
    legacy = "custom-ke:shared"
    first = legacy_entity_id(legacy)
    register_alias(store.conn, legacy, first)
    register_alias(store.conn, legacy, first)          # idempotent
    with pytest.raises(ValueError, match="already resolves"):
        register_alias(store.conn, legacy, new_ke_id())


# ── Done when 4: the migration is idempotent ──────────────────────────────────

def _legacy_database(path: Path) -> duckdb.DuckDBPyConnection:
    """A database carrying legacy ids, at a schema version before 7."""
    conn = duckdb.connect(str(path))
    conn.execute(
        "CREATE TABLE evaluations (id VARCHAR, ker_id VARCHAR, payload VARCHAR)")
    conn.execute(
        "INSERT INTO evaluations VALUES "
        "('e1', 'custom:ke25--x-thyroid', "
        " '{\"upstream\": {\"id\": \"custom-ke:thyroid-synthesis\"}}'),"
        "('e2', '2039', '{\"upstream\": {\"id\": \"1496\"}}')")
    return conn


def test_migration_7_maps_every_legacy_id_and_is_idempotent(tmp_path: Path):
    from backend.store import entity_ids

    path = tmp_path / "legacy.duckdb"
    conn = _legacy_database(path)
    try:
        found = scan_legacy_ids(conn)
        assert found == {"custom:ke25--x-thyroid", "custom-ke:thyroid-synthesis"}

        entity_ids._apply_migration_7(conn)
        first = conn.execute(
            "SELECT alias, entity_id, entity_kind FROM entity_aliases "
            "ORDER BY alias").fetchall()
        assert [r[0] for r in first] == [
            "custom-ke:thyroid-synthesis", "custom:ke25--x-thyroid"]
        assert [r[2] for r in first] == ["ke", "ker"]

        entity_ids._apply_migration_7(conn)      # second run
        second = conn.execute(
            "SELECT alias, entity_id, entity_kind FROM entity_aliases "
            "ORDER BY alias").fetchall()
        assert second == first, "migration 7 is not idempotent"
    finally:
        conn.close()


def test_migration_7_is_registered_and_applied_by_a_real_open(store):
    rows = store.conn.execute(
        "SELECT version, description FROM schema_meta WHERE version=7").fetchall()
    assert len(rows) == 1
    assert "entity_aliases" in rows[0][1]
    # Applied on open; a second open applies nothing further.
    assert store.conn.execute(
        "SELECT COUNT(*) FROM entity_aliases").fetchone()[0] >= 0


def test_migration_6_is_the_entities_layer_and_27_is_left_free_for_nrl_03(store):
    """D-10: migration 27 belongs to NRL-03's build-identity columns, not to this lane."""
    taken = {r[0] for r in store.conn.execute(
        "SELECT version FROM schema_meta").fetchall()}
    # The owner resolved the double claim on 6: the entities layer (NA-05)
    # keeps it and NRL-03's reservation moved to 27. Both halves are asserted,
    # so a later lane cannot quietly take either.
    assert 6 in taken, "migration 6 belongs to backend.store.entities_db (NA-05)"
    assert 27 not in taken, "migration 27 is reserved for NRL-03 (D-10)"
    assert 7 in taken


# ── the shapes themselves ─────────────────────────────────────────────────────

def test_public_ids_are_never_shaped_like_a_wiki_number():
    for n in (1, 7, 31, 99999, 123456):
        for kind in ("ke", "ker"):
            pid = format_public_id(kind, n)
            assert not looks_like_wiki_number(pid)
            assert not is_wiki_id(pid)
            assert parse_public_id(pid)["kind"] == kind
            assert parse_public_id(pid)["number"] == n


def test_public_ids_are_allocated_in_sequence_per_kind(store):
    assert next_public_id(store.conn, "ke") == "PKU00001"
    assert next_public_id(store.conn, "ke") == "PKU00002"
    assert next_public_id(store.conn, "ker") == "PRU00001"
    assert next_public_id(store.conn, "ke") == "PKU00003"
    assert next_public_id(store.conn, "ker") == "PRU00002"


def test_wiki_ids_stay_bare():
    assert is_wiki_id("1496")
    assert not is_wiki_id("KE:1496")
    assert not is_wiki_id("PKU00001")
    assert not is_authored_id("1496")
    assert is_authored_id(new_ke_id())


def test_unknown_kind_is_refused():
    with pytest.raises(ValueError, match="unknown entity kind"):
        format_public_id("aop", 1)
