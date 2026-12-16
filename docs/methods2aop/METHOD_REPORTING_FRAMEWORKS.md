# Method-reporting frameworks the catalogue should speak to (NM-09)

*Written 2026-12-11, data-steward lane. P3 in the plan; this is the reference
pass, not the mapping. The OHT 201 mapping itself is v2.*

*Amended 2026-12-14: the Methods2AOP section below was missing entirely, which
was the odd gap — it is the one framework Ponder actually seeds. Added from the
paper, which was FETCHED this time (JATS XML from F1000Research, 229,207 bytes,
sha256 `bb5e152b4cb05b94d04b2ca1cd29001d1b7bc5c767dc31482e9525a05f8c3beb`), so
the quotations below are quotations and not a summary of a summary. Note that
`docs/SOURCES.yaml:59-68` still records this paper as `verified: summary` with
the note "Owner's copy; the agents did not fetch it"; that entry is now out of
date and is not this file's to change. The CAMERA section at the end is also
amended: the paper names CAMERA outright, so it is no longer unidentified.*

## Methods2AOP itself

**What it is.** A collaboration, not a standard. Karmaus *et al.*, "Methods2AOP:
A Collaboration to Strengthen the Integration of Test Methods into the Adverse
Outcome Pathway Framework", F1000Research 2026;14:1375 (v2),
doi:10.12688/f1000research.172881.2, CC BY 4.0. Its supplementary workbook
(doi:10.5281/zenodo.18400991) is what `backend/catalogue/seed_methods2aop.py`
loads; `docs/data/methods2aop/README.md` carries the CC BY credit for it.

The problem it addresses, in the paper's own terms: test methods are not
documented in the AOP-Wiki in a systematic way. An AOP author fills in a free
text section, "How It Is Measured or Detected", which the Developers' Handbook
says "is not intended to provide detailed protocols but to capture the type of
output that can be employed to evaluate the KE". The paper's objection is that
this "does not reflect the important role of the test methods, and does not
allow compiling and sharing structured information".

**The three-level tiering** (paper §2.3, verbatim): "A simple structure of tiers
for method information was defined: (1) study type, (2) study type specific
methods information groups, (3) detailed fields per group." The tier-1 study
types are "in vitro, in silico, in vivo, human, ecological, and other/unclear"
— the last glossed as, for instance, ex vivo, where fields from both in vivo
and in vitro are likely needed. Each study type has its own groups of
information needs, so tier 2 is study-type-specific rather than global, and the
paper proposes a progressive-disclosure interface over it: pick a study type,
then see the fields relevant to that study type.

Ponder's `m2a_study_type` vocabulary carries all six of those plus `in chemico`,
which the paper's tier-1 list does not contain but the record's own worked
examples do (`EXAMPLE_in chemico_ADRA`). Three of the six — human, ecological
and other/unclear — were missing from the closed scheme until 2026-12-14, which
meant a curator could not record a human or an ecological study at all; see the
comment in `backend/vocab/terms.py`.

**The conceptual model is key-event-centric.** From §3: the conceptual schema
"would be part of the Key Event as supporting evidence and is broken in to key
elements wherein the 'observation' has parts (is associated with information
about) 'study design' and the 'effect' being evaluated. The 'effect' would be
directly about (and linked back to) the existing Key Event Component currently
defined in the AOP-KB." Further attributes hang off those: "stressor" (the test
article), "test system", "assay endpoint", and attributes providing
"documentation" and the output "measurement".

Two consequences worth keeping straight:

* **"Method" is not "assay".** The paper is explicit: in this ontological
  representation the term "method" "encompasses a broader set of information,
  including the study design and technical assay itself as well as the
  additional context". Ponder's `catalogue_method` is the broad sense; the
  workbook's `Assay *` field groups are the narrow one.
* **The effect is about a Key Event *Component*, not about the Key Event.**
  That is the same decomposition `ke_component` stores (NO-03) and the same one
  the OHT 201 section below describes, which is why these two frameworks meet in
  Ponder at all.

**It is explicitly not a new standard.** The v2 amendment note says the authors
clarified "its relationship to existing assay description standards and
governance structures, and its role as a complementary, interoperable approach
rather than a new or competing standard", and that structured method
information is meant to "support confidence in AOP evidence without prescribing
regulatory workflows". Governance is inherited, not invented: "any structured
method information inspired by Methods2AOP would be subject to the same
governance, review, and quality control process that already apply to AOP-Wiki
content".

A correction to how this complementarity gets paraphrased, including in the
note that asked for this section. The paper's complementarity claim names the OECD
Harmonised Templates: the proposed ontologies "support interoperability with
existing frameworks and complement established documentation standards (e.g.,
OECD Harmonized Templates)". GD 211 appears in a different and weaker place —
§6, Challenges and Future Needs — where "taking a cue from the standard fields
identified in OECD Test Guidelines (e.g., OECD GD211 - describing non-guideline
in vitro test methods) … and OECD Harmonized Templates … (e.g., OHT201) may
provide additional information and consistency on the way forward". So: GD 211
is future work the paper points at, not a framework Methods2AOP already
complements. Saying it is complementary to "the OHTs and GD 211" overstates the
second half.

### What Ponder holds of this, and what it does not

Ponder seeds the **workbook**, and the workbook is not the paper. Counted from
the committed TSVs, not from the paper's prose:

| In `docs/data/methods2aop/fields.tsv` | |
|---|---|
| Field rows | 58 |
| Distinct `(field_group, field_name, study_scope)` keys | 57 |
| The duplicate | `("Study Species", "HOST SPECIES - Kingdom", "in vitro & in vivo")`, published twice |
| `field_group` values | 13 as written — but two of them are `Study Species` and `Study species`, differing only in case, so 12 groups by any sane reading. Left as published; see the README on not hand-editing. |
| `study_scope` values | 4: `in vitro & in vivo` (37 rows), `in vivo` (13), `in vitro` (7), `in silico` (1) |

Mapped onto the paper's tiering: `study_scope` ≈ tier 1, `field_group` ≈ tier 2,
`field_name` ≈ tier 3. The first of those three is an approximation and not an
identity — `study_scope`'s four values are not the paper's six tier-1 study
types, they are the workbook's own statement of which scopes a field applies to,
and one of them (`in vitro & in vivo`) is a *pair* of study types rather than
one. Do not read `m2a_field.study_scope` as a study type; `catalogue_method
.study_type` is the study type, and it is validated against the `m2a_study_type`
vocabulary.

**What the paper has and Ponder does not.** Table 1, "Information fields
initially scoped and ranked by the Methods2Aop collaboration", gives 24 fields
ranked 1 to 24 by 14 members of the collaboration, each carrying a *Field scope*
(Scientific/Technical, Analysis/Interpretation, or Validation/Regulatory) and an
*Input type* (ConVocab — "entry would be defined by a term list, taxonomy, or
ontology" — or Free Text). **None of the rank, the field scope or the input type
is in the workbook**, and the workbook's 58 rows are not Table 1's 24 fields
under other names. Ponder therefore holds no ranking, no scope grouping and no
controlled-vocabulary flag for these fields, and inventing them from the paper's
prose is exactly the guessing this codebase refuses elsewhere. The
`m2a_field.tier` column is NOT Table 1's rank: it is Ponder's own reading of
which six fields are indispensable (`seed_methods2aop.REQUIRED_FIELD_NAMES`),
and `docs/DATA_DICTIONARY.md` says so.

Also not held: the figures. The tier-2 group breakdown for the in vitro study
type (Figure 4) and the relationship diagram (Figure 5) are images in the paper;
what Ponder has of them is whatever survives in the workbook's `field_group`
column and in `method_ke_link`.

## OHT 201, "Intermediate effects"

What it is, from the OECD's own description of the Harmonised Templates: the
OHTs are standard data formats for reporting information on chemicals, usable
as specifications for data entry screens in systems such as IUCLID, and
template No. 201 covers non-apical observations, that is intermediate effects
at molecular, subcellular, cell, tissue or organ level.

Why it matters to this catalogue: OHT 201 reports the same triangle 7F does,
stressor to method to effect, and an AOP key event corresponds to an OHT 201
intermediate effect. Its Effect Identification section carries *Process* and
*Object* fields drawn from restricted ontology picklists, which is the same
decomposition AOP-Wiki uses for a key event's biological events and the same
one Ponder stores in `ke_component` (NO-03).

What is known about the shape of the form, from published work that populated
it: of about 70 fields, a recent in-vitro screening effort mapped 58, and the
*Object* field was the harder of the two to align, with only a part of their
assay endpoints matching existing picklist terms.

**What this means for the catalogue.** The mapping from `catalogue_method` plus
`method_ke_link` onto OHT 201 is mostly available already:

| OHT 201 area | Ponder column |
|---|---|
| Effect identification: Process | `ke_component.process_curie` (NO-03) |
| Effect identification: Object | `ke_component.object_curie` (NO-03) |
| Method / assay description | `catalogue_method.title`, `.description`, `.detection_technology`, `.instrument` |
| Test system | `catalogue_test_system.*` |
| Stressor | `stressor_xref` (NO-06) |
| Guideline | `catalogue_method.test_guideline` |
| Endpoint | `catalogue_method.endpoint_curie` / `.endpoint_free_text` |

**What is missing before a mapping can be written.** The picklists. OHT 201's
*Process* and *Object* fields take OECD picklist terms, not arbitrary ontology
CURIEs, and Ponder has no copy of those picklists. Until a pinned copy exists,
a mapping would be a guess about which of Ponder's terms are admissible, and
NO-09's rule — an id that cannot be resolved is refused — applies to this
exactly as it applies to a model's answer.

**Not fetched here.** The OHT 201 template files (.doc, .xsd) and the picklists
live on the OECD site, which is not reachable from the sandbox this lane ran
in. Everything above comes from published descriptions, not from the template
itself, and is marked unverified in `docs/SOURCES.yaml` terms: *summary*, not
*full*.

## CAMERA

**Identified, 2026-12-14** — and it did not need the owner after all, only the
paper. §2.3 of Methods2AOP names it in full: "Resources containing annotated
methods using similar metadata fields that can support such data integration can
include CAMERA (Collection of Alternative Methods for Regulatory Application;
https://camera.niehs.nih.gov/) and CEBS (Chemical Effects in Biological Systems;
https://cebs.niehs.nih.gov/cebs/)." Both are NIEHS/NICEATM resources, and the
paper cites them as existing collections of *annotated methods* whose metadata
fields are similar to the ones it proposes — not as reporting standards the
catalogue must conform to.

What this earlier section said was that no CAMERA could be identified in the AOP
or method-reporting context, and that was wrong in a specific way worth
recording: the acronym was expanded on the first page of the very paper this
whole lane is built on. The lane did not have the paper (it worked from a
summary); this pass fetched it.

**Still not a mapping.** Knowing what CAMERA is does not tell us which fields it
exposes. No pinned copy of a CAMERA field list or export schema has been
fetched, so a `catalogue_method` → CAMERA mapping would be the same guess the
OHT 201 section refuses to make without the picklists. Decision **OD7F-04** can
close on the identification question and should stay open on the mapping one.
