"""Accounts, sessions, projects and who may do what to them.

Kept in its own module rather than folded into ``db.py`` because identity and
assessment data answer to different rules: an evaluation is a scientific record
that is never deleted, while a session is ephemeral and a password hash must
never be read back by anything but the verifier.

Three design choices worth stating, since each has a cheaper alternative that
would have been wrong.

**Passwords use ``hashlib.scrypt``.** Not bcrypt or argon2: Ponder's production
virtualenv is read-only in this environment, so adding a dependency would stop
the app running rather than secure it. scrypt is a real password KDF in the
standard library, memory-hard by design, and the cost parameters are stored
beside each hash so they can be raised later without invalidating anyone's
password.

**Sessions are opaque random tokens stored server-side.** A self-contained
signed token would save a lookup and make logout a lie — there would be no
server state to revoke. Logging out, an admin disabling an account, and a key
being cleared all have to take effect immediately, and that needs a row.

**Rights live in one table, not in each endpoint.** Three levels, and the one
that matters is ``curator``: review evidence, never re-assess. Re-assessment
rewrites every rating and narrative in the record, which is an authoring act,
and a reviewer who can trigger it can overwrite the thing they were asked to
review.
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import os
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

log = logging.getLogger(__name__)

#: scrypt work factors. n is the memory/CPU cost; raising it later is safe
#: because every hash records the parameters it was made with.
_SCRYPT_N = 2 ** 14
_SCRYPT_R = 8
_SCRYPT_P = 1
_SALT_BYTES = 16
_SESSION_DAYS = 14

#: What each rights level may do. The single source of truth: endpoints ask this
#: table, they never restate the rule.
FULL = "full"
CURATOR = "curator"
READ_ONLY = "read_only"
RIGHTS = (FULL, CURATOR, READ_ONLY)

#: Capabilities, named for the act rather than the endpoint, so a new route has
#: to be classified rather than silently defaulting to permitted.
#: The DEFAULT matrix. Cumulative: every member reads and exports, a curator
#: adds validation, full access adds authoring and project administration.
#:
#: These are defaults, not the rule in force. An administrator can change the
#: matrix in the console and what is stored there wins — see
#: ``CausalityStore.capability_matrix``. Code must therefore never test this
#: dict to decide access; pass the live matrix to ``Caller.may``.
DEFAULT_CAN: dict[str, frozenset[str]] = {
    "read": frozenset(RIGHTS),
    # Every member, including a curator: reading what the assessment says is
    # part of judging the evidence under it.
    "export": frozenset(RIGHTS),
    # Accept or reject a statement; the curator's whole remit.
    "validate": frozenset({FULL, CURATOR}),
    # Re-assessment rewrites every rating and narrative, so it is authoring.
    "assess": frozenset({FULL}),
    "administer": frozenset({FULL}),
}

#: Backwards-compatible alias; reading it gives the DEFAULTS.
CAN = DEFAULT_CAN

#: Every capability with the words the console shows. The editor renders this
#: rather than a hard-coded list, so a capability added to the policy cannot
#: be left out of the screen that governs it.
CAPABILITIES: tuple[tuple[str, str], ...] = (
    ("read", "Read assessments and statements"),
    ("export", "Read reports, AOP-Wiki export, XML, session log, prompts, completeness"),
    ("validate", "Accept and reject statements"),
    ("assess", "Run, re-assess, override a rating, accept-as-complete"),
    ("administer", "Change project membership and settings"),
)

#: What the console calls each level. Used in refusals and warnings, which
#: must name the levels the way the person reading them sees them.
RIGHTS_LABEL: dict[str, str] = {
    FULL: "Full access", CURATOR: "Curator", READ_ONLY: "Read only",
}

_CAP_LABEL = dict(CAPABILITIES)


def validate_matrix(matrix: dict) -> dict:
    """Check a proposed matrix and return it in the internal shape.

    Checks shape only: known capabilities, known levels, every capability
    present. No cell is locked. A system administrator passes every check
    before the matrix is consulted (``Caller.may``) and the ``/admin`` routes
    check the role directly, so any setting saved here can be undone from the
    console. What a setting MEANS is reported by ``matrix_warnings`` instead.

    Raises ValueError naming the problem, so the API can hand the message
    straight to whoever is editing it.
    """
    known = {c for c, _ in CAPABILITIES}
    out: dict = {}
    for cap, rights in (matrix or {}).items():
        if cap not in known:
            raise ValueError(f"Unknown capability: {cap}")
        bad = [r for r in rights if r not in RIGHTS]
        if bad:
            raise ValueError(f"Unknown rights level(s): {', '.join(bad)}")
        out[cap] = frozenset(rights)
    missing = known - set(out)
    if missing:
        raise ValueError("The matrix must cover every capability; missing: "
                         + ", ".join(sorted(missing)))
    return out


def matrix_warnings(matrix: dict) -> list[str]:
    """Plain statements of what a matrix does that may not be intended.

    Not refusals: each describes a legitimate setting with a consequence the
    grid alone does not show. Computed here only, and served to the editor on
    every draft, so the console and the server cannot describe the same matrix
    differently.
    """
    m = {c: frozenset(matrix.get(c, ())) for c, _ in CAPABILITIES}
    out: list[str] = []
    for cap, label in CAPABILITIES:
        if not m[cap]:
            out.append(f"Nobody holds “{label}” through project rights: "
                       "only a system administrator can do it.")
    if m["administer"] and FULL not in m["administer"]:
        out.append("Full access no longer includes administering the project. "
                   "Whoever creates a project holds full access on it, so "
                   "project creators could not manage their own members.")
    for level in RIGHTS:
        held = [c for c, _ in CAPABILITIES if level in m[c]]
        if not held:
            out.append(f"{RIGHTS_LABEL[level]} grants nothing: a member at that "
                       "level cannot even see the project's assessments.")
        elif "read" not in held:
            acts = ", ".join(f"“{_CAP_LABEL[c]}”" for c in held)
            out.append(f"{RIGHTS_LABEL[level]} cannot read, yet may {acts} — "
                       "acting on assessments they cannot open.")
    # Rights are presented as cumulative (each level adds to the one below).
    # Say so when a lower level holds something a higher one does not, since
    # the labels then mislead.
    order = list(RIGHTS)                       # FULL, CURATOR, READ_ONLY
    for i, hi in enumerate(order):
        for lo in order[i + 1:]:
            extra = [c for c, _ in CAPABILITIES if lo in m[c] and hi not in m[c]]
            if extra:
                out.append(
                    f"{RIGHTS_LABEL[lo]} may "
                    + ", ".join(f"“{_CAP_LABEL[c]}”" for c in extra)
                    + f" but {RIGHTS_LABEL[hi]} may not, so the levels are no "
                    "longer cumulative.")
    return out


def holders(matrix: dict, capability: str) -> list[str]:
    """The levels holding ``capability``, as the console names them."""
    return [RIGHTS_LABEL[r] for r in RIGHTS if r in matrix.get(capability, ())]

ACCOUNTS_DDL = """
CREATE TABLE IF NOT EXISTS users (
    id                   VARCHAR PRIMARY KEY,
    name                 VARCHAR NOT NULL,
    email                VARCHAR NOT NULL UNIQUE,   -- stored lower-cased
    password_hash        VARCHAR NOT NULL,
    password_salt        VARCHAR NOT NULL,
    password_params      VARCHAR NOT NULL,          -- "scrypt:n:r:p"
    affiliation          VARCHAR,
    role                 VARCHAR NOT NULL DEFAULT 'user',   -- 'admin' | 'user'
    must_change_password BOOLEAN NOT NULL DEFAULT FALSE,
    api_key_encrypted    VARCHAR,                   -- only when the user opted in
    created_at           TIMESTAMPTZ NOT NULL,
    disabled             BOOLEAN NOT NULL DEFAULT FALSE,
    -- The model this user's runs use. NULL = the installation default.
    preferred_model      VARCHAR,
    -- Cap bundle this user's runs use: fast | balanced | thorough.
    -- NULL = the installation's caps.
    preferred_preset     VARCHAR
);

CREATE TABLE IF NOT EXISTS sessions (
    token          VARCHAR PRIMARY KEY,
    user_id        VARCHAR NOT NULL REFERENCES users(id),
    created_at     TIMESTAMPTZ NOT NULL,
    expires_at     TIMESTAMPTZ NOT NULL,
    -- The API key for THIS session when the user did not ask for it to be
    -- stored. It dies with the session, which is the point.
    api_key_ephemeral VARCHAR
);

-- Short-lived tickets for Server-Sent Events.
--
-- EventSource cannot send an Authorization header — it takes a URL and
-- nothing else — so a progress stream had no way to prove who was asking and
-- every one of them 401'd. Putting the session token in the query string
-- would work and would also print it in the access log of every request,
-- where it would stay, valid for days.
--
-- A ticket is a separate credential with one purpose and a short life: it
-- opens streams, it belongs to one user, and it expires in minutes. Leaking
-- one into a log costs far less than leaking a session.
CREATE TABLE IF NOT EXISTS stream_tickets (
    ticket     VARCHAR PRIMARY KEY,
    user_id    VARCHAR NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS projects (
    id          VARCHAR PRIMARY KEY,
    -- Readable, permanent code (PJ0001). Allocated, never derived from the
    -- name: a name is editable and two projects may share one.
    public_id   VARCHAR,
    name        VARCHAR NOT NULL,
    description VARCHAR,
    owner_id    VARCHAR NOT NULL REFERENCES users(id),
    created_at  TIMESTAMPTZ NOT NULL
);

-- Which projects an assessment is available in. A join table rather than a
-- column, because a KER assessed once is often relevant to several projects
-- and the alternative — copying the record — would give each project its own
-- divergent validation history of the same evidence.
--
-- evaluations.project_id is KEPT as the project the run was STARTED from. It
-- is provenance, not access: visibility is decided here and only here.
CREATE TABLE IF NOT EXISTS evaluation_projects (
    evaluation_id VARCHAR NOT NULL,
    project_id    VARCHAR NOT NULL,
    added_at      TIMESTAMPTZ NOT NULL,
    added_by      VARCHAR,
    PRIMARY KEY (evaluation_id, project_id)
);

-- The capability matrix in force. One row per (rights level, capability) that
-- is ALLOWED; absence means refused. Stored rather than hard-coded because an
-- administrator edits it in the console, and a rule that lives only in source
-- cannot be changed by the person who is accountable for it.
CREATE TABLE IF NOT EXISTS rights_matrix_state (
    id        INTEGER PRIMARY KEY,
    saved_at  TIMESTAMPTZ NOT NULL,
    saved_by  VARCHAR
);

CREATE TABLE IF NOT EXISTS rights_capabilities (
    rights      VARCHAR NOT NULL,
    capability  VARCHAR NOT NULL,
    updated_at  TIMESTAMPTZ NOT NULL,
    updated_by  VARCHAR,
    PRIMARY KEY (rights, capability)
);

CREATE TABLE IF NOT EXISTS project_members (
    project_id VARCHAR NOT NULL REFERENCES projects(id),
    user_id    VARCHAR NOT NULL REFERENCES users(id),
    rights     VARCHAR NOT NULL,          -- full | curator | read_only
    granted_at TIMESTAMPTZ NOT NULL,
    granted_by VARCHAR,
    PRIMARY KEY (project_id, user_id)
);
"""


# ── passwords ────────────────────────────────────────────────────────────────

def hash_password(password: str) -> tuple[str, str, str]:
    """``(hash_hex, salt_hex, params)``. Params travel with the hash."""
    salt = secrets.token_bytes(_SALT_BYTES)
    dk = hashlib.scrypt(password.encode("utf-8"), salt=salt,
                        n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P, dklen=32)
    return dk.hex(), salt.hex(), f"scrypt:{_SCRYPT_N}:{_SCRYPT_R}:{_SCRYPT_P}"


def verify_password(password: str, hash_hex: str, salt_hex: str,
                    params: str) -> bool:
    """Constant-time check against the parameters the hash was made with."""
    try:
        kind, n, r, p = params.split(":")
        if kind != "scrypt":
            return False
        dk = hashlib.scrypt(password.encode("utf-8"), salt=bytes.fromhex(salt_hex),
                            n=int(n), r=int(r), p=int(p), dklen=32)
    except Exception:   # noqa: BLE001 — a malformed record is a failed login
        return False
    return hmac.compare_digest(dk.hex(), hash_hex)


# ── the secret used to encrypt opted-in API keys ─────────────────────────────

def _secret_path() -> str:
    return os.path.join(os.getenv("PONDER_DATA_DIR", "data"), "secret.key")


def server_secret() -> bytes:
    """A per-installation secret, generated on first use at mode 0600.

    What this protects against is disclosure of the database file alone. It does
    NOT protect a key from anyone who can read the filesystem the app runs on,
    and saying otherwise would be the kind of claim that stops people taking the
    real precaution.
    """
    path = _secret_path()
    if os.path.exists(path):
        with open(path, "rb") as fh:
            # Read the bytes EXACTLY. An earlier .strip() here silently
            # truncated any secret whose first or last byte happened to be
            # whitespace (0x09-0x0d, 0x20) — 6 values out of 256 at each end,
            # so ~5% of installations. The process that created the file
            # returned the full 32 bytes while every later read returned a
            # shorter one, and every API key stored before that point
            # decrypted to nothing. It is binary, not text; never strip it.
            return fh.read()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    secret = secrets.token_bytes(32)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as fh:
        fh.write(secret)
    return secret


def encrypt_key(plaintext: str) -> str:
    """Keystream XOR under the server secret, with a random nonce.

    Deliberately simple and deliberately labelled: this is obfuscation at rest
    against database disclosure, not authenticated encryption. A real AEAD would
    need `cryptography`, which cannot be installed into the read-only production
    venv — so the honest move is a scheme whose limits are written down rather
    than one that merely looks stronger.
    """
    nonce = secrets.token_bytes(16)
    data = plaintext.encode("utf-8")
    stream = b""
    while len(stream) < len(data):
        stream += hashlib.sha256(server_secret() + nonce
                                 + len(stream).to_bytes(4, "big")).digest()
    return (nonce + bytes(a ^ b for a, b in zip(data, stream))).hex()


def decrypt_key(blob: str) -> str:
    try:
        raw = bytes.fromhex(blob)
        nonce, data = raw[:16], raw[16:]
        stream = b""
        while len(stream) < len(data):
            stream += hashlib.sha256(server_secret() + nonce
                                     + len(stream).to_bytes(4, "big")).digest()
        return bytes(a ^ b for a, b in zip(data, stream)).decode("utf-8")
    except Exception:   # noqa: BLE001 — an unreadable key is an absent key
        return ""


# ── the caller ───────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Caller:
    """Who is making the request, and what they may do."""
    user_id: str
    email: str
    name: str
    role: str
    session_token: str
    must_change_password: bool = False

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"

    def may(self, capability: str, rights,
            matrix: dict | None = None) -> bool:
        """Whether this caller may perform ``capability`` given their project rights.

        An admin may do anything on any project — that is what the console is
        for. A caller with no membership may do nothing, including read: an
        unscoped read is how one user's assessments leak into another's list.
        """
        if self.is_admin:
            return True
        if rights is None:
            return False
        # The matrix in force, which an administrator can edit. Defaults to the
        # shipped one so an un-updated caller still behaves, but anything
        # deciding real access passes store.capability_matrix() — otherwise an
        # edit in the console would change the console and nothing else.
        table = matrix if matrix is not None else DEFAULT_CAN
        # Every level the caller holds across the projects concerned counts.
        # Choosing one level by rank and testing only that was right while the
        # levels nested; with an editable matrix a curator may hold something
        # full access does not, and the caller holding both must get it.
        held = [rights] if isinstance(rights, str) else list(rights)
        allowed = table.get(capability, frozenset())
        return any(r in allowed for r in held)


#: How long a stream ticket lives. Long enough to cover an EventSource
#: reconnect during a run, short enough that a ticket in a log is stale by the
#: time anyone reads it.
STREAM_TICKET_MINUTES = 15


def new_stream_ticket() -> str:
    return secrets.token_urlsafe(24)


def stream_ticket_expiry() -> datetime:
    return datetime.now(timezone.utc) + timedelta(minutes=STREAM_TICKET_MINUTES)


def new_session_token() -> str:
    return secrets.token_urlsafe(32)


def session_expiry() -> datetime:
    return datetime.now(timezone.utc) + timedelta(days=_SESSION_DAYS)


def new_id() -> str:
    return str(uuid.uuid4())
