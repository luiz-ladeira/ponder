"""The authored key event and relationship API (NA-06, NA-07, NH-12, NH-04).

A factory, like ``aop_routes.make_aop_router``, for the same reason: the
handlers need the application's live store and loaded snapshot, and importing
``backend.api.app`` from here would be circular.

The shape of the surface is the task's:

    POST   /authored/ke                         create
    GET    /authored/ke/{authored_id}           read the current version
    PUT    /authored/ke/{authored_id}           edit \u2014 requires If-Match
    DELETE /authored/ke/{authored_id}           soft delete, refused while in use
    GET    /authored/ke/{authored_id}/versions  the version list
    GET    /authored/ke/{authored_id}/versions/{version}
    POST   /authored/ke/{authored_id}/fork

and the same seven for ``/authored/ker/{authored_ker_id}``.

**Why two path parameter names.** NA-05's middleware resolves a project from
whichever ``ITEM_PARAMS`` parameter a route carries, and that map sends
``authored_id`` to the ``authored_ke`` item kind. A relationship route reusing
``authored_id`` would be scoped against the wrong kind, find no row and refuse
its own author. ``authored_ker_id`` is therefore its own parameter and needs
one line in ``auth.ITEM_PARAMS``; the lane report carries that diff.

**``If-Match`` is required on PUT, not optional.** A missing precondition is
428 and a stale one is 409 (the task's number). An edit that overwrote
whatever was there would lose the other author's work silently, and silently
is the part that matters: the record afterwards is well-formed and nobody can
see what went missing.
"""
from __future__ import annotations

import logging
from collections.abc import Callable

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

from backend.models.authored import (
    AuthoredKeIn,
    AuthoredKerIn,
    build_ke_payload,
    build_ker_payload,
)
from backend.models.ke_components import (
    ComponentRejected,
    ComponentVocabulary,
    vocabulary_from_snapshot,
)
from backend.store.authored_db import (
    ITEM_KIND,
    AuthoredStore,
    EntityInUse,
    NotFound,
    PreconditionRequired,
    VersionConflict,
)

log = logging.getLogger(__name__)

_VOCAB_CACHE: dict[str, ComponentVocabulary] = {}


class ForkWikiRequest(BaseModel):
    """Which AOP-Wiki entity an edit is forking (NH-11).

    At module scope rather than inside the factory: FastAPI resolves a
    handler's annotations against the module namespace, and a model declared
    in a closure is read as a query parameter instead of a body.
    """
    wiki_id: str


def component_vocabulary(snapshot) -> ComponentVocabulary:
    """The pinned component vocabulary for the loaded release.

    Cached by release, because indexing it walks the whole snapshot and the
    editor asks for it on every keystroke in the picker. An installation with
    no snapshot loaded gets an empty vocabulary, which refuses every component
    rather than accepting unresolvable ones \u2014 the NH-12 rule, applied to the
    case where there is nothing to resolve against.
    """
    if snapshot is None:
        return ComponentVocabulary(release="")
    release = str(getattr(snapshot, "version", "") or id(snapshot))
    if release not in _VOCAB_CACHE:
        _VOCAB_CACHE[release] = vocabulary_from_snapshot(snapshot,
                                                         release=release)
    return _VOCAB_CACHE[release]


def make_authored_router(get_store: Callable[[], object],
                         get_snapshot: Callable[[], object] | None = None,
                         ) -> APIRouter:
    router = APIRouter()

    def _store():
        store = get_store()
        if store is None:
            raise HTTPException(503, "The database is not open yet.")
        return store

    def _authored() -> AuthoredStore:
        return AuthoredStore(_store())

    def _vocab() -> ComponentVocabulary:
        return component_vocabulary(get_snapshot() if get_snapshot else None)

    def _who(request: Request) -> str:
        # The caller's user id, never a name or e-mail (step 5): records carry
        # ids; members see names through the membership-checked lookup.
        caller = getattr(request.state, "caller", None)
        uid = (getattr(caller, "user_id", None) or "").strip()
        if not uid or uid.lower() == "anonymous":
            raise HTTPException(401, "Sign in to author.")
        return uid

    def _place_in_project(request: Request, kind: str, entity_id: str) -> None:
        """Put a new authored entity in the caller's active project (NA-05).

        Written to ``entities_db``'s stated interface. Until Phase 2 merges,
        the module is absent and this is a logged no-op: an authored entity
        that is in no project is refused by the middleware, which is the
        correct failure, and the alternative \u2014 inventing a second join
        table here \u2014 would have to be migrated away again.
        """
        try:
            from backend.store import entities_db
        except ImportError:
            log.info("entities_db absent; %s %s was not placed in a project",
                     kind, entity_id)
            return
        caller = getattr(request.state, "caller", None)
        store = _store()
        from backend.api.placement import project_for_new_item
        project_id = project_for_new_item(store, request)
        if not project_id:
            raise HTTPException(
                400, "Create or join a project first: a custom entity must "
                     "belong to one.")
        entities_db.add_item_to_project(
            store.conn, project_id=project_id, kind=ITEM_KIND[kind],
            item_id=entity_id, added_by=getattr(caller, "user_id", None))
        # Authored entities are always custom: private from the first row.
        from backend.api import visibility
        visibility.mark_private(store.conn, "authored_entities", entity_id)

    def _require_project(request: Request) -> None:
        """Refuse before anything is minted if the project is ambiguous.

        Checked first so a refused request leaves no orphan entity behind.
        """
        from backend.api.placement import project_for_new_item
        if not project_for_new_item(_store(), request):
            raise HTTPException(
                400, "Create or join a project first: a custom entity must "
                     "belong to one.")

    def _refuse(exc: Exception) -> HTTPException:
        if isinstance(exc, NotFound):
            return HTTPException(404, str(exc))
        if isinstance(exc, PreconditionRequired):
            return HTTPException(428, str(exc))
        if isinstance(exc, (VersionConflict, EntityInUse)):
            return HTTPException(409, str(exc))
        return HTTPException(422, str(exc))

    def _with_etag(response: Response, record: dict) -> dict:
        response.headers["ETag"] = record["etag"]
        return record

    # ── create ───────────────────────────────────────────────────────────

    @router.post("/authored/ke")
    async def create_ke(body: AuthoredKeIn, request: Request,
                        response: Response):
        _require_project(request)
        store = _authored()
        from backend.store.authored_db import mint_id

        entity_id = mint_id(store.conn, "ke")
        try:
            payload = build_ke_payload(entity_id, body, vocabulary=_vocab(),
                                       authored_by=_who(request))
        except (ComponentRejected, ValueError) as exc:
            raise HTTPException(422, str(exc)) from exc
        record = store.create(kind="ke", payload=payload, by=_who(request),
                              entity_id=entity_id)
        _place_in_project(request, "ke", entity_id)
        return _with_etag(response, record)

    @router.post("/authored/ker")
    async def create_ker(body: AuthoredKerIn, request: Request,
                         response: Response):
        _require_project(request)
        store = _authored()
        from backend.store.authored_db import mint_id

        entity_id = mint_id(store.conn, "ker")
        try:
            payload = build_ker_payload(entity_id, body,
                                        authored_by=_who(request))
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        record = store.create(kind="ker", payload=payload, by=_who(request),
                              entity_id=entity_id)
        _place_in_project(request, "ker", entity_id)
        return _with_etag(response, record)

    # ── read ─────────────────────────────────────────────────────────────

    @router.get("/authored")
    async def list_authored(request: Request, kind: str | None = None):
        """Every authored entity the caller may see.

        Filtered in the handler for the reason ``GET /aops`` is: a list route
        names no single resource, so the middleware has nothing to scope on,
        and returning the table would hand over the titles of work nobody has
        published.
        """
        store = _authored()
        caller = getattr(request.state, "caller", None)
        if getattr(caller, "is_admin", False):
            return {"authored": store.list(kind=kind)}
        try:
            from backend.store import entities_db
        except ImportError:
            return {"authored": store.list(kind=kind), "filtered": False}
        base = _store()
        pids = [p["id"] for p in base.list_projects(
            getattr(caller, "user_id", None))]
        visible: set[str] = set()
        for item_kind in ITEM_KIND.values():
            visible |= entities_db.items_in_projects(base.conn, item_kind, pids)
        return {"authored": [r for r in store.list(kind=kind)
                             if r["id"] in visible], "filtered": True}

    @router.get("/authored/ke/{authored_id}")
    async def get_ke(authored_id: str, response: Response):
        try:
            return _with_etag(response, _authored().get(authored_id))
        except NotFound as exc:
            raise _refuse(exc) from exc

    @router.get("/authored/ker/{authored_ker_id}")
    async def get_ker(authored_ker_id: str, response: Response):
        try:
            return _with_etag(response, _authored().get(authored_ker_id))
        except NotFound as exc:
            raise _refuse(exc) from exc

    @router.get("/authored/ke/{authored_id}/versions")
    async def ke_versions(authored_id: str):
        try:
            return {"id": authored_id, "versions": _authored().versions(authored_id)}
        except NotFound as exc:
            raise _refuse(exc) from exc

    @router.get("/authored/ker/{authored_ker_id}/versions")
    async def ker_versions(authored_ker_id: str):
        try:
            return {"id": authored_ker_id,
                    "versions": _authored().versions(authored_ker_id)}
        except NotFound as exc:
            raise _refuse(exc) from exc

    @router.get("/authored/ke/{authored_id}/versions/{version}")
    async def ke_version(authored_id: str, version: int):
        try:
            return _authored().get_version(authored_id, version)
        except NotFound as exc:
            raise _refuse(exc) from exc

    @router.get("/authored/ker/{authored_ker_id}/versions/{version}")
    async def ker_version(authored_ker_id: str, version: int):
        try:
            return _authored().get_version(authored_ker_id, version)
        except NotFound as exc:
            raise _refuse(exc) from exc

    # ── edit ─────────────────────────────────────────────────────────────

    def _if_match(request: Request) -> str | None:
        return request.headers.get("if-match")

    @router.put("/authored/ke/{authored_id}")
    async def update_ke(authored_id: str, body: AuthoredKeIn, request: Request,
                        response: Response):
        store = _authored()
        try:
            payload = build_ke_payload(authored_id, body, vocabulary=_vocab(),
                                       authored_by=_who(request))
        except (ComponentRejected, ValueError) as exc:
            raise HTTPException(422, str(exc)) from exc
        try:
            record = store.update(authored_id, payload=payload,
                                  if_match=_if_match(request),
                                  by=_who(request))
        except (NotFound, PreconditionRequired, VersionConflict) as exc:
            raise _refuse(exc) from exc
        return _with_etag(response, record)

    @router.put("/authored/ker/{authored_ker_id}")
    async def update_ker(authored_ker_id: str, body: AuthoredKerIn,
                         request: Request, response: Response):
        store = _authored()
        try:
            payload = build_ker_payload(authored_ker_id, body,
                                        authored_by=_who(request))
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        try:
            record = store.update(authored_ker_id, payload=payload,
                                  if_match=_if_match(request),
                                  by=_who(request))
        except (NotFound, PreconditionRequired, VersionConflict) as exc:
            raise _refuse(exc) from exc
        return _with_etag(response, record)

    # ── fork ─────────────────────────────────────────────────────────────

    @router.post("/authored/ke/{authored_id}/fork")
    async def fork_ke(authored_id: str, request: Request, response: Response):
        _require_project(request)
        try:
            record = _authored().fork(authored_id, by=_who(request))
        except NotFound as exc:
            raise _refuse(exc) from exc
        _place_in_project(request, "ke", record["id"])
        return _with_etag(response, record)

    @router.post("/authored/ker/{authored_ker_id}/fork")
    async def fork_ker(authored_ker_id: str, request: Request,
                       response: Response):
        _require_project(request)
        try:
            record = _authored().fork(authored_ker_id, by=_who(request))
        except NotFound as exc:
            raise _refuse(exc) from exc
        _place_in_project(request, "ker", record["id"])
        return _with_etag(response, record)

    # ── forking an AOP-Wiki entity on first edit (NH-11, OD-14) ─────────

    def _fork_wiki(kind: str, wiki_id: str, request: Request) -> dict:
        """Create the local entity that an edit of an AOP-Wiki entity becomes.

        Phase 3 built the fork itself (``backend.sources.forking``) and left
        the route that calls it open (its D3-08). This is that route. The
        snapshot structure is never modified: ``fork_*`` deep-copies before it
        re-identifies, and the test asserts the ingested object serialises
        byte-identically afterwards.

        Where that module is not present, the same re-identification is
        applied here and the response says which path produced it, so a fork
        made before the merge can be told from one made after it.
        """
        from backend.sources.aopwiki import fetch_ke, fetch_ker

        _require_project(request)
        snapshot = get_snapshot() if get_snapshot else None
        structure = (fetch_ke(wiki_id, snapshot) if kind == "ke"
                     else fetch_ker(wiki_id, snapshot))
        store = _authored()
        from backend.store.authored_db import mint_id

        local_id = mint_id(store.conn, kind)
        by = _who(request)
        try:
            from backend.sources import forking

            forked = (forking.fork_key_event(structure, local_id=local_id, by=by)
                      if kind == "ke"
                      else forking.fork_relationship(structure,
                                                     local_id=local_id, by=by))
            note = forking.fork_note(forked) or f"forked from {wiki_id}"
            path = "backend.sources.forking (NH-11)"
        except ImportError:
            forked = structure.model_copy(deep=True)
            forked.id = local_id
            forked.aop_wiki_id = None
            forked.source = "Other"
            forked.source_internal_id = local_id
            label = "Event" if kind == "ke" else "Relationship"
            note = (f"proposed revision of {label} {wiki_id} "
                    f"(snapshot {getattr(snapshot, 'version', 'not recorded')})")
            path = ("inline re-identification \u2014 NH-11's forking module is "
                    "not present in this build")
        payload = {"kind": kind, "structure": forked.model_dump(mode="json"),
                   "event_components": [], "authored_by": by,
                   "derived_from": str(wiki_id), "fork_note": note,
                   "forked_by_module": path}
        record = store.create(kind=kind, payload=payload, by=by,
                              derived_from=str(wiki_id), entity_id=local_id,
                              change_note=note)
        _place_in_project(request, kind, local_id)
        return record

    @router.post("/authored/ke/from-wiki")
    async def fork_wiki_ke(body: ForkWikiRequest, request: Request,
                           response: Response):
        try:
            return _with_etag(response, _fork_wiki("ke", body.wiki_id, request))
        except HTTPException:
            raise
        except Exception as exc:            # noqa: BLE001
            raise HTTPException(422, f"AOP-Wiki key event {body.wiki_id} could "
                                     f"not be read: {exc}") from exc

    @router.post("/authored/ker/from-wiki")
    async def fork_wiki_ker(body: ForkWikiRequest, request: Request,
                            response: Response):
        try:
            return _with_etag(response, _fork_wiki("ker", body.wiki_id, request))
        except HTTPException:
            raise
        except Exception as exc:            # noqa: BLE001
            raise HTTPException(422, f"AOP-Wiki relationship {body.wiki_id} "
                                     f"could not be read: {exc}") from exc

    # ── delete ───────────────────────────────────────────────────────────

    @router.delete("/authored/ke/{authored_id}")
    async def delete_ke(authored_id: str, request: Request):
        try:
            return _authored().soft_delete(authored_id, by=_who(request))
        except (NotFound, EntityInUse) as exc:
            raise _refuse(exc) from exc

    @router.delete("/authored/ker/{authored_ker_id}")
    async def delete_ker(authored_ker_id: str, request: Request):
        try:
            return _authored().soft_delete(authored_ker_id, by=_who(request))
        except (NotFound, EntityInUse) as exc:
            raise _refuse(exc) from exc

    # ── the component vocabulary the editor's pickers read (NH-12) ───────

    @router.get("/authored/components/vocabulary")
    async def components_vocabulary():
        """The action list and the sizes of the other two vocabularies.

        The actions travel in full because the editor's action control is a
        picker over a fixed list; processes and objects are searched rather
        than listed, so only their sizes are reported here.
        """
        vocab = _vocab()
        return {
            "release": vocab.release,
            "actions": [t.model_dump(mode="json") for t in vocab.actions()],
            "process_terms": vocab.size("process"),
            "object_terms": vocab.size("object"),
        }

    return router
