# Key Event content: what the KER run covers, and what it does not

> **Superseded in part (2026-12-22).** AOP-Wiki supplies structure only (ids, titles, level, adjacency, MIE/AO flags); its text and ratings are never read into content, prompts or outputs. The rows and additions below that describe showing AOP-Wiki values "labelled as not assessed" (short name, level, organ and cell term, components, stressors, description, how it is measured, applicability evidence text, references, associated tests; additions 1, 2 and 9) describe a premise that no longer holds: those values are blanked at fetch and the KE block no longer shows them. What remains of the block is the per-end content read from the retrieved papers, the AOPs that include the event, and the human-only fields. See `PLAN_uncertainty_statements.md`.

Written for the product owner, 2026-12-16. Answers open decision **PC-3**: Ponder shows Key Event (KE)
content read-through from KER assessments, with no KE run of its own. This report compares the sections of
an AOP-Wiki **Key Event page** against what the KER assessment run actually extracts or shows for the two
key events at the ends of the relationship, and proposes the smallest additions that make the KE content
complete.

Sources for the KE page section list: the AOP-Wiki XML schema in this repository
(`reference/aop-wiki.xsd`, the `key-event` element, lines 294-345), the Developers' Handbook section letters
already recorded in `backend/assessment/ke_topics.py` (§2A-§2K), and the live KE page layout.

## The short version

- The KER run already **reads** almost every structured KE field from the AOP-Wiki snapshot
  (`backend/agent/orchestrator.py:77-78` → `backend/sources/aopwiki/snapshot.py:452-482`) and stores it in
  the assessment payload. It then **shows almost none of it**: the KER page prints the two KE titles as
  links and nothing else (`backend/synthesis/aopwiki_page.py:489-492`).
- Nothing in the run **assesses** anything at the KE level. The three applicability axes are explicitly
  about the relationship, not about either event ("This is a question about the relationship, not about
  either Key Event on its own", `backend/assessment/prompts.py:587-700`), and they use the §3D KER
  descriptors. The §2I key-event descriptors exist in the file and are deliberately unused
  (`backend/assessment/prompts.py:182-202`).
- Four KE fields the schema declares are not parsed at all — components, stressors, references,
  associated tests. Readers for them were written and are called by nothing but a test
  (`dropped_fields.py`, since deleted: the parsers no longer read AOP-Wiki text, 2026-12-22).
- A complete KE machine already exists unused: registry, record, save path with field policy, exports
  (`backend/assessment/ke_topics.py`, `backend/models/ke.py`, `backend/synthesis/ke_page.py`,
  `backend/agent/ke_orchestrator.py`). PC-3 says do not give it a run route; the additions below reuse its
  registry, its policy labels and its query clauses from inside the KER run instead.

## Topic-by-topic

State is as of 2026-12-16 after the ten additions below were built. The last column is the
analysis made before them, kept for the reasoning.

| # | KE page topic (§) | State now | Where it was covered before |
|---|---|---|---|
| 1 | Title (§2A) | **Covered** | read `snapshot.py:468`, shown `aopwiki_page.py:489-492`, `report.py:402-403` |
| 2 | Short name (§2B) | **Covered** (shown in the KE block) | read `snapshot.py:469`; shown only as a graph node label (`api/app.py:3044`) |
| 3 | Level of biological organisation (§2C) | **Covered** (shown in the KE block) | read `snapshot.py:470`; never shown or checked in a KER run (the AOP run can infer a missing one, `agent/aop_orchestrator.py:153`) |
| 4 | Cell term / organ term (§2D) | **Covered** (shown in the KE block) | read `snapshot.py:474-475`; never shown |
| 5 | Key event components — object, process, action (§2E) | **Covered** (parsed, names resolved, shown) | not parsed into the KE structure; model and pinned vocabulary exist for the editor (`models/ke_components.py`), reader unused (`dropped_fields.py:88-109`) |
| 6 | Key event stressors (§2F) | **Covered** (parsed, shown) | not parsed for a KE; only the AOP run has declared stressors (`assessment/aop_topics.py:161`) |
| 7 | Key event description (§2G) | **Covered** (AOP-Wiki text shown, labelled not assessed; not extended by Ponder) | the AOP-Wiki text is read (`snapshot.py:471`) and used as retrieval context; never shown on the KER page, never extended or checked |
| 8 | How it is measured or detected (§2H) | **Covered** (AOP-Wiki text shown; per-end measurement items extracted with verified quotes) | AOP-Wiki text read (`snapshot.py:472`) and, in the authors' own words, "parsed and then dropped at the display layer" (`dropped_fields.py:78-85`). The run produces only *measurability constraints* for the KER (`verdict_engine.py:838,861`, shown `synthesis/report.py:202-205`). The methods catalogue is kept out of assessment by design (`backend/catalogue/methods.py`) |
| 9 | Domain of applicability — taxonomic (§2I) | **Covered at KE level** (per-end measurability rows, KE descriptors, AI-drafted) | the KER axis is §3D, relationship-level (`assessment/topics.py:66-73`, `prompts.py:157-178`); KE declared terms are prompt context only (`topic_engine.py:569-599`) |
| 10 | Domain of applicability — life stage (§2I) | **Covered at KE level** (as above) | same as above (`topics.py:83-91`) |
| 11 | Domain of applicability — sex (§2I) | **Covered at KE level** (as above) | same as above (`topics.py:74-82`) |
| 12 | Evidence supporting taxonomic applicability, free text (§2I) | **Covered** (shown, labelled as written by the AOP-Wiki authors) | read `snapshot.py:473`; never shown, never drafted |
| 13 | Regulatory significance of the AO (§2J) | **Named, human-only** (shown as "for the author to complete") | policy set to human-only in `assessment/ke_topics.py:132-135`; AO reader unused (`dropped_fields.py:164-173`) |
| 14 | References (§2K) | **Covered for new runs** (AOP-Wiki references shown; per-end paper list from statements attributed to that end) | the run builds one reference list for the whole KER; statements are not attributed to an end, so no per-KE list is possible. The KE's own wiki references are not parsed (`dropped_fields.py:63-66`) |
| 15 | AOPs including this key event (page table, with event type MIE/KE/AO) | **Covered** (`aops_containing_ke`, with MIE/KE/AO role) | the run resolves AOPs for the *relationship* only (`topic_engine.py:239-270`, `snapshot.py:342`); there is no `aops_containing_ke` |
| 16 | Key event relationships this KE is part of | **Covered** | the console builds it from the project's KER assessments (`api/project_items_routes.py:341-344, 390-398`) |
| 17 | Associated tests (schema field, empty in the pinned release) | **Covered** (parsed, shown) | reader unused (`dropped_fields.py:68-75`) |
| 18 | Validated / OECD test-guideline status of a method (§2H) | **Named, human-only** | policy set in `assessment/ke_topics.py:113-117` |
| 19 | Biological compartment, time to manifestation, generation (inside applicability) | **Partly** (parsed into the model, still not shown) | parsed into the model (`models/xsd_types.py:125-132`) and read nowhere |

Essentiality is deliberately absent from both the KE page and the KER run: the Handbook places it at the
AOP level, and that is where Ponder does it (`backend/assessment/essentiality.py`,
`assessment/aop_topics.py:106`). Nothing to add here.

## The additions, ranked

Ten, smallest first within each rank. Items 1, 2, 7, 8 and 10 cost **no extra model calls**.

1. **Show the KE fields the run already holds.** A "Key events of this relationship" block on the KER page
   and report with, per end: short name, level, organ and cell term, description, how it is measured, and
   the taxonomic-applicability evidence text — each labelled *"from AOP-Wiki, snapshot X; not assessed"*.
   Files: `backend/synthesis/aopwiki_page.py`, `backend/synthesis/report.py`. This is the single largest
   coverage gain in the list and it closes the defect the code itself names: content parsed and then
   dropped at display.
2. **Parse the four unparsed KE children**, with the readers that already exist: components
   (`biological-events`), key-event stressors, references, associated tests. One change in `_parse_ke`
   (`backend/sources/aopwiki/snapshot.py:452-482`) plus four fields on `KeyEventStructure`
   (`backend/models/xsd_types.py:151-181`). Unblocks topics 5, 6, 14 and 17 and makes a KE export
   schema-complete.
3. **One new consideration: "Key event measurability", one call per end.** Rated with the §2I key-event
   descriptors already in the file (`prompts.py:182-202`), over the corpus the three applicability axes
   have already retrieved. This is the real scientific gap: today nothing in Ponder asks whether each key
   event *can be measured* in the groups being claimed, which is the §2I question and is not answered by
   the §3D relationship call. New entry in `backend/assessment/topics.py` plus a prompt builder.
4. **Attribute each grounded statement to an end** — upstream event, downstream event, or the link —
   as one field on the extraction row contract and on `GroundedStatement`
   (`backend/models/evaluation.py:66-147`). Without it, no per-KE reference list and no per-KE evidence
   view is possible; with it, §2K per KE falls out of material already admitted.
5. **Add a measurement item to the existing passes.** For each end, extract the assay, endpoint and test
   system named in the retrieved papers, each with a verbatim quote, reusing the query clause already
   written for the KE run (`backend/agent/ke_orchestrator.py:47-51`). Writes to a per-KE field, never into
   the KER narrative. Serves §2H.
6. **Per-end rows in the applicability tables.** Extend the applicability prompt's JSON with per-event
   rows ("in which taxa / life stages / sexes has *this event* been measured"), kept separate from the
   KER rows. One prompt item in `backend/assessment/prompts.py:587-700`, no extra call. Serves §2I and
   pairs with addition 3.
7. **"AOPs including this key event".** One snapshot helper mirroring `aops_referencing_ker`
   (`backend/sources/aopwiki/snapshot.py:342-385`), returning the AOPs and the event's role (MIE / KE / AO)
   in each. Structural, no model call.
8. **Run the modularity lint on each end's description** (`backend/assessment/modularity_lint.py`) and show
   the warning: a stressor-framed or multi-event KE description is a reusability defect the Handbook cares
   about. Free check.
9. **Label every KE value with its policy**, reusing `FIELD_POLICY` and the wording of
   `KeFieldValue.label()` (`backend/assessment/ke_topics.py:146-154`, `backend/models/ke.py:81-92`), so an
   ingested AOP-Wiki value can never be read as a Ponder finding.
10. **Name the two human-only fields rather than hide them.** Regulatory significance of the AO (§2J) and
    the validated / test-guideline status of a method (§2H) appear on the KE block as "for the author to
    complete". Ponder must not draft either; an absent section reads as a section with nothing to say.

## What was built

All ten, on branch `project-console`. Tests: `tests/unit/test_ke_topic_gap.py`.

Additions 1, 9 and 10. The block "Key events of this relationship" (`backend/synthesis/ke_block.py`), on the KER
   page (`rel_key_events`) and in the report. Every AOP-Wiki value carries "From AOP-Wiki, snapshot X: ...;
   not assessed by Ponder", worded from `FIELD_POLICY` and `KeFieldValue.label()`. The two human-only
   fields are named, "For the author to complete".
Addition 2. `KeyEventStructure` gains components, stressors, references and associated tests, read in
   `_parse_ke` with the NA-08 readers; names are looked up in the snapshot vocabulary.
Additions 3, 5 and 6. One model call per end (`backend/assessment/ke_content.py`, prompt `ke_content`), run with the
   applicability axes over the passage store the run already built. It gives the §2I measurability call
   with the Key-Event descriptors, per-group rows (taxon, life stage, sex), and the assay, endpoint and
   test system the papers name. A measurement item whose quote is not found in the retrieved text is
   dropped and counted. Stored on `EvaluationRecord.ke_content`, not in `topic_results`. Not a
   rating, no override path. Per-end rows are part of this call and not of the KER applicability prompt, so
   they cannot mix with the KER rows.
Addition 4. `GroundedStatement.ke_end` (upstream, downstream, link), asked for in both extraction row contracts and
   the statement tool; the KE block lists the papers whose statements concern that end alone. Statements
   from earlier runs carry none.
Addition 7. `AopWikiSnapshot.aops_containing_ke`, with the event's role (MIE, KE, AO) in each AOP.
Addition 8. `lint_key_event` over each end's description, shown as a warning.

No dynamic or quantitative modelling is built: what the papers report is extracted with its quote.

## What this does not change

- No KE run route, per PC-3. Every addition lands inside the KER run or in the rendering of what it
  already holds.
- No ratings on key events, per PC-5. Addition 3 produces a §2I evidence call on *measurability*, which is
  a Handbook field of the KE page, not a weight-of-evidence rating of the event.
- Nothing here writes to AOP-Wiki, and nothing here changes the KER weight-of-evidence calls.
