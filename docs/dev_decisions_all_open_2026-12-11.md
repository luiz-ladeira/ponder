# Ponder: every open decision

Assembled 2026-12-11. One document, every decision still open, grouped by the phase that raised it
and reproduced in the words of the specialist who raised it. Options are lettered; the
recommendation, where one is defensible, is marked.

**87 decisions from the phase lanes, plus 4 carried forward, plus 37 with counsel.**

Answer by identifier, in any form you like, for example:

```
OD-P2-01: a    D3-01: b    OD5-03: a
7A-02: b       BS-01: c    OD7G-01: a
```

## How to read this

Each lane wrote its own decisions while the work was in front of it, so the numbering is per lane and
the voice varies. That is deliberate: summarising them would lose the technical consequence that
makes one option better than another. Every entry carries what the choice is, what each option costs
technically, what it means in plain terms, and a recommendation where the lane was willing to give
one.

---

## 1. The three merge blockers

Applying both diffs in any of these three cases produces a tree that does not build or does not
migrate. They decide **how** the merge is done, so they come before everything else.

| # | Conflict | Raised as | Recommendation |
|---|---|---|---|
| 1 | `backend/sources/__init__.py` is created twice, with different contents, by Phase 3 and by Phase 5. Neither report mentions the other | `OD7G-01` | **None offered.** The two files have to be read side by side first |
| 2 | Two schemes mint an authored entity id: Phase 3's `NF-12` (`PK…`) and Phase 5's `NA-04` (`uke:`) | `D7B` | `NF-12` canonical, `NA-04` forms kept as aliases |
| 3 | Global migration 6 is claimed twice: Phase 2's `entities_db` and Phase 5's reservation for `NRL-03` | `D7B` | `entities_db` keeps 6 |

Two further conflicts are real and do not block a merge: **EMOD** means "Evidence Model" in the
published schema and "Effect Model Description" in the plan (`OD7F-02`), and two hash-route shapes
survive, NU-03's parameter array and the single identifier (`D7B`).

## 2. The ones that block other work

| ID | In one line |
|---|---|
| `OD-P2-01` | May a development install invent its own key-encryption key at `~/.config/ponder/kek`? |
| `OD-P2-05` | Does `GET /statements` ship before the identifier scheme? Answer it with blocker 2 |
| `D3-01` | Merge the two confidence enums as the plan asks, or keep them separate with the crosswalk? |
| `D3-02` | `license = "NOASSERTION"` is not an SPDX identifier, so strict `CITATION.cff` validators reject it |
| `D3-06`, `D-4` | Six files still declare `0.2.0`, and `requires-python` still reads `>=3.11` |
| `D-2` | How many providers may the current-facing documents name? |
| `D-6` | The Terms of Service cannot be published until the operating entity is known |
| `OD5-03` | The exact `duckdb` pin; the declared range includes a version measured to segfault |
| `OD5-06` | Four assumptions the methods catalogue writes into the identifier contract |
| `OD5-09` | Which ontology subsets are pinned, and where the files live |
| `OD7F-01` | Catalogue tables as views over the Phase 5 tables, or normalised tables? |
| `OD7G-03` | Do `pyshacl`, `rdflib` and an RO-Crate validator become dependencies? |
| `BS-03` | Pay for a three-axis vote, at three times the rating cost? |

## 3. Where each set came from

| Phase | Lane | Decisions |
|---|---|---|
| Phase 2 | security-reviewer | 9 |
| Phase 3 | aop-wiki-specialist | 10 |
| Phase 4 | doc-updater | 11 |
| Phase 5 | data-steward | 12 |
| Phase 6 | biostatistician | 8 |
| 7A | frontend-ux | 7 |
| 7B and 7C | aop-wiki-specialist | 11 |
| 7D and 7E | aop-wiki-specialist | 7 |
| 7F, 7G and 7H | data-steward | 12 |
| Carried forward | reproducibility, toxicologist | 4 |
| With counsel and the DPO | data-steward, scicomm-storyteller | 37 |

---

# Phase 2 · close the exposures, identity and secrets

*9 decisions · security-reviewer*

**OD-P2-01. A development installation with no `PONDER_KEK`.**
Production refuses to start without one. Development has to do something.
- **(a) Create one at `~/.config/ponder/kek`, mode 0600, and warn. (Recommended)**
  Technical: a fresh checkout runs; the key is outside the data directory by
  construction; the warning names the file.
  Plain: Ponder works out of the box and tells you there is a file to keep.
- (b) Require `PONDER_KEK` always, in every environment.
  Technical: no implicit key anywhere; `start.sh` and the README must set it.
  Plain: one more thing to configure before anything runs.
- (c) Keep falling back to the legacy `data/secret.key` when it exists.
  Technical: an upgrading installation opens with no action; the key stays in
  the directory it protects.
  Plain: nothing breaks on upgrade, and the weakness this task removed stays.
  (a) and (c) are both implemented; (c) only applies when that file is already
  there, and it warns.

**OD-P2-02. Rate limits are per process and a restart clears them.**
- **(a) Accept it and say so in the deployment note. (Recommended)**
  Technical: no new infrastructure for a single-process deployment.
  Plain: somebody who can restart the server can reset the limits. They are
  already the administrator.
- (b) Persist counters in DuckDB.
  Technical: a write on every sign-in attempt, including the failed ones, which
  is the path an attacker controls.
  Plain: limits survive restarts, and a flood of attempts writes to the database.

**OD-P2-03. The email field cannot join the `PATCH /admin/users` transaction.**
DuckDB validates foreign keys against the state at transaction start.
- **(a) Validate the address first, apply it last, after the commit. (Recommended)**
  Technical: a refusal changes nothing; the residual window is an
  infrastructure failure between the commit and one UPDATE.
  Plain: a rejected change leaves the account alone, which is the case that
  happens.
- (b) Move the email change to its own route.
  Technical: the PATCH becomes fully atomic; the console makes two calls.
  Plain: changing somebody's address becomes a separate action with its own
  confirmation.
- (c) Drop the foreign keys from `sessions` and `project_members`.
  Technical: the UPDATE works; referential integrity moves into application
  code.
  Plain: a simpler handler and a database that no longer stops orphan rows.

**OD-P2-04. `signed_in` now admits an unapproved account, on four routes.**
- **(a) `/auth/me`, `/auth/pending-status`, `/auth/logout`, `/auth/password`. (Recommended)**
  Technical: a pending account can see its status and replace a password an
  administrator set for it.
  Plain: somebody waiting for approval can see that they are waiting.
- (b) Drop `/auth/password` from the list.
  Technical: a pending account cannot change the password it was given.
  Plain: an invited user has to wait for approval before securing their account.

**OD-P2-05. Whether `GET /statements` ships before NF-12.**
A custom relationship identifier is built from its key event titles.
- **(a) Ship NP-07 now, with the identifier and both titles withheld for custom
  relationships. (Recommended)**
  Technical: fails closed; a non-member sees the quote, the paper and the
  validation record and no relationship terms; one function becomes `True`
  when NF-12 lands.
  Plain: the evidence is shared and the private names are not, at the cost of a
  reader not knowing which relationship a shared statement came from.
- (b) Hold NP-07 until NF-12.
  Technical: the bank stays project-scoped, which is the behaviour the owner's
  decision reverses.
  Plain: everyone keeps re-reading the same papers until the identifier work is
  done.
- (c) Ship with the identifier included.
  Technical: the titles leak through the id.
  Plain: not recommended under any framing.

**OD-P2-06. Should an administrator be able to read another user's job record?**
The projection holds no credential either way; the progress log can hold
substantive text.
- **(a) Yes, as now. (Recommended)**
  Technical: consistent with every other surface, where an admin passes.
  Plain: the administrator can see why somebody's run failed.
- (b) No, owner only.
  Technical: one more branch; an administrator debugging a failed run cannot.
  Plain: nobody reads anybody else's progress, including to help.

**OD-P2-07. Validator attribution in the shared bank projection.**
OD-06 says validators are attributed. The projection currently shows name and
ORCID iD to every approved user, including non-members.
- **(a) Name and iD, as now. (Recommended)**
  Technical: a validation is a scientific act and attribution is the point.
  Plain: you can see who judged a piece of evidence.
- (b) Name only inside the project, "a reader" outside it.
  Technical: a second projection branch.
  Plain: who validated what stays inside the project that did it.

**OD-P2-08. `GET /admin/audit` has no pagination beyond a cap of 1000.**
- **(a) Accept the cap for the first release. (Recommended)**
  Technical: the console shows the recent end; an unbounded read of an
  append-only table grows without limit.
  Plain: the console shows recent activity and not the whole history.
- (b) Add cursor pagination now.
  Technical: more surface, in a phase about reducing it.
  Plain: the full trail is browsable from the console.

**OD-P2-09. Code comments keep the house style of the surrounding files.**
The existing files use em-dashes and several banned words throughout. The
report prose follows the five rules.
- **(a) Leave comments matching the file they sit in. (Recommended)**
  Technical: a diff that does not also rewrite prose the owner wrote.
  Plain: the new comments read like the old ones.
- (b) Apply the five prose rules to comments as well.
  Technical: new comments diverge in register from every line around them until
  the whole codebase is converted.
  Plain: consistent with the writing rules, inconsistent with the code.

---

---

# Phase 3 · traceability and third-party identity

*10 decisions · aop-wiki-specialist*

**D3-01. The two confidence enums: merge, or keep mapped.**
- **(a) Keep both, with the documented crosswalk. RECOMMENDED.** *Technical:* `ConfidenceLevel` and
  `EvidenceConfidence` stay separate types, `CONFIDENCE_CROSSWALK` maps one onto the other, and the
  test states the relation. *Plain:* "we could not judge this" and "we judged it, and the evidence is
  thin" stay two different answers.
- **(b) Merge into one enum of five values (High, Moderate, Low, Insufficient, Not Specified).**
  *Technical:* one type, a migration over every stored record and every rating prompt, and the
  orthogonality invariant in `evaluation.py` is withdrawn. *Plain:* one list of words, and a reader
  has to know which of the five mean "no call" and which mean "weak call".
- **(c) Merge as the plan states, mapping Insufficient onto Not Specified on the way in.**
  *Technical:* smallest type surface, and the "insufficient evidence" finding is lost at the merge
  point. *Plain:* the tool stops being able to say that it did not have enough to work with.

**D3-02. `license: NOASSERTION` in `CITATION.cff`.**
- **(a) Leave it as written. RECOMMENDED until a licence is chosen.** *Technical:* the CFF 1.2 schema
  restricts `license` to SPDX identifiers, and NOASSERTION is not one, so `cffconvert` and GitHub's
  citation parser will flag or ignore the field. The three files agree and the test passes.
  *Plain:* the file says plainly that no licence has been granted, and some tools will complain.
- **(b) Omit `license` from the CFF file and carry the value in `notes`.** *Technical:* the file
  validates; my `register`-style test reads `notes` instead, so the comparison becomes less direct.
  *Plain:* machine-readable tools stay happy, and the licence statement is in prose.
- **(c) Choose a licence now and put the SPDX identifier in all three.** *Technical:* everything
  validates and the test is unchanged. *Plain:* this is the legal decision the project has been
  deferring, and it is not mine to take.

**D3-03. A NOTICE file.** NF-01 named `LICENSE` and `NOTICE`; NF-01a named neither and forbade
`LICENSE`.
- **(a) Add a NOTICE listing third-party material Ponder vendors or depends on. RECOMMENDED.**
  *Technical:* the NF-02 test stops skipping and starts enforcing that nothing is attributed off the
  register. *Plain:* one page saying whose work is inside this, which is what a reviewer looks for
  first.
- **(b) No NOTICE.** *Technical:* the register still exists and the cross-check stays skipped.
  *Plain:* attribution lives only in the register, which a reader has to know to look for.

**D3-04. Where `policy_text.py` lives.** I put it in `backend/synthesis/` because every renderer
imports it, and TX-01 may want it elsewhere.
- **(a) Leave it under `synthesis`. RECOMMENDED.** *Technical:* no import cycle, renderers import a
  sibling. *Plain:* the words live next to the code that prints them.
- **(b) Move it to a `backend/policy/` package when TX-01 lands.** *Technical:* one import line per
  renderer. *Plain:* all the fixed legal and scope text in one folder.

**D3-05. The NO-01 literal lint, full scope.** 197 occurrences in 25 backend files and 219 in 28
front-end files.
- **(a) Scope the lint to new and migrated modules, and migrate a package at a time. RECOMMENDED.**
  *Technical:* the test is green now and tightens as each package is migrated. *Plain:* the rule
  applies from here on, and the back catalogue is cleared gradually.
- **(b) Migrate everything now, then enable the lint tree-wide.** *Technical:* a large change across
  `backend/api`, `backend/assessment` and the whole front end, touching files Phases 1, 2 and 7 own.
  *Plain:* one disruptive sweep, after which the rule is absolute.
- **(c) Drop the lint.** *Technical:* the vocabulary stays the source of truth by convention only.
  *Plain:* nothing stops the next string literal.

**D3-06. The version, and the Python floor.** The version is carried in five places:
`pyproject.toml`, `backend/version.py`, `backend/app_info.py`, `CITATION.cff` and `codemeta.json`.
All five now read `0.2.0` and a test holds them together. The owner's decision was `0.3.0.dev0`, and
`requires-python` still reads `>=3.11` against a decided floor of 3.12. I changed neither: the
`version` key is excluded from my ownership, and the floor belongs with Phase 0's work.
- **(a) Phase 0 bumps all five and the floor in one change. RECOMMENDED.** *Technical:* the identity
  test turns red until all five move together, which is the point of it. *Plain:* one change, one
  version, everywhere.
- **(b) Derive the version at runtime from package metadata and keep one literal.** *Technical:*
  `importlib.metadata.version("ponder")` in `version.py`, which requires the package to be installed
  and not merely on `PYTHONPATH`; the test environment runs from the source tree. *Plain:* fewer
  copies, and a new way for the number to go missing.

**D3-07. Where the `snapshot_releases` DDL lives.** I put it in `backend/sources/` with the code that
writes it; `backend/store/` is not mine.
- **(a) Leave the DDL in `backend/sources` and have the store call `ensure_table`. RECOMMENDED.**
  *Technical:* one import in the store's open path; the provenance code owns its own schema.
  *Plain:* the table travels with the feature.
- **(b) Move it into `backend/store/db.py` beside the other tables.** *Technical:* consistent with
  every other table and the migration machinery. *Plain:* one place to look for the database shape.

**D3-08. Who mints a fork's identifier, and when.** `fork_key_event` takes the local id as an
argument; allocating it needs a database connection.
- **(a) The API route allocates with `next_local_id` inside the same transaction as the fork.
  RECOMMENDED.** *Technical:* one allocation per fork, atomic, no identifier without a stored entity.
  *Plain:* a fork gets its number at the moment it exists.
- **(b) Allocate lazily at export time.** *Technical:* a fork can exist with no stable id, and two
  exports of the same fork could differ. *Plain:* the thing on screen has no name until it is
  exported.

**D3-09. The two statuses in the stored record.** `PonderStatus` on `TopicResult` and `SourceRef` on
the records are new fields in the stored JSON payloads. Old rows load, because every field has a
default, and new rows carry the blocks.
- **(a) Accept the widened payloads. RECOMMENDED.** *Technical:* no migration; old rows render the
  legacy sentence. *Plain:* nothing to do, and old assessments say honestly that their provenance was
  never recorded.
- **(b) Backfill the blocks for existing rows from the snapshot id they quote.** *Technical:* a
  migration that can recover only what the register holds; everything else stays empty. *Plain:* some
  old records gain a release date, most do not, and telling the two apart afterwards is harder.

**D3-10. One spelling.** The XSD uses "organization"; field names follow it. Prose in the repository
mixes both.
- **(a) Identifiers and data keys use the XSD's spelling; prose is British. RECOMMENDED.**
  *Technical:* rename the one identifier at `aopwiki_native.py:139`, leave prose alone. *Plain:* the
  data matches the schema it exports to, and the writing stays in the author's voice.
- **(b) One spelling everywhere, including identifiers.** *Technical:* a rename across backend and
  front end, with the XSD element names unchanged because they cannot change. *Plain:* consistent
  writing, and the code still has to spell it the other way when it talks to AOP-Wiki.

---

---

# Phase 4 · withdraw what is not true

*11 decisions · doc-updater*

**D-1. The scope of NA-26's retired phrase "AOP-Wiki page".**
  a. **Sense-based, as implemented (recommended).** Retire the claim senses; keep the twelve honest
     "has no AOP-Wiki page" statements. *Technical:* the guard test lists phrases, not the bare
     string. *Plain:* the interface still tells you when something you authored does not exist on
     the wiki, which is the sentence that stops a dead link being drawn.
  b. **Literal.** Remove the string in every sense and find new words for the absence.
     *Technical:* twelve more sites and a new vocabulary for "this entity is not on AOP-Wiki".
     *Plain:* a week of rewording to delete true sentences.

**D-2. How many LLM providers the current-facing documents may name.**
  The binding list in my brief says Anthropic is the only provider until after the first release.
  NA-29 in the plan says the owner decided on three providers with identical prompts, and its
  *Done when* asks that no file name a provider as "the" provider.
  a. **Name Anthropic as the only adapter, mark Gemini and OpenAI as planned (recommended).**
     *Technical:* `test_provider_claims.py` enforces it and fails when an adapter is registered
     without a documentation update. *Plain:* the documents say what runs today and what is coming.
  b. **Provider-neutral prose now.** *Technical:* the help page stops naming Anthropic before any
     second adapter exists. *Plain:* vaguer text, and a reader who wants to know what their data
     reaches has to look it up.
  The help page is the only place where the two readings differ in practice.

**D-3. The group-C headers shift line numbers that the current plan cites.**
  Nineteen dated files gained one line each, so every citation into them moves by one, for example
  `HANDBOOK_ALIGNMENT.md:1027-1030` is now `1028-1031`, and the HB-13 *Done when* points at it.
  a. **Accept the shift and note it once in the plan (recommended).** *Technical:* uniform +1, no
     other file is affected. *Plain:* one sentence in the plan saves nineteen headers.
  b. **Put the headers at the end of each file.** *Technical:* no shift; the warning is where nobody
     looks. *Plain:* a reader who opens the file still starts reading an obsolete claim.
  c. **Skip the `docs/audit/2026-12-02/` set.** *Technical:* NA-29's third clause then fails for
     thirteen files. *Plain:* the audit set is exactly the set that needs the warning most.

**D-4. The code declares 0.2.0; `VERSIONS.md` now says 0.3.0, untagged.**
  a. **Bump the six declarations to `0.3.0.dev0` / `0.3.0-dev.0` under NRL-05 (recommended).**
     *Technical:* six files including `package-lock.json`, with a unit test already asserting two of
     them agree. *Plain:* the About panel stops showing a version that is two steps out of date.
  b. **Leave them until the first release.** *Technical:* `VERSIONS.md` and the running app disagree
     until then. *Plain:* anyone reporting a bug quotes the wrong version.

**D-5. The export menu now says "Submission proposal" while the URL still says `aopwiki.zip`.**
  a. **Accept the gap until NA-22's route rename lands (recommended).** *Technical:* labels and
     routes converge in one pull request. *Plain:* the download is named oddly for a short while.
  b. **Hold the label change until the routes are renamed.** *Technical:* the word "replica" stays
     in the interface meanwhile, and the guard test cannot be added yet. *Plain:* the interface keeps
     saying something untrue for longer.

**D-6. The Terms of Service cannot be published. Four of the twenty-one `[COUNSEL]` items block it.**
  The operating entity (OD-24), the licence for shared contributions (OD-25), the governing law, and
  the limitation of liability. Two more make clauses incomplete: `CITATION.cff` does not exist
  (NF-01), and acceptance is not recorded by the software (NT-02).
  a. **Settle OD-24 and OD-25, then send all three documents to counsel together (recommended).**
     *Technical:* the register and the privacy notice depend on the same entity; splitting them
     costs a second review. *Plain:* one legal review instead of two.
  b. **Send the drafts to counsel now with the entity blank.** *Technical:* governing law, liability
     and the supervisory authority cannot be answered without it. *Plain:* counsel will ask first.

**D-7. The register names a third-party AOP-Wiki mirror.**
  `backend/ingestion/aopwiki_native.py` calls `aopwiki.cloud.vhp4safety.nl` as well as
  `aopwiki.org`.
  a. **Keep it and disclose it (recommended as the interim position).** *Technical:* it is in the
     register with its own terms line marked `[COUNSEL]`. *Plain:* users are told where their
     queries go.
  b. **Remove the dependency.** *Technical:* NA-19 consolidates on one adapter anyway, and the
     mirror would be dropped there. *Plain:* one fewer organisation sees what you look up.
  This is a data-flow disclosure question, so it needs an answer before the terms are published, not
  before NA-19 lands.

**D-8. NU-01 assumes infrastructure that does not exist.**
  There is no `PARTNER_LINKS` in `links.ts`, and the two HTML mocks cannot be regenerated because
  `design/landing-mocks/logos/` is not in the repository and `build_donuts.py` sits in a sibling
  directory.
  a. **Accept the direct edits and create `PARTNER_LINKS` in a frontend task (recommended).**
     *Technical:* one exported constant and four call sites; the mocks stop mattering once the
     landing page is the source. *Plain:* the partner links get one place to be wrong in, instead of
     five.
  b. **Commit the logo assets and fix the generators.** *Technical:* binary assets in the repository
     for files the application does not use. *Plain:* keeping a design prototype runnable has a cost
     every time it is touched.

**D-9. macOS was removed from the README's supported platforms.**
  a. **Keep it removed (recommended).** *Technical:* the owner's target is Linux and WSL; nothing in
     the suite or CI exercises macOS. *Plain:* the README should not promise a platform nobody tests.
  b. **Restore it.** *Technical:* one word. *Plain:* only if someone actually runs it there.

**D-10. Prose guards as unit tests.**
  Three new test files assert things about wording rather than about behaviour.
  a. **Keep them in the unit suite (recommended).** *Technical:* +15 tests, 0.36 s, and the retired
     phrases cannot return unnoticed. *Plain:* the withdrawal stays withdrawn without anyone
     remembering it.
  b. **Move them behind a marker.** *Technical:* they stop running by default, which is most of
     their value. *Plain:* they become documentation that nobody checks.

**D-11. One test assertion was rewritten to match new prose.**
  `tests/unit/test_aop_layer.py:362` pinned "no rating policy for indirect linkage", and two frontend
  tests pinned the same phrase. All three now pin "non-adjacent in this AOP".
  a. **Accept (recommended).** *Technical:* the tests check that the note travels to the report and
     the HTML page, which they still do; only the phrase they look for moved. *Plain:* the test still
     asks the question it was written to ask.
  b. **Review each one before merging.** *Technical:* three assertions, three lines. *Plain:* this is
     the change that hides a regression when it is done without looking, so it is reasonable to look.

---

---

# Phase 5 · deployable and foundations

*12 decisions · data-steward*

**OD5-01. The three prose mentions of `aopwiki.org` outside `backend/sources/`.**
NA-19's acceptance says "no module outside `backend/sources/` contains `aopwiki.org`". Three
do, in text a reader sees: `api/app.py` (`/docs-page`, `/about`), `assessment/essentiality.py`
(a Handbook citation inside a prompt), `synthesis/aopwiki_page.py` (the styled export page).

- (a) **Keep them, enumerated and tested.** *Technical:* the isolation test asserts URL
  construction, XML parsing and imports, plus an allowlist that cannot grow silently.
  *Plain:* the pages that describe the AOP-Wiki are allowed to name it.
- (b) **Purge them.** *Technical:* every mention moves behind `links.BASE` and a
  `SOURCE_NAME` constant, including prose inside HTML. *Plain:* the acceptance reads
  literally, at the cost of prose assembled from constants.
- (c) **Purge the prompt only.** *Technical:* `essentiality.py` cites the Handbook by
  address inside a prompt, which is the one of the three that changes what a model is told.
  *Plain:* the user-visible pages keep plain English; the prompt stops hard-coding a URL.

**Recommended: (a).** The constraint that matters is that no second source can be added
without finding scattered coupling, and (a) tests exactly that.

**OD5-02. Who applies the `store_error` failure kind.** CS-03's second acceptance clause
needs one entry in `FAILURE_KINDS` (`backend/models/evaluation.py`, Phase 3) and one
branch in `classify` (`backend/assessment/failure_ledger.py`, no lane named in this
brief). Both are applied in this lane's copy and are in the diffs.

- (a) **Phase 5 ships both, Phase 3 reviews.** *Technical:* CS-03 lands complete in one
  diff. *Plain:* the fix arrives whole.
- (b) **Phase 3 takes the model line, Phase 5 keeps the classifier.** *Technical:* two
  diffs that must land together or `classify` returns a kind the model rejects.
  *Plain:* clean ownership, with a window where the two disagree.
- (c) **Hold until Phase 3 lands NA-09's model work.** *Technical:* until then a DuckDB
  refusal is still recorded as `upstream_error` and the user is told Europe PMC did not
  respond. *Plain:* the misleading message stays a while longer.

**Recommended: (a).** Two lines that must agree should land as one diff.

**OD5-03. The `duckdb` pin.** `pyproject.toml:25` says `duckdb>=0.10`. That range includes
1.1.3, which the audit measured as **segfaulting** under this fan-out, and resolves today
to 2.0.0. `pyproject.toml` is Phase 0's file.

- (a) **`duckdb==2.0.0`.** *Technical:* the version this lane tested; the cursor fix was
  verified against it. *Plain:* one known-good version, upgraded deliberately.
- (b) **`duckdb>=1.5,<3`.** *Technical:* excludes the segfaulting branch and allows patch
  upgrades; 1.5.x serialises at about 2.6x the wall time of a cursor per thread.
  *Plain:* room to move, with a slow version still reachable.
- (c) **`duckdb>=2.0,<2.1`.** *Technical:* excludes both the segfault and the serialising
  branch. *Plain:* a middle course.

**Recommended: (a).** The reviewer's rule 2 asks for an exact pin for an embedded engine,
and the behaviour differs by branch in ways that are not patch-level details.

**OD5-04. The name of the second source.** `PONDER_SOURCE=aopwiki2` selects the adapter,
and `aopwiki` is registered to the **same** implementation, so an instance can move onto
the adapter and back without a code change.

- (a) **Keep both names on one implementation.** *Technical:* the move is reversible by an
  environment variable. *Plain:* two names for one thing, briefly.
- (b) **`aopwiki2` only; `aopwiki` raises with a migration message.** *Technical:* every
  instance must set the variable. *Plain:* no ambiguity, one configuration change.
- (c) **Rename to `aopwiki` and drop `aopwiki2`.** *Technical:* the plan's own name
  disappears from the tracker. *Plain:* simplest end state, no rollback switch.

**Recommended: (a) now, (c) at the release after.**

**OD5-05. What `contributors` means in NA-08.** There is no `<contributors>` element in
`schema/aop-wiki.xsd`. What exists is `<authors>` (line 432), `<point-of-contact>` (431)
and `<coaches>` (433).

- (a) **Read the three that exist, each labelled.** *Technical:* `aop_contributors`
  returns `("point-of-contact: …", "authors: …", "coach: …")`; implemented and tested.
  *Plain:* the reader returns the people, labelled by role.
- (b) **Read `authors` only.** *Technical:* one string, no labels. *Plain:* narrower, and
  silent about coaches.
- (c) **Drop `contributors` from NA-08.** *Technical:* one line out of the plan.
  *Plain:* the field never existed, so stop naming it.

**Recommended: (a).**

**OD5-06. The NF-12 identifier contract NM-13 was written against.** Phase 3 is defining
NF-12. This lane assumed: C1 a public id is **allocated**, never derived from content;
C2 `statement_id_seq` is the single allocator table, keyed by prefix, so a new id kind
needs no new table; C3 a prefix is letter-led and fixed-width, so no Ponder id can be read
as a source's number; C4 a code is permanent and never re-issued.

- (a) **Confirm all four.** *Technical:* `PMA00042`, `PKU00031`, `PRU00007` and the
  existing `PS…`/`PJ…` share one mechanism; only `allocate_method_id` and
  `format_method_id` would change if NF-12 differs. *Plain:* one way of making ids.
- (b) **Derived ids instead.** *Technical:* a digest of the content; no allocator, but a
  code changes when the row is corrected. *Plain:* ids that move when the thing moves.
- (c) **A separate allocator per id kind.** *Technical:* one table per kind; more schema,
  no behaviour gained. *Plain:* more moving parts.

**Recommended: (a).** It is what three existing id kinds already do.

**OD5-07. Whether migration 13 (NA-09) ships before DX-01.** The plan says "land it
together with DX-01", which is Phase 3's.

- (a) **Ship 13 now.** *Technical:* the schema is polymorphic and backward-compatible; the
  sweep reports `{'ker': n, 'ke': 0}` until DX-01 writes key-event statements. *Plain:*
  the table is ready before anything needs it.
- (b) **Hold 13 until DX-01 is ready.** *Technical:* one migration, one review, no window
  where the columns exist unused. *Plain:* they arrive together.
- (c) **Ship 13 and renumber if DX-01 needs a different shape.** *Technical:* a second
  migration to correct the first; forward-only migrations make this expensive.
  *Plain:* the costly option.

**Recommended: (a).** The migration preserves every row and is idempotent, so it costs
nothing to carry.

**OD5-08. The key-encryption key mount in `compose.yaml`.** The default is
`${PONDER_KEK_HOST_FILE:-/dev/null}:/run/secrets/ponder-kek:ro`.

- (a) **Keep `/dev/null` as the default.** *Technical:* Compose starts with no KEK file and
  the application falls back to `PONDER_KEK`. *Plain:* it starts out of the box.
- (b) **Make the variable required** (`:?`). *Technical:* Compose refuses to start without
  it. *Plain:* no instance can run with an unset key path by accident.
- (c) **Use a Docker secret.** *Technical:* `secrets:` instead of a bind mount; needs Swarm
  or a file secret. *Plain:* the platform's own mechanism, more setup.

**Recommended: (b)**, once the application's KEK reader exists, since an encryption key
silently absent is the failure that is noticed last.

**OD5-09. Which ontology subsets get pinned, and where the files live.** The layer works;
the content does not exist. The repository has a 5-term GO fixture. The component table
uses 16 prefixes.

- (a) **Pin GO, CHEBI, PR, CL, UBERON and MESH subsets under `data/ontology/`,
  gitignored, with checksums in the repository.** *Technical:* `ontology_release.sha256`
  is the check; a release is reproducible from the recorded digest. *Plain:* the files sit
  beside the AOP-Wiki snapshot and are fetched the same way.
- (b) **Commit the subsets.** *Technical:* repository size grows by the subset size; the
  build is self-contained and offline. *Plain:* everything needed is in the checkout.
- (c) **Build the subsets at install time from full ontologies.** *Technical:* requires
  network at install and a deterministic extraction, or the checksums differ per host.
  *Plain:* smallest repository, most that can go wrong.

**Recommended: (a).** It matches how the AOP-Wiki snapshot is already handled, and NRL-03's
build identity needs the digest, not the bytes in git.

**OD5-10. `docs/data/aop_ke_ec.tsv` is not committed** (deviation 1). The NO-03 census
tests skip without it.

- (a) **Commit it** (about 230 KB). *Technical:* the NO-03 tests run on a clean checkout.
  *Plain:* the table ships with the code that reads it.
- (b) **Leave it out and keep the skip.** *Technical:* NO-03's census is unverified in CI.
  *Plain:* one fewer file, one fewer check.
- (c) **Derive it from the snapshot at load time.** *Technical:* `biological-events` in the
  XML carries GUIDs, which need the snapshot's vocabulary to resolve; doable, and a larger
  piece of work than NO-03 scoped. *Plain:* one source of truth, later.

**Recommended: (a) now, (c) when the GUID vocabulary is wired.**

**OD5-11. The version numbers.** The owner's decision is 0.3.0 with `0.3.0.dev0` /
`0.3.0-dev.0`, untagged. `pyproject.toml:11` and `backend/version.py` both still say
`0.2.0`, and a test asserts they agree. Both files are Phase 0's.

- (a) **Phase 0 bumps both in one diff.** *Technical:* the agreement test keeps them
  together. *Plain:* one change, one place.
- (b) **Phase 5 bumps them with the `compose.yaml` work.** *Technical:* touches a file this
  lane does not own. *Plain:* faster, at the cost of the ownership rule.

**Recommended: (a).**

**OD5-12. The `backend.ingestion` shim's removal date.** It re-exports and warns, "kept for
one release".

- (a) **Remove it at 0.4.0.** *Technical:* `test_source_isolation` already forbids
  `backend/` from importing it, so only external callers are affected. *Plain:* one release
  of grace.
- (b) **Remove it before 0.3.0 ships.** *Technical:* nothing in the repository imports it;
  the warning is the only thing it adds. *Plain:* no dead module in the first release.
- (c) **Keep it indefinitely.** *Technical:* a second import path for every source symbol,
  forever. *Plain:* nothing breaks, nothing gets tidier.

**Recommended: (b)**, since this is a pre-release with one owner and no external caller
exists yet.

---

---

# Phase 6 · measure

*8 decisions · biostatistician*

##### BS-01 · The absolute reproducibility floor (C1)

The reproducibility lane proposed a lower 95% bound of 0.80 per axis on replicate concordance.
That is a judgement about what a published confidence level means, not a statistic, so it is the
owner's.

| | Floor | Technical consequence | Plain-language consequence |
|---|---|---|---|
| **A (recommended)** | **0.80** | At K = 20, n = 5 the interval half-width is about 0.10, so a point estimate of about 0.90 is needed to clear a lower bound of 0.80. On the archived set biological plausibility sat at 0.75 and empirical support at 0.80, so the current pipeline would probably fail this on at least one axis. | Two runs of the same relationship disagree at most about once in five. A level that changes more often than that cannot be read without its agreement qualifier. |
| B | 0.70 | Clearable with a point estimate of about 0.80, which is roughly where the archived empirical-support axis already sat. | Nearly one disagreement in three is tolerated. The published level becomes a summary of a distribution, and the interface has to say so everywhere. |
| C | 0.90 | Needs a point estimate of about 0.97 at this design, or a larger K. Realistically reachable only by raising k and publishing the vote median rather than a single call. | A published level is close to a fact about the tool. Expensive, and it forces the vote to become the product rather than a diagnostic. |
| D | No absolute floor, C2 only | Two equally unreproducible arms can both pass, which is the defect in OD-53 that C1 exists to close. | A replacement can be accepted for matching a bad baseline. |

**Recommendation: A, 0.80**, and expect the current pipeline to fail it on at least one axis. A
floor the incumbent already clears is not a floor; it is a description. Failing C1 is
informative — it says the agreement qualifier must be published beside every level, which NL-60
now makes possible.

##### BS-02 · C4's parse-failure ceiling, and whether it is pooled

**A (recommended): pool over the three axes, keep 1% and a 3% upper bound.** 300 observations;
zero to three failures pass, four fail. Technically coherent: one call path, one parser, one
failure mode. Plainly: at most about one unreadable reply in a hundred, across the whole
campaign.

**B: keep it per axis and raise the upper bound to 4%.** 100 observations per axis; only zero
failures pass. Technically this is a zero-tolerance rule wearing a 1% label. Plainly: one
unreadable reply anywhere on an axis fails the arm.

**C: keep it per axis at 3% and raise n to 8 per KER.** Costs 60 per cent more than the committed
design for a criterion that is not the binding one. Plainly: pay a lot to measure the rarest
failure precisely.

**Recommendation: A.** B is defensible as a policy but it should be stated as "zero parse
failures permitted", not as 1%.

##### BS-03 · Pay for a k = 3 vote on all three axes (NL-60)

**A (recommended): yes, k = 3 on all three.** Rating calls go from 5 to 9 per KER, about +3 per
cent on a default-caps run of 117 calls. It is the only mechanism in the code that measures
rating variance with the evidence set fixed, and without it NL-62 is not identified.

**B: k = 3 on biological plausibility and empirical support, k = 1 on quantitative
understanding.** Saves about 1 per cent. Gives up the only instrument that could tell a stable
quantitative-understanding axis from one that returns Low for every input — which is the open
question about that axis.

**C: keep k = 3 on biological plausibility only.** No added cost, and NL-62 stays unidentified
for two of three axes.

**Recommendation: A.** The cost is a rounding error against the paper-proportional extraction
pass, and B gives up precisely the measurement that is missing.

##### BS-04 · Does C1 bind the baseline arm?

**A (recommended): yes.** Implemented that way. Technically: the first arm can fail its own gate,
and a campaign can end with "nothing is acceptable yet". Plainly: the standard is set by what a
published number has to mean, not by whatever the first thing measured happened to do.

**B: no, C1 binds replacements only.** Technically: the incumbent is grandfathered and C2 then
measures everything against it. Plainly: the current tool defines "good enough" by existing,
which is the OD-53 defect in a different place.

**Recommendation: A.**

##### BS-05 · How `Not Specified` is deleted

**A (recommended): item-level deletion for the two-rater benchmark, grading-level for the
reference ceiling.** Implemented, with both branches named and documented. Technically: ST-02's
acceptance ("identical kappa with those rows removed") requires item-level; the ceiling's
variable number of AOPs per KER makes item-level discard comparable judgements and bias the
figure towards KERs nobody abstained on. Plainly: an abstention removes a comparison, not a
whole relationship, except where a comparison is exactly two judgements.

**B: item-level everywhere.** Simpler to explain; shrinks the ceiling sample and changes the
published ST-03 numbers.

**Recommendation: A**, and say so in one sentence wherever either figure is quoted.

##### BS-06 · `may_export_aopwiki` changes meaning

**A (recommended): change it, as implemented.** `GET /evaluation/{id}/completeness` now returns
the export-fitness verdict in `may_export_aopwiki`, with `partial` beside it unchanged and a new
`export_fitness` object. Technically: a client that reads that boolean as "the run read what it
was asked to read" is now reading something else. Plainly: the field means "may this be
exported", which is what its name says and what it was being used for.

**B: keep `may_export_aopwiki = not partial` and add `may_export_fitness` beside it.** No client
breaks; two booleans with similar names, one of which no longer gates anything.

**C: rename to `retrieval_complete` and add `may_export_aopwiki` as the gate.** Honest about
both; breaks the same clients as A and costs a frontend change.

**Recommendation: A**, with C as the better answer if the frontend lane has capacity. B leaves a
misleading name in the API.

##### BS-07 · The `char_start` fix changes which statements a saturated bucket keeps

**A (recommended): take the fix and bump `METHOD_VERSION`.** Technically: within a paragraph the
cut now keeps the earliest spans rather than a uuid-ordered subset, so a re-run of an existing
KER can select a different evidence set and publish a different level. 51 of 120 buckets in the
20-run study were saturated, so this is not hypothetical. Plainly: the tool starts doing what its
documentation says, and old and new runs stop being comparable.

**B: take the fix, do not bump.** Cheaper; two runs on the same code version become
incomparable with nothing in the record to say why.

**C: leave it and correct the docstring to say the order is by statement id.** Nothing changes
and nothing is incomparable; the cap keeps an arbitrary subset of each paragraph for ever.

**Recommendation: A.** This is exactly the case `METHOD_VERSION` exists for, and the baseline
campaign must be run after it, not before.

##### BS-08 · What a committed frozen fixture may contain

**A (recommended): span coordinates, no quote text.** Implemented; `--with-claims` is opt-in.
Four fixtures total 178 KB. Technically: a replay that needs the text reads it from the JATS
cache the corpus digest pins, so the fixture is useless without the cache. Plainly: the
repository locates the quotes rather than republishing them.

**B: include the quote text.** Fixtures become self-contained and roughly five times larger, and
the repository then redistributes verbatim passages from open-access papers under whatever
licence each carries.

**Recommendation: A**, and if B is ever wanted it is a question for the legal sign-off the
release checklist already requires, not an engineering one.

---

---

# 7A · interface and colour

*7 decisions · frontend-ux*

**7A-01. The `adjacency` default now carries a drawing meaning.**
`aop/api.ts:60` turns a missing `adjacency` into `'adjacent'`, which NU-07 draws as a solid line,
which now asserts adjacency.
- **(a) Leave it, and document it at the line. Recommended.** *Technical:* one comment, already in the
  diff; no type change, no ripple into `AopAuthor`, `lanes.ts` or the backend. *Plain:* a relationship
  whose source said nothing about adjacency is drawn as adjacent, as it always was.
- (b) Add `'unknown'` to the `Adjacency` type and draw it as a third dash pattern. *Technical:* changes
  a type four modules read, plus the author screen, the lanes maths and the XML export. *Plain:* the
  diagram stops claiming something the record never said, at the cost of a change that crosses three
  lanes.
- (c) Refuse to draw a link with no stated adjacency and list it as incomplete. *Technical:* smallest
  code change of the three; loses edges on older records. *Plain:* the pathway shows fewer arrows and
  says why.

*My recommendation: (a) now, (b) when the AOP-Wiki adapter lands, since NA-19 is the place where the
field's absence can be settled at the source.*

**7A-02. The "lift the gaps" tour step lifts the endorsed status segment.**
No status series is the donut green it tested for, so the step has always lifted every status
segment, endorsed included. NV-03 required me to preserve that exactly.
- **(a) Leave it and say so in the tour text. Recommended.** *Technical:* no code change; NV-03 stays
  met as written. *Plain:* the status panel lights up whole during that step, which reads as "this is
  the panel about status" instead of "this is the work still missing".
- (b) Mark WPHA/WNT Endorsed as the done series for the status panel. *Technical:* one entry in the
  done test; **NV-03's acceptance clause then fails by construction**, since the lifted set changes.
  *Plain:* the step dims endorsed AOPs with the rest of the completed work, which is what the step
  seems to mean.

*My recommendation: (b) is probably what was intended, and it needs you to reopen NV-03's wording
first, because I cannot both change the set and keep it unchanged.*

**7A-03. UX-12's third clause and the three AOP surfaces.**
- **(a) Keep them `shell` with `contractVerified: false`, and reword the clause. Recommended.**
  *Technical:* what the diff does; the test asserts the two clauses that can be checked. *Plain:* the
  build-status card says three AOP screens exist but have never spoken to a server, which is true.
- (b) Set them `built` now. *Technical:* satisfies the clause; rests on P-26, which nobody has run.
  *Plain:* the card claims a check that has not happened.
- (c) Render `UnderConstruction` over them. *Technical:* satisfies the clause; hides three working
  screens covered by 55 passing tests. *Plain:* the application tells the reader that a screen they
  can use is not built.

*The same question decides `keReconciliation`, which I also left as it was.*

**7A-04. The version channel for the drawer's stale check.**
- **(a) `ETag` on `GET /admin/users/{id}`, `If-Match` on `PATCH`, 409 on mismatch. Recommended.**
  *Technical:* what the drawer sends today; a client that forgets the header sends no `If-Match` and
  is refused instead of winning the race. *Plain:* two administrators editing one account cannot
  overwrite each other silently.
- (b) A `version` integer in the body. *Technical:* one line in the drawer; a client that omits it is
  indistinguishable from one that has not read the record. *Plain:* the same protection, with a
  weaker default when something goes wrong.

**7A-05. The body of `POST /projects/request-membership`.**
The drawer sends `{project_id, note}`. Phase 2 does not quote the body.
- **(a) `{project_id, note}`. Recommended.** *Technical:* matches what the console sends. *Plain:* the
  user types the project identifier they were given and why they need it.
- (b) `{project_public_id, note}`. *Technical:* the readable PJ0001 code is what people actually have;
  the server resolves it. *Plain:* no copying of an internal identifier.

**7A-06. The order my diff and the Phase 4 diff are applied in.**
Phase 4 edits `EvaluationPanel.tsx` at lines 727 to 734 and `AopAssessment.tsx` at 116 to 118. My
UX-11 change deletes `download: 'sample.zip'` from the first of those hunks.
- **(a) Apply the Phase 4 diff first, then mine. Recommended.** *Technical:* my hunk is a deletion
  inside Phase 4's rewritten block and applies cleanly after it. *Plain:* no manual merge.
- (b) Apply mine first. *Technical:* Phase 4's hunk then fails on missing context and needs a hand
  edit. *Plain:* somebody has to fix it by hand.

---

# 7B and 7C · projects, AOP tab, authoring

*11 decisions · aop-wiki-specialist*

##### D7B-01 · Which scheme mints an authored key event or relationship id

Two identifier schemes land in the same week: NF-12 (Phase 3) mints `PK0042` /
`PR0042` with a URN and a UUID5 GUID; NA-04 (Phase 5) mints `uke:` / `uker:`
with a public form `PKU00001`. An authored entity needs exactly one.

* **(a) NA-04's `entity_ids` for authored KE/KER, NF-12 for everything else.**
  *Technical:* `mint_id` keeps its current order; the AOP layer's existing ids
  stay consistent with the authored ones. *Plain:* the identifiers people see on
  authored events match the ones already in the AOP screens.
* **(b) NF-12 for both, and NA-04's prefixes become aliases.** *Technical:* one
  scheme, one URN rule, one GUID rule, and `entity_xrefs` resolves the old form;
  more work in Phase 5's lane. *Plain:* one kind of Ponder identifier instead of
  two, at the cost of a migration.
* **(c) Leave both and decide at merge.** *Technical:* `mint_id`'s fallback
  chain survives into production. *Plain:* an entity's identifier depends on
  which lane merged first, which is the kind of thing nobody can explain a year
  later.

**Recommendation: (b).** NF-12 was built as *one* identifier scheme for every
Ponder-minted entity and already has the URN and GUID rules that NH-11's export
needs; two schemes for the same kind of object is the condition that produced
`custom:ke25--x-slug`.

##### D7B-02 · Who owns global migration 6

Phase 2's `entities_db` registers migration 6; Phase 5's report says "Migration
6 is reserved for NRL-03's build-identity columns (owner decision D-10), so the
store lane's own numbering starts at 7". Both cannot be 6.

* **(a) `entities_db` keeps 6; NRL-03 takes 15.** *Technical:* nothing in Phase
  2 or Phase 5 is renumbered; this lane stays at 14. *Plain:* the privacy and
  project tables keep the number already written into their tests.
* **(b) NRL-03 keeps 6; `entities_db` moves to 15.** *Technical:* Phase 2's
  `_GLOBAL_MIGRATION_BASE` changes by one line, but its tests assert applied
  versions. *Plain:* the earlier decision stands and the newer lane moves.
* **(c) Renumber everything from 6 in merge order.** *Technical:* every lane's
  migration test changes. *Plain:* the tidiest history, the largest merge.

**Recommendation: (a).** A migration number is only required to be unique and
monotonic; `entities_db` has the applied-version tests and NRL-03 does not yet
exist in any tree.

##### D7C-03 · How a relationship route scopes itself

`auth.ITEM_PARAMS` maps `authored_id → authored_ke`. A relationship route
carrying `authored_id` would be scoped against the wrong kind, find no row and
refuse its own author.

* **(a) Add `authored_ker_id → authored_ker`** and keep `authored_id` for key
  events (what this lane's routes assume). *Technical:* one line in
  `backend/api/auth.py`; the path templates stay explicit about which kind they
  address. *Plain:* a relationship URL and a key event URL look slightly
  different, and each is checked against the right thing.
* **(b) One parameter, with the kind read from the path segment.**
  *Technical:* `_item_projects` gains a lookup that reads `/authored/{kind}/`;
  more logic in the middleware, which is the piece that must stay obvious.
  *Plain:* tidier URLs, a less obvious security check.
* **(c) One global id space and a kind lookup in the store.** *Technical:*
  `projects_of_item` resolves the kind itself by querying `authored_entities`;
  an extra query per request. *Plain:* simplest URLs, slowest check.

**Recommendation: (a).**

##### D7B-04 · Which capability the new routes carry at merge

This tree's matrix has no `approved` tier; Phase 2 adds it.

* **(a) `signed_in` now, `approved` at merge** (what the diff does, with the
  comment saying so). *Technical:* one edit per line in
  `authored_policy.py` when Phase 2 lands. *Plain:* nothing is open that would
  not have been open anyway, and the change is a rename.
* **(b) Classify as `approved` now and merge Phase 2 first.** *Technical:* these
  routes 500 until then (an unknown capability is refused). *Plain:* the lane
  cannot be run on its own.

**Recommendation: (a).**

##### D7C-05 · Where NH-12's action list comes from

* **(a) The loaded snapshot's `<biological-action>` terms** (what this lane
  built). *Technical:* the list moves with the release; an installation with no
  snapshot loaded accepts no component at all. *Plain:* the actions on offer are
  exactly the ones AOP-Wiki will accept back.
* **(b) A pinned ontology subset through NM-02** (OD-09 A). *Technical:* the
  action vocabulary stops depending on a snapshot being loaded, and gains IRIs
  that AOP-Wiki's own list may not carry. *Plain:* components can be written
  before a snapshot is downloaded.
* **(c) A constant in Python.** *Technical:* no dependency at all. *Plain:* the
  list silently goes stale and nobody finds out until an export is rejected.

**Recommendation: (a) now, (b) when NM-02 lands**, with the snapshot as the
authority for what may be exported and the ontology as the lookup. Not (c).

##### D7B-06 · The Handbook anchors for Tables 5, 6 and 7

This repository contains no Handbook PDF and quotes no page for these three
tables. The code cites them by section (§4C, §4C, §4D) and by name. Tables 1-3
reuse the anchors already in the codebase (Annex 1 items 1-3, p.45/p.47).

* **(a) Confirm the Annex and page against the document and fix the constants**
  (`HANDBOOK_ANCHORS` in `backend/synthesis/aop_tables.py`, six strings).
  *Technical:* six string edits. *Plain:* every table on the screen cites a page
  a reviewer can open.
* **(b) Ship with section-level anchors.** *Technical:* nothing to do. *Plain:*
  a reviewer has to find the table themselves.

**Recommendation: (a).** The rubric wording in this project is reproduced
verbatim by deliberate policy; the citation should be able to carry the same
weight.

##### D7C-07 · How strict NH-04's lint should be

Five regular expressions over prose. On the fixtures they fire where they
should, but the word lists have not been validated against real KE descriptions.

* **(a) Flag-and-answer, blocking sign-off only** (what this lane built).
  *Technical:* a flag never blocks a save. *Plain:* authors can work, and the
  record cannot be signed off with an unanswered flag.
* **(b) Block the save as well.** *Technical:* `build_ke_payload` raises.
  *Plain:* nobody can store a description that mentions another event, including
  the cases where mentioning one is correct.
* **(c) Advisory only.** *Technical:* drop `assert_sign_off_allowed`. *Plain:*
  the lint becomes decoration.

**Recommendation: (a)**, with a review of the word lists against twenty real
descriptions before release.

##### D7B-08 · Which hash-route shape survives

NU-06 needed `#/aop/<id>`. NU-03 (7A lane) specifies `#/console/users/abc →
params ['users','abc']`. Two implementations of `useHashRoute` cannot both win.

* **(a) NU-03's parameter array, with `routeHref(route, ...params)`.**
  *Technical:* this lane's `parseHash` becomes `{route, params}` and
  `AopAssessmentsPanel` reads `params[0]`; the panel's test changes in one line.
  *Plain:* one router that handles every deep link the console needs.
* **(b) Keep the single identifier.** *Technical:* NU-03 has to be refused or
  reshaped. *Plain:* console deep links with two segments stay impossible.

**Recommendation: (a).** NU-03 is the general case and this lane's version is a
strict subset of it.

##### D7B-09 · When NA-17 lands

* **(a) After Phase 5 merges, as its own change.** *Technical:* avoids the
  conflict in `backend/store/db.py` that both lanes rewrite. *Plain:* one
  membership table, a week later.
* **(b) Now, in this lane.** *Technical:* a conflict in the one file Phase 5
  restructures most. *Plain:* sooner, with a merge somebody has to referee.
* **(c) Leave both tables permanently.** *Technical:* two code paths for "which
  project is this in" forever. *Plain:* the bug NA-05 was written to fix,
  waiting to recur.

**Recommendation: (a).**

##### D7C-10 · Where the from-wiki fork route lives

This lane built `POST /authored/ke|ker/from-wiki`, which closes Phase 3's D3-08.

* **(a) Keep it in `authored_routes.py`.** *Technical:* the fork creates an
  authored entity, so it sits with the rest of that entity's lifecycle.
  *Plain:* one place to look for "where did this local copy come from".
* **(b) Move it into Phase 3's lane beside `forking.py`.** *Technical:* Phase 3
  owns the fork rule; the route then owns the store call. *Plain:* the rule and
  its route in one place, the entity's lifecycle split across two.

**Recommendation: (a)**, with Phase 3 reviewing it.

##### D7B-11 · What Table 6 does with two records that disagree

* **(a) Show both values** (what this lane built). *Technical:* the cell carries
  `value` and `also`. *Plain:* the reader sees the disagreement and judges it.
* **(b) Show the first and flag the cell.** *Technical:* one value per cell.
  *Plain:* tidier table, a hidden disagreement.
* **(c) Refuse to build the row.** *Technical:* the row is dropped with a
  reason. *Plain:* a concordance table that goes blank where the evidence is
  most interesting.

**Recommendation: (a).**

---

---

# 7D and 7E · page completion and export

*7 decisions · aop-wiki-specialist*

#### OD7E-01. The old ZIP entry name is kept beside the new one, so every bundle holds the page twice

NA-22 renames the export to a proposal; the page inside the ZIP was `AOP-Wiki.htm`. I emit
`proposal.htm` and keep `AOP-Wiki.htm` as an alias for one MINOR release, per the deprecation rule
in the plan's §"Deprecated routes and fields live for one MINOR release". The alias is a second copy
of the same HTML, so a bundle carries the page twice (about 400 KB for an AOP page with inlined CSS,
since the CSS is in `AOP-Wiki_files/` and not inlined in the bundle form — the duplication is the
HTML only, roughly 60–120 KB).

- **A.** Keep both for one release *(recommended)*. Technical consequence: every ZIP is ~100 KB
  larger and the README lists two entries for one page. Plain-language consequence: a script someone
  wrote against `AOP-Wiki.htm` keeps working until the next minor release.
- **B.** Drop `AOP-Wiki.htm` now. Technical consequence: one entry, smaller bundle, and
  `test_aopwiki_bundle_has_html_and_css_assets` loses one name. Plain-language consequence: anyone
  who automated against the old name finds their script broken with no warning.
- **C.** Keep the old name only, and rename at the same time as the routes (OD7E-04). Technical
  consequence: the bundle and the route change together in one release. Plain-language consequence:
  the file is still called AOP-Wiki.htm while the menu already calls it a submission proposal, which
  is the inconsistency the Phase 4 lane flagged as D-10.

**Recommendation: A**, and schedule the drop with OD7E-04.

#### OD7E-02. `status="proposal"` sits on a child element, not on `vendor-specific`

NA-22 asks for the XML `vendor-specific` block to carry `status="proposal"`. The AOP-Wiki XSD fixes
that element's attributes to `id`, `name` and `version`; adding `status` makes the document invalid,
which I measured. The status is therefore on a `<ponder-export status="proposal">` child, inside the
`xs:any processContents="lax"` the schema gives vendors.

- **A.** Keep the status on `<ponder-export>` *(recommended)*. Technical consequence: the document
  validates, and a reader looks one level deeper for the status. Plain-language consequence: the
  export says it is a proposal and still passes AOP-Wiki's own schema check.
- **B.** Put it on `vendor-specific` anyway and drop the validation claim. Technical consequence:
  NA-12's "XSD validation passes" fails, and `test_xsd_validation_passes` has to be deleted.
  Plain-language consequence: the file announces itself as a proposal but is no longer a valid
  AOP-Wiki document, which is the worse of the two risks.
- **C.** Both: `status` on `vendor-specific` **and** the child, and validate against a local schema
  that extends the XSD. Technical consequence: a second schema to maintain, and the validation claim
  now means "valid against our extension". Plain-language consequence: the claim "it validates"
  stops meaning what a reader assumes.

**Recommendation: A.**

#### OD7E-03. The pathway figure cannot be exported until the diagram is one drawing

`AopPathway` draws relationships in SVG and key events as HTML cards. Serialising the `<svg>` gives
the arrows and no events. The serialiser is written and tested; it has nothing complete to serialise.

- **A.** Draw the key-event cards in SVG as well, inside the existing `<svg>` *(recommended)*.
  Technical consequence: a change to `AopPathway`'s layout, maybe 150 lines, and the HTML cards'
  interactivity (drag to move, the click target) has to be reimplemented on SVG elements.
  Plain-language consequence: the figure a user exports is the figure they see, and it can go in a
  paper.
- **B.** Render the figure server-side from the record, as a second drawing. Technical consequence: a
  second layout implementation that will drift from the on-screen one. Plain-language consequence: the
  exported figure and the screen slowly stop matching, and nobody notices until a reviewer does.
- **C.** Rasterise the whole pathway element in the browser with a DOM-to-canvas library.
  Technical consequence: a new front-end dependency that inlines computed styles and is a known
  source of font and cross-origin problems. Plain-language consequence: it works on the developer's
  machine and fails in some browsers, which is the hardest kind of bug to receive a report about.
- **D.** Leave the items disabled and say so. Technical consequence: none; this is what is shipped
  now. Plain-language consequence: the menu promises a figure it does not deliver, which is honest
  but unsatisfying.

**Recommendation: A**, as its own task.

#### OD7E-04. The export routes still carry the old names

NA-22 asks for the routes to be renamed to `proposal.zip` and `proposal.html` with the old names kept
as aliases. `/evaluation/{id}/aopwiki.zip`, `/evaluation/{id}/aopwiki.html` and
`/aop/{id}/aopwiki.zip` are unchanged here: `app.py` and `aop_routes.py` are contested files and two
other lanes have unmerged diffs in them. The new `/ke-eval/{id}/proposal.zip` already uses the new
name, so the two halves of the application now disagree.

- **A.** Rename all three with aliases, in one diff, in the lane that owns `app.py`
  *(recommended)*. Technical consequence: six routes instead of three, plus two route-policy entries
  per alias. Plain-language consequence: every URL says the same thing, and old links keep working.
- **B.** Rename with no aliases. Technical consequence: three routes, and any bookmark or script
  breaks. Plain-language consequence: cleanest result, worst transition.
- **C.** Leave the old names and rename `/ke-eval/{id}/proposal.zip` to `aopwiki.zip` for
  consistency. Technical consequence: one small change here. Plain-language consequence: the system
  stays consistent by making the new route carry the name NA-22 exists to retire.

**Recommendation: A.**

#### OD7E-05. Who owns the key-event evidence calls in the interface

NA-10 makes the §2I evidence calls, §2J regulatory significance and the validated/test-guideline
status `human_only`, and `PUT /ke-eval/{id}/field` is classified `assess` in the route policy. That
means a curator — who may validate evidence but not assess — cannot write them.

- **A.** Keep `assess` *(recommended)*. Technical consequence: a curator reads the key-event page and
  cannot complete it. Plain-language consequence: the person who reviews the work is not the person
  who writes the judgement, which is the separation the role split exists for.
- **B.** Classify the field write as `validate`. Technical consequence: curators can complete pages.
  Plain-language consequence: a curator can write the evidence call they are then reviewing.
- **C.** Split the route: `assess` for the drafted fields, `validate` for the evidence calls.
  Technical consequence: two routes and a per-field policy check in the middleware. Plain-language
  consequence: the most faithful to the Handbook's division of labour, and the most code.

**Recommendation: A** until a curator actually asks.

#### OD7E-06. Whether the server-side PDF engine goes in the image now

OD-16 B accepts the dependency. Nothing installs it: `pyproject.toml` is unchanged and the Dockerfile
belongs to NA-27. The code is ready — `render_pdf` uses WeasyPrint when it imports and refuses with
the libraries named when it does not.

- **A.** Add WeasyPrint and the seven apt packages when NA-27 writes the Dockerfile
  *(recommended)*. Technical consequence: +60–90 MB, seven C libraries in the image's CVE surface,
  and apt pins that need their own update cadence. Plain-language consequence: users get a PDF
  button that works, and the image needs patching more often.
- **B.** Ship print-ready HTML only. Technical consequence: no new dependency; the 503 path is what
  users meet. Plain-language consequence: every user prints through their browser, which produces a
  good PDF and a slightly worse first impression.
- **C.** Render PDF in a separate container, called over HTTP. Technical consequence: a second
  deployable, and the HTML has to travel to it. Plain-language consequence: the main image stays
  small and the deployment gets one more moving part.

**Recommendation: B for the first release, A afterwards.** The checksum requirement NA-15 actually
names is met by the print path.

#### OD7E-07. Where the drafted KE text goes in the AOP-Wiki XML

A key event's §2K references have no element of their own in the XSD beyond the free-text
`<references>`, and `build_ke_xml_document` puts the assembled list there. The drafted description
and how-measured overwrite `description` and `measurement-methodology`, which is what the round trip
needs, but it means the exported XML no longer carries what the snapshot held for those fields —
only the origin map records that.

- **A.** Keep overwriting, and rely on the origin map *(recommended)*. Technical consequence: the
  XML carries the proposal, and the `field-origins` block says which values are drafted.
  Plain-language consequence: the file is the proposal a person would submit, which is what it is for.
- **B.** Keep the snapshot values and put the drafts in `vendor-specific` only. Technical
  consequence: the AOP-Wiki-shaped half of the document is a copy of the snapshot. Plain-language
  consequence: a submitter has to transcribe the draft by hand out of a vendor block.
- **C.** Emit both: the snapshot value in the element and the draft beside it in a
  `<ponder-draft>` child. Technical consequence: a larger document and a second place to read.
  Plain-language consequence: nothing is lost, and the reader has to decide which to use every time.

**Recommendation: A.**

---

---

# 7F, 7G and 7H · catalogue, vocabulary, FAIR

*12 decisions · data-steward*

##### OD7F-01. `catalogue_assay` and `catalogue_observation`: views or tables

**A. Keep them as views over `catalogue_method` and `method_ke_link`** (what is
built).
*Technical:* one storage location per fact; an EMOD-named export selects from
the view; a column added to the table reaches the view through
`CREATE OR REPLACE`. No join cost, because a view over one table is a rename.
*Plain:* there is one row for a method, and "the assay" is that same row read
under the names EMOD uses.

**B. Build `catalogue_assay` and `catalogue_observation` as real tables**, with
`catalogue_method` holding only what Ponder adds.
*Technical:* a normalised shape closer to EMOD's own, at the cost of a join on
every read and of two writers for one fact; Phase 5's `store.add_method` and
`methods_for_ke` would both have to change.
*Plain:* the database would look more like the OECD's model and less like
Ponder's, and every read of a method would touch two tables.

**Recommendation: A.** The plan's own instruction is that the catalogue is
Ponder's own (OD-12 B). EMOD is the vocabulary an export speaks, and a rename at
the export boundary is the cheapest way to speak it correctly. B becomes right
the day Ponder stores assays that no Ponder method row corresponds to.

##### OD7F-02. What EMOD stands for

**A. Evidence Model** (the published schema's own description).
**B. Effect Model Description** (what Phase 5's `backend/sources/emod.py`
docstring says).
*Technical:* one line in a docstring, and the name used in every export comment
and report.
*Plain:* the two lanes have written different expansions of the same acronym in
the same codebase, and a reader will meet both.
**Recommendation: A**, with a note in `emod.py` that the acronym has been
expanded both ways in the literature. The schema is the authority.

##### OD7F-03. How many Methods2AOP study types

**A. Four** (`in vitro`, `in vivo`, `in chemico`, `in silico`), which is what the
pinned record uses (what is built).
**B. Six**, which is what the plan's ontology table says ("a local SKOS
vocabulary for the six Methods2AOP study types").
*Technical:* `m2a_study_type` is a closed scheme; a value outside it raises, so
seeding a fifth or sixth type would fail until the scheme grows.
*Plain:* the plan says six and the published table shows four; two are either
missing from the record or were counted differently.
**Recommendation: A until the owner names the other two.** A closed vocabulary
with invented members is worse than a short one.

##### OD7F-04. Which CAMERA

**A. Name it**, and NM-09's reference pass is completed in one sitting.
**B. Drop it from the plan** as unidentifiable.
*Technical:* NM-09 is P3 and v2; nothing depends on it.
*Plain:* the plan asks for "CAMERA and OHT references" and no reachable source
says what CAMERA is in this context.
**Recommendation: A.** One sentence from the owner is the whole cost.

##### OD7G-01. The `backend/sources/__init__.py` collision

**A. Merge both re-export blocks** (what this lane did locally): Phase 3's
identifier and provenance exports, plus Phase 5's `KnowledgeSource` registry
exports.
**B. Keep Phase 5's and move Phase 3's exports to a sibling module.**
*Technical:* whichever lane merges second silently overwrites the other's
`__init__`, and the failure is an ImportError in a third lane's code.
*Plain:* two lanes created the same file without knowing about each other.
**Recommendation: A.** Both sets of names are already imported by their own
lane's tests, and a merged file breaks nothing.

##### OD7G-02. Where the ontology prefix table lives

**A. Extend Phase 5's `backend/ontology/curies.PREFIX_BASES`** (what is built):
ten prefixes added for 7G's fields.
**B. A second table for 7G's prefixes.**
*Technical:* one table means one answer to "what does this CURIE expand to", and
NO-09's validator and NO-03's component loader share it.
*Plain:* two tables could expand the same prefix two ways.
**Recommendation: A.** B has no advantage this lane could find.

##### OD7G-03. A SHACL engine and an RO-Crate validator as dependencies

**A. No new dependency** (what is built): the shapes are emitted as Turtle and
validated by Ponder's own subset checker; the crate is checked against the 1.1
minimum.
*Technical:* no `rdflib`, no `pyshacl`, no crate library; the checker covers six
SHACL constraints and the crate's required entities, and an export that passes
it has NOT passed a reference implementation.
*Plain:* Ponder checks its own exports with its own rules, which are a subset of
the standard's.

**B. Add `pyshacl` (with `rdflib`) and `rocrate`.**
*Technical:* real validation, at the cost of two substantial dependencies, one
of which pulls a parser stack; the Turtle the generator already emits would be
run unchanged.
*Plain:* an outside tool would check the exports, and the answer would be the
one a reviewer gets.

**C. B, but as an optional extra** installed only in CI.
*Technical:* the suite skips the engine tests when the extra is absent, and CI
runs them; the subset checker stays as the always-on check.
*Plain:* contributors do not pay for it; the project still gets the real answer
before a release.

**Recommendation: C.** The subset checker is enough to catch what Ponder's own
writers get wrong; a reference engine is what a reviewer will ask for before a
public release, and CI is where that question gets answered.

##### OD7G-04. The AOPWikiRDF licence disagreement

**A. Record both and use the stricter** (what is built): CC BY-SA 4.0 from the
VoID descriptor, with the Zenodo field's CC BY 4.0 noted in `licence_source`.
**B. Ask the upstream project to reconcile them**, and record the answer.
*Technical:* a BY-SA input makes a derivative export BY-SA (NF-08 enforces it);
a BY input would not.
*Plain:* two places in the same release state different licences, and which one
holds changes what Ponder may publish.
**Recommendation: A now, B before a public release.** The stricter reading costs
nothing today.

##### OD7G-05. Whether `aop_ke_ec.tsv` is committed

**A. Commit it** (3,379 rows, 899 key events), so NO-03's census tests and
NO-04's dedup report run on a clean checkout.
**B. Leave it out** and keep both skipped.
*Technical:* two Phase 5 tests already skip without it, and NO-04 has no real
data to run on at all; the file is a derivative of AOP-Wiki content and carries
the BY-SA obligations NF-08 implements.
*Plain:* without the file, "how many key events are duplicates" cannot be
answered by anyone who clones the repository.
**Recommendation: A**, with the attribution block NF-08 generates committed
beside it. Phase 5 raised this and it is still open.

##### OD7G-06. Whether an obsolete-term re-annotation can ever be automatic

**A. Never** (what is built): the report lists, a curator decides, and
`reannotate` refuses without a named curator and without a replacement.
**B. Automatic where the release names exactly one replacement**, with the
change recorded as a curation event attributed to the release.
*Technical:* B removes a queue that will grow with every ontology update; it
also rewrites an annotation a person made, which is the thing NM-02's design
note says Ponder does not do.
*Plain:* the ontology sometimes says "this term is now that one"; should Ponder
follow it on its own.
**Recommendation: A.** The queue is the cost of the annotations staying true to
what was asserted.

##### OD7H-01. Whether `KnowledgeSource` grows an optional capability

**A. Keep three lookups** (what is built). The EMOD stub carries
`assays_for_event` outside the protocol, and a caller that wants it must know
which source it is talking to.
**B. Add an optional capability**, with `supports()` or a mixin, so a source can
offer structured assays.
*Technical:* A keeps every source implementing the same four methods; B lets the
catalogue read structured assays from a 3.0 source without a cast, at the cost
of a capability check at every call site.
*Plain:* a future AOP-KB knows more about assays than the wiki does, and the
protocol has nowhere to put it.
**Recommendation: A for this release.** OD-12 closed federation; B is the first
thing to revisit if it reopens.

##### OD7H-02. Where the EMOD stub lives after this release

**A. Keep it in `backend/sources/`** (what is built), registered as `emod3-stub`
and selectable by `PONDER_SOURCE`.
**B. Move it under `tests/`**, so it cannot be selected in production.
*Technical:* A lets the contract suite use the registry, and lets an operator
run the whole application against a fixture; B removes any chance of a stub
being selected by a typo in an environment variable.
*Plain:* should a fake data source be installable in a running instance.
**Recommendation: B before a public release, A until then.** The identity it
returns says "stub" and the tests assert it, so the risk today is a confusing
run and not a false record.

---

---

# Carried forward from earlier rounds

### R-01 · Where the agreement qualifier is published

The reproducibility lane stores an agreement figure per axis. Two of its five open judgements are
now answered inside Phase 6 (the floor is `BS-01`, the three-axis vote is `BS-03`). This one is not.

- **(a) Publish the qualifier on every rated axis, always. Recommended.** *Technical:* one field per
  axis in the record, the API payload and the report. *Plain:* every rating says how steady it was,
  so a reader is never left guessing which numbers to trust.
- (b) Publish it only when the anchoring axis splits. *Technical:* a conditional in the renderer.
  *Plain:* less noise on a page, and the reader cannot tell a quiet rating from an unmeasured one.

### R-02 · The size of the measurement fixture

- **(a) K = 20 KERs, n = 5 replicates, as NL-64 specifies. Recommended.** *Technical:* 100 runs per
  arm, half-width about 0.10, detects a shift of about 0.15 and not 0.05. *Plain:* enough to catch a
  big change in reliability, not enough to catch a small one.
- (b) K = 15, the floor. *Technical:* cheaper; the interval widens and the detectable shift grows.
  *Plain:* a quicker answer you can rely on less.
- (c) More than 20 KERs. *Technical:* the cost scales with K, and K drives the precision far more
  than n does. *Plain:* the only honest way to detect a small change, and it costs proportionally.

### R-03 · Whether `KER302_r101` stays in `test_runs/` labelled as a replicate

It is not one: different prompt bundle, caps, appraiser model and fingerprint schema, 571 statements
against 147 to 158, and a retrieved corpus overlapping the others at Jaccard 0.26.

- **(a) Keep it, renamed so it is not read as a replicate. Recommended.** *Technical:* a filename and
  a note; no code change. *Plain:* the record survives and stops corrupting any count taken over the
  directory.
- (b) Delete it. *Technical:* removes the only run carrying a fixed-evidence k = 3 vote. *Plain:*
  tidier, and you lose the one example of the thing Phase 6 is about to measure.
- (c) Leave it exactly as it is. *Technical:* every future count over `test_runs/` must special-case
  it. *Plain:* the trap stays set for whoever looks next.

### OD-57 · How far to take study-quality appraisal

Raised by the toxicologist lane, which recommends adopting no instrument as a score.

- **(a) Remove the constant tier and declare that no appraisal was performed (NH-27, NH-28).
  Recommended.** *Technical:* the export stops carrying `tier="3"`; the evidence-collection narrative
  names the instruments considered and why none applies. *Plain:* Ponder stops implying a quality
  grade it never computed, and says so in the open.
- (b) Also build the computed per-paper evidence reporting record (NH-29). *Technical:* eleven items
  per paper from fields already extracted, no roll-up, no LLM call. *Plain:* a reader sees what each
  paper did and did not report, without a score pretending to summarise it.
- (c) Adopt a published instrument as a score. *Technical:* SciRAP is the only candidate that fits,
  and it refuses an aggregate; Klimisch and ToxRTool would return a near-constant on this corpus.
  *Plain:* a number that looks authoritative and would not be.

A second half of the same question: **may any appraisal ever reach a rating prompt?** The lane's
recommendation is no.

---

# With counsel and the Data Protection Officer

These are not engineering choices and no agent can settle them. They are listed so the register is
complete; the full text, with options and a plain-language note for each, is in
`docs/licensing_decisions_2026-12-10.md` and its PDF, which is the document built for your meetings.

| Group | Entries | What it covers |
|---|---|---|
| A | A1 to A5 | The code licence, the contribution position, the OCI label |
| B | B1 to B7 | Reproduced third-party content: the OECD Handbook wording, AOP-Wiki data, the XSD, Europe PMC spans, the embedding weights |
| C | C1 to C6 | Content Ponder produces: bank statements, validations, authored entities, forked entities, exports, model output |
| D | D1 to D5 | Dependencies, including the one package with no licence metadata and the proprietary CUDA packages |
| E | E1 to E6 | Personal data, for the DPO: accounts, ORCID iDs, audit trail, retention, the bank-sharing clause |
| F | F1 to F4 | The name, repository identity files, funder conditions, a citation and a persistent identifier |

Four decisions from the original plan sit with the same people: **OD-07** the code licence, **OD-24**
the operating entity, **OD-25** the licence for user contributions, **OD-31** registry visibility.

**The two heaviest**, in the lanes' own judgement: whether the OECD's terms permit the verbatim
Handbook rubric that Ponder holds in source, sends in prompts and prints in reports; and whether CC
BY-SA's share-alike reaches Ponder's curated rows, which decides whether CC BY 4.0 is even available
for user contributions.
