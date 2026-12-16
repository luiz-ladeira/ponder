"""NF-12: one identifier scheme for every Ponder-minted entity.

The scheme has to cover what already exists before it can cover what is new,
so the first test parses the three minted forms the codebase already issues.
"""

from __future__ import annotations

import pytest

from backend.sources.identifiers import (
    ALLOCATED_KINDS,
    EntityKind,
    MalformedPonderId,
    describe,
    format_local_id,
    guid_for,
    is_ponder_minted,
    next_local_id,
    parse_local_id,
    set_instance_namespace,
    urn_for,
)


def test_the_scheme_covers_the_ids_the_codebase_already_mints():
    """Statement, evaluation and project codes parse under the one scheme."""
    from backend.store.evaluation_ids import evaluation_public_id
    from backend.store.project_ids import format_project_id
    from backend.store.statement_ids import format_public_id, prefix_for

    statement = format_public_id(
        prefix_for(supports=True, consideration_key="biological_plausibility",
                   study_type="experimental — in vivo"), 42)
    evaluation = evaluation_public_id("31", 9, "31")
    project = format_project_id(7)

    assert parse_local_id(statement)[0] is EntityKind.STATEMENT
    assert parse_local_id(evaluation)[0] is EntityKind.EVALUATION
    assert parse_local_id(project)[0] is EntityKind.PROJECT


def test_an_aop_wiki_number_is_not_a_ponder_id():
    assert not is_ponder_minted("1688")
    assert not is_ponder_minted("aaaaaaaa-0000-4000-8000-000000000100")
    with pytest.raises(MalformedPonderId):
        parse_local_id("KE-42")


@pytest.mark.parametrize("kind", list(EntityKind))
def test_every_kind_round_trips_through_the_scheme(kind):
    local = format_local_id(kind, 42)
    assert parse_local_id(local)[0] is kind
    assert urn_for(local) == f"urn:ponder:{kind.value}:{local}"
    assert guid_for(local) == guid_for(local), "the GUID is deterministic"


def test_two_kinds_with_the_same_number_are_different_entities():
    ke, ker = format_local_id(EntityKind.KEY_EVENT, 42), format_local_id(
        EntityKind.RELATIONSHIP, 42)
    assert ke != ker and guid_for(ke) != guid_for(ker)


def test_an_instance_namespace_separates_two_deployments():
    local = format_local_id(EntityKind.KEY_EVENT, 42)
    root = guid_for(local)
    try:
        set_instance_namespace("instance-b")
        assert guid_for(local) != root
    finally:
        set_instance_namespace(None)
    assert guid_for(local) == root


def test_allocation_never_re_issues_a_number(tmp_path, monkeypatch):
    import duckdb

    monkeypatch.setenv("PONDER_SPLIT_DB", "0")  # single-file layout: one allocator table

    conn = duckdb.connect()
    conn.execute("CREATE TABLE statement_id_seq (prefix VARCHAR PRIMARY KEY, "
                 "next_value BIGINT)")
    issued = [next_local_id(conn, EntityKind.KEY_EVENT) for _ in range(5)]
    assert issued == ["PK0001", "PK0002", "PK0003", "PK0004", "PK0005"]
    assert len(set(issued)) == 5
    other = next_local_id(conn, EntityKind.RELATIONSHIP)
    assert other == "PR0001", "each kind counts under its own prefix"


def test_a_derived_kind_cannot_be_allocated():
    assert EntityKind.EVALUATION not in ALLOCATED_KINDS
    with pytest.raises(MalformedPonderId):
        next_local_id(None, EntityKind.EVALUATION)


def test_describe_gives_an_export_everything_it_needs():
    d = describe("PK0042")
    assert d["kind"] == "ke" and d["allocated"] is True
    assert d["urn"] == "urn:ponder:ke:PK0042"
    assert len(d["guid"]) == 36
