# Ponder — version log

A short, human-readable record of what each released version of Ponder is, when it was
fixed, and how to find it in git. The narrative detail of each change lives in
`CHANGELOG.md`; this file answers the narrower questions: *which versions exist*,
*what identifies them*, and *what each one is for*.

Versioning is semantic (`MAJOR.MINOR.PATCH`). A version is fixed by an annotated git
tag `vMAJOR.MINOR.PATCH`; the tag, not a date or a branch name, is the identifier.
**No version of Ponder has been released or tagged.** Every row below records a point
in the development history.

| Version | Date | Git tag | State | One-line summary |
|---|---|---|---|---|
| **0.3.0** | in development | *untagged* | current | Pre-release line: multi-user platform, Anthropic pipeline with named agent profiles, non-mutating review passes, citation and span integrity, run provenance, test suite and CI, and the interface converted to the landing palette. Declared as `0.3.0.dev0` (Python) and `0.3.0-dev.0` (npm). |
| 0.2.0 | 2026-06-13 | *untagged* | superseded | Ponder/PonderDB naming, section-complete full-paper extraction, indexed abstracts, provider choice, raised retrieval caps, PRISMA and grounding funnel in-app. |
| *prototype* | 2026-06-11 | `prototype` | historical | Marker on the early working system (commit `6f3a704`); no version string of its own. |
| *initial* | 2026-06-09 | *untagged* | historical | First commit (`cd0efb1`), the original 11-phase assessment system. |

No row carries a release tag. `prototype` is a marker on a commit, not a version tag.
Tagging begins at the first release, which has not happened.

An earlier revision of this file recorded a `1.0.0` released on 2026-11-25 and tagged
`v1.0.0`. **That tag was never created and that release never happened.** The work it
described is real and is listed below under 0.3.0; the version number and the release
date were not. The number is 0.3.0 because the first release is still ahead.

Six files declare the version, and all six now carry the development line (D-4). The
three Python declarations — `pyproject.toml`, `backend/version.py` and
`backend/app_info.py` — read `0.3.0.dev0`; they are coupled to each other by
`tests/unit/test_run_provenance.py::test_code_version_matches_pyproject`, which asserts
that the code and `pyproject.toml` agree. The three front-end declarations —
`frontend/src/appInfo.ts`, `frontend/package.json` and `frontend/package-lock.json` —
read `0.3.0-dev.0`, npm's spelling of the same version. The About panel and the API
therefore report the same line, and neither shows a number two steps behind it.

The `CHANGELOG.md` sections headed *v2* and *v3* are development iterations of the
pre-0.2.0 period, not released versions. They are kept for the record and do not
correspond to tags.

---

## 0.3.0, in development, untagged

The work carried out between 2026-07-03 (`ba415d1`, the last commit of the 0.2.x line)
and 2026-11-25. The installation model changed: Ponder went from a single-operator
local tool to a multi-user application with accounts, per-user credentials and
route-level authorisation, and the assessment pipeline gained review and provenance
stages that alter what a run produces.

### Platform and multi-user
- **Accounts, sessions and projects** (`backend/store/accounts.py`), kept apart from the
  evaluation store because identity and assessment data have different lifetimes.
- **Authentication and authorisation** (`backend/api/auth.py`): the `/auth` routes a
  browser talks to, plus the dependencies the protected routes require.
- **One route-policy table** (`backend/api/policy.py`) enforced by a single middleware,
  in place of a per-route dependency on each of the 46 route functions.
- **Installation administration** (`backend/api/admin.py`): users, projects, membership
  and placement.
- **Per-user LLM credentials and model choice**: the caller's key and preferred model are
  carried through the request (`backend/api/caller_key.py`) and outrank the installation
  setting, with the per-stage guard that downgrades extraction off a reasoning-tier model.

### LLM layer
- **Anthropic Messages API client** (`backend/llm_provider.py`) behind the call surface the
  pipeline already used, so no assessment code is provider-specific.
- **Named agent profiles** (`backend/llm_profiles.py`): each pipeline stage is resolved once
  per run as a role, not only as a model name.
- **Cross-process, token-aware concurrency gate** (`backend/llm_concurrency.py`) on every
  generation call.
- **Prompt registry** (`backend/assessment/prompt_registry.py`): every model-facing
  instruction, with the assessment phase it belongs to, in one place.
- **JSON salvage** (`backend/assessment/json_salvage.py`) for replies that are nearly but not
  quite JSON, which had been costing whole sections of an assessment.

### Assessment integrity
- **Two non-mutating review passes** (`backend/assessment/reviewers.py`); the inability of a
  reviewer to change anything is load-bearing, not a safety flourish.
- **Plausibility rating as a k=3 ordinal median** with its agreement published
  (`backend/assessment/rating_vote.py`).
- **Statement selection separated from admission** (`backend/assessment/statement_selection.py`):
  which admitted statements a rating call reads is a distinct question from which statements
  are admitted.
- **Citation guard** (`backend/assessment/citation_guard.py`): only a paper that carries a
  grounding statement may be cited.
- **One citation identity** (`backend/assessment/citations.py`) wherever a citation is written
  or read.
- **Evidence anchors** (`backend/assessment/evidence_anchors.py`): spans of assessment prose
  bound to the evidence behind them.
- **Canonical spans** (`backend/assessment/span_canonical.py`): verified spans normalised to
  sentence boundaries so two runs over the same corpus store the same quote.
- **Quantitative object test** (`backend/assessment/quantitative_object.py`), from the finding
  that quantitative understanding read Low in 20 of 20 runs.
- **Authored-domain scoping** for empirical concordance (`backend/assessment/domain_scope.py`).

### Provenance and honest reporting
- **Run provenance captured rather than reconstructed** (`backend/assessment/run_provenance.py`),
  with `backend/version.py` supplying a real `code_version` in place of the silent `None` the
  fingerprint used to record.
- **Failure ledger** (`backend/assessment/failure_ledger.py`): what a run could not do, in
  vocabulary a reader can act on.
- **PubMed coverage audit** (`backend/retrieval/pubmed_coverage.py`), counts only.

### Retrieval and corpus
- **Whole-paper reading helpers** (`backend/assessment/full_text.py`) shared by the stages that
  read papers in full rather than retrieved snippets.
- **Concurrent full-text fetch** (`backend/retrieval/fulltext.py`).
- **Deterministic NCBI Taxonomy resolution** (`backend/retrieval/taxonomy.py`) for taxonomic
  applicability rows, since the model routinely omitted the `ncbi_id` it was asked for.

### Outputs
- **AOP-Wiki KER page export** (`backend/synthesis/aopwiki_page.py`) with its own assets.
- **Statement bank** as a reusable, validation-tagged evidence source (landed in `66aa5b7`).

### Interface
- Landing page, side navigation, the KER explorer, AOP chain view, coverage donuts, run
  configuration, evidence panel, bound narrative, weight-of-evidence explainer, study-record
  table, custom KER builder, prompt manager, platform panel, account menu, admin edit modal
  and the run console.
- **The whole interface converted to the landing palette.** The app had been carrying a cool
  slate-and-indigo scheme while the landing page, the About card and the explorer used the warm
  AOP palette. 967 colour tokens across 29 files were substituted: the slate ramp onto the warm
  ink ramp matched on lightness, every blue and indigo action onto graphite `#3f464c`, and the
  status families onto the rating hues. 144 distinct colours became 68, and no slate or indigo
  literal remains.
- **What the rating hues may colour.** `#8cba6e` / `#f0cf6a` / `#eebcaa` and their text weights
  carry assessment meaning only: rating chips, confidence grades, accepted/pending/rejected,
  coverage, concordance, evidence character. Generic system feedback (pipeline step ticks,
  settings-saved messages, configuration warnings, snapshot freshness, the not-implemented
  marker) is graphite on `#f6f7f4`, so the trio keeps the meaning the landing page gives it.
- **Contrast corrections made in passing.** `#4f8a3d` and `#9a7b14` are only 4.17:1 and 4.03:1 on
  white, so they fail AA as text; badge and chip text uses `#3f7030` and `#8a5c00` instead, both
  above 5.3:1 on their tints. The footer version string moves from a failing 3.75:1 to `#9aa0a6`
  at 5.98:1 on the new ink, and the muted helper colour moves from `#767d83` to `#6b7178`.
- **User-agent defaults bound to the palette.** `accent-color`, the focus-ring colour and the
  selection colours are set in `frontend/index.html`, because the browser otherwise paints every
  checkbox, radio, slider and focus ring in its own blue regardless of the stylesheet.
- Brand ink is `#1f2328` everywhere, the footer included, settling a conflict with the `#0f172a`
  recorded earlier.

### Engineering
- **Test suite**: 45 unit test modules with shared fixtures and recorded corpora, covering the
  pipeline order, grounding funnel, citation guard, span canonicalisation, provenance, route
  policy, accounts end-to-end, and the agreement between `pyproject.toml` and
  `backend/version.py`.
- **Continuous integration** (`.github/workflows/ci.yml`).
- **Line-ending normalisation** (`.gitattributes`): text stored as LF, binary assets never
  normalised. The 2026-11-25 commit is where that normalisation takes effect.
- Local run archives (`test_runs/`) and editor state are excluded from version control.

### Known exclusions at 0.3.0
- No licence file. Ponder is all rights reserved; no licence identifier is set anywhere.
- API keys are stored unencrypted at rest (roadmap item P-10, deliberately deferred).
- Nothing is tagged or released; there is no `v0.3.0` to check out.

---

## Recording the next version

1. Decide the increment: MAJOR for a change in the installation or assessment contract,
   MINOR for added capability that leaves it intact, PATCH for fixes alone.
2. Bump the version string in all six places that carry it, which must agree:
   `pyproject.toml`, `backend/version.py`, `backend/app_info.py`, `frontend/src/appInfo.ts`,
   `frontend/package.json`, `frontend/package-lock.json`. A unit test asserts the first two
   agree, so a mismatch fails CI.
3. Write the detail into `CHANGELOG.md` under a heading named for the version.
4. Add a row to the table at the top of this file and, for a MAJOR or MINOR version, a
   section below it summarising what the version is.
5. Commit, then tag: `git tag -a vX.Y.Z -m "Ponder vX.Y.Z"`.
6. Confirm the tag resolves: `git show --stat vX.Y.Z | head`.
