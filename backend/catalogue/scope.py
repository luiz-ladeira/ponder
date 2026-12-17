"""
Who sees what in the catalogue, and which key events count as assessed.

Decisions of 2026-12-16 (D1 C, D2):

* every signed-in approved user may read every catalogue row;
* a quote from an article is cut to the release limit for a reader outside the
  project that assessed the key event (QL-1, the licence rule);
* the catalogue lists a key event only after a project has assessed it. Nothing
  is pre-filled for the other key events of AOP-Wiki.

A key event is "assessed" when a project holds a key-event assessment of it or a
KER assessment that names it at either end. Only the key event's id, title and
level are read from those records, which is AOP-Wiki structure and nothing else.
"""

from __future__ import annotations

from backend.export.source_licence import as_licence, quote_for_release
from backend.retrieval.licence import classify


def assessed_kes(conn, project_ids: list[str] | None = None) -> dict[str, dict]:
    """``{ke_id: {"title", "level"}}`` for the key events these projects assessed.

    ``None`` means every project (an administrator, or the installation-wide
    explorer). An empty list means none, never "no filter".
    """
    if project_ids is not None and not project_ids:
        return {}
    if project_ids is None:
        marks, params = "", []
    else:
        marks, params = ",".join("?" for _ in project_ids), list(project_ids)
    out: dict[str, dict] = {}

    def add(ke_id, title, level) -> None:
        if not ke_id:
            return
        entry = out.setdefault(str(ke_id), {"title": "", "level": ""})
        entry["title"] = entry["title"] or title or ""
        entry["level"] = entry["level"] or level or ""

    where = f" AND pi.project_id IN ({marks})" if marks else ""
    for row in conn.execute(
            "SELECT k.ke_id, json_extract_string(k.payload,'$.structure.title'), "
            "json_extract_string(k.payload,'$.structure.biological_organization_level') "
            "FROM project_items pi JOIN ke_evaluations k ON k.id = pi.item_id "
            f"WHERE pi.item_kind='ke_eval'{where}", params).fetchall():
        add(*row)
    where = f" AND ep.project_id IN ({marks})" if marks else ""
    for end in ("upstream_ke", "downstream_ke"):
        for row in conn.execute(
                f"SELECT COALESCE(json_extract_string(e.payload,'$.{end}.aop_wiki_id'), "
                f"json_extract_string(e.payload,'$.{end}.id')), "
                f"json_extract_string(e.payload,'$.{end}.title'), "
                f"json_extract_string(e.payload,'$.{end}.biological_organization_level') "
                "FROM evaluations e JOIN evaluation_projects ep "
                f"ON ep.evaluation_id = e.id WHERE 1=1{where}", params).fetchall():
            add(*row)
    return out


def source_licence_of(conn, method_id: str) -> str:
    """The licence of the first source a method row cites, or ``UNKNOWN``.

    A licence is never inferred (NF-04): a row with no source record is cut like
    any other unknown one.
    """
    row = conn.execute(
        "SELECT s.licence FROM catalogue_method_ref r JOIN source_record s "
        "ON s.id = r.source_id WHERE r.method_id=? ORDER BY r.role, r.source_id LIMIT 1",
        [method_id]).fetchone()
    return row[0] if row else "UNKNOWN"


def cut_quotes(conn, method: dict, *, inside: bool) -> dict:
    """The method row with its quote cut for a reader outside the project.

    ``inside`` is True for a member of a project that assessed a key event the
    row is linked to; that reader sees the stored quote. The stored quote itself
    is never changed.
    """
    if inside:
        return method
    licence = as_licence(classify(source_licence_of(conn, method["id"])))
    out = dict(method)
    for key in ("quote", "link_quote"):
        if key in out:
            out[key] = quote_for_release(out[key], licence)
    return out
