"""
NA-10: the key-event topic registry and the field policy that governs it.

The KER registry in :mod:`backend.assessment.topics` covers the AOP-Wiki KER
page and the AOP registry in :mod:`backend.assessment.aop_topics` covers the
AOP page. This one covers the Key Event page, and it carries something neither
of the others needs: a **policy per field**.

Why a policy and not a convention. A key event page mixes four different kinds
of claim, and the difference decides who may write the value:

``STRUCTURED_LOOKUP``
    Read from a source or a controlled vocabulary. A model may not write it,
    because a model would be guessing at a value that exists.

``LLM_DRAFT_GROUNDED``
    Drafted from the literature, every sentence carried by a verified verbatim
    span. The draft is a proposal for a person, and a sentence with no span is
    rejected at the save path rather than flagged afterwards.

``HUMAN_ONLY``
    A judgement the Handbook assigns to the author: the evidence calls (§2I),
    the regulatory significance of an adverse outcome (§2J), and — separately
    named because it is the one most often assumed — whether a method is
    validated or has a test guideline. Ponder never generates any of these, and
    the save path refuses a draft for them whoever submits it.

``SYSTEM``
    Produced by Ponder from material already admitted: the reference list (§2K)
    is assembled from admitted spans, never written freely.

The section letters follow the plan's own usage (``PONDER_REVISED_PLAN_2026-12-09``
§7D, NA-10): 2G description, 2H how measured, 2I evidence calls, 2J regulatory
significance, 2K references. They are recorded as text, not parsed.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class FieldPolicy(str, Enum):
    """Who may write a key-event field."""

    LLM_DRAFT_GROUNDED = "llm_draft_grounded"
    STRUCTURED_LOOKUP = "structured_lookup"
    SYSTEM = "system"
    HUMAN_ONLY = "human_only"


class KeTopicKind(str, Enum):
    STRUCTURAL = "structural"   # read from the source, no model call
    PROSE = "prose"             # drafted narrative over admitted spans
    TABLE = "table"             # a table of terms with their evidence
    SYSTEM = "system"           # assembled by Ponder from admitted material


@dataclass(frozen=True)
class KeTopic:
    key: str
    label: str
    handbook_section: str
    kind: KeTopicKind
    policy: FieldPolicy
    #: What the field is, in one line, for the UI and the report.
    note: str = ""
    #: The ``key-event`` XSD child this topic fills, or "" when it does not map
    #: onto one. A test asserts that every mapped name exists in the schema.
    xsd_target: str = ""
    #: Whether an export is refused without it. The description is required by
    #: the XSD and §2H is the section a key event exists to carry; the three
    #: applicability tables are legitimately empty when the literature says
    #: nothing, so an export is not blocked on them.
    required_for_export: bool = False


_KE_TOPICS: tuple[KeTopic, ...] = (
    KeTopic("title", "Key Event Title", "2A", KeTopicKind.STRUCTURAL,
            FieldPolicy.STRUCTURED_LOOKUP,
            "Read from the source. Editing it forks the entity (OD-14).",
            xsd_target="title"),
    KeTopic("short_name", "Short Name", "2B", KeTopicKind.STRUCTURAL,
            FieldPolicy.STRUCTURED_LOOKUP, "", xsd_target="short-name"),
    KeTopic("biological_organization_level", "Level of Biological Organisation",
            "2C", KeTopicKind.STRUCTURAL, FieldPolicy.STRUCTURED_LOOKUP,
            "A member of the XSD enumeration, never free text.",
            xsd_target="biological-organization-level"),
    KeTopic("organ_term", "Organ Term", "2D", KeTopicKind.STRUCTURAL,
            FieldPolicy.STRUCTURED_LOOKUP,
            "UBERON, through the pinned ontology subset (NM-02).",
            xsd_target="organ-term"),
    KeTopic("cell_term", "Cell Term", "2D", KeTopicKind.STRUCTURAL,
            FieldPolicy.STRUCTURED_LOOKUP, "CL, through the pinned subset.",
            xsd_target="cell-term"),
    KeTopic("key_event_components", "Key Event Components", "2E",
            KeTopicKind.STRUCTURAL, FieldPolicy.STRUCTURED_LOOKUP,
            "Object, process and action as term ids (NO-03). Never free text.",
            xsd_target="biological-events"),
    KeTopic("stressors", "Key Event Stressors", "2F", KeTopicKind.STRUCTURAL,
            FieldPolicy.STRUCTURED_LOOKUP,
            "Chemical identity from a deterministic lookup, never from a model.",
            xsd_target="key-event-stressors"),
    KeTopic("description", "Key Event Description", "2G", KeTopicKind.PROSE,
            FieldPolicy.LLM_DRAFT_GROUNDED,
            "Drafted from admitted spans. Every sentence carries a span id.",
            xsd_target="description", required_for_export=True),
    KeTopic("how_it_is_measured", "How It Is Measured or Detected", "2H",
            KeTopicKind.PROSE, FieldPolicy.LLM_DRAFT_GROUNDED,
            "Drafted from admitted spans. The method's regulatory standing is "
            "a separate, human-only field.",
            xsd_target="measurement-methodology", required_for_export=True),
    KeTopic("method_validation_status", "Validated or Test-Guideline Status",
            "2H", KeTopicKind.STRUCTURAL, FieldPolicy.HUMAN_ONLY,
            "Never generated. Whether a method is validated or has an OECD test "
            "guideline is a regulatory fact about the method, not a reading of "
            "a paper."),
    KeTopic("taxonomic_applicability", "Taxonomic Applicability", "2I",
            KeTopicKind.TABLE, FieldPolicy.LLM_DRAFT_GROUNDED,
            "The terms may be drafted; the evidence call beside them may not.",
            xsd_target="applicability"),
    KeTopic("sex_applicability", "Sex Applicability", "2I", KeTopicKind.TABLE,
            FieldPolicy.LLM_DRAFT_GROUNDED, "", xsd_target="applicability"),
    KeTopic("life_stage_applicability", "Life Stage Applicability", "2I",
            KeTopicKind.TABLE, FieldPolicy.LLM_DRAFT_GROUNDED, "",
            xsd_target="applicability"),
    KeTopic("applicability_evidence_call", "Evidence Call on Applicability",
            "2I", KeTopicKind.TABLE, FieldPolicy.HUMAN_ONLY,
            "The High / Moderate / Low beside each applicability term. The "
            "Handbook assigns this call to the author.",
            xsd_target="evidence-supporting-taxonomic-applicability"),
    KeTopic("regulatory_significance", "Regulatory Significance of the AO",
            "2J", KeTopicKind.PROSE, FieldPolicy.HUMAN_ONLY,
            "Human-only. A statement about regulatory use is not a reading of "
            "the literature."),
    KeTopic("references", "References", "2K", KeTopicKind.SYSTEM,
            FieldPolicy.SYSTEM,
            "Assembled from admitted spans only. A citation with no admitted "
            "span never enters the list.",
            xsd_target="references"),
)

KE_TOPIC_REGISTRY: dict[str, KeTopic] = {t.key: t for t in _KE_TOPICS}

#: NA-10's first clause: every field has a policy entry.
FIELD_POLICY: dict[str, FieldPolicy] = {t.key: t.policy for t in _KE_TOPICS}

#: Provenance and identity fields. Ponder writes them; no one else may.
SYSTEM_FIELDS: tuple[str, ...] = (
    "source", "source_internal_id", "uri", "creation_timestamp",
    "last_modification_timestamp", "aop_wiki_snapshot_version", "origin",
)
for _f in SYSTEM_FIELDS:
    FIELD_POLICY.setdefault(_f, FieldPolicy.SYSTEM)


def ke_topic_keys() -> tuple[str, ...]:
    return tuple(t.key for t in _KE_TOPICS)


def policy_for(field: str) -> FieldPolicy:
    """The policy for *field*.

    Raises rather than defaulting: a field with no entry is a field nobody
    decided about, and guessing a policy is how a human-only value gets
    written by a model.
    """
    try:
        return FIELD_POLICY[field]
    except KeyError:
        raise UnknownField(
            f"{field!r} has no entry in FIELD_POLICY. Add one to "
            "backend/assessment/ke_topics.py before writing this field.") from None


#: The fields an export is refused without (NA-14's 409).
REQUIRED_FOR_EXPORT: tuple[str, ...] = tuple(
    t.key for t in _KE_TOPICS if t.required_for_export)


def grounded_fields() -> tuple[str, ...]:
    return tuple(k for k, p in FIELD_POLICY.items()
                 if p is FieldPolicy.LLM_DRAFT_GROUNDED)


def human_only_fields() -> tuple[str, ...]:
    return tuple(k for k, p in FIELD_POLICY.items() if p is FieldPolicy.HUMAN_ONLY)


# ── the refusals ──────────────────────────────────────────────────────────────

class FieldPolicyViolation(RuntimeError):
    """A write the field's policy forbids. Raised at the save path."""


class UnknownField(FieldPolicyViolation):
    """A field with no policy entry."""


class HumanOnlyField(FieldPolicyViolation):
    """A model or the system tried to write a field the author owns."""


class UngroundedSentence(FieldPolicyViolation):
    """A sentence of a grounded field with no verified span behind it."""


class QuoteNotInSource(FieldPolicyViolation):
    """A quote that is not a verbatim substring of the indexed paragraph."""


__all__ = [
    "FIELD_POLICY", "FieldPolicy", "FieldPolicyViolation", "HumanOnlyField",
    "KE_TOPIC_REGISTRY", "KeTopic", "KeTopicKind", "QuoteNotInSource",
    "REQUIRED_FOR_EXPORT",
    "SYSTEM_FIELDS", "UngroundedSentence", "UnknownField", "grounded_fields",
    "human_only_fields", "ke_topic_keys", "policy_for",
]
