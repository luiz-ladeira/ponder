# Ponder: LLM and deterministic-code architecture (current and proposed)

Date: 2026-12-21. Scope: how Ponder retrieves content and generates assessments (KER, KE, AOP, methods catalogue).
Basis: code read at commit `c17a7e0` plus the working tree. Almost everything below comes from **reading** the code.
What was actually run is listed in section 10.

## 0. The short version

1. **One LLM provider, one gate.** Every model call goes to the Anthropic Messages API through `llm_concurrency.gated_generate`. Defaults: extraction = Haiku 5.5, verdict = Sonnet 5.5.
2. **The model proposes, local code verifies.** A claim is admitted only if its quote is an exact substring of the paper. The stored text is the paper's, never the model's. Ratings are not taken from the model: three votes go to a local median, then to a local matrix.
3. **Retrieval has one LLM call.** It writes the Europe PMC query. Search, ranking, licence gate, full-text download, chunking and passage search are plain code (BM25 plus a local MiniLM embedding model, in memory).
4. **Everything downstream of storage is templating.** Reports, XML, HTML, PDF, PRISMA figures and exports contain no model call. Model-written narratives are copied in.
5. **Weak spots** (section 8): the "missed pass" probably admits nothing, three ways of starting a KER run behave differently, several guards do less than their names say, and the AOP layer reuses KER-level settings.
6. **Proposal** (section 9): one pipeline body, one LLM gateway that really applies profile, system instruction and caching, a complete prompt registry, one shared verifier layer, and "measure, then enforce" for the gates that are log-only today.

Colour code used in all figures: orange = LLM call, blue = local deterministic code, green = network retrieval without LLM, grey = store, purple = human, yellow = defect or planned. Colour is never the only cue: every box carries a text tag (LLM, CODE, NETWORK, STORE, HUMAN), network boxes have dashed borders and planned boxes dotted borders. Every arrow joins two boxes, runs horizontally or vertically only, and crosses no other box (checked by the figure script).

## 1. System map: what runs where

![System map](figures/fig1_system_map.png)

What leaves the machine:

| Destination | What is sent | What comes back |
|---|---|---|
| Anthropic API | Prompt text: whole paper bodies (up to 400k chars each in the dossier call, 60k in the catalogue call), retrieved passages, claims and quotes, KE/KER titles and ids, user annotation notes (re-assess). Model id, max_tokens, optional schema or tools | JSON text or tool calls |
| Europe PMC | Search queries (one is LLM-written), PMCIDs | Hit lists, full-text JATS, metadata, citation relations |
| NCBI | PMCIDs (PMC fallback), a PubMed count query, taxonomy lookups | Full text, counts, ids |
| AOP-Wiki | Nothing sensitive: snapshot download, or live JSON only if the snapshot lacks the KE/KER | Structure |
| Hugging Face Hub | Nothing (model download) | MiniLM weights, first use only |

Never sent to the model: AOP-Wiki free text, applicability, evidence, ratings (stripped by `structure_only.py`). Only open-licence text (CC0, PD, CC BY, BY-SA, BY-NC, BY-NC-SA) reaches a prompt; ND is excluded.

## 2. The KER assessment pipeline (`/evaluate`)

![KER pipeline](figures/fig2_ker_pipeline.png)

Stage by stage, with the owner of each step:

| # | Stage | Done by | Output |
|---|---|---|---|
| 1 | Read KER and both KEs | Local (AOP-Wiki snapshot) | Structure only |
| 2 | Write the search query | **LLM** (`search_query`, Haiku, 1 attempt) | `{mechanism, query}`; local checks (no newline, no `###`, max 1500 chars, strip OA filters, balance brackets) else fallback "up dn key event relationship causality" |
| 3 | Per-axis and counter-evidence query strings | Local string assembly | `(<query>) AND <axis hint>` |
| 4 | Search: main, plausibility, 3 axes, counter | Network (Europe PMC) | Hit lists in Europe PMC relevance order |
| 5 | Merge, dedup, drop reviews, reserve slots (25 % axis, 20 % plausibility, 15 % counter) | Local | Candidate list. No abstract screening |
| 6 | Full-text fetch, licence gate, backfill past 404s, max 60 | Network + local | JATS. NCBI PMC is the fallback |
| 7 | Chunk into paragraph, table, caption units; build index | Local (lxml, pysbd, BM25 + MiniLM) | In-memory `PassageStore` |
| 8 | Statement-bank seeds | Local (SQL, MiniLM cosine >= 0.45) | Up to 40 seeds, held back until extraction ends |
| 9 | Study design per new paper | **LLM** (strict JSON schema) | Design record; sentence located locally |
| 10 | Dossier per paper | **LLM** (Haiku, whole paper) | Six registers (see section 3) |
| 11 | Verify and admit | Local | Statements with source quote, stance, licence, span |
| 12 | Stance recheck, entailment | **LLM**, batched | Recorded only, nothing reads them |
| 13 | Concordance re-read, missed pass | **LLM** | Fills null fields; missed pass: see section 8 |
| 14 | Agentic gather (tools `retrieve_passages`, `add_grounded_statement`) | **LLM** loop over local retrieval, max 60 turns | More statements |
| 15 | Topic prose (about 10 calls) | **LLM** (Sonnet) | Applicability x3, KE content x2, modulating factors, domain, QU x3 |
| 16 | Select statements, then rate | Local selection, **LLM** x3 votes per axis | Cap 30 per axis and stance |
| 17 | Median vote, WoE matrix, roll-up, overrides | Local; overall narrative **LLM** | Rating is deterministic |
| 18 | Uncertainties synthesis, KER description | **LLM** | Prose |
| 19 | PRISMA counts, diagnostics, PubMed coverage count, save | Local + one NCBI call | DuckDB record + run fingerprint |
| 20 | Claim matching | Local cosine >= 0.60, then **LLM** judge | Links and review queue |
| 21 | Report, XML, PDF | Local templates, on read | Files |

At default caps (60 papers) a run makes roughly: 60 dossier reads, up to about 120 recheck and entailment calls, design calls on first sight of a paper, re-reads, up to 60 gather turns, about 10 topic calls, 9 or more rating votes plus 3 appraisals, 1 overall narrative, 2 synthesis calls and the claim judges. The "about 117 calls" comment in `verdict_engine.py` is out of date.

## 3. Prompt catalogue: where each prompt is fed, what returns, where it goes

Model: E = extraction model (Haiku 5.5), V = verdict model (Sonnet 5.5). All JSON-mode unless noted. "Registry" says whether the prompt is in `prompt_registry` (and so in the bundle hash).

### 3.1 KER run

| Prompt | Fed with (built by) | Model | Returns | Local gate after | Goes to |
|---|---|---|---|---|---|
| `search_query` | KE titles (structure) | E | `{mechanism, query}` | Query hygiene, fallback | All Europe PMC arms; mechanism also used as bank-similarity text |
| `full_paper_extraction` (dossier) | Whole paper rendered locally with `[§n \| xpath]` addresses and `(sN)` sentence markers, citation, KE titles | E | Statements, systems, study records, quantitative, modulators, limitations, section coverage | Address must exist; quote reconstructed from source; study values must be a substring of the addressed sentence; truncated JSON salvaged | Statements (PENDING), registers on the record |
| `evidence_gather` | KE ids and titles; tool results = passages from local BM25+MiniLM | E | Tool calls `retrieve_passages`, `add_grounded_statement` | 11 admission checks (stance enum, paragraph exists, span or quote found, dedup, licence stamp) | Statements and `retrieval_log` |
| Study design (not in registry) | Abstract and Methods, max 14k chars | E | Closed-enum record | Design sentence must be located; metadata wins on disagreement | Shared `paper` table |
| Concordance re-read (not in registry) | Paper body + first-read study records | E | Paired dose/time/incidence fields | Fills only null fields, each span-checked | Study records |
| Missed pass (not in registry) | Paper body of papers that yielded nothing | E | Statements or "nothing found" | Same admission path (**see defect D1**) | Statements |
| `stance_recheck` | Quotes only, for contradicts or null-result items | E | Stance per ref | Disagreement sets `stance_status="check"` | Display only |
| `entailment_check` | Claim and quote pairs | E | Verdict per pair | Recorded | Display only |
| `statement_retry` | Failed statements | E | Corrected rows | Unreachable: caps not enforced | None |
| Topic prose x ~10 | Passages retrieved locally (top 15-20), admitted statements, dossier registers, declared AOP-Wiki terms | V | Narrative, rows, uncertainties | Quote verification for modulators; citation guard with one retry (see D3) | `topic_results` |
| `biological_plausibility`, `empirical_support`, `quantitative_understanding` (x3 votes each) | Selected statements as `[S#]` lines, counts, study records, domain tallies, QU context for ES | V | Rating, narrative, claim refs | Citation guard + retry, handle resolution, `rating_vote.combine` | `tailored_bh`, `topic_results` |
| `evidence_appraisal` | Counts, supporting and counter lines | V | Direct / indirect / mixed / none | Advisory only | Appraisal text |
| `overall_ker_woe` | The three ratings, narratives, abstention reasons | V | Narrative (its `uncertainties` are discarded) | None | Narrative; rating comes from the local matrix |
| `claim_match` | New claim and quote + up to 5 shortlisted candidates | E | SAME / NARROWER / BROADER / DIFFERENT / CONFLICT | Cached by prompt hash; SAME goes to a review queue | `claim_links` |

On demand, outside the run: scope and rubric reviewers (`POST /evaluations/{id}/review`, not in registry, marks are inert).

### 3.2 Retrieval, AOP and catalogue prompts

| Prompt | Fed with | Model | Returns | Local gate | Goes to |
|---|---|---|---|---|---|
| `aop_essentiality_extraction` (per KE) | Top-12 passages from a fresh Europe PMC search (KE and AO titles + manipulation terms), first 6 papers fetched | V (global) | Essentiality rows with quotes | Exact `str.find` only; stance by rule | `key_event_essentiality` |
| `aop_essentiality` (one per AOP) | Locked rubric + evidence table | V | Confidence, rationale | Invalid level becomes Not Specified; floor for uncertainties | Record, human override |
| `aop_overall_description` (§4), `aop_domain_of_applicability` (§4A), `aop_weight_of_evidence` (§4C), `aop_known_modulating_factors` (§4D), `aop_quantitative_considerations` (§4E), `aop_potential_applications` (§4F, reads §4C) | Topology, KER digests (ratings and trimmed narratives), facet digests | V (global) | `claims[{text, source_ker_ids, statement_ids}]`, uncertainties | Unknown KER or statement ids moved to `ungrounded_citations` | AOP record |
| `aop_level_inference` | KE title, ladder | none | None | Never called | Dead |
| `methods_extract` (v5) | Paper (max 60k chars, Methods first), KE ids and titles, from the session cache only | E | Methods, quoted fields, KE links (strict schema) | Quote must be found; links may keep empty quotes (D6) | Draft rows, `ponder_llm_proposed`, human accept/reject gate |
| KE `SubjectExtractor` | Own Europe PMC search, top 12 passages | V | Rows with quotes | Exact find | **No production caller** |

## 4. Anatomy of a call, and how the number is decided

![Anatomy of a call](figures/fig3_call_anatomy.png)

![Path from papers to rating](figures/fig4_rating_path.png)

Points that matter when reading a rating:

- The evidence the rater sees is the **selected** subset (cap 30 per axis and stance, ordered by Europe PMC rank, paragraph and offset), not the whole pool.
- `rating_vote.combine`: ordinal median of 3 votes; two or more abstentions or unparseable replies mean abstain; an even tie goes down. Disagreement is therefore stored.
- Overall rating: priority roll-up over a fixed matrix. BP or ES Not Specified gives Not Specified; High needs BP High and ES at least Moderate; a genuine inconsistency lowers it one level.
- Confidence (`evidence_confidence`) is computed from the number of sources (1 Low, 2 Moderate, 3 or more High), not by the model.

## 5. Retrieval in detail

- **Query**: LLM-written once, cleaned deterministically, with a title-based fallback. Other arms are string assembly.
- **Ranking**: Europe PMC relevance order. No abstract screening, no reranker.
- **Index**: chunks are one paragraph, table row or caption. `PassageStore` mixes BM25 and MiniLM at 0.5 each, minimum score 0.10, entirely in memory and rebuilt per run. No persistent vector database.
- **Counter-evidence**: a negation-wording search arm plus a budget of 2 disconfirming queries per axis in the gather loop.
- **Caching**: full text is held in a per-login memory cache only. Calls are rate-limited, and transient failures retry at 5, 15 and 30 seconds.
- **Reuse**: the statement bank adds up to 40 earlier statements, merged after extraction so extraction stays blind to them.

## 6. KE and methods catalogue

- **KE assessment is not a separate run** (decision PC-3). The only KE LLM work is `ke_content`, two calls per KER run (one per end), only when the applicability axes are selected. The KE workspace (`/ke-eval/*`) is written by people. `ke_orchestrator.complete_key_event` is reachable only from tests.
- **Methods catalogue**: manual route `POST /catalogue/evaluations/{id}/extract`. The papers cited by an evaluation are read from the session cache and sent one at a time. The model returns methods with quotes. Local code checks each quote, maps units to UCUM, stores rows as `ponder_llm_proposed` and a person accepts, rejects or edits. The export floor keeps unaccepted rows out of exports.

## 7. AOP layer

![AOP layer](figures/fig5_aop_layer.png)

The AOP layer assembles structure with code, runs one job per KER, then writes §4 sections from the **stored child records**. Only essentiality retrieves again.

## 8. Findings on the current implementation

Verified by me in the code: D1, D3 (regex), D4. The rest are the explorers' readings and are marked as such.

| # | Finding | Evidence | Effect |
|---|---|---|---|
| D1 | **Missed pass probably admits nothing.** Its output format has no `stance` field; `_read_stance` rejects any statement without one. Verified. No test admits a missed-pass item | `prompts.py:1502-1508`; `assessor.py:53-62, 1519-1528, 1866-1868` | The second read can confirm a paper empty but cannot recover claims. First thing to test |
| D2 | **Three ways to start a KER run differ.** AOP-Wiki KERs inside an AOP use the CLI path: title-only query, no axis or counter arms, no review filter, no cap on full-text reads, extraction on Sonnet instead of Haiku, reuses any stored evaluation from any project. Re-assess rates axes before rebuilding the topics they depend on. Override re-runs every rating call | `aop_routes.py:654`; `orchestrator.py:124,129,220`; `app.py:3557, 3772-3799` | The same KER gets different evidence and cost depending on how it was started (explorer reading) |
| D3 | **Citation guard does not fire on several calls.** Passage lines are written `(cite) [PMC123 \| section]` but the guard expects `(cite) [PMC123]`, so the allowed set is empty and the guard is skipped. Regex mismatch verified; reach is the explorers' reading. The overall narrative has no guard, and AOP replies use `claims`, not `narrative` | `topic_engine.py:470-471, 604`; `citation_guard.py:78-82` | Applicability, KE content and probably AOP sections can cite papers not in the prompt |
| D4 | **`export_fitness` compares to `"in_domain"`, the tagger writes `"in-domain"`.** Line mismatch verified; the explorer reproduced the wrong count by running it | `export_fitness.py:212`; `domain_scope.py:35` | In-domain study records counted as 0 |
| D5 | **Global model variable.** `_ACTIVE_MODEL` is set by the last KER run and shared by concurrent jobs, including AOP essentiality | `topic_engine.py:58, 120-122` | A job can use another run's or user's model (audit LLM-02, open) |
| D6 | **Methods extractor gaps**, reproduced with a stub model: links kept with empty quotes; field values not checked against their quote; wrong paragraph id kept when the quote is found elsewhere. `methods_extract` is not in the prompt registry | `extractor.py:122-127, 140-148, 287-301` | Draft rows can carry unsupported links; hash incomplete |
| D7 | **Recorded settings that never reach the API.** Per-profile effort is never sent; extractor and appraiser system instructions and budgets are written into the run fingerprint but not used. No prompt caching, so one paper body is sent up to 3 times | `llm_provider.py:646`; `run_provenance.py:154-161` | The fingerprint can describe a configuration the request did not use; avoidable cost |
| D8 | **Registry and hash gaps.** Missing: re-read, missed pass, design, KE subject extraction, reviewers, gather context. System instructions are not in the hash. Reviewer `prompt_hashes` is always empty | `prompt_registry.py:562-564`; `reviewers.py:245-249` | Editing a system instruction does not change the hash |
| D9 | **Two routes spend model calls unmetered and block the server.** `/override` is labelled deterministic but re-runs ratings; `/review` also unmetered | `app.py:3497-3560, 3359-3401` | Hidden cost and latency |
| D10 | **KE policy bypass.** The KE field policy marks the per-term evidence call HUMAN_ONLY, yet `ke_content` has the model make it. It is stored on the KER record, not through the policy-checked write | `ke_topics.py:127-131`; `prompts.py:719-726` | Policy and implementation disagree |
| D11 | **Weaker grounding for essentiality**: exact match only, first 6 of 12 hits, no backfill | `essentiality.py:443` | Valid quotes can be rejected (explorer reading) |
| D12 | **Dead or unwired**: `statement_retry`, `study_extractor` fallback, sharded gather (flag off), `aop_level_inference`, `aop_completion.py`, Gemini default constants, `complete_key_event` | Various | Maintenance weight |
| D13 | **Docs out of date**: `ARCHITECTURE.md` (providers, single database, export routes), `LLM_PIPELINE_ROADMAP.md` ("not started" for built items), `PLAN_statement_engine.md` header ("nothing built"), uncertainty report ("disagreement not stored") | See `notes` in section 10 | Misleads readers |

## 9. Proposed architecture

![Proposed architecture](figures/fig6_proposed.png)

Design rule (from the project's simplicity rule): consolidate what exists, add nothing the requirement does not need. The principles stay: model proposes, code verifies; ratings from vote and matrix; open-licence text only; Anthropic only; no dynamic modelling.

### 9.1 Fix now (bugs and mismatches, small changes)

| Change | Fixes |
|---|---|
| Add `stance` and `STANCE_RULES` to the missed-pass prompt, and one test that admits a missed-pass item | D1 |
| Make the passage line format match the guard (or the guard match the format); add one test per prose call that the allowed set is non-empty | D3 |
| Use one constant for the domain tag in `export_fitness` and `domain_scope` | D4 |
| Pass the model explicitly instead of `_ACTIVE_MODEL` | D5 |
| Register `methods_extract` and the missing prompts; include system instructions in the hash; fill reviewer hashes | D6, D8 |
| Meter `/override` and `/review`; run them in a worker thread. Make override apply the stored vote result without re-calling the model, or rename it | D9 |
| Methods extractor: require a quote for links, check value against quote, store the paragraph id where the quote was found | D6 |

### 9.2 Consolidate (one pipeline, one gateway)

| Change | Why |
|---|---|
| Send AOP-Wiki KERs through the same `/evaluate` job body (adapter `_run_custom_ker_for_aop` already exists) | Ends D2: same query, arms, caps and model for every route |
| Make `gated_generate` apply the profile, system instruction and effort that the fingerprint records, and add prompt caching for the paper body | Ends D7; avoids sending the same paper up to 3 times |
| Give the AOP layer its own system instruction and cite-check `claims` | LLM-12, D3 |
| Decide KE policy: either allow the measurability call as "AI-drafted" in the policy or make it human-only | D10 |
| Remove the dead code in D12, or wire it deliberately | Simplicity |

### 9.3 Measure, then enforce (already planned, waiting on the AOP 277 run)

| Item | Today | Rule |
|---|---|---|
| Statement length caps | Off | Enforce only if the run shows they raise grounding without losing real evidence |
| Claim auto-merge | Off | Same |
| Entailment and stance recheck as gates | Log-only | Make a gate only if they catch errors the quote check misses |
| Agentic gather | Runs after the full-paper pass | Keep or retire from its measured marginal contribution |
| Live evaluation harness against curated AOP-Wiki gradings | Refuses `--rater live` | Build; it is the evidence for the three rows above |

### 9.4 Later (already on the roadmap, not started)

Cross-encoder reranker; Chain-of-Verification; constrained schema for study records; per-user LLM quota; framing of untrusted paper text in prompts; JSON-LD of assessments; uncertainty typology (gap G-8).

## 10. How this report was made, and its limits

- Three read-only explorers read the code in parallel (KER and KE assessment; retrieval and AOP; catalogue, synthesis and planning documents). Their notes, with `file:line` references for every claim, are kept in the session scratchpad, not in the repository.
- **Run, not just read**: the catalogue tests (43 passed), the methods extractor with a stub model, the request body built by `generate_content`, the effort setting, and the `in_domain` count. Nothing else was run: no live model call, no network call, no full pipeline run.
- I re-checked D1, the D3 regex mismatch and the D4 string mismatch directly in the code.
- The installation's saved API keys could not be decrypted in WSL (no `PONDER_KEK`), so nothing here describes the running server's actual key or model settings.
- The proposals in section 9 are my synthesis of the findings and the existing roadmap. Items in 9.3 and 9.4 come from the repository's own plans; items in 9.1 and 9.2 are new and need your decision.
- Documents flagged as stale in D13 were compared with the code, not edited.
