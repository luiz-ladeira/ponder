# Changelog

> Entries in this file are dated records and are never rewritten. Those that name Google
> Gemini were written when Ponder ran on Google Gemini only; see the revised plan for the
> current provider set.

## Unreleased

### Changed
- **Removed the `PONDER_SPLIT_DB` escape hatch.** The three-file database is the only layout. A legacy single
  file is still split on the first start, but it must already have every migration applied (start the previous
  release once on it); the old `PONDER_SPLIT_DB=0` migrate-first step is gone.
- **Reviews no longer leak into research-only searches.** Europe PMC tags some reviews only as
  `research-article` (measured at 2 to 3% of a research-only candidate list) and has an
  `Evidence Synthesis` type the exclusion list did not know. A research-only search now also
  excludes `Evidence Synthesis` and titles containing "review", "overview" or "meta-analysis", in the
  query itself, so the result count still fills to the cap. The key event essentiality search
  (AOP assessment) takes the same publication-type option: two checkboxes beside "Recompute AOP",
  research articles by default; the subject extractor searches research articles only. A title with
  "review" in it is dropped even when it is a research article; that exclusion is not counted in the
  PRISMA flow.
- **The three-file database layout is the default** (database separation, step 6). `PONDER_SPLIT_DB=0` is the
  one-release escape hatch to the single file; a legacy file is migrated once with `0`, then split on the next start.
  The data dictionary is generated per file, the privacy notice now matches the code (keys encrypted at rest,
  tombstone retention, ORCID sign-in not live), restore aside files and pre-split copies are mode-restricted, and
  README gained a backup, restore and erasure-replay section.
- **Withdrew statements that the system does not support** (revised plan, Phase 4). Exports
  are presented as submission proposals and the word "replica" is gone from the interface
  and from export prose (NA-22). The report topic order is described as Ponder's own
  Handbook-ordered sequence, no longer as a reproduction of an AOP-Wiki page layout
  (NA-26). `is_canonical` is documented as the Ponder-preferred version of an assessment,
  a local preference and not an authoritative one. Non-adjacency is described as a fact
  about where a relationship sits in a pathway, and a non-adjacent relationship is no
  longer described as unrated or as weaker by construction (NH-01). Comments, docstrings
  and current-facing documents name the LLM provider that actually runs, and the dated
  records carry a header saying they were written in the Gemini period (NA-29). The
  version log no longer claims a 1.0.0 release that was never tagged.

### Added
- Draft Terms of Service, privacy notice and sub-processor register under `docs/legal/`
  (NT-01, NT-03, NT-04). Drafts, not in force, pending counsel review.

## Statement bank — reusable, validation-tagged evidence source

A cross-evaluation **statement bank** (`statement_bank` table in PonderDB) that also feeds new
assessments as a source alongside Europe PMC.

### Bank storage & tagging
- Every originally-grounded statement (`origin='epmc'`) is denormalised into `statement_bank`
  with its KER context + mechanism rationale, tagged **validated** (`accepted`) / **unvalidated**
  (`pending`). Human accept/reject (from either the evaluation panel or the bank panel) syncs the
  bank status; `rejected` statements are never reused. Reused copies (`origin='bank'`) are not
  re-banked (no duplication).

### Bank as an evidence source (confirmed design)
- **Validated preferred, non-validated flagged.** On a new assessment, mechanism-similar prior
  statements are re-injected as evidence — validated first, then unvalidated (clearly flagged),
  up to `MAX_BANK_REUSE` (default 12; `0` or `BANK_REUSE_ENABLED=false` disables).
- **Reuse across similar mechanisms, even without shared KEs.** Matching is by sentence-embedding
  similarity of the KER mechanism (rationale + KE titles + claim); a threshold (0.45) filters
  weak matches. Reused statements keep their original verified span, enter as `pending`
  (re-validated by the human for the new context), and are tagged with provenance
  (`reused_from_ker_id`, `bank_validation_status`, `mechanism_similarity`).
- The gather loop is told which statements were reused so it supplements rather than re-derives
  them; an exact-span dedup prevents re-adding a seed.

### Model / API / UI
- `GroundedStatement` gains `origin`, `reused_from_evaluation_id`, `reused_from_ker_id`,
  `bank_validation_status`, `mechanism_similarity` (all optional; legacy rows load unchanged).
- New endpoints: `GET /statements`, `GET /statements/stats`, `POST /statements/{id}/validate`.
- New **🧬 Statements** panel (browse/filter/validate the bank, open the source evaluation);
  reused statements carry a `♻ bank` provenance badge in the evaluation view.
- `PRISMA` counts gain `bank_reused` / `bank_reused_validated`.

## Post-v0.2.0 refinements — paper classification, PUB_TYPE filtering, transparency

Follows the v0.2.0 Ponder/PonderDB rebrand.

### Paper classification (replaces opaque numeric tiers)
- **`GroundedStatement.study_type`** — Gemini classifies each source paper from the full text it
  reads (Systematic review / Narrative review / Experimental in vivo·in vitro·ex vivo / In silico /
  Observational / Case report), judged from Methods/design rather than the title. It is a **required**
  tool argument in the evidence-gathering loop.
- `StatementCard` shows the study-type badge where the numeric tier badge used to be;
  `study_design_tier` is retained only as legacy metadata (not shown, not used in any gate).

### Real PUB_TYPE review-exclusion
- A systematic/narrative review is *also* indexed as `PUB_TYPE:"Journal Article"`, so the old
  inclusion-only filter still returned reviews when "research articles" was selected. The query now
  appends `NOT (PUB_TYPE:"Review" OR "review-article" OR "Systematic Review" OR "Meta-Analysis")`
  whenever no review type was requested (`epmc.py:_REVIEW_PUB_TYPES`).

### Filter transparency
- A "Filters applied to this search" block (source, date window, publication type, search terms) is
  rendered in the Review tab, the HTML and Markdown reports, and the session-log export. Fixed the
  buggy session-log SETTINGS lines and the no-limit PRISMA label.

### Removals & fixes
- **Removed** the "restrict to experimental papers only" checkbox (it did not work reliably and
  cluttered the UI); paper nature is now conveyed by the study-type narrative. The backend
  `filter_experimental_only` flag remains as a vestigial no-op (default off).
- HTML-unescape KE/KER titles and descriptions from the snapshot XML for display (`&amp;` → `&`).
- Fixed a null-reference crash in the Review panel when `grounding_acceptance_rate` was null.

> Reverted and **not** in effect: Gemini 429 quota-aware retry, default review-exclusion opt-out,
> and making `study_type` optional — the tree reverts these, so review-exclusion is on by default
> and `study_type` stays required.

## v3 — Rating-model, retrieval, query, PRISMA, and docs overhaul

A coordinated set of changes across backend, frontend, and docs.

### Rating model
- **Counter-evidence is no longer a rating gate.** Per the OECD AOP Developers'
  Handbook and Becker et al. 2015, the absence of admissible counter-evidence no
  longer forces a consideration to `Not Specified`. Counter-evidence is still
  actively searched and surfaced in the `uncertainties` field (Phillips & Goodman
  2004), but a rating is never withheld solely because none was found. After this
  change, `Not Specified` for a consideration means exactly one thing: no admissible
  supporting evidence.
- The ordinal cross-check anchor is now based on independent-source count only
  (0 → Not Specified, 1 → Low, 2 → Moderate, ≥3 → High); counter presence no longer
  changes it.
- **`evidence_confidence` now has an explicit rubric** (High / Moderate / Low /
  Insufficient) describing data quality/quantity, orthogonal to the rating. The
  rubric is fed into the verdict prompt and used as a deterministic fallback derived
  from the independent-source count (no more blind default to Moderate).

### Retrieval & query
- **Search query now targets the KER mechanism, not the AOP context.** A two-step
  prompt first extracts the direct mechanistic link (mediators, receptors, pathways),
  explicitly discarding AOP-specific scoping (organ/tissue/cell type/species/life
  stage) unless intrinsic to the mechanism — because a KER is a reusable module. The
  Evidence Collection Strategy is used as context only, never mirrored verbatim.
- **Whitespace-normalized quote matching** recovers statements whose quotes differ
  from the source only by collapsed inline markup / newlines, while preserving the
  no-quote-without-span invariant (offsets always map back to a real substring).
- Review articles are retrievable again (tagged `study_design_tier = 1`) so canonical
  knowledge can ground biological plausibility.
- Raised throughput caps (`_MAX_STMTS_PER_KEY` 8→15, `max_full_text` 20→35,
  `max_articles` 50→80, `_MAX_ITER` 25→40) and lowered `_MIN_SCORE` 0.15→0.10.
- Grounding-rejection instrumentation surfaces quote-not-found vs paragraph-not-found
  counts in the PRISMA exclusion reasons.

### PRISMA counts
- A single source of truth: `EvaluationRecord.prisma_counts` / `prisma_excluded` /
  `prisma_exclusion_reasons` are recorded once as each filter is applied and rendered
  identically in the Review panel, the HTML report, and the text report.

### Reports, docs & labelling
- Reports gain an **Expert Actions** section listing active overrides (with optional
  APA reference) and rejected statements, making all human input auditable.
- Overrides accept an optional DOI/PMID reference, resolved to APA-7 when possible.
- Author attribution removed from report footers (kept only in the About panel).
- Product label is now **"OECD Bradford Hill helper"** (an assistant/triage tool, not
  a guideline-compliant evaluation); the underlying scientific term is unchanged.
- About panel trimmed to a concise overview with a link to a new standalone
  **`/docs-page`** HTML documentation page covering the full pipeline, query
  construction, rating/evidence-confidence rubrics, PRISMA flow, and reproducibility.

## v2 — Qualitative, references-faithful assessment model

This release removes all numeric scoring and the original Bradford Hill phase, and
replaces the deterministic scorer with an LLM "verdict engine" plus a stale → re-assess
flow with sticky human overrides. The model is now unambiguously qualitative
(High / Moderate / Low / Not Specified), faithful to Becker et al. 2015, Collier 2003,
Hill 1965, Phillips & Goodman 2004, and Svingen et al. 2021.

### User-visible behavior changes

1. **Accept/reject no longer updates the verdict instantly.** It marks the verdict
   *stale* and shows a banner; press **Re-assess** to re-derive ratings (an LLM call).
2. **No numbers anywhere.** Per-consideration scores, the overall score, and the
   score bands (0–0.4 / 0.4–0.7 / 0.7–1.0) are gone. Only ordinal ratings remain.
3. **The Original Bradford Hill tab and its 9-viewpoint narratives are removed.**
4. **Graph edge thickness now keys off the rating** (High thickest → Not Specified
   thinnest), not a numeric score. Stale verdicts render grey + dashed with a "⚠ stale"
   label.
5. **The Database panel shows the rating only** (e.g. `High`), plus a "⚠ stale" chip
   when applicable — no `(0.73)` score suffix.
6. **The HTML/PDF and text reports drop the Score column and the score-band block;**
   the table is Consideration / Rating / Evidence Confidence.
7. **The methodology note is rewritten:** ratings are LLM-reasoned qualitative judgments
   per Becker 2015 Table 1; the previously-described tier-weight ladder and "0.6×
   counter-evidence discount" (which never actually existed in the scorer) are removed.
8. **Assessment is faster:** the loop covers 3 tailored-BH considerations instead of 12,
   and `_MAX_ITER` drops 40 → 25.
9. **Ratings are stable-in-practice but not bit-reproducible.** Reasoning runs at
   temperature 0, but production LLM endpoints are not strictly deterministic; run-to-run
   variation over a fixed evidence set is expected and is *measured*, not assumed away.
10. **Human overrides.** Any rating can be overridden with a recorded rationale. Overrides
    are sticky: they survive re-assessment and are shown (who / when / why) until released.
11. **Overall WoE roll-up changed from `min()` to Becker rank ordering** (biological
    plausibility > essentiality > empirical support). A High plausibility is no longer
    pulled down to Low by a Low essentiality or empirical support. The rule is stated
    explicitly in every record's `rollup_rationale`.

### Two decisions made during implementation

- **`evidence-collection-strategy` XML source (C1).** Previously populated from the
  Original-BH prose (now removed). Repointed to the KER's own
  `ker_structure.evidence_collection_strategy` when present; the element is omitted
  otherwise (`minOccurs="0"`, stays XSD-valid).
- **Ordinal cross-check visibility (C7).** The deterministic ordinal anchor
  (independent-source count + counter presence) is advisory only. Disagreements with the
  LLM verdict are recorded in `rollup_rationale` (visible in the report's roll-up section
  and the Tailored BH tab), **not** surfaced as a separate end-user widget. The LLM
  verdict always stands; the cross-check is for auditability and as the deterministic
  regression anchor in tests.

### Architecture

- New `backend/assessment/verdict_engine.py`: `derive_ratings()` (single code path for
  initial assessment and re-assessment, temperature 0), `ordinal_cross_check()`,
  `priority_rollup()`.
- Deleted `backend/models/scoring.py` and `backend/assessment/woe_recompute.py`.
- New endpoints: `POST /evaluation/{id}/reassess` (SSE background), `POST .../override`,
  `DELETE .../override/{key}`. `POST .../validate` now marks stale and returns
  `{"ok": true, "stale": true}`.
- New model fields on `EvaluationRecord`: `rating_overrides: list[RatingOverride]`,
  `ratings_stale: bool`. Removed `original_bh`, `ConsiderationResult.score`,
  `TailoredBHAssessment.overall_score`.

### Deploy-independent commits

The model + verdict + xml + report + api changes are mutually dependent and must deploy
together (they share the `EvaluationRecord` schema). The frontend and docs commits are
backward-tolerant readers of the new API shape and can deploy after the backend.
