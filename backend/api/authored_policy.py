"""What the authored-entity routes require (NA-06, under NA-05's scoping).

Kept in its own module for the reason ``aop_policy`` is: two lanes editing one
table is a merge conflict on every change. ``policy.py`` merges this in at
import, so an authored route added later without an entry here is still
refused by default and still fails the route-classification test.

**Scoping.** Each entity route carries ``authored_id`` (key events) or
``authored_ker_id`` (relationships), and NA-05's middleware resolves the
project from ``auth.ITEM_PARAMS``. That map currently names ``authored_id``
only, so the relationship parameter needs one line added to it; the lane
report carries that diff. Until NA-05 merges, these routes resolve to no
project and only an administrator reaches them \u2014 which fails closed, and is
why they are classified here as they will be enforced rather than as they
behave today.

**Why ``assess`` for an edit.** An authored key event is used by AOPs that
other people are assessing. Editing it changes what their assessment is about,
which is the same reason ``POST /evaluation/{eval_id}/reassess`` is ``assess``
and not ``validate``: a curator who can rewrite the thing they were asked to
review is not reviewing it.
"""
from __future__ import annotations

AUTHORED_ROUTE_POLICY: dict[tuple[str, str], str] = {
    # ── creating, and the lists ──────────────────────────────────────────
    # No project in the path: the project comes from the caller's active one,
    # checked against their memberships in the handler, exactly as
    # ``POST /evaluate`` does. Phase 2 renames this classification
    # ``approved``; the string here is the one this tree's matrix knows.
    ("POST", "/authored/ke"): "approved",
    ("POST", "/authored/ker"): "approved",
    ("GET", "/authored"): "approved",
    # Forking an AOP-Wiki entity on first edit (NH-11). It creates a local
    # entity in the caller's project and names no stored assessment, so it is
    # classified with the other creations.
    ("POST", "/authored/ke/from-wiki"): "approved",
    ("POST", "/authored/ker/from-wiki"): "approved",
    # The pinned component vocabulary (NH-12). It is a release's controlled
    # list, not anybody's data, and the editor needs it before a record exists.
    ("GET", "/authored/components/vocabulary"): "approved",

    # ── project-scoped reads ─────────────────────────────────────────────
    ("GET", "/authored/ke/{authored_id}"): "read",
    ("GET", "/authored/ke/{authored_id}/versions"): "read",
    ("GET", "/authored/ke/{authored_id}/versions/{version}"): "read",
    ("GET", "/authored/ker/{authored_ker_id}"): "read",
    ("GET", "/authored/ker/{authored_ker_id}/versions"): "read",
    ("GET", "/authored/ker/{authored_ker_id}/versions/{version}"): "read",

    # ── project-scoped writes ────────────────────────────────────────────
    ("PUT", "/authored/ke/{authored_id}"): "assess",
    ("PUT", "/authored/ker/{authored_ker_id}"): "assess",
    ("DELETE", "/authored/ke/{authored_id}"): "assess",
    ("DELETE", "/authored/ker/{authored_ker_id}"): "assess",
    ("POST", "/authored/ke/{authored_id}/fork"): "assess",
    ("POST", "/authored/ker/{authored_ker_id}/fork"): "assess",

    # ── privacy: full access only ────────────────────────────────────────
    ("PATCH", "/authored/ke/{authored_id}/visibility"): "administer",
    ("PATCH", "/authored/ker/{authored_ker_id}/visibility"): "administer",
}
