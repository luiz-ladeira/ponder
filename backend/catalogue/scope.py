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
from backend.store.entities_db import ke_directory


def assessed_kes(conn, project_ids: list[str] | None = None) -> dict[str, dict]:
    """``{ke_id: {"title", "level", "aops"}}``: the catalogue's view of ``ke_directory``."""
    return {k: {"title": v["title"], "level": v["level"], "aops": sorted(v["aops"])}
            for k, v in ke_directory(conn, project_ids).items()}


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
    if out.get("field_quotes"):
        out["field_quotes"] = {k: dict(v, quote=quote_for_release(v["quote"], licence))
                               for k, v in out["field_quotes"].items()}
    return out
