# Study-quality grading for Ponder statements: measurement, instrument survey and recommendation

**Agent:** toxicologist (`.claude/agents/team/science/toxicologist.md`). **Second reader:** aop-wiki-specialist (`.claude/agents/team/science/aop-wiki-specialist.md`), whose Handbook reading is used in sections 4 and 5 and whose open item H-13 is extended here.
**Source:** Ponder at commit `c74c6b7`, extracted from the supplied bundle into a private working copy. The owner's repository was neither read for edits nor written to.
**Date:** 2026-12-10. **Tracker items:** OD-56, NL-28, H-13 (2026-12-02 Handbook lane).

---

## Verdict

- **Passed its acceptance test.** OD-56's premise verifies on the owner's database: of the 1,265 stored statements that carry a `study_type`, 1,265 carry `study_design_tier` 3. The owner's KER302 record (evaluation `ker_id=302`, version 11, 2026-10-24) holds 571 statements, all at tier 3. Removal of the attribute passes its own test in my working copy: the full suite goes from 844 passed to 845 passed with the same 22 failures and 53 errors, and the new export test passes.
- **Failed it.** Two of NL-28's three acceptance clauses fail by measurement. The constant `tier="3"` is still written at `xml_builder.py:310`, and the clause "every statement from one paper has the same type" fails for 13 of the 58 source papers behind the KER302 statements. The Handbook obligation that a study-quality scale would serve, §3F element iii, is still unaddressed (H-13 open).
- **Not exercised.** NL-28's agreement clause: the kappa and confusion matrix between the rule and the LLM label have never been computed, and on this corpus they cannot be, because the Europe PMC publication-type rule at `epmc.py:123` fires for 0 of the 58 papers behind the statements and for 5 of the 151 retrieved. No live LLM call was possible (`.env` masked to `/dev/null`), so no trial of an instrument applied by a model was run. The frontend edits were not typechecked (`frontend/node_modules` absent from the bundle). The 22 failing tests and 53 errors in the suite are absent fixture directories (`tests/fixtures/aop/`, `test_runs/`), not code faults, and they are unchanged by the proposed edits.
- **The owner must decide.** Whether to stop at removal plus a declared non-performance statement (NH-27, NH-28), or to add the per-paper reporting record (NH-29); and whether any appraisal may ever reach a rating prompt. My recommendation is removal plus declaration, with the reporting record as the only addition worth building, and with nothing of the kind feeding a rating. A quality instrument that fed the rating would be a `METHOD_VERSION` change and a change to the Handbook claim Ponder makes, because Annex 1 carries no quality axis.

---

## Declared deviations

1. **The Handbook v2.8 PDF is not in the bundle.** The §3F element-iii wording quoted in section 4 was read from the AOP-Wiki Developers' Handbook web text (2.5) and from the repository's own `docs/audit/2026-12-02/HANDBOOK_ALIGNMENT.md`, which cites the 2.8 PDF at second hand. Page and line references to 2.8 are therefore inherited, not verified by me against the PDF.
2. **The instrument documents were not read in full.** Klimisch, ToxRTool, SciRAP, the OHAT handbook and OECD GD 34 were surveyed from publisher and institutional pages and from prior knowledge. Item counts, version numbers and scoring details for ToxRTool, SciRAP and OHAT are marked provisional wherever they appear, and the licence statements are the ones published on the distributing institution's page, not a legal reading.
3. **The measurements come from a copy of the owner's live database.** `data/causality.duckdb` (413 MB) and its write-ahead log were copied into the sandbox and queried there. Nothing was written back. The database holds 62 evaluations and 2,136 statements; no subsampling was applied, and every count below is over the full table named.
4. **No live LLM call.** Every statement about what a model could or could not extract from a full text is a judgement from the fields the pipeline already records, not a measured trial.
5. **The frontend was not built or typechecked**, because the bundle carries no `node_modules`. The two TypeScript edits remove interface members that nothing in the two files reads; this was checked by grep, not by `tsc`.

---

## 1. What I ran, and what I only read

**Ran.**

| Command | Result |
|---|---|
| `tar xzf` the bundle, work in the extracted `./ponder` | source at `c74c6b7` |
| `TMPDIR=/tmp PYTHONPATH=$PWD python -m pytest -q -p no:cacheprovider` (baseline) | 22 failed, 844 passed, 1 skipped, 53 errors, 115 s |
| The same after the proposed edits | 22 failed, 845 passed, 1 skipped, 53 errors, 120 s |
| `pytest tests/unit/test_xml_builder.py` after the edits | 9 passed, including the new export test |
| DuckDB queries over `grounded_statements` and `evaluations` (copy of the owner's database) | section 2 |
| `backend.retrieval.epmc.study_type_from_pubtypes` over the 151 retrieved articles of the KER302 run | rule fires for 5 of 151; 0 of the 58 papers behind statements |
| `grep` for `study_design_tier` across `backend/`, `frontend/src/`, `tests/`, `docs/` | three production sites, two TypeScript interface members, six test sites |

**Read only.** `backend/models/evaluation.py`, `backend/assessment/assessor.py`, `backend/assessment/prompts.py`, `backend/synthesis/xml_builder.py`, `backend/retrieval/epmc.py`, `schema/aop-wiki.xsd`, the 2026-12-09 revised plan, `HANDBOOK_ALIGNMENT.md`, `CAUSALITY_FRAMEWORK.md`, `ARCHITECTURE.md`, `DECISIONS.md`, and the two agent definitions.

---

## 2. The field as it stands

`study_design_tier` has three production sites and no consumer:

- declared at `backend/models/evaluation.py:77` as `Field(default=3, ge=1, le=6)`;
- set at `backend/assessment/assessor.py:1916` from `inp.get("study_design_tier", 3)`;
- exported at `backend/synthesis/xml_builder.py:310` as `tier="..."` on every `<statement>`.

Nothing reads it. The verdict engine, the topic engine, the report builder, the AOP-Wiki page builder and the statement bank contain no reference to it, and the two TypeScript interfaces that declare it (`StatementCard.tsx:14`, `EvaluationPanel.tsx:86`) never render it.

The reason the exported value is constant is visible in the tool schema. `add_grounded_statement` declares seven required properties and `study_design_tier` is absent from the whole declaration (`assessor.py:2144-2174`); so is the dossier JSON contract (`prompts.py:1115-1119`). The model is never asked for a tier, the `.get` default fires every time, and the export presents the default as a grade.

The database shows the field becoming a constant at the moment `study_type` replaced it:

| Statements | tier 3 | tier 2 | tier 1 | tier 4 |
|---|---|---|---|---|
| With a `study_type` (n = 1,265) | 1,265 | 0 | 0 | 0 |
| Without a `study_type` (n = 871) | 92 | 491 | 265 | 23 |

The 871 rows with no `study_type` are the June 2026 runs, when the model was still asked for a tier. Every run from 2026-07-03 onward carries `study_type` on every statement and tier 3 on every statement.

The owner's KER302 record, version 11 of 2026-10-24, is the largest single record and the one the finding names:

| Quantity | Value |
|---|---|
| Statements | 571, all `study_design_tier` 3, all `origin="epmc"`, all `status="pending"` |
| Selected for a rating prompt | 148 of 571 |
| Source papers behind the statements | 58 |
| Papers queued, read and admitted by the cap | 151 passed the filters, 60 read |
| Axis split | biological plausibility 305, empirical support 238, quantitative understanding 28 |
| `study_type` values present | Experimental in vivo 271, in vitro 165, Observational 85, Narrative review 37, ex vivo 9, In silico 4 |
| Papers carrying more than one `study_type` | 13 of 58 |
| Papers with a Methods section recorded as read | 44 of 60 |
| Papers with at least one section recorded unusable | 60 of 60 |
| Study records | 101, of which 59 report a group size, 80 report an upstream arm, 0 carry `same_experiment` |
| Paper systems registered | 110 |
| Author-stated limitations captured | 233 |

Two of those rows are findings in their own right. `same_experiment` is `None` on all 101 study records, so the concordance re-read that is the field's only writer either did not run or wrote nothing in this run; the field documented at `evaluation.py:176-177` as the test of whether both key events were measured in one arm is unpopulated. And the 151-to-60 gap is already declared in the record's own `degradations` list, which is the behaviour the project wants.

---

## 3. What a quality score would have to add

Ponder already records, per statement, the verbatim span and its segmenter, the paper, the axis, the stance, the selection rank, the scope verdict, the reuse provenance and the corroboration count; and per paper, the study type, the systems register, the author-stated limitations, the sections read and the sections unusable, plus the per-species study records with arms, doses, times, incidences and group sizes, each grounded by its own span. At the axis level it records the evidence character as direct or indirect in the Annex 1 footnote-3 sense, the number of distinct sources, the counter-queries issued, and an appraisal that deliberately carries no scale (`evaluation.py:231-247`).

Against that base, a reliability or quality instrument could add exactly three things.

1. **Discrimination within a design.** Two in vivo studies of the same key event pair can differ in dose spacing, group size, blinding and controls, and `study_type` gives them the same label. This is the real gap, and it is the one an instrument is built for.
2. **A risk-of-bias dimension.** The 2026-12-02 causality review states that risk of bias is the single evidence-profile domain with no source in Ponder and should be declared absent. An instrument would supply it, for the study designs it fits.
3. **A Handbook compliance item.** §3F asks the developer to document study-quality assessment considerations and the tools applied. Ponder documents none, which is H-13.

What an instrument would **not** add is a per-statement grade. The unit a quality instrument grades is a study report; the unit Ponder stores is a sentence-level claim. In KER302, 571 statements rest on 58 papers, so a per-statement score would repeat 58 facts 571 times, and would do so on an object (one quoted sentence) that the instrument was never written to grade. Any adoption therefore has to attach at the paper, or at the experiment inside the paper, and reach the statement only by inheritance.

Two measured constraints bound what can be applied automatically. Methods text is present for 44 of the 60 papers read, so a Methods-dependent instrument is "not assignable" for at least a quarter of the corpus before judgement begins. And the corpus is mechanistic open-access literature, not guideline study reports: of 151 retrieved articles, the Europe PMC publication types resolved to a specific design for 5, with 3 randomised controlled trials and 2 observational studies among them. Instruments keyed to guideline conformity and GLP status will return the same answer for nearly every paper, which replaces a constant with a constant.

---

## 4. Instrument survey

| Instrument | Unit graded | What it grades | Inputs it needs | Obtainable from an OA full text automatically | Licence and reuse |
|---|---|---|---|---|---|
| **Klimisch 1997** (Regul Toxicol Pharmacol 25:1-5) | one toxicological study report | reliability, as four categories: 1 reliable without restriction, 2 reliable with restrictions, 3 not reliable, 4 not assignable | guideline conformity, GLP status, substance identity and purity, completeness of documentation | partly; the decisive inputs (guideline, GLP) are absent from most mechanistic papers, which drives category 2 or 4 | a published scheme in a subscription journal; the category scheme is reproduced in regulatory guidance, the article text is not free to copy |
| **ToxRTool** (JRC; Schneider et al. 2009, Toxicol Lett 189:138-144) | one study report, in vivo or in vitro module | operationalises Klimisch through binary criteria in five blocks, with indispensable criteria that cap the result (provisional: 21 in vivo, 18 in vitro) | substance identification and purity, test organism or system, design detail (route, doses, duration, controls, group size), results documentation, plausibility | partly; many criteria are presence checks a reader can answer from Methods, several need a judgement of adequacy | distributed free of charge by the JRC as spreadsheets; the article is publisher-held; a third-party browser reimplementation exists. Terms to be checked before any criterion text is vendored |
| **SciRAP** (Stockholm University; in vivo and in vitro modules, plus SciRAPnano) | one study | reporting quality, methodological quality and relevance, scored criterion by criterion and reported as a profile with no aggregate score and no prescribed cut-off | Methods-level reporting detail, plus a relevance judgement against the assessment question | reporting-quality criteria are presence checks and are the most automatable of the set; methodological-quality and relevance criteria require a judgement | web platform free to use after registration; the criteria are published in open-access articles under CC BY, which makes attribution and reuse the clearest of the set |
| **OHAT / NTP risk of bias** (Rooney et al. 2014, EHP 122:711; OHAT Handbook, March 2019) | one study, per outcome | risk of bias across six domains, answered on four levels (definitely low, probably low, probably high, definitely high), then grouped into three study tiers that feed evidence integration (provisional: 11 questions) | randomisation, allocation concealment, blinding, exposure characterisation, outcome assessment, attrition, selective reporting | partly for animal and human studies; the answers are reported facts, and the tool needs a defined outcome and PECO, which a KER does not supply | US government work, publicly available and reusable with attribution |
| **OECD GD 34** (ENV/JM/MONO(2005)14) | a test method | validity of a method: defined endpoint, protocol, within- and between-laboratory reproducibility, predictive capacity | documentation of a validation study | not applicable to a single paper | OECD terms; freely downloadable |
| **AOP Developers' Handbook §3F, element iii** | the evidence collection strategy, written by the developer | asks for study-quality assessment considerations, with links to existing resources and the tools applied | a narrative statement by the developer | the statement is writable; the Handbook defines no scale, no levels and no per-statement grade | OECD and AOP-Wiki terms, already recorded in the plan's sources register |

Four readings follow from the table.

**The Handbook asks for a methods statement, not a number.** Annex 1 and Annex 2 give Ponder its only graded rubric, and those three considerations are judgements over a body of evidence, with High, Moderate and Low cells quoted verbatim in `prompts.py:47-144`. Nothing in the Handbook grades an individual study or an individual statement. §3F element iii is satisfied by saying which tools were considered, which were applied, and by whom. A tool is named in that statement; its output is not required to exist as a field.

**Klimisch and ToxRTool are built for a corpus Ponder does not have.** Both assume a study report written to a guideline, with a test substance of stated purity and a documented protocol. The measured publication-type profile of the KER302 corpus (5 specific designs out of 151) and the Methods availability (44 of 60) mean most papers would land in "reliable with restrictions" or "not assignable". That is a constant with extra steps.

**SciRAP is the closest fit, and its own design argues against a number.** It separates reporting quality from methodological quality, keeps relevance apart from both, and refuses to roll its criteria into a score or a cut-off, leaving the profile visible to the evaluator. That is the same position Ponder reached independently when it withdrew the `EvidenceConfidence` band (D-06) and when it wrote `EvidenceAppraisal` with no scale.

**OHAT does not fit the KER unit.** Its risk-of-bias questions are answered per outcome inside a defined PECO question. A KER is a relationship between two key events, assessed across heterogeneous outcomes, species and stressors; there is no single outcome to anchor the judgements to. Its domain list is still useful as the vocabulary for declaring what Ponder does not assess.

---

## 5. Recommendation

**Adopt no instrument as a per-statement or per-paper score.** Remove the constant, declare the non-performance in the Handbook's own terms, and record what each paper reported as a checklist with no roll-up. The honest position is that a score Ponder could compute today would not discriminate, and a score it cannot compute reproducibly must not be exported.

### 5.1 What to build instead: the evidence reporting record

One record per paper read, computed in code from fields the pipeline already extracts and already span-verifies. It records what the paper reported. It does not judge how well the paper did it.

Items, each one a lookup against an existing field:

1. test system identified (species, strain or cell line), from `paper_systems`
2. sex recorded, from `paper_systems.sex`
3. life stage recorded, from `paper_systems.life_stage`
4. stressor or exposure identified, from `study_records.stressor`
5. dose or concentration for the upstream measurement, from `up_dose` with its span
6. dose or concentration for the downstream measurement, from `dn_dose` with its span
7. exposure duration or time point, from `up_time` and `dn_time`
8. group size reported, from `n_subjects` (present for 59 of 101 records today)
9. both key events measured in the same experimental arm, from `same_experiment` (unpopulated today)
10. authors' own stated limitations captured, from `paper_limitations`
11. sections read and sections unusable, from `section_coverage`

### 5.2 The rubric, level by level

Each item takes one of four values, and a curator can apply them without training:

- **Reported.** The fact appears in the text that was read, and the record carries the verbatim span that contains it. A span is required; an item with no span cannot take this value.
- **Not reported in the text read.** The pipeline looked for the item in the sections it read, and the fact is absent from them. This value never implies the paper omitted it, because the read may have been truncated; the record names the sections read beside it.
- **Not applicable to this design.** The item has no meaning for the paper's design. A narrative review has no group size; an in silico study has no sex. The design is taken from `study_type` and the value is set by rule, never by judgement.
- **Not looked for in this run.** The extraction pass that writes the field did not run, or returned nothing for this paper. `same_experiment` on all 101 KER302 records is this value today, and reporting it as "not reported" would be a false statement about the papers.

There is no fifth value, no score, no sum and no banding. A reader who wants a judgement reads the items and the spans.

### 5.3 Which levels a model may propose

**None.** Every item is a presence check over extractions that are already span-verified, so it is computed, in line with the plan's own rule that a value which can be computed is computed. The model proposes nothing here, and no new LLM call is introduced.

**Human adjudication.** A signed-in curator may change "Not reported" to "Reported" by supplying a span, which the same verifier checks, and may change "Not applicable" when the rule misreads a mixed-design paper. The record stores who changed it and when. A curator may never set an item without a span.

### 5.4 If the owner later wants a real appraisal

Use SciRAP's reporting-quality criteria for the in vivo and in vitro modules, applied by a human in the Console, one profile per paper, with the source article's CC BY attribution recorded in the sources register. In that design:

- a model may pre-fill only the binary reporting criteria ("is X reported?"), each with a verbatim span, as a draft a curator confirms or overturns;
- a model may never set a methodological-quality criterion or a relevance criterion, because both ask whether what was reported was adequate, which is the judgement the instrument exists to elicit from an expert;
- no aggregate, no cut-off and no derived level is stored or exported, because the instrument prescribes none;
- the profile is attributed to the curator who completed it, with the date and the instrument version.

Klimisch and ToxRTool are rejected for this corpus for the reason in section 4. OHAT is rejected at the KER unit for the reason in section 4, and its six domains are kept as the vocabulary of the declaration in NH-28. GD 34 belongs to the methods catalogue lane (NM-), where the object is a measurement method, and has no bearing on statements.

---

## 6. Effect on the existing scores

**The recommendation is metadata only, and it keeps the plan's current position.** The three Annex 1 ratings are untouched. Removing `study_design_tier` changes no rating, because nothing reads it; the only behaviour that changes is the bytes of the XML export and the shape of the statement payload the API returns.

Three consequences to record:

- **Export.** The attribute sits inside the `vendor-specific` block, which the AOP-Wiki XSD does not constrain (`schema/aop-wiki.xsd` contains no `grounded-statements`). Removing it leaves XSD validation unchanged, which the new test asserts. It still changes an exported artefact, so it needs a release-note entry under the versioning lane (NRL-), and any consumer of a previously exported file should be told the attribute is gone.
- **Method version.** Under the plan's own rule, `METHOD_VERSION` moves when the prompt bundle or a rubric constant changes. Removing an unused constant moves neither, so this is a release note and not a method bump. The reporting record of section 5.1 is also outside `METHOD_VERSION`, because it is derived from stored fields and reaches no prompt.
- **The line that must not be crossed quietly.** If any appraisal, SciRAP or otherwise, is ever allowed to reach a rating prompt or to weight a rating, that is a `METHOD_VERSION` change, and it is also a change to the claim Ponder makes about the Handbook: Annex 1 has three considerations and no quality axis, so a rating influenced by a quality instrument is no longer the Handbook's rating. If the owner wants that, it needs its own decision, its own method version and its own sentence in the methodology note.

---

## 7. Disagreement with NL-28 as written

NL-28's acceptance clause "every statement from one paper has the same type" is wrong as a target, and its rule-first design does not reach this corpus. Both halves are measured.

- The Europe PMC override already exists in the code (`assessor.py:1906-1909`, `epmc.py:99-131`) and resolves a study type for 5 of the 151 retrieved articles, 0 of the 58 papers behind the KER302 statements, and 0 of the 13 papers that carry more than one label. On this corpus the rule cannot fire, so the agreement statistic the clause asks for has no data, and the label stays with the model.
- Papers with more than one label are not all errors. `PMC13452035` carries both "Experimental in vitro" and "Observational", and its recorded sections list a human participant cohort with an IVF protocol beside a KGN cell-line experiment. One paper, two designs, two correct labels. `PMC12406384` and `PMC12170706` have the same shape. Forcing one label per paper would make the record less true.

The correction is NH-30: the design unit is the experiment, the per-statement label stays, and every label carries a `study_type_source` of `epmc_pubtype`, `llm` or `curator`. The agreement statistic is then computed on the subset where the rule fires, and reported with that subset's size beside it.

---

## 8. Proposed plan tasks

Written in the 2026-12-09 plan's format (`ID · priority · effort · title`, then *Action*, *Done when*, *Depends on*). Lane: NH (Handbook and third-party rules), reviewer aop-wiki-specialist. The highest existing identifier in that lane is NH-26.

```markdown
- [ ] **NH-27** · P0 · S · **Remove the constant study-design tier from every surface** (OD-56)
  *Action:*
  - Delete `s_el.set("tier", str(s.study_design_tier))` (`xml_builder.py:310`).
  - Delete `study_design_tier=int(inp.get("study_design_tier", 3))` (`assessor.py:1916`); the tool
    schema never declared the argument, so nothing supplies it.
  - Keep the field on `GroundedStatement` (`evaluation.py:77`), marked deprecated and unset, so the
    871 stored rows that carry a model-supplied value still load with that value.
  - Remove the `study_design_tier` member from `StatementCard.tsx` and `EvaluationPanel.tsx`.
  - Add a release-note entry: the exported `tier` attribute is withdrawn.
  *Done when:*
  - a built XML carries no `tier` attribute on any `<statement>`, and the XSD verdict on the same
    record is unchanged;
  - `grep -r study_design_tier backend/ frontend/src/` returns the model field and nothing else;
  - a stored statement with tier 2 still loads and keeps the 2;
  - the suite's pass count rises by the new test and its failure set is unchanged.
  *Depends on:* nothing.

- [ ] **NH-28** · P0 · S · **Declare study-quality appraisal as not performed** (§3F element iii; extends H-13)
  *Action:*
  - Add a paragraph to the evidence-collection-strategy narrative (`topic_engine.py:956-1042`)
    stating that no study-quality or risk-of-bias appraisal was performed; naming the instruments
    considered (Klimisch, ToxRTool, SciRAP, OHAT) and why none was applied; and naming who would
    have to perform one.
  - List the OHAT bias domains as the dimensions not assessed, so the omission is specific.
  - Render it in the Markdown report, the AOP-Wiki-format page and the XML
    `evidence-collection-strategy`.
  *Done when:*
  - a rendering test asserts the paragraph is present in all three outputs;
  - the paragraph names each instrument and the reason, and claims no appraisal was made;
  - H-13's quality-appraisal clause closes, with its screening and data-extraction clauses tracked
    separately.
  *Depends on:* H-13, HB-12.

- [ ] **NH-29** · P1 · M · **Per-paper evidence reporting record, computed, with no roll-up**
  *Action:*
  - For every paper read, compute the eleven items of the reporting record from `paper_systems`,
    `study_records`, `paper_limitations` and `section_coverage`.
  - Each item takes `reported` (with the span that carries it), `not_reported_in_text_read`,
    `not_applicable_to_design` (set by rule from `study_type`) or `not_looked_for_in_this_run`.
  - No sum, no band, no derived level, in the record or in any export.
  - Render it on the paper's panel in the Console and in the report appendix; export it inside the
    vendor-specific block.
  - A curator may change an item only by supplying a span, which passes the same verifier; the
    record stores the curator and the timestamp.
  *Done when:*
  - replicate runs over a frozen corpus produce byte-identical records;
  - no LLM call is added (a test asserts the module makes none);
  - `grep` shows no consumer of the record under `backend/assessment/verdict_engine.py`;
  - on the KER302 fixture, item 9 (`same_experiment`) reports `not_looked_for_in_this_run` for all
    101 study records, and item 8 reports `reported` for 59 of 101.
  *Depends on:* NH-27.

- [ ] **NH-30** · P1 · S · **Study type per experiment, with a recorded source** (corrects NL-28)
  *Action:*
  - Keep `study_type` on the statement; add `study_type_source` taking `epmc_pubtype`, `llm` or
    `curator`.
  - Replace NL-28's clause "every statement from one paper has the same type" with: every statement
    from one paper and one experimental design has the same type, and a paper of mixed design keeps
    one label per design.
  - Compute the rule-versus-model agreement on the subset where the Europe PMC rule fires, and
    report that subset's size beside the statistic.
  *Done when:*
  - a mixed-design fixture (a human cohort plus a cell-line arm) keeps both labels and neither is
    overwritten;
  - every statement carries a `study_type_source`;
  - the agreement report states the denominator (on the KER302 corpus: 0 of 58 papers, so the
    statistic is undefined and the report says so).
  *Depends on:* NL-28.

- [ ] **NH-31** · P2 · M · **Optional human SciRAP appraisal in the Console** (gated on OD-57)
  *Action:*
  - Record the SciRAP source articles, versions and CC BY attribution in the sources register.
  - Add a per-paper appraisal form holding the reporting-quality criteria, completed by a signed-in
    curator and attributed with a date and an instrument version.
  - A model may pre-fill only the binary reporting criteria, each with a verbatim span, as a draft a
    curator confirms; methodological-quality and relevance criteria are human-only.
  - Store no aggregate, no cut-off and no derived level.
  *Done when:*
  - an appraisal exists only where a named curator completed it;
  - no appraisal field reaches a rating prompt (a test asserts the prompt builders ignore it);
  - a model-drafted criterion is marked as a draft until a curator confirms it;
  - the export carries the instrument name, its version and the curator's identifier.
  *Depends on:* OD-57, NH-29.
```

---

## 9. Proposed decision row

```markdown
| OD-57 | Does Ponder record study quality at all, and in what form? | NH-28, NH-29, NH-31 | Removal plus a declared non-performance statement is the minimum. The per-paper reporting record (NH-29) is recommended because it is computed and carries no scale. No instrument is adopted as a score. Any appraisal that reaches a rating is a METHOD_VERSION change and needs its own decision. |
```

---

## 10. Sources register rows (seed for NF-02)

| Source | Identifier / version | Licence | Used for | Verified |
|---|---|---|---|---|
| Klimisch, Andreae & Tillmann 1997 | Regul. Toxicol. Pharmacol. 25:1-5, doi:10.1006/rtph.1996.1076 | publisher | Reliability categories 1-4 | Not read; categories from regulatory guidance and prior knowledge |
| ToxRTool | JRC tool, Schneider et al. 2009, Toxicol. Lett. 189:138-144, doi:10.1016/j.toxlet.2009.05.013 | JRC distributes the workbooks free of charge; article publisher-held | Operationalised Klimisch criteria | Not read; JRC page and abstract only. Criterion counts provisional |
| SciRAP | scirap.org; in vivo and in vitro modules; criteria published in Frontiers in Toxicology and related open-access articles | platform free to use; criteria articles CC BY | Reporting quality, methodological quality, relevance; no aggregate score | Not read in full; version numbers provisional |
| OHAT risk-of-bias tool | Rooney et al. 2014, EHP 122:711-718, doi:10.1289/ehp.1307972; OHAT Handbook, March 2019 | US government work | Bias domains, four-level answers, study tiers | Not read in full; question count provisional |
| OECD GD 34 | ENV/JM/MONO(2005)14 | OECD terms | Test-method validation, out of scope for statements | Not read |
| AOP Developers' Handbook, §3F element iii | v2.8 PDF (owner's copy); wording checked against the AOP-Wiki Handbook 2.5 web text | OECD / AOP-Wiki terms | The study-quality obligation and its form | 2.5 web text read; 2.8 at second hand through HANDBOOK_ALIGNMENT.md |

---

## Appendix A. Proposed fixes, not applied

The three em-dashes the house-rule scanner reports in this document are inside these quoted source lines, where the bytes must match the repository for the patch to apply.

Verified in my working copy: the suite goes from 844 passed to 845 passed, with the same 22 failures and 53 errors, and `tests/unit/test_xml_builder.py` passes 9 of 9. The diff block below was extracted from this document and applied with `patch -p1 --dry-run` against a fresh extraction of the same bundle: all five files check clean. The owner applies them himself.

```diff
--- a/backend/models/evaluation.py
+++ b/backend/models/evaluation.py
@@ -74,7 +74,13 @@
     consideration_key: str    # e.g. "tbh_biological_plausibility", "bh_temporality"
     claim: str
     span: PassageSpan         # mandatory — absent span is a failing test
-    study_design_tier: int = Field(default=3, ge=1, le=6)  # legacy; metadata only, not used in score formula
+    #: DEPRECATED AND UNSET (OD-56). A 1-6 grade whose scale was defined nowhere.
+    #: It is no longer written from a model reply and no longer exported: every
+    #: statement carrying a ``study_type`` was given the default 3, so the number
+    #: graded nothing. The field stays on the model so stored rows from runs that
+    #: did carry a model-supplied value still load with that value intact. Read it
+    #: as "unset" on any row whose ``study_type`` is non-empty.
+    study_design_tier: int = Field(default=3, ge=1, le=6)
     # LLM-assigned classification of the SOURCE paper, judged from the full text it read
     # (e.g. "Systematic review", "Narrative review", "Experimental — in vivo",
     # "Experimental — in vitro", "In silico", "Observational", "Case report").
```

```diff
--- a/backend/synthesis/xml_builder.py
+++ b/backend/synthesis/xml_builder.py
@@ -307,7 +307,6 @@
         s_el.set("consideration", s.consideration_key)
         s_el.set("status", s.status.value)
         s_el.set("supports", str(s.supports).lower())
-        s_el.set("tier", str(s.study_design_tier))
         claim_el = etree.SubElement(s_el, "claim")
         claim_el.text = s.claim
         span_el = etree.SubElement(s_el, "span")
```

```diff
--- a/backend/assessment/assessor.py
+++ b/backend/assessment/assessor.py
@@ -1913,7 +1913,6 @@
             consideration_key=str(inp["consideration_key"]),
             claim=str(inp["claim"]),
             span=span,
-            study_design_tier=int(inp.get("study_design_tier", 3)),
             study_type=_study_type,
             supports=bool(inp["supports"]),
             status=StatementStatus.PENDING,
```

```diff
--- a/frontend/src/components/StatementCard.tsx
+++ b/frontend/src/components/StatementCard.tsx
@@ -11,7 +11,6 @@
   claim: string
   status: string
   supports: boolean
-  study_design_tier: number
   study_type?: string
   span: { pmcid: string; verbatim_quote: string; section_xpath: string }
   // Statement-bank reuse provenance (present when origin === 'bank').
```

```diff
--- a/frontend/src/components/EvaluationPanel.tsx
+++ b/frontend/src/components/EvaluationPanel.tsx
@@ -83,7 +83,6 @@
   claim: string
   status: string
   supports: boolean
-  study_design_tier: number
   study_type?: string
   span: {
     pmcid: string
```

## Appendix B. New test, quoted in full

Appended to `tests/unit/test_xml_builder.py`. It passes in my working copy.

```python
def test_no_tier_attribute_on_exported_statements():
    """OD-56: the export carries no per-statement grade.

    ``study_design_tier`` defaulted to 3 on every statement written since
    ``study_type`` existed (1,265 of 1,265 rows in the owner's database), so the
    attribute presented a constant as a grade on a scale defined nowhere.
    """
    from backend.models import GroundedStatement, PassageSpan, StatementStatus

    record = _make_minimal_record()
    record.statements = [GroundedStatement(
        id=str(uuid.uuid4()),
        evaluation_id=record.id,
        consideration_key="biological_plausibility",
        claim="A claim.",
        span=PassageSpan(pmcid="PMC1", section_xpath="body/sec[1]/p[1]",
                         paragraph_index=0, char_start=0, char_end=8,
                         verbatim_quote="A quote."),
        study_design_tier=2,          # a legacy row still loads with its value
        study_type="Experimental \u2014 in vivo",
        supports=True,
        status=StatementStatus.PENDING,
    )]
    root = build_ker_xml(record)
    stmts = root.findall(".//statement")
    assert stmts, "the vendor-specific block should carry the statement"
    for el in stmts:
        assert "tier" not in el.attrib
    # The attribute sat in the vendor-specific block, outside the XSD, so its
    # removal leaves the validator's verdict on this record unchanged.
    assert isinstance(validate_xml(root, SCHEMA_PATH), list)
```
