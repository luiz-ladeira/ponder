<!-- Installed 2026-10-22, replacing the June 2026 audit roadmap, which is kept
     at docs/ROADMAP_2026-06_audit.md. Decisions are recorded in docs/DECISIONS.md. -->

# Ponder — Roadmap

**Reorganized 2026-10-22** around three goals, in priority order: (1) a **robust
and reproducible assessment engine**, (2) **alignment with the OECD AOP
Developers' Handbook**, (3) **expansion to full-AOP evaluation** — with engine
robustness sequenced *ahead of* AOP expansion.

This file supersedes the 2026-06-13 roadmap and folds in
`docs/LLM_PIPELINE_ROADMAP.md` (phases A-F), `docs/reassessment_redesign.md`,
`docs/GROUNDING_FIX_PLAN.md`, the AOP-level expansion plan, and the
`Ponder_vs_Handbook_v2.8` scorecard. Where those documents and the code
disagreed, the code on disk won; see *Corrections to the record*.

## How to read this

- **Tracks.** `R-nn` engine robustness & reproducibility · `V-nn` causal validity
  of the inference chain · `H-nn` Handbook/AOP-Wiki alignment · `A-nn` full-AOP
  expansion · `S-nn` validation & dissemination · `P-nn` platform/UX.
- **Priority** is P0 (blocks the goal it sits under) to P3. **Effort** S/M/L/XL.
- Every item names a **concrete change** (file/function/schema) and an
  **acceptance test**. An item without a falsifiable acceptance criterion was
  not admitted.
- **Status**: ✅ done · 🟡 partial · 🔲 open · 💭 decision needed · ⛔ declined.
  Everything below is 🔲 unless marked.

Provenance: this reorganization merges three independent reviews of the working
tree (AOP-Wiki/Handbook fidelity, software reproducibility, causal inference),
each of which verified its claims against the files on disk. Reviewer-reported
line numbers refer to the **working tree as of 2026-10-22**, which is ahead of
git HEAD `ba415d1`.

---

## Release gates

The sequencing rule is: *pin the inputs, fix what is silently broken, then
measure, then extend.* Four gates, each a precondition for the next.

| Gate | Contents | Why it gates |
|---|---|---|
| **G1 — Code under control** | R0 | Nothing can be attributed to a commit, measured, or bisected while the engine is untracked. |
| **G2 — Inputs pinned** | R1, R2 | A variance number over a drifting corpus measures the corpus. |
| **G3 — Evidence path honest** | R3, R4 | Full-paper extraction and search symmetry change *what* is assessed; measuring before them measures the old pipeline. |
| **G4 — Stability measured, estimand stated** | R5, R6 | The AOP layer multiplies per-KER variance across N KERs; the benchmark needs a rerunnable engine. |

Handbook alignment (**H**) runs **in parallel from the start** — it is prompt,
label, renderer and export work that does not touch the retrieval or extraction
machinery, and two H items are P0 fidelity defects. **A** (full AOP) starts after
G4. **S** (validation) starts after G4 with the blinding fix (S-01) landed
*before* any benchmark number is generated.

---

## Decisions taken in this reorganization

These close questions that were open or wrongly answered in the previous
roadmap. Each is a decision, not a task.

| # | Question | Decision |
|---|---|---|
| D1 | Add PubMed as a second evidence source? | **No** — add it as a *coverage audit* (R-24): same query, counts and metadata only, reported as "PubMed identified N; OA full text available for M; the assessment rests on M". Grounded extraction stays Europe PMC OA. Rationale: a non-OA record has no full text to cut a verbatim span from, PubMed "Best Match" is a retrained ranker (more drift, not less), and storing abstract bodies is where the licensing exposure actually sits. The corpus boundary moves from "OA-only, full stop" to "**OA-only for grounding, full-index for coverage accounting**". *(Owner's call — see Open questions.)* |
| D2 | Split empirical support into rated dose-response and temporal subtopics? | **No** — Annex 1 item 3 defines **one** empirical-support confidence call per KER and its footnote 6 prescribes a tabular basis. Splitting would manufacture three Handbook calls that do not exist. The real gap is presentational: render Dose / Temporal / Incidence Concordance as named sub-sections (H-04) and publish the Handbook Table-3 evidence table that is already computed and never shown (H-03). |
| D3 | Keep the combined per-KER WoE indicator? | **Yes, but re-attributed.** It is not a Handbook element; it **is** an AOP-Wiki data-model obligation (`key-event-relationship/weight-of-evidence/value`, and `aop/.../relationship/evidence` is *required*). Keep the value, relabel it "KER confidence summary indicator", strip `handbook_section='Annex 1'` from the registry (H-06). |
| D4 | How does essentiality enter the AOP layer? | **One AOP-wide confidence call with one rationale** (§4B; Annex 1 fn 5: "only one rationale is required"), plus per-KE *evidence* with no per-KE rating, plus an essentiality-specific uncertainties narrative. The expansion plan's per-KE `ConsiderationResult` list is **declined** (A-01). |
| D5 | Does VVUQ framing apply to causal KERs? | **No — closed.** VVUQ presumes a numerical model with a quantity of interest and a reference solution; a four-level expert-judgement scale has neither. The one transferable idea is the pinned input manifest (R-05). Replaced by reliability + discrimination (S-06). |
| D6 | Calibrate the confidence ratings? | **Not as calibration.** An ordinal Handbook descriptor has no event to be calibrated against. Test **reliability** (test-retest on a pinned corpus, and across benign prompt perturbations) and **discrimination** (does Ponder order KERs as blinded human assessors do). Reserve "calibration" for the per-statement direction classifier, which genuinely admits it (S-06). |
| D7 | The deferred NLP enrichment layer. | **Reshaped and promoted, not deferred wholesale.** Directional causal corroboration is not optional enrichment — direction, temporality and dose-dependence *are* the causal claim, and nothing in the pipeline checks them today. A per-statement direction classifier was filed as V-05 and has since been withdrawn. The KE-concept pre-filter stays deferred behind the multi-source layer (R-23), where it can carry its own spec hash. |
| D8 | First AOP-level release scope. | **§4A-4F minimum**: expansion-plan steps A-H + K, plus the Annex 1 assessment-summary tables (A-02). Biological-level stratification, the heatmap, the prompt editor, PDF upload, the from-scratch builder and the project picker move to **P** as product features, decided on product grounds — not inside the Handbook-alignment track (A-05). |
| D9 | `BP Low × empirical High` in the roll-up matrix. | **Changed to Low.** The indicator is anchored on biological plausibility, so a value above its own anchor cannot be defended against the Low plausibility descriptor. Strong concordance is reported unmodified as the empirical axis and in the study-record table; the indicator is a convenience, not the result. Implemented 2026-10-22; matrix figure and `docs/DECISIONS.md` updated with it (D-01). |
| D10 | The advisory count anchor. | **Restricted to empirical support, and recounted.** Only that axis's descriptors contain a quantity, and the unit they name is studies with a dependent change in BOTH key events under a distinct stressor, inside the authored applicability domain — not distinct PMCIDs with any statement. Biological plausibility and quantitative understanding get no anchor: nothing in their descriptors is counted. Still advisory, still never sets a rating (D-02). |
| D11 | `evidence_confidence` and its rubric. | **Characterisation beside the count, not a second grade.** Each rated axis gains an `EvidenceAppraisal` from its own model call: what the base consists of, which studies carry it and how they were designed, what it can and cannot support, plus a caveat where the counts misrepresent it — classified direct / indirect / mixed / none per Annex 1 footnote 3. It returns NO grade: the Handbook's unit is a call plus its rationale and defines no second scale, so a parallel Sufficient/Limited ladder (the first implementation) was withdrawn as a competing verdict. The distinct-source count stays reported. Separate call by design: a characterisation written by the rating call is a defence of the rating, not a reading of the evidence (D-03). The split is defended on a mechanism that has never been measured, so **S-07** schedules the one-call comparison; nothing changes until it lands. |
| D12 | The broken MeSH expansion. | **Deleted, with its claim.** The lookup ran after its HTTP client had closed, so it always returned nothing while the strategy topic reported expansion as applied — every assessment to date ran without it. Repair would have changed the corpus for a feature nothing depends on. Reintroduce only as an explicit step that records the synonyms it contributed (D-04). |
| D14 | Empirical support = Not Specified in the matrix. | **The indicator abstains with it.** An abstaining empirical axis no longer shares the Low column: guardrail 1b returns Not Specified before the matrix is consulted. "No admissible empirical evidence was found" is not "the empirical evidence is weak", and an indicator reporting Moderate over an abstaining axis asserts a confidence nothing supported. The axis's `empty_reason` states which absence it was (D-05). |
| D15 | The count-derived confidence band. | **Withdrawn from display and exports.** `evidence_confidence` printed High/Moderate/Low beside a rating using the same four words, over a value computed from the distinct-PMCID count alone — the same defect that retired the appraisal's grade, in its larger form. The count is reported instead, with the direct/indirect characterisation carrying the qualitative reading; the field stays on the model so older rows load. Reports, the HTML report, the XML export and the docs page all follow (D-06). |
| D13 | Agreement-study scope. | **Left as a roadmap item, deliberately unscheduled** (S-05). Sizing is ~100 KERs per axis; when it runs, the sample must be stratified to include authored Moderate and High calls, since agreement on Low is nearly uninformative, and the human agreement ceiling is the yardstick, not 1.0. |
| D16 | Which applicability rubric? | **The KER-level one (§3D, p.27-28), not the Key-Event one (p.23).** The prompt library quoted the KE descriptors under a §3D label, so the three axes asked whether a *measurement* can be made in a group instead of whether the *relationship* is conserved in it, and the prompt then forbade the concordance evidence the true High cell requires. The KE text is kept for KE-level work; the §3D structure/function/regulation questions and the per-group study records now enter the prompt (D-07). |
| D17 | When may the gather stop? | **Not on support alone.** Each axis must hold an admitted counter statement or have spent a two-query disconfirming budget, with the per-axis counter-query count recorded. The loop previously exited the moment support saturated, so counter-evidence was incidental and the counter-query telemetry would have read zero by construction (D-08). |
| D18 | Does study design reach the rating? | **Yes — on every statement.** Both evidence renderers now carry `study_type` per statement. The appraisal prompt had been instructed that design matters in both directions while receiving designs only as an aggregate histogram, so it could not say which citation was the in vivo one (D-09). |
| D19 | Annex 1 footnote b. | **Quantitative understanding is rated before empirical support** and passed to it as context. The three axes ran concurrently, so the call that footnote b addresses had never seen the quantitative findings (D-10). |
| D20 | What is one concordance unit? | **Both events changed in the SAME experimental arm.** The record gains `up_arm` / `dn_arm` / `n_subjects`; both-changed records whose arms cannot be matched are reported as undetermined and counted neither way. This lowers the in-domain count on real runs, which is the correction (D-11). |
| D21 | Per-axis retrieval and abstract screening. | **Both wired, not deleted.** A corpus pass is built only for the axes the mechanism query cannot serve (three applicability axes, empirical support); prose topics carry no hint. Every secondary pass is reserved a share of the full-text budget (axis 25%, date-relaxed plausibility 20%) instead of being appended behind the main pool. `screen_articles_for_relevance()` becomes the real PRISMA screening step over the main pool, with its exclusions in the funnel; axis-pass sources bypass it by design (D-12). This reverses the earlier R-14 'delete' disposition and closes R-13. |

---

## Current position (verified against the working tree, 2026-10-22)

**Landed and confirmed** (beyond the previous roadmap's "already done" table):
the BP x empirical confidence matrix with three guardrails replacing the old
"overall = BP" rule; the standalone `uncertainties_inconsistencies` §3G-iii
synthesis topic (`topics.py:120`, rendered by `aopwiki_page.py:324`, preferred
over per-axis text in `xml_builder.py`); 16 registered topics with the AOP-Wiki
KER-page render order shared by all three renderers; the Anthropic provider and
per-stage model routing; concurrent full-text fetching with 404 backfill;
sharded gather and the token-aware limiter; the statement bank; PRISMA counts
and the grounding funnel in UI and reports.

**Corrections to the record** — four claims in the previous roadmap and
`docs/PHASES.md` are false or stale as written:

1. *"`uncertainties_inconsistencies` is not registered in `topics.py`"* —
   **stale**. It is registered and rendered (see above). The residual defect is
   its provenance label (H-02), not the topic.
2. *"`overall_ker_woe` is BP-anchored"* (Phase 0 audit criterion, and
   `report.py:402`) — **would now certify a regression**. The matrix superseded
   BP-anchoring. Rewritten as R-04's audit criteria and V-09.
3. *"run-to-run variation is measured by `test_verdict_variance`"*
   (`docs/PHASES.md`, repeated to users at `app.py:1105` and `report.py:408`) —
   **the test exists and measures nothing**: `test_verdict_engine.py:354-363`
   drives one deterministic fake client five times and asserts
   `agreement == 1.0`. The named artefact existing while not doing what is
   claimed is worse than its absence. Fixed by R-20.
4. *"MeSH expansion applied"* (Evidence Collection Strategy topic, PHASES.md) —
   **has never worked**. `epmc._mesh_expand()` runs its efetch loop *after* the
   `httpx.Client` context exits, so every call raises `RuntimeError` and is
   swallowed by a bare `except Exception`, returning `[]`. The shipped query has
   always been narrower than every document says. Fixed or deleted by R-12.

Two further silent defects found during this review: §3G-i date-relaxed
biological-plausibility papers are merged at the tail of the candidate pool and
under default caps are **never fetched or grounded** (R-13); and
`epmc.screen_articles_for_relevance()` is **dead code with zero call sites**
whose JSON-parse fallback scrapes every integer out of the model's free text and
uses them as article indices (deleted by R-14).

---

# Track R — Engine robustness and reproducibility

> Target, stated plainly: **a bit-identical corpus and deterministic
> bookkeeping, with LLM reasoning stable-in-practice to a published, dated
> number — not bitwise reproducibility.** Pinning makes the retrieval layer
> bit-identical and nothing else. Any claim beyond this, in the UI or the paper,
> is over-claiming.

## Phase R0 — Code under control (gate G1)

- **[R-01] Land the working tree and stand up CI** — P0 · S · new
  *Change:* 43 modified/deleted tracked paths and 14 untracked ones sit ahead of
  HEAD `ba415d1` (2026-07-03), and the untracked set carries current behaviour:
  `backend/llm_provider.py` (the whole Anthropic provider), `llm_concurrency.py`,
  `retrieval/fulltext.py` (the concurrent fetch loop), `retrieval/taxonomy.py`,
  `synthesis/aopwiki_page.py`, `scripts/`, and 7 test modules; `becker_rubric.py`,
  `structural_summary.py`, `tests/unit/test_paper_context.py` are deleted but not
  committed. Land in reviewable commits; extend `.gitignore` (`BH_agents.Rproj`,
  `*.code-workspace`, the duplicated root `package-lock.json`); add
  `.github/workflows/ci.yml` running `ruff check`, `pytest -q`, `tsc --noEmit`
  and `vite build`; add `make test` / `make lint` / `make ci` (the Makefile has
  only dev-server targets, and `dev-backend` still says `--port 8000` while the
  Vite proxy targets 8010 — fix that too).
  *Accept:* `git status --porcelain` empty on the dev machine; CI green on a PR
  and red when a test is deliberately broken; `run_fingerprint` can record a real
  commit SHA.
  *Blocks:* R-02, R-03, R-08, R-20

- **[R-02] Pin the environment** — P1 · S · new
  *Change:* `pyproject.toml` declares lower bounds only and no lockfile is
  committed; the embedding model is pulled by bare name
  (`all-MiniLM-L6-v2`, `passage_store.py:28`, `statement_bank._EMBED_MODEL`).
  Commit a resolved lock with hashes, pin the sentence-transformers *revision* in
  the new embeddings module (R-15), record `python_version` + lock hash in the
  run fingerprint (R-08).
  *Accept:* a clean machine reproduces the environment from the lock; CI installs
  from it; `uv sync --frozen` works for a reviewer.
  *Deps:* R-01

- **[R-03] Recorded offline fixtures from real AOP-Wiki ids** — P1 · M · new
  *Change:* `tests/integration/` contains only `__init__.py`; all 23 unit modules
  mock at the function boundary and the AOP-Wiki-shaped fixtures use placeholder
  ids (`test_aopwiki_page.py:19,25` builds `id='u'` / `id='k'`), which is why the
  previous roadmap conceded green tests don't prove id handling. Record once from
  the live services for 3 real KERs into `tests/fixtures/{aopwiki,epmc,jats}/`;
  add `tests/integration/test_pipeline_replay.py` running ingestion → retrieval →
  extraction → verdict → report offline with a scripted LLM stub and a socket
  guard, plus golden-file assertions on the corpus manifest, report structure and
  XSD export.
  *Accept:* `pytest tests/integration` passes with no network and fails if id
  normalisation, manifest shape or KER-page topic order regresses.
  *Deps:* R-01, R-05, R-10, R-11 · *Blocks:* R-04

- **[R-04] Phase-0 regression as a script with an archived baseline** — P1 · S · existing-rewrite
  *Change:* the Phase-0 regression run has been the #1 open item since
  2026-06-13 and has never been executed, because it is a checklist. Replace with
  `scripts/phase0_regression.py`: fixed KER list, writes `reports/phase0/<ker>/`
  plus a summary table (statements per axis, grounding acceptance rate,
  candidate→grounded funnel, corpus size, wall-clock, tokens, run fingerprint),
  committed as the pre-change baseline. Audit criteria corrected per
  *Corrections* #2: confirm the **matrix** is applied, that empirical support can
  lower the indicator, that a genuine §3G-iii inconsistency downgrades one level,
  and that overall High requires BP High and empirical ≥ Moderate.
  *Accept:* runs unattended with a live key, produces
  `reports/phase0/summary.md` with one row per KER; committed **before** R-18
  merges.
  *Deps:* R-08, R-03

## Phase R1 — Pin the inputs (gate G2)

- **[R-05] Resolved retrieval spec + corpus manifest** — P0 · M · new
  *Change:* `epmc._search()` builds the exact `full_query` sent to Europe PMC
  (OA filter, `FIRST_PDATE` clause, type disjunction, review-exclusion tail) and
  **discards it**; `search_articles()` returns only articles, expanded terms and
  hit count, and `record.topic_queries['search']` keeps the pre-filter fragment
  only — so the query actually issued is not recoverable from the record. Return
  it. Add `RetrievalSpec` to `models/evaluation.py` {issued_query, oa_filter,
  date_filter_absolute, article_types, mesh_expand, mesh_terms_resolved,
  page_size, max_results, source, retrieved_at, epmc_total_hit_count,
  spec_sha256} and hang `retrieval_specs: list[RetrievalSpec]` off
  `EvaluationRecord` (one per issued search: main + BP-relaxed + disconfirmation
  arm from V-02). Add `corpus_manifest(evaluation_id, rank, source, pmcid, pmid,
  doi, fulltext_status, fetched_at, jats_sha256, paragraph_count)` to the
  `store/db.py` DDL with save/get helpers, populated from `/evaluate` and
  `orchestrator.py`. Render the verbatim issued query in the Evidence Collection
  Strategy topic.
  *Accept:* `tests/unit/test_retrieval_spec.py` — the issued query round-trips
  onto the record; `spec_sha256` is byte-identical across two runs with identical
  settings against a recorded fixture and changes when date window, article types
  or `max_results` change; exactly one manifest row per candidate with a non-null
  `fulltext_status`; the rendered report contains the verbatim query.
  *HB:* §3F/§3G search transparency · *Blocks:* R-06, R-10, R-11, R-20, R-23, S-02

- **[R-06] Freeze the publication-date window to absolute years at spec time** — P0 · S · existing-rewrite
  *Change:* `epmc._search()` computes `year_from = _dt.now().year - window` and
  `FIRST_PDATE:[{year_from} TO {_dt.now().year}]` **on every call**. Resolve once
  at job start into absolute ints, pass down, store in the spec. Below the job
  boundary the engine must never read the clock.
  *Accept:* frozen-clock pair in `test_epmc_hardening.py` — the same spec under
  two system dates produces an identical query string; no `datetime.now()` inside
  query construction.
  *Deps:* R-05 · *Blocks:* R-10

- **[R-07] Content-address the JATS cache** — P0 · S · existing-rewrite
  *Change:* `pmcid_cache(pmcid PRIMARY KEY, jats_xml, fetched_at)` with
  INSERT-OR-REPLACE means a later fetch silently overwrites the XML an earlier
  evaluation was grounded against — and PMC does revise OA full text. Re-key to
  `PRIMARY KEY(pmcid, jats_sha256)`, make `cache_jats()` insert a new revision,
  let `get_cached_jats(pmcid, sha=None)` return newest-by-default or an exact
  revision, record the sha into the manifest, backfill existing rows.
  *Accept:* `tests/unit/test_jats_cache.py` — two bodies for one PMCID coexist;
  fetching by the first sha returns the first body; a replay keyed on it
  reproduces identical paragraph text and offsets.
  *Blocks:* R-10

- **[R-08] Stamp a run fingerprint on every evaluation** — P0 · S · new
  *Change:* `app.py:2301` passes `get_model('extraction')` and
  `get_model('verdict')` into the assessor and throws the values away; the record
  carries no model ids, no caps, no app version. Add `run_fingerprint` {app
  version, commit SHA, provider, extraction_model, verdict_model, thinking
  budget, temperature, caps snapshot, active preset, flags
  (`ENABLE_SHARDED_GATHER`, `BANK_REUSE_ENABLED`), python version, lock hash},
  stamped at job start in both entry points, rendered as a "Run configuration"
  block in both report renderers and exposed in the PonderDB listing.
  *Accept:* `test_settings.py` — a saved record round-trips a complete
  fingerprint; two evaluations differing only by preset are distinguishable from
  the DB without parsing `progress_log`; the report renders both model ids.
  *Deps:* R-01 · *Blocks:* R-20, R-04, S-02


- **[R-10] Re-run modes: `replay` a pinned corpus vs `refresh` with a diff** — P0 · L · new
  *Change:* add `corpus_mode: Literal['refresh','replay']` and `replay_of` to
  `KerRequest` and `run_ker_assessment()`. Replay skips Europe PMC entirely:
  load the parent manifest, rehydrate each JATS from the cache by
  `(pmcid, jats_sha256)`, rebuild the `PassageStore` from exactly those papers in
  recorded rank order, and **fail loud** (`CorpusReplayError`) on a missing row or
  sha mismatch — never silently re-fetch. Refresh writes a new spec + manifest
  plus a `corpus_diff` {added, dropped, rank_changes, jaccard} against
  `replay_of`. Surface both as "Re-run on the same corpus" / "Re-run with a fresh
  search" — this *is* the Phase-5 in-place relax-and-rerun item, built on the
  manifest instead of competing with it.
  *Accept:* `tests/integration/test_pipeline_replay.py` — replay with the EPMC
  base pointed at an unroutable host and a scripted LLM stub makes zero outbound
  HTTP calls and reproduces identical PMCID set, per-paper paragraph counts and
  paragraph ordering; a corrupted sha raises rather than re-fetching.
  *Deps:* R-05, R-06, R-07 · *Blocks:* R-20, R-03
  *Scope note:* replay makes the corpus, paragraph index, spans and every
  deterministic quantity bit-identical. It does **not** make LLM-reasoned outputs
  identical. That is the point: it converts the residual into something R-20 can
  measure.

- **[R-11] One pipeline, two thin entry points** — P1 · M · existing-rewrite
  *Change:* `agent/orchestrator.py:80` builds its query as
  `f"{up.title} {dn.title}"` and runs with no article types, no §3G-i relaxed
  pass, no review post-filter, no statement bank and **no topic engine** —
  `assess()` then `render_report` directly — while `/evaluate` does all of it via
  the two-step builder and `run_topics()`. Same KER id, same PonderDB,
  materially different evidence and a differently shaped record. Extract the API
  body into `backend/agent/pipeline.py::run_pipeline(spec, store, progress_cb)`
  and have both call it; the CLI becomes argument parsing plus a progress printer.
  *Accept:* `tests/integration/test_entrypoint_parity.py` — both entry points
  over the same fixtures produce identical `spec_sha256`, identical manifests and
  the same `topic_results` key set.
  *Deps:* R-05 · *Blocks:* R-03

## Phase R2 — Fix what is silently broken (gate G2)

- **[R-12] MeSH expansion: fix and pin, or delete it and the claim** — P0 · S · existing-rewrite
  *Change:* `epmc._mesh_expand()` issues esearch inside
  `with httpx.Client(...) as client:` and then runs the per-id efetch loop
  *after* the block exits, so every `client.get(...)` raises
  `RuntimeError: Cannot send a request, as the client has been closed`, swallowed
  by `except Exception` → `[]`. Move the loop inside the client scope, persist the
  resolved synonyms into `RetrievalSpec.mesh_terms_resolved` (an unpinned
  third-party term lookup inside query construction is itself a reproducibility
  hazard — E-utilities term mapping changes), and set an explicit
  `mesh_status ∈ {applied, empty, unavailable}` instead of a silent empty list.
  *Accept:* `tests/unit/test_mesh_expand.py` with a two-call mocked E-utilities
  sequence returns parsed synonyms (**fails on current code**); an E-utilities
  error records `mesh_status='unavailable'` and surfaces in the degradation list.
  If the decision is deletion: the function and the parameter are gone and no doc
  or topic claims MeSH expansion. 💭 *Owner's call — see Open questions.*
  *Blocks:* R-05

- **[R-13] Date-relaxed biological-plausibility papers never reach extraction** — P0 · S · existing-rewrite
  *Change:* `/evaluate` merges the §3G-i date-unrestricted results **after** the
  main pool (`articles = articles + merged`), then `fetch_full_texts` walks from
  rank 0 and stops at `target_ft` successes — so with MAX_ARTICLES 150 /
  MAX_FULL_TEXT 60 the fetch terminates around index 60-70 and BP-relaxed papers
  at index ≥150 are never fetched, chunked or grounded, while the progress log and
  the report both say the relaxed search ran. Give the BP slice a reserved share
  of `target_ft` (`MAX_FULL_TEXT_BP`, default `ceil(0.2 * MAX_FULL_TEXT)`) fetched
  from its own ranked list, and stamp `source='epmc-bp-relaxed'` in the manifest
  so the report can state how many date-relaxed sources actually reached
  extraction.
  *Accept:* `test_fulltext.py` with 150 main + 10 BP-relaxed candidates and
  `target_ft=60` asserts ≥1 BP-relaxed PMCID among the fetched set and in the
  manifest. **Current code fails this test.**
  *HB:* §3G-i

- **[R-14] Fail loud: surface silent fallbacks, delete the dead screening path** — P1 · S · existing-rewrite
  *Change:* three swallow-and-continue paths silently change what is assessed.
  (a) `epmc.screen_articles_for_relevance()` — **zero call sites repo-wide**, and
  its JSON-parse fallback does `re.findall(r'\b(\d+)\b', text)` and uses every
  integer in the model's free text as an article index; **delete it** rather than
  harden it, and drop the PRISMA-screening language it implies. (b) `_mesh_expand`
  (R-12). (c) `statement_bank._rank_by_similarity()` returns `[]` on any embedding
  failure, so bank reuse silently becomes zero and the caller logs at WARNING
  only. Add `record.degradations: list[str]` populated by each guarded path and
  rendered in the report and the Review tab beside the PRISMA block.
  *Accept:* grep shows the screening function gone;
  `tests/unit/test_degradations.py` asserts a forced embedding failure yields a
  degradation entry containing "statement bank" and that the report renders it.

- **[R-15] One shared embedding model instead of up to eight loads per run** — P1 · S · existing-rewrite
  *Change:* `PassageStore._build_embeddings()` constructs
  `SentenceTransformer('all-MiniLM-L6-v2')` per store instance,
  `_sharded_gather()` builds one store **per shard** (`assessor.py:510`), and
  `statement_bank._rank_by_similarity()` loads its own — so a thorough-preset run
  (GATHER_SHARDS=6) loads the model up to 8 times. Add
  `backend/retrieval/embeddings.py::get_embedding_model()` with an `lru_cache`,
  warmed in the FastAPI startup hook, routing all three call sites; pin the model
  revision there (R-02).
  *Accept:* `test_embeddings_singleton.py` patches `SentenceTransformer` and
  asserts exactly one construction across a sharded gather plus a bank ranking in
  one process; the pinned revision appears in the fingerprint.

## Phase R3 — Full-paper extraction (gate G3)

- **[R-16] Corroboration metadata on `GroundedStatement`** — P1 · S · new
  *Change:* add `corroboration_count: int = 1` and
  `corroborated_by_evaluation_ids: list[str]`. Statements persist as JSON
  payloads, so this is additive with no DDL change. Advisory provenance only — no
  verdict code reads it, it does not bypass human validation.
  *Accept:* `test_models.py` — a legacy stored record validates and defaults to 1;
  a store round-trip preserves an incremented count.
  *Blocks:* R-17, R-20

- **[R-17] Bank-blind, post-merge extraction (decouple seeds from the quota)** — P0 · M · existing-rewrite
  *Change:* `assess()` prepends `seed_statements` to `record.statements` **before**
  gathering, `_gather()`'s termination counter counts those seeds toward
  `target_per_key`, and `_build_context()` injects `_bank_seed_block()` telling the
  model *not* to re-derive them — a hidden mutable feedback loop in which each
  run's pool is shaped by the previous run's own statements, so apparent
  run-to-run agreement is partly an artefact of recycling. Fresh extraction starts
  empty and never sees the bank; add `_merge_bank_seeds()` / `_find_corroborating()`
  **after** extraction (match = same consideration key, same `supports`, same
  pmcid + paragraph index, overlapping span → increment `corroboration_count`,
  drop the bank copy; no match → append with `origin='bank'`); delete the seed
  block from the extraction prompt. Ship the `MAX_BANK_REUSE` 12 → 40 bump in
  **this same change** and not before it.
  *Accept:* `test_statement_bank.py` — with 12 seeds the extraction context
  contains none of the seed claims and the gather target is computed over fresh
  statements only; an overlapping seed yields `corroboration_count==2` on the
  fresh statement with no duplicate; an unmatched seed is present with
  `origin='bank'`.
  *Deps:* R-16 · *Blocks:* R-18, R-20

- **[R-18] Full-paper, one-paper-at-a-time extraction** — P0 · L · existing-rewrite
  *Change:* retire `_gather()` / `_sharded_gather()` from the gather role; add
  `_papers_by_pmcid()` / `_build_paper_context()` / `_extract_paper()` /
  `_extract_all_papers()` — one extraction pass per fetched paper with **every**
  paragraph in document order, annotated with paragraph index and section xpath,
  `allowed_function_names=['add_grounded_statement']` only. `_tool_add_statement()`
  is **unchanged**, so the no-quote-without-span invariant holds exactly as today.
  `MAX_STMTS_PER_KEY` becomes a global ceiling inside the tool, not a stop-early
  trigger. Fan out one task per paper through the existing limiter. **Do not**
  delete `retrieve_passages` / `PassageStore.retrieve()` — `topic_engine.py:98,385`
  (applicability scan) and `study_extractor.py:111` still consume them. Long-paper
  guard: split by section group above a configurable char budget.
  *Why, beyond variance:* `PassageStore.retrieve()` drops any paragraph outside
  `_MIN_PASSAGE_WORDS=20` / `_MAX_PASSAGE_WORDS=500` / `_MAX_PASSAGE_CHARS=2000`,
  so long Results paragraphs — exactly where dose and BMD numbers feeding
  quantitative understanding live — were **never retrievable in any run**,
  regardless of what the model chose.
  *Accept:* `test_full_paper_extraction.py` over a 3-paper fixture — 100% paragraph
  coverage; exactly one extraction call per paper; `retrieve_passages` absent from
  the extraction tool config; a non-verbatim quote still rejected (invariant
  regression); paragraphs >500 words present in the context (absent today).
  *Deps:* R-17 · *Blocks:* R-20, R-19

- **[R-19] Cost and latency envelope with a projected-token guard** — P1 · S · existing-rewrite
  *Change:* `scripts/timing_harness.py` measures no tokens. Record per-stage
  wall-clock and per-call prompt/response tokens (both providers report usage)
  into `run_metrics` on the record. Add a pre-flight projection at the extraction
  entry point (≈ total chars / 4 + per-call overhead); above a configurable
  ceiling, fail with a typed actionable error — or degrade to a declared section
  subset *recorded in degradations* — rather than discovering the cost afterwards.
  *Accept:* `timing_harness.py --kers 3` prints p50/p95 per stage and total tokens
  for the pre- and post-R-18 pipelines; a synthetic 200-paper corpus trips the
  guard with no LLM calls made.
  *Deps:* R-18, R-08
  *Note:* R-18 deliberately trades tokens for coverage — ~60 whole JATS papers
  replace top-k retrieval, roughly an order of magnitude more extraction input.
  The baseline has never been measured; get the number before committing to
  full-paper extraction as the default at MAX_FULL_TEXT=60.

## Phase R4 — Causal validity of the inference chain (gate G3)

See **Track V** below. It is sequenced here, inside gate G3, alongside R3: both
change *what* is assessed, so both must land before anything is measured.

## Phase R5 — Measure stability (gate G4)

- **[R-20] Stability harness — replace the tautological variance test** — P0 · M · existing-rewrite
  *Change:* `test_verdict_engine.py:354-363` drives one deterministic fake client
  five times and asserts `agreement == 1.0`; `docs/PHASES.md`, `app.py:1105` and
  `report.py:408` cite it to users as the measurement of run-to-run variance.
  Build `scripts/stability_harness.py` + `tests/stability/test_verdict_variance.py`:
  **fixed-evidence replay** — load a stored record (statements frozen, no
  retrieval, no extraction), call `derive_ratings()` and the rated `run_topics()`
  N≥10 times, and compute modal-agreement plus Fleiss' kappa and max ordinal
  distance over the three axes, the summary indicator and `evidence_confidence`,
  while asserting **exact** equality on the deterministic quantities
  (`ordinal_cross_check`, admissibility set, rollup input, PRISMA counts).
  Thresholds: deterministic fields equal; modal agreement ≥0.9 per axis; max
  ordinal distance ≤1; zero cases where the narrative states a different rating
  than the structured field. Emits `stability_report.json` {per-axis agreement,
  kappa, N, model ids, date}. Behind `make stability` (nightly/pre-release, live
  key); PR CI runs the same harness against a provider stub so it cannot rot.
  Second tier after R-18: the same replay over **extraction** on a pinned 3-paper
  corpus, reporting statement-set Jaccard and mean `corroboration_count`.
  *Accept:* `make stability` produces the report over ≥3 stored KER fixtures;
  CI runs the stubbed harness on every push; PHASES.md, `app.py:1105` and
  `report.py:408` cite a **measured number with its N, model ids and date**
  instead of a test name.
  *Deps:* R-10, R-17, R-08, R-16 · *Blocks:* S-02, S-03

- **[R-21] Measure the corpus drift the pinning controls** — P2 · S · new
  *Change:* `scripts/corpus_drift.py` re-issues the same pinned spec for 3 KERs
  daily for two weeks and reports per KER the Jaccard of the top-N PMCID set,
  Spearman rank correlation of shared ids, and change in EPMC `totalHitCount`.
  *Accept:* a table of ≥10 re-issues per KER in `docs/`, cited from the
  reproducibility stance. The number decides whether `refresh` needs re-screening
  and how often a pinned corpus should be refreshed.
  *Deps:* R-05, R-20

- **[S-07] Test whether one call could replace the appraisal split** — P2 · M · new
  *Change:* the evidence characterisation and the rating are produced by separate
  calls per axis (decision D-03/D11), which costs three extra calls per run and
  leaves two readings that can sit awkwardly together. The alternative — one call
  emitting the characterisation before the rating, which is the Handbook's own
  "call plus rationale" shape — removes the divergence by construction but also
  removes the independence. Build the comparison rather than argue it: run a set
  of stored records through both arrangements on a frozen evidence set, and report
  (a) how often the one-call characterisation differs in substance from the
  independent one, (b) how often it reads as a justification of the rating rather
  than a reading of the evidence, judged against the direct/indirect
  classification, and (c) the rating distribution under each.
  *Why:* the split is defended on a mechanism (a characterisation written by the
  rating call becomes a defence of it) that has never been measured. If one call
  produces the same characterisations, the split is pure cost.
  *Accept:* a comparison over ≥20 stored axes with both arrangements, the
  divergence rate reported per axis, and a recommendation that either keeps the
  split or collapses it. No change to the shipped arrangement until that lands.
  *Deps:* R-03 (recorded fixtures), R-20 (fixed-evidence replay).

## Phase R6 — Corpus reach and honest coverage (gate G4)

- **[R-22] State the estimand: an "Evidence base and its limits" block** — P1 · M · new
  *Change:* generate in every report, as computed numbers: EPMC hit count per
  query arm; records surviving the OA/full-text/preprint/date filter; full texts
  retrieved; papers yielding ≥1 grounded statement; bank-reused statements as a
  **separate inflow**; and the OA fraction forgone, obtained by issuing the same
  query once *without* the OA clause to get the denominator. Relabel the PRISMA
  row "screened" — it currently counts full-text retrieval attempts, with the
  preceding exclusion reason "beyond the full-text retrieval cap (lower search
  rank)", i.e. there is no screening stage and no eligibility criteria, only
  relevance-rank truncation. Wire `prisma_counts['bank_reused']` into
  `populate_prisma_counts` so reused evidence is visible in the flow rather than
  entering outside it.
  *Why:* the actual estimand is "confidence given the top-k, relevance-ranked,
  Europe PMC open-access, full-text-indexed, non-preprint, 15-year subset, plus
  evidence imported from other KERs" — not "confidence given the literature".
  Relevance-rank truncation is a selection mechanism correlated with the
  hypothesis; OA availability correlates with funding, field and recency.
  *Accept:* report test asserts all six quantities; the OA denominator is fetched
  from EPMC, not asserted; no PRISMA row labelled "screened" that is not a
  screening decision.
  *HB:* §3F · *Deps:* V-02

- **[R-23] Multi-source retrieval abstraction with per-source pinned specs** — P2 · M · new
  *Change:* `backend/retrieval/sources/` with a `LiteratureSource` protocol
  (`source_id`, `capabilities`, `search(spec)`, `fetch_fulltext(id)`) and the
  current client moved behind it unchanged as `sources/epmc.py`. `RetrievalSpec`
  becomes a **list** of per-source specs, each with its own issued query and sha.
  Add an `id_map(pmid, pmcid, doi, resolved_at, resolver)` table — `links.py`
  resolves ad hoc at render time with no persistence. Merge rule, explicit:
  resolve ids, dedup by DOI → PMCID → PMID, then partition into
  `fulltext_available` (goes to extraction) and `metadata_only` (coverage
  accounting only). **Never interleave two sources' relevance rankings into one
  ordered list** — Europe PMC relevance and PubMed Best Match are separately
  retrained models, so a merged order has no stable meaning.
  *Accept:* `test_sources.py` — the EPMC source reproduces the pre-refactor issued
  query byte-for-byte; a two-source fixture dedups a paper present as both
  PMID-only and PMCID into one manifest row with both ids; no ordering depends on
  cross-source score comparison.
  *Deps:* R-05 · *Blocks:* R-24

- **[R-24] PubMed/E-utilities as a coverage audit, not an evidence source** — P1 · S · new (decision D1)
  *Change:* `sources/pubmed.py` using esearch+esummary (history server, API key
  from env, bounded retmax) issues the **same** mechanism query translated to
  PubMed syntax and returns counts and metadata only — PMID, DOI, title, journal,
  year, pubtypes — **no abstract bodies stored**. Persist as its own
  `RetrievalSpec`; write metadata-only manifest rows with `source='pubmed'`,
  `fulltext_status='not_attempted'`. Surface in the Evidence Collection Strategy
  topic and the PRISMA block as: *"PubMed identified N records for this query;
  Europe PMC OA full text was available for M (M/N); the assessment rests on the
  M."* Optionally expose the non-OA residue as a human "request full text" list.
  *Why this and not a second evidence path:* `prisma_counts['identified']`
  currently reports the **OA-filtered** hit count as "identified", which
  overstates coverage — a KER whose decisive papers are closed-access is today
  invisible with no trace in the record. The audit fixes that honesty gap for a
  few hundred lines. A full PubMed evidence path would cost: no full text for
  non-OA records (nothing to cut a verbatim span from, so either abstract-grounding
  — which silently changes what a grounded statement *is* — or a manual upload
  path); publisher-specific redistribution exposure from storing abstract bodies;
  a retrained Best Match ranker, i.e. *more* drift; plus dedup and rate limits.
  *Accept:* `test_pubmed_coverage.py` against recorded fixtures — the coverage
  ratio is computed and stored, the report renders it, **no abstract body is
  written to PonderDB, and zero PubMed-sourced records ever enter the
  `PassageStore` or produce a `GroundedStatement`**; a manual check on 3 real KERs
  reports the measured OA coverage fraction.
  *HB:* §3F/§3G · *Deps:* R-05, R-23

---

# Track V — Causal validity of the inference chain (phase R4)

> The chain is well engineered where it is verifiable — spans are checked,
> ratings are reasoned rather than counted, the BP x empirical matrix is a real
> improvement. Its causal claim rests on three things it does not yet establish:
> **the hypothesis selects its own evidence** (a mechanism is extracted from the
> KER, a query is built to retrieve literature on that mechanism, and the rating
> grades how well that literature supports it, with the search stopping once
> enough *support* has accumulated); **direction, temporality and dose-dependence
> are asserted by prompt and recorded nowhere**; and **"independent sources" is a
> count of distinct PMCIDs** under a rubric promising independence, consistency
> and low risk of bias.

- **[V-01] Make the stopping rule symmetric** — P0 · M · existing-rewrite
  *Change:* `_gather()` counts only `s.supports` into `supp` and breaks on
  `all(supp[k] >= target_per_key)`; `_tool_add_statement` caps supporting and
  counter separately but nothing ever *requires* counter evidence; `_FLOOR_AXES` /
  `_ensure_floor_axes` guarantee a retrieval attempt for an axis with zero
  statements but never for an axis with zero **counter** statements. Make the
  per-axis target a (supporting, counter) pair; add `_ensure_counter_evidence()`
  symmetric to the floor pass, using a disconfirmation-framed focused context;
  persist per-axis `counter_search_attempted` / `counter_queries_issued` so the
  report can distinguish "no counter-evidence exists" from "no counter-evidence
  was sought".
  *Why:* `verdict_engine` writes *"No admissible counter-evidence was identified;
  absence of contradiction is noted but does not by itself raise the rating"* — a
  sentence a reader takes as reassurance when it may only record that the support
  target filled first. Removing counter-evidence as a rating *gate* was correct
  (Phillips & Goodman); an asymmetric *search* is a different defect and is not
  addressed by it.
  *Accept:* a `PassageStore` containing only disconfirming passages yields ≥1
  counter statement per rated axis and the loop does not terminate on the
  supporting target; the report sentence reads "N counter queries issued, M
  counter statements grounded".
  *HB:* §3G-iii · *Blocks:* V-06, V-07, S-05

- **[V-02] Add a disconfirmation arm to corpus construction** — P0 · M · existing-rewrite
  *Change:* `build_search_query()` Step A extracts the mechanism and Step B asks
  for "the most relevant mechanistic literature for the DIRECT causal link"; the
  fallback is `f'{up} {dn} key event relationship causality'`. Add **Step C** — a
  second, independently generated query targeting disconfirmation (alternative and
  competing causes of the downstream KE, failure-to-replicate and null-result
  vocabulary, upstream KE occurring without the downstream KE, antagonist/blockade
  studies) — issued as its own search. Persist both arms under explicit keys
  (`mechanism_support`, `disconfirmation`) and as separate identified/retrieved
  streams in `synthesis/prisma.py`. Drop "causality" from the fallback query.
  *Why:* counter-evidence can only be found inside a corpus chosen for its
  relevance to the asserted link. No amount of in-corpus counter-search fixes a
  confirmatory sampling frame.
  *Accept:* `test_query_builder.py` asserts two distinct persisted arms, the
  disconfirmation arm non-empty and not a substring of the support arm; PRISMA
  renders per-arm counts; on ≥3 real KERs the disconfirmation arm returns PMCIDs
  absent from the support arm.
  *HB:* §3F · *Blocks:* R-22, S-05

- **[V-03] `evidence_confidence` is a distinct-PMCID count sold as independence** — P0 · M · existing-rewrite
  *Change:* the rubric states High = "multiple independent Open Access sources,
  consistent with each other, low risk of bias", but the value comes from
  `_parse_confidence(None, c['n_sources'])` where
  `n_sources = len({s.span.pmcid for s in supporting})`. Nothing tests
  independence, consistency or bias, and counter-evidence never lowers it. Either
  **(a)** compute an independence-adjusted count — collapse review→primary via
  shared reference lists, collapse same-first-author / same-institution /
  same-cohort clusters, exclude bank-only PMCIDs (V-04) — and require ≥2
  independent *clusters* for High; or **(b)** if that is not buildable now,
  rename the field `n_distinct_sources`, delete the rubric prose, and stop
  rendering it as a confidence judgement. `ordinal_cross_check()` uses the
  identical count and inherits the same defect.
  *Why:* three narrative reviews of the same primary studies, three papers from
  one laboratory, or three analyses of one cohort currently read as "High —
  multiple independent sources, consistent with each other, low risk of bias".
  This is the most attackable single claim in the method, and it is published in
  every report.
  *Accept:* three supporting statements from three review articles do **not**
  yield High; three from one PMCID plus two bank copies do not reach High; the
  rendered rubric text contains no claim the code does not evaluate.
  *Blocks:* S-03

- **[V-04] Carry statement-bank provenance into the rating call** — P0 · S · existing-rewrite
  *Change:* `build_evidence_context._summ()` emits only {id, claim, pmcid, quote,
  cite} — `origin`, `bank_validation_status`, `mechanism_similarity` and
  `reused_from_ker_id` are all present on `GroundedStatement` and are dropped, and
  bank PMCIDs enter `n_sources` on equal footing with fresh retrieval. Add the
  four fields, render them as an explicit tag ("[reused from KER x; mechanism
  similarity 0.49; unvalidated]"), exclude bank-only PMCIDs from the independence
  count, and forbid an axis whose supporting evidence is entirely bank-reused from
  reaching High.
  *Why:* the *gather* prompt is told about reused seeds; the **rating** call is
  not. The verdict model reasons over evidence selected for a different KER's
  mechanism at a 0.45 cosine threshold, possibly never human-validated, while
  believing it was retrieved for this KER. The provenance already exists in the
  data model and is withheld from the inference step.
  *Accept:* the prompt string for an axis containing a reused seed contains the
  tag and the similarity value; an all-bank axis cannot reach High.
  *Blocks:* A-07


- **[V-06] Separate "not assessed" from "searched and not found" from "counter-evidence only"** — P1 · M · existing-rewrite
  *Change:* `_resolve_rated_topic()`'s `if not supporting_ids` forces Not Specified
  / `evidence_confidence=Insufficient` identically whether there are 0 or 12
  counter statements and whether retrieval ever ran on that axis; `_emp_column()`
  then maps empirical "Not Specified" into the **Low** column, so BP High with
  zero empirical evidence returns overall Moderate. Add `empty_reason` ∈
  {not_searched, searched_not_found, counter_only} to `TopicResult.extra`, set
  from the focused-pass outcome (`_ensure_floor_axes` already knows whether a pass
  ran and whether the corpus was non-empty); give `_emp_column` a fourth column
  for `not_searched` that cannot produce Moderate; render the three states
  distinctly.
  *Why:* Becker KER7 justifies "strong plausibility + no empirical data →
  Moderate" for a KER where the data genuinely do not exist. Ponder applies the
  same cell when its own retrieval never ran, when it ran and found nothing, and
  when it found only contradicting evidence — three epistemically different
  situations collapsed into one Moderate.
  *Accept:* three records (never searched / searched-and-empty / counter-only)
  produce three distinguishable `empty_reason` values; the never-searched case
  cannot yield overall Moderate; three distinct rendered sentences.
  *HB:* §3G-ii, §4C-ii · *Deps:* V-01

- **[V-07] Give the output a refutation pole** — P1 · M · new
  *Change:* the descriptor ladders are confidence-*in-support* scales whose lowest
  rung still asserts support; nothing in `ConfidenceLevel` can express "the
  retrieved evidence argues against this link". Add an out-of-band `contradiction`
  block on `TopicResult` (flag + grounded narrative + statement ids), set when
  counter-evidence is substantial **and** the empirical pass returned
  `genuine_unexplained_inconsistency=true`, rendered as its own line and **never**
  as a Handbook rating value.
  *Why:* a KER the literature contradicts currently lands on Low or Not Specified,
  both of which read as "weakly evidenced" rather than "evidence points the other
  way" — a systematic optimism built into the measurement scale, not a rating
  error. Keeping it out of the ordinal preserves Handbook fidelity while making
  the finding reportable.
  *Accept:* a counter-dominant fixture renders an explicit "evidence inconsistent
  with the asserted upstream→downstream direction" block in MD/HTML/AOP-Wiki
  output with the counter statement ids, while the axis ratings stay within
  High/Moderate/Low/Not Specified.
  *HB:* §3G-iii · *Deps:* V-01

- **[V-08] Report the human-validated fraction; cap confidence at zero validation** — P1 · S · existing-rewrite
  *Change:* `build_evidence_context()` admits every non-REJECTED statement, so on
  a first run the published rating rests entirely on unreviewed extraction (and
  `test_pending_included` fixes this as intended). Keep the behaviour, but compute
  per-axis `n_accepted / n_admissible`, store it on `TopicResult.extra`, render it
  in every report and in the AOP-Wiki page block, and cap `evidence_confidence` at
  Moderate while that fraction is 0.
  *Why:* span validation proves the quote exists; it does not prove the claim is a
  faithful reading of the quote, that it is on-mechanism, or that it belongs on
  the axis it was filed under. Barring PENDING would break the product; disclosing
  the validated fraction costs nothing and is what makes the rating interpretable
  to the human who must adjudicate it.
  *Accept:* report and page render "rated over N admissible statements, M
  human-validated" per axis; a record with zero accepted statements cannot show
  High.

- **[V-09] Turn the no-High invariant into a clamp; fix the stale roll-up text** — P2 · S · existing-rewrite
  *Change:* `priority_rollup()` guardrail 2 is a bare
  `assert bp == HIGH and emp in (HIGH, MODERATE)` — stripped under `python -O`, so
  in a production interpreter the only thing enforcing "no overall High without
  High BP and ≥Moderate empirical" is the matrix literal. Replace with an explicit
  clamp that demotes and logs. Also `report.py:402` still tells the reader "the
  overall WoE is BP-anchored", which the matrix superseded.
  *Accept:* monkeypatching `_WOE_MATRIX` to an inconsistent cell yields a demoted
  result and a log line rather than an `AssertionError`; no "BP-anchored"
  description survives outside a historical note.
  *HB:* §4C-i, §4C-ii

---

# Track H — Handbook and AOP-Wiki alignment

> Runs in parallel with R from the start. The rubric text and topic structure are
> close to v2.8; the remaining defects are about **provenance** — what Ponder
> tells the model, and the reader, about where its rubrics come from.

- **[H-01] KER applicability runs the §2I Key-Event rubric, not §3D — and forbids the evidence §3D requires** — P0 · M · existing-rewrite
  *Change:* `prompts.py:124-151` `APPLICABILITY_DESCRIPTORS` is labelled
  "Handbook descriptors (§3D, KER-level) — reproduced VERBATIM" and `:278` tells
  the model these are "§3D applicability descriptors VERBATIM". The text is
  verbatim **§2I**, the *Key Event* page rubric ("by definition a KE must be
  measurable in the species/taxonomic group/lifestage/sex defined … multiple
  orthogonal methods"). §3D's KER-level calls are different text and different
  semantics — Low "biologically plausible but has not been shown experimentally …
  may be computationally derived"; Moderate "some limited supporting in vitro
  and/or in vivo experimental evidence"; High "considerable supporting evidence …
  **including** evidence of temporal, dose-response, and/or incidence concordance
  between the two KEs for the group in question". Compounding it, `:272-274`
  hard-codes "applicability is about whether the KE is MEASURABLE … NOT about
  causal dose-response / temporal / incidence concordance … Do not conflate them"
  — forbidding exactly the evidence §3D's High descriptor demands. Add
  `KER_APPLICABILITY_DESCRIPTORS` (§3D verbatim) and use it in
  `build_applicability_prompt`; rename the existing constant
  `KE_APPLICABILITY_DESCRIPTORS` and keep it unused until KE pages exist (A-06);
  delete the anti-concordance instruction; update `topics.py:59,68,77`
  `handbook_section` from "2I / 3D" to 3D-i / 3D-iii / 3D-ii.
  *Why:* this is the one place where the verbatim-fidelity claim is false in
  substance rather than citation — a Key-Event rubric run on a KER page, with the
  model instructed against the correct rubric's own evidence class. Every
  taxonomic/sex/life-stage call and the Domain of Applicability synthesis inherit
  it, and `registry_payload()` publishes the wrong section label to the frontend.
  *Accept:* `tests/unit/test_prompt_fidelity.py` asserts each line of the new
  constant is a whitespace-normalised substring of an extracted §3D fixture and
  that "NOT about causal dose-response" appears in no KER-axis prompt;
  `test_topics.py` asserts the three applicability sections start with "3D".
  *HB:* §2I p.23; §3D p.28 · *Blocks:* H-07, A-06

- **[H-02] Fix the Uncertainties-and-Inconsistencies attribution** — P0 · S · existing-rewrite
  *Change:* `topics.py:122` sets `handbook_section='3G-ii / Annex 1 #3'` and the
  prompt header says §3G-ii. It is **§3G-iii**, and Annex 1 contains exactly three
  numbered considerations (biological plausibility, essentiality of KEs, empirical
  support) — none of which is uncertainties. Set `'3G-iii'`, drop the Annex 1
  attribution, fix the prompt header. Also correct the stale `topics.py:44`
  comment "the 12-topic catalog" (the registry has 16; `test_topics.py:9` already
  asserts 16).
  *Accept:* `test_topics.py` asserts the section is `3G-iii` and that no topic
  claims "Annex 1 #3" other than `empirical_support`.
  *HB:* §3G-iii p.31

- **[H-03] Publish the §3G-ii empirical-evidence table (Handbook Table 3)** — P1 · M · existing-rewrite
  *Change:* `StudyEvidenceRecord` already stores species, sex, life stage,
  stressor, up/down effect, dose, time and incidence — each with its own verified
  span — plus the PMCID, and **none of it reaches a report**: `report.py:61-66`
  and `aopwiki_page.py:229-236` render only the LLM's `by_species` verdict grid.
  Add a `_study_records_table()` to both renderers emitting the Table-3 columns
  (species/life-stage/sex tested · stressor · upstream event, benchmark dose
  preferred · downstream event · effect on upstream Y/N · effect on downstream
  Y/N · citation), placed above the concordance grid; mirror it into
  `xml_builder._build_vendor_specific` as a `<study-records>` block.
  *Why:* §3G-ii states the preferred basis for empirical support is tables with a
  short description of the observed support and its references, "based on
  benchmark doses to the extent possible", and Annex 1 fn 6 repeats that the call
  is "normally considered on the basis of tabular presentation". Ponder publishes
  the judgement and withholds the evidence table the judgement is read off — the
  one artefact a reviewer would check.
  *Accept:* `test_empirical_table.py` — three study records produce a table in MD
  and HTML containing the stressor, both dose/time values and the PMCID for every
  record, with no record silently dropped.
  *HB:* §3G-ii p.29-30, Table 3; Annex 1 item 3 fn 6 · *Blocks:* H-04, S-02

- **[H-04] Dose / Temporal / Incidence as named sub-sections, not rated topics** — P1 · S · existing-rewrite (decision D2)
  *Change:* keep one rated `empirical_support` topic; emit three named prose
  sub-sections generated from the by-species grid plus the Table-3 records,
  rendered as level-5 sections inside `_empirical_inner` and the equivalent block
  in `report.py`, each unrated. Record the decision and close the old Phase-4 item.
  *Accept:* the three level-5 sub-headings exist under Empirical Evidence;
  `rated_topic_keys()` is still exactly the three axes.
  *HB:* §3G-ii sub-headings; Annex 1 item 3 · *Deps:* H-03

- **[H-05] Feed quantitative understanding into the empirical-support consideration** — P1 · S · existing-rewrite
  *Change:* `verdict_engine.py:324` documents "Quantitative understanding is NOT an
  input to the number — narrative qualifier only". Annex 1 item 3 **footnote b**
  says the opposite: "relevant information from the *Quantitative Understanding*
  section of the KER description should be considered as part of the overall
  weight of evidence evaluation of the concordance of empirical observations and
  consistency for the KER". Run the QU subtopic passes *before* the
  empirical-support pass and pass their response-response / time-scale findings
  into `build_empirical_support_prompt` as a `qu_context` block quoting the
  footnote. Do **not** make QU a term in `priority_rollup` — the change is to the
  reasoning input, not the arithmetic.
  *Why:* a response-response curve or a measured lag *is* concordance evidence.
  It also removes a real failure mode: a KER with a published dose-response model
  but no paper co-measuring both KEs can currently only be rated Low.
  *Accept:* the empirical-support prompt contains the QU narrative when one
  exists, and `priority_rollup` output is unchanged for all 12 (BP, empirical)
  combinations.
  *HB:* Annex 1 item 3 fn b, p.47

- **[H-06] Relabel the combined indicator as a schema obligation** — P1 · S · existing-rewrite (decision D3)
  *Change:* `topics.py:186-188` still declares `label='Overall KER WoE'`,
  `handbook_section='Annex 1'` — the only remaining place Ponder claims Handbook
  authority for the combined indicator (`verdict_engine`, `prompts`, `report` and
  `xml_builder` already say correctly that it is a Ponder convenience). Set
  `label='KER confidence summary indicator'`, `handbook_section=''`, add a
  `non_handbook: bool` field on `Topic` set True here and surfaced in
  `registry_payload()` so the frontend can mark it.
  *Accept:* `test_topics.py` asserts empty section and `non_handbook is True`; a
  grep test asserts no module labels it "Overall KER WoE"; the AOP-Wiki-format
  page does not show it (it already does not).
  *HB:* none — `aop-wiki.xsd` key-event-relationship/weight-of-evidence/value ·
  *Blocks:* A-03, A-04

- **[H-07] Per-constant source attribution + a fixture-backed verbatim test** — P1 · M · new
  *Change:* the `prompts.py` docstring claims every descriptor is "quoted exactly
  … (Annex 1, Annex 2, §3D)". Three are not literal quotes of the source they
  name: BP High merges the Annex 1 cell with "(canonical knowledge)" from §4C-i;
  the QU descriptors condense Annex 2's four characteristic lines per level into
  one semicolon-joined sentence (and Americanise "generalizes"); the applicability
  block is §2I (H-01). Add a `_SOURCES` map giving each constant its page/line
  provenance, render it in the report methods block, and add
  `test_prompt_fidelity.py` with a committed fixture of the relevant Handbook
  pages asserting each descriptor is either a whitespace-normalised substring of
  its named source or registered in an explicit `_CONDENSED` allowlist with the
  lines it condenses.
  *Why:* the verbatim claim is the whole basis of the fidelity argument and is
  load-bearing in the paper. Three deviations exist today and nothing prevents a
  fourth. The two condensations are defensible *as condensations* — they are not
  defensible while labelled "reproduced VERBATIM".
  *Accept:* the test passes with the fixture checked in; the report methods names
  a page/line source for every descriptor block it quotes.
  *Deps:* H-01

- **[H-08] Separate Handbook authority from Becker 2015** — P2 · S · existing-rewrite
  *Change:* several sites write "Handbook §4C-i; Becker et al. 2015" and "Becker
  KER7" as a single citation. The Handbook's authority for "most influential
  consideration" is Meek et al. (2014; 2014a), and for the rank ordering Meek et
  al. (2014b) (Annex 1 fn 1); "KER7" is a worked example inside the Becker paper
  with no Handbook counterpart. Reword to "Handbook §4C-i (citing Meek et al.
  2014)" and keep Becker/KER7 as a separate, clearly non-Handbook sentence where
  the matrix is justified.
  *Why:* every sentence that fuses the two reads as if the Handbook prescribed the
  matrix. That distinction is the difference between "Handbook-aligned" and
  "Handbook-inspired" in review.
  *Accept:* a grep test asserts no string contains "Handbook" and "Becker" inside
  one citation parenthesis; the methods renders two attributions.

- **[H-09] Let biological plausibility abstain when no descriptor fits** — P1 · S · existing-rewrite
  *Change:* the Handbook's BP "Low" rung reads "There is empirical support for a
  statistical association between the KEs, but the structural or functional
  relationship between them is not understood" — it **presupposes association
  data**. A KER with mechanistic reasoning and no association data fits none of
  High/Moderate/Low, yet the prompt forces a choice. Add a required
  `descriptor_fit` ∈ {High, Moderate, Low, none} to the BP response schema and
  have `_resolve_rated_topic` abstain to Not Specified with an explicit "no
  Handbook descriptor fits this evidence pattern" narrative when it is `none`.
  *Why:* a rubric whose rungs are not exhaustive will still return a rung if you
  demand one; the model snaps to the nearest label and the reader treats it as a
  graded judgement. The non-fit rate is also diagnostic.
  *Accept:* a mechanism-only fixture returns `descriptor_fit='none'` and Not
  Specified rather than Low; the rate is reported in the benchmark run.
  *HB:* §3G-i / Annex 1 #1

- **[H-10] Life Stage Applicability is assessed but can never be exported** — P1 · M · existing-rewrite
  *Change:* `xml_builder._build_applicability` emits sex rows and taxonomy rows and
  never `<life-stage>`; `xsd_types.py` has `XSD_SEX_VALUES` + `canonical_sex` but
  no life-stage equivalent, and the controlled-vocabulary note is injected only for
  the sex axis — yet life stage is equally a **closed** XSD enumeration. Add
  `XSD_LIFE_STAGE_VALUES`, synonyms and `canonical_life_stage()`, extend the vocab
  note, and emit `<life-stage>` between the sex and taxonomy loops (XSD sequence
  order), logging-and-skipping unmappable terms as the sex path does.
  *Why:* one of the three §3D axes is a dead end at export — Ponder spends an LLM
  pass and a full-text scan on it and the result reaches only the HTML report, so
  a KER page exported from Ponder cannot round-trip with its life-stage domain
  intact.
  *Accept:* a life-stage export test mirroring the sex test, plus an
  unmappable-term logging test; `validate_xml` returns no errors.
  *HB:* §3D-ii · *Blocks:* H-12

- **[H-11] Emit §3D-iv evidence-supporting-taxonomic-applicability** — P1 · S · existing-rewrite
  *Change:* the XSD defines
  `key-event-relationship/evidence-supporting-taxonomic-applicability` and
  `build_ker_xml` never writes it — it jumps from applicability straight to
  references. Populate it from the `domain_of_applicability` synthesis narrative
  plus `most_restrictive`, in the required sequence position.
  *Why:* the §3D-compliant Structure/Function/Regulation reasoning and the
  NCBI-tagged taxonomic table are currently exported only inside the
  vendor-specific extension — visible to Ponder and nothing else. Filling this is
  the difference between an export an AOP-Wiki author can paste in and one they
  must retype.
  *Accept:* the element is present and non-empty whenever the topic exists, in the
  right position, with `validate_xml` clean.
  *HB:* §3D-iv · *Blocks:* H-12

- **[H-12] KER-page round-trip test plus a declared lossy-field manifest** — P1 · M · new
  *Change:* the export is validated against the XSD but nothing re-parses it. Add
  `test_xml_roundtrip.py`: build → validate → parse back → assert every field in a
  declared `ROUNDTRIP_FIELDS` map survives. Add `docs/XSD_MAPPING.md` naming what
  provably cannot round-trip and why — above all **the per-axis BP and empirical
  H/M/L ratings**, which the XSD gives as narrative strings only (there is no
  KER-level confidence slot for them; they exist only as
  `aop/.../relationship/evidence` at AOP level) — plus NCBI taxon ids, per-topic
  table rows, grounded spans and `evidence_confidence`.
  *Why:* schema-validity proves the document is well-formed, not that the
  assessment survives it. The manifest matters as much as the test: a user whose
  Moderate/High calls vanish on import should read that in a document, not
  discover it.
  *Accept:* the round-trip test passes; every `EvaluationRecord` field is
  classified round-trip / vendor-specific-only / dropped, none unclassified.
  *Deps:* H-10, H-11

- **[H-13] Evidence Collection Strategy must state the §3F elements it does not satisfy** — P1 · S · existing-rewrite
  *Change:* the deterministic `evidence_strategy` prose reports databases, search
  terms, date window, OA filter, per-topic queries, MeSH flag and PRISMA counts.
  §3F additionally asks for screening inclusion/exclusion criteria and
  methodology, study-quality assessment considerations, and the data-extraction
  strategy. Append three paragraphs: (i) inclusion/exclusion stated as what they
  actually are — the OA filter, the preprint guard, the date window, the
  publication-type selection and the caps **as a sampling frame**; (ii) "no formal
  study-quality appraisal was performed", named as a §3F deviation; (iii) the
  data-extraction strategy = grounded-statement extraction with verbatim-span
  validation plus the `StudyEvidenceRecord` schema.
  *Why:* the cheapest available fix to the largest honest gap. §3F cannot be
  closed by adding corpora, but a page whose Evidence Collection Strategy silently
  omits screening criteria and quality appraisal reads as if they were done.
  Declaring them converts a fidelity failure into a documented limitation, which
  is what the section actually requires.
  *Accept:* the narrative contains the resolved OA filter string, the caps, the
  words "no formal study-quality appraisal", and a data-extraction paragraph, and
  the same text appears in MD and HTML methods.
  *HB:* §3F p.28-29

- **[H-14] Exempt the biological-plausibility query from the review exclusion** — P2 · S · existing-rewrite
  *Change:* `epmc.py:253-262` appends the `NOT (PUB_TYPE:"Review" …)` clause when
  `research_only` holds — i.e. only when the user explicitly selects research
  types and not reviews (the default path applies no type filter and **does**
  include reviews). When research-only is selected, pass `allow_reviews=True` for
  the BP axis query specifically, so BP still reaches secondary sources while
  empirical support stays primary-only.
  *Why:* §3G-i explicitly sanctions reviews for this axis — where a relationship
  is canonical it is "unnecessary and impractical to cite the relevant primary
  literature". *(This also narrows the old scorecard finding that reviews are
  excluded by default: on the current tree they are not.)*
  *Accept:* with research-only selected, the BP query lacks the clause while the
  empirical-support query retains it.
  *HB:* §3G-i

- **[H-15] Add the §3G-ii "Other Evidence (optional)" subsection** — P2 · S · new
  *Change:* no module mentions it. Register an `other_empirical_evidence` PROSE
  topic (§3G-ii), place it after `empirical_support` and before
  `uncertainties_inconsistencies`, prompt it for grounded evidence that a
  sufficient change in KEup leads to a change in KEdown but does *not* fall under
  dose/temporal/incidence concordance, and render it as a level-5 subsection.
  *Why:* it is a named AOP-Wiki KER-page subsection, and it is where genuinely
  informative non-concordance evidence (knockout rescue in the same system,
  mechanistic co-localisation, human biomonitoring) currently has nowhere to go —
  today such statements are forced into the concordance grid as "untestable" or
  dropped.
  *Accept:* the key exists, is unrated, sits in the right order position, and the
  section appears in the page HTML.
  *HB:* §3G-ii

- **[H-16] Supporting/counter counts and per-topic rationale in the reports** — P1 · S · existing-keep
  *Change:* `supporting_statement_ids` / `counter_statement_ids` are stored on
  every `ConsiderationResult` and `TopicResult` and rendered in neither report;
  the per-topic evidence rationale is likewise absent. Add both. Pair the counts
  with V-08's validated fraction and V-01's counter-query counts so the sentence
  reads as effort **plus** yield: "N counter queries issued, M counter statements
  grounded; rated over K admissible statements, J human-validated".
  *Why:* promoted out of cosmetic polish. Annex 1's tables are rating **and
  rationale** pairs, so a per-topic rationale is a prerequisite for the Annex 1
  export (A-02); and with an asymmetric search the supporting:counter ratio is the
  minimum disclosure a reader needs to interpret any rating.
  *Deps:* V-01, V-08 · *Blocks:* A-02

---

# Track A — Full-AOP evaluation

> Starts after gate G4. An AOP assessment is N KER assessments: an unpinned
> corpus and unmeasured per-KER variance compound across the network, and
> `aop_ker_links` would be built on evaluation rows that cannot be reproduced.
> Design basis: the AOP-level expansion plan, corrected by A-01 and A-03.

- **[A-01] Essentiality is ONE AOP-level call with ONE rationale** — P0 · M · existing-rewrite (decision D4)
  *Change:* the expansion plan declares
  `ke_essentiality: list[ConsiderationResult]  # per-KE (id + rating + narrative)`
  and registers `key_event_essentiality` as RATED per KE. §4B: "confidence in the
  supporting data on essentiality is considered **for the entire AOP**, including
  KERs and KEs". Annex 1 fn 5: "while the extent of the supporting data on the
  essentiality of each of the KEs is addressed separately …, delineation of the
  degree of confidence is based on consideration of evidence for all of the KEs
  within the AOP and therefore, **only one rationale is required**". The Annex 1
  item-2 table has a single cell, and the XSD's
  `overall-assessment/key-event-essentiality-summary` is one string. Restructure
  to `ke_essentiality_evidence: list[KeEssentialityEvidence]` (per-KE manipulation
  evidence — study type, what was blocked or modified, observed impact on
  downstream KEs/AO, grounded spans, **no rating field**) **plus** one rated AOP
  topic carrying a single `ConfidenceLevel` and a single rationale, **plus** a
  required essentiality-specific uncertainties narrative (§4B makes that its own
  sub-element: studies where blockage did not impact later KEs, discordance judged
  on study-design adequacy and detection sensitivity, and KEs with no essentiality
  data at all).
  *Why:* per-KE H/M/L ratings would be an invented element at exactly the point
  the AOP layer adds the one genuine Handbook WoE consideration Ponder does not
  yet assess — repeating, at AOP level, the error the KER roll-up was just
  corrected for, and harder to undo there because it would propagate into the DB
  payload, the panel, the exports and the benchmark.
  *Accept:* exactly one `ConfidenceLevel` for essentiality (a test asserts no
  per-KE rating field exists), one rationale, one essentiality-uncertainties
  string; the AOP page emits a per-KE evidence table with **no confidence
  column**; the §4B rubric is embedded verbatim and covered by H-07 with the
  attribution "§4B, cross-referencing Annex 1" — not "Annex 1" alone, since the
  quoted bullets are §4B's text.
  *HB:* §4B p.39; Annex 1 item 2 + fn 5 · *Deps:* H-07 · *Blocks:* A-02, A-05

- **[A-02] Export the Annex 1 AOP assessment-summary tables as the AOP deliverable** — P1 · M · new
  *Change:* Annex 1 is not prose guidance, it is a fillable template: Table 1
  (support for biological plausibility of KERs — defining question + H/M/L columns,
  then one row per KER with "Biological Plausibility of the MIE ⇒ KE1 is xxx.
  Rationale:"), Table 2 (support for essentiality of KEs — one AOP-wide cell),
  Table 3 (empirical support for KERs — one row per KER). Add
  `backend/synthesis/annex1_table.py` producing exactly these from the AOP record,
  with the verbatim defining questions and descriptor columns as headers, exported
  to MD/HTML/CSV alongside the AOP page. **This is the primary AOP-level
  artifact**; the heatmap (P-07) becomes its visualisation.
  *Why:* a heatmap cell cannot be reviewed; an Annex 1 row can. It is also the
  single highest-value output for the paper, being directly comparable to the four
  published AOP assessment summaries Annex 1 links (AOPs 15, 23, 38, 42).
  *Accept:* for an AOP with N assessed KERs the exporter emits three tables;
  Tables 1 and 3 have exactly N rationale rows with the verbatim Annex 1 defining
  question in the header; Table 2 has exactly one rationale cell; a golden-file
  test compares headers against the Annex 1 fixture.
  *HB:* Annex 1 p.45-47 · *Deps:* A-01, H-16 · *Blocks:* S-02

- **[A-03] Map the AOP topic registry onto §4A-4F; drop the rated AOP-level roll-up** — P1 · S · existing-rewrite
  *Change:* the plan gives the AOP topics no `handbook_section` values and marks
  `aop_weight_of_evidence` RATED (a roll-up of per-KER indicators + essentiality).
  Assign: domain of applicability §4A, essentiality §4B, the per-KER BP/empirical
  review §4C-i/§4C-ii, modulating factors §4D, quantitative considerations §4E,
  potential applications §4F. Make `aop_weight_of_evidence` **SYNTHESIS and
  UNRATED** — narrative keyed to `overall-assessment/weight-of-evidence-summary` —
  with the per-consideration confidence calls carried by the Annex 1 tables, not
  by a new aggregate level. §4's stated purpose is "not to reproduce or reiterate"
  the component assessments.
  *Why:* the plan's own footnote concedes a rolled-up AOP H/M/L is a Ponder
  convenience; the fix is not to create it rather than to create it and caveat it.
  *Accept:* exactly one RATED AOP topic (essentiality); every AOP topic key maps
  to a §4 subsection or is explicitly flagged non-Handbook; every
  `overall-assessment` XSD child has at least one producing topic.
  *HB:* §4A-4F p.37-42 · *Deps:* H-06, A-01 · *Blocks:* A-05

- **[A-04] AOP XML must populate the required per-relationship confidence elements** — P1 · S · new
  *Change:* every `relationship` element requires `adjacency`,
  `quantitative-understanding-value` and `evidence`, none optional. The planned
  AOP page/XML must emit, per KER: adjacency from the structure, the QU topic
  rating, and the KER confidence summary indicator as `evidence`. Document the
  unassessed-KER policy: emit "Not Specified" (a member of the enumeration) rather
  than omitting the element, which would be schema-invalid, and list which KERs
  were Not Specified so a reader cannot mistake an unassessed KER for a weak one.
  *Accept:* an export with one assessed and one unassessed KER validates clean and
  shows "Not Specified" on the unassessed relationship; the page lists them.
  *Deps:* H-06 · *Blocks:* A-05

- **[A-05] Cut the first AOP release to the §4A-4F minimum** — P1 · L · existing-rewrite (decision D8)
  *Change:* of the plan's 19 lettered steps, release 1 = A ingestion, B data+DB,
  C topic registry (as corrected by A-03), D orchestrator, E derive-assessment,
  F essentiality (as corrected by A-01), G API, H export, K validation, plus the
  Annex 1 tables (A-02). Defer to release 2+ and reclassify as product features in
  Track P: biological-level stratification and the evidence-type map, the heatmap,
  the prompt editor, the holistic LLM comparison, the from-scratch builder, PDF
  upload, and the welcome/projects page.
  *Why:* nothing in Section 4 requires level stratification, a prompt editor, PDF
  ingestion, a from-scratch builder or a project picker. Keeping them in one
  undifferentiated 19-step table is the main reason the AOP layer reads as larger
  than the engine work sequenced ahead of it.
  *Accept:* one real AOP (e.g. AOP 42) loads, enumerates its KERs, assesses them
  with the **unmodified** KER engine, derives the §4A-4F overall-assessment
  fields, emits schema-valid AOP XML and the three Annex 1 tables; the standalone
  KER regression suite is unchanged and green.
  *Deps:* A-01, A-03, A-04

- **[A-06] Keep the KE-page (§2) and KER-page (§3) rubrics separate** — P2 · S · new
  *Change:* once the AOP layer assesses KEs, register the §2I descriptors retained
  by H-01 against KE-scoped prompts only, and assert at the prompt-builder
  boundary that no KER prompt imports the KE set or vice versa. Keep the KE-page
  `measurement-methodology` element distinct from KER evidence: a KE measurement
  method is §2 content and must not justify a KER confidence call.
  *Why:* H-01 shows the two rubrics have already been crossed once; the AOP layer
  is where both become live simultaneously, so the separation needs to be an
  enforced invariant rather than a convention.
  *Accept:* an import/assertion test fails if either set crosses the boundary.
  *Deps:* H-01

- **[A-07] Track the bank reuse graph and de-duplicate shared evidence** — P1 · M · new
  *Change:* add a `statement_reuse(statement_id, source_evaluation_id,
  target_evaluation_id, target_ker_id, mechanism_similarity, created_at)` table
  written by `gather_bank_evidence()`, with a fan-out query
  (statement → the KERs it has seeded). Any AOP-level synthesis must intersect the
  per-KER evidence sets, count a shared statement **once**, and report the shared
  fraction.
  *Why:* at KER level, reuse is a defensible efficiency. At AOP level it is
  pseudo-replication with a direction — the same statement can support several
  KERs along one pathway, and a pathway-level confidence treating those KERs as
  independently evidenced compounds one source. The provenance must exist
  **before** the AOP layer is built. (`db.py:138` already prevents re-banking
  reused copies, so the fan-out is recoverable — it just is not recorded.)
  *Accept:* the query returns both target KER ids for a reused statement; an AOP
  roll-up test over two KERs sharing one statement reports
  `n_independent_statements = total - 1` and surfaces the shared fraction.
  *HB:* §4 · *Deps:* V-04

- **[A-08] Multi-KER batching, then AOP networks** — P3 · XL · existing-keep
  *Change:* scale to multiple KERs in one run, then to AOP networks (shared-KE
  assembly). Unchanged in intent from the old Phase 6; explicitly behind A-05 and
  A-07.

---

# Track S — Validation and dissemination

> The benchmark is Ponder's only external-validity claim. Two things must land
> before any number is generated: the pipeline must stop reading the reference
> answer (S-01), and the quarantine must be a package boundary rather than an
> intention (S-02).

- **[S-01] Blind the benchmark — the pipeline currently reads the reference answer** — P0 · M · new
  *Change:* `_build_context()` injects "### AOP-Wiki KER Description"
  (`ker.description`) and "### AOP-Wiki Evidence Collection Strategy" into the
  gather prompt, and `build_search_query()` takes
  `evidence_collection_strategy` as Step-A context. For an OECD-endorsed KER
  those two fields **are the reference's own prose and the reference author's own
  search strategy**. Add a `reference_blinded` evaluation mode withholding both
  (KE titles, ids and ontology refs only, plus the structure needed for topic
  scaffolding) and run every benchmark KER in it; report blinded and unblinded
  agreement as separate arms.
  *Why:* agreement measured with the endorsed description in the prompt partly
  measures paraphrase of the reference, and the evidence-collection-strategy field
  additionally hands over the reference author's search terms, so the corpora are
  not independent either. This is the single defect that would make a referee
  reject the validation study outright, and it is invisible from the output — the
  ratings look like judgements.
  *Accept:* in blinded mode neither field appears in any captured prompt string
  (asserted over the recorded prompts for a full run); the benchmark reports n,
  agreement and confusion matrix separately for both arms and states the
  difference.
  *HB:* §3E, §3F · *Blocks:* S-03, S-04

- **[S-02] Make the quarantine mechanical; define what counts as an endorsed reference** — P1 · M · existing-rewrite
  *Change:* put the reference reader in `backend/benchmark/reference_reader.py` —
  a package with **no reverse dependency** on `backend.assessment` — returning a
  frozen `ReferenceRecord` read only from
  `aop/.../relationship/{evidence, quantitative-understanding-value}` plus
  overall-assessment prose. Gate eligibility on the status fields explicitly,
  distinguishing author status from `oecd-status`, and record **which tier** the
  reference holds (under development / open for comment / under review / EAGMST
  approved / WNT-WPHA endorsed). Persist the reference snapshot version with the
  comparison.
  *Why:* the benchmark is circular the moment a reference rating can reach a
  prompt, a query, a bank-reuse decision or the roll-up. An intention stated in a
  design document is not a guarantee; an import-graph test is. And "agrees with
  AOP-Wiki" versus "agrees with an EAGMST-approved assessment" are claims of very
  different strength — the paper will be read for the stronger one.
  *Accept:* (a) an import-graph test fails if any assessment/retrieval/agent
  module imports `backend.benchmark`; (b) a determinism test asserts the
  `topic_results` of a run with a reference loaded are byte-identical to the same
  run without one; (c) every comparison records reference AOP id, snapshot version
  and OECD status tier.
  *Deps:* A-02, H-03, R-08, R-05 · *Blocks:* S-03

- **[S-03] Specify the agreement design: unit, statistics, n, pre-registered criterion** — P0 · L · existing-rewrite
  *Change:* replace the one-line "Benchmark vs AOP-Wiki" with a written analysis
  plan plus `scripts/benchmark_agreement.py`. **Unit** = one (KER, axis) rating,
  with biological plausibility, empirical support and quantitative understanding
  compared **separately**; exclude the combined indicator (no gold standard — the
  AOP-Wiki publishes no counterpart). **Per axis** report: the full 4x4 confusion
  matrix; linear-weighted Cohen's kappa **and** Gwet's AC2 (endorsed marginals are
  High-heavy, where kappa is unstable); the **mean signed ordinal difference**, to
  detect systematic optimism rather than mere disagreement; and "Not Specified" as
  a separate non-ordinal category reported as a coverage rate — **never folded
  below Low**, and never using `_emp_column`'s internal collapse of Not Specified
  into the Low column, which is a roll-up convenience and would bias concordance
  toward agreement at the Low end. Test directional bias with a
  marginal-homogeneity test on the ordered 3x3 table (Bowker / Stuart-Maxwell, or
  an exact sign test on signed level differences), not by eyeballing. Refuse to
  print kappa below a pre-registered n and print the confusion matrix instead.
  Pre-register success as an **interval** criterion (e.g. weighted-kappa 95% CI
  lower bound > 0.40 and |mean signed difference| < 0.3 levels per axis) and
  publish the matrix whether or not it is met.
  *Sample size:* a Monte Carlo under a High-skewed reference marginal puts the 95%
  CI half-width on a linear-weighted kappa of 0.60 at ≈±0.26 at n=30, ±0.16 at
  n=75 and ±0.15 at n=100 — so **roughly 100 KERs per axis** are needed for an
  informative interval, and a 10-20 KER study cannot distinguish good agreement
  from chance. *(Provisional: simulated under an assumed marginal distribution,
  not observed AOP-Wiki marginals. Recompute once the endorsed-rating
  distribution is pulled, before pre-registering n.)*
  *Accept:* a committed analysis plan naming unit, statistics, n and the success
  criterion **before** the run; the script reproduces matrix + both coefficients +
  bootstrap CIs from a stored results table; synthetic tables with known kappa
  reproduce published values; a table containing Not Specified yields identical
  kappa to the same table with those rows removed.
  *Deps:* S-01, S-02, R-20, R-10 · *Blocks:* S-04

- **[S-04] Measure the reference's own inter-rater reliability** — P1 · L · new
  *Change:* 2-3 independent AOP assessors re-rate a 20-25 KER subset from the same
  verbatim Handbook descriptors, blinded to the AOP-Wiki page. Report human-human
  weighted kappa per axis in the same table as Ponder-human agreement, and express
  Ponder's agreement as a fraction of that ceiling.
  *Why:* AOP-Wiki endorsed ratings are single-panel expert judgements with no
  published reliability. If two experts agree at kappa 0.5 on empirical support, a
  Ponder-vs-wiki kappa of 0.5 is **at** the human ceiling and 0.7 would be
  suspicious rather than excellent. Without the ceiling no observed value is
  interpretable in either direction.
  *Accept:* human-human weighted kappa with bootstrap CI per axis alongside the
  Ponder-human value, from the same subset, with the blinding procedure
  documented.
  *Deps:* S-03

- **[S-05] Thin-evidence arm built around negative controls** — P1 · M · existing-rewrite
  *Change:* replace "run small examples where little exists" with a specified arm:
  ~20 KERs from the lowest AOP-Wiki evidence tiers **plus ~5 negative controls** —
  KE pairs with no plausible mechanistic link, built by pairing an upstream KE with
  a downstream KE from an unrelated AOP in a different organ system. Fixture at
  `tests/benchmark/negative_controls.json`. Pre-register: negative controls must
  yield Not Specified, Low, or a contradiction flag; **any Moderate or High on a
  negative control is a release-blocking failure.**
  *Why:* agreement with endorsed KERs cannot detect a pipeline that manufactures
  support, because endorsed KERs are mostly real. The only test that can is one
  where the correct answer is "no". Given a mechanism-extraction step that will
  produce a plausible-sounding mechanism for any KE pair, a query built from it,
  and a rating pass that grades support over the corpus it selected, the
  negative-control rate is the headline validity number of the whole method — and
  the first thing a reviewer will ask for.
  *Accept:* the set is committed; the benchmark reports the Moderate/High rate on
  negative controls per axis, target 0, with any non-zero case reproduced with its
  full evidence trail.
  *Deps:* V-01, V-02

- **[S-06] Reliability and discrimination instead of calibration** — P2 · M · existing-rewrite (decision D6)
  *Change:* drop the "confidence calibration" phase. Test instead (a)
  **reliability** — test-retest across reruns on a pinned corpus and across benign
  prompt perturbations (descriptor order, evidence order — `_format_evidence`
  feeds statements in collection order, so order effects are cheap and real to
  test), reported as per-axis modal agreement; (b) **discrimination** — does the
  rating order KERs the way blinded human assessors do (Spearman on the ordinal
  over the S-04 subset). Reserve "calibration" for the per-statement
  direction/faithfulness classifier, calibrated against its labelled
  fixture.
  *Accept:* docs no longer claim rating calibration; a reliability figure (modal
  agreement per axis over k reruns and ≥2 evidence orderings) and a discrimination
  statistic against blinded human ranks are both reported.
  *Deps:* R-20

- **[S-07] State the endorsement pipeline honestly wherever Ponder's status appears** — P2 · S · new
  *Change:* add a "Status and standing" block to the About panel, the Docs page and
  every report's methods: (i) a Ponder assessment is a draft for expert
  adjudication with **no OECD standing** (the AOP-Wiki page export already carries
  a version of this note — propagate the wording); (ii) AOP-Wiki development-status
  tags are author-side and are not endorsement; (iii) EAGMST approval, WNT/WPHA
  endorsement and Joint Meeting declassification are distinct steps, and
  endorsement expresses confidence in the review **process** rather than automatic
  regulatory applicability; (iv) nothing Ponder produces enters that pipeline
  without an author submitting it. Where a benchmark reference is used, print its
  tier.
  *Why:* a tool that reproduces an AOP-Wiki KER page, in AOP-Wiki styling, with
  Handbook descriptors quoted verbatim, invites the inference that its output has
  a standing it does not have. Cheap to bound, expensive to walk back.
  *Accept:* the four statements appear in About, Docs and both report renderers; a
  render test asserts their presence; no Ponder surface uses "compliant",
  "endorsed" or "approved" about its own output.

- **[S-08] Write the method + validation paper** — P2 · L · existing-keep
  *Depends on:* R-20 (a measured stability number), S-03/S-04/S-05 (the validation
  results), H-07 (the fidelity claim made testable), R-22 (the estimand stated).

- **[S-09] Dissemination and funding** — P3 · — · existing-keep
  Workshop/hackathon user testing; PARC approach for whole-AOP-Wiki evaluation
  funding; ESTIV for sustainability.

---

# Track P — Platform, UX and multi-user

> Product features. Ordered on product grounds, not Handbook grounds. Nothing
> here gates a release gate.

- **[P-01] Multi-user platform** — P3 · XL · new — ✅ done 2026-10-24
  Landing page with email/password sign-in, per-user projects, three rights
  levels (full / curator / read-only) enforced by a default-deny route policy
  over every endpoint, and a console carrying projects, account, users,
  assessments and the statement bank. The prerequisite that was unscoped when
  this item was written — PonderDB had no tenancy column — was met by adding
  `users`, `sessions`, `projects` and `project_members`, and `project_id` on
  `evaluations`, with every pre-existing assessment adopted into a Legacy
  project. Passwords are `hashlib.scrypt`; sessions are opaque server-side
  tokens. See P-10 for the one piece deliberately left undone.
- **[P-10] Encrypt stored API keys properly** — P2 · S · new
  *Not implemented. Do not implement without the owner's go-ahead.*
  A user's saved Anthropic key is currently obfuscated with a keystream XOR
  under a per-installation secret (`data/secret.key`, mode 0600), in
  `backend/store/accounts.py::encrypt_key` / `decrypt_key`. That is
  **obfuscation against disclosure of the database file, not authenticated
  encryption**: it is unauthenticated, so a tampered ciphertext decrypts to
  garbage rather than being detected, and it offers nothing against anyone who
  can read the filesystem the app runs on. The docstring says so, which is the
  only reason it is acceptable in the meantime.
  *Why it is not already done:* real AEAD needs `cryptography` (Fernet or
  AES-GCM), and Ponder's production `.venv` is read-only — a hard-linked cache
  — so no new dependency can be installed into it. The honest scheme whose
  limits are written down beat a stronger-looking one that could not run.
  *Change:* add `cryptography`, replace the XOR keystream with AES-GCM or
  Fernet over the same `server_secret()`, keep the stored-format version tag so
  existing rows can be read once and re-encrypted on next sign-in, and delete
  the obfuscation disclaimer from the console and the account screen.
  *Acceptance:* a ciphertext whose bytes are altered fails to decrypt with an
  error rather than returning text; a key stored under the old scheme is
  migrated on first use; the suite passes with pytz and `cryptography` absent
  from the import path.
- **[P-02] Live phase tracker from real backend events** — P2 · S · existing-rewrite
  The ○/spinner/✓ icons are driven by **regex matching on SSE log strings**. Emit
  structured step-complete events from the backend and consume those.
- **[P-03] Manual KE entry with mandatory AOP-Wiki reconciliation** — P2 · L · existing-rewrite
  *Change:* `KerEntry.tsx` accepts only a numeric AOP-Wiki KER id. Add an advanced
  mode that takes upstream/downstream KEs by name for KERs not in AOP-Wiki — but
  **every manually entered KE is reconciled against AOP-Wiki before it can be
  used**, and a KER may mix one AOP-Wiki KE with one custom KE.
  Four parts:
  1. **A searchable KE index.** `AopWikiSnapshot` can only find a KE by id
     (`find_ke()` → `_ke_guid_map`); there is no title or ontology index, so a
     "does this KE already exist?" question cannot currently be asked. Build a KE
     index over the snapshot — `title`, `short_name`, `biological_organization_level`,
     `organ_term`, `cell_term` (all already parsed by `_parse_ke` into
     `KeyEventStructure`) — exposed as `GET /ke/search?q=`, with
     `aopwiki_native.fetch_event_json()` as the live fallback.
  2. **Always reconcile, never auto-replace.** On every manual KE entry the
     backend returns ranked candidate matches (lexical over title/short-name plus
     ontology-term agreement, with the R-15 embedding singleton as a tie-breaker),
     and the UI presents the best candidates with their AOP-Wiki id, title, level
     and ontology terms. Accepting swaps the user's KE for the AOP-Wiki
     `KeyEventStructure` and stamps `origin='aopwiki'`; declining keeps the custom
     KE with `origin='custom'` **and records that a match was offered and refused**.
     Replacement is never silent and never automatic — the suggestion is a
     suggestion.
  3. **Mixed KERs are first-class.** `KERStructure.upstream_ke_id` /
     `downstream_ke_id` must accept a custom KE id on either or both ends, with
     per-KE `origin` carried through the record, the panel, the reports and the
     exports, so a reader can always see which end of the relationship is
     AOP-Wiki-canonical and which is user-authored.
  4. **Declare the consequences** rather than discovering them downstream. A
     custom KE has no AOP-Wiki id, so: the KER XML cannot round-trip (add the case
     to `docs/XSD_MAPPING.md`, H-12); `aops_referencing` cannot resolve and must
     render "not applicable — user-defined key event" rather than empty; the
     statement bank's cross-KER mechanism reuse must flag bank statements whose
     source KER had a custom endpoint; and **custom-KE KERs are ineligible for the
     benchmark** (S-02/S-03) because no reference rating can exist for them.
  *Why:* without the reconciliation step the feature quietly fragments the KE
  id-space — a user re-types "Increased, DNA damage" as free text, Ponder assesses
  it as a new entity, and that KER can no longer be exported, compared against
  AOP-Wiki, or matched by the statement bank to the identical KE assessed last
  week. Checking first makes the AOP-Wiki id the default and the custom KE the
  deliberate exception, which is also what keeps the escape hatch honest: the
  legitimate use is a KE that genuinely is not in AOP-Wiki yet, not a duplicate of
  one that is.
  *Accept:* searching a KE title that exists in AOP-Wiki returns that KE as the
  top candidate with its id and ontology terms (tested over ≥10 known KE titles
  including near-miss spellings); accepting a suggestion yields a record whose KE
  carries `origin='aopwiki'` and the AOP-Wiki id, declining yields
  `origin='custom'` plus a recorded `match_offered` entry; a KER with one AOP-Wiki
  and one custom KE runs end to end and its report names which end is
  user-authored; no code path replaces a user's KE without an explicit accept
  action; the benchmark eligibility filter excludes any KER with a custom endpoint.
  *Deps:* H-12 (export manifest), A-06 (KE vs KER rubric separation) ·
  *Blocks:* P-09 (the from-scratch AOP builder reuses this reconciliation step)
- **[P-04] Confirmation gates between phases** — P2 · S · existing-keep
  Optional review-and-confirm before retrieval starts, so the generated query can
  be inspected. Pairs with P-02.
- **[P-06] AOP-level KER WoE heatmap** — P2 · S · existing-keep
  Expansion plan §11. Keep the Handbook-faithful axes; ships as the
  **visualisation of A-02's Annex 1 tables**, after them.
- **[P-07] Biological-level stratification + evidence-type view** — P3 · M · existing-keep
  Expansion plan §8. The level is an AOP-Wiki field and the lane view is useful;
  the evidence-type recommendation table has no Handbook basis and must stay
  marked as a Ponder addition.
- **[P-08] Upload full-text PDFs as a grounded evidence source** — P3 · M · existing-keep
  Expansion plan §13. Only sensible after R-18 (whole-paper extraction) and with
  the same span invariant; it is also the one honest answer to the non-OA residue
  R-24 will surface.
- **[P-09] Build an AOP from scratch** — P3 · L · existing-keep
  Expansion plan §12.
- **[P-10] Whole-AOP holistic LLM comparison** — P3 · M · existing-keep
  Expansion plan §14. Must obey the S-02 quarantine.

---

## Prompt and evidence-flow audit (2026-10-22)

Every prompt in the repository was read against the Handbook text it claims to
implement (`PROMPT_AUDIT.md`, `PONDER_PROMPT_DEFECT_AUDIT.md`). Twelve findings;
all twelve are implemented. Nothing below was observed at runtime — the items
marked ⧗ need a real run to confirm.

| # | Finding | Disposition |
|---|---|---|
| A1 | Applicability used the Key-Event rubric under a §3D label, and forbade the concordance evidence the true High cell requires | ✅ KER-level descriptors (p.27-28), §3D conservation questions quoted, per-group study records passed in (D-07) ⧗ |
| A2 | The gather exited on supporting statements alone, so counter-evidence was incidental | ✅ Per-axis disconfirming obligation + budget + directive + telemetry (D-08) ⧗ |
| A3 | Study design was instructed to matter but absent from the rendered evidence | ✅ `study_type` on every statement in both renderers (D-09) |
| A4 | Annex 1 footnote b unimplementable with the axes running concurrently | ✅ Quantitative understanding rated first and passed to empirical support (D-10) |
| A5 | `build_topic_queries` / `topic_date_window` tested, exported, documented live, never called | ✅ Wired for the axes that need their own corpus; hints deleted elsewhere; docs page corrected (D-12) |
| A6 | `screen_articles_for_relevance` called only by a test documenting it as the PRISMA screening step | ✅ Wired as that step, main pool only, exclusions in the funnel (D-12) |
| A7 | Annex 2 descriptors paraphrased while labelled verbatim | ✅ The four characteristics of each level restored verbatim (p.48) |
| A8 | Concordance counted without a shared experimental arm | ✅ `up_arm` / `dn_arm` / `n_subjects`; undetermined counted separately; study table shows the unit (D-11) ⧗ |
| A9 | Duplicated instruction cue in the empirical prompt | ✅ Removed |
| A10 | Prompt forced `overall_rating="Low"` on no evidence while the engine recorded none | ✅ Prompt asks for an empty rating; absence is recorded as not characterised |
| A11 | The one corpus was built by a query that discards what three axes need | ✅ Folded into A5 — applicability corpus pass with conservation vocabulary |
| A12 | The docs page contradicted itself on determinism, and described retrieval it does not perform | ✅ Both sentences corrected; see R-30 for the recurring check |

New work the audit opened:

- **[R-30] Documentation claim audit, as a recurring check** — P1 · S · partly done 2026-10-23
  *Change:* the docs page is the only place that states how the engine works, and
  three of the twelve findings were claims it makes that the engine does not
  perform (per-topic queries, MeSH expansion before it, `temperature=0` on the
  Claude path). Add a test that walks the documentation page for the function
  names it names in the present tense and asserts each has a production caller
  outside `tests/`, plus a release-checklist item to re-read the page against the
  call graph whenever a stage is added or removed.
  *Accept:* the test fails when a documented helper's only callers are tests; a
  claim about a provider-specific request shape is provider-qualified in the text.

- **[R-31] Persist the screening selection in the manifest** — P2 · S · new
  *Change:* `screen_articles_for_relevance` now runs for real, but its selection
  is reconstructible only from the counts, and its failure mode (scraping integers
  out of free text, then falling back to the top N) is silent. Persist the
  selected PMCIDs and the parse status (`parsed` / `scraped` / `fallback`) into
  the retrieval manifest, and surface a scraped or fallback parse as a
  degradation.
  *Accept:* a run's manifest names every screened-in paper; a malformed screening
  response is reported, not absorbed.

- **[S-08] Before/after on one real KER for the four substantive changes** — P0 · M · new
  *Change:* A1, A2, A8 and D-12's retrieval change all alter what an assessment
  rests on. Re-run KER 31 (the reference case) before and after, and record what
  moved: applicability calls per group, counter statements admitted per axis, the
  in-domain concordance count, and how many sources each retrieval pass
  contributed to extraction.
  *Accept:* a short comparison recorded in `docs/` with the four numbers and any
  rating that changed. A rating that moves for a reason nobody wrote down is
  indistinguishable from instability.

---

## Deferred, reshaped, or declined

| Item | Disposition |
|---|---|
| **PubMed as a second evidence source** | ⛔ Declined → coverage audit (R-24). See D1. |
| **Splitting empirical support into rated subtopics** | ⛔ Declined → named sub-sections + Table 3 (H-03, H-04). See D2. |
| **Rated AOP-level WoE roll-up** | ⛔ Declined → unrated narrative + Annex 1 tables (A-03). See D8/D3. |
| **Per-KE essentiality ratings** | ⛔ Declined → one AOP-wide call (A-01). See D4. |
| **VVUQ framing for causal KERs** | ⛔ Closed as answered. See D5. Only the pinned input manifest transfers (R-05). |
| **Rating calibration** | ⛔ Replaced by reliability + discrimination (S-06). See D6. |
| **`screen_articles_for_relevance()`** | ✅ Reversed — **wired** as the first-class PRISMA screening step (D-12/D21), over the main pool only, with its exclusions recorded in `prisma_excluded['abstract_screening_excluded']` and a new `abstract_screened` funnel count. The integer-scraping fallback remains and is the next thing to harden; the selection is not yet persisted in the manifest (R-31). |
| **Per-paper credibility / evidence-quality appraisal** | 💭 Stays deferred — correctly removed (no Developers' Handbook basis; risk-of-bias heuristics transplanted onto mechanistic studies). **Terms of return, fixed now:** (1) anchored in OECD/WHO IPCS mode-of-action and human-relevance frameworks and IATA WoE practice, not systematic-review RoB instruments; (2) every appraisal item grounded in a verbatim span like every other claim; (3) it may move **only** the orthogonal evidence axis and the uncertainties text — it must **never** change a Handbook descriptor rating, which is a judgement about the biology, not about study quality. A credibility score that can silently lower a descriptor rating creates a second, undocumented rating pathway. Consequence to declare meanwhile: "no formal study-quality appraisal was performed" is a §3F deviation (H-13). |
| **NLP enrichment layer (en-tox adaptation)** | 💭 Split. Directional causal corroboration → withdrawn (V-05 deleted). KE-endpoint linking and the KE-concept presence pre-filter stay deferred behind R-23, where a pre-filter can carry its own spec hash instead of becoming another unrecorded input. The Neo4j graph / network-assembly layer remains out of scope (it is the AOP *development* use case). |
| **Multi-agent orchestration, entailment gating, cross-encoder reranking** (`docs/LLM_PIPELINE_ROADMAP.md` A1-A6, C1-C6) | 💭 Keep, behind gate G4. Each adds a model-mediated stage to a pipeline whose variance is not yet measured; the entailment gate (A1) is the strongest candidate to land first because it strengthens the one invariant the tool rests on. |

---

---

## Interface work (folded in from the frontend roadmap)

The separate frontend roadmap (F0-F7, 32 items) is retired: F0-F6 shipped, and
`frontend/src/features.ts` is now the live build-status registry, rendered in the
Platform panel. What it tracked that is not yet built is listed here, next to the
backend work it depends on.


- **[P-02] Progress ladder driven by real backend events** — P2 · M · existing-rewrite
  *Change:* job progress is inferred from log lines. Emit structured stage events
  from the job and drive the ladder from those.
  *Accept:* the ladder advances on events, not on string matching, and a stage that
  fails is distinguishable from one that is slow.


- **[R-10] Re-run modes** — P1 · M · new
  *Change:* re-running always re-searches. Offer a re-run on the same corpus
  (fixed evidence, new reasoning) against a fresh search.
  *Deps:* R-03 (corpus pinning).

- **[V-07] Contradiction block** — P1 · M · new
  *Change:* evidence inconsistent with the asserted direction is not surfaced as
  such.

- **[P-01] Accounts and per-user projects** — P3 · L · new
  *Change:* PonderDB has no tenancy column and there is no authentication. Out of
  scope until Ponder leaves the single-user dev instance; the admin console is
  excluded by decision.

## Where the old roadmap went

| Previous entry | Now |
|---|---|
| Phase 0 regression audit | R-04 (scripted, archived baseline) with corrected scoring criteria |
| Phase 0 "overall_ker_woe is BP-anchored" | Rewritten — would certify a regression (V-09, R-04) |
| Phase 1 correct AOP-Wiki ids (partial) | R-03 — a test-fixture problem, not a report problem |
| Phase 1 latest AOP/OECD references | H-07 (fixture-backed fidelity test) + S-07 |
| Phase 2 statement-yield leak ✅ | Superseded by R-18; do not tune the gather loop further |
| Phase 2 query latency (partial) | Stale — fetching is already concurrent; the lever is extraction (R-19) |
| Phase 2 raise analysis volume ✅ | Re-filed: caps change the estimand and make runs incomparable (R-08, R-22) |
| Phase 3 supporting/counter counts, evidence rationale | H-16, promoted — prerequisites for A-02 |
| Phase 4 uncertainties topic "not registered" | ✅ Already done; label fix only (H-02) |
| Phase 4 empirical subtopic split | ⛔ Declined (D2) → H-03, H-04 |
| Phase 5 in-place relax-and-rerun (partial) | R-10 — the user-facing surface of replay/refresh |
| Phase 5 live phase icons (partial) | P-02 |
| Phase 5 manual KE entry, confirmation gates | P-03 (now with mandatory AOP-Wiki reconciliation), P-04 |
| Phase 6 database build-out | Pulled forward — R-05 and R-07 *are* its first instalment, and must precede `aop_evaluations` |
| Phase 6 AOP-level evaluation + deferred essentiality | Track A, corrected by A-01 |
| Phase 7 benchmark vs AOP-Wiki (one line) | S-01, S-02, S-03 |
| Phase 7 underreported KERs | S-05 (negative controls added) |
| Phase 8 credibility addendum | Deferred with three binding constraints (above) |
| Phase 8 NLP enrichment | Deferred behind R-23; the direction classifier (V-05) is withdrawn |
| Phase 8 PRISMA agent | Folded into R-22 + the screening-path deletion in R-14 |
| Phase 8 hallucinated-reference check | Keep — subsumed by the span invariant plus H-12's round-trip; re-scope as a reference-existence guard on export |
| Phase 8 VVUQ | ⛔ Closed (D5) |
| Statement bank ✅ ("already done") | Re-list as "built, pending R-17 rework" — as built it is a reproducibility defect |
| `docs/PHASES.md` reproducibility stance | Rewrite after R-20 with a measured number, N, model ids and date |

---

## Open questions for the owner

Five questions stood here; four are now answered and recorded as decisions D9-D13
above and in `docs/DECISIONS.md`.

1. **PubMed (D1).** Answered: coverage audit only, counts-only, implemented as
   `retrieval/pubmed_coverage.py` — PubMed never becomes an evidence source.
2. **MeSH expansion (R-12).** Answered: deleted, with its claim (D12).
3. **Full-paper extraction cost (R-19).** Answered: the 400,000-character per-paper
   ceiling stays. A typical full text is 30-90k characters, so the cap binds only
   on pathological documents, and truncation is already declared in the prompt.
4. **Benchmark n (S-03).** Deferred by decision (D13): it stays a roadmap item,
   unscheduled, with the stratification and human-ceiling cautions attached.
5. **`evidence_confidence` (V-03).** Answered: neither clustering nor a bare
   rename — a reasoned appraisal from its own call, reported beside the count
   (D11).

Still open, and worth a decision when the engine work settles:

1. **Where the appraisal and the rating disagree.** Both are now shown. If they
   diverge systematically across a set of KERs, that is a finding about one of the
   two prompts, and the first such pattern should be read rather than smoothed
   over in the interface.
