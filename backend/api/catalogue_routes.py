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

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from backend.catalogue import authority as auth
from backend.catalogue import coverage as coverage_view
from backend.catalogue import curation
from backend.catalogue import ke_check
from backend.catalogue import methods as m
from backend.catalogue import paper_extraction
from backend.catalogue import scope
from backend.catalogue import seed_methods2aop as seed
from backend.catalogue import sources as src
from backend.catalogue import units
from backend.catalogue import user_methods
from backend.catalogue import visibility as vis
from backend.run_usage import metered_run
from backend.vocab.terms import notations

#: The authority floor every read route applies unless the caller asks for a
#: weaker one AND is allowed to.
DEFAULT_FLOOR = "ponder_proposed"

#: The weakest floor, for a caller who may see drafts (D3: curators and above).
DRAFT_FLOOR = "ponder_llm_proposed"

#: Rights that may see draft rows. Phase 3 replaces this with the curation gate.
_DRAFT_RIGHTS = ("full", "curator")


class Decision(BaseModel):
    """A reviewer's decision on a proposed method (accept, reject or edit)."""
    decision: str
    note: str = ""
    edits: dict[str, str] = Field(default_factory=dict)
    relevance: str | None = None


class CustomMethod(BaseModel):
    """A method typed by hand. Every field is optional on edit; the server checks the rest."""
    title: str | None = None
    description: str | None = None
    measurement_principle: str | None = None
    analyte: str | None = None
    sample_matrix: str | None = None
    test_system: str | None = None
    detection_technology: str | None = None
    limit_of_detection: str | None = None
    limit_of_quantification: str | None = None
    controls: str | None = None
    uloq: str | None = None
    dynamic_range: str | None = None
    lod_unit: str | None = None
    loq_unit: str | None = None
    uloq_unit: str | None = None
    dynamic_range_unit: str | None = None
    readout_unit: str | None = None
    lod_unit_free: bool | None = None
    loq_unit_free: bool | None = None
    uloq_unit_free: bool | None = None
    dynamic_range_unit_free: bool | None = None
    readout_unit_free: bool | None = None
    readout_scale: str | None = None
    readout_basis: str | None = None
    readout_basis_note: str | None = None
    lod_basis: str | None = None
    loq_basis: str | None = None
    uloq_basis: str | None = None
    saturation_note: str | None = None
    interference_note: str | None = None
    applicability_domain: str | None = None
    precision_intra_assay: str | None = None
    precision_inter_assay: str | None = None
    tg_number: str | None = None
    tg_version: str | None = None
    gd_number: str | None = None
    demonstrated_taxon: str | None = None
    window_of_sensitivity: str | None = None
    method_type: str | None = None
    complexity_level: str | None = None
    assay_term_id: str | None = None
    assay_term_label: str | None = None
    sop_reference: str | None = None
    domain_match: str | None = None
    study_type: str | None = None
    validation_state: str | None = None
    source_kind: str | None = None
    source_doi: str | None = None
    source_url: str | None = None
    source_basis: str | None = None
    quote: str | None = None
    ke_ids: list[str] | None = None
    visibility: str = "private"
    project_ids: list[str] = Field(default_factory=list)
    consent: bool = False

    def fields(self) -> dict:
        """The method's own fields that were sent."""
        skip = {"ke_ids", "visibility", "project_ids", "consent"}
        return {k: v for k, v in self.model_dump().items() if k not in skip and v is not None}


class Visibility(BaseModel):
    visibility: str
    project_ids: list[str] = Field(default_factory=list)
    consent: bool = False


def _links(conn, method_id: str) -> list[dict]:
    # A rejected link is a decision somebody made; no list shows it again.
    rows = conn.execute(
        "SELECT ke_id, relation, polarity, relevance, status, direction, proxy_for_effect "
        "FROM method_ke_link WHERE method_id=? AND status<>'rejected' ORDER BY ke_id",
        [method_id]).fetchall()
    keys = ("ke_id", "relation", "polarity", "relevance", "status", "direction", "proxy_for_effect")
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


def _viewer(request: Request, store) -> vis.Viewer:
    """Who is asking, for the one visibility filter every read below goes through."""
    return vis.viewer_of(getattr(request.state, "caller", None), _member_projects(request, store))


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
            whole: bool = False, viewer: vis.Viewer | None = None,
            all_kes: dict[str, dict] | None = None, wiki_ke=None) -> list[dict]:
    """Method rows linked to at least one key event of ``ke_scope``.

    ``whole`` is the platform administrator's reading: every catalogue row, with
    every link it has, whether or not a project has assessed the key event.

    A link to a key event nobody has assessed is dropped, and a method left with
    no link is dropped with it: the catalogue lists only assessed key events.
    ``inside`` is the subset of those key events the reader may read quotes for.

    A row ``viewer`` may not see is left out. ``all_kes`` (every key event with its
    title) lets a user-entered row that was shared with the reader show all its
    links: sharing it is the exception to the "assessed key events only" rule.
    """
    attribution = seed.attribution_lines()
    out = []
    for (method_id,) in conn.execute(
            "SELECT id FROM catalogue_method WHERE share_state<>'rejected' "
            "ORDER BY public_id").fetchall():
        if not vis.visible(conn, method_id, viewer):
            continue
        row = m.read_method(conn, method_id)
        kept = auth.filter_exportable([row], floor=floor)
        if not kept:
            continue
        row = kept[0]
        shared = row["origin"] == vis.USER_ENTERED and all_kes is not None
        known_kes = all_kes if shared else ke_scope
        mine = row["origin"] == vis.USER_ENTERED and bool(viewer and viewer.user_id
                                                         and row["created_by"] == viewer.user_id)
        links = []
        for link in _links(conn, method_id):
            known = known_kes.get(link["ke_id"]) or (
                wiki_ke(link["ke_id"]) if shared and wiki_ke else None) or {}
            if known or whole:
                links.append(dict(link, ke_title=known.get("title", ""),
                                  ke_level=known.get("level", "")))
        if not links and not whole:
            continue
        row["field_quotes"] = m.field_quotes_of(conn, method_id, viewer)
        row = scope.cut_quotes(conn, row, inside=whole or mine or any(
            l["ke_id"] in inside for l in links))
        row = vis.present(row, viewer)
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


def _ker_key_events(record) -> list[dict]:
    """The two key events of an assessed relationship: id and title, nothing else of theirs."""
    out = []
    for end in (record.upstream_ke, record.downstream_ke):
        ke_id = getattr(end, "aop_wiki_id", None) or getattr(end, "id", "")
        if ke_id:
            out.append({"id": str(ke_id), "title": getattr(end, "title", "") or ""})
    return out


def _cited_pmcids(store, eval_id: str, request: Request) -> list[str]:
    """The papers an assessment cites, from its statements' evidence."""
    from backend.store import claim_links
    pmcids = {s.span.pmcid for s in store.get_statements(eval_id) if s.span}
    caller = getattr(request.state, "caller", None)
    for use in claim_links.card_evidence(
            store.conn, eval_id, store.visible_project_ids(caller)).values():
        pmcids.update(p["pmcid"] for p in use["papers"])
    return sorted(pmcids)


def _read_papers(pmcids: list[str], metadata: list[dict]) -> list[dict]:
    """The papers' text from the caller's session cache: what the assessment already read.

    Nothing is fetched. A paper no longer in the cache is left out (the caller is told).
    """
    from backend.api.caller_key import CURRENT_SESSION_DIGEST, CURRENT_USER_ID
    from backend.retrieval import fulltext_cache
    from backend.retrieval.jats import JatsChunker
    workspace = fulltext_cache.workspace_for(
        CURRENT_SESSION_DIGEST.get() or None, CURRENT_USER_ID.get() or None)
    if workspace is None:
        return []
    by_pmcid = {md.get("pmcid"): md for md in metadata or []}
    papers = []
    for pmcid in pmcids:
        xml = workspace.get(pmcid)
        if not xml:
            continue
        md = by_pmcid.get(pmcid) or {}
        papers.append({"pmcid": pmcid, "xml": xml, "licence": workspace.licence(pmcid).value,
                       "pmid": md.get("pmid"), "doi": md.get("doi"), "title": md.get("title"),
                       "paragraphs": JatsChunker().chunk(pmcid, xml)})
    return papers


def _default_call_model():
    """``(call, model name)`` on the caller's key, or ``None`` with no key configured."""
    from backend.api.caller_key import CURRENT_API_KEY
    from backend.api.settings_mgr import get_model
    from backend.llm_provider import api_key, make_client
    key = CURRENT_API_KEY.get() or api_key()
    if not key:
        return None
    model = get_model("extraction")
    return paper_extraction.model_caller(make_client(key), model), model


def make_catalogue_router(get_store: Callable[[], object],
                          current_caller=None,
                          get_call_model: Callable[[], tuple | None] | None = None,
                          ke_lookup: Callable[[str], dict | None] | None = None,
                          snapshot_ready: Callable[[], bool] | None = None) -> APIRouter:
    """Build the catalogue router over the application's live store.

    ``get_call_model()`` returns ``(call, model name)`` for the extraction route, or
    ``None`` when no model is configured; the default uses the caller's own key.
    """
    get_call_model = get_call_model or _default_call_model
    # ``ke_lookup(ke_id)`` gives the id, title and level of an AOP-Wiki key event, or ``None``.
    # It is injected: the catalogue never imports the AOP-Wiki source itself.
    wiki_ke = ke_lookup or (lambda _ke_id: None)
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

    @router.get("/units")
    def list_units():
        """The one list of units (UCUM code, label, UO id, dimension group) the forms pick from."""
        return units.as_payload()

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
                     limit: int = 100, offset: int = 0, study_type: str = ""):
        conn = _conn()
        if limit > 500:
            raise HTTPException(400, "limit is capped at 500 rows per page.")
        if study_type and study_type not in notations("m2a_study_type"):
            raise HTTPException(400, "study_type must be one of: "
                                + ", ".join(notations("m2a_study_type")))
        visible = list(_visible_kes(conn, request))
        viewer = _viewer(request, get_store())
        seen, seen_params = vis.clause(viewer)
        marks = ",".join("?" for _ in visible)
        in_scope = (f"m.id IN (SELECT method_id FROM method_ke_link WHERE ke_id IN ({marks})) OR "
                    if visible else "")
        by_type = "AND m.study_type = ? " if study_type else ""
        ids = conn.execute(
            f"SELECT m.id FROM catalogue_method m WHERE ({in_scope}m.origin = 'user_entered') "
            f"AND {seen} {by_type}ORDER BY m.public_id LIMIT ? OFFSET ?",
            [*visible, *seen_params, *([study_type] if study_type else []), limit, offset]).fetchall()
        rows = [m.read_method(conn, i[0]) for i in ids]
        # An extracted row is listed for a key event in the caller's own projects (D1 C,
        # narrowed 2026-12-17), so the stored quote is theirs to read. A user-entered
        # row is cut for everybody but its author.
        kept = [vis.present(scope.cut_quotes(
                    conn, r, inside=r["origin"] != vis.USER_ENTERED or r["created_by"] == viewer.user_id),
                    viewer)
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
        viewer = _viewer(request, get_store())
        row = m.read_method(conn, found[0]) if found else None
        if row is None or not vis.visible(conn, row["id"], viewer):
            raise HTTPException(404, f"No method {method_id}.")
        method_id = row["id"]
        user_row = row["origin"] == vis.USER_ENTERED
        # A user-entered row that was shared with the reader shows all its key events.
        assessed = scope.assessed_kes(conn, None) if user_row else _visible_kes(conn, request)
        def _known(ke_id: str) -> dict | None:
            # An AOP-Wiki key event nobody has assessed: id, title and level from the snapshot.
            return assessed.get(ke_id) or (wiki_ke(ke_id) if user_row else None)
        links = [dict(l, ke_title=_known(l["ke_id"])["title"], ke_level=_known(l["ke_id"])["level"])
                 for l in _links(conn, method_id) if _known(l["ke_id"])]
        if not links:
            # Not linked to a key event the caller's projects assessed: the
            # same answer as for a row that does not exist.
            raise HTTPException(404, f"No method {method_id}.")
        visible = auth.filter_exportable([row], floor=authority_floor)
        if not visible:
            raise HTTPException(
                403, "This row is below the requested authority floor; it is a "
                     "draft nobody has confirmed.")
        mine = user_row and row["created_by"] == viewer.user_id
        method = vis.present(scope.cut_quotes(conn, visible[0], inside=mine or not user_row), viewer)
        if method.get("seed_key"):
            method["attribution"] = seed.attribution_lines()
        method["source_licence"] = scope.source_licence_of(conn, method_id)
        method["field_quotes"] = m.field_quotes_of(conn, method_id, viewer)
        provenance = m.provenance_of(conn, "catalogue_method", method_id)
        if user_row and not mine:
            provenance = [dict(p, agent="") for p in provenance]
        return {"method": method,
                "missing_required": m.missing_required(conn, method_id),
                "test_systems": m.test_systems_of(conn, method_id),
                "references": m.refs_of(conn, method_id),
                "key_events": [l["ke_id"] for l in links],
                # Links to key events that a project has assessed. A key event
                # nobody has assessed is not listed by the catalogue.
                "links": links,
                "provenance": provenance,
                # The author, or the owner of a project it is shared into, may edit or remove it.
                "can_change": user_row and user_methods.may_change(conn, row, viewer.user_id)}

    @router.get("/reference-methods")
    def reference_methods(request: Request):
        """The Methods2AOP reference methods: links, not tied to any key event (D2).

        Read for a person who wants to browse methods before any assessment
        exists. A row names the Methods2AOP record and the sheet coordinate it
        came from, never a key event, and carries the credit and the note that
        Ponder adapted it (D8).
        """
        conn = _conn()
        rows = []
        seen, seen_params = vis.clause(_viewer(request, get_store()))
        for (method_id,) in conn.execute(
                f"SELECT m.id FROM catalogue_method m WHERE m.seed_key IS NOT NULL AND {seen} "
                "ORDER BY m.public_id", seen_params).fetchall():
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
                       whole=bool(getattr(caller, "is_admin", False)),
                       viewer=_viewer(request, get_store()),
                       all_kes=scope.assessed_kes(conn, None), wiki_ke=wiki_ke)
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
                       floor=DEFAULT_FLOOR, viewer=_viewer(request, get_store()))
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
        viewer = _viewer(request, get_store())
        try:
            rows = m.methods_for_ke(conn, ke_id, polarity=polarity,
                                    relevance=relevance,
                                    authority_floor=authority_floor, viewer=viewer)
        except m.UnknownTerm as exc:
            raise HTTPException(400, str(exc)) from None
        rows = [scope.cut_quotes(conn, r, inside=r.get("own", True)) for r in rows]
        return {"key_event": ke_id, "methods": rows,
                "census": m.polarity_census(conn, ke_id, viewer)}

    @router.get("/key-event-check")
    def key_event_check(request: Request):
        """Stored method links whose key event the AOP-Wiki snapshot no longer holds.

        Read-only and for administrators. Refused when no snapshot is loaded, because every
        link would then read as missing.
        """
        caller = getattr(request.state, "caller", None)
        if not getattr(caller, "is_admin", False):
            raise HTTPException(403, "The key-event check is for administrators.")
        if snapshot_ready is not None and not snapshot_ready():
            raise HTTPException(503, "No AOP-Wiki snapshot is loaded, so nothing can be checked.")
        return {"missing": ke_check.missing_key_events(_conn(), wiki_ke)}

    @router.get("/sources")
    def list_sources():
        conn = _conn()
        return {"sources": src.all_sources(conn),
                "licence_audit": src.licence_audit(conn)}

    # ── proposing, curating, coverage and export (catalogue phases 3 to 5) ──────

    @router.post("/evaluations/{eval_id}/extract")
    def extract_methods(eval_id: str, request: Request):
        """Propose methods from the papers this assessment cited (draft rows only).

        Reads the text the assessment already read, from the caller's session cache; a
        paper no longer there is listed under ``unavailable`` and is not fetched. Every
        row enters as a draft that a reviewer accepts, edits or rejects.
        """
        store = get_store()
        conn = _conn()
        record = store.get_evaluation(eval_id)
        if not record:
            raise HTTPException(404, "Evaluation not found.")
        key_events = _ker_key_events(record)
        if not key_events:
            raise HTTPException(409, "This assessment names no key event to link methods to.")
        caller = getattr(request.state, "caller", None)
        # The client is built inside the metered run, which is what binds it to
        # the run; a request with no key is refused after and is kept as a
        # cancelled run with no calls, which is not an error.
        with metered_run("catalogue_extract",
                         getattr(caller, "user_id", None) or getattr(caller, "id", None),
                         store=store, evaluation_id=eval_id) as meter:
            model = get_call_model()
            if model is None:
                meter.status = "cancelled"
            else:
                cited = _cited_pmcids(store, eval_id, request)
                papers = _read_papers(cited, record.articles_metadata)
                call, model_name = model
                report = paper_extraction.extract_papers(
                    conn, papers=papers, key_events=key_events, call_model=call,
                    model_name=model_name)
        if model is None:
            raise HTTPException(503, "No LLM API key is configured, so no methods can be proposed.")
        found = {p["pmcid"] for p in papers}
        report["unavailable"] = [p for p in cited if p not in found]
        report["key_events"] = [k["id"] for k in key_events]
        return report

    @router.get("/projects/{project_id}/drafts")
    def drafts(project_id: str, request: Request):
        """Drafts waiting for a reviewer, under the key events this project assessed."""
        return {"project_id": project_id,
                "proposals": curation.proposals(_conn(), scope.assessed_kes(_conn(), [project_id]),
                                                _viewer(request, get_store()))}

    @router.post("/projects/{project_id}/methods/{method_id}/decision")
    def decide(project_id: str, method_id: str, body: Decision, request: Request):
        """Accept, reject or edit a proposed method, in the name of the caller."""
        conn = _conn()
        caller = getattr(request.state, "caller", None)
        user_id = getattr(caller, "user_id", "") or getattr(caller, "id", "")
        ke_ids = set(scope.assessed_kes(conn, [project_id]))
        row = conn.execute("SELECT id FROM catalogue_method WHERE id=? OR public_id=?",
                           [method_id, method_id]).fetchone()
        if row is None or not vis.visible(conn, row[0], _viewer(request, get_store())):
            raise HTTPException(404, f"No method {method_id}.")
        mine = conn.execute("SELECT 1 FROM catalogue_method WHERE id=? AND origin='user_entered' "
                            "AND created_by=?", [row[0], user_id]).fetchone()
        if mine and body.decision == "accept":
            raise HTTPException(403, "A method you typed is reviewed by somebody else.")
        try:
            method = curation.decide(
                conn, row[0], ke_ids, decision=body.decision, user_id=user_id,
                note=body.note, edits=body.edits or None, relevance=body.relevance)
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from None
        except m.IncompleteMethod as exc:
            raise HTTPException(422, {"message": str(exc),
                                      "missing_required": m.missing_required(conn, row[0])}) from None
        except (ValueError, m.UnknownTerm) as exc:
            raise HTTPException(400, str(exc)) from None
        return {"method": method, "missing_required": m.missing_required(conn, row[0])}

    @router.get("/projects/{project_id}/coverage")
    def project_coverage(project_id: str, request: Request):
        """Which key events of this project have a method on record, by level."""
        conn = _conn()
        return {"project_id": project_id,
                **coverage_view.coverage(conn, scope.assessed_kes(conn, [project_id]),
                                         _viewer(request, get_store()))}

    @router.get("/projects/{project_id}/export")
    def project_export(project_id: str, request: Request, format: str = "csv",
                       include_drafts: bool = False):
        """The project's methods as CSV, JSON or the EMOD-named view.

        Quotes are cut by the licence of their paper; drafts are left out unless a
        curator asks for them.
        """
        from backend.export import catalogue_export as export
        if format not in ("csv", "json", "emod"):
            raise HTTPException(400, "format must be csv, json or emod.")
        if include_drafts and not _may_see_drafts(request, get_store()):
            raise HTTPException(403, "Draft rows are for curators and above.")
        conn = _conn()
        rows = export.project_rows(conn, scope.assessed_kes(conn, [project_id]),
                                   include_drafts=include_drafts,
                                   viewer=_viewer(request, get_store()))
        if format == "csv":
            return Response(export.project_csv(rows), media_type="text/csv; charset=utf-8",
                            headers={"Content-Disposition": f'attachment; filename="ponder-methods-{project_id}.csv"'})
        if format == "emod":
            return export.project_emod(conn, rows)
        return {"project_id": project_id, "methods": rows}

    # ── custom methods: typed by hand, private until the author says otherwise ──

    def _user_id(request: Request) -> str:
        caller = getattr(request.state, "caller", None)
        user_id = getattr(caller, "user_id", "") or ""
        if not user_id:
            raise HTTPException(401, "Sign in to enter a method.")
        return user_id

    def _own_ke_ids(conn, request: Request, ke_ids: list[str]) -> list[str]:
        """The key events picked: one of the caller's own projects' (authored ones
        included), or an AOP-Wiki key event, assessed or not. Anything else is refused."""
        allowed = scope.assessed_kes(conn, _member_projects(request, get_store()))
        unknown = [k for k in ke_ids
                   if str(k) not in allowed and wiki_ke(str(k)) is None]
        if unknown:
            raise HTTPException(
                400, f"Not an AOP-Wiki key event, and not a key event of your projects: "
                     f"{', '.join(unknown)}.")
        return [str(k) for k in ke_ids]

    def _own_project_ids(request: Request, project_ids: list[str]) -> list[str]:
        mine = _member_projects(request, get_store())
        if mine is not None and any(p not in mine for p in project_ids):
            raise HTTPException(403, "You can share a method only with projects you belong to.")
        return project_ids

    def _custom(call, *args, **kwargs):
        try:
            return call(*args, **kwargs)
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from None
        except (ValueError, m.UnknownTerm) as exc:
            raise HTTPException(400, str(exc)) from None

    def _shown(conn, method_id: str, request: Request) -> dict:
        viewer = _viewer(request, get_store())
        return vis.present(m.read_method(conn, method_id), viewer)

    @router.post("/custom-methods")
    def create_custom_method(body: CustomMethod, request: Request):
        """Enter a method by hand, in the name of the caller. Private unless asked otherwise.

        Any approved user may: the author owns the row. ``visibility`` is ``private``,
        ``projects`` (with ``project_ids``, each a project the caller belongs to) or
        ``platform`` (all users, with ``consent`` to the contribution licence).
        """
        conn = _conn()
        user_id = _user_id(request)
        ke_ids = _own_ke_ids(conn, request, body.ke_ids or [])
        projects = _own_project_ids(request, body.project_ids)
        if body.visibility == "projects" and not projects:
            raise HTTPException(400, "Pick the projects to share the method with.")
        if body.visibility == "platform" and not body.consent:
            raise HTTPException(400, "Sharing with all users needs your consent "
                                f"to the {user_methods.CONTRIBUTION_LICENCE} licence.")
        row = _custom(user_methods.create, conn, body.fields(), user_id=user_id, ke_ids=ke_ids)
        if body.visibility != "private":
            _custom(user_methods.set_visibility, conn, row["id"], body.visibility,
                    user_id=user_id, project_ids=projects, consent=body.consent)
        return {"method": _shown(conn, row["id"], request)}

    @router.patch("/custom-methods/{method_id}")
    def edit_custom_method(method_id: str, body: CustomMethod, request: Request):
        """Change a method the caller typed (or that was shared into a project they own)."""
        conn = _conn()
        user_id = _user_id(request)
        ke_ids = None if body.ke_ids is None else _own_ke_ids(conn, request, body.ke_ids)
        _custom(user_methods.edit, conn, method_id, body.fields(), user_id=user_id, ke_ids=ke_ids)
        return {"method": _shown(conn, method_id, request)}

    @router.post("/custom-methods/{method_id}/visibility")
    def set_custom_visibility(method_id: str, body: Visibility, request: Request):
        """Make a custom method private, share it with projects, or with all users."""
        conn = _conn()
        user_id = _user_id(request)
        projects = _own_project_ids(request, body.project_ids)
        _custom(user_methods.set_visibility, conn, method_id, body.visibility,
                user_id=user_id, project_ids=projects, consent=body.consent)
        return {"method": _shown(conn, method_id, request)}

    @router.delete("/custom-methods/{method_id}")
    def delete_custom_method(method_id: str, request: Request):
        """Delete a private, unlinked method; withdraw any other (content removed, tombstone kept)."""
        conn = _conn()
        outcome = _custom(user_methods.remove, conn, method_id, user_id=_user_id(request))
        return {"outcome": outcome}

    return router
