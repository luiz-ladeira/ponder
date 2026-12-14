"""
NA-25: a stub EMOD-shaped knowledge source, so the contract can be tested twice.

OD-12 answered B and ruled federation out, so this is not a step towards
federating with an AOP-KB 3.0 instance. What survives of 7H, and what this
module is for, is **adapter hygiene**: the ``KnowledgeSource`` protocol is
only a contract if more than one thing satisfies it, and the AOP-Wiki adapter
is the only implementation that reads a real source. A second implementation,
shaped like the data model the Core is moving to, is what turns the protocol
from a description of one adapter into a contract.

The fixture is EMOD-shaped: its records carry EMOD's own class names (``Aop``,
``Event``, ``KeRelationship``, ``Assay``, ``Observation``) and EMOD's own
attribute names, read from the published LinkML schema. Mapping them onto
Ponder's neutral records is the work an adapter does, and doing it here, in a
stub, shows where a real 3.0 adapter would have to make choices:

* EMOD's ``Event`` has a ``key_event_type`` (MolecularInitiatingEvent, KeyEvent,
  AdverseOutcome); Ponder's ``SourceKeyEvent`` has no such field, and the value
  is carried in ``raw`` rather than dropped.
* EMOD's ``KeRelationship`` says ``directness`` where the wiki says adjacency.
* EMOD attaches ``Assay`` rows to an event; the wiki carries one
  ``measurement-methodology`` string. The stub renders the assays into that
  field AND keeps them in ``raw``, because the catalogue (7F) wants the
  structure and the assessment path wants the text.

This source is offline by construction: it reads one JSON file and opens no
socket.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from backend.sources.base import (
    EntityNotFound,
    SourceAop,
    SourceIdentity,
    SourceKeyEvent,
    SourceRelationship,
    register_source,
)

FIXTURE = (Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "emod"
           / "emod3_source.json")

#: What this stub claims to be. "stub" is in the name on purpose: a record
#: stored from it must never read as having come from a real 3.0 service.
SOURCE_NAME = "emod3-stub"


class EmodStubSource:
    """A ``KnowledgeSource`` over an EMOD-shaped JSON fixture."""

    name = SOURCE_NAME

    def __init__(self, path: Path | None = None) -> None:
        self._path = Path(path or FIXTURE)
        self._raw = self._path.read_bytes()
        self._data = json.loads(self._raw.decode("utf-8"))
        self._by_id = {
            klass: {str(row["id"]): row for row in self._data.get(klass, [])}
            for klass in ("Aop", "Event", "KeRelationship", "Assay", "Observation",
                          "TestGuideline", "Citation")
        }

    # ── identity ────────────────────────────────────────────────────────────
    def source_identity(self) -> SourceIdentity:
        return SourceIdentity(
            name="EMOD 3.0 stub (fixture)",
            release="fixture",
            content_sha256=hashlib.sha256(self._raw).hexdigest(),
            retrieved_at="",
            licence="Fixture data, invented for the contract test",
            base_url="",
        )

    # ── lookups ─────────────────────────────────────────────────────────────
    def get_key_event(self, ke_id: str) -> SourceKeyEvent:
        row = self._by_id["Event"].get(str(ke_id))
        if row is None:
            raise EntityNotFound(f"no EMOD Event {ke_id!r} in the fixture")
        assays = [self._by_id["Assay"][str(i)] for i in row.get("assays", [])
                  if str(i) in self._by_id["Assay"]]
        return SourceKeyEvent(
            id=str(row["id"]),
            title=row.get("title", ""),
            short_name=row.get("short_name", ""),
            description=row.get("description", ""),
            biological_level=row.get("level_of_biological_organization", ""),
            measurement_methodology=self._methodology(assays),
            components=tuple(
                {"action": component.get("biological_action", ""),
                 "object": component.get("biological_object", ""),
                 "process": component.get("biological_process", "")}
                for component in row.get("event_components", [])),
            references=tuple(str(c) for c in row.get("citations", [])),
            associated_tests=tuple(assay.get("title", "") for assay in assays),
            url="",
            raw={"emod_class": "Event", "key_event_type": row.get("key_event_type", ""),
                 "assays": assays},
        )

    @staticmethod
    def _methodology(assays: list[dict]) -> str:
        """EMOD's structured assays, rendered as the one string the wiki carries."""
        parts = []
        for assay in assays:
            technology = assay.get("detection_technology", "")
            parts.append(
                f"{assay.get('title', '')}: {assay.get('description', '')}"
                + (f" Detection: {technology}." if technology else ""))
        return " ".join(part.strip() for part in parts).strip()

    def get_relationship(self, ker_id: str) -> SourceRelationship:
        row = self._by_id["KeRelationship"].get(str(ker_id))
        if row is None:
            raise EntityNotFound(f"no EMOD KeRelationship {ker_id!r} in the fixture")
        return SourceRelationship(
            id=str(row["id"]),
            upstream_id=str(row.get("upstream_event", "")),
            downstream_id=str(row.get("downstream_event", "")),
            title=row.get("title", ""),
            description=row.get("description", ""),
            mechanism=row.get("description", ""),
            # EMOD says "directness" where the wiki says adjacency; the values
            # coincide, and the rename is the adapter's job.
            adjacency=row.get("directness", ""),
            url="",
            raw={"emod_class": "KeRelationship"},
        )

    def get_aop(self, aop_id: str) -> SourceAop:
        row = self._by_id["Aop"].get(str(aop_id))
        if row is None:
            raise EntityNotFound(f"no EMOD Aop {aop_id!r} in the fixture")
        return SourceAop(
            id=str(row["id"]),
            title=row.get("title", ""),
            short_name=row.get("short_name", ""),
            key_event_ids=tuple(str(i) for i in row.get("events", [])),
            relationship_ids=tuple(str(i) for i in row.get("ke_relationships", [])),
            url="",
            raw={"emod_class": "Aop"},
        )

    # ── what a 3.0 source adds, and the protocol does not yet carry ─────────
    def assays_for_event(self, ke_id: str) -> list[dict]:
        """EMOD Assay rows for one event.

        Not part of ``KnowledgeSource``: the protocol has three lookups, and
        adding a fourth for one source would make every other source implement
        a method it cannot answer. Whether the protocol should grow an optional
        capability for this is OD7H-01.
        """
        event = self._by_id["Event"].get(str(ke_id))
        if event is None:
            raise EntityNotFound(f"no EMOD Event {ke_id!r} in the fixture")
        return [self._by_id["Assay"][str(i)] for i in event.get("assays", [])
                if str(i) in self._by_id["Assay"]]


register_source(SOURCE_NAME, EmodStubSource)
