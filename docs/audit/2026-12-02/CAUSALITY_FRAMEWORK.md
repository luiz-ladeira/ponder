# Formal causal assessment of Key Event Relationships in Ponder
> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.

**Lane:** causal framework (`CA`) of the Ponder full-scope audit
**Date:** 2026-12-02
**Repository state:** `/home/ladeira/Ponder`, working tree as read on 2026-12-02, far ahead of git HEAD `ba415d1`. Every line number below is the line in the tree as it reads today.
**Roadmap under audit:** `ROADMAP_2026-12-01.md`, 2234 lines, topic 7 at lines 680-741.

---

## 0. The question, answered first

The owner's question is whether Ponder's output can be called a causality assessment in any formal
sense, or whether it is a structured evidence summary with an ordinal confidence label.

**It is the latter, and it is a good one of those.** A Ponder KER verdict is a span-grounded,
retrieval-audited, provenance-carrying summary of what a bounded slice of the Open Access literature
documents about an asserted upstream-to-downstream relationship, labelled with an ordinal that
describes the *state of that documentation*. It is not an estimate of a causal effect, it contains
no causal contrast, it names no identifying assumptions, it commits to no graph over which such
assumptions could be stated, and it has no inferential step in which evidence is combined under a
stated model. Nothing in the codebase computes, approximates or bounds a causal quantity.

That is not a defect of execution. The Handbook descriptors the engine applies are themselves
descriptors of documentation extent, not of effect size. Annex 1's High cell for biological
plausibility turns on "extensive understanding" and "broad acceptance"; the empirical cell turns on
how many studies show dependent change under how many stressors. An instrument faithful to those
descriptors is faithfully measuring the literature, and Ponder is unusually disciplined about saying
so (`backend/assessment/verdict_engine.py:1-44`; the no-numeric-aggregation statement at
`backend/api/app.py:1447-1450`).

The honest position is therefore: **Ponder is a certainty-of-evidence instrument that has not yet
said what the evidence is certain *about*.** The missing object is not a Bayesian network and it is
not do-calculus. It is the estimand: the contrast the KER asserts, written down, with its
applicability domain and its intervention, so that "Moderate" has a referent. Everything else in
this report follows from that gap.

Two further answers, given directly because the task asks for them:

- **Do-calculus is the wrong instrument for this problem and implementing it would make the output
  worse.** Section 6.1 gives three independent reasons. The short form: do-calculus answers whether a
  causal quantity is *identifiable* from a joint distribution given an assumed graph. Ponder has
  neither the joint distribution nor a defensible claim to the graph, and the graph it would use is
  the AOP itself, which is the very thing under assessment. Identification over an assumed-true
  diagram is a circularity, not an assessment.
- **A Bayesian network is right for a small future subset and wrong as a headline.** The published
  AOP Bayesian networks (Jaworska et al. 2015; Burgoon et al. 2020; Moe et al. 2021; Spinu et al.
  2022) are parameterised from datasets, not from sentences. Ponder holds sentences. Section 6.2 and
  the phased design in Section 7 place the Bayesian layer where its inputs can exist.

What *is* worth building is set out in Section 7: a claim layer that writes the estimand, a
structure layer that makes the confounding problem specific to each KER explicit, a grading layer
that decomposes the ordinal into auditable domains, a refutation pole, and an AOP-level propagation
rule that refuses a single number for a stated reason.

---

## 1. Scope and method: what I ran and what I read

### 1.1 What I executed

| Action | Command / target | Result |
|---|---|---|
| Full backend unit suite | `python -m pytest tests/unit -p no:cacheprovider -q`, Python 3.12.x, dedicated conda env | **865 passed, 2 failed, 53 errors** in 269 s |
| Causal-validity modules specifically | `test_verdict_engine.py` (47 tests), `test_counter_obligation.py` (7), `test_concordance.py` (10), `test_quantitative_object.py` (12), `test_statement_selection.py` (11), `test_rating_prompts.py` (10) | **all passed** |
| Causal-vocabulary census | `grep -rIin` over `backend/` and `frontend/src`, excluding `__pycache__` | reported in §3 |
| Bradford Hill census | `grep -rIno` repo-wide, excluding `.venv-agent/`, `node_modules/`, `data/`, `__pycache__` | reported in §5 |
| Literature grounding | PubMed via connector: 50 queries, 34 records fetched with PMID, DOI, journal and year | reported in §11 |

**This is the first executed run of the Ponder backend suite in the audit record.** The 2026-10-30
screening recorded that it could not run, because the project virtualenv's interpreter symlinks
outside the granted paths (`.venv/bin/python -> /home/ladeira/.local/share/uv/python/cpython-3.12-linux-x86_64-gnu/bin/python3.12`).
I got a suite running by building a separate Python 3.12 environment and installing the declared
dependencies into it.

Two deviations were required, and are declared here instead of being buried:

1. **`sentence_transformers` was stubbed.** The real package is not installable in this sandbox
   within a reasonable budget (it pulls a full torch stack). `backend/retrieval/passage_store.py:15`
   imports `SentenceTransformer` at module scope, and the whole `backend.assessment` package depends
   on that import transitively, so no test can collect without it. The class is constructed lazily at
   `passage_store.py:58`, which no unit test reaches. I supplied a module whose constructor raises,
   so any test that *did* reach the embedding path would fail loudly instead of passing silently.
   Nothing in the embedding or hybrid-ranking path is covered by my run.
2. **The repository is read-only to the sandbox**, so one test failed for that reason alone (see
   §1.2).

### 1.2 What the suite run actually shows

- **53 errors and 1 failure have a single cause: `tests/fixtures/aop/` is an empty directory.** Every
  one of the 53 errors is `FileNotFoundError` on `tests/fixtures/aop/two_ker_aop.xml`
  (`backend/ingestion/aopwiki.py:138`), and the failure
  `test_a_missing_adjacency_raises_a_named_error` is the same thing on
  `missing_adjacency_aop.xml` (`tests/unit/test_aop_layer.py:351`). The affected modules are
  `test_aop_authoring.py` (24), `test_aop_layer.py` (22) and `test_aop_cancellation.py` (8). **The
  entire AOP-layer test module is unexecutable in the working tree.** This matters to my lane
  because the AOP layer is where any causal propagation across chained KERs would live, and it is
  currently the least verifiable part of the system.
- **The second failure is an artefact of the read-only mount**, not a defect:
  `test_gated_generate_passes_through_and_counts_tokens` fails because the token ledger could not be
  written (`backend.llm_concurrency:424 "Token ledger write failed (attempt to write a readonly
  database); call proceeds unmetered."`). On a writable checkout this test would pass.
- **Every test in my lane passed.** The verdict engine, the counter-evidence obligation, the
  concordance unit, the quantitative-object detector, statement selection and the rating prompts are
  all behaving as their tests assert. The findings in this report are not about broken code. They
  are about what the code, working correctly, is and is not claiming.

### 1.3 A blocking fact outside my lane that I hit while running

`pyproject.toml:13` declares `requires-python = ">=3.11"`. The tree does not run on 3.11:
`backend/assessment/prompts.py:1032` contains a nested f-string with a backslash escape inside the
replacement field (`f"## PAPER {pmcid}{f' \u2014 {citation}' if citation else ''} ..."`), which is
PEP 701 syntax accepted only from Python 3.12. On 3.11 the module raises
`SyntaxError: f-string expression part cannot include a backslash` at import, and the entire
assessment package is unimportable. The project's own venv is 3.12
(`.venv/pyvenv.cfg: version_info = 3.12`), so this is a declaration error, not a runtime one, but it
means the declared support floor is false and a 3.11 install fails at first import. Handed to the
reproducibility lane; recorded here because it is the reason the first suite attempt died.

### 1.4 What I read but did not run

Topic 7 of `ROADMAP_2026-12-01.md` in full (lines 680-741), the V-prefixed items outside topic 7
(V-04 at line 656, V-08 at 1251, V-11 at 635), R-22 (line 701), Appendix D's corrections affecting
V-01/V-03/V-06 (lines 2077-2085), and the following source files read in substance, not by
grep alone: `backend/assessment/verdict_engine.py` (1663 lines), `rating_vote.py` (138),
`statement_selection.py` (199), `topics.py` (291), `quantitative_object.py` (196),
`domain_scope.py` (the Handbook counting unit), `essentiality.py` (516, header and rubric),
`evidence_anchors.py` (header), `bio_levels.py` (header and ladder), `assessor.py` (query building,
the gather loop and the counter obligation), `backend/models/evaluation.py` (the record models),
`backend/models/aop.py` (topology), `backend/agent/aop_orchestrator.py` and `aop_synthesis.py`,
`backend/api/app.py` (the methodology and references sections), `backend/synthesis/report.py`
(the roll-up prose and methodology note).

**Not assessed at this depth:** the 1635-line prompt library was read by targeted section, not
line by line; the frontend's rendering of ratings was read only where the audit trail required
it; `topic_engine.py` (1402 lines) was read for the uncertainties classes only; the live DuckDB
store was not opened at all; no stored evaluation record was re-scored.

### 1.5 Standing instruction for this lane

Established centrally and confirmed by my own census in §3: formal causal-inference vocabulary
appears zero times in the roadmap and zero times in the codebase. **There is therefore almost
nothing to verify on the causal-framework axis, and most of this lane is design.** Sections 2 to 5
establish what exists; Section 6 onwards is proposal. Where a section is proposal, it says so.

---

## 2. Inventory: the objects a causal layer would have to be built from

A formal framework is only as good as the objects it can consume. This is what Ponder actually
holds per KER, which is the binding constraint on every option in Section 6.

| Object | Where | What it is | Causal content |
|---|---|---|---|
| `GroundedStatement` | `backend/models/evaluation.py:64-140` | one claim, one verbatim span (`pmcid + paragraph_index + char_start + char_end`), an axis key, a polarity `supports: bool`, an LLM-assigned `study_type`, provenance (`origin`, `reused_from_ker_id`, `mechanism_similarity`, `bank_validation_status`), a human-review `status` | **A proposition in natural language with a polarity.** Not a measurement, not an effect, not a parameter. |
| `StudyEvidenceRecord` | `backend/models/evaluation.py`, `StudyEvidenceRecord` | per study and group: `species`, `sex`, `life_stage`, `stressor`, `up_arm`/`dn_arm`, `same_experiment`, `up_effect`/`up_dose`/`up_time`/`up_incidence` and the downstream equivalents, each with its own span, plus `domain_scope` in-domain/out-of-domain/undetermined | **The only semi-quantitative object in the system, and the one a formal layer can actually use.** It is an arm-matched pair of observations on the two key events. |
| `QuantitativeObject` | `backend/assessment/quantitative_object.py:1-196` | deterministic detector for an equation or fitted model, a named point estimate with units (BMD, EC/IC, NOAEL, slope factor), or a lag measured from a time course; plus a `direction_only_count` | **A gate, not a parameter.** It answers "is there anything in this literature a quantitative model could be fitted to". |
| Retrieval log | `backend/assessment/verdict_engine.py:554-590` (`_axis_effort`) | per axis: `queries_issued`, `counter_queries_issued`, `n_admissible`, `n_accepted`, `n_distinct_sources` | **The sampling-frame record.** This is the object that makes "no evidence found" interpretable. |
| KE graph | `backend/models/aop.py:279-282, 435-457` | `KerLink` with `upstream_ke_id`, `downstream_ke_id`, mandatory `adjacency` (adjacent / non-adjacent), ordered as the AOP lists them | **The asserted DAG.** Directed, acyclic in practice, authored by the AOP's authors. Ponder already holds it. |
| Organisation ladder | `backend/assessment/bio_levels.py:29-40` | the XSD's 12-rung level enumeration, a `LEVEL_INDEX`, and `WIDE_SPAN_THRESHOLD = 2` | **A measure of inferential distance across one edge.** Explicitly advisory and never gates a rating. |
| `by_group` concordance rows | `verdict_engine.py` extra payload, set in `_resolve_rated_topic` | per species, sex and life stage, the dose, temporal and incidence concordance patterns | **The within-KER consistency evidence**, which is what a GRADE-style inconsistency domain would consume. |

Two observations that govern Section 6:

1. **Ponder has structure and it has propositions. It does not have a distribution.** There is no
   joint density over key-event states, no individual-level data, no pooled effect, not even an
   effect direction expressed as a number. Every framework that requires estimation is therefore out
   on the data axis before any other consideration.
2. **`StudyEvidenceRecord` is more than the rest of the system uses it for.** It carries arm-matched
   upstream and downstream observations with doses, times and incidences, each span-verified, plus a
   `same_experiment` flag that records whether the two measurements can even be placed in the same
   experimental arm. The only consumer today is a count:
   `domain_scope.handbook_empirical_counts()` returns
   `stressors_dependent_change_both_in_domain`, and `ordinal_cross_check()`
   (`verdict_engine.py:402-443`) publishes that count under `__n_stressors__` with no grade derived
   from it. That is a defensible restraint about grading, and it is also the richest unexploited
   object in the system. Section 7.3 uses it.

---

## 3. The causal-vocabulary census, run independently

The central brief states that formal causal-inference vocabulary appears zero times in the roadmap
and the codebase. I re-ran the census instead of inheriting it, because everything in Section 6 rests
on it. Counts are case-insensitive over `backend/` and `frontend/src`, excluding `__pycache__`.

| Term | Code hits | Roadmap hits | Reading |
|---|---|---|---|
| do-calculus, do-operator | 0 | 0 | absent |
| structural causal model | 0 | 0 | absent |
| counterfactual | 0 | 0 | absent |
| potential outcome | 0 | 0 | absent |
| back-door, backdoor | 0 | 0 | absent |
| identifiab* | 1 | 1 | **both false positives**: `citation_guard.py:12` ("largest identifiable group of unmatched ones"); roadmap line 1464 is GDPR Article 35(3) |
| Bayesian network | 0 | 0 | absent |
| directed acyclic, DAG | 0 | 0 | absent |
| confound*, collider | 0 | 0 | absent |
| mediation, instrumental variable | 0 | 0 | absent |
| triangulat* | 0 | 0 | absent |
| estimand | 0 | **3** | all three are R-22 and gate G4 (roadmap lines 193, 296, 701) |
| GRADE (word-bounded) | 3 | 11 | **all three code hits are a frontend colour map**, `frontend/src/components/AopChain.tsx:53` and `:133`, a `Record<string, {fg, bg}>` named `GRADE`. The framework is absent from code. Roadmap hits were not individually checked. |
| risk of bias | 6 | 2 | **all six are the dead rubric and its disclaimers**: `verdict_engine.py:118-120` (the withdrawn `EVIDENCE_CONFIDENCE_RUBRIC`), `models/evaluation.py:306`, `app.py:1722`, `EvaluationPanel.tsx:812`. No risk-of-bias assessment exists. |

**Confirmed, with one correction of emphasis.** The word "estimand" does appear in the roadmap three
times, but it is doing no technical work. R-22 is titled "State the estimand: an 'Evidence base and
its limits' block", and its entire `*Change:*` clause (roadmap lines 702-705) is retrieval
bookkeeping: Europe PMC hit counts per query arm, records surviving the filter, full texts
retrieved, papers yielding a statement, bank-reused statements as a separate inflow, the forgone
Open Access fraction, and a relabel of the PRISMA "screened" row. Every one of those is a property
of the *sample*. None of them is a causal contrast. **R-22 states the sampling frame and calls it
the estimand.** That is a terminological error with a substantive consequence, and it is the single
most important correction in this report (correction C1 in §10; new item CA-01 in §12).

The distinction matters because the two things answer different objections. The sampling frame
answers "over what literature does this rating range". The estimand answers "what proposition is
this rating a rating of". Ponder has a partial answer to the first and no answer at all to the
second.

---

## 4. How a causal claim is formed today, with locators

### 4.1 The chain

1. **Query construction.** `build_search_query_prompt` (`assessor.py:73-112`) has exactly two steps:
   mechanism extraction at `:89` and query generation at `:98`, whose instruction is to retrieve
   "the most relevant mechanistic literature for the DIRECT causal link" (`:100`). The fallback query
   at `:140` is `f"{upstream_title} {downstream_title} key event relationship causality"`.
   **The corpus is selected for relevance to the asserted link, by an instruction phrased in
   confirmatory terms, before any axis is rated.** This is V-02, open.
2. **Corpus assembly and extraction.** Open Access full texts are fetched, chunked, and read one
   paper per call; statements are proposed with a verbatim span and verified in four tiers.
   `consideration_key` assigns each to one of three rated axes.
3. **Admission and selection.** Admission is a span property. Selection is a prompt-budget decision,
   run once over the whole admitted set in a deterministic order (paper relevance rank, then
   paragraph index, then span start, then statement id): `statement_selection.py:140-181, 196-261`.
   Bank-reused statements sort after every retrieved paper (`:199-207`).
4. **Per-axis rating.** `_resolve_rated_topic` (`verdict_engine.py:618`) builds a context of selected
   supporting and counter statements, then issues an LLM call that is given the Handbook descriptors
   verbatim and asked for one of High / Moderate / Low / Not Specified. Biological plausibility runs
   k = 3 and takes the ordinal median with agreement and spread published
   (`verdict_engine.py:672, 1345-1379`; `rating_vote.py:101-138`, adjacent ties resolve downward).
   Empirical support and quantitative understanding are single calls.
5. **The evidence gate.** `if not supporting_ids:` (`verdict_engine.py:631`) forces Not Specified
   with `abstention_kind="no_evidence"` **regardless of how many counter statements exist**; the
   counter ids are carried through at `:651` and `:660` without changing the state.
6. **An independent appraisal.** `_appraise_axis` (`verdict_engine.py:1100-1175`) issues a separate,
   deliberately non-grading call that returns `evidence_character` in
   {direct, indirect, mixed, none}, a reasoning string, a `what_would_strengthen_it` string and a
   `counts_caveat`. The design note at `:1101-1108` is correct and worth keeping: a characterisation
   written by the call that chose the rating is a justification of that rating.
7. **The roll-up.** `priority_rollup` (`verdict_engine.py:507-550`) applies a 3x3 literal
   `_WOE_MATRIX` (`:465-483`) over biological plausibility (rows) and empirical support (columns),
   then four guardrails: BP Not Specified abstains the indicator; empirical Not Specified abstains
   the indicator (guardrail 1b, `:535-540`); a bare `assert` that no High arises without High BP and
   at least Moderate empirical (`:545-547`); a one-level downgrade on
   `genuine_unexplained_inconsistency` (`:548-549`). Quantitative understanding is not an input.
8. **Narrative and export.** The overall narrative, the uncertainties block, the Markdown and HTML
   reports and the AOP-Wiki page block.

### 4.2 What a Ponder KER verdict currently amounts to

> A Ponder KER verdict is a pair of ordinal labels drawn from the OECD Handbook's Annex 1 descriptor
> tables, one for biological plausibility and one for empirical support, each assigned by a language
> model reasoning over a cap-bounded, deterministically selected subset of span-verified
> propositions extracted from a relevance-ranked slice of the Open Access full-text literature that
> was retrieved by a query built to find the asserted link; combined through a fixed 3x3 lookup
> table into a single ordinal that the system itself labels a convenience and not a Handbook
> element. The label therefore reports the extent and internal consistency of the retrieved
> *documentation* of the relationship, within a sampling frame the run records. It is not a
> statement about the magnitude, the sign, the probability or the identifiability of any causal
> effect; no contrast is defined, no intervention is specified, no alternative explanation is
> enumerated or excluded, no assumption is stated under which the label would license a causal
> conclusion, and nothing in the pipeline distinguishes evidence that the upstream event *causes*
> the downstream event from evidence that the two merely move together under a common stressor.

That last clause is the one that matters most, and §7.2 is about it.

### 4.3 Three structural properties that are right and should be protected

A design report that lists only gaps misrepresents the system. These are correct decisions and any
proposal must preserve them:

- **The rating is never backfilled from a count.** `_parse_rating` (`verdict_engine.py:1618-1627`)
  abstains to Not Specified when the call returns nothing parseable, and the docstring states why.
  `ordinal_cross_check` returns the count alone under `__n_stressors__` and explicitly refuses to
  derive a grade, because the Handbook names quantities ("a wide range", "a small number") without
  thresholds (`:402-443`). This is the correct reading of an ordinal rubric.
- **Abstention beats interpolation.** Guardrail 1b abstains the whole indicator on any empirical Not
  Specified, with a comment (`:445-454`) explaining the deliberate departure from Becker et al.
  2015's KER7 case: Becker's experts knew the literature carried no empirical data, whereas an
  automated run cannot distinguish "the literature reports none" from "this run retrieved none".
  That is a genuinely sophisticated epistemic distinction and it is implemented.
- **The disconfirming-search obligation is an effort measure, not a finding measure.**
  `_counter_done` (`assessor.py:620`) is discharged by *spending* the per-axis budget
  (`_COUNTER_QUERY_BUDGET = 2`, `:58`), explicitly not by finding counter-evidence, and the
  docstring records that an earlier find-based arm was the bug. This is exactly the right shape:
  it makes "no counter-evidence found" interpretable.

---

## 5. Bradford Hill in Ponder: what is implemented and whether it matches the modern reading

### 5.1 The census

Repo-wide, excluding `.venv-agent/`, `node_modules/`, `data/`, `__pycache__` and `test_runs/`:

- **"Bradford": 11 occurrences in source.** `backend/api/app.py` 8, `backend/assessment/assessor.py`
  1, `backend/synthesis/report.py` 1, `frontend/src/components/legacy/AboutPanel.v0.2.0.tsx` 1.
  (Plus `CHANGELOG.md` 3, `README.md` 1, `docs/` 5, `notes.md` 2,
  `ponder_methodology_bundle.md` 2, one test.)
- **"Hill" word-bounded: 14 occurrences in source**, of which **two are the Hill equation and not the
  man**: `quantitative_object.py:53` (the fitted-model regex) and `topics.py:169` (the empirical
  retrieval query hint, `"Hill equation" OR "slope factor" OR NOAEL OR LOAEL`). The remaining 12 are
  `app.py` 9, `assessor.py` 1, `report.py` 1, legacy frontend 1.

My counts differ slightly from the brief's 11 and 26 because of scope; the brief presumably included
`docs/`, `README.md`, `CHANGELOG.md` and the tests. The substantive reading is the same and is
reported below.

**Zero occurrences in the roadmap.** `grep -ci bradford ROADMAP_2026-12-01.md` returns 0. The
roadmap never names the framework the application says it implements.

### 5.2 What the occurrences are doing

They are **branding, not implementation**. Every one of the 11 "Bradford" hits is in a user-facing
or docstring string:

- `app.py:1371` page subtitle "OECD Bradford Hill helper";
- `app.py:1381-1384` the overview paragraph: Ponder "automates the OECD Bradford Hill
  Weight-of-Evidence (WoE) assessment" and "assigns qualitative ratings to the three OECD tailored
  Bradford Hill considerations";
- `app.py:1447` the no-numeric-aggregation statement;
- `app.py:2011-2020` the reference list (Becker 2015, Phillips & Goodman 2004, Hill 1965);
- `app.py:2497` an HTML heading "OECD Tailored Bradford Hill Assessment";
- `app.py:2541` and `report.py:571`, the methodology note: "produced by the OECD Bradford Hill
  helper";
- `assessor.py:5`, a docstring: "No numeric scoring; no original Bradford Hill phase."

There is no Bradford Hill *code*: no consideration list, no per-viewpoint evaluation, no tally.
I checked the stored assessment records under `test_runs/` and the string "Hill" appears there only
as an author surname and as the Hill coefficient in quantitative-understanding prose. **The
published assessment text does not invoke the framework**, which is the right outcome and worth
recording as a positive.

### 5.3 Does the implementation match the Bradford Hill considerations as understood today

Two different things are being conflated by the branding, and they should be separated.

**(a) Hill's 1965 viewpoints.** Hill set out nine viewpoints (strength, consistency, specificity,
temporality, biological gradient, plausibility, coherence, experiment, analogy) and stated in the
same lecture that none can be required and none can be a *sine qua non*; they are aids to judgement
about whether there is "any other way of explaining the set of facts before us"
(Hill 1965, Proc R Soc Med 58:295-300, doi:10.1177/003591576505800503). Phillips and Goodman 2004
argue that the lesson most often missed is precisely that these are not criteria
(doi:10.1186/1742-5573-1-3, cited by the app at `app.py:2017`). The modern readings reach the same
place from different directions: Fedak et al. 2015 restate the viewpoints for molecular
epidemiology and explicitly reject checklist use (doi:10.1186/s12982-015-0037-4); Ioannidis 2016
revisits them for the exposure-wide era (doi:10.1002/sim.6825).

Against that list, Ponder's three rated axes map as follows. Of the nine viewpoints, **plausibility
and coherence** sit inside biological plausibility; **temporality and biological gradient** sit
inside empirical support (the Handbook's temporal, dose and incidence concordance, implemented as
`StudyEvidenceRecord.temporal_concordance` / `dose_concordance` / `incidence_concordance`);
**consistency** is partially present as the `by_group` rows across species, sex and life stage;
**experiment** is essentiality, which Ponder correctly moved to the AOP level
(`essentiality.py:1-24`, citing Handbook §4B and Annex 1 footnote 5); and **strength, specificity
and analogy are not assessed at all**. There is no field anywhere in which a retrieved effect
magnitude, an exposure-specificity argument or an argument from an analogous pathway is recorded.
That is defensible for strength (magnitudes are not extracted) and for analogy (not a Handbook
element), but it means "Bradford Hill" overstates coverage.

**Ponder's refusal to tally is the one thing it gets exactly right about Hill**, and it should keep
saying so. `app.py:1447-1450` cites Becker 2015's deferral of multi-criteria decision analysis and
Collier 2003's warning against treating ordinals as cardinal, and the verdict engine has no formula.
Hill's own point was that the considerations are not additive.

**(b) The OECD tailored Bradford Hill considerations.** These are a different and much narrower
object: Becker et al. 2015 (Regul Toxicol Pharmacol 72:514-537,
doi:10.1016/j.yrtph.2015.04.004) tailored the viewpoints for AOP weight of evidence down to
**three** considerations: biological plausibility, essentiality and empirical support. The OECD
Handbook's Annex 1 carries them as three rated rows. The IPCS mode-of-action and human-relevance
framework (Meek et al. 2014, doi:10.1002/jat.2949 and doi:10.1002/jat.2984) is the parallel
regulatory lineage and uses the same tailored set.

Here is a concrete defect. **`app.py:1384` says Ponder "assigns qualitative ratings to the three
OECD tailored Bradford Hill considerations". It does not.** It rates biological plausibility and
empirical support, which are two of the three, and substitutes **quantitative understanding**, which
is a Handbook §3I / Annex 2 element and **not a tailored Bradford Hill consideration at all**. The
third tailored consideration, essentiality, is assessed in a separate AOP-level module
(`essentiality.py`) that the sentence does not mention. The code itself is correct about this; the
verdict engine's header states plainly that "Essentiality has been removed from KER scope (Handbook
§4B)" and that quantitative understanding is "explicitly labelled a non-Handbook convenience"
(`verdict_engine.py:13-18`). The public claim has not followed the code. This is correction C4 in §10, and new item CA-10 in §12.

### 5.4 One vestige

`backend/models/evaluation.py`, the `GroundedStatement.consideration_key` field comment, still gives
`"bh_temporality"` as an example key alongside `"tbh_biological_plausibility"`. `bh_` is the prefix
of the removed original-Hill phase (the one `assessor.py:5` says does not exist). It is a comment,
not live configuration, and `_LEGACY_KEY_MAP` (`verdict_engine.py:98-103`) does not contain it, so
nothing breaks. It is worth deleting, because an auditor reading the model will conclude a
per-viewpoint phase once existed and may still be reachable.

---

## 6. Candidate formal frameworks, assessed against the evidence Ponder holds

Each framework is judged on four questions and given a verdict. The four questions are: what it
formally requires; what Ponder could supply; what it would yield; and what it would mislead about.
The verdicts are **Feasible now**, **Feasible later** (needs an object the project is building),
**Not feasible** (needs data Ponder will never have), and **Harmful** (implementable in form but
producing a stronger claim than the inputs support).

### 6.1 Structural causal models and do-calculus

**Requires.** A causal diagram *G* over a set of variables *V*, a commitment that *G* encodes the
true structural relations including which common causes are absent, and a joint distribution
*P(V)* over the observed subset. Do-calculus (Pearl 2009, *Causality*, 2nd ed., Cambridge University
Press; Shpitser and Pearl 2006, AAAI, the complete identification algorithm) then decides whether an
interventional quantity *P(y | do(x))* is a function of *P(V)*, and if so returns the expression.

**Ponder could supply** the diagram skeleton, and only the skeleton: `KerLink.upstream_ke_id` and
`downstream_ke_id` with `adjacency` (`backend/models/aop.py:279-282`). It can supply nothing else.

**Verdict: Not feasible, and Harmful if attempted.** Three independent reasons, any one of which is
sufficient.

1. **The diagram is the thing under assessment.** An AOP *is* a claimed causal DAG. Running
   identification over it assumes exactly what Ponder exists to evaluate. An identifiability result
   would say "if this AOP is true, the effect is identifiable", which is a tautology dressed as a
   finding.
2. **There is no *P(V)*.** Do-calculus reduces an interventional quantity to an observational one.
   Ponder holds propositions extracted from papers, not an observational distribution. There is no
   sample, no unit of analysis, no variable with a support. Even `StudyEvidenceRecord` holds doses
   and times as *text as the paper reports them* (`n_subjects: str | None`, the field comment
   explains why: papers write "8-10 per group").
3. **Identifiability is not the assessor's question.** A KER assessor asks whether the edge exists,
   in which direction, in which domain, and how well documented it is. Identifiability presupposes
   the edge set and asks a downstream estimation question. The frameworks are not competitors;
   do-calculus starts after the work Ponder does.

A fourth reason is worth stating because it is the one a reviewer will raise. The sufficiency
assumption that identification needs ("no unmeasured common cause of KEu and KEd beyond those
drawn") is **false by construction for the modal AOP experiment**. The standard study doses a
stressor and measures both key events. The stressor is a common cause of both. Section 7.2 turns
that into a product feature instead of leaving it as an objection.

**What to take from this framework anyway.** The *vocabulary* and the *diagrammatic discipline* are
useful even where the inference machinery is not. Writing the three-node graph
S -> KEu -> KEd with the competing arc S -> KEd is a one-line statement that makes the central
inferential problem of every KER visible to a reader. That costs nothing and is recommended
(§7.2). DAG-drawing tools for exactly this purpose are standard in epidemiology (Textor et al.
2011, *Epidemiology* 22:745, doi:10.1097/EDE.0b013e318225c2be; Shrier and Platt 2008,
doi:10.1186/1471-2288-8-70).

### 6.2 Bayesian networks

Two variants must be separated, because they have different verdicts.

**(a) Parameterised causal Bayesian network (nodes with conditional probability tables).**

*Requires* a discretisation of each key event, a CPT per node, and data or elicitation to populate
them. *What the field actually does*: Jaworska et al. 2015 built an integrated testing strategy BN
for skin sensitisation potency from assay datasets (Arch Toxicol 89:2355,
doi:10.1007/s00204-015-1634-2; open-source implementation, Jaworska et al. 2014 ALTEX,
doi:10.14573/altex.1310151). Burgoon et al. 2020 built an AOP Bayesian network for steatosis and
reported a probability that a chemical causes it (Risk Anal 40:512,
doi:10.1111/risa.13423). Moe et al. 2021 quantified an AOP network by Bayesian regression and BN
modelling (Integr Environ Assess Manag 17:147, doi:10.1002/ieam.4348). Spinu et al. 2022 built a
probabilistic model over a simplified developmental-neurotoxicity AOP network (Comput Toxicol 21,
doi:10.1016/j.comtox.2021.100206). **In every case the parameters come from measured data, not from
extracted sentences.**

*Verdict:* **Not feasible from today's evidence; Feasible later for a small subset.** Ponder's
`QuantitativeObject` detector is the correct gate: it answers, deterministically and per KER,
whether any equation, named point estimate with units, or measured lag exists in the retrieved
literature at all (`quantitative_object.py:28-76`). For the KERs where it returns `found = True`,
a parameterised layer becomes conceivable. For the rest, and the twenty-run study recorded
quantitative understanding reading Low in 20 of 20 runs (`quantitative_object.py:3-7`), it does not.
Building the slot and leaving it empty is honest. Filling it by eliciting CPTs from a language model
reading abstracts would be **Harmful**: it would publish a number whose provenance is a prompt.

**(b) Qualitative Bayesian network, meaning the DAG and its conditional-independence semantics
without parameters.**

*Requires* only the graph and a commitment to the Markov and faithfulness conditions.
*Ponder could supply* the graph today. *Yields* d-separation statements, which at the AOP level
translate into testable claims: if KEu is the sole mediator between the stressor and KEd, then
blocking KEu should abolish the KEd response; if two KEs are children of a common upstream event,
their association under stressor exposure is not evidence that one causes the other.
*Misleads about* nothing much, provided no probability is attached.

*Verdict:* **Feasible now.** This is the structural half of the recommended design (§7.2). It gives
the assessment a formal object without claiming an estimate.

### 6.3 Potential outcomes and the estimand

**Requires**, for estimation: units, a well-defined intervention, consistency and positivity, and
either randomisation or a conditional-ignorability assumption. For *statement* of an estimand it
requires only that the contrast be written down.

**Ponder could supply** the contrast immediately. Every KER already names an upstream event, a
downstream event, an applicability domain (taxon, sex, life stage, `topics.py` applicability axes),
and often a stressor class.

**Verdict: Feasible now, and this is the single highest-value change in the report.** Estimation is
out of reach permanently. Specification is available today and costs one deterministic template.
The intellectual content is the discipline of writing, for each KER, the three contrasts the AOP
framework implicitly asserts and then stating that Ponder estimates none of them and reports only
the documentation state of each. Section 7.1 gives the template.

A related note for the KE-to-KE step: the KER is formally a **mediation** claim. The AOP asserts
that the stressor's effect on the adverse outcome runs through the key-event chain, which is the
definition of an indirect effect. The identification conditions for natural direct and indirect
effects are strictly stronger than those for a total effect: they require no unmeasured
exposure-mediator confounding, no unmeasured mediator-outcome confounding, and no
exposure-induced mediator-outcome confounder (VanderWeele 2016, Annu Rev Public Health 37:17,
doi:10.1146/annurev-publhealth-032315-021402). *Verdict for estimation: Not feasible.* *Verdict for
use as a coverage checklist:* **Feasible now, and informative**: Ponder can report, per KER,
whether the retrieved evidence speaks to each condition, which is a far more pointed uncertainty
statement than the current free prose.

### 6.4 Formalisations of the Bradford Hill considerations

**Requires**, in the Becker et al. 2015 tailored form, a per-consideration descriptor match and a
narrative integration; in the IPCS mode-of-action and human-relevance form (Meek et al. 2014,
doi:10.1002/jat.2949; the comparative-analysis companion doi:10.1002/jat.2984), the same plus an
explicit human-relevance step and a concordance table.

**Ponder supplies** this already, and well, for two of the three tailored considerations at the KER
level and the third at the AOP level.

**Verdict: Implemented, and the right base layer. Do not replace it.** Two gaps, both narrow:

- The **human-relevance / species-concordance step** of the IPCS framework has no home. Ponder
  records `domain_scope` in-domain / out-of-domain / undetermined against the *authored* AOP-Wiki
  domain (`domain_scope.py:270-303`), which is a different question from whether the mode of action
  is qualitatively and quantitatively plausible in humans. For an application targeting regulatory
  readers this is a visible omission (new item CA-09 in §12).
- There is **no refutation pole**. Hill's own framing was about whether there is any other way of
  explaining the facts. Ponder's descriptor ladders are confidence-in-support scales whose lowest
  rung still asserts support, and the only path by which counter-evidence can move anything is a
  one-level downgrade (`verdict_engine.py:548-549`). This is V-07/V-10 and it is the most
  consequential open item in topic 7.

### 6.5 Evidence-grading frameworks: GRADE, OHAT, the Navigation Guide, IARC

**Requires**, in GRADE (Guyatt et al. 2011, J Clin Epidemiol 64:383,
doi:10.1016/j.jclinepi.2010.04.026), that a body of evidence be rated per outcome, starting from a
level set by design and then rated down for risk of bias, inconsistency, indirectness, imprecision
and publication bias, and rated up for large magnitude, dose-response gradient and the direction a
plausible residual confounder would push. OHAT (Rooney et al. 2014, EHP 122:711,
doi:10.1289/ehp.1307972) and the Navigation Guide (Woodruff and Sutton 2014, EHP 122:1007,
doi:10.1289/ehp.1307175) are the environmental-health adaptations, with an explicit
evidence-integration step from human and animal streams to a hazard conclusion. IARC uses the
sufficient / limited / inadequate ladder with a mechanistic stream now organised around the key
characteristics of carcinogens (Smith et al. 2016, EHP 124:713, doi:10.1289/ehp.1509912). Rhomberg
et al. 2013 survey the weight-of-evidence framework landscape (Crit Rev Toxicol 43:753,
doi:10.3109/10408444.2013.832727).

**Ponder could supply** most of the domains already, in pieces: indirectness as
`evidence_character` in {direct, indirect, mixed, none} from the independent appraisal
(`verdict_engine.py:1160-1175`); inconsistency as `genuine_unexplained_inconsistency` plus the
`by_group` rows; imprecision as the `QuantitativeObject` result; the sampling frame as the PRISMA
counts and the per-axis effort record; design as `study_type` on every statement. Risk of bias and
publication bias have nothing.

**Verdict: Feasible now, and the most under-exploited opportunity in the system.** This is the
family Ponder's instrument actually belongs to. It is a certainty-of-evidence rater. The
recommendation is to adopt the **decomposition**, not the labels: keep publishing the Handbook
ordinal, because that is what AOP-Wiki consumes, but derive it from a published domain profile by a
stated rule. That converts "a model said Moderate" into "here is the profile, and Moderate follows
from it by this rule", which is auditable and falsifiable. §7.3.

**What it would mislead about** if adopted wholesale: GRADE's starting level is set by study design
in a clinical hierarchy that does not transfer to mechanistic toxicology, and importing it would
systematically down-rate in vitro mechanistic evidence that the AOP framework exists to use. Adopt
the domains, not the hierarchy.

### 6.6 Qualitative causal diagrams and signed digraphs

**Requires** a graph with signed edges (+ for a positive influence, − for a negative), and for loop
analysis a commitment to a locally stable equilibrium.

**Ponder could supply** the sign: the KER description, the extracted statements and the
concordance rows all carry direction. The organisation ladder gives edge span
(`bio_levels.py:29-40`, `WIDE_SPAN_THRESHOLD = 2`).

**Yields** cheap, checkable consistency properties at the AOP-network level: sign conflicts around
a cycle, a path whose net sign contradicts the asserted adverse outcome, a feedback loop recorded
in quantitative understanding (`extra["feedback_loops"]`) that the network topology does not show.
AOP networks are an established object with their own analytics (Knapen et al. 2018, Environ Toxicol
Chem 37:1723, doi:10.1002/etc.4125 and the companion doi:10.1002/etc.4124; Villeneuve et al. 2018
network analytics; horizon scanning, doi:10.1002/etc.3805).

**Verdict: Feasible now, modest yield, low cost.** Recommended as a Phase 2 adjunct, not as the
headline. The honest limitation: a sign conflict is a prompt for a human to look, not a finding.

### 6.7 Quantitative AOP modelling

**Requires** dose-response and time-course data sufficient to parameterise response-response
functions between successive key events, then to chain them (Conolly et al. 2017, Environ Sci
Technol 51:4661, doi:10.1021/acs.est.6b06230; Spinu et al. 2020, Arch Toxicol 94:1497,
doi:10.1007/s00204-020-02774-7; Perkins et al. 2019, Environ Toxicol Chem 38:1850,
doi:10.1002/etc.4505; the computational-prediction framing in Wittwehr et al. 2017, Toxicol Sci
155:326, doi:10.1093/toxsci/kfw207).

**Ponder could supply** the gate, not the model. `QuantitativeObject` already answers the question
that determines whether a qAOP is even conceivable for a given KER from the published literature.

**Verdict: Not feasible as a modelling layer; Feasible now and valuable as a *survey*.** The output
"across N KERs assessed, a quantitative object exists in the retrieved OA literature for k of them,
broken down by object type" is a genuinely publishable and regulatorily interesting finding, and
Ponder is one of very few systems positioned to produce it at scale. It is also the honest answer to
"why is quantitative understanding always Low".

### 6.8 Triangulation

**Requires** two or more approaches whose sources of bias do not overlap, with the direction of each
bias stated in advance (Lawlor, Tilling and Davey Smith 2016, Int J Epidemiol 45:1866,
doi:10.1093/ije/dyw314).

**Ponder could supply** a partial version: `study_type` on every statement classifies the source
design (systematic review, narrative review, experimental in vivo, experimental in vitro, in silico,
observational, case report), and `by_group` splits by species, sex and life stage.

**Verdict: Feasible now as a reporting structure; not as an inference.** The useful output is a
design-by-conclusion cross-tabulation per axis: does the in vitro evidence point the same way as the
in vivo evidence, and do reviews agree with the primary studies they cite. That is cheap, it uses
only what is already extracted, and it addresses the independence problem V-03 identified from a
different angle. It is not triangulation in Lawlor's sense, because Ponder cannot state the expected
direction of each design's bias, and the report should not use the word without that caveat.

### 6.9 Target-trial emulation, instrumental variables and Mendelian randomisation

**Requires** individual-level observational data with a time-zero, eligibility criteria and a
treatment assignment (Hernán and Robins 2016, J Clin Epidemiol 79:70,
doi:10.1016/j.jclinepi.2016.04.014), or a valid instrument satisfying relevance, independence and
exclusion restriction.

**Verdict: Not feasible, and out of scope.** Ponder has no individual-level data and no instrument.
These are listed for completeness because the owner's question named "others", and because the
*protocol discipline* of target-trial emulation, writing the eligibility, assignment, outcome and
contrast before looking, is the discipline that §7.1's estimand template borrows.

### 6.10 The comparison table

| Framework | Formally requires | Ponder can supply | Would yield | Would mislead about | Verdict |
|---|---|---|---|---|---|
| **SCM + do-calculus** | true DAG over *V*, sufficiency, *P(V)* | graph skeleton only | an identification expression | that the AOP is established, and that an effect was computed | **Not feasible / Harmful** |
| **Parameterised causal BN** | discretised nodes, CPTs from data | nothing today; `QuantitativeObject` gate for a subset | posterior probability of the downstream event | that a probability derived from elicitation is a frequency | **Feasible later, subset only** |
| **Qualitative BN / committed DAG** | graph + Markov and faithfulness | the AOP KE graph plus named alternative causes | d-separation claims, a blocking statement per KER | little, if no probability is attached | **Feasible now, recommended** |
| **Potential outcomes (estimation)** | units, intervention, ignorability | none | an ATE | everything | **Not feasible** |
| **Potential outcomes (estimand statement)** | a written contrast | all of it | a referent for the ordinal | nothing | **Feasible now, highest value** |
| **Mediation (estimation)** | four no-confounding conditions | none | direct and indirect effects | that the chain was decomposed | **Not feasible** |
| **Mediation (assumption coverage)** | the condition list | the statement corpus | which conditions the literature speaks to | nothing | **Feasible now** |
| **Tailored Bradford Hill (Becker / IPCS)** | descriptor match + narrative | implemented | the current output | coverage, if called "the three considerations" | **Implemented; keep** |
| **GRADE / OHAT / Navigation Guide domains** | per-domain rate-down and rate-up judgements | indirectness, inconsistency, imprecision, sampling frame, design; not risk of bias | an auditable profile behind the ordinal | that a clinical design hierarchy applies to mechanistic data | **Feasible now, recommended** |
| **IARC-style ladder** | sufficient/limited/inadequate over streams | stream labels via `study_type` | a familiar vocabulary | that Ponder performed an IARC evaluation | **Feasible, not recommended** |
| **Signed digraph / loop analysis** | signed edges, stability | sign + level span | AOP-network consistency checks | that a sign conflict is a finding | **Feasible now, adjunct** |
| **Quantitative AOP** | dose-response and time-course data | the presence/absence gate | a census of what could be modelled | that Ponder models dose-response | **Not feasible as model; Feasible as survey** |
| **Triangulation** | designs with non-overlapping, directed biases | `study_type` cross-tabulation | a design-by-conclusion table | that bias directions were specified | **Feasible as reporting only** |
| **Target trial / IV / MR** | individual-level data, or an instrument | none | nothing | everything | **Not feasible, out of scope** |

---

## 7. The recommended design: a five-layer causal assessment layer

The design is deliberately not a single framework. It is a stack in which each layer is
implementable from an object Ponder already holds, each layer is independently useful, and no layer
claims more than its inputs support. Layers A to D are buildable on today's evidence. Layer E
depends on the AOP lane's quantitative work. Layer F is sensitivity analysis over the whole stack.

The design principle throughout: **Ponder should describe the causal question formally and report
the evidence state against it, and should never estimate.** Formality buys a referent for the
ordinal and a place to put alternative explanations. It does not buy an effect.

### 7.1 Layer A: the claim layer, or writing the estimand

**The formal object.** Per KER, a deterministically generated block naming three contrasts. Notation
is potential-outcomes; the point is that the contrast is written, not that it is computed.

Let `KEu` and `KEd` be the upstream and downstream key events, `S` a stressor in the stressor class
the AOP names, and `D` the applicability domain (taxon, sex, life stage) the KER page declares.

- **E1, edge existence and direction, within D.**
  The sign and existence of `E[ KEd(do(KEu = u')) − KEd(do(KEu = u)) ]` for `u' > u`, for units in D.
  *This is what biological plausibility and empirical support are evidence about.*
- **E2, necessity of the upstream event (AOP level, Handbook §4B).**
  The contrast `E[ AO(do(S = s, KEu = blocked)) ]` against `E[ AO(do(S = s)) ]`.
  *This is what essentiality evidence is about, and it is the contrast that distinguishes the
  asserted mediation from parallel induction.*
- **E3, the response-response function.**
  The function `f` such that `E[ KEd | do(KEu = u) ] = f(u)`, with its domain and its time scale.
  *This is what quantitative understanding is about.*

**How a literature-derived statement maps in.** It does not map to a parameter. It maps to a
**relevance tag** on one contrast and one evidence state. Concretely, each admitted
`GroundedStatement` acquires two derived fields: `estimand_ref` in {E1, E2, E3} (derivable
deterministically from `consideration_key`, with essentiality statements from the AOP module going
to E2) and the existing polarity. Each `StudyEvidenceRecord` maps to E1 when `same_experiment` is
true and to "undetermined" otherwise, which is exactly what `concordance_unit()` already computes.

**What is identifiable.** Nothing. The block states this in its own words, not as a disclaimer in a
footer.

**The honest natural-language statement, generated per report:**

> This assessment concerns the proposition that an increase in *{KEu}* produces an increase in
> *{KEd}* in *{domain}*. Ponder does not estimate that effect. It reports what the Open Access
> literature retrieved for this run documents about it: how extensively the mechanism is described
> and accepted, whether studies report dependent change in both events in the same experimental arm
> under a named stressor, and whether any quantitative characterisation of the relationship exists.
> No intervention on *{KEu}* independent of the stressor was {found / not found} in the retrieved
> evidence; see the structure block below.

**Cost.** One template module, one derived field, one report section. No LLM call. This is where
R-22 should have been pointed.

### 7.2 Layer B: the structure layer, or making the confounding problem specific

This is the part of the design that is actually new, and it is the reason to care about causal
formalism at all in an AOP tool.

**The problem, stated precisely.** The modal study supporting a KER doses a stressor `S` and
measures both key events. Under that design, two structures are observationally equivalent:

```
  (i)  S ──► KEu ──► KEd            the AOP's claim: KEu mediates
  (ii) S ──► KEu                    parallel induction: S causes both,
       S ──► KEd                    KEu causes nothing downstream
```

Dose concordance, temporal concordance and incidence concordance are all **consistent with
structure (ii)**. A dose-ordered appearance of KEu before KEd is exactly what parallel induction
with different sensitivities produces. **Nothing in Ponder today records which structure the
retrieved evidence can distinguish**, and the empirical-support axis can read High on a corpus that
is entirely structure-(ii)-compatible. This is a causal-validity defect of the first order and it is
not in the roadmap in any form.

**What distinguishes them.** Exactly one class of evidence: an intervention on `KEu` that is not an
intervention on `S`. Blockade, knockout, knockdown, receptor antagonist, rescue, agonist in the
absence of the stressor. That is the Handbook's essentiality evidence, and it is also Hill's
"experiment". Ponder already has a module that retrieves precisely this at the AOP level
(`essentiality.py`: "what was manipulated, what happened downstream, with a verbatim span behind
each claim").

**The formal object.** Per KER, a small graph with four node classes and three edge classes:

- Nodes: `S` (stressor class), `KEu`, `KEd`, and zero or more `C` (named alternative or common
  causes of `KEd` extracted from the literature).
- Edges: **asserted** (from AOP-Wiki, carrying `adjacency`), **evidenced** (Ponder grounded at least
  one admitted statement for it), **competing** (`S -> KEd` direct, or `C -> KEd`).
- One derived boolean per KER, `independent_manipulation_of_KEu`, with the statement ids that
  establish it, or the explicit absence.

**Where the structure comes from.** The asserted edges from `KerLink`
(`backend/models/aop.py:279-282`). The `S` node from the KER's stressor class and from
`StudyEvidenceRecord.stressor`. The `C` nodes from the disconfirmation arm V-02 is supposed to
build: its brief already names "alternative and competing causes of the downstream KE" as a target
of Step C (roadmap line 695). **V-02 and this layer are the same work seen from two ends**, and
that is the strongest argument for finally building V-02: today the Step C corpus would have nowhere
to go, and with Layer B it has a structural home.

**What it yields.** A one-line causal claim per KER that is both formal and honest, for example:

> The retrieved evidence for this relationship comprises 14 statements from 7 Open Access articles,
> of which 0 report an intervention on *{KEu}* independent of the stressor. Dose and temporal
> concordance under stressor exposure are consistent both with mediation through *{KEu}* and with
> parallel induction of *{KEu}* and *{KEd}* by the stressor; this evidence does not distinguish
> them. Two alternative causes of *{KEd}* were named in the retrieved literature: *{C1}*, *{C2}*.

That sentence is worth more to a regulatory reader than any ordinal, and every input to it exists or
is one open roadmap item away.

**What it is not.** It is not identification. It is not a probability. It is a statement about which
of two structures the evidence base can and cannot separate, which is the question the ordinal
silently answers "both" to today.

### 7.3 Layer C: the grading layer, or decomposing the ordinal

**The formal object.** A per-axis **evidence profile**: a small record of domain judgements, each
with its own basis, from which the published Handbook ordinal is derived by a stated rule. The
domains, chosen because Ponder can populate every one of them from an existing object:

| Domain | Source in the tree today | Status |
|---|---|---|
| Directness for the estimand | `EvidenceAppraisal.evidence_character` in {direct, indirect, mixed, none}, `verdict_engine.py:1160` | exists, not consumed by the rating |
| Consistency across the applicability groups | `extra["by_group"]` rows; `genuine_unexplained_inconsistency` | exists, only as a one-level downgrade |
| Quantification | `QuantitativeObject.found` and its three kinds | exists, not consumed |
| Structural separability | Layer B's `independent_manipulation_of_KEu` | **new** |
| Source multiplicity and non-independence | `n_distinct_sources`, `study_type` mix, bank-reuse share | exists; V-03 and V-04 are about its weaknesses |
| Retrieval adequacy | `queries_issued`, `counter_queries_issued`, PRISMA counts, OA fraction forgone | partly exists (R-22) |
| Human validation | `n_accepted / n_admissible` | exists (V-08), not rendered in exports |
| Risk of bias of the body of evidence | nothing | **absent; see the caveat below** |

**The rule.** The Handbook ordinal stays the published value, because AOP-Wiki consumes it, but it
becomes a documented function of the profile in the same spirit as `_WOE_MATRIX`. Concretely: the
language model continues to make the descriptor match, and the profile is published beside it with
an explicit agreement or disagreement flag, exactly as `ordinal_cross_check` is already handled
(advisory, logged as a disagreement signal, never enforced; `verdict_engine.py:20-30`). Only after
the agreement rate has been measured on stored records should any profile domain be allowed to
clamp a rating.

**The caveat, stated because it would otherwise be the first reviewer objection.** Do not import
GRADE's starting-level-by-design hierarchy. It encodes a clinical evidence ordering in which in
vitro mechanistic work sits at the bottom, and the AOP framework exists precisely to use that work.
Adopt the *domain decomposition*, which is framework-neutral, and leave the starting level to the
Handbook descriptors.

**Risk of bias is the one domain with no source, and it should be declared absent, not
faked.** A study-level risk-of-bias judgement requires reading the methods for randomisation,
blinding, attrition and selective reporting. Ponder reads full texts and could in principle do this,
but a risk-of-bias rating produced by an unvalidated language-model pass and published beside
span-grounded evidence would be the weakest claim in the product. Recommended position: the profile
carries `risk_of_bias: not_assessed` as a first-class value, and the report says so.

### 7.4 Layer D: the refutation pole and the evidence state

This layer is V-06, V-07 and V-10 read as one piece of design, and it is the prerequisite for
calling anything in the output a causal assessment. **An instrument with no state meaning "the
retrieved evidence argues against this relationship" is not assessing a claim; it is scoring its
support.**

**The formal object.** Replace the single `no_evidence: bool` and the prose-only `empty_reason` with
an enumerated `evidence_state` on every rated axis:

```
not_searched        no retrieval query was attributed to this axis
no_corpus           no OA full text was indexed for the relationship at all
searched_not_found  queries issued, including N disconfirming, nothing met grounding
counter_only        zero supporting, one or more counter statements admitted
mixed               both polarities admitted, no genuine unexplained inconsistency
mixed_inconsistent  both polarities admitted, genuine unexplained inconsistency found
support_only        supporting statements admitted, no counter-evidence found
```

The first three already exist as three distinct prose sentences in `_empty_reason`
(`verdict_engine.py:593-615`); this promotes them to an enum and adds the missing fourth.
`_resolve_rated_topic`'s `if not supporting_ids:` branch (`:631`) stops being the only gate: when
`counter_ids` is non-empty the axis routes to `counter_only`, not to `abstention_kind="no_evidence"`.

**Plus an out-of-band contradiction block**, as V-07 specifies: a flag, a grounded narrative and the
counter statement ids, set when counter-evidence is substantial **and** the empirical pass returned
`genuine_unexplained_inconsistency = true`, rendered as its own line in Markdown, HTML and the
AOP-Wiki block, and **never** as a Handbook rating value. V-07's own acceptance clause is correct
and should be kept verbatim.

**Why out-of-band and not a fourth rung.** The Handbook's four values are a controlled vocabulary
that AOP-Wiki consumes. Adding "Contradicted" would make Ponder's export invalid and would also be
wrong: the Handbook's Low descriptor already covers "empirical support for a statistical association
but structural or functional relationship not understood" (quoted in `_WOE_MATRIX`'s own comment at
`verdict_engine.py:472-479`), which is a different claim from "the evidence points the other way".

### 7.5 Layer E: propagation to the AOP level

**Why a naive product is wrong.** Three reasons, each sufficient.

1. **Ordinals are not probabilities.** Mapping High/Moderate/Low to 0.9/0.6/0.3 and multiplying
   invents a cardinal scale. The codebase already makes this argument against itself, citing Collier
   2003 at `app.py:1447-1450`, and should not abandon it at the AOP level.
2. **The errors are not independent.** A product assumes independence across links. Ponder's KER
   assessments share a corpus-construction method, a prompt bundle, a provider and, frequently,
   literal papers: two adjacent KERs in the same AOP are routinely assessed from overlapping PMCID
   sets, and the statement bank deliberately reuses statements across KERs
   (`GroundedStatement.reused_from_ker_id`). **This is measurable today**: the Jaccard overlap of
   `pmcids_retrieved` between linked KERs is a two-line computation over stored records, and it
   should be reported, not assumed away.
3. **The chain is not a series system.** AOP networks have converging and diverging branches and
   non-adjacent relationships (`Adjacency.NON_ADJACENT` is first-class in the model,
   `backend/models/aop.py:435`). A product over a path ignores every alternative path to the same
   adverse outcome.

**Why a naive minimum is wrong.** The weakest-link rule is the usual alternative and it fails for
two different reasons. It is insensitive to *how many* weak links there are, so a chain with one
Low link and a chain with five score identically. And it is wrong about AOP topology for the same
reason the product is: with two parallel paths to the adverse outcome, the minimum over all edges
understates the pathway, while the minimum along a single path ignores the other.

**The recommendation: do not produce a single AOP-level ordinal, and say why.** Report instead a
two-part object:

- **(a) A topological statement.** Which links are adjacent and which are not; where the weakest
  links sit on each path to the adverse outcome; which edges cross two or more organisation rungs
  (`WIDE_SPAN_THRESHOLD`); the measured source overlap between adjacent KER assessments; and which
  key events have essentiality evidence.
- **(b) An explicit refusal**, with its reason, in the report text.

**This is already what the code does, and it should be promoted from an implementation detail to a
stated causal-inference position.** `aop_topics.py:118-123` declares `aop_weight_of_evidence` as
`SYNTHESIS` and unrated; the module docstring at `:12` states that §4C asks for a narrative; and
there is a test named `test_the_synthesis_agent_discards_an_aggregate_rating`
(`tests/unit/test_aop_layer.py`). The decision is correct and currently undefended in the
user-facing documentation. Defending it is free and it is the kind of thing a reviewer notices.

**Where a Bayesian layer does belong.** Phase 3, gated on `QuantitativeObject.found` across the
AOP's KERs. If and only if a sufficient subset of edges has a response-response characterisation,
a parameterised network becomes meaningful, and the exemplars to follow are Burgoon et al. 2020,
Moe et al. 2021 and Spinu et al. 2022. Design the record schema now so the slot exists and is
visibly empty; that is cheaper than retrofitting and it makes the absence legible.

### 7.6 Layer F: the sensitivity analysis a reader should be shown

Four analyses, in cost order. Each is a measurement of the instrument, which is what a reader needs
in order to know how much of the ordinal is the literature and how much is Ponder.

1. **Rating replication on all three axes.** Today only biological plausibility runs k = 3 and
   publishes agreement and spread (`verdict_engine.py:672`, `_BP_VOTE_K = 3` at `:1345`). Empirical
   support and quantitative understanding are single calls with no agreement figure, and both feed
   the indicator. This is S-11 and it belongs in this lane's recommendation. Minimum acceptable
   interim: render "not replicated (k = 1)" explicitly so a missing figure cannot be read as
   unanimity.
2. **Evidence-set leave-one-out.** Re-rate each axis with the highest-ranked supporting statement
   removed, and report whether the ordinal moves. Deterministic selection
   (`statement_selection.py:196-207`) makes this reproducible, and an ordinal that flips on one
   statement is a finding the reader must see.
3. **Selection-cap sensitivity.** Re-rate at a second value of `MAX_STMTS_PER_KEY`. The selection
   report already names saturated buckets (`selection_sentence`, `statement_selection.py:264-279`);
   an axis whose rating changes when the cap is raised was rated on the cap, not the literature.
4. **Corpus-arm sensitivity.** Once V-02's Step C exists, re-rate on the support arm alone and on
   the union, and report the difference. This is the direct measurement of how much the confirmatory
   query framing is doing.

All four are replay analyses over stored records with a frozen evidence set, which is what R-20 in
the roadmap is for. None requires a new provider call beyond the re-rating itself.

### 7.7 Phasing

| Phase | Contents | Depends on | Can be built from |
|---|---|---|---|
| **Phase 1** | Layer A (estimand block); Layer D (evidence state enum plus contradiction block); the structural statement half of Layer B that does not need Step C; the Layer C profile published as advisory | nothing beyond today's record | today's evidence |
| **Phase 2** | Layer B's alternative-cause nodes; Layer C's agreement measurement and any clamping; Layer E's topological statement and source-overlap metric; Layer F analyses 1 to 3 | V-02 (Step C), R-20 (replay), the AOP fixture restored | today's evidence plus a disconfirmation arm |
| **Phase 3** | Parameterised Bayesian layer for the quantitative subset; response-response chaining | the AOP lane's quantitative object layer; a validated extraction of dose-response parameters | evidence Ponder holds only for a minority of KERs |
| **Never** | Effect estimation, identification results, target-trial emulation, instrumental variables | individual-level data | evidence Ponder will never have |

---

## 8. Findings

Severity scale: **critical** (the output makes or implies a claim its inputs do not support),
**major** (a stated capability is absent or a published number is uninterpretable), **moderate**
(a defensible gap with a clear fix), **minor** (hygiene).

### 8.1 Claim and framework

**CA-F1 (critical). Ponder's output has no referent.** No estimand, no contrast, no intervention,
no domain of the claim beyond the applicability axes. The ordinal is a rating of documentation and
is published without a statement of what it is a rating of.
*Evidence:* `estimand` appears 0 times in the codebase; the roadmap's three uses (lines 193, 296,
701) all point at R-22, whose `*Change:*` clause (lines 702-705) specifies only Europe PMC hit
counts, filter survivors, full texts retrieved, papers with a statement, bank-reused statements and
the forgone Open Access fraction. All six are sample properties.

**CA-F2 (critical). The evidence base cannot distinguish mediation from parallel induction, and
nothing records that.** Dose, temporal and incidence concordance under stressor exposure are
consistent with both structures. The empirical-support axis can reach High on a corpus containing no
intervention on the upstream event independent of the stressor.
*Evidence:* the concordance unit is `dependent_change_in_both(r)` over `StudyEvidenceRecord`
(`backend/assessment/domain_scope.py:278-281`), which tests only that both events changed in the
same arm under a stressor. No field, prompt or report sentence anywhere distinguishes an
upstream-manipulation study from a co-exposure study. `confound*` and `collider` appear 0 times in
`backend/` and `frontend/src`.

**CA-F3 (major). The public claim about the implemented framework is false as written.**
`backend/api/app.py:1384` states that Ponder "assigns qualitative ratings to the three OECD tailored
Bradford Hill considerations". It rates biological plausibility and empirical support, which are two
of the three, and quantitative understanding, which is a Handbook §3I / Annex 2 element and not a
tailored consideration. The third, essentiality, is assessed in a separate AOP-level module.
*Evidence:* `backend/assessment/verdict_engine.py:13-18` states the substitution plainly; the public
page has not followed it. Repeated in substance at `app.py:2497` and in the methodology note at
`app.py:2541` and `backend/synthesis/report.py:571`.

**CA-F4 (moderate). The product is branded on a framework its own roadmap never names.**
"Bradford" occurs 11 times in source and 0 times in `ROADMAP_2026-12-01.md`. The 2234-line roadmap
that governs development contains no statement of the causal position the application asserts in
its title bar.

### 8.2 The refutation side

**CA-F5 (critical). There is no state meaning "the evidence argues against this relationship".**
`_resolve_rated_topic` branches on `if not supporting_ids:` (`verdict_engine.py:631`) and resolves
to `ConfidenceLevel.NOT_SPECIFIED` with `abstention_kind="no_evidence"` whether there are zero
counter statements or twelve; `counter_ids` are carried through at `:651` and `:660` without
changing the state. The only path by which counter-evidence can move a number is the one-level
downgrade on `genuine_unexplained_inconsistency` (`:548-549`), which moves within the
confidence-in-support ordinal instead of stepping outside it. This is V-07 and V-10; my reading
agrees with the roadmap's and raises the severity.

**CA-F6 (major). The disconfirming-query budget is spent into a corpus selected for support.**
V-01 landed and is genuinely stronger than the item asked for: `_counter_done`
(`assessor.py:620`) is discharged by spending `_COUNTER_QUERY_BUDGET = 2` per axis
(`:58`), not by finding. But the corpus those queries search was assembled by a prompt instructing
retrieval of "the most relevant mechanistic literature for the DIRECT causal link"
(`assessor.py:100`), with a fallback of `"{up} {dn} key event relationship causality"`
(`:140`). The sampling frame is confirmatory, so the disconfirming search is bounded by it. V-02 is
therefore the binding constraint on V-01's value, and V-01's gain is partly nominal until V-02
lands.

### 8.3 The roll-up

**CA-F7 (major). No overall-High invariant survives an optimised interpreter.** `priority_rollup`
guardrail 2 is a bare `assert bp == ConfidenceLevel.HIGH and emp in (HIGH, MODERATE)`
(`verdict_engine.py:545-547`). Under `python -O` the statement is stripped and the invariant rests
entirely on the `_WOE_MATRIX` literal at `:465-483`. This is V-09, open, and my run confirms the
assert is still bare in the current tree. A clamp that demotes and logs is a four-line change.

**CA-F8 (moderate). Two of the three rated axes carry no measurement of their own variance, and
all three feed the indicator.** Voting runs on biological plausibility only
(`verdict_engine.py:672`, `_BP_VOTE_K = 3` at `:1345`), with agreement, spread and a
`low_agreement` flag published (`rating_vote.py:51-98`). Empirical support and quantitative
understanding are single calls. A reader who sees an agreement figure on one axis will not infer its
absence on the others. This is S-11; it belongs to this lane because the unmeasured variance enters
the only published integrated number.

**CA-F9 (moderate). The withdrawn confidence band is still computed and stored on every new
record.** `conf = _parse_confidence(None, c["n_sources"])` at `verdict_engine.py:686` and
`evidence_confidence=conf` at `:719`. `_parse_confidence` (`:1630-1649`) maps a distinct-PMCID count
to Insufficient/Low/Moderate/High and its docstring still defends the derivation as "the accepted
operationalisation of data quantity". `EVIDENCE_CONFIDENCE_RUBRIC` (`:116-123`) is a dead constant
whose High cell still reads "Multiple independent Open Access sources, consistent with each other,
low risk of bias" while nothing tests independence, consistency or bias. This is V-03's remaining
half and it is cleanup, not a method defect, because D-06 withdrew the band from display and export.
It matters for this lane only because an auditor reading the source will find a rubric asserting
three properties the code never evaluates.

### 8.4 Propagation and the AOP level

**CA-F10 (major). No aggregation rule exists and the refusal to have one is undocumented.** The
code correctly declines to produce an AOP-level ordinal (`aop_topics.py:12, 118-123`;
`test_the_synthesis_agent_discards_an_aggregate_rating`), which is the right call. Nothing in the
user-facing documentation or the roadmap states the position or its reasons, so it reads as an
omission instead of a decision. Meanwhile gate G4 (roadmap line 193) explicitly worries that "the
AOP layer multiplies per-KER variance across N KERs", which presumes a multiplication that does not
exist.

**CA-F11 (major, verification). The entire AOP-layer test module is unexecutable in the working
tree.** `tests/fixtures/aop/` is an empty directory; 53 collection errors and one failure resolve to
missing `two_ker_aop.xml` and `missing_adjacency_aop.xml` (`backend/ingestion/aopwiki.py:138`;
`tests/unit/test_aop_layer.py:351`). The layer where causal propagation would live is the layer with
no running tests. Cross-lane, reported here because it bounds what any AOP-level causal design can
claim to be verified.

**CA-F12 (moderate). Error correlation between linked KER assessments is unmeasured and
measurable.** Adjacent KERs in one AOP are assessed from overlapping corpora and the statement bank
deliberately reuses statements across KERs (`GroundedStatement.reused_from_ker_id`,
`mechanism_similarity`). The Jaccard overlap of `pmcids_retrieved` between linked evaluations is a
short computation over stored records and is not computed anywhere.

### 8.5 Hygiene

**CA-F13 (minor). A vestige of a removed original-Bradford-Hill phase survives in the data model.**
`backend/models/evaluation.py`, the `GroundedStatement.consideration_key` comment, offers
`"bh_temporality"` as an example key. `assessor.py:5` states there is "no original Bradford Hill
phase"; `_LEGACY_KEY_MAP` (`verdict_engine.py:98-103`) does not carry `bh_` keys.

**CA-F14 (minor, methodological). Grep-based coverage claims about GRADE and risk of bias would be
false.** All three word-bounded `GRADE` hits in code are a frontend colour map
(`frontend/src/components/AopChain.tsx:53, 133`); all six `risk of bias` hits are the withdrawn
rubric and its disclaimers. Recorded so that a future census does not read them as coverage.

---

## 9. Status calls on the roadmap items in scope

Calls are against the working tree on 2026-12-02. Where my call differs from the 2026-10-30 status,
the difference is stated.

| Item | Roadmap status | My call | Basis |
|---|---|---|---|
| **V-01** Symmetric stopping rule | ✅ done | **done, with the reservation restated** | `assessor.py:54-58` declares `_COUNTER_TARGET_PER_KEY = 1` (reporting) and `_COUNTER_QUERY_BUDGET = 2` (spent unconditionally); `:620` `_counter_done` returns `ctr_q[k] >= _COUNTER_QUERY_BUDGET`; `:647` issues the directive per axis. `tests/unit/test_counter_obligation.py` passed, 7 tests. The shipped mechanism is stronger than the item text. The reservation: its yield cannot reach the output (V-10) and its corpus is support-framed (V-02). |
| **V-02** Disconfirmation arm in corpus construction | 🔲 open | **open, and I raise it to the binding constraint of topic 7** | `build_search_query_prompt` still has exactly two steps, `:89` and `:98`; `:100` is a confirmation instruction; fallback at `:140` still ends in "causality"; no `mechanism_support` / `disconfirmation` arm keys exist. Step C is also the retrieval half of Layer B's alternative-cause nodes. |
| **R-22** State the estimand | 🟡 partial | **partial on its own terms; mis-titled** | Five of six quantities computed; the OA-forgone denominator absent; the `screened` key misnomer persists (`backend/synthesis/report.py:522`). Separately, the item specifies a sampling frame, not an estimand. See correction C1 and new item CA-01. |
| **V-06** Separate not-assessed / searched-not-found / counter-only | 🟡 partial | **partial, confirmed** | `_empty_reason` (`verdict_engine.py:593-615`) returns three distinct sentences for no-corpus, not-searched and searched-not-found. `counter_only` absent: `:631` still branches on `if not supporting_ids` and `:651`, `:660` carry counter ids without changing state. The never-searched-cannot-yield-Moderate requirement is met more strongly, by guardrail 1b (`:535-540`). |
| **V-07** Refutation pole | 🔲 open | **open; I raise the priority to P0** | No contradiction field on `TopicResult`; `grep contradiction` over `backend/` returns prompt prose (`verdict_engine.py:714`, `:1613`, `:1659`; `prompts.py:559-562`) and the uncertainties class label only. An instrument with no refutation state is not assessing a claim. |
| **V-10** Counter-evidence yield cannot change the output | 🔲 open | **open, confirmed verbatim** | `n_sources` counts supporting PMCIDs only (`verdict_engine.py:381`); `:631` resolves counter-only to `no_evidence`; `:548-549` is the sole counter-driven rating effect; the reassurance sentence fires on the `has_counter=False` branch (`:709-715`). Both cited line numbers are still accurate. |
| **V-03** `evidence_confidence` as a distinct-PMCID count | 🟡 partial | **partial, confirmed; cleanup only** | The band is withdrawn from display and export (D-06), `EVIDENCE_CONFIDENCE_RUBRIC` has zero consumers, but `:686` and `:719` still compute and store it and `:117-118` still asserts independence, consistency and low bias in prose. |
| **V-09** No-High clamp and stale roll-up text | 🔲 open | **open, confirmed; locators updated** | The bare assert is at `verdict_engine.py:545-547` today, not `:543-546`. The "BP-anchored" phrasing survives in eight places across five files, not one: `report.py:598`, `app.py:1451`, `app.py:2550`, `models/evaluation.py:404`, `verdict_engine.py:16, 33, 139, 273`. |
| **V-04** Bank provenance into the rating call | 🔲 open | **open, confirmed** | `_summ` (`verdict_engine.py:349-362`) still omits `origin`, `bank_validation_status`, `mechanism_similarity`, `reused_from_ker_id`; `:381` `n_sources` has no bank exclusion; no all-bank High prohibition. Relevant to this lane as a source-independence input to the Layer C profile. |
| **V-08** Human-validated fraction, zero-validation cap | 🟡 partial | **partial, confirmed** | `_axis_effort` (`:554-590`) computes `n_admissible` and `n_accepted`; `grep` over `backend/synthesis/` returns no rendering; `_parse_confidence` (`:1630-1649`) takes no validation argument. The fraction is a Layer C profile domain and should be rendered there. |
| **V-11** KER description injected unframed | 🔲 open | **open, confirmed; and it is a causal-validity item, not only a prompt item** | `prompts.py:1032` renders the AOP-Wiki description at the head of the dossier prompt; the rating prompts take no `ker_description` argument (`prompts.py:316, 466, 398` builders). Telling the extractor the authors' conclusion before it reads the paper is contamination of the evidence base, which is upstream of every rating. |
| **S-11** Replication on one of three axes | 🔲 open | **open; adopt as this lane's sensitivity item 1** | `verdict_engine.py:672` is the only call to `_vote_topic_verdict`; `_BP_VOTE_K = 3` at `:1345`; the rollup consumes all three axes at `:507`. |

---

## 10. Corrections to the record

| # | What the record says | What the tree shows |
|---|---|---|
| **C1** | R-22 is titled "State the estimand" (roadmap lines 296, 701) and gate G4 is "Stability measured, estimand stated" (line 193). | R-22's `*Change:*` and `*Accept:*` (lines 702-705) specify only sampling-frame quantities: hit counts per arm, filter survivors, full texts retrieved, papers with a statement, bank reuse as an inflow, the forgone OA fraction, and a PRISMA relabel. No causal contrast appears anywhere in the item, the topic or the roadmap. **G4 cannot be passed by R-22 as written, because no estimand is stated by it.** |
| **C2** | Topic 7 is headed "Whether the evidence to statement to rating chain supports the causal claim the output makes" (roadmap line 682). | No item in topic 7, and no item anywhere in the roadmap's 142, defines what causal claim the output makes. The topic's own framing presupposes an object that does not exist. |
| **C3** | V-09's status cites `verdict_engine.py:543-546` for the bare assert, and `report.py:402` / `:539` plus a short list for the stale "BP-anchored" text. | The assert is at `verdict_engine.py:545-547`. "BP-anchored" survives in eight places across five files: `report.py:598`, `app.py:1451`, `app.py:2550`, `models/evaluation.py:404`, `verdict_engine.py:16, 33, 139, 273`. The second half of V-09 is larger than the item states. |
| **C4** | `app.py:1384` tells every reader that Ponder "assigns qualitative ratings to the three OECD tailored Bradford Hill considerations"; `app.py:2497` heads the report "OECD Tailored Bradford Hill Assessment". | Two of the three are rated at KER level; the third tailored consideration (essentiality) is assessed in a separate AOP-level module (`essentiality.py:1-24`); and the third *rated* axis, quantitative understanding, is a Handbook §3I / Annex 2 element that is not a tailored Bradford Hill consideration. `verdict_engine.py:13-18` states this correctly in a docstring the user never sees. |
| **C5** | V-01's status cites `assessor.py:578` for the termination condition and `:600-608` for the per-axis directive. | Today the termination is at `assessor.py:620` (`_counter_done`) and the directive at `:647`. `_COUNTER_QUERY_BUDGET = 2` at `:58` and `_COUNTER_TARGET_PER_KEY = 1` at `:54` are unchanged. The substance of the status is correct; only the locators have drifted. |
| **C6** | V-10's evidence cites `verdict_engine.py:381` (`n_sources`) and `:631` (`if not supporting_ids`). | Both are still exactly right in the current tree. Recorded as a verification, not a correction, because V-10 is the item most likely to be dismissed as stale and it is not. |
| **C7** | The roadmap's verification-basis section records that the backend test suite could not be executed. | It can. With one stubbed optional dependency the suite runs: **865 passed, 2 failed, 53 errors**, and every error plus one failure trace to an empty `tests/fixtures/aop/` directory. The second failure is the read-only mount, not a defect. |
| **C8** | `pyproject.toml:13` declares `requires-python = ">=3.11"`. | The tree does not import on 3.11. `backend/assessment/prompts.py:1032` uses a PEP 701 nested f-string with a backslash escape, valid only from 3.12. The project's own venv is 3.12 (`.venv/pyvenv.cfg`). Cross-lane, handed to reproducibility. |
| **C9** | `backend/models/evaluation.py`, `GroundedStatement.consideration_key`, offers `"bh_temporality"` as an example key. | `assessor.py:5` states there is no original Bradford Hill phase and `_LEGACY_KEY_MAP` (`verdict_engine.py:98-103`) carries no `bh_` key. The comment documents a phase that does not exist. |
| **C10** | A reader greping the tree for `GRADE` finds 3 hits and for `risk of bias` finds 6, which could be read as framework coverage. | All three `GRADE` hits are a colour map in `frontend/src/components/AopChain.tsx:53, 133`. All six `risk of bias` hits are the withdrawn `EVIDENCE_CONFIDENCE_RUBRIC` (`verdict_engine.py:118-120`) and its three disclaimers (`models/evaluation.py:306`, `app.py:1722`, `EvaluationPanel.tsx:812`). Neither framework nor assessment exists. |

---

## 11. What the roadmap does not cover

Nine gaps, in descending order of consequence. None of these is a restatement of an existing item.

1. **The causal claim itself.** The roadmap has no item that writes down what proposition a Ponder
   verdict is a verdict about. Topic 7 presupposes it (correction C2) and R-22's title gestures at
   it (C1), but nothing specifies it.
2. **Confounding by the stressor.** The observational equivalence of mediation through the upstream
   key event and parallel induction of both key events by the stressor is the central inferential
   problem of every KER assessed from co-exposure studies. It appears nowhere in 2234 lines. The
   word "confounding" has zero occurrences in the roadmap and zero in the codebase.
3. **A declared causal position.** The roadmap names no framework: zero occurrences of "Bradford",
   "GRADE", "OHAT", "Navigation Guide", "weight-of-evidence framework" as a named object. A tool
   branded "OECD Bradford Hill helper" has no roadmap statement of which framework it implements,
   which parts of it, and which it deliberately declines.
4. **Risk of bias.** There is no item proposing a study-level risk-of-bias judgement and no item
   declaring the deliberate absence of one. Both are defensible; silence is not.
5. **An aggregation rule, or an explicit refusal of one.** The code refuses to produce an AOP-level
   ordinal, correctly. No item states the refusal or its reasons, and gate G4 presumes a
   multiplication that does not exist.
6. **Error correlation between linked KER assessments.** Shared corpora, shared statements via the
   bank, one prompt bundle and one provider. No item proposes measuring it, and it is a two-line
   computation over stored records.
7. **Sensitivity of a rating to its own evidence set.** S-11 covers replication of the rating call.
   Nothing covers leave-one-out over the selected statements or re-rating at a second selection cap,
   both of which are cheap replay analyses and both of which would reveal whether an ordinal is a
   property of the literature or of the cap.
8. **Human relevance and species concordance.** `domain_scope` compares retrieved studies against
   the *authored* applicability domain, which is a different question from the IPCS framework's
   human-relevance step. For a tool aimed at regulatory readers this is a visible omission.
9. **Mediation assumptions as a coverage checklist.** A KER is formally a mediation claim. The four
   no-confounding conditions for natural direct and indirect effects are a ready-made,
   field-standard list of what would have to be true, and Ponder could report which of them the
   retrieved evidence speaks to without estimating anything.

---

## 12. New items

Each in the roadmap's own form. Identifiers are lane-local and will be renumbered centrally.
Suggested gate placement is given per item; **G4 ("Stability measured, estimand stated") is the
natural home for CA-01, CA-02 and CA-03**, and CA-01 is what makes G4 passable at all.

- **[CA-01] Write the KER estimand: a generated claim block in every report** · P0 · M · 🔲 open
  *Change:* add `backend/assessment/estimand.py`, a pure deterministic module that renders, per KER,
  the three contrasts of §7.1 (E1 edge existence and direction within the declared applicability
  domain; E2 necessity of the upstream event under stressor exposure; E3 the response-response
  function and its time scale), each naming the upstream event, the downstream event, the domain and
  the intervention, followed by a generated sentence stating that Ponder estimates none of them and
  reports documentation state only. Add a derived `estimand_ref` in {E1, E2, E3} on every admitted
  statement, mapped deterministically from `consideration_key` (biological plausibility and
  empirical support to E1, quantitative understanding to E3, AOP essentiality evidence to E2). Render
  the block at the head of the Markdown report, the HTML report and the AOP-Wiki page block. No LLM
  call. Retitle R-22 to "State the sampling frame" so the two objects stop sharing a name.
  *Accept:* `tests/unit/test_estimand.py`, asserts that the rendered block for a fixture KER names
  all three contrasts, names the upstream and downstream key events and the applicability domain
  verbatim from the record, contains the words "does not estimate", and that every admitted
  statement on the record carries a non-null `estimand_ref`; a report-rendering test asserts the
  block appears in all three output formats. *HB:* §3E, §3G-i ·
  *Deps:* none. *Blocks:* CA-02, CA-04, G4.

- **[CA-02] Record whether the evidence can separate mediation from parallel induction** · P0 · M · 🔲 open
  *Change:* add `independent_manipulation` to each rated axis's payload: a boolean, the ids of the
  statements establishing it, and the detection basis. A statement establishes it when it reports an
  intervention applied to the upstream key event that is not an intervention on the stressor
  (blockade, antagonist, knockout, knockdown, rescue, agonist in the absence of the stressor).
  Detection is a dedicated classification pass over admitted statements, not a regex, and reuses the
  essentiality collector's existing framing (`backend/assessment/essentiality.py`). Render, in the
  report and the HTML, the §7.2 sentence: the count of statements reporting independent manipulation,
  and, when it is zero, the explicit statement that the retrieved evidence is consistent both with
  mediation through the upstream event and with parallel induction by the stressor and does not
  distinguish them. The sentence is prose, never a rating value.
  *Accept:* `tests/unit/test_structural_separability.py`, a fixture record whose statements are all
  co-exposure studies yields `independent_manipulation=False` and renders the non-distinguishing
  sentence; a fixture containing one antagonist study yields `True` and names its statement id; a
  rating-level test asserts that neither value changes any `ConfidenceLevel`. *HB:* §3G-ii, §4B ·
  *Deps:* CA-01. *Blocks:* CA-04.

- **[CA-03] Promote `empty_reason` to an `evidence_state` enum carrying `counter_only`** · P0 · S · 🔲 open
  *Change:* replace the prose-only three-way distinction in `_empty_reason`
  (`verdict_engine.py:593-615`) with an enumerated `evidence_state` on every rated axis, values
  `no_corpus`, `not_searched`, `searched_not_found`, `counter_only`, `mixed`, `mixed_inconsistent`,
  `support_only`, keeping the existing sentences as the rendering of each. Change
  `_resolve_rated_topic`'s `if not supporting_ids:` branch (`:631`) so that a non-empty `counter_ids`
  routes to `counter_only` with `abstention_kind="counter_only"`, not `"no_evidence"`. This is the
  acceptance wrapper V-10 asks for and it closes V-06's third state.
  *Accept:* `tests/unit/test_evidence_state.py`, three stored records over the same KER (no
  retrieval on the axis; retrieval with nothing grounded; retrieval with counter-evidence only)
  produce three distinct `evidence_state` values and three distinguishable rendered sentences, and
  the counter-only record names its counter statement ids and does not render the string "no
  evidence". *HB:* §3G-ii, §3G-iii ·
  *Deps:* V-01. *Blocks:* V-07, V-10.

- **[CA-04] Publish the per-axis evidence profile as an advisory block** · P1 · M · 🔲 open
  *Change:* add an `EvidenceProfile` to each rated axis carrying eight domains with their bases:
  directness (from `EvidenceAppraisal.evidence_character`), consistency across applicability groups
  (from `extra["by_group"]` and `genuine_inconsistency`), quantification (from `QuantitativeObject`),
  structural separability (CA-02), source multiplicity and bank-reuse share (`n_distinct_sources`,
  `study_type` mix, `origin`), retrieval adequacy (`queries_issued`, `counter_queries_issued`,
  PRISMA counts), human-validated fraction (`n_accepted / n_admissible`, V-08), and
  `risk_of_bias: not_assessed` as a first-class value. Publish the profile beside the Handbook rating
  with an agreement flag computed by a stated rule, handled exactly as `ordinal_cross_check` is
  today: advisory, logged, never enforcing. No domain may clamp a rating until its agreement rate has
  been measured over stored records.
  *Accept:* `tests/unit/test_evidence_profile.py`, every rated axis of a fixture record carries all
  eight domains with a non-null basis or the explicit `not_assessed` value; a test asserts that
  mutating any profile domain leaves the published `ConfidenceLevel` unchanged; a rendering test
  asserts the profile and the rating appear together in Markdown and HTML. *HB:* §3G-i, §3G-ii ·
  *Deps:* CA-02, V-08. *Blocks:* CA-05.

- **[CA-05] Declare the absence of a risk-of-bias assessment, in the output and the documentation** · P1 · S · 🔲 open
  *Change:* `risk_of_bias: not_assessed` is published in the evidence profile (CA-04) and a sentence
  in the methodology note of both report renderers states that no study-level risk-of-bias judgement
  is made, that the distinct-source count tests neither independence nor bias, and that the
  assessment is therefore a documentation-extent rating and not a quality-weighted synthesis. Delete
  `EVIDENCE_CONFIDENCE_RUBRIC` (`verdict_engine.py:116-123`) and the independence sentence it
  carries, which is V-03's remaining cleanup.
  *Accept:* a report-rendering test asserts the sentence is present in Markdown and HTML; a source
  test asserts that the string "low risk of bias" does not occur under `backend/`.
  *Deps:* CA-04.

- **[CA-06] Measure and publish source overlap between linked KER assessments** · P1 · M · 🔲 open
  *Change:* at AOP derivation, compute the Jaccard overlap of `pmcids_retrieved` between every pair
  of linked KER evaluations, and the count of statements shared through the bank
  (`reused_from_evaluation_id`). Publish both in the §4C synthesis block as an explicit statement
  that the per-KER assessments are not independent and by how much.
  *Accept:* `tests/unit/test_aop_source_overlap.py`, two child evaluations sharing two of four
  PMCIDs yield an overlap of 0.5 on the record and a rendered sentence naming it; an AOP with no
  overlap renders the zero case explicitly, and does not omit the sentence.
  *Deps:* the AOP fixtures restored (CA-11).

- **[CA-07] State the refusal to aggregate an AOP-level ordinal as a position** · P1 · S · 🔲 open
  *Change:* add a paragraph to the §4C synthesis output and to the documentation page stating that no
  single AOP-level confidence value is produced, with the three reasons: ordinals are not
  probabilities and a product invents a cardinal scale (Collier 2003, already cited at
  `app.py:1447`); the per-KER errors are not independent and the overlap is measured (CA-06); and an
  AOP network with branches and non-adjacent relationships is not a series system, so neither a
  product nor a minimum is defined over it. Correct gate G4's wording, which presumes a
  multiplication across KERs that the code does not perform.
  *Accept:* a rendering test asserts the paragraph is present in the AOP report; a roadmap edit
  removes the "multiplies per-KER variance" premise from G4.

- **[CA-08] Extract and render named alternative causes of the downstream key event** · P1 · M · 🔲 open
  *Change:* consume V-02's Step C disconfirmation arm to populate, per KER, a list of alternative or
  competing causes of the downstream key event named in the retrieved literature, each with its
  grounded statement id, and render them as the `C` nodes of the §7.2 structure block. Where the
  disconfirmation arm returns none, render that as a searched-and-none-found statement, not silence.
  *Accept:* `tests/unit/test_alternative_causes.py`, a fixture corpus containing a statement naming
  a competing cause of the downstream event yields one `C` node with its statement id; an empty
  result renders the searched-and-none-found sentence with the disconfirming query count.
  *Deps:* V-02, CA-02.

- **[CA-09] Add the human-relevance step of the IPCS mode-of-action framework** · P1 · M · 🔲 open
  *Change:* add a prose topic that asks, per KER, whether the retrieved evidence supports
  qualitative and quantitative concordance of the relationship between the test species and humans,
  structured on the IPCS framework's own questions (Meek et al. 2014), with a required uncertainties
  field and no rating. It is distinct from `domain_scope`, which compares a study against the AOP's
  *authored* applicability domain.
  *Accept:* `tests/unit/test_human_relevance.py`, the topic renders for a fixture record, cites only
  statement ids admitted for the KER, carries a non-empty uncertainties field, and produces no
  `ConfidenceLevel`.

- **[CA-10] Correct the public claim about the implemented framework** · P1 · S · 🔲 open
  *Change:* rewrite `app.py:1381-1384`, the heading at `:2497`, the methodology note at `:2541` and
  `report.py:571` so that the stated scope is: ratings on two of the three OECD tailored Bradford
  Hill considerations (biological plausibility and empirical support) at the KER level, essentiality
  at the AOP level per Handbook §4B, and quantitative understanding as a Handbook §3I element that
  is not a tailored consideration. Keep the Becker, Collier, Phillips and Goodman, and Hill citations.
  *Accept:* a source test asserts that no user-facing string under `backend/` contains the phrase
  "the three OECD tailored Bradford Hill considerations"; a rendering test asserts the corrected
  scope sentence appears in the HTML documentation page and in both report renderers.

- **[CA-11] Restore the AOP test fixtures** · P1 · S · 🔲 open
  *Change:* `tests/fixtures/aop/` is an empty directory. Commit `two_ker_aop.xml` and
  `missing_adjacency_aop.xml`, or generate them from the snapshot in a fixture factory. Until then
  53 unit tests error and one fails, and the AOP layer has no executed coverage.
  *Accept:* `python -m pytest tests/unit/test_aop_layer.py tests/unit/test_aop_authoring.py
  tests/unit/test_aop_cancellation.py` collects and runs with zero errors.

- **[CA-12] Evidence-set leave-one-out and selection-cap sensitivity** · P2 · M · 🔲 open
  *Change:* add a replay analysis that, for each rated axis of a stored record, re-rates with the
  highest-ranked supporting statement removed, and re-rates at a second value of
  `MAX_STMTS_PER_KEY`, reporting whether the ordinal moves. Publish both as a stability line beside
  the rating. Selection is already deterministic (`statement_selection.py:196-207`), so the analysis
  is reproducible.
  *Accept:* a replay test over a stored fixture record reports, per axis, the rating under the full
  selected set, under leave-one-out and under the second cap, and flags an axis whose ordinal moves
  under either. *Deps:* R-20.

- **[CA-13] Design-by-conclusion cross-tabulation per axis** · P2 · S · 🔲 open
  *Change:* cross-tabulate `study_type` against statement polarity per rated axis and render it,
  so a reader can see whether the in vitro evidence and the in vivo evidence point the same way and
  whether reviews agree with primary studies. Do not call this triangulation: the expected direction
  of each design's bias is not stated, which is what triangulation requires (Lawlor et al. 2016).
  *Accept:* a rendering test asserts the table appears per rated axis with one row per `study_type`
  present and columns for supporting and counter counts, and that the word "triangulation" does not
  appear in the rendered text.

- **[CA-14] Publish the quantitative-object census across assessed KERs** · P2 · M · 🔲 open
  *Change:* aggregate `QuantitativeObject` results across all stored evaluations into a census: for
  how many KERs does the retrieved Open Access literature contain an equation or fitted model, a
  named point estimate with units, or a lag measured from a time course, and for how many only a
  direction. Publish it as a standing figure and table. This is the empirical answer to why
  quantitative understanding reads Low, and it is the gate on any future quantitative AOP layer.
  *Accept:* a script produces the census from the store with per-kind counts and a
  `direction_only` column, and a test asserts the counts reconcile with
  `QuantitativeObject.found` evaluated independently on a fixture subset.

---

## 13. Strategies

Each strategy states the gap, the options, what each costs and gives up, what it depends on, and the
recommendation.

### S-A. The formal causal position of the product

**Gap:** Ponder is branded as a causality assessment and produces a documentation-extent rating. The
two are not the same claim, and nothing in the product reconciles them.

| Option | Cost | Gives up | Depends on |
|---|---|---|---|
| **A1. Declare the instrument honestly and formalise the claim it already makes.** Write the estimand (CA-01), name the structural ambiguity (CA-02), publish the evidence profile (CA-04), state the Bradford Hill coverage correctly (CA-10). | One module, one classification pass, one report block, four string edits. Roughly two weeks. | The marketing line "automates causality assessment". | Nothing. |
| **A2. Keep the current claim and add formal machinery to justify it.** Build a DAG-and-identification layer over the AOP graph. | Months, and it produces a tautology (§6.1). | Nothing visible, and that is the problem. | Data that does not exist. |
| **A3. Do nothing and rely on the existing disclaimers.** | Zero. | Defensibility under review. The disclaimers are good (`app.py:1365-1375`, the report's scope-of-evidence paragraph) but they qualify the *sample*, not the *claim*. | Nothing. |

**Recommendation: A1.** It is the only option that improves the product, and the honest version is
also the more impressive one: a tool that states its estimand and then reports what the literature
documents about it is doing something no other AOP tool does, whereas a tool that claims to assess
causality and cannot say of what is a tool a reviewer will take apart.

### S-B. The refutation pole

**Gap:** V-06 partial, V-07 open, V-10 open. A counter-dominant record is indistinguishable from an
evidence-free one.

| Option | Cost | Gives up | Depends on |
|---|---|---|---|
| **B1. Enum plus out-of-band block.** CA-03 then V-07, in that order. The enum is small and it is what makes V-07's rendering testable. | Two items, S then M. | Nothing. | V-01, which is done. |
| **B2. A fourth Handbook rung ("Contradicted").** | Smaller in code. | AOP-Wiki export validity, and correctness: the Handbook's Low descriptor is a different claim (`verdict_engine.py:472-479`). | Nothing. |
| **B3. Leave the one-level downgrade as the only counter-evidence effect.** | Zero. | The ability to publish a refutation at all. | Nothing. |

**Recommendation: B1, and raise V-07 to P0.** A causality instrument with no refutation state is the
most serious defensibility gap in the product after the missing estimand. CA-03 first, because it is
small and V-07's acceptance test needs a `counter_only` record to exist.

### S-C. Where to put a Bayesian layer

**Gap:** The owner asked specifically about Bayesian networks. The honest answer is "not yet, and
here is the gate".

| Option | Cost | Gives up | Depends on |
|---|---|---|---|
| **C1. Build the gate now, the network later.** Publish the quantitative-object census (CA-14), design the record schema so a parameterised layer has a visible empty slot, and revisit when a sufficient subset of KERs passes the gate. | Small. | Immediate novelty. | Nothing. |
| **C2. Build a parameterised network now, with CPTs elicited from a language model reading the retrieved literature.** | Medium. | Everything the product stands on: a published probability whose provenance is a prompt, beside evidence whose provenance is a byte range. | Nothing, which is the danger. |
| **C3. Build a qualitative Bayesian network (structure only) now.** | Small to medium. It is §7.2's structure layer by another name. | Nothing. | CA-02. |

**Recommendation: C1 plus C3.** C3 is already the recommended structure layer; C1 makes the absence
of C2 an empirical finding instead of an omission. The published exemplars (Jaworska et al. 2015;
Burgoon et al. 2020; Moe et al. 2021; Spinu et al. 2022) all parameterise from datasets, and saying
so in the documentation is itself a contribution.

### S-D. The grading decomposition

**Gap:** The published ordinal is an opaque single call. GRADE, OHAT and the Navigation Guide
decompose; Ponder has most of the domains and uses none of them.

| Option | Cost | Gives up | Depends on |
|---|---|---|---|
| **D1. Publish the profile advisory, measure agreement, clamp later.** CA-04. | M. | Immediate enforcement. | CA-02, V-08. |
| **D2. Derive the ordinal from the profile by rule, replacing the LLM descriptor match.** | L. | The Handbook descriptor match, which is the product's Handbook fidelity. | A validated mapping that does not exist. |
| **D3. Adopt GRADE wholesale, including its design hierarchy.** | M. | Correctness: the hierarchy systematically down-rates the mechanistic evidence the AOP framework exists to use. | Nothing. |

**Recommendation: D1.** It matches the project's own established pattern for advisory signals
(`ordinal_cross_check`, the BP vote), it is reversible, and the agreement rate it produces is the
measurement that would justify D2 later.

### S-E. AOP-level propagation

**Gap:** No aggregation rule, no stated refusal, no measurement of error correlation, and the AOP
test module does not run.

| Option | Cost | Gives up | Depends on |
|---|---|---|---|
| **E1. Topological statement plus explicit refusal plus overlap metric.** CA-06, CA-07, and CA-11 first so the layer has tests. | S + S + S. | A single headline number for an AOP. | The fixtures. |
| **E2. Weakest-link minimum over the path.** | Trivial. | Correctness on branching networks, and sensitivity to how many weak links there are. | Nothing. |
| **E3. Probability product over mapped ordinals.** | Trivial. | Everything the project argues against at `app.py:1447-1450`. | Nothing. |

**Recommendation: E1.** The refusal is already implemented and only needs defending. Restore the
fixtures first: a propagation design verified by no running test is not a design, it is a proposal.

### S-F. The confirmatory sampling frame

**Gap:** V-02 open. The disconfirming query budget is spent inside a corpus built by a confirmation
instruction.

| Option | Cost | Gives up | Depends on |
|---|---|---|---|
| **F1. Step C as a second, independently generated query with its own persisted arm, feeding the alternative-cause nodes.** V-02 then CA-08. | M + M. | One extra generation call and one extra search per run. | Nothing. |
| **F2. Reword Step B to be neutral and keep one arm.** | S. | The ability to report per-arm yields, which is the measurement that would show whether any of this matters. | Nothing. |
| **F3. Leave it; rely on the unconditional counter-query budget.** | Zero. | The interpretability of the whole counter-evidence apparatus V-01 built. | Nothing. |

**Recommendation: F1.** V-02 is the binding constraint on V-01's value and the retrieval half of the
structure layer. F2 is a worthwhile same-day change alongside it: dropping the word "causality" from
the fallback query (`assessor.py:140`) is a one-line edit the item already names.

---

## 14. The limits of this verification

- **I ran the unit suite once, with one stubbed dependency.** `sentence_transformers` was replaced
  by a module whose constructor raises. Nothing in the embedding or hybrid-ranking path is covered
  by my run, and the retrieval quality that determines what evidence reaches a rating is therefore
  unverified by me.
- **I ran no integration tests.** `tests/integration` was not executed.
- **I ran no pipeline, issued no provider call, and read no stored evaluation record.** Every claim
  about what a run produces is read from source and from the four stored JSON records under
  `test_runs/` that I inspected only by grep. The claim that the empirical axis "can reach High on a
  corpus containing no independent manipulation" (CA-F2) is a reading of the code path, not an
  observed run. It is falsifiable: compute, over the stored records, the joint distribution of the
  empirical rating and the presence of any manipulation study. That computation is CA-02's natural
  first output and I recommend it as the first thing built.
- **I did not open the live DuckDB store.** `data/causality.duckdb` is 413 MB with a `.wal` beside
  it, and the brief forbade disturbing a running backend. Everything that could have been measured
  from stored records, the quantitative-object census, the source-overlap metric, the rating
  distribution by evidence state, is therefore proposed and not measured.
- **The 1635-line prompt library was read by targeted section, not line by line.** My statements
  about what the rating prompts do and do not receive rest on the builder signatures
  (`prompts.py:316, 398, 466`) and on the descriptor blocks, not on a full reading.
- **`topic_engine.py` (1402 lines) was read only for the uncertainties classes.** The synthesis
  topics' handling of counter-evidence is therefore assessed at the model and verdict-engine level
  only.
- **Three framework references could not be retrieved through the literature connector** and are
  cited from their standard bibliographic identity, not from a record I fetched: Pearl 2009,
  *Causality: Models, Reasoning, and Inference*, 2nd edition, Cambridge University Press; Shpitser
  and Pearl 2006, "Identification of joint interventional distributions in recursive semi-Markovian
  causal models", AAAI; and Collier 2003, *Human and Ecological Risk Assessment* 9(4):971-987, which
  the application already cites at `app.py:2014-2016`. The OECD Handbook and the OECD guidance
  documents are not indexed in PubMed and are cited by their OECD identity. **Every other reference
  in §15 was retrieved in this session with its PMID and DOI.**
- **My Bradford Hill and causal-vocabulary counts differ in scope from the central brief's.** Mine
  exclude `data/`, `test_runs/`, `.venv-agent/` and `node_modules/`. The substantive readings agree.
- **Where two readings are defensible I have kept both.** On V-01 the COMPUTATIONAL_SCIENTIST called
  it done and the LLM_AGENT_ENGINEER called it partial; I call it done on its own terms and record
  that its value is bounded by V-02 and V-10, which is the reconciliation the roadmap already
  reached and which my reading of `assessor.py:600-660` supports.

---

## 15. References

Retrieved in this session through the PubMed connector; PMIDs and DOIs are as returned by that
service.

1. Hill AB (1965). The environment and disease: association or causation? *Proc R Soc Med*
   58(5):295-300. PMID 14283879, doi:10.1177/003591576505800503.
2. Phillips CV, Goodman KJ (2004). The missed lessons of Sir Austin Bradford Hill.
   *Epidemiol Perspect Innov* 1:3. doi:10.1186/1742-5573-1-3. (Cited by the application at
   `app.py:2017`; not retrieved through the connector in this session.)
3. Fedak KM, Bernal A, Capshaw ZA, Gross S (2015). Applying the Bradford Hill criteria in the 21st
   century: how data integration has changed causal inference in molecular epidemiology.
   *Emerg Themes Epidemiol* 12:14. PMID 26425136, doi:10.1186/s12982-015-0037-4.
4. Ioannidis JPA (2016). Exposure-wide epidemiology: revisiting Bradford Hill. *Stat Med*
   35(11):1749-1762. PMID 26646432, doi:10.1002/sim.6825.
5. Becker RA, Ankley GT, Edwards SW, et al. (2015). Increasing scientific confidence in adverse
   outcome pathways: application of tailored Bradford-Hill considerations for evaluating weight of
   evidence. *Regul Toxicol Pharmacol* 72(3):514-537. PMID 25863193,
   doi:10.1016/j.yrtph.2015.04.004.
6. Meek ME, Boobis A, Cote I, et al. (2014). New developments in the evolution and application of
   the WHO/IPCS framework on mode of action/species concordance analysis. *J Appl Toxicol*
   34(1):1-18. PMID 24166207, doi:10.1002/jat.2949.
7. Meek ME, Palermo CM, Bachman AN, North CM, Lewis RJ (2014). Mode of action human relevance
   (species concordance) framework: evolution of the Bradford Hill considerations and comparative
   analysis of weight of evidence. *J Appl Toxicol* 34(6):595-606. PMID 24777878,
   doi:10.1002/jat.2984.
8. Villeneuve DL, Crump D, Garcia-Reyero N, et al. (2014). Adverse outcome pathway (AOP)
   development I: strategies and principles. *Toxicol Sci* 142(2):312-320. PMID 25466378,
   doi:10.1093/toxsci/kfu199.
9. Knapen D, Angrish MM, Fortin MC, et al. (2018). Adverse outcome pathway networks I: development
   and applications. *Environ Toxicol Chem* 37(6):1723-1733. PMID 29488651, doi:10.1002/etc.4125.
10. Villeneuve DL, Angrish MM, Fortin MC, et al. (2018). Adverse outcome pathway networks II:
    network analytics. *Environ Toxicol Chem* 37(6):1734-1748. PMID 29492998, doi:10.1002/etc.4124.
11. Wittwehr C, Aladjov H, Ankley G, et al. (2017). How adverse outcome pathways can aid the
    development and use of computational prediction models for regulatory toxicology. *Toxicol Sci*
    155(2):326-336. PMID 27994170, doi:10.1093/toxsci/kfw207.
12. Conolly RB, Ankley GT, Cheng W, et al. (2017). Quantitative adverse outcome pathways and their
    application to predictive toxicology. *Environ Sci Technol* 51(8):4661-4672. PMID 28355063,
    doi:10.1021/acs.est.6b06230.
13. Spinu N, Bal-Price A, Cronin MTD, Enoch SJ, Madden JC, Worth AP (2020). Quantitative adverse
    outcome pathway (qAOP) models for toxicity prediction. *Arch Toxicol* 94(5):1497-1510.
    PMID 32424443, doi:10.1007/s00204-020-02774-7.
14. Spinu N, Cronin MTD, Lao J, et al. (2022). Probabilistic modelling of developmental
    neurotoxicity based on a simplified adverse outcome pathway network. *Comput Toxicol* 21:100206.
    PMID 35211661, doi:10.1016/j.comtox.2021.100206.
15. Perkins EJ, Ashauer R, Burgoon L, et al. (2019). Building and applying quantitative adverse
    outcome pathway models for chemical hazard and risk assessment. *Environ Toxicol Chem*
    38(9):1850-1865. PMID 31127958, doi:10.1002/etc.4505.
16. Burgoon LD, Angrish M, Garry MR, et al. (2020). Predicting the probability that a chemical
    causes steatosis using adverse outcome pathway Bayesian networks (AOPBNs). *Risk Anal*
    40(3):512-523. PMID 31721239, doi:10.1111/risa.13423.
17. Jaworska JS, Natsch A, Ryan C, Strickland J, Ashikaga T, Miyazawa M (2015). Bayesian integrated
    testing strategy (ITS) for skin sensitization potency assessment. *Arch Toxicol*
    89(12):2355-2383. PMID 26612363, doi:10.1007/s00204-015-1634-2.
18. Jaworska J, Dancik Y, Kern P, Gerberick F, Natsch A (2014). Open source software implementation
    of an integrated testing strategy for skin sensitization potency based on a Bayesian network.
    *ALTEX* 31(3):339-342. PMID 24687303, doi:10.14573/altex.1310151.
19. Moe SJ, Wolf R, Xie L, Landis WG, Kotamäki N, Tollefsen KE (2021). Quantification of an adverse
    outcome pathway network by Bayesian regression and Bayesian network modeling. *Integr Environ
    Assess Manag* 17(1):147-164. PMID 32965776, doi:10.1002/ieam.4348.
20. Guyatt GH, Oxman AD, Akl EA, et al. (2011). GRADE guidelines: 1. Introduction - GRADE evidence
    profiles and summary of findings tables. *J Clin Epidemiol* 64(4):383-394. PMID 21195583,
    doi:10.1016/j.jclinepi.2010.04.026.
21. Rooney AA, Boyles AL, Wolfe MS, Bucher JR, Thayer KA (2014). Systematic review and evidence
    integration for literature-based environmental health science assessments. *Environ Health
    Perspect* 122(7):711-718. PMID 24755067, doi:10.1289/ehp.1307972.
22. Woodruff TJ, Sutton P (2014). The Navigation Guide systematic review methodology: a rigorous and
    transparent method for translating environmental health science into better health outcomes.
    *Environ Health Perspect* 122(10):1007-1014. PMID 24968373, doi:10.1289/ehp.1307175.
23. Rhomberg LR, Goodman JE, Bailey LA, et al. (2013). A survey of frameworks for best practices in
    weight-of-evidence analyses. *Crit Rev Toxicol* 43(9):753-784. PMID 24040995,
    doi:10.3109/10408444.2013.832727.
24. Smith MT, Guyton KZ, Gibbons CF, et al. (2016). Key characteristics of carcinogens as a basis
    for organizing data on mechanisms of carcinogenesis. *Environ Health Perspect* 124(6):713-721.
    PMID 26600562, doi:10.1289/ehp.1509912.
25. Wild CP, Cogliano VJ (2022). The Monographs Programme of the International Agency for Research
    on Cancer: a brief history of its Preamble. *ALTEX* 39(1). PMID 34164695,
    doi:10.14573/altex.2004081.
26. VanderWeele TJ (2016). Mediation analysis: a practitioner's guide. *Annu Rev Public Health*
    37:17-32. PMID 26653405, doi:10.1146/annurev-publhealth-032315-021402.
27. Lawlor DA, Tilling K, Davey Smith G (2016). Triangulation in aetiological epidemiology. *Int J
    Epidemiol* 45(6):1866-1886. PMID 28108528, doi:10.1093/ije/dyw314.
28. Hernán MA, Sauer BC, Hernández-Díaz S, Platt R, Shrier I (2016). Specifying a target trial
    prevents immortal time bias and other self-inflicted injuries in observational analyses. *J Clin
    Epidemiol* 79:70-75. PMID 27237061, doi:10.1016/j.jclinepi.2016.04.014.
29. Textor J, Hardt J, Knüppel S (2011). DAGitty: a graphical tool for analyzing causal diagrams.
    *Epidemiology* 22(5):745. PMID 21811114, doi:10.1097/EDE.0b013e318225c2be.
30. Shrier I, Platt RW (2008). Reducing bias through directed acyclic graphs. *BMC Med Res Methodol*
    8:70. PMID 18973665, doi:10.1186/1471-2288-8-70.
31. Shao K, Kim S, Han J, et al. (2023). Joint learning-based causal relation extraction from
    biomedical literature. *J Biomed Inform* 139:104318. PMID 36781035,
    doi:10.1016/j.jbi.2023.104318.

Not retrieved through the connector, cited by standard bibliographic identity:

32. Pearl J (2009). *Causality: Models, Reasoning, and Inference*, 2nd edition. Cambridge University
    Press.
33. Shpitser I, Pearl J (2006). Identification of joint interventional distributions in recursive
    semi-Markovian causal models. *Proceedings of the 21st AAAI Conference on Artificial
    Intelligence*, 1219-1226.
34. Collier AC (2003). The role of structured expert judgment in integrated risk assessment. *Human
    and Ecological Risk Assessment* 9(4):971-987. doi:10.1080/713610016. (Cited by the application
    at `app.py:2014-2016`.)
35. OECD. *Users' Handbook supplement to the Guidance Document for developing and assessing Adverse
    Outcome Pathways*, OECD Series on Testing and Assessment No. 233, and
    ENV/JM/MONO(2016)12, quoted verbatim in `backend/assessment/prompts.py` and
    `backend/assessment/essentiality.py`.

---

*End of report. Prepared for the Ponder full-scope audit, lane CA (causal framework), 2026-12-02.*
