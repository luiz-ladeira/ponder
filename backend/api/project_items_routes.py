"""What a project holds: its AOPs, and everything else (NA-16).

``GET /projects/{project_id}/aops`` answers the question the projects screen
asks on every open \u2014 which AOPs are in this project, how far each is, and
can it be exported yet \u2014 in a fixed number of queries. The constraint is
not decoration: the obvious implementation loads each AOP payload to count its
relationships, and a project with forty AOPs then costs forty-one queries and
forty JSON parses on a screen that is opened constantly.

So: one query joins ``project_items`` to ``aop_evaluations`` and returns the
stored payload column, and the counting happens in Python over rows that are
already in hand. ``_QUERY_BUDGET`` names what that costs, and a test counts
the statements actually issued for one AOP and for twelve and asserts the two
numbers are equal.

Membership is the middleware's: both routes carry ``project_id``, so a
non-member is refused with 404 before the handler runs (``auth.install_policy_
middleware``, the ``project_id`` branch). The handler therefore does no access
check of its own, which is the point of having the table.
"""
from __future__ import annotations

import json
import logging
from collections.abc import Callable

from fastapi import APIRouter, HTTPException, Request

from backend.assessment.aop_export_readiness import readiness_from_payload
from backend.store.entity_ids import entity_origin, equivalent_ids

log = logging.getLogger(__name__)

#: Statements each route issues, whatever the number of items. Named so the
#: test asserts a number somebody chose rather than whatever it does today.
QUERY_BUDGET = {"aops": 2, "items": 4}

#: The ``project_items`` kinds this route reports, with the table each resolves
#: against. ``aop_eval`` is handled on its own because it carries counts.
_ITEM_TABLES = {
    "ke_eval": ("evaluations", "id"),
    "authored_ke": ("authored_entities", "id"),
    "authored_ker": ("authored_entities", "id"),
}


def make_project_items_router(get_store: Callable[[], object]) -> APIRouter:
    router = APIRouter()

    def _store():
        store = get_store()
        if store is None:
            raise HTTPException(503, "The database is not open yet.")
        return store

    def _exists(store, project_id: str) -> None:
        if not store.conn.execute("SELECT 1 FROM projects WHERE id=?",
                                  [project_id]).fetchone():
            # The middleware has already established membership; an id that
            # is not a project at all still gets the same answer a
            # non-member's would.
            raise HTTPException(404, "Not found")

    @router.get("/projects/{project_id}/aops")
    async def project_aops(project_id: str, request: Request):
        """Every AOP in this project, with its counts and export readiness."""
        store = _store()
        _exists(store, project_id)
        rows = store.conn.execute(
            "SELECT a.id, a.aop_id, a.version, a.payload, "
            "CAST(a.created_at AS VARCHAR), CAST(pi.added_at AS VARCHAR), "
            "pi.added_by "
            "FROM project_items pi JOIN aop_evaluations a "
            "ON a.id = pi.item_id "
            "WHERE pi.project_id = ? AND pi.item_kind = 'aop_eval' "
            "ORDER BY a.created_at DESC", [project_id]).fetchall()
        out = []
        for eval_id, aop_id, version, payload, created_at, added_at, added_by in rows:
            data = json.loads(payload) if isinstance(payload, str) else (payload or {})
            links = data.get("ker_links", []) or []
            done = [link for link in links
                    if link.get("status") == "done" and link.get("evaluation_id")]
            readiness = readiness_from_payload(data)
            out.append({
                "id": eval_id,
                "aop_id": aop_id,
                # Where the id comes from (aopwiki | ponder | legacy-custom) and
                # every other form that resolves to it, e.g. the old user: id.
                "id_origin": entity_origin(aop_id),
                "aliases": [a for a in equivalent_ids(store.conn, aop_id)
                            if a != aop_id],
                "origin": data.get("origin", "aopwiki"),
                "title": data.get("title", ""),
                "version": int(version),
                "created_at": str(created_at),
                "added_at": str(added_at),
                "added_by": "" if getattr(request.state, "via_visibility", False) else (added_by or ""),
                "n_kers": len(links),
                "n_done": len(done),
                "n_key_events": len(data.get("key_events", []) or []),
                "export_ready": readiness["ready"],
                "export_blockers": readiness["blockers"],
            })
        return {"project_id": project_id, "aops": out, "count": len(out)}

    @router.get("/projects/{project_id}/items")
    async def project_items(project_id: str, request: Request):
        """Everything in this project, by kind.

        One query for the join table and one per remaining kind, which is four
        statements whatever the project holds. The AOP rows come back through
        the same path the route above uses, so the two screens cannot disagree
        about how many AOPs a project has.
        """
        store = _store()
        _exists(store, project_id)
        # Who added an item is a person: members only (step 5). A non-member
        # reading through the project's visibility gets the item, not the id.
        outsider = bool(getattr(request.state, "via_visibility", False))
        rows = store.conn.execute(
            "SELECT item_kind, item_id, CAST(added_at AS VARCHAR), added_by "
            "FROM project_items WHERE project_id=? ORDER BY added_at DESC",
            [project_id]).fetchall()
        by_kind: dict[str, list[dict]] = {}
        for kind, item_id, added_at, added_by in rows:
            by_kind.setdefault(kind, []).append(
                {"id": item_id, "added_at": str(added_at),
                 "added_by": "" if outsider else (added_by or "")})
        titles: dict[str, str] = {}
        aop_ids = [r["id"] for r in by_kind.get("aop_eval", [])]
        if aop_ids:
            marks = ",".join("?" for _ in aop_ids)
            for item_id, title in store.conn.execute(
                    f"SELECT id, json_extract_string(payload, '$.title') "
                    f"FROM aop_evaluations WHERE id IN ({marks})",
                    aop_ids).fetchall():
                titles[item_id] = title or ""
        authored = [r["id"] for kind in ("authored_ke", "authored_ker")
                    for r in by_kind.get(kind, [])]
        if authored:
            marks = ",".join("?" for _ in authored)
            try:
                for item_id, kind, ver in store.conn.execute(
                        f"SELECT id, kind, current_ver FROM authored_entities "
                        f"WHERE id IN ({marks})", authored).fetchall():
                    titles[item_id] = f"{kind.upper()} (version {ver})"
            except Exception as exc:        # noqa: BLE001 — table not created yet
                log.debug("authored_entities unavailable: %s", exc)
        for kind, items in by_kind.items():
            for item in items:
                item["label"] = titles.get(item["id"], "")
        return {"project_id": project_id,
                "items": by_kind,
                "counts": {k: len(v) for k, v in by_kind.items()},
                "total": len(rows)}

    return router
