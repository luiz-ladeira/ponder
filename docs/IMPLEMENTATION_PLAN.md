# Implementation Plan — Handbook-Aligned KER Reporting
> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.

Running checklist for the redesign in `KER_handbook_alignment_design.md`. Built in
the doc's §8 order, one working increment per step. After **every** step the app
must stay green: backend imports + boots, `cd frontend && npm run build` passes,
existing stored evaluations still open, and `pytest` is green.

Status legend: ⬜ not started · 🔨 in progress · ✅ done · ⚠ deferred/flagged

---

## Core philosophy preserved (do not regress)

- Every claim grounded in a **verified verbatim span** (no-quote-without-span).
- Human accept/reject → **stale** → Gemini re-assess; ratings re-derived on demand.
- **Qualitative reasoning never counts** — no numeric scores, no weighting formula.
- AOP-Wiki = **structure only**; its causality ratings are never read.
- **Uncertainties mandatory** on every rated/prose/applicability topic.
- Tolerant DuckDB reads — new `EvaluationRecord` fields default sensibly when absent.

---

## Design-doc section → files touched

| Design § | What | Files |
|---|---|---|
| §1 Topic registry | `Topic`/`TopicKind` + 12-topic catalog | **new** `backend/assessment/topics.py` |
| §1 setup page | checkbox list + master toggle | `frontend/src/components/KerEntry.tsx`, **new** `TopicSelector` UI; `GET /topics` in `backend/api/app.py` |
| §1 plumbing | `topics_selected` | `backend/models/evaluation.py`, `backend/store/db.py` (tolerant read) |
| §2 retrieval | per-topic queries + BP window relax | `backend/assessment/assessor.py`, `backend/retrieval/epmc.py` |
| §3 evidence model | `StudyEvidenceRecord` | `backend/models/evaluation.py`; table-aware chunk `backend/retrieval/jats.py` |
| §4 TopicResult | per-topic output schema | `backend/models/evaluation.py` |
| §5 prompts | verbatim Handbook prompt library | **new** `backend/assessment/prompts.py` |
| §5 verdict | per-topic verdict loop | `backend/assessment/verdict_engine.py` |
| §5.10 roll-up | BP-anchored, QU replaces essentiality | `backend/assessment/verdict_engine.py` |
| §6 AOP-Wiki | native JSON + fail-loud + `aops_referencing` | `backend/ingestion/aopwiki.py` |
| §7 report | per-topic ordered render | `backend/synthesis/report.py`, `backend/api/app.py` (HTML), `frontend/.../EvaluationPanel.tsx` |
| XSD | populate QU / modulating / applicability | `backend/synthesis/xml_builder.py` |
| robustness | EPMC 503 surfaced as job state | `backend/retrieval/epmc.py`, `backend/api/app.py`, orchestrator |
| docs/tests | README, PHASES, tests | `README.md`, `docs/PHASES.md`, `tests/...` |

---

## New modules

- `backend/assessment/topics.py` — `TopicKind`, `Topic`, `TOPIC_REGISTRY` (12 topics), helpers
  (`selected_topics_with_deps`, `rated_topics`, lookups).
- `backend/assessment/prompts.py` — verbatim Handbook prompt strings (§5.1–§5.10) + builders.
- `backend/assessment/topic_engine.py` (introduced ~Step 2) — per-topic verdict orchestration
  producing `TopicResult`s, wrapping the existing grounded-statement loop.
- `backend/ingestion/aopwiki_native.py` (Step 4) — native content-negotiated JSON client +
  SPARQL fallback for `aops_referencing`.

---

## Build order (design §8) — increments

- ✅ **Step 0** — read code; write this plan.
- ✅ **Step 1** — Topic registry + `topics_selected` + setup checkboxes + `GET /topics`;
  orchestrator iterates selected topics (unselected simply don't render). _Done: 100 tests
  green, frontend builds, old rows read tolerantly._
- ✅ **Step 2** — Per-topic verdict engine; prompt library (§5.1 BP, §5.3 QU, §5.2 empirical
  descriptors verbatim); `TopicResult`; roll-up §5.10 (BP-anchored, QU replaces essentiality);
  essentiality removed from KER scope (read tolerantly); XSD quantitative-understanding
  populated + vendor-specific relocated so export is fully XSD-valid. _104 tests green;
  frontend builds; legacy essentiality rows open._
- ✅ **Step 3** — Applicability (§5.4) tax/sex/life-stage; DOA synthesis (§5.5); `ker_description`
  (§5.6); `modulating_factors` (§5.7); deterministic `evidence_strategy` (§5.8); tables with
  reference column + Europe PMC links + no-evidence note; XSD applicability + modulating-factors
  populated (NCBI taxonomy preserved in vendor-specific superset — XSD taxonomy-id is a GUID).
  _113 tests green; frontend builds; legacy rows open._
- ✅ **Step 4** — AOP-Wiki native JSON fix; stub fails loudly at the job/CLI level (fetch_ker
  still returns a stub for diagnostics); `aops_referencing` structural topic (§6) with SPARQL
  fallback noting snapshot lag. _123 tests green; frontend builds._
- ✅ **Step 5** — `StudyEvidenceRecord` w/ per-field spans; table/caption-aware JATS chunking;
  `empirical_support` real concordance (§5.2) species-by-species; BP window relax (§3G-i);
  per-topic queries (§2). _136 tests green; frontend builds; legacy rows open._
- ✅ **Step 6** — Report renderers (HTML + Markdown) + frontend panel in KER-page order; kept
  per-statement accept/reject→stale→re-assess for every rated topic; hardened EPMC 503/timeout into
  a user-facing job state. _140 tests green; frontend builds._

---

## Phase 7: Full-Paper Context + Chunk Grounding (Credibility Assessment Enhancement)

> **⚠ REMOVED / DEFERRED (later refactor).** The per-paper *credibility addendum* — the
> structural-summary layer (`structural_summary.py`, `PaperStructuralContext`,
> `MethodsQualityFlag`, `CredibilityAssessment`, `record.paper_contexts`), the per-axis
> context block injected into the rated-topic prompts, and the per-topic
> `credibility_assessment` output rendered in the report/UI — was **removed** from the
> live pipeline and **deferred to a future version** (see ROADMAP.md Phase 8 and
> `Ponder_release_roadmap.md` §2.2). The JATS chunker's section tagging
> (`QuotableChunk`, `SectionType`) was **kept** — it is load-bearing for the PassageStore
> and the applicability full-text scan, and is unrelated to the credibility judgement.
> The build-order checklist below is retained for historical context only.

**Objective:** Extend the JATS chunker and retrieval pipeline so Gemini can read a structural
summary of each paper (Methods quality, Results coherence, Discussion tone) without being able
to quote outside the quotable chunks, improving credibility reasoning while maintaining grounding.

**Scope:**
- New data models: `PaperStructuralContext`, `QuotableChunk`, `SectionType`, `MethodsQualityFlag`
- New modules: `backend/assessment/paper_context.py`, `backend/assessment/structural_summary.py`
- Extended JATS chunker: tag chunks by section (Methods, Results, Discussion, Conclusion, Table, Figure)
- Integration: retrieval pipeline fetches structural context + chunks; verdict engine passes both
  context summaries (for understanding) and grounded chunks (for citation) to Gemini
- New `CredibilityAssessment` field in `TopicResult` (per-topic credibility reasoning)
- Report rendering: display credibility assessment alongside rating narrative

**Key invariant:** Gemini reads structural summaries for understanding methods/results/discussion
quality, but can only QUOTE from the quotable chunks. This enables credibility reasoning while
maintaining the no-quote-without-span guarantee.

**Build order (Phase 7):**

- ✅ **Step 7.1** — Data models + structural summary module
  - ✅ Create `backend/assessment/paper_context.py`: `QuotableChunk`, `SectionType`, `MethodsQualityFlag`, `PaperStructuralContext`, `PaperContextCache`
  - ✅ Create `backend/assessment/structural_summary.py`: extractive/LLM-based summary generation via google.genai
  - ✅ Support three methods: "extractive" (fast, rule-based), "gemini" (LLM), "hybrid" (extractive + LLM fallback)
  - ✅ Methods quality flags: sample size, blinding, controls, duration (rule-based + LLM)
  - ✅ Discussion overstatement risk: low/moderate/high flag (rule-based + LLM)

- ✅ **Step 7.2** — Extend JATS chunker with section tags
  - ✅ Add `chunk_with_section_tags()` method to `JatsChunker` in `backend/retrieval/jats.py`
  - ✅ Emits `QuotableChunk` objects with `section_type` (Methods, Results, Discussion, Conclusion, Table, Figure, Other)
  - ✅ Infer section type from title; tag tables and figures with section context
  - ✅ Backward compatible: existing `chunk()` method unchanged

- ✅ **Step 7.3** — Integrate context into retrieval pipeline
  - ✅ Add `fetch_and_contextualize_paper()` to `backend/retrieval/epmc.py`
  - ✅ Fetches JATS, generates structural context, and chunks in one call
  - ✅ Graceful fallback: returns None if fetch fails; errors logged non-fatal

- ✅ **Step 7.4** — Update verdict prompts with context fields
  - ✅ Extend `backend/assessment/prompts.py` builders to accept optional context parameters
  - ✅ Updated builders: `build_biological_plausibility_prompt()`, `build_quantitative_understanding_prompt()`, `build_empirical_support_prompt()`
  - ✅ Context parameters: methods_summary, results_summary, discussion_summary, methods_quality_flags, discussion_overstatement_risk, quotable_chunks
  - ✅ Prompts include guidance: read context for understanding, cite only from chunks
  - ✅ New credibility_assessment field in prompt templates

- ✅ **Step 7.5** — Integrate context-aware verdict assessment
  - ✅ Add helper functions to `backend/assessment/verdict_engine.py`: `_summarize_papers_field()`, `_format_quotable_chunks()`
  - ✅ Update `_build_topic_prompt()` to extract papers_context and pass to all prompt builders
  - ✅ Update `_resolve_rated_topic()` to extract and store credibility_assessment from LLM response
  - ✅ Optional integration: papers_context omitted if not provided; verdicts work unchanged

- ✅ **Step 7.6** — Extend TopicResult + models
  - ✅ Add `CredibilityAssessment` model to `backend/models/evaluation.py`: methods_quality_impact, discussion_tone, overall_credibility
  - ✅ Update `TopicResult.credibility_assessment` as optional field
  - ✅ Export in `backend/models/__init__.py`
  - ✅ Backward compatible: optional field does not affect existing evaluations

- ✅ **Step 7.7** — Report rendering
  - ✅ Update `backend/synthesis/report.py` `_render_topics_md()` to display credibility_assessment section
  - ✅ Credibility info rendered after Uncertainties for each rated topic
  - ✅ Backward compatible: omitted if credibility_assessment is absent

- ⬜ **Step 7.8** — End-to-end integration + testing
  - Run full evaluation workflow: context generation → chunking → verdict with context → report
  - Verify app stays green: backend boots, frontend builds, existing evaluations load
  - Run pytest; check backward compatibility (evaluations without context still load)
  - Manual test: new evaluation shows credibility assessment in report

---

## Conflicts / spec-vs-code flags (decide if needed; defaults chosen to keep app working)

1. **Essentiality removal vs. stored data & overrides.** Current `TailoredBHAssessment`,
   XSD vendor block, override keys (`tbh_essentiality`), and frontend all reference
   essentiality. Plan: keep `TailoredBHAssessment` as a **back-compat shim** populated from the
   new topic results (BP, empirical, QU) so old evaluations still open, but drop essentiality
   from the KER **scope/UI/roll-up**. Old rows that have an essentiality block are read
   tolerantly and simply not shown. → **Default: proceed**, no data migration needed.

2. **`overall_ker_woe` roll-up third axis.** Spec §5.10 replaces essentiality with quantitative
   understanding. Implemented as a deterministic BP-anchored rule, explicitly labelled
   non-Handbook. → proceed.

3. **`google.generativeai` import in `orchestrator.py`.** Repo declares `google-genai` (new SDK),
   but `orchestrator.py` line 14 imports the legacy `google.generativeai`. If that package is
   absent the CLI path breaks (API path already uses `google.genai`). Plan: drop the legacy
   import (it's only a `# noqa` availability check). → proceed (low-risk fix, flagged here).

4. **Per-topic statements vs. single `consideration_key` space.** Existing statements use keys
   like `tbh_biological_plausibility`. New topic keys are `biological_plausibility` etc. Plan:
   introduce topic-keyed statements going forward; keep reading legacy `tbh_*` keys (map
   `tbh_biological_plausibility`→`biological_plausibility`, `tbh_empirical_support`→
   `empirical_support`; `tbh_essentiality` retained read-only/ignored). → proceed.

5. **XSD `known-modulating-factors` & QU are string/typed elements** (confirmed in
   `schema/aop-wiki.xsd` lines 391–402). Modulating factors serialize as a text summary of the
   table; QU maps to its typed sub-elements. Applicability maps to `applicability-type`. → proceed.

6. **AOP-Wiki native JSON enumeration of referencing AOPs** may not be directly available from
   `/relationships/{id}.json`; requires KE→AOP cross-referencing or SPARQL. Network access in CI
   is not guaranteed, so `aops_referencing` degrades to a clearly-noted empty/error state and the
   client is unit-tested against captured JSON fixtures, not live calls. → proceed; flagged.

7. **Numeric scores constraint.** `study_design_tier` (1–6) already exists as metadata only and is
   not used in any score formula; retained. No new numbers introduced. → proceed.

---

## Test coverage targets (added incrementally)

- `tests/unit/test_topics.py` — registry shape, dependency auto-include, selection.
- `tests/unit/test_verdict_engine.py` — extend for per-topic path + BP-anchored roll-up.
- `tests/unit/test_concordance.py` — species-by-species concordance logic (Step 5).
- `tests/unit/test_aopwiki_native.py` — native-JSON client against fixtures (Step 4).
- existing tests kept green throughout.

---

# Addendum — Full-paper structural context + chunk credibility flags

Adds context-aware credibility reasoning: Gemini reads a structural summary of each
paper (Methods quality, Results coherence, Discussion tone) **for understanding**,
while still quoting only from the grounded chunks. Existing chunk-based evaluation
continues unchanged; this layers credibility flags on top.

## Adaptation note (spec → this codebase)

The provided spec used the Anthropic SDK (`anthropic.Anthropic`, `claude-sonnet-4-6`)
and `backend/assessment/{models,prompt_library}.py`. This project's science LLM is
**Google Gemini** (`google.genai`, `gemini-2.5-flash`), models live in
`backend/models/evaluation.py`, prompts in `backend/assessment/prompts.py`, and the
chunker is `JatsChunker` → `Paragraph` (with `unit_kind`). The feature is implemented
with the project's actual stack; the data-model names from the spec are preserved.

## New modules / files
- `backend/models/paper_context.py` — `SectionType`, `MethodsQualityFlag`,
  `CredibilityAssessment`, `PaperStructuralContext` (pydantic; no import cycle).
- `backend/assessment/structural_summary.py` — `build_paper_context()` (extractive
  default, optional Gemini, hybrid), rule-based Methods-quality + overstatement, and
  Gemini section/quality/overstatement helpers.
- `backend/assessment/paper_context.py` — thin re-export shim so the spec's import
  path (`backend.assessment.paper_context`) works.

## Changes to existing files
- `backend/retrieval/jats.py` — `Paragraph.section_type` (Methods/Results/Discussion/
  Conclusion/Table/Figure/Other), inferred from the section title during chunking.
- `backend/models/evaluation.py` — `EvaluationRecord.paper_contexts: dict[str, …]`
  (pmcid → context) and `TopicResult.credibility_assessment` (optional). Both tolerant
  defaults so legacy rows still load.
- `backend/assessment/assessor.py` — after indexing, build a `PaperStructuralContext`
  per retrieved paper from the chunked paragraphs (extractive by default; Gemini when a
  client is available) and store on the record.
- `backend/assessment/prompts.py` — rated-topic builders gain an optional
  `context_block` and a `credibility_assessment` JSON output field (back-compatible).
- `backend/assessment/verdict_engine.py` — feed the structural context of the papers
  cited by each rated topic into its prompt; capture `credibility_assessment`.
- `backend/synthesis/report.py`, `backend/api/app.py` (HTML), `frontend/.../EvaluationPanel.tsx`
  — render the per-topic credibility box.

## Integration points (Phase A / Phase B)
- **Phase A (read for understanding):** `structural_summary.build_paper_context()` runs
  once per paper during assessment; produces section summaries + Methods-quality flags +
  Discussion-overstatement risk. Cached on `record.paper_contexts[pmcid]`.
- **Phase B (rate + credibility):** the per-topic verdict prompt receives the structural
  context (read-only) plus the grounded chunks (quotable); Gemini returns the rating and
  a `credibility_assessment`. Grounding invariant is unchanged — quotes still come only
  from verified chunks.

## Deferred (with reason)
- **`QuotableChunk` as a separate stored list on the context** — chunks already live in
  the `PassageStore` as spannable `Paragraph`s (now `section_type`-tagged); duplicating
  them on the context would double storage and risk drift. The context references chunks
  by section via the existing store. → deferred.
- **`nltk` sentence tokenizer** — not a project dependency; extractive summary uses a
  regex sentence splitter to avoid adding a dep + model download. → substituted.
- **Async LLM calls** — the verdict/topic engines are synchronous; structural-summary
  helpers are synchronous to match. → adapted.

## Status — credibility addendum

> **⚠ This addendum was later removed from the live pipeline and deferred (see the Phase 7 banner above).**
✅ Done. Section-tagged chunks, extractive/Gemini structural context per cited paper
(`record.paper_contexts`), credibility block in every rated-topic prompt, captured into
`TopicResult.credibility_assessment`, rendered in Markdown + HTML + frontend. 152 tests
green (12 new in `tests/unit/test_paper_context.py`); frontend builds; legacy rows load.
