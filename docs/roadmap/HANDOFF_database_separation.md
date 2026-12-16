# Handoff: database separation, paused 2026-12-15 (about 22:00)

Resume with: "Read docs/roadmap/HANDOFF_database_separation.md and continue."

## State

| Step | State |
|---|---|
| 1 Reviewer identity bound server-side | done |
| 2 Per-cursor search_path, migration runner with `dbs=`, flag `PONDER_SPLIT_DB` | done |
| 3 Saved API keys in the secrets store | done |
| 4 Resumable split, reconcile, backup set, write order | done and fixed |
| 5 Name lookup, ids only, authored `created_by` as user id, accept-complete bound to caller, tombstone (migrations 28 and 29), release export | done, reviewed, fixed. Backend 2165 passed, 14 skipped, 0 failed. Frontend 348 passed |
| 6 Split on by default, config, docs | done 2026-12-16. Full suite 2174 passed, 14 skipped. Smoke run clean in both modes. Reviews fixed (private-file patterns, ORCID row in the privacy notice, flag messages, .gitignore) |
| Full-text plan 7a, 7b, 7c | 7a and 7b done. 7c (statement licence, `quote_for_release`, per-reference licence, replay by refetch, grounding debug, notices) done 2026-12-16 in the working tree. See `PLAN_fulltext_cache.md` |
| Full-text session cache | In-process memory, so the dev version must run a single worker (see compose.yaml and the README data section). |
| Live migration, commit and merge | not started |

Nothing is committed or merged. Live data in `data/` is untouched.

## Step 6 (resolved 2026-12-16; kept for the record)

The step 6 implementer was stopped while editing. Files changed in its last 90 minutes include
`backend/store/db.py`, `backend/store/data_dictionary.py`, `backend/api/app.py`,
`docs/DATA_DICTIONARY.md`, `docs/EXPORTS.md`, `docs/legal/PRIVACY_NOTICE.md`, `docs/roadmap/*`, and
tests (`test_schema_migrations`, `test_identity_surfaces`, `test_write_order`, `test_split_migration`,
`test_split_attach`, `test_reconcile`, `test_backup_set`, `test_deploy_safety` and others). Some of these
are step 5 fix-pass edits and some are step 6. Before anything else:

1. Run the full backend suite in WSL: `wsl -d Ubuntu -- bash -lc "cd /home/ladeira/ponder_dev/ponder && .venv/bin/python -m pytest tests/unit tests/eval -q -W ignore"` (about 18 minutes). Last known good: 2165 passed, 14 skipped.
2. Compare `git diff` against `handoff_step6_design.md` and finish only what is missing. Do not redo finished work.
3. Check `catalogue_map.split_enabled()`: step 6 inverts the default (unset means on, `0` is the escape hatch).

## Step 6 remaining (see the design file)

Default on, with messages in `split_db.py` and `db.py` reworded; compose.yaml, Makefile, `.env.example`; per-file
data dictionary; PRIVACY_NOTICE aligned with the code; end-to-end smoke test. Then three reviewers (security,
database, tests) and one fix pass.

## Then, in this order

1. **Full-text plan 7a and 7b** (`PLAN_fulltext_cache.md`): licence gate, memory-only session cache, drop `pmcid_cache`
   (migration after 29), scrub old copies only after the owner confirms. Must land before the live split. 7c (quote
   licence, per-reference licence) before any deposit or public release.
2. **Rehearsal** of the live migration on a copy: first start with `PONDER_SPLIT_DB=0` (applies 28 and 29), then
   split. Run `/admin/reconcile` on the copy and look for `bank_missing` rows from older assessments.
3. **Live migration** (owner authorised): backup set first; keep only the platform admin; delete other users after
   listing which users and assessments exist and telling the owner; keep the AOP189 assessment; move all other
   earlier assessments to a `legacy` folder (reference only, written without `pmcid_cache`).
4. **Commit and merge only today's work**: step 1 hunks, then the diff against `refs/ponder/baseline-after-step1`
   (8c07ba2) for steps 2 onward, plus new files. About 115 older uncommitted files must stay untouched. Use
   `git apply --cached` onto HEAD and move `merge-2026-12-11` forward without touching the working tree. Commit
   message ends with `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`.
5. Refresh `PLAN_database_separation.md`, the Roadmap status lines, the description and the diagram (re-render the PNG
   after any SVG edit; run the tell scanner and the em-dash check on text edits).

## Open items

- `tests/unit/test_reconcile.py` was rebuilt from bytecode after an agent truncated it. Review the assertions.
- Skip count went from 13 to 14. Not explained.
- Flag-on smoke subset had 3 single-file-assumption failures (step 4). Check they are gone.
- Reconcile repair `complete_saves` parses detail text (fragile).
- The backup directory may not be covered by the privacy audit or `.gitignore`.
- Reassess route does not copy the user's API key into the job (separate defect).
- `scripts/verify_corpus.py --refetch` calls a nonexistent method (fixed in the 7c plan).
- The `level_placed_by` and `declined_by` texts: unchecked whether they reach stored payloads.
- Legacy `progress_log` lines with names are now blocked from release (409). Decide whether to rewrite them.
- Google Docs: comment and suggest only, never edit. The owner will provide a local copy of their document.

## Rules to keep

- Simplicity: do not overengineer. Elegant and functional, as long as requirements and security hold.
- Never run git checkout, stash, reset, clean, restore or rebase. Never commit unrelated work.
- Do not open or modify live `data/` files before the owner-approved migration, and back up first.
- Never send the owner's e-mail to an external service.
- Writing: British English, no em-dashes, no inverted prose, no formulaic transitions.
- Python tests run in WSL (Git Bash cannot see `/home/...`).
- Ultracode is on: use Workflow for substantive work. Journal of the stopped run:
  `C:\Users\Luiz Ladeira\.claude\projects\--wsl-localhost-Ubuntu-home-ladeira-ponder-dev-ponder\5346fee9-9d63-4b40-9566-49448de20b97\subagents\workflows\wf_e06d97cd-d3f\journal.jsonl`

## Old copies

Migration 31 drops `pmcid_cache`, but older copies still contain article text:
`*.pre-migration-v*`, `*.pre-split-*`, `backups/`, `before-aop189`, `bak-1.5.6` and
`test_runs/db`. They stay until they are scrubbed after the owner confirms. Nothing has
been deleted. The live split writes new files without that table.
