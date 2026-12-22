"""
The AOP API surface.

Built as a factory rather than as a module-level router so the handlers reach
the application's singletons — the store, the loaded snapshot and the shared
``_jobs`` dictionary — without this module importing ``backend.api.app``, which
would be circular. ``app.py`` therefore carries exactly one line for this whole
layer.

Routes are registered WITHOUT the ``/api`` prefix, exactly as every other route
in the application is: the Vite dev proxy rewrites ``/api/x`` to ``/x``, so a
prefix here would double it.

Job progress reuses the existing ``_jobs`` dictionary and the existing SSE
endpoint ``/jobs/{job_id}/stream`` unchanged — an AOP job is an ordinary job.
"""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from collections.abc import Callable

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, Response
from pydantic import BaseModel, Field

from backend.agent import aop_orchestrator as orch
from backend.agent.cancellation import JobCancelled
from backend.sources.aopwiki import AdjacencyMissing, AopStructureUnavailable, fetch_aop
from backend.models.aop import AopEvaluationRecord, AuthoredOrigin, LinkStatus
from backend.run_usage import metered_run
from backend.store.aop_db import AopStore

log = logging.getLogger(__name__)


class AopEvaluateRequest(BaseModel):
    aop_id: str
    force_new: bool = False


class AopAssessRequest(BaseModel):
    """Options for (re)deriving the AOP assessment.

    ``article_types`` filters the essentiality literature search like the KER
    search does. Essentiality rests on perturbation experiments, so the default
    is research articles only; ``null`` searches all types.
    """
    article_types: list[str] | None = ["Journal Article"]


class AopAuthorRequest(BaseModel):
    """A new AOP, built here rather than read from AOP-Wiki (roadmap P-09)."""
    title: str
    short_name: str | None = None
    abstract: str | None = None
    background: str | None = None


class KeMatchCandidateIn(BaseModel):
    """One AOP-Wiki candidate that was offered for a manually entered event."""
    ke_id: str
    title: str = ""
    score: float = 0.0
    reason: str = ""


class AuthoredKeyEvent(BaseModel):
    """One key event of an authored AOP, after reconciliation.

    ``origin='aopwiki'`` requires ``aopwiki_ke_id`` and adopts the wiki's own
    structure; ``origin='user'`` requires ``custom_justification`` and keeps what
    the author typed. ``match_offered`` carries the candidates that were offered
    and declined, which is what P-03 requires a declined reconciliation to leave
    behind.
    """
    id: str = ""
    title: str = ""
    short_name: str | None = None
    description: str | None = None
    level: str | None = None
    role: str = "KE"
    aopwiki_ke_id: str | None = None
    origin: str = "user"
    custom_justification: str | None = None
    match_offered: list[KeMatchCandidateIn] = Field(default_factory=list)


class AuthoredKerLink(BaseModel):
    """One relationship of an authored AOP.

    ``adjacency`` has no default here either: it is ``str | None`` so a payload
    that omits it reaches the orchestrator, which raises ``AdjacencyMissing``.
    Giving it a default would silently assert a topology nobody authored.
    """
    ker_id: str | None = None
    upstream_ke_id: str
    downstream_ke_id: str
    adjacency: str | None = None
    title: str | None = None
    origin: str = "user"
    custom_justification: str | None = None


class AopStructureRequest(BaseModel):
    key_events: list[AuthoredKeyEvent] = Field(default_factory=list)
    ker_links: list[AuthoredKerLink] = Field(default_factory=list)


class LevelPlacement(BaseModel):
    ke_id: str
    level: str | None = None


class LevelPlacementRequest(BaseModel):
    placements: list[LevelPlacement] = Field(default_factory=list)


class AopOverrideRequest(BaseModel):
    """Override of the AOP's one rated topic (§4B essentiality). No reviewer
    field: the reviewer is the signed-in caller."""
    rating: str             # High | Moderate | Low | Not Specified
    rationale: str


def make_aop_router(get_store: Callable[[], object],
                    get_snapshot: Callable[[], object],
                    jobs: dict,
                    run_ker: Callable[..., object] | None = None,
                    ) -> APIRouter:
    """Build the AOP router over the application's live singletons.

    ``run_ker(job_id, spec) -> evaluation_id | None`` is the application's own
    ``POST /evaluate`` pipeline, injected rather than imported (importing
    ``backend.api.app`` from here would be circular, and injection lets the tests
    drive the whole route offline). ``spec`` is ``{"ker_id": ...}`` for an
    AOP-Wiki relationship and a custom-relationship spec for one a user authored,
    so every relationship is assessed exactly as one started from the KER panel.
    """
    router = APIRouter()

    def _cancelled(job_id: str) -> bool:
        return bool(jobs.get(job_id, {}).get("cancelled"))

    def _store():
        store = get_store()
        if store is None:
            raise HTTPException(503, "The database is not open yet.")
        return store

    def _aop_store() -> AopStore:
        return AopStore(_store())

    def _record(aop_eval_id: str) -> AopEvaluationRecord:
        record = _aop_store().get(aop_eval_id)
        if record is None:
            raise HTTPException(404, "AOP evaluation not found")
        return record

    def _placed_by(request: Request) -> str:
        # An id, not a name or e-mail (step 5); names are resolved for members.
        caller = getattr(request.state, "caller", None)
        return (getattr(caller, "user_id", None) or "").strip() or "unknown_user"

    # ── structure preview, no assessment ──────────────────────────────────────

    @router.get("/aop/{aop_id}/preview")
    async def preview_aop(aop_id: str):
        """The AOP's structure as AOP-Wiki holds it. Nothing is assessed or stored."""
        try:
            structure = fetch_aop(str(aop_id), get_snapshot())
        except AdjacencyMissing as exc:
            raise HTTPException(422, str(exc)) from exc
        except AopStructureUnavailable as exc:
            raise HTTPException(502, str(exc)) from exc
        record = orch.build_record_from_structure(structure, snapshot=get_snapshot())
        payload = record.api_payload()
        payload["preview"] = True
        payload["level_ladder"] = orch.level_ladder_payload()
        return payload

    # ── create ────────────────────────────────────────────────────────────────

    def _place_in_project(record, request) -> None:
        """Record which project a newly created AOP belongs to (NA-05).

        Without this the record sits in ``project_items`` nowhere, the policy
        middleware resolves no project for it, and its creator gets a 404 on
        the thing they have just made. The project is the active one the
        caller sent, checked against their memberships, exactly as a KER
        assessment's is.
        """
        from backend.store import entities_db
        caller = getattr(request.state, "caller", None)
        store = _store()
        from backend.api.placement import project_for_new_item
        project_id = project_for_new_item(store, request)
        if project_id is None and caller is not None:
            raise HTTPException(
                400, "Create or join a project first.")
        if project_id is None:
            row = store.conn.execute(
                "SELECT id FROM projects WHERE name='Legacy' LIMIT 1"
            ).fetchone()
            project_id = row[0] if row else None
        if project_id:
            entities_db.add_item_to_project(
                store.conn, project_id=project_id, kind="aop_eval",
                item_id=record.id,
                added_by=getattr(caller, "user_id", None))
        # A custom AOP is private from its first row, explicitly.
        from backend.store.entity_ids import entity_origin
        if entity_origin(record.aop_id) != "aopwiki":
            from backend.api import visibility
            visibility.mark_private(store.conn, "aop_evaluations", record.id)

    def _visible_versions(request, aop_id: str) -> list[AopEvaluationRecord]:
        """Stored versions of ``aop_id`` that the caller may open.

        An administrator may open all of them; anyone else only those placed in
        a project they belong to, which is the same set ``GET /aops`` returns.
        A version in no project is visible to no one but an administrator,
        matching the read route's refusal of an unplaced AOP.
        """
        from backend.store import entities_db
        rows = _aop_store().list_for_aop(aop_id)
        caller = getattr(request.state, "caller", None)
        if getattr(caller, "is_admin", False):
            return rows
        store = _store()
        pids = [p["id"] for p in store.list_projects(
            getattr(caller, "user_id", None))]
        visible = entities_db.items_in_projects(store.conn, "aop_eval", pids)
        return [r for r in rows if r.id in visible]

    @router.post("/aop/evaluate")
    async def create_aop_evaluation(req: AopEvaluateRequest, request: Request):
        """Assemble an AOP, or refuse with 409 if the caller already has it.

        The repeat-assembly answer used to be a 200 ``{status: "existing"}``
        with no ``id``. The client ran it through the same normaliser as a
        created record, handed ``undefined`` to the screen, and the screen
        ignored it: pressing "Start this AOP" a second time did nothing at all
        and said nothing. It is now a 409 ``aop_already_assembled``, an error
        status a client cannot mistake for a record.

        The existing-check is scoped to the caller's projects. ``list_for_aop``
        is keyed on the AOP-Wiki id alone, so unfiltered it would have listed
        the ids and creation times of versions in projects the caller cannot
        open, and offered links that would 404.
        """
        existing = _visible_versions(request, req.aop_id)
        if existing and not req.force_new:
            raise HTTPException(409, detail={
                "code": "aop_already_assembled",
                "message": "You have already assembled this AOP. Open one of "
                           "its versions, or assemble it explicitly as a new "
                           "version.",
                "aop_id": req.aop_id,
                "evaluations": [
                    {"id": r.id, "version": r.version,
                     "created_at": r.created_at.isoformat()} for r in existing],
            })
        try:
            record = orch.create_aop_evaluation(
                req.aop_id, store=_store(), snapshot=get_snapshot())
        except AdjacencyMissing as exc:
            raise HTTPException(422, str(exc)) from exc
        except AopStructureUnavailable as exc:
            raise HTTPException(502, str(exc)) from exc
        _place_in_project(record, request)
        return record.api_payload()

    # ── author an AOP from scratch ────────────────────────────────────────────

    @router.post("/aop/author")
    async def author_aop(req: AopAuthorRequest, request: Request):
        """Start a new AOP here instead of loading one from AOP-Wiki (P-09).

        The record it returns is empty: the structure arrives through
        ``PUT /aop/{id}/structure``, which is where the P-03 reconciliation rules
        are applied.
        """
        try:
            record = orch.author_aop(
                req.title, store=_store(),
                short_name=req.short_name or "",
                abstract=req.abstract or "",
                background=req.background or "",
                authored_by=_placed_by(request))
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        _place_in_project(record, request)
        return record.api_payload()

    @router.put("/aop/{aop_eval_id}/structure")
    async def set_structure(aop_eval_id: str, req: AopStructureRequest,
                            request: Request):
        """Set this AOP's key events and relationships.

        Refuses, rather than repairs: a key event claiming AOP-Wiki provenance
        without an id, a user-defined event with no justification, or a
        relationship with no stated adjacency is rejected before anything is
        written.
        """
        record = _record(aop_eval_id)
        try:
            record = orch.apply_structure(
                record,
                [ke.model_dump() for ke in req.key_events],
                [link.model_dump() for link in req.ker_links],
                store=_store(), snapshot=get_snapshot(),
                edited_by=_placed_by(request))
        except AdjacencyMissing as exc:
            raise HTTPException(422, str(exc)) from exc
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return record.api_payload()

    @router.delete("/aop/{aop_eval_id}/ker/{ker_id}")
    async def delete_ker(aop_eval_id: str, ker_id: str):
        record = _record(aop_eval_id)
        try:
            record = orch.remove_ker(record, ker_id, store=_store())
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc
        return record.api_payload()

    @router.delete("/aop/{aop_eval_id}/ke/{ke_id}")
    async def delete_ke(aop_eval_id: str, ke_id: str):
        """Remove a key event, unless a relationship still uses it."""
        record = _record(aop_eval_id)
        try:
            record = orch.remove_ke(record, ke_id, store=_store())
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc
        return record.api_payload()

    @router.get("/aop/ke/reconcile")
    async def reconcile_key_event(q: str, limit: int = 5):
        """Ranked AOP-Wiki candidates for a manually entered key event (P-03).

        An offer, never a replacement: the caller accepts one (and sends the KE
        back with ``origin='aopwiki'`` and its id) or declines them all (and sends
        them back as ``match_offered``, which is recorded on the event).
        """
        snapshot = get_snapshot()
        if snapshot is None:
            raise HTTPException(
                503,
                "No AOP-Wiki snapshot is loaded, so a manually entered key event "
                "cannot be checked against the wiki. Load a snapshot in Settings "
                "first.")
        candidates = orch.ke_match_candidates(q, snapshot, limit=limit)
        return {"query": q, "count": len(candidates),
                "candidates": [c.model_dump() for c in candidates]}

    # ── read ──────────────────────────────────────────────────────────────────

    @router.get("/aops")
    async def list_aop_evaluations(request: Request):
        """Every AOP the caller may see, which is not every AOP (NA-05).

        A list route names no single resource, so the policy middleware cannot
        scope it; the filtering has to happen here. Returning the whole table
        leaked the same information a read route would have, more
        conveniently: the titles of user-authored key events name what
        somebody is working on before they have published it.
        """
        from backend.store import entities_db
        from backend.store import item_removal as removal
        caller = getattr(request.state, "caller", None)
        store = _store()
        rows = _aop_store().list_all()
        if not getattr(caller, "is_admin", False):
            pids = [p["id"] for p in store.list_projects(
                getattr(caller, "user_id", None))]
            visible = entities_db.items_in_projects(store.conn, "aop_eval", pids)
            rows = [r for r in rows
                    if (r.get("id") if isinstance(r, dict) else r.id) in visible]
        # The project each AOP sits in: the console opens an AOP inside it.
        holders = entities_db.item_projects(store.conn, "aop_eval")
        for r in rows:
            first = (holders.get(r["id"]) or [{}])[0]
            r["project_id"] = first.get("id", "")
            r["project_ids"] = [h["id"] for h in holders.get(r["id"]) or []]
            r["project_name"] = first.get("name", "")
            r["can_manage"] = removal.may_manage(store, caller, "aop_eval", r["id"])
        return rows

    @router.get("/aop/{aop_eval_id}")
    async def get_aop_evaluation(aop_eval_id: str):
        payload = _record(aop_eval_id).api_payload()
        payload["level_ladder"] = orch.level_ladder_payload()
        return payload

    # ── assess one relationship, with the unmodified KER engine ───────────────

    @router.post("/aop/{aop_eval_id}/ker/{ker_id}/evaluate")
    async def evaluate_ker_in_aop(aop_eval_id: str, ker_id: str,
                                  bg: BackgroundTasks, request: Request):
        record = _record(aop_eval_id)
        if record.link(ker_id) is None:
            raise HTTPException(404, f"AOP {record.aop_id} does not contain "
                                     f"relationship {ker_id}")
        # The relationship's assessment is placed in the caller's active project,
        # by the rule POST /evaluate uses (the header, else their only project).
        # Read here, while the request exists; the job runs after the response.
        project_id = None
        if getattr(request.state, "caller", None) is not None:
            from backend.api.placement import project_for_new_item
            project_id = project_for_new_item(_store(), request)
        from backend.api.source_preflight import preflight_sources
        source_notice = await preflight_sources()
        job_id = str(uuid.uuid4())
        jobs[job_id] = {"status": "queued", "progress": [source_notice] if source_notice else [],
                        "evaluation_id": None,
                        "aop_eval_id": aop_eval_id, "ker_id": ker_id,
                        "project_id": project_id,
                        "error": None, "cancelled": False}
        # Read in the request context, as the KER route does: a background task
        # runs after the response, outside it.
        from backend.api.caller_key import CURRENT_API_KEY, CURRENT_MODEL, CURRENT_PRESET
        jobs[job_id]["api_key"] = CURRENT_API_KEY.get()
        jobs[job_id]["model"] = CURRENT_MODEL.get()
        jobs[job_id]["preset"] = CURRENT_PRESET.get()
        bg.add_task(_run_ker_job, job_id, aop_eval_id, ker_id)
        return {"job_id": job_id, "status": "queued"}

    # ── (re)derive the AOP-level assessment ───────────────────────────────────

    @router.post("/aop/{aop_eval_id}/assess")
    async def assess_aop(aop_eval_id: str, bg: BackgroundTasks,
                         req: AopAssessRequest = AopAssessRequest()):
        _record(aop_eval_id)
        job_id = str(uuid.uuid4())
        jobs[job_id] = {"status": "queued", "progress": [], "evaluation_id": None,
                        "aop_eval_id": aop_eval_id, "error": None, "cancelled": False,
                        "article_types": req.article_types}
        from backend.api.caller_key import CURRENT_API_KEY, CURRENT_MODEL, CURRENT_PRESET
        jobs[job_id]["api_key"] = CURRENT_API_KEY.get()
        jobs[job_id]["model"] = CURRENT_MODEL.get()
        jobs[job_id]["preset"] = CURRENT_PRESET.get()
        bg.add_task(_run_derive_job, job_id, aop_eval_id)
        return {"job_id": job_id, "status": "queued"}

    # ── biological-level placement ────────────────────────────────────────────

    @router.put("/aop/{aop_eval_id}/levels")
    async def set_levels(aop_eval_id: str, req: LevelPlacementRequest,
                         request: Request):
        """Persist a drag-and-drop placement.

        Recorded as ``level_origin='user'`` with who placed it and when. It
        survives every later recompute and is carried into the report and the
        exports as an annotation naming the person who placed it.
        """
        record = _record(aop_eval_id)
        try:
            record = orch.apply_level_placements(
                record, [p.model_dump() for p in req.placements],
                store=_store(), placed_by=_placed_by(request))
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return record.api_payload()

    # ── rating override ───────────────────────────────────────────────────────

    @router.post("/aop/{aop_eval_id}/override")
    async def override_aop_rating(aop_eval_id: str, req: AopOverrideRequest,
                                  request: Request):
        """Sticky human override of the AOP's essentiality rating (its only rated
        topic). Survives reassessment; the reviewer is the authenticated caller."""
        from datetime import datetime, timezone

        from backend.models import ConfidenceLevel, RatingOverride
        from backend.api.app import _reviewer_id   # the one reviewer-id rule
        reviewer = _reviewer_id(request)
        record = _record(aop_eval_id)
        try:
            rating = ConfidenceLevel(req.rating)
        except ValueError:
            raise HTTPException(
                400, "rating must be High | Moderate | Low | Not Specified")
        if not req.rationale.strip():
            raise HTTPException(400, "An override needs a rationale.")
        record.rating_overrides = [
            o for o in record.rating_overrides
            if o.consideration_key != "key_event_essentiality"]
        record.rating_overrides.append(RatingOverride(
            consideration_key="key_event_essentiality", rating=rating,
            rationale=req.rationale.strip(), overridden_by=reviewer,
            timestamp=datetime.now(timezone.utc)))
        record.aop_topic_results["key_event_essentiality"] = (
            orch._essentiality_topic(record))
        _aop_store().save(record)
        return record.api_payload()

    # ── exports ───────────────────────────────────────────────────────────────

    @router.get("/aop/{aop_eval_id}/assessment")
    async def aop_assessment(aop_eval_id: str):
        """The assessment screen's payload, in Handbook order 4A-4G (NH-17).

        Assembled here rather than in the browser because the order is a
        Handbook fact: a front end that assembles \u00a74 in its own order will
        eventually assemble it in a different one, and the difference is
        invisible to everyone who has not read \u00a74.

        The child evaluations are loaded once each, so the screen costs one
        read per assessed relationship and not one per table.
        """
        from backend.synthesis.aop_assessment_view import build_assessment_view

        record = _record(aop_eval_id)
        store = _store()
        children: dict = {}
        for link in record.ker_links:
            if link.evaluation_id and link.evaluation_id not in children:
                child = store.get_evaluation(link.evaluation_id)
                if child is not None:
                    children[link.evaluation_id] = child
        stale_authored: list[dict] = []
        try:
            from backend.store.authored_db import AuthoredStore

            stale_authored = AuthoredStore(store).stale_in(record)
        except Exception as exc:            # noqa: BLE001 — reported, not fatal
            log.debug("authored staleness unavailable: %s", exc)
        return build_assessment_view(record, children,
                                     stale_authored=stale_authored)

    def _children(record) -> dict:
        from backend.synthesis.workspace_export import aop_children

        return aop_children(record, _store())

    @router.get("/aop/{aop_eval_id}/report")
    async def aop_report(aop_eval_id: str, format: str = "md"):
        from backend.synthesis.aop_page import build_aop_page_html, render_aop_report

        record = _record(aop_eval_id)
        if format == "html":
            return HTMLResponse(build_aop_page_html(record, _children(record)))
        if format != "md":
            raise HTTPException(422, "format must be 'md' or 'html'")
        return PlainTextResponse(render_aop_report(record, _children(record)),
                                 media_type="text/markdown; charset=utf-8")

    @router.get("/aop/{aop_eval_id}/report.html")
    async def aop_report_html(aop_eval_id: str):
        from backend.synthesis.workspace_export import report_html

        record = _record(aop_eval_id)
        return HTMLResponse(report_html("aop", record, _children(record)))

    @router.get("/aop/{aop_eval_id}/report.pdf")
    async def aop_report_pdf(aop_eval_id: str):
        from backend.synthesis.export_names import content_disposition
        from backend.synthesis.pdf import PdfEngineUnavailable
        from backend.synthesis.workspace_export import report_pdf

        record = _record(aop_eval_id)
        try:
            data = report_pdf("aop", record, _children(record))
        except PdfEngineUnavailable as exc:
            raise HTTPException(501, str(exc)) from exc
        return Response(content=data, media_type="application/pdf",
                        headers=content_disposition(record, "report", "pdf"))

    @router.get("/aop/{aop_eval_id}/session-log")
    async def aop_session_log(aop_eval_id: str):
        from backend.synthesis.session_log import render_progress_log

        record = _record(aop_eval_id)
        return PlainTextResponse(
            render_progress_log("AOP", f"AOP {record.aop_id}: {record.title}", record),
            media_type="text/plain; charset=utf-8")

    @router.get("/aop/{aop_eval_id}/export.zip")
    async def aop_export_zip(aop_eval_id: str):
        from backend.synthesis.export_names import content_disposition
        from backend.synthesis.workspace_export import workspace_zip

        record = _record(aop_eval_id)
        return Response(content=workspace_zip("aop", record, children=_children(record)),
                        media_type="application/zip",
                        headers=content_disposition(record, "workspace", "zip"))

    # ── background jobs ───────────────────────────────────────────────────────

    def _mark(job_id: str, key: str, state: str) -> None:
        meter = jobs.get(job_id, {}).get("meter")
        if meter is not None:
            meter.mark(key, state)

    async def _metered(job_id: str, kind: str, body, **fields) -> None:
        """The job body inside a metered run; the live meter stays on the job
        record, outside the public job fields."""
        job = jobs.get(job_id, {})
        started = job.get("started_at")
        with metered_run(kind, job.get("owner_id"), store=_store(), run_id=job_id,
                         aop_eval_id=job.get("aop_eval_id"),
                         queue_wait_s=(round(time.time() - started, 2) if started else None),
                         **fields) as meter:
            if job_id in jobs:
                jobs[job_id]["meter"] = meter
            meter.cancel_check = lambda: _cancelled(job_id)
            try:
                await body
            finally:
                meter.evaluation_id = jobs.get(job_id, {}).get("evaluation_id") or meter.evaluation_id
                meter.status = {"done": "done", "cancelled": "cancelled"}.get(
                    jobs.get(job_id, {}).get("status"), "failed")

    async def _run_ker_job(job_id: str, aop_eval_id: str, ker_id: str) -> None:
        await _metered(job_id, "ker_evaluation", _ker_job_body(job_id, aop_eval_id, ker_id),
                       ker_id=ker_id)

    async def _ker_job_body(job_id: str, aop_eval_id: str, ker_id: str) -> None:
        from backend.api.caller_key import CURRENT_API_KEY, CURRENT_MODEL, CURRENT_PRESET

        job = jobs.get(job_id, {})
        tokens = (CURRENT_API_KEY.set(job.get("api_key") or ""),
                  CURRENT_MODEL.set(job.get("model") or ""),
                  CURRENT_PRESET.set(job.get("preset") or ""))

        def progress(msg: str) -> None:
            jobs[job_id]["progress"].append(msg)

        try:
            jobs[job_id]["status"] = "running"
            jobs[job_id]["progress"].append(f"[STEP] ker-{ker_id} running")
            _mark(job_id, f"ker-{ker_id}", "running")
            record = _record(aop_eval_id)
            link = record.link(ker_id)
            if link is None:
                raise LookupError(
                    f"AOP {record.aop_id} does not contain relationship {ker_id}")

            # Every relationship runs the pipeline POST /evaluate runs, under this
            # same job id, which is also what makes it cancellable on the same
            # control. An AOP-Wiki relationship is named by id; a user-authored
            # one is not in the snapshot, so it is passed as a spec.
            if run_ker is None:
                raise RuntimeError(
                    "No KER pipeline is wired into this router.")
            if link.origin is AuthoredOrigin.USER:
                spec = orch.custom_ker_spec(record, link)
            else:
                _, record, link = orch.begin_ker_in_aop(
                    aop_eval_id, ker_id, store=_store(), progress_cb=progress,
                    cancel_check=lambda: _cancelled(job_id))
                spec = {"ker_id": ker_id} if link.status is LinkStatus.RUNNING else None
            if spec is not None:
                evaluation_id = await run_ker(job_id, spec)
                if _cancelled(job_id) or not evaluation_id:
                    record = orch.attach_ker_evaluation(
                        aop_eval_id, ker_id, None, store=_store(),
                        cancelled=_cancelled(job_id),
                        error=jobs.get(job_id, {}).get("error") or "")
                else:
                    record = orch.attach_ker_evaluation(
                        aop_eval_id, ker_id, str(evaluation_id), store=_store())

            link = record.link(ker_id)
            if link is not None and link.status is LinkStatus.CANCELLED:
                raise JobCancelled()
            if link is not None and link.status is LinkStatus.FAILED:
                raise RuntimeError(link.error or "the relationship could not be assessed")
            jobs[job_id]["evaluation_id"] = link.evaluation_id if link else None
            jobs[job_id]["progress"].append(f"[STEP] ker-{ker_id} done")
            _mark(job_id, f"ker-{ker_id}", "done")
            # A stop that arrived after the engine saved its work keeps that work;
            # the job just does not claim "done" over the user's cancel.
            if not _cancelled(job_id):
                jobs[job_id]["status"] = "done"
        except JobCancelled:
            # The link already carries the cancelled status; the job says so too,
            # and the progress log carries the marker the stream and the session
            # log are read for.
            jobs[job_id]["status"] = "cancelled"
            jobs[job_id]["error"] = None
            jobs[job_id]["progress"].append(
                f"[CANCELLED] KER {ker_id} stopped at the user's request \u2014 no "
                f"further model or retrieval calls were made, and no assessment was "
                f"stored.")
            log.info("AOP KER job %s cancelled by the user", job_id)
        except Exception as exc:
            log.exception("AOP KER job %s failed", job_id)
            jobs[job_id]["status"] = "error"
            jobs[job_id]["error"] = str(exc)
        finally:
            CURRENT_API_KEY.reset(tokens[0])
            CURRENT_MODEL.reset(tokens[1])
            CURRENT_PRESET.reset(tokens[2])

    async def _run_derive_job(job_id: str, aop_eval_id: str) -> None:
        await _metered(job_id, "aop_derive", _derive_job_body(job_id, aop_eval_id))

    async def _derive_job_body(job_id: str, aop_eval_id: str) -> None:
        from backend.api.caller_key import CURRENT_API_KEY, CURRENT_MODEL, CURRENT_PRESET

        job = jobs.get(job_id, {})
        tokens = (CURRENT_API_KEY.set(job.get("api_key") or ""),
                  CURRENT_MODEL.set(job.get("model") or ""),
                  CURRENT_PRESET.set(job.get("preset") or ""))

        def progress(msg: str) -> None:
            jobs[job_id]["progress"].append(msg)

        try:
            jobs[job_id]["status"] = "running"
            jobs[job_id]["progress"].append("[STEP] aop-derive running")
            _mark(job_id, "aop-derive", "running")
            record = _record(aop_eval_id)
            store = _store()
            client = _llm_client()
            from backend.assessment.essentiality import (
                LiveEssentialityCollector,
                make_llm_rater,
            )
            from backend.assessment.topic_engine import _llm_json
            from backend.retrieval.fulltext_cache import workspace_for

            article_types = job.get("article_types")
            progress("Essentiality publication types: "
                     + (", ".join(article_types) if article_types else "all"))
            collector = LiveEssentialityCollector(
                store=store, client=client, progress_cb=progress,
                article_types=article_types,
                cache=workspace_for(jobs[job_id].get("session_digest"),
                                    jobs[job_id].get("owner_id")))
            record = await asyncio.to_thread(
                orch.derive_aop_assessment,
                record, store=store,
                llm_json=lambda prompt: _llm_json(client, prompt),
                essentiality_collector=collector,
                essentiality_rater=make_llm_rater(client),
                progress_cb=progress,
                cancel_check=lambda: _cancelled(job_id))
            record.essentiality.queries_issued = dict(collector.queries)
            if _cancelled(job_id):          # nothing is written after a stop
                raise JobCancelled()
            AopStore(store).save(record)
            jobs[job_id]["evaluation_id"] = record.id
            jobs[job_id]["progress"].append("[STEP] aop-derive done")
            _mark(job_id, "aop-derive", "done")
            if not _cancelled(job_id):      # a late stop does not become "done"
                jobs[job_id]["status"] = "done"
        except JobCancelled:
            # The derivation writes nothing on the way out, so the stored record
            # keeps whatever §4 block it had before the recompute started.
            jobs[job_id]["status"] = "cancelled"
            jobs[job_id]["error"] = None
            jobs[job_id]["progress"].append(
                "[CANCELLED] The AOP-level derivation stopped at the user's request "
                "\u2014 nothing was written, so the stored assessment is unchanged.")
            log.info("AOP derivation job %s cancelled by the user", job_id)
        except Exception as exc:
            log.exception("AOP derivation job %s failed", job_id)
            jobs[job_id]["status"] = "error"
            jobs[job_id]["error"] = str(exc)
        finally:
            CURRENT_API_KEY.reset(tokens[0])
            CURRENT_MODEL.reset(tokens[1])
            CURRENT_PRESET.reset(tokens[2])

    return router


def _llm_client():
    """The model client for an AOP job, or None when no key is configured.

    None is not an error here: the derivation still runs, every section records
    that its call did not complete, and the record says so — which is a better
    outcome than a 500 that leaves the AOP with no §4 block at all.
    """
    try:
        from backend.api.caller_key import CURRENT_API_KEY
        from backend.llm_provider import api_key as provider_key
        from backend.llm_provider import make_client

        key = CURRENT_API_KEY.get() or provider_key()
        return make_client(key) if key else None
    except Exception as exc:   # noqa: BLE001
        log.warning("AOP job: could not build an LLM client: %s", exc)
        return None
