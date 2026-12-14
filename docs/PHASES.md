# Build Phases

| Phase | Description | Status |
|---|---|---|
| 1 | Pydantic models, qualitative rating model, XSD round-trip harness | ✅ |
| 2 | KER ingestion, AopWikiSnapshot, DuckDB causality store | ✅ |
| 3 | Europe PMC client, JATS chunker with provenance | ✅ |
| 4 | Hybrid BM25+embedding passage retrieval, no-span enforcement | ✅ |
| 5 | Assessment: evidence gathering for the 3 OECD tailored-BH considerations | ✅ |
| 6 | Qualitative verdict engine: LLM-reasoned ratings + re-assess flow | ✅ |
| 7 | XML builder (XSD-valid export), Markdown report renderer | ✅ |
| 8 | FastAPI: background job, SSE progress, all REST endpoints | ✅ |
| 9 | Validation UI: accept/reject → stale → re-assess; sticky overrides | ✅ |
| 10 | Frontend graph: React Flow, edge color/thickness by rating, stale dash | ✅ |
| 11 | Evaluation harness: quote faithfulness, verdict-variance contract | ✅ |

## Handbook-alignment redesign (topic modules)

Built per `KER_handbook_alignment_design.md` §8; tracked in
`docs/IMPLEMENTATION_PLAN.md`.

| Step | Description | Status |
|---|---|---|
| H1 | Topic registry + `topics_selected` + setup checkboxes + `GET /topics` | ✅ |
| H2 | Per-topic verdict engine; verbatim prompt library (§5); `TopicResult`; BP-anchored §5.10 roll-up; essentiality removed from KER scope; XSD quantitative-understanding populated | ✅ |
| H3 | Applicability (§5.4) + DOA (§5.5) + KER description (§5.6) + modulating factors (§5.7) + deterministic evidence strategy (§5.8); reference-column tables + Europe PMC links; XSD applicability + known-modulating-factors | ✅ |
| H4 | AOP-Wiki native content-negotiated JSON client; fail-loud stubs; `aops_referencing` structural topic with SPARQL fallback (§6) | ✅ |
| H5 | `StudyEvidenceRecord` + table/figure-aware JATS chunking; empirical by-species concordance (§5.2); BP relaxed window (§3G-i); per-topic queries (§2) | ✅ |
| H6 | KER-page-order report (HTML + Markdown) + frontend; Europe PMC 503/timeout → user-facing job state | ✅ |

### Topic modules replace the hard-coded three considerations
The pipeline is a registry of self-contained KER-page topics (`backend/assessment/topics.py`).
Each topic keeps the grounded-statement + validate + re-assess loop; the only behavioural
change inside a rated topic is that the verdict step **reasons** to a rating instead of
mapping a source count. The three rated axes are biological plausibility, empirical support,
and quantitative understanding. Essentiality is out of KER scope (Handbook §4B — AOP level).

### Verbatim Handbook descriptors
`backend/assessment/prompts.py` reproduces the Handbook guiding questions and the L/M/H
descriptors **verbatim** (Annex 1, Annex 2, §3D). Prompts never paraphrase them; this is the
rubric. Legacy `tbh_*` statement/override keys are normalised to the new axis keys so stored
evaluations still load and re-assess.

### Empirical support is real concordance
`StudyEvidenceRecord` (one record per species, with the upstream and downstream
dose/time/incidence side by side, each numeric field grounded by its own verified span)
lets the LLM reason species-by-species about dose/temporal/incidence concordance and judge
whether a discordance is a genuine contradiction or explicable by design/assay sensitivity
(§3G-iii). The JATS chunker emits `<table-wrap>` cells and figure captions as spannable
units so BMD/dose/incidence values can be grounded.

### AOP-Wiki native JSON, fail-loud stubs
The dead `aopwiki.org/api/v1/...` path is replaced by the native content-negotiated JSON
feeds (`/relationships/{id}.json`, `/events/{id}.json`, `/aops/{id}.json`). A stub KER/KE
(no snapshot + native JSON unreachable) now fails loudly at the job/CLI level rather than
driving a phantom assessment. `aops_referencing` resolves referencing AOPs from the native
feeds with a VHP4Safety SPARQL fallback that notes snapshot lag.

## Key design decisions

### AOP-Wiki as structure-only source
AOP-Wiki XSD is parsed for KER and KE structure only (upstream/downstream IDs, titles,
descriptions, biological context). Its causality ratings are never read, used, or validated
against. Each evaluation pins the AOP-Wiki snapshot version at fetch time.

### No-quote-without-span invariant
`GroundedStatement.span` is non-optional. `PassageStore.retrieve()` verifies verbatim
occurrence before creating a span. The `add_grounded_statement` tool rejects quotes not
found verbatim in the stored paragraph. This is enforced in code; violations are test failures.

### Qualitative, references-faithful ratings — no numbers
There is no numeric score anywhere. Each of the three OECD tailored-BH considerations
(biological plausibility, essentiality, empirical support) receives an ordinal rating
(High / Moderate / Low / Not Specified, the XSD `confidence-level-type` values). The original
Bradford Hill nine-viewpoint phase has been removed: per Hill 1965 and Phillips & Goodman 2004
the viewpoints are interpretive aids, and the tailored BH already operationalises them
(Becker 2015) — keeping both invited double-counting.

### Two-stage verdict engine (`verdict_engine.derive_ratings`)
- **Deterministic (pure Python):** which statements are admissible (PENDING + ACCEPTED;
  REJECTED excluded); the only Not-Specified gate (a consideration with *no admissible
  supporting evidence* is Not Specified); the `ordinal_cross_check` advisory anchor (by
  independent-source count only: 0→Not Specified, 1→Low, 2→Moderate, ≥3→High); and the
  `priority_rollup` rule for the overall WoE. **Counter-evidence is no longer a gate** — its
  absence never forces Not Specified; it is searched and surfaced in `uncertainties` as a
  quality practice (Phillips & Goodman 2004), not a precondition for a rating (OECD AOP
  Developers' Handbook; Becker 2015 descriptors do not make disconfirming evidence a
  precondition).
- **LLM-reasoned:** the H/M/L rating per consideration, the
  `evidence_confidence` (against an explicit High/Moderate/Low/Insufficient rubric describing
  data quality/quantity, orthogonal to the rating), the narrative + uncertainties, and the
  overall WoE. The same single-pass operation runs at creation and on every re-assess — one
  verdict engine, one code path.

### Overall WoE — Becker rank ordering, not min()
Overall WoE follows Becker's rank ordering (biological plausibility > essentiality > empirical
support). Biological plausibility is foundational: if Not Specified, the overall is Not Specified.
Becker provides no weighting formula (defers MCDA to future work), so the overall is reasoned,
never computed by `min()` or any mechanical combination rule.

### Accept/reject → stale → re-assess; sticky human overrides
Accepting or rejecting a statement changes the admissible evidence set and marks the verdict
`ratings_stale`. Ratings are NOT recomputed instantly (each re-derivation is an LLM call);
the user presses **Re-assess** to re-derive them. A human may override any rating
(`RatingOverride`); overrides are sticky and survive re-assessment until explicitly released.

### Reproducibility stance
**Ponder does not run at temperature 0, and cannot.** The parameter is deprecated on the models
it uses and they reject every value but 1.0 with an HTTP 400, so the `temperature=0` the pipeline
passed at nine call sites was accepted and silently dropped; the request type no longer defines
the field at all. Production endpoints would not be strictly deterministic even at temperature 0
(dynamic batching, MoE routing, non-associative FP), but that is no longer the operative reason.

Determinism therefore has to be bought elsewhere — in the output contract, in deterministic
ordering, and in a fixed span vocabulary — not from a decoding parameter.

Measured over 20 runs (4 key event relationships x 5 replicates, identical pinned query per KER):
the set of papers read was identical in every replicate (Jaccard 1.00); 73% of statements recurred
from the same passage cut at slightly different boundaries and 30% with a byte-identical quote;
statement counts held to about ±10%; and 9 of 16 rating calls were unanimous across five
replicates. Run-to-run variation over a fixed evidence set is expected, and is *measured* by
`test_verdict_variance` rather than assumed away.

### Uncertainties are explicit, never hidden
Each `ConsiderationResult` carries a mandatory `uncertainties` field. Counter-evidence is
always surfaced there (Phillips & Goodman 2004). When no admissible counter-evidence is found,
a neutral note records that absence of contradiction does not by itself raise the rating. The
report renderer shows it in a distinct block.

### KER-mechanism search query (modularity)
`build_search_query` reasons in two steps: (A) extract the direct mechanistic link between the
two KEs — mediators, receptors, signalling, pathway terms — explicitly discarding AOP-specific
scoping (organ/tissue/cell type/species/life stage) unless intrinsic to the mechanism, because
a KER is a reusable module that recurs across AOPs; (B) build the Europe PMC boolean query from
that mechanism. The AOP-Wiki Evidence Collection Strategy is used as context only, never mirrored
verbatim.

### Publication-type filtering and paper classification
Two separate mechanisms, deliberately kept apart. **PUB_TYPE filtering** (retrieval-time) selects
which papers enter the corpus; research articles are the default. Because a review is *also* tagged
`PUB_TYPE:"Journal Article"`, an inclusion-only filter cannot exclude reviews, so the query appends
`NOT (PUB_TYPE:"Review" OR "review-article" OR "Systematic Review" OR "Meta-Analysis")` unless a
review type was explicitly selected (`epmc.py`). **Study-type classification** (assessment-time) is
an LLM judgment of each *retrieved* paper's design from its full text (Systematic/Narrative review ·
Experimental in vivo/in vitro/ex vivo · In silico · Observational · Case report), stored on
`GroundedStatement.study_type` and shown as a badge. It replaces the earlier opaque numeric
`study_design_tier` (kept only as legacy metadata). The short-lived "restrict to experimental papers
only" checkbox was removed — paper nature is conveyed by the study-type narrative instead; the
backend `filter_experimental_only` flag survives as a vestigial no-op. All active filters are echoed
back to the user in a "Filters applied" block (Review tab + HTML/Markdown reports + session log).

### Statement bank — reusable evidence source
The `statement_bank` table (PonderDB) is a cross-evaluation knowledge base of every
originally-grounded statement, tagged validated (`accepted`) / unvalidated (`pending`). It is
also an evidence **source**: `assessment/statement_bank.py` ranks banked statements by
sentence-embedding similarity of the KER mechanism (rationale + KE titles + claim) and re-injects
the best matches — validated preferred, unvalidated flagged — as `origin='bank'` seeds alongside
the fresh Europe PMC retrieval (caps: `BANK_REUSE_ENABLED`, `MAX_BANK_REUSE`). Two decisions were
confirmed with the product owner: (1) *validated preferred, non-validated surfaced but flagged*;
(2) *reuse across mechanistically-similar KERs, even without shared KEs* — a KER is a reusable
mechanistic module. `rejected` statements are never reused. The no-quote-without-span invariant is
preserved: a reused statement keeps its original verified verbatim span (the quote was verbatim in
its source paragraph when first grounded); it enters as `pending` so the human re-validates it for
the new KER's context, and an exact-span dedup stops the gather loop re-adding a seed.

### PRISMA counts — single source of truth
`EvaluationRecord.prisma_counts` / `prisma_excluded` / `prisma_exclusion_reasons` are recorded
once as each filter is applied (identified → after OA+date filter → screened → full texts
retrieved → sources with ≥1 grounded statement → total statements) and rendered identically in
the Review panel, the HTML report, and the text report.

### Human input is auditable
The Expert Actions section of both report renderers lists every active override (with optional
APA reference) and every rejected statement, so all human input flows into the exported document.

### Standalone documentation page
`GET /docs-page` serves a self-contained HTML documentation page (linked from the header and the
About panel) covering the full pipeline, query construction, the rating and evidence-confidence
rubrics, the PRISMA flow, the human-in-the-loop model, and the reproducibility stance — with an
explicit disclaimer that this is a helper/triage tool, not a guideline-compliant OECD evaluation.
