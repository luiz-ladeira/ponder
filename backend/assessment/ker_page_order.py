"""
Canonical KER-page topic order aligned to AOP-Wiki layout (OECD Handbook §3).
This is the single source of truth; all renderers import from here.
"""

# Canonical order: matches AOP-Wiki KER page layout
# Items 1-3 are rendered as special header sections (KER title + upstream/downstream events)
# Items 4-14 are the standard topic results in KER-page order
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
    """Build https://aopwiki.org/events/{id} URL from AOP-Wiki event ID."""
    id_val = aop_wiki_id or fallback_id
    if not id_val:
        return ""
    return f"https://aopwiki.org/events/{id_val}"


def aop_url(aop_id: str) -> str:
    """Build https://aopwiki.org/aops/{id} URL from AOP ID."""
    return f"https://aopwiki.org/aops/{aop_id}"
