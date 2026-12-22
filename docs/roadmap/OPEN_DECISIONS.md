# Decisions: project console

Answered by the product owner on 2026-12-16. Items still open are marked **OPEN**.

## Decided

- **PC-1 Public demo viewing.** Signed-in only for now; nothing to build. Building the demo content itself is on
  the roadmap for the first week of January 2027.
- **PC-2 Export of a public demo project.** Exports stay refused. Any future public-demo export must remove
  author names and all personal data completely.
- **PC-3 KE assessment (2026-12-16 follow-up).** Build all ten additions in KE_TOPIC_GAP.md now, including the
  key-event measurability check and the per-end measurement-method extraction. Only the rebase waits for the owner.
- **PC-3 KE assessment.** KE stays read-through from KER assessments, no run route of its own. Check the AOP-Wiki
  KE page and add every missing topic to the KER assessment run, so the KE content is complete. Report of the
  gap: [KE_TOPIC_GAP.md](KE_TOPIC_GAP.md). The change is on the roadmap.
- **PC-4 Edit surfaces.** Ship as is. The custom-KER edit mode and the KE editor are on the roadmap for the last
  week of December 2026.
- **PC-5 Rating overrides.** KERs and AOPs get overrides. KEs have no ratings, so no override.
- **PC-6 Who may change sharing.** Any full-access member.
- **PC-8 Private entries across projects.** A private entry must not be discoverable from another project:
  not by id, in previews, search, suggestions or the bank. Strategy-preview routes get the same project scoping
  as the real assessment start.
- **PC-9 Override reviewer.** Bound to the authenticated caller, as on the other routes.
- **PC-10 Rebase onto the database split.** After split steps 5–6 land, not before, and only when the owner asks.
  Done 2026-12-16: rebased onto `merge-2026-12-11`, console migrations renumbered 33 to 36.
- **PC-11 Decision-log number.** Entry D-27 is renumbered if the main tree already used D-27.
  Checked at the rebase: the main decision log ends at D-26, so D-27 stays.
- **PC-12 Roadmap step 0.** Struck. The owner is nearly done with the other session and will ask for the rebase
  before anything moves forward. Wait for that order.

- **Scope: no dynamic modelling.** The tool builds no dynamic or quantitative models. Any quantification model it
  reports is extracted from databases (such as methods2aop) or from the literature, with provenance.

## OPEN

- **PC-7 Ontology list for the annotation dropdown.** Which ontologies to offer, and in which order. Kept open on
  the roadmap for the last week of December 2026.

## Decided 2026-12-16: quotes, licences, cache, catalogue

Options and reasons: [DECISIONS_quote_licence.md](DECISIONS_quote_licence.md). Items marked *to build* are
queued on the `dev` branch.

- **QL-1 Non-members and public projects.** The public option is switched off completely for now and kept as a
  future option. Nothing is readable by a non-member. `GET /aop/{id}/assessment` moves from "approved" to
  "read". *Built on `dev`.* Switch: `PONDER_ENABLE_SHARING` (off by default; no screen or route sets an
  open level while it is off; stored `platform` and `public` rows behave as private). See `docs/account_rights.md`.
- **QL-2 Verifying a cut quote.** Option B: locator line plus the quote hash (`quote_sha256`, backfilled from
  the stored quote). *Built on `dev`.* Cut quotes ship the locator and `quote_sha256` in the release export, both
  XML builders (the AOP-Wiki XML now has section and paragraph), the AOP tables and the statement bank.
  `python scripts/backfill_statements.py hashes [--apply]` fills old rows. `scripts/verify_corpus.py --quote`
  confirms a full quote at its offsets against the hash.
- **QL-3 Catalogue of methods.** A complete catalogue of methods for quantifying key events, with its own tab in
  the console. Methods come from Methods2AOP (only what its licences allow) and from the papers Ponder reads.
  The team is to list what is free to reuse and all requirements (method name, short description, limit of
  quantification, limit of detection, controls and so on). Plan: [PLAN_methods_catalogue.md](PLAN_methods_catalogue.md).
  The attached prototype is a starting point only.
  Decisions D1 to D12 taken on 2026-12-16 are recorded in the plan (D1 C, D2 B in the user console and A in the
  project console, D10 C, D12 C, all others A).
- **QL-4 Licence disagreement and old rows.** Stamp the more restrictive licence. The 817 AOP189 statements get
  a one-off backfill of the licence (statement table, bank and evaluation payload). *Built on `dev`, not run
  on live data. Run only with a backup; the statements' content stays untouched.* Going forward, where the article
  text states a stricter licence than the search metadata, the stricter one is stamped. Backfill:
  `python scripts/backfill_statements.py licences --aop <id> [--apply]` (dry run unless `--apply`; one audit row).
- **QL-5 Small items.** Cut the key `quote`, and remove the 80-character fragment from the progress log.
  Default 'UNKNOWN' stays. `/prompts` and `/session-log` unchanged. *Built on `dev`.*
- **QL-6 Counsel.** The three quotation questions are in `docs/licensing_decisions_2026-12-16.md` (section 9;
  the file name carries the new date). Done.
- **QL-8 Deployment.** The full-text cache must work for several users at the same time. *To build:* check
  that one worker serves many users safely (per-user isolation, locking), and design the multi-worker option
  before any multi-worker deployment. *Audited and fixed on `dev`; the multi-worker design is written, not built:*
  [DESIGN_fulltext_cache_multiworker.md](DESIGN_fulltext_cache_multiworker.md).
- **QL-9 Old copies.** Destroyed on 2026-12-16 at the owner's request.
- **AOP-Wiki OECD status.** The status belongs to the versions deposited on AOP-Wiki. A Ponder assessment may
  say that the AOP-Wiki version has that status, and never claims it for the Ponder version, which is a draft
  for research. Done in the overview narrative, the AOP XML and the table headings.
- **CR-1 Design system.** Stays as it is: only the rating marks are carried.
- **CR-2 Hand-check checklist.** Dropped.
- **CR-4 Live admin sign-in.** Stays as it is.
- **CR-5, CR-6 Assessments.** No AOP assessment is run now. AOP189 stays as is. AOP 154 stays the candidate.
- **QL-7 Privacy notice.** Operator identity and contact, hosting details and the retention periods are
  proposals until counsel confirms them. Still open.

## OPEN

- **CR-7 `c.py`.** Move the colour-contrast checker to `scripts/`, keep it in the history only, or delete it.
  Options in the owner's hands.
- **CR-3 Erased users' notes.** Notes stay attributed to the user id and the terms of service say so
  (clause 13.4). Counsel to confirm with QL-7.
- **MC-1 Contribution licence for shared methods.** A user who shares a method with all users consents to
  CC BY 4.0 on the text they wrote (decided 2026-12-18, shipped as is). *Counsel to confirm* that CC BY 4.0 is
  adequate for text contributed by users, including who may withdraw it and what happens to copies after a
  withdrawal. Plan: [PLAN_methods_missing_information.md](PLAN_methods_missing_information.md).
- **MC-2 Licences still unverified for the methods catalogue.** The DB-ALM dataset and protocols (no licence
  found; protocols may carry third-party rights), the OHT 201 template and picklists (no licence found), and
  OECD guidance documents that predate 1 July 2024 (older OECD terms, said to be similar to CC BY 4.0, not
  read). Until counsel or the owner of each source answers, cite and paraphrase headings only, quote nothing
  long, and store a DB-ALM protocol as a number with the JRC dataset PID, not as a copy of its text.

## Decided: backup (2026-12-22)

- **BK-1 Backups.** Manual trigger, 90-day retention, all databases and the erasure ledger in the set, KEK
  exported as a separate file, zip and KEK downloads need the admin's password. Backup encryption, scheduler,
  e-mail notices and off-server copy are future work. Plan: [PLAN_backup.md](PLAN_backup.md).
  *Counsel still to confirm* the remaining `[COUNSEL]` items in the privacy notice before public opening.
