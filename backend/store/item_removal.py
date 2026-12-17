"""Deleting one item, and deleting a project's own items.

The three levels are independent. A KER assessment, a key event assessment and
an AOP are each deleted on their own and never take another level with them:

* deleting a KER leaves the key events and every AOP that listed it. An AOP's
  link to the deleted KER stays in its structure, goes back to ``pending`` and
  loses its ``evaluation_id``, so the AOP still loads and shows the
  relationship as not yet assessed;
* deleting an AOP leaves its KERs and key events;
* deleting a key event assessment leaves KERs and AOPs.

What goes is the item's own rows: the record, its project links, its notes and
the statement uses it imported from the bank. The statements it grounded itself,
their votes and the bank rows stay, as they do for the administrator's delete
(a statement is evidence read out of a paper, not part of one assessment).
"""
from __future__ import annotations

import logging

log = logging.getLogger(__name__)

#: kind -> (table, project_items kind or None when evaluation_projects places it)
KINDS = {"ke_eval": ("ke_evaluations", "ke_eval"),
         "aop_eval": ("aop_evaluations", "aop_eval"),
         "evaluation": ("evaluations", None)}


def resolve(store, kind: str, item_id: str) -> str | None:
    """The row id, or None when there is no such item. An AOP may be named by its PA code."""
    if kind not in KINDS:
        return None
    if kind == "aop_eval":
        from backend.store.aop_db import AopStore
        item_id = AopStore(store).resolve_eval_id(item_id)
    table = KINDS[kind][0]
    found = store.conn.execute(f"SELECT 1 FROM {table} WHERE id=?", [item_id]).fetchone()
    return item_id if found else None


def projects_of(store, kind: str, item_id: str) -> list[str]:
    if kind == "evaluation":
        return store.projects_of_evaluation(item_id)
    from backend.store import entities_db
    return entities_db.projects_of_item(store.conn, kind, item_id)


def authors_of(store, kind: str, item_id: str) -> set[str]:
    """Who placed the item in a project first-hand: the ``added_by`` of its links."""
    if kind == "evaluation":
        sql, args = ("SELECT added_by FROM evaluation_projects WHERE evaluation_id=?",
                     [item_id])
    else:
        sql, args = ("SELECT added_by FROM project_items WHERE item_kind=? AND item_id=?",
                     [kind, item_id])
    return {r[0] for r in store.conn.execute(sql, args).fetchall() if r[0]}


def own_visibility(store, kind: str, item_id: str) -> str:
    """The stored level, ``inherit`` when none. Read raw: sharing being off must not hide it."""
    table = KINDS[kind][0]
    row = store.conn.execute(f"SELECT visibility FROM {table} WHERE id=?",
                             [item_id]).fetchone()
    return (row[0] if row and row[0] else "inherit")


def may_manage(store, caller, kind: str, item_id: str) -> bool:
    """A tool administrator, an owner of a project holding the item, or its author."""
    if getattr(caller, "is_admin", False):
        return True
    uid = getattr(caller, "user_id", None)
    if not uid:
        return False
    for pid in projects_of(store, kind, item_id):
        row = store.conn.execute("SELECT owner_id FROM projects WHERE id=?",
                                 [pid]).fetchone()
        if row and row[0] == uid:
            return True
    return uid in authors_of(store, kind, item_id)


def delete_item(store, kind: str, item_id: str) -> dict:
    """Remove one item and nothing at another level. Children first."""
    conn = store.conn
    table, link_kind = KINDS[kind]
    kept: dict = {}
    if kind == "evaluation":
        _detach_from_aops(store, item_id)
        conn.execute("DELETE FROM evaluation_projects WHERE evaluation_id=?", [item_id])
        conn.execute("DELETE FROM corpus_manifest WHERE evaluation_id=?", [item_id])
        kept["validations"] = conn.execute(
            "SELECT COUNT(*) FROM user_validations WHERE evaluation_id=?",
            [item_id]).fetchone()[0]
    else:
        conn.execute("DELETE FROM project_items WHERE item_kind=? AND item_id=?",
                     [link_kind, item_id])
        if kind == "aop_eval":
            conn.execute("DELETE FROM aop_ker_links WHERE aop_eval_id=?", [item_id])
            conn.execute("DELETE FROM authored_usage WHERE aop_eval_id=?", [item_id])
    conn.execute("DELETE FROM statement_use WHERE evaluation_id=? AND origin='bank'",
                 [item_id])
    conn.execute("DELETE FROM item_notes WHERE item_kind=? AND item_id=?",
                 [link_kind or "ker_eval", item_id])
    conn.execute(f"DELETE FROM {table} WHERE id=?", [item_id])
    log.info("deleted %s %s", kind, item_id)
    return kept


def _detach_from_aops(store, evaluation_id: str) -> None:
    """Every AOP that pointed at this KER assessment keeps the link, unassessed."""
    from backend.models.aop import LinkStatus
    from backend.store.aop_db import AopStore
    aops = AopStore(store)
    ids = [r[0] for r in store.conn.execute(
        "SELECT DISTINCT aop_eval_id FROM aop_ker_links WHERE evaluation_id=?",
        [evaluation_id]).fetchall()]
    for aop_eval_id in ids:
        record = aops.get(aop_eval_id)
        if record is None:
            continue
        for link in record.ker_links:
            if link.evaluation_id == evaluation_id:
                link.evaluation_id = None
                link.status = LinkStatus.PENDING
                record.progress_log.append(
                    f"The assessment of relationship {link.ker_id} was deleted; "
                    f"the relationship stays in the AOP, not yet assessed.")
        aops.save(record)


def legacy_project(store) -> str | None:
    row = store.conn.execute("SELECT id FROM projects WHERE name='Legacy' LIMIT 1").fetchone()
    return row[0] if row else None


def delete_project_entries(store, project_id: str) -> dict:
    """What deleting a project does to the items it holds.

    * in another project too: only this link goes;
    * alone here and private: deleted;
    * alone here and not private (shared, or following the project): kept, and
      moved to the Legacy project so it is still reachable.

    An authored key event or relationship that an AOP still uses is kept the same way.
    """
    from backend.store import entities_db
    from backend.store.authored_db import AuthoredStore, EntityInUse
    conn = store.conn
    legacy = legacy_project(store)
    counts = {"deleted": 0, "kept": 0, "unlinked": 0}

    def settle(kind: str, item_id: str, others: list[str], private: bool,
               delete) -> None:
        if others:
            counts["unlinked"] += 1
            return
        if private:
            try:
                delete()
                counts["deleted"] += 1
                return
            except EntityInUse:
                pass
        counts["kept"] += 1
        if legacy and legacy != project_id:
            if kind == "evaluation":
                store.set_evaluation_projects(item_id, [legacy], allow_share=True)
            else:
                entities_db.add_item_to_project(conn, project_id=legacy, kind=kind,
                                                item_id=item_id, allow_share=True)

    eval_ids = [r[0] for r in conn.execute(
        "SELECT evaluation_id FROM evaluation_projects WHERE project_id=?",
        [project_id]).fetchall()]
    for eid in eval_ids:
        others = [p for p in projects_of(store, "evaluation", eid) if p != project_id]
        settle("evaluation", eid, others, own_visibility(store, "evaluation", eid) == "private",
               lambda eid=eid: delete_item(store, "evaluation", eid))
    items = conn.execute("SELECT item_kind, item_id FROM project_items WHERE project_id=?",
                         [project_id]).fetchall()
    # AOPs and key events first, authored entities last, so an authored entity
    # used only by AOPs deleted just now is free to go.
    for kind, item_id in sorted(items, key=lambda r: r[0].startswith("authored")):
        others = [p for p in entities_db.projects_of_item(conn, kind, item_id)
                  if p != project_id]
        if kind in KINDS:
            private = own_visibility(store, kind, item_id) == "private"
            settle(kind, item_id, others, private,
                   lambda kind=kind, item_id=item_id: delete_item(store, kind, item_id))
        elif kind in ("authored_ke", "authored_ker"):
            row = conn.execute("SELECT visibility FROM authored_entities WHERE id=?",
                               [item_id]).fetchone()
            private = bool(row and row[0] == "private")

            def drop(item_id=item_id, kind=kind):
                AuthoredStore(store).soft_delete(item_id)
                conn.execute("DELETE FROM project_items WHERE item_kind=? AND item_id=?",
                             [kind, item_id])
            settle(kind, item_id, others, private, drop)
    return counts
