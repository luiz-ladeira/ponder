"""
NA-04: one identity scheme for every entity Ponder stores or quotes.

Four kinds of identity live side by side, and the scheme's whole purpose is that
no two of them can ever be confused:

    AOP-Wiki key event           ``1496``              bare, exactly as the wiki writes it
    AOP-Wiki relationship        ``2039``              bare
    Ponder-minted key event      ``PK0042``            canonical (NF-12); alias ``uke:<uuid4>``
    Ponder-minted relationship   ``PR0007``            canonical; alias ``uker:<uuid4>``
    Ponder-minted AOP            ``PA0003``            canonical; alias ``user:<hex>``

The canonical codes are allocated by ``backend.sources.identifiers`` (retired
ids are skipped, see ``persistence.allocate_checked``). An id is never a
function of a title: two users who author the same title get two entities.
The ``uke:``/``uker:`` forms and the legacy ``custom-ke:``/``custom:`` forms
stay readable through ``entity_aliases``.

``entity_origin`` is the one place that says where an id comes from:
``aopwiki`` (bare number), ``ponder`` (PK/PR/PA or uke:/uker:) or
``legacy-custom`` (an id derived from a title, written before NA-04).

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


#: Internal prefixes. Lower case, colon-separated, never shown to a reader.
KE_PREFIX = "uke:"
KER_PREFIX = "uker:"

#: Legacy forms this module continues to resolve.
LEGACY_KE_PREFIX = "custom-ke:"
LEGACY_KER_PREFIX = "custom:"

#: The pre-NA-04 form of an authored AOP id, ``user:<8 hex>``. New AOPs get a
#: ``PA`` code and keep this form as an alias.
LEGACY_AOP_PREFIX = "user:"

#: Namespace for the migration's deterministic minting. Fixed forever: changing
#: it would mint a second id for every legacy entity on the next migration run.
LEGACY_NAMESPACE = uuid.UUID("6f1f5a1e-4c1e-5d2b-9f6c-0b2a7d3e8c41")

_BARE_WIKI = re.compile(r"^\d+$")

ENTITY_KINDS: tuple[str, ...] = ("ke", "ker", "aop")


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

    if kind == "aop":
        return mint_aop_id(conn)
    if kind not in ENTITY_KINDS:
        raise ValueError(f"unknown entity kind {kind!r}; expected one of {ENTITY_KINDS}")
    entity_kind = (ids.EntityKind.KEY_EVENT if kind == "ke"
                   else ids.EntityKind.RELATIONSHIP)
    from backend.sources.persistence import allocate_checked

    canonical = allocate_checked(conn, entity_kind)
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


def new_aop_alias() -> str:
    """A fresh ``user:<hex>`` alias for a newly minted AOP (never a canonical id)."""
    return f"{LEGACY_AOP_PREFIX}{uuid.uuid4().hex[:8]}"


def mint_aop_id(conn) -> str:
    """The identifier a newly authored AOP gets: a ``PA`` code.

    The old ``user:<hex>`` form is minted alongside and written into
    ``entity_aliases``, so a client that still quotes it resolves to the same AOP.
    """
    from backend.sources import identifiers as ids
    from backend.sources.persistence import allocate_checked

    canonical = allocate_checked(conn, ids.EntityKind.AOP)
    try:
        ensure_entity_alias_table(conn)
        for _ in range(5):
            try:
                register_alias(conn, new_aop_alias(), canonical,
                               kind="aop", source="legacy-user-form")
                break
            except ValueError:      # an 8-hex collision: draw another
                continue
    except Exception:                      # noqa: BLE001
        logging.getLogger(__name__).debug(
            "could not register the user: alias for %s", canonical, exc_info=True)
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


def is_custom_ker_id(value: str | None) -> bool:
    """True for a relationship id that AOP-Wiki does not hold.

    The one test behind "is this relationship the wiki's?": a legacy
    ``custom:`` id, an ``uker:`` id or a ``PR`` code is Ponder's, anything else
    is read as a wiki id exactly as before.
    """
    from backend.sources.identifiers import is_ponder_minted

    text = (value or "").strip()
    return bool(text) and (legacy_kind(text) is not None
                           or is_authored_id(text) or is_ponder_minted(text))


def entity_origin(value: str | None) -> str:
    """``'aopwiki'``, ``'ponder'`` or ``'legacy-custom'`` for an entity id.

    The one origin tag used by the interface and by exports. Anything that is
    neither a bare wiki number nor a Ponder-minted id is treated as
    ``legacy-custom`` (a title-derived id from before NA-04).
    """
    from backend.sources.identifiers import is_ponder_minted

    text = (value or "").strip()
    if is_wiki_id(text):
        return "aopwiki"
    if is_authored_id(text) or is_ponder_minted(text):
        return "ponder"
    return "legacy-custom"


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
    if is_wiki_id(text):
        return text
    row = conn.execute(
        "SELECT entity_id FROM entity_aliases WHERE alias=?", [text]).fetchone()
    if row:
        return row[0]
    from backend.sources.identifiers import is_ponder_minted
    return text if (is_authored_id(text) or is_ponder_minted(text)) else None


def equivalent_ids(conn, value: str | None) -> list[str]:
    """Every stored form of one entity id: the value, its current id, its aliases.

    What a lookup by id should match, so ``user:ab12cd34`` and ``PA0003`` find the
    same AOP and ``uker:<uuid>`` finds ``PR0007``. A value this store has never
    heard of comes back alone, so a legacy id with no alias row still matches
    exactly what it matched before.
    """
    text = (value or "").strip()
    if not text:
        return []
    out = [text]
    try:
        # Read only: a lookup must not create a table (it may run against a
        # file that is not the one that owns the alias table).
        row = conn.execute(
            "SELECT entity_id FROM entity_aliases WHERE alias=?", [text]).fetchone()
        current = row[0] if row else text
        if current not in out:
            out.append(current)
        for alias in aliases_of(conn, current):
            if alias not in out:
                out.append(alias)
    except Exception:                      # noqa: BLE001 — a store without the table
        pass
    return out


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
