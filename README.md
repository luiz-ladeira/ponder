# Ponder — AOP Causality Assessment System

**Ponder** is an agentic system for evaluating causality in Adverse Outcome Pathway (AOP)
Key Event Relationships (KERs). A KER evaluation reproduces the structure of an AOP-Wiki KER
page (OECD AOP Developers' Handbook §3) one **topic module** at a time — each topic
independently selectable, each rated/written by LLM **reasoning** over validated
grounded statements (never counting), with the overall KER Weight of Evidence retained.
Evaluations are persisted locally in **PonderDB** (a DuckDB datastore).

The rated KER axes are **biological plausibility** (§3G-i), **empirical support**
(§3G-ii, by-species concordance), and **quantitative understanding** (§3I). Essentiality
is deliberately out of KER scope (Handbook §4B places it at the AOP level).

> **Status: pre-release research software.** Ponder is an **independent third-party tool**.
> It is not part of AOP-Wiki, the AOP Knowledge Base or the OECD, and nothing it produces
> has authoritative status. AI-generated drafts need expert review, and exports are
> proposals for human submission. The current plan of work is
> [`docs/audit/2026-12-09/PONDER_REVISED_PLAN_2026-12-09.md`](docs/audit/2026-12-09/PONDER_REVISED_PLAN_2026-12-09.md).
> See [`SECURITY.md`](SECURITY.md) before exposing an instance on a network.

## Quick start

Linux, macOS, or Windows through WSL2 (Ubuntu). Requires Python 3.12, Node 20+, and
[`uv`](https://docs.astral.sh/uv/) (recommended).

```bash
# 1. Backend environment (Python 3.12)
uv venv --python 3.12 .venv
uv pip install -e ".[dev]"

# 2. Configuration and secrets: never commit .env
cp .env.example .env
# Edit .env and pick an LLM provider and its key:
#   LLM_PROVIDER=gemini     + GEMINI_API_KEY
#   LLM_PROVIDER=anthropic  + ANTHROPIC_API_KEY
# Keys can also be set from the UI: Settings → API Keys → LLM Provider

# 3. AOP-Wiki snapshot: download it via Settings → AOP-Wiki, or point
#    AOPWIKI_DUMP_PATH in .env at a decompressed quarterly export
#    (https://aopwiki.org/downloads, e.g. aop-wiki-xml-2026-10-01.gz)

# 4. Start backend (port 8010) and frontend (port 5173) together
set -a; . ./.env; set +a     # the backend does not read .env by itself
./start.sh
```

Open http://localhost:5173. On the first start a seed administrator is created from
`PONDER_ADMIN_EMAIL` / `PONDER_ADMIN_PASSWORD`. Set both in `.env`; the built-in defaults
are for local use only and the password must be changed on first login.

**Windows:** run the commands above inside WSL2 (`wsl -d Ubuntu`). Keep the checkout on
the Linux filesystem (e.g. `~/ponder`), not under `/mnt/c`.

## Repository layout

```
backend/        FastAPI app, assessment engine, PonderDB (DuckDB) store
frontend/       React + Vite + TypeScript interface
schema/         AOP-Wiki XML schema (aop-wiki.xsd)
scripts/        maintenance scripts (reference runs, corpus checks, account-rights doc)
tests/          unit and integration tests, fixtures
design/         design prototypes and brand assets (not used by the running app)
docs/           architecture, roadmap, audits, methodology, notes, derived data
  ├─ audit/2026-12-09/   revised audit and checklist (current plan; .md + .pdf)
  ├─ audit/2026-12-02/   December 2026 audit and lane reports
  ├─ roadmap/            ROADMAP_2026-12-01.md (current), archive/ (superseded)
  ├─ ARCHITECTURE.md, DECISIONS.md, account_rights.md, PROJECT-BRIEF.md
  ├─ methodology/, tour/, notes/, data/
.claude/        agent-team definitions used for development with Claude Code
.github/        CI workflows
CHANGELOG.md    change history         VERSIONS.md   release index
SECURITY.md     how to report a vulnerability
```

## Licence and citation

No licence has been chosen yet, so all rights are reserved until a `LICENSE` file is
added. Content derived from AOP-Wiki is CC BY-SA 4.0 and must be attributed to AOP-Wiki.
A `CITATION.cff` is planned (task NF-01 in the revised plan).

Open http://localhost:5173, enter a KER ID, pick which topics to evaluate
(or "Evaluate all topics"), and run an assessment. Use **Evaluate a new KER** in the
header to return to the configuration screen for a fresh run.

## What's new (v0.2.0)

- **Section-complete evidence extraction** — every indexed paper is now read *in full*
  (one paper per LLM call, all sections, addressed by paragraph) before the
  retrieve-driven gather loop, so evidence no longer depends on which queries the agent
  happened to write. Per-species study records are extracted the same way, one paper at
  a time. Retrieved passages carry their full paragraph text instead of a 400-character
  preview, and the applicability full-text scan shows whole paragraphs rather than the
  ranked quote alone. Every path still goes through the same verbatim-quote span
  verification. Toggle with `ENABLE_FULL_PAPER_EXTRACTION` (default on).
- **Abstracts are indexed** — abstract paragraphs (including structured and typed
  abstracts) are now addressable, quotable units like any other, so the headline
  dose-response or temporal claim can be grounded. They are appended after body units so
  existing paragraph indices — and the spans that reference them — stay stable.
- **Choice of LLM provider** — Google Gemini or Anthropic Claude, switchable in
  Settings (`LLM_PROVIDER`). Each provider keeps its own saved key and model picker;
  `backend/llm_provider.py` adapts the Messages API to the pipeline's call surface, so
  no assessment code is provider-specific. On Claude, latency and cost are tuned with
  `ANTHROPIC_EFFORT` (`low`…`max`) and the per-stage model routing below.
- **Ponder / PonderDB** product naming; a site-wide footer (version · GitHub · contact).
- **PubMed links everywhere** — every paper link resolves to PubMed (PMID), falling back
  to DOI, then the Europe PMC OA page.
- **Broader evidence gathering** — the evidence loop now gathers toward a per-axis target
  across as many distinct papers as possible (the old "one statement per axis then stop"
  early-exit was the dominant statement-yield leak). A fuzzy re-anchoring grounding tier
  rescues near-miss quotes while still storing the exact verbatim source substring.
- **Full-text backfill** — when an OA full text 404s, Ponder logs the miss and pulls the
  next ranked paper, so a run reaches the configured full-text count when candidates exist.
- **Raised retrieval caps** — MAX_ARTICLES 150, MAX_FULL_TEXT 60, MAX_STMTS_PER_KEY 30,
  MAX_ITER 60 (all user-editable in Settings).
- **PRISMA + grounding funnel in-app** — the Review tab and reports show the per-stage flow
  (identified → screened → full texts → candidate statements → grounded) and the grounding
  acceptance rate.

## Refinements since v0.2.0

- **Study-type classification replaces numeric tiers** — the model classifies each *source paper*
  from the full text it reads (Systematic / Narrative review · Experimental in vivo / in vitro /
  ex vivo · In silico · Observational · Case report). Statement cards show the study-type badge
  where the opaque `study_design_tier` badge used to be (the tier is now legacy metadata only).
- **Real PUB_TYPE review-exclusion** — a review is *also* tagged `PUB_TYPE:"Journal Article"`, so
  the old inclusion-only filter still returned reviews when "research articles" was selected. The
  query now appends `NOT (PUB_TYPE:"Review" OR "review-article" OR "Systematic Review" OR
  "Meta-Analysis")` whenever no review type was requested.
- **Filter transparency** — a "Filters applied to this search" block (source, date window,
  publication type, search terms) now appears in the Review tab, the HTML and Markdown reports,
  and the session-log export.
- **Experimental-only filter removed** — the "restrict to experimental papers" checkbox was
  dropped (it did not work reliably); paper nature is conveyed via the study-type narrative
  instead. The backend `filter_experimental_only` flag remains only as a vestigial no-op.
- **HTML-entity decoding** — KE/KER titles and descriptions from the AOP-Wiki snapshot are now
  unescaped for display (e.g. `&amp;` → `&`).

## Statement bank — a reusable evidence source

Alongside the per-assessment records, PonderDB keeps a **statement bank**: every grounded
statement, tagged **validated** (a human accepted it) or **unvalidated** (LLM-proposed, not yet
reviewed). `rejected` statements are kept for audit but never reused.

The bank is also an evidence **source**. When a new KER is assessed, Ponder ranks banked
statements by **mechanism similarity** to the KER under assessment (using the extracted mechanism
rationale + KE titles + claim, via the same sentence-embedding model as passage retrieval) and
re-injects the best matches — **validated preferred, unvalidated surfaced but flagged** — as
`origin='bank'` evidence alongside the fresh Europe PMC retrieval. Reuse spans *mechanistically
similar* KERs, even when they don't share a Key Event (a KER is a reusable mechanistic module).
Reused statements keep their original verified verbatim span and enter as **pending**, so the
expert re-validates them for the new KER's context.

- Browse/validate the bank from the header (**🧬 Statements**); reused statements are badged
  `♻ bank · validated/unvalidated` in the evaluation view.
- Controls: `BANK_REUSE_ENABLED` (default on) and `MAX_BANK_REUSE` (default 12; `0` disables reuse).
- Endpoints: `GET /api/statements`, `GET /api/statements/stats`, `POST /api/statements/{id}/validate`.

## CLI usage

```python
from backend.agent.orchestrator import run_ker_assessment
record = run_ker_assessment("123", max_articles=20)
# optional: topics_selected=["biological_plausibility", "empirical_support", ...]
```

## Topic modules

Each AOP-Wiki KER-page topic is a self-contained module in a registry
(`backend/assessment/topics.py`). The orchestrator iterates only the selected topics;
synthesis topics auto-include their dependencies.

| key | label | § | kind | rated |
|---|---|---|---|---|
| `aops_referencing` | AOPs Referencing Relationship | 3C | structural | — |
| `ker_description` | KER Description | 3E | prose | — |
| `evidence_strategy` | Evidence Collection Strategy | 3F | prose | — |
| `biological_plausibility` | Biological Plausibility | 3G-i / Annex 1 | rated | ✅ |
| `empirical_support` | Empirical Evidence (by species) | 3G-ii / Annex 1 | rated | ✅ |
| `modulating_factors` | Known Modulating Factors | 3H | prose (table) | — |
| `quantitative_understanding` | Quantitative Understanding | 3I / Annex 2 | rated | ✅ |
| `taxonomic_applicability` | Taxonomic Applicability | 2I/3D | applicability | — |
| `sex_applicability` | Sex Applicability | 2I/3D | applicability | — |
| `life_stage_applicability` | Life Stage Applicability | 2I/3D | applicability | — |
| `domain_of_applicability` | Domain of Applicability | 3D/4A | synthesis | — |
| `overall_ker_woe` | Overall KER WoE | Annex 1 | synthesis | ✅ |

**KER-page rendering order** (design §7): Reports and the frontend KER-Page tab render topics in
the canonical AOP-Wiki KER-page layout: AOPs Referencing (4), Applicability trio (5–7), KER
Description + Evidence Strategy (8–9), Evidence Supporting (Biological Plausibility + Empirical
Evidence, 10–11), Modulating Factors (11), Quantitative Understanding (12), Domain of
Applicability (13), References (14). The HTML report and frontend additionally render KER
Relationship Title + Upstream/Downstream event hyperlinks in the header. App-only sections
(PRISMA counts, Expert Actions, Per-axis rating pills) remain in their UI tabs.

Handbook guiding questions and the L/M/H descriptors are reproduced **verbatim** in
`backend/assessment/prompts.py` (quoted from Annex 1, Annex 2, and §3D) — prompts
never paraphrase them.

## Architecture

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the longer description. That file
predates the Anthropic pipeline, so treat the roadmap and the revised plan as current.

```
backend/
  models/       Pydantic types (XSD + evaluation superset; Topic/StudyEvidenceRecord)
  ingestion/    AOP-Wiki fetch — snapshot + native content-negotiated JSON (.json feeds)
  store/        PonderDB — DuckDB causality datastore (tolerant reads for legacy rows)
  retrieval/    Europe PMC client, table/figure-aware JATS chunker, passage index,
                PubMed-preferred article links (links.py)
  assessment/   topic registry, prompt library, per-topic verdict + topic engines,
                study-record extractor (concordance)
  synthesis/    XML builder (XSD-valid), Markdown report (KER-page order)
  agent/        CLI orchestrator
  api/          FastAPI + SSE (+ /topics, KER-page-order HTML report)
frontend/       React + Vite (topic selector, KER-page panel, accept/reject UI)
schema/         aop-wiki.xsd
tests/          unit + integration tests
```

## Hard constraints (enforced in code)

- **Evidence base bounded** — assessments draw only from Europe PMC Open-Access full-text articles
  (filter: `OPEN_ACCESS:Y AND IN_EPMC:Y AND HAS_FT:Y AND NOT SRC:PPR`), bounded by MAX_FULL_TEXT cap
  and date window — this is **NOT an exhaustive literature search**. Assessment is representative of the
  Open-Access subset, not all published evidence. Full-text retrieval backfills past 404s to reach the
  configured count, but cannot exceed what the OA subset contains.
- **Open Access only** — Europe PMC filter `OPEN_ACCESS:Y AND IN_EPMC:Y AND HAS_FT:Y AND NOT SRC:PPR`
  (biological plausibility relaxes the 15-year date window per §3G-i).
- **No quote without span** — `GroundedStatement.span` and every `StudyEvidenceRecord`
  numeric span are mandatory; quotes not found verbatim in the stored paragraph are rejected.
- **AOP-Wiki = structure only** — its causality ratings are never read. A stub (no
  snapshot + native JSON unreachable) fails loudly instead of driving a phantom assessment.
- **Human-in-the-loop over evidence inclusion** — users accept/reject statements per rated
  topic, which marks the verdict stale; ratings are re-derived on demand and can be overridden.
- **Qualitative ratings only** — High / Moderate / Low / Not Specified; no numeric score,
  no weighting formula. The overall WoE is BP-anchored (biological plausibility is the most
  influential consideration — Handbook §4C-i; Becker 2015), with quantitative understanding
  as the third axis (an explicitly non-Handbook convenience roll-up).
- **Uncertainties explicit** — every rated/prose/applicability topic carries a mandatory
  `uncertainties` field; hiding uncertainty is treated as a code defect.

## Schema mapping

| XSD element | Source |
|---|---|
| `weight-of-evidence/value` | `overall_ker_woe` |
| `weight-of-evidence/biological-plausibility` | `biological_plausibility.narrative` |
| `weight-of-evidence/emperical-support-linkage` | `empirical_support.narrative` (typo kept) |
| `weight-of-evidence/uncertainties-or-inconsistencies` | joined uncertainties (BP, empirical, QU) |
| `quantitative-understanding` | QU topic (description + response-response / time-scale / feedback) |
| `known-modulating-factors` | modulating_factors topic (text summary) |
| `applicability` | taxonomic (snapshot GUID) + valid-enum sex entries |
| `evidence-collection-strategy` | KER's own strategy text (when present) |
| `vendor-specific[@name="aop-causality-assessor"]` | full per-topic results + grounded-statement superset (NCBI taxonomy, Europe PMC refs) |

The export is fully XSD-valid; data that the constrained XSD elements cannot express
(e.g. NCBI taxonomy ids, reference links, per-topic tables) is preserved in the
`vendor-specific` `topic-results` superset.

## References

- OECD (2018+). Users' Handbook supplement to the Guidance Document for developing and
  assessing Adverse Outcome Pathways (the "AOP Developers' Handbook"): §3 (KER topics),
  Annex 1 (WoE descriptors), Annex 2 (quantitative understanding).
- Hill, A.B. (1965). The environment and disease: association or causation?
- Phillips, C.V. & Goodman, K.J. (2004). The missed lessons of Sir Austin Bradford Hill.
- Becker, R.A. et al. (2015). Increasing scientific confidence in adverse outcome pathways.
- Svingen, T. et al. (2021). Challenges and opportunities in adverse outcome pathway development.
