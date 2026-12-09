"""Authentication and authorisation for the API.

Two surfaces: the ``/auth`` routes a browser talks to, and the dependencies every
other route uses to find out who is calling and what they may do.

The guiding rule is that the interface is a convenience and never the
enforcement. A control hidden in the SPA is a courtesy to the reader; the
refusal has to happen here, because anything else is a lock on the inside of
the door.
"""
from __future__ import annotations

import logging
from fastapi import Depends, Header, HTTPException, Request
from pydantic import BaseModel

from backend.api.caller_key import (
    CURRENT_API_KEY,
    CURRENT_MODEL,
    CURRENT_PRESET,
    effective_api_key,
    effective_model,
    effective_preset,
)
from backend.store import accounts as acc

log = logging.getLogger(__name__)


class RegisterRequest(BaseModel):
    name: str
    email: str
    password: str
    affiliation: str = ""


class LoginRequest(BaseModel):
    email: str
    password: str
    #: Supplied per login by a normal user. Held for the session only unless
    #: ``remember_api_key`` is set, which is the user's decision to make.
    api_key: str | None = None
    remember_api_key: bool = False


class PasswordChange(BaseModel):
    current_password: str
    new_password: str


_MIN_PASSWORD = 8


def _public_user(row: dict, *, include_key_flag: bool = True) -> dict:
    """A user as the API may return them.

    Built by naming the fields that may leave the server rather than by deleting
    the ones that may not: a field added to the table later is then excluded by
    default instead of leaking until somebody notices. The API key is never
    included in any form, for anyone, including an admin — only whether one is
    set.
    """
    out = {
        "id": row["id"],
        "name": row["name"],
        "email": row["email"],
        "affiliation": row.get("affiliation") or "",
        "role": row["role"],
        "must_change_password": bool(row.get("must_change_password")),
        # The model this user's runs use; empty means the installation default.
        "preferred_model": row.get("preferred_model") or "",
        # The breadth of their runs: fast | balanced | thorough, or "" for the
        # installation's caps.
        "preferred_preset": row.get("preferred_preset") or "",
        "created_at": row.get("created_at"),
        "disabled": bool(row.get("disabled")),
    }
    if include_key_flag:
        out["has_saved_api_key"] = bool(row.get("api_key_encrypted"))
    return out


_RANK = {acc.FULL: 3, acc.CURATOR: 2, acc.READ_ONLY: 1}


def rights_held(store, caller, project_ids) -> list[str]:
    """Every rights level the caller holds across the projects holding this work.

    Access is decided on all of them together (``Caller.may`` takes the list):
    with an editable matrix the levels need not nest, so the top-ranked one
    alone can lack something a lower one in another sharing project grants.
    """
    out: list[str] = []
    for pid in project_ids or []:
        r = store.rights_for(caller.user_id, pid)
        if r and r not in out:
            out.append(r)
    return out


def refusal_detail(capability: str, rights: str | None, matrix: dict) -> str:
    """Why a member was refused, stated against the matrix in force.

    The hints used to be fixed sentences written for the shipped defaults
    ("reserved for full access"), which an edited matrix can make false."""
    who = acc.holders(matrix, capability)
    level = acc.RIGHTS_LABEL.get(rights or "", rights or "none")
    if who:
        need = (f"this installation grants it to: {', '.join(who)}"
                + (" (and to system administrators)."))
    else:
        need = "no project rights level holds it; only a system administrator can do it."
    return (f"Your access to this project is ‘{level}’, which does not "
            f"permit this action — {need}")


def best_rights(store, caller, project_ids) -> str | None:
    """The caller's strongest rights across the projects holding this work.

    An assessment can be shared into several projects, and the same person
    can hold different rights in each. The strongest wins: being read-only in
    a project something was shared INTO cannot take away the full access you
    already hold in the project it came from.

    Module level deliberately. The route dependency and the policy middleware
    both decide access and must decide it the same way; two copies in two
    scopes is how they stop agreeing.
    """
    best = None
    for pid in project_ids or []:
        r = store.rights_for(caller.user_id, pid)
        if r and (best is None or _RANK.get(r, 0) > _RANK.get(best, 0)):
            best = r
    return best


def make_auth(store):
    """Build the auth router and dependencies against one store instance."""
    from fastapi import APIRouter

    router = APIRouter(prefix="/auth", tags=["auth"])

    # ── who is calling ────────────────────────────────────────────────────────

    def current_caller(request: Request,
                       authorization: str | None = Header(default=None)) -> acc.Caller:
        # When PONDER_AUTH=off the middleware has already put a local admin on
        # request.state and no Authorization header exists. Re-deriving the
        # caller from the header here would 401 every route that declares this
        # dependency — the whole /admin surface — while the middleware waved
        # the same request through, so the two must read the same answer.
        pre = getattr(request.state, "caller", None)
        if pre is not None:
            return pre
        """Resolve the bearer token to a caller, or refuse.

        401 for an absent or dead session, never 403: the caller is not
        forbidden from the resource, they are unidentified, and conflating the
        two is what makes an expired session look like a permissions bug.
        """
        token = ""
        if authorization and authorization.lower().startswith("bearer "):
            token = authorization[7:].strip()
        if not token:
            raise HTTPException(401, "Sign in to continue.")
        sess = store.get_session(token)
        if not sess:
            raise HTTPException(401, "Your session has expired. Sign in again.")
        user = store.get_user(sess["user_id"])
        if not user or user.get("disabled"):
            store.close_session(token)
            raise HTTPException(401, "This account is no longer active.")
        return acc.Caller(
            user_id=user["id"], email=user["email"], name=user["name"],
            role=user["role"], session_token=token,
            must_change_password=bool(user.get("must_change_password")),
        )

    def require_admin(caller: acc.Caller = Depends(current_caller)) -> acc.Caller:
        if not caller.is_admin:
            raise HTTPException(403, "This action is restricted to administrators.")
        return caller

    def requires(capability: str):
        """Dependency factory: the caller must hold ``capability`` on a project.

        The project is taken from the path where the route names one, and from
        the evaluation otherwise — so a route addressing an evaluation cannot
        forget to resolve which project it belongs to.
        """
        def _dep(
            eval_id: str | None = None,
            project_id: str | None = None,
            caller: acc.Caller = Depends(current_caller),
        ) -> acc.Caller:
            pids = [project_id] if project_id else []
            if not pids and eval_id:
                pids = store.projects_of_evaluation(eval_id)
                if not pids:
                    # Indistinguishable from "not yours": an id that returns 404
                    # for a stranger and 403 for a member is an existence oracle.
                    raise HTTPException(404, "Evaluation not found")
            rights = best_rights(store, caller, pids)
            matrix = store.capability_matrix()
            if not caller.may(capability, rights_held(store, caller, pids), matrix):
                if rights is None and not caller.is_admin:
                    raise HTTPException(404, "Evaluation not found")
                raise HTTPException(403, refusal_detail(capability, rights, matrix))
            return caller
        return _dep

    # ── routes ────────────────────────────────────────────────────────────────

    @router.post("/register")
    async def register(req: RegisterRequest,
                       caller: acc.Caller = Depends(require_admin)):
        """Create an account. ADMIN ONLY — registration is by invitation.

        Open registration on a tool holding unpublished assessments means anyone
        who reaches the URL can create an account, and an account with no
        project is still an account that can enumerate the login surface. The
        admin creates the user and tells them the password out of band; it is
        flagged for change at first login, so the admin never keeps a working
        credential for someone else's account.
        """
        if len(req.password or "") < _MIN_PASSWORD:
            raise HTTPException(
                400, f"Choose a password of at least {_MIN_PASSWORD} characters.")
        try:
            user = store.create_user(
                name=req.name, email=req.email, password=req.password,
                affiliation=req.affiliation,
            )
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        store.conn.execute(
            "UPDATE users SET must_change_password=TRUE WHERE id=?", [user["id"]])
        log.info("admin %s created account %s", caller.email, user["email"])
        return _public_user(store.get_user(user["id"]))

    @router.get("/mode")
    async def mode():
        """Whether this installation is enforcing authentication.

        The SPA cannot discover this by probing: with enforcement off every
        request succeeds without a token, so a sign-in screen would ask for a
        credential that is not checked, and with it on every request 401s,
        which looks identical to a backend that is down. One honest answer,
        public because it reveals nothing a visitor cannot infer in one click.
        """
        import os
        raw = (os.getenv("PONDER_AUTH") or "on").strip().lower()
        enabled = raw not in ("off", "0", "false", "no")
        return {"auth_enabled": enabled,
                "note": ("Authentication is disabled; every request runs as a "
                         "local administrator." if not enabled else "")}

    @router.post("/login")
    async def login(req: LoginRequest):
        user = store.get_user_by_email(req.email)
        ok = bool(user) and not user.get("disabled") and acc.verify_password(
            req.password or "", user["password_hash"], user["password_salt"],
            user["password_params"])
        if not ok:
            # One message for both causes. Distinguishing them turns the login
            # form into a way to discover which addresses have accounts.
            raise HTTPException(401, "Email or password is incorrect.")
        key = (req.api_key or "").strip()
        if key and req.remember_api_key:
            store.conn.execute("UPDATE users SET api_key_encrypted=? WHERE id=?",
                               [acc.encrypt_key(key), user["id"]])
            ephemeral = None
        else:
            ephemeral = key or None
        token = store.open_session(user["id"], api_key=ephemeral)
        return {"token": token, "user": _public_user(store.get_user(user["id"]))}

    @router.post("/logout")
    async def logout(caller: acc.Caller = Depends(current_caller)):
        store.close_session(caller.session_token)
        return {"ok": True}

    @router.get("/me")
    async def me(caller: acc.Caller = Depends(current_caller)):
        return _public_user(store.get_user(caller.user_id))

    @router.post("/password")
    async def change_password(
        req: PasswordChange,
        caller: acc.Caller = Depends(current_caller),
    ):
        user = store.get_user(caller.user_id)
        if not acc.verify_password(req.current_password or "",
                                   user["password_hash"], user["password_salt"],
                                   user["password_params"]):
            raise HTTPException(403, "Current password is incorrect.")
        if len(req.new_password or "") < _MIN_PASSWORD:
            raise HTTPException(
                400, f"Choose a password of at least {_MIN_PASSWORD} characters.")
        store.set_password(caller.user_id, req.new_password)
        return {"ok": True}

    @router.patch("/profile")
    async def update_profile(payload: dict,
                             caller: acc.Caller = Depends(current_caller)):
        """Your own name, affiliation and model. Not anyone else's.

        Every user may edit these: they are their own details and their own
        spend. The email is NOT here — it is the login handle, and changing it
        is the system administrator's to do, so a mistyped address cannot lock
        someone out of their own account with nobody able to help.
        """
        from backend.llm_provider import PROVIDER_MODEL_CHOICES, active_provider

        for field in ("name", "affiliation"):
            if field in payload:
                value = str(payload[field] or "").strip()
                if field == "name" and not value:
                    raise HTTPException(400, "A name is required.")
                store.conn.execute(f"UPDATE users SET {field}=? WHERE id=?",
                                   [value, caller.user_id])

        if "preferred_preset" in payload:
            from backend.api.settings_mgr import PRESETS
            preset = str(payload["preferred_preset"] or "").strip().lower()
            if preset and preset not in PRESETS:
                raise HTTPException(
                    400, f"Choose one of: {', '.join(sorted(PRESETS))}. An "
                         f"empty value means the installation's own caps.")
            store.conn.execute("UPDATE users SET preferred_preset=? WHERE id=?",
                               [preset or None, caller.user_id])

        if "preferred_model" in payload:
            model = str(payload["preferred_model"] or "").strip()
            allowed = PROVIDER_MODEL_CHOICES.get(active_provider(), [])
            if model and model not in allowed:
                raise HTTPException(
                    400, f"Choose one of: {', '.join(allowed)}. An empty value "
                         f"means the installation default.")
            store.conn.execute("UPDATE users SET preferred_model=? WHERE id=?",
                               [model or None, caller.user_id])
        return _public_user(store.get_user(caller.user_id))

    @router.post("/stream-ticket")
    async def stream_ticket(caller: acc.Caller = Depends(current_caller)):
        """A short-lived credential for opening a progress stream.

        EventSource takes a URL and nothing else — no headers — so a stream
        cannot carry the session token the way every other request does. This
        hands out a separate, purpose-scoped credential that expires in
        minutes, so the value that necessarily ends up in the access log is
        not the one that opens the whole account.
        """
        return {"ticket": store.create_stream_ticket(caller.user_id),
                "expires_in_minutes": acc.STREAM_TICKET_MINUTES}

    @router.get("/models")
    async def models():
        """The models a user may choose between, and the default."""
        from backend.api.settings_mgr import get_model
        from backend.llm_provider import PROVIDER_MODEL_CHOICES, active_provider
        choices = PROVIDER_MODEL_CHOICES.get(active_provider(), [])
        from backend.api.settings_mgr import PRESETS
        return {"choices": choices,
                "installation_default": get_model("verdict"),
                "presets": {name: bundle for name, bundle in PRESETS.items()},
                "note": ("The extraction stage always runs on a cheaper model "
                         "regardless of this choice: that loop is mechanical "
                         "and a reasoning-tier model costs more without "
                         "reading better.")}

    @router.post("/api-key")
    async def set_api_key(
        payload: dict,
        caller: acc.Caller = Depends(current_caller),
    ):
        """Set or clear the caller's key, for this session or persistently."""
        key = str(payload.get("api_key") or "").strip()
        remember = bool(payload.get("remember"))
        if not key:
            store.conn.execute("UPDATE users SET api_key_encrypted=NULL WHERE id=?",
                               [caller.user_id])
            store.conn.execute(
                "UPDATE sessions SET api_key_ephemeral=NULL WHERE token=?",
                [caller.session_token])
            return {"ok": True, "stored": False}
        if remember:
            store.conn.execute("UPDATE users SET api_key_encrypted=? WHERE id=?",
                               [acc.encrypt_key(key), caller.user_id])
            store.conn.execute(
                "UPDATE sessions SET api_key_ephemeral=NULL WHERE token=?",
                [caller.session_token])
        else:
            store.conn.execute(
                "UPDATE sessions SET api_key_ephemeral=? WHERE token=?",
                [key, caller.session_token])
        return {"ok": True, "stored": bool(remember)}

    return router, current_caller, require_admin, requires, _public_user


def install_policy_middleware(app, store):
    """Enforce ROUTE_POLICY on every request, default-deny.

    A middleware rather than 46 per-route dependencies because the failure mode
    of per-route guards is omission: a route added later without a decorator is
    open, and nothing complains. Here an unclassified route is refused with a
    message naming it, so the omission surfaces the first time anyone calls it.

    Where a path carries ``eval_id`` the project is resolved from the
    evaluation, so a route cannot forget to scope itself. A caller with no
    membership gets 404 rather than 403 — telling a stranger that an id exists
    but is not theirs turns the API into an existence oracle.
    """
    import os

    from fastapi.responses import JSONResponse
    from starlette.middleware.base import BaseHTTPMiddleware

    from backend.api.policy import is_exempt, policy_for, resolve_route

    # Single-user escape hatch, OFF by default. The frontend has no sign-in
    # screen yet, so enforcing would lock the only operator out of their own
    # tool. Opt-in and loud, because an auth system that can be silently
    # disabled is worse than none — nobody would know which state they were in.
    #
    # Read PER REQUEST, not once at import. This module is imported before the
    # startup hook loads .env and the saved settings, so an import-time read
    # saw only the shell environment and silently ignored the flag set
    # anywhere else — which looks exactly like the flag not working.
    _announced: dict[str, bool] = {}

    def _auth_disabled() -> bool:
        raw = (os.getenv("PONDER_AUTH") or "on").strip().lower()
        off = raw in ("off", "0", "false", "no")
        if off and not _announced.get("said"):
            _announced["said"] = True
            log.warning(
                "PONDER_AUTH=%s — authentication and project scoping are "
                "DISABLED; every request runs as the administrator. Intended "
                "for local single-user use while the sign-in screens are being "
                "built; never set this on a shared or reachable instance.", raw)
        return off

    class PolicyMiddleware(BaseHTTPMiddleware):
        async def dispatch(self, request, call_next):
            if _auth_disabled():
                # Run as the admin so handlers that read request.state.caller
                # still work and project scoping resolves to "everything".
                request.state.caller = acc.Caller(
                    user_id="local", email="local", name="Local",
                    role="admin", session_token="")
                request.state.project_id = None
                request.state.rights = acc.FULL
                return await call_next(request)
            path = request.url.path
            if request.method == "OPTIONS" or is_exempt(path):
                return await call_next(request)
            # Resolved against the router here, NOT read from scope["route"]:
            # a BaseHTTPMiddleware runs before routing, so that key is unset and
            # reading it returned None for every request — a policy that cannot
            # name the route lets everything through.
            template, params = resolve_route(app, request.scope)
            if template is None:
                # No route matched: let FastAPI produce its own 404 rather than
                # inventing an auth error for a path that does not exist.
                return await call_next(request)

            capability = policy_for(request.method, template)
            if capability is None:
                log.error("UNCLASSIFIED ROUTE %s %s — refused by default",
                          request.method, template)
                return JSONResponse(
                    status_code=500,
                    content={"detail":
                             f"Route {request.method} {template} has no entry in "
                             f"ROUTE_POLICY. Classify it before it can be served."},
                )
            if capability == "public":
                return await call_next(request)

            try:
                caller = current_caller_from(request)
            except HTTPException as exc:
                return JSONResponse(status_code=exc.status_code,
                                    content={"detail": exc.detail})

            # Runs started by this request are charged to this caller's key.
            # Set before the handler and reset after, so a key never leaks
            # into the next request handled by the same worker.
            key_token = CURRENT_API_KEY.set(
                effective_api_key(store, caller.user_id, caller.session_token))
            model_token = CURRENT_MODEL.set(
                effective_model(store, caller.user_id))
            preset_token = CURRENT_PRESET.set(
                effective_preset(store, caller.user_id))
            request.state.api_key_token = key_token

            try:
                return await self._authorised(request, call_next, caller,
                                              capability, params)
            finally:
                CURRENT_API_KEY.reset(key_token)
                CURRENT_MODEL.reset(model_token)
                CURRENT_PRESET.reset(preset_token)

        async def _authorised(self, request, call_next, caller, capability, params):
            if capability == "signed_in":
                request.state.caller = caller
                return await call_next(request)
            if capability == "admin":
                if not caller.is_admin:
                    return JSONResponse(
                        status_code=403,
                        content={"detail": "This action is restricted to "
                                           "administrators."})
                request.state.caller = caller
                return await call_next(request)

            # Project-scoped: resolve the project from the path.
            pids: list[str] = []
            if "project_id" in params:
                # A route addressing a project directly. Without this branch
                # the project stayed None, rights resolved to None, and every
                # member got a 404 on their own project.
                pids = [params["project_id"]]
            elif "eval_id" in params:
                pids = store.projects_of_evaluation(params["eval_id"])
                if not pids:
                    return JSONResponse(status_code=404,
                                        content={"detail": "Evaluation not found"})
            elif "statement_id" in params:
                entry = store.get_bank_entry(params["statement_id"])
                if entry:
                    pids = store.projects_of_evaluation(entry.get("evaluation_id"))
                if not pids:
                    return JSONResponse(status_code=404,
                                        content={"detail": "Statement not found"})
            rights = best_rights(store, caller, pids)
            matrix = store.capability_matrix()
            if not caller.may(capability, rights_held(store, caller, pids), matrix):
                if rights is None and not caller.is_admin:
                    # Not a member: the resource does not exist as far as they
                    # are concerned.
                    return JSONResponse(status_code=404,
                                        content={"detail": "Not found"})
                return JSONResponse(
                    status_code=403,
                    content={"detail": refusal_detail(capability, rights, matrix)})

            request.state.caller = caller
            request.state.project_id = pids[0] if pids else None
            request.state.rights = rights
            return await call_next(request)

    def current_caller_from(request) -> acc.Caller:
        header = request.headers.get("authorization") or ""
        token = header[7:].strip() if header.lower().startswith("bearer ") else ""
        if not token:
            # A Server-Sent Events stream cannot send a header, so it carries
            # a ticket in the query string instead. Accepted ONLY for a GET of
            # a stream endpoint: anywhere else, a credential in a URL is a
            # credential in a log for no reason.
            ticket = (request.query_params.get("ticket") or "").strip()
            if (ticket and request.method == "GET"
                    and request.url.path.endswith("/stream")):
                user_id = store.user_for_stream_ticket(ticket)
                if user_id:
                    user = store.get_user(user_id)
                    if user and not user.get("disabled"):
                        return acc.Caller(
                            user_id=user["id"], email=user["email"],
                            name=user["name"], role=user["role"],
                            session_token="",
                            must_change_password=bool(
                                user.get("must_change_password")),
                        )
                raise HTTPException(
                    401, "That stream ticket is unknown or has expired. "
                         "Reload the page to reconnect.")
            raise HTTPException(401, "Sign in to continue.")
        sess = store.get_session(token)
        if not sess:
            raise HTTPException(401, "Your session has expired. Sign in again.")
        user = store.get_user(sess["user_id"])
        if not user or user.get("disabled"):
            store.close_session(token)
            raise HTTPException(401, "This account is no longer active.")
        return acc.Caller(
            user_id=user["id"], email=user["email"], name=user["name"],
            role=user["role"], session_token=token,
            must_change_password=bool(user.get("must_change_password")),
        )

    app.add_middleware(PolicyMiddleware)
    return current_caller_from
