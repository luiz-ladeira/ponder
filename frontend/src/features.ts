/**
 * FE-02 — the single registry of unbuilt frontend surfaces.
 *
 * Frontend roadmap rule 6: "what is still a stub?" must be answerable from one
 * file. Every flag names the roadmap item it waits on and what it needs from the
 * backend. `state` is the only thing a component should branch on.
 *
 *   'built'   — shipped, no placeholder
 *   'shell'   — the panel exists, the binding is stubbed (renders <UnderConstruction/>)
 *   'blocked' — deliberately not shippable until its contract exists
 */
export type FeatureState = 'built' | 'shell' | 'blocked'

export interface Feature {
  item: string          // roadmap item id, e.g. 'R-14'
  what: string          // what the surface will show
  needs: string         // the backend contract it waits on
  state: FeatureState
  /**
   * UX-12 — whether this surface has been exercised against a live backend.
   *
   * "Built" and "has spoken to a server" were one claim and should be two.
   * The three AOP surfaces are written and tested against a committed shape
   * fixture; none of them has run against a live route. Saying `built` of
   * them without this field would say more than anybody has checked.
   *
   * Absent means the question does not arise: the surface needs no contract,
   * or the contract is the one the rest of the application already uses.
   */
  contractVerified?: boolean
}

export const FEATURES = {
  degradations:       { item: 'R-14', what: 'Run-degradation list in the Review tab',
                        needs: 'built: the run records every departure from its configuration and the review panel lists them',
                        state: 'built' },
  prismaCoverage:     { item: 'R-22 / R-24', what: 'Corrected PRISMA labels and the PubMed coverage line',
                        needs: 'built: record.pubmed_coverage is populated by the counts-only PubMed audit and rendered',
                        state: 'built' },
    runConfiguration:   { item: 'R-08', what: 'Models, caps, preset, commit for this run',
                        needs: 'built: provider, per-stage models, effective caps, preset and code version are captured at run start',
                        state: 'built' },
  effortAndYield:     { item: 'V-01 / V-08 / H-16', what: 'Counter queries issued, statements grounded, validated fraction',
                        needs: 'built: counter_queries_issued, n_admissible and n_accepted are set per axis and render on the axis line',
                        state: 'built' },
  emptyAxisReason:    { item: 'V-06', what: 'not searched / searched and absent / counter-evidence only',
                        needs: 'built: an axis with no evidence states which absence it was — nothing indexed, nothing searched, or searched and unmet',
                        state: 'built' },
  contradictionBlock: { item: 'V-07', what: 'Evidence inconsistent with the asserted direction',
                        needs: 'a backend field: the panel reads cr.contradiction, but nothing produces it — no model, prompt or engine sets it, so the block can never render',
                        state: 'shell' },
  statementBadges:    { item: 'V-04', what: 'Provenance badge on each statement',
                        needs: 'built: origin and the statement-bank reuse fields render on every card',
                        state: 'built' },
  studyRecordTable:   { item: 'H-03', what: 'Study-record evidence table',
                        needs: 'built: the per-study table renders species, stressor, dose, time and incidence with their domain scope',
                        state: 'built' },
  rerunModes:         { item: 'R-10', what: 'Re-run on the same corpus / with a fresh search',
                        needs: 'corpus_mode, replay_of, corpus_diff', state: 'shell' },
  phaseTracker:       { item: 'P-02', what: 'Progress ladder driven by real backend events',
                        needs: 'built: the backend emits [STEP] <key> <running|done> for a full run and for a re-assessment; both ladders read the events, neither matches log prose',
                        state: 'built' },
  keReconciliation:   { item: 'P-03', what: 'Manual KE entry reconciled against AOP-Wiki',
                        needs: 'built: the key-event search runs against the loaded snapshot, and a custom key event records why an existing one was not used',
                        state: 'built' },
  accountsProjects:   { item: 'P-01', what: 'Accounts, per-user projects and the admin console',
                        needs: 'settled: users/sessions/projects/project_members tables, scrypt passwords, default-deny route policy over every endpoint, three rights levels, per-user API keys, and a console with projects, account, users, assessments and statements',
                        state: 'built' },
  encryptedApiKeys:   { item: 'P-10', what: 'Authenticated encryption for stored API keys',
                        needs: "the `cryptography` package, which cannot be installed into the read-only production venv. Keys are obfuscated today (keystream XOR under data/secret.key), not authenticated-encrypted — proof against disclosure of the database file, not against filesystem access",
                        state: 'blocked' },
  aopWorkspace:       { item: 'A-01', what: 'The AOP workspace: rail, preview, pathway and AOP-level assessment',
                        needs: 'the AOP routes of the backend contract — GET /aop/{id}/preview, POST /aop/evaluate, '
                          + 'GET /aop/{id}, GET /aops. The screens are built against that contract and render a '
                          + 'committed shape fixture; nothing in them has been run against a live backend yet',
                        state: 'shell', contractVerified: false },
  aopLevelPlacement:  { item: 'A-01', what: 'Drag-and-drop placement of key events on the biological-level ladder',
                        needs: 'PUT /aop/{id}/levels, which must return the record with level_origin set to '
                          + "'user' for the placements it accepted. The drag, the keyboard path and the PUT body "
                          + 'are built and tested; persistence is unverified until the route exists',
                        state: 'shell', contractVerified: false },
  aopOverallAssessment: { item: 'A-01 / A-03', what: 'AOP-level assessment: essentiality, weight of evidence, roll-ups and exports',
                        needs: 'POST /aop/{id}/assess, the aop_topic_results registry and the essentiality block, '
                          + 'plus GET /aop/{id}/report and /aop/{id}/aopwiki.zip for the export menu',
                        state: 'shell', contractVerified: false },
  evidenceConfidence: { item: 'V-03', what: 'Independence-adjusted evidence confidence',
                        needs: 'settled: the count-derived band is withdrawn and the distinct-source count is reported with a reasoned characterisation of the evidence base',
                        state: 'built' },
} satisfies Record<string, Feature>

export type FeatureKey = keyof typeof FEATURES

/** Dev-only: the About panel lists these while any remain unbuilt. */
export const UNBUILT = (Object.entries(FEATURES) as [FeatureKey, Feature][])
  .filter(([, f]) => f.state !== 'built')
