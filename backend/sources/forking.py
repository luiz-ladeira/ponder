"""
Editing an AOP-Wiki entity forks it (OD-14, NH-11).

An AOP-Wiki key event or relationship read from a snapshot is not Ponder's to
edit. A user who changes one gets a new local entity instead: it carries a
Ponder identifier from the NF-12 scheme, a GUID minted from that identifier,
``source=Other``, and a note saying which AOP-Wiki entity it proposes a
revision of, read from which snapshot. The ingested structure is untouched —
``fork_*`` deep-copies before it changes anything, so the object the snapshot
produced serialises byte-identically after a fork.

Why a fork rather than an edit:

* The wiki entity is content AOP-Wiki published under its own identifier and
  its own licence. Editing it in place would leave a record claiming to be
  AOP-Wiki KE 386 while holding text AOP-Wiki never published.
* Round-tripping needs the original. A proposal to revise KE 386 is only
  readable against the KE 386 it was derived from.
* Exports are proposals for human submission (plan §3.5). A proposal names
  what it proposes to change.
"""

from __future__ import annotations

from typing import TypeVar

from backend.models.xsd_types import KERStructure, KeyEventStructure

from .identifiers import EntityKind, guid_for, urn_for
from .aopwiki.structure_only import strip_to_structure
from .source_ref import SourceKind, SourceRef

#: The XSD ``source`` enumeration value for anything not published by AOP-Wiki.
FORK_SOURCE = "Other"

T = TypeVar("T", KeyEventStructure, KERStructure)


def _fork_common(structure: T, *, kind: EntityKind, local_id: str,
                 label: str, by: str) -> T:
    """Deep-copy *structure* and re-identify the copy as a Ponder entity."""
    wiki_id = (getattr(structure, "aop_wiki_id", None) or structure.id or "")
    base = getattr(structure, "source_ref", None) or SourceRef(
        source=SourceKind.AOPWIKI_SNAPSHOT,
        sha256="", release_date="",
    )
    # A fork is Ponder content: it starts without AOP-Wiki prose.
    forked = strip_to_structure(structure.model_copy(deep=True))
    urn = urn_for(local_id)
    ref = base.fork(wiki_id=str(wiki_id), urn=urn, by=by)
    ref.derived_from_label = f"{label} {wiki_id}" if wiki_id else label
    forked.source_ref = ref
    #: The XSD ``@id``: a GUID of Ponder's own, never the AOP-Wiki GUID. Two
    #: entities carrying one GUID is the failure this prevents.
    forked.id = guid_for(local_id)
    forked.aop_wiki_id = None
    forked.source = FORK_SOURCE
    forked.source_internal_id = local_id
    forked.uri = urn
    return forked


def fork_key_event(structure: KeyEventStructure, *, local_id: str,
                   by: str = "") -> KeyEventStructure:
    """A local key event proposing a revision of an AOP-Wiki key event."""
    return _fork_common(structure, kind=EntityKind.KEY_EVENT,
                        local_id=local_id, label="Event", by=by)


def fork_relationship(structure: KERStructure, *, local_id: str,
                      by: str = "") -> KERStructure:
    """A local relationship proposing a revision of an AOP-Wiki relationship."""
    return _fork_common(structure, kind=EntityKind.RELATIONSHIP,
                        local_id=local_id, label="Relationship", by=by)


def is_fork(structure) -> bool:
    ref = getattr(structure, "source_ref", None)
    return bool(ref) and ref.source is SourceKind.PONDER_FORK


def fork_note(structure) -> str:
    """The vendor note a forked entity carries into the export."""
    ref = getattr(structure, "source_ref", None)
    return ref.vendor_note() if ref is not None else ""


__all__ = ["FORK_SOURCE", "fork_key_event", "fork_note", "fork_relationship",
           "is_fork"]
