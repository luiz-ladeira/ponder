"""
NA-10's ``/ke/...`` routes and NA-14's key-event export routes.

NA-14's acceptance clause is the one that shapes this module: *a partial run
gets 409 with a named reason.* The reason is computed on the record
(:meth:`KeEvaluationRecord.is_complete`) and not in the route, so the Markdown,
HTML and ZIP paths cannot disagree about whether a record is exportable.

Formats follow OD-13: JSON-LD, CSV for tables. ``md`` and
``html`` are the reading formats; the ZIP is the submission proposal and
carries all of them.

The write route refuses on policy rather than validating afterwards: a
``human_only`` field written by anything other than a named person is a 403
with the policy's own sentence in it.
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Callable

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field

from backend.assessment.ke_topics import (
    FIELD_POLICY,
    FieldPolicyViolation,
    KE_TOPIC_REGISTRY,
)
from backend.models.ke import Author, GroundedSentence, KeEvaluationRecord, write_field

log = logging.getLogger(__name__)


class KeEvaluateRequest(BaseModel):
    ke_id: str
    max_articles: int = 12
    max_full_text: int = 6


class KeFieldWrite(BaseModel):
    field: str
    text: str = ""
    sentences: list[dict] = Field(default_factory=list)


def apply_user_edits(record: KeEvaluationRecord, edits: dict[str, tuple[str, str]]) -> None:
    """Level, organ term and cell term a person set, labelled as theirs, over the snapshot's.

    A key event without an assessment of its own has no stored record to carry
    these edits, so its downloads are built from the structure and this overlay.
    """
    from backend.assessment.ke_topics import policy_for
    from backend.models.ke import KeFieldValue
    from backend.models.xsd_types import BiologicalOrganizationLevel, BiologicalTermRef

    names = {"level": "biological_organization_level",
             "organ_term": "organ_term", "cell_term": "cell_term"}
    for key, (value, by) in edits.items():
        if key == "level":
            try:
                record.structure.biological_organization_level = BiologicalOrganizationLevel(value)
            except ValueError:
                continue
        else:
            setattr(record.structure, key, BiologicalTermRef(name=value))
        field = names[key]
        record.fields[field] = KeFieldValue(
            field=field, text=value, policy=policy_for(field),
            authored_by=by or "a Ponder user", author_kind="user")


def _structure_payload(s) -> dict:
    """The key event's structure as the workspace shows it (no AOP-Wiki free text)."""
    from backend.synthesis.ke_block import _aops_containing
    return {
        "components": [{k: c.get(k, "") for k in ("process", "object", "action")}
                       for c in s.components],
        "stressors": [st.get("name") or st.get("id", "") for st in s.stressors
                      if st.get("name") or st.get("id")],
        "organ_term": s.organ_term.name if s.organ_term else "",
        "cell_term": s.cell_term.name if s.cell_term else "",
        "aops": [{"aop_id": a["aop_id"], "title": a["title"], "role": a["role"],
                  "status": a.get("status", "")} for a in _aops_containing(s)],
    }


def make_ke_router(get_store: Callable[[], object],
                   current_user: Callable[[Request], str] | None = None) -> APIRouter:
    """The key-event router. ``get_store`` returns the ``CausalityStore``."""
    router = APIRouter()

    def _ke_store():
        from backend.store.ke_db import KeStore
        return KeStore(get_store())

    def _record(eval_id: str) -> KeEvaluationRecord:
        record = _ke_store().get(eval_id)
        if record is None:
            raise HTTPException(404, f"Key-event evaluation {eval_id} not found")
        return record

    def _user(request: Request) -> str:
        if current_user is None:
            return ""
        try:
            return current_user(request) or ""
        except Exception:  # noqa: BLE001
            return ""

    def _require_complete(record: KeEvaluationRecord) -> None:
        """NA-14: a partial run is 409, and the reason is named."""
        complete, why = record.is_complete()
        if complete:
            return
        raise HTTPException(
            409,
            f"Key-event evaluation {record.id} is a partial run and was not "
            f"exported: {why}. Finish or re-run those topics, or export the "
            "record from the workspace as a draft.")

    # ── reading ───────────────────────────────────────────────────────────────

    @router.get("/ke/topics")
    async def ke_topics():
        """The registry and its field policy, so the interface cannot invent one."""
        return {
            "topics": [
                {"key": t.key, "label": t.label, "section": t.handbook_section,
                 "kind": t.kind.value, "policy": t.policy.value, "note": t.note}
                for t in KE_TOPIC_REGISTRY.values()
            ],
            "policies": {k: v.value for k, v in FIELD_POLICY.items()},
        }

    @router.get("/ke/{ke_id}/preview")
    async def preview_ke(ke_id: str):
        from backend.agent.ke_orchestrator import build_ke_record

        record = build_ke_record(ke_id)
        return {"ke_id": record.ke_id, "title": record.structure.title,
                "short_name": record.structure.short_name,
                "level": getattr(record.structure.biological_organization_level,
                                 "value", None)}

    @router.get("/ke-evals")
    async def list_ke_evaluations(request: Request):
        """Key-event assessments in the caller's projects (an admin sees all).

        Each row carries what the console's KE tab shows: the structure fields
        Ponder keeps from AOP-Wiki (id, title, short name, level), the ratings
        Ponder's own assessment produced, and the project that holds it. No
        AOP-Wiki free text is read here (structure-only rule).
        """
        return _visible_summaries(request)

    def _visible_summaries(request: Request) -> list[dict]:
        rows = _ke_store().list_records()
        caller = getattr(request.state, "caller", None)
        store = get_store()
        from backend.store import entities_db
        if not getattr(caller, "is_admin", False):
            pids = [p["id"] for p in store.list_projects(getattr(caller, "user_id", None))]
            visible = entities_db.items_in_projects(store.conn, "ke_eval", pids)
            rows = [r for r in rows if r["id"] in visible]
        holders = entities_db.item_projects(store.conn, "ke_eval")
        return [_with_summary(store.conn, r, holders.get(r["id"], [])) for r in rows]

    @router.get("/kes")
    async def list_key_events(request: Request):
        """Every key event the caller's projects work on, one row each.

        Read from what the projects hold: key-event assessments, the ends of
        assessed KERs and the key events of assembled AOPs (an administrator
        sees all projects). A row also carries the latest key-event assessment
        when one exists; ``id`` is empty when none does.
        """
        from backend.store import entities_db
        from backend.store import item_removal as removal
        caller = getattr(request.state, "caller", None)
        store = get_store()
        pids = store.visible_project_ids(caller) if caller is not None else []
        latest: dict[str, dict] = {}
        for r in _visible_summaries(request):
            if r["ke_id"] not in latest or r["version"] > latest[r["ke_id"]]["version"]:
                latest[r["ke_id"]] = r
        out = []
        edited = entities_db.ke_user_terms(store.conn)
        for ke_id, d in entities_db.ke_directory(store.conn, pids).items():
            ev = latest.get(ke_id, {})
            mine = edited.get(ke_id, {})
            out.append({
                "ke_id": ke_id, "id": ev.get("id", ""), "version": ev.get("version", 0),
                "public_id": ev.get("public_id", ""),
                "complete": ev.get("complete", False),
                "created_at": ev.get("created_at") or d["date"] or None,
                # The key event's own code: its assessment's code when it has one.
                "code": ev.get("public_id") or f"KE-{ke_id}",
                "title": ev.get("title") or d["title"],
                "short_name": ev.get("short_name") or d["short_name"],
                "level": mine.get("level") or ev.get("level") or d["level"],
                "organ_term": mine.get("organ_term", ""),
                "cell_term": mine.get("cell_term", ""),
                "n_statements": ev.get("n_statements", 0),
                "ratings": ev.get("ratings", {}),
                "failed_topics": ev.get("failed_topics", []),
                "projects": [{"id": k, "name": v} for k, v in d["projects"].items()],
                "can_manage": bool(ev.get("id")) and removal.may_manage(
                    store, caller, "ke_eval", ev["id"]),
                "aops": sorted(d["aops"]), "kers": sorted(d["kers"]),
            })
        out.sort(key=lambda r: (len(r["ke_id"]), r["ke_id"]))
        return out

    def _with_summary(conn, row: dict, projects: list[dict]) -> dict:
        import json
        found = conn.execute("SELECT payload FROM ke_evaluations WHERE id=?",
                             [row["id"]]).fetchone()
        try:
            payload = json.loads(found[0]) if found else {}
        except (TypeError, ValueError):
            payload = {}
        structure = payload.get("structure") or {}
        results = payload.get("topic_results") or {}
        return dict(
            row, projects=projects,
            public_id=f"KE-{row['ke_id']}-v{row['version']}",
            title=structure.get("title") or "",
            short_name=structure.get("short_name") or "",
            level=structure.get("biological_organization_level") or "",
            origin=structure.get("origin") or "",
            n_statements=len(payload.get("statements") or []),
            ratings={k: v.get("rating") for k, v in results.items()
                     if isinstance(v, dict) and v.get("rating")},
            failed_topics=sorted((payload.get("topics_failed") or {}).keys()))

    @router.get("/ke-eval/{eval_id}")
    async def get_ke_evaluation(eval_id: str):
        record = _record(eval_id)
        complete, why = record.is_complete()
        from backend.assessment.reference_lists import attach_references
        from backend.store import entities_db
        structure = _structure_payload(record.structure)
        mine = entities_db.ke_user_terms(get_store().conn).get(record.ke_id, {})
        for key in ("organ_term", "cell_term"):
            structure[key] = mine.get(key) or structure[key]
        return attach_references({
            "id": record.id, "ke_id": record.ke_id, "version": record.version,
            "complete": complete, "incomplete_reason": why,
            "fields": {k: {"text": v.text, "policy": v.policy.value,
                           "label": v.label(), "author_kind": v.author_kind,
                           "statement_ids": v.statement_ids()}
                       for k, v in record.fields.items()},
            "n_statements": len(record.statements),
            "structure": structure,
        }, "ke", record)

    # ── writing ───────────────────────────────────────────────────────────────

    @router.put("/ke-eval/{eval_id}/field")
    async def put_field(eval_id: str, body: KeFieldWrite, request: Request):
        record = _record(eval_id)
        user = _user(request)
        if not user:
            raise HTTPException(
                401, "A field write names its author. Sign in before writing.")
        sentences = [GroundedSentence(text=str(s.get("text") or ""),
                                      statement_ids=list(s.get("statement_ids") or []))
                     for s in body.sentences]
        try:
            value = write_field(record, body.field, body.text,
                                author_kind=Author.USER, authored_by=user,
                                sentences=sentences)
        except FieldPolicyViolation as exc:
            raise HTTPException(403, str(exc)) from exc
        _ke_store().save(record)
        return {"field": value.field, "label": value.label()}

    # ── NA-14: the export routes ─────────────────────────────────────────────

    @router.get("/ke-eval/{eval_id}/report")
    async def ke_report(eval_id: str, format: str = "md"):
        from backend.synthesis.ke_page import build_ke_page_html, render_ke_report

        record = _record(eval_id)
        if format not in ("md", "html", "pdf"):
            raise HTTPException(422, "format must be 'md', 'html' or 'pdf'")
        _require_complete(record)
        if format == "pdf":
            # NA-15 / OD-16: the engine is optional. When the image does not
            # carry Pango and Cairo the refusal NAMES them, because a 500 here
            # reads as a bug in the export.
            from backend.synthesis.pdf import PdfEngineUnavailable, render_pdf

            try:
                data = render_pdf(build_ke_page_html(record))
            except PdfEngineUnavailable as exc:
                raise HTTPException(503, str(exc)) from exc
            return Response(content=data, media_type="application/pdf")
        if format == "html":
            return HTMLResponse(build_ke_page_html(record))
        return PlainTextResponse(render_ke_report(record),
                                 media_type="text/markdown; charset=utf-8")

    @router.get("/ke-eval/{eval_id}/session-log")
    async def ke_session_log(eval_id: str):
        from backend.synthesis.session_log import render_progress_log

        record = _record(eval_id)
        return PlainTextResponse(
            render_progress_log("Key event", f"KE {record.ke_id}: {record.structure.title}", record),
            media_type="text/plain; charset=utf-8")

    @router.get("/ke-eval/{eval_id}/report.html")
    async def ke_report_html(eval_id: str):
        from backend.synthesis.workspace_export import report_html

        record = _record(eval_id)
        _require_complete(record)
        return HTMLResponse(report_html("ke", record))

    @router.get("/ke-eval/{eval_id}/report.pdf")
    async def ke_report_pdf(eval_id: str):
        from backend.synthesis.export_names import content_disposition
        from backend.synthesis.pdf import PdfEngineUnavailable
        from backend.synthesis.workspace_export import report_pdf

        record = _record(eval_id)
        _require_complete(record)
        try:
            data = report_pdf("ke", record)
        except PdfEngineUnavailable as exc:
            raise HTTPException(501, str(exc)) from exc
        return Response(content=data, media_type="application/pdf",
                        headers=content_disposition(record, "report", "pdf"))

    @router.get("/ke-eval/{eval_id}/export.zip")
    async def ke_export_zip(eval_id: str):
        from backend.synthesis.export_names import content_disposition
        from backend.synthesis.workspace_export import workspace_zip

        record = _record(eval_id)
        _require_complete(record)
        return Response(content=workspace_zip("ke", record), media_type="application/zip",
                        headers=content_disposition(record, "workspace", "zip"))

    # ── a key event with no assessment of its own ────────────────────────────
    # The KE tab lists every key event a project holds, assessed or not. These
    # routes give an unassessed one the same four downloads, built from the
    # structure Ponder keeps (id, title, short name, level, components); every
    # assessed topic reads "Not completed". Nothing is stored.

    def _structure_record(request: Request, ke_id: str) -> KeEvaluationRecord:
        from backend.store import entities_db
        store = get_store()
        caller = getattr(request.state, "caller", None)
        pids = store.visible_project_ids(caller) if caller is not None else []
        if ke_id not in entities_db.ke_directory(store.conn, pids):
            raise HTTPException(404, f"Key event {ke_id} is not in a project you can open.")
        from backend.agent.ke_orchestrator import build_ke_record
        try:
            # A fixed id: the report and the log of one export must name the same record.
            record = build_ke_record(
                ke_id, evaluation_id=str(uuid.uuid5(uuid.NAMESPACE_URL, f"ponder:ke-structure:{ke_id}")))
        except Exception as exc:  # noqa: BLE001
            log.warning("no structure for key event %s: %s", ke_id, exc)
            raise HTTPException(404, f"Ponder holds no structure for key event {ke_id}.") from exc
        apply_user_edits(record, entities_db.ke_user_edits(store.conn, ke_id))
        return record

    @router.get("/ke/{ke_id}/report")
    async def ke_structure_report(ke_id: str, request: Request):
        from backend.synthesis.workspace_export import report_text
        return PlainTextResponse(report_text("ke", _structure_record(request, ke_id)),
                                 media_type="text/markdown; charset=utf-8")

    @router.get("/ke/{ke_id}/report.pdf")
    async def ke_structure_pdf(ke_id: str, request: Request):
        from backend.synthesis.export_names import content_disposition
        from backend.synthesis.pdf import PdfEngineUnavailable
        from backend.synthesis.workspace_export import report_pdf
        record = _structure_record(request, ke_id)
        try:
            data = report_pdf("ke", record)
        except PdfEngineUnavailable as exc:
            raise HTTPException(501, str(exc)) from exc
        return Response(content=data, media_type="application/pdf",
                        headers=content_disposition(record, "report", "pdf"))

    @router.get("/ke/{ke_id}/session-log")
    async def ke_structure_log(ke_id: str, request: Request):
        from backend.synthesis.workspace_export import session_log
        return PlainTextResponse(session_log("ke", _structure_record(request, ke_id)),
                                 media_type="text/plain; charset=utf-8")

    @router.get("/ke/{ke_id}/export.zip")
    async def ke_structure_zip(ke_id: str, request: Request):
        from backend.synthesis.export_names import content_disposition
        from backend.synthesis.workspace_export import workspace_zip
        record = _structure_record(request, ke_id)
        return Response(content=workspace_zip("ke", record), media_type="application/zip",
                        headers=content_disposition(record, "workspace", "zip"))

    @router.get("/ke-eval/{eval_id}/prov.jsonld")
    async def ke_prov(eval_id: str):
        from backend.synthesis.export_bundle import build_prov_jsonld

        return JSONResponse(build_prov_jsonld(_record(eval_id)),
                            media_type="application/ld+json")

    return router


__all__ = ["KeEvaluateRequest", "KeFieldWrite", "make_ke_router"]
