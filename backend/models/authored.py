"""What a user-authored key event or relationship is, as a payload (NA-06).

The stored payload is the AOP-Wiki structure plus the two things an authored
entity carries that an ingested one does not: its event components, which are
validated against a pinned vocabulary (NH-12), and its modularity flags, which
the author answers before the record can be signed off in Ponder (NH-04).

The structure itself is :class:`KeyEventStructure` / :class:`KERStructure`,
reused unchanged. An authored event that used a model of its own would export
through a second path, and the second path is where the fields quietly differ.
``source`` is ``\"Other\"`` and ``origin`` is ``\"custom\"``, which is what
NH-11 sets on a fork, so a forked entity and a from-scratch one are the same
kind of thing from here on.
"""
from __future__ import annotations

from pydantic import BaseModel, Field

from backend.assessment.modularity_lint import (
    LintReport,
    flags_from_payload,
    lint_key_event,
    lint_relationship,
)

from .ke_components import ComponentVocabulary, validate_components
from .xsd_types import BiologicalOrganizationLevel, KERDetailLevel, KERStructure, KeyEventStructure

#: The XSD ``source`` value for anything AOP-Wiki did not publish. The same
#: string NH-11's fork writes, deliberately.
AUTHORED_SOURCE = "Other"

#: AOP-Wiki's own limit on a key event short name. Checked here as well as in
#: the structural validation, because a short name is rejected at save time and
#: an AOP is validated later.
SHORT_NAME_LIMIT = 80


class AuthoredKeIn(BaseModel):
    """What the editor sends for a key event."""
    title: str
    short_name: str | None = None
    description: str = ""
    biological_organization_level: str | None = None
    measurement_methodology: str | None = None
    #: Raw component dictionaries; each is resolved against the pinned
    #: vocabulary and refused if it cannot be (NH-12).
    components: list[dict] = Field(default_factory=list)
    custom_justification: str = ""
    #: ``rule -> the author's answer`` for a modularity flag (NH-04).
    flag_resolutions: dict[str, str] = Field(default_factory=dict)


class AuthoredKerIn(BaseModel):
    """What the editor sends for a relationship."""
    title: str = ""
    upstream_ke_id: str
    downstream_ke_id: str
    description: str = ""
    detail_level: str | None = None
    custom_justification: str = ""
    flag_resolutions: dict[str, str] = Field(default_factory=dict)
    #: Titles of the AOP's other key events, when the editor knows them, so the
    #: lint can see a reference to an event outside this pair.
    upstream_title: str = ""
    downstream_title: str = ""
    other_event_titles: list[str] = Field(default_factory=list)


def _apply_resolutions(report: LintReport, answers: dict[str, str]) -> LintReport:
    """Carry the author's answers onto the freshly computed flags.

    Recomputed on every save rather than stored and trusted: an edit that
    removes the offending sentence should clear the flag, and an edit that
    introduces a new one should raise it even though the author answered a
    different flag earlier.
    """
    if not answers:
        return report
    resolved = []
    for flag in report.flags:
        answer = (answers.get(flag.rule.value) or "").strip()
        resolved.append(flag if not answer else type(flag)(
            rule=flag.rule, quote=flag.quote, message=flag.message,
            resolution=answer))
    report.flags = resolved
    return report


def build_ke_payload(entity_id: str, body: AuthoredKeIn, *,
                     vocabulary: ComponentVocabulary,
                     authored_by: str = "",
                     derived_from: str | None = None) -> dict:
    """The stored payload for an authored key event, or a ValueError.

    Everything that can be refused is refused here, in the save path, which is
    the only place every writer passes through: a validation that lives in the
    editor is a validation the API does not have.
    """
    title = (body.title or "").strip()
    if not title:
        raise ValueError("A key event needs a title.")
    short_name = (body.short_name or title)[:SHORT_NAME_LIMIT].strip()
    level = None
    if body.biological_organization_level:
        try:
            level = BiologicalOrganizationLevel(body.biological_organization_level)
        except ValueError as exc:
            raise ValueError(
                f"\u201c{body.biological_organization_level}\u201d is not an "
                f"AOP-Wiki level of biological organisation.") from exc
    components = validate_components(body.components, vocabulary)
    structure = KeyEventStructure(
        id=entity_id,
        aop_wiki_id=None,
        title=title,
        short_name=short_name,
        biological_organization_level=level,
        description=body.description or "",
        measurement_methodology=body.measurement_methodology,
        source=AUTHORED_SOURCE,
        source_internal_id=entity_id,
        origin="custom",
        custom_justification=body.custom_justification or None,
    )
    report = _apply_resolutions(
        lint_key_event(body.description or "", title=title,
                       subject_id=entity_id),
        body.flag_resolutions)
    return {
        "kind": "ke",
        "structure": structure.model_dump(mode="json"),
        "event_components": [c.model_dump(mode="json") for c in components],
        "modularity": report.as_dict(),
        "authored_by": authored_by,
        "derived_from": derived_from or "",
    }


def build_ker_payload(entity_id: str, body: AuthoredKerIn, *,
                      authored_by: str = "",
                      derived_from: str | None = None) -> dict:
    """The stored payload for an authored relationship, or a ValueError."""
    if not (body.upstream_ke_id or "").strip() or \
            not (body.downstream_ke_id or "").strip():
        raise ValueError("A relationship needs an upstream and a downstream "
                         "key event.")
    if body.upstream_ke_id.strip() == body.downstream_ke_id.strip():
        raise ValueError("A relationship cannot have the same key event at "
                         "both ends.")
    detail = KERDetailLevel.HYPOTHETICAL
    if body.detail_level:
        try:
            detail = KERDetailLevel(body.detail_level)
        except ValueError as exc:
            raise ValueError(
                f"\u201c{body.detail_level}\u201d is not an AOP-Wiki KER detail "
                f"level.") from exc
    structure = KERStructure(
        id=entity_id,
        aop_wiki_id=None,
        upstream_ke_id=body.upstream_ke_id.strip(),
        downstream_ke_id=body.downstream_ke_id.strip(),
        detail_level=detail,
        description=body.description or "",
        source=AUTHORED_SOURCE,
        source_internal_id=entity_id,
    )
    report = _apply_resolutions(
        lint_relationship(body.description or "",
                          upstream_title=body.upstream_title,
                          downstream_title=body.downstream_title,
                          other_event_titles=body.other_event_titles,
                          subject_id=entity_id),
        body.flag_resolutions)
    return {
        "kind": "ker",
        "structure": structure.model_dump(mode="json"),
        "title": (body.title or "").strip(),
        "custom_justification": body.custom_justification or "",
        "modularity": report.as_dict(),
        "authored_by": authored_by,
        "derived_from": derived_from or "",
    }


def report_from_payload(payload: dict) -> LintReport:
    """The stored modularity report, with its answers, as an object again."""
    stored = (payload or {}).get("modularity") or {}
    report = LintReport(subject=stored.get("subject", "ke"),
                        subject_id=stored.get("subject_id", ""))
    report.flags = flags_from_payload(stored.get("flags"))
    return report


__all__ = ["AUTHORED_SOURCE", "AuthoredKeIn", "AuthoredKerIn",
           "SHORT_NAME_LIMIT", "build_ke_payload", "build_ker_payload",
           "report_from_payload"]
