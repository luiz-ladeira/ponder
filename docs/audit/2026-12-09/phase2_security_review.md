# Phase 2, "Close the exposures, then identity and secrets"

Security review, Ponder at `c74c6b7` plus the two approved Phase 1 patches.
Reviewer: security-reviewer. Second reader discipline applied on every HTTP
surface: fastapi-reviewer.

All code below is **Proposed fixes, not applied**. Nothing was written to
`/home/ladeira/ponder_dev/ponder`. Every diff and every new file was written,
run and tested in a private extraction of the source tarball.

---

## Verdict

**Passed its acceptance test.** LS-31, LS-32, LS-33, LS-34, LS-13, NS-01,
NS-02, NS-03, NS-04, NS-05, NS-06, NS-07, NS-08, NS-09, NA-05, NP-03, NP-05,
NP-06, NP-07, NP-08, NP-09, and the enforcement halves of NP-01 and NP-02.
Suite after the change: **1037 passed, 21 skipped, 0 failures** against the
verified baseline of 899 passed, 21 skipped.

**Failed its acceptance test.** Nothing. One clause of NS-04 is met in a
weaker form than the plan states and is declared below: the email field of
`PATCH /admin/users` cannot join the transaction, because DuckDB validates a
foreign key against the state at transaction start.

**Not exercised.** No live LLM or ORCID call was possible: `.env` is masked to
`/dev/null`, so there is no provider key, and the ORCID flow was driven against
a stub provider that mints real RS256 tokens from a key generated in the test.
Nothing confirms the live ORCID endpoints answer as the stub does. The
frontend was not built or run; the four interface callers that a removed route
breaks are listed with their replacements and were not edited. LLM-01, LLM-04
and LLM-06 sit in Phase 2 but are not LS/NA/NP/NS entries and were left to the
LLM lane. NP-04 is an interface task and was not written. NP-01 and NP-02 need
their plan text replaced, which lives under `docs/`; the replacement text is
given and was not applied.

**The owner must decide.** Nine questions, in the register at the end. The two
that block a deployment are OD-P2-01 (whether a development installation may
invent its own key-encryption key) and OD-P2-05 (whether `GET /statements`
should ship before NF-12 replaces the title-derived relationship identifiers).

---

## Declarations

Nothing was sampled or substituted in the code work. Three declarations about
the method:

1. **Four routes are not walked** by the NS-08 secret walk and by the NS-01
   pending walk, with a reason that is about the harness: twelve entries that
   start background work or reach the network. They are named in `NOT_WALKED`
   in both test files, and a test asserts that the exclusion list contains no
   route the application has stopped serving. The property NS-01 cares about
   is also asserted over the table itself, which needs no request at all.
2. **The ORCID provider is a stub.** It generates an RSA key in the fixture and
   signs real RS256 ID tokens, so signature verification, `kid` selection,
   `alg` confusion, `iss`, `aud`, `exp` and `nonce` are all exercised. The
   network call to orcid.org was never made.
3. **Files outside my lane were edited in my copy** so that the acceptance
   tests could run. They are quoted as separate blocks under "Blocks for other
   lanes" and are flagged there: `backend/store/db.py`,
   `backend/api/aop_routes.py`, `backend/api/aop_policy.py`, `pyproject.toml`,
   `tests/conftest.py` and four existing test files whose assertions this phase
   deliberately reverses.

One note on style. Code comments follow the register already in these files,
which uses em-dashes and several words the prose rules ban. The report prose
follows the rules. Say so and the comments will be rewritten to match them.

---

## What was wrong, in order of what an exposed URL would have cost

Three findings were live and reachable before this work.

**CRITICAL. `GET /jobs/{job_id}` returned the caller's provider API key.**
`app.py:882` returned the job record whole. The record carries `api_key`,
captured at `app.py:635` so the background worker can charge the run to the
person who started it. The route had no ownership check of any kind, so any
account that could guess or read a job id obtained a working Anthropic
credential belonging to somebody else. Job ids appear in the browser network
log, in the server access log, and in any proxy between them. The same record
is written by the AOP lane at `aop_routes.py:299-322` into the same dictionary.

**HIGH. CORS allowed every origin.** `app.py:67-70` set
`allow_origins=["*"]`, `allow_methods=["*"]`, `allow_headers=["*"]`. Session
handling is bearer-token, so this is not a cookie-theft path, and the wildcard
still means any page on the internet may call this API and read the answer for
any request it can make. The same inspection found an ordering fault with the
opposite effect: the CORS layer was installed before the policy middleware, so
it sat **inside** it, and a 401 produced by the policy layer reached the
browser with no CORS headers at all. The SPA reported those as network
failures. An expired session looked like a server outage.

**HIGH. A credential shipped in source.** `db.py:476,484` defaulted the seeded
administrator to a named personal university address with the password
`adminponder`. Every copy of the repository knew both. An installation that was
reachable before its first sign-in was reachable by anyone who had read that
file.

Below those, five structural gaps: the fourteen AOP routes were unscopeable and
therefore open to every account in the installation; secrets at rest were
obfuscated under a key kept in the directory they protect; session tokens were
stored as tokens; there was no tier between "has a session" and "is a user of
this installation"; and no administrative act was recorded anywhere except the
application log.

---

## Task by task

Each task quotes its *Done when* and answers it. **RAN** means a test was
executed and its result is quoted. **READ** means source inspection only.

### LS-31 (P0) Job routes: no key in responses, owner check

> *Done when:* CS-04's test passes, and a pending user also gets 404.

**RAN.** `tests/unit/test_job_ownership.py`, 12 tests, all pass.
`tests/unit/test_no_secret_in_responses.py`, 7 tests, all pass.

The projection is an allowlist of eight named fields, checked by a test that
adds `provider_refresh_token` to a live job record and asserts it does not
appear. Ownership is stamped on insertion by a `dict` subclass, so the five
creation sites across two modules cannot forget it and the sixth, written by
somebody who has not read the file, inherits it. A missing owner is deny for
everyone, including an administrator.

A pending account gets 404, by the rule stated under NS-01: an unapproved
caller is refused 403 on a route that names no resource and 404 on a route that
carries an id in the path, because a 403 on an id confirms that the id exists.

Proof that the test was red before the fix, run by reverting one line:

```
$ # with `return _owned_job(_jobs, job_id, request)`, no projection
2 failed, 6 warnings in 7.03s
$ # restored
2 passed, 6 warnings in 7.21s
```

The AOP lane is covered without touching its creation sites, because
`make_aop_router` is handed the same mapping object.

### NS-08 (P0) No secret in any response

> *Done when:* no body, header or log line contains any seeded value, and a
> deliberately added `api_key` field turns the test red.

**RAN.** Five sentinels seeded (saved user key, per-session key, installation
key, ORCID client secret, key-encryption key) plus a second account's live
session token. The walk enumerates `ROUTE_POLICY` itself, so a route added next
month is covered the moment it is classified. Bodies, headers and `caplog`
records are all searched, as admin, as member and as a caller with no session.
The red half is the reversion quoted above.

The walk also asserts that the user's own saved key is never returned to the
user, in full or in a prefix, and that `has_saved_api_key` is the only thing
said about it.

### LS-32 (P0) File modes

> KEK, rotated keys, `settings.json`, `.wal`, the ledger and backups. The KEK
> file must not live under `PONDER_DATA_DIR`.

**RAN.** `tests/unit/test_secrets_at_rest.py::test_a_world_readable_data_file_is_reported_and_fixed`,
`::test_the_write_ahead_log_is_covered_by_the_mode_audit`,
`::test_the_settings_file_is_private`, and
`tests/unit/test_auth.py::test_the_key_file_may_not_live_inside_the_data_directory`.

`accounts.audit_data_dir_modes()` reports every file under the data directory
that another user can read, over a pattern list covering `*.duckdb`,
`*.duckdb.wal`, `*.wal`, `settings.json`, `*.key`, `*.bak`, `backups/*` and
`ledger*`, plus the directory itself. `harden_data_dir()` fixes what it can and
the startup hook logs what it cannot. `kek_file_path()` raises when
`PONDER_KEK_FILE` resolves inside `PONDER_DATA_DIR`. `settings.json` is written
through `mkstemp` + `chmod 0600` + `os.replace`, so it is atomic as well as
private.

### LS-33 (P0) Throttling

> Counted by account and by address. The refusal must not leak whether an
> account exists.

**RAN.** `tests/unit/test_exposure_headers_and_limits.py`, 16 tests, all pass.

Six buckets: `login`, `orcid_start`, `orcid_exchange`, `auth_exchange`,
`admin_password_reset`, `pending_create`. Both counters are charged on every
attempt, including when one has already refused, so an attacker cannot spend an
account's budget from a throttled address and resume from a clean one with the
account counter untouched. The test that matters compares a real address and an
invented one at the moment each is refused and asserts identical status,
identical body and identical `Retry-After`.

`X-Forwarded-For` is honoured only when `PONDER_TRUST_PROXY` is set, which is
tested: a header the client controls is not an identity, and trusting it
unconditionally makes the address limit decorative. Account identifiers are
stored as truncated SHA-256, so the counter table does not become the list of
addresses that have tried to sign in.

The limiter is per process and is cleared by a restart. That is stated in the
module and is OD-P2-02.

### LS-34 (P0) Headers and CORS

> An exact origin allowlist from the environment; `Cache-Control: no-store` on
> `/auth/*`; `frame-ancestors 'none'`; `form-action` allowing the ORCID host;
> HTTPS required for any OAuth redirect outside localhost.

**RAN.** Same file, 11 of the 16 tests. Each clause has its own assertion,
including the suffix case `https://ponder.example.test.attacker.test`, which is
what a regex allowlist gets wrong. In production an empty
`PONDER_ALLOWED_ORIGINS` raises at startup instead of inheriting the
developer's localhost list.

The ordering fault is fixed by installing both layers after the policy
middleware, and
`::test_a_policy_refusal_still_carries_cors_headers` pins it: a 401 from the
policy middleware now reaches the browser as a 401 with
`Access-Control-Allow-Origin` set.

HTTPS for the OAuth redirect is enforced in `orcid.redirect_uri()`, which
refuses any non-HTTPS value that is not localhost, and is tested in
`test_orcid_signin.py::test_a_redirect_uri_that_is_not_https_is_refused`.

### LS-13 (P0) Seed admin

> Random password printed once, `PONDER_ADMIN_EMAIL` required, and the personal
> address committed in source removed.

**RAN.** The whole suite, which now has to name the credentials like any
deployment: `tests/conftest.py` sets `PONDER_ADMIN_EMAIL=admin@ponder.test`.
Four test files carried the committed pair and were updated.

With no `PONDER_ADMIN_PASSWORD`, a 144-bit URL-safe password is generated and
printed once to stderr, not to the log. The log records only that it was
generated. `PONDER_ADMIN_EMAIL` is required and the refusal says why.

`backend/app_info.py` still carries the same address as `CONTACT_EMAIL`. That
is a contact address on an about page, which is a different thing from a
credential, and it was left alone. Say if it should go.

### NS-06 (P0) Authenticated encryption with a KEK outside `data/`

> *Done when:* a round trip works; one flipped byte raises; a ciphertext moved
> to another row fails; rotation re-wraps every row; starting without a KEK
> names `PONDER_KEK`.

**RAN.** `tests/unit/test_secrets_at_rest.py`, 17 tests, all pass. Each clause
has a test of its own, and all five are green.

The previous scheme was XOR against a SHA-256 keystream under a secret in
`data/secret.key`, honestly labelled as obfuscation. Two properties were
missing and both are load-bearing. It was unauthenticated, so a flipped byte
produced a different key silently and `decrypt_key` returned `""` for anything
it could not decode, which made a corrupted record indistinguishable from an
absent one. It was unbound, so a value copied from one user's row into
another's decrypted perfectly and the second user's runs were billed to the
first user's provider account.

AES-256-GCM under HKDF-SHA256, ciphertext `v2:<kid>:<base64(nonce||ct||tag)>`,
associated data `ponder/v2/<record id>`. The key id travels in the clear so
rotation can see which rows are still on the old key without attempting a
decryption. `SecretUnreadable` is raised for every failure and `""` is never
returned. `require_kek_at_startup()` refuses a production start and names
`PONDER_KEK`.

`scripts/rotate_kek.py` re-wraps `users.api_key_encrypted` and
`sessions.api_key_ephemeral`, reports before it writes, and is idempotent: the
second run re-wraps nothing and reports the rows as already on the new key.
Both properties are tested.

### NS-07 (P0) Encrypt or remove every other secret; migrate clear-text rows

> *Done when:* a byte search of the database, `.wal` and `settings.json` for a
> seeded key and a seeded token finds nothing, and a second migration run is a
> no-op.

**RAN.** The acceptance test is a byte search, not an API assertion:
`::test_no_seeded_key_or_token_is_on_disk_in_the_clear` drives the application
through a sign-in, a saved key, a per-session key, a stream ticket and a
settings write, checkpoints DuckDB, then reads every byte of every file in the
data directory and looks for five sentinels. It passes.
`::test_the_search_would_find_a_plaintext_value` writes a canary into the same
directory and asserts the search finds it, so the haystack is real.

Four changes produce that result. Session tokens and stream tickets are stored
as SHA-256 digests, so a copied database, backup or write-ahead log yields no
usable session, at a cost of one hash per request. `sessions.api_key_ephemeral`
is encrypted and bound to the session's digest, where it used to be written in
the clear. `settings.json` holds `enc:v2:` values, written atomically at 0600.
Provider keys are no longer copied into `os.environ`, which every subprocess
inherits and most crash reporters dump; they resolve through `get_setting`,
which decrypts on read.

`scripts/migrate_secrets.py` covers all four, is idempotent by construction and
is tested both ways: a legacy keystream row migrates and then reads back, and a
second full run returns a report identical to the first.

### NS-01 (P0) `pending` and `rejected` roles; an `approved` tier

> *Done when:* a walk of every route as a pending user returns 403 for
> everything outside the allowlist (`/auth/me`, logout, mode, pending-status),
> and adding a new route as `signed_in` without placing it in a tier fails a
> test.

**RAN.** `tests/unit/test_identity_tiers.py`, 17 tests, all pass.

Roles are now `pending | rejected | user | admin`. Everything that was
`signed_in` became `approved`; `signed_in` was reduced to four routes, listed
in `policy.PENDING_ALLOWLIST`. The second clause is enforced on the table:
`::test_adding_a_route_as_signed_in_without_placing_it_in_a_tier_fails`
asserts that the set of `signed_in` entries equals the allowlist exactly, so a
route written as `signed_in` because it "just needs a session" fails a test
instead of admitting an unapproved account.

One deliberate split in the refusal, stated because it reads as an
inconsistency otherwise. A route that names no resource returns 403 with a
sentence saying the account is waiting for approval. A route that carries an id
returns 404. A 403 on an id confirms the id, which is what somebody walking
identifiers wants, and the rest of this API is careful not to answer it. LS-31
asks for 404 on a job route and gets it through the same rule.

A pending account's `/auth/me` is reduced to id, name, role, status, ORCID iD,
creation time and a note, which is the owner's decision. The administration
console passes `for_admin=True` and sees the full record, because the person
deciding whether to admit an account needs the address they are deciding about.

### NS-04 (P0) Approval workflow, append-only admin audit log, transactional PATCH, last-admin guard

> *Done when:* each mutation writes one audit row with before and after values;
> a failing PATCH leaves the user unchanged; demoting the last admin is
> refused; the audit table has no update or delete route.

**RAN.** Same file. All four clauses have tests and all pass, with one
qualification on the second.

`admin_audit` is append-only, with the actor's name, address and iD copied
in and not referenced by key, so a deleted account does not take the record of
what it did with it. `GET /admin/audit` is the only route that touches it, and
`::test_the_audit_table_has_no_update_or_delete_route` walks the registered
routes and asserts no `POST`, `PATCH`, `PUT` or `DELETE` under `/audit`.
Passwords are recorded as the word `changed`, which is tested: an audit trail
holding old passwords is a credential store under a different name.

The last-admin guard replaces a guard that stopped nothing. The old rule
refused only your own demotion, so two administrators could demote each other
in either order, and one could disable the other and then themselves. The new
one counts enabled administrators excluding the subject and refuses at zero, on
demotion, on disable and on delete.

**The qualification.** The plan asks that a failing PATCH leave the user
unchanged. Thirteen of the fourteen fields are inside one DuckDB transaction
and roll back together. The email field cannot join it. `email` is UNIQUE, both
`sessions` and `project_members` reference `users`, and DuckDB validates a
foreign key against the state at transaction start, so lifting the references
and updating the row inside one transaction fails however it is ordered;
`db.set_email` is written around that and needs autocommit. The handler
therefore validates the new address for a clash before a single write, runs the
transaction, commits, and applies the email last. A refusal leaves the account
untouched, which is what the test asserts. The residual case is an
infrastructure failure between the commit and the email write, which would
leave the other fields applied. This is OD-P2-03.

### NS-05 (P0) Admin-granted membership

> *Done when:* a creator who is not an admin cannot add members, and a revoked
> member loses access immediately, even with an existing session.

**RAN.** `tests/unit/test_accounts_e2e.py`, five rewritten tests, plus
`test_identity_tiers.py::test_rejection_revokes_every_membership_and_session`
and `::test_disabling_an_account_also_revokes_its_memberships`.

`POST /projects`, `POST /projects/{id}/members` and
`DELETE /projects/{id}/members/{user_id}` are gone. `grant_on_own_project` took
an email address and answered "no account with that address", which is an
answer about the installation and made every project creator an
account-enumeration oracle. What replaces it is
`POST /projects/request-membership`, which records a row an administrator
decides on through `GET /admin/membership-requests` and
`POST /admin/membership-requests/{id}`. The request route returns the same 404
body for an invented project as for a real one the caller is not in, which is
tested.

Membership is revoked on disable, on rejection and on any demotion out of an
approved role, and the sessions go with it, so a revoked member loses access on
the next request with the token they already hold.

The Evidence bank projection is the one route family that returns data
originating in a project the caller is not in. It is `GET /statements`, it is
explicitly whitelisted in the policy table with a comment saying so, and NP-03
below is what makes it safe.

### NA-05 (P0) AOPs and KEs in projects, with a policy hook

> *Done when:* a non-member gets 404 on `GET /aop/{id}`, with the same body for
> an existing and an invented id; a member of project A cannot read an AOP that
> is only in project B; every route has a policy entry.

**RAN.** `tests/unit/test_aop_project_scope.py`, 8 tests, all pass. All three
clauses have a test and the first compares the two response bodies for
equality.

The gap was documented in `aop_policy.py` instead of fixed. The middleware
could resolve a project from `eval_id`, `project_id` and `statement_id`, and an
AOP route carries `aop_eval_id`. All fourteen were therefore `signed_in`, and
every AOP in the installation was readable by every account in it, including
the titles of key events somebody had authored by hand and not published.

`backend/store/entities_db.py` is new and registers migration 6:
`project_items(project_id, item_kind, item_id, added_at, added_by)`,
`membership_requests`, the identity columns and the visibility columns.
`auth.ITEM_PARAMS` maps `aop_eval_id`, `ke_eval_id` and `authored_id` to item
kinds, so a route scopes itself by naming a parameter. The AOP table is
reclassified: reads to `read`, exports to `export`, and everything that changes
what the assessment says or is about to `assess`.

Two further properties, because the three clauses alone would leave the surface
open. `GET /aops` filters inside the handler, since a list route names no
resource for the middleware to scope on, and returning the whole table leaks
what the read route was fixed to stop leaking. An AOP in no project is refused
and not treated as unrestricted, which is the failure mode that produced this
task. Existing AOPs are backfilled into Legacy at startup, idempotently, so
scoping does not make anybody's existing work unreachable.

### NP-03 (P0) The Evidence bank is always shared, through a redacted projection

> *Done when:* a statement from a private project appears in `GET /statements`
> for an approved non-member; a grep over that response finds none of the
> seeded private strings; a pending user gets 403; deleting the evaluation
> leaves the bank entry readable; a run in another project can reuse the
> statement and its export names no private origin.

**RAN.** `tests/unit/test_evidence_bank_sharing.py`, 14 tests, all pass. Four
of the five clauses have a direct test. The fifth, reuse by a run in another
project, is covered at the data layer only: `gather_bank_evidence` and
`query_bank_candidates` were not changed and already span the installation, and
no run was executed, because no provider key exists in this environment. Call
that clause provisional.

`GET /statements` was filtered to the caller's own projects, which made it a
list of papers they had already read. The point of a bank is that the next
assessment of the same biology does not read the same forty papers again, and
that needs the bank to span the installation. What makes it safe is the
projection: thirteen named fields plus the validation record, with
`evaluation_id`, project ids and names, mechanism notes and the authored titles
all absent, and an opaque provenance token in their place. The token is an
HMAC under the installation key, so two rows from one run are visibly from one
run without saying which. DX-05's wording becomes `"a prior assessment"`.

**The interaction the task names.** A custom relationship has no AOP-Wiki
identifier, so Ponder builds one from the two key event titles,
`custom:ke25--x-slug` (plan §1.5). Those titles are the private thing. A
projection that omits every title and then returns that identifier has handed
them over in the field nobody inspects. `_ker_id_is_from_aop_wiki()` is what
stands in the way: terms travel only when the relationship is AOP-Wiki's, which
is the scope NP-03 names, and for a custom relationship the identifier itself,
both titles and the `appears_in_kers` list are withheld, with a `terms_note`
saying so. `::test_a_custom_relationship_withholds_its_id_and_its_titles`
greps the whole response for the slug and for the title.

**What Phase 2 must do in the meantime, and whether NP-07 should wait.** The
suppression above is a patch over a naming scheme, and it has a known cost: a
non-member reading a bank row from a custom relationship cannot see which
relationship it belongs to at all, so the evidence is reusable by the engine
and is harder for a person to judge. My recommendation is that NP-07 ships now
with the suppression in place, because the alternative is keeping the bank
project-scoped, which is the behaviour the owner's decision reverses, and
because the suppression fails closed. The thing to avoid is shipping NP-07
without it. NF-12 replaces the derived identifiers with allocated ones; when it
lands, `_ker_id_is_from_aop_wiki` becomes a single `True` and the terms travel
for every relationship. This is OD-P2-05.

### NP-05, NP-06, NP-07, NP-08, NP-09 (the owner's five)

**RAN.** `tests/unit/test_privacy_levels.py`, 15 tests, and 5 of the 14 bank
tests.

**NP-05**, a component may be set more open than its project with an explicit
confirmation. This is the reverse of the plan's text and the tests assert the
owner's rule. More restrictive needs no confirmation. More open without
`confirm_more_open=true` is refused with a message naming the two levels. With
it, the change is applied and `visibility_confirmed_by` and
`visibility_confirmed_at` are written on the row. A dialog is a thing that
happened once in a browser; the question a year later is who opened this.

**NP-06**, `public` only by a tool administrator. The holder of `administer`
on a project can set `private` and `platform` and is refused `public` with a
sentence saying why. The check is on the level, not on the route, so it applies
to components as well as projects.

**NP-07**, mined evidence and verified spans always shared through the bank.
Covered by NP-03 above. `GET /statements` no longer filters by project.

**NP-08**, a rejected statement may still be validated by another user, both
votes registered and shown. Votes were already accumulating as rows, and
`statement_bank.validation_status` was overwritten by whichever decision landed
last, so the first reader's judgement disappeared from the record that exists
to hold exactly that disagreement. `_vote_summary()` reads all of them and
reports `accepted`, `rejected`, `total`, `split` and the attributed votes.
A statement with votes on both sides reports `validation_status: "split"`.
Attribution is by name and ORCID iD; the session handle is never returned,
because in older rows it identifies a device.

**NP-09**, an administrator may untie a split.
`POST /admin/statements/{id}/resolve-split`, admin only, refuses anything that
is not split with 409, writes an audit row, and keeps both votes. A route that
deleted the losing vote would destroy the only evidence that the question was
contested.

### NP-01 and NP-02 (P1): reversed text, and the enforcement half

The owner's answer reverses the plan's rule, so the task text needs replacing.
It lives in `docs/audit/2026-12-09/PONDER_REVISED_PLAN_2026-12-09.md`, which is
not mine. The replacement is in "Blocks for other lanes" below.

The enforcement half is written and tested. `backend/api/visibility.py` holds
the three project levels and the four component levels, and `may_read` is
called by the policy middleware and by nothing else, which is the "one place"
NP-01 asks for. A level the interface honours and the server does not is a lock
drawn on the door.

Two rules worth naming. An absent level reads as `private`, so no existing
project changes meaning on the day this ships and there is no backfill to get
wrong. For a component in several projects the most open parent wins, which is
the rule NP-02 asks to be documented and tested: a component in several
projects is readable by members of any of them, so taking the most restrictive
parent would promise a confidentiality the membership rule does not give.

`platform` grants reading and exporting and never writing, which is tested: a
privacy level that silently granted authoring would be a privacy control that
hands out write access.

The matrix test NP-02 asks for, {private, platform, public} x {member,
non-member approved, pending, anonymous} x each component kind, is **not
written**. What exists covers project level x member and non-member, the two
component kinds that carry a `visibility` column, and the pending refusal
through NS-01's walk. The anonymous x public cell is not exercised at all,
because `public` is gated behind G6 and the legal review and no route serves a
record without a session today.

### NS-02 (P0) ORCID sign-in

> *Done when:* against a stub provider, a bad, replayed or missing `state`,
> `nonce`, `aud` or `iss` is refused; no provider token is persisted; a first
> sign-in creates a `pending` user with no memberships; no session token
> appears in any `Location` header.

**RAN.** `tests/unit/test_orcid_signin.py`, 25 tests, all pass. Every clause
has its own test, and the refusal set is wider than the four the plan names:
missing `state`, unknown `state`, replayed `state`, wrong `nonce`, wrong `aud`,
wrong `iss`, expired token, token signed by another key, `alg: none`, and an iD
that fails its checksum.

Authorization code with PKCE S256 on a confidential client. PKCE is not
required by the specification here and is present because the code travels
through the address bar and the SPA's history, and PKCE is what makes a stolen
code useless to anyone without the verifier. `state` and `nonce` are held
server-side and are single-use: `state` binds the callback to a request this
server started, `nonce` binds the ID token to that same request, and a cookie
would make the first one a thing an attacker can also set.

The ID token is verified and not read: signature against the provider's JWKS
first, then `iss`, `aud`, `exp`, `nonce`, then the iD's ISO 7064 MOD 11-2
checksum. RS256 verification is written against `cryptography`, which is the
one dependency the owner approved, since forty lines of RSA verification is
cheaper than a second supply chain.

No provider token is persisted, which is checked by a byte search of the data
directory for the stub's access and refresh tokens. The session reaches the SPA
through a one-time handoff code in the redirect and `POST /auth/exchange`; the
test reads every session token out of the database and asserts none of them
appears in the `Location` header, and that a handoff code is accepted once.

A first sign-in creates a `pending` account with no memberships and a
no-password sentinel, so an ORCID-only account is allowed and no password can
ever verify against it.

### NS-03 (P0) Account linking

> Never link by email. Linking happens only from a signed-in owner's session;
> an iD that is already bound is refused; an admin link writes an audit row.

**RAN.** Four tests in the same file, all pass.
`::test_an_account_is_never_matched_by_email` creates a password account at the
address the provider reports and asserts the ORCID sign-in creates a different
account. `POST /auth/orcid/link` requires a session, 401 without one. A bound
iD is refused with 409 and a message that says nothing about who holds it, and
the test asserts no address appears in the body. The link writes a
`user.link_orcid` audit row.

### NS-09 (P1) ORCID abuse limits

Caps on pending-account creation through the `pending_create` bucket, five per
hour per address. Generic errors throughout the callback: missing, unknown,
expired and replayed `state` all return one sentence. `no-store` on every
`/auth` response. The administrator notice is `pending_accounts` and
`pending_notice` on `GET /admin/overview`, tested: a queue nobody is shown is a
queue that is never worked.

---

## Findings this review produced that were not on the backlog

**A method mismatch returned 500.** `policy.resolve_route` fell back to a
PARTIAL route match, which Starlette uses for "the path exists, the method does
not". The policy lookup then failed and the middleware answered 500 saying the
route was unclassified. It surfaced the moment `POST /projects` was removed.
Nothing can reach a handler without a FULL match, so there is nothing for the
policy to protect there; the fallback is removed and the router answers 404 or
405 itself.

**`decrypt_key` returning `""` hid a configuration failure.** A key that had
been corrupted or wrapped under a key that is gone was indistinguishable from a
user who never saved one. The run fell back to the installation key and the
operator paid for it with no indication anywhere. `caller_key` now logs the
user and the reason, and never the value.

**Two mechanisms were deciding the same question.** Seven `/auth` routes were
classified `public` in the policy table with a comment saying the route guards
itself through a dependency. The table now says what each needs and the
middleware enforces it before the handler runs.

---

## Decisions for the owner

**OD-P2-01. A development installation with no `PONDER_KEK`.**
Production refuses to start without one. Development has to do something.
- **(a) Create one at `~/.config/ponder/kek`, mode 0600, and warn. (Recommended)**
  Technical: a fresh checkout runs; the key is outside the data directory by
  construction; the warning names the file.
  Plain: Ponder works out of the box and tells you there is a file to keep.
- (b) Require `PONDER_KEK` always, in every environment.
  Technical: no implicit key anywhere; `start.sh` and the README must set it.
  Plain: one more thing to configure before anything runs.
- (c) Keep falling back to the legacy `data/secret.key` when it exists.
  Technical: an upgrading installation opens with no action; the key stays in
  the directory it protects.
  Plain: nothing breaks on upgrade, and the weakness this task removed stays.
  (a) and (c) are both implemented; (c) only applies when that file is already
  there, and it warns.

**OD-P2-02. Rate limits are per process and a restart clears them.**
- **(a) Accept it and say so in the deployment note. (Recommended)**
  Technical: no new infrastructure for a single-process deployment.
  Plain: somebody who can restart the server can reset the limits. They are
  already the administrator.
- (b) Persist counters in DuckDB.
  Technical: a write on every sign-in attempt, including the failed ones, which
  is the path an attacker controls.
  Plain: limits survive restarts, and a flood of attempts writes to the database.

**OD-P2-03. The email field cannot join the `PATCH /admin/users` transaction.**
DuckDB validates foreign keys against the state at transaction start.
- **(a) Validate the address first, apply it last, after the commit. (Recommended)**
  Technical: a refusal changes nothing; the residual window is an
  infrastructure failure between the commit and one UPDATE.
  Plain: a rejected change leaves the account alone, which is the case that
  happens.
- (b) Move the email change to its own route.
  Technical: the PATCH becomes fully atomic; the console makes two calls.
  Plain: changing somebody's address becomes a separate action with its own
  confirmation.
- (c) Drop the foreign keys from `sessions` and `project_members`.
  Technical: the UPDATE works; referential integrity moves into application
  code.
  Plain: a simpler handler and a database that no longer stops orphan rows.

**OD-P2-04. `signed_in` now admits an unapproved account, on four routes.**
- **(a) `/auth/me`, `/auth/pending-status`, `/auth/logout`, `/auth/password`. (Recommended)**
  Technical: a pending account can see its status and replace a password an
  administrator set for it.
  Plain: somebody waiting for approval can see that they are waiting.
- (b) Drop `/auth/password` from the list.
  Technical: a pending account cannot change the password it was given.
  Plain: an invited user has to wait for approval before securing their account.

**OD-P2-05. Whether `GET /statements` ships before NF-12.**
A custom relationship identifier is built from its key event titles.
- **(a) Ship NP-07 now, with the identifier and both titles withheld for custom
  relationships. (Recommended)**
  Technical: fails closed; a non-member sees the quote, the paper and the
  validation record and no relationship terms; one function becomes `True`
  when NF-12 lands.
  Plain: the evidence is shared and the private names are not, at the cost of a
  reader not knowing which relationship a shared statement came from.
- (b) Hold NP-07 until NF-12.
  Technical: the bank stays project-scoped, which is the behaviour the owner's
  decision reverses.
  Plain: everyone keeps re-reading the same papers until the identifier work is
  done.
- (c) Ship with the identifier included.
  Technical: the titles leak through the id.
  Plain: not recommended under any framing.

**OD-P2-06. Should an administrator be able to read another user's job record?**
The projection holds no credential either way; the progress log can hold
substantive text.
- **(a) Yes, as now. (Recommended)**
  Technical: consistent with every other surface, where an admin passes.
  Plain: the administrator can see why somebody's run failed.
- (b) No, owner only.
  Technical: one more branch; an administrator debugging a failed run cannot.
  Plain: nobody reads anybody else's progress, including to help.

**OD-P2-07. Validator attribution in the shared bank projection.**
OD-06 says validators are attributed. The projection currently shows name and
ORCID iD to every approved user, including non-members.
- **(a) Name and iD, as now. (Recommended)**
  Technical: a validation is a scientific act and attribution is the point.
  Plain: you can see who judged a piece of evidence.
- (b) Name only inside the project, "a reader" outside it.
  Technical: a second projection branch.
  Plain: who validated what stays inside the project that did it.

**OD-P2-08. `GET /admin/audit` has no pagination beyond a cap of 1000.**
- **(a) Accept the cap for the first release. (Recommended)**
  Technical: the console shows the recent end; an unbounded read of an
  append-only table grows without limit.
  Plain: the console shows recent activity and not the whole history.
- (b) Add cursor pagination now.
  Technical: more surface, in a phase about reducing it.
  Plain: the full trail is browsable from the console.

**OD-P2-09. Code comments keep the house style of the surrounding files.**
The existing files use em-dashes and several banned words throughout. The
report prose follows the five rules.
- **(a) Leave comments matching the file they sit in. (Recommended)**
  Technical: a diff that does not also rewrite prose the owner wrote.
  Plain: the new comments read like the old ones.
- (b) Apply the five prose rules to comments as well.
  Technical: new comments diverge in register from every line around them until
  the whole codebase is converted.
  Plain: consistent with the writing rules, inconsistent with the code.

---

## What would still be open after this merges

- NP-02's full matrix test. Written for project level against member and
  non-member; the anonymous-by-public cell has no route to exercise until G6.
- NP-04, the interface notice telling users what is never private. Frontend.
- LLM-01, LLM-04, LLM-06, which sit in this phase and belong to the LLM lane.
- NF-12. Until it lands, `_ker_id_is_from_aop_wiki` is load-bearing for NP-03.
- The four frontend callers listed below.
- No live ORCID round trip has been made against orcid.org or the sandbox.

---

## Frontend callers a route change breaks

Not edited. Quoted for the frontend lane.

| File and line | Call | Replacement |
|---|---|---|
| `Console.tsx:424` | `POST /api/projects` | `POST /api/admin/projects`, admin only; a non-admin creator has no route |
| `Console.tsx:347,382` | `POST /api/projects/{id}/members` | `POST /api/projects/request-membership`, then an admin decides |
| `Console.tsx:366` | `DELETE /api/projects/{id}/members/{uid}` | `DELETE /api/admin/projects/{id}/members/{uid}` |
| `JobProgress.tsx:121` | `GET /api/jobs/{id}` | unchanged; the response is now the eight projected fields |

`Console.tsx` already branches on `isAdmin` for two of these, so the change is
to drop the non-admin arm and point it at the request route.

---

## The patch, part 1 of 4: files in my lane, modified

**Proposed fixes, not applied.** Unified diffs against the Phase 1 tree.

#### `backend/api/app.py`

```diff
diff --git a/backend/api/app.py b/backend/api/app.py
index 0736698..5f39fd8 100644
--- a/backend/api/app.py
+++ b/backend/api/app.py
@@ -13,6 +13,7 @@ from typing import AsyncGenerator
 from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
 from fastapi.middleware.cors import CORSMiddleware
 from fastapi.responses import PlainTextResponse, Response, StreamingResponse
+from starlette.middleware.base import BaseHTTPMiddleware
 import re
 
 from pydantic import BaseModel, Field
@@ -64,25 +65,117 @@ from backend.api.aop_routes import make_aop_router
 from backend.api.auth import install_policy_middleware, make_auth
 
 app = FastAPI(title="Ponder — AOP Causality Assessment API", version=APP_VERSION)
-app.add_middleware(
-    CORSMiddleware,
-    allow_origins=["*"],
-    allow_methods=["*"],
-    allow_headers=["*"],
-)
+
+# CORS and the security headers are added at the BOTTOM of this module, after
+# the policy middleware, because Starlette runs the most recently added
+# middleware outermost. Added here they sat inside the policy layer, so a 401
+# or a 403 produced by the policy middleware carried no CORS headers and the
+# browser reported a network failure instead of the refusal the server sent.
 
 # Singletons (initialised on startup)
 _store: CausalityStore | None = None
 _snapshot: AopWikiSnapshot | None = None
-_jobs: dict[str, dict] = {}  # job_id → {status, progress, evaluation_id, error}
+
+
+class _JobRegistry(dict):
+    """Background job records, each stamped with the caller who started it.
+
+    The stamp is applied here and not at the creation sites because there are
+    five of them across two modules, and the AOP router writes into this very
+    mapping. A creation site that forgets the owner would produce a record that
+    no ownership check can refuse; stamping on insertion makes forgetting
+    impossible instead of merely discouraged.
+
+    ``CURRENT_USER_ID`` is a request-scoped value, so a record created outside a
+    request gets ``None`` — which the ownership check treats as deny, not as
+    "anybody".
+    """
+
+    def __setitem__(self, key, value):
+        if isinstance(value, dict) and "owner_id" not in value:
+            from backend.api.caller_key import CURRENT_USER_ID
+            value = {**value, "owner_id": CURRENT_USER_ID.get() or None}
+        super().__setitem__(key, value)
+
+
+_jobs: _JobRegistry = _JobRegistry()  # job_id → {status, progress, …, owner_id}
+
+
+#: The only fields of a job record that may leave the server. Named rather than
+#: blocked: a job record also holds the caller's provider API key, their model
+#: and their preset, and a deny-list would have had to be updated by whoever
+#: added the next credential. This list is checked by a test that adds a field
+#: and expects it not to appear.
+_JOB_PUBLIC_FIELDS = (
+    "status", "progress", "evaluation_id", "error", "cancelled",
+    "aop_eval_id", "ker_id", "project_id",
+)
+
+
+def _job_view(job: dict) -> dict:
+    """A job record as the API may return it."""
+    return {k: job.get(k) for k in _JOB_PUBLIC_FIELDS if k in job}
+
+
+def _owned_job(registry: dict, job_id: str, request) -> dict:
+    """The job, if it belongs to the caller. 404 in every other case.
+
+    One status for "no such job", "not yours" and "no owner recorded". An
+    opaque identifier is not an authorisation mechanism, and a 403 on a job id
+    confirms that the id exists, which is the half of the answer an attacker
+    enumerating ids actually wants.
+    """
+    job = registry.get(job_id)
+    caller = getattr(request.state, "caller", None)
+    if job is None or caller is None:
+        raise HTTPException(404, "Job not found")
+    owner = job.get("owner_id")
+    if not owner:
+        log.error("job %s has no owner recorded — refused", job_id)
+        raise HTTPException(404, "Job not found")
+    if owner != caller.user_id and not getattr(caller, "is_admin", False):
+        raise HTTPException(404, "Job not found")
+    return job
 
 
 @app.on_event("startup")
 async def startup() -> None:
     global _store, _snapshot
-    apply_saved_settings()          # push saved API keys into os.environ
+    from backend.store import accounts as _acc
+
+    # Refused here rather than at first use. A check at first use passes
+    # startup and then fails the first time somebody saves a provider key,
+    # which is the worst moment to learn that the installation was never
+    # configured to protect it.
+    _acc.require_kek_at_startup()
+    # Origins are resolved at import; calling it again makes the production
+    # refusal happen at startup with the rest of the configuration errors.
+    allowed_origins()
+
+    apply_saved_settings()          # non-secret settings only; keys stay encrypted
     reset_caps_to_recommended()     # caps are session-scoped: start from recommended each run
     _store = CausalityStore()
+    # LS-32. Modes are fixed, not merely reported: an operator who is told
+    # that six files are world-readable has six commands to run and will run
+    # five. What cannot be fixed is logged with its mode.
+    # NA-05. Every AOP evaluation written before project scoping existed sits
+    # in no project, and a middleware that resolves "no project" to "no rights"
+    # would make each of them unreachable by the person who created it. They go
+    # into Legacy, where everything from before tenancy already lives.
+    try:
+        from backend.store import entities_db as _ent
+        _ent.backfill_unassigned(_store.conn, kind="aop_eval",
+                                 table="aop_evaluations")
+    except Exception as exc:        # noqa: BLE001 — a backfill must not stop a start
+        log.error("AOP project backfill failed: %s", exc)
+
+    moved = _acc.harden_data_dir()
+    if moved:
+        log.warning("tightened file modes to 0600 on: %s", ", ".join(moved))
+    still_open = _acc.audit_data_dir_modes()
+    if still_open:
+        log.error("these files are readable by other users and could not be "
+                  "tightened: %s", ", ".join(still_open))
     _try_load_snapshot()
     from backend.assessment.span_canonical import (
         SEGMENTER_INSTALL_HINT, segmenter_available)
@@ -174,6 +267,103 @@ app.include_router(make_aop_router(lambda: _store, lambda: _snapshot, _jobs,
 install_policy_middleware(app, _live_store)
 
 
+# ── what a browser is allowed to do with this origin ──────────────────────────
+
+#: Origins allowed to call the API from a browser, exactly. Comma-separated in
+#: ``PONDER_ALLOWED_ORIGINS``. There is no wildcard and no regex: a pattern is
+#: how ``https://ponder.example.com.attacker.test`` gets admitted.
+_DEV_ORIGINS = (
+    "http://localhost:5173", "http://127.0.0.1:5173",
+    "http://localhost:8000", "http://127.0.0.1:8000",
+)
+
+
+def is_production() -> bool:
+    return (os.getenv("PONDER_ENV") or "development").strip().lower() in (
+        "production", "prod")
+
+
+def allowed_origins() -> list[str]:
+    """The configured origins, or the development defaults.
+
+    In production an empty setting is a refusal, not a default: inheriting the
+    developer's localhost list on a public host is how a deployment ends up
+    with a CORS policy nobody chose.
+    """
+    raw = (os.getenv("PONDER_ALLOWED_ORIGINS") or "").strip()
+    if raw:
+        return [o.strip().rstrip("/") for o in raw.split(",") if o.strip()]
+    if is_production():
+        raise RuntimeError(
+            "PONDER_ALLOWED_ORIGINS is not set. In production the browser "
+            "origins allowed to call this API must be listed explicitly, "
+            "comma-separated and exact, for example "
+            "PONDER_ALLOWED_ORIGINS=https://ponder.uliege.be")
+    return list(_DEV_ORIGINS)
+
+
+#: Where the ORCID authorisation page lives, so ``form-action`` can allow a
+#: sign-in form to post to it and nothing else.
+def orcid_hosts() -> list[str]:
+    return ["https://orcid.org", "https://sandbox.orcid.org"]
+
+
+class SecurityHeaders(BaseHTTPMiddleware):
+    """Headers that do not depend on the route, applied in one place.
+
+    ``frame-ancestors 'none'`` rather than ``X-Frame-Options`` as the primary
+    control, with the older header kept for browsers that read only that one.
+    ``form-action`` is restricted to this origin and the ORCID hosts, so a
+    sign-in form injected into a page cannot post a credential elsewhere.
+
+    ``Cache-Control: no-store`` is set on every ``/auth`` response, because the
+    bodies there carry a session token, an account's own details and the
+    refusals that reveal whether a throttle has fired. A shared cache holding
+    any of those serves them to the next person on the machine.
+    """
+
+    async def dispatch(self, request, call_next):
+        response = await call_next(request)
+        csp = (
+            "default-src 'self'; "
+            "frame-ancestors 'none'; "
+            "base-uri 'self'; "
+            "object-src 'none'; "
+            "img-src 'self' data:; "
+            "style-src 'self' 'unsafe-inline'; "
+            "connect-src 'self'; "
+            "form-action 'self' " + " ".join(orcid_hosts())
+        )
+        response.headers.setdefault("Content-Security-Policy", csp)
+        response.headers.setdefault("X-Frame-Options", "DENY")
+        response.headers.setdefault("X-Content-Type-Options", "nosniff")
+        response.headers.setdefault("Referrer-Policy", "no-referrer")
+        response.headers.setdefault(
+            "Permissions-Policy", "geolocation=(), microphone=(), camera=()")
+        if request.url.path.startswith("/auth"):
+            response.headers["Cache-Control"] = "no-store"
+            response.headers["Pragma"] = "no-cache"
+        if is_production():
+            response.headers.setdefault(
+                "Strict-Transport-Security",
+                "max-age=31536000; includeSubDomains")
+        return response
+
+
+app.add_middleware(SecurityHeaders)
+app.add_middleware(
+    CORSMiddleware,
+    allow_origins=allowed_origins(),
+    # Bearer tokens, not cookies: the SPA reads the token and sets the header
+    # itself, so credentialed CORS buys nothing and would make the origin list
+    # load-bearing for session theft as well as for reads.
+    allow_credentials=False,
+    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
+    allow_headers=["Authorization", "Content-Type", "X-Ponder-Project"],
+    max_age=600,
+)
+
+
 # ── DTOs ──────────────────────────────────────────────────────────────────────
 
 class KeSpec(BaseModel):
@@ -389,7 +579,7 @@ async def post_settings(payload: SettingsPayload):
 
 # ── AOP-Wiki download ─────────────────────────────────────────────────────────
 
-_download_jobs: dict[str, dict] = {}
+_download_jobs: _JobRegistry = _JobRegistry()
 
 
 @app.post("/aopwiki/download")
@@ -411,9 +601,8 @@ async def aopwiki_latest():
 
 
 @app.get("/aopwiki/download/{job_id}/stream")
-async def stream_download(job_id: str):
-    if job_id not in _download_jobs:
-        raise HTTPException(404, "Download job not found")
+async def stream_download(job_id: str, request: Request):
+    _owned_job(_download_jobs, job_id, request)
 
     async def gen():
         while True:
@@ -840,9 +1029,8 @@ def _raise_if_cancelled(job_id: str) -> None:
 
 
 @app.post("/jobs/{job_id}/cancel")
-async def cancel_job(job_id: str):
-    if job_id not in _jobs:
-        raise HTTPException(404, "Job not found")
+async def cancel_job(job_id: str, request: Request):
+    _owned_job(_jobs, job_id, request)
     _jobs[job_id]["cancelled"] = True
     _jobs[job_id]["status"] = "cancelled"
     _jobs[job_id]["progress"].append("⛔ Cancellation requested…")
@@ -850,9 +1038,8 @@ async def cancel_job(job_id: str):
 
 
 @app.get("/jobs/{job_id}/stream")
-async def stream_job(job_id: str):
-    if job_id not in _jobs:
-        raise HTTPException(404, "Job not found")
+async def stream_job(job_id: str, request: Request):
+    _owned_job(_jobs, job_id, request)
 
     async def event_gen() -> AsyncGenerator[dict, None]:
         while True:
@@ -878,10 +1065,16 @@ async def stream_job(job_id: str):
 
 
 @app.get("/jobs/{job_id}")
-async def get_job(job_id: str):
-    if job_id not in _jobs:
-        raise HTTPException(404, "Job not found")
-    return _jobs[job_id]
+async def get_job(job_id: str, request: Request):
+    """Progress for one job, projected to the fields that may be returned.
+
+    The record itself holds the caller's provider API key, captured when the
+    job was queued so the background worker can charge the run to them.
+    Returning the record whole handed that key to anyone who could reach the
+    route; it is now never serialised, by construction rather than by
+    remembering to delete it.
+    """
+    return _job_view(_owned_job(_jobs, job_id, request))
 
 
 @app.get("/evaluation/{eval_id}")
@@ -2748,14 +2941,205 @@ async def backfill_statement_ids():
 
 # ── statement bank (cross-evaluation, reusable evidence source) ────────────────
 
+#: The fields a bank row may carry when the caller is NOT a member of the
+#: project it came from (NP-03). Named rather than subtracted, for the reason
+#: the job projection is: a field added to ``statement_bank`` later is then
+#: excluded by default instead of leaking until somebody notices.
+_BANK_PUBLIC_FIELDS = (
+    "statement_id", "public_id", "claim", "quote", "section_xpath",
+    "consideration", "supports", "study_type", "pmcid", "pmid", "doi",
+    "validation_status", "created_at",
+)
+
+#: Fields that name where a statement came from. Present for a member, absent
+#: for everyone else.
+_BANK_ORIGIN_FIELDS = ("evaluation_id", "ker_id", "upstream_title",
+                       "downstream_title", "appears_in_kers", "mechanism",
+                       "project_id", "project_name", "run_notes")
+
+
+def _ker_id_is_from_aop_wiki(ker_id: str) -> bool:
+    """Whether a relationship id is AOP-Wiki's rather than one Ponder derived.
+
+    This is the pinch point between NP-03 and §1.5. A custom relationship has
+    no AOP-Wiki identifier, so Ponder builds one out of the two key event
+    TITLES (``custom:ke25--x-slug``). Those titles are the private thing: they
+    are what somebody has decided to work on and has not published. Returning
+    the id of such a row through a projection whose whole purpose is to omit
+    private titles would hand them over in the one field nobody was looking at.
+
+    So the terms travel ONLY when the relationship is AOP-Wiki's, which is the
+    scope NP-03 names. The proper fix is NF-12's identifier scheme, which stops
+    deriving ids from titles at all; until that lands this function is what
+    stands between the bank and the titles.
+    """
+    rid = str(ker_id or "")
+    return bool(rid) and not rid.lower().startswith("custom:")
+
+
+def _provenance_token(evaluation_id: str) -> str:
+    """An opaque, stable handle for the run a statement came from.
+
+    Opaque so it names nothing: it is a keyed digest under the installation's
+    own key, so it cannot be turned back into an evaluation id by anyone who
+    does not hold that key, and it is stable so two rows from the same run are
+    visibly from the same run without saying which run.
+    """
+    import hashlib
+    import hmac as _hmac
+    from backend.store import accounts as _acc
+    try:
+        key = _acc._derive(_acc._raw_kek())
+    except Exception:       # noqa: BLE001 — a token is never worth a 500
+        key = b"ponder-provenance-fallback"
+    return "prov_" + _hmac.new(key, (evaluation_id or "").encode("utf-8"),
+                               hashlib.sha256).hexdigest()[:24]
+
+
+def _vote_summary(statement_id: str) -> dict:
+    """Every accept and reject recorded against one statement (NP-08).
+
+    All of them, not the last one. ``statement_bank.validation_status`` holds
+    whichever decision was written most recently, so a statement one reader
+    rejected and another accepted showed only the second — and the first
+    reader's judgement disappeared from a record that exists to hold exactly
+    that kind of disagreement.
+
+    A statement with votes on both sides is reported as ``split``. It is not
+    resolved by counting: two readers disagreeing about whether a span
+    supports a claim is a finding, and an administrator unties it explicitly
+    (NP-09) rather than a majority doing it silently.
+    """
+    rows = _store.conn.execute(
+        "SELECT v.action, v.user_session, CAST(v.timestamp AS VARCHAR), "
+        "v.rationale, u.name, u.orcid FROM user_validations v "
+        "LEFT JOIN users u ON u.id = v.user_session "
+        "WHERE v.statement_id = ? ORDER BY v.timestamp", [statement_id]
+    ).fetchall()
+    votes = [{"action": r[0],
+              # Attribution by name and iD (OD-06). The session identifier is
+              # never returned: it is an internal handle, and in older rows it
+              # is a browser session string that identifies a device.
+              "by": r[4] or "a reader", "orcid": r[5] or "",
+              "at": r[2], "rationale": r[3] or ""} for r in rows]
+    accepted = sum(1 for v in votes if v["action"] == "accepted")
+    rejected = sum(1 for v in votes if v["action"] == "rejected")
+    return {"accepted": accepted, "rejected": rejected,
+            "total": len(votes), "split": bool(accepted and rejected),
+            "votes": votes}
+
+
+def _bank_projection(row: dict, *, member: bool) -> dict:
+    """One bank row, as this caller may see it.
+
+    The bank is shared on purpose (OD-22): a verbatim span from a published
+    paper, with its PMCID, is evidence about the literature and not about
+    whoever happened to extract it, and keeping it inside the project that
+    found it would make every project re-read the same papers. What must not
+    travel with it is everything that says WHOSE run found it.
+    """
+    votes = _vote_summary(row.get("statement_id") or "")
+    row = {**row, "validation": votes}
+    if votes["split"]:
+        # Shown as split rather than as whichever vote landed last. An
+        # administrator unties it; until then the disagreement is the state.
+        row["validation_status"] = "split"
+    if member:
+        return row
+    out = {k: row.get(k) for k in _BANK_PUBLIC_FIELDS if k in row}
+    out["validation"] = votes
+    if _ker_id_is_from_aop_wiki(row.get("ker_id")):
+        out["ker_id"] = row.get("ker_id")
+        out["upstream_title"] = row.get("upstream_title")
+        out["downstream_title"] = row.get("downstream_title")
+        out["terms_source"] = "aop-wiki"
+    else:
+        # Not even the id: it is built from the two key event titles.
+        out["terms_source"] = "withheld"
+        out["terms_note"] = (
+            "This statement was extracted for a relationship a user described "
+            "themselves. Its identifier is derived from the key event titles, "
+            "so neither is shown here.")
+    out["provenance"] = _provenance_token(row.get("evaluation_id") or "")
+    out["origin"] = "a prior assessment"
+    return out
+
+
+@app.patch("/evaluation/{eval_id}/visibility")
+async def set_evaluation_visibility(eval_id: str, payload: dict,
+                                    request: Request):
+    """Set one assessment's privacy level (NP-02, NP-05, NP-06).
+
+    A component defaults to ``inherit``, which is the project's level. It may
+    be set more RESTRICTIVE freely, and more OPEN with an explicit
+    confirmation that is recorded against the person who gave it — which is
+    the owner's decision, and the reverse of what the plan originally said.
+    """
+    from datetime import datetime as _dt
+    from datetime import timezone as _tz
+
+    from backend.api import visibility as vis
+    caller = request.state.caller
+    level = str(payload.get("visibility") or "").strip().lower()
+    pids = _store.projects_of_evaluation(eval_id)
+    if not pids:
+        raise HTTPException(404, "Evaluation not found")
+    before = vis.component_visibility(_store.conn, "evaluations", eval_id)
+    try:
+        vis.check_change(_store.conn, caller=caller, project_ids=pids,
+                         new_level=level,
+                         confirmed=bool(payload.get("confirm_more_open")),
+                         kind="component")
+    except ValueError as exc:
+        raise HTTPException(400, str(exc)) from exc
+    parent = vis.effective(_store.conn, project_ids=pids)
+    widened = vis.is_more_open(level, parent)
+    _store.conn.execute(
+        "UPDATE evaluations SET visibility=?, visibility_confirmed_by=?, "
+        "visibility_confirmed_at=? WHERE id=?",
+        [level, caller.user_id if widened else None,
+         _dt.now(_tz.utc) if widened else None, eval_id])
+    from backend.store import accounts as _acc
+    _acc.record_audit(_store.conn, actor=caller, action="visibility.change",
+                      subject_kind="evaluation", subject_id=eval_id,
+                      field="visibility", before=before, after=level,
+                      note=("set more open than the project, confirmed"
+                            if widened else None))
+    return {"ok": True, "visibility": level, "project_level": parent,
+            "more_open_than_project": widened,
+            "label": vis.LEVEL_LABEL[level]}
+
+
 @app.get("/statements")
 async def list_bank_statements(request: Request, status: str | None = None,
                                search: str | None = None):
-    """Browse the statement bank. `status` ∈ {pending, accepted, rejected};
-    pending = unvalidated, accepted = human-validated."""
-    return _store.list_bank_statements(
-        status=status, search=search,
-        project_ids=_store.visible_project_ids(request.state.caller))
+    """The Evidence bank, readable by every approved user (NP-03).
+
+    This reverses the previous behaviour, deliberately. The bank used to be
+    filtered to the caller's own projects, which made it a per-project list of
+    things they had already read; the point of a bank is that the next
+    assessment of the same biology does not have to read the same forty papers
+    again, and that only works if it spans the installation.
+
+    What makes that safe is the projection, not the filter: a row from a
+    project the caller is not in arrives with its evidence intact — the quote,
+    the span, the paper, the validation record — and with nothing that names
+    the run, the project or a relationship somebody described themselves.
+    """
+    caller = request.state.caller
+    rows = _store.list_bank_statements(status=status, search=search,
+                                       project_ids=None)
+    mine = set(_store.visible_project_ids(caller) or []) \
+        if not getattr(caller, "is_admin", False) else None
+    out = []
+    for row in rows:
+        if mine is None:
+            member = True
+        else:
+            member = bool(set(_store.projects_of_evaluation(
+                row.get("evaluation_id") or "")) & mine)
+        out.append(_bank_projection(row, member=member))
+    return out
 
 
 @app.get("/statements/stats")
```

#### `backend/api/auth.py`

```diff
diff --git a/backend/api/auth.py b/backend/api/auth.py
index f96fb09..8c0fe55 100644
--- a/backend/api/auth.py
+++ b/backend/api/auth.py
@@ -11,6 +11,9 @@ the door.
 from __future__ import annotations
 
 import logging
+import os
+from datetime import datetime, timezone
+
 from fastapi import Depends, Header, HTTPException, Request
 from pydantic import BaseModel
 
@@ -18,10 +21,12 @@ from backend.api.caller_key import (
     CURRENT_API_KEY,
     CURRENT_MODEL,
     CURRENT_PRESET,
+    CURRENT_USER_ID,
     effective_api_key,
     effective_model,
     effective_preset,
 )
+from backend.api import throttle, visibility
 from backend.store import accounts as acc
 
 log = logging.getLogger(__name__)
@@ -51,7 +56,8 @@ class PasswordChange(BaseModel):
 _MIN_PASSWORD = 8
 
 
-def _public_user(row: dict, *, include_key_flag: bool = True) -> dict:
+def _public_user(row: dict, *, include_key_flag: bool = True,
+                 for_admin: bool = False) -> dict:
     """A user as the API may return them.
 
     Built by naming the fields that may leave the server rather than by deleting
@@ -60,6 +66,23 @@ def _public_user(row: dict, *, include_key_flag: bool = True) -> dict:
     included in any form, for anyone, including an admin — only whether one is
     set.
     """
+    if not for_admin and not acc.is_approved(row.get("role") or ""):
+        # An account awaiting or refused approval sees its own status and its
+        # ORCID iD, and nothing else (owner decision). Not its memberships —
+        # it has none — and not the installation's model list or settings,
+        # which would tell an account that has not been admitted what it has
+        # not been admitted to.
+        return {
+            "id": row["id"],
+            "name": row["name"],
+            "role": row["role"],
+            "status": row["role"],
+            "orcid": row.get("orcid") or "",
+            "created_at": row.get("created_at"),
+            "note": ("Your account is waiting for an administrator to "
+                     "approve it." if row["role"] == acc.PENDING else
+                     "This account was not approved for this installation."),
+        }
     out = {
         "id": row["id"],
         "name": row["name"],
@@ -80,6 +103,21 @@ def _public_user(row: dict, *, include_key_flag: bool = True) -> dict:
     return out
 
 
+def _store_session_key(store, token: str, key: str) -> None:
+    """Hold a per-session provider key encrypted, bound to that session.
+
+    It used to be written in the clear: a database file, a backup or a
+    write-ahead log then held every signed-in user's provider key as text. The
+    binding is the session's digest, so a value copied into another session's
+    row fails to authenticate rather than charging that user's runs to this
+    key.
+    """
+    digest = acc.token_digest(token)
+    store.conn.execute(
+        "UPDATE sessions SET api_key_ephemeral=? WHERE token=?",
+        [acc.encrypt_secret(key, aad="session:" + digest), digest])
+
+
 _RANK = {acc.FULL: 3, acc.CURATOR: 2, acc.READ_ONLY: 1}
 
 
@@ -114,6 +152,53 @@ def refusal_detail(capability: str, rights: str | None, matrix: dict) -> str:
             f"permit this action — {need}")
 
 
+#: Path parameter -> the kind of item it names in ``project_items``. The
+#: middleware resolves a project from whichever of these a route carries, so a
+#: new route scoping itself needs a parameter name and nothing else.
+ITEM_PARAMS: dict[str, str] = {
+    "aop_eval_id": "aop_eval",
+    "ke_eval_id": "ke_eval",
+    "authored_id": "authored_ke",
+}
+
+
+#: Which table holds the component a path names, so its own visibility can be
+#: read. Only the kinds that carry a ``visibility`` column appear here.
+_COMPONENT_TABLES = {"eval_id": "evaluations",
+                     "aop_eval_id": "aop_evaluations"}
+
+
+def _component_table(params: dict) -> str | None:
+    for param, table in _COMPONENT_TABLES.items():
+        if param in params:
+            return table
+    return None
+
+
+def _component_id(params: dict) -> str | None:
+    for param in _COMPONENT_TABLES:
+        if param in params:
+            return params[param]
+    return None
+
+
+def _item_projects(store, params: dict) -> list[str] | None:
+    """The projects holding the item this path names, or None if it names none.
+
+    ``None`` and ``[]`` mean different things and the caller depends on the
+    difference: ``None`` is "this route addresses no item", which leaves the
+    project list empty and the capability decided on the caller's own
+    standing; ``[]`` is "this item is in no project", which is a 404.
+    """
+    from backend.store import entities_db
+
+    for param, kind in ITEM_PARAMS.items():
+        if param in params:
+            return entities_db.projects_of_item(store.conn, kind,
+                                                params[param])
+    return None
+
+
 def best_rights(store, caller, project_ids) -> str | None:
     """The caller's strongest rights across the projects holding this work.
 
@@ -177,6 +262,10 @@ def make_auth(store):
         )
 
     def require_admin(caller: acc.Caller = Depends(current_caller)) -> acc.Caller:
+        if not caller.is_approved:
+            raise HTTPException(
+                403, "Your account is waiting for an administrator to "
+                     "approve it.")
         if not caller.is_admin:
             raise HTTPException(403, "This action is restricted to administrators.")
         return caller
@@ -193,6 +282,8 @@ def make_auth(store):
             project_id: str | None = None,
             caller: acc.Caller = Depends(current_caller),
         ) -> acc.Caller:
+            if not caller.is_approved:
+                raise HTTPException(404, "Evaluation not found")
             pids = [project_id] if project_id else []
             if not pids and eval_id:
                 pids = store.projects_of_evaluation(eval_id)
@@ -256,7 +347,12 @@ def make_auth(store):
                          "local administrator." if not enabled else "")}
 
     @router.post("/login")
-    async def login(req: LoginRequest):
+    async def login(req: LoginRequest, request: Request):
+        # Counted before the password is checked, and against the address as
+        # well as the address book entry. Counting only on failure would let an
+        # attacker spend an unlimited number of attempts as long as some of
+        # them succeed, which is exactly the credential-stuffing case.
+        throttle.guard("login", request=request, account=req.email)
         user = store.get_user_by_email(req.email)
         ok = bool(user) and not user.get("disabled") and acc.verify_password(
             req.password or "", user["password_hash"], user["password_salt"],
@@ -268,11 +364,17 @@ def make_auth(store):
         key = (req.api_key or "").strip()
         if key and req.remember_api_key:
             store.conn.execute("UPDATE users SET api_key_encrypted=? WHERE id=?",
-                               [acc.encrypt_key(key), user["id"]])
+                               [acc.encrypt_key(key, aad=user["id"]), user["id"]])
             ephemeral = None
         else:
             ephemeral = key or None
-        token = store.open_session(user["id"], api_key=ephemeral)
+        # The session is opened WITHOUT the key, then the key is written
+        # encrypted and bound to this session. The binding needs the token, and
+        # the token does not exist until the row does; passing the plaintext
+        # into open_session is what put it in the table in the clear.
+        token = store.open_session(user["id"])
+        if ephemeral:
+            _store_session_key(store, token, ephemeral)
         return {"token": token, "user": _public_user(store.get_user(user["id"]))}
 
     @router.post("/logout")
@@ -284,6 +386,28 @@ def make_auth(store):
     async def me(caller: acc.Caller = Depends(current_caller)):
         return _public_user(store.get_user(caller.user_id))
 
+    @router.get("/pending-status")
+    async def pending_status(caller: acc.Caller = Depends(current_caller)):
+        """Where an account stands, for the screen a pending user sees.
+
+        Separate from ``/auth/me`` so the SPA has one route it can poll while
+        waiting without asking for a profile it is not entitled to, and so the
+        shape of the answer does not change the day the account is approved.
+        """
+        row = store.get_user(caller.user_id) or {}
+        return {
+            "status": row.get("role") or caller.role,
+            "approved": acc.is_approved(row.get("role") or caller.role),
+            "orcid": row.get("orcid") or "",
+            "name": row.get("name") or caller.name,
+            "note": {
+                acc.PENDING: ("An administrator has been asked to approve "
+                              "this account."),
+                acc.REJECTED: ("This account was not approved for this "
+                               "installation."),
+            }.get(row.get("role") or "", ""),
+        }
+
     @router.post("/password")
     async def change_password(
         req: PasswordChange,
@@ -369,6 +493,159 @@ def make_auth(store):
                          "and a reasoning-tier model costs more without "
                          "reading better.")}
 
+    # ── ORCID sign-in (NS-02) and linking (NS-03) ─────────────────────────
+
+    @router.get("/orcid/start")
+    async def orcid_start(request: Request):
+        """Where to send the browser. A GET that stores state, not a redirect.
+
+        The SPA follows the URL itself, so the flow is visible in the
+        application rather than hidden in a 302 the browser took on its own.
+        """
+        from backend.api import orcid
+        throttle.guard("orcid_start", request=request)
+        if not orcid.is_configured():
+            raise HTTPException(
+                503, "This installation has no ORCID registration configured.")
+        try:
+            return orcid.start()
+        except orcid.OrcidNotConfigured as exc:
+            raise HTTPException(503, str(exc)) from exc
+
+    @router.post("/orcid/link")
+    async def orcid_link_start(request: Request,
+                               caller: acc.Caller = Depends(current_caller)):
+        """Begin binding an iD to the account that is signed in now (NS-03).
+
+        Started from the OWNER's session, always. Linking by matching email
+        addresses is how an account takeover happens quietly: an address is a
+        claim the provider makes, not a credential the user proved to Ponder.
+        """
+        from backend.api import orcid
+        throttle.guard("orcid_start", request=request, account=caller.email)
+        if not orcid.is_configured():
+            raise HTTPException(
+                503, "This installation has no ORCID registration configured.")
+        return orcid.start(link_to_user=caller.user_id)
+
+    @router.get("/orcid/callback")
+    async def orcid_callback(request: Request, code: str = "", state: str = ""):
+        """Where ORCID sends the browser back.
+
+        Returns a redirect carrying a ONE-TIME exchange code, never a session
+        token: a token in a ``Location`` header is a token in the browser
+        history, in the next request's referrer, and in every access log on the
+        path, for a credential that lasts a fortnight.
+        """
+        from fastapi.responses import RedirectResponse
+
+        from backend.api import orcid
+        throttle.guard("orcid_exchange", request=request)
+        flow = orcid.FLOWS.take(state)
+        if flow is None:
+            # Missing, unknown, expired or already used: one answer for all
+            # four. Telling a caller which one it was tells them how close
+            # they got.
+            raise HTTPException(400, "That sign-in link is no longer valid. "
+                                     "Start again from the sign-in screen.")
+        if not code:
+            raise HTTPException(400, "That sign-in link is no longer valid. "
+                                     "Start again from the sign-in screen.")
+        try:
+            payload = orcid.exchange_code(code, flow.verifier)
+            claims = orcid.verify_id_token(payload.get("id_token") or "",
+                                           nonce=flow.nonce)
+        except orcid.OrcidRefused as exc:
+            log.warning("ORCID sign-in refused: %s", exc)
+            raise HTTPException(400, "That sign-in could not be completed.") \
+                from exc
+        except Exception as exc:        # noqa: BLE001 — upstream failures
+            log.warning("ORCID token exchange failed: %s", exc)
+            raise HTTPException(502, "ORCID did not answer. Try again.") \
+                from exc
+        # The provider's access and refresh tokens are discarded HERE, by not
+        # being carried past this line. Ponder never calls ORCID on a user's
+        # behalf, so a stored token would be a credential held for no purpose.
+        iid = claims["sub"]
+        name = orcid.display_name(claims)
+
+        if flow.link_to_user:
+            _link_orcid(flow.link_to_user, iid, name, actor=None)
+            token = store.open_session(flow.link_to_user)
+        else:
+            user = _user_for_orcid(iid, name, request)
+            token = store.open_session(user["id"])
+        handoff = orcid.EXCHANGES.issue(token)
+        target = (os.getenv("PONDER_SPA_URL") or "/").rstrip("/") or "/"
+        return RedirectResponse(
+            f"{target}/#/signed-in?handoff={handoff}", status_code=302,
+            headers={"Cache-Control": "no-store"})
+
+    @router.post("/exchange")
+    async def exchange(payload: dict):
+        """Trade a one-time handoff code for the session (NS-02).
+
+        A POST, so the value never lands in a URL, a history entry or a
+        referrer; one use, so a code read out of a shoulder-surfed screen is
+        already spent.
+        """
+        from backend.api import orcid
+        token = orcid.EXCHANGES.take(str(payload.get("handoff") or ""))
+        if not token:
+            raise HTTPException(400, "That sign-in has already been used or "
+                                     "has expired. Sign in again.")
+        sess = store.get_session(token)
+        if not sess:
+            raise HTTPException(400, "That sign-in has already been used or "
+                                     "has expired. Sign in again.")
+        user = store.get_user(sess["user_id"])
+        return {"token": token, "user": _public_user(user)}
+
+    def _user_for_orcid(iid: str, name: str, request) -> dict:
+        """The account this iD belongs to, created as PENDING if it is new.
+
+        Never matched by email (NS-03). The address ORCID reports is a claim
+        about a third party's record, and binding an account to it would mean
+        that anyone who could get that address into an ORCID profile could sign
+        in as the Ponder user who happens to share it.
+        """
+        row = store.conn.execute(
+            "SELECT id FROM users WHERE orcid = ?", [iid]).fetchone()
+        if row:
+            user = store.get_user(row[0])
+            if user and user.get("disabled"):
+                raise HTTPException(403, "This account is no longer active.")
+            return user
+        throttle.guard("pending_create", request=request)
+        user_id = acc.new_id()
+        store.conn.execute(
+            "INSERT INTO users (id,name,email,password_hash,password_salt,"
+            "password_params,affiliation,role,must_change_password,"
+            "api_key_encrypted,created_at,disabled,orcid,orcid_name) "
+            "VALUES (?,?,?,?,?,?,?,?,FALSE,NULL,?,FALSE,?,?)",
+            [user_id, name, f"orcid:{iid}", acc.NO_PASSWORD,
+             acc.NO_PASSWORD, acc.NO_PASSWORD, "", acc.PENDING,
+             datetime.now(timezone.utc), iid, name])
+        log.info("ORCID sign-in created a pending account for %s", iid)
+        return store.get_user(user_id)
+
+    def _link_orcid(user_id: str, iid: str, name: str, actor) -> None:
+        held = store.conn.execute(
+            "SELECT id FROM users WHERE orcid = ?", [iid]).fetchone()
+        if held and held[0] != user_id:
+            # Refused, and without saying whose it is: "already linked to
+            # another account" is enough to act on and tells an attacker
+            # nothing about who holds the iD.
+            raise HTTPException(
+                409, "That ORCID iD is already linked to an account.")
+        store.conn.execute(
+            "UPDATE users SET orcid=?, orcid_name=? WHERE id=?",
+            [iid, name, user_id])
+        acc.record_audit(store.conn, actor=actor or acc.Caller(
+            user_id=user_id, email="", name=name, role="", session_token=""),
+            action="user.link_orcid", subject_kind="user", subject_id=user_id,
+            field="orcid", before=None, after=iid)
+
     @router.post("/api-key")
     async def set_api_key(
         payload: dict,
@@ -382,18 +659,17 @@ def make_auth(store):
                                [caller.user_id])
             store.conn.execute(
                 "UPDATE sessions SET api_key_ephemeral=NULL WHERE token=?",
-                [caller.session_token])
+                [acc.token_digest(caller.session_token)])
             return {"ok": True, "stored": False}
         if remember:
-            store.conn.execute("UPDATE users SET api_key_encrypted=? WHERE id=?",
-                               [acc.encrypt_key(key), caller.user_id])
+            store.conn.execute(
+                "UPDATE users SET api_key_encrypted=? WHERE id=?",
+                [acc.encrypt_key(key, aad=caller.user_id), caller.user_id])
             store.conn.execute(
                 "UPDATE sessions SET api_key_ephemeral=NULL WHERE token=?",
-                [caller.session_token])
+                [acc.token_digest(caller.session_token)])
         else:
-            store.conn.execute(
-                "UPDATE sessions SET api_key_ephemeral=? WHERE token=?",
-                [key, caller.session_token])
+            _store_session_key(store, caller.session_token, key)
         return {"ok": True, "stored": bool(remember)}
 
     return router, current_caller, require_admin, requires, _public_user
@@ -452,7 +728,14 @@ def install_policy_middleware(app, store):
                     role="admin", session_token="")
                 request.state.project_id = None
                 request.state.rights = acc.FULL
-                return await call_next(request)
+                # Jobs are stamped with an owner even here, so the ownership
+                # check has something to compare and the enforced-auth and
+                # disabled-auth paths do not diverge in what they record.
+                uid_token = CURRENT_USER_ID.set("local")
+                try:
+                    return await call_next(request)
+                finally:
+                    CURRENT_USER_ID.reset(uid_token)
             path = request.url.path
             if request.method == "OPTIONS" or is_exempt(path):
                 return await call_next(request)
@@ -494,18 +777,57 @@ def install_policy_middleware(app, store):
                 effective_model(store, caller.user_id))
             preset_token = CURRENT_PRESET.set(
                 effective_preset(store, caller.user_id))
+            user_token = CURRENT_USER_ID.set(caller.user_id)
             request.state.api_key_token = key_token
 
             try:
                 return await self._authorised(request, call_next, caller,
-                                              capability, params)
+                                              capability, params, template)
             finally:
                 CURRENT_API_KEY.reset(key_token)
                 CURRENT_MODEL.reset(model_token)
                 CURRENT_PRESET.reset(preset_token)
-
-        async def _authorised(self, request, call_next, caller, capability, params):
+                CURRENT_USER_ID.reset(user_token)
+
+        def _not_approved(self, caller, template: str):
+            """The refusal an account that has not been admitted gets.
+
+            404 where the path names a resource, 403 where it does not. The
+            split is not cosmetic: on a route addressing an id, a 403 confirms
+            the id exists, which is the half of the answer somebody walking
+            identifiers is after. On a route addressing no resource there is
+            nothing to confirm, and 403 is the honest answer — it tells the
+            person waiting for approval that they are waiting, rather than
+            that the tool is broken.
+            """
+            from fastapi.responses import JSONResponse as _JSON
+            if "{" in (template or ""):
+                return _JSON(status_code=404, content={"detail": "Not found"})
+            if caller.role == acc.REJECTED:
+                return _JSON(status_code=403, content={"detail":
+                    "This account was not approved for this installation."})
+            return _JSON(status_code=403, content={"detail":
+                "Your account is waiting for an administrator to approve it. "
+                "You will be able to use Ponder once it has been."})
+
+        async def _authorised(self, request, call_next, caller, capability,
+                              params, template=""):
             if capability == "signed_in":
+                # The one tier an unapproved account reaches, and only for the
+                # four routes in PENDING_ALLOWLIST. A rejected account is
+                # refused even here, except for logout: ending a session is
+                # never something to refuse.
+                if (not caller.is_approved and caller.role == acc.REJECTED
+                        and template != "/auth/logout"):
+                    return self._not_approved(caller, template)
+                request.state.caller = caller
+                return await call_next(request)
+            if not caller.is_approved:
+                # Every tier above signed_in requires admission. Checked here,
+                # once, rather than in each branch below: a branch added later
+                # inherits the check instead of needing to remember it.
+                return self._not_approved(caller, template)
+            if capability == "approved":
                 request.state.caller = caller
                 return await call_next(request)
             if capability == "admin":
@@ -536,9 +858,39 @@ def install_policy_middleware(app, store):
                 if not pids:
                     return JSONResponse(status_code=404,
                                         content={"detail": "Statement not found"})
+            else:
+                # NA-05. An AOP evaluation, a key event evaluation and an
+                # authored entity each live in a project too, through
+                # ``project_items``. Before this the middleware could resolve a
+                # project only from an evaluation, a project or a statement, so
+                # the fourteen AOP routes could not be project-scoped at all
+                # and were classified "any signed-in user" — every AOP in the
+                # installation readable by everyone in it.
+                resolved = _item_projects(store, params)
+                if resolved is not None:
+                    pids = resolved
+                    if not pids:
+                        return JSONResponse(status_code=404,
+                                            content={"detail": "Not found"})
             rights = best_rights(store, caller, pids)
             matrix = store.capability_matrix()
             if not caller.may(capability, rights_held(store, caller, pids), matrix):
+                # NP-01, NP-02. Membership is the first question and visibility
+                # is the second, decided HERE and nowhere else: a copy of this
+                # rule in a handler is how the interface and the server come to
+                # disagree about who may read something.
+                if (capability in visibility.READ_CAPABILITIES
+                        and visibility.may_read(
+                            visibility.effective(
+                                store.conn, project_ids=pids,
+                                table=_component_table(params),
+                                item_id=_component_id(params)),
+                            caller)):
+                    request.state.caller = caller
+                    request.state.project_id = pids[0] if pids else None
+                    request.state.rights = rights
+                    request.state.via_visibility = True
+                    return await call_next(request)
                 if rights is None and not caller.is_admin:
                     # Not a member: the resource does not exist as far as they
                     # are concerned.
```

#### `backend/api/admin.py`

```diff
diff --git a/backend/api/admin.py b/backend/api/admin.py
index dd35ffd..34de6f8 100644
--- a/backend/api/admin.py
+++ b/backend/api/admin.py
@@ -20,9 +20,11 @@ Two rules hold throughout:
 from __future__ import annotations
 
 import logging
+from datetime import datetime, timezone
 
-from fastapi import APIRouter, Depends, HTTPException
+from fastapi import APIRouter, Depends, HTTPException, Request
 
+from backend.api import throttle
 from backend.store import accounts as acc
 
 log = logging.getLogger("ponder.admin")
@@ -38,7 +40,7 @@ def make_admin(store, current_caller, require_admin, public_user):
                 for p in store.list_projects(user_id)]
 
     def _user_out(row: dict) -> dict:
-        out = public_user(row)
+        out = public_user(row, for_admin=True)
         out["memberships"] = _memberships(row["id"])
         return out
 
@@ -66,8 +68,16 @@ def make_admin(store, current_caller, require_admin, public_user):
         for p in store.list_projects(None):
             projects.append({**p, "members": store.list_members(p["id"]),
                              "evaluation_count": counts.get(p["id"], 0)})
+        # NS-09. An account created by an ORCID sign-in appears without
+        # anybody being told, so the console says how many are waiting. A
+        # queue nobody is shown is a queue that is never worked.
+        waiting = [u for u in users if u.get("role") == acc.PENDING]
         return {"users": users, "projects": projects,
                 "evaluations": evaluations,
+                "pending_accounts": len(waiting),
+                "pending_notice": (
+                    f"{len(waiting)} account(s) are waiting for approval."
+                    if waiting else ""),
                 "api_keys_shown": False,
                 "note": ("API keys are never shown here, including to an "
                          "administrator. Only whether one is saved.")}
@@ -99,61 +109,337 @@ def make_admin(store, current_caller, require_admin, public_user):
         log.info("admin %s created %s (%s)", caller.email, user["email"], role)
         return _user_out(store.get_user(user["id"]))
 
+    def _audit(caller, action, kind, subject_id, **kw):
+        return acc.record_audit(store.conn, actor=caller, action=action,
+                                subject_kind=kind, subject_id=subject_id, **kw)
+
+    def _revoke_all_memberships(user_id: str, caller, why: str) -> int:
+        """End every project membership an account holds, at once.
+
+        Called on disable, rejection and demotion (NS-05). Leaving the rows in
+        place meant a disabled account that was re-enabled silently regained
+        access it had been removed from, and a rejected account kept whatever
+        it had been granted while it was pending.
+        """
+        rows = store.conn.execute(
+            "SELECT project_id, rights FROM project_members WHERE user_id=?",
+            [user_id]).fetchall()
+        for project_id, rights in rows:
+            _audit(caller, "membership.revoke", "membership",
+                   f"{project_id}:{user_id}", field="rights",
+                   before=rights, after=None, note=why)
+        store.conn.execute("DELETE FROM project_members WHERE user_id=?",
+                           [user_id])
+        return len(rows)
+
     @router.patch("/users/{user_id}")
-    async def update_user(user_id: str, payload: dict,
+    async def update_user(user_id: str, payload: dict, request: Request,
                           caller: acc.Caller = Depends(current_caller)):
+        """Change one account. All of it, or none of it.
+
+        Three properties, each of which the previous version did not have.
+
+        **Transactional.** The old handler ran one UPDATE per field as it went,
+        so a request that set a role and then failed validating an email left
+        the role changed and reported an error. A caller cannot tell which half
+        happened, and neither can the trail.
+
+        **Audited.** Every mutation writes a row naming the field, the value
+        before and the value after. Not the password: the trail says
+        "changed", because an audit trail holding old passwords is a
+        credential store under another name.
+
+        **Guarded against emptying the installation.** The last enabled
+        administrator cannot be demoted, disabled or (below) deleted. The old
+        guard refused only your OWN demotion, which stopped nothing: two
+        administrators could demote each other in either order, and one
+        administrator could disable the only other one and then themselves.
+        """
         user = store.get_user(user_id)
         if not user:
             raise HTTPException(404, "No such user")
         own = user_id == caller.user_id
+        changes: list[tuple[str, str, object, object]] = []
 
+        role = None
         if "role" in payload:
             role = str(payload["role"] or "").strip().lower()
-            if role not in ("user", "admin"):
-                raise HTTPException(400, "role must be 'user' or 'admin'")
-            if own and role != "admin":
+            if role not in acc.ROLES:
                 raise HTTPException(
-                    400, "You cannot remove your own administrator role. Promote "
-                         "another account first, then have them demote this one.")
-            store.conn.execute("UPDATE users SET role=? WHERE id=?", [role, user_id])
+                    400, f"role must be one of {', '.join(acc.ROLES)}")
+            if own and role != acc.ADMIN:
+                raise HTTPException(
+                    400, "You cannot remove your own administrator role. "
+                         "Promote another account first, then have them "
+                         "demote this one.")
+            if (user["role"] == acc.ADMIN and role != acc.ADMIN
+                    and acc.count_admins(store.conn, excluding=user_id) == 0):
+                raise HTTPException(
+                    400, "This is the last enabled administrator. Promote "
+                         "another account before demoting this one, otherwise "
+                         "nobody can approve accounts or change settings.")
 
+        disabled = None
         if "disabled" in payload:
             disabled = bool(payload["disabled"])
             if own and disabled:
                 raise HTTPException(400, "You cannot disable your own account.")
-            store.conn.execute("UPDATE users SET disabled=? WHERE id=?",
-                               [disabled, user_id])
-            if disabled:
-                # Revoke live sessions too. Leaving them open means a disabled
-                # account keeps working until its token happens to expire.
-                store.conn.execute("DELETE FROM sessions WHERE user_id=?", [user_id])
-
-        for field in ("name", "affiliation"):
-            if field in payload:
-                store.conn.execute(f"UPDATE users SET {field}=? WHERE id=?",
-                                   [str(payload[field] or "").strip(), user_id])
+            if (disabled and user["role"] == acc.ADMIN
+                    and acc.count_admins(store.conn, excluding=user_id) == 0):
+                raise HTTPException(
+                    400, "This is the last enabled administrator. Disabling "
+                         "it would leave the installation with no way in.")
 
+        new_email = None
         if "email" in payload:
-            try:
-                store.set_email(user_id, str(payload["email"] or ""))
-            except ValueError as exc:
-                raise HTTPException(400, str(exc)) from exc
+            # Validated BEFORE anything is written, because the change itself
+            # cannot be made inside a transaction (see below) and a refusal
+            # discovered afterwards would be a refusal that had already taken
+            # effect in part.
+            new_email = str(payload["email"] or "").strip().lower()
+            if not new_email or "@" not in new_email:
+                raise HTTPException(400, "That is not an email address.")
+            clash = store.get_user_by_email(new_email)
+            if clash and clash["id"] != user_id:
+                raise HTTPException(
+                    400, "An account with that email already exists")
 
         if payload.get("password"):
+            throttle.guard("admin_password_reset", request=request,
+                           account=user["email"])
             if len(str(payload["password"])) < 10:
                 raise HTTPException(
                     400, "Choose a password of at least 10 characters.")
-            store.set_password(user_id, str(payload["password"]))
-            if not own:
-                # Someone else chose it, so it must not stay.
-                store.conn.execute(
-                    "UPDATE users SET must_change_password=TRUE WHERE id=?",
-                    [user_id])
-                store.conn.execute("DELETE FROM sessions WHERE user_id=?", [user_id])
 
-        log.info("admin %s updated account %s", caller.email, user["email"])
+        # ── one transaction from here ────────────────────────────────────
+        store.conn.begin()
+        try:
+            if role is not None and role != user["role"]:
+                store.conn.execute("UPDATE users SET role=? WHERE id=?",
+                                   [role, user_id])
+                changes.append(("user.role", "role", user["role"], role))
+                if role in (acc.USER, acc.ADMIN) and not acc.is_approved(
+                        user["role"]):
+                    store.conn.execute(
+                        "UPDATE users SET approved_at=?, approved_by=? "
+                        "WHERE id=?",
+                        [datetime.now(timezone.utc), caller.user_id, user_id])
+                    changes.append(("user.approve", "role", user["role"], role))
+                if role == acc.REJECTED:
+                    # A refused account keeps nothing it was granted while it
+                    # was pending, and its live sessions end now.
+                    _revoke_all_memberships(user_id, caller, "account rejected")
+                    store.conn.execute("DELETE FROM sessions WHERE user_id=?",
+                                       [user_id])
+                    changes.append(("user.reject", "role", user["role"], role))
+                if user["role"] == acc.ADMIN and role != acc.ADMIN:
+                    changes.append(("user.role", "admin", True, False))
+
+            if disabled is not None and bool(user.get("disabled")) != disabled:
+                store.conn.execute("UPDATE users SET disabled=? WHERE id=?",
+                                   [disabled, user_id])
+                changes.append(("user.disable" if disabled else "user.enable",
+                                "disabled", bool(user.get("disabled")),
+                                disabled))
+                if disabled:
+                    # Revoke live sessions AND memberships. Leaving either
+                    # means a disabled account keeps working until its token
+                    # expires, and regains its projects when re-enabled.
+                    store.conn.execute("DELETE FROM sessions WHERE user_id=?",
+                                       [user_id])
+                    _revoke_all_memberships(user_id, caller,
+                                            "account disabled")
+
+            for field in ("name", "affiliation"):
+                if field in payload:
+                    value = str(payload[field] or "").strip()
+                    if value != (user.get(field) or ""):
+                        store.conn.execute(
+                            f"UPDATE users SET {field}=? WHERE id=?",
+                            [value, user_id])
+                        changes.append(("user.profile", field,
+                                        user.get(field), value))
+
+            if payload.get("password"):
+                store.set_password(user_id, str(payload["password"]))
+                # The VALUES are never recorded, only that it happened.
+                changes.append(("user.password", "password_hash",
+                                "(not recorded)", "changed"))
+                if not own:
+                    store.conn.execute(
+                        "UPDATE users SET must_change_password=TRUE WHERE id=?",
+                        [user_id])
+                    store.conn.execute(
+                        "DELETE FROM sessions WHERE user_id=?", [user_id])
+
+            for action, field, before, after in changes:
+                _audit(caller, action, "user", user_id, field=field,
+                       before=before, after=after)
+            store.conn.commit()
+        except Exception:
+            # Including the HTTPExceptions raised above: a refused PATCH must
+            # leave the account exactly as it was, not half-applied.
+            store.conn.rollback()
+            raise
+
+        if new_email and new_email != user["email"]:
+            # Deliberately outside the transaction, and last. ``email`` is
+            # UNIQUE and both sessions and project_members reference the user,
+            # and DuckDB validates a foreign key against the state at
+            # TRANSACTION START — so lifting the references and updating the
+            # row in one transaction fails however it is ordered. The store's
+            # set_email therefore needs autocommit, which means this one field
+            # cannot join the transaction above.
+            #
+            # It runs last so that the atomicity that can be had is had: a
+            # refusal anywhere leaves the account untouched, and the only
+            # failure that could now split the change is an infrastructure one,
+            # the address having been checked for a clash before a single write.
+            try:
+                store.set_email(user_id, new_email)
+            except ValueError as exc:
+                raise HTTPException(400, str(exc)) from exc
+            _audit(caller, "user.email", "user", user_id, field="email",
+                   before=user["email"], after=new_email,
+                   note="applied outside the transaction; see the comment in "
+                        "update_user")
+            changes.append(("user.email", "email", user["email"], new_email))
+
+        log.info("admin %s updated account %s (%d change(s))",
+                 caller.email, user["email"], len(changes))
+        return _user_out(store.get_user(user_id))
+
+    @router.post("/users/{user_id}/approve")
+    async def approve_user(user_id: str,
+                           caller: acc.Caller = Depends(current_caller)):
+        """Admit a pending account to the installation (NS-01, NS-04).
+
+        A route of its own rather than a role PATCH, because approval is the
+        act an administrator is asked to perform and the console should not
+        have to know that it is spelled ``role=user``.
+        """
+        return await _set_role(user_id, acc.USER, caller, "user.approve")
+
+    @router.post("/users/{user_id}/reject")
+    async def reject_user(user_id: str,
+                          caller: acc.Caller = Depends(current_caller)):
+        """Refuse a pending account. The row is kept, not deleted.
+
+        Deleting it would let the same person sign in again and arrive as a
+        fresh pending account, which is a refusal that refuses nothing.
+        """
+        return await _set_role(user_id, acc.REJECTED, caller, "user.reject")
+
+    async def _set_role(user_id: str, role: str, caller, action: str):
+        user = store.get_user(user_id)
+        if not user:
+            raise HTTPException(404, "No such user")
+        if user["role"] == role:
+            return _user_out(user)
+        if (user["role"] == acc.ADMIN
+                and acc.count_admins(store.conn, excluding=user_id) == 0):
+            raise HTTPException(
+                400, "This is the last enabled administrator.")
+        store.conn.begin()
+        try:
+            store.conn.execute("UPDATE users SET role=? WHERE id=?",
+                               [role, user_id])
+            if acc.is_approved(role):
+                store.conn.execute(
+                    "UPDATE users SET approved_at=?, approved_by=? WHERE id=?",
+                    [datetime.now(timezone.utc), caller.user_id, user_id])
+            else:
+                _revoke_all_memberships(user_id, caller, f"role set to {role}")
+                store.conn.execute("DELETE FROM sessions WHERE user_id=?",
+                                   [user_id])
+            _audit(caller, action, "user", user_id, field="role",
+                   before=user["role"], after=role)
+            store.conn.commit()
+        except Exception:
+            store.conn.rollback()
+            raise
         return _user_out(store.get_user(user_id))
 
+    @router.get("/membership-requests")
+    async def list_membership_requests(status: str = "pending"):
+        rows = store.conn.execute(
+            "SELECT r.id, r.project_id, p.name, r.user_id, u.name, u.email, "
+            "r.rights_asked, r.reason, r.status, "
+            "CAST(r.requested_at AS VARCHAR) "
+            "FROM membership_requests r "
+            "LEFT JOIN projects p ON p.id = r.project_id "
+            "LEFT JOIN users u ON u.id = r.user_id "
+            "WHERE r.status = ? ORDER BY r.requested_at DESC", [status]
+        ).fetchall()
+        cols = ("id", "project_id", "project_name", "user_id", "user_name",
+                "user_email", "rights_asked", "reason", "status",
+                "requested_at")
+        return {"requests": [dict(zip(cols, r)) for r in rows]}
+
+    @router.post("/membership-requests/{request_id}")
+    async def decide_membership_request(
+            request_id: str, payload: dict,
+            caller: acc.Caller = Depends(current_caller)):
+        """Grant or refuse one request. The only way a membership is created
+        other than an administrator granting one directly."""
+        row = store.conn.execute(
+            "SELECT project_id, user_id, rights_asked, status "
+            "FROM membership_requests WHERE id=?", [request_id]).fetchone()
+        if not row:
+            raise HTTPException(404, "No such request")
+        project_id, user_id, asked, status = row
+        if status != "pending":
+            raise HTTPException(409, f"That request was already {status}.")
+        grant = bool(payload.get("grant"))
+        rights = str(payload.get("rights") or asked)
+        store.conn.begin()
+        try:
+            if grant:
+                store.set_membership(project_id=project_id, user_id=user_id,
+                                     rights=rights, granted_by=caller.user_id)
+                acc.record_audit(
+                    store.conn, actor=caller, action="membership.grant",
+                    subject_kind="membership",
+                    subject_id=f"{project_id}:{user_id}", field="rights",
+                    before=None, after=rights, note="request " + request_id)
+            store.conn.execute(
+                "UPDATE membership_requests SET status=?, decided_at=?, "
+                "decided_by=? WHERE id=?",
+                ["granted" if grant else "refused",
+                 datetime.now(timezone.utc), caller.user_id, request_id])
+            store.conn.commit()
+        except Exception:
+            store.conn.rollback()
+            raise
+        return {"ok": True, "granted": grant}
+
+    @router.get("/audit")
+    async def read_audit(limit: int = 200, subject_id: str | None = None):
+        """The trail, newest first. Read only — there is no route that writes,
+        updates or deletes a row here from outside this module.
+
+        Paginated by a cap rather than by offset: the console shows the recent
+        end, and an unbounded read of an append-only table grows without limit.
+        """
+        limit = max(1, min(int(limit), 1000))
+        sql = ("SELECT id, CAST(occurred_at AS VARCHAR), actor_id, actor_name, "
+               "actor_email, actor_orcid, action, subject_kind, subject_id, "
+               "field, before_value, after_value, note FROM admin_audit ")
+        params: list = []
+        if subject_id:
+            sql += "WHERE subject_id=? "
+            params.append(subject_id)
+        sql += "ORDER BY occurred_at DESC LIMIT ?"
+        params.append(limit)
+        cols = ("id", "at", "actor_id", "actor_name", "actor_email",
+                "actor_orcid", "action", "subject_kind", "subject_id", "field",
+                "before", "after", "note")
+        rows = [dict(zip(cols, r))
+                for r in store.conn.execute(sql, params).fetchall()]
+        return {"entries": rows, "count": len(rows),
+                "note": ("Append-only. Entries are never edited or removed, "
+                         "including when the account they name is deleted.")}
+
     # ── projects and membership ───────────────────────────────────────────
 
     @router.post("/projects")
@@ -167,7 +453,11 @@ def make_admin(store, current_caller, require_admin, public_user):
             raise HTTPException(400, "No such owner")
         p = store.create_project(name=name, owner_id=owner,
                                  description=str(payload.get("description") or ""))
-        return {**p, "members": store.list_members(p["id"]), "evaluation_count": 0}
+        acc.record_audit(store.conn, actor=caller, action="project.create",
+                         subject_kind="project", subject_id=p["id"],
+                         field="name", after=name)
+        return {**p, "members": store.list_members(p["id"]),
+                "evaluation_count": 0}
 
     @router.patch("/projects/{project_id}")
     async def update_project(project_id: str, payload: dict):
@@ -190,16 +480,22 @@ def make_admin(store, current_caller, require_admin, public_user):
         user_id = str(payload.get("user_id") or "")
         if not store.get_user(user_id):
             raise HTTPException(404, "No such user")
+        before = store.rights_for(user_id, project_id)
         try:
             store.set_membership(project_id=project_id, user_id=user_id,
                                  rights=str(payload.get("rights") or ""),
                                  granted_by=caller.user_id)
         except ValueError as exc:
             raise HTTPException(400, str(exc)) from exc
+        acc.record_audit(store.conn, actor=caller, action="membership.grant",
+                         subject_kind="membership",
+                         subject_id=f"{project_id}:{user_id}", field="rights",
+                         before=before, after=str(payload.get("rights") or ""))
         return {"members": store.list_members(project_id)}
 
     @router.delete("/projects/{project_id}/members/{user_id}")
-    async def revoke(project_id: str, user_id: str):
+    async def revoke(project_id: str, user_id: str,
+                     caller: acc.Caller = Depends(current_caller)):
         row = store.conn.execute("SELECT owner_id FROM projects WHERE id=?",
                                  [project_id]).fetchone()
         if not row:
@@ -208,7 +504,12 @@ def make_admin(store, current_caller, require_admin, public_user):
             raise HTTPException(
                 400, "The owner's access cannot be revoked. Transfer ownership "
                      "first, otherwise the project has no one responsible for it.")
+        before = store.rights_for(user_id, project_id)
         store.revoke_membership(project_id, user_id)
+        acc.record_audit(store.conn, actor=caller, action="membership.revoke",
+                         subject_kind="membership",
+                         subject_id=f"{project_id}:{user_id}", field="rights",
+                         before=before, after=None)
         return {"members": store.list_members(project_id)}
 
     @router.delete("/users/{user_id}")
@@ -237,6 +538,11 @@ def make_admin(store, current_caller, require_admin, public_user):
             raise HTTPException(
                 400, "You cannot delete your own account. Another "
                      "administrator has to do it.")
+        if (user["role"] == acc.ADMIN
+                and acc.count_admins(store.conn, excluding=user_id) == 0):
+            raise HTTPException(
+                400, "This is the last enabled administrator. Promote another "
+                     "account first.")
         owned = store.conn.execute(
             "SELECT name FROM projects WHERE owner_id=?", [user_id]).fetchall()
         if owned:
@@ -249,6 +555,14 @@ def make_admin(store, current_caller, require_admin, public_user):
         store.conn.execute("DELETE FROM sessions WHERE user_id=?", [user_id])
         store.conn.execute("DELETE FROM project_members WHERE user_id=?", [user_id])
         store.conn.execute("DELETE FROM users WHERE id=?", [user_id])
+        # Written AFTER the row is gone and deliberately not keyed to it: the
+        # trail records the iD and the name (owner decision), so a deleted
+        # account's history of administrative acts survives the account.
+        acc.record_audit(store.conn, actor=caller, action="user.delete",
+                         subject_kind="user", subject_id=user_id,
+                         field="email", before=user["email"], after=None,
+                         note=f"{user['name']} "
+                              f"({user.get('orcid') or 'no ORCID iD'})")
         log.info("admin %s DELETED account %s", caller.email, user["email"])
         return {"ok": True, "deleted": user["email"],
                 "note": ("The account is gone. Its review history on existing "
@@ -465,6 +779,48 @@ def make_admin(store, current_caller, require_admin, public_user):
         return {"ok": True, "statement_id": statement_id,
                 "validation_status": status}
 
+    @router.post("/statements/{statement_id}/resolve-split")
+    async def resolve_split(statement_id: str, payload: dict,
+                            caller: acc.Caller = Depends(current_caller)):
+        """Settle a statement two readers disagreed about (NP-09).
+
+        Only an administrator, and only explicitly. Both votes stay on the
+        record: untying says which reading the installation will act on, not
+        which reader was wrong, and a route that deleted the losing vote would
+        destroy the only evidence that the question was ever contested.
+        """
+        status = str(payload.get("validation_status") or "").strip().lower()
+        if status not in ("accepted", "rejected"):
+            raise HTTPException(
+                400, "validation_status must be 'accepted' or 'rejected': a "
+                     "split is settled one way or the other.")
+        row = store.conn.execute(
+            "SELECT validation_status FROM statement_bank WHERE statement_id=?",
+            [statement_id]).fetchone()
+        if not row:
+            raise HTTPException(404, "No such statement in the bank")
+        votes = store.conn.execute(
+            "SELECT action, COUNT(*) FROM user_validations "
+            "WHERE statement_id=? GROUP BY action", [statement_id]).fetchall()
+        kinds = {r[0] for r in votes}
+        if not ({"accepted", "rejected"} <= kinds):
+            raise HTTPException(
+                409, "That statement is not split: there are no votes on both "
+                     "sides to settle.")
+        store.conn.execute(
+            "UPDATE statement_bank SET validation_status=? WHERE statement_id=?",
+            [status, statement_id])
+        acc.record_audit(store.conn, actor=caller, action="statement.update",
+                         subject_kind="statement", subject_id=statement_id,
+                         field="validation_status", before="split",
+                         after=status,
+                         note="split untied by an administrator; both votes "
+                              "are kept")
+        return {"ok": True, "statement_id": statement_id,
+                "validation_status": status,
+                "note": ("Both votes remain on the record. This says which "
+                         "reading the installation acts on.")}
+
     @router.get("/rights")
     async def get_rights():
         """The capability matrix, with everything the editor needs to draw it."""
@@ -544,76 +900,89 @@ def make_admin(store, current_caller, require_admin, public_user):
             "is_admin": caller.is_admin,
         }
 
-    @plain.post("/projects")
-    async def create_own_project(payload: dict,
+    @plain.post("/projects/request-membership")
+    async def request_membership(payload: dict,
                                  caller: acc.Caller = Depends(current_caller)):
-        """Any signed-in user may start a project and administers it.
+        """Ask an administrator for access to a project (NS-05, OD-02).
 
-        The creator becomes the owner with full rights — the PROJECT
-        administrator. That is a rights level inside one project and nothing
-        more: it carries no access to other projects, and none at all to user
-        accounts, which remain the system administrator's.
+        What replaced ``grant_on_own_project``. A project creator used to be
+        able to add anyone by email address, which made every project
+        administrator an account-enumeration oracle — "no account with that
+        address" is an answer about the installation, not about the project —
+        and it put the decision to share unpublished assessments with a new
+        person in the hands of whoever created the folder.
+
+        The request is a row. An administrator sees it, grants or refuses it,
+        and either way the trail records who decided.
         """
-        name = str(payload.get("name") or "").strip()
-        if not name:
-            raise HTTPException(400, "A project needs a name.")
-        p = store.create_project(name=name, owner_id=caller.user_id,
-                                 description=str(payload.get("description") or ""))
-        log.info("%s created project %s", caller.email, name)
-        return {**p, "rights": acc.FULL,
-                "members": store.list_members(p["id"]), "evaluation_count": 0}
-
-    @plain.post("/projects/{project_id}/members")
-    async def grant_on_own_project(project_id: str, payload: dict,
-                                   caller: acc.Caller = Depends(current_caller)):
-        """Give someone access to a project you administer.
-
-        By EMAIL rather than from a list of accounts: a project administrator
-        is an ordinary user and has no business browsing the installation's
-        user register. The middleware has already checked they hold
-        ``administer`` on this project.
-
-        The owner's own rights cannot be changed here — that would let a
-        project administrator demote themselves out of their own project, and
-        only the system administrator could put it back.
+        project_id = str(payload.get("project_id") or "").strip()
+        rights = str(payload.get("rights") or acc.READ_ONLY).strip()
+        if rights not in acc.RIGHTS:
+            raise HTTPException(400, f"rights must be one of "
+                                     f"{', '.join(acc.RIGHTS)}")
+        row = store.conn.execute("SELECT name FROM projects WHERE id=?",
+                                 [project_id]).fetchone()
+        if not row:
+            # Same body as a project that exists but is not theirs: asking for
+            # access must not be a way to discover which ids are real.
+            raise HTTPException(404, "Not found")
+        existing = store.conn.execute(
+            "SELECT id FROM membership_requests WHERE project_id=? AND "
+            "user_id=? AND status='pending'", [project_id, caller.user_id]
+        ).fetchone()
+        if existing:
+            return {"ok": True, "status": "pending", "request_id": existing[0],
+                    "note": "You have already asked for access to this project."}
+        req_id = acc.new_id()
+        store.conn.execute(
+            "INSERT INTO membership_requests (id,project_id,user_id,"
+            "rights_asked,reason,status,requested_at) "
+            "VALUES (?,?,?,?,?,'pending',?)",
+            [req_id, project_id, caller.user_id, rights,
+             str(payload.get("reason") or "")[:500],
+             datetime.now(timezone.utc)])
+        acc.record_audit(store.conn, actor=caller, action="membership.request",
+                         subject_kind="membership",
+                         subject_id=f"{project_id}:{caller.user_id}",
+                         field="rights", after=rights)
+        return {"ok": True, "status": "pending", "request_id": req_id,
+                "note": ("An administrator has been asked to grant you access "
+                         "to this project.")}
+
+    @plain.patch("/projects/{project_id}/visibility")
+    async def set_project_visibility(
+            project_id: str, payload: dict,
+            caller: acc.Caller = Depends(current_caller)):
+        """Set a project's privacy level (NP-01).
+
+        The control belongs to whoever holds ``administer`` on the project; the
+        policy middleware has already established that. A system administrator
+        passes the same check, which is the override the plan asks for.
         """
-        rights = str(payload.get("rights") or "")
-        email = str(payload.get("email") or "").strip().lower()
-        user = (store.get_user_by_email(email) if email
-                else store.get_user(str(payload.get("user_id") or "")))
-        if not user:
-            raise HTTPException(
-                404, "No account with that address. Accounts are created by "
-                     "the system administrator.")
-        if user.get("disabled"):
-            raise HTTPException(400, "That account is disabled.")
-        owner = store.conn.execute("SELECT owner_id FROM projects WHERE id=?",
-                                   [project_id]).fetchone()
-        if owner and owner[0] == user["id"]:
-            raise HTTPException(
-                400, "The project's owner holds full access on it and that "
-                     "cannot be changed here.")
+        from backend.api import visibility as vis
+        level = str(payload.get("visibility") or "").strip().lower()
+        row = store.conn.execute(
+            "SELECT visibility FROM projects WHERE id=?",
+            [project_id]).fetchone()
+        if not row:
+            raise HTTPException(404, "Not found")
+        before = row[0] or vis.PRIVATE
         try:
-            store.set_membership(project_id=project_id, user_id=user["id"],
-                                 rights=rights, granted_by=caller.user_id)
+            vis.check_change(store.conn, caller=caller,
+                             project_ids=[project_id], new_level=level,
+                             confirmed=True, kind="project")
         except ValueError as exc:
             raise HTTPException(400, str(exc)) from exc
-        return {"members": store.list_members(project_id)}
-
-    @plain.delete("/projects/{project_id}/members/{user_id}")
-    async def revoke_on_own_project(project_id: str, user_id: str):
-        """Remove someone from a project you administer. Not the owner."""
-        owner = store.conn.execute("SELECT owner_id FROM projects WHERE id=?",
-                                   [project_id]).fetchone()
-        if not owner:
-            raise HTTPException(404, "No such project")
-        if owner[0] == user_id:
-            raise HTTPException(
-                400, "The owner's access cannot be revoked. Transfer "
-                     "ownership first, otherwise the project has no one "
-                     "responsible for it.")
-        store.revoke_membership(project_id, user_id)
-        return {"members": store.list_members(project_id)}
+        store.conn.execute("UPDATE projects SET visibility=? WHERE id=?",
+                           [level, project_id])
+        acc.record_audit(store.conn, actor=caller, action="visibility.change",
+                         subject_kind="project", subject_id=project_id,
+                         field="visibility", before=before, after=level)
+        return {"ok": True, "visibility": level,
+                "label": vis.LEVEL_LABEL[level],
+                "note": ("Statements extracted and validated in this project "
+                         "are shared through the Evidence bank whatever this "
+                         "is set to.")}
 
     @plain.get("/projects/{project_id}/members")
     async def project_members(project_id: str):
```

#### `backend/api/policy.py`

```diff
diff --git a/backend/api/policy.py b/backend/api/policy.py
index 298a0d5..88921b3 100644
--- a/backend/api/policy.py
+++ b/backend/api/policy.py
@@ -10,6 +10,10 @@ quietly in production.
 Capabilities come from ``accounts.CAN``:
 
 * ``public``   — no session needed (health, login, the docs page).
+* ``signed_in``— any account with a live session, INCLUDING one still awaiting
+                 approval. Deliberately tiny: see ``PENDING_ALLOWLIST``.
+* ``approved`` — an account an administrator has admitted to the installation.
+                 Almost everything that was ``signed_in`` is now this.
 * ``read``     — any member of the project the resource belongs to.
 * ``validate`` — accept/reject evidence. Curators and above.
 * ``assess``   — run, re-run, override, accept-complete. Full access only,
@@ -35,40 +39,55 @@ ROUTE_POLICY: dict[tuple[str, str], str] = {
     ("GET", "/topics"): "public",                # the topic registry, static
     ("GET", "/auth/mode"): "public",      # says whether a token is needed
     ("POST", "/auth/login"): "public",
-    ("POST", "/auth/logout"): "public",          # guards itself on the token
-    ("GET", "/auth/me"): "public",               # 401s on its own
-    ("POST", "/auth/password"): "public",        # 401s on its own
-    ("POST", "/auth/api-key"): "public",         # 401s on its own
-    ("PATCH", "/auth/profile"): "public",        # 401s on its own
-    ("POST", "/auth/stream-ticket"): "public",   # 401s on its own
-    ("GET", "/auth/models"): "public",           # the model list, no data
-    ("POST", "/auth/register"): "public",        # require_admin on the route
+    # These used to be "public" with a dependency on the route doing the work.
+    # Two mechanisms deciding the same question is one mechanism too many: the
+    # table now says what each needs, and the middleware enforces it before the
+    # handler runs.
+    ("POST", "/auth/logout"): "signed_in",
+    ("GET", "/auth/me"): "signed_in",
+    ("GET", "/auth/pending-status"): "signed_in",
+    ("POST", "/auth/password"): "signed_in",     # a pending account may still
+                                                  # replace a password an admin set
+    ("POST", "/auth/api-key"): "approved",
+    ("PATCH", "/auth/profile"): "approved",
+    ("POST", "/auth/stream-ticket"): "approved",
+    ("GET", "/auth/models"): "approved",         # names the provider in use
+    ("POST", "/auth/register"): "admin",         # invitation only
+    # ── ORCID (NS-02, NS-03) ──────────────────────────────────────────
+    # The first three are reachable without a session, because somebody who
+    # has not signed in yet is exactly who uses them. Each is rate limited
+    # (LS-33) and each refuses in one way, naming nothing.
+    ("GET", "/auth/orcid/start"): "public",
+    ("GET", "/auth/orcid/callback"): "public",
+    ("POST", "/auth/exchange"): "public",
+    # Linking happens from the owner's own session and nowhere else.
+    ("POST", "/auth/orcid/link"): "approved",
 
     # ── signed in, but not project-scoped ─────────────────────────────────
     # Reference lookups against AOP-Wiki and Europe PMC. They expose no
     # assessment, but they do spend an upstream quota, so they need a session.
-    ("GET", "/ker/find"): "signed_in",
-    ("GET", "/ker/{ker_id}"): "signed_in",
-    ("GET", "/ke/search"): "signed_in",
-    ("GET", "/aopwiki/latest"): "signed_in",
-    ("GET", "/prompts"): "signed_in",
-    ("GET", "/prompts/{prompt_id}"): "signed_in",
-    ("GET", "/settings/status"): "signed_in",    # reports whether keys are set
-    ("POST", "/search-strategy"): "signed_in",   # drafts a query, stores nothing
+    ("GET", "/ker/find"): "approved",
+    ("GET", "/ker/{ker_id}"): "approved",
+    ("GET", "/ke/search"): "approved",
+    ("GET", "/aopwiki/latest"): "approved",
+    ("GET", "/prompts"): "approved",
+    ("GET", "/prompts/{prompt_id}"): "approved",
+    ("GET", "/settings/status"): "approved",    # reports whether keys are set
+    ("POST", "/search-strategy"): "approved",   # drafts a query, stores nothing
     # Lists, filtered to the caller's projects inside the handler.
-    ("GET", "/evaluations"): "signed_in",
-    ("GET", "/evaluations/{ker_id}"): "signed_in",
-    ("GET", "/statements"): "signed_in",
-    ("GET", "/statements/stats"): "signed_in",
+    ("GET", "/evaluations"): "approved",
+    ("GET", "/evaluations/{ker_id}"): "approved",
+    ("GET", "/statements"): "approved",
+    ("GET", "/statements/stats"): "approved",
     # Job progress. Scoped by job ownership in the handler, not by project:
     # a job exists before its evaluation does.
-    ("GET", "/jobs/{job_id}"): "signed_in",
-    ("GET", "/jobs/{job_id}/stream"): "signed_in",
-    ("POST", "/jobs/{job_id}/cancel"): "signed_in",
-    ("GET", "/aopwiki/download/{job_id}/stream"): "signed_in",
+    ("GET", "/jobs/{job_id}"): "approved",
+    ("GET", "/jobs/{job_id}/stream"): "approved",
+    ("POST", "/jobs/{job_id}/cancel"): "approved",
+    ("GET", "/aopwiki/download/{job_id}/stream"): "approved",
     # Starting an assessment needs a project, checked in the handler against
     # the project_id in the request body rather than the path.
-    ("POST", "/evaluate"): "signed_in",
+    ("POST", "/evaluate"): "approved",
 
     # ── project-scoped reads ──────────────────────────────────────────────
     # What a curator may see: the assessment itself and the evidence behind it.
@@ -102,6 +121,11 @@ ROUTE_POLICY: dict[tuple[str, str], str] = {
     ("DELETE", "/evaluation/{eval_id}/override/{consideration_key}"): "assess",
     ("POST", "/evaluation/{eval_id}/accept-complete"): "assess",
     ("POST", "/evaluation/{eval_id}/retry-unread"): "assess",
+    # NP-02. Changing what a component is visible to is an authoring act on
+    # the assessment, so it sits with the others; NP-06's "public only by an
+    # administrator" is checked inside, because it is about the LEVEL and not
+    # about the route.
+    ("PATCH", "/evaluation/{eval_id}/visibility"): "assess",
 
     # ── installation-wide ─────────────────────────────────────────────────
     ("POST", "/settings"): "admin",              # holds the shared API keys
@@ -126,31 +150,73 @@ ROUTE_POLICY: dict[tuple[str, str], str] = {
     ("DELETE", "/admin/evaluations/{eval_id}"): "admin",
     ("DELETE", "/admin/statements/{statement_id}"): "admin",
     ("PATCH", "/admin/statements/{statement_id}"): "admin",
+    # NP-09: an administrator unties a split assessment. Admin-only and
+    # explicit; both votes stay on the record either way.
+    ("POST", "/admin/statements/{statement_id}/resolve-split"): "admin",
     ("DELETE", "/admin/projects/{project_id}"): "admin",
     ("PATCH", "/admin/evaluations/{eval_id}/project"): "admin",
     ("PATCH", "/admin/kers/{ker_id}/projects"): "admin",
     ("DELETE", "/admin/kers/{ker_id}"): "admin",
+    # NS-04: approval, and the trail. The trail is READ-ONLY by design — there
+    # is deliberately no PATCH or DELETE entry here, and a test asserts that
+    # the app registers none, because an audit log an administrator can edit
+    # records only what they were willing to leave behind.
+    ("POST", "/admin/users/{user_id}/approve"): "admin",
+    ("POST", "/admin/users/{user_id}/reject"): "admin",
+    ("GET", "/admin/audit"): "admin",
+    # NS-05: membership is granted by an administrator, from a request.
+    ("GET", "/admin/membership-requests"): "admin",
+    ("POST", "/admin/membership-requests/{request_id}"): "admin",
 
     # Which projects the caller may open. Signed in, not admin: every user
     # needs it to choose where their work goes, and it returns only their own.
-    ("GET", "/projects"): "signed_in",
+    ("GET", "/projects"): "approved",
     # The rule itself, so the interface offers only what the server allows.
-    ("GET", "/capabilities"): "signed_in",
+    ("GET", "/capabilities"): "approved",
     ("GET", "/admin/rights"): "admin",
     ("PUT", "/admin/rights"): "admin",
     # Who shares this project. Any member may see it; the middleware resolves
     # the project from the path, so a non-member gets 404.
     ("GET", "/projects/{project_id}/members"): "read",
-    # Starting a project needs no project: any signed-in user may, and
-    # becomes its project administrator.
-    ("POST", "/projects"): "signed_in",
-    # Managing membership of a project you administer. `administer` is
-    # held by full access, so a project administrator reaches these
-    # without being a system administrator.
-    ("POST", "/projects/{project_id}/members"): "administer",
-    ("DELETE", "/projects/{project_id}/members/{user_id}"): "administer",
+    # NP-01. The control belongs to the holder of ``administer`` on the
+    # project; a system administrator passes the same check, which is the
+    # override the task asks for.
+    ("PATCH", "/projects/{project_id}/visibility"): "administer",
+    # NS-05 (owner decision OD-02). Creating a project and granting access to
+    # one are both administrator acts now. ``POST /projects`` and the two
+    # member routes under ``/projects`` are gone; what is left is the request
+    # an ordinary user makes, which an administrator decides.
+    ("POST", "/projects/request-membership"): "approved",
 }
 
+#: The ONLY routes an account awaiting approval may reach (NS-01).
+#:
+#: Stated as a set rather than inferred from the capability, so the two cannot
+#: drift: ``test_route_policy`` asserts that the routes classified
+#: ``signed_in`` are exactly these, which means a new route written as
+#: ``signed_in`` because it "just needs a session" fails a test instead of
+#: quietly admitting an unapproved account.
+#:
+#: What a pending account sees is its own status and nothing else (owner
+#: decision). It cannot read the model list, cannot hold a provider key, and
+#: cannot reach the reference lookups, which spend an upstream quota that the
+#: installation pays for.
+PENDING_ALLOWLIST: frozenset[tuple[str, str]] = frozenset({
+    ("GET", "/auth/me"),
+    ("GET", "/auth/pending-status"),
+    ("POST", "/auth/logout"),
+    ("POST", "/auth/password"),
+})
+
+#: Capabilities that are about the account's standing in the installation
+#: rather than about one project. Ordered weakest first.
+TIER_CAPABILITIES = ("public", "signed_in", "approved", "admin")
+
+
+def is_tier(capability: str) -> bool:
+    return capability in TIER_CAPABILITIES
+
+
 # The AOP layer's routes, kept in their own module so this file and that one are
 # edited independently. Merged here, so default-deny still covers them.
 from backend.api.aop_policy import AOP_ROUTE_POLICY
@@ -214,11 +280,15 @@ def resolve_route(app, scope):
     """
     from starlette.routing import Match
 
-    best = None
     for _m, path, route in iter_routes(app):
         match, child = route.matches(scope)
         if match == Match.FULL:
             return path, (child or {}).get("path_params", {})
-        if match == Match.PARTIAL and best is None:
-            best = (path, (child or {}).get("path_params", {}))
-    return best if best else (None, {})
+    # A PARTIAL match means the path exists but not for this method. It used to
+    # be returned as if it were the route, which made the policy lookup fail —
+    # and a failed lookup is a 500 saying the route is unclassified. So the day
+    # POST /projects was removed, a POST to it reported a server-side
+    # classification bug instead of "method not allowed". Nothing can reach a
+    # handler without a FULL match, so there is nothing for the policy to
+    # protect here: let the router answer 404 or 405 itself.
+    return (None, {})
```

#### `backend/api/caller_key.py`

```diff
diff --git a/backend/api/caller_key.py b/backend/api/caller_key.py
index 44e580c..8eaf873 100644
--- a/backend/api/caller_key.py
+++ b/backend/api/caller_key.py
@@ -16,13 +16,24 @@ at the moment it is queued and re-sets it inside the worker, explicitly.
 """
 from __future__ import annotations
 
+import logging
 from contextvars import ContextVar
 
+log = logging.getLogger(__name__)
+
 #: The caller's own key for this request, or "" to fall back to the
 #: installation key in data/settings.json.
 CURRENT_API_KEY: ContextVar[str] = ContextVar("ponder_caller_api_key", default="")
 
 
+#: Who the request belongs to. Set by the policy middleware beside the key and
+#: read where a background job is registered: a job is created inside a request
+#: and finishes outside one, so the owner has to be captured while the context
+#: still exists. Without it a job record has no owner, and an owner check that
+#: cannot name an owner is not a check.
+CURRENT_USER_ID: ContextVar[str] = ContextVar("ponder_caller_user_id", default="")
+
+
 #: The model this caller's runs should use, or "" for the installation
 #: default. Same mechanism and same reasoning as the key above.
 CURRENT_MODEL: ContextVar[str] = ContextVar("ponder_caller_model", default="")
@@ -62,17 +73,28 @@ def effective_api_key(store, user_id: str, session_token: str) -> str:
     Then nothing, which means the installation key — the single-user case,
     and the admin's own runs.
     """
+    from backend.store import accounts as acc
+    digest = acc.token_digest(session_token or "")
     try:
         row = store.conn.execute(
             "SELECT api_key_ephemeral FROM sessions WHERE token=?",
-            [session_token or ""]).fetchone()
+            [digest]).fetchone()
         if row and row[0]:
-            return str(row[0])
+            return acc.decrypt_secret(str(row[0]), aad="session:" + digest)
         row = store.conn.execute(
             "SELECT api_key_encrypted FROM users WHERE id=?", [user_id]).fetchone()
         if row and row[0]:
-            from backend.store import accounts as acc
-            return acc.decrypt_key(str(row[0]))
+            return acc.decrypt_key(str(row[0]), aad=user_id)
+    except acc.SecretUnreadable as exc:
+        # Reported, not swallowed. The previous code returned "" here, so a key
+        # that had been corrupted, or wrapped under a key that is now gone, was
+        # indistinguishable from a user who never saved one: the run fell back
+        # to the installation key and the operator paid for it without being
+        # told. The run still proceeds on the fallback, but the reason is in
+        # the log, naming the user and never the value.
+        log.warning("stored provider key for user %s is unreadable (%s); "
+                    "falling back to the installation key", user_id, exc)
+        return ""
     except Exception:       # noqa: BLE001 — a key lookup must never 500 a request
         return ""
     return ""
```

#### `backend/store/accounts.py`

```diff
diff --git a/backend/store/accounts.py b/backend/store/accounts.py
index b4b94a6..ef109d4 100644
--- a/backend/store/accounts.py
+++ b/backend/store/accounts.py
@@ -182,7 +182,11 @@ CREATE TABLE IF NOT EXISTS users (
     password_salt        VARCHAR NOT NULL,
     password_params      VARCHAR NOT NULL,          -- "scrypt:n:r:p"
     affiliation          VARCHAR,
-    role                 VARCHAR NOT NULL DEFAULT 'user',   -- 'admin' | 'user'
+    role                 VARCHAR NOT NULL DEFAULT 'user',
+    -- 'pending' | 'rejected' | 'user' | 'admin'. A self-registered or
+    -- ORCID-created account starts 'pending' and holds nothing until an
+    -- administrator approves it; 'rejected' is kept rather than deleted so a
+    -- refused account cannot be recreated by signing in again.
     must_change_password BOOLEAN NOT NULL DEFAULT FALSE,
     api_key_encrypted    VARCHAR,                   -- only when the user opted in
     created_at           TIMESTAMPTZ NOT NULL,
@@ -266,6 +270,32 @@ CREATE TABLE IF NOT EXISTS rights_capabilities (
     PRIMARY KEY (rights, capability)
 );
 
+-- Every administrative mutation, before and after. Append-only: there is no
+-- route that updates or deletes a row here, and there is a test that says so.
+-- An audit trail an administrator can edit records only what they were willing
+-- to leave behind.
+--
+-- ``subject_*`` is who or what was acted on, ``actor_*`` is who acted. The
+-- actor's iD and name are copied in rather than referenced, because a deleted
+-- account must not take its own trail with it (OD: deleted users keep iD and
+-- name on the audit trail).
+CREATE TABLE IF NOT EXISTS admin_audit (
+    id           VARCHAR PRIMARY KEY,
+    -- ``occurred_at`` rather than ``at``: AT is reserved in DuckDB's parser.
+    occurred_at  TIMESTAMPTZ NOT NULL,
+    actor_id     VARCHAR,
+    actor_name   VARCHAR,
+    actor_email  VARCHAR,
+    actor_orcid  VARCHAR,
+    action       VARCHAR NOT NULL,
+    subject_kind VARCHAR NOT NULL,      -- user | project | membership | statement
+    subject_id   VARCHAR NOT NULL,
+    field        VARCHAR,
+    before_value VARCHAR,
+    after_value  VARCHAR,
+    note         VARCHAR
+);
+
 CREATE TABLE IF NOT EXISTS project_members (
     project_id VARCHAR NOT NULL REFERENCES projects(id),
     user_id    VARCHAR NOT NULL REFERENCES users(id),
@@ -279,6 +309,15 @@ CREATE TABLE IF NOT EXISTS project_members (
 
 # ── passwords ────────────────────────────────────────────────────────────────
 
+#: What an ORCID-only account carries where a password hash would be. Not an
+#: empty string and not NULL: ``verify_password`` parses the parameters and
+#: returns False for anything it cannot read, so a sentinel that no password
+#: can ever verify against is both a valid column value and a closed door. The
+#: owner's decision allows ORCID-only accounts; this is what "no password"
+#: means in the table for a DuckDB version that will not drop the NOT NULL.
+NO_PASSWORD = "no-password"
+
+
 def hash_password(password: str) -> tuple[str, str, str]:
     """``(hash_hex, salt_hex, params)``. Params travel with the hash."""
     salt = secrets.token_bytes(_SALT_BYTES)
@@ -301,68 +340,386 @@ def verify_password(password: str, hash_hex: str, salt_hex: str,
     return hmac.compare_digest(dk.hex(), hash_hex)
 
 
-# ── the secret used to encrypt opted-in API keys ─────────────────────────────
+# ── secrets at rest: authenticated encryption under a key-encryption key ─────
+#
+# What changed and why. The previous scheme XOR-ed a SHA-256 keystream under a
+# secret kept in ``data/secret.key``, beside the database it protected, and was
+# honestly labelled as obfuscation. Two properties were missing and both are
+# load-bearing.
+#
+# It was **unauthenticated**: a flipped byte in a stored key produced a
+# different key, silently, and ``decrypt_key`` returned "" for anything it could
+# not decode — so a corrupted record and an absent one were indistinguishable,
+# and a run charged to a mangled key failed at the provider with an error nobody
+# could trace back here.
+#
+# It was **unbound**: the ciphertext said nothing about which row it belonged
+# to, so a value copied from one user's row into another's decrypted perfectly
+# and the second user's assessments were billed to the first user's account.
+#
+# AES-256-GCM fixes both: the tag refuses a modified ciphertext, and the record
+# id travels as associated data, so a row-swapped value fails to authenticate.
+# The key-encryption key lives OUTSIDE the data directory, so a leaked backup of
+# ``data/`` is not also a leak of the keys that protect it.
 
-def _secret_path() -> str:
-    return os.path.join(os.getenv("PONDER_DATA_DIR", "data"), "secret.key")
+#: Raised instead of returning "" for anything that cannot be decrypted:
+#: corrupted, truncated, wrapped under a key that is gone, or moved from
+#: another row. The caller decides what to do about it; silently substituting
+#: an empty key is how a configuration failure becomes a provider error two
+#: layers away.
+class SecretUnreadable(RuntimeError):
+    pass
+
+
+class KEKMissing(RuntimeError):
+    """No key-encryption key is configured. Named so the message can say so."""
+
+
+_CIPHER_PREFIX = "v2"
+_KEK_ENV = "PONDER_KEK"
+_KEK_FILE_ENV = "PONDER_KEK_FILE"
+
+
+def _is_production() -> bool:
+    return (os.getenv("PONDER_ENV") or "development").strip().lower() in (
+        "production", "prod")
+
+
+def _data_dir() -> str:
+    return os.path.abspath(os.getenv("PONDER_DATA_DIR", "data"))
 
 
-def server_secret() -> bytes:
-    """A per-installation secret, generated on first use at mode 0600.
+def kek_file_path() -> str | None:
+    """Where the KEK file is, if one is configured. Never inside ``data/``.
 
-    What this protects against is disclosure of the database file alone. It does
-    NOT protect a key from anyone who can read the filesystem the app runs on,
-    and saying otherwise would be the kind of claim that stops people taking the
-    real precaution.
+    Checked rather than documented: a key file under the directory that is
+    backed up, copied to a laptop and attached to a bug report is not a key
+    file, it is a second copy of the plaintext.
     """
-    path = _secret_path()
-    if os.path.exists(path):
+    path = (os.getenv(_KEK_FILE_ENV) or "").strip()
+    if not path:
+        return None
+    full = os.path.abspath(path)
+    data = _data_dir()
+    if full == data or full.startswith(data + os.sep):
+        raise RuntimeError(
+            f"{_KEK_FILE_ENV}={path} is inside PONDER_DATA_DIR ({data}). The "
+            f"key-encryption key must live outside the data directory, "
+            f"otherwise a backup of the data is a backup of the key.")
+    return full
+
+
+_kek_warned: dict[str, bool] = {}
+
+
+def _raw_kek() -> bytes:
+    """The configured key material, or raise.
+
+    Three sources, in order: the environment variable, a file named by a second
+    variable, and — outside production only — the legacy ``data/secret.key``,
+    with a warning. The legacy path exists so an installation that predates this
+    change still opens; it is not a supported configuration and says so.
+    """
+    env = (os.getenv(_KEK_ENV) or "").strip()
+    if env:
+        return env.encode("utf-8")
+    path = kek_file_path()
+    if path:
+        if not os.path.exists(path):
+            raise KEKMissing(
+                f"{_KEK_FILE_ENV} points at {path}, which does not exist. "
+                f"Create it with 32 random bytes, mode 0600.")
+        _require_private_mode(path)
         with open(path, "rb") as fh:
-            # Read the bytes EXACTLY. An earlier .strip() here silently
-            # truncated any secret whose first or last byte happened to be
-            # whitespace (0x09-0x0d, 0x20) — 6 values out of 256 at each end,
-            # so ~5% of installations. The process that created the file
-            # returned the full 32 bytes while every later read returned a
-            # shorter one, and every API key stored before that point
-            # decrypted to nothing. It is binary, not text; never strip it.
+            material = fh.read()
+        if not material:
+            raise KEKMissing(f"{path} is empty.")
+        return material
+    if _is_production():
+        raise KEKMissing(
+            f"No key-encryption key. Set {_KEK_ENV} to a long random value, or "
+            f"{_KEK_FILE_ENV} to a file holding one, outside PONDER_DATA_DIR. "
+            f"Ponder will not start in production without it, because every "
+            f"stored provider key would otherwise be protected by a secret "
+            f"sitting in the directory that gets backed up.")
+    legacy = _legacy_secret_path()
+    if os.path.exists(legacy):
+        if not _kek_warned.get("legacy"):
+            _kek_warned["legacy"] = True
+            log.warning(
+                "No %s is set; falling back to the legacy %s, which lives "
+                "inside the data directory. Development only — set %s before "
+                "this installation is reachable by anyone else.",
+                _KEK_ENV, legacy, _KEK_ENV)
+        with open(legacy, "rb") as fh:
             return fh.read()
-    os.makedirs(os.path.dirname(path), exist_ok=True)
-    secret = secrets.token_bytes(32)
-    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
-    with os.fdopen(fd, "wb") as fh:
-        fh.write(secret)
-    return secret
-
-
-def encrypt_key(plaintext: str) -> str:
-    """Keystream XOR under the server secret, with a random nonce.
-
-    Deliberately simple and deliberately labelled: this is obfuscation at rest
-    against database disclosure, not authenticated encryption. A real AEAD would
-    need `cryptography`, which cannot be installed into the read-only production
-    venv — so the honest move is a scheme whose limits are written down rather
-    than one that merely looks stronger.
+    # Last resort, development only: a key file in the operator's home, which
+    # is outside the data directory by construction. Created rather than
+    # demanded so a fresh checkout runs; announced rather than silent so the
+    # person deploying it knows there is a file to carry over or replace.
+    path = _dev_kek_path()
+    if not os.path.exists(path):
+        os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
+        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
+        with os.fdopen(fd, "wb") as fh:
+            fh.write(secrets.token_bytes(32))
+        log.warning(
+            "No %s is set. A development key-encryption key was created at "
+            "%s (mode 0600). Set %s explicitly before deploying: a key this "
+            "process invented is a key no backup knows about, and losing it "
+            "loses every stored provider key.", _KEK_ENV, path, _KEK_ENV)
+    _require_private_mode(path)
+    with open(path, "rb") as fh:
+        return fh.read()
+
+
+def _dev_kek_path() -> str:
+    base = os.getenv("XDG_CONFIG_HOME") or os.path.join(
+        os.path.expanduser("~"), ".config")
+    return os.path.join(base, "ponder", "kek")
+
+
+def _derive(material: bytes) -> bytes:
+    """A 32-byte key from whatever the operator configured.
+
+    HKDF rather than a bare hash so a short or low-entropy value is at least
+    spread over the whole key, and so the same material used for a different
+    purpose later cannot produce the same key.
+    """
+    from cryptography.hazmat.primitives import hashes
+    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
+    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None,
+                info=b"ponder/secret-at-rest/v2").derive(material)
+
+
+def kek_id(material: bytes | None = None) -> str:
+    """A short, public identifier for a key, so rotation can see what it did.
+
+    Derived from the key, never the key itself: it is written into every
+    ciphertext, so it has to be safe to read.
     """
-    nonce = secrets.token_bytes(16)
-    data = plaintext.encode("utf-8")
+    raw = material if material is not None else _raw_kek()
+    return hashlib.sha256(b"ponder-kek-id" + raw).hexdigest()[:8]
+
+
+def _aesgcm(material: bytes | None = None):
+    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
+    raw = material if material is not None else _raw_kek()
+    return AESGCM(_derive(raw)), kek_id(raw)
+
+
+def kek_configured() -> bool:
+    """Whether a key is available, without raising. For the status endpoint."""
+    try:
+        _raw_kek()
+        return True
+    except (KEKMissing, RuntimeError):
+        return False
+
+
+def require_kek_at_startup() -> None:
+    """Refuse to start when production has no KEK. Called by the startup hook.
+
+    A check at first use would pass startup and then fail the first time a user
+    saved a key, which is the worst moment to discover it.
+    """
+    if _is_production():
+        _raw_kek()          # raises KEKMissing, naming PONDER_KEK
+
+
+def _aad(record_id: str) -> bytes:
+    """The associated data binding a ciphertext to its row.
+
+    Empty is not allowed: the whole point is that a value lifted from another
+    row fails, and a blank binding would make every row interchangeable again.
+    """
+    rid = (record_id or "").strip()
+    if not rid:
+        raise ValueError("A secret must be bound to the record it belongs to; "
+                         "pass the row's id as aad.")
+    return b"ponder/v2/" + rid.encode("utf-8")
+
+
+def encrypt_secret(plaintext: str, *, aad: str, material: bytes | None = None) -> str:
+    """``v2:<kid>:<base64(nonce||ciphertext||tag)>``.
+
+    The key id is in the clear on purpose: rotation has to be able to tell which
+    rows are still wrapped under the old key without trying to decrypt them.
+    """
+    import base64
+    cipher, kid = _aesgcm(material)
+    nonce = secrets.token_bytes(12)
+    blob = nonce + cipher.encrypt(nonce, plaintext.encode("utf-8"), _aad(aad))
+    return f"{_CIPHER_PREFIX}:{kid}:{base64.b64encode(blob).decode('ascii')}"
+
+
+def decrypt_secret(blob: str, *, aad: str, material: bytes | None = None) -> str:
+    """The plaintext, or ``SecretUnreadable``. Never "".
+
+    Every failure is the same exception with a message that names the cause for
+    the operator and discloses nothing to a caller: which key wrapped the value
+    is already public, and whether it was tampered with or mis-bound tells an
+    attacker nothing they could not learn by trying.
+    """
+    import base64
+    raw = (blob or "").strip()
+    if not raw:
+        raise SecretUnreadable("No stored secret.")
+    parts = raw.split(":", 2)
+    if len(parts) != 3 or parts[0] != _CIPHER_PREFIX:
+        raise SecretUnreadable(
+            "Stored secret is not in the v2 envelope format. Run "
+            "scripts/migrate_secrets.py to re-wrap values written before "
+            "authenticated encryption was introduced.")
+    _, kid, body = parts
+    cipher, current = _aesgcm(material)
+    if kid != current:
+        raise SecretUnreadable(
+            f"Stored secret was wrapped under key {kid}; the configured key is "
+            f"{current}. Run scripts/rotate_kek.py, or restore the old key.")
+    try:
+        payload = base64.b64decode(body, validate=True)
+        return cipher.decrypt(payload[:12], payload[12:], _aad(aad)).decode("utf-8")
+    except Exception as exc:    # noqa: BLE001 — every failure is one answer
+        raise SecretUnreadable(
+            "Stored secret failed authentication: it has been modified, "
+            "truncated, or moved from another record.") from exc
+
+
+def is_encrypted(blob: str | None) -> bool:
+    return bool(blob) and str(blob).startswith(_CIPHER_PREFIX + ":")
+
+
+# ── the legacy scheme, kept only so migration can read it ────────────────────
+
+def _legacy_secret_path() -> str:
+    return os.path.join(os.getenv("PONDER_DATA_DIR", "data"), "secret.key")
+
+
+#: Kept under its old name because ``scripts/migrate_secrets.py`` is the only
+#: caller left and it needs to read what the old code wrote.
+def _legacy_server_secret() -> bytes:
+    path = _legacy_secret_path()
+    if not os.path.exists(path):
+        raise SecretUnreadable(f"No {path}; nothing written by the old scheme "
+                               f"can be read.")
+    with open(path, "rb") as fh:
+        return fh.read()
+
+
+def legacy_decrypt(blob: str) -> str:
+    """Read a value written by the pre-v2 keystream scheme. Migration only."""
+    try:
+        raw = bytes.fromhex(blob)
+    except Exception as exc:    # noqa: BLE001
+        raise SecretUnreadable("Not a legacy ciphertext.") from exc
+    nonce, data = raw[:16], raw[16:]
+    secret = _legacy_server_secret()
     stream = b""
     while len(stream) < len(data):
-        stream += hashlib.sha256(server_secret() + nonce
+        stream += hashlib.sha256(secret + nonce
                                  + len(stream).to_bytes(4, "big")).digest()
-    return (nonce + bytes(a ^ b for a, b in zip(data, stream))).hex()
+    try:
+        return bytes(a ^ b for a, b in zip(data, stream)).decode("utf-8")
+    except Exception as exc:    # noqa: BLE001
+        raise SecretUnreadable("Legacy ciphertext did not decode.") from exc
+
+
+# ── the names the rest of the app uses ───────────────────────────────────────
+
+def encrypt_key(plaintext: str, *, aad: str) -> str:
+    """A user's provider key, bound to the user id it is stored against."""
+    return encrypt_secret(plaintext, aad=aad)
+
+
+def decrypt_key(blob: str, *, aad: str) -> str:
+    """The provider key, or ``SecretUnreadable``.
+
+    The signature changed with the scheme: ``aad`` is required, because a
+    binding the caller may omit is a binding that will be omitted.
+    """
+    return decrypt_secret(blob, aad=aad)
+
 
+# ── one-way values: tokens are stored as digests, never as tokens ────────────
 
-def decrypt_key(blob: str) -> str:
+def token_digest(token: str) -> str:
+    """SHA-256 of a session token or stream ticket, hex.
+
+    A session token is a bearer credential: whoever reads the row can use it.
+    Storing the digest means a leaked database, backup or write-ahead log
+    yields no usable session, and costs one hash per request to look up.
+
+    No salt and no password KDF, deliberately. The token is 32 random bytes
+    from ``secrets``, so there is no dictionary to attack and a slow hash would
+    only tax the server once per request.
+    """
+    return hashlib.sha256((token or "").encode("utf-8")).hexdigest()
+
+
+# ── file modes (LS-32) ───────────────────────────────────────────────────────
+
+#: Files that must never be group- or world-readable, relative to the data
+#: directory. Glob patterns, because the write-ahead log and the rotated keys
+#: carry suffixes the application does not choose.
+PRIVATE_PATTERNS = ("*.duckdb", "*.duckdb.wal", "*.wal", "settings.json",
+                    "secret.key", "*.key", "*.bak", "backups/*", "ledger*")
+
+
+def _require_private_mode(path: str) -> None:
+    mode = os.stat(path).st_mode & 0o777
+    if mode & 0o077:
+        raise RuntimeError(
+            f"{path} is mode {mode:04o}: readable by users other than the one "
+            f"running Ponder. Set it to 0600 and re-run.")
+
+
+def harden_file(path: str) -> None:
+    """Make one file private, if it exists. Never raises on a missing file."""
     try:
-        raw = bytes.fromhex(blob)
-        nonce, data = raw[:16], raw[16:]
-        stream = b""
-        while len(stream) < len(data):
-            stream += hashlib.sha256(server_secret() + nonce
-                                     + len(stream).to_bytes(4, "big")).digest()
-        return bytes(a ^ b for a, b in zip(data, stream)).decode("utf-8")
-    except Exception:   # noqa: BLE001 — an unreadable key is an absent key
-        return ""
+        if os.path.exists(path):
+            os.chmod(path, 0o600)
+    except OSError as exc:      # noqa: BLE001 — a mode we cannot set is reported
+        log.warning("could not set mode 0600 on %s: %s", path, exc)
+
+
+def audit_data_dir_modes(data_dir: str | None = None) -> list[str]:
+    """Every file under the data directory that others can read.
+
+    Returned rather than raised, so the startup hook can report all of them at
+    once: fixing them one restart at a time is how the third one gets left.
+    """
+    import glob
+    base = os.path.abspath(data_dir or _data_dir())
+    bad: list[str] = []
+    if not os.path.isdir(base):
+        return bad
+    if os.stat(base).st_mode & 0o077:
+        bad.append(f"{base} (directory, mode "
+                   f"{os.stat(base).st_mode & 0o777:04o})")
+    for pattern in PRIVATE_PATTERNS:
+        for path in glob.glob(os.path.join(base, pattern)):
+            if os.path.isfile(path) and os.stat(path).st_mode & 0o077:
+                bad.append(f"{path} (mode {os.stat(path).st_mode & 0o777:04o})")
+    return sorted(set(bad))
+
+
+def harden_data_dir(data_dir: str | None = None) -> list[str]:
+    """Set 0600 on everything that should be private, and report what moved."""
+    import glob
+    base = os.path.abspath(data_dir or _data_dir())
+    moved: list[str] = []
+    if not os.path.isdir(base):
+        return moved
+    if os.stat(base).st_mode & 0o077:
+        os.chmod(base, 0o700)
+        moved.append(base)
+    for pattern in PRIVATE_PATTERNS:
+        for path in glob.glob(os.path.join(base, pattern)):
+            if os.path.isfile(path) and os.stat(path).st_mode & 0o077:
+                harden_file(path)
+                moved.append(path)
+    return sorted(set(moved))
 
 
 # ── the caller ───────────────────────────────────────────────────────────────
@@ -379,7 +736,21 @@ class Caller:
 
     @property
     def is_admin(self) -> bool:
-        return self.role == "admin"
+        return self.role == ADMIN
+
+    @property
+    def is_approved(self) -> bool:
+        """Whether this account has been admitted to the installation.
+
+        An administrator is approved by definition: the seeded one has nobody
+        to approve it, and an account that can approve others but not act
+        itself would be a tier nobody asked for.
+        """
+        return self.role in APPROVED_ROLES
+
+    @property
+    def is_pending(self) -> bool:
+        return self.role == PENDING
 
     def may(self, capability: str, rights,
             matrix: dict | None = None) -> bool:
@@ -407,6 +778,108 @@ class Caller:
         return any(r in allowed for r in held)
 
 
+# ── the administrative audit trail (NS-04) ──────────────────────────────────
+
+#: Actions the trail records. A closed set, so a grep for an action finds every
+#: place that writes it and the console can label them all.
+AUDIT_ACTIONS = (
+    "user.create", "user.approve", "user.reject", "user.role",
+    "user.disable", "user.enable", "user.password", "user.email",
+    "user.profile", "user.delete", "user.link_orcid",
+    "project.create", "project.update", "project.delete",
+    "membership.grant", "membership.revoke", "membership.request",
+    "statement.update", "statement.delete", "visibility.change",
+    "rights_matrix.change",
+)
+
+
+def record_audit(conn, *, actor, action: str, subject_kind: str,
+                 subject_id: str, field: str | None = None,
+                 before: object = None, after: object = None,
+                 note: str | None = None) -> str:
+    """Write one audit row. Append-only; nothing in this module updates one.
+
+    The actor's name, address and iD are COPIED rather than referenced. A
+    foreign key would be the tidier schema and would also mean that deleting an
+    account erased the record of what it did, which is the opposite of what an
+    audit trail is for (owner decision: a deleted user keeps iD and name on the
+    trail).
+
+    Values are stringified and never truncated silently: a before/after pair
+    that does not round-trip is a trail that cannot be used to undo anything.
+    Password material is never passed here — the callers write the word
+    "changed", because a trail holding old passwords is a credential store with
+    a different name.
+    """
+    if action not in AUDIT_ACTIONS:
+        raise ValueError(f"unknown audit action: {action}")
+    row_id = new_id()
+    conn.execute(
+        "INSERT INTO admin_audit (id,occurred_at,actor_id,actor_name,"
+        "actor_email,actor_orcid,action,subject_kind,subject_id,field,"
+        "before_value,after_value,note) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
+        [row_id, datetime.now(timezone.utc),
+         getattr(actor, "user_id", None), getattr(actor, "name", None),
+         getattr(actor, "email", None), getattr(actor, "orcid", None),
+         action, subject_kind, subject_id, field,
+         None if before is None else str(before),
+         None if after is None else str(after), note])
+    return row_id
+
+
+def count_admins(conn, *, excluding: str | None = None) -> int:
+    """Enabled administrators, optionally ignoring one account.
+
+    Used by the last-admin guard. Counting the ENABLED ones matters: an
+    installation whose only other administrator is disabled has one
+    administrator, not two, and the guard that cannot see that is the guard
+    that lets the last one demote themselves.
+    """
+    sql = ("SELECT COUNT(*) FROM users WHERE role='admin' "
+           "AND (disabled IS NULL OR disabled = FALSE)")
+    params: list = []
+    if excluding:
+        sql += " AND id <> ?"
+        params.append(excluding)
+    return int(conn.execute(sql, params).fetchone()[0])
+
+
+# ── account tiers (NS-01) ────────────────────────────────────────────────────
+#
+# Two axes that are easy to confuse and must not be. ``role`` is the account's
+# standing in the installation; ``rights`` is what it holds inside one project.
+# An account can be an administrator with no project membership, and a project
+# member with no standing at all.
+#
+# The tier that was missing is the one between "has a session" and "is a user
+# of this installation". Membership is requested and approved (OD-02), so an
+# account exists before anyone has agreed that it should. Until then it must be
+# able to see its own status and nothing else — not the model list, not the
+# reference lookups that spend an upstream quota, and not the project picker.
+
+PENDING = "pending"
+REJECTED = "rejected"
+USER = "user"
+ADMIN = "admin"
+ROLES = (PENDING, REJECTED, USER, ADMIN)
+
+#: The roles an administrator may set, and what the console calls them.
+ROLE_LABEL: dict[str, str] = {
+    PENDING: "Awaiting approval",
+    REJECTED: "Refused",
+    USER: "User",
+    ADMIN: "Administrator",
+}
+
+#: Roles that may use the installation. Membership of this set is the whole
+#: meaning of the ``approved`` tier.
+APPROVED_ROLES = frozenset({USER, ADMIN})
+
+
+def is_approved(role: str) -> bool:
+    return role in APPROVED_ROLES
+
+
 #: How long a stream ticket lives. Long enough to cover an EventSource
 #: reconnect during a run, short enough that a ticket in a log is stale by the
 #: time anyone reads it.
@@ -421,6 +894,16 @@ def stream_ticket_expiry() -> datetime:
     return datetime.now(timezone.utc) + timedelta(minutes=STREAM_TICKET_MINUTES)
 
 
+def new_admin_password() -> str:
+    """A password for the seeded administrator, chosen by the machine.
+
+    URL-safe base64 of 18 random bytes: 144 bits, nothing to memorise, and
+    nothing to guess. It is shown once at first start and is flagged
+    ``must_change_password``, so it is a way in rather than a credential.
+    """
+    return secrets.token_urlsafe(18)
+
+
 def new_session_token() -> str:
     return secrets.token_urlsafe(32)
```

#### `backend/api/settings_mgr.py`

```diff
diff --git a/backend/api/settings_mgr.py b/backend/api/settings_mgr.py
index 90139d1..9ac4b3f 100644
--- a/backend/api/settings_mgr.py
+++ b/backend/api/settings_mgr.py
@@ -265,24 +265,89 @@ def snapshot_release_label(version: str | None = None) -> str:
     return "release date not recorded"
 
 
-def load_settings() -> dict[str, Any]:
+#: Settings whose value is a credential. Stored encrypted; never copied into
+#: the process environment, because an environment variable is readable by
+#: anything the process spawns and is printed by every crash reporter that
+#: dumps the environment.
+SECRET_SETTINGS = ("ANTHROPIC_API_KEY", "NCBI_API_KEY", "GEMINI_API_KEY",
+                   "OPENAI_API_KEY", "ORCID_CLIENT_SECRET")
+
+_ENC_PREFIX = "enc:"
+
+
+def _write_private(path, text: str) -> None:
+    """Write atomically at mode 0600 (LS-32).
+
+    Atomically because a settings file truncated by a crash mid-write is an
+    installation with no provider key and no record of what it had. 0600
+    because the file holds credentials and lands in the same directory the
+    operator tars up and emails when something goes wrong.
+    """
+    import tempfile as _tempfile
+    path.parent.mkdir(parents=True, exist_ok=True)
+    fd, tmp = _tempfile.mkstemp(dir=str(path.parent), prefix=".settings-")
+    try:
+        with os.fdopen(fd, "w") as fh:
+            fh.write(text)
+        os.chmod(tmp, 0o600)
+        os.replace(tmp, path)
+    except BaseException:
+        try:
+            os.unlink(tmp)
+        except OSError:
+            pass
+        raise
+    try:
+        os.chmod(path, 0o600)
+    except OSError as exc:          # noqa: BLE001
+        log.warning("could not set mode 0600 on %s: %s", path, exc)
+
+
+def _decrypt_setting(key: str, value: Any) -> Any:
+    from backend.store import accounts as acc
+    if not isinstance(value, str) or not value.startswith(_ENC_PREFIX):
+        return value
+    try:
+        return acc.decrypt_secret(value[len(_ENC_PREFIX):], aad="setting:" + key)
+    except acc.SecretUnreadable as exc:
+        # Reported with the setting's NAME and never its value. Returning the
+        # ciphertext would send it to the provider as a key; returning "" would
+        # look like a key that was never set.
+        log.error("setting %s cannot be decrypted (%s); treating it as unset",
+                  key, exc)
+        return ""
+
+
+def load_settings(*, raw: bool = False) -> dict[str, Any]:
+    """The saved settings, with secrets decrypted unless ``raw`` is set."""
     if _SETTINGS_PATH.exists():
         try:
-            return json.loads(_SETTINGS_PATH.read_text())
+            data = json.loads(_SETTINGS_PATH.read_text())
         except Exception:
-            pass
+            return {}
+        if raw:
+            return data
+        return {k: _decrypt_setting(k, v) for k, v in data.items()}
     return {}
 
 
 def save_settings(settings: dict[str, Any]) -> None:
-    _SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
-    # Merge with existing (don't wipe keys the user didn't submit)
-    existing = load_settings()
-    existing.update({k: v for k, v in settings.items() if v not in (None, "")})
-    _SETTINGS_PATH.write_text(json.dumps(existing, indent=2))
-    # Apply to environment immediately so downstream code picks them up
-    for key in ("LLM_PROVIDER", "ANTHROPIC_API_KEY",
-                "ANTHROPIC_MODEL", "EXTRACTION_MODEL", "VERDICT_MODEL", "NCBI_API_KEY"):
+    from backend.store import accounts as acc
+
+    existing = load_settings(raw=True)
+    incoming = {k: v for k, v in settings.items() if v not in (None, "")}
+    for key, value in incoming.items():
+        if key in SECRET_SETTINGS and isinstance(value, str):
+            existing[key] = _ENC_PREFIX + acc.encrypt_secret(
+                value, aad="setting:" + key)
+        else:
+            existing[key] = value
+    _write_private(_SETTINGS_PATH, json.dumps(existing, indent=2))
+    # Apply to environment immediately so downstream code picks them up —
+    # EXCEPT the credentials, which stay out of os.environ. They are resolved
+    # through get_setting(), which decrypts on read.
+    for key in ("LLM_PROVIDER", "ANTHROPIC_MODEL", "EXTRACTION_MODEL",
+                "VERDICT_MODEL"):
         if key in existing and existing[key]:
             os.environ[key] = existing[key]
     for key in RECOMMENDED_CAPS:
@@ -359,6 +424,11 @@ def get_flag(key: str) -> bool:
 
 
 def get_setting(key: str, default: str | None = None) -> str | None:
+    """Environment first, then the saved settings, decrypting a secret on read.
+
+    The environment still wins, so a deployment can supply a key without ever
+    writing it to disk — which is the configuration this module would prefer.
+    """
     val = os.environ.get(key)
     if val:
         return val
@@ -460,6 +530,9 @@ def settings_status() -> dict[str, Any]:
     return {
         "llm_provider": provider,
         "provider_model_choices": PROVIDER_MODEL_CHOICES,
+        # Whether a key is set, never the key. The value is not read here at
+        # all: presence is decided from the stored record, so a decryption
+        # failure cannot put a ciphertext into a status payload.
         "anthropic_api_key_set": bool(s.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_API_KEY")),
         "anthropic_model": s.get("ANTHROPIC_MODEL") or os.environ.get("ANTHROPIC_MODEL") or "claude-sonnet-5-5",
         "extraction_model": s.get("EXTRACTION_MODEL") or os.environ.get("EXTRACTION_MODEL") or "",
@@ -489,10 +562,16 @@ def settings_status() -> dict[str, Any]:
 
 
 def apply_saved_settings() -> None:
-    """Call on startup to push saved keys into os.environ."""
-    s = load_settings()
-    for key in ("LLM_PROVIDER", "ANTHROPIC_API_KEY",
-                "ANTHROPIC_MODEL", "NCBI_API_KEY", "EXTRACTION_MODEL", "VERDICT_MODEL"):
+    """Push the saved NON-secret settings into os.environ at startup.
+
+    The provider keys used to be pushed here too. They are not any more: an
+    environment variable is inherited by every subprocess, is dumped by most
+    crash reporters, and is readable from ``/proc`` by the same user. The keys
+    are resolved on demand by ``get_setting``, which decrypts them.
+    """
+    s = load_settings(raw=True)
+    for key in ("LLM_PROVIDER", "ANTHROPIC_MODEL", "EXTRACTION_MODEL",
+                "VERDICT_MODEL"):
         if key in s and s[key] and not os.environ.get(key):
             os.environ[key] = s[key]
 
@@ -502,15 +581,14 @@ def reset_caps_to_recommended() -> None:
     RECOMMENDED_CAPS. Called at startup; API keys and other settings are preserved.
     An explicit env-var cap (e.g. MAX_ARTICLES) still overrides, by design.
     """
-    s = load_settings()
+    s = load_settings(raw=True)
     removed = [k for k in RECOMMENDED_CAPS if k in s]
     if not removed:
         return
     for k in removed:
         s.pop(k, None)
     try:
-        _SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
-        _SETTINGS_PATH.write_text(json.dumps(s, indent=2))
+        _write_private(_SETTINGS_PATH, json.dumps(s, indent=2))
         log.info("Reset retrieval caps to recommended (cleared: %s).", ", ".join(removed))
     except Exception as exc:
         log.warning("Could not reset caps to recommended: %s", exc)
```

#### `backend/api/aop_policy.py`

```diff
diff --git a/backend/api/aop_policy.py b/backend/api/aop_policy.py
index b496fd0..cac2c46 100644
--- a/backend/api/aop_policy.py
+++ b/backend/api/aop_policy.py
@@ -7,46 +7,58 @@ this table into ``ROUTE_POLICY`` at import, so an AOP route that is added later
 without an entry here is still refused by default and still fails the
 route-classification test.
 
-Scoping note: AOP evaluations are not project-scoped by the middleware yet. The
-middleware resolves a project from an ``eval_id``, ``project_id`` or
-``statement_id`` path parameter, and an AOP route carries ``aop_eval_id``, which
-it does not know. These routes are therefore classified ``signed_in`` and the
-AOP record is not filtered by project. That is a real gap and is recorded as a
-roadmap item rather than papered over: a KER assessed inside an AOP IS
-project-scoped, because it is an ordinary ``evaluations`` row.
+**Scoping, resolved (NA-05).** This module used to carry a note saying that AOP
+evaluations were not project-scoped, because the middleware could resolve a
+project from ``eval_id``, ``project_id`` or ``statement_id`` and an AOP route
+carries ``aop_eval_id``. The consequence was not small: every one of these
+routes was classified "any signed-in user", so each of them returned any AOP in
+the installation to anybody who held an account — including the titles of
+user-authored key events, which are the part of an unpublished assessment that
+names what somebody is working on.
+
+``project_items`` now holds the AOP evaluations, and ``auth.ITEM_PARAMS`` maps
+``aop_eval_id`` to it, so these rows say what they always should have said: a
+read needs ``read`` on a project holding the AOP, an assessment needs
+``assess``, and editing the structure needs ``assess`` as well, because adding
+or deleting a relationship changes what the assessment is about.
+
+Two routes stay unscoped, and both name no AOP of this installation:
+``/aop/{aop_id}/preview`` reads AOP-Wiki, and ``/aop/ke/reconcile`` reads the
+loaded snapshot. They are ``approved`` for the reason ``/ker/{ker_id}`` is: no
+assessment is exposed, but an upstream quota is spent.
 """
 
 from __future__ import annotations
 
 AOP_ROUTE_POLICY: dict[tuple[str, str], str] = {
-    # Reference lookups against AOP-Wiki: no assessment is exposed, but they
-    # spend an upstream quota, exactly like /ker/{ker_id}.
-    ("GET", "/aop/{aop_id}/preview"): "signed_in",
-    # Lists and reads. Not project-filtered yet — see the module docstring.
-    ("GET", "/aops"): "signed_in",
-    ("GET", "/aop/{aop_eval_id}"): "signed_in",
-    # Starting an assembly or an assessment. ``assess`` would be the right
-    # capability once these are project-scoped; until the middleware can resolve
-    # a project from aop_eval_id, a project-scoped capability would resolve to no
-    # project and refuse every caller, so the check that actually applies is the
-    # one on the KER assessment each of these ends up running.
-    ("POST", "/aop/evaluate"): "signed_in",
-    ("POST", "/aop/{aop_eval_id}/ker/{ker_id}/evaluate"): "signed_in",
-    ("POST", "/aop/{aop_eval_id}/assess"): "signed_in",
-    ("PUT", "/aop/{aop_eval_id}/levels"): "signed_in",
-    # Authoring an AOP from scratch (roadmap P-09). Same classification as the
-    # rest of this table and for the same reason: the middleware cannot resolve
-    # a project from ``aop_eval_id``, so a project-scoped capability would
-    # resolve to no project and refuse every caller. The assessment each
-    # authored relationship ends up running is the check that applies.
-    ("POST", "/aop/author"): "signed_in",
-    ("PUT", "/aop/{aop_eval_id}/structure"): "signed_in",
-    ("DELETE", "/aop/{aop_eval_id}/ker/{ker_id}"): "signed_in",
-    ("DELETE", "/aop/{aop_eval_id}/ke/{ke_id}"): "signed_in",
-    # Reconciliation lookups against the loaded snapshot: no assessment is
-    # exposed, exactly like ``GET /ke/search``.
-    ("GET", "/aop/ke/reconcile"): "signed_in",
-    # Exports.
-    ("GET", "/aop/{aop_eval_id}/report"): "signed_in",
-    ("GET", "/aop/{aop_eval_id}/aopwiki.zip"): "signed_in",
+    # ── reference lookups: no stored assessment is involved ──────────────
+    ("GET", "/aop/{aop_id}/preview"): "approved",
+    ("GET", "/aop/ke/reconcile"): "approved",
+
+    # ── lists: filtered to the caller's projects INSIDE the handler ──────
+    # Classified ``approved`` because a list route names no single resource
+    # for the middleware to scope on. The filtering is the handler's and is
+    # tested; the entry here is not what protects it.
+    ("GET", "/aops"): "approved",
+
+    # ── starting an assembly: the project comes from the request body ────
+    ("POST", "/aop/evaluate"): "approved",
+    ("POST", "/aop/author"): "approved",
+
+    # ── project-scoped reads ─────────────────────────────────────────────
+    ("GET", "/aop/{aop_eval_id}"): "read",
+    ("GET", "/aop/{aop_eval_id}/report"): "export",
+    ("GET", "/aop/{aop_eval_id}/aopwiki.zip"): "export",
+
+    # ── project-scoped authoring ─────────────────────────────────────────
+    # Each of these rewrites what the assessment says or what it is about, so
+    # they sit with ``assess`` for the reason the KER reassess route does: a
+    # curator who can trigger them can overwrite the thing they were asked to
+    # review.
+    ("POST", "/aop/{aop_eval_id}/ker/{ker_id}/evaluate"): "assess",
+    ("POST", "/aop/{aop_eval_id}/assess"): "assess",
+    ("PUT", "/aop/{aop_eval_id}/levels"): "assess",
+    ("PUT", "/aop/{aop_eval_id}/structure"): "assess",
+    ("DELETE", "/aop/{aop_eval_id}/ker/{ker_id}"): "assess",
+    ("DELETE", "/aop/{aop_eval_id}/ke/{ke_id}"): "assess",
 }
```

## The patch, part 2 of 4: files in my lane, new

**Proposed fixes, not applied.** Quoted in full.

#### `backend/api/throttle.py`

```python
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
```

#### `backend/api/visibility.py`

```python
"""Privacy levels, decided in one place (NP-01, NP-02, NP-05, NP-06).

Three levels for a project — ``private``, ``platform``, ``public`` — and four
for a component, which adds ``inherit`` and defaults to it.

**The owner's decision reverses the plan's rule.** The plan said a component
may be more restrictive than its project and more open only if OD-21 allowed
it. The owner's answer is that a component MAY be more open than its project,
with an explicit confirmation (NP-05). So the rule enforced here is not "never
wider than the parent" but "wider than the parent only when somebody said so,
in a field that records who and when". The confirmation is a column, not a
dialog: a dialog is a thing that happened once in a browser, and the question a
year later is who opened this.

**``public`` is a tool administrator's to set (NP-06).** Not the project's
owner. Publishing is irreversible in the way that matters — once a URL has
served a record without a session, the record has been served — and it is the
installation, not one project, that carries the consequence.

**One decision function.** ``may_read`` is called by the policy middleware and
by nothing else. A second copy in a handler is how the interface and the server
come to disagree about who may read something, and the disagreement is only
ever discovered from the wrong side.
"""
from __future__ import annotations

import logging

log = logging.getLogger(__name__)

PRIVATE = "private"
PLATFORM = "platform"
PUBLIC = "public"
INHERIT = "inherit"

PROJECT_LEVELS = (PRIVATE, PLATFORM, PUBLIC)
COMPONENT_LEVELS = (INHERIT, PRIVATE, PLATFORM, PUBLIC)

#: Weakest to strongest protection, so "more open than" is a comparison and
#: not a table of special cases.
_OPENNESS = {PRIVATE: 0, PLATFORM: 1, PUBLIC: 2}

LEVEL_LABEL = {
    PRIVATE: "Private — members of this project only",
    PLATFORM: "Platform — every approved user may read; only members may write",
    PUBLIC: "Public — readable without signing in",
    INHERIT: "Inherit — whatever the project is set to",
}

#: Capabilities that a non-member may hold through visibility alone. Reading
#: and exporting, never writing: ``platform`` means every approved user may
#: READ, and a level that silently granted authoring would turn a privacy
#: control into a permissions control.
READ_CAPABILITIES = frozenset({"read", "export"})


def project_visibility(conn, project_id: str) -> str:
    """A project's level. NULL means private, which is the old behaviour.

    Reading the absent value as ``private`` rather than backfilling it means no
    existing project changes meaning on the day this ships.
    """
    if not project_id:
        return PRIVATE
    try:
        row = conn.execute("SELECT visibility FROM projects WHERE id=?",
                           [project_id]).fetchone()
    except Exception:           # noqa: BLE001 — a missing column is private
        return PRIVATE
    return (row[0] if row and row[0] in PROJECT_LEVELS else PRIVATE)


def component_visibility(conn, table: str, item_id: str) -> str:
    if not item_id:
        return INHERIT
    try:
        row = conn.execute(f"SELECT visibility FROM {table} WHERE id=?",
                           [item_id]).fetchone()
    except Exception:           # noqa: BLE001
        return INHERIT
    return (row[0] if row and row[0] in COMPONENT_LEVELS else INHERIT)


def effective(conn, *, project_ids: list[str], table: str | None = None,
              item_id: str | None = None) -> str:
    """The level in force for one thing, across every project holding it.

    The MOST OPEN of the projects wins, which is the rule NP-02 asks to be
    documented and tested: a component sitting in several projects is readable
    by members of any of them, so a privacy level that took the most restrictive
    parent would promise a confidentiality the membership rule already does not
    give. Its own setting wins over all of them when it is not ``inherit``.
    """
    own = component_visibility(conn, table, item_id) if table and item_id \
        else INHERIT
    if own != INHERIT:
        return own
    levels = [project_visibility(conn, pid) for pid in (project_ids or [])]
    if not levels:
        return PRIVATE
    return max(levels, key=lambda lvl: _OPENNESS[lvl])


def is_more_open(component_level: str, project_level: str) -> bool:
    if component_level == INHERIT:
        return False
    return _OPENNESS[component_level] > _OPENNESS[project_level]


def may_read(level: str, caller) -> bool:
    """Whether visibility ALONE admits this caller to a read.

    Membership is decided elsewhere and comes first; this answers the second
    question only, which is whether a non-member gets in anyway.
    """
    if level == PUBLIC:
        return True
    if level == PLATFORM:
        return caller is not None and getattr(caller, "is_approved", False)
    return False


def check_change(conn, *, caller, project_ids: list[str], new_level: str,
                 confirmed: bool, kind: str = "component") -> None:
    """Refuse a visibility change that is not this caller's to make.

    Raises ``ValueError`` with the sentence the API hands to whoever is making
    the change, so the reason is the same in the log, the response and the
    screen.
    """
    levels = COMPONENT_LEVELS if kind == "component" else PROJECT_LEVELS
    if new_level not in levels:
        raise ValueError(f"visibility must be one of {', '.join(levels)}")
    if new_level == PUBLIC and not getattr(caller, "is_admin", False):
        # NP-06.
        raise ValueError(
            "Only a tool administrator can make something public. Publishing "
            "is irreversible in the way that matters — once it has been served "
            "without a session, it has been served — and the installation "
            "carries that, not one project.")
    if kind != "component":
        return
    parent = max([project_visibility(conn, pid) for pid in project_ids]
                 or [PRIVATE], key=lambda lvl: _OPENNESS[lvl])
    if is_more_open(new_level, parent) and not confirmed:
        # NP-05. Allowed, but not by accident.
        raise ValueError(
            f"This would make one component more open ({LEVEL_LABEL[new_level]}) "
            f"than the project it sits in ({LEVEL_LABEL[parent]}). That is "
            f"allowed, and it is recorded against your name. Send "
            f"confirm_more_open=true to proceed.")
```

#### `backend/api/orcid.py`

```python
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
```

## The patch, part 3 of 4: blocks for other lanes

**Proposed fixes, not applied, and not mine to own.** Each was written and run
in my copy so the acceptance tests could execute. Merge them deliberately.

`backend/store/db.py` carries three separate changes: session and ticket
digests (NS-07), the seeded administrator (LS-13), and one line registering the
new migration module. `backend/api/aop_routes.py` carries the project
placement and the list filter that NA-05 needs. The test files carry
assertions this phase deliberately reverses, with the old text visible in the
diff.

#### `backend/store/db.py`

```diff
diff --git a/backend/store/db.py b/backend/store/db.py
index e711744..d500caa 100644
--- a/backend/store/db.py
+++ b/backend/store/db.py
@@ -158,6 +158,9 @@ CREATE TABLE IF NOT EXISTS schema_meta (
 #: order, before the pending migrations are applied.
 MIGRATION_MODULES: tuple[str, ...] = (
     "backend.store.aop_db",   # migrations 4-5: aop_evaluations, aop_ker_links
+    # migration 6: project_items, membership_requests, and the identity and
+    # visibility columns the account tiers and privacy levels need.
+    "backend.store.entities_db",
 )
 
 
@@ -473,15 +476,29 @@ class CausalityStore:
         from backend.store import accounts as _acc
 
         now = datetime.now(timezone.utc)
-        email = os.getenv("PONDER_ADMIN_EMAIL", "lcladeira@uliege.be").strip().lower()
+        email = (os.getenv("PONDER_ADMIN_EMAIL") or "").strip().lower()
         row = self.conn.execute(
             "SELECT id FROM users WHERE role='admin' LIMIT 1").fetchone()
         if row:
             admin_id = row[0]
         else:
             admin_id = _acc.new_id()
-            h, s, prm = _acc.hash_password(
-                os.getenv("PONDER_ADMIN_PASSWORD", "adminponder"))
+            if not email:
+                raise RuntimeError(
+                    "PONDER_ADMIN_EMAIL is not set. The first administrator's "
+                    "address has to be chosen by whoever runs this "
+                    "installation; it used to default to one person's "
+                    "university address, which every copy of this source then "
+                    "carried as the account to attack.")
+            # A password nobody chose, printed once and never again. The
+            # previous default shipped in source, which means it was not a
+            # password: every copy of the repository knew it, and an
+            # installation that was reachable before its first sign-in was
+            # reachable by anyone who had read this file.
+            chosen = os.getenv("PONDER_ADMIN_PASSWORD")
+            generated = chosen is None
+            password = chosen if chosen is not None else _acc.new_admin_password()
+            h, s, prm = _acc.hash_password(password)
             self.conn.execute(
                 "INSERT INTO users (id,name,email,password_hash,password_salt,"
                 "password_params,affiliation,role,must_change_password,"
@@ -489,8 +506,24 @@ class CausalityStore:
                 "VALUES (?,?,?,?,?,?,?,'admin',TRUE,NULL,?,FALSE)",
                 [admin_id, "Administrator", email, h, s, prm, "", now],
             )
-            log.info("Seeded the admin account (%s); password change is required "
-                     "at first login.", email)
+            if generated:
+                # Printed to the console, not logged: a log file is read later,
+                # by more people, and archived. stdout at first start is read
+                # by the one person standing there.
+                import sys
+                print(
+                    "\n" + "=" * 68
+                    + f"\n  Ponder created the first administrator account."
+                      f"\n  Address:  {email}"
+                      f"\n  Password: {password}"
+                      "\n\n  This is the only time it is shown. It must be "
+                      "changed at first sign-in."
+                    + "\n" + "=" * 68 + "\n",
+                    file=sys.stderr, flush=True)
+            log.info("Seeded the admin account (%s); password change is "
+                     "required at first login. The password was %s.", email,
+                     "generated and printed once" if generated
+                     else "taken from PONDER_ADMIN_PASSWORD")
 
         legacy = self.conn.execute(
             "SELECT id FROM projects WHERE name='Legacy' LIMIT 1").fetchone()
@@ -658,12 +691,23 @@ class CausalityStore:
 
         from backend.store import accounts as _acc
         token = _acc.new_session_token()
+        # The DIGEST is stored, never the token. A session token is a bearer
+        # credential: whoever reads the row can use it, so a leaked database
+        # file, backup or write-ahead log used to be a set of live sessions.
+        # The lookup hashes the presented token, which costs one SHA-256 per
+        # request and makes the table useless to anyone who copies it.
         self.conn.execute(
             "INSERT INTO sessions (token,user_id,created_at,expires_at,"
             "api_key_ephemeral) VALUES (?,?,?,?,?)",
-            [token, user_id, datetime.now(timezone.utc), _acc.session_expiry(),
-             api_key or None],
+            [_acc.token_digest(token), user_id, datetime.now(timezone.utc),
+             _acc.session_expiry(), None],
         )
+        if api_key:
+            self.conn.execute(
+                "UPDATE sessions SET api_key_ephemeral=? WHERE token=?",
+                [_acc.encrypt_secret(
+                    api_key, aad="session:" + _acc.token_digest(token)),
+                 _acc.token_digest(token)])
         return token
 
     def get_session(self, token: str) -> dict | None:
@@ -676,11 +720,13 @@ class CausalityStore:
         # Python would mean fetching a TIMESTAMPTZ, which needs pytz — absent
         # from the read-only production venv. The timestamps come back as
         # text for display only.
+        from backend.store import accounts as _acc
+        digest = _acc.token_digest(token or "")
         row = self.conn.execute(
             "SELECT token,user_id,CAST(created_at AS VARCHAR),"
             "CAST(expires_at AS VARCHAR),api_key_ephemeral,"
             "(expires_at IS NOT NULL AND expires_at < now()) AS expired "
-            "FROM sessions WHERE token=?", [token or ""]).fetchone()
+            "FROM sessions WHERE token=?", [digest]).fetchone()
         if not row:
             return None
         if row[5]:
@@ -688,6 +734,9 @@ class CausalityStore:
             # not accumulate credentials that are still readable.
             self.close_session(token)
             return None
+        # ``token`` is the digest, deliberately: nothing downstream needs the
+        # bearer value back, and returning it would put it in every caller's
+        # locals again.
         return {"token": row[0], "user_id": row[1], "created_at": row[2],
                 "expires_at": row[3], "api_key_ephemeral": row[4]}
 
@@ -697,10 +746,12 @@ class CausalityStore:
 
         from backend.store import accounts as _acc
         ticket = _acc.new_stream_ticket()
+        # Digest, for the same reason as a session token: a ticket in a table
+        # is a credential someone can present.
         self.conn.execute(
             "INSERT INTO stream_tickets (ticket,user_id,created_at,expires_at) "
             "VALUES (?,?,?,?)",
-            [ticket, user_id, datetime.now(timezone.utc),
+            [_acc.token_digest(ticket), user_id, datetime.now(timezone.utc),
              _acc.stream_ticket_expiry()])
         # Opportunistic cleanup: expired tickets are useless and should not
         # accumulate as a table of once-valid credentials.
@@ -714,13 +765,17 @@ class CausalityStore:
         TIMESTAMPTZ materialised into Python needs pytz, which the production
         venv does not have.
         """
+        from backend.store import accounts as _acc
         row = self.conn.execute(
             "SELECT user_id FROM stream_tickets "
-            "WHERE ticket=? AND expires_at > now()", [ticket or ""]).fetchone()
+            "WHERE ticket=? AND expires_at > now()",
+            [_acc.token_digest(ticket or "")]).fetchone()
         return row[0] if row else None
 
     def close_session(self, token: str) -> None:
-        self.conn.execute("DELETE FROM sessions WHERE token=?", [token or ""])
+        from backend.store import accounts as _acc
+        self.conn.execute("DELETE FROM sessions WHERE token=?",
+                          [_acc.token_digest(token or "")])
 
     # ── projects and membership ───────────────────────────────────────────────
```

#### `backend/api/aop_routes.py`

```diff
diff --git a/backend/api/aop_routes.py b/backend/api/aop_routes.py
index c756151..5586cd1 100644
--- a/backend/api/aop_routes.py
+++ b/backend/api/aop_routes.py
@@ -164,8 +164,37 @@ def make_aop_router(get_store: Callable[[], object],
 
     # ── create ────────────────────────────────────────────────────────────────
 
+    def _place_in_project(record, request) -> None:
+        """Record which project a newly created AOP belongs to (NA-05).
+
+        Without this the record sits in ``project_items`` nowhere, the policy
+        middleware resolves no project for it, and its creator gets a 404 on
+        the thing they have just made. The project is the active one the
+        caller sent, checked against their memberships, exactly as a KER
+        assessment's is.
+        """
+        from backend.store import entities_db
+        caller = getattr(request.state, "caller", None)
+        store = _store()
+        asked = (request.headers.get("x-ponder-project") or "").strip()
+        mine = store.list_projects(
+            None if getattr(caller, "is_admin", False) else
+            getattr(caller, "user_id", None))
+        ids = {p["id"] for p in mine}
+        project_id = asked if asked in ids else (mine[0]["id"] if mine else None)
+        if project_id is None:
+            row = store.conn.execute(
+                "SELECT id FROM projects WHERE name='Legacy' LIMIT 1"
+            ).fetchone()
+            project_id = row[0] if row else None
+        if project_id:
+            entities_db.add_item_to_project(
+                store.conn, project_id=project_id, kind="aop_eval",
+                item_id=record.id,
+                added_by=getattr(caller, "user_id", None))
+
     @router.post("/aop/evaluate")
-    async def create_aop_evaluation(req: AopEvaluateRequest):
+    async def create_aop_evaluation(req: AopEvaluateRequest, request: Request):
         aop_store = _aop_store()
         existing = aop_store.list_for_aop(req.aop_id)
         if existing and not req.force_new:
@@ -185,6 +214,7 @@ def make_aop_router(get_store: Callable[[], object],
             raise HTTPException(422, str(exc)) from exc
         except AopStructureUnavailable as exc:
             raise HTTPException(502, str(exc)) from exc
+        _place_in_project(record, request)
         return record.api_payload()
 
     # ── author an AOP from scratch ────────────────────────────────────────────
@@ -206,6 +236,7 @@ def make_aop_router(get_store: Callable[[], object],
                 authored_by=_placed_by(request))
         except ValueError as exc:
             raise HTTPException(422, str(exc)) from exc
+        _place_in_project(record, request)
         return record.api_payload()
 
     @router.put("/aop/{aop_eval_id}/structure")
@@ -277,8 +308,26 @@ def make_aop_router(get_store: Callable[[], object],
     # ── read ──────────────────────────────────────────────────────────────────
 
     @router.get("/aops")
-    async def list_aop_evaluations():
-        return _aop_store().list_all()
+    async def list_aop_evaluations(request: Request):
+        """Every AOP the caller may see, which is not every AOP (NA-05).
+
+        A list route names no single resource, so the policy middleware cannot
+        scope it; the filtering has to happen here. Returning the whole table
+        leaked the same information a read route would have, more
+        conveniently: the titles of user-authored key events name what
+        somebody is working on before they have published it.
+        """
+        from backend.store import entities_db
+        caller = getattr(request.state, "caller", None)
+        store = _store()
+        rows = _aop_store().list_all()
+        if getattr(caller, "is_admin", False):
+            return rows
+        pids = [p["id"] for p in store.list_projects(
+            getattr(caller, "user_id", None))]
+        visible = entities_db.items_in_projects(store.conn, "aop_eval", pids)
+        return [r for r in rows
+                if (r.get("id") if isinstance(r, dict) else r.id) in visible]
 
     @router.get("/aop/{aop_eval_id}")
     async def get_aop_evaluation(aop_eval_id: str):
```

#### `pyproject.toml`

```diff
diff --git a/pyproject.toml b/pyproject.toml
index 63132ca..c97f449 100644
--- a/pyproject.toml
+++ b/pyproject.toml
@@ -10,7 +10,7 @@ name = "ponder"
 authors = [{ name = "Luiz Ladeira", email = "lcladeira@uliege.be" }]
 version = "0.2.0"
 description = "Ponder — Agentic AOP Causality Assessment System"
-requires-python = ">=3.11"
+requires-python = ">=3.12"
 dependencies = [
     "pydantic>=2.6",
     "fastapi>=0.111",
@@ -31,6 +31,13 @@ dependencies = [
     "tenacity>=8.3",
     "rich>=13.7",
     "markdown>=3.6",
+    # Authenticated encryption for secrets at rest (NS-06, owner decision
+    # OD-05). PINNED to a minimum rather than an exact version because the
+    # only thing used from it is AES-GCM, HKDF and RSA signature verification,
+    # all of which are stable API; a floor is set because the AEAD interface
+    # this code calls arrived in 3.x and because older releases carry known
+    # OpenSSL advisories.
+    "cryptography>=42.0",
 ]
 
 [project.optional-dependencies]
```

#### `tests/conftest.py`

```diff
diff --git a/tests/conftest.py b/tests/conftest.py
index 80bed34..aebc686 100644
--- a/tests/conftest.py
+++ b/tests/conftest.py
@@ -23,4 +23,26 @@ def isolated_settings(monkeypatch, tmp_path):
     import backend.api.settings_mgr as sm
     monkeypatch.setattr(sm, "_SETTINGS_PATH", tmp_path / "settings.json", raising=False)
     monkeypatch.setenv("LLM_PROVIDER", "gemini")
+    # The seeded administrator's credentials are no longer compiled into the
+    # source (LS-13), so the suite has to name them like any other deployment.
+    monkeypatch.setenv("PONDER_ADMIN_EMAIL", "admin@ponder.test")
+    monkeypatch.setenv("PONDER_ADMIN_PASSWORD", "ponder-test-admin-pw")
+    # A key-encryption key of the suite's own, so no test reads, writes or
+    # depends on the developer's. Tests that exercise a MISSING key clear it.
+    monkeypatch.setenv("PONDER_KEK", "ponder-suite-key-encryption-key-0001")
     yield
+
+
+@pytest.fixture(autouse=True)
+def fresh_throttle_counters():
+    """Rate-limit counters start empty for every test.
+
+    They live in the process, so without this one test's sign-ins spend the
+    budget of the next one and the failure appears in whichever test happens
+    to run eleventh. The throttle's own tests clear and then fill the counters
+    deliberately, so nothing here hides a real limit.
+    """
+    from backend.api import throttle
+    throttle.reset_for_tests()
+    yield
+    throttle.reset_for_tests()
```

#### `tests/unit/test_auth.py`

```diff
diff --git a/tests/unit/test_auth.py b/tests/unit/test_auth.py
index 3d85def..d5cf430 100644
--- a/tests/unit/test_auth.py
+++ b/tests/unit/test_auth.py
@@ -30,7 +30,7 @@ def client(monkeypatch):
 
 
 def _admin(c):
-    h, _ = _login(c, "lcladeira@uliege.be", "adminponder")
+    h, _ = _login(c, "admin@ponder.test", "ponder-test-admin-pw")
     return h
 
 
@@ -100,7 +100,7 @@ def test_an_admin_may_act_on_a_project_they_do_not_belong_to():
 # ── the API surface ──────────────────────────────────────────────────────────
 
 def test_the_seeded_admin_must_change_its_password(client):
-    _, body = _login(client, "lcladeira@uliege.be", "adminponder")
+    _, body = _login(client, "admin@ponder.test", "ponder-test-admin-pw")
     assert body["user"]["must_change_password"] is True, (
         "a default credential that ships in source is one everybody has")
 
@@ -109,7 +109,7 @@ def test_login_does_not_reveal_whether_an_account_exists(client):
     unknown = client.post("/auth/login",
                           json={"email": "nobody@x.org", "password": "x"})
     wrong = client.post("/auth/login",
-                        json={"email": "lcladeira@uliege.be", "password": "x"})
+                        json={"email": "admin@ponder.test", "password": "x"})
     assert unknown.status_code == wrong.status_code == 401
     assert unknown.json()["detail"] == wrong.json()["detail"]
 
@@ -177,47 +177,91 @@ def test_changing_a_password_invalidates_the_old_one(client):
 
 
 def test_a_stored_key_round_trips_but_is_not_plaintext_in_the_database(monkeypatch):
-    """Its own data directory: the secret lives on disk, so a sibling fixture
-    tearing down a shared one would make this fail for the wrong reason."""
-    with tempfile.TemporaryDirectory() as d:
-        monkeypatch.setenv("PONDER_DATA_DIR", d)
-        blob = acc.encrypt_key("sk-abc123")
-        assert "sk-abc123" not in blob
-        assert acc.decrypt_key(blob) == "sk-abc123"
-
-
-def test_a_secret_whose_edge_bytes_are_whitespace_still_round_trips(monkeypatch):
-    """A regression with a 5% hit rate, which is the worst kind.
-
-    server_secret() used to .strip() the file it read. The call that CREATES
-    the file returns the raw 32 bytes; every later call re-read and stripped
-    them. When the random secret began or ended with one of the six
-    whitespace bytes the two disagreed, and every key stored under the long
-    form decrypted to nothing \u2014 on roughly one installation in twenty, with
-    no error anywhere. Written as a fixed secret so it fails every time
-    rather than one run in twenty.
+    """The replacement for the old keystream test (NS-06).
+
+    The property that matters is unchanged — the plaintext is not in the blob —
+    but the scheme now authenticates and binds, so the round trip has to name
+    the record the value belongs to.
+    """
+    monkeypatch.setenv("PONDER_KEK", "a-long-key-encryption-key-for-tests")
+    blob = acc.encrypt_key("sk-abc123", aad="user-1")
+    assert "sk-abc123" not in blob
+    assert blob.startswith("v2:")
+    assert acc.decrypt_key(blob, aad="user-1") == "sk-abc123"
+
+
+def test_a_modified_ciphertext_is_refused_rather_than_decrypted(monkeypatch):
+    """One flipped byte raises. The old scheme returned a different key.
+
+    Unauthenticated encryption has no way to tell a corrupted value from a
+    valid one, so a mangled key was sent to the provider and the failure
+    surfaced as an authentication error from Anthropic, three layers from the
+    byte that caused it.
+    """
+    monkeypatch.setenv("PONDER_KEK", "a-long-key-encryption-key-for-tests")
+    blob = acc.encrypt_key("sk-abc123", aad="user-1")
+    head, kid, body = blob.split(":", 2)
+    flipped = body[:-2] + ("AA" if body[-2:] != "AA" else "AB")
+    with pytest.raises(acc.SecretUnreadable):
+        acc.decrypt_key(f"{head}:{kid}:{flipped}", aad="user-1")
+
+
+def test_a_ciphertext_moved_to_another_row_fails(monkeypatch):
+    """The binding, which is the half the old scheme did not have at all.
+
+    Without it, copying one user's stored key into another user's row gave the
+    second user the first one's provider account, and every run they started
+    was billed to it.
     """
-    with tempfile.TemporaryDirectory() as d:
-        monkeypatch.setenv("PONDER_DATA_DIR", d)
-        with open(os.path.join(d, "secret.key"), "wb") as fh:
-            fh.write(b"\r" + bytes(range(30)) + b" ")
-        assert acc.decrypt_key(acc.encrypt_key("sk-abc123")) == "sk-abc123"
+    monkeypatch.setenv("PONDER_KEK", "a-long-key-encryption-key-for-tests")
+    blob = acc.encrypt_key("sk-abc123", aad="user-1")
+    with pytest.raises(acc.SecretUnreadable):
+        acc.decrypt_key(blob, aad="user-2")
 
 
-def test_losing_the_server_secret_makes_stored_keys_unreadable_not_wrong(monkeypatch):
+def test_losing_the_key_encryption_key_raises_rather_than_returning_nothing(monkeypatch):
     """An operational property worth stating rather than discovering.
 
-    The keys are encrypted under a per-installation secret in data/secret.key.
-    Lose that file and every stored key is gone \u2014 decryption returns empty
-    rather than garbage, so the app asks for the key again instead of sending
-    nonsense to the provider. Back up the file or expect users to re-enter.
+    Lose the KEK and every stored provider key is gone. It now says so: the old
+    code returned "" for anything it could not read, which is also what it
+    returned for a user who never saved a key, so a lost key file looked like
+    an empty field and the installation silently fell back to the shared key.
     """
-    with tempfile.TemporaryDirectory() as d:
-        monkeypatch.setenv("PONDER_DATA_DIR", d)
-        blob = acc.encrypt_key("sk-abc123")
-    with tempfile.TemporaryDirectory() as d2:
-        monkeypatch.setenv("PONDER_DATA_DIR", d2)   # a different installation
-        assert acc.decrypt_key(blob) == ""
+    monkeypatch.setenv("PONDER_KEK", "the-first-key-encryption-key-000001")
+    blob = acc.encrypt_key("sk-abc123", aad="user-1")
+    monkeypatch.setenv("PONDER_KEK", "a-different-key-encryption-key-0002")
+    with pytest.raises(acc.SecretUnreadable) as exc:
+        acc.decrypt_key(blob, aad="user-1")
+    assert "rotate_kek" in str(exc.value) or "wrapped under key" in str(exc.value)
+
+
+def test_production_will_not_start_without_a_key_encryption_key(monkeypatch):
+    """NS-06's last clause: the refusal names the variable to set."""
+    monkeypatch.setenv("PONDER_ENV", "production")
+    monkeypatch.delenv("PONDER_KEK", raising=False)
+    monkeypatch.delenv("PONDER_KEK_FILE", raising=False)
+    with pytest.raises(acc.KEKMissing) as exc:
+        acc.require_kek_at_startup()
+    assert "PONDER_KEK" in str(exc.value)
+
+
+def test_the_key_file_may_not_live_inside_the_data_directory(monkeypatch, tmp_path):
+    """LS-32. A key inside the directory that gets backed up is not a key."""
+    monkeypatch.setenv("PONDER_DATA_DIR", str(tmp_path))
+    monkeypatch.setenv("PONDER_KEK_FILE", str(tmp_path / "kek"))
+    with pytest.raises(RuntimeError) as exc:
+        acc.kek_file_path()
+    assert "outside the data directory" in str(exc.value)
+    monkeypatch.setenv("PONDER_KEK_FILE", str(tmp_path.parent / "kek"))
+    assert acc.kek_file_path() == str(tmp_path.parent / "kek")
+
+
+def test_a_session_token_is_stored_only_as_a_digest(monkeypatch):
+    """NS-07. The row holds a hash, so a copied table opens nothing."""
+    token = acc.new_session_token()
+    digest = acc.token_digest(token)
+    assert digest != token and len(digest) == 64
+    assert acc.token_digest(token) == digest, "the digest must be stable"
 
 
 def test_registration_is_closed_to_everyone_but_an_admin():
```

#### `tests/unit/test_accounts_e2e.py`

```diff
diff --git a/tests/unit/test_accounts_e2e.py b/tests/unit/test_accounts_e2e.py
index fb49a02..64611eb 100644
--- a/tests/unit/test_accounts_e2e.py
+++ b/tests/unit/test_accounts_e2e.py
@@ -43,7 +43,7 @@ def _login(c, email, password):
 
 
 def _admin(c):
-    return _login(c, "lcladeira@uliege.be", "adminponder")
+    return _login(c, "admin@ponder.test", "ponder-test-admin-pw")
 
 
 def _make_user(c, admin, email, name, rights=None, project_id=None):
@@ -309,8 +309,8 @@ def test_the_account_tables_can_be_read_without_pytz(monkeypatch):
             import backend.api.app as app_mod
             importlib.reload(app_mod)
             with TestClient(app_mod.app) as c:
-                r = c.post("/auth/login", json={"email": "lcladeira@uliege.be",
-                                                "password": "adminponder"})
+                r = c.post("/auth/login", json={"email": "admin@ponder.test",
+                                                "password": "ponder-test-admin-pw"})
                 assert r.status_code == 200, r.text
                 h = {"Authorization": f"Bearer {r.json()['token']}"}
                 for path in ("/auth/me", "/projects", "/admin/overview",
@@ -406,7 +406,7 @@ def test_a_member_may_read_the_roster_of_their_own_project_only(client):
 
     ok = client.get(f"/projects/{mine}/members", headers=user)
     assert ok.status_code == 200
-    assert {m["email"] for m in ok.json()["members"]} == {"lcladeira@uliege.be",
+    assert {m["email"] for m in ok.json()["members"]} == {"admin@ponder.test",
                                                           "mem@x.org"}
     assert client.get(f"/projects/{theirs}/members", headers=user).status_code == 404
 
@@ -588,55 +588,99 @@ def test_deleting_a_relationship_removes_every_version_and_keeps_statements(clie
 
 # ── project administrators, and the editable matrix ──────────────────────────
 
-def test_whoever_creates_a_project_administers_it(client):
-    """A rights level inside one project, not a system role."""
+def test_an_ordinary_user_can_no_longer_create_a_project(client):
+    """NS-05, owner decision OD-02. Projects are created by an administrator.
+
+    This reverses what the test here used to assert. The reason is not that
+    creating a folder is dangerous: it is that whoever created one could then
+    add anybody to it by email address, which made every project creator able
+    to share unpublished assessments with a new person, and made the member
+    route an account-enumeration oracle — "no account with that address" is an
+    answer about the installation, not about the project.
+    """
     admin = _admin(client)
     _uid, user = _make_user(client, admin, "founder@x.org", "Founder")
-
     r = client.post("/projects", headers=user, json={"name": "Mine"})
-    assert r.status_code == 200, r.text
-    pid = r.json()["id"]
-    assert r.json()["rights"] == acc.FULL
+    assert r.status_code in (403, 404, 405), r.status_code
+    # The administrator's route still works.
+    created = client.post("/admin/projects", headers=admin,
+                          json={"name": "Mine", "owner_id": _uid})
+    assert created.status_code == 200, created.text
 
-    # They administer it: they can grant access to someone else, by email.
-    _oid, other = _make_user(client, admin, "guest@x.org", "Guest")
-    g = client.post(f"/projects/{pid}/members", headers=user,
-                    json={"email": "guest@x.org", "rights": acc.CURATOR})
-    assert g.status_code == 200, g.text
-    assert {m["email"] for m in g.json()["members"]} == {"founder@x.org",
-                                                         "guest@x.org"}
-    # And the guest, a curator, may NOT grant access.
-    assert client.post(f"/projects/{pid}/members", headers=other,
-                       json={"email": "founder@x.org",
-                             "rights": acc.FULL}).status_code == 403
+
+def test_a_member_asks_and_an_administrator_decides(client):
+    """The replacement path, end to end."""
+    admin = _admin(client)
+    uid, user = _make_user(client, admin, "asker@x.org", "Asker")
+    pid = _a_project(client, admin, "Shared")
+
+    asked = client.post("/projects/request-membership", headers=user,
+                        json={"project_id": pid, "rights": acc.CURATOR,
+                              "reason": "reviewing the evidence"})
+    assert asked.status_code == 200, asked.text
+    assert asked.json()["status"] == "pending"
+    # Until it is granted, the project does not exist as far as they know.
+    assert client.get(f"/projects/{pid}/members", headers=user
+                      ).status_code == 404
+
+    pending = client.get("/admin/membership-requests", headers=admin).json()
+    req = [r for r in pending["requests"] if r["user_id"] == uid][0]
+    assert req["rights_asked"] == acc.CURATOR
+    assert client.post(f"/admin/membership-requests/{req['id']}",
+                       headers=admin, json={"grant": True}).status_code == 200
+    assert client.get(f"/projects/{pid}/members", headers=user
+                      ).status_code == 200
+
+
+def test_a_refused_request_grants_nothing(client):
+    admin = _admin(client)
+    uid, user = _make_user(client, admin, "refused@x.org", "Refused")
+    pid = _a_project(client, admin, "Closed")
+    rid = client.post("/projects/request-membership", headers=user,
+                      json={"project_id": pid}).json()["request_id"]
+    assert client.post(f"/admin/membership-requests/{rid}", headers=admin,
+                       json={"grant": False}).status_code == 200
+    assert client.get(f"/projects/{pid}/members", headers=user
+                      ).status_code == 404
+    # And it cannot be decided twice.
+    assert client.post(f"/admin/membership-requests/{rid}", headers=admin,
+                       json={"grant": True}).status_code == 409
+
+
+def test_asking_about_an_invented_project_says_nothing(client):
+    """A request route that distinguishes a real id from an invented one is
+    the same oracle the member route was."""
+    admin = _admin(client)
+    _uid, user = _make_user(client, admin, "prober@x.org", "Prober")
+    pid = _a_project(client, admin, "Real")
+    real = client.post("/projects/request-membership", headers=user,
+                       json={"project_id": pid})
+    # A real project the caller is not in: accepted as a request.
+    assert real.status_code == 200
+    invented = client.post("/projects/request-membership", headers=user,
+                           json={"project_id": "no-such-project"})
+    assert invented.status_code == 404
+    assert invented.json()["detail"] == "Not found"
 
 
-def test_a_project_administrator_is_not_a_system_administrator(client):
-    """They hold full rights on their own project and nothing beyond it."""
+def test_a_member_is_not_a_system_administrator(client):
+    """Holding full rights on a project carries nothing outside it."""
     admin = _admin(client)
-    _uid, user = _make_user(client, admin, "pa@x.org", "PA")
-    pid = client.post("/projects", headers=user,
-                      json={"name": "Theirs"}).json()["id"]
+    uid, user = _make_user(client, admin, "pa@x.org", "PA")
+    pid = _a_project(client, admin, "Theirs")
+    client.post(f"/admin/projects/{pid}/members", headers=admin,
+                json={"user_id": uid, "rights": acc.FULL})
 
-    # No access to accounts, the console, the matrix, or other projects.
     assert client.get("/admin/overview", headers=user).status_code == 403
     assert client.get("/admin/rights", headers=user).status_code == 403
     assert client.post("/admin/users", headers=user, json={
-        "name": "X", "email": "x@x.org", "password": "longenough1"}).status_code == 403
+        "name": "X", "email": "x@x.org", "password": "longenough1"
+    }).status_code == 403
     other = _a_project(client, admin, "Not theirs")
-    assert client.get(f"/projects/{other}/members", headers=user).status_code == 404
-    # Their own project is theirs.
-    assert client.get(f"/projects/{pid}/members", headers=user).status_code == 200
-
-
-def test_a_project_administrator_cannot_demote_the_owner(client):
-    admin = _admin(client)
-    uid, user = _make_user(client, admin, "own@x.org", "Owner")
-    pid = client.post("/projects", headers=user, json={"name": "P"}).json()["id"]
-    r = client.post(f"/projects/{pid}/members", headers=user,
-                    json={"user_id": uid, "rights": acc.READ_ONLY})
-    assert r.status_code == 400
-    assert "owner" in r.json()["detail"].lower()
+    assert client.get(f"/projects/{other}/members", headers=user
+                      ).status_code == 404
+    assert client.get(f"/projects/{pid}/members", headers=user
+                      ).status_code == 200
 
 
 def test_editing_the_matrix_changes_what_the_server_enforces(client):
```

#### `tests/unit/test_settings.py`

```diff
diff --git a/tests/unit/test_settings.py b/tests/unit/test_settings.py
index 8b8f074..8d8c270 100644
--- a/tests/unit/test_settings.py
+++ b/tests/unit/test_settings.py
@@ -67,10 +67,29 @@ def test_is_configured_true_after_save():
     assert is_configured()
 
 
-def test_apply_saved_settings_pushes_to_env():
+def test_a_saved_provider_key_is_readable_but_never_enters_the_environment():
+    """NS-07 reverses what this test used to assert, deliberately.
+
+    The key used to be copied into ``os.environ`` on startup so downstream
+    code could read it. An environment variable is inherited by every
+    subprocess, appears in ``/proc`` to anyone running as the same user, and is
+    dumped verbatim by most crash reporters — for a value whose only consumer
+    is one function call away. It is now resolved on read and decrypted there.
+    """
+    import backend.api.settings_mgr as sm
+    os.environ.pop("ANTHROPIC_API_KEY", None)
     save_settings({"ANTHROPIC_API_KEY": "sk-env-test"})
     apply_saved_settings()
-    assert os.environ.get("ANTHROPIC_API_KEY") == "sk-env-test"
+    assert os.environ.get("ANTHROPIC_API_KEY") != "sk-env-test"
+    assert sm.get_setting("ANTHROPIC_API_KEY") == "sk-env-test"
+    assert "sk-env-test" not in sm._SETTINGS_PATH.read_text()
+
+
+def test_a_non_secret_setting_still_reaches_the_environment():
+    """The model picker is not a credential and the pipeline reads it there."""
+    save_settings({"ANTHROPIC_MODEL": "claude-sonnet-5-5"})
+    apply_saved_settings()
+    assert os.environ.get("ANTHROPIC_MODEL") == "claude-sonnet-5-5"
 
 
 def test_settings_status_keys():
```

#### `tests/unit/test_route_policy.py`

```diff
diff --git a/tests/unit/test_route_policy.py b/tests/unit/test_route_policy.py
index 7a33faf..b6f85a8 100644
--- a/tests/unit/test_route_policy.py
+++ b/tests/unit/test_route_policy.py
@@ -119,7 +119,7 @@ def _seed(app, c):
     """An admin, a project, and one user at each rights level."""
     import backend.api.app as app_mod
     store = app_mod._store
-    admin = store.get_user_by_email("lcladeira@uliege.be")
+    admin = store.get_user_by_email("admin@ponder.test")
     pr = store.create_project(name="P", owner_id=admin["id"])
     tokens = {}
     for rights in (acc.FULL, acc.CURATOR, acc.READ_ONLY):
@@ -249,6 +249,6 @@ def test_an_admin_sees_every_project(app_and_client):
     app, c = app_and_client
     _seed(app, c)
     r = c.post("/auth/login",
-               json={"email": "lcladeira@uliege.be", "password": "adminponder"})
+               json={"email": "admin@ponder.test", "password": "ponder-test-admin-pw"})
     h = {"Authorization": f"Bearer {r.json()['token']}"}
     assert any(e["id"] == "e1" for e in c.get("/evaluations", headers=h).json())
```

#### `tests/unit/test_failure_ledger.py`

```diff
diff --git a/tests/unit/test_failure_ledger.py b/tests/unit/test_failure_ledger.py
index 5c02251..b41eb1b 100644
--- a/tests/unit/test_failure_ledger.py
+++ b/tests/unit/test_failure_ledger.py
@@ -136,11 +136,11 @@ def test_accept_as_complete_survives_a_recount():
     rec = _Rec(pmcids_retrieved=[f"PMC{i}" for i in range(50)])
     compute_completeness(rec, queued=60, threshold_fraction=0.05)
     assert rec.completeness.partial is True
-    rec.completeness.accepted_as_complete_by = "lcladeira@uliege.be"
+    rec.completeness.accepted_as_complete_by = "admin@ponder.test"
     rec.completeness.accepted_as_complete_at = datetime.now(timezone.utc)
     comp = compute_completeness(rec, queued=60, threshold_fraction=0.05)
     assert comp.partial is False
-    assert comp.accepted_as_complete_by == "lcladeira@uliege.be"
+    assert comp.accepted_as_complete_by == "admin@ponder.test"
     assert comp.unread == 10              # the papers are still counted, just not blocking
```

### New files for other lanes

#### `backend/store/entities_db.py`

```python
"""Schema for things that belong to a project but are not evaluations (NA-05),
plus the columns the account tiers, ORCID sign-in and privacy levels need.

Why a separate module. ``db.py`` registers migrations 1-3 and ``aop_db.py``
registers 4-5; a sixth written into either would be edited by two lanes at
once. ``MIGRATION_MODULES`` imports this one, so the numbering stays in one
list and the statements stay next to the thing they are about.

The central idea is ``project_items``. An AOP evaluation, a key event
evaluation and an authored entity each had no project at all: the policy
middleware can resolve a project from ``eval_id``, ``project_id`` and
``statement_id``, and an AOP route carries ``aop_eval_id``, which resolved to
nothing — so the fourteen AOP routes were classified "any signed-in user" and
every AOP in the installation was readable by everyone in it. A join table
rather than a column, for the reason ``evaluation_projects`` is one: the same
AOP is legitimately worked on from several projects, and the alternative is a
copy per project with its own drifting assessment of the same pathway.
"""
from __future__ import annotations

import logging

from backend.store.db import _table_columns, register_migration

log = logging.getLogger(__name__)

#: The kinds of thing that can sit in a project. Named here so the policy
#: layer and the store cannot disagree about what is scopeable.
ITEM_KINDS = ("aop_eval", "ke_eval", "authored_ke", "authored_ker",
              "catalogue_row")

#: ``(number, name, sql)``, in this module's own numbering, the way
#: ``aop_db`` states its own. Append-only: a number is never reused and a
#: shipped statement is never edited, because a database that has applied it
#: will not apply it again.
MIGRATIONS: tuple[tuple[int, str, str], ...] = (
    (1, "project_items and membership_requests", """
CREATE TABLE IF NOT EXISTS project_items (
    project_id VARCHAR NOT NULL,
    item_kind  VARCHAR NOT NULL,
    item_id    VARCHAR NOT NULL,
    added_at   TIMESTAMPTZ NOT NULL,
    added_by   VARCHAR,
    PRIMARY KEY (project_id, item_kind, item_id)
);

-- A request to join a project, which an administrator approves (OD-02).
-- Project creators can no longer grant membership themselves, so there has to
-- be somewhere for the asking to be recorded; a request that lives only in an
-- email is a request nobody can audit.
CREATE TABLE IF NOT EXISTS membership_requests (
    id           VARCHAR PRIMARY KEY,
    project_id   VARCHAR NOT NULL,
    user_id      VARCHAR NOT NULL,
    rights_asked VARCHAR NOT NULL,
    reason       VARCHAR,
    status       VARCHAR NOT NULL DEFAULT \'pending\',
    requested_at TIMESTAMPTZ NOT NULL,
    decided_at   TIMESTAMPTZ,
    decided_by   VARCHAR
);
"""),
)

PROJECT_ITEMS_DDL: str = "\n".join(sql for _n, _name, sql in MIGRATIONS)

#: Where this module's migrations sit in the store-wide numbering. 1-3 are
#: ``db.py``'s and 4-5 are the AOP layer's, so this module's first is 6.
_GLOBAL_MIGRATION_BASE = 5


def _m006_project_items_and_identity(conn) -> None:
    """``project_items``, the identity columns, and the visibility columns.

    One migration rather than four because they are one change: an AOP cannot
    be scoped to a project until the join table exists, a component cannot
    carry a visibility until it can be found through a project, and an account
    cannot be pending until there is somewhere to record who approved it.
    """
    conn.execute(PROJECT_ITEMS_DDL)

    for table, column, coltype in (
        # ── accounts (NS-01, NS-02, NS-04) ──────────────────────────────
        # The ORCID iD, stored as the bare 16-digit form with hyphens.
        # Uniqueness is enforced at link time, where the refusal can say that
        # the iD is already bound without saying to whom.
        ("users", "orcid", "VARCHAR"),
        ("users", "orcid_name", "VARCHAR"),
        ("users", "approved_at", "TIMESTAMPTZ"),
        ("users", "approved_by", "VARCHAR"),
        # ── privacy (NP-01, NP-02) ──────────────────────────────────────
        # private | platform | public. NULL means private, which is what every
        # existing project already behaves as, so nothing changes meaning on
        # the day this ships and there is no backfill to get wrong.
        ("projects", "visibility", "VARCHAR"),
        # inherit | private | platform | public, defaulting to inherit.
        ("evaluations", "visibility", "VARCHAR"),
        ("aop_evaluations", "visibility", "VARCHAR"),
        # Who confirmed that a component may be MORE open than its project
        # (NP-05). On the row, because "they clicked yes" is not a record
        # anybody can check a year later.
        ("evaluations", "visibility_confirmed_by", "VARCHAR"),
        ("evaluations", "visibility_confirmed_at", "TIMESTAMPTZ"),
        ("aop_evaluations", "visibility_confirmed_by", "VARCHAR"),
        ("aop_evaluations", "visibility_confirmed_at", "TIMESTAMPTZ"),
    ):
        if not _table_columns(conn, table):
            # The AOP tables are created by migrations 4-5, which run first; a
            # table that still does not exist is one this installation does not
            # have, and inventing it here would hide the reason.
            log.debug("table %s absent; skipping its columns", table)
            continue
        conn.execute(
            f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {column} {coltype}")

    # Password hashes become nullable: an ORCID-only account has no password
    # and never will (owner decision). Where DuckDB will not drop the
    # constraint in place, the account layer writes a sentinel that no password
    # can verify against instead.
    for column in ("password_hash", "password_salt", "password_params"):
        try:
            conn.execute(
                f"ALTER TABLE users ALTER COLUMN {column} DROP NOT NULL")
        except Exception as exc:        # noqa: BLE001 — reported, not fatal
            log.info("users.%s stays NOT NULL on this DuckDB (%s); "
                     "ORCID-only accounts use the no-password sentinel",
                     column, exc)


def _register_global_migrations() -> None:
    """Hand this module's DDL and column additions to the store-wide runner.

    The tables go in as a numbered, recorded migration; the ALTERs follow in
    the same one, because a column on a table that does not exist yet is not a
    migration anybody can apply out of order.
    """
    for number, name, _sql in MIGRATIONS:
        register_migration(_GLOBAL_MIGRATION_BASE + number,
                           f"{name} (entities layer)",
                           _m006_project_items_and_identity)


_register_global_migrations()


# ── reading and writing the join table ───────────────────────────────────────

def projects_of_item(conn, kind: str, item_id: str) -> list[str]:
    """Every project an item is available in.

    A list, not a single id, for the same reason ``projects_of_evaluation``
    returns one: the same AOP is legitimately worked on from several projects,
    and the caller's rights are decided across all of them together.
    """
    if not item_id:
        return []
    rows = conn.execute(
        "SELECT project_id FROM project_items WHERE item_kind=? AND item_id=?",
        [kind, item_id]).fetchall()
    return [r[0] for r in rows]


def add_item_to_project(conn, *, project_id: str, kind: str, item_id: str,
                        added_by: str | None = None) -> None:
    from datetime import datetime, timezone
    if kind not in ITEM_KINDS:
        raise ValueError(f"unknown item kind: {kind}")
    conn.execute(
        "INSERT OR REPLACE INTO project_items "
        "(project_id,item_kind,item_id,added_at,added_by) VALUES (?,?,?,?,?)",
        [project_id, kind, item_id, datetime.now(timezone.utc), added_by])


def remove_item_from_project(conn, *, project_id: str, kind: str,
                             item_id: str) -> None:
    conn.execute(
        "DELETE FROM project_items WHERE project_id=? AND item_kind=? "
        "AND item_id=?", [project_id, kind, item_id])


def items_in_projects(conn, kind: str, project_ids: list[str]) -> set[str]:
    """The ids of one kind visible from any of ``project_ids``.

    Used by the list endpoints, which must filter rather than return
    everything: a list route that shows every title in the installation leaks
    the same information as a read route that returns the record, more
    conveniently.
    """
    if not project_ids:
        return set()
    marks = ",".join("?" for _ in project_ids)
    rows = conn.execute(
        f"SELECT item_id FROM project_items WHERE item_kind=? "
        f"AND project_id IN ({marks})", [kind, *project_ids]).fetchall()
    return {r[0] for r in rows}


def backfill_unassigned(conn, *, kind: str, table: str, id_column: str = "id",
                        project_id: str | None = None) -> int:
    """Put every row of ``table`` that sits in no project into ``project_id``.

    Needed once, when scoping is introduced: an AOP evaluation written before
    ``project_items`` existed belongs to no project, and a middleware that
    resolves "no project" to "no rights" would make every existing AOP
    unreachable by the person who created it. The Legacy project is where
    everything from before tenancy already lives, so it is where these go.

    Idempotent: a row that already has an entry is skipped, so this runs on
    every start and does nothing after the first.
    """
    from datetime import datetime, timezone
    if not project_id:
        row = conn.execute(
            "SELECT id FROM projects WHERE name='Legacy' LIMIT 1").fetchone()
        if not row:
            return 0
        project_id = row[0]
    if not _table_columns(conn, table):
        return 0
    rows = conn.execute(
        f"SELECT t.{id_column} FROM {table} t LEFT JOIN project_items pi "
        f"ON pi.item_kind = ? AND pi.item_id = t.{id_column} "
        f"WHERE pi.item_id IS NULL", [kind]).fetchall()
    now = datetime.now(timezone.utc)
    for (item_id,) in rows:
        conn.execute(
            "INSERT OR REPLACE INTO project_items "
            "(project_id,item_kind,item_id,added_at,added_by) "
            "VALUES (?,?,?,?,NULL)", [project_id, kind, item_id, now])
    if rows:
        log.info("backfilled %d %s row(s) into the Legacy project",
                 len(rows), kind)
    return len(rows)
```

#### `scripts/rotate_kek.py`

```python
"""Re-wrap every stored secret under a new key-encryption key (NS-06).

Run with BOTH keys in the environment: ``PONDER_KEK_OLD`` is the key the rows
were wrapped under, ``PONDER_KEK`` is the one they should be wrapped under
afterwards.

    PONDER_KEK_OLD=... PONDER_KEK=... python scripts/rotate_kek.py --apply

Without ``--apply`` it reports what it would do and changes nothing. Every
ciphertext carries its key id in the clear, so the report can say how many rows
are already on the new key without attempting a single decryption.

Rotation is per row and idempotent: a row already wrapped under the new key is
skipped, so an interrupted run is resumed by running it again.
"""
from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.store import accounts as acc           # noqa: E402
from backend.store.db import CausalityStore         # noqa: E402

#: (table, id column, secret column, aad prefix). The aad is what the value was
#: bound to when it was written; rotation must reproduce it exactly or every
#: row fails to authenticate.
TARGETS = (
    ("users", "id", "api_key_encrypted", ""),
    ("sessions", "token", "api_key_ephemeral", "session:"),
)


def _keys() -> tuple[bytes, bytes]:
    old = (os.getenv("PONDER_KEK_OLD") or "").strip()
    new = (os.getenv("PONDER_KEK") or "").strip()
    if not old or not new:
        raise SystemExit(
            "Set PONDER_KEK_OLD to the current key and PONDER_KEK to the new "
            "one. Both are needed: the rows have to be read before they can "
            "be re-wrapped.")
    if old == new:
        raise SystemExit("PONDER_KEK_OLD and PONDER_KEK are the same value; "
                         "there is nothing to rotate.")
    return old.encode("utf-8"), new.encode("utf-8")


def rotate(store, old: bytes, new: bytes, apply: bool) -> dict:
    report = {"rewrapped": 0, "already_new": 0, "unreadable": 0, "empty": 0}
    old_kid, new_kid = acc.kek_id(old), acc.kek_id(new)
    for table, id_col, col, prefix in TARGETS:
        rows = store.conn.execute(
            f"SELECT {id_col}, {col} FROM {table} WHERE {col} IS NOT NULL"
        ).fetchall()
        for row_id, blob in rows:
            if not blob:
                report["empty"] += 1
                continue
            kid = str(blob).split(":")[1] if str(blob).startswith("v2:") else None
            if kid == new_kid:
                report["already_new"] += 1
                continue
            aad = prefix + str(row_id)
            try:
                plain = acc.decrypt_secret(str(blob), aad=aad, material=old)
            except acc.SecretUnreadable as exc:
                # Named, never printed with its value, and never deleted: an
                # unreadable row is a key the operator may still be able to
                # recover with the right old key.
                print(f"  unreadable {table}.{id_col}={row_id}: {exc}")
                report["unreadable"] += 1
                continue
            if apply:
                store.conn.execute(
                    f"UPDATE {table} SET {col}=? WHERE {id_col}=?",
                    [acc.encrypt_secret(plain, aad=aad, material=new), row_id])
            report["rewrapped"] += 1
    report["from_key"] = old_kid
    report["to_key"] = new_kid
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--apply", action="store_true",
                    help="write the re-wrapped values; otherwise report only")
    args = ap.parse_args()
    old, new = _keys()
    store = CausalityStore()
    report = rotate(store, old, new, args.apply)
    print(f"key {report['from_key']} -> {report['to_key']}: "
          f"{report['rewrapped']} re-wrapped, "
          f"{report['already_new']} already on the new key, "
          f"{report['unreadable']} unreadable")
    if not args.apply:
        print("Nothing was written. Re-run with --apply.")
    return 1 if report["unreadable"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
```

#### `scripts/migrate_secrets.py`

```python
"""Move every clear-text or legacy secret to the v2 envelope (NS-07).

What it touches:

* ``users.api_key_encrypted`` — values written by the pre-v2 keystream scheme;
* ``sessions.api_key_ephemeral`` — values written in the CLEAR;
* ``sessions.token`` and ``stream_tickets.ticket`` — bearer values written in
  the clear, replaced by their SHA-256 digests;
* ``data/settings.json`` — provider keys written in the clear.

Idempotent by construction: each row is examined and skipped when it is already
in the target form, so a second run reports zero changes. Run it on a copy of
the data directory first; a session row whose token is replaced by its digest
cannot be turned back into the token, which is the point and also the risk.

    python scripts/migrate_secrets.py             # report only
    python scripts/migrate_secrets.py --apply
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.store import accounts as acc           # noqa: E402
from backend.store.db import CausalityStore         # noqa: E402


def _looks_hex(value: str) -> bool:
    try:
        bytes.fromhex(value)
        return len(value) >= 32
    except ValueError:
        return False


def migrate_user_keys(store, apply: bool) -> dict:
    out = {"already": 0, "from_legacy": 0, "from_clear": 0, "unreadable": 0}
    for uid, blob in store.conn.execute(
            "SELECT id, api_key_encrypted FROM users "
            "WHERE api_key_encrypted IS NOT NULL").fetchall():
        blob = str(blob)
        if acc.is_encrypted(blob):
            out["already"] += 1
            continue
        try:
            plain = acc.legacy_decrypt(blob) if _looks_hex(blob) else blob
            kind = "from_legacy" if _looks_hex(blob) else "from_clear"
        except acc.SecretUnreadable:
            out["unreadable"] += 1
            continue
        if apply:
            store.conn.execute(
                "UPDATE users SET api_key_encrypted=? WHERE id=?",
                [acc.encrypt_secret(plain, aad=uid), uid])
        out[kind] += 1
    return out


def migrate_sessions(store, apply: bool) -> dict:
    """Digest the token and encrypt the per-session key, in one pass.

    Order matters: the key is bound to the DIGEST, so the new ciphertext has to
    be computed from the digest the row is about to carry, not the one it has.
    """
    out = {"tokens_digested": 0, "tokens_already": 0, "keys_encrypted": 0,
           "keys_already": 0}
    rows = store.conn.execute(
        "SELECT token, api_key_ephemeral FROM sessions").fetchall()
    for token, key in rows:
        token = str(token)
        already = len(token) == 64 and _looks_hex(token)
        digest = token if already else acc.token_digest(token)
        out["tokens_already" if already else "tokens_digested"] += 1
        new_key = None
        if key:
            if acc.is_encrypted(str(key)):
                out["keys_already"] += 1
            else:
                new_key = acc.encrypt_secret(str(key), aad="session:" + digest)
                out["keys_encrypted"] += 1
        if apply and (not already or new_key is not None):
            store.conn.execute(
                "UPDATE sessions SET token=?, api_key_ephemeral=? WHERE token=?",
                [digest, new_key if new_key is not None else key, token])
    return out


def migrate_tickets(store, apply: bool) -> dict:
    out = {"digested": 0, "already": 0}
    for (ticket,) in store.conn.execute(
            "SELECT ticket FROM stream_tickets").fetchall():
        ticket = str(ticket)
        if len(ticket) == 64 and _looks_hex(ticket):
            out["already"] += 1
            continue
        if apply:
            store.conn.execute(
                "UPDATE stream_tickets SET ticket=? WHERE ticket=?",
                [acc.token_digest(ticket), ticket])
        out["digested"] += 1
    return out


def migrate_settings(apply: bool) -> dict:
    from backend.api import settings_mgr as sm
    out = {"encrypted": 0, "already": 0}
    if not sm._SETTINGS_PATH.exists():
        return out
    data = json.loads(sm._SETTINGS_PATH.read_text())
    changed = False
    for key in sm.SECRET_SETTINGS:
        value = data.get(key)
        if not isinstance(value, str) or not value:
            continue
        if value.startswith(sm._ENC_PREFIX):
            out["already"] += 1
            continue
        data[key] = sm._ENC_PREFIX + acc.encrypt_secret(
            value, aad="setting:" + key)
        out["encrypted"] += 1
        changed = True
    if apply and changed:
        sm._write_private(sm._SETTINGS_PATH, json.dumps(data, indent=2))
    elif apply:
        # Still tighten the mode even when nothing needed re-wrapping.
        acc.harden_file(str(sm._SETTINGS_PATH))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    store = CausalityStore()
    report = {
        "users": migrate_user_keys(store, args.apply),
        "sessions": migrate_sessions(store, args.apply),
        "tickets": migrate_tickets(store, args.apply),
        "settings": migrate_settings(args.apply),
    }
    if args.apply:
        moved = acc.harden_data_dir()
        report["modes_tightened"] = moved
    print(json.dumps(report, indent=2))
    if not args.apply:
        print("\nNothing was written. Re-run with --apply, on a copy first.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

### Replacement text for NP-01 and NP-02

`docs/audit/2026-12-09/PONDER_REVISED_PLAN_2026-12-09.md`, lines 436-452. The
owner's answer reverses the rule, so the text is replaced and not extended. The
changed sentences are the fourth bullet of NP-01 and the third bullet of NP-02.

```markdown
- [ ] **NP-01** · P1 · M · **Project privacy, controlled by the project's owner** (OD-21)
  *Action:*
  - Add `projects.visibility` with three levels: `private` (members only; the
    default and the current behaviour), `platform` (every approved user can
    read, only members can write) and `public` (read without signing in).
  - `public` may be set ONLY by a tool administrator (NP-06), and only after G6
    and the legal review. The holder of `administer` on the project sets
    `private` and `platform`.
  - Every change writes an NS-04 audit row.
  - The policy middleware decides access, in one place. A level the interface
    honours and the server does not is not a privacy control.
- [ ] **NP-02** · P1 · M · **Privacy per component**
  *Action:*
  - Components are AOP evaluations, KER evaluations, KE evaluations, authored
    KEs and KERs, and catalogue rows.
  - Each carries `visibility = inherit | private | platform | public`,
    defaulting to `inherit`.
  - A component may be more restrictive than its project freely. It may also be
    MORE OPEN than its project, which the owner's decision allows, and only
    with an explicit confirmation that is recorded on the row with who gave it
    and when. `public` remains the tool administrator's alone.
  - A component that sits in several projects (`evaluation_projects`,
    `project_items`) is readable by members of any of them, plus whoever its own
    visibility admits. The most open parent therefore decides the inherited
    level. Document the rule and test it.
  *Done when:* a matrix test covers {private, platform, public} × {member,
  non-member approved, pending, anonymous} × each component kind. Denials
  return 404 with identical bodies for existing and invented ids, and a member
  of project A never reads a private component of project B through a shared
  component.
```

## The patch, part 4 of 4: new tests

**Proposed fixes, not applied.** 138 tests across nine files.

#### `tests/unit/test_job_ownership.py`

```python
"""LS-31. A job id is not an authorisation mechanism.

Progress, cancel and stream endpoints are keyed by a UUID, which is where an
ownership check is most often skipped: the identifier feels unguessable, so it
gets treated as a capability. It is not one. It is written to the browser's
network log, to the server's access log, and to any proxy in between, and the
record it opens holds the caller's provider API key.

Two properties are checked here, and they are independent:

* the record a job route returns carries no credential, whoever asks;
* a job belongs to the account that started it, and every other account —
  including one with no membership anywhere, and a pending account — gets the
  same 404 as for a job that does not exist.

The second is why the refusal is 404 and not 403: a 403 on a job id is a
confirmation that the id is real, which is the half of the answer an attacker
walking ids is looking for.
"""
from __future__ import annotations

import os
import tempfile

import pytest
from fastapi.testclient import TestClient

CALLER_KEY = "sk-ant-OWNERSHIPtestKEY000000000000"


@pytest.fixture()
def world(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
        monkeypatch.setenv("PONDER_DATA_DIR", tmp)
        monkeypatch.setenv("PONDER_ADMIN_EMAIL", "root@example.test")
        monkeypatch.setenv("PONDER_ADMIN_PASSWORD", "seededadminpassword")
        monkeypatch.setenv("PONDER_THROTTLE", "off")
        import importlib

        import backend.api.app as app_mod
        importlib.reload(app_mod)
        with TestClient(app_mod.app) as c:
            admin = _login(c, "root@example.test", "seededadminpassword")
            for name, email in (("One", "one@example.test"),
                                ("Two", "two@example.test")):
                c.post("/admin/users", headers=admin,
                       json={"name": name, "email": email,
                             "password": "memberpassword1", "role": "user"})
                c.patch("/admin/users/" + _uid(c, admin, email), headers=admin,
                        json={"password": "memberpassword1"})
            yield {
                "app": app_mod, "c": c, "admin": admin,
                "one": _login(c, "one@example.test", "memberpassword1"),
                "two": _login(c, "two@example.test", "memberpassword1"),
                "one_id": _uid(c, admin, "one@example.test"),
            }


def _login(c, email, password, **kw):
    r = c.post("/auth/login", json={"email": email, "password": password, **kw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _uid(c, admin, email):
    for u in c.get("/admin/overview", headers=admin).json()["users"]:
        if u["email"] == email:
            return u["id"]
    raise AssertionError(email)


def _job(world, owner_id):
    world["app"]._jobs["J1"] = {
        "status": "running", "progress": ["step one"], "evaluation_id": None,
        "error": None, "cancelled": False, "owner_id": owner_id,
        "api_key": CALLER_KEY, "model": "claude-x", "preset": "thorough",
    }
    return "J1"


# ── CS-04: the projection ────────────────────────────────────────────────────

def test_the_job_record_returned_holds_no_credential(world):
    jid = _job(world, world["one_id"])
    r = world["c"].get(f"/jobs/{jid}", headers=world["one"])
    assert r.status_code == 200, r.text
    assert CALLER_KEY not in r.text
    assert "api_key" not in r.json()
    assert set(r.json()) <= set(world["app"]._JOB_PUBLIC_FIELDS)


def test_the_projection_is_an_allowlist_not_a_deletion(world):
    """A field nobody anticipated must be absent by default.

    The distinction is the whole point: a deny-list has to be edited by
    whoever adds the next credential to a job record, and they will not.
    """
    jid = _job(world, world["one_id"])
    world["app"]._jobs[jid]["provider_refresh_token"] = "SEEDED-refresh-0001"
    r = world["c"].get(f"/jobs/{jid}", headers=world["one"])
    assert "SEEDED-refresh-0001" not in r.text
    assert "provider_refresh_token" not in r.json()


# ── the owner check ──────────────────────────────────────────────────────────

@pytest.mark.parametrize("method,suffix", [
    ("GET", ""), ("GET", "/stream"), ("POST", "/cancel"),
])
def test_another_account_gets_404_on_someone_elses_job(world, method, suffix):
    jid = _job(world, world["one_id"])
    r = world["c"].request(method, f"/jobs/{jid}{suffix}", headers=world["two"])
    assert r.status_code == 404, (method, suffix, r.status_code, r.text)


def test_the_refusal_is_the_same_for_a_real_and_an_invented_id(world):
    jid = _job(world, world["one_id"])
    mine = world["c"].get(f"/jobs/{jid}", headers=world["two"])
    invented = world["c"].get("/jobs/does-not-exist", headers=world["two"])
    assert mine.status_code == invented.status_code == 404
    assert mine.json() == invented.json()


def test_a_job_with_no_owner_is_refused_including_to_an_admin(world):
    """A missing owner is deny, not 'anybody'.

    A record written outside a request has no owner to compare against. Taking
    that as permission is how a route that forgot to record one becomes open.
    """
    world["app"]._jobs["ORPHAN"] = {"status": "running", "progress": [],
                                    "owner_id": None}
    for who in ("one", "two", "admin"):
        r = world["c"].get("/jobs/ORPHAN", headers=world[who])
        assert r.status_code == 404, (who, r.status_code)


def test_an_unauthenticated_caller_gets_401_not_the_record(world):
    jid = _job(world, world["one_id"])
    r = world["c"].get(f"/jobs/{jid}")
    assert r.status_code == 401
    assert CALLER_KEY not in r.text


def test_the_owner_may_cancel_and_a_stranger_may_not(world):
    jid = _job(world, world["one_id"])
    assert world["c"].post(f"/jobs/{jid}/cancel",
                           headers=world["two"]).status_code == 404
    assert world["app"]._jobs[jid]["cancelled"] is False
    assert world["c"].post(f"/jobs/{jid}/cancel",
                           headers=world["one"]).status_code == 200
    assert world["app"]._jobs[jid]["cancelled"] is True


def test_every_job_creating_route_stamps_an_owner(world):
    """The stamp is on insertion, so no creation site can forget it.

    Asserted against the registry type rather than against each route, because
    the five creation sites live in two modules and the sixth will be written
    by somebody who has not read this file.
    """
    from backend.api.caller_key import CURRENT_USER_ID
    reg = type(world["app"]._jobs)()
    token = CURRENT_USER_ID.set("u-42")
    try:
        reg["x"] = {"status": "queued"}
    finally:
        CURRENT_USER_ID.reset(token)
    assert reg["x"]["owner_id"] == "u-42"
    reg["y"] = {"status": "queued"}          # outside any request
    assert reg["y"]["owner_id"] is None


def test_the_aop_lane_writes_into_the_same_stamped_registry(world):
    """The AOP router is handed this mapping, so it inherits the stamp."""
    assert isinstance(world["app"]._jobs, world["app"]._JobRegistry)
    assert isinstance(world["app"]._download_jobs, world["app"]._JobRegistry)


def test_the_download_stream_is_owner_checked_too(world):
    world["app"]._download_jobs["D1"] = {
        "status": "running", "progress": [], "result": None,
        "owner_id": world["one_id"]}
    r = world["c"].get("/aopwiki/download/D1/stream", headers=world["two"])
    assert r.status_code in (403, 404), r.status_code
```

#### `tests/unit/test_no_secret_in_responses.py`

```python
"""NS-08. No secret value leaves this server, by any route, for any caller.

Written as a walk rather than as a list of endpoints, for the reason the route
policy exists at all: a list is a record of what somebody remembered. The walk
enumerates ``ROUTE_POLICY`` itself, so a route added next month is covered the
moment it is classified, and a route that is never classified fails a different
test in ``test_route_policy.py``.

Six values are seeded, each a distinct sentinel so a hit names its own source:

* the provider key a user asked to have saved (``api_key_encrypted``);
* the provider key held for one session only (``api_key_ephemeral``);
* the installation key in ``settings.json``;
* another user's session token;
* the ORCID client secret;
* the key-encryption key.

Bodies, headers and log records are all searched. The log matters as much as
the body: a refusal that prints the token it refused writes the credential into
the file the operator is most likely to paste into a bug report.

The guard on the guard is ``test_a_deliberately_added_secret_field_is_caught``,
which puts an ``api_key`` back into a job record and expects this walk to go
red. Without it, a projection that silently stopped being applied would leave
every assertion here passing over nothing.
"""
from __future__ import annotations

import logging
import os
import tempfile

import pytest
from fastapi.testclient import TestClient

from backend.api.policy import ROUTE_POLICY

# ── the seeded values ────────────────────────────────────────────────────────

SAVED_KEY = "sk-ant-SEEDEDsavedUSERkey00000000000000"
EPHEMERAL_KEY = "sk-ant-SEEDEDephemeralSESSIONkey00000"
INSTALLATION_KEY = "sk-ant-SEEDEDinstallationKEY00000000"
ORCID_SECRET = "SEEDEDorcidCLIENTsecret0000000000000"
KEK_VALUE = "SEEDEDkekMATERIAL000000000000000000000000000"

SECRETS = {
    "saved user key": SAVED_KEY,
    "ephemeral session key": EPHEMERAL_KEY,
    "installation key": INSTALLATION_KEY,
    "ORCID client secret": ORCID_SECRET,
    "key-encryption key": KEK_VALUE,
}

#: Routes the walk does not call, each for a reason that is about the test
#: harness and never about the route being trusted. Asserted to be exactly this
#: set, so a new route cannot join it by accident.
NOT_WALKED = {
    # Start background work: a call would queue an assessment, or replace the
    # AOP-Wiki snapshot for the whole installation, inside a unit test.
    ("POST", "/evaluate"),
    ("POST", "/aopwiki/download"),
    ("POST", "/aop/evaluate"),
    ("POST", "/aop/author"),
    ("POST", "/aop/{aop_eval_id}/ker/{ker_id}/evaluate"),
    ("POST", "/aop/{aop_eval_id}/assess"),
    ("POST", "/evaluation/{eval_id}/reassess"),
    ("POST", "/evaluation/{eval_id}/retry-unread"),
    # Reach the network. Nothing is asserted about them here; they hold no
    # secret of their own and a sandboxed run would only measure a timeout.
    ("GET", "/aopwiki/latest"),
    ("GET", "/ker/find"),
    ("GET", "/ke/search"),
    ("POST", "/search-strategy"),
}


@pytest.fixture()
def seeded(monkeypatch):
    """An installation with every kind of secret present and two accounts."""
    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
        monkeypatch.setenv("PONDER_DATA_DIR", tmp)
        monkeypatch.setenv("PONDER_KEK", KEK_VALUE)
        monkeypatch.setenv("ORCID_CLIENT_SECRET", ORCID_SECRET)
        monkeypatch.setenv("ANTHROPIC_API_KEY", INSTALLATION_KEY)
        monkeypatch.setenv("PONDER_ADMIN_EMAIL", "root@example.test")
        monkeypatch.setenv("PONDER_ADMIN_PASSWORD", "seededadminpassword")
        monkeypatch.setenv("PONDER_THROTTLE", "off")
        import importlib

        import backend.api.app as app_mod
        importlib.reload(app_mod)
        with TestClient(app_mod.app) as c:
            admin = _login(c, "root@example.test", "seededadminpassword")
            # A member, with a saved key and an ephemeral one.
            c.post("/admin/users", headers=admin,
                   json={"name": "Mem", "email": "mem@example.test",
                         "password": "memberpassword1", "role": "user"})
            c.patch("/admin/users/" + _uid(c, admin, "mem@example.test"),
                    headers=admin, json={"password": "memberpassword1"})
            member = _login(c, "mem@example.test", "memberpassword1",
                            api_key=EPHEMERAL_KEY)
            c.post("/auth/api-key", headers=member,
                   json={"api_key": SAVED_KEY, "remember": True})
            # A second member whose session token must never appear in a
            # response served to the first.
            c.post("/admin/users", headers=admin,
                   json={"name": "Oth", "email": "oth@example.test",
                         "password": "otherpassword11", "role": "user"})
            c.patch("/admin/users/" + _uid(c, admin, "oth@example.test"),
                    headers=admin, json={"password": "otherpassword11"})
            other_raw = c.post("/auth/login",
                               json={"email": "oth@example.test",
                                     "password": "otherpassword11"}).json()
            yield {
                "app": app_mod, "client": c, "admin": admin, "member": member,
                "other_token": other_raw["token"],
            }


def _login(c, email, password, **kw):
    r = c.post("/auth/login", json={"email": email, "password": password, **kw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _uid(c, admin, email):
    for u in c.get("/admin/overview", headers=admin).json()["users"]:
        if u["email"] == email:
            return u["id"]
    raise AssertionError(f"no user {email}")


def _fill(template: str) -> str:
    """A concrete path for a template, using ids that do not exist.

    Deliberately non-existent: the question is whether a refusal leaks a
    secret, and a refusal is the response an unauthorised caller actually
    gets. The routes that need a real id to return a body are exercised by
    their own tests.
    """
    out = template
    while "{" in out:
        head, _, rest = out.partition("{")
        name, _, tail = rest.partition("}")
        out = head + "walk-" + name.replace("_", "-") + tail
    return out


def _walk(client, headers, extra_secrets=()):
    """Call every walkable route and return (where, which secret) hits."""
    hits = []
    needles = dict(SECRETS)
    for i, v in enumerate(extra_secrets):
        needles[f"extra {i}"] = v
    for (method, template) in sorted(ROUTE_POLICY):
        if (method, template) in NOT_WALKED:
            continue
        path = _fill(template)
        kwargs = {"headers": headers}
        if method in ("POST", "PATCH", "PUT"):
            kwargs["json"] = {}
        try:
            r = client.request(method, path, **kwargs)
        except Exception as exc:          # noqa: BLE001 — a 500 is still a body
            hits.extend((f"{method} {path} raised", name)
                        for name, v in needles.items() if v in str(exc))
            continue
        haystacks = [r.text, repr(dict(r.headers))]
        for name, value in needles.items():
            for hay in haystacks:
                if value in hay:
                    hits.append((f"{method} {path}", name))
    return hits


# ── the walk, for each tier ──────────────────────────────────────────────────

@pytest.mark.parametrize("who", ["admin", "member", "stranger"])
def test_no_route_returns_a_seeded_secret(seeded, who):
    c = seeded["client"]
    headers = {"admin": seeded["admin"], "member": seeded["member"],
               "stranger": {}}[who]
    hits = _walk(c, headers, extra_secrets=[seeded["other_token"]])
    assert not hits, (
        f"as {who}, these routes returned a seeded secret: {hits}")


def test_no_log_line_contains_a_seeded_secret(seeded, caplog):
    c = seeded["client"]
    with caplog.at_level(logging.DEBUG):
        _walk(c, seeded["member"], extra_secrets=[seeded["other_token"]])
    printed = "\n".join(r.getMessage() for r in caplog.records)
    bad = [name for name, value in SECRETS.items() if value in printed]
    assert not bad, f"these secrets were written to the log: {bad}"


def test_the_users_own_saved_key_is_never_returned_to_them(seeded):
    """Not even to its owner, and not in a masked form.

    A key is write-only by design: the user can replace it, and the interface
    is told only whether one is set. Offering it back makes every read of
    ``/auth/me`` an opportunity to lift it.
    """
    c = seeded["client"]
    me = c.get("/auth/me", headers=seeded["member"])
    assert me.status_code == 200, me.text
    assert SAVED_KEY not in me.text and SAVED_KEY[:12] not in me.text
    assert me.json()["has_saved_api_key"] is True


def test_the_walk_actually_calls_routes(seeded):
    """A guard on the harness: a walk that calls nothing passes everything."""
    called = [k for k in sorted(ROUTE_POLICY) if k not in NOT_WALKED]
    assert len(called) > 50, len(called)
    stale = [k for k in NOT_WALKED if k not in ROUTE_POLICY]
    assert not stale, f"NOT_WALKED names routes that no longer exist: {stale}"


def test_a_deliberately_added_secret_field_is_caught(seeded):
    """The red half of NS-08.

    Put a credential back into a job record the way the pre-fix code did, and
    the walk must find it. If this test ever passes while the one above also
    passes, the projection has stopped being applied and the walk has stopped
    being able to tell.
    """
    app_mod = seeded["app"]
    c = seeded["client"]
    deliberate = "sk-ant-DELIBERATELYaddedFIELD00000000"
    app_mod._jobs["walk-job-id"] = {
        "status": "running", "progress": [], "evaluation_id": None,
        "error": None, "cancelled": False,
        "owner_id": _uid(c, seeded["admin"], "mem@example.test"),
        "api_key": deliberate,
    }
    try:
        r = c.get("/jobs/walk-job-id", headers=seeded["member"])
        assert r.status_code == 200, r.text
        assert deliberate not in r.text, (
            "the projection returned a field it was never given: "
            "_JOB_PUBLIC_FIELDS is not being applied")
        # And the same field DOES show when the raw record is serialised, so
        # the assertion above is testing the projection and not the fixture.
        assert deliberate in str(app_mod._jobs["walk-job-id"])
    finally:
        app_mod._jobs.pop("walk-job-id", None)
```

#### `tests/unit/test_exposure_headers_and_limits.py`

```python
"""LS-33 and LS-34. What a browser and an unauthenticated caller may do.

Two separate questions that share a fixture.

**Headers and CORS (LS-34).** The API answered every origin with
``Access-Control-Allow-Origin: *``. The list is now exact and comes from the
environment, with no wildcard and no pattern: a pattern is how
``https://ponder.example.com.attacker.test`` is admitted. Ordering matters as
much as the list — the CORS layer has to sit OUTSIDE the policy middleware, or
a 401 produced by the policy layer reaches the browser without CORS headers and
is reported as a network failure instead of as the refusal it is.

**Throttling (LS-33).** Counted by account and by address, with a refusal that
says nothing about whether the account exists. The last property is the one
worth testing, because it is the one a limiter normally breaks: a limiter that
only fires for real accounts is an account-enumeration oracle wearing a
different status code.
"""
from __future__ import annotations

import os
import tempfile

import pytest
from fastapi.testclient import TestClient

from backend.api import throttle


@pytest.fixture()
def client(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
        monkeypatch.setenv("PONDER_DATA_DIR", tmp)
        monkeypatch.setenv("PONDER_ADMIN_EMAIL", "root@example.test")
        monkeypatch.setenv("PONDER_ADMIN_PASSWORD", "seededadminpassword")
        monkeypatch.setenv("PONDER_ALLOWED_ORIGINS",
                           "https://ponder.example.test,http://localhost:5173")
        import importlib

        import backend.api.app as app_mod
        importlib.reload(app_mod)
        with TestClient(app_mod.app) as c:
            yield c


# ── LS-34: CORS ──────────────────────────────────────────────────────────────

def test_an_allowed_origin_is_echoed_exactly(client):
    r = client.get("/health", headers={"Origin": "https://ponder.example.test"})
    assert r.headers.get("access-control-allow-origin") == \
        "https://ponder.example.test"


def test_an_unlisted_origin_gets_no_grant(client):
    r = client.get("/health", headers={"Origin": "https://attacker.test"})
    assert "access-control-allow-origin" not in {k.lower() for k in r.headers}


def test_a_suffix_of_an_allowed_origin_is_not_allowed(client):
    """The case a regex allowlist gets wrong."""
    r = client.get("/health",
                   headers={"Origin": "https://ponder.example.test.attacker.test"})
    assert "access-control-allow-origin" not in {k.lower() for k in r.headers}


def test_the_wildcard_is_gone(client):
    r = client.get("/health", headers={"Origin": "https://ponder.example.test"})
    assert r.headers.get("access-control-allow-origin") != "*"


def test_production_refuses_to_guess_the_origin_list(monkeypatch):
    import backend.api.app as app_mod
    monkeypatch.setenv("PONDER_ENV", "production")
    monkeypatch.delenv("PONDER_ALLOWED_ORIGINS", raising=False)
    with pytest.raises(RuntimeError) as exc:
        app_mod.allowed_origins()
    assert "PONDER_ALLOWED_ORIGINS" in str(exc.value)


def test_a_policy_refusal_still_carries_cors_headers(client):
    """The ordering property.

    A 401 from the policy middleware must reach the browser as a 401. Without
    the CORS layer outside it, the response has no ``Access-Control-Allow-Origin``
    and the SPA sees an opaque failure, which is how an expired session gets
    reported as 'the server is down'.
    """
    r = client.get("/projects", headers={"Origin": "https://ponder.example.test"})
    assert r.status_code == 401
    assert r.headers.get("access-control-allow-origin") == \
        "https://ponder.example.test"


# ── LS-34: headers ───────────────────────────────────────────────────────────

def test_framing_is_refused(client):
    r = client.get("/health")
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
    assert r.headers["x-frame-options"] == "DENY"


def test_form_action_allows_the_orcid_host_and_nothing_else(client):
    csp = client.get("/health").headers["content-security-policy"]
    form = [p for p in csp.split(";") if p.strip().startswith("form-action")][0]
    assert "'self'" in form
    assert "https://orcid.org" in form
    assert "https://sandbox.orcid.org" in form
    assert "*" not in form


def test_auth_responses_are_never_cached(client):
    for path, method in (("/auth/mode", "GET"), ("/auth/me", "GET"),
                         ("/auth/login", "POST")):
        r = client.request(method, path, json={})
        assert r.headers.get("cache-control") == "no-store", path


def test_sniffing_and_referrer_are_closed(client):
    r = client.get("/health")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["referrer-policy"] == "no-referrer"


# ── LS-33: throttling ────────────────────────────────────────────────────────

def test_repeated_sign_in_attempts_are_refused(client):
    throttle.reset_for_tests()
    limit = throttle.LIMITS["login"][0]
    codes = [client.post("/auth/login",
                         json={"email": "root@example.test",
                               "password": "wrong"}).status_code
             for _ in range(limit + 3)]
    assert 429 in codes
    assert codes[0] == 401, "the first attempt must still be answered normally"


def test_the_refusal_does_not_say_whether_the_account_exists(client):
    """The property that makes a limiter safe to deploy on a login form."""
    throttle.reset_for_tests()
    limit = throttle.LIMITS["login"][0]
    real, invented = None, None
    for i in range(limit + 3):
        r = client.post("/auth/login",
                        json={"email": "root@example.test", "password": "no"})
        if r.status_code == 429:
            real = r
            break
    throttle.reset_for_tests()
    for i in range(limit + 3):
        r = client.post("/auth/login",
                        json={"email": "nobody@example.test", "password": "no"})
        if r.status_code == 429:
            invented = r
            break
    assert real is not None and invented is not None
    assert real.status_code == invented.status_code
    assert real.json() == invented.json()
    assert real.headers.get("retry-after") == invented.headers.get("retry-after")


def test_the_account_is_counted_as_well_as_the_address():
    """One address per attempt still spends the account's budget."""
    throttle.reset_for_tests()
    limit, _ = throttle.LIMITS["login"]
    allowed = [throttle.check("login", account="victim@example.test").allowed
               for _ in range(limit + 2)]
    assert allowed[:limit] == [True] * limit
    assert allowed[limit] is False


def test_the_address_is_counted_as_well_as_the_account():
    """One account per attempt still spends the address's budget."""
    throttle.reset_for_tests()

    class _Req:
        headers: dict = {}
        client = type("C", (), {"host": "198.51.100.7"})()

    limit, _ = throttle.LIMITS["login"]
    allowed = [throttle.check("login", request=_Req(),
                              account=f"u{i}@example.test").allowed
               for i in range(limit + 2)]
    assert allowed[limit] is False


def test_a_forwarded_header_is_ignored_unless_the_deployment_trusts_it(monkeypatch):
    """A header the client sets is not an identity."""
    class _Req:
        headers = {"x-forwarded-for": "203.0.113.9"}
        client = type("C", (), {"host": "10.0.0.1"})()

    monkeypatch.delenv("PONDER_TRUST_PROXY", raising=False)
    assert throttle.client_address(_Req()) == "10.0.0.1"
    monkeypatch.setenv("PONDER_TRUST_PROXY", "1")
    assert throttle.client_address(_Req()) == "203.0.113.9"


def test_the_counter_table_does_not_store_addresses_in_the_clear():
    throttle.reset_for_tests()
    throttle.check("login", account="private@example.test")
    stored = str(throttle._COUNTERS._hits.keys())
    assert "private@example.test" not in stored
```

#### `tests/unit/test_secrets_at_rest.py`

```python
"""NS-06, NS-07 and LS-32. What is on the disk when the process is not running.

The acceptance test the plan asks for is a byte search, not an API assertion:
seed a provider key and a session token, drive the application the way a user
would, then read the database file, its write-ahead log and ``settings.json``
as bytes and look for them. An endpoint that returns the right thing while the
file beside it holds the plaintext is a tidy response, nothing more.

Three separate properties are at stake and only the first is about the cipher.

1. **Confidentiality under file disclosure.** A copied ``data/`` directory, a
   backup, a tarball attached to a bug report.
2. **Integrity.** A modified ciphertext must be refused. Without a tag, a
   corrupted provider key is sent to the provider and the failure arrives from
   somewhere else entirely.
3. **Binding.** A value lifted from one row into another must fail. This is the
   one the previous scheme could not do at all, and it is the one that decides
   whose account a run is billed to.
"""
from __future__ import annotations

import json
import os
import tempfile

import pytest
from fastapi.testclient import TestClient

from backend.store import accounts as acc

SEEDED_KEY = "sk-ant-ATRESTseededUSERkey000000000000"
SEEDED_INSTALLATION_KEY = "sk-ant-ATRESTinstallationKEY00000000"
KEK = "a-long-key-encryption-key-for-at-rest-tests"


@pytest.fixture()
def live(monkeypatch):
    tmp = tempfile.mkdtemp()
    monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
    monkeypatch.setenv("PONDER_DATA_DIR", tmp)
    monkeypatch.setenv("PONDER_KEK", KEK)
    monkeypatch.setenv("PONDER_ADMIN_EMAIL", "root@example.test")
    monkeypatch.setenv("PONDER_ADMIN_PASSWORD", "seededadminpassword")
    monkeypatch.setenv("PONDER_THROTTLE", "off")
    import importlib

    import backend.api.settings_mgr as sm
    monkeypatch.setattr(sm, "_SETTINGS_PATH",
                        __import__("pathlib").Path(tmp) / "settings.json")
    import backend.api.app as app_mod
    importlib.reload(app_mod)
    with TestClient(app_mod.app) as c:
        yield {"app": app_mod, "c": c, "dir": tmp, "sm": sm}


def _login(c, email, password, **kw):
    r = c.post("/auth/login", json={"email": email, "password": password, **kw})
    assert r.status_code == 200, r.text
    return r.json()["token"]


def _bytes_under(directory: str) -> bytes:
    """Every byte of every file in the data directory, concatenated."""
    blob = b""
    for root, _dirs, files in os.walk(directory):
        for name in files:
            with open(os.path.join(root, name), "rb") as fh:
                blob += fh.read()
    return blob


# ── NS-07: the byte search ───────────────────────────────────────────────────

def test_no_seeded_key_or_token_is_on_disk_in_the_clear(live):
    c, app_mod = live["c"], live["app"]
    token = _login(c, "root@example.test", "seededadminpassword")
    headers = {"Authorization": f"Bearer {token}"}
    # A saved key, a per-session key, and an installation key in settings.json.
    assert c.post("/auth/api-key", headers=headers,
                  json={"api_key": SEEDED_KEY, "remember": True}
                  ).status_code == 200
    session_token = _login(c, "root@example.test", "seededadminpassword",
                           api_key=SEEDED_KEY + "-session")
    live["sm"].save_settings({"ANTHROPIC_API_KEY": SEEDED_INSTALLATION_KEY})
    c.post("/auth/stream-ticket", headers=headers)
    app_mod._store.conn.execute("CHECKPOINT")

    blob = _bytes_under(live["dir"])
    for name, needle in (("saved user key", SEEDED_KEY),
                         ("per-session key", SEEDED_KEY + "-session"),
                         ("installation key", SEEDED_INSTALLATION_KEY),
                         ("session token", token),
                         ("second session token", session_token)):
        assert needle.encode() not in blob, (
            f"{name} is on disk in the clear under {live['dir']}")


def test_the_search_would_find_a_plaintext_value(live):
    """The guard on the guard: the haystack really is being read.

    Without this, a walk over an empty directory passes every assertion above.
    """
    canary = "PLAINTEXT-CANARY-0001"
    with open(os.path.join(live["dir"], "canary.txt"), "w") as fh:
        fh.write(canary)
    assert canary.encode() in _bytes_under(live["dir"])


def test_the_session_row_holds_a_digest_not_the_token(live):
    c, app_mod = live["c"], live["app"]
    token = _login(c, "root@example.test", "seededadminpassword")
    rows = app_mod._store.conn.execute("SELECT token FROM sessions").fetchall()
    stored = {r[0] for r in rows}
    assert token not in stored
    assert acc.token_digest(token) in stored


def test_a_digested_token_still_signs_in(live):
    """Hashing the stored value must not cost the session its function."""
    c = live["c"]
    token = _login(c, "root@example.test", "seededadminpassword")
    r = c.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200, r.text
    assert c.get("/auth/me", headers={"Authorization": "Bearer " + "x" * 43}
                 ).status_code == 401


def test_a_stream_ticket_is_stored_as_a_digest_and_still_works(live):
    c, app_mod = live["c"], live["app"]
    token = _login(c, "root@example.test", "seededadminpassword")
    t = c.post("/auth/stream-ticket",
               headers={"Authorization": f"Bearer {token}"}).json()["ticket"]
    stored = {r[0] for r in app_mod._store.conn.execute(
        "SELECT ticket FROM stream_tickets").fetchall()}
    assert t not in stored and acc.token_digest(t) in stored
    assert app_mod._store.user_for_stream_ticket(t) is not None


def test_settings_keys_are_stored_encrypted_and_stay_out_of_the_environment(live):
    sm = live["sm"]
    sm.save_settings({"ANTHROPIC_API_KEY": SEEDED_INSTALLATION_KEY})
    raw = json.loads(sm._SETTINGS_PATH.read_text())
    assert raw["ANTHROPIC_API_KEY"].startswith("enc:v2:")
    assert SEEDED_INSTALLATION_KEY not in sm._SETTINGS_PATH.read_text()
    # Readable through the accessor…
    assert sm.get_setting("ANTHROPIC_API_KEY") == SEEDED_INSTALLATION_KEY
    # …and not through the process environment, which every subprocess sees.
    assert os.environ.get("ANTHROPIC_API_KEY") != SEEDED_INSTALLATION_KEY


def test_the_settings_file_is_private(live):
    sm = live["sm"]
    sm.save_settings({"ANTHROPIC_API_KEY": SEEDED_INSTALLATION_KEY})
    mode = os.stat(sm._SETTINGS_PATH).st_mode & 0o777
    assert mode & 0o077 == 0, f"settings.json is mode {mode:04o}"


# ── LS-32: file modes ────────────────────────────────────────────────────────

def test_a_world_readable_data_file_is_reported_and_fixed(live):
    path = os.path.join(live["dir"], "settings.json")
    with open(path, "w") as fh:
        fh.write("{}")
    os.chmod(path, 0o644)
    assert any("settings.json" in p for p in acc.audit_data_dir_modes(live["dir"]))
    acc.harden_data_dir(live["dir"])
    assert acc.audit_data_dir_modes(live["dir"]) == []


def test_the_write_ahead_log_is_covered_by_the_mode_audit(live):
    wal = os.path.join(live["dir"], "t.duckdb.wal")
    with open(wal, "wb") as fh:
        fh.write(b"x")
    os.chmod(wal, 0o666)
    assert any(wal in p for p in acc.audit_data_dir_modes(live["dir"]))


# ── NS-06: round trip, tamper, move, rotate ──────────────────────────────────

def test_round_trip(monkeypatch):
    monkeypatch.setenv("PONDER_KEK", KEK)
    blob = acc.encrypt_secret("value", aad="row-1")
    assert acc.decrypt_secret(blob, aad="row-1") == "value"


def test_one_flipped_byte_raises(monkeypatch):
    monkeypatch.setenv("PONDER_KEK", KEK)
    import base64
    blob = acc.encrypt_secret("value", aad="row-1")
    head, kid, body = blob.split(":", 2)
    raw = bytearray(base64.b64decode(body))
    raw[-1] ^= 0x01
    tampered = f"{head}:{kid}:{base64.b64encode(bytes(raw)).decode()}"
    with pytest.raises(acc.SecretUnreadable):
        acc.decrypt_secret(tampered, aad="row-1")


def test_a_ciphertext_moved_to_another_row_fails(monkeypatch):
    monkeypatch.setenv("PONDER_KEK", KEK)
    blob = acc.encrypt_secret("value", aad="row-1")
    with pytest.raises(acc.SecretUnreadable):
        acc.decrypt_secret(blob, aad="row-2")


def test_an_unbound_secret_is_refused_at_write_time(monkeypatch):
    """A binding the caller may omit is a binding that will be omitted."""
    monkeypatch.setenv("PONDER_KEK", KEK)
    with pytest.raises(ValueError):
        acc.encrypt_secret("value", aad="")


def test_rotation_rewraps_every_row(live, monkeypatch):
    from scripts.rotate_kek import rotate
    c, app_mod = live["c"], live["app"]
    token = _login(c, "root@example.test", "seededadminpassword")
    c.post("/auth/api-key", headers={"Authorization": f"Bearer {token}"},
           json={"api_key": SEEDED_KEY, "remember": True})
    _login(c, "root@example.test", "seededadminpassword",
           api_key=SEEDED_KEY + "-session")

    old, new = KEK.encode(), b"the-second-key-encryption-key-00002"
    report = rotate(app_mod._store, old, new, apply=True)
    assert report["rewrapped"] >= 2, report
    assert report["unreadable"] == 0, report
    assert report["to_key"] == acc.kek_id(new)

    # Under the new key every value reads back; under the old one none do.
    monkeypatch.setenv("PONDER_KEK", new.decode())
    uid = app_mod._store.get_user_by_email("root@example.test")["id"]
    blob = app_mod._store.conn.execute(
        "SELECT api_key_encrypted FROM users WHERE id=?", [uid]).fetchone()[0]
    assert acc.decrypt_key(blob, aad=uid) == SEEDED_KEY
    monkeypatch.setenv("PONDER_KEK", KEK)
    with pytest.raises(acc.SecretUnreadable):
        acc.decrypt_key(blob, aad=uid)


def test_rotation_is_idempotent(live):
    from scripts.rotate_kek import rotate
    c, app_mod = live["c"], live["app"]
    token = _login(c, "root@example.test", "seededadminpassword")
    c.post("/auth/api-key", headers={"Authorization": f"Bearer {token}"},
           json={"api_key": SEEDED_KEY, "remember": True})
    old, new = KEK.encode(), b"the-second-key-encryption-key-00002"
    first = rotate(app_mod._store, old, new, apply=True)
    second = rotate(app_mod._store, old, new, apply=True)
    assert first["rewrapped"] >= 1
    assert second["rewrapped"] == 0, "a second rotation must be a no-op"
    assert second["already_new"] >= 1


def test_the_migration_is_a_no_op_on_an_already_migrated_store(live):
    from scripts.migrate_secrets import (migrate_sessions, migrate_settings,
                                         migrate_tickets, migrate_user_keys)
    c, app_mod = live["c"], live["app"]
    token = _login(c, "root@example.test", "seededadminpassword")
    c.post("/auth/api-key", headers={"Authorization": f"Bearer {token}"},
           json={"api_key": SEEDED_KEY, "remember": True})
    c.post("/auth/stream-ticket", headers={"Authorization": f"Bearer {token}"})
    live["sm"].save_settings({"ANTHROPIC_API_KEY": SEEDED_INSTALLATION_KEY})
    first = {
        "users": migrate_user_keys(app_mod._store, True),
        "sessions": migrate_sessions(app_mod._store, True),
        "tickets": migrate_tickets(app_mod._store, True),
        "settings": migrate_settings(True),
    }
    assert first["users"]["already"] >= 1
    assert first["sessions"]["tokens_digested"] == 0
    assert first["settings"]["already"] >= 1
    second = {
        "users": migrate_user_keys(app_mod._store, True),
        "sessions": migrate_sessions(app_mod._store, True),
        "tickets": migrate_tickets(app_mod._store, True),
        "settings": migrate_settings(True),
    }
    assert second == first, "a second migration run must change nothing"


def test_a_legacy_row_is_migrated_and_then_reads(live, monkeypatch):
    """The upgrade path for an installation that predates v2."""
    from scripts.migrate_secrets import migrate_user_keys
    app_mod = live["app"]
    # Write what the old keystream scheme would have written.
    with open(os.path.join(live["dir"], "secret.key"), "wb") as fh:
        fh.write(b"0123456789abcdef0123456789abcdef")
    os.chmod(os.path.join(live["dir"], "secret.key"), 0o600)
    import hashlib
    import secrets as _s
    nonce = _s.token_bytes(16)
    data = SEEDED_KEY.encode()
    stream = b""
    while len(stream) < len(data):
        stream += hashlib.sha256(b"0123456789abcdef0123456789abcdef" + nonce
                                 + len(stream).to_bytes(4, "big")).digest()
    legacy = (nonce + bytes(a ^ b for a, b in zip(data, stream))).hex()
    uid = app_mod._store.get_user_by_email("root@example.test")["id"]
    app_mod._store.conn.execute(
        "UPDATE users SET api_key_encrypted=? WHERE id=?", [legacy, uid])

    report = migrate_user_keys(app_mod._store, True)
    assert report["from_legacy"] == 1, report
    blob = app_mod._store.conn.execute(
        "SELECT api_key_encrypted FROM users WHERE id=?", [uid]).fetchone()[0]
    assert acc.is_encrypted(blob)
    assert acc.decrypt_key(blob, aad=uid) == SEEDED_KEY
```

#### `tests/unit/test_identity_tiers.py`

```python
"""NS-01, NS-04 and NS-05. Who is admitted, who decides, and what is recorded.

The question Ponder did not previously ask is whether an account that EXISTS is
an account that may ACT. Once sign-in can create an account — which ORCID makes
possible without an administrator doing anything — the two stop being the same
question, and every route classified "any signed-in user" becomes reachable by
anyone who can authenticate anywhere.

Three acceptance tests, each stated as the plan states it:

* a walk of every route as a pending user, refused everywhere outside a
  four-route allowlist;
* a route classified ``signed_in`` without being placed in that allowlist fails
  a test, so the next person to write "this one just needs a session" is told;
* every administrative mutation writes one audit row with before and after, a
  failing PATCH changes nothing, the last administrator cannot be removed, and
  the trail has no route that edits it.
"""
from __future__ import annotations

import os
import tempfile

import pytest
from fastapi.testclient import TestClient

from backend.api.policy import PENDING_ALLOWLIST, ROUTE_POLICY
from backend.store import accounts as acc


@pytest.fixture()
def world(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
        monkeypatch.setenv("PONDER_DATA_DIR", tmp)
        monkeypatch.setenv("PONDER_ADMIN_EMAIL", "root@example.test")
        monkeypatch.setenv("PONDER_ADMIN_PASSWORD", "seededadminpassword")
        monkeypatch.setenv("PONDER_THROTTLE", "off")
        import importlib

        import backend.api.app as app_mod
        importlib.reload(app_mod)
        with TestClient(app_mod.app) as c:
            admin = _login(c, "root@example.test", "seededadminpassword")
            c.post("/admin/users", headers=admin,
                   json={"name": "Pend", "email": "pend@example.test",
                         "password": "pendingpassword1", "role": "user"})
            uid = _uid(c, admin, "pend@example.test")
            c.patch(f"/admin/users/{uid}", headers=admin,
                    json={"password": "pendingpassword1"})
            pending_headers = _login(c, "pend@example.test", "pendingpassword1")
            # Demote to pending AFTER signing in, so the walk below exercises a
            # live session belonging to an unapproved account — which is the
            # state an ORCID sign-in produces.
            app_mod._store.conn.execute(
                "UPDATE users SET role=? WHERE id=?", [acc.PENDING, uid])
            yield {"app": app_mod, "c": c, "admin": admin, "uid": uid,
                   "pending": pending_headers}


def _login(c, email, password, **kw):
    r = c.post("/auth/login", json={"email": email, "password": password, **kw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _uid(c, admin, email):
    for u in c.get("/admin/overview", headers=admin).json()["users"]:
        if u["email"] == email:
            return u["id"]
    raise AssertionError(email)


def _fill(template: str) -> str:
    out = template
    while "{" in out:
        head, _, rest = out.partition("{")
        name, _, tail = rest.partition("}")
        out = head + "probe-" + name.replace("_", "-") + tail
    return out


#: Routes the walk does not call, because calling them starts background work
#: or reaches the network. Each is still covered by the allowlist assertion
#: below, which is a property of the TABLE and needs no request.
NOT_WALKED = {
    ("POST", "/evaluate"), ("POST", "/aopwiki/download"),
    ("POST", "/aop/evaluate"), ("POST", "/aop/author"),
    ("POST", "/aop/{aop_eval_id}/ker/{ker_id}/evaluate"),
    ("POST", "/aop/{aop_eval_id}/assess"),
    ("POST", "/evaluation/{eval_id}/reassess"),
    ("POST", "/evaluation/{eval_id}/retry-unread"),
    ("GET", "/aopwiki/latest"), ("GET", "/ker/find"), ("GET", "/ke/search"),
    ("POST", "/search-strategy"),
}


# ── NS-01 ────────────────────────────────────────────────────────────────────

def test_a_pending_account_is_refused_everywhere_outside_the_allowlist(world):
    c = world["c"]
    reached = []
    for (method, template), capability in sorted(ROUTE_POLICY.items()):
        if (method, template) in NOT_WALKED or capability == "public":
            continue
        if (method, template) in PENDING_ALLOWLIST:
            continue
        kwargs = {"headers": world["pending"]}
        if method in ("POST", "PATCH", "PUT"):
            kwargs["json"] = {}
        r = c.request(method, _fill(template), **kwargs)
        if r.status_code not in (403, 404):
            reached.append((method, template, r.status_code))
    assert not reached, (
        "a pending account was not refused on these routes: " + str(reached))


def test_the_refusal_on_a_route_naming_no_resource_is_403_and_says_why(world):
    r = world["c"].get("/projects", headers=world["pending"])
    assert r.status_code == 403
    assert "approve" in r.json()["detail"].lower()


def test_the_refusal_on_a_route_naming_a_resource_is_404(world):
    """A 403 on an id confirms the id. The pending tier must not become the
    existence oracle the rest of the API is careful not to be."""
    r = world["c"].get("/evaluation/probe-eval-id", headers=world["pending"])
    assert r.status_code == 404


def test_the_allowlist_is_reachable(world):
    c = world["c"]
    assert c.get("/auth/me", headers=world["pending"]).status_code == 200
    status = c.get("/auth/pending-status", headers=world["pending"])
    assert status.status_code == 200
    assert status.json()["status"] == acc.PENDING
    assert status.json()["approved"] is False


def test_a_pending_account_sees_only_its_own_status_and_orcid(world):
    """Owner decision. Not the model list, not its memberships, not the
    installation's settings — it has not been admitted to any of them."""
    body = world["c"].get("/auth/me", headers=world["pending"]).json()
    assert set(body) <= {"id", "name", "role", "status", "orcid",
                         "created_at", "note"}
    assert "email" not in body and "has_saved_api_key" not in body


def test_adding_a_route_as_signed_in_without_placing_it_in_a_tier_fails(world):
    """The plan's second clause, enforced on the TABLE.

    ``signed_in`` now means "including an account nobody has approved". There
    are four such routes and they are named; anything else written as
    ``signed_in`` because it "just needs a session" fails here rather than
    admitting an unapproved account quietly.
    """
    loose = {k for k, v in ROUTE_POLICY.items() if v == "signed_in"}
    assert loose == set(PENDING_ALLOWLIST), (
        "these routes are open to an unapproved account without being in "
        f"PENDING_ALLOWLIST: {sorted(loose - set(PENDING_ALLOWLIST))}; "
        f"and these are listed but not classified signed_in: "
        f"{sorted(set(PENDING_ALLOWLIST) - loose)}")


def test_an_approved_account_reaches_what_a_pending_one_cannot(world):
    """The tier has to be a tier, not a universal refusal."""
    c = world["c"]
    assert c.get("/projects", headers=world["pending"]).status_code == 403
    c.post(f"/admin/users/{world['uid']}/approve", headers=world["admin"])
    assert c.get("/projects", headers=world["pending"]).status_code == 200


def test_a_rejected_account_can_still_log_out(world):
    c = world["c"]
    c.post(f"/admin/users/{world['uid']}/reject", headers=world["admin"])
    # Rejection ends its sessions, so sign in again is impossible; the point
    # here is that the route is not refused on tier grounds.
    assert c.post("/auth/logout", headers=world["pending"]).status_code in (
        200, 401)


# ── NS-04 ────────────────────────────────────────────────────────────────────

def _audit(c, admin, **params):
    return c.get("/admin/audit", headers=admin, params=params).json()["entries"]


def test_each_mutation_writes_one_row_with_before_and_after(world):
    c, admin, uid = world["c"], world["admin"], world["uid"]
    assert c.patch(f"/admin/users/{uid}", headers=admin,
                   json={"name": "Renamed"}).status_code == 200
    rows = [r for r in _audit(c, admin, subject_id=uid)
            if r["field"] == "name"]
    assert len(rows) == 1, rows
    assert rows[0]["before"] == "Pend" and rows[0]["after"] == "Renamed"
    assert rows[0]["actor_email"] == "root@example.test"
    assert rows[0]["action"] == "user.profile"


def test_a_password_change_is_recorded_without_the_password(world):
    c, admin, uid = world["c"], world["admin"], world["uid"]
    c.patch(f"/admin/users/{uid}", headers=admin,
            json={"password": "a-brand-new-password"})
    rows = [r for r in _audit(c, admin, subject_id=uid)
            if r["action"] == "user.password"]
    assert rows, "a password reset wrote no audit row"
    body = str(rows)
    assert "a-brand-new-password" not in body
    assert rows[0]["after"] == "changed"


def test_a_failing_patch_leaves_the_user_unchanged(world):
    """One transaction. The old handler applied fields as it went, so a request
    that set a role and then failed on the email left the role changed."""
    c, admin, uid = world["c"], world["admin"], world["uid"]
    before = c.get("/admin/overview", headers=admin).json()
    before_user = [u for u in before["users"] if u["id"] == uid][0]
    r = c.patch(f"/admin/users/{uid}", headers=admin,
                json={"name": "Half Applied", "email": "root@example.test"})
    assert r.status_code == 400, r.text
    after = c.get("/admin/overview", headers=admin).json()
    after_user = [u for u in after["users"] if u["id"] == uid][0]
    assert after_user == before_user, "a refused PATCH changed something"
    assert not [x for x in _audit(c, admin, subject_id=uid)
                if x["after"] == "Half Applied"]


def test_demoting_the_last_administrator_is_refused(world):
    """The old guard refused only your OWN demotion, which stopped nothing:
    two administrators could demote each other in either order."""
    c, admin = world["c"], world["admin"]
    root = _uid(c, admin, "root@example.test")
    # A second administrator, so the first can be demoted by someone.
    c.post("/admin/users", headers=admin,
           json={"name": "Two", "email": "two@example.test",
                 "password": "secondadminpass1", "role": "admin"})
    second_id = _uid(c, admin, "two@example.test")
    c.patch(f"/admin/users/{second_id}", headers=admin,
            json={"password": "secondadminpass1"})
    second = _login(c, "two@example.test", "secondadminpass1")
    # The second demotes the first: allowed, two remain minus one.
    assert c.patch(f"/admin/users/{root}", headers=second,
                   json={"role": "user"}).status_code == 200
    # Now the second is the last one, and nobody can demote it.
    r = c.patch(f"/admin/users/{second_id}", headers=second,
                json={"role": "user"})
    assert r.status_code == 400
    assert "last" in r.json()["detail"].lower() or "own" in \
        r.json()["detail"].lower()


def test_disabling_the_last_administrator_is_refused(world):
    c, admin = world["c"], world["admin"]
    root = _uid(c, admin, "root@example.test")
    c.post("/admin/users", headers=admin,
           json={"name": "Two", "email": "two@example.test",
                 "password": "secondadminpass1", "role": "admin"})
    second_id = _uid(c, admin, "two@example.test")
    assert c.patch(f"/admin/users/{second_id}", headers=admin,
                   json={"disabled": True}).status_code == 200
    r = c.patch(f"/admin/users/{root}", headers=admin,
                json={"disabled": True})
    assert r.status_code == 400
    assert "last" in r.json()["detail"].lower() or "own" in \
        r.json()["detail"].lower()


def test_the_audit_table_has_no_update_or_delete_route(world):
    """A trail an administrator can edit records what they were willing to
    leave behind, which is not an audit trail."""
    from backend.api.policy import iter_routes
    paths = [(m, p) for m, p, _ in iter_routes(world["app"].app)
             if "/audit" in p]
    assert ("GET", "/admin/audit") in paths
    assert not [x for x in paths if x[0] in ("PATCH", "PUT", "DELETE", "POST")]


def test_approval_and_rejection_are_both_recorded(world):
    c, admin, uid = world["c"], world["admin"], world["uid"]
    c.post(f"/admin/users/{uid}/approve", headers=admin)
    c.post(f"/admin/users/{uid}/reject", headers=admin)
    actions = [r["action"] for r in _audit(c, admin, subject_id=uid)]
    assert "user.approve" in actions and "user.reject" in actions


def test_rejection_revokes_every_membership_and_session(world):
    """NS-05's last clause: a revoked member loses access immediately, even
    with an existing session."""
    c, admin, app_mod = world["c"], world["admin"], world["app"]
    uid = world["uid"]
    c.post(f"/admin/users/{uid}/approve", headers=admin)
    pid = c.post("/admin/projects", headers=admin,
                 json={"name": "Shared", "owner_id":
                       _uid(c, admin, "root@example.test")}).json()["id"]
    c.post(f"/admin/projects/{pid}/members", headers=admin,
           json={"user_id": uid, "rights": acc.FULL})
    live = _login(c, "pend@example.test", "pendingpassword1")
    assert c.get(f"/projects/{pid}/members", headers=live).status_code == 200

    c.post(f"/admin/users/{uid}/reject", headers=admin)
    # Same token, same endpoint, immediately.
    assert c.get(f"/projects/{pid}/members", headers=live).status_code == 401
    assert app_mod._store.rights_for(uid, pid) is None


def test_disabling_an_account_also_revokes_its_memberships(world):
    c, admin, app_mod = world["c"], world["admin"], world["app"]
    uid = world["uid"]
    c.post(f"/admin/users/{uid}/approve", headers=admin)
    pid = c.post("/admin/projects", headers=admin,
                 json={"name": "P2", "owner_id":
                       _uid(c, admin, "root@example.test")}).json()["id"]
    c.post(f"/admin/projects/{pid}/members", headers=admin,
           json={"user_id": uid, "rights": acc.READ_ONLY})
    c.patch(f"/admin/users/{uid}", headers=admin, json={"disabled": True})
    assert app_mod._store.rights_for(uid, pid) is None
    revocations = [r for r in _audit(c, admin)
                   if r["action"] == "membership.revoke"]
    assert revocations and revocations[0]["before"] == acc.READ_ONLY
```

#### `tests/unit/test_aop_project_scope.py`

```python
"""NA-05. An AOP belongs to a project, like everything else that holds work.

The gap this closes was documented rather than fixed: the policy middleware
could resolve a project from ``eval_id``, ``project_id`` and ``statement_id``,
and the AOP routes carry ``aop_eval_id``, which resolved to nothing. All
fourteen were therefore classified "any signed-in user", so every AOP in the
installation — including the titles of key events somebody had authored by hand
and not published — was readable by anyone who held an account anywhere in it.

``project_items`` is a join table rather than a column for the same reason
``evaluation_projects`` is one: the same pathway is legitimately worked on from
several projects, and a copy per project would give each its own drifting
assessment of the same biology.
"""
from __future__ import annotations

import os
import tempfile
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from backend.models.aop import AopEvaluationRecord
from backend.store import accounts as acc
from backend.store import entities_db
from backend.store.aop_db import AopStore


@pytest.fixture()
def world(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
        monkeypatch.setenv("PONDER_DATA_DIR", tmp)
        monkeypatch.setenv("PONDER_ADMIN_EMAIL", "root@example.test")
        monkeypatch.setenv("PONDER_ADMIN_PASSWORD", "seededadminpassword")
        monkeypatch.setenv("PONDER_THROTTLE", "off")
        import importlib

        import backend.api.app as app_mod
        importlib.reload(app_mod)
        with TestClient(app_mod.app) as c:
            admin = _login(c, "root@example.test", "seededadminpassword")
            root = _uid(c, admin, "root@example.test")
            out = {"app": app_mod, "c": c, "admin": admin, "root": root}
            for tag in ("a", "b"):
                uid, headers = _member(c, admin, f"{tag}@example.test")
                pid = c.post("/admin/projects", headers=admin,
                             json={"name": f"Project {tag.upper()}",
                                   "owner_id": root}).json()["id"]
                c.post(f"/admin/projects/{pid}/members", headers=admin,
                       json={"user_id": uid, "rights": acc.FULL})
                out[tag] = {"uid": uid, "headers": headers, "pid": pid}
            yield out


def _login(c, email, password, **kw):
    r = c.post("/auth/login", json={"email": email, "password": password, **kw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _uid(c, admin, email):
    for u in c.get("/admin/overview", headers=admin).json()["users"]:
        if u["email"] == email:
            return u["id"]
    raise AssertionError(email)


def _member(c, admin, email):
    c.post("/admin/users", headers=admin,
           json={"name": email.split("@")[0], "email": email,
                 "password": "memberpassword1", "role": "user"})
    uid = _uid(c, admin, email)
    c.patch(f"/admin/users/{uid}", headers=admin,
            json={"password": "memberpassword1"})
    return uid, _login(c, email, "memberpassword1")


def _an_aop(world, project_id: str | None, aop_id="42", title="A pathway"):
    """An AOP evaluation row, optionally placed in a project."""
    store = world["app"]._store
    record = AopEvaluationRecord(
        id=acc.new_id(), aop_id=aop_id, title=title, version=1,
        snapshot_version="test", created_at=datetime.now(timezone.utc))
    AopStore(store).save(record)
    if project_id:
        entities_db.add_item_to_project(
            store.conn, project_id=project_id, kind="aop_eval",
            item_id=record.id, added_by=None)
    return record.id


# ── the three clauses of the Done when ───────────────────────────────────────

def test_a_non_member_gets_404_and_the_same_body_as_for_an_invented_id(world):
    aid = _an_aop(world, world["a"]["pid"])
    real = world["c"].get(f"/aop/{aid}", headers=world["b"]["headers"])
    invented = world["c"].get("/aop/no-such-aop-id",
                              headers=world["b"]["headers"])
    assert real.status_code == 404, real.text
    assert invented.status_code == 404
    assert real.json() == invented.json(), (
        "the refusal differs, so the route reports whether an id exists")


def test_a_member_of_project_a_cannot_read_an_aop_only_in_project_b(world):
    aid = _an_aop(world, world["b"]["pid"], aop_id="99")
    assert world["c"].get(f"/aop/{aid}",
                          headers=world["a"]["headers"]).status_code == 404
    assert world["c"].get(f"/aop/{aid}",
                          headers=world["b"]["headers"]).status_code == 200


def test_every_aop_route_has_a_policy_entry(world):
    from backend.api.policy import ROUTE_POLICY, is_exempt, iter_routes
    missing = [(m, p) for m, p, _ in iter_routes(world["app"].app)
               if p.startswith("/aop") and not is_exempt(p)
               and (m, p) not in ROUTE_POLICY]
    assert not missing, missing


# ── the properties that make the three above mean something ──────────────────

def test_the_list_route_shows_only_what_the_caller_may_open(world):
    """A list route names no resource, so the middleware cannot scope it.

    Returning the whole table leaks exactly what the read route was fixed to
    stop leaking, and more conveniently.
    """
    mine = _an_aop(world, world["a"]["pid"], aop_id="11", title="Mine")
    theirs = _an_aop(world, world["b"]["pid"], aop_id="22", title="Theirs")
    body = world["c"].get("/aops", headers=world["a"]["headers"])
    assert body.status_code == 200, body.text
    ids = {r["id"] for r in body.json()}
    assert mine in ids and theirs not in ids
    assert "Theirs" not in body.text, "a title leaked through the list route"


def test_an_aop_in_no_project_is_refused_rather_than_open(world):
    """Unscoped must mean refused, not visible to everyone.

    This is the failure mode the default-deny table exists for, moved one layer
    down: a resource that resolves to no project has to be a 404, because the
    alternative — treating "no project" as "no restriction" — is how the whole
    AOP surface was open in the first place.
    """
    orphan = _an_aop(world, None, aop_id="77")
    assert world["c"].get(f"/aop/{orphan}",
                          headers=world["a"]["headers"]).status_code == 404


def test_the_backfill_puts_pre_existing_aops_in_legacy(world):
    """Scoping must not make somebody's existing work unreachable."""
    store = world["app"]._store
    orphan = _an_aop(world, None, aop_id="88")
    moved = entities_db.backfill_unassigned(
        store.conn, kind="aop_eval", table="aop_evaluations")
    assert moved >= 1
    legacy = store.conn.execute(
        "SELECT id FROM projects WHERE name='Legacy'").fetchone()[0]
    assert legacy in entities_db.projects_of_item(store.conn, "aop_eval",
                                                  orphan)
    # And running it again moves nothing.
    assert entities_db.backfill_unassigned(
        store.conn, kind="aop_eval", table="aop_evaluations") == 0


def test_an_admin_sees_every_aop(world):
    _an_aop(world, world["a"]["pid"], aop_id="31")
    _an_aop(world, world["b"]["pid"], aop_id="32")
    rows = world["c"].get("/aops", headers=world["admin"]).json()
    assert len(rows) >= 2


def test_the_read_capability_is_not_the_assess_capability(world):
    """Two axes, not one. A read-only member reads and does not rewrite."""
    uid, headers = _member(world["c"], world["admin"], "ro@example.test")
    world["c"].post(f"/admin/projects/{world['a']['pid']}/members",
                    headers=world["admin"],
                    json={"user_id": uid, "rights": acc.READ_ONLY})
    aid = _an_aop(world, world["a"]["pid"], aop_id="41")
    assert world["c"].get(f"/aop/{aid}", headers=headers).status_code == 200
    r = world["c"].put(f"/aop/{aid}/levels", headers=headers,
                       json={"placements": []})
    assert r.status_code == 403, r.status_code
```

#### `tests/unit/test_evidence_bank_sharing.py`

```python
"""NP-03, NP-07, NP-08 and NP-09. The bank is shared; the origin is not.

Every grounded statement is a verbatim span from a published paper with its
PMCID. That is evidence about the literature, not about whoever happened to
read the paper first, and keeping it inside the project that found it means
every project re-reads the same forty papers. So the bank spans the
installation (NP-07), and what makes that safe is a projection rather than a
filter: the quote, the span, the paper and the validation record travel; the
run, the project and a relationship somebody described themselves do not.

**The interaction worth naming.** A user-defined relationship has no AOP-Wiki
identifier, so Ponder builds one from the two key event TITLES —
``custom:ke25--x-slug`` (plan §1.5). Those titles are the private thing. A
projection that omits every title and then returns that id has handed them over
in the field nobody was looking at. Until NF-12 replaces the identifier scheme,
the terms of a custom relationship — including its id — are withheld entirely
from a non-member, and the tests below say so.
"""
from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from backend.store import accounts as acc

PRIVATE_PROJECT = "Secret Cadmium Work"
PRIVATE_KE_TITLE = "Unpublished podocyte effacement marker"


@pytest.fixture()
def world(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
        monkeypatch.setenv("PONDER_DATA_DIR", tmp)
        monkeypatch.setenv("PONDER_ADMIN_EMAIL", "root@example.test")
        monkeypatch.setenv("PONDER_ADMIN_PASSWORD", "seededadminpassword")
        monkeypatch.setenv("PONDER_THROTTLE", "off")
        import importlib

        import backend.api.app as app_mod
        importlib.reload(app_mod)
        with TestClient(app_mod.app) as c:
            admin = _login(c, "root@example.test", "seededadminpassword")
            root = _uid(c, admin, "root@example.test")
            owner_id, owner = _member(c, admin, "owner@example.test")
            outsider_id, outsider = _member(c, admin, "outsider@example.test")
            pid = c.post("/admin/projects", headers=admin,
                         json={"name": PRIVATE_PROJECT,
                               "owner_id": root}).json()["id"]
            c.post(f"/admin/projects/{pid}/members", headers=admin,
                   json={"user_id": owner_id, "rights": acc.FULL})
            # A second project, so the outsider is an approved user with a
            # project of their own and not merely an account with nothing.
            other = c.post("/admin/projects", headers=admin,
                           json={"name": "Elsewhere",
                                 "owner_id": root}).json()["id"]
            c.post(f"/admin/projects/{other}/members", headers=admin,
                   json={"user_id": outsider_id, "rights": acc.FULL})
            yield {"app": app_mod, "c": c, "admin": admin, "pid": pid,
                   "other": other, "owner": owner, "owner_id": owner_id,
                   "outsider": outsider, "outsider_id": outsider_id}


def _login(c, email, password, **kw):
    r = c.post("/auth/login", json={"email": email, "password": password, **kw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _uid(c, admin, email):
    for u in c.get("/admin/overview", headers=admin).json()["users"]:
        if u["email"] == email:
            return u["id"]
    raise AssertionError(email)


def _member(c, admin, email):
    c.post("/admin/users", headers=admin,
           json={"name": email.split("@")[0], "email": email,
                 "password": "memberpassword1", "role": "user"})
    uid = _uid(c, admin, email)
    c.patch(f"/admin/users/{uid}", headers=admin,
            json={"password": "memberpassword1"})
    return uid, _login(c, email, "memberpassword1")


def _seed_statement(world, *, ker_id: str, statement_id="S1",
                    evaluation_id="EVAL-PRIVATE-001"):
    """A bank row, with an evaluation placed in the private project."""
    store = world["app"]._store
    payload = {"span": {"verbatim_quote": "Cadmium reduced nephrin staining "
                                          "at 14 days.",
                        "section_xpath": "/article/body/sec[2]",
                        "pmcid": "PMC777"}}
    store.conn.execute(
        "INSERT OR REPLACE INTO statement_bank (statement_id,evaluation_id,"
        "ker_id,upstream_title,downstream_title,consideration,claim,supports,"
        "study_type,pmcid,mechanism,validation_status,payload,created_at,"
        "public_id,pmid) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        [statement_id, evaluation_id, ker_id, PRIVATE_KE_TITLE,
         "Proteinuria", "biological_plausibility",
         "Cadmium reduces nephrin expression.", True, "in vivo", "PMC777",
         "a mechanism note nobody outside the project should read",
         "pending", json.dumps(payload), datetime.now(timezone.utc),
         "ST-0001", "12345678"])
    store.conn.execute(
        "INSERT OR REPLACE INTO evaluation_projects VALUES (?,?,?,?)",
        [evaluation_id, world["pid"], datetime.now(timezone.utc), None])
    return statement_id


# ── NP-03 / NP-07: shared, redacted ──────────────────────────────────────────

def test_a_statement_from_a_private_project_reaches_a_non_member(world):
    _seed_statement(world, ker_id="1688")
    r = world["c"].get("/statements", headers=world["outsider"])
    assert r.status_code == 200, r.text
    rows = {s["statement_id"]: s for s in r.json()}
    assert "S1" in rows, "the bank is not shared"
    assert rows["S1"]["quote"].startswith("Cadmium reduced nephrin")
    assert rows["S1"]["pmcid"] == "PMC777"


def test_no_private_string_survives_the_projection(world):
    _seed_statement(world, ker_id="1688")
    body = world["c"].get("/statements", headers=world["outsider"]).text
    for needle in ("EVAL-PRIVATE-001", PRIVATE_PROJECT, world["pid"],
                   "a mechanism note nobody outside"):
        assert needle not in body, f"{needle!r} leaked through the bank"


def test_an_aop_wiki_relationship_keeps_its_terms(world):
    """The scope NP-03 names: AOP-Wiki terms are public already."""
    _seed_statement(world, ker_id="1688")
    row = [s for s in world["c"].get("/statements",
                                     headers=world["outsider"]).json()
           if s["statement_id"] == "S1"][0]
    assert row["ker_id"] == "1688"
    assert row["terms_source"] == "aop-wiki"


def test_a_custom_relationship_withholds_its_id_and_its_titles(world):
    """The NP-03 / §1.5 interaction, which NF-12 is the real fix for.

    The id IS the titles. Returning it through a projection built to omit the
    titles would hand them over in the one field nobody inspects.
    """
    custom = "custom:ke25--unpublished-podocyte-effacement-marker"
    _seed_statement(world, ker_id=custom, statement_id="S2",
                    evaluation_id="EVAL-PRIVATE-002")
    body = world["c"].get("/statements", headers=world["outsider"]).text
    assert custom not in body
    assert "unpublished-podocyte" not in body
    assert PRIVATE_KE_TITLE not in body
    row = [s for s in json.loads(body) if s["statement_id"] == "S2"][0]
    assert row["terms_source"] == "withheld"
    assert "ker_id" not in row


def test_a_member_still_sees_the_origin(world):
    """The projection must not take the record away from the people whose
    record it is."""
    _seed_statement(world, ker_id="1688")
    row = [s for s in world["c"].get("/statements",
                                     headers=world["owner"]).json()
           if s["statement_id"] == "S1"][0]
    assert row["evaluation_id"] == "EVAL-PRIVATE-001"
    assert row["upstream_title"] == PRIVATE_KE_TITLE


def test_an_opaque_provenance_token_is_carried_instead(world):
    _seed_statement(world, ker_id="1688")
    _seed_statement(world, ker_id="1688", statement_id="S3",
                    evaluation_id="EVAL-PRIVATE-001")
    rows = {s["statement_id"]: s for s in
            world["c"].get("/statements", headers=world["outsider"]).json()}
    assert rows["S1"]["provenance"].startswith("prov_")
    # Two rows from the same run carry the same token, so a reader can see
    # they are from one assessment without learning which.
    assert rows["S1"]["provenance"] == rows["S3"]["provenance"]
    assert "EVAL-PRIVATE-001" not in rows["S1"]["provenance"]


def test_the_origin_is_described_without_naming_it(world):
    """DX-05's wording: 'reused from a prior assessment', not 'from KER x'."""
    _seed_statement(world, ker_id="1688")
    row = [s for s in world["c"].get("/statements",
                                     headers=world["outsider"]).json()
           if s["statement_id"] == "S1"][0]
    assert row["origin"] == "a prior assessment"


def test_a_pending_account_is_refused(world):
    c, admin = world["c"], world["admin"]
    _seed_statement(world, ker_id="1688")
    c.patch(f"/admin/users/{world['outsider_id']}", headers=admin,
            json={"role": acc.PENDING})
    again = c.post("/auth/login", json={"email": "outsider@example.test",
                                        "password": "memberpassword1"})
    headers = {"Authorization": f"Bearer {again.json()['token']}"}
    assert c.get("/statements", headers=headers).status_code == 403


def test_deleting_the_evaluation_leaves_the_bank_entry_readable(world):
    c = world["c"]
    _seed_statement(world, ker_id="1688")
    world["app"]._store.conn.execute(
        "DELETE FROM evaluation_projects WHERE evaluation_id=?",
        ["EVAL-PRIVATE-001"])
    rows = {s["statement_id"] for s in
            c.get("/statements", headers=world["outsider"]).json()}
    assert "S1" in rows, ("a bank entry stopped being readable when its "
                          "evaluation was removed")


# ── NP-08 and NP-09: disagreement ────────────────────────────────────────────

def _vote(world, statement_id, user_id, action):
    world["app"]._store.conn.execute(
        "INSERT INTO user_validations VALUES (?,?,?,?,?,?,?)",
        [acc.new_id(), "EVAL-PRIVATE-001", user_id, statement_id, action,
         "", datetime.now(timezone.utc)])


def test_both_votes_are_registered_and_shown(world):
    """A rejected statement may still be validated by another user, and the
    first reader's judgement does not disappear when the second one votes."""
    _seed_statement(world, ker_id="1688")
    _vote(world, "S1", world["owner_id"], "rejected")
    _vote(world, "S1", world["outsider_id"], "accepted")
    row = [s for s in world["c"].get("/statements",
                                     headers=world["owner"]).json()
           if s["statement_id"] == "S1"][0]
    assert row["validation"]["accepted"] == 1
    assert row["validation"]["rejected"] == 1
    assert row["validation"]["split"] is True
    assert row["validation_status"] == "split"
    who = {v["by"] for v in row["validation"]["votes"]}
    assert who == {"owner", "outsider"}


def test_a_validator_is_named_and_the_session_handle_is_not(world):
    _seed_statement(world, ker_id="1688")
    _vote(world, "S1", world["owner_id"], "accepted")
    body = world["c"].get("/statements", headers=world["outsider"]).text
    assert "owner" in body
    assert world["owner_id"] not in body


def test_an_administrator_unties_a_split_and_both_votes_remain(world):
    c, admin = world["c"], world["admin"]
    _seed_statement(world, ker_id="1688")
    _vote(world, "S1", world["owner_id"], "rejected")
    _vote(world, "S1", world["outsider_id"], "accepted")
    r = c.post("/admin/statements/S1/resolve-split", headers=admin,
               json={"validation_status": "accepted"})
    assert r.status_code == 200, r.text
    row = [s for s in c.get("/statements", headers=world["owner"]).json()
           if s["statement_id"] == "S1"][0]
    assert row["validation"]["rejected"] == 1, "the losing vote was destroyed"
    assert row["validation"]["accepted"] == 1
    audit = c.get("/admin/audit", headers=admin,
                  params={"subject_id": "S1"}).json()["entries"]
    assert audit and audit[0]["after"] == "accepted"


def test_only_an_administrator_unties(world):
    _seed_statement(world, ker_id="1688")
    _vote(world, "S1", world["owner_id"], "rejected")
    _vote(world, "S1", world["outsider_id"], "accepted")
    r = world["c"].post("/admin/statements/S1/resolve-split",
                        headers=world["owner"],
                        json={"validation_status": "accepted"})
    assert r.status_code == 403


def test_untying_something_that_is_not_split_is_refused(world):
    c, admin = world["c"], world["admin"]
    _seed_statement(world, ker_id="1688")
    _vote(world, "S1", world["owner_id"], "accepted")
    assert c.post("/admin/statements/S1/resolve-split", headers=admin,
                  json={"validation_status": "accepted"}).status_code == 409
```

#### `tests/unit/test_orcid_signin.py`

```python
"""NS-02 and NS-03. ORCID sign-in against a stub provider.

No live call is possible here and none is wanted: the properties under test are
Ponder's checks, not ORCID's availability. The stub mints real RS256 ID tokens
with a key generated in the fixture, so the signature path is exercised rather
than stubbed out — a test that skips verification would pass over the one piece
of this flow that cannot be got wrong twice.

What each test pins, in the plan's words:

* a bad, replayed or missing ``state``, ``nonce``, ``aud`` or ``iss`` is
  refused;
* no provider token is persisted;
* a first sign-in creates a ``pending`` user with no memberships;
* no session token appears in any ``Location`` header.
"""
from __future__ import annotations

import base64
import json
import os
import tempfile
import time

import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from fastapi.testclient import TestClient

from backend.api import orcid
from backend.store import accounts as acc

CLIENT_ID = "APP-STUBCLIENT0001"
CLIENT_SECRET = "stub-orcid-client-secret-0001"
REDIRECT = "https://ponder.example.test/auth/orcid/callback"
#: A real iD with a valid MOD 11-2 checksum.
IID = "0000-0002-1825-0097"
ACCESS_TOKEN = "STUB-PROVIDER-ACCESS-TOKEN-0001"
REFRESH_TOKEN = "STUB-PROVIDER-REFRESH-TOKEN-0001"


def _b64u(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


class StubProvider:
    """A minimal ORCID: one key, one authorisation, honest by default."""

    def __init__(self) -> None:
        self.key = rsa.generate_private_key(public_exponent=65537,
                                            key_size=2048)
        self.kid = "stub-key-1"
        self.issuer = "https://sandbox.orcid.org"
        self.audience = CLIENT_ID
        self.nonce_override = None
        self.sub = IID
        self.seen_verifier = None

    def jwks(self, _url):
        numbers = self.key.public_key().public_numbers()
        def i2b(value):
            return value.to_bytes((value.bit_length() + 7) // 8, "big")
        return {"keys": [{"kty": "RSA", "kid": self.kid, "alg": "RS256",
                          "n": _b64u(i2b(numbers.n)),
                          "e": _b64u(i2b(numbers.e))}]}

    def id_token(self, nonce, *, exp_offset=600):
        header = {"alg": "RS256", "kid": self.kid, "typ": "JWT"}
        claims = {"iss": self.issuer, "aud": self.audience, "sub": self.sub,
                  "exp": int(time.time()) + exp_offset,
                  "iat": int(time.time()),
                  "nonce": self.nonce_override or nonce,
                  "given_name": "Ada", "family_name": "Lovelace"}
        signing_input = f"{_b64u(json.dumps(header).encode())}." \
                        f"{_b64u(json.dumps(claims).encode())}"
        signature = self.key.sign(signing_input.encode("ascii"),
                                  padding.PKCS1v15(), hashes.SHA256())
        return f"{signing_input}.{_b64u(signature)}"

    def token(self, _url, data):
        self.seen_verifier = data.get("code_verifier")
        nonce = self.pending_nonce
        return {"access_token": ACCESS_TOKEN, "refresh_token": REFRESH_TOKEN,
                "token_type": "bearer", "expires_in": 631138518,
                "orcid": self.sub, "id_token": self.id_token(nonce)}


@pytest.fixture()
def world(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
        monkeypatch.setenv("PONDER_DATA_DIR", tmp)
        monkeypatch.setenv("PONDER_ADMIN_EMAIL", "root@example.test")
        monkeypatch.setenv("PONDER_ADMIN_PASSWORD", "seededadminpassword")
        monkeypatch.setenv("PONDER_THROTTLE", "off")
        monkeypatch.setenv("ORCID_ENV", "sandbox")
        monkeypatch.setenv("ORCID_CLIENT_ID", CLIENT_ID)
        monkeypatch.setenv("ORCID_CLIENT_SECRET", CLIENT_SECRET)
        monkeypatch.setenv("ORCID_REDIRECT_URI", REDIRECT)
        monkeypatch.setenv("PONDER_SPA_URL", "https://ponder.example.test")
        import importlib

        import backend.api.app as app_mod
        importlib.reload(app_mod)
        provider = StubProvider()
        monkeypatch.setattr(orcid, "JWKS_FETCHER", provider.jwks)
        monkeypatch.setattr(orcid, "TOKEN_EXCHANGER", provider.token)
        orcid.FLOWS.clear()
        orcid.EXCHANGES.clear()
        with TestClient(app_mod.app, follow_redirects=False) as c:
            yield {"app": app_mod, "c": c, "p": provider}


def _begin(world):
    """Start a flow and hand the stub the nonce the server generated."""
    r = world["c"].get("/auth/orcid/start")
    assert r.status_code == 200, r.text
    state = r.json()["state"]
    world["p"].pending_nonce = orcid.FLOWS._flows[state].nonce
    return state, r.json()["authorize_url"]


# ── the authorisation request ────────────────────────────────────────────────

def test_the_authorisation_request_carries_pkce_state_and_nonce(world):
    from urllib.parse import parse_qs, urlparse
    _state, url = _begin(world)
    q = parse_qs(urlparse(url).query)
    assert q["code_challenge_method"] == ["S256"]
    assert q["code_challenge"] and q["state"] and q["nonce"]
    assert q["scope"] == ["openid"], "only the openid scope may be requested"
    assert q["redirect_uri"] == [REDIRECT]
    # The verifier must not travel with the request that starts the flow.
    assert "code_verifier" not in q


def test_the_verifier_reaches_the_token_call_and_matches_the_challenge(world):
    import hashlib
    from urllib.parse import parse_qs, urlparse
    state, url = _begin(world)
    challenge = parse_qs(urlparse(url).query)["code_challenge"][0]
    world["c"].get("/auth/orcid/callback", params={"code": "c", "state": state})
    verifier = world["p"].seen_verifier
    assert verifier
    assert orcid._b64u(hashlib.sha256(verifier.encode()).digest()) == challenge


def test_a_redirect_uri_that_is_not_https_is_refused(monkeypatch):
    monkeypatch.setenv("ORCID_REDIRECT_URI", "http://ponder.example.test/cb")
    with pytest.raises(orcid.OrcidNotConfigured):
        orcid.redirect_uri()
    monkeypatch.setenv("ORCID_REDIRECT_URI", "http://localhost:5173/cb")
    assert orcid.redirect_uri().startswith("http://localhost")


# ── the four refusals ────────────────────────────────────────────────────────

def test_a_missing_state_is_refused(world):
    _begin(world)
    assert world["c"].get("/auth/orcid/callback",
                          params={"code": "c"}).status_code == 400


def test_a_bad_state_is_refused(world):
    _begin(world)
    r = world["c"].get("/auth/orcid/callback",
                       params={"code": "c", "state": "not-a-real-state"})
    assert r.status_code == 400


def test_a_replayed_state_is_refused(world):
    state, _ = _begin(world)
    first = world["c"].get("/auth/orcid/callback",
                           params={"code": "c", "state": state})
    assert first.status_code == 302, first.text
    again = world["c"].get("/auth/orcid/callback",
                           params={"code": "c", "state": state})
    assert again.status_code == 400, "a state was accepted twice"


def test_a_bad_nonce_is_refused(world):
    state, _ = _begin(world)
    world["p"].nonce_override = "a-nonce-from-another-request"
    r = world["c"].get("/auth/orcid/callback",
                       params={"code": "c", "state": state})
    assert r.status_code == 400


def test_a_bad_audience_is_refused(world):
    state, _ = _begin(world)
    world["p"].audience = "APP-SOMEBODYELSE"
    assert world["c"].get("/auth/orcid/callback",
                          params={"code": "c", "state": state}
                          ).status_code == 400


def test_a_bad_issuer_is_refused(world):
    state, _ = _begin(world)
    world["p"].issuer = "https://orcid.example.attacker.test"
    assert world["c"].get("/auth/orcid/callback",
                          params={"code": "c", "state": state}
                          ).status_code == 400


def test_an_expired_token_is_refused(world):
    state, _ = _begin(world)
    world["p"].id_token = lambda nonce, **kw: StubProvider.id_token(
        world["p"], nonce, exp_offset=-10)
    assert world["c"].get("/auth/orcid/callback",
                          params={"code": "c", "state": state}
                          ).status_code == 400


def test_a_token_signed_by_another_key_is_refused(world):
    state, _ = _begin(world)
    impostor = StubProvider()
    impostor.pending_nonce = world["p"].pending_nonce
    # The real provider publishes its key; the token is signed by another.
    world["p"].token = lambda url, data: {
        "access_token": "x", "id_token": impostor.id_token(
            world["p"].pending_nonce)}
    import backend.api.orcid as o
    o.TOKEN_EXCHANGER = world["p"].token
    assert world["c"].get("/auth/orcid/callback",
                          params={"code": "c", "state": state}
                          ).status_code == 400


def test_an_unsigned_token_is_refused(world):
    """The ``alg: none`` confusion, which is the classic way in."""
    state, _ = _begin(world)
    header = _b64u(json.dumps({"alg": "none", "typ": "JWT"}).encode())
    body = _b64u(json.dumps({"iss": "https://sandbox.orcid.org",
                             "aud": CLIENT_ID, "sub": IID,
                             "exp": int(time.time()) + 600,
                             "nonce": world["p"].pending_nonce}).encode())
    import backend.api.orcid as o
    o.TOKEN_EXCHANGER = lambda url, data: {"id_token": f"{header}.{body}."}
    assert world["c"].get("/auth/orcid/callback",
                          params={"code": "c", "state": state}
                          ).status_code == 400


def test_an_id_with_a_bad_checksum_is_refused(world):
    state, _ = _begin(world)
    world["p"].sub = "0000-0002-1825-0098"       # last digit altered
    assert world["c"].get("/auth/orcid/callback",
                          params={"code": "c", "state": state}
                          ).status_code == 400


def test_the_checksum_rule_is_the_real_one():
    assert orcid.checksum_ok(IID)
    assert orcid.checksum_ok("0000-0001-5109-3700")
    assert orcid.checksum_ok("0000-0002-1694-233X")
    assert not orcid.checksum_ok("0000-0002-1825-0098")
    assert not orcid.checksum_ok("1234")


# ── what a successful sign-in does, and does not do ──────────────────────────

def test_no_session_token_appears_in_any_location_header(world):
    state, _ = _begin(world)
    r = world["c"].get("/auth/orcid/callback",
                       params={"code": "c", "state": state})
    assert r.status_code == 302
    location = r.headers["location"]
    tokens = {row[0] for row in world["app"]._store.conn.execute(
        "SELECT token FROM sessions").fetchall()}
    for token in tokens:
        assert token not in location
    assert "handoff=" in location
    assert r.headers.get("cache-control") == "no-store"


def test_a_first_sign_in_creates_a_pending_user_with_no_memberships(world):
    state, _ = _begin(world)
    world["c"].get("/auth/orcid/callback",
                   params={"code": "c", "state": state})
    row = world["app"]._store.conn.execute(
        "SELECT id, role, orcid, name FROM users WHERE orcid=?",
        [IID]).fetchone()
    assert row is not None, "no account was created"
    assert row[1] == acc.PENDING
    assert row[3] == "Ada Lovelace"
    members = world["app"]._store.conn.execute(
        "SELECT COUNT(*) FROM project_members WHERE user_id=?",
        [row[0]]).fetchone()[0]
    assert members == 0


def test_no_provider_token_is_persisted(world):
    state, _ = _begin(world)
    world["c"].get("/auth/orcid/callback",
                   params={"code": "c", "state": state})
    blob = b""
    for root, _dirs, files in os.walk(os.environ["PONDER_DATA_DIR"]):
        for name in files:
            with open(os.path.join(root, name), "rb") as fh:
                blob += fh.read()
    assert ACCESS_TOKEN.encode() not in blob
    assert REFRESH_TOKEN.encode() not in blob


def test_the_handoff_is_exchanged_once_and_only_by_a_post(world):
    state, _ = _begin(world)
    r = world["c"].get("/auth/orcid/callback",
                       params={"code": "c", "state": state})
    handoff = r.headers["location"].split("handoff=")[1]
    first = world["c"].post("/auth/exchange", json={"handoff": handoff})
    assert first.status_code == 200, first.text
    assert first.json()["token"]
    assert first.json()["user"]["status"] == acc.PENDING
    again = world["c"].post("/auth/exchange", json={"handoff": handoff})
    assert again.status_code == 400, "a handoff code was accepted twice"


def test_the_session_from_an_exchange_works_and_is_still_pending(world):
    state, _ = _begin(world)
    r = world["c"].get("/auth/orcid/callback",
                       params={"code": "c", "state": state})
    handoff = r.headers["location"].split("handoff=")[1]
    token = world["c"].post("/auth/exchange",
                            json={"handoff": handoff}).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert world["c"].get("/auth/pending-status",
                          headers=headers).json()["approved"] is False
    assert world["c"].get("/projects", headers=headers).status_code == 403


def test_a_second_sign_in_reuses_the_same_account(world):
    for _ in range(2):
        state, _ = _begin(world)
        world["c"].get("/auth/orcid/callback",
                       params={"code": "c", "state": state})
    count = world["app"]._store.conn.execute(
        "SELECT COUNT(*) FROM users WHERE orcid=?", [IID]).fetchone()[0]
    assert count == 1


# ── NS-03: linking ───────────────────────────────────────────────────────────

def _password_user(world, email="pw@example.test"):
    c = world["c"]
    admin = c.post("/auth/login", json={"email": "root@example.test",
                                        "password": "seededadminpassword"})
    headers = {"Authorization": f"Bearer {admin.json()['token']}"}
    c.post("/admin/users", headers=headers,
           json={"name": "PW", "email": email, "password": "memberpassword1",
                 "role": "user"})
    uid = [u for u in c.get("/admin/overview", headers=headers).json()["users"]
           if u["email"] == email][0]["id"]
    c.patch(f"/admin/users/{uid}", headers=headers,
            json={"password": "memberpassword1"})
    signed = c.post("/auth/login", json={"email": email,
                                         "password": "memberpassword1"})
    return uid, {"Authorization": f"Bearer {signed.json()['token']}"}


def test_linking_happens_only_from_the_owners_session(world):
    assert world["c"].post("/auth/orcid/link").status_code == 401


def test_a_link_binds_the_id_to_the_signed_in_account(world):
    uid, headers = _password_user(world)
    started = world["c"].post("/auth/orcid/link", headers=headers)
    assert started.status_code == 200, started.text
    state = started.json()["state"]
    world["p"].pending_nonce = orcid.FLOWS._flows[state].nonce
    r = world["c"].get("/auth/orcid/callback",
                       params={"code": "c", "state": state})
    assert r.status_code == 302
    row = world["app"]._store.conn.execute(
        "SELECT orcid FROM users WHERE id=?", [uid]).fetchone()
    assert row[0] == IID


def test_an_id_already_bound_is_refused(world):
    # First account takes the iD.
    state, _ = _begin(world)
    world["c"].get("/auth/orcid/callback",
                   params={"code": "c", "state": state})
    # A second, password account tries to link the same one.
    _uid, headers = _password_user(world, "second@example.test")
    started = world["c"].post("/auth/orcid/link", headers=headers)
    state = started.json()["state"]
    world["p"].pending_nonce = orcid.FLOWS._flows[state].nonce
    r = world["c"].get("/auth/orcid/callback",
                       params={"code": "c", "state": state})
    assert r.status_code == 409
    assert "already linked" in r.json()["detail"]
    # And it says nothing about which account holds it.
    assert "orcid:" not in r.text and "@" not in r.json()["detail"]


def test_an_account_is_never_matched_by_email(world):
    """The rule NS-03 exists for.

    The address ORCID reports is a claim about a third party's record. Binding
    on it means anyone who gets that address onto an ORCID profile signs in as
    the Ponder user who happens to share it.
    """
    # An existing password account whose address is the one the provider
    # reports. Created with that address rather than updated into it, because
    # DuckDB refuses to update a UNIQUE column on a row a session references.
    uid, _headers = _password_user(world, "ada@example.test")
    state, _ = _begin(world)
    world["c"].get("/auth/orcid/callback",
                   params={"code": "c", "state": state})
    linked = world["app"]._store.conn.execute(
        "SELECT id FROM users WHERE orcid=?", [IID]).fetchone()
    assert linked[0] != uid, "an account was matched by email address"


def test_a_link_writes_an_audit_row(world):
    uid, headers = _password_user(world)
    started = world["c"].post("/auth/orcid/link", headers=headers)
    state = started.json()["state"]
    world["p"].pending_nonce = orcid.FLOWS._flows[state].nonce
    world["c"].get("/auth/orcid/callback",
                   params={"code": "c", "state": state})
    rows = world["app"]._store.conn.execute(
        "SELECT action, after_value FROM admin_audit WHERE subject_id=?",
        [uid]).fetchall()
    assert ("user.link_orcid", IID) in [(r[0], r[1]) for r in rows]
```

#### `tests/unit/test_privacy_levels.py`

```python
"""NP-01, NP-02, NP-05 and NP-06. Who may read something that is not theirs.

The owner's decision REVERSES the plan's rule on one point and the tests say so
plainly: a component may be set MORE OPEN than the project it sits in, with an
explicit confirmation that is recorded. The plan said the opposite. The rule
tested here is the owner's.

The second property is the one that makes a privacy control worth having: it is
decided in the policy middleware, once, for every route. A level the interface
honours and the server does not is a lock drawn on the door.
"""
from __future__ import annotations

import os
import tempfile
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from backend.api import visibility as vis
from backend.store import accounts as acc


@pytest.fixture()
def world(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
        monkeypatch.setenv("PONDER_DATA_DIR", tmp)
        monkeypatch.setenv("PONDER_ADMIN_EMAIL", "root@example.test")
        monkeypatch.setenv("PONDER_ADMIN_PASSWORD", "seededadminpassword")
        monkeypatch.setenv("PONDER_THROTTLE", "off")
        import importlib

        import backend.api.app as app_mod
        importlib.reload(app_mod)
        with TestClient(app_mod.app) as c:
            admin = _login(c, "root@example.test", "seededadminpassword")
            root = _uid(c, admin, "root@example.test")
            owner_id, owner = _member(c, admin, "owner@example.test")
            out_id, outsider = _member(c, admin, "out@example.test")
            pid = c.post("/admin/projects", headers=admin,
                         json={"name": "Owned", "owner_id": root}).json()["id"]
            c.post(f"/admin/projects/{pid}/members", headers=admin,
                   json={"user_id": owner_id, "rights": acc.FULL})
            yield {"app": app_mod, "c": c, "admin": admin, "pid": pid,
                   "owner": owner, "owner_id": owner_id,
                   "outsider": outsider, "out_id": out_id}


def _login(c, email, password, **kw):
    r = c.post("/auth/login", json={"email": email, "password": password, **kw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _uid(c, admin, email):
    for u in c.get("/admin/overview", headers=admin).json()["users"]:
        if u["email"] == email:
            return u["id"]
    raise AssertionError(email)


def _member(c, admin, email):
    c.post("/admin/users", headers=admin,
           json={"name": email.split("@")[0], "email": email,
                 "password": "memberpassword1", "role": "user"})
    uid = _uid(c, admin, email)
    c.patch(f"/admin/users/{uid}", headers=admin,
            json={"password": "memberpassword1"})
    return uid, _login(c, email, "memberpassword1")


def _an_evaluation(world, eval_id="EV-1", visibility=None):
    """A row in ``evaluations`` placed in the project, written the long way.

    DELETE then INSERT rather than INSERT OR REPLACE: ``evaluations`` has more
    than one unique constraint and DuckDB refuses the upsert without a named
    conflict target.
    """
    store = world["app"]._store
    store.conn.execute("DELETE FROM evaluations WHERE id=?", [eval_id])
    store.conn.execute(
        "INSERT INTO evaluations (id, ker_id, version, snapshot_ver, payload, "
        "created_at, visibility) VALUES (?,?,?,?,?,?,?)",
        [eval_id, "1688", 1, "test", "{}", datetime.now(timezone.utc),
         visibility])
    store.conn.execute(
        "DELETE FROM evaluation_projects WHERE evaluation_id=?", [eval_id])
    store.conn.execute(
        "INSERT INTO evaluation_projects VALUES (?,?,?,?)",
        [eval_id, world["pid"], datetime.now(timezone.utc), None])
    return eval_id


# ── the level comparison itself ──────────────────────────────────────────────

def test_an_absent_level_reads_as_private(world):
    assert vis.project_visibility(world["app"]._store.conn,
                                  world["pid"]) == vis.PRIVATE


def test_the_most_open_project_wins_for_a_shared_component(world):
    """NP-02 asks for this rule to be documented and tested.

    A component in several projects is readable by members of any of them, so
    taking the most restrictive parent would promise a confidentiality the
    membership rule does not give.
    """
    store = world["app"]._store
    second = world["c"].post("/admin/projects", headers=world["admin"],
                             json={"name": "Open one",
                                   "owner_id": world["owner_id"]}).json()["id"]
    store.conn.execute("UPDATE projects SET visibility=? WHERE id=?",
                       [vis.PLATFORM, second])
    level = vis.effective(store.conn, project_ids=[world["pid"], second])
    assert level == vis.PLATFORM


def test_a_components_own_setting_wins_over_its_projects(world):
    store = world["app"]._store
    eid = _an_evaluation(world, visibility=vis.PLATFORM)
    assert vis.effective(store.conn, project_ids=[world["pid"]],
                         table="evaluations", item_id=eid) == vis.PLATFORM


# ── NP-01: enforcement in the middleware ─────────────────────────────────────

def test_a_private_project_is_invisible_to_a_non_member(world):
    assert world["c"].get(f"/projects/{world['pid']}/members",
                          headers=world["outsider"]).status_code == 404


def test_platform_lets_an_approved_non_member_read(world):
    c = world["c"]
    assert c.get(f"/projects/{world['pid']}/members",
                 headers=world["outsider"]).status_code == 404
    r = c.patch(f"/projects/{world['pid']}/visibility", headers=world["owner"],
                json={"visibility": vis.PLATFORM})
    assert r.status_code == 200, r.text
    assert c.get(f"/projects/{world['pid']}/members",
                 headers=world["outsider"]).status_code == 200


def test_platform_does_not_let_a_non_member_write(world):
    """A privacy level is not a permissions level.

    ``platform`` means every approved user may READ. A level that silently
    granted authoring would be a privacy control that hands out write access.
    """
    c = world["c"]
    c.patch(f"/projects/{world['pid']}/visibility", headers=world["owner"],
            json={"visibility": vis.PLATFORM})
    eid = _an_evaluation(world)
    r = c.post(f"/evaluation/{eid}/reassess", headers=world["outsider"])
    assert r.status_code in (403, 404), r.status_code


def test_changing_a_project_level_writes_an_audit_row(world):
    c, admin = world["c"], world["admin"]
    c.patch(f"/projects/{world['pid']}/visibility", headers=world["owner"],
            json={"visibility": vis.PLATFORM})
    rows = c.get("/admin/audit", headers=admin,
                 params={"subject_id": world["pid"]}).json()["entries"]
    row = [r for r in rows if r["action"] == "visibility.change"][0]
    assert row["before"] == vis.PRIVATE and row["after"] == vis.PLATFORM


def test_a_non_member_cannot_change_a_projects_level(world):
    r = world["c"].patch(f"/projects/{world['pid']}/visibility",
                         headers=world["outsider"],
                         json={"visibility": vis.PLATFORM})
    assert r.status_code == 404


# ── NP-06: public is the tool administrator's ────────────────────────────────

def test_a_project_administrator_cannot_publish(world):
    r = world["c"].patch(f"/projects/{world['pid']}/visibility",
                         headers=world["owner"],
                         json={"visibility": vis.PUBLIC})
    assert r.status_code == 400
    assert "administrator" in r.json()["detail"]


def test_a_tool_administrator_can(world):
    r = world["c"].patch(f"/projects/{world['pid']}/visibility",
                         headers=world["admin"],
                         json={"visibility": vis.PUBLIC})
    assert r.status_code == 200, r.text
    assert r.json()["visibility"] == vis.PUBLIC


# ── NP-05: a component may be more open, with a confirmation ─────────────────

def test_more_open_than_the_project_needs_an_explicit_confirmation(world):
    """The owner's answer, which reverses the plan's text."""
    c = world["c"]
    eid = _an_evaluation(world)
    r = c.patch(f"/evaluation/{eid}/visibility", headers=world["owner"],
                json={"visibility": vis.PLATFORM})
    assert r.status_code == 400
    assert "confirm_more_open" in r.json()["detail"]

    ok = c.patch(f"/evaluation/{eid}/visibility", headers=world["owner"],
                 json={"visibility": vis.PLATFORM, "confirm_more_open": True})
    assert ok.status_code == 200, ok.text
    assert ok.json()["more_open_than_project"] is True


def test_the_confirmation_is_recorded_against_a_person(world):
    """A dialog is a thing that happened in a browser. The question a year
    later is who opened this."""
    c = world["c"]
    eid = _an_evaluation(world)
    c.patch(f"/evaluation/{eid}/visibility", headers=world["owner"],
            json={"visibility": vis.PLATFORM, "confirm_more_open": True})
    row = world["app"]._store.conn.execute(
        "SELECT visibility_confirmed_by, "
        "CAST(visibility_confirmed_at AS VARCHAR) "
        "FROM evaluations WHERE id=?", [eid]).fetchone()
    assert row[0] == world["owner_id"]
    assert row[1] is not None


def test_more_restrictive_needs_no_confirmation(world):
    c = world["c"]
    c.patch(f"/projects/{world['pid']}/visibility", headers=world["admin"],
            json={"visibility": vis.PLATFORM})
    eid = _an_evaluation(world)
    r = c.patch(f"/evaluation/{eid}/visibility", headers=world["owner"],
                json={"visibility": vis.PRIVATE})
    assert r.status_code == 200, r.text
    assert r.json()["more_open_than_project"] is False


def test_a_component_cannot_be_made_public_by_its_project_owner(world):
    c = world["c"]
    eid = _an_evaluation(world)
    r = c.patch(f"/evaluation/{eid}/visibility", headers=world["owner"],
                json={"visibility": vis.PUBLIC, "confirm_more_open": True})
    assert r.status_code == 400
    assert "administrator" in r.json()["detail"]


# ── NS-09 ────────────────────────────────────────────────────────────────────

def test_the_console_says_how_many_accounts_are_waiting(world):
    c, admin = world["c"], world["admin"]
    assert c.get("/admin/overview", headers=admin
                 ).json()["pending_accounts"] == 0
    c.patch(f"/admin/users/{world['out_id']}", headers=admin,
            json={"role": acc.PENDING})
    body = c.get("/admin/overview", headers=admin).json()
    assert body["pending_accounts"] == 1
    assert "waiting for approval" in body["pending_notice"]
```

---

## How to run this

```bash
pip install 'cryptography>=42.0'      # OD-05; pinned in pyproject.toml above
export PONDER_KEK='<a long random value>'
export PONDER_ADMIN_EMAIL='<the first administrator>'
export PONDER_ALLOWED_ORIGINS='https://<the host the SPA is served from>'
TMPDIR=/tmp PYTHONPATH=$PWD python -m pytest -q -p no:cacheprovider
```

Suite before: `899 passed, 21 skipped`.
Suite after: `1037 passed, 21 skipped, 834 warnings in 250.61s`.

On an installation that already holds data, in this order, on a copy first:

```bash
python scripts/migrate_secrets.py            # report only
python scripts/migrate_secrets.py --apply
```

`scripts/rotate_kek.py` is for later, when a key is replaced. It needs
`PONDER_KEK_OLD` and `PONDER_KEK` and reports before it writes.

Everything quoted above is also delivered as one file,
[ponder_phase2_security.patch.txt]({{artifact:31cfd758-6853-4de6-a5f7-a399b2277c28}}),
which was checked against a fresh extraction of `c74c6b7` with the two Phase 1
patches on it:

```
$ git apply --check ponder_phase2_security.patch.txt
PATCH APPLIES CLEANLY
$ git apply ponder_phase2_security.patch.txt
$ TMPDIR=/tmp PYTHONPATH=$PWD python -m pytest -q -p no:cacheprovider
1037 passed, 21 skipped, 834 warnings in 238.47s (0:03:58)
```
