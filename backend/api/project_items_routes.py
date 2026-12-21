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
from backend.store import accounts as acc
from backend.store.entity_ids import entity_origin, equivalent_ids

log = logging.getLogger(__name__)

#: Statements each route issues, whatever the number of items. Named so the
#: test asserts a number somebody chose rather than whatever it does today.
QUERY_BUDGET = {"aops": 2, "items": 4, "summary": 7}

#: The capability each console action needs. The matrix in force decides who
#: holds the capability; nothing here restates a rule about rights levels.
#: ``open`` is the one way into an item's page (it replaced Review and
#: Visualise); what may be done inside is decided by each route's own right.
ACTION_CAPABILITY = {
    "run": "assess", "reassess": "assess", "annotate": "validate",
    "override": "assess", "open": "read", "edit": "assess",
    "export": "export", "share": "administer",
}

#: The ``project_items`` kinds this route reports, with the table each resolves
#: against. ``aop_eval`` is handled on its own because it carries counts.
_ITEM_TABLES = {
    "ke_eval": ("evaluations", "id"),
    "authored_ke": ("authored_entities", "id"),
    "authored_ker": ("authored_entities", "id"),
}


def _json(value):
    if isinstance(value, str):
        try:
            return json.loads(value)
        except ValueError:
            return None
    return value


def _rating(derived, overrides, key: str = "overall") -> str | None:
    """The rating shown: a live override of ``key`` wins over the derived one."""
    for o in _json(overrides) or []:
        if o.get("consideration_key") == key and not o.get("released"):
            return o.get("rating")
    return derived


def _level(own, project_level: str) -> str:
    """The level in force here: the item's own, else the project's."""
    from backend.api.visibility import sharing_enabled
    if not sharing_enabled():           # QL-1: a stored level behaves as private
        return "private"
    return own if own in ("private", "platform", "public") else project_level


def _actions(caps: set[str], *, kind: str, origin: str, assessed: bool,
             exportable: bool) -> list[str]:
    """Allowed action names, in the order the console lists them."""
    want = []
    if kind != "ke":                  # a KE is read through its KER assessments
        want.append("reassess" if assessed else "run")
    if assessed:
        want.append("annotate")
        if kind != "ke":              # a KE carries no rating to override
            want.append("override")
    want.append("open")
    if origin == "ponder":
        want.append("edit")
    if exportable:
        want.append("export")
    want.append("share")
    return [a for a in want if ACTION_CAPABILITY[a] in caps]


def _aop_progress(data: dict):
    """``(links, done_links, readiness)`` of a stored AOP payload."""
    links = data.get("ker_links", []) or []
    done = [link for link in links
            if link.get("status") == "done" and link.get("evaluation_id")]
    return links, done, readiness_from_payload(data)


def _is_member(request: Request) -> bool:
    """True for a member or an admin; a non-member reads only what is not private."""
    return bool(getattr(request.state, "rights", None)
                or request.state.caller.is_admin)


def _safe(text: str, limit: int = 60) -> str:
    """A file or folder name part: letters, digits, dot, dash, underscore."""
    import re
    return re.sub(r"[^A-Za-z0-9._-]+", "_", text or "").strip("._")[:limit] or "item"


def make_project_items_router(get_store: Callable[[], object],
                              ker_html: Callable[[object], str] | None = None) -> APIRouter:
    """``ker_html`` renders a KER record as print-ready HTML (the app's own renderer)."""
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
            "pi.added_by, a.visibility "
            "FROM project_items pi JOIN aop_evaluations a "
            "ON a.id = pi.item_id "
            "WHERE pi.project_id = ? AND pi.item_kind = 'aop_eval' "
            "ORDER BY a.created_at DESC", [project_id]).fetchall()
        member = _is_member(request)
        out = []
        for (eval_id, aop_id, version, payload, created_at, added_at, added_by,
             own) in rows:
            if own == "private" and not member:
                continue
            data = _json(payload) or {}
            links, done, readiness = _aop_progress(data)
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
        if not _is_member(request) and rows:
            # A reader outside the project does not see what is private to it.
            ids = [r[1] for r in rows]
            marks = ",".join("?" for _ in ids)
            hidden = {r[0] for r in store.conn.execute(
                " UNION ALL ".join(
                    f"SELECT id FROM {t} WHERE visibility='private' "
                    f"AND id IN ({marks})"
                    for t in ("aop_evaluations", "ke_evaluations",
                              "authored_entities")),
                ids * 3).fetchall()}
            rows = [r for r in rows if r[1] not in hidden]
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

    @router.get("/projects/{project_id}/summary")
    async def project_summary(project_id: str, request: Request):
        """The project console in one request: metadata, rights, three sections.

        ``aops``, ``kers`` and ``kes`` each hold one row per item with
        ``id``, ``ponder_id``, ``origin`` (``aopwiki`` | ``ponder``), ``title``,
        ``visibility`` (the level in force here) and ``own_visibility``,
        ``rating``, ``last_run``, ``blockers`` and ``actions``. ``actions`` is
        what THIS caller may do, from the live rights matrix; a non-member
        reading a platform or public project gets read and export only.

        **KE content is read through KER assessments.** A key event has no run
        of its own here: its row is built from the KER assessments in this
        project that name it as upstream or downstream (``from_kers``), plus
        any authored KE or KE assessment placed in the project. KER
        assessments are placed through ``evaluation_projects`` (not
        ``project_items``); AOPs, KE assessments and authored items through
        ``project_items``.

        Five statements besides the matrix lookup, whatever the project holds.
        Membership is the middleware's; a public project's body passes through
        the anonymising filter there, and ``owner_id`` is withheld from
        non-members regardless.
        """
        store = _store()
        c = store.conn
        project = c.execute(
            "SELECT public_id, name, description, owner_id, "
            "visibility FROM projects WHERE id=?", [project_id]).fetchone()
        if not project:
            raise HTTPException(404, "Not found")
        caller = request.state.caller
        rights = getattr(request.state, "rights", None)
        member = bool(rights) or caller.is_admin
        # A non-member reads a platform or public project: its private items
        # are left out entirely, titles included.
        skip = (lambda own: own == "private") if not member else (lambda own: False)
        if member:
            matrix = store.capability_matrix()
            caps = {cap for cap, _ in acc.CAPABILITIES
                    if caller.may(cap, [rights] if rights else [], matrix)}
        else:
            caps = {"read", "export"}      # visibility never grants writing
        from backend.api.visibility import sharing_enabled
        plevel = project[4] if (sharing_enabled() and project[4] in (
            "private", "platform", "public")) else "private"

        def row(kind, item_id, ponder_id, title, own, *, rating=None,
                last_run=None, blockers=(), assessed=False, exportable=False,
                **extra):
            origin = entity_origin(ponder_id)
            origin = "aopwiki" if origin == "aopwiki" else "ponder"
            return {"id": item_id, "ponder_id": ponder_id, "origin": origin,
                    "title": title or "", "visibility": _level(own, plevel),
                    "own_visibility": own or "inherit", "rating": rating,
                    "last_run": last_run, "blockers": list(blockers),
                    "actions": _actions(caps, kind=kind, origin=origin,
                                        assessed=assessed,
                                        exportable=exportable), **extra}

        aops = []
        for eid, aop_id, payload, created, own in c.execute(
                "SELECT a.id, a.aop_id, a.payload, CAST(a.created_at AS "
                "VARCHAR), a.visibility FROM project_items pi JOIN "
                "aop_evaluations a ON a.id = pi.item_id WHERE pi.project_id=? "
                "AND pi.item_kind='aop_eval' ORDER BY a.created_at DESC",
                [project_id]).fetchall():
            if skip(own):
                continue
            data = _json(payload) or {}
            links, done, ready = _aop_progress(data)
            # An AOP has one rated topic (§4B essentiality); no rolled-up rating.
            top = (data.get("aop_topic_results") or {}).get(
                "key_event_essentiality") or {}
            aops.append(row(
                "aop", eid, aop_id, data.get("title"), own,
                rating=_rating(top.get("rating"), data.get("rating_overrides"),
                               "key_event_essentiality"),
                last_run=created, blockers=ready["blockers"],
                assessed=bool(done), exportable=ready["ready"],
                n_kers=len(links), n_done=len(done)))

        # KERs: the newest assessment of each, then authored ones not yet run.
        kers: dict[str, dict] = {}
        ke_titles: dict[str, str] = {}
        from_kers: dict[str, list[dict]] = {}
        for (eid, ker_id, created, own, up_id, up_t, dn_id, dn_t, woe,
             overrides, stale) in c.execute(
                "SELECT e.id, e.ker_id, CAST(e.created_at AS VARCHAR), "
                "e.visibility, "
                "COALESCE(json_extract_string(e.payload,'$.upstream_ke.aop_wiki_id'),"
                "json_extract_string(e.payload,'$.upstream_ke.id')), "
                "json_extract_string(e.payload,'$.upstream_ke.title'), "
                "COALESCE(json_extract_string(e.payload,'$.downstream_ke.aop_wiki_id'),"
                "json_extract_string(e.payload,'$.downstream_ke.id')), "
                "json_extract_string(e.payload,'$.downstream_ke.title'), "
                "json_extract_string(e.payload,'$.tailored_bh.overall_ker_woe'), "
                "CAST(json_extract(e.payload,'$.rating_overrides') AS VARCHAR), "
                "json_extract_string(e.payload,'$.ratings_stale') "
                "FROM evaluations e JOIN evaluation_projects ep "
                "ON ep.evaluation_id = e.id WHERE ep.project_id=? "
                "QUALIFY ROW_NUMBER() OVER (PARTITION BY e.ker_id "
                "ORDER BY e.is_canonical DESC, e.version DESC) = 1 "
                "ORDER BY e.created_at DESC", [project_id]).fetchall():
            if skip(own):
                continue
            blockers = []
            if not woe:
                blockers.append("Not rated yet.")
            if stale == "true":
                blockers.append("Ratings are stale: reassess.")
            kers[ker_id] = row(
                "ker", eid, ker_id, f"{up_t} \u2192 {dn_t}", own,
                rating=_rating(woe, overrides), last_run=created,
                blockers=blockers, assessed=True, exportable=True,
                upstream_ke=up_id, downstream_ke=dn_id)
            for ke_id, ke_title in ((up_id, up_t), (dn_id, dn_t)):
                ke_titles.setdefault(ke_id, ke_title or "")
                from_kers.setdefault(ke_id, []).append(
                    {"evaluation_id": eid, "ker_id": ker_id})

        kes: dict[str, dict] = {}
        for eid, ke_id, created, own, title, complete in c.execute(
                "SELECT k.id, k.ke_id, CAST(k.created_at AS VARCHAR), "
                "k.visibility, json_extract_string(k.payload,"
                "'$.structure.title'), k.complete FROM project_items pi "
                "JOIN ke_evaluations k ON k.id = pi.item_id "
                "WHERE pi.project_id=? AND pi.item_kind='ke_eval' "
                "QUALIFY ROW_NUMBER() OVER (PARTITION BY k.ke_id "
                "ORDER BY k.version DESC) = 1", [project_id]).fetchall():
            if skip(own):
                continue
            kes[ke_id] = row("ke", eid, ke_id, title, own, last_run=created,
                             blockers=[] if complete else ["Not complete."],
                             assessed=True, exportable=True)

        for eid, kind, own, p in c.execute(
                "SELECT ae.id, ae.kind, ae.visibility, v.payload "
                "FROM project_items pi "
                "JOIN authored_entities ae ON ae.id = pi.item_id "
                "JOIN authored_entity_versions v ON v.entity_id = ae.id "
                "AND v.version = ae.current_ver "
                "WHERE pi.project_id=? AND pi.item_kind IN "
                "('authored_ke','authored_ker') AND ae.deleted_at IS NULL",
                [project_id]).fetchall():
            if skip(own):
                continue
            data = _json(p) or {}
            if kind == "ker":
                if eid in kers:          # assessed: the assessment row wins
                    kers[eid]["origin"] = "ponder"
                    kers[eid]["own_visibility"] = own or "inherit"
                    kers[eid]["visibility"] = _level(own, plevel)
                    continue
                s = data.get("structure") or {}
                kers[eid] = row(
                    "ker", eid, eid, data.get("title"), own,
                    blockers=["Not assessed yet."], last_run=None,
                    upstream_ke=s.get("upstream_ke_id"),
                    downstream_ke=s.get("downstream_ke_id"))
            elif eid not in kes:
                kes[eid] = row("ke", eid, eid,
                               (data.get("structure") or {}).get("title"),
                               own)

        # KEs that only appear as the ends of KER assessments.
        for ke_id, links in from_kers.items():
            kes.setdefault(ke_id, row("ke", ke_id, ke_id, ke_titles[ke_id],
                                      None, assessed=True, exportable=True))
        for ke_id, r in kes.items():
            r["from_kers"] = from_kers.get(ke_id, [])
            if not r["from_kers"] and not r["last_run"]:
                r["blockers"] = ["No KER assessment in this project uses it."]
            if r["from_kers"] and not r["last_run"]:
                r["last_run"] = max(
                    kers[k["ker_id"]]["last_run"] for k in r["from_kers"])

        return {
            "project": {"id": project_id, "public_id": project[0] or "",
                        "name": project[1], "description": project[2] or "",
                        "visibility": plevel,
                        "owner_id": project[3] if member else None},
            "rights": rights if member else None,
            "is_owner": member and project[3] == caller.user_id,
            "capabilities": sorted(caps),
            "sharing_enabled": sharing_enabled(),   # QL-1: the UI hides sharing controls
            "aops": aops, "kers": list(kers.values()),
            "kes": list(kes.values()),
        }

    @router.get("/projects/{project_id}/export.zip")
    async def project_export(project_id: str, request: Request):
        """Every report the project holds, in folders AOPs/, KERs/ and KEs/.

        The same renderers the single-item routes call, so licence capping of
        quotes and the other release rules apply unchanged. What cannot be
        produced is listed in README.txt rather than left out silently.
        """
        import io
        import zipfile

        from fastapi.responses import Response

        from backend.store.aop_db import AopStore
        from backend.store.ke_db import KeStore
        from backend.synthesis import render_report
        from backend.synthesis.aop_page import build_aop_page_html, render_aop_report
        from backend.synthesis.ke_page import build_ke_page_html, render_ke_report
        from backend.synthesis.pdf import PdfEngineUnavailable, render_pdf
        from backend.synthesis.session_log import render_progress_log

        store = _store()
        _exists(store, project_id)
        data = await project_summary(project_id, request)
        buf = io.BytesIO()
        listed: list[str] = []
        skipped: list[str] = []

        def add(zf, folder: str, name: str, content: str | bytes) -> None:
            zf.writestr(f"{folder}/{name}", content)
            listed.append(f"{folder}/{name}")

        def add_pdf(zf, folder: str, html: str) -> None:
            try:
                add(zf, folder, "report.pdf", render_pdf(html))
            except PdfEngineUnavailable:
                add(zf, folder, "report.html", html)   # print to PDF in a browser
                skipped.append(f"{folder}/report.pdf: no PDF engine on this server; "
                               "report.html is included to print to PDF.")

        def summary_only(zf, folder: str, label: str, row: dict, why: str) -> None:
            """A short report from the summary row, for an item with no stored
            assessment, so nothing in the project is silently left out."""
            lines = [f"{label} {row['ponder_id']}: {row['title']}",
                     f"Not assessed in this project: {why}."]
            if label == "KE":
                kers = [k["ker_id"] for k in row.get("from_kers", [])]
                lines.append("Belongs to KER(s): " + (", ".join(kers) or "none"))
            else:
                lines.append(f"Upstream KE: {row.get('upstream_ke') or 'unknown'}")
                lines.append(f"Downstream KE: {row.get('downstream_ke') or 'unknown'}")
            add(zf, folder, "report.txt", "\n".join(lines) + "\n")
            skipped.append(f"{folder}: summary only ({why}).")

        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            for row in data["aops"]:
                folder = f"AOPs/{_safe(row['ponder_id'])}_{_safe(row['title'])}"
                record = AopStore(store).get(row["id"])
                if record is None:
                    skipped.append(f"{folder}: record not found.")
                    continue
                add_pdf(zf, folder, build_aop_page_html(record))
                add(zf, folder, "report.txt", render_aop_report(record))
                add(zf, folder, "session-log.txt", render_progress_log(
                    "AOP", f"AOP {record.aop_id}: {record.title}", record))
            for row in data["kers"]:
                folder = f"KERs/{_safe(row['ponder_id'])}_{_safe(row['title'])}"
                record = store.get_evaluation(row["id"])
                if record is None:
                    summary_only(zf, folder, "KER", row, "not assessed yet")
                    continue
                if ker_html:
                    add_pdf(zf, folder, ker_html(record))
                add(zf, folder, "report.txt", render_report(record))
            for row in data["kes"]:
                folder = f"KEs/{_safe(row['ponder_id'])}_{_safe(row['title'])}"
                record = KeStore(store).get(row["id"])
                if record is None:
                    summary_only(zf, folder, "KE", row,
                                 "no assessment of its own, it only appears in a KER")
                    continue
                report = render_ke_report(record)
                complete, why = record.is_complete()
                if not complete:
                    note = f"PARTIAL RUN: the assessment is incomplete ({why})."
                    report = f"{note}\n\n{report}"
                    skipped.append(f"{folder}: partial run, exported as it stands ({why}).")
                add_pdf(zf, folder, build_ke_page_html(record))
                add(zf, folder, "report.txt", report)
                add(zf, folder, "session-log.txt", render_progress_log(
                    "Key event", f"KE {record.ke_id}: {record.structure.title}", record))
            readme = [f"Ponder project export: {data['project']['name']}",
                      f"{len(data['aops'])} AOP(s), {len(data['kers'])} KER(s), "
                      f"{len(data['kes'])} KE(s) in the project.", "",
                      "Included files:"] + [f"  {n}" for n in listed]
            readme += ["", "Summary only, partial or changed:"] + (
                [f"  {n}" for n in skipped] or ["  nothing"])
            zf.writestr("README.txt", "\n".join(readme) + "\n")
        name = _safe(data["project"]["public_id"] or data["project"]["name"])
        return Response(content=buf.getvalue(), media_type="application/zip",
                        headers={"Content-Disposition":
                                 f'attachment; filename="{name}_export.zip"'})

    return router
