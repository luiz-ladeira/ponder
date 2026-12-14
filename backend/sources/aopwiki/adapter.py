"""
NA-19: the AOP-Wiki as a :class:`backend.sources.base.KnowledgeSource`.

This is a thin façade over the code that has always run — the pinned XML
snapshot (:mod:`backend.sources.aopwiki.snapshot`) with the per-entity JSON
feeds as a fallback (:mod:`backend.sources.aopwiki.native_json`). It adds no
parsing of its own. What it adds is the boundary: callers ask a *source* for a
key event, and the fact that the answer came from the wiki's XML, at a named
release, with a known digest, becomes a recorded property of the run instead of
an assumption spread across nine modules.

``PONDER_SOURCE=aopwiki2`` selects this adapter. ``aopwiki`` (the default) is
registered to the same implementation: the two names exist so that an instance
can be moved onto the adapter and back without a code change, which is what
makes the move reversible in production.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from backend.sources import links_licence
from backend.sources.aopwiki import links
from backend.sources.base import (
    EntityNotFound,
    SourceAop,
    SourceIdentity,
    SourceKeyEvent,
    SourceRelationship,
    register_source,
)

log = logging.getLogger(__name__)

#: The source's own terms. Stated, not assumed: the XSD export and every report
#: that reproduces wiki text carries it.
LICENCE = links_licence.AOPWIKI_LICENCE


def _as_text(value: Any) -> str:
    return "" if value is None else str(value)


class AopWikiSource:
    """The AOP-Wiki, read through the pinned snapshot with a JSON fallback."""

    name = "aopwiki2"

    def __init__(self, snapshot=None) -> None:
        self._snapshot = snapshot

    # ── identity ──────────────────────────────────────────────────────────────

    def _active_snapshot(self):
        if self._snapshot is not None:
            return self._snapshot
        from backend.sources.aopwiki.snapshot import get_active_snapshot
        return get_active_snapshot()

    def source_identity(self) -> SourceIdentity:
        """Never raises: an identity that failed to be computed would be recorded
        as "no source", which reads as "no provenance" rather than as a defect."""
        release, digest = "", ""
        try:
            snap = self._active_snapshot()
            if snap is not None:
                digest = _as_text(getattr(snap, "version", ""))
                release = _as_text(getattr(snap, "release", "")) or "snapshot"
            else:
                release = "live-json"
        except Exception as exc:   # noqa: BLE001 — identity must not break a run
            log.warning("AOP-Wiki source identity unavailable: %s", exc)
        return SourceIdentity(
            name=self.name,
            release=release,
            content_sha256=digest,
            retrieved_at=datetime.now(timezone.utc).isoformat(),
            licence=LICENCE,
            base_url=links.BASE,
        )

    # ── lookups ───────────────────────────────────────────────────────────────

    def _absent_from_snapshot(self, finder: str, entity_id: str) -> bool:
        """True when a snapshot is loaded and simply does not hold this entity.

        NA-25. "The source does not have this entity" and "the source could not
        be reached" are different answers, and the adapter conflated them: with
        a snapshot loaded, a missing id still fell through to the live feed,
        made a network call, and surfaced as an availability error. Asking the
        snapshot first makes a pinned instance answer offline and makes
        ``EntityNotFound`` mean what the protocol says it means.
        """
        snapshot = self._active_snapshot()
        if snapshot is None:
            return False
        try:
            return getattr(snapshot, finder)(str(entity_id)) is None
        except Exception:   # noqa: BLE001 — a finder that raises is not an answer
            return False

    def get_key_event(self, ke_id: str) -> SourceKeyEvent:
        from backend.sources.aopwiki.snapshot import fetch_ke, is_stub
        if self._absent_from_snapshot("find_ke", ke_id):
            raise EntityNotFound(f"AOP-Wiki has no key event {ke_id!r}")
        structure = fetch_ke(str(ke_id), self._active_snapshot())
        if is_stub(structure):
            raise EntityNotFound(f"AOP-Wiki has no key event {ke_id!r}")
        return SourceKeyEvent(
            id=_as_text(getattr(structure, "aop_wiki_id", None) or ke_id),
            title=_as_text(getattr(structure, "title", "")),
            short_name=_as_text(getattr(structure, "short_name", "")),
            description=_as_text(getattr(structure, "description", "")),
            biological_level=_as_text(
                getattr(structure, "biological_level", "")
                or getattr(structure, "level_of_biological_organisation", "")),
            measurement_methodology=_as_text(
                getattr(structure, "measurement_methodology", "")),
            components=tuple(getattr(structure, "components", ()) or ()),
            references=tuple(getattr(structure, "references", ()) or ()),
            associated_tests=tuple(getattr(structure, "associated_tests", ()) or ()),
            url=links.event_url(getattr(structure, "aop_wiki_id", None) or ke_id),
            raw={"structure": structure},
        )

    def get_relationship(self, ker_id: str) -> SourceRelationship:
        from backend.sources.aopwiki.snapshot import fetch_ker, is_stub
        if self._absent_from_snapshot("find_ker", ker_id):
            raise EntityNotFound(f"AOP-Wiki has no relationship {ker_id!r}")
        structure = fetch_ker(str(ker_id), self._active_snapshot())
        if is_stub(structure):
            raise EntityNotFound(f"AOP-Wiki has no relationship {ker_id!r}")
        # NA-25. ``KERStructure`` carries ``upstream_ke_id`` and
        # ``downstream_ke_id`` (backend/models/xsd_types.py:181-182);
        # ``upstream_ke`` is a field of an EvaluationRecord, not of the
        # structure this function is given. Reading only the object form
        # returned an empty endpoint for every snapshot-parsed relationship,
        # which the contract suite caught the first time it ran against two
        # sources. The id form is read first, the object form is kept as a
        # fallback for the records that do carry it.
        upstream = getattr(structure, "upstream_ke", None)
        downstream = getattr(structure, "downstream_ke", None)
        return SourceRelationship(
            id=_as_text(getattr(structure, "aop_wiki_id", None) or ker_id),
            upstream_id=_as_text(getattr(structure, "upstream_ke_id", "")
                                 or getattr(upstream, "aop_wiki_id", "")
                                 or getattr(upstream, "id", "")),
            downstream_id=_as_text(getattr(structure, "downstream_ke_id", "")
                                   or getattr(downstream, "aop_wiki_id", "")
                                   or getattr(downstream, "id", "")),
            title=_as_text(getattr(structure, "title", "")),
            description=_as_text(getattr(structure, "description", "")),
            mechanism=_as_text(getattr(structure, "mechanism", "")),
            adjacency=_as_text(getattr(structure, "adjacency", "")),
            url=links.relationship_url(
                getattr(structure, "aop_wiki_id", None) or ker_id),
            raw={"structure": structure},
        )

    def get_aop(self, aop_id: str) -> SourceAop:
        from backend.sources.aopwiki.snapshot import fetch_aop
        if self._absent_from_snapshot("aop_structure", aop_id):
            raise EntityNotFound(f"AOP-Wiki has no AOP {aop_id!r}")
        structure = fetch_aop(str(aop_id), self._active_snapshot())
        if structure is None:
            raise EntityNotFound(f"AOP-Wiki has no AOP {aop_id!r}")
        # NA-25. ``AopStructure`` holds ``key_event_ids`` as ``(ke_id, role)``
        # pairs and ``relationships`` as ``(ker_id, adjacency)`` pairs
        # (backend/models/aop.py:522-524). Reading ``structure.key_events`` and
        # taking ``.id`` off each entry therefore produced a tuple of empty
        # strings for every snapshot-parsed AOP: the attribute does not exist,
        # and a tuple has no ``id``. The contract suite caught it.
        kes = tuple(
            _as_text(entry[0] if isinstance(entry, (tuple, list)) else
                     (getattr(entry, "aop_wiki_id", "") or getattr(entry, "id", "")))
            for entry in (getattr(structure, "key_event_ids", ()) or ())
        )
        kers = tuple(
            _as_text(entry[0] if isinstance(entry, (tuple, list)) else
                     (getattr(entry, "aop_wiki_id", "") or getattr(entry, "id", "")))
            for entry in (getattr(structure, "relationships", ()) or ())
        )
        return SourceAop(
            id=_as_text(getattr(structure, "aop_wiki_id", None) or aop_id),
            title=_as_text(getattr(structure, "title", "")),
            short_name=_as_text(getattr(structure, "short_name", "")),
            key_event_ids=kes,
            relationship_ids=kers,
            url=links.aop_url(getattr(structure, "aop_wiki_id", None) or aop_id),
            raw={"structure": structure},
        )


register_source("aopwiki2", AopWikiSource)
register_source("aopwiki", AopWikiSource)
