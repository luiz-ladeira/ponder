# Ponder: privacy notice

**Version:** 0.1-draft · **Date:** 2026-12-10 · **Status: DRAFT. NOT IN FORCE.**

> **Not reviewed by a lawyer. Must not be published in this state.** Clauses marked
> **[COUNSEL]** hold a decision that the Operator and its legal advisers must make. This
> notice forms part of the [Terms of Service](TERMS_OF_SERVICE.md) and uses its definitions.

---

## 1. Who is responsible

**[COUNSEL]** The data controller is the Operator (owner decision OD-24), which is not yet
named. Its postal address, a contact address for privacy questions, and the contact details
of a Data Protection Officer where one is required, go here. The Operator must fill these in
before publication.

**Proposed default (to be confirmed by counsel):** the Operator is the university body that
runs the instance, named with a postal address and a monitored privacy mailbox. Hosting: name
the university virtual-machine host and any hosting agreement before publication.

## 2. Scope

This notice covers personal data processed by this Ponder instance. It does not cover the
literature Ponder reads, which is published scientific work, and it does not cover a User's
own contract with an LLM provider when the User supplies their own key.

## 3. What is processed, why, and on what basis

| Data | Source | Purpose | Legal basis **[COUNSEL]** | Retention |
|---|---|---|---|---|
| Name, email address, affiliation | The User, at sign-up | Create and administer the account | Art. 6(1)(b) contract | Until deletion; then cleared, leaving a tombstone (clause 3A) |
| ORCID iD and the ORCID sign-in token | ORCID, with the User's authorisation | Authenticate the User, attribute contributions | Art. 6(1)(b) contract | **Not live:** ORCID sign-in is switched off (planned January 2027, on request). The column exists, empty; any value is cleared at deletion |
| Password hash, where a password is set | The User | Authenticate the User | Art. 6(1)(b) contract | Until deletion; then cleared |
| Account state and its history (`pending`, `rejected`, `user`, `admin`, and a disabled flag) | The instance | Administer membership and approval | Art. 6(1)(b) contract | Until deletion. A rejected account keeps its e-mail address so that it cannot register again |
| Session records: a digest of the session token, the user id, start and expiry times, and an encrypted per-session provider key | The instance | Keep the session, detect abuse | Art. 6(1)(f) legitimate interests | A session expires after 14 days; deleted at erasure. **[COUNSEL]** Confirm the period. *Proposed default (to be confirmed by counsel): 14 days.* |
| Audit log of actions on shared records, with the acting User's identifier | The instance | Traceability of changes to shared scientific records | Art. 6(1)(f) legitimate interests | Kept after deletion. The acting User's name, e-mail and ORCID are removed from the row; the user id stays **[COUNSEL]** |
| Validation decisions in the Evidence bank, with the deciding User's identifier | The User | Show who judged a statement, and resolve disagreements | Art. 6(1)(f) legitimate interests | Kept after deletion, attributed by the user id only (clause 6) |
| LLM provider API key supplied by the User | The User | Run that User's assessments | Art. 6(1)(b) contract | Until the User removes it or the account is deleted (then removed with the secrets entry) |
| Prompts, notes, term annotations and authored text | The User | Produce the assessment the User asked for | Art. 6(1)(b) contract | Until deleted by the User, subject to clause 6 |
| Project names, descriptions, membership and join-request reasons | The User | Run shared projects | Art. 6(1)(b) contract | Personal-adjacent data. Memberships and requests are deleted at erasure; project records stay keyed by user id |
| Operational logs | The instance | Operate and secure the service | Art. 6(1)(f) legitimate interests | Hold user ids, not names or e-mail addresses |

**Storage of provider keys.** Saved provider API keys are encrypted at rest (AES-GCM under a
key-encryption key held outside the data directory in a production installation, with the ciphertext bound to the user id)
and kept in a secrets file beside the database, outside the user table. A provider key that the User does not save is held, encrypted, in the session row until
the session ends. **[COUNSEL]** Custody of the key-encryption key (who holds it, and how it is
rotated) is for the Operator to state. *Proposed default (to be confirmed by counsel): the
Operator holds the key-encryption key outside the data directory and rotates it at least
yearly and after any suspected exposure.*

**Full text of publications.** Full text under an open licence (CC0, public domain, CC BY,
CC BY-SA, CC BY-NC, CC BY-NC-SA) is held only in the server's memory for the length of one
login session, with a maximum age of 8 hours and an idle limit of 60 minutes, which is
shorter than the 14-day session. Full articles are not stored in any database, backup or export; short verbatim quotations that
support a statement are stored with the statement (clause 6). A restart empties the cache.
Papers whose licence is unknown or restrictive, including no-derivatives licences, are not
requested; a paper that turns out to carry such a licence after download is discarded unread.

**Cookies, local storage and addresses.** Ponder sets no cookies. The browser's local storage
holds the session token, the active project and interface settings such as panel widths;
nothing there is sent to a third party. The token is needed to keep you signed in and the
settings are your own choices; they stay in your browser, and signing out removes the token
(clearing the browser's site data removes the rest). Client IP addresses are used in memory to rate-limit
sign-in and are lost on restart; a web server placed in front of Ponder may log them, and the
Operator must state its own logging and retention. **[COUNSEL]** Confirm.

### 3A. Deletion, the tombstone and what the identifier is

Deleting a User leaves one row (the tombstone). It keeps the user id, the deletion date, a
fixed placeholder name ("a deleted user"), a placeholder e-mail address
(`deleted+<id>@deleted.invalid`), the account creation time and the role `rejected`, and is marked disabled. The real name, e-mail address,
ORCID iD, password hash, preferences and saved key are cleared; sessions, stream tickets,
project memberships and join requests are deleted, and the secrets entry is removed. The
acting name, e-mail and ORCID in the audit log are cleared. Audit rows are scrubbed for the
fields `email`, `name`, `affiliation` and `orcid` only. A later registration with the same
e-mail address receives a new identifier.

A project owner cannot be erased until ownership is transferred or the project is deleted.
Project records stay keyed by user id. This includes a project's notes and term annotations: they
keep the author's user id only, are readable by members of that project, and are not part of a
release export.

The identifier is a random UUID. It carries no information about the person, and outside the
user database there is no way to link it to a name. Members of the originating project see
the name next to a validation through an authenticated, membership-checked lookup. Records seen by approved Users may carry a user id (for example the author
of an authored record or the person who accepted an assessment as complete); release exports carry
no identifier (deposits carry the word "reviewer"). Members also see the ORCID iD of a validator
where one is stored.
An append-only erasure ledger beside the database holds ids and dates only, so that erasures
can be replayed after a restore. The ledger is included in every backup and is merged with any ledger
already at the restore target before the replay. Erasures made after the last backup are lost if the
volume is lost. Copies taken before an erasure keep the person until they are destroyed.

Administrators can download a backup as a zip, after re-entering their password. Each download is logged
with the administrator's id and time. A downloaded copy leaves the control of the server and holds all
personal data in clear text; the administrator must protect and destroy it under the same retention rule.

**[COUNSEL]** Retention of the erasure ledger. *Proposed default (to be confirmed by counsel):
kept while any older backup exists and for 12 months after the oldest retained backup.*

### 3B. Retention summary

| Item | Where | Retention |
|---|---|---|
| User tombstone (id and deletion date) | `users.duckdb` | Indefinite, so that attribution stays resolvable to "a deleted user" |
| Sessions | `users.duckdb` | 14 days, then expired; deleted at erasure. **[COUNSEL]** *Proposed default (to be confirmed by counsel): 14 days.* |
| Erasure ledger (`<main file>.erasures`: ids and dates) | Beside the database, and included in each backup | **[COUNSEL]** period to be set. *Proposed default (to be confirmed by counsel): while any older backup exists and for 12 months after the oldest retained backup.* |
| Audit log actor id | Audit tables | **[COUNSEL]** *Proposed default (to be confirmed by counsel): 6 years, with name, e-mail and ORCID cleared at erasure.* |
| Backups, and pre-migration and pre-split copies | `backups/`, `*.pre-*`, `*.pre-split-backup-*/` | Hold all personal data until destroyed. Routine backups: 90 days (owner decision, 2026-12-22, pruned automatically after each successful backup). Downloaded zips: the same 90 days, held by the administrator. **[COUNSEL]** expiry of pre-migration and pre-split copies to be set. *Proposed default (to be confirmed by counsel): destroyed within 30 days of a verified migration.* |
| Assessment and statement files | `*.duckdb` (not users) | Shareable only through the filtered release export, never as files |
| Releases (deposits) | `releases/<stamp>/` | No personal data. The release scan checks e-mail addresses and ORCID iDs in every string and user names in person-typed fields, and any user id found anywhere blocks the export. Deposits carry the word "reviewer". The deposit licence is not yet chosen |

## 4. What Ponder does not want

Do not enter personal data, health data about any identifiable person, or confidential
third-party data into prompts, notes, authored entities or any other field. Ponder is for
published literature and mechanistic knowledge. Text entered into those fields is sent to
third parties as described in clause 5.

## 5. Who receives data

Running an assessment sends text outside this instance. The recipients, what each receives,
the purpose and the region are listed in the sub-processor and data-flow register,
[`SUBPROCESSORS.md`](SUBPROCESSORS.md), which forms part of this notice.

In summary: search terms and passages of retrieved publications, together with the User's
own notes and instructions where these enter a prompt, are sent to the LLM provider. The live
processor for prompts and notes is Anthropic. Gemini and OpenAI adapters are planned
after the first release, so in this version they receive nothing (see
[`SUBPROCESSORS.md`](SUBPROCESSORS.md)). Search queries and article identifiers are sent to
the literature services. ORCID sign-in is not live until January 2027. This notice must be
re-issued before `PONDER_ORCID` is switched on, because orcid.org then receives the User's
iD and name.

Where a User supplies their own provider key, the User's own contract with that provider
also governs what the provider does with the text.

## 6. The Evidence bank

A statement extracted from a publication, with its verbatim span and the identifier of the
User who validated or rejected it, becomes visible to every approved User of this instance,
including where it was produced inside a private project. These entries are kept after the
project is deleted and after the account is deleted. Attribution is the user id only: members of the originating project see a name next to a vote through a membership-checked lookup, and after erasure the id resolves to "a deleted user". Release exports carry no identifier.

**[COUNSEL]** This retention is the point of greatest tension with the right to erasure
(GDPR Article 17). State the ground relied on, which is expected to be Article 17(3)(d),
scientific research, and confirm that attribution by an identifier with no name outside the user database (OD-06) is sufficient. *Proposed default (to be confirmed by counsel): rely on Article 17(3)(d),
attribute validations by opaque id, and have counsel confirm whether the id remains personal
data while the users file exists.*

## 7. Transfers outside the EU and the EEA

**[COUNSEL]** Recipients named in the register may process data outside the EU and the EEA.
The transfer mechanism for each recipient, which may be an adequacy decision, Standard
Contractual Clauses, or an EU-region endpoint, must be confirmed against that recipient's
current terms and recorded in the register. No transfer position is asserted in this draft.
*Proposed default (to be confirmed by counsel): Anthropic (United States) under standard
contractual clauses through the provider's terms; Europe PMC (United Kingdom) under the
adequacy decision.*

## 8. Automated decision-making

Ponder uses a large language model to draft assessments of scientific literature. It makes no
automated decision about a person and performs no profiling of Users. Approval of an account
is decided by a human administrator.

## 9. Rights of the data subject

Requests for access and erasure go to the Operator, who answers them by hand; there is no
self-service export route. Subject to the conditions in the GDPR, a User may request access to their personal data,
rectification, erasure, restriction of processing, portability, and may object to processing
based on legitimate interests. A User may also lodge a complaint with a supervisory
authority.

**[COUNSEL]** Name the competent supervisory authority, which follows the Operator's seat,
give the address for requests, and state the response time. Set out the limits that clause 6
and the audit log place on erasure. *Proposed default (to be confirmed by counsel): respond
within one month.*

## 10. Security

Passwords are hashed with scrypt. Session tokens are stored as SHA-256 digests. Saved and
per-session provider keys are encrypted with AES-GCM. The files in the data directory are
restricted to the account that runs Ponder. The server sets standard browser security headers
and rate-limits sign-in.

**[COUNSEL]** Custody of the key-encryption key remains open (see clause 3). Describe only the
measures in force on the day of publication.

## 11. Changes to this notice

A change is notified in the same way as a change to the terms, with the same notice period,
and a new version requires acceptance.
