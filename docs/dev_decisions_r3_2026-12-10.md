# Ponder decision register, round 3

Raised by the four phase lanes on 2026-12-10, after Phases 2, 3, 4 and 5 were developed. Each lane
wrote its own decisions, with options and a recommendation; they are reproduced here unedited so
nothing is lost in summary, grouped by the lane that raised them.

**42 decisions.** Answer by identifier, for example `OD-P2-01: A, D3-02: B`.

| Lane | Identifiers | Count |
|---|---|---|
| Phase 2, security and identity | `OD-P2-01` to `OD-P2-09` | 9 |
| Phase 3, traceability and identity | `D3-01` to `D3-10` | 10 |
| Phase 4, withdraw what is not true | `D-1` to `D-11` | 11 |
| Phase 5, deployable and foundations | `OD5-01` to `OD5-12` | 12 |

## The ones that block other work

| ID | In one line | Why it blocks |
|---|---|---|
| `OD-P2-01` | May a development install invent its own key-encryption key at `~/.config/ponder/kek`? | Without an answer no development instance starts once NS-06 lands |
| `OD-P2-05` | Does `GET /statements` ship before the identifier scheme NF-12? | A custom KER id is built from its key event titles, so the bank can leak them |
| `D3-01` | Merge the two confidence enums as the plan asks, or keep them separate with the crosswalk? | `evaluation.py` states their orthogonality as an invariant, so the plan and the code disagree |
| `D3-02` | `license = "NOASSERTION"` is not an SPDX identifier | Strict `CITATION.cff` validators reject the field, so NF-01a cannot be clean either way |
| `D3-06`, `D-4` | Six files still declare `0.2.0`, and `requires-python` still reads `>=3.11` | Contradicts your answers on OD-27 and OD-19; no lane owns the bump |
| `D-2` | How many providers may the current-facing documents name? | Your Anthropic-only instruction contradicts plan NA-29, whose test assumes three |
| `D-6` | The Terms of Service cannot be published until the operating entity is known | Depends on OD-24, which is with counsel |
| `OD5-03` | The exact `duckdb` pin | `pyproject` says `>=0.10`, a range that includes a version measured to segfault |
| `OD5-06` | Four assumptions the methods catalogue writes into the NF-12 contract | Phase 3 and Phase 5 must agree or the identifiers diverge |
| `OD5-09` | Which ontology subsets are pinned, and where the files live | The layer works; the content does not exist yet |

Two pairs need answering together, because the lanes reached them from opposite sides: `OD-P2-05`
with `D3-08` on who mints a fork's identifier, and `OD5-06` with `D3-01` on what the catalogue and
the models each assume.

---

## Phase 2 · security and identity

*9 decisions, as written by the lane.*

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

## Phase 3 · traceability and identity

*10 decisions, as written by the lane.*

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

## Phase 4 · withdraw what is not true

*11 decisions, as written by the lane.*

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

## Phase 5 · deployable and foundations

*12 decisions, as written by the lane.*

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
