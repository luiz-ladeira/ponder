# Ponder — LLM Pipeline Improvement Roadmap

**Status:** design / research track (forward-looking).
**Scope:** the LLM/agentic pipeline that turns a KER structure + Open-Access
literature into a grounded, qualitatively-rated AOP-Wiki KER-page evaluation.
**Companion docs:** `ROADMAP.md` (product backlog), `docs/PHASES.md` (build
history & design decisions), `ARCHITECTURE.md` (system diagrams).

This document is written to be **paused and resumed**. Each phase is
self-contained: goal → why (with literature) → checklist → codebase touchpoints
→ definition of done → dependencies. Work the checklists in order within a
phase; phases A–B are the highest-leverage and mostly independent, C–F build on
them. A running "resume here" pointer is at the very bottom.

> **Framework-alignment placeholder.** The request notes a specific
> domain-specific *structured-relationship framework / standard* will be named
> later. Everywhere that standard would change behaviour is tagged
> **`⟦FRAMEWORK-HOOK⟧`** so it can be found with a single search. Phase D and
> Phase F are where it lands; the hooks elsewhere are seams to wire it through.

---

## 0. What the tool is (baseline, so the roadmap has a fixed reference)

**Ponder** is an agentic system that evaluates the causality of a single
**Key Event Relationship (KER)** in an Adverse Outcome Pathway, reproducing the
structure of an AOP-Wiki KER page one *topic module* at a time, per the OECD AOP
Developers' Handbook. It rates three axes qualitatively — **biological
plausibility** (§3G-i), **empirical support / by-species concordance** (§3G-ii),
and **quantitative understanding** (§3I) — plus a BP-anchored overall Weight of
Evidence. There are no numeric scores and no weighting formula; ratings are
ordinal (High / Moderate / Low / Not Specified) and are *reasoned*, not counted.

### Pipeline (current)

```
AOP-Wiki structure (snapshot / native JSON, fail-loud on stub)
  → mechanism-focused Europe PMC query   [LLM, 2-step: extract mechanism → build boolean query]
  → retrieve OA full-text (Europe PMC), 404-backfill
  → JATS chunk (table/figure-aware, section-tagged, provenance-preserving)
  → hybrid BM25 + MiniLM-embedding passage index
  → evidence-gathering loop              [Gemini function-calling: retrieve_passages + add_grounded_statement]
       · verbatim span verification (no-quote-without-span) + fuzzy re-anchoring
       · gather-to-target across many papers; stall guard
  → per-species StudyEvidenceRecord extraction (concordance; each numeric field span-grounded)
  → per-paper structural context (Methods quality, Discussion overstatement — credibility)
  → per-topic qualitative verdict        [Gemini, temp 0, one call/axis; Handbook descriptors verbatim]
       · deterministic gates (admissibility, supporting-evidence gate, ordinal cross-check)
       · BP-anchored overall roll-up; sticky human overrides
  → prose / applicability / synthesis topics
  → PRISMA accounting + grounding funnel
  → DuckDB (PonderDB) persistence
  → HTML / Markdown / XSD-valid XML reports + React UI (accept/reject human-in-the-loop)
```

### Load-bearing properties to preserve

- **No-quote-without-span** invariant (verbatim verification in code).
- **AOP-Wiki = structure only** (its causality ratings are never read).
- **Qualitative, reasoned ratings** (no numeric score, no formula).
- **Uncertainties always explicit**; counter-evidence surfaced, never a gate.
- **Human-in-the-loop** over evidence inclusion; sticky overrides.
- **Bounded evidence base** honesty (OA subset, caps, date window).

### Intended use case

A **triage / helper** for AOP developers and toxicologists: rapidly assemble a
grounded, Handbook-shaped first-pass KER evaluation from the Open-Access
literature that an expert then audits, corrects, and signs off. Explicitly **not**
a guideline-compliant OECD evaluation and **not** an exhaustive systematic review.

### The two structural gaps this roadmap attacks

1. **Grounding proves the *quote* exists, not that the *claim* is entailed by
   it.** A statement can carry a real verbatim span whose text does not actually
   support the claim the model attached to it (the *correctness ≠ faithfulness*
   distinction — Gao et al. 2023; "Correctness is not Faithfulness in RAG
   Attributions"). Nothing currently checks entailment.
2. **"Confidence" is a source count, not a calibrated estimate.** Both
   `evidence_confidence` and the `ordinal_cross_check` anchor derive purely from
   *number of independent sources* (0→Insufficient/NotSpecified, 1→Low, 2→Moderate,
   ≥3→High). There is no model-uncertainty signal, no self-consistency, no
   calibration against ground truth. See `verdict_engine.py:_parse_confidence`,
   `ordinal_cross_check`.

Phases A and B target these two gaps directly and are where the roadmap starts.

---

## Phase A — Extraction faithfulness & claim verification

**Goal.** Guarantee that every admitted statement is not just *span-verified* but
*entailment-verified*: the quote actually supports the claim, and the passage is
in-scope for this KER. Raise extraction precision without losing yield.

**Why (literature).**
- Verbatim citation existence ≠ the cited text supporting the claim. Attribution
  work separates **citation correctness** from **citation faithfulness** and shows
  correctness alone is insufficient for trust (Gao et al. 2023, *Enabling LLMs to
  Generate Text with Citations* / ALCE, EMNLP 2023; "Correctness is not Faithfulness
  in RAG Attributions", 2024).
- **Atomic decomposition** makes each claim independently checkable so a
  partially-supported compound claim can't pass as fully supported (Min et al.
  2023, *FActScore*, EMNLP; Wei et al. 2024, *Long-form factuality* / SAFE).
- **Faithfulness-as-verification**: break a response into assertions and verify
  each against the source (Es et al. 2024, *RAGAS*, EACL — the Faithfulness metric).
- Cross-encoder **reranking** materially improves the candidate pool over a
  bi-encoder + BM25 hybrid (standard IR result; relevant to `passage_store.py`).

**Checklist.**
- [ ] **A1. Entailment gate on `add_grounded_statement`.** After the span
      verifies, run a cheap entailment check "*does this quote support this claim?*"
      (NLI model or a constrained LLM judge). Reject / downgrade `supports` when the
      quote is topically related but not entailing. Record the verdict + a rationale
      on the statement.
- [ ] **A2. Atomic claim decomposition.** Split compound claims into atomic
      sub-claims at extraction time; ground and entailment-check each atom
      separately; store them linked to the parent. Report the supported-atom ratio.
- [ ] **A3. Scope/relevance filter.** A retrieved passage can be verbatim yet
      off-link (about the upstream KE alone, or a different pathway). Add a
      KER-scope relevance classifier before admission (the SYSTEM prompt already
      *asks* for scope discipline — make it an enforced gate, not a request).
- [ ] **A4. Cross-encoder reranker** over the hybrid retrieval hits in
      `PassageStore.retrieve` (rerank the top-N BM25+embedding union) so the agent
      sees better candidates per `retrieve_passages` call.
- [ ] **A5. Reference-existence / provenance guard** (promote `ROADMAP.md`
      Phase-8 "hallucinated-reference check" to a hard post-check): assert every
      cited PMCID in every rendered reference resolves to an actually-retrieved
      paper in `articles_metadata` / `pmcids_retrieved`. Fail loudly on a phantom.
- [ ] **A6. Instrument the new funnel stages** into `prisma_*` (candidate →
      span-verified → entailment-verified → scope-passed → admitted) so the Review
      tab shows where statements are lost.

**Touchpoints.** `assessment/assessor.py` (`_tool_add_statement`, `_tool_retrieve`,
`_build_tools`), `retrieval/passage_store.py`, `assessment/grounding_diagnostics.py`,
`synthesis/prisma.py`, `models/evaluation.py` (`GroundedStatement` — add
`entailment_verdict`, `atomic_claims`).

**Definition of done.** Statements carry an entailment verdict; a measured share
of previously-admitted-but-unentailed statements is now rejected/flagged; the
funnel exposes each new stage; yield regression is quantified on ≥3 real KERs.

**Depends on.** Nothing. Start here.

---

## Phase B — Confidence estimation & calibration

**Goal.** Replace "confidence = source count" with a **calibrated, multi-signal**
confidence at two levels — per **statement** and per **rating** — and make the
number *mean something* (measured against a gold set), including principled
**abstention**.

**Why (literature).**
- **Verbalized confidence** is usable but often miscalibrated/overconfident; elicit
  it deliberately and calibrate it (Tian et al. 2023, *Just Ask for Calibration*,
  EMNLP; Xiong et al. 2024, *Can LLMs Express Their Uncertainty?*, ICLR).
- **Self-evaluation / P(True)**: models can estimate the probability their own
  answer is correct (Kadavath et al. 2022, *Language Models (Mostly) Know What
  They Know*).
- **Sampling-based / semantic uncertainty**: disagreement across sampled
  generations, clustered by meaning, is a strong unsupervised reliability signal
  (Wang et al. 2023, *Self-Consistency*, ICLR; Kuhn et al. 2023, *Semantic
  Uncertainty*, ICLR; Farquhar et al. 2024, *Detecting hallucinations… using
  semantic entropy*, **Nature** 630:625–630).
- **Black-box consistency checks** for factuality without labels (Manakul et al.
  2023, *SelfCheckGPT*, EMNLP).
- The design already asserts two orthogonal axes (rating vs data-quality/quantity,
  after Collier 2003). Keep that split but populate the *model/epistemic* axis from
  real signals instead of a source count.

**Checklist.**
- [ ] **B1. Per-statement confidence** = a small ensemble of signals: (a)
      entailment score from A1, (b) verbalized confidence from the extractor, (c)
      source agreement (do other papers corroborate this atom?), (d) study-type /
      credibility weight from `paper_contexts`. Combine into a documented score.
- [ ] **B2. Per-rating confidence via self-consistency.** Sample the verdict step
      *k* times (or an *n*-model ensemble) per rated axis; measure rating agreement
      → a confidence band on H/M/L. This also operationalises the
      `test_verdict_variance` concern the project already tracks.
- [ ] **B3. Semantic-entropy option** for narrative/claim confidence where
      free-text varies (cluster by meaning, then entropy) — cheaper than full
      resampling if using probe-style estimation.
- [ ] **B4. Two-axis uncertainty, explicit.** Keep `evidence_confidence`
      (aleatoric: data quality/quantity) **and** add `model_confidence`
      (epistemic: reasoning/agreement). Report both; never collapse them.
- [ ] **B5. Selective prediction / abstention.** When combined confidence <
      threshold, emit *Not Specified — low confidence, needs expert* rather than a
      shaky rating. Make the threshold a Setting.
- [ ] **B6. Calibration harness.** Build a small expert-labelled gold set (feeds
      Phase F); measure **ECE**, reliability diagrams, and selective-risk /
      coverage curves; publish the confidence method's measured calibration in the
      docs. A confidence number without a calibration measurement is decoration.

**Touchpoints.** `assessment/verdict_engine.py` (`_parse_confidence`,
`ordinal_cross_check`, `_llm_topic_verdict`, `EVIDENCE_CONFIDENCE_RUBRIC`),
`models/evaluation.py` (`ConsiderationResult`, `TopicResult`, `EvidenceConfidence`),
`llm_config.py` (sampling config), new `assessment/confidence.py`,
`tests/unit/test_verdict_engine.py` / `test_concordance.py`.

**Definition of done.** Every rating carries a calibrated confidence band and an
abstention flag; both uncertainty axes render; ECE/selective-risk are measured on
the gold set and reported; source-count confidence is retired (or kept only as one
input signal).

**Depends on.** A1 (entailment score is a confidence input). B6 shares the gold
set with Phase F.

---

## Phase C — Multi-agent architecture & orchestration

**Goal.** Turn the monolithic gather-loop + single verdict call into **explicit,
role-specialised agents** connected by a typed orchestration graph — improving
verifiability, modularity, resumability, and cost/quality routing.

**Why (literature).**
- Role-specialised LLM agents collaborating through structured workflows are the
  established motif (Li et al. 2023, *CAMEL*; Wu et al. 2023, *AutoGen*; Hong et
  al. 2024, *MetaGPT*; Qian et al. 2024, *ChatDev*). Surveys catalogue the
  recurring roles — planner, executor, **critic/verifier**, judge, aggregator —
  and orchestration patterns (routing, reflection, critique, tool handoff): Guo et
  al. 2024, *LLM-based Multi-Agents: A Survey* (IJCAI); *A Survey on LLM-based
  Multi-Agent Systems* (2024); *Towards Scientific Intelligence: A Survey of
  LLM-based Scientific Agents* (2025).
- **Critic/verifier agents** that score and filter/refine candidate outputs
  improve reliability over single-pass generation; making execution explicit via
  graphs / state machines / LM-programs improves auditability and enables
  automated workflow optimisation.
- **Chain-of-Verification** — draft → generate verification questions → answer them
  against evidence → finalise — measurably reduces hallucination (Dhuliawala et al.
  2023, ACL Findings 2024). **Self-Refine** and **Reflexion** are the iterative
  self-critique analogues (Madaan et al. 2023; Shinn et al. 2023).

**Checklist.**
- [ ] **C1. Name the roles as discrete, contracted LLM steps** (each its own
      prompt + I/O schema): **Query-Planner** (mechanism → per-axis decomposed
      queries + reformulation), **Extractor** (grounded statements — exists),
      **Verifier/Critic** (entailment + scope + counter-evidence adequacy — new,
      from Phase A), **Grader** (per-axis verdict — exists, isolate it),
      **Aggregator** (overall WoE + cross-axis uncertainty synthesis),
      **QA/Meta-reviewer** (ref-existence, PRISMA sanity, missing-counter flags).
- [ ] **C2. Chain-of-Verification on the Grader.** For each rated axis: draft
      rating → derive verification questions *from the verbatim Handbook descriptor*
      → answer each against the grounded evidence → finalise. Log the Q/A trail.
- [ ] **C3. Dedicated counter-evidence (falsification) agent.** An adversarial pass
      that actively tries to break each axis (alternative mechanism, upstream-without-
      downstream, negative/critical studies). Today this is folded into the gather
      loop's instructions — weak; make it a first-class step feeding uncertainties.
- [ ] **C4. Explicit orchestration graph / state machine.** Replace the single
      `assess()` loop with a typed pipeline of named stages, each with inputs,
      outputs, and a completion event. Benefits: per-stage caching & resumability,
      **structured step-complete events** (fixes `ROADMAP.md` Phase-5 regex-driven
      progress icons), and unit-testable stages.
- [ ] **C5. Model routing / tiering.** Cheap model for extraction & structural
      summaries; stronger model (or ensemble) for Grader/Critic/CoVe. Wire through
      `llm_config.py`; keep provider-agnostic seams.
- [ ] **C6. Keep the no-quote-without-span invariant and human-in-the-loop intact**
      across the refactor (regression-guard them).

**Touchpoints.** `assessment/assessor.py`, `assessment/verdict_engine.py`,
`assessment/topic_engine.py`, `agent/orchestrator.py`, `api/app.py` (SSE →
structured events), `llm_config.py`, new `agent/graph.py` (or a small internal
pipeline abstraction).

**Definition of done.** Stages are separately invocable, cached, and tested; the
Grader runs CoVe; a falsification agent contributes to every rated axis; the
frontend consumes real step-complete events; both invariants still hold.

**Depends on.** A (Verifier/Critic reuses the entailment gate). Pairs naturally
with B2 (ensemble/self-consistency lives in the Grader stage).

---

## Phase D — Structured concordance & relationship rigor  ⟦FRAMEWORK-HOOK⟧

**Goal.** Make the *relational* extraction (by-species dose/temporal/incidence
concordance — the empirical-support core) **schema-constrained, normalised, and
computed**, and expose the seams where the to-be-named structured-relationship
standard attaches.

**Why (literature).**
- Schema-guided / constrained structured extraction from scientific text with LLMs
  is now well established (Dagdelen, Dunn et al. 2024, *Structured information
  extraction from scientific text with large language models*, **Nature
  Communications** 15:1418; and the fine-tuned-LLM lineage, arXiv:2212.05238).
  Constrained JSON-schema decoding + per-field grounding raises extraction
  precision — the project already grounds each numeric field's span
  (`study_extractor.py`); the next step is *normalisation* and *computed*
  concordance.
- **Scientific claim verification** frames each KER assertion as claim ↔ evidence
  with an explicit label (Wadden et al. 2020, *SciFact: Fact or Fiction*, EMNLP;
  SciFact-Open lineage) — a natural template for a structured-relationship rubric.
- Domain benchmarks for biomedical relation extraction (zero-shot LLM RE
  benchmarks, 2024–2025) give evaluation baselines for D/F.

**Checklist.**
- [ ] **D1. Constrained decoding for `StudyEvidenceRecord`.** Enforce the JSON
      schema on extraction (not just parse-and-hope); keep per-field verbatim
      grounding; drop ungrounded fields (already done) but also validate types/units.
- [ ] **D2. Unit & scale normalisation.** Canonicalise dose (mg/kg, µM…), time
      (→ common unit), incidence (→ fraction) so values are *comparable* across
      records, with the raw verbatim span retained for provenance.
- [ ] **D3. Deterministic concordance computation.** Once normalised, compute
      dose / temporal / incidence concordance *in Python* per species, then hand the
      **computed** table to the Grader to *reason over* — instead of asking the LLM
      to both compute and judge. Improves reproducibility and offloads arithmetic.
- [ ] **D4. `⟦FRAMEWORK-HOOK⟧` — relationship-schema adapter.** Introduce a
      pluggable adapter so the evaluation methodology maps 1:1 onto the named
      standard. The wiring seams are already localised:
      - rated axes & topic set → `assessment/topics.py` (`TOPIC_REGISTRY`);
      - the rubric text → the **verbatim descriptor constants** in
        `assessment/prompts.py` / `becker_rubric.py`;
      - the evidence requirements & gates → `verdict_engine.py`;
      - the export contract → `synthesis/xml_builder.py` (XSD) + the
        `vendor-specific` superset.
      Define the adapter interface now; fill the concrete mapping once the standard
      is named.
- [ ] **D5. Machine-readable evidence graph.** Emit the claim ↔ atom ↔ span ↔
      paper ↔ axis ↔ rating structure as JSON-LD/RDF for downstream reuse and to
      align with the structured-relationship framework's data model
      (feeds `ROADMAP.md` Phase-6 DB build-out and Phase E reporting).

**Touchpoints.** `assessment/study_extractor.py`, `assessment/prompts.py`
(`build_empirical_support_prompt`), `assessment/topics.py`,
`assessment/becker_rubric.py`, `synthesis/xml_builder.py`, `models/evaluation.py`
(`StudyEvidenceRecord`).

**Definition of done.** Concordance is computed deterministically from normalised,
grounded values and merely *interpreted* by the LLM; the adapter interface exists
with the named-standard mapping stubbed at every hook; an evidence-graph export
renders.

**Depends on.** A (grounded atoms), C (Grader stage consumes the computed table).
**This is the primary landing zone for the named framework.**

---

## Phase E — Reporting output & user experience

**Goal.** Make the report and UI communicate *grounding, confidence, and
provenance* transparently, and close the known reporting gaps — now backed by the
verifier and calibrated confidence from A/B.

**Why.** Trust in an attributed, rated output requires the user to *see* the
evidence and *how sure* the system is — the attribution and calibration literature
above (Gao et al. 2023; Tian et al. 2023; Farquhar et al. 2024) motivates
surfacing per-claim support and per-rating confidence, not hiding them behind a
single label. The project's own honesty stance (bounded evidence base) extends
naturally to honesty about *confidence*.

**Checklist.**
- [ ] **E1. Per-statement & per-rating confidence in report + UI** (from B). Replace
      the source-count `evidence_confidence` display with the calibrated band + the
      abstention flag; show both uncertainty axes.
- [ ] **E2. Click-through provenance.** Click a claim → highlight the verbatim span
      in its source paragraph context. The offsets already exist
      (`PassageSpan.char_start/char_end`); surface them. Highest-value trust feature.
- [ ] **E3. Close open `ROADMAP.md` Phase-3 items, upgraded.** Render
      supporting/counter **counts** *and* the entailment verdicts per topic; render
      the **rating rationale** (now the CoVe Q/A trail from C2), not just a narrative.
- [ ] **E4. "What would change this rating" note.** A short sensitivity line per
      axis (e.g. "one concordant fish study would move Moderate→High") — actionable
      for the expert deciding what evidence to add.
- [ ] **E5. Confirmation gates + live structured progress** (from C4): let the user
      inspect the generated query before retrieval, and drive phase icons from real
      completion events instead of SSE-log regex.
- [ ] **E6. Evidence-graph export in the UI** (from D5): downloadable JSON-LD/RDF
      of the claim-evidence graph, plus the existing HTML/MD/XML.
- [ ] **E7. Report the confidence method + its measured calibration** (from B6) in
      the methodology block — same honesty discipline as the coverage caveats.

**Touchpoints.** `frontend/src/components/EvaluationPanel.tsx`, `StatementCard.tsx`,
`EvaluationPanel`/`ReviewPanel`, `synthesis/report.py`, `api/app.py` (HTML report +
SSE), `frontend/src/App.tsx` (phase tracker, confirmation gates).

**Definition of done.** A reader can trace any claim to a highlighted source span,
see calibrated confidence + abstention per axis, read the verification rationale,
and export the evidence graph; progress UI is event-driven.

**Depends on.** A, B, C4, D5.

---

## Phase F — Evaluation methodology & framework-alignment audit  ⟦FRAMEWORK-HOOK⟧

**Goal.** Establish a rigorous, repeatable evaluation of the *whole pipeline* and
audit its alignment to the named structured-relationship standard.

**Why (literature).**
- Automated evaluation via **LLM-as-judge** correlates with human preference in
  aggregate but carries **position, verbosity, and self-enhancement biases** — use
  it with human anchoring, multiple judges, and bias controls (Zheng et al. 2023,
  *Judging LLM-as-a-Judge with MT-Bench*, NeurIPS; Li et al. 2024, *From Generation
  to Judgment*, survey; and biomedical *LLMs-as-the-Judge* RE evaluation work, 2025).
- Metrics come from the faithfulness/attribution/factuality literature already
  cited (ALCE citation correctness *and* faithfulness; FActScore atomic precision;
  RAGAS faithfulness; SciFact claim verification).

**Checklist.**
- [ ] **F1. Gold benchmark set.** Expert-adjudicated KER ratings + a labelled
      claim↔evidence set (shared with B6). Include thin-evidence KERs (`ROADMAP.md`
      Phase-7 "underreported KERs").
- [ ] **F2. Metric suite.** Grounding faithfulness (entailment rate),
      citation correctness **and** faithfulness (ALCE-style), extraction precision/
      recall vs gold, rating concordance with experts (weighted κ), calibration
      (ECE, selective risk), reproducibility variance (extend
      `test_verdict_variance`).
- [ ] **F3. LLM-as-judge with guardrails.** Automate scoring where human labels are
      scarce, but control position/verbosity/self-enhancement bias (randomise order,
      length-normalise, avoid same-model self-grading, report judge–human agreement).
- [ ] **F4. Benchmark vs AOP-Wiki** (`ROADMAP.md` Phase-7): concordance of Ponder
      ratings with OECD-endorsed KER evaluations; characterise where and why it
      diverges. AOP-Wiki stays structure-only as input; its ratings are used *only*
      as an external evaluation reference here, never fed into assessment.
- [ ] **F5. `⟦FRAMEWORK-HOOK⟧` — alignment audit.** Once the standard is named, map
      every rated axis, descriptor, and evidence requirement to it; enumerate
      divergences and decide keep/adapt for each; encode the mapping in the D4
      adapter. This is the explicit "fill-in-later" deliverable.

**Touchpoints.** `tests/` (new `tests/eval/` harness), `assessment/*` (instrument
for metric capture), the D4 adapter, a small gold-set fixture store.

**Definition of done.** A one-command eval run reports the metric suite against the
gold set; AOP-Wiki concordance is quantified; the named-standard alignment map is
written and wired into the adapter.

**Depends on.** A, B (calibration), D (adapter + evidence graph). F1's gold set is
the long-pole — start collecting it early, in parallel with A/B.

---

## Dependencies & suggested sequencing

```
A (faithfulness)  ─────────────┐
   │                           ├──► E (reporting/UX)
B (confidence) ──┐             │
   │             ├──► C (agents/orchestration) ─┘
   │             │        │
   └─────────────┘        └──► D (concordance + FRAMEWORK adapter) ──► F (eval + FRAMEWORK audit)
                                                                          ▲
   gold set (F1/B6) collected in parallel from the start ────────────────┘
```

- **Start:** A, then B (A1's entailment score feeds B1). Both are mostly
  independent of the rest and fix the two structural gaps.
- **Then:** C (reuses A's verifier; hosts B2's self-consistency).
- **Then:** D (the framework landing zone) → E (surface everything) → F (measure &
  audit).
- **In parallel throughout:** collect the F1/B6 gold set — it gates calibration and
  every quantitative claim.

## Cross-session resume pointer

> **Resume here:** _not started_ — begin at **Phase A, item A1** (entailment gate).
> Update this line at the end of each session (e.g. "A1–A3 done; next A4").

---

## References

**Multi-agent LLM systems & orchestration**
- Li, G. et al. (2023). *CAMEL: Communicative Agents for "Mind" Exploration of Large Scale Language Model Society.* NeurIPS 2023. arXiv:2303.17760.
- Wu, Q. et al. (2023). *AutoGen: Enabling Next-Gen LLM Applications via Multi-Agent Conversation.* arXiv:2308.08155.
- Hong, S. et al. (2024). *MetaGPT: Meta Programming for a Multi-Agent Collaborative Framework.* ICLR 2024. arXiv:2308.00352.
- Qian, C. et al. (2024). *ChatDev: Communicative Agents for Software Development.* ACL 2024.
- Guo, T. et al. (2024). *Large Language Model based Multi-Agents: A Survey of Progress and Challenges.* IJCAI 2024. arXiv:2402.01680.
- *A Survey on LLM-based Multi-Agent Systems: Recent Advances and New Frontiers* (2024). arXiv:2412.17481.
- *Towards Scientific Intelligence: A Survey of LLM-based Scientific Agents* (2025). arXiv:2503.24047.

**Self-verification & iterative critique**
- Dhuliawala, S. et al. (2023). *Chain-of-Verification Reduces Hallucination in Large Language Models.* ACL Findings 2024. arXiv:2309.11495.
- Wang, X. et al. (2023). *Self-Consistency Improves Chain of Thought Reasoning in Language Models.* ICLR 2023. arXiv:2203.11171.
- Madaan, A. et al. (2023). *Self-Refine: Iterative Refinement with Self-Feedback.* NeurIPS 2023.
- Shinn, N. et al. (2023). *Reflexion: Language Agents with Verbal Reinforcement Learning.* NeurIPS 2023.

**Confidence, calibration & hallucination detection**
- Kadavath, S. et al. (2022). *Language Models (Mostly) Know What They Know.* arXiv:2207.05221.
- Tian, K. et al. (2023). *Just Ask for Calibration: Strategies for Eliciting Calibrated Confidence Scores from LLMs Fine-Tuned with Human Feedback.* EMNLP 2023.
- Xiong, M. et al. (2024). *Can LLMs Express Their Uncertainty? An Empirical Evaluation of Confidence Elicitation in LLMs.* ICLR 2024. arXiv:2306.13063.
- Kuhn, L. et al. (2023). *Semantic Uncertainty: Linguistic Invariances for Uncertainty Estimation in NLG.* ICLR 2023.
- Farquhar, S. et al. (2024). *Detecting hallucinations in large language models using semantic entropy.* Nature 630, 625–630.
- Manakul, P. et al. (2023). *SelfCheckGPT: Zero-Resource Black-Box Hallucination Detection.* EMNLP 2023.

**Structured extraction, attribution & factuality**
- Min, S. et al. (2023). *FActScore: Fine-grained Atomic Evaluation of Factual Precision in Long-Form Text Generation.* EMNLP 2023.
- Wei, J. et al. (2024). *Long-form factuality in large language models* (SAFE). arXiv:2403.18802.
- Gao, T. et al. (2023). *Enabling Large Language Models to Generate Text with Citations* (ALCE). EMNLP 2023.
- Es, S. et al. (2024). *RAGAS: Automated Evaluation of Retrieval Augmented Generation.* EACL 2024.
- *Correctness is not Faithfulness in RAG Attributions* (2024). arXiv:2412.18004.
- Dagdelen, J., Dunn, A. et al. (2024). *Structured information extraction from scientific text with large language models.* Nature Communications 15:1418. (See also arXiv:2212.05238.)
- Wadden, D. et al. (2020). *Fact or Fiction: Verifying Scientific Claims* (SciFact). EMNLP 2020.

**LLM-as-judge (evaluation)**
- Zheng, L. et al. (2023). *Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena.* NeurIPS 2023.
- Li, D. et al. (2024). *From Generation to Judgment: Opportunities and Challenges of LLM-as-a-Judge.* arXiv:2411.16594.

**Domain (already in-repo)**
- OECD (2018+). *Users' Handbook supplement to the Guidance Document for developing and assessing AOPs* (AOP Developers' Handbook): §3 topics, Annex 1/2 descriptors.
- Becker, R.A. et al. (2015). *Increasing scientific confidence in adverse outcome pathways.*
- Collier, Z.A. (2003). Evidence-confidence framing (data quality vs. linkage strength).
- Phillips, C.V. & Goodman, K.J. (2004). *The missed lessons of Sir Austin Bradford Hill.*
- Hill, A.B. (1965). *The environment and disease: association or causation?*

> Note on citations: arXiv identifiers are given where confidently known; some
> venue/year details should be re-verified before external publication. Several
> 2025–2026 preprints surfaced in the literature scan are omitted here pending a
> stability check — this list favours works with durable references.
