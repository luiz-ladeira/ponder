"""AOP page, anchors and statements routes.

Read-only views over an AOP evaluation and its child KER evaluations:

* ``GET /aop/{aop_eval_id}/page``       the AOP page's own sections as HTML fragments
* ``GET /aop/{aop_eval_id}/anchors``    citation anchors and evidence cards
* ``GET /aop/{aop_eval_id}/statements`` the statements behind the AOP, per owning evaluation

Validation stays on ``POST /evaluation/{id}/validate`` with the card's
``evaluation_id``.

Route policy (for ``backend/api/aop_policy.py``):

    ("GET", "/aop/{aop_eval_id}/page"): "read",
    ("GET", "/aop/{aop_eval_id}/anchors"): "read",
    ("GET", "/aop/{aop_eval_id}/statements"): "read",
"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter, HTTPException, Request

from backend.store.aop_db import AopStore


def make_aop_evidence_router(get_store: Callable[[], object]) -> APIRouter:
    router = APIRouter()

    def _store():
        store = get_store()
        if store is None:
            raise HTTPException(503, "The database is not open yet.")
        return store

    def _record(aop_eval_id: str):
        record = AopStore(_store()).get(aop_eval_id)
        if record is None:
            raise HTTPException(404, "AOP evaluation not found")
        return record

    def _children(record) -> list:
        """Each linked KER evaluation once, with its current statements."""
        store = _store()
        out, seen = [], set()
        for link in record.ker_links:
            eid = link.evaluation_id
            if not eid or eid in seen:
                continue
            seen.add(eid)
            child = store.get_evaluation(eid)
            if child is not None:
                child.statements = store.get_statements(eid) or child.statements
                out.append(child)
        return out

    @router.get("/aop/{aop_eval_id}/page")
    async def aop_page_sections(aop_eval_id: str):
        """``{"aop_eval_id", "sections": [{id, title, html, subsections: [{id, title, html}]}]}``.

        Every ``html`` is built from escaped text and may be rendered as markup.
        Titles are plain text.
        """
        from backend.synthesis.aop_page import build_aop_page_sections

        record = _record(aop_eval_id)
        children = {c.id: c for c in _children(record)}
        return {"aop_eval_id": record.id,
                "sections": build_aop_page_sections(record, children)}

    @router.get("/aop/{aop_eval_id}/anchors")
    async def aop_anchors(aop_eval_id: str):
        """The KER anchors payload over the union of the child evaluations.

        Each card carries ``evaluation_id`` (None for the AOP's own essentiality
        statements, which also carry ``owner: "aop"``).
        """
        from backend.assessment.aop_anchors import aop_evidence

        record = _record(aop_eval_id)
        return aop_evidence(record, _children(record))

    @router.get("/aop/{aop_eval_id}/statements")
    async def aop_statements(aop_eval_id: str, request: Request):
        """Statements of every child evaluation, as ``GET /evaluation/{id}/statements``
        returns them, each with its ``evaluation_id`` and ``ker_id``, plus the AOP's
        own essentiality statements (``evaluation_id`` None, ``owner`` "aop")."""
        from backend.retrieval.links import paper_url
        from backend.store import claim_links

        record = _record(aop_eval_id)
        store = _store()
        visible = store.visible_project_ids(request.state.caller)
        out: list[dict] = []
        seen: set[str] = set()

        def rows(statements, meta_list, evaluation_id, ker_id, owner):
            meta = {m.get("pmcid"): m for m in (meta_list or [])}
            card = (claim_links.card_evidence(store.conn, evaluation_id, visible)
                    if evaluation_id else {})
            appears = store.kers_for_public_ids([s.public_id for s in statements])
            for s in statements:
                if s.id in seen:
                    continue
                seen.add(s.id)
                d = s.model_dump()
                pmcid = s.span.pmcid if s.span else None
                m = meta.get(pmcid) or {}
                d["source_url"] = paper_url(pmcid, m.get("pmid"), m.get("doi"))
                d["pmid"] = m.get("pmid")
                d["appears_in_kers"] = appears.get(s.public_id or "") or []
                extra = card.get(s.id) or {"papers": [], "related": []}
                d["papers"] = [
                    {**p, "url": paper_url(
                        p["pmcid"], (meta.get(p["pmcid"]) or {}).get("pmid"),
                        (meta.get(p["pmcid"]) or {}).get("doi"))}
                    for p in extra["papers"]]
                d["n_papers"] = len(d["papers"])
                d["related"] = extra["related"]
                d["independence"] = extra.get("independence")
                d["evaluation_id"] = evaluation_id
                d["ker_id"] = ker_id
                d["owner"] = owner
                out.append(d)

        ker_by_eval = {link.evaluation_id: link.ker_id for link in record.ker_links
                       if link.evaluation_id}
        for child in _children(record):
            rows(child.statements, child.articles_metadata, child.id,
                 ker_by_eval.get(child.id, ""), "ker")
        rows(record.essentiality.statements or [], [], None, "", "aop")
        return out

    return router
