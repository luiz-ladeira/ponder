"""Whose API key pays for the call now in flight.

A request-scoped answer, because the alternative does not exist: the key is
needed six levels down inside the orchestrator, at points that have no idea a
request ever happened, and threading it through every signature would touch
the retrieval, extraction and rating paths to deliver one string.

A ContextVar is the narrow version of a global. It is set once per request by
the policy middleware, read by ``_llm_api_key()``, and reset afterwards, so
two users running assessments at the same time cannot read each other's key —
which a module-level variable would allow, silently and intermittently.

Background jobs do NOT inherit it reliably: Starlette runs them after the
response, outside the context the middleware set. So a job captures the key
at the moment it is queued and re-sets it inside the worker, explicitly.
"""
from __future__ import annotations

import logging
from contextvars import ContextVar

log = logging.getLogger(__name__)

#: The caller's own key for this request, or "" to fall back to the
#: installation key in data/settings.json.
CURRENT_API_KEY: ContextVar[str] = ContextVar("ponder_caller_api_key", default="")


#: Whether this caller may fall back to the installation key when they have no
#: key of their own. True for the administrator and with sign-in disabled (the
#: single-user case); False for every other signed-in user, so one person's
#: runs are never charged to the key the administrator saved for the server.
CURRENT_USE_INSTALLATION_KEY: ContextVar[bool] = ContextVar(
    "ponder_use_installation_key", default=True)


def llm_key() -> str:
    """The key this caller's calls use: their own, else the installation key if allowed, else ""."""
    own = CURRENT_API_KEY.get()
    if own or not CURRENT_USE_INSTALLATION_KEY.get():
        return own
    from backend.llm_provider import api_key
    return api_key()


def require_run_key() -> None:
    """Refuse to queue a run for a caller who has no key and may not use the installation's.

    Checked where the job is queued, in the request context: the worker that
    runs it later cannot see who asked.
    """
    if not CURRENT_API_KEY.get() and not CURRENT_USE_INSTALLATION_KEY.get():
        from fastapi import HTTPException
        raise HTTPException(
            409, "No API key is set for your account. Add one in Settings "
                 "before you start an assessment.")


#: Who the request belongs to. Set by the policy middleware beside the key and
#: read where a background job is registered: a job is created inside a request
#: and finishes outside one, so the owner has to be captured while the context
#: still exists. Without it a job record has no owner, and an owner check that
#: cannot name an owner is not a check.
CURRENT_USER_ID: ContextVar[str] = ContextVar("ponder_caller_user_id", default="")
#: Digest of the login session making the request ("local" with auth disabled).
#: Jobs are stamped with it so their full-text cache is the session's own.
CURRENT_SESSION_DIGEST: ContextVar[str] = ContextVar("ponder_session_digest", default="")


#: The model this caller's runs should use, or "" for the installation
#: default. Same mechanism and same reasoning as the key above.
CURRENT_MODEL: ContextVar[str] = ContextVar("ponder_caller_model", default="")


def effective_model(store, user_id: str) -> str:
    """The model this user picked, or "" to fall back to the settings file."""
    try:
        row = store.conn.execute(
            "SELECT preferred_model FROM users WHERE id=?", [user_id]).fetchone()
        return str(row[0]) if row and row[0] else ""
    except Exception:       # noqa: BLE001 — a preference must never 500 a request
        return ""


#: The cap bundle this caller's runs should use ("fast"|"balanced"|
#: "thorough"), or "" for the installation's own caps. A run's breadth is
#: what their key pays for, so it travels with the caller like the key does.
CURRENT_PRESET: ContextVar[str] = ContextVar("ponder_caller_preset", default="")


def effective_preset(store, user_id: str) -> str:
    """The cap bundle this user picked, or "" to use the installation's."""
    try:
        row = store.conn.execute(
            "SELECT preferred_preset FROM users WHERE id=?", [user_id]).fetchone()
        return str(row[0]) if row and row[0] else ""
    except Exception:       # noqa: BLE001 — a preference must never 500 a request
        return ""


def effective_api_key(store, user_id: str, session_token: str) -> str:
    """The key this caller's runs should be charged to.

    Session key first: it was typed at sign-in and is deliberately not
    persisted, so it must win over an older saved one. Then the saved key.
    Then nothing, which means the installation key — the single-user case,
    and the admin's own runs.
    """
    from backend.store import accounts as acc
    from backend.store.secrets_store import SecretsStoreError
    digest = acc.token_digest(session_token or "")
    try:
        row = store.conn.execute(
            "SELECT api_key_ephemeral FROM sessions WHERE token=?",
            [digest]).fetchone()
        if row and row[0]:
            return acc.decrypt_secret(str(row[0]), aad="session:" + digest)
        # The saved key lives in the secrets store (rollout step 3); the
        # users column is only a fallback for a row not yet moved.
        saved = store.user_key_plain(user_id)
        if saved:
            return saved
    except acc.SecretUnreadable as exc:
        # Reported, not swallowed. The previous code returned "" here, so a key
        # that had been corrupted, or wrapped under a key that is now gone, was
        # indistinguishable from a user who never saved one: the run fell back
        # to the installation key and the operator paid for it without being
        # told. The run still proceeds on the fallback, but the reason is in
        # the log, naming the user and never the value.
        log.warning("stored provider key for user %s is unreadable (%s); "
                    "falling back to the installation key", user_id, exc)
        return ""
    except SecretsStoreError as exc:
        # A corrupt or empty secrets file is not "no saved key". Say so.
        log.warning("the secrets store is unreadable, so user %s's saved key "
                    "could not be read (%s); falling back to the installation "
                    "key", user_id, exc)
        return ""
    except Exception:       # noqa: BLE001 — a key lookup must never 500 a request
        return ""
    return ""
