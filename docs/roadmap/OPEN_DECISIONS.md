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

## OPEN: database split, quotes and licences (2026-12-16)

Full options and recommendations: [DECISIONS_quote_licence.md](DECISIONS_quote_licence.md). The owner decides
after the rebase and merge. Nothing below is implemented.

- **QL-1 Non-members reading a public or platform project.** Cut quotes for them (recommended), hide them,
  or leave them with a licence badge. Includes tightening `GET /aop/{id}/assessment` from "approved" to "read".
- **QL-2 Verifying a cut quote.** Locator line (A), locator plus quote hash (B, recommended), cut around the
  cited value (C), or nothing.
- **QL-3 Catalogue method quotes.** Cut at the route using the source licence (recommended), store the licence
  at extraction later, or leave as is.
- **QL-4 Licence disagreement and old rows.** Stamp the more restrictive licence (recommended). For the 817
  AOP189 statements: leave as UNKNOWN until re-assessment, or run a one-off backfill (recommended).
- **QL-5 Small items.** Cut the key `quote` and remove the 80-character fragment from the progress log
  (recommended yes); default 'UNKNOWN' (skip); `/prompts` and `/session-log` (no change).
- **QL-6 Counsel.** Add the three quotation questions to `docs/licensing_decisions_2026-12-10.md`.
- **QL-7 Privacy notice.** Operator identity and contact, hosting details and the retention periods are
  proposals until counsel confirms them.
- **QL-8 Deployment.** The full-text session cache lives in one process's memory, so the dev version runs a
  single worker. Revisit before any multi-worker deployment.
- **QL-9 Old copies.** `data/legacy/old-copies/` holds article text and the deleted user's data. Destroy it
  when the owner asks.

## OPEN: after the merge and the carry of older work (2026-12-16)

Decided and done: the database split, the project console and the structure-only rule for AOP-Wiki are on
`main`; the older uncommitted work (PRISMA flow, rating-vote fix, AOP licence notice, export file names,
Methods2AOP seed, admin user ETag, Gemini clean-up, four ratings on the AOP-Wiki page, pathway edge routing,
landing page and keyboard access, evidence screens, error messages, public Explorer, console labels and narrow
screens, agent-team files) was carried onto the same line.

- **CR-1 Figure design system.** The rating marks and tokens (`RatingMark`, `ratingState`, `edgeStrokes`, `tokens.ts`) were carried because the pathway and evidence screens use them. The rest of `frontend/src/design/*`, `KerFigure.tsx` and the `NetworkGraph.tsx`
  rewrite were left out. They are large and replace `NetworkGraph`. Decide after looking at them on screen
  (kept in the snapshot ref `refs/ponder/main-checkout-snapshot-20261216`).
- **CR-2 Hand-check checklist (14 December).** Left out of `main`: it describes an older build. Regenerate it
  from the merged build before use, or drop it.
- **CR-3 Erased users' notes and annotations.** Decided: they stay attributed to the user id, and the terms of
  service say so (clause 13.4). Counsel confirmation is part of QL-7.
- **CR-4 Live sign-in.** Under `PONDER_ENV=production` password sign-in is refused, so the live administrator
  account needs the production sign-in route (ORCID stays off until the owner asks).
- **CR-5 Assessments made before the structure-only rule.** AOP189 and its KERs 1198 and 1164 may carry
  AOP-Wiki wording. They stay untouched for review. Decide whether to re-run them or mark them as made before
  the rule.
- **CR-6 Next assessment.** AOP 154 (4 KERs, human relevance high at all levels, endorsed) is recommended.
  Not started.
- **CR-7 Stray files not carried.** `c.py` (colour-contrast checker) and `frontend/vite.audit.config.ts`
  were dropped. Say if the checker should move to `scripts/`.
