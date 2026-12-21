# Checklist: Ponder against the AOP Handbook, FAIR and the AOP literature

Status on 2026-12-21, read from the code at commit `a02d178` (branch `ker-workspace`, equal to `main`). Source: [PONDER_vs_AOP_Handbook_FAIR_gap_report.md](PONDER_vs_AOP_Handbook_FAIR_gap_report.md) of 2026-12-17 and its section "Status update 2026-12-21". This file replaces the checklist PDF of 2026-12-21, which had no Markdown source; the PDF of the same name is now built from this file.

Nothing was run for this checklist. Each status is a reading of the source at `a02d178` and a diff against `e00815e`, the commit that added the report; a commit message alone never counted as evidence. Paths are relative to the repository root; a bare file name refers to the full path given earlier in the file.

**Status.** Closed: the requirement is met. Partly closed: some of the strategy is in the code. Still open: no change that meets it. Superseded: the question no longer applies.

**Stage** is the order of work in `.claude/agent-team/WORKFLOW.md`: 1 make the project checkable, 2 close what exposure creates, 3 make artefacts traceable, 4 withdraw what is not true, 5 make it deployable, 6 measure, 7 extend. Within each group the open lines run in stage order; closed and superseded lines come last. **Size**: S days, M weeks, L months or a decision outside engineering. **Plan** is the action number in Section 6 of the report.

## Counts

| Status | Lines |
|---|---|
| Closed | 0 |
| Partly closed | 3 (D4, D5, W23) |
| Still open | 69 |
| Superseded | 1 (wiki 2.9 collections) |
| **All lines** | **73** |
| New gaps (last group) | 8 |

## Open lines by stage

- **Stage 1, checkable:** CI backend job.
- **Stage 2, exposure:** FA-14, FAIR4RS, FA-30, custom-method switch.
- **Stage 3, traceable:** N1, E9, E6, D5, FA-28, FA-2, FA-6, FA-11, FA-22, FA-18, FA-10, FA-25, FA-9, FA-20, `set_instance_namespace`, XSD version, G-5.
- **Stage 4, withdraw what is not true:** Bradford Hill wording, Svingen reference, F2, E8, I5, J4, G1, A3, N2, P5, D2, D3, D4, D6, M3, E2, W21, W22, rated-topics helper, `features.ts`, `compose.yaml`, G-4, G-6, G-7, G-8.
- **Stage 5, deployable:** W8.
- **Stage 6, measure:** W28, W13, W23, W24, W5.
- **Stage 7, extend:** A9, A10, A11, K1, I4, O4, I7, E4, E5, J3, B1, H5, C5, M2, W11, W12, W16, FA-24, FA-32, FA-33, FA-35, FA-4, FA-34, FAIR profile and ORCID, G-1, G-2, G-3.

## Edition, wording and attribution (report 3.1)

- [ ] **N1** Handbook edition recorded on no rating, snapshot or export. Still open. Stage 3, S, plan 1. Evidence: `backend/store/ponder_snapshots.py:54` has no edition; the only `handbook-version` writer, `backend/synthesis/aop_page.py:229`, carries none and is reachable from no route (G-6).
- [ ] **F2** Methodology note credits Becker et al. 2015 for the framework, the rubric and the rank order. Still open. Stage 4, S, plan 2. Evidence: `backend/synthesis/report.py:510-535`.
- [ ] **E8** Empirical-support descriptors and questions match no single 2.8 location. Still open. Stage 4, S, plan 1. Evidence: `backend/assessment/prompts.py:65-100` unchanged; only three citation lines changed (near 1242, 1408 and 1476).
- [ ] **I5** Quantitative-understanding High cell differs by one verb spelling. Still open. Stage 4, S, plan 1. Evidence: `prompts.py` descriptor block unchanged since `e00815e`.
- [ ] **J4** Essentiality Moderate cell elided; provenance names 2.5 and 2.7. Still open. Stage 4, S, plan 1. Evidence: `backend/assessment/essentiality.py:63-134` unchanged.
- [ ] **G1** Uncertainties section cited at a wrong address at six sites. Still open. Stage 4, S, plan 2. Evidence: `prompts.py:931-999` and `backend/assessment/topics.py:131` unchanged.
- [ ] **A3** AOP short-name limit 120 where the Handbook gives 90. Still open. Stage 4, S, plan 3. Evidence: `backend/assessment/aop_structure_rules.py:54`.
- [ ] **N2** OECD status collapsed from several fields; review group undefined. Still open. Stage 4, S, plan 3. Evidence: `backend/sources/aopwiki/native_json.py:295`; `backend/assessment/graded_reference.py:33-35`.
- [ ] **P5** Reference format neither claimed in the export nor checked. Still open. Stage 4, S, plan 4. Evidence: claim only in a docstring, `report.py:3`; one helper and one fixed wording for a missing record, `backend/assessment/citations.py:39, 174-212`.
- [ ] **I7** Modulating-factor rows collapsed in the XML and filed under the wrong section; four effect kinds unnamed. Still open. Stage 7, S, plan 5. Evidence: `backend/synthesis/xml_builder.py:220-236` unchanged; Markdown and HTML tables at `report.py:186-196` predate the report.

## Built and tested, connected to nothing (report 3.2)

- [ ] **A9** Abstract rule (200 to 400 words, no unsupported confidence call) runs only in its test. Still open. Stage 7, M, plan 15. Evidence: `backend/agent/aop_completion.py` has no importer outside `tests/unit/test_aop_completion.py`.
- [ ] **A10** Development strategy not on the AOP record. Still open. Stage 7, M, plan 15. Evidence: section printed as "Not completed", `aop_page.py:904, 983`; reader at `backend/sources/aopwiki/dropped_fields.py:114-117`.
- [ ] **A11** Point of contact, contributors and coaches not on the AOP record. Still open. Stage 7, M, plan 15. Evidence: "Not completed" at `aop_page.py:858-859, 971-974`; `frontend/src/aop/types.ts:214-219` declares the fields and no route sends them.
- [ ] **K1** Prototypical-stressor qualification never called. Still open. Stage 7, M, plan 15. Evidence: `aop_completion.py:259-316` unwired.
- [ ] **I4** Feedback-loop flag set by no server. Still open. Stage 7, S, plan 6. Evidence: read at `frontend/src/aop/api.ts:69`; no backend writer of `feedback_loop`.
- [ ] **O4** Feedback marker on the pathway can only be true in a test. Still open. Stage 7, S, plan 6. Evidence: `frontend/src/components/aop/AopPathway.tsx:207, 880`.

## Evidence that exists and is not rendered (report 3.3)

- [ ] **E9** Rationales cannot be followed to statement identifiers in the document. Still open. Stage 3, S, plan 5. Evidence: no statement identifier rendered in `report.py` or `backend/synthesis/aopwiki_page.py`.
- [ ] **E4** Study-record table reaches the console and no export. Still open. Stage 7, M, plan 19. Evidence: `study_records` read only at `backend/synthesis/aop_tables.py:246`.
- [ ] **E5** Dose, time and incidence concordance subsections absent. Still open. Stage 7, S to M, plan 5. Evidence: one group table, `report.py:124-134`; `backend/synthesis/ker_page_order.py:12-28` unchanged.
- [ ] **J3** Essentiality table has the wrong columns. Still open. Stage 7, S, plan 5. Evidence: `aop_page.py:648-650`.

## Evidence collection strategy (report 3.4)

- [ ] **D5** Repository links and per-arm query URLs. Partly closed. Stage 3, S, plan 4. Evidence: per-arm query, database, filters, window, count and date at `GET /evaluation/{eval_id}/strategy` (`backend/synthesis/evidence_strategy.py:27-45, 118-134`); queries in `log.txt` (`backend/synthesis/session_log.py:48-51`); no Europe PMC query URL and no searches table in the report.
- [ ] **D2** Absence of screening not declared on the page. Still open. Stage 4, S, plan 4. Evidence: the narrative, `evidence_strategy.py:73-115`, has no sentence on screening.
- [ ] **D3** Design-code summary not named in place of an appraisal instrument. Still open. Stage 4, S, plan 4. Evidence: as D2; `backend/assessment/paper_design.py:1-19`.
- [ ] **D4** Data extraction strategy. Partly closed. Stage 4, S, plan 4. Evidence: extracted and reviewer-accepted counts, `evidence_strategy.py:99-103`; the extraction pipeline is still not described.
- [ ] **D6** Alternatives to a literature search not named as not exercised. Still open. Stage 4, S, plan 4. Evidence: `evidence_strategy.py:82-88` names Europe PMC open access only.

## Other Handbook items (report 3.5)

- [ ] **M3** No export names the review elements that were not performed. Still open. Stage 4, S, plan 4. Evidence: the independence statement, `backend/synthesis/policy_text.py:22-26`, travels in every report and README (`backend/synthesis/workspace_export.py:98-99`) and names none.
- [ ] **E2** Plausibility prompt admits reviews; the research-only filter removes them. Still open. Stage 4, S, plan 7. Evidence: `backend/retrieval/epmc.py:508-514`.
- [ ] **B1** No check that an authored key event title names an object and a direction of change. Still open. Stage 7, S. Evidence: `backend/assessment/modularity_lint.py:29-35` unchanged.
- [ ] **H5** Life-stage terms never written to the KER XML. Still open. Stage 7, M, plan 23. Evidence: `xml_builder.py:58-60` unchanged; the KER XML is still routed at `backend/api/app.py:2800`.

## FAIR items (report 3.6)

- [ ] **FA-14 and FAIR4RS** No licence for the software or its outputs; no `LICENSE`, DOI or tagged release. Still open. Stage 2, S after the owner decides, plan 11. Evidence: `pyproject.toml:17`, `CITATION.cff:7`, `codemeta.json:6` read `NOASSERTION`; no `LICENSE` file.
- [ ] **FA-30** Release deposit carries no attribution or share-alike notice. Still open. Stage 2, S, plan 9. Evidence: `backend/export/release.py:29`; `attribution_block` called only at `backend/export/catalogue_export.py:153`.
- [ ] **FA-28** PROV lacks a role agent and revisions, and has left the KER and AOP exports. Still open, regressed. Stage 3, S then M. Evidence: PROV-O reachable only at `backend/api/ke_routes.py:319-321`; see G-5.
- [ ] **FA-2** No dataset-level metadata record. Still open, regressed. Stage 3, M, plan 25. Evidence: the workspace README is a file list, `workspace_export.py:77-100`; the manifest and provenance files went with the submission proposal.
- [ ] **FA-6, FA-11, FA-22** Placeholder namespace, two prefix forms, unresolvable URNs. Still open. Stage 3, S to M after the owner decides, plan 12. Evidence: `backend/export/jsonld.py:39`, `backend/export/shapes.py:33`, `backend/sources/identifiers.py:175`.
- [ ] **FA-10, FA-18** JSON-LD and RO-Crate writers and the identifiers.org mapping reach no route. Still open. Stage 3, S to M, plan 10. Evidence: no JSON-LD or crate route in `backend/api/catalogue_routes.py`.
- [ ] **FA-25** Bundles are plain ZIP files. Still open. Stage 3, M, plan 20. Evidence: `workspace_export.py:120-126`.
- [ ] **FA-9** Tombstones travel in no export. Still open. Stage 3, S, plan 9. Evidence: `release.py` unchanged.
- [ ] **FA-20** No published JSON Schema for release files. Still open. Stage 3, M, plan 25. Evidence: none in the repository.
- [ ] **FA-32** Quantitative findings stored as strings without unit. Still open. Stage 7, M, plan 24. Evidence: `backend/models/evaluation.py:792`.
- [ ] **FA-33** OHT 201 mapping second-hand; ToxTemp referenced nowhere. Still open. Stage 7, M, plan 25. Evidence: no mapping in `docs/`; the new study types (`docs/roadmap/ker_workspace_contract.md:8`) are Ponder's own list.

## Weight-of-evidence items (report 3.7)

- [ ] **W22** Publication bias: no coverage fraction or bias direction in the report. Still open. Stage 4, S, plan 13. Evidence: the narrative gives counts only, `evidence_strategy.py:90-97`; `backend/retrieval/pubmed_coverage.py` unchanged.
- [ ] **W8** Roll-up invariant is a bare `assert`, removed under `python -O`. Still open. Stage 5, S, plan 8. Evidence: `backend/assessment/verdict_engine.py:564`.
- [ ] **W23** No dual screening or extraction; second readings log-only. Partly closed. Stage 6, S to M, plan 27. Evidence: reviewer-accepted share in the narrative, `evidence_strategy.py:99-103`; no per-axis share and no stance-disagreement share.
- [ ] **W24** Source overlap between linked relationships not measured. Still open. Stage 6, M, plan 22. Evidence: no overlap computation at AOP derivation.
- [ ] **W5** Incidence concordance only a sentence. Still open. Stage 6, S to M. Evidence: `backend/assessment/study_extractor.py:400-402`.
- [ ] **W12** No counter-only evidence state; no named alternative causes. Still open. Stage 7, S to M, plans 13 and 22. Evidence: `verdict_engine.py:637-660`.

## Missing: Handbook and FAIR (report 4.1 and 4.2)

- [ ] **E6** Other evidence elicited, parsed and discarded. Still open. Stage 3, S, plan 5. Evidence: no `other_evidence` in `backend/synthesis` or `frontend/src`.
- [ ] **C5** Evidence for the biological domain of applicability never written. Still open. Stage 7, S, plan 5. Evidence: `xml_builder.py:239-291` unchanged.
- [ ] **M2** No compliance checklist or coach field. Still open. Stage 7, M, plan 21. Evidence: `GET /evaluation/{eval_id}/export-fitness` kept as a read (`app.py:1999`).
- [ ] **FA-24** No RDF or JSON-LD form of an assessment. Still open. Stage 7, M, plan 20. Evidence: none.
- [ ] **FA-35** No DOI. Still open. Stage 7, S after the licence, plan 11. Evidence: none.
- [ ] **FA-4** No public deposit or registry entry. Still open. Stage 7, M, plan 26. Evidence: none.
- [ ] **FA-34** No queryable graph interface. Still open. Stage 7, L, plan 31. Evidence: none.

## Missing: weight of evidence and roadmap (report 4.3 and 4.4)

- [ ] **W21** No risk-of-bias judgement; the dead rubric string persists. Still open. Stage 4, S then L, plans 8 and 30. Evidence: `verdict_engine.py:118-120`.
- [ ] **W28** No comparison with curated AOP gradings. Still open. Stage 6, M, plan 16. Evidence: no result or gold set.
- [ ] **W13** Mediation not separated from parallel induction. Still open. Stage 6, M, plan 17. Evidence: `backend/assessment/domain_scope.py:256`; no `independent_manipulation` in `backend`.
- [ ] **W11** Human relevance and species concordance never asked. Still open. Stage 7, M, plan 18. Evidence: no `human_relevance` in `backend`.
- [ ] **W16** No network structure across AOPs. Still open. Stage 7, S to L, plans 13 and 28. Evidence: none.
- [ ] **FAIR profile and ORCID** No FAIR Implementation Profile; ORCID policy undecided. Still open. Stage 7, S to M, plan 14. Evidence: none; ORCID sign-in planned for January 2027 (`docs/roadmap/Roadmap_Ponder.md`).

## Inaccurate statements, stale documents and owner questions (report 7)

- [ ] **CI backend job** The backend suite runs in no CI job. Still open. Stage 1, S. Evidence: `.github/workflows/ci.yml:3-4`.
- [ ] **Custom-method sharing switch** Platform-visible custom methods do not read the sharing switch. Still open, owner decision. Stage 2, S. Evidence: sharing now on by default, `start.sh:15-18`; `backend/api/visibility.py:35-44`; no `sharing_enabled` in `catalogue_routes.py:753-761`.
- [ ] **`set_instance_namespace`** No caller, so two instances mint the same GUID. Still open. Stage 3, S. Evidence: `backend/sources/identifiers.py:72`.
- [ ] **XSD version** The repository schema carries no version annotation. Still open. Stage 3, S. Evidence: `schema/aop-wiki.xsd:1-2` unchanged.
- [ ] **Bradford Hill wording** The tool says it rates the three tailored considerations. Still open. Stage 4, S, plan 2. Evidence: `app.py:2087, 2097-2100`; the methodology note, `report.py:510`.
- [ ] **Svingen et al. 2021** Wrong title and DOI. Still open. Stage 4, S, plan 2. Evidence: `app.py:2746-2748`; `verdict_engine.py:44`.
- [ ] **Rated-topics helper** Returns four keys where the Handbook has three axes. Still open. Stage 4, S. Evidence: `topics.py:244-245`.
- [ ] **`features.ts`** Marks built features as blocked or shell. Still open. Stage 4, S. Evidence: `frontend/src/features.ts:51-85` unchanged.
- [ ] **`compose.yaml`** Cites a deploy script, image and digest check that do not exist. Still open. Stage 4, S. Evidence: file unchanged since the report.
- [x] **Wiki 2.9 collections** Could a project be a wiki collection on submission? Superseded. Evidence: the submission proposal is removed, `ker_workspace_contract.md:32`; test `test_the_retired_proposal_routes_are_gone`, `tests/unit/test_workspace_exports.py:174`.

## New gaps found on 2026-12-21

- [ ] **G-5** KER and AOP exports lost the PROV-O graph, origins table and manifest with the submission proposal. Open. Stage 3, S. Evidence: the workspace ZIP holds four files, `workspace_export.py:103-126`; PROV-O only at `ke_routes.py:319-321`.
- [ ] **G-4** The AOP export says Ponder does not draw the pathway, while the workspace draws it. Open. Stage 4, S. Evidence: `aop_page.py:891-894, 969`; `AopPathway.tsx`.
- [ ] **G-6** The AOP XML builder reaches no route. Open. Stage 4, S (route it or remove it). Evidence: `aop_page.py:170, 519`; no caller in `backend/api`.
- [ ] **G-7** Reviewer references reach the rating prompts without span verification, while the methodology note says every claim is grounded verbatim. Open. Stage 4, S. Evidence: `backend/assessment/reviewer_refs.py:115-175`; `report.py:510-513`.
- [ ] **G-8** The uncertainty proposal is not acted on; structural sections still carry forced uncertainty text. Open, owner decision. Stage 4, M. Evidence: `docs/roadmap/REPORT_uncertainty_in_ker_and_aop_assessment.md`, section 1.
- [ ] **G-1** The AOP record stores no point of contact, contributors, coaches or development strategy. Open. Stage 7, M. Evidence: `ker_workspace_contract.md:33`; `dropped_fields.py:114-140`. The development strategy is wiki free text, so the structure-only rule allows only an author-entered value; the people fields need the owner's decision on names in exports.
- [ ] **G-2** Evidence for chemical initiation has no data source and is empty on every MIE page. Open. Stage 7, M. Evidence: `backend/synthesis/ke_page.py:105-107`; no such topic in `backend/assessment/ke_topics.py`.
- [ ] **G-3** Stressor order and the prototypical qualification are not stored. Open. Stage 7, S. Evidence: `backend/models/aop.py:112-116`; list in record order at `aop_page.py:741-744`.
