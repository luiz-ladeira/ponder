"""Delete and privacy state for a KER assessment, a key event assessment or an AOP.

    GET    /items/{kind}/{item_id}   the item's own level and what the caller may do
    DELETE /items/{kind}/{item_id}   delete that item, and only that item

``kind`` is ``evaluation`` (a KER assessment), ``ke_eval`` or ``aop_eval``. The
caller may delete when they are a tool administrator, the owner of a project
holding the item, or the person who made it (see ``item_removal.may_manage``).
Someone with no rights on any project holding it gets the same 404 as for an id
that does not exist. The levels are independent: see ``store/item_removal.py``.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from backend.store import accounts as acc
from backend.store import item_removal as removal


def make_item_router(get_store) -> APIRouter:
    router = APIRouter(tags=["items"])

    def _find(request: Request, kind: str, item_id: str) -> tuple[str, bool]:
        store = get_store()
        caller = request.state.caller
        row_id = removal.resolve(store, kind, item_id)
        if row_id is None:
            raise HTTPException(404, "Not found")
        member = any(store.rights_for(caller.user_id, p)
                     for p in removal.projects_of(store, kind, row_id))
        manage = removal.may_manage(store, caller, kind, row_id)
        if not (member or manage or caller.is_admin):
            raise HTTPException(404, "Not found")
        return row_id, manage

    @router.get("/items/{kind}/{item_id}")
    async def item_state(kind: str, item_id: str, request: Request):
        row_id, manage = _find(request, kind, item_id)
        return {"kind": kind, "id": row_id, "can_manage": manage,
                "visibility": removal.own_visibility(get_store(), kind, row_id)}

    @router.delete("/items/{kind}/{item_id}")
    async def delete_item(kind: str, item_id: str, request: Request):
        store = get_store()
        row_id, manage = _find(request, kind, item_id)
        if not manage:
            raise HTTPException(
                403, "Only a project owner or the person who made this can delete it.")
        removal.delete_item(store, kind, row_id)
        acc.record_audit(store.conn, actor=request.state.caller, action="item.delete",
                         subject_kind=kind, subject_id=row_id, field=None,
                         before=None, after=None)
        return {"ok": True, "deleted": row_id, "kind": kind}

    return router
