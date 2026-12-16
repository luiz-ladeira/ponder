"""
NM-07: the catalogue's read-only API.

"Read-only first" is the plan's own instruction, and it is the right order for
a reason beyond caution: until the catalogue can be READ, nobody can see what
curation would be curating. Every route here is a GET.

The router is built by a factory over the application's store, following
``backend/api/aop_routes.py``: importing ``backend.api.app`` from here would be
circular, and injection is what lets the tests drive the routes offline.

What the routes will NOT do, and the reason:

* no route returns a row above its effective authority. The filter is applied
  in the route, not left to the caller, because a caller that forgets it
  publishes a model's draft as a curated fact (NM-10).
* no route returns a verdict, a rating or a score. The catalogue stays out of
  weight-of-evidence (NM-08), and a route that joined the two would put it back
  in by the side door.
"""

from __future__ import annotations

from typing import Callable

from fastapi import APIRouter, HTTPException

from backend.catalogue import authority as auth
from backend.catalogue import methods as m
from backend.catalogue import seed_methods2aop as seed
from backend.catalogue import sources as src

#: The authority floor every read route applies unless the caller asks for a
#: weaker one AND is allowed to.
DEFAULT_FLOOR = "ponder_proposed"


def make_catalogue_router(get_store: Callable[[], object],
                          current_caller=None) -> APIRouter:
    """Build the catalogue router over the application's live store."""
    router = APIRouter(prefix="/catalogue", tags=["catalogue"])

    def _conn():
        store = get_store()
        if store is None:
            raise HTTPException(503, "The database is not open yet.")
        return store.conn

    @router.get("/fields")
    def list_fields():
        """The Methods2AOP field list, as the curation screen asks for it."""
        conn = _conn()
        rows = conn.execute(
            "SELECT field_group, field_name, study_scope, ontology, ontology_iri, "
            "tier, example_input FROM m2a_field ORDER BY field_group, field_name"
        ).fetchall()
        keys = ("field_group", "field_name", "study_scope", "ontology",
                "ontology_iri", "tier", "example_input")
        # CC BY 4.0 asks for credit, not for a licence identifier. A consumer
        # given only {"licence": "CC-BY-4.0"} has to go and find out who to
        # credit; the attribution string the record itself requires is in
        # MANIFEST.json, so it travels with the data.
        try:
            attribution = seed.manifest()["attribution"]
        except (OSError, KeyError, ValueError):
            attribution = seed.SOURCE.get("attribution", "")
        return {"fields": [dict(zip(keys, r)) for r in rows],
                "source": seed.SOURCE["doi"], "licence": seed.SOURCE["licence"],
                "licence_url": "https://creativecommons.org/licenses/by/4.0/",
                "attribution": attribution}

    @router.get("/seed-status")
    def seed_status():
        """Whether the Methods2AOP seed has run, and whether its data is intact.

        An operator could otherwise only answer "is the catalogue empty, and
        why" by opening a shell. The three things that go wrong are: the seed
        never ran (every count zero), the derived TSVs are missing (digests
        absent), or they were edited (digests present and wrong) — and this
        tells them apart. Read-only, like the rest of this module.
        """
        conn = _conn()
        try:
            digests = seed.verify_digests()
            info = seed.manifest()
            man = {"record": info["record"], "licence": info["licence"],
                   "upstream_sha256": info["upstream_file"]["sha256"],
                   "accessed": info["accessed"]}
        except (OSError, KeyError, ValueError) as exc:
            digests, man = {}, {"error": str(exc)}
        return {
            "census": seed.census(conn),
            "manifest": man,
            "digests": digests,
            "digests_match": bool(digests) and all(digests.values()),
            "duplicate_keys": [list(k) for k in seed.duplicate_keys()],
        }

    @router.get("/methods")
    def list_methods(authority_floor: str = DEFAULT_FLOOR, limit: int = 100,
                     offset: int = 0):
        conn = _conn()
        if limit > 500:
            raise HTTPException(400, "limit is capped at 500 rows per page.")
        ids = conn.execute(
            "SELECT id FROM catalogue_method ORDER BY public_id LIMIT ? OFFSET ?",
            [limit, offset]).fetchall()
        rows = [m.read_method(conn, i[0]) for i in ids]
        return {"methods": auth.filter_exportable(rows, floor=authority_floor),
                "limit": limit, "offset": offset}

    @router.get("/methods/{method_id}")
    def read_one(method_id: str, authority_floor: str = DEFAULT_FLOOR):
        conn = _conn()
        row = m.read_method(conn, method_id)
        if row is None:
            raise HTTPException(404, f"No method {method_id}.")
        visible = auth.filter_exportable([row], floor=authority_floor)
        if not visible:
            raise HTTPException(
                403, "This row is below the requested authority floor; it is a "
                     "draft nobody has confirmed.")
        return {"method": visible[0],
                "missing_required": m.missing_required(conn, method_id),
                "test_systems": m.test_systems_of(conn, method_id),
                "references": m.refs_of(conn, method_id),
                "key_events": [o["ke_id"] for o in _links(conn, method_id)],
                "provenance": m.provenance_of(conn, "catalogue_method", method_id)}

    def _links(conn, method_id: str) -> list[dict]:
        rows = conn.execute(
            "SELECT ke_id, relation, polarity, relevance, status FROM method_ke_link "
            "WHERE method_id=? ORDER BY ke_id", [method_id]).fetchall()
        keys = ("ke_id", "relation", "polarity", "relevance", "status")
        return [dict(zip(keys, r)) for r in rows]

    @router.get("/key-events/{ke_id}/methods")
    def methods_for_key_event(ke_id: str, polarity: str | None = None,
                              relevance: str | None = None,
                              authority_floor: str = DEFAULT_FLOOR):
        """"Methods for this key event", with NM-04's filters."""
        conn = _conn()
        try:
            rows = m.methods_for_ke(conn, ke_id, polarity=polarity,
                                    relevance=relevance,
                                    authority_floor=authority_floor)
        except m.UnknownTerm as exc:
            raise HTTPException(400, str(exc)) from None
        return {"key_event": ke_id, "methods": rows,
                "census": m.polarity_census(conn, ke_id)}

    @router.get("/sources")
    def list_sources():
        conn = _conn()
        return {"sources": src.all_sources(conn),
                "licence_audit": src.licence_audit(conn)}

    return router
