# Ponder against the AOP Developers' Handbook, FAIR and the AOP literature: a gap report

Written for: the Ponder owner, the AOP community reviewers and the catalogue developers.

Prepared 2026-12-17 from the working tree at `/home/ladeira/ponder_dev/ponder-dev` (Ponder 0.3.0.dev0). Line numbers in this report were read on that date and will drift.

## Purpose

The owner asked for a comparison of Ponder with the OECD AOP Developers' Handbook and its related documents, and with the literature on adverse outcome pathways, AOP development, the FAIR principles, FAIR for AOPs, the AOP-Wiki roadmap and AOP ontologies. This report states what Ponder handles well, what it implements adequately, where it is still weak and how to strengthen it, what is missing completely, and what Ponder does that the handbooks and roadmaps do not ask for. It closes with a prioritised plan and a list of the places where Ponder's own text or documents misstate something.

The comparison rests on six research parts. Part 01 compares the code with 100 requirement items taken from Handbook 2.8 as retrieved from the AOP-Wiki. Part 02 compares it with 37 FAIR and ontology items. Part 03 compares it with 29 weight-of-evidence expectations. Part 04 is a 130-feature inventory of the code. Parts 05 and 06 retrieved the FAIR, ontology, AOP and LLM literature and corrected parts 02 and 03. Where a later part corrects an earlier one, this report uses the corrected statement and lists the correction in Appendix D.

## Executive summary

### Counts

| Comparison | Items | Handles well | Implemented | Weak | Missing | Not applicable |
|---|---|---|---|---|---|---|
| Developers' Handbook 2.8 (part 01) | 100 | 36 | 31 | 27 | 3 | 3 |
| FAIR, FAIR for AOPs and ontologies (parts 02 and 05) | 37 | 9 | 9 | 13 | 5 | 1 |
| Weight of evidence and AOP literature (parts 03 and 06) | 29 | 9 | 9 | 5 | 5 | 1 |
| **All three** | **166** | **54** | **49** | **45** | **13** | **5** |

A separate reading of Ponder as research software against the FAIR principles for research software (15 principles, part 02) gives 4 implemented, 7 weak and 4 missing. Those 15 are reported in Appendix B and are not in the totals above. Part 05 also lists 10 further governance items from the FAIR AOP roadmap (FAIR Implementation Profiles and related items) that part 02 did not cover; they are in Appendix B and are not counted.

A total of 103 of the 166 items (62 percent) are handled well or implemented. The Handbook comparison is the strongest: only 3 of 100 items are missing. Missing items concentrate in the FAIR comparison (public identifiers, licence, RDF form of assessments, DOIs, SPARQL) and in the validation and scope questions of the weight-of-evidence comparison (gold-standard comparison, mediation versus parallel induction, human relevance, network analytics, risk of bias).

### The findings that matter most

1. **The assessment design follows the Handbook closely and goes beyond it in one respect that matters.** The three-axis rating structure, the single pathway-level essentiality call, the refusal to produce a pathway-level grade, the modularity lint and the structure rules all trace to Handbook requirements. Every drafted sentence and every statement must carry a verbatim quote whose character span is checked against stored text. Neither the Handbook nor any AOP-LLM paper retrieved for this report asks for that, and it is the most direct answer to the unsupported-relationship failure that the community road map for AI-assisted AOP development names (Song et al. 2026).

2. **The fidelity claim is weaker than it looks, and the cause is small and fixable.** Ponder's code states that its rubric constants are verbatim from Handbook 2.8. A mechanical comparison against the retrieved edition found that the relationship-level applicability cells are exact and the biological plausibility cells differ only in ways the code declares. All three empirical-support cells omit a qualifier that 2.8 uses, the quantitative-understanding High cell differs by one verb spelling, and the essentiality Moderate cell carries an elision marker where 2.8 gives a worked example. No artefact records which Handbook edition a rating was made under, although the AOP schema has a field for it. The exported methodology note attributes the rubric and the "most influential consideration" statement to a 2015 journal paper, where the Handbook is the source for the first and Meek and colleagues for the second. Six sites give a section address for the uncertainties topic that is wrong, and one of those addresses exists in no Handbook edition. These items (N1, E8, F2, G1) head the Handbook fix list.

3. **A substantial part of the Handbook and FAIR work is built and not connected.** The AOP completion module (abstract length rule, field policy, prototypical-stressor qualification) is called only from its own test. The catalogue JSON-LD and RO-Crate writers, the identifiers.org mapping for AOP and KER outputs, the feedback-loop flag, and the "other evidence" slot are built, tested or parsed, and reach no route, renderer or export. One wiring pass closes at least 10 Handbook and FAIR items.

4. **For FAIR, Ponder is strong on provenance and licence handling and weak on findability and licence of its own outputs.** Per-AOP licence reading, share-alike enforcement in attribution, quote caps by source licence, per-field origin labels, run fingerprints and PROV-O sidecars are better than most published tools. Ponder has no public identifier resolution (the namespace is a placeholder), no licence for its own software or assessments (the release deposit states "no assertion"), no RDF or JSON-LD form of an AOP or KER assessment, no DOI, and no FAIR Implementation Profile, which the FAIR AOP roadmap proposes as the quality gate (Mortensen et al. 2025).

5. **The largest scientific gaps are validation and causal scope, and the roadmap supports prioritising them.** No comparison of Ponder's ratings with curated AOP gradings exists; the committed analysis plan has not been run. The empirical axis cannot tell mediation through the upstream event from parallel induction by the stressor. No topic asks about human relevance. No study-level risk-of-bias judgement is made, and the code still carries a dead rubric string that mentions low risk of bias. No network analytics exist. The retrieved literature found no paper reporting expert-referenced accuracy for an AI step in AOP development, so a published gold-standard comparison would fill a gap in the record (bounded search, part 06).

6. **Ponder's own text contains statements that are inaccurate or stale.** The application tells readers it rates the three tailored Bradford Hill considerations, when it rates two at relationship level and assesses essentiality once at pathway level. The reference list carries a wrong title and DOI for Svingen et al. 2021. The AOP short-name limit is 120 where Handbook 2.8 gives 90. The status vocabulary lacks the review group named in 2.8. These are listed in Section 7 with their locations.

### The ten highest-value actions

Ordered by value over cost. Section 6 gives the full table with sizes and owner decisions.

1. Record the Handbook edition on every rating and snapshot, and correct the E8, I5 and J4 constants against one declared edition with a committed source fixture (N1, E8, I5, J4). Small.
2. Correct the three methodology-note attributions in `report.py`, the Bradford Hill wording and the Svingen reference in `app.py`, and the section addresses for uncertainties (F2, G1). Small.
3. Choose a licence for the software and for Ponder-authored assessment content, add a `LICENSE` file, and align the three metadata files (FA-14 and FAIR4RS R1.1). Owner decision, then small.
4. Replace the placeholder namespace with a resolvable base IRI and use one `ponder:` prefix in every context (FA-6, FA-11, FA-22, FA-25 and FA-28). Owner decision on namespace, then small to medium.
5. Wire the AOP completion module into the authoring and save paths (A9, A10, A11, K1). Medium.
6. Render the evidence the exports omit: other evidence, the study-record table, the three concordance subsections, statement identifiers beside rationales, the essentiality evidence classes, and the applicability evidence field (E6, E4, E5, E9, J3, C5). Medium.
7. Add an AOP and KER assessment graph in JSON-LD with AOP-O types, identifiers.org IRIs and an attribution notice, and call the attribution block in the release deposit (FA-18, FA-24 and FA-30). Medium.
8. Run the committed gold-standard comparison against curated AOP gradings and the reproducibility campaign (W27 and W28). Medium. Owner decision on the gold sample.
9. Add an independent-manipulation field and a counter-only evidence state at relationship level (W12 and W13). Medium.
10. Publish a Ponder FAIR Implementation Profile and a Handbook self-check view, labelled as Ponder's own and not as the certified coach check (M2, M3, roadmap items). Small to medium.

## Status update 2026-12-21

Read from the code at commit `a02d178` (branch `ker-workspace`, equal to `main`) on 2026-12-21 and compared with commit `e00815e`, which added this report. Nothing was run for this update: no test, build or assessment. Every status below rests on a reading of the source and on a diff between the two commits. A commit message was never taken as evidence on its own. The body of the report after this section is unchanged and keeps the line numbers of 2026-12-17; the pointers in this section are line numbers at `a02d178`. The item-by-item checklist is [PONDER_vs_AOP_Handbook_FAIR_gap_checklist.md](PONDER_vs_AOP_Handbook_FAIR_gap_checklist.md) (PDF: [PONDER_vs_AOP_Handbook_FAIR_gap_checklist.pdf](PONDER_vs_AOP_Handbook_FAIR_gap_checklist.pdf)).

### What changed since 2026-12-17

Twenty commits landed between the two. They added a per-run usage ledger and a Performance dashboard; an NCBI PMC fallback for full text with a calmer Europe PMC status; a cancel that stops a job for good; one console layout with site-map navigation; platform sharing switched on in `start.sh`; a projects page with visibility and members at creation and a project export that holds every AOP, KER and KE; KER, KE and AOP workspaces that carry every AOP-Wiki section (structure only), with "Not completed" for an empty one and Ponder's own material in a trailing "About this Ponder draft" section; exports in AOP-Wiki page order as an HTML report, a server-side PDF and a workspace ZIP (`report.txt`, `report.pdf`, `log.txt`, `README.txt`); the removal of the submission proposal; overrides that require a validated DOI or PMID, which reassessment reads; a real percentage and stage on jobs; an evidence collection strategy narrative with reviewer-added searches and references; three more study types on methods (ex vivo, human observational, clinical); one fixed wording for papers without a bibliographic record, with an author and year backfill; a confirmation on every delete or remove; and a report on uncertainty (`REPORT_uncertainty_in_ker_and_aop_assessment.md`, a proposal with nothing implemented).

Most files that hold the 2026-12-17 findings did not change between the two commits: `topics.py`, `essentiality.py`, `aop_structure_rules.py`, `ponder_snapshots.py`, `native_json.py`, `graded_reference.py`, `aop_completion.py`, `xml_builder.py`, `ker_page_order.py`, `modularity_lint.py`, `ke_topics.py`, `aop_topics.py`, `aop_tables.py`, `study_extractor.py`, `reviewers.py`, `pubmed_coverage.py`, every module in `backend/export` except `catalogue_export.py`, `schema/aop-wiki.xsd`, `pyproject.toml`, `CITATION.cff`, `codemeta.json`, `compose.yaml`, `.github/workflows`, `frontend/src/features.ts` and `docs/PRISMA.md`. In `prompts.py` only three citation lines changed. A finding located in one of these files stands as written.

### Counts

| Status at `a02d178` | Items |
|---|---|
| Closed | 0 |
| Partly closed | 3 |
| Still open | 70 |
| Superseded | 1 |
| **All items of the checklist** | **74** |
| New gaps found in this review (listed on top of the 74) | 8 |

The table counts items, not checklist rows. Three checklist rows each hold several items (FA-14 with FAIR4RS, FA-6 with FA-11 and FA-22, FA-10 with FA-18), so the checklist file has 78 rows: 70 for the 74 items and 8 for the new gaps. G-1 and G-3 restate A10, A11 and K1 for the new workspace, so the new gaps hold 6 distinct findings.

The 74 items are the 58 WEAK and MISSING items of Appendices A to C, the residues I5 and J4, H3 (re-rated WEAK on review, see below), the W8 defect, the research-software and FAIR-profile rows, the five items of Sections 7.1 and 7.4, and five verified items of Sections 7.2 and 7.3. The work since the report changed the shape of the pages and the record of evidence collection. It touched few of the files where the report's items sit, and it closed none of them in full.

### Partly closed

- **D4 Data extraction strategy.** The strategy narrative now states how many statements were extracted and how many a reviewer accepted (`backend/synthesis/evidence_strategy.py:99-103`). The extraction pipeline (statement gate, span canonicalisation, study extractor) is still described nowhere as this element.
- **D5 Repository links and tabular summaries.** Every search arm is listed with query, database, filters, date window, record count and run date at `GET /evaluation/{eval_id}/strategy` (`evidence_strategy.py:27-45, 118-134`), reviewer searches and references are listed under "Added by reviewers" in both reports (`report.py:121-122`, `aopwiki_page.py:353-356`), and the issued queries travel in `log.txt` (`backend/synthesis/session_log.py:48-51`). No Europe PMC query URL is emitted and the searches table itself is absent from the report.
- **W23 Dual independent screening and extraction.** The share of statements a human accepted now appears in the strategy narrative (`evidence_strategy.py:99-103`; `ACCEPTED` is a reviewer action, `backend/models/evaluation.py:360`). It is one figure for the record, with no breakdown per axis and no share of stance-recheck disagreements; the gates stay log-only.

### Superseded

- **Wiki release 2.9 collections (Section 7.4).** The question was whether a Ponder project could be expressed as a wiki collection on submission. The submission proposal and its routes are removed (`docs/roadmap/ker_workspace_contract.md:32`; test `test_the_retired_proposal_routes_are_gone` in `tests/unit/test_workspace_exports.py:174`), so Ponder has no submission artefact to carry it. The question returns only if a submission route returns.

### Still open, with a change worth recording

- **N1 Handbook edition.** Still recorded nowhere. The only `handbook-version` writer, with no version, is `build_aop_xml` (`backend/synthesis/aop_page.py:229`), and no route reaches it since the AOP-Wiki ZIP was retired (see new gap G-6). `RUBRIC_EDITION` still carries no edition (`backend/store/ponder_snapshots.py:54`). Two facts sit under this one item and need two fields. The AOP's own Handbook version is the edition its authors developed it under; it comes from the snapshot and belongs in the Handbook version field. The edition of the rubric Ponder applied is Ponder's own traceability record, written on each rating. Writing Ponder's rubric edition into the AOP's field would misstate how an ingested AOP was developed. The two should be compared, and a difference flagged, because an AOP built under an older edition and rated against the 2.8 rubric (see E8) is held to a different bar.
- **F2 and the Bradford Hill wording.** The methodology note still credits Becker et al. 2015 for the framework, for the rubric as "Table 1 descriptors verbatim" and for the most-influential-consideration claim (`backend/synthesis/report.py:510-535`). The text of the descriptors follows Handbook 2.8 Annex 1, so the defect that can be shown is the word "verbatim" attached to Becker Table 1. The corrected attribution cites Handbook 2.8 Annex 1 as the normative text and Meek et al. 2014 and Becker et al. 2015 as its origin. Whether Becker supports the rank-order sentence has to be checked against the full text before the sentence is called wrong. The note also names the tool "the OECD Bradford Hill helper" (`report.py:510`), one more site for the wording item of Section 7.1, beside `backend/api/app.py:2087, 2097-2100`. That wording is inaccurate about level: two considerations are rated at relationship level and essentiality is assessed once for the AOP, with quantitative understanding kept separate.
- **N2 OECD status vocabulary.** The body row says the record keeps the three development-status tags separately. The code keeps one. `saaop_status` and `wiki_development_status` are always empty and only `oecd_status` is ingested (`backend/sources/aopwiki/snapshot.py:843-850`). The proposal to define four status values is too narrow as well: the vocabulary should come from the retrieved 2.8 review page, keep the older labels as valid values, and state that only the OECD status is held.
- **Svingen et al. 2021.** The wrong title and DOI are still at `app.py:2746-2748`.
- **A10 and A11 Development strategy and the people fields.** The AOP page now shows Development Strategy and Point of contact, Contributors and Coaches as "Not completed" (`aop_page.py:858-859, 904`; Markdown `aop_page.py:971-983`). For Development Strategy, Contributors and Coaches that is an honest declaration and the fields are still not on the AOP record; the frontend type declares them (`frontend/src/aop/types.ts:214-219`) and no server route sends them. The point of contact is a different case (see G-1): the snapshot reader keeps it.
- **M3 Independent scientific review.** The independence statement travels in every report and every workspace README (`backend/synthesis/policy_text.py:22-26`, `backend/synthesis/workspace_export.py:98-99`). It still names none of the review elements that were not performed.
- **FA-2 and FA-28 Descriptive metadata and PROV.** Both regressed. With the submission proposal went `attach_bundle_files` and `proposal_readme`, so the KER and AOP exports no longer carry the provenance files, the PROV-O graph or the per-field origin table (see G-5).
- **P5 Reference formatting.** One helper and one fixed wording now cover a paper without a bibliographic record (`backend/assessment/citations.py:39, 174-212`), and override references store an APA 7 citation. The exported methodology note still states no reference format; only a module docstring does (`report.py:3`).
- **Custom-method sharing switch (Section 7.4).** Platform sharing is on when the application is started with `start.sh`, which sets `PONDER_ENABLE_SHARING` to 1 unless the caller overrides it (`start.sh:15-18`). The code default is off: `sharing_enabled()` returns false when the variable is unset, and its docstring still records the decision of 2026-12-16 that sharing is switched off (`backend/api/visibility.py:35-45`). The catalogue's custom-method create path sets visibility without reading `sharing_enabled` (`backend/api/catalogue_routes.py:751-766`; the function appears only in `visibility.py` and `project_items_routes.py`), so switching sharing off would leave platform-visible custom methods visible. The owner decision is still needed, and the stale docstring needs correcting with it.

All other open lines are unchanged in substance; the checklist gives one evidence pointer for each.

### New gaps found in this review

- **G-1 The AOP record stores no contributors, coaches or development strategy, and the point of contact is stored but printed twice, differently.** This restates A10 and A11 for the new workspace. The snapshot reader keeps the AOP's own point of contact in `record.status` (`backend/sources/aopwiki/snapshot.py:855`), `_status_inner` prints every non-empty status key (`aop_page.py:734-738`), and the licence notice names the contact (`backend/export/licence.py:101, 115`). The AOP page therefore shows the contact in the "OECD Information and Status" table (`aop_page.py:896-899`) and "Point of contact: Not completed" in its own section (`aop_page.py:858-859, 895`). A personal name already leaves in the export, and the wiki licence sits under an OECD heading. The contract records the four fields as not held (`ker_workspace_contract.md:33`). The fix is one home for the contact, the licence and the contact kept out of the OECD table, and the decision on names in exports taken now. Readers for the ingested values exist (`backend/sources/aopwiki/dropped_fields.py:114-140`). The development strategy is AOP-Wiki free text, so the structure-only rule bars copying it from the snapshot and only an author-entered value is possible. The people fields are names, and the release rules strip personal names, so carrying them needs an owner decision. Stage 7 for the missing fields; the duplicate contact and the decision on names belong to stage 2.
- **G-2 Evidence for chemical initiation has no data source.** The KE page adds the section for every molecular initiating event and always leaves it empty (`backend/synthesis/ke_page.py:105-107`); no KE topic produces it (no match for "initiation" in `backend/assessment/ke_topics.py`). Every MIE page therefore shows "Not completed" there. The section applies to molecular initiating events only, and filling it conflicts with K2 (stressors are not a search key), so the fix is a deliberate exception to K2. Stage 7.
- **G-3 Stressor order is not stored.** `AopStressor` holds id, name and description only (`backend/models/aop.py:112-116`), and the AOP page lists stressors in record order (`aop_page.py:741-744`). Nothing records the order the AOP declares or whether a stressor is prototypical by the Handbook's qualification (K1). The prototypical half repeats K1; the order is a round-trip fidelity question against the XML order, and no Handbook requirement on stressor order is known (to verify). This line is a restatement of K1 and is counted with it. Stage 7.
- **G-4 The AOP export says Ponder does not draw the pathway.** The Graphical Representation section reads that Ponder does not draw the pathway (`aop_page.py:891-894`, Markdown `aop_page.py:969`), while the AOP workspace draws it (`frontend/src/components/aop/AopPathway.tsx`). The sentence should say that the export carries no figure. The Network section is always "Not completed" (`aop_page.py:878`). Stage 4.
- **G-5 KER and AOP exports lost their provenance sidecars.** The workspace ZIP holds four files, or three when no PDF engine is available and `report.pdf` is dropped (`workspace_export.py:103-126`). The PROV-O graph of an evaluation is reachable only for a key event (`GET /ke-eval/{id}/prov.jsonld`, `backend/api/ke_routes.py:319-321`; `build_prov_jsonld` has no other caller in `backend`). `export_names.py:115-118` still lists a `prov` export kind for KER and AOP that no route serves, and PROV-O mappings of catalogue rows exist elsewhere (`backend/catalogue/methods.py:493`, `backend/store/methods_db.py:228`). The provenance block in the report text remains; the machine-readable PROV, the origins table and the manifest no longer travel with a KER or AOP. Stage 3.
- **G-6 The AOP XML builder is connected to nothing.** `build_aop_xml` and `export_aop_to_file` (`aop_page.py:170, 521`) have no caller in `backend/api` since `GET /aop/{id}/aopwiki.zip` was removed. The KER XML stays reachable at `GET /evaluation/{eval_id}/xml` (`app.py:2800`). Section 7.2 gains one entry. Stage 4.
- **G-7 Reviewer references reach the rating prompts without span verification.** At reassessment each override or added reference is resolved and its citation, access level and up to 800 characters of abstract go into the prompts (`backend/assessment/reviewer_refs.py:115-175`); the papers are not run through statement extraction (`ker_workspace_contract.md:44`). The methodology note still says that all claims are grounded in verbatim passages (`report.py:510-513`). Either the note names this exception or the references pass through the statement gate. Stage 4.
- **G-8 The uncertainty proposal is not acted on.** `REPORT_uncertainty_in_ker_and_aop_assessment.md` recommends dropping the mandatory uncertainties field on structural sections and separating assessment-process limits from biological uncertainty. Nothing is implemented, so structural sections still carry forced uncertainty text. It bears on W21 (risk of bias as a count-based statement) and W22 (publication bias deferred). Stage 4, after the owner decides.

### Corrections made on review, 2026-12-21

The status section above and the checklist were read again by two reviewers: one checked every cited line and count against the code at `c17a7e0`, the other compared the gaps with the Handbooks and FAIR from knowledge of them. The second reviewer had no web access, so every statement below about what a Handbook, Becker 2015 or FAIR says is unverified until it is checked against the source. The code findings come from reading the source; nothing was run. The corrections already applied above concern the counts, the line pointers, the sharing switch, N1, N2, F2, the Bradford Hill wording, G-1, G-2, G-3, G-5, G-6 and the order of the top five. The rest:

- **Line pointers.** `export_aop_to_file` is at `aop_page.py:521`, not 519. The N2 reader is `backend/sources/aopwiki/graded_reference.py:33-35`. `features.ts:51-85` mixes built, shell and blocked rows; the stale ones are the shell rows at 58-59 and 72-85, and the row at 82-85 still names the retired `/aop/{id}/aopwiki.zip`. E4 should read "no export renders the study-record table": the records are also read in `assessor.py`, `export_fitness.py` and `topic_engine.py`.
- **H3 Domain of applicability, re-rated WEAK.** The AOP export's "Life Stage, Taxonomic and Sex Applicability" table is the union of the terms the key events declare, with no evidence call (`aop_page.py:747-766`). The Handbook's narrowing rule limits the AOP domain to what the whole pathway supports, and that rule exists only in the topic notes (`aop_topics.py:94-104`). The table should render the narrowed domain, or be labelled as the terms declared by any key event.
- **FA-14 Licence, re-rated WEAK.** FAIR R1.1 asks for a clear and accessible licence, and an open one is not required. The failure is the contradiction between `NOASSERTION` in the release and metadata files and the reserved-rights attribution module. FA-30, the missing share-alike notice, stays high and stays at stage 2. The statement that reserved AOPs convert to share-alike from 30 April 2026 needs a primary source before the licence decision rests on it.
- **M4 Endorsement and what it means.** The body row says the AOP export omits the OECD status. The XML builder still omits it (`aop_page.py:225-227`), but the HTML and Markdown page now prints the status table (`aop_page.py:896-899`).
- **Checklist items out of the Handbook's scope.** W11 (human relevance in the WHO/IPCS sense) and W13 (an independent-manipulation field on each rated KER axis) are Ponder's own additions. Essentiality, where the Handbook keeps manipulation evidence, is assessed once per AOP, so W13 should feed the KER narrative and the AOP-level essentiality evidence and never the rating of a relationship. M2 is a step in the OECD programme for AOPs on its work plan, so a third-party tool cannot pass or fail it; Ponder's self-check stays its own, and "Coaches" on a Ponder draft that is not on the work plan should read "not applicable".
- **To verify against the Handbook text.** J4 and W2 (whether an essentiality call is allowed for each key event, which decides whether the test forbidding a per-key-event confidence column enforces the right rule); whether "Considerations for Potential Applications", which the AOP page renders (`aop_page.py:908-910`), needs its own checklist item; the AOP short-name limit of 90 and the 2.8 descriptor wording behind E8, I5 and J4; and the XSD 2.7.0 date.

### The five open items that matter most now

Ordered by the order of work in `.claude/agent-team/WORKFLOW.md`.

1. **Stage 1. No backend tests in CI** (`.github/workflows/ci.yml:3-4`). Until the suite runs on every push, each status in this section is a reading.
2. **Stage 2. Licence and attribution of what leaves Ponder** (FA-14, FA-30, FAIR4RS). `start.sh` switches sharing on and a project export now holds every item, so more content leaves with `NOASSERTION` (`backend/export/release.py:29`) and with no share-alike notice in the release deposit.
3. **Stage 3. Traceability of an export to its edition and provenance** (N1, G-5, FA-28). No artefact records the edition the AOP was developed under or the edition of the rubric Ponder applied, and the KER and AOP exports lost their PROV-O graph.
4. **Stage 4. What the model is told and what the text says** (E8 with I5 and J4, then Bradford Hill wording, F2, Svingen, G-4, G-7). E8 comes first because it changes ratings: the empirical-support descriptors drop the qualifier that 2.8 attaches to the stressors, so the evidential bar given to the model is wider than the current edition sets. The rest are wording and citations, all small; together they decide whether a reviewer can trust the methods section.
5. **Stage 6. The gold-standard comparison and mediation** (W28, W13). Still the two largest scientific gaps, and still unmeasured.

## Method and evidence base

### Marks used for every reference

Each reference in this report keeps the verification mark that its research part gave it.

- **V**: read in the session that produced the part, either the full text, the bibliographic record or the abstract. The part states which.
- **S**: seen only as a search-result line, a registry summary or a record without an abstract.
- **U**: not retrieved; the identifier is second-hand (copied from a Ponder file) or taken from a reference list.

A V mark on an abstract-only reading supports bibliographic claims and the abstract's content. It does not support claims about what the full paper argues.

### What was retrieved

- **Part 01** fetched Handbook 2.8 (released 12 March 2026, `https://aopwiki.org/handbooks/6`), the Handbook archive, the AOP-Wiki review and endorsement page, the release notes (releases 2.9 and earlier), the downloads page and the governance page on 2026-12-17. It read Song et al. 2026 in full text through Europe PMC and three further papers at abstract level. It ran a mechanical, Unicode-normalised substring comparison of every rating-descriptor constant in `backend/assessment/prompts.py` against the Handbook text. The Handbook items are therefore the most reliable part of this report.
- **Parts 05 and 06** retrieved records and abstracts through the Europe PMC REST API and read the full text of Mortensen et al. 2025 (the FAIR AOP roadmap) in two segments covering all but its final 2,392 characters and its Tables 2 and 3. Page summaries of several AOP-Wiki pages came through a summarising fetch tool and are second-hand reads.
- **Parts 02 and 03** read code and repository documents only. Their literature statements were copied from Ponder files and were corrected by parts 05 and 06 where those parts could check them.
- **Part 04** read module docstrings, schema definitions, route decorators and test file names.

### What was read only from code

Every Ponder status in this report is a reading of source, documents and test names. No research agent ran the backend test suite, built the frontend, ran an assessment, called a provider or opened a database file. The assembly of this report also ran no test. "Tested" in part 04 means that a test file for the area exists. A status that depends on behaviour at run time is described as such where it appears.

### What could not be retrieved

Appendix F lists the gaps in full. The most material ones:

- The Guidance Document ENV/JM/MONO(2013)6, OECD Series No. 344 and ENV/JM/MONO(2016)12 were not retrieved. Requirements attributed to them rest on the Handbook and the AOP-Wiki review page that summarise them.
- The wording of the FAIR Guiding Principles and the FAIR principles for research software was not read; only abstracts and bibliographic records were.
- The AOP Ontology repository, licence terms for AOP-Wiki RDF data, AOP-DB, AOPXplorer, OHT 201 and ToxTemp, and the identifiers.org registry prefixes were not retrieved.
- The content of Hill et al. 2026 (PMC13546805) is a high-throughput screening reporting paper at abstract level, so it is not used as an AOP FAIR source.
- Papers on stance and entailment validation, and the arXiv items recorded in Ponder's statement-engine plan, were not retrieved.

### Standing rule on AOP-Wiki text

Ponder's own rule bars reuse of AOP-Wiki free text. This report paraphrases every Handbook requirement and quotes no AOP-Wiki wording. Where a Ponder constant differs from the Handbook, the report names the differing word or element without reproducing either text.

### Status vocabulary

HANDLES WELL: the requirement is met and the implementation is better than a minimum pass. IMPLEMENTED: met. WEAK: partly met, or met in a way a reader could misread. MISSING: not met. NOT APPLICABLE: with a stated reason. Sizes: small (days), medium (weeks), large (months, or a decision outside engineering).

## 1. What Ponder handles well

Fifty-four items are rated HANDLES WELL across the three comparisons. They fall into eight themes. Item identifiers refer to Appendices A to C; paths are relative to the repository root.

### 1.1 Pathway structure and the one-place rule for the overall assessment

Ponder implements the Handbook's structural rules as checks on a pathway rather than as advice.

- **Branching as reachability (A4).** Several initiating events are an error only when what they reach has an empty intersection, and several outcomes only when they share no ancestor. That is the Handbook's own line between a concurrent branch and two pathways on one page (`backend/assessment/aop_structure_rules.py:204-225`).
- **Stranded events (A6).** The rule walks forward from initiating events and backward from outcomes and names every stranded event at once (`aop_structure_rules.py:189-201`).
- **Non-adjacent relationships and adjacency (A7, C7, O3).** Adjacency is a field on the relationship link, exported as the schema's detail level, drawn as a dash pattern and stated by the pathway component to mean adjacency and nothing else. The reader raises on a missing adjacency value instead of defaulting (`backend/synthesis/xml_builder.py:120`, `frontend/src/components/aop/AopPathway.tsx:186-188, 795-800`).
- **Tables and network view (A8).** The AOP document carries the event and relationship tables, and the interface network graph encodes the confidence call and adjacency. Ponder uses colour where the wiki uses arrow width; both are labelled.
- **One overall assessment (A12, F5).** Exactly one AOP topic is rated (essentiality), and the pathway-level weight of evidence is an unrated synthesis. The payload says so and an interface test asserts that no pathway-wide value appears in the rendered page (`backend/assessment/aop_topics.py:8-22`, `frontend/src/components/aop/HandbookAssessment.tsx:11-21`).
- **Level of biological organisation (B3).** The enumeration is the schema's and cannot be extended, the level is required, and an inferred level is marked as inferred.

### 1.2 Key event and relationship content

- **Modularity (B5, L2, W14).** A lint of five rules maps four of them one for one onto the Handbook's prohibitions: naming other events, treating the initiating-event or outcome role as a property of the event, framing around a stressor, and stating a threshold. A fifth rule keeps relationship text inside its pair. An unanswered flag blocks the Ponder sign-off (`backend/assessment/modularity_lint.py:39-78, 186-205`).
- **Grounded drafting (B5, B6, B7).** A drafted sentence without a verified span is refused at the save path. Regulatory standing of a method and the evidence call beside a domain term are human-only fields that no model may write (`backend/assessment/ke_topics.py:104-140`).
- **Reuse before creation (B11).** The pinned snapshot is searched before a manually entered event is accepted, and the docstring states the cost of re-typing an existing event (`backend/api/app.py:869-897`).
- **Relationship title and pair (C1).** The title form is checked, and a title that names a different pair than the one linked raises a warning (`aop_structure_rules.py:254-285`).

### 1.3 Weight-of-evidence method

- **The three rated axes and the unrated uncertainties synthesis (E1, F1).** The registry has exactly the Handbook's shape. Each rated axis carries a level, a narrative, an uncertainties field and its own abstention kinds, with sticky human overrides bound to the signed-in user (`backend/assessment/topics.py:110-181`, `backend/assessment/rating_vote.py`).
- **Applicability descriptors (C3, C4, B7).** The relationship-level applicability cells and the three conservation considerations are exact against Handbook 2.8, confirmed mechanically. C4 is the one descriptor group whose verbatim claim survives checking against the edition the file declares (`backend/assessment/prompts.py:157-216`).
- **Concordance reasoning (E3, W3 and W4).** Per-group concordance reasoning keeps in-domain and out-of-domain studies apart, so an out-of-domain study is not scored as a violation. Temporal concordance records a separate "not resolvable by the sampling" value (`backend/assessment/domain_scope.py:1-27`).
- **Pathway concordance table (F4).** `build_table6` lifts dose, time and incidence verbatim from study records with the grounding span, computes and converts nothing, and a test asserts that every emitted value is present in the records (`backend/synthesis/aop_tables.py:193-318`).
- **Uncertainties and the regulatory-impact filter (G2, G3, W6).** The filter is reproduced and a list of excluded low-impact uncertainties is shown, so a reader can see that the filter was applied. The essentiality object requires an uncertainties field with a data-derived floor. Absence of evidence has three distinct sentences (no corpus, no query attributed to the axis, queries issued with nothing grounded), which makes an empty result readable (`backend/assessment/verdict_engine.py:617-639`).
- **No arithmetic (W8 and W9).** There is no formula and no count-based grade. The one count anchor publishes a count without a grade, an unparseable reply abstains, and a test module asserts that an unparseable reply never rates. The refusal to aggregate a pathway grade is argued in the source (`verdict_engine.py:1-8, 420-460`, `aop_topics.py:117-128`).
- **Quantitative understanding and modulating factors (I1, I8).** The axis has a retrieval pass of its own built from the objects the Annex 2 descriptors are defined over. Pathway-level modulating factors merge one factor reported by two relationships into a single row naming both (`topics.py:153-180`, `aop_tables.py:319-379`).
- **Domain at pathway level (H2, H3).** The narrowing rule appears in the topic notes and the synthesis prompt.

### 1.4 Evidence collection and traceability

- **Evidence collection strategy (D1).** The narrative emits search terms, source and open-access boundary, date window, the query as issued to Europe PMC per search arm, flow counts, statements reused from the bank, and the tools used (`backend/assessment/topic_engine.py:1024-1120`).
- **PRISMA accounting (W20).** `docs/PRISMA.md` refuses the label "systematic review", records identified, filtered, retrieved and grounded counts, forbids a funnel that grows on save, and documents a corrected reporting error in which 96.6 percent of the funnel had been labelled as excluded by eligibility criteria when the records were never downloaded.
- **Citation traceability (W25, FAIR 31).** Citations are restricted to the closed set of papers with a grounding statement in that topic, with separate handling for nested, methodology and unsupported citations (`backend/assessment/citation_guard.py:1-29`). Wherever a quote is cut, the release carries the PMCID, Europe PMC link, section, paragraph, offsets and a hash of the full quote.
- **Reproducibility (W26, FAIR 13, 16).** The run records its configuration and every departure from it, prints every model-facing instruction into the methods section, pins the corpus by per-paper hash, and writes export file names from record content time (`backend/assessment/run_provenance.py`, `prompt_registry.py`).

### 1.5 Identifiers and machine readability

- **Identifiers (A1, L1, FAIR 19).** Four identity kinds are kept apart by construction: a bare wiki number for an ingested entity and `PK`, `PR` and `PA` codes for Ponder-minted ones. An identifier is never a function of a title, retired identifiers are never reissued, and exports mark non-wiki entities with an `x` so a reader cannot take them for wiki accessions (`backend/store/entity_ids.py:1-28`, `docs/EXPORTS.md`). One module owns every source URL and a test fails on a new mention of the wiki host elsewhere (`backend/sources/aopwiki/links.py`).
- **Structured and free text (L4).** The export is schema-validated, every field carries an origin entry (wiki-read, model-produced, system-produced), and a field with no origin rule is logged and classified as system output instead of passing silently (`xml_builder.py:189-200`).
- **Round trip with the wiki exchange format (FAIR 26).** XML proposal bundles with `status="proposal"`, the licence element filled from the AOP's real value, and an explicit `Not Specified` for unassessed relationships.
- **Versioning and living documents (N5, FAIR 27).** Every record carries a version, a staleness flag, a reassessment route and per-row provenance of the evaluation identifier and version behind each table row; an AOP never silently upgrades the version of a key event it uses.

### 1.6 Licensing, attribution and the authority boundary

- **Licence reading (P1, P3, FAIR 15, 29).** `backend/export/licence.py` reads each AOP's own licence value from the snapshot and refuses to write a blanket reservation. For a reserved AOP it names that AOP's own point of contact, never Ponder's address. `attribution.py` refuses an export that claims a licence incompatible with share-alike on wiki-derived content, and quotes from papers outside CC0, public domain and CC BY are cut to 240 characters.
- **Endorsement boundary (M4, W29).** The AOP export omits the OECD status deliberately. Every export carries one independence statement imported by all four renderers, and a test asserts that "endorsed", "reviewed", "approved" and "validated" appear only inside quoted wiki values or qualified with "in Ponder" (`backend/synthesis/policy_text.py`, `tests/unit/test_independence_statement.py`).

### 1.7 Access, privacy and release safety

The release export keeps only records whose effective visibility is public, removes every user identifier, name, e-mail and ORCID iD, and aborts on a hit (`backend/export/release.py`). Project membership, default-deny route policy and per-project rights meet the access-control intent of the Handbook's author tiers (FAIR 8; Handbook M1 is not applicable to a separate platform).

### 1.8 Reliability, measurement discipline and review design

Four patterns recur in the weight-of-evidence part and belong to Ponder's strengths even where the measurement is still pending.

- Measurement instruments are committed before results, with baselines set to a named blank that a checker refuses to evaluate against (`docs/benchmark/RATING_REPRODUCIBILITY_PROTOCOL.md`).
- Reviewers are non-mutating: they return findings and write only a mark, because a reviewer that deletes evidence is a second extractor with no grounding contract (`backend/assessment/reviewers.py:1-25`).
- The disconfirming-search obligation is discharged by spending a budget and not by finding anything, which makes "no counter-evidence found" a readable statement (`backend/assessment/assessor.py:643-659`).
- A dedicated counter-intent Europe PMC pass, with stance recorded as three values and a blind second reading of contradictions and null results, now exists (`backend/retrieval/counter_search.py`, `stance_check.py`).

## 2. What Ponder implements

Forty-nine items are rated IMPLEMENTED: the requirement is met and the implementation is adequate, with the residues noted below.

### 2.1 Handbook items

| Item | What is met | Note |
|---|---|---|
| A2 | Title template checked, with a warning when no joiner form is present | The distinguishing-key-event clause and the unknown-initiating-event labelling are editorial and not checked |
| A5 | Level required on every key event; adverse outcome below organ level is an error | No place to record the rationale for the chosen resolution (see A10) |
| B2 | Key event short name limit of 80 characters enforced | Matches the Handbook |
| B4 | Components are a structured lookup of term identifiers from a pinned vocabulary | The 2.8 refinements (required action term, duplicate-combination warning) were not verified |
| B8 | The page prints every field that holds a value with its policy label | The relationship counterpart is never written (see C5) |
| B9 | Regulatory significance is human-only and never drafted | The "this is not an adverse outcome" statement for other events is not enforced |
| B10 | References assembled from admitted spans only | Style conformance is item P5 |
| C2 | The AOPs that reference a relationship are fetched from the snapshot | |
| C6 | Relationship description is a prose topic with the outside-the-pair lint | |
| C8 | One citation helper for every surface, with a guard against methodology citations in the evidence list | |
| E7 | Plausibility descriptors checked mechanically | High differs by hyphenation and Low by a cross-reference elision and a full stop, both declared in the file |
| F3 | Non-adjacent relationships reach the pathway tables and view | The bridging argument is left to the narrative prompt, as in the Handbook |
| G4 | Cross-taxa inconsistency requested; out-of-domain studies not read as contradictions | |
| H1, H4 | Key event domain terms may be drafted, calls are human-only; empirical and plausible domains distinguished by prompt and by tagging | Not a structured field of its own, which matches the Handbook |
| I2, I3 | Response-response and time-scale are prose topics exported as schema children | |
| I5 | Annex 2 descriptors: Moderate and Low exact, High differs by one verb spelling | The dependency structure is a correct reading of the section |
| I6 | Pathway-level quantitative review built from the relationships' own results | |
| J2 | Manipulation vocabulary is the Handbook's own; evidence items carry absent-data and discordance flags | |
| J4 | One confidence level, one rationale and the footnote that makes the single rationale a rule | The Moderate bullet carries an elision marker, and the provenance string names editions 2.5 and 2.7 |
| K2 | Ponder does not make a relationship stressor-specific; stressors are not a search key | |
| K3 | Stressor names resolve against a pinned ChEBI subset by label; an unresolved name is stored as unmapped | No resolver for non-chemical stressors; no route or interface caller (part 04) |
| L3 | A fork declares what it proposes to revise and from which snapshot | The duty not to reduce applicability of a shared event falls to the person who submits |
| M5 | Ponder snapshots are content-hashed, immutable, pin relationship versions and wiki release, and are labelled as not AOP-KB snapshots | The rubric edition string carries no version (N1) |
| N3, N4 | OECD project number and date modified ingested and exported | |
| O1, O2 | Pathway view with lanes, exports to SVG; search-before-create implemented | No field for an author-uploaded diagram |
| P2, P4 | Wiki-derived content treated as share-alike; open-for-adoption carried through | |

### 2.2 FAIR items

| Item | What is met | Note |
|---|---|---|
| FA-1 | One identifier scheme, with local id, URN and deterministic GUID, allocated atomically | The URN is not a registered namespace and does not resolve; two instances that both mint the same code collide on the URN unless an instance namespace is set, and the setter has no caller |
| FA-3 | PROV record names the record, snapshot entity, run activity and each artefact with hash and size | The record carries two identifiers for one assessment in different artefacts |
| FA-7 | HTTP over TLS and open formats only | |
| FA-12 | Observations point at the measured key event by identifiers.org IRI; statements carry PMCID, offsets and quote hash | Absent from any RDF form of the assessment |
| FA-17 | Wiki XML proposals validated against the pinned schema; SHACL shapes adapted with upstream digests pinned | The SHACL check is a Ponder subset implementation and the RO-Crate check is a minimal checker; reference validators are not dependencies |
| FA-21 | Key event components loaded and expanded to IRIs through a pinned prefix table; closure table for parent-term search | Pinned local subsets; 978 of 3,379 rows have no object term; annotation is not in any AOP or KER assessment output |
| FA-23 | SKOS schemes generated from one vocabulary module into enums, prompts, context and shapes | Namespace not published (FA-11) |
| FA-36 | Stressor names resolve against ChEBI with CAS and DTXSID cross-references from the pinned RDF release | UniProt and Entrez are not used (roadmap item) |
| FA-37 | Duplicate-key-event report and obsolete-term report exist | Automatic re-annotation withheld pending an owner decision; the duplicate report was run on a three-row fixture |

### 2.3 Weight-of-evidence items

| Item | What is met | Note |
|---|---|---|
| W2 | Essentiality evidence per key event, one call over all of it | Not demonstrated on a run in anything read; the AOP-layer test module has 34 tests that were not executed |
| W3, W4 | Dose and temporal concordance asked per study; the Handbook's counting unit published without a grade | The three concordance fields are free text, with no unit or value held in a checkable form |
| W7 | Quantitative understanding has its own axis and retrieval pass | |
| W10 | Applicability topics, pathway narrowing, deterministic in-domain tagger | |
| W15 | Adjacency mandatory; twelve-level ladder | |
| W18 | Deterministic detector of an equation, a named point estimate or a measured lag | No census over stored evaluations yet |
| W19 | Methods catalogue built through phase 5, seeded from the Methods2AOP fields | First real-model extraction still to run |
| W27 | Reproducibility protocol committed before any result, with a measured pilot (modal reproduction 17 of 20 and 18 of 20 on two axes over four relationships) | The campaign has not been run, so IMPLEMENTED and not HANDLES WELL |

## 3. What is still weak

Forty-five items are rated WEAK. Each block gives the gap, the evidence in the code, why it matters against a named source, the improvement strategy and a size. Related items are grouped. Handbook and weight-of-evidence items cite the Handbook 2.8 retrieved for part 01 unless another source is named.

### 3.1 Edition, wording and attribution

These items concern whether a reader can trust the statement that Ponder follows a given edition of the Handbook. They are small to fix and carry the highest reputational value.

**N1. The Handbook edition is not recorded.** The export writes the Handbook version field as a constant with no version (`backend/synthesis/aop_page.py:222`), and the snapshot store's rubric edition constant carries none (`backend/store/ponder_snapshots.py:54`). The prompt library names version 2.8, while two of its constant groups match no 2.8 cell (E8 and I5). *Why it matters:* Handbook section 1 records the version current at creation and holds authors to that version or a newer one. The field is the natural answer to which edition a rating was made under, and it is the one field carrying no answer. *Strategy:* fix one edition as normative, put its version in both constants and in the methodology note, and derive the string from a sources map and not from a literal. *Size:* small. Highest value of the small items.

**E8. Empirical-support descriptors and defining questions match no single location in Handbook 2.8.** The mechanical comparison found all three descriptor cells divergent: 2.8 qualifies the stressors in each cell with a word that is itself a defined AOP-Wiki term, and Ponder's constants omit it, so the evidential bar given to the model is wider than the current edition sets. The defining questions blend the Annex 1 cell and the Section 4 prose with four edits, under a docstring that declares every guiding question verbatim (`prompts.py:65-70, 80-100`). The footnote behaviour (quantitative subtopics run first and feed the empirical prompt) is implemented well. *Why it matters:* the community road map for AI-assisted development recommends prompts aligned to the Handbook (Song et al. 2026), and the alignment claim has to be true character for character to be defensible. *Strategy:* correct the three cells and the questions against one declared edition, add the committed source fixture that the roadmap already asks for, and add a sources map naming an edition per constant. *Size:* small, with a fixture test.

**I5 and J4 residues.** The quantitative-understanding High cell differs by the spelling of one verb (British form in 2.8, American in the constant). The essentiality Moderate bullet carries an elision marker where 2.8 gives the bracketed worked example in full, and the provenance string names editions 2.5 and 2.7 (`backend/assessment/essentiality.py:63-134`). *Strategy:* restore the example, update the provenance string, and copy the essentiality module's provenance pattern (what was checked, when, and what was elided) to the other constant blocks. *Size:* small.

**F2. Methodology note misattributes the rubric and the rank order.** `backend/synthesis/report.py:648` attributes the AOP framework to a 2015 journal paper, `:661` attributes the rubric to that paper's Table 1 although the descriptors are the Handbook's own, and `:676` attributes the most-influential-consideration claim to the same paper where Handbook section 4 attributes it to Meek and colleagues. The three-way order that places empirical support below plausibility and essentiality is stated nowhere. The order itself is implemented in the roll-up (`backend/assessment/verdict_engine.py:466-476, 924-933`). *Why it matters:* a reviewer checking the fidelity claim is told by Ponder's own methods section that the rubric is not the Handbook's. *Strategy:* rewrite the three sentences from the sources map, and keep the 2015 paper as a separate attribution for the matrix indicator, which it supports (Becker et al. 2015, V abstract). *Size:* small.

**G1. Faithful uncertainty content filed at the wrong address.** The four classes in `prompts.py:931-949` decompose the Handbook section closely, including the assay-sensitivity case. The section address is wrong at six sites (`prompts.py:931, 951, 954, 969, 997, 999` and `topics.py:131`), one of which cites a numbering found in no Handbook edition, and `topics.py:131` also claims an Annex 1 item that does not cover uncertainties. The module that reasons about the section already uses the correct letter, so the files contradict one another. *Strategy:* one search and replace plus the registry string, and a test that every section string in the registry is one the Handbook defines. *Size:* small.

**I7. Modulating-factor rows are flattened and mislabelled.** The topic produces rows of factor, details and effect, and the registry files it under the quantitative-understanding section letter with the reclassification argued in a comment. The reasoning is sound and the label overwrites a checkable citation; the dependency is already carried by `depends_on`. The export collapses the rows into one string (`xml_builder.py:220-236`), and the four effect kinds the Handbook names (magnitude, probability, onset delay, sensitivity) are enumerated nowhere. *Strategy:* restore the section string, keep the dependency, render rows as a table in both pages, and name the four effect kinds in the prompt. *Size:* small.

**A3. AOP short-name limit is 120, the Handbook gives 90.** `aop_structure_rules.py:53-54`. The violation message quotes the constant, so an author is told the wrong number. The key event limit of 80 is correct. *Strategy:* change the constant, message and test. *Size:* small.

**N2. OECD status handling.** The record keeps the three development-status tags separately, which is right, but the snapshot reader still falls back across status, project number and a generic status into one listing value (`backend/sources/aopwiki/native_json.py:295`), and a documentation page prints that value under a heading that names the OECD (`app.py:2801`). The vocabulary in `graded_reference.py:33-35` defines only the endorsed and under-review strings, while 2.8 and the review page name the group (ESCA) whose approval is tracked. *Strategy:* stop the fallback, name the column for what it holds, and define the four current status values in one place. *Size:* small.

**P5. Reference formatting.** Citations come from one helper and no claim of OECD Style Guide conformance is made or checked. *Strategy:* state in the methodology note which format the list uses, or implement the style. *Size:* small.

### 3.2 Built and tested, connected to nothing

**A9, A10, A11 and K1: the AOP completion module.** `backend/agent/aop_completion.py` holds the 200 to 400 word abstract rule and the check that an abstract may not state a confidence call the record does not hold (lines 55 to 110), the Context-versus-Strategy field policy (lines 43 to 44), and the prototypical-stressor qualification that admits a chemical only with grounded responses at two or more events beyond the initiating event (lines 259 to 316). A search across `backend/` and `frontend/src` finds the module only in `tests/unit/test_aop_completion.py`. Readers for the ingested development strategy (132 AOPs in the pinned snapshot carry one), authors, point of contact, contributors and coaches exist (`backend/sources/aopwiki/dropped_fields.py:114-140`), but no model field carries them and the export writes a placeholder, except for a Ponder-authored AOP, which names its author (`aop_page.py:204-212`). The stressor topic is also flagged as non-Handbook although the field belongs to Handbook section 1. *Why it matters:* the wiki added development strategy fields and a coaches section to the snapshot template in release 2.8, which makes these expected content on a reviewed artefact. The rules run in the test suite and never in the product. *Strategy:* wire `check_abstract` and `write_aop_field` into the authoring and save paths; add Context and Strategy to `AopEvaluationRecord` and render them after the abstract, drafting only the Strategy half; carry authors, point of contact, contributors and coaches as human-only fields; call the stressor qualification in the AOP run and correct the flag. *Size:* medium. It closes four items at once.

**I4 and O4. The feedback-loop marker can only be true in a test.** The pathway component draws a marker, legend entry and accessible description from a link field named `feedback_loop`. The field exists in the frontend type and adapter (`frontend/src/aop/types.ts:145`, `frontend/src/aop/api.ts:69`) and, per part 01, in no backend route or payload that sets it from an assessment. Handbook section 3 recommends annotating the diagram where a feedback loop is involved. *Strategy:* set the flag on the relationship link from the feedback-loops topic result. *Size:* small.

### 3.3 Evidence that exists and is not rendered

**E4. The empirical evidence table reaches the console and no export.** Every column of the Handbook's example table exists as a field on `StudyEvidenceRecord`, each with a verified span, and the records reach `frontend/src/components/StudyRecordTable.tsx` and the pathway concordance table (`aop_tables.build_table6`). No relationship-level export renders them; `study_records` appears in `backend/synthesis` only at `aop_tables.py:246`. *Strategy:* render the table in the Markdown and AOP-Wiki-format pages with the Handbook's seven columns in order, with Ponder's extra fields appended and marked as additions. *Size:* medium.

**E5. The three concordance subsections do not exist on the page.** Dose, time and incidence are dimensions of one grid and of the pathway table, and `ker_page_order.py:12-28` has no entries for them. *Strategy:* three unrated subsections generated from the grid and the study records, with no rating of their own, as the Handbook requires. *Size:* small to medium.

**E9. A rationale cannot be followed to its statements in the document.** The per-topic rationale and the supporting and counter statement identifiers reach the vendor-specific XML block and the API payload (`xml_builder.py:395-398`), and neither the Markdown nor the wiki-format page renders the identifiers. *Strategy:* render the identifiers beside each rationale. *Size:* small.

**J3. The essentiality table has the wrong columns.** The rendered table shows event, study type, what was manipulated and the observed impact (`aop_page.py:630-640, 935-945`), where the Handbook table has four evidence-class columns (direct, indirect, absent, contradictory). The data for those columns already reaches the XML as attributes (`aop_page.py:479-481`). The absence of a confidence column is correct and enforced by test. *Strategy:* render the four classes as columns with the present columns as detail. *Size:* small.

### 3.4 Evidence collection strategy elements (D2 to D6)

The strategy narrative is strong where Ponder searches (D1) and silent on the Handbook elements Ponder deliberately does not perform. A reviewer reading the page cannot tell an absent element from an overlooked one, and `docs/PRISMA.md` states the absences plainly but does not travel with an export.

- **D2 Screening.** There is no screening step, by documented decision (`docs/PRISMA.md:30-45, 129`). One line naming the absent element and the reason.
- **D3 Study quality.** `backend/assessment/paper_design.py:1-19` records a closed design code with the evidencing sentence and computes no score. One sentence naming the design-code summary as what is recorded in place of an appraisal instrument (see also W21).
- **D4 Data extraction strategy.** *Partly closed by 2026-12-21 (status update).* The extraction pipeline (statement gate, span canonicalisation, study extractor) is described nowhere as this section's element. One paragraph generated from the run configuration already printed.
- **D5 Repository links.** *Partly closed by 2026-12-21 (status update).* Europe PMC is named, the export bundle is not. Name the bundle and the Europe PMC query URL per search arm.
- **D6 Alternatives to a literature search.** Ponder cannot run novel experiments or read unpublished data. Extend the open-access boundary statement to name those routes as not exercised.

*Why it matters:* Handbook section 3 lists these five elements as the evidence collection strategy and Ponder's design is better than most method sections on D1. *Size:* small for the five together.

### 3.5 Other Handbook items

**B1. Key event title form.** A title is a lookup and editing forks the entity, which is right for an ingested event. For an authored event nothing checks that the title names an object or process and a direction of change, and the modularity lint has no rule for it (`ke_topics.py:79-82`, `modularity_lint.py:29-35`). *Strategy:* one warning-level lint rule in the shape of the existing five. *Size:* small.

**E2. Biological plausibility is told that reviews are admissible and its corpus excludes them.** The prompt states that reviews and textbooks are appropriate for canonical knowledge and a test locks the sentence, but the retrieval layer removes review publication types from every query when the user asks for research articles only, with no exemption for this axis (`backend/retrieval/epmc.py:407-414`). Handbook section 3 accepts review articles and textbooks for canonical knowledge. *Strategy:* exempt the plausibility pass from the research-only filter, or state the contradiction on the page. *Size:* small.

**H5. Life-stage terms are assessed and never written to the XML.** Sex terms are canonicalised onto the schema vocabulary with unmappable terms logged and skipped, and taxonomy entries come from the snapshot because the schema attribute is a wiki identifier that a derived NCBI identifier cannot occupy. The life-stage table is assessed and has origin-map entries (`xml_builder.py:58-60`) but `_build_applicability` never writes it. *Strategy:* add the life-stage vocabulary and canonicaliser beside the sex one, write the element, and state in the export notes where the NCBI identifiers are. *Size:* medium.

**M3. Independent scientific review is not performed and the exports do not say so.** Ponder has two non-mutating reviewers (statement scope and rubric fidelity) and human statement validation bound to the signed-in caller (`backend/assessment/reviewers.py:1-26`). None of that is review independent of the development team under OECD Series No. 344, as described on the AOP-Wiki review page. *Strategy:* one declaration in every export naming the review elements that were not performed. *Size:* small. Anything beyond the declaration is a different project.

### 3.6 FAIR items

**The placeholder namespace (FA-6, FA-11, FA-22, FA-25, FA-28).** The JSON-LD namespace is `https://ponder.example.org/ns#` (`backend/export/jsonld.py:39`, repeated in `shapes.py:33` and in the RO-Crate root, `backend/export/catalogue_export.py:194-199`), the PROV context uses a different form (`ponder: urn:ponder:`, `backend/synthesis/export_bundle.py:356`), and Ponder-minted URNs have no resolver. The vocabulary terms are therefore not retrievable. AOP-O IRIs are checked against a pinned copy at one commit, and only key-event nodes are built into a graph. *Why it matters:* the FAIR AOP roadmap asks for persistent, resolvable, compact identifiers and for RDF modelled with RDFS and OWL (Mortensen et al. 2025, V full text). *Strategy:* register a stable base (a w3id.org redirect or a project domain), serve a content-negotiated record per identifier for public records, publish the vocabulary as SKOS and OWL files with a licence, and use one prefix throughout. *Size:* small to medium, after the owner decides the base. This one decision removes a cluster of WEAK ratings.

**Built and tested, reachable from no route (FA-10, FA-18, FA-25).** The catalogue JSON-LD and RO-Crate writers appear only in `catalogue_export.py` and the tests, and `catalogue_routes.py` exposes only a project CSV and an EMOD view. The identifiers.org mapping (`backend/export/identifiers_org.py`) is imported by the catalogue export only, so AOP and KER assessment outputs carry no resolvable IRI. The RO-Crate writer has a placeholder creator and licence fallback, and assessment bundles are plain ZIP files. *Strategy:* wire the writer to a route, add the IRI to the PROV record, release records and report header, verify the four registry prefixes, and wrap proposal bundles and release deposits in crates. *Size:* small, then medium.

**Descriptive metadata and schema (FA-2, FA-20).** Bundles and releases have a README, provenance files and a manifest with checksums, snapshot versions, models, prompt digest and commit. No dataset-level record (title, creator, abstract, subject, coverage, related identifiers) exists in DataCite or DCAT form, and the release schema is Ponder's own at version 1 with no published JSON Schema. Part 05 corrects the framing of FA-20: the roadmap does not ask for a schema for third-party assessment records. It asks for a standardised AOP reporting framework and programmatic reporting to the wiki under an OECD ESCA proposal on reporting standards (submitted 31 March 2025, V). *Strategy:* emit a DataCite-style block in the release manifest, publish a JSON Schema for the release files, and state the alignment path to the emerging OECD reporting standard. Creators need an owner decision because release rules strip personal names. *Size:* medium.

**Retired identifiers and the deposit (FA-9, FA-30).** A retired identifier explains itself inside the instance but tombstones travel in no export, so a deleted public assessment leaves no landing page. The release builder does not call `attribution_block`: its manifest declares no licence assertion and carries no share-alike notice, although released assessments embed AOP and key event content read from the wiki snapshot (`backend/export/release.py`). *Strategy:* write a tombstone file into each deposit and keep earlier deposits immutable; call `attribution_block(wiki_derived=True, wiki_release=...)` in the builder and write a NOTICE file. The second also constrains the licence choice at FA-14. *Size:* small.

**Provenance graph (FA-28).** The PROV graph has entities, one activity and a software agent. It lacks a role agent for the human reviewer (personal data are stripped by design, so a role is possible), revision links between versions of one assessment, `used` links for the corpus and model endpoints (held only as literals), and any PROV in the release deposit. *Size:* small, then medium.

**Quantitative findings are strings (FA-32).** Findings are typed response-response, threshold or time-scale, and the value is a string with no unit, ontology term or link to a measured quantity (`backend/models/evaluation.py:792`). The catalogue already stores performance units as UCUM with UO terms, which the relationship findings do not use. Ponder extracts quantitative information and does not build models, so the need is structured extraction that a modeller can reuse. The FAIR roadmap sources the need only for provenance and test-method links; the qAOP literature sources the rest (Paini et al. 2022, V abstract; Durnik et al. 2026, V abstract). *Strategy:* store value, unit (UCUM and UO), system or species (NCBITaxon) and the dose or time axis as separate fields, and include them in the release JSONL and the graph. *Size:* medium.

**Harmonised templates (FA-33).** Methods2AOP fields are seeded into the catalogue. The OHT 201 mapping rests on published descriptions because the OECD site was unreachable when it was done, its CAMERA half is unidentified, and ToxTemp is referenced nowhere. Part 05 supplied the identifiers (OHT 201: Carnesecchi et al. 2023; ToxTemp: Krebs et al. 2019; Methods2AOP journal article: Karmaus et al. 2025, all V abstract). *Strategy:* obtain the templates, write a field mapping table inside `docs/`, and test it. *Size:* medium.

**Research software (FAIR4RS).** Seven of 15 principles are WEAK and four are MISSING: no DOI, no registry or archive entry, no licence (`license: NOASSERTION` in three metadata files and no `LICENSE` file), no tagged releases, and the metadata files carry no identifier, ORCID iDs or dependency references. *Strategy:* choose a licence, add `LICENSE`, align the three metadata files, tag a release, connect the Zenodo integration, add the missing fields to `codemeta.json`, and validate `CITATION.cff` in CI. A quantitative route is FAIRsoft (Martin Del Pico et al. 2024, V abstract). *Size:* small after the licence decision.

### 3.7 Weight-of-evidence items

**W5. Incidence concordance reduces to a sentence.** The field exists and is asked for, and appears in the study table (`backend/assessment/study_extractor.py:400-402`). Nothing checks that the two measurements came from the same population, group sizes are stored as text, and no incidence figure is extracted. *Strategy:* give incidence the resolvability question that temporal concordance already has, and show it in the narrative (small). A structured incidence pair is medium and should wait for a real run of the statement engine's per-paper records.

**W12. No state means that the retrieved evidence argues against the relationship.** The counter-search pass, three-valued stance with six counter reasons, and blind second reading are strong. `_resolve_rated_topic` branches on the absence of supporting evidence (`verdict_engine.py:655`) and resolves to Not Specified whether there are zero counter statements or twelve. Counter evidence moves a published value only through the one-level downgrade on an unexplained inconsistency (`:571-573`). Named alternative causes are not extracted or rendered. The planned contradiction block has no backend (part 04, A28). *Why it matters:* Meek et al. 2014 present rank-ordered Bradford Hill considerations with tables of supporting and inconsistent evidence (V abstract), and the Handbook asks that inconsistencies be identified and their basis considered. *Strategy:* promote the empty-reason sentences to an `evidence_state` value set that includes a counter-only state (small); add an out-of-band contradiction block with its own line in each renderer and never as a Handbook rating value (medium); render named alternative causes with their statement identifiers (medium).

**W22. Reporting and publication bias has a denominator and no assessment.** `backend/retrieval/pubmed_coverage.py` records how many records the question reaches next to how many Ponder grounded in, and `docs/PRISMA.md:141` correctly marks the item not met. Open-access reachability correlates with funder, discipline, country and era, and nothing measures the direction. *Strategy:* state the coverage fraction and the unmeasured direction of bias in every report (small); report the fraction by publication year and study system (medium).

**W23. No dual independent screening or extraction.** *Partly closed by 2026-12-21 (status update).* Screening was removed by documented decision and extraction is one pass per paper. Four partial analogues exist: four-tier span verification, the entailment check, the blind stance recheck and the two non-mutating reviewers. The entailment check, scope exclusion and claim auto-merge are log-only or off until measured against human labels. A reader today reads output whose automated second readings are recorded and inert. *Why it matters:* the LLM extraction literature finds omissions to be the dominant error and contradiction handling the weakest task (Fan et al. 2026, Taffache 2026, Kokkas et al. 2026, all V abstract). *Strategy:* show per axis the share of statements human-validated and the share whose stance recheck disagreed (small); make the entailment and stance gates blocking once agreement with human labels is measured (medium); true dual extraction is large and a separate project.

**W24. Source independence across linked relationships is not measured.** `n_sources` counts distinct papers and reviews are distinguished from primary research, and automatic claim merging is held off until precision is measured. Adjacent relationships in one AOP are assessed from overlapping corpora and the statement bank reuses statements across them on purpose. The replicate study showed the overlap quantity is computable (selected-span Jaccard 16 to 27 percent, source-paper overlap 53 to 80 percent between replicates), but nothing computes it between linked relationships. *Strategy:* at AOP derivation, compute the Jaccard overlap of retrieved PMCIDs for each linked pair and the count of statements shared through the bank, and publish both in the pathway synthesis, including the zero case (medium); pass bank origin and validation status into the rating context (small).

**Defect noted under W8.** The invariant that no overall High arises without High plausibility and at least Moderate empirical support is a bare `assert` (`verdict_engine.py:568-570`) that is removed under `python -O`. A clamp that demotes and logs is a four-line change (small).

## 4. What is missing completely

Thirteen items are rated MISSING. Four further research-software principles and ten roadmap governance items add to the picture and are listed at the end of the section.

### 4.1 Handbook items

**C5. Evidence supporting the biological domain of applicability is never written.** The schema child exists (`schema/aop-wiki.xsd:303`) and `_build_applicability` (`xml_builder.py:239-291`) writes only sex entries and the snapshot's taxonomy entries. An ingested author rationale is read and dropped, so a round trip through Ponder is lossy. *Why it matters:* Handbook section 3 asks for this free-text rationale to distinguish the empirical from the plausible domain, and the structured terms alone cannot express it. *Strategy:* write the field from the domain-of-applicability synthesis and carry the ingested value through when Ponder has none. *Size:* small.

**E6. Other evidence is elicited, parsed and discarded.** The prompt teaches the model to separate this evidence and declares a JSON slot for it, the parser carries it into the topic result, and no renderer reads it (no match for `other_evidence` in `backend/synthesis` or `frontend/src`). Evidence that would once have been argued in the narrative is routed into a field that is dropped, so the basis of a rating is less visible than before the instruction was added. *Strategy:* render it as the optional subsection, labelling Ponder's three-way kind taxonomy as Ponder's own because the Handbook defines the subsection by exclusion. *Size:* small.

**M2. No coaching field, compliance checklist or gate.** Ponder has its own export-readiness and completeness gates (`backend/assessment/aop_export_readiness.py`, `/evaluation/{id}/completeness`, `/evaluation/{id}/export-fitness`), which answer a different question. The AOP-Wiki review page requires a coach, journal editor or review manager to certify compliance with a checklist before scientific review begins. *Strategy:* a checklist view derived from the three registries, the structure report and the readiness blockers, labelled as Ponder's own self-check and not as the certified check, which only a coach, editor or review manager can perform. *Size:* medium.

### 4.2 FAIR items

**FA-14. No licence for Ponder's own software or assessment content.** README and `pyproject.toml` state all rights reserved, no `LICENSE` file exists, and the release deposit asserts "no assertion" (`release.py:29`) while `attribution.PONDER_RESERVED` asserts a reservation. A reuser cannot tell which applies. JSON-LD exports refuse to be written without a licence, so a string is always present and none of the possible values grants reuse. *Why it matters:* FAIR R1.1 and FAIR4RS R1.1; and the roadmap's note on licensing effects on reuse. *Strategy:* one constant and one schema value, after an owner and counsel decision. The recorded project decision that no commercial instance is planned makes CC BY or CC BY-SA for Ponder-authored assessment content a live option, bounded by the share-alike obligation that wiki-derived content already imposes (FA-30). *Size:* small for engineering, large for the decision.

**FA-24. No RDF or JSON-LD form of an AOP or KER assessment.** No triples exist for the three Handbook calls, the statements and spans, the essentiality call or the AOP-level account. `catalogue_export.py` covers the catalogue, `export_bundle.py` PROV only, and `release.py` a JSONL with Ponder's own schema. The roadmap asks for RDF alongside human-readable content (Mortensen et al. 2025, V full text), and AOP-Wiki RDF exists as a comparison (Martens et al. 2022, V abstract). *Strategy:* map the assessment record to a JSON-LD graph with AOP-O types, a `ponder:` rating vocabulary (already in `backend/vocab/terms.py`), PROV links and identifiers.org IRIs, reusing `jsonld.document` and the SHACL machinery. *Size:* medium.

**FA-35. No DOI for any Ponder output or for the software.** The 2026-12-01 roadmap plans a Zenodo deposit of a study package. The FAIR AOP roadmap treats DOIs as a quick win. *Strategy:* connect the repository to Zenodo for software DOIs and deposit the first release export, after the licence decision. *Size:* small.

**FA-4. No public deposit or registry entry.** The release export writes a local folder and no public instance exists. Indexing private assessments would contradict the privacy design, so FA-5 is not applicable. *Strategy:* deposit releases in Zenodo or an institutional repository, which also covers FA-9 and FA-35. *Size:* medium.

**FA-34. No queryable graph interface.** Ponder consumes a SPARQL endpoint and publishes none. SPARQL and SNORQL endpoints exist for the wiki RDF and an AOP-DB endpoint is described (Mortensen et al. 2025 and 2021, V). *Strategy:* a static JSON-LD deposit that a user can load into a triple store satisfies most of the need at a fraction of the cost; an endpoint is optional and follows FA-24. *Size:* large and optional.

### 4.3 Weight-of-evidence items

**W13. Mediation is not separated from parallel induction.** The empirical counting unit is dependent change in both events in the same arm under a stressor (`domain_scope.py:256`). No field, prompt or sentence distinguishes a study that manipulated the upstream event from one that co-exposed and measured both, so the empirical axis can reach High on a corpus that cannot tell mediation through the upstream event from parallel induction by the stressor. Dose, temporal and incidence concordance under stressor exposure are consistent with both structures. *Why it matters:* this is the most consequential scientific gap in the product. The essentiality collector already gathers the distinguishing class of evidence at pathway level, so the inputs exist and are unused at relationship level. The reasoning derives from the repository's own causal-inference audit and from Handbook section 4 on essentiality; it has not been tested against the literature in this report. *Strategy:* add an `independent_manipulation` field to each rated axis payload, with the statement identifiers and detection basis, reusing the essentiality collector's framing. Render the consequence in prose and never as a rating. First produce the joint distribution over stored records of the empirical rating and the presence of any manipulation study, which decides how large the problem is. *Size:* medium.

**W11. Human relevance and species concordance are not asked.** No topic in either registry asks the question, and a search of `backend/` for `human_relevance` and `species_concordance` finds nothing. The applicability tagger answers a different question: whether a study falls inside the authored applicability list. The WHO IPCS framework asks whether the mode of action is qualitatively and quantitatively plausible in humans (Meek et al. 2014, two papers, V abstract). *Strategy:* one prose topic structured on the IPCS questions, citing only admitted statements, with a required uncertainties field and no rating, so that it cannot be mistaken for a fourth consideration. *Size:* medium. For a regulatory readership, the most visible content gap.

**W16. No network structure.** The AOP layer handles one pathway at a time. No module computes converging or diverging paths or compares one AOP with another, and no sign-conflict check exists. The `aops_referencing` topic is the only network-adjacent content. *Why it matters:* an AOP is a module in a network, and network analytics detect additive, synergistic, antagonistic or emergent interactions (Knapen et al. 2018, Villeneuve et al. 2018, V abstract). *Strategy:* report for each assessed relationship how many AOPs reuse it and which (small); add sign-conflict and unshown-feedback-loop checks as prompts for a human (medium); network analytics proper are large. Parts 01 and 05 name AOP-networkFinder (Yarar et al. 2025, V abstract) and AOPXplorer (S) as the natural comparators.

**W21. No study-level risk-of-bias judgement.** `docs/PRISMA.md:133` records the item as not met. The dead `EVIDENCE_CONFIDENCE_RUBRIC` still stands in `verdict_engine.py:117-124` with a High cell that mentions multiple independent open-access sources and low risk of bias, while nothing tests independence, consistency or bias. The band it served was withdrawn from display and export and is still computed and stored. *Strategy:* publish `risk_of_bias: not_assessed` wherever an evidence profile is rendered, state in both methodology notes that no study-level judgement is made and that the distinct-source count tests neither independence nor bias, delete the constant and the string, and add a source test that the string does not occur (small). Building an instrument is a separate research question when the assessor is a model; the OHAT tool was read in full by the statement-engine notes (medium).

**W28. No correctness comparison against curated AOPs.** The reproducibility protocol and the benchmark analysis plan both exclude correctness and point to an adjudicated expert sample (OD-48). The plan defines a universe of 340 endorsed relationship evidence slots over 259 relationships, with sampling by relationship, a held-out complement and a committed seed, and a power table provisional until its script exists. No result and no gold set exist. *Why it matters:* every claim about usefulness currently rests on reproducibility alone, and no AOP paper retrieved reports expert-referenced accuracy of an AI step (bounded search, part 06). The adjacent literature also warns that agreement metrics can coexist with unsupported content (Liang et al. 2026, V abstract). *Strategy:* run the specified comparison on the smaller sampling row against endorsed gradings, reporting linear-weighted agreement with a cluster-bootstrap interval per axis and the confusion matrix, and add a second human reading of a subsample, because the endorsed grading is itself a human judgement of unknown reliability. *Size:* medium. The single most valuable unbuilt item.

### 4.4 Roadmap items outside the 166

The FAIR AOP roadmap proposes a governance layer that none of the research parts could match to Ponder code, and a search of `backend`, `frontend/src` and `docs` for "implementation profile" finds nothing. Ponder therefore has no FAIR Implementation Profile, no staged FAIR maturity level for its outputs, no automated FAIRness verification beyond a SHACL subset, and no mapping to the community convergence matrix (roadmap items 37 to 46 in part 05). A Ponder profile is a low-cost deliverable: it records which FAIR enabling resources Ponder uses per principle. Size: small to medium. The roadmap also recommends ORCID iDs for AOP developers and coaches and DOIs for references as quick wins; Ponder's ORCID sign-in is off by default and scheduled for January 2027, and the release rules strip ORCID iDs, so a policy decision is needed on the conflict between FAIR attribution and release privacy.

Of the research-software principles, four are missing: a software DOI, a registry or archive entry, an archived metadata record, and a licence.

## 5. What Ponder does that the handbooks and roadmaps do not ask for

These are deliberate additions. Each carries a cost in reader confusion if it is unlabelled, which is the reason to list them.

1. **Verbatim span grounding of every claim.** A statement enters an assessment only with a quote whose character span is checked against stored text, and a drafted sentence without a span is refused at the save path. The Handbook asks for citation, not for span verification. Related published work reports 94.1 percent of citations supported in manual checks for a chemical-toxicity report generator (Yang et al. 2026, V abstract), which is the nearest comparison and is a different task.
2. **Absence of evidence is given a cause.** Three distinct sentences separate no corpus, no query attributed to the axis, and queries issued with nothing grounded. The roll-up abstains rather than reporting Moderate across that difference.
3. **A disconfirming-search obligation measured by effort.** The budget is spent whether or not anything is found, so "none found" is interpretable.
4. **A relationship-level summary indicator that is declared as Ponder's.** The matrix over plausibility and empirical support exists because the wiki schema requires one value. It is disclaimed in the renderers, the modes endpoint and the interface badge. One residue: the registry files it under an Annex with no such element and the rated-topics helper still returns four keys, so every consumer sees four rated axes where the Handbook has three (`topics.py:218-227, 244-245`). The chosen roll-up mode is held in browser storage and the export writes the indicator whatever the mode, so a document carries no trace of the mode its author chose.
5. **PRISMA-layout flow accounting.** Counts that cannot grow on save, the query as issued per arm, and a document stating that Ponder is not a systematic review.
6. **A statement bank with cross-relationship reuse and a quantitative-object detector.** The bank matches claims by mechanism similarity with reuse reported separately from the search. The detector separates an unreachable rubric from an empty corpus.
7. **Per-field origin classification and a field-policy model.** Four policies across the key event, AOP and relationship layers, with refusals at the save path. This is a stronger statement than the Handbook's division between structured and free text.
8. **A methods catalogue per key event.** Limits of detection and quantification, controls, validation state, test system and provenance, member-scoped. The Handbook asks for a sentence or two per method.
9. **An open-licence-only full-text policy.** Non-open-access text is never downloaded, open-licence text is held in memory for one session, and quote length in an export follows the source licence.
10. **Measurement before claims.** Thresholds committed before results, non-mutating reviewers, and automated checks that stay advisory until measured against human labels.
11. **Failure ledgers and a run fingerprint.** A failed stage is recorded as a failure, and every departure of a run from its configuration is printed.

## 6. Prioritised improvement plan

Ordered by value over cost within each group. "Closes" lists the item identifiers addressed (Handbook items by their letter and number, FAIR items as FA-n, weight-of-evidence items as Wn). Owner-decision flags mark the points where engineering cannot proceed alone.

### 6.1 Quick wins (small)

| # | Action | Closes | Owner decision |
|---|---|---|---|
| 1 | Record the Handbook edition in the export field and the snapshot rubric column; correct the empirical-support, quantitative-understanding and essentiality constants against one declared edition; add a committed source fixture and a sources map naming an edition per constant | N1, E8, I5, J4 | Which edition is normative (2.8 is current) |
| 2 | Rewrite the three methodology-note attributions from the sources map; correct the Bradford Hill wording and the Svingen reference in the application; correct the section addresses for uncertainties and add a registry test | F2, G1, W8 wording | None |
| 3 | Set the AOP short-name limit to 90; stop the status fallback; define the four current OECD status values in one place and name the listing column for what it holds | A3, N2 | None |
| 4 | Add one line or sentence per absent evidence-collection element (screening, appraisal, extraction, repository links, alternatives to search), a reference-format statement, and an exported declaration of review elements not performed | D2 to D6, P5, M3 | None |
| 5 | Render what the exports omit: other evidence, concordance subsections, statement identifiers beside rationales, the four essentiality evidence classes, modulating-factor rows as a table, and the applicability evidence field | E6, E5, E9, J3, I7, C5 | None |
| 6 | Set the feedback-loop flag from the feedback-loops topic result | I4, O4 | None |
| 7 | Exempt the plausibility pass from the research-only filter, or state the contradiction on the page | E2 | None |
| 8 | Replace the bare `assert` in the roll-up with a clamp that demotes and logs; delete the dead rubric constant and its low-risk-of-bias string; state that no study-level risk of bias is assessed | W8 defect, W21 (first half) | None |
| 9 | Call the attribution block in the release builder and write a NOTICE file; write tombstones into each deposit; use one assessment identifier in PROV and the manifest | FA-30, FA-9, FA-3 | None |
| 10 | Wire the catalogue JSON-LD and RO-Crate writers to a route; add identifiers.org IRIs to the report header, PROV record and release records after checking the four registry prefixes | FA-10, FA-18, FA-25 (first half) | None |
| 11 | Choose a licence for the software and for Ponder-authored assessment content; add `LICENSE`; align `pyproject.toml`, `CITATION.cff` and `codemeta.json`; tag a release and connect Zenodo | FA-14, FA-35, FAIR4RS F1, R1.1 | **Licence choice** (owner and counsel; constrained by share-alike on wiki-derived content) |
| 12 | Decide a resolvable base IRI and use one `ponder:` prefix in every context; publish the vocabulary files | FA-6, FA-11, FA-22, FA-28 (part) | **Namespace** |
| 13 | State the open-access coverage fraction and the unmeasured direction of bias in every report; report how many AOPs reuse each assessed relationship; add the counter-only evidence state; run the census of quantitative objects over stored evaluations | W22, W16 (first step), W12 (first step), W18 | None |
| 14 | Publish a Ponder FAIR Implementation Profile and decide the ORCID policy for authors and reviewers | Roadmap items 37 to 39 | **ORCID versus release privacy** |

### 6.2 Medium projects

| # | Action | Closes | Owner decision |
|---|---|---|---|
| 15 | Wire the AOP completion module into authoring and save paths; add Context, Strategy, authors, point of contact, contributors and coaches to the AOP record | A9, A10, A11, K1 | Which of the four people fields may be filled from the snapshot |
| 16 | Run the committed gold-standard comparison against endorsed AOP gradings, with a second human reading of a subsample; run the reproducibility campaign | W28, W27 | **Gold sample (OD-48)** and who adjudicates |
| 17 | Add an independent-manipulation field to each rated axis; produce the joint distribution over stored records first | W13 | None |
| 18 | Add a human-relevance and species-concordance prose topic with no rating | W11 | None |
| 19 | Render the study-record table in the Markdown and wiki-format pages in the Handbook's column order | E4 | None |
| 20 | Emit a JSON-LD graph of AOP and KER assessments with AOP-O types, a rating vocabulary, evidence nodes, PROV links and identifiers.org IRIs; wrap bundles and releases in RO-Crate | FA-24, FA-22, FA-25 | Record the AOP-O re-check plan |
| 21 | Add a Handbook self-check view derived from the registries, the structure report and the readiness blockers, labelled as Ponder's own | M2 | Wording of the label |
| 22 | Add a contradiction block, named alternative causes and a source-independence overlap statement at AOP derivation | W12, W24 | None |
| 23 | Add the life-stage vocabulary and write the element | H5 | None |
| 24 | Store quantitative findings with value, unit (UCUM and UO), system and axis as separate fields | FA-32 | None |
| 25 | Emit a DataCite-style dataset record, publish a JSON Schema for the release files, and write the OHT 201 and ToxTemp mapping | FA-2, FA-20, FA-33 | Creator names |
| 26 | Deposit releases in a public repository | FA-4 | Which repository |
| 27 | Turn the entailment and stance gates into blocking checks once their agreement with human labels is measured | W23 | Agreement threshold already committed in the plans |

### 6.3 Large projects

| # | Action | Closes | Owner decision |
|---|---|---|---|
| 28 | Network analytics across assessed AOPs (converging and diverging paths, interaction detection) | W16 | Whether Ponder should do this or export for the network tools |
| 29 | Dual independent extraction | W23 | Whether the cost fits a tool that is a drafting aid |
| 30 | A study-level risk-of-bias instrument for model-assessed evidence | W21 | Treat as a research question first |
| 31 | A public SPARQL endpoint (optional; a static JSON-LD deposit may suffice) | FA-34 | Yes or no |

## 7. Risks and honesty notes

These items are places where Ponder's text, documents or code say something that a careful reader could find inaccurate, or where this report's own evidence has limits.

### 7.1 Statements in the application that are inaccurate or stale

1. **The Bradford Hill wording.** `backend/api/app.py` (lines 2017 to 2030, 3151 and 3195, read in assembly) describes the tool as automating the OECD Bradford Hill assessment and as rating the three OECD tailored considerations, and heads the report "OECD Tailored Bradford Hill Assessment". Ponder rates two of the three at relationship level, assesses essentiality once for the whole AOP, and adds quantitative understanding, which is a section 3 and Annex 2 element and not a tailored consideration. The code states this correctly in a docstring that readers never see (`verdict_engine.py:15-17`). Correct the strings.
2. **The Svingen et al. 2021 reference.** `app.py` near lines 2676 to 2678 gives the title "Challenges and opportunities in adverse outcome pathway development", volume 181(2), pages 175 to 188 and DOI 10.1093/toxsci/kfab024. Part 06 retrieved the record for Svingen et al. 2021 as "A pragmatic approach to adverse outcome pathway development and evaluation", Toxicol Sci 184:183-190, DOI 10.1093/toxsci/kfab113, PMID 34534351 (V). A paper with the "challenges and opportunities" title exists by different authors (Audouze et al. 2021, S). Fix the entry and check the others in that list, since the Phillips and Goodman entry was not fetched by any research part and Hill, Collier and others remain U.
3. **The Handbook edition is not recorded** in the export or the snapshot rubric column (N1), and two descriptor groups match no 2.8 cell (E8, I5). The prompt library names version 2.8 and an older provenance string names 2.5 and 2.7.
4. **The AOP short-name limit is 120** where Handbook 2.8 says 90 (A3), and the violation message tells authors the wrong number.
5. **The methodology note** attributes the rubric and the rank order to a 2015 paper instead of the Handbook and Meek and colleagues (F2).
6. **Section addresses.** Ponder cites lettered subsections (such as 3D or 4B) that come from Handbook 2.6. Release 2.8 has no lettered subsections. Six sites give an address for uncertainties that is wrong, and one exists in no edition (G1).
7. **The listing column named for the OECD** prints a value collapsed from several status fields (N2).

### 7.2 Code that exists and does nothing in the product

- The AOP completion module is imported by nothing except its test, so its abstract rule, field policy and stressor qualification pass in the suite and never run (A9, A10, A11, K1). A green test here gives false comfort.
- The catalogue JSON-LD, RO-Crate and shape writers, identifiers.org mapping, the feedback-loop flag and the other-evidence slot (FA-10, FA-18, FA-25, I4, E6).
- `set_instance_namespace` has no caller, so two Ponder instances minting the same code export the same GUID.
- The ontology layer is a library without data: no production caller of the subset loader or the component-table loader, so a fresh install has no loaded terms (part 04, G2 and C4).
- Re-run modes and the contradiction block exist as interface shells with no backend (part 04, A27 and A28).
- The entailment check, scope exclusion, statement caps and claim auto-merge are advisory or off, by design, until measured.

### 7.3 Stale or mismatched documents

- `frontend/src/features.ts` marks encrypted API keys as blocked although AES-GCM is in place, and marks three AOP surfaces as shells although routes exist (part 04).
- `compose.yaml` cites a deploy script, a CI-built image and a digest check that do not exist in the repository. CI runs the frontend typecheck and build only; the backend job is marked as to be added. The backend suite (168 test files, 2,336 test functions in `tests/unit` and `tests/eval`) is therefore not run by CI, and `tests/integration` holds only an empty package file.
- `docs/PRISMA.md` states the absent screening, appraisal and extraction elements plainly and does not travel with an export (D2 to D4).
- The AOP-Wiki XML schema in the repository carries no version annotation, so a reader cannot tell which schema release the exporter validates against; the current published schema is 2.7.0 of 30 September 2025 (part 01).
- A comment in the erasure module says everything identifying a person is cleared, while the admin audit table keeps the actor identifier and name by decision. The two are compatible and easy to misread.
- Reserved-rights AOPs convert to share-alike automatically from 30 April 2026 under wiki release 2.8, so a licence answer read from an older snapshot may be out of date. The licence answer should carry the snapshot date.
- The wiki's downloads omit key events and relationships not attached to an AOP, which bounds any coverage claim Ponder makes from a snapshot.

### 7.4 Open questions for the owner

- **Custom-method sharing switch.** Platform visibility on a hand-entered custom method may not read the sharing switch decided on 2026-12-16 (part 04, J7 and mismatch 7). Decide whether platform-visible custom methods must obey the switch, which is off by default, and if so enforce it at the read path and test it.
- **Rated-topics helper.** It returns four keys, so consumers see four rated axes. Separating the indicator from the three Handbook axes is a precondition for several fixes.
- **Wiki release 2.9 collections.** *Superseded by 2026-12-21: the submission proposal is removed.* The wiki now has shareable, reviewable collections with a JSON endpoint. Whether a Ponder project can be expressed as a collection on submission is a design question, and a wiki collection status should be labelled as the wiki's and kept apart from Ponder's own statuses.

### 7.5 Limits of the evidence in this report

- No test, build or assessment was run by the research agents or in assembly. Every Ponder status is a reading of code, documents and test names, and the working tree has uncommitted changes.
- The Handbook items are the most reliable part. The FAIR items rest on code reading, with literature corrected by retrieval; the FAIR wording itself was not read. The weight-of-evidence items rest on code reading and on a literature layer that is largely abstract-level.
- The statement that the published record has no AOP paper with expert-referenced accuracy for an AI step is a negative result from a bounded search of one index.
- Numerical aggregation of weight of evidence is a design choice in Ponder and not a settled position in the literature. Becker et al. 2015 demonstrated a prototype quantitative multi-criteria model, and Verhoeven et al. 2024 and van Ertvelde et al. 2023 publish scoring of relationship confidence (V abstracts). Ponder's refusal to score is defensible and should be described as a choice.
- Parts 01 and 05 and 06 disagree on what could be read of Song et al. 2026 (Appendix D).
- The reasoning in W13 (mediation versus parallel induction) derives from the repository's own causal-inference audit and has not been checked against the primary literature here.

## Appendix A. All 100 Handbook items

Status key: HW handles well, IMP implemented, WEAK, MISS missing, NA not applicable. Evidence is a one-line extract from part 01. Section names are Handbook 2.8's headings; letters in square brackets in the Handbook text come from 2.6.

| Item | Theme | Title | Status | Evidence in one line |
|---|---|---|---|---|
| A1 | AOP structure and naming | AOP identifier | HW | `backend/store/entity_ids.py:1-28` keeps four identity kinds apart by construction: a bare wiki number for an ingested event or relationship, and PK, PR and PA codes for Ponder-minted ones, with the uke:/uker |
| A2 | AOP structure and naming | AOP title template | IMP | `backend/assessment/aop_structure_rules.py:292-319` checks the template as a template, accepting four joiner forms and raising a warning rather than an error when none is present, with the reasoning recorded in the docstring |
| A3 | AOP structure and naming | AOP short name length | WEAK | `aop_structure_rules.py:53-54` sets the key event limit to 80, which matches, and the AOP limit to 120, where Handbook 2.8 states 90 |
| A4 | AOP structure and naming | Single sequence, and the exceptions | HW | `aop_structure_rules.py:204-225` implements the branching rule as reachability: several initiating events are an error only when the intersection of what they reach is empty |
| A5 | AOP structure and naming | Number and resolution of key events | IMP | A level is required on every key event and an adverse outcome below organ level is an error (`aop_structure_rules.py:227-244`); the ladder is the schema enumeration (`backend/assessment/bio_levels.py:1-22`) |
| A6 | AOP structure and naming | A relationship for every adjacent pair | HW | `aop_structure_rules.py:189-201` walks forward from the initiating events and backward from the outcomes and names every stranded event in the message, so an author sees the whole list at once |
| A7 | AOP structure and naming | Non-adjacent relationships | HW | Adjacency is a field on the relationship link, exported as the schema's detail level (`backend/synthesis/xml_builder.py:120`), drawn as a dash pattern |
| A8 | AOP structure and naming | Event and relationship tables, and the network view | HW | The AOP document carries the event and relationship tables (`backend/synthesis/aop_page.py:69-84`, 535-546) and the interface has a network graph with a per-relationship confidence encoding |
| A9 | AOP structure and naming | Abstract | WEAK | The abstract is ingested and echoed into the export (`backend/synthesis/aop_page.py:223`). The 200 to 400 word rule |
| A10 | AOP structure and naming | AOP development strategy | WEAK | A reader exists for the ingested field and records that 132 AOPs in the pinned snapshot carry one (`backend/sources/aopwiki/dropped_fields.py:114-117`) |
| A11 | AOP structure and naming | Authors, point of contact, contributors, coaches | WEAK | Readers exist for all of them (`dropped_fields.py:119-140`, with the observation that the container elements are empty and the names sit in the children) and the field policy marks each human-only |
| A12 | AOP structure and naming | Overall assessment is one place | HW | `backend/assessment/aop_topics.py:8-22` states the two Handbook facts that shape the registry and acts on them: exactly one rated AOP topic |
| B1 | MIE, KE and AO descriptions | Key event title form | WEAK | A title is a structured lookup (`backend/assessment/ke_topics.py:79-82`) and editing it forks the entity, which is right for an ingested event |
| B2 | MIE, KE and AO descriptions | Key event short name length | IMP | Enforced at `aop_structure_rules.py:245-251` with the limit named in the message |
| B3 | MIE, KE and AO descriptions | Level of biological organisation | HW | The enumeration is the schema's and nothing may extend it, the level is required, and the lane view records where each level came from |
| B4 | MIE, KE and AO descriptions | Key event components | IMP | The components are a structured lookup of term identifiers, with the vocabulary served from a pinned subset (`ke_topics.py:96-99`, /authored/components/vocabulary, `backend/ontology/term_validator.py`) |
| B5 | MIE, KE and AO descriptions | Key event description | HW | The field is drafted under a grounded policy in which a sentence without a verified span is refused at the save path (`ke_topics.py:104-107`, refusal classes at :192-210) |
| B6 | MIE, KE and AO descriptions | How it is measured or detected | HW | Two surfaces: the key event field, drafted from admitted spans, with the method's regulatory standing split out as a human-only field Ponder never generates (`ke_topics.py:108-117`) |
| B7 | MIE, KE and AO descriptions | Key event applicability terms and evidence calls | HW | The three descriptor cells are verbatim-exact against Handbook 2.8, verified mechanically (`prompts.py:182-202`) |
| B8 | MIE, KE and AO descriptions | Evidence for the key event applicability domain | IMP | The registry names the schema child that carries it (`ke_topics.py:131`) and the key event page prints every field that holds a value with its policy label beside it (`backend/synthesis/ke_page.py:34-40`) |
| B9 | MIE, KE and AO descriptions | Adverse outcome specific content | IMP | Regulatory significance is human-only and never drafted (`ke_topics.py:132-135`) |
| B10 | MIE, KE and AO descriptions | Key event references | IMP | The list is assembled from admitted spans only, and a citation with no admitted span cannot enter it (`ke_topics.py:136-140`) |
| B11 | MIE, KE and AO descriptions | Reuse of existing key events | HW | `backend/api/app.py:869-897` searches the pinned snapshot before a manually entered event is used, and the docstring states the consequence of re-typing an event that exists |
| C1 | KER descriptions | Relationship identifier and title | HW | `aop_structure_rules.py:254-285` checks the title form and, separately, that the named pair is the pair the relationship links, warning on a mismatch because a title naming a different pair is read as a different relationship |
| C2 | KER descriptions | AOPs referencing the relationship | IMP | A structural topic fetched from the snapshot (`backend/assessment/topics.py:56-64`) |
| C3 | KER descriptions | Relationship domain, narrowing rule and the three considerations | HW | The three considerations are reproduced as questions and are verbatim-exact against Handbook 2.8, verified once the list numbering is set aside (`prompts.py:206-216`) |
| C4 | KER descriptions | Relationship-level evidence calls | HW | All three cells of APPLICABILITY_DESCRIPTORS (`prompts.py:157-178`) are verbatim-exact against Handbook 2.8, verified mechanically, and the file states why these are the relationship cells and not the key event cells |
| C5 | KER descriptions | Evidence supporting the biological domain of applicability | MISS | The schema child exists (`schema/aop-wiki.xsd:303`) and xml_builder._build_applicability (:239-291) writes only sex entries and the snapshot's taxonomy entries, so the field is never written |
| C6 | KER descriptions | Relationship description | IMP | A prose topic (`topics.py:92-100`) with the outside-the-pair lint rule behind it (`modularity_lint.py:59-63`) and the module scoping declared in the evidence collection strategy narrative |
| C7 | KER descriptions | Direction and adjacency | HW | See A7 |
| C8 | KER descriptions | Relationship references | IMP | One citation helper for every surface (`backend/assessment/citations.py:1-14`) with a guard against methodology citations entering the evidence list (`citation_guard.py`) |
| D1 | Evidence collection strategy | Sources, dates, databases and search terms | HW | Topic_engine._evidence_strategy_topic (`backend/assessment/topic_engine.py:1024-1120`) emits the search terms, the source and its open-access boundary, the date window, the resolved search strategy |
| D2 | Evidence collection strategy | Screening criteria and methodology | WEAK | There is no screening step, by a documented decision, and the page a reviewer reads does not say so. `docs/PRISMA.md:30-45` states it plainly, and that document does not travel with an export |
| D3 | Evidence collection strategy | Study quality assessment considerations | WEAK | `backend/assessment/paper_design.py:1-19` records a closed design code per paper with the sentence that evidences it, computes no score, and states that a design never changes a rating |
| D4 | Evidence collection strategy | Data extraction strategy | WEAK | The extraction pipeline is real and strict (the statement gate, span canonicalisation, the study extractor) and is described nowhere as this section's data extraction strategy |
| D5 | Evidence collection strategy | Links to repositories of references, and tabular summaries | WEAK | Europe PMC is named as the source; no repository link set is emitted, and the export bundle, the nearest thing Ponder has to a reference repository, is not named here |
| D6 | Evidence collection strategy | Alternatives to a literature search | WEAK | Ponder cannot perform novel experimentation or read unpublished data, so the available form of alignment is to name the element and say it was not exercised |
| E1 | Evidence assessment per relationship | The four things assessed | HW | The registry has exactly three rated axes and one unrated uncertainties synthesis (`topics.py:110-137`, 153-181), which is the section's own shape |
| E2 | Evidence assessment per relationship | Biological plausibility content | WEAK | The prompt states that reviews and textbooks are appropriate for canonical knowledge and a test locks that sentence |
| E3 | Evidence assessment per relationship | Empirical evidence content | HW | Per-group concordance reasoning over study records, with in-domain and out-of-domain records kept visibly apart so that an out-of-domain study is not scored as a concordance violation |
| E4 | Evidence assessment per relationship | The empirical evidence table | WEAK | Every column of the Handbook's example table exists as a field on StudyEvidenceRecord, each with a verified span, and the records reach the console (`frontend/src/components/StudyRecordTable.ts`x) |
| E5 | Evidence assessment per relationship | The three concordance subsections | WEAK | Dose, time and incidence are dimensions of one grid and of the pathway concordance table (`aop_tables.py:197-200`), and `ker_page_order.py:12-28` has no entries for them |
| E6 | Evidence assessment per relationship | Other evidence | MISS | The prompt teaches the model to separate this evidence out and declares a JSON slot for it, the parser carries it into the topic result, and no renderer reads it |
| E7 | Evidence assessment per relationship | Biological plausibility descriptors | IMP | Checked mechanically against Handbook 2.8: Moderate is exact; High differs only by the hyphenation the file declares; Low differs only by the cross-reference elision the file declares and by an added full stop |
| E8 | Evidence assessment per relationship | Empirical support descriptors and footnotes | WEAK | Checked mechanically against Handbook 2.8: all three cells diverge. Handbook 2.8 qualifies the stressors in all three Annex 1 cells with a word Ponder's constants omit, and that word is a defined AOP-Wiki term |
| E9 | Evidence assessment per relationship | Direct evidence, indirect evidence, and separate rationales | WEAK | The direct-versus-indirect characterisation is produced by a call separate from the rating and carries no grade, which is the right shape (`backend/synthesis/report.py:68-74`) |
| F1 | Weight of evidence and confidence | Three categories and a stated rationale | HW | Each rated axis carries a level, a narrative, an uncertainties field and its own abstention kinds, with sticky human overrides bound to the signed-in user (`backend/models/evaluation.py`, `backend/assessment/rating_vote.py`) |
| F2 | Weight of evidence and confidence | The rank order of the considerations | WEAK | The order is implemented: the roll-up indicator is anchored on biological plausibility, a Low plausibility call caps it, and an abstaining empirical axis makes it abstain (`backend/assessment/verdict_engine.py:466-476`, 924-933) |
| F3 | Weight of evidence and confidence | Support across all relationships | IMP | Non-adjacent relationships reach the pathway tables and the pathway view, and the summary table shows every relationship's two calls side by side (aop_tables.build_table5) |
| F4 | Weight of evidence and confidence | The pathway concordance table | HW | Aop_tables.build_table6 lifts dose, time and incidence verbatim from the study records with the span that grounds each value, computes nothing, converts nothing |
| F5 | Weight of evidence and confidence | Integration is narrative | HW | The pathway weight of evidence topic is synthesis and unrated by design with the reasoning recorded (`aop_topics.py:117-128`), the summary table states that no pathway-wide value is produced anywhere in Ponder |
| F6 | Weight of evidence and confidence | Worked Annex 1 tables | NA | The worked tables are examples for authors rather than a requirement on a tool |
| G1 | Uncertainty and inconsistencies | Relationship-level uncertainties | WEAK | The content is faithful: the four classes in `prompts.py:931-949` decompose the section closely, including the Handbook's own assay-sensitivity case and the variables that bound how well concordance can be judged |
| G2 | Uncertainty and inconsistencies | The regulatory-impact filter | HW | `prompts.py:951-960` reproduces the filter and adds an excluded-as-low-impact list, so a reader can see that the filter was applied rather than that an uncertainty was overlooked |
| G3 | Uncertainty and inconsistencies | Essentiality uncertainties | HW | The field is required on the essentiality object, with a data-derived floor when the rater returns none, and the key events with no data are surfaced in the pathway table (`backend/assessment/essentiality.py` |
| G4 | Uncertainty and inconsistencies | Inconsistencies in empirical support across groups | IMP | The empirical prompt asks for cross-taxa inconsistency and its basis, and the authored-domain split keeps an out-of-domain study from being read as a contradiction (`domain_scope.py`) |
| H1 | Domain of applicability | Key event domain | IMP | See B7: the terms may be drafted, the calls are human-only |
| H2 | Domain of applicability | Relationship domain | HW | See C3 and C4 |
| H3 | Domain of applicability | Pathway domain | HW (WEAK on review 2026-12-21) | `aop_topics.py:94-104` carries the narrowing rule in the topic notes and maps the result onto the schema's applicability child. The AOP export's applicability table is the union of the key events' terms (`aop_page.py:747-766`) |
| H4 | Domain of applicability | Empirical and biologically plausible domains distinguished | IMP | The distinction is carried in the prompt and, operationally, by the authored-domain tagging of each study record |
| H5 | Domain of applicability | Structured terms plus free text | WEAK | Sex terms are canonicalised onto the schema vocabulary with an unmappable term logged and skipped rather than dropped silently |
| I1 | Quantitative understanding and modulating factors | Purpose of the section | HW | The axis has a corpus pass of its own, built from the objects the Annex 2 descriptors are defined in terms of rather than from synonyms for the word quantitative (`topics.py:153-180`) |
| I2 | Quantitative understanding and modulating factors | Response-response relationship | IMP | A prose topic whose prompt asks for the form, any equation or model and the range of certainty (`prompts.py:105-110`), exported as the schema child (`xml_builder.py:315-317`) |
| I3 | Quantitative understanding and modulating factors | Time-scale | IMP | A prose topic and the schema child (`xml_builder.py:318-320`) |
| I4 | Quantitative understanding and modulating factors | Feedforward and feedback loops | WEAK | The narrative subsection exists and is exported (`xml_builder.py:321-323`). The graphical annotation the Handbook recommends is drawn only from a link field named feedback_loop that exists in the frontend type |
| I5 | Quantitative understanding and modulating factors | Classification of quantitative understanding | IMP | Checked mechanically against Handbook 2.8: Moderate and Low are exact, and High differs by the spelling of one verb, which 2.8 writes in British form and the constant writes in American form |
| I6 | Quantitative understanding and modulating factors | Pathway-level review of quantitative understanding | IMP | A synthesis topic built from the relationships' own results and mapped to the schema child (`aop_topics.py:138-148`) |
| I7 | Quantitative understanding and modulating factors | Relationship-level modulating factors | WEAK | The topic exists and produces table rows of factor, details and effect, and the registry files it under the quantitative-understanding section letter with the reclassification argued in a comment (`topics.py:138-152`) |
| I8 | Quantitative understanding and modulating factors | Pathway-level modulating factors | HW | Aop_tables.build_table7 gathers factors from each relationship's own table and merges a factor reported by two relationships into one row naming both, because the pathway-level question is |
| J1 | Essentiality | Essentiality is assessed at pathway level | HW | Absent from the relationship registry by design and stated as such (`topics.py:14-16`); present once at pathway level with the per-key-event evidence carrying no rating of its own |
| J2 | Essentiality | Direct and indirect evidence | IMP | The manipulation vocabulary is the Handbook's own, as a query clause and as a closed list of study types (`essentiality.py:160-180`), and each evidence item carries flags for absent data and for discordance |
| J3 | Essentiality | The essentiality summary table | WEAK | The rendered table has columns for the event, the study type, what was manipulated and the observed impact (`aop_page.py:630-640`, 935-945), where the Handbook's table has four evidence-class columns |
| J4 | Essentiality | One call, one rationale, three descriptors | IMP | One confidence level, one rationale and the footnote that makes the single rationale a rule (`essentiality.py:63-114`) |
| K1 | Stressors | What a prototypical stressor is | WEAK | The structural topic carries the declared stressors (`aop_topics.py:160-169`), and the qualification rule, which admits a chemical as prototypical only |
| K2 | Stressors | What the field is not | IMP | Ponder does not make the relationship stressor-specific, and the assessment is explicitly of the mechanism as a reusable module; stressors are not a search key anywhere in the API route list |
| K3 | Stressors | Stressor identity from ontologies | IMP | `backend/ontology/stressors.py:1-45` resolves a name against a pinned ChEBI subset by label match only and stores an unresolved name as unmapped, with the reasoning stated |
| L1 | Reuse, identifiers and machine readability | Stable identifiers and URLs | HW | See A1; in addition, one module owns every source URL and a test fails on any new mention of the host elsewhere, prose included (`backend/sources/aopwiki/links.py`, `tests/unit/test_source_isolation.py`) |
| L2 | Reuse, identifiers and machine readability | Modularity | HW | The registries are built on it and the lint enforces it at the point of sign-off; see B5 and C6 |
| L3 | Reuse, identifiers and machine readability | Shared-page etiquette | IMP | The part Ponder owns is declaring what a fork proposes to revise and from which snapshot, which the export does (`xml_builder.py:340-345`) |
| L4 | Reuse, identifiers and machine readability | Structured versus free text | HW | The export is schema-validated, every field carries an origin entry classifying it as wiki-read, model-produced or system-produced, and a field with no origin rule is logged |
| M1 | Authoring and review workflow | Access tiers | NA | Ponder is a separate platform with its own accounts, and the comparable obligation, who may read and write what, is met by the project membership and visibility model (`backend/api/visibility.py`, `backend/api/policy.py`) |
| M2 | Authoring and review workflow | Coaching and the compliance check | MISS | There is no coach field, no Handbook compliance checklist and no gate keyed to one. Ponder has its own export readiness and completeness gates (`backend/assessment/aop_export_readiness.py` |
| M3 | Authoring and review workflow | Independent scientific review | WEAK | Ponder has two non-mutating reviewers, over statement scope and over rubric fidelity, which return findings and write only a mark (`backend/assessment/reviewers.py:1-26`), plus human statement validation |
| M4 | Authoring and review workflow | Endorsement and what it means | HW | The boundary is held in code rather than in prose alone: the AOP XML omits the OECD status deliberately, with the reason in the comment (`aop_page.py:225-227` at 2026-12-21; the HTML and Markdown page now prints the status table, `aop_page.py:896-899`), every export carries an independence statement |
| M5 | Authoring and review workflow | Snapshots as the reviewed artefact | IMP | Ponder snapshots are content-hashed and immutable, pin the relationship versions and the wiki release, and carry a stored label stating that they are not AOP-KB snapshots |
| M6 | Authoring and review workflow | Comment handling | NA | Comments live on the wiki page |
| N1 | Versioning, status and endorsement tracking | Handbook version field | WEAK | The export writes the field as a constant with no version (`aop_page.py:222`), the snapshot store's rubric edition constant likewise carries no version (`backend/store/ponder_snapshots.py:54`) |
| N2 | Versioning, status and endorsement tracking | OECD status vocabulary | WEAK | The record keeps the three development-status tags separately and documents them as provenance never read as evidence (`backend/models/aop.py:420-423`), which is right. Corrected 2026-12-21: the snapshot reader fills only `oecd_status`; the other two tags are always empty (`snapshot.py:843-850`) |
| N3 | Versioning, status and endorsement tracking | OECD project number | IMP | A field of its own on the record and in the export, written with an explicit not-stated value rather than left blank (`aop_page.py:221`) |
| N4 | Versioning, status and endorsement tracking | Date modified | IMP | Creation and modification timestamps are ingested and exported (`xml_builder.py:166-171`), and Ponder adds its own run and recomputation timestamps |
| N5 | Versioning, status and endorsement tracking | Living documents | HW | Every record carries a version, a staleness flag, a reassessment route and per-row provenance of the evaluation identifier and version behind each pathway table row (`aop_tables.py:68-79`) |
| O1 | Graphical representation | The diagram itself | IMP | The pathway view renders every event in its level lane with the initiating event and outcome marked and the relationships drawn between lanes, and it exports as SVG (`frontend/src/components/pathwayExport.ts`) |
| O2 | Graphical representation | The diagram as a development tool | IMP | The search-before-create half of the tip is implemented and argued in code (see B11, plus /ker/find and /aop/{id}/preview) |
| O3 | Graphical representation | Adjacency convention | HW | The dash pattern means adjacency and nothing else, which the component states and a test exercises (`AopPathway.ts`x:795-800, `frontend/src/components/aop/__tests__/AopPathway.edges.test.ts`x) |
| O4 | Graphical representation | Feedback annotation | WEAK | The marker, the legend entry and the accessible description all exist (`AopPathway.ts`x:207, 715, 776-785, 880) and nothing on the server ever sets the flag they read; see I4 |
| P1 | Licensing and attribution | Default licence and its obligations | HW | `backend/export/attribution.py:1-28` states the two obligations, holds the licence identifier and the set of licences a share-alike derivative may be published under |
| P2 | Licensing and attribution | Event and relationship pages | IMP | Wiki-derived content is treated as share-alike throughout, and Ponder's own assessments are declared as Ponder's own work rather than as wiki content (`backend/export/licence.py:42-60`) |
| P3 | Licensing and attribution | Reserved-rights option on AOP pages | HW | `backend/export/licence.py:1-30` reads the real per-AOP value rather than writing a blanket reservation, which an earlier version did for every AOP although most of the pinned snapshot is share-alike |
| P4 | Licensing and attribution | Open for adoption | IMP | One of the three recognised values, carried through to the export (`backend/export/licence.py:26-29`) |
| P5 | Licensing and attribution | Reference formatting | WEAK | Citations are assembled consistently by one helper, and no claim of OECD Style Guide conformance is made or checked |

## Appendix B. FAIR and ontology items

Item numbers FA-1 to FA-37 are the item numbers of part 02, corrected by part 05 as listed in Appendix D. Status values are part 02's; sources of requirements (W16 for the FAIR principles of 2016, TB for the task brief of part 02, REPO for a repository plan item) are as part 02 gave them. The wording of the FAIR facets was not read from the principles paper.

### B.1 FAIR facets and FAIR-for-AOP items (37)

| Item | Requirement (short) | Status | Evidence in one line |
|---|---|---|---|
| FA-1 | F1 unique persistent identifiers | IMP | One scheme with local id, URN and deterministic GUID, atomic allocation; URN does not resolve |
| FA-2 | F2 rich metadata | WEAK | Bundle and release metadata exist; no DataCite or DCAT dataset record |
| FA-3 | F3 metadata name the data identifier | IMP | PROV and RO-Crate list each part with hash; two identifiers for one assessment |
| FA-4 | F4 indexed in a searchable resource (public) | MISS | No public instance, registry entry or deposit |
| FA-5 | F4 for private records | NA | Private records are deliberately not indexed |
| FA-6 | A1 retrievable by identifier | WEAK | REST with session authentication; minted URNs have no resolver; placeholder namespace |
| FA-7 | A1.1 open protocol | IMP | HTTP over TLS; open formats |
| FA-8 | A1.2 authentication and authorisation | HW | Visibility model, capability gating, release scrub of personal data |
| FA-9 | A2 metadata persist without data | WEAK | Tombstones live inside the instance and travel in no export |
| FA-10 | I1 formal shared language | WEAK | Catalogue JSON-LD, shapes and PROV exist; no RDF of assessments; writers unreachable from routes |
| FA-11 | I2 FAIR vocabularies | WEAK | SKOS schemes generated, resolve to a placeholder namespace |
| FA-12 | I3 qualified references | IMP | Observations and statements carry IRIs, PMCID, offsets and quote hash; absent from any RDF form |
| FA-13 | R1 plurality of attributes | HW | Origin labels, run fingerprint, snapshot register, per-statement licence, data dictionary |
| FA-14 | R1.1a licence for Ponder's outputs | MISS (WEAK on review 2026-12-21: the licence is contradictory) | All rights reserved; manifest asserts no licence; two different statements |
| FA-15 | R1.1b third-party licences kept | HW | Per-AOP licence reading, share-alike refusal, quote caps by source licence |
| FA-16 | R1.2 detailed provenance | HW | PROV-O sidecar with closure test, run facts, content-hash snapshots |
| FA-17 | R1.3 community standards | IMP | XML validated against schema; SHACL subset; Handbook sections cited per field; PRISMA flow |
| FA-18 | Persistent identifiers for AOP, KE, KER, stressor in outputs | WEAK | identifiers.org mapping exists, used by the catalogue export only |
| FA-19 | Identifiers for entities minted outside the wiki | HW | Origin-tagged scheme, fork link as a field, `x` marker in export names |
| FA-20 | Published schema for assessment records | WEAK | Data dictionary exists; no JSON Schema; reworded in Appendix D |
| FA-21 | Ontology annotation of KE components | IMP | Components expanded to IRIs through a pinned prefix table; closure for search |
| FA-22 | AOP-O typing in exported graphs | WEAK | IRIs checked against a pinned copy; only key-event nodes built |
| FA-23 | Controlled vocabularies for added fields | IMP | SKOS schemes generated into enums, prompts, context and shapes |
| FA-24 | RDF or JSON-LD export of assessments | MISS | Catalogue only; PROV only; release JSONL |
| FA-25 | RO-Crate packaging | WEAK | Writer exists with no route; placeholder creator; bundles are plain ZIP |
| FA-26 | Round trip with the wiki exchange format | HW | XML proposal with real licence value and explicit unassessed marker |
| FA-27 | Versioning of assessments and snapshots | HW | Version per re-run, pinned entity versions, content-hash snapshots |
| FA-28 | PROV-O covering agents, activities, entities, revisions | WEAK | No human role agent, no revision links, no PROV in the release deposit |
| FA-29 | Licence clarity for wiki-derived content | HW | Per-AOP values, notice naming the AOP's own contact |
| FA-30 | Share-alike and attribution into derived deposits | WEAK | Attribution block used by the crate writer; release builder does not call it |
| FA-31 | Verifiable links from statements to literature | HW | Locator with PMCID, link, offsets and full-quote hash |
| FA-32 | Structured quantitative information | WEAK | Typed findings with string values and no unit |
| FA-33 | Alignment with OHT 201, ToxTemp, Methods2AOP | WEAK | Methods2AOP seeded; OHT 201 mapping from published descriptions; ToxTemp not referenced |
| FA-34 | Queryable graph interface | MISS | Consumes SPARQL, publishes none |
| FA-35 | Citable DOIs for datasets and software | MISS | None; Zenodo deposit planned |
| FA-36 | Chemical and gene cross-references | IMP | ChEBI by label, CAS and DTXSID from the pinned RDF release; unresolved stored as unmapped |
| FA-37 | Obsolete terms and duplicate key events | IMP | Both reports exist; automatic re-annotation withheld; duplicate report run on a three-row fixture |

### B.2 FAIR principles for research software (15, not in the totals)

Source for the principle names: Barker et al. 2022 (V abstract; wording of the principles not read).

| Principle | Status | Evidence in one line |
|---|---|---|
| F1 persistent identifier | MISS | No DOI; metadata files carry a version and a repository URL only |
| F1.1 component identifiers | WEAK | One Python package; frontend has no identifier |
| F1.2 version identifiers | WEAK | Version strings held in agreement by a test; no tagged releases verified |
| F2 rich metadata | IMP | `CITATION.cff` and `codemeta.json` |
| F3 metadata include the identifier | WEAK | No identifier, DOI or ORCID in either file |
| F4 metadata in a searchable resource | MISS | No registry, archive or Zenodo record |
| A1 retrievable by identifier | WEAK | Repository URL; public status not checked |
| A2 metadata persist | MISS | No archive deposit |
| I1 interoperable formats | IMP | CSV, JSON, JSON-LD, validated XML, SHACL, PROV-O; RO-Crate writer unwired |
| I2 qualified references | WEAK | Some dependencies pinned with reasons; pinned data recorded in code, not in metadata files |
| R1 plurality of attributes | IMP | README, architecture, data dictionary, exports, security, changelog, notices |
| R1.1 licence | MISS | `NOASSERTION` in three files; no `LICENSE` |
| R1.2 provenance | WEAK | Changelog and git history; run fingerprint ties outputs to code version; no tags |
| R2 qualified references to other software | WEAK | As I2 |
| R3 community standards | IMP | Build backend, CI, test suite, schema conformance |

### B.3 FAIR AOP roadmap items that part 02 did not cover (not in the totals)

Source: Mortensen et al. 2025 (V full text, in two segments). The roadmap numbers are those of part 05, section 4. "Reading" states what could be said without a further code review.

| Roadmap item | Requirement (paraphrase) | Reading |
|---|---|---|
| 4 | DOIs for references and ORCID iDs for AOP developers and coaches | ORCID sign-in is off by default; release rules strip ORCID iDs; DOI route missing (FA-35) |
| 8 | Ground genes and proteins to HGNC, Entrez, UniProt | HGNC via the pinned RDF release only; UniProt and Entrez not used |
| 13 | Automated entity linking with caveats about context | Ponder's extraction does related work; not assessed as a linking tool |
| 18 | Labelled property graphs as a complement | Missing; not assessed further |
| 20 | SPARQL queries to validate FAIRness | SHACL subset only |
| 23 | Provenance including search strategies and problem formulation | Held in the PRISMA material and run record; not listed as a FAIR item in part 02 |
| 37, 38 | FAIR Implementation Profiles as a quality assurance during development and review | No match in repository search (see Section 4.4) |
| 39 | Automated verification of FAIRness during assembly | Not found; SHACL subset only |
| 44 | Staged FAIR maturity levels | Not found |
| 40, 45, 46 | OECD coordination, community upkeep, convergence matrix | Community actions; no tool feature implied |

## Appendix C. Weight-of-evidence expectations

Part 03 numbered these E1 to E29. They are shown as W1 to W29 here to avoid confusion with Handbook items E1 to E9. Statuses are part 03's. Corrections from part 06 are in Appendix D and apply to the literature behind W8, W11, W13, W16, W17 and W28.

| Item | Expectation | Status | Evidence in one line |
|---|---|---|---|
| W1 | Biological plausibility rated on descriptors | HW | Registry against the section and Annex 1; rubric blocks not editable in the interface; k-member vote with published agreement |
| W2 | Essentiality from manipulation, one call per AOP | IMP | Per-key-event evidence with spans, one confidence call; pass not demonstrated on a run |
| W3 | Dose concordance | IMP | Asked per study; Handbook counting unit published without a grade; free-text fields |
| W4 | Temporal concordance | IMP | Separate resolvability value recorded |
| W5 | Incidence concordance | WEAK | Field exists; no same-population check; no figure extracted |
| W6 | Uncertainties and inconsistencies | HW | Synthesis topic depends on the three axes; failure ledger; three empty-reason sentences |
| W7 | Quantitative understanding as its own consideration | IMP | Own axis, own retrieval pass; modulating factors reclassified with the argument in code |
| W8 | Ordinal, never tallied | HW | No formula; unparseable reply abstains; literal matrix; bare assert defect |
| W9 | No aggregate AOP value, or a reasoned refusal | HW | Unrated pathway synthesis, argued in the source; reader-facing paragraph still unbuilt |
| W10 | Domain of applicability declared and narrowed | IMP | Three topics, a synthesis, a pathway narrowing, a deterministic tagger |
| W11 | Human relevance and species concordance | MISS | No topic asks it |
| W12 | Alternative causes and a refutation state | WEAK | Counter search and stance check built; no counter-only state; no named alternatives |
| W13 | Mediation separated from parallel induction | MISS | No field, prompt or sentence |
| W14 | Modularity of events and relationships | HW | Five-rule lint blocking sign-off |
| W15 | Adjacency and level of organisation | IMP | Mandatory adjacency; twelve-level ladder |
| W16 | AOP network structure | MISS | One pathway at a time; reuse topic only |
| W17 | Quantitative models parameterised from data | NA | Ponder never builds models; extraction only |
| W18 | Quantitative object as a reportable gate | IMP | Deterministic detector; no census yet |
| W19 | Methods documentation per key event | IMP | Methods catalogue through phase 5; first model run pending |
| W20 | Transparent search and selection | HW | PRISMA document, verbatim queries, a corrected 96.6 percent reporting error |
| W21 | Risk of bias instrument | MISS | Item recorded as not met; dead rubric string persists |
| W22 | Reporting and publication bias | WEAK | PubMed coverage denominator; no bias assessment |
| W23 | Dual independent screening and extraction | WEAK | Single pass; partial analogues; gates log-only |
| W24 | Source independence | WEAK | Distinct-paper count; no overlap measure between linked relationships |
| W25 | Citation traceability | HW | Closed citation set; three failure modes separated |
| W26 | Reproducibility and provenance | HW | Configuration and departures recorded; corpus pinned by hash |
| W27 | Measured reliability | IMP | Protocol committed first; pilot measured; campaign not run |
| W28 | Correctness against curated AOPs | MISS | Named estimand, excluded from two plans, no result |
| W29 | FAIR, identifiers, authority status | HW | Origin-tagged identifiers, pinned shapes, one independence statement enforced by test |

## Appendix D. Corrections made to earlier parts

Each row names the earlier statement, the correcting part and the statement this report uses. Where parts 01, 05 and 06 disagree, part 01 is followed for AOP-Wiki and Handbook content because it retrieved those pages directly.

| # | Earlier statement | Corrected by | Statement used here |
|---|---|---|---|
| 1 | Part 03 sections 0.2 and 3.1: no AOP-specific LLM literature exists or is cited | Part 06 | Refuted. A small, recent, mostly commentary-level literature exists (Song 2026, van Ertvelde 2023, Verhoeven 2024, Bassan 2026, Yang 2026, and others); none read reports expert-referenced accuracy for the AI step. Part 03 section 3.1 is replaced by part 06 section 3 |
| 2 | Part 03 reference row 10: Svingen 2021, "challenges and opportunities", DOI 10.1093/toxsci/kfab024 | Part 06 | Title is "A pragmatic approach to AOP development and evaluation", Toxicol Sci 184:183-190, DOI 10.1093/toxsci/kfab113, PMID 34534351 |
| 3 | Part 03 E8: Becker 2015 deferred multi-criteria decision analysis | Part 06 | Becker 2015 demonstrated a prototype quantitative multi-criteria model with expert elicitation recommended |
| 4 | Part 03 E8: numerical aggregation is rejected in the literature | Part 06 | Not settled. Verhoeven 2024 and van Ertvelde 2023 publish quantitative scoring; Ponder's refusal is a design choice. Hill, Phillips and Goodman, Fedak, Ioannidis and Collier were not re-read (U) |
| 5 | Part 03 section 1.1: considerations "reduced from Hill's nine viewpoints" | Part 06 | Unverified; abstract does not state it |
| 6 | Part 03 E9 and section 6.3: Handbook not read; sections cited as 3G, 3I, 4B, 4C | Part 01 | Handbook 2.8 retrieved in full. Release 2.8 has no lettered subsections; the letters in Ponder's code come from 2.6. The statement that a pathway-level aggregate is not a Handbook element is supported by part 01 (F5) |
| 7 | Part 03 E1 and E2: rubric descriptors reproduced verbatim | Part 01 | Applicability cells exact; plausibility cells differ in declared ways; empirical-support cells omit a qualifier (E8); quantitative High cell differs by one verb spelling (I5); essentiality Moderate carries an elision marker and an old provenance string (J4) |
| 8 | Part 03 section 6.2: Knapen 2022, Sewell on AOP confidence, Spinu and Bal-Price uncertainty, a titled "weight of evidence and uncertainty in AOPs" | Part 06 | Not found. The FAIR work is Mortensen et al. 2025. These attributions are dropped. Villeneuve 2014 part II, Edwards 2016, Kleensang 2014, Leist 2017 and AOP-helpFinder resolved |
| 9 | Part 03 section 3.2: study-design F1, stance kappa 0.58 to 0.74, mixed-evidence rates | Part 06 | Unverified; arXiv and journal sources not retrieved. Treated as U |
| 10 | Part 03: no study measures LLM stance accuracy for a causal hypothesis between two events | Part 06 | Weakly supported: absence within one index only |
| 11 | Part 03 numbering E1 to E29 | This report | Renamed W1 to W29 to avoid collision with Handbook E1 to E9 |
| 12 | Part 02 section 0: FAIR-for-AOP requirements not checked against papers | Part 05 | Mortensen 2025 retrieved and read. Items 37 to 46 of its roadmap (profiles, maturity levels, endorsement criterion) were missing from part 02 and are in Appendix B.3 |
| 13 | Part 02 item 20: published schema for assessment records | Part 05 | Reworded to alignment with the emerging OECD reporting standard and a FAIR Implementation Profile; the roadmap does not ask for a schema for third-party records |
| 14 | Part 02 item 32: quantitative information, source the task brief | Part 05 | Source is the qAOP literature (Paini 2022, Durnik 2026), not the FAIR roadmap |
| 15 | Part 02 item 33: OHT 201, ToxTemp and Methods2AOP identifiers absent; Hill 2026 expected as an AOP FAIR paper | Part 05 | Identifiers supplied (OHT 201, ToxTemp, Methods2AOP article). PMC13546805 is a ToxCast reporting paper and is not used as an AOP source |
| 16 | Part 02 item 22 and section 4: AOP-O maintainers, licence unknown | Part 05 | Apache-2.0 and contact per the Bioregistry (V); not in OLS; no primary paper; a dedicated ontology effort has been re-initiated, so the IRI set may change |
| 17 | Part 02 section 4: AOP-Wiki, AOP-Wiki RDF, AOP-DB, AOPXplorer maintainers marked UNVERIFIED | Part 05 | Wiki maintenance funded by EC JRC, US EPA, ECCC and OECD; RDF by Martens, Evelo and Willighagen; AOP-DB web interface decommissioned February 2025 with the 2021 relational database still available; AOPXplorer is a 2017 Cytoscape app of unknown maintenance |
| 18 | Part 02 FAIR4RS DOI marked UNVERIFIED | Part 05 | Confirmed (doi:10.1038/s41597-022-01710-x, PMID 36241754); the wording of the principles remains unread |
| 19 | Part 02 item 34: SPARQL endpoints | Part 05 | SPARQL and SNORQL endpoints for the wiki RDF and an AOP-DB endpoint are confirmed; host not confirmed |
| 20 | Part 05 and 06: Song 2026 content unknown (no abstract; publisher page HTTP 403) | Part 01 | Part 01 read the Europe PMC full text (PMC13235535) and reports its content. This report uses part 01 and keeps both marks (Appendix E) |
| 21 | Part 05: AOP-Wiki release notes page returned 404; downloads described at info_pages/5 | Part 01 | Part 01 retrieved the release notes at info_pages/3 and the downloads at info_pages/2 on the same date. Release 2.9 content is taken from part 01 |
| 22 | Part 06: Jaylet 2024, AOP-networkFinder, Davis 2025 marked S | Parts 01 and 05 | Parts 01 and 05 read the Europe PMC abstracts (V). Both marks are kept in Appendix E |

## Appendix E. References

Marks are those given by the research part named in the last column. Identifiers are as retrieved or as copied; none was composed for this report. Parts: 01, 03, 05, 06.

### E.1 AOP-Wiki and Handbook sources

| Source | Identifier | Mark | Part |
|---|---|---|---|
| AOP Developers' Handbook 2.8, released 12 March 2026 | https://aopwiki.org/handbooks/6 | V | 01 |
| Handbook archive, versions 2.1 to 2.8 (05 records versions 1.0 to 2.8) | https://aopwiki.org/handbooks | V | 01, 05 |
| AOP Review and Endorsement | https://aopwiki.org/info_pages/11 | V | 01 |
| AOP-Wiki release notes (releases to 2.9, 17 October 2026) | https://aopwiki.org/info_pages/3 | V (01); 404 in 05 | 01, 05 |
| AOP-Wiki downloads, XML schema | https://aopwiki.org/info_pages/2 (01); https://aopwiki.org/info_pages/5 (05) | V | 01, 05 |
| AOP Knowledgebase and Tools, governance | https://aopwiki.org/info_pages/10 | V | 01 |
| AOP-Wiki quarterly download archive | https://aopwiki.org/downloads | V (tool summary) | 05 |
| OECD AOP Working Group organisation page | https://github.com/OECD-AOP-WG | not retrieved (HTTP 404) | 05 |

### E.2 FAIR, AOP FAIR and ontology literature

| Reference | Identifier | Mark | Part |
|---|---|---|---|
| Wilkinson et al. 2016, The FAIR Guiding Principles, Sci Data 3:160018 | doi:10.1038/sdata.2016.18, PMID 26978244 | V (abstract and record; wording unread) | 05, 06 |
| Barker et al. 2022, FAIR Principles for research software, Sci Data 9:622 | doi:10.1038/s41597-022-01710-x, PMID 36241754 | V (abstract) | 05 |
| Martin Del Pico, Gelpi, Capella-Gutierrez 2024, FAIRsoft, Bioinformatics 40(8):btae464 | doi:10.1093/bioinformatics/btae464, PMID 39037960 | V (abstract) | 05 |
| Mortensen et al. 2025, The FAIR AOP roadmap for 2025, Comput Toxicol 35:100368 | doi:10.1016/j.comtox.2025.100368, PMID 40950714, PMC12425154 | V (full text, all but final 2,392 characters and Tables 2 and 3) | 05, 06 |
| Hill et al. 2026, in vitro high-throughput screening data reporting, Front Toxicol 8 | doi:10.3389/ftox.2026.1886801, PMID 42703515, PMC13546805 | V (abstract) | 05 |
| Karmaus et al. 2025, Methods2AOP, F1000Research | doi:10.12688/f1000research.172881.2, PMID 42112047 | V (abstract) | 05 |
| Methods2AOP dataset (as recorded by Ponder) | doi:10.5281/zenodo.18400991 | U | 02, 03 |
| Song, Kumar, Tanabe, Villeneuve, Wittwehr 2026, Accelerating AOP development in the AOP-Wiki with AI, Environ Sci Technol 60(21):14777-14781 | doi:10.1021/acs.est.6c05148, PMID 42151093, PMC13235535 | V (full text, part 01); S (record only, parts 05 and 06) | 01, 05, 06 |
| Davis et al. 2025, CTD and AOP-Wiki linkage, F1000Research 14:1266 | doi:10.12688/f1000research.172567.2, PMID 42245117 | V (abstract, part 05); S (part 06) | 05, 06 |
| Ives et al. 2017, structured AOP knowledgebase via ontology-based annotations, Appl In Vitro Toxicol 3(4):298-311 | doi:10.1089/aivt.2017.0017, PMID 30057931, PMC6060416 | V (abstract) | 05 |
| Martens, Evelo, Willighagen 2022, AOPs from the AOP-Wiki in a semantic web format, Appl In Vitro Toxicol 8(1):2-13 | doi:10.1089/aivt.2021.0010, PMID 35388368, PMC8978481 | V (abstract) | 01, 05, 06 |
| AOP-Wiki RDF dataset (as recorded by Ponder) | concept doi:10.5281/zenodo.13353286 | U | 02, 03 |
| Mortensen et al. 2022, The AOP-DB RDF, Front Toxicol 4:803983 | doi:10.3389/ftox.2022.803983, PMID 35295213 | V (abstract) | 05 |
| Mortensen et al. 2021, 2021 update of the EPA AOP-DB, Sci Data 8:169 | doi:10.1038/s41597-021-00962-3, PMID 34253739 | V (abstract) | 05 |
| Pittman et al. 2018, AOP-DB, Toxicol Appl Pharmacol 343:71-83 | doi:10.1016/j.taap.2018.02.006, PMID 29454060 | V (abstract) | 05 |
| AOP Ontology (AOPO), Bioregistry entry `aopo`; GitHub `DataSciBurgoon/aop-ontology` | Bioregistry; repository pages returned 404 | V (Bioregistry fields); S (repository) | 05 |
| AOPXplorer, Cytoscape App Store, version 1.0.0, 14 April 2017 | App Store entry | S | 05 |
| Yarar et al. 2025, AOP-networkFinder, Bioinform Adv 5(1) | doi:10.1093/bioadv/vbaf007, PMID 39968376, PMC11835234 | V (abstract, parts 01 and 05); S (part 06) | 01, 05, 06 |
| Jaylet et al. 2024, Comprehensive mapping of the AOP-Wiki database, Front Toxicol 6:1285768 | doi:10.3389/ftox.2024.1285768, PMID 38523647, PMC10958381 | V (abstract, part 01); S (part 06) | 01, 06 |
| Jaylet et al. 2025, AOP-helpFinder 3.0, Bioinformatics 41(7) | doi:10.1093/bioinformatics/btaf381, PMID 40580447 | V (abstract) | 05, 06 |
| Carvaillo et al. 2019, AOP-helpFinder, Environ Health Perspect | doi:10.1289/ehp4200, PMID 30994381 | V (abstract) | 06 |
| Jornod et al. 2022, AOP-helpFinder webserver, Bioinformatics 38:1173-1175 | doi:10.1093/bioinformatics/btab750, PMID 34718414 | V (abstract) | 06 |
| Jaylet et al. 2023, AOP-helpFinder 2.0, Environ Int 177:108017 | doi:10.1016/j.envint.2023.108017, PMID 37295163 | V (abstract) | 06 |
| AOPWIKI-EXPLORER (Kumar et al.), bioRxiv preprint | doi:10.1101/2023.11.21.568076 | S | 05 |
| Angrish et al. 2025, environmental health vocabulary, Evid Based Toxicol 3(1) | doi:10.1080/2833373X.2025.2485111, PMID 42541012 | V (abstract) | 05 |
| Adil et al. 2026, ontology-driven key event annotation, bioRxiv preprint | doi:10.64898/2026.10.06.756965 | S | 06 |
| Wittwehr et al. 2025, SKIG report | https://data.europa.eu/doi/10.2760/7749010 | U (reference-list entry only) | 05 |
| Hench et al. 2024, AOP-Wiki FAIRness poster | doi:10.6084/m9.figshare.26153326.v1 | U (reference-list entry only) | 05 |

### E.3 Templates, quantitative AOP and AI tools

| Reference | Identifier | Mark | Part |
|---|---|---|---|
| Carnesecchi et al. 2023, OECD harmonised template 201, Regul Toxicol Pharmacol 142:105426 | doi:10.1016/j.yrtph.2023.105426, PMID 37277057 | V (abstract) | 05 |
| Krebs et al. 2019, ToxTemp, ALTEX 36(4):682-699 | doi:10.14573/altex.1909271, PMID 31658359 | V (abstract, direct lookup) | 05 |
| Paini et al. 2022, towards a qAOP framework, Comput Toxicol | doi:10.1016/j.comtox.2021.100195, PMID 35211660 | V (abstract) | 05 |
| Perkins et al. 2019, building and applying qAOP models, Environ Toxicol Chem | doi:10.1002/etc.4505, PMID 31127958 | V (record); S (content) | 05, 06 |
| Durnik et al. 2026, Bayesian qAOP, Toxicol Sci 209(8) | doi:10.1093/toxsci/kfag090, PMID 42528268 | V (abstract) | 05 |
| Yang et al. 2026, AutoToxReporter, J Cheminform 18(1) | doi:10.1186/s13321-026-01344-w, PMID 43133450 | V (abstract) | 05, 06 |
| van Ertvelde et al. 2023, cholestasis AOP network with AI-assisted data collection, J Biomed Inform 145:104465 | doi:10.1016/j.jbi.2023.104465, PMID 37541407 | V (abstract) | 06 |
| Verhoeven et al. 2024, quantitative weight of evidence for AOP networks, Toxicology 505:153814 | doi:10.1016/j.tox.2024.153814, PMID 38677583 | V (abstract) | 06 |
| Schaffert et al. 2026, AOP gene mapping preprint | doi:10.64898/2026.06.25.734475 | S | 06 |
| Durnik et al. 2026, AOPTK preprint | doi:10.64898/2026.10.29.761316 | S | 06 |
| Bassan et al. 2026, LLM workflow for toxicological risk assessment, Front Toxicol | doi:10.3389/ftox.2026.1877128, PMID 42861287 | V (abstract) | 06 |
| Bauer et al. 2025, hepatotoxicity literature mining, Front Artif Intell | doi:10.3389/frai.2025.1561292, PMID 40791312 | V (abstract) | 06 |
| Gartlehner et al. 2025, AI-assisted data extraction, Ann Intern Med | doi:10.7326/annals-25-00739, PMID 41183336 | V (abstract) | 06 |
| Fan et al. 2026, extraction error on randomised trials, BMJ Evid Based Med | doi:10.1136/bmjebm-2025-114044, PMID 42055792 | V (abstract) | 06 |
| Taffache 2026, external validation of stateless LLM extraction, Methods Inf Med | doi:10.1055/a-3015-1202, PMID 43098531 | V (abstract) | 06 |
| Liang et al. 2026, retrieve-then-verify, JMIR AI | doi:10.2196/93761, PMID 42748453 | V (abstract) | 06 |
| Kokkas et al. 2026, AI against domain experts, Front Cell Infect Microbiol | doi:10.3389/fcimb.2026.1876326, PMID 42683245 | V (abstract) | 06 |
| Edelman and Skolnick 2025, Valsci, BMC Bioinformatics | doi:10.1186/s12859-025-06159-4, PMID 40437377 | V (abstract) | 06 |
| Karkera et al. 2025, MelAnalyze, BMC Med Inform Decis Mak | doi:10.1186/s12911-025-03291-2, PMID 41345869 | V (abstract) | 06 |
| Hartung et al. 2026, AI snake oil, Front Artif Intell | doi:10.3389/frai.2026.1779276, PMID 42238196 | V (abstract) | 06 |
| Gant et al. 2026, ECETOC workshop on trust in AI, Arch Toxicol | doi:10.1007/s00204-025-04286-8, PMID 41699313 | V (abstract) | 06 |

### E.4 AOP concept, development and weight of evidence

| Reference | Identifier | Mark | Part |
|---|---|---|---|
| Ankley et al. 2010, Environ Toxicol Chem 29:730-741 | doi:10.1002/etc.34, PMID 20821501 | V | 06 |
| Villeneuve et al. 2014, AOP development I, Toxicol Sci 142:312-320 | doi:10.1093/toxsci/kfu199, PMID 25466378 | V | 06 |
| Villeneuve et al. 2014, AOP development II, Toxicol Sci 142:321-330 | doi:10.1093/toxsci/kfu200, PMID 25466379 | V | 06 |
| Becker et al. 2015, tailored Bradford-Hill considerations, Regul Toxicol Pharmacol 72:514-537 | doi:10.1016/j.yrtph.2015.04.004, PMID 25863193 | V | 06 |
| Meek et al. 2014, WHO/IPCS framework update, J Appl Toxicol 34:1-18 | doi:10.1002/jat.2949, PMID 24166207, PMC6701984 | V | 06 |
| Meek et al. 2014, human relevance framework, J Appl Toxicol 34:595-606 | doi:10.1002/jat.2984, PMID 24777878, PMC4321063 | V | 06 |
| Knapen et al. 2018, AOP networks I, Environ Toxicol Chem 37:1723-1733 | doi:10.1002/etc.4125, PMID 29488651 | V | 06 |
| Villeneuve et al. 2018, AOP networks II, Environ Toxicol Chem 37:1734-1748 | doi:10.1002/etc.4124, PMID 29492998 | V | 06 |
| Svingen et al. 2021, A pragmatic approach to AOP development and evaluation, Toxicol Sci 184:183-190 | doi:10.1093/toxsci/kfab113, PMID 34534351 | V | 06 |
| Edwards et al. 2016, AOPs: organising toxicological information, J Pharmacol Exp Ther 356:170-181 | doi:10.1124/jpet.115.228239, PMID 26537250 | V | 06 |
| Kleensang et al. 2014, Pathways of toxicity, ALTEX 31:53-61 | doi:10.14573/altex.1309261, PMID 24127042 | V | 06 |
| Leist et al. 2017, AOPs: opportunities, limitations and open questions, Arch Toxicol 91:3477-3505 | doi:10.1007/s00204-017-2045-3, PMID 29051992 | V | 06 |
| Wittwehr et al. 2017, Toxicol Sci 155:326-336 | doi:10.1093/toxsci/kfw207, PMID 27994170 | V (record); S (content) | 06 |
| Conolly et al. 2017, Environ Sci Technol 51:4661-4672 | doi:10.1021/acs.est.6b06230, PMID 28355063 | V (record); S (content) | 06 |
| Spinu et al. 2020, Arch Toxicol 94:1497-1510 | doi:10.1007/s00204-020-02774-7, PMID 32424443 | V (record); S (content) | 06 |
| Spinu et al. 2022, Comput Toxicol 21:100206 | doi:10.1016/j.comtox.2021.100206, PMID 35211661 | V (record); S (content) | 06 |
| Audouze et al. 2021, Front Toxicol 3:787017 | doi:10.3389/ftox.2021.787017, PMID 35295112 | S | 06 |
| Knapen 2021, AOPs and the paradox of complex simplicity, Environ Toxicol Chem 40:2950-2952 | doi:10.1002/etc.5205, PMID 34499747 | S | 06 |
| Vandenberg et al. 2016, SYRINA, Environ Health 15:74 | doi:10.1186/s12940-016-0156-6, PMID 27412149 | S | 06 |
| Paini et al. 2019, next-generation PBK models, Comput Toxicol 9:61-72 | doi:10.1016/j.comtox.2018.11.002, PMID 31008414 | S | 06 |

### E.5 Second-hand identifiers copied from Ponder files (not retrieved)

Part 03 copied these from the repository, and part 06 did not re-check them. All carry the mark U. They are cited in this report only where it says so.

| Reference | Identifier | Mark |
|---|---|---|
| Hill 1965, Proc R Soc Med 58:295-300 | doi:10.1177/003591576505800503, PMID 14283879 | U |
| Phillips and Goodman 2004, Epidemiol Perspect Innov 1:3 | doi:10.1186/1742-5573-1-3 | U |
| Fedak et al. 2015, Emerg Themes Epidemiol | doi:10.1186/s12982-015-0037-4, PMID 26425136 | U |
| Ioannidis 2016, Stat Med | doi:10.1002/sim.6825, PMID 26646432 | U |
| Collier 2003, structured expert judgment | doi:10.1080/713610016 | U |
| Burgoon et al. 2020, Risk Anal | doi:10.1111/risa.13423, PMID 31721239 | U |
| Jaworska et al. 2015, Arch Toxicol | doi:10.1007/s00204-015-1634-2, PMID 26612363 | U |
| Moe et al. 2021, Integr Environ Assess Manag | doi:10.1002/ieam.4348, PMID 32965776 | U |
| Guyatt et al. 2011, GRADE 1, J Clin Epidemiol | doi:10.1016/j.jclinepi.2010.04.026, PMID 21195583 | U |
| Rooney et al. 2014, OHAT, Environ Health Perspect | doi:10.1289/ehp.1307972, PMID 24755067 | U |
| Woodruff and Sutton 2014, Navigation Guide | doi:10.1289/ehp.1307175, PMID 24968373 | U |
| Rhomberg et al. 2013, weight-of-evidence frameworks | doi:10.3109/10408444.2013.832727, PMID 24040995 | U |
| Smith et al. 2016, key characteristics of carcinogens | doi:10.1289/ehp.1509912, PMID 26600562 | U |
| VanderWeele 2016, mediation analysis | doi:10.1146/annurev-publhealth-032315-021402, PMID 26653405 | U |
| Lawlor, Tilling and Davey Smith 2016, triangulation | doi:10.1093/ije/dyw314, PMID 28108528 | U |
| OECD Users' Handbook supplement | doi:10.1787/5jlv1m9d1g32-en; ENV/JM/MONO(2016)12 | U |
| OECD GD 184, revised guidance on AOPs | ENV/JM/MONO(2013)6 | U |
| OECD No. 344, AOP review guidance | ENV/CBC/MONO(2021)22 | U |
| Page et al. 2021, PRISMA 2020 | BMJ 372:n71 | U |
| Rethlefsen et al. 2021, PRISMA-S | Syst Rev 10:39 | U |
| Doneva et al. 2025, StudyTypeTeller | doi:10.1017/rsm.2025.10031 | U |
| Smalheiser et al., study design indexing | arXiv:2601.18616 | U |
| NTP OHAT risk-of-bias rating tool, January 2015 | no identifier recorded | U |
| Wadden et al., SciFact-Open | arXiv:2210.13777 | U |
| Gao et al., ALCE | arXiv:2305.14627 | U |
| Min et al., FActScore | arXiv:2305.14251 | U |
| Greenberg 2009, citation distortion | BMJ 339:b2680 | U |
| LLM-assisted stance detection in scientific discourse | arXiv:2606.15566 | U |
| Sustainability plan for the AOP-KB and AOP-Wiki | doi:10.5281/zenodo.23232616 | U |

## Appendix F. What could not be retrieved

| Item | Reason or state | Effect on this report |
|---|---|---|
| Guidance Document ENV/JM/MONO(2013)6, second edition | Not fetched; Handbook is its supplement | Requirements are the Handbook's own |
| OECD Series No. 344 review guidance | Read only through the AOP-Wiki review page | No requirement attributed to its wording |
| ENV/JM/MONO(2016)12; Handbook 2.6 re-fetch | Not retrieved | Letter numbering of 2.6 taken from Ponder's citations |
| Wording of the FAIR Guiding Principles and the FAIR4RS principles | Abstracts and records only | Facet and principle names are from memory and Ponder's documents |
| Martens 2022, Ives 2017, Hill 2026 full text | Europe PMC timeouts or HTTP 503 | Abstract-level claims only |
| Mortensen 2025 final 2,392 characters, Tables 2 and 3 | Not returned in the segments | No tool-by-tool comparison made |
| Song 2026 abstract and publisher page | Not in Europe PMC record read by parts 05 and 06; publisher page HTTP 403 | Content from part 01's full-text read (V in 01; S in 05 and 06) |
| Kumar et al. AOPWIKI-EXPLORER full text; AOPXplorer paper | None found or not read | Described from search and from Mortensen 2025 |
| AOP Ontology repository licence file | HTTP 404 | Licence from the Bioregistry only |
| Licence of AOP-Wiki RDF data, AOP-DB, AOPXplorer, OHT 201, ToxTemp, identifiers.org | Not retrieved | Licence cells marked U; Ponder's own record of an RDF licence disagreement stands |
| identifiers.org registry prefixes for the four AOP namespaces | Not retrieved | Verify before wiring (action 10) |
| ECO and evidence-typing ontologies | Not searched | No statement made |
| OECD-AOP-WG organisation page | HTTP 404 | No statement made |
| arXiv items and OECD documents in Ponder's statement-engine plan | Outside Europe PMC | U in Appendix E.5 |
| Stance and entailment validation literature in biomedical evidence synthesis | Two structured searches found peripheral hits only | Kappa range from the plan stays unverified |
| Backend test suite, frontend build, any assessment run, any database | Not run by the research agents or in assembly | All Ponder statuses are readings |
