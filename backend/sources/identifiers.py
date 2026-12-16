"""
One identifier scheme for every entity Ponder mints (NF-12).

Ponder already minted three kinds of identifier, each invented separately:
statement codes (``backend.store.statement_ids``), evaluation codes
(``backend.store.evaluation_ids``) and project codes
(``backend.store.project_ids``). They happen to share a shape. This module
states that shape, extends it to the kinds that had none — authored key events,
authored relationships, Ponder-assembled AOPs and catalogue method rows — and
gives every one of them the two forms an export needs: a URN and a GUID.

The shape::

    P K 0042
    │ │ └──── body: an allocated sequence, or digits derived from an immutable key
    │ └────── kind letter, one per kind of entity
    └──────── minted by Ponder

and the three forms one entity carries:

===============  ===================================  ==========================
form             example                              where it is used
===============  ===================================  ==========================
row id           ``9f1c…`` (UUID4)                    database key, never shown
local id         ``PK0042``                           what a person quotes
URN              ``urn:ponder:ke:PK0042``             exports, RDF, cross-links
GUID             ``uuid5`` of the URN                 AOP-Wiki XML ``@id``
===============  ===================================  ==========================

Three rules make the scheme usable as an identity rather than as decoration.

**Derived from nothing mutable.** A local id is allocated (statements,
projects, authored entities, method rows) or derived from a key that cannot
change (an evaluation's ``(ker_id, version)``). No title, status, rating or
membership enters an id, so an entity keeps the identity it was first cited
under.

**Never re-issued.** Allocation goes through the ``statement_id_seq`` table,
one row per prefix, in the single statement ``backend.store.project_ids``
already uses. A deleted entity does not return its number: re-issuing
``PK0042`` would silently repoint every reference to the first holder.

**A fork's id says nothing about its parent.** Editing an AOP-Wiki entity forks
it (OD-14, NH-11), and the fork is minted as an ordinary authored entity of the
same kind. The link to the wiki entity lives in ``SourceRef.derived_from``,
which can be read, corrected and renumbered; an id that encoded the parent
could do none of those, and would break on the day AOP-Wiki renumbers.

The GUID is ``uuid5`` over the URN, so it is deterministic: exporting the same
entity twice produces the same GUID, and two Ponder instances that mint the
same local id for different entities still collide — which is why the URN, and
therefore the GUID, is scoped to the instance through
:func:`set_instance_namespace` when an instance is given its own namespace.
"""

from __future__ import annotations

import re
import uuid
from enum import Enum

#: The fixed root namespace. Derived from the repository URL rather than typed
#: as a magic constant, so it can be recomputed by anyone reading this file.
PONDER_ROOT_NAMESPACE = uuid.uuid5(uuid.NAMESPACE_URL,
                                   "https://github.com/luiz-ladeira/ponder")

#: The namespace GUIDs are minted under. One deployment may set its own, so two
#: instances that both allocate ``PK0042`` do not export the same GUID.
_INSTANCE_NAMESPACE = PONDER_ROOT_NAMESPACE


def set_instance_namespace(seed: str | None) -> uuid.UUID:
    """Scope minted GUIDs to this instance. ``None`` restores the root."""
    global _INSTANCE_NAMESPACE
    _INSTANCE_NAMESPACE = (PONDER_ROOT_NAMESPACE if not seed
                           else uuid.uuid5(PONDER_ROOT_NAMESPACE, seed))
    return _INSTANCE_NAMESPACE


def instance_namespace() -> uuid.UUID:
    return _INSTANCE_NAMESPACE


class EntityKind(str, Enum):
    """Every kind of entity Ponder mints an identifier for.

    The value is the URN token. ``letter`` is the character after ``P`` in the
    local id.
    """
    STATEMENT = "statement"      # a grounded statement, in a run and in the bank
    EVALUATION = "evaluation"    # one stored version of one relationship
    PROJECT = "project"          # a project
    KEY_EVENT = "ke"             # a key event authored in Ponder, or forked
    RELATIONSHIP = "ker"         # a relationship authored in Ponder, or forked
    AOP = "aop"                  # an AOP assembled in Ponder, or forked
    METHOD = "method"            # a catalogue method row

    @property
    def letter(self) -> str:
        return _KIND_LETTERS[self]


_KIND_LETTERS: dict[EntityKind, str] = {
    EntityKind.STATEMENT: "S",
    EntityKind.EVALUATION: "E",
    EntityKind.PROJECT: "J",
    EntityKind.KEY_EVENT: "K",
    EntityKind.RELATIONSHIP: "R",
    EntityKind.AOP: "A",
    EntityKind.METHOD: "M",
}

_LETTER_KINDS: dict[str, EntityKind] = {v: k for k, v in _KIND_LETTERS.items()}

#: Kinds whose body is an allocated sequence, with the allocator prefix each
#: uses in ``statement_id_seq``. ``PJ`` is already allocated this way by
#: ``backend.store.project_ids``; the four below follow it unchanged.
ALLOCATED_KINDS: dict[EntityKind, str] = {
    EntityKind.PROJECT: "PJ",
    EntityKind.KEY_EVENT: "PK",
    EntityKind.RELATIONSHIP: "PR",
    EntityKind.AOP: "PA",
    EntityKind.METHOD: "PM",
}

#: Minimum width of an allocated body. Numbers widen past it, never wrap.
_ALLOCATED_WIDTH = 4

_LOCAL_ID = re.compile(r"^P([SEJKRAM])([A-Z0-9]{4,})$")

#: A statement in the Evidence bank is the same entity as the statement a run
#: extracted, so it keeps its ``PS…`` code there. The bank is a place a
#: statement is visible from, not a second kind of thing (plan §3, privacy lane).
BANK_KIND = EntityKind.STATEMENT


class MalformedPonderId(ValueError):
    """The string is not a Ponder-minted local identifier."""


def format_local_id(kind: EntityKind, body: str | int) -> str:
    """``(KEY_EVENT, 42) -> 'PK0042'``; a string body is used as given."""
    if isinstance(body, int):
        body = f"{body:0{_ALLOCATED_WIDTH}d}"
    local = f"P{kind.letter}{str(body).strip().upper()}"
    if not _LOCAL_ID.match(local):
        raise MalformedPonderId(f"{local!r} is not a well-formed Ponder id")
    return local


def parse_local_id(local_id: str) -> tuple[EntityKind, str]:
    """``'PK0042' -> (EntityKind.KEY_EVENT, '0042')``.

    Raises :class:`MalformedPonderId` rather than returning ``None``: a caller
    that cannot tell a malformed id from an unknown one tends to store it.
    """
    m = _LOCAL_ID.match((local_id or "").strip().upper())
    if not m:
        raise MalformedPonderId(f"{local_id!r} is not a Ponder local id")
    return _LETTER_KINDS[m.group(1)], m.group(2)


def is_ponder_minted(value: str | None) -> bool:
    """True for anything this scheme issued. An AOP-Wiki number is not."""
    try:
        parse_local_id(value or "")
        return True
    except MalformedPonderId:
        return False


def urn_for(local_id: str) -> str:
    """``'PK0042' -> 'urn:ponder:ke:PK0042'``."""
    kind, _ = parse_local_id(local_id)
    return f"urn:ponder:{kind.value}:{local_id.strip().upper()}"


def guid_for(local_id: str) -> str:
    """The deterministic GUID an export carries for this entity.

    AOP-Wiki's XSD requires a GUID on exported entities. A Ponder entity has no
    AOP-Wiki GUID, so one is minted here from the URN: stable across processes
    and re-exports, and distinct from any GUID AOP-Wiki issued.
    """
    return str(uuid.uuid5(_INSTANCE_NAMESPACE, urn_for(local_id)))


def next_local_id(conn, kind: EntityKind) -> str:
    """Allocate the next local id of *kind*, atomically on this connection.

    Same single statement ``backend.store.project_ids`` uses: read and write in
    one, so two concurrent creates cannot be handed the same number.
    """
    prefix = ALLOCATED_KINDS.get(kind)
    if prefix is None:
        raise MalformedPonderId(f"{kind.value} is derived, not allocated")
    # Imported here: backend.store imports backend.models, which imports this
    # package, so a module-level import would be circular.
    from backend.store.catalogue_map import allocator_table
    # A project's code (PJ) is owned by the users file; the others by assessments.
    table = allocator_table("project" if kind is EntityKind.PROJECT else "assessment")
    row = conn.execute(
        f"INSERT INTO {table} (prefix, next_value) VALUES (?, 2) "
        "ON CONFLICT (prefix) DO UPDATE SET next_value = next_value + 1 "
        "RETURNING next_value", [prefix]).fetchone()
    stored = conn.execute(
        f"SELECT next_value FROM {table} WHERE prefix=?", [prefix]).fetchone()
    allocated = 1 if (row[0] == 2 and stored and stored[0] == 2) else row[0] - 1
    return format_local_id(kind, allocated)


def describe(local_id: str) -> dict:
    """Everything the scheme knows about one id, for display and for exports."""
    kind, body = parse_local_id(local_id)
    return {
        "local_id": local_id.strip().upper(),
        "kind": kind.value,
        "body": body,
        "allocated": kind in ALLOCATED_KINDS,
        "urn": urn_for(local_id),
        "guid": guid_for(local_id),
    }


__all__ = [
    "ALLOCATED_KINDS", "BANK_KIND", "EntityKind", "MalformedPonderId",
    "PONDER_ROOT_NAMESPACE", "describe", "format_local_id", "guid_for",
    "instance_namespace", "is_ponder_minted", "next_local_id",
    "parse_local_id", "set_instance_namespace", "urn_for",
]
