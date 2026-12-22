"""Rate limits on the surfaces an unauthenticated caller can reach.

Three properties matter more than the algorithm.

**Counted twice.** A limit on the address alone is defeated by a botnet; a limit
on the account alone lets one address walk the whole user register one address
per account. Every guarded call is counted against both, and the stricter of the
two refuses.

**The refusal says nothing.** A sign-in attempt that is throttled must look the
same whether or not the address has an account, otherwise the limiter becomes
the enumeration oracle the login form was careful not to be. One message, one
status, no ``Retry-After`` that varies with the account.

**In process, on purpose.** Ponder runs as one Uvicorn process against one
DuckDB file; a shared counter store would be a second piece of infrastructure
protecting a single-process deployment. The limits are therefore per process and
are reset by a restart, which is stated rather than hidden: a restart loop is a
way past them, and the deployment note says so.
"""
from __future__ import annotations

import hashlib
import os
import threading
import time
from dataclasses import dataclass

#: bucket -> (max events, window seconds). Named for the act, not the route, so
#: two routes that are the same act from the attacker's side share one counter.
LIMITS: dict[str, tuple[int, int]] = {
    # Password sign-in. Slow enough to make guessing useless, loose enough that
    # a person who mistypes twice is not locked out of their own tool.
    "login": (10, 300),
    # An admin's password asked again before a backup or KEK download; kept apart
    # from "login" so downloads and sign-in do not drain each other.
    "reauth": (5, 300),
    # Starting an ORCID authorisation, and the code exchange that follows it.
    "orcid_start": (20, 300),
    "orcid_exchange": (20, 300),
    # Handing the session to the SPA after a provider round trip.
    "auth_exchange": (20, 300),
    # An administrator setting someone else's password. Rare by nature; a burst
    # is either a mistake or someone else holding the admin session.
    "admin_password_reset": (10, 600),
    # Creating a pending account from a provider sign-in (NS-09).
    "pending_create": (5, 3600),
}

#: How long a client is told to wait. Fixed, and the same for every identity:
#: a value derived from the account's own state would report whether the
#: account exists.
RETRY_AFTER_SECONDS = 60


@dataclass(frozen=True)
class Decision:
    allowed: bool
    bucket: str


class _Counters:
    """Fixed-window counters, swept lazily."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hits: dict[tuple[str, str], list[float]] = {}

    def hit(self, bucket: str, identity: str, limit: int, window: int) -> bool:
        now = time.monotonic()
        key = (bucket, identity)
        with self._lock:
            seen = [t for t in self._hits.get(key, ()) if now - t < window]
            allowed = len(seen) < limit
            seen.append(now)
            self._hits[key] = seen
            if len(self._hits) > 20000:          # pathological growth guard
                self._sweep(now)
        return allowed

    def _sweep(self, now: float) -> None:
        longest = max(w for _, w in LIMITS.values())
        for key, times in list(self._hits.items()):
            if all(now - t >= longest for t in times):
                del self._hits[key]

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


_COUNTERS = _Counters()


def reset_for_tests() -> None:
    """Clear every counter. Used by the suite, never by the app."""
    _COUNTERS.reset()


def _enabled() -> bool:
    raw = (os.getenv("PONDER_THROTTLE") or "on").strip().lower()
    return raw not in ("off", "0", "false", "no")


def client_address(request) -> str:
    """The address to count against.

    ``X-Forwarded-For`` is honoured only when the deployment says it is behind a
    proxy, because a header the client controls is not an identity: trusting it
    unconditionally lets one client present a fresh address per request and
    makes the address limit decorative.
    """
    if (os.getenv("PONDER_TRUST_PROXY") or "").strip().lower() in ("1", "true", "yes", "on"):
        fwd = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
        if fwd:
            return fwd
    client = getattr(request, "client", None)
    return getattr(client, "host", None) or "unknown"


def _account_key(account: str) -> str:
    """A stable, non-reversible handle for an account identifier.

    Hashed so the counter table does not become a list of the addresses that
    have tried to sign in, which is the thing an attacker wanted in the first
    place.
    """
    return hashlib.sha256((account or "").strip().lower().encode("utf-8")).hexdigest()[:32]


def check(bucket: str, *, request=None, account: str | None = None) -> Decision:
    """Count one attempt. ``allowed`` is False once either counter is over."""
    if not _enabled():
        return Decision(True, bucket)
    limit, window = LIMITS.get(bucket, (30, 300))
    ok = True
    if request is not None:
        ok = _COUNTERS.hit(bucket, "ip:" + client_address(request), limit, window) and ok
    if account:
        # Counted even when the address limit already refused, so an attacker
        # cannot spend one account's budget from a throttled address and then
        # resume from a fresh one with the account counter untouched.
        ok = _COUNTERS.hit(bucket, "ac:" + _account_key(account), limit, window) and ok
    return Decision(ok, bucket)


def refusal() -> "object":
    """The one refusal this module ever produces.

    Identical for every bucket and every identity. ``429`` with a fixed
    ``Retry-After`` and a message that names no account and no reason beyond
    the rate itself.
    """
    from fastapi import HTTPException
    raise HTTPException(
        429,
        "Too many attempts. Wait a minute and try again.",
        headers={"Retry-After": str(RETRY_AFTER_SECONDS), "Cache-Control": "no-store"},
    )


def guard(bucket: str, *, request=None, account: str | None = None) -> None:
    """Count, and refuse if over. The whole public surface of this module."""
    if not check(bucket, request=request, account=account).allowed:
        refusal()
