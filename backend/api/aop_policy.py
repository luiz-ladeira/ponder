"""What each AOP route requires, in the same vocabulary as ``ROUTE_POLICY``.

Kept in its own module so ``policy.py`` gains one import and one update rather
than a block of entries: the two files are edited by different lanes, and the
default-deny rule is what matters, not where the rows live. ``policy.py`` merges
this table into ``ROUTE_POLICY`` at import, so an AOP route that is added later
without an entry here is still refused by default and still fails the
route-classification test.

Scoping note: AOP evaluations are not project-scoped by the middleware yet. The
middleware resolves a project from an ``eval_id``, ``project_id`` or
``statement_id`` path parameter, and an AOP route carries ``aop_eval_id``, which
it does not know. These routes are therefore classified ``signed_in`` and the
AOP record is not filtered by project. That is a real gap and is recorded as a
roadmap item rather than papered over: a KER assessed inside an AOP IS
project-scoped, because it is an ordinary ``evaluations`` row.
"""

from __future__ import annotations

AOP_ROUTE_POLICY: dict[tuple[str, str], str] = {
    # Reference lookups against AOP-Wiki: no assessment is exposed, but they
    # spend an upstream quota, exactly like /ker/{ker_id}.
    ("GET", "/aop/{aop_id}/preview"): "signed_in",
    # Lists and reads. Not project-filtered yet — see the module docstring.
    ("GET", "/aops"): "signed_in",
    ("GET", "/aop/{aop_eval_id}"): "signed_in",
    # Starting an assembly or an assessment. ``assess`` would be the right
    # capability once these are project-scoped; until the middleware can resolve
    # a project from aop_eval_id, a project-scoped capability would resolve to no
    # project and refuse every caller, so the check that actually applies is the
    # one on the KER assessment each of these ends up running.
    ("POST", "/aop/evaluate"): "signed_in",
    ("POST", "/aop/{aop_eval_id}/ker/{ker_id}/evaluate"): "signed_in",
    ("POST", "/aop/{aop_eval_id}/assess"): "signed_in",
    ("PUT", "/aop/{aop_eval_id}/levels"): "signed_in",
    # Authoring an AOP from scratch (roadmap P-09). Same classification as the
    # rest of this table and for the same reason: the middleware cannot resolve
    # a project from ``aop_eval_id``, so a project-scoped capability would
    # resolve to no project and refuse every caller. The assessment each
    # authored relationship ends up running is the check that applies.
    ("POST", "/aop/author"): "signed_in",
    ("PUT", "/aop/{aop_eval_id}/structure"): "signed_in",
    ("DELETE", "/aop/{aop_eval_id}/ker/{ker_id}"): "signed_in",
    ("DELETE", "/aop/{aop_eval_id}/ke/{ke_id}"): "signed_in",
    # Reconciliation lookups against the loaded snapshot: no assessment is
    # exposed, exactly like ``GET /ke/search``.
    ("GET", "/aop/ke/reconcile"): "signed_in",
    # Exports.
    ("GET", "/aop/{aop_eval_id}/report"): "signed_in",
    ("GET", "/aop/{aop_eval_id}/aopwiki.zip"): "signed_in",
}
