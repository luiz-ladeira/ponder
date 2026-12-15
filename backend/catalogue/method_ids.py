"""
NM-13: a Ponder identifier for every method row, minted by the Evidence-bank logic.

A method is cited the way a statement is cited, so it is identified the way a
statement is identified: a uuid4 internally and an allocated, readable code
externally, handed out once from ``statement_id_seq`` — the table Ponder already
uses as an allocator — and never re-issued.

    PM A 00042
    │  │ └── sequence, five digits, counted per prefix
    │  └──── method kind: A = assay, I = imaging, S = sequencing, O = other
    └─────── Ponder Method

THE CONTRACT THIS WRITES TO. NM-13 depends on the identifier scheme NF-12,
which the Phase 3 lane is defining and which does not exist yet. What this
module assumes of NF-12, stated so the two can be reconciled rather than
discovered to disagree:

  C1. A public identifier is ALLOCATED from a per-prefix sequence, not derived
      from content. Ponder already does this for statements (``PS…``), projects
      (``PJ…``) and, since NA-04, authored entities (``PK…``/``PR…``/``PA…``).
  C2. ``statement_id_seq`` is the single allocator table for every such
      sequence, keyed by prefix. A new identifier kind takes a new prefix and
      needs no new table.
  C3. A prefix is letter-led and fixed-width, so no Ponder identifier can be
      read as a source's own number.
  C4. A code is permanent: it survives an edit of the row and is never re-used
      after a deletion.

If NF-12 decides otherwise — a derived identifier, a different allocator, a
different width — only ``allocate_method_id`` and ``format_method_id`` change;
nothing else in the catalogue reads the shape of a code.
"""

from __future__ import annotations

import re
import uuid

PUBLIC_PREFIX = "PM"

#: Method kind → letter. The letter is a reading aid; ``public_id`` is unique
#: on its own, and two kinds have independent sequences.
KIND_LETTERS: dict[str, str] = {
    "assay": "A",
    "imaging": "I",
    "sequencing": "S",
    "other": "O",
}
DEFAULT_LETTER = "O"

_PUBLIC = re.compile(rf"^{PUBLIC_PREFIX}([AISO])(\d{{5,}})$")
_LETTER_KINDS = {v: k for k, v in KIND_LETTERS.items()}


def new_method_id() -> str:
    """A fresh internal method id."""
    return str(uuid.uuid4())


def kind_letter(method_kind: str | None) -> str:
    """The letter for a method kind; unknown kinds read as 'other'."""
    return KIND_LETTERS.get((method_kind or "").strip().lower(), DEFAULT_LETTER)


def seq_prefix(method_kind: str | None) -> str:
    """The allocator prefix for a method kind, e.g. ``'PMA'``."""
    return f"{PUBLIC_PREFIX}{kind_letter(method_kind)}"


def format_method_id(method_kind: str | None, sequence: int) -> str:
    """``('assay', 42) -> 'PMA00042'``. Five digits, widening rather than wrapping."""
    return f"{seq_prefix(method_kind)}{int(sequence):05d}"


def parse_method_id(public_id: str | None) -> dict | None:
    """Explain a method code, for display. ``None`` if it is not one of ours."""
    text = (public_id or "").strip().upper()
    match = _PUBLIC.fullmatch(text)
    if not match:
        return None
    letter, digits = match.groups()
    return {"public_id": text, "kind": _LETTER_KINDS.get(letter, "other"),
            "sequence": int(digits)}


def allocate_method_id(conn, method_kind: str | None) -> str:
    """Allocate the next method code, atomically within this connection.

    One statement reads and writes the allocator, as the statement, project and
    entity codes do, so two concurrent extractions cannot be handed the same
    number; ``RETURNING`` gives back what was stored rather than what a prior
    ``SELECT`` expected.
    """
    from backend.store.catalogue_map import allocator_table   # circular at module level
    prefix = seq_prefix(method_kind)
    row = conn.execute(
        f"INSERT INTO {allocator_table('assessment')} (prefix, next_value) VALUES (?, 2) "
        "ON CONFLICT (prefix) DO UPDATE SET next_value = next_value + 1 "
        "RETURNING next_value", [prefix]).fetchone()
    allocated = 1 if row[0] == 2 and _is_first(conn, prefix) else row[0] - 1
    return format_method_id(method_kind, allocated)


def _is_first(conn, prefix: str) -> bool:
    from backend.store.catalogue_map import allocator_table
    row = conn.execute(
        f"SELECT next_value FROM {allocator_table('assessment')} WHERE prefix=?",
        [prefix]).fetchone()
    return bool(row and row[0] == 2)
