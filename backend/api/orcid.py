"""ORCID sign-in: authorization code with PKCE, ``state`` and ``nonce`` (NS-02).

Why each piece is here, since each has a cheaper version that is wrong.

**PKCE (S256), on a confidential client.** The flow has a client secret, so
PKCE is not strictly required by the specification. It is here because the
authorization code travels through the browser's address bar and the SPA's
history, and PKCE is what makes a stolen code useless to anybody who does not
hold the verifier. The cost is one hash.

**``state`` and ``nonce``, both, server-side.** They answer different
questions. ``state`` binds the callback to a request this server started, which
is what stops a cross-site request forgery planting somebody else's
authorization. ``nonce`` binds the ID TOKEN to that same request, which is what
stops a token minted for another session being replayed into this one. Keeping
them in a cookie rather than on the server would make the first one a thing the
attacker can also set.

**The ID token is verified, not read.** ``iss``, ``aud``, ``exp``, ``nonce``
and the signature against the provider's JWKS. An unverified ID token is a
JSON document the caller supplied.

**No provider token is kept.** Ponder wants an identity, not an API client: it
never calls ORCID on the user's behalf, so an access token it stored would be a
credential held for no purpose and leaked for the usual reasons. The iD and the
display name are copied out and the rest is discarded.

**The session reaches the SPA through a POST.** The callback redirects with a
ONE-TIME exchange code, which ``POST /auth/exchange`` trades for a session. A
session token in a ``Location`` header is a session token in the browser
history, in the referrer of the next request, and in every access log along the
way — permanently, for a credential that lasts a fortnight.

Signature verification is written against ``cryptography`` rather than against
a JWT library. The owner approved one dependency (OD-05) and this is the one;
RS256 over a JWKS key is forty lines, and a second library for forty lines is a
second supply chain.
"""
from __future__ import annotations

import base64
import hashlib
import json
import logging
import os
import secrets
import threading
import time
from dataclasses import dataclass, field

log = logging.getLogger(__name__)

#: How long an authorisation may stay open. Long enough for somebody to sign
#: in to ORCID and approve, short enough that an abandoned flow is not a
#: standing invitation.
FLOW_TTL_SECONDS = 600

#: How long the one-time exchange code lives. It is handed over in a redirect
#: and used by the next request the SPA makes, so seconds are enough.
EXCHANGE_TTL_SECONDS = 120

_ENDPOINTS = {
    "sandbox": {
        "issuer": "https://sandbox.orcid.org",
        "authorize": "https://sandbox.orcid.org/oauth/authorize",
        "token": "https://sandbox.orcid.org/oauth/token",
        "jwks": "https://sandbox.orcid.org/oauth/jwks",
    },
    "production": {
        "issuer": "https://orcid.org",
        "authorize": "https://orcid.org/oauth/authorize",
        "token": "https://orcid.org/oauth/token",
        "jwks": "https://orcid.org/oauth/jwks",
    },
}


class OrcidNotConfigured(RuntimeError):
    """No ORCID registration for this installation."""


class OrcidRefused(RuntimeError):
    """The flow failed a check. The message is for the log, not the caller."""


def environment() -> str:
    raw = (os.getenv("ORCID_ENV") or "sandbox").strip().lower()
    return "production" if raw in ("production", "prod", "live") else "sandbox"


def endpoints() -> dict:
    return _ENDPOINTS[environment()]


def client_id() -> str:
    return (os.getenv("ORCID_CLIENT_ID") or "").strip()


def client_secret() -> str:
    """The secret, from the environment ONLY.

    Never from ``settings.json``: that file is written by an admin screen, read
    by anything that can read the data directory, and copied into bug reports.
    A provider secret belongs to the deployment, not to the application's own
    saved state.
    """
    return (os.getenv("ORCID_CLIENT_SECRET") or "").strip()


def redirect_uri() -> str:
    uri = (os.getenv("ORCID_REDIRECT_URI") or "").strip()
    if not uri:
        raise OrcidNotConfigured(
            "ORCID_REDIRECT_URI is not set. It must match the redirect URI "
            "registered with ORCID exactly, including the scheme.")
    if not uri.startswith("https://") and not _is_localhost(uri):
        raise OrcidNotConfigured(
            f"ORCID_REDIRECT_URI={uri} is not HTTPS. An authorization code "
            f"sent over plain HTTP is readable by anything on the path; only "
            f"a localhost redirect may be http.")
    return uri


def _is_localhost(uri: str) -> bool:
    return uri.startswith("http://localhost") or uri.startswith("http://127.0.0.1")


def is_configured() -> bool:
    """ORCID sign-in is off unless ``PONDER_ORCID=on`` (planned January 2027).

    The routes exist and answer "not configured" until the owner switches it
    on, even when the credentials are present in the environment.
    """
    if (os.getenv("PONDER_ORCID") or "").strip().lower() not in ("on", "1", "true", "yes"):
        return False
    try:
        return bool(client_id() and client_secret() and redirect_uri())
    except OrcidNotConfigured:
        return False


# ── the iD itself ────────────────────────────────────────────────────────────

def checksum_ok(orcid: str) -> bool:
    """ISO 7064 MOD 11-2, which is what the last character of an iD is.

    Checked because a mistyped iD that is stored is an identity attached to
    somebody else's number, and the only moment it can be caught cheaply is
    before it is written.
    """
    digits = (orcid or "").replace("-", "").strip().upper()
    if len(digits) != 16 or not digits[:15].isdigit():
        return False
    total = 0
    for ch in digits[:15]:
        total = (total + int(ch)) * 2
    remainder = total % 11
    expected = (12 - remainder) % 11
    return digits[15] == ("X" if expected == 10 else str(expected))


def normalise(orcid: str) -> str:
    raw = (orcid or "").strip().upper().replace("HTTPS://ORCID.ORG/", "")
    raw = raw.replace("HTTPS://SANDBOX.ORCID.ORG/", "").replace("-", "")
    if len(raw) != 16:
        raise OrcidRefused(f"not an ORCID iD: {orcid!r}")
    return "-".join(raw[i:i + 4] for i in range(0, 16, 4))


# ── flows in flight ──────────────────────────────────────────────────────────

@dataclass
class _Flow:
    state: str
    nonce: str
    verifier: str
    created: float
    link_to_user: str | None = None
    extra: dict = field(default_factory=dict)


class _FlowStore:
    """In-process, single-use, expiring.

    Single-use is the property that matters: a ``state`` that can be presented
    twice is a replayed authorisation, so it is removed on first use whether
    the rest of the check passes or not.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._flows: dict[str, _Flow] = {}

    def put(self, flow: _Flow) -> None:
        with self._lock:
            self._sweep()
            self._flows[flow.state] = flow

    def take(self, state: str) -> _Flow | None:
        with self._lock:
            self._sweep()
            return self._flows.pop(state or "", None)

    def _sweep(self) -> None:
        now = time.time()
        for key, flow in list(self._flows.items()):
            if now - flow.created > FLOW_TTL_SECONDS:
                del self._flows[key]

    def clear(self) -> None:
        with self._lock:
            self._flows.clear()


FLOWS = _FlowStore()


class _ExchangeStore:
    """One-time codes that trade for a session."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._codes: dict[str, tuple[str, float]] = {}

    def issue(self, token: str) -> str:
        code = secrets.token_urlsafe(24)
        with self._lock:
            self._codes[code] = (token, time.time())
        return code

    def take(self, code: str) -> str | None:
        with self._lock:
            entry = self._codes.pop(code or "", None)
        if not entry:
            return None
        token, created = entry
        if time.time() - created > EXCHANGE_TTL_SECONDS:
            return None
        return token

    def clear(self) -> None:
        with self._lock:
            self._codes.clear()


EXCHANGES = _ExchangeStore()


# ── PKCE ─────────────────────────────────────────────────────────────────────

def _b64u(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64u_decode(value: str) -> bytes:
    pad = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + pad)


def new_pkce() -> tuple[str, str]:
    verifier = _b64u(secrets.token_bytes(48))
    challenge = _b64u(hashlib.sha256(verifier.encode("ascii")).digest())
    return verifier, challenge


def start(*, link_to_user: str | None = None) -> dict:
    """Open an authorisation and return where to send the browser."""
    from urllib.parse import urlencode
    if not client_id() or not client_secret():
        raise OrcidNotConfigured(
            "ORCID_CLIENT_ID and ORCID_CLIENT_SECRET are not set, so this "
            "installation has no ORCID registration to sign in against.")
    verifier, challenge = new_pkce()
    flow = _Flow(state=secrets.token_urlsafe(24),
                 nonce=secrets.token_urlsafe(24),
                 verifier=verifier, created=time.time(),
                 link_to_user=link_to_user)
    FLOWS.put(flow)
    query = urlencode({
        "client_id": client_id(),
        # ``openid`` ONLY. The read scopes would let Ponder fetch a profile it
        # has no use for, and a scope requested is a scope that appears on the
        # consent screen the user is asked to trust.
        "scope": "openid",
        "response_type": "code",
        "redirect_uri": redirect_uri(),
        "state": flow.state,
        "nonce": flow.nonce,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    })
    return {"authorize_url": f"{endpoints()['authorize']}?{query}",
            "state": flow.state, "environment": environment()}


# ── the provider, behind two seams ───────────────────────────────────────────
#
# Both network calls go through a module-level hook so the suite can drive a
# stub provider. The seams are named rather than monkeypatched into private
# functions, because a test that reaches into an implementation detail stops
# testing the thing when the detail moves.

def _http_post_form(url: str, data: dict) -> dict:
    import requests
    r = requests.post(url, data=data, timeout=15,
                      headers={"Accept": "application/json"})
    r.raise_for_status()
    return r.json()


def _http_get_json(url: str) -> dict:
    import requests
    r = requests.get(url, timeout=15, headers={"Accept": "application/json"})
    r.raise_for_status()
    return r.json()


#: Replaced in tests by a stub provider. Never replaced at runtime.
TOKEN_EXCHANGER = _http_post_form
JWKS_FETCHER = _http_get_json


def exchange_code(code: str, verifier: str) -> dict:
    return TOKEN_EXCHANGER(endpoints()["token"], {
        "client_id": client_id(),
        "client_secret": client_secret(),
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": redirect_uri(),
        "code_verifier": verifier,
    })


# ── verifying the ID token ───────────────────────────────────────────────────

def _verify_rs256(signing_input: bytes, signature: bytes, jwk: dict) -> None:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import padding, rsa
    n = int.from_bytes(_b64u_decode(jwk["n"]), "big")
    e = int.from_bytes(_b64u_decode(jwk["e"]), "big")
    key = rsa.RSAPublicNumbers(e, n).public_key()
    key.verify(signature, signing_input, padding.PKCS1v15(), hashes.SHA256())


def verify_id_token(id_token: str, *, nonce: str, now: float | None = None) -> dict:
    """Return the claims, or raise. Every check, in one place.

    Order is deliberate: the signature is checked before any claim is believed,
    because a claim read out of an unverified token is a claim the caller
    wrote.
    """
    now = time.time() if now is None else now
    try:
        head_b64, body_b64, sig_b64 = id_token.split(".")
        header = json.loads(_b64u_decode(head_b64))
        claims = json.loads(_b64u_decode(body_b64))
        signature = _b64u_decode(sig_b64)
    except Exception as exc:        # noqa: BLE001
        raise OrcidRefused("the ID token is not a well-formed JWT") from exc

    if header.get("alg") != "RS256":
        # ``none`` and the HMAC confusions are the classic way in; only the
        # algorithm this provider uses is accepted.
        raise OrcidRefused(f"unexpected signing algorithm: {header.get('alg')}")

    jwks = JWKS_FETCHER(endpoints()["jwks"])
    keys = [k for k in jwks.get("keys", [])
            if k.get("kid") == header.get("kid")] or jwks.get("keys", [])
    if not keys:
        raise OrcidRefused("the provider published no key for this token")
    for jwk in keys:
        try:
            _verify_rs256(f"{head_b64}.{body_b64}".encode("ascii"),
                          signature, jwk)
            break
        except Exception:           # noqa: BLE001 — try the next key
            continue
    else:
        raise OrcidRefused("the ID token signature did not verify")

    issuer = endpoints()["issuer"]
    if str(claims.get("iss") or "").rstrip("/") != issuer:
        raise OrcidRefused(f"wrong issuer: {claims.get('iss')!r}")
    aud = claims.get("aud")
    auds = aud if isinstance(aud, list) else [aud]
    if client_id() not in [str(a) for a in auds]:
        raise OrcidRefused("the token was not issued for this client")
    if float(claims.get("exp") or 0) <= now:
        raise OrcidRefused("the ID token has expired")
    if claims.get("nonce") != nonce:
        raise OrcidRefused("the nonce does not match the request")
    sub = normalise(str(claims.get("sub") or ""))
    if not checksum_ok(sub):
        raise OrcidRefused("the iD failed its checksum")
    claims["sub"] = sub
    return claims


def display_name(claims: dict) -> str:
    for key in ("name", "given_name"):
        if claims.get(key):
            value = str(claims[key])
            if key == "given_name" and claims.get("family_name"):
                value += " " + str(claims["family_name"])
            return value.strip()
    return claims["sub"]
