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

from fastapi import APIRouter, HTTPException, Request

from backend.catalogue import authority as auth
from backend.catalogue import methods as m
from backend.catalogue import scope
from backend.catalogue import seed_methods2aop as seed
from backend.catalogue import sources as src

#: The authority floor every read route applies unless the caller asks for a
#: weaker one AND is allowed to.
DEFAULT_FLOOR = "ponder_proposed"

#: The weakest floor, for a caller who may see drafts (D3: curators and above).
DRAFT_FLOOR = "ponder_llm_proposed"

#: Rights that may see draft rows. Phase 3 replaces this with the curation gate.
_DRAFT_RIGHTS = ("full", "curator")


def _links(conn, method_id: str) -> list[dict]:
    rows = conn.execute(
        "SELECT ke_id, relation, polarity, relevance, status, direction "
        "FROM method_ke_link WHERE method_id=? ORDER BY ke_id", [method_id]).fetchall()
    keys = ("ke_id", "relation", "polarity", "relevance", "status", "direction")
    return [dict(zip(keys, r)) for r in rows]


def _member_projects(request: Request, store) -> list[str] | None:
    """Projects the caller belongs to; ``None`` for an administrator (all).

    No caller means no membership: the safe reading is the cut quote.
    """
    caller = getattr(request.state, "caller", None)
    if caller is None:
        return []
    return store.visible_project_ids(caller)


def _may_see_drafts(request: Request, store) -> bool:
    caller = getattr(request.state, "caller", None)
    if caller is None:
        return False
    if getattr(caller, "is_admin", False):
        return True
    return any(p.get("rights") in _DRAFT_RIGHTS
               for p in store.list_projects(caller.user_id))


def _matches(row: dict, f: dict) -> bool:
    """The explorer's filters, applied to one row already scoped to its key events."""
    links = row["links"]
    if f.get("ke"):
        needle = f["ke"].strip().lower()
        if not any(needle == l["ke_id"] or needle in l["ke_title"].lower() for l in links):
            return False
    if f.get("level") and not any(l["ke_level"].lower() == f["level"].lower() for l in links):
        return False
    if f.get("method_kind") and row.get("method_kind") != f["method_kind"]:
        return False
    if f.get("study_type") and row.get("study_type") != f["study_type"]:
        return False
    if f.get("guideline") and not (row.get("test_guideline") or "").strip():
        return False
    if f.get("system"):
        needle = f["system"].strip().lower()
        haystack = [row.get("test_system") or ""] + [
            str(v) for ts in row["test_systems"] for k, v in ts.items()
            if k.endswith(("_text", "_label")) or k in ("label", "strain")]
        if not any(needle in (h or "").lower() for h in haystack):
            return False
    return True


def _scoped(conn, ke_scope: dict[str, dict], inside: set[str], *, floor: str,
            whole: bool = False) -> list[dict]:
    """Method rows linked to at least one key event of ``ke_scope``.

    ``whole`` is the platform administrator's reading: every catalogue row, with
    every link it has, whether or not a project has assessed the key event.

    A link to a key event nobody has assessed is dropped, and a method left with
    no link is dropped with it: the catalogue lists only assessed key events.
    ``inside`` is the subset of those key events the reader may read quotes for.
    """
    attribution = seed.attribution_lines()
    out = []
    for (method_id,) in conn.execute(
            "SELECT id FROM catalogue_method WHERE share_state<>'rejected' "
            "ORDER BY public_id").fetchall():
        row = m.read_method(conn, method_id)
        kept = auth.filter_exportable([row], floor=floor)
        if not kept:
            continue
        row = kept[0]
        links = []
        for link in _links(conn, method_id):
            if link["ke_id"] in ke_scope or whole:
                known = ke_scope.get(link["ke_id"], {})
                links.append(dict(link, ke_title=known.get("title", ""),
                                  ke_level=known.get("level", "")))
        if not links and not whole:
            continue
        row = scope.cut_quotes(conn, row, inside=whole or any(l["ke_id"] in inside for l in links))
        row["links"] = links
        row["source_licence"] = scope.source_licence_of(conn, method_id)
        row["test_systems"] = m.test_systems_of(conn, method_id)
        if row.get("seed_key"):
            row["attribution"] = attribution
        out.append(row)
    return out


def _facets(rows: list[dict]) -> dict:
    return {
        "levels": sorted({l["ke_level"] for r in rows for l in r["links"] if l["ke_level"]}),
        "method_kinds": sorted({r["method_kind"] for r in rows if r.get("method_kind")}),
        "study_types": sorted({r["study_type"] for r in rows if r.get("study_type")}),
    }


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
                "attribution": attribution,
                "adaptation": seed.attribution_lines()["adaptation"]}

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

    def _visible_kes(conn, request: Request) -> dict[str, dict]:
        """Key events assessed in a project the caller belongs to (everything for
        an administrator). Every read route lists these and no others."""
        return scope.assessed_kes(conn, _member_projects(request, get_store()))

    @router.get("/methods")
    def list_methods(request: Request, authority_floor: str = DEFAULT_FLOOR,
                     limit: int = 100, offset: int = 0):
        conn = _conn()
        if limit > 500:
            raise HTTPException(400, "limit is capped at 500 rows per page.")
        visible = list(_visible_kes(conn, request))
        if not visible:
            return {"methods": [], "limit": limit, "offset": offset}
        marks = ",".join("?" for _ in visible)
        ids = conn.execute(
            "SELECT id FROM catalogue_method WHERE id IN (SELECT method_id FROM "
            f"method_ke_link WHERE ke_id IN ({marks})) ORDER BY public_id "
            "LIMIT ? OFFSET ?", [*visible, limit, offset]).fetchall()
        rows = [m.read_method(conn, i[0]) for i in ids]
        # Every key event in scope is one of the caller's own projects (D1 C,
        # narrowed 2026-12-17), so the stored quote is theirs to read.
        kept = [scope.cut_quotes(conn, r, inside=True)
                for r in auth.filter_exportable(rows, floor=authority_floor)]
        return {"methods": kept, "limit": limit, "offset": offset}

    @router.get("/methods/{method_id}")
    def read_one(method_id: str, request: Request,
                 authority_floor: str = DEFAULT_FLOOR):
        conn = _conn()
        # The console links a method by its public id (PM…); the internal id
        # still resolves, as it always did.
        found = conn.execute("SELECT id FROM catalogue_method WHERE id=? OR public_id=?",
                             [method_id, method_id]).fetchone()
        row = m.read_method(conn, found[0]) if found else None
        if row is None:
            raise HTTPException(404, f"No method {method_id}.")
        method_id = row["id"]
        assessed = _visible_kes(conn, request)
        links = [dict(l, ke_title=assessed[l["ke_id"]]["title"],
                      ke_level=assessed[l["ke_id"]]["level"])
                 for l in _links(conn, method_id) if l["ke_id"] in assessed]
        if not links:
            # Not linked to a key event the caller's projects assessed: the
            # same answer as for a row that does not exist.
            raise HTTPException(404, f"No method {method_id}.")
        visible = auth.filter_exportable([row], floor=authority_floor)
        if not visible:
            raise HTTPException(
                403, "This row is below the requested authority floor; it is a "
                     "draft nobody has confirmed.")
        method = scope.cut_quotes(conn, visible[0], inside=True)
        if method.get("seed_key"):
            method["attribution"] = seed.attribution_lines()
        method["source_licence"] = scope.source_licence_of(conn, method_id)
        return {"method": method,
                "missing_required": m.missing_required(conn, method_id),
                "test_systems": m.test_systems_of(conn, method_id),
                "references": m.refs_of(conn, method_id),
                "key_events": [l["ke_id"] for l in links],
                # Links to key events that a project has assessed. A key event
                # nobody has assessed is not listed by the catalogue.
                "links": links,
                "provenance": m.provenance_of(conn, "catalogue_method", method_id)}

    @router.get("/reference-methods")
    def reference_methods():
        """The Methods2AOP reference methods: links, not tied to any key event (D2).

        Read for a person who wants to browse methods before any assessment
        exists. A row names the Methods2AOP record and the sheet coordinate it
        came from, never a key event, and carries the credit and the note that
        Ponder adapted it (D8).
        """
        conn = _conn()
        rows = []
        for (method_id,) in conn.execute(
                "SELECT id FROM catalogue_method WHERE seed_key IS NOT NULL "
                "ORDER BY public_id").fetchall():
            row = m.read_method(conn, method_id)
            if not auth.filter_exportable([row], floor=DEFAULT_FLOOR):
                continue
            rows.append({
                "id": row["id"], "public_id": row["public_id"], "title": row["title"],
                "description": row["description"], "study_type": row["study_type"],
                "detection_technology": row["detection_technology"],
                "test_guideline": row["test_guideline"],
                "endpoint": row["endpoint_free_text"] or row["endpoint"],
                "locator": row["paragraph_id"],
                "authority": auth.effective_authority(row)})
        return {"methods": rows, "record_url": seed.SOURCE["url"],
                "doi": seed.SOURCE["doi"], "licence": seed.SOURCE["licence"],
                "licence_url": "https://creativecommons.org/licenses/by/4.0/",
                "attribution": seed.attribution_lines()}

    @router.get("/explore")
    def explore(request: Request, ke: str = "", level: str = "", system: str = "",
                method_kind: str = "", study_type: str = "", guideline: bool = False,
                include_drafts: bool = False):
        """Methods under key events of the caller's projects; a platform
        administrator reads the whole catalogue (2026-12-17).

        A quote is cut for a reader outside the project that assessed the key event. ``include_drafts`` is honoured
        for curators and above (D3) and refused for anybody else.
        """
        conn = _conn()
        floor = DEFAULT_FLOOR
        if include_drafts:
            if not _may_see_drafts(request, get_store()):
                raise HTTPException(403, "Draft rows are for curators and above.")
            floor = DRAFT_FLOOR
        ke_scope = _visible_kes(conn, request)
        caller = getattr(request.state, "caller", None)
        rows = _scoped(conn, ke_scope, set(ke_scope), floor=floor,
                       whole=bool(getattr(caller, "is_admin", False)))
        filters = {"ke": ke, "level": level, "system": system, "method_kind": method_kind,
                   "study_type": study_type, "guideline": guideline}
        return {"methods": [r for r in rows if _matches(r, filters)],
                "facets": _facets(rows), "total": len(rows)}

    @router.get("/projects/{project_id}/methods")
    def project_methods(project_id: str, request: Request):
        """Methods under the key events THIS project has assessed (D2 A).

        Grouped by key event, each assessed key event listed even when it has no
        method yet. Membership is the middleware's (``project_id`` in the path);
        a reader who is not a member sees cut quotes.
        """
        conn = _conn()
        ke_scope = scope.assessed_kes(conn, [project_id])
        caller = getattr(request.state, "caller", None)
        member = bool(getattr(request.state, "rights", None)) or bool(
            getattr(caller, "is_admin", False))
        rows = _scoped(conn, ke_scope, set(ke_scope) if member else set(),
                       floor=DEFAULT_FLOOR)
        groups = []
        for ke_id, info in sorted(ke_scope.items(), key=lambda kv: (len(kv[0]), kv[0])):
            groups.append({
                "ke_id": ke_id, "title": info["title"], "level": info["level"],
                "methods": [dict(r, link=l) for r in rows for l in r["links"]
                            if l["ke_id"] == ke_id]})
        return {"project_id": project_id, "key_events": groups}

    @router.get("/key-events/{ke_id}/methods")
    def methods_for_key_event(ke_id: str, request: Request,
                              polarity: str | None = None,
                              relevance: str | None = None,
                              authority_floor: str = DEFAULT_FLOOR):
        """"Methods for this key event", with NM-04's filters."""
        conn = _conn()
        if str(ke_id) not in _visible_kes(conn, request):
            raise HTTPException(404, f"No assessed key event {ke_id} in your projects.")
        try:
            rows = m.methods_for_ke(conn, ke_id, polarity=polarity,
                                    relevance=relevance,
                                    authority_floor=authority_floor)
        except m.UnknownTerm as exc:
            raise HTTPException(400, str(exc)) from None
        rows = [scope.cut_quotes(conn, r, inside=True) for r in rows]
        return {"key_event": ke_id, "methods": rows,
                "census": m.polarity_census(conn, ke_id)}

    @router.get("/sources")
    def list_sources():
        conn = _conn()
        return {"sources": src.all_sources(conn),
                "licence_audit": src.licence_audit(conn)}

    return router
