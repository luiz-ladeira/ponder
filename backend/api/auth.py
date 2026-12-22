"""Authentication and authorisation for the API.

Two surfaces: the ``/auth`` routes a browser talks to, and the dependencies every
other route uses to find out who is calling and what they may do.

The guiding rule is that the interface is a convenience and never the
enforcement. A control hidden in the SPA is a courtesy to the reader; the
refusal has to happen here, because anything else is a lock on the inside of
the door.
"""
from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime, timezone

from fastapi import Depends, Header, HTTPException, Request
from pydantic import BaseModel

from backend.api.caller_key import (
    CURRENT_API_KEY,
    CURRENT_MODEL,
    CURRENT_PRESET,
    CURRENT_SESSION_DIGEST,
    CURRENT_USER_ID,
    effective_api_key,
    effective_model,
    effective_preset,
)
from backend.api import throttle, visibility
from backend.store import accounts as acc


def password_signin_refused() -> bool:
    """True when this installation admits ORCID sign-in only (OD-P2-04).

    The owner's answer has two halves: development keeps the password form, a
    deployment does not. ``PONDER_ENV`` is the same switch the key-encryption
    key and the CORS origins already read, so there is one notion of "this is a
    deployment" and not three.
    """
    return (os.getenv("PONDER_ENV") or "development").strip().lower() in (
        "production", "prod", "deployment", "deploy", "live")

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


def _public_user(row: dict, *, include_key_flag: bool = True,
                 for_admin: bool = False) -> dict:
    """A user as the API may return them.

    Built by naming the fields that may leave the server rather than by deleting
    the ones that may not: a field added to the table later is then excluded by
    default instead of leaking until somebody notices. The API key is never
    included in any form, for anyone, including an admin — only whether one is
    set.
    """
    if not for_admin and not acc.is_approved(row.get("role") or ""):
        # An account awaiting or refused approval sees its own status and its
        # ORCID iD, and nothing else (owner decision). Not its memberships —
        # it has none — and not the installation's model list or settings,
        # which would tell an account that has not been admitted what it has
        # not been admitted to.
        return {
            "id": row["id"],
            "name": row["name"],
            "role": row["role"],
            "status": row["role"],
            "orcid": row.get("orcid") or "",
            "created_at": row.get("created_at"),
            "note": ("Your account is waiting for an administrator to "
                     "approve it." if row["role"] == acc.PENDING else
                     "This account was not approved for this installation."),
        }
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


def _store_session_key(store, token: str, key: str) -> None:
    """Hold a per-session provider key encrypted, bound to that session.

    It used to be written in the clear: a database file, a backup or a
    write-ahead log then held every signed-in user's provider key as text. The
    binding is the session's digest, so a value copied into another session's
    row fails to authenticate rather than charging that user's runs to this
    key.
    """
    digest = acc.token_digest(token)
    store.conn.execute(
        "UPDATE sessions SET api_key_ephemeral=? WHERE token=?",
        [acc.encrypt_secret(key, aad="session:" + digest), digest])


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


#: Path parameter -> the kind of item it names in ``project_items``. The
#: middleware resolves a project from whichever of these a route carries, so a
#: new route scoping itself needs a parameter name and nothing else.
ITEM_PARAMS: dict[str, str] = {
    "aop_eval_id": "aop_eval",
    "ke_eval_id": "ke_eval",
    "authored_id": "authored_ke",
    "authored_ker_id": "authored_ker",
}


#: Which table holds the component a path names, so its own visibility can be
#: read. Only the kinds that carry a ``visibility`` column appear here.
_COMPONENT_TABLES = {"eval_id": "evaluations",
                     "aop_eval_id": "aop_evaluations",
                     "ke_eval_id": "ke_evaluations",
                     "authored_id": "authored_entities",
                     "authored_ker_id": "authored_entities"}


def _component(store, params: dict) -> tuple[str | None, str | None]:
    """The (table, row id) of the component a path names, or (None, None).

    An AOP is addressed by its PA code as often as by its row id; the level is
    stored on the row, so the code is resolved first.
    """
    for param, table in _COMPONENT_TABLES.items():
        if param in params:
            item = params[param]
            if table == "aop_evaluations":
                from backend.store.aop_db import AopStore
                item = AopStore(store).resolve_eval_id(item)
            return table, item
    return None, None


async def _public_response(response, store):
    """What a reader without membership gets of a PUBLIC project.

    The one place the public read path is filtered: user data is removed from
    JSON and text bodies, and a body that cannot be scanned (a zip, a PDF, a
    stream) is not served.
    """
    from fastapi.responses import JSONResponse, Response
    ctype = response.headers.get("content-type", "")
    body = b"".join([chunk async for chunk in response.body_iterator])
    clean = visibility.anonymise_body(body, ctype, store.conn)
    if clean is None:
        return JSONResponse(
            status_code=403,
            content={"detail": "This format is not available on the public "
                               "demo project."})
    headers = {k: v for k, v in response.headers.items()
               if k.lower() not in ("content-length", "content-encoding")}
    return Response(content=clean, status_code=response.status_code,
                    headers=headers)


def _item_projects(store, params: dict) -> list[str] | None:
    """The projects holding the item this path names, or None if it names none.

    ``None`` and ``[]`` mean different things and the caller depends on the
    difference: ``None`` is "this route addresses no item", which leaves the
    project list empty and the capability decided on the caller's own
    standing; ``[]`` is "this item is in no project", which is a 404.
    """
    from backend.store import entities_db

    for param, kind in ITEM_PARAMS.items():
        if param in params:
            item = params[param]
            if kind == "aop_eval":
                # A PA code, or its legacy ``user:`` form, names the AOP; scope
                # it through the row id of its latest assembly.
                from backend.store.aop_db import AopStore
                item = AopStore(store).resolve_eval_id(item)
            return entities_db.projects_of_item(store.conn, kind, item)
    return None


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
        if not caller.is_approved:
            raise HTTPException(
                403, "Your account is waiting for an administrator to "
                     "approve it.")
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
            if not caller.is_approved:
                raise HTTPException(404, "Evaluation not found")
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
        log.info("admin %s created account %s", caller.user_id, user["id"])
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
    async def login(req: LoginRequest, request: Request):
        # OD-P2-04, the owner's note: a password sign-in stays available in a
        # development installation, so the owner can sign in with credentials
        # that are not an ORCID iD. A deployment admits ORCID only, and the
        # refusal happens here rather than by hiding the form, because a
        # control in the SPA is a lock on the inside of the door.
        if password_signin_refused():
            raise HTTPException(
                403, "This deployment signs in with ORCID only. "
                     "Password sign-in is available in a development "
                     "installation (PONDER_ENV=development).")
        # Counted before the password is checked, and against the address as
        # well as the address book entry. Counting only on failure would let an
        # attacker spend an unlimited number of attempts as long as some of
        # them succeed, which is exactly the credential-stuffing case.
        throttle.guard("login", request=request, account=req.email)
        user = store.get_user_by_email(req.email)
        # The password hash is deliberately slow; in a thread it cannot stall
        # the server for everyone else, including other people signing in.
        ok = bool(user) and not user.get("disabled") and await asyncio.to_thread(
            acc.verify_password,
            req.password or "", user["password_hash"], user["password_salt"],
            user["password_params"])
        if not ok:
            # One message for both causes. Distinguishing them turns the login
            # form into a way to discover which addresses have accounts.
            raise HTTPException(401, "Email or password is incorrect.")
        key = (req.api_key or "").strip()
        if key and req.remember_api_key:
            store.save_user_key(user["id"], key)
            ephemeral = None
        else:
            ephemeral = key or None
        # The session is opened WITHOUT the key, then the key is written
        # encrypted and bound to this session. The binding needs the token, and
        # the token does not exist until the row does; passing the plaintext
        # into open_session is what put it in the table in the clear.
        token = store.open_session(user["id"])
        if ephemeral:
            _store_session_key(store, token, ephemeral)
        return {"token": token, "user": _public_user(store.get_user(user["id"]))}

    @router.post("/logout")
    async def logout(caller: acc.Caller = Depends(current_caller)):
        store.close_session(caller.session_token)
        # Signing out ends the user's running assessments: the interface asks
        # for confirmation first, and a run nobody can watch or cancel is not
        # left spending model credit.
        cancel = getattr(store, "cancel_user_jobs", None)
        if cancel and caller.user_id:
            cancel(caller.user_id)
        return {"ok": True}

    @router.get("/me")
    async def me(caller: acc.Caller = Depends(current_caller)):
        return _public_user(store.get_user(caller.user_id))

    @router.get("/pending-status")
    async def pending_status(caller: acc.Caller = Depends(current_caller)):
        """Where an account stands, for the screen a pending user sees.

        Separate from ``/auth/me`` so the SPA has one route it can poll while
        waiting without asking for a profile it is not entitled to, and so the
        shape of the answer does not change the day the account is approved.
        """
        row = store.get_user(caller.user_id) or {}
        return {
            "status": row.get("role") or caller.role,
            "approved": acc.is_approved(row.get("role") or caller.role),
            "orcid": row.get("orcid") or "",
            "name": row.get("name") or caller.name,
            "note": {
                acc.PENDING: ("An administrator has been asked to approve "
                              "this account."),
                acc.REJECTED: ("This account was not approved for this "
                               "installation."),
            }.get(row.get("role") or "", ""),
        }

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

    # ── ORCID sign-in (NS-02) and linking (NS-03) ─────────────────────────

    @router.get("/orcid/start")
    async def orcid_start(request: Request):
        """Where to send the browser. A GET that stores state, not a redirect.

        The SPA follows the URL itself, so the flow is visible in the
        application rather than hidden in a 302 the browser took on its own.
        """
        from backend.api import orcid
        throttle.guard("orcid_start", request=request)
        if not orcid.is_configured():
            raise HTTPException(
                503, "This installation has no ORCID registration configured.")
        try:
            return orcid.start()
        except orcid.OrcidNotConfigured as exc:
            raise HTTPException(503, str(exc)) from exc

    @router.post("/orcid/link")
    async def orcid_link_start(request: Request,
                               caller: acc.Caller = Depends(current_caller)):
        """Begin binding an iD to the account that is signed in now (NS-03).

        Started from the OWNER's session, always. Linking by matching email
        addresses is how an account takeover happens quietly: an address is a
        claim the provider makes, not a credential the user proved to Ponder.
        """
        from backend.api import orcid
        throttle.guard("orcid_start", request=request, account=caller.email)
        if not orcid.is_configured():
            raise HTTPException(
                503, "This installation has no ORCID registration configured.")
        return orcid.start(link_to_user=caller.user_id)

    @router.get("/orcid/callback")
    async def orcid_callback(request: Request, code: str = "", state: str = ""):
        """Where ORCID sends the browser back.

        Returns a redirect carrying a ONE-TIME exchange code, never a session
        token: a token in a ``Location`` header is a token in the browser
        history, in the next request's referrer, and in every access log on the
        path, for a credential that lasts a fortnight.
        """
        from fastapi.responses import RedirectResponse

        from backend.api import orcid
        throttle.guard("orcid_exchange", request=request)
        flow = orcid.FLOWS.take(state)
        if flow is None:
            # Missing, unknown, expired or already used: one answer for all
            # four. Telling a caller which one it was tells them how close
            # they got.
            raise HTTPException(400, "That sign-in link is no longer valid. "
                                     "Start again from the sign-in screen.")
        if not code:
            raise HTTPException(400, "That sign-in link is no longer valid. "
                                     "Start again from the sign-in screen.")
        try:
            payload = orcid.exchange_code(code, flow.verifier)
            claims = orcid.verify_id_token(payload.get("id_token") or "",
                                           nonce=flow.nonce)
        except orcid.OrcidRefused as exc:
            log.warning("ORCID sign-in refused: %s", exc)
            raise HTTPException(400, "That sign-in could not be completed.") \
                from exc
        except Exception as exc:        # noqa: BLE001 — upstream failures
            log.warning("ORCID token exchange failed: %s", exc)
            raise HTTPException(502, "ORCID did not answer. Try again.") \
                from exc
        # The provider's access and refresh tokens are discarded HERE, by not
        # being carried past this line. Ponder never calls ORCID on a user's
        # behalf, so a stored token would be a credential held for no purpose.
        iid = claims["sub"]
        name = orcid.display_name(claims)

        if flow.link_to_user:
            _link_orcid(flow.link_to_user, iid, name, actor=None)
            token = store.open_session(flow.link_to_user)
        else:
            user = _user_for_orcid(iid, name, request)
            token = store.open_session(user["id"])
        handoff = orcid.EXCHANGES.issue(token)
        target = (os.getenv("PONDER_SPA_URL") or "/").rstrip("/") or "/"
        return RedirectResponse(
            f"{target}/#/signed-in?handoff={handoff}", status_code=302,
            headers={"Cache-Control": "no-store"})

    @router.post("/exchange")
    async def exchange(payload: dict):
        """Trade a one-time handoff code for the session (NS-02).

        A POST, so the value never lands in a URL, a history entry or a
        referrer; one use, so a code read out of a shoulder-surfed screen is
        already spent.
        """
        from backend.api import orcid
        token = orcid.EXCHANGES.take(str(payload.get("handoff") or ""))
        if not token:
            raise HTTPException(400, "That sign-in has already been used or "
                                     "has expired. Sign in again.")
        sess = store.get_session(token)
        if not sess:
            raise HTTPException(400, "That sign-in has already been used or "
                                     "has expired. Sign in again.")
        user = store.get_user(sess["user_id"])
        return {"token": token, "user": _public_user(user)}

    def _user_for_orcid(iid: str, name: str, request) -> dict:
        """The account this iD belongs to, created as PENDING if it is new.

        Never matched by email (NS-03). The address ORCID reports is a claim
        about a third party's record, and binding an account to it would mean
        that anyone who could get that address into an ORCID profile could sign
        in as the Ponder user who happens to share it.
        """
        row = store.conn.execute(
            "SELECT id FROM users WHERE orcid = ?", [iid]).fetchone()
        if row:
            user = store.get_user(row[0])
            if user and user.get("disabled"):
                raise HTTPException(403, "This account is no longer active.")
            return user
        throttle.guard("pending_create", request=request)
        user_id = acc.new_id()
        store.conn.execute(
            "INSERT INTO users (id,name,email,password_hash,password_salt,"
            "password_params,affiliation,role,must_change_password,"
            "api_key_encrypted,created_at,disabled,orcid,orcid_name) "
            "VALUES (?,?,?,?,?,?,?,?,FALSE,NULL,?,FALSE,?,?)",
            [user_id, name, f"orcid:{iid}", acc.NO_PASSWORD,
             acc.NO_PASSWORD, acc.NO_PASSWORD, "", acc.PENDING,
             datetime.now(timezone.utc), iid, name])
        log.info("ORCID sign-in created a pending account %s", user_id)
        return store.get_user(user_id)

    def _link_orcid(user_id: str, iid: str, name: str, actor) -> None:
        held = store.conn.execute(
            "SELECT id FROM users WHERE orcid = ?", [iid]).fetchone()
        if held and held[0] != user_id:
            # Refused, and without saying whose it is: "already linked to
            # another account" is enough to act on and tells an attacker
            # nothing about who holds the iD.
            raise HTTPException(
                409, "That ORCID iD is already linked to an account.")
        store.conn.execute(
            "UPDATE users SET orcid=?, orcid_name=? WHERE id=?",
            [iid, name, user_id])
        acc.record_audit(store.conn, actor=actor or acc.Caller(
            user_id=user_id, email="", name=name, role="", session_token=""),
            action="user.link_orcid", subject_kind="user", subject_id=user_id,
            field="orcid", before=None, after=iid)

    @router.post("/api-key")
    async def set_api_key(
        payload: dict,
        caller: acc.Caller = Depends(current_caller),
    ):
        """Set or clear the caller's key, for this session or persistently."""
        key = str(payload.get("api_key") or "").strip()
        remember = bool(payload.get("remember"))
        if not key:
            store.clear_user_key(caller.user_id)
            store.conn.execute(
                "UPDATE sessions SET api_key_ephemeral=NULL WHERE token=?",
                [acc.token_digest(caller.session_token)])
            return {"ok": True, "stored": False}
        if remember:
            store.save_user_key(caller.user_id, key)
            store.conn.execute(
                "UPDATE sessions SET api_key_ephemeral=NULL WHERE token=?",
                [acc.token_digest(caller.session_token)])
        else:
            _store_session_key(store, caller.session_token, key)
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

    from backend.api.policy import EXPORT_ROUTES, is_exempt, policy_for, resolve_route
    from backend.store import export_events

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
                # Jobs are stamped with an owner even here, so the ownership
                # check has something to compare and the enforced-auth and
                # disabled-auth paths do not diverge in what they record.
                uid_token = CURRENT_USER_ID.set("local")
                sid_token = CURRENT_SESSION_DIGEST.set("local")
                # No accounts here, so no stored key: the browser sends the key
                # it keeps for its own session, on every request. Nothing is
                # written on the server.
                key_token = CURRENT_API_KEY.set(
                    (request.headers.get("x-ponder-api-key") or "").strip())
                try:
                    return await call_next(request)
                finally:
                    CURRENT_API_KEY.reset(key_token)
                    CURRENT_USER_ID.reset(uid_token)
                    CURRENT_SESSION_DIGEST.reset(sid_token)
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
            user_token = CURRENT_USER_ID.set(caller.user_id)
            session_token = CURRENT_SESSION_DIGEST.set(
                acc.token_digest(caller.session_token))
            request.state.api_key_token = key_token

            try:
                return await self._authorised(request, call_next, caller,
                                              capability, params, template)
            finally:
                CURRENT_API_KEY.reset(key_token)
                CURRENT_MODEL.reset(model_token)
                CURRENT_PRESET.reset(preset_token)
                CURRENT_USER_ID.reset(user_token)
                CURRENT_SESSION_DIGEST.reset(session_token)

        def _not_approved(self, caller, template: str):
            """The refusal an account that has not been admitted gets.

            404 where the path names a resource, 403 where it does not. The
            split is not cosmetic: on a route addressing an id, a 403 confirms
            the id exists, which is the half of the answer somebody walking
            identifiers is after. On a route addressing no resource there is
            nothing to confirm, and 403 is the honest answer — it tells the
            person waiting for approval that they are waiting, rather than
            that the tool is broken.
            """
            from fastapi.responses import JSONResponse as _JSON
            if "{" in (template or ""):
                return _JSON(status_code=404, content={"detail": "Not found"})
            if caller.role == acc.REJECTED:
                return _JSON(status_code=403, content={"detail":
                    "This account was not approved for this installation."})
            return _JSON(status_code=403, content={"detail":
                "Your account is waiting for an administrator to approve it. "
                "You will be able to use Ponder once it has been."})

        async def _authorised(self, request, call_next, caller, capability,
                              params, template=""):
            if capability == "signed_in":
                # The one tier an unapproved account reaches, and only for the
                # four routes in PENDING_ALLOWLIST. A rejected account is
                # refused even here, except for logout: ending a session is
                # never something to refuse.
                if (not caller.is_approved and caller.role == acc.REJECTED
                        and template != "/auth/logout"):
                    return self._not_approved(caller, template)
                request.state.caller = caller
                return await call_next(request)
            if not caller.is_approved:
                # Every tier above signed_in requires admission. Checked here,
                # once, rather than in each branch below: a branch added later
                # inherits the check instead of needing to remember it.
                return self._not_approved(caller, template)
            if capability == "approved":
                request.state.caller = caller
                return await call_next(request)
            if capability == "integrity":
                # Rollout step 4: the cross-file consistency check. Installation
                # wide like "admin", but with a refusal that says what it is.
                if not caller.is_admin:
                    return JSONResponse(
                        status_code=403,
                        content={"detail": "Checking and repairing the "
                                           "database files needs the "
                                           "\"integrity\" capability, which "
                                           "only system administrators hold."})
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
            elif "link_id" in params:
                # A claim link belongs to the project that assessed its new quote.
                from backend.store import claim_links
                origin = claim_links.origin_evaluation(store.conn, params["link_id"])
                pids = store.projects_of_evaluation(origin) if origin else []
                if not pids:
                    return JSONResponse(status_code=404,
                                        content={"detail": "Not found"})
            else:
                # NA-05. An AOP evaluation, a key event evaluation and an
                # authored entity each live in a project too, through
                # ``project_items``. Before this the middleware could resolve a
                # project only from an evaluation, a project or a statement, so
                # the fourteen AOP routes could not be project-scoped at all
                # and were classified "any signed-in user" — every AOP in the
                # installation readable by everyone in it.
                resolved = _item_projects(store, params)
                if resolved is not None:
                    pids = resolved
                    if not pids:
                        return JSONResponse(status_code=404,
                                            content={"detail": "Not found"})
            rights = best_rights(store, caller, pids)
            matrix = store.capability_matrix()
            if not caller.may(capability, rights_held(store, caller, pids), matrix):
                # NP-01, NP-02. Membership is the first question and visibility
                # is the second, decided HERE and nowhere else: a copy of this
                # rule in a handler is how the interface and the server come to
                # disagree about who may read something.
                # Reading only: a public project is a read-only demo, so
                # nothing but GET/HEAD gets in by visibility.
                table, item = _component(store, params)
                level = visibility.effective(
                    store.conn, project_ids=pids, table=table, item_id=item)
                if (capability in visibility.READ_CAPABILITIES
                        and request.method in ("GET", "HEAD")
                        and visibility.may_read(level, caller)):
                    request.state.caller = caller
                    request.state.project_id = pids[0] if pids else None
                    request.state.rights = rights
                    request.state.via_visibility = True
                    response = await call_next(request)
                    if level == visibility.PUBLIC:
                        response = await _public_response(response, store)
                    return response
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

    # Added after the policy middleware, so it wraps it: a refused request
    # (403) never reaches the count, which keeps only 2xx responses.
    class ExportCountMiddleware(BaseHTTPMiddleware):
        """Counts downloads served (EXPORT_ROUTES) for the platform dashboard."""

        _LAST_SEGMENTS = frozenset({"report", "report.pdf", "export.zip",
                                    "prov.jsonld", "export", "release"})

        async def dispatch(self, request, call_next):
            response = await call_next(request)
            try:
                if (200 <= response.status_code < 300
                        and request.url.path.rsplit("/", 1)[-1] in self._LAST_SEGMENTS):
                    template, _params = resolve_route(app, request.scope)
                    if (request.method, template) in EXPORT_ROUTES:
                        await asyncio.to_thread(export_events.record, store, template)
            except Exception:   # noqa: BLE001 - a count must never fail a download
                log.warning("A download could not be counted.", exc_info=True)
            return response

    app.add_middleware(ExportCountMiddleware)
    return current_caller_from
