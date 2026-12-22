"""What each route requires, in one table, enforced by one middleware.

Why a registry rather than a dependency on each of the 46 route functions: the
failure mode of per-route guards is omission. A new endpoint written next month
gets no decorator, nobody notices, and it is open. Here the default is DENY —
a route absent from this table is refused with a message telling the developer
to classify it, so forgetting fails loudly in the first test run instead of
quietly in production.

Capabilities come from ``accounts.CAN``:

* ``public``   — no session needed (health, login, the docs page).
* ``signed_in``— any account with a live session, INCLUDING one still awaiting
                 approval. Deliberately tiny: see ``PENDING_ALLOWLIST``.
* ``approved`` — an account an administrator has admitted to the installation.
                 Almost everything that was ``signed_in`` is now this.
* ``read``     — any member of the project the resource belongs to.
* ``validate`` — accept/reject evidence. Curators and above.
* ``assess``   — run, re-run, override, accept-complete. Full access only,
                 because each rewrites or supersedes the assessment itself.
* ``admin``    — installation-wide: settings, the AOP-Wiki snapshot, user and
                 project administration.
* ``integrity``: checking and repairing consistency across the database files.
                 Administrators only, with a refusal that names what it guards.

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
    # NM-07, the methods catalogue. Reads are classified with the other reads
    # of curated content; the one write is the curator's confirmation of a
    # model-drafted row, which NM-10 requires be attributable to a person.
    ("GET", "/catalogue/fields"): "approved",
    ("GET", "/catalogue/units"): "approved",
    # NM-05. Whether the Methods2AOP seed ran and whether its pinned data is
    # still intact. Read-only and carries no row contents, so it sits with the
    # other catalogue reads rather than behind admin: an operator looking at an
    # empty catalogue needs to know why without being an administrator.
    ("GET", "/catalogue/seed-status"): "approved",
    # Read-only report of stored links to key events the snapshot lacks (administrators).
    ("GET", "/catalogue/key-event-check"): "admin",
    ("GET", "/catalogue/sources"): "approved",
    ("GET", "/catalogue/methods"): "approved",
    ("GET", "/catalogue/methods/{method_id}"): "approved",
    ("GET", "/catalogue/key-events/{ke_id}/methods"): "approved",
    # The Methods tab. Every approved user reads the explorer and the reference
    # list (D1 C); a quote is cut for a reader outside the project that assessed
    # the key event. The project view is read through project membership.
    ("GET", "/catalogue/reference-methods"): "approved",
    ("GET", "/catalogue/explore"): "approved",
    ("GET", "/catalogue/projects/{project_id}/methods"): "read",
    # Catalogue phases 3 to 5. Proposing needs full access (it spends the caller's
    # model quota on the assessment's papers); deciding on a proposal is a curator's
    # act, named in the record; coverage is a read; the export is a release surface.
    ("POST", "/catalogue/evaluations/{eval_id}/extract"): "assess",
    ("GET", "/catalogue/projects/{project_id}/drafts"): "validate",
    ("POST", "/catalogue/projects/{project_id}/methods/{method_id}/decision"): "validate",
    ("GET", "/catalogue/projects/{project_id}/coverage"): "read",
    ("GET", "/catalogue/projects/{project_id}/export"): "export",
    # Custom methods, typed by hand. Entering one is a curator's act in a project; the
    # edit, visibility and delete routes name the row, and the handler lets through only
    # its author or the owner of a project it is shared into (anybody else gets a 404).
    # A method is entered by any approved user, as its author owns it; sharing into a
    # project is checked against the caller's membership in the handler.
    ("POST", "/catalogue/custom-methods"): "approved",
    ("PATCH", "/catalogue/custom-methods/{method_id}"): "approved",
    ("POST", "/catalogue/custom-methods/{method_id}/visibility"): "approved",
    ("DELETE", "/catalogue/custom-methods/{method_id}"): "approved",
    # ── open ──────────────────────────────────────────────────────────────
    ("GET", "/health"): "public",
    ("GET", "/docs-page"): "public",
    ("GET", "/woe/rollup-modes"): "public",      # explains the rubric, holds no data
    ("GET", "/topics"): "public",                # the topic registry, static
    ("GET", "/auth/mode"): "public",      # says whether a token is needed
    ("POST", "/auth/login"): "public",
    # These used to be "public" with a dependency on the route doing the work.
    # Two mechanisms deciding the same question is one mechanism too many: the
    # table now says what each needs, and the middleware enforces it before the
    # handler runs.
    ("POST", "/auth/logout"): "signed_in",
    ("GET", "/auth/me"): "signed_in",
    ("GET", "/auth/pending-status"): "signed_in",
    ("POST", "/auth/password"): "signed_in",     # a pending account may still
                                                  # replace a password an admin set
    ("POST", "/auth/api-key"): "approved",
    ("PATCH", "/auth/profile"): "approved",
    ("POST", "/auth/stream-ticket"): "approved",
    ("GET", "/auth/models"): "approved",         # names the provider in use
    ("POST", "/auth/register"): "admin",         # invitation only
    # ── ORCID (NS-02, NS-03) ──────────────────────────────────────────
    # The first three are reachable without a session, because somebody who
    # has not signed in yet is exactly who uses them. Each is rate limited
    # (LS-33) and each refuses in one way, naming nothing.
    ("GET", "/auth/orcid/start"): "public",
    ("GET", "/auth/orcid/callback"): "public",
    ("POST", "/auth/exchange"): "public",
    # Linking happens from the owner's own session and nowhere else.
    ("POST", "/auth/orcid/link"): "approved",

    # ── signed in, but not project-scoped ─────────────────────────────────
    # Reference lookups against AOP-Wiki and Europe PMC. They expose no
    # assessment, but they do spend an upstream quota, so they need a session.
    ("GET", "/ker/find"): "approved",
    ("GET", "/ker/{ker_id}"): "approved",
    ("GET", "/ke/search"): "approved",
    ("GET", "/aopwiki/latest"): "approved",
    ("GET", "/prompts"): "approved",
    ("GET", "/prompts/{prompt_id}"): "approved",
    ("GET", "/settings/status"): "approved",    # reports whether keys are set
    ("GET", "/sources/status"): "approved",     # Europe PMC and NCBI PMC probes; no user data
    ("POST", "/search-strategy"): "approved",   # drafts a query, stores nothing
    ("POST", "/evaluation/override/check-reference"): "approved",   # Europe PMC lookup, stores nothing
    # Lists, filtered to the caller's projects inside the handler.
    ("GET", "/evaluations"): "approved",
    ("GET", "/evaluations/{ker_id}"): "approved",
    ("GET", "/statements"): "approved",
    ("GET", "/statements/stats"): "approved",
    # Job progress. Scoped by job ownership in the handler, not by project:
    # a job exists before its evaluation does.
    ("GET", "/jobs"): "approved",           # the caller's own jobs only
    ("GET", "/jobs/{job_id}"): "approved",
    ("GET", "/jobs/{job_id}/stream"): "approved",
    ("POST", "/jobs/{job_id}/cancel"): "approved",
    ("GET", "/aopwiki/download/{job_id}/stream"): "approved",
    # Starting an assessment needs a project, checked in the handler against
    # the project_id in the request body rather than the path.
    ("POST", "/evaluate"): "approved",

    # ── project-scoped reads ──────────────────────────────────────────────
    # What a curator may see: the assessment itself and the evidence behind it.
    ("GET", "/evaluation/{eval_id}"): "read",
    ("GET", "/evaluation/{eval_id}/anchors"): "read",
    ("GET", "/evaluation/{eval_id}/paragraph"): "read",
    ("GET", "/evaluation/{eval_id}/strategy"): "read",
    ("GET", "/evaluation/{eval_id}/completeness"): "export",
    # TX-03. Read-only, and classified with the other export-facing reads: it says
    # what an export would rest on, and a user who may see the completeness figure
    # may see the evidence-adequacy figures beside it.
    ("GET", "/evaluation/{eval_id}/export-fitness"): "export",
    # Reviewing is a read of the assessment, but it reports on how the
    # assessment was produced, so it sits with the audit surfaces.
    ("GET", "/evaluation/{eval_id}/statements"): "read",
    ("GET", "/evaluation/{eval_id}/prompts"): "export",
    ("GET", "/evaluation/{eval_id}/report"): "export",
    ("GET", "/evaluation/{eval_id}/report.html"): "export",
    ("GET", "/evaluation/{eval_id}/report.pdf"): "export",
    ("GET", "/evaluation/{eval_id}/export.zip"): "export",
    ("GET", "/evaluation/{eval_id}/session-log"): "export",
    ("GET", "/evaluation/{eval_id}/graph"): "export",
    # Non-mutating by contract — the endpoint hashes the record before and
    # after and refuses to store a review that moved anything.
    ("POST", "/evaluations/{eval_id}/review"): "export",

    # ── key events (NA-10, NA-14) ─────────────────────────────────────────
    # The registry and a structural preview are reads of the source, so they
    # sit with the other signed-in reads. The field write is authoring: it is
    # the route that records a human-only judgement, and a curator who could
    # call it could write the evidence calls they review.
    ("GET", "/ke/topics"): "approved",
    ("GET", "/ke/{ke_id}/preview"): "approved",
    # A key event with no assessment of its own: structure only, so reading it
    # needs sign-in; the handler lists only key events in the caller's projects.
    ("GET", "/ke/{ke_id}/report"): "approved",
    ("GET", "/ke/{ke_id}/report.pdf"): "approved",
    ("GET", "/ke/{ke_id}/session-log"): "approved",
    ("GET", "/ke/{ke_id}/export.zip"): "approved",
    ("GET", "/ke-evals"): "approved",
    ("GET", "/kes"): "approved",
    ("GET", "/ke-eval/{eval_id}"): "read",
    ("GET", "/ke-eval/{eval_id}/report"): "export",
    ("GET", "/ke-eval/{eval_id}/session-log"): "export",
    ("GET", "/ke-eval/{eval_id}/report.html"): "export",
    ("GET", "/ke-eval/{eval_id}/report.pdf"): "export",
    ("GET", "/ke-eval/{eval_id}/export.zip"): "export",
    ("GET", "/ke-eval/{eval_id}/prov.jsonld"): "export",
    ("PUT", "/ke-eval/{eval_id}/field"): "assess",

    # ── reviewing evidence ────────────────────────────────────────────────
    ("POST", "/evaluation/{eval_id}/validate"): "validate",
    ("POST", "/statements/{statement_id}/validate"): "validate",
    # P7: the review queue of possible same claims. The list is scoped to the
    # caller's projects in the handler; the decisions are reviewing evidence, so
    # they need the validate right on the project that assessed the new quote.
    ("GET", "/claim-links/queue"): "approved",
    ("POST", "/claim-links/{link_id}/confirm"): "validate",
    ("POST", "/claim-links/{link_id}/reject"): "validate",
    ("POST", "/claim-links/{link_id}/undo"): "validate",

    # ── authoring the assessment ──────────────────────────────────────────
    # Each of these rewrites or supersedes the assessment, which is why a
    # curator is refused: they would be able to overwrite what they review.
    ("POST", "/evaluation/{eval_id}/reassess"): "assess",
    ("POST", "/evaluation/{eval_id}/override"): "assess",
    ("POST", "/evaluation/{eval_id}/strategy/searches"): "assess",
    ("POST", "/evaluation/{eval_id}/strategy/references"): "assess",
    ("DELETE", "/evaluation/{eval_id}/override/{consideration_key}"): "assess",
    ("POST", "/evaluation/{eval_id}/accept-complete"): "assess",
    ("POST", "/evaluation/{eval_id}/retry-unread"): "assess",
    # NP-02. Changing what a component is visible to is the project's
    # administer (full access); NP-06's "public only by a tool
    # administrator" is checked inside, because it is about the LEVEL and not
    # about the route.
    ("PATCH", "/evaluation/{eval_id}/visibility"): "administer",
    ("PATCH", "/ke-eval/{ke_eval_id}/visibility"): "administer",
    # Delete and state of one KER assessment, key event assessment or AOP. The handler
    # decides: a project owner, the author or an administrator; others get 404.
    ("GET", "/items/{kind}/{item_id}"): "approved",
    ("DELETE", "/items/{kind}/{item_id}"): "approved",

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
    ("GET", "/admin/performance"): "admin",   # platform performance: spend, timing, sources
    # Rollout step 4: the cross-file consistency check and its repair. A tier of
    # its own (administrators only) so the refusal can say what it protects.
    ("GET", "/admin/reconcile"): "integrity",
    ("POST", "/admin/reconcile/repair"): "integrity",
    ("POST", "/admin/backup"): "integrity",
    ("POST", "/admin/backups/{name}/download"): "integrity",
    ("POST", "/admin/kek/download"): "integrity",
    ("POST", "/admin/release"): "integrity",
    ("POST", "/admin/users"): "admin",
    # P4: the study-design review list and its one-click confirmation.
    ("GET", "/admin/papers/review"): "admin",
    ("POST", "/admin/papers/{pmcid}/confirm"): "admin",
    # What this project holds (NA-16). Scoped the same way and for the same
    # reason: the list of AOPs in a project names what the project is working
    # on, which is the thing membership exists to decide.
    ("GET", "/projects/{project_id}/aops"): "read",
    ("GET", "/projects/{project_id}/items"): "read",
    # The project console: metadata, caller rights and the three sections.
    ("GET", "/projects/{project_id}/summary"): "read",
    # Every AOP, KER and KE report of the project in one zip; the KER export right.
    ("GET", "/projects/{project_id}/export.zip"): "export",
    # Step 5. Notes and ontology-term annotations on an item. Reading is a
    # ``read`` here and the handler narrows it to members (a platform or public
    # reader gets 404); writing is the console's ``annotate`` = ``validate``.
    ("GET", "/projects/{project_id}/items/{kind}/{item_id}/notes"): "read",
    ("POST", "/projects/{project_id}/items/{kind}/{item_id}/notes"): "validate",
    ("PUT", "/projects/{project_id}/items/{kind}/{item_id}/notes/{note_id}"): "validate",
    ("DELETE", "/projects/{project_id}/items/{kind}/{item_id}/notes/{note_id}"): "validate",
    ("GET", "/projects/{project_id}/items/{kind}/{item_id}/terms"): "read",
    ("POST", "/projects/{project_id}/items/{kind}/{item_id}/terms"): "validate",
    ("DELETE", "/projects/{project_id}/items/{kind}/{item_id}/terms/{curie}"): "validate",
    # The fixed ontology list and the local suggester: reference data only.
    ("GET", "/annotate/ontologies"): "approved",
    ("GET", "/annotate/suggest"): "approved",
    ("GET", "/admin/users/{user_id}"): "admin",   # NS-10: the drawer's record
    ("PATCH", "/admin/users/{user_id}"): "admin",
    ("POST", "/admin/projects"): "admin",
    ("PATCH", "/admin/projects/{project_id}"): "admin",
    ("POST", "/admin/projects/{project_id}/members"): "admin",
    ("DELETE", "/admin/projects/{project_id}/members/{user_id}"): "admin",
    ("DELETE", "/admin/users/{user_id}"): "admin",
    ("DELETE", "/admin/evaluations/{eval_id}"): "admin",
    ("DELETE", "/admin/statements/{statement_id}"): "admin",
    ("PATCH", "/admin/statements/{statement_id}"): "admin",
    # NP-09: an administrator unties a split assessment. Admin-only and
    # explicit; both votes stay on the record either way.
    # The complete bank, the only unscoped listing (owner's rule, 2026-12-11).
    # GET /statements is scoped to the caller's project; this is not.
    ("GET", "/admin/statements"): "admin",
    ("POST", "/admin/statements/{statement_id}/resolve-split"): "admin",
    ("DELETE", "/admin/projects/{project_id}"): "admin",
    ("PATCH", "/admin/evaluations/{eval_id}/project"): "admin",
    ("PATCH", "/admin/kers/{ker_id}/projects"): "admin",
    ("PATCH", "/admin/items/{kind}/{item_id}/projects"): "admin",
    ("DELETE", "/admin/kers/{ker_id}"): "admin",
    # NS-04: approval, and the trail. The trail is READ-ONLY by design — there
    # is deliberately no PATCH or DELETE entry here, and a test asserts that
    # the app registers none, because an audit log an administrator can edit
    # records only what they were willing to leave behind.
    ("POST", "/admin/users/{user_id}/approve"): "admin",
    ("POST", "/admin/users/{user_id}/reject"): "admin",
    ("GET", "/admin/audit"): "admin",
    # NS-05: membership is granted by an administrator, from a request.
    ("GET", "/admin/membership-requests"): "admin",
    ("POST", "/admin/membership-requests/{request_id}"): "admin",

    # Which projects the caller may open. Signed in, not admin: every user
    # needs it to choose where their work goes, and it returns only their own.
    ("GET", "/projects"): "approved",
    # The rule itself, so the interface offers only what the server allows.
    ("GET", "/capabilities"): "approved",
    # People the caller shares a project with, for the new-project form.
    ("GET", "/people/known"): "approved",
    ("GET", "/admin/rights"): "admin",
    ("PUT", "/admin/rights"): "admin",
    # Who shares this project. Any member may see it; the middleware resolves
    # the project from the path, so a non-member gets 404.
    ("GET", "/projects/{project_id}/members"): "read",
    # Names are shown to members of the project only (step 5). In the "read"
    # tier on purpose: a non-member gets the middleware's uniform 404, the
    # same as for any project they cannot see, because a distinguishable
    # refusal would tell them which ids belong to people.
    ("GET", "/projects/{project_id}/people"): "read",
    # NP-01. The control belongs to the holder of ``administer`` on the
    # project; a system administrator passes the same check, which is the
    # override the task asks for.
    ("PATCH", "/projects/{project_id}/visibility"): "administer",
    # NS-05. OD-02 is reversed: any approved user creates a project and owns
    # it. Granting access to someone else's project stays an administrator act
    # (the two member routes under ``/projects`` do not exist); a user asks and
    # an administrator decides. Editing and handing over are ``administer``
    # (full members; non-members get 404) and the handler then requires the
    # owner or a tool administrator.
    ("POST", "/projects"): "approved",
    ("PATCH", "/projects/{project_id}"): "administer",
    ("POST", "/projects/{project_id}/transfer-owner"): "administer",
    ("POST", "/projects/request-membership"): "approved",
}

#: The ONLY routes an account awaiting approval may reach (NS-01).
#:
#: Stated as a set rather than inferred from the capability, so the two cannot
#: drift: ``test_route_policy`` asserts that the routes classified
#: ``signed_in`` are exactly these, which means a new route written as
#: ``signed_in`` because it "just needs a session" fails a test instead of
#: quietly admitting an unapproved account.
#:
#: What a pending account sees is its own status and nothing else (owner
#: decision). It cannot read the model list, cannot hold a provider key, and
#: cannot reach the reference lookups, which spend an upstream quota that the
#: installation pays for.
PENDING_ALLOWLIST: frozenset[tuple[str, str]] = frozenset({
    ("GET", "/auth/me"),
    ("GET", "/auth/pending-status"),
    ("POST", "/auth/logout"),
    ("POST", "/auth/password"),
})

#: Capabilities that are about the account's standing in the installation
#: rather than about one project. Ordered weakest first.
TIER_CAPABILITIES = ("public", "signed_in", "approved", "admin", "integrity")


def is_tier(capability: str) -> bool:
    return capability in TIER_CAPABILITIES


# The AOP layer's routes, kept in their own module so this file and that one are
# edited independently. Merged here, so default-deny still covers them.
from backend.api.aop_policy import AOP_ROUTE_POLICY

ROUTE_POLICY.update(AOP_ROUTE_POLICY)

# The authored key event and relationship routes (NA-06), same arrangement.
from backend.api.authored_policy import AUTHORED_ROUTE_POLICY

ROUTE_POLICY.update(AUTHORED_ROUTE_POLICY)

#: The routes whose successful response counts as one download on the platform
#: dashboard: ``{(method, template): format label}``. A page view (report.html)
#: and a check (completeness, export-fitness) are not downloads. Every key must
#: also be in ROUTE_POLICY; a test fails when a route is renamed.
EXPORT_ROUTES: dict[tuple[str, str], str] = {
    ("GET", "/evaluation/{eval_id}/report"): "KER report (text)",
    ("GET", "/evaluation/{eval_id}/report.pdf"): "KER report (PDF)",
    ("GET", "/evaluation/{eval_id}/export.zip"): "KER zip",
    ("GET", "/ke-eval/{eval_id}/report"): "KE report (text/md)",
    ("GET", "/ke-eval/{eval_id}/report.pdf"): "KE report (PDF)",
    ("GET", "/ke-eval/{eval_id}/export.zip"): "KE zip",
    ("GET", "/ke-eval/{eval_id}/prov.jsonld"): "KE provenance (JSON-LD)",
    ("GET", "/ke/{ke_id}/report"): "KE report (text/md)",
    ("GET", "/ke/{ke_id}/report.pdf"): "KE report (PDF)",
    ("GET", "/ke/{ke_id}/export.zip"): "KE zip",
    ("GET", "/aop/{aop_eval_id}/report"): "AOP report (text)",
    ("GET", "/aop/{aop_eval_id}/report.pdf"): "AOP report (PDF)",
    ("GET", "/aop/{aop_eval_id}/export.zip"): "AOP zip",
    ("GET", "/projects/{project_id}/export.zip"): "Project zip",
    ("GET", "/catalogue/projects/{project_id}/export"): "Catalogue export",
    ("POST", "/admin/release"): "AOP-Wiki release deposit",
}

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

    for _m, path, route in iter_routes(app):
        match, child = route.matches(scope)
        if match == Match.FULL:
            return path, (child or {}).get("path_params", {})
    # A PARTIAL match means the path exists but not for this method. It used to
    # be returned as if it were the route, which made the policy lookup fail —
    # and a failed lookup is a 500 saying the route is unclassified. So the day
    # POST /projects was removed, a POST to it reported a server-side
    # classification bug instead of "method not allowed". Nothing can reach a
    # handler without a FULL match, so there is nothing for the policy to
    # protect here: let the router answer 404 or 405 itself.
    return (None, {})
