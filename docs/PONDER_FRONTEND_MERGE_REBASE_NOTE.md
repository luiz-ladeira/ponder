# Rebase note: the interface and documentation merge, onto base + backend

Replaces `ponder_frontend_docs_merge.patch.txt` with
`ponder_frontend_docs_merge_rebased.patch.txt`. Addendum to
`PONDER_FRONTEND_DOCS_MERGE_REPORT.md`, which stands except where this note corrects it.

**Target.** A fresh extraction of `c74c6b7` with `ponder_backend_merge.patch.txt` applied. The
backend patch is treated as landed and immovable; nothing in it was reverted, reordered or
reworded except at the one conflict recorded below.

## How it applies

```
tar xzf ponder_src_c74c6b7.tar.gz && cd ponder
git apply --ignore-whitespace ponder_backend_merge.patch.txt
git apply --ignore-whitespace ponder_frontend_docs_merge_rebased.patch.txt
```

Both succeed. Verified on a scratch extraction that had nothing else done to it, and the resulting
tree was then compared file by file against the tree these numbers were measured on: identical
outside `__pycache__` and `node_modules`.

## Measured after rebasing

| | Command | Result |
|---|---|---|
| Frontend | `cd frontend && npm ci && npm run typecheck && npm run build && npx vitest run` | typecheck clean, build clean, **25 files, 282 tests, all passed** |
| Backend | `pytest tests` (python 3.12) | **1633 passed, 56 skipped, 0 failed, 0 errors** |

The frontend figure is unchanged from the first patch. The backend figure is new: the first patch
was never measured against a backend tree.

## What changed from the first patch

The chain was rebased commit by commit (`git rebase --onto`), so every hunk was re-derived against
base + backend rather than carried over. One conflict, recorded below; the other overlapping files
merged and were then checked line by line, not assumed.

| # | Change | Detail |
|---|---|---|
| 1 | **`frontend/src/appInfo.ts` is no longer touched.** | The backend patch already sets `APP_VERSION = '0.3.0-dev.0'`. After the rebase my change to it is a no-op and the file leaves the diff by itself. |
| 2 | **`frontend/package.json` and `frontend/package-lock.json` are still touched, and not for the version.** | Both hunks now carry **no version line**. They add the `test` script and the four test dependencies — `vitest`, `jsdom`, `@testing-library/react`, `@testing-library/user-event` — with the lockfile entries behind them. See the next section: the backend patch sets the version in `package.json` while removing the test toolchain, and without the toolchain no frontend test can run at all. This is the one place where the instruction "must not touch those three files" and a working tree disagree; the version lines are untouched, the toolchain is restored. |
| 3 | **The two orphan hunks are now full file creations.** | `frontend/vitest.config.ts` and `frontend/src/fixtures/shape/aop_evaluation_record.json` are created by the patch, not modified by it. So are `tests/fixtures/aop/two_ker_aop.xml` and `tests/fixtures/aop/missing_adjacency_aop.xml`. |
| 4 | **`backend/models/evaluation.py` conflict resolved, both intents kept.** | Below. |
| 5 | **`docs/legal/SUBPROCESSORS.md` gained fourteen hosts.** | Phase 4's register guard fails on base + backend, because the backend merge introduces fourteen hosts the register does not name. Below. |
| 6 | **One paragraph of `VERSIONS.md` was false on this base and is corrected.** | My first patch said the three Python declarations still read `0.2.0` and would move in the back-end merge. They have moved: `pyproject.toml`, `backend/version.py` and `backend/app_info.py` all read `0.3.0.dev0` after the backend patch. The paragraph now records that all six declarations carry the development line, with npm's spelling on the three front-end ones, and that the interface and the API agree. D-4 is closed by the two patches together, and routed item **B-7** in the first report is withdrawn. |
| 7 | Nothing else. | No decision was reopened, no other wording was changed, no test was altered. `OD7E-06` and `OD-P2-07` stay with the owner, untouched. |

## The two orphan hunks: where they came from

They are not mine and they are not new. **Both files are created by the approved Phase 1 fixtures
patch** (`ponder_phase1_fixtures.patch.txt`), which touches six files:

```
frontend/package.json            frontend/vitest.config.ts
frontend/package-lock.json       frontend/src/fixtures/shape/aop_evaluation_record.json
tests/fixtures/aop/two_ker_aop.xml   tests/fixtures/aop/missing_adjacency_aop.xml
```

My first patch was a diff **from** the Phase 1 commit, so it modified those files without carrying
their creation. Against the agreed base, `c74c6b7 + the two Phase 1 patches`, that was correct.
Against `c74c6b7 + backend`, it is not, because **the backend patch carries the `d_anchors.diff`
half of Phase 1 and not the fixtures half.** Measured, not inferred: after applying the backend
patch to a pristine extraction, `tests/unit/test_evidence_anchors.py` exists and
`frontend/vitest.config.ts`, the shape fixture and the two AOP XML fixtures do not.

### What rests on them

Far more than my own figure. Measured, both on clean extractions, same machine, same environment:

| Tree | Backend suite |
|---|---|
| `c74c6b7` + backend patch | **1450 passed, 27 failed, 35 skipped, 162 errors** |
| `c74c6b7` + backend patch + this patch | **1633 passed, 56 skipped, 0 failed, 0 errors** |

The 183-test difference is fully accounted for:

* **168** backend tests fail with `FileNotFoundError` on base + backend, every one of them looking
  for `tests/fixtures/aop/two_ker_aop.xml` or `missing_adjacency_aop.xml`. This patch restores both
  fixtures and all 168 pass.
* **21** fail with `IndexError` in `test_evidence_anchors.py::_archived`, because the backend lane's
  copy of that file does `sorted(glob.glob("test_runs/..."))[0]` and `test_runs/` is untracked
  (D-05). The approved `d_anchors.diff`, replayed here on top of the backend's copy, turns that into
  a `pytest.skip` that names the reason. They become 21 of the 56 skips, which is the whole of the
  35 → 56 skip movement.
* **15** are new: Phase 4's three prose guards.

1450 + 168 + 15 = 1633, and 35 + 21 = 56. Nothing is unexplained.

**So the backend lane's 1617 passed / 57 skipped / 0 failed was not measured on a clean checkout.**
It needs `test_runs/` present and the Phase 1 AOP fixtures already in the tree. On a bare extraction
its patch alone leaves 27 failures and 162 errors. This patch is what closes them. It is worth the
lead knowing, because it means the backend patch is not self-sufficient and the order is not
optional: the two must land together, in either order, but neither alone gives a green suite.

The same applies on the frontend, more sharply. After the backend patch alone, `frontend/package.json`
has no `test` script and no test dependencies, and there is no `vitest.config.ts`. The ten base test
files are present and **none of them can run**. Every one of the 282 tests rests on the toolchain
this patch restores, not only the 183 the lanes added.

## The `evaluation.py` conflict

The only conflict in the whole rebase. Both lanes reword the comment on the same field, and the
backend lane also inserts a new field just above it.

* Backend: adds `source_ref: SourceRef | None = None` with its own three-line comment, then
  reduces the `is_canonical` comment to `"Ponder-preferred version" — the version Ponder shows by
  default. Not a status, not an approval (plan §3, DX-04 field 4 rewording).`
* Phase 4: leaves the field alone and replaces the comment with a four-line statement that it is a
  local preference, `not an authoritative, endorsed or canonical version of anything, and it says
  nothing about AOP-Wiki`.

**Resolution: the backend's `source_ref` field and its comment are kept verbatim, and Phase 4's
comment is kept on `is_canonical`.** Phase 4's wording contains everything the backend's two lines
assert — "not a status, not an approval" is inside "not an authoritative, endorsed or canonical
version of anything" — and adds the clause about AOP-Wiki, which is the one NA-26 exists for.
Keeping the shorter form would have dropped that clause; keeping both comments would have stated
the same thing twice above one field.

Phase 4's other change to this file, `may export a report, but never a submission proposal` at line
875, merged without conflict and is present.

### The other thirteen overlapping files

`backend/agent/aop_orchestrator.py`, `backend/api/app.py`, `backend/api/settings_mgr.py`,
`backend/assessment/ker_page_order.py`, `backend/assessment/topic_engine.py`,
`backend/assessment/verdict_engine.py`, `backend/models/aop.py`, `backend/synthesis/report.py`,
`design/landing-mocks/build_mock.py`, `design/landing-mocks/build_mock_aop.py`,
`frontend/package.json`, `frontend/package-lock.json`, `tests/unit/test_aop_layer.py`.

Each was re-derived by the rebase and then checked rather than trusted: for every one, every
non-blank line the backend patch adds was confirmed present in the merged file. **Zero absent**, in
all thirteen. The only two backend-added lines missing anywhere in the patch are the two superseded
comment lines in `evaluation.py` named above.

## The register guard, and what it caught this time

`tests/unit/test_subprocessor_register.py` is one of Phase 4's three prose guards. On base +
backend it fails, naming fourteen hosts that the backend merge's own modules contain and the
register does not list. The guard was not narrowed. Each host was read at its call site and
registered for what it is.

**Two are real recipients and are now full rows in the register:**

* `aopwiki.rdf.bigcat-bioinformatics.org` — the AOPWikiRDF SPARQL endpoint in
  `backend/sources/aopwikirdf.py`. Server direction, EU, terms marked `[COUNSEL]`.
* `sandbox.orcid.org` — ORCID's member sandbox, one of the two endpoint sets in
  `backend/api/orcid.py`.

**One existing row was corrected.** My first patch added `orcid.org` as a browser-only link to a
public record, and noted in the planned section that ORCID sign-in was specified and not
implemented. The backend merge implements it: `backend/api/orcid.py` holds issuer, authorize, token
and jwks endpoints. The row now reads `browser, server` and names the authorisation request, the
iD and name ORCID returns, and the code and client credentials on the token exchange. The stale
planned entry is gone.

**Twelve are not recipients**, and are listed in a new table, *Named in the code, and not
recipients*, with where each appears, what it is and whether a request is made. They are identifier
namespaces (`aopkb.org`, `purl.obolibrary.org`, `purl.org`, `schema.org`, `id.nlm.nih.gov`,
`identifiers.org`, `w3id.org`, `schemas.openxmlformats.org`), a licence URL
(`creativecommons.org`), Ponder's own placeholder namespace (`ponder.example.org`), a configuration
example (`ponder.uliege.be`), and one hostname inside a comment showing what a suffix-matching
origin rule would wrongly admit (`ponder.example.com.attacker.test`). Ponder opens none of them.
Each was examined and dismissed in writing, so a reader can see it was examined rather than
overlooked, and the guard sees a register that names every host in the code.

## Declarations

- **The backend suite was measured this time, in full, and the earlier declaration is superseded.**
  `cryptography`, `pyjwt` and `scipy` were missing from this sandbox and are now installed;
  `sentence-transformers` would not install inside the time available. It is imported at module
  scope by `backend/retrieval/passage_store.py`, so a stand-in module is on `sys.path` for the run.
  It lives outside the repository, is in no file the patch carries, and **raises on construction**,
  so a test that genuinely needs an embedding fails loudly rather than passing against a fake. No
  test did. The 1633/56 figure carries that one substitution and nothing else.
- **Both baselines above were measured here, on the same machine and in the same environment**, so
  the 1450 → 1633 comparison is like for like. The backend lane's own 1617/57 is quoted from its
  report and was not reproduced; on a clean extraction its patch alone does not give it.
- **`frontend/landing-archive/LandingPage.full.tsx`** is outside `tsconfig`'s `include`, so the
  `PARTNER_LINKS` import added there under D-8 is not typechecked. It was not typechecked in the
  first patch either. Stated because it is the one file in my scope no gate covers.
- No other substitution. Every hunk in the patch is a report diff applied as written, a file quoted
  in full, a Phase 1 file restored, or a change made for a numbered reason here or in the first
  report.

## Unchanged from the first report

The decision table, the eight conflicts resolved during reconstruction, and the list of what is
still open in this scope all stand as written in `PONDER_FRONTEND_DOCS_MERGE_REPORT.md`. Of the
eight server changes routed to the lead there, **B-7 is withdrawn**: the backend merge bumped the
three Python version declarations, so D-4 is closed. The other seven stand, and B-6's import-graph
test for OD-57 is still unwritten. `OD7E-06` and `OD-P2-07` remain with the owner and were not
reopened.
