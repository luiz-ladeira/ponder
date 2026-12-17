"""
NA-09: a grounded statement is about a relationship OR a key event.

``grounded_statements`` (since dropped, P9) carried a foreign key to ``evaluations``
(``db.py:45``), and ``evaluations`` is a table of KER assessments, so a
statement could only ever be about a relationship. The three *Done when* items
are asserted below: both kinds are stored, the sweep reaches both, and the
rebuild preserves every row of an existing database.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pytest

from backend.store.db import CausalityStore
from backend.store.polymorphic_statements import (
    _apply_migration_13,
    subject_of,
)


@pytest.fixture()
def store(tmp_path: Path):
    s = CausalityStore(str(tmp_path / "poly.duckdb"))
    yield s
    s.close()


def test_both_kinds_of_use_are_stored_and_found_by_subject(store):
    from backend.store import statement_model
    from tests.unit.test_statement_bank import _stmt
    ker, ke = _stmt("e1"), _stmt("")
    for stmt, kind, subject in ((ker, "ker", "2039"), (ke, "ke", "1496")):
        stmt.public_id = f"PSX{stmt.id[:6]}"
        statement_model.write_use(store.conn, stmt, subject_kind=kind, subject_id=subject)
    assert [s.id for s in store.get_subject_statements("ker", "2039")] == [ker.id]
    assert [s.id for s in store.get_subject_statements("ke", "1496")] == [ke.id]


def test_a_key_event_use_needs_no_evaluation(store):
    from backend.store import statement_model
    from tests.unit.test_statement_bank import _stmt
    ke = _stmt("")
    ke.public_id = "PSX000001"
    statement_model.write_use(store.conn, ke, subject_kind="ke", subject_id="1496")
    assert store.conn.execute(
        "SELECT evaluation_id FROM statement_use WHERE id=?", [ke.id]).fetchone()[0] == ""


def test_the_subject_comes_from_the_record_not_the_statement():
    class KerRecord:
        ker_id = "2039"

    class KeRecord:
        ker_id = None
        ke_id = "1496"

    class Neither:
        ker_id = None

    assert subject_of(KerRecord()) == ("ker", "2039")
    assert subject_of(KeRecord()) == ("ke", "1496")
    assert subject_of(Neither()) == ("ker", "")


# ── Done when 3: row counts are preserved on a copy of the database ───────────

def _pre_na09_database(path: Path) -> duckdb.DuckDBPyConnection:
    """A database in the shape NA-09 replaces: FK to evaluations, no subject."""
    conn = duckdb.connect(str(path))
    conn.execute(
        "CREATE TABLE evaluations (id VARCHAR PRIMARY KEY, ker_id VARCHAR, "
        "version INTEGER)")
    conn.execute(
        "CREATE TABLE grounded_statements ("
        " id VARCHAR PRIMARY KEY,"
        " evaluation_id VARCHAR NOT NULL REFERENCES evaluations(id),"
        " consideration VARCHAR NOT NULL,"
        " status VARCHAR NOT NULL DEFAULT 'pending',"
        " payload JSON NOT NULL,"
        " public_id VARCHAR)")
    conn.execute("INSERT INTO evaluations VALUES ('e1','2039',1),('e2','3356',1)")
    for i in range(37):
        eid = "e1" if i % 2 == 0 else "e2"
        conn.execute(
            "INSERT INTO grounded_statements VALUES (?,?,?,?,?,?)",
            [f"s{i}", eid, "biological_plausibility", "pending",
             json.dumps({"i": i}), f"PSB{i:05d}"])
    return conn


def test_the_rebuild_preserves_every_row_and_derives_the_subject(tmp_path: Path):
    conn = _pre_na09_database(tmp_path / "pre.duckdb")
    try:
        before = conn.execute(
            "SELECT COUNT(*) FROM grounded_statements").fetchone()[0]
        assert before == 37

        _apply_migration_13(conn)

        after = conn.execute(
            "SELECT COUNT(*) FROM grounded_statements").fetchone()[0]
        assert after == before, "the rebuild lost or duplicated rows"

        census = dict(conn.execute(
            "SELECT subject_kind, COUNT(*) FROM grounded_statements GROUP BY 1").fetchall())
        assert census == {"ker": 37}, "every pre-NA-09 row is a KER statement"
        subjects = {r[0] for r in conn.execute(
            "SELECT DISTINCT subject_id FROM grounded_statements").fetchall()}
        assert subjects == {"2039", "3356"}, "the subject was derived from the KER id"

        # Public ids and payloads survive the rebuild untouched.
        row = conn.execute(
            "SELECT public_id, payload FROM grounded_statements WHERE id='s0'"
        ).fetchone()
        assert row[0] == "PSB00000"
        assert json.loads(row[1]) == {"i": 0}
    finally:
        conn.close()


def test_the_rebuild_is_idempotent(tmp_path: Path):
    conn = _pre_na09_database(tmp_path / "pre2.duckdb")
    try:
        _apply_migration_13(conn)
        first = conn.execute(
            "SELECT COUNT(*) FROM grounded_statements").fetchone()[0]
        _apply_migration_13(conn)
        assert conn.execute(
            "SELECT COUNT(*) FROM grounded_statements").fetchone()[0] == first
        assert conn.execute(
            "SELECT COUNT(*) FROM duckdb_tables() WHERE table_name="
            "'grounded_statements_na09'").fetchone()[0] == 0, "the scratch table was left behind"
    finally:
        conn.close()


def test_a_statement_whose_evaluation_is_missing_is_carried_not_dropped(
        tmp_path: Path):
    """A dangling evaluation_id survives the rebuild with an empty subject.

    The pre-NA-09 schema declares the foreign key, so DuckDB will not let one be
    created here. A database restored from an export, or written by a build that
    did not enforce the constraint, can still hold one, and the rebuild uses a
    LEFT JOIN so that such a row is carried over rather than silently dropped.
    """
    conn = duckdb.connect(str(tmp_path / "pre3.duckdb"))
    try:
        conn.execute(
            "CREATE TABLE evaluations (id VARCHAR PRIMARY KEY, ker_id VARCHAR, "
            "version INTEGER)")
        conn.execute(
            "CREATE TABLE grounded_statements ("
            " id VARCHAR PRIMARY KEY, evaluation_id VARCHAR NOT NULL,"
            " consideration VARCHAR NOT NULL, status VARCHAR NOT NULL,"
            " payload JSON NOT NULL, public_id VARCHAR)")
        conn.execute("INSERT INTO evaluations VALUES ('e1','2039',1)")
        conn.execute(
            "INSERT INTO grounded_statements VALUES "
            "('kept','e1','biological_plausibility','pending','{}','PSB00001'),"
            "('orphan','gone','biological_plausibility','pending','{}','PSB99999')")
        before = conn.execute(
            "SELECT COUNT(*) FROM grounded_statements").fetchone()[0]
        _apply_migration_13(conn)
        assert conn.execute(
            "SELECT COUNT(*) FROM grounded_statements").fetchone()[0] == before
        assert conn.execute(
            "SELECT subject_id FROM grounded_statements WHERE id='orphan'"
        ).fetchone()[0] == ""
    finally:
        conn.close()


def test_a_fresh_store_has_no_grounded_statements_table(store):
    """Migration 44 dropped it; the statement tables are the only store."""
    assert store.conn.execute(
        "SELECT count(*) FROM duckdb_tables() WHERE table_name IN "
        "('grounded_statements', 'orphan_statements')").fetchone()[0] == 0


def test_migration_13_is_recorded(tmp_path, monkeypatch):
    # Single-file layout: every version is recorded in the one schema_meta.
    monkeypatch.setenv("PONDER_SPLIT_DB", "0")
    store = CausalityStore(str(tmp_path / "single.duckdb"))
    taken = {r[0] for r in store.conn.execute(
        "SELECT version FROM schema_meta").fetchall()}
    assert 13 in taken
    # The owner resolved the double claim on 6: the entities layer (NA-05)
    # keeps it and NRL-03's reservation moved to 27. Both halves are
    # asserted, so a later lane cannot quietly take either.
    assert 6 in taken, "migration 6 belongs to backend.store.entities_db (NA-05)"
    assert 27 not in taken, "migration 27 is reserved for NRL-03 (D-10)"
    store.close()
