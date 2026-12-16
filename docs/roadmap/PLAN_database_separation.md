# Split the single DuckDB into assessments / statements / users files + a secrets store (revised after expert review)

**Status (step 6):** steps 1 to 6 are built. The split is the default; `PONDER_SPLIT_DB=0` is the escape hatch for one release. The live migration, the licence gate and the session cache (7a, 7b) are separate steps.

## Context
Everything lives in one DuckDB file (`data/assessments.duckdb`) opened by `CausalityStore`
(backend/store/db.py:423), with one migration chain (`schema_meta`, `register_migration`,
`MIGRATION_MODULES`). The goal is to separate data by owner and lifecycle, and to make the user id
the only link between people and everything else. First version of this plan was approved
2026-12-15; five reviewers (architect, database, security, data steward, FastAPI/tests) then found
errors in it. This revision folds in their findings and four owner decisions. Saved copy to refresh
after approval: docs/roadmap/PLAN_database_separation.md.

## Owner decisions (2026-12-15)
1. **Named votes stay for project members** (OD-P2-07 unchanged): public and export surfaces carry only
   the id; members of the originating project see names via an authenticated, membership-checked lookup.
2. **User deletion = tombstone row** in users.duckdb: keep `id` + `deleted_at`; clear name, email, ORCID,
   password hash; delete sessions, memberships, rights and the secrets entry.
3. **Deposits carry no user ids at all** (role label such as "verified reviewer" if needed).
4. **projects / evaluation_projects / project_items stay in users.duckdb** (cross-file scoping reads).

## Target layout
| Store | Contents |
|---|---|
| `assessments.duckdb` | `evaluations`, `ke_evaluations`, `aop_evaluations`, `aop_ker_links`, authored_*, ontology_*, ke_component, catalogue_* + `method_ke_link`, `source_record`, `wiki_span`, `m2a_field` and the views `catalogue_assay`/`catalogue_observation` (same file as their tables), entity_aliases/xrefs, `entity_term`, `stressor_xref`, `retired_id`, `snapshot_releases`, `ponder_snapshots`, `corpus_manifest` (the full-text cache `pmcid_cache` is NOT here: see [PLAN_fulltext_cache.md](PLAN_fulltext_cache.md)), own `schema_meta` + own id allocator |
| `statements.duckdb` | `grounded_statements`, `statement_bank`, `user_validations`, own `schema_meta` + statement-code allocator |
| `users.duckdb` | `users`, `sessions`, `stream_tickets`, `projects`, `project_members`, `evaluation_projects`, `project_items`, `membership_requests`, `rights_*`, `admin_audit`, own `schema_meta` + project-code allocator |
| secrets store (file) | per-user saved API keys (ciphertext), `settings.json` provider credentials; KEK stays outside the data dir (`PONDER_KEK` / `PONDER_KEK_FILE`) |

Every `CREATE TABLE` in backend/store was cross-checked; the previous plan left about a dozen tables
unassigned.

## Corrections from the review (why the first plan was wrong)
- **`statement_id_seq` is the allocator for all public ids** (project_ids.py:42, entity_ids.py:237,
  method_ids.py:97), so it cannot live only in statements. Each file gets its own allocator table.
- **`user_session` is client-supplied, not a user id** (app.py:433, 3352, 3380, 3606; frontend sends
  `'ui-user'`/`'anonymous'`). Renaming it would mislabel old rows.
- **Encryption:** live scheme is AES-GCM under an external KEK, ciphertext bound to the record
  (accounts.py:374-447, caller_key.py:83,87). `secret.key` is only a dev fallback.
- **Ephemeral session key is per session** (`sessions.api_key_ephemeral`), so a `{user_id: key}` map is
  wrong. Stays in users.duckdb (still encrypted) or in memory; the claim "no key material in
  users.duckdb" is narrowed to "no saved API keys".
- **`CREATE TABLE AS SELECT` drops constraints** (PKs, UNIQUE(ker_id, version), defaults, FKs).
- **No explicit transactions exist today**; the real risk is write order and idempotence.
  `save_evaluation` (db.py:1134-1200) writes users first (`_share`), then evaluations, then statements:
  the opposite of safe order, and a retry stops at "already stored" (db.py:1137-1140).
- **~401 `conn.execute` call sites across 43 files** (not ~140), admin.py alone has 57; `verified_at`
  duplicates the existing `users.approved_at` (entities_db.py:89).
- **The assessments file is NOT publishable as-is**: it holds private-visibility rows and full article
  text (`pmcid_cache`). Publish a filtered export.
- Migrations 1 and 6 already alter tables that will land in different files; `_GLOBAL_MIGRATION_BASE`
  is hard-coded in five modules.

## Design
1. **One process, one connection, three attached files.** Open `assessments.duckdb`, `ATTACH`
   statements and users (aliases `stm`, `usr`). Fail closed if an attached file is missing next to
   existing data (never silently create an empty users file). Open order and a final `CHECKPOINT` of
   all catalogs on close.
2. **Name resolution: per-cursor `search_path`, not a `tables.py` rewrite.** Set `search_path` in the
   `conn` property for every new cursor (it does not carry across cursors). Only DDL and `schema_meta`
   name the catalog explicitly. Add a startup test that fails on duplicate table names across files
   and filter `information_schema` queries (data_dictionary.py:459, methods_db.py:282) by
   `table_catalog`. An unqualified missed name fails loudly ("table not found"); it never reaches the
   wrong file.
3. **Migrations: keep one global numbering**, add a target-file argument to `register_migration`
   (`dbs=(...)`); the runner picks the file, records the version in every touched file's
   `schema_meta`, and checks the ceiling per file (`code_schema_version`). Migrations 1, 6, 13
   run on the legacy layout before the split.
4. **Safe write order** parent-first: assessments, then statements, then users-side links; deletes
   child-first. Fix `save_evaluation` to this order and make it resumable (a retry completes missing
   statements). Add a guard test that no future transaction writes two catalogs.
5. **Reconciliation check** (admin/health, capability-gated): statements without an assessment,
   `project_items`/`evaluation_projects` pointing at missing assessments, ids absent from users, rows
   newer than N s skipped. Defined repair rules; it also runs before any export and after any restore.
   Evaluations without a project link are invisible (fail closed), with a test.
6. **Backups:** all three files plus secrets as one set under one timestamp: write gate, `CHECKPOINT`
   each catalog, copy files and `.wal`, manifest of hashes. Rule: replay erasures after any restore.
   `_pre_migration_copy` (db.py:551) moves to before `duckdb.connect`, for all files, shared timestamp.
   The retained `assessments.duckdb.pre-split-<ts>` holds all PII, keys and hashes: mode 0600, outside any
   exported directory, with an expiry date.

## One-time split (new, resumable, idempotent)
Detect the legacy layout before `check_schema_version` (db.py:483). Steps: backup set; create the three
fresh files by running full DDL (constraints included); `ATTACH` old file read-only as `old`;
`INSERT INTO x (named cols) SELECT ... FROM old.x`, parents before children; per-table row counts plus
hash comparison; write saved API keys to the secrets store and fsync **before** nulling them in the
source; record pre-split migrations as applied in each file; write a durable `split_complete` marker
last; rename old file together with its `.wal` after a checkpoint. Legacy `user_session` values go to a
`legacy_session` column with `user_id` NULL. Rebuild (CTAS + copy) any file that ever held user rows or
keys so deleted bytes are not left in free pages.

## User identity, privacy and release
- `users.id` (uuid4) is the only reference into users.duckdb (plus project ids). Reuse `users.approved_at`
  as "verified"; no new `verified_at`.
- **Bind the reviewer server-side first, as its own change:** derive the id from the authenticated caller,
  drop `user_session` from request models, reject `anonymous` and unapproved ids.
- Personal data (name, email, ORCID, password credential) only in users.duckdb; ORCID login not
  implemented (stays out of scope; roadmap week 2 January 2027). Affiliation column stays until ORCID ships.
- Name lookup endpoint checks project membership of caller and target (no user enumeration oracle);
  listed in the capability matrix with a named refusal.
- Remove emails from INFO logs (admin.py:143,610,797,933; auth.py:341); log the id.
- `admin_audit` keeps actor email/ORCID only in users.duckdb; erasure policy: tombstone nulls them.
- **Deposit/release procedure:** filtered export (public visibility only, no user ids, no full-text
  cache), PII scan including free text (`rationale`, `change_note`, authored text), manifest with schema
  version per file, AOP-Wiki snapshot, git commit, model/prompt versions, file hashes; reconciliation as
  a precondition; licence decision (repository is NOASSERTION); DOI.
- Retention table and a per-file data dictionary (docs/DATA_DICTIONARY.md describes one store).
- Align PRIVACY_NOTICE with code (it says provider keys are unencrypted; the code encrypts them).

## Secrets store
Reuse `encrypt_secret`/`decrypt_secret` unchanged with the user id as bound record; mode 0600, atomic
write (temp + rename), cross-process lock, backed up separately from the KEK; entry deleted on user
removal; new filename added to `PRIVATE_PATTERNS` (accounts.py:665); update caller_key.py,
auth.py (388, 635-656, 680-691), db.py (828/834/854), scripts/migrate_secrets.py, rotate_kek.py.

## Rollout order (each step shippable alone)
1. Bind reviewer server-side; remove emails from logs.
2. Per-cursor `search_path` + target-file arg in the migration runner + empty attached files, flag
   `PONDER_SPLIT_DB=0` (single-file mode unchanged; `DB_PATH` alias kept).
3. Move saved API keys to the secrets store.
4. Run the split behind the flag, first on a copy; fix `save_evaluation` order; add reconciliation.
5. Name lookup endpoint, id-only public responses, erasure/tombstone, release export.
6. Make the flag the default; remove it after one release.

## Critical files
backend/store/db.py (open, attach, migrations, `_pre_migration_copy`, `save_evaluation`,
`_seed_admin`), accounts.py, entities_db.py, polymorphic_statements.py, aop_db.py, ke_db.py,
authored_db.py, project_ids.py, entity_ids.py, method_ids.py, data_dictionary.py, methods_db.py;
api/app.py (3149 vote tally; 433, 3336, 3352, 3380, 3606 reviewer), admin.py, auth.py, caller_key.py,
project_items_routes.py, visibility.py, settings_mgr.py; synthesis/export_bundle.py;
scripts/migrate_secrets.py, rotate_kek.py, verify_corpus.py; compose.yaml; Makefile.

## Tests
Rewrite/extend: test_schema_migrations, test_deploy_safety (backup, compose `DB_PATH`),
test_secrets_at_rest, test_no_secret_in_responses, test_orcid_signin, test_store_concurrency,
test_aop_cancellation. Sibling files named from the DB path stem (`t.statements.duckdb`) so ~50
existing tests keep passing. New: legacy start + split idempotence (kill mid-split), orphan
reconciliation, duplicate-table-name guard, one-catalog-per-transaction guard, seeded-PII export scan,
tombstone erasure, restore-then-replay.

## Verification
Fresh start creates three files; legacy file splits with matching per-table hashes and a second run is a
no-op; keys absent from users.duckdb and its WAL; full pytest + frontend suite green; manual run (log in,
create project, run KER assessment, validate a statement, export bundle); kill mid-save and mid-split and
confirm reconciliation repairs; delete a user and confirm tombstone only.

## Follow-ups outside the code
- Update docs/roadmap/PLAN_database_separation.md and the December item in Roadmap_Ponder.md.
- Fix wording problems in docs/roadmap/database_separation_description.md found by the data steward
  (planned vs. current tense; "no personal data" vs pseudonymous; caption "no name leaves users.duckdb" →
  "public surfaces"; mention erasure, retention, deposit, licence).
- To confirm in a spike script (the database reviewer could not browse): one-write-catalog-per-transaction
  error text, `search_path` per cursor, `ATTACH ... READ_ONLY`, `CHECKPOINT` of attached catalogs.

## Rollout step 4: as built (resumable split, write order, reconciliation, backup set)
Code: `backend/store/split_db.py` (the split), `reconcile.py`, `backup_set.py`, `write_gate.py`; scripts
`scripts/validate_split.py` (run on a COPY) and `scripts/backup_set.py` (verify, restore).

Deviations from the plan text, and what the code showed:
- **Deletes were already child-first** (`admin.py` delete_ker, delete_evaluation: link, statements, assessment). The unsafe
  order was in `save_evaluation` (link before assessment) and `set_evaluation_projects` (delete all links, then insert). Both
  are fixed; the deletes gained `corpus_manifest` and a comment naming the order rule.
- **The split builds staging files by running the full DDL and the whole migration chain on empty files**, empties the rows the
  chain seeded, then copies with `INSERT INTO x (named columns) SELECT ... FROM old.x`. No migration runs on the real data;
  the legacy `schema_meta` rows are copied into each file filtered by each migration's `dbs`. A legacy file that has not applied
  every migration is refused ("start once with the flag unset, then split").
- **`user_validations.user_session` is NOT moved or nulled.** It is the voter key of the tally and 574 of 574 real rows are
  `ui-user` or `anonymous`. The new nullable `legacy_session` column (split layout only, an ALTER, so single-file schemas are
  unchanged) holds the raw value when it is not a `users.id`, NULL for a real user. Reconcile ignores rows where it is set.
  A later step can blank `user_session` where `legacy_session` is set.
- **Capability:** the check is a route-policy tier `integrity` (administrators only, with the named refusal "Checking and
  repairing the database files needs the "integrity" capability, which only system administrators hold."), not a column of the
  project-rights matrix: the matrix is per project and the check is installation-wide, so a matrix cell would have been a
  switch that does nothing.
- **Write gate** is a cursor proxy (`GatedCursor`), so no call site changed. It takes the shared side around every writing
  statement and every `begin()` ... `commit()`; a backup takes the exclusive side with a timeout (`BackupBusy`).
- Published file names: `<main>.pre-split-<UTC timestamp>` (the legacy file, mode 0600, never deleted) and
  `<main>.pre-split-backup-<timestamp>/` (hash manifest). `*.duckdb.pre-*` is now in `PRIVATE_PATTERNS`.
- **Still deferred after step 6 (see "Step 6 as built"):** design item 6 (take the pre-migration copy BEFORE `duckdb.connect`, for all files, one timestamp) is
  not done. The split-layout copy still runs after the files are open and attached, as in single-file mode. The split's own backup set
  covers the one dangerous case, a legacy file being split.
- **Backup trigger:** `POST /admin/backup` (route-policy tier `integrity`, administrators only) calls `backup_set()` under the
  write gate; 409 when writers do not drain in time. There is still no scheduler; the deploy script's own backup is unchanged.
- **Restore:** `restore_set` also accepts the split's own `<main>.pre-split-backup-<ts>/` directory (roles `legacy`, `wal:legacy`,
  restored as the single file), creates the target directory 0700 and every file 0600 from creation, and runs the post-restore
  reconcile on a READ-ONLY attach of the restored files. Opening a store would have re-linked every unlinked assessment
  (`_seed_admin`) and altered the files after their hashes were verified.
- **Interrupted saves:** reconcile also reports `statement_missing` and `bank_missing` (payload lists statements or bank rows the
  later writes never produced); the opt-in repair rule `complete_saves` re-runs the resume path of `save_evaluation`.
- A main file carrying `split_state` is refused when the flag is off (`SplitAlreadyDone`): opening it as a single file used to
  succeed silently and grow an empty `users` table (a fork).

### Runbook: split
1. Stop the server (the split needs the write lock for one CHECKPOINT; a running server makes it refuse, changing nothing).
2. Take your own copy of `data/` (plain file copy including the `.wal`).
3. Optional rehearsal: `python scripts/validate_split.py <copy>/assessments.duckdb` on a COPY (it refuses a path under `data/`).
4. Start normally (step 6: the split runs by default; a legacy file must first have been started once with `PONDER_SPLIT_DB=0`, see below). The split backs up, stages, verifies every table (row count and content hash), writes the
   `split_complete` marker last, then publishes. A crash at any point is safe: restart resumes (before publishing, the legacy
   file is untouched and a flag-off start still works; from publishing on, the legacy file is read-only and the restart
   finishes). A second start is a no-op. A restart with the flag at 0 is refused once the split has run (`SplitAlreadyDone`).
5. After it: run `GET /admin/reconcile` (administrators). Keep `assessments.duckdb.pre-split-*` and the backup directory
   for a while, then destroy them; they hold every personal datum and the wrapped keys (rotate the KEK, step 3 caveat).

### Runbook: backup and restore
- Backup: `backend.store.backup_set.backup_set(store, dest)` under the store's write gate: CHECKPOINT each catalogue, copy
  files, any `.wal` and the secrets file, write `manifest.json` (SHA-256, schema versions, row counts) last.
- Restore: `python scripts/backup_set.py restore <backup-dir> <target-dir> [--force]` with the server stopped. The whole set
  only; hashes are verified before anything is copied; existing files are moved to `*.replaced-<timestamp>`, never deleted.
- **Replay erasures after restore.** `backup_set.ERASURE_REPLAY_HOOKS` runs after the files are back; step 5 registers
  `erasure.replay_erasures`, which re-applies every tombstone listed in `<main file>.erasures` (ids and dates only, kept
  OUTSIDE the backup set on purpose). It only finds the ledger beside the restored main file, and copies taken before an
  erasure still hold the person until destroyed. `reconcile` runs in report mode afterwards.

### Real-data rehearsal (a copy of data/assessments.duckdb, 2026-12-15)
All 41 tables copied with equal row counts and content hashes; no constraint failures. Findings: two real
`evaluation_projects` rows point at assessments that no longer exist (reconcile reports `dangling_link` x2; the default repair
removes them); one saved key is in a non-v2 format and stays in `users.api_key_encrypted` for `scripts/migrate_secrets.py`; the
checkpoint folds the 413-byte `.wal` into the file, so the preserved legacy file is smaller than the original.

### Step 5 as built (identity at the surface, erasure, release)
- Names: `GET /projects/{id}/people?ids=` (tier `read`; a non-member gets the middleware's uniform 404, so there is no
  separate named refusal and no enumeration oracle; unknown, former, erased and out-of-scope ids all answer `name: null`).
  The tally no longer JOINs users; members get names through `CausalityStore.display_names`. `GET .../members` is closed to
  non-members reaching a project through its visibility.
- Ids only: authored entities, AOP placement and accept-complete store the authenticated user id; migration 29 maps old
  names/e-mails to ids (`unknown_user` otherwise); narrative text says "a reviewer". `project_items.added_by` is blank for non-members.
- Tombstone (migration 28 `users.deleted_at`): `backend/store/erasure.py`. Re-registering the e-mail gives a new id.
- Release: `POST /admin/release` (tier `integrity`) -> `backend/export/release.py`; licence `NOASSERTION` until chosen.
- A legacy file must be started once with `PONDER_SPLIT_DB=0` to reach migrations 28 and 29 before it is split (with the default now on, a plain start of an unmigrated legacy file refuses by design).

### Step 6 as built (default on, documentation)
- `catalogue_map.split_enabled()` is on unless the variable is `0`, `false`, `no` or `off`. `compose.yaml` passes `PONDER_SPLIT_DB: ${PONDER_SPLIT_DB:-1}`. The escape hatch serves fresh or not-yet-split installs only; remove the flag after one release.
- Upgrade order for a legacy single file: stop, copy `data/`, start once with `PONDER_SPLIT_DB=0` (applies migrations 28 and 29 in place), stop, rehearse `scripts/validate_split.py` on a COPY, start with the flag unset (splits), then `GET /admin/reconcile`. No auto-migrate code was added: the refusal is the safety net.
- `PRIVATE_PATTERNS` now also cover `*.replaced-*` (restore aside files) and `*.pre-split-backup-*/*`. The assessments and statements files are shareable only through the filtered release export; `releases/<stamp>/` is that output and is deliberately not private.
- `docs/DATA_DICTIONARY.md` is generated per file (assessments, statements, users, then `schema_meta` once). `user_session` is a user id or a legacy label; `legacy_session` keeps the raw label.
- `docs/legal/PRIVACY_NOTICE.md` is aligned with the code (keys are encrypted at rest; tombstone retention; what the ids are; ORCID not live) and carries a retention table with the open counsel items marked.
- Still deferred (item 6 of the plan): the pre-migration copy before the database connects. The split takes its own backup set before it touches a legacy file, which is the dangerous case; reworking the open path adds machinery for no further requirement.
- `scripts/deploy.sh` and shell backup scripts are not in the repository (only mentioned in compose comments); backup and restore are `POST /admin/backup` and `scripts/backup_set.py`.
- `pmcid_cache` is still in the assessments file until the full-text cache step.
