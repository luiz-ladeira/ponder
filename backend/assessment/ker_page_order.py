"""
Ponder's KER report topic order, following the OECD Handbook §3 section sequence.
This is the single source of truth; all renderers import from here.

The order is Ponder's own. It is not a reproduction of any AOP-Wiki page layout,
and a report rendered in this order is a Ponder document, not a wiki page.
"""

# Report order, Handbook §3 section sequence
# Items 1-3 are rendered as special header sections (KER title + upstream/downstream events)
# Items 4-14 are the standard topic results in report order
KER_PAGE_ORDER = [
    "aops_referencing",
    "taxonomic_applicability",
    "sex_applicability",
    "life_stage_applicability",
    "ker_description",
    "evidence_strategy",
    "biological_plausibility",
    "empirical_support",
    "uncertainties_inconsistencies",
    "modulating_factors",
    "quantitative_understanding",
    "response_response_relationship",
    "time_scale",
    "feedback_loops",
    "domain_of_applicability",
]

# Friendly labels for each topic
TOPIC_LABELS = {
    "aops_referencing": "AOPs Referencing Relationship",
    "ker_description": "KER Description",
    "evidence_strategy": "Evidence Collection Strategy",
    "biological_plausibility": "Biological Plausibility",
    "empirical_support": "Empirical Evidence",
    "modulating_factors": "Known Modulating Factors",
    "uncertainties_inconsistencies": "Uncertainties and Inconsistencies",
    "quantitative_understanding": "Quantitative Understanding",
    "response_response_relationship": "Response-response Relationship",
    "time_scale": "Time-scale",
    "feedback_loops": "Known Feedforward/Feedback Loops",
    "taxonomic_applicability": "Taxonomic Applicability",
    "sex_applicability": "Sex Applicability",
    "life_stage_applicability": "Life Stage Applicability",
    "domain_of_applicability": "Domain of Applicability",
}


def event_url(aop_wiki_id: str | None, fallback_id: str = "") -> str:
    """The source's page for one key event. Delegated: NA-19 made the source
    the single owner of its own URLs, and this module keeps the name its
    callers already use."""
    from backend.sources.aopwiki import links
    return links.event_url(aop_wiki_id, fallback_id)


def aop_url(aop_id: str) -> str:
    """The source's page for one AOP. Delegated, as ``event_url`` is."""
    from backend.sources.aopwiki import links
    return links.aop_url(aop_id)
