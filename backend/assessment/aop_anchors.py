"""Evidence anchors for AOP topic narratives.

An AOP narrative cites statements that belong to the child KER evaluations (and
to the AOP's own stored essentiality statements). The anchor resolver in
:mod:`backend.assessment.evidence_anchors` reads ``topic_results``,
``statements`` and ``articles_metadata`` from one record, so this module builds a
read-only view with those three attributes over the union of the children and
runs the existing functions on it. Nothing is stored; every card carries the id
of the evaluation that owns its statement, so validation posts to the right one.

Statements owned by the AOP itself (the essentiality extraction) carry
``evaluation_id`` None and ``owner`` "aop": they are not validated through
``POST /evaluation/{id}/validate``.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from backend.assessment.evidence_anchors import (
    evidence_cards,
    resolve_anchors,
    unanchored_by_topic,
)


@dataclass
class AopEvidenceView:
    """The three attributes the anchor resolver reads, over many evaluations."""

    topic_results: dict
    statements: list = field(default_factory=list)
    articles_metadata: list = field(default_factory=list)
    #: ``statement id -> owning evaluation id`` (None for the AOP's own).
    owner_by_statement: dict = field(default_factory=dict)


def build_view(record, children) -> AopEvidenceView:
    """Union of the child evaluations' statements and the AOP's own.

    ``children`` is any mapping or iterable of stored KER evaluations; each is
    read once, however many links point at it. A statement id seen twice keeps
    its first owner.
    """
    kids = list(children.values()) if hasattr(children, "values") else list(children)
    view = AopEvidenceView(topic_results=dict(record.aop_topic_results or {}))
    seen_papers: set[str] = set()
    seen_evals: set[str] = set()

    def add_statements(statements, owner) -> None:
        for s in statements:
            if s.id not in view.owner_by_statement:
                view.owner_by_statement[s.id] = owner
                view.statements.append(s)

    for child in kids:
        if child.id in seen_evals:
            continue
        seen_evals.add(child.id)
        add_statements(child.statements or [], child.id)
        for meta in child.articles_metadata or []:
            pmcid = meta.get("pmcid")
            if pmcid and pmcid not in seen_papers:
                seen_papers.add(pmcid)
                view.articles_metadata.append(meta)
    add_statements(record.essentiality.statements or [], None)
    return view


def aop_evidence(record, children) -> dict:
    """The AOP anchors payload: the KER one, with ``evaluation_id`` on each card."""
    view = build_view(record, children)
    anchors, report = resolve_anchors(view)
    unanchored = unanchored_by_topic(view, anchors)
    cards = evidence_cards(
        view, anchors, {sid for ids in unanchored.values() for sid in ids})
    for sid, card in cards.items():
        owner = view.owner_by_statement.get(sid)
        card["evaluation_id"] = owner
        card["owner"] = "aop" if owner is None else "ker"
    return {
        "aop_eval_id": record.id,
        "unanchored": unanchored,
        "anchors": [
            {
                "topic_key": a.topic_key,
                "char_start": a.char_start,
                "char_end": a.char_end,
                "label": a.label,
                "url": a.url,
                "pmcid": a.pmcid,
                "statement_ids": a.statement_ids,
                "rejected_statement_ids": a.rejected_statement_ids,
                "level": a.level,
                "redundant": a.redundant,
                "replace_span": a.replace_span,
                "marker": a.marker,
                "unresolved_reason": a.unresolved_reason,
            }
            for a in anchors
        ],
        "cards": cards,
        "report": report,
    }
