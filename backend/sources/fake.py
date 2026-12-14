"""
NA-19: an in-memory knowledge source, so the assessment path runs offline.

``PONDER_SOURCE=fake`` drives a KER assessment with no network, no snapshot file
and no AOP-Wiki. It exists for exactly one reason: until a source is an object,
"can Ponder assess a relationship without the wiki" cannot be asked, and the
answer was known only by reading the imports.

The entities below are deliberately not real AOP-Wiki entries. A fixture that
reproduced a real key event would make a failure ambiguous: a reader could not
tell a defect in Ponder from a change in the wiki.
"""

from __future__ import annotations

from datetime import datetime, timezone

from backend.sources.base import (
    EntityNotFound,
    SourceAop,
    SourceIdentity,
    SourceKeyEvent,
    SourceRelationship,
    register_source,
)
from backend.vocab.generated.enums import BiologicalOrganizationLevel

#: A two-event, one-relationship fixture. Ids are outside the wiki's range and
#: are tagged, so one appearing in a stored record is immediately recognisable.
FIXTURE_KES: dict[str, SourceKeyEvent] = {
    "F-KE-1": SourceKeyEvent(
        id="F-KE-1",
        title="Fixture upstream event, increased",
        short_name="Fixture upstream",
        description="An upstream key event that exists only in this fixture.",
        biological_level=BiologicalOrganizationLevel.MOLECULAR.value,
        measurement_methodology="Fixture assay, described for the EMOD mapping test.",
    ),
    "F-KE-2": SourceKeyEvent(
        id="F-KE-2",
        title="Fixture downstream event, decreased",
        short_name="Fixture downstream",
        description="A downstream key event that exists only in this fixture.",
        biological_level=BiologicalOrganizationLevel.CELLULAR.value,
        measurement_methodology="Fixture assay, second step.",
    ),
}

FIXTURE_KERS: dict[str, SourceRelationship] = {
    "F-KER-1": SourceRelationship(
        id="F-KER-1",
        upstream_id="F-KE-1",
        downstream_id="F-KE-2",
        title="Fixture upstream event leads to fixture downstream event",
        description="A relationship that exists only in this fixture.",
        mechanism="Stated for the test, not claimed of any real biology.",
        adjacency="adjacent",
    ),
}

FIXTURE_AOPS: dict[str, SourceAop] = {
    "F-AOP-1": SourceAop(
        id="F-AOP-1",
        title="Fixture pathway",
        short_name="Fixture pathway",
        key_event_ids=("F-KE-1", "F-KE-2"),
        relationship_ids=("F-KER-1",),
    ),
}


class FakeSource:
    """Three dictionaries behind the :class:`KnowledgeSource` contract."""

    name = "fake"

    def source_identity(self) -> SourceIdentity:
        return SourceIdentity(
            name=self.name,
            release="fixture-1",
            content_sha256="",
            retrieved_at=datetime.now(timezone.utc).isoformat(),
            licence="not applicable, fixture data",
            base_url="",
        )

    def get_key_event(self, ke_id: str) -> SourceKeyEvent:
        try:
            return FIXTURE_KES[str(ke_id)]
        except KeyError:
            raise EntityNotFound(f"fixture source has no key event {ke_id!r}") from None

    def get_relationship(self, ker_id: str) -> SourceRelationship:
        try:
            return FIXTURE_KERS[str(ker_id)]
        except KeyError:
            raise EntityNotFound(
                f"fixture source has no relationship {ker_id!r}") from None

    def get_aop(self, aop_id: str) -> SourceAop:
        try:
            return FIXTURE_AOPS[str(aop_id)]
        except KeyError:
            raise EntityNotFound(f"fixture source has no AOP {aop_id!r}") from None


register_source("fake", FakeSource)
