# Checklist: Ponder against the AOP Handbook, FAIR and the AOP literature

Condensed from [PONDER_vs_AOP_Handbook_FAIR_gap_report.pdf](PONDER_vs_AOP_Handbook_FAIR_gap_report.pdf), prepared 2026-12-17 and updated 2026-12-21 (status read from the code at commit `a02d178`, then reviewed against `c17a7e0`; 50 pages). Covers the 50 open topics of the first edition (items rated WEAK or MISSING plus the inaccurate statements and open owner questions of section 7) and, in the last group, the items the update added. Items rated handles well or implemented are not listed. **Status** gives the report's rating and the state on 2026-12-21: open, partly closed or superseded. **Size**: S days, M weeks, L months or a decision outside engineering. **Report ref** gives the section and page of the full discussion, the appendix page of the item row, and the action number in the prioritised plan (section 6). Page numbers are PDF pages of the current report. Nothing was run for this update; each status is a reading of the source. The item-by-item evidence with file and line pointers is in [PONDER_vs_AOP_Handbook_FAIR_gap_evidence.md](PONDER_vs_AOP_Handbook_FAIR_gap_evidence.md).

## Edition, wording and attribution (§3.1)

| Item | Status | Gap (short) | Strategy | Size | Report ref |
|---|---|---|---|---|---|
| N1, E8, I5, J4 | WEAK<br>open | Neither the AOP's Handbook edition nor Ponder's rubric edition is recorded; rubric constants match no single 2.8 cell. | Keep two fields: the AOP's own edition (from the snapshot) and Ponder's rubric edition on each rating, and flag a difference. Correct the constants (E8, I5, J4 first: they change ratings), add a source fixture and a sources map. | S | §3.1 p.17<br>Appendix p.34, 35, 36<br>Plan #1 |
| F2 | WEAK<br>open | Methodology note credits Becker 2015 for the rubric ('Table 1 descriptors verbatim') and rank order. | Cite Handbook 2.8 Annex 1 as the normative text and Meek 2014 and Becker 2015 as its origin; check the rank-order sentence against the Becker full text. | S | §3.1 p.17<br>Appendix p.34<br>Plan #2 |
| G1 | WEAK<br>open | Uncertainties section cited at a wrong address at six sites. | Search and replace, plus a registry test that every section string exists in the Handbook. | S | §3.1 p.17<br>Appendix p.34<br>Plan #2 |
| I7 | WEAK<br>open | Modulating-factor rows flattened and filed under the wrong section. | Restore section string, render rows as a table, name the four effect kinds. | S | §3.1 p.17<br>Appendix p.35<br>Plan #5 |
| A3 | WEAK<br>open | AOP short-name limit is 120; Handbook says 90. | Change constant, message and test. | S | §3.1 p.17<br>Appendix p.31<br>Plan #3 |
| N2 | WEAK<br>open | OECD status collapsed from several fields (only oecd_status is ingested); review group (ESCA) undefined. | Stop the fallback, name the column for what it holds, take the vocabulary from the retrieved 2.8 review page and keep older labels as valid values. | S | §3.1 p.17<br>Appendix p.37<br>Plan #3 |
| P5 | WEAK<br>open | Reference format neither claimed nor checked. | State the format in the methodology note, or implement the style. | S | §3.1 p.17<br>Appendix p.37<br>Plan #4 |

## Built and tested, connected to nothing (§3.2)

| Item | Status | Gap (short) | Strategy | Size | Report ref |
|---|---|---|---|---|---|
| A9, A10, A11, K1 | WEAK<br>open | AOP completion module (abstract rule, field policy, stressor check) runs only in its test; the AOP page prints contributors, coaches and strategy as Not completed. | Wire into authoring/save paths; add Context, Strategy and people fields to the record; call stressor qualification (point of contact: see G-1). | M | §3.2 p.19<br>Appendix p.31, 36<br>Plan #15 |
| I4, O4 | WEAK<br>open | Feedback-loop marker can only be true in a test; no server sets it. | Set the flag from the feedback-loops topic result. | S | §3.2 p.19<br>Appendix p.35, 37<br>Plan #6 |

## Evidence that exists but is not rendered (§3.3)

| Item | Status | Gap (short) | Strategy | Size | Report ref |
|---|---|---|---|---|---|
| E4 | WEAK<br>open | Empirical evidence table reaches the console, no export renders it. | Render the Handbook's seven columns in order in Markdown and wiki pages; mark Ponder extras. | M | §3.3 p.19<br>Appendix p.33<br>Plan #19 |
| E5 | WEAK<br>open | Dose, time and incidence concordance subsections absent from the page. | Generate three unrated subsections from the grid and study records. | S–M | §3.3 p.19<br>Appendix p.33<br>Plan #5 |
| E9 | WEAK<br>open | Rationales cannot be followed to statement identifiers in the document. | Render statement identifiers beside each rationale. | S | §3.3 p.19<br>Appendix p.34<br>Plan #5 |
| J3 | WEAK<br>open | Essentiality table has the wrong columns. | Use four evidence-class columns (direct, indirect, absent, contradictory). | S | §3.3 p.19<br>Appendix p.36<br>Plan #5 |

## Other Handbook items (§3.4–3.5)

| Item | Status | Gap (short) | Strategy | Size | Report ref |
|---|---|---|---|---|---|
| D2, D3, D4, D5, D6 | WEAK<br>D4, D5 partly closed; others open | Evidence-collection elements Ponder omits (screening, appraisal, extraction, repositories, alternatives) are not declared on the page; D4 and D5 are partly closed. | One line or sentence per absent element; name the export bundle and per-arm query URL (strategy narrative and searches exist since 2026-12-21). | S | §3.4 p.20<br>Appendix p.33<br>Plan #4 |
| B1 | WEAK<br>open | alternatives) are not declared on the page. No check that an authored key event title names an object and a direction of change. | One warning-level lint rule beside the existing five. | S | §3.5 p.20<br>Appendix p.31 |
| E2 | WEAK<br>open | Plausibility prompt admits reviews, but retrieval strips them. | Exempt the plausibility pass from the research-only filter, or state the contradiction. | S | §3.5 p.20<br>Appendix p.33<br>Plan #7 |
| H5 | WEAK<br>open | Life-stage terms assessed but never written to the XML. | Add vocabulary and canonicaliser, write the element, say where NCBI IDs are. | M | §3.5 p.20<br>Appendix p.35<br>Plan #23 |
| M3 | WEAK<br>open | Independent scientific review is not performed and exports do not say so. | One declaration in every export naming review elements not performed. | S | §3.5 p.20<br>Appendix p.36<br>Plan #4 |

## FAIR items: weak (§3.6)

| Item | Status | Gap (short) | Strategy | Size | Report ref |
|---|---|---|---|---|---|
| FA-6, FA-11, FA-22, FA-25, FA-28 | WEAK<br>open | Placeholder JSON-LD namespace; two prefix forms; URNs do not resolve. | Register a stable base IRI, one ponder: prefix everywhere, publish vocabulary as SKOS/OWL. Owner decision on base. | S–M | §3.6 p.21<br>Appendix p.38<br>Plan #12 |
| FA-10, FA-18 | WEAK<br>open | JSON-LD and RO-Crate writers and identifiers.org mapping reachable from no route. | Wire writers to a route; add IRIs to report header, PROV and release records; wrap bundles in crates. | S–M | §3.6 p.21<br>Appendix<br>Plan #10 |
| FA-2, FA-20 | WEAK<br>open | No dataset-level metadata record; no published JSON Schema for releases. | DataCite-style block in manifest, JSON Schema for release files, state path to OECD reporting standard. | M | §3.6 p.21<br>Appendix p.38<br>Plan #25 |
| FA-9, FA-30 | WEAK<br>open | Tombstones travel in no export; release builder skips attribution block. | Write tombstone file per deposit; call attribution_block and write a NOTICE file. | S | §3.6 p.21<br>Appendix p.38<br>Plan #9 |
| FA-32 | WEAK<br>open | Quantitative findings stored as strings without unit. | Separate value, unit (UCUM/UO), system (NCBITaxon) and dose/time axis fields. | M | §3.6 p.21<br>Appendix<br>Plan #24 |
| FA-33 | WEAK<br>open | OHT 201 mapping second-hand; ToxTemp referenced nowhere. | Obtain templates, write and test a field-mapping table in docs/. | M | §3.6 p.21<br>Appendix<br>Plan #25 |
| FAIR4RS | WEAK<br>open | Research software: no DOI, registry, licence or tagged releases. | Choose licence, add LICENSE, align metadata files, tag release, connect Zenodo. | S | §3.6 p.21<br>App. B.2<br>Plan #11 |

## Weight-of-evidence items: weak (§3.7)

| Item | Status | Gap (short) | Strategy | Size | Report ref |
|---|---|---|---|---|---|
| W5 | WEAK<br>open | Incidence concordance is only a sentence; no same- population check. | Add a resolvability question for incidence; structured pair later. | S–M | §3.7 p.22<br>Appendix p.41 |
| W12 | WEAK<br>open | No state meaning retrieved evidence argues against the relationship. | Add counter-only evidence_state; contradiction block; render named alternative causes. | S–M | §3.7 p.22<br>Appendix p.41<br>Plan #13, 22 |
| W22 | WEAK<br>open | Reporting and publication bias: denominator but no assessment. | State coverage fraction and unmeasured bias direction in every report. | S | §3.7 p.22<br>Appendix p.41<br>Plan #13 |
| W23 | WEAK<br>partly closed | No dual independent screening or extraction; second readings are log-only. | Show validated and disagreement shares per axis; make gates blocking once measured. | S–M | §3.7 p.22<br>Appendix p.41<br>Plan #27 |
| W24 | WEAK<br>open | Source independence between linked relationships not measured. | Compute PMCID Jaccard overlap and shared bank statements per linked pair. | M | §3.7 p.22<br>Appendix p.41<br>Plan #22 |
| W8 | WEAK<br>open | Roll-up invariant is a bare assert, removed under python -O. | Replace with a clamp that demotes and logs. | S | §3.7 p.22<br>Appendix p.41<br>Plan #8 |

## Missing: Handbook and FAIR (§4.1–4.2)

| Item | Status | Gap (short) | Strategy | Size | Report ref |
|---|---|---|---|---|---|
| C5 | MISSING<br>open | Evidence for biological domain of applicability never written. | Write the field from the domain synthesis; carry ingested value through. | S | §4.1 p.23<br>Appendix p.32<br>Plan #5 |
| E6 | MISSING<br>open | Other evidence is elicited, parsed and discarded. | Render as the optional subsection, labelled as Ponder's own taxonomy. | S | §4.1 p.23<br>Appendix p.33<br>Plan #5 |
| M2 | MISSING<br>open | No coaching field, compliance checklist or gate. The coach check is a step of the OECD programme, so a third-party tool cannot pass or fail it. | Checklist view from registries and readiness blockers, labelled Ponder's own self-check; print 'not applicable' for coaches on drafts off the work plan. | M | §4.1 p.23<br>Appendix p.36<br>Plan #21 |
| FA-14 | WEAK (was MISSING)<br>open | Contradictory licence statements for Ponder software and assessment content (NOASSERTION against reserved rights). | One licence constant and LICENSE file after owner and counsel decision. | S / L | §4.2 p.24<br>Appendix<br>Plan #11 |
| FA-24 | MISSING<br>open | No RDF or JSON-LD form of AOP or KER assessments. | Map assessment record to JSON-LD with AOP-O types, rating vocabulary, PROV and identifiers.org IRIs. | M | §4.2 p.24<br>Appendix<br>Plan #20 |
| FA-35 | MISSING<br>open | No DOI for any output or the software. | Connect Zenodo; deposit first release export after licence decision. | S | §4.2 p.24<br>Appendix<br>Plan #11 |
| FA-4 | MISSING<br>open | No public deposit or registry entry. | Deposit releases in Zenodo or an institutional repository. | M | §4.2 p.24<br>Appendix p.38<br>Plan #26 |
| FA-34 | MISSING<br>open | No queryable graph interface. | Static JSON-LD deposit; endpoint optional, after FA-24. | L | §4.2 p.24<br>Appendix<br>Plan #31 |

## Missing: weight of evidence (§4.3–4.4)

| Item | Status | Gap (short) | Strategy | Size | Report ref |
|---|---|---|---|---|---|
| W13 | MISSING<br>open | Mediation not separated from parallel induction (beyond the Handbook). | Add independent_manipulation to the KER narrative and the AOP-level essentiality evidence, never to the rating of a relationship; first compute the joint distribution over stored records. | M | §4.3 p.24<br>Appendix p.41<br>Plan #17 |
| W11 | MISSING<br>open | Human relevance and species concordance never asked (beyond the Handbook; inside an AOP covered by H1 to H4). | One unrated prose topic on the IPCS questions with required uncertainties. | M | §4.3 p.24<br>Appendix p.41<br>Plan #18 |
| W16 | MISSING<br>open | No network structure across AOPs. | Report reuse per relationship; sign-conflict and feedback checks; analytics later. | S → L | §4.3 p.24<br>Appendix p.41<br>Plan #13, 28 |
| W21 | MISSING<br>open | No study-level risk-of-bias judgement; dead rubric string persists. | Publish risk_of_bias: not_assessed, delete constant and string; instrument is separate research. | S → L | §4.3 p.24<br>Appendix p.41<br>Plan #8, 30 |
| W28 | MISSING<br>open | No comparison of ratings with curated AOP gradings. | Run committed gold-standard plan with cluster-bootstrap agreement and second human reading. | M | §4.3 p.24<br>Appendix p.42<br>Plan #16 |
| FAIR profile / ORCID | MISSING<br>open | No FAIR Implementation Profile, maturity level or ORCID policy. | Publish a Ponder profile; decide ORCID versus release privacy. | S–M | §4.4 p.25<br>Plan #14 |

## Inaccurate statements and open owner questions (§7)

| Item | Status | Gap (short) | Strategy | Size | Report ref |
|---|---|---|---|---|---|
| Bradford Hill wording | WEAK<br>open | App says it rates three tailored Bradford Hill considerations; it rates two at relationship level and essentiality once per AOP. | Correct the strings in app.py and report.py. | S | §7.1 p.29<br>Plan #2 |
| Svingen ref. | WEAK<br>open | Svingen et al. 2021 reference has wrong title and DOI. | Fix entry (DOI 10.1093/toxsci/kfab113) and verify the rest of the list. | S | §7.1 p.29<br>Plan #2 |
| Custom-method switch | WEAK<br>open | Custom-method platform visibility does not read the sharing switch; start.sh turns sharing on, the code default is off and its docstring is stale. | Decide, then enforce at the read path, correct the docstring and test. | S | §7.4 p.30 |
| Rated-topics helper | WEAK<br>open | Rated-topics helper returns four keys, not three Handbook axes. | Separate the indicator from the three axes first. | S | §7.4 p.30 |
| Wiki 2.9 collections | WEAK<br>superseded | Wiki 2.9 collections: can a project be a collection? | Design question; keep wiki status apart from Ponder status. | n/a | §7.4 p.30 |

## Added on 2026-12-21 (status update and review)

| Item | Status | Gap (short) | Strategy | Size | Report ref |
|---|---|---|---|---|---|
| H3 | WEAK on review<br>open | AOP applicability table is the union of the key events' terms, with no evidence call (rated handles well on 2026-12-17). | Render the narrowed domain from the domain-of-applicability topic, or label the table as the terms any key event declares. | S | §1.3<br>Appendix A |
| CI backend job | MISSING<br>open | The backend suite runs in no CI job. | Add a backend job (pytest, ruff) to the workflow. | S | Status update 2026-12-21 |
| XSD version | WEAK<br>open | The repository schema carries no version annotation. | Annotate the schema with its release and date. | S | §7.3 |
| set_instance_namespace | WEAK<br>open | No caller, so two instances mint the same GUID. | Call it at start-up from an instance setting. | S | §7.2 |
| compose.yaml | WEAK<br>open | Cites a deploy script, image and digest check that do not exist. | Align the file with what exists, or add them. | S | §7.3 |
| features.ts | WEAK<br>open | Shell rows at 58-59 and 72-85 are stale; the row at 82-85 names the retired /aop/{id}/aopwiki.zip. | Update the rows to what is built. | S | §7.3 |
| G-1 | NEW<br>open | AOP record stores no contributors, coaches or development strategy; the point of contact is stored and printed twice, differently. | One home for the contact, licence kept out of the OECD table; decide names in exports now (stage 2); fields later (stage 7). | M | Status update 2026-12-21 |
| G-2 | NEW<br>open | Evidence for chemical initiation has no data source; empty on every MIE page. | Add a source for molecular initiating events only, as a deliberate exception to K2. | M | Status update 2026-12-21 |
| G-3 | NEW<br>open | Stressor order and prototypical qualification are not stored (restates K1). | Store the declared order for round-trip fidelity; qualification with K1. | S | Status update 2026-12-21 |
| G-4 | NEW<br>open | AOP export says Ponder does not draw the pathway; the workspace does. | Say that the export carries no figure. | S | Status update 2026-12-21 |
| G-5 | NEW<br>open | KER and AOP exports lost the PROV-O graph, origins table and manifest with the submission proposal. | Restore the provenance sidecars in the workspace ZIP. | S | Status update 2026-12-21 |
| G-6 | NEW<br>open | The AOP XML builder reaches no route. | Route it or remove it. | S | Status update 2026-12-21 |
| G-7 | NEW<br>open | Reviewer references reach the rating prompts without span verification, while the methodology note says every claim is grounded verbatim. | Name the exception in the note, or pass the references through the statement gate. | S | Status update 2026-12-21 |
| G-8 | NEW<br>open | The uncertainty proposal is not acted on; structural sections still carry forced uncertainty text. | After the owner decides, drop the mandatory field on structural sections. | M | Status update 2026-12-21 |
