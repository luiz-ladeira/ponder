# Ponder: Roadmap

Last updated 2026-12-22. This is the only roadmap. Finished work is summarised at the end; the plans that are still open are
in this folder: [PLAN_uncertainty_statements.md](PLAN_uncertainty_statements.md),
[PLAN_methods_catalogue.md](PLAN_methods_catalogue.md) and [KE_TOPIC_GAP.md](KE_TOPIC_GAP.md). Older plans, audits and
status notes were removed from the repository on 2026-12-22 and remain in the git history.

## 1. In progress: uncertainty statements and KE completion

Plan: [PLAN_uncertainty_statements.md](PLAN_uncertainty_statements.md). A KER assessment also completes the KE pages and
the Methods catalogue (decision F). AOP-Wiki supplies structure only; text and ratings come from the papers.

**Done and on `main`:** removal of the AOP-Wiki XML export (WP 1); no AOP-Wiki text or rating reaches any output (WP 0);
KER engine with three uncertainty states, a process block and no filler sentences (WP 2); no ratings for taxonomic, sex and
life-stage applicability, with an indirectness sentence (WP 3); AOP-level summary by rating, with the Not Specified count and
the weakest KER and no dominant item (WP 5); the catalogue side of WP 7c (editable Handbook v2.8 confidence fields on the
method-to-KE link, and the measurement-uncertainty text built from quoted fields).

**Not yet verified:** the full backend suite and the frontend tests have not run on the merged `main` (only the 32 changed
test files, 555 passed, and the frontend typecheck). Run both first.

**To do, in order:**

| Step | What it covers | Why |
|---|---|---|
| Verify `main` | Full backend suite (about 30 minutes, run detached) and the frontend tests | The merge of the workspace revision with the navigation audit was resolved without a test run |
| WP 4 | KER page: uncertainty and methods statements and the empirical table only in the weight-of-evidence panel; the Uncertainties card at the end of the Uncertainties and Inconsistencies topic removed; link from the KER description; no rating shown for the three applicability topics | The KER page repeats what the panel already shows |
| WP 7a | Post-verdict stage `ke_methods_stage.py` that completes the KE pages and Methods from the run; failure isolated from the KER result; the import rule says verdict modules never read the catalogue; the extract route calls the same function | One run fills the KE page and the Methods |
| WP 7c (link) | Catalogue extractor plugged into the stage, licence gate (ND skipped), rows linked to both KEs, measurability call removed | Measurability is expert judgement, not a count |
| WP 7b | KE description and applicability agents, uncertainty fields, three states, protection of fields the user edited | Uncertainty on the KE page |
| WP 7d | KE page and Methods tab: three states, editable expert fields; read-only KE block on the KER page | Show what 7a to 7c produce |
| WP 6 | Remove every mention of an AOP Developers' Handbook section, and the Handbook name, from visible text; the class label is "Uncertainties by class:" | Owner decision: the app cites no sections |
| Final | Completeness check against the plan's items 1 to 31, gap fixes, plan marked implemented | Independent verification |

Estimate: about 5 to 7 hours of agent work after the verification. Open choices already defaulted in the plan (edited KE fields
never overwritten; methods read from the cited papers; the re-run route stays).

## 2. Next: owner decisions and small items

- **Privacy notice.** Review `docs/legal/PRIVACY_NOTICE.md`, settle every **[COUNSEL]** marker, then link it from the footer
  (`Footer.tsx`, after Contact; restore the first test in `PrivacyPage.test.tsx` so it expects the link). The page exists at `#/privacy`.
- **Deployment requirements.** Document TLS and disk encryption with a Caddy example: HTTPS at a reverse proxy in front of the
  loopback port, `PONDER_ENV=production` (HSTS, refuses a start without `PONDER_ALLOWED_ORIGINS` and the KEK), an encrypted
  volume for `data/` and `backups/`, the proxy's log and retention. `compose.yaml` cites a `scripts/deploy.sh` that does not
  exist: write it or fix the references.
- **Ontology annotation dropdown.** Which ontologies it offers and in what order (PC-7), still open.
- **Methods catalogue.** The first extraction against a real model has not run; the stub-model tests pass. Items left in the
  catalogue plan: the per-KE-component link, the counsel-dependent licence step and ORCID and contact fields.
- **KE topic completeness.** [KE_TOPIC_GAP.md](KE_TOPIC_GAP.md): every KE topic is filled from the KER run. Custom-KER edit
  mode and a KE editor are still to build (AOP "Reassess" and "Edit info" keep opening the AOP workspace until then).
- **Statement engine.** AOP 277 is the first assessment on the new engine; a second run is still to do (Europe PMC full text
  was down on the first), and its results decide the remaining caps.
- **Database split.** Remove the `PONDER_SPLIT_DB` escape hatch one release after the default went on.
- **Backup.** Future work: encryption of the zip and at rest, an automatic scheduler, e-mail alerts, an off-server encrypted
  copy (restic, S3-compatible), KEK custody by two people, a quarterly restore rehearsal.

## 3. January 2027

- **Public demo project.** Build the content: read-only, anonymised, visible to signed-in users only. Any demo export removes
  author names and all personal data.
- **ORCID login.** Finish and enable the flow in `backend/api/orcid.py` next to password login; let accounts link an ORCID iD;
  show the affiliation from the ORCID record (read-only); remove the free-text affiliation field and drop `users.affiliation`;
  decide whether a "verified human" needs a linked ORCID.

## 4. Done (summary)

- **Console and workspaces (December 2026).** One console layout with run addresses; project pages inside the console;
  KER, KE and AOP workspaces; projects with owner, members, private and platform sharing and a read-only public demo set up
  by an administrator; custom KE, KER and AOP ids with an origin tag; annotations (ontology terms, rating overrides, notes)
  taken into account on reassessment; cancel stops an assessment at once.
- **AOP workspace revision (2026-12-21).** APA 7 in-text citations and reference lists, lists of references used and not used
  with the reason, a cancel fix, an API-key notice on the Platform page, and downloads of key events that carry the user's edits.
  New assessments only.
- **Separate databases.** `assessments.duckdb`, `statements.duckdb`, `users.duckdb` and a secrets store, each with its own
  schema and id allocator; resumable split with reconciliation; public payloads carry no user data.
- **Full text only for open licences, only for the session.** A licence gate before any download, a memory-only session cache
  purged when the session ends, a source licence and verification hash on every quote, and no full text in exports.
- **Statement engine.** Short claims with one evidence item per paper, placed by a use row with topic, stance and counter
  reason; global votes; study design per paper; similar claims matched across papers; shared sources counted once (phases P1 to P9).
- **Methods catalogue (phases 1 to 5).** Methods tab, member scoping, extraction from papers, curation, KE coverage view,
  export, and hand-entered methods with private, project and platform visibility.
- **Backup, download and restore (2026-12-22).** Manual backups with 90-day retention covering all databases and the erasure
  ledger, zip and KEK download behind password re-authentication, a history file, failure alerts and a rehearsed restore.
  Runbook: [BACKUP_RESTORE.md](../BACKUP_RESTORE.md).
- **Navigation audit (2026-12-22).** Screen titles, focus on screen change, back-link labels, skip link, landmarks, a public
  privacy page.
- **Europe PMC filter (2026-12-22).** Research-only searches exclude Evidence Synthesis and titles with review, overview or
  meta-analysis; the AOP essentiality search takes a publication-type option.
