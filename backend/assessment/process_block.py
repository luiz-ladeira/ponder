"""The process block: limits of the assessment as an instrument (item 30).

Collected from the run's own records, with no model. It keeps the biology (the
``uncertainties`` fields) apart from the tool: search coverage, unavailable full
text, verification, abstentions, failed calls, vote agreement, and the limits of
the sources. Every list is plain sentences; an empty list means nothing to report.
"""

from __future__ import annotations

from backend.models import EvaluationRecord

_AXES = ("biological_plausibility", "empirical_support", "quantitative_understanding")

_AOP_WIKI_LIMIT = (
    "The list of AOPs referencing this KER is bounded by AOP-Wiki: it names the AOPs "
    "that cite the KER in the wiki, not the AOPs for which it is relevant."
)
_CUSTOM_KE_LIMIT = (
    "A user-defined key event may correspond to an event AOP-Wiki already holds under "
    "another name, so AOP-Wiki holds no record that could reference this relationship."
)
_COLLECTION_LIMIT = (
    "The evidence collection is the record of what this run did, not a pre-registered "
    "protocol. Coverage is bounded by the Open Access subset of Europe PMC and by the "
    "retrieval caps in effect."
)


def build_process_block(record: EvaluationRecord) -> dict[str, list[str]]:
    pc = record.prisma_counts or {}
    results = record.topic_results or {}
    block: dict[str, list[str]] = {k: [] for k in (
        "search", "retrieval", "verification", "abstentions", "failed_calls",
        "vote", "limits")}

    terms = record.search_terms_used or []
    if terms or pc.get("identified") is not None:
        block["search"].append(
            f"{len(terms)} search term(s); {pc.get('identified', 0)} records identified, "
            f"{pc.get('after_date_oa_filter', 0)} after the Open Access and date filter, "
            f"{pc.get('fulltext_retrieved', len(record.pmcids_retrieved))} full texts retrieved.")
    if pc.get("counter_retrieval_calls") is not None:
        block["search"].append(
            f"{pc['counter_retrieval_calls']} disconfirming quer(ies) were issued.")

    for key, text in (
        ("papers_failed_unread", "{n} retrieved paper(s) could not be read."),
        ("papers_unaccounted", "{n} paper(s) are unaccounted for in the reading log."),
    ):
        if pc.get(key):
            block["retrieval"].append(text.format(n=pc[key]))

    n_stmt = len(record.statements or [])
    if n_stmt:
        block["verification"].append(
            f"{n_stmt} statement(s) were kept, each with a quotation located in the "
            f"source text; a claim whose quotation was not found was discarded.")

    tbh = record.tailored_bh
    for axis in _AXES:
        cr = getattr(tbh, axis, None) if tbh else None
        label = axis.replace("_", " ")
        kind = getattr(cr, "abstention_kind", None)
        if kind == "call_failed":
            block["failed_calls"].append(f"The rating call for {label} did not complete.")
        elif kind == "unparseable":
            block["failed_calls"].append(
                f"The reply for {label} carried no rating that could be read.")
        elif kind:
            block["abstentions"].append(
                f"{label}: Not Specified ({kind.replace('_', ' ')}).")
        tr = results.get(axis)
        vote = (tr.extra or {}).get("vote") if tr else None
        if vote and vote.get("summary"):
            block["vote"].append(f"{label}: {vote['summary']}")
        if vote and vote.get("failures"):
            block["failed_calls"].append(
                f"{label}: {vote['failures']} rating call(s) in the vote failed.")
        if tr and tr.measurability_constraints:
            block["limits"].append(
                f"Measurability ({label}): {tr.measurability_constraints}")
    if pc.get("rating_parse_failures"):
        block["failed_calls"].append(
            f"{pc['rating_parse_failures']} rating reply(ies) could not be parsed after a retry.")

    block["limits"].append(_COLLECTION_LIMIT)
    ref = results.get("aops_referencing")
    if ref is not None:
        block["limits"].append(_AOP_WIKI_LIMIT)
        if ref.extra.get("user_defined_endpoint"):
            block["limits"].append(_CUSTOM_KE_LIMIT)
    return block
