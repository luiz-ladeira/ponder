"""
NA-10: the key-event evaluation record, and the one save path into it.

The record is deliberately not a bag of strings. A key-event page field carries
three things that have to travel together — the value, who wrote it, and what
it rests on — and separating them is what lets an AI draft be printed as if a
person had written it.

:class:`KeFieldValue` therefore holds the text, the policy that governed the
write, the author, and for a grounded field the sentence-by-sentence span ids.
:func:`write_field` is the only way to set one, and it enforces
:mod:`backend.assessment.ke_topics`'s policy:

* a ``human_only`` field refuses every draft, whoever submits it;
* every sentence of a ``llm_draft_grounded`` field must name at least one
  verified statement id, or the write is refused;
* a ``system`` field refuses a write from a model or a user;
* a field with no policy entry refuses the write and says so.
"""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel, Field

from backend.assessment.ke_topics import (
    FieldPolicy,
    HumanOnlyField,
    UngroundedSentence,
    policy_for,
)

from .evaluation import GroundedStatement, TopicResult
from .xsd_types import KeyEventStructure


class Author(str):
    """Who is writing. Three values, compared as strings."""

    LLM = "llm"
    USER = "user"
    SYSTEM = "system"
    INGESTED = "ingested"


class GroundedSentence(BaseModel):
    """One sentence of a drafted field, with the spans it rests on.

    ``statement_ids`` names :class:`GroundedStatement` rows. The ids are
    checked against the record at write time, so a sentence cannot cite a
    statement the record does not hold.
    """

    text: str
    statement_ids: list[str] = Field(default_factory=list)


class KeFieldValue(BaseModel):
    """One key-event page field, with everything a reader needs to place it."""

    field: str
    text: str = ""
    policy: FieldPolicy
    authored_by: str = ""
    #: ``llm`` | ``user`` | ``system`` | ``ingested``.
    author_kind: str = Author.SYSTEM
    written_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    sentences: list[GroundedSentence] = Field(default_factory=list)
    #: Set when a person signed the field off IN PONDER. Never "reviewed",
    #: never "approved": a Ponder sign-off says nothing about the AOP-KB.
    checked_in_ponder_by: str = ""
    checked_in_ponder_at: datetime | None = None

    def statement_ids(self) -> list[str]:
        out: list[str] = []
        for s in self.sentences:
            out.extend(s.statement_ids)
        return out

    def label(self) -> str:
        if self.policy is FieldPolicy.HUMAN_ONLY:
            return f"written by {self.authored_by or 'an unidentified author'}"
        if self.policy is FieldPolicy.LLM_DRAFT_GROUNDED:
            signed = (f"; checked in Ponder by {self.checked_in_ponder_by}"
                      if self.checked_in_ponder_by else
                      "; AI-drafted, not expert reviewed")
            return (f"drafted from {len(set(self.statement_ids()))} verified "
                    f"span(s){signed}")
        if self.policy is FieldPolicy.STRUCTURED_LOOKUP:
            return "read from the source"
        return "produced by Ponder from admitted material"


class KeEvaluationRecord(BaseModel):
    """A key event completed from full texts (NA-10).

    Mirrors :class:`backend.models.evaluation.EvaluationRecord` deliberately:
    the same ``TopicResult``, the same ``GroundedStatement``, so a KE page
    renders and exports through the helpers the KER page already uses.
    """

    id: str
    ke_id: str
    version: int = 1
    aop_wiki_snapshot_version: str = ""
    structure: KeyEventStructure
    #: The fields of the page, keyed by registry key.
    fields: dict[str, KeFieldValue] = Field(default_factory=dict)
    topic_results: dict[str, TopicResult] = Field(default_factory=dict)
    statements: list[GroundedStatement] = Field(default_factory=list)
    #: Topics that have been attempted, so a partial run can be named rather
    #: than exported (NA-14's 409).
    topics_completed: list[str] = Field(default_factory=list)
    topics_failed: dict[str, str] = Field(default_factory=dict)
    articles_metadata: list[dict] = Field(default_factory=list)
    #: Papers dropped before they could yield a statement, keyed by PMCID, each
    #: ``{reason, detail}``. Same contract as ``EvaluationRecord.paper_exclusions``.
    paper_exclusions: dict[str, dict[str, str]] = Field(default_factory=dict)
    run_fingerprint: object | None = None
    progress_log: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    last_recomputed_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    def verified_statement_ids(self) -> set[str]:
        return {s.id for s in self.statements}

    def is_complete(self) -> tuple[bool, str]:
        """Whether every registry topic was attempted, and why not when not.

        NA-14's acceptance clause needs a NAMED reason, so the reason is built
        here beside the state it describes rather than in the route.
        """
        from backend.assessment.ke_topics import REQUIRED_FOR_EXPORT

        missing = [k for k in REQUIRED_FOR_EXPORT if k not in self.topics_completed]
        if self.topics_failed:
            failed = "; ".join(f"{k}: {v}" for k, v in sorted(self.topics_failed.items()))
            return False, f"these topics failed and were not re-run — {failed}"
        if missing:
            return False, ("these topics were never completed — "
                           + ", ".join(sorted(missing)))
        return True, ""


# ── the save path ─────────────────────────────────────────────────────────────

def write_field(record: KeEvaluationRecord, field: str, text: str, *,
                author_kind: str, authored_by: str = "",
                sentences: list[GroundedSentence] | None = None) -> KeFieldValue:
    """Set one field, or refuse.

    The single entry point NA-10 names. Every refusal is an exception with the
    field and the reason in it, because a silently dropped draft is worse than
    a failed save: the page then shows the old value with a new timestamp.
    """
    policy = policy_for(field)

    if policy is FieldPolicy.HUMAN_ONLY and author_kind != Author.USER:
        raise HumanOnlyField(
            f"{field!r} is human_only: it may be written only by a named person, "
            f"and this write came from {author_kind!r}. Ponder does not draft "
            "evidence calls, regulatory significance, or the validated or "
            "test-guideline status of a method.")
    if policy is FieldPolicy.HUMAN_ONLY and not authored_by:
        raise HumanOnlyField(
            f"{field!r} is human_only and the write names no author. An "
            "unattributable judgement is not a judgement.")
    if policy is FieldPolicy.SYSTEM and author_kind not in (Author.SYSTEM, Author.INGESTED):
        raise HumanOnlyField(
            f"{field!r} is a system field: Ponder assembles it from admitted "
            f"material, and a write from {author_kind!r} is refused.")
    if policy is FieldPolicy.STRUCTURED_LOOKUP and author_kind == Author.LLM:
        raise HumanOnlyField(
            f"{field!r} is a structured lookup: its value exists in a source or "
            "a controlled vocabulary, so a model may not write it.")

    rows = list(sentences or [])
    if policy is FieldPolicy.LLM_DRAFT_GROUNDED:
        rows = rows or _sentences_of(text)
        known = record.verified_statement_ids()
        for row in rows:
            if not row.statement_ids:
                raise UngroundedSentence(
                    f"{field!r}: the sentence {row.text[:60]!r} carries no span "
                    "id. Every sentence of a grounded field names at least one "
                    "verified span.")
            unknown = [i for i in row.statement_ids if i not in known]
            if unknown:
                raise UngroundedSentence(
                    f"{field!r}: the sentence {row.text[:60]!r} cites "
                    f"{unknown} which this record does not hold. A span id that "
                    "resolves to nothing is not grounding.")
        text = text or " ".join(r.text for r in rows)

    value = KeFieldValue(
        field=field, text=text, policy=policy, authored_by=authored_by,
        author_kind=author_kind, sentences=rows)
    record.fields[field] = value
    record.last_recomputed_at = datetime.now(UTC)
    return value


def _sentences_of(text: str) -> list[GroundedSentence]:
    """Cut *text* with the pinned segmenter, so the sentence count is the
    same one every other surface uses."""
    from backend.assessment.span_canonical import sentence_bounds

    body = (text or "").strip()
    if not body:
        return []
    return [GroundedSentence(text=body[a:b].strip())
            for a, b in sentence_bounds(body) if body[a:b].strip()]


def sign_off(record: KeEvaluationRecord, field: str, user: str) -> KeFieldValue:
    """Record that a person checked the field IN PONDER.

    Never "reviewed", "approved" or "validated": those words name the AOP-KB
    process, and this is local quality control (NH-22).
    """
    value = record.fields[field]
    value.checked_in_ponder_by = user
    value.checked_in_ponder_at = datetime.now(UTC)
    return value


__all__ = [
    "Author", "GroundedSentence", "KeEvaluationRecord", "KeFieldValue",
    "sign_off", "write_field",
]
