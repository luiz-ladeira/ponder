"""Readable, stable identities for projects.

A project's ``id`` is a UUID: unique, but unquotable in an email. Its
``public_id`` is what a person writes down:

    PJ 0007
    │  └──── allocation order, four digits (widens past 9999)
    └─────── Ponder project

DERIVED from nothing and ALLOCATED instead, unlike an evaluation code. A
project has no immutable natural key to derive from: its name is editable and
two projects may share one, so a digest of the name would change when the name
changed and collide when two teams both call theirs "Thyroid". Allocation
makes the code permanent and independent of everything a person may edit.

The sequence lives in ``statement_id_seq`` — the table Ponder already uses as
an allocator — under its own prefix, so a code is handed out once and never
re-issued even if the project it belonged to is deleted. Re-using ``PJ 0007``
for a different project later would silently repoint every reference to the
first one.
"""
from __future__ import annotations

from backend.store.catalogue_map import allocator_table

#: The prefix the sequence is allocated under.
SEQ_PREFIX = "PJ"


def format_project_id(number: int) -> str:
    """``7 -> 'PJ0007'``. Four digits, widening rather than wrapping."""
    return f"{SEQ_PREFIX}{int(number):04d}"


def next_project_id(conn) -> str:
    """Allocate the next project code, atomically within this connection.

    Reads and writes the allocator in one statement so two concurrent creates
    cannot be handed the same number: DuckDB serialises writes to the table,
    and the RETURNING clause gives back the value that was actually stored
    rather than what a prior SELECT thought it would be.
    """
    # statement_id_seq in single-file mode, the users file's own allocator
    # (project_id_seq) when the layout is split.
    row = conn.execute(
        f"INSERT INTO {allocator_table('project')} (prefix, next_value) VALUES (?, 2) "
        "ON CONFLICT (prefix) DO UPDATE SET next_value = next_value + 1 "
        "RETURNING next_value", [SEQ_PREFIX]).fetchone()
    # On the first insert the stored next_value is 2 and the number just
    # allocated is 1; afterwards the returned value IS the number allocated.
    allocated = 1 if row[0] == 2 and _is_first(conn) else row[0] - 1
    return format_project_id(allocated)


def _is_first(conn) -> bool:
    """True when this prefix had no row before the statement above ran."""
    row = conn.execute(
        f"SELECT next_value FROM {allocator_table('project')} WHERE prefix=?",
        [SEQ_PREFIX]).fetchone()
    return bool(row and row[0] == 2)
