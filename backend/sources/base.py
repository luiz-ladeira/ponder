"""
NA-19: the contract a knowledge source satisfies, and the registry that picks one.

Ponder reads key events and key event relationships from somewhere. Until now
that somewhere was the AOP-Wiki, spelled out in nine modules: handlers built
``aopwiki.org`` links inline, the assessor imported ``backend.ingestion.aopwiki``
directly, and the settings manager downloaded the wiki's XML. Nothing was wrong
with any one of those lines; together they made "which source is this
assessment grounded in" unanswerable, and a second source unaddable.

A source is now one object implementing :class:`KnowledgeSource`. It returns
**neutral records** — dataclasses that name what Ponder needs, not what any one
source happens to serve — and it reports a ``source_identity()`` that goes into
the run provenance, so a stored assessment says which source, at which release,
with which content digest, produced the structure it rated.

The source is selected by ``PONDER_SOURCE``. ``aopwiki`` (the default) is the
code that has always run; ``aopwiki2`` is the same data through the adapter;
``fake`` is an in-memory source that drives a KER assessment with no network at
all, which is how the assessment path is tested offline.

What a source is NOT. It does not rate, does not retrieve literature, and does
not decide adjacency policy. It answers three questions — what is this key
event, what is this relationship, what is this AOP — and says where the answer
came from.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable

#: Environment variable naming the active source.
SOURCE_ENV = "PONDER_SOURCE"

#: The source used when ``PONDER_SOURCE`` is unset: the code that has always run.
DEFAULT_SOURCE = "aopwiki"


class SourceUnavailable(RuntimeError):
    """The source could not answer. Never raised for "this entity does not exist"."""


class EntityNotFound(LookupError):
    """The source answered, and the entity is not in it."""


@dataclass(frozen=True)
class SourceIdentity:
    """Which source, at which release, produced a record.

    Written into the run provenance. ``content_sha256`` is the digest of the
    snapshot or payload actually read, which is what makes a stored assessment
    re-checkable: a later release of the same source has a different digest, so
    "the structure changed under us" is visible instead of inferred.
    """
    name: str                        # 'aopwiki' | 'aopwiki2' | 'fake' | …
    release: str = ""                # quarterly date, 'nightly', or a fixture tag
    content_sha256: str = ""         # digest of the snapshot or payload read
    retrieved_at: str = ""           # ISO-8601, when the bytes were obtained
    licence: str = ""                # the source's own terms, verbatim
    base_url: str = ""               # where a reader goes to check an entity

    def as_dict(self) -> dict[str, str]:
        return {
            "name": self.name,
            "release": self.release,
            "content_sha256": self.content_sha256,
            "retrieved_at": self.retrieved_at,
            "licence": self.licence,
            "base_url": self.base_url,
        }


# ── neutral records ───────────────────────────────────────────────────────────
#
# EMOD, the Evidence Model, is the vocabulary these map onto. The name is
# taken from the published schema (``aop_emod_linkml.yaml``, "AOP Wiki Data
# Model with EMOD"), which is the artefact Ponder's exports are checked
# against; the 2026-12-09 plan called the same thing an "Effect Model
# Description", and that reading is retired so one term is used everywhere.
# (NA-19). The mapping is stated here, at the contract, rather than discovered
# later at the export:
#
#     Ponder                              EMOD
#     ─────────────────────────────────── ───────────────────────────────────
#     KE measurement                      Assay
#     StudyEvidenceRecord per KE          Observation
#     KER axis evidence                   Evidence
#
# The record classes below carry the Ponder side. ``backend.sources.emod`` holds
# the names of the EMOD side and the test that the two agree.


@dataclass(frozen=True)
class SourceKeyEvent:
    """A key event as a source describes it, before Ponder adds anything."""
    id: str                               # the source's own identifier
    title: str = ""
    short_name: str = ""
    description: str = ""
    biological_level: str = ""
    measurement_methodology: str = ""     # parsed and, until NA-08, discarded
    components: tuple[dict[str, Any], ...] = ()   # biological-events (NO-03)
    references: tuple[str, ...] = ()
    associated_tests: tuple[str, ...] = ()
    url: str = ""
    raw: dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass(frozen=True)
class SourceRelationship:
    """A key event relationship as a source describes it."""
    id: str
    upstream_id: str = ""
    downstream_id: str = ""
    title: str = ""
    description: str = ""
    mechanism: str = ""
    adjacency: str = ""                   # 'adjacent' | 'non-adjacent' | ''
    url: str = ""
    raw: dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass(frozen=True)
class SourceAop:
    """An AOP as a source describes it: membership and order, never ratings."""
    id: str
    title: str = ""
    short_name: str = ""
    key_event_ids: tuple[str, ...] = ()
    relationship_ids: tuple[str, ...] = ()
    url: str = ""
    raw: dict[str, Any] = field(default_factory=dict, repr=False)


@runtime_checkable
class KnowledgeSource(Protocol):
    """What every source answers. Three lookups and an identity."""

    name: str

    def source_identity(self) -> SourceIdentity:
        """Which source, at which release, with which digest. Never raises."""
        ...

    def get_key_event(self, ke_id: str) -> SourceKeyEvent:
        """One key event. ``EntityNotFound`` when the source has no such entity."""
        ...

    def get_relationship(self, ker_id: str) -> SourceRelationship:
        """One relationship."""
        ...

    def get_aop(self, aop_id: str) -> SourceAop:
        """One AOP: its membership and order."""
        ...


# ── the registry ──────────────────────────────────────────────────────────────

_FACTORIES: dict[str, Any] = {}


def register_source(name: str, factory) -> None:
    """Register a source factory under ``name``. Re-registering is refused.

    A silent re-registration would let an import order decide which code answers
    a lookup, which is precisely the ambiguity this module exists to remove.
    """
    if name in _FACTORIES and _FACTORIES[name] is not factory:
        raise ValueError(
            f"knowledge source {name!r} is already registered; "
            "pick another name rather than replacing it"
        )
    _FACTORIES[name] = factory


def available_sources() -> tuple[str, ...]:
    """Every registered source name, sorted."""
    _load_builtin_sources()
    return tuple(sorted(_FACTORIES))


def get_source(name: str | None = None) -> KnowledgeSource:
    """The source named, or the one ``PONDER_SOURCE`` selects.

    An unknown name raises rather than falling back: an instance that silently
    assessed against a different source than the operator asked for would record
    a provenance nobody could trust.
    """
    _load_builtin_sources()
    chosen = (name or os.getenv(SOURCE_ENV) or DEFAULT_SOURCE).strip()
    if chosen not in _FACTORIES:
        raise SourceUnavailable(
            f"unknown knowledge source {chosen!r}; registered: "
            f"{', '.join(sorted(_FACTORIES)) or '(none)'}"
        )
    return _FACTORIES[chosen]()


_BUILTINS_LOADED = False


def _load_builtin_sources() -> None:
    """Import the modules that register the built-in sources, once."""
    global _BUILTINS_LOADED
    if _BUILTINS_LOADED:
        return
    _BUILTINS_LOADED = True
    import importlib
    for module in ("backend.sources.aopwiki.adapter", "backend.sources.fake",
                   "backend.sources.emod_stub"):   # NA-25, the second implementation
        importlib.import_module(module)
