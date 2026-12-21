# Ponder: Roadmap

Gap report against the AOP Developers' Handbook, FAIR principles and the AOP literature (what
Ponder handles well, implements, does weakly, and lacks, with a prioritised plan):
[PONDER_vs_AOP_Handbook_FAIR_gap_report.md](PONDER_vs_AOP_Handbook_FAIR_gap_report.md)
(PDF: [PONDER_vs_AOP_Handbook_FAIR_gap_report.pdf](PONDER_vs_AOP_Handbook_FAIR_gap_report.pdf)).
Status update and checklist of 2026-12-21, one line per gap with status, evidence and stage of work:
[PONDER_vs_AOP_Handbook_FAIR_gap_checklist.md](PONDER_vs_AOP_Handbook_FAIR_gap_checklist.md)
(PDF: [PONDER_vs_AOP_Handbook_FAIR_gap_checklist.pdf](PONDER_vs_AOP_Handbook_FAIR_gap_checklist.pdf)).

## Backup, download and restore

Decided 2026-12-22. Manual backups with 90-day retention, all databases and the erasure ledger in the set,
zip and KEK download behind password re-authentication, a history file, failure alerts, and a restore
rehearsal (audit O-01). Full plan: [PLAN_backup.md](PLAN_backup.md). Runbook: [../BACKUP_RESTORE.md](../BACKUP_RESTORE.md).

Future work:
- Backup encryption (the zip and at rest).
- Automatic backup scheduler.
- E-mail notification of backup failure and of scheduled backups.
- Off-server copy (restic, S3-compatible), encrypted.
- KEK custody with two people.
- Recurring quarterly restore rehearsal.

## Privacy notice and deployment requirements (future)

Raised 2026-12-22. Not started; both wait for the owner.

- Review [PRIVACY_NOTICE.md](../legal/PRIVACY_NOTICE.md) and settle every **[COUNSEL]** marker. Then link it
  again from the footer. The page already exists at `#/privacy` and nothing links to it: the link is the
  last step (`Footer.tsx`, after the Contact link; restore the first test in `PrivacyPage.test.tsx`
  so it expects the link).
- Document TLS and disk encryption as deployment requirements, with a Caddy example: HTTPS at a reverse
  proxy in front of the loopback port, `PONDER_ENV=production` (which turns on HSTS and refuses a start
  without `PONDER_ALLOWED_ORIGINS` and the KEK), an encrypted disk or volume for `data/` and `backups/`,
  and the proxy's own log and retention. Today the repository carries no proxy or TLS configuration and no
  disk-encryption note, and `compose.yaml` cites a `scripts/deploy.sh` that does not exist: write it or fix
  the references. Related audit items: LS-06 and O-03 in `docs/audit/2026-12-02/DEPLOYMENT_SECURITY.md`.

## AOP workspace revision, APA references and used-references lists

Done 2026-12-21. The owner's request, verbatim: [AOP_workspace_revision_request.md](AOP_workspace_revision_request.md).
Plan, decisions and checks: [PLAN_aop_workspace_revision.md](PLAN_aop_workspace_revision.md). It also adds an APA 7
engine for in-text citations and reference lists, lists of references used and not used (with the reason) in every
report and log, a cancel fix, a Platform notice for the API key, and downloads of key events that carry the
user's edits. These apply to new assessments only; stored assessments and their references are not rewritten.

## Console pages rework

Started 2026-12-18. The project pages load inside the console and are redesigned, cancelling an
assessment aborts at once, and the KER, KE and AOP pages hide the console panel behind a button.
Full plan: [PLAN_console_pages_rework.md](PLAN_console_pages_rework.md).
Site map navigation and build status (2026-12-21, uncommitted): [site_map_plan.md](site_map/site_map_plan.md#build-status-2026-12-21).

## Fourth week of December 2026: Projects and the project console

Full plan: [PLAN_project_console.md](PLAN_project_console.md). User walkthrough, today and target:
[UX_project_console_walkthrough.md](UX_project_console_walkthrough.md).

**Status (2026-12-15):** steps 1–8 are built, reviewed and committed on branch `project-console` (head `8b6ceef`),
in a separate worktree so the database-split session is untouched. Step 0 was dropped (the split session owns that
work). Rebased onto the database split on 2026-12-16 (`merge-2026-12-11`); the console migrations are now
33 to 36, each with its file (`dbs=`). Detail:
[PROJECT_CONSOLE_STATUS.md](PROJECT_CONSOLE_STATUS.md). Questions waiting on the owner:
[OPEN_DECISIONS.md](OPEN_DECISIONS.md). How to continue: [RESUME_project_console.md](RESUME_project_console.md).

**Owner answers (2026-12-16):** recorded in [OPEN_DECISIONS.md](OPEN_DECISIONS.md). Added to the plan:

- **Last week of December 2026:**
  - Custom-KER edit mode and a KE editor (AOP "Reassess" and "Edit info" keep opening the AOP workspace until then).
  - KE topic completeness: compare the AOP-Wiki KE page with the KER assessment run and add every missing topic
    to the run, so KE content is complete ([KE_TOPIC_GAP.md](KE_TOPIC_GAP.md)). KEs stay read-through, no run of their own.
  - Rating overrides on KERs and AOPs only; reviewer bound to the signed-in user.
  - Private entries not discoverable from other projects (strategy previews, search, suggestions, bank).
  - **Still open (stays on the roadmap, owner confirmed 2026-12-16):** which ontologies the annotation dropdown offers, and in what order (PC-7).
- **First week of January 2027:** build the public demo project content (read-only, anonymised, signed-in viewing
  only). Any demo export must remove author names and all personal data completely.
- Rebase onto the database split: done 2026-12-16, awaiting review and merge.

After sign-in the user lands in the app console. A project holds users, AOPs, KEs and KERs. A new project opens
on a settings page. Entering a project opens the project console, from which every action is reachable.
Builds on the database split above: new code uses the per-file allocator and catalogue mapping, never file names.

### Decisions (2026-12-15)

- Any approved user can create a project (reverses OD-02). The creator is the owner. Roles are per project.
- Sharing has two states in the project UI: private (project members only) and platform (all approved users).
  Only members with full access change it. Public stays, but only as a read-only demo project set by a tool
  administrator, with all user data anonymised.
- Custom KEs, KERs and AOPs, their assessments and extracted statements are private by default, never enter the
  Evidence bank or a second project unless the owner shares that item (supersedes NP-07 for custom entities).
- "Annotations" are three things, and reassessment takes all of them into account: ontology-term annotations
  (script-based annotators suggest through autocomplete, the user picks the ontology from a fixed list), rating
  overrides (exist), and free-text notes.
- KE content comes from KER assessments. Whether a KE also gets its own run route is to be confirmed.

### Rollout (each step ships alone)

0. ~~Land the uncommitted split-database work~~ Struck: the database-split session owns it. The rebase of
   `project-console` follows only on the owner's order.
1. Identity and tagging: custom KE, KER and AOP ids allocated (PK, PR, PA), opaque and retired-id aware, with
   old slug and `user:` ids kept as aliases; one origin tag (`aopwiki`, `ponder`, `legacy-custom`) used
   everywhere including exports; remove the unused PKU/PRU scheme; add `authored_ker_id` to the project
   resolver; require an explicit project when creating a custom item.
2. Projects and owner: `POST /projects` for approved users, `PATCH /projects/{id}` (name, description, start
   mode, owner only), owner transfer, `projects.start_mode` (aop, ker or empty, informational), audit rows,
   rights documentation regenerated.
3. Privacy: visibility column on KE assessments and authored entities; one visibility route per kind
   (full access only); custom items created private and kept to one project; bank reuse, listing and
   statistics skip custom and private sources; public demo project read-only with anonymised output (tested
   with a seeded-PII scan).
4. Project summary API: `GET /projects/{id}/summary` with AOP, KER and KE rows (ponder id, origin, title,
   visibility, rating, last run, blockers) and the actions the caller may take; KE rows link to the KER
   assessments they come from.
5. Annotations: notes table; annotator scripts behind a suggest endpoint with a fixed ontology list; term
   annotations stored with provenance; overrides surfaced; reassessment reads all three and the evaluation
   record states what it considered.
6. Interface shell: remove the word "Console" from the top bar (the Console header, the "← Console" button,
   "Admin console" and its labels; update the tests); the header project name becomes a switcher to the project
   console.
7. Interface flow: project settings page (name, description, start as KER project or AOP project, not
   exclusive; owner edits later); project console at `#/project/<id>` with the three content tables, privacy
   toggle (the existing `VisibilityControl`, now mounted), ponder id, origin and private badges, and per-row
   actions: run assessment, annotate, reassess, review, visualise AOP, edit KE, KER or AOP information, export.
   "Open project" lands here. The open AOP is remembered per project. Demo project shows a read-only banner.
8. Documents and tests: data dictionary, decisions log, walkthrough.

Order: 0, then 1, then 2 and 3, then 4, then 5 and 6, then 7, then 8.

### Done when

- The word "Console" is gone from the top bar and sign-in lands in the app console.
- An approved user creates a project, lands on its settings page, and the owner can edit and transfer it.
- The project console lists AOPs, KEs and KERs and every action above is reachable from it.
- Private and platform sharing work on AOP, KE and KER assessments for full-access members only; custom items
  are private by default and never in the bank or a second project (tested).
- No custom id is derived from a title or collides, and the origin tag is the same in the interface and exports.
- The public demo project is read-only and holds no user data (tested).
- Notes, term annotations and overrides are used by reassessment and recorded in the evaluation.
- The backend and frontend suites pass.

## Third week of December 2026: Separate the databases

Full plan, revised after expert review: [PLAN_database_separation.md](PLAN_database_separation.md)

Split the single DuckDB (`data/assessments.duckdb`) into three files plus a secrets store. One server
process opens `assessments.duckdb` and attaches the other two.

| Store | Contents |
|---|---|
| `assessments.duckdb` | KER, KE and AOP assessments and the reference and provenance tables they depend on (ontology, catalogue, methods, entity aliases and crosswalks, snapshots, authored KEs, KERs and AOPs, `corpus_manifest`). Full-text articles are not stored in any database (see the next item). |
| `statements.duckdb` | `grounded_statements`, `statement_bank`, `user_validations` |
| `users.duckdb` | `users`, `sessions`, `projects`, `project_members`, `evaluation_projects`, `project_items`, `membership_requests`, rights tables, `admin_audit` |
| secrets store (file) | saved per-user API keys (ciphertext) and provider credentials; the key-encryption key stays outside the data directory |

Each file has its own `schema_meta` and its own public-id allocator.

### Decisions

- Project members keep seeing names next to validation votes. Public responses and exports carry only the user id.
- Deleting a user leaves a tombstone row (id and deletion date). Name, e-mail, ORCID and password hash are cleared.
- Deposits carry no user ids.
- `projects`, `evaluation_projects` and `project_items` stay in `users.duckdb`.

### Rollout (each step ships alone)

1. Derive the validation reviewer id from the authenticated caller, and remove e-mails from logs.
2. Per-cursor `search_path`, a target-file argument in the migration runner, and empty attached files behind a flag (`PONDER_SPLIT_DB`, on by default from step 6).
3. Move saved API keys to the secrets store.
4. Run the resumable split on a copy first, fix the `save_evaluation` write order (assessments, statements, then project links), and add the reconciliation check. *Built (flag-gated, not yet run on the live file): `backend/store/split_db.py`, `reconcile.py`, `backup_set.py`; see the runbook in PLAN_database_separation.md.*
5. Membership-checked name lookup, id-only public responses, user tombstone, and the filtered release export.
6. Make the flag the default and remove it after one release. *Built: the default is on, `PONDER_SPLIT_DB=0` is the escape hatch; remove the flag after one release. Per-file data dictionary, privacy notice and ops notes done.*

### Done when

- A fresh start creates the three files, and a start from a legacy single file runs the split.
- Per-table hashes match before and after, and re-running the split changes nothing.
- Saved API keys are absent from `users.duckdb` and its write-ahead log.
- Public payloads and exports contain no name, e-mail, ORCID or user id (tested), and deposits are filtered to public records.
- Reconciliation repairs orphans after a mid-save and a mid-split kill.
- The backend and frontend suites pass.

## December 2026: Statement engine

Full plan: [PLAN_statement_engine.md](PLAN_statement_engine.md)

Statements become short claims with one evidence item per paper, placed in a KER, KE or AOP by a
use row that carries the topic, stance and counter reason. Votes are global per statement, study
design is recorded per paper, similar claims are matched across papers, and papers that share a
source are counted once. Phases P1 to P9 are built and merged; AOP 277 is the first assessment
run on the new engine, and its results decide the remaining caps.

## December 2026: Methods catalogue

Full plan: [PLAN_methods_catalogue.md](PLAN_methods_catalogue.md)

Specialist review of missing method information (units, upper limit of quantification, replicates,
controls, identifiers, custom-method safeguards):
[METHODS_missing_information.md](METHODS_missing_information.md)

Owner decisions on that review and the build order (methods stay study-agnostic):
[PLAN_methods_missing_information.md](PLAN_methods_missing_information.md)

Methods are listed per KE, member-scoped, with limits of detection and quantification, controls and
validation state. Phases 1 to 5 are built (Methods tab, member scoping, extraction from papers,
curation, KE coverage view, export), plus hand-entered custom methods with private, project and
platform visibility. The first extraction against a real model is still to run.

## Third week of December 2026: Full text only for open licences, only for the session

Full plan: [PLAN_fulltext_cache.md](PLAN_fulltext_cache.md)

Retrieved full-text articles leave the assessments database. They are cached in memory, per login
session, only when the article's licence is a known open one, and the cache is emptied when the
session closes. Non-open-access text is never downloaded and never cached. Ponder keeps derived data:
identifiers, licence, hashes, the cited quotes, annotations and its own assessments. Export bundles
carry no full text, and quotes in them are capped.

### Rollout (7a and 7b land before the live split, 7c before any deposit)

7a. Licence module and gate inside the Europe PMC client, refusing before any download (including the
    retry-unread route), PMCID validation, licence fields on article metadata and the corpus manifest.
7b. Memory-only session cache, one purge point for every way a session ends, an expiry sweeper, removal
    of `pmcid_cache` from the databases by migration, and scrubbing of old copies. Lands before the split
    is made live, so the split never copies unlicensed text.
7c. Source licence and a verification hash on every quote, one function that decides how a quote leaves
    (by licence), per-reference licence on exports, replay and corpus-verifier rework, guard tests and
    the notices.

### Decisions open

Allowed licences (decided: no commercial instance is planned, so cache CC0, PD, CC BY, CC BY-SA and the non-commercial CC BY licences; release full quotes for CC0, PD, CC BY; no-derivatives licences wait for counsel),
open-access articles with an unreadable licence (default: not downloaded), quote handling (default: kept,
released by licence), idle limit (default 60 minutes, 8 hours absolute), logout during a run (default: the
cache is cleared and the run continues) and cache scope (default: per login session). See the plan.

### Done when

- No database file or backup contains article body text, and `pmcid_cache` no longer exists.
- No request for article text is made for an unknown, non-open or malformed id (tested, including
  retry-unread and replay).
- The cache is empty after logout, expiry, admin revocation, account disabling and restart (tested).
- Export bundles contain no JATS markup, and no quote longer than the cap unless its licence allows it
  (tested).
- Every stored quote carries its source licence.
- The backend and frontend suites pass.

## Second week of January 2027: ORCID login

- Finish and enable the ORCID sign-in flow (`backend/api/orcid.py`) alongside the existing
  password login.
- Let existing accounts link an ORCID iD.
- Show the affiliation stated in the user's ORCID record on their profile (read-only). Nothing is
  shown if ORCID has none or no ORCID is linked.
- Remove the free-text affiliation field and drop `users.affiliation`.
- Decide whether a "verified human" must have a linked ORCID.
