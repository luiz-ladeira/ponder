"""
NA-04: one identity scheme for every entity Ponder stores or quotes.

Four kinds of identity live side by side, and the scheme's whole purpose is that
no two of them can ever be confused:

    AOP-Wiki key event           ``1496``              bare, exactly as the wiki writes it
    AOP-Wiki relationship        ``2039``              bare
    Ponder-authored key event    ``uke:<uuid4>``       internal; public ``PKU00031``
    Ponder-authored relationship ``uker:<uuid4>``      internal; public ``PRU00007``

What this replaces. An authored key event was identified by a slug of its own
title (``app.py:710``: ``custom-ke:{short.lower().replace(' ', '-')[:50]}``),
and an authored relationship by a key built from its endpoints
(``custom:ke25--x-slug``). Both are derived from mutable text, so two users
entering "Thyroid hormone synthesis, decreased" got **one** id and silently
shared an entity, and renaming an event changed its id and orphaned every
reference to it. Neither property is repairable by validation: the id has to
stop being a function of the title.

So an authored entity's id is a uuid4, minted once at creation and never
recomputed. The title is free to change. Two users authoring the same title get
two entities, which is the honest answer — whether they describe the same
biology is a curation question, answered by the crosswalk (NA-24), never by a
collision in a slug.

The public id is the readable half, allocated in sequence from the same
``statement_id_seq`` allocator the projects and statements use:

    PKU 00031            PRU 00007
    │   └── allocation order, five digits (widens past 99999)
    └────── Ponder Key event, User-authored  /  Ponder Relationship, User-authored

``PKU``/``PRU`` is deliberately letter-led and fixed-width, so an authored code
can never be read as an AOP-Wiki number: the wiki's ids are bare integers, and
no bare integer matches these patterns. A reader who sees ``1496`` knows the
entity is the wiki's; a reader who sees ``PKU00031`` knows it is Ponder's, and
that Ponder is accountable for it.

Legacy ids stay readable through ``entity_aliases`` (migration 7). Every
``custom-ke:…`` and ``custom:…`` id already written into a stored payload keeps
resolving, pointing at the uuid the migration minted for it. That minting is
``uuid5`` over the legacy string, not ``uuid4``, which is what makes the
migration idempotent: re-running it computes the same uuid and inserts the same
alias row.
"""

from __future__ import annotations

import logging
import re
import uuid
from datetime import datetime, timezone

from backend.store.catalogue_map import allocator_table

#: Internal prefixes. Lower case, colon-separated, never shown to a reader.
KE_PREFIX = "uke:"
KER_PREFIX = "uker:"

#: Public prefixes. Upper case, shown everywhere a person reads an id.
KE_PUBLIC_PREFIX = "PKU"
KER_PUBLIC_PREFIX = "PRU"

#: Sequence names in ``statement_id_seq``. They are the public prefixes, so the
#: allocator table reads the same way the codes do.
KE_SEQ_PREFIX = KE_PUBLIC_PREFIX
KER_SEQ_PREFIX = KER_PUBLIC_PREFIX

#: Legacy forms this module continues to resolve.
LEGACY_KE_PREFIX = "custom-ke:"
LEGACY_KER_PREFIX = "custom:"

#: Namespace for the migration's deterministic minting. Fixed forever: changing
#: it would mint a second id for every legacy entity on the next migration run.
LEGACY_NAMESPACE = uuid.UUID("6f1f5a1e-4c1e-5d2b-9f6c-0b2a7d3e8c41")

_BARE_WIKI = re.compile(r"^\d+$")
_PUBLIC_KE = re.compile(rf"^{KE_PUBLIC_PREFIX}(\d{{5,}})$")
_PUBLIC_KER = re.compile(rf"^{KER_PUBLIC_PREFIX}(\d{{5,}})$")

ENTITY_KINDS: tuple[str, ...] = ("ke", "ker")


# ── minting ───────────────────────────────────────────────────────────────────

def new_ke_id() -> str:
    """A fresh authored key-event id. Independent of the title, by construction."""
    return f"{KE_PREFIX}{uuid.uuid4()}"


def new_ker_id() -> str:
    """A fresh authored relationship id."""
    return f"{KER_PREFIX}{uuid.uuid4()}"


def mint_canonical_id(conn, kind: str) -> str:
    """The identifier a newly authored entity gets (owner's resolution, 2026-12-11).

    Two schemes minted an authored entity id: NF-12's ``PK…``/``PR…`` local
    ids (``backend.sources.identifiers``) and NA-04's ``uke:``/``uker:`` uuids
    (this module). The owner resolved it: **NF-12 is canonical, and the NA-04
    forms are kept as aliases that still resolve.** This function is the one
    place a new authored id is minted, so the two schemes cannot drift apart
    again.

    The NA-04 form is minted alongside and written into ``entity_aliases``, so
    a client that still builds or quotes a ``uke:`` id resolves to the same
    entity. Nothing already stored changes: migration 7's ``custom-ke:`` and
    ``custom:`` aliases keep pointing where they pointed.
    """
    from backend.sources import identifiers as ids

    entity_kind = (ids.EntityKind.KEY_EVENT if kind == "ke"
                   else ids.EntityKind.RELATIONSHIP)
    if kind not in ENTITY_KINDS:
        raise ValueError(f"unknown entity kind {kind!r}; expected one of {ENTITY_KINDS}")
    canonical = ids.next_local_id(conn, entity_kind)
    try:
        ensure_entity_alias_table(conn)
        register_alias(conn, new_entity_id(kind), canonical,
                       kind=kind, source="na04-form")
    except Exception:                      # noqa: BLE001
        # An alias is a convenience for readers of the older form. Failing to
        # write one must not stop an entity being created.
        logging.getLogger(__name__).debug(
            "could not register the NA-04 alias for %s", canonical, exc_info=True)
    return canonical


def new_entity_id(kind: str) -> str:
    """``new_ke_id()`` or ``new_ker_id()`` by kind."""
    if kind == "ke":
        return new_ke_id()
    if kind == "ker":
        return new_ker_id()
    raise ValueError(f"unknown entity kind {kind!r}; expected one of {ENTITY_KINDS}")


def legacy_entity_id(legacy_id: str) -> str:
    """The authored id a legacy ``custom-ke:``/``custom:`` id maps to.

    Deterministic (``uuid5``), so the migration that writes the alias row can be
    run any number of times and compute the same answer. Never used for a new
    entity, which gets a uuid4.
    """
    text = (legacy_id or "").strip()
    kind = legacy_kind(text)
    if kind is None:
        raise ValueError(f"{legacy_id!r} is not a legacy authored id")
    prefix = KE_PREFIX if kind == "ke" else KER_PREFIX
    return f"{prefix}{uuid.uuid5(LEGACY_NAMESPACE, text)}"


# ── reading an id ─────────────────────────────────────────────────────────────

def is_wiki_id(value: str | None) -> bool:
    """True for a bare AOP-Wiki number. Wiki ids stay bare; nothing else is bare."""
    return bool(_BARE_WIKI.fullmatch((value or "").strip()))


def is_authored_id(value: str | None) -> bool:
    """True for ``uke:…`` or ``uker:…``."""
    text = (value or "").strip()
    return text.startswith(KE_PREFIX) or text.startswith(KER_PREFIX)


def legacy_kind(value: str | None) -> str | None:
    """``'ke'``, ``'ker'`` or ``None`` for a legacy id.

    Order matters: ``custom-ke:`` must be tested before ``custom:``, because
    neither is a prefix of the other but a careless ``startswith("custom")``
    would catch both.
    """
    text = (value or "").strip()
    if text.lower().startswith(LEGACY_KE_PREFIX):
        return "ke"
    if text.lower().startswith(LEGACY_KER_PREFIX):
        return "ker"
    return None


def entity_kind(value: str | None) -> str | None:
    """``'ke'``, ``'ker'`` or ``None`` for an authored or legacy id."""
    text = (value or "").strip()
    if text.startswith(KE_PREFIX):
        return "ke"
    if text.startswith(KER_PREFIX):
        return "ker"
    return legacy_kind(text)


def format_public_id(kind: str, number: int) -> str:
    """``('ke', 31) -> 'PKU00031'``. Five digits, widening rather than wrapping."""
    if kind == "ke":
        return f"{KE_PUBLIC_PREFIX}{int(number):05d}"
    if kind == "ker":
        return f"{KER_PUBLIC_PREFIX}{int(number):05d}"
    raise ValueError(f"unknown entity kind {kind!r}; expected one of {ENTITY_KINDS}")


def parse_public_id(public_id: str | None) -> dict | None:
    """Explain an authored public id, for display. ``None`` if it is not one of ours."""
    text = (public_id or "").strip().upper()
    match = _PUBLIC_KE.fullmatch(text)
    if match:
        return {"public_id": text, "kind": "ke", "number": int(match.group(1)),
                "source": "ponder"}
    match = _PUBLIC_KER.fullmatch(text)
    if match:
        return {"public_id": text, "kind": "ker", "number": int(match.group(1)),
                "source": "ponder"}
    return None


def looks_like_wiki_number(public_id: str | None) -> bool:
    """Guard: an authored public id must never be readable as a wiki number.

    Asserted by the tests rather than trusted: a future prefix change that made
    ``PKU`` numeric would silently create ids that resolve against the wrong
    source.
    """
    return bool(_BARE_WIKI.fullmatch((public_id or "").strip()))


# ── allocation ────────────────────────────────────────────────────────────────

def next_public_id(conn, kind: str) -> str:
    """Allocate the next authored public id, atomically within this connection.

    One statement reads and writes the allocator, as ``project_ids`` does, so
    two concurrent creates cannot be handed the same number; ``RETURNING`` gives
    back what was stored rather than what a prior ``SELECT`` expected.
    """
    prefix = KE_SEQ_PREFIX if kind == "ke" else KER_SEQ_PREFIX
    if kind not in ENTITY_KINDS:
        raise ValueError(f"unknown entity kind {kind!r}; expected one of {ENTITY_KINDS}")
    row = conn.execute(
        f"INSERT INTO {allocator_table('assessment')} (prefix, next_value) VALUES (?, 2) "
        "ON CONFLICT (prefix) DO UPDATE SET next_value = next_value + 1 "
        "RETURNING next_value", [prefix]).fetchone()
    # On the first insert the stored next_value is 2 and the number just
    # allocated is 1; afterwards the returned value IS the number allocated.
    allocated = 1 if row[0] == 2 and _is_first(conn, prefix) else row[0] - 1
    return format_public_id(kind, allocated)


def _is_first(conn, prefix: str) -> bool:
    """True when this prefix had no row before the allocating statement ran."""
    row = conn.execute(
        f"SELECT next_value FROM {allocator_table('assessment')} WHERE prefix=?",
        [prefix]).fetchone()
    return bool(row and row[0] == 2)


# ── the alias table ───────────────────────────────────────────────────────────

ENTITY_ALIASES_DDL = """
-- Every identifier that has ever referred to an entity, other than its current
-- one. Legacy ``custom-ke:slug`` and ``custom:…`` ids live here so that a
-- stored payload, an exported report or a bookmarked URL written before NA-04
-- still resolves. A row is never deleted: an id that stops resolving is a
-- citation that stops working.
CREATE TABLE IF NOT EXISTS entity_aliases (
    alias        VARCHAR PRIMARY KEY,   -- the old identifier, verbatim
    entity_id    VARCHAR NOT NULL,      -- uke:<uuid> / uker:<uuid>
    entity_kind  VARCHAR NOT NULL,      -- 'ke' | 'ker'
    alias_source VARCHAR NOT NULL,      -- 'legacy-custom' | 'rename' | 'merge'
    created_at   TIMESTAMPTZ NOT NULL
);
"""


def ensure_entity_alias_table(conn) -> None:
    """Create ``entity_aliases`` if absent. Idempotent."""
    conn.execute(ENTITY_ALIASES_DDL)


def register_alias(conn, alias: str, entity_id: str, *,
                   kind: str | None = None,
                   source: str = "legacy-custom") -> None:
    """Record that ``alias`` resolves to ``entity_id``. Idempotent.

    An alias already pointing at a DIFFERENT entity is left alone and the new
    claim is refused: re-pointing an id that has been cited is a merge, and a
    merge is a curation decision, never a side effect of a write.
    """
    alias = (alias or "").strip()
    if not alias:
        raise ValueError("an alias cannot be empty")
    kind = kind or entity_kind(entity_id)
    if kind not in ENTITY_KINDS:
        raise ValueError(f"cannot register alias {alias!r}: unknown entity kind {kind!r}")
    existing = conn.execute(
        "SELECT entity_id FROM entity_aliases WHERE alias=?", [alias]).fetchone()
    if existing is not None:
        if existing[0] != entity_id:
            raise ValueError(
                f"alias {alias!r} already resolves to {existing[0]!r}; "
                f"re-pointing it at {entity_id!r} would silently move a cited id"
            )
        return
    conn.execute(
        "INSERT INTO entity_aliases (alias, entity_id, entity_kind, alias_source, "
        "created_at) VALUES (?,?,?,?,?)",
        [alias, entity_id, kind, source, datetime.now(timezone.utc)],
    )


def resolve_entity_id(conn, value: str | None) -> str | None:
    """The current id for ``value``, following one alias hop.

    Returns the input unchanged for a bare wiki id and for an id that is already
    current; ``None`` for an identifier this store has never seen.
    """
    text = (value or "").strip()
    if not text:
        return None
    if is_wiki_id(text) or is_authored_id(text):
        return text
    row = conn.execute(
        "SELECT entity_id FROM entity_aliases WHERE alias=?", [text]).fetchone()
    return row[0] if row else None


def aliases_of(conn, entity_id: str) -> list[str]:
    """Every identifier that resolves to ``entity_id``, oldest first."""
    rows = conn.execute(
        "SELECT alias FROM entity_aliases WHERE entity_id=? ORDER BY created_at, alias",
        [entity_id]).fetchall()
    return [r[0] for r in rows]


# ── migration 7 ───────────────────────────────────────────────────────────────
#
# Migration 27 is reserved for NRL-03's build-identity columns (owner decision
# D-10), so the store lane's own numbering starts at 7.

#: Columns scanned for legacy ids, as ``(table, column)``. JSON payloads are
#: scanned as text: the legacy ids are opaque strings wherever they appear, and
#: a text scan finds them inside a nested structure that a typed path would
#: have to know the shape of.
_LEGACY_SCAN: tuple[tuple[str, str], ...] = (
    ("evaluations", "ker_id"),
    ("evaluations", "payload"),
    ("aop_ker_links", "ker_id"),
    ("aop_evaluations", "payload"),
    ("statement_bank", "ker_id"),
)

_LEGACY_IN_TEXT = re.compile(r"(custom-ke:[A-Za-z0-9_\-]+|custom:[A-Za-z0-9_\-]+)")


def scan_legacy_ids(conn) -> set[str]:
    """Every legacy authored id this database still mentions.

    Reads each scanned column explicitly, never ``SELECT *``: ``evaluations``
    carries a ``TIMESTAMPTZ`` that DuckDB 2.0 cannot hand back without ``pytz``,
    which is not a dependency of this project.
    """
    found: set[str] = set()
    for table, column in _LEGACY_SCAN:
        try:
            rows = conn.execute(
                f"SELECT CAST({column} AS VARCHAR) FROM {table} "
                f"WHERE CAST({column} AS VARCHAR) LIKE '%custom%'"
            ).fetchall()
        except Exception:   # noqa: BLE001 — a table a given database never created
            continue
        for (text,) in rows:
            found.update(_LEGACY_IN_TEXT.findall(text or ""))
    return found


def _apply_migration_7(conn) -> None:
    """Create ``entity_aliases`` and map every legacy id found in this database.

    Idempotent in both halves: the DDL is ``IF NOT EXISTS``, and each alias is
    minted with ``uuid5`` and inserted only when absent, so a second run of the
    migration inserts nothing and changes nothing.

    Stored payloads are NOT rewritten. The legacy id inside a payload is what
    that evaluation was built from, and the alias table is what makes it
    resolve; rewriting the payload would edit the record of a past run.
    """
    ensure_entity_alias_table(conn)
    for legacy in sorted(scan_legacy_ids(conn)):
        kind = legacy_kind(legacy)
        if kind is None:
            continue
        register_alias(conn, legacy, legacy_entity_id(legacy),
                       kind=kind, source="legacy-custom")


def register_store_migrations() -> None:
    """Hand this module's migrations to the store-wide runner."""
    from backend.store.db import register_migration

    register_migration(
        7, "entity_aliases: legacy custom ids resolve to authored uuids (NA-04)",
        _apply_migration_7, dbs=("assessments",))


register_store_migrations()
