# Plan: the catalogue of methods for quantifying key events

*One consolidated document. Part A: requirements and plan. Part B: what may be reused and how it is stored. Prepared 2026-12-16 by the agent team (aop-wiki specialist and data steward) from a read of the repository; nothing in it was built except the removal of the AOP-Wiki method writer (section A.2, point 1).*

## Summary and decisions for the owner

**What it is.** A catalogue of methods for quantifying key events (KEs), with its own tab in the console. A user
explores methods and sees which assessed KEs each method can measure. A method row carries its name, a short
description, what is measured, limit of detection, limit of quantification, dynamic range, controls,
reproducibility, regulatory status, test system, sample matrix, throughput, reporting quality and full
provenance (source, PMCID or DOI, locator, licence, extractor, confidence). Rows come from two places only:
papers that Ponder reads, and links to Methods2AOP resources (CC BY 4.0, credit kept beside the data).

**Rules already settled (2026-12-16).**
1. AOP-Wiki supplies ids, titles, adjacency and level, never method text. The old writer, its routes and its
   table are removed (done on `dev`).
2. The catalogue starts empty and lists only KEs that Ponder has assessed.
3. Methods are linked and extracted with their source, never copied from AOP-Wiki.
4. The prototype table is a layout template. None of its content is reused.
5. The tab follows QL-1: nothing is readable by a non-member of a project.

**Phases.** 1: read-only Methods tab. 2: refuse `aopwiki_authoritative` on a method row. 3: migrations and the
curation screen. 4: extraction from papers in the assessment run. 5: KE coverage view and export.

### Decisions taken by the owner (2026-12-16)

| # | Answer | What it means for the build |
|---|---|---|
| D1 | **C** | Every catalogue row is visible to every signed-in approved user. A row holds method facts, a link and a locator with the quote hash (QL-2). A quote from an article is cut to the release limit for readers outside the project that assessed the KE, as QL-1 and the licence rule require. |
| D2 | **B in the user console, A in the project console** | The user console lists the Methods2AOP reference methods (links, not tied to KEs). The project console shows methods only under KEs that the project has assessed. |
| D3 | **A** | Curators and above see draft rows. |
| D4 | **A** | Units as text plus an optional unit ontology term. |
| D5 | **A** | Export as CSV and JSON in phase 1. |
| D6 | **A** | A method outside a KE's stated domain is shown with a label. |
| D7 | **A** | Extractor confidence appears only in the provenance panel. |
| D8 | **A** | Rows built from Methods2AOP carry a second line, "Adapted by Ponder", that states the changes. |
| D9 | **A** | Two licence fields per row: `source_licence` and `contribution_licence`. |
| D10 | **C** | The VERIFY items in Part B wait for counsel. No fetch pass now. |
| D11 | **A** | The ten counsel questions in B.10 go into `reference/licensing/licensing_decisions_2026-12-16.md` as section 10. |
| D12 | **C** | Build all five phases in order. |

#### Owner answers of 2026-12-17

1. The old catalogue routes (`/catalogue/methods`, `/catalogue/methods/{id}`, `/catalogue/key-events/{ke}/methods`) follow the same rule as the Methods tab: they list only key events that a project has assessed. A row linked to no such key event is a 404.
2. **D1 C is narrowed.** A user sees catalogue rows, and the key-event list in the user-console explorer, only for key events assessed in projects the user is a member of. An administrator sees all, as elsewhere in the app. The Methods2AOP reference list (`/catalogue/reference-methods`, links not tied to key events) stays visible to every approved user. The quote cut for readers outside the originating project stays as a second line of defence, and QL-1 (sharing off) stands.
3. `aopwiki_authoritative` is refused on the method-to-key-event link as well as on the method row (`record_observation`).

### Decisions that were offered (kept for the record)

Each row gives the options and my recommendation (**Rec**). Defaults apply if you do not answer.

| # | Decision | Options | Rec |
|---|---|---|---|
| D1 | Who sees catalogue rows (OD-M1) | **A.** Seeded Methods2AOP link rows visible to every signed-in approved user; rows extracted from papers visible only inside the project that assessed the KE. **B.** Everything project-scoped. **C.** Everything visible to all approved users | A. Seeded rows are links to CC BY data and hold no project content; extracted rows hold quotes from articles |
| D2 | Seeded Methods2AOP rows and the rule "only assessed KEs" | **A.** A seeded row shows only under a KE that has been assessed. **B.** A separate "Methods2AOP reference" list of links, not tied to KEs, next to the KE view | A. B only if you want to browse methods before any assessment exists |
| D3 | Draft rows (OD-M2) | **A.** Curators and above see drafts. **B.** All project members see drafts, marked draft | A |
| D4 | Units (OD-M3) | **A.** Text plus an optional unit ontology term. **B.** Text only. **C.** Unit ontology term required | A |
| D5 | Export in phase 1 (OD-M5) | **A.** CSV and JSON. **B.** Add the EMOD-named view now | A |
| D6 | A method outside a KE's stated domain (OD-M6) | **A.** Show it with a label. **B.** Hide it behind a filter | A. Hiding loses the mismatch a reviewer needs to see |
| D7 | Extractor confidence (OD-M7) | **A.** Shown only in the provenance panel. **B.** Shown on every row | A. A number on every row reads as a rating |
| D8 | Attribution for adapted rows | **A.** Add a second line "Adapted by Ponder" stating the changes (cells mapped to columns, spacing normalised, a PMID moved, Direction mapped to a closed value). **B.** Keep "content unchanged" only | A. CC BY 4.0 requires stating changes; B would be wrong for catalogue rows |
| D9 | Licence fields per row | **A.** Two fields: `source_licence` (the paper or dataset) and `contribution_licence` (Ponder's own row). **B.** One field | A. Overlaps with the licence items B4-i and C1-i in the counsel document |
| D10 | Unverified licence statements (the VERIFY marks in Part B) | **A.** Authorise a fetch pass to check Zenodo, the article page, ontology licences and the CAMERA and CEBS terms. **B.** Check by hand. **C.** Wait for counsel | A |
| D11 | Counsel questions on the catalogue (ten, in B.10) | **A.** Add them to `reference/licensing/licensing_decisions_2026-12-16.md` as section 10. **B.** Keep them in this plan until the meeting | A |
| D12 | When to build | **A.** Phases 1 and 2 now on `dev`; extraction (phase 4) when the first new assessment runs. **B.** Wait until phase 3 is approved. **C.** Build everything in order | A |


Decisions:
D1 - C
D2 - B in the user console. A in the project console.
D3 - A
D4 - A
D5 - A
D6 - A
D7 - A
D8 - A
D9 - A
D10 - C
D11 - A
D12 - C



Decision **QL-3** (2026-12-16). Written 2026-12-16 in the `dev` worktree, docs only.
Licensing and what may be reused from Methods2AOP: Part B of this document
(data-steward lane). This file does not repeat it.

**Absolute rule, applied throughout.** AOP-Wiki supplies structure only: key-event ids, titles,
adjacency and level of biological organisation. No AOP-Wiki text is method content and no AOP-Wiki text
is evidence for a method. The attached prototype (`catalog_prototype.tsv`) was derived from AOP-Wiki
"How It Is Measured or Detected" prose, so its rows show the shape wanted and none of its content may
be loaded.

**Second rule, from the owner's standing scope note.** Ponder builds no dynamic or quantitative model.
A quantification model or parameter in this catalogue is extracted from a database or from a paper,
with its quote and its source, or it is absent.

## Owner rules of 2026-12-16 (they override anything below that conflicts)

1. **No AOP-Wiki content, ever.** AOP-Wiki supplies ids, titles, adjacency and level only. The
   `measurement-methodology` paragraphs are not read, proposed from, stored or shown. The writer and its storage
   are removed (OD-M4).
2. **The catalogue starts fresh and lists only assessed KEs.** A KE appears in the catalogue after Ponder has
   assessed it in a project. Nothing is pre-filled for the other KEs of AOP-Wiki.
3. **Methods are linked, not copied.** A method row comes from a paper Ponder has read (with PMCID or DOI,
   locator and licence) or is a link to a Methods2AOP resource, within the licence limits in
   Part B of this document.
4. **The prototype table is a layout template only.** No method name, description, type or key characteristic
   from it is reused.

## 1. Purpose and users

The catalogue answers two questions that nothing in Ponder answers today: *how is this key event
measured, by what, with what performance*, and *which key events can this method measure*. It is a
descriptive register, kept out of weight of evidence (NM-08): it never rates a KER and never asserts
that a method is good.

| User | What they come for |
|---|---|
| AOP author | For a KE being assembled: the candidate assays, their readouts and their test systems, with the paper beside each. |
| Reviewer (OECD Series No. 344 reading) | Whether the measurements cited for a KE exist, in which system they were demonstrated, and whether any carries a test guideline. |
| Method owner or assay developer | Which key events their method has been linked to, and on what quoted basis. |
| Project member planning work | Which KEs of their AOP have no method on record: the measurement gap. |
| Tool curator | The queue of model-drafted rows waiting for a person. |

Out of scope: dose-response fitting, assay selection advice, any statement that a method is
fit for a regulatory purpose, and anything written back to AOP-Wiki.

## 2. What already exists

Built in phases 5 and 7F and in the KE-topic work; this plan extends it rather than starting again.

| Piece | Where |
|---|---|
| Method row, reuse links, identifiers (`PM…`), curation gate | `backend/store/catalogue_db.py`, `backend/catalogue/store.py`, `method_ids.py` |
| EMOD/Methods2AOP columns, observations, test systems, references, PROV-O | `backend/store/methods_db.py`, `backend/catalogue/methods.py` |
| Authority ladder and export floor | `backend/catalogue/authority.py` |
| Source and licence register | `backend/catalogue/sources.py`, table `source_record` |
| Methods2AOP seed (58 fields, 4 worked examples) | `backend/catalogue/seed_methods2aop.py`, `docs/data/methods2aop/` |
| Read-only API, one write route | `backend/api/catalogue_routes.py`, policy rows `backend/api/policy.py:37-51` |
| Per-end measurement extraction inside the KER run | `backend/assessment/ke_content.py` (assay, endpoint, test system, quote) |
| Framework reference pass | `reference/METHOD_REPORTING_FRAMEWORKS.md` |

Two defects were found.

1. **`backend/catalogue/wiki_spans.py` (NM-06) structured methods out of AOP-Wiki
   `measurement-methodology` text.** That is what the absolute rule forbids. **Done 2026-12-16:** the module,
   the `/catalogue/drafts` routes and the `wiki_span` table are removed (migration 37), with a guard test.
2. **`authority='aopwiki_authoritative'` must never appear on a method row.** It is reachable through
   `set_emod_fields`. Refuse it at the method writer, with a test.

There is no frontend. Nothing in `frontend/src` mentions the catalogue.

## 3. The record

Field sources: Methods2AOP workbook (what Ponder seeds), OECD GD 211 (describing non-guideline in vitro
test methods), GD 34 (validation principles: defined endpoint, protocol, within- and between-laboratory
reproducibility, predictive capacity, applicability domain), OHT 201 (reporting), and the audit finding
**TX-16** (`docs/audit/2026-12-02/lane_research_usage.md:884`), which already called for a closed
validation vocabulary, a guideline number, units and a demonstration domain.

Why these and not the AOP-Wiki field: the Developers' Handbook says §2H "is not intended to provide
detailed protocols but to capture the type of output that can be employed to evaluate the KE". The
catalogue holds what that field was never meant to hold, and it holds it per method, not per KE.

**Fill column:** `auto` = Ponder extracts it with a verified quote; `auto+` = extracted as a candidate
and not usable until a person confirms; `human` = a person enters it, Ponder never drafts it.

### 3.1 Identity and description

| Field | Req. | Why | Fill | Today |
|---|---|---|---|---|
| `public_id` (`PM…`) | yes | citable like a statement | auto | yes |
| `title` | yes | the method's name as the source uses it | auto | yes |
| `description` | yes | one or two sentences, descriptive | auto | yes |
| `measurement_principle` | yes | what physical or biological principle the readout rests on; GD 211's "scientific principle". Two assays with the same name and different principles are different methods | auto | **new** |
| `method_kind` | yes | assay, imaging, sequencing, other; drives the id letter | auto | yes |
| `study_type` | yes | Methods2AOP tier 1: in vitro, in vivo, in silico, in chemico, human, ecological, other/unclear | auto | yes |
| `classification`, `external_assay_id` | no | grouping and the id in another register | auto | yes |

### 3.2 What is measured

| Field | Req. | Why | Fill | Today |
|---|---|---|---|---|
| `endpoint_curie` / `endpoint_free_text` + `endpoint_is_free_text` | yes (one of) | the targeted endpoint; free text must be flagged, or an unresolved string reads as a term | auto | yes |
| `analyte` | no | the entity actually measured (protein, transcript, ion current). "CYP19A1 activity" and "CYP19A1 mRNA" are different events (TX-16) | auto | **new** |
| `detection_technology`, `instrument` | yes / no | EMOD Assay fields; how the readout is detected and on what | auto | yes |
| `readout_units` | no | a KER's quantitative-understanding call cannot be read without the unit. UO CURIE where it resolves, text beside it | auto | **new** |
| `biological_action` | no | direction the method reads, EMOD BiologicalActionEnum | auto | yes |
| `level_of_organisation` | no | molecular, cellular, tissue, organ, individual, population. Taken from the **KE** (AOP-Wiki structure) when the method is linked, never invented for the method | auto (structure) | **new** |

### 3.3 Performance

Absent from the Methods2AOP workbook and from the AOP-Wiki field, and the reason the owner asked for
the catalogue. A method that cannot resolve the effect size of interest is not fit for the KE.

| Field | Req. | Why | Fill | Today |
|---|---|---|---|---|
| `limit_of_detection` | no | lowest level distinguishable from blank; sets whether a "no change" result is informative | auto | **new** |
| `limit_of_quantification` | no | lowest level reportable with stated precision; the floor of any dose-response claim | auto | **new** |
| `dynamic_range` | no | the span over which the readout is proportional; a KE change outside it is unmeasurable | auto | **new** |
| `precision_note` | no | CV, replicates, or whatever the paper states, verbatim | auto | **new** |

Each is stored as `*_text` (the source's own words, with quote) plus optional `*_value` and `*_unit`
parsed from it. Only the text is required to be present; the parsed pair is a convenience and is never
inferred when the text does not state it. No value is ever computed, converted or extrapolated.

### 3.4 Controls and reproducibility

GD 211 and GD 34 treat these as part of describing a method at all, not as extras.

| Field | Req. | Why | Fill | Today |
|---|---|---|---|---|
| `control_positive`, `control_negative`, `control_vehicle` | no | without them a reported change has no reference; the vehicle also fixes the solvent, which Methods2AOP carries as "Solvent (was vehicle)" | auto | **new** |
| `reference_compounds` | no | the proficiency chemicals a guideline method is checked against | auto | **new** |
| `reproducibility_within_lab`, `reproducibility_between_lab` | no | GD 34's two reproducibility criteria; "validated" means little without them | auto | **new** |
| `ring_trial_ref` | no | source id of the inter-laboratory study, when one exists | auto+ | via `catalogue_method_ref` |

### 3.5 Regulatory status

| Field | Req. | Why | Fill | Today |
|---|---|---|---|---|
| `validation_status` | yes | closed vocabulary (TX-16): `oecd_tg`, `iso_or_cen`, `validated_not_tg`, `published_method`, `single_use`, `unknown`. `unknown` is a recorded answer | **human** | partial |
| `test_guideline` | no | the number itself; a regulator checks TG 455, not the word "validated" | auto+ | yes |
| `regulatory_acceptance_note` | no | acceptance under one framework is not acceptance under another | human | **new** |

Validation status is conferred by a process (TG adoption, an EURL ECVAM or equivalent validation study),
not by a sentence in a paper. Ponder may extract a candidate guideline number with its quote; the status
itself stays human, which is also how `backend/assessment/ke_topics.py:113-117` already treats it.
A Ponder draft never claims OECD status for anything, as recorded in commit `7a8d4dd`.

### 3.6 System, matrix, throughput

| Field | Req. | Why | Fill | Today |
|---|---|---|---|---|
| `catalogue_test_system.*` (taxon, strain, sex, life stage, cell, cell line, organ, culture mode, exposure route) | one row required | an assay in a cell line is not the same measurement as in tissue | auto | yes |
| `demonstrated_taxon`, `demonstrated_life_stage` | no | TX-16's hazard: a method demonstrated in rat offered for a KE whose domain is human, with nothing recording it. Separate from the test system, which is the system of one run | auto | **new** |
| `sample_matrix` | no | plasma, brain homogenate, culture medium; LOD and LOQ are matrix-specific | auto | **new** |
| `throughput` | no | single sample, low, medium, high throughput; decides whether a method can serve screening | auto | **new** |

### 3.7 Reporting quality

Not a score of the method. A statement of how completely this row is filled, so a reader can tell a
thin row from a poor method.

| Field | Why | Fill |
|---|---|---|
| `missing_required` (derived) | already computed by `methods.missing_required`; extend to the fields above | auto |
| `completeness_profile` (derived) | which of the field blocks 3.1 to 3.6 are populated | auto |
| `limitations` | GD 211's limits of applicability, and Methods2AOP's "Other Limitations", in the source's words | auto |
| `interference_note` | known interferences the source states (for example butyrylcholinesterase in a cholinesterase assay) | auto |

### 3.8 Provenance

Present and unchanged: `source_pmcid`, `source_pmid`, `source_doi`, `source_id` (→ `source_record`,
which carries licence, licence source, access date, checksum and attribution), `quote`, `paragraph_id`,
`jats_sha256`, `prompt_id`, `prompt_sha256`, `model`, `run_id`, `extracted_at`, `authority`,
`share_state`, `curated_by`, `curated_at`, plus `catalogue_provenance` rows per change.

Three additions:

| Field | Why |
|---|---|
| `extraction_version` | the catalogue schema and prompt generation a row was written under, so a re-extraction can be told from an edit |
| `quote_sha256` | QL-2's verification of a cut quote, same treatment as statements |
| `extractor_confidence` | qualitative only (`high`, `medium`, `low`), never a number. A numeric confidence from a model reads as a measurement and is not one |

Per-field quoting: every field in 3.2 to 3.7 that Ponder fills carries the paragraph id and quote it
came from, in a `catalogue_method_field` side table, not one quote for the whole row. A row whose
performance figures cannot be quoted keeps the fields empty.

## 4. The method-to-KE link, and the reverse view

The link is `method_ke_link`, already carrying `relation` (measures, perturbs, reports), `polarity`
(supports, null, contradicts), `direction`, `relevance` (direct, indirect, unrated),
`proxy_for_effect`, `status` (proposed, confirmed, rejected), `authority`, `quote`, `paragraph_id`,
`source_id`, `confirmed_by`.

| Addition | Why |
|---|---|
| `ke_component_ref` | Methods2AOP is explicit that the effect is about a Key Event **Component**, not the KE as a whole; `ke_component` already stores object and process (NO-03) |
| `domain_match` (derived: `within`, `outside`, `unknown`) | compares `demonstrated_taxon` and `demonstrated_life_stage` with the KE's authored applicability; an outside-domain method is labelled on display, never silently offered (TX-16) |
| `strength` | qualitative, three values, and it is the strength of the **link claim** (how directly this method reads this KE), never a weight of evidence for a KER. A numeric score is refused |

Strength is not essentiality and not empirical support. Essentiality sits at the AOP level in the
Handbook and in Ponder (`backend/assessment/essentiality.py`); nothing in this catalogue touches it.

**The reverse view** is the one the owner asked for: open a method, see every KE it can measure, with
the relation, the polarity, the status and the quote for each. `key_events_for_method` returns the ids
today; the view needs the KE title, level and the AOP it belongs to, all from AOP-Wiki structure.

**Coverage view**, built from the same join: for a project's AOP, which KEs have no confirmed method.
This is the measurement gap and it is read-only arithmetic over the links.

## 5. Extraction in the assessment pipeline

The pipeline already extracts per-end measurement items in `backend/assessment/ke_content.py`: assay,
endpoint, test system, pmcid and a quote verified against the retrieved passage. Those items are stored
on the evaluation record and go no further. This plan promotes them.

1. **One schema.** Extend the `ke_content` measurement item, or add a second pass with the existing
   `methods_extract` prompt (`backend/catalogue/prompt.py`), to ask for the 3.2 to 3.7 fields. One
   prompt, registered, with its sha256 on every row it produces.
2. **Validation at the boundary.** Every item needs a quote that is found verbatim in a retrieved
   passage of the paper it names; items that fail are dropped and counted, as `verified_measurements`
   already does. Closed vocabularies (`study_type`, `method_relevance`, `observation_polarity`,
   `validation_status`) are checked against `backend/vocab/terms.py` and an unknown value is refused,
   not coerced.
3. **No AOP-Wiki text enters.** The prompt is given the KE id, title and level only. The AOP-Wiki
   measurement paragraph is not in the context and is not quotable; the old wiki writer is removed (§2).
4. **Rows enter as drafts.** `authority='ponder_llm_proposed'`, `status='proposed'`,
   `share_state='draft'`. The authority ladder already keeps them out of exports below the floor.
5. **Human verification.** A curation screen lists proposals with `missing_required`, the quote, the
   paper and the licence, and a person confirms, edits or rejects. Confirmation names the person
   (existing `confirm_observation` and `curate`). Only `validation_status` and
   `regulatory_acceptance_note` are human-entry fields; the rest are confirm-or-correct.
6. **Reuse, not copies.** The existing matcher links a second KE to the same method row. A false merge
   is worse than a duplicate, so the matcher stays conservative and a curator merges by hand.

## 6. External links to Methods2AOP

The catalogue carries metadata and links out; it does not mirror the collaboration's resources.

| Link | Target |
|---|---|
| The seed record | doi:10.5281/zenodo.18400991 (version DOI, never the concept DOI) |
| The paper | doi:10.12688/f1000research.172881.2 |
| The field list behind a curation screen | `GET /catalogue/fields`, with the CC BY attribution string it already returns |
| Ontology sources per field | `docs/data/methods2aop/ontology_sources.tsv` prefixes and their browsers |
| Related method collections the paper names | CAMERA (`camera.niehs.nih.gov`), CEBS (`cebs.niehs.nih.gov`), as named links only; no field mapping exists for either |

Every surface showing seeded content shows the CC BY credit beside it. There is no per-method URL in
the Methods2AOP record, so a seeded row links to the record and names its sheet and example, not to a
page that does not exist. Reuse limits are in Part B.

## 7. The console tab

A seventh tab in `frontend/src/components/Console.tsx` (`TABS`, line 45), `admin: false`, labelled
**Methods**, addressable at `#/console/methods` and `#/console/methods/<public_id>` through the
existing hash router.

**Explore.** One table: public id, title, study type, detection technology, endpoint, test system,
validation status, KEs linked, authority badge, completeness. Sorted by public id, paged at the
API's existing cap.

**Filter.** Key event (id or title), level of organisation, test system (taxon, cell line),
study type, method kind, validation status including "has a test guideline", authority, polarity,
relevance, and "has LOD/LOQ". Filters are server-side on the existing routes; the authority floor
stays applied in the route, not in the client.

**Detail.** The record by block (3.1 to 3.8), each extracted field with its quote, paragraph id and
source, the licence of that source, the KE links with relation, polarity, relevance, domain match and
status, the test systems, the references by role, and the provenance history. A draft row is marked
as a draft on every surface, including print.

**Export.** CSV and JSON of the filtered set, and the EMOD-named view (`catalogue_assay`,
`catalogue_observation`) for interoperability. Exports carry the authority of each row, the source
licence, the attribution string for seeded rows, and no quote longer than the licence allows
(the existing quote-release function decides). Draft rows are excluded unless the caller asks and may.

**Accessibility.** Follows what the console already does: a real `<label>` bound by id on every
filter, `aria-current` on the selected tab, `nav aria-label`, the scroll cue on wide tables, the
narrow-viewport layout from `useNarrow`, and no colour-only state (the authority and draft badges
carry text).

**Permissions.** Default deny, as now. Under **QL-1** nothing is readable by a non-member:

| Row kind | Who may read |
|---|---|
| Seeded Methods2AOP reference rows and the field list | any approved user (installation reference data, published under CC BY) |
| Rows extracted from a project's papers | members of a project the row is linked to, through `project_items` with `item_kind='catalogue_row'`, which already exists |
| Draft and rejected rows | members with curator or full access in that project |

Confirming, editing and rejecting need full access or curator in the project; `POST
/catalogue/drafts/{id}/confirm` keeps naming the caller. Whether the catalogue is project-scoped at
all is OD-M1 below.

## 8. Data model and migration

New migrations start at **37** (the console took 33 to 36). All in `assessments.duckdb`; the other two
files are untouched, and `backend/store/catalogue_map.py` gains the new table names.

| # | Change | File |
|---|---|---|
| 37 | `catalogue_method`: measurement principle, analyte, units, performance text and parsed pairs, controls, reproducibility, validation status, throughput, sample matrix, demonstrated domain, limitations, extraction version, quote hash, extractor confidence | assessments |
| 38 | `catalogue_method_field`: per-field quote, paragraph id, source id, confidence | assessments |
| 39 | `method_ke_link`: `ke_component_ref`, `strength` | assessments |
| 40 | Backfill: `quote_sha256` from the stored quote; `validation_status='unknown'` on every existing row | assessments |

Each follows the existing idempotent pattern (`_add_columns`, read the catalogue first, `NOT NULL
DEFAULT` so an existing row reads as a recorded default). No column is dropped. `statements.duckdb`
and `users.duckdb` change not at all; project scoping reuses `project_items`, so no new project column
and no foreign key across files.

`docs/DATA_DICTIONARY.md` is regenerated from `backend/store/data_dictionary.py` in the same commit,
which is what the existing test enforces.

## 9. Tests and acceptance

| Test | Asserts |
|---|---|
| `test_catalogue_no_wiki_text.py` | no method row's quote or field text can be sourced from an AOP-Wiki snapshot; `propose_structuring` is gone or refuses; `authority='aopwiki_authoritative'` on a method row is refused |
| `test_methods_catalogue.py` (extend) | a row missing a required field is reported by `missing_required` and refused by `assert_complete`; a row with no quote is refused |
| `test_ke_methods.py` (TX-16) | `validation_status` outside the vocabulary is refused; a TG number resolves with `test_guideline` set; an undetermined status stores `unknown` and is never promoted; a method outside the KE's authored domain renders with an out-of-domain label |
| `test_catalogue_extraction.py` | an item whose quote is not in the retrieved passage is dropped and counted; no numeric confidence is stored; a proposal enters as draft at `ponder_llm_proposed` |
| `test_catalogue_api.py` (extend) | every filter is applied server-side; no route returns a row above its effective authority; a non-member gets 403 for a project-scoped row while sharing is off |
| `test_catalogue_export.py` | exports carry authority, source licence and the seed attribution; drafts are excluded by default; no quote exceeds the licence cap |
| `test_migrations.py` (extend) | 37 to 40 apply to an empty file and to one with rows, twice, with identical results |
| frontend `Methods.test.tsx` | tab renders, filters have bound labels, draft badge carries text, deep link to a method opens its detail |

**Done when:** a user opens the Methods tab, filters to a key event, reads a method's record with every
extracted field beside its quote and source, follows the reverse view to the other KEs that method can
measure, sees which KEs of their AOP have no method, and exports the filtered set with licence and
authority intact; no row anywhere carries AOP-Wiki text as content; the backend and frontend suites pass.

## 10. Phases

Smallest useful first. Each ships alone.

| Phase | Content |
|---|---|
| **1** | Read-only Methods tab over the rows that already exist (the four seeded examples), with explore, filter, detail, export, accessibility and the QL-1 scoping. No new column. Delivers the surface the owner asked for and shows what curation would curate. |
| **2** | The two defects in §2: the AOP-Wiki proposal writer is already removed (done); refuse `aopwiki_authoritative` on a method row, with its test. |
| **3** | Migrations 37 to 40 and the curation screen: required-field reporting, per-field quotes, provenance panel, confirm, edit, reject. |
| **4** | Extraction from papers in the assessment pipeline (§5), proposals queue, reuse matching. |
| **5** | The KE coverage view, the reverse view enriched with AOP-Wiki structure, and the EMOD-named export. |

## 11. Open decisions for the owner

| # | Question | Default if unanswered |
|---|---|---|
| OD-M1 (D1) | Is the catalogue installation-wide reference data, or project-scoped? Proposal: seeded rows installation-wide, extracted rows project-scoped. | the proposal |
| OD-M2 (D3) | May a project member with read-only access see draft rows, or only curators and above? | curators and above |
| OD-M3 (D4) | Units: resolve to UO CURIEs where possible, or keep text only in phase 3? | text plus optional CURIE |
| OD-M4 | Decided 2026-12-16: `backend/catalogue/wiki_spans.py` and the `wiki_span` storage are deleted outright. | decided |
| OD-M5 (D5) | Export formats for phase 1: CSV and JSON only, or add the EMOD view straight away? | CSV and JSON |
| OD-M6 (D6) | A method outside a KE's authored domain: label it, or hide it behind a filter? | label it, never hide |
| OD-M7 (D7) | Does `extractor_confidence` appear in the interface at all, or only in provenance? | provenance only |
| OD-M8 | Decided 2026-12-16: AOP-Wiki "How It Is Measured or Detected" text never appears in the catalogue, as a row or as context. | decided |

---

## Part B. What may be reused, and how it is stored

*Licensing statements about the public Methods2AOP pages were not checked against the live pages by the agent; they are marked VERIFY where unverified.*


Prepared 2026-12-16, data-steward lane. Worktree `ponder-dev`, branch `dev`. Docs only; nothing committed.

This note is a stewardship reading, not legal advice. Licence determinations belong to institutional
counsel (section 9). Every licence, citation or fact that I could not read in the repository or fetch
is marked **VERIFY**. No web tool was available in this lane, so no public Methods2AOP page was
fetched in this pass; everything below about the public record comes from files already in the repo,
which record their own fetch dates.

### B.1 Verdict

1. The Methods2AOP supplementary workbook and the paper are both recorded as CC BY 4.0 and the repo
   already holds a pinned, checksummed TSV conversion with the credit beside it. Reuse is free with
   attribution, a licence link and an indication of changes.
2. The catalogue must take its method content from two places only: Methods2AOP, and short facts
   extracted from papers. AOP-Wiki serves as structure (ids, titles, adjacency, level) and nothing else.
3. The prototype `catalog_prototype.tsv` has to be rebuilt, not cleaned (section 7).
4. Two items in the repo broke the absolute rule or the attribution rule (B.8): `backend/catalogue/wiki_spans.py`
   (removed) and the "content unchanged" attribution string (to be corrected before the console tab is built).

### B.2 What was read, and what was run

| Item | Status |
|---|---|
| `docs/data/methods2aop/README.md`, `MANIFEST.json`, `ontology_sources.tsv`, head of `fields.tsv`, matches in `examples.tsv` | Read |
| `backend/catalogue/seed_methods2aop.py`, grep of `store.py` | Read |
| `reference/METHOD_REPORTING_FRAMEWORKS.md`, `docs/SOURCES.yaml` Methods2AOP entries | Read |
| `reference/licensing/licensing_decisions_2026-12-16.md` (to line 2239 of 2718; B4, B6, C1, C4 relevant), `reference/licensing/licensing_inventory_2026-12-10.md` (to line 130), `docs/roadmap/DECISIONS_quote_licence.md` (head), `PLAN_fulltext_cache.md` (head) | Read |
| `scripts/convert_methods2aop_seed.py` | Not opened; its behaviour is taken from the README that describes it |
| Zenodo record, F1000Research page, any Methods2AOP repository, ontology licences | Not fetched. VERIFY |
| Test suite, `make seed-verify`, the seed | Not run |

Statuses of the repo's own records: the Zenodo file was fetched and hashed on 2026-12-11
(`docs/SOURCES.yaml`, `verified: full`). The paper's JATS XML was fetched on 2026-12-14
(`METHOD_REPORTING_FRAMEWORKS.md`), but `docs/SOURCES.yaml` lines 59-68 still say `verified: summary`
and "the agents did not fetch it". That entry is out of date and should be corrected by whoever owns
the register.

### B.3 Methods2AOP: free to reuse, per component

All "CC BY 4.0" entries below come from the repo's records of the Zenodo `license.id` field and from
the paper's stated licence. I did not re-read the licence statement on either page in this pass.
VERIFY both before release.

CC BY 4.0 obligations that apply to every row of the table: credit the creators and give the title and
source; link to the licence; indicate whether changes were made; do not suggest the creators endorse
Ponder; apply no further legal or technical restriction to the licensed material itself.

| Component | What it is in the repo | Licence | Reuse verdict | Attribution and conditions |
|---|---|---|---|---|
| Data tables (`fields.tsv` 58 rows, `examples.tsv` 109 rows, `ontology_sources.tsv` 15 rows) | Format conversion of `Methods2AOP_SUPPLEMENTAL_v2.xlsx`, doi:10.5281/zenodo.18400991 | CC BY 4.0 (Zenodo metadata, recorded 2026-12-11) | Free | The string in `MANIFEST.json`. Pin the version DOI, not the concept DOI 10.5281/zenodo.17650865. Keep `README.md` beside the files |
| Field definitions and the field list | `fields.tsv` columns `field_group`, `field_name`, `study_scope`, `definition`, `example_input` | CC BY 4.0 for the workbook as compiled. The `definition` cells copy ontology term definitions (the IAO and VO rows show this) | Free for the compilation. Each copied definition also carries its source ontology's licence. VERIFY per ontology | Credit Methods2AOP. Where a definition is shown on screen, show the ontology prefix and IRI next to it |
| Ontology list | `ontology_sources.tsv`: prefix, name, weblink | Facts about public resources | Free to link. The linked ontologies each have their own terms. VERIFY | Name and link only |
| Worked examples (hCLAT, ADRA, EpiSensA, rat ECG) | `examples.tsv`, seeded as four `ponder_curated` method rows | CC BY 4.0 | Free | As for the tables. The rows are adaptations (section 8, item 2) |
| Paper, F1000Research 2026;14:1375 v2, doi:10.12688/f1000research.172881.2 | Not in the repo; quoted in `METHOD_REPORTING_FRAMEWORKS.md` | CC BY 4.0 per the repo's register. VERIFY on the article page, including any third-party figure notices | Free to cite and to quote with attribution. Table 1 (24 ranked fields) can be re-keyed as facts with the citation | Karmaus et al., full citation, licence link. A quotation in the catalogue UI follows the project quote rule (section 5) as a matter of house policy |
| Figures 4 and 5 | Images in the paper | CC BY 4.0 unless the caption says otherwise. VERIFY | Redraw from the data, or embed with credit. Not needed for the catalogue | Credit, and note any change |
| Code | Methods2AOP has no code in the repo. Whether the collaboration publishes any is unknown. VERIFY | Unknown | Do not copy until a licence is read | Ponder's own `convert_methods2aop_seed.py` and `seed_methods2aop.py` are Ponder code and follow the code licence decision (A1) |
| Field ranking, field scope, input type (ConVocab or Free Text) | Paper Table 1 only. Absent from the workbook | CC BY 4.0 (paper) | Free with citation. Ponder holds none of it today | Cite as "Methods2AOP Table 1", never as part of the workbook |
| CAMERA and CEBS (NIEHS/NICEATM) | Named in the paper section 2.3; no copy held | Terms unknown. VERIFY | Link out only | See section 6 |

Ponder's own reading stays outside the pinned files. `REQUIRED_FIELD_NAMES` (six names) is a Ponder
editorial choice and `m2a_field.tier` must never be described as Methods2AOP's tier. The paper's
tier 1 to 3 is study type, group, field.

### B.4 What is NOT free to reuse

| Material | Reason | Rule for the catalogue |
|---|---|---|
| AOP-Wiki descriptions, "How it is measured or detected" text, evidence text, KE and KER prose, any AOP-Wiki field other than ids, titles, adjacency, level | Owner's absolute rule. The content is CC BY-SA 4.0, and share-alike would reach every catalogue row that adapted it (licensing decisions C4, open with counsel) | Excluded from content, from prompts that build catalogue rows, from search text and from tooltips. Structure only |
| The prototype's `method_description`, `detection_method`, `method_type` and `key_characteristics` columns | Derived from AOP-Wiki KE pages (section 7) | Discard |
| Article text and quotes beyond the project cut | Copyright of the publisher or authors. Licence varies per article (licensing decisions B4) | Section 5 |
| Articles under CC BY-ND | Derivative restriction. Project memory: ND stays excluded | Not read for catalogue extraction. Store the identifier and a "not extracted: ND" status only |
| Articles under CC BY-NC | Memory records that NC-licensed articles may be cached because no commercial instance is planned | Extract facts as for CC BY. Tag the row `NC`, so that a future commercial instance can drop or re-clear it. Counsel to confirm (section 9, Q5) |
| Articles with publisher-specific terms, or with no machine-readable licence | Unknown means closed | Treat as `UNKNOWN`: identifiers, locator and a short fact only; no stored quote |
| OECD Test Guideline text, OHT 201 template files and picklists | OECD terms are still "to record" in `docs/SOURCES.yaml`. Picklists are not held | Cite a guideline by number and title. Do not paste guideline text |
| Methods2AOP Table 1 ranks presented as Ponder's own | Misattribution, and the workbook lacks them | Cite the paper |
| Vendor or kit descriptions, instrument manuals | Not reviewed | Name only |
| `ToxCast` and similar assay names | Assay identifiers are facts. The vendor or programme description text is not | Name and identifier only. VERIFY the programme's data terms before importing any table |

### B.5 How a method extracted from a paper is stored

The rule: keep metadata and short facts. Keep no article text beyond one cut quote, and keep it only
as a pointer that lets a reviewer check the fact at source. This follows `DECISIONS_quote_licence.md`
(quotes cut to 240 characters at a sentence or word boundary unless the paper is CC0, public domain or
CC BY) and `PLAN_fulltext_cache.md` (full text is not cached beyond a session and stays out of
exports).

Minimum record per extracted method, one row per (method, paper):

| Field | Content | Notes |
|---|---|---|
| `method_name` | Short name as the paper gives it | A name is a fact |
| `method_family` | A term from a closed list (for example in vitro, in chemico, in vivo, in silico, human, ecological, other) | Uses Methods2AOP tier 1 values already in `m2a_study_type` |
| `measured_endpoint` | A short phrase in Ponder's wording | Never the paper's sentence unless it is the cut quote |
| `ke_id` and `relation` | The KE the method measures, and `measures`, `proxy`, or `not stated` | The id is structure from AOP-Wiki; the link is Ponder's finding |
| `source_pmcid`, `source_pmid`, `source_doi` | At least one, validated | PMCID first |
| `locator` | Section, paragraph id, character offsets | The offsets must resolve against the pinned JATS (`jats_sha256`) |
| `quote` | Zero or one span, cut as above | Required by the existing "no quote without a span" rule in `store.py`. For `UNKNOWN`, `NC` or any non-CC-BY paper the stored and exported quote is cut at 240 characters |
| `source_licence` | SPDX-style value read from the article metadata at ingestion: `CC-BY-4.0`, `CC-BY-NC-4.0`, `CC0-1.0`, `PUBLISHER`, `UNKNOWN` | Per row, as licensing decisions B4-i and C1-i require |
| `contribution_licence` | Licence of Ponder's own layer (the selection and the rating) | Separate field, as C1-i |
| `authority` and `status` | `ponder_llm_proposed` then `confirmed` with a named person | Existing authority ladder in `backend/catalogue/authority.py` |
| `extracted_on`, `run_id` | Provenance | Existing |

Rules that follow:

1. A row without `source_licence` is not exported in full. It is exported with the quote removed.
2. A fact must be re-expressible. If a field can only be filled by copying a paper's sentence, store
   the locator and leave the field empty.
3. Free-text method descriptions in the catalogue are Ponder's short paraphrase of at most one
   sentence, with the locator. Paraphrase copies no distinctive wording.
4. The paper's reference list is stored as identifiers, never as reference text.
5. Full text is read in the session only and is not written to the catalogue database.
6. CC BY-ND papers produce no catalogue row of this kind.

Methods2AOP rows are different in kind. They come from a licensed dataset, so they carry
`source = zenodo 18400991`, `licence = CC-BY-4.0` and the sheet coordinate as locator. No cut applies.

### B.6 How the catalogue links out to external Methods2AOP resources

Link, do not mirror. The catalogue stores the identifier and the URL, and displays the credit.

| Target | Link form | What Ponder stores |
|---|---|---|
| Methods2AOP dataset, pinned version | `https://doi.org/10.5281/zenodo.18400991` | Version DOI, sha256 of the upstream workbook, access date |
| Methods2AOP dataset, all versions | `https://doi.org/10.5281/zenodo.17650865` | Concept DOI, shown as "latest version" only. Never used as a pin |
| Methods2AOP paper | `https://doi.org/10.12688/f1000research.172881.2` | DOI only |
| Per-row source cell | A sheet coordinate such as `methods2aop:hCLAT:Assay Measurement/Endpoint Molecular Target` | Already written by the seed as `paragraph_id` |
| Ontology term in a field | The IRI in `fields.tsv` | The IRI. Resolution through OLS or the OBO PURL is a live lookup, never a stored definition. VERIFY each ontology's terms before storing any definition text |
| CAMERA, CEBS | `https://camera.niehs.nih.gov/`, `https://cebs.niehs.nih.gov/cebs/` as printed in the paper | The link as the paper prints it. VERIFY that both resolve and what each permits. No import without a read licence |
| Any Methods2AOP AOP-Wiki integration or web interface, if one exists | Unknown. VERIFY | Nothing until identified |

UI wording on every Methods2AOP-derived row: "Source: Methods2AOP Extended Data, doi:10.5281/zenodo.18400991,
CC BY 4.0. Adapted by Ponder." A link on the identifier opens the Zenodo record. A curator edit
changes the row's authority to `ponder_curated` with the editor named; the Methods2AOP credit stays
because the origin is unchanged.

Expect link rot. Store the access date and re-check at each release. A Zenodo version DOI is stable,
a project web page is not.

### B.7 The prototype `catalog_prototype.tsv`

Read: header and the first eleven rows (KE 10, 12, 18).

| Column | Verdict |
|---|---|
| `ke_id`, `ke_name` (title and the `(KE10)` suffix), `type` (KE, MIE), `url` | Structure. These are allowed. Rebuild them from the pinned AOP-Wiki snapshot rather than the file, so provenance is on record |
| `detection_method` | Method names such as "Modified Ellman method" read as facts, but the list was assembled from the AOP-Wiki "how measured" text. Discard the column. Re-derive each name from Methods2AOP or from a cited paper |
| `method_description` | Prose summarising the KE pages. Discard entirely |
| `method_type` | Values (in vitro, in vivo) assigned from the same source. Discard. Re-assign from the paper or the workbook |
| `key_characteristics` (`KC9`, `KC12`) | These are a hazard-classification taxonomy attached to KEs. Their origin is not in the file. VERIFY before any reuse |

What to keep from the prototype is its shape only: a table of KE, method, type and link; a method
listed once per KE; filters by KE and by method type. The columns that reach the console should be
`ke_id`, `ke_title` (structure), `method_name`, `study_type`, `source_label`, `source_licence`,
`locator`, `source_link`, `status`.

Do not seed the catalogue from the prototype rows, even as placeholders. A placeholder that
looks like data gets exported.

### B.8 Findings in the repo that needed a decision (settled)

1. **`backend/catalogue/wiki_spans.py` and the `/catalogue/drafts` routes** proposed catalogue method fields from the AOP-Wiki `measurement-methodology` paragraph (605 non-empty paragraphs in the pinned snapshot). The owner ruled on 2026-12-16 that AOP-Wiki text is never reused. The module, the routes and the `wiki_span` table are removed (migration 37 drops the table), and a guard test (`tests/unit/test_catalogue_no_aopwiki_text.py`) keeps them out.
2. **The attribution string says "content unchanged"** (`docs/data/methods2aop/MANIFEST.json`). That holds for the three TSVs only. Catalogue rows built from them are adaptations, so CC BY 4.0 requires a second string, "Adapted by Ponder", on catalogue rows that states the changes (cells mapped to columns, U+00A0 normalised, a PMID moved out of `test_guideline`, Direction mapped to a closed value).
3. **`docs/SOURCES.yaml`** has stale and duplicate entries for the same records (the paper entry still says the agents did not fetch it; the data entry says `verified: none` while another entry says `full`). Correct them.
4. **Ontology definitions inside `docs/data/methods2aop/fields.tsv`** are copied from third-party ontologies. The workbook licence covers the compilation; each ontology's own licence is unread (VERIFY). The catalogue stores no definition outside the pinned TSV and links by IRI.
5. **The prototype table** is a layout template only (owner, 2026-12-16). No method name, description, type or key characteristic from it is reused; KE ids, titles and types are rebuilt from the pinned snapshot, and only for KEs that Ponder has assessed.

### B.9 Sources: licence, verdict and attribution

| Source | Licence | Verdict | Required attribution |
|---|---|---|---|
| Methods2AOP Extended Data, doi:10.5281/zenodo.18400991 | CC BY 4.0 (Zenodo metadata, repo record). VERIFY | Reuse, adapted rows labelled as adapted | Creators: Karmaus, Bisson, Fostel, Masci, Wittwehr, Hogberg. Title, version DOI, licence link, changes |
| Methods2AOP paper, doi:10.12688/f1000research.172881.2 | CC BY 4.0 (repo record). VERIFY on page | Cite, short quotation, re-key Table 1 facts | Karmaus et al. 2026, F1000Research 14:1375 v2 |
| Ontology terms and definitions inside `fields.tsv` (IAO, VO, NCIT, OBI, GO, CHEBI, UBERON, PATO, RO, UO, EFO, CLO, CL, NCBITaxon, EXO) | Each its own. Not read here. VERIFY | Link by IRI. Store no definition outside the pinned TSV until each is checked | Ontology name and IRI |
| AOP-Wiki (ids, titles, adjacency, level) | CC BY-SA 4.0 (licensing decisions B3, `docs/data/README.md`) | Structure only. Share-alike question C4 stays open | "AOP-Wiki, CC BY-SA 4.0", release date, link |
| AOP-Wiki descriptions, "how measured", evidence text, KE and KER prose | CC BY-SA 4.0 | Excluded from content | Not applicable |
| `catalog_prototype.tsv` | Derived from the above | Excluded, shape only | Not applicable |
| Papers from Europe PMC, CC BY and CC0 | Per article | Extract short facts, quote up to 240 characters, or in full if CC0, public domain or CC BY under the current rule | Citation, PMCID, DOI, licence per row |
| Papers CC BY-NC | Per article | Extract facts. Tag `NC` | Same, plus the `NC` tag |
| Papers CC BY-ND | Per article | No extraction | Identifier only |
| Papers with other or unknown terms | Per article | Metadata only; quote cut | Citation, PMCID, DOI, `UNKNOWN` |
| OECD Test Guidelines, GD 211, OHT 201 | OECD terms, "to record" | Cite by number and title | Document identifier |
| CAMERA, CEBS | Unknown. VERIFY | Link out only | Link as printed by the paper |
| AOPWikiRDF | Code MIT, data CC BY-SA 4.0 per the VoID file; Zenodo metadata says CC BY 4.0 (OD7G-04, open) | Not a catalogue content source | Not applicable |

### B.10 Open licensing questions for counsel

1. Does share-alike reach a catalogue row that carries only AOP-Wiki structure (id, title, adjacency,
   level) plus Methods2AOP or paper-derived facts? My position is that structure-only rows do not
   adapt AOP-Wiki prose, and counsel decides. This links to C4.
2. Can Ponder apply "all rights reserved", or a later AGPL, to the catalogue as a compilation while the
   Methods2AOP rows inside it stay CC BY 4.0? CC BY forbids extra restrictions on the licensed
   material itself, not on Ponder's own selection and arrangement.
3. Is "Adapted by Ponder" with a change note enough to satisfy the "indicate changes" duty for rows
   built from mapped cells, or does counsel want a per-row diff?
4. Which licence do the ontology definitions inside the workbook carry, and does copying them into
   `fields.tsv` need separate notices? VERIFY first, then ask.
5. Is a CC BY-NC article's extracted fact a derivative of the article, or an uncopyrightable fact?
   The memory note permits NC caching on the basis that no commercial instance is planned. Counsel to
   confirm, and to say what happens if that plan changes.
6. For CC BY-ND articles, does storing a bare fact with a locator count as an adaptation? The default
   here is to extract nothing.
7. Is a 240-character quote, or a one-sentence paraphrase, within the quotation exceptions the quote
   decision cites (CDPA s.30, InfoSoc Art. 5(3)(d))? Also the Brazilian position (Lei 9.610/1998
   Art. 46), if the instance is hosted in Brazil. VERIFY the article numbers.
8. If the catalogue is shown to every approved user, does that count as public communication for the
   quotation exception? Open already in `DECISIONS_quote_licence.md`.
10. Do the CAMERA and CEBS terms allow a link-out column and a name list, and any later import?

### B.11 Next steps for the owner

1. Done: `wiki_spans.py` removed (B.8).
2. Approve the second attribution string for adapted rows.
3. Approve the per-row `source_licence` and `contribution_licence` fields; they overlap with B4-i and C1-i.
4. Authorise a fetch pass to resolve every VERIFY (Zenodo record, article page, ontology licences,
   CAMERA and CEBS terms).
5. Rebuild the console table from section 7's column list. Do not reuse the prototype rows.

## Decisions taken during build (phases 3 to 5, 2026-12-17)

Built on `dev`. The plan left these open; each choice is the simplest one consistent with D1 to D12.

1. **Migration 45 only.** The plan numbered 37 to 40, which other work had used. One migration (45, assessments file) adds the extraction columns (`measurement_principle`, `analyte`, `sample_matrix`, `quote_sha256`, `extractor_confidence`, `extraction_version`), creates `catalogue_method_field` (one quote per extracted detail) and backfills `quote_sha256`. LOD, LOQ, controls and `validation_state` already existed (42). `strength`, `ke_component_ref`, `demonstrated_taxon` and the derived `domain_match` are not built: coverage needs none of them, and domain labelling (D6) waits for a KE applicability source that is structure only.
2. **Where extraction runs.** Not inside `assessor.py`, which the catalogue must not be imported by (NM-08, `test_catalogue_import_graph`). It is a separate act: `POST /catalogue/evaluations/{eval_id}/extract` (full access) reads the papers the assessment cited from the caller's own session cache, never a PDF and never a new fetch. A paper no longer in the cache is listed as `unavailable`; the user opens the assessment again to read it.
3. **Licence.** Papers outside the full-text allow list (CC BY-ND, unknown) are skipped. The paper's licence is stored in `source_record`; NC rows stay tagged by that licence. A stored quote is full for members; every export and every non-member read cuts it by the paper's licence.
4. **What is extracted.** Method facts, with a quote per detail. `validation_state` and `regulatory_acceptance_note` are human entries, as in 3.5. A detail whose quote is not found stays empty and the method stays; a method whose own quote is not found is dropped and counted. A quote under 12 characters proves nothing and is refused.
5. **Reply schema.** Closed, every property required, so the provider helper can set `additionalProperties: false` on every object. A link to a key event the call was not given is dropped.
6. **Curation.** `POST /catalogue/projects/{project_id}/methods/{method_id}/decision` with `accept`, `reject` or `edit` (curators and above). Accept needs the Methods2AOP required tier complete and a relevance on the project's links; it confirms those links in the reviewer's name and sets `ponder_curated`. Reject rejects the project's links, and the row only when no other link stands. Rejected links disappear from every list.
7. **Coverage.** `covered`, `proposed_only` (model drafts only) or `gap`, from the row's effective authority, grouped by level.
8. **Export.** `GET /catalogue/projects/{project_id}/export?format=csv|json|emod`. Drafts are left out unless a curator asks. The EMOD format is the `catalogue_assay` view plus observations, with effective authority and cut quotes.
9. **Not done.** No automatic run at the end of an assessment (a reviewer chooses when to spend the model quota); the per-KE-component link; a counsel-dependent step (D10 C: the VERIFY items still wait).

### Custom methods typed by hand (2026-12-17)

Owner request: a user can enter a method by hand in the Methods tab and choose to keep it private, share it with projects, or share it with the whole platform. Built on `dev` from the data steward's design in `METHODS_missing_information.md`, section 1.

10. **Migration 46.** Adds to `catalogue_method`: `origin` (`extracted`, `seeded`, `user_entered`; seeded rows are backfilled), `visibility` (`catalogue` for every earlier row, meaning the key-event scope rules still govern it; `private`, `projects`, `platform` for a user entry), `created_by`, `created_at`, `source_kind` (`publication`, `in_house_sop`, `vendor`, `none`), `source_url`, `source_basis`, `contribution_licence` and `licence_consent`. The `catalogue_assay` view leaves out private user entries. `share_state` stays the review state; `visibility` is separate.
11. **A hand-entered row is the user's statement.** It is exempt from "quote or empty", is labelled `User-entered` and `Not reviewed` (a curator's accept clears the second label), and its effective authority is never above `ponder_proposed`, reviewed or not, so a curator cannot lift it to the quoted-fact level. Its `validation_state` is a closed list picked by the user: `oecd_tg`, `iso_or_cen`, `validated_not_tg`, `published_method`, `single_use`, `unknown`. A source is a recorded answer: a DOI, a link or a basis, or `none`. A quote typed from an article is refused above the release cut length (240 characters). The separate `user_statement` flag the steward listed is not built: `origin = user_entered` carries the same meaning on every value of the row.
12. **One read-layer filter.** `backend/catalogue/visibility.py` holds the only rule: an extracted or seeded row is visible as before; a user row is visible to its author, to the members of the projects it was shared into (`project_items`, item kind `catalogue_row`), and to every approved user when it is `platform`. Every consumer passes a viewer through it: the explorer, the list, the detail, the by-key-event view and its census, the project view, coverage, the reviewer's queue, the CSV, JSON and EMOD exports, the JSON-LD and RO-Crate export, the `catalogue_assay` view, the reference list and the per-field quotes. A caller that passes no viewer reads as anonymous and sees no private row. The reuse matcher never matches a user row, so a paper's extraction cannot merge into it or show its title.
13. **Platform sharing is an explicit exception** to the rule that a user sees catalogue rows only for key events assessed in their projects (decision of 2026-12-17, answer 2). A shared or platform row lists all its key events, with titles from AOP-Wiki structure. It needs the author's consent to the contribution licence (CC BY 4.0, adequacy a question for counsel), recorded in `licence_consent` and in the provenance log. The QL-1 switch (`PONDER_ENABLE_SHARING`) governs projects and evaluations; this row-level choice is the author's and does not depend on it.
14. **Who may change or remove.** The author, or the owner of a project the row is shared into; anybody else gets a 404. A row that is private, still a draft and linked by nobody else is deleted. Any other row is withdrawn: its content is blanked, its author field emptied, it becomes private and `rejected`, and the tombstone stays, so a link someone else made does not point at nothing. The author cannot accept their own method as a reviewer.
15. **Identity.** Another user's id never reaches an export, the list or the detail: `created_by` and the provenance agent are removed for a non-author. The public id sequence still counts private rows; accepted and documented (steward point 4).
16. **Routes.** `POST /catalogue/projects/{project_id}/custom-methods` (curators and above in the project), `PATCH /catalogue/custom-methods/{method_id}`, `POST /catalogue/custom-methods/{method_id}/visibility`, `DELETE /catalogue/custom-methods/{method_id}`. The last three are open to any approved user and decide in the handler. Every change is logged in `catalogue_provenance` with activity `edit`.
17. **Not done.** The ORCID and contact fields, a protocol link as a `sop` reference row, ontology terms for the assay, performance as value and unit pairs, and detaching platform rows when a project is deleted ("deleting a project only deletes private entries" is handled by the other agent's project removal).

## Decisions taken: units (migration 47, 2026-12-17)

Owner request: units are standardised. Built as recommended.

1. **One list.** `backend/catalogue/units.py` holds about 100 units, each with a UCUM code, a label, a UO id (empty when UO has no term), a dimension group and aliases. The interface reads it from `GET /catalogue/units`; nothing is mirrored in the frontend.
2. **Stored as a UCUM code, UO derived.** A unit column holds the UCUM code, or flagged free text (`<field>_free`). The UO id is read from the list when a row is read, so a corrected mapping reaches every row. No value is ever converted.
3. **Columns (47).** `lod_unit`, `loq_unit`, `uloq` and `uloq_unit`, `dynamic_range` and `dynamic_range_unit`, `readout_unit`, each unit with its `_free` flag, plus `readout_scale`, `readout_basis` and `readout_basis_note`. Rows from before keep their text value and read as "unit not recorded"; nothing is back-filled.
4. **Validation.** A typed unit must be a listed code that suits the field (an `h` as a limit of detection is refused), or be marked free text; free text the list already knows is refused with the code to pick. The scale and basis are closed lists.
5. **Extraction.** The unit fields, `uloq` and `dynamic_range` are quoted fields (prompt version 3). The server maps the unit as the paper wrote it through the alias table and keeps an unmapped one as flagged free text. The prompt says to report no coefficient of variation or intra-assay or inter-assay precision. Figure captions are now read with paragraphs and tables.
6. **Not done.** Concentration, duration and time-point columns do not exist on the catalogue tables yet, so they carry no unit; the unit list and the dimension groups are ready for them. A mass fraction such as µg/g tissue has no entry (free text covers it).
