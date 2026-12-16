"""Pydantic models that mirror the AOP-Wiki XSD types exactly."""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field

from backend.sources.source_ref import SourceRef


class ConfidenceLevel(str, Enum):
    """XSD confidence-level-type — use these exact strings in XML export."""
    HIGH = "High"
    MODERATE = "Moderate"
    LOW = "Low"
    NOT_SPECIFIED = "Not Specified"


class BiologicalOrganizationLevel(str, Enum):
    MOLECULAR = "Molecular"
    ORGANELLE = "Organelle"
    CELLULAR = "Cellular"
    TISSUE = "Tissue"
    ORGAN = "Organ"
    ORGAN_SYSTEM = "Organ System"
    INDIVIDUAL = "Individual"
    POPULATION = "Population"
    SPECIES = "Species"
    COMMUNITIES = "Communities"
    ECOSYSTEM = "Ecosystem"
    BIOSPHERE = "Biosphere"


class KERDetailLevel(str, Enum):
    HYPOTHETICAL = "Hypothetical"
    ONE_TO_ONE = "One to One"
    PROPORTIONAL = "Proportional"
    THRESHOLD = "Threshold"
    RESPONSE_RESPONSE = "Response-Response"


class EvidenceRef(BaseModel):
    """XSD evidence-type."""
    evidence: ConfidenceLevel
    uri: list[str] = Field(default_factory=list)


class BiologicalTermRef(BaseModel):
    """XSD biological-term-type."""
    source_id: str | None = None
    source: str | None = None
    name: str
    synonym: str | None = None


class QARecord(BaseModel):
    """XSD qa-type."""
    contributors: list[str] = Field(default_factory=list)
    reviewers: list[str] = Field(default_factory=list)
    seals_of_approval: list[str] = Field(default_factory=list)
    last_modified: datetime


class SexApplicability(EvidenceRef):
    sex: str


# AOP-Wiki / Handbook sex applicability is a CLOSED controlled vocabulary — the XSD
# <sex> element only accepts these exact strings. Sex applicability is a plain sex
# term (never species-qualified); the Handbook §3D descriptors judge the confidence,
# not the term.
XSD_SEX_VALUES: tuple[str, ...] = (
    "Male", "Female", "Mixed", "Asexual", "Third Gender", "Hermaphrodite", "Unspecific",
)

# Case / free-text variants the LLM may emit, mapped onto the controlled vocabulary.
# "Mixed" is the AOP-Wiki term for a study reporting both sexes together; "Unspecific"
# is the catch-all when sex is not reported.
_SEX_SYNONYMS: dict[str, str] = {
    "male": "Male", "males": "Male", "m": "Male",
    "female": "Female", "females": "Female", "f": "Female",
    "mixed": "Mixed", "mixed sex": "Mixed", "mixed-sex": "Mixed",
    "both": "Mixed", "both sexes": "Mixed", "combined": "Mixed",
    "male and female": "Mixed", "males and females": "Mixed",
    "male/female": "Mixed", "m/f": "Mixed",
    "asexual": "Asexual",
    "third gender": "Third Gender",
    "hermaphrodite": "Hermaphrodite", "hermaphroditic": "Hermaphrodite",
    "unspecific": "Unspecific", "unspecified": "Unspecific",
    "not specified": "Unspecific", "not reported": "Unspecific",
    "n/a": "Unspecific", "na": "Unspecific", "none": "Unspecific",
}


def canonical_sex(term: str | None) -> str | None:
    """Map a sex applicability term onto the AOP-Wiki XSD controlled vocabulary.

    Returns the canonical enum string (exact-match first, then a case/variant
    lookup), or ``None`` when the term cannot be mapped — callers log the
    unmappable term rather than silently dropping it (audit finding F3).
    """
    t = (term or "").strip()
    if not t:
        return None
    if t in XSD_SEX_VALUES:
        return t
    return _SEX_SYNONYMS.get(t.lower())


class LifeStageApplicability(EvidenceRef):
    life_stage: str


class TaxonomyApplicability(EvidenceRef):
    taxonomy_id: str
    # Resolved from the snapshot's <taxonomy> vocabulary (id → name/source-id).
    # Optional: legacy rows and feeds that cannot resolve the GUID leave these None.
    taxonomy_name: str | None = None
    taxonomy_source_id: str | None = None
    taxonomy_source: str | None = None


class ApplicabilityRecord(BaseModel):
    """XSD applicability-type."""
    sex: list[SexApplicability] = Field(default_factory=list)
    life_stage: list[LifeStageApplicability] = Field(default_factory=list)
    taxonomy: list[TaxonomyApplicability] = Field(default_factory=list)
    biological_compartment: list[str] = Field(default_factory=list)
    time_to_manifestation: list[str] = Field(default_factory=list)
    generation: list[str] = Field(default_factory=list)


class WeightOfEvidence(BaseModel):
    """XSD weight-of-evidence block inside key-event-relationship."""
    value: str
    biological_plausibility: str | None = None
    emperical_support_linkage: str | None = None   # keep schema's spelling exactly
    uncertainties_or_inconsistencies: str | None = None


class QuantitativeUnderstanding(BaseModel):
    description: str
    support_evidence: str | None = None
    response_response_relationship: str | None = None
    time_scale: str | None = None
    feedforward_feedback_loops: str | None = None


class KeyEventStructure(BaseModel):
    """AOP-Wiki key-event — structural data only, no causality."""
    id: str
    aop_wiki_id: str | None = None  # human-readable numeric ID (e.g. "123")
    title: str
    short_name: str
    biological_organization_level: BiologicalOrganizationLevel | None = None
    description: str
    measurement_methodology: str | None = None
    evidence_supporting_taxonomic_applicability: str | None = None
    organ_term: BiologicalTermRef | None = None
    cell_term: BiologicalTermRef | None = None
    applicability: ApplicabilityRecord | None = None
    #: The four key-event children the parser used to read past (NA-08), read
    #: from the snapshot and shown as AOP-Wiki's own words, never assessed.
    #: Components are ``{"object", "process", "action"}`` term names; stressors
    #: are ``{"id", "name"}``.
    components: list[dict[str, str]] = Field(default_factory=list)
    stressors: list[dict[str, str]] = Field(default_factory=list)
    references: str | None = None
    associated_tests: str | None = None
    source: str | None = None
    source_internal_id: str | None = None
    uri: str | None = None
    creation_timestamp: datetime | None = None
    last_modification_timestamp: datetime | None = None
    #: Where this structure was read from, with the release, checksum,
    #: retrieval time and platform version that read it (NA-20). ``None`` on a
    #: record stored before provenance was captured; renderers show the
    #: "snapshot checksum not recorded" sentence for those.
    source_ref: SourceRef | None = None
    aop_wiki_snapshot_version: str = ""
    # Where this key event came from: "aop-wiki" when it was resolved from the
    # wiki, "custom" when a user entered it because the wiki has no such event.
    # A custom event is a deliberate exception, so it carries the reason it was
    # entered instead of adopting a wiki event, and its relationship cannot be
    # compared against an authored page.
    origin: str = "aop-wiki"
    custom_justification: str | None = None


class KERStructure(BaseModel):
    """AOP-Wiki key-event-relationship — structural data only, no causality."""
    id: str
    aop_wiki_id: str | None = None  # human-readable numeric ID (e.g. "3356")
    upstream_ke_id: str
    downstream_ke_id: str
    detail_level: KERDetailLevel = KERDetailLevel.HYPOTHETICAL
    description: str | None = None
    evidence_collection_strategy: str | None = None
    weight_of_evidence: WeightOfEvidence | None = None
    quantitative_understanding: QuantitativeUnderstanding | None = None
    applicability: ApplicabilityRecord | None = None
    evidence_supporting_taxonomic_applicability: str | None = None
    references: str | None = None
    source: str | None = None
    source_internal_id: str | None = None
    uri: str | None = None
    creation_timestamp: datetime | None = None
    last_modification_timestamp: datetime | None = None
    #: Where this structure was read from, with the release, checksum,
    #: retrieval time and platform version that read it (NA-20). ``None`` on a
    #: record stored before provenance was captured; renderers show the
    #: "snapshot checksum not recorded" sentence for those.
    source_ref: SourceRef | None = None
    aop_wiki_snapshot_version: str = ""
