# Ponder backend merge: seven lane reports back into one tree

**Lane:** code-architect, backend merge. Second readers named for this run: `python-reviewer`,
`security-reviewer` (`ponder/.claude/agents/team/core/`).
**Date:** 2026-12-11.
**Base:** `c74c6b7` plus `ponder_phase1_fixtures.patch.txt` and `d_anchors.diff`.
**Deliverable:** `ponder_backend_merge.patch.txt`, one `git apply`, 253 files, +39,746 / −630.

---

## 1. The four-line verdict

**Passed.** The reconciled tree imports on Python 3.12.16, migrates idempotently on an empty and on
a populated database (versions 1–26, contiguous, 27 reserved), and the full suite is **1617 passed,
57 skipped, 0 failed** with no test deleted and none weakened. All three hard conflicts are
resolved as the owner directed, and 22 of his 24 decisions are applied.

**Failed.** Nothing. No test fails and no module fails to import.

**Unexercised.** Anything needing a provider key, the 52 MB AOP-Wiki snapshot, the untracked
`test_runs/` records, or the two derived seed tables (`docs/data/methods2aop/fields.tsv`,
`docs/data/aop_ke_ec.tsv`) — 57 skips, each with a reason naming its missing input. No live model
call was made and none was attempted; every provider path was exercised against a stub.

**The owner must decide.** `OD-P2-07` and `OD7E-06` reached me with **every option deleted**, so
they are unanswered; I did not guess and §6 says what each currently does. Separately, `OD-P2-05`'s
forward clause ("one function becomes `True` when NF-12 lands") is deliberately **not** flipped —
§5.2 gives the reason.

---

## 2. What I ran and what I read

**Ran.** Every figure in this report comes from a command in this merge environment:

| Measurement | Command | Result |
|---|---|---|
| Baseline, before any lane | `python -m pytest -q` | 898 passed, 22 skipped |
| After the reconciled merge | `python -m pytest -q` | **1617 passed, 57 skipped**, 732.0 s |
| Migration idempotency | direct `CausalityStore` open / reopen / populate / reopen | 1–26 applied, identical on all three opens, rows preserved |
| Patch applicability | fresh `tar xzf` + two Phase 1 patches + `git apply --check` | applies cleanly |
| Patch fidelity | `diff -r` of the patched extraction against the measured tree | identical |
| OD-57 guard bites | mutation: appraisal inserted into a rating builder | guard fails; restored, file byte-identical |

Python 3.12.16, duckdb 2.0.0, in a conda environment carrying the declared dependency set plus
`cryptography>=42.0` (OD-05) and `pyyaml>=6.0`.

**Read, not run.** The seven lane reports, the owner's answered decision document, and the
91-entry register. Each lane's own suite figure is its claim about its own working copy; I did not
reproduce any of them and they are not comparable with the figure above.

**Baseline discrepancy, declared.** The lanes report a 899 passed / 21 skipped base. Here it is
898 / 22. The difference is one test, `tests/unit/test_run_provenance.py:122`, which skips when the
git working tree is clean and passed in the lanes' dirty trees. It is environmental, not a defect,
and it accounts for the whole gap.

---

## 3. Order of work

Dependency order, not lane number, one commit per source lane so a mistake bisects:

1. **Phase 3** — `backend/sources` provenance, the NF-12 identifier scheme, `backend/vocab`, the repository identity files.
2. **Phase 5** — the knowledge-source package and adapter, store migrations 7–13, ontology, catalogue. Includes the two file moves.
3. **Phase 2** — auth, ORCID, privacy levels, throttle, secrets at rest, `entities_db`.
4. **7B/7C** — authored entities, KE components, the modularity lint, the Handbook tables.
5. **7D/7E** — self-contained AOP-Wiki XML, the export bundle, the KE pipeline, the PDF surface.
6. **7F/7G/7H** — methods catalogue, FAIR exports, ontology annotations, the data dictionary.
7. **Phase 6** — the measurement library, benchmark agreement, export fitness, acceptance criteria.

Then three reconciliation commits: cross-lane defects, the owner's decisions, the lane
recommendations.

---

## 4. The three hard conflicts

### 4.1 `backend/sources/__init__.py`, created twice

**Read both, then decided: merge them.** The two files are **complementary, not contradictory**,
and the disagreement is about what the package is *for*, not about any shared behaviour.

Phase 3's version re-exports a **provenance** surface: `SourceRef`, `SourceKind`, `PonderStatus`,
`EntityKind`, `format_local_id`, `guid_for`, `urn_for`, 16 names. Phase 5's re-exports a
**knowledge-source adapter** surface: `KnowledgeSource`, `SourceIdentity`, `SourceAop`,
`register_source`, `get_source`, 12 names. I computed the intersection of the two `__all__` lists:
**empty**. Neither redefines a name the other uses and neither shadows the other's modules.

So this is not a case of two lanes disagreeing on substance and one being papered over. I wrote one
`__init__.py` that re-exports both halves under a docstring saying the package holds two things and
why, and that the two halves came from two lanes. Each lane's own tests import their own names and
both sets resolve.

Whichever lane merged second would otherwise have silently overwritten the other and the failure
would have surfaced as an `ImportError` in a third lane. The register records `OD7G-01` with
recommendation **A, merge both re-export blocks**, which is independently the same answer.

### 4.2 Two schemes mint an authored entity id

**Owner's resolution: NF-12 canonical, NA-04 forms kept as aliases that still resolve.** Applied.

This was not theoretical. Before the fix, `tests/unit/test_fork_wiki_entity_route.py` failed with
`'uke:cf5935d1-…' is not a Ponder local id`: 7B/7C's `authored_db.mint_id` minted an NA-04 `uke:`
id and Phase 3's `backend.sources.forking` refused it.

What I did:

* `backend/store/entity_ids.mint_canonical_id(conn, kind)` is now the **single** minting path. It allocates the NF-12 local id (`PK0001` / `PR0001`) and writes the NA-04 form into `entity_aliases` beside it, so a client that still builds or quotes a `uke:` id resolves to the same entity.
* `authored_db.mint_id` delegates to it. Its old three-step fallback chain, which tried NA-04 first and would have put "whichever lane merged first" into production, is gone.
* `app.py:_resolve_custom_endpoint` mints through it too, replacing `f"custom-ke:{title-slug}"`. That also removes a title from an identifier, which is the exposure behind `OD-P2-05`.
* Every NA-04 reader keeps working: `uke:`, `uker:`, `custom-ke:`, `custom:`, `PKU…`, `PRU…` are all still recognised and still resolve through migration 7's alias table.

One assertion in `test_fork_wiki_entity_route.py` moved, and it moved to a **stronger** claim.
It asserted `structure["id"] == record["id"]`. Under NF-12 the XSD `@id` is a GUID of Ponder's own
derived from the local id, and the local id travels in `source_internal_id` — the separation that
stops two entities carrying one GUID, and the thing `test_fork_on_edit.py` already asserts. The
test now asserts `structure["id"] == guid_for(record["id"])`.

### 4.3 Global migration 6, claimed twice

**Owner's resolution: `entities_db` keeps 6; renumber the other.** Applied, and this is the one
place I departed from a register recommendation, for a reason the register could not have known.

The register's `D7B-02` recommends "(a) `entities_db` keeps 6; **NRL-03 takes 15**". That was
written when only 7B/7C's lane existed beside Phases 2 and 5. After all seven lanes merge, 15 is
`ke_db`'s and 14–26 are all occupied. I therefore honoured the binding half of the instruction —
`entities_db` keeps 6 — and renumbered NRL-03's reservation to **27**, the first free number, so it
sits past every merged migration instead of in a gap two future lanes would race for.

Final numbering, measured on a real database and not read off the source:

| Migrations | Module | Lane |
|---|---|---|
| 1–3 | `store/db.py` | base |
| 4–5 | `store/aop_db.py` | base |
| **6** | `store/entities_db.py` | **Phase 2 — owner's resolution** |
| 7 | `store/entity_ids.py` | Phase 5 |
| 8–9 | `store/ontology_db.py` | Phase 5 |
| 10–11 | `store/catalogue_db.py` | Phase 5 |
| 12 | `store/entity_xrefs.py` | Phase 5 |
| 13 | `store/polymorphic_statements.py` | Phase 5 |
| 14 | `store/authored_db.py` | 7B/7C |
| 15 | `store/ke_db.py` | 7D/7E (claimed 14) |
| 16 | `store/ponder_snapshots.py` | 7D/7E (claimed 15) |
| 17–23 | `store/methods_db.py` | 7F/7H (claimed 14–20) |
| 24–26 | `store/annotations_db.py` | 7G (claimed 21–23) |
| **27** | *reserved, NRL-03 (D-10)* | **renumbered from 6** |

Verified directly, not inferred: a fresh database applies 1–26; reopening applies nothing further
and reports the same set; inserting a `project_items` row and reopening again applies nothing
further and preserves the row. Six test assertions that read `assert 6 not in taken` were
**updated, not removed**, and each now asserts **both** halves — that 6 *is* taken by
`entities_db` and that 27 *is not* taken — which is a stronger statement than the one it replaced.

### 4.4 EMOD, the softer conflict

**Chosen: "Evidence Model", everywhere.** The published AOP-Wiki LinkML schema
(`aop_emod_linkml.yaml`, "AOP Wiki Data Model with EMOD") is the artefact Ponder's exports are
validated against, and Ponder's prose must not disagree with the schema it is checked against. The
plan's "Effect Model Description" is retired, with a note at both former sites recording that the
acronym has been expanded both ways. The register's `OD7F-02` recommends **A, Evidence Model**,
independently the same answer. I could not verify the expansion from the committed fixture, which
carries the schema's title and digest but not a gloss; the choice rests on the schema being the
authority, which is the reason the recommendation gives.

---

## 5. Cross-lane defects the merge had to fix

A test deleted to make a suite green is a defect, not a merge. Every item below was fixed in the
**code**, or in a test assertion that moved to the stronger claim, never by deletion.

### 5.1 Fixed in code

| What | Lanes in conflict | Fix |
|---|---|---|
| `backend/sources/fake.py` hard-coded `biological_level="Molecular"` / `"Cellular"`, breaking NO-02's guard | P5 code vs P3 guard | The guard was right. The fixture now reads `BiologicalOrganizationLevel` from the generated vocabulary. |
| Seven `/catalogue/*` routes had no `ROUTE_POLICY` entry and were refused by default | 7F routes vs P2 tiering | Classified, with the one write (a curator's confirmation) separated in a comment from the six reads. |
| Seventeen 7-series routes were classified `signed_in`, which Phase 2 redefined to admit an **unapproved** account | 7B/7C, 7D/7E, 7F vs P2 `NS-01` | Raised to `approved`. `PENDING_ALLOWLIST` stays exactly the four routes the owner named in `OD-P2-04`. |
| `agent/ke_orchestrator.py` and `api/authored_routes.py` imported the deprecated `backend.ingestion` shim | 7D/7E, 7B/7C vs P5 `NA-19` | Re-pointed at `backend.sources.aopwiki`. |
| `benchmark/reference_reader.py` parsed AOP-Wiki XML outside `backend/sources/` | P6 vs P5 `NA-19` | The parser moved to `backend/sources/aopwiki/graded_reference.py`; `reference_reader.py` is now a re-export so ST-02's and ST-03's scripts keep their import path. |
| `aopwiki_xml.py` and `export_bundle.py` named the source outside `backend/sources/` | 7D/7E vs P5 `NA-19` | Added to `PROSE_EXCEPTIONS` with a reason each — the sanctioned mechanism, and the allowlist is itself asserted not to outlive what it excuses. Neither builds a URL. |
| The data dictionary (NF-07) found **64 columns** with no entry, added by Phases 2, 7B/7C and 7D/7E | 7F guard vs three lanes | 65 entries written into `data_dictionary.SUPPLEMENT`, the mechanism the failure message names; `docs/DATA_DICTIONARY.md` regenerated (616 lines). `missing_entries()` now returns 0. |
| The vendor block referenced key events by bare AOP-Wiki number while NA-12 requires every reference to resolve in-document | base code vs 7D/7E `NA-12` | The cross-reference now points at the GUID the document defines; the readable number stays in the `field` text. |
| `_resolve_custom_endpoint` derived a key-event id from its title | P5 block, P2 `OD-P2-05` | Allocated through `mint_canonical_id`. |

### 5.2 Fixed in tests, each a rewire to a mechanism that moved

| What | Why it is a rewire, not a weakening |
|---|---|
| Five 7-series test modules plus `test_export_fitness.py` signed in with the retired hard-coded `lcladeira@uliege.be` / `adminponder` | Phase 2's LS-13 moved the seeded administrator out of the source into `PONDER_ADMIN_EMAIL` / `PONDER_ADMIN_PASSWORD`, which `conftest.py` sets. The tests still sign in as an admin and assert the same things. |
| `test_source_ref.py` monkeypatched `backend.ingestion.aopwiki._fetch_ker_rest` | Phase 5 moved the module. Same function, new path. |
| `test_project_items_api.py` assigned `_store.conn = counting` (two sites) | Phase 5's CS-03 made `conn` a read-only property handing out a per-thread cursor. The counter now goes into the thread-local the property reads — the same interception point. The query-count assertion is unchanged. |
| `test_aop_assessment_view.py` asserted `"not AOP-Wiki" in banner` | Phase 3's NH-22 owns the independence statement's wording and holds every surface to it. The assertion follows the canonical constant: `"not part of AOP-Wiki"`. |
| `test_fork_wiki_entity_route.py` asserted `structure["id"] == record["id"]` | Moved to the stronger `== guid_for(record["id"])`; see §4.2. |
| Six migration-reservation assertions | Moved to assert **both** halves; see §4.3. |

**Phase 2's four deliberately reversed assertions** (`test_auth.py`, `test_accounts_e2e.py`,
`test_settings.py`, `test_route_policy.py`, `test_failure_ledger.py`) arrived as diffs against the
base and applied as written. They were not re-reversed and not re-examined: the owner's `OD-P2-01`
and `OD-P2-04` answers are what they encode. Phase 4's three rewritten assertions are that lane's
and are not in this patch.

**`OD-P2-05`, the clause I did not flip.** The owner's answer notes that `_ker_id_is_from_aop_wiki`
"becomes `True` when NF-12 lands". NF-12 has landed for key events, but custom **relationship** ids
are still `custom:<upstream_token>--<downstream_token>`, and `custom_ke_token` still derives a
token from the title. Minting an allocated relationship id instead would break the determinism that
makes a re-run produce a new *version* rather than a duplicate — a real regression. The function
therefore still withholds, which is the fail-closed behaviour the owner's chosen option asks for.
Flagged here rather than silently flipped or silently left.

### 5.3 Four patch misapplications I caught and repaired

Worth recording because each was silent and three were syntactically valid. Fuzzy application
(`patch -F3`) placed hunks at plausible but wrong offsets:

1. Phase 2's `MIGRATION_MODULES` entry landed **inside the `SCHEMA_META_DDL` SQL string**. Surfaced as `ParserException: syntax error at or near "#"`.
2. 7D/7E's two `MIGRATION_MODULES` entries landed in the same SQL string, the same way.
3. 7D/7E's `include_router(make_ke_router(...))` landed **inside the start-up `try:` block**, leaving a `try` with no `except`.
4. 7D/7E's PDF-footer line landed in the middle of a `_topic_section(...)` call argument list.

`git apply -3` also left conflict markers in three files on a failed attempt. I removed `-3` from
the applier, added a post-apply marker check that reverts and retries, and scanned the whole tree
for markers and rejects — none remain. Every Python file in the tree parses.

---

## 6. The decision table

Identifier · what I did · why. The owner's 24 are marked **[owner]** and are binding. For the rest
I took the lane's recommendation; where no recommendation existed I decided and the reason is
given. Decisions belonging to the frontend and documentation lanes are listed as out of scope.

### 6.1 The owner's decisions

| ID | What I did | Why |
|---|---|---|
| `OD-P2-01` **[owner]** | (a) kept as built: a development install creates `~/.config/ponder/kek` at 0600 and warns; production refuses to start without one | Owner's surviving option; already implemented in Phase 2's diff |
| `OD-P2-04` **[owner]** | (a) kept: `PENDING_ALLOWLIST` is exactly `/auth/me`, `/auth/pending-status`, `/auth/logout`, `/auth/password`. **Plus the free-text note:** `/auth/login` now refuses with 403 when `PONDER_ENV` is a deployment, and keeps the password form in development | The note is part of the answer and was not implemented by any lane. The refusal is in the route, not in the SPA, because a control in the interface is a lock on the inside of the door. Seventeen 7-series routes raised off `signed_in` so the allowlist stays exactly four |
| `OD-P2-05` **[owner]** | (a) shipped: the identifier and both titles are withheld for custom relationships | Implemented. The "becomes `True`" clause deliberately not flipped — §5.2 |
| `OD-P2-06` **[owner]** | (a) kept: an administrator may read another user's job record | Owner's surviving option; `test_job_ownership.py` asserts it |
| `OD-P2-07` **[owner]** | **Unanswered — every option was deleted.** Shipped behaviour: the bank projection names a validator by **display name** and never by user id or session handle (`test_a_validator_is_named_and_the_session_handle_is_not`) | I did not guess. See §7 |
| `OD7G-05` **[owner]** | A, commit `aop_ke_ec.tsv`: **could not** — see §8 | The file is 3,379 rows derived from AOP-Wiki and is quoted in no report. Two `test_ontology_layer.py` tests skip with that reason |
| `BS-01` **[owner]** | A, floor 0.80 | As implemented by Phase 6; `docs/benchmark/rating_thresholds.json` committed before any result exists |
| `BS-02` **[owner]** | A, pooled over three axes, 1% with a 3% upper bound | As implemented |
| `BS-03` **[owner]** | A, k = 3 on all three axes | As implemented (NL-60) |
| `BS-04` **[owner]** | A, C1 binds the baseline arm | As implemented |
| `BS-06` **[owner]** | A, `may_export_aopwiki` carries the export-fitness verdict | As implemented; `test_export_fitness.py` asserts the changed meaning |
| `D7C-07` **[owner]** | (a) flag-and-answer, blocking sign-off only | As built by 7B/7C |
| `D7B-11` **[owner]** | (a) show both values, `value` and `also` | As built by 7B/7C |
| `OD-57` **[owner]** | **Both halves.** (1) `tier="3"` removed from the XML export; `policy_text.NO_APPRAISAL_PERFORMED` declares that no appraisal was performed and names OHAT, SciRAP, ToxRTool and Klimisch as considered and why none applies; the export emits it. (2) `tests/unit/test_appraisal_never_rates.py`, five assertions, guards the import graph and the prompt builders | The second half is the owner's explicit instruction to enforce it the way NM-08 guards the catalogue. §6.4 |
| `OD7G-06` **[owner]** | A, never automatic | As built; `reannotate` refuses without a named curator and a replacement |
| `R-01` **[owner]** | (a) publish the agreement qualifier on every rated axis | As implemented by Phase 6 |
| `R-02` **[owner]** | (a) K = 20, n = 5 | Recorded in `rating_thresholds.json`; no campaign was run |
| `R-03` **[owner]** | (a) keep `KER302_r101`, renamed: **not actionable here** | `test_runs/` is untracked (D-05) and absent from this checkout. A filename change, no code change |
| `OD7E-06` **[owner]** | **Unanswered — every option was deleted.** Shipped state: the engine is **not** in the image. `backend/synthesis/pdf.py` detects `weasyprint` at run time and reports `available: false` with a reason; no PDF dependency is declared in `pyproject.toml` or `compose.yaml` | I did not guess. See §7 |
| `D-2` **[owner]** | (a) Anthropic the only adapter, others marked planned | Matches the standing constraint. The documentation half is Phase 4's lane |
| `7A-02`, `7A-03`, `D-1`, `D-8` **[owner]** | Out of scope — frontend and documentation lanes | Backend merge only |

### 6.2 Decisions I took at the lane's recommendation

| ID | Recommendation taken | Note |
|---|---|---|
| `D7B-01` | (b) NF-12 for both, NA-04 prefixes as aliases | Same as the owner's resolution; §4.2 |
| `D7B-02` | (a) `entities_db` keeps 6 | Owner-binding; NRL-03 moved to 27 not 15 — §4.3 |
| `OD7G-01` | A, merge both re-export blocks | §4.1 |
| `OD7F-02` | A, "Evidence Model" | §4.4 |
| `OD7G-02` | A, extend `curies.PREFIX_BASES` | As built by the 7G diff |
| `D3-01` | (a) keep both confidence enums with the documented crosswalk | "Could not judge" and "judged, evidence thin" stay distinct answers |
| `D3-02` | (a) leave `license: NOASSERTION` in `CITATION.cff` | Matches the standing all-rights-reserved constraint. Strict CFF validators will flag the field; that is the known cost |
| `D3-03` | (a) add a `NOTICE` | Written from `docs/SOURCES.yaml` (24 entries). It is an attribution notice and grants nothing. `test_a_name_attributed_in_notice_must_be_in_the_register` now **enforces instead of skipping** — one skip became a pass |
| `D3-04` | (a) `policy_text.py` stays under `synthesis` | No import cycle |
| `D3-05` | (a) NO-01 lint scoped to new and migrated modules | A tree-wide sweep would touch files three other lanes own |
| `D3-06`, `D-4`, `OD5-11` | (a) one change bumps all five version sites and the floor | Done here: §6.3 |
| `D3-07` | (a) `snapshot_releases` DDL stays with the code that writes it | The table travels with the feature |
| `D3-08` | (a) the route allocates inside the fork's transaction | Implemented through `mint_canonical_id` |
| `D3-09` | (a) accept the widened payloads | Every new field has a default; old rows load and say honestly that provenance was never recorded |
| `D3-10` | (a) identifiers use the XSD's "organization"; prose stays British | Already met: `biological_organization_level` is the field; the British form at `native_json.py:139` is an accepted **input** alias from the upstream feed, not a Ponder identifier |
| `OD5-01` | (a) keep the three prose mentions, enumerated and tested | Extended to five; §5.1 |
| `OD5-02` | (a) Phase 5 ships both `store_error` lines | Two lines that must agree landed as one diff |
| `OD5-03` | (a) `duckdb==2.0.0` | Exact pin. 2.0.0 is the version this merge's suite was measured on |
| `OD5-04` | (a) `aopwiki` and `aopwiki2` both registered | Reversible by an environment variable |
| `OD5-05` | (a) read `point-of-contact`, `authors`, `coaches`, each labelled | There is no `<contributors>` element in the XSD |
| `OD5-06` | (a) confirm all four identifier assumptions | NF-12 as merged satisfies C1–C4 |
| `OD5-07` | (a) ship migration 13 now | Idempotent and row-preserving; verified |
| `OD5-08` | (b) `PONDER_KEK_HOST_FILE` required in `compose.yaml` | An encryption key silently absent is the failure noticed last. `test_deploy_safety.py` passes |
| `OD5-09` | (a) pin subsets under `data/ontology/`, gitignored, checksums in the repository | **Recorded, not actioned**: no subsets exist to pin. The layer and its checksum mechanism are merged |
| `OD5-10` | (a) commit `aop_ke_ec.tsv` | Same file as `OD7G-05`; could not — §8 |
| `OD7F-01`, `OD7F-03`, `OD7F-04`, `OD7G-03`, `OD7G-04`, `OD7H-01`, `OD7H-02` | As recommended | Built that way by the 7F/7G/7H lane; applied unchanged |
| `D7C-03`, `D7B-04`, `D7C-05`, `D7B-06`, `D7B-08`, `D7B-09`, `D7C-10` | (a) in each case | Built that way by 7B/7C. `D7B-04` is superseded in effect: the capability at merge is `approved`, not `signed_in` — §5.1 |
| `OD7E-01`…`OD7E-05`, `OD7E-07` | A in each case | Built that way by 7D/7E |
| `BS-05`, `BS-07`, `BS-08` | A in each case | Built that way by Phase 6 |

### 6.3 Decisions I took myself, with reasons

| ID | What I chose | Why |
|---|---|---|
| `OD5-12` (shim removal date) | **(a) remove at 0.4.0**, against the lane's (b) | (b) rests on "nothing in the repository imports it". After the merge **fourteen** test modules from Phases 3, 7B/7C and 7D/7E import `backend.ingestion`, and `test_source_isolation.py` deliberately reloads it to assert its deprecation warning. The premise is false, so removing now would mean rewiring fourteen modules and deleting a test that exercises the shim — a deletion to make a merge tidy |
| `NRL-03`'s number | **27**, not the register's 15 | 15 is `ke_db`'s after the merge; §4.3 |
| Version spelling | `0.3.0.dev0` in the five Python-facing sites; `0.3.0-dev.0` in `frontend/package.json`, `package-lock.json` and `appInfo.ts` | `test_identity_files.py` requires exact string equality across `pyproject.toml`, `CITATION.cff`, `codemeta.json`, `backend.version` and `backend.app_info`, and PEP 440 governs those. npm requires SemVer and rejects `0.3.0.dev0`. The owner's constraint names both spellings |
| Scope of `frontend/**` | Excluded from this patch, except the three version declarations above | The brief is the backend halves. Including the 7B/7C and 7D/7E frontend files would collide with the frontend lane's own patch. 20 frontend blocks were extracted and deliberately not written |
| `README.md` block in the Phase 5 report | Not applied | The report labels it "block for the Phase 4 lane, which owns `README.md`" |
| The Methods2AOP seed tests | Scoped skips, not module-level | A module-level mark would have skipped 100-plus passing tests. The guard is on the nine seeding definitions only; every non-seeding test in those three modules still runs |

### 6.4 The OD-57 guard

`tests/unit/test_appraisal_never_rates.py`, modelled on NM-08's `test_catalogue_import_graph.py`:

1. the builders the guard names all exist — so it cannot pass vacuously;
2. no rating prompt builder mentions an appraisal in its **executable** code (docstrings excluded via `ast`, because a docstring cannot carry a value into a prompt and these builders discuss the appraisal in prose to explain why the two are independent);
3. the registry keeps `evidence_appraisal` its own prompt and no rated axis is registered with one;
4. no rating call in `verdict_engine.py` is handed an appraisal;
5. the export carries no `set("tier", …)` and does declare that no appraisal was performed.

**Checked that it bites.** Inserting `_leak = record.evidence_appraisal` into
`build_biological_plausibility_prompt` turns the suite red (1 failed, 4 passed); restoring the file
returns 5 passed and the file is byte-identical to before.

---

## 7. What the owner must decide

Two of the 24 arrived with the stem intact and **every option deleted**. I did not infer an answer
from the register, because the whole point of that document is that the surviving option is the
answer and here none survived.

* **`OD-P2-07` — validator attribution in the shared bank projection.** Shipped behaviour, measured: `GET /statements` returns a validator's **display name** and never the user id or the session handle. Phase 2's `test_a_validator_is_named_and_the_session_handle_is_not` asserts exactly that. If the owner's intent was a weaker attribution — initials, a count, nothing — that is a one-line change to the projection and a change to that assertion.
* **`OD7E-06` — whether the server-side PDF engine goes in the image now.** Shipped state, measured: it is **not** in the image. `backend/synthesis/pdf.py` detects `weasyprint` at run time and reports `available: false` with a reason and a cost note; no PDF dependency is declared in `pyproject.toml` or `compose.yaml`; `test_print_and_pdf.py` passes either way. The register's recommendation was "B for the first release, A afterwards", which is what the tree does — but a recommendation is not the owner's answer and this one spends image size, so it is his.

---

## 8. What I could not reconstruct

Declared in full. Each is a **data** file that no report quotes; no source file was lost.

| File | Why | Effect |
|---|---|---|
| `docs/data/methods2aop/fields.tsv` (58 field rows) and `examples.tsv` (109 cells) | Derived by `scripts/convert_methods2aop_seed.py` from `Methods2AOP_SUPPLEMENTAL_v2.xlsx` (doi:10.5281/zenodo.18400991, CC BY 4.0). The workbook is third party and not in the repository; the 7F report records both files by sha256 in `MANIFEST.json` and quotes neither | 15 tests skip across `test_methods_schema.py`, `test_catalogue_api.py`, `test_vocab_fair.py`, each naming the file and the regeneration command. The converter, the manifest and `ontology_sources.tsv` are all merged, so one command restores them |
| `docs/data/aop_ke_ec.tsv` (3,379 rows, 899 key events) | `OD7G-05` **[owner]** answered A, commit it. Derived from AOP-Wiki; not quoted in any report | 2 `test_ontology_layer.py` tests skip. The owner's answer stands and is unexecuted for want of the file |
| `tests/fixtures/eval/KER{302,31,3356,972}.json` and `tests/fixtures/eval_replies.json` | The Phase 6 report states they are regenerated from `test_runs/`, which is untracked (D-05) and absent | 9 `tests/eval/test_arm_invariance.py` and 2 `test_selection_replay.py` tests skip. `scripts/mint_eval_fixture.py` is merged |
| `data/aop-wiki-snapshot.xml` (52 MB) | Gitignored data, as before this merge | 2 tests skip; pre-existing, not caused by the merge |

Also recorded: `R-03`'s rename and `OD5-09`'s ontology subsets are not actionable in this tree for
the same reason — the files they name are not in it.

Nothing was substituted. Where a file was absent I skipped the dependent test with a reason naming
the file, rather than removing the test or supplying invented content.

---

## 9. Residual notes

* One cosmetic `git apply` warning remains: `tests/eval/__init__.py` is an intentionally empty package marker whose quoted body in the Phase 6 report is a single blank line. The patch applies and the resulting tree is byte-identical to the measured one; I left the file as the report quotes it rather than re-measuring the suite for a whitespace change.
* `backend/benchmark/reference_reader.py` is now a re-export. Phase 6's scripts keep their import path; a future lane should import `backend.sources.aopwiki.graded_reference` directly.
* The 20 extracted frontend blocks from 7B/7C and 7D/7E are not in this patch and are the frontend lane's to apply.
* `.claude/agents/team/oncall/opensource-packager.md` and `opensource-forker.md` contain the string "License: MIT" inside worked examples of their own prompts. They are agent role definitions, not Ponder metadata, and declare nothing about this project's licence. Flagged rather than edited.
