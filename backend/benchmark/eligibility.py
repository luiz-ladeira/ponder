"""
Which relationships may enter the AOP-Wiki benchmark.

Roadmap S-02/S-03. The benchmark compares Ponder's rating of a
relationship with the rating AOP-Wiki holds for the same relationship. A
relationship AOP-Wiki does not hold — one a user authored, or one whose endpoint
is a user-defined key event with no AOP-Wiki identifier — has no reference
rating and can never have one, so including it would either silently drop the
unit or, worse, score it against a reference read from a different relationship.
The predicate is therefore mechanical and lives beside the reference reader
rather than in the assessment path.

This module imports models only: no assessment, retrieval or agent module may be
reached from here, in either direction.
"""

from __future__ import annotations

from backend.models.aop import AopEvaluationRecord, AopKerLink, AuthoredOrigin

#: The relationship itself was authored in Ponder, not read from AOP-Wiki.
INELIGIBLE_USER_RELATIONSHIP = (
    "the relationship was authored by a user and is not in AOP-Wiki, so no "
    "AOP-Wiki reference rating exists for it"
)
#: One or both endpoints are user-defined key events with no AOP-Wiki id.
INELIGIBLE_CUSTOM_ENDPOINT = (
    "an endpoint is a user-defined key event with no AOP-Wiki identifier, so the "
    "relationship cannot be matched to an AOP-Wiki relationship"
)
#: The whole AOP was built from scratch.
INELIGIBLE_USER_AOP = (
    "the AOP itself was authored in Ponder and has no AOP-Wiki record, so it "
    "carries no AOP-Wiki overall assessment to compare against"
)

#: Prefix a user-assembled relationship id carries (see ``_custom_ker_id`` in the
#: API). An id of this shape is not an AOP-Wiki relationship number.
CUSTOM_KER_PREFIX = "custom:"


def ker_id_is_benchmark_eligible(ker_id: str) -> bool:
    """A relationship id that AOP-Wiki could hold at all.

    The cheapest of the checks and the only one available where no AOP record is
    at hand (a standalone custom relationship, assessed from the KER page).
    """
    text = str(ker_id or "").strip()
    from backend.store.entity_ids import is_custom_ker_id
    return bool(text) and not is_custom_ker_id(text)


def link_ineligibility_reasons(record: AopEvaluationRecord,
                               link: AopKerLink) -> list[str]:
    """Every reason this relationship is outside the benchmark. Empty if none."""
    reasons: list[str] = []
    if record.origin is AuthoredOrigin.USER:
        reasons.append(INELIGIBLE_USER_AOP)
    if link.origin is AuthoredOrigin.USER or not ker_id_is_benchmark_eligible(link.ker_id):
        reasons.append(INELIGIBLE_USER_RELATIONSHIP)
    for ke in record.link_endpoints(link):
        if ke is not None and (ke.origin is AuthoredOrigin.USER
                               or ke.aopwiki_ke_id is None):
            reasons.append(INELIGIBLE_CUSTOM_ENDPOINT)
            break
    return reasons


def link_is_benchmark_eligible(record: AopEvaluationRecord,
                               link: AopKerLink) -> bool:
    """True only when AOP-Wiki could hold a reference rating for this unit."""
    return not link_ineligibility_reasons(record, link)


def benchmark_eligibility_report(record: AopEvaluationRecord) -> dict:
    """Per-relationship eligibility, as the panel and the report render it."""
    rows = []
    for link in record.ker_links:
        reasons = link_ineligibility_reasons(record, link)
        rows.append({
            "ker_id": link.ker_id,
            "eligible": not reasons,
            "reasons": reasons,
        })
    return {
        "n_eligible": sum(1 for r in rows if r["eligible"]),
        "n_ineligible": sum(1 for r in rows if not r["eligible"]),
        "relationships": rows,
    }
