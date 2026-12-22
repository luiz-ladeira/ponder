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
from backend.api.caller_key import require_run_key
from backend.sources.aopwiki import AdjacencyMissing, AopStructureUnavailable, fetch_aop
from backend.models.aop import AopEvaluationRecord, AuthoredOrigin, LinkStatus
from backend.run_usage import metered_run
from backend.store.aop_db import AopStore
from backend.store.authored_db import VersionConflict

log = logging.getLogger(__name__)


class AopEvaluateRequest(BaseModel):
    aop_id: str
    force_new: bool = False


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


class OverviewRequest(BaseModel):
    """The overview fields a user writes by hand. ``None`` leaves a field alone."""
    development_strategy: str | None = None


class KePosition(BaseModel):
    ke_id: str
    col: int
    row: int


class LayoutRequest(BaseModel):
    positions: list[KePosition] = Field(default_factory=list)


class TermIn(BaseModel):
    ontology: str = Field(max_length=40)
    curie: str = Field(max_length=100)


class KeAnnotationsRequest(BaseModel):
    """Annotations only: no title, description or other textual content.

    A field that is left out is left alone; an empty string clears a level or a
    term. ``terms`` is the complete set of ontology-term annotations wanted.
    """
    level: str | None = None
    organ_term: str | None = None
    cell_term: str | None = None
    terms: list[TermIn] | None = None


class AopOverrideRequest(BaseModel):
    """Override of the AOP's one rated topic (§4B essentiality). No reviewer
    field: the reviewer is the signed-in caller."""
    rating: str             # High | Moderate | Low | Not Specified
    rationale: str


class _KeEntryWriter:
    """Writes a key event's annotation edits to the key event's own entry.

    An AOP-Wiki key event has no editable record of its own, so its entry is the
    shared ``entity_term`` rows (read by every AOP that uses the event) and the
    structure of its stored key-event assessments, which the KE workspace reads.
    An authored key event is edited through the authored store, which makes a new
    version. Ontology-term annotations go to the project item annotations of the
    key event, in the first project that holds this AOP.
    """

    def __init__(self, store, record, ke, request: Request) -> None:
        self.store, self.record, self.ke = store, record, ke
        self.caller = getattr(request.state, "caller", None)
        self.authored = bool(ke.authored_id)
        self.entry_id = ke.authored_id or ke.aopwiki_ke_id or ""

    def _project_ids(self) -> list[str]:
        from backend.store import entities_db
        return entities_db.projects_of_item(self.store.conn, "aop_eval", self.record.id)

    def check(self) -> None:
        """The caller must be able to see an authored entry before editing it."""
        if not self.authored:
            return
        from backend.store import entities_db
        mine = (self.store.visible_project_ids(self.caller)
                if self.caller is not None else None)
        holders = entities_db.projects_of_item(
            self.store.conn, "authored_ke", self.ke.authored_id)
        if mine is not None and not set(holders) & set(mine):
            raise LookupError(f"Key event {self.ke.id} was not found in your projects.")

    def validated_terms(self, terms: list[TermIn]) -> list[dict]:
        """Each term resolved against a loaded ontology subset, or a ValueError."""
        from backend import annotators
        from backend.ontology import term_validator as tv

        if terms and not self.entry_id:
            raise ValueError("This key event has no entry of its own, so it "
                             "cannot hold term annotations.")
        out = []
        for t in terms:
            try:
                ontology = annotators.canonical_prefix(t.ontology)
                term = tv.validate_term(self.store.conn, "annotation", t.curie,
                                        source=f"annotator:{annotators.ANNOTATOR}")
            except (annotators.UnknownPrefix, tv.UnknownTermId, tv.WrongOntology) as exc:
                raise ValueError(str(exc)) from None
            if not term["mapped"] or term["ontology"] != ontology or term["obsolete"]:
                raise ValueError(
                    f"{t.curie!r} is not a current {ontology} term in a loaded subset.")
            out.append(term)
        return out

    def write(self, sent: dict, terms: list[dict] | None, by: str) -> None:
        if not self.entry_id:           # a key event local to this AOP: nothing else to write
            return
        if sent:
            (self._write_authored if self.authored else self._write_wiki)(sent, by)
        if terms is not None:
            self._write_terms(terms, by)

    # an authored key event: a new version, the AOP then rests on it
    def _write_authored(self, sent: dict, by: str) -> None:
        from backend.store.authored_db import AuthoredStore, NotFound

        authored = AuthoredStore(self.store)
        try:
            current = authored.get(self.ke.authored_id)
            payload = current["payload"]
            structure = payload["structure"]
            if "level" in sent:
                structure["biological_organization_level"] = (sent["level"] or "").strip() or None
            for key in ("organ_term", "cell_term"):
                if key in sent:
                    name = (sent[key] or "").strip()
                    held = structure.get(key) or {}
                    structure[key] = (None if not name else
                                      held if held.get("name") == name else {"name": name})
            updated = authored.update(
                self.ke.authored_id, payload=payload, if_match=current["etag"], by=by,
                change_note="annotations edited from an AOP")
        except NotFound as exc:
            raise LookupError(str(exc)) from exc
        self.ke.authored_version = int(updated["version"])

    # an AOP-Wiki key event: shared rows, and the structure the KE workspace reads
    def _write_wiki(self, sent: dict, by: str) -> None:
        from datetime import datetime, timezone

        from backend.assessment.ke_topics import policy_for
        from backend.models.ke import KeFieldValue
        from backend.models.xsd_types import BiologicalOrganizationLevel, BiologicalTermRef
        from backend.store import annotations_db as adb
        from backend.store.ke_db import KeStore

        conn = self.store.conn
        adb.ensure_annotation_tables(conn)
        fields = {"level": "biological_organization_level",
                  "organ_term": "organ_term", "cell_term": "cell_term"}
        for key in sent:
            value = (sent[key] or "").strip()
            conn.execute("DELETE FROM entity_term WHERE entity_kind='key_event' "
                         "AND entity_id=? AND field=?", [self.entry_id, key])
            if value:
                conn.execute(
                    "INSERT INTO entity_term (entity_kind, entity_id, field, curie, "
                    "iri, label, ontology, release_id, free_text, mapped, source, "
                    "recorded_at, annotated_by) VALUES "
                    "('key_event',?,?,NULL,NULL,?,'',NULL,?,FALSE,'curator:aop-annotation',?,?)",
                    [self.entry_id, key, value, value, datetime.now(timezone.utc), by])
        ke_store = KeStore(self.store)
        for (eval_id,) in conn.execute(
                "SELECT id FROM ke_evaluations WHERE ke_id=?",
                [self.entry_id]).fetchall():
            rec = ke_store.get(eval_id)
            if rec is None:
                continue
            for key in sent:
                value = (sent[key] or "").strip()
                if key == "level":
                    rec.structure.biological_organization_level = (
                        BiologicalOrganizationLevel(value) if value else None)
                else:
                    held = getattr(rec.structure, key)
                    setattr(rec.structure, key,
                            None if not value else
                            held if held is not None and held.name == value
                            else BiologicalTermRef(name=value))
                name = fields[key]
                rec.fields[name] = KeFieldValue(
                    field=name, text=value, policy=policy_for(name),
                    authored_by=by, author_kind="user")
            ke_store.save(rec)

    def _write_terms(self, terms: list[dict], by: str) -> None:
        from backend import annotators
        from backend.store import annotations_db as adb

        projects = self._project_ids()
        if not projects:
            raise ValueError("This AOP is in no project, so its key event "
                             "cannot hold term annotations.")
        pid, conn = projects[0], self.store.conn
        wanted = {t["curie"] for t in terms}
        for held in adb.list_item_terms(conn, pid, "ke", self.entry_id):
            if held["curie"] not in wanted:
                adb.remove_item_term(conn, pid, "ke", self.entry_id, held["curie"])
        for term in terms:
            adb.add_item_term(conn, pid, "ke", self.entry_id, term,
                              annotators.ANNOTATOR, by)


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

    def _existing_evaluation_id(request: Request, ker_id: str) -> str | None:
        """The newest evaluation of this KER the caller may open, or None.

        The AOP link points at the evaluation made inside this AOP; this is the
        one a New KER assessment, or an earlier standalone run, left behind.
        """
        from backend.store.entity_ids import equivalent_ids

        store = _store()
        caller = getattr(request.state, "caller", None)
        forms = equivalent_ids(store.conn, ker_id) or [ker_id]
        marks = ",".join("?" * len(forms))
        sql = f"SELECT id FROM evaluations WHERE ker_id IN ({marks})"
        args: list = list(forms)
        pids = store.visible_project_ids(caller) if caller is not None else None
        if pids is not None:
            if not pids:
                return None
            sql += (" AND id IN (SELECT evaluation_id FROM evaluation_projects "
                    f"WHERE project_id IN ({','.join('?' * len(pids))}))")
            args += pids
        row = store.conn.execute(sql + " ORDER BY version DESC LIMIT 1", args).fetchone()
        return row[0] if row else None

    @router.get("/aop/{aop_eval_id}")
    async def get_aop_evaluation(aop_eval_id: str, request: Request):
        record = _record(aop_eval_id)
        payload = record.api_payload()
        payload["level_ladder"] = orch.level_ladder_payload()
        for link in payload["ker_links"]:
            link["existing_evaluation_id"] = _existing_evaluation_id(
                request, link["ker_id"])
        from backend.assessment.reference_lists import attach_references
        return attach_references(payload, "aop", record,
                                 _children_by_evaluation(record).values())

    # ── overview, development strategy, layout, annotations ───────────────────

    def _children_by_evaluation(record) -> dict:
        store = _store()
        out = {}
        for link in record.ker_links:
            if link.evaluation_id:
                child = store.get_evaluation(link.evaluation_id)
                if child is not None:
                    out[link.evaluation_id] = child
        return out

    @router.put("/aop/{aop_eval_id}/overview")
    async def put_overview(aop_eval_id: str, req: OverviewRequest, request: Request):
        """Save the overview text the user wrote. It is stored as the user's."""
        from backend.agent import aop_completion as ac

        record = _record(aop_eval_id)
        if req.development_strategy is not None:
            ac.write_development_strategy(
                record, req.development_strategy, author_kind="user",
                authored_by=_placed_by(request))
        _aop_store().save(record)
        return record.api_payload()

    @router.post("/aop/{aop_eval_id}/development-strategy/draft")
    async def draft_development_strategy(aop_eval_id: str, request: Request):
        """One model call that drafts the Context and Strategy text from the
        child KER assessments. 409 until every relationship is assessed.

        The draft is stored in ``development_strategy`` and labelled
        ``model_draft``; the user edits it with ``PUT /aop/{id}/overview``.
        """
        from backend.assessment.topic_engine import _llm_json

        record = _record(aop_eval_id)
        children = _children_by_evaluation(record)
        client = _llm_client()
        if client is None:
            raise HTTPException(400, "No model key is configured, so nothing "
                                     "can be drafted.")
        try:
            text = await asyncio.to_thread(
                orch.draft_development_strategy, record, children,
                llm_json=lambda prompt: _llm_json(client, prompt),
                authored_by=_placed_by(request), store=_store())
        except orch.NotAllAssessed as exc:
            raise HTTPException(409, str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(502, str(exc)) from exc
        return {"development_strategy": text,
                "development_strategy_origin": record.development_strategy_origin}

    @router.put("/aop/{aop_eval_id}/layout")
    async def put_layout(aop_eval_id: str, req: LayoutRequest):
        """Where the user put key event cards on the lane grid. Layout only: it
        never records a level placement."""
        record = _record(aop_eval_id)
        try:
            record = orch.apply_layout(
                record, [p.model_dump() for p in req.positions], store=_store())
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return record.api_payload()

    @router.put("/aop/{aop_eval_id}/ke/{ke_id}/annotations")
    async def put_ke_annotations(aop_eval_id: str, ke_id: str,
                                 req: KeAnnotationsRequest, request: Request):
        """Edit a key event's annotations (level, organ term, cell term,
        ontology terms), in this AOP and in the key event's own entry."""
        record = _record(aop_eval_id)
        ke = record.ke(ke_id)
        if ke is None:
            raise HTTPException(404, f"AOP {record.aop_id} has no key event {ke_id}")
        sent = req.model_dump(exclude_unset=True, exclude={"terms"})
        by = _placed_by(request)
        store = _store()
        try:
            entry = _KeEntryWriter(store, record, ke, request)
            entry.check()                       # refuses before anything is written
            terms = (None if req.terms is None
                     else entry.validated_terms(req.terms))
            record = orch.apply_ke_annotations(record, ke_id, sent, placed_by=by,
                                               persist=False)
            entry.write(sent, terms, by)
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc
        except VersionConflict as exc:
            raise HTTPException(409, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        _aop_store().save(record)
        return record.api_payload()

    # ── essentiality extraction, only when the user asks ──────────────────────

    @router.post("/aop/{aop_eval_id}/essentiality/extract")
    async def extract_essentiality(aop_eval_id: str, bg: BackgroundTasks):
        """Start the user-triggered extraction of essentiality statements from
        the KER assessments' papers. Nothing else ever runs it."""
        _record(aop_eval_id)
        require_run_key()
        job_id = str(uuid.uuid4())
        jobs[job_id] = {"status": "queued", "progress": [], "evaluation_id": None,
                        "aop_eval_id": aop_eval_id, "error": None, "cancelled": False}
        from backend.api.caller_key import (
            CURRENT_API_KEY, CURRENT_MODEL, CURRENT_PRESET,
        )
        jobs[job_id]["api_key"] = CURRENT_API_KEY.get()
        jobs[job_id]["model"] = CURRENT_MODEL.get()
        jobs[job_id]["preset"] = CURRENT_PRESET.get()
        bg.add_task(_run_extract_job, job_id, aop_eval_id)
        return {"job_id": job_id, "status": "queued"}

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
        require_run_key()
        job_id = str(uuid.uuid4())
        jobs[job_id] = {"status": "queued", "progress": [source_notice] if source_notice else [],
                        "evaluation_id": None,
                        "aop_eval_id": aop_eval_id, "ker_id": ker_id,
                        "project_id": project_id,
                        "error": None, "cancelled": False}
        # Read in the request context, as the KER route does: a background task
        # runs after the response, outside it.
        from backend.api.caller_key import (
            CURRENT_API_KEY, CURRENT_MODEL, CURRENT_PRESET,
        )
        jobs[job_id]["api_key"] = CURRENT_API_KEY.get()
        jobs[job_id]["model"] = CURRENT_MODEL.get()
        jobs[job_id]["preset"] = CURRENT_PRESET.get()
        bg.add_task(_run_ker_job, job_id, aop_eval_id, ker_id)
        return {"job_id": job_id, "status": "queued"}

    # ── (re)derive the AOP-level assessment ───────────────────────────────────

    @router.post("/aop/{aop_eval_id}/assess")
    async def assess_aop(aop_eval_id: str, bg: BackgroundTasks):
        _record(aop_eval_id)
        require_run_key()
        job_id = str(uuid.uuid4())
        jobs[job_id] = {"status": "queued", "progress": [], "evaluation_id": None,
                        "aop_eval_id": aop_eval_id, "error": None, "cancelled": False}
        from backend.api.caller_key import (
            CURRENT_API_KEY, CURRENT_MODEL, CURRENT_PRESET,
        )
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
            render_progress_log("AOP", f"AOP {record.aop_id}: {record.title}", record,
                                _children(record)),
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
            from backend.assessment.essentiality import make_llm_rater
            from backend.assessment.topic_engine import _llm_json

            # No retrieval here: the derivation reads the KER results and the
            # essentiality evidence already stored on the record.
            record = await asyncio.to_thread(
                orch.derive_aop_assessment,
                record, store=store,
                llm_json=lambda prompt: _llm_json(client, prompt),
                essentiality_rater=make_llm_rater(client),
                progress_cb=progress,
                cancel_check=lambda: _cancelled(job_id))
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

    async def _run_extract_job(job_id: str, aop_eval_id: str) -> None:
        await _metered(job_id, "aop_essentiality_extract",
                       _extract_job_body(job_id, aop_eval_id))

    async def _extract_job_body(job_id: str, aop_eval_id: str) -> None:
        """The user-triggered essentiality extraction.

        Reads the papers the child KER assessments cite (session cache first,
        re-fetched by PMCID only when not cached) and makes one model call per
        key event. The verified rows and their statements are stored on
        ``record.essentiality`` (evidence and statements), where the grounding
        and validation machinery finds them. The confidence call is not remade
        here: a recompute does that over the stored evidence.
        """
        from backend.api.caller_key import CURRENT_API_KEY, CURRENT_MODEL, CURRENT_PRESET

        job = jobs.get(job_id, {})
        tokens = (CURRENT_API_KEY.set(job.get("api_key") or ""),
                  CURRENT_MODEL.set(job.get("model") or ""),
                  CURRENT_PRESET.set(job.get("preset") or ""))

        def progress(msg: str) -> None:
            jobs[job_id]["progress"].append(msg)

        try:
            jobs[job_id]["status"] = "running"
            jobs[job_id]["progress"].append("[STEP] aop-essentiality running")
            _mark(job_id, "aop-essentiality", "running")
            record = _record(aop_eval_id)
            store = _store()
            client = _llm_client()
            if client is None:
                raise RuntimeError("No model key is configured, so essentiality "
                                   "statements cannot be extracted.")
            from backend.assessment.essentiality import KerEvidenceExtractor
            from backend.retrieval.fulltext_cache import workspace_for

            extractor = KerEvidenceExtractor(
                children=_children_by_evaluation(record), store=store, client=client,
                progress_cb=progress, cancel_check=lambda: _cancelled(job_id),
                cache=workspace_for(jobs[job_id].get("session_digest"),
                                    jobs[job_id].get("owner_id")))
            rows = await asyncio.to_thread(extractor, record)
            if _cancelled(job_id):          # nothing is written after a stop
                raise JobCancelled()
            record.essentiality.evidence = rows
            record.essentiality.statements = list(extractor.statements)
            record.essentiality.queries_issued = {}
            record.aop_topic_results["key_event_essentiality"] = (
                orch._essentiality_topic(record))
            record.progress_log.append(
                f"Essentiality statements extracted on the user's request: "
                f"{len(extractor.statements)} verified, from the papers the KER "
                f"assessments cite. Recompute the AOP to re-rate.")
            AopStore(store).save(record)
            jobs[job_id]["evaluation_id"] = record.id
            jobs[job_id]["progress"].append("[STEP] aop-essentiality done")
            _mark(job_id, "aop-essentiality", "done")
            if not _cancelled(job_id):
                jobs[job_id]["status"] = "done"
        except JobCancelled:
            jobs[job_id]["status"] = "cancelled"
            jobs[job_id]["error"] = None
            jobs[job_id]["progress"].append(
                "[CANCELLED] The essentiality extraction stopped at the user's "
                "request, so nothing was written.")
        except Exception as exc:
            log.exception("AOP essentiality extraction job %s failed", job_id)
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
        from backend.api.caller_key import llm_key
        from backend.llm_provider import make_client

        key = llm_key()
        return make_client(key) if key else None
    except Exception as exc:   # noqa: BLE001
        log.warning("AOP job: could not build an LLM client: %s", exc)
        return None
