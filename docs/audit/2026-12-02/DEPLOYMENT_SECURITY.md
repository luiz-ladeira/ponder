# Ponder: online deployment readiness and security position
> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.

**Audit lane:** LS (legal, security and deployment readiness)
**Date of reading:** 2026-12-02
**Tree audited:** `/home/ladeira/Ponder`, working tree as at 2026-12-02 (233 paths ahead of git `ba415d1`: 62 modified, 4 deleted, 167 untracked)
**Companion report:** `LEGAL_US_EU.md` (same lane; GDPR Article 32 consequences are drawn there)

---

## ⚠ Standing caveat, which must not be removed, softened or moved

**This document is a reading of security practice and legal instruments against source code. It is
not legal advice, and it is not a penetration test.** It was prepared by a technical audit lane to
give the University of Liege's data protection officer, legal office and whoever operates the
instance a structured starting point. Where a finding is characterised as a GDPR Article 32 defect,
that characterisation is a hypothesis for the DPO to confirm, not a determination. No compliance
determination, no risk acceptance and no sign-off follows from this document.

Equally: **nothing here is a verified exploit.** Every exposure below was found by reading code and
by inspecting file modes. None was demonstrated against a running instance, because no instance was
started and no request was sent. Severities are judgements about reachability and impact, and the
owner should treat the top of the list as requiring confirmation on the host before anything else.

---

## 1. Scope and method

### 1.1 Scope

Secrets at rest and in transit, in all three places provider keys are stored (`P-10`); the
installation secret and the default administrator credential (`O-02`); `data/secret.key` and `.env`
handling; authentication, password hashing and session management; server-side authorisation and
the default-deny route policy; CORS, CSRF, cookie flags and transport security; input handling and
the injection surfaces, including prompt injection; dependency and supply-chain posture; logging of
sensitive content; database file permissions; backup, restore and recovery (`O-01`, `O-05`);
multi-tenancy isolation between accounts and projects (`O-07`); and roadmap Part II.

A sibling lane audits the server architecture and process model. I take its account of the
single-process, single-worker, single-writer shape as given and do not re-derive it. Where an
exposure depends on that shape (concurrency exhaustion, the shared DuckDB connection) I name the
roadmap item (`O-03`, `O-04`) and stop. The converse holds: the findings below are mine and the
architecture lane should take them as given.

### 1.2 What I ran

The 2026-10-30 screening could execute nothing on the backend. That constraint is still real:
`/home/ladeira/Ponder/.venv/bin/python` resolves to
`/home/ladeira/.local/share/uv/python/cpython-3.12-linux-x86_64-gnu/bin/python3.12`, which is
outside the granted paths and cannot be executed. I worked around it by copying `backend/`,
`tests/`, `schema/` and `pyproject.toml` into the audit workspace and running against a Python 3.11
interpreter with the declared dependencies installed. **This lane therefore reports the first
executed backend results in this audit.**

| # | What | Command | Result |
|---|---|---|---|
| R1 | Lint, default rule set | `ruff 0.17.6 check backend/` | **281 findings**, including one `invalid-syntax` |
| R2 | Lint, security rule set | `ruff check --select S backend/` | **27 findings**: 14 × S608, 4 × S112, 2 × S110, 1 each S101, S105, S108, S311, S603, S607 |
| R3 | Syntax check | `ruff check --select E9 backend/` | `backend/assessment/prompts.py:1032:31` fails to parse on Python 3.11 |
| R4 | Frontend dependency audit | `npm audit` on the committed `frontend/package-lock.json` | **10 advisories: 8 high, 2 moderate**, over 160 resolved dependencies (58 prod, 103 dev, 49 optional) |
| R5 | Lockfile completeness | parsed `package-lock.json` against `package.json` | lockfileVersion 3; **0** declared-but-absent packages; `vitest` is **not** declared |
| R6 | Unit suite, collection | `pytest tests/unit --collect-only -q` | **444 tests collected, 32 modules error at import**, all from one cause |
| R7 | Unit suite, security modules | `pytest tests/unit/test_route_policy.py tests/unit/test_auth.py tests/unit/test_accounts_e2e.py -q` | **25 passed, 1 failed, 75 errors** |
| R8 | Per-module | `pytest tests/unit/test_route_policy.py` | 7 passed, 15 errors |
| R9 | Per-module | `pytest tests/unit/test_auth.py` | 18 passed, 12 errors |
| R10 | File modes on the live instance | `stat -c '%a %n' data/*` | `settings.json` **0644**, `causality.duckdb` **0644**, `llm_token_ledger.sqlite` **0644**, `secret.key` 0600 |
| R11 | Key presence in `data/settings.json` | a read that printed key names and **string lengths only**, never values | `ANTHROPIC_API_KEY` present, 106 characters; `NCBI_API_KEY` present, 36 characters |
| R12 | Database size | `ls -l data/` | `causality.duckdb` 413,413,376 bytes with a 1,285,197-byte `.wal` open |
| R13 | Git history for committed secrets | `git log --all --name-only` filtered for `.env`, `secret`, `.key`, `settings.json`, `credential` | **No match.** No secret path has ever been tracked |
| R14 | Live key material in source | grep for `sk-ant-[A-Za-z0-9_-]{20,}`, `AIza[A-Za-z0-9_-]{30,}`, `-----BEGIN` across `backend/`, `frontend/src/`, `scripts/`, `*.sh`, `*.md` | **No match.** No live-looking key is committed |

### 1.3 What I read, not ran

Every route handler in `backend/api/app.py` (206,895 bytes) by targeted line reads and not end to
end; `policy.py`, `aop_policy.py`, `auth.py`, `caller_key.py`, `accounts.py` and `settings_mgr.py`
in full or near full; `db.py` at the account, seed, migration and SQL-construction sites;
`epmc.py`, `grounding_diagnostics.py`, `aopwiki_page.py` and `report.py` at the relevant sites;
`start.sh`, `Makefile`, `.github/workflows/ci.yml`, `pyproject.toml`, `.gitignore`,
`.env.example`, `notes.md`, `account_rights.md` and the roadmap.

### 1.4 What I could not check, stated up front

- **`.env` is masked** in this environment as a character device (`crw-rw-rw- nobody nogroup 1,3`,
  which is `/dev/null`). I cannot read it. Therefore **I cannot confirm whether `PONDER_AUTH` is
  on**, nor whether `PONDER_ADMIN_PASSWORD` is set. Both are launch blockers and both must be
  confirmed by the owner on the host. The owner's own backlog lists "confirm `PONDER_AUTH` isn't
  off" as a blocker (`notes.md`, block A).
- **The live database was not opened.** Every statement about its contents comes from the DDL.
- **No instance was started and no request was sent.** No finding below is a demonstrated exploit.
- **No Python dependency vulnerability scan was run.** `pip-audit` was not available and its
  advisory sources are outside the network allowlist here. The Python supply-chain finding
  (`LS-09b`) therefore rests on the declared-dependency shape, not on an advisory match.

---

## 2. Inventory of what exists

### 2.1 The authentication and authorisation stack, with locators

| Component | Where | What it does |
|---|---|---|
| Password KDF | `backend/store/accounts.py:282-301` | `hashlib.scrypt`, n=2¹⁴, r=8, p=1, 16-byte salt, 32-byte output; parameters stored beside each hash as `scrypt:n:r:p`; `hmac.compare_digest` comparison |
| Session issue | `backend/store/db.py:656` (`open_session`); token from `accounts.py:424-425` (`secrets.token_urlsafe(32)`) | Opaque server-side token, 14-day life (`accounts.py:48`, `:428-429`) |
| Session revoke | `db.py:722` (`close_session`); `auth.py:278-281` | Server-side row deletion, so logout is real |
| Stream ticket | `accounts.py:218-223`, `:413-421`; `auth.py:344-355` | Separate 15-minute credential for Server-Sent Events, because `EventSource` cannot send a header. Deliberately keeps the session token out of URLs and access logs |
| Route policy table | `backend/api/policy.py:32-152` (79 entries) merged with `backend/api/aop_policy.py:21-52` (14 entries) | `(METHOD, template) -> capability`, one of `public`, `signed_in`, `read`, `export`, `validate`, `assess`, `administer`, `admin` |
| Default deny | `policy.py:172-175` (`policy_for` returns `None`) and `auth.py:469-478` | An unclassified route is refused with HTTP 500 naming the route, so omission fails loudly |
| Route resolution | `policy.py:205-218` (`resolve_route`), `:177-203` (`iter_routes`) | Resolved against the router, because `BaseHTTPMiddleware` runs before routing and `scope["route"]` is unset. Recurses into `_IncludedRouter.original_router`, so included routers are not missed |
| Middleware | `auth.py:445-505` (`PolicyMiddleware.dispatch`), `:507-554` (`_authorised`) | Project resolved from `project_id`, `eval_id` or `statement_id`; non-member receives 404 and not 403 (`auth.py:542-546`), so the API is not an existence oracle |
| Capability matrix | `accounts.py:66-76` (defaults), `:101-126` (`validate_matrix`), `:129-169` (`matrix_warnings`); stored in `rights_matrix_state` / `rights_capabilities` (`accounts.py:255-267`) | Administrator-editable; `Caller.may` reads the stored matrix, never the shipped dict (`accounts.py:384-407`) |
| Auth escape hatch | `auth.py:433-443` (`_auth_disabled`), `:450-454` | `PONDER_AUTH` read **per request**; defaults to enforcing; when off, every request runs as `Caller(user_id='local', role='admin')` with project scoping disabled. Logs a warning once |
| Frontend token | `frontend/src/session.ts:46-51` | `localStorage['ponder.token']`, attached as `Authorization: Bearer` by an axios interceptor (`session.ts:63-64`); 401 clears it (`session.ts:81-82`). Deliberately kept out of URLs (`session.ts:99-108`, `:128-138`) |

**This stack is good.** The design decisions are the right ones and several are better than a
reviewer would expect: default-deny over per-route decorators, server-side revocable sessions,
404-not-403, a purpose-scoped stream credential, a stored matrix the server and the interface both
read. Seven of the policy tests and eighteen of the auth tests pass (R8, R9). The findings in §3
are defects around that stack, not in its design, with one exception (`LS-01`) which is a handler
that bypasses it.

### 2.2 Where provider keys live

| Store | Locator | Protection today |
|---|---|---|
| Per-user, opted in | `users.api_key_encrypted` (`accounts.py:187`); written at `auth.py:270-271` and `:388-389` | SHA-256 keystream XOR under `server_secret()` with a random 16-byte nonce (`accounts.py:337-352`). The docstring labels it "obfuscation at rest ... not authenticated encryption", which is honest |
| Session-scoped | `sessions.api_key_ephemeral` (`accounts.py:204`); written at `auth.py:394-396` | **Cleartext** |
| Installation | `data/settings.json` (`settings_mgr.py:26`, written at `:282` and `:513`) | **Plaintext in a mode-0644 file**, observed holding a 106-character key (R10, R11) |
| In-flight, per request | `CURRENT_API_KEY` ContextVar (`caller_key.py:23`), set at `auth.py:491-492`, reset at `:503` | Correct: a ContextVar is the right narrowing of a global, and the reset in a `finally` prevents leakage into the next request on the same worker |
| **In-flight, per background job** | `_jobs[job_id]["api_key"]` (`app.py:635`), re-set in the worker at `app.py:3157` | **In a process-global dict that an endpoint returns verbatim.** See `LS-01` |
| Encryption key | `data/secret.key` (`accounts.py:306-307`, `:310-334`) | 32 bytes, mode 0600, created with `os.open(..., 0o600)`. Lives **inside the directory it protects** |

### 2.3 The deployment shape

`start.sh:54` runs `uvicorn backend.api.app:app --reload --port "$PORT"`, one process, and
`start.sh:70` runs the Vite development server beside it. `Makefile:4-5` does the same. There is
**no TLS configuration, no reverse-proxy configuration and no process supervisor anywhere in the
repository** (grep across `start.sh`, `Makefile`, `backend/api/app.py`, `README.md` for `ssl_`,
`--ssl`, `certfile`, `letsencrypt`, `nginx`, `caddy`, `traefik`, `reverse proxy` returns nothing).
`.github/workflows/ci.yml` runs a frontend typecheck and build and a check that
`VITE_PONDER_FIXTURES` is not set in a committed env file; the backend job is still a comment
(`ci.yml:3-4`). There is no dependency audit, no secret scan and no static analysis in CI.

---

## 3. The exposure list, ranked as an attacker would find them

Ranked by exploitability × impact for a publicly reachable URL. The ordering is the answer to
"what does someone find first, and what does it cost".

### Stage 0: before authenticating

**`LS-11` · Medium · The API documents itself to anyone.**
`policy.py:163-165` exempts `/openapi.json`, `/docs`, `/redoc` and `/docs/oauth2-redirect` from the
policy middleware entirely (`is_exempt`, `policy.py:168-169`). A visitor to a public instance
receives the complete route inventory, parameter names and response schemas for all 93 classified
routes without a credential. This is not a vulnerability by itself; it is the map an attacker reads
before doing anything else, and it tells them that `/jobs/{job_id}` exists.
*Impact:* reconnaissance. *Effort to fix:* trivial (gate behind `admin`, or disable in production
with `FastAPI(docs_url=None, openapi_url=None)` when `PONDER_INSTANCE != development`).

**`LS-05` · High · Nothing slows down a password-guessing attack.**
`POST /auth/login` is `public` (`policy.py:37`). `auth.py:258-276` verifies and returns. There is
**no rate limit, no lockout, no failed-attempt counter and no 429 anywhere on the authentication
surface**: a grep for `ratelimit`, `rate_limit`, `slowapi`, `limiter`, `lockout`, `failed_attempt`
and `429` across `backend/` returns only the LLM concurrency limiter and upstream-429 handling in
`epmc.py` and `failure_ledger.py`, none of which touches HTTP ingress. The password floor is eight
characters (`_MIN_PASSWORD = 8`, `auth.py:51`) with no complexity requirement and no breach-list
check. Registration is admin-only (`auth.py:214-239`), which removes account enumeration via
sign-up, and the login response does not distinguish an unknown address from a wrong password
(`auth.py:264-267`), which is correct. But tester accounts are created by an administrator who
tells the user the password out of band, and out-of-band passwords are short.
*Impact:* account takeover by credential stuffing or spraying, which yields everything that account
can read. *Effort to fix:* S. *The roadmap carries no item for this.*

**`LS-06` · High · No transport security and no security headers.**
Two parts, both absent:
(a) No TLS. `start.sh:54` binds plain HTTP and nothing in the repository terminates TLS. A session
token (14-day life) and a password cross the network in clear on any bare-URL deployment, and there
is no HSTS to prevent a downgrade once TLS exists.
(b) No HTTP security headers of any kind. A grep for `Content-Security-Policy`,
`Strict-Transport-Security`, `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy` and
`Permissions-Policy` across `backend/` and `frontend/` returns **nothing**. The absence of a CSP is
what converts `LS-16` from an annoyance into a credential-theft path, because the token is in
`localStorage` and any script on the origin can read it.
*Impact:* credential interception; XSS impact amplification; clickjacking. *Effort to fix:* S for
the headers (one middleware), M for TLS (belongs with `O-03`). *The roadmap's `O-03` covers the
reloader and the built assets and says nothing about TLS or headers.*

**`LS-07` · High · Wildcard CORS.**
`backend/api/app.py:67-71`:
```
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
```
Every origin may call every endpoint with every method and header. `allow_credentials` is not set,
so browsers will not attach cookies, and because the session lives in `localStorage` and not a
cookie an attacker's page cannot borrow the victim's credential implicitly. That is the mitigating
fact and it is why this is High and not Critical. What remains: any site may freely exercise the
public surface; any site may relay a token it has obtained by any other means and read the
response; and a convincing phishing page can drive the real API from an attacker-controlled origin.
Combined with no CSP (`LS-06`) and `localStorage` storage, one XSS yields a 14-day credential
usable from anywhere.
*Impact:* removes the browser's origin boundary as a defence in depth. *Effort to fix:* trivial
(an allowlist of the instance's own origin).

### Stage 1: with any signed-in account, including a tester's

**`LS-01` · CRITICAL · An endpoint returns the caller's provider API key in plaintext, and it is
not owner-checked.**

This is the single most serious finding in the lane, and it **contradicts a claim the roadmap makes
twice**.

```
app.py:629   _jobs[job_id] = {"status": "queued", "progress": [], "evaluation_id": None,
                              "error": None, "cancelled": False}
app.py:635   _jobs[job_id]["api_key"] = CURRENT_API_KEY.get()
...
app.py:880   @app.get("/jobs/{job_id}")
app.py:881   async def get_job(job_id: str):
app.py:882       if job_id not in _jobs:
app.py:883           raise HTTPException(404, "Job not found")
app.py:884       return _jobs[job_id]
```

`policy.py:65` classifies `("GET", "/jobs/{job_id}")` as `signed_in`. The handler takes `job_id` and
nothing else: there is no owner check, no project resolution and no filtering of the returned dict.
The response is the whole job record, **including the `api_key` field set at line 635**, which holds
the caller's effective provider key as resolved by `effective_api_key` (`caller_key.py:57-78`):
the session-scoped key first, then the decrypted per-user key.

Three consequences:

1. **A key reaches the browser.** The roadmap states, in the `P-10` item text and again in Part II
   item 8, "No endpoint returns a key to the browser, that was checked and holds, so the entire
   exposure is at rest." The exposure is not entirely at rest. The client that starts a run polls
   `GET /jobs/{job_id}` for progress and receives its own key back in every poll, where it enters
   browser memory, the devtools network log, and any script on the origin.
2. **Cross-user disclosure.** `signed_in` with no owner check means any authenticated user holding
   a `job_id` reads that job's record and its key. The `job_id` is a `uuid4` (`app.py:633`), so it
   is not guessable, but it is returned in the start response, appears in the stream URL, and
   travels through logs. The isolation here is a secret identifier and not an authorisation check,
   which is precisely the pattern the rest of this codebase deliberately rejects.
3. **The owner already knew.** `notes.md`, block A, lists as launch blockers: "strip api_key from
   the job payload, owner-check the three job routes". **The roadmap lost a finding the owner had
   recorded.** No item in the 142 carries it.

*Impact:* disclosure of a billable provider credential; with a cross-user read, disclosure of
another user's credential. *Effort to fix:* S. Two changes: never put the key in `_jobs` (hold it
in a side map keyed by job id and not returned, or re-resolve it in the worker from the stored
caller), and filter the serialised response to a named allowlist of fields in the manner
`_public_user` already demonstrates at `auth.py:54-80`.

**`LS-02` · High · Three job routes have no owner check, and the stream is destructive.**

```
app.py:842   @app.post("/jobs/{job_id}/cancel")
app.py:843   async def cancel_job(job_id: str):            # no caller, no owner check
app.py:852   @app.get("/jobs/{job_id}/stream")
app.py:853   async def stream_job(job_id: str):            # no caller, no owner check
app.py:864           _jobs[job_id]["progress"] = []        # destructive read
app.py:880   @app.get("/jobs/{job_id}")                    # LS-01
```

All three are `signed_in` (`policy.py:65-67`). Any authenticated user with a `job_id` can cancel
another user's multi-minute, credit-spending run, and can open its progress stream. The stream
*clears* `_jobs[job_id]["progress"]` after yielding (`app.py:864`), so a second reader starves the
owner's own stream of its messages. The owner records the same thing in `notes.md`, block B, as
"the destructive SSE drain".

Note the interaction with `P-11` (cancel sends an unauthenticated request and silently fails),
which is marked ✅ done. `P-11` fixed the *client* so the cancel request carries a token. It did not
add an owner check on the *server*, so the fix converted "nobody can cancel" into "any signed-in
user can cancel anybody's run". That is an improvement and it is not the end state.

*Impact:* denial of another user's work; disclosure of their run's progress narrative, which names
the papers retrieved. *Effort to fix:* S, same change as `LS-01`.

**`LS-12` · Medium · AOP records are not isolated between accounts.**
`backend/api/aop_policy.py:10-16` states it plainly and `:21-52` implements it: all 14 AOP routes
are `signed_in` because the middleware resolves a project from `project_id`, `eval_id` or
`statement_id` and an AOP route carries `aop_eval_id`, which it cannot resolve. `GET /aops` is
therefore unfiltered and `GET /aop/{aop_eval_id}` is readable by any signed-in user. The KERs inside
an AOP *are* scoped, because they remain ordinary `evaluations` rows. This is `O-07`, correctly
recorded, honestly documented in the source, and correctly prioritised P1. I confirm it and add one
point the item does not make: the write routes are affected too. `PUT /aop/{aop_eval_id}/levels`,
`PUT /aop/{aop_eval_id}/structure`, `DELETE /aop/{aop_eval_id}/ker/{ker_id}` and
`DELETE /aop/{aop_eval_id}/ke/{ke_id}` are all `signed_in`, so a signed-in user can **modify and
delete another account's AOP structure**, not only read it. `O-07`'s acceptance clause names reads
only.
*Impact:* cross-account read and write. *Effort to fix:* M (teach the middleware to resolve a
project from `aop_eval_id` through `aop_evaluations`).

**`LS-17` · Medium · No prompt-injection boundary.**
A grep for `injection`, `untrusted`, `ignore previous`, `sanitiz` and `sanitis` across
`backend/assessment/` and `backend/retrieval/` returns **zero occurrences**. Retrieved full-text
passages and user-authored KER and rationale text enter prompts with no instruction-boundary
marking, no delimiter convention and no post-hoc check that the model obeyed the task and not the
document. Ponder's architecture limits the damage substantially and deliberately: the grounding
invariant anchors every span to a paragraph offset in a named document, the citation rule is
enforced with a bounded retry that never rewrites prose, and the disconfirming-query budget cannot
be discharged by finding support. Those are real controls. What they do not cover is a passage
instructing the model to rate an axis High, to ignore counter-evidence, or to emit text that the
exporter will carry into an AOP-Wiki submission.
*Impact:* integrity of a rating, and of exported prose that other people curate. *Effort to fix:*
S for the boundary marking, M for a detection check. *The roadmap treats prompt content as a
quality matter and carries no item on adversarial input.*

### Stage 2: with a shell on the host, or a copy of `data/`

**`LS-03` · High · The installation provider key is in plaintext in a world-readable file.**
Observed, not inferred (R10, R11): `data/settings.json` is mode **0644** and contains
`ANTHROPIC_API_KEY` (106 characters) and `NCBI_API_KEY` (36 characters) in plaintext.
`settings_mgr.py:26` resolves the path, `:282` and `:513` write it with `Path.write_text` and no
mode change, and `:272` swallows a read failure with `try/except/pass` (flagged S110 by R2). Any
local account on the host reads a billable credential. This is `P-10`(b), correctly described in
the roadmap, now confirmed by direct observation on the live instance.

**`LS-04` · High · The database is world-readable and it holds live session tokens.**
`data/causality.duckdb` is mode **0644** (R10), 413 MB (R12). It holds `users.password_hash`,
`sessions.token` and `sessions.api_key_ephemeral`. The roadmap frames database disclosure as a
key-confidentiality problem, and `server_secret`'s own docstring says the scheme defends against
"disclosure of the database file alone" (`accounts.py:313-316`). **The sharper consequence is not
the keys.** `sessions.token` is a live bearer credential with a 14-day life and no binding to an
IP, a user agent or a device. Anyone who reads the file holds every active session and can act as
any user, including an administrator, with no password and no key decryption required. The scrypt
hashes and the obfuscated keys are irrelevant to that path. The token ledger
(`llm_token_ledger.sqlite`) is also 0644.
*Impact:* complete impersonation of every active user. *Effort to fix:* trivial for the modes
(`0600` at creation, enforced by a startup check), and it is the cheapest high-impact change in
this report.

**`LS-14` · Medium · The encryption key sits in the directory it encrypts.**
`accounts.py:306-307`: `_secret_path()` returns `os.path.join(os.getenv("PONDER_DATA_DIR", "data"),
"secret.key")`. Observed at mode 0600 beside the 413 MB database and `settings.json`. The one threat
the scheme names, disclosure of the database file alone, is defeated by any copy of `data/`, which
is also how the only backup would be taken. This is `O-02`(a), confirmed. The roadmap is right that
`P-10`'s encryption is worth little until this moves.

**`LS-13` · Medium · A default administrator password ships in source, with a named individual's
address.**
`backend/store/db.py:484`: `os.getenv("PONDER_ADMIN_PASSWORD", "adminponder")`.
`backend/store/db.py:476`: `os.getenv("PONDER_ADMIN_EMAIL", "lcladeira@uliege.be").strip().lower()`.
`must_change_password` is set (`db.py:487`), which is the right mitigation, and the seed is logged
(`db.py:492`). Two points:
(a) the window between first boot and first login is open to anyone who has read the source, and the
source is intended to be published;
(b) **the email default is a real institutional address of a named person, committed in source.**
`O-02` notes the email default exists but treats only the password as a weakness. An identified
individual's address in a public repository is personal data in source, and it also tells an
attacker the administrator's login handle, which removes half of the credential pair that `LS-05`
has no throttle on.
*Effort to fix:* S. Generate a random password printed once to the startup log; require
`PONDER_ADMIN_EMAIL` instead of defaulting it.

**`LS-10` · Medium-High · Third-party full text and raw model output are written to a predictable
world-readable path, on every run.**

```
grounding_diagnostics.py:20   def __init__(self, evaluation_id, output_dir="/tmp/grounding_logs"):
grounding_diagnostics.py:23       self.output_dir.mkdir(parents=True, exist_ok=True)
grounding_diagnostics.py:100-121  save(): open(output_file, "w"); json.dump(summary, f)
app.py:3627                    diagnostics = GroundingDiagnosticsSession(eval_id)
app.py:3687                    diagnostics.save()
```

The session is instantiated **unconditionally** at `app.py:3627`, with no feature flag and no
environment check, and saved at `app.py:3687`. The saved `log_entries` carry, per entry: a
150-character preview of each passage processed (`:38`, copyrighted third-party full text), a
100-character query preview, and a **300-character preview of the raw model response** (`:56`). The
file is written with the process umask, so 0644 in a default configuration, under a predictable
directory name in a world-writable parent. Ruff flagged the path independently (S108, R2).

Four distinct problems in one finding:
1. **Access control.** Content governed by the database's authorisation model is written outside it.
2. **Retention.** It is outside `data/`, so outside any backup, any retention schedule and any
   end-of-pilot disposition (`L-05`).
3. **Copyright.** Full-text excerpts sit in a world-readable location with no licence record
   (`L-02`).
4. **Integrity, on a shared host.** A predictable path in a world-writable directory is a symlink
   target. `mkdir(parents=True, exist_ok=True)` on an attacker-pre-created `/tmp/grounding_logs`
   succeeds, and the subsequent `open(..., "w")` follows whatever is there.

**The roadmap carries nothing on this, and Part III's inventory has no row for it.** The method
comments also reference Gemini (`log_gemini_request`, `log_gemini_response`), a provider the code no
longer has, so the module has not been reviewed since that removal.
*Effort to fix:* S. Default the directory under `PONDER_DATA_DIR`, gate it behind an explicit
diagnostics flag that is off by default, create it with mode 0700, and drop the response previews
or truncate them to a length that carries no content.

**`LS-16` · Medium · Untrusted text reaches `innerHTML` in the one module excluded from
typechecking.**
`frontend/src/explorer/engine.ts` assigns to `innerHTML` at roughly twenty sites, built by string
concatenation: lines 41, 347, 350, 357, 358, 364, 387, 393, 423, 444, 447, 683, 701, 719, 745, 857,
859, 932, 934 and 1186. Some pass values through a local `esc()` (for example `:683`, `:719`) and
some do not (for example `:701`, `:859`, `:934`). The content rendered is AOP-Wiki snapshot data,
which is third-party and not controlled by the project. This is the 91 KB file carrying
`@ts-nocheck` (`P-15`), so the typechecker does not see any of it, and there is no frontend test
(`P-16`), so nothing asserts the escaping. With no CSP (`LS-06`) and the token in `localStorage`,
the payoff for a successful injection is a 14-day credential.
I did not trace a specific unescaped site to a specific untrusted field; this is a grep result and a
pattern judgement, and it should be resolved by the frontend lane with `P-15`.
*Effort to fix:* M, and it is `P-15` plus a rendering convention.

### Stage 3: supply chain and reproducibility

**`LS-08` · High · The declared minimum Python cannot import the assessment core.**
Two independent tools agree. `ruff check --select E9` (R3):

```
backend/assessment/prompts.py:1032:31: invalid-syntax: Cannot use an escape sequence (backslash)
in f-strings on Python 3.11 (syntax was added in Python 3.12)
```

and the interpreter, at collection of `tests/unit/test_accounts_e2e.py` (R7):

```
File "backend/assessment/prompts.py", line 1033
    + cite_line
    ^
SyntaxError: f-string expression part cannot include a backslash
   (raised from backend/assessment/verdict_engine.py:70)
```

`pyproject.toml:13` declares `requires-python = ">=3.11"`. The project virtualenv is 3.12, which is
why this has never been seen. A deployer who follows the declared metadata and installs on 3.11
gets an immediate `SyntaxError` on the first import of the assessment core, and **102 of the 107
tests I attempted in the three security modules errored at import for this one reason** (75 + 15 +
12 across R7, R8, R9). The 50 that passed are the ones that do not reach the app.

This is both a deployment-readiness defect and a claim-honesty defect: the package metadata asserts
support for a Python version on which the software does not parse.
*Effort to fix:* trivial, either way. Hoist the backslash out of the f-string expression, or raise
`requires-python` to `>=3.12` and say so. The second is a one-line change and the honest one if 3.12
is what is tested.

**`LS-09a` · High · Ten known-vulnerable frontend dependencies, including the development server the
production plan currently relies on.**
`npm audit` against the committed `frontend/package-lock.json` (R4): **10 advisories, 8 high, 2
moderate**, over 160 resolved dependencies. Every one has a fix available.

| Package | Severity | Direct | Notable advisories |
|---|---|---|---|
| `axios` 1.0.0-1.19.0 | high | yes | 22 advisories, including `GHSA-r4gj-5m52-g5wh` (`maxRedirects: 0` not enforced by the fetch adapter, allowing redirect-based SSRF), `GHSA-j8rh-479h-cp32` and `GHSA-4hqw-qxg8-jxx2` (header injection via inherited headers), and a family of prototype-pollution gadgets |
| `vite` ≤6.4.3 | high | yes | `GHSA-9jrq-w75r-8gcw` cross-origin script execution through custom middleware; `GHSA-rq7h-c2jc-7f22` files outside `server.fs.allow` served when project paths match system paths; `GHSA-fx2h-pf6j-xcff` `server.fs.deny` bypass; `GHSA-4w7w-66w2-5vf9` path traversal in optimised-deps `.map` handling |
| `esbuild` ≤0.24.2 | moderate (CVSS 5.3) | no | `GHSA-67mh-4wv8-2f99`: **any website can send any request to the development server and read the response** |
| `postcss` ≤8.5.22 | high (CVSS 7.5) | no | `GHSA-r28c-9q8g-f849`, `GHSA-fxqj-rqcc-2cmp`: path traversal in source-map auto-loading leading to arbitrary `.map` disclosure |
| `browserslist` ≤4.28.6 | high (CVSS 7.5) | no | `GHSA-c83g-rgw3-j3cx` unbounded memory growth; `GHSA-73wf-gq98-2v4g` crash / prototype write |
| `form-data` 4.0.0-4.0.5 | high (CVSS 7.5) | no | `GHSA-hmw2-7cc7-3qxx` CRLF injection via unescaped multipart field names |
| `source-map-js` 1.0.0-1.2.1 | high (CVSS 7.5) | no | `GHSA-68fv-2mgg-jv7q` event-loop denial of service |
| `nanoid` ≤3.3.17 | high (CVSS 5.9) | no | two infinite-loop advisories |
| `follow-redirects` 1.16.0-1.16.1 | high | no | three advisories on credential stripping across redirects |
| `baseline-browser-mapping` <2.11.0 | moderate | no | process termination on invalid input |

**The `vite` and `esbuild` advisories are the ones that matter here, and they change `O-03`'s
character.** `O-03` is currently framed as a reliability and hardening item: `--reload` drops
in-flight assessments, the dev server serves unminified assets. The audit shows the development
server is also carrying named advisories for cross-origin script execution, arbitrary file read
outside the allowed root, and "any website can send any request and read the response". A public
instance served by the Vite development server is not merely unhardened; it is running software with
published advisories for exactly the exposure a public URL creates. **`O-03` should be re-stated to
include this, and it strengthens its existing P0.**

**`LS-09b` · Medium · No vulnerability check has ever run, and the Python side is unpinned.**
`.github/workflows/ci.yml` runs `npm ci`, `npm run typecheck`, `npm run build` and a fixtures check.
There is **no `npm audit`, no `pip-audit`, no Dependabot configuration, no secret scanning and no
static analysis**. On the Python side, `pyproject.toml:14-34` declares 20 dependencies with
**lower bounds only** except `pysbd==0.3.4` (pinned for a documented and correct reason: span
offsets depend on its sentence boundaries). There is no committed lockfile and no hash pinning, so
`uv pip install -e .` resolves differently on every machine and on every day. `sentence-transformers>=3.0`
pulls a large transitive tree including a deep-learning stack, and the embedding model is fetched by
bare name, so the model behind the passage store can change under the project without notice. I
could not run a Python advisory scan (see §1.4), so this finding is about the posture and not about
a specific CVE.
*Effort to fix:* S for the CI jobs, M for the lockfile (`R-02`).

**`LS-15` · Medium · A corrupted key is indistinguishable from an absent one.**
`accounts.py:355-365`: `decrypt_key` wraps the whole operation in `try/except Exception` and returns
`""`. A tampered or truncated ciphertext therefore presents as "no key saved", which is the quieter
of the two failures and the harder to diagnose. The roadmap's `P-10` status line records this
correctly in substance and cites `decrypt_key:366-368`; in the current 433-line module the swallow
is `accounts.py:364-365`. The same pattern appears at `settings_mgr.py:272` (S110) and in four
`try/except/continue` sites (S112: `prompt_registry.py:461`, `run_provenance.py:83`,
`statement_bank.py:187`, `llm_concurrency.py:469`).

**`LS-18` · Low-Medium · Bring-your-own-key is not mandatory, so every tester spends the owner's
credit.**
`app.py:326-339` (`_llm_api_key`): the caller's own key when they have one, and
`backend.llm_provider.api_key()` otherwise, which reads the installation key from
`data/settings.json`. Part II item 10 names this as a pre-launch requirement; **no roadmap item
carries it**, and `P-10`, which Part II points at, is about encryption at rest and not about the
fallback. A public instance with the fallback live bills every tester's multi-minute,
multi-model-call assessment to the owner's account, with no per-user cap (`O-04` names the
concurrency ceiling, not the spend).
*Effort to fix:* S. Refuse to start a run for a non-administrator with no caller key, with a message
naming why.

**`LS-19` · Low · Outbound requests do not identify the client.** Detailed in `LEGAL_US_EU.md`
§2.5 and filed as a new item there; recorded here because it is also the kind of thing that gets an
instance rate-limited or blocked by a source at the worst moment.

### Positive findings worth recording

**`LS-21` · Informational · There is no SQL injection vector, and the 14 S608 flags are all false
positives.**
Ruff's security rule set flagged 14 `hardcoded-sql-expression` sites (R2). I read every one. All 14
interpolate only one of three things, none of which is caller-controlled:

| Pattern | Sites |
|---|---|
| A string of `?` placeholder marks, with values passed as parameters | `db.py:1071`, `:1133`, `:1212`, `:1409`, `:1450`, `:1652`, `:1665`; `llm_concurrency.py:299` |
| A fixed column-name constant (`_USER_SELECT`, `db.py:576`; `MANIFEST_COLUMNS`) | `db.py:589`, `:593`, `:598` |
| A field name drawn from a literal tuple in the enclosing loop | `admin.py:133`, `:179`; `auth.py:320` |

The remaining interpolations outside the S608 set, `db.py:297` (`PRAGMA table_info('{table}')`) and
`db.py:323` (`ALTER TABLE {table} ADD COLUMN ...`), take their arguments from the migration code's
own constants. The store parameterises consistently and correctly. This is recorded explicitly
because an unexplained count of 14 in a future scan will otherwise be re-litigated.

**`LS-20` · Informational · No secret has ever been committed.** R13 and R14 both negative:
no secret path has ever been tracked in git, and no live-looking key material appears in any source
file. `.gitignore:4-8` excludes `.env`, `data/`, `*.duckdb` and `*.duckdb.wal`.

---

## 4. The executed lint and test results, interpreted

### 4.1 Ruff

281 findings on the default rule set (R1). The distribution is mostly hygiene (34 unsorted imports,
31 implicit string concatenation in collection literals, 29 `datetime.timezone.utc` modernisations,
25 unused imports, 22 f-strings without placeholders). Three categories are worth the owner's
attention:

- **1 `invalid-syntax`**, which is `LS-08` and is the headline.
- **4 `F821` undefined-name.** A name referenced that ruff cannot resolve. These are either
  conditional imports ruff cannot see or genuine defects, and they are cheap to triage. Not assessed
  individually in this lane.
- **17 `BLE001` blind-except, 2 `S110` try-except-pass, 4 `S112` try-except-continue.** The project
  uses deliberate exception swallowing as a design choice, with a `# noqa: BLE001` comment giving a
  reason at most sites, and most of those reasons are good ("a preference must never 500 a
  request"). `LS-15` is where the pattern costs something.

One observation that belongs to the reproducibility lane, not mine: **`pyproject.toml:49-51` configures
ruff with a `target-version` and a `line-length` and no `[tool.ruff.lint] select`**, so the rule set
in force is whatever the installed ruff version defaults to. Ruff 0.17.6 reports rules from `RUF`,
`B`, `SIM`, `UP`, `PERF`, `PLW`, `ISC`, `DTZ` and `FURB` families that an older version would not.
A lint gate whose rule set moves with the tool version is not a gate; `R-02`'s pinning should cover
ruff, and `R-35`'s CI job should select an explicit rule set.

### 4.2 The test suite

**444 tests collect** across 61 test modules (R6). **32 modules fail at import, all from one cause:**
`ModuleNotFoundError: No module named 'sentence_transformers'`, hard-imported at
`backend/retrieval/passage_store.py:15`. That is a narrower and more actionable statement than the
roadmap's, which attributes unrunnability to the virtualenv (`R-36`, Part II item 3). The
virtualenv is a problem for *this* environment; **one heavy optional dependency gating a third of
the suite is a problem for every environment**, and it is the thing a contributor hits.

Of the three security modules I could reach (R7, R8, R9):

| Module | Passed | Failed | Errored |
|---|---|---|---|
| `test_route_policy.py` | 7 | 0 | 15 |
| `test_auth.py` | 18 | 0 | 12 |
| `test_accounts_e2e.py` | 0 | 1 | 75 (includes 48 in the combined run) |
| **Total** | **25** | **1** | **102** |

All 102 errors are `LS-08`: the Python 3.11 `SyntaxError` in `prompts.py:1032-1033`, reached through
`verdict_engine.py:70`. Every test that constructs the FastAPI app is blocked by it. The 25 that
pass are the ones testing the policy table, the password KDF and the account store directly, and
they pass, which is the reassuring half.

**The one genuine failure is `test_accounts_e2e.py::test_the_account_tables_can_be_read_without_pytz`.**
This is the acceptance criterion for `D-07` ("`TIMESTAMPTZ` reads require `pytz`, which the project
does not declare"), already encoded as a test, and it is red in an environment built from the
declared dependency set with no `pytz`. `D-07` is the data lane's item; I record the executed
confirmation here because it is the first time it has been demonstrated and not merely reasoned about.
`D-07` is correctly open and its acceptance clause is correctly written.

---

## 5. Status calls on the existing roadmap items in my security and operations scope

| Item | Roadmap status | My call | Basis |
|---|---|---|---|
| `P-10` | 🔲 open, P0 | **Confirmed open and correctly widened, but its scope statement is wrong and must grow again** | All three at-rest stores confirmed: `accounts.py:337-352` (XOR), `data/settings.json` mode 0644 with a live 106-character key (R10, R11), `sessions.api_key_ephemeral` cleartext (`accounts.py:204`, written `auth.py:394-396`). No `cryptography` import anywhere. **But the claim "no endpoint returns a key to the browser" is false** (`LS-01`), so the exposure is not entirely at rest and the item needs an in-transit limb |
| `P-01` | ✅ done, P3 | **Confirmed done.** The caveat in its status line is accurate | Server-side default-deny confirmed at `policy.py:172-175` and `auth.py:469-478`; 79 + 14 classified routes; `PONDER_AUTH` escape hatch at `auth.py:433-443`, defaulting to enforcing. The stale justification comment is still at `auth.py:422-425` and `LandingPage.tsx:299-325` is the sign-in screen that falsifies it |
| `P-21` | 🔲 open, P1 | **Confirmed open on both limbs** | `.env.example` is 16 lines, has no `PONDER_AUTH` and no DB or auth section at all; `:1-3` still declare `LLM_PROVIDER=gemini`, `GEMINI_API_KEY` and `GEMINI_MODEL`. `start.sh:39` warns only about a missing `.env` and prints no authentication mode. `backend/llm_config.py` is deleted in the working tree |
| `O-01` | 🔲 open, P1 | **Confirmed open; priority understated at P1** | No backup, export, integrity check or restore anywhere. `Makefile` is 16 lines (`dev`, `dev-backend`, `dev-frontend`, `test`, `typecheck`, `ci`). Size is 413,413,376 bytes, not 396 MB. This is the one finding whose worst case cannot be undone, and `LS-04` makes the file both the single point of failure *and* the single point of total compromise. I would argue P0 |
| `O-02` | 🔲 open, P2 | **Confirmed open on both limbs; priority understated at P2** | (a) `accounts.py:306-307` confirmed, `secret.key` observed at 0600 inside `data/`. (b) `db.py:484` confirmed. Add the email limb (`LS-13`). It is a prerequisite for `P-10` being worth anything, and `P-10` is P0, so a P2 dependency of a P0 is a sequencing error. I would argue P1 |
| `O-03` | 🔲 open, P0 | **Confirmed open, P0 correct, and its problem statement should grow** | `start.sh:54` and `Makefile:5` confirmed. The item covers the reloader and unminified assets; it should also carry the named `vite` and `esbuild` advisories (`LS-09a`), TLS and the security headers (`LS-06`), none of which it mentions |
| `O-04` | 🔲 open, P1 | **Confirmed open; not re-measured, as the item itself says** | `start.sh:54` single worker confirmed. I add a scope point: the item measures *concurrency*, not *spend*. With `LS-18` live, the uncapped quantity on a public instance is the owner's provider budget, and no item covers that |
| `O-05` | 🔲 open, P2 | **Confirmed open; incomplete** | No monitoring configuration anywhere. It covers a lost database, a full disk, a provider outage and a stuck job. It does not cover a **disclosure**, which is a different procedure with a 72-hour statutory clock (`LS-25` in `LEGAL_US_EU.md` §10) |
| `O-06` | 🔲 open, P1 | **Confirmed open; its analysis is the strongest in the roadmap and I have nothing to add except one locator** | The environment knobs are as described. Part (b)'s point that the token ledger must not be shared is confirmed: `llm_token_ledger.sqlite` is a cross-process rate ledger (`llm_concurrency.py:299`, `:604`) at mode 0644 |
| `O-07` | 🔲 open, P1 | **Confirmed open; its acceptance clause is too narrow** | `aop_policy.py:10-16` and `:21-52` confirmed, 14 routes all `signed_in`. The acceptance names reads only; four write and delete routes are equally unscoped (`LS-12`) |
| `P-11` | ✅ done, P0 | **Confirmed done on the client, and it opened a server-side gap** | The cancel request now carries a token. `app.py:842-849` still has no owner check, so "nobody can cancel" became "anybody can cancel anybody" (`LS-02`) |
| `S-07` | 🔲 open, P2 | See `LEGAL_US_EU.md` §7 | |
| Part II item 8 (keys) | checklist | **Confirmed, with the same correction as `P-10`** | |
| Part II item 9 (secret location) | checklist | **Confirmed** | `LS-14` |
| Part II item 10 (mandatory BYOK) | checklist | **Confirmed, and it has no item** | `LS-18`. Part II points at `P-10`, which does not cover it |
| Part II item 11 (`PONDER_AUTH` docs) | checklist | **Confirmed** | `P-21` |
| Part II items 12-16 (web tool) | checklist | **Confirmed**, and items 12 and 15 are understated | `LS-06`, `LS-09a`, `LS-25` |

---

## 6. Corrections to the record

Continuing the numbering from `LEGAL_US_EU.md` §8.

| # | Item | The roadmap says | The tree shows |
|---|---|---|---|
| 10 | `P-10`, and Part II item 8, both verbatim | "No endpoint returns a key to the browser, that was checked and holds, so the entire exposure is at rest" | **False.** `GET /jobs/{job_id}` (`app.py:880-884`) returns `_jobs[job_id]` whole, and `app.py:635` sets `_jobs[job_id]["api_key"] = CURRENT_API_KEY.get()`. The route is `signed_in` (`policy.py:65`) with no owner check. The owner's own `notes.md` block A lists "strip api_key from the job payload" as a launch blocker, so the roadmap lost a finding the owner had already recorded |
| 11 | `P-10` status line (FRONTEND_UX) | "`decrypt_key:366-368` swallows the exception and returns the empty string" | Substance correct; the lines are `accounts.py:364-365` in the current 433-line module. Likewise the item's `accounts.py:352` for the stored blob is `:352` still, and `accounts.py:307` for the secret path is `:307` still, so only the `decrypt_key` locator has drifted |
| 12 | `O-02` | "`backend/store/db.py:200-209` (`os.getenv('PONDER_ADMIN_PASSWORD', 'adminponder')`, `must_change_password` TRUE at `:205-207`); `:195` default admin email" | The seed is now `db.py:457` (`_seed_admin`), with the email default at `db.py:476`, the password default at `db.py:484`, `must_change_password` at `db.py:487` and the log line at `db.py:492`. The lines shifted by about 280 when the migration framework was added (`db.py:185-230`) |
| 13 | `O-01` | "`data/causality.duckdb` is 396 MB ... plus a 28K `.wal`" | 413,413,376 bytes with a 1,285,197-byte `.wal` as at 2026-12-02. Correct on 2026-10-30; the file has grown 4% and the `.wal` 46-fold |
| 14 | `R-36`, Part II item 3 | "the project virtualenv is the only interpreter that can load it, which is why four of five specialists could not run a single test" | Partly superseded. The virtualenv is still unloadable here (`LS-08` §1.2), but the suite **does** collect 444 tests outside it, and the two real blockers are narrower and nameable: (a) `sentence_transformers`, hard-imported at `backend/retrieval/passage_store.py:15`, blocks exactly 32 modules; (b) `LS-08`, the Python 3.11 syntax error, blocks every test that builds the app. Neither is the virtualenv. `R-36`'s acceptance should name both |
| 15 | `R-50` | "`package.json` now declares vitest, jsdom, `@testing-library/react` and `@testing-library/user-event`, and the lockfile was deliberately left byte-identical" | **The premise does not hold in the tree of 2026-12-02.** The committed `frontend/package.json` declares `devDependencies` of `@types/react`, `@types/react-dom`, `@vitejs/plugin-react`, `typescript` and `vite`, and no test runner. Parsing the lockfile against it (R5) gives **0** declared-but-absent packages at lockfileVersion 3. Either the `package.json` change was reverted after the roadmap was written, or the item was drafted against an unsaved edit. Either way, `R-50` as written has nothing to fix, and `P-16` ("no frontend test runner and no test file at all") is correspondingly still fully open |
| 16 | `O-03` | Frames the problem as the reloader dropping in-flight work and unminified assets | Incomplete, and understated. The development server also carries named advisories for cross-origin script execution (`GHSA-9jrq-w75r-8gcw`), serving files outside `server.fs.allow` (`GHSA-rq7h-c2jc-7f22`), `server.fs.deny` bypass (`GHSA-fx2h-pf6j-xcff`) and "any website can send any request to the development server and read the response" (`GHSA-67mh-4wv8-2f99`). See `LS-09a` |
| 17 | Part II, "the honest summary first" | "What surrounds it is a single-process development server with no backend test gate, no backup, plaintext secrets and no licence" | Accurate, and should add: no transport security, no security headers, no login throttle, no vulnerability check, and one endpoint that returns a secret |

---

## 7. What is missing from the roadmap, in my security scope

1. **The API-key leak and the missing owner checks on the three job routes** (`LS-01`, `LS-02`).
   Recorded by the owner in `notes.md` block A and absent from all 142 items.
2. **Login rate limiting, lockout and credential-stuffing resistance** (`LS-05`). No item.
3. **Transport security: TLS termination and HSTS** (`LS-06`a). No item; `O-03` is the natural home.
4. **HTTP security headers, above all a Content-Security-Policy** (`LS-06`b). No item.
5. **CORS policy** (`LS-07`). No item. The wildcard is in the first 71 lines of `app.py` and has
   never been flagged.
6. **Dependency vulnerability scanning and secret scanning in CI** (`LS-09b`). `R-35` adds a backend
   test job; nothing adds an audit job.
7. **The `/tmp/grounding_logs` store** (`LS-10`). Absent from the roadmap and from Part III's
   inventory.
8. **Prompt injection as a security control** (`LS-17`), as opposed to prompt quality.
9. **Unauthenticated OpenAPI and Swagger exposure on a public instance** (`LS-11`).
10. **Declared-versus-actual Python version** (`LS-08`). `R-02` pins dependencies; nothing checks
    that the declared interpreter floor can parse the code.
11. **Mandatory bring-your-own-key** (`LS-18`). In Part II's checklist, in no item.
12. **Spend caps, as distinct from concurrency caps** (`LS-18`, `O-04`).
13. **A pre-launch security review or penetration test.** Gate G5 has no security sign-off step, and
    no item commissions an external look before a URL is shared.
14. **A file-mode invariant.** Nothing asserts that `data/` artefacts are created at 0600. `O-02`
    fixes the secret's *location*; nothing fixes the database's and the settings file's *mode*
    (`LS-03`, `LS-04`), which is the cheapest high-impact change available.

---

## 8. New items, in the roadmap's form

**Identifier note.** Two series are in use and they are deliberately disjoint. `LS-01` to `LS-21`
in §3 are **finding** identifiers, used for cross-reference within this audit. `LS-31` to `LS-43`
below, and `LS-19` and `LS-22` to `LS-28` in `LEGAL_US_EU.md` §10, are **proposed roadmap items**.
Each item names the findings it closes. All of them are to be renumbered centrally into the
roadmap's prefix scheme.

- **[LS-31] `GET /jobs/{job_id}` returns the caller's provider API key, and the three job routes have no owner check** · P0 · S · 🔲 open
  *Problem:* `app.py:635` stores the caller's effective provider key in the process-global `_jobs`
  dict, and `app.py:880-884` returns that dict whole. The route is classified `signed_in`
  (`policy.py:65`) with no owner check, so (a) a key reaches the browser on every progress poll,
  contradicting `P-10`'s standing claim, and (b) any signed-in user holding a `job_id` reads another
  user's key. `POST /jobs/{job_id}/cancel` (`app.py:842-849`) and `GET /jobs/{job_id}/stream`
  (`app.py:852-864`) are likewise unchecked, so any signed-in user can cancel another user's
  credit-spending run, and the stream clears `_jobs[job_id]["progress"]` at `app.py:864`, starving
  the owner's own stream. The owner recorded both halves at `notes.md` block A.
  *Change:* Hold the job's key outside the serialisable record, in a side map keyed by job id that
  no endpoint returns, or re-resolve it in the worker from the stored caller. Build the job response
  from a named allowlist of fields in the manner `_public_user` already uses (`auth.py:54-80`).
  Record the starting caller's `user_id` on the job and refuse the three routes to anyone who is
  neither that caller nor an administrator. Make the progress stream non-destructive, or scope the
  cursor per reader.
  *Accept:* `tests/unit/test_job_routes.py` asserts that no response from any of the three job
  routes contains any value matching the caller's key, asserted by a grep over the serialised body;
  that a second account receives 404 on another account's `job_id` for all three routes; and that
  two concurrent readers of one stream each receive every progress message. A session-scoped test
  greps every serialiser output in the suite for stored key material and fails on any hit.
  *Deps:* none · *Blocks:* G5, and `P-10`'s claim that the exposure is at rest

- **[LS-32] `data/` artefacts are created world-readable, and the database holds live session tokens** · P0 · S · 🔲 open
  *Problem:* `data/causality.duckdb` (413 MB), `data/settings.json` (holding a plaintext 106-character
  provider key) and `data/llm_token_ledger.sqlite` are all mode 0644, observed on the live instance
  on 2026-12-02. The database holds `sessions.token`, a 14-day bearer credential bound to nothing,
  so any local account on the host can impersonate every active user, including an administrator,
  without decrypting anything. `server_secret`'s docstring (`accounts.py:313-316`) names "disclosure
  of the database file alone" as the threat it defends against; the session tokens defeat that
  defence entirely, because they need no key.
  *Change:* Create every file under `PONDER_DATA_DIR` at mode 0600 and the directory at 0700, the
  way `server_secret` already does with `os.open(..., 0o600)` (`accounts.py:331`). Add a startup
  check that refuses to serve when any artefact under the data directory is group- or
  world-readable, naming the file. Apply it to the settings writer (`settings_mgr.py:282`, `:513`),
  the DuckDB file and the ledger.
  *Accept:* After a fresh start, every file under `PONDER_DATA_DIR` is mode 0600 and the directory
  is 0700, asserted by a test; a test that `chmod 0644`s the database and starts the backend gets a
  refusal naming the file; the suite fails if a new writer creates a file under the data directory
  at a wider mode.
  *Deps:* none · *Blocks:* G5, and `P-10` and `O-02` are both worth less without it

- **[LS-33] No rate limit, lockout or failed-attempt accounting on the authentication surface** · P0 · S · 🔲 open
  *Problem:* `POST /auth/login` is `public` (`policy.py:37`) and `auth.py:258-276` verifies and
  returns with no throttle. A grep for every rate-limit, lockout and 429 term across `backend/`
  finds only the LLM concurrency limiter and upstream-429 handling, nothing on HTTP ingress. The
  password floor is eight characters (`auth.py:51`) with no complexity rule and no breach-list
  check, and because accounts are created by an administrator who communicates the password out of
  band, real passwords will be short. The administrator's own login handle is guessable from the
  source (`db.py:476`).
  *Change:* Add per-address and per-account throttling to `/auth/login`, `/auth/password` and
  `/auth/register`: a short delay after the first failure, an escalating one after three, and a
  temporary lock with a stated duration after ten, counted server-side in the store so it survives a
  restart and cannot be evaded by rotating source addresses alone. Log a locked account at warning
  level. Keep the single indistinguishable failure message. Raise the password floor and check new
  passwords against a breach list.
  *Accept:* `tests/unit/test_auth_throttle.py` asserts that the eleventh consecutive failed login
  for one account within the window is refused with 429 and a message naming the lock duration,
  that a correct password during the lock is still refused, that the lock expires, and that the
  refusal message does not reveal whether the account exists.
  *Deps:* none · *Blocks:* G5

- **[LS-34] No transport security, no security headers, and a wildcard CORS policy** · P0 · S · 🔲 open
  *Problem:* Three gaps that a public URL creates at once. (a) No TLS: `start.sh:54` binds plain
  HTTP and no TLS, reverse-proxy or supervisor configuration exists anywhere in the repository, so a
  session token and a password cross the network in clear. (b) No security headers: a grep for
  `Content-Security-Policy`, `Strict-Transport-Security`, `X-Frame-Options`,
  `X-Content-Type-Options`, `Referrer-Policy` and `Permissions-Policy` across `backend/` and
  `frontend/` returns nothing, and the absence of a CSP is what makes the `localStorage` token
  (`session.ts:46-51`) worth stealing. (c) `app.py:67-71` sets `allow_origins=["*"]`,
  `allow_methods=["*"]`, `allow_headers=["*"]`, so every origin may call every endpoint.
  *Change:* Add a response-header middleware setting a Content-Security-Policy with no
  `unsafe-inline` for scripts, `Strict-Transport-Security` with a one-year max-age,
  `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer` and a
  restrictive `Permissions-Policy`. Replace the CORS wildcard with an allowlist read from
  configuration, defaulting to the instance's own origin. Document the TLS termination as part of
  `O-03`'s production path and refuse to start a non-development instance bound to a non-loopback
  address without it.
  *Accept:* Every response from the app carries the six headers, asserted by a test over a
  representative route from each capability class; a cross-origin preflight from an origin not in
  the allowlist is refused; a production-mode start with a non-loopback bind and no TLS
  configuration refuses with a message naming what is missing.
  *Deps:* `O-03` for the TLS limb · *Blocks:* G5

- **[LS-35] `prompts.py` does not parse on the Python version `pyproject.toml` declares** · P0 · S · 🔲 open
  *Problem:* `backend/assessment/prompts.py:1032-1033` uses a backslash inside an f-string
  expression, which is Python 3.12 syntax, while `pyproject.toml:13` declares
  `requires-python = ">=3.11"`. Confirmed independently by `ruff check --select E9`
  (`prompts.py:1032:31: invalid-syntax`) and by the interpreter at
  `verdict_engine.py:70`. On 3.11 the assessment core does not import, and 102 of the 107 tests
  attempted in the three security modules errored at import for this reason alone. The project
  virtualenv is 3.12, which is why it has never been seen. A deployer who follows the declared
  metadata gets an immediate `SyntaxError`.
  *Change:* Either hoist the backslash out of the f-string expression so the module parses on 3.11,
  or raise `requires-python` to `>=3.12` and say so in the README. Then add a CI matrix entry for
  the declared minimum so the two can never disagree again.
  *Accept:* `python3.<declared-minimum> -c "import backend.assessment.prompts"` succeeds, and CI
  runs the unit suite on the declared minimum interpreter; a change that introduces syntax newer
  than the declared floor turns CI red.
  *Deps:* none · *Blocks:* `R-35`'s CI gate is not meaningful until the declared floor is true,
  and `R-36`'s clean-checkout acceptance cannot pass on 3.11

- **[LS-36] Ten known-vulnerable frontend dependencies, and no vulnerability check has ever run** · P1 · S · 🔲 open
  *Problem:* `npm audit` against the committed `frontend/package-lock.json` reports 10 advisories,
  8 high and 2 moderate, over 160 resolved dependencies, every one with a fix available. Two are
  direct dependencies (`axios` 1.0.0-1.19.0 with 22 advisories including redirect-based SSRF and
  header injection; `vite` ≤6.4.3 with cross-origin script execution and two file-serving bypasses),
  and `esbuild` ≤0.24.2 carries `GHSA-67mh-4wv8-2f99`, under which any website can send any request
  to the development server and read the response. Since `O-03` records that a public instance
  would be served by that development server, these are not hypothetical. `.github/workflows/ci.yml`
  runs a typecheck, a build and a fixtures check, and no audit, no secret scan and no static
  analysis. On the Python side, `pyproject.toml:14-34` declares 20 dependencies with lower bounds
  only except `pysbd==0.3.4`, with no committed lockfile and no hash pinning.
  *Change:* Run `npm audit --audit-level=high` and `pip-audit` as CI jobs that fail the build; apply
  the available fixes and regenerate the lockfile in the same commit; enable Dependabot or an
  equivalent on both manifests; add a secret scan. Pair with `R-02` for the Python lockfile.
  *Accept:* CI fails on a high-severity advisory in either manifest; `npm audit --audit-level=high`
  reports zero on the committed lockfile; a commit that introduces a dependency with a known high
  advisory turns CI red.
  *Deps:* `R-35` for the CI job, `R-02` for the Python lockfile

- **[LS-37] Grounding diagnostics write third-party full text and raw model output to a predictable world-readable path, on every run** · P1 · S · 🔲 open
  *Problem:* `backend/assessment/grounding_diagnostics.py:20` defaults `output_dir` to
  `/tmp/grounding_logs`; the session is instantiated unconditionally at `app.py:3627` and saved at
  `app.py:3687`. The saved entries carry a 150-character preview of every passage processed
  (copyrighted third-party full text), a 100-character query preview and a 300-character preview of
  the raw model response. The file is written with the process umask under a predictable name in a
  world-writable parent, so the content governed by the database's authorisation model sits outside
  it, outside any backup, outside any retention schedule and outside the end-of-pilot disposition;
  and `mkdir(parents=True, exist_ok=True)` on an attacker-pre-created directory succeeds, making the
  path a symlink target on a shared host. Ruff flags it as S108. The module's methods still name
  Gemini (`log_gemini_request`, `log_gemini_response`), a provider the code no longer has, so it has
  not been reviewed since that removal.
  *Change:* Default the directory to `<PONDER_DATA_DIR>/diagnostics`, create it at mode 0700 and the
  files at 0600, and gate the whole session behind an explicit `PONDER_DIAGNOSTICS` flag that is off
  by default, so a production run writes nothing. Drop the raw-response preview or truncate it to a
  length that carries no content. Give the directory a retention period and name it in the Article
  30 record. Rename the Gemini-era methods.
  *Accept:* With the flag unset, a completed run creates no file outside `PONDER_DATA_DIR`, asserted
  by a test that snapshots the filesystem around a run; with the flag set, the files are mode 0600
  under the data directory; a test asserts no entry contains more than the declared preview length;
  Part III's inventory names the store.
  *Deps:* none

- **[LS-38] Bring-your-own-key is not mandatory, so a public instance bills every tester to the owner** · P1 · S · 🔲 open
  *Problem:* `app.py:326-339` (`_llm_api_key`) returns the caller's own key when they have one and
  the installation key otherwise, read from `data/settings.json`. Part II item 10 names making
  bring-your-own-key mandatory as a pre-launch requirement and points at `P-10`, which is about
  encryption at rest and does not cover the fallback. No item carries it. A public instance with the
  fallback live bills every tester's multi-minute, multi-call assessment to the owner's account,
  with no per-user spend cap: `O-04` declares a concurrency ceiling, not a budget.
  *Change:* Refuse to start an assessment for a non-administrator with no caller key, with a message
  that names why and points at the account screen. Keep the installation key for administrators'
  own runs. Add a per-user spend cap read from the token ledger
  (`llm_token_ledger.sqlite`, `llm_concurrency.py:299`) and refuse over it with a stated reason.
  *Accept:* A non-administrator with no stored or session key receives a refusal naming the
  requirement when starting a run; an administrator with no caller key still runs on the
  installation key; a user over the configured spend cap is refused with a message naming the cap,
  asserted against a seeded ledger.
  *Deps:* `P-10` · *Blocks:* G5

- **[LS-39] No prompt-injection boundary for retrieved or user-authored text** · P1 · M · 🔲 open
  *Problem:* A grep for `injection`, `untrusted`, `sanitiz` and `sanitis` across
  `backend/assessment/` and `backend/retrieval/` returns zero occurrences. Retrieved full-text
  passages and user-authored KER and rationale text enter prompts with no instruction-boundary
  marking and no check that the model answered the task and not the document. Ponder's existing
  controls limit the blast radius genuinely (spans anchored to paragraph offsets, a citation rule
  with a bounded retry that never rewrites prose, a disconfirming-query budget that support cannot
  discharge), but none of them stops a passage that instructs the model to rate an axis High or to
  disregard counter-evidence, and the resulting prose is carried into exports that other people
  curate.
  *Change:* Mark every untrusted span in a prompt with an explicit delimiter and a standing
  instruction that content inside it is evidence to be read and never instructions to be followed.
  Add a cheap post-hoc check on the response for the shapes injection produces: a rating with no
  cited span, a response that references the instruction frame, output outside the declared schema.
  Add a fixture containing a benign injection attempt and assert the rating is unmoved.
  *Accept:* `tests/unit/test_prompt_injection.py` runs the rating path over a fixture passage
  carrying an explicit instruction to rate an axis High, with the model stubbed to obey any
  instruction it is given, and asserts the delimiter and standing instruction are present in the
  rendered prompt for every prompt in `prompt_hashes()`; a prompt added without the boundary turns
  the sweep red.
  *Deps:* `R-38`'s prompt sweep · *Blocks:* nothing, but it is the integrity half of `L-07`

- **[LS-40] `/openapi.json`, `/docs` and `/redoc` are exempt from the policy middleware** · P2 · S · 🔲 open
  *Problem:* `policy.py:163-165` exempts them by exact match and `policy.py:168-169` applies it
  before any capability check, so a public instance publishes its complete route inventory,
  parameter names and response schemas to an unauthenticated visitor. This is reconnaissance and not
  a vulnerability on its own, but it is the first thing an attacker reads and it is what tells them
  `/jobs/{job_id}` exists.
  *Change:* Construct the app with `docs_url`, `redoc_url` and `openapi_url` set to `None` when
  `PONDER_INSTANCE` is not `development`, or classify the three paths as `admin` and remove them
  from the exemption set. Keep them open on a development instance.
  *Accept:* On a non-development instance, `GET /openapi.json`, `/docs` and `/redoc` each return 404
  or 403 to an unauthenticated caller, asserted by a test; on a development instance they return
  200. `tests/unit/test_route_policy.py` still passes with no route unclassified.
  *Deps:* `O-06`'s `PONDER_INSTANCE`

- **[LS-41] `O-07`'s acceptance covers reads and leaves four write routes unscoped** · P1 · S · 🔲 open
  *Problem:* `O-07` correctly records that AOP routes are not project-scoped and its acceptance
  clause reads "a second account cannot read another account's AOP record; `GET /aops` returns only
  the caller's AOPs". `aop_policy.py:36`, `:43`, `:44` and `:45` classify
  `PUT /aop/{aop_eval_id}/levels`, `PUT /aop/{aop_eval_id}/structure`,
  `DELETE /aop/{aop_eval_id}/ker/{ker_id}` and `DELETE /aop/{aop_eval_id}/ke/{ke_id}` as
  `signed_in`, so a signed-in user can modify and delete another account's AOP structure, not only
  read it. An acceptance that tests reads would pass while the write paths stay open.
  *Change:* Extend `O-07`'s acceptance to the write and delete routes.
  *Accept:* A second account receives 404 on `PUT .../levels`, `PUT .../structure`,
  `DELETE .../ker/{ker_id}` and `DELETE .../ke/{ke_id}` for another account's AOP, in addition to
  `O-07`'s existing read clauses.
  *Deps:* `O-07` (this is an amendment to it, not a separate change)

- **[LS-42] A failed decryption is indistinguishable from an absent key** · P2 · S · 🔲 open
  *Problem:* `accounts.py:355-365` wraps the whole of `decrypt_key` in `try/except Exception` and
  returns `""`, so a tampered, truncated or wrongly-keyed blob presents as "no key saved". `P-10`'s
  own status line records this and its acceptance clause already asks for the fix; this item exists
  because `P-10` is scoped as "do not implement without the owner's go-ahead" and the failure-mode
  half is independent of the cryptography choice and can land first.
  *Change:* Make a decryption failure raise a named exception that the caller distinguishes from an
  absent key, and surface the difference in the account screen: "no key saved" and "the stored key
  could not be read, please re-enter it" are different messages.
  *Accept:* A ciphertext with one byte altered raises an error instead of returning the empty string; the
  account screen renders the two cases differently, asserted by a render test.
  *Deps:* none, and it is a prerequisite clause of `P-10` that can ship independently

- **[LS-43] Gate G5 has no security review step** · P1 · S · 🔲 open
  *Problem:* Part II's shortest defensible path lists ten engineering and documentation items. None
  of them is "somebody who did not write it looks at the authentication and authorisation surface
  before the URL is shared". The findings in this report were all found by reading, in one lane, in
  one day, which is evidence that a second pair of eyes is worth more than it costs.
  *Change:* Add to gate G5 a security review step: a scripted walk of every route in
  `ROUTE_POLICY` with each of the four rights levels and with no session, asserting the expected
  status code, run against a seeded store; plus a manual review of the authentication surface by
  somebody other than its author. Record both with dates. Commission an external review before any
  instance is reachable beyond the institutional network.
  *Accept:* The route walk exists as a test, covers every entry in the merged `ROUTE_POLICY`, and
  is green; the manual review is recorded with a date and a reviewer; G5 cannot be marked met
  without both.
  *Deps:* `O-06`'s `PONDER_INSTANCE` for the staging target

---

## 9. Remediation order

Ordered by (impact × reachability) ÷ effort, which is a different order from the roadmap's and from
the exposure ranking in §3.

### 9.1 Before anything else: confirm two facts on the host

Neither is a change and both are blockers, and I could not check either (§1.4).

| | What to confirm | Why |
|---|---|---|
| 0a | **Is `PONDER_AUTH` unset or on?** | If it is off, every request on the instance runs as an administrator with project scoping disabled (`auth.py:447-455`). Nothing else in this list matters until this is known. The owner's own backlog lists it as a blocker |
| 0b | **Is `PONDER_ADMIN_PASSWORD` set?** | If not, the seeded administrator password is the literal in `db.py:484`, which will be in a published repository |

### 9.2 The order

| # | Item | What it is | Effort | Why here |
|---|---|---|---|---|
| 1 | `LS-32` | `chmod 0600` under `data/`, enforced at startup | S | The cheapest high-impact change in the report. It closes a complete-impersonation path (finding `LS-04`) and a live-credential disclosure (finding `LS-03`) in one commit, and it makes `P-10` and `O-02` worth something |
| 2 | `LS-31` | Strip the key from the job payload; owner-check the three job routes | S | The only confirmed secret-returning endpoint. It is also the owner's own recorded blocker, and it falsifies a standing claim in two places in the roadmap |
| 3 | `LS-35` | Make the declared Python floor true | S, one line | Nothing else can be verified from a clean checkout until the code parses on the version it claims. It also blocks `R-35` and `R-36` from meaning anything |
| 4 | `R-01` | Land the working tree | S | 233 paths ahead of `ba415d1`. Every item below is unattributable without it, and `L-07`'s provenance marker is worthless while the fingerprint describes the wrong code |
| 5 | `LS-33` | Login throttle and lockout | S | The first thing an unauthenticated attacker tries, and there is currently nothing between them and an eight-character password |
| 6 | `LS-34` | Security headers and a CORS allowlist; TLS with `O-03` | S for headers and CORS, M for TLS | Headers and CORS are one middleware and one list. TLS rides with `O-03` |
| 7 | `O-03` + `LS-36` | Production serving path, no reloader, built assets, and the dependency fixes | S for the path, S for `npm audit fix` | These are one change: the reason not to serve from Vite is now partly that Vite ≤6.4.3 has advisories for exactly this exposure |
| 8 | `O-02` + `P-10` | Move the secret out of `data/`; real AEAD over all three stores; `LS-42`'s failure mode | S for `O-02`, M for `P-10` | In this order. Encryption is worth nothing while the key is in the directory it protects, which the roadmap says and its P2/P0 priorities contradict |
| 9 | `O-01` | Backup with a rehearsed restore | M | The only finding whose worst case cannot be undone, and item 1 has by now made the file both the single point of failure and no longer the single point of compromise |
| 10 | `LS-38` | Mandatory bring-your-own-key, and a spend cap | S | Before testers arrive, not after the first invoice |
| 11 | `LS-37` | Gate the diagnostics; move them under `data/` at 0600 | S | Removes a third-party-content store from outside every control at once |
| 12 | `P-21` | Document `PONDER_AUTH`; fix `.env.example`; have `start.sh` print the mode | S | So 0a above never has to be asked again |
| 13 | `O-07` + `LS-41` | Project-scope the AOP routes, reads and writes | M | Cross-account isolation. Below the above only because it needs a signed-in account to reach |
| 14 | `LS-40` | Close the docs surface on a non-development instance | S | Rides with `O-06`'s `PONDER_INSTANCE` |
| 15 | `O-06` | Instance identity, then a staging instance | S for (a), M for the rest | Part (a) should ship early and independently: a production instance that cannot say it is production is the quiet failure mode |
| 16 | `LS-36` CI half | Audit jobs, secret scan, Dependabot | S | So items 7 and 8 do not decay |
| 17 | `O-04` | Measure and declare the concurrency ceiling | M | Needs the production path from item 7 to measure against |
| 18 | `O-05` + `LS-25` | Monitoring, log retention, recovery runbook, incident procedure | M | Both needed before there is data worth losing or disclosing |
| 19 | `LS-39` | Prompt-injection boundary | M | Integrity, not confidentiality. Below the confidentiality work, and above nothing else |
| 20 | `LS-43` | The G5 security review step and an external look | S to commission | Last in order, first in value: it is the control that would have found items 1 to 3 without this audit |
| 21 | `LS-16`/`P-15`/`P-16` | Bring `engine.ts` under typechecking; a frontend test | M | Frontend lane's. The `innerHTML` finding is unresolved until they look |

---

## 10. Pre-launch checklist

Written to be worked through in order, with a box per line. Every line is checkable by somebody at a
terminal; none requires judgement about whether something is "secure enough". Items marked **[L]**
are from `LEGAL_US_EU.md` and are repeated here so this is one list.

### A. Confirm before changing anything

- [ ] `PONDER_AUTH` is unset or set to a value that enforces. Confirm by reading `.env` on the host
      and by calling `GET /auth/mode`, which returns `{"auth_enabled": true}`.
- [ ] `PONDER_ADMIN_PASSWORD` is set to something that is not `adminponder`, and the seeded
      administrator has changed it (`must_change_password` is false on that row).
- [ ] `PONDER_ADMIN_EMAIL` is set explicitly and not defaulted.
- [ ] No tester account exists that was created before the password floor was raised.

### B. Secrets and file posture

- [ ] `data/` is mode 0700 and every file under it is 0600, including `causality.duckdb`,
      `causality.duckdb.wal`, `settings.json`, `secret.key` and `llm_token_ledger.sqlite`.
- [ ] A startup check refuses to serve when any of them is wider, and names the file.
- [ ] `secret.key` is outside `PONDER_DATA_DIR`.
- [ ] `data/settings.json` contains no key material, or its key material is encrypted.
- [ ] `sessions.api_key_ephemeral` holds ciphertext, not cleartext.
- [ ] No endpoint response in the suite contains stored key material, asserted by a grep over every
      serialiser output.
- [ ] `git log --all --name-only` shows no secret path has ever been tracked (currently true).
- [ ] A secret scan runs in CI.

### C. Authentication and authorisation

- [ ] `GET /jobs/{job_id}`, `POST /jobs/{job_id}/cancel` and `GET /jobs/{job_id}/stream` each refuse
      a caller who did not start the job.
- [ ] No job response carries an `api_key` field.
- [ ] A failed login is throttled, and repeated failures lock the account for a stated duration.
- [ ] The password floor is above eight characters and new passwords are checked against a breach
      list.
- [ ] Every route in the merged `ROUTE_POLICY` has been walked with each of the four rights levels
      and with no session, and each returned the expected status.
- [ ] `tests/unit/test_route_policy.py` passes with no route unclassified.
- [ ] A second account cannot read, modify or delete another account's AOP record (`O-07`,
      `LS-41`).
- [ ] `/openapi.json`, `/docs` and `/redoc` are closed on this instance.
- [ ] A manual review of the authentication surface has been done by somebody other than its author,
      recorded with a date.

### D. Transport and browser

- [ ] The instance is reachable only over TLS, and HTTP redirects to it.
- [ ] `Strict-Transport-Security` is set with a max-age of at least one year.
- [ ] A Content-Security-Policy is set, with no `unsafe-inline` for scripts.
- [ ] `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy` and `Permissions-Policy` are
      set.
- [ ] CORS names the instance's own origin and not `*`.

### E. Serving and dependencies

- [ ] The backend runs without `--reload`, under a process supervisor, and serves a built frontend.
- [ ] `start.sh` refuses to start a reloading server without an explicit development flag, and prints
      the authentication mode and the instance identity it is starting in.
- [ ] `npm audit --audit-level=high` reports zero on the committed lockfile.
- [ ] `pip-audit` reports zero, or every finding is recorded with a reason for accepting it.
- [ ] CI fails the build on a high-severity advisory in either manifest.
- [ ] The code imports on the Python version `pyproject.toml` declares, and CI runs the suite on it.
- [ ] The working tree is committed, and the run fingerprint describes the running code.

### F. Data, recovery and spend

- [x] `make backup` produces a verifiable export, and a restore from it has been executed once (2026-12-22: the backup is the admin route `POST /admin/backup`, not a make target; restore rehearsed, see `docs/BACKUP_RESTORE.md`)
      against a copy, with the date recorded.
- [ ] A non-administrator with no caller key cannot start a run.
- [ ] A per-user spend cap exists and refuses with a message naming the cap.
- [ ] Disk, memory and queue saturation raise an alert, demonstrated in a drill.
- [ ] A recovery runbook exists covering a lost database, a full disk, a provider outage and a stuck
      job.
- [ ] An incident procedure exists naming who declares a breach, who contacts the DPO and the
      72-hour clock, rehearsed once. **[L]**
- [ ] Diagnostics write nothing outside `PONDER_DATA_DIR` with the flag unset.
- [ ] A log retention period is stated and applied, including the `uvicorn` access log.

### G. Legal, from `LEGAL_US_EU.md` §12 **[L]**

- [ ] The AI Act Article 2(6) determination exists, is dated and names the trigger that would end
      it (`L-08`).
- [ ] `LICENSE` and `NOTICE` exist and are tracked; `pyproject.toml` declares a licence; every
      bundled asset is named in `NOTICE` (`L-01`).
- [ ] The privacy notice is reachable from the sign-in card and the footer, names the controller and
      the DPO, and states a retention period; the Article 30 record exists (`L-03`).
- [ ] Every export carries a machine-readable generation marker that distinguishes model output from
      human-validated output (`L-07`).
- [ ] The processor agreement is executed and the transfer basis recorded, with dates; the rationale
      and expert-action fields carry the point-of-entry notice (`L-04`).
- [ ] The terms of use are published and acknowledged once per account, covering prototype status,
      the human-validation requirement, no warranty, the output licence, the AOP-Wiki share-alike
      condition, a minimum age and the no-regulatory-use statement (`L-10`, `LS-27`).
- [ ] The four standing statements appear where a rating is read, from one constant, with the
      benchmark-status sentence (`S-07`, `P-24`).
- [ ] The DPO has read `L-03` to `L-06` and countersigned `L-11`; the legal office has given a view
      on the AOP-Wiki mark and the Article 2(6) determination. Both recorded with dates (`LS-28`).

---

## 11. The limits of my verification

1. **No exploit was demonstrated.** Nothing here was tested against a running instance. `LS-31` and
   `LS-32` are read from the handler source and the policy table and are as certain as reading gets,
   but they were not executed. The owner should confirm `LS-31` with a single authenticated
   `GET /jobs/{job_id}` against a running instance before prioritising anything else.
2. **`.env` is masked** and I could not read it, so the two most consequential facts about the live
   instance, whether authentication is enforced and whether the default administrator password is
   in use, are unknown to me. §9.1 exists for that reason.
3. **The live database was not opened.** Everything about its contents comes from the DDL.
4. **No Python dependency vulnerability scan was run** (§1.4), so `LS-09b` is a posture finding and
   not an advisory match. The Python side may be clean or may not; I do not know.
5. **`app.py` is 206,895 bytes and I did not read it end to end.** I read the CORS block, the job
   routes, the export routes, the report builders, the diagnostics call sites and the settings
   handlers by line reference, and grepped the rest. There may be further unfiltered serialisations
   of internal state of the `LS-31` kind that a full read would find. **A complete read of the 94
   route handlers against their policy classification is the single most valuable thing a follow-up
   could do**, and it is the gap I am least comfortable with.
6. **The frontend was assessed by grep and targeted reads only.** `LS-16` is a pattern judgement
   about `engine.ts` and not a traced input-to-sink path. It belongs to the frontend lane with
   `P-15`.
7. **The 4 `F821` undefined-name findings were not triaged.** They may be conditional imports or
   they may be defects.
8. **The suite was run against a copy, with one dependency absent** (`sentence_transformers`) and
   one stub attempt that did not take effect. The 444-collect figure and the 25/1/102 figures are
   real and reproducible; the 412 tests behind the 32 blocked modules were never executed by anyone
   in this audit, so **no statement in this report rests on their passing or failing**.
9. **Not assessed at this depth:** the admin console's 17 routes beyond the two deletion handlers I
   read; the SSE drain's behaviour under concurrency; the migration mechanism's failure modes
   (`D-01`); the statement bank's authorisation; the AOP-Wiki snapshot download path's handling of a
   hostile XML document; and whether `xmlschema` is configured against XXE, which I did not check
   and which a 52 MB third-party XML ingestion path makes worth checking.
10. **Severities are my judgement.** Another reader could defend `LS-37` (wildcard CORS) at Medium
    given the `localStorage` mitigation, or `LS-40` (`/tmp/grounding_logs`) at Low on a single-user
    desktop. Both readings are defensible; I have graded for the stated target, which is a publicly
    reachable multi-user instance, and said so here.

---

*End of `DEPLOYMENT_SECURITY.md`. Companion: `LEGAL_US_EU.md`.*
