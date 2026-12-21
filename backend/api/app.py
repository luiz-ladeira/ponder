"""FastAPI application — agent as background job with SSE progress."""

from __future__ import annotations

import asyncio
import logging
import os
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import AsyncGenerator

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse, Response, StreamingResponse
from starlette.middleware.base import BaseHTTPMiddleware
import re

from pydantic import BaseModel, Field
from sse_starlette.sse import EventSourceResponse

from backend.app_info import (
    APP_NAME,
    APP_TAGLINE,
    APP_VERSION,
    APP_VERSIONED,
    CONTACT_EMAIL,
    DB_NAME,
    GITHUB_URL,
)
# NA-21: one source label, consumed by every renderer, including this one.
from backend.synthesis.source_labels import label_text
from backend.export.source_licence import for_source_paper, quote_for_release
from backend.api.settings_mgr import (
    apply_saved_settings,
    reset_caps_to_recommended,
    download_aopwiki_snapshot,
    snapshot_currency,
    get_cap,
    get_flag,
    is_configured,
    save_settings,
    settings_status,
    RECOMMENDED_CAPS,
)
from backend.assessment import KERAssessor
from backend.assessment.assessor import build_search_query
from backend.assessment.grounding_diagnostics import GroundingDiagnosticsSession
from backend.assessment.ker_page_order import KER_PAGE_ORDER, TOPIC_LABELS, event_url
from backend.sources.aopwiki import AopWikiSnapshot, fetch_ke, fetch_ker, set_active_snapshot
from backend.sources.aopwiki import links as _source_links
from backend.sources.aopwiki.structure_only import strip_to_structure
from backend.models import (
    ConfidenceLevel,
    EvaluationRecord,
    GroundedStatement,
    StatementStatus,
    UserValidation,
)
from backend.retrieval import EpmcClient, EpmcUnavailable, JatsChunker, search_articles
from backend.retrieval import fulltext_cache
from backend.retrieval.passage_store import PassageStore
from backend.store import CausalityStore
from backend.synthesis import build_ker_xml, render_report, validate_xml

log = logging.getLogger(__name__)

from backend.api.admin import make_admin
from backend.api.aop_routes import make_aop_router
from backend.api.authored_routes import make_authored_router
from backend.api.project_items_routes import make_project_items_router
from backend.api.annotation_routes import make_annotation_router
from backend.api.auth import install_policy_middleware, make_auth

app = FastAPI(title="Ponder — AOP Causality Assessment API", version=APP_VERSION)

# CORS and the security headers are added at the BOTTOM of this module, after
# the policy middleware, because Starlette runs the most recently added
# middleware outermost. Added here they sat inside the policy layer, so a 401
# or a 403 produced by the policy middleware carried no CORS headers and the
# browser reported a network failure instead of the refusal the server sent.

# Singletons (initialised on startup)
_store: CausalityStore | None = None
_snapshot: AopWikiSnapshot | None = None


class _JobRegistry(dict):
    """Background job records, each stamped with the caller who started it.

    The stamp is applied here and not at the creation sites because there are
    five of them across two modules, and the AOP router writes into this very
    mapping. A creation site that forgets the owner would produce a record that
    no ownership check can refuse; stamping on insertion makes forgetting
    impossible instead of merely discouraged.

    ``CURRENT_USER_ID`` is a request-scoped value, so a record created outside a
    request gets ``None`` — which the ownership check treats as deny, not as
    "anybody".
    """

    def __setitem__(self, key, value):
        if isinstance(value, dict) and "owner_id" not in value:
            from backend.api.caller_key import CURRENT_SESSION_DIGEST, CURRENT_USER_ID
            if "aop_eval_id" in value:
                kind = "aop_ker" if "ker_id" in value else "aop_derive"
            elif value.get("evaluation_id"):
                kind = "reassess"
            else:
                kind = "ker"
            value = {**value, "owner_id": CURRENT_USER_ID.get() or None,
                     "session_digest": CURRENT_SESSION_DIGEST.get() or None,
                     "kind": kind, "started_at": time.time()}
        super().__setitem__(key, value)


_jobs: _JobRegistry = _JobRegistry()  # job_id → {status, progress, …, owner_id}


#: The only fields of a job record that may leave the server. Named rather than
#: blocked: a job record also holds the caller's provider API key, their model
#: and their preset, and a deny-list would have had to be updated by whoever
#: added the next credential. This list is checked by a test that adds a field
#: and expects it not to appear.
_JOB_PUBLIC_FIELDS = (
    "status", "progress", "evaluation_id", "error", "cancelled",
    "aop_eval_id", "ker_id", "project_id", "kind", "started_at",
)


def _job_view(job: dict) -> dict:
    """A job record as the API may return it."""
    return {k: job.get(k) for k in _JOB_PUBLIC_FIELDS if k in job}


def _owned_job(registry: dict, job_id: str, request) -> dict:
    """The job, if it belongs to the caller. 404 in every other case.

    One status for "no such job", "not yours" and "no owner recorded". An
    opaque identifier is not an authorisation mechanism, and a 403 on a job id
    confirms that the id exists, which is the half of the answer an attacker
    enumerating ids actually wants.
    """
    job = registry.get(job_id)
    caller = getattr(request.state, "caller", None)
    if job is None or caller is None:
        raise HTTPException(404, "Job not found")
    owner = job.get("owner_id")
    if not owner:
        log.error("job %s has no owner recorded — refused", job_id)
        raise HTTPException(404, "Job not found")
    if owner != caller.user_id and not getattr(caller, "is_admin", False):
        raise HTTPException(404, "Job not found")
    return job


@app.on_event("startup")
async def startup() -> None:
    global _store, _snapshot
    from backend.store import accounts as _acc

    # Refused here rather than at first use. A check at first use passes
    # startup and then fails the first time somebody saves a provider key,
    # which is the worst moment to learn that the installation was never
    # configured to protect it.
    _acc.require_kek_at_startup()
    # Origins are resolved at import; calling it again makes the production
    # refusal happen at startup with the rest of the configuration errors.
    allowed_origins()

    apply_saved_settings()          # non-secret settings only; keys stay encrypted
    reset_caps_to_recommended()     # caps are session-scoped: start from recommended each run
    _store = CausalityStore()
    try:
        from backend.run_usage import sweep_interrupted
        sweep_interrupted(_store.conn)   # a run left 'running' by a stopped process
    except Exception as exc:             # noqa: BLE001 - never fatal to startup
        log.warning("Could not sweep interrupted runs: %s", exc)
    _store.on_session_ended = _on_session_ended
    _store.cancel_user_jobs = _cancel_user_jobs
    asyncio.create_task(fulltext_cache.sweeper(_session_is_live))
    from backend.assessment.grounding_diagnostics import purge as _purge_grounding_debug
    _purge_grounding_debug()        # a dump from an earlier process never survives a start
    # NA-20. The snapshot this instance read is registered as a release, so a
    # stored quote resolves to the release it came from rather than to a bare
    # version string. Provenance is never fatal to start-up.
    if _snapshot is not None:
        from backend.sources import snapshot_releases
        try:
            snapshot_releases.register(
                _store.conn, _snapshot.source_ref(),
                file_bytes=_snapshot.path.stat().st_size,
                counts=_snapshot.entity_counts())
        except Exception as exc:   # noqa: BLE001 - provenance is never fatal to startup
            log.warning("Could not register the snapshot release: %s", exc)
    # LS-32. Modes are fixed, not merely reported: an operator who is told
    # that six files are world-readable has six commands to run and will run
    # five. What cannot be fixed is logged with its mode.
    # NA-05. Every AOP evaluation written before project scoping existed sits
    # in no project, and a middleware that resolves "no project" to "no rights"
    # would make each of them unreachable by the person who created it. They go
    # into Legacy, where everything from before tenancy already lives.
    try:
        from backend.store import entities_db as _ent
        _ent.backfill_unassigned(_store.conn, kind="aop_eval",
                                 table="aop_evaluations")
    except Exception as exc:        # noqa: BLE001 — a backfill must not stop a start
        log.error("AOP project backfill failed: %s", exc)

    moved = _acc.harden_data_dir()
    if moved:
        log.warning("tightened file modes to 0600 on: %s", ", ".join(moved))
    still_open = _acc.audit_data_dir_modes()
    if still_open:
        log.error("these files are readable by other users and could not be "
                  "tightened: %s", ", ".join(still_open))
    _try_load_snapshot()
    from backend.assessment.span_canonical import (
        SEGMENTER_INSTALL_HINT, segmenter_available)
    if not segmenter_available():
        log.error("pysbd is not installed in this environment. Assessments are "
                  "refused until it is: %s", SEGMENTER_INSTALL_HINT)


def _on_session_ended(digests: list[str], user_id: str | None, revoked: bool) -> None:
    """``store.on_session_ended``: empty the session's full-text cache. A
    logout or an expiry stops there (a running job works from its own copy); an
    admin revoke or a disabled account also cancels that user's jobs."""
    fulltext_cache.CACHE.end_sessions(digests)
    if not revoked or not user_id:
        return
    fulltext_cache.CACHE.purge_user(user_id)
    _cancel_user_jobs(user_id)


def _cancel_user_jobs(user_id: str) -> None:
    """Stop every queued or running job the user started."""
    for job in list(_jobs.values()):
        if job.get("owner_id") == user_id and job.get("status") in ("queued", "running"):
            job["cancelled"] = True
            job["status"] = "cancelled"


def _session_is_live(digest: str) -> bool:
    if digest == fulltext_cache.LOCAL_KEY:
        return True
    row = _store.conn.execute(
        "SELECT 1 FROM sessions WHERE token=? "
        "AND (expires_at IS NULL OR expires_at > now())", [digest]).fetchone()
    return row is not None


fulltext_cache.set_liveness(_session_is_live)


def _job_cache(job_id: str):
    """The full-text workspace of the session that started this job."""
    job = _jobs.get(job_id, {})
    return fulltext_cache.workspace_for(job.get("session_digest"), job.get("owner_id"))


def _require_segmenter() -> None:
    """Refuse work that grounds quotes when the sentence segmenter is missing.

    Without it every quote becomes a whole paragraph — a different evidence base
    from a run that had it, recorded under the same KER. Refusing up front costs
    the reader one command; letting the run proceed cost a 40-minute assessment
    whose quotes could not be compared with any other."""
    from backend.assessment.span_canonical import (
        SEGMENTER_INSTALL_HINT, segmenter_available)
    if not segmenter_available():
        raise HTTPException(
            503,
            "The sentence segmenter (pysbd) is not installed in the server's "
            "environment, so quotes cannot be cut to sentences. Stop the server, "
            f"run  {SEGMENTER_INSTALL_HINT}  in the Ponder folder, and start it again.")


def _try_load_snapshot() -> None:
    global _snapshot
    dump_path = os.getenv("AOPWIKI_DUMP_PATH", "data/aop-wiki-snapshot.xml")
    if Path(dump_path).exists():
        _snapshot = AopWikiSnapshot(Path(dump_path))
        log.info("AOP-Wiki snapshot loaded.")
    else:
        _snapshot = None
        log.warning("No AOP-Wiki snapshot at %s — will use REST fallback.", dump_path)
    set_active_snapshot(_snapshot)   # expose to structural lookups (AOPs-referencing)


# ── authentication ────────────────────────────────────────────────────────────

class _LiveStore:
    """Forwards to the store created on startup.

    The auth router is built at import time but ``_store`` only exists after the
    startup hook, so the dependencies hold this rather than a value captured too
    early. It fails loudly if a request somehow arrives first, instead of
    quietly treating a missing store as an empty one \u2014 which would read as
    "no such user" and let a request through as unauthenticated.
    """

    def __getattr__(self, name):
        if _store is None:
            raise RuntimeError("The database is not open yet.")
        return getattr(_store, name)


_live_store = _LiveStore()
_auth_router, current_caller, require_admin, requires, public_user = make_auth(
    _live_store)
# No prefix: every other route is registered bare and the dev proxy
# rewrites /api/x to /x, so a prefix here would double it.
app.include_router(_auth_router)
# Administration and the signed-in project listing. Included BEFORE the policy
# middleware for the same reason as the auth router: the middleware walks the
# routes it can see at install time.
_admin_router, _projects_router = make_admin(
    _live_store, current_caller, require_admin, public_user, jobs=_jobs)
app.include_router(_admin_router)
app.include_router(_projects_router)
async def _run_custom_ker_for_aop(job_id: str, spec: dict) -> str | None:
    """Run a user-authored AOP relationship through the existing custom-KER pipeline.

    AOP lane, round 2. A relationship a user authored inside an AOP is not in the
    AOP-Wiki snapshot, so ``run_ker_assessment(ker_id)`` cannot resolve it. It is
    assessed by exactly the pipeline a standalone custom relationship uses — this
    is a four-line adapter over ``_run_evaluation_job``, not a second pipeline —
    and the evaluation id it produced is handed back so the AOP link can point at
    it. Cancellation needs nothing extra here: the job id is the one the AOP
    route registered, so ``_cancelled(job_id)`` is already true for it.
    """
    req = KerRequest(custom_ker=CustomKerSpec.model_validate(spec), force_new=True)
    await _run_evaluation_job(job_id, req)
    return _jobs.get(job_id, {}).get("evaluation_id")


app.include_router(make_aop_router(lambda: _store, lambda: _snapshot, _jobs,
                                   run_custom_ker=_run_custom_ker_for_aop))
# Versioned authored key events and relationships (NA-06) and what a project
# holds (NA-16). Separate routers for the reason the AOP layer is one: this
# file carries one line per layer instead of the layer's handlers.
app.include_router(make_authored_router(lambda: _store, lambda: _snapshot))
app.include_router(make_project_items_router(lambda: _store, lambda r: _build_html_report(r)))
app.include_router(make_annotation_router(lambda: _store))

# NA-10 / NA-14: the key-event routes. Mounted beside the AOP router and before
# the policy middleware, for the same reason: the middleware resolves its
# templates over the routes that are registered when it is installed.
from backend.api.ke_routes import make_ke_router  # noqa: E402
app.include_router(make_ke_router(lambda: _store))
from backend.api.item_routes import make_item_router  # noqa: E402
app.include_router(make_item_router(lambda: _store))

# NM-07: the methods catalogue, read-only but for the confirmation route.
from backend.api.catalogue_routes import make_catalogue_router   # noqa: E402


def _wiki_key_event(ke_id: str) -> dict | None:
    """Id, title and level of an AOP-Wiki key event in the loaded snapshot (structure only)."""
    from backend.sources.aopwiki.snapshot import get_active_snapshot
    snap = get_active_snapshot()
    found = snap.ke_summary(ke_id) if snap is not None else None
    return {"ke_id": ke_id, **found} if found else None


def _wiki_snapshot_ready() -> bool:
    from backend.sources.aopwiki.snapshot import get_active_snapshot
    return get_active_snapshot() is not None


app.include_router(make_catalogue_router(lambda: _store, current_caller, ke_lookup=_wiki_key_event,
                                         snapshot_ready=_wiki_snapshot_ready))
# Default-deny policy over every route. Installed AFTER the router so the auth
# routes are registered when the middleware resolves templates.
install_policy_middleware(app, _live_store)


# ── what a browser is allowed to do with this origin ──────────────────────────

#: Origins allowed to call the API from a browser, exactly. Comma-separated in
#: ``PONDER_ALLOWED_ORIGINS``. There is no wildcard and no regex: a pattern is
#: how ``https://ponder.example.com.attacker.test`` gets admitted.
_DEV_ORIGINS = (
    "http://localhost:5173", "http://127.0.0.1:5173",
    "http://localhost:8000", "http://127.0.0.1:8000",
)


def is_production() -> bool:
    return (os.getenv("PONDER_ENV") or "development").strip().lower() in (
        "production", "prod")


def allowed_origins() -> list[str]:
    """The configured origins, or the development defaults.

    In production an empty setting is a refusal, not a default: inheriting the
    developer's localhost list on a public host is how a deployment ends up
    with a CORS policy nobody chose.
    """
    raw = (os.getenv("PONDER_ALLOWED_ORIGINS") or "").strip()
    if raw:
        return [o.strip().rstrip("/") for o in raw.split(",") if o.strip()]
    if is_production():
        raise RuntimeError(
            "PONDER_ALLOWED_ORIGINS is not set. In production the browser "
            "origins allowed to call this API must be listed explicitly, "
            "comma-separated and exact, for example "
            "PONDER_ALLOWED_ORIGINS=https://ponder.uliege.be")
    return list(_DEV_ORIGINS)


#: Where the ORCID authorisation page lives, so ``form-action`` can allow a
#: sign-in form to post to it and nothing else.
def orcid_hosts() -> list[str]:
    return ["https://orcid.org", "https://sandbox.orcid.org"]


class SecurityHeaders(BaseHTTPMiddleware):
    """Headers that do not depend on the route, applied in one place.

    ``frame-ancestors 'none'`` rather than ``X-Frame-Options`` as the primary
    control, with the older header kept for browsers that read only that one.
    ``form-action`` is restricted to this origin and the ORCID hosts, so a
    sign-in form injected into a page cannot post a credential elsewhere.

    ``Cache-Control: no-store`` is set on every ``/auth`` response, because the
    bodies there carry a session token, an account's own details and the
    refusals that reveal whether a throttle has fired. A shared cache holding
    any of those serves them to the next person on the machine.
    """

    async def dispatch(self, request, call_next):
        response = await call_next(request)
        csp = (
            "default-src 'self'; "
            "frame-ancestors 'none'; "
            "base-uri 'self'; "
            "object-src 'none'; "
            "img-src 'self' data:; "
            "style-src 'self' 'unsafe-inline'; "
            "connect-src 'self'; "
            "form-action 'self' " + " ".join(orcid_hosts())
        )
        response.headers.setdefault("Content-Security-Policy", csp)
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault(
            "Permissions-Policy", "geolocation=(), microphone=(), camera=()")
        if request.url.path.startswith("/auth"):
            response.headers["Cache-Control"] = "no-store"
            response.headers["Pragma"] = "no-cache"
        if is_production():
            response.headers.setdefault(
                "Strict-Transport-Security",
                "max-age=31536000; includeSubDomains")
        return response


app.add_middleware(SecurityHeaders)
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins(),
    # Bearer tokens, not cookies: the SPA reads the token and sets the header
    # itself, so credentialed CORS buys nothing and would make the origin list
    # load-bearing for session theft as well as for reads.
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Ponder-Project"],
    max_age=600,
)


# ── DTOs ──────────────────────────────────────────────────────────────────────

class KeSpec(BaseModel):
    """
    One endpoint of a manually entered relationship, after reconciliation.

    Either it names an AOP-Wiki key event (``aop_wiki_id`` set, ``origin``
    "aop-wiki") — in which case the wiki's own structure is used and the typed
    text is discarded — or it is a deliberate custom event ("custom"), which must
    say why the wiki's catalogue did not already contain it. There is no third
    case: an unreconciled event would fragment the key-event identifier space,
    and a relationship built on one could never be compared with the wiki.
    """
    aop_wiki_id: str | None = None
    title: str = ""
    short_name: str = ""
    description: str = ""
    origin: str = "aop-wiki"
    custom_justification: str | None = None
    # The id of the authored key event this endpoint IS (PK…, or a stored
    # legacy id). Absent for a new event, which then gets a freshly minted id.
    authored_id: str | None = None


class CustomKerSpec(BaseModel):
    """A relationship assembled by the user from two reconciled endpoints."""
    upstream: KeSpec
    downstream: KeSpec
    # The id of the authored relationship this assessment belongs to (PR…, its
    # uker: alias, or a stored legacy ``custom:`` id). Absent for a new one,
    # which then gets a freshly minted id: the id is never built from titles.
    authored_ker_id: str | None = None
    relationship_title: str = ""
    description: str = ""


class KerRequest(BaseModel):
    ker_id: str = ""
    # A relationship that is not in AOP-Wiki, assembled from two reconciled
    # endpoints. When set, ``ker_id`` is generated rather than looked up.
    custom_ker: CustomKerSpec | None = None
    force_new: bool = False
    # Defaults come from saved settings (or recommended if not set).
    # Evaluated at request time so a settings change takes effect without restart.
    max_articles: int | None = None   # articles retrieved from EPMC
    max_full_text: int | None = None  # full texts to fetch (top-N by search rank)
    # Handbook-aligned topic selection (design §1). Empty ⇒ all topics.
    topics_selected: list[str] = []
    # Europe PMC PUB_TYPE filter. None ⇒ no filter (all types).
    # E.g. ["Journal Article"] or ["Journal Article", "Review"].
    article_types: list[str] | None = None
    # Per-evaluation filter flags (formerly global settings).
    filter_experimental_only: bool = False
    # Publication date window in years (None = no limit). Default 15.
    # Biological plausibility always uses None regardless of this setting (Handbook §3G-i).
    date_window_years: int | None = 15
    # Two-step flow: a user-confirmed (optionally edited) search strategy. When
    # search_query is set, the assessment uses it instead of building one with the LLM.
    search_query: str | None = None
    topic_queries: dict[str, str] | None = None
    # When False, the statement bank is NEVER consulted for this run (assess only
    # from freshly retrieved literature). Default True preserves reuse behaviour.
    use_statement_bank: bool = True


class ValidationRequest(BaseModel):
    statement_id: str
    # "accepted" | "rejected" | "pending". The third withdraws an earlier
    # decision: pressing Accept on an already-accepted statement should undo it,
    # not sit there doing nothing.
    action: str
    rationale: str | None = None
    reason_code: str | None = None   # required when action is "rejected"


class BankValidationRequest(BaseModel):
    """Validate a statement from the bank (statement_id comes from the path)."""
    action: str  # "accepted" | "rejected"
    rationale: str | None = None
    reason_code: str | None = None   # required when action is "rejected"


from backend.store.vote_tally import reason_problem  # noqa: E402


def _reviewer_id(request: Request) -> str:
    """The id to record against a validation or override: the authenticated
    caller's users.id, never anything the client sent. A client that still
    posts ``user_session`` has it ignored (pydantic drops unknown fields)."""
    caller = getattr(request.state, "caller", None)
    if caller is None:
        raise HTTPException(401, "Sign in to record a review.")
    uid = (caller.user_id or "").strip()
    if not uid or uid.lower() == "anonymous":
        raise HTTPException(401, "Sign in to record a review.")
    if not caller.is_approved:
        raise HTTPException(403, "Your account has not been approved yet.")
    return uid


# ── endpoints ─────────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/topics")
async def get_topics():
    """Return the Handbook-aligned topic registry for the setup/KER-entry UI."""
    from backend.assessment import registry_payload
    return {"topics": registry_payload()}


@app.get("/prompts")
async def get_prompts():
    """Every model-facing prompt the pipeline runs, with the phase it belongs to.

    Read-only. The texts themselves live in ``assessment/prompts.py``; several
    carry rubric blocks reproduced verbatim, and a prompt whose rubric could be
    edited here would be a prompt whose run can no longer be said to have applied
    that rubric.
    """
    from backend.assessment.prompt_registry import as_dicts
    return as_dicts()


@app.get("/prompts/{prompt_id}")
async def get_prompt_detail(prompt_id: str):
    """One prompt with the text it actually sends.

    The text is rendered with placeholders where the run substitutes its own
    values, so what is shown is the instruction itself — rubric blocks included —
    rather than a description of it.
    """
    from backend.assessment.prompt_registry import as_dicts, prompt_text

    spec = next((d for d in as_dicts() if d["prompt_id"] == prompt_id), None)
    if spec is None:
        raise HTTPException(404, f"No prompt with id {prompt_id!r}.")
    text, note = prompt_text(prompt_id)
    return {**spec, "text": text, "text_note": note}


@app.get("/evaluation/{eval_id}/prompts")
async def get_evaluation_prompts(eval_id: str):
    """The prompts behind one evaluation: the phases every run goes through plus
    the prompt of each topic that returned a result."""
    from backend.assessment.prompt_registry import prompts_for_record
    record = _store.get_evaluation(eval_id)
    if not record:
        raise HTTPException(404, "Evaluation not found")
    return prompts_for_record(record)


# ── settings ──────────────────────────────────────────────────────────────────

class SettingsPayload(BaseModel):
    llm_provider: str | None = None          # "anthropic" (the only provider)
    anthropic_api_key: str | None = None
    anthropic_model: str | None = None
    extraction_model: str | None = None
    verdict_model: str | None = None
    ncbi_api_key: str | None = None
    ncbi_email: str | None = None     # optional contact address sent to NCBI; "" clears it
    pmc_fallback: bool | None = None  # download from NCBI PMC when Europe PMC is down
    # Retrieval caps (None = keep saved/recommended default; 0 = clear to recommended)
    preset: str | None = None  # "fast"|"balanced"|"thorough" — applied before explicit caps
    max_articles: int | None = None
    max_full_text: int | None = None
    max_stmts_per_key: int | None = None
    max_iter: int | None = None
    gather_shards: int | None = None


def _llm_api_key() -> str:
    """API key for the LLM provider (Anthropic Claude).

    The caller's own key when they supplied one — at sign-in for this session,
    or saved to their account — and the installation key otherwise. Without
    this every user would spend the administrator's quota, which is the one
    thing per-user keys exist to prevent.
    """
    from backend.api.caller_key import CURRENT_API_KEY
    own = CURRENT_API_KEY.get()
    if own:
        return own
    from backend.llm_provider import api_key
    return api_key()


@app.get("/settings/status")
async def get_settings_status():
    return settings_status()


@app.post("/settings")
async def post_settings(payload: SettingsPayload):
    to_save: dict = {}
    if payload.llm_provider:
        from backend.llm_provider import PROVIDERS
        prov = payload.llm_provider.strip().lower()
        if prov not in PROVIDERS:
            raise HTTPException(400, f"Unknown llm_provider: {payload.llm_provider!r}")
        to_save["LLM_PROVIDER"] = prov
    if payload.anthropic_api_key:
        to_save["ANTHROPIC_API_KEY"] = payload.anthropic_api_key
    if payload.anthropic_model:
        to_save["ANTHROPIC_MODEL"] = payload.anthropic_model
    if payload.extraction_model is not None:
        to_save["EXTRACTION_MODEL"] = payload.extraction_model.strip()
    if payload.verdict_model is not None:
        to_save["VERDICT_MODEL"] = payload.verdict_model.strip()
    if payload.ncbi_api_key:
        to_save["NCBI_API_KEY"] = payload.ncbi_api_key
    if payload.ncbi_email is not None:
        email = payload.ncbi_email.strip()
        if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            raise HTTPException(400, "ncbi_email is not an email address.")
        if len(email) > 254:
            raise HTTPException(400, "ncbi_email is too long.")
        to_save["NCBI_EMAIL"] = email
    if payload.pmc_fallback is not None:
        to_save["PMC_FALLBACK"] = payload.pmc_fallback
    # Speed preset first (full cap bundle), then explicit cap fields override it.
    if payload.preset:
        from backend.api.settings_mgr import PRESETS
        bundle = PRESETS.get(payload.preset.strip().lower())
        if bundle is None:
            raise HTTPException(400, f"Unknown preset: {payload.preset!r}")
        to_save.update(bundle)
    # Cap fields: save only non-None values; blank/None keeps existing/recommended.
    for field, cap_key in (
        ("max_articles", "MAX_ARTICLES"),
        ("max_full_text", "MAX_FULL_TEXT"),
        ("max_stmts_per_key", "MAX_STMTS_PER_KEY"),
        ("max_iter", "MAX_ITER"),
        ("gather_shards", "GATHER_SHARDS"),
    ):
        val = getattr(payload, field)
        if val is not None:
            to_save[cap_key] = val
    if not to_save:
        raise HTTPException(400, "No settings provided.")
    save_settings(to_save)
    from backend.retrieval import source_status
    source_status.clear_cache()      # the fallback switch changes what is probed
    return settings_status()


@app.get("/sources/status")
async def get_sources_status(refresh: int = 0):
    """Whether Europe PMC (search, full text) and the NCBI PMC fallback answer.

    Cached for 60 s per process; ``?refresh=1`` probes again, at most once every
    10 s. Any signed-in, approved user may read it: it names no user data."""
    from backend.retrieval import source_status
    return await asyncio.to_thread(source_status.get_status, bool(refresh))


# ── AOP-Wiki download ─────────────────────────────────────────────────────────

_download_jobs: _JobRegistry = _JobRegistry()


@app.post("/aopwiki/download")
async def trigger_aopwiki_download(bg: BackgroundTasks):
    job_id = str(uuid.uuid4())
    _download_jobs[job_id] = {"status": "running", "progress": [], "result": None}
    bg.add_task(_run_download_job, job_id)
    return {"job_id": job_id}


@app.get("/aopwiki/latest")
async def aopwiki_latest():
    """Compare the local snapshot against the newest quarterly release on aopwiki.org.

    Returns {exists, local_release, local_release_known, latest_quarterly,
    latest_url, outdated, error}. Network call is cached server-side.
    """
    return snapshot_currency()


@app.get("/aopwiki/download/{job_id}/stream")
async def stream_download(job_id: str, request: Request):
    _owned_job(_download_jobs, job_id, request)

    async def gen():
        while True:
            job = _download_jobs.get(job_id, {})
            msgs = job.get("progress", [])
            if msgs:
                for m in msgs:
                    yield {"data": m}
                _download_jobs[job_id]["progress"] = []
            if job.get("status") in ("done", "error"):
                result = job.get("result", {})
                yield {"data": f"[DONE] {result.get('error', result.get('path', 'ok'))}"}
                break
            await asyncio.sleep(0.4)

    return EventSourceResponse(gen())


async def _run_download_job(job_id: str) -> None:
    def progress(msg: str) -> None:
        _download_jobs[job_id]["progress"].append(msg)

    # A 50 MB download and an XML parse: off the event loop, or every route waits.
    result = await asyncio.to_thread(download_aopwiki_snapshot, progress_cb=progress)
    _download_jobs[job_id]["result"] = result
    _download_jobs[job_id]["status"] = "done" if result["ok"] else "error"
    if result["ok"]:
        await asyncio.to_thread(_try_load_snapshot)   # reload snapshot into memory


@app.get("/aopwiki/debug")
async def aopwiki_debug():
    """Return sample IDs from the loaded snapshot to diagnose ID mismatches."""
    if _snapshot is None:
        return {"loaded": False}
    root = _snapshot._root
    # Grab up to 10 KER and KE elements and show their id attributes + child text
    from lxml import etree
    NS = "http://www.aopkb.org/aop-xml"
    _NS = {"a": NS}
    kers = root.findall(".//a:key-event-relationship", _NS)[:10]
    kes = root.findall(".//a:key-event", _NS)[:10]
    # Also try without namespace in case the file has no namespace
    if not kers:
        kers = root.findall(".//key-event-relationship")[:10]
        kes = root.findall(".//key-event")[:10]
    def summarise(el):
        return {
            "tag": el.tag,
            "attribs": dict(el.attrib),
            "children": [c.tag.split("}")[-1] if "}" in c.tag else c.tag for c in el][:8],
        }
    ke_map_sample  = dict(list(_snapshot._ke_guid_map.items())[:10])
    ker_map_sample = dict(list(_snapshot._ker_guid_map.items())[:10])
    return {
        "loaded": True,
        "root_tag": root.tag,
        "snapshot_version": _snapshot.version,
        "ke_id_map_size": len(_snapshot._ke_guid_map),
        "ker_id_map_size": len(_snapshot._ker_guid_map),
        "ke_id_map_sample": ke_map_sample,
        "ker_id_map_sample": ker_map_sample,
        "ker_sample": [summarise(e) for e in kers],
        "ke_sample": [summarise(e) for e in kes],
    }


@app.get("/ker/find")
async def find_ker_by_endpoints(upstream: str, downstream: str):
    """
    The AOP-Wiki relationship between two key events, if the wiki holds one.

    Asked before a custom relationship is built from two existing key events: if
    the wiki already relates them, that authored relationship is the one to
    assess, because only it can be compared with the authored page and only it
    carries the wiki's own identifier. The reverse pairing is returned flagged —
    a relationship is directional, so the reverse is a different relationship,
    but the user should be told it exists rather than left to duplicate it.
    """
    from backend.sources.aopwiki.snapshot import get_active_snapshot

    snap = get_active_snapshot()
    if snap is None:
        raise HTTPException(
            503,
            "No AOP-Wiki snapshot is loaded, so existing relationships cannot be checked. "
            "Load a snapshot in Settings first.",
        )
    hit = snap.find_ker_by_endpoints(upstream, downstream)
    if not hit:
        return {"found": False, "upstream": upstream, "downstream": downstream}
    return {
        "found": True,
        "upstream": upstream,
        "downstream": downstream,
        "ker_id": hit["ker_id"],
        "reversed": hit["reversed"],
        "aop_wiki_url": _source_links.relationship_url(hit["ker_id"]),
    }


@app.get("/ker/{ker_id}")
async def get_ker_preview(ker_id: str):
    """Return KER metadata for the confirmation step before launching an evaluation."""
    import html
    from html.parser import HTMLParser

    class _Stripper(HTMLParser):
        def __init__(self):
            super().__init__()
            self._parts: list[str] = []
        def handle_data(self, data: str):
            self._parts.append(data)
        def get_text(self) -> str:
            return " ".join(p.strip() for p in self._parts if p.strip())

    def _strip_html(raw: str) -> str:
        s = _Stripper()
        s.feed(raw)
        return html.unescape(s.get_text())

    try:
        ker = fetch_ker(ker_id, _snapshot)
        up_ke = fetch_ke(ker.upstream_ke_id, _snapshot)
        dn_ke = fetch_ke(ker.downstream_ke_id, _snapshot)
        from backend.sources.aopwiki import is_stub
        if is_stub(ker) or is_stub(up_ke) or is_stub(dn_ke):
            raise HTTPException(404, f"KER {ker_id} could not be resolved from AOP-Wiki.")
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(404, f"KER {ker_id} not found: {exc}") from exc
    return {
        "ker_id": ker_id,
        "upstream_ke": {"id": up_ke.id, "title": _strip_html(up_ke.title)},
        "downstream_ke": {"id": dn_ke.id, "title": _strip_html(dn_ke.title)},
        "relationship_title": _strip_html(getattr(ker, "relationship_title", None) or f"KE {ker.upstream_ke_id} → KE {ker.downstream_ke_id}"),
        "aop_wiki_url": _source_links.relationship_url(ker_id),
    }


@app.get("/ke/search")
async def search_key_events(q: str, limit: int = 12):
    """
    Key events in AOP-Wiki whose title or short name matches *q*.

    This exists so a manually entered key event can be reconciled against the
    wiki before it is used. Re-typing an event that already exists creates a
    second entity: its relationship can no longer be exported against the
    authored page, compared with the wiki's own assessment, or matched by the
    statement bank to the identical event assessed in an earlier run. The search
    makes the AOP-Wiki identifier the default and a custom event the deliberate
    exception.
    """
    from backend.sources.aopwiki.snapshot import get_active_snapshot

    snap = get_active_snapshot()
    if snap is None:
        raise HTTPException(
            503,
            "No AOP-Wiki snapshot is loaded, so a manually entered key event cannot be "
            "checked against the wiki. Load a snapshot in Settings first.",
        )
    results = snap.search_kes(q, limit=max(1, min(50, limit)))
    return {
        "query": q,
        "snapshot_version": snap.version,
        "count": len(results),
        "results": results,
    }


@app.get("/evaluations/{ker_id}")
async def list_evaluations(ker_id: str, request: Request):
    # Scoped to the caller's projects. The guard above only proved they are
    # signed in; without this an authenticated stranger sees every assessment.
    evals = _store.list_evaluations_for_ker(
        ker_id, _store.visible_project_ids(request.state.caller))
    return [
        {
            "id": e.id,
            "version": e.version,
            "ker_id": e.ker_id,
            "is_canonical": e.is_canonical,
            "overall_woe": e.tailored_bh.overall_ker_woe.value if e.tailored_bh else None,
            "created_at": e.created_at.isoformat(),
        }
        for e in evals
    ]


@app.post("/evaluate")
async def start_evaluation(req: KerRequest, bg: BackgroundTasks, request: Request):
    # A manually entered relationship has no AOP-Wiki identifier; derive the one
    # it will be stored under so re-running the same pair versions it rather than
    # creating a parallel entry.
    caller = getattr(request.state, "caller", None)
    # Work is placed first: a missing or foreign project header is refused
    # before an id is minted or anything is looked up.
    project_id = _project_for_new_work(request)
    mine = _store.visible_project_ids(caller) if caller is not None else None
    if req.custom_ker is not None:
        _require_own_authored(req.custom_ker, mine)
        given = _given_custom_ker_id(req.custom_ker)
        # A client-chosen ker_id is kept only when the caller can already see an
        # assessment under it (a re-run). Otherwise it could name another
        # project's authored relationship.
        if (req.ker_id and req.ker_id != given
                and not _store.list_evaluations_for_ker(req.ker_id, mine)):
            req = req.model_copy(update={"ker_id": None})
        if not req.ker_id and given:
            req = req.model_copy(update={"ker_id": given})
    existing = (_store.list_evaluations_for_ker(req.ker_id, mine)
                if req.ker_id else [])
    if existing and not req.force_new:
        return {
            "status": "existing",
            "count": len(existing),
            "evaluations": [
                {"id": e.id, "version": e.version, "created_at": e.created_at.isoformat()}
                for e in existing
            ],
            "message": "Evaluations exist. Set force_new=true to run a new one.",
        }
    _require_segmenter()
    from backend.api.source_preflight import preflight_sources
    _source_notice = await preflight_sources()
    if req.custom_ker is not None and not req.ker_id:
        # A new custom relationship: its id is minted once, here, so the job and
        # every later request quote the same one.
        req = req.model_copy(update={"ker_id": _custom_ker_id(req.custom_ker,
                                                              mint=True)})
    job_id = str(uuid.uuid4())
    _jobs[job_id] = {"status": "queued", "progress": [], "evaluation_id": None, "error": None, "cancelled": False}
    # The key and the project are read HERE, while the request context still
    # exists. A background task runs after the response, outside it.
    from backend.api.caller_key import (
        CURRENT_API_KEY, CURRENT_MODEL, CURRENT_PRESET,
    )
    _jobs[job_id]["api_key"] = CURRENT_API_KEY.get()
    _jobs[job_id]["model"] = CURRENT_MODEL.get()
    _jobs[job_id]["preset"] = CURRENT_PRESET.get()
    _jobs[job_id]["project_id"] = project_id
    if _source_notice:
        _jobs[job_id]["progress"].append(_source_notice)
    bg.add_task(_run_evaluation_job, job_id, req)
    return {"job_id": job_id, "status": "queued"}


def _project_for_new_work(request) -> str | None:
    """The project a newly started assessment belongs to.

    The header or the caller's only project, else 400 (``project_for_new_item``);
    None when authentication is off, where the store uses the Legacy project.
    """
    if getattr(request.state, "caller", None) is None:
        return None
    from backend.api.placement import project_for_new_item
    return project_for_new_item(_store, request)


def _require_own_authored(spec: "CustomKerSpec", mine: list[str] | None) -> None:
    """404 unless every authored id the caller names sits in one of their projects.

    ``mine`` is the caller's project list (None: unrestricted). Without this a
    member of any project could name another project's relationship or key
    event id and read or extend its assessments.
    """
    if mine is None:
        return
    from backend.store import entities_db
    from backend.store.entity_ids import legacy_kind, resolve_entity_id
    for kind, given in (("authored_ker", spec.authored_ker_id),
                        ("authored_ke", spec.upstream.authored_id),
                        ("authored_ke", spec.downstream.authored_id)):
        given = (given or "").strip()
        if not given or legacy_kind(given):
            continue
        canonical = resolve_entity_id(_store.conn, given) or given
        if not set(entities_db.projects_of_item(_store.conn, kind, canonical)) & set(mine):
            raise HTTPException(404, f"{given!r} was not found in your projects.")


def _given_custom_ker_id(spec: "CustomKerSpec") -> str | None:
    """The authored id the caller named for this relationship, canonicalised.

    A stored legacy ``custom:`` id is returned as written (its evaluations are
    stored under it); an alias (``uker:…``) resolves to the ``PR`` code. Anything
    that is not an id Ponder issued is refused: it would be a client-chosen
    storage key.
    """
    from backend.store.entity_ids import (
        is_authored_id, legacy_kind, resolve_entity_id)
    from backend.sources.identifiers import is_ponder_minted

    given = (spec.authored_ker_id or "").strip()
    if not given:
        return None
    if legacy_kind(given):
        return given
    canonical = resolve_entity_id(_store.conn, given) or given
    if not (is_authored_id(canonical) or is_ponder_minted(canonical)):
        raise HTTPException(
            400, f"{given!r} is not a relationship id Ponder issued. Create the "
                 f"relationship first, or leave the id out to have one minted.")
    return canonical


def _custom_ker_id(spec: "CustomKerSpec", *, mint: bool = False) -> str:
    """The identifier of a user-assembled relationship.

    Never derived from the endpoint titles: two users who typed the same pair
    got the same id, which put their private work under one key. The caller's
    ``authored_ker_id`` wins; otherwise a ``PR`` code is allocated when ``mint``
    is set, and a throwaway ``uker:`` uuid (nothing allocated, nothing stored)
    when it is not, which is all a strategy preview needs.
    """
    given = _given_custom_ker_id(spec)
    if given:
        return given
    from backend.store.entity_ids import mint_canonical_id, new_ker_id
    return mint_canonical_id(_store.conn, "ker") if mint else new_ker_id()


def _resolve_custom_endpoint(ke: "KeSpec", snapshot, *,
                             mint: bool = False) -> KeyEventStructure:
    """Resolve one endpoint: an AOP-Wiki event is fetched, a custom one is built."""
    if ke.origin == "aop-wiki" or ke.aop_wiki_id:
        if not ke.aop_wiki_id:
            raise HTTPException(
                400,
                "A key event marked as coming from AOP-Wiki must carry its AOP-Wiki "
                "identifier. Search for the event and select it, or mark it as a custom "
                "key event.",
            )
        resolved = fetch_ke(ke.aop_wiki_id, snapshot)
        from backend.sources.aopwiki import is_stub
        if is_stub(resolved):
            raise HTTPException(
                400,
                f"Key event {ke.aop_wiki_id} could not be resolved from AOP-Wiki. Load a "
                f"snapshot in Settings, or enter it as a custom key event.",
            )
        return resolved
    title = (ke.title or "").strip()
    if not title:
        raise HTTPException(400, "A custom key event needs a title.")
    if not (ke.custom_justification or "").strip():
        raise HTTPException(
            400,
            "A custom key event needs a short statement of why an existing AOP-Wiki key "
            "event was not used. Entering one that already exists creates a second "
            "entity whose relationship can never be compared with the authored page.",
        )
    short = (ke.short_name or "").strip() or title[:60]
    # NA-04 / NF-12. The id was derived from the title, which both collided
    # between two events with the same short name and leaked the title into
    # every surface that shows an id (the privacy exposure behind OD-P2-05).
    # It is now allocated. The owner's resolution makes NF-12 canonical, and
    # ``mint_canonical_id`` writes the NA-04 form beside it as an alias.
    from backend.store.entity_ids import (
        legacy_kind, mint_canonical_id, new_ke_id, resolve_entity_id)
    given = (ke.authored_id or "").strip()
    if given:
        ke_id = given if legacy_kind(given) else (
            resolve_entity_id(_store.conn, given) or given)
    else:
        ke_id = mint_canonical_id(_store.conn, "ke") if mint else new_ke_id()
    return KeyEventStructure(
        id=ke_id,
        aop_wiki_id=None,
        title=title,
        short_name=short,
        description=(ke.description or "").strip(),
        origin="custom",
        custom_justification=ke.custom_justification.strip(),
    )


def _resolve_ker_inputs(req: "KerRequest", *, mint: bool = False):
    """
    The relationship and its two endpoints for this request.

    One resolution path for both the search-strategy step and the assessment job,
    so a custom relationship cannot be accepted by one and rejected by the other.
    Returns ``(ker_structure, upstream_ke, downstream_ke, ker_id)``.
    """
    if req.custom_ker is not None:
        spec = req.custom_ker
        up_ke = _resolve_custom_endpoint(spec.upstream, _snapshot, mint=mint)
        dn_ke = _resolve_custom_endpoint(spec.downstream, _snapshot, mint=mint)
        if up_ke.origin == "aop-wiki" and dn_ke.origin == "aop-wiki":
            # Both endpoints exist in the wiki. That is a legitimate custom
            # relationship (the wiki may simply not link them), but if the wiki
            # DOES link them the authored relationship should be used instead.
            log.info(
                "Custom relationship between two AOP-Wiki key events (%s → %s)",
                up_ke.aop_wiki_id, dn_ke.aop_wiki_id,
            )
        from backend.store.entity_ids import is_custom_ker_id
        ker_id = (req.ker_id if is_custom_ker_id(req.ker_id)
                  else _custom_ker_id(spec, mint=mint))
        ker = KERStructure(
            id=ker_id,
            aop_wiki_id=None,
            upstream_ke_id=up_ke.id,
            downstream_ke_id=dn_ke.id,
            description=(spec.description or "").strip() or None,
            source="user",
            aop_wiki_snapshot_version=(
                up_ke.aop_wiki_snapshot_version or dn_ke.aop_wiki_snapshot_version or ""
            ),
        )
        return ker, up_ke, dn_ke, ker_id

    if not req.ker_id:
        raise HTTPException(400, "Either a KER identifier or a custom relationship is required.")
    ker = fetch_ker(req.ker_id, _snapshot)
    up_ke = fetch_ke(ker.upstream_ke_id, _snapshot)
    dn_ke = fetch_ke(ker.downstream_ke_id, _snapshot)
    return ker, up_ke, dn_ke, req.ker_id


@app.post("/search-strategy")
async def build_search_strategy_endpoint(req: KerRequest, request: Request):
    """Two-step flow (step 1): build the Europe PMC search strategy for review.

    Returns the main query, the mechanism rationale, and the per-topic queries so the
    user can confirm or edit them before running the assessment. Does NOT run the
    assessment. The edited strategy is sent back to POST /evaluate as
    search_query + topic_queries.
    """
    # Refused here as well as at /evaluate: the strategy costs a model call, and
    # paying for it only to be refused at Confirm is the worse order.
    _require_segmenter()
    if req.custom_ker is not None:
        caller = getattr(request.state, "caller", None)
        _require_own_authored(
            req.custom_ker,
            _store.visible_project_ids(caller) if caller is not None else None)
    ker, up_ke, dn_ke, ker_id = await asyncio.to_thread(_resolve_ker_inputs, req)
    from backend.sources.aopwiki import is_stub
    if req.custom_ker is None and (is_stub(ker) or is_stub(up_ke) or is_stub(dn_ke)):
        raise HTTPException(
            400,
            f"AOP-Wiki structure for KER {req.ker_id} could not be resolved "
            "(no snapshot loaded and the native AOP-Wiki JSON feed was unreachable). "
            "Download the AOP-Wiki snapshot via Settings \u2192 AOP-Wiki, then retry.",
        )
    from backend.run_usage import metered_run
    _caller = getattr(request.state, "caller", None)
    with metered_run("query_preview", getattr(_caller, "user_id", None) or getattr(_caller, "id", None),
                     store=_store, ker_id=ker_id):
        query, mechanism_rationale = await asyncio.to_thread(
            build_search_query,
            ker_id=ker_id,
            upstream_title=up_ke.title,
            downstream_title=dn_ke.title,
            api_key=_llm_api_key(),
            filter_experimental_only=req.filter_experimental_only,
        )
    # The derived passes, composed by the SAME function the run uses, so what
    # is shown before the run is what will actually be sent. The docstring
    # promised these and the response never carried them, which is why only
    # the main query was visible.
    from backend.assessment.assessor import build_topic_queries
    from backend.assessment.topics import TOPIC_REGISTRY, expand_selection

    derived = build_topic_queries(query, req.topics_selected)
    hints = {}
    for key in expand_selection(req.topics_selected):
        topic = TOPIC_REGISTRY.get(key)
        hint = (getattr(topic, "retrieval_query_hint", "") or "").strip()
        if hint and key in derived:
            hints[key] = hint
    return {
        "ker_id": ker_id,
        "upstream_title": up_ke.title,
        "downstream_title": dn_ke.title,
        "main_query": query,
        "mechanism_rationale": mechanism_rationale or "",
        #: topic_key -> the full composed query for that pass.
        "topic_queries": derived,
        #: topic_key -> just the clause ANDed onto the base. Sent so the
        #: interface can recompose the passes live while the base query is
        #: being edited, instead of showing a stale composition of the
        #: version the model first proposed.
        "topic_hints": hints,
        "topic_labels": {k: (TOPIC_REGISTRY.get(k).label
                             if TOPIC_REGISTRY.get(k) else k)
                         for k in derived},
    }


# AOP lane, round 2: the cancellation exception moved to
# ``backend.agent.cancellation`` so the engine entry point the AOP layer calls
# (``run_ker_assessment``) raises the SAME class this pipeline does. Re-exported
# under its original name; every ``except JobCancelled`` below is unchanged.
from backend.agent.cancellation import JobCancelled  # noqa: E402


def _cancelled(job_id: str) -> bool:
    return bool(_jobs.get(job_id, {}).get("cancelled"))


def _raise_if_cancelled(job_id: str) -> None:
    if _cancelled(job_id):
        raise JobCancelled()


@app.post("/jobs/{job_id}/cancel")
async def cancel_job(job_id: str, request: Request):
    _owned_job(_jobs, job_id, request)
    _jobs[job_id]["cancelled"] = True
    _jobs[job_id]["status"] = "cancelled"
    _jobs[job_id]["progress"].append("⛔ Cancellation requested…")
    return {"ok": True}


@app.get("/jobs/{job_id}/stream")
async def stream_job(job_id: str, request: Request):
    _owned_job(_jobs, job_id, request)

    async def event_gen() -> AsyncGenerator[dict, None]:
        while True:
            job = _jobs.get(job_id, {})
            progress = job.get("progress", [])
            if progress:
                for msg in progress:
                    yield {"data": msg}
                _jobs[job_id]["progress"] = []
            if job.get("status") == "done":
                eval_id = job.get("evaluation_id") or ""
                yield {"data": f"[DONE] {eval_id}"}
                break
            if job.get("status") == "error":
                yield {"data": f"[ERROR] {job.get('error') or 'Unknown error'}"}
                break
            if job.get("status") == "cancelled":
                yield {"data": "[CANCELLED]"}
                break
            await asyncio.sleep(0.5)

    return EventSourceResponse(event_gen())


@app.get("/jobs")
async def list_my_jobs(request: Request):
    """Recent jobs in the caller's projects, newest first, for the platform status.

    A run belongs to its project, so every member sees it, with the name of the
    person who started it. Progress lines are left out: this is polled, and the
    stream (owner only) carries them.
    """
    from backend.store import entities_db
    caller = getattr(request.state, "caller", None)
    if caller is None:
        return {"jobs": []}
    visible = _store.visible_project_ids(caller)      # None means all (admin)
    aop_projects = entities_db.item_projects(_store.conn, "aop_eval")
    cutoff = time.time() - 24 * 3600
    out = []
    for jid, job in list(_jobs.items()):
        if (job.get("started_at") or 0) < cutoff or "kind" not in job:
            continue
        pid = job.get("project_id")
        if not pid and job.get("aop_eval_id"):
            held = aop_projects.get(job["aop_eval_id"]) or []
            pid = held[0]["id"] if held else None
        elif not pid and job.get("evaluation_id"):
            held = _store.projects_of_evaluation(job["evaluation_id"])
            pid = held[0] if held else None
        mine = job.get("owner_id") == caller.user_id
        if not mine and (pid is None or (visible is not None and pid not in visible)):
            continue
        starter = _store.get_user(job["owner_id"]) if job.get("owner_id") else None
        view = {k: v for k, v in _job_view(job).items() if k != "progress"}
        view.update(id=jid, project_id=pid, project_name=_project_name(pid),
                    started_by=(starter or {}).get("name") or "A project member",
                    mine=mine)
        if not mine:
            view["error"] = None      # a colleague's failure text stays theirs
        out.append(view)
    out.sort(key=lambda j: j.get("started_at") or 0, reverse=True)
    return {"jobs": out[:10], **_duration_stats(visible)}


def _duration_stats(visible: list[str] | None) -> dict:
    """Average time to completion over the stored assessments the caller can see.

    Only completed runs carry a duration, so cancelled and failed ones are never
    counted.
    """
    scope = ""
    params: list = []
    if visible is not None:
        if not visible:
            return {"avg_seconds": None, "n_timed": 0}
        scope = ("AND id IN (SELECT evaluation_id FROM evaluation_projects "
                 f"WHERE project_id IN ({','.join('?' * len(visible))}))")
        params = list(visible)
    avg, n = _store.conn.execute(
        "SELECT avg(d), count(d) FROM (SELECT TRY_CAST(json_extract_string("
        "payload, '$.duration_seconds') AS DOUBLE) AS d FROM evaluations "
        f"WHERE true {scope}) WHERE d IS NOT NULL", params).fetchone()
    return {"avg_seconds": round(avg, 1) if avg is not None else None, "n_timed": n}


def _project_name(project_id: str | None) -> str:
    if not project_id:
        return ""
    row = _store.conn.execute("SELECT name FROM projects WHERE id=?",
                              [project_id]).fetchone()
    return row[0] if row else ""


@app.get("/jobs/{job_id}")
async def get_job(job_id: str, request: Request):
    """Progress for one job, projected to the fields that may be returned.

    The record itself holds the caller's provider API key, captured when the
    job was queued so the background worker can charge the run to them.
    Returning the record whole handed that key to anyone who could reach the
    route; it is now never serialised, by construction rather than by
    remembering to delete it.

    A job the registry no longer holds (the server restarted) is answered from
    its run_usage row, whose run_id is the job id, so a run's address keeps
    working. Same owner rule and same 404 as a live job.
    """
    if job_id in _jobs:
        return _job_view(_owned_job(_jobs, job_id, request))
    # Only the kinds metered under a job id (_metered_job, aop_routes._metered).
    # query_preview and catalogue_extract are metered inside one request, not a
    # job, and ke_evaluation is not metered under a job id, so their run_id is
    # no job's id and a job address must never resolve to one of them.
    row = _store.conn.execute(
        "SELECT user_id, status, kind, evaluation_id, aop_eval_id, ker_id, epoch(started_at) "
        "FROM run_usage WHERE run_id=? AND kind IN ('ker_evaluation','reassess','aop_derive')",
        [job_id]).fetchone()
    caller = getattr(request.state, "caller", None)
    if (row is None or caller is None or not row[0]
            or (row[0] != caller.user_id and not getattr(caller, "is_admin", False))):
        raise HTTPException(404, "Job not found")
    _, status, kind, evaluation_id, aop_eval_id, ker_id, started = row
    if kind == "ker_evaluation":           # the live registry's names for it
        kind = "aop_ker" if aop_eval_id else "ker"
    return {"status": status, "evaluation_id": evaluation_id,
            "aop_eval_id": aop_eval_id, "ker_id": ker_id, "kind": kind,
            "started_at": started}


@app.get("/evaluation/{eval_id}")
async def get_evaluation(eval_id: str):
    record = _store.get_evaluation(eval_id)
    if not record:
        raise HTTPException(404, "Evaluation not found")
    # Completeness is DERIVED, so it is recomputed on read rather than trusted
    # from storage. Records written before the full-text cap was taken into
    # account carry partial=True because they compared what was read against
    # every candidate the search returned, not against the number the operator
    # asked for — a run that read all 60 of its 60-paper cap was being reported
    # as two thirds abandoned. Recomputing fixes those without a migration, and
    # an acceptance an operator recorded is never revoked by the recount.
    try:
        from backend.assessment import failure_ledger as _fl
        if record.completeness and record.completeness.queued:
            _fl.compute_completeness(
                record,
                queued=record.completeness.queued,
                threshold_fraction=record.completeness.threshold_fraction,
            )
    except Exception as exc:   # noqa: BLE001 — a derived figure must not 500 a read
        log.warning("completeness recompute failed for %s: %s", eval_id, exc)
    # Records stored before the structure-only rule may still hold AOP-Wiki prose.
    for structure in (record.ker_structure, record.upstream_ke, record.downstream_ke):
        strip_to_structure(structure)
    return record.model_dump()


@app.get("/evaluation/{eval_id}/anchors")
async def get_evidence_anchors(eval_id: str):
    """Where each narrative cites a source, and the evidence behind that citation.

    Computed on READ, never stored. A statement rejected during validation changes
    what this returns the next time it is asked, which a stored copy could not do.

    The response carries a resolution report per topic. A citation the resolver
    could not tie to an admitted statement is counted and explained rather than
    omitted: the prose citing a paper whose statements the rating never read is a
    real gap in traceability, and hiding it would leave the interface showing fewer
    markers than the narrative has citations with no indication why.
    """
    record = _store.get_evaluation(eval_id)
    if not record:
        raise HTTPException(404, "Evaluation not found")
    record.statements = _store.get_statements(eval_id) or record.statements

    from backend.assessment.evidence_anchors import (
        evidence_cards,
        resolve_anchors,
        unanchored_by_topic,
    )

    anchors, report = resolve_anchors(record)
    unanchored = unanchored_by_topic(record, anchors)
    cards = evidence_cards(
        record, anchors, {sid for ids in unanchored.values() for sid in ids})
    return {
        "evaluation_id": eval_id,
        "unanchored": unanchored,
        "anchors": [
            {
                "topic_key": a.topic_key,
                "char_start": a.char_start,
                "char_end": a.char_end,
                "label": a.label,
                "url": a.url,
                "pmcid": a.pmcid,
                "statement_ids": a.statement_ids,
                "rejected_statement_ids": a.rejected_statement_ids,
                "level": a.level,
                "redundant": a.redundant,
                "replace_span": a.replace_span,
                "marker": a.marker,
                "unresolved_reason": a.unresolved_reason,
            }
            for a in anchors
        ],
        "cards": cards,
        "report": report,
    }


@app.get("/evaluation/{eval_id}/paragraph")
async def get_cited_paragraph(eval_id: str, pmcid: str, paragraph_index: int,
                              request: Request):
    """The sentences of one cited paragraph, with the cited ones marked.

    Only a paragraph this assessment cites can be asked for. The text comes from
    the caller's own session cache (full texts are never stored), so it is 404
    once the session has gone. A paper whose licence does not allow a verbatim
    release returns the cited sentences and one neighbour on each side only.
    """
    from backend.assessment.span_canonical import sentence_bounds
    from backend.export.source_licence import ALLOWED_FOR_VERBATIM_RELEASE, as_licence
    from backend.retrieval.jats import JatsChunker
    from backend.store import claim_links

    if not _store.get_evaluation(eval_id):
        raise HTTPException(404, "Evaluation not found")
    cited = [(s.span.pmcid, s.span.paragraph_index, s.span.verbatim_quote)
             for s in _store.get_statements(eval_id) if s.span]
    cited += [(p["pmcid"], p.get("paragraph_index"), p.get("quote") or "")
              for use in claim_links.card_evidence(
                  _store.conn, eval_id,
                  _store.visible_project_ids(request.state.caller)).values()
              for p in use["papers"]]
    quotes = [q for pm, idx, q in cited if pm == pmcid and idx == paragraph_index]
    gone = HTTPException(
        404, "Neighbouring sentences are not available for this paper any more.")
    if not quotes:
        raise gone
    from backend.api.caller_key import CURRENT_SESSION_DIGEST, CURRENT_USER_ID
    workspace = fulltext_cache.workspace_for(
        CURRENT_SESSION_DIGEST.get() or None, CURRENT_USER_ID.get() or None)
    xml = workspace.get(pmcid) if workspace else None
    para = next((p for p in JatsChunker().chunk(pmcid, xml or "")
                 if p.paragraph_index == paragraph_index), None) if xml else None
    if para is None:
        raise gone
    bounds = sentence_bounds(para.text)
    hit = para.span_for_quote(quotes[0]) if quotes[0] else None
    cited_idx = ([i for i, (a, b) in enumerate(bounds) if hit and a < hit[1] and b > hit[0]]
                 if hit else [])
    first, last = (cited_idx[0], cited_idx[-1]) if cited_idx else (0, len(bounds) - 1)
    lo, hi = 0, len(bounds) - 1
    if as_licence(workspace.licence(pmcid)) not in ALLOWED_FOR_VERBATIM_RELEASE:
        lo, hi = max(0, first - 1), min(len(bounds) - 1, last + 1)
    return {
        "evaluation_id": eval_id, "pmcid": pmcid, "paragraph_index": paragraph_index,
        "cited_first": first, "cited_last": last,
        "sentences": [{"index": i, "text": para.text[bounds[i][0]:bounds[i][1]].strip()}
                      for i in range(lo, hi + 1)],
    }


@app.get("/evaluation/{eval_id}/completeness")
async def get_completeness(eval_id: str):
    """What the run read, what it did not, and why — per paper.

    Always available, including on a complete run (where the unread list is
    empty). The 20-run study showed that a count of unread papers cannot be
    judged: an operator needs the titles to decide whether the gap matters.
    """
    record = _store.get_evaluation(eval_id)
    if not record:
        raise HTTPException(404, "Evaluation not found")
    from backend.assessment import failure_ledger as _ledger
    comp = record.completeness
    return {
        "evaluation_id": eval_id,
        "completeness": (comp.model_dump() if comp else None),
        "fraction_unread": (comp.fraction_unread if comp else None),
        "sentence": _ledger.completeness_sentence(record),
        "failure_counts": _ledger.failure_counts(record),
        "unread_papers": [u.model_dump() for u in (record.unread_papers or [])],
        "failures": [f.model_dump() for f in (record.failures or [])],
        "may_export_aopwiki": _export_fitness_summary(record)["may_export"],
        "export_fitness": _export_fitness_summary(record),
    }


def _export_fitness_summary(record) -> dict:
    """TX-03. ``may_export_aopwiki`` used to mean ``not partial``.

    That answered a retrieval question with a retrieval measure and was read as an
    evidence-adequacy answer. It now reports the export-fitness verdict, and
    ``partial`` travels beside it carrying its own, unchanged meaning.
    """
    from backend.assessment.export_fitness import compute_export_fitness
    return compute_export_fitness(record).to_dict()


class AcceptCompletePayload(BaseModel):
    accepted_by: str = ""     # ignored: the authenticated caller's id is recorded
    note: str = ""


@app.post("/evaluation/{eval_id}/accept-complete")
async def accept_complete(eval_id: str, payload: AcceptCompletePayload,
                          request: Request):
    """Declare a partial run complete without reading the outstanding papers.

    Recorded with who and when rather than applied silently: a run that read 57
    of 60 and was declared complete must stay distinguishable, permanently, from
    one that read 60. The unread list is NOT cleared — the papers remain listed,
    they are simply no longer blocking.
    """
    record = _store.get_evaluation(eval_id)
    if not record:
        raise HTTPException(404, "Evaluation not found")
    who = _reviewer_id(request)   # never the client's claim (step 5)
    if record.completeness is None:
        raise HTTPException(
            409,
            "This evaluation has no completeness record (it predates run-completeness "
            "tracking), so there is no partial state to accept.",
        )
    record.completeness.accepted_as_complete_by = who
    record.completeness.accepted_as_complete_at = datetime.now(timezone.utc)
    record.completeness.accepted_as_complete_note = payload.note.strip()
    record.completeness.partial = False
    # update_, not save_: save_evaluation SKIPS a record that already exists
    # (db.py:149-153), so this override would have been accepted in the
    # response and silently lost from the database.
    _store.update_evaluation(record)
    from backend.assessment import failure_ledger as _ledger
    return {
        "ok": True,
        "completeness": record.completeness.model_dump(),
        "sentence": _ledger.completeness_sentence(record),
    }


_RETRY_MAX_PMCIDS = 200


@app.post("/evaluation/{eval_id}/retry-unread")
async def retry_unread(eval_id: str, pmcids: list[str] | None = None):
    """Re-attempt retrieval and reading for the unread papers only.

    Updates the completeness figure and the partial flag in place rather than
    requiring a whole new run: the rest of the assessment is unchanged and
    re-running it would cost another 130 LLM calls to re-derive the same ratings.

    Returns the job id of the background retry.
    """
    _require_segmenter()
    record = _store.get_evaluation(eval_id)
    if not record:
        raise HTTPException(404, "Evaluation not found")
    from backend.assessment.failure_ledger import NOT_ATTEMPTED_KINDS
    from backend.retrieval.licence import valid_pmcid
    if pmcids:
        # Caller-named ids are validated and must belong to this evaluation's own
        # corpus: the route must not become a way to fetch an arbitrary PMCID.
        if len(pmcids) > _RETRY_MAX_PMCIDS:
            raise HTTPException(422, f"Name at most {_RETRY_MAX_PMCIDS} PMCIDs per retry.")
        named = [valid_pmcid(p) for p in pmcids]
        if not all(named):
            raise HTTPException(422, "Every PMCID must look like PMC followed by digits.")
        own = ({u.pmcid for u in (record.unread_papers or [])}
               | set(record.pmcids_retrieved or []))
        stray = [p for p in named if p not in own]
        if stray:
            raise HTTPException(422, f"Not part of this evaluation's corpus: {', '.join(stray[:5])}")
        targets = list(dict.fromkeys(named))
    else:
        targets = [
            u.pmcid for u in (record.unread_papers or [])
            # "not_requested" papers were never attempted because the walk met its
            # target; retrying them would widen the corpus rather than repair it, so
            # they are excluded unless named explicitly. Papers refused on licence
            # grounds are excluded for good: asking again changes nothing.
            if u.kind not in NOT_ATTEMPTED_KINDS
        ]
    if not targets:
        raise HTTPException(
            409,
            "Nothing to retry: this run has no unread papers that were attempted and failed. "
            "Papers listed as 'not requested' were never attempted — name them explicitly to "
            "widen the corpus instead.",
        )
    from backend.api.source_preflight import preflight_sources
    _source_notice = await preflight_sources()
    job_id = str(uuid.uuid4())
    _jobs[job_id] = {"status": "queued", "progress": [_source_notice] if _source_notice else [],
                     "evaluation_id": eval_id, "error": None, "cancelled": False}
    asyncio.create_task(_run_retry_unread_job(job_id, eval_id, targets))
    return {"job_id": job_id, "pmcids": targets, "status": "queued"}


async def _run_retry_unread_job(job_id: str, eval_id: str, pmcids: list[str]) -> None:
    """Re-fetch and re-read only the named papers, then update completeness.

    Deliberately narrow: it does not re-derive ratings. New statements change the
    admissible evidence set, so ``ratings_stale`` is set and the operator decides
    whether to re-assess \u2014 the alternative is a retry that silently rewrites a
    published verdict.
    """
    job = _jobs[job_id]
    job["status"] = "running"
    _started = time.time()

    def progress(msg: str) -> None:
        job["progress"].append(msg)

    try:
        from backend.assessment import failure_ledger as _ledger
        from backend.retrieval.fulltext import fetch_full_texts

        record = _store.get_evaluation(eval_id)
        if record is None:
            raise RuntimeError(f"Evaluation {eval_id} disappeared before the retry started.")

        progress(f"Retrying {len(pmcids)} unread paper(s): {', '.join(pmcids[:10])}"
                 + (" \u2026" if len(pmcids) > 10 else ""))
        epmc = EpmcClient(cache=_job_cache(job_id))
        chunker = JatsChunker()

        # Bare PMCIDs carry no licence, so resolve them with one batched metadata
        # lookup before any download. An id missing from the answer, or a failed
        # lookup, stays UNKNOWN and is refused by the gate.
        from backend.retrieval.epmc import fetch_metadata_for_pmcids
        from backend.retrieval.licence import Licence

        class _Candidate:
            licence = Licence.UNKNOWN

            def __init__(self, pmcid: str) -> None:
                self.pmcid = pmcid

        found = {m.pmcid: m for m in await asyncio.to_thread(fetch_metadata_for_pmcids, pmcids)}
        res = await fetch_full_texts(
            [found.get(p) or _Candidate(p) for p in pmcids], epmc, chunker, len(pmcids),
            progress=progress,
            concurrency=int(os.environ.get("FETCH_CONCURRENCY", "8")),
            cancel_check=lambda: _cancelled(job_id),
        )
        from backend.retrieval.licence import restrict_metadata
        restrict_metadata(record.articles_metadata, epmc.text_licences)   # QL-4
        already = set(record.pmcids_retrieved)
        newly_read = [p for p in res.pmcids_retrieved if p not in already]
        record.pmcids_retrieved.extend(newly_read)
        record.corpus_digest.update(res.body_digests)

        # Clear the resolved failures for papers now read, and record whatever
        # failed again. A retried paper that succeeds must stop being reported as
        # unread, or the completeness figure can never improve.
        read_now = set(res.pmcids_retrieved)
        record.failures = [
            f for f in (record.failures or [])
            if not (f.target in read_now
                    and f.stage in ("fulltext", "extraction", "study_records"))
        ]
        for _pmcid, (_kind, _detail) in (res.failures or {}).items():
            _ledger.record_failure(record, stage="fulltext", target=_pmcid,
                                   kind=_kind, message=_detail)

        if newly_read:
            progress(f"Re-read {len(newly_read)} paper(s); {len(res.paragraphs)} paragraph(s) "
                     f"indexed. Statement extraction for these papers is not run here \u2014 "
                     f"re-assess the evaluation to ground them.")
            record.ratings_stale = True
        else:
            progress("No paper could be read on this attempt; nothing was added.")

        record.unread_papers = _ledger.build_unread_papers(record)
        comp = _ledger.compute_completeness(
            record,
            queued=(record.completeness.queued if record.completeness else len(pmcids)),
            threshold_fraction=(record.completeness.threshold_fraction
                                if record.completeness else 0.05),
        )
        # fetch_full_texts returns early when cancelled: do not save or say "done".
        _raise_if_cancelled(job_id)
        # The retry is more work on the same assessment: its time is added.
        record.duration_seconds = round(
            (record.duration_seconds or 0) + time.time() - _started, 1)
        # update_, not save_: save_evaluation SKIPS a record that already exists
        # (db.py:149-153), so this override would have been accepted in the
        # response and silently lost from the database.
        _store.update_evaluation(record)
        progress(_ledger.completeness_sentence(record))
        job["status"] = "done"
        job["result"] = {"newly_read": newly_read, "partial": comp.partial,
                         "unread": comp.unread}
    except JobCancelled:
        job["status"] = "cancelled"
        progress("\u26d4 Stopped \u2014 nothing was saved.")
    except Exception as exc:   # noqa: BLE001 \u2014 a failed retry must not kill the server
        log.exception("retry-unread job %s failed", job_id)
        job["status"] = "error"
        job["error"] = f"{exc.__class__.__name__}: {exc}"
        progress(f"\u26a0 Retry failed: {exc}")


@app.get("/evaluations")
async def list_all_evaluations(request: Request):
    return _store.list_all_evaluations(
        _store.visible_project_ids(request.state.caller))


@app.get("/woe/rollup-modes")
async def woe_rollup_modes():
    """How an overall call may be formed, served FROM the code that forms it.

    The matrix grid and its guardrails are read out of
    ``verdict_engine._WOE_MATRIX`` rather than restated here, so the explanation
    a reviewer opens in the UI cannot drift from the rule the run applied.

    Two modes, because the Handbook and the AOP-Wiki data model want different
    things. ``handbook``: the three KER calls are reported separately and no
    combined per-KER value exists (§3; integration is a holistic narrative at
    AOP level, §4). ``matrix``: Ponder's BP×empirical convenience indicator,
    which exists because the wiki schema REQUIRES a single value on
    relationship/evidence.
    """
    from backend.assessment.verdict_engine import _WOE_MATRIX

    columns = ["High", "Moderate", "Low"]
    rows = [
        {
            "bp": bp.value,
            "cells": [{"empirical": col, "result": _WOE_MATRIX[bp][col].value} for col in columns],
        }
        for bp in (ConfidenceLevel.HIGH, ConfidenceLevel.MODERATE, ConfidenceLevel.LOW)
    ]
    return {
        "default_mode": "handbook",
        "modes": {
            "handbook": {
                "label": "Handbook",
                "headline": "Three separate calls — no combined per-KER value",
                "summary": (
                    "The Handbook reports biological plausibility, empirical support and "
                    "quantitative understanding as three separate calls for each relationship "
                    "and gives no rule for combining them. Biological plausibility is named the "
                    "most influential consideration (§4C-i) but explicitly not determinative: "
                    "empirical support contributes, and inconsistencies diminish the overall "
                    "weight (§4C-ii). Integration is a holistic narrative, and it happens at AOP "
                    "level (§4), not per relationship."
                ),
                "export_note": (
                    "The AOP-Wiki data model requires one value on "
                    "key-event-relationship/weight-of-evidence, which the Handbook does not "
                    "define. In this mode the export carries the biological-plausibility call "
                    "for that field, marked as the schema's required field rather than a "
                    "Handbook judgement."
                ),
            },
            "matrix": {
                "label": "Ponder matrix",
                "headline": "KER confidence summary indicator — a Ponder convenience",
                "summary": (
                    "A deterministic BP×empirical matrix, reproducible from the two axis "
                    "ratings alone. It is NOT a Handbook element; it exists so the required "
                    "AOP-Wiki field and the at-a-glance views have one defensible value."
                ),
                "columns": columns,
                "rows": rows,
                "guardrails": [
                    "Biological plausibility Not Specified → the indicator abstains: with no "
                    "plausibility call there is nothing to anchor.",
                    "Empirical support Not Specified → the indicator abstains: \"no empirical "
                    "data was found\" is not the claim \"the empirical data is weak\".",
                    "No High unless biological plausibility is High AND empirical support is "
                    "at least Moderate.",
                    "A genuine, unexplained empirical inconsistency (§3G-iii) knocks the "
                    "result down one ordinal level.",
                    "Empirical Low and Not Specified share the Low column (Becker et al. 2015, "
                    "KER7: strong plausibility with no empirical data → Moderate).",
                ],
                "qu_note": (
                    "Quantitative understanding is an Annex-2 narrative qualifier and is never "
                    "an input to the indicator."
                ),
            },
        },
    }


@app.get("/db/debug")
async def db_debug():
    """Diagnostic: raw table counts and first row sample."""
    import os as _os
    from backend.store.catalogue_map import primary_db_path
    db_path = primary_db_path()
    count = _store.conn.execute("SELECT COUNT(*) FROM evaluations").fetchone()[0]
    sample = _store.conn.execute(
        "SELECT id, ker_id, version, created_at FROM evaluations ORDER BY created_at DESC LIMIT 5"
    ).fetchall()
    return {
        "db_path": str(_os.path.abspath(db_path)),
        "db_exists": _os.path.exists(db_path),
        "evaluation_count": count,
        "recent": [{"id": r[0], "ker_id": r[1], "version": r[2], "created_at": str(r[3])} for r in sample],
    }


def _download_headers(record, kind: str, ext: str, *, attachment: bool = True) -> dict:
    """Content-Disposition for an export, named from the record rather than a literal.

    The AOP-Wiki zip used to send ``filename="sample.zip"`` for every evaluation,
    so every export saved under the same name and a second download silently
    became ``sample (1).zip``. The name is now subject, kind, version and the
    record's ``last_recomputed_at`` date. That date is stored on the record and
    never ``now()``, so the same record always produces the same name and a
    changed record produces a different one.

    ``backend.synthesis.export_names`` is the shared builder; the inline form
    below is the fallback for an installation that does not have it yet.
    ``attachment=False`` sends ``inline`` for pages a reader normally views in the
    tab, which still gives Save-as the right name without forcing a download.

    The except is ``ImportError`` and nothing wider, deliberately. ``EXPORT_KINDS``
    is a closed vocabulary and ``export_filename`` RAISES on a kind it does not
    know — that refusal is the whole point of the module, and it is what stops a
    sixteenth filename f-string being added quietly. A broad ``except Exception``
    here caught that refusal too: three routes were passing kinds that are not in
    the vocabulary (``aopwiki``, ``ker``), fell through to the fallback, and
    reported themselves as using the shared builder while using a different naming
    scheme. A wrong kind must now fail loudly in a test, not degrade in production.
    """
    try:
        from backend.synthesis.export_names import export_filename
        name = export_filename(record, kind, ext)
    except ImportError:
        import re as _re
        stamp = record.last_recomputed_at.strftime("%Y%m%d")
        raw = f"{record.ker_id}-{kind}-v{record.version}-{stamp}"
        name = _re.sub(r"[^A-Za-z0-9._-]+", "_", raw).strip("._") + "." + ext
    disposition = "attachment" if attachment else "inline"
    return {"Content-Disposition": f'{disposition}; filename="{name}"'}


@app.get("/evaluation/{eval_id}/report")
async def get_report(eval_id: str):
    record = _store.get_evaluation(eval_id)
    if not record:
        raise HTTPException(404, "Evaluation not found")
    md = render_report(record)
    return Response(content=md, media_type="text/plain; charset=utf-8",
                    headers=_download_headers(record, "report", "txt", attachment=False))


@app.get("/evaluation/{eval_id}/report.html")
async def get_report_html(eval_id: str):
    """Print-ready HTML report (File → Print → Save as PDF in any browser)."""
    import re as _re
    record = _store.get_evaluation(eval_id)
    if not record:
        raise HTTPException(404, "Evaluation not found")
    html = _build_html_report(record)
    return Response(content=html, media_type="text/html",
                    headers=_download_headers(record, "report", "html", attachment=False))


def _gate_aopwiki_export(record):
    """TX-03. Refuse an AOP-Wiki page export that no person has validated.

    ``partial`` stays where it is and keeps measuring what it measures, which is
    retrieval failure. This gate answers the separate question: is there evidence
    adequacy behind the ratings this page would publish. It is a Ponder safety
    check and never an approval status, and the 403 body says so rather than
    leaving the reader to infer that a passing export was approved by someone.
    """
    from backend.assessment.export_fitness import compute_export_fitness, page_block
    fitness = compute_export_fitness(record)
    if not fitness.may_export:
        raise HTTPException(403, detail={
            "error": "export_refused",
            "reasons": fitness.block_reasons,
            "export_fitness": fitness.to_dict(),
            "page_block": page_block(fitness),
        })
    return fitness


@app.get("/evaluation/{eval_id}/export-fitness")
async def get_export_fitness(eval_id: str):
    """The four export-fitness quantities, whether or not an export would proceed.

    Always available. A reader needs the read-to-identified ratio, the per-axis
    source counts, the in-domain study-record count and the human-validated
    fraction to judge an assessment, and those do not become relevant only at the
    moment of an export.
    """
    from backend.assessment.export_fitness import compute_export_fitness, page_block
    record = _store.get_evaluation(eval_id)
    if not record:
        raise HTTPException(404, "Evaluation not found")
    fitness = compute_export_fitness(record)
    return {"export_fitness": fitness.to_dict(), "page_block": page_block(fitness)}


@app.get("/evaluation/{eval_id}/aopwiki.html")
async def get_aopwiki_page(eval_id: str):
    """AOP-Wiki KER *page* export — print-ready HTML in the AOP-Wiki layout
    (File → Print → Save as PDF, or paste into the wiki)."""
    from backend.synthesis.aopwiki_page import build_aopwiki_page_html
    record = _store.get_evaluation(eval_id)
    if not record:
        raise HTTPException(404, "Evaluation not found")
    _gate_aopwiki_export(record)
    html = build_aopwiki_page_html(record)
    return Response(content=html, media_type="text/html",
                    headers=_download_headers(record, "page", "html", attachment=False))


@app.get("/evaluation/{eval_id}/aopwiki.zip")
async def get_aopwiki_zip(eval_id: str):
    """Submission proposal as a ZIP bundle (AOP-Wiki.htm + AOP-Wiki_files/ CSS) that
    reproduces the page offline with this evaluation's content."""
    from backend.synthesis.aopwiki_page import build_aopwiki_page_zip
    record = _store.get_evaluation(eval_id)
    if not record:
        raise HTTPException(404, "Evaluation not found")
    _gate_aopwiki_export(record)
    data = build_aopwiki_page_zip(record)
    return Response(content=data, media_type="application/zip",
                    headers=_download_headers(record, "proposal", "zip"))


@app.get("/docs-page")
async def docs_page():
    """Self-contained styled HTML documentation page."""
    return Response(content=_build_docs_html(), media_type="text/html")


def _build_docs_html() -> str:
    from backend.app_info import APP_NAME, APP_VERSION, GITHUB_URL, CONTACT_EMAIL
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{APP_NAME} v{APP_VERSION} — Developer Documentation</title>
<style>
  body{{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",system-ui,sans-serif;
       margin:0;background:#f8fafc;color:#1e293b;line-height:1.7;font-size:15px}}
  nav{{position:fixed;top:0;left:0;width:220px;height:100vh;background:#0f172a;color:#94a3b8;
       overflow-y:auto;padding:1.5rem 1rem;font-size:13px;box-sizing:border-box}}
  nav h2{{color:#e2e8f0;font-size:14px;margin:0 0 1rem;padding-bottom:.5rem;border-bottom:1px solid #1e293b}}
  nav a{{display:block;color:#94a3b8;text-decoration:none;padding:3px 0;line-height:1.4}}
  nav a:hover{{color:#e2e8f0}}
  nav .section-link{{font-weight:600;color:#cbd5e1;margin-top:.75rem}}
  .wrap{{max-width:900px;margin:0 auto;padding:2rem 2rem 4rem 240px}}
  h1{{font-size:1.7rem;font-weight:800;letter-spacing:-.01em;margin:0 0 .3rem;color:#0f172a}}
  h2{{font-size:1.05rem;font-weight:800;color:#0f172a;margin:2.5rem 0 .6rem;
     border-bottom:2px solid #e2e8f0;padding-bottom:.4rem;text-transform:uppercase;letter-spacing:.04em}}
  h3{{font-size:.95rem;font-weight:700;margin:1.4rem 0 .3rem;color:#1e4ed8}}
  h4{{font-size:.9rem;font-weight:600;margin:1rem 0 .2rem;color:#334155}}
  p{{margin:.5rem 0 .9rem}}
  code{{background:#f1f5f9;padding:1px 6px;border-radius:4px;font-size:.83em;font-family:ui-monospace,monospace}}
  pre{{background:#0f172a;color:#94a3b8;padding:1rem 1.2rem;border-radius:8px;overflow-x:auto;
       font-size:13px;line-height:1.65}}
  table{{border-collapse:collapse;font-size:13px;margin:.5rem 0 1rem;width:100%}}
  th,td{{border:1px solid #cbd5e1;padding:6px 10px;text-align:left;vertical-align:top}}
  th{{background:#f1f5f9;font-weight:600}}
  .note{{background:#eff6ff;border:1px solid #bfdbfe;border-radius:8px;padding:.8rem 1.2rem;
         font-size:13px;color:#1e40af;margin:.8rem 0}}
  .warn{{background:#fef3c7;border:1px solid #fcd34d;border-radius:8px;padding:.8rem 1.2rem;
         font-size:13px;color:#92400e;margin:.8rem 0}}
  .sub{{color:#64748b;font-size:13px;margin-bottom:1.5rem}}
  .pill{{display:inline-block;padding:2px 10px;border-radius:10px;font-size:12px;font-weight:600;
         background:#dcfce7;color:#15803d}}
  ul,ol{{padding-left:1.4rem;margin:.4rem 0 .9rem}}
  li{{margin-bottom:.3rem}}
  .toc-num{{color:#94a3b8;margin-right:4px}}
  @media(max-width:700px){{nav{{display:none}}.wrap{{padding:1.5rem 1rem}}}}
</style></head><body>

<nav>
  <h2>{APP_NAME} v{APP_VERSION}</h2>
  <a href="#overview" class="section-link">1. Overview</a>
  <a href="#architecture" class="section-link">2. Architecture</a>
  <a href="#pipeline" class="section-link">3. End-to-end pipeline</a>
  <a href="#topics" class="section-link">4. Topic module system</a>
  <a href="#retrieval" class="section-link">5. Evidence retrieval</a>
  <a href="#grounding" class="section-link">6. Grounding & spans</a>
  <a href="#rating" class="section-link">7. Rating engines</a>
  <a href="#woe" class="section-link">8. Confidence indicator</a>
  <a href="#prisma" class="section-link">9. PRISMA-style counts</a>
  <a href="#humanloop" class="section-link">10. Human-in-the-loop</a>
  <a href="#tools" class="section-link">11. External tools</a>
  <a href="#config" class="section-link">12. Configuration</a>
  <a href="#report" class="section-link">13. Report & schema</a>
  <a href="#limits" class="section-link">14. Limitations</a>
  <a href="#faq" class="section-link">15. FAQ</a>
  <a href="#refs" class="section-link">References</a>
  <a href="#cite" class="section-link">How to Cite</a>
</nav>

<div class="wrap">

<h1>{APP_NAME} — Developer Documentation</h1>
<p class="sub">v{APP_VERSION} · OECD Bradford Hill helper · AOP-Wiki · Europe PMC ·
<a href="{GITHUB_URL}" target="_blank">GitHub ↗</a> · Contact: {CONTACT_EMAIL}</p>

<div class="warn"><strong>Scope disclaimer:</strong> {APP_NAME} is a helper/triage tool, not a
guideline-compliant evaluation instrument. All assessments require human expert validation before use
in regulatory or scientific decision-making.</div>

<!-- ═══════════════════════════════════════════════════════════════════════ -->
<h2 id="overview">1. Overview</h2>

<p>{APP_NAME} is an agentic system that automates the OECD Bradford Hill Weight-of-Evidence (WoE)
assessment for AOP Key Event Relationships (KERs). Given a KER numeric ID from AOP-Wiki, it
retrieves Open-Access literature from Europe PMC, grounds supporting and counter-evidence in verbatim
text spans, assigns qualitative ratings to the three OECD tailored Bradford Hill considerations, and
produces a structured report that mirrors the AOP-Wiki KER-page format.</p>

<h3>Key constraints (hard limits, enforced in code)</h3>
<ul>
  <li><strong>Open Access only.</strong> Every quotable source is OA full text (Europe PMC filter:
  <code>OPEN_ACCESS:Y AND IN_EPMC:Y AND HAS_FT:Y AND NOT SRC:PPR</code>). No abstracts, no
  paywalled content.</li>
  <li><strong>No quote without a stored span.</strong> Every claim resolves to a verified verbatim
  quote (<code>PMCID + paragraph_index + char_start + char_end</code>); verification is enforced
  server-side. Unverifiable claims are rejected and never stored.</li>
  <li><strong>Evidence base bounded.</strong> Assessments draw from a date-windowed, cap-bounded
  subset of the OA literature. <strong>Not exhaustive.</strong></li>
  <li><strong>AOP-Wiki = structure only.</strong> Its causality ratings (WoE, QU) are never read.
  A missing snapshot + unreachable native JSON fails loudly — never drives a phantom assessment.</li>
  <li><strong>Qualitative ratings only.</strong> High / Moderate / Low / Not Specified. No numeric
  score, no weighting formula (Becker 2015 defers MCDA; Collier 2003 warns against aggregation).</li>
  <li><strong>Uncertainties explicit.</strong> Every topic carries a mandatory
  <code>uncertainties</code> field; hiding uncertainty is treated as a code defect.</li>
</ul>

<!-- ═══════════════════════════════════════════════════════════════════════ -->
<h2 id="architecture">2. Architecture &amp; design</h2>

<h3>Component overview</h3>
<pre>
KER ID entered
    │
    ▼
backend/ingestion/          ← AOP-Wiki fetch (snapshot + native JSON feeds)
    │  fetch_ker / fetch_ke
    ▼
backend/assessment/assessor.py
    │  build_search_query()  ← Claude: mechanism extraction + query gen (one call, two fields)
    ▼
backend/retrieval/epmc.py   ← Europe PMC search + full-text fetch (JATS XML)
    ▼
backend/retrieval/jats.py   ← JATS chunker → addressable units
    │                            (abstract + body paragraphs + table rows + figure captions)
    ▼
backend/retrieval/passage_store.py ← BM25 + sentence-transformer hybrid index
    ▼
backend/assessment/assessor.py
    │  KERAssessor.assess()
    │  _full_paper_extraction() ← each paper read IN FULL, one paper per call
    │  _gather()             ← LLM tool-calling evidence loop (cross-paper synthesis)
    │  retrieve_passages()   → hybrid ranked passages (full paragraph text)
    │  add_grounded_statement() → 4-tier span verification
    ▼
backend/assessment/verdict_engine.py ← derive_ratings() (Becker Table 1 rubric)
    ▼
backend/assessment/topic_engine.py  ← prose/applicability/synthesis topics
    ▼
backend/store/              ← PonderDB (DuckDB) — persist EvaluationRecord
    ▼
backend/synthesis/          ← Markdown report + XSD-valid XML export
backend/api/app.py          ← FastAPI + SSE + HTML report + docs page
    ▼
frontend/                   ← React + Vite: topic selector, statement UI, graph
</pre>

<h3>Key design decisions</h3>
<ul>
  <li><strong>No numeric aggregation.</strong> The OECD tailored Bradford Hill framework uses ordinal
  qualitative ratings. Becker et al. (2015) explicitly defers numeric aggregation (MCDA) to future
  work; Collier (2003) warns against treating ordinal scales as cardinal. Ponder follows this
  prescription exactly: LLM reasoning assigns H/M/L, no formula produces an aggregate score.</li>
  <li><strong>BP-anchored overall WoE.</strong> Biological plausibility is the most influential
  consideration (Handbook §4C-i). The roll-up applies a fixed matrix in code, not a weighted average,
  and a Low plausibility call caps the result at Low.
  Quantitative understanding replaces essentiality as the third KER axis — essentiality is an
  AOP-level consideration (Handbook §4B).</li>
  <li><strong>Counter-evidence as an input, not a gate.</strong> Counter-evidence is actively searched
  and surfaced in uncertainties (Phillips &amp; Goodman 2004). A rating is never withheld solely
  because none was found; its absence is documented.</li>
  <li><strong>Human-in-the-loop is primary.</strong> Automated ratings are starting points. Users
  accept/reject statements, run re-assessment, and apply sticky overrides with recorded rationale.
  Override provenance is propagated into the roll-up rationale and the report.</li>
  <li><strong>Verbatim quote invariant.</strong> Every statement must be grounded in an exact
  substring of a stored, retrieved paragraph. This prevents hallucinated citations.</li>
</ul>

<!-- ═══════════════════════════════════════════════════════════════════════ -->
<h2 id="pipeline">3. End-to-end pipeline</h2>

<p>The full evaluation pipeline from KER ID to stored result:</p>

<h4>Step 0 — KER structure resolution</h4>
<p><code>fetch_ker(ker_id, snapshot)</code> resolves the KER structure in three tiers:
(1) local AOP-Wiki XML snapshot, (2) live native JSON feeds
(<code>aopwiki.org/relationships/{{id}}.json</code>), (3) stub — which fails loudly.
<code>fetch_ke()</code> resolves upstream/downstream KE titles via the same chain.</p>

<h4>Step 1 — LLM query generation</h4>
<p><code>build_search_query()</code> in <code>assessor.py</code> makes one Anthropic Claude call that
returns structured JSON with two fields (mechanism, then query):</p>
<ul>
  <li><strong>Step A — Mechanism extraction:</strong> Identify the molecular/cellular processes
  connecting the two KEs. AOP-specific scoping (organ, tissue, cell type, species, life stage) is
  explicitly discarded unless intrinsic to the mechanism — a KER is a reusable mechanistic module
  that recurs across many AOPs.</li>
  <li><strong>Step B — Boolean query generation:</strong> Build a Europe PMC boolean query from the
  extracted mechanism. Guardrails strip markdown, newlines, OA filter clauses the model may append,
  unbalanced parentheses, and trailing Boolean operators. Queries over 1 500 chars fall back to title
  concatenation.</li>
</ul>
<p>Per-topic queries (<code>build_topic_queries()</code>) are pure string assembly — no additional
LLM calls at query-build time. Each topic appends its own retrieval hint to the base query.</p>

<h4>Step 2 — EPMC search</h4>
<p>The main search and a relaxed-date-window biological-plausibility search run concurrently in
worker threads (<code>asyncio.to_thread</code>), keeping blocking HTTP calls off the event loop.
Article-type filters (<code>ARTICLE_TYPE:</code> clauses) can be applied per-request from the UI.
The raw EPMC <code>hitCount</code> is captured as the PRISMA "identified" count.</p>

<h4>Step 3 — Full-text retrieval with backfill</h4>
<p>The ranked candidate pool is walked until <code>MAX_FULL_TEXT</code> successful full texts are
reached (or the pool is exhausted). A 404 logs the miss, increments the backfill counter, and
pulls the next ranked paper — ensuring a run is not silently left short of its configured count.
JATS XML is parsed by <code>JatsChunker</code> into addressable paragraphs with section XPath
labels. Paragraphs are added to a <code>PassageStore</code> hybrid index.</p>

<h4>Step 4a — Full-paper extraction (section-complete)</h4>
<p>What counts as "the paper" is exactly what <code>JatsChunker.chunk()</code> indexed:
abstract paragraphs (plain, structured and typed abstracts such as an author summary),
every <code>&lt;body&gt;</code> section paragraph, each table caption and each table row, and each
figure caption. References, acknowledgements and supplementary files are not indexed.
Abstract units are emitted last so body paragraph indices never shift — stored spans and
reused statement-bank entries address units by <code>(pmcid, paragraph_index)</code> — and
readers order the abstract first.</p>
<p>Before the retrieve-driven loop, <code>_full_paper_extraction()</code> reads every indexed
paper <em>in full</em>: one LLM call per paper, carrying all of that paper's paragraphs addressed
as <code>[§index | section_xpath | section title]</code>, asking for grounded statements across the
three rated axes. Papers are processed concurrently under the same token-aware limiter, and each
returned statement passes through the <em>same</em> <code>add_grounded_statement</code> verification
as the loop below — verbatim-quote check, fuzzy re-anchoring, per-axis caps, dedup — so grounding
integrity is identical on both paths. The paper's PMCID is fixed by the caller, never taken from
the model. This exists because a retrieve-only walk shows the model solely the passages its own
queries surfaced, leaving whole sections (Methods for study design, results tables for concordance)
invisible and the evidence set variable run to run. Accepted statements are counted in
<code>prisma_counts["full_paper_statements"]</code>. Set
<code>ENABLE_FULL_PAPER_EXTRACTION=false</code> to reproduce the retrieve-only behaviour.</p>

<h4>Step 4b — Evidence grounding loop</h4>
<p><code>KERAssessor.assess()</code> then runs an LLM tool-calling loop over the whole corpus for
cross-paper synthesis and anything 4a missed. The model may call:
<code>retrieve_passages(query, top_k)</code> to retrieve ranked passages (each carrying its
<em>full</em> paragraph text, not a 400-character preview), and
<code>add_grounded_statement(consideration_key, claim, pmcid, paragraph_index, verbatim_quote,
stance)</code> to propose a statement. Each proposed statement goes through 4-tier span
verification (see §6). The loop gathers toward a per-axis supporting-statement target and stops on a
stall-guard (no new statements in 3 iterations) or the MAX_ITER ceiling.</p>

<h4>Step 5 — Rating derivation</h4>
<p><code>derive_ratings()</code> in <code>verdict_engine.py</code> calls Claude once per rated axis
with the full admissible evidence set and the Becker Table 1 H/M/L descriptors verbatim. A
deterministic cross-check — applied to empirical support only, counting studies with a dependent
change in both key events under a distinct stressor — is logged for auditability but never
overrides the LLM reasoning.</p>

<h4>Step 6 — Topic engine</h4>
<p><code>run_topics()</code> in <code>topic_engine.py</code> produces <code>TopicResult</code>
objects for prose, applicability, and synthesis topics using the shared evidence pool and
per-topic LLM prompts.</p>

<h4>Step 7 — Storage &amp; report</h4>
<p>The <code>EvaluationRecord</code> is saved to <strong>PonderDB</strong> (DuckDB). PRISMA counts
and per-phase exclusions are populated from run telemetry. Reports are generated on demand as
Markdown (<code>/evaluation/{{id}}/report</code>) or print-ready HTML
(<code>/evaluation/{{id}}/report.html</code>).</p>

<!-- ═══════════════════════════════════════════════════════════════════════ -->
<h2 id="topics">4. Topic module system</h2>

<p>Topics are defined in <code>backend/assessment/topics.py</code>. Each topic has a key, label,
Handbook section, kind, whether it is rated, a retrieval query hint, and a dependency list
(synthesis topics auto-include their inputs). The orchestrator iterates only selected topics.</p>

<table>
  <tr><th>Key</th><th>Label</th><th>§</th><th>Kind</th><th>Rated</th></tr>
  <tr><td><code>aops_referencing</code></td><td>AOPs Referencing Relationship</td><td>3C</td><td>structural</td><td>—</td></tr>
  <tr><td><code>ker_description</code></td><td>KER Description</td><td>3E</td><td>prose</td><td>—</td></tr>
  <tr><td><code>evidence_strategy</code></td><td>Evidence Collection Strategy</td><td>3F</td><td>prose</td><td>—</td></tr>
  <tr><td><code>biological_plausibility</code></td><td>Biological Plausibility</td><td>3G-i / Annex 1</td><td>rated</td><td>✅</td></tr>
  <tr><td><code>empirical_support</code></td><td>Empirical Evidence</td><td>3G-ii / Annex 1</td><td>rated</td><td>✅</td></tr>
  <tr><td><code>modulating_factors</code></td><td>Known Modulating Factors</td><td>3H</td><td>prose (table)</td><td>—</td></tr>
  <tr><td><code>quantitative_understanding</code></td><td>Quantitative Understanding</td><td>3I / Annex 2</td><td>rated</td><td>✅</td></tr>
  <tr><td><code>taxonomic_applicability</code></td><td>Taxonomic Applicability</td><td>3D</td><td>applicability</td><td>—</td></tr>
  <tr><td><code>sex_applicability</code></td><td>Sex Applicability</td><td>3D</td><td>applicability</td><td>—</td></tr>
  <tr><td><code>life_stage_applicability</code></td><td>Life Stage Applicability</td><td>3D</td><td>applicability</td><td>—</td></tr>
  <tr><td><code>domain_of_applicability</code></td><td>Domain of Applicability</td><td>3D/4A</td><td>synthesis</td><td>—</td></tr>
  <tr><td><code>overall_ker_woe</code></td><td>Overall KER WoE</td><td>Annex 1</td><td>synthesis</td><td>✅</td></tr>
</table>

<p>Rendering order on the KER page is defined in <code>backend/assessment/ker_page_order.py</code>
— a single source of truth imported by all three renderers (Markdown report, HTML report,
EvaluationPanel). Each topic emits: <code>rating</code>, <code>narrative</code>,
<code>table_rows</code>, <code>methods</code>, <code>uncertainties</code>, <code>no_evidence</code>.</p>

<!-- ═══════════════════════════════════════════════════════════════════════ -->
<h2 id="retrieval">5. Evidence retrieval</h2>

<h3>Europe PMC search query</h3>
<p>The base OA filter applied to every search (non-negotiable):
<code>OPEN_ACCESS:Y AND IN_EPMC:Y AND HAS_FT:Y AND NOT SRC:PPR</code></p>
<p>Optional article-type filters are injected as:
<code>AND (PUB_TYPE:"Journal Article" OR PUB_TYPE:"Review")</code>.
Europe PMC uses the <code>PUB_TYPE</code> field (not <code>ARTICLE_TYPE</code>).
Controlled vocabulary values: <code>Journal Article</code>, <code>Review</code>,
<code>Preprint</code>, <code>Book Chapter</code>.</p>
<p>Date window: <code>AND FIRST_PDATE:[YYYY TO YYYY]</code> (default 15 years; user-configurable per evaluation).
Biological plausibility queries always relax this window entirely (Handbook §3G-i).</p>

<h3>Full-text retrieval</h3>
<p>JATS XML is fetched from
<code>https://www.ebi.ac.uk/europepmc/webservices/rest/{{pmcid}}/fullTextXML</code>.
The client (<code>EpmcClient</code>) throttles requests (<code>_MIN_DELAY=1.2s</code>,
<code>_JITTER=0.4s</code>) and retries on 503/timeout with exponential backoff (Tenacity, 8
attempts, min 3s, max 90s). Persistent failure raises <code>EpmcUnavailable</code> — a user-facing
state, not an uncaught RetryError.</p>

<h3>JATS chunker</h3>
<p><code>JatsChunker</code> in <code>backend/retrieval/jats.py</code> parses JATS XML into
<code>Paragraph</code> objects, each with a section XPath label, paragraph index, and verbatim text.
Tables and figures are skipped (no coherent verbatim text to ground). Paragraphs are bounded by word
count and character count to be useful for span extraction.</p>

<h3>Passage retrieval — hybrid BM25 + embedding</h3>
<p><code>PassageStore</code> in <code>backend/retrieval/passage_store.py</code> builds a BM25
index (<code>rank-bm25 v0.2.2</code>, BM25Okapi) and a sentence-transformer embedding index
(<code>all-MiniLM-L6-v2</code>, MIT licence) over all indexed paragraphs. At retrieval time:</p>
<ol>
  <li>BM25 scores are computed and min-max normalised to [0,1].</li>
  <li>Cosine similarities from the embedding matrix are normalised to [0,1].</li>
  <li>Hybrid score: <code>0.5 × BM25_norm + 0.5 × embed_norm</code> (equal weights).</li>
  <li>Top-k × 2 passages are fetched, filtered by minimum score (0.10) and passage length
  (20–500 words, ≤2 000 chars), then ranked by hybrid score.</li>
  <li>A verbatim quote is extracted from each passage (best sentence by query-term overlap)
  and a span is verified (see §6). Only passages with verified spans are returned.</li>
</ol>
<div class="note"><strong>Why 56/60 papers may yield no statements:</strong> Grounding happens
during Claude's tool-use loop. The model calls <code>retrieve_passages(query)</code> which
returns top-k passages from the hybrid index — passages from lower-ranked papers score below
those from the most relevant papers and may never be retrieved. "Indexed but yielded no grounded
statement" means the paper's paragraphs were in the index but their hybrid scores were consistently
below the passages retrieved from more relevant papers. This is expected behaviour: not all indexed
papers contain passages that score highly for the specific KER mechanism query.</div>

<!-- ═══════════════════════════════════════════════════════════════════════ -->
<h2 id="grounding">6. Grounding &amp; the no-quote-without-span invariant</h2>

<p>Every <code>GroundedStatement</code> must have a non-null <code>span</code> field containing
<code>(pmcid, section_xpath, paragraph_index, char_start, char_end, verbatim_quote)</code>.
This invariant is enforced in <code>KERAssessor._tool_add_statement()</code> via a 4-tier
matching cascade:</p>

<ol>
  <li><strong>Exact substring match</strong> — quote found verbatim in the stored paragraph text.</li>
  <li><strong>Case-insensitive match</strong> — ASCII-folded comparison.</li>
  <li><strong>Whitespace-normalised match</strong> — collapse all whitespace to single spaces.</li>
  <li><strong>Fuzzy re-anchoring</strong> — find the highest-similarity real substring (sliding
  window) that exceeds the acceptance threshold. The stored quote is always the actual source
  substring, never the model's wording. Re-anchored statements are flagged in PRISMA counts.</li>
</ol>
<p>If all tiers fail, the statement is rejected and never stored. This prevents hallucinated
citations regardless of what the model claims to have found.</p>

<!-- ═══════════════════════════════════════════════════════════════════════ -->
<h2 id="rating">7. Rating engines &amp; verdict logic</h2>

<h3>Biological Plausibility (§3G-i, Annex 1)</h3>
<p>Prompt includes: upstream KE title, downstream KE title, all admissible grounded statements
(supporting + counter), and the <strong>verbatim Becker Table 1 descriptors for biological
plausibility</strong> (H/M/L/NS). The model reasons on mechanistic basis, receptor/pathway
understanding, and species conservation. The date window for BP retrieval is relaxed (no 15-year
limit) because canonical textbook knowledge is often older.</p>

<h3>Empirical Support (§3G-ii, Annex 1)</h3>
<p>The Empirical Support topic produces a by-species concordance table with columns: Dose,
Temporal, Incidence — matching the AOP-Wiki KER page format. The prompt uses the verbatim Becker
Table 1 empirical support descriptors and asks for dose/temporal/incidence assessment for each
species in the evidence. "Untestable" is the correct output when the data do not support a
species-specific assessment.</p>

<h3>Quantitative Understanding (§3I, Annex 2)</h3>
<p>Uses the verbatim Annex 2 descriptors. Focuses on: response-response relationships (equations /
computational models), time-scale dynamics, feedback loops, modulating factors in quantitative
predictions. A "Low" rating is correct when the direction of the relationship is inconsistent across
studies or no formal quantitative relationship exists.</p>

<h3>Rating rubric (Becker Table 1, verbatim)</h3>
<table>
  <tr><th>Rating</th><th>Descriptor summary</th></tr>
  <tr><td>High</td><td>Well-supported by multiple independent lines of evidence; consistent; mechanism is robust</td></tr>
  <tr><td>Moderate</td><td>Plausible with supporting evidence; some gaps or inconsistency remain</td></tr>
  <tr><td>Low</td><td>Hypothetical, indirect, inconsistent, or contradicted</td></tr>
  <tr><td>Not Specified</td><td>No admissible supporting evidence after grounding</td></tr>
</table>
<div class="note"><strong>Counter-evidence is NOT a gate.</strong> It is sought, surfaced in
uncertainties, and considered in reasoning. A rating is never withheld solely because no
counter-evidence was found (Phillips &amp; Goodman 2004).</div>

<!-- ═══════════════════════════════════════════════════════════════════════ -->
<h2 id="woe">8. KER Confidence Summary Indicator (overall)</h2>

<p>The indicator is <strong>anchored on biological plausibility</strong>, the most influential
consideration (Handbook §4C-i; Becker 2015). It is computed in code by a fixed matrix, not by the
model: the model writes the narrative that accompanies it, and no weighting formula or arithmetic
is applied anywhere.</p>
<table>
  <tr><th>Biological plausibility</th><th>Empirical High</th><th>Empirical Moderate</th><th>Empirical Low</th><th>Empirical Not Specified</th></tr>
  <tr><td>High</td><td>High</td><td>Moderate</td><td>Moderate</td><td>Not Specified</td></tr>
  <tr><td>Moderate</td><td>Moderate</td><td>Moderate</td><td>Low</td><td>Not Specified</td></tr>
  <tr><td>Low</td><td>Low</td><td>Low</td><td>Low</td><td>Not Specified</td></tr>
  <tr><td>Not Specified</td><td colspan="4">Not Specified</td></tr>
</table>
<ul>
  <li>A Low plausibility call <strong>caps</strong> the indicator at Low, whatever the empirical
      column says: the indicator cannot stand above its own anchor. Strong observed concordance
      under a Low plausibility call is reported unmodified as the empirical axis and in the
      study-record table (decision D-01, changed 2026-10 from Moderate).</li>
  <li>An <strong>abstaining empirical axis</strong> makes the indicator abstain. "No admissible
      empirical evidence was found" is not "the empirical evidence is weak", and the axis's
      <code>empty_reason</code> states which absence it was (decision D-05, changed 2026-10 from
      sharing the Low column).</li>
  <li>Quantitative understanding is <strong>not an input</strong>. It qualifies the reading in
      words and is reported as its own axis.</li>
  <li>A genuine unexplained inconsistency in the evidence downgrades the result one level.</li>
</ul>
<p>Quantitative Understanding replaces essentiality as the third KER axis — this is a
non-Handbook convenience roll-up. Essentiality is an AOP-level consideration (Handbook §4B),
not on the KER page.</p>

<h3>How much evidence is behind a rating</h3>
<p>Three separate things are reported beside every rated axis, and none of them is the rating:</p>
<ul>
  <li><strong>The source count</strong> (<code>n_distinct_sources</code>) — distinct Open Access
      articles behind the supporting statements. A count only: it tests neither independence
      between the articles, nor consistency, nor risk of bias, so three reviews of the same
      primary studies count as three.</li>
  <li><strong>A characterisation of the evidence base</strong>
      (<code>evidence_appraisal</code>) — written by its own model call, separate from the rating
      call: what the base consists of, which studies carry it and how they were designed, what it
      can support and what it cannot, plus a caveat where the counts over- or understate it. It
      classifies the base as <em>direct</em>, <em>indirect</em>, <em>mixed</em> or <em>none</em>
      following Annex 1 footnote 3, which distinguishes experiments specifically designed to
      consider the element from inference drawn out of studies designed for other ends. It carries
      no grade and no rating: the Handbook's unit is a call plus its rationale and defines no
      second scale, so a parallel grade would be read as a competing verdict (decision D-03).
      A separate call by design — a characterisation written by the call that chose the rating
      would be a defence of that rating rather than a reading of the evidence.</li>
</ul>

<!-- ═══════════════════════════════════════════════════════════════════════ -->
<h2 id="prisma">9. PRISMA-style counts &amp; per-phase exclusions</h2>

<p>Ponder keeps PRISMA-informed record-keeping over a single database (Europe PMC) for each
assessment run. It is not a registered or protocol-driven systematic review: there is no
pre-registered protocol, one database is searched, and screening is partly an LLM pass. The counts
below let a reader see what each stage of this run kept and dropped. Phases (stored in <code>record.prisma_counts</code> and
<code>record.prisma_excluded</code>):</p>
<table>
  <tr><th>Phase</th><th>Description</th></tr>
  <tr><td>identified</td><td>Raw EPMC <code>hitCount</code> for the search query + OA filter</td></tr>
  <tr><td>after_date_oa_filter</td><td>Articles passing the date window (included in returned list)</td></tr>
  <tr><td>abstract_screened</td><td>Candidates that passed title/abstract screening (an LLM
  pass over the main pool; axis-pass sources bypass it, see §Retrieval)</td></tr>
  <tr><td>screened</td><td>Full-text retrieval attempts (including backfill past 404s)</td></tr>
  <tr><td>fulltext_retrieved</td><td>Successful full-text JATS XML fetches</td></tr>
  <tr><td>candidate_statements</td><td>Statements proposed by the LLM in the grounding loop</td></tr>
  <tr><td>statements_reanchored</td><td>Statements accepted via fuzzy re-anchoring (tier 4)</td></tr>
  <tr><td>with_statement</td><td>Distinct papers that contributed ≥1 grounded statement</td></tr>
  <tr><td>total_statements</td><td>All accepted grounded statements across all considerations</td></tr>
</table>
<p>Per-phase exclusion reasons are stored in <code>record.prisma_exclusion_reasons</code> and
rendered in the Review tab and the Markdown/HTML reports.</p>

<!-- ═══════════════════════════════════════════════════════════════════════ -->
<h2 id="humanloop">10. Human-in-the-loop</h2>

<h3>Statement validation</h3>
<p>Users can Accept or Reject individual grounded statements. Rejecting a statement removes it from
the admissible evidence set and marks the verdict stale. Accepted statements are the default
admissible set. Stale verdicts are flagged in the UI and report header.</p>

<h3>Re-assessment</h3>
<p>POST <code>/evaluation/{{id}}/reassess</code> re-derives all rated-axis verdicts from the
current admissible statement set (Claude reasoning pass). Prose and applicability topics are not
re-run (they depend on the same evidence pool). The re-assessment streams progress via SSE.</p>

<h3>Rating overrides</h3>
<p>POST <code>/evaluation/{{id}}/override</code> records a sticky human override with:
<code>consideration_key</code>, <code>rating</code>, <code>rationale</code>, optional
<code>doi</code> or <code>pmid</code> (APA-7 citation fetched automatically). Overrides survive
re-assessment until explicitly released. Override provenance is appended to the roll-up rationale
and listed in the report's Expert Actions section.</p>

<!-- ═══════════════════════════════════════════════════════════════════════ -->
<h2 id="tools">11. External tools, models &amp; licences</h2>

<table>
  <tr><th>Tool / Model</th><th>Version / ID</th><th>Licence</th><th>Use</th></tr>
  <tr><td>LLM provider: Anthropic Claude (the only adapter in this version)</td><td>claude-sonnet-5-5 (default); claude-haiku-5-5 / claude-opus-5-5 (optional)</td><td>Commercial API (Anthropic)</td><td>Query gen, evidence grounding loop, per-paper extraction, rating derivation, topic prose. The provider and model that actually ran are recorded with each run.</td></tr>
  <tr><td>sentence-transformers</td><td>all-MiniLM-L6-v2 (384-dim)</td><td>MIT</td><td>Passage embeddings for hybrid retrieval</td></tr>
  <tr><td>rank-bm25</td><td>0.2.2</td><td>Apache 2.0</td><td>BM25Okapi passage scoring</td></tr>
  <tr><td>Europe PMC REST API</td><td>v5 / v6 (search, fullTextXML)</td><td>Europe PMC terms of use (<a href="https://europepmc.org/Terms" target="_blank" rel="noopener">europepmc.org/Terms</a>). Each article carries its own licence; Ponder downloads full text only for papers whose licence it can read and allows.</td><td>Article search, full-text JATS XML retrieval</td></tr>
  <tr><td>AOP-Wiki public JSON endpoints</td><td><code>aopwiki.org/*.json</code>, read at the time shown on each field</td><td>CC BY SA 4.0</td><td>KER / KE structure, AOP membership (structure only, not ratings). Every field carries the source and the time it was read; the pinned snapshot is the reference copy.</td></tr>
  <tr><td>DuckDB</td><td>≥0.10</td><td>MIT</td><td>PonderDB — local evaluation storage (EvaluationRecord, statements, validations)</td></tr>
  <tr><td>FastAPI</td><td>≥0.110</td><td>MIT</td><td>REST API + SSE progress streaming</td></tr>
  <tr><td>lxml</td><td>≥4.9</td><td>BSD</td><td>AOP-Wiki snapshot XML parsing, JATS chunking</td></tr>
  <tr><td>httpx</td><td>≥0.27</td><td>BSD</td><td>HTTP client (async-capable, used sync with Tenacity retry)</td></tr>
  <tr><td>tenacity</td><td>≥8.3</td><td>Apache 2.0</td><td>Retry/backoff for EPMC 503/timeout</td></tr>
  <tr><td>Pydantic</td><td>v2</td><td>MIT</td><td>Data models (EvaluationRecord, GroundedStatement, etc.)</td></tr>
  <tr><td>React + Vite</td><td>React 18, Vite 5</td><td>MIT</td><td>Frontend SPA</td></tr>
</table>

<h3>LLM provider and model configuration</h3>
<p>Ponder runs on Anthropic Claude over the Messages API, configured with
<code>ANTHROPIC_API_KEY</code> and <code>ANTHROPIC_MODEL</code> in the Settings panel. The
Google Gemini provider was removed: it was a second code path that nothing used, and
every call now builds Ponder's own request types (<code>backend/llm_types.py</code>) which
<code>backend/llm_provider.py</code> translates into Messages API fields (system instruction,
JSON output, function declarations, tool results).</p>
<p><strong>There is no temperature setting, and no LLM call in Ponder is run at
temperature&nbsp;0.</strong> The parameter is deprecated upstream and models released after
Claude Opus 4.6 reject every value but 1.0 with an HTTP 400, so a <code>temperature=0</code>
passed by a call site was accepted and then silently dropped. The request type no longer
defines the field at all, so passing one is an immediate error rather than a no-op. Run-to-run
variation therefore has to be constrained by other means — a strict output contract,
deterministic ordering and a fixed span vocabulary — and reproducibility figures for this
tool should be read with that in mind. Reasoning effort is set with
<code>ANTHROPIC_EFFORT</code>; extended thinking cannot be switched off on the current models.</p>
<p>Two further request-shape details are handled by the provider layer rather than the call
sites: a forced-tool request (<code>mode="ANY"</code>) becomes <code>tool_choice: auto</code>
plus a system directive naming the callable tools, because the current reasoning models reject
<code>any</code>/<code>tool</code> with a 400; and <code>max_tokens</code> is floored at 16384
because adaptive thinking is on by default and its tokens count toward that cap even when the
thinking text is not returned.</p>
<p>Default model: <code>claude-sonnet-5-5</code>. Per-stage routing
(<code>EXTRACTION_MODEL</code>, <code>VERDICT_MODEL</code>) keeps the mechanical gather and
study-extraction loop on a cheaper model (<code>claude-haiku-5-5</code>) and the ratings and
prose topics on a reasoning model; the extraction stage is never routed to a Claude
Opus/Fable model. Token budgets are set per call type — the grounding loop uses a larger
context window to fit all indexed paragraphs. Every call is admitted by a cross-process
limiter that meters input tokens, output tokens and request count against the account's
per-minute ceilings.</p>

<h3>Europe PMC rate limits</h3>
<p>Requests are throttled (<code>MIN_DELAY=1.2s</code> + <code>JITTER=0–0.4s</code>). On HTTP 429,
a 10-second backoff is applied before the next tenacity retry. Persistent 503/timeout raises
<code>EpmcUnavailable</code> after 8 attempts — surfaced as a user-facing job error.</p>

<!-- ═══════════════════════════════════════════════════════════════════════ -->
<h2 id="config">12. Configuration &amp; customisation</h2>

<h3>Environment variables (<code>.env</code>)</h3>
<table>
  <tr><th>Variable</th><th>Default</th><th>Description</th></tr>
  <tr><td><code>LLM_PROVIDER</code></td><td>anthropic</td><td>LLM provider (only <code>anthropic</code> is supported)</td></tr>
  <tr><td><code>ANTHROPIC_API_KEY</code></td><td>required for Claude</td><td>Anthropic API key (Messages API)</td></tr>
  <tr><td><code>ANTHROPIC_MODEL</code></td><td>claude-sonnet-5-5</td><td>Claude model ID</td></tr>
  <tr><td><code>ANTHROPIC_EFFORT</code></td><td>model default</td><td>Reasoning effort: low | medium | high | xhigh | max</td></tr>
  <tr><td><code>ANTHROPIC_MAX_TOKENS</code></td><td>16384</td><td>Floor for max_tokens (thinking tokens count toward it)</td></tr>
  <tr><td><code>ANTHROPIC_MODEL</code></td><td>claude-sonnet-5-5</td><td>LLM model ID</td></tr>
  <tr><td><code>NCBI_API_KEY</code></td><td>optional</td><td>NCBI E-utilities key (higher rate limits for taxon-id resolution)</td></tr>
  <tr><td><code>EPMC_API_BASE</code></td><td>https://www.ebi.ac.uk/europepmc/webservices/rest</td><td>Override for dev/proxy</td></tr>
  <tr><td><code>AOPWIKI_DUMP_PATH</code></td><td>data/aop-wiki-snapshot.xml</td><td>Local AOP-Wiki snapshot path</td></tr>
  <tr><td><code>DB_PATH</code></td><td>data/assessments.duckdb</td><td>PonderDB file path (deprecated alias of <code>ASSESSMENTS_DB_PATH</code>)</td></tr>
  <tr><td><code>ASSESSMENTS_DB_PATH</code></td><td>(DB_PATH)</td><td>Main (assessments) file; wins over <code>DB_PATH</code></td></tr>
  <tr><td><code>STATEMENTS_DB_PATH</code>, <code>USERS_DB_PATH</code></td><td>derived from the main file's name</td><td>Sibling files, used unless <code>PONDER_SPLIT_DB=0</code></td></tr>
  <tr><td><code>PONDER_SPLIT_DB</code></td><td>on</td><td>Three attached database files by default. 0 = single-file escape hatch for one release (a legacy single file is migrated first with 0, then split on the next start without it; once split, 0 is refused)</td></tr>
</table>

<h3>Retrieval caps (Settings panel / saved settings)</h3>
<table>
  <tr><th>Key</th><th>Default</th><th>Description</th></tr>
  <tr><td><code>MAX_ARTICLES</code></td><td>150</td><td>Max articles retrieved from EPMC per search</td></tr>
  <tr><td><code>MAX_FULL_TEXT</code></td><td>60</td><td>Max full texts fetched per run</td></tr>
  <tr><td><code>MAX_STMTS_PER_KEY</code></td><td>30</td><td>Supporting statement cap per rated axis</td></tr>
  <tr><td><code>MAX_ITER</code></td><td>60</td><td>Max iterations of the grounding loop</td></tr>
  <tr><td><code>FILTER_EXPERIMENTAL_ONLY</code></td><td>false</td><td>Append in vitro/in vivo/in silico clause to query</td></tr>
</table>

<h3>Article-type filter (per-request)</h3>
<p>The KER entry panel has checkboxes for Europe PMC <code>PUB_TYPE</code> values
(<code>Journal Article</code>, <code>Review</code>, <code>Preprint</code>, <code>Book Chapter</code>).
Selected types are injected as <code>AND (PUB_TYPE:"Journal Article" OR PUB_TYPE:"Review")</code>.
If nothing is checked, no article-type filter is applied (all types retrieved).</p>
<h3>Publication date window (per-request)</h3>
<p>Default: 15 years. User-configurable per evaluation in the KER entry panel (blank = no limit).
Biological plausibility always retrieves without a date limit regardless of user setting (Handbook §3G-i).</p>

<h3>Programmatic API (Python CLI)</h3>
<pre>from backend.agent.orchestrator import run_ker_assessment
record = run_ker_assessment(
    "123",
    max_articles=20,
    topics_selected=["biological_plausibility", "empirical_support"],
    article_types=["research-article"],
)</pre>

<!-- ═══════════════════════════════════════════════════════════════════════ -->
<h2 id="report">13. Report output &amp; schema</h2>

<h3>Markdown report (<code>/evaluation/{{id}}/report</code>)</h3>
<p>Sections in KER-page order: OECD WoE summary table → roll-up rationale → KER structure →
KER-page topics (AOPs, applicability, description, evidence strategy, rated axes, modulating
factors, QU, DOA) → references (APA-7, PubMed links) → PRISMA-style counts → expert actions →
methodology note.</p>

<h3>HTML report (<code>/evaluation/{{id}}/report.html</code>)</h3>
<p>Self-contained; suitable for browser Print → Save as PDF. Adds: KER header with KE hyperlinks,
WoE pill, PRISMA count cards, interactive reference links, expert-actions block, methodology footer.</p>

<h3>XSD-valid XML (<code>/evaluation/{{id}}/xml</code>)</h3>
<p>AOP-Wiki XSD-compliant export. Data that the constrained XSD cannot express (NCBI taxonomy IDs,
per-topic tables, reference links) is preserved in the <code>vendor-specific</code> extension
element.</p>

<table>
  <tr><th>XSD element</th><th>Source in Ponder</th></tr>
  <tr><td><code>weight-of-evidence/value</code></td><td><code>overall_ker_woe</code></td></tr>
  <tr><td><code>weight-of-evidence/biological-plausibility</code></td><td><code>biological_plausibility.narrative</code></td></tr>
  <tr><td><code>weight-of-evidence/emperical-support-linkage</code></td><td><code>empirical_support.narrative</code> (XSD typo kept)</td></tr>
  <tr><td><code>weight-of-evidence/uncertainties-or-inconsistencies</code></td><td>Joined uncertainties (BP, empirical, QU)</td></tr>
  <tr><td><code>quantitative-understanding</code></td><td>QU topic narrative</td></tr>
  <tr><td><code>known-modulating-factors</code></td><td>Modulating factors topic</td></tr>
  <tr><td><code>applicability</code></td><td>Taxonomic + sex entries</td></tr>
  <tr><td><code>vendor-specific[@name="aop-causality-assessor"]</code></td><td>Full per-topic results + grounded-statement superset</td></tr>
</table>

<!-- ═══════════════════════════════════════════════════════════════════════ -->
<h2 id="limits">14. Known limitations &amp; future work</h2>

<h3>Evidence base limitations</h3>
<ul>
  <li><strong>OA-only.</strong> Paywalled, grey-literature, and non-indexed sources are excluded.
  This is particularly impactful for new or niche KERs where the OA evidence is thin.</li>
  <li><strong>15-year window (default).</strong> Older foundational evidence is excluded for most
  topics (biological plausibility relaxes this).</li>
  <li><strong>Cap-bounded.</strong> MAX_FULL_TEXT 60 and MAX_ARTICLES 150 are configurable but
  create a hard ceiling on the evidence set size.</li>
  <li><strong>Grounding rate.</strong> Not all indexed papers yield grounded statements. Papers
  whose paragraphs score below retrieved passages in hybrid ranking are never retrieved by the
  grounding loop. This is expected but means some relevant evidence may not be captured.</li>
</ul>

<h3>LLM limitations</h3>
<ul>
  <li><strong>Non-determinism.</strong> Ponder does not and cannot run at temperature&nbsp;0 —
  the parameter is rejected by the models it uses (see the provider section above), so nothing in
  the pipeline is sampled deterministically. Run-to-run variation over a fixed evidence set is
  expected. Measured over 20 runs (4 relationships x 5 replicates): the set of papers read was identical in every replicate (Jaccard 1.00), 73% of statements recurred from the same passage cut at slightly different boundaries, 30% recurred with a byte-identical quote, and 9 of 16 rating calls were unanimous across five replicates.</li>
  <li><strong>Hallucination risk mitigated but not zero.</strong> The no-quote-without-span
  invariant prevents hallucinated citations, but the reasoning step (rating derivation, narrative
  prose) is not span-verified.</li>
  <li><strong>Context window limits.</strong> Very large evidence sets may exceed the model context
  window; the current implementation passes all admissible statements in one call.</li>
</ul>

<h3>Out of scope (by design)</h3>
<ul>
  <li>Essentiality (KE manipulation evidence) — AOP-level, not KER-level (Handbook §4B)</li>
  <li>AOP-level evaluation, AOP networks, shared-KE assembly</li>
  <li>Quantitative numeric aggregation of the ordinal scale (Collier 2003 warning)</li>
  <li>A registered PRISMA systematic-review protocol (pre-registered inclusion/exclusion criteria); the counts in §9 are record-keeping only</li>
</ul>

<h3>Roadmap (open items)</h3>
<ul>
  <li>Phase 0: Regression audit on 3–4 real KERs end-to-end</li>
  <li>Phase 3: Supporting/counter statement counts in Markdown/HTML reports</li>
  <li>Phase 4: Uncertainties &amp; Inconsistencies as standalone synthesis topic</li>
  <li>Phase 5: Confirmation gates between pipeline phases; in-place relax-and-rerun</li>
  <li>Phase 5: Live phase tracker driven by real backend events (not regex)</li>
  <li>Phase 6: Multi-KER runs, AOP-level evaluation</li>
  <li>Phase 7: Benchmark vs AOP-Wiki endorsed evaluations</li>
</ul>

<!-- ═══════════════════════════════════════════════════════════════════════ -->
<h2 id="faq">15. FAQ &amp; troubleshooting</h2>

<h4>Why is my KER showing Low Empirical Support even though I know there is evidence?</h4>
<p>The most likely causes: (1) The relevant papers are not OA full text in Europe PMC. (2) The
papers are in the index but their passages scored below other papers in the hybrid retrieval and
were never retrieved by the grounding loop. (3) The relevant studies do not co-measure both
upstream and downstream KE endpoints, making dose/temporal/incidence concordance "untestable."
Try raising MAX_FULL_TEXT, switching to research-article-only filter, or manually adding a
counter-evidence statement and re-assessing.</p>

<h4>Why don't I see any counter-evidence?</h4>
<p>Counter-evidence is actively searched but only surfaced if found in the retrieved OA literature.
Absence is documented in the uncertainties field. A rating is never withheld solely because none
was found.</p>

<h4>Why does AOPs Referencing show zero AOPs?</h4>
<p>This topic resolves via the live AOP-Wiki JSON feed. If the KER is not listed in any AOP on
AOP-Wiki, the result will be empty. If you believe this is wrong, check
<code>aopwiki.org/relationships/{{ker_id}}</code> directly to see if <code>aop_relationships</code>
is populated in the feed. Note also that AOP-Wiki JSON feeds can take time to update after KER
additions.</p>

<h4>Can I use Ponder for a regulatory submission?</h4>
<p>No. Ponder is a helper/triage tool. Human expert validation of individual evidence statements
is required before use in regulatory or scientific decision-making. See the methodology note on
every generated report.</p>

<h4>How do I cite Ponder?</h4>
<p>Until a preprint is available, cite the GitHub repository:
Ladeira, L. ({APP_VERSION}). {APP_NAME}: Causal relationship assessment helper for adverse outcome pathways.
<a href="{GITHUB_URL}" target="_blank">{GITHUB_URL}</a></p>

<h4>Why is the Build query step shown before Anthropic API usage appears?</h4>
<p>Query building is one Anthropic Claude call (mechanism extraction and boolean query come back
in the same JSON reply). It is not deterministic: the same KER can yield a different query on a
later run, which is why the query is stored on the record. Only when no API key is configured, or
the call fails or returns malformed JSON, does Ponder fall back to a plain title-concatenation
query. The "Build query" step icon tracks the LLM call completion, but the SSE log may show the
step starting before usage registers in the Anthropic console, because usage reporting lags.</p>

<h4>How do I interpret "Indexed but yielded no verifiable grounded statement"?</h4>
<p>This PRISMA exclusion phase means the paper's JATS XML was fetched and its paragraphs were
added to the passage index, but the Claude grounding loop never retrieved a passage from that
paper above the hybrid scoring threshold — or retrieved one but could not produce a quote that
passed all 4 tiers of span verification. This is normal: the hybrid index returns the globally
highest-scoring passages, not one per paper.</p>

<!-- ═══════════════════════════════════════════════════════════════════════ -->
<h2 id="refs">References</h2>
<ul>
  <li>OECD (2018+). <em>Users' Handbook supplement to the Guidance Document for developing and
  assessing Adverse Outcome Pathways.</em> OECD Series on Testing and Assessment.
  <a href="https://www.oecd.org/en/publications/users-handbook-supplement-to-the-guidance-document-for-developing-and-assessing-adverse-outcome-pathways_5jlv1m9d1g32-en.htm" target="_blank" rel="noopener">OECD ↗</a></li>
  <li>Becker, R.A. et al. (2015). Increasing scientific confidence in adverse outcome pathways:
  Application of tailored Bradford-Hill considerations for evaluating weight of evidence.
  <em>Regulatory Toxicology and Pharmacology</em>, 72(3), 514–537.
  <a href="https://doi.org/10.1016/j.yrtph.2015.04.004" target="_blank" rel="noopener">https://doi.org/10.1016/j.yrtph.2015.04.004 ↗</a></li>
  <li>Collier, A.C. (2003). The role of structured expert judgment in integrated risk assessment.
  <em>Human and Ecological Risk Assessment</em>, 9(4), 971–987.
  <a href="https://doi.org/10.1080/713610016" target="_blank" rel="noopener">https://doi.org/10.1080/713610016 ↗</a></li>
  <li>Phillips, C.V. &amp; Goodman, K.J. (2004). The missed lessons of Sir Austin Bradford Hill.
  <em>Epidemiologic Perspectives &amp; Innovations</em>, 1(1), 3.
  <a href="https://doi.org/10.1186/1742-5573-1-3" target="_blank" rel="noopener">https://doi.org/10.1186/1742-5573-1-3 ↗</a></li>
  <li>Hill, A.B. (1965). The environment and disease: association or causation?
  <em>Proceedings of the Royal Society of Medicine</em>, 58(5), 295–300.
  <a href="https://doi.org/10.1177/003591576505800503" target="_blank" rel="noopener">https://doi.org/10.1177/003591576505800503 ↗</a></li>
  <li>Svingen, T. et al. (2021). Challenges and opportunities in adverse outcome pathway development.
  <em>Toxicological Sciences</em>, 181(2), 175–188.
  <a href="https://doi.org/10.1093/toxsci/kfab024" target="_blank" rel="noopener">https://doi.org/10.1093/toxsci/kfab024 ↗</a></li>
  <li>AOP-Wiki. <a href="https://aopwiki.org" target="_blank" rel="noopener">https://aopwiki.org ↗</a></li>
  <li>Europe PMC REST API documentation.
  <a href="https://europepmc.org/RestfulWebService" target="_blank" rel="noopener">https://europepmc.org/RestfulWebService ↗</a></li>
</ul>

<!-- How to Cite -->
<h2 id="cite">How to Cite</h2>
<div style="border:1px solid #e2e8f0;border-radius:8px;padding:1.2rem;background:#f8fafc;margin-bottom:1.5rem">
  <div style="display:inline-block;background:#fef3c7;color:#92400e;border-radius:4px;
              padding:0.2rem 0.6rem;font-size:12px;font-weight:600;margin-bottom:0.8rem">
    🚧 Under construction — citation details will be updated upon publication.
  </div>
  <p><strong>How to Cite Ponder</strong></p>
  <p>When referencing assessments produced with Ponder, please cite:<br>
  <em>Ladeira, L. et al. Ponder: An AI-assisted evidence assessment tool for
  Adverse Outcome Pathway Key Event Relationships. [Journal, year, DOI — to be
  updated upon publication.]</em></p>
  <p>Assessments should also cite the AOP-Wiki KER being evaluated and the primary
  literature sources identified during the assessment.</p>
</div>

<p style="font-size:12px;color:#94a3b8;margin-top:3rem;border-top:1px solid #e2e8f0;padding-top:1rem">
Generated by {APP_NAME} v{APP_VERSION} ·
<a href="{GITHUB_URL}" target="_blank" style="color:#94a3b8">{GITHUB_URL}</a> ·
Contact: <a href="mailto:{CONTACT_EMAIL}" style="color:#94a3b8">{CONTACT_EMAIL}</a>
</p>

</div></body></html>"""


def _esc(s: str) -> str:
    """HTML-escape a string."""
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def _doi_links(text: str) -> str:
    """Wrap bare DOI URLs in anchor tags."""
    import re as _re
    return _re.sub(
        r'(?<!["\'])(https://doi\.org/[^\s<>"\']+)',
        r'<a href="\1" target="_blank">\1</a>',
        text or "",
    )


def _woe_pill(woe: str) -> str:
    woe_colors = {"High": ("#15803d", "#dcfce7"), "Moderate": ("#92400e", "#fef9c3"),
                  "Low": ("#991b1b", "#fee2e2"), "Not Specified": ("#475569", "#e2e8f0")}
    color, bg = woe_colors.get(woe, ("#475569", "#e2e8f0"))
    return (f'<span style="display:inline-block;padding:4px 14px;border-radius:20px;'
            f'font-weight:700;font-size:13px;background:{bg};color:{color}">'
            f'{_esc(woe)}</span>')


def _rating_pill(rating: str) -> str:
    woe_colors = {"High": ("#15803d", "#dcfce7"), "Moderate": ("#92400e", "#fef9c3"),
                  "Low": ("#991b1b", "#fee2e2"), "Not Specified": ("#475569", "#e2e8f0")}
    color, bg = woe_colors.get(rating, ("#475569", "#e2e8f0"))
    return (f'<span style="padding:2px 10px;border-radius:12px;font-size:12px;'
            f'font-weight:600;background:{bg};color:{color}">{_esc(rating)}</span>')


_HTML_TOPIC_ORDER = [(k, TOPIC_LABELS[k]) for k in KER_PAGE_ORDER]
_HTML_NO_EVIDENCE = ('<p style="color:#94a3b8;font-style:italic;margin:6px 0">'
                     'No evidence found in the retrieved Open Access literature.</p>')


def _refs_html(refs) -> str:
    from backend.retrieval.links import paper_url
    parts = []
    for r in refs or []:
        if not isinstance(r, dict):
            continue
        label = _esc(r.get("label") or r.get("pmcid") or "ref")
        url = r.get("url") or paper_url(pmcid=r.get("pmcid"), pmid=r.get("pmid"), doi=r.get("doi"))
        parts.append(f'<a href="{_esc(url)}" target="_blank">{label}</a>' if url else label)
    return "; ".join(parts) or "—"


def _topics_html(record) -> str:
    tr = record.topic_results or {}
    if not tr:
        return ""
    blocks = []
    for key, label in _HTML_TOPIC_ORDER:
        t = tr.get(key)
        if t is None:
            continue
        body = ""
        if t.narrative:
            body += f'<p style="font-size:14px;color:#334155;line-height:1.7;white-space:pre-wrap">{_doi_links(_esc(t.narrative))}</p>'
        # empirical by-species concordance table
        _extra = t.extra or {}
        by_species = _extra.get("by_group") or _extra.get("by_species")
        from backend.assessment.domain_scope import group_label
        if by_species:
            srows = "".join(
                f'<tr><td style="padding:6px 10px;border-bottom:1px solid #f1f5f9">{_esc(group_label(s))}</td>'
                f'<td style="padding:6px 10px;border-bottom:1px solid #f1f5f9">{_esc(s.get("dose",""))}</td>'
                f'<td style="padding:6px 10px;border-bottom:1px solid #f1f5f9">{_esc(s.get("temporal",""))}</td>'
                f'<td style="padding:6px 10px;border-bottom:1px solid #f1f5f9">{_esc(s.get("incidence",""))}</td>'
                f'<td style="padding:6px 10px;border-bottom:1px solid #f1f5f9;font-size:12px">{_esc(s.get("note",""))}</td></tr>'
                for s in by_species
            )
            body += ('<table style="border-collapse:collapse;width:100%;font-size:13px;margin:6px 0">'
                     '<thead><tr style="background:#f1f5f9"><th style="padding:6px 10px;text-align:left">Group</th>'
                     '<th style="padding:6px 10px;text-align:left">Dose</th>'
                     '<th style="padding:6px 10px;text-align:left">Temporal</th>'
                     '<th style="padding:6px 10px;text-align:left">Incidence</th>'
                     '<th style="padding:6px 10px;text-align:left">Note</th></tr></thead>'
                     f'<tbody>{srows}</tbody></table>')
        if key == "aops_referencing":
            if t.no_evidence or not t.table_rows:
                body += _HTML_NO_EVIDENCE
            else:
                # Structural columns only — NO causality ratings (Weight-of-Evidence, QU)
                rows = "".join(
                    f'<tr><td style="padding:6px 10px;border-bottom:1px solid #f1f5f9">'
                    f'<a href="{_esc(r.get("url") or _source_links.aop_url(r.get("aop_id","")))}" target="_blank">AOP {_esc(str(r.get("aop_id","")))}</a></td>'
                    f'<td style="padding:6px 10px;border-bottom:1px solid #f1f5f9">{_esc(r.get("title","") or "—")}</td>'
                    f'<td style="padding:6px 10px;border-bottom:1px solid #f1f5f9">{_esc(r.get("adjacency","—") or "—")}</td>'
                    f'<td style="padding:6px 10px;border-bottom:1px solid #f1f5f9">{_esc(r.get("wiki_license") or r.get("author_status","—") or "—")}</td>'
                    f'<td style="padding:6px 10px;border-bottom:1px solid #f1f5f9">{_esc(r.get("oecd_status","—") or "—")}</td></tr>'
                    for r in t.table_rows
                )
                body += ('<table style="border-collapse:collapse;width:100%;font-size:13px;margin:6px 0">'
                         '<thead><tr style="background:#f1f5f9"><th style="padding:6px 10px;text-align:left">AOP</th>'
                         '<th style="padding:6px 10px;text-align:left">Title</th>'
                         '<th style="padding:6px 10px;text-align:left">Adjacency</th>'
                         '<th style="padding:6px 10px;text-align:left">Licence</th>'
                         '<th style="padding:6px 10px;text-align:left">OECD status of the AOP-Wiki version</th></tr></thead>'
                         f'<tbody>{rows}</tbody></table>')
        elif key in ("taxonomic_applicability", "sex_applicability", "life_stage_applicability"):
            if t.no_evidence or not t.table_rows:
                body += _HTML_NO_EVIDENCE
            elif key == "taxonomic_applicability":
                def _ncbi_cell(r):
                    tid = str(r.get("ncbi_id") or "").strip()
                    url = r.get("ncbi_url")
                    if tid and url:
                        return f'<a href="{_esc(url)}" target="_blank" rel="noreferrer">{_esc(tid)}</a>'
                    return _esc(tid or "—")
                rows = "".join(
                    f'<tr><td style="padding:6px 10px;border-bottom:1px solid #f1f5f9">{_esc(r.get("term",""))}</td>'
                    f'<td style="padding:6px 10px;border-bottom:1px solid #f1f5f9">{_ncbi_cell(r)}</td>'
                    f'<td style="padding:6px 10px;border-bottom:1px solid #f1f5f9">{_rating_pill(r.get("evidence","Not Specified"))}</td>'
                    f'<td style="padding:6px 10px;border-bottom:1px solid #f1f5f9;font-size:12px">{_refs_html(r.get("references"))}</td></tr>'
                    for r in t.table_rows
                )
                body += ('<table style="border-collapse:collapse;width:100%;font-size:13px;margin:6px 0">'
                         '<thead><tr style="background:#f1f5f9"><th style="padding:6px 10px;text-align:left">Term</th>'
                         '<th style="padding:6px 10px;text-align:left">NCBI ID</th>'
                         '<th style="padding:6px 10px;text-align:left">Evidence</th>'
                         '<th style="padding:6px 10px;text-align:left">References</th></tr></thead>'
                         f'<tbody>{rows}</tbody></table>')
            else:
                rows = "".join(
                    f'<tr><td style="padding:6px 10px;border-bottom:1px solid #f1f5f9">{_esc(r.get("term",""))}</td>'
                    f'<td style="padding:6px 10px;border-bottom:1px solid #f1f5f9">{_rating_pill(r.get("evidence","Not Specified"))}</td>'
                    f'<td style="padding:6px 10px;border-bottom:1px solid #f1f5f9;font-size:12px">{_refs_html(r.get("references"))}</td></tr>'
                    for r in t.table_rows
                )
                body += ('<table style="border-collapse:collapse;width:100%;font-size:13px;margin:6px 0">'
                         '<thead><tr style="background:#f1f5f9"><th style="padding:6px 10px;text-align:left">Term</th>'
                         '<th style="padding:6px 10px;text-align:left">Evidence</th>'
                         '<th style="padding:6px 10px;text-align:left">References</th></tr></thead>'
                         f'<tbody>{rows}</tbody></table>')
        elif key == "modulating_factors":
            if t.no_evidence or not t.table_rows:
                body += _HTML_NO_EVIDENCE
            else:
                rows = "".join(
                    f'<tr><td style="padding:6px 10px;border-bottom:1px solid #f1f5f9">{_esc(r.get("factor",""))}</td>'
                    f'<td style="padding:6px 10px;border-bottom:1px solid #f1f5f9">{_esc(r.get("details",""))}</td>'
                    f'<td style="padding:6px 10px;border-bottom:1px solid #f1f5f9">{_esc(r.get("effect_on_ker",""))}</td>'
                    f'<td style="padding:6px 10px;border-bottom:1px solid #f1f5f9;font-size:12px">{_refs_html(r.get("references"))}</td></tr>'
                    for r in t.table_rows
                )
                body += ('<table style="border-collapse:collapse;width:100%;font-size:13px;margin:6px 0">'
                         '<thead><tr style="background:#f1f5f9"><th style="padding:6px 10px;text-align:left">Factor</th>'
                         '<th style="padding:6px 10px;text-align:left">Details</th>'
                         '<th style="padding:6px 10px;text-align:left">Effect on KER</th>'
                         '<th style="padding:6px 10px;text-align:left">References</th></tr></thead>'
                         f'<tbody>{rows}</tbody></table>')
        if t.methods:
            body += f'<p style="font-size:12px;color:#64748b;margin:6px 0"><strong>Methods:</strong> {_esc(t.methods)}</p>'
        if t.uncertainties:
            body += f'<p style="font-size:12px;color:#7c3aed;margin:6px 0"><strong>Uncertainties:</strong> {_esc(t.uncertainties)}</p>'
        pill = _rating_pill(t.rating.value) if t.rating is not None else ""
        blocks.append(
            f'<div class="topic-section" style="background:white;border:1px solid #e2e8f0;border-radius:12px;padding:1.2rem 1.5rem;margin-bottom:1rem">'
            f'<h3 style="margin:0 0 .5rem;font-size:14px;font-weight:800;color:#0f172a;display:flex;align-items:center;gap:10px">'
            f'<span>{_esc(label)}</span>{pill}</h3>{body}</div>'
        )
    if not blocks:
        return ""
    return (
        '<div style="margin-bottom:2.5rem"><h2 style="margin:0 0 1rem;font-size:1rem;font-weight:800;'
        'color:#0f172a;text-transform:uppercase;letter-spacing:.05em">KER-Page Topics</h2>'
        + "".join(blocks) + "</div>"
    )


def _build_html_report(record) -> str:
    import re as _re
    ker = record.ker_structure
    ker_label  = ker.aop_wiki_id or record.ker_id
    up_label   = record.upstream_ke.aop_wiki_id or record.upstream_ke.id
    dn_label   = record.downstream_ke.aop_wiki_id or record.downstream_ke.id
    woe        = record.tailored_bh.overall_ker_woe.value if record.tailored_bh else "Not Specified"
    generated  = record.created_at.strftime("%Y-%m-%d %H:%M UTC")
    stale_banner = (
        '<div style="background:#7c2d12;color:#fed7aa;padding:8px 16px;border-radius:8px;'
        'font-size:13px;margin-bottom:1rem">⚠ Ratings may not reflect recent evidence '
        'changes — re-assess before relying on this verdict.</div>'
        if record.ratings_stale else ""
    )

    # ── summary cards ──────────────────────────────────────────────────────────
    tbh = record.tailored_bh
    def _card(label, cr):
        nar = _doi_links(_esc(cr.narrative)) if cr else ""
        unc = _doi_links(_esc(cr.uncertainties)) if cr else ""
        r   = cr.rating.value if cr else "Not Specified"
        ec  = (str(cr.n_distinct_sources) if cr and cr.n_distinct_sources is not None else "not recorded")
        return f"""
        <div style="background:#1e293b;border-radius:10px;padding:1.2rem 1.5rem;margin-bottom:1rem">
          <div style="display:flex;align-items:center;gap:12px;margin-bottom:10px;flex-wrap:wrap">
            <span style="font-weight:700;color:#e2e8f0;font-size:15px">{label}</span>
            {_rating_pill(r)}
            <span style="font-size:12px;color:#64748b">evidence confidence: {_esc(ec)}</span>
          </div>
          <p style="color:#cbd5e1;font-size:14px;line-height:1.75;margin:0 0 10px">{nar or '<em style="color:#475569">No admissible supporting evidence.</em>'}</p>
          {"" if not unc else f'<div style="border-top:1px solid #334155;padding-top:8px;margin-top:8px"><span style="font-size:12px;color:#64748b;font-weight:600">Uncertainties:</span> <span style="font-size:13px;color:#94a3b8">{unc}</span></div>'}
        </div>"""

    tbh_cards = ""
    # When per-topic results exist, the rated axes are rendered inline in KER-page
    # order below; render the narrative cards only on the legacy path to avoid duplication.
    if tbh and not record.topic_results:
        _qu = tbh.quantitative_understanding or tbh.essentiality  # legacy fallback
        _qu_label = "Quantitative Understanding" if tbh.quantitative_understanding else "Essentiality (legacy)"
        tbh_cards = (
            _card("Biological Plausibility", tbh.biological_plausibility) +
            _card("Empirical Support", tbh.empirical_support) +
            (_card(_qu_label, _qu) if _qu else "")
        )
    elif tbh and record.topic_results:
        tbh_cards = ('<p style="color:#94a3b8;font-style:italic;margin:0">'
                     'Per-topic detail (rating, narrative, methods, uncertainties) is shown '
                     'in the KER-Page Topics section below, in KER-page order.</p>')

    # ── references — only sources cited in grounded statements ───────────────
    from backend.retrieval.links import paper_url
    meta_by_pmcid = {m["pmcid"]: m for m in (record.articles_metadata or [])}
    ordered = list(dict.fromkeys(s.span.pmcid for s in record.statements if s.span))

    def _pubmed_link(m, pmcid):
        url = paper_url(pmcid=pmcid, pmid=(m or {}).get("pmid"), doi=(m or {}).get("doi"))
        return f' <a href="{_esc(url)}" target="_blank" style="color:#3b82f6">[link]</a>' if url else ""

    refs_html = ""
    for i, pmcid in enumerate(ordered, 1):
        m = meta_by_pmcid.get(pmcid)
        lic = _esc(f" [{for_source_paper(pmcid, record.articles_metadata).label}]")
        if m and m.get("apa7"):
            apa_raw = m["apa7"]
            # make DOI clickable
            apa_html = _re.sub(
                r'(https://doi\.org/[^\s]+)',
                r'<a href="\1" target="_blank" style="color:#3b82f6">\1</a>',
                _esc(apa_raw),
            )
            refs_html += f'<li style="margin-bottom:8px;font-size:13px;color:#475569;line-height:1.6">{apa_html}{_pubmed_link(m, pmcid)}{lic}</li>\n'
        elif m:
            auth = "; ".join((m.get("authors") or [])[:3])
            refs_html += f'<li style="margin-bottom:8px;font-size:13px;color:#475569">{_esc(auth)} ({m.get("year","n.d.")}). {_esc(m.get("title",""))}. <em>{_esc(m.get("journal",""))}</em>.{_pubmed_link(m, pmcid)}{lic}</li>\n'
        else:
            refs_html += f'<li style="margin-bottom:8px;font-size:13px;color:#475569">{_esc(pmcid)}{lic}</li>\n'

    # ── PRISMA counts (read from record.prisma_counts — single source of truth) ──
    pc = record.prisma_counts or {}
    n_identified = pc.get("identified", len(record.articles_metadata or []))
    n_searched   = pc.get("after_date_oa_filter", len(record.articles_metadata or []))
    n_fulltext   = pc.get("fulltext_retrieved", len(record.pmcids_retrieved))
    n_statements = pc.get("total_statements", len(record.statements))
    n_cited      = pc.get("with_statement", len(ordered))

    # ── Filters applied (full transparency) ──────────────────────────────────
    _dw = getattr(record, "date_window_years", 15)
    _date_desc = f"last {_dw} years" if _dw else "no date limit"
    _atypes = getattr(record, "article_types", None)
    _type_desc = (", ".join(_atypes) + " (reviews excluded unless selected)") if _atypes else "all types"
    _terms = "; ".join(record.search_terms_used[:3]) if record.search_terms_used else "—"
    search_terms_html = (
        '<div style="border:1px solid #e2e8f0;border-radius:8px;padding:12px 16px;margin-top:6px;background:#f8fafc">'
        '<div style="font-size:12px;font-weight:700;color:#334155;margin-bottom:6px">Filters applied to this search</div>'
        '<ul style="font-size:12px;color:#475569;line-height:1.7;margin:0;padding-left:18px">'
        '<li><strong>Source:</strong> Europe PMC Open Access subset — OA full text only</li>'
        f'<li><strong>Publication date:</strong> {_esc(_date_desc)} (biological plausibility is always searched without a date limit, since canonical mechanistic work is often older)</li>'
        f'<li><strong>Publication type:</strong> {_esc(_type_desc)} (EPMC PUB_TYPE)</li>'
        f'<li><strong>Search terms:</strong> <code style="background:#f1f5f9;padding:1px 5px;border-radius:3px">{_esc(_terms)}</code></li>'
        '</ul></div>'
    )

    rollup = ""
    if tbh and tbh.rollup_rationale:
        rollup = f'<pre style="background:#0f172a;color:#94a3b8;padding:12px 16px;border-radius:8px;font-size:12px;overflow-x:auto;line-height:1.6;margin-top:10px">{_esc(tbh.rollup_rationale)}</pre>'

    # ── Expert actions (overrides + rejected statements) ───────────────────────
    active_overrides = [o for o in record.rating_overrides if not o.released]
    rejected_stmts = [s for s in record.statements if s.status == StatementStatus.REJECTED]
    # ── prompts behind the assessment (methods) ───────────────────────────────
    try:
        from backend.assessment.prompt_registry import prompts_for_record
        _prompts = prompts_for_record(record)
    except Exception:   # noqa: BLE001 — the report must render without the registry
        _prompts = []
    prompts_html = ""
    if _prompts:
        _rows = "".join(
            '<tr>'
            f'<td style="padding:5px 8px;border-bottom:1px solid #e2e8f0;white-space:nowrap">{_esc(p_["phase"])}</td>'
            f'<td style="padding:5px 8px;border-bottom:1px solid #e2e8f0">{_esc(p_["title"])}</td>'
            f'<td style="padding:5px 8px;border-bottom:1px solid #e2e8f0">{_esc(p_["purpose"])}</td>'
            f'<td style="padding:5px 8px;border-bottom:1px solid #e2e8f0;white-space:nowrap">'
            f'{"editable" if p_["editable"] else "locked rubric"}</td>'
            '</tr>'
            for p_ in _prompts
        )
        prompts_html = (
            '<div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;'
            'padding:1rem 1.5rem;font-size:12.5px;color:#475569;line-height:1.65;margin-bottom:3rem">'
            '<strong style="color:#334155">Prompts used in this assessment.</strong> '
            'Each model call in the run is built by one of the prompts below. The phase states when '
            'in the run it fires and what it is permitted to do, so a reader can tell which '
            'instructions produced which part of the assessment. A prompt marked as carrying a '
            'locked rubric reproduces its rating descriptors verbatim and cannot be edited from the '
            'interface.'
            '<table style="border-collapse:collapse;width:100%;margin-top:10px;font-size:12px">'
            '<thead><tr>'
            '<th style="text-align:left;padding:5px 8px;background:#f1f5f9">Phase</th>'
            '<th style="text-align:left;padding:5px 8px;background:#f1f5f9">Prompt</th>'
            '<th style="text-align:left;padding:5px 8px;background:#f1f5f9">What it asks for</th>'
            '<th style="text-align:left;padding:5px 8px;background:#f1f5f9">Rubric</th>'
            '</tr></thead><tbody>' + _rows + '</tbody></table></div>'
        )

    expert_actions_html = ""
    if active_overrides or rejected_stmts:
        rows = ""
        for o in active_overrides:
            ref = f' · Ref: {_esc(o.apa7)}' if o.apa7 else (
                f' · DOI: {_esc(o.doi)}' if o.doi else (f' · PMID: {_esc(o.pmid)}' if o.pmid else "")
            )
            rows += (
                f'<li style="margin-bottom:8px;font-size:13px;color:#475569;line-height:1.6">'
                f'<strong>Override</strong> — {_esc(o.consideration_key)}: rated '
                f'{_rating_pill(o.rating.value)} by a reviewer '
                f'({o.timestamp:%Y-%m-%d}). Rationale: {_esc(o.rationale)}{ref}</li>'
            )
        for s in rejected_stmts:
            pmcid = s.span.pmcid if s.span else "?"
            rows += (
                f'<li style="margin-bottom:8px;font-size:13px;color:#475569;line-height:1.6">'
                f'<strong>Rejected statement</strong> — {_esc(s.claim[:240])} '
                f'<span style="color:#94a3b8">[{_esc(pmcid)}]</span></li>'
            )
        expert_actions_html = f"""
  <div style="margin-bottom:2.5rem">
    <h2 style="margin:0 0 1rem;font-size:1rem;font-weight:800;color:#0f172a;text-transform:uppercase;letter-spacing:.05em">Expert Actions</h2>
    <div style="background:white;border:1px solid #e2e8f0;border-radius:12px;padding:1.5rem">
      <ul style="padding-left:1.4rem;margin:0">{rows}</ul>
    </div>
  </div>"""

    title_str = f"KER {ker_label} v{record.version} — AOP Causality Assessment"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_esc(title_str)}</title>
<style>
  @media print {{
    @page {{ margin: 16mm 14mm; size: A4; }}
    .no-print {{ display: none !important; }}
    .print-header {{ display: block !important; }}
    html, body {{ background: white !important; }}
    body {{ font-family: Georgia, serif !important; font-size: 10.5pt !important; }}
    .topic-section, .card, table, tr, li, pre {{ break-inside: avoid; }}
    h1, h2, h3 {{ break-after: avoid; }}
    * {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
  }}
  .print-header {{ display: none; position: running(header); font-size: 9pt; color: #64748b; }}
  *, *::before, *::after {{ box-sizing: border-box; }}
  html {{ scroll-behavior: smooth; }}
  html, body {{ overflow-x: hidden; max-width: 100%; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", system-ui, sans-serif;
         margin: 0; background: #f8fafc; color: #1e293b; font-size: 15px; line-height: 1.6; }}
  img, table {{ max-width: 100%; }}
  table {{ border-collapse: collapse; }}
  th, td {{ overflow-wrap: anywhere; word-break: break-word; }}
  p, li {{ overflow-wrap: break-word; }}
  pre {{ white-space: pre-wrap !important; overflow-wrap: anywhere; overflow-x: hidden !important; }}
  a {{ color: #3b82f6; text-decoration: none; word-break: break-word; }}
  a:hover {{ text-decoration: underline; }}
  code {{ background: #f1f5f9; padding: 1px 5px; border-radius: 4px; font-family: ui-monospace, monospace; font-size: 0.85em; }}
</style>
</head>
<body>

<!-- ── HEADER ── -->
<div style="background:#0f172a;color:white;padding:0">
  <div style="max-width:960px;margin:0 auto;padding:1.5rem 2rem;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px">
    <div>
      <div style="font-size:11px;text-transform:uppercase;letter-spacing:.08em;color:#64748b;margin-bottom:4px">AOP Causality Assessment Report</div>
      <div style="font-size:1.25rem;font-weight:800;letter-spacing:-.01em">KER {_esc(ker_label)}</div>
      <div style="font-size:13px;color:#94a3b8;margin-top:4px">
        <a href="{_esc(event_url(record.upstream_ke.aop_wiki_id, record.upstream_ke.id))}" target="_blank" style="color:#3b82f6;text-decoration:none">KE {_esc(up_label)}: {_esc(record.upstream_ke.title)}</a>
        &nbsp;→&nbsp;
        <a href="{_esc(event_url(record.downstream_ke.aop_wiki_id, record.downstream_ke.id))}" target="_blank" style="color:#3b82f6;text-decoration:none">KE {_esc(dn_label)}: {_esc(record.downstream_ke.title)}</a>
      </div>
    </div>
    <div style="display:flex;flex-direction:column;align-items:flex-end;gap:8px">
      {_woe_pill(woe)}
      <button class="no-print" onclick="window.print()"
        style="padding:7px 16px;background:#334155;color:white;border:none;border-radius:6px;cursor:pointer;font-size:13px">
        ⬇ Save as PDF
      </button>
    </div>
  </div>
  <!-- meta row -->
  <div style="background:#111827;border-top:1px solid #1e293b">
    <div style="max-width:960px;margin:0 auto;padding:.6rem 2rem;display:flex;gap:2rem;flex-wrap:wrap">
      <span style="font-size:12px;color:#64748b">v{record.version}</span>
      <span style="font-size:12px;color:#64748b">{_esc(label_text(record.source_ref or record.ker_structure, field="This record"))}</span>
      <span style="font-size:12px;color:#64748b">Generated: {generated}</span>
    </div>
  </div>
</div>

<!-- print-only header -->
<div class="print-header">KER {_esc(ker_label)} · {_esc(APP_VERSIONED)} · Generated {generated}</div>

<!-- ── MAIN ── -->
<div style="max-width:960px;margin:2rem auto;padding:0 1.5rem">

  <!-- DISCLAIMER -->
  <div style="border-left:4px solid #f59e0b;background:#fffbeb;border-radius:6px;padding:1rem 1.2rem;margin-bottom:1.5rem;font-size:13px;color:#78350f;line-height:1.7">
    <strong>Disclaimer.</strong> This assessment was generated automatically by {_esc(APP_NAME)}, an AI-assisted
    helper tool designed to support — not replace — expert scientific judgment. The content is derived from
    publicly available literature retrieved and interpreted by large language models and may contain errors,
    omissions, or misinterpretations. This document must not be submitted to the AOP-Wiki or any regulatory
    body as a validated KER assessment, and must not be treated as authoritative scientific evidence, without
    thorough critical review and endorsement by a qualified expert in the relevant field.
    <em>{_esc(APP_NAME)} is a research aid only.</em>
  </div>

  {stale_banner}

  <!-- PRISMA / literature counts -->
  <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px;margin-bottom:2rem">
    {''.join(f'<div style="background:white;border:1px solid #e2e8f0;border-radius:10px;padding:14px 16px;text-align:center"><div style="font-size:1.6rem;font-weight:800;color:#0f172a">{n}</div><div style="font-size:11px;color:#64748b;margin-top:2px">{lbl}</div></div>' for n, lbl in [(n_identified, "records identified"), (n_searched, "after OA + date filter"), (n_fulltext, "full texts fetched"), (n_statements, "grounded statements"), (n_cited, "sources cited")])}
  </div>

  {search_terms_html}

  <!-- OECD TAILORED BH -->
  <div style="margin-bottom:2.5rem">
    <div style="display:flex;align-items:center;gap:12px;margin-bottom:1rem">
      <h2 style="margin:0;font-size:1rem;font-weight:800;color:#0f172a;text-transform:uppercase;letter-spacing:.05em">OECD Tailored Bradford Hill Assessment</h2>
      {_woe_pill(woe)}
      <span style="font-size:11px;color:#64748b" title="A Ponder convenience integrating biological plausibility and empirical support (BP\u00d7empirical matrix) \u2014 not a Handbook element; the three axis calls are the headline.">KER confidence summary indicator</span>
    </div>

    <!-- summary table -->
    <div style="background:white;border:1px solid #e2e8f0;border-radius:10px;overflow:hidden;margin-bottom:1rem">
      <table style="border-collapse:collapse;width:100%;font-size:13px">
        <thead>
          <tr style="background:#0f172a;color:white">
            <th style="padding:10px 16px;text-align:left;font-weight:600">Consideration</th>
            <th style="padding:10px 16px;text-align:left;font-weight:600">Rating</th>
            <th style="padding:10px 16px;text-align:left;font-weight:600">Distinct sources</th>
          </tr>
        </thead>
        <tbody>
          {''.join(f'<tr style="border-bottom:1px solid #f1f5f9"><td style="padding:10px 16px;color:#1e293b;font-weight:600">{lbl}</td><td style="padding:10px 16px">{_rating_pill(cr.rating.value if cr else "Not Specified")}</td><td style="padding:10px 16px;color:#475569;font-size:13px">{(cr.n_distinct_sources if cr and cr.n_distinct_sources is not None else "not recorded")}</td></tr>' for lbl, cr in [("Biological Plausibility", tbh.biological_plausibility if tbh else None), ("Empirical Support", tbh.empirical_support if tbh else None), ("Quantitative Understanding" if (tbh and tbh.quantitative_understanding) else "Essentiality (legacy)", (tbh.quantitative_understanding or tbh.essentiality) if tbh else None)] if cr is not None or not tbh)}
        </tbody>
      </table>
    </div>

    {rollup}

    <!-- narrative cards -->
    <div style="background:#0f172a;border-radius:12px;padding:1.5rem;margin-top:1rem">
      {tbh_cards or '<p style="color:#475569;font-style:italic;margin:0">No assessment available — no admissible evidence.</p>'}
    </div>
  </div>

  {_topics_html(record)}

  <!-- REFERENCES -->
  <div style="margin-bottom:2.5rem">
    <h2 style="margin:0 0 1rem;font-size:1rem;font-weight:800;color:#0f172a;text-transform:uppercase;letter-spacing:.05em">References</h2>
    <div style="background:white;border:1px solid #e2e8f0;border-radius:12px;padding:1.5rem">
      {'<ol style="padding-left:1.4rem;margin:0">' + refs_html + '</ol>' if refs_html else '<p style="color:#94a3b8;font-style:italic;margin:0">No grounded statements were produced; no sources to cite.</p>'}
    </div>
  </div>

  {expert_actions_html}

  <!-- METHODOLOGY -->
  <div style="background:#f1f5f9;border-radius:10px;padding:1rem 1.5rem;font-size:13px;color:#475569;line-height:1.7;margin-bottom:3rem">
    <strong style="color:#334155">Methodology.</strong>
    This report was produced by the OECD Bradford Hill helper, an automated agentic system implementing the
    OECD Adverse Outcome Pathway framework (Becker et al. 2015). All claims are grounded in verbatim passages
    from Open Access literature (Europe PMC OA subset). AOP-Wiki was used as a structural source only; its
    causality ratings were not consulted. Ratings are qualitative (High / Moderate / Low / Not Specified) and
    are assigned by LLM reasoning over the grounded supporting and counter-evidence, using the Becker et al.
    (2015) Table 1 descriptors verbatim as the rubric — there is no numeric score, no weighting formula, and no
    aggregation rule (Becker defers MCDA to future work; Collier 2003 warns against quantitative aggregation of
    the ordinal scale). The rating itself is reasoned, never counted. Reported beside it, and setting it in no case: the distinct-source count and a characterisation of the evidence base (direct, indirect or mixed, per Annex 1 footnote 3) produced by a call separate from the rating call and carrying no grade of its own, and — on empirical support only — an advisory count anchor over studies showing a dependent change in both key events under a distinct stressor. Counter-evidence is actively searched and surfaced in each consideration's uncertainties
    (Phillips &amp; Goodman 2004), but a rating is NOT withheld solely because no counter-evidence was found. The
    overall WoE is BP-anchored over the three rated KER axes (biological plausibility, empirical support,
    quantitative understanding); essentiality is a consideration at the level of the adverse outcome
    pathway rather than of a single relationship. Ratings are stable in practice but not reproducible
    byte for byte, and the pipeline does not run at temperature 0 — that parameter is rejected by the
    models it uses. Measured over 20 runs (4 relationships x 5 replicates): the set of papers read was identical in every replicate (Jaccard 1.00), 73% of statements recurred from the same passage cut at slightly different boundaries, 30% recurred with a byte-identical quote, and 9 of 16 rating calls were unanimous across five replicates. Human expert validation of individual evidence
    statements is required before use in regulatory or scientific decision-making.
  </div>

  {prompts_html}

</div>

<!-- ── FOOTER ── -->
<div style="background:#0f172a;color:#64748b;font-size:12px;text-align:center;padding:1rem 2rem">
  Generated {generated} · {_esc(APP_VERSIONED)} · <a href="{_esc(GITHUB_URL)}" target="_blank" style="color:#64748b">GitHub ↗</a>
</div>

</body></html>"""


@app.get("/evaluation/{eval_id}/session-log")
async def get_session_log(eval_id: str):
    """Export a plain-text session log for the evaluation."""
    from backend.app_info import APP_NAME, APP_VERSIONED
    record = _store.get_evaluation(eval_id)
    if not record:
        raise HTTPException(404, "Evaluation not found")
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        f"{APP_NAME} — Session Log",
        f"Version:      {APP_VERSIONED}",
        f"Exported:     {now}",
        f"Evaluation:   {eval_id}",
        f"KER ID:       {record.ker_id}",
        f"KER:          {record.upstream_ke.title} → {record.downstream_ke.title}",
        "",
        "SETTINGS",
        f"  Date window:            {str(record.date_window_years) + ' years' if record.date_window_years else 'no limit'} (biological plausibility: no limit)",
        f"  Publication type:       {', '.join(record.article_types) + ' (reviews excluded unless selected)' if record.article_types else 'all types'}",
        f"  Source:                 Europe PMC Open Access (OA full text only)",
        "",
        "PRISMA COUNTS",
    ]
    pc = record.prisma_counts or {}
    for k, v in pc.items():
        lines.append(f"  {k}: {v}")
    lines += ["", "PROGRESS LOG"]
    for msg in (record.progress_log or []):
        lines.append(f"  {msg}")
    lines += ["", "SEARCH TERMS"]
    for t in (record.search_terms_used or []):
        lines.append(f"  {t}")
    lines += ["", "TOPIC QUERIES"]
    for k, q in (record.topic_queries or {}).items():
        lines.append(f"  [{k}] {q}")
    lines += ["", "RATINGS"]
    if record.tailored_bh:
        tbh = record.tailored_bh
        lines += [
            f"  Biological Plausibility:   {tbh.biological_plausibility.rating.value}",
            f"  Empirical Support:         {tbh.empirical_support.rating.value}",
        ]
        if tbh.quantitative_understanding:
            lines.append(f"  Quantitative Understanding: {tbh.quantitative_understanding.rating.value}")
        lines.append(f"  KER confidence summary indicator: {tbh.overall_ker_woe.value}")
    # The roll-call of papers that produced no evidence. It lives here rather
    # than in the Review-strategy panel: the panel answers "how complete is this
    # run", which is a number, and the paper-by-paper reason is what you consult
    # when that number prompts a question.
    comp = record.completeness
    lines += ["", "PAPERS THAT PRODUCED NO EVIDENCE"]
    if comp:
        lines.append(
            f"  Read {comp.indexed} of the {comp.target} full text(s) the cap allowed"
            + (f" (MAX_FULL_TEXT={comp.full_text_cap})" if comp.full_text_cap else "")
            + f", from {comp.queued} queued candidate(s)."
        )
        lines.append(
            f"  {comp.beyond_cap} never requested (cap met) \u00b7 "
            f"{comp.retrieval_failed} could not be retrieved \u00b7 "
            f"{comp.unread} unread within the cap."
        )
    _WHY = {
        "not_requested": "never requested \u2014 the cap was already met",
        "upstream_error": "upstream error from Europe PMC",
        "not_open_access": "no Open Access full text",
        "not_open_licence": "licence not on the full-text allow list, not downloaded",
        "licence_unknown": "licence could not be read, not downloaded",
        "rate_limited": "rate limited",
        "extraction_failed": "retrieved and indexed, but extraction failed",
    }
    for u in (record.unread_papers or []):
        why = _WHY.get(u.kind, u.kind.replace("_", " "))
        tries = f" after {u.attempts} attempt(s)" if u.attempts else ""
        lines.append(
            f"  {u.pmcid}  {why}{tries}"
            + (f"  ({u.year})" if u.year else "")
            + f"\n      {u.title or '(title unavailable)'}"
            + (f"\n      {u.journal}" if u.journal else "")
        )
    if not (record.unread_papers or []):
        lines.append("  None: every paper this run read produced at least one statement.")

    lines += ["", "STATEMENTS"]
    stmts = _store.get_statements(eval_id)
    for s in stmts:
        q = (s.span.verbatim_quote[:80] + "…") if s.span and len(s.span.verbatim_quote) > 80 else (s.span.verbatim_quote if s.span else "")
        stype = f" [{s.study_type}]" if getattr(s, "study_type", "") else ""
        lines.append(f"  [{s.status.value}] [{'+' if s.supports else ('-' if s.counter else '~')}] [{s.consideration_key}]{stype} {s.span.pmcid if s.span else '?'} | {q}")
    lines += [
        "",
        "DISCLAIMER",
        "This session log was generated automatically by Ponder. It must not be submitted",
        "to AOP-Wiki or any regulatory body without thorough expert review.",
        "",
    ]
    content = "\n".join(lines)
    return Response(
        content=content,
        media_type="text/plain; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="KER-log-{eval_id[:8]}.txt"'},
    )


@app.get("/evaluation/{eval_id}/xml")
async def get_xml(eval_id: str):
    from lxml import etree
    record = _store.get_evaluation(eval_id)
    if not record:
        raise HTTPException(404, "Evaluation not found")
    root = build_ker_xml(record)
    xml_bytes = etree.tostring(root, encoding="UTF-8", xml_declaration=True, pretty_print=True)
    return Response(content=xml_bytes, media_type="application/xml",
                    headers=_download_headers(record, "aopwiki-xml", "xml"))


@app.get("/evaluation/{eval_id}/graph")
async def get_graph(eval_id: str):
    import networkx as nx
    record = _store.get_evaluation(eval_id)
    if not record:
        raise HTTPException(404, "Evaluation not found")
    G = nx.DiGraph()
    G.add_node(record.upstream_ke.id, label=record.upstream_ke.short_name, type="ke")
    G.add_node(record.downstream_ke.id, label=record.downstream_ke.short_name, type="ke")
    woe = record.tailored_bh.overall_ker_woe.value if record.tailored_bh else "Not Specified"
    G.add_edge(
        record.upstream_ke.id,
        record.downstream_ke.id,
        ker_id=record.ker_structure.id,
        woe=woe,
        ratings_stale=record.ratings_stale,
        adjacency=record.ker_structure.detail_level.value,
    )
    return {
        "nodes": [{"id": n, **d} for n, d in G.nodes(data=True)],
        "edges": [{"source": u, "target": v, **d} for u, v, d in G.edges(data=True)],
    }


@app.get("/evaluation/{eval_id}/statements")
async def get_statements(eval_id: str, request: Request):
    """The statements of one evaluation, each with every relationship it appears in.

    A statement reused from the bank keeps the code it was first given, so the
    relationship list is a lookup over where it has actually been used. Each also
    lists the papers behind it that the caller may see (``papers``, one row per
    paper, reviews and guidelines marked ``secondary``) and the statements linked
    as related, which are never counted.
    """
    from backend.retrieval.links import paper_url
    from backend.store import claim_links

    record = _store.get_evaluation(eval_id)
    stmts = _store.get_statements(eval_id)
    card = claim_links.card_evidence(
        _store.conn, eval_id, _store.visible_project_ids(request.state.caller))
    meta_by_pmcid = {
        m.get("pmcid"): m for m in ((record.articles_metadata if record else None) or [])
    }
    appears = _store.kers_for_public_ids([s.public_id for s in stmts])
    out = []
    for s_ in stmts:
        d = s_.model_dump()
        pmcid = s_.span.pmcid if s_.span else None
        meta = meta_by_pmcid.get(pmcid) or {}
        d["source_url"] = paper_url(pmcid, meta.get("pmid"), meta.get("doi"))
        d["pmid"] = meta.get("pmid")
        d["appears_in_kers"] = appears.get(s_.public_id or "") or []
        extra = card.get(s_.id) or {"papers": [], "related": []}
        d["papers"] = [{**p, "url": paper_url(p["pmcid"], (meta_by_pmcid.get(p["pmcid"]) or {}).get("pmid"),
                                              (meta_by_pmcid.get(p["pmcid"]) or {}).get("doi"))}
                       for p in extra["papers"]]
        d["n_papers"] = len(d["papers"])
        d["related"] = extra["related"]
        d["independence"] = extra.get("independence")
        out.append(d)
    return out


@app.post("/statements/backfill-ids")
async def backfill_statement_ids():
    """Bring every stored statement's code up to date.

    Two jobs: give codes to statements stored before the scheme existed, and
    upper-case the prefix on codes issued before it was capitalised (the
    allocator moves with them, so no number is ever re-issued). Explicit rather
    than automatic: it rewrites stored rows, so it is the operator's action, not
    a side effect of opening the database.
    """
    reprefixed = _store.normalise_public_id_prefixes()
    coded = _store.backfill_public_ids()
    return {"coded": coded, "reprefixed": reprefixed}


# ── statement bank (cross-evaluation, reusable evidence source) ────────────────

#: The fields a bank row may carry when the caller is NOT a member of the
#: project it came from (NP-03). Named rather than subtracted, for the reason
#: the job projection is: a field added to ``statement_bank`` later is then
#: excluded by default instead of leaking until somebody notices.
_BANK_PUBLIC_FIELDS = (
    "statement_id", "public_id", "claim", "quote", "section_xpath",
    "consideration", "supports", "stance", "counter_reason", "stance_status",
    "key_start", "key_end",
    "study_type", "pmcid", "pmid", "doi", "papers", "n_papers",
    "validation_status", "created_at", "source_licence", "source_licence_url",
    "locator",      # QL-2: verify-at-source line, with the quote hash
)

#: Fields that name where a statement came from. Present for a member, absent
#: for everyone else.
_BANK_ORIGIN_FIELDS = ("evaluation_id", "ker_id", "upstream_title",
                       "downstream_title", "appears_in_kers", "mechanism",
                       "project_id", "project_name", "run_notes")


def _ker_id_is_from_aop_wiki(ker_id: str) -> bool:
    """Whether a relationship id is AOP-Wiki's rather than one Ponder derived.

    This is the pinch point between NP-03 and §1.5. A custom relationship has
    no AOP-Wiki identifier, so Ponder builds one out of the two key event
    TITLES (``custom:ke25--x-slug``). Those titles are the private thing: they
    are what somebody has decided to work on and has not published. Returning
    the id of such a row through a projection whose whole purpose is to omit
    private titles would hand them over in the one field nobody was looking at.

    So the terms travel ONLY when the relationship is AOP-Wiki's, which is the
    scope NP-03 names. The proper fix is NF-12's identifier scheme, which stops
    deriving ids from titles at all; until that lands this function is what
    stands between the bank and the titles.
    """
    from backend.store.entity_ids import is_custom_ker_id
    rid = str(ker_id or "")
    return bool(rid) and not is_custom_ker_id(rid)


def _provenance_token(evaluation_id: str) -> str:
    """An opaque, stable handle for the run a statement came from.

    Opaque so it names nothing: it is a keyed digest under the installation's
    own key, so it cannot be turned back into an evaluation id by anyone who
    does not hold that key, and it is stable so two rows from the same run are
    visibly from the same run without saying which run.
    """
    import hashlib
    import hmac as _hmac
    from backend.store import accounts as _acc
    try:
        key = _acc._derive(_acc._raw_kek())
    except Exception:       # noqa: BLE001 — a token is never worth a 500
        key = b"ponder-provenance-fallback"
    return "prov_" + _hmac.new(key, (evaluation_id or "").encode("utf-8"),
                               hashlib.sha256).hexdigest()[:24]


def _vote_summary(statement_id: str, *, named: bool) -> dict:
    """The validation tally for one statement, as this caller may see it.

    **The tally** is ``vote_tally.verdict`` (owner decisions of 2026-12-17):
    each user's MOST RECENT action counts once, a most recent action of
    ``pending`` is a withdrawal, and a rejection is overturned only by three
    or more voters at two thirds. An administrator's override wins. Both
    counts are always carried, so a reader can see how contested a statement
    was and not only which way it went.

    **The attribution** is the owner's answer to OD-P2-07, option (d): a name
    inside the originating project, a count outside it. ``named`` says which
    caller this is. When it is false the ``votes`` list is not built at all
    — not emptied, not pseudonymised, not reduced to initials — because the
    way an identity leaks is a field somebody forgot to redact, and a field
    that is never constructed cannot be forgotten.
    """
    # No JOIN on users: counts need no identity, and a path that serves
    # non-members must not read the users table at all (step 5).
    rows = _store.bank_votes(statement_id)
    from backend.store.vote_tally import summarise
    entry = _store.get_bank_entry(statement_id) or {}
    summary, latest = summarise(rows, _store.bank_override(statement_id),
                                entry.get("validation_status"))
    if named:
        # Attribution by name (OD-06), inside the originating project only,
        # resolved from the voter's id. Legacy 'ui-user'/'anonymous' rows are
        # not accounts and stay "a reader". The session identifier is never
        # returned: in older rows it is a browser session string.
        people = _store.display_names(list(latest))
        summary["votes"] = [
            {"action": r[0],
             "by": (people.get(r[1]) or {}).get("name") or "a reader",
             "orcid": (people.get(r[1]) or {}).get("orcid") or "",
             "at": r[2], "rationale": r[3] or "", "reason_code": r[4] or ""}
            for r in sorted(latest.values(), key=lambda r: r[2])
        ]
    return summary


def _bank_projection(row: dict, *, member: bool) -> dict:
    """One bank row, as this caller may see it.

    ``member`` means a member of the project the statement was GENERATED in.
    That caller sees the row whole, including who validated it. Every other
    caller — including a member of a project that CARRIED THIS ROW IN by reuse
    — sees the evidence and a validation count, and nothing that names a
    person, a run or a project.

    The owner's rule, 2026-12-11: "evidence from the bank should be visible to
    users only at the project level … Never display identity, only validation
    counts", with OD-P2-07 answered (d), "name inside the originating project,
    count outside it".
    """
    votes = _vote_summary(row.get("statement_id") or "", named=member)
    row = {**row, "validation": votes}
    row["validation_status"] = votes["verdict"]
    if member:
        return row
    out = {k: row.get(k) for k in _BANK_PUBLIC_FIELDS if k in row}
    # A non-member is outside the owning project: the quote leaves as a release
    # quote, cut unless the paper's licence allows it in full (plan 7c).
    out["quote"] = quote_for_release(row.get("quote"), row.get("source_licence"))
    out["validation"] = votes
    if _ker_id_is_from_aop_wiki(row.get("ker_id")):
        out["ker_id"] = row.get("ker_id")
        out["upstream_title"] = row.get("upstream_title")
        out["downstream_title"] = row.get("downstream_title")
        out["terms_source"] = "aop-wiki"
    else:
        # Not even the id: it is built from the two key event titles.
        out["terms_source"] = "withheld"
        out["terms_note"] = (
            "This statement was extracted for a relationship a user described "
            "themselves. Its identifier is derived from the key event titles, "
            "so neither is shown here.")
    # Opaque, stable, and nobody's name: a keyed digest of the run, so two
    # rows from one assessment are visibly from one assessment without that
    # assessment being named. Unchanged by the owner's rule, which is about
    # identity and project scope, not about this token.
    out["provenance"] = _provenance_token(row.get("evaluation_id") or "")
    out["origin"] = "carried in from another project"
    out["attribution"] = (
        "Validation counts only. Who validated this is shown inside the "
        "project the statement was generated in.")
    return out


@app.patch("/evaluation/{eval_id}/visibility")
async def set_evaluation_visibility(eval_id: str, payload: dict,
                                    request: Request):
    """Set one assessment's privacy level (NP-02, NP-05, NP-06).

    A component defaults to ``inherit``, which is the project's level. It may
    be set more RESTRICTIVE freely, and more OPEN with an explicit
    confirmation that is recorded against the person who gave it — which is
    the owner's decision, and the reverse of what the plan originally said.
    """
    pids = _store.projects_of_evaluation(eval_id)
    if not pids:
        raise HTTPException(404, "Evaluation not found")
    return _change_visibility(request, payload, table="evaluations",
                              subject_kind="evaluation", item_id=eval_id,
                              pids=pids)


def _change_visibility(request: Request, payload: dict, *, table: str,
                       subject_kind: str, item_id: str, pids: list[str],
                       entity_kind: str | None = None) -> dict:
    """The one body behind every PATCH .../visibility route.

    The policy middleware has already established that the caller holds
    administer on a project holding the item; this checks the level
    (public is a tool administrator's), writes it and audits it.
    """
    from backend.api import visibility as vis
    sql = f"SELECT 1 FROM {table} WHERE id=?"
    args = [item_id]
    if entity_kind:
        sql += " AND kind=?"
        args.append(entity_kind)
    if not pids or not _store.conn.execute(sql, args).fetchone():
        raise HTTPException(404, "Not found")
    level = str(payload.get("visibility") or "").strip().lower()
    try:
        return vis.change_component(
            _store.conn, table=table, subject_kind=subject_kind,
            item_id=item_id, caller=request.state.caller, project_ids=pids,
            level=level, confirmed=bool(payload.get("confirm_more_open")))
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.patch("/aop/{aop_eval_id}/visibility")
async def set_aop_visibility(aop_eval_id: str, payload: dict, request: Request):
    from backend.store import entities_db
    from backend.store.aop_db import AopStore
    row_id = AopStore(_store).resolve_eval_id(aop_eval_id)
    return _change_visibility(
        request, payload, table="aop_evaluations", subject_kind="aop",
        item_id=row_id,
        pids=entities_db.projects_of_item(_store.conn, "aop_eval", row_id))


@app.patch("/ke-eval/{ke_eval_id}/visibility")
async def set_ke_eval_visibility(ke_eval_id: str, payload: dict,
                                 request: Request):
    from backend.store import entities_db
    return _change_visibility(
        request, payload, table="ke_evaluations", subject_kind="ke_evaluation",
        item_id=ke_eval_id,
        pids=entities_db.projects_of_item(_store.conn, "ke_eval", ke_eval_id))


@app.patch("/authored/ke/{authored_id}/visibility")
async def set_authored_ke_visibility(authored_id: str, payload: dict,
                                     request: Request):
    from backend.store import entities_db
    return _change_visibility(
        request, payload, table="authored_entities", subject_kind="authored_ke",
        item_id=authored_id, entity_kind="ke",
        pids=entities_db.projects_of_item(_store.conn, "authored_ke",
                                          authored_id))


@app.patch("/authored/ker/{authored_ker_id}/visibility")
async def set_authored_ker_visibility(authored_ker_id: str, payload: dict,
                                      request: Request):
    from backend.store import entities_db
    return _change_visibility(
        request, payload, table="authored_entities",
        subject_kind="authored_ker", item_id=authored_ker_id,
        entity_kind="ker",
        pids=entities_db.projects_of_item(_store.conn, "authored_ker",
                                          authored_ker_id))


@app.get("/statements")
async def list_bank_statements(request: Request, status: str | None = None,
                               search: str | None = None):
    """The bank, at the caller's project level (owner's rule, 2026-12-11).

    This reverses NP-07's installation-wide listing, on the owner's
    instruction: "evidence from the bank should be visible to users only at
    the project level. That means, for a user member of a project, they will
    see only what was generated in that project + what was reused. Never the
    complete bank. The complete bank stays private to the tool
    administrators."

    So the filter is back, and the projection stays. Both are load-bearing:
    the filter decides WHICH rows a caller sees, and the projection decides
    what travels with a row the caller sees but did not generate — the quote,
    the paper, the span and a validation COUNT, with no name on it.

    Reuse candidate selection is unaffected. It reads the whole bank
    server-side and must keep doing so; this rule governs what reaches a
    client, not what the server may query.

    An administrator gets the same project-level answer here. The whole bank
    is at ``GET /admin/statements``, which is the only unscoped listing, so a
    client that was not updated fails closed rather than seeing more.
    """
    caller = request.state.caller
    mine = _store.visible_project_ids(caller)
    if mine is None:                     # an admin, scoped like everyone else
        mine = [p["id"] for p in _store.list_projects(caller.user_id)]
    carried = _store.bank_ids_reused_into(mine)
    rows = _store.list_bank_statements(status=status, search=search,
                                       project_ids=mine,
                                       also_statement_ids=carried)
    mine_set = set(mine)
    from backend.retrieval.links import paper_url
    from backend.store import claim_links
    behind = claim_links.papers_for_uses(
        _store.conn, [r.get("statement_id") for r in rows if r.get("statement_id")], mine)
    out = []
    for row in rows:
        member = bool(set(_store.projects_of_evaluation(
            row.get("evaluation_id") or "")) & mine_set)
        papers = [{k: v for k, v in p.items() if k != "source_licence"}
                  | {"url": paper_url(p["pmcid"], None, None),
                     "quote": p["quote"] if member
                     else quote_for_release(p["quote"], p.get("source_licence"))}
                  for p in behind.get(row.get("statement_id"), [])]
        row = {**row, "papers": papers, "n_papers": len(papers)}
        out.append(_bank_projection(row, member=member))
    return out


@app.get("/statements/stats")
async def bank_stats(request: Request):
    """Counts over the same rows ``GET /statements`` returns for this caller."""
    mine = _store.visible_project_ids(request.state.caller)
    if mine is None:
        mine = [p["id"] for p in _store.list_projects(request.state.caller.user_id)]
    return _store.bank_stats(mine, _store.bank_ids_reused_into(mine))


@app.post("/statements/{statement_id}/validate")
async def validate_bank_statement(statement_id: str, req: BankValidationRequest,
                                  request: Request):
    """Validate/reject a statement directly from the bank. Routes through the same
    validation path as the evaluation panel (updates the use's
    status and the bank's cached verdict, marks the source evaluation stale)."""
    reviewer = _reviewer_id(request)
    entry = _store.get_bank_entry(statement_id)
    if not entry:
        raise HTTPException(404, "Statement not found in bank")
    try:
        action = StatementStatus(req.action)
    except ValueError:
        raise HTTPException(
            400, "action must be 'accepted', 'rejected' or 'pending'")
    problem = reason_problem(action.value, req.reason_code)
    if problem:
        raise HTTPException(400, problem)
    v = UserValidation(
        id=str(uuid.uuid4()),
        evaluation_id=entry["evaluation_id"],
        user_session=reviewer,
        statement_id=statement_id,
        action=action,
        rationale=req.rationale,
        reason_code=req.reason_code if action == StatementStatus.REJECTED else None,
        timestamp=datetime.now(timezone.utc),
    )
    _store.save_validation(v)
    _store.mark_stale(entry["evaluation_id"])
    return {"ok": True, "validation_status": action.value, "source_evaluation_id": entry["evaluation_id"]}


# ── one claim, many papers: the review queue (statement engine P7) ───────────

def _caller_projects(request: Request) -> list[str] | None:
    """The projects whose evidence the caller may see; None means everything."""
    return _store.visible_project_ids(request.state.caller)


@app.get("/claim-links/queue")
async def claim_link_queue(request: Request):
    """Possible same-claim pairs waiting for a person, limited to evidence the
    caller may see. The decision routes below need the validate right."""
    from backend.store import claim_links
    return {"queue": claim_links.queue(_store.conn, _caller_projects(request))}


def _decide_link(request: Request, link_id: str, verb: str):
    from backend.store import accounts as acc, claim_links
    caller = request.state.caller
    reviewer = _reviewer_id(request)
    try:
        link = getattr(claim_links, verb)(_store.conn, link_id, reviewer)
    except LookupError:
        raise HTTPException(404, "Not found") from None
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from None
    acc.record_audit(_store.conn, actor=caller, action=f"claim_link.{verb}",
                     subject_kind="claim_link", subject_id=link_id, field="state",
                     before="pending" if verb != "undo" else "in force",
                     after={"confirm": "in force", "reject": "rejected",
                            "undo": "undone"}[verb],
                     note=f"item {link['item_id']} / statement {link['statement_id']}")
    origin = claim_links.origin_evaluation(_store.conn, link_id)
    if origin:
        _store.mark_stale(origin)
    return {"ok": True, "link": link}


@app.post("/claim-links/{link_id}/confirm")
async def confirm_claim_link(link_id: str, request: Request):
    """The new quote joins the existing statement: the claim now has one more paper."""
    return _decide_link(request, link_id, "confirm")


@app.post("/claim-links/{link_id}/reject")
async def reject_claim_link(link_id: str, request: Request):
    return _decide_link(request, link_id, "reject")


@app.post("/claim-links/{link_id}/undo")
async def undo_claim_link(link_id: str, request: Request):
    """Take a merge back. Moves the quote to the statement it came from."""
    return _decide_link(request, link_id, "undo")


@app.post("/evaluation/{eval_id}/validate")
async def validate_statement(eval_id: str, req: ValidationRequest,
                             request: Request):
    reviewer = _reviewer_id(request)
    record = _store.get_evaluation(eval_id)
    if not record:
        raise HTTPException(404, "Evaluation not found")
    stmts = _store.get_statements(eval_id)
    stmt = next((s for s in stmts if s.id == req.statement_id), None)
    if not stmt:
        raise HTTPException(404, "Statement not found")
    try:
        action = StatementStatus(req.action)
    except ValueError:
        raise HTTPException(
            400, "action must be 'accepted', 'rejected' or 'pending'")
    problem = reason_problem(action.value, req.reason_code)
    if problem:
        raise HTTPException(400, problem)
    v = UserValidation(
        id=str(uuid.uuid4()),
        evaluation_id=eval_id,
        user_session=reviewer,
        statement_id=req.statement_id,
        action=action,
        rationale=req.rationale,
        reason_code=req.reason_code if action == StatementStatus.REJECTED else None,
        timestamp=datetime.now(timezone.utc),
    )
    _store.save_validation(v)
    # The admissible evidence set has changed; the verdict is now stale.
    # Ratings are NOT recomputed instantly — re-derivation is an explicit LLM
    # call (POST /evaluation/{id}/reassess).
    _store.mark_stale(eval_id)
    return {"ok": True, "stale": True}


class OverrideRequest(BaseModel):
    consideration_key: str  # tbh_biological_plausibility | tbh_essentiality |
                            # tbh_empirical_support | overall
    rating: str             # High | Moderate | Low | Not Specified
    rationale: str
    #: Free-form identifiers, one per line or comma-separated: DOI, PMID or
    #: PMCID in any mix. An override usually rests on a literature the run did
    #: not retrieve, and that is rarely a single paper.
    references: list[str] = Field(default_factory=list)
    doi: str | None = None       # legacy single-reference fields
    pmid: str | None = None


@app.post("/evaluations/{eval_id}/review")
async def review_evaluation(eval_id: str, scope: str = "all"):
    """Run the reviewer contracts against a stored evaluation.

    NON-MUTATING with respect to ratings, narratives and statements. The review is
    stored as its own object and never merged into the assessment prose: a review
    folded into the narrative would give the record a second verdict with no
    provenance, and a reader could not tell which sentences were assessed and which
    were reviewed. Re-runnable \u2014 each run is appended, so "what did the reviewer
    say last time" stays answerable.

    This is also the publication gate for an axis that abstained because the MODEL
    abstained rather than because no evidence was admissible.
    """
    if scope not in ("axis", "topic", "all"):
        raise HTTPException(400, "scope must be 'axis', 'topic' or 'all'")
    record = _store.get_evaluation(eval_id)
    if not record:
        raise HTTPException(404, "Evaluation not found")

    from backend.assessment.reviewers import run_review

    # The assessment as stored, hashed before the review runs. Asserting the
    # non-mutation rather than trusting it: this is the one guarantee the whole
    # design rests on, and a future edit that breaks it would otherwise be silent.
    record.statements = _store.get_statements(eval_id) or record.statements
    _before = _assessment_signature(record)
    client = None
    api_key = _llm_api_key()
    if api_key:
        try:
            from backend.llm_provider import make_client
            client = make_client(api_key)
        except Exception as exc:  # noqa: BLE001
            log.warning("review: could not build LLM client: %s", exc)
    if client is None:
        raise HTTPException(
            503, "No LLM API key is configured, so the review cannot run. The "
                 "assessment is unchanged.")
    result = run_review(record, client, scope=scope)
    _after = _assessment_signature(record)
    if _before != _after:
        log.error("review mutated the assessment for %s \u2014 refusing to store", eval_id)
        raise HTTPException(
            500, "The review changed the assessment, which it must never do. "
                 "Nothing was stored; please report this.")

    record.reviews = list(record.reviews or []) + [result]
    _store.update_evaluation(record)
    return {
        "review_id": result.id,
        "scope": result.scope,
        "model": result.model,
        "no_findings": result.no_findings,
        "findings": [f.model_dump() for f in result.findings],
        "total_reviews": len(record.reviews),
    }


def _assessment_signature(record) -> str:
    """A hash over everything a review must not change.

    Ratings, narratives, uncertainties and statement text and status. The scope
    MARKS are deliberately excluded: those are what the scope reviewer is for, they
    are additive, and while the exclusion flag is off the rating does not read them.
    """
    import hashlib
    import json as _json

    payload = {
        "topics": {
            k: {
                "rating": (tr.rating.value if tr.rating else None),
                "narrative": tr.narrative,
                "uncertainties": tr.uncertainties,
                "table_rows": tr.table_rows,
                "supporting_statement_ids": list(tr.supporting_statement_ids or []),
            }
            for k, tr in sorted((record.topic_results or {}).items())
        },
        "statements": [
            {"id": s.id, "claim": s.claim, "status": s.status.value,
             "quote": (s.span.verbatim_quote if s.span else None)}
            for s in sorted(record.statements or [], key=lambda s: s.id)
        ],
        "overall": getattr(record, "overall_ker_woe", None),
    }
    return hashlib.sha256(
        _json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()


@app.post("/evaluation/{eval_id}/reassess")
async def reassess(eval_id: str, request: Request, bg: BackgroundTasks):
    """Re-derive ratings from the current admissible evidence (LLM verdict pass)."""
    record = _store.get_evaluation(eval_id)
    if not record:
        raise HTTPException(404, "Evaluation not found")
    try:
        project_id = _project_for_new_work(request)
    except HTTPException:
        project_id = None      # project unknown: the run reads no notes
    job_id = str(uuid.uuid4())
    _jobs[job_id] = {"status": "queued", "progress": [], "evaluation_id": eval_id, "error": None, "cancelled": False}
    bg.add_task(_run_reassess_job, job_id, eval_id, project_id)
    return {"job_id": job_id, "status": "queued"}


def _classify_reference(raw: str) -> str:
    """doi | pmid | pmcid | unknown, from the shape of the identifier.

    Asking the user to pick the kind is a question they should not have to
    answer: the three forms are unambiguous on sight.
    """
    s = (raw or "").strip()
    if re.match(r"^PMC\d{4,}$", s, re.I):
        return "pmcid"
    if re.match(r"^\d{6,9}$", s):
        return "pmid"
    if "/" in s or s.lower().startswith("10."):
        return "doi"
    return "unknown"


def _lookup_apa7(doi: str | None = None, pmid: str | None = None,
                 pmcid: str | None = None) -> str | None:
    """Best-effort APA-7 citation for an override reference via Europe PMC.

    Returns None on any failure — the caller stores the raw doi/pmid and succeeds.
    """
    try:
        import httpx
        from backend.retrieval.epmc import _parse_metadata
        if doi:
            q = f'DOI:"{doi.strip()}"'
        elif pmcid:
            q = f'PMCID:{pmcid.strip().upper()}'
        elif pmid:
            q = f'EXT_ID:{pmid.strip()} AND SRC:MED'
        else:
            return None
        with httpx.Client(timeout=15) as client:
            r = client.get(
                "https://www.ebi.ac.uk/europepmc/webservices/rest/search",
                params={"query": q, "format": "json", "resultType": "core", "pageSize": 1},
            )
            r.raise_for_status()
            hits = r.json().get("resultList", {}).get("result", [])
        if not hits:
            return None
        meta = _parse_metadata({**hits[0], "pmcid": hits[0].get("pmcid") or hits[0].get("id", "ref")})
        return meta.apa7_citation() if meta else None
    except Exception as exc:  # noqa: BLE001 — reference lookup is best-effort
        log.warning("APA-7 lookup failed (non-fatal): %s", exc)
        return None


@app.post("/evaluation/{eval_id}/override")
async def set_override(eval_id: str, req: OverrideRequest, request: Request):
    """Record a sticky human override of a rating. Survives re-assessment.

    Project-scoped by the policy middleware (``eval_id`` resolves to the
    projects holding the assessment); the author is the authenticated caller.
    """
    # The reviewer is the signed-in caller; nothing in the body can name one.
    reviewer = _reviewer_id(request)
    from backend.models import RatingOverride, ConfidenceLevel
    record = _store.get_evaluation(eval_id)
    if not record:
        raise HTTPException(404, "Evaluation not found")
    valid_keys = {
        # current rated-axis keys
        "biological_plausibility", "empirical_support", "quantitative_understanding",
        # legacy keys (still honoured for older clients)
        "tbh_biological_plausibility", "tbh_essentiality", "tbh_empirical_support",
        "overall",
    }
    if req.consideration_key not in valid_keys:
        raise HTTPException(400, f"consideration_key must be one of {sorted(valid_keys)}")
    try:
        rating = ConfidenceLevel(req.rating)
    except ValueError:
        raise HTTPException(400, "rating must be High | Moderate | Low | Not Specified")
    # Replace any existing (non-released) override for this key.
    record.rating_overrides = [
        o for o in record.rating_overrides if o.consideration_key != req.consideration_key
    ]
    # Supporting references. Each is classified by shape rather than by asking
    # the user which kind it is, and resolved to an APA-7 citation where Europe
    # PMC knows it. An identifier that will not resolve is KEPT with apa7 null:
    # the expert cited it, and dropping it would silently edit their rationale.
    raw_refs = [r.strip() for r in (req.references or []) if r and r.strip()]
    if not raw_refs:
        raw_refs = [r for r in (req.doi, req.pmid) if r and r.strip()]
    references: list[dict] = []
    for raw in raw_refs:
        kind = _classify_reference(raw)
        apa = _lookup_apa7(
            doi=raw if kind == "doi" else None,
            pmid=raw if kind == "pmid" else None,
            pmcid=raw if kind == "pmcid" else None,
        )
        references.append({"kind": kind, "value": raw, "apa7": apa})
    first = references[0] if references else {}
    apa7 = first.get("apa7")
    record.rating_overrides.append(RatingOverride(
        consideration_key=req.consideration_key,
        rating=rating,
        rationale=req.rationale,
        overridden_by=reviewer,
        timestamp=datetime.now(timezone.utc),
        references=references,
        # Mirrored from the first reference so stored overrides and any older
        # client keep rendering; `references` is the field to read.
        doi=first.get("value") if first.get("kind") == "doi" else req.doi,
        pmid=first.get("value") if first.get("kind") == "pmid" else req.pmid,
        apa7=apa7,
    ))
    # Re-derive so the override is reflected immediately (deterministic apply step).
    from backend.assessment import derive_ratings
    record.tailored_bh = derive_ratings(record, api_key=_llm_api_key())
    record.ratings_stale = False
    _store.update_evaluation(record)
    return {"ok": True, "tailored_bh": record.tailored_bh.model_dump() if record.tailored_bh else None}


@app.delete("/evaluation/{eval_id}/override/{consideration_key}")
async def release_override(eval_id: str, consideration_key: str):
    """Release (un-stick) a human override; the next re-assess reverts to the LLM rating."""
    record = _store.get_evaluation(eval_id)
    if not record:
        raise HTTPException(404, "Evaluation not found")
    found = False
    for o in record.rating_overrides:
        if o.consideration_key == consideration_key and not o.released:
            o.released = True
            found = True
    if not found:
        raise HTTPException(404, "No active override for that consideration")
    record.ratings_stale = True  # rating no longer reflects the released override
    _store.update_evaluation(record)
    return {"ok": True, "stale": True}


def _mark(job_id: str, key: str, state: str) -> None:
    """Feed a progress step to the run's meter, when the job has one."""
    meter = _jobs.get(job_id, {}).get("meter")
    if meter is not None:
        meter.mark(key, state)


def _run_status_of(job_id: str) -> str:
    return {"done": "done", "cancelled": "cancelled"}.get(
        _jobs.get(job_id, {}).get("status"), "failed")


async def _metered_job(job_id: str, kind: str, body, **fields) -> None:
    """Run a job body inside a metered run (token spend, cost inputs, timing).

    The meter stays on the job record, outside ``_JOB_PUBLIC_FIELDS``; the
    platform performance endpoint reads it while the run is live.
    """
    from backend.run_usage import metered_run
    job = _jobs.get(job_id, {})
    started = job.get("started_at")
    # run_id is the job id, so GET /jobs/{id} still finds the run after a restart.
    with metered_run(kind, job.get("owner_id"), store=_store, run_id=job_id,
                     aop_eval_id=job.get("aop_eval_id"),
                     queue_wait_s=(round(time.time() - started, 2) if started else None),
                     **fields) as meter:
        if job_id in _jobs:
            _jobs[job_id]["meter"] = meter
        meter.cancel_check = lambda: _cancelled(job_id)
        try:
            await body
        finally:
            meter.evaluation_id = _jobs.get(job_id, {}).get("evaluation_id") or meter.evaluation_id
            meter.status = _run_status_of(job_id)


async def _run_reassess_job(job_id: str, eval_id: str,
                            project_id: str | None = None) -> None:
    await _metered_job(job_id, "reassess", _reassess_body(job_id, eval_id, project_id),
                       evaluation_id=eval_id)


async def _reassess_body(job_id: str, eval_id: str,
                         project_id: str | None = None) -> None:
    from backend.assessment import derive_ratings

    def progress(msg: str) -> None:
        _jobs[job_id]["progress"].append(msg)

    def step(key: str, state: str = "running") -> None:
        """Same protocol as a full run: ``[STEP] <key> <running|done>``.

        A re-assessment is minutes of model calls with no retrieval, and without
        these the interface showed a spinner and a wall of prose. The ladder is
        shorter than the full run's because the stages genuinely are \u2014 nothing is
        fetched or searched \u2014 and padding it with stages that never run would be
        a worse lie than no ladder at all.
        """
        _jobs[job_id]["progress"].append(f"[STEP] {key} {state}")
        _mark(job_id, key, state)

    try:
        _jobs[job_id]["status"] = "running"
        _started = time.time()
        step("load")
        record = _store.get_evaluation(eval_id)
        if record is None:
            raise RuntimeError("Evaluation not found")
        record.statements = _store.get_statements(eval_id)
        meter = _jobs[job_id].get("meter")
        if meter is not None:
            meter.ker_id = record.ker_id
        # The team's notes, term annotations and overrides, as one delimited
        # block of untrusted context (annotators.context); only the project
        # that started this run is read, and only if the assessment is in it.
        from backend.annotators.context import build as build_annotations
        in_project = project_id in _store.projects_of_evaluation(eval_id)
        record.annotation_context, considered = build_annotations(
            _store.conn, record, [project_id] if in_project else [])
        record.annotations_considered = (
            considered if (considered["n_notes"] or considered["n_terms"]
                           or considered["n_overrides"]) else None)
        step("load", "done")
        step("ratings")
        progress("Re-deriving qualitative ratings over admissible evidence\u2026")
        api_key = _llm_api_key()
        client = None
        if api_key:
            try:
                from backend.llm_provider import make_client
                client = make_client(api_key)
            except Exception as exc:  # noqa: BLE001
                log.warning("reassess: could not build LLM client: %s", exc)
        from backend.api.settings_mgr import get_model
        _verdict_model = get_model("verdict")
        # Both model passes are synchronous and take minutes: on the event loop
        # they would stop every other request, the cancel request included.
        _raise_if_cancelled(job_id)
        record.tailored_bh = await asyncio.to_thread(
            derive_ratings,
            record, api_key=api_key, progress_cb=progress, client=client,
            model=_verdict_model,
        )
        _raise_if_cancelled(job_id)
        # Re-run ALL prose, synthesis, and rated topic prose narratives over the
        # updated admissible evidence set (STRUCTURAL and APPLICABILITY topics are
        # deterministic / AOP-Wiki-derived and do not need re-running).
        step("ratings", "done")
        step("topics")
        progress("Re-evaluating prose and synthesis topics with updated evidence\u2026")
        from backend.assessment import run_topics
        from backend.assessment.topics import TOPIC_REGISTRY, TopicKind, expand_selection
        selected = expand_selection(record.topics_selected)
        # Only pass topics that require LLM prose generation on reassess.
        prose_keys = [
            k for k in selected
            if k in TOPIC_REGISTRY and TOPIC_REGISTRY[k].kind in (
                TopicKind.PROSE, TopicKind.RATED, TopicKind.SYNTHESIS
            )
        ]
        # Temporarily narrow topics_selected so run_topics only processes these.
        original_selected = record.topics_selected
        record.topics_selected = prose_keys
        await asyncio.to_thread(
            run_topics, record, client=client, api_key=api_key, progress_cb=progress,
            model=_verdict_model, cancel_check=lambda: _cancelled(job_id))
        record.topics_selected = original_selected
        # run_topics stops quietly when cancelled: do not save or report "done".
        _raise_if_cancelled(job_id)
        record.ratings_stale = False
        step("topics", "done")
        step("save")
        if not _cancelled(job_id):
            # The new run's time replaces the old one; a cancelled run keeps it.
            record.duration_seconds = round(time.time() - _started, 1)
        _store.update_evaluation(record)
        step("save", "done")
        step("done", "done")
        if _cancelled(job_id):      # stopped during the save: the status stays cancelled
            return
        _jobs[job_id]["status"] = "done"
        progress("Re-assessment complete \u2014 all prose topics updated.")
    except JobCancelled:
        _jobs[job_id]["status"] = "cancelled"
        progress("\u26d4 Stopped \u2014 no further model calls were made, and nothing was saved.")
        log.info("re-assess job %s cancelled by the user", job_id)
    except Exception as exc:
        log.exception("Re-assess job %s failed", job_id)
        _jobs[job_id]["status"] = "error"
        _jobs[job_id]["error"] = str(exc)


# ── background job ────────────────────────────────────────────────────────────

async def _run_evaluation_job(job_id: str, req: KerRequest) -> None:
    await _metered_job(job_id, "ker_evaluation", _evaluation_body(job_id, req),
                       ker_id=req.ker_id)


async def _evaluation_body(job_id: str, req: KerRequest) -> None:
    # The caller's key, model and preset, captured when the job was queued:
    # a background task runs after the response, outside the request context
    # the middleware set them in.
    from backend.api.caller_key import (
        CURRENT_API_KEY, CURRENT_MODEL, CURRENT_PRESET,
    )
    _job = _jobs.get(job_id, {})
    _key_token = CURRENT_API_KEY.set(_job.get("api_key") or "")
    _model_token = CURRENT_MODEL.set(_job.get("model") or "")
    _preset_token = CURRENT_PRESET.set(_job.get("preset") or "")
    _progress_log: list[str] = []

    def progress(msg: str) -> None:
        _jobs[job_id]["progress"].append(msg)
        _progress_log.append(msg)

    def step(key: str, state: str = "running") -> None:
        """Declare where the run is, as an event rather than a sentence.

        The progress ladder in the UI used to be inferred by regex-matching the
        prose above, so a reworded log line silently broke it and the UI had to
        label its own tracker "inferred". These lines are the protocol instead:
        ``[STEP] <key> <running|done>``, emitted at the transition itself. They
        go to the live stream only — never into ``_progress_log``, which is the
        human-readable session log.
        """
        _jobs[job_id]["progress"].append(f"[STEP] {key} {state}")
        _mark(job_id, key, state)

    try:
        _jobs[job_id]["status"] = "running"
        step("fetch")
        # Resolve caps at job-start time so a saved setting change takes effect
        # without a server restart. Per-request values in req override the saved ones.
        eff_max_articles = req.max_articles if req.max_articles is not None else get_cap("MAX_ARTICLES")
        eff_max_full_text = req.max_full_text if req.max_full_text is not None else get_cap("MAX_FULL_TEXT")
        _raise_if_cancelled(job_id)
        if req.custom_ker is not None:
            progress("Assembling the manually entered relationship…")
        else:
            progress(f"Fetching KER {req.ker_id} structure…")
        ker, up_ke, dn_ke, ker_id = await asyncio.to_thread(_resolve_ker_inputs, req, mint=True)
        step("fetch", "done")
        progress(f"KER: {up_ke.title} → {dn_ke.title}")
        for _side, _ke in (("upstream", up_ke), ("downstream", dn_ke)):
            if getattr(_ke, "origin", "aop-wiki") == "custom":
                progress(
                    f"  {_side} key event is user-defined, not an AOP-Wiki event: "
                    f"{_ke.custom_justification or 'no reason recorded'}"
                )

        # Fail loudly on a stub (snapshot missing + native JSON unreachable) — never
        # drive a phantom assessment on placeholder structure (design §6).
        from backend.sources.aopwiki import is_stub
        if req.custom_ker is None and (is_stub(ker) or is_stub(up_ke) or is_stub(dn_ke)):
            raise RuntimeError(
                f"AOP-Wiki structure for KER {req.ker_id} could not be resolved "
                "(no snapshot loaded and the native AOP-Wiki JSON feed was unreachable). "
                "Download the AOP-Wiki snapshot via Settings → AOP-Wiki, or check network "
                "access, then retry. The assessment was NOT run on placeholder structure."
            )

        eval_id = str(uuid.uuid4())
        version = _store.next_version(ker_id)
        from backend.assessment import expand_selection
        topics_selected = expand_selection(req.topics_selected)
        record = EvaluationRecord(
            id=eval_id,
            ker_id=ker_id,
            version=version,
            aop_wiki_snapshot_version=ker.aop_wiki_snapshot_version,
            ker_structure=ker,
            upstream_ke=up_ke,
            downstream_ke=dn_ke,
            topics_selected=topics_selected,
        )
        progress(f"Topics selected: {', '.join(topics_selected)}")

        # What produced this run: provider, per-stage models, effective caps, the
        # named preset when the caps match one, and the code version. Captured at
        # start, so it describes the run rather than the settings at read time.
        from backend.assessment.run_provenance import capture_fingerprint
        record.run_fingerprint = capture_fingerprint(ker.aop_wiki_snapshot_version)
        if record.run_fingerprint.preset:
            progress(f"Run configuration: {record.run_fingerprint.preset} preset")
        _models = record.run_fingerprint.models
        if _models:
            progress(
                "Models: "
                + ", ".join(f"{role} on {model}" for role, model in sorted(_models.items()))
            )

        # Store per-evaluation settings on the record for audit / display.
        record.filter_experimental_only = req.filter_experimental_only
        record.date_window_years = req.date_window_years
        record.article_types = req.article_types

        # Log filter settings
        if req.date_window_years:
            progress(f"Date window: {req.date_window_years} years")
        else:
            progress("Date window: no limit")
        if req.article_types and len(req.article_types) > 0:
            progress(f"Publication types: {', '.join(req.article_types)}")
        else:
            progress("Publication types: all")

        # Stop here rather than at the next stage. Cancellation is cooperative
        # (see backend/agent/cancellation.py), so its promise is only as good as
        # the spacing of these checks, and the gap between "fetch" and
        # "fulltext" used to hold the whole query and search stage: a user who
        # pressed stop while the strategy was being built still paid for the
        # model call below and still had every search arm issued on their
        # behalf. The run looked stopped in the interface and was not.
        _raise_if_cancelled(job_id)
        step("query")
        if req.search_query and req.search_query.strip():
            # Two-step flow: use the user-confirmed (optionally edited) strategy.
            progress("Using user-confirmed search strategy.")
            query = req.search_query.strip()
            record.query_mechanism_rationale = None
        else:
            progress("Building optimised search query with LLM…")
            # Off the event loop: this is a synchronous model call, and while it ran
            # on the loop the cancel endpoint could not be served at all (the UI froze).
            query, mechanism_rationale = await asyncio.to_thread(
                build_search_query,
                ker_id=ker_id,
                upstream_title=up_ke.title,
                downstream_title=dn_ke.title,
                api_key=_llm_api_key(),
                progress_cb=progress,
                filter_experimental_only=req.filter_experimental_only,
            )
            record.query_mechanism_rationale = mechanism_rationale
        # One pass per corpus the assessment actually needs (audit findings A5/A11):
        #   - the mechanism query itself;
        #   - the same query date-relaxed for biological plausibility (§3G-i);
        #   - one pass per axis whose evidence the mechanism query CANNOT retrieve.
        # The search prompt is instructed to discard organ / tissue / species /
        # life-stage scoping, which is right for a reusable mechanistic module but
        # leaves the three applicability axes filling their tables from a corpus never
        # searched for them; empirical support likewise needs concordance vocabulary.
        # Asking in which groups the link has been SHOWN is the opposite of inheriting
        # the author's scoping, so this does not compromise the independent stance.
        from backend.assessment import build_topic_queries
        axis_queries = build_topic_queries(query, record.topics_selected)
        record.topic_queries = {"search": query, **axis_queries}

        # ── Step 1: search EPMC (results already relevance-ranked) ───────
        # The main search and the relaxed-window biological-plausibility search are
        # independent (both built from query strings, neither needs the other's
        # results), so run them concurrently in worker threads — this also keeps the
        # blocking httpx calls off the event loop. Mechanism extraction already runs
        # once in build_search_query (build_topic_queries is pure string assembly), so
        # there is no per-topic LLM call to cache here.
        eff_article_types = req.article_types  # None = no filter (all types)
        eff_date_window = req.date_window_years   # None = no date limit
        # The publication-date window is frozen into absolute years ONCE, here,
        # at the job boundary, and the pair is passed down to every arm (R-06).
        # Query construction used to read the clock twice per search, so the same
        # stored settings searched different literature depending on the day —
        # and two arms of one job could straddle a year boundary.
        from backend.retrieval.epmc import resolve_date_range
        eff_date_range = resolve_date_range(eff_date_window)
        if eff_date_range:
            progress(
                f"Publication window frozen for this run: "
                f"{eff_date_range[0]}\u2013{eff_date_range[1]}."
            )
        if eff_article_types:
            progress(f"Article-type filter (PUB_TYPE): {', '.join(eff_article_types)}")
        if eff_date_window is not None:
            progress(f"Date window: last {eff_date_window} year(s) (biological plausibility: no limit).")
        step("query", "done")
        # The search fan-out below issues three to six Europe PMC passes at
        # once. Once they are handed to asyncio.gather there is nothing to stop
        # them, so the only place the user's request can be honoured is here,
        # before they are launched.
        _raise_if_cancelled(job_id)
        step("search")
        progress(f"Searching Europe PMC for up to {eff_max_articles} articles…")
        # One search strategy: the main query with the date window. Plausibility breadth
        # (Handbook §3G-i) = the SAME query re-run date-unrestricted, merged in below —
        # only worth a second pass when the main search was actually date-limited.
        # (label, query, max_results, date_range) — the main pass is always first.
        # date_range is the frozen absolute window, or None for the pass that
        # relaxes it entirely.
        _passes: list[tuple[str, str, int, tuple[int, int] | None]] = [
            ("search", query, eff_max_articles, eff_date_range),
        ]
        if eff_date_window is not None:
            progress("Also searching date-unrestricted for biological plausibility (§3G-i)…")
            _passes.append(
                ("biological_plausibility_relaxed", query,
                 max(5, eff_max_articles // 3), None)
            )
        for _axis_key, _axis_q in axis_queries.items():
            progress(f"Also searching for the {_axis_key.replace('_', ' ')} corpus…")
            _passes.append((_axis_key, _axis_q, max(5, eff_max_articles // 4), eff_date_range))
        # Counter-intent pass: negation wording on the two event names, to reach
        # papers the mechanism queries never return. Its admission is capped below.
        from backend.retrieval.counter_search import build_counter_query
        _counter_q = build_counter_query(up_ke.title, dn_ke.title)
        if _counter_q:
            progress("Also searching for counter-evidence (negation wording)…")
            _passes.append(("counter", _counter_q, max(5, eff_max_articles // 4), eff_date_range))
        # The main pass reports the query string and date clause it actually sent,
        # so the record can be re-executed verbatim. Only date_window_years was
        # stored before, and the clause is computed from today's date at run time —
        # two runs a year apart with the same window search different literature.
        # EVERY arm reports what it sent, not just the main one: a run searches
        # three to six times and one spec per run cannot say what the axis passes
        # asked for (R-05).
        _resolved: list[dict] = [{} for _ in _passes]
        _resolved_main = _resolved[0]
        search_tasks = [
            asyncio.to_thread(
                search_articles, _q, store=_store, max_results=_n,
                date_range=_d, article_types=eff_article_types,
                resolved=_resolved[_i],
            )
            for _i, (_label, _q, _n, _d) in enumerate(_passes)
        ]
        search_results = await asyncio.gather(*search_tasks, return_exceptions=True)
        # Screening, de-duplication and the PRISMA counts run from here to the
        # end of the stage with no network call of their own, but on a wide
        # search they are not quick. Checking once the arms have landed means a
        # cancellation during the search is acted on as soon as the work it
        # cannot interrupt has finished, instead of at the next stage.
        _raise_if_cancelled(job_id)

        _duplicates_removed = 0
        main_res = search_results[0]
        if isinstance(main_res, BaseException):
            raise main_res
        articles, expanded_terms, total_hits = main_res
        record.search_terms_used = expanded_terms
        # One RetrievalSpec per issued arm, stamped with the hash of its identity
        # fields, so two runs of the same settings are recognisably the same
        # search and a changed window, type filter or ceiling is visible (R-05).
        from backend.retrieval.spec import (
            SOURCE_BP_RELAXED, SOURCE_COUNTER, SOURCE_MAIN, axis_source, spec_from_resolved,
        )
        record.retrieval_specs.append(spec_from_resolved(
            _resolved_main, source=SOURCE_MAIN, epmc_total_hit_count=total_hits))
        if record.run_fingerprint is not None:
            record.run_fingerprint.resolved_query = _resolved_main.get("query")
            record.run_fingerprint.resolved_date_range = _resolved_main.get("date_filter")
        progress(f"Retrieved {len(articles)} articles (EPMC reported {total_hits} total hits).")

        # Merge the secondary passes, de-duplicating against everything kept so far.
        # Axis-pass PMCIDs are tracked so they can be guaranteed a share of the
        # full-text budget below — a paper retrieved for the applicability axes is of
        # no use if the main pool exhausts the budget before it is ever read.
        axis_pmcids: set[str] = set()
        bp_pmcids: set[str] = set()
        counter_pmcids: set[str] = set()
        for _pi, ((_label, _q, _n, _d), _res) in enumerate(
                zip(_passes[1:], search_results[1:]), start=1):
            if isinstance(_res, BaseException):
                progress(f"  ⚠ {_label} search skipped ({_res}).")
                record.degradations.append(
                    f"The {_label} retrieval pass failed and contributed no sources."
                )
                continue
            _arts, _terms, _hits = _res
            # Recorded for every arm that was ISSUED, whether or not it
            # contributed a source after de-duplication: what was searched is a
            # different question from what survived the merge.
            record.retrieval_specs.append(spec_from_resolved(
                _resolved[_pi],
                source=(SOURCE_BP_RELAXED
                        if _label == "biological_plausibility_relaxed"
                        else SOURCE_COUNTER if _label == "counter"
                        else axis_source(_label)),
                epmc_total_hit_count=_hits,
            ))
            seen = {a.pmcid for a in articles if a.pmcid}
            merged = [a for a in _arts if a.pmcid and a.pmcid not in seen]
            if _label == "quantitative_understanding":
                # Capped on its OWN budget, applied where the pass ADMITS papers
                # rather than downstream. Sharing MAX_FULL_TEXT would let a pass
                # that finds papers carrying a BMD displace the mechanism papers
                # the plausibility axis depends on, which would trade one axis's
                # evidence for another's.
                _quant_cap = int(get_cap("MAX_QUANT_FULL_TEXT"))
                if len(merged) > _quant_cap:
                    progress(
                        f"  Quantitative pass: {len(merged)} new source(s) found, "
                        f"admitting the top {_quant_cap} (MAX_QUANT_FULL_TEXT)."
                    )
                    merged = merged[:_quant_cap]
            if _label == "counter":
                # Bounded by its share of MAX_FULL_TEXT, so the pass cannot enlarge
                # the corpus beyond the configured cap.
                from backend.retrieval.fulltext import counter_slots
                merged = merged[:counter_slots(eff_max_full_text)]
            if not merged:
                progress(f"  {_label}: no additional sources.")
                continue
            articles = articles + merged
            # PRISMA "identified" counts RECORDS IDENTIFIED BY SEARCHING, so a
            # secondary pass contributes its own hit count — not the number of
            # articles that survived de-duplication against the main pool. Adding
            # len(merged) mixed a hitCount with a retrieved-article count and made
            # the box mean neither. Duplicates removed are their own PRISMA box,
            # recorded below.
            total_hits = total_hits + int(_hits or 0)
            _duplicates_removed += max(0, len(_arts) - len(merged))
            if _label == "biological_plausibility_relaxed":
                bp_pmcids.update(a.pmcid for a in merged)
                progress(f"  +{len(merged)} older biological-plausibility source(s) merged.")
            elif _label == "counter":
                counter_pmcids.update(a.pmcid for a in merged)
                progress(f"  +{len(merged)} source(s) from the counter-evidence pass.")
            else:
                axis_pmcids.update(a.pmcid for a in merged)
                progress(f"  +{len(merged)} source(s) from the {_label} pass.")
            if _label == "quantitative_understanding":
                record.prisma_counts["quantitative_pass_sources"] = len(merged)

        # Store metadata for all candidate articles
        record.articles_metadata = [
            {
                "pmcid": a.pmcid, "pmid": a.pmid, "title": a.title,
                "authors": a.authors, "journal": a.journal,
                "year": a.year, "doi": a.doi,
                "apa7": a.apa7_citation(),
                "pub_types": a.pub_types,
                "licence": a.licence.value, "licence_url": a.licence_url,
            }
            for a in articles if a.pmcid
        ]

        # ── Step 2: fetch full texts with backfill ─────────────────────
        # Walk the relevance-ranked candidate pool and keep fetching until we reach
        # eff_max_full_text successful full texts (or the pool is exhausted). On a 404
        # we log the miss and pull the NEXT ranked paper — so a run isn't silently left
        # short of its configured full-text count by missing OA XML.
        target_ft = eff_max_full_text
        candidates = [a for a in articles if a.pmcid]
        # Honour the "reviews excluded" pub-type filter at the EVIDENCE level too:
        # Europe PMC's search-time PUB_TYPE and a paper's full pubTypeList can disagree
        # (a guideline/review can slip through tagged "research-article"). When the
        # selected types exclude reviews, drop candidates whose authoritative pubtype
        # resolves to a review / guideline / meta-analysis / systematic-review kind, so
        # they are never fetched, grounded, or scanned for applicability.
        # F6: review-precedence post-filter (wired here, in the live /evaluate path).
        # When the pub-type filter excludes reviews, reviews/guidelines/meta-analyses are
        # dropped from the candidate pool BEFORE full-text fetch, so biological
        # plausibility rests on the primary literature (see the REVIEW PRECEDENCE note in
        # assessor._build_context / _SYSTEM_INSTRUCTION).
        from backend.retrieval.epmc import reviews_selected, is_review_source
        if eff_article_types and not reviews_selected(eff_article_types):
            _kept, _dropped = [], 0
            for _a in candidates:
                if is_review_source(getattr(_a, "pub_types", None)):
                    _dropped += 1
                else:
                    _kept.append(_a)
            candidates = _kept
            if _dropped:
                progress(f"  Excluded {_dropped} review/guideline source(s) \u2014 reviews not selected in the pub-type filter.")
                record.prisma_excluded["review_excluded"] = record.prisma_excluded.get("review_excluded", 0) + _dropped
                record.prisma_exclusion_reasons.setdefault(
                    "review_excluded",
                    "Review / guideline / meta-analysis source excluded by the pub-type filter (reviews not selected).",
                )
        # ── No title/abstract screening ───────────────────────────────
        # An LLM screen used to stand here and decide how many papers the run
        # would read. It was the binding constraint on every assessment: asked
        # to pick "the N most likely" while also told to exclude anything
        # tangential, it returned far fewer than the configured full-text count
        # (42 of 150 on KER 972, against a cap of 60), so MAX_FULL_TEXT was a
        # ceiling the run could not reach and the size of the evidence base was
        # set by an unconstrained model judgement rather than by configuration.
        # It was removed rather than tuned: the fetch already walks a
        # relevance-ranked pool and stops at the cap, which bounds the corpus by
        # a number the user set. The pool is NOT screened for relevance now, and
        # the record says so below rather than letting the PRISMA flow imply a
        # screening step that did not happen.
        _axis_candidates = [a for a in candidates if a.pmcid in axis_pmcids]
        _bp_candidates = [a for a in candidates
                          if a.pmcid in bp_pmcids and a.pmcid not in axis_pmcids]
        _counter_candidates = [a for a in candidates if a.pmcid in counter_pmcids]
        _main_candidates = [a for a in candidates
                            if a.pmcid not in axis_pmcids and a.pmcid not in bp_pmcids
                            and a.pmcid not in counter_pmcids]
        progress(
            f"No abstract screening: all {len(candidates)} retrieved candidate(s) are "
            f"eligible for full-text retrieval (the full-text cap bounds the corpus)."
        )
        record.prisma_exclusion_reasons.setdefault(
            "no_abstract_screening",
            "No title/abstract screening was applied: every retrieved candidate was "
            "eligible for full-text retrieval. The pool was bounded by Europe PMC "
            "relevance rank and the full-text cap, not by a relevance judgement on "
            "the abstracts.",
        )

        # Everything retrieved enters full-text retrieval: with no screening step
        # the "screened" phase of the funnel is the whole candidate pool.
        record.prisma_counts["abstract_screened"] = (
            len(_main_candidates) + len(_axis_candidates) + len(_bp_candidates)
            + len(_counter_candidates)
        )

        # Guarantee every secondary pass a share of the full-text budget. Appending a
        # pass behind the main pool is the same as not running it: the fetch walks
        # from rank 0 and stops at target_ft successes, so a source merged at index
        # 150 is never fetched, chunked or grounded while the log says the pass ran.
        # Axis passes get 25% of the budget and the date-relaxed biological-plausibility
        # pass 20%, taken from the head of their own ranked lists.
        # The ordering itself lives in backend.retrieval.fulltext so it can be
        # tested against a realistic pool (R-13) instead of only inside a running
        # job, and so the same call returns the per-paper search-arm tags the
        # corpus manifest records.
        from backend.retrieval.fulltext import reserve_secondary_slots
        candidates, _candidate_sources = reserve_secondary_slots(
            _main_candidates, _axis_candidates, _bp_candidates, target_ft,
            progress=progress, counter_candidates=_counter_candidates,
        )

        step("search", "done")
        step("fulltext")
        progress(f"Fetching up to {target_ft} full texts (backfilling past any 404s)…")
        epmc = EpmcClient(cache=_job_cache(job_id))
        chunker = JatsChunker()
        all_paragraphs = []
        fetched = 0
        attempted = 0
        ft_404 = 0
        backfilled = 0
        consecutive_unavailable = 0
        from backend.retrieval.fulltext import fetch_full_texts
        _raise_if_cancelled(job_id)
        _ftres = await fetch_full_texts(
            candidates, epmc, chunker, target_ft, progress=progress,
            concurrency=int(os.environ.get("FETCH_CONCURRENCY", "8")),
            cancel_check=lambda: _cancelled(job_id),
        )
        all_paragraphs = _ftres.paragraphs
        # QL-4: where the article text states a stricter licence than the search
        # metadata, quotes are stamped with the stricter one.
        from backend.retrieval.licence import restrict_metadata
        restrict_metadata(record.articles_metadata, epmc.text_licences)
        record.pmcids_retrieved.extend(_ftres.pmcids_retrieved)
        # Pin the corpus as soon as it is known. The fingerprint captured at run
        # start cannot carry this: retrieval is relevance-ranked, so the corpus is
        # a result of the run, not a setting of it — and it is the thing that most
        # often differs between two runs whose configuration is identical.
        record.corpus_digest.update(_ftres.body_digests)
        # Which papers the fetch could not deliver, and why — per paper, not as a
        # count. The counts alone cannot distinguish a record Europe PMC holds no
        # body for from one the walk simply never reached.
        from backend.assessment import failure_ledger as _ledger
        for _pmcid, (_kind, _detail) in (_ftres.failures or {}).items():
            _ledger.record_failure(record, stage="fulltext", target=_pmcid,
                                   kind=_kind, message=_detail)
        # The corpus, pinned per candidate: which arm found it, where its full
        # text got to, and the content address of the body that was chunked
        # (R-05). Written before the assessment runs, so a job that fails later
        # still leaves a readable account of what it had retrieved.
        from backend.retrieval.fulltext import build_manifest_rows
        try:
            _manifest_rows = build_manifest_rows(candidates, _ftres, _candidate_sources)
            _store.save_corpus_manifest(eval_id, _manifest_rows)
            progress(
                f"Corpus manifest: {len(_manifest_rows)} candidate(s) recorded "
                f"({sum(1 for r in _manifest_rows if r['fulltext_status'] == 'retrieved')} "
                "with a retrieved full text)."
            )
        except Exception as _mexc:   # noqa: BLE001 — provenance must not fail a run
            log.warning("corpus manifest not written for %s: %s", eval_id, _mexc)
        _queued_pmcids = [getattr(c, "pmcid", str(c)) for c in candidates]
        if record.run_fingerprint is not None:
            from backend.assessment.run_provenance import capture_corpus_hash
            record.run_fingerprint.corpus_hash = capture_corpus_hash(record.pmcids_retrieved)
        # The fetch funnel, recorded rather than inferred: how many papers were
        # queued, how many were asked for, and why each miss missed. Without
        # these a report can only guess at what limited the run.
        record.prisma_counts.update({
            "fulltext_queued": len(candidates),
            "fulltext_attempted": _ftres.attempted,
            "fulltext_404": _ftres.ft_404,
            "fulltext_unrenderable": _ftres.ft_unrenderable,
            # Papers whose text came from NCBI PMC because Europe PMC would not
            # serve it. Informational: these papers are in the corpus.
            "fulltext_pmc_fallback": _ftres.ft_pmc_fallback,
        })
        fetched, attempted, ft_404, backfilled = (
            _ftres.fetched, _ftres.attempted, _ftres.ft_404, _ftres.backfilled)
        ft_unrenderable = _ftres.ft_unrenderable

        if ft_404 or ft_unrenderable:
            # Two different misses, reported as two: a 404 is a paper with no
            # open-access full text, a 500 is a paper Europe PMC holds no
            # servable full text for. Both are backfilled from the ranked pool.
            _missed = []
            if ft_404:
                _missed.append(f"{ft_404} ranked paper(s) had no OA full text (404)")
            if ft_unrenderable:
                _missed.append(
                    f"{ft_unrenderable} returned a full-text source server error (500, "
                    "no servable full text)"
                )
            record.prisma_exclusion_reasons["fulltext_404_backfilled"] = (
                "; ".join(_missed)
                + f"; {backfilled} replaced by the next-ranked paper to reach the "
                  "full-text count."
            )
            progress(
                f"Full-text backfill: {fetched}/{target_ft} retrieved after {attempted} attempts "
                f"({ft_404} 404s, {ft_unrenderable} server errors, {backfilled} backfilled)."
            )

        step("fulltext", "done")
        step("assess")
        progress(f"Indexed {len(all_paragraphs)} paragraphs from {fetched} full texts. Running assessment…")
        ps = PassageStore(all_paragraphs)
        diagnostics = GroundingDiagnosticsSession(eval_id)

        # ── Statement bank as an evidence source (alongside Europe PMC) ──
        # Reuse prior grounded statements from mechanistically-similar KERs
        # (validated preferred, non-validated flagged). Best-effort.
        seed_statements: list = []
        # The bank query reads across every project's statements and is the last
        # thing before assess(); a cancelled run has no use for its result.
        _raise_if_cancelled(job_id)
        try:
            if not getattr(req, "use_statement_bank", True):
                progress("Statement bank disabled for this run — assessing only from freshly retrieved literature.")
            elif get_flag("BANK_REUSE_ENABLED") and get_cap("MAX_BANK_REUSE") > 0:
                from backend.assessment.statement_bank import gather_bank_evidence
                progress("Consulting the statement bank for reusable prior evidence…")
                seed_statements = await asyncio.to_thread(
                    gather_bank_evidence,
                    _store, record, limit=get_cap("MAX_BANK_REUSE"), progress_cb=progress,
                )
        except Exception as _bexc:  # noqa: BLE001 — reuse must never fail a run
            log.warning("statement-bank reuse skipped (non-fatal): %s", _bexc)

        # Seed the retrieval-side PRISMA counts BEFORE assess() so the deterministic
        # Evidence Collection Strategy topic (built inside run_topics during assess)
        # renders the real numbers rather than zeros. populate_prisma_counts() after
        # assess() fills the statement counts + exclusions for the PRISMA table.
        from backend.store.prisma_compat import PRISMA_SCHEMA_VERSION
        record.prisma_schema_version = PRISMA_SCHEMA_VERSION
        record.prisma_counts.update({
            # Records identified by searching, summed across the passes. Overlapping
            # records are counted once per pass here and removed at the next box,
            # which is the PRISMA convention.
            "identified": int(total_hits or len(articles)),
            "duplicates_removed": int(_duplicates_removed),
            "after_date_oa_filter": len(articles),
            "screened": int(attempted),
            "fulltext_retrieved": int(fetched),
        })
        from backend.api.settings_mgr import get_model
        assessor = KERAssessor(
            api_key=_llm_api_key(), passage_store=ps,
            extraction_model=get_model("extraction"), verdict_model=get_model("verdict"),
            paper_store=_store,
        )
        # The longest stage by far (extraction + every topic + the verdicts), and
        # fully synchronous: it must not run on the event loop, or nothing else —
        # including the cancel request and the progress stream — can be served.
        _raise_if_cancelled(job_id)
        record = await asyncio.to_thread(
            assessor.assess,
            record,
            progress_cb=progress,
            cancel_check=lambda: _cancelled(job_id),
            diagnostics=diagnostics,
            seed_statements=seed_statements,
        )
        # assess() returns quietly when cancelled: stop here, save nothing.
        _raise_if_cancelled(job_id)

        # Save diagnostics. The grounding rate is NOT taken from the diagnostics
        # session: its counter is only reached on a span check, so the two largest
        # exits from the funnel — a full per-axis cap and a duplicate span — never
        # incremented it, and the rate read 100% on runs that discarded 42.7% of
        # proposals. The assessor sets record.grounding_acceptance_rate to the span
        # verification rate it actually measured, and record.grounding_funnel
        # carries every other exit as its own count.
        diagnostics.save()
        # What the counter-intent pass came to, recorded whatever it found: an empty
        # pass is the finding "searched, found none", not an absence of a search.
        if _counter_q:
            from backend.retrieval.counter_search import (
                count_counter_findings, counter_pass_finding,
            )
            _n_counter = len(counter_pmcids & set(record.pmcids_retrieved))
            _n_contra = count_counter_findings(record.statements, counter_pmcids)
            record.prisma_counts["counter_pass_sources"] = _n_counter
            record.prisma_counts["counter_pass_contradictions"] = _n_contra
            record.prisma_exclusion_reasons["counter_pass"] = counter_pass_finding(
                _n_counter, _n_contra)
            progress(record.prisma_exclusion_reasons["counter_pass"])
        if record.grounding_funnel is not None:
            progress(record.grounding_funnel.sentence())
            _svr = record.grounding_funnel.span_verification_rate
            if _svr is not None:
                progress(
                    f"Span verification rate: {_svr:.1%} of checked spans verified. "
                    f"This is NOT a measure of how much proposed evidence survived — "
                    f"see the funnel above for that."
                )

        if not record.statements:
            progress(
                "⚠ WARNING: No grounded statements were produced. "
                "The model may have been too small or the context too large. "
                "Try a larger model for the extraction stage in Settings."
            )

        # ── PRISMA accounting ─────────────────────────────────────────────
        # ``screened`` = papers actually attempted for full-text retrieval (includes
        # backfill attempts past the initial top-N), so the fulltext-unavailable delta
        # reflects the 404s we walked past.
        from backend.synthesis.prisma import populate_prisma_counts
        populate_prisma_counts(
            record,
            identified=total_hits or len(articles),
            articles=articles,
            screened=attempted,
            fulltext_retrieved=fetched,
        )

        # Everything the run had to do differently from its configuration, read off
        # the finalised counts. Only differences the numbers actually show are
        # reported — a list that fills with non-events stops being read.
        from backend.assessment.run_provenance import detect_cap_degradations
        detect_cap_degradations(record)
        for _d in record.degradations:
            progress(f"  degraded: {_d}")

        # What the run actually read, and which papers it did not. A partial run
        # renders and may export a report, but never a submission proposal; the unread
        # set is always listed, with enough detail to be judged by hand, because a
        # count of unread papers cannot be judged at all.
        _threshold = float(os.environ.get("PARTIAL_RUN_THRESHOLD", "0.05") or 0.05)
        record.unread_papers = _ledger.build_unread_papers(
            record, queued_pmcids=_queued_pmcids)
        _comp = _ledger.compute_completeness(
            record, queued=len(_queued_pmcids), threshold_fraction=_threshold)
        progress(_ledger.completeness_sentence(record))
        if _comp.partial:
            progress(
                f"  \u26a0 This run is PARTIAL: {_comp.unread} of {_comp.queued} queued "
                f"paper(s) were not read ({_comp.fraction_unread:.0%}, threshold "
                f"{_threshold:.0%}). It can be reported, and not exported as a "
                f"submission proposal until the outstanding papers are retried or the run "
                f"is accepted as complete."
            )
        for _u in record.unread_papers[:20]:
            progress(f"  unread [{_u.kind}] {_u.pmcid}: {(_u.title or '(title unavailable)')[:90]}")

        # Coverage audit: how many records the same question reaches in PubMed,
        # against how many Ponder could ground in. Counts only — no PubMed record
        # text is retrieved, nothing enters the passage store, and no rating moves.
        # A failed audit is recorded as a failure, never as a zero.
        try:
            # A cancelled run does not need a coverage audit: it issues further
            # PubMed requests after the user has already asked Ponder to stop,
            # which is the behaviour that made a stopped run look alive.
            _raise_if_cancelled(job_id)
            from backend.retrieval.pubmed_coverage import audit_coverage
            record.pubmed_coverage = await asyncio.to_thread(
                audit_coverage, record, (record.topic_queries or {}).get("search", ""),
            )
            _cov = record.pubmed_coverage
            if _cov.identified is not None:
                progress(
                    f"Coverage: PubMed reaches {_cov.identified} record(s) for this question; "
                    f"{_cov.oa_full_text_available or 0} were available as open-access full "
                    f"text and {_cov.assessed or 0} were read."
                )
            elif _cov.error:
                progress(f"Coverage audit unavailable: {_cov.error}")
        except JobCancelled:
            raise
        except Exception as exc:   # noqa: BLE001 — the audit never fails a run
            log.warning("coverage audit skipped: %s", exc)

        # F5: the Evidence Collection Strategy topic is first built inside assess()
        # — before populate_prisma_counts() above finalises record.prisma_counts — so
        # its identified / full-text / grounded numbers could disagree with the PRISMA
        # table. Rebuild it now so every count renders from the single, finalised
        # prisma_counts source.
        if "evidence_strategy" in record.topic_results:
            from backend.assessment.topic_engine import _evidence_strategy_topic
            record.topic_results["evidence_strategy"] = _evidence_strategy_topic(record, None)

        record.progress_log = _progress_log
        # Into the project the run was started from, not the Legacy default:
        # work saved outside the caller's projects is work they cannot reopen.
        _started = _jobs.get(job_id, {}).get("started_at")
        if _started:
            record.duration_seconds = round(time.time() - _started, 1)
        _store.save_evaluation(record, project_id=_jobs.get(job_id, {}).get("project_id"))
        # One claim, many papers: match the stored statements to the claims already
        # held. Needs the rows in the store, never fails the run (statement engine P7).
        await asyncio.to_thread(assessor.match_claims, _store, record.id, progress)
        step("assess", "done")
        step("done", "done")
        _jobs[job_id]["status"] = "done"
        _jobs[job_id]["evaluation_id"] = eval_id
        progress(f"Done. Evaluation ID: {eval_id}")

    except EpmcUnavailable as exc:
        # Persistent Europe PMC 503/timeout — a user-facing "source temporarily
        # unavailable" state, not an uncaught RetryError that kills the job.
        log.warning("Job %s: Europe PMC unavailable: %s", job_id, exc)
        _jobs[job_id]["status"] = "error"
        _jobs[job_id]["error"] = (
            "Source temporarily unavailable: the full-text source did not respond after "
            "several retries. No evaluation was produced — please retry in a few minutes."
        )
        progress("⚠ Source temporarily unavailable (full-text source). Retry shortly.")
    except JobCancelled:
        _jobs[job_id]["status"] = "cancelled"
        _jobs[job_id]["progress"].append("⛔ Stopped — no further model or retrieval calls were made.")
        log.info("job %s cancelled by the user", job_id)
        return

    except Exception as exc:
        log.exception("Job %s failed", job_id)
        _jobs[job_id]["status"] = "error"
        _jobs[job_id]["error"] = str(exc)
