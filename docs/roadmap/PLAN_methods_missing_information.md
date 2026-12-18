# Plan: closing the information gaps in the methods catalogue

Written for: the Ponder owner and the catalogue developers.

Status: decisions taken by the owner on 2026-12-18, walking through the 21 points of
[METHODS_missing_information.md](METHODS_missing_information.md). Parent plan:
[PLAN_methods_catalogue.md](PLAN_methods_catalogue.md).

## Governing rule: methods are study-agnostic

The catalogue describes a method, not an experiment that used it. A field belongs in the catalogue
only if it is true of the method whichever study applies it. Dose range, exposure duration,
timepoint, replicates, sample size, controls used in a run, normaliser used in a run and
concentration verification are study design. They stay out of the catalogue and, where wanted, go to
the study evidence record. This replaces the reviewers' suggestion of a per-run "test-system row"
for run facts (point 11) and removes the catalogue columns they proposed for those facts.

Performance fields (LOD, LOQ, ULOQ, precision) stay, because they describe what the method can do.
Each carries the matrix and the basis it was determined in, and the source it comes from.

## Decisions

| # | Point | Decision |
|---|---|---|
| 1-3 | Answers (ULOQ not "maximum LOD"; what Methods2AOP and the AOP-Wiki report; units as UCUM plus UO) | Accepted as written. No "maximum LOD" field. Unit build (migration 47) continues |
| 4 | Hand-entered methods | **Require a source.** Exempt from the quote rule, but each needs a DOI, a URL or a stated basis (for example an in-house SOP), recorded in `source_kind`. Labelled "user-entered, not reviewed", capped at proposed-method authority, never in the export floor |
| 5 | Sharing with all users | Confirmed. Explicit user choice with a consent line, logged in provenance. Exception to D1 |
| 6 | Contribution licence | Ship CC BY 4.0 in the consent line. Counsel question added to OPEN_DECISIONS.md |
| 7 | Who may share into a project | Any project member (today's rule) |
| 8 | Public ids | **One sequence for every method, public or private.** An id says nothing about visibility. Accepted: the total count of methods is inferable |
| 9 | Withdrawal | Shared or linked rows leave a content-free tombstone; private, unlinked drafts are hard-deleted |
| 10 | Personal data in exports | Author id stripped for everyone. No names, no ORCID, no contact fields |
| 11 | Where run-level facts live | **Not in the catalogue** (see governing rule). Method row holds assay-intrinsic facts only |
| 12 | Build order | Adopted, with the study-design items removed (see Build steps) |
| 13 | Methods2AOP alignment | Adopted: reuse names (`Endpoint Relationship`, `Study Test Guideline`); optional `method_type`, `complexity_level`, `window_of_sensitivity`; split interference from limitations; OBI and UO now, BAO after its licence is confirmed. `Exposure Duration` is **not** adopted (study design) |
| 14 | Left out | Ranking, popularity, readiness or confidence level (NM-08) |
| 15 | Measure first | Gate for the "useful" tier: a field returning a verifiable quote in under about 5% of AOP 277 papers stays unbuilt |
| 16 | Absence | Three states: value, "not stated in the source" (after `extraction_version > 0`), "not yet extracted" |
| 17 | Derived quantities | Never computed. Inputs shown side by side |
| 18 | Measured vs nominal concentration | Dropped |
| 19 | First real-model run | Right after step 1 (captions); it also yields the reporting rates for point 15 |
| 20 | Unverified external facts | Verify all before a build step depends on them (step 0) |
| 21 | Not built yet | Schedule the `sop` reference row and the key-event existence check. Not scheduled: ORCID and contact fields, automatic extraction after an assessment |

## Fields kept, moved or dropped under the governing rule

| From the reviews | Outcome |
|---|---|
| `readout_unit`, `readout_scale`, `readout_basis` (absolute or relative) | Keep: property of the readout |
| LOD, LOQ, ULOQ, `saturation_note`, each with unit, matrix and basis; `performance_basis` | Keep |
| `precision_intra_assay_cv`, `precision_inter_assay_cv`, each with n of basis | Keep as method characterisation from a validation source; "n" here is the validation n, not an experiment's replicates |
| `minimum_detectable_change`, `calibration_model`, `accuracy_bias`, reproducibility within and between labs | Keep (useful tier, gated by point 15) |
| `acceptance_criteria` (prediction model, threshold rule defined by the method) | Keep when it is part of the method definition |
| `specificity_note`, `interference_note` (split from limitations), `applicability_domain`, `reference_compounds` | Keep |
| `demonstrated_taxon`, life stage, sex, `domain_match` | Keep as the method's applicability, with the mismatch recorded (TX-16) |
| Closed `validation_state`, `Study Test Guideline` as programme plus number, `method_version`, `supersedes` | Keep |
| `replicate_structure`, `unit_of_analysis`, `statistical_test` | Drop from catalogue (study design) |
| `required_controls` (positive, negative, vehicle or viability controls the method itself requires, as GD 211 field 2.7 asks) | **Keep, decided 2026-12-18.** One quoted field on the method row, extracted with a verifiable quote from the guideline or method description, or hand-entered with a source. Describes what the method requires, never what one run used |
| `control_positive`, `control_negative`, `control_vehicle`, viability control, `normalised_to`, `normaliser_verified` as columns for the controls a run used | Drop from catalogue (study design) |
| `exposure_duration`, `measurement_timepoint`, `concentration_or_dose_range`, `n_levels` | Drop (study design) |
| In vivo design items (randomisation, blinding, animals per group) | Drop |
| Test substance, purity, solvent | Drop (study) |
| Cell-line provenance, passage, authentication | Not a method property when it describes one run's cells. A method may state the required line or authentication practice in the protocol reference |

## Build steps

0. **Verify the external facts** listed in point 20 (guideline clause numbers, TG and GD formats,
   DB-ALM id stability, protocols.io DOI, RRID syntax, licences). Record each as verified or still
   unverified; counsel for licences (D10). No clause number or threshold is hard-coded before this.
1. Figure captions into the extraction input (`ordered_paragraphs`). Add the prompt rules "never
   report a CV without saying whether the paper called it intra- or inter-assay" and one tuple for
   the quoted fields shared by `prompt.py` and `methods.py`, with a test that keeps them in step.
2. **First real-model extraction** over the AOP 277 papers: confirm the closed schema is accepted and
   count verifiable quotes per candidate field (points 15 and 19).
3. Five-part shape (text, value, unit, n of basis, basis) for LOD and LOQ; `readout_unit`,
   `readout_basis`, `readout_scale`; `performance_basis`.
4. ULOQ and `saturation_note`.
5. Precision as two CVs with their n; `interference_note`; `applicability_domain`;
   `required_controls` (quoted, method-level).
6. Closed `validation_state`; `demonstrated_taxon` with `domain_match` (TX-16).
7. Methods2AOP alignment (point 13) and OBI and UO vocabularies.
8. Custom methods track, in parallel from step 1: `origin`, `created_by`, `created_at`,
   `visibility`, `source_kind` with a required DOI, URL or basis, `contribution_licence`, the
   `user_statement` marker, the `sop` reference row, one read-layer visibility filter with a test per
   consumer (list, detail, reverse view, coverage, matcher, csv, json, emod, view, reference
   methods), one id sequence, tombstones.
9. Surface: the three absence states (point 16); inputs shown side by side (point 17).
10. Key-event existence check against the AOP-Wiki snapshot.
11. Useful tier, only for fields that pass the 5% gate.

## Step 0 result: external facts checked on 2026-12-18

Three research passes read primary sources where they could. "Primary" means the guideline, registry
or project page itself; "secondary" means a search summary or abstract only. Licence rows are
factual findings, not legal advice.

### Guidelines and terms

| Item | Finding | Status |
|---|---|---|
| ICH Q2(R2) range | Range is the interval from the lowest to the highest result with suitable response, accuracy and precision. It is section 3.2. Detection and quantitation limits are not separate sections: they sit in 3.2.3 "Validation of Lower Range Limits". Section numbers differ from Q2(R1) | Verified primary |
| FDA and EMA M10 (2022) | Both use LLOQ and ULOQ; range is LLOQ to ULOQ. "Calibration curve and range" is 3.2.4 (chromatographic) and 4.2.3 (ligand-binding). M10 replaces the EMA 2011 guideline | Verified primary |
| OECD GD 34 | "Series on Testing and Assessment No. 34", ENV/JM/MONO(2005)14. Covers reliability, relevance, reproducibility within and between laboratories, reference chemicals, detailed protocol, applicability domain, in prose and not as one formal list | Verified primary (ICCVAM-hosted copy) |
| OECD GD 211 | "Series on Testing and Assessment No. 211", ENV/JM/MONO(2014)35. Template headings: 1 General information, 2 Test Method Definition, 3 Data interpretation and prediction model, 4 Test Method Performance, 5 Potential regulatory applications, 6 Bibliography, 7 Supporting information. Field 2.7 "Quality / Acceptance criteria" includes **positive and negative controls**; 4.1 robustness; 4.3 sensitivity, specificity, predictive values; 4.4 scope, limitations, applicability domain; 1.10 throughput; 4.2 reference chemicals | Verified primary (ICCVAM-hosted copy) |
| TG versus GD number | Different series. Store `tg_number` as text (for example "442D"), its adoption year or version (TG 442D changed in 2015, 2018 and 2022), and a separate integer `gd_number`, plus the title | Verified primary (TG header); library citation form secondary |
| Hook or prozone effect | At very high analyte concentration an immunoassay can read falsely low. The review calls it antigen excess or the prozone effect; "hook effect" is used elsewhere, and "prozone" is sometimes used for antibody excess, so the definition is checked each time | Verified secondary (abstract) |
| "Maximum limit of detection" | No standard term found. ULOQ is the standard name. A paper's "maximum LOD" most likely means ULOQ or the top of the linear range, but the extractor must not map it to ULOQ without the source's own definition | Not a standard term; ULOQ verified |

### Identifiers

| Item | Finding | Status |
|---|---|---|
| DB-ALM | Protocol documents are headed "DB-ALM Protocol n° 115"; the number is in the file name. Dataset published by JRC with the PID http://data.europa.eu/89h/b7597ada-148d-4560-9079-ab0a5539cad3. The protocol text itself says long-term online availability is not guaranteed. Store the number as a label with the dataset PID, not as a promised persistent URL | Verified primary (format); stability not guaranteed |
| protocols.io | DOI form `10.17504/protocols.io.<suffix>`; each published version has its own DOI with `/v<n>`. A DOI can be reserved before publication and stays the same afterwards | Verified secondary |
| RRID | Prefix `RRID:`. Antibodies `AB_` (Antibody Registry), cell lines `CVCL_` (Cellosaurus), software and databases `SCR_`. Organism formats vary by source (only the mouse MGI form was seen) | Verified secondary; organism forms unverified |
| Cellosaurus | Accession `CVCL_` plus code; identical to the cell-line RRID | Verified primary |
| UCUM | Store the case-sensitive code (`ng/mL`, `mg/L`, `umol/L`). One report gave version 2.3 dated 2026-12-08; recheck before citing a version | Verified primary; version date to recheck |
| UO | Ids `UO:0000021`, IRI `http://purl.obolibrary.org/obo/UO_0000021`. No formal UCUM mapping, so keep the UCUM code and the UO id as two columns | Verified primary |
| OLS | Base `https://www.ebi.ac.uk/ols4/api/`; lookup `/terms?iri=<IRI>`; search `/search?q=<text>&ontology=<id>`; returns `obo_id`, `label`, `iri` | Verified primary (called live) |
| UniProt, NCBI Gene, ChEBI | UniProt accession of 6 or 10 characters; NCBI Gene a plain integer; ChEBI `CHEBI:nnnn` | Verified secondary (ChEBI primary) |

### Licences

| Resource | Finding | Status |
|---|---|---|
| BAO | CC BY 4.0 (project GitHub README and LICENSE). Not listed on the OBO Foundry. BioPortal and OLS licence fields not read | Verified primary (GitHub). **Clears the BAO condition in point 13**, subject to attribution |
| OBI, UO | CC BY 4.0 (OBO Foundry) | Verified primary |
| Cellosaurus | CC BY 4.0 | Verified primary |
| UCUM | Free to reproduce and distribute; **no derivative works, no change to the code set**. Use the codes as published | Verified primary |
| Methods2AOP | Paper CC BY 4.0. Its supplementary table (Zenodo, DOI 10.5281/zenodo.18400991) is stated as CC BY 4.0 in the paper; the Zenodo record itself was not opened | Paper verified; Zenodo secondary |
| EPA ToxCast and invitrodb | EPA states its computational toxicology data is open, free of copyright restrictions for commercial and non-commercial use. invitrodb release notes not read | Verified primary (general statement); invitrodb specific unverified |
| DB-ALM dataset and protocols | No licence found; the JRC page was blocked. Protocols may carry third-party rights | **Unverified. Counsel or a JRC contact (D10)** |
| OHT 201 template and picklists | No licence found; OECD terms page blocked | **Unverified. Counsel (D10)** |
| OECD GD 34 and GD 211 | Per search summaries, OECD content from 1 July 2024 is CC BY 4.0 and older content falls under older OECD terms "similar to CC BY 4.0". Both guidance documents predate that, and the terms page was not read | Unverified. Cite and paraphrase headings only, no long quotes |

### What changes in the plan

- Point 13: BAO is cleared on licence, so BAO joins OBI and UO in step 7, with attribution.
- Point 21 and step 8: the `sop` row stores a protocols.io DOI as is, a DB-ALM number as a label with
  the dataset PID, and an RRID as text with its prefix.
- Units: UCUM code and UO id are separate columns; the UCUM code is never altered.
- Guideline fields: `tg_number`, version, and `gd_number` as separate columns.
- **Question for the owner, from GD 211 field 2.7:** the guidance places positive and negative
  controls and acceptance criteria inside the method definition. That makes "controls the method
  requires" a method-level fact. The run's actual controls stay out. **Decided: add a quoted
  `required_controls` field** (build step 5).
- Still unverified and not to be hard-coded: DB-ALM licence and persistence, OHT 201 licence and
  schema, the older OECD terms, invitrodb release notes, organism RRID forms, the UCUM release date,
  and the Zenodo record. The earlier clause numbers for ICH Q2(R2) and M10 above are now confirmed.

## Build status (pass A, 2026-12-18)

Migration 50 (`catalogue_method`, text columns, empty by default; 48 and 49 were taken by the
full-text source and run-usage migrations).

| Step | State |
|---|---|
| 1 One shared quoted-fields tuple | Done: `backend/catalogue/field_lists.py`, imported by `prompt.py`, `methods.py`; a test keeps the schema enum, the store and the migration columns equal. The prompt rule on CVs is also done |
| 3 Five-part shape for LOD and LOQ, readout fields, performance basis | Units, readout scale and basis were migration 47. Added `lod_basis`, `loq_basis`, `uloq_basis` (closed: determined_here, cited_from_source, manufacturer_stated). A per-field "n of basis" column was **not** added: the n travels inside the quoted value text |
| 4 ULOQ and `saturation_note` | `uloq` was migration 47; `saturation_note` added |
| 5 Precision, interference, applicability, required controls | `precision_intra_assay`, `precision_inter_assay`, `interference_note`, `applicability_domain` added. `controls` is relabelled "controls the method requires" in the prompt, dictionary and screens; no duplicate column |
| 6 Closed `validation_state`, `demonstrated_taxon`, `domain_match` | `validation_state` is enforced by `set_emod_fields`, curation and the typed form, one list; empty and `unknown` stay distinct (tested). `demonstrated_taxon` is quoted. `domain_match` (match, mismatch, unknown) is **set by a person only**: the catalogue holds no key-event taxonomic applicability, so it is not derived yet |
| Guideline split | `tg_number` (quoted), `tg_version` and `gd_number` (person-set); `test_guideline` stays the quoted free string |
| Prompt | Version 4. "Maximum LOD" is never mapped to `uloq`; no study-design field is asked for |

Not built (pass B): the three absence states, inputs shown side by side, the 5% gate run, the `sop`
row, the key-event existence check. The `domain_match` derivation waits for a key-event applicability
source in the catalogue.

## Build status (pass B, 2026-12-18)

Migration 51 (`catalogue_method`, text columns, empty by default). Prompt version 5. No model call,
no network and no extraction run was made.

| Step | State |
|---|---|
| 7 Methods2AOP alignment | **Done.** `Endpoint Relationship` is not a new column: the link already holds `relevance` and `proxy_for_effect`, so `methods.endpoint_relationship()` reads them as direct, indirect, proxy or unrated; shown in the key-event table, the panel CSV and the project CSV and EMOD exports, and named in the data dictionary. `Study Test Guideline` is a label on `test_guideline` in the screen and the dictionary; the column name is unchanged. Added `method_type` and `complexity_level` (free text: the Methods2AOP table loaded here carries no value list) and `window_of_sensitivity` (a quoted field, so the extraction prompt asks for it). No Exposure Duration, ranking, popularity, readiness or confidence field (a test checks the names) |
| 7 Vocabulary ids | **Done.** `assay_term_id` (OBI or BAO, syntax `OBI:0000070`) and `assay_term_label`, set by a person; nothing is fetched. Units keep UCUM plus UO. BAO added to `NOTICE` and `docs/SOURCES.yaml` as CC BY 4.0 (read on the project's GitHub page; the BioPortal and OLS licence fields were not read) |
| 8 `sop` reference row | **Done.** `backend/catalogue/sop_refs.py`. The `sop` role already existed. A protocols.io DOI (`10.17504/protocols.io.<suffix>`) and an RRID (`RRID:` prefix) are syntax-checked; a DB-ALM number is stored as a label with the JRC dataset PID in the locator; a URL and anything else are stored as typed. One `sop` row per method, in the custom method form (typed text, refilled on edit), the detail panel and the API (`sop_reference`) |
| 8 One id sequence | **Already held** (`allocate_method_id`, one `PM` sequence per kind letter, no visibility in the code). New test over private, project, platform and extracted rows: consecutive numbers, one prefix |
| 8 Tombstone and hard delete | **Already held** (`user_methods.remove`, three tests in `test_custom_methods.py`). Withdrawal now also drops the `sop` row |
| 8 One read-layer filter | **Already held** (`visibility.py`, used by every consumer). New parametrised test: private, projects, platform, against four viewers, for the list, explore, reverse view, reference methods, project view, coverage, drafts, CSV, JSON, EMOD and the matcher. The reverse view still needs the key event assessed in the caller's project, which is the key-event rule and not the visibility rule |
| 8 Exports strip `created_by` | **Already held.** New test adds the author as the viewer |
| 8 Hand-entered source required | **Already held** (`_check_source`). Tests added for the accepted and refused forms |
| 9 Absence states and side by side | **Done**, in `MethodsPanel` and `methodsData.ts`: "Not stated in the source" when `extraction_version > 0`, "Not yet extracted" when it is 0 and the origin is `extracted`, nothing for hand-entered or seeded rows and for person-set fields. LOQ and ULOQ appear in one row, lower beside upper; no range is computed |
| 10 Key-event existence check | **Done.** `backend/catalogue/ke_check.py` and `GET /catalogue/key-event-check` (administrators; 503 when no AOP-Wiki snapshot is loaded). It reuses the `ke_lookup` the catalogue already has and skips authored key events. Read-only |
| 11 Useful tier, 5% gate | **Not built, by design.** It needs a real extraction. `scripts/field_reporting_rates.py --db <assessments.duckdb> [--json] [--gate 0.05]` prints, per quoted field, the share of extracted methods with a stored quote. Not run against a real model |
| Counsel entry | **Done.** MC-1 (CC BY 4.0 for contributed text) and MC-2 (DB-ALM, OHT 201, older OECD terms) in `OPEN_DECISIONS.md` |

Left as it was: `domain_match` stays person-set; the per-field "n of basis" column was not added;
extraction of the new `window_of_sensitivity` is untested against a real model (step 2 of the plan).

## Open items

- Counsel: adequacy of CC BY 4.0 (point 6); licences in point 20.
- BAO adoption waits for its licence.
- Reviewers' lists are changed by the governing rule above. If any dropped field is wanted back as
  a method-level fact (for example required controls written into a guideline), say so and it is
  added with a quote from the guideline.
