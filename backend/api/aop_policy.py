"""What each AOP route requires, in the same vocabulary as ``ROUTE_POLICY``.

Kept in its own module so ``policy.py`` gains one import and one update rather
than a block of entries: the two files are edited by different lanes, and the
default-deny rule is what matters, not where the rows live. ``policy.py`` merges
this table into ``ROUTE_POLICY`` at import, so an AOP route that is added later
without an entry here is still refused by default and still fails the
route-classification test.

**Scoping, resolved (NA-05).** This module used to carry a note saying that AOP
evaluations were not project-scoped, because the middleware could resolve a
project from ``eval_id``, ``project_id`` or ``statement_id`` and an AOP route
carries ``aop_eval_id``. The consequence was not small: every one of these
routes was classified "any signed-in user", so each of them returned any AOP in
the installation to anybody who held an account — including the titles of
user-authored key events, which are the part of an unpublished assessment that
names what somebody is working on.

``project_items`` now holds the AOP evaluations, and ``auth.ITEM_PARAMS`` maps
``aop_eval_id`` to it, so these rows say what they always should have said: a
read needs ``read`` on a project holding the AOP, an assessment needs
``assess``, and editing the structure needs ``assess`` as well, because adding
or deleting a relationship changes what the assessment is about.

Two routes stay unscoped, and both name no AOP of this installation:
``/aop/{aop_id}/preview`` reads AOP-Wiki, and ``/aop/ke/reconcile`` reads the
loaded snapshot. They are ``approved`` for the reason ``/ker/{ker_id}`` is: no
assessment is exposed, but an upstream quota is spent.
"""

from __future__ import annotations

AOP_ROUTE_POLICY: dict[tuple[str, str], str] = {
    # ── reference lookups: no stored assessment is involved ──────────────
    ("GET", "/aop/{aop_id}/preview"): "approved",
    ("GET", "/aop/ke/reconcile"): "approved",

    # ── lists: filtered to the caller's projects INSIDE the handler ──────
    # Classified ``approved`` because a list route names no single resource
    # for the middleware to scope on. The filtering is the handler's and is
    # tested; the entry here is not what protects it.
    ("GET", "/aops"): "approved",

    # ── starting an assembly: the project comes from the request body ────
    ("POST", "/aop/evaluate"): "approved",
    ("POST", "/aop/author"): "approved",

    # ── project-scoped reads ─────────────────────────────────────────────
    # The Handbook-ordered assessment screen (NH-17). A read of the
    # assessment, classified with the other reads.
    ("GET", "/aop/{aop_eval_id}/assessment"): "read",     # QL-1: member of a project holding it
    ("GET", "/aop/{aop_eval_id}"): "read",
    ("GET", "/aop/{aop_eval_id}/page"): "read",
    ("GET", "/aop/{aop_eval_id}/anchors"): "read",
    ("GET", "/aop/{aop_eval_id}/statements"): "read",
    ("GET", "/aop/{aop_eval_id}/report"): "export",
    ("GET", "/aop/{aop_eval_id}/report.html"): "export",
    ("GET", "/aop/{aop_eval_id}/report.pdf"): "export",
    ("GET", "/aop/{aop_eval_id}/export.zip"): "export",
    ("GET", "/aop/{aop_eval_id}/session-log"): "export",

    # ── project-scoped authoring ─────────────────────────────────────────
    # Each of these rewrites what the assessment says or what it is about, so
    # they sit with ``assess`` for the reason the KER reassess route does: a
    # curator who can trigger them can overwrite the thing they were asked to
    # review.
    ("POST", "/aop/{aop_eval_id}/ker/{ker_id}/evaluate"): "assess",
    ("POST", "/aop/{aop_eval_id}/assess"): "assess",
    ("PUT", "/aop/{aop_eval_id}/levels"): "assess",
    ("POST", "/aop/{aop_eval_id}/override"): "assess",   # as the KER override
    ("PUT", "/aop/{aop_eval_id}/structure"): "assess",
    ("DELETE", "/aop/{aop_eval_id}/ker/{ker_id}"): "assess",
    ("DELETE", "/aop/{aop_eval_id}/ke/{ke_id}"): "assess",
    # The workspace revision: each writes the AOP (or the key event it uses), and
    # the two that call a model or fetch papers only run on the user's request.
    ("PUT", "/aop/{aop_eval_id}/overview"): "assess",
    ("POST", "/aop/{aop_eval_id}/development-strategy/draft"): "assess",
    ("PUT", "/aop/{aop_eval_id}/layout"): "assess",
    ("PUT", "/aop/{aop_eval_id}/ke/{ke_id}/annotations"): "assess",
    ("POST", "/aop/{aop_eval_id}/essentiality/extract"): "assess",

    # ── privacy: full access only, like the project's own toggle ─────────
    ("PATCH", "/aop/{aop_eval_id}/visibility"): "administer",
}
