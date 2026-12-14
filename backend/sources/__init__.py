"""Ponder's ``sources`` package holds two things that both answer "where did this come from".

Provenance (Phase 3, NA-20, NF-12, OD-14):

``source_ref``        the block every derived record carries (NA-20)
``snapshot_releases`` the register of snapshots this instance has read (NA-20)
``identifiers``       one identifier scheme for every Ponder-minted entity (NF-12)
``forking``           editing an AOP-Wiki entity forks it (OD-14, NH-11)
``register``          the sources register read from ``docs/SOURCES.yaml`` (NF-02)

Knowledge sources (Phase 5, NA-19):

``base``              the contract a knowledge source satisfies, and its registry
``aopwiki``           the AOP-Wiki source: snapshot, download, links, adapter
``fake``              an in-memory source, so the assessment path runs offline
``bridge``, ``emod``  neutral records to the assessment path's structures

Everything that knows about a particular knowledge source lives under this
package, and nothing outside it builds a source URL or parses a source's XML.
``tests/unit/test_source_isolation.py`` is what keeps that true.

The two halves were written by two lanes that each created this file. They are
complementary: the export sets below are disjoint and neither redefines a name
the other uses.
"""

from backend.sources.identifiers import (
    EntityKind, MalformedPonderId, format_local_id, guid_for, is_ponder_minted,
    next_local_id, parse_local_id, urn_for,
)
from backend.sources.source_ref import (
    LEGACY_CHECKSUM_NOTE, UNSIGNED_FIELD_NOTE, PonderStatus, SourceKind,
    SourceRef, StubNotExportable, WikiStatus, source_ref_of,
)
from backend.sources.base import (
    DEFAULT_SOURCE,
    SOURCE_ENV,
    EntityNotFound,
    KnowledgeSource,
    SourceAop,
    SourceIdentity,
    SourceKeyEvent,
    SourceRelationship,
    SourceUnavailable,
    available_sources,
    get_source,
    register_source,
)

__all__ = [
    # provenance (NA-20, NF-12, OD-14)
    "EntityKind", "LEGACY_CHECKSUM_NOTE", "MalformedPonderId", "PonderStatus",
    "SourceKind", "SourceRef", "StubNotExportable", "UNSIGNED_FIELD_NOTE",
    "WikiStatus", "format_local_id", "guid_for", "is_ponder_minted",
    "next_local_id", "parse_local_id", "source_ref_of", "urn_for",
    # knowledge sources (NA-19)
    "DEFAULT_SOURCE", "SOURCE_ENV", "EntityNotFound", "KnowledgeSource",
    "SourceAop", "SourceIdentity", "SourceKeyEvent", "SourceRelationship",
    "SourceUnavailable", "available_sources", "get_source", "register_source",
]
