# Ponder audit 2026-12-02, lane: grounding engine, data layer and exports
> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.

Lane tag for new issues: **DX**. Scope: the grounding engine end to end; the data layer and
persistence; every export path the product produces, including the formatted report and the PDF it
is printed to. Roadmap topics 6, 10 and 11.

---

## 1. Scope and method: what was run and what was read

### 1.1 What was executed

This is the first Ponder audit that executed the test suite and opened the live database. Both are
recorded here with their exact conditions so the numbers can be challenged.

| Action | Result |
|---|---|
| `pytest tests/unit -q` under `/home/ladeira/Ponder/.venv-agent/bin/python` | 920 collected; **865 passed, 2 failed, 53 errors** in 333.7 s |
| Diagnosis of the 2 failures and 53 errors | all 55 trace to **two absent fixture files** under `tests/fixtures/aop/` (§3.6) |
| Copy of `data/causality.duckdb` (413,413,376 bytes) + `causality.duckdb.wal` (1,285,197 bytes) into the workspace | copied 2026-12-01 20:52 UTC; the live file was not opened, moved or written |
| Schema read of the copy, `duckdb 2.0.0`, `read_only=True` | 18 tables; full column list in §2.2 |
| Byte accounting over every JSON/VARCHAR payload column of the copy | §3.9 |
| Re-chunk of 241 cached JATS bodies with the production `JatsChunker` and re-verification of **all 2,136 stored spans** against them | §3.1, the central experiment of this lane |
| `jats_digest(cached body) == stored jats_sha256` for all 241 bodies | 241/241 agree |
| Resolvability of every stored `corpus_digest` entry against the cache | §3.2 |
| PRISMA flow check (`prisma_compat.check_flow`) over all 62 stored evaluations | 0 inconsistencies; 3 of 62 carry `prisma_schema_version` |
| **Generation of 9 exports from stored data, no network and no provider call** | 5 KER-level, 4 AOP-level; both XSD validations clean (§4.2) |
| `git ls-files --error-unmatch` on every committed result file and test fixture | §3.7, §3.8 |

For export generation the store was opened **read-write on the workspace copy**, because
`CausalityStore.__init__` (`backend/store/db.py:399-443`) has no read-only mode: it runs the DDL,
`_migrate()` and `_seed_admin()` unconditionally on every open. No migration applied (the copy was
already at version 5) but `_seed_admin` did execute its idempotent `UPDATE evaluations SET
project_id` on the copy. The live file was untouched.

### 1.2 What was read and not run

The pipeline itself was not run: no Europe PMC call, no AOP-Wiki fetch, no provider call, no
evaluation. Everything about the extraction and rating stages is read from source. Four specific
claims below rest on reading only and are labelled where they appear: the behaviour of
`PONDER_REPLAY` under a real revision (no second revision exists in the live cache to exercise it),
the behaviour of the citation guard on a live model response, the frontend's own preview rendering
(a sibling lane owns that surface), and the content of any PMC body not present in the local cache.

### 1.3 Declared reductions

- The re-verification in §3.1 covers only PMCIDs present in the local JATS cache. 10 of the 251
  papers that stored spans point at are absent from the cache; their 72 spans are reported as
  unverifiable, not as failures of the span machinery.
- The golden-span claim in `tests/unit/test_golden_spans.py:17-22` names a text property of today's
  copy of PMC13215964. That paper is **not in the local cache**, and fetching it is outside this
  audit's scope. What could be verified locally was verified (§3.3); the remaining half of the claim
  is labelled unverified.
- AOP-level export behaviour was exercised against the **single** stored AOP record (AOP 17, version
  1, 11 relationships, 0 assessed). Any statement about AOP exports of assessed relationships is
  read, not run.
- The 2,136 spans examined are the spans stored in the 62 evaluation payloads. Spans held only in
  `test_runs/` JSON files were not re-verified.

---

## 2. Inventory: what exists

### 2.1 The grounding chain, stage by stage

| Stage | Module | What it guarantees |
|---|---|---|
| Search | `backend/retrieval/epmc.py:281-406` | ranked candidate list, OA subset, `totalHitCount` into `prisma_counts['identified']` |
| Full-text fetch | `backend/retrieval/fulltext.py:60-160` | bounded concurrency; `FetchResult.body_digests[pmcid] = jats_digest(xml)` at :156, hashed at chunk time |
| Content address | `backend/store/digest.py:17-23` | one definition of the digest, called by both the fetch and the cache |
| Cache | `backend/store/db.py:74-83, 1577-1630` | `pmcid_cache` keyed `PRIMARY KEY (pmcid, jats_sha256)`; `cache_jats` inserts a revision; `get_cached_jats(pmcid, sha=None)`; `list_jats_revisions` |
| Chunking | `backend/retrieval/jats.py:212-278` | `Paragraph(pmcid, section_xpath, paragraph_index, text)`; abstract units appended last so body indices never renumber |
| Sentence boundaries | `backend/retrieval/jats.py:61-73` → `span_canonical.sentence_bounds` | `pysbd 0.3.4`, pinned in `pyproject.toml:20-23`, with a length-preserving abbreviation guard (`span_canonical.py:58-95`) so every returned offset is an offset into the original text |
| Prompt addressing | `backend/assessment/full_text.py:55-120` | each unit prefixed `[§index \| xpath \| title]`, each sentence prefixed `(sN)` from the same `sentence_offsets` the server resolves against |
| Span verification | `backend/assessment/assessor.py:1780-1930` | paragraph must be in the index; quote must be verbatim or resolve via the sentence indices; a fuzzy re-anchor tier is counted separately |
| Canonicalisation | `backend/assessment/span_canonical.py:183-215` | an already-verified span is widened to sentence boundaries, idempotently, with the model's own trim kept in `model_quote` |
| Funnel | `backend/models/evaluation.py:737-800` | 11 named exits between proposed and selected; `span_verification_rate` replaces the old single acceptance rate |
| Citation guard | `backend/assessment/citation_guard.py` | membership test against the papers the prompt actually showed; one retry; violation recorded, prose never rewritten |
| Anchors | `backend/assessment/evidence_anchors.py` | pure, recomputed on read, restricted to `supporting_statement_ids + counter_statement_ids` |
| Bank reuse | `backend/assessment/statement_bank.py` | mechanism-similarity reuse, threshold 0.45, validated preferred, reused seeds enter `status=PENDING` |
| Selection | `backend/assessment/statement_selection.py:60-67` | a paper absent from the ranked corpus sorts after every retrieved paper, so bank evidence is cut first under a cap |
| Replay | `backend/retrieval/epmc.py:427-457` | `PONDER_REPLAY` + `pinned_sha` raises `ReplayCacheMiss` instead of serving a different revision |

This chain is, on the evidence of §3.1, substantially sound. 95.8% of every span ever stored still
reproduces exactly. The defects below are at its edges: what is recorded about a span, what travels
with it, and what happens to the bytes underneath it.

### 2.2 The store, as it actually is (first schema read)

`data/causality.duckdb`, 413.4 MB, read 2026-12-01 from a copy. 18 tables.

| Table | Rows | Columns |
|---|---|---|
| `evaluations` | 62 | id, ker_id, version, snapshot_ver, is_canonical, payload, created_at, project_id |
| `grounded_statements` | 2,136 | id, evaluation_id, consideration, status, payload, public_id |
| `statement_bank` | 572 | statement_id, evaluation_id, ker_id, upstream_title, downstream_title, consideration, claim, supports, study_type, pmcid, mechanism, validation_status, payload, created_at, public_id, pmid |
| `pmcid_cache` | 962 | pmcid, jats_sha256, jats_xml, fetched_at |
| `user_validations` | 556 | id, evaluation_id, **user_session**, statement_id, action, rationale, timestamp |
| `corpus_manifest` | **0** | evaluation_id, rank, source, pmcid, pmid, doi, fulltext_status, fetched_at, jats_sha256, paragraph_count |
| `schema_meta` | 5 | version, applied_at, description |
| `statement_id_seq` | 48 | prefix, next_value |
| `aop_evaluations` | 1 | id, aop_id, version, snapshot_ver, payload, created_at |
| `aop_ker_links` | 11 | aop_eval_id, ker_id, evaluation_id, order_index, adjacency |
| `evaluation_projects` | 64 | evaluation_id, project_id, added_at, added_by |
| `projects` / `project_members` / `users` / `sessions` / `stream_tickets` / `rights_capabilities` / `rights_matrix_state` | 3 / 4 / 2 / 7 / 2 / 10 / 1 | accounts and tenancy |

`schema_meta` holds versions 1 to 5, all applied 2026-12-01 between 16:44:55 and 16:45:03 UTC:
(1) post-creation columns, (2) content-address the JATS cache, (3) `corpus_manifest`, (4)
`aop_evaluations`, (5) `aop_ker_links`.

### 2.3 Every export the product produces

Nine generators, reached through eleven endpoints. The sibling lane owns the affordances; this is
the generator side.

| # | Format | Generator | Endpoint / trigger |
|---|---|---|---|
| 1 | KER report, Markdown | `synthesis/report.py::render_report` | `GET /evaluation/{id}/report` (app.py:1255) |
| 2 | KER report, formatted HTML (**the PDF path**) | `api/app.py::_build_html_report` (:2229-2896) | `GET /evaluation/{id}/report.html` (:1264) |
| 3 | KER AOP-Wiki page, HTML | `synthesis/aopwiki_page.py::build_aopwiki_page_html` | `GET /evaluation/{id}/aopwiki.html` (:1275) |
| 4 | KER AOP-Wiki page, ZIP | `…::build_aopwiki_page_zip` | `GET /evaluation/{id}/aopwiki.zip` (:1287) |
| 5 | KER AOP-Wiki XML | `synthesis/xml_builder.py::build_ker_xml` | `GET /evaluation/{id}/xml` (:2672) |
| 6 | KER graph, JSON | inline `networkx` in app.py:2683 | `GET /evaluation/{id}/graph` |
| 7 | AOP report, Markdown or HTML | `synthesis/aop_page.py::render_aop_report` / `build_aop_page_html` | `GET /aop/{id}/report?format=` (aop_routes.py:350) |
| 8 | AOP page ZIP (carries the XML and the Markdown report inside) | `…::build_aop_page_zip` | `GET /aop/{id}/aopwiki.zip` (aop_routes.py:362) |
| 9 | AOP AOP-Wiki XML | `synthesis/aop_page.py::build_aop_xml` | inside the ZIP; `export_aop_to_file` for a file |

There is **no server-side PDF generator**. The PDF is the browser's print of export 2, which is why
`@media print { @page { margin: 16mm 14mm; size: A4 } }` at `app.py:2410-2418` and the matching
block at `aopwiki_page.py:91-95` are the only PDF layout control that exists. Two consequences are
developed in §3.12.

---

## 3. Findings

Severity: **S1** blocks a public release or a published claim; **S2** must be fixed before the
artefact is cited; **S3** correctness or hygiene.

### 3.1 S1: Grounding rot is real and now measured: 4.2% of stored spans no longer reproduce

Every one of the 2,136 spans stored across the 62 evaluations was re-verified against the body the
cache holds today, re-chunked with the production `JatsChunker` and the pinned segmenter.

| Outcome | Spans | Share |
|---|---|---|
| **Exact**: `paragraph[char_start:char_end] == verbatim_quote` | 2,047 | 95.8% |
| PMCID absent from the cache, so unverifiable against any stored body | 72 | 3.4% |
| Paragraph present, **recorded quote is not the text at those offsets, and is nowhere in the paragraph** | 14 | 0.7% |
| `paragraph_index` no longer exists in the re-chunked body | 3 | 0.1% |

No span fell into the intermediate categories (quote present at moved offsets, or whitespace-only
variance): the 14 failures are not drift of a few characters, they are a different paragraph. Two
examples, offsets as stored:

```
PMC11791172 §26 [511:691]  recorded: "The crystal structures of the AHR in complex with the aryl hydrocarbon…"
                           today   : "from the cytosol to the nucleus that would rely on many precise intra-…"
PMC12508425 §30 [0:256]    recorded: "Under normal circumstances, in the ovarian theca cells and adrenal cor…"
                           today   : "Serum hormone levels were measured in all groups. Compared with the NC…"
```

Concentration, which is the part that matters:

| Evaluation | KER | Version | Created | Failing spans | Share |
|---|---|---|---|---|---|
| `869537cb` | 302 | 11 | 2026-10-24 | **86 of 571** | 15.1% |
| `b343d2d8` | 972 | 2 | n/a | 3 of 113 | 2.7% |
| all others | | | | 0 | 0% |

For **every one of the 14 genuinely drifted spans the recorded `corpus_digest` differs from the
digest of the body the cache now holds**. The detection mechanism worked. What it detected is
irrecoverable: the old bytes were overwritten by the pre-R-07 `INSERT OR REPLACE`, and
content-addressing arrived on 2026-12-01, six weeks later. 16 papers hold the 89 failing spans; 9 of
them are absent from the cache entirely.

The three failures in `b343d2d8` are the sharper point: that evaluation carries **no**
`corpus_digest`, so its rot is undetectable by `verify_corpus.py` by construction. It was found here
only because the spans were re-verified directly.

*Reading to keep alongside this one.* A digest mismatch is not always evidence that the text moved:
`store/digest.py:1-10` records that the fetch digest and the cache digest did not always agree, so
some of the 25 mismatching digests in §3.2 may be definitional. The 14 span failures are not subject
to that reading, because they were tested against the text itself and not against a hash.

### 3.2 S1: 59 of 62 stored evaluations carry no corpus digest at all

`corpus_digest` is present on **3 of 62** evaluations. Of the 110 entries those three carry:

| | Entries | Share |
|---|---|---|
| PMCID present in today's cache | 99 | 90.0% |
| **Digest equals the cached body's digest** | 74 | 67.3% |
| Digest differs from the cached body's digest | 25 | 22.7% |
| PMCID absent from the cache | 11 | 10.0% |

So for 36 of 110 recorded corpus entries the exact bytes the evaluation was grounded against are not
retrievable from the store. `scripts/verify_corpus.py:52-60` exits 2 with "carries no corpus_digest"
for the other 59 records, which is honest and useless: the project's reproducibility stance rests on
records that cannot be checked.

Compounding it, **48 of 62 evaluations name an AOP-Wiki snapshot that cannot be resolved to a
release on disk**: `snapshot_ver` is `b7ae803a7321` on 42 records, `68d69ec06e92` on 14 and the
literal string `stub` on 6, while `data/aop-wiki-snapshot.xml.meta.json` records exactly one release
(2026-10-01, sha256 `68d69ec06e92…`), and that meta file is itself untracked because `data/` is in
`.gitignore:5`.

### 3.3 S2: The golden-span claim: corroborated as far as local data allows, half unverifiable

`tests/unit/test_golden_spans.py:17-22` states that one of 24 triples was dropped because its quote
"is not present anywhere in today's copy of PMC13215964", the paper in question making no mention
of MHC-I.
What was verified locally:

- The fixture holds **23** triples, consistent with one dropped from 24.
- **All 23 spans are exact** against their own carried paragraph text, and `char_end - char_start`
  equals `len(expected_quote)` for every one.
- **No triple names PMC13215964** and no triple quotes MHC.
- The dropped evidence exists in the archived runs: `test_runs/KER972_r3_record.json` holds two
  statements whose spans are `PMC13215964 [921:1002]` ("Separately, we found that AhR-mediated
  regulation of MHC-I is independent of ARNT") and `PMC13215964 [266:432]` ("AHR regulates MHC class
  I gene expression … but independent of its association with ARNT"). The paper was read: the same
  record's progress log reads `PMC13215964: 58 paragraph(s) read → 3/4 statement(s) grounded`.
- **PMC13215964 is not in the live JATS cache** (962 papers, no row). The cache has no eviction, so
  the paper was read in a run whose fetch predates the cache's current contents, or was read through
  a path that did not cache it.

Conclusion: the project's clearest documented instance of grounding rot is supported by its own
archive, and the half of the claim that concerns today's PMC copy **cannot be checked from local
data and was not checked here**. The claim no longer needs that status: §3.1 supplies 14 instances of
the same failure mode that are fully verifiable offline.

### 3.4 S1: The fixture directory the grounding regression gate depends on is not in the repository

`git status --short tests/fixtures/` returns `?? tests/fixtures/`. The whole directory is untracked,
and it is **not** excluded by `.gitignore`: it was created and never added.

| File | Tracked | What depends on it |
|---|---|---|
| `tests/fixtures/golden_spans/spans.json` | **UNTRACKED** | `test_golden_spans.py` loads it at **module import** (`GOLDEN = _load()`, :39) |
| `tests/fixtures/sentence_boundaries.txt` / `.expected.txt` | **UNTRACKED** | the segmenter's abbreviation guard (`span_canonical.py:51-53`) |
| `tests/fixtures/reference_run/ker302_reference_diff.json` | **UNTRACKED** | `scripts/reference_run.py` |
| `tests/fixtures/aop/two_ker_aop.xml` | **ABSENT** (directory empty) | 52 tests across three AOP modules |
| `tests/fixtures/aop/missing_adjacency_aop.xml` | **ABSENT** | `test_a_missing_adjacency_raises_a_named_error` |

On a clean checkout of `ba415d1`, `test_golden_spans.py` fails at collection. The one gate that
exists against span rot does not exist in the repository.

### 3.5 S1: 86 of 571 spans in the largest stored evaluation cannot be reproduced, and that record is the one the figures were drawn from

Evaluation `869537cb` (KER 302 v11) is the richest record in the store, the one with 571 statements
and 16 topic results, and the one whose exports were generated for §4. 15.1% of its spans no longer
resolve. It is also one of only three records carrying a corpus digest, so it is the best-instrumented
record in the store and still cannot be reproduced.

### 3.6 S1: 55 of 920 tests do not run, including every test of the AOP export and the lossy manifest

`pytest tests/unit -q`: 865 passed, 2 failed, 53 errors. Every one of the 55 traces to the two absent
fixtures in §3.4:

```
tests/unit/test_aop_authoring.py:51  AopWikiSnapshot(FIXTURES / "two_ker_aop.xml")
  FileNotFoundError: /home/ladeira/Ponder/tests/fixtures/aop/two_ker_aop.xml
tests/unit/test_aop_layer.py:351     AopWikiSnapshot(FIXTURES / "missing_adjacency_aop.xml")
  FileNotFoundError: /home/ladeira/Ponder/tests/fixtures/aop/missing_adjacency_aop.xml
```

The casualties inside this lane's scope:

- `test_aop_authoring.py::test_the_lossy_manifest_declares_what_cannot_round_trip`: **errors**. The
  only test of the lossy-field manifest does not run.
- `test_aop_layer.py::test_each_relationship_exports_its_own_adjacency` and
  `::test_an_unassessed_relationship_exports_not_specified_and_is_listed`: **error**. These are
  A-04's acceptance clauses. The roadmap's 2026-12-01 status says A-04 was "validated against
  `schema/aop-wiki.xsd` in two tests"; in today's tree those two tests cannot execute.
- `tests/unit/test_aop_layer.py` and `test_aop_cancellation.py` are the only modules that reference
  `build_aop_xml` / `validate_aop_xml`, so **no executable test covers the AOP XML export**.

The second failure is outside this lane and is recorded here for whoever owns it:
`test_llm_concurrency.py::test_gated_generate_passes_through_and_counts_tokens` fails at
`tests/unit/test_llm_concurrency.py:261` with `AssertionError: assert 0 >= 200`, so the gated
generate call counted zero tokens where the test expects at least 200. It is unrelated to the
fixture gap.

### 3.7 S2: The committed result files are unchanged: no generator, no fingerprint, no derivation (D-02 confirmed)

All five remain untracked, with no provenance column and no meta sidecar, and `scripts/build_census.py`
does not exist:

```
aop_full_assessment.csv              UNTRACKED   aop_id,title,oecd_status,n_kers,n_full_lenient,n_full_strict
ker_assessment_census.csv            UNTRACKED   ker_id,n_aops,woe_rating_best,qu_rating_best,bp_len,…
ker_topic_completeness.csv           UNTRACKED   topic,n_any,pct_any,n_substantive,…
ker_topic_completeness_per_ker.csv   UNTRACKED   ker_id,KER description (chars),…
evidence_binding_metrics.json        UNTRACKED   (names one evaluation_id, no snapshot, no fingerprint)
*.meta.json                          none
```

`test_runs/` holds 78 files (26 run triples) and `git ls-files test_runs` returns 0. No README, no
manifest, no licence, no identifier (D-05 confirmed).

### 3.8 S2: Human validations: attribution is not merely absent, it is already destroyed

`user_validations` has 556 rows (236 accepted, 291 rejected, 29 pending) keyed to `user_session`
(`db.py:55-63`), with no `user_id`. Measured on the live copy:

- **2** distinct `user_session` values carry all 556 decisions.
- **0** of them resolve to a row in `sessions`.

So 100% of the human validation history is already unattributable to a person, and the join that
would have recovered it is gone (`accounts.py:361` deletes sessions with the user). The claim that
human validation is required is intact; the claim that a named person made any particular decision
cannot be supported for a single row. D-06 is not a forward-looking risk, it is a realised loss.

### 3.9 S2: The JATS cache is 93% of the stored content, measured (D-04's unverified figure resolved)

D-04 states "I did not open the live database to measure the cache's actual share of the 396 MB".
Measured:

| Column | Characters | MB | Share of stored content |
|---|---|---|---|
| `pmcid_cache.jats_xml` | 184,594,867 | 184.6 | **93.0%** |
| `evaluations.payload` | 11,008,193 | 11.0 | 5.5% |
| `grounded_statements.payload` | 2,200,152 | 2.2 | 1.1% |
| `statement_bank.payload` | 536,447 | 0.5 | 0.3% |
| `aop_evaluations.payload` | 158,169 | 0.2 | 0.1% |
| total | 198,497,828 | 198.5 | |

The irreplaceable material is 11.0 MB. Every backup, copy and transfer of it currently carries 184.6 MB
of fully re-fetchable cache, in the same file, with no `DELETE`, `VACUUM` or `CHECKPOINT` against
`pmcid_cache` anywhere in `backend/` or `scripts/`. The 413.4 MB file size against 198.5 MB of
character content is the usual DuckDB block overhead plus the deleted pre-migration `pmcid_cache`
rebuilt by `_m002` (`db.py:351-363`), which was never vacuumed.

### 3.10 S1: No export carries the three values that decide whether a span can be reproduced

Measured against the nine generated exports, and confirmed by grep across `backend/synthesis/` and
`backend/api/app.py`:

| Value | Markdown report | **Formatted HTML (PDF)** | AOP-Wiki page | KER XML | AOP exports |
|---|---|---|---|---|---|
| App version, commit, dirty flag | **yes** (`report.py:232-275`) | **no** | **yes** (`aopwiki_page.py:355-394`) | no | no |
| Provider, models, preset, caps, feature flags | yes | no | yes | no | no |
| AOP-Wiki snapshot | yes | yes (label only) | yes | yes (`@snapshot`) | yes |
| Evaluation id and version | yes | yes | yes | yes | yes |
| `corpus_hash` | **no** | **no** | **no** | **no** | **no** |
| `prompt_bundle_sha` / `prompt_hashes` | **no** | **no** | **no** | **no** | **no** |
| `span_segmenter` (`pysbd 0.3.4`) | **no** | **no** | **no** | **no** | **no** |
| `corpus_digest` (per-paper sha256) | **no** | **no** | **no** | **no** | **no** |
| `grounding_funnel` | **no** | **no** | **no** | **no** | **no** |

Two readings, both actionable. First, **the export a reader will cite is the one with the thinnest
provenance**: `_build_html_report` carries only `APP_VERSIONED`, the snapshot label and a generated
timestamp (`app.py:2462-2463` in the header bar, `:2469` in the print-only header, `:2564` in the
footer), and renders no run-configuration block at all, while the Markdown report and the AOP-Wiki
page both render eight rows of it. The PDF is printed from the HTML.
Second, **no export anywhere carries the corpus hash, the prompt bundle sha or the segmenter version**,
so no exported artefact states which text it read or which rules cut the quotes it prints. Given §3.1,
that is the difference between a citable artefact and an uncheckable one.

`grounding_funnel` reaches only the progress log (`app.py:3688-3690`). The instrument that measures
whether grounding worked does not travel with the artefact grounding produced.

### 3.11 S1: An exported reference list can cite papers the run never retrieved, unmarked, and in one record all of them are

`statement_bank._merge_source_metadata` (`statement_bank.py:174-196`) appends the source evaluation's
article metadata to `record.articles_metadata` so reused citations resolve. `_build_html_report`
builds its reference list as `ordered = list(dict.fromkeys(s.span.pmcid for s in record.statements if
s.span))` (`app.py:2281`) and renders each entry from that metadata with no origin marker. Measured
across the seven stored evaluations that contain bank-reused statements:

| Evaluation | KER | Ver | Refs in export | **Of which never retrieved by this run** | Reused seeds | Unvalidated | Lowest similarity |
|---|---|---|---|---|---|---|---|
| `ce0a3863` | 31 | 1 | 6 | **6 (100%)** | 7 | 0 | 0.456 |
| `5b2be0c2` | 31 | 7 | 10 | **7 (70%)** | 12 | 2 | 0.536 |
| `15c062cd` | 31 | 11 | 16 | **7 (44%)** | 12 | 11 | 0.549 |
| `9ba737a4` | 31 | 10 | 16 | **8 (50%)** | 12 | 11 | 0.549 |
| `7bdd17ce` | 31 | 2 | 13 | 6 (46%) | 7 | 0 | 0.536 |
| `2e35cb14` | 31 | 8 | 40 | 10 (25%) | 12 | 2 | 0.536 |
| `b343d2d8` | 972 | 2 | 28 | 0 | 12 | 12 | 0.659 |

KER 31 version 1 exports an assessment whose **entire reference list is papers reused from KER 302**,
at mechanism similarity 0.456 to 0.524, with nothing in any export saying so. KER 31 version 11 cites
16 papers of which 7 were never retrieved and 11 of its 12 reused seeds were unvalidated at reuse. The
provenance exists on the statement (`origin`, `reused_from_ker_id`, `mechanism_similarity`,
`bank_validation_status`) and in `prisma_counts['bank_reused']`, and is dropped by every renderer.
This is the export-side consequence of V-04 and the roadmap item does not name it.

### 3.12 S2: The formatted report and its PDF can diverge, and nothing pins either

How the PDF is produced: the user opens `GET /evaluation/{id}/report.html`, which calls
`_build_html_report(record)` at request time, and prints it from the browser. Three divergence paths
follow, none of them closed:

1. **Regeneration.** The HTML is built from the stored record on every request, by the current code.
   Two PDFs printed from the same evaluation before and after any change to `_build_html_report`, to
   `prompt_registry.prompts_for_record`, to the rating-override set or to a statement's validation
   status differ, and nothing in either file says which code produced it (§3.10). A printed PDF
   carries no hash of the HTML it came from.
2. **The renderer.** Pagination, widow and orphan handling, table breaking and colour fidelity are the
   browser's. `@page { size: A4; margin: 16mm 14mm }` and `print-color-adjust: exact`
   (`app.py:2410-2418`) are the whole of the control. Two reviewers printing the same URL from
   different browsers get different documents, and a table split across a page break can separate a
   rating from the axis it belongs to.
3. **The preview.** `_build_html_report` is a single 667-line function inside `app.py`
   (:2229-2896) that produces the print artefact, while the interface renders the same record
   through its own React components. Any
   drift between them is drift between what a reviewer reads on screen and what they sign. The
   frontend side is the sibling lane's; the generator side is that there is no shared renderer and no
   test comparing the two.

There is also a defect in the KER bundle: `GET /evaluation/{id}/aopwiki.zip` sets
`Content-Disposition: attachment; filename="sample.zip"` (`app.py:1296-1297`), a placeholder, while the
AOP route names its file `aop_{id}_v{version}.zip` (`aop_routes.py:369-371`). Every KER page bundle a
user downloads arrives as `sample.zip`.

### 3.13 S2: `verify_corpus.py --refetch` has been inoperative since it was written

`scripts/verify_corpus.py:72` calls `epmc.fetch_fulltext(pmcid)`. `EpmcClient` has no such method:
its public full-text accessor is `fetch_fulltext_xml` (`epmc.py:408`). `--refetch` therefore raises
`AttributeError` on every PMCID, which the bare `except Exception` at :73-75 absorbs into the
`missing` list, so the script reports every body as "unverifiable" and exits 1 with no indication
that the fetch path is broken. `tests/unit/test_verify_corpus.py` contains no reference to `refetch`.

The only tool that can detect drift against the live source cannot reach the live source. Separately,
the script defines its own `_sha` (`verify_corpus.py:31-32`) instead of calling
`store.digest.jats_digest`, which is a second definition of the one thing `digest.py` exists to keep
single. They agree today by coincidence of implementation.

### 3.14 S2: Replay pins nothing in production

`EpmcClient.fetch_fulltext_xml(pmcid, *, pinned_sha=None)` and the `ReplayCacheMiss` it raises are
correct and well tested. **`pinned_sha` has no production caller.** Grep across `backend/` and
`scripts/` returns only `tests/unit/test_jats_cache.py:94,107`. The three production callers
(`fulltext.py:94`, `orchestrator.py:155`, `essentiality.py:385`) all call it without a sha, so
`get_cached_jats(pmcid)` returns the newest revision and a replay reads today's text. R-07 built the
mechanism that makes replay sound; nothing uses it. The live cache holds 962 papers and **zero**
PMCIDs with more than one revision, so the pinning path has also never been exercised against real
revision drift.

### 3.15 S2: `corpus_manifest` exists and is empty

Migration 3 created the table on 2026-12-01; it holds **0 rows** against 62 evaluations.
`save_corpus_manifest` is called from exactly two places (`app.py:3576`, `orchestrator.py:182`), both
on the live assessment path, so only a run executed after 2026-12-01 16:45 UTC can populate it, and
none has. Two consequences: the manifest's `jats_sha256` column, which is the one place a per-paper
content address is persisted relationally, is empty for the whole record base; and
`get_corpus_manifest` returns `[]` for every stored evaluation, so nothing downstream can distinguish
"no open-access body" from "the cap stopped first" on any existing record.

### 3.16 S2: A banked statement still carries no source-document version (D-03 confirmed, with measurement)

`PassageSpan` (`models/evaluation.py:27-61`) has eleven fields and none of them is a document digest.
Confirmed against the live payloads: the span keys present across all 2,136 stored spans are exactly
`pmcid, section_xpath, paragraph_index, char_start, char_end, verbatim_quote` plus, on the newer
rows, `model_quote, sentence_start, sentence_end, span_vocabulary, segmenter`. No `jats_sha256`
anywhere, in `grounded_statements` or in the 572 `statement_bank` payloads.

The digest exists on three other surfaces (`FetchResult.body_digests`, `EvaluationRecord.corpus_digest`,
`corpus_manifest.jats_sha256`) and on none of them is it attached to the span whose offsets depend on
it. For a reused statement the host run's `corpus_digest` describes the papers that run fetched, which
do not include the reused paper, so a reused span has no recorded document version on any surface.

Two further measurements bear on reproducibility of the spans themselves:

- **`segmenter` is recorded on 571 of 2,136 spans (26.7%).** 1,565 spans carry no segmenter at all,
  so for three quarters of the stored evidence the boundary rule that cut the span is unknown.
- **`span_vocabulary` is recorded on 763 spans**: 592 `sentence`, 171 `char`, 1,373 absent. The
  sentence vocabulary, which is what removes transcription error, covers 28% of the base.

### 3.17 S2: The bank is 95% unvalidated and the reuse graph is still unqueryable (A-07 confirmed)

`statement_bank`: 572 rows, **542 pending (94.8%)**, 17 accepted, 13 rejected, 127 distinct PMCIDs
(all present in the cache, though "present" means "some revision is present", not the one the span was
cut from). `save_evaluation` banks every originally-grounded statement regardless of status
(`db.py:1008-1011`), so the bank is a pool of unvalidated evidence by construction, and
`gather_bank_evidence` is permitted to draw from it (`include_unvalidated=True` by default).

`grep -rn 'statement_reuse' backend/` returns nothing and no such table exists in the live schema. The
fan-out remains reconstructible only by scanning payload JSON. With the AOP layer now shipping
(`aop_evaluations`, `aop_ker_links`), the pseudo-replication risk A-07 names is live: nothing
intersects per-KER evidence sets, so one statement reused into two relationships of one AOP is counted
twice in any AOP-level roll-up.

### 3.18 S3: `grounding_diagnostics.py` is Gemini-era code, is wired into every run, and writes verbatim passages to `/tmp`

`GroundingDiagnosticsSession` is constructed on every evaluation (`app.py:3627`), logged into from
thirteen call sites in `assessor.py:1780-1930`, and `save()` is called at `app.py:3687`. Its default
output directory is `/tmp/grounding_logs` (`grounding_diagnostics.py:21`) and each file carries
`passage_text[:150]` previews, raw model responses, the full validation trail and
`str(statement_data)[:200]`. The module still has `log_gemini_request` and `log_gemini_response`
(:41-58) for a provider that was removed, uses the deprecated `datetime.utcnow()` throughout, and has
no retention, no size bound and no path configuration from settings. On a deployed multi-user service
this writes copyrighted full-text excerpts and model outputs to a world-readable temporary directory,
without bound, on every run.

### 3.19 S3: `PassageStore` builds spans outside the canonicalisation contract

`PassageStore.retrieve` (`passage_store.py:62-115`) constructs `PassageSpan` directly with no
`segmenter`, no `span_vocabulary`, no `model_quote` and no canonicalisation, and it finds its quote
with its own sentence splitter, `re.split(r"(?<=[.!?])\s+", text)` (:139). That is a second sentence
segmenter in the codebase, with different boundaries from `pysbd`, used on a path that reaches
production (`app.py:3626`, `topic_engine.py:620-635, 887-921`). The spans it makes are verified
against the paragraph (`span_for_quote`, :98) so they are not unsound, but they are not comparable to
canonicalised spans and they do not record what cut them, which is part of why 1,565 stored spans have
no segmenter (§3.16).

### 3.20 S3: The public-statement-code scheme encodes a mutable judgement, and has already been re-issued once

`statement_ids.prefix_for` derives the code's third letter from `study_type`, an LLM classification of
the source paper. Two consequences. A revision of a paper's `study_type` leaves the letter
contradicting the field it was derived from, because the code is assigned once and never recomputed
(`db.py:1164-1181`). And `db.normalise_public_id_prefixes` (:1227-1291) exists precisely because codes
were rewritten in place after a case change, merging two allocator rows and issuing `UPDATE … SET
public_id=?` over `grounded_statements` and `statement_bank`. That is a careful implementation of a
rename the module's own docstring says cannot happen ("a code is handed out once and never
re-issued"). `statement_id_seq` holds 48 prefixes. The scheme is sound; the documentation overstates
its immutability, which matters because the codes are the identity a reviewer cites.

### 3.21 S3: PRISMA accounting is correct but almost entirely unversioned, and the bank inflow is not a stage

`check_flow` over all 62 records reports **0 inconsistencies**, which is a real result for
`prisma_compat`. But `prisma_schema_version` is present on **3 of 62** records, and
`_assert_prisma_flow` only fires when the record's version equals the current one
(`db.py:381-397`), so the fatal write-time check is inactive for the whole historical base and the
advisory read-time warning is the only guard. 22 of 62 records carry no PRISMA counts at all.

`bank_reused` is written directly by `statement_bank.py:102-103` and is not a member of
`CANONICAL_FLOW` (`prisma_compat.py:34-41`), so reused evidence enters `with_statement` without
passing through `identified`, and `check_flow` cannot see it. `populate_prisma_counts`
(`synthesis/prisma.py:10-38`) does not mention it, which is R-22's remaining clause.

### 3.22 S3: Export asymmetries between the KER and AOP layers

Generated and inspected (§4.2):

| | KER bundle | AOP bundle |
|---|---|---|
| ZIP contents | `AOP-Wiki.htm` + 3 CSS/logo assets | `AOP-Wiki.htm` + assets + **`aop_17_v1.xml`** + **`aop_17_v1_report.md`** |
| Declared lossy fields | **none** | `<lossy-fields>` element, when the manifest is non-empty |
| Provenance note in the export | none | `<provenance>` naming AOP-Wiki or the authoring user (`aop_page.py:136-146`) |
| Download filename | `sample.zip` | `aop_17_v1.zip` |
| Fields the XSD cannot hold | undeclared | declared, for identity only (§3.23) |

The KER layer is the one a reviewer uses most, and it is the weaker of the two on every row.

### 3.23 S2: The AOP export's lossy-field manifest is identity-scoped and prints a false reassurance when empty

`benchmark/eligibility.py::lossy_field_manifest` declares only identity losses: user-authored AOP ids,
user-defined key-event ids, authored relationship ids, `aops_referencing`, benchmark eligibility. It
says nothing about assessment content. Measured on the only stored AOP record (AOP 17, read from the
snapshot, no user-authored content):

```
lossy_field_manifest(record) -> 0 rows
lossy_fields_html(record)    -> "Every field of this AOP maps onto an AOP-Wiki element;
                                 nothing is dropped or derived by this export."
```

That sentence (`aop_page.py:514-516`) is false. The generated `aop_export_xml.xml` carries the whole
assessment in `<vendor-specific>` (`aop-evaluation-metadata`, `benchmark-eligibility`,
`biological-levels`, `relationship-links`, `key-event-essentiality`, `aop-topic-results`), which
AOP-Wiki would not read, and emits `point-of-contact` and `authors` as "Not transferred by this
export". Nothing in the manifest says so, because the manifest is not about content. A reader who
takes the sentence at face value will believe an import reproduces the assessment.

### 3.24 S2: H-10, H-11 and H-20 are unchanged in today's tree

Re-verified against the 2026-12-01 working tree, not the 2026-10-30 status lines:

- `xml_builder._build_applicability` (:151-202) emits `<sex>` rows from the topic and `<taxonomy>`
  rows from `struct.taxonomy` only. The string `life-stage` does not occur in the file (H-10).
- `build_ker_xml` (:88-94) goes applicability → references with nothing between;
  `evidence-supporting-taxonomic-applicability` does not occur in the file, although
  `xsd_types.py:158,189` carries the field and `ingestion/aopwiki.py:405,461` populates it (H-11).
- `struct.sex` and `struct.life_stage` are never read by the export, so an ingested author's declared
  rows are dropped (H-20).
- `_build_applicability` returns early when there are neither sex rows nor structural taxonomy, so the
  whole `<applicability>` element is **silently omitted** instead of being emitted empty or declared
  absent. The generated KER export happened to carry 2 `<sex>` and 2 `<taxonomy>` entries; a record
  without them produces a document a reader cannot distinguish from one whose applicability was never
  assessed.
- `tests/unit/test_xml_roundtrip.py`, `docs/XSD_MAPPING.md` and `ROUNDTRIP_FIELDS` do not exist
  (H-12). `test_xml_builder.py` validates and never re-parses.

### 3.25 S3: Minor defects with locators

- `backend/assessment/evidence_anchors.py:35`: `from dataclasses import dataclass, field, field`;
  `field` is imported twice.
- `backend/assessment/evidence_anchors.py:88-95`: the docstring for `level` has been displaced; the
  `#:` comment describing `rejected_statement_ids` sits inside it, so the `level` field is
  undocumented and the comment documents the wrong attribute.
- `datetime.utcnow()`, deprecated since Python 3.12, at nine sites:
  `grounding_diagnostics.py:33,45,54,64,74,86,102,115` and, more consequentially,
  `models/evaluation.py:1003-1004`, where `created_at` and `last_recomputed_at` default to a
  **naive** UTC datetime on every `EvaluationRecord`. Every stored record's timestamps are therefore
  timezone-naive while the DuckDB columns are `TIMESTAMPTZ`, and the deprecation warning fires
  throughout the test run.

---

## 4. The exports, generated and measured

### 4.1 What was generated

All nine exports were produced from the stored record base with **no network call and no provider
call**. Subject: evaluation `869537cb-d309-47dc-b55c-6b0304a945f5` (KER 302, version 11, 571
statements, 16 topic results) for the KER layer, and AOP evaluation `08667923` (AOP 17, version 1, 11
relationships, 0 assessed) for the AOP layer.

| Export | Bytes | XSD |
|---|---|---|
| `ker_report_md.md` | 171,003 | n/a |
| `ker_report_html.html` | 201,409 | n/a |
| `ker_aopwiki_page_html.html` | 337,269 | n/a |
| `ker_aopwiki_page_zip.zip` | 73,030 | n/a |
| `ker_export_xml.xml` | 679,569 | **clean** |
| `aop_report_md.md` | 6,496 | n/a |
| `aop_page_html.html` | 203,057 | n/a |
| `aop_page_zip.zip` | 45,233 | n/a |
| `aop_export_xml.xml` | 16,708 | **clean** |

Structure of the KER XML: `<data>` → `key-event-relationship` (title, description,
weight-of-evidence, known-modulating-factors, quantitative-understanding, applicability, references,
source) + `vendor-specific` (evaluation-metadata, tailored-bh-assessment, topic-results,
grounded-statements with 571 `<statement>` and 571 `<span>`).

### 4.2 Per-export field carriage

| Export | Generator | Trigger | Fields carried | Fields dropped | Round trip | Provenance travels | Failure behaviour |
|---|---|---|---|---|---|---|---|
| KER Markdown | `report.py::render_report` | `GET …/report` | every topic narrative, ratings, tables, references, **run configuration (8 rows)**, reproducibility figures | corpus digest, prompt bundle sha, segmenter, funnel, span offsets, bank origin | no parser exists | app version, commit+dirty, provider, models, preset, caps, flags, snapshot | renders with "not recorded" when the fingerprint is absent |
| **KER formatted HTML (the PDF)** | `app.py::_build_html_report` | `GET …/report.html` | ratings, narratives, uncertainties, per-topic sections, references, PRISMA counts, filters, prompt table, overrides, rejected statements | **the entire run configuration**, corpus digest, prompt bundle sha, segmenter, funnel, bank origin, span offsets | no | **app version + snapshot label + timestamp only** | `try/except` around the prompt registry (:2340); otherwise a render error is a 500 |
| KER AOP-Wiki page HTML | `aopwiki_page.py` | `GET …/aopwiki.html` | AOP-Wiki section layout, ratings, narratives, references, **run configuration (8 rows)** | same as Markdown | no | as Markdown | `""` when no fingerprint |
| KER page ZIP | `…::build_aopwiki_page_zip` | `GET …/aopwiki.zip` | the HTML + bootstrap/application CSS + logo | **the XML and the Markdown report are not included** | no | as the HTML | filename hard-coded `sample.zip` |
| KER AOP-Wiki XML | `xml_builder.py::build_ker_xml` | `GET …/xml` | KER prose fields, QU, sex and taxonomy applicability, references; vendor-specific: evaluation id/ker/version/snapshot/created-at, per-axis ratings + narratives + statement ids, all topic results with table rows as JSON, all statements with claim and span | `<life-stage>`, §3D-iv, ingested `struct.sex`/`life_stage`, NCBI taxon ids, and on every statement: `public_id`, `study_type`, `selected_for_rating`, `selection_rank`, `reused_from_*`, `bank_validation_status`, `mechanism_similarity`, `corroboration_count`, `scope_verdict`; on every span: `paragraph_index`, `model_quote`, `sentence_*`, `span_vocabulary`, `segmenter` | **validated, never re-parsed** | evaluation id, ker, version, snapshot, created-at. No fingerprint, no digest | `validate_xml` returns a list of errors; `export_to_file` **writes the file anyway** and logs a warning (:335-346) |
| KER graph JSON | inline `networkx` (app.py:2683) | `GET …/graph` | two nodes, one edge, labels | everything else | no | none | 404 only |
| AOP Markdown / HTML | `aop_page.py` | `GET /aop/{id}/report` | events table, essentiality table, per-topic sections, lossy-field table, provenance note, snapshot | **no run configuration at all**, no commit, no models, no caps | no | snapshot + provenance sentence | 422 on an unknown format |
| AOP page ZIP | `…::build_aop_page_zip` | `GET /aop/{id}/aopwiki.zip` | HTML + assets + **the XML + the Markdown report** | as above | no | as above | named `aop_{id}_v{ver}.zip` |
| AOP AOP-Wiki XML | `aop_page.py::build_aop_xml` | inside the ZIP | full `<aop>` with all three mandatory `relationship` children, `point-of-contact`/`authors` as "Not transferred by this export", UUID5-derived GUIDs; vendor-specific: eligibility, biological levels, relationship links, essentiality, topic results, `<lossy-fields>` when non-empty | assessment content is vendor-specific only and is **not declared lossy** (§3.23) | **validated, never re-parsed** | aop evaluation id, aop id, version, snapshot, origin, provenance note | `validate_aop_xml` returns errors; the tests that would assert this do not run (§3.6) |

---

## 5. Status calls on the roadmap items in this lane

| Item | Roadmap says | This audit | Basis |
|---|---|---|---|
| **R-16** Corroboration metadata on `GroundedStatement` | ✅ done (2026-12-01) | ✅ **done** | `models/evaluation.py:123-130` both fields with `ge=1`; merged at `assessor.py:2055`; 3 tests in `test_models.py:110-152` pass. Advisory-only claim holds: no verdict code reads it |
| **V-04** Carry bank provenance into the rating call | 🔲 open | 🔲 **open, and wider than filed** | `verdict_engine.py:349-362` still emits `{id, claim, pmcid, quote, cite, study_type}`; :381 `n_sources` has no bank exclusion. New: the omission also reaches **every export** (§3.11), where up to 100% of a reference list is bank-only and unmarked |
| **D-03** A banked statement carries no source-document version | 🔲 open | 🔲 **open, measured** | No `jats_sha256` on `PassageSpan` or in any of 2,136 stored spans or 572 bank payloads. Also: `segmenter` on 26.7% of spans, `span_vocabulary` on 35.7% |
| **R-07** Content-address the JATS cache | ✅ done (2026-12-01) | 🟡 **partial** | DDL, migration 2 and the accessors are correct and applied to the live DB (962 rows, 64-char shas, 241/241 digests agree). But `pinned_sha` has **no production caller** (§3.14), so replay still reads the newest revision, and 0 PMCIDs hold a second revision, so the path is untested against real drift |
| **D-01** Schema version and numbered migrations | ✅ done (2026-12-01) | ✅ **done, verified in the live DB** | `schema_meta` holds versions 1-5 with timestamps and descriptions; `register_migration` refuses duplicates; `check_schema_version` runs before the DDL and closes the connection on refusal (`db.py:425-442`); 7 tests in `test_schema_migrations.py` pass |
| **D-02** Committed result files have no generator | 🔲 open | 🔲 **open, unchanged** | All five untracked, no meta sidecar, no `scripts/build_census.py` (§3.7). Worsened: the snapshot meta file they would cite is itself untracked under `data/` |
| **D-04** Cache has no retention policy, stored inline | 🔲 open (P3) | 🔲 **open; the unverified figure is now 93.0%** | §3.9. Recommend raising to P2: the number is larger than the item assumed |
| **D-05** The 20-run study has no archived dataset | 🔲 open | 🔲 **open, unchanged** | 78 files in `test_runs/`, 0 tracked, no README, no manifest, no licence |
| **D-06** Validations attributed to a session | 🔲 open | 🔲 **open, and the loss is realised** | 556 validations, 2 sessions, **0** resolvable against `sessions` (§3.8). Recommend raising to P0: it is unrecoverable and grows with every use |
| **A-07** Bank reuse graph and de-duplication | 🔲 open | 🔲 **open, unchanged** | No `statement_reuse` table in code or in the live schema. 572 bank rows, 94.8% pending |
| **R-31** Persist the screening selection | ⛔ superseded | ⛔ **superseded, confirmed** | `screen_articles_for_relevance` still has no production call site |
| **A-04** AOP XML per-relationship confidence elements | ✅ done (2026-12-01) | 🟡 **partial** | `build_aop_xml` emits all three children and `_rating_for_export` returns "Not Specified"; the generated AOP XML validates clean. But **both acceptance tests error** on an absent fixture (§3.6), so the behaviour is unpinned |
| **A-02** Annex 1 assessment-summary tables | 🔲 open | 🔲 **open, unchanged** | No `backend/synthesis/annex1_table.py`; no Annex 1 fixture |
| **H-10** Life-stage applicability can never be exported | 🔲 open | 🔲 **open, unchanged** | `life-stage` does not occur in `xml_builder.py`; no `XSD_LIFE_STAGE_VALUES` |
| **H-11** §3D-iv evidence-supporting-taxonomic-applicability | 🔲 open | 🔲 **open, unchanged** | The element does not occur in `xml_builder.py` |
| **H-12** Round-trip test and declared lossy manifest | 🔲 open | 🔲 **open; a partial implementation exists at AOP level** | No `test_xml_roundtrip.py`, no `docs/XSD_MAPPING.md`, no `ROUNDTRIP_FIELDS`. But `lossy_field_manifest` + `<lossy-fields>` + `lossy_fields_html` exist for the AOP layer and are the structure to extend (§8.3) |
| **H-20** Ingested author content dropped on export | 🔲 open | 🔲 **open, unchanged** | `_build_applicability` reads `struct.taxonomy` only; `struct.sex` and `struct.life_stage` are never read |

---

## 6. Corrections to the record

1. **R-07 is not done.** The roadmap's 2026-12-01 status says the pinned revision "is what makes
   replay sound and not merely detectable". `pinned_sha` has no production caller:
   `fulltext.py:94`, `orchestrator.py:155` and `essentiality.py:385` all call `fetch_fulltext_xml`
   without one. Call it 🟡 partial with a remaining clause: pass the recorded `corpus_digest` entry as
   `pinned_sha` on the replay path.

2. **A-04's acceptance tests do not execute.** The status says "Validated against
   `schema/aop-wiki.xsd` in two tests". `test_aop_layer.py::test_each_relationship_exports_its_own_adjacency`
   and `::test_an_unassessed_relationship_exports_not_specified_and_is_listed` both **error** at setup
   on `tests/fixtures/aop/two_ker_aop.xml`, which does not exist. The export behaviour itself was
   confirmed here by generating the document; the regression protection does not exist.

3. **D-04's figure is 93.0%, not unknown.** The item states the cache's share of the database was not
   measured. It is 184,594,867 of 198,497,828 stored characters.

4. **D-06 understates the position.** The item says the link from a validation to a person "is
   destroyed" when the user is deleted. It is already destroyed for all 556 stored validations: 0 of
   the 2 session tokens resolve.

5. **D-01's "61 records written before tenancy" is now 62.** `_seed_admin`'s docstring
   (`db.py:457-470`) names 61; `evaluations` holds 62, with 64 rows in `evaluation_projects`.

6. **The verification basis section should name the fixture gap.** The roadmap's "Verification basis,
   and its limits" (lines 148-181) attributes the un-run suite to the project venv's interpreter
   symlinks. The suite runs: 865 of 920 pass. What does not run is 55 tests blocked by two absent
   fixture files, which is a different and more serious fact.

7. **`test_golden_spans.py` is not a committed gate.** The roadmap cites it as the evidence that PMC
   revision drift occurs. The fixture it reads is untracked, so the test cannot run on a clean
   checkout, and `tests/fixtures/` as a whole is untracked while not being gitignored.

8. **`corpus_manifest` is created but unpopulated.** Any item treating R-05's manifest as delivered
   should record that the table holds 0 rows against 62 evaluations and can only be filled by a run
   executed after 2026-12-01 16:45 UTC.

9. **H-12's premise that the manifest must be invented is wrong.** `benchmark/eligibility.py`,
   `aop_page.py:508-521` and `aop_page.py:313-320` already implement a declared lossy-field manifest
   at AOP level. The item should be rewritten as "extend the AOP manifest to the KER layer and to
   assessment content", which is smaller and better specified.

10. **`prisma_counts['bank_reused']` is written but is not a flow stage.** R-22's remaining clause
    says to wire it into `populate_prisma_counts`. It also needs a position in `CANONICAL_FLOW`, or an
    explicit statement that it is an inflow outside the funnel, otherwise `check_flow` will never see
    reused evidence.

---

## 7. What is missing from the roadmap

1. **No item requires an export to carry the run fingerprint.** R-08 put the fingerprint into the
   Markdown report and the AOP-Wiki page. Nothing requires it of the formatted HTML report, which is
   the PDF, and nothing anywhere requires the corpus hash, the prompt bundle sha or the segmenter
   version in any artefact. There is no export provenance standard.
2. **No item addresses the PDF path at all.** The PDF is a browser print of a function in `app.py`
   with no test, no golden file, no pinning and no hash. The roadmap treats "report.html" as a
   rendering concern.
3. **No item covers the reference list of a reused-evidence assessment.** V-04 is scoped to the rating
   call. The exported reference list is a separate, publication-facing surface and it is silent about
   origin.
4. **No item requires test fixtures to be in the repository.** The consequence is 55 non-running
   tests and a regression gate that exists only on one machine.
5. **No item covers `scripts/verify_corpus.py`'s own correctness.** It is cited as the detection
   mechanism in R-07, D-03 and D-04, and its `--refetch` arm has never worked.
6. **No item bounds the grounding-diagnostics output.** An unbounded write of verbatim passages to
   `/tmp` on every run is both a retention and a disclosure question.
7. **No item requires span re-verification as a standing check.** `verify_corpus.py` checks digests;
   nothing checks that the stored quote still lands at the stored offsets, which is the question a
   reader actually has, and which found 89 failures here that a digest check on 59 of 62 records
   could not have found.
8. **No item requires a second `pmcid_cache` revision to exist in a test or a fixture.** The cache's
   whole purpose is to hold two bodies of one paper, and no stored database has ever held one.
9. **No item classifies `grounding_funnel` as export content.** It is the project's own instrument for
   whether grounding worked and it reaches no artefact.
10. **No item covers the silent omission of `<applicability>`** when neither sex nor taxonomy rows
    exist, which produces a document indistinguishable from one where applicability was not assessed.

---

## 8. New items

Identifiers are lane-local (`DX-nn`) and expected to be renumbered centrally.

- **[DX-01] Re-verify every stored span against its source body, as a standing check** · P0 · M
  *Problem:* 89 of 2,136 stored spans (4.2%) no longer reproduce against the body the store holds
  today; 14 of them point at different text in the same paragraph position, and 3 of those sit in an
  evaluation with no `corpus_digest`, so no existing tool can find them. `verify_corpus.py` checks
  digests on the 3 of 62 records that have them; nothing checks the quote itself.
  *Change:* Add `scripts/verify_spans.py <evaluation_id|--all>`: for each stored statement, read the
  cached body (pinned to `span.jats_sha256` once DX-02 lands, else newest), re-chunk with
  `JatsChunker`, and classify the span as `exact` / `offsets_moved` / `quote_absent` /
  `paragraph_absent` / `body_absent`. Print a per-evaluation table and exit non-zero on any class
  other than `exact`. Surface the result on the evaluation payload as
  `span_verification: {checked, exact, failures_by_class, verified_at}` so a report can state it.
  *Accept:* `tests/unit/test_verify_spans.py`: a seeded store with one exact span, one whose cached
  body was replaced by text not containing the quote, and one whose paper is absent, yields exactly
  one row in each class and exit status 1; a store of only exact spans exits 0.

- **[DX-02] Put the document digest on the span** · P0 · S
  *Problem:* D-03, confirmed against the live store: no `jats_sha256` on any of 2,136 spans or 572
  bank payloads. A reused span has no recorded document version on any surface.
  *Change:* Add `jats_sha256: str | None` to `PassageSpan`, populated at grounding time from
  `FetchResult.body_digests[pmcid]`; add the column to `statement_bank` in a numbered migration;
  backfill where the host evaluation's `corpus_digest` holds the paper and leave null otherwise, never
  guessed. Carry it into the XML `<span>` element.
  *Accept:* `tests/unit/test_span_digest.py`: a newly grounded statement's span carries the digest
  `FetchResult` recorded for its PMCID; a bank row written from it carries the same value; a span
  backfilled from a `corpus_digest` is marked `digest_source='backfill'` and one with no resolvable
  digest stays null.

- **[DX-03] Commit the test fixtures and add the two absent AOP fixtures** · P0 · S
  *Problem:* `tests/fixtures/` is untracked and not gitignored; `tests/fixtures/aop/` is empty. 53
  errors and 2 failures of 920 tests, including every test of the AOP XML export and the only test of
  the lossy-field manifest. `test_golden_spans.py` cannot be collected on a clean checkout.
  *Change:* Track `tests/fixtures/` in full; author `two_ker_aop.xml` and `missing_adjacency_aop.xml`
  to the shapes the three AOP test modules require; add a CI step that fails when a path under
  `tests/fixtures/` is untracked.
  *Accept:* `git ls-files tests/fixtures | wc -l` is greater than zero on a clean checkout and
  `pytest tests/unit` reports 0 errors; a deliberately untracked new fixture fails the CI check.

- **[DX-04] An export provenance block, mandatory on every artefact** · P0 · M
  *Problem:* No export carries the corpus hash, the prompt bundle sha or the segmenter version, and
  the formatted HTML report, which is the PDF, carries no run configuration at all. See §9 for the
  standard.
  *Change:* Add `backend/synthesis/provenance_block.py` exposing `provenance_rows(record) ->
  list[tuple[str, str]]` and renderers for Markdown, HTML and XML. Call it from `render_report`,
  `_build_html_report`, `build_aopwiki_page_html`, `build_aop_page_html`, `render_aop_report`, and as
  `<provenance>` inside both vendor-specific blocks. Every field absent renders as "not recorded",
  never as blank.
  *Accept:* `tests/unit/test_export_provenance.py`: the fourteen fields of §9.1 appear in all five
  renderers for a record carrying a full fingerprint; a record with `run_fingerprint=None` renders
  every row as "not recorded" in all five; the test fails if a renderer is added without being
  registered.

- **[DX-05] Mark bank-reused evidence in every export, including the reference list** · P0 · M
  *Problem:* An exported assessment can cite a reference list in which up to 100% of the papers were
  never retrieved by that run (KER 31 v1: 6 of 6), unmarked, at mechanism similarity as low as 0.456
  and with 11 of 12 reused seeds unvalidated.
  *Change:* In every renderer, tag a reference whose PMCID is in no `pmcids_retrieved` as "reused from
  KER x; mechanism similarity s; validation status v"; split the reference list into "retrieved for
  this assessment" and "reused from prior assessments"; add `origin`, `reused-from-ker-id`,
  `mechanism-similarity` and `bank-validation-status` attributes to the XML `<statement>` element; and
  print the `bank_reused` / `bank_reused_validated` counts in the PRISMA block.
  *Accept:* `tests/unit/test_bank_marking.py`: an export built from a record whose statements are all
  bank-reused renders zero references under "retrieved for this assessment" and names the source KER
  for each; the XML carries the four attributes; the same record with `origin='epmc'` throughout
  renders no reuse section at all.

- **[DX-06] Fix `verify_corpus.py --refetch` and give it a test** · P1 · S
  *Problem:* `scripts/verify_corpus.py:72` calls `epmc.fetch_fulltext`, which does not exist, and the
  bare `except Exception` reports every paper as "unverifiable". No test covers the arm.
  *Change:* Call `fetch_fulltext_xml`; narrow the exception to the fetch errors the client actually
  raises and let an `AttributeError` propagate; replace the local `_sha` with
  `store.digest.jats_digest`.
  *Accept:* `tests/unit/test_verify_corpus.py` gains a `--refetch` case with a stub client returning a
  changed body: the script reports CHANGED and exits 1; a stub raising `EpmcUnavailable` reports
  unverifiable; a stub missing the method raises instead of being absorbed.

- **[DX-07] Attribute a validation to a person** · P0 · S
  *Problem:* D-06, realised: 556 validations, 2 session tokens, 0 of them resolvable. Per-rater
  agreement cannot be computed for any stored decision and no rater can be re-contacted.
  *Change:* As D-06 (add `user_id`, populated from the authenticated caller, historic rows left null),
  plus: record in the schema note that validations before migration N are unattributed, and make every
  surface that counts validations state how many are unattributed.
  *Accept:* As D-06, plus a report assertion: an evaluation whose validations are all pre-migration
  renders "556 validations, none attributable to a named person" and not a count presented as
  attributed. **Raise D-06 to P0 and fold this in.**

- **[DX-08] Bound and relocate the grounding-diagnostics output** · P1 · S
  *Problem:* Every run writes verbatim passage previews, raw model responses and the full validation
  trail to `/tmp/grounding_logs`, unbounded, world-readable, with Gemini-era method names and
  `datetime.utcnow()`.
  *Change:* Take the directory from settings with a default inside the data directory; cap the number
  of retained files and the entry count per file; drop `log_gemini_request` / `log_gemini_response`;
  replace `datetime.utcnow()` with `datetime.now(timezone.utc)`; redact passage previews behind a
  setting that is off by default.
  *Accept:* `tests/unit/test_grounding_diagnostics.py`: the session writes to the configured
  directory and nowhere else; with the retention cap at 3 a fourth save leaves exactly 3 files; with
  previews off no entry contains passage text.

- **[DX-09] Pin the replay to the recorded revision** · P1 · S
  *Problem:* `pinned_sha` has no production caller, so a replay reads the newest cached revision and
  `ReplayCacheMiss` can never fire for a drifted body.
  *Change:* Thread an optional `pinned_shas: dict[str, str]` through `fetch_full_texts` and the
  orchestrator, sourced from `record.corpus_digest` when `PONDER_REPLAY` is set, and pass it to
  `fetch_fulltext_xml`. Refuse a replay of a record with no `corpus_digest` instead of running it.
  *Accept:* `tests/unit/test_jats_cache.py` gains an end-to-end clause: a replay of a stored record
  whose paper has two cached revisions reads the recorded one; a replay of a record with no
  `corpus_digest` raises with a message naming the record.

- **[DX-10] A KER-level declared lossy-field manifest, and stop the AOP page claiming nothing is lost**
  · P1 · M
  *Problem:* H-12, plus §3.23: `lossy_field_manifest` returns 0 rows for a snapshot-derived AOP and
  the page then prints "nothing is dropped or derived by this export", which is false because the
  whole assessment sits in `<vendor-specific>`.
  *Change:* Extend the manifest from identity losses to content losses, classify every field of
  `EvaluationRecord`, `TopicResult`, `GroundedStatement` and `PassageSpan` as `round-trip` /
  `vendor-specific-only` / `dropped` / `derived`, emit it as `<lossy-fields>` in the **KER** XML and as
  a table in the KER report and page, and replace the empty-manifest sentence with the
  vendor-specific-only statement. See §9.2 for the design.
  *Accept:* `tests/unit/test_lossy_manifest.py`: every field of the four models appears in the
  classification map, and a field added to any of them without a classification fails the test; the
  AOP page for a snapshot-derived AOP names the vendor-specific-only bucket and never prints
  "nothing is dropped".

- **[DX-11] Round-trip the KER export** · P1 · M (this is H-12's first clause, restated with the
  manifest split out)
  *Change:* `tests/unit/test_xml_roundtrip.py`: build → `validate_xml` → `etree.fromstring` → assert
  every field in `ROUNDTRIP_FIELDS` survives with its value, and assert every field classified
  `dropped` is absent from the AOP-Wiki part of the document while present in the vendor-specific part
  where DX-10 says it should be.
  *Accept:* the round-trip test passes on a fixture record with all sixteen topics populated; adding a
  field to `EvaluationRecord` without classifying it fails.

- **[DX-12] Split the cache out of the evaluation database** · P1 · M (supersedes D-04's "either")
  *Problem:* 93.0% of stored content is a re-fetchable cache sharing a file with 11.0 MB of
  irreplaceable records, with no prune, no vacuum and no checkpoint.
  *Change:* Move `pmcid_cache` to a separate DuckDB file selected by `PONDER_CACHE_DB` (defaulting
  beside the main one), with a numbered migration that copies the rows and drops the table; add
  `scripts/cache_report.py` with per-table byte counts and `--prune-unreferenced --dry-run` keyed on
  `span.jats_sha256` (DX-02) and `corpus_digest`.
  *Accept:* after the migration the evaluation database holds no `pmcid_cache` and every
  `get_cached_jats` still resolves; `cache_report.py --prune-unreferenced --dry-run` on a seeded store
  lists exactly the bodies no span and no `corpus_digest` references and zero others; every stored
  evaluation still passes `verify_spans.py` after a real prune.

- **[DX-13] Name the KER page bundle after the evaluation** · P3 · XS
  *Change:* `app.py:1296-1297` sets `filename="sample.zip"`; emit `ker_{ker_id}_v{version}.zip` as the
  AOP route already does.
  *Accept:* a request to `/evaluation/{id}/aopwiki.zip` returns a `Content-Disposition` naming the KER
  and the version; no test asserts the literal "sample".

- **[DX-14] Include the XML and the report in the KER bundle** · P2 · S
  *Problem:* the AOP ZIP carries the XML and the Markdown report; the KER ZIP carries only HTML and
  CSS, so a user archiving a KER page keeps no machine-readable copy.
  *Change:* Add `ker_{id}_v{ver}.xml`, `ker_{id}_v{ver}_report.md` and a `PROVENANCE.txt` built from
  DX-04 to `build_aopwiki_page_bundle`.
  *Accept:* the ZIP namelist contains the HTML, the assets, the XML, the Markdown report and
  `PROVENANCE.txt`; the XML inside the ZIP is byte-identical to `GET /evaluation/{id}/xml`.

- **[DX-15] Declare an omitted `<applicability>` instead of dropping it** · P2 · XS
  *Problem:* `_build_applicability` returns early when there are no sex rows and no structural
  taxonomy, so the element is absent and a reader cannot distinguish "not assessed" from "assessed and
  empty".
  *Change:* Emit nothing in the AOP-Wiki part (the XSD allows absence) but always add an entry to the
  DX-10 manifest naming applicability as omitted and why.
  *Accept:* a record with no applicability rows exports with no `<applicability>` and a manifest row
  reading "applicability omitted: no sex rows and no structural taxonomy"; `validate_xml` clean.

- **[DX-16] A regenerable census with a meta sidecar** · P1 · M (D-02, restated with the snapshot
  problem included)
  *Change:* As D-02, plus: track `data/aop-wiki-snapshot.xml.meta.json` (or move it out of the
  gitignored `data/`), and have `build_census.py` refuse to run when the snapshot on disk does not
  match the release named in the meta file.
  *Accept:* As D-02, plus: the meta file is tracked, and `build_census.py` exits non-zero with both
  release strings named when they disagree.

- **[DX-17] Record which snapshot a stored evaluation was grounded against** · P2 · S
  *Problem:* 48 of 62 evaluations name a `snapshot_ver` (`b7ae803a7321`, or the literal `stub`) that
  resolves to no release on disk.
  *Change:* Persist the snapshot sha256 and release date on the record, not only a 12-character
  identifier; add a `snapshot_releases(version, release, sha256, downloaded_at)` table written at
  ingestion; have the report state "snapshot not resolvable" when the record's version is absent from
  it.
  *Accept:* a record ingested after the change carries both the release date and the sha256; a legacy
  record whose version is unknown renders "snapshot not resolvable to a release" in every export
  instead of an identifier a reader cannot use.

---

## 9. Designs the deliverable asked for

### 9.1 Export provenance standard

Every artefact Ponder emits must carry, in a block titled **Provenance**, the following fields, with
"not recorded" where a stored record lacks one. The test is a single question: *can a reader, holding
only this file, establish what was read and what rules turned it into these words?*

**Group A, identity of the assessment.** 1. Evaluation public id and UUID. 2. Relationship id and
version. 3. Created-at, and recomputed-at where it differs. 4. Canonical flag.

**Group B, identity of the corpus.** 5. AOP-Wiki snapshot release date **and** sha256, not the
12-character identifier alone (§3.2). 6. `corpus_hash`. 7. The per-paper digest table: PMCID,
`jats_sha256`, paragraph count, fetch time. This is the field whose absence makes the artefact
uncheckable, and it is the one no export currently has.

**Group C, identity of the rules.** 8. Code version, git commit and dirty flag. 9. Provider, every
model by role, preset. 10. Caps and feature flags. 11. `prompt_bundle_sha` and the per-prompt hashes.
12. **`span_segmenter`** (`pysbd 0.3.4`): every offset the document prints depends on it.
13. `quote_window_chars` and the retrieval embedding model.

**Group D, what the grounding did.** 14. The `GroundingFunnel` sentence: proposed, rejected by class,
re-anchored, duplicates, admitted, selected. Plus, once DX-01 lands, the span verification result and
its date, and the bank inflow with the count of references that were reused and not retrieved.

Three rules make it enforceable. **One producer**: a single `provenance_rows(record)` consumed by
every renderer, so a new export cannot omit it and an added field reaches all of them at once.
**Never blank**: an absent value renders "not recorded", because a blank row reads as a value.
**Machine-readable twin**: the same content as `<provenance>` in both vendor-specific blocks and as
`PROVENANCE.txt` in both ZIP bundles, so a bundle is self-describing without parsing the HTML.

For the PDF specifically, two additions: print the provenance block on its own page, not as a footer
line, and print the sha256 of the HTML the PDF was produced from, so a printed document can be matched
to its source.

### 9.2 Declared lossy-field manifest (H-12 / DX-10)

The design the AOP layer already has, generalised from identity to content.

**Four classes.** `round-trip`: the field is written into the AOP-Wiki part and read back with the
same value. `vendor-specific-only`: written only inside `<vendor-specific>`, so it survives a Ponder
round trip and is lost on import into AOP-Wiki. `dropped`: not written anywhere. `derived`: written,
but as a value Ponder computed and not one AOP-Wiki supplied (a UUID5 GUID, a canonicalised sex
term, "Not transferred by this export").

**Total coverage, enforced by the test, not by discipline.** A module-level
`FIELD_CLASSIFICATION: dict[str, tuple[str, str]]` maps every field of `EvaluationRecord`,
`TopicResult`, `GroundedStatement` and `PassageSpan` to `(class, reason)`. The test iterates
`model_fields` of all four and fails on any field absent from the map, so adding a field without
classifying it breaks the build. This is the clause that makes the manifest stay true.

**What the classification will say, from this audit.** `round-trip`: title, description,
weight-of-evidence prose, quantitative-understanding prose, sex applicability (canonical terms only),
taxonomy (snapshot GUIDs only), references. `vendor-specific-only`: per-axis BP / empirical / QU
ratings, every topic narrative and `table_rows`, all grounded statements and their spans,
`n_distinct_sources`, supporting and counter statement ids, the overall WoE. `dropped`: NCBI taxon
ids (the XSD attribute is a GUID), life-stage applicability (H-10), §3D-iv (H-11), ingested
`struct.sex` and `struct.life_stage` (H-20), `grounding_funnel`, `corpus_digest`, `run_fingerprint`,
`prisma_counts`, `rating_overrides`, `degradations`, `pubmed_coverage`, `evidence_confidence`
(withdrawn by D-06), and on every statement `public_id`, `study_type`, `selected_for_rating`,
`selection_rank`, `corroboration_count`, `scope_verdict` and the whole reuse group. `derived`:
UUID5-derived GUIDs, `point-of-contact` and `authors`, canonicalised sex terms, "Not Specified" on an
unassessed relationship.

**Where it is rendered.** As a table in the KER report (both formats) and the KER page, as
`<lossy-fields>` in the KER XML beside the AOP layer's, and in `PROVENANCE.txt`. The empty-manifest
sentence is deleted: a manifest covering content can never legitimately be empty, because the ratings
are always vendor-specific-only.

---

## 10. Strategies, options and recommendations

### 10.1 The grounding provenance gap (DX-01, DX-02, DX-09, DX-12)

| Option | Cost | Gives up | Depends on |
|---|---|---|---|
| **A. Digest on the span, re-verification as a standing check, replay pinned** | S + M + S. One additive model field, one migration, one script, one thread-through | nothing; purely additive | R-07 (landed), and the backfill is partial because 59 of 62 records have no digest |
| B. Freeze the cache and declare it immutable | XS. A comment and a refusal in `cache_jats` | the ability to refresh a paper at all, and it does not repair the 89 spans already broken | nothing |
| C. Re-fetch every paper and re-ground every record | weeks of provider spend | the stored record base as a historical artefact; new runs are new assessments, not repairs | network, budget, and it re-opens every rating |

**Recommended: A.** It is the only option that makes the failure mode *detectable per span*
and not per digest, and §3.1 shows the per-span check finds failures the per-digest check structurally
cannot. B is worth adding on top of A as a default, with refresh behind an explicit flag. C should be
refused: a re-ground is a new assessment, and presenting it as a repair would hide that the old one
cannot be reproduced.

### 10.2 Export provenance (DX-04)

| Option | Cost | Gives up | Depends on |
|---|---|---|---|
| **A. One `provenance_rows(record)` producer, called by all five renderers plus both XML vendor blocks** | M. One new module, five call sites, one test that fails on an unregistered renderer | nothing | DX-02 for the per-paper digest table to be complete |
| B. Add the existing eight-row block to `_build_html_report` only | S. Copy `report.py:232-275` | the corpus hash, the prompt bundle sha and the segmenter stay missing everywhere, which is the part that matters | nothing |
| C. A sidecar `PROVENANCE.txt` in the bundles only | S | the PDF, which is the artefact that gets cited, stays bare | nothing |

**Recommended: A**, with C as a component of it. B closes the most visible gap and none of the
load-bearing ones; a PDF that names the commit but not the corpus is still uncheckable.

### 10.3 Bank-reused evidence in exports (DX-05, with V-04)

| Option | Cost | Gives up | Depends on |
|---|---|---|---|
| **A. Mark it everywhere: split the reference list, tag each statement, count it in PRISMA, exclude bank-only PMCIDs from `n_sources`** | M. Touches five renderers and `verdict_engine._summ` | nothing; the data is already on the statement | V-04's rating-call half, which is S-sized |
| B. Disable bank reuse until it is marked | XS. Flip `BANK_REUSE_ENABLED` | the feature, and the seven stored records that used it stay unmarked and still export | nothing |
| C. Mark it in the interface only | S | the exported artefact, which is the one that gets cited and the one a reviewer signs | nothing |

**Recommended: A**, and it should be sequenced with V-04 as one piece of work, because the same four
fields are dropped at the rating call and at every renderer for the same reason. Until A ships, B is
the honest interim for a public deployment: an assessment whose entire reference list is reused
evidence should not be exportable without saying so.

### 10.4 The lossy manifest and the round trip (DX-10, DX-11)

| Option | Cost | Gives up | Depends on |
|---|---|---|---|
| **A. Extend the AOP manifest to content and to the KER layer, with a test that fails on an unclassified field** | M. The mechanism, the renderers and the XML element all exist | nothing | H-10, H-11, H-20 for three of the rows to read "emitted" instead of "dropped" |
| B. Write `docs/XSD_MAPPING.md` as prose | S | it goes stale on the first added field, which is exactly how the original mapping was lost | nothing |
| C. Round-trip test only, no manifest | S | the declaration; a passing round-trip test over a partial field list is a claim that the export is lossless | nothing |

**Recommended: A**, with the document generated from `FIELD_CLASSIFICATION` so `docs/XSD_MAPPING.md`
exists and cannot drift. Fix the false "nothing is dropped" sentence in the same change: it is a
one-line correction and it currently misleads on the only AOP record in the store.

### 10.5 The cache (DX-12, D-04)

**Recommended: split the file.** 93.0% of stored content being re-fetchable is a backup and transfer
problem today and a disclosure problem once the service is multi-user, because the cache holds
copyrighted full text beside user data. The alternative, keeping it inline with a prune script, leaves
the 11 MB of irreplaceable records inside a 400 MB artefact and makes frequent backup
disproportionately expensive. Sequence it after DX-02, so pruning can be keyed on span digests and not
on PMCIDs.

### 10.6 The PDF (DX-04, §3.12)

| Option | Cost | Gives up | Depends on |
|---|---|---|---|
| **A. Keep the browser print, add the provenance page and the source-HTML sha256, and add a golden-file test over `_build_html_report`** | S + S | byte-identical PDFs across browsers, which is not achievable this way | DX-04 |
| B. Server-side PDF (WeasyPrint or headless Chromium) | M + an operational dependency | nothing, and it gains deterministic pagination and a hashable artefact | a new dependency, and WeasyPrint will not render the current inline-styled HTML without work |
| C. Status quo | zero | any ability to say which code produced a given PDF | nothing |

**Recommended: A now, B before the first external publication.** A is cheap and closes the
accountability gap: a PDF carrying the sha256 of its source HTML plus the full provenance block can be
matched to a run even if its pagination differs from another reviewer's copy. B is the right end
state, because a regulatory deliverable should not depend on which browser printed it, and it should
be scoped as its own item once the provenance block exists to put in it.

### 10.7 Test fixtures (DX-03)

**Recommended: commit them, and gate on it.** 55 non-running tests of 920 is not a backlog item, it
is a false green: the suite currently reports 865 passing and reads as healthy. The AOP XML export,
which this audit confirmed works by generating the document, has no executable regression protection
at all, and the project's one defence against span rot cannot be collected from a clean checkout. The
alternative, re-authoring the fixtures from the snapshot at test time, trades a tracked 50 KB file for
a dependency on a 52 MB gitignored snapshot and should be refused.

### 10.8 Validation attribution (DX-07, D-06)

**Recommended: add `user_id` now and raise D-06 to P0.** The loss is unrecoverable and grows
monotonically: every validation written before the column exists is permanently unattributable, and
556 already are. The alternative, deriving attribution from the session audit trail, is not available
because 0 of the 2 session tokens resolve. Nothing else in this lane has that property, which is why
it outranks several items the roadmap places above it.

---

## 11. The limits of this verification

- **No pipeline run.** The extraction and rating stages were read, not executed. Every statement about
  what the citation guard rejects, what the scope reviewer flags, or how a model responds to the
  retry instruction is a reading of source.
- **The export subject is one record each.** The nine exports were generated from one KER evaluation
  and one AOP evaluation. The AOP record has **0 assessed relationships**, so AOP export behaviour for
  populated ratings was read, not observed. The KER record is the richest in the store, which makes it
  a good stress test and an unrepresentative one.
- **The store was opened read-write on a copy.** `CausalityStore` has no read-only mode, so generating
  the exports ran the DDL, the migration runner (no-op, already at 5) and `_seed_admin` against the
  workspace copy. The live `data/causality.duckdb` was copied and never opened. Schema reads used
  `duckdb.connect(..., read_only=True)` on the copy.
- **The span re-verification is bounded by the cache.** 10 of 251 papers are absent, so 72 spans are
  reported unverifiable and not as passes or failures. The 2,047 exact results are therefore a floor
  on correctness over the verifiable subset and not a statement about the 72.
- **The 25 digest mismatches have two readings** (§3.1), and this audit does not separate them. The 14
  span failures are not subject to that ambiguity.
- **PMC13215964 was not fetched**, so half of the golden-span claim is unverified here (§3.3).
- **Replay was not exercised.** The live cache holds no PMCID with two revisions, so `ReplayCacheMiss`
  under real drift was read in source and in `test_jats_cache.py`, not observed.
- **Not assessed at this depth:** the frontend's own preview rendering and the Console surfaces (a
  sibling lane owns them); AOP-Wiki XSD conformance beyond running `validate_xml` and
  `validate_aop_xml`, which both returned clean (the AOP-Wiki lane owns schema obligations); the
  accounts and rights tables beyond the `user_validations` to `sessions` join; `backend/api/admin.py`;
  `llm_token_ledger.sqlite` and its 4.0 MB WAL; the 26 run triples in `test_runs/` beyond locating the
  dropped golden triple and confirming they are untracked.
- **The byte accounting is of character lengths, not of on-disk pages.** 198.5 MB of character content
  sits in a 413.4 MB file; the 93.0% share is of stored content, and the file-level overhead
  (DuckDB blocks plus the un-vacuumed pre-migration `pmcid_cache`) was not decomposed.
