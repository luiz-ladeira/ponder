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
- **PC-11 Decision-log number.** Entry D-27 is renumbered if the main tree already used D-27.
- **PC-12 Roadmap step 0.** Struck. The owner is nearly done with the other session and will ask for the rebase
  before anything moves forward. Wait for that order.

- **Scope: no dynamic modelling.** The tool builds no dynamic or quantitative models. Any quantification model it
  reports is extracted from databases (such as methods2aop) or from the literature, with provenance.

## OPEN

- **PC-7 Ontology list for the annotation dropdown.** Which ontologies to offer, and in which order. Kept open on
  the roadmap for the last week of December 2026.
