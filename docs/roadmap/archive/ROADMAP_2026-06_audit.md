# Audit, Debug & Refinement Roadmap — superseded 2026-10-22
> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.

> This is the June 2026 audit roadmap. It was superseded by the consolidated
> roadmap now at `ROADMAP.md`, which reorganised the work around three goals
> (a robust and reproducible assessment engine, alignment with the OECD
> Handbook, expansion to whole adverse outcome pathways) and carries the
> decisions taken since. It is kept because older notes reference its phase
> numbering.

---

# BH_agents — Audit, Debug & Refinement Roadmap

Scope: this assumes the Handbook-alignment redesign (topic modules, per-topic
Gemini prompts, native AOP-Wiki access) has landed. It sorts your notes by
status and sequences the rest. Status legend:

- ✅ **Done** — verified in codebase
- 🟡 **Partial / verify** — exists but incomplete or unconfirmed
- 🔲 **Open** — to do
- 💭 **Research / decision** — needs a call before scheduling

Treat Phases 0–2 as the stabilisation sprint, 3–5 as polish, 6+ as the science
and scale programme.

---

## Already done or superseded — confirmed by code audit 2026-06-13

| Note | Status | Where |
|---|---|---|
| Override rating accepts DOI/PMID → APA, optional | ✅ | `RatingOverride.doi/pmid/apa7`, `_lookup_apa7`, EvaluationPanel ref input |
| Remove counter-evidence as a rating gate (still find/show it) | ✅ | `verdict_engine.py`: supporting-only gate confirmed; counter-evidence surfaced but non-gating |
| Review papers back in queries (canonical knowledge) | ✅ | `build_search_query`, `study_design_tier=1` |
| Query about the KER mechanism, not AOP context; LLM reasons context first | ✅ | Two-step prompt: Step A (mechanism extraction) + Step B (query gen) in `build_search_query` |
| About page concise + separate Docs page (new tab) | ✅ | `/docs-page` endpoint confirmed; `AboutPanel` trimmed |
| First menu: choose what to evaluate / skip | ✅ | Topic checkboxes in `SetupWizard` + "evaluate all" default |
| Export graph as image | ✅ | `NetworkGraph.handleExportPng` (html-to-image) |
| Export report as formatted PDF | ✅ | `/report.html` → browser print-to-PDF |
| "OECD Bradford Hill" → "OECD Bradford Hill helper" | ✅ | 10 occurrences verified; no "Original Bradford Hill" in production code |
| Author name out of report footers, kept in About | ✅ | MD/HTML footers now show "Ponder vX · GitHub"; author kept in About only |
| Increase papers / statements per domain | ✅ | Caps raised to 150/60/30/60; evidence loop gathers toward per-key target (not 1-per-axis) — see Phase 2 |
| Product naming: Ponder (app) / PonderDB (datastore) | ✅ | `backend/app_info.py`, `frontend/src/appInfo.ts`; UI, reports, docs rebranded |
| Footer (version · GitHub · contact) | ✅ | `Footer.tsx` on every view; report/HTML footers carry version + GitHub |
| "Evaluate a new KER" button | ✅ | App header button resets to the KER-entry/config screen, clearing state |
| Rated-axes tab renamed "WoE evaluation" | ✅ | `EvaluationPanel.tsx` tab label |
| Paper links point to PubMed (PMID → DOI → Europe PMC) | ✅ | `backend/retrieval/links.py`; `topic_engine` stamping; frontend `paperUrl` |
| Full-text backfill past 404s | ✅ | `app.py` fetch loop walks the ranked pool to reach the configured full-text count |
| Statement-yield leak (early one-per-axis termination) | ✅ | `assessor.py` gathers toward per-key target + stall guard; fuzzy re-anchoring tier |
| Roll-up rationale considers user override | ✅ | `verdict_engine.py:636–645`: override text + rationale appended to rollup prose |
| Experimental papers filter (in vitro / in vivo / in silico) | ⛔ Removed | UI checkbox removed (`KerEntry`, commit 86cad8f — it didn't work reliably and cluttered the UI). The nature of each paper is now conveyed by the narrative **study_type** classification instead. Backend `filter_experimental_only` is retained only as a vestigial no-op flag (default off); nothing sets it true. |
| LLM study-type classification (replaces numeric tier badge) | ✅ | `GroundedStatement.study_type` — Gemini classifies each source paper from the full text (Systematic/Narrative review · Experimental in vivo/in vitro/ex vivo · In silico · Observational · Case report); required tool arg in `assessor.py`; `StatementCard` shows the study-type badge where the tier badge used to be (`study_design_tier` kept as legacy metadata only). |
| Real PUB_TYPE review-exclusion | ✅ | `epmc.py:_REVIEW_PUB_TYPES` — because a review is *also* `PUB_TYPE:"Journal Article"`, the query appends `NOT (PUB_TYPE:"Review" OR "review-article" OR "Systematic Review" OR "Meta-Analysis")` when no review type was selected, so "research articles" no longer silently returns reviews. |
| Filter transparency in UI + reports | ✅ | "Filters applied to this search" block in the Review tab (`EvaluationPanel`), HTML report (`app.py:1360`), Markdown report (`report.py:_filters_applied_line`), and session-log export — source, date window, publication type, search terms. |
| KER-page topic order aligned to AOP-Wiki layout | ✅ | `ker_page_order.py` single source of truth; all three renderers import from it |
| AOPs-referencing table with Adjacency / Author Status / OECD Status | ✅ | `aopwiki_native.resolve_referencing_aops`, `EvaluationPanel`, `report.py` all render new columns |
| Coverage-wording honesty (bounded evidence base) | ✅ | `AboutPanel`, README, Docs page, report methodology, HTML docs all state OA-subset + cap + 15-yr window |
| Native AOP-Wiki JSON endpoints (no dead /api/v1/) | ✅ | `/relationships/{id}.json`, `/events/{id}.json`, `/aops/{id}.json` confirmed; no `/api/v1/` anywhere |
| Evidence Collection Strategy as first-class topic | ✅ | `topics.py:66–73`, `topic_engine.py:320–355`: deterministic prose; populates search terms, date window, PRISMA counts, per-topic queries |
| Expert actions / overrides in report | ✅ | `report.py:295–315` and `app.py:737–765`: active overrides listed with rationale; rejected statements included |
| EPMC 503 resilience | ✅ | `epmc.py:131–194`: tenacity 8-attempt exponential backoff; raises `EpmcUnavailable` (not RetryError) on persistent failure |
| Temporal / Dose-Response split in empirical support | ✅ | `prompts.py:318`: by-species concordance table has dose / temporal / incidence columns (not separate subtopics) |
| Statement bank (reusable, validation-tagged evidence source) | ✅ | `statement_bank` table (`store/db.py`) + `assessment/statement_bank.py` mechanism-similarity reuse (validated preferred; cross-KER by mechanism); `origin`/provenance on `GroundedStatement`; `/statements` endpoints; **🧬 Statements** panel; `MAX_BANK_REUSE` / `BANK_REUSE_ENABLED`. Partially advances Phase 6 DB build-out. |

---

## Phase 0 — Audit the redesign (do first, no new features)

Goal: prove the new app does what the spec says before adding anything.

- 🔲 **Regression audit.** Run end-to-end on 3–4 real KERs. Confirm: backend
  boots, frontend builds, old stored evaluations still open, every selected topic
  renders with rating + narrative + methods + uncertainties.
- 🔲 **"Correct scoring" audit.** Verify each rated topic's verdict is reasoned,
  not count-derived, and that the L/M/H text fed to Gemini is the Handbook
  wording verbatim (Annex 1, Annex 2, §3D). Spot-check that `overall_ker_woe` is
  BP-anchored and that quantitative understanding (not essentiality) is the third
  axis.
- 🔲 **Stub-failure audit.** Confirm a snapshot/API miss now fails loudly and is
  never silently assessed as a phantom KER.
- 🔲 List any spec item deferred, with reason (carry forward here).

---

## Phase 1 — Correctness & consistency bugs

- ✅ **PRISMA numbers consistent across app and report.** Backend (HTML + MD
  reports) read from `record.prisma_counts`; the `ReviewPanel` renders the same
  fields (flow boxes, per-phase exclusions, grounding rate) — confirmed reading
  the single source of truth, not re-derived.
- 🟡 **Correct AOP-Wiki IDs in the report.** Native JSON endpoints confirmed
  active; reports use `aop_wiki_id or id` for numeric form (e.g. "KER 123").
  Still wants a spot-check against a live AOP-Wiki feed — test fixtures use fake
  string IDs so green tests don't prove this.
- ✅ **Correct references / PubMed links.** Reference lists cite only PMCIDs
  backing a grounded statement, de-duped; expert-action refs included; every
  paper link resolves to PubMed (PMID → DOI → Europe PMC). APA-7 audit of edge
  cases can continue, but links and de-dup are done.
- ✅ **AOP-Wiki API access correct.** Native paths confirmed; dead `/api/v1/`
  path is gone.
- 💭 **Check for latest AOP / OECD references.** Re-pull current Handbook version,
  Becker/Collier/Villeneuve citations, and any newer OECD guidance. (One-off
  research task.)

---

## Phase 2 — Retrieval yield & performance

This is the cluster most likely to limit output quality.

- ✅ **Too few papers / statements reach evaluation.** Dominant leak found and
  fixed: the evidence loop terminated as soon as each axis had ONE statement, so
  most indexed papers were never used. It now gathers toward the per-key cap of
  supporting statements across as many distinct papers as possible, with a
  no-progress stall guard. The grounding funnel (candidate → grounded, re-anchored,
  rejected) is logged and shown in the Review tab + reports for ongoing tuning.
- ✅ **Full-text backfill.** On a 404 the fetch loop logs the miss and pulls the
  next ranked paper, fetching until the configured full-text count is reached (or
  the candidate pool is exhausted). 404s/backfills recorded in PRISMA.
- ✅ **Raise analysis volume.** Caps raised to MAX_ARTICLES 150, MAX_FULL_TEXT 60,
  MAX_STMTS_PER_KEY 30, MAX_ITER 60 (user-editable).
- 🟡 **Query latency.** Mechanism extraction already runs once per KER
  (`build_topic_queries` is pure string assembly — no per-topic LLM call). The
  main search + relaxed-window BP search now run concurrently off the event loop
  (`asyncio.to_thread`). Full-text fetches remain throttled/sequential to respect
  EPMC rate limits — parallelising them with a careful concurrency budget is the
  remaining lever if latency is still high at scale.
- ✅ **EPMC 503 resilience.** Confirmed: tenacity retry with exponential backoff;
  persistent failure raises `EpmcUnavailable`, surfaces as user-facing error
  (not a silent kill).

---

## Phase 3 — Reporting completeness (per topic)

Everything below goes into the report, ordered per AOP-Wiki KER page.

- ✅ **Evidence confidence surfaced.** Rendered in the HTML + Markdown reports
  (table column) **and** in the UI — `EvaluationPanel`'s WoE-evaluation tab shows
  `confidence: <level>` next to each rated axis. (Earlier audit was imprecise; the
  render code is present.)
- 🔲 **Supporting/counter counts in report.** `supporting_statement_ids` and
  `counter_statement_ids` are stored on every `ConsiderationResult` and
  `TopicResult`, but neither the Markdown nor HTML report renders the counts.
  Add a sentence ("Grounded from N supporting and M counter statements") to
  each topic block.
- 🔲 **Evidence rationale in the report.** LLM-generated explanation of *why*
  the rating was assigned — per topic, in the report.
- ✅ **Expert actions after uncertainties, per topic** — active overrides
  (full rationale) and rejected statements both rendered in `report.py:295–315`
  and `app.py:737–765`.
- ✅ **All user entries into the report** — rejected statements shown; accepted
  statements are the default admissible set (shown in the statement list).
- ✅ **Full PRISMA protocol view.** MD and HTML reports render PRISMA tables from
  `prisma_counts` / `prisma_excluded` / `prisma_exclusion_reasons`, and the
  `ReviewPanel` renders the same flow (boxes, per-phase exclusions, grounding
  funnel, acceptance rate) from the same fields. (Earlier audit was imprecise.)
- ✅ **Roll-up rationale reflects overrides** — confirmed in `verdict_engine.py:636–645`.

---

## Phase 4 — Handbook KER-page completeness

Bring the topic set to full parity with the AOP-Wiki KER page.

- ✅ **Evidence Collection Strategy** fully implemented as a deterministic prose
  topic (`topic_engine.py:320–355`): search terms, date window, OA filter,
  per-topic queries, MeSH expansion flag, PRISMA counts.
- 🔲 **Empirical Evidence subtopics — explicit split.** Dose-response and
  temporal concordance are currently **table columns within one topic**, not
  separate first-class subtopics. The Handbook treats them as distinct evidence
  streams. Consider splitting into `empirical_support_temporal` and
  `empirical_support_dose_response` topics, or at minimum ensuring the table
  columns are prominently labelled in both report renderers.
- 🔲 **Uncertainties and Inconsistencies** as its own AOP-Wiki-format topic
  (Handbook §3G-iii). **Not yet registered** — there is no topic with key
  `uncertainties_inconsistencies` in `topics.py`. Currently `uncertainties`
  is only a per-topic field. The standalone topic must *synthesise* across the
  KER: read per-topic uncertainties + counter-evidence statements → produce the
  pathway-level account (methodological insensitivity, knowledge gaps with
  regulatory bearing). Do **not** fold or remove the per-topic field.
- 🔲 **Add any remaining KER-page elements** not yet modelled, so app + report
  mirror the AOP-Wiki KER page 1:1.

---

## Phase 5 — UX refinements

- 🔲 **Confirmation steps between phases.** No modal/confirmation gates between
  query generation → retrieval → assessment. `App.tsx` transitions directly
  (lines 119–151). Add optional review-and-confirm gates so users can inspect
  the generated query before retrieval starts.
- 🟡 **Post-first-evaluation menu.** The header now has **Evaluate a new KER**
  (returns to the config screen for a fresh run with adjusted Settings caps). Still
  open: an *in-place* relax/retighten that re-runs the same KER with a relaxed
  query/date-window without retyping. "Re-assess" only re-derives ratings over
  existing statements; it does NOT re-retrieve.
- 🟡 **Live phase icons** exist in `App.tsx:157–164` (○/spinner/✓) but are
  driven by **regex matching on SSE log strings** — not real backend completion
  events. Fix: emit structured step-complete events from the backend and consume
  them in the frontend.
- 🔲 **Manual KE entry.** `KerEntry.tsx:81` accepts only a numeric AOP-Wiki KER
  ID. Add an "advanced mode" to manually enter upstream/downstream KE
  names/IDs for KERs not in AOP-Wiki.
- ✅ **Footer with GitHub link.** `Footer.tsx` renders on every view with version,
  GitHub link, and contact; report/HTML footers carry version + GitHub.
- 🟡 **Expand the Docs page** — the evidence-confidence levels (Collier 2003) and
  the L/M/H rubric are documented (Docs §4, §5), and §3/§7 now cover the fuzzy
  grounding tier, backfill, PubMed links, and the funnel. Further per-decision
  documentation can continue as features land.

---

## Phase 6 — Scaling

- 🔲 Scale to **multiple KERs** in one run.
- 🔲 Scale to **full AOPs**, then **AOP networks** (shared-KE assembly).
- 🔲 **AOP-level evaluation** (essentiality enters here — KE-manipulation evidence
  across KEs, per Handbook §4B, which is correctly *out* of KER scope).
  - 🔲 **[DEFERRED] AOP-level essentiality assessment.** Essentiality is a genuine
    Handbook WoE element but is assessed at the **AOP level** (Handbook §4B), not on
    the KER page — so Ponder's current KER-scoped tool assesses it nowhere, by design.
    Deferred to the AOP-level assessment layer above. When implemented, embed the
    Annex 1 essentiality-confidence rubric **verbatim** (same immutable-constant
    pattern as the other axes in `prompts.py`):
    > Confidence in the supporting data for essentiality of KEs within the AOP is considered:
    > - **High** if there is direct evidence from specifically designed experimental studies
    >   illustrating prevention or corresponding impact on downstream KEs and/or the AO if
    >   upstream KEs are blocked or modified [e.g., via stop exposure/reversibility studies,
    >   antagonism, knock out models, etc.];
    > - **Moderate** if there is indirect evidence that modification of one or more upstream
    >   KEs is associated with a corresponding (increase or decrease) in the magnitude or
    >   frequency of downstream KEs [e.g., augmentation of proliferative response (KEupstream)
    >   leading to increase in tumour formation (KEdownstream or AO)];
    > - **Low** if there is no or contradictory experimental evidence that blocking or
    >   modulating/attenuating any of the KEs influences the KEs downstream or AO (Annex 1).
    >
    > The dead `becker_rubric.py` essentiality stub (divergent wording, consumed by no live
    > path) was removed 2026-10; `prompts.py` is the single rubric source of truth.
- 🔲 **Database build-out / tidy** — proper schema for KER/AOP/network results,
  versioned, queryable.
- ✅ **"Ponder / PonderDB" defined.** Resolved: **Ponder** is the application name;
  **PonderDB** is its local DuckDB datastore (the existing `backend/store/`
  evaluation database, surfaced in the UI as the PonderDB panel). Not a separate
  reasoning cache.

---

## Phase 7 — Validation & dissemination (the science)

- 🔲 **Benchmark vs AOP-Wiki**: compare app output to OECD-endorsed KER
  evaluations (concordance of ratings, where you agree/diverge and why).
- 🔲 **Underreported KERs**: run small examples where little exists, to test
  behaviour at the thin-evidence end.
- 🔲 **Test scale** across diverse KERs pulled from AOP-Wiki.
- 🔲 **User testing** at a workshop/hackathon.
- 🔲 **Write the paper** (method + validation results).
- 💭 **Funding** to evaluate the whole AOP-Wiki — approach **PARC**; sustainability
  via **ESTIV**.

---

## Phase 8 — Future agents & open research questions

- 💭 **Per-paper credibility / evidence-quality appraisal (deferred).** The former
  "credibility addendum" (per-cited-paper Methods-quality + Discussion-overstatement
  structural summaries, feeding a per-topic credibility judgement that could temper a
  rating) was **removed** from the live pipeline — it was a Ponder-specific layer with no
  OECD-Handbook basis, built on risk-of-bias / systematic-review heuristics rather than
  the Developers' Handbook. Reintroduce it only as a *grounded, validated* evidence-quality
  appraisal step (ties into the Phase-8 PRISMA agent and `Ponder_release_roadmap.md` §2.2),
  not as an ungrounded LLM addendum. The JATS section-tagged chunking it was built on is
  retained (it serves the PassageStore + applicability full-text scan).
- 💭 **NLP enrichment layer — endpoint linking, KE-concept pre-filter, directional
  causal corroboration (deferred).** Three additive, flag-gated layers around the
  LLM-RAG core, adapted from the ONTOX en-tox NLP papers (Corradi/Teunis et al.,
  2022 *Biomater. Biosyst.* 100061; 2024 *Front. Toxicol.* 1393662) but
  **re-anchored from their AOP-*development* framing to Ponder's *assessment*
  framing**: the KER's two KE endpoints are already known (`upstream_ke`/
  `downstream_ke` carry canonical AOP-Wiki ids + ontology refs), so NLP is used to
  *link/corroborate against the known endpoints*, never to discover entities or
  propose relations. (1) **KE-endpoint linking** — match grounded-statement spans
  to the two known KEs (+ stressor) to flag off-target evidence, and attach
  canonical KE ids to the statement bank as a similarity **bonus** only — never a
  join, since mechanism-similarity reuse *without* shared KEs is deliberate
  (`assessment/statement_bank.py`). (2) **KE-concept presence pre-filter** — triage
  abstracts by presence of *both* known KE concepts *before* the expensive
  full-text fetch (latency win; ties into Phase 2). (3) **Directional causal
  corroboration** — a deterministic spaCy dependency check of whether a cited
  passage asserts the known upstream→downstream link (respecting direction + sign),
  threaded into the verdict like `ordinal_cross_check` as a hallucination guard;
  distinct from the Hallucinated-reference check below (targets claim↔passage
  causality, not reference existence). Fully specified in the *NLP-enrichment
  implementation prompt (v2, assessment-framed)*. scispaCy ships as an optional
  `[nlp]` extra with graceful degradation; all three default OFF. The en-tox
  **Neo4j graph / AOP-network assembly** layer is explicitly *not* adopted here — it
  is the development use case (relationship discovery / network assembly across many
  KERs), a different scope from single-KER assessment.
- 💭 **PRISMA agent**: explicit inclusion/exclusion criteria + evidence-quality
  appraisal as a dedicated step.
- 💭 **Hallucinated-reference check**: verify every cited reference resolves to a
  real, retrieved paper (run on outputs as a guard).
- 💭 **Uncertainty assessment / quantification agent.**
- 💭 **VVUQ for causal KERs** — decide whether verification/validation/UQ framing
  applies to a qualitative causal assessment, or whether it over-formalises a
  reasoning task. (Open question — answer before building.)

---

### Current position (as of 2026-06-13 — post v0.2.0)

v0.2.0 landed the Ponder/PonderDB rebrand, the site footer, PubMed links, the
full-text 404 backfill, the statement-yield fix (gather-to-target + fuzzy
re-anchoring), raised caps, and PRISMA/funnel surfacing. The earlier "three UI
rendering gaps" were re-checked against the code: PRISMA counts and evidence
confidence were in fact already rendered in the UI (the prior audit was
imprecise); both are confirmed ✅. The full-text 404 backfill is now implemented.

**Still open (highest value first):**

1. **Phase 0 regression run** against 3–4 real KERs end-to-end with a live key —
   measure the before/after statement yield from the new gather-to-target loop.
2. **Supporting/counter counts in the reports** (Phase 3) — shown in the UI, not
   yet written into the MD/HTML report topic blocks.
3. **Evidence rationale per topic in the report** (Phase 3).
4. **Uncertainties & Inconsistencies** standalone synthesis topic (Phase 4).
5. **Manual KE entry** and **confirmation gates / in-place relax-and-rerun** (Phase 5).
6. **Live phase tracker** driven by real backend events, not regex (Phase 5).
