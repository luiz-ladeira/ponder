"""
Readable, stable identities for grounded statements.

A statement's ``id`` is a UUID: unique, but it says nothing and reads as noise in
a review. ``public_id`` is the handle a reviewer copies and cites:

    PS 000042
    │  └─────── sequence, six digits, one counter for every statement
    └────────── Ponder statement

The code carries NO topic, direction or paper type. Each of those can change
after the statement is written (an annotation is corrected, a statement is used
under a second topic, a second paper backs the same claim), and an identifier
that changed with them would stop being an identifier. The code is assigned once,
on first persist, and never changes: a statement reused in a later KER keeps the
code it was first given. The card does not display it; it is a copy handle.

The shape ``PS`` + digits is the statement form of the one Ponder id scheme
(``backend.sources.identifiers``), so ``parse_local_id`` reads it.
"""

from __future__ import annotations

#: The single allocator prefix for statement codes.
STATEMENT_PREFIX = "PS"


def normalise_topic_key(consideration_key: str) -> str:
    """Strip the legacy ``tbh_`` / ``bh_`` prefixes off a consideration key."""
    key = (consideration_key or "").strip().lower()
    for legacy in ("tbh_", "bh_"):
        if key.startswith(legacy):
            return key[len(legacy):]
    return key


def format_public_id(prefix: str, sequence: int) -> str:
    """``prefix`` + the sequence, zero-padded to six digits (wider past 999999)."""
    return f"{prefix}{sequence:06d}"
