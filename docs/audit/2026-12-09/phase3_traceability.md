# Phase 3, Traceability and third-party identity

aop-wiki-specialist, 2026-12-10. Source tree: Ponder at `c74c6b7` plus the two approved Phase 1
patches. Everything below was written and run in my own working copy. Nothing was written to
`/home/ladeira/ponder_dev/ponder`, nothing was committed there, and `host.save_to_folder` was not
called. The "may write" licence in my agent definition is treated as withdrawn.

## Declarations, before anything else

- **Subsampling:** none. Every task in Phase 3 was addressed, and every acceptance test named in the
  tracker was written and run.
- **Substitution:** the wiki-derived fixture is the repository's own `tests/fixtures/aop/two_ker_aop.xml`,
  loaded through `AopWikiSnapshot` with a `.meta.json` sidecar the test writes, carrying release
  `2026-10-01` and retrieval date `2026-10-26`. The real 2026-10-01 quarterly export is not in the
  repository, so the release date and retrieval time in the acceptance tests are fixture values. The
  code path under them is the production one, file to renderer.
- **Not exercised:** no LLM call of any kind. `.env` is masked to `/dev/null`, so no provider key
  exists and nothing in this phase was checked against a live model. Nothing in Phase 3 needs one.
- **Reduced scope, declared:** NO-01's literal lint runs over the packages this phase owns, not over
  all of `backend/` and `frontend/src`. The measured full-scope figure is in the NO-01 section and in
  decision D3-05.
- **Files touched outside my named ownership:** two, four lines in total,
  `backend/agent/aop_orchestrator.py` and `backend/assessment/bio_levels.py`. Both are quoted in a
  section of their own so they can be applied or dropped separately.
- **`backend/api/app.py`:** not touched. Two changes it needs are quoted as a separate block and were
  NOT applied, so they are unverified by the suite.

## Verdict

**Passed its acceptance test.** NA-20, NA-21, NH-22, NF-01 (as revised by NF-01a), NA-23, NF-02,
NO-02, plus the two items carried into this phase, NF-12 and NH-11. 85 new tests, all green, and the
suite after my changes is **984 passed, 22 skipped, 0 failed** against the measured baseline of
899 passed, 21 skipped. The extra skip is the NOTICE cross-check in NF-02, which skips because no
NOTICE file exists (decision D3-03).

**Failed its acceptance test.** Nothing failed. One acceptance clause was met in part: NO-01's second
clause, "a test fails if a status or level string literal appears in `backend/` or `frontend/src`
outside the generated modules", is enforced over `backend/sources`, `backend/vocab`,
`source_labels.py` and `policy_text.py` only. Over the whole tree the lint finds 197 occurrences in
25 backend files and 219 in 28 front-end files, all in modules other phases own.

**Not exercised.** The docs page and the catalogue surfaces of NA-21 (both inside `app.py`), the
registration of a loaded snapshot into the `snapshot_releases` table at server start (also `app.py`),
any front-end consumption of the generated TypeScript vocabulary, and anything requiring a provider
key.

**The owner must decide.** Ten items, D3-01 to D3-10 below. The ones that block other work are
D3-01 (whether the two confidence enums are merged or stay mapped, because the plan asks for a merge
the code's own invariant forbids), D3-02 (`license: NOASSERTION` is not an SPDX identifier, so strict
CITATION.cff validators will reject the file), and D3-06 (the version is carried in five places and
the Python floor in `pyproject.toml` is still 3.11).

## What I ran, and what I only read

**Ran.**
- The full suite three times: once on the untouched tree with the two Phase 1 patches applied
  (899 passed, 21 skipped, matching the lead's measurement), once mid-way, and once at the end
  (984 passed, 22 skipped). Command: `TMPDIR=/tmp PYTHONPATH=$PWD python -m pytest -q -p no:cacheprovider`,
  conda env `ponder-test`, about 120 s per run.
- Each new test file on its own, named in the task sections below.
- `python -m backend.vocab.generate`, which wrote the three generated artefacts.
- The full-tree vocabulary-literal count quoted above, as a script over `backend/**/*.py` and
  `frontend/src/**/*.ts*`.

**Read, and not run.** `backend/api/app.py` (the snapshot load path at lines 111 to 121 and the
rendered meta row at line 2462), `backend/api/settings_mgr.py` (the `.meta.json` sidecar writer and
`snapshot_release_label`), `backend/store/db.py` and the three id modules under `backend/store/`,
the plan's Phase 3 section and its section 3 and section 7, and the two agent definitions.

One note on a claim I did not test: the Sustainability Plan citations in the plan's section 3 are
marked unverified by the coordinator, and I did not verify them either. Everything I built to those
principles is built to the plan's wording of them, not to the Plan.

---

# Task by task

## NA-20, P0. `SourceRef` on every derived record; `snapshot_releases` table

> *Done when:* a new record carries every field, a legacy record renders the "not recorded" sentence,
> and exporting a stub-based record is refused.

**Met. `tests/unit/test_source_ref.py`, 10 tests, all passing.**

What was built:

- `backend/sources/source_ref.py` holds `SourceRef` with the five fields the tracker names (source,
  release date, sha256, platform version, retrieval time), plus the source URL, the `derived_from`
  identifier a fork needs, and two status blocks that stay separate: `WikiStatus`, quoted as
  ingested, and `PonderStatus`, which is local quality control.
- `AopWikiSnapshot` now computes the **full** sha256 and keeps `version` as its first 12 characters,
  so every existing row and renderer that quotes the 12-character content id keeps working while the
  provenance block carries a digest that can actually verify a file. The snapshot reads its own
  `.meta.json` sidecar, so the release date and retrieval time come from the file the downloader
  wrote and not from the API layer.
- `fetch_ker`, `fetch_ke` and the AOP parser attach a ref; the live JSON feed attaches one naming
  itself as the source with no release and no checksum; the two stub builders attach a stub ref.
- `source_ref` fields were added to `KeyEventStructure`, `KERStructure`, `AopStructure`,
  `AopKerLink`, `AopEvaluationRecord` and `EvaluationRecord`. A key event inside an AOP carries its
  provenance on its `structure`, which is the single place its title and description already live.
- `backend/sources/snapshot_releases.py` holds the table: DDL, an idempotent `register`, a `lookup`
  that resolves the checksum a record quotes, and `known_releases`. Rows are keyed on the sha256,
  because the digest is the identity of a snapshot file.

Evidence, clause by clause:

1. *A new record carries every field.* `test_a_record_read_from_a_snapshot_carries_all_five_fields`
   loops over the five field names, asserts each is non-empty on a structure read from the fixture
   snapshot, and asserts the digest is 64 characters, not the 12-character id.
   `test_key_events_and_the_aop_carry_the_same_block` does the same for the key events and the AOP.
2. *A legacy record renders the sentence.* `test_a_legacy_record_renders_the_not_recorded_sentence`
   and `test_a_record_with_no_block_at_all_renders_the_same_sentence` assert the exact string
   `snapshot checksum not recorded` in the rendered label, for a ref built by `SourceRef.legacy()`
   and for a record whose `source_ref` is `None`.
3. *Exporting a stub-based record is refused.* `build_ker_xml` and `build_aop_xml` call `_refuse_stub`
   before building anything; a stub raises `StubNotExportable`. Three tests cover it: a stub ref, a
   legacy row that carries no ref but still has the old `aop_wiki_snapshot_version == "stub"` marker,
   and an AOP one of whose key events is a stub.

The table has its own test: register once, register again and get `False`, look up by digest, and
read back the entity counts the snapshot reported.

## NA-21, P0. Source and status labels on every surface

> *Done when:* every renderer's output for a wiki-derived fixture contains the source, release date,
> checksum prefix and both statuses; a block mixing wiki text and Ponder text shows both labels; no
> ingested string renders without a label.

**Met for the eight record renderers and the AOP API payload. `tests/unit/test_source_labels.py`,
11 tests, all passing.**

`backend/synthesis/source_labels.py` builds the label text once and offers it in four shapes:
`label_text`, `label_md`, `label_html` (which also writes the facts as `data-` attributes so a reader's
tooling does not have to parse the sentence), and `label_attrs` for XML and JSON payloads.
`block_label` is the mixed-source form: one line per distinct source, each naming what it covers.

The renderers now consume it:

| Surface | Where the label appears |
|---|---|
| Markdown KER report | record header, both key events, the AOP-Wiki relationship description, every topic block (mixed) |
| HTML KER page | inside `.section-content` of every section, so a copied section carries its provenance |
| KER ZIP bundle | the same HTML |
| KER XML | `<source-ref>` elements in `vendor-specific`, with attributes and the rendered sentence |
| HTML AOP page | the draft note and every section |
| Markdown AOP report | the record header, the key-events table, the relationships table, the section 4 block |
| AOP XML | `<source-ref>` for the AOP and one per key event |
| AOP ZIP bundle | the HTML, the Markdown report and the XML it contains |
| AOP API payload | `source_label` and `key_event_source_labels` in `api_payload()` |

Evidence, clause by clause:

1. *The four facts in every renderer.* Two parametric tests walk the four KER surfaces and the six
   AOP surfaces, asserting the source name, the release date `2026-10-01`, the first 12 characters of
   the fixture's real sha256, the string `wiki status` and the string `Ponder status` in each.
2. *The two statuses never merged.* Asserted positively in `test_the_two_statuses_are_never_merged_into_one_string`,
   and structurally in NA-20's `test_the_wiki_and_ponder_statuses_are_two_fields_and_stay_two`.
3. *A mixed block shows both labels.* `block_label` prefixes the mixed case with a fixed note; the
   test reads the KER description section out of the rendered HTML and asserts both labels are inside
   that one section.
4. *No ingested string renders without a label.* Enforced per surface: for the HTML page the test
   splits the document at `<section` and asserts the label class is present in every section that
   contains an ingested string; for the Markdown report it asserts a source line within 600 characters
   of each ingested string. This is the clause where "every" is bounded by what a test can see; a
   string rendered outside a section would not be caught.

One wording decision inside the label: a Ponder-authored block does not print "snapshot checksum not
recorded", because it has no source file and the sentence would read as a gap in provenance where
there is nothing to record. The sentence is reserved for wiki-derived content whose checksum is
missing, which is what NA-20 asks for.

## NH-22, P0. Fixed independence statement

> *Done when:* a grep test finds the constant in every renderer. A rendered-output test finds
> "endorsed", "reviewed", "approved" and "validated" only inside quoted AOP-Wiki values or qualified
> with "in Ponder".

**Met. `tests/unit/test_independence_statement.py`, 13 tests, all passing.**

`backend/synthesis/policy_text.py` holds `INDEPENDENCE_STATEMENT` verbatim as the plan writes it, the
companion `EXPORT_IS_A_PROPOSAL` sentence for section 3.5, and the scanner
`unqualified_authority_words`. The scanner admits an occurrence when it is negated, when "in Ponder"
follows within 24 characters, or when it sits inside a value the caller passes as a quoted AOP-Wiki
string. The negation case is required by NA-23, whose mandated sentence is "AI-drafted, not expert
reviewed".

Evidence:

1. *The constant in every renderer.* A parametric grep over `report.py`, `aopwiki_page.py`,
   `aop_page.py` and `xml_builder.py` asserts each imports `INDEPENDENCE_STATEMENT` and that none of
   them re-types the sentence, which would let one copy drift.
2. *The rendered surfaces carry it.* Two tests render the four KER surfaces and the three AOP
   surfaces and assert the statement, in plain or HTML-escaped form, is in each.
3. *The authority words.* One parametric test per word over five rendered outputs, passing the
   fixture's quoted AOP-Wiki status values as the allowed set.

The scan skips `<style>` and `<script>` blocks. The AOP-Wiki pages inline bootstrap, whose
form-validation classes contain `was-validated`; that is third-party CSS and not a claim about the
content. This exclusion is a test-side decision and is stated in the test's own docstring.

The scan found one real violation in the existing Markdown report: the disclaimer read "must not be
submitted to the AOP-Wiki or any regulatory body as a validated KER assessment". The prohibition is
correct in meaning, and the word stood far enough from its negation that no reasonable scanner would
pair them. I reworded it to "as an authoritative KER assessment", which is the same prohibition
without the word.

## NF-01 and NF-01a, P0. Repository identity files

> *Done when:* a test parses `CITATION.cff` and `codemeta.json` and checks that both agree with
> `pyproject.toml` on name, version and licence.

**Met, as revised by NF-01a. `tests/unit/test_identity_files.py`, 7 tests, all passing.**

Added `CITATION.cff`, `codemeta.json`, and `license = "NOASSERTION"` in the `[project]` table of
`pyproject.toml`, with a comment saying why that value and not a licence. No `LICENSE` file was
added, and a test asserts none of `LICENSE`, `LICENSE.txt`, `LICENSE.md` or `COPYING` exists. Both
identity files state the independent-tool scope (OD-07) in their abstract and description, and a test
checks that against the first clause of the NH-22 constant.

The licence test compares the three files **against each other**, never against a fixed string, so it
keeps working whatever the licence becomes and fails the day one of the three is changed alone. A
fourth test extends the same discipline to the two copies of the version that live in code,
`backend/version.py` and `backend/app_info.py`.

`pyyaml` was added to the dev extras, because the test parses the CFF file. It is already installed
in `ponder-test`; the declaration makes that explicit. See D3-02 on the licence value and the CFF
schema, and D3-06 on the five places the version lives.

## NF-12, carried in. One identifier scheme for every Ponder-minted entity

**Met. `tests/unit/test_ponder_identifiers.py`, 14 tests, all passing.**

The shape, in `backend/sources/identifiers.py`:

```
P K 0042        local id, what a person quotes
│ │ └── body: an allocated sequence, or digits derived from an immutable key
│ └──── kind letter
└────── minted by Ponder
```

with `urn:ponder:<kind>:<local id>` for exports and a `uuid5` GUID over that URN for AOP-Wiki XML,
which is what NH-11 needs. Kinds: statement `S`, evaluation `E`, project `J`, key event `K`,
relationship `R`, AOP `A`, method row `M`.

Three properties make it an identity and not decoration, and each has a test:

1. **It already fits what the codebase mints.** The first test builds a statement code, an evaluation
   code and a project code with the existing `backend/store/` functions and parses all three under
   the scheme. Nothing in `backend/store/` was edited.
2. **Allocation never re-issues.** New kinds allocate through the same `statement_id_seq` single
   statement `project_ids` uses, one row per prefix. The test allocates five key events and one
   relationship and asserts the sequences are independent.
3. **A fork's id says nothing about its parent.** The link lives in `SourceRef.derived_from`, which
   can be read and corrected; an id that encoded the parent could not be, and would break when
   AOP-Wiki renumbers.

A bank statement keeps its `PS…` code: the Evidence bank is a place a statement is visible from, not
a second kind of thing. `set_instance_namespace` scopes minted GUIDs to a deployment, so two
instances that both allocate `PK0042` do not export the same GUID.

## NH-11, carried in (OD-14). Editing an AOP-Wiki entity forks it

> *Done when:* the ingested structure stays byte-identical.

**Met. `tests/unit/test_fork_on_edit.py`, 6 tests, all passing.**

`backend/sources/forking.py` deep-copies the structure, then re-identifies the copy: a new GUID from
the NF-12 scheme, `aop_wiki_id` cleared, `source = "Other"` (a member of the XSD's `source`
enumeration, checked against `schema/aop-wiki.xsd`), `source_internal_id` set to the local id, `uri`
set to the URN, and a `SourceRef` that keeps the snapshot it was forked from while naming itself a
fork of `<wiki id>`.

The acceptance test serialises the ingested key event, forks it, edits the fork's title and
description, and asserts the original's JSON is byte-identical and that re-reading the snapshot gives
the same bytes. The vendor note reads exactly `proposed revision of Event 100 (snapshot 2026-10-01)`
for a key event and `proposed revision of Relationship 1688 (snapshot 2026-10-01)` for a
relationship, and a further test asserts it travels into the XML export as the `proposed-revision`
attribute beside `derived-from="100"`.

A fork of a structure that carries no provenance block still says what it proposes, and says the
snapshot was not recorded instead of inventing one.

What is NOT built here: the API route that calls this on an edit, and the allocation of the local id
at that point. Both live in `app.py` and the store. See D3-08.

## NA-23, P1. Ponder sign-off record for AI-drafted fields

> *Done when:* an unsigned field shows "AI-drafted, not expert reviewed", and editing after sign-off
> resets the status.

**Met. `tests/unit/test_ponder_signoff.py`, 8 tests, all passing.**

`PonderStatus` carries `drafted_by`, a 16-character `draft_hash` of the text, and
`approved_in_ponder_by` with its timestamp. `TopicResult` gained an optional `ponder_status`, so the
sign-off is per field and not per record, and the HTML KER page reads it per topic.

Both clauses are tested directly, and two more properties with them: re-saving unchanged text does
not drop a sign-off, and the rendered sign-off label passes the NH-22 scanner, which is what keeps a
local sign-off from reading as review or approval.

## NF-02, P1. Sources register `docs/SOURCES.yaml`

> *Done when:* a test fails on any entry missing a version, licence, access date or checksum where
> applicable, and fails on a name in `NOTICE` that is absent from the register.

**Met for the first clause; the second is written and skips. `tests/unit/test_sources_register.py`,
7 passed, 1 skipped.**

`docs/SOURCES.yaml` holds all 19 sources from section 7 of the plan, each with an identifier, a
version, a licence, an access date, what it is used for, and a verification level where `summary` is
its own value, because a citation drawn from a summary of a document is not a citation of the
document. `backend/sources/register.py` reads it and reports incomplete entries.

Five entries declare that a checksum applies. One, the vendored XSD, now carries its real digest,
which I computed from the file and which a test re-computes. The other four are not pinned yet: the
Handbook PDF is the owner's copy and is not committed, and three sources have not been fetched. A
blank checksum reads the same as "none applies", so those four carry `checksum_pending` with the
reason and the task that will pin them, and a test asserts every pending entry gives a reason and
that a file committed in this repository is never pending.

The NOTICE clause is written and skips with its reason, because no NOTICE file exists. See D3-03.

## NO-01, P1. One vocabulary module and generator

> *Done when:* a test fails if a status or level string literal appears in `backend/` or
> `frontend/src` outside the generated modules, and fails if generated files are stale.

**Second clause met in full; first clause met over the packages this phase owns.
`tests/unit/test_vocabulary.py`, 9 tests, all passing.**

`backend/vocab/terms.py` states twelve vocabularies once, in a SKOS-shaped structure: a scheme with a
source and a closed flag, and concepts carrying a notation, a label and a definition. The twelve
cover the nine the plan names (confidence, review status, run state, origin, adjacency, role, level,
polarity, study type) plus evidence confidence, relationship detail level and level origin.
`backend/vocab/generate.py` emits the Python enums, the TypeScript types and the prompt enum lists;
the three generated files are committed under `backend/vocab/generated/`.

- *Stale generated files.* `test_the_generated_files_are_not_stale` regenerates in memory and
  compares; `test_a_term_added_to_the_data_makes_the_committed_files_stale` patches a term in and
  asserts the check turns red, so the check is known to be able to fail.
- *The literal lint.* It runs over `backend/sources`, `backend/vocab`, `source_labels.py` and
  `policy_text.py`. Over the whole tree the same pattern finds **197 occurrences in 25 files under
  `backend/`** and **219 in 28 files under `frontend/src`**, nearly all in `backend/api`,
  `backend/assessment` and the front end. Migrating them is a cross-phase change and is D3-05.

The TypeScript file is emitted beside the Python one, under `backend/vocab/generated/`, because
`frontend/` is not mine. Moving it to `frontend/src/generated/` is one line in `generate.py`.

## NO-02, P1. Merge the duplicated vocabularies

> *Done when:* a test asserts the level vocabulary equals the XSD enumeration exactly, in order.

**Met, with one documented disagreement with the plan.**

- *The level scheme.* `bio_levels.LEVEL_LADDER` was a literal tuple duplicating
  `BiologicalOrganizationLevel`, so one closed XSD vocabulary had two editable copies. It now derives
  from `backend.vocab.terms`. The acceptance test parses `schema/aop-wiki.xsd` itself and asserts the
  vocabulary equals `biological-organization-level-type` exactly and in order; a second test asserts
  the ladder, the enum and the vocabulary are the same list. This is the one-line change in
  `backend/assessment/bio_levels.py`, which is outside my named ownership and is quoted separately.
- *The two confidence enums.* The plan asks for a merge "with a documented mapping". I built the
  documented mapping, `CONFIDENCE_CROSSWALK`, and did not merge the enums, because
  `EvidenceConfidence` describes the evidence base behind a call and `ConfidenceLevel` is the
  Handbook rating of the call, and `evaluation.py` states that orthogonality as an invariant in its
  own docstring. Merging them would make "the evidence is insufficient" indistinguishable from "the
  call is Not Specified", and those are different findings. The test states the relation exactly:
  the two schemes share High, Moderate and Low, the rating adds Not Specified, the evidence axis adds
  Insufficient. This is a disagreement with the plan's wording, not an oversight. D3-01.
- *The spelling.* Not settled. `backend/` has 18 occurrences of "organization" against 5 of
  "organisation", and `frontend/src` has 10 against 1. The XSD spells it with a z, and the field names
  follow the XSD. One identifier disagrees: `backend/ingestion/aopwiki_native.py:139` reads a key
  named `biological_organisation_level`. I did not rename anything. D3-10.

---

# Decisions for the owner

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

# Proposed fixes, not applied

Every diff below was applied in my own copy and run. None was applied to
`/home/ladeira/ponder_dev/ponder`.


## Modified files, inside my ownership

### `backend/models/xsd_types.py`

```diff
diff --git a/backend/models/xsd_types.py b/backend/models/xsd_types.py
index 31c208f..4b4b6d3 100644
--- a/backend/models/xsd_types.py
+++ b/backend/models/xsd_types.py
@@ -7,6 +7,8 @@ from enum import Enum
 
 from pydantic import BaseModel, Field
 
+from backend.sources.source_ref import SourceRef
+
 
 class ConfidenceLevel(str, Enum):
     """XSD confidence-level-type — use these exact strings in XML export."""
@@ -164,6 +166,11 @@ class KeyEventStructure(BaseModel):
     uri: str | None = None
     creation_timestamp: datetime | None = None
     last_modification_timestamp: datetime | None = None
+    #: Where this structure was read from, with the release, checksum,
+    #: retrieval time and platform version that read it (NA-20). ``None`` on a
+    #: record stored before provenance was captured; renderers show the
+    #: "snapshot checksum not recorded" sentence for those.
+    source_ref: SourceRef | None = None
     aop_wiki_snapshot_version: str = ""
     # Where this key event came from: "aop-wiki" when it was resolved from the
     # wiki, "custom" when a user entered it because the wiki has no such event.
@@ -193,4 +200,9 @@ class KERStructure(BaseModel):
     uri: str | None = None
     creation_timestamp: datetime | None = None
     last_modification_timestamp: datetime | None = None
+    #: Where this structure was read from, with the release, checksum,
+    #: retrieval time and platform version that read it (NA-20). ``None`` on a
+    #: record stored before provenance was captured; renderers show the
+    #: "snapshot checksum not recorded" sentence for those.
+    source_ref: SourceRef | None = None
     aop_wiki_snapshot_version: str = ""
```

### `backend/models/evaluation.py`

```diff
diff --git a/backend/models/evaluation.py b/backend/models/evaluation.py
index 1535177..6ed0367 100644
--- a/backend/models/evaluation.py
+++ b/backend/models/evaluation.py
@@ -8,6 +8,8 @@ from typing import ClassVar, Literal
 
 from pydantic import BaseModel, ConfigDict, Field
 
+from backend.sources.source_ref import PonderStatus, SourceRef
+
 from .xsd_types import ConfidenceLevel, KERStructure, KeyEventStructure
 
 
@@ -334,6 +336,11 @@ class TopicResult(BaseModel):
     """
     topic_key: str
     kind: str                              # TopicKind value
+    #: Local quality control on THIS field (NA-23): who drafted it, the hash of
+    #: the draft that was signed off, and who signed it off in Ponder. ``None``
+    #: on a record written before the field existed, which renders the same way
+    #: an unsigned field does: "AI-drafted, not expert reviewed".
+    ponder_status: PonderStatus | None = None
     rating: ConfidenceLevel | None = None  # rated/synthesis topics only
     narrative: str = ""                     # reasoned prose, inline (cite, year)
     table_rows: list[dict] = Field(default_factory=list)  # applicability/modulating tables
@@ -918,6 +925,12 @@ class EvaluationRecord(BaseModel):
     ker_id: str
     version: int
     aop_wiki_snapshot_version: str
+    #: Where the structure under this evaluation came from, with the release,
+    #: checksum, retrieval time and the platform version that read it (NA-20).
+    #: ``None`` on a record stored before provenance was captured.
+    source_ref: SourceRef | None = None
+    #: "Ponder-preferred version" — the version Ponder shows by default. Not a
+    #: status, not an approval (plan §3, DX-04 field 4 rewording).
     is_canonical: bool = False
     ker_structure: KERStructure
     upstream_ke: KeyEventStructure
```

### `backend/models/aop.py`

```diff
diff --git a/backend/models/aop.py b/backend/models/aop.py
index 9f23000..de07c3d 100644
--- a/backend/models/aop.py
+++ b/backend/models/aop.py
@@ -41,6 +41,8 @@ from enum import Enum
 
 from pydantic import BaseModel, Field, computed_field
 
+from backend.sources.source_ref import SourceRef
+
 from .evaluation import GroundedStatement, RatingOverride, TopicResult
 from .xsd_types import BiologicalOrganizationLevel, ConfidenceLevel, KeyEventStructure
 
@@ -274,6 +276,9 @@ class AopKerLink(BaseModel):
     #: requires a GUID on every exported ``relationship`` element; where it is
     #: unknown the export derives a stable one and says so.
     ker_guid: str = ""
+    #: Where this came from, with release, checksum, retrieval time and the
+    #: platform version that read it (NA-20). ``None`` on a legacy record.
+    source_ref: SourceRef | None = None
     evaluation_id: str | None = None
     order_index: int = 0
     adjacency: Adjacency
@@ -385,6 +390,9 @@ class AopEvaluationRecord(BaseModel):
     authored_by: str = ""
     #: The AOP's own AOP-Wiki GUID, when the source gave one.
     aop_guid: str = ""
+    #: Where this came from, with release, checksum, retrieval time and the
+    #: platform version that read it (NA-20). ``None`` on a legacy record.
+    source_ref: SourceRef | None = None
     version: int = 1
     snapshot_version: str = ""
     title: str = ""
@@ -498,6 +506,19 @@ class AopEvaluationRecord(BaseModel):
         )
         data["benchmark_eligibility"] = benchmark_eligibility_report(self)
         data["lossy_fields"] = lossy_field_manifest(self)
+        # The same source and status labels every other surface shows, so the
+        # interface renders provenance without rebuilding the sentence (NA-21).
+        from backend.synthesis.source_labels import label_attrs, label_text
+
+        data["source_label"] = {
+            "text": label_text(self, field="This AOP record"),
+            "fields": label_attrs(self.source_ref),
+        }
+        data["key_event_source_labels"] = {
+            ke.id: {"text": label_text(ke.structure, field=f"key event {ke.id}"),
+                    "fields": label_attrs(getattr(ke.structure, "source_ref", None))}
+            for ke in self.key_events
+        }
         return data
 
 
@@ -526,5 +547,8 @@ class AopStructure(BaseModel):
     #: The authored §4 prose, by XSD child name. Context only.
     overall_assessment: dict[str, str] = Field(default_factory=dict)
     potential_applications: str = ""
+    #: Where this came from, with release, checksum, retrieval time and the
+    #: platform version that read it (NA-20). ``None`` on a legacy record.
+    source_ref: SourceRef | None = None
     snapshot_version: str = ""
     source: str = "snapshot"          # "snapshot" | "native-json"
```

### `backend/ingestion/aopwiki.py`

```diff
diff --git a/backend/ingestion/aopwiki.py b/backend/ingestion/aopwiki.py
index 487ab4a..22a70a0 100644
--- a/backend/ingestion/aopwiki.py
+++ b/backend/ingestion/aopwiki.py
@@ -8,7 +8,9 @@ AOP-Wiki is a STRUCTURE source only — never read its causality ratings.
 from __future__ import annotations
 
 import hashlib
+import json
 import logging
+from datetime import UTC, datetime
 from pathlib import Path
 from typing import Iterator
 
@@ -30,6 +32,7 @@ from backend.models import (
     WeightOfEvidence,
 )
 from backend.models.aop import Adjacency, AopStressor, AopStructure, KeyEventRole
+from backend.sources.source_ref import SourceKind, SourceRef, WikiStatus
 
 # Re-exported here so every caller resolving an AOP imports its failure
 # modes from one place.
@@ -37,6 +40,25 @@ from .aopwiki_native import AdjacencyMissing
 
 log = logging.getLogger(__name__)
 
+
+def _read_release_meta(path: Path) -> dict:
+    """The ``.meta.json`` sidecar the downloader writes beside a snapshot.
+
+    Holds the quarterly release date, the source URL, the digest recorded at
+    download time and the retrieval timestamp. Read here rather than imported
+    from ``backend.api.settings_mgr`` so ingestion does not depend on the API
+    layer, and so a snapshot opened from any path finds its own sidecar.
+    """
+    for candidate in (path.with_suffix(path.suffix + ".meta.json"),
+                      path.with_suffix(".meta.json")):
+        try:
+            if candidate.exists():
+                data = json.loads(candidate.read_text())
+                return data if isinstance(data, dict) else {}
+        except Exception as exc:  # noqa: BLE001 — provenance is never fatal
+            log.warning("Could not read snapshot meta %s: %s", candidate, exc)
+    return {}
+
 NS = "http://www.aopkb.org/aop-xml"
 _NS = {"a": NS}
 
@@ -63,7 +85,14 @@ class AopWikiSnapshot:
 
     def __init__(self, path: Path) -> None:
         self.path = path
-        self.version = self._compute_version(path)
+        #: Full sha256 of the file. ``version`` keeps the 12-character content
+        #: id every existing row and renderer already quotes; the full digest
+        #: is what the snapshot register and every ``SourceRef`` carry, because
+        #: a 12-character prefix identifies a file but does not verify it.
+        self.sha256 = self._compute_sha256(path)
+        self.version = self.sha256[:12]
+        self.release_meta = _read_release_meta(path)
+        self.loaded_at = datetime.now(UTC)
         log.info("Loading AOP-Wiki snapshot from %s (version=%s)", path, self.version)
         self._tree = etree.parse(str(path))
         self._root = self._tree.getroot()
@@ -133,12 +162,22 @@ class AopWikiSnapshot:
         log.info("AOP-Wiki taxonomy vocabulary indexed: %d terms", len(self._taxonomy_map))
 
     @staticmethod
-    def _compute_version(path: Path) -> str:
+    def _compute_sha256(path: Path) -> str:
         h = hashlib.sha256()
         with open(path, "rb") as f:
             for chunk in iter(lambda: f.read(65536), b""):
                 h.update(chunk)
-        return h.hexdigest()[:12]
+        return h.hexdigest()
+
+    def source_ref(self, **kw) -> SourceRef:
+        """The provenance block every structure read from this file carries."""
+        return SourceRef.from_snapshot(self, **kw)
+
+    def entity_counts(self) -> dict[str, int]:
+        """What this file holds, for the snapshot register (NA-20)."""
+        return {"key_events": len(self._ke_guid_map),
+                "relationships": len(self._ker_guid_map),
+                "aops": len(self._aop_guid_map)}
 
     def find_ker(self, ker_id: str) -> etree._Element | None:
         guid = self._ker_guid_map.get(ker_id)
@@ -413,6 +452,7 @@ def _parse_biological_term(el: etree._Element | None, tag: str) -> BiologicalTer
 def _parse_ke(
     el: etree._Element, snapshot_version: str,
     taxonomy_map: dict[str, tuple[str | None, str | None, str | None]] | None = None,
+    source_ref: SourceRef | None = None,
 ) -> KeyEventStructure:
     ke_id = el.get("id", "")
     bol_text = _text(el, "biological-organization-level")
@@ -437,6 +477,7 @@ def _parse_ke(
         source=_text(el, "source"),
         source_internal_id=_text(el, "source-internal-id"),
         uri=_text(el, "uri"),
+        source_ref=source_ref,
         aop_wiki_snapshot_version=snapshot_version,
     )
 
@@ -444,6 +485,7 @@ def _parse_ke(
 def _parse_ker(
     el: etree._Element, snapshot_version: str,
     taxonomy_map: dict[str, tuple[str | None, str | None, str | None]] | None = None,
+    source_ref: SourceRef | None = None,
 ) -> KERStructure:
     ker_id = el.get("id", "")
     title_el = el.find("a:title", _NS)
@@ -491,6 +533,7 @@ def _parse_ker(
         source=_text(el, "source"),
         source_internal_id=_text(el, "source-internal-id"),
         uri=_text(el, "uri"),
+        source_ref=source_ref,
         aop_wiki_snapshot_version=snapshot_version,
     )
 
@@ -500,7 +543,8 @@ def fetch_ker(ker_id: str, snapshot: AopWikiSnapshot | None = None) -> KERStruct
     if snapshot is not None:
         el = snapshot.find_ker(ker_id)
         if el is not None:
-            ker = _parse_ker(el, snapshot.version, snapshot._taxonomy_map)
+            ker = _parse_ker(el, snapshot.version, snapshot._taxonomy_map,
+                             source_ref=snapshot.source_ref())
             # Attach human-readable numeric ID; ker_id itself may already be numeric
             num = snapshot._ker_num_map.get(ker.id) or (ker_id if ker_id.isdigit() else None)
             ker.aop_wiki_id = num
@@ -508,6 +552,9 @@ def fetch_ker(ker_id: str, snapshot: AopWikiSnapshot | None = None) -> KERStruct
     try:
         ker = _fetch_ker_rest(ker_id)
         ker.aop_wiki_id = ker_id if ker_id.isdigit() else None
+        ker.source_ref = SourceRef(source=SourceKind.AOPWIKI_NATIVE,
+                                   retrieved_at=datetime.now(UTC),
+                                   source_url=f"https://aopwiki.org/relationships/{ker_id}")
         return ker
     except Exception as exc:
         msg = _unwrap_error(exc)
@@ -523,13 +570,17 @@ def fetch_ke(ke_id: str, snapshot: AopWikiSnapshot | None = None) -> KeyEventStr
     if snapshot is not None:
         el = snapshot.find_ke(ke_id)
         if el is not None:
-            ke = _parse_ke(el, snapshot.version, snapshot._taxonomy_map)
+            ke = _parse_ke(el, snapshot.version, snapshot._taxonomy_map,
+                           source_ref=snapshot.source_ref())
             num = snapshot._ke_num_map.get(ke.id) or (ke_id if ke_id.isdigit() else None)
             ke.aop_wiki_id = num
             return ke
     try:
         ke = _fetch_ke_rest(ke_id)
         ke.aop_wiki_id = ke_id if ke_id.isdigit() else None
+        ke.source_ref = SourceRef(source=SourceKind.AOPWIKI_NATIVE,
+                                  retrieved_at=datetime.now(UTC),
+                                  source_url=f"https://aopwiki.org/events/{ke_id}")
         return ke
     except Exception as exc:
         msg = _unwrap_error(exc)
@@ -561,6 +612,7 @@ def _stub_ker(ker_id: str, reason: str) -> KERStructure:
             f"[STRUCTURE UNAVAILABLE — {reason}. "
             "Upload an AOP-Wiki snapshot via Settings → AOP-Wiki to resolve this.]"
         ),
+        source_ref=SourceRef.stub(reason),
         aop_wiki_snapshot_version="stub",
     )
 
@@ -574,6 +626,7 @@ def _stub_ke(ke_id: str, reason: str) -> KeyEventStructure:
             f"[STRUCTURE UNAVAILABLE — {reason}. "
             "Upload an AOP-Wiki snapshot via Settings → AOP-Wiki to resolve this.]"
         ),
+        source_ref=SourceRef.stub(reason),
         aop_wiki_snapshot_version="stub",
     )
 
@@ -708,6 +761,13 @@ def _parse_aop(el: etree._Element, snapshot: AopWikiSnapshot,
         stressors=stressors,
         overall_assessment=overall,
         potential_applications=_text(el, "potential-applications") or "",
+        source_ref=snapshot.source_ref(
+            wiki_status=WikiStatus.from_status_map({
+                "oecd_status": (_text(status_el, "oecd-status")
+                                if status_el is not None else "") or "",
+                "wiki_license": (_text(status_el, "wiki-license")
+                                 if status_el is not None else "") or "",
+            })),
         snapshot_version=snapshot.version,
         source="snapshot",
     )
```

### `backend/synthesis/report.py`

```diff
diff --git a/backend/synthesis/report.py b/backend/synthesis/report.py
index 31533af..384609c 100644
--- a/backend/synthesis/report.py
+++ b/backend/synthesis/report.py
@@ -8,7 +8,10 @@ from __future__ import annotations
 
 from backend.models import EvaluationRecord
 from backend.app_info import APP_NAME, APP_VERSIONED, GITHUB_URL
+from backend.version import APP_VERSION as APP_VERSION_FALLBACK
 from backend.assessment.ker_page_order import KER_PAGE_ORDER, TOPIC_LABELS, event_url, aop_url
+from backend.synthesis.policy_text import EXPORT_IS_A_PROPOSAL, INDEPENDENCE_STATEMENT
+from backend.synthesis.source_labels import block_label_md, label_md
 
 # Use canonical order from ker_page_order module
 _KER_PAGE_ORDER = KER_PAGE_ORDER
@@ -66,6 +69,24 @@ def _character_cell(cr) -> str:
     return character or "not characterised"
 
 
+def _ponder_drafted_ref(record: EvaluationRecord, topic) -> object:
+    """The Ponder-side provenance of one topic block.
+
+    A topic block is mixed by construction: the AOP-Wiki structure names the
+    relationship, and everything Ponder says about it was drafted here from the
+    literature. The second ref is what stops the first label from covering both.
+    """
+    from backend.sources.source_ref import PonderStatus, SourceKind, SourceRef
+
+    return SourceRef(
+        source=SourceKind.PONDER_AUTHORED,
+        platform_version=(getattr(getattr(record, "run_fingerprint", None),
+                                  "code_version", None) or APP_VERSION_FALLBACK),
+        ponder_status=(getattr(topic, "ponder_status", None)
+                       or PonderStatus.drafted(getattr(topic, "narrative", ""))),
+    )
+
+
 def _render_topics_md(record: EvaluationRecord) -> list[str]:
     """Render every selected topic in KER-page order (design §7): heading → rating
     pill (rated) → narrative → table → Methods → Uncertainties."""
@@ -84,6 +105,10 @@ def _render_topics_md(record: EvaluationRecord) -> list[str]:
         if t.rating is not None:
             heading += f" — **{t.rating.value}**"
         lines += [heading, ""]
+        lines += [block_label_md(
+            [record.ker_structure, _ponder_drafted_ref(record, t)],
+            fields=("AOP-Wiki structure in this block",
+                    f"{_TOPIC_LABELS.get(key, key)} narrative and tables")), ""]
         if t.narrative:
             lines += [t.narrative, ""]
         # empirical by-species concordance summary, if present
@@ -375,17 +400,22 @@ def render_report(
         f"**Upstream KE [KE {up_label}]:** {record.upstream_ke.title}  ",
         f"**Downstream KE [KE {dn_label}]:** {record.downstream_ke.title}  ",
         f"**AOP-Wiki Snapshot:** {_snapshot_label(record.aop_wiki_snapshot_version)}  ",
+        f"{label_md(record.source_ref or record.ker_structure, field='This record')}  ",
         f"**Evaluation ID:** {record.id}  ",
         f"**Version:** {record.version}  ",
         f"**Generated:** {record.created_at.strftime('%Y-%m-%d %H:%M UTC')}  ",
         "",
         "---",
         "",
+        f"> **Independence.** {INDEPENDENCE_STATEMENT}",
+        "",
+        f"> {EXPORT_IS_A_PROPOSAL}",
+        "",
         "> **Disclaimer.** This assessment was generated automatically by an AI-assisted helper tool",
         "> designed to support — not replace — expert scientific judgment. The content is derived from",
         "> publicly available literature retrieved and interpreted by large language models and may",
         "> contain errors, omissions, or misinterpretations. This document must not be submitted to",
-        "> the AOP-Wiki or any regulatory body as a validated KER assessment, and must not be treated",
+        "> the AOP-Wiki or any regulatory body as an authoritative KER assessment, and must not be treated",
         "> as authoritative scientific evidence, without thorough critical review and endorsement by a",
         "> qualified expert in the relevant field. **This tool is a research aid only.**",
         "",
@@ -463,9 +493,20 @@ def render_report(
         "## KER Relationship Structure",
         "",
         f"**Upstream Event:** [{record.upstream_ke.title}]({event_url(record.upstream_ke.aop_wiki_id, record.upstream_ke.id)})",
+        f"{label_md(record.upstream_ke, field='Upstream event')}",
         f"**Downstream Event:** [{record.downstream_ke.title}]({event_url(record.downstream_ke.aop_wiki_id, record.downstream_ke.id)})",
+        f"{label_md(record.downstream_ke, field='Downstream event')}",
         "",
     ]
+    if record.ker_structure.description:
+        lines += [
+            "**Relationship description, as authored in AOP-Wiki:**",
+            "",
+            record.ker_structure.description,
+            "",
+            label_md(record.ker_structure, field="Relationship description"),
+            "",
+        ]
 
     # Every selected topic in KER-page order (rated inline + prose/applicability).
     lines += _render_topics_md(record)
@@ -663,6 +704,8 @@ def render_report(
         "---",
         "",
         f"*Generated by {APP_VERSIONED} · {GITHUB_URL}*",
+        "",
+        f"*{INDEPENDENCE_STATEMENT}*",
     ]
 
     return "\n".join(lines)
```

### `backend/synthesis/aopwiki_page.py`

```diff
diff --git a/backend/synthesis/aopwiki_page.py b/backend/synthesis/aopwiki_page.py
index 19a8885..19ac0fb 100644
--- a/backend/synthesis/aopwiki_page.py
+++ b/backend/synthesis/aopwiki_page.py
@@ -29,6 +29,8 @@ from pathlib import Path
 from typing import Any
 
 from backend.assessment.ker_page_order import event_url, aop_url
+from backend.synthesis.policy_text import EXPORT_IS_A_PROPOSAL, INDEPENDENCE_STATEMENT
+from backend.synthesis.source_labels import block_label_html, label_html
 
 _ASSETS = Path(__file__).parent / "aopwiki_assets"
 
@@ -78,6 +80,10 @@ td,th{overflow-wrap:anywhere;word-break:break-word}
 .ponder-note{min-height:3rem;margin-bottom:1.25rem;padding:.6rem .75rem;background-color:#fffbe6;
   border:1px solid #e6d9a8;border-radius:.25rem;font-size:.875rem;color:#6b5900}
 .badge{font-size:85%;font-weight:600}
+/* Where this block came from. Per block, never once per page (NA-21). */
+.ponder-source-label{font-size:.78125rem;color:#5a5a5a;background-color:#f7f7f9;
+  border-left:3px solid #c9c9d1;padding:.25rem .5rem;margin:.35rem 0 .6rem}
+.ponder-independence{font-size:.8125rem;color:#6b5900;margin-top:.5rem}
 /* Provenance, not content — compact, and it must not compete with the
    assessment it describes. */
 .ponder-runconfig{margin:.5rem 0 0;font-size:.8125rem;background-color:#fff}
@@ -150,6 +156,25 @@ def _uncert(t) -> str:
     return f'<p><strong>Uncertainties:</strong> {esc(u)}</p>' if u else ""
 
 
+def _ponder_ref(record, key: str | None = None):
+    """The Ponder-side provenance of drafted text on this page.
+
+    Every prose section here is Ponder's reading of the literature about a
+    relationship AOP-Wiki defines. The section therefore carries two labels:
+    one for the structure it is about, one for the text in front of the reader.
+    """
+    from backend.sources.source_ref import PonderStatus, SourceKind, SourceRef
+    from backend.version import APP_VERSION
+
+    topic = (record.topic_results or {}).get(key) if key else None
+    status = getattr(topic, "ponder_status", None) if topic is not None else None
+    return SourceRef(source=SourceKind.PONDER_AUTHORED, platform_version=APP_VERSION,
+                     ponder_status=status or PonderStatus(
+                         drafted_by="llm",
+                         draft_hash=PonderStatus.hash_of(
+                             getattr(topic, "narrative", "") if topic else "")))
+
+
 def _snapshot_label(version: str) -> str:
     try:
         from backend.api.settings_mgr import snapshot_release_label
@@ -158,13 +183,28 @@ def _snapshot_label(version: str) -> str:
         return version or "unknown"
 
 
+def _source_label_html(source) -> str:
+    """The label for one section. A list means the block mixes sources."""
+    if source is None:
+        return ""
+    if isinstance(source, (list, tuple)):
+        return block_label_html(source[0], fields=source[1]) if (
+            len(source) == 2 and isinstance(source[1], (list, tuple))) else block_label_html(source)
+    return label_html(source)
+
+
 def _section(title: str, inner: str, *, level: int = 2, hid: str | None = None,
-             badge: str | None = None) -> str:
+             badge: str | None = None, source=None) -> str:
+    """One AOP-Wiki page section, with the label for what is inside it.
+
+    The label sits INSIDE ``.section-content``, so a reader who copies a
+    section out of the page copies its provenance with it (NA-21).
+    """
     aid = f' id="{hid}"' if hid else ""
     return (
         f'<section{aid}><div class="section-h{level}"><div class="section-title">'
         f'<h{level}>{esc(title)}{_badge(badge)}</h{level}></div></div>'
-        f'<div class="section-content">{inner}</div></section>'
+        f'<div class="section-content">{_source_label_html(source)}{inner}</div></section>'
     )
 
 
@@ -200,7 +240,8 @@ def _overview_inner(record) -> str:
         sub = _table(["AOP Name", "Adjacency", "Licence", "OECD Status"], rows)
     if aops is not None and getattr(aops, "methods", ""):
         sub += f'<p class="text-muted"><small><strong>Methods:</strong> {esc(aops.methods)}</small></p>'
-    parts.append(_section("AOPs Referencing Relationship", sub, level=4, hid="aops_referencing"))
+    parts.append(_section("AOPs Referencing Relationship", sub, level=4, hid="aops_referencing",
+                          source=record.ker_structure))
 
     appl = [("taxon_terms", "Taxonomic Applicability", "taxonomic_applicability"),
             ("sex_terms", "Sex Applicability", "sex_applicability"),
@@ -413,16 +454,23 @@ def _article_html(record) -> str:
         'the human author is the accountable rater. Ratings are qualitative (High / Moderate / Low) '
         'and follow OECD AOP Developers\u2019 Handbook descriptors. '
         f'AOP-Wiki snapshot: {esc(_snapshot_label(record.aop_wiki_snapshot_version))}. '
-        f'Evaluation {esc(record.id)} (v{esc(record.version)}), generated {esc(gen)}.</div>'
+        f'Evaluation {esc(record.id)} (v{esc(record.version)}), generated {esc(gen)}.'
+        f'<div class="ponder-independence">{esc(INDEPENDENCE_STATEMENT)} '
+        f'{esc(EXPORT_IS_A_PROPOSAL)}</div>'
+        '</div>'
+        + label_html(record.source_ref or record.ker_structure, field="This record")
     )
 
     evidence_inner = (
         _section("Biological Plausibility", _prose(record, "biological_plausibility"),
-                 level=5, hid="bio_plausibility", badge=rb("biological_plausibility"))
+                 level=5, hid="bio_plausibility", badge=rb("biological_plausibility"),
+                 source=_ponder_ref(record, "biological_plausibility"))
         + _section("Empirical Evidence", _empirical_inner(record), level=5, hid="link_support",
-                   badge=rb("empirical_support"))
+                   badge=rb("empirical_support"),
+                   source=_ponder_ref(record, "empirical_support"))
         + _section("Uncertainties and Inconsistencies", _prose(record, "uncertainties_inconsistencies"),
-                   level=5, hid="uncertainties")
+                   level=5, hid="uncertainties",
+                   source=_ponder_ref(record, "uncertainties_inconsistencies"))
     )
     qu_inner = (
         _paras((tr.get("quantitative_understanding").narrative if tr.get("quantitative_understanding") else "") or "")
@@ -437,18 +485,29 @@ def _article_html(record) -> str:
         note
         + _run_configuration_html(record)
         + f"<h6>Relationship: {esc(ker_id)}</h6>"
-        + _section("Title", f'<h1 class="title">{esc(up)} leads to {esc(dn)}</h1>', hid="rel_title")
-        + _section("Upstream event", _event_link(up, up_url), level=5, hid="rel_upstream")
-        + _section("Downstream event", _event_link(dn, dn_url), level=5, hid="rel_downstream")
-        + _section("Key Event Relationship Overview", _overview_inner(record), hid="rel_overview")
-        + _section("Key Event Relationship Description", _prose(record, "ker_description"), hid="how_does_rel_work")
-        + _section("Evidence Collection Strategy", _prose(record, "evidence_strategy"), hid="evidence_collection_strategy")
-        + _section("Evidence Supporting this KER", evidence_inner, hid="evidence")
-        + _section("Known modulating factors", _modulating_inner(record), hid="modulating_factors")
+        + _section("Title", f'<h1 class="title">{esc(up)} leads to {esc(dn)}</h1>', hid="rel_title",
+                   source=record.ker_structure)
+        + _section("Upstream event", _event_link(up, up_url), level=5, hid="rel_upstream",
+                   source=record.upstream_ke)
+        + _section("Downstream event", _event_link(dn, dn_url), level=5, hid="rel_downstream",
+                   source=record.downstream_ke)
+        + _section("Key Event Relationship Overview", _overview_inner(record), hid="rel_overview",
+                   source=record.ker_structure)
+        + _section("Key Event Relationship Description", _prose(record, "ker_description"),
+                   hid="how_does_rel_work",
+                   source=[record.ker_structure, _ponder_ref(record, "ker_description")])
+        + _section("Evidence Collection Strategy", _prose(record, "evidence_strategy"),
+                   hid="evidence_collection_strategy", source=[record.ker_structure, _ponder_ref(record)])
+        + _section("Evidence Supporting this KER", evidence_inner, hid="evidence",
+                   source=[record.ker_structure, _ponder_ref(record)])
+        + _section("Known modulating factors", _modulating_inner(record), hid="modulating_factors",
+                   source=[record.ker_structure, _ponder_ref(record)])
         + _section("Quantitative Understanding of the Linkage", qu_inner, hid="understand_link",
-                   badge=rb("quantitative_understanding"))
-        + _section("Domain of Applicability", _prose(record, "domain_of_applicability"), hid="tax_evidence")
-        + _section("References", _references_inner(record), hid="references")
+                   badge=rb("quantitative_understanding"), source=[record.ker_structure, _ponder_ref(record)])
+        + _section("Domain of Applicability", _prose(record, "domain_of_applicability"),
+                   hid="tax_evidence", source=[record.ker_structure, _ponder_ref(record)])
+        + _section("References", _references_inner(record), hid="references",
+                   source=_ponder_ref(record))
     )
     return f'<div class="doc-container"><article>{body}</article></div>'
```

### `backend/synthesis/aop_page.py`

```diff
diff --git a/backend/synthesis/aop_page.py b/backend/synthesis/aop_page.py
index 76015bc..d4e1196 100644
--- a/backend/synthesis/aop_page.py
+++ b/backend/synthesis/aop_page.py
@@ -37,6 +37,8 @@ from lxml import etree
 
 # The KER page's rendering primitives, reused so an AOP page and a KER page look
 # like pages of the same wiki. aopwiki_page is NOT modified.
+from backend.synthesis.policy_text import EXPORT_IS_A_PROPOSAL, INDEPENDENCE_STATEMENT
+from backend.synthesis.source_labels import block_label_md, label_attrs, label_md
 from backend.synthesis.aopwiki_page import (
     _EXTRA_CSS,
     _badge,
@@ -48,6 +50,7 @@ from backend.synthesis.aopwiki_page import (
     _table,
     esc,
 )
+from backend.synthesis.aopwiki_page import _ponder_ref, _source_label_html
 
 log = logging.getLogger(__name__)
 
@@ -161,6 +164,11 @@ def build_aop_xml(record) -> etree._Element:
     each ``relationship`` are Ponder's assessment of it, or "Not Specified" where
     Ponder has not assessed it.
     """
+    from backend.synthesis.xml_builder import _refuse_stub
+
+    _refuse_stub(record)
+    for ke in record.key_events:
+        _refuse_stub(ke.structure)
     root = etree.Element(f"{{{_NS}}}data", nsmap={None: _NS})
     aop_el = etree.SubElement(
         root, f"{{{_NS}}}aop",
@@ -292,6 +300,17 @@ def _essentiality_summary_text(record) -> str:
 
 
 def _build_vendor_specific(parent, record) -> None:
+    from backend.synthesis.xml_builder import build_source_ref_element
+
+    independence = etree.SubElement(parent, "independence-statement")
+    independence.text = INDEPENDENCE_STATEMENT
+    export_note = etree.SubElement(parent, "export-status")
+    export_note.text = EXPORT_IS_A_PROPOSAL
+    build_source_ref_element(parent, record.source_ref or record, field="AOP structure")
+    for ke in record.key_events:
+        el = build_source_ref_element(parent, ke.structure,
+                                      field=f"key event {ke.id}")
+        el.set("key-event-id", str(ke.id))
     meta = etree.SubElement(parent, "aop-evaluation-metadata")
     meta.set("aop-evaluation-id", record.id)
     meta.set("aop-id", record.aop_id)
@@ -569,7 +588,7 @@ def _topic_section(record, key: str, title: str, hid: str, level: int = 4) -> st
     tr = _topic(record, key)
     if tr is None:
         return _section(title, '<p class="text-muted">Not derived yet.</p>',
-                        level=level, hid=hid)
+                        level=level, hid=hid, source=record)
     inner = _paras(tr.narrative)
     if tr.uncertainties:
         inner += f"<p><strong>Uncertainties:</strong> {esc(tr.uncertainties)}</p>"
@@ -583,7 +602,8 @@ def _topic_section(record, key: str, title: str, hid: str, level: int = 4) -> st
     if prov:
         inner += f'<p class="text-muted"><small><strong>Provenance:</strong> {esc(prov)}</small></p>'
     badge = tr.rating.value if tr.rating else None
-    return _section(title, inner, level=level, hid=hid, badge=badge)
+    return _section(title, inner, level=level, hid=hid, badge=badge,
+                    source=[record, _ponder_ref(record)])
 
 
 def _methods_inner(record) -> str:
@@ -634,7 +654,10 @@ def _article_html(record) -> str:
         'the accountable assessor. '
         f'AOP-Wiki snapshot: {esc(record.snapshot_version or "unknown")}. '
         f'AOP evaluation {esc(record.id)} (v{esc(record.version)}), '
-        f'last recomputed {esc(gen)}.</div>')
+        f'last recomputed {esc(gen)}.'
+        f'<div class="ponder-independence">{esc(INDEPENDENCE_STATEMENT)} '
+        f'{esc(EXPORT_IS_A_PROPOSAL)}</div></div>'
+        + _source_label_html(record.source_ref or record))
 
     overall_inner = (
         _topic_section(record, "aop_overall_description",
@@ -643,7 +666,8 @@ def _article_html(record) -> str:
                          "Domain of Applicability", "aop_doa", level=5)
         + _section("Essentiality of the Key Events", essentiality_table_html(record),
                    level=5, hid="aop_essentiality",
-                   badge=record.essentiality.confidence.value)
+                   badge=record.essentiality.confidence.value,
+                   source=[record, _ponder_ref(record)])
         + _topic_section(record, "aop_weight_of_evidence",
                          "Weight of Evidence Summary", "aop_woe", level=5)
         + _topic_section(record, "aop_known_modulating_factors",
@@ -655,17 +679,21 @@ def _article_html(record) -> str:
     body = (
         note
         + f"<h6>AOP: {esc(record.aop_id)}</h6>"
-        + _section("Title", f'<h1 class="title">{esc(record.title)}</h1>', hid="aop_title")
-        + _section("Overview", _events_table(record), hid="aop_overview")
+        + _section("Title", f'<h1 class="title">{esc(record.title)}</h1>', hid="aop_title",
+                   source=record)
+        + _section("Overview", _events_table(record), hid="aop_overview", source=record)
         + _section("Stressors",
-                   _paras(_topic_text(record, "aop_stressors")), hid="aop_stressors")
-        + _section("Abstract", _paras(record.abstract), hid="aop_abstract")
-        + _section("Background", _paras(record.background), hid="aop_background")
-        + _section("Overall Assessment of the AOP", overall_inner, hid="aop_overall")
+                   _paras(_topic_text(record, "aop_stressors")), hid="aop_stressors",
+                   source=[record, _ponder_ref(record)])
+        + _section("Abstract", _paras(record.abstract), hid="aop_abstract", source=record)
+        + _section("Background", _paras(record.background), hid="aop_background", source=record)
+        + _section("Overall Assessment of the AOP", overall_inner, hid="aop_overall",
+                   source=[record, _ponder_ref(record)])
         + _topic_section(record, "potential_applications",
                          "Considerations for Potential Applications",
                          "aop_applications", level=2)
-        + _section("How this page was produced", _methods_inner(record), hid="aop_methods")
+        + _section("How this page was produced", _methods_inner(record), hid="aop_methods",
+                   source=_ponder_ref(record))
     )
     return f'<div class="doc-container"><article>{body}</article></div>'
 
@@ -731,8 +759,16 @@ def render_aop_report(record) -> str:
         "",
         provenance_note(record),
         "",
+        label_md(record.source_ref or record, field="This AOP record"),
+        "",
+        f"> **Independence.** {INDEPENDENCE_STATEMENT}",
+        "",
+        f"> {EXPORT_IS_A_PROPOSAL}",
+        "",
         "## Key events",
         "",
+        label_md(record.source_ref or record, field="Key events read from AOP-Wiki"),
+        "",
         "| Type | Event | Source | Biological level | Where the level came from |",
         "|---|---|---|---|---|",
     ]
@@ -744,6 +780,9 @@ def render_aop_report(record) -> str:
             out += ["", f"**{ke.title} — AOP-Wiki reconciliation declined.** "
                     f"{offer.summary()}"]
     out += ["", "## Key event relationships", "",
+            block_label_md([record, _ponder_ref(record)],
+                           fields=("Relationship structure",
+                                   "KER confidence summary column")), "",
             ("| KER | Relationship | Source | Adjacency | Crosses levels | "
             "KER confidence summary | Status |"), "|---|---|---|---|---|---|---|"]
     for link in record.ker_links:
@@ -771,7 +810,10 @@ def render_aop_report(record) -> str:
         if link.caveat:
             out += ["", f"**KER {link.ker_id} — non-adjacent.** {link.caveat}"]
 
-    out += ["", "## Overall Assessment of the AOP", ""]
+    out += ["", "## Overall Assessment of the AOP", "",
+            block_label_md([record, _ponder_ref(record)],
+                           fields=("AOP structure and authored §4 prose",
+                                   "every narrative and rating below")), ""]
     for key in ("aop_overall_description", "aop_domain_of_applicability"):
         spec = AOP_TOPIC_REGISTRY[key]
         tr = _topic(record, key)
@@ -838,7 +880,9 @@ def render_aop_report(record) -> str:
             "retrieved nothing and re-rated nothing. No aggregate High/Moderate/Low "
             "is produced for the AOP: §4 integrates the component assessments "
             "rather than reproducing them."), "",
-            f"Essentiality rubric provenance: {ESSENTIALITY_RUBRIC_PROVENANCE}", ""]
+            f"Essentiality rubric provenance: {ESSENTIALITY_RUBRIC_PROVENANCE}", "",
+            label_md(_ponder_ref(record), field="This report"), "",
+            f"*{INDEPENDENCE_STATEMENT}*", ""]
     if record.degradations:
         out += ["What this derivation had to do differently:", ""]
         out += [f"- {d}" for d in record.degradations]
```

### `backend/synthesis/xml_builder.py`

```diff
diff --git a/backend/synthesis/xml_builder.py b/backend/synthesis/xml_builder.py
index 1f1fbd6..de1b654 100644
--- a/backend/synthesis/xml_builder.py
+++ b/backend/synthesis/xml_builder.py
@@ -19,6 +19,9 @@ import xmlschema
 from lxml import etree
 
 from backend.models import EvaluationRecord, canonical_sex
+from backend.sources.source_ref import SourceRef, source_ref_of
+from backend.synthesis.policy_text import EXPORT_IS_A_PROPOSAL, INDEPENDENCE_STATEMENT
+from backend.synthesis.source_labels import label_attrs, label_text
 
 log = logging.getLogger(__name__)
 
@@ -33,8 +36,26 @@ def _el(parent: etree._Element, tag: str, text: str | None = None, **attrs) -> e
     return child
 
 
+def _refuse_stub(record) -> SourceRef | None:
+    """Refuse the export when the structure under it was never resolved (NA-20).
+
+    A stub carries no AOP-Wiki structure at all. Exporting one would propose a
+    relationship whose endpoints, detail level and description are placeholders,
+    and the proposal is meant for a human to submit to AOP-Wiki.
+    """
+    ref = (source_ref_of(record) or source_ref_of(getattr(record, "ker_structure", None))
+           or source_ref_of(getattr(record, "structure", None)))
+    if ref is not None:
+        ref.assert_exportable(f"evaluation {getattr(record, 'id', '')}".strip())
+    elif getattr(record, "aop_wiki_snapshot_version", "") == "stub":
+        # Legacy rows carry no ref; the old marker still identifies a stub.
+        SourceRef.stub().assert_exportable(f"evaluation {getattr(record, 'id', '')}".strip())
+    return ref
+
+
 def build_ker_xml(record: EvaluationRecord) -> etree._Element:
     """Build a <data> element containing the evaluated KER, XSD-compliant."""
+    _refuse_stub(record)
     root = etree.Element(f"{{{_NS}}}data", nsmap={None: _NS})
     ker_el = etree.SubElement(root, f"{{{_NS}}}key-event-relationship", id=record.ker_structure.id)
 
@@ -234,7 +255,40 @@ def _build_quantitative_understanding(ker_el: etree._Element, record: Evaluation
         _el(qu_el, "feedforward-feedback-loops", fb)
 
 
+def build_source_ref_element(parent: etree._Element, obj, *, tag: str = "source-ref",
+                             field: str = "") -> etree._Element:
+    """The provenance block, as attributes AND as the rendered label (NA-21).
+
+    Attributes so a machine can read it, text so a person reading the XML sees
+    the same sentence the page and the report show.
+    """
+    ref = source_ref_of(obj)
+    el = etree.SubElement(parent, tag)
+    for key, value in label_attrs(ref).items():
+        if value:
+            el.set(key, str(value))
+    if field:
+        el.set("field", field)
+    note = ref.vendor_note() if ref is not None else ""
+    if note:
+        # NH-11: a forked entity says what it proposes to revise, and from
+        # which snapshot. Without it the export reads as a new entity.
+        el.set("proposed-revision", note)
+    el.text = label_text(ref, field=field)
+    return el
+
+
 def _build_vendor_specific(parent: etree._Element, record: EvaluationRecord) -> None:
+    independence = etree.SubElement(parent, "independence-statement")
+    independence.text = INDEPENDENCE_STATEMENT
+    export_note = etree.SubElement(parent, "export-status")
+    export_note.text = EXPORT_IS_A_PROPOSAL
+    build_source_ref_element(parent, record.source_ref or record.ker_structure,
+                             field="relationship structure")
+    build_source_ref_element(parent, record.upstream_ke, tag="source-ref",
+                             field="upstream key event")
+    build_source_ref_element(parent, record.downstream_ke, tag="source-ref",
+                             field="downstream key event")
     meta = etree.SubElement(parent, "evaluation-metadata")
     meta.set("evaluation-id", record.id)
     meta.set("ker-id", record.ker_id)
```

### `pyproject.toml`

```diff
diff --git a/pyproject.toml b/pyproject.toml
index 63132ca..f1eda72 100644
--- a/pyproject.toml
+++ b/pyproject.toml
@@ -10,6 +10,11 @@ name = "ponder"
 authors = [{ name = "Luiz Ladeira", email = "lcladeira@uliege.be" }]
 version = "0.2.0"
 description = "Ponder — Agentic AOP Causality Assessment System"
+# No licence has been chosen. "NOASSERTION" is the value that says so without
+# implying permission; it is carried identically in CITATION.cff and
+# codemeta.json, and a test holds the three in agreement (NF-01a). The
+# repository deliberately contains no LICENSE file: all rights reserved.
+license = "NOASSERTION"
 requires-python = ">=3.11"
 dependencies = [
     "pydantic>=2.6",
@@ -40,6 +45,9 @@ dev = [
     "pytest-httpx>=0.30",
     "httpx>=0.27",
     "ruff>=0.4",
+    # Reads CITATION.cff in the identity test (NF-01a) and docs/SOURCES.yaml in
+    # the sources-register test (NF-02).
+    "pyyaml>=6.0",
 ]
 
 [tool.pytest.ini_options]
```

## Modified files, OUTSIDE my named ownership

Four lines in two files. They are quoted apart so the owner can apply or drop them independently of
everything above. Without the first, an AOP record does not carry the provenance its structure was
read with, and NA-20 is met for key events and relationships only. Without the second, NO-02's level
vocabulary stays duplicated and its acceptance test fails.

### `backend/agent/aop_orchestrator.py`

```diff
diff --git a/backend/agent/aop_orchestrator.py b/backend/agent/aop_orchestrator.py
index 3bc4573..d54f522 100644
--- a/backend/agent/aop_orchestrator.py
+++ b/backend/agent/aop_orchestrator.py
@@ -164,6 +164,10 @@ def build_record_from_structure(
         id=str(uuid.uuid4()),
         aop_id=structure.aop_id,
         aop_guid=structure.guid,
+        # The structure's provenance travels onto the record it becomes, so a
+        # stored AOP answers where it came from without re-reading the snapshot
+        # (NA-20). One line; everything else about the record is unchanged.
+        source_ref=structure.source_ref,
         snapshot_version=structure.snapshot_version,
         title=structure.title,
         short_name=structure.short_name,
```

### `backend/assessment/bio_levels.py`

```diff
diff --git a/backend/assessment/bio_levels.py b/backend/assessment/bio_levels.py
index 861b990..79c3d81 100644
--- a/backend/assessment/bio_levels.py
+++ b/backend/assessment/bio_levels.py
@@ -24,12 +24,16 @@ recommendation whose runs can no longer be reconstructed.
 from __future__ import annotations
 
 from backend.models.xsd_types import BiologicalOrganizationLevel as _Level
+from backend.vocab.terms import scheme as _vocab_scheme
 
 #: The ladder, in order, from ``schema/aop-wiki.xsd``.
-LEVEL_LADDER: tuple[str, ...] = (
-    "Molecular", "Organelle", "Cellular", "Tissue", "Organ", "Organ System",
-    "Individual", "Population", "Species", "Communities", "Ecosystem", "Biosphere",
-)
+#:
+#: Read from the one vocabulary (``backend.vocab.terms``) rather than retyped:
+#: the enumeration lived here as a literal tuple AND in
+#: :class:`~backend.models.xsd_types.BiologicalOrganizationLevel`, so the same
+#: closed XSD vocabulary had two editable copies (NO-02).
+LEVEL_LADDER: tuple[str, ...] = tuple(
+    c.notation for c in _vocab_scheme("biological_level").concepts)
 
 #: Level name → rung index. The only ordering in the module.
 LEVEL_INDEX: dict[str, int] = {name: i for i, name in enumerate(LEVEL_LADDER)}
```

## `backend/api/app.py`, NOT applied and NOT run

Two changes `app.py` needs to complete NA-21 and NA-20. I did not apply them, so unlike everything
above they are **unverified**: no test has run against them.

The first renders the label the other surfaces show, in the HTML preview's meta row, in place of the
bare snapshot name at line 2462:

```diff
--- a/backend/api/app.py
+++ b/backend/api/app.py
@@
-      <span style="font-size:12px;color:#64748b">Snapshot: {_esc(snapshot_release_label(record.aop_wiki_snapshot_version))}</span>
+      <span style="font-size:12px;color:#64748b">{_esc(label_text(record.source_ref or record.ker_structure, field="This record"))}</span>
```

with `from backend.synthesis.source_labels import label_text` beside the existing
`snapshot_release_label` import at line 31.

The second registers a loaded snapshot in the `snapshot_releases` table, so the checksum a record
quotes resolves to a release. `_try_load_snapshot` runs before the store exists, so the registration
belongs at the end of the startup hook that creates `_store` (line 85), not inside the loader:

```diff
--- a/backend/api/app.py
+++ b/backend/api/app.py
@@ the startup hook, after `_store = CausalityStore()`
+    if _snapshot is not None:
+        from backend.sources import snapshot_releases
+        try:
+            snapshot_releases.register(
+                _store.conn, _snapshot.source_ref(),
+                file_bytes=_snapshot.path.stat().st_size,
+                counts=_snapshot.entity_counts())
+        except Exception as exc:   # noqa: BLE001 - provenance is never fatal to startup
+            log.warning("Could not register the snapshot release: %s", exc)
```

A third surface NA-21 names, the docs page and the catalogue, is also in `app.py`. I did not draft it:
the docs page is prose that states what the export carries, and the right change there is a decision
about what that page says, not a mechanical insertion.


# New files, quoted in full

### `backend/sources/__init__.py`

```python
"""Provenance: where content came from, and what identity Ponder gave it.

``source_ref``      the block every derived record carries (NA-20)
``snapshot_releases`` the register of snapshots this instance has read (NA-20)
``identifiers``     one identifier scheme for every Ponder-minted entity (NF-12)
``forking``         editing an AOP-Wiki entity forks it (OD-14, NH-11)
"""

from .identifiers import (
    EntityKind, MalformedPonderId, format_local_id, guid_for, is_ponder_minted,
    next_local_id, parse_local_id, urn_for,
)
from .source_ref import (
    LEGACY_CHECKSUM_NOTE, UNSIGNED_FIELD_NOTE, PonderStatus, SourceKind,
    SourceRef, StubNotExportable, WikiStatus, source_ref_of,
)

__all__ = [
    "EntityKind", "LEGACY_CHECKSUM_NOTE", "MalformedPonderId", "PonderStatus",
    "SourceKind", "SourceRef", "StubNotExportable", "UNSIGNED_FIELD_NOTE",
    "WikiStatus", "format_local_id", "guid_for", "is_ponder_minted",
    "next_local_id", "parse_local_id", "source_ref_of", "urn_for",
]
```

### `backend/sources/identifiers.py`

```python
"""
One identifier scheme for every entity Ponder mints (NF-12).

Ponder already minted three kinds of identifier, each invented separately:
statement codes (``backend.store.statement_ids``), evaluation codes
(``backend.store.evaluation_ids``) and project codes
(``backend.store.project_ids``). They happen to share a shape. This module
states that shape, extends it to the kinds that had none — authored key events,
authored relationships, Ponder-assembled AOPs and catalogue method rows — and
gives every one of them the two forms an export needs: a URN and a GUID.

The shape::

    P K 0042
    │ │ └──── body: an allocated sequence, or digits derived from an immutable key
    │ └────── kind letter, one per kind of entity
    └──────── minted by Ponder

and the three forms one entity carries:

===============  ===================================  ==========================
form             example                              where it is used
===============  ===================================  ==========================
row id           ``9f1c…`` (UUID4)                    database key, never shown
local id         ``PK0042``                           what a person quotes
URN              ``urn:ponder:ke:PK0042``             exports, RDF, cross-links
GUID             ``uuid5`` of the URN                 AOP-Wiki XML ``@id``
===============  ===================================  ==========================

Three rules make the scheme usable as an identity rather than as decoration.

**Derived from nothing mutable.** A local id is allocated (statements,
projects, authored entities, method rows) or derived from a key that cannot
change (an evaluation's ``(ker_id, version)``). No title, status, rating or
membership enters an id, so an entity keeps the identity it was first cited
under.

**Never re-issued.** Allocation goes through the ``statement_id_seq`` table,
one row per prefix, in the single statement ``backend.store.project_ids``
already uses. A deleted entity does not return its number: re-issuing
``PK0042`` would silently repoint every reference to the first holder.

**A fork's id says nothing about its parent.** Editing an AOP-Wiki entity forks
it (OD-14, NH-11), and the fork is minted as an ordinary authored entity of the
same kind. The link to the wiki entity lives in ``SourceRef.derived_from``,
which can be read, corrected and renumbered; an id that encoded the parent
could do none of those, and would break on the day AOP-Wiki renumbers.

The GUID is ``uuid5`` over the URN, so it is deterministic: exporting the same
entity twice produces the same GUID, and two Ponder instances that mint the
same local id for different entities still collide — which is why the URN, and
therefore the GUID, is scoped to the instance through
:func:`set_instance_namespace` when an instance is given its own namespace.
"""

from __future__ import annotations

import re
import uuid
from enum import Enum

#: The fixed root namespace. Derived from the repository URL rather than typed
#: as a magic constant, so it can be recomputed by anyone reading this file.
PONDER_ROOT_NAMESPACE = uuid.uuid5(uuid.NAMESPACE_URL,
                                   "https://github.com/luiz-ladeira/ponder")

#: The namespace GUIDs are minted under. One deployment may set its own, so two
#: instances that both allocate ``PK0042`` do not export the same GUID.
_INSTANCE_NAMESPACE = PONDER_ROOT_NAMESPACE


def set_instance_namespace(seed: str | None) -> uuid.UUID:
    """Scope minted GUIDs to this instance. ``None`` restores the root."""
    global _INSTANCE_NAMESPACE
    _INSTANCE_NAMESPACE = (PONDER_ROOT_NAMESPACE if not seed
                           else uuid.uuid5(PONDER_ROOT_NAMESPACE, seed))
    return _INSTANCE_NAMESPACE


def instance_namespace() -> uuid.UUID:
    return _INSTANCE_NAMESPACE


class EntityKind(str, Enum):
    """Every kind of entity Ponder mints an identifier for.

    The value is the URN token. ``letter`` is the character after ``P`` in the
    local id.
    """
    STATEMENT = "statement"      # a grounded statement, in a run and in the bank
    EVALUATION = "evaluation"    # one stored version of one relationship
    PROJECT = "project"          # a project
    KEY_EVENT = "ke"             # a key event authored in Ponder, or forked
    RELATIONSHIP = "ker"         # a relationship authored in Ponder, or forked
    AOP = "aop"                  # an AOP assembled in Ponder, or forked
    METHOD = "method"            # a catalogue method row

    @property
    def letter(self) -> str:
        return _KIND_LETTERS[self]


_KIND_LETTERS: dict[EntityKind, str] = {
    EntityKind.STATEMENT: "S",
    EntityKind.EVALUATION: "E",
    EntityKind.PROJECT: "J",
    EntityKind.KEY_EVENT: "K",
    EntityKind.RELATIONSHIP: "R",
    EntityKind.AOP: "A",
    EntityKind.METHOD: "M",
}

_LETTER_KINDS: dict[str, EntityKind] = {v: k for k, v in _KIND_LETTERS.items()}

#: Kinds whose body is an allocated sequence, with the allocator prefix each
#: uses in ``statement_id_seq``. ``PJ`` is already allocated this way by
#: ``backend.store.project_ids``; the four below follow it unchanged.
ALLOCATED_KINDS: dict[EntityKind, str] = {
    EntityKind.PROJECT: "PJ",
    EntityKind.KEY_EVENT: "PK",
    EntityKind.RELATIONSHIP: "PR",
    EntityKind.AOP: "PA",
    EntityKind.METHOD: "PM",
}

#: Minimum width of an allocated body. Numbers widen past it, never wrap.
_ALLOCATED_WIDTH = 4

_LOCAL_ID = re.compile(r"^P([SEJKRAM])([A-Z0-9]{4,})$")

#: A statement in the Evidence bank is the same entity as the statement a run
#: extracted, so it keeps its ``PS…`` code there. The bank is a place a
#: statement is visible from, not a second kind of thing (plan §3, privacy lane).
BANK_KIND = EntityKind.STATEMENT


class MalformedPonderId(ValueError):
    """The string is not a Ponder-minted local identifier."""


def format_local_id(kind: EntityKind, body: str | int) -> str:
    """``(KEY_EVENT, 42) -> 'PK0042'``; a string body is used as given."""
    if isinstance(body, int):
        body = f"{body:0{_ALLOCATED_WIDTH}d}"
    local = f"P{kind.letter}{str(body).strip().upper()}"
    if not _LOCAL_ID.match(local):
        raise MalformedPonderId(f"{local!r} is not a well-formed Ponder id")
    return local


def parse_local_id(local_id: str) -> tuple[EntityKind, str]:
    """``'PK0042' -> (EntityKind.KEY_EVENT, '0042')``.

    Raises :class:`MalformedPonderId` rather than returning ``None``: a caller
    that cannot tell a malformed id from an unknown one tends to store it.
    """
    m = _LOCAL_ID.match((local_id or "").strip().upper())
    if not m:
        raise MalformedPonderId(f"{local_id!r} is not a Ponder local id")
    return _LETTER_KINDS[m.group(1)], m.group(2)


def is_ponder_minted(value: str | None) -> bool:
    """True for anything this scheme issued. An AOP-Wiki number is not."""
    try:
        parse_local_id(value or "")
        return True
    except MalformedPonderId:
        return False


def urn_for(local_id: str) -> str:
    """``'PK0042' -> 'urn:ponder:ke:PK0042'``."""
    kind, _ = parse_local_id(local_id)
    return f"urn:ponder:{kind.value}:{local_id.strip().upper()}"


def guid_for(local_id: str) -> str:
    """The deterministic GUID an export carries for this entity.

    AOP-Wiki's XSD requires a GUID on exported entities. A Ponder entity has no
    AOP-Wiki GUID, so one is minted here from the URN: stable across processes
    and re-exports, and distinct from any GUID AOP-Wiki issued.
    """
    return str(uuid.uuid5(_INSTANCE_NAMESPACE, urn_for(local_id)))


def next_local_id(conn, kind: EntityKind) -> str:
    """Allocate the next local id of *kind*, atomically on this connection.

    Same single statement ``backend.store.project_ids`` uses: read and write in
    one, so two concurrent creates cannot be handed the same number.
    """
    prefix = ALLOCATED_KINDS.get(kind)
    if prefix is None:
        raise MalformedPonderId(f"{kind.value} is derived, not allocated")
    row = conn.execute(
        "INSERT INTO statement_id_seq (prefix, next_value) VALUES (?, 2) "
        "ON CONFLICT (prefix) DO UPDATE SET next_value = next_value + 1 "
        "RETURNING next_value", [prefix]).fetchone()
    stored = conn.execute(
        "SELECT next_value FROM statement_id_seq WHERE prefix=?", [prefix]).fetchone()
    allocated = 1 if (row[0] == 2 and stored and stored[0] == 2) else row[0] - 1
    return format_local_id(kind, allocated)


def describe(local_id: str) -> dict:
    """Everything the scheme knows about one id, for display and for exports."""
    kind, body = parse_local_id(local_id)
    return {
        "local_id": local_id.strip().upper(),
        "kind": kind.value,
        "body": body,
        "allocated": kind in ALLOCATED_KINDS,
        "urn": urn_for(local_id),
        "guid": guid_for(local_id),
    }


__all__ = [
    "ALLOCATED_KINDS", "BANK_KIND", "EntityKind", "MalformedPonderId",
    "PONDER_ROOT_NAMESPACE", "describe", "format_local_id", "guid_for",
    "instance_namespace", "is_ponder_minted", "next_local_id",
    "parse_local_id", "set_instance_namespace", "urn_for",
]
```

### `backend/sources/source_ref.py`

```python
"""
Where one piece of content came from, carried on the record itself (NA-20).

Every derived record — a relationship, an AOP, a key event, anything a user
authored here — carries a :class:`SourceRef`: the source it was read from, the
release of that source, its sha256, when it was retrieved, and the Ponder
version that read it. Five facts, on the record, because a page footer saying
"snapshot 2026-10-01" cannot answer the question a reader actually asks, which
is where *this field* came from.

Two status systems travel with it and are never merged (plan §3.3):

* :class:`WikiStatus` is quoted as ingested and labelled with the snapshot it
  was ingested from. Ponder does not compute it, correct it or update it.
* :class:`PonderStatus` is local quality control: machine-drafted, human-edited,
  or checked in Ponder by a named person. It is never review, endorsement,
  validation or approval in the AOP-KB sense (plan §3.4, NH-22).

Merging them would produce exactly the claim the compliance layer forbids: a
Ponder sign-off rendered where a reader expects an OECD status.
"""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, model_validator

from backend.version import APP_VERSION

#: Rendered wherever a record predates the checksum being recorded. A legacy
#: record is not wrong, it is unverifiable, and those read differently.
LEGACY_CHECKSUM_NOTE = "snapshot checksum not recorded"

#: Rendered for a field no person has signed off in Ponder (NA-23).
UNSIGNED_FIELD_NOTE = "AI-drafted, not expert reviewed"


class SourceKind(str, Enum):
    """What produced the content, not how good it is."""
    AOPWIKI_SNAPSHOT = "aop-wiki-snapshot"      # pinned local XML export
    AOPWIKI_NATIVE = "aop-wiki-native-json"     # content-negotiated JSON feed
    PONDER_AUTHORED = "ponder-authored"         # authored in Ponder
    PONDER_FORK = "ponder-fork"                 # forked from a wiki entity
    LITERATURE = "literature"                   # Europe PMC full text
    STUB = "stub"                               # placeholder; never exportable

    @property
    def is_wiki_derived(self) -> bool:
        return self in (SourceKind.AOPWIKI_SNAPSHOT, SourceKind.AOPWIKI_NATIVE)


#: How a source is named to a reader. The snapshot and the live feed are both
#: AOP-Wiki, and a reader needs to know which one answered.
SOURCE_DISPLAY: dict[SourceKind, str] = {
    SourceKind.AOPWIKI_SNAPSHOT: "AOP-Wiki XML snapshot",
    SourceKind.AOPWIKI_NATIVE: "AOP-Wiki live JSON feed",
    SourceKind.PONDER_AUTHORED: "authored in Ponder",
    SourceKind.PONDER_FORK: "forked in Ponder from AOP-Wiki",
    SourceKind.LITERATURE: "open-access literature",
    SourceKind.STUB: "placeholder, no structure resolved",
}


class StubNotExportable(RuntimeError):
    """A record built on placeholder structure was offered for export.

    Refused rather than exported with a caveat: the export is a proposal for
    human submission to AOP-Wiki, and a proposal whose structure was never
    resolved proposes nothing.
    """


class WikiStatus(BaseModel):
    """AOP-Wiki's own status tags, quoted as ingested.

    Field names mirror the XML. Ponder never writes these values; it quotes
    them with the snapshot they were quoted from, so a reader can check them.
    """
    oecd_status: str = ""
    saaop_status: str = ""
    wiki_development_status: str = ""
    wiki_license: str = ""

    @classmethod
    def from_status_map(cls, status: dict[str, str] | None) -> "WikiStatus":
        s = status or {}
        return cls(
            oecd_status=str(s.get("oecd_status") or s.get("oecd-status") or ""),
            saaop_status=str(s.get("saaop_status") or s.get("saaop-status") or ""),
            wiki_development_status=str(
                s.get("wiki_development_status") or s.get("wiki-status") or ""),
            wiki_license=str(s.get("wiki_license") or s.get("wiki-license") or ""),
        )

    def is_empty(self) -> bool:
        return not any((self.oecd_status, self.saaop_status,
                        self.wiki_development_status, self.wiki_license))

    def label(self, release: str = "") -> str:
        """``wiki status: … per AOP-Wiki snapshot X``, or that none was given."""
        parts = [v for v in (self.oecd_status, self.saaop_status,
                             self.wiki_development_status) if v]
        body = "; ".join(parts) if parts else "no status recorded in the source"
        where = f" per AOP-Wiki snapshot {release}" if release else " per AOP-Wiki snapshot"
        return f"wiki status: {body}{where}"


class PonderStatus(BaseModel):
    """Local quality control on one field (NA-23).

    ``drafted_by`` says who produced the text; ``draft_hash`` pins which text
    was signed off. Editing after a sign-off changes the hash, which drops the
    sign-off: a signature that survived the text it signed would be a signature
    on something nobody read.
    """
    drafted_by: str = "llm"           # "llm" | "user" | "ingested"
    draft_hash: str = ""
    approved_in_ponder_by: str = ""
    approved_in_ponder_at: datetime | None = None

    @staticmethod
    def hash_of(text: str | None) -> str:
        return hashlib.sha256(str(text or "").encode("utf-8", "replace")).hexdigest()[:16]

    @classmethod
    def drafted(cls, text: str | None, *, by: str = "llm") -> "PonderStatus":
        return cls(drafted_by=by, draft_hash=cls.hash_of(text))

    def is_signed(self) -> bool:
        return bool(self.approved_in_ponder_by and self.approved_in_ponder_at)

    def sign_off(self, user: str, text: str | None) -> "PonderStatus":
        """Record that *user* checked this exact text, in Ponder."""
        self.draft_hash = self.hash_of(text)
        self.approved_in_ponder_by = user
        self.approved_in_ponder_at = datetime.now(UTC)
        return self

    def after_edit(self, text: str | None, *, by: str = "user") -> "PonderStatus":
        """Re-stamp for edited text. A sign-off does not survive the edit."""
        if self.hash_of(text) == self.draft_hash:
            return self
        self.draft_hash = self.hash_of(text)
        self.drafted_by = by
        self.approved_in_ponder_by = ""
        self.approved_in_ponder_at = None
        return self

    def label(self) -> str:
        """What a reader is told. Never 'reviewed', 'approved' or 'validated'
        without 'in Ponder' beside it (plan §3.4)."""
        if self.is_signed():
            when = self.approved_in_ponder_at.date().isoformat() if self.approved_in_ponder_at else ""
            stamp = f" on {when}" if when else ""
            return f"Ponder status: checked in Ponder by {self.approved_in_ponder_by}{stamp}"
        if self.drafted_by == "ingested":
            return "Ponder status: ingested unchanged, not edited in Ponder"
        if self.drafted_by == "user":
            return f"Ponder status: human-edited in Ponder; {UNSIGNED_FIELD_NOTE}"
        return f"Ponder status: machine-drafted; {UNSIGNED_FIELD_NOTE}"


class SourceRef(BaseModel):
    """The provenance block carried by every derived record."""
    source: SourceKind = SourceKind.AOPWIKI_SNAPSHOT
    #: The citable quarterly release date, e.g. ``2026-10-01``. Empty when the
    #: file's provenance was never recorded (a hand-placed snapshot).
    release_date: str = ""
    #: Full sha256 of the source file. Empty on a legacy record.
    sha256: str = ""
    #: When the source file was retrieved, not when this record was built.
    retrieved_at: datetime | None = None
    #: The Ponder version that read the source.
    platform_version: str = APP_VERSION
    source_url: str = ""
    #: For a fork (NH-11): the AOP-Wiki identifier this was derived from.
    derived_from: str = ""
    #: How that entity is named in the note, e.g. ``Event 386``. Kept beside
    #: the id because "Event 386" and "Relationship 386" are different things.
    derived_from_label: str = ""
    #: The URN of the Ponder-minted entity, when this record is one (NF-12).
    ponder_urn: str = ""
    wiki_status: WikiStatus = Field(default_factory=WikiStatus)
    ponder_status: PonderStatus = Field(default_factory=PonderStatus)
    #: The opaque content id (``sha256[:12]``) a pre-NA-20 row quoted, when one
    #: did. Kept for continuity of display; never presented as a checksum.
    legacy_content_id: str = ""

    @model_validator(mode="after")
    def _ingested_text_is_not_drafted(self) -> "SourceRef":
        """Content read from AOP-Wiki is ingested, never machine-drafted.

        The default ``PonderStatus`` says "machine-drafted" because most
        Ponder-held text is. Over a wiki-derived block that would be a false
        claim about who wrote it, so an untouched default is corrected here
        rather than at every construction site.
        """
        if self.source.is_wiki_derived and self.ponder_status == PonderStatus():
            self.ponder_status = PonderStatus(drafted_by="ingested")
        return self

    # ── constructors ─────────────────────────────────────────────────────────

    @classmethod
    def from_snapshot(cls, snapshot: Any, **kw: Any) -> "SourceRef":
        """Read the five fields off a loaded :class:`AopWikiSnapshot`."""
        meta = getattr(snapshot, "release_meta", None) or {}
        retrieved = meta.get("downloaded_at")
        if isinstance(retrieved, str):
            try:
                retrieved = datetime.fromisoformat(retrieved)
            except ValueError:
                retrieved = None
        return cls(
            source=SourceKind.AOPWIKI_SNAPSHOT,
            release_date=str(meta.get("release") or ""),
            sha256=str(getattr(snapshot, "sha256", "") or ""),
            retrieved_at=retrieved,
            source_url=str(meta.get("url") or ""),
            **kw,
        )

    @classmethod
    def legacy(cls, snapshot_version: str = "", **kw: Any) -> "SourceRef":
        """A record stored before provenance was captured.

        The content id (``sha256[:12]``) may survive on an old row, but the full
        digest, the release and the retrieval time do not, and a 12-character
        prefix is not a checksum. The ref is therefore built empty and renders
        through :data:`LEGACY_CHECKSUM_NOTE`, so it reads as unverifiable
        instead of reading as verified. ``snapshot_version`` is accepted and
        kept only as the content id a legacy row quoted.
        """
        kw.setdefault("ponder_status", PonderStatus(drafted_by="ingested"))
        ref = cls(source=SourceKind.AOPWIKI_SNAPSHOT, sha256="", release_date="",
                  retrieved_at=None, **kw)
        ref.legacy_content_id = str(snapshot_version or "")
        return ref

    @classmethod
    def stub(cls, reason: str = "", **kw: Any) -> "SourceRef":
        return cls(source=SourceKind.STUB, source_url=reason, **kw)

    @classmethod
    def authored(cls, *, by: str = "", urn: str = "", **kw: Any) -> "SourceRef":
        return cls(source=SourceKind.PONDER_AUTHORED, ponder_urn=urn,
                   ponder_status=PonderStatus(drafted_by="user" if by else "llm"),
                   **kw)

    def fork(self, *, wiki_id: str, urn: str, by: str = "") -> "SourceRef":
        """A fork of a wiki entity (NH-11): the wiki provenance is KEPT, and the
        source becomes a Ponder fork pointing back at it."""
        return SourceRef(
            source=SourceKind.PONDER_FORK,
            release_date=self.release_date, sha256=self.sha256,
            retrieved_at=self.retrieved_at, platform_version=APP_VERSION,
            source_url=self.source_url, derived_from=str(wiki_id),
            ponder_urn=urn,
            derived_from_label=self.derived_from_label,
            wiki_status=self.wiki_status.model_copy(deep=True),
            ponder_status=PonderStatus(drafted_by="user" if by else "llm"),
        )

    # ── reading ──────────────────────────────────────────────────────────────

    @property
    def is_stub(self) -> bool:
        return self.source is SourceKind.STUB

    @property
    def is_legacy(self) -> bool:
        """No checksum was recorded for the source this record was built from."""
        return not self.sha256 and not self.is_stub and self.source.is_wiki_derived

    def checksum_prefix(self) -> str:
        return self.sha256[:12] if self.sha256 else ""

    def checksum_display(self) -> str:
        return f"sha256 {self.checksum_prefix()}" if self.sha256 else LEGACY_CHECKSUM_NOTE

    def release_display(self) -> str:
        if self.release_date == "nightly":
            return "rolling nightly export (not a pinned quarterly release)"
        if self.release_date:
            return f"{self.release_date} quarterly release"
        if self.source.is_wiki_derived:
            return "release date not recorded"
        return ""

    def retrieved_display(self) -> str:
        if self.retrieved_at is None:
            return "retrieval time not recorded"
        return f"retrieved {self.retrieved_at.date().isoformat()}"

    def exportable(self) -> bool:
        return not self.is_stub

    def assert_exportable(self, what: str = "this record") -> None:
        if self.is_stub:
            raise StubNotExportable(
                f"{what} rests on placeholder AOP-Wiki structure "
                "(no snapshot resolved it), so it cannot be exported. Load an "
                "AOP-Wiki snapshot in Settings and re-resolve the structure."
            )

    def vendor_note(self, entity_label: str = "") -> str:
        """The note a forked entity carries into the export (NH-11)."""
        if self.source is not SourceKind.PONDER_FORK:
            return ""
        where = self.release_date or self.checksum_prefix() or "snapshot not recorded"
        label = entity_label or self.derived_from_label or f"Event {self.derived_from}"
        return f"proposed revision of {label} (snapshot {where})"


def source_ref_of(obj: Any) -> SourceRef | None:
    """The ref carried by a record, or ``None`` for one that carries none.

    A :class:`SourceRef` passed straight in is returned as itself, so callers
    can hand over either the record or the block without branching.
    """
    if isinstance(obj, SourceRef):
        return obj
    ref = getattr(obj, "source_ref", None)
    if isinstance(ref, SourceRef):
        return ref
    structure = getattr(obj, "structure", None)
    if structure is not None:
        ref = getattr(structure, "source_ref", None)
        if isinstance(ref, SourceRef):
            return ref
    return None


__all__ = [
    "LEGACY_CHECKSUM_NOTE", "PonderStatus", "SOURCE_DISPLAY", "SourceKind",
    "SourceRef", "StubNotExportable", "UNSIGNED_FIELD_NOTE", "WikiStatus",
    "source_ref_of",
]
```

### `backend/sources/snapshot_releases.py`

```python
"""
The register of AOP-Wiki snapshots this instance has read (NA-20).

A record says which snapshot it was built from. This table says what that
snapshot was: its release date, its full sha256, where it came from, when it
was retrieved, how large it was and how many entities it held. Without it, a
checksum on a record is a number nobody can resolve; with it, a reader can ask
whether two records were built from the same release and whether that release
is still the pinned quarterly.

Rows are append-only and keyed on the sha256, because the digest IS the
identity of a snapshot file. Two downloads of the same quarterly produce one
row; a re-download of a changed nightly produces a second, and the records
built from each keep pointing at the right one.

The DDL lives here rather than in ``backend/store/db.py`` so the register
travels with the provenance code that writes it; the store opens it with the
same unconditional ``CREATE TABLE IF NOT EXISTS`` it uses for every other
table (see ``ensure_table``).
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from .source_ref import SourceKind, SourceRef

SNAPSHOT_RELEASES_DDL = """
CREATE TABLE IF NOT EXISTS snapshot_releases (
    sha256              VARCHAR PRIMARY KEY,
    release_date        VARCHAR,
    source              VARCHAR NOT NULL,
    source_url          VARCHAR,
    retrieved_at        TIMESTAMP,
    platform_version    VARCHAR,
    file_bytes          BIGINT,
    n_key_events        INTEGER,
    n_relationships     INTEGER,
    n_aops              INTEGER,
    first_registered_at TIMESTAMP
)
"""


def ensure_table(conn) -> None:
    conn.execute(SNAPSHOT_RELEASES_DDL)


def register(conn, ref: SourceRef, *, file_bytes: int | None = None,
             counts: dict[str, int] | None = None) -> bool:
    """Record this snapshot, once. Returns True when a row was inserted.

    A second call for the same digest updates nothing: the file is what it is,
    and a later retrieval of an identical file does not change what the records
    built from the first retrieval were built from.
    """
    if not ref.sha256:
        return False
    ensure_table(conn)
    seen = conn.execute("SELECT 1 FROM snapshot_releases WHERE sha256=?",
                        [ref.sha256]).fetchone()
    if seen:
        return False
    c = counts or {}
    conn.execute(
        "INSERT INTO snapshot_releases (sha256, release_date, source, source_url, "
        "retrieved_at, platform_version, file_bytes, n_key_events, "
        "n_relationships, n_aops, first_registered_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        [ref.sha256, ref.release_date, ref.source.value, ref.source_url,
         ref.retrieved_at, ref.platform_version, file_bytes,
         c.get("key_events"), c.get("relationships"), c.get("aops"),
         datetime.now(UTC)],
    )
    return True


def lookup(conn, sha256: str) -> SourceRef | None:
    """The ref for a digest a record quotes, or ``None`` if unregistered."""
    if not sha256:
        return None
    ensure_table(conn)
    row = conn.execute(
        "SELECT sha256, release_date, source, source_url, retrieved_at, "
        "platform_version FROM snapshot_releases WHERE sha256=?",
        [sha256]).fetchone()
    if not row:
        return None
    return SourceRef(
        sha256=row[0], release_date=row[1] or "",
        source=SourceKind(row[2]), source_url=row[3] or "",
        retrieved_at=row[4], platform_version=row[5] or "",
    )


def known_releases(conn) -> list[dict[str, Any]]:
    """Every snapshot this instance has read, newest retrieval first."""
    ensure_table(conn)
    rows = conn.execute(
        "SELECT sha256, release_date, source, source_url, retrieved_at, "
        "platform_version, file_bytes, n_key_events, n_relationships, n_aops, "
        "first_registered_at FROM snapshot_releases "
        "ORDER BY COALESCE(retrieved_at, first_registered_at) DESC").fetchall()
    keys = ("sha256", "release_date", "source", "source_url", "retrieved_at",
            "platform_version", "file_bytes", "n_key_events", "n_relationships",
            "n_aops", "first_registered_at")
    return [dict(zip(keys, r)) for r in rows]


__all__ = ["SNAPSHOT_RELEASES_DDL", "ensure_table", "known_releases", "lookup",
           "register"]
```

### `backend/sources/forking.py`

```python
"""
Editing an AOP-Wiki entity forks it (OD-14, NH-11).

An AOP-Wiki key event or relationship read from a snapshot is not Ponder's to
edit. A user who changes one gets a new local entity instead: it carries a
Ponder identifier from the NF-12 scheme, a GUID minted from that identifier,
``source=Other``, and a note saying which AOP-Wiki entity it proposes a
revision of, read from which snapshot. The ingested structure is untouched —
``fork_*`` deep-copies before it changes anything, so the object the snapshot
produced serialises byte-identically after a fork.

Why a fork rather than an edit:

* The wiki entity is content AOP-Wiki published under its own identifier and
  its own licence. Editing it in place would leave a record claiming to be
  AOP-Wiki KE 386 while holding text AOP-Wiki never published.
* Round-tripping needs the original. A proposal to revise KE 386 is only
  readable against the KE 386 it was derived from.
* Exports are proposals for human submission (plan §3.5). A proposal names
  what it proposes to change.
"""

from __future__ import annotations

from typing import TypeVar

from backend.models.xsd_types import KERStructure, KeyEventStructure

from .identifiers import EntityKind, guid_for, urn_for
from .source_ref import SourceKind, SourceRef

#: The XSD ``source`` enumeration value for anything not published by AOP-Wiki.
FORK_SOURCE = "Other"

T = TypeVar("T", KeyEventStructure, KERStructure)


def _fork_common(structure: T, *, kind: EntityKind, local_id: str,
                 label: str, by: str) -> T:
    """Deep-copy *structure* and re-identify the copy as a Ponder entity."""
    wiki_id = (getattr(structure, "aop_wiki_id", None) or structure.id or "")
    base = getattr(structure, "source_ref", None) or SourceRef(
        source=SourceKind.AOPWIKI_SNAPSHOT,
        sha256="", release_date="",
    )
    forked = structure.model_copy(deep=True)
    urn = urn_for(local_id)
    ref = base.fork(wiki_id=str(wiki_id), urn=urn, by=by)
    ref.derived_from_label = f"{label} {wiki_id}" if wiki_id else label
    forked.source_ref = ref
    #: The XSD ``@id``: a GUID of Ponder's own, never the AOP-Wiki GUID. Two
    #: entities carrying one GUID is the failure this prevents.
    forked.id = guid_for(local_id)
    forked.aop_wiki_id = None
    forked.source = FORK_SOURCE
    forked.source_internal_id = local_id
    forked.uri = urn
    return forked


def fork_key_event(structure: KeyEventStructure, *, local_id: str,
                   by: str = "") -> KeyEventStructure:
    """A local key event proposing a revision of an AOP-Wiki key event."""
    return _fork_common(structure, kind=EntityKind.KEY_EVENT,
                        local_id=local_id, label="Event", by=by)


def fork_relationship(structure: KERStructure, *, local_id: str,
                      by: str = "") -> KERStructure:
    """A local relationship proposing a revision of an AOP-Wiki relationship."""
    return _fork_common(structure, kind=EntityKind.RELATIONSHIP,
                        local_id=local_id, label="Relationship", by=by)


def is_fork(structure) -> bool:
    ref = getattr(structure, "source_ref", None)
    return bool(ref) and ref.source is SourceKind.PONDER_FORK


def fork_note(structure) -> str:
    """The vendor note a forked entity carries into the export."""
    ref = getattr(structure, "source_ref", None)
    return ref.vendor_note() if ref is not None else ""


__all__ = ["FORK_SOURCE", "fork_key_event", "fork_note", "fork_relationship",
           "is_fork"]
```

### `backend/sources/register.py`

```python
"""
The sources register, read from ``docs/SOURCES.yaml`` (NF-02).

One list of what Ponder reads, cites, vendors or applies a rule from, with the
version, licence, access date and checksum of each. It exists so a reader can
check a claim Ponder makes about a source without reading the code, and so an
attribution file cannot name something the register does not hold.

The register is DATA. This module only reads it and states what a complete
entry is; the content lives beside the documentation it describes.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

#: Fields every entry states. ``checksum`` is required only where the source is
#: a file Ponder pins, which the entry declares with ``checksum_applicable``.
REQUIRED_FIELDS = ("name", "identifier", "version", "licence", "access_date",
                   "used_for", "verified")

#: How well a source was checked. "summary" is its own value because a citation
#: drawn from a summary of a document is not a citation of the document.
VERIFICATION_LEVELS = ("full", "partial", "summary", "none")

REGISTER_PATH = Path(__file__).resolve().parents[2] / "docs" / "SOURCES.yaml"


def load(path: Path | None = None) -> dict[str, Any]:
    import yaml

    data = yaml.safe_load((path or REGISTER_PATH).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "sources" not in data:
        raise ValueError("the sources register has no 'sources' list")
    return data


def entries(path: Path | None = None) -> list[dict[str, Any]]:
    return list(load(path)["sources"])


def incomplete_entries(path: Path | None = None) -> list[tuple[str, str]]:
    """``(source name, what is missing)`` for every entry that is not complete."""
    problems: list[tuple[str, str]] = []
    for entry in entries(path):
        name = str(entry.get("name") or "<unnamed>")
        for field in REQUIRED_FIELDS:
            if not entry.get(field):
                problems.append((name, f"missing {field}"))
        if entry.get("verified") not in VERIFICATION_LEVELS:
            problems.append((name, f"verified={entry.get('verified')!r} is not one "
                                   f"of {', '.join(VERIFICATION_LEVELS)}"))
        if (entry.get("checksum_applicable") and entry.get("checksum") is None
                and not entry.get("checksum_pending")):
            problems.append((name, "pins a file but records no checksum"))
    return problems


def pending_checksums(path: Path | None = None) -> list[tuple[str, str]]:
    """Sources that will be pinned, with the reason they are not pinned yet.

    A source Ponder will depend on but has not yet fixed to a digest is a known
    gap, not a complete entry. It is declared here rather than left to a blank
    field, which reads the same as "no checksum applies".
    """
    return [(str(e.get("name", "")), str(e.get("checksum_pending", "")))
            for e in entries(path)
            if e.get("checksum_applicable") and e.get("checksum") is None]


def names(path: Path | None = None) -> set[str]:
    return {str(e.get("name", "")) for e in entries(path)}


def unregistered_names(attributions: list[str], path: Path | None = None) -> list[str]:
    """Names in an attribution file that the register does not hold."""
    known = names(path)
    return [n for n in attributions if n and n not in known]


__all__ = ["REGISTER_PATH", "REQUIRED_FIELDS", "VERIFICATION_LEVELS", "entries",
           "incomplete_entries", "load", "names", "pending_checksums",
           "unregistered_names"]
```

### `backend/synthesis/source_labels.py`

```python
"""
One source label, consumed by every renderer (NA-21).

Every surface that shows AOP-Wiki-derived content shows where that content came
from: the source, the release, the checksum prefix, the retrieval time, and the
two statuses — AOP-Wiki's own, quoted as ingested, and Ponder's, which is local
quality control. The labels are per field and per block, never once per page: a
page footer naming a snapshot tells a reader nothing about the paragraph in
front of them, which may have been drafted here.

The label text is built in exactly one place so the Markdown report, the HTML
KER page, the HTML AOP page, the XML export, the ZIP bundles, the API payloads,
the docs page and the catalogue cannot drift apart. The renderers differ only
in how they wrap it: :func:`label_md`, :func:`label_html`, :func:`label_attrs`.

Two rules this module enforces by construction:

* ``wiki_status`` and ``ponder_status`` are rendered as two labelled clauses
  and are never concatenated into one status string (plan §3.3).
* A block that mixes AOP-Wiki text with Ponder text carries both labels, each
  naming what it covers (:func:`block_label`). One label over mixed content
  would attribute all of it to whichever source was named.
"""

from __future__ import annotations

import html as _html
from collections.abc import Sequence
from typing import Any

from backend.sources.source_ref import (
    LEGACY_CHECKSUM_NOTE,
    SOURCE_DISPLAY,
    PonderStatus,
    SourceKind,
    SourceRef,
)

#: Rendered where a record carries no provenance block at all.
NO_SOURCE_RECORDED = f"Source: not recorded; {LEGACY_CHECKSUM_NOTE}"

#: Introduces the two labels of a mixed block.
MIXED_BLOCK_NOTE = "This block mixes AOP-Wiki text with text produced in Ponder."

#: The CSS class every HTML label carries, so one rule styles all of them.
LABEL_CLASS = "ponder-source-label"


def _ref_of(obj: Any) -> SourceRef | None:
    if isinstance(obj, SourceRef):
        return obj
    ref = getattr(obj, "source_ref", None)
    if isinstance(ref, SourceRef):
        return ref
    structure = getattr(obj, "structure", None)
    if structure is not None:
        ref = getattr(structure, "source_ref", None)
        if isinstance(ref, SourceRef):
            return ref
    return None


def source_clause(ref: SourceRef) -> str:
    """Source, release, checksum prefix and retrieval time, in that order."""
    parts = [SOURCE_DISPLAY.get(ref.source, ref.source.value)]
    release = ref.release_display()
    if release:
        parts.append(release)
    if ref.source.is_wiki_derived or ref.source is SourceKind.PONDER_FORK:
        # The checksum identifies the source FILE. Content drafted in Ponder has
        # no source file, so the "not recorded" sentence would be read as a gap
        # in provenance where there is nothing to record.
        parts.append(ref.checksum_display())
        parts.append(ref.retrieved_display())
    elif ref.source is SourceKind.STUB:
        parts.append("no structure was resolved; this record cannot be exported")
    if ref.derived_from:
        parts.append(f"derived from AOP-Wiki {ref.derived_from}")
    return "Source: " + ", ".join(parts)


def status_clauses(ref: SourceRef) -> tuple[str, str]:
    """The two statuses, separately. They are never joined into one string."""
    return ref.wiki_status.label(ref.release_date), ref.ponder_status.label()


def label_text(obj: Any, *, field: str = "") -> str:
    """The whole label for one field or block, as plain text.

    ``obj`` may be a :class:`SourceRef`, anything carrying ``source_ref``, or
    anything whose ``structure`` carries one. ``None`` and a record with no
    block render :data:`NO_SOURCE_RECORDED`, which is what a legacy row shows.
    """
    ref = _ref_of(obj)
    head = f"{field} — " if field else ""
    if ref is None:
        return (head + NO_SOURCE_RECORDED + "; "
                + PonderStatus(drafted_by="ingested").label())
    wiki, ponder = status_clauses(ref)
    clauses = [source_clause(ref)]
    if ref.source.is_wiki_derived or ref.source is SourceKind.PONDER_FORK:
        clauses.append(wiki)
    clauses.append(ponder)
    return head + "; ".join(clauses)


def label_md(obj: Any, *, field: str = "", prefix: str = "") -> str:
    """One italic Markdown line. ``prefix`` lets a caller quote it in a table."""
    return f"{prefix}*{label_text(obj, field=field)}*"


def label_html(obj: Any, *, field: str = "", tag: str = "div") -> str:
    """One HTML element, carrying the facts as data attributes as well as text.

    The attributes let a reader's tooling read the provenance without parsing
    the sentence, which matters for an export someone else has to check.
    """
    ref = _ref_of(obj)
    attrs = {"class": LABEL_CLASS}
    if ref is not None:
        attrs.update({f"data-{k}": v for k, v in label_attrs(ref).items() if v})
    rendered = " ".join(f'{k}="{_html.escape(str(v), quote=True)}"'
                        for k, v in attrs.items())
    return (f"<{tag} {rendered}>{_html.escape(label_text(obj, field=field))}"
            f"</{tag}>")


def label_attrs(ref: SourceRef | None) -> dict[str, str]:
    """The label as machine-readable fields, for XML and JSON payloads."""
    if ref is None:
        return {"source": "not-recorded", "checksum": LEGACY_CHECKSUM_NOTE}
    wiki, ponder = status_clauses(ref)
    return {
        "source": ref.source.value,
        "release-date": ref.release_date,
        "checksum": ref.checksum_prefix() or LEGACY_CHECKSUM_NOTE,
        "retrieved-at": ref.retrieved_at.isoformat() if ref.retrieved_at else "",
        "platform-version": ref.platform_version,
        "derived-from": ref.derived_from,
        "wiki-status": wiki,
        "ponder-status": ponder,
    }


def block_label(refs: Sequence[Any], *, fields: Sequence[str] = ()) -> str:
    """The label for a block whose content came from more than one source.

    Each distinct source gets its own line, naming what it covers. Where the
    caller knows which field came from which source it passes ``fields``,
    positionally.
    """
    seen: list[tuple[str, SourceRef | None]] = []
    for i, obj in enumerate(refs):
        ref = _ref_of(obj)
        key = (ref.model_dump_json() if ref is not None else "none")
        if any(key == k for k, _ in seen):
            continue
        seen.append((key, ref))
    labels = []
    for i, (_, ref) in enumerate(seen):
        field = fields[i] if i < len(fields) else ""
        labels.append(label_text(ref, field=field))
    if len(labels) <= 1:
        return labels[0] if labels else NO_SOURCE_RECORDED
    return MIXED_BLOCK_NOTE + " " + " | ".join(labels)


def block_label_md(refs: Sequence[Any], *, fields: Sequence[str] = ()) -> str:
    return f"*{block_label(refs, fields=fields)}*"


def block_label_html(refs: Sequence[Any], *, fields: Sequence[str] = (),
                     tag: str = "div") -> str:
    text = block_label(refs, fields=fields)
    return f'<{tag} class="{LABEL_CLASS}">{_html.escape(text)}</{tag}>'


__all__ = [
    "LABEL_CLASS", "MIXED_BLOCK_NOTE", "NO_SOURCE_RECORDED", "block_label",
    "block_label_html", "block_label_md", "label_attrs", "label_html",
    "label_md", "label_text", "source_clause", "status_clauses",
]
```

### `backend/synthesis/policy_text.py`

```python
"""
The fixed statements Ponder renders about what it is (NH-22, TX-01).

One constant, rendered on every page, report and XML ``vendor-specific`` block,
and one scanner that holds the rule the constant exists to protect: the words
that carry authority in the AOP-KB — endorsed, reviewed, approved, validated —
appear in Ponder output only inside a value quoted from AOP-Wiki, or qualified
with "in Ponder". A Ponder sign-off is local quality control and says nothing
about the AOP-KB process (plan §3.4).

This module holds TEXT, not behaviour. It lives under ``synthesis`` because
every renderer imports it; TX-01 may move it beside the rest of the policy
copy, and nothing here depends on where it sits.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence

#: NH-22. Rendered verbatim, on every surface. Not reworded per renderer.
INDEPENDENCE_STATEMENT = (
    "Ponder is an independent third-party tool, not part of AOP-Wiki or the "
    "AOP-KB. AI-generated or AI-assisted content here has no authoritative "
    "status unless it goes through expert review in the AOP-KB process."
)

#: What an export is. Ponder never writes to AOP-Wiki (plan §3.5, NA-22).
EXPORT_IS_A_PROPOSAL = (
    "This export is a proposal for a human to submit through AOP-Wiki's own "
    "author interface. Ponder does not write to AOP-Wiki."
)

#: The words that must never stand unqualified over Ponder-produced content.
AUTHORITY_WORDS: tuple[str, ...] = ("endorsed", "reviewed", "approved", "validated")

#: What qualifies an occurrence: Ponder's own scope, stated right beside it.
QUALIFIER = "in ponder"

#: How far after the word the qualifier may sit ("checked in Ponder by X" has
#: the qualifier immediately after; "approved in Ponder on 2026-12-09" too).
_QUALIFIER_WINDOW = 24

#: A negated occurrence makes the opposite claim and is always admissible:
#: "AI-drafted, not expert reviewed" is the sentence NA-23 mandates.
_NEGATORS = ("not ", "never ", "no ", "without ", "cannot be ", "is not ")
_NEGATOR_WINDOW = 28

_WORD = re.compile("|".join(rf"\b{w}\b" for w in AUTHORITY_WORDS), re.IGNORECASE)


def _is_quoted_value(text: str, start: int, end: int,
                     quoted_values: Iterable[str]) -> bool:
    """True when the occurrence falls inside a value quoted from AOP-Wiki."""
    for value in quoted_values:
        v = (value or "").strip()
        if not v:
            continue
        idx = text.find(v)
        while idx != -1:
            if idx <= start and end <= idx + len(v):
                return True
            idx = text.find(v, idx + 1)
    return False


def unqualified_authority_words(
    text: str, *, quoted_values: Sequence[str] = (),
) -> list[tuple[str, str]]:
    """Every occurrence that claims authority Ponder does not have.

    Returns ``(word, context)`` pairs, empty when the text is compliant. An
    occurrence is admissible when it is negated, when "in Ponder" follows it
    closely, or when it sits inside one of ``quoted_values`` — the AOP-Wiki
    status strings the caller ingested and is quoting.
    """
    body = text or ""
    low = body.lower()
    findings: list[tuple[str, str]] = []
    for m in _WORD.finditer(body):
        start, end = m.start(), m.end()
        after = low[end:end + _QUALIFIER_WINDOW]
        if QUALIFIER in after:
            continue
        before = low[max(0, start - _NEGATOR_WINDOW):start]
        if any(n in before for n in _NEGATORS):
            continue
        if _is_quoted_value(body, start, end, quoted_values):
            continue
        findings.append((m.group(0), body[max(0, start - 60):end + 60].strip()))
    return findings


def assert_no_unqualified_authority_words(
    text: str, *, quoted_values: Sequence[str] = (), where: str = "output",
) -> None:
    """Raise when *text* claims AOP-KB authority for Ponder content."""
    bad = unqualified_authority_words(text, quoted_values=quoted_values)
    if bad:
        detail = "; ".join(f"{w!r} in …{ctx}…" for w, ctx in bad)
        raise AssertionError(
            f"{where} uses an authority word without 'in Ponder' and outside a "
            f"quoted AOP-Wiki value: {detail}")


__all__ = [
    "AUTHORITY_WORDS", "EXPORT_IS_A_PROPOSAL", "INDEPENDENCE_STATEMENT",
    "QUALIFIER", "assert_no_unqualified_authority_words",
    "unqualified_authority_words",
]
```

### `backend/vocab/__init__.py`

```python
"""One vocabulary module and generator (NO-01, NO-02).

``terms``     the controlled vocabularies, stated once
``generate``  emits the Python enums, the TypeScript types and the prompt lists
``generated`` the emitted files, committed and checked for staleness by a test
"""

from .terms import (
    CONFIDENCE_CROSSWALK, SCHEMES, Concept, Scheme, as_confidence, notations,
    prompt_enum_list, scheme,
)

__all__ = ["CONFIDENCE_CROSSWALK", "Concept", "SCHEMES", "Scheme",
           "as_confidence", "notations", "prompt_enum_list", "scheme"]
```

### `backend/vocab/terms.py`

```python
"""
The controlled vocabularies, stated once (NO-01, NO-02).

Every status, level, origin and kind Ponder uses is defined here, in a
SKOS-shaped structure: a concept scheme with a source, and concepts carrying a
notation (the exact string that goes into data and into the XML), a label and a
definition. The Python enums, the TypeScript types and the enum lists in the
prompts are GENERATED from this (``backend.vocab.generate``), so the three
cannot drift and a term cannot be added in one of them alone.

Two rules the data encodes:

* A scheme whose source is the AOP-Wiki XSD is CLOSED and ordered. Its concepts
  are the XSD enumeration, in the XSD's order, and nothing may extend it. The
  test suite compares the scheme against ``schema/aop-wiki.xsd`` itself.
* Two confidence schemes exist and stay separate. ``confidence`` is the
  Handbook rating (High / Moderate / Low / Not Specified); ``evidence_confidence``
  describes the evidence base behind a call (High / Moderate / Low /
  Insufficient). They share three notations and differ in the fourth, which is
  exactly why they were mistaken for duplicates. :data:`CONFIDENCE_CROSSWALK`
  documents the mapping between them; merging them would make "the evidence is
  insufficient" indistinguishable from "the call is Not Specified", and those
  are different findings.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Concept:
    notation: str        # the exact string stored and exported
    label: str           # how it is shown
    definition: str      # what it means, in one sentence


@dataclass(frozen=True)
class Scheme:
    key: str
    title: str
    source: str          # where the vocabulary comes from
    closed: bool         # True when nothing may extend it
    enum_name: str       # the Python/TS type generated from it
    concepts: tuple[Concept, ...] = field(default_factory=tuple)

    @property
    def notations(self) -> tuple[str, ...]:
        return tuple(c.notation for c in self.concepts)


XSD = "schema/aop-wiki.xsd"
PONDER = "Ponder, this module"

SCHEMES: dict[str, Scheme] = {
    "confidence": Scheme(
        key="confidence", title="Confidence level", source=XSD, closed=True,
        enum_name="ConfidenceLevel",
        concepts=(
            Concept("High", "High", "The Handbook's High descriptor for this consideration."),
            Concept("Moderate", "Moderate", "The Handbook's Moderate descriptor."),
            Concept("Low", "Low", "The Handbook's Low descriptor."),
            Concept("Not Specified", "Not Specified",
                    "No call was made; the field is unrated, not rated weak."),
        )),
    "evidence_confidence": Scheme(
        key="evidence_confidence", title="Evidence confidence", source=PONDER,
        closed=True, enum_name="EvidenceConfidence",
        concepts=(
            Concept("High", "High", "The evidence base behind the call is strong."),
            Concept("Moderate", "Moderate", "The evidence base is adequate."),
            Concept("Low", "Low", "The evidence base is thin."),
            Concept("Insufficient", "Insufficient",
                    "Fewer independent sources than the threshold; the call rests on too little."),
        )),
    "biological_level": Scheme(
        key="biological_level", title="Biological organization level", source=XSD,
        closed=True, enum_name="BiologicalOrganizationLevel",
        concepts=tuple(Concept(n, n, f"The {n.lower()} rung of the biological organization ladder.")
                       for n in ("Molecular", "Organelle", "Cellular", "Tissue",
                                 "Organ", "Organ System", "Individual",
                                 "Population", "Species", "Communities",
                                 "Ecosystem", "Biosphere"))),
    "ker_detail_level": Scheme(
        key="ker_detail_level", title="Relationship detail level", source=XSD,
        closed=True, enum_name="KERDetailLevel",
        concepts=tuple(Concept(n, n, f"AOP-Wiki detail level {n}.")
                       for n in ("Hypothetical", "One to One", "Proportional",
                                 "Threshold", "Response-Response"))),
    "key_event_role": Scheme(
        key="key_event_role", title="Key event role", source=XSD, closed=True,
        enum_name="KeyEventRole",
        concepts=(Concept("MIE", "MIE", "Molecular initiating event."),
                  Concept("KE", "KE", "Intermediate key event."),
                  Concept("AO", "AO", "Adverse outcome."))),
    "adjacency": Scheme(
        key="adjacency", title="Adjacency", source=XSD, closed=True,
        enum_name="Adjacency",
        concepts=(Concept("adjacent", "adjacent",
                          "The relationship joins two consecutive key events of this AOP."),
                  Concept("non-adjacent", "non-adjacent",
                          "The relationship skips at least one key event of this AOP."))),
    "review_status": Scheme(
        key="review_status", title="Statement status", source=PONDER, closed=True,
        enum_name="StatementStatus",
        concepts=(Concept("pending", "pending", "Extracted, not yet adjudicated."),
                  Concept("accepted", "accepted", "Accepted into the scored evidence."),
                  Concept("rejected", "rejected",
                          "Excluded from scoring and never deleted, for the audit trail."))),
    "run_state": Scheme(
        key="run_state", title="Relationship run state", source=PONDER, closed=True,
        enum_name="LinkStatus",
        concepts=(Concept("pending", "pending", "Not started."),
                  Concept("running", "running", "An assessment is running."),
                  Concept("done", "done", "Assessed and stored."),
                  Concept("failed", "failed", "The run failed."),
                  Concept("cancelled", "cancelled", "The user stopped the run."))),
    "authored_origin": Scheme(
        key="authored_origin", title="Entity origin", source=PONDER, closed=True,
        enum_name="AuthoredOrigin",
        concepts=(Concept("aopwiki", "AOP-Wiki", "Read from the AOP-Wiki record."),
                  Concept("user", "user-authored", "Authored in Ponder."))),
    "level_origin": Scheme(
        key="level_origin", title="Where a level came from", source=PONDER,
        closed=True, enum_name="LevelOrigin",
        concepts=(Concept("aopwiki", "read from AOP-Wiki", "A lookup."),
                  Concept("inferred", "inferred", "The tool's guess, recorded as one."),
                  Concept("user", "placed by a user", "A person's judgement."))),
    "polarity": Scheme(
        key="polarity", title="Statement polarity", source=PONDER, closed=True,
        enum_name="StatementPolarity",
        concepts=(Concept("supporting", "supporting", "The passage supports the claim."),
                  Concept("counter", "counter-evidence",
                          "The passage weighs against the claim."))),
    "study_type": Scheme(
        key="study_type", title="Study type", source=PONDER, closed=False,
        enum_name="StudyType",
        concepts=tuple(Concept(n, n, f"Source paper type: {n}.") for n in (
            "experimental — randomized controlled trial",
            "experimental — clinical trial",
            "experimental — in vivo",
            "experimental — in vitro",
            "in silico",
            "observational",
            "case report",
            "systematic review",
            "meta-analysis",
            "narrative review",
            "practice guideline",
        ))),
}

#: How the two confidence schemes relate. Documented, not merged: the mapping
#: is lossy in one direction, and the direction it is lossy in is the one that
#: would silently turn "too little evidence to call" into "called Not
#: Specified".
CONFIDENCE_CROSSWALK: dict[str, str] = {
    "High": "High",
    "Moderate": "Moderate",
    "Low": "Low",
    "Insufficient": "Not Specified",
}


def scheme(key: str) -> Scheme:
    return SCHEMES[key]


def notations(key: str) -> tuple[str, ...]:
    return SCHEMES[key].notations


def prompt_enum_list(key: str) -> str:
    """The term list as a prompt fragment, so a prompt cannot invent a value."""
    return " | ".join(f'"{n}"' for n in notations(key))


def as_confidence(evidence_confidence: str) -> str:
    """Map an evidence-confidence value onto the Handbook rating vocabulary."""
    return CONFIDENCE_CROSSWALK[evidence_confidence]


__all__ = ["CONFIDENCE_CROSSWALK", "Concept", "SCHEMES", "Scheme",
           "as_confidence", "notations", "prompt_enum_list", "scheme"]
```

### `backend/vocab/generate.py`

```python
"""
The generator (NO-01): one vocabulary, three emitted artefacts.

``python -m backend.vocab.generate`` writes the Python enums, the TypeScript
types and the prompt enum lists from :mod:`backend.vocab.terms`. The outputs
are committed, and a test regenerates them in memory and fails if the committed
copies differ, so a term added to the data and not regenerated is caught.

The TypeScript file is emitted under ``backend/vocab/generated/`` beside the
Python one. NO-01's eventual home for it is ``frontend/src/generated/``; moving
it is a one-line change to :data:`TS_PATH` and is the front end's to make.
"""

from __future__ import annotations

from pathlib import Path

from .terms import CONFIDENCE_CROSSWALK, SCHEMES, Scheme

HERE = Path(__file__).resolve().parent
PY_PATH = HERE / "generated" / "enums.py"
TS_PATH = HERE / "generated" / "vocabulary.ts"
PROMPTS_PATH = HERE / "generated" / "prompt_enums.py"

BANNER = ("# GENERATED by backend/vocab/generate.py from backend/vocab/terms.py.\n"
          "# Do not edit: edit the vocabulary and regenerate.\n")
TS_BANNER = ("// GENERATED by backend/vocab/generate.py from backend/vocab/terms.py.\n"
             "// Do not edit: edit the vocabulary and regenerate.\n")


def _member(notation: str) -> str:
    out = []
    for ch in notation.upper():
        out.append(ch if ch.isalnum() else "_")
    name = "".join(out).strip("_")
    while "__" in name:
        name = name.replace("__", "_")
    return name if not name[0].isdigit() else f"T_{name}"


def python_source() -> str:
    lines = [BANNER, '"""The controlled vocabularies as Python enums."""', "",
             "from __future__ import annotations", "", "from enum import Enum", ""]
    for s in SCHEMES.values():
        lines += ["", f"class {s.enum_name}(str, Enum):",
                  f'    """{s.title} — source: {s.source}'
                  f'{"; closed vocabulary" if s.closed else ""}."""']
        for c in s.concepts:
            lines.append(f'    {_member(c.notation)} = "{c.notation}"')
        lines.append("")
    lines += ["", "#: Evidence confidence mapped onto the Handbook rating "
              "vocabulary (NO-02).", "CONFIDENCE_CROSSWALK = {"]
    for k, v in CONFIDENCE_CROSSWALK.items():
        lines.append(f'    "{k}": "{v}",')
    lines += ["}", ""]
    return "\n".join(lines)


def _ts_type(s: Scheme) -> str:
    union = " | ".join(f'"{c.notation}"' for c in s.concepts)
    values = ", ".join(f'"{c.notation}"' for c in s.concepts)
    return (f"// {s.title} — source: {s.source}\n"
            f"export type {s.enum_name} = {union};\n"
            f"export const {s.enum_name}Values: readonly {s.enum_name}[] = "
            f"[{values}] as const;\n")


def typescript_source() -> str:
    return TS_BANNER + "\n" + "\n".join(_ts_type(s) for s in SCHEMES.values())


def prompt_source() -> str:
    lines = [BANNER, '"""The term lists prompts quote, so a prompt cannot invent a value."""',
             "", "PROMPT_ENUMS = {"]
    for key, s in SCHEMES.items():
        terms = " | ".join(f'\\"{c.notation}\\"' for c in s.concepts)
        lines.append(f'    "{key}": "{terms}",')
    lines += ["}", ""]
    return "\n".join(lines)


def generated() -> dict[Path, str]:
    return {PY_PATH: python_source(), TS_PATH: typescript_source(),
            PROMPTS_PATH: prompt_source()}


def stale() -> list[Path]:
    """Committed files that differ from what the vocabulary would emit now."""
    out = []
    for path, text in generated().items():
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            out.append(path)
    return out


def write() -> list[Path]:
    paths = []
    for path, text in generated().items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        paths.append(path)
    return paths


if __name__ == "__main__":  # pragma: no cover - a developer command
    for p in write():
        print(f"wrote {p}")
```

### `backend/vocab/generated/enums.py`

```python
# GENERATED by backend/vocab/generate.py from backend/vocab/terms.py.
# Do not edit: edit the vocabulary and regenerate.

"""The controlled vocabularies as Python enums."""

from __future__ import annotations

from enum import Enum


class ConfidenceLevel(str, Enum):
    """Confidence level — source: schema/aop-wiki.xsd; closed vocabulary."""
    HIGH = "High"
    MODERATE = "Moderate"
    LOW = "Low"
    NOT_SPECIFIED = "Not Specified"


class EvidenceConfidence(str, Enum):
    """Evidence confidence — source: Ponder, this module; closed vocabulary."""
    HIGH = "High"
    MODERATE = "Moderate"
    LOW = "Low"
    INSUFFICIENT = "Insufficient"


class BiologicalOrganizationLevel(str, Enum):
    """Biological organization level — source: schema/aop-wiki.xsd; closed vocabulary."""
    MOLECULAR = "Molecular"
    ORGANELLE = "Organelle"
    CELLULAR = "Cellular"
    TISSUE = "Tissue"
    ORGAN = "Organ"
    ORGAN_SYSTEM = "Organ System"
    INDIVIDUAL = "Individual"
    POPULATION = "Population"
    SPECIES = "Species"
    COMMUNITIES = "Communities"
    ECOSYSTEM = "Ecosystem"
    BIOSPHERE = "Biosphere"


class KERDetailLevel(str, Enum):
    """Relationship detail level — source: schema/aop-wiki.xsd; closed vocabulary."""
    HYPOTHETICAL = "Hypothetical"
    ONE_TO_ONE = "One to One"
    PROPORTIONAL = "Proportional"
    THRESHOLD = "Threshold"
    RESPONSE_RESPONSE = "Response-Response"


class KeyEventRole(str, Enum):
    """Key event role — source: schema/aop-wiki.xsd; closed vocabulary."""
    MIE = "MIE"
    KE = "KE"
    AO = "AO"


class Adjacency(str, Enum):
    """Adjacency — source: schema/aop-wiki.xsd; closed vocabulary."""
    ADJACENT = "adjacent"
    NON_ADJACENT = "non-adjacent"


class StatementStatus(str, Enum):
    """Statement status — source: Ponder, this module; closed vocabulary."""
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"


class LinkStatus(str, Enum):
    """Relationship run state — source: Ponder, this module; closed vocabulary."""
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"
    CANCELLED = "cancelled"


class AuthoredOrigin(str, Enum):
    """Entity origin — source: Ponder, this module; closed vocabulary."""
    AOPWIKI = "aopwiki"
    USER = "user"


class LevelOrigin(str, Enum):
    """Where a level came from — source: Ponder, this module; closed vocabulary."""
    AOPWIKI = "aopwiki"
    INFERRED = "inferred"
    USER = "user"


class StatementPolarity(str, Enum):
    """Statement polarity — source: Ponder, this module; closed vocabulary."""
    SUPPORTING = "supporting"
    COUNTER = "counter"


class StudyType(str, Enum):
    """Study type — source: Ponder, this module."""
    EXPERIMENTAL_RANDOMIZED_CONTROLLED_TRIAL = "experimental — randomized controlled trial"
    EXPERIMENTAL_CLINICAL_TRIAL = "experimental — clinical trial"
    EXPERIMENTAL_IN_VIVO = "experimental — in vivo"
    EXPERIMENTAL_IN_VITRO = "experimental — in vitro"
    IN_SILICO = "in silico"
    OBSERVATIONAL = "observational"
    CASE_REPORT = "case report"
    SYSTEMATIC_REVIEW = "systematic review"
    META_ANALYSIS = "meta-analysis"
    NARRATIVE_REVIEW = "narrative review"
    PRACTICE_GUIDELINE = "practice guideline"


#: Evidence confidence mapped onto the Handbook rating vocabulary (NO-02).
CONFIDENCE_CROSSWALK = {
    "High": "High",
    "Moderate": "Moderate",
    "Low": "Low",
    "Insufficient": "Not Specified",
}
```

### `backend/vocab/generated/prompt_enums.py`

```python
# GENERATED by backend/vocab/generate.py from backend/vocab/terms.py.
# Do not edit: edit the vocabulary and regenerate.

"""The term lists prompts quote, so a prompt cannot invent a value."""

PROMPT_ENUMS = {
    "confidence": "\"High\" | \"Moderate\" | \"Low\" | \"Not Specified\"",
    "evidence_confidence": "\"High\" | \"Moderate\" | \"Low\" | \"Insufficient\"",
    "biological_level": "\"Molecular\" | \"Organelle\" | \"Cellular\" | \"Tissue\" | \"Organ\" | \"Organ System\" | \"Individual\" | \"Population\" | \"Species\" | \"Communities\" | \"Ecosystem\" | \"Biosphere\"",
    "ker_detail_level": "\"Hypothetical\" | \"One to One\" | \"Proportional\" | \"Threshold\" | \"Response-Response\"",
    "key_event_role": "\"MIE\" | \"KE\" | \"AO\"",
    "adjacency": "\"adjacent\" | \"non-adjacent\"",
    "review_status": "\"pending\" | \"accepted\" | \"rejected\"",
    "run_state": "\"pending\" | \"running\" | \"done\" | \"failed\" | \"cancelled\"",
    "authored_origin": "\"aopwiki\" | \"user\"",
    "level_origin": "\"aopwiki\" | \"inferred\" | \"user\"",
    "polarity": "\"supporting\" | \"counter\"",
    "study_type": "\"experimental — randomized controlled trial\" | \"experimental — clinical trial\" | \"experimental — in vivo\" | \"experimental — in vitro\" | \"in silico\" | \"observational\" | \"case report\" | \"systematic review\" | \"meta-analysis\" | \"narrative review\" | \"practice guideline\"",
}
```

### `backend/vocab/generated/vocabulary.ts`

```typescript
// GENERATED by backend/vocab/generate.py from backend/vocab/terms.py.
// Do not edit: edit the vocabulary and regenerate.

// Confidence level — source: schema/aop-wiki.xsd
export type ConfidenceLevel = "High" | "Moderate" | "Low" | "Not Specified";
export const ConfidenceLevelValues: readonly ConfidenceLevel[] = ["High", "Moderate", "Low", "Not Specified"] as const;

// Evidence confidence — source: Ponder, this module
export type EvidenceConfidence = "High" | "Moderate" | "Low" | "Insufficient";
export const EvidenceConfidenceValues: readonly EvidenceConfidence[] = ["High", "Moderate", "Low", "Insufficient"] as const;

// Biological organization level — source: schema/aop-wiki.xsd
export type BiologicalOrganizationLevel = "Molecular" | "Organelle" | "Cellular" | "Tissue" | "Organ" | "Organ System" | "Individual" | "Population" | "Species" | "Communities" | "Ecosystem" | "Biosphere";
export const BiologicalOrganizationLevelValues: readonly BiologicalOrganizationLevel[] = ["Molecular", "Organelle", "Cellular", "Tissue", "Organ", "Organ System", "Individual", "Population", "Species", "Communities", "Ecosystem", "Biosphere"] as const;

// Relationship detail level — source: schema/aop-wiki.xsd
export type KERDetailLevel = "Hypothetical" | "One to One" | "Proportional" | "Threshold" | "Response-Response";
export const KERDetailLevelValues: readonly KERDetailLevel[] = ["Hypothetical", "One to One", "Proportional", "Threshold", "Response-Response"] as const;

// Key event role — source: schema/aop-wiki.xsd
export type KeyEventRole = "MIE" | "KE" | "AO";
export const KeyEventRoleValues: readonly KeyEventRole[] = ["MIE", "KE", "AO"] as const;

// Adjacency — source: schema/aop-wiki.xsd
export type Adjacency = "adjacent" | "non-adjacent";
export const AdjacencyValues: readonly Adjacency[] = ["adjacent", "non-adjacent"] as const;

// Statement status — source: Ponder, this module
export type StatementStatus = "pending" | "accepted" | "rejected";
export const StatementStatusValues: readonly StatementStatus[] = ["pending", "accepted", "rejected"] as const;

// Relationship run state — source: Ponder, this module
export type LinkStatus = "pending" | "running" | "done" | "failed" | "cancelled";
export const LinkStatusValues: readonly LinkStatus[] = ["pending", "running", "done", "failed", "cancelled"] as const;

// Entity origin — source: Ponder, this module
export type AuthoredOrigin = "aopwiki" | "user";
export const AuthoredOriginValues: readonly AuthoredOrigin[] = ["aopwiki", "user"] as const;

// Where a level came from — source: Ponder, this module
export type LevelOrigin = "aopwiki" | "inferred" | "user";
export const LevelOriginValues: readonly LevelOrigin[] = ["aopwiki", "inferred", "user"] as const;

// Statement polarity — source: Ponder, this module
export type StatementPolarity = "supporting" | "counter";
export const StatementPolarityValues: readonly StatementPolarity[] = ["supporting", "counter"] as const;

// Study type — source: Ponder, this module
export type StudyType = "experimental — randomized controlled trial" | "experimental — clinical trial" | "experimental — in vivo" | "experimental — in vitro" | "in silico" | "observational" | "case report" | "systematic review" | "meta-analysis" | "narrative review" | "practice guideline";
export const StudyTypeValues: readonly StudyType[] = ["experimental — randomized controlled trial", "experimental — clinical trial", "experimental — in vivo", "experimental — in vitro", "in silico", "observational", "case report", "systematic review", "meta-analysis", "narrative review", "practice guideline"] as const;
```

### `CITATION.cff`

```yaml
cff-version: 1.2.0
message: "If you use this software, cite it as below, together with the AOP-Wiki snapshot and the literature sources the run read."
title: "Ponder"
abstract: "AI-assisted weight-of-evidence assessment for Adverse Outcome Pathways, grounded in verbatim quotes from open-access literature. Ponder is an independent third-party tool and is not part of AOP-Wiki or the AOP-KB."
type: software
version: "0.2.0"
license: NOASSERTION
repository-code: "https://github.com/luiz-ladeira/ponder"
authors:
  - family-names: "Ladeira"
    given-names: "Luiz"
    email: "lcladeira@uliege.be"
keywords:
  - adverse outcome pathway
  - weight of evidence
  - toxicology
  - evidence grounding
```

### `codemeta.json`

```json
{
  "@context": "https://doi.org/10.5063/schema/codemeta-2.0",
  "@type": "SoftwareSourceCode",
  "name": "Ponder",
  "version": "0.2.0",
  "license": "NOASSERTION",
  "description": "AI-assisted weight-of-evidence assessment for Adverse Outcome Pathways, grounded in verbatim quotes from open-access literature. Ponder is an independent third-party tool and is not part of AOP-Wiki or the AOP-KB.",
  "codeRepository": "https://github.com/luiz-ladeira/ponder",
  "programmingLanguage": [
    "Python",
    "TypeScript"
  ],
  "runtimePlatform": "Python 3.12",
  "operatingSystem": [
    "Linux",
    "Windows Subsystem for Linux"
  ],
  "developmentStatus": "active",
  "author": [
    {
      "@type": "Person",
      "familyName": "Ladeira",
      "givenName": "Luiz",
      "email": "lcladeira@uliege.be"
    }
  ],
  "maintainer": [
    {
      "@type": "Person",
      "familyName": "Ladeira",
      "givenName": "Luiz",
      "email": "lcladeira@uliege.be"
    }
  ],
  "keywords": [
    "adverse outcome pathway",
    "weight of evidence",
    "toxicology",
    "evidence grounding"
  ]
}
```

### `docs/SOURCES.yaml`

```yaml
# Sources register (NF-02), seeded from §7 of
# docs/audit/2026-12-09/PONDER_REVISED_PLAN_2026-12-09.md.
#
# One entry per source Ponder reads, cites, vendors or depends on for a rule it
# applies. Every entry states a version, a licence, an access date, and a
# checksum where the source is a file Ponder pins. "verified" records whether a
# reviewer read the source itself; "summary" means a reviewer read a summary of
# it and the citations drawn from it are unverified.
#
# access_date defaults to the plan's own date where §7 states no other.
meta:
  seeded_from: docs/audit/2026-12-09/PONDER_REVISED_PLAN_2026-12-09.md
  seeded_on: "2026-12-09"
  default_access_date: "2026-12-09"

sources:
  - name: OECD AOP Developers' Handbook
    identifier: "v2.8 (PDF supplied by the owner)"
    version: "2.8"
    licence: "OECD terms; to record"
    access_date: "2026-12-09"
    checksum: null
    checksum_pending: "the PDF is the owner's copy and is not committed; HB-02 commits a fixture built from it"
    checksum_applicable: true
    used_for: "Rubric, Annexes 1-2, sections 1-4, licensing, graphical conventions"
    verified: full

  - name: OECD GD 184, Revised Guidance on AOPs
    identifier: "ENV/JM/MONO(2013)6"
    version: "2nd edition"
    licence: "OECD terms; to record"
    access_date: "2026-12-09"
    checksum: null
    checksum_applicable: false
    used_for: "Weight-of-evidence framework, modularity"
    verified: full

  - name: OECD No. 344, AOP review guidance
    identifier: "ENV/CBC/MONO(2021)22"
    version: "2021"
    licence: "OECD terms; to record"
    access_date: "2026-12-09"
    checksum: null
    checksum_applicable: false
    used_for: "Review and endorsement scope, which is what Ponder does not build"
    verified: full

  - name: Sustainability Plan for the AOP-KB and AOP-Wiki
    identifier: "doi:10.5281/zenodo.23232616"
    version: "v1"
    licence: "to record"
    access_date: "2026-12-09"
    checksum: null
    checksum_applicable: false
    used_for: "Third-party rules, EMOD, 2.x to 3.0"
    verified: summary
    note: "The owner holds the Plan; the agents worked from a summary, so section-level citations are unverified."

  - name: "Methods2AOP (Karmaus et al.)"
    identifier: "doi:10.12688/f1000research.172881.2"
    version: "F1000Research 14:1375, v2"
    licence: "CC BY 4.0"
    access_date: "2026-12-09"
    checksum: null
    checksum_applicable: false
    used_for: "Catalogue fields, tiers, ontologies"
    verified: summary
    note: "Owner's copy; the agents did not fetch it."

  - name: Methods2AOP supplementary data
    identifier: "doi:10.5281/zenodo.18400991"
    version: "as deposited"
    licence: "CC BY 4.0"
    access_date: "2026-12-09"
    checksum: null
    checksum_pending: "not fetched; NM-05 pins it when the catalogue seed is built"
    checksum_applicable: true
    used_for: "Seed for NM-05"
    verified: none

  - name: "AOPWikiRDF (Martens, Evelo, Willighagen)"
    identifier: "doi:10.1089/aivt.2021.0010"
    version: "Appl. In Vitro Toxicol. 8(1):2-13 (2022)"
    licence: "publisher terms; to record"
    access_date: "2026-12-09"
    checksum: null
    checksum_applicable: false
    used_for: "RDF model, mappings"
    verified: summary

  - name: AOPWikiRDF dataset
    identifier: "concept doi:10.5281/zenodo.13353286"
    version: "GitHub v2.1 / CITATION 2026.05"
    licence: "CC BY-SA 4.0 (data), MIT (code)"
    access_date: "2026-12-09"
    checksum: null
    checksum_pending: "not fetched; NR-01 pins the release it reads"
    checksum_applicable: true
    used_for: "NR-01..05"
    verified: partial

  - name: AOP-Wiki XML schema
    identifier: "schema/aop-wiki.xsd (in repository)"
    version: "as vendored"
    licence: "AOP-Wiki content CC BY-SA 4.0 (Handbook p.9)"
    access_date: "2026-12-09"
    checksum: "sha256:28aa842539d34baf992993e276e1cc50736582375bbbb62414868facd3cca535"
    checksum_applicable: true
    used_for: "Ingestion and export validation"
    verified: full

  - name: AOP-Wiki quarterly XML export
    identifier: "https://aopwiki.org/downloads/aop-wiki-xml-2026-10-01.gz"
    version: "2026-10-01 quarterly release"
    licence: "CC BY-SA 4.0"
    access_date: "2026-10-26"
    checksum: "sha256:68d69ec06e92b3ca86f5107caed32a318544b4f272de6b9d7a757afaa39a313e"
    checksum_gz: "sha256:317c591d24427f2772fee434d77f0bfa8f918edf4f69f3e44d5218ab6564c70b"
    checksum_applicable: true
    used_for: "The active local snapshot; every SourceRef points at a release in this row"
    verified: partial
    note: "Entity counts checked; XSD validation of the whole export pending."

  - name: "MINERVA General Terms of Service (LCSB, University of Luxembourg)"
    identifier: "https://minerva.pages.uni.lu/tos/"
    version: "last updated 2019-06-13"
    licence: "Universite du Luxembourg, all rights reserved; used for structure only, no text reused"
    access_date: "2026-12-09"
    checksum: null
    checksum_applicable: false
    used_for: "Model for NT-01"
    verified: full

  - name: "Gawron et al. 2016, MINERVA"
    identifier: "doi:10.1038/npjsba.2016.20"
    version: "npj Syst. Biol. Appl. 2:16020"
    licence: "publisher terms; to record"
    access_date: "2026-12-09"
    checksum: null
    checksum_applicable: false
    used_for: "Context for the terms-of-service model"
    verified: none

  - name: "Ives et al. 2017, key-event ontology annotation"
    identifier: "doi:10.1089/aivt.2017.0017"
    version: "2017"
    licence: "publisher terms; to record"
    access_date: "2026-12-09"
    checksum: null
    checksum_applicable: false
    used_for: "Key-event component ontologies"
    verified: none
    note: "Not read; cited via Methods2AOP."

  - name: "Meek et al. 2014; Becker et al. 2015"
    identifier: "as cited in Handbook Annex 1 fn 1 and GD184 para 9"
    version: "as cited"
    licence: "publisher terms; to record"
    access_date: "2026-12-09"
    checksum: null
    checksum_applicable: false
    used_for: "Attribution of the weight-of-evidence considerations (HB-01)"
    verified: summary

  - name: "Machado, Oliveira & Oliveira 2009, colour-vision simulation"
    identifier: "IEEE TVCG 15(6)"
    version: "2009"
    licence: "publisher terms; to record"
    access_date: "2026-12-09"
    checksum: null
    checksum_applicable: false
    used_for: "Colour checks (NV items)"
    verified: partial

  - name: "WCAG (W3C)"
    identifier: "https://www.w3.org/TR/WCAG21/"
    version: "2.1"
    licence: "W3C Document Licence"
    access_date: "2026-12-09"
    checksum: null
    checksum_applicable: false
    used_for: "Contrast thresholds"
    verified: none

  - name: ORCID OAuth / OpenID Connect
    identifier: "https://orcid.org and https://sandbox.orcid.org"
    version: "current service"
    licence: "ORCID terms of use"
    access_date: "2026-12-09"
    checksum: null
    checksum_applicable: false
    used_for: "NS-02 sign-in"
    verified: none
    note: "Not fetched; verify before implementing."

  - name: "W3C PROV-O, SKOS, SHACL, JSON-LD; RO-Crate"
    identifier: "W3C Recommendations; RO-Crate specification"
    version: "current recommendations; RO-Crate 1.1+"
    licence: "W3C Document Licence / CC0"
    access_date: "2026-12-09"
    checksum: null
    checksum_applicable: false
    used_for: "NF-06, NO-10, NH-25"
    verified: none

  - name: "OBO ontologies (GO, PATO, CL, UBERON, ChEBI, NCBITaxon, OBI, CLO, UO, PR) and AOPO"
    identifier: "per-ontology OBO Foundry releases"
    version: "release pinned per NM-02"
    licence: "per ontology, mostly CC BY 4.0 or CC0"
    access_date: "2026-12-09"
    checksum: null
    checksum_pending: "release not yet pinned; NM-02 pins each ontology"
    checksum_applicable: true
    used_for: "Ontology lookups (NO items)"
    verified: none
```

### `tests/unit/conftest.py`

```python
"""Shared fixtures for the provenance tests (Phase 3: NA-20, NA-21, NH-22).

The point of these fixtures is that nothing is hand-built: the snapshot is a
real AOP-Wiki XML file read through ``AopWikiSnapshot``, with the ``.meta.json``
sidecar the downloader writes beside it, so a test that asserts a release date
in a rendered page is asserting the whole path from the file to the renderer.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent.parent / "fixtures" / "aop"

#: The release the fixture snapshot claims, and the day it claims to have been
#: retrieved. Fixed values, so a rendered label can be asserted literally.
FIXTURE_RELEASE = "2026-10-01"
FIXTURE_RETRIEVED = "2026-10-26T08:00:00+00:00"
FIXTURE_URL = "https://aopwiki.org/downloads/aop-wiki-xml-2026-10-01.gz"


@pytest.fixture()
def pinned_snapshot(tmp_path):
    """A loaded snapshot whose quarterly release and retrieval time are known."""
    from backend.ingestion import AopWikiSnapshot

    dst = tmp_path / "aop-wiki-snapshot.xml"
    shutil.copy(FIXTURES / "two_ker_aop.xml", dst)
    digest = hashlib.sha256(dst.read_bytes()).hexdigest()
    Path(str(dst) + ".meta.json").write_text(json.dumps({
        "release": FIXTURE_RELEASE,
        "url": FIXTURE_URL,
        "sha256": digest,
        "downloaded_at": FIXTURE_RETRIEVED,
    }))
    return AopWikiSnapshot(dst)


@pytest.fixture()
def wiki_ker_record(pinned_snapshot):
    """One assessed relationship, read from the pinned snapshot."""
    from backend.ingestion import fetch_ke, fetch_ker
    from backend.models.evaluation import (
        ConsiderationResult,
        EvaluationRecord,
        EvidenceConfidence,
        TailoredBHAssessment,
        TopicResult,
    )
    from backend.models.xsd_types import ConfidenceLevel

    ker = fetch_ker("1688", pinned_snapshot)
    up = fetch_ke("100", pinned_snapshot)
    dn = fetch_ke("200", pinned_snapshot)

    def consideration(rating: str) -> ConsiderationResult:
        return ConsiderationResult(
            rating=ConfidenceLevel(rating),
            evidence_confidence=EvidenceConfidence.MODERATE,
            narrative=f"Drafted in Ponder: a {rating} narrative.",
            uncertainties="What is unresolved here.",
            supporting_statement_ids=["PSSBV00001"],
        )

    return EvaluationRecord(
        id="eval-1688", ker_id="1688", version=1,
        aop_wiki_snapshot_version=pinned_snapshot.version,
        source_ref=pinned_snapshot.source_ref(),
        ker_structure=ker, upstream_ke=up, downstream_ke=dn,
        topic_results={
            "ker_description": TopicResult(
                topic_key="ker_description", kind="narrative",
                narrative="Drafted in Ponder from the retrieved literature."),
            "biological_plausibility": TopicResult(
                topic_key="biological_plausibility", kind="rated", rating=ConfidenceLevel.HIGH,
                narrative="Drafted in Ponder: mechanism is established."),
        },
        tailored_bh=TailoredBHAssessment(
            biological_plausibility=consideration("High"),
            empirical_support=consideration("Moderate"),
            quantitative_understanding=consideration("Low"),
            overall_ker_woe=ConfidenceLevel.MODERATE,
            rollup_rationale="Derived by the KER engine.",
        ),
    )


@pytest.fixture()
def wiki_aop_record(pinned_snapshot):
    """One AOP assembled from the pinned snapshot's structure."""
    from backend.agent import aop_orchestrator as orch
    from backend.ingestion import fetch_aop

    return orch.build_record_from_structure(fetch_aop("42", pinned_snapshot),
                                            snapshot=pinned_snapshot)
```

### `tests/unit/test_source_ref.py`

```python
"""NA-20: a ``SourceRef`` on every derived record, and the snapshot register.

Three things are asserted, in the order the tracker states them: a new record
carries every field, a legacy record renders the "snapshot checksum not
recorded" sentence, and exporting a stub-based record is refused.
"""

from __future__ import annotations

import duckdb
import pytest

from backend.ingestion import fetch_ke, fetch_ker, is_stub
from backend.sources import snapshot_releases
from backend.sources.source_ref import (
    LEGACY_CHECKSUM_NOTE,
    SourceKind,
    SourceRef,
    StubNotExportable,
)
from backend.synthesis.source_labels import label_text
from tests.unit.conftest import FIXTURE_RELEASE, FIXTURE_RETRIEVED, FIXTURE_URL

#: The five facts NA-20 requires on every derived record.
REQUIRED = ("release_date", "sha256", "source", "platform_version", "retrieved_at")


# ── a new record carries every field ─────────────────────────────────────────

def test_a_record_read_from_a_snapshot_carries_all_five_fields(pinned_snapshot):
    ker = fetch_ker("1688", pinned_snapshot)
    ref = ker.source_ref
    assert ref is not None, "a structure read from a snapshot carries its source"
    for field in REQUIRED:
        assert getattr(ref, field), f"{field} is empty on a freshly read record"
    assert ref.source is SourceKind.AOPWIKI_SNAPSHOT
    assert ref.release_date == FIXTURE_RELEASE
    assert ref.sha256 == pinned_snapshot.sha256
    assert len(ref.sha256) == 64, "the full digest is kept, not the 12-char id"
    assert ref.retrieved_at.isoformat() == FIXTURE_RETRIEVED
    assert ref.source_url == FIXTURE_URL


def test_key_events_and_the_aop_carry_the_same_block(pinned_snapshot, wiki_aop_record):
    ke = fetch_ke("100", pinned_snapshot)
    assert ke.source_ref is not None and ke.source_ref.sha256 == pinned_snapshot.sha256
    assert wiki_aop_record.source_ref is not None
    assert wiki_aop_record.source_ref.release_date == FIXTURE_RELEASE
    assert all(k.structure.source_ref is not None
               for k in wiki_aop_record.key_events), \
        "every key event in the AOP carries its own provenance"


def test_the_wiki_and_ponder_statuses_are_two_fields_and_stay_two(pinned_snapshot):
    ref = pinned_snapshot.source_ref()
    wiki, ponder = ref.wiki_status, ref.ponder_status
    assert wiki is not ponder
    assert "wiki status" in label_text(ref) and "Ponder status" in label_text(ref)
    dumped = ref.model_dump()
    assert isinstance(dumped["wiki_status"], dict)
    assert isinstance(dumped["ponder_status"], dict)


# ── a legacy record says the checksum was not recorded ───────────────────────

def test_a_legacy_record_renders_the_not_recorded_sentence():
    ref = SourceRef.legacy("abc123def456")
    assert ref.is_legacy
    assert ref.checksum_display() == LEGACY_CHECKSUM_NOTE
    assert LEGACY_CHECKSUM_NOTE in label_text(ref)
    assert ref.legacy_content_id == "abc123def456", \
        "the old content id is kept, but never presented as a checksum"


def test_a_record_with_no_block_at_all_renders_the_same_sentence():
    class Row:  # a row stored before the field existed
        source_ref = None

    assert LEGACY_CHECKSUM_NOTE in label_text(Row())


# ── a stub cannot be exported ────────────────────────────────────────────────

def test_a_stub_structure_is_marked_as_one(monkeypatch):
    def fail(_):
        raise RuntimeError("no network in the test environment")

    monkeypatch.setattr("backend.ingestion.aopwiki._fetch_ker_rest", fail)
    ker = fetch_ker("999999", None)
    assert is_stub(ker)
    assert ker.source_ref is not None and ker.source_ref.is_stub
    assert not ker.source_ref.exportable()


def test_exporting_a_stub_based_record_is_refused(wiki_ker_record, monkeypatch):
    from backend.synthesis.xml_builder import build_ker_xml

    build_ker_xml(wiki_ker_record)  # the wiki-derived record exports

    wiki_ker_record.source_ref = SourceRef.stub("no snapshot loaded")
    wiki_ker_record.ker_structure.source_ref = SourceRef.stub("no snapshot loaded")
    with pytest.raises(StubNotExportable) as exc:
        build_ker_xml(wiki_ker_record)
    assert "placeholder" in str(exc.value)


def test_a_legacy_stub_row_without_a_block_is_also_refused(wiki_ker_record):
    from backend.synthesis.xml_builder import build_ker_xml

    wiki_ker_record.source_ref = None
    wiki_ker_record.ker_structure.source_ref = None
    wiki_ker_record.aop_wiki_snapshot_version = "stub"
    with pytest.raises(StubNotExportable):
        build_ker_xml(wiki_ker_record)


def test_an_aop_on_stub_structure_is_refused(wiki_aop_record):
    from backend.synthesis.aop_page import build_aop_xml

    build_aop_xml(wiki_aop_record)
    wiki_aop_record.key_events[0].structure.source_ref = SourceRef.stub("unresolved")
    with pytest.raises(StubNotExportable):
        build_aop_xml(wiki_aop_record)


# ── the snapshot_releases table ──────────────────────────────────────────────

def test_the_register_resolves_a_checksum_a_record_quotes(pinned_snapshot):
    conn = duckdb.connect()
    ref = pinned_snapshot.source_ref()
    assert snapshot_releases.register(
        conn, ref, file_bytes=pinned_snapshot.path.stat().st_size,
        counts=pinned_snapshot.entity_counts()) is True
    assert snapshot_releases.register(conn, ref) is False, "registered once only"

    found = snapshot_releases.lookup(conn, ref.sha256)
    assert found is not None and found.release_date == FIXTURE_RELEASE
    rows = snapshot_releases.known_releases(conn)
    assert len(rows) == 1
    assert rows[0]["n_key_events"] == 3 and rows[0]["n_relationships"] == 2
    assert snapshot_releases.lookup(conn, "not-a-digest") is None
```

### `tests/unit/test_source_labels.py`

```python
"""NA-21: source and status labels on every surface.

Every renderer's output for a wiki-derived fixture must contain the source, the
release date, the checksum prefix and BOTH statuses; a block mixing wiki text
with Ponder text must show both labels; and no ingested string may render
without a label beside it.

"Every renderer" here is the set that renders a stored record: the Markdown KER
report, the HTML KER page, the KER ZIP bundle, the KER XML, the HTML AOP page,
the Markdown AOP report, the AOP XML and the AOP ZIP bundle.
"""

from __future__ import annotations

import re
import zipfile
import io

import pytest
from lxml import etree

from backend.synthesis.aop_page import (
    build_aop_page_bundle, build_aop_page_html, build_aop_xml, render_aop_report,
)
from backend.synthesis.aopwiki_page import (
    build_aopwiki_page_bundle, build_aopwiki_page_html,
)
from backend.synthesis.report import render_report
from backend.synthesis.source_labels import (
    LABEL_CLASS, MIXED_BLOCK_NOTE, block_label, label_attrs, label_text,
)
from backend.synthesis.xml_builder import build_ker_xml
from tests.unit.conftest import FIXTURE_RELEASE


def _ker_renderers(record) -> dict[str, str]:
    bundle = build_aopwiki_page_bundle(record)
    return {
        "markdown report": render_report(record),
        "HTML KER page": build_aopwiki_page_html(record),
        "KER ZIP bundle": bundle["AOP-Wiki.htm"],
        "KER XML": etree.tostring(build_ker_xml(record), encoding="unicode"),
    }


def _aop_renderers(record) -> dict[str, str]:
    bundle = build_aop_page_bundle(record)
    return {
        "HTML AOP page": build_aop_page_html(record),
        "markdown AOP report": render_aop_report(record),
        "AOP XML": etree.tostring(build_aop_xml(record), encoding="unicode"),
        "AOP ZIP bundle": bundle["AOP-Wiki.htm"],
        "AOP ZIP report": bundle[f"aop_{record.aop_id}_v{record.version}_report.md"],
        "AOP ZIP xml": bundle[f"aop_{record.aop_id}_v{record.version}.xml"],
    }


# ── the four facts, in every renderer ────────────────────────────────────────

def test_every_ker_renderer_carries_source_release_checksum_and_both_statuses(
        wiki_ker_record, pinned_snapshot):
    prefix = pinned_snapshot.sha256[:12]
    for name, out in _ker_renderers(wiki_ker_record).items():
        assert "AOP-Wiki XML snapshot" in out, f"{name} does not name the source"
        assert FIXTURE_RELEASE in out, f"{name} does not carry the release date"
        assert prefix in out, f"{name} does not carry the checksum prefix"
        assert "wiki status" in out, f"{name} does not carry the wiki status"
        assert "Ponder status" in out, f"{name} does not carry the Ponder status"


def test_every_aop_renderer_carries_the_same_four_facts(
        wiki_aop_record, pinned_snapshot):
    prefix = pinned_snapshot.sha256[:12]
    for name, out in _aop_renderers(wiki_aop_record).items():
        assert "AOP-Wiki XML snapshot" in out, f"{name} does not name the source"
        assert FIXTURE_RELEASE in out, f"{name} does not carry the release date"
        assert prefix in out, f"{name} does not carry the checksum prefix"
        assert "wiki status" in out, f"{name} does not carry the wiki status"
        assert "Ponder status" in out, f"{name} does not carry the Ponder status"


def test_the_two_statuses_are_never_merged_into_one_string(wiki_ker_record):
    for name, out in _ker_renderers(wiki_ker_record).items():
        assert out.count("wiki status") >= 1 and out.count("Ponder status") >= 1
        assert "wiki/Ponder status" not in out and "status: wiki" not in out, name


# ── a mixed block shows both labels ──────────────────────────────────────────

def test_a_block_mixing_wiki_and_ponder_text_shows_both_labels(wiki_ker_record):
    from backend.sources.source_ref import SourceKind, SourceRef

    both = block_label([wiki_ker_record.ker_structure,
                        SourceRef(source=SourceKind.PONDER_AUTHORED)])
    assert both.startswith(MIXED_BLOCK_NOTE)
    assert "AOP-Wiki XML snapshot" in both and "authored in Ponder" in both

    html = build_aopwiki_page_html(wiki_ker_record)
    section = html[html.index('id="how_does_rel_work"'):]
    section = section[:section.index("</section>")]
    assert MIXED_BLOCK_NOTE in section, \
        "the KER description mixes wiki structure with Ponder prose"
    assert "AOP-Wiki XML snapshot" in section and "authored in Ponder" in section


def test_a_single_source_block_does_not_claim_to_be_mixed(wiki_ker_record):
    one = block_label([wiki_ker_record.ker_structure])
    assert MIXED_BLOCK_NOTE not in one


# ── no ingested string renders without a label ───────────────────────────────

def _html_sections(html: str) -> list[str]:
    return re.split(r"(?=<section)", html)


def test_no_ingested_string_renders_without_a_label_on_the_html_page(
        wiki_ker_record):
    html = build_aopwiki_page_html(wiki_ker_record)
    ingested = [wiki_ker_record.upstream_ke.title,
                wiki_ker_record.downstream_ke.title,
                wiki_ker_record.ker_structure.description or "",
                wiki_ker_record.ker_structure.evidence_collection_strategy or ""]
    for text in [t for t in ingested if t]:
        for section in _html_sections(html):
            if text in section and "<section" in section:
                assert LABEL_CLASS in section, \
                    f"ingested text rendered without a label: {text[:60]!r}"


def test_no_ingested_string_renders_without_a_label_in_the_markdown_report(
        wiki_ker_record):
    md = render_report(wiki_ker_record)
    for text in (wiki_ker_record.upstream_ke.title,
                 wiki_ker_record.downstream_ke.title,
                 wiki_ker_record.ker_structure.description or ""):
        if not text:
            continue
        idx = md.index(text)
        window = md[max(0, idx - 600):idx + 600]
        assert "Source: AOP-Wiki" in window, \
            f"ingested text with no label nearby: {text[:60]!r}"


def test_the_xml_carries_the_block_as_attributes_a_machine_can_read(
        wiki_ker_record, pinned_snapshot):
    root = build_ker_xml(wiki_ker_record)
    refs = root.findall(".//source-ref")
    assert refs, "the vendor-specific block carries no source-ref element"
    first = refs[0]
    assert first.get("source") == "aop-wiki-snapshot"
    assert first.get("release-date") == FIXTURE_RELEASE
    assert first.get("checksum") == pinned_snapshot.sha256[:12]
    assert first.get("wiki-status") and first.get("ponder-status")
    assert first.get("platform-version")
    assert {r.get("field") for r in refs} >= {"upstream key event",
                                              "downstream key event"}


def test_the_label_fields_are_the_same_ones_every_surface_shows(pinned_snapshot):
    ref = pinned_snapshot.source_ref()
    attrs = label_attrs(ref)
    text = label_text(ref)
    assert attrs["release-date"] in text
    assert attrs["checksum"] in text
    assert attrs["wiki-status"] in text and attrs["ponder-status"] in text


def test_a_record_with_no_block_still_renders_a_label_everywhere(wiki_ker_record):
    """A legacy record is labelled as unverifiable, not left unlabelled."""
    from backend.sources.source_ref import LEGACY_CHECKSUM_NOTE, SourceRef

    legacy = SourceRef.legacy("abcdef123456")
    wiki_ker_record.source_ref = legacy
    wiki_ker_record.ker_structure.source_ref = legacy
    wiki_ker_record.upstream_ke.source_ref = legacy
    wiki_ker_record.downstream_ke.source_ref = legacy
    for name, out in _ker_renderers(wiki_ker_record).items():
        assert LEGACY_CHECKSUM_NOTE in out, f"{name} hides a legacy record's gap"


def test_the_api_payload_carries_the_same_labels_the_page_shows(
        wiki_aop_record, pinned_snapshot):
    """NA-21 names the UI payloads among the surfaces the one module feeds."""
    payload = wiki_aop_record.api_payload()
    label = payload["source_label"]
    assert "AOP-Wiki XML snapshot" in label["text"]
    assert label["fields"]["release-date"] == FIXTURE_RELEASE
    assert label["fields"]["checksum"] == pinned_snapshot.sha256[:12]
    assert label["fields"]["wiki-status"] and label["fields"]["ponder-status"]

    per_ke = payload["key_event_source_labels"]
    assert len(per_ke) == len(wiki_aop_record.key_events)
    assert all("AOP-Wiki XML snapshot" in v["text"] for v in per_ke.values())
```

### `tests/unit/test_independence_statement.py`

```python
"""NH-22: the fixed independence statement, and the authority-word rule.

Two assertions the tracker states: a grep test finds the constant in every
renderer, and a rendered-output test finds "endorsed", "reviewed", "approved"
and "validated" only inside quoted AOP-Wiki values or qualified with
"in Ponder".
"""

from __future__ import annotations

from pathlib import Path

import pytest
from lxml import etree

from backend.synthesis.policy_text import (
    AUTHORITY_WORDS,
    INDEPENDENCE_STATEMENT,
    unqualified_authority_words,
)

SYNTHESIS = Path(__file__).resolve().parents[2] / "backend" / "synthesis"

#: Every module that renders a surface a reader sees.
RENDERERS = ("report.py", "aopwiki_page.py", "aop_page.py", "xml_builder.py")


def test_the_statement_is_one_constant_with_the_mandated_wording():
    assert INDEPENDENCE_STATEMENT == (
        "Ponder is an independent third-party tool, not part of AOP-Wiki or the "
        "AOP-KB. AI-generated or AI-assisted content here has no authoritative "
        "status unless it goes through expert review in the AOP-KB process."
    )


@pytest.mark.parametrize("module", RENDERERS)
def test_every_renderer_imports_the_constant(module):
    src = (SYNTHESIS / module).read_text(encoding="utf-8")
    assert "INDEPENDENCE_STATEMENT" in src, f"{module} does not render the statement"
    assert "Ponder is an independent third-party tool" not in src, \
        f"{module} re-types the statement instead of importing the constant"


def test_every_rendered_ker_surface_carries_the_statement(wiki_ker_record):
    from backend.synthesis.aopwiki_page import (
        build_aopwiki_page_bundle, build_aopwiki_page_html,
    )
    from backend.synthesis.report import render_report
    from backend.synthesis.xml_builder import build_ker_xml

    outputs = {
        "markdown report": render_report(wiki_ker_record),
        "HTML page": build_aopwiki_page_html(wiki_ker_record),
        "ZIP bundle": build_aopwiki_page_bundle(wiki_ker_record)["AOP-Wiki.htm"],
        "XML": etree.tostring(build_ker_xml(wiki_ker_record), encoding="unicode"),
    }
    for name, out in outputs.items():
        assert INDEPENDENCE_STATEMENT in out or _html_equivalent(out), \
            f"{name} does not carry the independence statement"


def test_every_rendered_aop_surface_carries_the_statement(wiki_aop_record):
    from backend.synthesis.aop_page import (
        build_aop_page_html, build_aop_xml, render_aop_report,
    )

    outputs = {
        "HTML page": build_aop_page_html(wiki_aop_record),
        "markdown report": render_aop_report(wiki_aop_record),
        "XML": etree.tostring(build_aop_xml(wiki_aop_record), encoding="unicode"),
    }
    for name, out in outputs.items():
        assert INDEPENDENCE_STATEMENT in out or _html_equivalent(out), \
            f"{name} does not carry the independence statement"


def _html_equivalent(out: str) -> bool:
    """The HTML escapes the statement's punctuation; compare on the escaped form."""
    import html as _html

    return _html.escape(INDEPENDENCE_STATEMENT) in out


# ── the authority words ──────────────────────────────────────────────────────

def test_the_scanner_catches_an_unqualified_claim():
    bad = unqualified_authority_words("This assessment was reviewed and approved.")
    assert {w for w, _ in bad} == {"reviewed", "approved"}


def test_the_scanner_allows_in_ponder_a_quoted_wiki_value_and_a_negation():
    assert not unqualified_authority_words("Checked in Ponder by L. Ladeira")
    assert not unqualified_authority_words("AI-drafted, not expert reviewed")
    assert not unqualified_authority_words(
        "wiki status: EAGMST approved per AOP-Wiki snapshot 2026-10-01",
        quoted_values=["EAGMST approved"])


@pytest.mark.parametrize("word", AUTHORITY_WORDS)
def test_rendered_output_uses_the_authority_words_only_as_allowed(
        wiki_ker_record, wiki_aop_record, word):
    from backend.synthesis.aop_page import build_aop_page_html, render_aop_report
    from backend.synthesis.aopwiki_page import build_aopwiki_page_html
    from backend.synthesis.report import render_report
    from backend.synthesis.xml_builder import build_ker_xml

    quoted = _quoted_wiki_values(wiki_ker_record) + _quoted_wiki_values(wiki_aop_record)
    outputs = {
        "KER markdown": render_report(wiki_ker_record),
        "KER HTML": build_aopwiki_page_html(wiki_ker_record),
        "KER XML": etree.tostring(build_ker_xml(wiki_ker_record), encoding="unicode"),
        "AOP HTML": build_aop_page_html(wiki_aop_record),
        "AOP markdown": render_aop_report(wiki_aop_record),
    }
    for name, out in outputs.items():
        found = [(w, ctx) for w, ctx in
                 unqualified_authority_words(_prose_only(out), quoted_values=quoted)
                 if w.lower() == word]
        assert not found, f"{name} claims {word!r} for Ponder content: {found[:2]}"


def _prose_only(out: str) -> str:
    """The rendered page without its vendored stylesheets.

    The AOP-Wiki pages inline bootstrap, whose form-validation classes contain
    ``was-validated``. That is third-party CSS, not a claim about the content,
    so the scan runs over everything else.
    """
    import re as _re

    return _re.sub(r"<(style|script)\b[^>]*>.*?</\1>", " ", out, flags=_re.S)


def _quoted_wiki_values(record) -> list[str]:
    """The AOP-Wiki status strings this record quotes, which may contain the words."""
    values: list[str] = []
    status = getattr(record, "status", None)
    if isinstance(status, dict):
        values += [str(v) for v in status.values() if v]
    ref = getattr(record, "source_ref", None)
    if ref is not None:
        values += [v for v in (ref.wiki_status.oecd_status,
                               ref.wiki_status.saaop_status,
                               ref.wiki_status.wiki_development_status,
                               ref.wiki_status.wiki_license) if v]
    return values
```

### `tests/unit/test_identity_files.py`

```python
"""NF-01a: the repository identity files agree, whatever the licence value is.

``CITATION.cff``, ``codemeta.json`` and ``pyproject.toml`` state the same name,
the same version and the same licence. The test compares them against each
other rather than against a hard-coded licence string, so it keeps working on
the day a licence is chosen — and fails on the day one of the three is bumped
alone.

No ``LICENSE`` file is asserted ABSENT: Ponder is all rights reserved, and a
LICENSE file would grant something.
"""

from __future__ import annotations

import json
import tomllib
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def identity() -> dict[str, dict]:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    citation = yaml.safe_load((ROOT / "CITATION.cff").read_text(encoding="utf-8"))
    codemeta = json.loads((ROOT / "codemeta.json").read_text(encoding="utf-8"))
    return {"pyproject": pyproject, "citation": citation, "codemeta": codemeta}


def test_all_three_files_exist():
    for name in ("CITATION.cff", "codemeta.json", "pyproject.toml"):
        assert (ROOT / name).exists(), f"{name} is missing"


def test_they_agree_on_the_name(identity):
    project = identity["pyproject"]["project"]["name"]
    assert identity["citation"]["title"].lower() == project.lower()
    assert identity["codemeta"]["name"].lower() == project.lower()


def test_they_agree_on_the_version(identity):
    version = identity["pyproject"]["project"]["version"]
    assert str(identity["citation"]["version"]) == version
    assert str(identity["codemeta"]["version"]) == version


def test_they_agree_on_the_licence_whatever_it_is(identity):
    """The comparison is between the files, never against a fixed value."""
    declared = identity["pyproject"]["project"]["license"]
    licence = declared if isinstance(declared, str) else declared.get("text", "")
    assert licence, "pyproject declares no licence"
    assert str(identity["citation"]["license"]) == licence
    assert str(identity["codemeta"]["license"]) == licence


def test_the_version_also_matches_the_two_in_code(identity):
    """``backend.version`` and ``backend.app_info`` are two more copies of it."""
    from backend.app_info import APP_VERSION as INFO_VERSION
    from backend.version import APP_VERSION

    version = identity["pyproject"]["project"]["version"]
    assert APP_VERSION == version
    assert INFO_VERSION == version


def test_no_license_file_is_committed():
    """All rights reserved: a LICENSE file would grant something (owner decision)."""
    for name in ("LICENSE", "LICENSE.txt", "LICENSE.md", "COPYING"):
        assert not (ROOT / name).exists(), f"{name} must not be committed"


def test_the_identity_files_state_the_independent_tool_scope(identity):
    from backend.synthesis.policy_text import INDEPENDENCE_STATEMENT

    first_sentence = INDEPENDENCE_STATEMENT.split(".")[0]
    for key in ("citation", "codemeta"):
        text = (identity[key].get("abstract") or identity[key].get("description") or "")
        assert "independent third-party tool" in text, \
            f"{key} does not state the independent-tool scope (OD-07)"
        assert first_sentence.split(",")[0] in text
```

### `tests/unit/test_ponder_identifiers.py`

```python
"""NF-12: one identifier scheme for every Ponder-minted entity.

The scheme has to cover what already exists before it can cover what is new,
so the first test parses the three minted forms the codebase already issues.
"""

from __future__ import annotations

import pytest

from backend.sources.identifiers import (
    ALLOCATED_KINDS,
    EntityKind,
    MalformedPonderId,
    describe,
    format_local_id,
    guid_for,
    is_ponder_minted,
    next_local_id,
    parse_local_id,
    set_instance_namespace,
    urn_for,
)


def test_the_scheme_covers_the_ids_the_codebase_already_mints():
    """Statement, evaluation and project codes parse under the one scheme."""
    from backend.store.evaluation_ids import evaluation_public_id
    from backend.store.project_ids import format_project_id
    from backend.store.statement_ids import format_public_id, prefix_for

    statement = format_public_id(
        prefix_for(supports=True, consideration_key="biological_plausibility",
                   study_type="experimental — in vivo"), 42)
    evaluation = evaluation_public_id("31", 9, "31")
    project = format_project_id(7)

    assert parse_local_id(statement)[0] is EntityKind.STATEMENT
    assert parse_local_id(evaluation)[0] is EntityKind.EVALUATION
    assert parse_local_id(project)[0] is EntityKind.PROJECT


def test_an_aop_wiki_number_is_not_a_ponder_id():
    assert not is_ponder_minted("1688")
    assert not is_ponder_minted("aaaaaaaa-0000-4000-8000-000000000100")
    with pytest.raises(MalformedPonderId):
        parse_local_id("KE-42")


@pytest.mark.parametrize("kind", list(EntityKind))
def test_every_kind_round_trips_through_the_scheme(kind):
    local = format_local_id(kind, 42)
    assert parse_local_id(local)[0] is kind
    assert urn_for(local) == f"urn:ponder:{kind.value}:{local}"
    assert guid_for(local) == guid_for(local), "the GUID is deterministic"


def test_two_kinds_with_the_same_number_are_different_entities():
    ke, ker = format_local_id(EntityKind.KEY_EVENT, 42), format_local_id(
        EntityKind.RELATIONSHIP, 42)
    assert ke != ker and guid_for(ke) != guid_for(ker)


def test_an_instance_namespace_separates_two_deployments():
    local = format_local_id(EntityKind.KEY_EVENT, 42)
    root = guid_for(local)
    try:
        set_instance_namespace("instance-b")
        assert guid_for(local) != root
    finally:
        set_instance_namespace(None)
    assert guid_for(local) == root


def test_allocation_never_re_issues_a_number(tmp_path):
    import duckdb

    conn = duckdb.connect()
    conn.execute("CREATE TABLE statement_id_seq (prefix VARCHAR PRIMARY KEY, "
                 "next_value BIGINT)")
    issued = [next_local_id(conn, EntityKind.KEY_EVENT) for _ in range(5)]
    assert issued == ["PK0001", "PK0002", "PK0003", "PK0004", "PK0005"]
    assert len(set(issued)) == 5
    other = next_local_id(conn, EntityKind.RELATIONSHIP)
    assert other == "PR0001", "each kind counts under its own prefix"


def test_a_derived_kind_cannot_be_allocated():
    assert EntityKind.EVALUATION not in ALLOCATED_KINDS
    with pytest.raises(MalformedPonderId):
        next_local_id(None, EntityKind.EVALUATION)


def test_describe_gives_an_export_everything_it_needs():
    d = describe("PK0042")
    assert d["kind"] == "ke" and d["allocated"] is True
    assert d["urn"] == "urn:ponder:ke:PK0042"
    assert len(d["guid"]) == 36
```

### `tests/unit/test_fork_on_edit.py`

```python
"""NH-11 (OD-14): editing an AOP-Wiki entity forks it.

The fork carries ``derived_from=<wiki id>``, a new GUID, ``source=Other`` and
the note "proposed revision of Event N (snapshot X)". The tracker's acceptance
criterion is the last line: the ingested structure stays byte-identical.
"""

from __future__ import annotations

from lxml import etree

from backend.ingestion import fetch_ke, fetch_ker
from backend.sources.forking import (
    FORK_SOURCE, fork_key_event, fork_note, fork_relationship, is_fork,
)
from backend.sources.identifiers import EntityKind, format_local_id, guid_for
from backend.sources.source_ref import SourceKind
from tests.unit.conftest import FIXTURE_RELEASE

LOCAL_KE = format_local_id(EntityKind.KEY_EVENT, 1)
LOCAL_KER = format_local_id(EntityKind.RELATIONSHIP, 1)


def test_the_ingested_structure_stays_byte_identical(pinned_snapshot):
    """The acceptance criterion. Serialise, fork, edit the fork, compare."""
    ke = fetch_ke("100", pinned_snapshot)
    before = ke.model_dump_json()

    forked = fork_key_event(ke, local_id=LOCAL_KE, by="L. Ladeira")
    forked.title = "A revised title the user typed"
    forked.description = "Revised description."

    assert ke.model_dump_json() == before, "the fork edited the ingested structure"
    assert ke.model_dump_json().encode() == before.encode()
    assert fetch_ke("100", pinned_snapshot).model_dump_json() == before, \
        "re-reading the snapshot gives the same bytes after a fork"


def test_the_fork_carries_derived_from_a_new_guid_and_source_other(pinned_snapshot):
    ke = fetch_ke("100", pinned_snapshot)
    forked = fork_key_event(ke, local_id=LOCAL_KE, by="L. Ladeira")

    assert is_fork(forked)
    assert forked.source_ref.source is SourceKind.PONDER_FORK
    assert forked.source_ref.derived_from == "100"
    assert forked.source == FORK_SOURCE == "Other"
    assert forked.id == guid_for(LOCAL_KE) != ke.id, "a new GUID, not the wiki's"
    assert forked.aop_wiki_id is None, "a fork carries no AOP-Wiki number"
    assert forked.source_internal_id == LOCAL_KE
    assert forked.uri == "urn:ponder:ke:PK0001"


def test_the_fork_keeps_the_snapshot_it_was_forked_from(pinned_snapshot):
    ke = fetch_ke("100", pinned_snapshot)
    forked = fork_key_event(ke, local_id=LOCAL_KE)
    assert forked.source_ref.sha256 == pinned_snapshot.sha256
    assert forked.source_ref.release_date == FIXTURE_RELEASE


def test_the_vendor_note_names_the_entity_and_the_snapshot(pinned_snapshot):
    ke = fetch_ke("100", pinned_snapshot)
    forked = fork_key_event(ke, local_id=LOCAL_KE)
    assert fork_note(forked) == (
        f"proposed revision of Event 100 (snapshot {FIXTURE_RELEASE})")

    ker = fetch_ker("1688", pinned_snapshot)
    forked_ker = fork_relationship(ker, local_id=LOCAL_KER)
    assert fork_note(forked_ker) == (
        f"proposed revision of Relationship 1688 (snapshot {FIXTURE_RELEASE})")


def test_the_note_travels_into_the_xml_export(wiki_ker_record, pinned_snapshot):
    from backend.synthesis.xml_builder import build_ker_xml

    forked = fork_key_event(wiki_ker_record.upstream_ke, local_id=LOCAL_KE)
    wiki_ker_record.upstream_ke = forked
    xml = etree.tostring(build_ker_xml(wiki_ker_record), encoding="unicode")
    assert "proposed revision of Event 100" in xml
    assert 'derived-from="100"' in xml
    assert "ponder-fork" in xml


def test_a_fork_of_a_legacy_structure_still_says_what_it_proposes():
    """A structure with no provenance block can still be forked; the note says
    the snapshot was not recorded rather than inventing one."""
    from backend.models.xsd_types import KeyEventStructure

    legacy = KeyEventStructure(id="386", aop_wiki_id="386", title="t",
                               short_name="s", description="d")
    forked = fork_key_event(legacy, local_id=LOCAL_KE)
    assert fork_note(forked) == (
        "proposed revision of Event 386 (snapshot snapshot not recorded)")
```

### `tests/unit/test_ponder_signoff.py`

```python
"""NA-23: the Ponder sign-off record for AI-drafted fields.

Two assertions: an unsigned field shows "AI-drafted, not expert reviewed", and
editing after sign-off resets the status. A sign-off is local quality control
and is never rendered as review, endorsement, validation or approval without
"in Ponder" beside it (plan §3.4).
"""

from __future__ import annotations

from backend.models.evaluation import TopicResult
from backend.sources.source_ref import UNSIGNED_FIELD_NOTE, PonderStatus
from backend.synthesis.policy_text import unqualified_authority_words
from backend.synthesis.source_labels import label_text

DRAFT = "A narrative drafted from the retrieved literature."


def test_an_unsigned_field_says_it_was_not_expert_reviewed():
    status = PonderStatus.drafted(DRAFT)
    assert status.drafted_by == "llm" and not status.is_signed()
    assert UNSIGNED_FIELD_NOTE in status.label()
    assert status.label().startswith("Ponder status: machine-drafted")


def test_a_field_with_no_status_at_all_reads_the_same_way():
    assert UNSIGNED_FIELD_NOTE in PonderStatus().label()


def test_a_sign_off_names_the_person_and_stays_inside_ponder():
    status = PonderStatus.drafted(DRAFT).sign_off("L. Ladeira", DRAFT)
    assert status.is_signed()
    assert "checked in Ponder by L. Ladeira" in status.label()
    assert UNSIGNED_FIELD_NOTE not in status.label()
    assert not unqualified_authority_words(status.label()), \
        "a sign-off must not read as review, approval or validation"


def test_editing_after_sign_off_resets_the_status():
    status = PonderStatus.drafted(DRAFT).sign_off("L. Ladeira", DRAFT)
    signed_hash = status.draft_hash

    status.after_edit(DRAFT + " One more sentence.")
    assert not status.is_signed(), "the sign-off did not survive the edit"
    assert status.approved_in_ponder_by == ""
    assert status.draft_hash != signed_hash
    assert status.drafted_by == "user"
    assert UNSIGNED_FIELD_NOTE in status.label()


def test_re_saving_the_same_text_is_not_an_edit():
    status = PonderStatus.drafted(DRAFT).sign_off("L. Ladeira", DRAFT)
    status.after_edit(DRAFT)
    assert status.is_signed(), "an unchanged text must not drop the sign-off"


def test_the_status_of_one_field_travels_into_the_rendered_label():
    topic = TopicResult(topic_key="biological_plausibility", kind="rated",
                        narrative=DRAFT,
                        ponder_status=PonderStatus.drafted(DRAFT))
    from backend.sources.source_ref import SourceKind, SourceRef

    ref = SourceRef(source=SourceKind.PONDER_AUTHORED,
                    ponder_status=topic.ponder_status)
    assert UNSIGNED_FIELD_NOTE in label_text(ref)

    topic.ponder_status.sign_off("L. Ladeira", DRAFT)
    ref.ponder_status = topic.ponder_status
    assert "checked in Ponder by L. Ladeira" in label_text(ref)


def test_an_unsigned_topic_renders_the_note_on_the_html_page(wiki_ker_record):
    from backend.synthesis.aopwiki_page import build_aopwiki_page_html

    html = build_aopwiki_page_html(wiki_ker_record)
    section = html[html.index('id="bio_plausibility"'):]
    section = section[:section.index("</section>")]
    assert UNSIGNED_FIELD_NOTE in section


def test_a_signed_topic_renders_the_signature_on_the_html_page(wiki_ker_record):
    from backend.synthesis.aopwiki_page import build_aopwiki_page_html

    topic = wiki_ker_record.topic_results["biological_plausibility"]
    topic.ponder_status = PonderStatus.drafted(topic.narrative).sign_off(
        "L. Ladeira", topic.narrative)
    html = build_aopwiki_page_html(wiki_ker_record)
    section = html[html.index('id="bio_plausibility"'):]
    section = section[:section.index("</section>")]
    assert "checked in Ponder by L. Ladeira" in section
```

### `tests/unit/test_sources_register.py`

```python
"""NF-02: the sources register is complete, and nothing is attributed off-register.

The tracker's acceptance: the test fails on any entry missing a version,
licence, access date or checksum where applicable, and fails on a name in
``NOTICE`` that is absent from the register.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.sources import register

ROOT = Path(__file__).resolve().parents[2]
NOTICE = ROOT / "NOTICE"


def test_the_register_exists_and_parses():
    data = register.load()
    assert data["meta"]["seeded_from"].endswith("PONDER_REVISED_PLAN_2026-12-09.md")
    assert len(register.entries()) >= 19


def test_every_entry_is_complete():
    problems = register.incomplete_entries()
    assert not problems, "incomplete register entries: " + "; ".join(
        f"{name}: {what}" for name, what in problems)


def test_an_entry_missing_a_licence_fails(tmp_path):
    bad = tmp_path / "SOURCES.yaml"
    bad.write_text(
        "meta: {}\nsources:\n"
        "  - name: A source\n    identifier: x\n    version: '1'\n"
        "    access_date: '2026-12-09'\n    used_for: y\n    verified: full\n")
    problems = register.incomplete_entries(bad)
    assert ("A source", "missing licence") in problems


def test_an_entry_that_pins_a_file_without_a_checksum_fails(tmp_path):
    bad = tmp_path / "SOURCES.yaml"
    bad.write_text(
        "meta: {}\nsources:\n"
        "  - name: A pinned file\n    identifier: x\n    version: '1'\n"
        "    licence: CC0\n    access_date: '2026-12-09'\n    used_for: y\n"
        "    verified: full\n    checksum_applicable: true\n    checksum: null\n")
    assert ("A pinned file", "pins a file but records no checksum") in \
        register.incomplete_entries(bad)


def test_the_active_snapshot_row_carries_the_digest_the_code_pins():
    row = next(e for e in register.entries()
               if e["name"] == "AOP-Wiki quarterly XML export")
    assert row["checksum"].startswith("sha256:")
    assert len(row["checksum"].split(":")[1]) == 64
    assert row["version"].startswith("2026-10-01")


def test_a_name_attributed_in_notice_must_be_in_the_register():
    if not NOTICE.exists():
        pytest.skip("no NOTICE file is committed; see the owner decision on "
                    "whether one is added (NF-01 named it, NF-01a did not)")
    attributed = [line.strip() for line in NOTICE.read_text().splitlines()
                  if line.strip() and not line.strip().startswith("#")]
    unknown = register.unregistered_names(attributed)
    assert not unknown, f"attributed but not registered: {unknown}"


def test_a_source_not_yet_pinned_says_why_and_names_the_task():
    """A blank checksum reads like "none applies"; a pending one says otherwise."""
    pending = register.pending_checksums()
    assert pending, "the register claims every pinned file already has a digest"
    for name, reason in pending:
        assert reason, f"{name} has no checksum and no reason for it"
    assert "AOP-Wiki XML schema" not in {n for n, _ in pending}, \
        "a file committed in this repository can always be hashed"


def test_the_vendored_xsd_digest_matches_the_file():
    import hashlib

    row = next(e for e in register.entries() if e["name"] == "AOP-Wiki XML schema")
    actual = hashlib.sha256((ROOT / "schema" / "aop-wiki.xsd").read_bytes()).hexdigest()
    assert row["checksum"] == f"sha256:{actual}"
```

### `tests/unit/test_vocabulary.py`

```python
"""NO-01 and NO-02: one vocabulary, generated artefacts, no second level scheme.

NO-02's acceptance is the first test: the level vocabulary equals the XSD
enumeration exactly, in order. NO-01's acceptance has two halves; the staleness
half is here in full, and the literal-lint half is applied to the packages this
phase owns (see ``test_no_status_or_level_literal_in_the_owned_packages`` and
the note on it).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from lxml import etree

from backend.vocab import generate
from backend.vocab.terms import CONFIDENCE_CROSSWALK, SCHEMES, as_confidence, notations

ROOT = Path(__file__).resolve().parents[2]
XSD = ROOT / "schema" / "aop-wiki.xsd"
NS = {"xs": "http://www.w3.org/2001/XMLSchema"}


def _xsd_enumeration(type_name: str) -> list[str]:
    root = etree.parse(str(XSD)).getroot()
    node = root.find(f'.//xs:simpleType[@name="{type_name}"]', NS)
    return [e.get("value") for e in node.findall(".//xs:enumeration", NS)]


# ── NO-02 ────────────────────────────────────────────────────────────────────

def test_the_level_vocabulary_equals_the_xsd_enumeration_exactly_in_order():
    assert list(notations("biological_level")) == _xsd_enumeration(
        "biological-organization-level-type")


def test_there_is_only_one_level_scheme():
    """``bio_levels.LEVEL_LADDER`` and the enum are now the same list."""
    from backend.assessment.bio_levels import LEVEL_LADDER
    from backend.models.xsd_types import BiologicalOrganizationLevel

    assert tuple(LEVEL_LADDER) == notations("biological_level")
    assert [m.value for m in BiologicalOrganizationLevel] == list(
        notations("biological_level"))


def test_the_confidence_vocabulary_equals_the_xsd_enumeration():
    assert list(notations("confidence")) == _xsd_enumeration("confidence-level-type")


def test_the_two_confidence_schemes_are_mapped_and_not_merged():
    """They share three values and differ in the fourth, which is the point."""
    rating = set(notations("confidence"))
    evidence = set(notations("evidence_confidence"))
    assert rating & evidence == {"High", "Moderate", "Low"}
    assert rating - evidence == {"Not Specified"}
    assert evidence - rating == {"Insufficient"}
    assert as_confidence("Insufficient") == "Not Specified"
    assert set(CONFIDENCE_CROSSWALK) == evidence


def test_the_existing_enums_agree_with_the_vocabulary():
    from backend.models.aop import Adjacency, AuthoredOrigin, KeyEventRole, LevelOrigin, LinkStatus
    from backend.models.evaluation import EvidenceConfidence, StatementStatus
    from backend.models.xsd_types import ConfidenceLevel, KERDetailLevel

    pairs = {
        "confidence": ConfidenceLevel, "evidence_confidence": EvidenceConfidence,
        "ker_detail_level": KERDetailLevel, "key_event_role": KeyEventRole,
        "adjacency": Adjacency, "review_status": StatementStatus,
        "run_state": LinkStatus, "authored_origin": AuthoredOrigin,
        "level_origin": LevelOrigin,
    }
    for key, enum in pairs.items():
        assert [m.value for m in enum] == list(notations(key)), \
            f"{enum.__name__} has drifted from the {key} vocabulary"


# ── NO-01: the generator ─────────────────────────────────────────────────────

def test_the_generated_files_are_not_stale():
    stale = generate.stale()
    assert not stale, ("regenerate with `python -m backend.vocab.generate`: "
                       + ", ".join(p.name for p in stale))


def test_the_generator_emits_python_typescript_and_prompt_lists():
    out = generate.generated()
    assert {p.suffix for p in out} == {".py", ".ts"}
    py = out[generate.PY_PATH]
    ts = out[generate.TS_PATH]
    prompts = out[generate.PROMPTS_PATH]
    for scheme in SCHEMES.values():
        assert f"class {scheme.enum_name}(str, Enum)" in py
        assert f"export type {scheme.enum_name} =" in ts
    assert "Not Specified" in prompts and '"confidence":' in prompts


def test_a_term_added_to_the_data_makes_the_committed_files_stale(monkeypatch):
    from backend.vocab import terms

    patched = dict(SCHEMES)
    scheme = patched["adjacency"]
    patched["adjacency"] = terms.Scheme(
        key=scheme.key, title=scheme.title, source=scheme.source,
        closed=scheme.closed, enum_name=scheme.enum_name,
        concepts=scheme.concepts + (terms.Concept("unknown", "unknown", "x"),))
    monkeypatch.setattr(generate, "SCHEMES", patched)
    assert generate.stale(), "an added term did not make the generated files stale"


# ── NO-01: the literal lint, over the packages this phase owns ───────────────

#: NO-01 asks for the lint over all of ``backend/`` and ``frontend/src``.
#: Applying it there fails today in modules this phase does not own (the API
#: layer and the front end hold these literals), so the lint runs over the
#: packages Phase 3 owns and the rest is reported, not asserted.
OWNED = ("backend/sources", "backend/vocab", "backend/synthesis/source_labels.py",
         "backend/synthesis/policy_text.py")

_LEVELS = [re.escape(v) for v in notations("biological_level")]
_LITERAL = re.compile(r'"(' + "|".join(_LEVELS + ["pending", "running", "cancelled"]) + r')"')


def test_no_status_or_level_literal_in_the_owned_packages():
    offenders: list[str] = []
    for rel in OWNED:
        target = ROOT / rel
        files = [target] if target.is_file() else sorted(target.rglob("*.py"))
        for path in files:
            if "generated" in path.parts or path.name == "terms.py":
                continue
            for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if line.lstrip().startswith("#") or ":" in line[:3]:
                    continue
                if _LITERAL.search(line):
                    offenders.append(f"{path.relative_to(ROOT)}:{i}: {line.strip()}")
    assert not offenders, "status or level literals outside the vocabulary: " + \
        "; ".join(offenders[:5])
```
