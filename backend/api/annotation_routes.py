"""Annotations on project items: notes and ontology terms (console step 5).

Both are scoped by the project in the path, so the middleware's membership
check (404 for a non-member) is the access rule, with two additions made here:

* reading is for MEMBERS only. A platform or public project lets a non-member
  read the assessment, but notes and term annotations are the team's working
  record, so a visibility-only reader gets the same 404 as a stranger;
* writing needs ``validate`` (the console's ``annotate`` action), and the
  author is always the authenticated caller, never a field of the body.

Items are addressed by Ponder id and kind (``aop`` | ``ker`` | ``ke``), the
ids the project summary shows, so a note survives a re-run of the assessment.
A note is user text: it is stored and shown as written, and reassessment treats
it as data (see ``annotators.context``).
"""
from __future__ import annotations

import re
from collections.abc import Callable

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from backend import annotators
from backend.ontology import term_validator as tv
from backend.store import annotations_db as adb

ITEM_KINDS = ("aop", "ker", "ke")
_ID = re.compile(r"^[A-Za-z0-9:._\-]{1,80}$")


class NoteBody(BaseModel):
    text: str = Field(min_length=1, max_length=adb.NOTE_MAX_CHARS)


class TermBody(BaseModel):
    ontology: str = Field(max_length=40)
    curie: str = Field(max_length=100)


def make_annotation_router(get_store: Callable[[], object]) -> APIRouter:
    router = APIRouter()

    def _conn():
        store = get_store()
        if store is None:
            raise HTTPException(503, "The database is not open yet.")
        return store

    def _item(request: Request, project_id: str, kind: str, item_id: str):
        """The store, after the checks every item route shares."""
        store = _conn()
        if getattr(request.state, "via_visibility", False):
            raise HTTPException(404, "Not found")     # not a member
        if kind not in ITEM_KINDS or not _ID.match(item_id):
            raise HTTPException(404, "Not found")
        if not store.conn.execute("SELECT 1 FROM projects WHERE id=?",
                                  [project_id]).fetchone():
            raise HTTPException(404, "Not found")
        return store

    base = "/projects/{project_id}/items/{kind}/{item_id}"

    # ── fixed ontology list and suggestions ────────────────────────────────
    @router.get("/annotate/ontologies")
    async def ontologies():
        return {"ontologies": annotators.list_ontologies(_conn().conn)}

    @router.get("/annotate/suggest")
    async def suggest(ontology: str, q: str = "", limit: int = 10):
        try:
            hits = annotators.suggest(_conn().conn, ontology, q, limit)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from None
        return {"ontology": ontology, "q": q, "suggestions": hits}

    # ── notes ──────────────────────────────────────────────────────────────
    @router.get(base + "/notes")
    async def list_notes(project_id: str, kind: str, item_id: str,
                         request: Request):
        store = _item(request, project_id, kind, item_id)
        return {"notes": adb.list_notes(store.conn, project_id, kind, item_id)}

    @router.post(base + "/notes", status_code=201)
    async def add_note(project_id: str, kind: str, item_id: str,
                       body: NoteBody, request: Request):
        store = _item(request, project_id, kind, item_id)
        return adb.add_note(store.conn, project_id, kind, item_id,
                            request.state.caller.user_id, body.text.strip())

    def _own_or_assess(store, request: Request, note: dict) -> None:
        """Edit or remove a note: its author, a full member or an administrator."""
        caller = request.state.caller
        if note["author_id"] == caller.user_id or caller.is_admin:
            return
        rights = getattr(request.state, "rights", None)
        if not (rights and caller.may("assess", [rights],
                                      store.capability_matrix())):
            raise HTTPException(403, "Only the author or a full-access member "
                                     "may change this note.")

    @router.put(base + "/notes/{note_id}")
    async def edit_note(project_id: str, kind: str, item_id: str,
                        note_id: str, body: NoteBody, request: Request):
        store = _item(request, project_id, kind, item_id)
        note = adb.get_note(store.conn, project_id, kind, item_id, note_id)
        if note is None:
            raise HTTPException(404, "Not found")
        _own_or_assess(store, request, note)
        return adb.update_note(store.conn, project_id, kind, item_id, note_id,
                               body.text.strip())

    @router.delete(base + "/notes/{note_id}")
    async def delete_note(project_id: str, kind: str, item_id: str,
                          note_id: str, request: Request):
        store = _item(request, project_id, kind, item_id)
        note = adb.get_note(store.conn, project_id, kind, item_id, note_id)
        if note is None:
            raise HTTPException(404, "Not found")
        _own_or_assess(store, request, note)
        adb.delete_note(store.conn, project_id, kind, item_id, note_id)
        return {"ok": True}

    # ── ontology-term annotations ──────────────────────────────────────────
    @router.get(base + "/terms")
    async def list_terms(project_id: str, kind: str, item_id: str,
                         request: Request):
        store = _item(request, project_id, kind, item_id)
        return {"terms": adb.list_item_terms(store.conn, project_id, kind,
                                             item_id)}

    @router.post(base + "/terms", status_code=201)
    async def add_term(project_id: str, kind: str, item_id: str,
                       body: TermBody, request: Request):
        store = _item(request, project_id, kind, item_id)
        try:
            ontology = annotators.canonical_prefix(body.ontology)
            term = tv.validate_term(store.conn, "annotation", body.curie,
                                    source=f"annotator:{annotators.ANNOTATOR}")
        except (annotators.UnknownPrefix, tv.UnknownTermId,
                tv.WrongOntology) as exc:
            raise HTTPException(422, str(exc)) from None
        if (not term["mapped"] or term["ontology"] != ontology
                or term["obsolete"]):
            raise HTTPException(
                422, f"{body.curie!r} is not a current {ontology} term in a "
                     "loaded subset.")
        return adb.add_item_term(store.conn, project_id, kind, item_id, term,
                                 annotators.ANNOTATOR,
                                 request.state.caller.user_id)

    @router.delete(base + "/terms/{curie}")
    async def remove_term(project_id: str, kind: str, item_id: str,
                          curie: str, request: Request):
        store = _item(request, project_id, kind, item_id)
        if not adb.remove_item_term(store.conn, project_id, kind, item_id,
                                    curie):
            raise HTTPException(404, "Not found")
        return {"ok": True}

    return router
