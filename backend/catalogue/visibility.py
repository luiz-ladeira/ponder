"""
Who may see a catalogue row: the one read-layer filter (custom methods).

Rows that were extracted or seeded keep the rules of ``scope.py``: they are
governed by the key events a project assessed, and this module lets them all
through. A row a user typed by hand (``origin = 'user_entered'``) has its own
audience, set by its author:

* ``private``   the author only;
* ``projects``  the author and the members of the projects it was shared into
  (``project_items`` with item kind ``catalogue_row``);
* ``platform``  every approved user. This is an explicit exception to the rule
  that a user sees catalogue rows only for key events assessed in their
  projects, and the author consents to it in writing when choosing it.

Every consumer asks this module and nobody else: the lists, the detail route,
the by-key-event view, coverage, the reuse matcher, the CSV, JSON and EMOD
exports, the EMOD assay view, the reference list and the per-field quotes. A
second copy of the rule in a handler is how one of them comes to disagree.

A caller that passes no viewer is read as an anonymous one, who sees only what
the platform may see. Leaving the argument out therefore hides rows; it never
shows them.
"""

from __future__ import annotations

from dataclasses import dataclass

USER_ENTERED = "user_entered"
VISIBILITIES = ("private", "projects", "platform")


@dataclass(frozen=True)
class Viewer:
    """Who is asking. ``project_ids`` is ``None`` for an administrator (every project)."""
    user_id: str = ""
    project_ids: tuple[str, ...] | None = ()


ANONYMOUS = Viewer()


def viewer_of(caller, project_ids) -> Viewer:
    """The viewer for a request: the signed-in caller and the projects they may read."""
    if caller is None:
        return ANONYMOUS
    return Viewer(getattr(caller, "user_id", "") or "",
                  None if project_ids is None else tuple(project_ids))


def clause(viewer: Viewer | None, alias: str = "m") -> tuple[str, list]:
    """``(sql, params)``: a predicate on ``catalogue_method`` aliased ``alias``."""
    viewer = viewer or ANONYMOUS
    a = alias
    parts = [f"{a}.origin <> '{USER_ENTERED}'", f"{a}.visibility = 'platform'"]
    params: list = []
    if viewer.user_id:
        parts.append(f"{a}.created_by = ?")
        params.append(viewer.user_id)
    shared = ("EXISTS (SELECT 1 FROM project_items pi WHERE pi.item_kind = 'catalogue_row' "
              f"AND pi.item_id = {a}.id")
    if viewer.project_ids is None:
        parts.append(f"({a}.visibility = 'projects' AND {shared}))")
    elif viewer.project_ids:
        marks = ",".join("?" for _ in viewer.project_ids)
        parts.append(f"({a}.visibility = 'projects' AND {shared} AND pi.project_id IN ({marks})))")
        params.extend(viewer.project_ids)
    return "(" + " OR ".join(parts) + ")", params


def visible(conn, method_id: str, viewer: Viewer | None) -> bool:
    """Whether ``viewer`` may see the method row ``method_id``."""
    sql, params = clause(viewer)
    return conn.execute(f"SELECT 1 FROM catalogue_method m WHERE m.id=? AND {sql}",
                        [method_id, *params]).fetchone() is not None


def visible_ids(conn, ids: list[str], viewer: Viewer | None) -> set[str]:
    """The subset of ``ids`` that ``viewer`` may see."""
    if not ids:
        return set()
    sql, params = clause(viewer)
    marks = ",".join("?" for _ in ids)
    return {r[0] for r in conn.execute(
        f"SELECT m.id FROM catalogue_method m WHERE m.id IN ({marks}) AND {sql}",
        [*ids, *params]).fetchall()}


def present(row: dict, viewer: Viewer | None) -> dict:
    """The row as ``viewer`` may read it: another user's identity is left out."""
    viewer = viewer or ANONYMOUS
    if row.get("origin") == USER_ENTERED and row.get("created_by") != viewer.user_id:
        row = {k: v for k, v in row.items() if k not in ("created_by", "created_at")}
        row["own"] = False
    elif row.get("origin") == USER_ENTERED:
        row = dict(row, own=True)
    return row
