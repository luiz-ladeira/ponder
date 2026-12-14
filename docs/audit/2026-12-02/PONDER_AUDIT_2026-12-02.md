# Ponder, full-scope audit, 2026-12-02
> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.

**Eleven specialists screened the working tree against the roadmap of 2026-12-01.** The previous
screening, on 2026-10-30, used five specialists and could not execute a single test. This one used
eleven, and nine of them ran the backend suite. That difference is the reason this audit reaches
conclusions the previous one could not, and it is also the reason several statuses recorded five
weeks ago are withdrawn here.

The commissioned scope was wider than the roadmap's own: readiness for deployment as an online web
application; causality evaluation of key event relationships under an appropriate formal framework;
Handbook alignment; AOP-level evaluation; key-event to method quantification mapping; evidence
evaluation; the grounding engine; the LLM framework, prompts and LLM architecture; application
architecture; every export including the formatted PDF with its HTML preview; the Console and all
its features; legal position for the United States and Europe; security; research usage; and policy.
For each area the instruction was to check the roadmap topics, compare, complete, design the
strategies, state what is missing, and give options to correct, develop or implement.

## The documents in this set

| Document | Contents |
|---|---|
| **This file** | The audit: convergent findings, a scope-by-scope assessment of all sixteen areas, the roadmap comparison, the item delta and the recommended sequence |
| `HANDBOOK_ALIGNMENT.md` | Standalone. Per-section alignment against the OECD AOP Developers' Handbook, with the first machine-diff of every descriptor constant against two editions |
| `CAUSALITY_FRAMEWORK.md` | Standalone. What causal claim Ponder makes, which formal frameworks are applicable, and the recommended design |
| `LEGAL_US_EU.md` | Standalone. Obligation-by-obligation position for both jurisdictions, with applicability triggers |
| `DEPLOYMENT_SECURITY.md` | Standalone. Security exposures ranked by exploitability, and the pre-launch checklist |
| `lane_*.md` (seven files) | The per-lane evidence base: architecture, LLM framework, interface, AOP layer, statistics, visualisation, data and exports, research usage |

Every finding in this file is carried from a lane report, which holds the locator and the reasoning.
Where this file states something the lanes did not, it is marked as a central finding and carries
its own locator.

## 1. Verification basis, and its limits

This governs how much weight each statement carries, so it is stated and not implied.

**What was executed.** The backend unit suite ran, for the first time in this project's audit record.
The project's own virtualenv remains unusable (its interpreter symlinks outside the granted paths),
but `.venv-agent` and purpose-built environments resolve, and nine lanes independently ran the suite.
The results agree: **920 collected, 865 passed, 2 failed, 53 errors**, between 135 and 334 seconds.
Also executed across the lanes: `ruff` over the backend (111 findings on the default rule set, 281 on
a wider one, including one invalid-syntax and four undefined names); a `compile()` sweep of all 84
backend modules on Python 3.11; `tsc --noEmit` on the frontend (exit 2, 27 errors); a Vite production
build (803,293 bytes in one chunk); a front-end test run against a runner built for this audit (41 of
99 cases run, 5 of 10 files uncollectable); `npm audit` on the committed lockfile (10 advisories, 8
high); a three-version DuckDB concurrency experiment and a second-process file-lock test; a read of a
copy of the live 413 MB database with its write-ahead log (18 tables, schema version 5, 62
evaluations); re-chunking of 241 cached JATS bodies and re-verification of all 2,136 stored spans;
nine exports generated from stored data with both XML documents validated; colorimetric simulation of
all five weight-of-evidence palettes; a Monte Carlo sample-size study against marginals parsed from
the AOP-Wiki snapshot; and a live reproduction of three defects.

**What was not.** No pipeline run, no model-provider call, no Europe PMC or AOP-Wiki network call, no
money spent. No load test against a running instance. No browser and no headless renderer, so no
visual finding rests on a screenshot and no figure was checked for page fit. No instance was started
and no request was sent, so no security finding is a demonstrated exploit. `.env` is masked in this
environment as a character device, so whether `PONDER_AUTH` is enabled and whether
`PONDER_ADMIN_PASSWORD` is set are unknown and are the first two items on the pre-launch checklist.

**Substitutions that affect the numbers.** `sentence-transformers` is not installable here and is
hard-imported at `backend/retrieval/passage_store.py:15`, so every lane that ran the suite stubbed it
with a module whose constructor raises. Nothing in the embedding or hybrid-ranking path is therefore
covered by the 865 passes. The suite ran under Python 3.12 and not the declared 3.11 floor, for the
reason given in finding 2 below. One lane ran `irrCAC` substitutes implemented by hand because the
package would not install, and flags its agreement coefficients for re-checking before external
publication.

**The deeper limit, and it is the important one.** The roadmap's statuses dated 2026-12-01 are
written as implemented. The newest row in the live `evaluations` table is dated **2026-10-26**, five
weeks older than the working tree, `corpus_manifest` holds **0 rows** against 62 evaluations, and
`retrieval_specs` is empty on all 62 records. No stored assessment was produced by the pipeline the
project now ships. Every statement anyone makes about what a current Ponder run produces, in this
audit and in the roadmap alike, is a reading of code and not an observation of output.

## 2. Ten convergent findings

These are the findings that more than one lane reached independently, listed in the order in which
they should be acted on. Convergence matters here: each of these was found by specialists who could
not see each other's work, from different directions, in a codebase of 52,000 lines.

### 2.1 The test fixtures were never committed, so 54 tests cannot run for anyone

Found independently by **nine of eleven lanes**. `tests/fixtures/` is untracked in git and is not
gitignored; `tests/fixtures/aop/` is a committed empty directory. Fifty-three errors and one of the
two failures trace to two absent files, `two_ker_aop.xml` and `missing_adjacency_aop.xml`, raised at
`backend/ingestion/aopwiki.py:138`. `tests/unit/test_golden_spans.py` cannot even be collected on a
clean checkout, because it loads `tests/fixtures/golden_spans/spans.json` at module import.

The consequence is not that some tests are red. It is that **the acceptance evidence for the whole
2026-12-01 implementation pass does not exist**: `A-01`'s structural essentiality test, both of
`A-04`'s adjacency export tests, `A-05`'s end-to-end run, `A-09`, `H-12`'s only lossy-field-manifest
test, `P-09`'s authoring routes and the invariant that a relationship assessed inside an AOP remains
an ordinary evaluation are all in the unexecutable set. Twenty-two of `test_aop_layer.py`'s 34 tests
cannot run. The roadmap records "Backend 917 passed / 1 skipped / 0 failed on the merged tree"; the
measurement is 865 passed, 2 failed, 53 errors.

Committing two files is the smallest change in this audit with the largest effect on what the roadmap
is entitled to claim. Until it is made, every status of `done` in topic 9 is a reading of code.

### 2.2 The code does not import on the Python version the project declares

Found independently by **seven lanes**, and reproduced on both interpreters.
`backend/assessment/prompts.py:1032-1033` uses a backslash escape inside a nested f-string
expression, which is PEP 701 syntax available from Python 3.12. `pyproject.toml:13` declares
`requires-python = ">=3.11"` and `[tool.ruff] target-version = "py311"`. Eighty-three of 84 backend
modules compile on 3.11; that one does not, and because `verdict_engine.py:70` reaches it, an
installation honouring the declared minimum cannot import the assessment package at all. One lane
measured the effect precisely: 102 of 107 tests attempted in the three authorisation modules errored
at import for this single reason.

This is a one-line fix and a one-line CI matrix entry. It is listed second only because 2.1 unblocks
more tests.

### 2.3 An endpoint returns the caller's provider API key, and three job routes have no owner check

Found by the security lane and confirmed independently by the architecture lane; verified a third
time centrally for this document. `backend/api/app.py:635` writes the caller's effective provider key
into the in-process job dictionary. `backend/api/app.py:880-884` is `@app.get("/jobs/{job_id}")`,
whose entire body is `return _jobs[job_id]`, with no filtering and no redaction anywhere between the
two. `backend/api/policy.py:65-67` classifies all three job routes as `signed_in`, which the policy
module's own docstring defines as the class that is deliberately not project-scoped, and none of the
three handlers checks who started the job. `POST /jobs/{job_id}/cancel` therefore lets any signed-in
user cancel any other user's credit-spending run, and `GET /jobs/{job_id}/stream` lets them read
another account's progress log while destructively clearing it at `app.py:864`, starving the owner's
own stream.

Two things make this worse than an ordinary defect. The roadmap asserts the opposite twice, under
`P-10` and in Part II item 8: "no endpoint returns a key to the browser, that was checked and holds,
so the entire exposure is at rest." And the owner had already recorded "strip api_key from the job
payload" as a launch blocker in `notes.md` block A, so the roadmap lost a finding its own author had
made. The ownership information needed to fix it is already in the structure: `app.py:638` sets
`project_id` on the same dictionary.

### 2.4 The front-end test runner was never committed, and CI has been red since the test files landed

Found by three lanes. The roadmap records that `vitest` 2.1.9 with `jsdom` and testing-library are
configured in `frontend/vitest.config.ts` with `src/test/setup.ts` and wired into CI, delivering 41
tests. None of that is in the tree: there is no `vitest.config.ts`, `frontend/package.json` declares
none of the four packages, parsing the lockfile returns zero declared-but-absent entries, and
`ci.yml` has no test step. Eleven test files and `src/test/setup.ts` do exist, carrying 99 cases that
nothing can run. This also **falsifies `R-50`**, which asks to reconcile a lockfile against a test
runner the `package.json` does not declare: as written the item has nothing to fix, and `P-16` is
correspondingly fully open.

Meanwhile `npm run typecheck` exits 2 with 27 errors and `npm run build` fails at the same `tsc`
stage, producing no bundle. Both run in `ci.yml:26-31`. **CI has not passed since the test files were
added.** The 27 errors are all in test files and `src/test/setup.ts`, with zero in application
source, which is why the failure went unnoticed.

### 2.5 The 2026-12-01 statuses have never been exercised by a run

Found by three lanes from three directions, and it conditions everything else in the roadmap.
`corpus_manifest` was created by migration 3 on 2026-12-01 and holds 0 rows against 62 evaluations.
`retrieval_specs` is empty on all 62 stored records. `corpus_digest` is present on 3 of 62. The newest
stored evaluation predates the implementation pass by five weeks. `R-05` is recorded as done and its
central artefact is an empty table.

### 2.6 Grounding has measurably rotted, and the detection mechanism cannot see it

The data lane re-verified **all 2,136 stored spans** against the bodies the cache holds today, using
the production chunker and the pinned segmenter. 2,047 (95.8%) reproduce exactly, which is a strong
result for the canonicalisation design. Of the 89 that do not, **14 now point at entirely different
text at the same paragraph position**, 72 belong to papers absent from the cache, and 3 sit in an
evaluation carrying no digest. For every one of the 14, the recorded `corpus_digest` differs from the
digest of the body now held, so detection worked where a digest existed and the original bytes are
gone.

The detection layer is structurally thin: `pinned_sha` has **no production caller**, so a replay run
reads the newest cached revision; `scripts/verify_corpus.py:72` calls `epmc.fetch_fulltext`, a method
`EpmcClient` does not have, so its `--refetch` arm has never worked and reports every paper as
unverifiable through a bare `except`; and the live cache holds 962 papers with zero second revisions,
so the path has never met real drift. This corrects `R-07` in a specific way: the cache **is** keyed
by digest at `db.py:77-83`, so the roadmap's stated reason for replay being unsound is wrong, but
replay is unsound anyway, for the smaller and more easily fixed reason that nothing passes the pin.

### 2.7 Human curation is recorded against a constant, and 556 decisions are already unattributable

Found by two lanes. The interface posts `user_session: 'ui-user'` on statement validation and on
human rating overrides (`EvaluationPanel.tsx:282, :348`; `EvidencePanel.tsx:177`) and `'anonymous'`
from the statement bank (`StatementsDatabasePanel.tsx:164`); the backend stores it verbatim
(`app.py:2782, :2810, :3036`); and the review surface prints it back as "Overridden to <rating> by
ui-user" (`EvaluationPanel.tsx:976`), all while the authenticated caller sits unused on the request.
In the live database, all **556** human validations key to `user_session`, only **2** distinct tokens
carry every decision, and **0** of them resolve against the `sessions` table. The loss is already
total and it grows with every use. `D-06` is scoped to the database column alone, so fixing it as
written yields a populated column of `ui-user`.

This matters beyond provenance, because human validation is the product's central claim about itself.

### 2.8 Nothing measures anything

Found by the LLM, statistics and toxicology lanes. There is no eval set, no scored task, no judge
calibrated against human labels and no regression suite over model output, so every prompt or model
change in the roadmap is decided on argument. What exists in its place is worse than nothing in two
places. The documented stability harness is a unit test that drives a deterministic fake and asserts
agreement equals 1.0, still at `test_verdict_engine.py:419-428` and passing. And the reproducibility
sentence printed in **every exported report** (`backend/synthesis/report.py:19-26`, rendered at
`:607-609`) was measured on a different model at k=1 with no prompt-bundle hash, while the product's
default verdict model now runs at k=3 on the anchoring axis. Recomputed from the 21 archived runs,
its claim that "the set of papers read was identical in every replicate (Jaccard 1.00)" is false: the
papers the rating calls actually read have mean pairwise Jaccard between 0.287 and 0.804. Its "9 of
16 rating calls were unanimous" counts four deterministic matrix outputs as rating calls; excluding
those it is 4 of 8, 95% confidence interval [0.215, 0.785], published with no interval under the
heading "Ratings are stable in practice". Its "73% of statements recurred from the same passage"
reproduces under no definition that could be constructed, and no script in the repository computes
it. No roadmap item owns this sentence.

### 2.9 The store's concurrency contract is a correctness defect, not a pending decision

The architecture lane measured what no previous pass had. One DuckDB connection (`db.py:406`) is
shared by the event loop and every worker thread. Across the range the project declares
(`duckdb>=0.10`) that same code **segfaults on 1.1.3**, serialises at 47.4 s against 18.0 s with a
cursor per thread on the installed 1.5.6, and **refuses seven of eight threads on 2.0.0** with
`ResourceInUseException`. On a 2.x resolution the refusal is caught at `fulltext.py:97` and after
five attempts surfaces to the user as "Source temporarily unavailable: Europe PMC did not respond",
so a database lock is reported as an outage of a third party. This is reachable with a **single
user**, because one assessment fans eight fetches and six gather shards onto that connection. A
second process cannot open the store at all, so `uvicorn --workers 2` fails at startup.

DuckDB is not the problem: a 2 MB record reads in 10 ms, and a single-worker container is the right
target at the present scale. The connection usage is the problem, and it is roughly half a day.

### 2.10 The claim surface has gone stale in the places a reviewer reads

Found by the Handbook and toxicology lanes. `backend/synthesis/report.py:584` tells the reader of
every exported report that the rubric is "the Becker et al. (2015) Table 1 descriptors verbatim",
after `becker_rubric.py` was deleted and the Handbook's own constants were adopted; `report.py:571-572`
attributes the OECD AOP framework itself to Becker et al. 2015. `H-19` scopes this defect to
`app.py` and `frontend/src`, so its own grep acceptance clause would pass with the report renderers
intact, which is to say with the only surface a reviewer actually receives. Separately the Docs page
asserts seven times that the pipeline calls Gemini and then states 260 lines later that the Gemini
provider was removed, and `README.md` and `ARCHITECTURE.md` carry the same stale claim, which `P-21`
scopes only to `.env.example`.


## 3. Scope-by-scope assessment

Sixteen areas were commissioned. Each is assessed in the same shape: the position as measured, what
the roadmap holds against it, what is missing, and the strategy options with a recommendation. The
item identifiers in the *new items* lines are the central numbering assigned in section 5.

### 3.1 Readiness for deployment as an online web application

**Position: not ready, and the gap is in the delivery layer and not the engine.** The engine's
internals are in better condition than expected: the assessor is shared by both entry points, the
failure ledger is well designed, the JATS cache is properly content-addressed, the migration
mechanism is a numbered fail-loud runner and not the `ADD COLUMN` replay the roadmap still describes,
and the live database records schema version 5. Around it, the ordinary furniture of a deployed
service is absent.

There is **no production serving path at all**, and not merely a reloading one: no `StaticFiles`
mount anywhere in the backend, no Dockerfile, no compose file, no service unit, no proxy
configuration, and `frontend/dist` is stale from 2026-10-30. There is **no logging configuration of
any kind**: measured under uvicorn's own `LOGGING_CONFIG`, the root logger has no handlers at level
WARNING, so every `log.info` in the engine is discarded and warnings emerge bare through
`logging.lastResort`. There is **no shutdown hook**, so the server exits with the connection open and
the write-ahead log unflushed; that log is 1.28 MB now, and `--reload` does it on every editor save.
There is no readiness or liveness contract for a supervisor to act on. The progress stream is
destructive and has no event id, no `Last-Event-ID` handling and no keepalive, so two viewers split
it and a reconnect loses all history. There is no TLS, reverse-proxy or supervisor configuration, and
zero HTTP security headers. CORS is `allow_origins=['*']` with the session token in `localStorage`.
There is no login throttle and no failed-attempt accounting against an eight-character password
floor. `npm audit` on the committed lockfile returns 10 advisories, 8 high, including named
cross-origin and file-serving advisories against the very development server the current plan would
serve from, which strengthens `O-03` considerably.

Add to that findings 2.3 and 2.9: a credential-returning endpoint with no owner check, and a store
whose concurrency contract breaks under one user.

**What the roadmap holds.** Topic 16 and gate G5. The O-track hardens the current shape competently
without ever asking what the deployment target is: container, host process, who terminates TLS, where
the data lives. `O-04` treats the shared connection as a decision pending measurement when it is a
correctness defect with a half-day fix, distinct from the single-writer file lock. `O-05` asks for
monitoring and log retention on top of a system that emits no application log.

**Missing.** A named deployment target. The store's concurrency contract. Application logging.
Server-side correctness of the progress transport. Shutdown and write-ahead-log checkpointing.
Configuration as a surface, and the boundary between per-caller and per-installation configuration
that `os.environ` currently blurs. A readiness contract. A retention or growth policy for the cache,
already 185 MB of the 413 MB file and append-only by design. The deployment's resource footprint: the
virtualenv is 5.8 GB because `sentence-transformers` pulls torch and fourteen NVIDIA CUDA
distributions onto a CPU-only host for one 80 MB embedding model. Login rate limiting. Transport
security. Security headers. The CORS policy. Dependency and secret scanning in CI. Per-account rate
limiting, quota and abuse control, which is the gap that costs money on day one.

**Strategy.**

1. **Deployment target: a single container with DuckDB on a mounted volume**, about one week, with
   the migration trigger to Postgres written into the roadmap and not left implicit. The
   alternative, container plus managed Postgres, is four to six weeks of engine work to remove a
   constraint that does not bind at two users and 62 evaluations. **Recommended**, because the
   measured evidence says the embedded store is adequate at this scale and the connection usage, not
   the store, is what fails.
2. **Store concurrency: a thread-local cursor per thread plus an exact DuckDB pin.** Measured at 47.4
   s to 18.0 s, and it removes the `ResourceInUseException` class entirely. The alternative, a global
   write lock around store calls, keeps the 2.6x penalty and does not fix the 2.x refusal.
3. **Declare the concurrency ceiling from the architecture first** (two concurrent evaluations, one
   per user, visible queue position, explicit refusal) and measure second. `O-04`'s stated order,
   load test first, cannot run until the connection and the serving path land.
4. **Treat `O-03` and the dependency upgrade as one change**, because the reason not to serve from
   the development server is now partly that it carries named advisories for exactly the exposure a
   public URL creates.
5. **Spend control, in this order:** a per-user concurrency cap, then a bring-your-own-key
   requirement, then a per-user token budget. A concurrency cap alone gives no visibility into spend;
   a key requirement alone leaves one user starving the limiter, which is keyed on model family and
   not on caller.
6. **Backup in two tiers:** the roughly 14 MB irreplaceable core hourly and the 185 MB re-fetchable
   corpus weekly, with the schema version in the manifest and `secret.key` excluded. `O-01`'s single
   whole-database export is simpler but is 413 MB a snapshot, so in practice it would run rarely.

*New items:* 3 at O, 11 of the P0s at R and P. *Gate:* G5 as written is incomplete; see section 6.

### 3.2 Causality evaluation of key event relationships

**Position: Ponder's output is a structured, span-grounded evidence summary carrying an ordinal
confidence label. It is not a causal assessment in any formal sense.** The ordinal rates the extent
and internal consistency of the retrieved documentation, which is what the Handbook descriptors
actually describe. It is not an estimate, a probability or an identifiability result. No contrast, no
intervention and no identifying assumption is stated anywhere in 33,778 lines of backend or 2,234
lines of roadmap. The central vocabulary census confirms it: do-calculus, structural causal model,
counterfactual, potential outcome, back-door, Bayesian network, DAG, confounding, collider, mediation
and triangulation all return **zero** hits in code and roadmap. The three roadmap uses of "estimand"
all point at `R-22`, whose Change clause specifies sampling-frame quantities and calls them an
estimand, so gate G4 ("estimand stated") cannot be passed by the item that is supposed to pass it.
"Bradford Hill" in the code is branding and not implementation: 11 occurrences, all user-facing
strings or docstrings, and zero in the roadmap, in a product that describes itself as an OECD
Bradford Hill helper.

**On the frameworks the question named.** Do-calculus is the wrong instrument here and implementing
it would be harmful. The AOP graph is the object under assessment, so identification over it is
circular; there is no joint distribution to identify from, since `StudyEvidenceRecord` holds doses and
times as free text; and the sufficiency assumption is false by construction for the modal co-exposure
study. A parameterised Bayesian network is equally out of reach today: every published AOP Bayesian
network parameterises from datasets and not from extracted sentences, and eliciting conditional
probability tables from a language model would publish a number whose provenance is a prompt.

**The inferential problem nobody has written down.** The evidence base cannot separate mediation
through the upstream key event from parallel induction of both key events by the stressor. The
concordance unit is `dependent_change_in_both()` over a shared arm
(`backend/assessment/domain_scope.py:278-281`), which is satisfied by both structures. This is the
central inferential problem of every KER assessed from co-exposure studies, and it appears nowhere in
the roadmap.

**Two defects that bear on the output directly.** There is no state meaning "the evidence argues
against this relationship": `verdict_engine.py:631` branches on `if not supporting_ids` and resolves
to `NOT_SPECIFIED` with `abstention_kind='no_evidence'` whether there are zero or twelve counter
statements, which are carried through unchanged. A run that grounds twelve counter statements and no
supporting ones publishes "no evidence". And the only overall-High invariant is a bare `assert` at
`verdict_engine.py:545-547`: measured, with the matrix cell forced, it raises under the default
interpreter and **returns High under `python -O`**.

**Strategy: a five-layer stack built from objects Ponder already holds**, with identification
machinery explicitly declined.

1. **Write the estimand.** Name, in each KER report, the contrast the rating is a rating of.
   Everything else is a refinement of an unlabelled quantity until this exists. **Recommended first.**
2. **Record whether the evidence can separate mediation from parallel induction**, as a coverage
   judgement over the study records, not as an adjustment.
3. **Give the output a refutation pole**, the enumeration first and the out-of-band contradiction
   block second. The alternative, a fourth Handbook rung "Contradicted", breaks AOP-Wiki export
   validity and misreads the Low descriptor.
4. **Decompose the ordinal into a published evidence profile** in the GRADE and OHAT idiom, as
   advisory, and measure its agreement before any clamping. Adopting GRADE wholesale including its
   design hierarchy would systematically down-rate the mechanistic evidence that AOPs exist to use.
5. **Replace AOP-level aggregation with a topological statement and a documented refusal.** The code
   already refuses to produce an aggregate ordinal and the refusal is undocumented, while gate G4
   presumes a multiplication across KERs that is not performed. A weakest-link minimum and a
   probability product over mapped ordinals are both undefined on branching networks and invent
   cardinality.

Also: publish the quantitative-object gate as a census and leave the Bayesian-network slot visibly
empty, which is more honest than filling it and keeps the position open for when quantitative data
arrives. `V-07` is recommended for promotion to P0.

*New items:* 14 at V, 3 at P0. *Full analysis:* `CAUSALITY_FRAMEWORK.md`.

### 3.3 Handbook alignment

**Position: stronger than the roadmap credits in several places, and weakest exactly where Ponder
makes claims about itself.** This pass obtained the Handbook for the first time and machine-diffed
every descriptor constant against two editions with no normalisation. The result: **no single edition
reproduces the constant block in `prompts.py`**, which claims v2.8 while the empirical and
quantitative cells are 2.6 text and one applicability cell is 2.8-only. The empirical divergence is
substantive and not orthographic: Handbook 2.8 inserts "prototypical" before "stressor(s)" in all
three Annex 1 item-3 cells and Ponder's cells omit it, so the model is asked a materially different
question from the one the current Handbook asks. The empirical defining questions match neither
edition: they are a hybrid of the Annex 1 cell and the §4C-ii prose with four further edits,
published under a verbatim claim, when an exact source exists. Handbook 2.8 carries no section
letters at all, so Ponder's entire lettering scheme is 2.6-derived while its text is claimed against
2.8, and `<handbook-version>` is written as a constant with no version in it.

Against that, the §4B essentiality constants survive character-exact verification against two
editions, the four-class decomposition of §3G-iii is a faithful reading including the Handbook's own
assay-sensitivity example, the AOP topic registry gets the non-Handbook flagging exactly right, the
Annex 1 footnote 3 direct-against-indirect distinction is implemented as a separate ungraded call,
and `/woe/rollup-modes` is an unusually honest piece of documentation served from the code it
documents. `H-23` can be closed today: the elided §4B worked example is recoverable in full from the
2.6 PDF and is quoted in the standalone report.

Nine of sixteen `handbook_section` strings are wrong or under-specified, four of them in no roadmap
item. A Handbook-faithful roll-up mode is declared the default and documented precisely, and reaches
no record, report or XML document. And `test_topics.py::test_rated_topics_are_the_three_axes` passes
while asserting four keys, so the suite actively protects the `H-22` conflation and makes `H-04`'s
acceptance criterion unsatisfiable.

**Strategy.** Fix the edition question first: nothing in Ponder says which Handbook edition it is
quoting, and fixing that one omission unblocks `H-07`, `H-23` and five new items at once. Adopt 2.8
throughout and carry the section letters as an explicitly 2.6-derived citation layer; adopting 2.6
keeps a typo and grades against a superseded edition while the product links to the current one.
Then commit page fixtures and assert each constant as a whitespace-normalised substring with an
explicit allowlist. Ship the Becker correction first in practice, because it reaches every exported
report. Fix all nine section strings in one pass with a section-index test, since fixing them
individually is how the original defect survived.

*New items:* 16 at H, 5 at P0. *Full analysis:* `HANDBOOK_ALIGNMENT.md`, including the per-section
alignment table.

### 3.4 AOP-level evaluation

**Position: the layer recorded five weeks ago as not started now exists, and its acceptance evidence
does not.** Fourteen backend modules, 3,909 lines of front end, nine API routes, two migrations, and
a code path with no stub in it. Read as code it is careful and Handbook-faithful: essentiality is one
call with one rationale over per-key-event evidence that carries no rating field of any kind, the
topic registry has exactly one rated topic and discards a volunteered rating at runtime, adjacency is
carried per (aop_id, ker_id) and never defaulted, and the invariant that a relationship assessed
inside an AOP stays an ordinary evaluation holds by construction. All of which is unverifiable today,
for the reason in finding 2.1.

Three defects sit under the correct essentiality shape. The one §4B confidence call **never sees a
verbatim quote**: `make_llm_rater` flattens the study fields while every KER rating prompt renders
`s.span.verbatim_quote`. An extraction row rejected for a non-verbatim quote is discarded with no
ledger entry and the key event is then recorded `has_no_data=True`, conflating "found and rejected"
with "nothing found". And the essentiality pass fetches full text with no pinned revision, so the
AOP's only rating sits outside replay and its grounded spans live only in the record payload, where
the statement bank, the store and `verify_corpus.py` cannot see them. An AOP record has **no run
fingerprint of any kind**, so `A-15`'s acceptance clause has nowhere to land.

On export, the AOP page tells the reader that "nothing is dropped or derived by this export"
whenever the manifest is empty, which is every wiki-sourced AOP, while the export in fact writes no
key-event entity and no relationship entity at all: a curator receives GUID references, three
confidence values per relationship, and prose. The licence is stamped as the literal "All rights
reserved" on every document while ingestion files the source AOP's licence under a
development-status key, so a BY-SA AOP leaves Ponder asserting all rights reserved. Point-of-contact
and authors are supplied by the snapshot on every AOP and parsed nowhere, so the placeholder
overwrites real curator attribution on round-trip.

**Strategy.** Commit the two fixtures and run the suite, which is hours and gives up nothing. Then
the run fingerprint, reusing the KER record's block wholesale. Then the three export honesty defects
(the false lossless claim, the licence, the authors), then the Annex 1 tables for release 1, then the
full entity export. Annex 1 before XML, because a review is conducted against the template and not
against a skeleton document. Keep the rated roll-up dropped and enforced at runtime as it now is, and
for the mandatory schema element keep emitting the composite with its definition travelling beside
it. For non-adjacent relationships, keep the caveat and adopt a per-axis policy instead of
restricting release 1 to adjacent relationships, which would exclude too much of AOP-Wiki to be
usable.

*New items:* 18 at A, 3 at P0. *Full analysis:* `lane_aop.md`.

### 3.5 Key-event to method quantification mapping

**Position: the premises check out, and two of them correct in a useful direction.**
`measurement-methodology` is parsed at `ingestion/aopwiki.py:432` and consumed by nothing: 605 of
4,149 key events carry it at a median of 1,330 characters, so roughly 800,000 characters of curated
method text are ingested and discarded on every snapshot. `associated-tests` is populated on **zero**
key events in the 2026-10-01 release, so `A-12(a)`'s instruction to surface it surfaces nothing, and
the AOP-Wiki half of the item is measurement-methodology alone. On stressors, the roadmap is wrong in
Ponder's favour: `aop-stressors` **is** parsed on both paths and resolves name and description from
the `<stressor>` element, so Ponder can name a prototypical initiator; what it cannot do is identify
one, because the stressor model carries no chemical registry identifier. And AOP-Wiki already
publishes what `A-10` proposes to build a grounding service for: 890 of 4,149 key events carry 1,121
biological-event annotations resolving to 1,069 ontology entities across GO, PR, CHEBI, UBERON, CL,
MeSH, HP, MP and FMA, parsed nowhere.

**Design.** Key the catalogue on the key event. A method record holds the assay, the endpoint
measured, the matrix, the biological level, the species, the quantitative output type, the dynamic
range or limit of detection where applicable, and the reference. Label every row `aopwiki`, `llm` or
`user`, which the project's traceability invariant already requires. Separate an OECD Test Guideline
from a single paper with a promotion rule that moves in one direction only. Feed the records to
quantitative understanding as context that **may bound an inference and may not support it**, which
keeps the §3G-ii and Annex 2 distinction intact.

The honest part of the accounting is that **85.4% of key events have no authored method text**, so
the catalogue's most decision-relevant column is human work per row, and no model substitutes for it.

**Strategy.** Ship the AOP-Wiki lookup half alone first: 605 key events, zero inference, a closed
validation-tier vocabulary and the chemical registry field. Then the tables with a hand-curated Test
Guideline seed list. The literature finder is last, because every row it produces arrives as
`single_study` or `unknown` and needs a human to move it. Ingest the 1,121 existing ontology
annotations before building any grounding service, which also gives the service a labelled ground
truth to be evaluated against.

*New items:* within the 18 at A. *Full analysis:* `lane_aop.md` section 5, with the toxicological
view in `lane_research_usage.md`.

### 3.6 Evidence evaluation

**Position: the internal logic is in better shape than the published numbers.** The rating chain is
explicitly split into deterministic and reasoned parts, the vote combination rules are well reasoned,
the quantitative-object detector is the best-specified measurement object in the package, and the
roll-up matrix is honestly labelled a non-Handbook convenience. The problem sits one layer out, in
what the product says about itself, and finding 2.8 covers the worst of it.

Four further results change what the project may claim. The **benchmark design cannot be executed as
written**: the AOP-Wiki export grades only the combined evidence value and quantitative understanding
(`schema/aop-wiki.xsd:507-508`) while biological plausibility and empirical support are typed
`xs:string` (`:385-386`), so the two axes `S-03` wants compared separately have no graded reference
and the one it excludes for lack of a counterpart is the only one that has one. The design is exactly
inverted. The **reference unit is (AOP, KER) and not KER**: 42 endorsed AOPs give 340 grading slots
over 259 distinct KERs, and 18 of the 56 KERs graded by more than one endorsed AOP (32.1%) carry a
different grade. The **reference's own consistency ceiling is measurable today** and never was:
linear-weighted kappa 0.635, bootstrap 95% CI [0.417, 0.803] for the evidence element, and 0.735
[0.494, 0.897] for quantitative understanding. That is the ceiling `S-04` proposes recruiting
assessors to find, available from the pinned snapshot at no cost. And **Gwet's AC is not a safe
remedy for the marginal skew** here: against the observed marginal, a rater that always answers Low,
which is Ponder's observed behaviour in 20 of 20 runs, scores weighted kappa 0.000 but AC1 0.403 and
AC2 0.564.

Two things turned out better than expected: `S-03`'s provisional sample size survives recomputation
under the observed marginals, so the provisional caveat can be lifted; and the roadmap's warning that
endorsed marginals are High-heavy is wrong for the evidence element, which is bimodal, with the skew
sitting on quantitative understanding instead.

Finally, **nine of the ten quantities a reader needs to judge a rating are computed on every run and
rendered in no exported document.** The human-validated fraction reaches the interface only, so the
exported document carries less than the screen, and `n_accepted` is 0 on every rated axis of both
stored assessments while `evidence_confidence` is stored as High. All 3,211 statements across all 21
archived runs carry status `pending`, so the entire published reproducibility and citation-binding
evidence base has zero human validation and `V-08`'s cap is not moot.

**Strategy.**

1. **Withdraw the reproducibility sentence now** and re-measure later under the harness. One hour,
   depends on nothing. Qualifying it in place would leave a wrong number under a disclaimer.
   **Recommended first.**
2. **Run two benchmark arms**: a snapshot arm over the combined indicator and quantitative
   understanding at n = 150, plus a 25-KER human arm for biological plausibility and empirical
   support. The snapshot arm alone would validate only Ponder's own convenience quantity.
3. **Keep the 3x3 decision table, publish it in the report, show the triple above the indicator, and
   replace the `assert` with a demote-and-log clamp.** Dropping the roll-up removes the only
   executable benchmark arm; fitting weights destroys the benchmark.
4. **One shared per-rating disclosure renderer** across both report generators, instead of `V-08`'s
   single-field fix.
5. **A proportion helper that refuses a percentage below n = 10**, instead of a documented convention
   relying on review.
6. **Negative controls as a release-blocking rule at 5 to 8**, with no rate claimed, instead of the
   30-plus a rate would need.

*New items:* 32 at S, 9 at P0. *Full analysis:* `lane_statistics.md`, including the minimum study
specified to the point of execution.

### 3.7 Grounding engine

**Position: substantially sound at its core, thin at its edges, and the edges are where it fails.**
Finding 2.6 carries the measurement. What the 95.8% reproduction rate establishes positively is that
the segmenter pinning, the canonicalisation rule and the address vocabulary are a correct design:
re-chunking 241 cached bodies with the production chunker and recomputing every offset reproduces
2,047 of 2,136 spans exactly, and all 241 body digests agree with their stored values. That is the
part to protect.

The failures concentrate in the store's richest record: evaluation `869537cb` (KER 302 v11, 571
statements) has 86 of 571 spans (15.1%) unreproducible. Beyond the 14 drifted spans, three structural
gaps mean the project cannot currently detect this class of fault: `corpus_digest` is present on 3 of
62 records; `corpus_manifest`, the one relational per-paper content address, holds 0 rows; and
`pinned_sha` has no production caller, so a replay reads the newest revision. The live cache holds
962 papers with zero second revisions, so the pinning path has never met real drift, and
`verify_corpus.py`'s refetch arm raises `AttributeError` on every paper and reports "unverifiable"
through a bare `except`.

Two further grounding gaps bear on published output. A **banked statement carries no source-document
version**, so a reused span is unverifiable by construction, and an exported reference list can be
made entirely of papers the run never retrieved with nothing saying so: KER 31 v1 exports 6 of 6
references reused from another KER at mechanism similarity 0.456 to 0.524, and KER 31 v11 cites 7 of
16 unretrieved with 11 of 12 reused seeds unvalidated. And `grounding_diagnostics.py` is wired into
every run, writing verbatim passage previews, raw model responses and the full validation trail to
`/tmp/grounding_logs` with no retention, no size bound and Gemini-era method names: third-party
full text outside the database, outside any backup, outside any retention schedule, and absent from
the roadmap's own data inventory.

**Strategy.** Put the digest on the span, add per-span re-verification as a standing check, and wire
`pinned_sha` into the existing parameter before building the replay and refresh surface; the
parameter exists and nothing passes it, so this is a small change that makes gate G2 meaningful.
Mark bank-reused evidence in every export and exclude bank-only identifiers from the source count,
sequenced as one piece of work with `V-04`. Refuse re-grounding as a repair: a re-ground is a new
assessment. Bound and relocate the diagnostics output.

*New items:* within the 17 at D and the 31 at R, 6 at P0. *Full analysis:* `lane_data_exports.md`.

### 3.8 LLM framework

**Position: better engineered than its measurement layer, with four provenance claims that are not
true and one that crosses users.** The provider adapter is honest about what it cannot do:
temperature is removed from the request type instead of being silently dropped, and the fingerprint
records `temperature_applied: False`. The cross-process token-aware limiter is a genuine piece of
engineering, `gated_generate` is a single real retry chokepoint, and `json_salvage` repairs the three
failure modes that were costing whole sections of an assessment.

Against that:

- **Agent profiles are stamped and never applied.** `generate_content` calls `_effort()` with no
  profile argument, so the per-profile branch is unreachable from any request while the fingerprint
  records it. Two passing tests encode the gap.
- **The prompt-bundle hash covers one of six system instructions actually sent**, across twelve call
  sites. Editing the paper-dossier system instruction leaves the bundle hash unchanged, so an arm the
  hash identifies is not the arm that ran.
- **A review whose calls all failed is stored as a clean bill of health**, and `ReviewResult` has no
  field in which a call count could be stored, so fixing `S-10` is a model change and not only a
  registry change. The reviewer also resolves its model through the verdict role, so by default it
  grades its own generator.
- **`topic_engine._ACTIVE_MODEL` is a process global**, set at run entry and read at call time, so
  under the concurrent background jobs the product already runs, one user's model choice governs
  another user's calls and another user's bill. This is the one finding where one user's run can
  corrupt another's record, and it is the smallest independent fix in the lane.
- **The admission gate fails open.** A ledger write failure is caught, logged once, and the call is
  admitted unmetered with no run degradation recorded. Observed live.
- **Eleven of twenty-five calls route through a helper that swallows every exception and returns an
  empty object with no ledger entry**, after which the topic publishes "no evidence could be resolved
  from the retrieved literature", which is a claim about the papers asserted on a failed HTTP call.

**Cost, which nothing in the project records.** One default-caps KER assessment is about 117 LLM calls
and 3.1 M input tokens; a 20-KER AOP about 2,368 calls and 62.5 M input tokens; 81% of a KER's calls
are paper-proportional and the paper cap is user-settable to 500. The token ledger is an admission
window and not a cost record, pruned at 300 seconds, and no run-metrics field exists on the record.
There is no per-account rate limit, quota or concurrency cap, and a member with no key spends the
installation key without ceiling.

**Strategy.** Build the tier-1 frozen-evidence replay harness: 10 to 20 stored records, k = 5, three
axes, deterministic quantities asserted and sampled ones reported. Build the trustworthy arm
identifier and the committed fixtures **before** it, so the harness has an identity to compare
against and something to compare. Add run metrics on the record, fed from the existing reconcile path.
Keep prompts non-editable for now and write the governance document; sha-addressed overrides can wait
for a named user with a named need, and editable prompts in the panel would forfeit the Handbook
fidelity claim outright. On the appraisal split, keep it, add a recorded flag when the evidence
character and the rating disagree, and settle the question with an arm comparison instead of
collapsing the calls now.

*New items:* within the 31 at R, 8 at P0. *Full analysis:* `lane_llm.md`, including the full call
inventory.

### 3.9 Prompts

**Position: the prompt layer is the largest surface with the smallest roadmap footprint.** Topic 5
carries two items against topic 4's ten, while prompts are where the Handbook fidelity claim, the
injection surface and the reproducibility claim all land. Three gaps have no home anywhere.

**Untrusted content enters prompts unframed.** Up to 400,000 characters of paper body, plus the
user-authored KER description, are interpolated with no delimiter and no data framing, while the
project already frames the Evidence Collection Strategy correctly a few hundred lines away, so the
pattern is known and unapplied. Retrieved paper text is the largest untrusted input by three orders
of magnitude and has no item at all; `V-11` addresses the answer-leakage half of the other source.
Compounding it, `top_k` is read straight from the model's tool arguments with no server clamp, each
passage carries up to 8,000 characters, and the gather history is re-sent for up to 60 turns, which
is both a cost and an injection amplifier.

**No call site passes a response schema.** `json_salvage` is treated as the solution where it is the
backstop. **And the AOP layer is sent the KER system instruction** ("assess ONE Key Event Relationship
in isolation") on all six AOP-level synthesis sections and both essentiality calls.

On fidelity, section 3.3 carries the descriptor findings: the constants are a two-edition patchwork
published under a verbatim claim, and the "locked" Handbook blocks need a mechanical definition of
what locked means before the prompt-management surface is opened to overrides.

**Strategy.** Frame every untrusted insertion with explicit delimiters and a data-not-instruction
preamble, reusing the pattern already in the tree. Clamp `top_k` server-side. Pass response schemas at
the call sites that have a stable output contract and keep salvage as the backstop. Give the AOP layer
its own system instruction. Write `docs/PROMPT_GOVERNANCE.md` stating what the registry and the bundle
hash guarantee, what locked means mechanically, and what an override must record to keep a run
attributable. Hash the system instruction together with its builder, and replace the registry's
self-check with an AST sweep, since registering the missing prompts alone leaves five unhashed
instructions and keeps a circular test passing.

*New items:* within the 31 at R. *Full analysis:* `lane_llm.md` section on the prompt layer.

### 3.10 LLM architecture

**Position: the orchestration shape is sound and the resilience ladder has two inversions.** The
single chokepoint design is right, and the limiter is real. The defects are that retries nest, so
attempts multiply and the inner wait holds a concurrency slot; admission can block without bound and
cannot be cancelled; the budget keys of the removed provider are still the limiter's fallback quota;
and the search-query call is the one LLM call outside the gate and the retry ladder, with a silent
failure. Added to those, finding 2.9's store contract is reached through this layer, since the
extraction pool and the gather shards are what fan onto the shared connection, and the unlocked
read-modify-write on the extraction counters under more than one worker remains open.

Cancellation is broken in a way the roadmap does not record: `topic_engine.py:128` calls an undefined
name, reproduced live, so pressing Stop during topic generation raises `NameError` and the job is
reported as `error` and not `cancelled`.

**Strategy.** Flatten the retry ladder to one level at the gate, bound and make cancellable the
admission wait, delete the dead provider budget keys, bring the query call inside the gate, and fix
the undefined name. None of these is large; together they are the difference between a system that
degrades predictably under load and one that does not.

*New items:* within the 31 at R. *Full analysis:* `lane_llm.md` and `lane_architecture.md`.

### 3.11 Application architecture

**Position: one engine, two entry points that have converged more than the roadmap records, and a
delivery layer treated in 3.1.** The architecture lane corrects `R-11` materially: `run_topics` runs
inside `assessor.assess()` on both paths, and the command-line entry point stamps the fingerprint and
calls the cap-degradation detector, so the divergence the roadmap describes has narrowed. What
remains divergent should be re-measured and the item rewritten to the residue.

Three architectural facts matter for the next six months. The **embedding model is constructed per
store instance**, and a sharded gather builds one store per shard, so a thorough-preset run loads it
up to eight times; a lazy-embed default now mitigates the stores that are never queried. The
**migration mechanism is a numbered fail-loud runner**, which corrects the roadmap's description of
seven `ADD COLUMN` statements with swallowed failures, and the live database records schema version
5. And the **run fingerprint stores a dirty-path list that is not constant**: measured on the three
newest fingerprinted records it holds 192, 192 and 150 entries, where the roadmap records a constant
197; today's tree would store 233. The variance strengthens `R-34` instead of weakening it, and
`python_version` and `lock_hash` are absent from every record.

**Strategy.** One shared embedding model behind a cache, warmed at startup, with the revision pinned
in the fingerprint. Commit a lock file, declare `pytz`, move the Makefile to a locked runner and state
3.12 as canonical, which together close the clean-checkout question. Then the thread-local cursor from
3.1. Sequenced with the test gate, this is roughly three days of work and it completes gate G1.

*New items:* within the 31 at R. *Full analysis:* `lane_architecture.md`.

### 3.12 Exports, including the formatted PDF with its HTML preview

**Position: every generator works, both XML documents validate clean, and no exported artefact can be
traced to the code that made it.** Nine exports were generated from stored data with no network and no
provider call: KER Markdown, formatted HTML, AOP-Wiki page HTML, page archive and AOP-Wiki XML; AOP
Markdown, page HTML, page archive and AOP XML. Both XML documents validate against the schema and
their element trees were inspected. That is a real result and it is the floor, not the ceiling.

**No export anywhere carries the corpus hash, the prompt-bundle hash, the segmenter version, the
corpus digest or the grounding funnel.** The formatted HTML report, which is the PDF path, carries **no
run-configuration block at all**, while the Markdown report and the AOP-Wiki page each render eight
rows of one. So the one artefact a user turns into a PDF and sends to a colleague is the one that says
least about how it was made.

**The PDF specifically.** There is no renderer anywhere in the project. The PDF is the browser's own
print dialogue applied to a 667-line HTML-building function, with a correct A4 print stylesheet on all
three HTML paths. The preview and the file can therefore diverge with the browser, the platform and
the user's print settings, and nothing pins or hashes the HTML the PDF came from. No test, no golden
file. On the figure side, the exported network PNG carries five visual channels with **no legend**,
because the capture targets the renderer element and the legend is its sibling, and provenance
survives only in the filename. The report's PRISMA flow is computed as a complete flow with per-phase
exclusion reasons and rendered as five unheaded count cards with the exclusion arm absent entirely.

**Interoperability.** For the KER layer the assessed content is real and the export is good. For the
AOP layer, section 3.4 applies: a receiving curator gets GUID references and prose, under a false
lossless claim and a wrong licence. Life Stage Applicability is assessed and can never be exported.
The §3D-iv taxonomic-applicability evidence is not emitted. Ingested author content is dropped on
export. And when neither sex nor structural taxonomy rows exist, the whole applicability element is
silently omitted, producing a document indistinguishable from one where applicability was never
assessed.

**The user-facing surface** has two statements that are false. The interface says a partial run cannot
be exported as an AOP-Wiki page, both affordances offer it unconditionally, neither handler guards it,
and the backend already computes the eligibility flag the interface never requests. The two routes
that would clear a partial run are implemented and classified and have **no caller anywhere in the
front end**, so the interface instructs the user to do two things it gives them no control for. Every
AOP-Wiki page export downloads as the literal `sample.zip`, so three exports give three
indistinguishable files. The two AOP export routes are classified `signed_in` while every KER export
is classified `export`, and the interface tells a user without export rights something the server
would not enforce.

**Strategy.**

1. **One provenance producer called by all five renderers and both vendor blocks**, carrying the
   corpus hash, the prompt-bundle hash and the segmenter version. Copying the existing eight-row block
   into the HTML report leaves all three missing everywhere. **Recommended first**, because it is the
   difference between a citable artefact and an uncheckable one.
2. **One export registry** declaring route, capability, filename, preconditions and provenance per
   export, about three days. Four separate patches across three components is the alternative, and
   those components have already diverged once.
3. **Keep the browser print for now**, and add the provenance page, the sha256 of the source HTML and
   a golden-file test; move to a server-side renderer before the first external publication. The
   status quo gives up any ability to say which code produced a given PDF.
4. **Extend the lossy-field manifest to content and to the KER layer** with a test that fails on an
   unclassified field, and generate the mapping document from the map instead of writing it as prose.
   A correction to record: the manifest the roadmap asks to invent already exists at AOP level.
5. **One server-rendered inline PRISMA diagram** shared by all three renderers, instead of adding a
   second exclusion table to the HTML report.
6. **Composed figure blocks** carrying the graphic, its legend and a provenance caption, with
   monochrome treated as a first-class target and not a degradation.

*New items:* within the 17 at D, 18 at A, 44 at P. *Full analysis:* `lane_data_exports.md` for the
generators, `lane_interface.md` for the affordances, `lane_visualisation.md` for the figures.

### 3.13 The Console and all its features

**Position: the Console is the most complete surface in the product.** All 33 enumerated features
reach a backend route that exists and is classified, and none is stubbed, a placeholder or dead code.
That is a better result than any other surface in the audit and it should be recorded as such. The
full feature table, with component lines, backend endpoint and state, is in `lane_interface.md`.

The qualifications are three. The Rights grid's 36 checkboxes have no programmatic label, which is
part of the general accessibility finding below. The Console's own data path depends on the job
routes carrying finding 2.3's authorisation gap. And `features.ts`, which exists to tell the
interface and the reader what is built, has inverted both guarantees it exists for: it marks three
shipped and wired AOP surfaces as shells, states that a shell renders the under-construction
component when none of the six does, and all four under-construction call sites sit on features
marked built. `App.tsx:104` still says fourteen unfinished surfaces where the registry yields six.

**The rest of the interface is a different matter.** The December AOP subtree is wired to real routes
and is the only accessible part of the tree, holding the single `aria-live`, the single `role=status`
and the single `htmlFor` in 18,670 lines. Everything built before it is not: **74 of 75 form controls
have no programmatic label**, the sign-in form included, and a multi-minute assessment run announces
nothing to assistive technology, with the status heading a plain `h2` and the progress ladder bare
glyph spans. A failing settings endpoint puts the application into an unbounded page-reload loop. The
signed-in shell has no narrow-viewport breakpoint. A build of today's tree is 803,293 bytes in one
chunk, 58% above the recorded baseline, with nothing lazily loaded, so a first-time visitor pays for
the explorer to reach a sign-in screen they may have no account for and are not told so.

**Strategy.** Restore the verification floor first: declare the runner, commit the two fixtures, get
typecheck, build and tests passing in CI, about half a day. Excluding the test directory from
typechecking is the alternative and it hides ten dead test files behind a green pipeline. Then fix
accessibility in user-impact order with a test per fix, starting at the sign-in fields and the run
announcement, and add an automated accessibility check afterwards as a regression net and not as the
first instrument. Then the export registry from 3.12. Then lazy-load the four heavy routes with a
size budget set from today's measurement. Split the placeholder from the empty state in `features.ts`
and add a contract-verified field, so "built" and "has spoken to a server" become separate claims;
simply flipping the three AOP flags would assert a verification nobody has performed.

*New items:* 44 at P, 11 at P0. *Full analysis:* `lane_interface.md` and `lane_visualisation.md`.

### 3.14 Legal position, United States and Europe

**Position: the European analysis is substantially right and needs one substantive correction; the
United States position, which the roadmap does not have at all, turns out to be small and
favourable.**

**Europe.** Part III's reading of GDPR and the data inventory holds, with four locator corrections and
two inventory omissions: `/tmp/grounding_logs`, which holds third-party full text and raw model output
outside the database, and the uvicorn access log, since the claim that no IP addresses are recorded is
true of the application's own stores and not of the server. The substantive correction is on the AI
Act: the Article 50(2) transitional relief applied to systems placed on the market before 2 August
2026, which Ponder was not, so marking generated content is a **launch gate with no transitional
period** and not a deadline that has slipped. The sequencing should also change, because the Article
2(6) scientific-research determination decides whether Article 50 applies at all, costs a page, and
currently sits sixth in the list behind the implementation it governs.

**United States.** On current facts, for a European-operated research instance, almost nothing
applies: the state comprehensive privacy laws fail on their thresholds and on the consumer definition,
which excludes professional-context users in most statutes; ADA Title II does not reach a European
university; HIPAA, COPPA, FDA and export control do not engage. What is live is **FTC Act Section 5 on
deceptive claims about AI capability**, which lands squarely on the claim-honesty findings in 2.10 and
3.16, and the **contractual terms of the sources**, which are a constraint distinct from copyright and
under which the client is not currently identified to Europe PMC at all.

**The one divergence that changes engineering** is text and data mining against fair use. The DSM
Article 3 exception is a non-overridable permission that expressly allows retention for verification;
the United States position rests on fair use as a case-by-case defence. That asymmetry makes
per-article licence capture the strongest available argument on both sides at once, and is why it
should move from P2 to P1.

**Strategy.** Host in Europe only; a United States-hosted instance loses the DSM exception, adds a
Chapter V transfer for the account data, starts the state-privacy threshold clock and may pull in
Section 508 through the host. Capture licence and open-access status at fetch time and let the export
flag or refuse. Build one export mechanism serving the portability duty, the backup requirement and
the reproducible-derivation expectation together, instead of paying for it three times. Write the
Article 2(6) determination before implementing Article 50 marking. Mark generated content with a
machine-readable provenance element at the point of production carrying system, model, run fingerprint
and date, with per-statement human-validation state; a visible banner alone fails the machine-readable
limb exactly where it matters, in the XML.

**Two standing constraints are carried into this audit at the owner's instruction.** No LICENSE,
NOTICE, privacy notice or terms of use has been written into the repository. Candidate text for each
is drafted in the standalone report for review, because adopting a licence is a legally consequential
act and ownership is unresolved. And every statement here is a reading of the instruments against the
code, prepared for the institution's data protection officer and legal counsel. It is not legal
advice. The AI Act, Digital Omnibus and accessibility-rule dates rest on December 2026 commentary and
not on the primary texts, and are flagged for counsel to verify.

*New items:* 12 at L, 1 at P0. *Full analysis:* `LEGAL_US_EU.md`.

### 3.15 Security

**Position: the authentication and authorisation design is genuinely good and is not the problem.**
One default-deny middleware classifies 93 routes and refuses an unclassified one loudly; sessions are
server-side and revocable; a non-member gets 404 and not 403; passwords use scrypt with its parameters
stored beside each hash; stream tickets keep the session token out of access logs; and the store
parameterises its SQL consistently, which was verified by reading all 14 of the linter's hardcoded-SQL
flags and finding every one a false positive. There is no SQL injection vector. No secret path has
ever been tracked in git, and no live key pattern appears anywhere in the sources.

The defects sit around that design, and one handler bypasses it entirely. Finding 2.3 is the critical
one. Beside it: a **world-readable 413 MB database** holding 14-day bearer session tokens bound to
nothing, so any local account on the host impersonates every active user without decrypting anything,
which defeats the stated threat model without touching a key; a **world-readable settings file**
holding a plaintext 106-character provider key, observed on the live instance; no login throttle; no
TLS; no security headers; wildcard CORS with the token in `localStorage`; ten known-vulnerable
front-end dependencies including the development server; and the diagnostics path writing copyrighted
full text to a predictable world-readable location on every run.

**Strategy, in exploitability order.** Strip the key from the job payload and add owner checks on the
three job routes, then fix the file modes under `data/`, then move the installation secret out of the
directory it protects, then adopt authenticated encryption over all three key stores. The roadmap's
order has a P2 prerequisite under a P0 item and would encrypt data while leaving the key and the
session tokens beside it. The first two are perhaps a day's work between them and they close a
confirmed credential-returning endpoint and a complete impersonation path. Add dependency and secret
scanning to CI alongside the backend test job, and add a pre-launch security review and a legal
sign-off to gate G5, which has neither.

*New items:* within the 44 at P and 3 at O. *Full analysis:* `DEPLOYMENT_SECURITY.md`, with the
exposure list ranked and a pre-launch checklist.

### 3.16 Research usage

**Position: the self-description is in better shape than the claim surface, and the output's reasoning
is better than the structure beneath it.** The strongest honesty text in the project, the Markdown
report disclaimer and the About card's standing block, is specific and defensible; the roll-up is
correctly labelled a non-Handbook convenience; and the completeness sentence is written to resist the
misreading it would invite. The Docs page, which is the one document a peer reviewer opens, is the
weakest surface, for the reasons in 2.10.

**The reasoning in the output is good.** On the newest stored assessment the biological-plausibility
narrative identifies the receptor-specificity confound unprompted and rates Moderate, and the
empirical narrative opens by stating that no record falls inside the authored domain and rates Low.
That is the behaviour the design is for.

**The structure beneath it is where an expert would reject.** Both stored assessments have **zero study
records inside the KER's authored domain of applicability**. Dose, temporal and incidence concordance
are empty in 9 of 11 and 69 of 101 records; incidence values appear in 1 of 101; species is
unnormalised free text. The Handbook's same-experiment determination is computed, counted into the
PRISMA flow, and then **never stored**, so it reaches neither the rating prompt nor the reader. The
corpus of the newest run is **150 of 156 papers from the last two years** against a declared 15-year
window, with the plausibility pass relaxing the window entirely, so exactly one pre-2024 paper reached
the corpus and the foundational literature the descriptors refer to is structurally absent. And the one
automated gate between an assessment and an AOP-Wiki-styled export measures retrieval failure and not
evidence adequacy: it passed a run that read **25 of 16,749 identified papers** with zero in-domain
study records and zero human-validated statements.

Version identity is incoherent: the version document calls v1.0.0 current and makes the tag the
identifier, while the only tag is `prototype` and three source files say 0.2.0, which is what the
citation line prints.

**Strategy.** Generate the volatile documentation sections from the code they describe (topic table,
provider block, rubric text), because fixing the current errors by hand has already been shown to fail
once. Ship the evidence-sufficiency ratio and the corpus-year disclosure immediately, then diagnose the
retrieval ordering before any benchmark number is generated; raising the caps would multiply the same
ordering. Publish a tool and methods paper now **with an explicitly pre-registered validation plan**,
instead of waiting for the full validation paper or publishing a method with no stated plan. For
endorsement, the realistic first step is a small number of author-adjudicated KER assessments submitted
to the AOP-Wiki in the normal way with the tool's role disclosed; endorsement of the tool itself has no
mechanism.

*New items:* 32 at S, 9 at P0. *Full analysis:* `lane_research_usage.md`.

### 3.17 Policy

**Position: there is no policy layer.** A repository-wide search finds no intended-use statement, no
out-of-scope statement and no acceptable-use policy anywhere in the tree, only owner backlog lines in
`notes.md` and four differently worded disclaimers on four surfaces. Three surfaces say human validation
is required and **no code path requires it**. The roadmap's Part II asserts that nothing in the science
layer blocks a launch, which is true of the engine's output and false of the policy layer.

Five policy instruments are missing and each is a short document: the intended-use statement; the
out-of-scope statement; the human-in-the-loop requirement with a named enforcement point; the
acceptable-use policy for a public instance; and the citation and attribution policy naming the
reproducibility fields a user must record when an output enters a manuscript, including AI-assistance
disclosure. A sixth, the research-ethics boundary where human judgements by identifiable researchers
become the benchmark data, has no home in either the policy or the legal track.

**Strategy.** One policy page, plus inline rendering of the intended-use and human-in-the-loop
statements wherever a rating is read. Deferring to the legal track's terms of use answers a different
question: terms of use govern the relationship with the user, and a policy layer governs what the output
means. Gate the AOP-Wiki page export on a recorded per-axis human adjudication and leave the Markdown
report ungated as a draft, which makes the human-in-the-loop claim true at the one point where an
artefact leaves the system in a form that looks like a curated page. Publishable draft text for all
five instruments is in `lane_research_usage.md` section 9.

*New items:* within the 32 at S. *Full analysis:* `lane_research_usage.md`.

## 4. The roadmap, compared

### 4.1 Item accounting

The roadmap's front matter states 142 items. Parsing every item block in the file returns **157**: the
142 the priority queue lists, plus the **15 Appendix G items added on 2026-12-01**, which carry
priorities in their own blocks and appear in no queue and under none of the seventeen topics. Two of
them are P0 (`A-15`, the live essentiality pass and synthesis calls having never run, and `P-26`, the
AOP API contract never having been spoken to a server). The queue's own heading is "priority order
across every topic", so anyone working the queue has not seen them. **Central finding**, from parsing
`ROADMAP_2026-12-01.md` lines 209-370 against the item blocks at lines 1802-1989.

| | Before this audit | After |
|---|---|---|
| Items with a full block | 157 | **344** |
| Of which in the priority queue | 142 | 344 |
| P0 | 34 | **85** |
| P1 | 69 | 164 |
| P2 and P3 | 54 | 95 |
| Specialists who screened | 5 | **11** |
| Lanes that executed the test suite | 0 | **9** |
| Status calls returned | 97 | **229** |
| Corrections to the record | 45 | **142** |
| New issues | 61 | **187** |

Of the 157 existing items, **156 received a status call** in this audit. The one exception is `R-12`,
already closed by deletion. Fifty-six items were called by more than one lane; nine drew conflicting
calls and are reconciled in section 4.3.

### 4.2 Coverage of the commissioned scope

| Commissioned area | Roadmap coverage | Verdict |
|---|---|---|
| Online deployment readiness | Topic 16, gate G5 | **Partial.** Hardens the current shape; never names a target, the store contract, logging, shutdown or a readiness contract |
| Causality evaluation of KERs | Topic 7 | **Absent as a framework.** Zero occurrences of any formal causal vocabulary; no item defines the causal claim the output makes |
| Handbook alignment | Topic 8, 24 items | **Good, with a root cause unowned.** No item fixes which edition is normative |
| AOP-level evaluation | Topic 9, 15 items | **Good in design, unverifiable in fact.** No item requires an AOP evaluation to be reproducible |
| KE to method quantification | `A-12`, `A-13` | **Sketched.** Premises partly wrong in Ponder's favour; no data model, no provenance, no curation source |
| Evidence evaluation | Topic 14 | **Partial and in one place inverted.** The agreement design cannot be executed as written |
| Grounding engine | Topic 6 | **Partial.** No item requires span re-verification as a standing check |
| LLM framework | Topic 4 | **Good on orchestration.** Nothing on spend, quota or abuse control |
| Prompts | Topic 5, 2 items | **Thin.** Largest surface, smallest footprint; injection, schemas and governance all unowned |
| LLM architecture | Topic 4 | **Good.** Retry and admission inversions are named |
| App architecture | Topics 1, 2 | **Good.** Several statuses now stale in Ponder's favour |
| Exports including the PDF | Topic 11 | **Partial.** No item requires provenance on any export; the PDF path has no item at all |
| Console and its features | Topic 12 | **Partial.** Console itself is complete; the registry describing it is inverted |
| Legal, Europe | Part III, 11 items | **Substantially right.** One substantive AI Act correction, two inventory omissions |
| Legal, United States | None | **Absent.** No United States instrument is named anywhere |
| Security | Topic 13 | **Partial.** Design good; throttling, transport, headers, CORS, scanning and the key-returning endpoint all unowned |
| Research usage | Topic 15 | **Partial.** Claim-honesty items exist; evidence adequacy and corpus recency do not |
| Policy | None | **Absent.** No intended-use, out-of-scope or acceptable-use statement exists |

### 4.3 The nine contested items, reconciled

Where two lanes reached different conclusions, both readings are kept and the reconciliation is
stated. In six of the nine the disagreement was productive: the lanes were reading different parts of
the same subject and the union is sharper than either call.

| Item | Reconciled | Basis |
|---|---|---|
| `A-02` | **open** | Both substantive calls agree; the third entry was a record correction, that roadmap line 863 reads "the heatmap (P-07)" where the heatmap is `P-06` |
| `H-17` | **partial** | The AOP-relationship reader was fixed independently and raises on a missing value; the defect survives in the KER-from-native-JSON path alone |
| `H-23` | **open, content recovered** | The elided §4B example is recovered in full and quoted; the item asks to commit the source and build two fixtures, which is unbuilt |
| `P-11` | **partial, and it spawned a P0** | The client fix is real; the claimed CI guard does not exist; and the server-side authorisation gap turned "nobody can cancel" into "anybody can cancel anybody" |
| `P-17` | **open, widened** | Three further false claims since the AOP work; the second lane abstained explicitly |
| `P-24` | **partial** | Verified centrally: the no-standing and development-status statements are present at `AboutPanel.tsx:89-91` and `:154-157`, the benchmark and stability statement is absent from the whole front end, and none is a shared constant, so both renderers and the Docs page carry none |
| `R-07` | **partial** | The content-addressed cache landed and is live-verified (962 rows, 241 of 241 digests agree); the consumer did not, since `pinned_sha` has no production caller |
| `R-20` | **open** | The harness, the make target and the test directory are all absent; the citation half shipped, which is a separate clause |
| `S-07` | **partial, priority understated** | Three of four statements exist on one surface; it is also the AI Act literacy artefact and the FTC Section 5 exposure, so P2 is too low |

### 4.4 Corrections to the record

The lanes returned **142 corrections**, against 45 in the previous pass. They fall into four classes,
and the distinction matters for how the roadmap should be maintained.

**Class 1, drifted locators (the majority).** The tree is far ahead of the last commit, so line
numbers in status lines move constantly. These are mechanical and are listed per lane in the lane
reports.

**Class 2, statuses that are stale in Ponder's favour.** `R-07`'s cache is keyed by digest, so the
roadmap's stated reason for replay being unsound is wrong. The migration mechanism is a numbered
fail-loud runner and not seven swallowed `ADD COLUMN` statements. `R-11`'s divergence has narrowed
materially. `S-02`'s clause (a) passes today and the module the roadmap says does not exist is in the
tree. `A-13`'s stressor claim is wrong: stressors are parsed on both paths. `A-10`'s ontology claim is
wrong: AOP-Wiki publishes 1,121 annotations Ponder does not read. `H-01`'s and `H-02`'s premises are
now verified against two editions. `H-12`'s manifest already exists at AOP level. `P-06`'s and
`P-07`'s stated blockers have both lapsed. `H-07`'s spelling criticism is wrong against 2.6 and right
against 2.8.

**Class 3, statuses that are stale against Ponder.** These are the ones that cost. The verification
basis says no test suite was executed; it runs. `R-05` is recorded done and `corpus_manifest` holds
zero rows. `P-16` and `R-50` describe a test runner that was never committed, and `R-50` as written
has nothing to fix. `A-05`'s second pass records 917 passed and 0 failed where the measurement is 865
passed, 2 failed, 53 errors, over fixtures that do not exist. `P-10` and Part II item 8 assert that no
endpoint returns a key to the browser, and one does. `R-32`'s baseline is described as committed and
is untracked. `L-07`'s transitional period never applied.

**Class 4, the roadmap contradicting itself.** The priority queue lists `P-11` as open at line 222 and
`P-09` as open at line 353 while topic 12 marks `P-11` done at line 1068 and `P-09` partial at line
1147: the queue was not regenerated after the implementation pass. Two `D-nn` namespaces collide, since
the decisions log and the data-layer items both number from `D-01`, and one roadmap paragraph cites both
in one sentence. The decisions log itself now carries two `D-11` entries and two `D-12` entries, so one
status citation resolves ambiguously.

**Recommendation on maintenance.** Three of the four classes are mechanical and two are avoidable. Land
the tree so locators stop drifting, generate the priority queue from the item blocks instead of
maintaining it by hand, and give the decisions log a distinct prefix. Those three changes remove most of
this audit's correction load from the next one.

## 5. The roadmap delta: 187 new items

Each lane proposed items under its own tag; they are renumbered here into the roadmap's historical
prefix scheme, continuing each series from its current maximum. The crosswalk below is the mapping.
Full text, with `*Change:*` and `*Accept:*` in the roadmap's form, is in each lane report under the
lane identifier.

**Assigned ranges.** The prefix is the historical track name and not a statement about subject matter,
which is the convention the roadmap already adopted.

| Prefix | Track | New range | Count | P0 |
|---|---|---|---|---|
| `R` | Engine, retrieval, reproducibility, agents and prompts | R-51 to R-81 | 31 | 11 |
| `V` | Inference and causal validity | V-12 to V-25 | 14 | 3 |
| `H` | Handbook fidelity | H-25 to H-40 | 16 | 5 |
| `A` | AOP level and AOP export | A-16 to A-33 | 18 | 3 |
| `S` | Validation, benchmarking, documentation and policy | S-15 to S-46 | 32 | 9 |
| `P` | Front end, platform and security | P-29 to P-72 | 44 | 11 |
| `D` | Data layer, grounding provenance and persistence | D-8 to D-24 | 17 | 6 |
| `O` | Deployment and operations | O-8 to O-10 | 3 | 2 |
| `L` | Legal, licensing and regulatory | L-12 to L-23 | 12 | 1 |
| | **Total** | | **187** | **51** |

**A caution on the P0 count.** Eighty-five P0 items is not a work plan, and P0 in this roadmap means
"blocks the goal it sits under" and not "urgent". Many of the new P0s are small: committing two
fixtures, one line of f-string, a file mode, stripping one field from one response. Section 7 gives
the order that matters.

### 5.1 Crosswalk, lane identifier to roadmap identifier

| New id | P | Eff | Lane | Lane id | Title |
|---|---|---|---|---|---|
| `A-16` | P0 | S | AOP layer | `AO-01` | The AOP fixtures the whole AOP suite reads are absent from the tree |
| `A-17` | P0 | M | AOP layer | `AO-02` | An AOP evaluation carries no run fingerprint |
| `A-18` | P0 | S | AOP layer | `AO-03` | The AOP page asserts a lossless export when the manifest is empty |
| `A-19` | P1 | S | AOP layer | `AO-04` | The one §4B confidence call never sees a verbatim quote |
| `A-20` | P1 | S | AOP layer | `AO-05` | A rejected essentiality extraction is recorded as no evidence |
| `A-21` | P1 | S | AOP layer | `AO-07` | The exported licence is hardcoded and the ingested one is misfiled |
| `A-22` | P1 | S | AOP layer | `AO-08` | point-of-contact and authors are in the snapshot and are not parsed |
| `A-23` | P1 | M | AOP layer | `AO-09` | The AOP export bundle carries no key events and no relationships |
| `A-24` | P1 | M | AOP layer | `AO-11` | §4C can present a shared statement as independent support twice |
| `A-25` | P1 | S | AOP layer | `AO-13` | Surface the ingested key-event measurement methodology |
| `A-26` | P1 | S | AOP layer | `AO-15` | The declared Python floor is wrong |
| `A-27` | P1 | M | AOP layer | `AO-17` | Ingest the ontology terms AOP-Wiki already publishes for key events |
| `A-28` | P2 | M | AOP layer | `AO-06` | The AOP derivation has no budget and reports no spend |
| `A-29` | P2 | M | AOP layer | `AO-10` | The aop_stressors topic has no producer beyond a name |
| `A-30` | P2 | S | AOP layer | `AO-12` | docs/DECISIONS.md has duplicate identifiers D-11 and D-12 |
| `A-31` | P2 | S | AOP layer | `AO-14` | Schema content neither parsed nor exported |
| `A-32` | P2 | S | AOP layer | `AO-16` | Twenty-two unit tests depend on untracked data through a cwd-relative glob |
| `A-33` | P2 | L | AOP layer | `AO-18` | The key-event to quantification-method catalogue |
| `D-8` | P0 | M | Data exports | `DX-01` | Re-verify every stored span against its source body, as a standing check |
| `D-9` | P0 | S | Data exports | `DX-02` | Put the document digest on the span |
| `D-10` | P0 | S | Data exports | `DX-03` | Commit the test fixtures and author the two absent AOP fixtures |
| `D-11` | P0 | M | Data exports | `DX-04` | An export provenance block, mandatory on every artefact |
| `D-12` | P0 | M | Data exports | `DX-05` | Mark bank-reused evidence in every export, including the reference list |
| `D-13` | P0 | S | Data exports | `DX-07` | Attribute a validation to a person |
| `D-14` | P1 | S | Data exports | `DX-06` | Fix verify_corpus.py --refetch and give it a test |
| `D-15` | P1 | S | Data exports | `DX-08` | Bound and relocate the grounding-diagnostics output |
| `D-16` | P1 | S | Data exports | `DX-09` | Pin the replay to the recorded revision |
| `D-17` | P1 | M | Data exports | `DX-10` | A KER-level declared lossy-field manifest, and stop the AOP page claiming nothing is lost |
| `D-18` | P1 | M | Data exports | `DX-11` | Round-trip the KER export |
| `D-19` | P1 | M | Data exports | `DX-12` | Split the cache out of the evaluation database |
| `D-20` | P1 | M | Data exports | `DX-16` | A regenerable census with a meta sidecar |
| `D-21` | P2 | S | Data exports | `DX-14` | Include the XML and the report in the KER bundle |
| `D-22` | P2 | XS | Data exports | `DX-15` | Declare an omitted applicability element instead of dropping it |
| `D-23` | P2 | S | Data exports | `DX-17` | Record which snapshot a stored evaluation was grounded against |
| `D-24` | P3 | XS | Data exports | `DX-13` | Name the KER page bundle after the evaluation |
| `H-25` | P0 | S | Handbook | `HB-01` | The exported report attributes the Handbook's rubric to Becker Table 1 |
| `H-26` | P0 | M | Handbook | `HB-02` | The descriptor constants are drawn from two Handbook editions while claiming one |
| `H-27` | P0 | S | Handbook | `HB-03` | The empirical defining questions are a paraphrase published as verbatim |
| `H-28` | P0 | S | Handbook | `HB-15` | prompts.py requires Python 3.12 while pyproject.toml declares 3.11 |
| `H-29` | P0 | S | Handbook | `HB-16` | tests/fixtures/aop/ is empty and 53 tests error |
| `H-30` | P1 | M | Handbook | `HB-04` | Handbook roll-up mode is declared the default and reaches no artefact |
| `H-31` | P1 | S | Handbook | `HB-05` | <handbook-version> is exported as a version-less constant |
| `H-32` | P1 | S | Handbook | `HB-06` | modulating_factors publishes §3I; the section is §3H |
| `H-33` | P1 | S | Handbook | `HB-07` | The §3D subsections render in the wrong order |
| `H-34` | P1 | S | Handbook | `HB-08` | The four §3I subtopics share one section string and all claim Annex 2 |
| `H-35` | P1 | M | Handbook | `HB-09` | Handbook Table 5 and Table 4 are not rendered in their recommended formats |
| `H-36` | P1 | S | Handbook | `HB-10` | Restore the §4C-ii concordance clarification on the empirical axis |
| `H-37` | P1 | S | Handbook | `HB-11` | A test that locks the 16 handbook_section strings against a source |
| `H-38` | P2 | S | Handbook | `HB-12` | §3F elements i and iv, and the Handbook's own mis-numbering |
| `H-39` | P2 | S | Handbook | `HB-13` | H-16's missing acceptance criterion, from Annex 1 footnote 4 |
| `H-40` | P2 | S | Handbook | `HB-14` | Methodology and heading inconsistencies in the KER report |
| `L-12` | P0 | S | Legal security | `LS-35` | prompts.py does not parse on the Python version pyproject.toml declares |
| `L-13` | P1 | S | Legal security | `LS-19` | Ponder does not identify itself to Europe PMC or to NCBI |
| `L-14` | P1 | S | Legal security | `LS-22` | No determination exists that the United States instruments do not apply |
| `L-15` | P1 | S | Legal security | `LS-24` | S-03, S-04 and D-06 are human-subjects studies with no ethics step |
| `L-16` | P1 | S | Legal security | `LS-25` | No incident-response procedure and no way to meet the 72-hour notification duty |
| `L-17` | P1 | S | Legal security | `LS-27` | The terms do not disclaim regulatory use, and nothing names the trigger that ends the research exclusion |
| `L-18` | P1 | S | Legal security | `LS-28` | Release gate G5 has no legal sign-off step |
| `L-19` | P1 | S | Legal security | `LS-41` | O-07's acceptance covers reads and leaves four write routes unscoped |
| `L-20` | P2 | S | Legal security | `LS-23` | No accessibility conformance report, which is what a partner's procurement asks for |
| `L-21` | P2 | S | Legal security | `LS-26` | LGPD is not addressed, though the owner's own backlog names it at notes.md:19 |
| `L-22` | P2 | S | Legal security | `LS-40` | /openapi.json, /docs and /redoc are exempt from the policy middleware |
| `L-23` | P2 | S | Legal security | `LS-42` | A failed decryption is indistinguishable from an absent key |
| `O-8` | P0 | M | LLM framework | `LLM-04` | No per-account rate limit, quota or concurrency cap |
| `O-9` | P0 | S | Legal security | `LS-33` | No rate limit, lockout or failed-attempt accounting on the authentication surface |
| `O-10` | P1 | S | LLM framework | `LLM-10` | Bound top_k and the gather conversation |
| `P-29` | P0 | S | Interface | `UX-01` | Human validations and rating overrides are attributed to a hardcoded string |
| `P-30` | P0 | S | Interface | `UX-02` | A partial run can be exported as an AOP-Wiki page against the interface's own statement |
| `P-31` | P0 | S | Interface | `UX-03` | The two routes that clear a partial run have no caller in the interface |
| `P-32` | P0 | S | Interface | `UX-04` | The front-end typecheck and build both fail, so CI has not passed since the tests landed |
| `P-33` | P0 | S | Interface | `UX-05` | Two committed test fixtures are absent from the tree, disabling 58 front-end cases and 32 backend tests |
| `P-34` | P0 | S | Legal security | `LS-31` | GET /jobs/{job_id} returns the caller's provider API key, and the three job routes have no owner check |
| `P-35` | P0 | S | Legal security | `LS-32` | data/ artefacts are created world-readable, and the database holds live session tokens |
| `P-36` | P0 | S | Legal security | `LS-34` | No transport security, no security headers, and a wildcard CORS policy |
| `P-37` | P0 | S | Visualisation | `VZ-01` | The AOP overall-assessment screen omits quantitative understanding |
| `P-38` | P0 | M | Visualisation | `VZ-02` | The AOP page exports the non-Handbook roll-up and omits the three Handbook calls |
| `P-39` | P0 | S | Visualisation | `VZ-15` | Restore the frontend test runner, the config and the shape fixture |
| `P-40` | P1 | S | Interface | `UX-06` | Assembling an AOP that has been assembled before fails silently |
| `P-41` | P1 | M | Interface | `UX-07` | 74 of 75 form controls have no accessible name |
| `P-42` | P1 | S | Interface | `UX-08` | No overlay or menu in the interface can be dismissed from the keyboard |
| `P-43` | P1 | XS | Interface | `UX-09` | The clickable wordmark is a navigation control no keyboard can reach |
| `P-44` | P1 | XS | Interface | `UX-10` | The AOP exports are gated on signed_in while the interface says export |
| `P-45` | P1 | XS | Interface | `UX-11` | Every AOP-Wiki page export downloads as sample.zip |
| `P-46` | P1 | XS | Interface | `UX-18` | The About panel claims a configurable LLM provider the code no longer has |
| `P-47` | P1 | S | Legal security | `LS-36` | Ten known-vulnerable frontend dependencies, and no vulnerability check has ever run |
| `P-48` | P1 | S | Legal security | `LS-37` | Grounding diagnostics write third-party full text and raw model output to a predictable world-readable path on every run |
| `P-49` | P1 | S | Legal security | `LS-38` | Bring-your-own-key is not mandatory, so a public instance bills every tester to the owner |
| `P-50` | P1 | M | Legal security | `LS-39` | No prompt-injection boundary for retrieved or user-authored text |
| `P-51` | P1 | S | Legal security | `LS-43` | Gate G5 has no security review step |
| `P-52` | P1 | M | Visualisation | `VZ-03` | Build the P-06 heatmap on the encoding system of VZ-05 |
| `P-53` | P1 | M | Visualisation | `VZ-04` | No single place defines what a colour means |
| `P-54` | P1 | M | Visualisation | `VZ-05` | An ordinal rating must survive greyscale and colour-vision deficiency |
| `P-55` | P1 | S | Visualisation | `VZ-06` | The KER graph places not-assessed on the rating ramp |
| `P-56` | P1 | S | Visualisation | `VZ-07` | One grey means two things and the stale dash erases the indirect dash |
| `P-57` | P1 | M | Visualisation | `VZ-08` | An exported figure carries no legend, no caption and no provenance |
| `P-58` | P1 | M | Visualisation | `VZ-09` | PRISMA is stored as a flow and rendered as neither |
| `P-59` | P1 | M | Visualisation | `VZ-13` | The explorer paints AOP-Wiki's ratings in Ponder's rating colours |
| `P-60` | P2 | S | Interface | `UX-12` | features.ts marks three shipped AOP surfaces as shells and promises a placeholder none renders |
| `P-61` | P2 | S | Interface | `UX-13` | Failures are caught and discarded in five places on the interface |
| `P-62` | P2 | S | Interface | `UX-14` | A general feedback path beyond the failure panel |
| `P-63` | P2 | XS | Interface | `UX-15` | aopwikiCoverage.ts is dead and NetworkGraph.tsx is not |
| `P-64` | P2 | XS | Interface | `UX-16` | The explorer tells the user it is loading a release it has not read |
| `P-65` | P2 | M | Interface | `UX-17` | A capability-contract test between the interface and the policy table |
| `P-66` | P2 | XS | Interface | `UX-19` | A visitor who cannot have an account is not told so |
| `P-67` | P2 | S | Visualisation | `VZ-10` | Rating pills are shown without a visible axis key |
| `P-68` | P2 | S | Visualisation | `VZ-11` | The rating triad is spent decoratively on the public page |
| `P-69` | P2 | S | Visualisation | `VZ-12` | Decide the fate of the two orphaned visual components |
| `P-70` | P2 | M | Visualisation | `VZ-14` | The explorer canvas has no text alternative |
| `P-71` | P2 | S | Visualisation | `VZ-16` | A figure caption states what the figure shows |
| `P-72` | P3 | S | Visualisation | `VZ-17` | Two landing palettes are in the tree with no recorded decision |
| `R-51` | P0 | S | Architecture | `CS-01` | prompts.py:1033 does not compile on the declared minimum Python |
| `R-52` | P0 | S | Architecture | `CS-02` | Cancelling during topic generation raises NameError |
| `R-53` | P0 | M | Architecture | `CS-03` | One DuckDB connection shared by every thread, three behaviours across the declared range |
| `R-54` | P0 | S | Architecture | `CS-04` | GET /jobs/{job_id} returns the caller's provider API key and the job routes have no owner check |
| `R-55` | P0 | S | LLM framework | `LLM-01` | The admission gate admits unmetered when its ledger is unwritable |
| `R-56` | P0 | S | LLM framework | `LLM-02` | topic_engine._ACTIVE_MODEL is a process global shared by concurrent runs |
| `R-57` | P0 | S | LLM framework | `LLM-03` | A topic whose call failed is published as a finding about the literature |
| `R-58` | P0 | M | LLM framework | `LLM-05` | Per-run token and latency accounting on the record |
| `R-59` | P0 | M | LLM framework | `LLM-06` | Frame every untrusted block in every prompt |
| `R-60` | P0 | L | LLM framework | `LLM-07` | Build the frozen-evidence evaluation harness |
| `R-61` | P0 | S | LLM framework | `LLM-08` | Make the prompt bundle hash cover the instruction, not only the builder |
| `R-62` | P1 | M | Architecture | `CS-05` | SSE progress stream is destructive, unreplayable and has no heartbeat |
| `R-63` | P1 | S | Architecture | `CS-06` | The application configures no logging, so every log.info is discarded |
| `R-64` | P1 | S | Architecture | `CS-07` | No shutdown path: in-flight jobs are killed and the WAL is never checkpointed |
| `R-65` | P1 | S | Architecture | `CS-08` | Report and export endpoints render synchronously on the event loop |
| `R-66` | P1 | S | Architecture | `CS-09` | tests/fixtures/aop/ is an empty directory so 53 tests error at setup |
| `R-67` | P1 | S | Architecture | `CS-10` | The unit suite meters its fake LLM calls against the installation's rate-limit ledger |
| `R-68` | P1 | S | Architecture | `CS-11` | /health is a constant and there is no readiness probe |
| `R-69` | P1 | S | Architecture | `CS-12` | 39 settings, 15 documented, five of those read nowhere |
| `R-70` | P1 | M | Architecture | `CS-13` | No serving path for the built frontend and no deployment artefact of any kind |
| `R-71` | P1 | S | Architecture | `CS-16` | retrieval_specs and corpus_manifest are empty on every stored record |
| `R-72` | P1 | S | LLM framework | `LLM-09` | Commit the test fixtures the evaluation items depend on |
| `R-73` | P1 | S | LLM framework | `LLM-11` | Give the reviewer its own model and let it report that it failed |
| `R-74` | P1 | S | LLM framework | `LLM-12` | Give the AOP layer its own system instruction |
| `R-75` | P1 | M | LLM framework | `LLM-13` | A written prompt-governance model |
| `R-76` | P2 | S | Architecture | `CS-14` | A new httpx.Client per Europe PMC call |
| `R-77` | P2 | S | Architecture | `CS-15` | _jobs grows without bound and every job's state dies with the process |
| `R-78` | P2 | S | Architecture | `CS-17` | ruff check is red on the unmodified tree so R-35 cannot land as written |
| `R-79` | P2 | M | Architecture | `CS-18` | Process-global settings let one user's save change every concurrent run |
| `R-80` | P2 | S | LLM framework | `LLM-14` | Use strict structured output where a schema exists |
| `R-81` | P3 | S | LLM framework | `LLM-15` | Refresh the test conftest's provider pin |
| `S-15` | P0 | S | Statistics | `ST-01` | Withdraw the reproducibility sentence from every exported report until it is re-measured |
| `S-16` | P0 | M | Statistics | `ST-02` | Rewrite S-03's unit, axis list and reference definition against what the snapshot publishes |
| `S-17` | P0 | S | Statistics | `ST-03` | Publish the reference's own internal consistency as the measured ceiling |
| `S-18` | P0 | S | Toxicology | `TX-01` | No intended-use, out-of-scope or acceptable-use statement exists |
| `S-19` | P0 | S | Toxicology | `TX-02` | Version identity is incoherent across VERSIONS.md, the git tags and the code |
| `S-20` | P0 | M | Toxicology | `TX-03` | The AOP-Wiki export gate measures retrieval failure, not evidence adequacy |
| `S-21` | P0 | S | Toxicology | `TX-04` | The concordance re-read's same-experiment determination is counted and then discarded |
| `S-22` | P0 | S | Toxicology | `TX-10` | prompts.py does not compile on the declared minimum Python version |
| `S-23` | P0 | S | Toxicology | `TX-11` | 54 tests cannot run because tests/fixtures/ was never committed |
| `S-24` | P1 | S | Statistics | `ST-04` | Every published proportion carries its n and an interval |
| `S-25` | P1 | S | Statistics | `ST-05` | Stop writing evidence_confidence on new records, and change the two tests that lock it in |
| `S-26` | P1 | M | Statistics | `ST-06` | Render the per-rating evidence block in every exported document |
| `S-27` | P1 | S | Statistics | `ST-07` | Replace the vote agreement percentage with the vote itself |
| `S-28` | P1 | M | Statistics | `ST-08` | Commit the sample-size and power calculation instead of asserting n |
| `S-29` | P1 | S | Statistics | `ST-09` | An agreement coefficient is never reported without its marginals and signed difference |
| `S-30` | P1 | S | Statistics | `ST-10` | R-20's ordinal-distance threshold must count abstention flips |
| `S-31` | P1 | S | Statistics | `ST-11` | Commit the test fixtures the suite requires, or skip the tests that need them |
| `S-32` | P1 | S | Statistics | `ST-12` | A review whose calls did not run cannot enter any denominator |
| `S-33` | P1 | M | Toxicology | `TX-05` | Study-record species is free text, so concordance cannot be aggregated or domain-matched |
| `S-34` | P1 | S | Toxicology | `TX-06` | Widen H-19's acceptance criterion to the report renderers |
| `S-35` | P1 | S | Toxicology | `TX-07` | Widen P-21 to the README, ARCHITECTURE and the Docs page |
| `S-36` | P1 | S | Toxicology | `TX-08` | The Docs page topic table lists twelve of sixteen registered topics |
| `S-37` | P1 | S | Toxicology | `TX-09` | The Docs page gives opposite answers on whether tables and figures are indexed |
| `S-38` | P1 | M | Toxicology | `TX-12` | The unit suite reads untracked live run output by CWD-relative path |
| `S-39` | P1 | S | Toxicology | `TX-13` | Exports lose the human-validated fraction and evidence_confidence is stored uncapped |
| `S-40` | P1 | M | Toxicology | `TX-14` | There is no citation and attribution policy and the two citation instructions disagree |
| `S-41` | P1 | M | Toxicology | `TX-16` | A-12's method record needs a validation tier vocabulary and a demonstration-domain field |
| `S-42` | P1 | S | Toxicology | `TX-17` | A-13's extraction contract must reject downstream causation and carry the chemical registry and tested form |
| `S-43` | P1 | M | Toxicology | `TX-18` | The retrieved corpus is severely recency-skewed and the relaxed plausibility window does not repair it |
| `S-44` | P1 | M | Toxicology | `TX-20` | No workflow step requires the human decision three surfaces say is required |
| `S-45` | P2 | S | Toxicology | `TX-15` | The methodology bundle is a frozen snapshot of a superseded tree |
| `S-46` | P2 | S | Toxicology | `TX-19` | The landing page claims Handbook fidelity 'line by line' |
| `V-12` | P0 | M | Causality | `CA-01` | Write the KER estimand: a generated claim block in every report |
| `V-13` | P0 | M | Causality | `CA-02` | Record whether the evidence can separate mediation from parallel induction |
| `V-14` | P0 | S | Causality | `CA-03` | Promote empty_reason to an evidence_state enum carrying counter_only |
| `V-15` | P1 | M | Causality | `CA-04` | Publish the per-axis evidence profile as an advisory block |
| `V-16` | P1 | S | Causality | `CA-05` | Declare the absence of a risk-of-bias assessment in the output and documentation |
| `V-17` | P1 | M | Causality | `CA-06` | Measure and publish source overlap between linked KER assessments |
| `V-18` | P1 | S | Causality | `CA-07` | State the refusal to aggregate an AOP-level ordinal as a position |
| `V-19` | P1 | M | Causality | `CA-08` | Extract and render named alternative causes of the downstream key event |
| `V-20` | P1 | M | Causality | `CA-09` | Add the human-relevance step of the IPCS mode-of-action framework |
| `V-21` | P1 | S | Causality | `CA-10` | Correct the public claim about the implemented framework |
| `V-22` | P1 | S | Causality | `CA-11` | Restore the AOP test fixtures |
| `V-23` | P2 | M | Causality | `CA-12` | Evidence-set leave-one-out and selection-cap sensitivity |
| `V-24` | P2 | S | Causality | `CA-13` | Design-by-conclusion cross-tabulation per axis |
| `V-25` | P2 | M | Causality | `CA-14` | Publish the quantitative-object census across assessed KERs |

## 6. Release gates, revisited

The sequencing rule stands: pin the inputs, fix what is silently broken, then measure, then extend.
Four changes follow from this audit.

| Gate | Status | Change |
|---|---|---|
| **G1, code under control** | **not met** | Add the Python floor and the test fixtures. `R-35`'s own acceptance clause is unsatisfiable as written, because `ruff` is red today with 111 findings including one invalid-syntax and four undefined names: pin the rule set and clear it before adding the job, or the gate lands red on its first run |
| **G2, inputs pinned** | **not met** | The roadmap's stated reason for replay being unsound is wrong, and replay is unsound anyway. Add the pinned-revision consumer to this gate: the cache is keyed by digest and nothing passes the pin |
| **G3, evidence path honest** | partial | Add the span re-verification check and the bank-reuse marking; both are now measured defects and not hypotheses |
| **G4, stability measured, estimand stated** | **cannot be passed as written** | `R-22` specifies sampling-frame quantities and calls them an estimand, and the gate presumes a multiplication across KERs that the code correctly refuses to perform. The gate needs the causal-claim statement from section 3.2 and the documented refusal, not the item it currently names |
| **G5, fit to be used by others** | **incomplete** | Add: the job-payload key and the three owner checks; the file modes; the Python floor; login throttling; TLS and security headers; the Article 2(6) determination before the Article 50 marking; the policy layer; a pre-launch security review; and a legal sign-off. G5 currently has neither a security review nor a legal step |

**One gate is proposed.** Nothing in the five gates asserts that a published artefact can be traced to
the code and corpus that produced it, which is the condition that distinguishes a research instrument
from a text generator, and which findings 2.5, 2.6 and 3.12 show is currently unmet:

> **G6, artefacts are traceable.** Every export carries the run fingerprint, the corpus hash, the
> prompt-bundle hash and the segmenter version; every span carries the digest of the document it was
> cut from; every published proportion carries its n; and no claim surface attributes a rubric to a
> source that is not its source.

## 7. The recommended sequence

Grouped by what each group buys, with the measured evidence for the ordering. Effort figures are the
lanes' estimates.

**Group 1, make the project checkable. About three days, and nothing else should start first.**
Commit the two AOP fixtures and the golden-span fixture (hours, unblocks 54 tests and restores the
acceptance evidence for the entire December pass). Fix the f-string so the code imports on the version
it declares, and add a CI matrix entry for that version (one line each). Declare `pytz`. Commit a lock
file. Declare the front-end test runner and commit its configuration. Pin the linter's rule set and
clear it. Then add the backend test job, `ruff`, the front-end typecheck, build and tests to CI. The
case for this group being first is empirical: the suite had never been run, running it cost half an
hour, and it surfaced three defects a gate would have caught, one of which breaks authentication under
the declared dependency set.

**Group 2, close the exposures a public URL creates. About two days.** Strip the provider key from the
job payload and add owner checks to the three job routes. Fix the file modes under `data/`. Add login
throttling. These are small and they are the difference between an instance that can be shared and one
that cannot.

**Group 3, make artefacts traceable. About one to two weeks.** The provenance producer across all five
renderers. The span digest and standing re-verification. The pinned-revision consumer. The bank-reuse
marking. Validation attributed to a person, with the client, the handlers and the schema changed
together, since fixing the schema alone yields a populated column of `ui-user`.

**Group 4, withdraw what is not true. About two days, and it can run in parallel with anything.** The
reproducibility sentence. The Becker attribution in both report renderers. The stale provider claims in
the Docs page, README and architecture document. The two false export statements in the interface. The
`features.ts` inversions. The AOP page's lossless claim, its licence and its authors. The version
identity. Each of these is a sentence or a constant, and together they are most of what a peer reviewer
would challenge.

**Group 5, make it deployable. About one week.** The thread-local cursor and the exact store pin.
Application logging. A shutdown hook. A readiness endpoint. The serving path and the container. The
declared concurrency ceiling and the per-user caps.

**Group 6, then measure.** The frozen-evidence replay harness, after the trustworthy arm identifier and
the committed fixtures. Then stability and grounding. Then blinding, the reference definition, the
pre-registration, the benchmark and the negative controls, with the reference's own ceiling now
available from the snapshot at no cost.

**Group 7, then extend.** The policy layer and the intended-use statements, which gate nothing
technically and gate everything reputationally. The causal-claim statement and the refutation pole. The
Handbook edition decision and the section strings. The AOP run fingerprint, the Annex 1 tables and the
entity export. The key-event method catalogue, starting with the 605 key events whose method text is
already ingested and discarded. The visual encoding system, and the weight-of-evidence matrix on top of
it.

**What not to do.** Do not raise the retrieval caps to address the evidence-adequacy finding: the
corpus is 150 of 156 papers from two years against a 15-year window, so raising caps multiplies the same
ordering. Do not build identification machinery over the AOP graph. Do not generate a benchmark number
before blinding lands. Do not adopt a permissive licence as a temporary measure; that move is
irreversible. Do not delete the five uncollectable front-end test files to make the build green, which
is the fastest route to a green pipeline and discards the lane-layout and essentiality invariants.

## 8. The limits of this audit

Stated as plainly as the roadmap states its own.

- **No run.** No pipeline run, no provider call, no network call. Every statement about what a current
  Ponder assessment produces is a reading of code, and the two stored assessments any lane could examine
  were produced by code five weeks older than the tree.
- **No load test.** The concurrency findings are measured at the library layer and traced through the
  code path, not observed against concurrent users.
- **No rendered surface.** No browser and no headless renderer, so colour findings are computed from
  source hex literals and colorimetric simulation, layout findings from source geometry, and figure page
  fit at A4 is not assessed.
- **No demonstrated exploit.** No instance was started and no request was sent. `.env` is masked, so
  whether authentication is enabled and whether a default admin password is set are unknown.
- **The embedding path is uncovered.** Every suite run stubbed `sentence-transformers`, so the 865
  passes exclude it.
- **Fifty-four tests did not execute anywhere**, including the acceptance tests for `A-01`, `A-04`,
  `A-05`, `A-09`, `H-12` and `P-09`. No lane reconstructed the fixtures, on the reasoning that an invented
  fixture tests the reconstruction and not the committed acceptance evidence. Every status call resting
  on those tests is a reading of code and is labelled partial for that reason.
- **Handbook verification is edition-bounded.** Two editions were obtained and machine-diffed; one
  referenced edition was not, and its one outstanding fragment is identified as such.
- **Legal dates are secondary.** The AI Act, Digital Omnibus and accessibility-rule positions rest on
  December 2026 commentary and summaries, not on the Official Journal and Federal Register, and are
  flagged for counsel.
- **Agreement coefficients need re-checking.** Two were implemented by hand because the standard package
  would not install.
- **Coverage is uneven by design.** `backend/api/app.py` is 207 KB with 94 route handlers and was read by
  targeted line reference in every lane, so further unfiltered serialisations of internal state of the
  kind found in finding 2.3 may exist. That is named as the largest single gap in this audit.

## 9. The one-sentence version

Ponder's engine, Handbook scholarship and AOP design are in better condition than the roadmap credits,
its delivery layer and its claim surface are in worse condition, and the single change that would do
most for both is to commit two test fixtures and one line of syntax so that the project can check
itself before it tells anyone else what it can do.
