"""
NA-19: neutral source records → the structure models the assessment path reads.

The assessment path consumes ``KeyEventStructure`` and ``KERStructure``
(``backend/models/xsd_types.py``). A source returns neutral records. One
function each converts between them, and that function is the only place where
a source's vocabulary becomes Ponder's.

Why a bridge and not a source that returns the models directly: a source that
constructed ``KERStructure`` would have to know Ponder's XSD-shaped model, and
every new source would carry that knowledge separately. One bridge means one
place to change when the model changes, and a source that only has to describe
what it holds.
"""

from __future__ import annotations

from backend.models.xsd_types import KeyEventStructure, KERStructure
from backend.sources.base import (
    KnowledgeSource,
    SourceIdentity,
    SourceKeyEvent,
    SourceRelationship,
)


def key_event_structure(record: SourceKeyEvent,
                        identity: SourceIdentity) -> KeyEventStructure:
    """One neutral key event as the structure the assessment path reads.

    ``origin`` is ``"aop-wiki"`` only for the wiki itself. Any other source is
    recorded under its own name, so a report can never imply that a fixture or a
    second source was the wiki.
    """
    return KeyEventStructure(
        id=record.id,
        aop_wiki_id=record.id if identity.name.startswith("aopwiki") else None,
        title=record.title,
        short_name=record.short_name or record.title[:60],
        description=record.description,
        measurement_methodology=record.measurement_methodology or None,
        source=identity.name,
        source_internal_id=record.id,
        uri=record.url or None,
        aop_wiki_snapshot_version=identity.content_sha256,
        origin="aop-wiki" if identity.name.startswith("aopwiki") else identity.name,
    )


def ker_structure(record: SourceRelationship,
                  identity: SourceIdentity) -> KERStructure:
    """One neutral relationship as the structure the assessment path reads."""
    return KERStructure(
        id=record.id,
        aop_wiki_id=record.id if identity.name.startswith("aopwiki") else None,
        upstream_ke_id=record.upstream_id,
        downstream_ke_id=record.downstream_id,
        description=record.description or None,
        source=identity.name,
        source_internal_id=record.id,
        uri=record.url or None,
        aop_wiki_snapshot_version=identity.content_sha256,
    )


def resolve_ker(source: KnowledgeSource, ker_id: str):
    """``(ker, upstream_ke, downstream_ke)`` for one relationship, from any source.

    This is the shape ``_resolve_ker_inputs`` needs, produced without the
    assessment path knowing which source answered.
    """
    identity = source.source_identity()
    rel = source.get_relationship(ker_id)
    up = source.get_key_event(rel.upstream_id)
    down = source.get_key_event(rel.downstream_id)
    return (
        ker_structure(rel, identity),
        key_event_structure(up, identity),
        key_event_structure(down, identity),
    )
