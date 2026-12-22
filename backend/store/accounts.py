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
#: Any approved user may create a project and becomes its owner; the owner
#: (``projects.owner_id``) is always a full member and alone renames the
#: project or hands it on. Rights are per project, never per account.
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
    role                 VARCHAR NOT NULL DEFAULT 'user',
    -- 'pending' | 'rejected' | 'user' | 'admin'. A self-registered or
    -- ORCID-created account starts 'pending' and holds nothing until an
    -- administrator approves it; 'rejected' is kept rather than deleted so a
    -- refused account cannot be recreated by signing in again.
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

-- Every administrative mutation, before and after. Append-only: there is no
-- route that updates or deletes a row here, and there is a test that says so.
-- An audit trail an administrator can edit records only what they were willing
-- to leave behind.
--
-- ``subject_*`` is who or what was acted on, ``actor_*`` is who acted. The
-- actor's iD and name are copied in rather than referenced, because a deleted
-- account must not take its own trail with it (OD: deleted users keep iD and
-- name on the audit trail).
CREATE TABLE IF NOT EXISTS admin_audit (
    id           VARCHAR PRIMARY KEY,
    -- ``occurred_at`` rather than ``at``: AT is reserved in DuckDB's parser.
    occurred_at  TIMESTAMPTZ NOT NULL,
    actor_id     VARCHAR,
    actor_name   VARCHAR,
    actor_email  VARCHAR,
    actor_orcid  VARCHAR,
    action       VARCHAR NOT NULL,
    subject_kind VARCHAR NOT NULL,      -- user | project | membership | statement
    subject_id   VARCHAR NOT NULL,
    field        VARCHAR,
    before_value VARCHAR,
    after_value  VARCHAR,
    note         VARCHAR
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

#: What an ORCID-only account carries where a password hash would be. Not an
#: empty string and not NULL: ``verify_password`` parses the parameters and
#: returns False for anything it cannot read, so a sentinel that no password
#: can ever verify against is both a valid column value and a closed door. The
#: owner's decision allows ORCID-only accounts; this is what "no password"
#: means in the table for a DuckDB version that will not drop the NOT NULL.
NO_PASSWORD = "no-password"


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


# ── secrets at rest: authenticated encryption under a key-encryption key ─────
#
# What changed and why. The previous scheme XOR-ed a SHA-256 keystream under a
# secret kept in ``data/secret.key``, beside the database it protected, and was
# honestly labelled as obfuscation. Two properties were missing and both are
# load-bearing.
#
# It was **unauthenticated**: a flipped byte in a stored key produced a
# different key, silently, and ``decrypt_key`` returned "" for anything it could
# not decode — so a corrupted record and an absent one were indistinguishable,
# and a run charged to a mangled key failed at the provider with an error nobody
# could trace back here.
#
# It was **unbound**: the ciphertext said nothing about which row it belonged
# to, so a value copied from one user's row into another's decrypted perfectly
# and the second user's assessments were billed to the first user's account.
#
# AES-256-GCM fixes both: the tag refuses a modified ciphertext, and the record
# id travels as associated data, so a row-swapped value fails to authenticate.
# The key-encryption key lives OUTSIDE the data directory, so a leaked backup of
# ``data/`` is not also a leak of the keys that protect it.

#: Raised instead of returning "" for anything that cannot be decrypted:
#: corrupted, truncated, wrapped under a key that is gone, or moved from
#: another row. The caller decides what to do about it; silently substituting
#: an empty key is how a configuration failure becomes a provider error two
#: layers away.
class SecretUnreadable(RuntimeError):
    pass


class KEKMissing(RuntimeError):
    """No key-encryption key is configured. Named so the message can say so."""


_CIPHER_PREFIX = "v2"
_KEK_ENV = "PONDER_KEK"
_KEK_FILE_ENV = "PONDER_KEK_FILE"


def _is_production() -> bool:
    return (os.getenv("PONDER_ENV") or "development").strip().lower() in (
        "production", "prod")


def _data_dir() -> str:
    return os.path.abspath(os.getenv("PONDER_DATA_DIR", "data"))


def inside_data_dir(path: str) -> bool:
    """Whether ``path`` is the data directory or under it (the KEK must not be)."""
    full, data = os.path.realpath(path), os.path.realpath(_data_dir())
    return full == data or full.startswith(data + os.sep)


def export_kek() -> bytes:
    """The raw key material, for the admin's own download of it (the KEK is
    never part of a backup). Raises KEKMissing when none is configured."""
    return _raw_kek()


def kek_file_path() -> str | None:
    """Where the KEK file is, if one is configured. Never inside ``data/``.

    Checked rather than documented: a key file under the directory that is
    backed up, copied to a laptop and attached to a bug report is not a key
    file, it is a second copy of the plaintext.
    """
    path = (os.getenv(_KEK_FILE_ENV) or "").strip()
    if not path:
        return None
    full = os.path.abspath(path)
    data = _data_dir()
    if inside_data_dir(full):
        raise RuntimeError(
            f"{_KEK_FILE_ENV}={path} is inside PONDER_DATA_DIR ({data}). The "
            f"key-encryption key must live outside the data directory, "
            f"otherwise a backup of the data is a backup of the key.")
    return full


_kek_warned: dict[str, bool] = {}


def _raw_kek() -> bytes:
    """The configured key material, or raise.

    Three sources, in order: the environment variable, a file named by a second
    variable, and — outside production only — the legacy ``data/secret.key``,
    with a warning. The legacy path exists so an installation that predates this
    change still opens; it is not a supported configuration and says so.
    """
    env = (os.getenv(_KEK_ENV) or "").strip()
    if env:
        return env.encode("utf-8")
    path = kek_file_path()
    if path:
        if not os.path.exists(path):
            raise KEKMissing(
                f"{_KEK_FILE_ENV} points at {path}, which does not exist. "
                f"Create it with 32 random bytes, mode 0600.")
        _require_private_mode(path)
        with open(path, "rb") as fh:
            material = fh.read()
        if not material:
            raise KEKMissing(f"{path} is empty.")
        return material
    if _is_production():
        raise KEKMissing(
            f"No key-encryption key. Set {_KEK_ENV} to a long random value, or "
            f"{_KEK_FILE_ENV} to a file holding one, outside PONDER_DATA_DIR. "
            f"Ponder will not start in production without it, because every "
            f"stored provider key would otherwise be protected by a secret "
            f"sitting in the directory that gets backed up.")
    legacy = _legacy_secret_path()
    if os.path.exists(legacy):
        if not _kek_warned.get("legacy"):
            _kek_warned["legacy"] = True
            log.warning(
                "No %s is set; falling back to the legacy %s, which lives "
                "inside the data directory. Development only — set %s before "
                "this installation is reachable by anyone else.",
                _KEK_ENV, legacy, _KEK_ENV)
        with open(legacy, "rb") as fh:
            return fh.read()
    # Last resort, development only: a key file in the operator's home, which
    # is outside the data directory by construction. Created rather than
    # demanded so a fresh checkout runs; announced rather than silent so the
    # person deploying it knows there is a file to carry over or replace.
    path = _dev_kek_path()
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "wb") as fh:
            fh.write(secrets.token_bytes(32))
        log.warning(
            "No %s is set. A development key-encryption key was created at "
            "%s (mode 0600). Set %s explicitly before deploying: a key this "
            "process invented is a key no backup knows about, and losing it "
            "loses every stored provider key.", _KEK_ENV, path, _KEK_ENV)
    _require_private_mode(path)
    with open(path, "rb") as fh:
        return fh.read()


def _dev_kek_path() -> str:
    base = os.getenv("XDG_CONFIG_HOME") or os.path.join(
        os.path.expanduser("~"), ".config")
    return os.path.join(base, "ponder", "kek")


def _derive(material: bytes) -> bytes:
    """A 32-byte key from whatever the operator configured.

    HKDF rather than a bare hash so a short or low-entropy value is at least
    spread over the whole key, and so the same material used for a different
    purpose later cannot produce the same key.
    """
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None,
                info=b"ponder/secret-at-rest/v2").derive(material)


def kek_id(material: bytes | None = None) -> str:
    """A short, public identifier for a key, so rotation can see what it did.

    Derived from the key, never the key itself: it is written into every
    ciphertext, so it has to be safe to read.
    """
    raw = material if material is not None else _raw_kek()
    return hashlib.sha256(b"ponder-kek-id" + raw).hexdigest()[:8]


def _aesgcm(material: bytes | None = None):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    raw = material if material is not None else _raw_kek()
    return AESGCM(_derive(raw)), kek_id(raw)


def kek_configured() -> bool:
    """Whether a key is available, without raising. For the status endpoint."""
    try:
        _raw_kek()
        return True
    except (KEKMissing, RuntimeError):
        return False


def require_kek_at_startup() -> None:
    """Refuse to start when production has no KEK. Called by the startup hook.

    A check at first use would pass startup and then fail the first time a user
    saved a key, which is the worst moment to discover it.
    """
    if _is_production():
        _raw_kek()          # raises KEKMissing, naming PONDER_KEK


def _aad(record_id: str) -> bytes:
    """The associated data binding a ciphertext to its row.

    Empty is not allowed: the whole point is that a value lifted from another
    row fails, and a blank binding would make every row interchangeable again.
    """
    rid = (record_id or "").strip()
    if not rid:
        raise ValueError("A secret must be bound to the record it belongs to; "
                         "pass the row's id as aad.")
    return b"ponder/v2/" + rid.encode("utf-8")


def encrypt_secret(plaintext: str, *, aad: str, material: bytes | None = None) -> str:
    """``v2:<kid>:<base64(nonce||ciphertext||tag)>``.

    The key id is in the clear on purpose: rotation has to be able to tell which
    rows are still wrapped under the old key without trying to decrypt them.
    """
    import base64
    cipher, kid = _aesgcm(material)
    nonce = secrets.token_bytes(12)
    blob = nonce + cipher.encrypt(nonce, plaintext.encode("utf-8"), _aad(aad))
    return f"{_CIPHER_PREFIX}:{kid}:{base64.b64encode(blob).decode('ascii')}"


def decrypt_secret(blob: str, *, aad: str, material: bytes | None = None) -> str:
    """The plaintext, or ``SecretUnreadable``. Never "".

    Every failure is the same exception with a message that names the cause for
    the operator and discloses nothing to a caller: which key wrapped the value
    is already public, and whether it was tampered with or mis-bound tells an
    attacker nothing they could not learn by trying.
    """
    import base64
    raw = (blob or "").strip()
    if not raw:
        raise SecretUnreadable("No stored secret.")
    parts = raw.split(":", 2)
    if len(parts) != 3 or parts[0] != _CIPHER_PREFIX:
        raise SecretUnreadable(
            "Stored secret is not in the v2 envelope format. Run "
            "scripts/migrate_secrets.py to re-wrap values written before "
            "authenticated encryption was introduced.")
    _, kid, body = parts
    cipher, current = _aesgcm(material)
    if kid != current:
        raise SecretUnreadable(
            f"Stored secret was wrapped under key {kid}; the configured key is "
            f"{current}. Run scripts/rotate_kek.py, or restore the old key.")
    try:
        payload = base64.b64decode(body, validate=True)
        return cipher.decrypt(payload[:12], payload[12:], _aad(aad)).decode("utf-8")
    except Exception as exc:    # noqa: BLE001 — every failure is one answer
        raise SecretUnreadable(
            "Stored secret failed authentication: it has been modified, "
            "truncated, or moved from another record.") from exc


def is_encrypted(blob: str | None) -> bool:
    return bool(blob) and str(blob).startswith(_CIPHER_PREFIX + ":")


# ── the legacy scheme, kept only so migration can read it ────────────────────

def _legacy_secret_path() -> str:
    return os.path.join(os.getenv("PONDER_DATA_DIR", "data"), "secret.key")


#: Kept under its old name because ``scripts/migrate_secrets.py`` is the only
#: caller left and it needs to read what the old code wrote.
def _legacy_server_secret() -> bytes:
    path = _legacy_secret_path()
    if not os.path.exists(path):
        raise SecretUnreadable(f"No {path}; nothing written by the old scheme "
                               f"can be read.")
    with open(path, "rb") as fh:
        return fh.read()


def legacy_decrypt(blob: str) -> str:
    """Read a value written by the pre-v2 keystream scheme. Migration only."""
    try:
        raw = bytes.fromhex(blob)
    except Exception as exc:    # noqa: BLE001
        raise SecretUnreadable("Not a legacy ciphertext.") from exc
    nonce, data = raw[:16], raw[16:]
    secret = _legacy_server_secret()
    stream = b""
    while len(stream) < len(data):
        stream += hashlib.sha256(secret + nonce
                                 + len(stream).to_bytes(4, "big")).digest()
    try:
        return bytes(a ^ b for a, b in zip(data, stream)).decode("utf-8")
    except Exception as exc:    # noqa: BLE001
        raise SecretUnreadable("Legacy ciphertext did not decode.") from exc


# ── the names the rest of the app uses ───────────────────────────────────────

def encrypt_key(plaintext: str, *, aad: str) -> str:
    """A user's provider key, bound to the user id it is stored against."""
    return encrypt_secret(plaintext, aad=aad)


def decrypt_key(blob: str, *, aad: str) -> str:
    """The provider key, or ``SecretUnreadable``.

    The signature changed with the scheme: ``aad`` is required, because a
    binding the caller may omit is a binding that will be omitted.
    """
    return decrypt_secret(blob, aad=aad)


# ── one-way values: tokens are stored as digests, never as tokens ────────────

def token_digest(token: str) -> str:
    """SHA-256 of a session token or stream ticket, hex.

    A session token is a bearer credential: whoever reads the row can use it.
    Storing the digest means a leaked database, backup or write-ahead log
    yields no usable session, and costs one hash per request to look up.

    No salt and no password KDF, deliberately. The token is 32 random bytes
    from ``secrets``, so there is no dictionary to attack and a slow hash would
    only tax the server once per request.
    """
    return hashlib.sha256((token or "").encode("utf-8")).hexdigest()


# ── ending sessions: the one place that deletes from ``sessions`` ────────────

def end_sessions(conn, callback=None, *, digest: str | None = None,
                 user_id: str | None = None) -> None:
    """Delete one session (by digest) or every session of a user.

    The rows are deleted first, then ``callback(digests, user_id, revoked)``
    runs in a ``finally`` so whatever is held for the session (the in-memory
    full-text cache) is emptied even if the delete fails, and a request cannot
    recreate it between the purge and the delete (a dead session gets no
    workspace). ``revoked`` is True when a user's sessions are cut off
    wholesale. A callback that fails is logged: a session must still end.
    ``tests/unit/test_session_choke_point.py`` fails on any other
    ``DELETE FROM sessions``.
    """
    if (digest is None) == (user_id is None):
        raise ValueError("name exactly one of digest and user_id")
    if digest is not None:
        rows = conn.execute("SELECT token,user_id FROM sessions WHERE token=?",
                            [digest]).fetchall()
        digests, owner, revoked = [r[0] for r in rows], (rows[0][1] if rows else None), False
    else:
        rows = conn.execute("SELECT token FROM sessions WHERE user_id=?",
                            [user_id]).fetchall()
        digests, owner, revoked = [r[0] for r in rows], user_id, True
    try:
        if digest is not None:
            conn.execute("DELETE FROM sessions WHERE token=?", [digest])
        else:
            conn.execute("DELETE FROM sessions WHERE user_id=?", [user_id])
    finally:
        if callback is not None and (digests or revoked):
            try:
                callback(digests, owner, revoked)
            except Exception:    # noqa: BLE001 - the session must still end
                logging.getLogger(__name__).exception("on_session_ended failed")


# ── file modes (LS-32) ───────────────────────────────────────────────────────

#: Files that must never be group- or world-readable, relative to the data
#: directory. Glob patterns, because the write-ahead log and the rotated keys
#: carry suffixes the application does not choose.
PRIVATE_PATTERNS = ("*.duckdb", "*.duckdb.wal", "*.wal", "settings.json",
                    "secret.key", "*.key", "*.bak", "backups/*/*", "ledger*",
                    "*.secrets", "*.secrets.lock", "*.erasures",
                    # Timestamped copies (pre-migration, pre-split): they hold
                    # everything the live files do. "*.duckdb" does not match
                    # them because they end in a timestamp.
                    "*.duckdb.pre-*",
                    # Restore sets the live files aside as <name>.replaced-<stamp>
                    # and the split keeps <main>.pre-split-backup-<ts>/ (files
                    # one level down): both hold every personal datum.
                    "*.replaced-*", "*.pre-split-backup-*/*")
# The assessments and statements files are shareable only through the filtered
# release export (backend/export/release.py), never as files; releases/<stamp>/
# is deliberately not private because it is that shareable output.


def _require_private_mode(path: str) -> None:
    mode = os.stat(path).st_mode & 0o777
    if mode & 0o077:
        raise RuntimeError(
            f"{path} is mode {mode:04o}: readable by users other than the one "
            f"running Ponder. Set it to 0600 and re-run.")


def harden_file(path: str) -> None:
    """Make one file private, if it exists. Never raises on a missing file."""
    try:
        if os.path.exists(path):
            os.chmod(path, 0o600)
    except OSError as exc:      # noqa: BLE001 — a mode we cannot set is reported
        log.warning("could not set mode 0600 on %s: %s", path, exc)


def audit_data_dir_modes(data_dir: str | None = None) -> list[str]:
    """Every file under the data directory that others can read.

    Returned rather than raised, so the startup hook can report all of them at
    once: fixing them one restart at a time is how the third one gets left.
    """
    import glob
    base = os.path.abspath(data_dir or _data_dir())
    bad: list[str] = []
    if not os.path.isdir(base):
        return bad
    if os.stat(base).st_mode & 0o077:
        bad.append(f"{base} (directory, mode "
                   f"{os.stat(base).st_mode & 0o777:04o})")
    for pattern in PRIVATE_PATTERNS:
        for path in glob.glob(os.path.join(base, pattern)):
            if os.path.isfile(path) and os.stat(path).st_mode & 0o077:
                bad.append(f"{path} (mode {os.stat(path).st_mode & 0o777:04o})")
    return sorted(set(bad))


def harden_data_dir(data_dir: str | None = None) -> list[str]:
    """Set 0600 on everything that should be private, and report what moved."""
    import glob
    base = os.path.abspath(data_dir or _data_dir())
    moved: list[str] = []
    if not os.path.isdir(base):
        return moved
    if os.stat(base).st_mode & 0o077:
        os.chmod(base, 0o700)
        moved.append(base)
    for pattern in PRIVATE_PATTERNS:
        for path in glob.glob(os.path.join(base, pattern)):
            if os.path.isfile(path) and os.stat(path).st_mode & 0o077:
                harden_file(path)
                moved.append(path)
    return sorted(set(moved))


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
        return self.role == ADMIN

    @property
    def is_approved(self) -> bool:
        """Whether this account has been admitted to the installation.

        An administrator is approved by definition: the seeded one has nobody
        to approve it, and an account that can approve others but not act
        itself would be a tier nobody asked for.
        """
        return self.role in APPROVED_ROLES

    @property
    def is_pending(self) -> bool:
        return self.role == PENDING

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


# ── the administrative audit trail (NS-04) ──────────────────────────────────

#: Actions the trail records. A closed set, so a grep for an action finds every
#: place that writes it and the console can label them all.
AUDIT_ACTIONS = (
    "user.create", "user.approve", "user.reject", "user.role",
    "user.disable", "user.enable", "user.password", "user.email",
    "user.profile", "user.delete", "user.link_orcid",
    "project.create", "project.update", "project.delete", "project.transfer",
    "membership.grant", "membership.revoke", "membership.request",
    "statement.update", "statement.delete", "item.delete", "visibility.change",
    "rights_matrix.change", "reconcile.repair", "licence.backfill",
    "paper.confirm",
    "claim_link.confirm", "claim_link.reject", "claim_link.undo",
)


def record_audit(conn, *, actor, action: str, subject_kind: str,
                 subject_id: str, field: str | None = None,
                 before: object = None, after: object = None,
                 note: str | None = None) -> str:
    """Write one audit row. Append-only; nothing in this module updates one.

    The actor's name, address and iD are COPIED rather than referenced. A
    foreign key would be the tidier schema and would also mean that deleting an
    account erased the record of what it did, which is the opposite of what an
    audit trail is for (owner decision: a deleted user keeps iD and name on the
    trail).

    Values are stringified and never truncated silently: a before/after pair
    that does not round-trip is a trail that cannot be used to undo anything.
    Password material is never passed here — the callers write the word
    "changed", because a trail holding old passwords is a credential store with
    a different name.
    """
    if action not in AUDIT_ACTIONS:
        raise ValueError(f"unknown audit action: {action}")
    row_id = new_id()
    conn.execute(
        "INSERT INTO admin_audit (id,occurred_at,actor_id,actor_name,"
        "actor_email,actor_orcid,action,subject_kind,subject_id,field,"
        "before_value,after_value,note) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
        [row_id, datetime.now(timezone.utc),
         getattr(actor, "user_id", None), getattr(actor, "name", None),
         getattr(actor, "email", None), getattr(actor, "orcid", None),
         action, subject_kind, subject_id, field,
         None if before is None else str(before),
         None if after is None else str(after), note])
    return row_id


def count_admins(conn, *, excluding: str | None = None) -> int:
    """Enabled administrators, optionally ignoring one account.

    Used by the last-admin guard. Counting the ENABLED ones matters: an
    installation whose only other administrator is disabled has one
    administrator, not two, and the guard that cannot see that is the guard
    that lets the last one demote themselves.
    """
    sql = ("SELECT COUNT(*) FROM users WHERE role='admin' "
           "AND (disabled IS NULL OR disabled = FALSE)")
    params: list = []
    if excluding:
        sql += " AND id <> ?"
        params.append(excluding)
    return int(conn.execute(sql, params).fetchone()[0])


# ── account tiers (NS-01) ────────────────────────────────────────────────────
#
# Two axes that are easy to confuse and must not be. ``role`` is the account's
# standing in the installation; ``rights`` is what it holds inside one project.
# An account can be an administrator with no project membership, and a project
# member with no standing at all.
#
# The tier that was missing is the one between "has a session" and "is a user
# of this installation". Any approved user creates projects, but membership of
# someone else's project is requested and approved (NS-05), so an
# account exists before anyone has agreed that it should. Until then it must be
# able to see its own status and nothing else — not the model list, not the
# reference lookups that spend an upstream quota, and not the project picker.

PENDING = "pending"
REJECTED = "rejected"
USER = "user"
ADMIN = "admin"
ROLES = (PENDING, REJECTED, USER, ADMIN)

#: The roles an administrator may set, and what the console calls them.
ROLE_LABEL: dict[str, str] = {
    PENDING: "Awaiting approval",
    REJECTED: "Refused",
    USER: "User",
    ADMIN: "Administrator",
}

#: Roles that may use the installation. Membership of this set is the whole
#: meaning of the ``approved`` tier.
APPROVED_ROLES = frozenset({USER, ADMIN})


def is_approved(role: str) -> bool:
    return role in APPROVED_ROLES


#: How long a stream ticket lives. Long enough to cover an EventSource
#: reconnect during a run, short enough that a ticket in a log is stale by the
#: time anyone reads it.
STREAM_TICKET_MINUTES = 15


def new_stream_ticket() -> str:
    return secrets.token_urlsafe(24)


def stream_ticket_expiry() -> datetime:
    return datetime.now(timezone.utc) + timedelta(minutes=STREAM_TICKET_MINUTES)


def new_admin_password() -> str:
    """A password for the seeded administrator, chosen by the machine.

    URL-safe base64 of 18 random bytes: 144 bits, nothing to memorise, and
    nothing to guess. It is shown once at first start and is flagged
    ``must_change_password``, so it is a way in rather than a credential.
    """
    return secrets.token_urlsafe(18)


def new_session_token() -> str:
    return secrets.token_urlsafe(32)


def session_expiry() -> datetime:
    return datetime.now(timezone.utc) + timedelta(days=_SESSION_DAYS)


def new_id() -> str:
    return str(uuid.uuid4())
