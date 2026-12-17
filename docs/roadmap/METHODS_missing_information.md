# Methods catalogue: information that may be missing

Written for: the Ponder owner and the catalogue developers.

Status: review by specialists, 2026-12-17. Each section is one specialist's reading of
[PLAN_methods_catalogue.md](PLAN_methods_catalogue.md) and the catalogue schema. Statements about
external standards that the specialist did not fetch are marked "unverified" and need a short
check before anything is built on them.

## 1. Data steward review (metadata and user-entered records)

### Verdict

The plan already covers extraction provenance, licence per source, test system, LOD/LOQ and the
authority ladder. The gaps are stable identifiers and ontology links for the method itself, four
performance and validity fields, and the whole user-entered record: the schema has no owner, no
visibility scope and no way to store a method without a paper quote.

### Findings that matter for custom methods

1. **A method typed by hand cannot be stored today.** `_require_provenance` in
   `backend/catalogue/store.py` refuses a row without a quote and a paragraph id, and requires a
   PMCID, PMID, DOI or source id. `add_method` fixes `share_state="draft"` and has no creator column.
   Fix: an `origin` value (`extracted`, `seeded`, `user_entered`) with its own validation rule, so
   the quote rule stays strict for extracted rows.
2. **`share_state` mixes curation and sharing.** Keep two columns: `review_state` (existing) and
   `visibility` (new: private, projects, platform). Readers in `coverage.py` and `methods.py` filter
   on `share_state` and need to be read with this in mind.
3. **No owner or scope on the method row.** Needed: `created_by`, `created_at`, `visibility`
   (default `private`) and a project list (reuse `project_items` with `item_kind='catalogue_row'`).
   "Whole platform" has no precedent in the plan, because decision D1 limited rows to members of
   projects that assessed the key event. The owner has now chosen platform-wide sharing as an option,
   so D1 gains an exception for rows a user chose to share with the platform.
4. **Leak paths.** Exports (csv, json, emod), the `catalogue_assay` view, the reuse matcher and the
   id allocator all see every row. Risks: the matcher merges an extracted method into a private row
   and surfaces its title; public id sequence numbers reveal private volume; provenance rows carry
   user ids; `method_ke_link` rows of a private method appear in a shared coverage view. Rule:
   filter visibility once, in the read layer that every consumer calls, and test every consumer
   (list, detail, reverse view, coverage, matcher, three export formats, view, reference-methods).
5. **Identifiers are the weakest block.** `public_id`, `external_assay_id` and `test_guideline`
   are strings and nothing resolves outside Ponder.

### Metadata to add

**Essential**

| Field | Why | Capture |
|---|---|---|
| `origin` (extracted, seeded, user_entered) | Selects the validation rule and the badge | Set by code path |
| `created_by`, `created_at`, `updated_by`, `updated_at` | Attribution, and the rule that only the author or a project owner may delete | Session |
| `visibility` and project list | The private, projects, platform scope | User, default private |
| `review_state` separate from visibility | A platform-visible user entry should say whether anyone reviewed it | Curator |
| `source_kind` (publication, in_house_sop, vendor, none) and one of DOI, URL, free-text basis | An in-house SOP has no PMCID; "none stated" must be a recorded answer | User |
| `user_statement` flag on each user-typed value | A typed LOD must not carry the weight of a quoted one | Code |
| `contribution_licence` and a consent line when choosing platform | Making text visible is a licensing act (counsel decides adequacy) | User |
| `validation_state` as a closed vocabulary | Migration 42 made it free text; the plan lists oecd_tg, iso_or_cen, validated_not_tg, published_method, single_use, unknown | Dropdown, human only |
| Test guideline as programme plus number | A TG number differs from a GD number; one string cannot be validated | Extracted candidate or user |

**Useful**

| Field | Why | Capture |
|---|---|---|
| Protocol identifier (protocols.io DOI, DB-ALM number, SOP URL) | Lets a reader fetch the procedure; a `catalogue_method_ref` row of role `sop` | Text or user |
| EURL ECVAM DB-ALM method id | Cross-reference for alternative methods (stability of ids unverified) | User |
| Ontology term for the assay (OBI, BAO) | Grouping key for the reuse matcher; `classification` is free text today | OLS proposal, user confirms |
| Target identifier (UniProt, Ensembl or NCBI Gene, ChEBI; CAS secondary) | `analyte` is free text, so "CYP19A1 activity" and "CYP19A1 mRNA" differ only by wording | Extracted, resolved at ingestion |
| Cell-line RRID (Cellosaurus), passage, authentication and mycoplasma statement | Cell-line identity changes the result | Text if stated, else user |
| Antibody and key reagent identifiers (RRID, vendor, catalogue number, clone) | Needed to repeat an immunoassay | Key-resources table or user |
| `readout_units` with a UO term | Planned, not built | Extracted with quote |
| Performance as value and unit pairs, `dynamic_range`, upper limit of quantification | LOD and LOQ are text only; see section 2 for the owner's "maximum limit" question | Extracted text, user value and unit |
| Predictive capacity, repeatability CV, number of laboratories | GD 34 and GD 211 call for them; plan has reproducibility text only | Extracted text |
| `applicability_domain` (chemical classes, matrix, concentration range) | GD 34 validation criterion; plan has limitations only | Extracted text, user |
| `method_version`, `supersedes`, `superseded_by` | Protocols and guidelines are revised | User, curator |
| `last_reviewed_at`, `deprecated` with reason | A withdrawn guideline must not look current | Curator |

**Optional**: instrument make, model and software version; throughput, matrix, cost, time per run;
data standard and repository of the raw output (MIAME, GEO, ENA, Zenodo); regulatory context
(REACH, BPR, CLP); method owner contact or ORCID (personal data, consent only); 3Rs tag.

### Safeguards for user-entered records and sharing

1. Default visibility private. Moving to projects or platform is an explicit act with the consent
   line, logged in `catalogue_provenance`.
2. One read-layer visibility filter for every consumer, with one test per consumer. Public id
   allocation can reveal private volume: accept and document it, or use a separate range.
3. Narrowing a scope (platform to private) leaves a content-free tombstone so a shared KE link does
   not silently vanish.
4. Deletion maps to `created_by` (author or project owner). A shared row others linked to is set to
   private or withdrawn, and hard-deleted only when private and unlinked. "Deleting a project only
   deletes private entries" is safe only if platform-visible rows are detached from the project
   first.
5. Exports strip `created_by`, contact and ORCID for non-authors unless the author agreed. The
   lawful basis for showing user names is a question for the data protection officer.
6. A platform-visible row that quotes a paper keeps the existing licence cut
   (`DECISIONS_quote_licence.md`) on typed text flagged as sourced from an article.
7. A platform-visible user entry shows "user-entered, not reviewed" until a curator sets
   `review_state`, and never rises above the proposed-method authority, so it cannot enter the
   export floor.

### Rulings needed from the owner

- User rows are exempt from the plan rule "quote or empty" (section 3.3), and are labelled as user
  statements.
- Platform-wide visibility is an exception to decision D1 (rows visible only to members of projects
  that assessed the KE).

### Minimum for the first release of custom methods

`origin`, `created_by`, `created_at`, `visibility`, `source_kind` with one of DOI, URL or basis,
closed `validation_state`, `contribution_licence`, the `user_statement` marker, a protocol link as a
`sop` reference row, and the single read-layer visibility filter with its tests. Ontology links and
performance pairs follow as columns that stay empty until filled.

### Verified and unverified

Verified in the repository: the columns and tables named as present or missing, the quote-less
refusal, the free-text `validation_state`. Unverified: the stable format of OECD TG and GD numbers,
DB-ALM identifiers, protocols.io DOI structure, RRID syntax for antibodies against cell lines,
whether the Methods2AOP list has an upper-limit field, OBI and BAO coverage of every assay class,
and the Methods2AOP licence terms. The export code and `policy.py` were not read, so the leak
findings are risks inferred from the design.

## 2. Test-method and measurement review (performance, design and validity)

### Verdict

The catalogue records the identity of a method well and its performance thinly. A row says what the
assay is, what it detects and in which system. It cannot say what the number means (no unit), when
it was taken (no timepoint), over what dose range, with how many replicates, against which
acceptance rule, or how large a change the method can resolve. For a weight-of-evidence reading of
a key event measurement those five matter more than LOD and LOQ, which most in vitro papers relevant
to AOPs never report.

### The owner's question: "maximum limit of detection"

There is no standard term of that name. The real upper bound is the **upper limit of quantification
(ULOQ)**, the top of the validated or linear calibration range. ICH Q2(R2) treats the bottom and the
top together as the procedure's range, and the FDA and EMA bioanalytical guidelines name the pair
LLOQ and ULOQ. Above the ULOQ the signal saturates and, in sandwich immunoassays, can fall again
(hook or prozone effect), so a high reading can look low. Recommendation: store the plan's
`dynamic_range` as an explicit bottom and top, each with the matrix it applies to, and add no
"maximum LOD" field. Two further points:

- LOD and LOQ exist for concentration-like readouts. For reporter-gene, imaging or
  electrophysiology readouts the equivalent bottom bound is the smallest change the assay resolves
  against its own noise, and the top bound is response saturation (the Emax ceiling).
- LOD and LOQ are specific to matrix and platform, so one unlabelled LOD per row has little value.

Confidence: high on the substance, exact section numbers of the guidelines unverified, and the
absence of the term "maximum limit of detection" is very likely but unverified.

### Findings that matter

1. **No unit and no normalisation basis.** `catalogue_method` has no `readout_units` and no
   statement of what the value is relative to (absolute, fold of vehicle, per cent of control, per
   mg protein). Audit item TX-16 asked for it and it is still open.
2. **No exposure conditions and no timepoint.** `catalogue_test_system` has `exposure_route` and
   nothing on concentration range, number of levels, exposure duration or delay to measurement.
   Temporal and dose concordance are Bradford Hill considerations for a key event relationship. The
   Methods2AOP workbook carries these fields, so the gap sits in Ponder.
3. **No replication, variability or acceptance criterion.** `precision_note` was planned and not
   built. GD 211 and GD 34 treat the data interpretation rule (threshold, fold change, prediction
   model) as part of describing a method.
4. **`validation_state` is an open string.** The plan and TX-16 specify a closed vocabulary; the
   column is free text and `''` and `unknown` are conflated. A test should confirm this.
5. **Figure captions are dropped from the extraction input.** `ordered_paragraphs` in
   `backend/catalogue/paper_extraction.py` keeps paragraphs and tables and discards figures, while
   the JATS reader emits figure units and the study extractor keeps them. Units, dose levels, n and
   significance often sit in captions. Adding figure units is a one-line change and the cheapest
   gain in this list.
6. **The row conflates the assay with the run.** Assay-intrinsic facts (principle, LOD in a stated
   matrix) are stable across papers; run facts (dose range, duration, n, controls, timepoint)
   belong to one paper. With both on one row, an LOD from paper A sits beside paper B's dose range.
   The smallest fix is to put run fields on `catalogue_test_system` (one row per run) and key the
   per-field quote table by test system for run facts. This is a schema decision for the data
   steward.

### Essential

| Field | Why it matters for a weight-of-evidence reading | Capture from Europe PMC text | Commonly reported |
|---|---|---|---|
| `readout_units` and `normalisation_basis` | A dose-response claim needs the unit and its reference | Methods, table headers, figure captions | Units very often; basis often |
| `exposure_duration` and `measurement_timepoint` | Temporal concordance between key events | Methods, nearly always explicit | Very often |
| `concentration_or_dose_range` and `n_levels` | Decides whether a point of departure or response-response function is possible | Methods, table headers | Very often |
| `replicates` (biological and technical, separate), `variability_statistic`, `statistical_test` | Separates change from noise; store the paper's own wording because "n" is ambiguous | Methods, figure legends | Very often |
| `acceptance_criteria` (threshold, fold change, prediction model, run-validity rules) | Without it "increased" is an assertion | Methods, only when stated | Sometimes |
| Controls: positive, negative, vehicle, and a viability or cytotoxicity control for in vitro | A readout inside the cytotoxicity window is probably non-specific (the ToxCast "burst" problem) | Methods | Positive and vehicle often; viability sometimes |
| Working range pair: `lod`, `loq`, `uloq_or_upper_range`, `saturation_note`, each with `matrix` | Bottom sets whether "no change" is informative; top sets whether a large change was truncated | Methods, validation tables | Rarely for bioassays |
| `minimum_detectable_change` (smallest resolvable fold or per cent change, Z' factor, minimum significant ratio) | The usable stand-in for LOD and LOQ in reporter, imaging and omics readouts | HTS and assay-development papers | Rarely in mechanistic papers |
| `specificity_note` and `interference_note` | Luciferase inhibition, autofluorescence, aggregation, cross-reacting enzymes | Methods, Discussion | Sometimes |
| `test_substance` identity, `purity`, `solvent` | Standard reliability criteria (Klimisch, ToxRTool, GD 211); solvent is a confounder | Methods | Chemical often, purity less often |
| `demonstrated_taxon`, `demonstrated_life_stage`, `demonstrated_sex`, derived `domain_match` | TX-16: a rat method offered for a human key event with the mismatch unrecorded | Methods | Very often |
| `level_of_organisation` of the readout, from the key event | A molecular readout for a tissue-level key event is a proxy and the row should show it | Structure from AOP-Wiki, never extracted | Not applicable |

### Useful

| Field | Why | Capture | Commonly reported |
|---|---|---|---|
| `reproducibility_within_lab`, `reproducibility_between_lab`, `ring_trial_ref` | GD 34 criteria and the modular validation scheme | From a cited validation study with its own source row | Rarely in primary papers |
| `reference_compounds` | How a guideline method is checked; the practical way to compare two methods | Methods or table | Sometimes |
| `reagent_identity` (kit, vendor, antibody catalogue number or RRID, primer or assay id) | A readout is only as good as its reagent (MIQE for qPCR) | Methods | Catalogue numbers often, RRIDs less |
| Cell-line provenance: source, passage at treatment, STR authentication, mycoplasma, medium and serum | Good cell culture practice | Methods | Source and medium often; authentication inconsistently |
| `sample_processing_and_storage` | Explains why LOD is matrix specific | Methods | Often in vivo, seldom in vitro |
| `throughput` and plate format | Screening suitability | Methods | Often |
| `protocol_reference` and `data_availability` (GEO, BioStudies, Zenodo) | Lets a reviewer reach the protocol or raw data; accessions are regex-friendly | Data Availability, Methods | Accessions often for omics |
| `regulatory_acceptance_note` and closed `validation_state` | Acceptance under one framework is not acceptance under another; human entry only | Guideline number as candidate with quote | When used |
| In vivo design items: randomisation, blinding, sample-size justification, animals per group | ARRIVE 2.0 core items | Methods | Animal numbers often; blinding often absent |
| `limitations` as stated by the authors, `applicability_domain_considerations` | GD 211 and two workbook fields; the assessment pipeline already extracts a limitations register | Discussion | Often |

### Optional

Instrument settings, software and version; unit ontology CURIE next to the unit text; calibration
standard and traceability; cost and turnaround time; ring-trial participant count and dates. A
"readiness or confidence level" field stays out on purpose: the workbook lists it as "to be
defined" and Ponder keeps the catalogue outside weight of evidence (NM-08).

### How to add them

- Keep the quoted-field list in one place. It is repeated in `backend/catalogue/methods.py`
  (`QUOTED_FIELDS`), in `backend/catalogue/prompt.py` (`QUOTED_FIELDS` and the prose enum), and the
  schema enum is built from the second. One tuple imported by both removes the drift risk.
- Per-run fields need a per-run home (finding 6).

### Verification status

No literature tool was available, so none of the guidance documents was re-read. From the
specialist's knowledge: ICH Q2(R2) range and LLOQ/ULOQ (high confidence, section numbers
unverified); OECD GD 34 validation elements (high, wording unverified); GD 211 section structure
(medium-high); ECVAM modular validation (Hartung et al. 2004, high, citation details unverified);
good cell culture practice (high, years unverified); ToxRTool criterion groups (medium-high, no item
counts used); ARRIVE 2.0 and MIQE (high); hook effect and saturation (high); Z' factor and minimum
significant ratio (formulae unverified and not relied on). No thresholds from specific test
guidelines (for example TG 442D, 442E, 455) are quoted, because a wrong threshold in a specification
is worse than none. The "commonly reported" columns are judgements, not measurements; the AOP 277
corpus can measure them cheaply.

## 3. Biostatistics review (measurement science and design)

### Verdict

The owner's instinct is right and the name is wrong. The ceiling quantities are the upper limit of
quantification (ULOQ) and, separately, saturation behaviour: detector or substrate saturation, PCR
plateau, and the immunoassay hook or prozone effect, where a very high concentration reads falsely
low. For an AOP this matters most, because a hooked or saturating readout appears as a false plateau
or reversal at the top dose and feeds a dose-response concordance call. Papers sometimes write
"maximum LOD" loosely for the highest LOD reported across matrices or laboratories. That is not a
performance characteristic, so an extractor must not map it to the ULOQ field.

The catalogue has four performance columns (`limit_of_detection`, `limit_of_quantification`,
`controls`, `validation_state`) and none of the metadata that makes them interpretable. Fixing the
shape of these four is worth more than adding ten new fields.

### Findings

1. **No unit column anywhere.** The plan calls for `readout_units`; migration 45 did not add it. An
   LOD with no unit cannot be compared with a dose.
2. **Sections 3.3 and 3.4 of the plan are mostly unbuilt.** `dynamic_range`, `precision_note`,
   within- and between-lab reproducibility, the three control fields, `reference_compounds`,
   `throughput`, `interference_note` and `limitations` have no column.
3. **Performance sits on the wrong row.** It is on `catalogue_method` (one row per method), while an
   ELISA has a different LOD in plasma and in medium. Two matrices overwrite each other. Either
   hang performance on the test system, or state that the columns hold the primary determination
   only and record a second matrix in `limitations`.
4. **Figure captions are dropped from the extraction input** (same finding as section 2, item 5).
   Calibration ranges, r² and CV figures concentrate in captions and table footnotes.
5. **Absence is invisible.** `MethodsPanel.tsx` hides empty facts, so "the paper states no LOD" and
   "nobody extracted it" look alike. After extraction has run (`extraction_version > 0`), an empty
   performance field should show "not stated in the source".
6. **Study properties do not belong on the method row.** Sample size, effect size, number of dose
   levels and dose spacing are properties of a study that used a method. Ponder already stores
   dose, time, incidence and point estimates per study record.

### Essential

Fill codes follow the plan: `auto` extractable with a verified quote; `auto+` candidate only, a
person confirms; `human` never drafted. Reporting frequencies are estimates, not measurements.

| Id | Field | Why | Fill | Reporting |
|---|---|---|---|---|
| E1 | `readout_unit` (text and optional UO term) and `readout_scale` (ratio, interval, ordinal, count, binary, nominal, censored) | Unit makes every number interpretable; scale decides which statistics are legitimate (an ordinal score summarised as a mean is a common invisible error) | auto; scale auto+ | Units nearly always; scale almost never explicit |
| E2 | `readout_basis`: absolute or relative | A fold change and an absolute concentration are different measurements; a fold change cannot be compared with an LOD | auto+ | Present but rarely stated as such |
| E3 | `limit_of_detection` with unit, matrix and basis | Decides whether a null result is informative; gives `polarity='null'` meaning | auto | Common in analytical papers, uncommon in cell-based functional assays |
| E4 | `limit_of_quantification` with unit | A BMD or EC10 below the LOQ is extrapolation presented as measurement | auto | Slightly less than LOD, often conflated with it |
| E5 | `upper_limit_of_quantification` and `saturation_note` | Top of the measuring interval; decides whether a high-dose plateau is biology or a ceiling | auto (range) and auto+ (note) | Rarely called ULOQ; the calibration range is often stated |
| E6 | `precision_intra_assay_cv` and `precision_inter_assay_cv`, each with its n | Tells whether a 1.3-fold change is noise (with a 25% inter-assay CV it is); intra-assay CV flatters a method | auto | Common with kits, uncommon in bespoke assays |
| E7 | `replicate_structure`: `biological_replicates`, `technical_replicates`, `unit_of_analysis` (well, culture, dish, plate, animal, litter, subject, run) | The pseudoreplication field; three wells from one culture are one biological observation | auto+ (never coerce an ambiguous n) | Number nearly always; what it counts about a third of the time |
| E8 | `control_positive`, `control_negative`, `control_vehicle` (substance, solvent and final concentration) | A solvent effect cannot be told from a treatment effect; a null result needs a working positive control | auto | Very common |
| E9 | `normalised_to` and `normaliser_verified` | A cytotoxic exposure lowers total protein, so a per-protein readout rises while the quantity is unchanged | auto; verified auto+ | Normaliser nearly always; verification rarely |
| E10 | `performance_basis` per performance field: `determined_here`, `cited_from_source`, `manufacturer_stated` | A paper quoting a kit insert's LOD is no evidence it held in its hands | auto | Inferable from whether the sentence carries a reference |

### Useful

- `dynamic_range` as a stated interval with unit (store what the source states, never derive it from
  LOQ and ULOQ).
- `calibration_model` and `linearity` (4PL, 5PL, log-linear; range fitted; calibrator count; r²).
- `accuracy_bias` (spike recovery, agreement with a reference method).
- `reproducibility_within_lab` and `reproducibility_between_lab` (GD 34; the ring-trial reference
  already has a home in `catalogue_method_ref`).
- `blank_definition` and `background_handling`.
- `interference_note` and `applicability_limits` (haemolysis, autofluorescence, compound
  absorbance, cross-reacting enzymes).
- `measurement_resolution` for imaging and sequencing (magnification, events counted, depth; 100
  counted cells carry roughly a 10% relative standard error).
- `readout_timing` (time after exposure, endpoint or kinetic). Check for overlap with the
  Methods2AOP exposure duration fields.
- `throughput`.

### Optional or elsewhere

- `specificity_selectivity`: keep as free text inside `limitations`.
- `measurement_uncertainty` in the ISO/IEC 17025 sense: correct metrology, essentially never
  reported here.
- Stability, carryover, batch and lot: negligible reporting and bearing.
- Blinding and randomisation of run order: properties of a source and method pair or of the study
  record, not of the method.
- Sample size, effect size with interval, number of dose levels, dose spacing: study record.
- **Concentration verification (measured against nominal exposure concentration).** This is the one
  item from the owner's list the biostatistician still wants built, and it belongs with the study
  evidence record (beside the dose fields, as a flag with its quote), not in the methods catalogue.
  Nominal and measured concentrations often diverge for volatile or lipophilic compounds.

### Structural recommendations

- **S1.** Give every performance field the same five-part shape: verbatim text, parsed value, unit,
  n of the basis, and basis (E10), plus the test system it was determined in. The plan promised the
  text-plus-parsed-pair shape and migration 45 built neither half.
- **S2.** Decide where performance hangs (see finding 3).
- **S3.** Never compute a derived quantity (dynamic range from LOQ and ULOQ, minimum detectable
  difference from CV and n). Show the inputs side by side, or label any derived figure as Ponder's
  own arithmetic with its formula.
- **S4.** Separate "not stated" from "not looked for" on the surface.
- **S5.** Measure the reporting rate before adding columns. Run the extraction over the papers
  already cached for AOP 277 with the candidate fields added and count how often each returns a
  verifiable quote. A field firing under about 5% of the time is a column of empty strings.

### How to add fields

Add the field to both parallel tuples (`backend/catalogue/prompt.py` `QUOTED_FIELDS` and
`backend/catalogue/methods.py` `QUOTED_FIELDS`), to `EMOD_METHOD_FIELDS`, one migration column and
one label in `methodsData.ts`. The extractor silently discards a field absent from the second tuple,
so a test should keep the two in step. Two changes should come first: include figure captions in
`ordered_paragraphs`, and extend the prompt rule "never estimate a limit, never convert a unit" with
"never report a CV without saying whether the paper called it intra- or inter-assay, and never
report an n without saying what it counts".

### Verification status

Nothing was run and no literature tool was available. ICH Q2(R2), CLSI EP17 and EP06, and OECD GD 34
and GD 211 are named from knowledge and their clause numbers are unchecked. The Methods2AOP
workbook's 58 fields were read as names only, so check each proposed field against the workbook
definition to avoid carrying one fact under two names. The hook effect is documented for sandwich
immunoassays; how often it affects AOP key event measurements is unknown.

## 4. Consolidated priority

Where the three reviews agree, in the order they would be built:

1. Add figure captions to the extraction input (one line, largest cheap gain).
2. The five-part shape for LOD and LOQ with a unit column (`readout_units`, `readout_basis`),
   plus `performance_basis` on every performance field.
3. ULOQ and the saturation note, which answers the owner's question under the correct name.
4. Replicate structure and unit of analysis; precision as two separate CVs with their n.
5. Controls split into three; normalisation; exposure duration, timepoint and concentration range.
6. Closed vocabulary for `validation_state` (TX-16), and `demonstrated_taxon` with `domain_match`.
7. For user-entered methods: `origin`, creator, visibility, source kind, contribution licence and
   the user-statement label, behind one read-layer visibility filter.
8. Decide where run-level facts live (method row, test system row, or study record) before adding
   the columns.
9. Measure reporting rates on the AOP 277 corpus before adding the "useful" tier.
