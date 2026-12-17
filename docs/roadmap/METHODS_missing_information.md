# Methods catalogue: information that may be missing

Written for: the Ponder owner and the catalogue developers.

Status: review by specialists, 2026-12-17. Each section is one specialist's reading of
[PLAN_methods_catalogue.md](PLAN_methods_catalogue.md) and the catalogue schema. Statements about
external standards that the specialist did not fetch are marked "unverified" and need a short
check before anything is built on them.

## Summary: points to consider

### Answers to the owner's questions

1. **"Maximum limit of detection".** No standard term of that name exists. The upper bound is the
   upper limit of quantification (ULOQ), the top of the calibration range, with a separate
   saturation note (detector or substrate saturation, PCR plateau, the immunoassay hook effect,
   where a very high concentration reads falsely low). Methods2AOP has no upper-limit field, so
   Ponder would be first to record it. Papers sometimes write "maximum LOD" loosely for the highest
   LOD across matrices; an extractor must not map that to the ULOQ.
2. **What similar resources report.** Methods2AOP (58 fields in 12 groups, 24 ranked fields in the
   paper) is strong on species, strain, husbandry and the direct, indirect or proxy relationship
   between a readout and a key event. It has no LOD, LOQ, replicate, concentration-range, timepoint
   or control fields, and it keeps units, normalisation and statistics in one free-text `Analysis`
   cell. The AOP-Wiki records methods as free text with no structured performance fields. No
   resource reviewed offers performance, replication or controls as method-catalogue fields; MIQE
   and ARRIVE are the nearest sources for their wording.
3. **Units.** Controlled vocabularies exist: UCUM for machine-readable codes (`ng/mL`) and the OBO
   Unit Ontology (UO) for stable term ids. The adopted design is a UCUM code picked from a list and
   validated on save, the UO id beside it, and an unmapped unit kept as flagged free text. No
   automatic conversion between units. Build in progress (migration 47).

### Decisions and rulings to confirm

4. **Hand-entered methods are exempt from "quote or empty".** Their values carry a "user-entered,
   not reviewed" label and can never rise above the proposed-method authority, so they cannot enter
   the export floor. Applied as the default; confirm.
5. **Sharing with all users is an exception to decision D1** (members of projects that assessed the
   key event only). Applied as an explicit user choice with a consent line; confirm.
6. **Contribution licence.** The consent line names CC BY 4.0 for text shared with all users.
   Whether that is adequate is a question for counsel.
7. **Who may share into a project.** Membership of the project is enough today; the earlier
   curator right was dropped with the old project route. Confirm or restore.
8. **Public ids reveal private volume.** Method ids count private rows too. Accepted and
   documented, or allocate private ids from a separate range.
9. **Withdrawn shared methods leave a content-free tombstone** so a shared KE link does not vanish;
   a private, unlinked draft is hard-deleted.
10. **Personal data in exports.** The author's id is stripped for everyone in exports. Showing user
    names needs a lawful basis (question for the data protection officer). ORCID and contact
    fields are not built.

### Fields and design to decide

11. **Where run-level facts live.** Dose range, duration, n, controls and timepoint are facts of
    one experiment, while LOD and the assay principle are facts of the method. Decide between the
    method row, the test-system row and the study record before adding the columns. The reviewers
    lean to the test-system row for run facts and the study record for sample size, effect size,
    dose spacing and measured against nominal concentration.
12. **Build order suggested by all three reviews:** figure captions in the extraction input; the
    five-part shape (text, value, unit, n of basis, basis) with a unit column for LOD and LOQ;
    ULOQ and the saturation note; replicate structure and unit of analysis; precision as separate
    intra- and inter-assay CVs with their n; the three controls and the normalisation; exposure
    duration, timepoint and concentration range; a closed `validation_state` and
    `demonstrated_taxon` with `domain_match` (audit item TX-16, still open).
13. **Reuse Methods2AOP names** where one exists (`Endpoint Relationship`, `Study Test Guideline`,
    `Exposure Duration`); add `method_type`, `complexity_level` and `window_of_sensitivity` as
    optional fields; split interference from limitations; take OBI, BAO and UO as vocabularies.
14. **Leave out** ranking, popularity and any readiness or confidence level (the catalogue stays
    outside weight of evidence, NM-08).
15. **Measure before building the "useful" tier.** Run extraction with the candidate fields over
    the papers cached for AOP 277 and count how often each returns a verifiable quote. A field that
    fires under about 5% of the time is a column of empty strings, and an empty column reads as a
    deficiency of the method.
16. **Show absence honestly.** After extraction has run, an empty performance field should read
    "not stated in the source", which differs from "nobody extracted it".
17. **Never compute a derived quantity** (dynamic range from LOQ and ULOQ, minimum detectable
    difference from CV and n). Show the inputs side by side.
18. **Concentration verification** (measured against nominal exposure concentration) matters but
    belongs in the study evidence record, not in the methods catalogue.

### Open checks

19. **Run the first extraction against a real model** to see whether the closed schema is accepted
    and how many quotes verify. Nothing in the extraction path has run against a real model yet.
20. **Unverified external facts.** Guideline clause numbers (ICH Q2(R2), OECD GD 34 and GD 211),
    OECD TG and GD number formats, DB-ALM identifier stability, protocols.io DOI structure, RRID
    syntax, and the licence terms of BAO, OBI, invitrodb annotation, DB-ALM, OHT 201 and Methods2AOP
    (the plan's decision D10 waits for counsel). Section 5.5 lists what could not be retrieved.
21. **Not built yet:** the `sop` reference row for protocols, ORCID and contact fields, a check
    that a stored key event still exists in the AOP-Wiki snapshot, and extraction that runs
    automatically after an assessment (kept manual so a reviewer chooses when to spend the quota).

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
10. After the comparison in section 5: reuse Methods2AOP names where one exists
    (`Endpoint Relationship`, `Study Test Guideline`, `Exposure Duration`), add `method_type`,
    `complexity_level` and `window_of_sensitivity` as optional fields, split interference from
    limitations, and take OBI, BAO and UO as the assay and unit vocabularies. Methods2AOP has no
    upper-limit field, so priority 3 stands unchanged.

## 5. What similar resources report

Added 2026-12-17 after the owner asked what comparable resources, Methods2AOP and the AOP-Wiki
report about methods. Evidence labels: **V** means retrieved and read in this pass (Europe PMC
full text, the workbook TSVs in this repository, or an AOP-Wiki help page); **S** means seen only
in a search-result summary or an abstract; **U** means unverified, named from memory or not
retrievable. No PDF was read. Several Europe PMC full-text requests returned server errors, so
some 2026 papers are known from abstracts only (marked S).

### 5.1 Methods2AOP (what the workbook and the paper define)

**Workbook (V, `docs/data/methods2aop/fields.tsv`).** 58 rows in 12 groups once the
`Study Species` and `Study species` spellings are merged. Group sizes: Study Species 10, Study
Subject Type 9, Study Husbandry/Care 7, Assay Documentation 6, Study Documentation 6, Stressor 4,
Assay Measurement 4, Exposure 4, and 2 each for Assay Characteristic, Assay Sample from Study,
Study Limitations and Assay Input Sample from Study. Each row carries a study scope (in vitro and
in vivo 37, in vivo 13, in vitro 7, in silico 1), an ontology prefix and a definition. The 15
ontologies are CHEBI, CLO, CO, EFO, EXO, GO, IAO, NCBI Taxon, NCIT, OBI, PATO, RO, UBERON, UO and
VO. The workbook has no field for LOD, LOQ, upper limit of quantification, dynamic range,
replicates, controls as such, concentration range or measurement timepoint. This settles the
question left open in section 1 ("whether the Methods2AOP list has an upper-limit field"): it has
none. Units, normalisation, threshold and statistics are named together inside one cell definition
(`Analysis`), so they exist as a topic and not as separate fields. The `examples.tsv` sheets use at
least one field name (`Culture Conditions`) that is absent from `fields.tsv`; the field list and
the worked examples are therefore not fully aligned.

**Paper (V, PMC13151919, Table 1).** The paper ranks 24 information fields, which differ from the
58 workbook rows. Each has a scope (Scientific/Technical, Analysis/Interpretation,
Validation/Regulatory) and an input type (ConVocab, meaning a term list, or Free Text). Ranks in
brackets.

| Group | Fields (rank) |
|---|---|
| Scientific/Technical | targeted biological endpoint (1), method type (4), experimental setting (6), detection technology (7), species specificity (8), references (10), tissue or cell type specificity (11), interferences or confounder (15, free text), limitations (16, free text), summary (17, free text), duration of treatment (18), window of sensitivity (19), complexity level (20), other factors (23, free text), factor for IVIVE applicability (24, free text) |
| Analysis/Interpretation | relationship between detection technology and measured endpoint (2), relevance to the AOP KE, one per linked KE (13), other KEs the method has been applied to (14), preference ranking among methods for a KE (21) |
| Validation/Regulatory | measured observation if the relationship is indirect (3), standard protocol availability (5), method trade name and provider (9), status of the method, validated or not (12), popularity (22, free text) |

The paper's tiering is study type (in vitro, in silico, in vivo, human, ecological, other or
unclear), then study-type-specific groups, then detailed fields. It places stressor information and
assay (readout) information as separate blocks that attach to the study-type block. The workshop
themes it reports (Table 2) include method uncertainty, validation or readiness status, and
"quantitative aspects", which shows that the community asked for performance information that the
workbook does not contain. The paper names CAMERA and CEBS as existing resources with similar
metadata and the OECD Harmonised Templates as frameworks to stay interoperable with; it cites
GD 211 and OHT 201 as a cue for future field development (V).

**Mapping of the specialists' fields to Methods2AOP.**

| Proposed field (sections 1 to 3) | Methods2AOP field, if any | Gap |
|---|---|---|
| `readout_unit`, `readout_basis`, `normalised_to` | `Analysis` (one cell: normalisation, threshold, statistics, reported units) | No separate unit or basis field. UO is in the ontology list but the workbook applies it to durations and frequencies only |
| `exposure_duration`, `readout_timing` | `Exposure Duration`, `Exposure Frequency` (in vivo only); `Duration Before First Exposure` (in vitro); paper rank 18 "duration of treatment" | No in vitro exposure duration in the workbook and no time from exposure to measurement. Specialists are stronger |
| `concentration_or_dose_range`, `n_levels` | none | Missing in both. The `Stressor` group has route, solvent, stressor and purity |
| `replicates`, `unit_of_analysis` | none (`Population` for in vivo distinguishes individual from group) | Missing. Specialists are stronger |
| `variability_statistic`, `statistical_test` | inside `Analysis` ("Statistics") | Bundled in one cell |
| `acceptance_criteria` | inside `Analysis` ("Threshold") | Bundled |
| Controls (positive, negative, vehicle, viability) | `Solvent (was vehicle)` only | Positive, negative and cytotoxicity controls missing. Examples sheets record a vehicle per assay |
| `limit_of_detection`, `limit_of_quantification`, `uloq_or_upper_range`, `dynamic_range` | none | Missing in the workbook and in the 24 ranked fields. Specialists are stronger |
| `minimum_detectable_change`, `precision_*`, `reproducibility_*` | none | Missing |
| `interference_note`, `specificity_note` | paper rank 15 "interferences or confounder"; workbook `Other Limitations` | The paper ranks interference as its own field; the workbook folds it into limitations |
| `limitations`, `applicability_domain` | `Other Limitations`, `Domain of Applicability Considerations` (free text) | Covered |
| `test_substance`, `purity`, `solvent` | `Stressor`, `Purity/Mixture Composition`, `Solvent (was vehicle)` | Covered. No measured against nominal concentration |
| `demonstrated_taxon`, life stage, sex, `domain_match` | `Study Species` group (host and target species, strain), `Sex`, `Life Stage`, `Age at initiation`; paper ranks 8 and 11 | Covered and richer than the specialists' list (host and target species split). `domain_match` as a derived flag is Ponder's own |
| `level_of_organisation`, proxy readout | `Endpoint Relationship` (direct, indirect, proxy); paper ranks 2 and 3 | Methods2AOP is stronger: it records the relationship between readout and key event explicitly |
| `validation_state` (closed vocabulary), `regulatory_acceptance_note` | `Study Test Guideline` (NCIT), `"readiness/confidence" level` (marked "to be defined"); paper ranks 5 and 12 | No value list defined by Methods2AOP, so Ponder's closed list is original work |
| `test_guideline` as programme plus number | `Study Test Guideline` (example "OECD TG 456") | One string, same weakness as Ponder's |
| `reagent_identity` (kit, vendor, RRID, catalogue number) | `Reagent (rather than source)` (kit vendor, in-house); paper rank 9 "trade name and provider" | No identifier scheme |
| Cell-line provenance, passage, authentication | `Cell Line` (CLO), `Cell` (CL), `Passage Number (at treatment)`, `Culture Mode`, `Genetic Transformation`, `Growth Environment` | Identity and passage covered. No authentication, mycoplasma status or Cellosaurus id |
| `sample_processing_and_storage` | `Processing/Storage`, `Input Sample` | Covered |
| `protocol_reference` | `SOP`, `Protocol (SOP)`, `Publication`, `Study Publication` (each defined twice, in two groups) | Covered, duplicated |
| `instrument`, `detection_technology` | `Instrument`, `General Technology`; paper rank 7 | Covered |
| `target identifier` | `Endpoint Molecular Target` (free text), `Molecular Target` (GO) | No UniProt, Entrez Gene or ChEBI identifier |
| `data_availability` | `data source` (in silico scope only) | Weak |
| In vivo design (randomisation, blinding, animals per group) | `Population`, `Caging Parameters`, `Feed`, `Light Cycle`, `Modification` | Husbandry is richer than the specialists' list; randomisation and blinding are missing |
| `throughput` | none | Missing |
| `method_version`, `supersedes` | none | Missing |
| Associated key events | `Associated KEs` (a KE number); paper ranks 13, 14, 21 | Covered. Ranking and popularity (21, 22) conflict with NM-08 and should stay out |

**Fields in the Methods2AOP paper that no specialist list contains:** method type (4), window of
sensitivity (19), complexity level (20), IVIVE applicability factor (24), summary (17), and the
relevance-to-KE field with one entry per linked KE (13). Method type, window of sensitivity and
complexity level are candidates for Ponder; the rest overlap fields Ponder already has or conflict
with NM-08.

**Where Methods2AOP is weaker than the specialists:** it has nothing on analytical performance,
replication, controls, concentration range or measurement timing. **Where it is stronger:** species
and strain detail, husbandry, readout-to-key-event relationship, and a published ontology prefix
for most fields.

### 5.2 Comparable resources and reporting standards

| Resource | What it reports | Maintainer, licence | Evidence | What Ponder could reuse or align with |
|---|---|---|---|---|
| OECD GD 211, describing non-guideline in vitro methods (ENV/JM/MONO(2014)35) | Information a developer should give so a regulator can judge data quality; covers the experimental system, protocol, performance metrics and assay quality statistics | OECD; reuse terms U | S (search summaries and the ToxTemp abstract). Field list U | Section headings as a checklist for the `useful` tier. Not retrieved field by field |
| ToxTemp, template for cell-based test methods (Krebs et al., ALTEX 2019, doi:10.14573/altex.1909271, PMID 31658359) | Annotated template meeting GD 211, stating the expected level of detail, acceptance criteria for test elements and a transparent definition of the cells; a database with over 20 example descriptions | Authors; ALTEX, not open access | S (abstract). Template fields U | Closest published match to the performance and cell-definition gaps. Read the full template before finalising cell-line fields |
| OECD Harmonised Template 201, intermediate effects (Carnesecchi et al., Regul Toxicol Pharmacol 2023, doi:10.1016/j.yrtph.2023.105426, PMID 37277057) | Standard format for non-apical observations; the Effect Identification section holds Process and Object fields drawn from OECD picklists; maximum-detail field set, with Word specification and XML schema | OECD; reuse terms U | V for Process and Object (read in Hill 2026 below); S for the rest | The Process and Object picklists, once obtained, as the target vocabulary for `ke_component` alignment. Already in the OHT 201 note of `METHOD_REPORTING_FRAMEWORKS.md` |
| ToxCast and Tox21 assay annotation in invitrodb (US EPA) | Hierarchy of assay source, assay, assay component and assay component endpoint; annotation fields include detection technology type, technological target type, signal direction and intended target family; per-curve quality flags for curve fit, chemical quality control and technological interference | US EPA; public data, licence terms U | V for `intended_target_family` and the flags (Hill 2026); S for the hierarchy and the other field names (tcpl vignette, NICEATM poster) | Hierarchy as a model for assay versus run facts (see section 2, finding 6). `signal direction` and `detection technology type` as closed vocabularies. Flag types as an interference taxonomy |
| Curated HTS (cHTS) with OHT 201 mapping (Hill et al., Front Toxicol 2026, doi:10.3389/ftox.2026.1886801, PMID 42703515, CC BY, PMC13546805) | Annotates ToxCast and Tox21 assays to Mode of Action, regulatory endpoint and Mechanistic Target with OBO Foundry terms; maps these to OHT 201 Process and Object; served through the NIH Integrated Chemical Environment | NIEHS NICEATM and collaborators; CC BY | V (Methods and Results read) | Recent worked example of the same mapping Ponder needs. Mechanistic Target annotations resemble Ponder's `ke_component`. Their assay-level limitations and interference review is a field model |
| Mapping ToxCast and Tox21 endpoints to key characteristics of carcinogens (Cuomo et al., EHP 2026, doi:10.1021/ehp.6c00478, PMID 43135725, PMC13832376) | Assay-endpoint to mechanism mapping | Authors; licence not checked | S (title only) | Another assay-to-mechanism layer; no new fields expected |
| CAMERA and CEBS (NIEHS and NICEATM) | CAMERA gathers validated NAMs with test method details such as chemical applicability domain, related key events and reference chemicals, searchable by method type, defined approach, endpoint and regulatory guidance; CEBS is a toxicogenomics and study database | NICEATM under ICCVAM; licence U | S for CAMERA (search summaries); V that Methods2AOP names both | `reference_compounds` and `applicability_domain` appear here as first-class fields, which supports the specialists' priority. No pinned field schema was retrieved |
| EURL ECVAM DB-ALM | Method summaries (test system, endpoints, data analysis and prediction model, as seen in one summary) linked to numbered protocols; open dataset from the JRC | EU JRC; licence U (page blocked) | S | `Protocol identifier` and `DB-ALM id` as a cross-reference. Field schema U |
| BioAssay Ontology (BAO). Abeyruwan et al., J Biomed Semantics 2014, doi:10.1186/2041-1480-5-S1-S5, PMID 25093074; Vempati et al., PLoS One 2012, doi:10.1371/journal.pone.0049198, PMID 23155465; 2026 release 2.8.16 update, doi:10.1186/s13326-025-00342-5, PMID 41821121 | Classes for assay format, endpoint, detection method, design and target; the 2026 update adds toxicological measurement and PK/PD terms and aligns anatomy with UBERON and chemistry with ChEBI | BAO developers; licence U | S (abstracts) | Grouping vocabulary for `classification` and `detection_technology`, with OLS lookup. Complements OBI and does not replace it |
| Ontology for Biomedical Investigations (Bandrowski et al., PLoS One 2016, doi:10.1371/journal.pone.0154556, PMID 27128319; Vita et al., Database 2021, doi:10.1093/database/baab040, PMID 34244718) | Assay, protocol, specimen and data-transformation classes; used by Methods2AOP for most assay fields | OBI consortium; licence U | S (titles); V that Methods2AOP uses OBI IDs | Primary assay-term vocabulary because the seed already carries OBI IRIs |
| ChEMBL assay annotation (Integrating AI and manual curation, J Cheminform 2026, doi:10.1186/s13321-026-01165-x, PMID 41680846, PMC12903245, CC BY 3.0 IGO) | "Perfect assay description" template; ASSAY_TYPE categories; BAO endpoint and format annotation; curated assay organism, protein variant, cell line mapped to Cell Ontology; assay group and category | EMBL-EBI; CC BY 3.0 IGO for the article | V for headings and abstract; the template's field list was not retrieved | Evidence that a curated catalogue added organism, cell-line ontology mapping and a method-entity NER step, the same steps Ponder plans. Template fields U |
| PubChem BioAssay semantic annotation (J Cheminform 2026, doi:10.1186/s13321-026-01229-y, PMID 43133529) | RDF statements using BFO, OBI, IAO, BAO, CiTO, PRO and GO | NCBI PubChem; CC BY article | S | Confirms the OBI, IAO, BAO stack Methods2AOP already uses |
| DrugMatrix in vitro bioassay FAIR enhancement (Sci Data 2026, doi:10.1038/s41597-026-07570-z, PMID 43058130) | Curated assay metadata; unchecked entries resolved; archived on Zenodo and planned for ChEMBL 38 | Authors; article CC BY-NC-ND | S | A precedent for resolving missing experimental detail by curation |
| MIAME (Brazma et al., Nat Genet 2001, doi:10.1038/ng1201-365, PMID 11726920) | Minimum information to interpret a microarray experiment | Former MGED Society | S (title, abstract of a later review); item list U | Model for the omics `data_availability` field |
| MIQE (Bustin et al., Clin Chem 2009, doi:10.1373/clinchem.2008.112797, PMID 19246619; updated 2025 per PMID 41603592) | Minimum information for publishing qPCR experiments: assay design, reagents, normalisation, quality control | Authors | S (titles and abstracts); item list U | Source for `reagent_identity` and `normalised_to` wording for qPCR readouts |
| ARRIVE 2.0 (Percie du Sert et al., 2020, doi:10.1177/0271678X20943823, PMID 32663096, PMC7430098) | Reporting items for animal studies, split into an essential set and a recommended set | NC3Rs | S (title); item content from memory, U | Source for the in vivo design items (randomisation, blinding, group size) |
| Klimisch 1997 (doi:10.1006/rtph.1996.1076, PMID 9056496); ToxRTool (Schneider et al., Toxicol Lett 2009, doi:10.1016/j.toxlet.2009.05.013, PMID 19477248); CRED (Moermond et al., Environ Toxicol Chem 2016, doi:10.1002/etc.3259, PMID 26399705; Kase et al., Environ Sci Eur 2016, doi:10.1186/s12302-016-0073-x, PMID 27752442); EthoCRED (Biol Rev 2025, doi:10.1111/brv.13154, PMID 39394884, PMC11885694); SciRAP (Beronius et al., J Appl Toxicol 2018, doi:10.1002/jat.3648, PMID 29806706) | Criteria for judging the reliability and relevance of a study, scored from what the report states | Authors, SciRAP team, Swiss Ecotox Centre | S (titles and abstracts); criterion lists U | They define what a reader needs to find in a report, so they supply a checklist for "not stated in the source" (section 3, finding 5). They score studies; they hold no per-method record |
| Good Cell Culture Practice (Pamies et al., ALTEX 2017, doi:10.14573/altex.1607121, PMID 27554434; Pamies et al., ALTEX 2018, doi:10.14573/altex.1710081, PMID 29697851; Pamies et al., Stem Cell Reports 2024, doi:10.1016/j.stemcr.2024.03.009, PMID 38670111) | Cell-line identity, authentication, quality management, microphysiological-system criteria | Authors; CAAT and EU partners | S (titles) | Source for authentication, mycoplasma and passage fields |
| protocols.io and similar protocol repositories | Steps, materials, guidelines, references; a DOI at publication; a Creative Commons licence by default (per a publisher guidance page) | protocols.io; terms of use U | S | A `sop` reference row can hold a protocols.io DOI. No structured schema retrieved |
| FAIR AOP Cluster roadmap (Mortensen et al., Comput Toxicol 2025, doi:10.1016/j.comtox.2025.100368, PMID 40950714, PMC12425154) | States that the AOP-Wiki does not allow consistent description of test methods or linkage of KEs to methods; Methods2AOP targets the AOP-Wiki data model; EPA plans ToxCast assay to AOP mapping following Methods2AOP; the EPA AOP-DB interface was decommissioned in February 2025 | FAIR AOP Cluster workgroup | V (text read) | Context: no maintained public resource links assays to KEs at the field level beyond what is listed here |
| IUCLID endpoint study records (ECHA) | Study records in the format the OECD Harmonised Templates specify for regulatory submission | ECHA and OECD | U (not retrieved) | Same alignment target as OHT 201 |

A direct search of Europe PMC for a catalogue of methods linked to AOP key events returned
Methods2AOP and the FAIR AOP roadmap as the only relevant hits. That is a search outcome and not
proof of absence.

**What this type of resource reports, in pattern.** Assay-annotation resources (ToxCast, ChEMBL,
BAO, PubChem) describe the identity of the assay: format, technology, target, readout direction,
organism and cell line. They carry quality as per-datum flags (ToxCast curve-fit, chemical
quality control, interference) and not as assay-level performance fields. Validation catalogues
(DB-ALM, CAMERA, GD 211, ToxTemp) add performance, reference chemicals, applicability domain and
prediction model, mostly as prose or as documents. Reporting standards (MIQE, MIAME, ARRIVE) are the
only sources of replicates, controls, normalisation and reagent identity. Reliability tools
(Klimisch, ToxRTool, CRED, SciRAP) check whether a report states these things. No single resource
combines the four layers, which is the position the specialists' lists occupy.

### 5.3 What the AOP-Wiki reports about methods (structure only)

Read from the AOP-Wiki help pages for key events and key event relationships (V). Field names
and structure are described here, and no AOP-Wiki wording is reproduced. Field types marked
"inferred" come from the help text and not from the database schema.

| Entity | Field | Structure |
|---|---|---|
| Key event | Title, short name | Free text |
| Key event | Event components (process, object, action) | Ontology-controlled, repeatable |
| Key event | Level of biological organisation | Picklist |
| Key event | Taxonomic, life stage and sex applicability | Structured lists (inferred) |
| Key event | Prototypical stressors | Structured (inferred) |
| Key event | Evidence for perturbation by a stressor (MIE only) | Free text |
| Key event | Biological domain of applicability, evidence for it | Free text |
| Key event | Key event description | Free text |
| Key event | How it is measured or detected | Free text, one block per key event, with no sub-fields |
| Key event | References | Repeatable list |
| Key event relationship | Upstream and downstream event | Links to two key events |
| Key event relationship | Description, evidence summary, biological plausibility, empirical support, uncertainties, evidence collection strategy | Free text, one field each |
| Key event relationship | Domain, taxonomic, life stage and sex applicability | Structured lists |
| Key event relationship | Quantitative understanding: response-response relationship, time-scale, feedback loops | Free text |
| Key event relationship | Known modulating factors | Structured table |
| Key event relationship | References | Structured list |

The Methods2AOP paper reports that authors also rate the weight of evidence and quantitative
understanding of each relationship on a high, moderate, low scale (V, paper text).

What is missing for methods, in structural terms: a method is not an entity, so there is no method
identifier, no link table between methods and key events, no unit, timepoint, replicate, control or
performance field, no controlled vocabulary for assay type or technology, and nothing that records
which species or system a measurement was made in. The empirical support field of a relationship is
free text and carries no structure for the measurement behind it. The Methods2AOP paper states the
same gap (V). Ponder's standing rule applies: none of the free-text content is reused, and only
field names and structure are used here.

### 5.4 Implications for Ponder

**Fields to add or rename for alignment**

1. Keep `endpoint_relationship` (direct, indirect, proxy) and treat it as the Methods2AOP
   `Endpoint Relationship` field under another name; it is stronger than the specialists'
   `level_of_organisation` alone.
2. Name the test-guideline fields `Study Test Guideline` equivalents and add the programme and
   number split (shared weakness, one fix).
3. Add `method_type` and `complexity_level` (paper ranks 4 and 20) as optional vocabulary fields,
   and `window_of_sensitivity` (rank 19) as optional free text.
4. Split `interference_note` out of `limitations`, as the paper ranks interference separately
   (rank 15).
5. Record exposure duration for in vitro methods, which the workbook lacks, and add measurement
   timepoint. Reuse the workbook's `Exposure Duration` label for the exposure part.
6. Keep reagent identity as `reagent_identity` with an optional RRID or vendor catalogue number;
   the workbook field `Reagent (rather than source)` has no identifier scheme.
7. Keep the performance, replicate, control, concentration-range and normalisation fields in the
   specialists' sections. No comparable resource gives them as fields, and the reporting standards
   (MIQE, ARRIVE) are the nearest sources for their wording.
8. Leave out ranking and popularity (paper ranks 21 and 22) and the workbook's "readiness or
   confidence level". NM-08 keeps the catalogue outside weight of evidence.

**Vocabularies to adopt**

| Use | Vocabulary | Reason |
|---|---|---|
| Assay, protocol, specimen, data transformation | OBI | Methods2AOP and PubChem both use it; the seed already holds OBI IRIs |
| Assay format, endpoint, detection method | BAO | Adds the ChEMBL and PubChem vocabulary for these concepts; licence to confirm |
| Units | UO | In the Methods2AOP ontology list already |
| Cell line, cell type | CLO, CL, and Cellosaurus ids for lines | Workbook uses CLO and CL; Cellosaurus addition is a Ponder choice, unverified here |
| Species, strain | NCBI Taxon, EFO | Workbook choice |
| Key event process and object | OHT 201 picklists, after obtaining a pinned copy | The mapping target of Hill et al. 2026 |
| Target identifiers | UniProt, Entrez Gene, ChEBI | Neither Methods2AOP nor the AOP-Wiki supplies them |

**What the specialists' lists already cover better than the existing resources**

- Analytical performance (LOD, LOQ, ULOQ, saturation, precision, minimum detectable change) is
  absent from Methods2AOP, the 24 ranked fields and the AOP-Wiki; the only comparable fields are
  reference compounds and applicability domain in CAMERA and the validation material of DB-ALM and
  GD 211.
- Replicates with a unit of analysis, the three-way controls split, normalisation basis and
  measured against nominal concentration are found only in the reporting standards, never in a
  method catalogue.
- The provenance rules (quote or empty, origin, performance basis, "not stated in the source") have
  no counterpart in the resources reviewed.
- The visibility and ownership model for user-entered methods has no precedent in the resources
  reviewed.

**Where the existing resources are better and Ponder should borrow**

- Species and strain split (host and target), husbandry and age fields from Methods2AOP.
- Assay, component and endpoint hierarchy plus signal direction and quality-flag taxonomy from
  ToxCast.
- Process and Object alignment from OHT 201 and the cHTS mapping.
- Reference-chemical and applicability-domain fields from CAMERA.

### 5.5 What could not be retrieved

- Full text of GD 211 and OHT 201 (PDF and OECD site blocked or not read), the ToxTemp template
  (not open access), DB-ALM field schema and licence, CAMERA field schema, and IUCLID study-record
  fields.
- Europe PMC full text for Cuomo 2026, the BAO 2026 update, the PubChem RDF paper and DrugMatrix
  (server errors); they are cited from abstracts only.
- Licence terms for BAO, OBI, invitrodb annotation, DB-ALM and OHT 201.
- The MIQE, MIAME, ARRIVE and reliability-tool item lists were not re-read; content statements
  about them rest on general knowledge and are marked U.
