# Uncertainty in KER and AOP assessment: what Ponder should identify and report

Prepared 2026-12-21 for the owner. Proposal for decision, not a change to the tool.

## 1. Summary and recommendation table

Ponder currently asks almost every KER topic for an `uncertainties` field and treats an empty field as a defect. The KER topic "Uncertainties and Inconsistencies" then rolls these up under the four classes the Users' Handbook names (empirical contradiction, gaps in biological understanding, experimental details explaining deviations, variables bounding concordance). The structure is sound. The weakness is the mandatory field. It forces text onto sections that make no claim about biology, and some of that text describes limits of the tool rather than uncertainty about the relationship. The literature (EFSA 2018, WHO/IPCS 2018, GRADE, the AOP confidence papers) agrees that uncertainty should be attached to the claim being made, expressed against its effect on the conclusion, and kept separate from errors in the assessment process. I recommend six uncertainty types, listed below, and recommend removing the obligation to report uncertainty on structural and administrative sections.

| Type | Level | Recommend |
|---|---|---|
| Empirical inconsistency and contradiction | KER | Adopt |
| Biological gaps in the mechanistic account | KER | Adopt |
| Indirectness (species, life stage, system, dose) | KER | Adopt |
| Study quality and risk of bias | KER | Adopt, as a count-based statement |
| Quantitative and dose/time imprecision | KER, KE | Adopt where a quantitative claim is made |
| Search coverage and assessment-process limits | Run | Adopt, reported separately from biology |
| Publication bias | KER | Defer (no reliable detection from held data) |
| Essentiality uncertainty | KE, AOP | Keep at AOP level only |

## 2. What Ponder reports today

Read from the `ponder-dev` worktree.

- `backend/assessment/topic_engine.py` module notes state that every prose or applicability topic emits a mandatory `uncertainties` field and that an empty one is a defect. When the model returns nothing, a fallback sentence is written.
- `backend/assessment/prompts.py` asks for `uncertainties` in the structural/functional account, the empirical topic, the modulating factors, the applicability topics, the quantitative sub-dimensions and the overall rating. The empirical prompt separates measurability constraints from biological uncertainty.
- `build_uncertainties_synthesis_prompt` fixes four classes (`UNCERTAINTY_CLASSES`), applies a "regulatory-impact filter", lists excluded low-impact items with reasons, and receives the dossier's limitations register and a statement of disconfirming search effort. An absence of contradicting evidence is reportable only against that effort.
- `topic_engine.py` excludes some topics from the roll-up (`_UNC_EXCLUDE`: the synthesis itself, evidence strategy, AOPs referencing, response-response, time scale, feedback loops).
- The "AOPs Referencing Relationship" topic (`aops_referencing`) writes a fixed uncertainty text, namely that the list is bounded by AOP-Wiki. The code comment itself says the topic makes no biological claim.
- `essentiality.py` gives one AOP-wide essentiality call with an uncertainties narrative and a data-derived floor text.
- `verdict_engine.py` joins the per-axis uncertainties of biological plausibility, empirical support and quantitative understanding into one overall text.

## 3. Typology

Sources: the OECD Handbook as quoted in Ponder's own prompts (section 3G-ii; I could not retrieve the PDF, see note below), Meek 2014, Becker 2015, EFSA 2018, GRADE, WHO/IPCS 2018.

**Evidence base**

| Type | Definition and source | Level | Detection from held data |
|---|---|---|---|
| Inconsistency | Studies disagree on direction or size. Named first in the Handbook list; also a GRADE domain (Guyatt 2011 series, GRADE 7) | KER | Counter-evidence statements already stored; count supporting versus contradicting statements per axis |
| Indirectness | Evidence comes from a different species, life stage, system or dose than the claim. GRADE domain (series 8); EFSA treats extrapolation as a named source | KER | Species, life stage and system fields on each statement against the KER's stated applicability |
| Risk of bias | Study design limits reliability. GRADE domain (GRADE 4, doi below); SYRCLE and ROBINS tools for animal and non-randomised designs (named by me from background knowledge, not retrieved) | KER | Study-type field (in vitro, in vivo, in silico); report the proportion by type, not a score per paper |
| Imprecision | Wide or unreported variability, few observations. GRADE domain (series 6); WHO/IPCS probabilistic approach | KER, KE | Only where numbers are extracted; otherwise report as "not characterised" |
| Publication bias | Missing negative studies. GRADE domain | KER | No dependable signal from a literature-search tool; defer |
| Study quality as reported by authors | Limitations stated in the papers | KER | The limitations register already held |

**Mechanistic**

| Type | Definition and source | Level | Detection |
|---|---|---|---|
| Biological gap | What is unknown about the structural or functional link. Handbook class 2; Meek 2014 and Becker 2015 (biological plausibility consideration) | KER | Strands marked not characterised in the narrative skeleton |
| Temporal and dose concordance | Doses and time points bound what concordance can show. Handbook class 4; Becker 2015 (empirical support: dose-response, temporality, incidence) | KER | Extracted doses and time points per study |
| Deviation explained by design | Assay sensitivity differences that account for apparent discordance. Handbook class 3 | KER | Rarely detectable automatically; keep as model-proposed with the cited statement |
| Modifying factors and life stage | Factors that change the relationship | KER | Modulating-factors topic output |
| Quantitative understanding | Whether the response can be predicted. Becker 2015; EFSA asks for expression in quantitative terms where achievable | KER | Quantitative sub-dimension ratings |
| Essentiality | Whether blocking a KE blocks downstream events. Becker 2015 | KE, AOP | Existing essentiality table |

**Assessment process** (report in a separate block; these describe the tool and run, not the biology)

| Type | Definition and source | Level | Detection |
|---|---|---|---|
| Search coverage | Which sources and queries were run, what full text was unavailable | Run | Search log and retrieval status |
| Extraction error | Statement not matching its source | Run | Span verification and citation guard already in place; report the verified fraction |
| Model and rater disagreement | Repeat or alternative model calls diverge | Run | Not stored today; requires repeated calls |
| Abstention | The tool declined to rate | KER, AOP | "Not Specified" outcomes |

EFSA's definition fits the scheme: uncertainty is any limitation in available knowledge that affects the range and probability of possible answers to the assessment question. The same guidance requires uncertainties to be reported against their effect on the conclusion, which supports the regulatory-impact filter Ponder already applies. EFSA also expects overall uncertainty to be expressed quantitatively where that is scientifically achievable. Ponder's L/M/H confidence call meets this only in an ordinal sense, and I would not add numeric probabilities. LLM-assisted synthesis adds its own sources: fabricated references (a 2024 JMIR comparison measured hallucination rates for general chatbots) and weak calibration in screening (2025 preprint, see references). Both support keeping process uncertainty explicit and separate.

Quantitative AOP work treats uncertainty as part of the model: Bayesian networks propagate uncertainty through KERs, and an OECD report on a deltamethrin AOP has separate sections on probabilistic treatment and on remaining sources (ENV/CBC/MONO(2022)24 Annex 2, seen as a search result only). Ponder does not build models, so it needs only to report whether a KER supplies quantitative inputs and how imprecise they are.

## 4. Which KER sections need an uncertainty statement

| Section | Needs one? | Reason |
|---|---|---|
| Biological plausibility, empirical support, quantitative understanding (WoE) | Yes | Each makes a causal claim with a confidence call |
| Uncertainties and Inconsistencies | It is the summary | Rolls up the above; keep the four classes and the impact filter |
| Domain of applicability (taxon, sex, life stage) | Yes, as indirectness | Gaps limit extrapolation |
| Modulating factors | Yes | Unknown modifiers bound the claim |
| Response-response relationship, time scale, feedback loops | Only where data exist | Otherwise state "not characterised"; no filler text |
| KER description | No | Narrative summary; uncertainty sits in the sections it draws on |
| AOPs referencing relationship | No | A lookup of AOP-Wiki records. The current text describes the wiki's coverage, which is a process limit and belongs in the run statement |
| Evidence collection strategy | No | Describes what was done; its limits belong to search coverage |
| Overall KER WoE | One dominant residual item | The final call needs the main reason for any downgrade, not a list |
| References, identifiers, administrative fields | No | No claim is made |

## 5. Proposed minimal set (for the owner's decision)

1. Empirical inconsistency and contradiction, with an explicit "none found" tied to the disconfirming search effort.
2. Biological gaps, as strands marked not characterised.
3. Indirectness against the KER's stated applicability.
4. Study quality, reported as the author-stated limitations plus the proportion of evidence by study type.
5. Quantitative imprecision, shown only where numbers were extracted.
6. Assessment-process limits (search coverage, unavailable full text, extraction verification, abstentions) in a separate block.

Essentiality uncertainty stays on the AOP-level essentiality call. Publication bias and rater disagreement are deferred until the tool holds data that can support them. The change in practice would be to drop the mandatory `uncertainties` field from structural and administrative topics and to move the AOP-Wiki coverage caveat into the run statement.

Verification note: I could not retrieve the Handbook PDF (OECD server returned 403), so the four-class wording is taken from Ponder's own prompt text, which cites section 3G-ii. WHO/IPCS content was seen only as catalogue information. Please check both against the originals before citing.

## 6. References (each identifier was seen in a retrieved result)

- EFSA Scientific Committee. Guidance on uncertainty analysis in scientific assessments. EFSA J 2018;16(1):5123. doi:10.2903/j.efsa.2018.5123. Companion: The principles and methods behind EFSA's guidance, doi:10.2903/j.efsa.2018.5122.
- WHO/IPCS. Guidance document on evaluating and expressing uncertainty in hazard characterization, 2nd ed. Geneva: WHO; 2018. ISBN 9789241513548 (https://www.who.int/publications/i/item/9789241513548). No DOI seen.
- OECD. Users' Handbook supplement to the Guidance Document for developing and assessing AOPs. ENV/JM/MONO(2016)12 (later edited as the AOP Developers' Handbook). Text not retrieved.
- Meek ME, et al. Mode of action human relevance (species concordance) framework: evolution of the Bradford Hill considerations and comparative analysis of weight of evidence. J Appl Toxicol 2014;34:595-606. doi:10.1002/jat.2984. PMID 24777878.
- Meek ME, et al. New developments in the evolution and application of the WHO/IPCS framework on mode of action/species concordance analysis. J Appl Toxicol 2014;34:1-18. doi:10.1002/jat.2949. PMID 24166207.
- Becker RA, et al. Increasing scientific confidence in adverse outcome pathways: application of tailored Bradford-Hill considerations for evaluating weight of evidence. Regul Toxicol Pharmacol 2015;72:514-537. doi:10.1016/j.yrtph.2015.04.004.
- Villeneuve DL, et al. Adverse outcome pathway development II: best practices. Toxicol Sci 2014;142:321-330. doi:10.1093/toxsci/kfu200. (Weight-of-evidence section not retrieved; cited for the Hill-consideration pointer only.)
- Guyatt GH, et al. GRADE guidelines 4: rating the quality of evidence, study limitations (risk of bias). J Clin Epidemiol 2011;64:407-415. doi:10.1016/j.jclinepi.2010.07.017. Series introduction: PMID 21195583. GRADE 6, 7 and 8 (imprecision, inconsistency, indirectness) were named in a search result; I did not retrieve their identifiers.
- Quantitative adverse outcome pathway (qAOP) models for toxicity prediction. Arch Toxicol 2020;94(5). doi:10.1007/s00204-020-02774-7. PMID 32424443. (Authors not retrieved.)
- Bayesian regression and Bayesian network quantification of an AOP network. Integr Environ Assess Manag 2020. PMC7820971 (title and authors as returned by search, not verified).
- OECD. Deltamethrin developmental neurotoxicity AOP monograph, ENV/CBC/MONO(2022)24, Annex 2. Seen as a search result only.
- Hallucination rates and reference accuracy of ChatGPT and Bard for systematic reviews: comparative analysis. J Med Internet Res 2024;26:e53164. doi:10.2196/53164. PMID 38776130. (Authors not retrieved.)
- Generative AI use in evidence synthesis: a systematic review. Res Synth Methods 2025 (Cambridge Core record S175928792500016X). DOI not seen.
- 2025 preprint on LLM abstract-screening calibration, arXiv 2512.20022. Details not verified.
- SYRCLE and ROBINS tools: named from background knowledge, not retrieved.
