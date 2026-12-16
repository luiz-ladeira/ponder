# Commit list: database separation, 2026-12-15 and 2026-12-16

Revised 2026-12-16 11:55 to match the current working tree (plan 7c, prune_to_keep, the ORCID switch and the rewritten privacy notice are in).
For owner approval before anything is committed. Built from `git diff refs/ponder/baseline-after-step1`
(8c07ba2, the tree right after step 1), the `HEAD` to baseline diff, `git ls-files --others` and file
modification times. Nothing was staged, committed or modified to produce it.

Counts: COMMIT 73 tracked plus 42 new (115), MIXED 13, EXCLUDE 44 (2 tracked, 42 untracked).

Step column: 1 reviewer identity; 2 to 5 split store, reconcile, backup, erasure, secrets, write gate;
6 default on, config and docs; 7a licence gate; 7b full-text cache; 7c source licence stamp and release labels; O ORCID switch; P prune_to_keep and
licence census; D docs. Steps 2 to 6 share `db.py` and the other store files, so rows are grouped by step range.

## COMMIT: tracked files, whole diff against baseline is today's work (73)

| Path | Status | Step |
|---|---|---|
| backend/store/{accounts,annotations_db,aop_db,authored_db,catalogue_db,data_dictionary,db,entities_db,entity_ids,entity_xrefs,ke_db,methods_db,ontology_db,polymorphic_statements,ponder_snapshots,project_ids}.py (16 files) | M | 2 to 6 |
| backend/llm_concurrency.py, backend/catalogue/method_ids.py, backend/sources/identifiers.py | M | 2 to 6 |
| backend/agent/{aop_orchestrator,ke_orchestrator,orchestrator}.py | M | 2 to 5, 7a |
| backend/api/{authored_routes,caller_key,project_items_routes}.py | M | 2 to 5 |
| backend/api/orcid.py | M | O |
| backend/assessment/{essentiality,subject_extractor}.py, backend/models/aop.py | M | 2 to 5 (identity surfaces) |
| backend/assessment/failure_ledger.py, backend/retrieval/{epmc,fulltext}.py | M | 7a, 7b |
| backend/agent/aop_completion.py, backend/assessment/{assessor,grounding_diagnostics}.py, backend/retrieval/{__init__,jats}.py | M | 7c (new since approval) |
| backend/synthesis/{aop_tables,aopwiki_xml,xml_builder}.py | M | 7c (new since approval) |
| scripts/{migrate_secrets,rotate_kek,verify_corpus}.py | M | 2 to 5, 7b |
| frontend/src/components/aop/AopEditPanel.tsx | M | 2 to 5 (names, with personNames.ts) |
| .env.example, .gitignore, CHANGELOG.md, README.md, compose.yaml | M | 6, 7c |
| docs/DATA_DICTIONARY.md, docs/legal/PRIVACY_NOTICE.md (rewritten) | M | 6, 7c |
| tests/unit/{accounts_e2e,aop_authoring,aop_cancellation,deploy_safety,dictionary_and_obsolescence,evidence_bank_sharing,failure_ledger,methods_catalogue,polymorphic_statements,ponder_identifiers,privacy_levels,run_provenance,schema_migrations,secrets_at_rest,store_concurrency,verdict_engine}.py as test_*.py (16 files) | M | 2 to 6 |
| tests/unit/test_{epmc_hardening,fulltext,jats_cache,retrieval_spec,verify_corpus}.py (5 files) | M | 7a, 7b |
| tests/unit/test_orcid_signin.py | M | O |

## COMMIT: new untracked files (42)

| Path | Status | Step |
|---|---|---|
| backend/store/{split_db,reconcile,backup_set,catalogue_map,secrets_store,erasure,vote_tally,write_gate}.py | A | 2 to 5 |
| backend/export/release.py | A | 2 to 5 |
| backend/retrieval/licence.py | A | 7a |
| backend/export/source_licence.py, backend/assessment/source_stamp.py | A | 7c (new since approval) |
| backend/retrieval/fulltext_cache.py | A | 7b |
| scripts/{validate_split,backup_set}.py | A | 2 to 5 |
| scripts/prune_to_keep.py, scripts/licence_census.py | A | P |
| frontend/src/personNames.ts | A | 2 to 5 (used by EvaluationPanel and AopEditPanel) |
| tests/unit/_split_fixture.py, test_{backup_set,reconcile,user_secrets_store,write_order,identity_surfaces,split_attach,split_migration}.py | A | 2 to 5 |
| tests/unit/test_reviewer_identity.py | A | 1 |
| tests/unit/test_licence_gate.py | A | 7a |
| tests/unit/test_source_licence.py | A | 7c (new since approval) |
| tests/unit/test_fulltext_cache.py | A | 7b |
| tests/unit/test_prune_to_keep.py | A | P |
| docs/EXPORTS.md | A | 6 |
| docs/roadmap/{PLAN_database_separation,HANDOFF_database_separation,handoff_step6_design,database_separation_description,PLAN_fulltext_cache,DECISIONS_quote_licence,Roadmap_Ponder}.md | A | D |
| docs/roadmap/database_separation_diagram.svg, database_separation_diagram_300dpi.png | A | D |
| docs/roadmap/COMMIT_LIST_database_separation.md (this file, optional) | A | D |

Roadmap_Ponder.md: owner to decide, keep whole or trim the project-console lines. Default: keep whole.
The earlier heading said 37 new files; its rows added up to 38. The heading now says 42 (38 plus 4 new).

## EXCLUDE (44)

| Path | Reason |
|---|---|
| c.py | Stray scratch file (14 Dec). Must stay out. |
| tests/conftest.py | Modified but identical to baseline: older Gemini to Anthropic change, not this work. Must stay out. |
| Makefile | Older (Methods2AOP seed targets); no diff against baseline. |
| start.sh | Mode bit only: 755 to 644 at baseline, back to 755 now, so no net change against HEAD. Nothing to commit. |
| CLAUDE.md, .claude/agent-team/WORKFLOW.md, .claude/agents/team/team-lead.md | Simplicity rule, not database separation. Separate commit if wanted. |
| docs/roadmap/{PLAN_project_console,PROJECT_CONSOLE_STATUS,RESUME_project_console,UX_project_console_walkthrough,OPEN_DECISIONS,KE_TOPIC_GAP}.md | Project console and KE gap workstream (other session). OPEN_DECISIONS.md is that session's file; the QL-1 to QL-9 quote-licence section appended to it lives there and travels with that session, not with this commit. |
| docs/handcheck/2026-12-14/* (3 files) | Hand-check report, 14 Dec. |
| backend/export/licence.py, tests/unit/test_licence.py | NH-07 AOP licence notice, 14 Dec; imported only by `aop_page.py`. Not the 7a gate or 7c `source_licence.py`. |
| backend/synthesis/{export_names,prisma_figure}.py, docs/PRISMA.md, tests/unit/test_{export_names,export_filenames,prisma_conformance}.py | Export naming and PRISMA, 14 Dec. |
| tests/unit/test_{admin_user_get,methods2aop_seed_data,rating_vote,unparseable_never_rates}.py | 14 Dec work (NS-10 ETag, seed data, rating vote). |
| docs/data/methods2aop/* (3 files) | Methods2AOP seed data, 14 Dec. |
| frontend/src/design/* (9 files), frontend/src/components/KerFigure.tsx, frontend/src/components/__tests__/* (5 files), frontend/vite.audit.config.ts | Rating and figure design work, 14 Dec. |

Count check: 79 untracked files minus 37 committed = 42 untracked exclusions, plus WORKFLOW.md and team-lead.md
(2 tracked) = 44. `tests/conftest.py` and `Makefile` are modified in the working tree but identical to baseline, so
they are not in the patch at all (and `c.py` is among the 42).

## MIXED: hunk-level staging (13)

Today's hunks are the `git diff -U0 baseline -- file` hunks. Older hunks are the `HEAD` to baseline hunks that are
not step 1.

| Path | Today's hunks (baseline to working) | Step 1 hunks (HEAD to baseline) | Older, leave out | How |
|---|---|---|---|---|
| backend/api/app.py | every hunk in `git diff -U0 baseline` (33 hunks): split startup, `primary_db_path`, `DB_PATH` and `ASSESSMENTS_DB_PATH` help rows, vote summary via `vote_tally`, accept-complete and retry-unread identity, `_job_cache`, `fulltext_cache` import, licence reasons, and 7c: `for_source_paper` labels in `_build_html_report` (about 2699 to 2720), `source_licence` columns in `_BANK_PUBLIC_FIELDS`, `licence` fields in the run job (about 4105) | `user_session` removed from `KerRequest`, `ValidationRequest`, `BankValidationRequest`, `OverrideRequest`; `_reviewer_id()`; the 3 route signatures taking `request` and the 3 `reviewer = _reviewer_id(request)` uses | `_download_headers` and the filename wiring, PRISMA wording, Gemini to Claude docs text, the `_raise_if_cancelled` calls | Today's hunks plus the step 1 hunks; drop the rest |
| backend/api/admin.py | all 17 hunks vs baseline: imports (24, 27), 274 to 397, 596 to 775, and 1061 to 1192 (release, backup, reconcile routes, 105-line block at 1088) | 8 `log.info` lines that used `caller.email` and now use `caller.user_id` | `hashlib` and `Response` imports, `_etag`, `GET /users/{id}`, `If-Match` check (NS-10) | Today's plus the 8 log hunks; drop the ETag hunks |
| backend/api/auth.py | all 9 hunks vs baseline: `CURRENT_SESSION_DIGEST` import and set/reset (24, 754 to 814), `save_user_key` and `clear_user_key` (389, 680 to 686), the `integrity` capability block (857) | the two `log.info` lines (account created by admin, ORCID pending account) | none | Today's plus the 2 log hunks |
| frontend/src/components/EvaluationPanel.tsx | `usePersonNames` import and the 2 `nameOf` edits | 2 one-line hunks removing `user_session: 'ui-user'` (about lines 286 and 352 of HEAD) | about 32 other hunks (older UI work) | Stage those 4 hunks only |
| frontend/src/components/EvidencePanel.tsx | none | 1 hunk: `user_session: 'ui-user'` removed (about line 177) | rest of the file (older UI work) | One hunk |
| frontend/src/components/KerEntry.tsx | none | the whole diff (1 line, `user_session` removed) | none | Whole file diff |
| frontend/src/components/StatementsDatabasePanel.tsx | none | 1 hunk: `user_session: 'anonymous'` removed (about line 164) | rest of the file | One hunk |
| backend/api/policy.py | 4 hunks (docstring, route entries including `/projects/{project_id}/people`, `TIER_CAPABILITIES`) | none | older route entries | Today's hunks only |
| backend/api/aop_routes.py | 4 hunks near 145 and 585 | none | older hunks | Today's hunks only |
| backend/assessment/verdict_engine.py | 4 one-line override hunks (1686 to 1717) | none | older NL-61 work | Today's hunks only |
| backend/models/evaluation.py | 2 hunks: the 7c `source_licence`, `source_licence_url`, `licence_checked_at`, `quote_sha256`, `context_sha256`, `quote_offsets` fields on `GroundedStatement`, and the 2 literals `not_open_licence`, `licence_unknown` | none | the NL-61 comment rewrite | Today's hunks only |
| backend/synthesis/report.py | 6 hunks: `for_source_paper` import (11) and the `lic` label on the 3 reference lines (552 to 564), both 7c, plus line 635 ("by a reviewer", step 5 identity) | none | older PRISMA figure work, including the `prisma_figure` import | Today's 6 hunks only |
| backend/synthesis/aopwiki_page.py | 2 hunks (new since approval, 7c): `for_source_paper` import (444) and the `lic` label on the reference item (468) | none | all of `git diff -U0 HEAD baseline` (VZ-02 ratings block, CSS, `export_names` import) | Today's 2 hunks only |

## How to build the commit without touching the working tree

1. `export GIT_INDEX_FILE=$(mktemp -u)`, then `git read-tree HEAD`. This is a throwaway index; the real index and working
   tree are never read for writing.
2. Pure tracked files and untracked files: `git diff HEAD -- <paths>` gives only today's work, because they have no older
   hunks. For untracked files use `git diff --no-index /dev/null <file>` or add them with `git update-index --add --cacheinfo`
   from `git hash-object -w`.
3. MIXED files: write each patch by hand from `git diff -U0 HEAD -- <file>` keeping only the hunks in the table, then
   `git apply --cached --unidiff-zero --recount <patch>`. Today's hunks apply to the baseline blob, not HEAD, so
   take them from `git diff -U0 baseline -- file` and the step 1 hunks from `git diff -U0 HEAD baseline -- file`, apply
   the step 1 hunks first, then today's, with `--3way` if line numbers shift.
4. `git write-tree`, `git commit-tree <tree> -p HEAD -m ...`, then `git update-ref refs/heads/<branch> <commit>` (or move
   `merge-2026-12-11`). Finish with `unset GIT_INDEX_FILE`.
5. Check: `git diff --stat HEAD <new commit>` lists exactly this document's COMMIT and MIXED paths, and
   `git status` on the real tree still shows the older files as modified.

Both `c.py` and `tests/conftest.py` are excluded and must remain so. `data/` was not opened.

## Changed since the list was approved

- Newly COMMIT, tracked (8), all plan 7c, whole diff ours: `backend/agent/aop_completion.py`, `backend/assessment/assessor.py`, `backend/assessment/grounding_diagnostics.py`, `backend/retrieval/__init__.py`, `backend/retrieval/jats.py`, `backend/synthesis/aop_tables.py`, `backend/synthesis/aopwiki_xml.py`, `backend/synthesis/xml_builder.py`.
- Newly COMMIT, untracked (4): `backend/export/source_licence.py`, `backend/assessment/source_stamp.py`, `tests/unit/test_source_licence.py`, `docs/roadmap/DECISIONS_quote_licence.md`.
- Newly MIXED (1): `backend/synthesis/aopwiki_page.py` (2 hunks, see table).
- No net change (1): `start.sh` was a mode flip in the baseline and is back to HEAD. Not committed.
- Same status, content changed since 10:45: `backend/models/evaluation.py` (now carries the 7c fields), `backend/synthesis/report.py` (1 hunk became 6), `backend/api/app.py` (24 hunks became 33), `backend/api/auth.py`, `backend/api/admin.py`, `backend/store/db.py` (migration 32), `docs/legal/PRIVACY_NOTICE.md`, `docs/DATA_DICTIONARY.md`, `README.md`, `compose.yaml`, `scripts/verify_corpus.py`, `backend/retrieval/epmc.py`, `tests/unit/test_aop_cancellation.py` (cancellation fix), `tests/unit/test_{polymorphic_statements,schema_migrations,split_migration,jats_cache,run_provenance}.py`, `docs/roadmap/HANDOFF_database_separation.md`, `docs/roadmap/Roadmap_Ponder.md`.
- Project-console session, modified since: `docs/roadmap/OPEN_DECISIONS.md` (11:51, carries our QL-1 to QL-9 section) and `docs/roadmap/KE_TOPIC_GAP.md` (10:59). Both stay EXCLUDED. No tracked file outside this work changed today.
- Python imports: every `backend.*` module imported by COMMIT files is in HEAD or in COMMIT, and every imported name exists in the HEAD copy of any older-modified module. The only unresolved imports are `export_names` (app.py, aopwiki_page.py) and `prisma_figure` (report.py). Those import lines are in older hunks that MIXED leaves out, so the committed tree does not contain them.
- Frontend imports: `personNames.ts` is in COMMIT and imports only `getActiveProject`, which exists in HEAD `session.ts`. `AopEditPanel.tsx` and `EvaluationPanel.tsx` import only tracked files plus `personNames`. The `detailText` import in EvaluationPanel is in an older hunk, which is left out.
