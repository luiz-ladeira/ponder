# Plan: uncertainty statements and the KER, AOP and KE page redesign

Draft of 2026-12-21, for approval. All questions are answered. Item numbers are those of the placement audit of 2026-12-21 (removed from the repository; see the git history). Where the owner wrote "18" twice, the second is read as item 19. Nothing here has been built. The simplicity rule in `CLAUDE.md` applies to every work package: if a smaller change meets the requirement, make the smaller change. The Handbook reference is the AOP Developers' Handbook v2.8 (https://aopwiki.org/handbooks/6); earlier versions are archived and not used.

## 1. Facts that shape the plan

1. **AOP-Wiki content is already structure-only in the code.** `backend/sources/aopwiki/structure_only.py` blanks KE, KER and AOP free text at fetch, and `snapshot.py:212` states that the wiki's own confidence ratings are not read. The report's items 20, 24 and 26 described a state that no longer exists (they leaned on the older `KE_TOPIC_GAP.md`). The work for them is to prove no leak remains and to delete dead display code (WP 0).
2. **Removing the XML export removes the schema constraint.** KE uncertainty no longer needs a wiki text field. Statements live only in Ponder's own page, report, PDF and ZIP exports.
3. **The Handbook has no L/M/H for measurability.** Section 2H asks, per method, for the type of measurement and its relative scientific confidence (fit for purpose, direct or indirect measure, reproducible, accepted in the scientific or regulatory community). The only graded KE scale is the optional Low/Moderate/High applicability call in 2I, which the Handbook assigns to expert judgement. The current KE prompt drafts that call; it is removed (WP 7).
4. **A KER assessment already holds everything the KE page and the Methods need.** It has queried, retrieved the full text, indexed it, and extracted statements. KE content today is made inside `run_topics` (`ke_content.py`) and stored on the KER record, and methods extraction is a separate manual route that cannot see the run's papers once the session cache is gone. Both are re-plumbed onto the run (WP 7).

## 2. Decisions from the owner

| Question | Decision |
|---|---|
| A. Response-response, time scale, feedback loops | Uncertainty statement written from data only; otherwise "not characterised", no filler |
| B. Evidence Collection Strategy | No statement on the topic; its limits go in the process block |
| C. AOP weight-of-evidence summary | No dominant item; counts by rating, count of Not Specified, weakest KER |
| D1. KE description uncertainty | Add |
| D2. KE how it is measured uncertainty | Add |
| D3. KE applicability uncertainty | Add, with a breakdown of supporting statements by data type (in silico, in vitro, in vivo) shown to the author as an aid, never turned into a call |
| F. Who completes the KE page and the Methods | The KER run, in the same job (2026-12-21). Dedicated extraction agents or scripts may be added for it. This supersedes the catalogue plan's decision that no extraction runs at the end of an assessment |
| E. KE measurability | The LLM only extracts method descriptions, matched to the methods catalogue. Any rating is expert judgement, entered in editable fields by the user. No drafted measurability call, no counts |

## 3. Work packages

Lead agents are the project's own team (`.claude/agents/team`). `team-lead` sequences them and enforces file ownership. Each package starts with `tdd-guide` writing the failing tests, and ends with `python-reviewer` or `react-reviewer`, plus `silent-failure-hunter` where a fallback is removed.

| WP | Items | Work | Lead agent | Review | After |
|---|---|---|---|---|---|
| 0 | 20, 26 | Read-only leak map first: does any AOP-Wiki free text, term or rating reach a page, prompt, export or UI? Then delete dead code (`ke_block._wiki_value` and its "from AOP-Wiki, not assessed" labels, stale `KE_TOPIC_GAP.md` rows). Extend `test_aopwiki_structure_only.py` so a fixture KE, KER and AOP produce no wiki text or rating in any output | `code-explorer`, then `python-reviewer` | `silent-failure-hunter` | none |
| 1 | 9 | Remove the AOP-Wiki XML export completely: `backend/synthesis/aopwiki_xml.py`; the XML builders that depend on it (`xml_builder.py`, `build_aop_xml` in `aop_page.py`, `ke_page.py`); the `/evaluation/{id}/xml` route and the `xml` format in `ke_routes.py`; the export menu entries; their tests and docs. The snapshot reader stays | `code-explorer` (impact map), `python-reviewer` | `fastapi-reviewer`, `react-reviewer` | none |
| 2 | 1, 2, 3, 4, 5, 6, 8, 11, 30, 31 | KER engine and prompts. Optional `uncertainties` ("leave empty if none"), no fallback sentence or defect check. Plausibility lists unfilled strands; empirical support gets supporting versus contradicting counts from stored statements; QU only where numbers were extracted; response-response, time scale and feedback loops get a statement only from data (decision A); modulating factors may be empty. Remove the fixed text on AOPs referencing. Evidence Collection Strategy gets no statement (decision B). The synthesis takes the applicability indirectness input (item 5) only. Process block collected by the engine from search log, retrieval status, span verification, abstentions, failed calls and vote agreement, with tool-failure text removed from `uncertainties` | `llm-agent-engineer` (prompts), `python-reviewer` (engine) | `aop-wiki-specialist` | WP 1 |
| 3 | 5, notes | Applicability topics (taxonomic, sex, life stage): remove the rating (`_APPLICABILITY_RATINGS` in `topic_engine.py` still assigns one although the registry says `rated=False`; clear every consumer of it), and give each an indirectness uncertainty built from statement metadata. Domain of Applicability follows | `python-reviewer` | `aop-wiki-specialist` | WP 2 |
| 4 | notes | KER page. For plausibility, empirical support and QU: remove the uncertainty, the methods statement and, for empirical support, the table from the KER page; they appear only in the WoE evaluation panel, which already shows `cr.uncertainties`. Remove the Uncertainties card at the end of "Uncertainties and Inconsistencies". Add a link from the KER description to that topic. Show the process block under "About this Ponder draft" | `frontend-ux` | `react-reviewer`, `a11y-architect` | WP 2 |
| 5 | 13-19 | AOP level. Essentiality: drop the publication-bias sentence, allow "none found" with counts. Overall description and potential applications: `_envelope(..., uncertainties=False)`. Domain of applicability: coverage across the child KERs. WoE summary: counts by rating, count of Not Specified and the weakest KER, no aggregate rating and no dominant item (decision C). Quantitative considerations: how many KERs supply numbers. Modulating factors: allow empty | `llm-agent-engineer`, `python-reviewer` | `aop-wiki-specialist` | WP 2 |
| 6 | wording | No section marks anywhere in the app. Change user-visible strings (13 lines in 6 frontend files, plus backend templates and exports), rename "Uncertainties by Handbook §3G-ii class:" to "Uncertainties by class:", and remove section codes from prompts and texts, with no replacement: do not cite Handbook sections by code or by name anywhere (owner decision 2026-12-22), so the model has nothing to echo. No Handbook mention stays, not even in the class label. Code comments stay. A test scans rendered output and UI fixtures for `§` | `aop-wiki-specialist` (correct v2.8 section names), `doc-updater` | `llm-agent-engineer` | WP 2-5 (touches many files, so last) |
| 7a | 21-25 | Run plumbing: a post-verdict "KE and methods completion" stage inside the KER job, the corrected import rule, failure isolation, progress, cancel, usage ledger, re-run route (section 4.1 to 4.3) | `code-architect` (blueprint), then `python-reviewer` | `fastapi-reviewer`, `silent-failure-hunter` | WP 0, WP 2 |
| 7b | 21, 22, 25 | KE agents: description, applicability, uncertainty fields, KE record writes with edited-field protection (section 4.4 to 4.5) | `llm-agent-engineer`, `python-reviewer` | `aop-wiki-specialist`, `rag-pipeline-reviewer` | WP 7a |
| 7c | 23, 24 | Methods: plug the catalogue extractor into the stage, link rows to both KEs, add the confidence fields on the method-to-KE link, assemble measurement uncertainty from quoted fields (section 4.6) | `llm-agent-engineer`, `database-reviewer` (migration) | `data-steward` (licence gate), `python-reviewer` | WP 7a |
| 7d | 22-25 | KE page and Methods tab: states, editable expert fields, read-only KE block on the KER page (section 4.7) | `frontend-ux` | `react-reviewer`, `a11y-architect` | WP 7b, 7c |

## 4. WP 7: the KER run completes the KE page and the Methods

### 4.1 Today and the corrected paths

| Path | Today | Corrected |
|---|---|---|
| Job path | `agent/orchestrator.py` builds the corpus, runs `KERAssessor.assess()` (which calls `run_topics`, which calls `run_ke_content`), then writes the record | The orchestrator calls one more function after `assess()` returns and the verdicts are final: `run_ke_completion(record, passage_store, client, ...)` |
| Where the code lives | KE content in `backend/assessment/ke_content.py`, inside the verdict path | A new module outside the verdict list, `backend/agent/ke_methods_stage.py`, with the KE agents beside it. `run_ke_content` is removed from `run_topics` |
| Import rule NM-08 | `test_catalogue_import_graph` forbids the catalogue in `assessor.py`, `topic_engine.py`, `orchestrator.py` and every other verdict module | The rule's purpose stays: a method row never enters a prompt, rating or verdict. Rule becomes direction-aware: the run may **write** the catalogue only through `ke_methods_stage.py`, which is added to `ALLOWED_IMPORTERS` with that reason; no verdict module reads it. Two new tests: the stage runs after the final ratings and changes none (same fixture run with the stage on and off gives identical ratings and narratives), and no verdict module imports the stage except `orchestrator.py`, which receives only a summary dict back |
| Papers | Extraction reads cited papers from the session cache in a later request, so a paper may be gone | The stage runs inside the job while the full text is in hand, so `unavailable` papers disappear for new runs. Licence gate unchanged: CC BY-ND and unknown are skipped |
| KE storage | `record.ke_content[side]` on the KER record | Per KE, in `ke_evaluations` (versioned by `ke_id`, `KeStore`), so one KE shared by many KERs and AOPs is completed once and reused |
| Methods trigger | `POST /catalogue/evaluations/{eval_id}/extract`, manual | The stage. The route stays as a re-run for assessments made before this change, and calls the same function. One code path |
| Metering | `metered_run("catalogue_extract", ...)` in the route | The stage's calls count inside the KER run's meter under a stage label `ke_completion`, so the usage ledger shows them |

### 4.2 The stage

Runs once per KER run, for both KEs, after verdicts, as the last step before the record is saved. In order:

1. **Methods agent** (existing `paper_extraction.extract_papers`, no new model code): the papers the run cited, the two KEs named by id and title only. Rows enter as drafts with a quote per detail; `persist` merges into existing rows. Links go to both KEs.
2. **KE description agent** (new): from the run's indexed passages retrieved for that KE, as `run_ke_content` retrieves today, with every sentence carried by a verified span.
3. **KE applicability agent** (new, reusing the KE descriptor prompt parts): taxon, sex and life-stage terms with the supporting statements and their data type. It drafts terms and never the evidence call.
4. **Uncertainty assembler** (script, no model): measurement uncertainty from the quoted catalogue fields, applicability and description uncertainty sentences from the agents, absence statements from retrieval counts, and the process block.

The agents may be separate prompts or scripts; each is a small function with the injected model call, as the catalogue extractor is.

### 4.3 Failure, cancel, cost

- **A stage failure never fails the KER run.** It is recorded in the process block as "KE and methods completion did not finish: ...", per KE and per agent, and the KER result is saved as it stands. A cancelled run stops the stage cooperatively and writes nothing from it, as the KER record is not written when cancelled.
- **Progress** reports the stage as its own step, with a real percentage, in the console.
- **Cost** is an extra model call per paper for methods and about two per KE, shown in the usage ledger. There is no switch: the owner decision is that a KER run completes them.

### 4.4 KE fields and states

1. **Fields.** Register `description_uncertainty`, `measurement_uncertainty` and `applicability_uncertainty` in `FIELD_POLICY` (`policy_for` raises on an unregistered field). All are grounded drafts, optional, not required for export. Each sentence carries a verified span. A statement of absence ("no method found") has no span, so the engine writes it from retrieval counts, never the model.
2. **Three states** per topic: not drafted, none identified (with counts), or text. "Not drafted" is never shown as "no uncertainty".
3. **Edited fields are never overwritten.** A later run replaces only its own earlier draft of a field, and only when the user has not edited it. If the field was edited, the new draft is kept as a proposal the user can accept, and the run summary says so.

### 4.5 Description and applicability

- **Description.** Drafted, with an optional uncertainty (what is not characterised about the event). The Handbook gives the description no uncertainty slot and asks for one isolated modular event, so the sentence is kept apart and never edited into the description text.
- **Applicability.** Terms drafted from spans. The Low/Moderate/High evidence call is an editable human field. Beside it the engine shows per term the supporting statements by data type (in silico, in vitro, in vivo). The optional sentence covers terms resting only on other species or on non-in-vivo data.

### 4.6 Methods

- The KE page shows the catalogue rows for the KE; it no longer runs its own measurement extraction. The measurability call, the per-group rows and the separate `verified_measurements` items are removed from `ke_content.py` and `build_ke_content_prompt`.
- Beside each method, editable expert-judgement fields use the Handbook v2.8 criteria as labels: fit for purpose, direct or indirect measure, reproducible, accepted in the scientific or regulatory community. They start blank, belong to the user, and carry the user's name and date. They live on the method-to-KE link (a catalogue migration, `database-reviewer`). Validation or test-guideline status stays human-only.
- The measurement uncertainty is assembled from the quoted catalogue fields the rows already hold (limits of detection and quantification, interference note, saturation note, precision, window of sensitivity, applicability domain, demonstrated taxon). An empty field reads "not reported".

### 4.7 Pages

The KE page shows the three states and the editable fields. The Methods tab is unchanged except for the new link fields. The KER page keeps a read-only block per KE with a link to the KE page; it no longer holds KE content of its own.

### 4a. Methods catalogue status, checked 2026-12-21

Read from `backend/catalogue/`, `docs/roadmap/PLAN_methods_catalogue.md` and the tests; `test_catalogue_extraction.py`, `test_catalogue_import_graph.py` and `test_catalogue_no_aopwiki_text.py` pass (34 tests, run in WSL). The extraction tests drive a stub model, and I did not check whether it has been run against a real model.

- **Built (phases 1 to 5):** Methods tab, member scoping, extraction from papers, curation (accept, edit, reject), KE coverage view, CSV, JSON and EMOD export, hand-entered methods with private, project or platform sharing, units. Rows enter as `ponder_llm_proposed` drafts; validation state and regulatory acceptance are human entries.
- **Extracted with a quote per detail:** measurement principle, analyte, sample matrix, limit of detection and quantification, controls, test guideline, upper limit, dynamic range, interference and saturation notes, intra- and inter-assay precision, applicability domain, demonstrated taxon and window of sensitivity. A detail whose quote is not found stays empty; a method whose own quote is not found is dropped.
- **Already matched:** `persist` merges an extracted method into an existing row through a reuse matcher; a user-entered row is never merged into.
- **Gaps against this plan:** the confidence fields of 4.6 do not exist (the link carries a curator-set relevance of direct, indirect or proxy, and validation state is a closed human field); there is no in-run trigger (4.1); the import rule needs the direction-aware change (4.1).
- **Owner decisions this plan overrides:** the catalogue plan's "no automatic run at the end of an assessment" (decision F). Its other rules stand: AOP-Wiki supplies structure only, drafts need a person to accept, ND papers are not read.
- **Not done in the catalogue plan, and out of scope here:** per-KE-component link, the counsel-dependent licence step (D10 C), ORCID and contact fields.

Order inside WP 7: 7a first (nothing else can land without the stage), then 7c (methods, most commonly stated KE uncertainty, and the code already exists), 7b, then 7d.

## 5. Item by item

| Item | Plan |
|---|---|
| 1, 2, 3 | WP 2; shown only in the WoE panel (WP 4) |
| 4 | WP 2, statement from data only (decision A) |
| 5, 6 | WP 2, WP 3 |
| 7 | Not added. The synthesis input is item 5 only |
| 8 | WP 2; Uncertainties card removed in WP 4 |
| 9 | WP 1 |
| 10 | No change; the overall text keeps joining the axes |
| 11 | WP 2 |
| 12 | No change, plus the link from the KER description (WP 4); Evidence Collection Strategy per decision B |
| 13-19 | WP 5 |
| 20 | Premise corrected (fact 1); WP 0 |
| 21 | Decided (D1 to D3); WP 7b |
| 22, 23, 25 | WP 7b, 7c, 7d |
| 24 | Decision E; WP 7c, measurability call removed |
| 26 | Dropped with WP 0 and WP 1 |
| 27, 28, 29 | No change |
| 30 | WP 2 (data) and WP 4 (display) |
| 31 | WP 2; three-state storage for the KE in WP 7 |

## 6. Order and acceptance

1. WP 0 and WP 1 in parallel (disjoint files); WP 0 starts read-only.
2. WP 2, then WP 3.
3. WP 4 and WP 5 in parallel. WP 7a starts after WP 2, because both change `topic_engine.py` and the stage takes `run_ke_content` out of it; then 7c, 7b, 7d (section 4).
4. WP 6 last.

Each package is accepted on a green suite plus its own test: no wiki text in any output (WP 0), no XML route or import left (WP 1), no empty-field fallback sentence (WP 2), no rating on the three applicability topics (WP 3), no uncertainty or methods text for the three WoE topics on the KER page (WP 4), no `§` in rendered output (WP 6), no drafted measurability call and every extracted method matched or marked "not in catalogue" (WP 7); a KER run fills the KE and Methods pages, a stage failure leaves the KER result intact, the run changes no rating with the stage on or off, and no verdict module reads the catalogue (WP 7a).

## 7. Navigation decisions from the 2026-12-21 audit

Source: the site-map audit of 2026-12-21 (removed from the repository; see the git history), findings 7 and 8 only. **Decided by the owner on 2026-12-22:** finding 7, verdict first with a status line (the "Owner to decide" question there is answered: the KER page opens early); finding 8, the Methods catalogue is the one detail page, with back label "← KE <id>". The text below is the proposal as written; what stays open in it is the KER block (list of methods or a count with a link).

- **Finding 7: the KE stage and the run page.** The stage runs inside the KER job (4.2), and `RunPage.tsx:31` opens the KER page as soon as the job is `done`, so a reader can land on a KE page whose content is still arriving. Proposal: the job marks the verdict done before the stage starts; the run page shows the stage as a status line with its own percentage (4.3); a KE whose stage has not finished shows a "still being completed" state on its KE page, and the three states of 4.4 appear once it is done. Owner to decide: whether the run page waits for the stage, or the KER page opens early with the status line.
- **Finding 8: one detail page for a method.** Methods are shown in three places today: the Methods tab, the KE page's Methods section (`KeTab.tsx:462` links to the console Methods tab) and the KER block (4.7). Proposal: the Methods catalogue detail page is the one page where a method is read. Every method link (KE page, KER block, Methods tab) opens it, and its back link reads "← KE <id>" (the KE page it came from), stored under `ORIGIN_KEY` (`origin.ts`) as the KER and AOP back links already are. Owner to decide: whether the KER block lists the methods or shows a count with a link to the KE page.

This plan is not linked from `Roadmap_Ponder.md` until you approve it.
