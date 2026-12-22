"""
AOP-level topic registry (roadmap item A-03, as corrected).

The KER registry in :mod:`backend.assessment.topics` covers the AOP-Wiki KER
page. This one covers the AOP page, and it is deliberately shaped by two
Handbook facts rather than by symmetry with the KER side:

1. **Exactly one AOP topic is rated.** Handbook §4B places the essentiality
   confidence call at AOP level, and it is the only confidence call §4 defines.
   Everything else in §4 is narrative.

2. **``aop_weight_of_evidence`` is SYNTHESIS and UNRATED.** §4C asks for a
   holistic narrative keyed to ``overall-assessment/weight-of-evidence-summary``;
   §4's stated purpose is "not to reproduce or reiterate" the component
   assessments. A rolled-up AOP-level High/Moderate/Low would be exactly the
   discredited KER-level roll-up repeated one layer up, which is the specific
   error this registry exists to prevent.

Every key below either names a §4 subsection or is explicitly flagged
``non_handbook`` (the two structural topics, which carry structural fields read
from the pinned AOP-Wiki snapshot rather than Handbook content). ``xsd_target`` names the
``aop/overall-assessment`` child the topic produces, so a test can assert that
every prose child of that element has a producing topic.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class AopTopicKind(str, Enum):
    STRUCTURAL = "structural"   # structural fields from the snapshot, no model call
    PROSE = "prose"             # reasoned narrative over the child KER records
    SYNTHESIS = "synthesis"     # integrates several topics or every KER
    RATED = "rated"             # produces a ConfidenceLevel


@dataclass(frozen=True)
class AopTopic:
    key: str
    label: str
    handbook_section: str       # "4A" … "4F", or "" for a non-Handbook topic
    kind: AopTopicKind
    rated: bool
    prompt_id: str              # "" for a deterministic (structural) topic
    #: The ``aop/overall-assessment`` child this topic fills, or "" when the
    #: topic lands somewhere else in the AOP XML.
    xsd_target: str = ""
    #: True when the topic carries structural snapshot fields rather than a
    #: Handbook section. Flagged rather than silently filed under a section.
    non_handbook: bool = False
    notes: str = ""
    #: Where a client shows this topic, so nothing renders twice: "overview",
    #: "assessment" (Overall assessment page), "page" (AOP page) or "xml"
    #: (written to the exported XML only, shown nowhere).
    placement: str = ""


#: The ``aop/overall-assessment`` children that carry PROSE, from
#: ``reference/aop-wiki.xsd``. ``uri`` is excluded deliberately: it is an unbounded
#: list of links, not a narrative, so no topic produces it.
OVERALL_ASSESSMENT_PROSE_CHILDREN: tuple[str, ...] = (
    "description",
    "applicability",
    "key-event-essentiality-summary",
    "weight-of-evidence-summary",
    "known-modulating-factors",
    "quantitative-considerations",
)


_AOP_TOPICS: tuple[AopTopic, ...] = (
    AopTopic(
        key="aop_overview",
        label="AOP Overview",
        handbook_section="",
        kind=AopTopicKind.STRUCTURAL,
        rated=False,
        prompt_id="",
        non_handbook=True,
        notes=("Structural fields from the snapshot: title, status, the MIE/KE/AO list with "
               "each event's biological level and where that level came from, and "
               "the ordered relationships with their adjacency. No model call."),
        placement="overview",
    ),
    AopTopic(
        key="aop_overall_description",
        label="Overall Assessment of the AOP",
        handbook_section="4",
        kind=AopTopicKind.SYNTHESIS,
        rated=False,
        prompt_id="aop_overall_description",
        xsd_target="description",
        notes=("§4's overall description. Integrates the child KER assessments "
               "into one account of the pathway; it does not reproduce them."),
        placement="xml",
    ),
    AopTopic(
        key="aop_domain_of_applicability",
        label="Domain of Applicability",
        handbook_section="4A",
        kind=AopTopicKind.SYNTHESIS,
        rated=False,
        prompt_id="aop_domain_of_applicability",
        xsd_target="applicability",
        notes=("The taxonomic, sex and life-stage domain the WHOLE pathway is "
               "supported in — which is narrower than any one KER's domain "
               "wherever the KERs disagree."),
        placement="assessment",
    ),
    AopTopic(
        key="key_event_essentiality",
        label="Essentiality of the Key Events",
        handbook_section="4B",
        kind=AopTopicKind.RATED,
        rated=True,
        prompt_id="aop_essentiality",
        xsd_target="key-event-essentiality-summary",
        notes=("The ONLY rated AOP topic. One ConfidenceLevel for the entire AOP "
               "(§4B; Annex 1 fn 5: 'only one rationale is required'), over the "
               "per-KE manipulation evidence, which carries no rating of its own."),
        placement="assessment",
    ),
    AopTopic(
        key="aop_weight_of_evidence",
        label="Weight of Evidence Summary",
        handbook_section="4C",
        kind=AopTopicKind.SYNTHESIS,
        rated=False,
        prompt_id="aop_weight_of_evidence",
        xsd_target="weight-of-evidence-summary",
        notes=("UNRATED by design. §4C is a holistic narrative; the Handbook "
               "keeps the confidence calls separate and integrates them only "
               "through prose. No aggregate High/Moderate/Low is produced."),
        placement="assessment",
    ),
    AopTopic(
        key="aop_known_modulating_factors",
        label="Known Modulating Factors",
        handbook_section="4D",
        kind=AopTopicKind.PROSE,
        rated=False,
        prompt_id="aop_known_modulating_factors",
        xsd_target="known-modulating-factors",
        placement="assessment",
    ),
    AopTopic(
        key="aop_quantitative_considerations",
        label="Quantitative Considerations",
        handbook_section="4E",
        kind=AopTopicKind.SYNTHESIS,
        rated=False,
        prompt_id="aop_quantitative_considerations",
        xsd_target="quantitative-considerations",
        notes=("What can and cannot be predicted quantitatively along the "
               "pathway, from the KERs' own quantitative-understanding results."),
        placement="assessment",
    ),
    AopTopic(
        key="potential_applications",
        label="Potential Applications",
        handbook_section="4F",
        kind=AopTopicKind.PROSE,
        rated=False,
        prompt_id="aop_potential_applications",
        # Not an overall-assessment child: the XSD puts <potential-applications>
        # directly under <aop>, after <overall-assessment>.
        xsd_target="",
        placement="page",
    ),
    AopTopic(
        key="aop_stressors",
        label="Prototypical Stressors",
        handbook_section="",
        kind=AopTopicKind.STRUCTURAL,
        rated=False,
        prompt_id="",
        non_handbook=True,
        notes="Structural field from the snapshot: the declared prototypical stressors.",
        placement="page",
    ),
)


AOP_TOPIC_REGISTRY: dict[str, AopTopic] = {t.key: t for t in _AOP_TOPICS}
AOP_TOPIC_ORDER: tuple[str, ...] = tuple(t.key for t in _AOP_TOPICS)
ALL_AOP_TOPIC_KEYS: list[str] = list(AOP_TOPIC_ORDER)


def get_aop_topic(key: str) -> AopTopic | None:
    return AOP_TOPIC_REGISTRY.get(key)


def rated_aop_topic_keys() -> list[str]:
    """The rated AOP topics. There is exactly one, and that is the point."""
    return [t.key for t in _AOP_TOPICS if t.rated]


def topics_for_xsd_child(child: str) -> list[str]:
    """Topic keys producing one ``overall-assessment`` child."""
    return [t.key for t in _AOP_TOPICS if t.xsd_target == child]


def aop_registry_payload() -> list[dict]:
    """JSON-serialisable registry for the API and the AOP workspace UI."""
    return [
        {
            "key": t.key,
            "label": t.label,
            "handbook_section": t.handbook_section,
            "kind": t.kind.value.upper(),
            "rated": t.rated,
            "non_handbook": t.non_handbook,
            "xsd_target": t.xsd_target,
            "prompt_id": t.prompt_id,
            "notes": t.notes,
            "placement": t.placement,
        }
        for t in _AOP_TOPICS
    ]
