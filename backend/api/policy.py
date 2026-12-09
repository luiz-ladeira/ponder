"""What each route requires, in one table, enforced by one middleware.

Why a registry rather than a dependency on each of the 46 route functions: the
failure mode of per-route guards is omission. A new endpoint written next month
gets no decorator, nobody notices, and it is open. Here the default is DENY —
a route absent from this table is refused with a message telling the developer
to classify it, so forgetting fails loudly in the first test run instead of
quietly in production.

Capabilities come from ``accounts.CAN``:

* ``public``   — no session needed (health, login, the docs page).
* ``read``     — any member of the project the resource belongs to.
* ``validate`` — accept/reject evidence. Curators and above.
* ``assess``   — run, re-run, override, accept-complete. Full access only,
                 because each rewrites or supersedes the assessment itself.
* ``admin``    — installation-wide: settings, the AOP-Wiki snapshot, user and
                 project administration.

Project resolution is implicit: where a path carries ``eval_id`` the middleware
looks up which project that evaluation belongs to, so a route cannot forget to
scope itself.
"""
from __future__ import annotations

#: (METHOD, path-template). Templates are as FastAPI registers them —
#: WITHOUT an /api prefix, because the dev proxy rewrites /api/x to /x.
#: (METHOD, path-template) -> capability. Path templates are the ones FastAPI
#: registered, so this table is checked against app.routes by a test.
ROUTE_POLICY: dict[tuple[str, str], str] = {
    # ── open ──────────────────────────────────────────────────────────────
    ("GET", "/health"): "public",
    ("GET", "/docs-page"): "public",
    ("GET", "/woe/rollup-modes"): "public",      # explains the rubric, holds no data
    ("GET", "/topics"): "public",                # the topic registry, static
    ("GET", "/auth/mode"): "public",      # says whether a token is needed
    ("POST", "/auth/login"): "public",
    ("POST", "/auth/logout"): "public",          # guards itself on the token
    ("GET", "/auth/me"): "public",               # 401s on its own
    ("POST", "/auth/password"): "public",        # 401s on its own
    ("POST", "/auth/api-key"): "public",         # 401s on its own
    ("PATCH", "/auth/profile"): "public",        # 401s on its own
    ("POST", "/auth/stream-ticket"): "public",   # 401s on its own
    ("GET", "/auth/models"): "public",           # the model list, no data
    ("POST", "/auth/register"): "public",        # require_admin on the route

    # ── signed in, but not project-scoped ─────────────────────────────────
    # Reference lookups against AOP-Wiki and Europe PMC. They expose no
    # assessment, but they do spend an upstream quota, so they need a session.
    ("GET", "/ker/find"): "signed_in",
    ("GET", "/ker/{ker_id}"): "signed_in",
    ("GET", "/ke/search"): "signed_in",
    ("GET", "/aopwiki/latest"): "signed_in",
    ("GET", "/prompts"): "signed_in",
    ("GET", "/prompts/{prompt_id}"): "signed_in",
    ("GET", "/settings/status"): "signed_in",    # reports whether keys are set
    ("POST", "/search-strategy"): "signed_in",   # drafts a query, stores nothing
    # Lists, filtered to the caller's projects inside the handler.
    ("GET", "/evaluations"): "signed_in",
    ("GET", "/evaluations/{ker_id}"): "signed_in",
    ("GET", "/statements"): "signed_in",
    ("GET", "/statements/stats"): "signed_in",
    # Job progress. Scoped by job ownership in the handler, not by project:
    # a job exists before its evaluation does.
    ("GET", "/jobs/{job_id}"): "signed_in",
    ("GET", "/jobs/{job_id}/stream"): "signed_in",
    ("POST", "/jobs/{job_id}/cancel"): "signed_in",
    ("GET", "/aopwiki/download/{job_id}/stream"): "signed_in",
    # Starting an assessment needs a project, checked in the handler against
    # the project_id in the request body rather than the path.
    ("POST", "/evaluate"): "signed_in",

    # ── project-scoped reads ──────────────────────────────────────────────
    # What a curator may see: the assessment itself and the evidence behind it.
    ("GET", "/evaluation/{eval_id}"): "read",
    ("GET", "/evaluation/{eval_id}/anchors"): "read",
    ("GET", "/evaluation/{eval_id}/completeness"): "export",
    # Reviewing is a read of the assessment, but it reports on how the
    # assessment was produced, so it sits with the audit surfaces.
    ("GET", "/evaluation/{eval_id}/statements"): "read",
    ("GET", "/evaluation/{eval_id}/prompts"): "export",
    ("GET", "/evaluation/{eval_id}/report"): "export",
    ("GET", "/evaluation/{eval_id}/report.html"): "export",
    ("GET", "/evaluation/{eval_id}/aopwiki.html"): "export",
    ("GET", "/evaluation/{eval_id}/aopwiki.zip"): "export",
    ("GET", "/evaluation/{eval_id}/session-log"): "export",
    ("GET", "/evaluation/{eval_id}/xml"): "export",
    ("GET", "/evaluation/{eval_id}/graph"): "export",
    # Non-mutating by contract — the endpoint hashes the record before and
    # after and refuses to store a review that moved anything.
    ("POST", "/evaluations/{eval_id}/review"): "export",

    # ── reviewing evidence ────────────────────────────────────────────────
    ("POST", "/evaluation/{eval_id}/validate"): "validate",
    ("POST", "/statements/{statement_id}/validate"): "validate",

    # ── authoring the assessment ──────────────────────────────────────────
    # Each of these rewrites or supersedes the assessment, which is why a
    # curator is refused: they would be able to overwrite what they review.
    ("POST", "/evaluation/{eval_id}/reassess"): "assess",
    ("POST", "/evaluation/{eval_id}/override"): "assess",
    ("DELETE", "/evaluation/{eval_id}/override/{consideration_key}"): "assess",
    ("POST", "/evaluation/{eval_id}/accept-complete"): "assess",
    ("POST", "/evaluation/{eval_id}/retry-unread"): "assess",

    # ── installation-wide ─────────────────────────────────────────────────
    ("POST", "/settings"): "admin",              # holds the shared API keys
    ("POST", "/aopwiki/download"): "admin",      # replaces the snapshot for everyone
    ("POST", "/statements/backfill-ids"): "admin",   # rewrites stored rows
    ("GET", "/aopwiki/debug"): "admin",
    ("GET", "/db/debug"): "admin",

    # ── user and project administration ───────────────────────────────────
    # The whole /admin surface is admin-capability. Listed route by route
    # rather than by prefix: a prefix rule would also cover an /admin route
    # added later that should have been narrower, and the point of this table
    # is that nothing is classified by accident.
    ("GET", "/admin/overview"): "admin",
    ("POST", "/admin/users"): "admin",
    ("PATCH", "/admin/users/{user_id}"): "admin",
    ("POST", "/admin/projects"): "admin",
    ("PATCH", "/admin/projects/{project_id}"): "admin",
    ("POST", "/admin/projects/{project_id}/members"): "admin",
    ("DELETE", "/admin/projects/{project_id}/members/{user_id}"): "admin",
    ("DELETE", "/admin/users/{user_id}"): "admin",
    ("DELETE", "/admin/evaluations/{eval_id}"): "admin",
    ("DELETE", "/admin/statements/{statement_id}"): "admin",
    ("PATCH", "/admin/statements/{statement_id}"): "admin",
    ("DELETE", "/admin/projects/{project_id}"): "admin",
    ("PATCH", "/admin/evaluations/{eval_id}/project"): "admin",
    ("PATCH", "/admin/kers/{ker_id}/projects"): "admin",
    ("DELETE", "/admin/kers/{ker_id}"): "admin",

    # Which projects the caller may open. Signed in, not admin: every user
    # needs it to choose where their work goes, and it returns only their own.
    ("GET", "/projects"): "signed_in",
    # The rule itself, so the interface offers only what the server allows.
    ("GET", "/capabilities"): "signed_in",
    ("GET", "/admin/rights"): "admin",
    ("PUT", "/admin/rights"): "admin",
    # Who shares this project. Any member may see it; the middleware resolves
    # the project from the path, so a non-member gets 404.
    ("GET", "/projects/{project_id}/members"): "read",
    # Starting a project needs no project: any signed-in user may, and
    # becomes its project administrator.
    ("POST", "/projects"): "signed_in",
    # Managing membership of a project you administer. `administer` is
    # held by full access, so a project administrator reaches these
    # without being a system administrator.
    ("POST", "/projects/{project_id}/members"): "administer",
    ("DELETE", "/projects/{project_id}/members/{user_id}"): "administer",
}

# The AOP layer's routes, kept in their own module so this file and that one are
# edited independently. Merged here, so default-deny still covers them.
from backend.api.aop_policy import AOP_ROUTE_POLICY

ROUTE_POLICY.update(AOP_ROUTE_POLICY)

#: Paths the middleware ignores entirely: FastAPI's own docs and the SPA.
#: Matched EXACTLY or as a directory prefix, never as a bare string prefix —
#: "/docs" as a loose prefix also exempted "/docs-page", which is a real route.
EXEMPT_EXACT = frozenset({"/openapi.json", "/docs", "/redoc",
                          "/docs/oauth2-redirect"})
EXEMPT_PREFIXES = ("/assets/", "/favicon", "/static/")


def is_exempt(path: str) -> bool:
    return path in EXEMPT_EXACT or path.startswith(EXEMPT_PREFIXES)


def policy_for(method: str, path_template: str) -> str | None:
    """The capability a route requires, or None when it is unclassified."""
    return ROUTE_POLICY.get((method.upper(), path_template))


def iter_routes(app):
    """Every (method, path, route) the app serves, including included routers.

    This FastAPI version wraps an included router in an opaque ``_IncludedRouter``
    that exposes ``original_router`` rather than ``routes``. A flat walk over
    ``app.routes`` therefore misses every route such a router carries — which
    would let an audit pass while auditing nothing, so the recursion is here
    once and both the middleware and the test use it.
    """
    out = []

    def walk(routes, prefix=""):
        for r in routes:
            inner = getattr(r, "original_router", None)
            if inner is not None:
                walk(getattr(inner, "routes", []), prefix)
                continue
            sub = getattr(r, "routes", None)
            if sub:
                walk(sub, prefix + str(getattr(r, "prefix", "") or ""))
                continue
            path = prefix + str(getattr(r, "path", ""))
            for m in sorted(getattr(r, "methods", set()) or set()):
                if m in ("HEAD", "OPTIONS"):
                    continue
                out.append((m, path, r))
    walk(app.routes)
    return out


def resolve_route(app, scope):
    """The path template and params for a request, resolved by the router.

    Needed because a BaseHTTPMiddleware runs BEFORE routing, so
    ``scope['route']`` is not set yet. Reading it there silently returned None
    for every request, and a policy that cannot identify the route lets
    everything through — which is exactly the hole this module exists to close.
    """
    from starlette.routing import Match

    best = None
    for _m, path, route in iter_routes(app):
        match, child = route.matches(scope)
        if match == Match.FULL:
            return path, (child or {}).get("path_params", {})
        if match == Match.PARTIAL and best is None:
            best = (path, (child or {}).get("path_params", {}))
    return best if best else (None, {})
