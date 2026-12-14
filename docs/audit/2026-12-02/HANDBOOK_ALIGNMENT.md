# Alignment of Ponder with the OECD AOP Developers' Handbook
> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.

**A standalone fidelity audit at the Key Event Relationship and Key Event level**

| | |
|---|---|
| Lane | Handbook alignment (lane tag `HB`) |
| Subject | *Ponder*, agentic assessment of KER causality and weight of evidence |
| Repository state | `/home/ladeira/Ponder`, working tree of 2026-12-02, far ahead of git `HEAD ba415d1` |
| Roadmap under audit | `ROADMAP_2026-12-01.md`, 2234 lines, topic 8 at lines 742-846, items H-01 to H-24 |
| Reference editions used | AOP Developers' Handbook **2.8** (released 12 March 2026, `aopwiki.org/handbooks/6`) and **2.6** (`aopwiki.org/handbooks/4/download`, 48 pp., line-numbered PDF) |
| Date of verification | 2026-12-02 |

---

## 1. Scope and method

### 1.1 What this report covers

Fidelity of Ponder to the OECD AOP Developers' Handbook (the Users' Handbook Supplement to the
Guidance Document for Developing and Assessing AOPs, ENV/JM/MONO(2013)6 2nd ed.) at two levels:

- **KER level.** Handbook §3C to §3J: the AOPs-referencing section, the biological domain of
  applicability (§3D and its four subsections), the KER description, the evidence collection
  strategy, the three evidence considerations of §3G, known modulating factors, quantitative
  understanding and its four subsections, and the Annex 1 and Annex 2 rubrics these sections are
  graded against.
- **KE level.** Handbook §2I, the Key Event biological domain of applicability, which Ponder retains
  as a parked constant against future KE pages.

It also covers the §4 surfaces that depend on KER-level content: §4B essentiality and the §4C
evidence assessment, because the KER axis ratings are read there and because the rank ordering that
drives Ponder's roll-up is stated in §4C.

Out of scope and left to the other lanes: causal-inference formalism, retrieval recall, grounding
mechanics, provider architecture, deployment, legal position.

### 1.2 Method

1. Read ROADMAP_2026-12-01.md topic 8 in full plus every H-prefixed item wherever it sits
   (topics 8, 11 and 15, and Appendix G), 24 items in total.
2. Extracted every Handbook-derived constant, descriptor, rubric, label, section string, Annex
   reference, footnote number and table number from the backend and the frontend, 483 citing lines
   across 48 files, each recorded with its `path:line`.
3. Obtained the Handbook itself. **This is the first pass in this project to verify the constants
   against the source, not against the roadmap's description of the source.** Two editions
   were retrieved and both were used, because they do not agree: the 2.8 web rendering that
   `prompts.py` names as its source, and the 2.6 PDF, which is the most recent edition carrying the
   lettered section numbering that Ponder's `handbook_section` strings use.
4. Ran a programmatic verbatim comparison: every descriptor constant was Unicode-normalised
   (NFKC, dash and quote folding, whitespace collapse, case folding) and tested as a substring of
   each edition's full text; where it failed, a binary search located the exact character at which
   the constant and the source part company. Nineteen descriptor cells and three question blocks in
   `prompts.py`, and thirteen constants in `essentiality.py`, were checked this way.
5. Ran the backend unit suite.

### 1.3 What was run, and what was only read

**Run.**

| Command | Result |
|---|---|
| `py_compile` over the ten largest Handbook-bearing modules | 9 of 10 compile; `backend/assessment/prompts.py` fails on Python 3.11 (see HB-15) |
| `pytest tests/unit` under Python 3.12.16, with a stub for `sentence_transformers` | **865 passed, 2 failed, 53 errors**, 324 s |
| `pytest` over the ten Handbook-relevant test modules (`test_topics`, `test_rating_prompts`, `test_xml_builder`, `test_aopwiki_page`, `test_qu_subsections`, `test_domain_scope`, `test_concordance`, `test_quantitative_object`, `test_syntheses`, `test_counter_obligation`) | **103 passed**, 3.8 s |
| Verbatim diff of 19 `prompts.py` descriptor cells and 13 `essentiality.py` constants against Handbook 2.8 and 2.6 | 11 exact against at least one edition, 8 divergent; detail in §4.1 |
| `git status --porcelain`, `git log -1` | confirms `D backend/assessment/becker_rubric.py` uncommitted; HEAD `ba415d1` |
| `ls tests/fixtures/aop/` | empty directory, not gitignored; cause of all 53 suite errors |
| HTTP fetch of `aopwiki.org/handbooks/6` and `/handbooks/4/download` | 200, 211 622 bytes HTML and 1 106 322 bytes PDF |

The previous screening on 2026-10-30 could not execute anything, because the project virtualenv's
interpreter symlinks outside the granted paths. The route taken here was a separate Python 3.12
environment plus `PYTHONPATH` to a one-file stub for `sentence_transformers`, which is imported at
module scope by `backend/retrieval/passage_store.py:15` and pulled in transitively by
`backend/assessment/__init__.py:1`. The stub raises on use, so no test that actually needs an
embedding model can pass silently.

**Read, not run.** The frontend was not built, typechecked or tested; the React claims in §4.5 are
read from source. No pipeline was executed, no provider was called, no retrieval was issued. The
413 MB DuckDB store was not opened. `ENV/JM/MONO(2016)12` was not retrieved, so the two constants
that cite its page numbers are marked unverified.

### 1.4 The two Handbook editions, and why the distinction governs this report

This is the finding that reorganises every other one, so it belongs before the inventory.

**Handbook 2.8 carries no section letters.** Its table of contents lists section 3 as a sequence of
named headings: KER Identifier and Title, AOPs Referencing Relationship, KER Biological Domain of
Applicability (with KER Taxonomic Applicability, KER Life Stage Applicability, KER Sex Applicability,
Evidence Supporting the Biological Domain of Applicability), KER Description, Evidence Collection
Strategy, Evidence Supporting this KER (with Biological Plausibility, Empirical Evidence, Dose
Concordance, Temporal Concordance, Incidence Concordance, Other Evidence (optional), Uncertainties
and Inconsistencies), KER Known Modulating Factors, Quantitative Understanding (with Response-response
relationship, Time-scale, Known Feedforward/Feedback loops influencing this KER, Classification of
quantitative understanding), References. There is no "3D", no "3G-ii", no "§" anywhere in it.

**Handbook 2.6 carries the letters**, and they resolve exactly as Ponder's strings assume:

| Letter | Heading, Handbook 2.6 TOC | Page |
|---|---|---|
| 2I | Biological Domain of Applicability (Key Event) | 22 |
| 3C | AOPs Referencing Relationship | 26 |
| 3D | Biological Domain of Applicability (KER) | 26 |
| 3E | KER Description | 28 |
| 3F | Evidence Collection Strategy | 29 |
| 3G | Evidence Supporting this KER | 29 |
| 3H | Known Modulating Factors | 32 |
| 3I | Quantitative Understanding | 33 |
| 3J | References | 36 |
| 4A | Define the Biological Domain of Applicability of the AOP | 37 |
| 4B | Assess the Essentiality of All KEs | 37 |
| 4C | Evidence Assessment | 39 |
| 4D | Known Modulating Factors | 41 |
| 4E | Review the Quantitative Understanding for Each KER | 41 |
| 4F | Considerations for Potential Applications of the AOP (optional) | 42 |
| Annex 1 | Guidance for Assessing Relative Level of Confidence in the Overall AOP | 45 |
| Annex 2 | General guidance for characterizing the level of quantitative understanding of a KER | 48 |

Consequence: **every `handbook_section` string Ponder publishes is a citation into an edition that is
not the edition `prompts.py` names as the source of its text.** The section letters are correct and
checkable against 2.6; the descriptor text is claimed against 2.8; and no single edition supports
both claims. Ponder is not wrong to use the letters, which remain the only compact way to cite the
document and are still used by OECD monograph versions, but it must say which edition it is lettering
from. Nothing in the codebase does. The AOP-Wiki XSD even provides the field for this and Ponder
writes a constant into it with no version in it (HB-05).

This also reframes H-07. The item asks for a committed fixture so that the verbatim claim becomes
machine-checkable. The fixture is necessary, and this report supplies the comparison it would have
performed; but a single-edition fixture would still be the wrong shape, because the constants in the
tree today are drawn from two editions at once (HB-02).

---

## 2. What Handbook alignment can and cannot mean for an automated system

The alignment table in §3 should be read against this framing, because several verdicts would be
unfair without it.

The Handbook is a document written for a human developer working inside the AOP-Wiki, and most of
its instructions are addressed to a person with access to an institution, a laboratory record and a
coach. Three classes of obligation follow, and only the first is fully mechanisable.

**Class A, structural obligations.** A section exists, in the right position, with the right name,
carrying the right kind of content, and the rubric quoted against it is the Handbook's own. These are
fully checkable by machine, and they are where an automated system should be held to a strict
standard: there is no excuse for a section label that names the wrong subsection, a descriptor that
is not the Handbook's text while declared verbatim, or an element the schema defines and the exporter
never writes. Most of this report's findings are Class A, and most are cheap to fix.

**Class B, evidential obligations.** The Handbook asks for a judgement over an evidence base that the
developer is expected to have assembled by whatever means are appropriate, including unpublished
data, expert knowledge, novel experimentation and canonical knowledge. §3F says as much explicitly:
alternatives to literature search include "novel experimentation, application of biologically-based
models, identification of sources of canonical knowledge". An automated system restricted to the
Europe PMC Open Access subset cannot satisfy these in the sense the Handbook means. It can satisfy
them in a weaker, declared sense: produce the judgement over the base it does have, and state the
base's boundary wherever the judgement is shown. Alignment here means **declared partial coverage**,
never silent substitution. Ponder's Methodology Note does this well for retrieval scope
(`backend/synthesis/report.py:576-580`); it does not do it for the §3F elements it omits (H-13).

**Class C, process obligations.** Screening by a stated number of reviewers, study-quality appraisal
with named tools, coach review, EAGMST or ESCA compliance checking, peer review and the three-tier
endorsement path. No software can satisfy these, and a system that presents its output in the
Handbook's own section furniture risks implying that it has. The only available form of alignment is
explicit non-satisfaction: name the element, say it was not performed, and say by whom it would have
to be. This is exactly what H-13 asks for and it is the single highest-value honesty fix in the lane.

Two corollaries govern how the verdicts below are assigned.

- **"Aligned" never means "as good as a developer".** It means the structural obligation is met and
  the rubric quoted is the Handbook's, nothing more.
- **A Handbook section heading is a claim.** Rendering an assessment under the heading "Empirical
  Evidence" with the Handbook's own Annex 1 descriptors asserts that what the reader is looking at is
  the §3G-ii consideration. Where it is not, or where part of the §3G-ii obligation was not
  attempted, the heading is doing work the content does not support. This is why several findings
  below concern labels and headings and not algorithms. For a system whose entire purpose is to be
  read by an AOP developer deciding whether to trust a confidence call, the label is not cosmetic.

A third point, specific to endorsement. Nothing in Ponder's alignment with the Handbook bears on
whether an AOP is suitable for regulatory use. Handbook conformance is an authoring standard;
regulatory standing comes from the OECD development programme (project proposal, work-plan
inclusion, coaching and compliance check, independent scientific review, three-tier endorsement by
ESCA or EAGMST, WNT and WPHA, declassification by the Joint Meeting). Ponder's `oecd_status` field
collapses three different AOP-Wiki values into one and labels the result "OECD Status" (H-18), which
is the one place in the codebase where this distinction is actively blurred.

---

## 3. Inventory: the Handbook surface Ponder implements

### 3.1 Where the Handbook lives in the tree

| Artefact | Location | What it carries |
|---|---|---|
| KER topic registry | `backend/assessment/topics.py:56-228` | 16 topics, each with a `handbook_section` string, a `label`, a `kind` and a `rated` flag |
| AOP topic registry | `backend/assessment/aop_topics.py:70-199` | 9 topics, §4 and §4A-4F, with `non_handbook` flags and `xsd_target` |
| KER page order | `backend/assessment/ker_page_order.py:9-44` | the render order and the display labels |
| Descriptor constants, KER | `backend/assessment/prompts.py:37-215` | BP, empirical, quantitative and both applicability rubrics, plus the §3D conservation questions |
| Uncertainty classes | `backend/assessment/prompts.py:884-915` | the four classes and the regulatory-impact filter |
| Descriptor constants, §4B | `backend/assessment/essentiality.py:40-155` | §4B bullets, Annex 1 item 2 cells, footnote 5, attribution and provenance |
| Roll-up and guardrails | `backend/assessment/verdict_engine.py:507-551` | `priority_rollup`, declared non-Handbook |
| Roll-up explanation surface | `backend/api/app.py:1159-1240` | `/woe/rollup-modes`, two modes, `default_mode: "handbook"` |
| Annex 2 reachability guard | `backend/assessment/quantitative_object.py:182-190` | which Annex 2 cells a quotable corpus can reach |
| Handbook counting unit | `backend/assessment/domain_scope.py:2-30, 233-290` | `handbook_empirical_counts`, studies showing dependent change in both events |
| Markdown renderer | `backend/synthesis/report.py:396-431, 565-610` | the axis table, the roll-up rationale, the Methodology Note |
| AOP-Wiki-format page | `backend/synthesis/aopwiki_page.py:41-59, 273-286, 414-422` | the KER page TOC and the empirical block |
| AOP page | `backend/synthesis/aop_page.py:191, 252-300, 534-560` | the §4 block, the §4B table, `<handbook-version>` |
| XML export | `backend/synthesis/xml_builder.py:4-7, 56-94, 151-202` | the XSD mapping and the applicability builder |
| Docs page | `backend/api/app.py:1400-1700, 2542-2547` | the user-facing rubric documentation |
| Roll-up explainer, UI | `frontend/src/components/WoeExplainer.tsx:7-200` | the two-mode card |
| About panel | `frontend/src/components/AboutPanel.tsx:97-115` | the public claim about how many topics are rated |
| Study records, UI | `frontend/src/components/StudyRecordTable.tsx:4-24` | the per-study evidence table in the Console |

### 3.2 The 16 KER topics and their declared sections, as the registry stands

Read from `backend/assessment/topics.py`. The "Handbook truth" column is this audit's verification
against the 2.6 lettering and the 2.8 headings.

| # | Key | `label` | `handbook_section` as shipped | Handbook truth | Line |
|---|---|---|---|---|---|
| 1 | `aops_referencing` | AOPs Referencing Relationship | `3C` | §3C, correct | 59 |
| 2 | `taxonomic_applicability` | Taxonomic Applicability | `3D` | §3D-**i** | 68 |
| 3 | `sex_applicability` | Sex Applicability | `3D` | §3D-**iii** | 77 |
| 4 | `life_stage_applicability` | Life Stage Applicability | `3D` | §3D-**ii** | 86 |
| 5 | `ker_description` | KER Description | `3E` | §3E, correct | 95 |
| 6 | `evidence_strategy` | Evidence Collection Strategy | `3F` | §3F, correct | 104 |
| 7 | `biological_plausibility` | Biological Plausibility | `3G-i / Annex 1 #1` | correct | 113 |
| 8 | `empirical_support` | Empirical Evidence | `3G-ii / Annex 1 #3` | correct | 122 |
| 9 | `uncertainties_inconsistencies` | Uncertainties and Inconsistencies | `3G-ii / Annex 1 #3` | §3G-**iii**; Annex 1 has **three** numbered considerations and none is uncertainties | 131 |
| 10 | `modulating_factors` | Known Modulating Factors | `3I` | §3**H** (it informs §3I-iv) | 147 |
| 11 | `quantitative_understanding` | Quantitative Understanding | `3I / Annex 2` | §3I-**iv** + Annex 2 | 156 |
| 12 | `response_response_relationship` | Response-response Relationship | `3I / Annex 2` | §3I-**i**; Annex 2 does not describe it | 184 |
| 13 | `time_scale` | Time-scale | `3I / Annex 2` | §3I-**ii**; Annex 2 does not describe it | 193 |
| 14 | `feedback_loops` | Known Feedforward/Feedback Loops | `3I / Annex 2` | §3I-**iii**; Annex 2 does not describe it | 202 |
| 15 | `domain_of_applicability` | Domain of Applicability | `3D / 4A` | §3D-**iv** at KER level, §4A at AOP level; the two are different obligations in one topic | 211 |
| 16 | `overall_ker_woe` | **Overall KER WoE** | **`Annex 1`** | **no Handbook counterpart**; the XSD field `key-event-relationship/weight-of-evidence/value` is its only basis | 220-223 |

Nine of sixteen `handbook_section` strings are either wrong or under-specified. Five of those nine
(rows 2, 3, 4, 9, 16) are already named by H-01, H-02 and H-06; four (rows 10, 12, 13, 14) are not in
the roadmap at all and are raised here as HB-06 and HB-08. Row 15 is a composite nobody has flagged.

### 3.3 The AOP registry, by contrast

`backend/assessment/aop_topics.py` is the part of the system that gets this right, and it is worth
saying so plainly because it shows the fix is already understood in-house. It carries a
`non_handbook: bool` field (`:52`), emits it in `aop_registry_payload()` (`:196`), sets
`handbook_section=""` on the two structural topics instead of filing them under a section they do not
belong to, keeps `aop_weight_of_evidence` **unrated** by design with the reasoning recorded in the
docstring (`:16-22`), and returns exactly one rated topic from `rated_aop_topic_keys()`. Every
element H-06 and H-22 ask for at KER level already exists at AOP level. The KER registry has not been
brought into line with it.

---

## 4. Per-section alignment table

Verdicts: **aligned** (structural obligation met and rubric is the Handbook's own) · **partial**
(met in part, with a stated gap) · **divergent** (implemented, but not as the Handbook defines it) ·
**absent** (not implemented) · **unverified** (could not be checked against a source this pass).
Page references are to Handbook 2.6 unless stated; 2.8 has no page numbering.

### 4.1 Section 2, Key Event descriptions

| Handbook element | What the Handbook requires | What Ponder implements | `path:line` | Verdict | Item |
|---|---|---|---|---|---|
| §2I Biological Domain of Applicability (KE), descriptors p.23 | Three evidence calls on a KE's structured applicability terms, framed on whether the **measurement** can be made in the group | `KE_APPLICABILITY_DESCRIPTORS`, retained and documented as KE-level, referenced by no KER builder | `prompts.py:180-202` | **aligned** (parked, verbatim-exact against both 2.8 and 2.6) | A-06 |
| §2H How it is Measured or Detected | Per-KE measurement methodology | nothing; no KE pages exist | absent by design, KE layer not built | **absent** | A-06 |
| Boundary: a KE measurement method must not justify a KER confidence call | §2 content stays §2 content | documented in the constant's comment (`prompts.py:181`); no enforced import boundary | `prompts.py:181` | **partial** | A-06 |

### 4.2 Section 3, KER descriptions

| Handbook element | What the Handbook requires | What Ponder implements | `path:line` | Verdict | Item |
|---|---|---|---|---|---|
| §3C AOPs Referencing Relationship | List the AOPs that use the KER | structural topic, fetched from AOP-Wiki | `topics.py:56-64` | **aligned** | n/a |
| §3D intro, the most-restrictive rule | "the biological domain of applicability of a KER can never be broader than the more restrictive of the two KEs it links" | `most_restrictive` is carried and used in the DOA synthesis | `topics.py:205-215`; `xsd_types.py` applicability record | **aligned** | n/a |
| §3D, the three guiding considerations p.27 | Structure, Function, Regulation, as three questions | `APPLICABILITY_CONSERVATION_QUESTIONS`, verbatim-exact against 2.6 | `prompts.py:206-215` | **aligned** | n/a |
| §3D evidence descriptors p.28 (Low/Moderate/High) | the KER-level calls, High requiring "evidence of temporal, dose-response, and/or incidence concordance between the two KEs for the group in question" | `APPLICABILITY_DESCRIPTORS`, now the KER cells; High ties to concordance; the anti-concordance instruction is deleted (`grep "NOT about causal"` returns nothing) | `prompts.py:157-178`, `:648-660` | **aligned on text** (exact against 2.8; the 2.6 PDF carries the typo "biologcially" that 2.8 fixed) | H-01 |
| §3D-i Taxonomic Applicability | Taxon terms for the KER | topic present; section published as the undifferentiated `3D` | `topics.py:65-72` | **partial** | H-01 |
| §3D-ii Life Stage Applicability | Life-stage terms, a **closed** XSD enumeration | topic runs and renders; `<life-stage>` never exported; no `XSD_LIFE_STAGE_VALUES`, no `canonical_life_stage()` | `topics.py:83-90`; `xml_builder.py:151-202`; `xsd_types.py:72-108` | **divergent** (assessed, never exportable) | H-10, H-20 |
| §3D-iii Sex Applicability | Sex terms, closed enumeration | topic runs, exported with canonicalisation and a logged skip for unmappable terms | `xml_builder.py:151-186` | **aligned** | n/a |
| §3D-iv Evidence Supporting the Biological Domain of Applicability | A free-text rationale for the structured terms, distinguishing the empirical from the biologically plausible domain, naming evidence types | the XSD element is **never written**; an author's ingested §3D-iv text is read in and dropped, so a round trip deletes it | ingested `aopwiki.py:405,461`; dropped `xml_builder.py:88-94` | **absent, with data loss** | H-11, H-20 |
| §3D sub-section order (i taxonomic, ii life stage, iii sex) | the page order | Ponder renders taxonomic, **sex**, **life stage** | `ker_page_order.py:11-13`; `topics.py:65-90` | **divergent** | **HB-07** |
| §3E KER Description | A summation adding specificity over the KE descriptions, modular, avoiding reference to other KEs | PROSE topic; the KER-as-module scoping is declared in the strategy narrative | `topics.py:91-99`; `topic_engine.py:956-1042` | **aligned** | n/a |
| §3F Evidence Collection Strategy, element i (sources, dates, databases, search terms) | required | emitted: databases, resolved query, date window, OA filter, per-topic queries, MeSH flag, PRISMA counts | `topic_engine.py:956-1042` | **aligned** | n/a |
| §3F element ii (screening criteria and methodology, inclusion/exclusion, number of reviewers, constraints) | required | not stated as criteria; the page reads as if screening had been performed | `topic_engine.py:956-1042` | **absent** | H-13 |
| §3F element iii (study-quality assessment considerations, links to tools) | required | not performed and not declared; `grep "study-quality appraisal"` returns nothing | n/a | **absent** | H-13 |
| §3F element iii *bis* (data extraction strategy, software, data management) | required (the Handbook mis-numbers this as a second "iii") | the grounded-statement extraction, span validation and `StudyEvidenceRecord` schema exist but are not described as the §3F data-extraction strategy | `study_extractor.py`; `span_canonical.py` | **absent in the narrative** | H-13 |
| §3F element iv (links to repositories/databases of references) | required | the Europe PMC source is named, no repository link set | `topic_engine.py:956-1042` | **partial** | **HB-17** |
| §3G intro: BP, empirical support, quantitative understanding evaluated, "in addition, uncertainties and inconsistencies are considered" | four items, three of them graded | exactly this: three rated axes plus one unrated synthesis | `topics.py:110-137,153-181` | **aligned** | n/a |
| §3G-i Biological Plausibility, text | structural or functional rationale, canonical knowledge admissible, review and textbook citation reasonable | prompt states reviews and textbooks are appropriate and "must not be discounted for being secondary", locked by a test | `prompts.py:372-377`; `tests/unit/test_rating_prompts.py:27` | **aligned** | n/a |
| §3G-i, retrieval | the corpus must be able to contain secondary sources | when the user selects research-only publication types, the `NOT (PUB_TYPE:"Review" …)` clause is applied to **every** axis query including BP | `epmc.py:345-352` | **divergent** | H-14 |
| Annex 1 item 1, BP descriptors p.45 | the three table cells | `BIOLOGICAL_PLAUSIBILITY_DESCRIPTORS`; Moderate exact; High and Low exact under two declared normalisations ("-Established" hyphenation, the "(See 3.)" cross-reference) plus one **undeclared** added terminal full stop | `prompts.py:47-60` | **aligned**, with an undeclared punctuation normalisation | H-07 |
| Annex 1 item 1 defining question | "Is there a mechanistic (i.e., structural or functional) relationship between KEup and KEdown consistent with established biological knowledge?" | exact, but the string with "KEupstream"/"KEdownstream" expanded comes from **§4C-i**, not Annex 1; it is attributed to "§3G-i, Annex 1 #1" | `prompts.py:39-42`, `topics.py:113` | **partial** (right text, wrong source named) | H-07 |
| §3G-ii Empirical Evidence, text | cite evidence that stressors perturbing KEup also perturb KEdown, with toxicological and biological context | per-species concordance reasoning over `StudyEvidenceRecord`s, plus the §3I findings in a second wave | `prompts.py:468-560`; `verdict_engine.py:228-252` | **aligned** | H-05 done |
| §3G-ii Table 3, the empirical evidence table p.30 | columns: Species/life-stage/sex tested · Stressor(s) · Upstream Effect (Y/N) · Downstream Effect (Y/N) · Effect on Upstream Event (descriptive) · Effect on Downstream Event (descriptive) · Citation; entries preferably benchmark doses | the records exist with every field and a verified span each, reach the **Console** via `StudyRecordTable.tsx`, and reach **no exported artefact**: not the Markdown report, not the AOP-Wiki-format page, not the XML | present `models/evaluation.py:141,933`; UI `StudyRecordTable.tsx:4-24`; absent `report.py:91-100`, `aopwiki_page.py:277-286`, `xml_builder.py:237-300` | **partial** | H-03 |
| §3G-ii a. Dose Concordance | a named subsection | a **column** of the by-group grid | `report.py:91-100`; `aopwiki_page.py:273-286` | **divergent** | H-04 |
| §3G-ii b. Temporal Concordance | a named subsection | a column | same | **divergent** | H-04 |
| §3G-ii c. Incidence Concordance | a named subsection | a column | same | **divergent** | H-04 |
| §3G-ii d. Other Evidence (optional) | evidence that a sufficient change in KEup leads to a change in KEdown but does not fall into the three concordance categories | elicited from the model with a dedicated instruction block, parsed, carried into `TopicResult.extra`, and **rendered nowhere**; `grep other_evidence backend/synthesis/` returns nothing | `prompts.py:540-549,573-574`; `verdict_engine.py:777` | **divergent** (elicited and discarded) | H-21, H-15 |
| Annex 1 item 3, empirical descriptors p.47 | the three table cells | `EMPIRICAL_SUPPORT_DESCRIPTORS`; **exact against 2.6, not against 2.8**, which inserts "prototypical" before "stressor(s)" in all three cells | `prompts.py:80-100` | **divergent from the declared source** | H-07, **HB-02** |
| Annex 1 item 3 defining questions | the Annex cell, or the §4C-ii prose version | `EMPIRICAL_SUPPORT_DEFINING_QUESTIONS` is a **hybrid paraphrase** of the Annex 1 cell and the §4C prose: it substitutes a semicolon for the Handbook's "and", writes "greater than" for ">", and drops "for hypothesised AOP" | `prompts.py:65-70` | **divergent while declared verbatim** | **HB-03** |
| Annex 1 item 3 footnote b | quantitative-understanding information "should be considered as part of the overall weight of evidence evaluation" of empirical concordance | QU subtopics run first and their findings are passed into the empirical prompt as `qu_context` quoting the footnote; QU is deliberately **not** a term in `priority_rollup` | `verdict_engine.py:228-252,936,1035`; `prompts.py:517-526` | **aligned** | H-05 ✅ |
| Annex 1 item 3 footnote 6 | tabular presentation of temporal and dose-response data in a template documenting the extent of support | the by-group grid; the Table-3 record table is not exported | `report.py:91-100` | **partial** | H-03 |
| Annex 1 footnote 3 (direct vs indirect evidence) | "'Direct evidence' implies specifically designed experiments to consider the relevant element" | `documentation_standing` and the `_character_cell` rendering, written by a call separate from the rating and carrying no grade | `report.py:412-423`; `EvaluationPanel.tsx:172` | **aligned** | n/a |
| Annex 1 footnote 4 | each relevant consideration addressed for each KER "and separate rationales provided" | `supporting_statement_ids`, `counter_statement_ids` and the per-topic rationale are stored and reach only the vendor-specific XML block and the API payload; neither report renders them | stored `xml_builder.py:273-276`, `app.py:2901`; absent in `report.py`, `aopwiki_page.py` | **absent in the reports** | H-16 |
| §3G-iii Uncertainties and Inconsistencies, content | contradictions, gaps in biological understanding, experimental details explaining apparent deviations, variables bounding concordance assessment, filtered to regulatory impact | `UNCERTAINTY_CLASSES`, a faithful four-class decomposition of §3G-iii including the Handbook's own assay-sensitivity example, plus `REGULATORY_IMPACT_FILTER` with an `excluded_as_low_impact` list so the filter is visible | `prompts.py:889-915` | **aligned on content** | n/a |
| §3G-iii, attribution | the section is §3G-iii | attributed to **§3G-ii** at six sites, and to "Handbook A.3.11", a numbering with no counterpart in either edition checked; the topic registry adds a false "Annex 1 #3" | `topics.py:131`; `prompts.py:884,904,907,922,950,952` | **divergent** | H-02, **HB-19** |
| §3H Known Modulating Factors | a section on factors altering the response-response function, recommended as Table 4 (Modulating Factors · MF details · Effects on the KER · References) | PROSE topic, filed under `3I`, rendered as narrative with no Table-4 structure | `topics.py:138-151` | **divergent** | **HB-06** |
| §3I-i Response-response relationship | form of the function, equations or models, range of certainty of prediction | PROSE topic with the form, equation and certainty range in the prompt | `topics.py:182-188`; `prompts.py:105-110` | **aligned on content**, section under-specified | **HB-08** |
| §3I-ii Time-scale | the lag between KEdown and KEup changes | PROSE topic | `topics.py:190-197` | **aligned on content**, section under-specified | **HB-08** |
| §3I-iii Known Feedforward/Feedback loops | positive or negative loops, time-course and homeostatic limits | PROSE topic; the label matches the 2.8 heading exactly | `topics.py:199-206` | **aligned on content**, section under-specified | **HB-08** |
| §3I-iv Classification of quantitative understanding | classify as low/moderate/high per Annex 2, taking account of empirical support **and** the extent to which modulating factors are understood | rated SYNTHESIS topic depending on the three §3I subsections **plus** `modulating_factors`, which is exactly what §3I-iv asks for | `topics.py:153-181` | **aligned**, and the `modulating_factors` dependency is a correct reading of §3I-iv | n/a |
| Annex 2, the characteristic lines p.48 | four lines for High and Moderate, **three** for Low | `QUANTITATIVE_UNDERSTANDING_DESCRIPTORS`: Moderate and Low exact against both editions; **High exact against 2.6 only**, because 2.8 spells "generalises" where 2.6 and the constant spell "generalizes" | `prompts.py:115-142` | **divergent from the declared source** | H-07, **HB-02** |
| Annex 2 reachability | none (Ponder's own addition) | a deterministic note on which Annex 2 cells a verbatim-quotable corpus can reach | `quantitative_object.py:182-190` | **aligned**, a defensible extension clearly marked as such | n/a |
| §3J References | OECD Style Guide format | citations with a guard; style guide conformance not asserted | `citations.py`, `citation_guard.py` | **not assessed at this depth** | n/a |

### 4.3 Section 4, overall assessment, where it touches the KER level

| Handbook element | What the Handbook requires | What Ponder implements | `path:line` | Verdict | Item |
|---|---|---|---|---|---|
| §4A Define the Biological Domain of Applicability of the AOP | the domain the whole pathway is supported in, narrower than any single KER's where the KERs disagree | `aop_domain_of_applicability`, SYNTHESIS, unrated, `xsd_target="applicability"`, with the narrowing stated in the topic notes | `aop_topics.py:100-112` | **aligned** | n/a |
| §4B Assess the Essentiality of All KEs, descriptors | three bullets, one call for the entire AOP | `ESSENTIALITY_DESCRIPTORS`: High and Low **exact against both editions**; Moderate exact up to the elided worked example; `ESSENTIALITY_SECTION_INTRO` exact against 2.8 | `essentiality.py:56-79` | **aligned** | A-01 ✅ |
| §4B, the elided Moderate example | the bracketed worked example | marked `[…]` because it did not render in the sources checked | `essentiality.py:71-73` | **resolvable now**: the 2.6 PDF carries it in full, see §5.3 | H-23 |
| Annex 1 item 2 cells and footnote 5 | the table cells and "only one rationale is required" | all four Annex 1 item-2 cells **exact against both editions**; footnote 5 exact under a declared cross-reference elision | `essentiality.py:82-114` | **aligned** | A-01 ✅ |
| §4B, no per-KE confidence | the call is made once for the AOP | `AopEssentiality` carries exactly one `ConfidenceLevel`; the per-KE table has no confidence column; the acceptance test walks `model_fields` recursively so a rename cannot defeat it | `models/aop.py`; `aop_page.py:534-560`; `tests/unit/test_aop_layer.py` | **aligned**, and the strongest test in the lane | A-01 ✅ |
| §4B Table 5 | Event · Direct Evidence · Indirect Evidence · No experimental evidence · Contradictory experimental evidence | a per-KE table of KE title, study type, what was manipulated and observed impact; `has_no_data` and `discordant` exist as XML attributes but not as named columns | `aop_page.py:389-390,541-550` | **divergent** | **HB-09** |
| §4B Uncertainties or Inconsistencies (a named subsection in 2.8) | identify inconsistencies and uncertainties in essentiality, focused on regulatory data gaps | `AopEssentiality.uncertainties` is a **required** string with a data-derived floor when the rater returns none | `essentiality.py`; `models/aop.py` | **aligned** | A-01 ✅ |
| §4C-i, biological plausibility is "the most influential consideration" (Meek et al. 2014; 2014a) | the rank ordering | `priority_rollup` is BP-anchored; a Low BP caps the indicator at Low; **the claim is attributed to Becker et al. 2015 with no Handbook or Meek citation in the report methods** | `verdict_engine.py:507-551`; `report.py:598-599`; `app.py:1690` | **divergent on attribution** | H-08 |
| §4C-ii, "while less influential than biological plausibility and essentiality (Meek et al. 2014; 2014a), empirical support contributes" | the full three-way rank order | the two-way BP-over-empirical order is implemented; the sentence itself is quoted nowhere | `verdict_engine.py:507-551` | **partial** | **HB-11** |
| §4C-ii, "the defining question is not whether or not there is a dose response relationship for a specific KE but … whether there is expected concordance … between KEs" | the concordance clarification, reinforced by Annex 1 footnote 7 | deleted from the codebase by H-01, correctly, since it had been applied to the applicability axis; **not restored on the empirical axis, where it belongs** | `grep "NOT about causal" backend/` returns nothing | **absent** | **HB-11** |
| §4C, the integration is a narrative at AOP level | §4's stated purpose is not to reproduce the component assessments | `aop_weight_of_evidence` is SYNTHESIS and **unrated** by design, with the reasoning recorded | `aop_topics.py:16-22,114-126` | **aligned** | A-03 ✅ |
| §4D Known Modulating Factors (AOP) | AOP-level modulating factors | `aop_known_modulating_factors`, PROSE, `xsd_target="known-modulating-factors"` | `aop_topics.py:128-136` | **aligned** | n/a |
| §4E Review the Quantitative Understanding | what can and cannot be predicted quantitatively along the pathway | `aop_quantitative_considerations`, SYNTHESIS, unrated, from the KERs' own QU results | `aop_topics.py:138-149` | **aligned** | n/a |
| §4F Considerations for Potential Applications (optional) | optional | `potential_applications`, PROSE, correctly noted as not an `overall-assessment` child | `aop_topics.py:151-163` | **aligned** | n/a |

### 4.4 Elements with no Handbook counterpart

| Element | What Ponder does | `path:line` | Verdict | Item |
|---|---|---|---|---|
| `overall_ker_woe` | a BP×empirical matrix indicator, registered with `label="Overall KER WoE"`, `handbook_section="Annex 1"`, `rated=True` | `topics.py:219-226` | **divergent**: the only place in the backend still claiming Handbook authority for it | H-06 |
| the same, in the Docs table | a row reading `overall_ker_woe · Overall KER WoE · Annex 1 · synthesis` | `app.py:1575` | **divergent** | H-06 |
| the same, in the renderers | correctly labelled "KER confidence summary indicator … a Ponder convenience … **not** a Handbook element"; absent from the AOP-Wiki-format page TOC | `report.py:404-408`; `xml_builder.py:59-61`; `aopwiki_page.py:41-59` | **aligned** | H-06 |
| the same, section heading | the block that carries the disclaimer sits under the heading "## OECD Handbook KER Weight of Evidence" | `report.py:402` | **divergent**: the heading reasserts what the body disclaims | **HB-14** |
| `rated_topic_keys()` | returns four keys, so the indicator is indistinguishable from a Handbook axis to every consumer; the locking test is named for three axes and asserts four | `topics.py:244-245`; `tests/unit/test_topics.py:19-26` | **divergent** | H-22 |
| the public claim | "Four of those topics carry a rating, using the OECD Developers' Handbook descriptors verbatim" and "The four rated axes, each with its descriptor" | `AboutPanel.tsx:100,115` | **divergent**: states Handbook authority for four ratings | H-22 |
| the two roll-up modes | `/woe/rollup-modes` declares `default_mode: "handbook"`, reads the matrix out of `verdict_engine._WOE_MATRIX` so the explanation cannot drift from the rule, and states the Handbook position accurately | `app.py:1159-1240` | **aligned, and the best Handbook-fidelity surface in the system** | n/a |
| the modes in effect | `useRollupMode` is client-side `useState`; no field on `EvaluationRecord`, no backend parameter, no run honours it; `priority_rollup` always runs and the XML always writes the indicator into `weight-of-evidence/value` | `WoeExplainer.tsx:22-25`; `EvaluationPanel.tsx:247,443`; `verdict_engine.py:834`; `xml_builder.py:62` | **divergent**: a declared default mode that no artefact reflects | **HB-04** |
| `<handbook-version>` | written as the constant string `"OECD AOP Developers' Handbook"`, with no version | `aop_page.py:191` | **divergent**: the one field that would resolve the 2.6/2.8 ambiguity carries no version | **HB-05** |
| `oecd_status` | falls back `oecd_status` → `oecd_project` → `status` into one key rendered as "OECD Status" | `aopwiki_native.py:295`; `report.py:110-113` | **divergent** | H-18 |
| `detail-level` | read from `adjacency` first, coerced into `KERDetailLevel`, silent `except ValueError` to `HYPOTHETICAL` | `aopwiki_native.py:114-118` | **divergent** | H-17 |

---

## 5. Findings in narrative detail

Severity is assigned on one axis only: what a reader of a Ponder output would wrongly conclude.
**Critical** means the output asserts something about its own Handbook standing that is false.
**High** means a Handbook obligation is unmet in a way the output conceals. **Medium** means a
label, reference or ordering is wrong but a careful reader would not be misled about the substance.
**Low** means internal inconsistency with no reader-facing consequence.

### 5.1 The verbatim claim does not hold, and it fails in two different ways (Critical)

`backend/assessment/prompts.py:4-6` declares: "Every Handbook guiding question and every L/M/H
descriptor below is quoted exactly from the OECD AOP Developers' Handbook v2.8 (Annex 1 p.45/p.47,
Annex 2 p.48, §3D p.23 and p.27-28)." The file then declares the permitted normalisations: bullet
markers, internal cross-references, and the "-Established" line-break hyphenation. This audit tested
the claim mechanically against both editions. Results, 19 descriptor cells and 3 question blocks:

| Constant | vs 2.8 | vs 2.6 | Reading |
|---|---|---|---|
| `BIOLOGICAL_PLAUSIBILITY_DESCRIPTORS[High]` | diverges at char 88 | diverges at char 88 | the declared "-Established" normalisation, plus an **undeclared added full stop** |
| `…[Moderate]` | **exact** | **exact** | n/a |
| `…[Low]` | diverges at char 68 | diverges at char 68 | the declared "(See 3.)" cross-reference elision |
| `EMPIRICAL_SUPPORT_DESCRIPTORS[High]` | diverges at char 104 | diverges at char 153 | **2.8 reads "a wide range of specific prototypical stressors"**; the constant omits "prototypical". The 2.6 miss is a PDF soft-hyphen artefact in "dose-response" plus an added full stop |
| `…[Moderate]` | diverges at char 140 | **exact** | **the constant is 2.6 text**; 2.8 inserts "prototypical" |
| `…[Low]` | diverges at char 170 | diverges at char 311 of 312 | **the constant is 2.6 text**; the only 2.6 miss is an added terminal full stop |
| `QUANTITATIVE_UNDERSTANDING_DESCRIPTORS[High]` | diverges at char 412 | **exact** | **2.8 reads "generalises", the constant and 2.6 read "generalizes"** |
| `…[Moderate]` | **exact** | **exact** | n/a |
| `…[Low]` | **exact** | **exact** | and correctly carries only the three lines Low has, against High's and Moderate's four |
| `APPLICABILITY_DESCRIPTORS[Low]` | **exact** | **exact** | n/a |
| `…[Moderate]` | **exact** | diverges at char 235 | **the constant is 2.8 text**; 2.6 carries the typo "biologcially" |
| `…[High]` | **exact** | **exact** | n/a |
| `KE_APPLICABILITY_DESCRIPTORS` ×3 | **exact** | **exact** | the parked §2I set is clean |
| `BIOLOGICAL_PLAUSIBILITY_DEFINING_QUESTION` | **exact** | **exact** | but exact against **§4C-i**, not Annex 1 as attributed |
| `EMPIRICAL_SUPPORT_DEFINING_QUESTIONS` | diverges at char 80 | diverges at char 80 | **a hybrid paraphrase**, see below |
| `APPLICABILITY_CONSERVATION_QUESTIONS` | list-markup artefact | **exact** | n/a |

Two distinct defects fall out of this, and they need separate fixes.

**HB-02, the edition patchwork.** `APPLICABILITY_DESCRIPTORS[Moderate]` matches 2.8 and not 2.6.
`QUANTITATIVE_UNDERSTANDING_DESCRIPTORS[High]` matches 2.6 and not 2.8. All three
`EMPIRICAL_SUPPORT_DESCRIPTORS` cells match 2.6 and not 2.8. **No single Handbook edition reproduces
Ponder's constant block verbatim**, so the file-level claim naming v2.8 is false however generously
the declared normalisations are read. The empirical case is substantive, not orthographic: 2.8
inserts "prototypical" before "stressor(s)" in all three cells, and "prototypical stressor" is a
defined AOP-Wiki term with its own page section (§1I). The 2.8 High cell therefore demands a wide
range of *prototypical* stressors, which is a narrower and more specific evidential bar than a wide
range of specific stressors. A model shown the 2.6 wording is being asked a materially different
question from the one the current Handbook asks. The quantitative case is orthographic
("generalizes" against "generalises") but it is the clearest possible proof that the block was not
checked against 2.8 as a whole.

**HB-03, a paraphrase declared verbatim.** `prompts.py:65-70` renders the empirical defining
questions as: "Does KEupstream occur at lower doses and earlier time points than KEdownstream; and at
the same dose of stressor, is the incidence of KEupstream greater than that for KEdownstream? Are
there inconsistencies in empirical support across taxa, species and stressors that don't align with
the expected pattern?" Neither edition contains this string. Annex 1's cell reads "Does KEup occur at
lower doses and earlier time points than KE down and at the same dose of prototypical stressor, is
the incidence of KEup > than that for KEdown?" and the §4C-ii prose reads "Does KEupstream occur at
lower doses and earlier time points than KEdownstream; is the incidence or frequency of KEupstream
greater than that for KEdownstream for the same dose of tested stressor?". Ponder's string is a blend
of the two with four further edits: a semicolon for the Handbook's "and", "greater than" for ">", the
insertion of "the", and the deletion of "for hypothesised AOP" from the second question. Each edit is
defensible in isolation; together, under a docstring claiming every guiding question is quoted
exactly, they are a false provenance claim on the single most load-bearing sentence in the empirical
axis. The fix is one line: quote §4C-ii exactly and attribute it to §4C-ii. A verbatim source exists
and is better prose than the paraphrase.

The BP defining question has the mirror-image problem with the opposite sign: the string is exactly
right, and it is attributed to the wrong place. It is §4C-i's expanded prose, not the Annex 1 cell,
which uses "KEup"/"KEdown". H-07's `_SOURCES` map would catch this; nothing else will.

### 5.2 The report tells every reader the rubric is Becker's, and it is the Handbook's (Critical)

H-19 identifies this defect and scopes it to the Docs page and the frontend. The scope is too narrow
by one surface, and it is the surface that matters most.

`backend/synthesis/report.py:584` states, inside the Methodology Note of **every Markdown and HTML
report Ponder produces**: "using the Becker et al. (2015) Table 1 descriptors verbatim as the rubric".
`backend/assessment/becker_rubric.py` is deleted from the tree (confirmed, `git status` shows
`D backend/assessment/becker_rubric.py`) and nothing imports it. The descriptors the run actually
used live in `prompts.py:37-215` and are attributed there to Handbook Annex 1 item 1 (p.45), Annex 1
item 3 (p.47), Annex 2 (p.48) and §3D. The exported document therefore attributes the OECD Handbook's
own table cells to a journal paper.

Two further misattributions sit in the same paragraph. `report.py:571-572` describes the system as
using "the OECD Adverse Outcome Pathway framework (Becker et al. 2015)", attributing the framework
itself, which is ENV/JM/MONO(2013)6, to a 2015 paper about it. And `report.py:598-599` attributes
"biological plausibility is the most influential consideration" to Becker et al. 2015 alone. This
audit verified the claim's real source: it is §4C-i, in both 2.6 and 2.8, worded "Biological
plausibility of each of the KERs in the AOP is the most influential consideration in assessing WoE or
degree of confidence in an overall hypothesised AOP for potential regulatory application (Meek et
al., 2014; 2014a)." Annex 1 footnote 1 adds the rank-ordering attribution: "Rank ordered Bradford
Hill considerations adapted from Meek et al. (2014b)." H-08's premise is confirmed, and the previous
pass's "UNVERIFIED this session" on the Meek-against-Becker authority question can be closed.

Severity is critical because of who reads this paragraph. A Handbook-literate reviewer opening a
Ponder report to check the fidelity claim is told, in the system's own methods section, that the
rubric is not the Handbook's. The claim is both false and self-defeating: Ponder has done the harder
thing, moved to the Handbook's own constants, and then published the opposite.

### 5.3 The §4B elided fragment, resolved (High value, no longer a finding)

H-23 records that the §4B Moderate bullet carries `[…]` where Handbook 2.7 appends a worked example
in square brackets that "did not render in full in the sources checked". The 2.6 PDF carries it in
full. The complete bullet reads:

> Moderate if there is indirect evidence that modification of one or more upstream KEs is associated
> with a corresponding (increase or decrease) in the magnitude or frequency of downstream KEs [e.g.,
> augmentation of proliferative response (KEupstream) leading to increase in tumour formation
> (KEdownstream or AO)];

With that inserted, `ESSENTIALITY_DESCRIPTORS[Moderate]` should become exact against both editions,
joining High and Low, which this audit confirms are already **exact against 2.8 and 2.6 with no
normalisation at all**. The same holds for all four Annex 1 item-2 cells. `essentiality.py` is the
one constant block in the system whose verbatim claim survives mechanical checking, and the
difference from `prompts.py` is instructive: it was checked against the source on 2026-12-01 and it
carries `ESSENTIALITY_RUBRIC_PROVENANCE` naming what was checked, when, and what could not be read.
That is the pattern H-07 should generalise, and the proof that it works.

### 5.4 Uncertainties and Inconsistencies: right content, wrong address, six times (High)

The content is good. `UNCERTAINTY_CLASSES` (`prompts.py:889-901`) decomposes §3G-iii into four
classes that match the source closely: empirical contradiction (the Handbook's own first case,
"empirical evidence showing changes in KEupstream that did not elicit alterations in KEdownstream"),
gaps in biological understanding of the structural or functional relationship, experimental details
explaining apparent deviations (reproducing the Handbook's own example of an upstream assay less
sensitive than the downstream one), and the variables that bound how well concordance can be
assessed (the doses tested and the time-points measured). `REGULATORY_IMPACT_FILTER` reproduces
§3G-iii's instruction to focus on gaps with a direct bearing on regulatory use, and adds an
`excluded_as_low_impact` list so a reader can see the filter was applied and not that the uncertainty
was overlooked. This is a careful, faithful implementation.

The address is wrong everywhere. The section is **§3G-iii**. Ponder cites §3G-ii at
`prompts.py:884, 904, 907, 922, 950, 952` and at `topics.py:131`, and adds two further errors:
`topics.py:131` claims "Annex 1 #3", and Annex 1 has exactly three numbered considerations, verified
in both editions as 1. Support for Biological Plausibility of KERs, 2. Support for Essentiality of
KEs, 3. Empirical Support for KERs, none of which is uncertainties; and `prompts.py:922` cites
"Handbook A.3.11", a numbering that appears in neither edition checked. The file set is internally
contradictory on top of this: `verdict_engine.py:275,520,763,864,1612,1660` and `prompts.py:560,563`
already cite §3G-iii for the inconsistency-explicability reasoning, so the module that reasons about
the section has the right number and the module that owns it does not. H-02 covers the registry and
three of the prompt sites; it does not cover `prompts.py:884, 904, 907` or the "A.3.11" string.

### 5.5 Elicited and discarded: `other_evidence` (High)

§3G-ii subsection d, "Other Evidence (optional)", reads identically in both editions: "Although
evidence that demonstrates dose, temporal or incidence concordance is preferred, other evidence that
empirically supports the relations that a sufficient change in KEupstream will lead to a change in
KEdownstream, but do not fall into the above three categories, can be cited in this subsection."

Ponder spends prompt budget teaching the model to separate exactly this evidence out of the
concordance grid: `prompts.py:540-549` instructs that three kinds "must be reported in
`other_evidence`" and `:573-574` declares the JSON slot with an enumerated `kind`. The parser carries
the key into `TopicResult.extra` (`verdict_engine.py:777`). Then nothing reads it:
`grep -rn 'other_evidence' backend/synthesis/` returns no hits, the key is absent from
`aopwiki_page.py:41-59` `_TOC` and from `ker_page_order.py:9-25`, and no export emits it.

H-21 states the consequence correctly, and it is worth restating because it is the clearest example
in this lane of a fidelity change making things worse: evidence that would previously have been
argued inside the narrative is now routed into a field that is discarded, so the rating's basis is
**less** visible than before the instruction was added. One qualification the item does not make: the
three `kind` values (`single_event`, `cross_study_correlation`, `mechanistic`) are Ponder's own
taxonomy, not the Handbook's. The Handbook defines the subsection by exclusion only. The taxonomy is
a reasonable editorial choice and should be labelled as Ponder's where it is rendered.

### 5.6 Dose, Temporal and Incidence are columns where the Handbook has sections (High)

Both editions name `a. Dose Concordance`, `b. Temporal Concordance` and `c. Incidence Concordance` as
subsections inside §3G-ii, each with its own paragraph, none of them carrying a confidence rating.
Ponder renders the three as **columns** of a single grid (`report.py:91-100`,
`aopwiki_page.py:273-286`), and `ker_page_order.py:9-25` has no entry for them. H-04's design, three
unrated level-5 subsections generated from the by-group grid plus the Table-3 records, is correct and
is the right shape.

H-04's acceptance criterion, however, is already false on the tree it was written against:
"`rated_topic_keys()` is still exactly the three axes" cannot hold, because `topics.py:223` sets
`rated=True` on `overall_ker_woe` and `rated_topic_keys()` (`topics.py:244-245`) returns every topic
with `rated` true, so it returns four. `tests/unit/test_topics.py:19-26` is named
`test_rated_topics_are_the_three_axes` and asserts a four-element set including `overall_ker_woe`.
This audit ran that test and it passes, which is the problem: the suite locks the defect in place
under a name that denies it. H-22 is the fix and H-04 depends on it.

### 5.7 The Handbook roll-up mode is declared, documented, and not wired (High)

This is the most interesting finding in the lane, because the work is nine tenths done.

`backend/api/app.py:1159-1240` serves `/woe/rollup-modes` with `default_mode: "handbook"`. Its
docstring states the design intent precisely: the matrix grid is read out of
`verdict_engine._WOE_MATRIX` "instead of restated here, so the explanation a reviewer opens in the
UI cannot drift from the rule the run applied". The `handbook` mode's summary is an accurate reading
of the Handbook: three separate calls, no combining rule, biological plausibility named most
influential at §4C-i but not determinative, integration as a holistic narrative at AOP level. Its
`export_note` even states what the export would do in that mode: "In this mode the export carries the
biological-plausibility call for that field, marked as the schema's required field instead of a
Handbook judgement."

None of that is true of any run. `useRollupMode` (`WoeExplainer.tsx:22-25`) is a client-side
`useState` with no persistence. No field named `rollup_mode` or `woe_mode` exists on any model, in
settings, or in the agent layer (`grep` across `backend/models/`, `backend/api/settings_mgr.py`,
`backend/agent/` returns nothing). `priority_rollup` runs unconditionally at
`verdict_engine.py:834`. `xml_builder.py:62` writes `_el(woe_el, "value", tbh.overall_ker_woe.value)`
unconditionally. `report.py:402-408` renders the indicator unconditionally. The only thing the mode
changes is which card the Console highlights (`EvaluationPanel.tsx:443`) and which panel is labelled
"· in use" (`WoeExplainer.tsx:158,192`).

So a user who selects Handbook mode, sees it marked in use, and exports the result gets a document
carrying the matrix indicator in the schema's weight-of-evidence field, with no trace of the mode
they chose. The declared default compounds it: a reader of the API is told the system's default
behaviour is the Handbook's, and the system's actual default behaviour is the matrix.

The fix is not large. The indicator should still be computed, because the AOP-Wiki schema requires a
value and because the matrix is genuinely useful; what is missing is a mode field on the record, an
exporter branch honouring the `export_note` that is already written, and suppression of the indicator
block in the report when the mode is `handbook`.

### 5.8 Section references that nobody has flagged (Medium)

Four `handbook_section` strings are wrong or under-specified beyond the five H-01, H-02 and H-06
already name.

`modulating_factors` (`topics.py:147`) publishes `3I`. The section is **§3H**, "Known Modulating
Factors", in the 2.6 TOC at p.32 and as "KER Known Modulating Factors" in the 2.8 contents. The
in-code comment (`topics.py:141-146`) explains the reclassification: the Handbook treats modulating
factors as part of the quantitative-understanding consideration, and filed under 3H the topic read as
free-standing prose produced after the rating that depends on it. The *reasoning* is correct and this
audit confirms its basis: §3I-iv states the classification is made "taking into account the extent of
data and resulting confidence in empirical support, but also the extent to which quantitative impact
of relevant modulating factors is understood", and lists "The extent to which known modulating factors
or feedback mechanisms are accounted for" as a key consideration. The *section label* is still wrong.
An ordering decision has been encoded by overwriting a verifiable citation. The honest form is
`handbook_section="3H"` with the dependency expressed where it already is, in `depends_on`, and the
rationale in the comment.

The three §3I prose subtopics and the rated classification all carry `3I / Annex 2`
(`topics.py:156,184,193,202`). Annex 2 describes only the classification, §3I-iv. Response-response
relationship, Time-scale and Known Feedforward/Feedback loops are §3I-i, §3I-ii and §3I-iii, and
Annex 2 says nothing about them. Attributing Annex 2 to all four tells a reader that the three
narrative subsections are graded against the Annex 2 cells, which they are not: they are unrated.

`domain_of_applicability` carries `3D / 4A` (`topics.py:211`). These are two different obligations at
two different levels: §3D-iv is the KER's evidence-supporting-the-domain narrative, §4A is the whole
pathway's domain. One topic producing both is a design choice, and the string documents it, but no
consumer can tell which obligation a given rendering is discharging, and the AOP registry already has
a separate `aop_domain_of_applicability` for §4A (`aop_topics.py:100-112`). The KER topic should name
§3D-iv alone.

### 5.9 Page order diverges from the §3D sub-section order (Medium)

`ker_page_order.py:11-13` renders taxonomic, then **sex**, then **life stage**. Both editions order
the §3D subsections i. Taxonomic Applicability, ii. **Life Stage** Applicability, iii. **Sex**
Applicability, and the AOP-Wiki KER page follows that order. Ponder's AOP-Wiki-format page therefore
does not reproduce the page it is named for. The same file renders `domain_of_applicability` last
(`:24`), after Quantitative Understanding, while §3D-iv sits immediately after the three applicability
subsections and before §3E. For a renderer whose docstring claims it "matches AOP-Wiki KER page
layout" (`ker_page_order.py:6`) these are both straightforward to correct.

### 5.10 Table 3 reaches the Console and no exported artefact (Medium, correcting H-03)

H-03 states that the per-study records reach no report. That is true of every **exported** artefact
and false of the Console. `StudyEvidenceRecord` (`models/evaluation.py:141`) is carried on
`EvaluationRecord.study_records` (`:933`), reaches the API payload, and is rendered by
`frontend/src/components/StudyRecordTable.tsx`, which displays species, sex, life stage, stressor,
upstream and downstream effect flags, dose, time, incidence and arm for each side, subject count, and
a domain-scope badge with an explanation of why an out-of-domain study is not counted towards the
empirical descriptors. `EvaluationPanel.tsx:922` carries the comment "FE-17 / H-03: the Handbook
Table-3 records behind an empirical-support call".

Two things follow. The item's remaining work is narrower than written, which makes it cheaper. And
the column set needs a decision: Ponder's is richer than Table 3's but is not Table 3's. The Handbook
columns are Species/life-stage/sex tested · Stressor(s) · Upstream Effect (Y/N) · Downstream Effect
(Y/N) · Effect on Upstream Event (descriptive) · Effect on Downstream Event (descriptive) · Citation,
with the note that entries should be based on benchmark doses "to facilitate comparative assessment
of effect, thus normalizing for groupsizes and dose spacing". H-03's proposed column list reorders
and renames these. An exported table claiming to be Table 3 should carry Table 3's columns in Table
3's order, with Ponder's extra fields appended after the Citation column and visibly marked as
additions.

### 5.11 Table 5 and Table 4 are not rendered as tables (Medium)

§4B recommends Table 5 for essentiality: Event · Direct Evidence · Indirect Evidence · No
experimental evidence · Contradictory experimental evidence, with the cells carrying a density marker
for the extent of support. `aop_page.py:541-550` renders KE title, study type, what was manipulated
and observed impact, correctly with **no confidence column** (`:535-538` documents why, and the
acceptance test enforces it structurally). The data needed for Table 5's four evidence classes is
already in the model: `study_type` distinguishes the manipulation design, `has_no_data` is the third
column and `discordant` is the fourth, and both are already written as XML attributes
(`aop_page.py:389-390`). What is missing is the rendering in Table 5's shape.

§3H recommends Table 4 for modulating factors: Modulating Factors · MF details · Effects on the KER ·
References, with the Handbook listing the four effect kinds it expects (magnitude, probability, onset
delay, sensitivity). Ponder renders modulating factors as narrative prose with no tabular structure.
Neither table appears anywhere in the roadmap.

### 5.12 The lower-severity set (Low)

- `topics.py:10` states that rated topics produce a `ConfidenceLevel` "by Gemini reasoning". Gemini
  has been removed from the project. The provider name is wrong in the docstring of the module that
  defines the Handbook mapping.
- `topics.py:53` still comments "the 12-topic catalog". The registry holds 16 and
  `tests/unit/test_topics.py:7-10` asserts 16. Named in H-02's second clause, still open.
- `report.py:402` heads the indicator block "## OECD Handbook KER Weight of Evidence". The body
  immediately disclaims Handbook authority for the indicator. The heading should name what the block
  contains: the three Handbook axis calls, and the indicator beneath them.
- `report.py:415` labels the row "Empirical Support" while `topics.py:121` and
  `ker_page_order.py:33` label the topic "Empirical Evidence", which is §3G-ii's actual title. One
  document uses two names for one consideration.
- `report.py:399,420` keep a legacy fallback that renders `tbh.essentiality` as a KER axis labelled
  "Essentiality (legacy)". `topics.py:14-16` states that essentiality is deliberately absent because
  §4B places it at AOP level. A legacy record therefore renders a Handbook violation the current
  design exists to prevent. The fallback should refuse and say so.
- `epmc.py:345-352` is the H-14 site. The roadmap's line numbers (`:253-262`, later `:292-300`) are
  stale twice over.

### 5.13 Two findings outside this lane that this lane's execution surfaced

Reported here because they were found by running, and routed to the lanes that own them.

**HB-15, `prompts.py:1032` is not valid Python 3.11, and `pyproject.toml:13` declares `>=3.11`.**
The line is `f"## PAPER {pmcid}{f' \u2014 {citation}' if citation else ''} \u2014 FULL TEXT\n"`, a
nested f-string whose inner expression contains an escape sequence. PEP 701 made this legal in Python
3.12; under 3.11 it raises `SyntaxError: f-string expression part cannot include a backslash` and
`backend.assessment` does not import at all. The project venv is 3.12.16, so the tree runs for its
owner, and `__pycache__` holds `prompts.cpython-311.pyc`, `-312` and `-313`, so it has been run under
three interpreters at different times. The declared floor is wrong by one minor version and the
the failure is total, not partial. Reproducibility lane.

**HB-16, `tests/fixtures/aop/` is empty and 53 tests error on it.** Every error in the suite run
resolves to `FileNotFoundError: tests/fixtures/aop/two_ker_aop.xml`, raised from
`tests/unit/test_aop_layer.py:79`. The directory exists, is not gitignored, and contains nothing.
The affected modules are `test_aop_layer.py`, `test_aop_authoring.py` and `test_aop_cancellation.py`,
which between them hold the acceptance tests for A-01 (the essentiality table with no confidence
column), A-04 and A-09 (per-relationship adjacency export) and the authoring routes. Those are the
tests that enforce the §4B and adjacency alignment this report credits as aligned, so **that credit
rests on reading the test source, not on seeing it pass.** AOP-layer lane. One further test fails for
an unrelated reason, `test_llm_concurrency.py::test_gated_generate_passes_through_and_counts_tokens`;
LLM lane.

---

## 6. Status calls on the existing roadmap items in scope

All 24 H items. "Status" is this audit's call against the working tree of 2026-12-02. Where it
differs from the 2026-10-30 screening the reason is given.

| Item | Roadmap status | **This audit** | Basis |
|---|---|---|---|
| H-01 | 🟡 partial | 🟡 **partial** | Substantive fix verified and now verified *verbatim*: `APPLICABILITY_DESCRIPTORS` (`prompts.py:157-178`) is exact against Handbook 2.8, High ties to concordance, the anti-concordance instruction is gone. Residues stand: `topics.py:68,77,86` still publish `3D`; `tests/unit/test_prompt_fidelity.py` does not exist. The correct sub-letters are now verified: taxonomic 3D-i, **life stage 3D-ii, sex 3D-iii** |
| H-02 | 🔲 open | 🔲 **open**, and wider | `topics.py:131` unchanged; `prompts.py:922,950,952` unchanged; **three further sites not in the item**: `prompts.py:884,904,907`. The "A.3.11" numbering at `:922` matches nothing in either edition. The Annex-1-has-three-considerations premise is now **verified**, not assumed. `topics.py:53` "12-topic catalog" unchanged |
| H-03 | 🔲 open | 🟡 **partial** | The records **do** reach a renderer: `StudyRecordTable.tsx` in the Console, flagged in `EvaluationPanel.tsx:922`. No exported artefact carries them: `report.py:91-100`, `aopwiki_page.py:277-286` render only the by-group grid; `xml_builder.py:237-300` has no `<study-records>`; no `test_empirical_table.py`. The Handbook's own column order is now verified and differs from the item's proposed list |
| H-04 | 🔲 open | 🔲 **open** | `ker_page_order.py:9-25` has no dose/temporal/incidence entries; `aopwiki_page.py:273-286` renders one table with no level-5 children. Design confirmed correct against both editions: the three are named subsections `a.`, `b.`, `c.` inside §3G-ii, unrated. Its acceptance criterion remains unsatisfiable until H-22 lands |
| H-05 | ✅ done | ✅ **done**, and now test-verified | Two-wave call verified at `verdict_engine.py:228-252,936,1035`; `priority_rollup` (`:507-551`) takes only BP and empirical. The footnote text is verified in both editions. **The suite was run this pass**: `test_verdict_engine.py` passes, closing the previous pass's "unverified, repository read-only" caveat. Move to the completed section |
| H-06 | 🟡 partial | 🟡 **partial** | Registry unchanged: `topics.py:219-226` still `label="Overall KER WoE"`, `handbook_section="Annex 1"`, no `non_handbook` field, `registry_payload()` (`:278-290`) emits none. Docs row unchanged at `app.py:1575`. Renderers remain correct. **Two things the item does not credit**: `aop_topics.py` already implements the `non_handbook` field and emits it, so there is a working reference implementation in-tree; and `report.py:402`'s heading reasserts Handbook authority above the correct disclaimer |
| H-07 | 🔲 open | 🔲 **open**, premise revised again | No `_SOURCES`, no `_CONDENSED`, no fixture, no `test_prompt_fidelity.py`, no page source in the report methods. The premise has moved twice: the two deviations the item named are gone, and **two new ones are now established by measurement** (the 2.6/2.8 patchwork, HB-02, and the paraphrased defining questions, HB-03). The "generalizes" criticism in the 2026-10-30 status is **wrong against 2.6 and right against 2.8**; see corrections |
| H-08 | 🔲 open | 🔲 **open**, premise now verified | Fused citations persist at `verdict_engine.py:847,855-856,1516`, `prompts.py:243`, `app.py:1690`; `report.py:598-599` still attributes "most influential consideration" to Becker alone. **The authority claim is no longer unverified**: §4C-i names Meek et al. (2014; 2014a) in both editions, Annex 1 fn 1 names Meek et al. (2014b) for the rank ordering, and "KER7" appears in neither |
| H-09 | 🔲 open | 🔲 **open** | No `descriptor_fit` anywhere (`grep backend/ tests/`); `models/evaluation.py:279-284` documents three abstention kinds. The item's premise is **verified verbatim**: Annex 1's BP Low cell reads "There is empirical support for a statistical association between KEs (See 3.), but the structural or functional relationship between them is not understood", which presupposes association data |
| H-10 | 🔲 open | 🔲 **open** | `xml_builder.py:151-202` emits `<sex>` and `<taxonomy>` only; `xsd_types.py:72-108` has `XSD_SEX_VALUES` and `canonical_sex()` with no life-stage counterpart; `test_xml_builder.py` passes with 8 tests, none touching life stage |
| H-11 | 🔲 open | 🔲 **open** | `xml_builder.py:88-94` goes applicability straight to references; the element string does not occur in the file; the field is ingested at `aopwiki.py:405,461` and dropped. §3D-iv's content obligation is now verified: a free-text rationale distinguishing the empirical from the biologically plausible domain and naming the evidence types used |
| H-12 | 🔲 open | 🔲 **open** | No `test_xml_roundtrip.py`, no `docs/XSD_MAPPING.md`, no `ROUNDTRIP_FIELDS`. `test_xml_builder.py` re-parses nothing. Both acceptance clauses fail |
| H-13 | 🔲 open | 🔲 **open**, and one element wider | `topic_engine.py:956-1042` carries no caps, no quality-appraisal statement, no data-extraction paragraph. §3F is now verified to name **five** elements, not three: the item's three plus element i (satisfied) and element iv, links to repositories of references (partial). The Handbook mis-numbers its own list, giving "iii" twice |
| H-14 | 🔲 open | 🔲 **open** | `epmc.py:345-352`, `research_only` still unconditional on the axis; no `allow_reviews` anywhere. The prompt-level sanction remains in place and tested, so the contradiction stands: the model is told reviews are appropriate for BP while retrieval has removed them |
| H-15 | 🟡 partial | 🟡 **partial**, superseded | Confirmed superseded by H-21 as the cheaper route. §3G-ii d is verified verbatim in both editions. No `other_empirical_evidence` key in the registry; no render |
| H-16 | 🔲 open | 🔲 **open**, and it now has a Handbook basis | `grep -c supporting_statement_ids backend/synthesis/report.py backend/synthesis/aopwiki_page.py` → 0, 0; the ids reach `xml_builder.py:273-276` and `app.py:2901` only. **Its missing acceptance criterion can now be written**: Annex 1 footnote 4 requires that each relevant consideration be addressed for each KER with separate rationales provided, which is precisely the per-topic rationale the item wants rendered |
| H-17 | 🔲 open | 🔲 **open**, partially mitigated elsewhere | `aopwiki_native.py:114-118` unchanged: `_first(data,"adjacency","detail_level")` → coerce → silent `except ValueError` → `HYPOTHETICAL`. **Correction**: the AOP-relationship path has since been fixed independently. `_adjacency()` (`:335-376`) raises on a missing value with the comment "alongside `adjacency`, and only `adjacency` is taken". The defect now lives only in `ker_from_native_json` |
| H-18 | 🔲 open | 🔲 **open**, partially mitigated | `aopwiki_native.py:295` unchanged; `:305` keeps the `author_status` alias, now carrying "deprecated alias; prefer wiki_license. Do not add new readers of this key". **Partial progress the item does not credit**: a separate path at `:404,409` reads `oecd_status` and `oecd_project` into distinct fields, so the model already has somewhere to put a project number. The tier vocabulary is still undefined and `report.py:110-113` still labels the column "OECD Status" |
| H-19 | 🔲 open | 🔲 **open**, scope too narrow | All five Docs sites persist with shifted line numbers: `app.py:1433,1539,1656,1663,1674` (roadmap cited 1420, 1526, 1643, 1650, 1661). **The item's scope misses the surface that matters**: `report.py:584` makes the same claim inside every exported report, and `report.py:571-572` additionally attributes the OECD AOP framework itself to Becker 2015. The acceptance test as written greps `app.py` and `frontend/src` and would pass with the report defect intact |
| H-20 | 🔲 open | 🔲 **open** | `xml_builder.py:151-202` reads only the sex topic rows and `struct.taxonomy`; `struct.sex` and `struct.life_stage` are never read; `:88-94` drops §3D-iv. Round-trip data loss confirmed |
| H-21 | 🔲 open | 🔲 **open** | `prompts.py:540-549,573-574` elicit it, `verdict_engine.py:777` carries it, `grep -rn other_evidence backend/synthesis/` returns nothing. One addition: the three `kind` values are Ponder's taxonomy, not the Handbook's, and should be labelled as such where rendered |
| H-22 | 🔲 open | 🔲 **open**, and the test locks it | `topics.py:219-226` and `:244-245` unchanged. **Ran the test**: `tests/unit/test_topics.py::test_rated_topics_are_the_three_axes` **passes while asserting four keys**, so the suite actively protects the conflation. `AboutPanel.tsx:100,115` still publish the four-rated-axes claim |
| H-23 | 🔲 open | 🟢 **resolvable now, mechanism still open** | The elided §4B Moderate example is recovered in full from the 2.6 PDF and is quoted at §5.3 of this report. The constant can be completed today. The mechanism the item asks for, a committed fixture asserted character for character, is still unbuilt, and HB-02 shows it must be **two** fixtures |
| H-24 | 🔲 open | 🔲 **open** | No `docs/XSD_MAPPING.md`. Depends on H-12, also open |

---

## 7. Corrections to the record

Where the roadmap, or the 2026-10-30 status lines, say something the tree or the Handbook
contradicts.

| # | Item | The record says | The tree or the source shows |
|---|---|---|---|
| 1 | H-07 | "'generalizes' is still spelled US-style at `prompts.py:120`", listed as a deviation | **Handbook 2.6 spells it "generalizes"**, so the constant is verbatim-correct against 2.6. Handbook 2.8 spells it "generalises". The criticism is right only once the declared source edition is fixed at 2.8, and then the whole empirical block fails too |
| 2 | H-07 / prompts docstring | "quoted exactly from the OECD AOP Developers' Handbook v2.8" | Measured: `APPLICABILITY_DESCRIPTORS[Moderate]` is exact against **2.8 only**; all three `EMPIRICAL_SUPPORT_DESCRIPTORS` and `QUANTITATIVE_UNDERSTANDING_DESCRIPTORS[High]` are exact against **2.6 only**. No single edition supports the block |
| 3 | H-07 | implies the only non-verbatim constants are the three it names | `EMPIRICAL_SUPPORT_DEFINING_QUESTIONS` (`prompts.py:65-70`) matches neither edition; it is a hybrid of the Annex 1 cell and the §4C-ii prose with four further edits |
| 4 | H-01 | asks for `topics.py:59,68,77` → "3D-i / 3D-iii / 3D-ii" | The mapping is correct and is now **verified** against both editions (§3D-i Taxonomic, §3D-ii Life Stage, §3D-iii Sex). The line numbers are `68, 77, 86`, as the 2026-10-30 status already corrected |
| 5 | H-02 | "Annex 1 contains exactly three numbered considerations", marked UNVERIFIED | **Verified** in both editions: 1. Support for Biological Plausibility of KERs, 2. Support for Essentiality of KEs, 3. Empirical Support for KERs |
| 6 | H-02 | names `prompts.py:922,950,952` | Three further sites: `prompts.py:884` ("The four classes §3G-ii actually names"), `:904` and `:907` ("REGULATORY-IMPACT FILTER (§3G-ii, stated by the Handbook)"). The filter is stated in §3G-**iii** |
| 7 | H-02 / `prompts.py:922` | docstring cites "Handbook A.3.11 (§3G-ii)" | "A.3.11" appears in neither Handbook 2.6 nor 2.8. Source unidentified; marked unverified |
| 8 | H-03 | "**none of it reaches a report**" | The records reach the Console via `StudyRecordTable.tsx`, acknowledged in `EvaluationPanel.tsx:922`. The accurate statement is that no **exported** artefact carries them |
| 9 | H-03 | proposes the columns "species/life-stage/sex tested · stressor · upstream event, benchmark dose preferred · downstream event · effect on upstream Y/N · effect on downstream Y/N · citation" | Table 3's actual columns and order are: Species, life-stage, sex tested · Stressor(s) · Upstream Effect (Y/N) · Downstream Effect (Y/N) · Effect on Upstream Event (descriptive) · Effect on Downstream Event (descriptive) · Citation |
| 10 | H-03 | cites "Annex 1 item 3 fn 6" for the table obligation | Footnote 6 exists and says what the item claims, but its internal cross-reference points to "Table 4", which in the current editions is the modulating-factors table. The empirical table is Table 3, in §3G-ii. The footnote's cross-reference does not resolve in either edition checked |
| 11 | H-05 | the Annex 1 footnote is cited as "fn b" | Correct for 2.6 and 2.8, where the Empirical Support row carries footnote **b**. Earlier releases letter the same note **a**. The citation should carry the edition |
| 12 | H-05 status | "I did NOT run `tests/unit/test_verdict_engine.py` (repository is read-only in this session), so 'the suite is green' is unverified" | **Run this pass. It passes**, inside a 865-passing suite |
| 13 | H-08 | "The Meek-vs-Becker authority claim itself is UNVERIFIED this session" | **Verified.** §4C-i, both editions: "the most influential consideration … (Meek et al., 2014; 2014a)". Annex 1 fn 1: "Rank ordered Bradford Hill considerations adapted from Meek et al. (2014b)". §4C-ii adds the full order: "While less influential than biological plausibility and essentiality (Meek et al., 2014; 2014a), empirical support contributes…" |
| 14 | H-08 | names five fused sites plus `report.py:540-541` | The report site is now `report.py:598-599`; `report.py:584` carries a sixth and more serious claim ("the Becker et al. (2015) Table 1 descriptors verbatim as the rubric") and `report.py:571-572` a seventh (the framework attributed to Becker) |
| 15 | H-19 | scopes the Docs rubric defect to `backend/api/app.py` and `frontend/src` | `backend/synthesis/report.py:584` makes the same claim in every exported report. The stated acceptance test would pass with that intact |
| 16 | H-19 | cites `app.py:1420,1526,1643,1650,1661` | Now `app.py:1433,1539,1656,1663,1674` |
| 17 | H-14 | cites `epmc.py:253-262`, corrected on 2026-10-30 to `:292-300` | Now `epmc.py:345-352` |
| 18 | H-17 | states the `adjacency`-into-`detail_level` coercion as a whole-system defect | The AOP-relationship reader has since been corrected: `aopwiki_native.py:335-376` `_adjacency()` raises on a missing value and documents that only `adjacency` is taken. The defect is confined to `ker_from_native_json` at `:114-118` |
| 18b | H-18 | states `oecd_project` has no home | `aopwiki_native.py:404,409` already read `oecd_status` and `oecd_project` into separate fields on one path. The vocabulary and the `author_status` removal are still outstanding |
| 19 | H-04 | *Accept:* "`rated_topic_keys()` is still exactly the three axes" | Unsatisfiable as written, as the 2026-10-30 status noted; this pass adds that `test_rated_topics_are_the_three_axes` **passes while asserting four**, so the suite protects the defect |
| 20 | H-06 | "the only remaining place Ponder claims Handbook authority for the combined indicator" is the registry | Three places: the registry (`topics.py:220-221`), the Docs row (`app.py:1575`), and the report section heading `## OECD Handbook KER Weight of Evidence` (`report.py:402`) |
| 21 | H-06 | asks for a `non_handbook: bool` field as new work | The field already exists and is already emitted in the **AOP** registry (`aop_topics.py:52,196`). The work is to copy it, not to design it |
| 22 | H-23 | "One fragment … did not render in full in the sources checked and is marked `[…]`" | The fragment is present in full in the 2.6 PDF and is quoted in §5.3 of this report. It can be closed without further source hunting |
| 23 | Topic 8 header | "*17 items, P0 2, P1 11, P2 4 · 1 done · prefixes: H*" | Counting the H items in the topic-8 block gives 17 (H-01 to H-09, H-13 to H-18, H-21, H-22), of which 1 is done. The remaining seven H items are filed under topics 11 and 15 and Appendix G. The header is correct for the block; the prefix map should say that H spans three topics |
| 24 | Verification basis, line 171 | "Item `H-07` exists to make this checkable by machine" | Still true, and this report performs the check manually for the first time. The result changes H-07's required design: it needs **two** source fixtures, not one |
| 25 | Front matter, line 110 | "KER applicability now runs the §3D rubric (`H-01`)" | Confirmed, and now confirmed **verbatim** against Handbook 2.8 |
| 26 | `topics.py:10` | "``rated`` topics produce a qualitative ``ConfidenceLevel`` by Gemini reasoning" | Gemini was removed from the project. Not currently in any roadmap item |

---

## 8. What is missing from the roadmap

Areas inside this lane's scope that topic 8 does not cover, or covers inadequately.

1. **Which Handbook edition is normative.** No item fixes an edition, and the codebase cites text
   from 2.8 and section letters from 2.6 without saying so. H-07 asks for a fixture and implicitly
   assumes one source exists. This is the root cause of three separate findings.
2. **The report's Methodology Note as a fidelity surface.** H-19 treats the Docs page and the
   frontend; H-08 treats individual citations. No item treats the Methodology Note as a whole, and it
   is the only fidelity statement that travels with an exported document.
3. **§3H Known Modulating Factors as a section in its own right.** The roadmap records the
   reclassification decision nowhere, and the mislabelling to §3I is unflagged. Table 4's recommended
   tabular format is absent from the roadmap entirely.
4. **The §3I sub-lettering.** H-01 fixes the §3D sub-letters; nothing fixes the §3I ones, which are
   wrong in the same way and additionally attribute Annex 2 to three unrated prose topics.
5. **Page order against the Handbook's own order.** Sex and life stage are transposed and the domain
   synthesis renders after quantitative understanding. Covered nowhere.
6. **The roll-up mode's end-to-end wiring.** H-06 and H-22 address the indicator's labelling; the
   roadmap does not record that a Handbook-faithful mode is declared as the default and reaches no
   artefact.
7. **`<handbook-version>` and edition provenance in the export.** No item touches it. It is the
   schema's own answer to finding 1.
8. **Handbook Table 5 (essentiality evidence classes) and Table 4 (modulating factors).** Neither
   recommended tabular format appears in the roadmap.
9. **The §4C-ii concordance clarification.** H-01 correctly deleted it from the applicability axis
   and nothing restores it to the empirical axis, where the Handbook states it twice (§4C-ii prose
   and Annex 1 footnote 7).
10. **§3F elements i and iv.** H-13 names three of the five elements §3F lists. Element i is
    satisfied and should be credited; element iv (links to repositories of references) is partially
    satisfied and unmentioned.
11. **The composite `3D / 4A` section string** on `domain_of_applicability`. Two obligations at two
    levels in one topic, with no way for a consumer to tell which is being discharged.
12. **Legacy-path Handbook violations.** `report.py:399,420` can still render essentiality as a KER
    axis. No item covers what the renderers do with pre-redesign records.
13. **A test that asserts a section string is the Handbook's.** H-07's fixture test covers descriptor
    text. Nothing covers the 16 `handbook_section` strings, which is where nine of this report's
    findings live and which is the cheapest possible test to write.

---

## 9. New items

Each in the roadmap's form. Identifiers are lane-local and expected to be renumbered centrally.

- **[HB-01] The exported report attributes the Handbook's rubric to Becker Table 1** · P0 · S · 🔲 open
  *Problem:* `backend/synthesis/report.py:584` states, inside the Methodology Note of every Markdown
  and HTML report, "using the Becker et al. (2015) Table 1 descriptors verbatim as the rubric".
  `becker_rubric.py` is deleted and nothing imports it; the descriptors used are the Handbook
  constants at `prompts.py:37-215`. Two further misattributions sit in the same paragraph:
  `:571-572` attributes the OECD AOP framework itself (ENV/JM/MONO(2013)6) to Becker et al. 2015,
  and `:598-599` attributes "biological plausibility is the most influential consideration" to
  Becker alone when §4C-i names Meek et al. (2014; 2014a) in both editions. H-19 scopes the identical
  defect to `app.py` and `frontend/src`, so its acceptance test would pass with this intact.
  *Change:* Rewrite the Methodology Note's rubric sentence to name Handbook Annex 1 item 1 (p.45),
  Annex 1 item 3 (p.47) and Annex 2 (p.48) with the edition; attribute the framework to
  ENV/JM/MONO(2013)6 2nd ed.; attribute the rank ordering to "Handbook §4C-i (citing Meek et al.
  2014; 2014a)" with Becker 2015 and the KER7 matrix as a separate, clearly non-Handbook sentence
  where the BP×empirical matrix is justified. Generate the sentence from H-07's `_SOURCES` map so it
  cannot go stale again.
  *Accept:* `tests/unit/test_methods_attribution.py`, asserts that the rendered Methodology Note
  (MD and HTML) contains "Annex 1" and "Annex 2", contains no string pairing "Becker" with "Table 1"
  or with "descriptors", and that every sentence containing "Handbook" and "Becker" has been split
  into two attributions; extends H-19's grep test to `backend/synthesis/`. *HB:* Annex 1 p.45, p.47;
  Annex 2 p.48; §4C-i
  *Deps:* H-07, H-08, H-19

- **[HB-02] The descriptor constants are drawn from two Handbook editions while claiming one** · P0 · M · 🔲 open
  *Problem:* Measured by whitespace-normalised substring test against both editions:
  `APPLICABILITY_DESCRIPTORS[Moderate]` (`prompts.py:165-171`) is exact against 2.8 and not 2.6,
  which carries the typo "biologcially"; all three `EMPIRICAL_SUPPORT_DESCRIPTORS`
  (`prompts.py:80-100`) are exact against 2.6 and not 2.8, which inserts "prototypical" before
  "stressor(s)" in every cell; `QUANTITATIVE_UNDERSTANDING_DESCRIPTORS[High]`
  (`prompts.py:116-124`) is exact against 2.6 and not 2.8, which spells "generalises". The module
  docstring (`prompts.py:4-6`) claims a single source, v2.8. "Prototypical stressor" is a defined
  AOP-Wiki term with its own section (§1I), so the empirical divergence changes the evidential bar
  the model is asked to apply, not only the orthography.
  *Change:* Fix one edition as normative, per-constant, in H-07's `_SOURCES` map. Recommended: adopt
  2.8 throughout, since it is the current release (12 March 2026) and the one the page TOC links to
  at `aopwiki_page.py:69`; that means inserting "prototypical" into the three empirical cells and
  changing "generalizes" to "generalises". Record the edition in `<handbook-version>` (HB-05) and in
  the report methods.
  *Accept:* `tests/unit/test_prompt_fidelity.py`, every descriptor cell is a whitespace-normalised
  substring of the committed fixture for **its own declared edition**, with any deviation registered
  in an explicit `_CONDENSED` allowlist naming the lines it condenses; a test asserts every
  `_SOURCES` entry names an edition string. *HB:* Annex 1 p.45/p.47, Annex 2 p.48, §3D p.27-28
  *Deps:* H-07 · *Blocks:* H-07's acceptance criterion cannot be written against one fixture

- **[HB-03] The empirical defining questions are a paraphrase published as verbatim** · P0 · S · 🔲 open
  *Problem:* `prompts.py:65-70` matches neither edition. It blends the Annex 1 item 3 cell ("Does
  KEup occur at lower doses and earlier time points than KE down and at the same dose of prototypical
  stressor, is the incidence of KEup > than that for KEdown?") with the §4C-ii prose, and adds four
  edits: a semicolon for the Handbook's "and", "greater than" for ">", an inserted "the", and the
  deletion of "for hypothesised AOP" from the second question. The module docstring declares every
  guiding question quoted exactly. A verbatim source exists: §4C-ii already writes the questions with
  "KEupstream" and "KEdownstream" expanded, which is what the paraphrase was reaching for.
  *Change:* Replace the constant with the §4C-ii sentence verbatim and attribute it to §4C-ii, not to
  "§3G-ii, Figure 9, Annex 1 #3". Apply the same treatment to
  `BIOLOGICAL_PLAUSIBILITY_DEFINING_QUESTION`, whose text is already exact but is attributed to Annex
  1 when it is §4C-i's expanded prose.
  *Accept:* `test_prompt_fidelity.py` asserts both defining-question constants are exact
  whitespace-normalised substrings of the committed fixture and that their `_SOURCES` entries name
  §4C-i and §4C-ii. *HB:* §4C-i, §4C-ii
  *Deps:* HB-02, H-07

- **[HB-04] Handbook roll-up mode is declared the default and reaches no artefact** · P1 · M · 🔲 open
  *Problem:* `backend/api/app.py:1185` serves `default_mode: "handbook"` and documents what that mode
  does, including an `export_note` stating that the export "carries the biological-plausibility call
  for that field, marked as the schema's required field instead of a Handbook judgement". No run
  honours it. `useRollupMode` (`WoeExplainer.tsx:22-25`) is client-side `useState`; no `rollup_mode`
  field exists on any model, in settings, or in the agent layer; `priority_rollup` runs
  unconditionally at `verdict_engine.py:834`; `xml_builder.py:62` writes the indicator into
  `weight-of-evidence/value` unconditionally; `report.py:402-408` renders it unconditionally. The UI
  labels the selected mode "· in use" (`WoeExplainer.tsx:158,192`).
  *Change:* Add `rollup_mode: Literal["handbook","matrix"] = "handbook"` to the run configuration and
  persist it on `EvaluationRecord`. In `handbook` mode: suppress the indicator block in both
  renderers, write the biological-plausibility call into `weight-of-evidence/value` with a
  vendor-specific note naming it as the schema's required field, and keep the computed indicator in
  the vendor-specific block so nothing is lost. Honour the mode in the stored record so a reader can
  tell which rule produced the document.
  *Accept:* `tests/unit/test_rollup_modes.py`, the same record rendered in each mode differs exactly
  as specified: `handbook` emits no "KER confidence summary indicator" heading and writes the BP value
  into `weight-of-evidence/value` with the note; `matrix` emits both; the mode is readable off the
  stored record and off the XML; `/woe/rollup-modes` `default_mode` equals the configuration default.
  *HB:* §4C; `aop-wiki.xsd` key-event-relationship/weight-of-evidence/value
  *Deps:* H-06, H-22

- **[HB-05] `<handbook-version>` is exported as a version-less constant** · P1 · S · 🔲 open
  *Problem:* `backend/synthesis/aop_page.py:191` writes
  `_el(aop_el, "handbook-version", "OECD AOP Developers' Handbook")`. The AOP-Wiki element exists to
  record which Handbook version the content was authored against (§1D-i, "Handbook Version"), and it
  is the schema's own answer to the 2.6/2.8 ambiguity this audit found in the constants (HB-02). An
  importer reading a Ponder export cannot tell which edition's rubrics produced the ratings.
  *Change:* Write the edition string from a single module-level constant that also feeds H-07's
  `_SOURCES` map and the report methods block, so one change updates the export, the methods and the
  Docs page together.
  *Accept:* `tests/unit/test_xml_builder.py` asserts `<handbook-version>` matches
  `r"^OECD AOP Developers' Handbook \d+\.\d+$"` and equals the constant the descriptor fixtures are
  asserted against; `validate_xml` clean. *HB:* §1D-i
  *Deps:* HB-02

- **[HB-06] `modulating_factors` publishes §3I; the section is §3H** · P1 · S · 🔲 open
  *Problem:* `topics.py:147` sets `handbook_section="3I"`. §3H is "Known Modulating Factors" (2.6
  TOC p.32; "KER Known Modulating Factors" in the 2.8 contents). The in-code comment
  (`topics.py:141-146`) explains that the Handbook treats modulating factors as part of the
  quantitative-understanding consideration, and this audit confirms the basis: §3I-iv states the
  classification is made "taking into account … the extent to which quantitative impact of relevant
  modulating factors is understood". The ordering decision is right; encoding it by overwriting a
  verifiable citation is not, and the wrong string is published to the frontend through
  `registry_payload()`.
  *Change:* Set `handbook_section="3H"`. Keep the §3I-iv dependency where it already is, in
  `quantitative_understanding.depends_on`, and keep the rationale in the comment. Optionally add a
  `informs_section: str` field for the §3I-iv relation if the UI needs to show it.
  *Accept:* `test_topics.py` asserts `modulating_factors.handbook_section == "3H"` and that
  `modulating_factors` appears in `quantitative_understanding.depends_on`. *HB:* §3H p.32; §3I-iv p.36

- **[HB-07] The §3D subsections render in the wrong order** · P1 · S · 🔲 open
  *Problem:* Both editions order §3D as i. Taxonomic Applicability, ii. **Life Stage** Applicability,
  iii. **Sex** Applicability, and the AOP-Wiki KER page follows that order.
  `ker_page_order.py:11-13` and `topics.py:65-90` render taxonomic, sex, life stage. Separately,
  `ker_page_order.py:24` renders `domain_of_applicability` last, after Quantitative Understanding,
  while §3D-iv sits immediately after the three applicability subsections and before §3E. The
  renderer's docstring claims it "matches AOP-Wiki KER page layout" (`ker_page_order.py:6`).
  *Change:* Transpose sex and life stage in `KER_PAGE_ORDER` and in `_TOPICS`; move
  `domain_of_applicability` to the position after `life_stage_applicability`, which also places the
  §3D-iv producer where H-11's export needs it.
  *Accept:* `test_topics.py` asserts `TOPIC_ORDER` and `KER_PAGE_ORDER` both place
  `life_stage_applicability` before `sex_applicability` and `domain_of_applicability` before
  `ker_description`; a render test asserts the AOP-Wiki-format page TOC emits the five §3D entries
  consecutively. *HB:* §3D-i to §3D-iv p.28
  *Deps:* none · *Blocks:* H-11 is cleaner after it

- **[HB-08] The four §3I subtopics share one section string and all claim Annex 2** · P1 · S · 🔲 open
  *Problem:* `topics.py:156,184,193,202` all carry `handbook_section="3I / Annex 2"`. Annex 2
  describes only the classification, §3I-iv. Response-response relationship is §3I-i, Time-scale is
  §3I-ii, Known Feedforward/Feedback loops is §3I-iii, and Annex 2 says nothing about any of them.
  Publishing "Annex 2" against three unrated prose topics tells a reader they are graded against the
  Annex 2 cells.
  *Change:* Set `3I-i`, `3I-ii`, `3I-iii` on the three prose topics with no Annex reference, and
  `3I-iv / Annex 2` on `quantitative_understanding`. Set `3D-iv` on `domain_of_applicability` and
  leave §4A to the AOP registry, which already has `aop_domain_of_applicability`.
  *Accept:* `test_topics.py` asserts that no unrated topic's `handbook_section` contains "Annex", and
  that the four §3I keys carry `3I-i`, `3I-ii`, `3I-iii`, `3I-iv / Annex 2` respectively.
  *HB:* §3I-i to §3I-iv p.33-36; Annex 2 p.48
  *Deps:* H-01 (same class of fix, same test file)

- **[HB-09] Handbook Table 5 and Table 4 are not rendered in their recommended formats** · P1 · M · 🔲 open
  *Problem:* §4B recommends Table 5 for essentiality (Event · Direct Evidence · Indirect Evidence ·
  No experimental evidence · Contradictory experimental evidence). `aop_page.py:541-550` renders KE
  title, study type, what was manipulated and observed impact. The data for all four Handbook columns
  already exists: `study_type` carries the manipulation design, `has_no_data` is the third column and
  `discordant` the fourth, and both are already written as XML attributes at
  `aop_page.py:389-390`. §3H recommends Table 4 for modulating factors (Modulating Factors · MF
  details · Effects on the KER · References, with four named effect kinds); Ponder renders narrative
  prose only.
  *Change:* Render the essentiality table with Table 5's four evidence-class columns, derived from
  `study_type`, `has_no_data` and `discordant`, keeping Ponder's descriptive columns after them and
  keeping the no-confidence-column invariant. Render modulating factors as Table 4, with a prose
  fallback when a factor's effect is not quantified.
  *Accept:* `tests/unit/test_handbook_tables.py`, a record with one direct-evidence KE, one
  indirect-evidence KE, one with `has_no_data` and one `discordant` produces four distinct non-empty
  Table-5 cells and no confidence column; two modulating factors with an effect each produce a
  four-column Table 4 in MD and HTML. *HB:* §4B Table 5 p.38; §3H Table 4 p.33
  *Deps:* A-01

- **[HB-10] Restore the §4C-ii concordance clarification on the empirical axis** · P1 · S · 🔲 open
  *Problem:* H-01 correctly deleted the hard-coded instruction "applicability is … NOT about causal
  dose-response / temporal / incidence concordance", because it had been applied to the applicability
  axis, where §3D's High descriptor requires exactly that evidence. The underlying statement is the
  Handbook's and it belongs on the **empirical** axis, where it is made twice: §4C-ii, "the defining
  question is not whether or not there is a dose response relationship for a specific KE but …
  whether there is expected concordance with the dose-response relationships for KERs, i.e., between
  KEs (Figure 9)", and Annex 1 footnote 7, "Note that this relates to concordance of dose response,
  temporal and incidence relationships for KERs … the defining question is not whether or not there
  is a dose response relationship for the KE but whether there is concordance with that for earlier
  and later KEs." `grep -rn "NOT about causal" backend/` returns nothing and no replacement exists.
  *Change:* Add the §4C-ii sentence verbatim to `build_empirical_support_prompt`, attributed, with
  Annex 1 footnote 7 beside it, so the model is told that a single-KE dose-response curve is not
  concordance evidence.
  *Accept:* `test_rating_prompts.py` asserts the empirical-support prompt contains the §4C-ii
  sentence verbatim and that no applicability-axis prompt contains it. *HB:* §4C-ii p.40; Annex 1
  fn 7 p.47
  *Deps:* H-01, HB-02

- **[HB-11] A test that locks the 16 `handbook_section` strings against a source** · P1 · S · 🔲 open
  *Problem:* Nine of the sixteen `handbook_section` strings in `topics.py` are wrong or
  under-specified (H-01's three, H-02's one, H-06's one, HB-06's one, HB-08's three). Every one of
  them is published to the frontend through `registry_payload()` and to the Docs page. H-07's
  proposed fixture test covers descriptor *text* and not section *strings*, so after all the fixes
  land nothing prevents the next one from regressing. This is the cheapest test in the lane and it
  would have caught the original H-01 defect.
  *Change:* Commit a machine-readable section index extracted from the normative edition's table of
  contents (letter, title, page) and assert every non-empty `handbook_section` resolves against it,
  including sub-letters; assert `non_handbook` topics carry an empty string.
  *Accept:* `tests/unit/test_handbook_sections.py`, every `handbook_section` token in both
  registries parses to a `(section, subsection)` pair present in the committed index, or the topic
  carries `non_handbook is True` and an empty section; a deliberately corrupted string fails the test.
  *Deps:* HB-02, H-06, HB-06, HB-08

- **[HB-12] §3F elements i and iv, and the Handbook's own mis-numbering** · P2 · S · 🔲 open
  *Problem:* §3F lists five elements, not three. H-13 names elements ii (screening criteria and
  methodology), iii (study-quality assessment) and the data-extraction strategy. It does not credit
  element i (sources, dates, databases, search terms), which `topic_engine.py:956-1042` satisfies
  well, and it does not mention element iv, "Links to any repositories/databases of relevant
  references", which Ponder partially satisfies by naming Europe PMC but does not render as a link
  set. The Handbook numbers two consecutive elements "iii", which any machine-checkable constant must
  handle explicitly.
  *Change:* Extend H-13's narrative with a fifth paragraph listing the resolved Europe PMC query URL
  and the PMCID set as the reference repository; state element-by-element which of the five §3F
  elements the run satisfies, partially satisfies or did not attempt, using the Handbook's numbering
  with the duplicate "iii" noted.
  *Accept:* the rendered Evidence Collection Strategy names all five §3F elements with a satisfaction
  verdict for each, in MD and HTML; a test asserts all five verdict strings are present.
  *HB:* §3F p.29
  *Deps:* H-13

- **[HB-13] H-16's missing acceptance criterion, from Annex 1 footnote 4** · P2 · S · 🔲 open
  *Problem:* H-16 is marked "*Accept:* **missing, no falsifiable acceptance criterion; must gain one
  before it is worked**". This audit found the Handbook basis it needs. Annex 1 footnote 4: "To the
  extent possible, each of the relevant Bradford Hill considerations is addressed for each of the
  KERs (biological plausibility and empirical support) and KEs (essentiality) and separate rationales
  provided." The separate-rationale requirement is the obligation H-16's rendering discharges, which
  makes the criterion writable without waiting on V-01 and V-08.
  *Change:* Give H-16 the criterion below and split it: the rationale half can land now, the
  counter-count half waits on V-01 and V-08.
  *Accept:* `tests/unit/test_topic_rationale.py`, a record with two rated axes renders, for each
  axis and in both MD and HTML, a non-empty rationale block attributed to that axis alone, plus the
  supporting and counter statement counts; an axis with zero counter statements renders "0" and not
  an absent block. *HB:* Annex 1 fn 4 p.45
  *Deps:* H-16

- **[HB-14] Methodology and heading inconsistencies in the KER report** · P2 · S · 🔲 open
  *Problem:* Three small defects in one renderer. `report.py:402` heads the block "## OECD Handbook
  KER Weight of Evidence" while its own body (`:406-408`) disclaims Handbook authority for the
  indicator the heading sits above. `report.py:415` labels the row "Empirical Support" while
  `topics.py:121` and `ker_page_order.py:33` label the consideration "Empirical Evidence", which is
  §3G-ii's actual title. `report.py:399,420` retain a legacy fallback rendering `tbh.essentiality` as
  a KER axis labelled "Essentiality (legacy)", which is the Handbook violation `topics.py:14-16`
  exists to prevent, since §4B places essentiality at AOP level.
  *Change:* Rename the heading to "KER Weight of Evidence (OECD Handbook §3G)" and move the indicator
  under its own sub-heading beneath the three axes; use "Empirical Evidence" throughout; make the
  legacy essentiality path render an explicit notice that the record predates the §4B relocation and
  emit no axis row.
  *Accept:* a render test asserts no heading pairs "OECD Handbook" with the indicator; a grep test
  asserts "Empirical Support" appears in no rendered heading or table label; a legacy-record fixture
  renders the notice and no essentiality axis row. *HB:* §3G; §4B
  *Deps:* H-06

- **[HB-15] `prompts.py` requires Python 3.12 while `pyproject.toml` declares 3.11** · P0 · S · 🔲 open
  *Problem:* `backend/assessment/prompts.py:1032` is a nested f-string containing an escape sequence
  in the inner expression. PEP 701 legalised this in Python 3.12; under 3.11 it raises
  `SyntaxError: f-string expression part cannot include a backslash` and `backend.assessment` fails to
  import, taking the entire backend with it. `pyproject.toml:13` declares
  `requires-python = ">=3.11"`. Verified by running `py_compile` under 3.11 (fails) and 3.12 (passes)
  and by a full suite run under 3.12.16. *Belongs to the reproducibility lane; recorded here because
  this lane's execution surfaced it.*
  *Change:* Either raise the floor to `>=3.12` or rewrite the line to avoid the nested escape
  (extract the dash-joined citation into a local before the f-string).
  *Accept:* a CI job compiles every module under the minimum declared interpreter and fails on any
  `SyntaxError`; `py_compile` over `backend/` is clean at the declared floor.

- **[HB-16] `tests/fixtures/aop/` is empty and 53 tests error** · P0 · S · 🔲 open
  *Problem:* A full `pytest tests/unit` run under Python 3.12 gives 865 passed, 2 failed, 53 errors.
  Every error is `FileNotFoundError: tests/fixtures/aop/two_ker_aop.xml`, raised from
  `tests/unit/test_aop_layer.py:79`. The directory exists and is not gitignored. The affected modules
  hold the acceptance tests for A-01 (the essentiality table with no confidence column), A-04 and
  A-09 (per-relationship adjacency export) and the authoring routes, so the §4B and adjacency
  alignment this report credits rests on reading the test source and not on seeing it pass.
  *Belongs to the AOP-layer lane.*
  *Change:* Commit the fixture.
  *Accept:* `pytest tests/unit` collects and runs with zero errors; the A-01 essentiality-column test
  and the A-04 adjacency tests execute and pass.

---

## 10. Remediation strategy

### 10.1 The single thing that most needs to change

**Fix the edition, then make the constants and the section strings assertable against it.** Every
critical finding in this report is downstream of one omission: nothing in Ponder says which Handbook
edition it is quoting. That omission produced a two-edition descriptor block (HB-02), a section
lettering scheme borrowed from an edition whose text is not used (§1.4), a version-less
`<handbook-version>` export (HB-05), and a `prompts.py` docstring that is false as written even
though every individual constant was checked against something real at some point. The remedy is
small and it unblocks H-07, H-23, HB-02, HB-03, HB-05, HB-10 and HB-11 at once.

### 10.2 Sequenced plan

**Gate A, before anything else is published. Claim honesty.** The defects here are that the system
says false things about its own standing, and they are all one-line to one-paragraph fixes.

| Order | Item | Effort | Why first |
|---|---|---|---|
| 1 | HB-15 | S | The tree does not import at its own declared Python floor. Nothing else can be tested at the floor until this is settled |
| 2 | HB-16 | S | 53 tests cannot run; the §4B and adjacency credit in this report is unverified until they do |
| 3 | HB-01 | S | Every exported report attributes the Handbook's rubric to a journal paper |
| 4 | H-19 | S | Same claim on the Docs page; do both in one pass, with HB-01's test covering `backend/synthesis/` |
| 5 | H-08 | S | The five fused citations, once the attribution sentence exists |
| 6 | HB-02 + HB-03 | M | The verbatim claim; needs the edition decision below |
| 7 | H-23 | S | Insert the recovered §4B fragment, quoted in §5.3 |

**Gate B, structural correctness. Sections, labels and orders.** All small, all testable, and HB-11
closes the class.

| Order | Item | Effort |
|---|---|---|
| 8 | H-01 residues (`topics.py:68,77,86` → `3D-i`/`3D-ii`/`3D-iii`) | S |
| 9 | H-02 (registry, six prompt sites, the "A.3.11" string, the 12-topic comment) | S |
| 10 | HB-06, HB-08 (§3H and the §3I sub-letters) | S |
| 11 | HB-07 (sex and life-stage order, the domain synthesis position) | S |
| 12 | H-06 + H-22 (the indicator's label, the `non_handbook` field copied from `aop_topics.py`, the accessor split, the About wording) | S |
| 13 | HB-11 (the section-string test that prevents all of the above from regressing) | S |
| 14 | HB-05 (`<handbook-version>` from the edition constant) | S |
| 15 | HB-14, plus `topics.py:10`'s Gemini reference | S |

**Gate C, the obligations the output currently conceals.** These change what a reader can see.

| Order | Item | Effort |
|---|---|---|
| 16 | H-13 + HB-12 (the five §3F elements with a satisfaction verdict each) | S |
| 17 | H-21 (render `other_evidence`, supersedes most of H-15) | S |
| 18 | H-16 + HB-13 (per-topic rationale and counts, with the Annex 1 fn 4 criterion) | S |
| 19 | H-03 (export the Table-3 record table in Table 3's columns and order) | M |
| 20 | H-04 (the three concordance subsections, after H-03 and H-22) | S |
| 21 | HB-10 (restore the §4C-ii clarification on the empirical axis) | S |
| 22 | H-09 (`descriptor_fit`, a fourth abstention kind) | S |
| 23 | H-14 (`allow_reviews` for the BP query) | S |

**Gate D, the export and the roll-up mode.** Larger, and dependent on the above.

| Order | Item | Effort |
|---|---|---|
| 24 | H-11 + H-20 (§3D-iv written, ingested author content preserved) | M |
| 25 | H-10 (life-stage vocabulary and export) | M |
| 26 | H-17, H-18 (the native-JSON detail-level and the OECD tier vocabulary) | S each |
| 27 | HB-04 (wire the roll-up mode end to end) | M |
| 28 | H-12 + H-24 (round-trip test and `docs/XSD_MAPPING.md`) | M |
| 29 | HB-09 (Table 5 and Table 4) | M |

### 10.3 Strategy options

#### Option set 1: which Handbook edition is normative

**Option 1A, adopt 2.8 throughout (recommended).**
*Cost:* edit three empirical cells to insert "prototypical", one quantitative cell to British
spelling, and accept that the §-letters must be carried as a separate, explicitly 2.6-derived
citation layer with a note that 2.8 drops them.
*Gives up:* the ability to cite a section letter and a page number from the same document. 2.8 is a
web rendering with no pagination, so every `*HB:* … p.nn` reference in the roadmap becomes
2.6-relative and must say so.
*Depends on:* nothing. 2.8 is reachable at `aopwiki.org/handbooks/6` and already linked from
`aopwiki_page.py:69`.
*Why recommended:* it is the current release (12 March 2026), it is the edition a reviewer will open,
it is the edition the product already links to, and the "prototypical stressor" wording it adds is a
substantive tightening of the empirical bar that Ponder should be applying.

**Option 1B, adopt 2.6 throughout.**
*Cost:* edit one applicability cell back to 2.6's wording, which means reintroducing the typo
"biologcially" to stay verbatim, or declaring a typo-correction normalisation.
*Gives up:* currency. Ponder would grade against a superseded edition while its own page template
links to the current one.
*Depends on:* nothing.
*Not recommended*, except as a stopgap if the empirical-cell change is judged to need a validation
run before it ships.

**Option 1C, dual-edition fixtures with per-constant declaration.**
*Cost:* highest. Two fixtures, a per-constant edition field, and a test matrix.
*Gives up:* simplicity; the maintenance surface doubles permanently.
*Depends on:* H-07's `_SOURCES` map.
*Worth it only if* the product must continue to serve assessments authored against both editions,
which is not currently a requirement. If it becomes one, 1C is the correct shape and 1A is a clean
step towards it, since `_SOURCES` would already carry the edition per constant.

#### Option set 2: how to make the verbatim claim checkable (H-07, HB-02)

**Option 2A, committed page fixtures plus a substring test (recommended).**
*Cost:* commit the relevant pages of the chosen edition as a text fixture (roughly 15 KB for Annex 1,
Annex 2, §3D, §4B and the §4C defining questions), plus `_SOURCES` and `_CONDENSED`.
*Gives up:* nothing material. The Handbook is published under terms that permit quoting for this
purpose, and Ponder already quotes the same cells into every prompt.
*Depends on:* the edition decision.
*Why recommended:* it is what the roadmap already asks for, it is the only mechanism that catches
drift in either direction, and this audit has demonstrated that the check finds real defects and can
be automated in under 100 lines.

**Option 2B, fetch the Handbook at test time.**
*Cost:* a network dependency in the test suite.
*Gives up:* offline and reproducible testing, and it breaks whenever AOP-Wiki changes its rendering.
*Depends on:* network access in CI.
*Not recommended.*

**Option 2C, assert only that each constant is unchanged since review (a checksum test).**
*Cost:* trivial.
*Gives up:* the thing that matters. A checksum catches an accidental edit and does not catch the
defect this audit found, which is that the constant never matched the source it names. The
2026-10-30 screening observed the same limitation about the existing substring assertions: they pin
the implementation and not the contract.
*Use as a supplement to 2A, never as a substitute.*

#### Option set 3: the Table-3 empirical table (H-03)

**Option 3A, export Table 3's seven columns in Table 3's order, with Ponder's extra fields appended
after Citation and visibly marked (recommended).**
*Cost:* one renderer function reused in `report.py` and `aopwiki_page.py`, plus a `<study-records>`
block in the vendor-specific XML.
*Gives up:* nothing; the data is already extracted with verified spans.
*Depends on:* nothing. The Console renderer (`StudyRecordTable.tsx`) is a working reference for the
field set.
*Why recommended:* a table published under Table 3's name should carry Table 3's columns, and the
Handbook's preference for benchmark doses is already satisfied by the extracted `up_dose`/`dn_dose`
fields.

**Option 3B, export Ponder's richer column set under a Ponder name.**
*Cost:* the same work, a different heading.
*Gives up:* the claim of Table-3 conformance, which is also the point of H-03.
*Reasonable fallback* if the team prefers not to assert Handbook table conformance at all, but then
the §3G-ii heading above it needs the same treatment.

**Option 3C, link to the Console view from the report.**
*Cost:* near zero.
*Gives up:* the exported document's self-sufficiency, which is the main thing an exported document is
for. An AOP developer taking a PDF to a coach cannot follow the link.
*Not recommended.*

#### Option set 4: the roll-up mode (HB-04)

**Option 4A, wire the mode end to end as the endpoint already describes it (recommended).**
*Cost:* a field on the run configuration and the record, an exporter branch, a renderer branch, one
test module.
*Gives up:* nothing. The indicator keeps being computed and is retained in the vendor-specific block,
so no information is lost in either mode.
*Depends on:* H-06 and H-22 for the label and the accessor split.
*Why recommended:* the design work, the documentation and the UI are already done and already
correct; what is missing is the wiring. Leaving a declared default that no artefact reflects is worse
than having no mode at all, because it tells a reader of the API something false about the system's
behaviour.

**Option 4B, remove the mode switch and keep only the explainer.**
*Cost:* smallest.
*Gives up:* the one feature in the system that lets a Handbook-faithful user get a Handbook-faithful
document. Given that the Handbook defines no combining rule, that capability is the strongest
fidelity claim Ponder could make.
*Choose this only if* Gate D cannot be reached before the first public version; it is honest, and it
is a real loss.

**Option 4C, make Handbook mode the only mode and drop the indicator.**
*Cost:* moderate, and it breaks the XSD obligation.
*Gives up:* the AOP-Wiki export, which requires a single value on
`key-event-relationship/weight-of-evidence/value`, and the at-a-glance views.
*Not recommended*; the indicator exists for a real schema reason and the renderers already describe
it correctly.

#### Option set 5: the §3F non-satisfaction statement (H-13, HB-12)

**Option 5A, an element-by-element verdict table in the Evidence Collection Strategy (recommended).**
*Cost:* one deterministic renderer addition, no model call.
*Gives up:* brevity; the section grows by roughly a paragraph and a five-row table.
*Depends on:* nothing.
*Why recommended:* §3F is the section where a Handbook-literate reader looks to decide how much the
assessment is worth, and an element-by-element verdict is both the most honest and the most useful
form. It is also the cheapest Class C mitigation available, and Class C obligations are the ones an
automated system can only ever satisfy by declaration.

**Option 5B, a single prose paragraph naming the deviations.**
*Cost:* lower.
*Gives up:* machine-checkability and the ability for a reader to see at a glance which of the five
elements were attempted. H-13's acceptance criterion already asks for specific strings, so the table
form costs little more.

---

## 11. Limits of this verification

Stated explicitly, because several conclusions above would be unsafe without these caveats.

**What the verbatim result does and does not establish.** The comparison was run against two
editions obtained on 2026-12-02: the 2.8 web rendering at `aopwiki.org/handbooks/6` and the PDF at
`aopwiki.org/handbooks/4/download`, which self-identifies as reflecting AOP-Wiki Release 2.6. The 2.8
text was extracted from HTML by tag stripping, and the 2.6 text by `pypdfium2`. Both extractions
introduce artefacts: the PDF carries injected line numbers and soft hyphens at line breaks, and the
HTML flattens table structure. The comparison therefore normalises Unicode, folds dashes and quotes,
collapses whitespace and lowercases before testing. **This means the result is reliable for word
content and unreliable for capitalisation, punctuation inside table cells, and any divergence that
consists only of whitespace.** Specifically: the added terminal full stops reported in §5.1 are
genuine, but a missing or extra comma inside a cell would not necessarily have been detected. A
committed fixture built from the authoritative PDF of the chosen edition, which HB-02 requires, is
the only way to make this exact.

**Handbook 2.7 was not obtained.** H-23 refers to Handbook 2.7, and the essentiality constants were
checked against 2.5 and 2.7 on 2026-12-01 per that item's status line. This audit used 2.8 and 2.6.
The recovered §4B Moderate fragment in §5.3 comes from 2.6 and matches 2.8's rendering of the same
bullet; whether 2.7 words it identically was not checked. Given that High and Low are
character-identical across 2.6 and 2.8, the risk is low, and it is not zero.

**`ENV/JM/MONO(2016)12` was not retrieved.** Two constants cite it: `prompts.py:885` cites
"ENV/JM/MONO(2016)12 pp.41-42" as the source of the four uncertainty classes, and
`essentiality.py`'s provenance names it among the sources checked. The class content was verified
against §3G-iii in both editions and is faithful; **the page numbers are unverified** and so is
whether the monograph's own numbering supports the "§3G-iii" form at all. One further string,
`prompts.py:922`'s "Handbook A.3.11", resolves to nothing in either edition and its source is
**unidentified**.

**Page numbers.** All page references in this report are 2.6-relative. Handbook 2.8 is a web document
with no pagination, so the roadmap's `*HB:* … p.nn` references cannot be checked against it at all,
and this report does not attempt to.

**The frontend was read, not exercised.** No build, no typecheck, no component test was run. The
claims in §4.4 about `WoeExplainer.tsx`, `EvaluationPanel.tsx`, `AboutPanel.tsx` and
`StudyRecordTable.tsx` are read from source. In particular, the conclusion in §5.7 that the roll-up
mode reaches no artefact rests on a `grep` for `rollup_mode`, `woe_mode` and `"handbook"` across
`backend/models/`, `backend/api/settings_mgr.py` and `backend/agent/` returning nothing, plus the
absence of any parameter in `priority_rollup`'s call site. A mode could in principle be threaded
through a path those greps missed; the finding should be confirmed by whoever implements HB-04.

**The suite run is not a clean baseline.** It required Python 3.12 (not the declared floor) and a
stub for `sentence_transformers`. The stub raises on use, so no test depending on an embedding model
can have passed silently, but it does mean the 865 passes are "the suite minus whatever would have
needed a real model". 53 tests did not run at all (HB-16), and they include the acceptance tests for
the §4B and adjacency behaviour this report credits as aligned. **That credit is therefore based on
reading the test source, not on observing it pass.**

**No pipeline was executed.** No model call, no Europe PMC query, no AOP-Wiki fetch beyond the two
Handbook documents, no database access. Every claim about what a run produces is read from the
renderers and the prompt builders, not observed in an output. In particular, the claim in §5.5 that
`other_evidence` is discarded is established by the absence of any reader in
`backend/synthesis/`, not by inspecting a produced report.

**What was deliberately not assessed at this depth.** §3J reference formatting against the OECD Style
Guide. The §1 AOP-description sections, which the AOP lane owns. The `prompt_registry` slot
documentation beyond the H-05 entry. `assessor.py` (124 597 bytes) and `topic_engine.py`
(70 185 bytes) were read only at their Handbook-citing lines. The `reviewers.py` second-read path and
its interaction with the descriptors was not examined.

**Where two readings are defensible.** On `modulating_factors` (HB-06): one reading is that the
section label should name the AOP-Wiki page section the topic renders into, which is §3H; the other
is that `handbook_section` is documentation of which *consideration* the topic serves, which §3I-iv
makes a true statement. Both are coherent. This report recommends the first because the field is
published to the frontend and the Docs page as a citation, and a citation that a reader cannot
resolve in the document is worse than a dependency expressed in `depends_on`, where it already is.
If the second reading is preferred, the field should be renamed from `handbook_section` to something
that does not read as a citation, and the same change would then be needed for the §3I prose topics.

---

## 12. One-page summary

| | |
|---|---|
| Handbook elements examined | 61 across §2I, §3C-§3J, §4A-§4F, Annex 1 and Annex 2 |
| Aligned | 24 |
| Partial | 9 |
| Divergent | 18 |
| Absent | 7 |
| Unverified / not assessed at this depth | 3 |
| Descriptor cells tested verbatim | 32 (19 in `prompts.py`, 13 in `essentiality.py`) |
| Exact against at least one edition | 24 |
| Exact against the edition the file declares | 20 of 32 |
| Existing items re-called | 24 (H-01 to H-24); 2 status changes, 1 item resolvable today |
| Corrections to the record | 27 |
| New items | 16 (HB-01 to HB-16), of which 2 belong to other lanes |

The system's Handbook scholarship is better than the roadmap gives it credit for in several places:
the §4B essentiality constants survive character-exact verification against two editions, the
uncertainty-class decomposition is a faithful reading of §3G-iii, the AOP registry gets the
non-Handbook flagging exactly right, the Annex 1 footnote 3 direct-against-indirect distinction is
implemented as a separate ungraded call, and `/woe/rollup-modes` is an unusually honest piece of
documentation served from the code that it documents. The problems are concentrated in three places:
the constants were checked against two different editions and the file claims one; the section
strings published to the UI are wrong or under-specified in nine of sixteen cases; and the exported
report tells every reader that the rubric is Becker's when the work of moving it to the Handbook's
has already been done. The first and third are claim-honesty defects and should be fixed before
anything is published. The second is thirteen lines of edit and one new test.
