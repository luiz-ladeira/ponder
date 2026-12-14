# Lane AO: AOP-level evaluation, essentiality, AOP exports and the KE-to-method quantification mapping
> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.

*Ponder full-scope audit, 2026-12-02. Lane tag for new issues: `AO`. Scope: roadmap topic 9 in full, topic 11 for its AOP parts; items A-01 to A-15, H-10, H-11, H-12, H-17, H-20, and the AOP-Wiki XSD obligations.*

---

## 1. Scope and method

### 1.1 What this lane covers

Four things, in the order the brief sets them: the AOP-level evaluation layer as built and as planned; essentiality; AOP-level exports and AOP-Wiki interoperability; and the key-event to quantification-method mapping, which is new design work.

A sibling lane audits Handbook fidelity at the KER level. This report stays off that ground. Where it depends on a Handbook reading, it depends on §4A-4F and Annex 1 item 2 only, and says so at the point of use. The §4B descriptor text itself is not re-verified here: it cannot be, because the Handbook PDF is not in the repository (H-23), and the sibling lane holds that question.

### 1.2 What I ran

This is the part the previous screening could not do, so it is reported first and in full.

The project virtualenv's interpreter is a symlink to `/home/ladeira/.local/share/uv/python/cpython-3.12-linux-x86_64-gnu/bin/python3.12` (`.venv/bin/python`, `.venv/pyvenv.cfg`), outside the granted paths, so it cannot be executed from this sandbox. I therefore built a Python 3.12 environment from the dependency list in `pyproject.toml` and ran the suite against the working tree with the repository root as the working directory, writing nothing into the repository.

One substitution was necessary and is declared: `sentence-transformers` is not installable in the audit sandbox, so `backend/retrieval/passage_store.py:15` cannot import. I supplied a stub module whose `SentenceTransformer.__init__` raises, so a test that genuinely needed an embedding model would fail loudly and not pass silently. No test in the AOP scope instantiated it.

**Result, `tests/unit`, from the repository root: 865 passed, 2 failed, 53 errors, 178 s.**

| Module | Passed | Failed | Errors | Collected |
|---|---|---|---|---|
| `tests/unit/test_aop_layer.py` | 12 | 1 | 21 | 34 |
| `tests/unit/test_aop_authoring.py` | 3 | 0 | 24 | 27 |
| `tests/unit/test_aop_cancellation.py` | 6 | 0 | 8 | 14 |
| `tests/unit/test_aopwiki_page.py` | 10 | 0 | 0 | 10 |
| `tests/unit/test_aopwiki_native.py` | 10 | 0 | 0 | 10 |
| `tests/unit/test_xml_builder.py` | 8 | 0 | 0 | 8 |
| `tests/unit/test_topics.py` | 6 | 0 | 0 | 6 |

Every one of the 53 errors and one of the two failures has a single cause: `tests/fixtures/aop/two_ker_aop.xml` and `tests/fixtures/aop/missing_adjacency_aop.xml` do not exist. `tests/fixtures/aop/` is an empty directory. This is finding AO-01 and it is the most consequential result in this lane.

The second failure, `test_llm_concurrency.py::test_gated_generate_passes_through_and_counts_tokens`, is an artefact of the read-only grant: the test writes to the real `data/llm_token_ledger.sqlite` and the sandbox refuses the write (`Token ledger write failed (attempt to write a readonly database)`). The test is not hermetic, which is a finding for the engineering lane, but it is not a defect in the code under test.

One further harness fact, established by running the same suite twice from two working directories: running from outside the repository root adds 22 failures in `tests/unit/test_evidence_anchors.py`, all from `glob.glob(f"test_runs/{pattern}")` at `tests/unit/test_evidence_anchors.py:30`, a path relative to the current working directory that resolves into the untracked `test_runs/` directory. Those 22 tests therefore cannot run on a clean checkout at all. This is outside my scope and is handed to the engineering and data lanes (see AO-16).

I also ran, in the Python kernel and not against the application: a parse of `data/aop-wiki-snapshot.xml` (52 MB, release 2026-10-01, sha256 recorded in `data/aop-wiki-snapshot.xml.meta.json`) with `lxml.etree.iterparse`, to count the key-event methods fields and the ontology annotations reported in §3.4 and §5; and a read of `aop_full_assessment.csv` to characterise it and to produce the candidate list in §8.1. No backend was started, no provider call was made, no network request was issued, and the live DuckDB was not opened.

### 1.3 What I read and did not run

Read in full: `backend/models/aop.py` (619 lines), `backend/assessment/aop_topics.py`, `backend/assessment/essentiality.py`, `backend/benchmark/eligibility.py`, `backend/store/aop_db.py`, `backend/components/aop` TypeScript for the essentiality block, roadmap topic 9 in full, topic 11 in full, and the Appendix G items A-14, A-15, H-23. Read in the parts that bear on the findings: `backend/agent/aop_orchestrator.py`, `backend/agent/aop_synthesis.py`, `backend/synthesis/aop_page.py`, `backend/synthesis/xml_builder.py`, `backend/api/aop_routes.py`, `backend/assessment/aop_prompts.py`, `backend/ingestion/aopwiki.py`, `backend/ingestion/aopwiki_native.py`, `schema/aop-wiki.xsd`, `docs/DECISIONS.md`.

Not assessed at this depth, and stated so here so no reader infers coverage: `frontend/src/components/aop/AopPathway.tsx` (699 lines, the lane geometry), `AopAuthor.tsx` (800 lines, the from-scratch builder), `AopWorkspace.tsx`, `AopEntry.tsx`, `AopRail.tsx`, and `frontend/src/aop/lanes.ts`. The front-end lane holds those. I read `EssentialityBlock.tsx` in full because A-01's acceptance clause runs through it. No frontend build, no `tsc`, and no component test was run in this lane.

---

## 2. The AOP layer as it stands

### 2.1 The modules that exist

The 2026-10-30 screening recorded that "Track A has not started" and that "No AOP layer exists". That is no longer true of the working tree. Fourteen backend modules and eleven front-end files now carry the AOP layer, all stamped 2026-12-01:

| Concern | File | Size |
|---|---|---|
| Records | `backend/models/aop.py` | 619 lines |
| Store, migrations 4-5 | `backend/store/aop_db.py` | 10.4 KB |
| Topic registry (A-03) | `backend/assessment/aop_topics.py` | 205 lines |
| Essentiality (A-01) | `backend/assessment/essentiality.py` | 24.1 KB |
| Biological levels | `backend/assessment/bio_levels.py` | 9.6 KB |
| AOP prompts | `backend/assessment/aop_prompts.py` | 23.3 KB |
| Orchestration | `backend/agent/aop_orchestrator.py` | 44.6 KB |
| §4 synthesis | `backend/agent/aop_synthesis.py` | 15.3 KB |
| Page, XML, report | `backend/synthesis/aop_page.py` | 40.4 KB |
| API, nine routes | `backend/api/aop_routes.py` | 23.4 KB |
| Route policy | `backend/api/aop_policy.py` | 3.0 KB |
| Benchmark eligibility | `backend/benchmark/eligibility.py` | 7.0 KB |
| Front end | `frontend/src/aop/*`, `frontend/src/components/aop/*` | 3,909 lines |

The load-bearing invariant holds as designed: `run_ker_in_aop` (`backend/agent/aop_orchestrator.py:262-366`) resolves `backend.agent.orchestrator.run_ker_assessment` lazily and calls it with the KER id, a progress callback and a cancel check, and records the returned `EvaluationRecord.id` on the link (`:357-365`). The KER engine is called and not edited. `aop_ker_links` stores only `evaluation_id` as a pointer (`backend/store/aop_db.py:51-59`), so a relationship assessed inside an AOP remains an ordinary `evaluations` row.

### 2.2 What runs end to end, and what has never run

The pipeline is `create_aop_evaluation` → `run_ker_in_aop` (per relationship) → `derive_aop_assessment` → export, driven by two background jobs in `backend/api/aop_routes.py` (`_run_ker_job`, `_run_derive_job:448-501`). `_run_derive_job` wires the live `LiveEssentialityCollector` and `make_llm_rater(client)` through the same seam the tests drive with a stub (`:464-479`).

Three statements about execution can be separated cleanly:

1. **The code path is complete.** There is no `NotImplementedError`, no stub left in the production path, and nine registered API routes.
2. **The offline end-to-end test cannot execute on this tree.** `test_end_to_end_two_ker_aop` (`tests/unit/test_aop_layer.py:552`) errors at setup on the missing fixture. So does every behavioural assertion in the layer, including `test_assess_essentiality_makes_one_call_over_every_key_event`, `test_the_essentiality_table_has_no_confidence_column`, `test_the_synthesis_agent_discards_an_aggregate_rating`, `test_adjacency_is_read_per_relationship_from_the_aop`, `test_each_relationship_exports_its_own_adjacency`, `test_an_unassessed_relationship_exports_not_specified_and_is_listed`, `test_a_ker_inside_an_aop_stays_an_ordinary_evaluation` and `test_aop_wiki_confidence_ratings_never_enter_the_record`.
3. **The live path has never run**, which A-15 already records, and which the owner's AOP 17 session partly contradicts: the second-pass status for A-05 says the owner ran the layer on AOP 17 and reported four defects. That run is not reproducible from the repository, because no fingerprint of it is stored anywhere (AO-02), so it cannot be cited as evidence for an acceptance clause.

What passes today is the twelve fixture-free assertions in `test_aop_layer.py` plus the ten in `test_aopwiki_page.py` and ten in `test_aopwiki_native.py`. These cover the model's structural invariants (no rating field anywhere under `KeEssentialityEvidence`), the registry's shape (`rated_aop_topic_keys() == ['key_event_essentiality']`, every topic mapped to a §4 subsection or flagged non-Handbook, every prose child of `overall-assessment` with a producing topic), and the KER-page export. They do not cover a single run of the layer.

### 2.3 `aop_full_assessment.csv`

Verified today. 599 data rows; header `aop_id,title,oecd_status,n_kers,n_full_lenient,n_full_strict`; untracked (`git ls-files --error-unmatch` fails); no sibling `.meta.json`; no generator anywhere in the repository. `build_donuts.py:11` reads it, and `build_donuts.py:7` hardcodes `RELEASE = "2026-10-01"` as a literal, which happens to agree with `data/aop-wiki-snapshot.xml.meta.json` today but is not read from it.

Two facts about the file that D-02 does not record and that bear on this lane. First, the `aop_id` column holds AOP-Wiki **GUIDs**, not AOP numbers (all 599 are 36 characters), so the file cannot be joined to an AOP number without the snapshot's own GUID map; `ker_assessment_census.csv` is keyed differently. Second, the `title` column is truncated at exactly 70 characters on every long row, which is a visible artefact of whatever script produced it. The file carries no fingerprint of any kind. It cannot be regenerated and its numbers cannot be attributed.

It is nonetheless informative, and §8.1 uses it, with that provenance caveat attached: 114 of the 599 AOPs declare no KER at all, and 52 have every declared KER fully assessed in AOP-Wiki under the strict criterion.

---

## 3. Findings

Severity uses the roadmap's own P0-P3. "P0" here means it blocks the goal the item sits under, which for this lane is the first AOP release (A-05) and the AOP-Wiki interoperability claim.

### 3.1 The acceptance evidence for the AOP layer cannot be reproduced

**AO-01 · P0 · the committed AOP fixtures are absent.** `tests/fixtures/aop/` exists and is empty. Three test modules read `FIXTURES / "two_ker_aop.xml"` (`tests/unit/test_aop_layer.py:79`, `tests/unit/test_aop_authoring.py:51`, `tests/unit/test_aop_cancellation.py:33`) and one reads `FIXTURES / "missing_adjacency_aop.xml"` (`tests/unit/test_aop_layer.py:351`). Neither file is on disk and nothing in the repository generates them. The consequence, measured: 53 errors and 1 failure, which is every behavioural assertion the AOP layer has. The roadmap's claims that A-09's "Both acceptance clauses are met on both paths, over the committed fixtures `tests/fixtures/aop/two_ker_aop.xml` and `missing_adjacency_aop.xml`" and that A-05 ships "an offline end-to-end run over a committed two-KER fixture" are, on the working tree of 2026-12-02, unverifiable. The reported "Backend 917 passed / 1 skipped / 0 failed" cannot describe this tree.

A plausible mechanism, offered as a hypothesis and not as a fact: the implementing session wrote the fixtures into its own workspace, where its tests passed, and the repository is read-only to agent sessions, so the files never reached `tests/fixtures/aop/`. The directory being present and empty is consistent with that. Whatever the cause, the remedy is the same and it is small.

### 3.2 An AOP assessment has no run fingerprint

**AO-02 · P0 · `aop_evaluations` records nothing about how the record was produced.** The DDL is `id, aop_id, version, snapshot_ver, payload, created_at` (`backend/store/aop_db.py:40-48`). There is no corpus digest, no `prompt_bundle_sha`, no model identifier, no code version, no token or cost record. `AopEvaluationRecord` (`backend/models/aop.py:372-420`) carries `snapshot_version`, `progress_log` and `degradations` and no fingerprint field.

This has three consequences that each matter on their own.

*A-15's acceptance clause cannot be satisfied as written.* It requires that "the run's fingerprint is recorded". There is nowhere to record it. Running one real AOP end to end today would produce a record that cannot be attributed to a snapshot, a prompt bundle, a model or a commit.

*The §4B corpus is outside replay.* `LiveEssentialityCollector.__call__` calls `epmc.fetch_fulltext_xml(art.pmcid)` at `backend/assessment/essentiality.py:385` with no `pinned_sha`. R-07 made the JATS cache content-addressed and gave `fetch_fulltext_xml` a `pinned_sha` parameter precisely so a run could be replayed against the text it was grounded on; the essentiality pass does not use it. Under `PONDER_REPLAY` the essentiality pass will be served whatever revision the cache currently holds for each PMCID, with no error, because a cache hit is a hit.

*The essentiality evidence is invisible to every verification tool the project has.* `AopEssentiality.statements` holds the `GroundedStatement` objects inside the record payload by design (documented at `backend/models/aop.py:352-356`). The consequence is that those spans never enter `grounded_statements`, so they are not in the statement bank, not in PonderDB, not seen by `scripts/verify_corpus.py`, and not counted in `evidence_binding_metrics.json`. The §4B confidence call is the one rated judgement the AOP level makes, and it is the only judgement in the system whose evidence no span-verification report covers.

### 3.3 The export tells the reader it is lossless, and it is not

**AO-03 · P0 · a false completeness claim on the AOP page.** `lossy_fields_html` (`backend/synthesis/aop_page.py:508-522`) prints, when `lossy_field_manifest(record)` returns an empty list: *"Every field of this AOP maps onto an AOP-Wiki element; nothing is dropped or derived by this export."*

The manifest returns an empty list for exactly the common case: an AOP read from AOP-Wiki with no user-authored key events and no user-authored relationships. `lossy_field_manifest` (`backend/benchmark/eligibility.py:91-160`) only ever reports four things, all of them about user-authored identity: a derived `aop/@id` for a from-scratch AOP, derived `key-event-id`s for user-defined events, `aops_referencing` not applying, derived relationship ids, and benchmark ineligibility. It says nothing about any field of a wiki-sourced AOP.

What the export in fact drops for a wiki-sourced AOP is set out in §4 below and includes the entire content of every key event, the per-axis biological-plausibility and empirical-support ratings with their rationales, every grounded span, life-stage applicability, §3D-iv, and the source AOP's licence. The sentence is therefore false in the one case where it is shown. For a project whose central discipline is not overstating what it has, this is the single most serious honesty defect in my scope, and it costs one conditional to fix.

A second, smaller consequence: because H-12's deliverable is a lossy-field manifest and the AOP layer shipped something called a lossy-field manifest, a reader of the roadmap may conclude H-12 is partly done. It is not. The two artefacts have the same name and disjoint content.

### 3.4 Essentiality: the shape is right, the evidence handling is not

A-01's restructuring is real and it is faithful. `KeEssentialityEvidence` (`backend/models/aop.py:316-345`) carries `ke_id`, `ke_title`, `study_type`, `what_was_manipulated`, `observed_impact`, `statement_ids`, `has_no_data`, `discordant`, and no rating, confidence, score or level of any kind. `AopEssentiality` (`:348-370`) carries exactly one `ConfidenceLevel`, one `rationale`, one required `uncertainties`. `assess_essentiality` (`backend/assessment/essentiality.py:216-278`) collects per key event and then makes one call over all of it. `rated_aop_topic_keys()` returns a single key. `EssentialityBlock.tsx` renders one pill for the pathway and a per-key-event table with no rating column, and its header comment explains why the column must stay absent. The Annex 1 item-2 cells, the §4B descriptor bullets, footnote 5 and the attribution "§4B, cross-referencing Annex 1" are all present as constants with `ESSENTIALITY_RUBRIC_PROVENANCE` naming the sources and the single declared elision.

Three defects sit under that correct shape.

**AO-04 · P1 · the one §4B call never sees a verbatim quote.** `make_llm_rater` (`backend/assessment/essentiality.py:491-531`) builds its evidence table from `r.study_type`, `r.what_was_manipulated`, `r.observed_impact`, the discordance flag and the statement ids. The prompt (`backend/assessment/aop_prompts.py:162-189`) interpolates that table and nothing else. No quote reaches the rater. The KER path does the opposite: `topic_engine.py:353-358` renders each admissible statement with `quote=s.span.verbatim_quote` into the rating prompt. So the AOP level's only rated judgement is made over the extraction step's own paraphrase, while every KER-level rating is made over the quotes. The extraction was span-verified, so this is defensible; it is also an unstated asymmetry with the engine's own discipline, and it means a mis-paraphrase at extraction cannot be caught at rating.

**AO-05 · P1 · a rejected extraction row is indistinguishable from no evidence.** `LiveEssentialityCollector._verify` (`backend/assessment/essentiality.py:409-456`) returns `None` when the model's quote is not a verbatim substring of the named paragraph (`:437-439`), which is the correct rule. Nothing counts the rejection. `__call__` then writes `KeEssentialityEvidence(..., has_no_data=True)` whenever `found == 0` (`:401-404`). A key event for which the pass extracted six rows and rejected all six is recorded identically to a key event for which the pass found nothing. `has_no_data` is not a neutral flag: it feeds `kes_without_data()`, the §4B uncertainties floor, the rating prompt's "NO ESSENTIALITY EVIDENCE RETRIEVED" line and the page's "unestablished, not unessential" sentence. The KER path has `backend/assessment/failure_ledger.py` for exactly this; the AOP layer references it nowhere (grep over `essentiality.py`, `aop_orchestrator.py`, `aop_synthesis.py`, `aop_page.py` returns nothing).

**AO-06 · P1 · the essentiality retrieval is unbudgeted and unreported.** `LiveEssentialityCollector` defaults to `max_articles=12` and `max_full_text=6` per key event, serially over every key event (`backend/assessment/essentiality.py:331-407`). For a ten-event AOP that is up to 120 searches and 60 full-text fetches before the extraction and rating calls, and before the seven synthesis calls. There is no AOP-level budget, no cap, and no record of what was spent. See also AO-02 for why none of it is attributable afterwards.

### 3.5 Non-adjacent relationships, and a collided decision identifier

The mechanism A-11 asks for is built. `PONDER_NON_ADJACENT_POLICY` has two members and a safe default of `assess_with_caveat` (`backend/agent/aop_orchestrator.py:67-88`); the `skip` branch leaves the link pending with a caveat and does not assess (`:296-304`); `NON_ADJACENT_CAVEAT` is rendered on the page (`backend/synthesis/aop_page.py:466-469`), in the Markdown report (`:771-773`) and in the progress log. The decision is recorded. The substantive question, which is how empirical support should be rated when one or more key events lie between the endpoints, remains the owner's and is correctly flagged PROVISIONAL.

**AO-12 · P2 · `docs/DECISIONS.md` has two D-11 entries and two D-12 entries.** `## D-11, Concordance requires the same experimental arm` at line 309 (dated 2026-10-22) and `## D-11, A non-adjacent relationship is assessed and marked, not rated under a borrowed rubric` at line 364 (dated 2026-12-01); `## D-12, Each axis that needs its own corpus gets its own retrieval pass` at line 329 and `## D-12, Essentiality is one call for the whole AOP ...` at line 396. The AOP round appended D-11, D-12 and D-13 to a log that already ran to D-12. A-11's status line cites "D-11" and now resolves ambiguously. The AOP entries should be renumbered D-13, D-14, D-15, and D-13 ("No rolled-up AOP-level High/Moderate/Low") to D-15.

### 3.6 §4C can count the same statement twice

**AO-11 · P1 · no shared-evidence intersection at AOP level.** A-07's AOP clause ("Any AOP-level synthesis must intersect the per-KER evidence sets, count a shared statement **once**, and report the shared fraction") now has a subject: `AopSynthesisAgent.compose` exists and composes §4C from the child KER records (`backend/agent/aop_synthesis.py:61-105`, `_ker_digest` at `:204-210`). Nothing in that module intersects evidence sets, counts shared statements or reports a shared fraction; grep for `statement_reuse`, `reused_from` or `n_independent` over `aop_synthesis.py` and `aop_page.py` returns nothing. The bank reuses statements across KERs by construction, and `reused_from_evaluation_id` is on each statement, so two relationships of the same AOP can rest on one paper and the §4C narrative will present that as support for both. When the screening filed A-07 the risk was prospective. It is live now.

### 3.7 Interoperability defects in the export

**AO-07 · P1 · the licence is wrong in both directions.** On export, `backend/synthesis/aop_page.py:186` writes `wiki-license` as the literal `"All rights reserved"` on every document. The XSD enumeration is `All rights reserved | BY-SA | Open for adoption` (`schema/aop-wiki.xsd:144-152`). On ingestion, `_parse_aop` reads the source AOP's `wiki-license` and files it under the key `wiki_development_status` in the status dict (`backend/ingestion/aopwiki.py:699-703`), while `saaop_status` is hardcoded to the empty string and `status` has no `saaop-status` element in the schema at all. So a licence value is ingested under the name of a development status, displayed as provenance, and then discarded at export in favour of a hardcoded "All rights reserved". An AOP whose AOP-Wiki record says `BY-SA` leaves Ponder asserting all rights reserved. The model's own docstring describes `status` as "AOP-Wiki's own development-status tags" (`backend/models/aop.py:383-385`), which the parse does not deliver.

**AO-08 · P1 · `point-of-contact` and `authors` are in the snapshot and are not parsed.** A-14 asks the owner to decide where these come from. The snapshot answers it: AOP 263 carries `<point-of-contact>You Song</point-of-contact>` and a populated `<authors>` block, and so do the other AOP records. `point-of-contact`, `authors` and `development-strategy` appear nowhere in `backend/ingestion/aopwiki.py` or `backend/models/aop.py`. The export writes `"Not transferred by this export"` into both required elements (`backend/synthesis/aop_page.py:171-181`), which is honest about Ponder not authoring them and silent about AOP-Wiki having supplied them. A round-tripped document therefore overwrites real curator attribution with a placeholder. A-14 reduces to parsing two elements and carrying them through.

**AO-09 · P1 · the export bundle carries no key events and no relationships.** `build_aop_page_bundle` (`backend/synthesis/aop_page.py:690-703`) emits four things: the HTML page, two CSS assets and a logo, one AOP XML document, and the Markdown report. `build_aop_xml` emits an `<aop>` element whose `molecular-initiating-event`, `key-events/key-event` and `adverse-outcome` children are **attribute-only references** to GUIDs (`:195-210`) and whose `key-event-relationships/relationship` children carry the three mandatory confidence elements and nothing else (`:212-227`). No `<key-event>` entity and no `<key-event-relationship>` entity is written. `backend/synthesis/xml_builder.py::build_ker_xml` produces the latter and is not called from the AOP bundle. A receiving curator therefore gets: the pathway skeleton with GUID references, three confidence values per relationship, the §4 narrative, and Ponder's HTML page. They do not get the key events, the relationship assessments, the per-axis ratings, the rationales or a single span.

**AO-10 · P2 · the `aop_stressors` topic has no real producer.** The registry registers a STRUCTURAL topic `aop_stressors`, "AOP-Wiki page structure: the declared prototypical stressors" (`backend/assessment/aop_topics.py:154-164`). Ingestion resolves each `aop-stressor` to `id`, `name` and `description` only (`backend/ingestion/aopwiki.py:670-679`), and `AopStressor` has exactly those three fields (`backend/models/aop.py:120-124`). The export writes each stressor's required `<evidence>` child as `"Not Specified"` unconditionally (`backend/synthesis/aop_page.py:231-236`), discarding the `evidence-type` payload the source carries. A stressor in Ponder is a name.

**AO-14 · P2 · further schema content not handled.** `development-strategy` (`schema/aop-wiki.xsd:452`), `coaches` (`:433-439`), `external_links/url_link` (`:440-446`) and `overall-assessment/uri` (`:526`) are neither parsed nor exported. `uri`'s exclusion is deliberate and documented in the registry; the other three are not mentioned anywhere. `oecd-status` is filtered against a four-member whitelist at `backend/synthesis/aop_page.py:183-185` and any other value is dropped with no note.

### 3.8 The KER-page export is unchanged

H-10, H-11, H-12 and H-20 are all exactly where the 2026-10-30 screening left them, verified today by direct search over the working tree:

- `life-stage`, `life_stage`, `struct.sex` and `evidence_supporting_taxonomic_applicability` do not occur anywhere in `backend/synthesis/xml_builder.py`. `_build_applicability` is at `:151-202` and emits sex rows from the topic plus taxonomy rows from the structure.
- `backend/models/xsd_types.py` has `XSD_SEX_VALUES:72` and `canonical_sex:95` and no life-stage counterpart.
- `tests/unit/test_xml_roundtrip.py` does not exist. `docs/XSD_MAPPING.md` does not exist. `docs/` contains nine entries and neither is among them.
- `backend/ingestion/aopwiki.py:433` still populates `evidence_supporting_taxonomic_applicability` from the snapshot, and the export still drops it.

The AOP layer did not touch any of this, and the AOP export inherits all of it: because no key-event entity is exported at all (AO-09), the AOP path drops the same three author fields plus every other key-event field as well.

### 3.9 One finding outside the lane, recorded because it was found here

**AO-15 · P1 · the declared Python floor is wrong.** `pyproject.toml` declares `requires-python = ">=3.11"` and `[tool.ruff] target-version = "py311"`. `backend/assessment/prompts.py:1033` uses a backslash inside an f-string expression, which is a `SyntaxError` before Python 3.12 (PEP 701). Every module that imports the assessment package fails to import on 3.11. Verified by running the suite on a 3.11 interpreter, where collection fails with `SyntaxError: f-string expression part cannot include a backslash`, and on 3.12, where it succeeds. The project venv is 3.12, so nobody has hit it; a user installing from the declared metadata on 3.11 will. Handed to the engineering lane.

---

## 4. What a receiving AOP-Wiki curator gets, per export

This answers the brief's question directly. "Gets" means present in the exported document in a form AOP-Wiki could consume; "does not get" means absent, placeholder or prose-only.

### 4.1 The AOP XML (`aop_<id>_v<n>.xml`, from `build_aop_xml`)

| They get | They do not get |
|---|---|
| `title`, `short-name`, `abstract`, `background`, `oecd-project` | `point-of-contact` and `authors`: the placeholder "Not transferred by this export", overwriting curator attribution the snapshot supplied (AO-08) |
| The pathway skeleton: MIE, key-event and AO references by GUID, in order | Any key-event content at all. No `<key-event>` entity: no title, description, biological level, organ or cell term, applicability, or `measurement-methodology` (AO-09) |
| Per relationship: `adjacency` from the AOP's own relationship element, never defaulted; `quantitative-understanding-value`; `evidence` | Any relationship content. No `<key-event-relationship>` entity: no per-axis biological-plausibility or empirical-support rating, no rationale, no §3D-iv, no reference list, no span (AO-09) |
| "Not Specified" on an unassessed relationship, with the page and report listing which, and the sentence that this means not assessed (A-04, correctly built) | A statement of what `evidence` is. It is filled from `tbh.overall_ker_woe` (`backend/agent/aop_orchestrator.py:367-381`), Ponder's own composite indicator, with no definition travelling with it (see §6.4) |
| The six `overall-assessment` prose children, each from a declared topic, in XSD order | Structured applicability at any level. `overall-assessment/applicability` is `xs:string` in the schema, so prose is schema-correct; the structured sex, life-stage and taxonomy rows AOP-Wiki holds per key event are simply not in the document |
| `potential-applications` | `development-strategy`, `coaches`, `external_links`, `overall-assessment/uri` (AO-14) |
| A vendor-specific block pinning the AOP evaluation id, AOP id, version, snapshot and relationship count | A run fingerprint: no corpus digest, prompt bundle sha, model or commit (AO-02) |
| Stressor references by derived GUID | Stressor content: chemical initiators, synonyms, exposure characterisation, and the real `evidence-type` payload, which is exported as "Not Specified" (AO-10) |
| A schema-valid `wiki-license` | The correct licence. Always "All rights reserved", whatever the source says (AO-07) |

### 4.2 The KER XML (`build_ker_xml`, reachable from the KER page and **not** from the AOP bundle)

They get the relationship with its description, the sex rows derived from the applicability topic, the taxonomy rows from the structural snapshot, the references, and a vendor-specific block pinning evaluation id, KER id, version, snapshot and timestamp. They do not get: `<life-stage>` at all (H-10), `evidence-supporting-taxonomic-applicability` even when the author wrote one and Ponder ingested it (H-11, H-20), the ingested `ApplicabilityRecord.sex` rows Ponder did not reassess (H-20), or the per-axis H/M/L ratings, which the XSD has no KER-level slot for and which therefore exist only as `aop/.../relationship/evidence` one level up (H-12's central case). Nothing re-parses the document; it is validated and written.

### 4.3 The page and the Markdown report

Both carry the same content: key events with their level and the level's origin, relationships with adjacency, level crossing, the KER confidence summary and status, the non-adjacency caveats, the unassessed list, the §4 narratives, the essentiality block with its per-key-event evidence table, and the methods note with the rubric provenance. Neither carries the per-axis ratings or rationales, so the Annex 1 content is absent from every surface (A-02). Neither prints a verbatim quote behind an essentiality row: the report's table prints statement ids (`backend/synthesis/aop_page.py:792-798`), and those ids resolve to statements that live only in the record payload (§3.2).

---

## 5. The KE-to-method quantification mapping

This is new design work. §5.1 establishes what exists, with the two claims in A-12 and A-13 verified and one of them corrected. §5.2 to §5.7 are the design.

### 5.1 What exists, measured

**`measurement-methodology` is parsed and consumed by nothing. Confirmed.** `schema/aop-wiki.xsd:302` declares it as `xs:string, minOccurs=0` inside `key-event`. `backend/ingestion/aopwiki.py:432` parses it into `KeyEventStructure.measurement_methodology` (`backend/models/xsd_types.py:157`). A repository-wide search over `backend/`, `frontend/src/` and `tests/` for `measurement_methodology` or `measurement-methodology` returns exactly three hits: the model field, the parse site, and nothing else. No renderer, no prompt, no export, no component, no test.

**The quantity of authored text being discarded, from the 2026-10-01 release.** 605 of 4,149 key-event entities (14.6%) carry a non-empty `measurement-methodology`, median length 1,330 characters, maximum 27,838. That is on the order of 800,000 characters of curator-authored method description, ingested and dropped.

**`associated-tests` is not in the model, and is also empty upstream. A correction to A-12.** `schema/aop-wiki.xsd:307` declares it; `KeyEventStructure` has no such field. A-12(a) asks for it to be added to the model and to `_parse_ke`. I counted it: **zero of the 4,149 key events in the 2026-10-01 release carry any `associated-tests` content.** Adding the field is still right, for forward compatibility and because the element is in the schema a round-trip test will check, but A-12(a) must not be written as though it surfaces anything. The whole of the AOP-Wiki half is `measurement-methodology`.

**`<stressor>` is partly parsed. A correction to A-13.** The item states that "The `<stressor>` entity is not parsed", "`aop-stressors` and `key-event-stressors` are not parsed" and that "for an MIE whose initiators are curated and public, Ponder cannot name one". The first and second are now partly out of date. `backend/ingestion/aopwiki.py:670-679` parses `aop-stressors/aop-stressor`, reads the referenced `<stressor>` element out of the snapshot by GUID, and takes its `name` and `description`; `backend/ingestion/aopwiki_native.py:383-396` does the equivalent on the native path. So Ponder *can* name a prototypical stressor of an AOP today. What is still absent, and what the item's substance survives on: `chemicals/chemical-initiator` with its `chemical-id` and `user-term`, `synonym`, `structural-properties`, `associated-substances`, `exposure-characterization`, the whole of `key-event-stressors` (`schema/aop-wiki.xsd:321-335`, which carries a required `stressor-id` on an `evidence-type` extension), and `molecular-initiating-event/evidence-supporting-chemical-initiation` (`:456`). A stressor in Ponder is a bare name with no chemical identity, which is precisely the failure mode A-13(c) exists to prevent.

**A-10 is also partly answerable from the snapshot, and this changes the item.** A-10 states that "Nothing links a KE to an ontology term" and proposes a GILDA grounding step against HGNC, ChEBI, GO and MeSH with human confirmation of every proposal. AOP-Wiki already carries the link. `schema/aop-wiki.xsd:308-320` gives every key event a `biological-events/biological-event` list whose `object-id`, `process-id` and `action-id` are GUIDs resolving to the snapshot's top-level `biological-object`, `biological-process` and `biological-action` entities (`:224-255`), each of which carries `source-id`, `source` and `name`. Measured on the 2026-10-01 release:

| Quantity | Count |
|---|---|
| Key-event entities | 4,149 |
| Key events with at least one `biological-event` annotation | 890 (21.5%) |
| `biological-event` annotations in total | 1,121 |
| `biological-object` entities | 497 |
| `biological-process` entities | 561 |
| `biological-action` entities | 11 |

The source vocabularies, by entity count: GO 434 (386 processes, 48 objects), PR 176, CHEBI 87, MP 88, UBERON 58, CL 54, MESH 72, HP 34, FMA 22, VT 13, NBO 8, MI 4, PCO 2, TAIR 1, and WIKI for the 11 actions. The `source-id` values are already in CURIE form (`PR:000031316`, `GO:0005739`). A repository-wide search over `backend/` for `biological-object`, `biological-event` or `biological_event` returns nothing: none of it is parsed.

So A-10's first cut is an ingestion, not a grounding service: read the curated CURIEs for the 21.5% of key events that have them, label them `aopwiki`, and require no human confirmation because no inference was made. The grounding step the item describes, with its proposal-not-fact discipline, is then correctly reserved for the 78.5% the wiki has not annotated. That restructuring also removes A-10's dependency from the critical path of the method catalogue below, because the 605 key events with method text and the 890 with ontology terms overlap.

### 5.2 Why the mapping is needed, stated once

Ponder assesses whether a key event changes and, in the quantitative-understanding axis, how well the change in one event predicts the change in the next. Neither question can be answered without knowing what quantity is being measured, in what matrix, by what assay, with what dynamic range. The Handbook asks the same thing from the other direction: the §2 key-event page carries *How it is Measured or Detected*, and §4E asks what can and cannot be predicted quantitatively along the pathway. Ponder today derives a §4E narrative (`aop_quantitative_considerations`, `backend/assessment/aop_topics.py:135-146`) from the KERs' quantitative-understanding results, with no knowledge of any measurement method anywhere in the system.

### 5.3 The data model

Two tables and one join, keyed on the **key event** and not on the relationship, so a method found while assessing one KER is available to every other KER and AOP that uses the same event.

```sql
-- One assay as a thing in the world, independent of any key event.
CREATE TABLE quantification_method (
    id                  VARCHAR PRIMARY KEY,
    method_name         VARCHAR NOT NULL,    -- "TUNEL assay", "OECD TG 236 FET"
    assay_class         VARCHAR NOT NULL,    -- in vitro | in vivo | ex vivo | in silico | clinical
    endpoint_measured   VARCHAR NOT NULL,    -- the quantity, not the event
    matrix              VARCHAR,             -- plasma, whole embryo, hepatocyte lysate, ...
    biological_level    VARCHAR,             -- the BiologicalOrganizationLevel enum, reused
    species             VARCHAR,             -- NCBI taxon id where known, name otherwise
    output_type         VARCHAR NOT NULL,    -- continuous | count | ordinal | binary | categorical
    output_unit         VARCHAR,             -- the unit as the source states it
    detection_limit     VARCHAR,             -- verbatim as reported; never normalised
    dynamic_range       VARCHAR,             -- verbatim as reported
    throughput          VARCHAR,             -- single | medium | high
    evidence_class      VARCHAR NOT NULL,    -- see below; 'unknown' is a real member
    guideline_ref       VARCHAR,             -- "OECD TG 236", "ISO 10993-5", or NULL
    provenance          VARCHAR NOT NULL,    -- aopwiki | llm | user
    source_statement_id VARCHAR,             -- the span, for provenance='llm'
    snapshot_version    VARCHAR,             -- for provenance='aopwiki'
    created_by          VARCHAR,             -- for provenance='user'
    created_at          TIMESTAMPTZ NOT NULL
);

-- The claim that this method quantifies this key event. The claim is the unit
-- of provenance, not the method: the same assay may be a direct readout of one
-- event and a proxy for another.
CREATE TABLE ke_quantification (
    id                  VARCHAR PRIMARY KEY,
    ke_id               VARCHAR NOT NULL,    -- AOP-Wiki KE id, or a local custom id
    ke_curie            VARCHAR,             -- from biological-events, where present
    method_id           VARCHAR NOT NULL REFERENCES quantification_method(id),
    directness          VARCHAR NOT NULL,    -- direct | proxy | indirect
    directness_basis    VARCHAR NOT NULL,    -- why; required, never empty
    provenance          VARCHAR NOT NULL,    -- aopwiki | llm | user
    source_statement_id VARCHAR,
    snapshot_version    VARCHAR,
    created_by          VARCHAR,
    validation_status   VARCHAR NOT NULL DEFAULT 'unvalidated',
    first_seen_evaluation_id VARCHAR,
    created_at          TIMESTAMPTZ NOT NULL,
    UNIQUE (ke_id, method_id, directness)
);
```

Four constraints are load-bearing and must live in code, not in convention.

**No rating, anywhere.** No column named rating, confidence, score, rank, quality or level beyond the descriptive `biological_level`. The Handbook element is descriptive and the catalogue describes. A-12 states this; the test it needs is the one A-01 already has, walking `model_fields` and failing on any `ConfidenceLevel`-compatible annotation or any field whose name contains rating, confidence, woe, score or level. Reuse it verbatim with `biological_level` on a declared allow-list.

**`evidence_class` separates a guideline from a single paper, and `unknown` is never promoted.** Members: `oecd_test_guideline`, `other_validated` (ISO, OECD GD, ECVAM-validated), `peer_reviewed_established` (used across multiple independent groups), `single_study`, `unknown`. The promotion rule is one-directional and tested: no code path may move a row out of `unknown`. Collapsing a Test Guideline and a one-paper method is the failure mode that would make the catalogue actively misleading.

**The UI must not sort in a way that implies ranking.** Default order is `evidence_class` as a declared grouping with its definition printed, then alphabetical within the group. No "best method" and no implicit ordering by span count.

**`directness_basis` is required.** A method recorded as a proxy without a stated reason is a method nobody can check.

### 5.4 Where the curation comes from, and the honest accounting

Four sources, in descending order of what they cost and ascending order of what they cover.

**(a) AOP-Wiki `measurement-methodology`.** 605 key events, median 1,330 characters of authored prose. This is a lookup. It costs nothing beyond the parse that already happens and it is the only source whose content is already attributable. It is, however, **prose, not records**: the authored text describes methods in paragraphs and does not decompose into the fields above. Two options follow and they differ in kind. Surface it verbatim, attributed to AOP-Wiki with the snapshot version, as a block on the key-event panel; or extract records from it with a model. The first is honest and immediately useful and is the minimum first cut. The second produces a Ponder finding from AOP-Wiki text and must be labelled `llm`, not `aopwiki`, with the source paragraph quoted beside each field, or the provenance invariant is broken.

**(b) OECD Test Guidelines and validated assay catalogues.** This is where `evidence_class = oecd_test_guideline` comes from and it is the single most valuable column in the schema, because it is the one a regulatory reader will look at first. There is no machine-readable OECD Test Guideline register that maps a guideline to a measured endpoint. Mapping TG 236 to "embryo lethality in *Danio rerio*" is a human act. This is curation labour and no model substitutes for it. The realistic scope is a hand-curated seed list of the guidelines relevant to the AOPs the project actually works on, committed as a fixture with a stated compilation date and compiler, perhaps 40 to 80 rows, and extended on demand.

**(c) A literature finder.** A-12(b) specifies this correctly: a `ke_methods` pass that searches for papers reporting the event's measurement and extracts one record per method through `evidence_anchors.py` and `citation_guard.py`, with no second grounding path. Every field above that can be read off a methods section is extractable this way. `evidence_class` is the field it cannot determine: a paper reporting an assay says nothing about whether the assay is validated, and a model asked to judge will guess. Every finder-produced row is therefore `single_study` or `unknown` on arrival, and only (b) or (d) moves it.

**(d) User curation.** A toxicologist reading a key-event panel and adding the assay they use. Cheap per row, and the only source that can mark a method as established in a field. Requires authentication to be attributable, which points at D-06.

**What no model can substitute for.** 3,544 of 4,149 key events (85.4%) have no AOP-Wiki method text at all. For those, every record must come from (c) or (d), and (c) cannot assign an evidence class. So the catalogue's most important distinction, the one between a Test Guideline and a single paper, is human work for every row that is not already a guideline. Stating a target coverage figure for the full catalogue would be a guess and this report does not make one. The defensible claim is narrower: the first cut can cover the 14.6% of key events AOP-Wiki already describes, at no inference cost, and anything beyond that is proportional to curator hours.

### 5.5 The ingestion path

One change to `_parse_ke`, one new parse, one resolver, no new grounding path.

1. Add `associated_tests: str | None` to `KeyEventStructure` and parse `schema/aop-wiki.xsd:307`, documenting in the field that the 2026-10-01 release carries none.
2. Parse `biological-events/biological-event` on the key event and the three top-level entity lists, giving `KeyEventStructure.curies: list[BiologicalTermRef]` with `source`, `source_id` and `name`. `BiologicalTermRef` already exists and already carries exactly those fields (`backend/models/xsd_types.py`), so this reuses the organ-term and cell-term machinery.
3. On AOP assembly, for each key event with a non-empty `measurement_methodology`, write one `ke_quantification` row with `provenance='aopwiki'`, `method_id` pointing at a `quantification_method` row whose `method_name` is the key-event title prefixed "as described in AOP-Wiki", `evidence_class='unknown'`, and the authored text held verbatim. This is deliberately a degenerate record: it is a pointer to prose, it is labelled as such, and it is not pretended to be a decomposed method.
4. Enter the two tables as migrations 6 and 7 through `MIGRATION_MODULES`, following `backend/store/aop_db.py:76-95`, with no existing migration edited.

### 5.6 How it feeds the assessment

Two places, and in both the method record is **context, never evidence**. This matters and is the same rule `AopStructure.overall_assessment` already follows (`backend/models/aop.py:597-604`).

**Quantitative understanding (§3G-ii at KER level, §4E at AOP level).** The quantitative-understanding axis asks how well a change in the upstream event predicts a change in the downstream one. Knowing that the upstream event is measured as a continuous plasma concentration and the downstream as an ordinal histopathology score bounds what any quantitative relationship between them can be. The method records for both endpoints are therefore supplied to the QU prompt as a context block, labelled as AOP-Wiki or Ponder-proposed content and explicitly excluded from the evidence base, and the resulting narrative may cite them as a constraint on the inference and may not count them as support for it. The §4E synthesis receives the same block for the whole pathway.

**Empirical support (§3G-ii).** A-06 draws the boundary and it must hold: a key-event measurement method is §2 content and must not justify a KER confidence call. The method records therefore do not enter the empirical-support prompt at all. The one legitimate use is negative and belongs in the uncertainties narrative: where two studies measured the same event by methods with different detection limits, a reported absence of change in one of them is weak evidence of absence. That is a sentence the uncertainties floor can state from the data, as §4B's floor already does (`backend/assessment/essentiality.py:280-312`), and it requires no rating.

### 5.7 Surfacing and export

**Interface.** A "How this event is measured" block on the key-event panel, grouped by `evidence_class` with the grouping defined in place, each row showing method, endpoint, matrix, species, output type and directness with its basis, and a provenance chip reading AOP-Wiki (snapshot `<version>`), Ponder-proposed (with the span, openable), or added by `<user>` on `<date>`. A key event with no record renders "Not stated in AOP-Wiki, and no method has been recorded here", never an empty block: A-12(a)'s acceptance clause is right to require that.

**Export.** Into `key-event/measurement-methodology` only once a key-event entity is actually exported, which today it is not (AO-09). The element is one `xs:string`, so a catalogue of records must be serialised into prose, and that serialisation must mark every Ponder-proposed entry as Ponder's own, per L-07. Any ingested author text is carried through unchanged and first: the H-20 defect must not be repeated one element over. `associated-tests` round-trips whatever was ingested, which in this release is nothing.

**Provenance labelling.** `aopwiki` for anything read from the snapshot, with the snapshot version. `llm` for anything a model produced, with a `source_statement_id` that resolves to a verbatim span, and a row whose span fails `citation_guard` is rejected and recorded in the failure ledger, which is the discipline AO-05 shows the essentiality pass currently lacks. `user` for anything a person entered, with their identity. A query cannot return a row without its provenance: the column is `NOT NULL` and the API payload carries it.

### 5.8 Minimum first cut and full version

| | Minimum first cut (S) | Full version (L) |
|---|---|---|
| Sources | AOP-Wiki `measurement-methodology` only, verbatim | All four of §5.4 |
| Tables | None; render from `KeyEventStructure` | Both tables of §5.3, migrations 6-7 |
| Decomposition | None; authored prose shown as authored prose | Field-level records |
| Evidence class | Not shown; nothing is classified | Five members, one-directional promotion |
| Feeds assessment | No | QU and §4E context block |
| Export | Carried through on round-trip | Serialised with provenance marks |
| Covers | 605 of 4,149 key events | Proportional to curation hours |

The first cut is the whole of A-12(a) minus the `associated_tests` surfacing that has nothing to surface, and it should ship on its own, before the catalogue, before the finder, and before A-06. It is the one change in this section that creates no new inference and no new provenance risk, and it stops the project discarding 800,000 characters of curated content.

---

## 6. The four specific questions

### 6.1 Does essentiality run as one AOP-level call with one rationale, and is the Annex 1 rubric applied verbatim?

**One call, yes.** `assess_essentiality` collects per key event and calls the rater exactly once, over all rows (`backend/assessment/essentiality.py:259-262`). `AopEssentiality` has one `confidence`, one `rationale`, one `uncertainties`. `KeEssentialityEvidence` has no rating field and a structural test asserts it. The registry has one rated topic. The page and the report show one pill. This is correctly built and it is the clearest piece of Handbook fidelity in the AOP layer.

**Verbatim, with two qualifications.** The §4B descriptor bullets, the Annex 1 item-2 cells, the defining question, the single AOP rationale row and footnote 5 are present as constants and are interpolated into the rating prompt through `essentiality_rubric_block()` without paraphrase. `ESSENTIALITY_RUBRIC_PROVENANCE` names the sources, the date checked and the one elision, and it is printed in the methods section of both the report and the page, which is the right discipline. The qualifications: the sources checked were AOP-Wiki's served Handbook and ENV/JM/MONO(2016)12 and not a committed PDF, so the verbatim claim rests on an uncommitted source (H-23, still open, and a real blocker on the manuscript claim); and the Moderate bullet carries a declared `[…]`.

The rubric is applied verbatim **to a paraphrase of the evidence**, which is AO-04: the rater sees the rubric and the flattened extraction fields, and no verbatim quote.

### 6.2 Do key events have a stable external identifier, and what breaks without one?

No. A key event is carried by `AopKeyEvent.id`, which computes as `structure.aop_wiki_id or structure.id` (`backend/models/aop.py:206-209`), so it is the AOP-Wiki numeric id where one exists and a GUID otherwise, and `aopwiki_ke_id` returns `None` for a user-authored event (`:231-241`). There is no ontology term on the model.

What breaks, concretely:

- **The statement bank cannot recognise a shared event.** Reuse matching falls back on sentence-embedding similarity of free text at a 0.45 threshold, so two KERs describing the same biology are matched by prose resemblance. This is also why AO-11 and A-07 are hard: counting a shared statement once presupposes recognising a shared event.
- **The method catalogue of §5 has no durable key.** Keyed on `ke_id`, a catalogue is correct within AOP-Wiki's numbering and silently splits whenever the same biology appears under two key-event numbers, which AOP-Wiki does contain.
- **A-13(c) cannot carry chemical identity.** A stressor reconciled by name is not reconciled.
- **AOP networks (A-08) cannot be assembled.** Shared-KE assembly is identity matching by definition.
- **The export creates events on import.** For a user-defined key event the AOP XML derives a UUID5 `key-event-id` (`backend/synthesis/aop_page.py:84-88`, `:195-210`), and `lossy_field_manifest` correctly warns that re-importing would create new events. For a wiki-sourced event the real GUID is used, so that case is sound.

And, per §5.1, the first cut is cheaper than A-10 assumes: 890 key events already carry curated CURIEs in GO, PR, CHEBI, UBERON, CL, MeSH, HP, MP and FMA that Ponder does not read.

### 6.3 How are non-adjacent KERs handled today, and what should happen?

Today: assessed by the same engine as an adjacent relationship, with `NON_ADJACENT_CAVEAT` attached to the link and rendered on every surface, under a default that `PONDER_NON_ADJACENT_POLICY=skip` can change to leaving the relationship pending (`backend/agent/aop_orchestrator.py:67-88`, `:296-304`). The caveat states plainly that the ratings were produced by a rubric written for adjacent steps. The decision is logged as provisional.

What should happen, as my recommendation. The caveat is the right interim and the right default, and the policy question should be settled narrowly and not in general. Three things are true at once: Annex 1's empirical-support defining question is about dose, incidence and temporal concordance between the two events the relationship names, and that question is answerable for a non-adjacent relationship; essentiality is assessed once for the pathway and so is unaffected by any one relationship's adjacency; and biological plausibility for a non-adjacent relationship is the plausibility of a *composite* of the intervening steps, which is a different proposition from the plausibility of a single step and is the only axis where the rubric genuinely strains.

So the policy I would record is per axis, not per relationship: assess empirical support and quantitative understanding for a non-adjacent relationship under the unmodified rubric, because the defining questions transfer; and for biological plausibility require the narrative to name the intervening key events the AOP declares between the endpoints and to state whether the mechanistic account runs through them or around them, with the confidence call bounded above by Moderate where the account does not name them. That is a falsifiable rule, it does not invent a fourth descriptor, and it uses structure the AOP record already holds (`upstream_ke_id`, `downstream_ke_id`, `order_index`, `level_span`). It is also a change to the KER rubric application and therefore needs the Handbook lane's agreement before it is adopted. Until then, `assess_with_caveat` with the caveat visible everywhere is defensible and should not be replaced by refusal, which would make every AOP containing one non-adjacent relationship unassessable.

### 6.4 Is there a defensible way to roll per-KER confidence up to an AOP-level statement, or should the rated roll-up be dropped as A-03 proposes?

**Drop the rated roll-up. A-03 is right and the implementation is right.** My reasoning, and then the one place where the project has quietly kept a roll-up anyway.

Three arguments against a rated AOP-level aggregate, in increasing order of force.

*It has no definition.* There is no Handbook rule for combining a High biological plausibility, a Low empirical support and a Moderate quantitative understanding across four relationships into one level. Any rule is invented, and an invented rule produces a number readers will attribute to the OECD.

*The Handbook says the opposite in two places.* §4's stated purpose is not to reproduce or reiterate the component assessments, and the only confidence call §4 defines is §4B's, which is scoped to the whole AOP and not aggregated from parts. Annex 1 is a template with three tables and exactly one aggregate cell, which is essentiality's.

*An aggregate is not merely uninformative, it is misleading in a specific way.* A pathway's usability is governed by its weakest step, not by the mean of its steps. An AOP of five well-supported relationships and one unsupported one supports no quantitative prediction end to end, and any averaging rule returns a reassuring middle value. A narrative that says which part of the pathway the evidence is strongest for and where it is thinnest, which is what §4C asks for and what `build_aop_weight_of_evidence_prompt` asks for (`backend/assessment/aop_prompts.py:194-210`), carries the information the aggregate destroys.

The implementation enforces this at runtime and not only by declaration: `AopSynthesisAgent._as_topic_result` discards any rating returned for an unrated topic, logs it and records it in `extra['discarded_rating']` (`backend/agent/aop_synthesis.py:130-203`). That is the right mechanism, because the failure mode is a model volunteering a level, not an engineer adding a field.

**The one place a roll-up survives, and the two defensible readings of it.** `aop/key-event-relationships/relationship/evidence` is mandatory in the XSD and Ponder fills it from `tbh.overall_ker_woe` (`backend/agent/aop_orchestrator.py:367-381`, exported at `backend/synthesis/aop_page.py:226`), which is Ponder's own composite indicator over the three KER axes, and which the project elsewhere treats as non-Handbook: the AOP-level KER heatmap deliberately excludes it.

*Reading one.* AOP-Wiki's AOP page carries an Evidence column per relationship and the schema makes it mandatory. Filling it is interoperability, not a Handbook claim, and omitting it would be schema-invalid. The honest alternatives are the value or "Not Specified", and emitting "Not Specified" for an assessed relationship would be a worse lie than emitting the composite.

*Reading two.* A curator importing the document reads `evidence` as a weight-of-evidence call on the relationship and has no way to know it is Ponder's own composite. The field is a confidence slot and Ponder is putting a number in it that the project's own figures exclude as non-Handbook.

*Reconciliation, and what I recommend.* Keep emitting it: the element is mandatory and the value is the best available. Make the definition travel with it in three places, none of which costs more than a sentence. In the vendor-specific block, a child naming the indicator, its three inputs and the statement that it is Ponder's composite and not a Handbook confidence level. On the page and in the report, the column is already headed "KER confidence summary" and should carry that definition as a footnote under the relationship table. And in the §4C prose, the existing `NO_ROLLUP_RULE` should be extended to forbid citing the composite as a confidence call, since the digest the synthesis agent reads includes it. That keeps the export valid, keeps the Handbook claim clean, and leaves no number in the document whose definition is not in the document.

---

## 7. Status calls on the existing items

Status after a module-by-module check against the working tree of 2026-12-02. "Done" here means the change is implemented *and* its acceptance clause can be executed; where the code is right and the acceptance test cannot run, the call is partial and AO-01 is the reason.

| Item | Roadmap says | My call | Basis |
|---|---|---|---|
| A-01 | ✅ done | 🟡 **partial** | The design is built exactly as corrected and the model, registry, page and UI all carry it. But `test_the_essentiality_table_has_no_confidence_column` and `test_assess_essentiality_makes_one_call_over_every_key_event` both error at setup (AO-01), so the structural acceptance test has never executed on this tree, and the verbatim claim rests on an uncommitted source (H-23). AO-04 and AO-05 are defects under the correct shape. |
| A-02 | 🔲 open | 🔲 **open** | Confirmed. No `backend/synthesis/annex1_table.py`; no `annex1` string in `backend/`, `frontend/src/` or `tests/`; no Annex 1 fixture. The per-axis ratings the tables need are on the link (`link.ratings`) but reach no surface: the page and the report print only `ker_confidence_summary`. |
| A-03 | ✅ done | ✅ **done** | `aop_topics.py` registers nine topics, every one naming a §4 subsection or flagged `non_handbook`; `rated_aop_topic_keys()` returns one key; `aop_weight_of_evidence` is SYNTHESIS and unrated and the runtime discards a volunteered rating. Its tests are in the fixture-free set and pass. The one qualification is §6.4's `relationship/evidence`. |
| A-04 | ✅ done | 🟡 **partial** | All three mandatory children are emitted, adjacency is never defaulted, `_rating_for_export` returns "Not Specified" for an unassessed relationship, and the page and report list which. But `test_each_relationship_exports_its_own_adjacency` and `test_an_unassessed_relationship_exports_not_specified_and_is_listed` both error on the missing fixture, so neither validation has run. |
| A-05 | 🟡 partial | 🟡 **partial, and further from done than the status implies** | The layer exists and the code path is complete. The acceptance clause requires one real AOP, the unmodified KER engine, the §4A-4F fields, schema-valid XML and the three Annex 1 tables. Of those: Annex 1 is not started (A-02), no real AOP has been assessed reproducibly (A-15, AO-02), and the offline substitute cannot run (AO-01). |
| A-06 | 🔲 open | 🔲 **open** | Unchanged. `KE_APPLICABILITY_DESCRIPTORS` remains parked and unreferenced; no boundary test. The cheap half is still worth landing now and §5 raises its value, because the method records are §2 content whose exclusion from KER evidence is exactly this boundary. |
| A-07 | 🔲 open | 🔲 **open, and now live** | No `statement_reuse` table, no fan-out query, and no intersection anywhere in `aop_synthesis.py`. The AOP clause was prospective in October; the synthesis agent now exists, so §4C can present a shared statement as independent support twice (AO-11). |
| A-08 | 🔲 open | 🔲 **open** | Not started, correctly last. Still has no acceptance criterion. Note that its shared-KE assembly is blocked on A-10 in substance and not only in sequence. |
| A-09 | ✅ done | 🟡 **partial** | `Adjacency` has two members and no default, adjacency is carried per `(aop_id, ker_id)` on the link and persisted as `NOT NULL`, both ingestion paths read it per relationship, and `AdjacencyMissing` names both ids. The item's stated acceptance is "over the committed fixtures `two_ker_aop.xml` and `missing_adjacency_aop.xml`", and neither file exists: `test_a_missing_adjacency_raises_a_named_error` is the one genuine test failure in the suite. |
| A-10 | 🔲 open | 🔲 **open, and mis-scoped** | No identifier field on the key-event model. The item's premise that nothing links a KE to an ontology term is true of Ponder and false of AOP-Wiki: 890 key events carry 1,121 curated annotations resolving to 1,069 ontology entities, unparsed (§5.1). The ingestion half should be split out and should precede the grounding service. |
| A-11 | 🟡 partial | 🟡 **partial** | Accurate as stated. The mechanism, the default and the caveat rendering are all built and the caveat does reach every surface named. The decision remains the owner's; §6.3 offers a per-axis policy. The recorded decision has a collided identifier (AO-12). |
| A-12 | 🔲 open | 🔲 **open, with two premises corrected** | `measurement_methodology` is parsed and consumed by nothing: confirmed, three hits repository-wide, 605 key events and ~800,000 characters discarded. `associated-tests` is absent from the model: confirmed, and it is also empty in all 4,149 key events of this release, so (a) surfaces nothing through it. Designed in §5. |
| A-13 | 🔲 open | 🔲 **open, with one premise corrected** | `aop-stressors` *is* now parsed on both paths and resolves name and description from the `<stressor>` entity, so Ponder can name a prototypical stressor. Chemical initiators, `key-event-stressors`, `evidence-supporting-chemical-initiation`, synonyms and exposure characterisation remain unparsed, and the exported `aop-stressor/evidence` is always "Not Specified" (AO-10). |
| A-14 | 🔲 open | 🔲 **open, and answerable now** | The export emits the placeholder in both required elements. The decision the item asks for is settled by the data: the snapshot supplies both (AOP 263 carries `<point-of-contact>You Song</point-of-contact>` and a populated `<authors>`), and neither is parsed. AO-08. |
| A-15 | 🔲 open | 🔲 **open, and its acceptance clause is unsatisfiable** | No live run has been recorded. Separately, the clause requires that "the run's fingerprint is recorded" and `aop_evaluations` has no column in which to record one (AO-02). A-15 cannot be closed before AO-02 lands. §8.1 gives a candidate AOP. |
| H-10 | 🔲 open | 🔲 **open** | No `life-stage` anywhere in `xml_builder.py`; no `XSD_LIFE_STAGE_VALUES` or `canonical_life_stage` in `xsd_types.py`; no life-stage test. Unchanged. |
| H-11 | 🔲 open | 🔲 **open** | `build_ker_xml` goes applicability → references with nothing between (`xml_builder.py:88-94`); the element string does not occur in the file; the field is still ingested at `aopwiki.py:433`. Unchanged. |
| H-12 | 🔲 open | 🔲 **open** | No `tests/unit/test_xml_roundtrip.py`, no `docs/XSD_MAPPING.md`, no `ROUNDTRIP_FIELDS`. The AOP layer added a function called `lossy_field_manifest` which covers only user-authored identity and none of H-12's five named fields, so the name collision must not be read as progress (§3.3). |
| H-17 | ✅ (via A-09) | ✅ **done** | The native path now reads adjacency from the AOP feed's `relationships` list per relationship (`aopwiki_native.py:aop_from_native_json`) and no longer off the AOP object. Verified by reading; the fixture-backed test cannot run (AO-01). |
| H-20 | 🔲 open | 🔲 **open** | `_build_applicability` reads the sex topic rows and `struct.taxonomy` only; `struct.sex`, `struct.life_stage` and `evidence_supporting_taxonomic_applicability` are never read on export. Unchanged. The AOP path is worse: no key-event entity is exported at all. |
| H-23 | 🔲 open | 🔲 **open, and blocking** | The Handbook PDF is not in the repository. A-01's verbatim claim cannot be asserted against a committed source until this lands, and the manuscript leans on it. |

---

## 8. Corrections to the record

Eleven. Each is a place where a roadmap or repository statement and the working tree disagree.

1. **A-05, A-09: "committed fixture" / "the committed fixtures".** `tests/fixtures/aop/` is empty. `two_ker_aop.xml` and `missing_adjacency_aop.xml` do not exist. 53 errors and 1 failure follow. (`tests/fixtures/aop/`, references at `tests/unit/test_aop_layer.py:79,351`, `test_aop_authoring.py:51`, `test_aop_cancellation.py:33`.)
2. **A-05 second pass: "Backend 917 passed / 1 skipped / 0 failed".** Measured on this tree from the repository root: 865 passed, 2 failed, 53 errors. The gap is entirely item 1.
3. **A-05: "34 tests in `tests/unit/test_aop_layer.py`".** The count is right and 22 of the 34 cannot run.
4. **A-12: "`associated-tests`, the schema's second methods field, is not in the model at all".** True, and incomplete: zero of the 4,149 key events in the 2026-10-01 release carry any `associated-tests` content, so adding the field surfaces nothing in this release.
5. **A-13: "The `<stressor>` entity is not parsed, `aop-stressors` and `key-event-stressors` are not parsed".** `aop-stressors` is parsed on both paths and resolves `name` and `description` from the `<stressor>` element (`backend/ingestion/aopwiki.py:670-679`, `aopwiki_native.py:383-396`). `key-event-stressors` and the stressor's chemical identity remain unparsed.
6. **A-13: "for an MIE whose initiators are curated and public, Ponder cannot name one".** Ponder can name one. It cannot identify one: there is no chemical id on `AopStressor`.
7. **A-10: "Nothing links a KE to an ontology term".** AOP-Wiki links 890 key events to 1,069 ontology entities through 1,121 `biological-event` annotations (`schema/aop-wiki.xsd:224-255,308-320`); Ponder parses none of it. The statement is true of Ponder and false of the source.
8. **A-11 status: "Recorded in `docs/DECISIONS.md` as **D-11**".** `docs/DECISIONS.md` already had a D-11 at line 309 dated 2026-10-22. There are now two D-11 entries and two D-12 entries (lines 309 and 364; 329 and 396).
9. **`backend/models/aop.py:383-385`: `status` described as "AOP-Wiki's own development-status tags".** The parse puts the AOP's `wiki-license` value into the `wiki_development_status` key and hardcodes `saaop_status` to empty; the schema's `status` type has no `saaop-status` element (`schema/aop-wiki.xsd:142-164`, `backend/ingestion/aopwiki.py:699-703`).
10. **A-14: the placeholder is presented as the only honest option.** The snapshot supplies both `point-of-contact` and `authors` per AOP; neither is parsed. The placeholder overwrites real attribution on round-trip.
11. **`pyproject.toml`: `requires-python = ">=3.11"`.** False: `backend/assessment/prompts.py:1033` is a `SyntaxError` before 3.12.

---

## 9. What the roadmap does not cover

Seven gaps in this lane's scope, in descending order of consequence.

1. **An AOP evaluation's reproducibility.** The roadmap's reproducibility items (R-05, R-07, R-10, R-32, D-02, D-05) are all KER-level. No item requires an AOP record to carry a run fingerprint, and `aop_evaluations` has no column for one, so A-15's own acceptance clause has nowhere to land. This is the largest hole.
2. **The essentiality corpus.** No item places the §4B retrieval under the manifest, the content-addressed cache or replay. R-07 built the mechanism and the essentiality pass does not call it.
3. **The essentiality statements' visibility.** No item notices that the AOP's grounded spans live only in the record payload, so the statement bank, PonderDB, `verify_corpus.py` and the evidence-binding metrics all see none of them.
4. **Export completeness as distinct from schema validity.** Every export item asks whether the document validates. None asks whether a curator could reconstruct the assessment from it, and the AOP bundle (page, one AOP XML, Markdown) demonstrably could not.
5. **The licence on exported content.** No item anywhere addresses `wiki-license`. The export asserts "All rights reserved" over content ingested from AOP-Wiki. The legal lane should be told; it is an export defect and so it is reported here.
6. **A cost or latency budget at AOP level.** No item bounds what an AOP derivation may spend. The essentiality pass scales linearly in key events with no cap.
7. **Ontology annotation as an ingestion.** A-10 frames stable identifiers as a grounding service to be built. The roadmap has no item for reading the identifiers AOP-Wiki already publishes.

---

## 10. New items

New-issue identifiers carry the lane tag `AO` and are to be renumbered centrally.

- **[AO-01] The AOP fixtures the whole AOP suite reads are absent from the tree** · P0 · S · 🔲 open
  *Problem:* `tests/fixtures/aop/` is an empty directory. `two_ker_aop.xml` is read by `tests/unit/test_aop_layer.py:79`, `test_aop_authoring.py:51` and `test_aop_cancellation.py:33`; `missing_adjacency_aop.xml` by `test_aop_layer.py:351`. Nothing in the repository generates either. Measured on the working tree of 2026-12-02: 53 errors and 1 failure, which is every behavioural assertion the AOP layer has, including the end-to-end run that substantiates A-05, the structural essentiality test that substantiates A-01, the adjacency export tests that substantiate A-04 and A-09, and the invariant that a KER inside an AOP stays an ordinary evaluation.
  *Change:* Commit both fixtures. `two_ker_aop.xml` must carry an `<aop>` with one adjacent and one non-adjacent relationship, both key events with an AOP-Wiki id, a `biological-organization-level` on each, and the `aop-reference` entries that give the AOP its number; `missing_adjacency_aop.xml` must carry a relationship with no `adjacency` child. Add a test that fails with a named error when a fixture path does not exist, so an absent fixture reports itself instead of erroring at setup across twenty tests.
  *Accept:* `pytest tests/unit/test_aop_layer.py tests/unit/test_aop_authoring.py tests/unit/test_aop_cancellation.py` collects and runs 75 tests with 0 errors; `git ls-files tests/fixtures/aop` lists both files; a test asserts each fixture path exists and names the file when it does not.
  *Blocks:* A-01, A-04, A-05, A-09, A-11, H-17 acceptance

- **[AO-02] An AOP evaluation carries no run fingerprint** · P0 · M · 🔲 open
  *Problem:* `aop_evaluations` is `id, aop_id, version, snapshot_ver, payload, created_at` (`backend/store/aop_db.py:40-48`) and `AopEvaluationRecord` (`backend/models/aop.py:372-420`) carries no corpus digest, prompt bundle sha, model identifier or code version. A-15 requires that "the run's fingerprint is recorded" and there is nowhere to record it. Separately, the essentiality pass fetches full text with no pinned revision (`backend/assessment/essentiality.py:385`), so the §4B corpus is outside the replay guarantee R-07 built, and the essentiality statements live only in the record payload, so no span-verification tool sees them.
  *Change:* Add to `AopEvaluationRecord` the same fingerprint block a KER record carries: `prompt_bundle_sha`, model id, code version, and a per-key-event essentiality corpus manifest holding `(ke_id, pmcid, jats_sha256)`. Add the columns to `aop_evaluations` as a numbered migration. Pass `pinned_sha` through `LiveEssentialityCollector` so a replay resolves the same revisions. Write the essentiality statements to `grounded_statements` keyed to the AOP evaluation id, so the bank, PonderDB and `verify_corpus.py` see them.
  *Accept:* `tests/unit/test_aop_fingerprint.py`, a derived AOP record carries a non-empty `prompt_bundle_sha`, model id and code version; its essentiality manifest names one `(ke_id, pmcid, jats_sha256)` triple per retrieved paper; a replay with `PONDER_REPLAY` and a manifest naming a revision absent from the cache raises `ReplayCacheMiss` instead of serving the current revision; `verify_corpus.py` resolves every essentiality digest.
  *Deps:* R-07, D-01 · *Blocks:* A-15

- **[AO-03] The AOP page asserts a lossless export when the manifest is empty** · P0 · S · 🔲 open
  *Problem:* `lossy_fields_html` prints "Every field of this AOP maps onto an AOP-Wiki element; nothing is dropped or derived by this export" when `lossy_field_manifest(record)` returns an empty list (`backend/synthesis/aop_page.py:508-515`). The manifest only ever reports user-authored identity (`backend/benchmark/eligibility.py:91-160`), so it is empty for every wiki-sourced AOP with no authored elements, which is the common case. The export in fact drops every key-event entity, every relationship entity, the per-axis ratings and rationales, every grounded span, life stage, §3D-iv, and the source licence.
  *Change:* Delete the sentence. Replace the empty-manifest branch with the standing list of what the AOP export does not carry for every AOP, wiki-sourced or not, and keep the authored-identity rows as additions to it. The function should never be able to report nothing.
  *Accept:* `tests/unit/test_aop_export_manifest.py`, for an all-AOP-Wiki AOP with no authored elements the manifest is non-empty and names at least the key-event entity, the relationship entity, the per-axis ratings and the grounded spans; a test asserts the string "nothing is dropped" occurs nowhere in `backend/synthesis/`.
  *Deps:* none · *Blocks:* H-12

- **[AO-04] The one §4B confidence call never sees a verbatim quote** · P1 · S · 🔲 open
  *Problem:* `make_llm_rater` renders the evidence table from `study_type`, `what_was_manipulated`, `observed_impact`, the discordance flag and the statement ids (`backend/assessment/essentiality.py:491-531`) and the prompt interpolates nothing else (`backend/assessment/aop_prompts.py:162-189`). The KER path renders `quote=s.span.verbatim_quote` into its rating prompts (`backend/assessment/topic_engine.py:353-358`). The AOP level's only rated judgement is therefore made over the extraction step's paraphrase while every KER rating is made over the quotes.
  *Change:* Render the verbatim quote and its citation beside each evidence row in the rating table, using the KER path's `_render_statement_line` so one helper governs both.
  *Accept:* `tests/unit/test_aop_layer.py`, the prompt built for a two-row evidence table contains both rows' `verbatim_quote` strings; a row whose statement id resolves to no statement is rendered as such and not silently omitted.
  *Deps:* AO-01

- **[AO-05] A rejected essentiality extraction is recorded as no evidence** · P1 · S · 🔲 open
  *Problem:* `_verify` returns `None` when the model's quote is not a verbatim substring of the named paragraph (`backend/assessment/essentiality.py:437-439`), which is correct, and nothing counts the rejection. `__call__` then writes `has_no_data=True` whenever no row survived (`:401-404`), so a key event with six rejected rows is recorded identically to one with nothing found. `has_no_data` feeds `kes_without_data()`, the uncertainties floor, the rating prompt and the page's "unestablished, not unessential" sentence. `failure_ledger.py` is referenced nowhere in the AOP layer.
  *Change:* Record every rejection in the failure ledger with its reason, and give `KeEssentialityEvidence` a `n_rejected` count so a key event distinguishes nothing-retrieved, nothing-extracted and extracted-and-rejected. Carry the distinction into the uncertainties floor and the page.
  *Accept:* `tests/unit/test_aop_layer.py`, a collector whose model returns three rows none of which verifies yields a row with `has_no_data` and `n_rejected == 3`, a ledger entry per rejection, and an uncertainties narrative distinguishing it from a key event with no retrieved paper; a test asserts the two cases do not render identically.
  *Deps:* AO-01

- **[AO-06] The AOP derivation has no budget and reports no spend** · P2 · M · 🔲 open
  *Problem:* `LiveEssentialityCollector` runs `max_articles=12` and `max_full_text=6` per key event serially over every key event (`backend/assessment/essentiality.py:331-407`), then one extraction call per key event, one rating call and seven synthesis calls. For a ten-event AOP that is up to 120 searches and 60 full-text fetches before any model call. Nothing caps it and nothing records what it cost.
  *Change:* Add an AOP-level budget read from configuration, enforced across the essentiality pass and the synthesis calls, that degrades by reducing `max_full_text` before it reduces key-event coverage, and records every reduction in `record.degradations`. Report the spend on the page.
  *Accept:* `tests/unit/test_aop_budget.py`, a ten-key-event AOP under a budget admitting six yields a record whose `degradations` names the reduction and whose essentiality table still represents all ten key events; the recorded spend equals the number of searches and fetches the stub performed.
  *Deps:* AO-02

- **[AO-07] The exported licence is hardcoded and the ingested one is misfiled** · P1 · S · 🔲 open
  *Problem:* `backend/synthesis/aop_page.py:186` writes `wiki-license` as the literal "All rights reserved" on every document; the enumeration also offers `BY-SA` (`schema/aop-wiki.xsd:144-152`). `backend/ingestion/aopwiki.py:699-703` reads the source AOP's `wiki-license` into the status dict under the key `wiki_development_status`, and hardcodes `saaop_status` to empty though the schema has no such element. An AOP whose record says `BY-SA` is ingested as having a development status of "BY-SA" and exported as all rights reserved.
  *Change:* Give `AopStructure` and `AopEvaluationRecord` a `wiki_license` field, populate it from the source, export it, and default it to "All rights reserved" only for a from-scratch AOP with a note saying so. Remove the vestigial `saaop_status` key or populate it from a real source.
  *Accept:* `tests/unit/test_aop_layer.py`, an AOP fixture whose `wiki-license` is `BY-SA` round-trips as `BY-SA`; a from-scratch AOP exports "All rights reserved" and the page states that this is Ponder's default and not an AOP-Wiki value; no status key named `wiki_development_status` holds a licence value.
  *Deps:* AO-01

- **[AO-08] `point-of-contact` and `authors` are in the snapshot and are not parsed** · P1 · S · 🔲 open
  *Problem:* The export writes "Not transferred by this export" into both required elements (`backend/synthesis/aop_page.py:171-181`). The snapshot supplies both on every AOP record: AOP 263 carries `<point-of-contact>You Song</point-of-contact>` and a populated `<authors>`. Neither element, nor `development-strategy`, occurs anywhere in `backend/ingestion/aopwiki.py` or `backend/models/aop.py`. A round-trip overwrites curator attribution with a placeholder. This settles the decision A-14 asks for.
  *Change:* Parse all three onto `AopStructure`, carry them on the record, and export the ingested values unchanged for a wiki-sourced AOP, keeping the user-authored branch as it is. Where the snapshot supplies nothing, keep the placeholder and name it in `docs/XSD_MAPPING.md`.
  *Accept:* `tests/unit/test_aop_layer.py`, an AOP fixture carrying a point of contact and an authors block exports both verbatim and the string "Not transferred by this export" does not appear; a fixture carrying neither exports the placeholder and the manifest names the case.
  *Deps:* AO-01 · *Closes:* A-14

- **[AO-09] The AOP export bundle carries no key events and no relationships** · P1 · M · 🔲 open
  *Problem:* `build_aop_page_bundle` emits the page, two CSS assets, a logo, one AOP XML and the Markdown report (`backend/synthesis/aop_page.py:690-703`). `build_aop_xml` writes `key-event` and `relationship` children as attribute-only GUID references (`:195-227`). No `<key-event>` entity and no `<key-event-relationship>` entity is written, and `backend/synthesis/xml_builder.py::build_ker_xml`, which produces the latter, is not called. A curator receives references, three confidence values per relationship, and prose.
  *Change:* Emit a `<key-event>` entity per key event from `KeyEventStructure` (title, short name, biological level, description, organ and cell term, applicability, `measurement-methodology` and `evidence-supporting-taxonomic-applicability` carried through), and include one `build_ker_xml` document per assessed relationship in the bundle, named by KER id. Keep the single `<data>` document schema-valid by writing the entities in the positions the XSD gives them.
  *Accept:* `tests/unit/test_aop_layer.py`, a two-KER AOP bundle contains one key-event entity per key event and one KER XML document per assessed relationship; the AOP document validates against `schema/aop-wiki.xsd`; a re-parse of the bundle recovers every key-event title, biological level and ingested `measurement-methodology`.
  *Deps:* AO-01, H-10, H-11, H-20 · *Blocks:* H-12

- **[AO-10] The `aop_stressors` topic has no producer beyond a name** · P2 · M · 🔲 open
  *Problem:* The registry registers a structural topic for prototypical stressors (`backend/assessment/aop_topics.py:154-164`); ingestion resolves only `name` and `description` (`backend/ingestion/aopwiki.py:670-679`); `AopStressor` has three fields (`backend/models/aop.py:120-124`); the export writes each stressor's required `<evidence>` as "Not Specified" unconditionally (`backend/synthesis/aop_page.py:231-236`). A stressor in Ponder is a bare name, so it cannot be reconciled across papers or shown with its chemical identity.
  *Change:* Extend `AopStressor` with chemical initiators (`chemical-id`, `user-term`), synonyms and exposure characterisation; parse them from the `<stressor>` entity; carry the `evidence-type` payload each `aop-stressor` link holds and export it instead of a constant. This is A-13(a) for the AOP link set; `key-event-stressors` and `evidence-supporting-chemical-initiation` remain with A-13.
  *Accept:* `tests/unit/test_aop_layer.py`, a fixture AOP whose stressor carries two chemical initiators ingests both with their chemical ids and exports the link's real `evidence` value; a stressor with no chemical initiator renders "no chemical initiator stated in AOP-Wiki".
  *Deps:* AO-01 · *Part of:* A-13(a)

- **[AO-11] §4C can present a shared statement as independent support twice** · P1 · M · 🔲 open
  *Problem:* `AopSynthesisAgent.compose` builds §4C from the child KER records (`backend/agent/aop_synthesis.py:61-105`, `:204-210`) and nothing intersects their evidence sets. The bank reuses statements across KERs and carries `reused_from_evaluation_id` on each, so two relationships of one AOP can rest on one paper and the narrative will count it twice. A-07's AOP clause had no subject in October and has one now.
  *Change:* Before composing, intersect the per-relationship statement sets, count each statement once, and supply the synthesis with both the total and the independent count plus the shared fraction. Require the §4C prompt to state the shared fraction when it is non-zero.
  *Accept:* `tests/unit/test_aop_layer.py`, a two-relationship AOP sharing one statement yields a digest reporting `n_independent_statements = total - 1` and a non-zero shared fraction, and the §4C narrative contains the shared fraction; an AOP with no shared statement reports a zero fraction and says so.
  *Deps:* A-07, AO-01

- **[AO-12] `docs/DECISIONS.md` has duplicate identifiers D-11 and D-12** · P2 · S · 🔲 open
  *Problem:* `## D-11, Concordance requires the same experimental arm` (line 309, 2026-10-22) and `## D-11, A non-adjacent relationship is assessed and marked` (line 364, 2026-12-01); `## D-12, Each axis that needs its own corpus gets its own retrieval pass` (line 329) and `## D-12, Essentiality is one call for the whole AOP` (line 396). A-11's status line cites "D-11" and resolves ambiguously.
  *Change:* Renumber the 2026-12-01 entries to D-13, D-14 and D-15, update A-11's and A-01's status citations, and add a test over the file asserting no identifier occurs twice.
  *Accept:* `tests/unit/test_decisions_log.py`, every `^## D-\d+` heading in `docs/DECISIONS.md` is unique and the sequence has no gap.
  *Deps:* none

- **[AO-13] Surface the ingested key-event measurement methodology** · P1 · S · 🔲 open
  *Problem:* `measurement-methodology` is parsed at `backend/ingestion/aopwiki.py:432` into `KeyEventStructure.measurement_methodology` (`backend/models/xsd_types.py:157`) and consumed by nothing: a repository-wide search returns the field, the parse site and no consumer. 605 of the 4,149 key events in the 2026-10-01 release carry it, median 1,330 characters, maximum 27,838, so roughly 800,000 characters of curator-authored method description are ingested and discarded. This is A-12(a) reduced to the half that has content, and it creates no inference.
  *Change:* Render the authored text on the key-event panel and in the AOP report under "How this event is measured", attributed to AOP-Wiki with the snapshot version, and carry it through the key-event entity on export (AO-09). Add `associated_tests` to `KeyEventStructure` and `_parse_ke` for forward compatibility, documenting in the field that the 2026-10-01 release carries it on zero key events. Do not decompose, do not rate, do not let it enter any prompt in this item.
  *Accept:* `tests/unit/test_ke_methods.py`, a key event whose record carries `measurement-methodology` renders the text verbatim with the snapshot version; a key event with neither field renders "Not stated in AOP-Wiki" and not an empty block; a test asserts the string reaches no prompt builder.
  *Deps:* none · *Blocks:* AO-18

- **[AO-14] Schema content neither parsed nor exported** · P2 · S · 🔲 open
  *Problem:* `development-strategy` (`schema/aop-wiki.xsd:452`), `coaches` (`:433-439`) and `external_links/url_link` (`:440-446`) are absent from both the ingestion and the export, and `oecd-status` values outside a four-member whitelist are dropped silently (`backend/synthesis/aop_page.py:183-185`). `overall-assessment/uri` is excluded deliberately and documented; the others are not mentioned.
  *Change:* Parse and carry all three, and replace the silent `oecd-status` drop with a recorded degradation naming the dropped value. Where a field is deliberately not carried, name it in `docs/XSD_MAPPING.md`.
  *Accept:* `tests/unit/test_aop_layer.py`, a fixture carrying a development strategy, two coaches and one external link round-trips all four; an AOP with an `oecd-status` outside the whitelist produces a degradation naming it.
  *Deps:* AO-01, H-12

- **[AO-15] The declared Python floor is wrong** · P1 · S · 🔲 open
  *Problem:* `pyproject.toml` declares `requires-python = ">=3.11"` and `[tool.ruff] target-version = "py311"`. `backend/assessment/prompts.py:1033` uses a backslash inside an f-string expression, legal only from 3.12 (PEP 701). Verified by running the suite on 3.11, where collection fails with `SyntaxError: f-string expression part cannot include a backslash`, and on 3.12, where it succeeds. The project venv is 3.12, so nobody has hit it; a user installing from the declared metadata on 3.11 will.
  *Change:* Raise `requires-python` to `>=3.12` and `target-version` to `py312`, or rewrite the expression to a pre-computed local. Add the floor to CI.
  *Accept:* A CI job on the declared minimum interpreter imports `backend.assessment` successfully.
  *Deps:* none · *Filed from the AOP lane; belongs to the engineering lane.*

- **[AO-16] Twenty-two unit tests depend on untracked data through a cwd-relative glob** · P2 · S · 🔲 open
  *Problem:* `tests/unit/test_evidence_anchors.py:30` reads `glob.glob(f"test_runs/{pattern}")`, relative to the current working directory, resolving into the untracked `test_runs/` directory (D-05). Running the suite from anywhere other than the repository root produces 22 failures, and on a clean checkout the 22 cannot run at all.
  *Change:* Resolve the path from `Path(__file__)` and skip with a named reason when the directory is absent, or commit a minimal record fixture.
  *Accept:* The module passes from any working directory and skips with a named reason on a checkout without `test_runs/`.
  *Deps:* D-05 · *Filed from the AOP lane; belongs to the engineering lane.*

- **[AO-17] Ingest the ontology terms AOP-Wiki already publishes for key events** · P1 · M · 🔲 open
  *Problem:* A-10 proposes a grounding service for key-event identifiers. AOP-Wiki publishes them: `biological-events/biological-event` carries `object-id`, `process-id` and `action-id` resolving to the snapshot's `biological-object`, `biological-process` and `biological-action` entities, each with `source-id`, `source` and `name` (`schema/aop-wiki.xsd:224-255,308-320`). Measured on the 2026-10-01 release: 890 of 4,149 key events carry at least one annotation, 1,121 annotations in total, resolving to 497 objects, 561 processes and 11 actions across GO, PR, CHEBI, MP, UBERON, CL, MeSH, HP, FMA, VT, NBO, MI, PCO and TAIR, with `source-id` already in CURIE form. A repository-wide search for any of the three element names over `backend/` returns nothing.
  *Change:* Parse the three entity lists into a snapshot-level map and the per-key-event annotations into `KeyEventStructure.curies: list[BiologicalTermRef]`, reusing the existing `BiologicalTermRef` and the organ-term machinery. Label every term `aopwiki` with its snapshot version; require no human confirmation, because no inference was made. Surface them on the key-event panel and carry them into the export. A-10's grounding service then applies only to key events the wiki has not annotated, and its proposal-not-fact discipline is preserved there.
  *Accept:* `tests/unit/test_ke_identifiers.py`, a key-event fixture carrying two `biological-event` annotations resolves both to their `source:source-id` CURIEs with the source vocabulary recorded; a key event with no annotation carries an empty list and the panel states that AOP-Wiki has not annotated it; a test asserts no code path labels an ingested CURIE as `llm` or `user`.
  *Deps:* none · *Restructures:* A-10 · *Blocks:* A-08, AO-18

- **[AO-18] The key-event to quantification-method catalogue** · P2 · L · 🔲 open
  *Problem:* Ponder assesses whether a key event changes and says nothing about how anyone would measure it, so the quantitative-understanding axis and the §4E synthesis both reason about predictive relationships between quantities neither of them can name. 3,544 of 4,149 key events (85.4%) have no AOP-Wiki method text at all, so the gap is not closed by ingestion alone.
  *Change:* Build the two tables of this report's §5.3, `quantification_method` and `ke_quantification`, keyed on the key event and entering as numbered migrations. Four curation sources, each provenance-labelled: AOP-Wiki text (AO-13), a hand-curated OECD Test Guideline seed list committed as a fixture with its compilation date and compiler, the literature finder of A-12(b) through `evidence_anchors.py` and `citation_guard.py` with no second grounding path, and user curation. `evidence_class` has five members with `unknown` as a real member and a one-directional promotion rule. No rating, score or rank anywhere in either table, and no UI ordering that implies one. Feed the records to the quantitative-understanding and §4E prompts as a labelled context block that may bound an inference and may not support it, and keep them out of the empirical-support prompt entirely, per A-06.
  *Accept:* (i) `tests/unit/test_ke_methods.py`, the DDL carries no column named rating, confidence, score, rank or quality, asserted by the `model_fields` walk A-01 uses, with `biological_level` on a declared allow-list. (ii) A method found under two relationships sharing one key event yields one `quantification_method` row and two `ke_quantification` rows, not two of each. (iii) A record whose evidence class cannot be determined is stored as `unknown` and a test asserts no code path promotes it. (iv) A finder record whose span fails `citation_guard` is rejected and ledgered, not stored. (v) A `ke_quantification` row cannot be written without `provenance` and, for `proxy` or `indirect`, without `directness_basis`. (vi) The quantitative-understanding prompt receives the block under a header naming it as context, and a test asserts the empirical-support prompt does not.
  *Deps:* AO-13, AO-17, A-06, A-07, D-03 · *Supersedes:* A-12(b) and A-12(c)

---

## 11. Strategies

Each option states its cost, what it gives up and what it depends on. The recommendation is named.

### 11.1 Restoring confidence in the AOP layer

The layer's code reads as careful and faithful work. Its evidence does not exist. That is the whole problem and it is cheap to fix.

- **(a) Commit the two fixtures and re-run.** Cost: hours. Gives up nothing. Depends on nothing. Converts 54 non-passing tests into either a green suite or a real defect list, and makes every "done" call in topic 9 checkable.
- **(b) Write fixtures from a real AOP snapshot extract.** Cost: a day, because the extract must be trimmed to a valid standalone document. Gives up the minimality that makes a fixture readable. Depends on nothing. Buys a fixture that exercises real curator content, including the licence, the authors and the ontology annotations, which (a) will not.
- **(c) Defer and rely on the owner's AOP 17 session.** Cost: nothing now. Gives up the ability to detect a regression and leaves A-01, A-04, A-05 and A-09 resting on an unreproducible run. Depends on nothing.

**Recommended: (a) immediately, then (b) as a second fixture.** (a) is the smallest change in this report with the largest effect on what can be claimed. (c) is not defensible for a layer whose correctness argument is structural tests.

### 11.2 Making an AOP assessment attributable

- **(a) Reuse the KER record's fingerprint block wholesale.** Cost: M, one migration and a model change. Gives up nothing. Depends on R-07 and D-01, both landed. Also closes the essentiality replay and statement-visibility gaps if the manifest and the `grounded_statements` write are included, which is the version AO-02 specifies.
- **(b) Fingerprint only, and leave the essentiality corpus outside replay.** Cost: S. Gives up the ability to replay a §4B call, which is the one rated AOP judgement. Depends on nothing beyond (a)'s first half.
- **(c) Defer until after the first AOP release.** Cost: nothing now. Gives up A-15, which cannot close without it, and therefore gives up A-05.

**Recommended: (a).** The dependency is already satisfied, and the alternative leaves the layer's only rating unreplayable.

### 11.3 The export a curator could actually use

- **(a) Full entity export: key events, per-KER XML in the bundle, and the three Annex 1 tables.** Cost: M plus A-02's M, and it depends on H-10, H-11 and H-20 landing first, because exporting a key-event entity with the author's §3D-iv and life stage still dropped would repeat the H-20 defect inside the new element. Gives up schedule. Produces a document from which the assessment can be reconstructed.
- **(b) Annex 1 tables only, exported alongside the current XML.** Cost: M. Gives up machine-readable interoperability and keeps the XML a skeleton. Depends on H-16 for the rationale column. Delivers the primary AOP-level artefact the Handbook actually asks for, which is a reviewer-facing table and not an XML document.
- **(c) Fix only the three honesty defects: the false lossless claim, the licence and the authors.** Cost: S in total. Gives up every interoperability improvement. Depends on nothing. Removes the three statements in the export that are untrue.

**Recommended: (c) now, (b) for the first AOP release, (a) after it.** The ordering follows from who reads what. (c) stops the tool asserting things that are false, which is urgent and nearly free. (b) delivers what an AOP author or an OECD reviewer will ask for, because Annex 1 is the template a review is conducted against and an XML skeleton is not. (a) matters when someone wants to put an assessment back into AOP-Wiki, which is a later problem and a larger one.

### 11.4 The quantification mapping

- **(a) Surface the authored text only (AO-13).** Cost: S. Gives up every derived field and any feed into the assessment. Depends on nothing. Covers 605 key events, creates no inference, and stops the project discarding curated content.
- **(b) (a) plus the two tables and the OECD Test Guideline seed list, no finder.** Cost: M. Gives up literature coverage for the 85.4% of key events with no authored text. Depends on AO-13 and on a human compiling the seed list. Produces the one distinction a regulatory reader cares about, between a guideline and a single paper, for the AOPs the project works on.
- **(c) The full AO-18 including the finder.** Cost: L. Gives up schedule and adds a new extraction contract to maintain. Depends on A-06, A-07 and D-03. Covers the long tail, at the price that every finder row arrives as `single_study` or `unknown` and needs a human to move it.

**Recommended: (a) now, (b) next, (c) only when a user asks for the long tail.** The honest accounting is that (c)'s value is bounded by curation hours no model supplies, and (b) delivers most of the decision-relevant content for a fraction of the effort. Shipping (a) alone is already a strict improvement over discarding 800,000 characters.

### 11.5 Key-event identity

- **(a) Ingest AOP-Wiki's curated annotations (AO-17), defer the grounding service.** Cost: M. Gives up 78.5% coverage. Depends on nothing. Delivers CURIEs for 890 key events with zero inference and zero human confirmation.
- **(b) Build the grounding service as A-10 specifies, with human confirmation.** Cost: M to L plus a service dependency and a confirmation queue. Gives up nothing in coverage. Depends on a grounding service being available and on someone confirming proposals.
- **(c) Both, in that order.**

**Recommended: (c), starting with (a).** (a) is an ingestion of curated data and should not wait behind a service; it also gives (b) a labelled ground truth of 890 events to be evaluated against, which (b) alone would not have.

### 11.6 Non-adjacent relationships

- **(a) Keep `assess_with_caveat`, adopt the per-axis policy of §6.3.** Cost: S for the bound on biological plausibility, plus the Handbook lane's agreement. Gives up nothing. Depends on that agreement.
- **(b) Restrict the first AOP release to adjacent relationships.** Cost: S. Gives up every AOP containing a non-adjacent relationship, which on AOP-Wiki is a large fraction. Depends on nothing.
- **(c) Leave the provisional default and decide later.** Cost: nothing. Gives up the §4C narrative's ability to say anything principled about an indirect linkage.

**Recommended: (a).** (b) would exclude too much of AOP-Wiki to be a usable first release, and the caveat already in place is more honest than either silence or refusal.

---

## 12. The minimum first AOP release (A-05)

A-05's acceptance clause is the right gate and should not be weakened. What follows is the cut I would propose, with the clause restated so it is executable.

### 12.1 What must be in it

| In | Why |
|---|---|
| Ingestion, records, store, topic registry, orchestrator, derive, essentiality, API, page and XML export | Built. The invariant that the KER engine is called and not edited is the release's core claim. |
| **AO-01**, the committed fixtures | Without them nothing above can be shown to work. |
| **AO-02**, the fingerprint and the essentiality manifest | A-15 cannot close without it, and A-15 gates A-05. |
| **AO-03**, the false lossless claim deleted | The release must not ship a surface that asserts something untrue. |
| **A-02**, the three Annex 1 tables | A-05 already requires them and they are the primary AOP-level artefact. Depends on H-16. |
| **AO-07** and **AO-08**, the licence and the authors | Two small parses that stop the export misstating the provenance of content it did not author. |
| **AO-04** and **AO-05**, the essentiality evidence handling | The §4B call is the release's only rating. It should see its quotes, and "no data" should mean no data. |
| **A-15**, one real AOP, recorded | The clause says so. |
| **A-11**, the owner's decision, or the explicit statement that the provisional default stands for this release | Either is acceptable; silence is not. |

### 12.2 What is deferred, and to where

To release 2: AO-09 (the full entity export, behind H-10, H-11 and H-20), AO-10 and the rest of A-13, AO-13 then AO-18 (the quantification mapping), AO-17 then A-10 (key-event identity), AO-11 and A-07 (shared-evidence counting; the §4C narrative must carry an explicit caveat until it lands), AO-06 (the budget), AO-14, A-06, A-08.

Reclassified as product features in Track P, as A-05 already proposes: the heatmap, the prompt editor, the holistic comparison, PDF upload, the welcome page. The from-scratch builder and the biological-level stratification have already shipped and should be recorded as release-1 content whether or not they were planned for it.

### 12.3 The acceptance test

Restated so it is executable, and so the two clauses that cannot currently be checked become checkable:

> *Accept:* AOP 263 (WPHA/WNT Endorsed, three relationships, all three fully assessed in AOP-Wiki) loads from the pinned snapshot, enumerates its three relationships, assesses them with the **unmodified** KER engine so that each appears as an ordinary `evaluations` row in PonderDB and opens on its own KER page, derives all six `overall-assessment` prose children and the single §4B essentiality call, and emits (i) AOP XML that validates against `schema/aop-wiki.xsd` with `adjacency`, `quantitative-understanding-value` and `evidence` on every relationship and the ingested licence, point of contact and authors carried through, (ii) the three Annex 1 tables with the verbatim defining questions as headers, N rationale rows in Tables 1 and 3 and exactly one cell in Table 2, and (iii) a stored record carrying a prompt bundle sha, a model id, a code version and an essentiality corpus manifest naming one `(ke_id, pmcid, jats_sha256)` triple per retrieved paper. The standalone KER regression suite is unchanged and green, and `tests/unit/test_aop_layer.py`, `test_aop_authoring.py` and `test_aop_cancellation.py` collect and run 75 tests with 0 errors.

AOP 263 is proposed in place of AOP 42 because it is the smallest endorsed AOP whose every declared relationship is already fully assessed in AOP-Wiki, so every one of its three relationships is benchmark-eligible and a reference rating exists for each. Five alternatives of the same character, from `aop_full_assessment.csv` cross-referenced to the snapshot's `aop-reference` map: AOP 277 and AOP 360 (three relationships each), AOP 43 and AOP 154 (four), AOP 10 (five). Twenty-seven endorsed AOPs satisfy the condition in total. The selection rests on `aop_full_assessment.csv`, which has no generator and no fingerprint (D-02), so the counts behind it are provisional and should be re-derived from the snapshot before the clause is adopted.

---

## 13. The limits of this verification

Stated plainly, so nothing here is read as covering more than it does.

**What I could not run.** No backend was started, so none of the nine AOP API routes was exercised against a live server; P-26 remains open and this lane adds nothing to it. No front-end build, no `tsc`, no component test, so every statement about the AOP interface in this report is from reading TypeScript and not from running it. No provider call and no Europe PMC call, so the live essentiality pass and the live synthesis agent remain unexercised exactly as A-15 records, and every statement about their behaviour here is from reading the code path.

**What my suite run does and does not establish.** It establishes that on the working tree of 2026-12-02, from the repository root, under Python 3.12, `tests/unit` yields 865 passed, 2 failed and 53 errors, and that 54 of those non-passes have a single cause. It does not establish that the suite is green once the fixtures are committed: the 53 tests have never run here, so any one of them may fail for a second reason. Claims in §7 of the form "the code is built as described" rest on reading, and they are marked partial for exactly this reason wherever the test could not run. One substitution was made and is declared: `sentence-transformers` was stubbed with a module that raises on instantiation.

**What rests on data I did not generate.** The AOP counts in §2.3, §8.1 and §12.3 come from `aop_full_assessment.csv`, which has no generator, no fingerprint and a visibly truncated title column. They are provisional. The snapshot counts in §5.1 and AO-17 I parsed myself, from `data/aop-wiki-snapshot.xml` at the sha256 recorded in its meta file, and they are firm for that release; they say nothing about any other release.

**What I did not read deeply.** The front-end AOP components other than `EssentialityBlock.tsx`, listed in §1.3. `backend/assessment/bio_levels.py` was read for its interface and not line by line. `backend/api/app.py` (206 KB) was searched and not read. The live DuckDB was not opened at all, so no statement here rests on stored data.

**Where a Handbook reading is load-bearing.** §6.1, §6.3 and §6.4 depend on §4A-4F and Annex 1 item 2. I did not re-verify the Handbook text: the PDF is not in the repository, which is H-23, and the sibling Handbook lane holds that question. The §4B constants in `essentiality.py` were checked for internal consistency and for the presence of their declared provenance and elision, and not against a source.

**Where two readings are defensible and both are kept.** §6.4 on `relationship/evidence`, where filling a mandatory schema element from a non-Handbook composite is simultaneously correct interoperability and a number a curator may misread. The reconciliation is in that section and the recommendation does not resolve the tension; it makes the definition travel with the value.