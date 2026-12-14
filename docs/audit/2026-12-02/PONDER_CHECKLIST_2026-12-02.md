# Ponder, development checklist from the 2026-12-02 audit
> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.

Every task below is an action item extracted from one of the thirteen audit documents, with a
reference back to the document, the section and the line it came from. Nothing here is new: it is the
audit's findings turned into something that can be worked through and ticked off.

**187 tasks**, from 12 documents. 51 are P0, which in this roadmap means "blocks the goal it sits
under", not "urgent": many are small, and several are a single line of code. Effort is S, M, L or XL
as the specialist who raised it estimated.

**How to read a task.** The first identifier is the lane identifier used inside its source document,
so it can be found there. The second, marked *roadmap*, is the identifier assigned centrally in the
audit for merging into `ROADMAP.md`; the full mapping is in `ponder_new_items_crosswalk.csv`.
*Done when* is the falsifiable acceptance test, so a task is finished when that test exists and
passes, not when the code looks right.

**What is not here.** The 157 items already in the roadmap, of which 156 received a status call in
this audit. Those stay in `ROADMAP.md`; section 4 of the audit lists the 142 corrections to them.
This checklist covers only the work the audit added.

## Where the tasks came from

| Document | What it covers | Tasks | P0 | P1 | P2 | P3 |
|---|---|---|---|---|---|---|
| `lane_architecture.md` | Engine and application architecture | **18** | 4 | 10 | 4 | 0 |
| `lane_llm.md` | LLM framework, prompts and agent architecture | **15** | 8 | 5 | 1 | 1 |
| `lane_interface.md` | Interface, Console and export surfaces | **19** | 5 | 7 | 7 | 0 |
| `HANDBOOK_ALIGNMENT.md` | OECD AOP Developers’ Handbook alignment | **16** | 5 | 8 | 3 | 0 |
| `lane_aop.md` | AOP level, essentiality and KE-to-method quantification | **18** | 3 | 9 | 6 | 0 |
| `CAUSALITY_FRAMEWORK.md` | Formal causal assessment of KERs | **14** | 3 | 8 | 3 | 0 |
| `lane_statistics.md` | Evidence evaluation, measurement and benchmark design | **12** | 3 | 9 | 0 | 0 |
| `lane_visualisation.md` | Visualisation and the visual encoding system | **17** | 3 | 8 | 5 | 1 |
| `lane_data_exports.md` | Grounding engine, data layer and every export path | **17** | 6 | 7 | 3 | 1 |
| `lane_research_usage.md` | Research usage, scientific fitness and policy | **20** | 6 | 12 | 2 | 0 |
| `DEPLOYMENT_SECURITY.md` | Online deployment readiness and security | **13** | 5 | 6 | 2 | 0 |
| `LEGAL_US_EU.md` | Legal and regulatory position, United States and Europe | **8** | 0 | 6 | 2 | 0 |
| | **Total** | **187** | **51** | **95** | **38** | **3** |

`PONDER_AUDIT_2026-12-02.md` raises no task of its own: it is the synthesis, and its section 5 holds
the crosswalk that gives every task below its roadmap identifier.


# Part A. The 51 P0 tasks, in the order to do them

This is section 7 of the audit turned into a worklist. The phases are sequential; within a
phase the order does not matter. Phase 4 can run in parallel with any other phase.


## Phase 1. Make the project checkable

*Nothing else should start first. The suite had never been run; running it cost half an hour and surfaced three defects a gate would have caught.*

**11 tasks** (11×S)

- [ ] **`LS-35`** · P0 · S · roadmap `L-12` · **`prompts.py` does not parse on the Python version `pyproject.toml` declares**
  Either hoist the backslash out of the f-string expression so the module parses on 3.11, or raise `requires-python` to `>=3.12` and say so in the README. Then add a CI matrix entry for the declared minimum so the two can never disagree again.
  *Done when:* `python3.<declared-minimum> -c "import backend.assessment.prompts"` succeeds, and CI runs the unit suite on the declared minimum interpreter; a change that introduces syntax newer than the declared floor turns CI red.
  *Source:* `DEPLOYMENT_SECURITY.md`, §8. New items, in the roadmap's form, line 740

- [ ] **`HB-15`** · P0 · S · roadmap `H-28` · **`prompts.py` requires Python 3.12 while `pyproject.toml` declares 3.11**
  Either raise the floor to `>=3.12` or rewrite the line to avoid the nested escape (extract the dash-joined citation into a local before the f-string).
  *Done when:* a CI job compiles every module under the minimum declared interpreter and fails on any `SyntaxError`; `py_compile` over `backend/` is clean at the declared floor.
  *Source:* `HANDBOOK_ALIGNMENT.md`, §9. New items, line 1050

- [ ] **`HB-16`** · P0 · S · roadmap `H-29` · **`tests/fixtures/aop/` is empty and 53 tests error**
  Commit the fixture.
  *Done when:* `pytest tests/unit` collects and runs with zero errors; the A-01 essentiality-column test and the A-04 adjacency tests execute and pass. ---
  *Source:* `HANDBOOK_ALIGNMENT.md`, §9. New items, line 1063

- [ ] **`AO-01`** · P0 · S · roadmap `A-16` · **The AOP fixtures the whole AOP suite reads are absent from the tree**
  Commit both fixtures. `two_ker_aop.xml` must carry an `<aop>` with one adjacent and one non-adjacent relationship, both key events with an AOP-Wiki id, a `biological-organization-level` on each, and the `aop-reference` entries that give the AOP its number;
  *Done when:* `pytest tests/unit/test_aop_layer.py tests/unit/test_aop_authoring.py tests/unit/test_aop_cancellation.py` collects and runs 75 tests with 0 errors; `git ls-files tests/fixtures/aop` lists both files;
  *Source:* `lane_aop.md`, §10. New items, line 477

- [ ] **`CS-01`** · P0 · S · roadmap `R-51` · **`backend/assessment/prompts.py:1033` does not compile on Python 3.11, the declared minimum**
  Either lift the floor to `>=3.12` in `pyproject.toml` and `target-version = "py312"`, stating 3.12 as the canonical interpreter in the README, or rewrite line 1033 to hoist the nested f-string into a local (`paper_cite = f" \u2014 {citation}" if citation else ""`).
  *Done when:* `tests/unit/test_python_floor.py`, compiles every file under `backend/` with `compile(source, path, "exec")` under the interpreter CI runs, and asserts zero `SyntaxError`;
  *Source:* `lane_architecture.md`, §8. New items, line 865

- [ ] **`DX-03`** · P0 · S · roadmap `D-10` · **Commit the test fixtures and add the two absent AOP fixtures**
  Track `tests/fixtures/` in full; author `two_ker_aop.xml` and `missing_adjacency_aop.xml` to the shapes the three AOP test modules require; add a CI step that fails when a path under `tests/fixtures/` is untracked.
  *Done when:* `git ls-files tests/fixtures \| wc -l` is greater than zero on a clean checkout and `pytest tests/unit` reports 0 errors; a deliberately untracked new fixture fails the CI check.
  *Source:* `lane_data_exports.md`, §8. New items, line 779

- [ ] **`UX-04`** · P0 · S · roadmap `P-32` · **The front-end typecheck and build both fail, so CI has not passed since the tests landed**
  Declare `vitest`, `jsdom`, `@testing-library/react`, `@testing-library/user-event` and `@testing-library/dom`, regenerate the lockfile in the same commit, add `vitest.config.ts` pointing at `src/test/setup.ts`, add a `test` script, and add the missing fixtures (UX-05).
  *Done when:* `rm -rf node_modules && npm ci && npm run typecheck && npm run build && npm test -- --run` succeeds from a clean checkout. CI uses `npm ci`. Measured today as the baseline to beat: typecheck exit 2, 27 errors;
  *Source:* `lane_interface.md`, §7. New items, line 791

- [ ] **`UX-05`** · P0 · S · roadmap `P-33` · **Two committed test fixtures are absent from the tree, disabling 58 front-end cases and 32 backend tests**
  Commit both fixtures. Generate the shape fixture from the backend's own `AopEvaluationRecord.api_payload()` so it cannot drift from the contract, and record in the file how it was generated.
  *Done when:* `npm test -- --run` collects all ten files and `pytest tests/unit/test_aop_authoring.py tests/unit/test_aop_cancellation.py` passes 41 of 41 from a clean checkout.
  *Source:* `lane_interface.md`, §7. New items, line 806

- [ ] **`TX-10`** · P0 · S · roadmap `S-22` · **`prompts.py` does not compile on the declared minimum Python version**
  Either raise the declared floor to `>=3.12` in `pyproject.toml` and the ruff target, or hoist the expression out of the f-string. Prefer the first if 3.12 syntax is wanted elsewhere; state the decision in `DECISIONS.md`.
  *Done when:* a CI job runs `python -m compileall backend/` on the lowest version `requires-python` admits and fails the build on any `SyntaxError`.
  *Source:* `lane_research_usage.md`, §8. New items, line 800

- [ ] **`TX-11`** · P0 · S · roadmap `S-23` · **54 tests cannot run because `tests/fixtures/` was never committed**
  Commit the fixture tree. If `two_ker_aop.xml` no longer exists anywhere, regenerate it from the snapshot and commit it with a note recording the AOP it was cut from.
  *Done when:* on a fresh clone with no untracked files, `pytest tests/unit` collects and runs every test with zero `FileNotFoundError`; CI runs the suite on every push (R-35) so the condition cannot recur.
  *Source:* `lane_research_usage.md`, §8. New items, line 814

- [ ] **`VZ-15`** · P0 · S · roadmap `P-39` · **Restore the frontend test runner, the config and the shape fixture**
  Add the four devDependencies at the versions the 2026-12-01 status names, add a `test` script, restore `frontend/vitest.config.ts` pointing `setupFiles` at `src/test/setup.ts`, and restore the shape fixture under the `_shape_fixture` banner that `src/fixtures/index.ts:40-57` describes.
  *Done when:* `npm run typecheck` exits 0 and `npm run test` collects all ten files and passes; `npm run build` exits 0; CI fails if `tsc --noEmit` exits non-zero.
  *Source:* `lane_visualisation.md`, §7. New items, line 918


## Phase 2. Close the exposures a public URL creates

*Small, and the difference between an instance that can be shared and one that cannot.*

**8 tasks** (2×M, 6×S)

- [ ] **`LS-31`** · P0 · S · roadmap `P-34` · **`GET /jobs/{job_id}` returns the caller's provider API key, and the three job routes have no owner check**
  Hold the job's key outside the serialisable record, in a side map keyed by job id that no endpoint returns, or re-resolve it in the worker from the stored caller. Build the job response from a named allowlist of fields in the manner `_public_user` already uses (`auth.py:54-80`).
  *Done when:* `tests/unit/test_job_routes.py` asserts that no response from any of the three job routes contains any value matching the caller's key, asserted by a grep over the serialised body;
  *Source:* `DEPLOYMENT_SECURITY.md`, §8. New items, in the roadmap's form, line 657

- [ ] **`LS-32`** · P0 · S · roadmap `P-35` · **`data/` artefacts are created world-readable, and the database holds live session tokens**
  Create every file under `PONDER_DATA_DIR` at mode 0600 and the directory at 0700, the way `server_secret` already does with `os.open(..., 0o600)` (`accounts.py:331`). Add a startup check that refuses to serve when any artefact under the data directory is group- or world-readable, naming the file.
  *Done when:* After a fresh start, every file under `PONDER_DATA_DIR` is mode 0600 and the directory is 0700, asserted by a test; a test that `chmod 0644`s the database and starts the backend gets a refusal naming the file;
  *Source:* `DEPLOYMENT_SECURITY.md`, §8. New items, in the roadmap's form, line 679

- [ ] **`LS-33`** · P0 · S · roadmap `O-9` · **No rate limit, lockout or failed-attempt accounting on the authentication surface**
  Add per-address and per-account throttling to `/auth/login`, `/auth/password` and `/auth/register`: a short delay after the first failure, an escalating one after three, and a temporary lock with a stated duration after ten, counted server-side in the store so it survives a restart and cannot be evaded by rotating source addresses alone.
  *Done when:* `tests/unit/test_auth_throttle.py` asserts that the eleventh consecutive failed login for one account within the window is refused with 429 and a message naming the lock duration, that a correct password during the lock is still refused, that the lock expires, and that the refusal message does not reveal whether the account exists.
  *Source:* `DEPLOYMENT_SECURITY.md`, §8. New items, in the roadmap's form, line 698

- [ ] **`LS-34`** · P0 · S · roadmap `P-36` · **No transport security, no security headers, and a wildcard CORS policy**
  Add a response-header middleware setting a Content-Security-Policy with no `unsafe-inline` for scripts, `Strict-Transport-Security` with a one-year max-age, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer` and a restrictive `Permissions-Policy`.
  *Done when:* Every response from the app carries the six headers, asserted by a test over a representative route from each capability class; a cross-origin preflight from an origin not in the allowlist is refused;
  *Source:* `DEPLOYMENT_SECURITY.md`, §8. New items, in the roadmap's form, line 718

- [ ] **`CS-04`** · P0 · S · roadmap `R-54` · **`GET /jobs/{job_id}` returns the caller's provider API key, and the three job routes have no owner check**
  Return an explicit projection of the job (`status`, `progress`, `evaluation_id`, `error`, `cancelled`) and never the whole dict; keep the key out of `_jobs` entirely by holding it in a side map keyed by job id that no route reads.
  *Done when:* `tests/unit/test_job_routes.py`, the `GET /jobs/{id}` response body contains no key material for any field (assert `api_key` absent and no value matching `sk-`), a second account receives 404 on another account's job id for all three routes, and the owner still receives 200.
  *Source:* `lane_architecture.md`, §8. New items, line 883

- [ ] **`LLM-01`** · P0 · S · roadmap `R-55` · **The admission gate admits unmetered when its ledger is unwritable**
  Decide the policy explicitly and record it either way.
  *Done when:* `tests/unit/test_llm_concurrency.py`.
  *Source:* `lane_llm.md`, §7. New items, line 736

- [ ] **`LLM-04`** · P0 · M · roadmap `O-8` · **No per-account rate limit, quota or concurrency cap**
  Three layers, smallest first. (i) A per-user concurrent-run cap enforced at `POST /evaluate` and the AOP job routes, defaulted to 1 and raised per account.
  *Done when:* `tests/unit/test_route_policy.py`. a second concurrent `POST /evaluate` from the same user returns 429 while the first is running; a user whose rolling token budget is exhausted receives 429 with the budget named;
  *Source:* `lane_llm.md`, §7. New items, line 807

- [ ] **`LLM-06`** · P0 · M · roadmap `R-59` · **Frame every untrusted block in every prompt**
  One helper, `prompts.untrusted_block(label, text, *, role)`, used for every interpolation of third-party or user-authored text.
  *Done when:* `tests/unit/test_full_paper_extraction.py`. the rendered dossier prompt wraps `paper_body` and the KER description in the framed block;
  *Source:* `lane_llm.md`, §7. New items, line 853


## Phase 3. Make artefacts traceable

*Without this a Ponder report is a claim about literature that cannot be checked against the literature.*

**9 tasks** (5×M, 4×S)

- [ ] **`AO-02`** · P0 · M · roadmap `A-17` · **An AOP evaluation carries no run fingerprint**
  Add to `AopEvaluationRecord` the same fingerprint block a KER record carries: `prompt_bundle_sha`, model id, code version, and a per-key-event essentiality corpus manifest holding `(ke_id, pmcid, jats_sha256)`. Add the columns to `aop_evaluations` as a numbered migration.
  *Done when:* `tests/unit/test_aop_fingerprint.py`, a derived AOP record carries a non-empty `prompt_bundle_sha`, model id and code version; its essentiality manifest names one `(ke_id, pmcid, jats_sha256)` triple per retrieved paper;
  *Source:* `lane_aop.md`, §10. New items, line 483

- [ ] **`DX-01`** · P0 · M · roadmap `D-8` · **Re-verify every stored span against its source body, as a standing check**
  Add `scripts/verify_spans.py <evaluation_id\|--all>`: for each stored statement, read the cached body (pinned to `span.jats_sha256` once DX-02 lands, else newest), re-chunk with `JatsChunker`, and classify the span as `exact` / `offsets_moved` / `quote_absent` / `paragraph_absent` / `body_absent`.
  *Done when:* `tests/unit/test_verify_spans.py`: a seeded store with one exact span, one whose cached body was replaced by text not containing the quote, and one whose paper is absent, yields exactly one row in each class and exit status 1;
  *Source:* `lane_data_exports.md`, §8. New items, line 752

- [ ] **`DX-02`** · P0 · S · roadmap `D-9` · **Put the document digest on the span**
  Add `jats_sha256: str \| None` to `PassageSpan`, populated at grounding time from `FetchResult.body_digests[pmcid]`; add the column to `statement_bank` in a numbered migration; backfill where the host evaluation's `corpus_digest` holds the paper and leave null otherwise, never guessed.
  *Done when:* `tests/unit/test_span_digest.py`: a newly grounded statement's span carries the digest `FetchResult` recorded for its PMCID; a bank row written from it carries the same value;
  *Source:* `lane_data_exports.md`, §8. New items, line 767

- [ ] **`DX-04`** · P0 · M · roadmap `D-11` · **An export provenance block, mandatory on every artefact**
  Add `backend/synthesis/provenance_block.py` exposing `provenance_rows(record) -> list[tuple[str, str]]` and renderers for Markdown, HTML and XML.
  *Done when:* `tests/unit/test_export_provenance.py`: the fourteen fields of §9.1 appear in all five renderers for a record carrying a full fingerprint;
  *Source:* `lane_data_exports.md`, §8. New items, line 789

- [ ] **`DX-05`** · P0 · M · roadmap `D-12` · **Mark bank-reused evidence in every export, including the reference list**
  In every renderer, tag a reference whose PMCID is in no `pmcids_retrieved` as "reused from KER x; mechanism similarity s; validation status v"; split the reference list into "retrieved for this assessment" and "reused from prior assessments";
  *Done when:* `tests/unit/test_bank_marking.py`: an export built from a record whose statements are all bank-reused renders zero references under "retrieved for this assessment" and names the source KER for each;
  *Source:* `lane_data_exports.md`, §8. New items, line 803

- [ ] **`DX-07`** · P0 · S · roadmap `D-13` · **Attribute a validation to a person**
  As D-06 (add `user_id`, populated from the authenticated caller, historic rows left null), plus: record in the schema note that validations before migration N are unattributed, and make every surface that counts validations state how many are unattributed.
  *Done when:* As D-06, plus a report assertion: an evaluation whose validations are all pre-migration renders "556 validations, none attributable to a named person" and not a count presented as attributed.
  *Source:* `lane_data_exports.md`, §8. New items, line 827

- [ ] **`UX-01`** · P0 · S · roadmap `P-29` · **Human validations and rating overrides are attributed to a hardcoded string**
  Delete `user_session` from all four client payloads and have each handler take the identity from `request.state.caller`, keeping the request field only for the CLI. Render the person's name, and render "a user whose account has since been removed" when the row has no resolvable identity.
  *Done when:* `tests/unit/test_validation_attribution.py` asserts that a validation and an override posted by a signed-in caller store that caller's user id and not the request body's string, that a request body attempting to set another identity is ignored, and that a repository grep for `user_session:` in `frontend/src` returns nothing.
  *Source:* `lane_interface.md`, §7. New items, line 745

- [ ] **`LLM-05`** · P0 · M · roadmap `R-58` · **Per-run token and latency accounting on the record**
  Add `RunMetrics` to `EvaluationRecord`: per stage, call count, prompt tokens, response tokens, wall clock, retries and admission wait. Populate it from the existing `_CallHandle` reconcile path by giving the handle an optional sink that `gated_generate` binds from `stage=`.
  *Done when:* `tests/unit/test_llm_concurrency.py`.
  *Source:* `lane_llm.md`, §7. New items, line 833

- [ ] **`LLM-08`** · P0 · S · roadmap `R-61` · **Make the prompt bundle hash cover the instruction, not only the builder**
  Give `PromptSpec` a `system_instruction` reference and make the hashed text `system + "\n" + rendered_builder`. Add specs for the two reviewers, the two second-read passes and the study-record extraction, and move the `study_extractor` inline literal into `prompts.py` as a named constant.
  *Done when:* `tests/unit/test_prompt_registry.py`. the AST sweep finds zero unregistered prompts; changing one character of `PAPER_DOSSIER_SYSTEM` changes `prompt_bundle_sha` and exactly one entry of `prompt_hashes`;
  *Source:* `lane_llm.md`, §7. New items, line 903


## Phase 4. Withdraw what is not true

*Each is a sentence or a constant, and together they are most of what a peer reviewer would challenge. Can run in parallel with anything.*

**12 tasks** (2×M, 10×S)

- [ ] **`HB-01`** · P0 · S · roadmap `H-25` · **The exported report attributes the Handbook's rubric to Becker Table 1**
  Rewrite the Methodology Note's rubric sentence to name Handbook Annex 1 item 1 (p.45), Annex 1 item 3 (p.47) and Annex 2 (p.48) with the edition; attribute the framework to ENV/JM/MONO(2013)6 2nd ed.; attribute the rank ordering to "Handbook §4C-i (citing Meek et al. 2014;
  *Done when:* `tests/unit/test_methods_attribution.py`, asserts that the rendered Methodology Note (MD and HTML) contains "Annex 1" and "Annex 2", contains no string pairing "Becker" with "Table 1" or with "descriptors", and that every sentence containing "Handbook" and "Becker" has been split into two attributions;
  *Source:* `HANDBOOK_ALIGNMENT.md`, §9. New items, line 807

- [ ] **`HB-02`** · P0 · M · roadmap `H-26` · **The descriptor constants are drawn from two Handbook editions while claiming one**
  Fix one edition as normative, per-constant, in H-07's `_SOURCES` map. Recommended: adopt 2.8 throughout, since it is the current release (12 March 2026) and the one the page TOC links to at `aopwiki_page.py:69`;
  *Done when:* `tests/unit/test_prompt_fidelity.py`, every descriptor cell is a whitespace-normalised substring of the committed fixture for **its own declared edition**, with any deviation registered in an explicit `_CONDENSED` allowlist naming the lines it condenses;
  *Source:* `HANDBOOK_ALIGNMENT.md`, §9. New items, line 829

- [ ] **`HB-03`** · P0 · S · roadmap `H-27` · **The empirical defining questions are a paraphrase published as verbatim**
  Replace the constant with the §4C-ii sentence verbatim and attribute it to §4C-ii, not to "§3G-ii, Figure 9, Annex 1 #3". Apply the same treatment to `BIOLOGICAL_PLAUSIBILITY_DEFINING_QUESTION`, whose text is already exact but is attributed to Annex 1 when it is §4C-i's expanded prose.
  *Done when:* `test_prompt_fidelity.py` asserts both defining-question constants are exact whitespace-normalised substrings of the committed fixture and that their `_SOURCES` entries name §4C-i and §4C-ii. *HB:* §4C-i, §4C-ii
  *Source:* `HANDBOOK_ALIGNMENT.md`, §9. New items, line 850

- [ ] **`AO-03`** · P0 · S · roadmap `A-18` · **The AOP page asserts a lossless export when the manifest is empty**
  Delete the sentence. Replace the empty-manifest branch with the standing list of what the AOP export does not carry for every AOP, wiki-sourced or not, and keep the authored-identity rows as additions to it. The function should never be able to report nothing.
  *Done when:* `tests/unit/test_aop_export_manifest.py`, for an all-AOP-Wiki AOP with no authored elements the manifest is non-empty and names at least the key-event entity, the relationship entity, the per-axis ratings and the grounded spans;
  *Source:* `lane_aop.md`, §10. New items, line 489

- [ ] **`UX-02`** · P0 · S · roadmap `P-30` · **A partial run can be exported as an AOP-Wiki page, against the interface's own statement**
  Disable both AOP-Wiki affordances when the run is partial, with the reason on the control, and refuse the two endpoints with the server's own sentence. Read the flag from the completeness endpoint so the client and the server read one source.
  *Done when:* `tests/unit/test_export_gating.py` asserts that `GET /evaluation/{id}/aopwiki.zip` and `/aopwiki.html` return 409 with a named reason for a record whose `completeness.partial` is true, and 200 once `accept-complete` has been posted, with the acceptance note present in the page.
  *Source:* `lane_interface.md`, §7. New items, line 763

- [ ] **`UX-03`** · P0 · S · roadmap `P-31` · **The two routes that clear a partial run have no caller in the interface**
  Add both controls to the run-completeness block in the Review section, with the acceptance note as a required field on the accept path, gated on `may('assess')`.
  *Done when:* A component test asserts that a partial record renders both controls, that accepting without a note is refused client-side, and that each posts to its route exactly once. The completeness figure is re-read after a retry.
  *Source:* `lane_interface.md`, §7. New items, line 779

- [ ] **`LLM-03`** · P0 · S · roadmap `R-57` · **A topic whose call failed is published as a finding about the literature**
  Return `{"__call_failed__": "<ExcClass>: message"}` from `_llm_json_once`, have `_llm_json` propagate it, and have every consumer write a `failure_ledger` entry and render "this section was not produced: the call did not complete" instead of a no-evidence sentence.
  *Done when:* `tests/unit/test_topic_engine.py`.
  *Source:* `lane_llm.md`, §7. New items, line 784

- [ ] **`TX-01`** · P0 · S · roadmap `S-18` · **No intended-use, out-of-scope or acceptable-use statement exists**
  Adopt the text drafted in §9 of this report as five constants in one module (`backend/policy_text.py`), imported by the About panel, the Docs page, both report renderers and the AOP-Wiki page block: `INTENDED_USE`, `OUT_OF_SCOPE`, `HUMAN_IN_THE_LOOP`, `REGULATORY_BOUNDARY`, `ACCEPTABLE_USE`.
  *Done when:* `tests/unit/test_policy_text.py` asserts that each of the five constants appears in the Docs page render, in the Markdown report render, in the HTML report render and in the AOP-Wiki page render, and that `frontend/src` imports the same strings from one source;
  *Source:* `lane_research_usage.md`, §8. New items, line 653

- [ ] **`TX-02`** · P0 · S · roadmap `S-19` · **Version identity is incoherent across the version log, the tags and the code**
  Either create the annotated tag and raise `APP_VERSION` in the three declaration sites, or amend `VERSIONS.md` to record v1.0.0 as prepared and untagged with 0.2.0 as the running version. Add a single source for the version that the other two read, or a test that asserts the three agree.
  *Done when:* `tests/unit/test_app_info.py` asserts `backend.app_info.APP_VERSION` equals the `version` in `pyproject.toml` and the `APP_VERSION` in `frontend/src/appInfo.ts`, and that a git tag `v{APP_VERSION}` exists or that `VERSIONS.md` marks that version untagged.
  *Source:* `lane_research_usage.md`, §8. New items, line 671

- [ ] **`ST-01`** · P0 · S · roadmap `S-15` · **Withdraw the reproducibility sentence from every exported report until it is re-measured**
  Replace the constant with a sentence that names only what the archived runs support and attaches its configuration: the retrieved-corpus Jaccard per KER, the byte-identical statement recurrence (0.302 pairwise), the per-axis read-set Jaccard, the rating-call unanimity with its Wilson interval and its denominator defined, and the verdict model id, k and date of the study.
  *Done when:* `tests/unit/test_report_claims.py` asserts that the methods block of a rendered report contains no proportion without an accompanying n, and that every reproducibility figure it prints names a verdict model id and a date;
  *Source:* `lane_statistics.md`, §8. New items, line 803

- [ ] **`VZ-01`** · P0 · S · roadmap `P-37` · **The AOP overall-assessment screen omits quantitative understanding**
  Render all three considerations in the chip strip, each prefixed with its visible axis letter (`BP`, `ES`, `QU`) exactly as `AopPathway.tsx:655-661` does. Where a relationship carries no ratings, render the three slots as "not assessed" and not as empty space.
  *Done when:* `frontend/src/components/aop/__tests__/AopAssessment.test.tsx`, asserts that for a relationship whose ratings are `{biological_plausibility: 'High', empirical_support: 'High', quantitative_understanding: 'Low'}` the chip strip contains the text `Low` and three pills, and that each pill is preceded by a visible axis abbreviation in the accessible name.
  *Source:* `lane_visualisation.md`, §7. New items, line 558

- [ ] **`VZ-02`** · P0 · M · roadmap `P-38` · **The AOP page exports the non-Handbook roll-up and omits the three Handbook calls**
  Replace the single rating column with four: `Biological plausibility`, `Empirical support`, `Quantitative understanding`, and the roll-up retained in a fifth column explicitly headed `KER confidence summary (Ponder, outside the Handbook)`.
  *Done when:* `tests/unit/test_aop_page.py`, asserts that the rendered HTML relationship table contains the four column headers and that the roll-up header contains the substring `outside the Handbook`;
  *Source:* `lane_visualisation.md`, §7. New items, line 583


## Phase 5. Make it deployable

*Correctness defects in the serving path, not pending decisions.*

**3 tasks** (1×M, 2×S)

- [ ] **`CS-02`** · P0 · S · roadmap `R-52` · **Cancelling during topic generation raises `NameError` instead of stopping**
  Rename the call to `_log`. Then add the missing coverage: one unit test per cancellable stage boundary asserting `JobCancelled` (or a clean cooperative return), not a generic exception.
  *Done when:* `tests/unit/test_topic_cancellation.py`, `run_topics(record, cancel_check=lambda: True)` returns without raising and appends the stop line to the progress callback;
  *Source:* `lane_architecture.md`, §8. New items, line 871

- [ ] **`CS-03`** · P0 · M · roadmap `R-53` · **One DuckDB connection is shared by every thread, and the declared dependency range spans a segfault, a serialisation and a refusal**
  Give `CausalityStore` a `threading.local` cursor: `self.conn` stays the owning connection, and every read/write method goes through a `_cur()` property returning a per-thread `self.conn.cursor()`.
  *Done when:* `tests/unit/test_store_concurrency.py`, 8 threads each performing 200 `cache_jats` + `get_cached_jats` against one `CausalityStore` complete with zero exceptions and exactly 1,600 rows, and assert that no two threads share a cursor object;
  *Source:* `lane_architecture.md`, §8. New items, line 877

- [ ] **`LLM-02`** · P0 · S · roadmap `R-56` · **`topic_engine._ACTIVE_MODEL` is a process global shared by concurrent runs**
  Delete the global. Thread the model through `_llm_json(client, prompt, *, model)` and have every caller pass it; `run_topics` already receives `model` as a parameter. For the AOP path, pass the model into the lambda at `aop_routes.py:475`.
  *Done when:* `tests/unit/test_topic_engine.py`. two threads calling `run_topics` concurrently with distinct model ids each produce calls carrying their own id and never the other's (asserted over a recording stub);
  *Source:* `lane_llm.md`, §7. New items, line 762


## Phase 6. Then measure

*No number should be generated before blinding lands.*

**4 tasks** (1×L, 2×M, 1×S)

- [ ] **`LLM-07`** · P0 · L · roadmap `R-60` · **Build the frozen-evidence evaluation harness**
  Build `scripts/eval_harness.py` and `tests/eval/` to the design in §8.1: a frozen evidence set loaded from stored records, k repetitions per arm, an arm identified by `(prompt_bundle_sha, model ids, cap bundle)`, deterministic quantities asserted equal and sampled quantities reported with modal agreement, Fleiss' kappa, max ordinal distance and narrative/rating consistency.
  *Done when:* `make eval ARM_A=<sha> ARM_B=<sha>` writes `eval_report.json` over at least three stored KER fixtures carrying both bundle shas, both model id sets, N, k, per-axis agreement and kappa, and the per-axis deltas between arms;
  *Source:* `lane_llm.md`, §7. New items, line 881

- [ ] **`TX-03`** · P0 · M · roadmap `S-20` · **The AOP-Wiki export gate measures retrieval failure, not evidence adequacy**
  Keep `partial` as the retrieval-failure measure it is and add a separate `export_fitness` object computed at export time carrying: the read-to-identified ratio, the per-axis distinct source count, the in-domain study-record count against the authored applicability, and the human-validated fraction.
  *Done when:* `tests/unit/test_export_fitness.py` asserts that a record with `n_accepted == 0` on any rated axis returns 403 from the AOP-Wiki page route with the reason named;
  *Source:* `lane_research_usage.md`, §8. New items, line 687

- [ ] **`ST-02`** · P0 · M · roadmap `S-16` · **Rewrite S-03's unit, axis list and reference definition against what the snapshot publishes**
  Set the unit to one `(AOP, KER, field)` reference grading with KER as a clustering variable; set the compared fields to `evidence` versus Ponder's integrated indicator and `quantitative-understanding-value` versus Ponder's quantitative-understanding axis;
  *Done when:* `scripts/benchmark_agreement.py --field evidence` refuses to run when two rows share a KER id and the variance is not cluster-adjusted; a synthetic table with a known weighted kappa reproduces the published value;
  *Source:* `lane_statistics.md`, §8. New items, line 809

- [ ] **`ST-03`** · P0 · S · roadmap `S-17` · **Publish the reference's own internal consistency as the measured ceiling**
  Add `scripts/reference_consistency.py` computing these from the pinned snapshot and writing `reference_consistency.json` with the snapshot release and sha256; cite the figure wherever an agreement target is stated, and state both readings of what it measures (shared authorship may inflate it;
  *Done when:* `make reference-consistency` regenerates the file from the pinned snapshot with identical values; the committed analysis plan (ST-02) quotes the figure and its CI;
  *Source:* `lane_statistics.md`, §8. New items, line 815


## Phase 7. Then extend

*Gates nothing technically and gates everything reputationally.*

**4 tasks** (2×M, 2×S)

- [ ] **`CA-01`** · P0 · M · roadmap `V-12` · **Write the KER estimand: a generated claim block in every report**
  add `backend/assessment/estimand.py`, a pure deterministic module that renders, per KER, the three contrasts of §7.1 (E1 edge existence and direction within the declared applicability domain; E2 necessity of the upstream event under stressor exposure;
  *Done when:* `tests/unit/test_estimand.py`, asserts that the rendered block for a fixture KER names all three contrasts, names the upstream and downstream key events and the applicability domain verbatim from the record, contains the words "does not estimate", and that every admitted statement on the record carries a non-null `estimand_ref`;
  *Source:* `CAUSALITY_FRAMEWORK.md`, §12. New items, line 1145

- [ ] **`CA-02`** · P0 · M · roadmap `V-13` · **Record whether the evidence can separate mediation from parallel induction**
  add `independent_manipulation` to each rated axis's payload: a boolean, the ids of the statements establishing it, and the detection basis.
  *Done when:* `tests/unit/test_structural_separability.py`, a fixture record whose statements are all co-exposure studies yields `independent_manipulation=False` and renders the non-distinguishing sentence;
  *Source:* `CAUSALITY_FRAMEWORK.md`, §12. New items, line 1163

- [ ] **`CA-03`** · P0 · S · roadmap `V-14` · **Promote `empty_reason` to an `evidence_state` enum carrying `counter_only`**
  replace the prose-only three-way distinction in `_empty_reason` (`verdict_engine.py:593-615`) with an enumerated `evidence_state` on every rated axis, values `no_corpus`, `not_searched`, `searched_not_found`, `counter_only`, `mixed`, `mixed_inconsistent`, `support_only`, keeping the existing sentences as the rendering of each.
  *Done when:* `tests/unit/test_evidence_state.py`, three stored records over the same KER (no retrieval on the axis; retrieval with nothing grounded;
  *Source:* `CAUSALITY_FRAMEWORK.md`, §12. New items, line 1180

- [ ] **`TX-04`** · P0 · S · roadmap `S-21` · **The concordance re-read's same-experiment determination is counted and then discarded**
  Add `same_experiment` to the merge in `_merge_concordance`, writing it only when the target's value is `None` (the same first-read-wins rule as the paired fields). Render it in the study-record table in both report renderers and in the AOP-Wiki page block.
  *Done when:* `tests/unit/test_concordance.py` asserts that a re-read payload carrying `same_experiment: false` leaves the stored record with `same_experiment is False`;
  *Source:* `lane_research_usage.md`, §8. New items, line 706


# Part B. Every task, by source document

All 187, including the 51 above, listed under the document that raised them and ordered by
priority. A task appearing in Part A is the same task, not a duplicate.


## `lane_architecture.md`

Engine and application architecture. **18 tasks.**


### P0, blocks the goal it sits under (4)

- [ ] **`CS-01`** · P0 · S · roadmap `R-51` · **`backend/assessment/prompts.py:1033` does not compile on Python 3.11, the declared minimum**
  Either lift the floor to `>=3.12` in `pyproject.toml` and `target-version = "py312"`, stating 3.12 as the canonical interpreter in the README, or rewrite line 1033 to hoist the nested f-string into a local (`paper_cite = f" \u2014 {citation}" if citation else ""`).
  *Done when:* `tests/unit/test_python_floor.py`, compiles every file under `backend/` with `compile(source, path, "exec")` under the interpreter CI runs, and asserts zero `SyntaxError`;
  *Source:* §8. New items, line 865

- [ ] **`CS-02`** · P0 · S · roadmap `R-52` · **Cancelling during topic generation raises `NameError` instead of stopping**
  Rename the call to `_log`. Then add the missing coverage: one unit test per cancellable stage boundary asserting `JobCancelled` (or a clean cooperative return), not a generic exception.
  *Done when:* `tests/unit/test_topic_cancellation.py`, `run_topics(record, cancel_check=lambda: True)` returns without raising and appends the stop line to the progress callback;
  *Source:* §8. New items, line 871

- [ ] **`CS-03`** · P0 · M · roadmap `R-53` · **One DuckDB connection is shared by every thread, and the declared dependency range spans a segfault, a serialisation and a refusal**
  Give `CausalityStore` a `threading.local` cursor: `self.conn` stays the owning connection, and every read/write method goes through a `_cur()` property returning a per-thread `self.conn.cursor()`.
  *Done when:* `tests/unit/test_store_concurrency.py`, 8 threads each performing 200 `cache_jats` + `get_cached_jats` against one `CausalityStore` complete with zero exceptions and exactly 1,600 rows, and assert that no two threads share a cursor object;
  *Source:* §8. New items, line 877

- [ ] **`CS-04`** · P0 · S · roadmap `R-54` · **`GET /jobs/{job_id}` returns the caller's provider API key, and the three job routes have no owner check**
  Return an explicit projection of the job (`status`, `progress`, `evaluation_id`, `error`, `cancelled`) and never the whole dict; keep the key out of `_jobs` entirely by holding it in a side map keyed by job id that no route reads.
  *Done when:* `tests/unit/test_job_routes.py`, the `GET /jobs/{id}` response body contains no key material for any field (assert `api_key` absent and no value matching `sk-`), a second account receives 404 on another account's job id for all three routes, and the owner still receives 200.
  *Source:* §8. New items, line 883


### P1, needed for the goal, does not block it (10)

- [ ] **`CS-05`** · P1 · M · roadmap `R-62` · **The SSE progress stream is destructive, unreplayable and has no heartbeat**
  Keep `progress` as an append-only list with a monotonic index; have the stream track a per-connection cursor and emit `id:` with each event; honour `Last-Event-ID` on reconnect by replaying from that index; emit a comment keepalive every 15 s.
  *Done when:* `tests/unit/test_job_stream.py`, two concurrent consumers of one job each receive every progress line in order;
  *Source:* §8. New items, line 889

- [ ] **`CS-06`** · P1 · S · roadmap `R-63` · **The application configures no logging, so every `log.info` is discarded**
  Add `backend/logging_setup.py::configure_logging()` called from the startup hook: a `dictConfig` with a timestamped formatter carrying logger name and level, a stream handler, an optional rotating file handler under `PONDER_DATA_DIR`, the level read from `LOG_LEVEL` (default INFO), and `uvicorn.access` left to uvicorn.
  *Done when:* `tests/unit/test_logging_setup.py`, after `configure_logging()`, a record emitted at INFO from `backend.api.app` reaches a handler and its formatted output contains a timestamp, the level, the logger name and, inside a job context, the job id;
  *Source:* §8. New items, line 895

- [ ] **`CS-07`** · P1 · S · roadmap `R-64` · **No shutdown path: in-flight jobs are killed and the WAL is never checkpointed**
  Replace the deprecated `on_event` pair with a `lifespan` context manager that opens the store and snapshot on entry and, on exit, refuses new `/evaluate` requests, waits a bounded grace period for in-flight jobs, marks any still running as `interrupted` in `_jobs`, and closes the store.
  *Done when:* `tests/unit/test_lifecycle.py`, exercising the lifespan context closes the store (`store.conn` raises on use afterwards); a job still running at shutdown is marked `interrupted` instead of left `running`;
  *Source:* §8. New items, line 901

- [ ] **`CS-08`** · P1 · S · roadmap `R-65` · **Report and export endpoints render synchronously on the event loop**
  Wrap the store read and the renderer of all five handlers in `asyncio.to_thread`. The same applies to `/evaluation/{id}/xml`, `/graph` and `/session-log`; audit the whole read path for synchronous store access in an `async def`.
  *Done when:* `tests/unit/test_event_loop_blocking.py`, an AST sweep over `backend/api/app.py` asserts that no `async def` route handler calls `_store.<method>` or a renderer from `backend.synthesis` outside `asyncio.to_thread`, with an explicit allow-list for the handlers that only read `_jobs`.
  *Source:* §8. New items, line 907

- [ ] **`CS-09`** · P1 · S · roadmap `R-66` · **`tests/fixtures/aop/` is an empty directory, so 53 tests error at setup**
  Commit the two fixture files. Add a session-scoped fixture that fails the suite with a named error if any file under `tests/fixtures/` that a test references is absent, so a missing fixture is one clear failure instead of 53 setup errors.
  *Done when:* `pytest tests/unit/test_aop_authoring.py tests/unit/test_aop_layer.py tests/unit/test_aop_cancellation.py` reports zero errors;
  *Source:* §8. New items, line 913

- [ ] **`CS-10`** · P1 · S · roadmap `R-67` · **The unit suite meters its fake LLM calls against the installation's rate-limit ledger**
  Set `LLM_LEDGER_PATH=:memory:` in the autouse conftest fixture (the module already supports that value), beside the tmp settings-path isolation that fixture exists for. Add the session-scoped guard R-45 asks for: fail the suite if any file appears under `data/` during a run.
  *Done when:* `tests/conftest.py` sets `LLM_LEDGER_PATH=:memory:`; after a full `pytest tests/unit`, `git status --porcelain data/` is empty and a test that deliberately writes there fails;
  *Source:* §8. New items, line 919

- [ ] **`CS-11`** · P1 · S · roadmap `R-68` · **`/health` is a constant and there is no readiness probe**
  Keep `/health` as a liveness constant and add `GET /ready` returning `{store_open, schema_version, snapshot_loaded, snapshot_version, segmenter_available, instance, app_version, jobs_running, disk_free_mb}` with HTTP 503 when the store is closed or the segmenter is missing.
  *Done when:* `tests/unit/test_health.py`, `/ready` returns 503 with `segmenter_available: false` when the segmenter is patched out and 200 with the schema version and snapshot version when it is present;
  *Source:* §8. New items, line 925

- [ ] **`CS-12`** · P1 · S · roadmap `R-69` · **The configuration surface is 39 settings, 15 documented, five of those read nowhere**
  Add `backend/config.py` declaring every setting once: name, type, default, whether it is operator-facing or per-caller, and whether it is recorded in the fingerprint. Have `settings_mgr` and every current `os.getenv` site read from it.
  *Done when:* `tests/unit/test_config_surface.py`, an AST sweep finds no `os.getenv`/`os.environ[...]` for a name outside the declaration; every name in `.env.example` has a reader;
  *Source:* §8. New items, line 931

- [ ] **`CS-13`** · P1 · M · roadmap `R-70` · **There is no serving path for the built frontend, and no deployment artefact of any kind**
  Decide the target (§9.1 recommends single container) and commit it: a `Dockerfile` with a node build stage and a slim Python runtime stage installing `torch` from the CPU wheel index, `app.mount("/", StaticFiles(directory="frontend/dist", html=True))` registered **after** every API route, a non-reloading uvicorn entry point, and an API base path that is the same in development and production so the dev proxy is a convenience instead of a requirement.
  *Done when:* A documented production command builds and starts a container that serves the interface at `/` and the API at its own paths with no Vite process; touching a source file during a run does not interrupt it;
  *Source:* §8. New items, line 937

- [ ] **`CS-16`** · P1 · S · roadmap `R-71` · **`retrieval_specs` and `corpus_manifest` are empty on every stored record**
  Run one assessment end to end and read the result. The progress line at `app.py:3577-3581` distinguishes "wrote N rows" from "raised and was swallowed"; the swallowed path logs at WARNING, which is invisible until CS-06 lands.
  *Done when:* A dated note records, for one live run, the number of retrieval specs, the manifest row count and the `fulltext_status` distribution, with the run's fingerprint; `scripts/reference_run.py` fails if either is empty.
  *Source:* §8. New items, line 955


### P2, valuable, sequenced behind the above (4)

- [ ] **`CS-14`** · P2 · S · roadmap `R-76` · **Europe PMC calls construct a new HTTP client each time**
  Construct one `httpx.Client` per `EpmcClient` with explicit `limits=` and a user-agent naming the application and the contact address, close it in a `close()` the client's owner calls, and route all three call sites through it.
  *Done when:* `tests/unit/test_epmc_hardening.py`, a patched transport records exactly one client construction across a search plus twenty full-text fetches from one `EpmcClient`, and the user-agent header is present on every request.
  *Source:* §8. New items, line 943

- [ ] **`CS-15`** · P2 · S · roadmap `R-77` · **`_jobs` grows without bound and every job's state dies with the process**
  Reap terminal jobs after a stated retention (say one hour) with a background task, and persist the terminal state a user may legitimately come back to, `status`, `error`, `evaluation_id`, `cancelled`, as a `jobs` table beside the evaluations, read by `GET /jobs/{id}` when the in-memory entry is gone.
  *Done when:* `tests/unit/test_job_registry.py`, a terminal job older than the retention is removed from `_jobs` and still answers `GET /jobs/{id}` from the store; `len(_jobs)` does not grow across 100 completed jobs;
  *Source:* §8. New items, line 949

- [ ] **`CS-17`** · P2 · S · roadmap `R-78` · **`ruff check` is red on the unmodified tree, so R-35 cannot land as written**
  Decide the rule set explicitly in `pyproject.toml` (`[tool.ruff.lint] select = [...]`) instead of inheriting a default that moves with the ruff version, and pin ruff itself in the lockfile. Fix the four `F821`s and the syntax error by hand; clear the import hygiene with `ruff check --fix`;
  *Done when:* `ruff check` exits 0 on the unmodified tree with the rule set named in `pyproject.toml`; CI is red when a `F821` is introduced; `pyproject.toml` pins the ruff version the lockfile resolves.
  *Source:* §8. New items, line 961

- [ ] **`CS-18`** · P2 · M · roadmap `R-79` · **Process-global settings let one user's save change every concurrent run**
  Stop writing settings into `os.environ`. Resolve a run's complete configuration once at job start into an immutable `RunConfig` object, stamp it on the fingerprint, and pass it down instead of re-reading global state at each use.
  *Done when:* `tests/unit/test_run_config.py`, a `POST /settings` during a running job does not change the caps the job resolves;
  *Source:* §8. New items, line 967


## `lane_llm.md`

LLM framework, prompts and agent architecture. **15 tasks.**


### P0, blocks the goal it sits under (8)

- [ ] **`LLM-01`** · P0 · S · roadmap `R-55` · **The admission gate admits unmetered when its ledger is unwritable**
  Decide the policy explicitly and record it either way.
  *Done when:* `tests/unit/test_llm_concurrency.py`.
  *Source:* §7. New items, line 736

- [ ] **`LLM-02`** · P0 · S · roadmap `R-56` · **`topic_engine._ACTIVE_MODEL` is a process global shared by concurrent runs**
  Delete the global. Thread the model through `_llm_json(client, prompt, *, model)` and have every caller pass it; `run_topics` already receives `model` as a parameter. For the AOP path, pass the model into the lambda at `aop_routes.py:475`.
  *Done when:* `tests/unit/test_topic_engine.py`. two threads calling `run_topics` concurrently with distinct model ids each produce calls carrying their own id and never the other's (asserted over a recording stub);
  *Source:* §7. New items, line 762

- [ ] **`LLM-03`** · P0 · S · roadmap `R-57` · **A topic whose call failed is published as a finding about the literature**
  Return `{"__call_failed__": "<ExcClass>: message"}` from `_llm_json_once`, have `_llm_json` propagate it, and have every consumer write a `failure_ledger` entry and render "this section was not produced: the call did not complete" instead of a no-evidence sentence.
  *Done when:* `tests/unit/test_topic_engine.py`.
  *Source:* §7. New items, line 784

- [ ] **`LLM-04`** · P0 · M · roadmap `O-8` · **No per-account rate limit, quota or concurrency cap**
  Three layers, smallest first. (i) A per-user concurrent-run cap enforced at `POST /evaluate` and the AOP job routes, defaulted to 1 and raised per account.
  *Done when:* `tests/unit/test_route_policy.py`. a second concurrent `POST /evaluate` from the same user returns 429 while the first is running; a user whose rolling token budget is exhausted receives 429 with the budget named;
  *Source:* §7. New items, line 807

- [ ] **`LLM-05`** · P0 · M · roadmap `R-58` · **Per-run token and latency accounting on the record**
  Add `RunMetrics` to `EvaluationRecord`: per stage, call count, prompt tokens, response tokens, wall clock, retries and admission wait. Populate it from the existing `_CallHandle` reconcile path by giving the handle an optional sink that `gated_generate` binds from `stage=`.
  *Done when:* `tests/unit/test_llm_concurrency.py`.
  *Source:* §7. New items, line 833

- [ ] **`LLM-06`** · P0 · M · roadmap `R-59` · **Frame every untrusted block in every prompt**
  One helper, `prompts.untrusted_block(label, text, *, role)`, used for every interpolation of third-party or user-authored text.
  *Done when:* `tests/unit/test_full_paper_extraction.py`. the rendered dossier prompt wraps `paper_body` and the KER description in the framed block;
  *Source:* §7. New items, line 853

- [ ] **`LLM-07`** · P0 · L · roadmap `R-60` · **Build the frozen-evidence evaluation harness**
  Build `scripts/eval_harness.py` and `tests/eval/` to the design in §8.1: a frozen evidence set loaded from stored records, k repetitions per arm, an arm identified by `(prompt_bundle_sha, model ids, cap bundle)`, deterministic quantities asserted equal and sampled quantities reported with modal agreement, Fleiss' kappa, max ordinal distance and narrative/rating consistency.
  *Done when:* `make eval ARM_A=<sha> ARM_B=<sha>` writes `eval_report.json` over at least three stored KER fixtures carrying both bundle shas, both model id sets, N, k, per-axis agreement and kappa, and the per-axis deltas between arms;
  *Source:* §7. New items, line 881

- [ ] **`LLM-08`** · P0 · S · roadmap `R-61` · **Make the prompt bundle hash cover the instruction, not only the builder**
  Give `PromptSpec` a `system_instruction` reference and make the hashed text `system + "\n" + rendered_builder`. Add specs for the two reviewers, the two second-read passes and the study-record extraction, and move the `study_extractor` inline literal into `prompts.py` as a named constant.
  *Done when:* `tests/unit/test_prompt_registry.py`. the AST sweep finds zero unregistered prompts; changing one character of `PAPER_DOSSIER_SYSTEM` changes `prompt_bundle_sha` and exactly one entry of `prompt_hashes`;
  *Source:* §7. New items, line 903


### P1, needed for the goal, does not block it (5)

- [ ] **`LLM-09`** · P1 · S · roadmap `R-72` · **Commit the test fixtures the evaluation items depend on**
  Commit `tests/` in full, including `tests/fixtures/`. Regenerate or commit `two_ker_aop.xml`. Where a fixture is large, store it compressed; do not leave it out. Add a CI step that runs the suite from a clean clone so a missing fixture fails the build and not the next audit.
  *Done when:* `git clone` into a clean directory followed by `make test` collects 64 test modules with zero collection errors; `tests/fixtures/aop/two_ker_aop.xml` is tracked.
  *Source:* §7. New items, line 924

- [ ] **`LLM-10`** · P1 · S · roadmap `O-10` · **Bound `top_k` and the gather conversation**
  Clamp `top_k` server-side to a named cap (`RETRIEVE_TOP_K_MAX`, default 16) and state the maximum in the tool schema description. Add a per-run input-token ceiling checked in `_gather` between iterations, using LLM-05's accounting, that concludes the gather with a recorded degradation when it binds.
  *Done when:* `tests/unit/test_sharded_gather.py`. a tool call requesting `top_k=500` returns at most `RETRIEVE_TOP_K_MAX` passages and the clamp is recorded in `retrieval_log`;
  *Source:* §7. New items, line 944

- [ ] **`LLM-11`** · P1 · S · roadmap `R-73` · **Give the reviewer its own model and let it report that it failed**
  Add a `"review"` role to `_ANTHROPIC_ROLE_DEFAULTS` whose default differs from the `verdict` role, resolve the reviewer profile through it, record the resolved model on `ReviewResult` and log a warning when it equals the verdict model. Add `calls_attempted` and `calls_failed` to `ReviewResult`;
  *Done when:* `tests/unit/test_review_endpoint.py`. with a client raising on every call, the stored `ReviewResult` has `no_findings is False`, `calls_failed == calls_attempted`, and a `CallFailure` on the record;
  *Source:* §7. New items, line 965

- [ ] **`LLM-12`** · P1 · S · roadmap `R-74` · **Give the AOP layer its own system instruction**
  Give `_llm_json` a `system` parameter defaulting to `_TOPIC_SYSTEM_INSTRUCTION`, and have the AOP entry points pass `AOP_SYNTHESIS_SYSTEM`. Register both in the prompt registry (LLM-08) so the bundle hash covers them.
  *Done when:* `tests/unit/test_aop_layer.py`. every AOP synthesis and essentiality call made against a recording stub carries `AOP_SYNTHESIS_SYSTEM` and no call carries `_TOPIC_SYSTEM_INSTRUCTION`;
  *Source:* §7. New items, line 989

- [ ] **`LLM-13`** · P1 · M · roadmap `R-75` · **A written prompt-governance model**
  Write `docs/PROMPT_GOVERNANCE.md` to the model in §8.2 of the LLM lane report, and land its two mechanical halves: (i) a `tests/fixtures/handbook/descriptors.json` holding each descriptor cell with its Handbook page reference, and a test asserting the module constants equal it character for character, so "verbatim" becomes an assertion and no longer a claim;
  *Done when:* `tests/unit/test_rating_prompts.py`. every descriptor constant equals its entry in `tests/fixtures/handbook/descriptors.json`, and the test names the Handbook page for each;
  *Source:* §7. New items, line 1010


### P2, valuable, sequenced behind the above (1)

- [ ] **`LLM-14`** · P2 · S · roadmap `R-80` · **Use strict structured output where a schema exists**
  Declare `llm_types.Schema` objects for the four highest-volume contracts (the dossier registers, the study records, the rated verdict and the review findings) and pass them. Keep `json_salvage` on every path: a schema constrains the body, not truncation.
  *Done when:* `tests/unit/test_full_paper_extraction.py`. the dossier request body carries `output_config.format.type == "json_schema"` with the six register keys in its schema;
  *Source:* §7. New items, line 1033


### P3, valuable, sequenced behind the above (1)

- [ ] **`LLM-15`** · P3 · S · roadmap `R-81` · **Refresh the test conftest's provider pin**
  Set `LLM_PROVIDER=anthropic` and move the gemini-alias assertion into `test_llm_provider.py`, where `test_active_provider_aliases` already covers it.
  *Done when:* `make test` emits no "no longer supported" warning; `test_active_provider_aliases` still passes.
  *Source:* §7. New items, line 1050


## `lane_interface.md`

Interface, Console and export surfaces. **19 tasks.**


### P0, blocks the goal it sits under (5)

- [ ] **`UX-01`** · P0 · S · roadmap `P-29` · **Human validations and rating overrides are attributed to a hardcoded string**
  Delete `user_session` from all four client payloads and have each handler take the identity from `request.state.caller`, keeping the request field only for the CLI. Render the person's name, and render "a user whose account has since been removed" when the row has no resolvable identity.
  *Done when:* `tests/unit/test_validation_attribution.py` asserts that a validation and an override posted by a signed-in caller store that caller's user id and not the request body's string, that a request body attempting to set another identity is ignored, and that a repository grep for `user_session:` in `frontend/src` returns nothing.
  *Source:* §7. New items, line 745

- [ ] **`UX-02`** · P0 · S · roadmap `P-30` · **A partial run can be exported as an AOP-Wiki page, against the interface's own statement**
  Disable both AOP-Wiki affordances when the run is partial, with the reason on the control, and refuse the two endpoints with the server's own sentence. Read the flag from the completeness endpoint so the client and the server read one source.
  *Done when:* `tests/unit/test_export_gating.py` asserts that `GET /evaluation/{id}/aopwiki.zip` and `/aopwiki.html` return 409 with a named reason for a record whose `completeness.partial` is true, and 200 once `accept-complete` has been posted, with the acceptance note present in the page.
  *Source:* §7. New items, line 763

- [ ] **`UX-03`** · P0 · S · roadmap `P-31` · **The two routes that clear a partial run have no caller in the interface**
  Add both controls to the run-completeness block in the Review section, with the acceptance note as a required field on the accept path, gated on `may('assess')`.
  *Done when:* A component test asserts that a partial record renders both controls, that accepting without a note is refused client-side, and that each posts to its route exactly once. The completeness figure is re-read after a retry.
  *Source:* §7. New items, line 779

- [ ] **`UX-04`** · P0 · S · roadmap `P-32` · **The front-end typecheck and build both fail, so CI has not passed since the tests landed**
  Declare `vitest`, `jsdom`, `@testing-library/react`, `@testing-library/user-event` and `@testing-library/dom`, regenerate the lockfile in the same commit, add `vitest.config.ts` pointing at `src/test/setup.ts`, add a `test` script, and add the missing fixtures (UX-05).
  *Done when:* `rm -rf node_modules && npm ci && npm run typecheck && npm run build && npm test -- --run` succeeds from a clean checkout. CI uses `npm ci`. Measured today as the baseline to beat: typecheck exit 2, 27 errors;
  *Source:* §7. New items, line 791

- [ ] **`UX-05`** · P0 · S · roadmap `P-33` · **Two committed test fixtures are absent from the tree, disabling 58 front-end cases and 32 backend tests**
  Commit both fixtures. Generate the shape fixture from the backend's own `AopEvaluationRecord.api_payload()` so it cannot drift from the contract, and record in the file how it was generated.
  *Done when:* `npm test -- --run` collects all ten files and `pytest tests/unit/test_aop_authoring.py tests/unit/test_aop_cancellation.py` passes 41 of 41 from a clean checkout.
  *Source:* §7. New items, line 806


### P1, needed for the goal, does not block it (7)

- [ ] **`UX-06`** · P1 · S · roadmap `P-40` · **Assembling an AOP that has been assembled before fails silently**
  Have `createAopEvaluation` return a discriminated union, and have `AopEntry` render the existing versions with an explicit choice between opening one and assembling a new version. Give the function a return type that makes reading `.id` off the existing-case a compile error.
  *Done when:* A component test asserts that the existing-case response renders the server's message and the list of prior versions with their dates, and that no request is made to `/api/aop/undefined`;
  *Source:* §7. New items, line 822

- [ ] **`UX-07`** · P1 · M · roadmap `P-41` · **74 of 75 form controls have no accessible name**
  Give every control an `id` and point a `<label htmlFor>` at it, or nest it; keep placeholders as format hints only. Label each Rights checkbox with "<capability> for <rights level>" through `aria-label`, since a visible label per cell would make the grid unreadable.
  *Done when:* An automated accessible-name assertion over the rendered sign-in page, the account menu with both panels open, the Console account tab and the Rights grid finds a non-empty accessible name for every focusable control, and `grep -c htmlFor frontend/src -r` is at least the number of visible labelled controls.
  *Source:* §7. New items, line 838

- [ ] **`UX-08`** · P1 · S · roadmap `P-42` · **No overlay or menu in the interface can be dismissed from the keyboard**
  One `useDialog` hook: focus the first control on open, trap Tab within the overlay, return focus to the opener on close, and close on Escape. Apply it to the three overlays, keeping `AdminEditModal`'s refusal of backdrop dismissal and adding Escape with a confirm when the form is dirty.
  *Done when:* A component test per overlay asserts that opening moves focus inside, that Tab from the last control returns to the first, that Escape closes and returns focus to the trigger, and that a dropdown closes on Escape and on blur with no pointer event involved.
  *Source:* §7. New items, line 854

- [ ] **`UX-09`** · P1 · XS · roadmap `P-43` · **The clickable wordmark is a navigation control no keyboard can reach**
  Convert to a `<button>` styled as a heading, consistent with the `← Console` button at `App.tsx:235-240`.
  *Done when:* Tabbing from the top of the assessment shell reaches the wordmark and Enter navigates to the console; an accessible-name assertion finds a button named for the application.
  *Source:* §7. New items, line 870

- [ ] **`UX-10`** · P1 · XS · roadmap `P-44` · **The AOP exports are gated on `signed_in` while the interface says `export`**
  Reclassify both routes as `export`. If project scoping is the blocker (O-07), say so in `aop_policy.py` against these two rows specifically, since an export is a read and not a write and does not need the scoping work to be gated correctly.
  *Done when:* `tests/unit/test_route_policy.py` gains an assertion that every route whose path ends `report`, `report.html`, `aopwiki.html`, `aopwiki.zip`, `session-log` or `xml` requires `export`;
  *Source:* §7. New items, line 879

- [ ] **`UX-11`** · P1 · XS · roadmap `P-45` · **Every AOP-Wiki page export downloads as `sample.zip`**
  Name both after the relationship and its version, as the AOP path already does (`AopAssessment.tsx:116`, `aop_routes.py:369-370`): `KER-<ker_id>-v<version>-aopwiki.zip`, set on the server and with the client attribute removed so one place decides.
  *Done when:* A component test asserts neither affordance carries a literal `download` value;
  *Source:* §7. New items, line 892

- [ ] **`UX-18`** · P1 · XS · roadmap `P-46` · **The About panel claims a configurable LLM provider the code no longer has**
  Name the provider and the model family the installation is running, read from `GET /settings/status`, so the statement cannot go stale again. Keep the sentence about the rest of the stack.
  *Done when:* A component test asserts the About panel renders the provider reported by `/settings/status` and that the words "configurable LLM provider" do not appear in `frontend/src`.
  *Source:* §7. New items, line 976


### P2, valuable, sequenced behind the above (7)

- [ ] **`UX-12`** · P2 · S · roadmap `P-60` · **`features.ts` marks three shipped AOP surfaces as shells and promises a placeholder none renders**
  Split `UnderConstruction` into itself (for `state !== 'built'` only) and an `EmptyState` for "this run produced none of these", and move the four call sites to `EmptyState`.
  *Done when:* A test enumerates `FEATURES` and fails if a `shell` key has no `UnderConstruction` call site or a `built` key has one, and if the count in `PlatformPanel.tsx:58` differs from the number of reachable `UnderConstruction` blocks.
  *Source:* §7. New items, line 904

- [ ] **`UX-13`** · P2 · S · roadmap `P-61` · **Failures are caught and discarded in five places on the interface**
  Route all five through `apiError()` into a visible, announced message. Where a selector cannot populate, say that the choices could not be loaded instead of showing only the default.
  *Done when:* A component test per site asserts that a rejected request produces a `role="alert"` carrying the server's own words, and that a `grep` for `.catch(() => {})` and `catch { }` in `frontend/src` returns only sites with a comment stating why the failure is not actionable.
  *Source:* §7. New items, line 921

- [ ] **`UX-14`** · P2 · S · roadmap `P-62` · **A general feedback path, beyond the failure panel**
  Keep the failure-path affordance and add a footer control that posts the evaluation id, the run fingerprint, the last console lines and a free-text description to a `feedback` table, with the attachment list shown before sending.
  *Done when:* Submitting from a failed run stores one row carrying the evaluation id and fingerprint; the pre-send notice lists every field attached; cancelling sends nothing.
  *Source:* §7. New items, line 934

- [ ] **`UX-15`** · P2 · XS · roadmap `P-63` · **`aopwikiCoverage.ts` is dead and `NetworkGraph.tsx` is not**
  Correct P-22's list, delete or relocate `aopwikiCoverage.ts`, and add the import-graph walk to CI as the item's own acceptance asks.
  *Done when:* A CI script walks the import graph from `src/main.tsx` and fails on any unreferenced module other than an allow-list naming `fixtures/index.ts` and `vite-env.d.ts` with the reason for each.
  *Source:* §7. New items, line 945

- [ ] **`UX-16`** · P2 · XS · roadmap `P-64` · **The explorer tells the user it is loading a release it has not read**
  Read the release label from the payload and say "Loading the AOP-Wiki network…" until it arrives.
  *Done when:* A component test asserts the loading state names no date and the ready state names the release from the fixture payload.
  *Source:* §7. New items, line 955

- [ ] **`UX-17`** · P2 · M · roadmap `P-65` · **A capability-contract test between the interface and the policy table**
  Annotate each gated affordance with the capability it claims (a `data-capability` attribute or a typed wrapper), and add a test that, for every annotated affordance, the route its handler calls requires the same capability in `ROUTE_POLICY`.
  *Done when:* The test enumerates every affordance gated on `may(...)` and fails when its route's classification differs; changing `aop_policy.py` to `signed_in` for an export route turns it red.
  *Source:* §7. New items, line 964

- [ ] **`UX-19`** · P2 · XS · roadmap `P-66` · **A visitor who cannot have an account is not told so**
  State under the sign-in form that access is by invitation, that accounts are created by an administrator, and how to request one, with the contact address already in `appInfo.ts`. Pair with the one-line standing statement P-24 asks for in the same place.
  *Done when:* A component test asserts the signed-out landing page renders both the invitation-only sentence and the contact route, and that the sentence is sourced from the same constant the About panel uses.
  *Source:* §7. New items, line 991


## `HANDBOOK_ALIGNMENT.md`

OECD AOP Developers’ Handbook alignment. **16 tasks.**


### P0, blocks the goal it sits under (5)

- [ ] **`HB-01`** · P0 · S · roadmap `H-25` · **The exported report attributes the Handbook's rubric to Becker Table 1**
  Rewrite the Methodology Note's rubric sentence to name Handbook Annex 1 item 1 (p.45), Annex 1 item 3 (p.47) and Annex 2 (p.48) with the edition; attribute the framework to ENV/JM/MONO(2013)6 2nd ed.; attribute the rank ordering to "Handbook §4C-i (citing Meek et al. 2014;
  *Done when:* `tests/unit/test_methods_attribution.py`, asserts that the rendered Methodology Note (MD and HTML) contains "Annex 1" and "Annex 2", contains no string pairing "Becker" with "Table 1" or with "descriptors", and that every sentence containing "Handbook" and "Becker" has been split into two attributions;
  *Source:* §9. New items, line 807

- [ ] **`HB-02`** · P0 · M · roadmap `H-26` · **The descriptor constants are drawn from two Handbook editions while claiming one**
  Fix one edition as normative, per-constant, in H-07's `_SOURCES` map. Recommended: adopt 2.8 throughout, since it is the current release (12 March 2026) and the one the page TOC links to at `aopwiki_page.py:69`;
  *Done when:* `tests/unit/test_prompt_fidelity.py`, every descriptor cell is a whitespace-normalised substring of the committed fixture for **its own declared edition**, with any deviation registered in an explicit `_CONDENSED` allowlist naming the lines it condenses;
  *Source:* §9. New items, line 829

- [ ] **`HB-03`** · P0 · S · roadmap `H-27` · **The empirical defining questions are a paraphrase published as verbatim**
  Replace the constant with the §4C-ii sentence verbatim and attribute it to §4C-ii, not to "§3G-ii, Figure 9, Annex 1 #3". Apply the same treatment to `BIOLOGICAL_PLAUSIBILITY_DEFINING_QUESTION`, whose text is already exact but is attributed to Annex 1 when it is §4C-i's expanded prose.
  *Done when:* `test_prompt_fidelity.py` asserts both defining-question constants are exact whitespace-normalised substrings of the committed fixture and that their `_SOURCES` entries name §4C-i and §4C-ii. *HB:* §4C-i, §4C-ii
  *Source:* §9. New items, line 850

- [ ] **`HB-15`** · P0 · S · roadmap `H-28` · **`prompts.py` requires Python 3.12 while `pyproject.toml` declares 3.11**
  Either raise the floor to `>=3.12` or rewrite the line to avoid the nested escape (extract the dash-joined citation into a local before the f-string).
  *Done when:* a CI job compiles every module under the minimum declared interpreter and fails on any `SyntaxError`; `py_compile` over `backend/` is clean at the declared floor.
  *Source:* §9. New items, line 1050

- [ ] **`HB-16`** · P0 · S · roadmap `H-29` · **`tests/fixtures/aop/` is empty and 53 tests error**
  Commit the fixture.
  *Done when:* `pytest tests/unit` collects and runs with zero errors; the A-01 essentiality-column test and the A-04 adjacency tests execute and pass. ---
  *Source:* §9. New items, line 1063


### P1, needed for the goal, does not block it (8)

- [ ] **`HB-04`** · P1 · M · roadmap `H-30` · **Handbook roll-up mode is declared the default and reaches no artefact**
  Add `rollup_mode: Literal["handbook","matrix"] = "handbook"` to the run configuration and persist it on `EvaluationRecord`.
  *Done when:* `tests/unit/test_rollup_modes.py`, the same record rendered in each mode differs exactly as specified: `handbook` emits no "KER confidence summary indicator" heading and writes the BP value into `weight-of-evidence/value` with the note;
  *Source:* §9. New items, line 867

- [ ] **`HB-05`** · P1 · S · roadmap `H-31` · **`<handbook-version>` is exported as a version-less constant**
  Write the edition string from a single module-level constant that also feeds H-07's `_SOURCES` map and the report methods block, so one change updates the export, the methods and the Docs page together.
  *Done when:* `tests/unit/test_xml_builder.py` asserts `<handbook-version>` matches `r"^OECD AOP Developers' Handbook \d+\.\d+$"` and equals the constant the descriptor fixtures are asserted against; `validate_xml` clean. *HB:* §1D-i
  *Source:* §9. New items, line 889

- [ ] **`HB-06`** · P1 · S · roadmap `H-32` · **`modulating_factors` publishes §3I; the section is §3H**
  Set `handbook_section="3H"`. Keep the §3I-iv dependency where it already is, in `quantitative_understanding.depends_on`, and keep the rationale in the comment. Optionally add a `informs_section: str` field for the §3I-iv relation if the UI needs to show it.
  *Done when:* `test_topics.py` asserts `modulating_factors.handbook_section == "3H"` and that `modulating_factors` appears in `quantitative_understanding.depends_on`. *HB:* §3H p.32; §3I-iv p.36
  *Source:* §9. New items, line 903

- [ ] **`HB-07`** · P1 · S · roadmap `H-33` · **The §3D subsections render in the wrong order**
  Transpose sex and life stage in `KER_PAGE_ORDER` and in `_TOPICS`; move `domain_of_applicability` to the position after `life_stage_applicability`, which also places the §3D-iv producer where H-11's export needs it.
  *Done when:* `test_topics.py` asserts `TOPIC_ORDER` and `KER_PAGE_ORDER` both place `life_stage_applicability` before `sex_applicability` and `domain_of_applicability` before `ker_description`;
  *Source:* §9. New items, line 918

- [ ] **`HB-08`** · P1 · S · roadmap `H-34` · **The four §3I subtopics share one section string and all claim Annex 2**
  Set `3I-i`, `3I-ii`, `3I-iii` on the three prose topics with no Annex reference, and `3I-iv / Annex 2` on `quantitative_understanding`. Set `3D-iv` on `domain_of_applicability` and leave §4A to the AOP registry, which already has `aop_domain_of_applicability`.
  *Done when:* `test_topics.py` asserts that no unrated topic's `handbook_section` contains "Annex", and that the four §3I keys carry `3I-i`, `3I-ii`, `3I-iii`, `3I-iv / Annex 2` respectively.
  *Source:* §9. New items, line 934

- [ ] **`HB-09`** · P1 · M · roadmap `H-35` · **Handbook Table 5 and Table 4 are not rendered in their recommended formats**
  Render the essentiality table with Table 5's four evidence-class columns, derived from `study_type`, `has_no_data` and `discordant`, keeping Ponder's descriptive columns after them and keeping the no-confidence-column invariant.
  *Done when:* `tests/unit/test_handbook_tables.py`, a record with one direct-evidence KE, one indirect-evidence KE, one with `has_no_data` and one `discordant` produces four distinct non-empty Table-5 cells and no confidence column;
  *Source:* §9. New items, line 948

- [ ] **`HB-10`** · P1 · S · roadmap `H-36` · **Restore the §4C-ii concordance clarification on the empirical axis**
  Add the §4C-ii sentence verbatim to `build_empirical_support_prompt`, attributed, with Annex 1 footnote 7 beside it, so the model is told that a single-KE dose-response curve is not concordance evidence.
  *Done when:* `test_rating_prompts.py` asserts the empirical-support prompt contains the §4C-ii sentence verbatim and that no applicability-axis prompt contains it. *HB:* §4C-ii p.40; Annex 1 fn 7 p.47
  *Source:* §9. New items, line 967

- [ ] **`HB-11`** · P1 · S · roadmap `H-37` · **A test that locks the 16 `handbook_section` strings against a source**
  Commit a machine-readable section index extracted from the normative edition's table of contents (letter, title, page) and assert every non-empty `handbook_section` resolves against it, including sub-letters; assert `non_handbook` topics carry an empty string.
  *Done when:* `tests/unit/test_handbook_sections.py`, every `handbook_section` token in both registries parses to a `(section, subsection)` pair present in the committed index, or the topic carries `non_handbook is True` and an empty section;
  *Source:* §9. New items, line 986


### P2, valuable, sequenced behind the above (3)

- [ ] **`HB-12`** · P2 · S · roadmap `H-38` · **§3F elements i and iv, and the Handbook's own mis-numbering**
  Extend H-13's narrative with a fifth paragraph listing the resolved Europe PMC query URL and the PMCID set as the reference repository;
  *Done when:* the rendered Evidence Collection Strategy names all five §3F elements with a satisfaction verdict for each, in MD and HTML; a test asserts all five verdict strings are present.
  *Source:* §9. New items, line 1001

- [ ] **`HB-13`** · P2 · S · roadmap `H-39` · **H-16's missing acceptance criterion, from Annex 1 footnote 4**
  Give H-16 the criterion below and split it: the rationale half can land now, the counter-count half waits on V-01 and V-08.
  *Done when:* **missing, no falsifiable acceptance criterion; must gain one before it is worked**". This audit found the Handbook basis it needs.
  *Source:* §9. New items, line 1018

- [ ] **`HB-14`** · P2 · S · roadmap `H-40` · **Methodology and heading inconsistencies in the KER report**
  Rename the heading to "KER Weight of Evidence (OECD Handbook §3G)" and move the indicator under its own sub-heading beneath the three axes; use "Empirical Evidence" throughout;
  *Done when:* a render test asserts no heading pairs "OECD Handbook" with the indicator; a grep test asserts "Empirical Support" appears in no rendered heading or table label;
  *Source:* §9. New items, line 1033


## `lane_aop.md`

AOP level, essentiality and KE-to-method quantification. **18 tasks.**


### P0, blocks the goal it sits under (3)

- [ ] **`AO-01`** · P0 · S · roadmap `A-16` · **The AOP fixtures the whole AOP suite reads are absent from the tree**
  Commit both fixtures. `two_ker_aop.xml` must carry an `<aop>` with one adjacent and one non-adjacent relationship, both key events with an AOP-Wiki id, a `biological-organization-level` on each, and the `aop-reference` entries that give the AOP its number;
  *Done when:* `pytest tests/unit/test_aop_layer.py tests/unit/test_aop_authoring.py tests/unit/test_aop_cancellation.py` collects and runs 75 tests with 0 errors; `git ls-files tests/fixtures/aop` lists both files;
  *Source:* §10. New items, line 477

- [ ] **`AO-02`** · P0 · M · roadmap `A-17` · **An AOP evaluation carries no run fingerprint**
  Add to `AopEvaluationRecord` the same fingerprint block a KER record carries: `prompt_bundle_sha`, model id, code version, and a per-key-event essentiality corpus manifest holding `(ke_id, pmcid, jats_sha256)`. Add the columns to `aop_evaluations` as a numbered migration.
  *Done when:* `tests/unit/test_aop_fingerprint.py`, a derived AOP record carries a non-empty `prompt_bundle_sha`, model id and code version; its essentiality manifest names one `(ke_id, pmcid, jats_sha256)` triple per retrieved paper;
  *Source:* §10. New items, line 483

- [ ] **`AO-03`** · P0 · S · roadmap `A-18` · **The AOP page asserts a lossless export when the manifest is empty**
  Delete the sentence. Replace the empty-manifest branch with the standing list of what the AOP export does not carry for every AOP, wiki-sourced or not, and keep the authored-identity rows as additions to it. The function should never be able to report nothing.
  *Done when:* `tests/unit/test_aop_export_manifest.py`, for an all-AOP-Wiki AOP with no authored elements the manifest is non-empty and names at least the key-event entity, the relationship entity, the per-axis ratings and the grounded spans;
  *Source:* §10. New items, line 489


### P1, needed for the goal, does not block it (9)

- [ ] **`AO-04`** · P1 · S · roadmap `A-19` · **The one §4B confidence call never sees a verbatim quote**
  Render the verbatim quote and its citation beside each evidence row in the rating table, using the KER path's `_render_statement_line` so one helper governs both.
  *Done when:* `tests/unit/test_aop_layer.py`, the prompt built for a two-row evidence table contains both rows' `verbatim_quote` strings; a row whose statement id resolves to no statement is rendered as such and not silently omitted.
  *Source:* §10. New items, line 495

- [ ] **`AO-05`** · P1 · S · roadmap `A-20` · **A rejected essentiality extraction is recorded as no evidence**
  Record every rejection in the failure ledger with its reason, and give `KeEssentialityEvidence` a `n_rejected` count so a key event distinguishes nothing-retrieved, nothing-extracted and extracted-and-rejected. Carry the distinction into the uncertainties floor and the page.
  *Done when:* `tests/unit/test_aop_layer.py`, a collector whose model returns three rows none of which verifies yields a row with `has_no_data` and `n_rejected == 3`, a ledger entry per rejection, and an uncertainties narrative distinguishing it from a key event with no retrieved paper;
  *Source:* §10. New items, line 501

- [ ] **`AO-07`** · P1 · S · roadmap `A-21` · **The exported licence is hardcoded and the ingested one is misfiled**
  Give `AopStructure` and `AopEvaluationRecord` a `wiki_license` field, populate it from the source, export it, and default it to "All rights reserved" only for a from-scratch AOP with a note saying so. Remove the vestigial `saaop_status` key or populate it from a real source.
  *Done when:* `tests/unit/test_aop_layer.py`, an AOP fixture whose `wiki-license` is `BY-SA` round-trips as `BY-SA`;
  *Source:* §10. New items, line 513

- [ ] **`AO-08`** · P1 · S · roadmap `A-22` · **`point-of-contact` and `authors` are in the snapshot and are not parsed**
  Parse all three onto `AopStructure`, carry them on the record, and export the ingested values unchanged for a wiki-sourced AOP, keeping the user-authored branch as it is. Where the snapshot supplies nothing, keep the placeholder and name it in `docs/XSD_MAPPING.md`.
  *Done when:* `tests/unit/test_aop_layer.py`, an AOP fixture carrying a point of contact and an authors block exports both verbatim and the string "Not transferred by this export" does not appear;
  *Source:* §10. New items, line 519

- [ ] **`AO-09`** · P1 · M · roadmap `A-23` · **The AOP export bundle carries no key events and no relationships**
  Emit a `<key-event>` entity per key event from `KeyEventStructure` (title, short name, biological level, description, organ and cell term, applicability, `measurement-methodology` and `evidence-supporting-taxonomic-applicability` carried through), and include one `build_ker_xml` document per assessed relationship in the bundle, named by KER id.
  *Done when:* `tests/unit/test_aop_layer.py`, a two-KER AOP bundle contains one key-event entity per key event and one KER XML document per assessed relationship; the AOP document validates against `schema/aop-wiki.xsd`;
  *Source:* §10. New items, line 525

- [ ] **`AO-11`** · P1 · M · roadmap `A-24` · **§4C can present a shared statement as independent support twice**
  Before composing, intersect the per-relationship statement sets, count each statement once, and supply the synthesis with both the total and the independent count plus the shared fraction. Require the §4C prompt to state the shared fraction when it is non-zero.
  *Done when:* `tests/unit/test_aop_layer.py`, a two-relationship AOP sharing one statement yields a digest reporting `n_independent_statements = total - 1` and a non-zero shared fraction, and the §4C narrative contains the shared fraction;
  *Source:* §10. New items, line 537

- [ ] **`AO-13`** · P1 · S · roadmap `A-25` · **Surface the ingested key-event measurement methodology**
  Render the authored text on the key-event panel and in the AOP report under "How this event is measured", attributed to AOP-Wiki with the snapshot version, and carry it through the key-event entity on export (AO-09).
  *Done when:* `tests/unit/test_ke_methods.py`, a key event whose record carries `measurement-methodology` renders the text verbatim with the snapshot version;
  *Source:* §10. New items, line 549

- [ ] **`AO-15`** · P1 · S · roadmap `A-26` · **The declared Python floor is wrong**
  Raise `requires-python` to `>=3.12` and `target-version` to `py312`, or rewrite the expression to a pre-computed local. Add the floor to CI.
  *Done when:* A CI job on the declared minimum interpreter imports `backend.assessment` successfully.
  *Source:* §10. New items, line 561

- [ ] **`AO-17`** · P1 · M · roadmap `A-27` · **Ingest the ontology terms AOP-Wiki already publishes for key events**
  Parse the three entity lists into a snapshot-level map and the per-key-event annotations into `KeyEventStructure.curies: list[BiologicalTermRef]`, reusing the existing `BiologicalTermRef` and the organ-term machinery. Label every term `aopwiki` with its snapshot version;
  *Done when:* `tests/unit/test_ke_identifiers.py`, a key-event fixture carrying two `biological-event` annotations resolves both to their `source:source-id` CURIEs with the source vocabulary recorded;
  *Source:* §10. New items, line 573


### P2, valuable, sequenced behind the above (6)

- [ ] **`AO-06`** · P2 · M · roadmap `A-28` · **The AOP derivation has no budget and reports no spend**
  Add an AOP-level budget read from configuration, enforced across the essentiality pass and the synthesis calls, that degrades by reducing `max_full_text` before it reduces key-event coverage, and records every reduction in `record.degradations`. Report the spend on the page.
  *Done when:* `tests/unit/test_aop_budget.py`, a ten-key-event AOP under a budget admitting six yields a record whose `degradations` names the reduction and whose essentiality table still represents all ten key events;
  *Source:* §10. New items, line 507

- [ ] **`AO-10`** · P2 · M · roadmap `A-29` · **The `aop_stressors` topic has no producer beyond a name**
  Extend `AopStressor` with chemical initiators (`chemical-id`, `user-term`), synonyms and exposure characterisation; parse them from the `<stressor>` entity; carry the `evidence-type` payload each `aop-stressor` link holds and export it instead of a constant. This is A-13(a) for the AOP link set;
  *Done when:* `tests/unit/test_aop_layer.py`, a fixture AOP whose stressor carries two chemical initiators ingests both with their chemical ids and exports the link's real `evidence` value;
  *Source:* §10. New items, line 531

- [ ] **`AO-12`** · P2 · S · roadmap `A-30` · **`docs/DECISIONS.md` has duplicate identifiers D-11 and D-12**
  Renumber the 2026-12-01 entries to D-13, D-14 and D-15, update A-11's and A-01's status citations, and add a test over the file asserting no identifier occurs twice.
  *Done when:* `tests/unit/test_decisions_log.py`, every `^## D-\d+` heading in `docs/DECISIONS.md` is unique and the sequence has no gap.
  *Source:* §10. New items, line 543

- [ ] **`AO-14`** · P2 · S · roadmap `A-31` · **Schema content neither parsed nor exported**
  Parse and carry all three, and replace the silent `oecd-status` drop with a recorded degradation naming the dropped value. Where a field is deliberately not carried, name it in `docs/XSD_MAPPING.md`.
  *Done when:* `tests/unit/test_aop_layer.py`, a fixture carrying a development strategy, two coaches and one external link round-trips all four; an AOP with an `oecd-status` outside the whitelist produces a degradation naming it.
  *Source:* §10. New items, line 555

- [ ] **`AO-16`** · P2 · S · roadmap `A-32` · **Twenty-two unit tests depend on untracked data through a cwd-relative glob**
  Resolve the path from `Path(__file__)` and skip with a named reason when the directory is absent, or commit a minimal record fixture.
  *Done when:* The module passes from any working directory and skips with a named reason on a checkout without `test_runs/`.
  *Source:* §10. New items, line 567

- [ ] **`AO-18`** · P2 · L · roadmap `A-33` · **The key-event to quantification-method catalogue**
  Build the two tables of this report's §5.3, `quantification_method` and `ke_quantification`, keyed on the key event and entering as numbered migrations.
  *Done when:* (i) `tests/unit/test_ke_methods.py`, the DDL carries no column named rating, confidence, score, rank or quality, asserted by the `model_fields` walk A-01 uses, with `biological_level` on a declared allow-list.
  *Source:* §10. New items, line 579


## `CAUSALITY_FRAMEWORK.md`

Formal causal assessment of KERs. **14 tasks.**


### P0, blocks the goal it sits under (3)

- [ ] **`CA-01`** · P0 · M · roadmap `V-12` · **Write the KER estimand: a generated claim block in every report**
  add `backend/assessment/estimand.py`, a pure deterministic module that renders, per KER, the three contrasts of §7.1 (E1 edge existence and direction within the declared applicability domain; E2 necessity of the upstream event under stressor exposure;
  *Done when:* `tests/unit/test_estimand.py`, asserts that the rendered block for a fixture KER names all three contrasts, names the upstream and downstream key events and the applicability domain verbatim from the record, contains the words "does not estimate", and that every admitted statement on the record carries a non-null `estimand_ref`;
  *Source:* §12. New items, line 1145

- [ ] **`CA-02`** · P0 · M · roadmap `V-13` · **Record whether the evidence can separate mediation from parallel induction**
  add `independent_manipulation` to each rated axis's payload: a boolean, the ids of the statements establishing it, and the detection basis.
  *Done when:* `tests/unit/test_structural_separability.py`, a fixture record whose statements are all co-exposure studies yields `independent_manipulation=False` and renders the non-distinguishing sentence;
  *Source:* §12. New items, line 1163

- [ ] **`CA-03`** · P0 · S · roadmap `V-14` · **Promote `empty_reason` to an `evidence_state` enum carrying `counter_only`**
  replace the prose-only three-way distinction in `_empty_reason` (`verdict_engine.py:593-615`) with an enumerated `evidence_state` on every rated axis, values `no_corpus`, `not_searched`, `searched_not_found`, `counter_only`, `mixed`, `mixed_inconsistent`, `support_only`, keeping the existing sentences as the rendering of each.
  *Done when:* `tests/unit/test_evidence_state.py`, three stored records over the same KER (no retrieval on the axis; retrieval with nothing grounded;
  *Source:* §12. New items, line 1180


### P1, needed for the goal, does not block it (8)

- [ ] **`CA-04`** · P1 · M · roadmap `V-15` · **Publish the per-axis evidence profile as an advisory block**
  add an `EvidenceProfile` to each rated axis carrying eight domains with their bases: directness (from `EvidenceAppraisal.evidence_character`), consistency across applicability groups (from `extra["by_group"]` and `genuine_inconsistency`), quantification (from `QuantitativeObject`), structural separability (CA-02), source multiplicity and bank-reuse share (`n_distinct_sources`, `study_type` mix, `origin`), retrieval adequacy (`queries_issued`, `counter_queries_issued`, PRISMA counts), human-validated fraction (`n_accepted / n_admissible`, V-08), and `risk_of_bias: not_assessed` as a first-class value.
  *Done when:* `tests/unit/test_evidence_profile.py`, every rated axis of a fixture record carries all eight domains with a non-null basis or the explicit `not_assessed` value;
  *Source:* §12. New items, line 1195

- [ ] **`CA-05`** · P1 · S · roadmap `V-16` · **Declare the absence of a risk-of-bias assessment, in the output and the documentation**
  `risk_of_bias: not_assessed` is published in the evidence profile (CA-04) and a sentence in the methodology note of both report renderers states that no study-level risk-of-bias judgement is made, that the distinct-source count tests neither independence nor bias, and that the assessment is therefore a documentation-extent rating and not a quality-weighted synthesis.
  *Done when:* a report-rendering test asserts the sentence is present in Markdown and HTML; a source test asserts that the string "low risk of bias" does not occur under `backend/`.
  *Source:* §12. New items, line 1212

- [ ] **`CA-06`** · P1 · M · roadmap `V-17` · **Measure and publish source overlap between linked KER assessments**
  at AOP derivation, compute the Jaccard overlap of `pmcids_retrieved` between every pair of linked KER evaluations, and the count of statements shared through the bank (`reused_from_evaluation_id`).
  *Done when:* `tests/unit/test_aop_source_overlap.py`, two child evaluations sharing two of four PMCIDs yield an overlap of 0.5 on the record and a rendered sentence naming it;
  *Source:* §12. New items, line 1223

- [ ] **`CA-07`** · P1 · S · roadmap `V-18` · **State the refusal to aggregate an AOP-level ordinal as a position**
  add a paragraph to the §4C synthesis output and to the documentation page stating that no single AOP-level confidence value is produced, with the three reasons: ordinals are not probabilities and a product invents a cardinal scale (Collier 2003, already cited at `app.py:1447`);
  *Done when:* a rendering test asserts the paragraph is present in the AOP report; a roadmap edit removes the "multiplies per-KER variance" premise from G4.
  *Source:* §12. New items, line 1233

- [ ] **`CA-08`** · P1 · M · roadmap `V-19` · **Extract and render named alternative causes of the downstream key event**
  consume V-02's Step C disconfirmation arm to populate, per KER, a list of alternative or competing causes of the downstream key event named in the retrieved literature, each with its grounded statement id, and render them as the `C` nodes of the §7.2 structure block.
  *Done when:* `tests/unit/test_alternative_causes.py`, a fixture corpus containing a statement naming a competing cause of the downstream event yields one `C` node with its statement id;
  *Source:* §12. New items, line 1244

- [ ] **`CA-09`** · P1 · M · roadmap `V-20` · **Add the human-relevance step of the IPCS mode-of-action framework**
  add a prose topic that asks, per KER, whether the retrieved evidence supports qualitative and quantitative concordance of the relationship between the test species and humans, structured on the IPCS framework's own questions (Meek et al. 2014), with a required uncertainties field and no rating.
  *Done when:* `tests/unit/test_human_relevance.py`, the topic renders for a fixture record, cites only statement ids admitted for the KER, carries a non-empty uncertainties field, and produces no `ConfidenceLevel`.
  *Source:* §12. New items, line 1254

- [ ] **`CA-10`** · P1 · S · roadmap `V-21` · **Correct the public claim about the implemented framework**
  rewrite `app.py:1381-1384`, the heading at `:2497`, the methodology note at `:2541` and `report.py:571` so that the stated scope is: ratings on two of the three OECD tailored Bradford Hill considerations (biological plausibility and empirical support) at the KER level, essentiality at the AOP level per Handbook §4B, and quantitative understanding as a Handbook §3I element that is not a tailored consideration.
  *Done when:* a source test asserts that no user-facing string under `backend/` contains the phrase "the three OECD tailored Bradford Hill considerations";
  *Source:* §12. New items, line 1264

- [ ] **`CA-11`** · P1 · S · roadmap `V-22` · **Restore the AOP test fixtures**
  `tests/fixtures/aop/` is an empty directory. Commit `two_ker_aop.xml` and `missing_adjacency_aop.xml`, or generate them from the snapshot in a fixture factory. Until then 53 unit tests error and one fails, and the AOP layer has no executed coverage.
  *Done when:* `python -m pytest tests/unit/test_aop_layer.py tests/unit/test_aop_authoring.py tests/unit/test_aop_cancellation.py` collects and runs with zero errors.
  *Source:* §12. New items, line 1274


### P2, valuable, sequenced behind the above (3)

- [ ] **`CA-12`** · P2 · M · roadmap `V-23` · **Evidence-set leave-one-out and selection-cap sensitivity**
  add a replay analysis that, for each rated axis of a stored record, re-rates with the highest-ranked supporting statement removed, and re-rates at a second value of `MAX_STMTS_PER_KEY`, reporting whether the ordinal moves. Publish both as a stability line beside the rating.
  *Done when:* a replay test over a stored fixture record reports, per axis, the rating under the full selected set, under leave-one-out and under the second cap, and flags an axis whose ordinal moves under either. *Deps:* R-20.
  *Source:* §12. New items, line 1281

- [ ] **`CA-13`** · P2 · S · roadmap `V-24` · **Design-by-conclusion cross-tabulation per axis**
  cross-tabulate `study_type` against statement polarity per rated axis and render it, so a reader can see whether the in vitro evidence and the in vivo evidence point the same way and whether reviews agree with primary studies.
  *Done when:* a rendering test asserts the table appears per rated axis with one row per `study_type` present and columns for supporting and counter counts, and that the word "triangulation" does not appear in the rendered text.
  *Source:* §12. New items, line 1291

- [ ] **`CA-14`** · P2 · M · roadmap `V-25` · **Publish the quantitative-object census across assessed KERs**
  aggregate `QuantitativeObject` results across all stored evaluations into a census: for how many KERs does the retrieved Open Access literature contain an equation or fitted model, a named point estimate with units, or a lag measured from a time course, and for how many only a direction.
  *Done when:* a script produces the census from the store with per-kind counts and a `direction_only` column, and a test asserts the counts reconcile with `QuantitativeObject.found` evaluated independently on a fixture subset. ---
  *Source:* §12. New items, line 1300


## `lane_statistics.md`

Evidence evaluation, measurement and benchmark design. **12 tasks.**


### P0, blocks the goal it sits under (3)

- [ ] **`ST-01`** · P0 · S · roadmap `S-15` · **Withdraw the reproducibility sentence from every exported report until it is re-measured**
  Replace the constant with a sentence that names only what the archived runs support and attaches its configuration: the retrieved-corpus Jaccard per KER, the byte-identical statement recurrence (0.302 pairwise), the per-axis read-set Jaccard, the rating-call unanimity with its Wilson interval and its denominator defined, and the verdict model id, k and date of the study.
  *Done when:* `tests/unit/test_report_claims.py` asserts that the methods block of a rendered report contains no proportion without an accompanying n, and that every reproducibility figure it prints names a verdict model id and a date;
  *Source:* §8. New items, line 803

- [ ] **`ST-02`** · P0 · M · roadmap `S-16` · **Rewrite S-03's unit, axis list and reference definition against what the snapshot publishes**
  Set the unit to one `(AOP, KER, field)` reference grading with KER as a clustering variable; set the compared fields to `evidence` versus Ponder's integrated indicator and `quantitative-understanding-value` versus Ponder's quantitative-understanding axis;
  *Done when:* `scripts/benchmark_agreement.py --field evidence` refuses to run when two rows share a KER id and the variance is not cluster-adjusted; a synthetic table with a known weighted kappa reproduces the published value;
  *Source:* §8. New items, line 809

- [ ] **`ST-03`** · P0 · S · roadmap `S-17` · **Publish the reference's own internal consistency as the measured ceiling**
  Add `scripts/reference_consistency.py` computing these from the pinned snapshot and writing `reference_consistency.json` with the snapshot release and sha256; cite the figure wherever an agreement target is stated, and state both readings of what it measures (shared authorship may inflate it;
  *Done when:* `make reference-consistency` regenerates the file from the pinned snapshot with identical values; the committed analysis plan (ST-02) quotes the figure and its CI;
  *Source:* §8. New items, line 815


### P1, needed for the goal, does not block it (9)

- [ ] **`ST-04`** · P1 · S · roadmap `S-24` · **Every published proportion carries its n and an interval**
  One helper, `backend/synthesis/proportions.py:render_proportion(k, n)`, returning "k of n (p%, 95% CI [lo, hi])" by the Wilson method, refusing to render a percentage when n < 10 and rendering "k of n" instead. Route every published proportion through it.
  *Done when:* `tests/unit/test_proportions.py` asserts `render_proportion(2, 3)` returns no percentage; a report-rendering test asserts no `%` appears in a rendered report without an n within the same sentence;
  *Source:* §8. New items, line 821

- [ ] **`ST-05`** · P1 · S · roadmap `S-25` · **Stop writing `evidence_confidence` on new records, and change the two tests that lock it in**
  Set `evidence_confidence` to `INSUFFICIENT` on every new record, or make the field optional and leave it unset; delete `EVIDENCE_CONFIDENCE_RUBRIC` and the independence sentence;
  *Done when:* a record produced by a run on the current tree has `evidence_confidence` unset or `Insufficient`; `grep EVIDENCE_CONFIDENCE_RUBRIC backend/` returns nothing;
  *Source:* §8. New items, line 827

- [ ] **`ST-06`** · P1 · M · roadmap `S-26` · **Render the per-rating evidence block in every exported document**
  One shared renderer, used by `report.py` and `aopwiki_page.py`, emitting a fixed block under every rated axis: level; k and the per-call levels or "not replicated (k=1)"; "rated over N admissible statements, M human-validated";
  *Done when:* `tests/unit/test_report_evidence_block.py` asserts the rendered Markdown and the AOP-Wiki page block each contain all ten elements for a rated axis and the abstention elements for an unrated one;
  *Source:* §8. New items, line 833

- [ ] **`ST-07`** · P1 · S · roadmap `S-27` · **Replace the vote agreement percentage with the vote itself**
  Publish the ordered vote levels, which `extra["vote"]["levels"]` already holds (`verdict_engine.py:751`), as the primary rendering: "Moderate by ordinal median of 3 calls (High, Moderate, Moderate)".
  *Done when:* a report-rendering test asserts the vote levels appear and that no bare percentage derived from k ≤ 5 appears; `prisma_counts` no longer carries `bp_vote_agreement_pct`.
  *Source:* §8. New items, line 839

- [ ] **`ST-08`** · P1 · M · roadmap `S-28` · **Commit the sample-size and power calculation instead of asserting n**
  Add `scripts/benchmark_power.py` reading the reference marginals from the pinned snapshot and reporting, for a grid of n and true kappa, the CI half-width and the power of the stated criterion under a KER-clustered resampling model; commit its output as the sizing appendix to the analysis plan.
  *Done when:* `make benchmark-power` reproduces the committed table from the pinned snapshot; the analysis plan's n cites a row of that table; the plan names the held-out complement and the sampling seed.
  *Source:* §8. New items, line 845

- [ ] **`ST-09`** · P1 · S · roadmap `S-29` · **An agreement coefficient is never reported without its marginals and signed difference**
  Make the reporting unit a block, not a coefficient: both marginal distributions, the full confusion matrix, weighted kappa with its clustered CI, Gwet's AC2, the mean signed ordinal difference with its CI, and the Bowker statistic.
  *Done when:* `scripts/benchmark_agreement.py` refuses to emit a coefficient without the block;
  *Source:* §8. New items, line 851

- [ ] **`ST-10`** · P1 · S · roadmap `S-30` · **R-20's ordinal-distance threshold must count abstention flips**
  Report two quantities per axis in the stability harness: maximum ordinal distance over the rated levels, and the count of replicates whose `abstention_kind` differs from the modal one, with `call_failed` replicates excluded from both and counted separately. Thresholds on both.
  *Done when:* `tests/stability/test_verdict_variance.py` asserts that a fixture of five replicates reading `Low, Low, Low, Low, Not Specified` fails the stability gate.
  *Source:* §8. New items, line 857

- [ ] **`ST-11`** · P1 · S · roadmap `S-31` · **Commit the test fixtures the suite requires, or skip the tests that need them**
  Commit `two_ker_aop.xml` (it is a fixture, not data). For `test_runs/`, either commit a single minimal archived record as a fixture, or mark the dependent tests `skipif` on the directory's absence with a message naming D-05, so a clean checkout reports 22 skips and not 22 failures.
  *Done when:* `git clone && pytest tests/unit` on a clean checkout reports zero errors and zero failures attributable to missing inputs; skipped tests name the reason.
  *Source:* §8. New items, line 863

- [ ] **`ST-12`** · P1 · S · roadmap `S-32` · **A review whose calls did not run cannot enter any denominator**
  Beyond S-10's `calls_attempted` / `calls_failed`, add `calls_skipped_no_client` and make `no_findings` require `calls_attempted > 0 and calls_failed == 0`. Add a ledger query returning, per stored review, the three counts, so a benchmark can state its denominator.
  *Done when:* `tests/unit/test_review_endpoint.py` asserts that a review run with `client=None` stores `no_findings=False` and `calls_attempted == 0`; a store-level test returns the three counts for a mixed fixture.
  *Source:* §8. New items, line 869


## `lane_visualisation.md`

Visualisation and the visual encoding system. **17 tasks.**


### P0, blocks the goal it sits under (3)

- [ ] **`VZ-01`** · P0 · S · roadmap `P-37` · **The AOP overall-assessment screen omits quantitative understanding**
  Render all three considerations in the chip strip, each prefixed with its visible axis letter (`BP`, `ES`, `QU`) exactly as `AopPathway.tsx:655-661` does. Where a relationship carries no ratings, render the three slots as "not assessed" and not as empty space.
  *Done when:* `frontend/src/components/aop/__tests__/AopAssessment.test.tsx`, asserts that for a relationship whose ratings are `{biological_plausibility: 'High', empirical_support: 'High', quantitative_understanding: 'Low'}` the chip strip contains the text `Low` and three pills, and that each pill is preceded by a visible axis abbreviation in the accessible name.
  *Source:* §7. New items, line 558

- [ ] **`VZ-02`** · P0 · M · roadmap `P-38` · **The AOP page exports the non-Handbook roll-up and omits the three Handbook calls**
  Replace the single rating column with four: `Biological plausibility`, `Empirical support`, `Quantitative understanding`, and the roll-up retained in a fifth column explicitly headed `KER confidence summary (Ponder, outside the Handbook)`.
  *Done when:* `tests/unit/test_aop_page.py`, asserts that the rendered HTML relationship table contains the four column headers and that the roll-up header contains the substring `outside the Handbook`;
  *Source:* §7. New items, line 583

- [ ] **`VZ-15`** · P0 · S · roadmap `P-39` · **Restore the frontend test runner, the config and the shape fixture**
  Add the four devDependencies at the versions the 2026-12-01 status names, add a `test` script, restore `frontend/vitest.config.ts` pointing `setupFiles` at `src/test/setup.ts`, and restore the shape fixture under the `_shape_fixture` banner that `src/fixtures/index.ts:40-57` describes.
  *Done when:* `npm run typecheck` exits 0 and `npm run test` collects all ten files and passes; `npm run build` exits 0; CI fails if `tsc --noEmit` exits non-zero.
  *Source:* §7. New items, line 918


### P1, needed for the goal, does not block it (8)

- [ ] **`VZ-03`** · P1 · M · roadmap `P-52` · **Build the P-06 heatmap on the encoding system of VZ-05**
  The design in section 8.3 of this report. Rows are relationships in pathway order, columns are exactly the three Handbook considerations, a per-endpoint essentiality strip sits on the row axis, the non-Handbook roll-up is deliberately excluded, and absence states are off the lightness ramp.
  *Done when:* `frontend/src/components/aop/__tests__/WoeHeatmap.test.tsx`, asserts that (a) the matrix renders exactly three rating columns and no cell derived from `ker_confidence_summary`;
  *Source:* §7. New items, line 612

- [ ] **`VZ-04`** · P1 · M · roadmap `P-53` · **No single place defines what a colour means**
  One token module per side. `frontend/src/design/tokens.ts` exports the ramp, the absence states, the status colours and the neutrals; every component imports from it and no component declares a hex literal for a rating.
  *Done when:* `tests/unit/test_design_tokens.py`, asserts that `frontend/src/design/tokens.ts` and `backend/synthesis/tokens.py` resolve every rating state to byte-identical hex values, and a repository grep assertion that no file under `frontend/src/components/` or `backend/synthesis/` contains a hex literal matching the rating palette outside the token module.
  *Source:* §7. New items, line 639

- [ ] **`VZ-05`** · P1 · M · roadmap `P-54` · **An ordinal rating must survive greyscale and colour-vision deficiency**
  Adopt the five-state encoding of section 8.1: a single-hue lightness ramp for the three ordered levels, monotone and verified, with a redundant glyph; the two absence states off the ramp with no solid fill, carrying a dotted border and a hatch respectively.
  *Done when:* `tests/unit/test_rating_encoding.py`, for every rating state in the token module, asserts that (a) relative luminance is strictly monotone across High, Moderate and Low;
  *Source:* §7. New items, line 668

- [ ] **`VZ-06`** · P1 · S · roadmap `P-55` · **The KER graph places "not assessed" on the rating ramp**
  Keep the width ramp for the three ratings. Draw an unrated relationship at the Low width with no fill continuity: a hairline double stroke or an open stroke with the ground showing through, so it is visibly off the ramp and not at its weak end.
  *Done when:* `frontend/src/components/__tests__/NetworkGraph.test.tsx`, asserts that the edge style produced for `woe: 'Not Specified'` carries `data-state="not-assessed"` and that its `strokeWidth` is not strictly less than the `strokeWidth` produced for `woe: 'Low'`.
  *Source:* §7. New items, line 697

- [ ] **`VZ-07`** · P1 · S · roadmap `P-56` · **One grey means two things, and the stale dash erases the indirect dash**
  Put staleness on its own channel: a hatched overlay or a halo on the edge, not a colour that another state already owns, and composable with the indirect dash so a stale indirect edge shows both.
  *Done when:* `frontend/src/components/__tests__/NetworkGraph.test.tsx`, asserts that an edge with `ratings_stale: true, adjacency: 'non-adjacent'` carries both the stale marker and the non-adjacent dash;
  *Source:* §7. New items, line 716

- [ ] **`VZ-08`** · P1 · M · roadmap `P-57` · **An exported figure carries no legend, no caption and no provenance**
  Export a composed figure, not a viewport: render the graph, the legend and a caption block into one offscreen container and rasterise that. Set an opaque ground.
  *Done when:* `frontend/src/components/__tests__/NetworkGraph.test.tsx`, asserts that the element passed to the rasteriser contains the legend node and a caption node, and that the caption text contains the full evaluation id, the version and the snapshot release.
  *Source:* §7. New items, line 741

- [ ] **`VZ-09`** · P1 · M · roadmap `P-58` · **PRISMA is stored as a flow and rendered as neither**
  Render one PRISMA diagram from `prisma_counts` and `prisma_excluded`, as inline SVG with no JavaScript so it survives print and the zip bundle: a single identification-to-included column with an excluded box beside each transition carrying its count and its reason phrase.
  *Done when:* `tests/unit/test_prisma_figure.py`, asserts that for a record whose counts and exclusions are populated, the rendered figure contains one node per phase in `prisma_counts` and one excluded box per key in `prisma_excluded`;
  *Source:* §7. New items, line 769

- [ ] **`VZ-13`** · P1 · M · roadmap `P-59` · **The explorer paints AOP-Wiki's ratings in Ponder's rating colours**
  Split the palette by variable type. Nominal variables (classification, direction, adjacency, endpoint assignment) take a categorical palette with no implied order; ordinal variables (rating, status, completeness, literature) take the sequential ramp of VZ-05;
  *Done when:* `frontend/src/explorer/__tests__/schemes.test.ts`, asserts that no colour value appears in both the nominal and the ordinal palette;
  *Source:* §7. New items, line 867


### P2, valuable, sequenced behind the above (5)

- [ ] **`VZ-10`** · P2 · S · roadmap `P-67` · **Rating pills are shown without a visible axis key**
  Prefix every rating pill, everywhere it appears outside a labelled table column, with its visible axis abbreviation, and give the abbreviation an `abbr` title carrying the full name.
  *Done when:* `frontend/src/components/aop/__tests__/AopRail.test.tsx`, asserts that each of the three pills in a relationship entry is preceded by a visible text node matching `/^(BP\|ES\|QU)$/` and that the accessible name of the group names all three considerations.
  *Source:* §7. New items, line 799

- [ ] **`VZ-11`** · P2 · S · roadmap `P-68` · **The rating triad is spent decoratively on the public page**
  Either replace the rule with a neutral device, or replace it with the real three-class coverage figure it resembles, labelled. A colour that means a rating anywhere in the product should not appear anywhere in the product meaning nothing.
  *Done when:* `frontend/src/components/__tests__/LandingPage.test.tsx`, asserts that no element in the landing page carries a background colour belonging to the rating ramp unless it is inside a figure with a legend.
  *Source:* §7. New items, line 819

- [ ] **`VZ-12`** · P2 · S · roadmap `P-69` · **Decide the fate of the two orphaned visual components**
  Restore the coverage band to the landing page, and bring its conventions forward as the house pattern for every figure. Delete `AopChain.tsx`, or restore it with its illustrative-ratings notice intact; do not leave it compiled and unreachable.
  *Done when:* `frontend/src/components/__tests__/LandingPage.test.tsx`, asserts that the coverage figure renders, that every segment carries a permanent visible label with its count and share, and that the class with no pathway drawn is distinguished by a pattern and not only by a colour.
  *Source:* §7. New items, line 840

- [ ] **`VZ-14`** · P2 · M · roadmap `P-70` · **The explorer canvas has no text alternative**
  Mark the canvas `aria-hidden` and add a table equivalent of the current view, reading the same filtered node and edge set and the same colour-by grouping, with the group names and counts as text. One table, re-rendered when the view changes, not a parallel data path.
  *Done when:* `frontend/src/explorer/__tests__/alt.test.ts`, asserts that the canvas carries `aria-hidden="true"`, that a table equivalent is present, and that its row count equals the number of visible nodes after the current filters.
  *Source:* §7. New items, line 896

- [ ] **`VZ-16`** · P2 · S · roadmap `P-71` · **A figure caption states what the figure shows**
  Give every figure a caption whose text is a descriptive statement of what the figure shows, never an interpretation, with the provenance line beneath it. Move interpretive claims out of tooltips and into the surrounding prose, where they can be cited. Every figure in a report takes a number.
  *Done when:* `tests/unit/test_figure_captions.py`, asserts that every figure emitted by the report generators carries a caption element and a provenance line naming the record version and the AOP-Wiki snapshot release, and a repository assertion that no `what` string in `aopwikiCoverage.ts` contains an evaluative phrase from an agreed list.
  *Source:* §7. New items, line 952


### P3, valuable, sequenced behind the above (1)

- [ ] **`VZ-17`** · P3 · S · roadmap `P-72` · **Two landing palettes are in the tree with no recorded decision**
  Record the decision in `docs/DECISIONS.md`, delete the generator and the mock that were not chosen, and make the shipped landing page obey the chosen skin's own stated rule on where the trio may be spent.
  *Done when:* `docs/DECISIONS.md` carries a dated entry naming the chosen palette and its reason, and the repository root contains one landing mock and one generator.
  *Source:* §7. New items, line 976


## `lane_data_exports.md`

Grounding engine, data layer and every export path. **17 tasks.**


### P0, blocks the goal it sits under (6)

- [ ] **`DX-01`** · P0 · M · roadmap `D-8` · **Re-verify every stored span against its source body, as a standing check**
  Add `scripts/verify_spans.py <evaluation_id\|--all>`: for each stored statement, read the cached body (pinned to `span.jats_sha256` once DX-02 lands, else newest), re-chunk with `JatsChunker`, and classify the span as `exact` / `offsets_moved` / `quote_absent` / `paragraph_absent` / `body_absent`.
  *Done when:* `tests/unit/test_verify_spans.py`: a seeded store with one exact span, one whose cached body was replaced by text not containing the quote, and one whose paper is absent, yields exactly one row in each class and exit status 1;
  *Source:* §8. New items, line 752

- [ ] **`DX-02`** · P0 · S · roadmap `D-9` · **Put the document digest on the span**
  Add `jats_sha256: str \| None` to `PassageSpan`, populated at grounding time from `FetchResult.body_digests[pmcid]`; add the column to `statement_bank` in a numbered migration; backfill where the host evaluation's `corpus_digest` holds the paper and leave null otherwise, never guessed.
  *Done when:* `tests/unit/test_span_digest.py`: a newly grounded statement's span carries the digest `FetchResult` recorded for its PMCID; a bank row written from it carries the same value;
  *Source:* §8. New items, line 767

- [ ] **`DX-03`** · P0 · S · roadmap `D-10` · **Commit the test fixtures and add the two absent AOP fixtures**
  Track `tests/fixtures/` in full; author `two_ker_aop.xml` and `missing_adjacency_aop.xml` to the shapes the three AOP test modules require; add a CI step that fails when a path under `tests/fixtures/` is untracked.
  *Done when:* `git ls-files tests/fixtures \| wc -l` is greater than zero on a clean checkout and `pytest tests/unit` reports 0 errors; a deliberately untracked new fixture fails the CI check.
  *Source:* §8. New items, line 779

- [ ] **`DX-04`** · P0 · M · roadmap `D-11` · **An export provenance block, mandatory on every artefact**
  Add `backend/synthesis/provenance_block.py` exposing `provenance_rows(record) -> list[tuple[str, str]]` and renderers for Markdown, HTML and XML.
  *Done when:* `tests/unit/test_export_provenance.py`: the fourteen fields of §9.1 appear in all five renderers for a record carrying a full fingerprint;
  *Source:* §8. New items, line 789

- [ ] **`DX-05`** · P0 · M · roadmap `D-12` · **Mark bank-reused evidence in every export, including the reference list**
  In every renderer, tag a reference whose PMCID is in no `pmcids_retrieved` as "reused from KER x; mechanism similarity s; validation status v"; split the reference list into "retrieved for this assessment" and "reused from prior assessments";
  *Done when:* `tests/unit/test_bank_marking.py`: an export built from a record whose statements are all bank-reused renders zero references under "retrieved for this assessment" and names the source KER for each;
  *Source:* §8. New items, line 803

- [ ] **`DX-07`** · P0 · S · roadmap `D-13` · **Attribute a validation to a person**
  As D-06 (add `user_id`, populated from the authenticated caller, historic rows left null), plus: record in the schema note that validations before migration N are unattributed, and make every surface that counts validations state how many are unattributed.
  *Done when:* As D-06, plus a report assertion: an evaluation whose validations are all pre-migration renders "556 validations, none attributable to a named person" and not a count presented as attributed.
  *Source:* §8. New items, line 827


### P1, needed for the goal, does not block it (7)

- [ ] **`DX-06`** · P1 · S · roadmap `D-14` · **Fix `verify_corpus.py --refetch` and give it a test**
  Call `fetch_fulltext_xml`; narrow the exception to the fetch errors the client actually raises and let an `AttributeError` propagate; replace the local `_sha` with `store.digest.jats_digest`.
  *Done when:* `tests/unit/test_verify_corpus.py` gains a `--refetch` case with a stub client returning a changed body: the script reports CHANGED and exits 1; a stub raising `EpmcUnavailable` reports unverifiable;
  *Source:* §8. New items, line 817

- [ ] **`DX-08`** · P1 · S · roadmap `D-15` · **Bound and relocate the grounding-diagnostics output**
  Take the directory from settings with a default inside the data directory; cap the number of retained files and the entry count per file; drop `log_gemini_request` / `log_gemini_response`; replace `datetime.utcnow()` with `datetime.now(timezone.utc)`;
  *Done when:* `tests/unit/test_grounding_diagnostics.py`: the session writes to the configured directory and nowhere else; with the retention cap at 3 a fourth save leaves exactly 3 files;
  *Source:* §8. New items, line 837

- [ ] **`DX-09`** · P1 · S · roadmap `D-16` · **Pin the replay to the recorded revision**
  Thread an optional `pinned_shas: dict[str, str]` through `fetch_full_texts` and the orchestrator, sourced from `record.corpus_digest` when `PONDER_REPLAY` is set, and pass it to `fetch_fulltext_xml`. Refuse a replay of a record with no `corpus_digest` instead of running it.
  *Done when:* `tests/unit/test_jats_cache.py` gains an end-to-end clause: a replay of a stored record whose paper has two cached revisions reads the recorded one;
  *Source:* §8. New items, line 849

- [ ] **`DX-10`** · P1 · M · roadmap `D-17` · **A KER-level declared lossy-field manifest, and stop the AOP page claiming nothing is lost**
  Extend the manifest from identity losses to content losses, classify every field of `EvaluationRecord`, `TopicResult`, `GroundedStatement` and `PassageSpan` as `round-trip` / `vendor-specific-only` / `dropped` / `derived`, emit it as `<lossy-fields>` in the **KER** XML and as a table in the KER report and page, and replace the empty-manifest sentence with the vendor-specific-only statement.
  *Done when:* `tests/unit/test_lossy_manifest.py`: every field of the four models appears in the classification map, and a field added to any of them without a classification fails the test;
  *Source:* §8. New items, line 859

- [ ] **`DX-11`** · P1 · M · roadmap `D-18` · **Round-trip the KER export**
  `tests/unit/test_xml_roundtrip.py`: build → `validate_xml` → `etree.fromstring` → assert every field in `ROUNDTRIP_FIELDS` survives with its value, and assert every field classified `dropped` is absent from the AOP-Wiki part of the document while present in the vendor-specific part where DX-10 says it should be.
  *Done when:* the round-trip test passes on a fixture record with all sixteen topics populated; adding a field to `EvaluationRecord` without classifying it fails.
  *Source:* §8. New items, line 874

- [ ] **`DX-12`** · P1 · M · roadmap `D-19` · **Split the cache out of the evaluation database**
  Move `pmcid_cache` to a separate DuckDB file selected by `PONDER_CACHE_DB` (defaulting beside the main one), with a numbered migration that copies the rows and drops the table;
  *Done when:* after the migration the evaluation database holds no `pmcid_cache` and every `get_cached_jats` still resolves;
  *Source:* §8. New items, line 883

- [ ] **`DX-16`** · P1 · M · roadmap `D-20` · **A regenerable census with a meta sidecar**
  As D-02, plus: track `data/aop-wiki-snapshot.xml.meta.json` (or move it out of the gitignored `data/`), and have `build_census.py` refuse to run when the snapshot on disk does not match the release named in the meta file.
  *Done when:* As D-02, plus: the meta file is tracked, and `build_census.py` exits non-zero with both release strings named when they disagree.
  *Source:* §8. New items, line 918


### P2, valuable, sequenced behind the above (3)

- [ ] **`DX-14`** · P2 · S · roadmap `D-21` · **Include the XML and the report in the KER bundle**
  Add `ker_{id}_v{ver}.xml`, `ker_{id}_v{ver}_report.md` and a `PROVENANCE.txt` built from DX-04 to `build_aopwiki_page_bundle`.
  *Done when:* the ZIP namelist contains the HTML, the assets, the XML, the Markdown report and `PROVENANCE.txt`; the XML inside the ZIP is byte-identical to `GET /evaluation/{id}/xml`.
  *Source:* §8. New items, line 901

- [ ] **`DX-15`** · P2 · XS · roadmap `D-22` · **Declare an omitted `<applicability>` instead of dropping it**
  Emit nothing in the AOP-Wiki part (the XSD allows absence) but always add an entry to the DX-10 manifest naming applicability as omitted and why.
  *Done when:* a record with no applicability rows exports with no `<applicability>` and a manifest row reading "applicability omitted: no sex rows and no structural taxonomy"; `validate_xml` clean.
  *Source:* §8. New items, line 909

- [ ] **`DX-17`** · P2 · S · roadmap `D-23` · **Record which snapshot a stored evaluation was grounded against**
  Persist the snapshot sha256 and release date on the record, not only a 12-character identifier; add a `snapshot_releases(version, release, sha256, downloaded_at)` table written at ingestion; have the report state "snapshot not resolvable" when the record's version is absent from it.
  *Done when:* a record ingested after the change carries both the release date and the sha256;
  *Source:* §8. New items, line 926


### P3, valuable, sequenced behind the above (1)

- [ ] **`DX-13`** · P3 · XS · roadmap `D-24` · **Name the KER page bundle after the evaluation**
  `app.py:1296-1297` sets `filename="sample.zip"`; emit `ker_{ker_id}_v{version}.zip` as the AOP route already does.
  *Done when:* a request to `/evaluation/{id}/aopwiki.zip` returns a `Content-Disposition` naming the KER and the version; no test asserts the literal "sample".
  *Source:* §8. New items, line 895


## `lane_research_usage.md`

Research usage, scientific fitness and policy. **20 tasks.**


### P0, blocks the goal it sits under (6)

- [ ] **`TX-01`** · P0 · S · roadmap `S-18` · **No intended-use, out-of-scope or acceptable-use statement exists**
  Adopt the text drafted in §9 of this report as five constants in one module (`backend/policy_text.py`), imported by the About panel, the Docs page, both report renderers and the AOP-Wiki page block: `INTENDED_USE`, `OUT_OF_SCOPE`, `HUMAN_IN_THE_LOOP`, `REGULATORY_BOUNDARY`, `ACCEPTABLE_USE`.
  *Done when:* `tests/unit/test_policy_text.py` asserts that each of the five constants appears in the Docs page render, in the Markdown report render, in the HTML report render and in the AOP-Wiki page render, and that `frontend/src` imports the same strings from one source;
  *Source:* §8. New items, line 653

- [ ] **`TX-02`** · P0 · S · roadmap `S-19` · **Version identity is incoherent across the version log, the tags and the code**
  Either create the annotated tag and raise `APP_VERSION` in the three declaration sites, or amend `VERSIONS.md` to record v1.0.0 as prepared and untagged with 0.2.0 as the running version. Add a single source for the version that the other two read, or a test that asserts the three agree.
  *Done when:* `tests/unit/test_app_info.py` asserts `backend.app_info.APP_VERSION` equals the `version` in `pyproject.toml` and the `APP_VERSION` in `frontend/src/appInfo.ts`, and that a git tag `v{APP_VERSION}` exists or that `VERSIONS.md` marks that version untagged.
  *Source:* §8. New items, line 671

- [ ] **`TX-03`** · P0 · M · roadmap `S-20` · **The AOP-Wiki export gate measures retrieval failure, not evidence adequacy**
  Keep `partial` as the retrieval-failure measure it is and add a separate `export_fitness` object computed at export time carrying: the read-to-identified ratio, the per-axis distinct source count, the in-domain study-record count against the authored applicability, and the human-validated fraction.
  *Done when:* `tests/unit/test_export_fitness.py` asserts that a record with `n_accepted == 0` on any rated axis returns 403 from the AOP-Wiki page route with the reason named;
  *Source:* §8. New items, line 687

- [ ] **`TX-04`** · P0 · S · roadmap `S-21` · **The concordance re-read's same-experiment determination is counted and then discarded**
  Add `same_experiment` to the merge in `_merge_concordance`, writing it only when the target's value is `None` (the same first-read-wins rule as the paired fields). Render it in the study-record table in both report renderers and in the AOP-Wiki page block.
  *Done when:* `tests/unit/test_concordance.py` asserts that a re-read payload carrying `same_experiment: false` leaves the stored record with `same_experiment is False`;
  *Source:* §8. New items, line 706

- [ ] **`TX-10`** · P0 · S · roadmap `S-22` · **`prompts.py` does not compile on the declared minimum Python version**
  Either raise the declared floor to `>=3.12` in `pyproject.toml` and the ruff target, or hoist the expression out of the f-string. Prefer the first if 3.12 syntax is wanted elsewhere; state the decision in `DECISIONS.md`.
  *Done when:* a CI job runs `python -m compileall backend/` on the lowest version `requires-python` admits and fails the build on any `SyntaxError`.
  *Source:* §8. New items, line 800

- [ ] **`TX-11`** · P0 · S · roadmap `S-23` · **54 tests cannot run because `tests/fixtures/` was never committed**
  Commit the fixture tree. If `two_ker_aop.xml` no longer exists anywhere, regenerate it from the snapshot and commit it with a note recording the AOP it was cut from.
  *Done when:* on a fresh clone with no untracked files, `pytest tests/unit` collects and runs every test with zero `FileNotFoundError`; CI runs the suite on every push (R-35) so the condition cannot recur.
  *Source:* §8. New items, line 814


### P1, needed for the goal, does not block it (12)

- [ ] **`TX-05`** · P1 · M · roadmap `S-33` · **Study-record species is free text, so concordance cannot be aggregated or matched to the authored domain**
  Add `taxon_id` and `taxon_source` to `StudyEvidenceRecord`, resolved through the existing taxonomy module, with the strain or stock kept separately in a `strain` field and the model's free-text `species` retained verbatim as the paper's own words. Resolve on extraction;
  *Done when:* `tests/unit/test_taxonomy.py` asserts that the five Rattus and Mus variants above resolve to two distinct `taxon_id` values with their strains preserved;
  *Source:* §8. New items, line 728

- [ ] **`TX-06`** · P1 · S · roadmap `S-34` · **Widen H-19's acceptance criterion to the report renderers**
  Replace H-19's grep scope with all of `backend/` and `frontend/src`. Separately, the table at `app.py:1675-1680` headed "Rating rubric (Becker Table 1, verbatim)" is a paraphrase; generate it from the `prompts.py` constants or delete the word "verbatim".
  *Done when:* a grep test over `backend/` and `frontend/src` asserts no surface pairs "Becker" with "Table 1" or "descriptors"; a render test asserts the Docs rubric table text is identical to the corresponding `prompts.py` constants.
  *Source:* §8. New items, line 749

- [ ] **`TX-07`** · P1 · S · roadmap `S-35` · **Widen P-21 to the README, ARCHITECTURE and the Docs page**
  Remove or correct every site. Fold the provider description into one generated block read from `PROVIDER_MODEL_CHOICES`, so a provider change cannot leave prose stale.
  *Done when:* a grep test over `README.md`, `ARCHITECTURE.md`, `.env.example`, `backend/` and `frontend/src` fails on any occurrence of a provider name not present in `PROVIDER_MODEL_CHOICES`.
  *Source:* §8. New items, line 762

- [ ] **`TX-08`** · P1 · S · roadmap `S-36` · **The Docs page topic table lists twelve of sixteen registered topics**
  Generate the table from the registry at render time instead of maintaining it by hand. The registry already exposes key, label, handbook section, kind and rated flag (`topics.py:284`).
  *Done when:* `tests/unit/test_docs_page.py` asserts the rendered table has one row per entry in the topic registry and that each row's handbook section string equals the registry's.
  *Source:* §8. New items, line 774

- [ ] **`TX-09`** · P1 · S · roadmap `S-37` · **The Docs page gives opposite answers on whether tables and figures are indexed**
  Delete the stale paragraph; state the indexed unit types once, generated from or tested against `JatsChunker`'s actual unit kinds.
  *Done when:* `tests/unit/test_docs_page.py` asserts that every unit kind `JatsChunker.chunk()` can emit is named in the Docs page retrieval section, and that the phrase "Tables and figures are skipped" does not appear.
  *Source:* §8. New items, line 788

- [ ] **`TX-12`** · P1 · M · roadmap `S-38` · **The unit suite reads untracked live run output by CWD-relative path**
  Cut small, committed fixtures from the records the tests actually need and resolve them from `Path(__file__).parent`, not from the working directory. Where a test genuinely needs a whole real record, commit one reduced record under `tests/fixtures/records/` with the fields it asserts on preserved.
  *Done when:* `pytest tests/unit` passes when invoked from a directory other than the repository root on a clone with no untracked files.
  *Source:* §8. New items, line 827

- [ ] **`TX-13`** · P1 · S · roadmap `S-39` · **Exports lose the human-validated fraction, and `evidence_confidence` is stored uncapped**
  Render "rated over N admissible statements, M human-validated" per axis in both report renderers and in the AOP-Wiki page rating badges, from one shared helper.
  *Done when:* `tests/unit/test_syntheses.py` asserts the fraction appears per axis in the Markdown report, the HTML report and the AOP-Wiki page block;
  *Source:* §8. New items, line 841

- [ ] **`TX-14`** · P1 · M · roadmap `S-40` · **There is no citation and attribution policy, and the two citation instructions disagree**
  Replace both with one policy, drafted in §9.7, stating what to cite for the tool, what to cite for the assessment, and what run identifiers must accompany any reported result. Emit a ready-to-paste provenance block at the end of every report and page export, built from the fingerprint.
  *Done when:* `tests/unit/test_syntheses.py` asserts every exported report and page carries a provenance block containing the evaluation id, version, AOP-Wiki snapshot version, every model id in the fingerprint and the prompt-bundle hash;
  *Source:* §8. New items, line 858

- [ ] **`TX-16`** · P1 · M · roadmap `S-41` · **A-12's method record needs a validation tier vocabulary and a demonstration-domain field**
  Fix `evidence_class` as a closed vocabulary {`oecd_tg`, `iso_or_cen`, `validated_not_tg`, `published_method`, `single_use`, `unknown`} with a `guideline_ref` field holding the number where one applies.
  *Done when:* `tests/unit/test_ke_methods.py` asserts that `evidence_class` outside the vocabulary is refused at the model boundary; that an entry naming an OECD TG number resolves to `oecd_tg` and carries `guideline_ref`;
  *Source:* §8. New items, line 886

- [ ] **`TX-17`** · P1 · S · roadmap `S-42` · **A-13's extraction contract must reject downstream causation, and must carry the chemical registry and tested form**
  Require the extraction contract to assert interaction with, or action upon, the molecular target the MIE names. Store `chemical_registry` alongside `chemical_ids`. Add `tested_form`, recorded as the paper states it with its span, or the candidate is rejected.
  *Done when:* `tests/unit/test_stressors.py` asserts that a fixture paragraph merely mentioning a chemical alongside the event yields no candidate;
  *Source:* §8. New items, line 906

- [ ] **`TX-18`** · P1 · M · roadmap `S-43` · **The retrieved corpus is severely recency-skewed, and relaxing the plausibility window does not repair it**
  Diagnose the cause in the retrieval lane. Independently of the fix, report the corpus year distribution in the PRISMA block and in both report renderers, so the reader can see what the rating rests on.
  *Done when:* every exported report carries the publication-year distribution of the papers read; `tests/unit/test_prisma_render.py` asserts it is present and matches `articles_metadata`;
  *Source:* §8. New items, line 924

- [ ] **`TX-20`** · P1 · M · roadmap `S-44` · **No workflow step requires the human decision three surfaces say is required**
  Define one mandatory human decision point and enforce it at the export boundary, not at the rating boundary, so the pipeline stays usable as a drafting tool: an assessment may be run, read and exported as a *draft* with no validation, and may be exported as an AOP-Wiki page only after an authenticated user has recorded a per-axis adjudication (accept the rating, change it, or decline to call it) with a rationale.
  *Done when:* `tests/unit/test_route_policy.py` asserts the AOP-Wiki page route returns 403 with a named reason for a record carrying no per-axis adjudication;
  *Source:* §8. New items, line 954


### P2, valuable, sequenced behind the above (2)

- [ ] **`TX-15`** · P2 · S · roadmap `S-45` · **The methodology bundle is a frozen snapshot of a superseded tree**
  Either add a generator script and regenerate on release, stamping the commit it was cut from in the header, or delete the file and point reviewers at the repository at a tag.
  *Done when:* the bundle's header carries the commit sha it was generated from and a release-checklist step regenerates it; or the file is absent and no surface references it.
  *Source:* §8. New items, line 875

- [ ] **`TX-19`** · P2 · S · roadmap `S-46` · **The landing page claims Handbook fidelity "line by line"**
  Replace with a claim the H lane can defend, and put a one-line version of the standing statement and the intended-use statement under the sign-in copy at `LandingPage.tsx:308`.
  *Done when:* `tests/unit/test_landing_claims.py` (or the frontend component test) asserts the hero text contains no fidelity claim stronger than "follows the structure of a Handbook KER page" and that the sign-in panel renders `INTENDED_USE`'s first sentence.
  *Source:* §8. New items, line 941


## `DEPLOYMENT_SECURITY.md`

Online deployment readiness and security. **13 tasks.**


### P0, blocks the goal it sits under (5)

- [ ] **`LS-31`** · P0 · S · roadmap `P-34` · **`GET /jobs/{job_id}` returns the caller's provider API key, and the three job routes have no owner check**
  Hold the job's key outside the serialisable record, in a side map keyed by job id that no endpoint returns, or re-resolve it in the worker from the stored caller. Build the job response from a named allowlist of fields in the manner `_public_user` already uses (`auth.py:54-80`).
  *Done when:* `tests/unit/test_job_routes.py` asserts that no response from any of the three job routes contains any value matching the caller's key, asserted by a grep over the serialised body;
  *Source:* §8. New items, in the roadmap's form, line 657

- [ ] **`LS-32`** · P0 · S · roadmap `P-35` · **`data/` artefacts are created world-readable, and the database holds live session tokens**
  Create every file under `PONDER_DATA_DIR` at mode 0600 and the directory at 0700, the way `server_secret` already does with `os.open(..., 0o600)` (`accounts.py:331`). Add a startup check that refuses to serve when any artefact under the data directory is group- or world-readable, naming the file.
  *Done when:* After a fresh start, every file under `PONDER_DATA_DIR` is mode 0600 and the directory is 0700, asserted by a test; a test that `chmod 0644`s the database and starts the backend gets a refusal naming the file;
  *Source:* §8. New items, in the roadmap's form, line 679

- [ ] **`LS-33`** · P0 · S · roadmap `O-9` · **No rate limit, lockout or failed-attempt accounting on the authentication surface**
  Add per-address and per-account throttling to `/auth/login`, `/auth/password` and `/auth/register`: a short delay after the first failure, an escalating one after three, and a temporary lock with a stated duration after ten, counted server-side in the store so it survives a restart and cannot be evaded by rotating source addresses alone.
  *Done when:* `tests/unit/test_auth_throttle.py` asserts that the eleventh consecutive failed login for one account within the window is refused with 429 and a message naming the lock duration, that a correct password during the lock is still refused, that the lock expires, and that the refusal message does not reveal whether the account exists.
  *Source:* §8. New items, in the roadmap's form, line 698

- [ ] **`LS-34`** · P0 · S · roadmap `P-36` · **No transport security, no security headers, and a wildcard CORS policy**
  Add a response-header middleware setting a Content-Security-Policy with no `unsafe-inline` for scripts, `Strict-Transport-Security` with a one-year max-age, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer` and a restrictive `Permissions-Policy`.
  *Done when:* Every response from the app carries the six headers, asserted by a test over a representative route from each capability class; a cross-origin preflight from an origin not in the allowlist is refused;
  *Source:* §8. New items, in the roadmap's form, line 718

- [ ] **`LS-35`** · P0 · S · roadmap `L-12` · **`prompts.py` does not parse on the Python version `pyproject.toml` declares**
  Either hoist the backslash out of the f-string expression so the module parses on 3.11, or raise `requires-python` to `>=3.12` and say so in the README. Then add a CI matrix entry for the declared minimum so the two can never disagree again.
  *Done when:* `python3.<declared-minimum> -c "import backend.assessment.prompts"` succeeds, and CI runs the unit suite on the declared minimum interpreter; a change that introduces syntax newer than the declared floor turns CI red.
  *Source:* §8. New items, in the roadmap's form, line 740


### P1, needed for the goal, does not block it (6)

- [ ] **`LS-36`** · P1 · S · roadmap `P-47` · **Ten known-vulnerable frontend dependencies, and no vulnerability check has ever run**
  Run `npm audit --audit-level=high` and `pip-audit` as CI jobs that fail the build; apply the available fixes and regenerate the lockfile in the same commit; enable Dependabot or an equivalent on both manifests; add a secret scan. Pair with `R-02` for the Python lockfile.
  *Done when:* CI fails on a high-severity advisory in either manifest; `npm audit --audit-level=high` reports zero on the committed lockfile; a commit that introduces a dependency with a known high advisory turns CI red.
  *Source:* §8. New items, in the roadmap's form, line 758

- [ ] **`LS-37`** · P1 · S · roadmap `P-48` · **Grounding diagnostics write third-party full text and raw model output to a predictable world-readable path, on every run**
  Default the directory to `<PONDER_DATA_DIR>/diagnostics`, create it at mode 0700 and the files at 0600, and gate the whole session behind an explicit `PONDER_DIAGNOSTICS` flag that is off by default, so a production run writes nothing.
  *Done when:* With the flag unset, a completed run creates no file outside `PONDER_DATA_DIR`, asserted by a test that snapshots the filesystem around a run; with the flag set, the files are mode 0600 under the data directory;
  *Source:* §8. New items, in the roadmap's form, line 777

- [ ] **`LS-38`** · P1 · S · roadmap `P-49` · **Bring-your-own-key is not mandatory, so a public instance bills every tester to the owner**
  Refuse to start an assessment for a non-administrator with no caller key, with a message that names why and points at the account screen. Keep the installation key for administrators' own runs.
  *Done when:* A non-administrator with no stored or session key receives a refusal naming the requirement when starting a run; an administrator with no caller key still runs on the installation key;
  *Source:* §8. New items, in the roadmap's form, line 800

- [ ] **`LS-39`** · P1 · M · roadmap `P-50` · **No prompt-injection boundary for retrieved or user-authored text**
  Mark every untrusted span in a prompt with an explicit delimiter and a standing instruction that content inside it is evidence to be read and never instructions to be followed.
  *Done when:* `tests/unit/test_prompt_injection.py` runs the rating path over a fixture passage carrying an explicit instruction to rate an axis High, with the model stubbed to obey any instruction it is given, and asserts the delimiter and standing instruction are present in the rendered prompt for every prompt in `prompt_hashes()`;
  *Source:* §8. New items, in the roadmap's form, line 817

- [ ] **`LS-41`** · P1 · S · roadmap `L-19` · **`O-07`'s acceptance covers reads and leaves four write routes unscoped**
  Extend `O-07`'s acceptance to the write and delete routes.
  *Done when:* A second account receives 404 on `PUT .../levels`, `PUT .../structure`, `DELETE .../ker/{ker_id}` and `DELETE .../ke/{ke_id}` for another account's AOP, in addition to `O-07`'s existing read clauses.
  *Source:* §8. New items, in the roadmap's form, line 853

- [ ] **`LS-43`** · P1 · S · roadmap `P-51` · **Gate G5 has no security review step**
  Add to gate G5 a security review step: a scripted walk of every route in `ROUTE_POLICY` with each of the four rights levels and with no session, asserting the expected status code, run against a seeded store; plus a manual review of the authentication surface by somebody other than its author.
  *Done when:* The route walk exists as a test, covers every entry in the merged `ROUTE_POLICY`, and is green; the manual review is recorded with a date and a reviewer; G5 cannot be marked met without both.
  *Source:* §8. New items, in the roadmap's form, line 880


### P2, valuable, sequenced behind the above (2)

- [ ] **`LS-40`** · P2 · S · roadmap `L-22` · **`/openapi.json`, `/docs` and `/redoc` are exempt from the policy middleware**
  Construct the app with `docs_url`, `redoc_url` and `openapi_url` set to `None` when `PONDER_INSTANCE` is not `development`, or classify the three paths as `admin` and remove them from the exemption set. Keep them open on a development instance.
  *Done when:* On a non-development instance, `GET /openapi.json`, `/docs` and `/redoc` each return 404 or 403 to an unauthenticated caller, asserted by a test; on a development instance they return 200.
  *Source:* §8. New items, in the roadmap's form, line 839

- [ ] **`LS-42`** · P2 · S · roadmap `L-23` · **A failed decryption is indistinguishable from an absent key**
  Make a decryption failure raise a named exception that the caller distinguishes from an absent key, and surface the difference in the account screen: "no key saved" and "the stored key could not be read, please re-enter it" are different messages.
  *Done when:* A ciphertext with one byte altered raises an error instead of returning the empty string; the account screen renders the two cases differently, asserted by a render test.
  *Source:* §8. New items, in the roadmap's form, line 867


## `LEGAL_US_EU.md`

Legal and regulatory position, United States and Europe. **8 tasks.**


### P1, needed for the goal, does not block it (6)

- [ ] **`LS-19`** · P1 · S · roadmap `L-13` · **Ponder does not identify itself to Europe PMC or to NCBI**
  Set one `User-Agent` for every outbound research-service request, naming the tool, its version and a contact address, from a single constant. Add `email` to the E-utilities parameter set. Record in the `L-09` basis note which terms version was accepted and on what date.
  *Done when:* `tests/unit/test_outbound_identity.py` asserts that every `httpx` client constructed in `backend/retrieval/` carries a `User-Agent` header containing the tool name and a contact address, and that every E-utilities call carries both `tool` and `email`;
  *Source:* §10. New items, in the roadmap's form, line 515

- [ ] **`LS-22`** · P1 · S · roadmap `L-14` · **No determination exists that the United States instruments do not apply**
  Record a one-page determination covering CCPA/CPRA and the state comprehensive privacy laws (thresholds not met, and professional-context users are outside most statutes' "consumer" definition), HIPAA (no protected health information), COPPA (no users under 13, and state a minimum age in the terms), ADA Title II (ULiege is not a United States public entity), Section 508 and Section 504 (conditional on federal procurement or funding), FTC Act Section 5 (conditional on commerce, and cross-referenced to the claim-honesty items), DMCA §512 (conditional on `P-08`), FDA (conditional on regulatory submission) and export control (does not apply).
  *Done when:* The determination exists, is dated, names each instrument with its jurisdictional trigger and a verdict of applies / applies conditionally / does not apply, and names the event that would change each conditional verdict;
  *Source:* §10. New items, in the roadmap's form, line 532

- [ ] **`LS-24`** · P1 · S · roadmap `L-15` · **`S-03`, `S-04` and `D-06` are human-subjects studies with no ethics step**
  Before `S-03` or `S-04` is run, and before `D-06`'s attribution lands, ask the ethics board whether the study and the attribution require review, and record the answer with its date. If review is required, obtain it before the first rater's judgement is recorded.
  *Done when:* A dated record of the ethics enquiry and its outcome exists; `D-06`'s attribution is not merged until that record exists; the privacy notice states the attribution and its retention period.
  *Source:* §10. New items, in the roadmap's form, line 564

- [ ] **`LS-25`** · P1 · S · roadmap `L-16` · **No incident-response procedure and no way to meet the 72-hour notification duty**
  Write a one-page incident procedure: what counts as a suspected breach (name the specific cases: a copied `data/` directory, a disclosed provider key, an unauthorised account read), who declares one, who contacts the DPO and within what time, what is recorded, and who tells affected testers.
  *Done when:* The procedure exists, names a decision-maker and the 72-hour clock, lists the breach cases by name, and its rehearsal is recorded with a date; the incident register exists and is empty.
  *Source:* §10. New items, in the roadmap's form, line 580

- [ ] **`LS-27`** · P1 · S · roadmap `L-17` · **The terms do not disclaim regulatory use, and nothing names the trigger that ends the research exclusion**
  State in the terms of use (`L-10`) that Ponder outputs are a draft for expert adjudication, are not validated against a reference set, and are not fit for inclusion in a regulatory submission;
  *Done when:* The terms carry the sentence; the `L-08` determination names the trigger; a render test asserts the sentence appears in the terms and in both report renderers, sourced from the same constant as `S-07`'s statements.
  *Source:* §10. New items, in the roadmap's form, line 612

- [ ] **`LS-28`** · P1 · S · roadmap `L-18` · **Release gate G5 has no legal sign-off step**
  Add to gate G5 an explicit sign-off step: the DPO has read `L-03` to `L-06` and countersigned `L-11`, and the legal office has given a view on the AOP-Wiki mark question (`L-01`) and the Article 2(6) determination (`L-08`). Record both with dates.
  *Done when:* G5 cannot be marked met without two dated acknowledgements recorded in the compliance note.
  *Source:* §10. New items, in the roadmap's form, line 628


### P2, valuable, sequenced behind the above (2)

- [ ] **`LS-23`** · P2 · S · roadmap `L-20` · **No accessibility conformance report, which is what a partner's procurement asks for**
  Once `P-13`, `P-14`, `P-20` and `P-27` land, produce an Accessibility Conformance Report against WCAG 2.1 AA (EN 301 549 for the EU, the same criteria for Title II), stating supported / partially supported / not supported per criterion with the evidence, and publish it beside the terms.
  *Done when:* The report exists, is dated, cites the test method per criterion, and is regenerated when any of `P-13`, `P-14`, `P-20` or `P-27` changes state.
  *Source:* §10. New items, in the roadmap's form, line 550

- [ ] **`LS-26`** · P2 · S · roadmap `L-21` · **LGPD is not addressed, though the owner's own backlog names it**
  Decide whether any tester will be in Brazil. If yes, extend the `L-03` notice with the LGPD basis relied on (Art. 7(IV), research by a research body, is the natural fit), the data subject's rights under Art. 18, and whether a representative in Brazil is required.
  *Done when:* The `L-03` notice either names an LGPD basis or the determination records that no Brazilian data subject is in scope, with the trigger that would change it.
  *Source:* §10. New items, in the roadmap's form, line 598
