# 7B and 7C, projects, the AOP assessment tab, and authoring

**Lane:** `aop-wiki-specialist`, with `code-architect` for the build and
`toxicologist` as second reader on the rules.
**Base:** `ponder` at c74c6b7 plus the two approved Phase 1 patches.
**Date:** 2026-12-11.
**Nothing here is applied to `/home/ladeira/ponder_dev/ponder`.** Every change
below is a proposed diff or a new file, quoted in full at the end.

## Verdict, four lines

**Passed its acceptance test.** NA-06 (P0, versioned authored CRUD: 409 on the
second edit from one read, 409 on deleting a key event an AOP uses, version n
still readable), NA-16, NA-07, NH-12, NH-04, NH-03, NH-05, NH-06, NH-17 (both
clauses, backend and DOM), NU-06, NU-09, and the NH-11 gap Phase 3 left open
(the route that forks an AOP-Wiki entity on edit). Suite 899 → **1004 passed,
21 skipped**, backend; **99 → 159** frontend tests, `tsc --noEmit` and
`vite build` clean.

**Failed its acceptance test.** Nothing failed a clause it was run against.

**Not exercised.** NU-10's acceptance clause end to end ("a member of project B
never sees an AOP that belongs to project A") — the server half is NA-05's and
is not in this tree, so it is covered here only at NA-16's route level with a
substituted `project_items` table; the authored routes' project scoping, which
needs NA-05's `ITEM_PARAMS` and therefore runs as an administrator in these
tests; anything needing a provider key or ORCID (`.env` is masked to
`/dev/null`); **NA-17 (P2) was not reached at all**.

**The owner must decide.** Which identifier scheme mints an authored key event
(NF-12's `PK…` or NA-04's `uke:`), who owns global migration 6, whether
`auth.ITEM_PARAMS` gains `authored_ker_id`, where NH-12's action list comes
from, and which hash-route shape survives — NU-03's parameter array or the
single identifier NU-06 needed here. Eleven decisions, numbered below.

## Declarations, before anything else

Reductions, substitutions and skips in this lane's work:

1. **`project_items` is substituted.** NA-05 owns `backend/store/entities_db.py`
   and it is not in this tree. NA-16's tests create the table from
   `tests/unit/_project_items_fixture.py`, which quotes Phase 2's own DDL and
   defers to the module when it is present. Nothing in `backend/` imports that
   fixture.
2. **The authored routes do not place a new entity in a project in this tree.**
   `_place_in_project` imports `backend.store.entities_db` and logs a no-op when
   it is absent. An entity in no project is refused by NA-05's middleware, which
   is the correct failure, so this fails closed.
3. **Project-scoped access to the authored routes is not exercised.** The policy
   entries are written as they will be enforced (`read`, `assess`), which needs
   NA-05's `ITEM_PARAMS`; before that merges, only an administrator reaches
   them. The HTTP tests therefore run as the administrator. The non-member
   refusal IS exercised, on NA-16's routes, where the base middleware already
   resolves `project_id`.
4. **No live model call, no ORCID call, no network.** `.env` is masked. Nothing
   in this lane calls a provider; the one place a model could have been invited
   in — NH-12's component terms — is a lookup against a pinned vocabulary by
   construction.
5. **The Handbook anchors for Tables 5, 6 and 7 are stated by section, not by
   page.** No Handbook PDF is in this repository and nothing in it quotes a page
   for those three tables. Table 1, 2 and 3 reuse the anchors the codebase
   already carries (Annex 1 items 1-3, p.45/p.47). D7B-06 asks the owner to
   confirm the Annex and page for 5, 6 and 7 against the document.
6. **NH-04's lint is five regular expressions over prose.** It is a flag, not a
   verdict; its word lists have not been validated against a corpus of real KE
   descriptions. D7C-07.
7. **NA-17 (P2) was not reached.** Design only, in "Not reached" below.
8. **NU-10 is built and tested as components; one wiring is not done.** The
   project selector and the corrected wording are wired into `AopEntry`; the
   chips, "Move to project" and the visibility control are built, tested and
   NOT yet placed in `Console.tsx`'s project card. Stated plainly rather than
   claimed.

## What I RAN, and what I only READ

**RAN.** `pytest tests` on the base (899 passed, 21 skipped — the figure the
brief states, reproduced) and after this lane's work (1004 passed, 21 skipped);
each new test module on its own; `npx vitest run` (99 → 159); `npx tsc
--noEmit`; `npx vite build`; a route-classification sweep over the live app
asserting that every route this lane adds has a `ROUTE_POLICY` entry.

**READ.** Phase 2's security review (NA-05, the fourteen-route policy table,
`entities_db`, `visibility.py`, `ITEM_PARAMS`), Phase 3's report (NF-12, NH-11,
`forking.py`, `source_ref.py`), Phase 5's report (migrations 7-13, `entity_ids`,
`ontology/components.py`), the revised plan at lines 813-939, and
`schema/aop-wiki.xsd` for the key-event component rules. None of those three
lanes' code is importable here; everything below is written to the interfaces
their reports state.

---

# Task by task

## 7C, in the order the budget demanded: P0 first

### NA-06 · P0 · Versioned CRUD for authored KEs and KERs

> *Done when:* two concurrent PUTs give one 200 and one 409; deleting a KE in
> use returns 409; version n stays readable after an edit.

**Met. RAN: `tests/unit/test_authored_crud.py`, 14 tests, all pass.**

| Clause | Test | Evidence |
|---|---|---|
| two concurrent PUTs → 200 and 409 | `test_two_edits_from_one_read_give_one_200_and_one_409`, `test_two_threads_editing_the_same_entity_leave_one_version_each` | Both edits carry the same `If-Match`; the first returns 200 and version 2, the second 409 with "no longer current". Run through a thread pool as well: whatever the interleaving, the codes are `[200, 409]` and the version list is `[1, 2]` — no gap, no duplicate. |
| deleting a KE in use → 409 | `test_deleting_a_key_event_an_aop_uses_is_refused` | The refusal names the AOP (`aop-1`) and the consequence; the entity is still readable afterwards. |
| version n readable after an edit | `test_an_earlier_version_is_readable_after_an_edit` | `GET …/versions/1` returns the first title and description after the second version exists, and says `is_current: false`. |

Three things worth naming in the design, because each is the difference between
a rule and the appearance of one:

* **The compare-and-swap is the INSERT.** Reading the current version and
  writing `current + 1` is a check-then-act that two requests pass together.
  The primary key on `(entity_id, version)` is what separates them, so the
  losing writer fails in the database. `test_the_losing_writer_fails_in_the_
  database_not_in_a_check` drives that path directly, with the etag check
  satisfied and the row already taken.
* **A missing `If-Match` is 428, not a silent overwrite.** The task names 409
  for a stale precondition; an absent one is a different error and gets a
  different code and a sentence saying what to send.
* **A delete is soft and the versions survive it.** `versions_kept: 2` after
  deleting an edited entity; the row is still readable with
  `include_deleted=True`, which is what an export of an AOP that used it needs.

Also covered: fork (`derived_from` set, original untouched), the authored
entity marking itself (`source="Other"`, `aop_wiki_id=null`, `origin="custom"`,
`source_internal_id == id`), and the refusals for an untitled key event and a
relationship with one event at both ends.

### NA-07 · P1 · Authored entities inside AOPs

> *Action:* `authored_id` and `authored_version` on `AopKeyEvent` and
> `AopKerLink`; a stale-version flag; a "used in N AOPs" count (from NH-16).
> Old inline payloads still load.

**Met. RAN: `tests/unit/test_authored_in_aops.py`, 8 tests, all pass.**

* The two fields are on both models, defaulting to `""`/`0`, so **an AOP payload
  written before they existed still validates** — `test_an_aop_payload_without_
  the_fields_still_loads` builds one from a raw dictionary. The defaults ARE the
  migration: there is no backfill to get wrong.
* `AopEvaluationRecord.authored_refs()` reports both kinds together;
  `stale_authored()` compares the version the AOP was built against with the
  entity's current version and reports `behind_by`. **Nothing is upgraded
  silently** — adopting a newer key event would change what an assessment was
  made about.
* The count comes from `authored_usage`, synced in `AopStore.save`. Two AOPs
  using one entity give `used_in_aops: 2`; removing the element from one AOP
  releases it and the delete then succeeds. The version recorded is the version
  IN USE, not the newest (`test_the_version_in_use_is_the_one_recorded_not_the_
  newest`).

### NH-11 · P1 · Editing an AOP-Wiki entity forks it (OD-14)

> *Done when:* the ingested structure stays byte-identical.

**Already built in Phase 3 and NOT rebuilt. The gap it recorded is closed here.**

Phase 3's report states, under NH-11: "What is NOT built here: the API route
that calls this on an edit, and the allocation of the local id at that point.
Both live in `app.py` and the store. See D3-08." That route is now
`POST /authored/ke|ker/from-wiki`.

**RAN: `tests/unit/test_fork_wiki_entity_route.py`, 5 tests, all pass.** The
acceptance clause is asserted over the route, not over the module: the key
event is serialised from the snapshot, forked through the route, and serialised
again — byte-identical. The fork carries `derived_from`, `source="Other"`,
`aop_wiki_id=null`, `source_internal_id == id`, and the vendor note "proposed
revision of Event 100 (snapshot …)".

The route calls `backend.sources.forking` when it is importable and records
which path produced the fork in the payload (`forked_by_module`). In this tree
the module is absent, so the same re-identification is applied inline and the
payload says so — **a fork made before Phase 3 merges is distinguishable from
one made after it**, which is the property that matters for a record that will
outlive both.

**Gap reported against Phase 3, as the brief asks:** `forking.fork_*` takes
`local_id` and leaves its allocation to the caller, so until NF-12's
`next_local_id` is importable the id comes from NA-04's `entity_ids` or, failing
that, this lane's fallback. That is D7B-01, and it is the only gap I found.

### NH-12 · P1 · KE event components

> *Done when:* a component without an action is rejected, and a term the lookup
> did not resolve is rejected.

**Met. RAN: `tests/unit/test_ke_components.py`, 14 tests, all pass** — each
clause twice, once at the validator and once at the save path, because a rule
enforced only in the editor is a rule the API does not have.

The grounding is in this repository: `schema/aop-wiki.xsd` lines 304-317 define
`biological-event` with `action-id` **required** and `object-id`/`process-id`
optional. So "the action term is required" is a schema rule, quoted in the
refusal, and not a Ponder preference.

**"A fixed list", concretely: the snapshot's own `<biological-action>` terms.**
Pinning the action vocabulary to the loaded AOP-Wiki release rather than to a
constant in Python means the list moves when the release moves, and that a term
is accepted here if and only if an export can reference it.
`vocabulary_from_snapshot` indexes all three document-level vocabularies
(`biological-object`, `biological-process`, `biological-action`) by GUID,
ontology CURIE and label. A new fixture,
`tests/fixtures/aop/ke_components.xml`, carries them.

A model-emitted CURIE is refused rather than stored: "`GO:9999999` did not
resolve to a process term in the pinned vocabulary. A process term is taken
from an ontology lookup and never from text a model wrote: an identifier that
nobody resolved exports as an annotation and reads as one."

### NH-04 · P1 · Modularity lint

> *Done when:* an unresolved flag blocks Ponder sign-off.

**Met. RAN: `tests/unit/test_modularity_lint.py`, 13 tests, all pass.**

Five rules, each returning the span it fired on: a description that names
another KE/KER/AOP, MIE or AO wording, stressor framing, threshold or dose
wording, and — for a relationship — a reference to a key event outside its own
pair. A modular description produces no flag at all, which is the half that
decides whether a lint survives contact with authors.

The gate is `assert_sign_off_allowed(report)`, which raises `SignOffBlocked`
naming the open rules. It is written to NA-23's interface: `PonderStatus.
sign_off` is the only writer of a sign-off, so the gate belongs immediately
before it. **A flag is answered, not deleted** — the answer is kept on the flag,
because "raised and justified" is a different record from "never raised". The
flags are recomputed on every save and the stored answers are carried onto
them, so removing the offending sentence clears the flag and introducing a new
one raises it even though an earlier flag was answered.

### NH-03 · P1 · Structural validation

> *Done when:* there is one failing fixture per rule, and a valid fixture
> produces no violation.

**Met. RAN: `tests/unit/test_aop_structure_rules.py`, 14 tests, all pass.**

| Rule | Failing fixture | Valid fixture |
|---|---|---|
| every KE on a solid MIE→AO path | a fourth event reachable from nothing | — |
| no cycles | AO → middle KE added | — |
| divergence only from a common MIE | two MIEs, two AOs, branches that never meet | two AOs sharing an upstream event: no violation |
| convergence only on a common AO | same fixture | same |
| one level per KE | a KE with no level | — |
| an AO at organ level or higher | an AO declared Cellular | — |
| KER titles "X leads to Y" | "CYP17 and fertility" | a title naming the wrong pair is a WARNING, not an error |
| short-name limits | a 200-character short name | — |
| the title template | "CYP17 and fertility" as the AOP title | — |
| (all of them) | — | `_valid()` produces `report.violations == []` |

A violation is a finding with a severity, not an exception: the point of the
pass is to list everything wrong at once. `readiness_blockers()` is the
narrower question export asks, and it deliberately ignores the title template —
an AOP whose title does not follow the template exports perfectly well.

### NU-09 · P1 · `AopEditPanel` on `SidePanel`

> *Done when:* a user-authored KE and KER persist with no AOP-Wiki link, and a
> wiki title is read-only unless it is forked.

**Met, with one stated substitution. RAN:
`frontend/src/components/aop/__tests__/AopEditPanel.test.tsx`, 14 tests, all
pass.**

* **The extraction is done.** `KeyEventEditor` and `RelationshipSection` (and
  `KeyEventSection`, `Alert`, the drafts, the blockers and the shared field
  styles) moved from `AopAuthor.tsx` into `frontend/src/components/aop/
  editors.tsx`. `AopAuthor.tsx` lost 593 lines and imports them back;
  `keyEventBlockers` is re-exported so the existing test keeps its import site.
  The nine existing `AopAuthor` tests pass unchanged.
* **`SidePanel` is injected, not imported.** NU-02 is the 7A lane's and is not
  in this tree. The panel takes `panel?: ({title, onClose, dirty, children,
  footer}) => JSX` and falls back to a plain `role="dialog"` container that
  **says in the DOM that it traps no focus and guards no unsaved edit**, so a
  screen running without the real panel cannot be mistaken for one running with
  it. The contract I assumed is in "Assumptions" below.
* **Clause 1**: the badge reads exactly "user-authored in Ponder; not in
  AOP-Wiki", no `aopwiki.org` link is drawn for an authored entity, and saving
  goes to `PUT /authored/ke/{id}` with `If-Match`, or `POST /authored/ke` for a
  new one — which is where NA-06's persistence and version history are.
* **Clause 2**: with a wiki id present, the title, description and level
  controls are `disabled`, Save is disabled, and the only action is "Fork to
  edit", which posts to `/authored/ke/from-wiki` and explains that the local
  copy proposes a revision and leaves AOP-Wiki's record untouched.
* Structured fields are pickers over closed lists (the biological-organisation
  ladder), never free text. Every edit is logged with its author: the panel
  reads `GET /authored/ke/{id}/versions` and lists version, note, author and
  date.

**Not done inside NU-09:** the panel edits a key event; the Relationships
section is present and names the contract but does not yet host the extracted
`RelationshipSection` editor. The extraction that makes that a small change IS
done. Stated rather than claimed.

---

## 7B

### NA-16 · P1 · `GET /projects/{pid}/aops` and `/items`

> *Done when:* one request lists N AOPs with counts and export-readiness; the
> query count does not grow with N; a non-member gets 404.

**Met. RAN: `tests/unit/test_project_items_api.py`, 8 tests, all pass.**

| Clause | Evidence |
|---|---|
| one request, counts and readiness | `n_kers`, `n_done`, `n_key_events`, `export_ready` and `export_blockers` per row, from one join of `project_items` to `aop_evaluations`. An AOP with an unassessed relationship is not export-ready and the blocker names it. |
| flat in N | The same number of statements for 1 AOP and for 12, measured on a WARM application with a counting connection, so the figure is the handler's and not the session and capability lookups every request pays. The `/items` route likewise for 3 and 9. `QUERY_BUDGET` names the handler's own budget (2 and 4). |
| non-member gets 404 | Both routes, with the body IDENTICAL to the body an invented project id returns — the existence-oracle property, asserted by comparing the two responses. A member with `read_only` rights sees their own project's AOPs. |

Export readiness is computed twice, deliberately, by two functions that must not
disagree: `readiness_from_payload` works on the stored JSON for the list (no
model validation per row), and `readiness_blockers` works on a parsed record for
the AOP's own screen. The shared clauses produce the same sentences.

### NU-06 · P1 · Console tab "AOP assessments"

> *Done when:* the row count equals the API's, and Open lands on that record's
> assessment screen.

**Met. RAN: `AopAssessmentsPanel.test.tsx` (10 tests) and `hashRoute.test.ts`
(5), all pass.**

* The existing admin tab is renamed **"KER assessments"** and the new **"AOP
  assessments"** tab sits beside it.
* One row per record the API returned; the count beside the filter says "N of M
  shown", so a filtered view cannot be mistaken for an empty installation.
  Filter and sort change neither the number of rows nor their identity.
* Open is an `<a href="#/aop/<id>">`, one per row, so it can be copied and
  survives a reload. `useHashRoute` gained a single identifier after the route
  (`parseHash`, `routeHref`), which is the smallest change that makes
  `#/aop/<id>` resolvable. **This collides with NU-03 in the 7A lane** —
  D7B-08.
* **The status chip is not colour-only**: every chip carries its own words
  ("4/6 assessed", "all 3 assessed", "no relationships", "export ready", "not
  export ready"), and `readinessLabel` says "readiness not reported" rather than
  guessing when the API did not say. An authored AOP shows "Authored here" and
  is never printed as an AOP-Wiki number.

### NU-10 · P1 · Projects UI for AOPs and privacy controls

> *Done when:* a member of project B only never sees an AOP that belongs to
> project A.

**Partly met, and the clause itself is NOT exercised end to end.** RAN:
`ProjectAopControls.test.tsx`, 17 tests, all pass.

Built and tested: `ProjectSelector` (a project is chosen, never defaulted
silently), `AopChips` (one chip per AOP the API returned FOR THAT PROJECT, with
progress in words; an authored AOP never printed as a wiki number),
`MoveToProject` (every project except the one it is in; names both ends; says so
when there is nowhere to move it), `VisibilityControl` and `VisibilityBadge`.

The privacy half follows Phase 2's `visibility.py` exactly: three project levels
and four component levels with NP-01's label text, `public` disabled for anyone
who is not a tool administrator (NP-06) with the reason in the option, and a
component set more openly than its project asking for the NP-05 confirmation
with the sentence "That is allowed, and it is recorded against your name". The
badge is text, not a colour.

**NP-04 is met**: `BANK_NOTICE` is one constant used by both surfaces, and the
tests find it beside the visibility control and inside the creation dialog, as
NP-04's own acceptance clause asks.

**The wording fix at `AopEntry.tsx:281` is applied**: "AOPs already in this
project" became "AOPs in the projects you can open", because the list is
`GET /aops` — every AOP in every project the caller belongs to. The old sentence
told a member of three projects that the other two held nothing.

**Why the clause is not exercised:** "a member of project B never sees an AOP
that belongs to project A" is enforced by NA-05's middleware and the handler
filter in Phase 2's `aop_routes` diff, neither of which is in this tree. What IS
exercised here is the same clause at NA-16's routes, with the substituted
`project_items` table. The chips render only what the API returned for the
project, which is the frontend's whole part in it.

**Not wired:** the chips, "Move to project" and the visibility control are not
yet placed in `Console.tsx`'s project card. The selector and the wording fix are
wired into `AopEntry`.

### NH-17 · P1 · AOP assessment screen in Handbook order 4A-4G

> *Done when:* there is **no AOP-wide High/Moderate/Low element** (a DOM test),
> and every block shows the KER evaluation id and version it rests on.

**Met, both clauses, at the payload and at the DOM. RAN:
`tests/unit/test_aop_assessment_view.py` (16 tests) and
`HandbookAssessment.test.tsx` (14), all pass.**

The screen is assembled server-side (`GET /aop/{aop_eval_id}/assessment`)
because §4's order is a Handbook fact: a front end that assembles its own
sections will eventually assemble them in a different order, and the difference
is invisible to everyone who has not read §4.

* **Clause 1, at the payload:** `aop_wide_call_fields(view)` walks the finished
  payload for any key that would hold an aggregate (`overall_*`, `aop_rating`,
  `rollup`, …) and returns `[]`. **At the DOM:** every element carrying
  `data-rating` also carries either `data-ker` (it is one relationship's call)
  or `data-scope="essentiality-4B"`; no rating word is drawn anywhere that names
  no owner; §4C states in words that no aggregate is produced; and every
  essentiality call sits inside the 4B section.
* **Clause 2:** every section carries a `rests_on` block listing each KER's
  evaluation id and version, marked stale where the child has moved on; every
  row of tables 1, 3 and 5 repeats the evaluation id and version beside the
  call.
* **A KER call is read-only here** and each row says where it is editable.
* **The stale flag** fires in two ways: the AOP's copied ratings disagree with
  the child's current ones, or the child's `ratings_stale` is set.
* The **NH-22 banner** comes from `policy_text` when that module is present; in
  this tree it is absent, and the payload carries a fallback that **names itself
  as a fallback and says it must be replaced before release**. The same for
  NA-21's labels through `source_labels`. Inventing the wording would be exactly
  the claim NH-22 exists to prevent.
* §4G references are assembled from what the blocks above cite, with the KERs
  that cite each one. NH-14 narrows this further and is not in this lane.

### NH-05 · P1 · Table 6, the AOP concordance table

> *Done when:* no cell value appears that is absent from the records.

**Met. RAN: `tests/unit/test_aop_tables.py`, 13 tests, all pass.**

`table6_values(table)` returns every value the table emits, and the test asserts
that set is a subset of the values present in the `StudyEvidenceRecord` dose,
time and incidence fields of the child evaluations. One row per (study,
experimental arm), one column group per key event, each cell carrying the value,
whether it was reported, and the `verbatim_quote` of the span that grounds it.

Three refusals to estimate, each with a test:

* an event with no measurement in a study is **"not reported"**, with
  `value: null` — a blank cell reads as "not measured" and an invented one reads
  as a measurement;
* two records that measured the same event in the same arm and disagree keep
  **both** values; reconciling is estimating;
* no relationship assessed means no rows at all, not an empty grid of guesses.

### NH-06 · P1 · Table 7, modulating factors

> *Done when:* two KERs sharing a factor produce one row naming both.

**Met. RAN: same module.** The factors come from each relationship's own
`modulating_factors` topic (`TopicResult.table_rows`, §3I — the KER-level table
the report renderer already emits with `factor`, `details`, `effect_on_ker`,
`references`). Two relationships reporting "Thyroid status" and "thyroid status"
produce ONE row whose `kers` is `["1688", "1689"]`, with both effects and both
references. Matching is on the name, case- and punctuation-insensitive, and
**nothing else**: deciding that "Hypothyroidism" and "Low thyroid hormone" are
one factor is a judgement, and a merge nobody can see is worse than two rows —
asserted by a test.

### NA-17 · P2 · One project-membership table

**NOT REACHED.** See "Not reached" below.

---

## Not reached, precisely

1. **NA-17 (P2), unify `evaluation_projects` into `project_items`.** Not
   designed beyond this paragraph and not implemented. The shape is a migration
   15 that copies `evaluation_projects` rows into `project_items` with
   `item_kind='evaluation'`, a read path in `CausalityStore.projects_of_
   evaluation` that unions both while the old table survives, and a cut-over
   that drops it. It touches `backend/store/db.py` in five places that Phase 5's
   diff also touches, which is the reason it was left: landing it before Phase 5
   merges would produce a conflict in the one file both lanes rewrite. D7B-09.
2. **NU-10's wiring into `Console.tsx`'s project card** (components built and
   tested; placement not done).
3. **NU-09's relationship editing inside the panel** (the extraction is done;
   the panel hosts the key event editor only).
4. **The authored routes' project scoping, exercised** (needs NA-05).
5. **Anything needing a provider key, ORCID or the network.**

---

# Assumptions about unmerged work

Every one of these is an interface I wrote against and could not execute.

1. **NA-05 / `backend/store/entities_db.py`** provides `ITEM_KINDS` including
   `authored_ke` and `authored_ker`, and the functions
   `projects_of_item(conn, kind, item_id)`, `add_item_to_project(conn, *,
   project_id, kind, item_id, added_by)`, `items_in_projects(conn, kind,
   project_ids)` and `PROJECT_ITEMS_DDL`, with `project_items(project_id,
   item_kind, item_id, added_at, added_by)` keyed on the first three. NA-16's
   SQL and the authored routes' placement are written to exactly that.
2. **`auth.ITEM_PARAMS` maps a path parameter to an item kind**, and currently
   names `authored_id → authored_ke`. I assumed a relationship route needs its
   own parameter and used `authored_ker_id`; one line must be added to that map.
   D7C-03.
3. **The capability vocabulary gains `approved`** (Phase 2). This tree's matrix
   does not have it, so the new routes are classified `signed_in` where Phase 2
   would say `approved`, and `read`/`assess` where it scopes by project. D7B-04.
4. **Migrations 7-13 are taken** (Phase 5), and 6 is `entities_db`'s (Phase 2) —
   even though Phase 5's report says 6 is reserved for NRL-03. The authored
   layer takes **14**. D7B-02.
5. **NF-12 `backend/sources/identifiers.py`** exposes `EntityKind`,
   `next_local_id(conn, kind)`, `urn_for`, `guid_for`; **NA-04
   `backend/store/entity_ids.py`** exposes `new_ke_id()`/`new_ker_id()`. The
   minting function tries NA-04 first, then NF-12, then a local fallback, and
   the fallback is never reached once either lands. D7B-01.
6. **NH-11 `backend/sources/forking.py`** exposes `fork_key_event(structure, *,
   local_id, by)`, `fork_relationship(...)` and `fork_note(structure)`, deep-
   copies before re-identifying, and sets `source="Other"`. The from-wiki route
   calls exactly that and records which path produced the fork.
7. **NH-22 `backend/synthesis/policy_text.py`** carries the fixed independence
   statement as `INDEPENDENCE_STATEMENT` (or a callable of that name), and
   **NA-21 `backend/synthesis/source_labels.py`** exposes `label_for(obj)`. Both
   are read defensively and the payload says when a fallback was used.
8. **NU-02 `SidePanel`** has the props `{title, onClose, dirty, children,
   footer}` and owns the portal, the focus trap, Escape, focus return and the
   dirty guard. `AopEditPanel` passes `dirty` and renders its actions in
   `footer`.
9. **NM-02 / NO-03's ontology layer** is NOT assumed by NH-12: the component
   vocabulary is read from the loaded snapshot, so the rule holds with or
   without it. When the ontology layer lands, `ComponentVocabulary` can be fed
   from it without changing the validator.
10. **Phase 5's `backend/sources/aopwiki/adapter.py` (NA-19) replaces
    `backend/ingestion`.** `vocabulary_from_snapshot` reads the parsed tree the
    snapshot already holds and re-parses the file when it does not expose one;
    that function is the one place that knows the element names, so moving it
    onto the adapter later is a move and not a rewrite.

---

# Decisions for the owner

### D7B-01 · Which scheme mints an authored key event or relationship id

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

### D7B-02 · Who owns global migration 6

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

### D7C-03 · How a relationship route scopes itself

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

### D7B-04 · Which capability the new routes carry at merge

This tree's matrix has no `approved` tier; Phase 2 adds it.

* **(a) `signed_in` now, `approved` at merge** (what the diff does, with the
  comment saying so). *Technical:* one edit per line in
  `authored_policy.py` when Phase 2 lands. *Plain:* nothing is open that would
  not have been open anyway, and the change is a rename.
* **(b) Classify as `approved` now and merge Phase 2 first.** *Technical:* these
  routes 500 until then (an unknown capability is refused). *Plain:* the lane
  cannot be run on its own.

**Recommendation: (a).**

### D7C-05 · Where NH-12's action list comes from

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

### D7B-06 · The Handbook anchors for Tables 5, 6 and 7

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

### D7C-07 · How strict NH-04's lint should be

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

### D7B-08 · Which hash-route shape survives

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

### D7B-09 · When NA-17 lands

* **(a) After Phase 5 merges, as its own change.** *Technical:* avoids the
  conflict in `backend/store/db.py` that both lanes rewrite. *Plain:* one
  membership table, a week later.
* **(b) Now, in this lane.** *Technical:* a conflict in the one file Phase 5
  restructures most. *Plain:* sooner, with a merge somebody has to referee.
* **(c) Leave both tables permanently.** *Technical:* two code paths for "which
  project is this in" forever. *Plain:* the bug NA-05 was written to fix,
  waiting to recur.

**Recommendation: (a).**

### D7C-10 · Where the from-wiki fork route lives

This lane built `POST /authored/ke|ker/from-wiki`, which closes Phase 3's D3-08.

* **(a) Keep it in `authored_routes.py`.** *Technical:* the fork creates an
  authored entity, so it sits with the rest of that entity's lifecycle.
  *Plain:* one place to look for "where did this local copy come from".
* **(b) Move it into Phase 3's lane beside `forking.py`.** *Technical:* Phase 3
  owns the fork rule; the route then owns the store call. *Plain:* the rule and
  its route in one place, the entity's lifecycle split across two.

**Recommendation: (a)**, with Phase 3 reviewing it.

### D7B-11 · What Table 6 does with two records that disagree

* **(a) Show both values** (what this lane built). *Technical:* the cell carries
  `value` and `also`. *Plain:* the reader sees the disagreement and judges it.
* **(b) Show the first and flag the cell.** *Technical:* one value per cell.
  *Plain:* tidier table, a hidden disagreement.
* **(c) Refuse to build the row.** *Technical:* the row is dropped with a
  reason. *Plain:* a concordance table that goes blank where the evidence is
  most interesting.

**Recommendation: (a).**

---

# Findings this lane produced that were not on the backlog

1. **`frontend/src/__tests__/links.test.ts` could not survive a second test file
   in its own directory.** Its glob returns sibling tests as `./x.test.ts` while
   everything else is `../path/x.tsx`; `sourceFiles()` stripped only the `../`
   form, so `textOf()` returned `undefined` for the sibling and the test threw
   on `.includes`. Adding one test file next to it broke a passing test for a
   reason that has nothing to do with AOP-Wiki links. Fixed in the diff
   (`normalise`, plus `.test.ts`/`.test.tsx` excluded from the scan), and the
   new router test was moved to `components/__tests__/` as well.
2. **`AopStore.save` had no hook for anything that depends on what an AOP
   contains.** NA-07's usage index needs one; it is four lines
   (`_sync_authored_uses`) and it swallows its own failure so that a failure to
   index never loses the AOP being saved.
3. **A list route with no `project_id` in the path cannot be scoped by the
   middleware** — true of `GET /authored` exactly as it is of `GET /aops`, and
   handled the same way, in the handler, with a test.

---

# Proposed fixes, not applied

Everything below is a proposal. Nothing was written to
`/home/ladeira/ponder_dev/ponder`.

Suite after, measured in this lane's own copy:

```
backend   1004 passed, 21 skipped        (base: 899 passed, 21 skipped)
frontend  159 passed in 15 files         (base: 99 passed in 10 files)
tsc --noEmit  clean
vite build    clean
```

## Modified files, as diffs

### `backend/api/aop_policy.py`

```diff
diff --git a/backend/api/aop_policy.py b/backend/api/aop_policy.py
index b496fd0..ecb0044 100644
--- a/backend/api/aop_policy.py
+++ b/backend/api/aop_policy.py
@@ -46,6 +46,9 @@ AOP_ROUTE_POLICY: dict[tuple[str, str], str] = {
     # Reconciliation lookups against the loaded snapshot: no assessment is
     # exposed, exactly like ``GET /ke/search``.
     ("GET", "/aop/ke/reconcile"): "signed_in",
+    # The Handbook-ordered assessment screen (NH-17). A read of the
+    # assessment, classified with the other reads.
+    ("GET", "/aop/{aop_eval_id}/assessment"): "signed_in",
     # Exports.
     ("GET", "/aop/{aop_eval_id}/report"): "signed_in",
     ("GET", "/aop/{aop_eval_id}/aopwiki.zip"): "signed_in",
```

### `backend/api/aop_routes.py`

```diff
diff --git a/backend/api/aop_routes.py b/backend/api/aop_routes.py
index c756151..a227487 100644
--- a/backend/api/aop_routes.py
+++ b/backend/api/aop_routes.py
@@ -347,6 +347,38 @@ def make_aop_router(get_store: Callable[[], object],
 
     # ── exports ───────────────────────────────────────────────────────────────
 
+    @router.get("/aop/{aop_eval_id}/assessment")
+    async def aop_assessment(aop_eval_id: str):
+        """The assessment screen's payload, in Handbook order 4A-4G (NH-17).
+
+        Assembled here rather than in the browser because the order is a
+        Handbook fact: a front end that assembles \u00a74 in its own order will
+        eventually assemble it in a different one, and the difference is
+        invisible to everyone who has not read \u00a74.
+
+        The child evaluations are loaded once each, so the screen costs one
+        read per assessed relationship and not one per table.
+        """
+        from backend.synthesis.aop_assessment_view import build_assessment_view
+
+        record = _record(aop_eval_id)
+        store = _store()
+        children: dict = {}
+        for link in record.ker_links:
+            if link.evaluation_id and link.evaluation_id not in children:
+                child = store.get_evaluation(link.evaluation_id)
+                if child is not None:
+                    children[link.evaluation_id] = child
+        stale_authored: list[dict] = []
+        try:
+            from backend.store.authored_db import AuthoredStore
+
+            stale_authored = AuthoredStore(store).stale_in(record)
+        except Exception as exc:            # noqa: BLE001 — reported, not fatal
+            log.debug("authored staleness unavailable: %s", exc)
+        return build_assessment_view(record, children,
+                                     stale_authored=stale_authored)
+
     @router.get("/aop/{aop_eval_id}/report")
     async def aop_report(aop_eval_id: str, format: str = "md"):
         from backend.synthesis.aop_page import build_aop_page_html, render_aop_report
```

### `backend/api/app.py`

```diff
diff --git a/backend/api/app.py b/backend/api/app.py
index 0736698..15fd291 100644
--- a/backend/api/app.py
+++ b/backend/api/app.py
@@ -61,6 +61,8 @@ log = logging.getLogger(__name__)
 
 from backend.api.admin import make_admin
 from backend.api.aop_routes import make_aop_router
+from backend.api.authored_routes import make_authored_router
+from backend.api.project_items_routes import make_project_items_router
 from backend.api.auth import install_policy_middleware, make_auth
 
 app = FastAPI(title="Ponder — AOP Causality Assessment API", version=APP_VERSION)
@@ -169,6 +171,11 @@ async def _run_custom_ker_for_aop(job_id: str, spec: dict) -> str | None:
 
 app.include_router(make_aop_router(lambda: _store, lambda: _snapshot, _jobs,
                                    run_custom_ker=_run_custom_ker_for_aop))
+# Versioned authored key events and relationships (NA-06) and what a project
+# holds (NA-16). Separate routers for the reason the AOP layer is one: this
+# file carries one line per layer instead of the layer's handlers.
+app.include_router(make_authored_router(lambda: _store, lambda: _snapshot))
+app.include_router(make_project_items_router(lambda: _store))
 # Default-deny policy over every route. Installed AFTER the router so the auth
 # routes are registered when the middleware resolves templates.
 install_policy_middleware(app, _live_store)
```

### `backend/api/policy.py`

```diff
diff --git a/backend/api/policy.py b/backend/api/policy.py
index 298a0d5..34cfcc1 100644
--- a/backend/api/policy.py
+++ b/backend/api/policy.py
@@ -141,6 +141,11 @@ ROUTE_POLICY: dict[tuple[str, str], str] = {
     # Who shares this project. Any member may see it; the middleware resolves
     # the project from the path, so a non-member gets 404.
     ("GET", "/projects/{project_id}/members"): "read",
+    # What this project holds (NA-16). Scoped the same way and for the same
+    # reason: the list of AOPs in a project names what the project is working
+    # on, which is the thing membership exists to decide.
+    ("GET", "/projects/{project_id}/aops"): "read",
+    ("GET", "/projects/{project_id}/items"): "read",
     # Starting a project needs no project: any signed-in user may, and
     # becomes its project administrator.
     ("POST", "/projects"): "signed_in",
@@ -157,6 +162,11 @@ from backend.api.aop_policy import AOP_ROUTE_POLICY
 
 ROUTE_POLICY.update(AOP_ROUTE_POLICY)
 
+# The authored key event and relationship routes (NA-06), same arrangement.
+from backend.api.authored_policy import AUTHORED_ROUTE_POLICY
+
+ROUTE_POLICY.update(AUTHORED_ROUTE_POLICY)
+
 #: Paths the middleware ignores entirely: FastAPI's own docs and the SPA.
 #: Matched EXACTLY or as a directory prefix, never as a bare string prefix —
 #: "/docs" as a loose prefix also exempted "/docs-page", which is a real route.
```

### `backend/models/aop.py`

```diff
diff --git a/backend/models/aop.py b/backend/models/aop.py
index 9f23000..773ba9f 100644
--- a/backend/models/aop.py
+++ b/backend/models/aop.py
@@ -170,6 +170,13 @@ class AopKeyEvent(BaseModel):
     custom_justification: str = ""
     #: Reconciliations offered and declined for this event (P-03 part 2).
     match_offered: list[KeMatchOffer] = Field(default_factory=list)
+    #: The authored entity this event IS, when a user wrote it here (NA-06).
+    #: ``authored_version`` is the version the AOP was built against, not the
+    #: current one: an AOP rests on a version, and the difference between the
+    #: two is what the stale flag reports. Both default to empty, so an AOP
+    #: payload written before authored entities existed still loads.
+    authored_id: str = ""
+    authored_version: int = 0
     level_origin: LevelOrigin = LevelOrigin.AOPWIKI
     #: Who placed the level, when ``level_origin`` is ``user``. Carried into the
     #: report and the exports: a placement is attributable or it is not a placement.
@@ -274,6 +281,12 @@ class AopKerLink(BaseModel):
     #: requires a GUID on every exported ``relationship`` element; where it is
     #: unknown the export derives a stable one and says so.
     ker_guid: str = ""
+    #: The authored relationship this link IS, when a user wrote it here, and
+    #: the version this AOP was built against (NA-06, NA-07). Empty on a
+    #: relationship read from AOP-Wiki and on any payload stored before
+    #: authored entities existed.
+    authored_id: str = ""
+    authored_version: int = 0
     evaluation_id: str | None = None
     order_index: int = 0
     adjacency: Adjacency
@@ -456,6 +469,44 @@ class AopEvaluationRecord(BaseModel):
         return [link for link in self.ker_links
                 if ke_id in (link.upstream_ke_id, link.downstream_ke_id)]
 
+    def authored_refs(self) -> list[dict]:
+        """Every authored entity this AOP uses, and the version it uses.
+
+        One list for both element kinds, because the questions asked of it —
+        "is any of this stale", "which AOPs use this entity" — are asked of
+        the AOP and not of one kind of element.
+        """
+        out: list[dict] = []
+        for ke in self.key_events:
+            if ke.authored_id:
+                out.append({"entity_id": ke.authored_id, "kind": "ke",
+                            "element_id": ke.id,
+                            "version": int(ke.authored_version or 0),
+                            "title": ke.title})
+        for link in self.ker_links:
+            if link.authored_id:
+                out.append({"entity_id": link.authored_id, "kind": "ker",
+                            "element_id": link.ker_id,
+                            "version": int(link.authored_version or 0),
+                            "title": link.title})
+        return out
+
+    def stale_authored(self, current_versions: dict[str, int]) -> list[dict]:
+        """The authored elements whose entity has moved on since (NA-07).
+
+        ``current_versions`` is ``{entity_id: current version}``, read in one
+        query by the caller. Reported rather than auto-upgraded: adopting a
+        newer version of a key event silently changes what an assessment was
+        made about.
+        """
+        stale: list[dict] = []
+        for ref in self.authored_refs():
+            current = int(current_versions.get(ref["entity_id"], 0) or 0)
+            if current and current > ref["version"]:
+                stale.append({**ref, "current_version": current,
+                              "behind_by": current - ref["version"]})
+        return stale
+
     # ── the API contract payload ──────────────────────────────────────────────
 
     def api_payload(self) -> dict:
```

### `backend/store/aop_db.py`

```diff
diff --git a/backend/store/aop_db.py b/backend/store/aop_db.py
index b6e4e2f..0bf9a77 100644
--- a/backend/store/aop_db.py
+++ b/backend/store/aop_db.py
@@ -150,10 +150,31 @@ class AopStore:
                 [record.id, record.aop_id, record.version, record.snapshot_version,
                  record.model_dump_json(), record.created_at])
         self._sync_links(record)
+        self._sync_authored_uses(record)
         log.info("Saved AOP evaluation %s (AOP %s v%s, %d/%d relationships assessed)",
                  record.id, record.aop_id, record.version,
                  record.n_done(), len(record.ker_links))
 
+    def _sync_authored_uses(self, record: AopEvaluationRecord) -> None:
+        """Keep ``authored_usage`` in step with what this AOP uses (NA-07).
+
+        Here rather than in the route, because every writer of an AOP record
+        goes through ``save`` and only some of them go through a route. The
+        import is local: the authored layer reads this module's tables, and an
+        import at module scope would close the loop.
+        """
+        try:
+            from backend.store.authored_db import AuthoredStore
+        except ImportError:                     # pragma: no cover - layer absent
+            return
+        try:
+            AuthoredStore(self.store).sync_uses(record)
+        except Exception as exc:                # noqa: BLE001
+            # A failure to index a use must not lose the AOP that was being
+            # saved; it is reported and the save stands.
+            log.warning("could not sync authored uses for %s: %s",
+                        record.id, exc)
+
     def _sync_links(self, record: AopEvaluationRecord) -> None:
         self.conn.execute("DELETE FROM aop_ker_links WHERE aop_eval_id=?", [record.id])
         for link in record.ker_links:
```

### `backend/store/db.py`

```diff
diff --git a/backend/store/db.py b/backend/store/db.py
index e711744..e9afe0b 100644
--- a/backend/store/db.py
+++ b/backend/store/db.py
@@ -157,7 +157,12 @@ CREATE TABLE IF NOT EXISTS schema_meta (
 #: Modules that register further migrations at import time. Imported once, in
 #: order, before the pending migrations are applied.
 MIGRATION_MODULES: tuple[str, ...] = (
-    "backend.store.aop_db",   # migrations 4-5: aop_evaluations, aop_ker_links
+    "backend.store.aop_db",        # migrations 4-5: aop_evaluations, aop_ker_links
+    # 6 is the entities layer's (NA-05) and 7-13 the store lane's (NA-04,
+    # NM-02, NM-11, NA-24, NA-09). Listing a module that is not present in a
+    # given build would stop the application at import, so each lane appends
+    # its own line as it lands.
+    "backend.store.authored_db",   # migration 14: authored KEs and KERs (NA-06)
 )
```

### `frontend/src/__tests__/links.test.ts`

```diff
diff --git a/frontend/src/__tests__/links.test.ts b/frontend/src/__tests__/links.test.ts
index 300cd1d..5028a9d 100644
--- a/frontend/src/__tests__/links.test.ts
+++ b/frontend/src/__tests__/links.test.ts
@@ -77,12 +77,25 @@ const SOURCES = import.meta.glob('../**/*.{ts,tsx}', {
 /** Paths relative to src/, with the test and fixture trees left out. */
 function sourceFiles(): string[] {
   return Object.keys(SOURCES)
-    .map((k) => k.replace(/^\.\.\//, ''))
-    .filter((rel) => !rel.includes('__tests__/') && !rel.startsWith('fixtures/'))
+    .map(normalise)
+    .filter((rel) => !rel.includes('__tests__/') && !rel.endsWith('.test.ts')
+      && !rel.endsWith('.test.tsx') && !rel.startsWith('fixtures/'))
     .sort()
 }
 
-const textOf = (rel: string) => SOURCES[`../${rel}`]
+/**
+ * Keys come back relative to THIS directory, so a module in src/ is
+ * `../components/x.tsx` and a sibling test file is `./x.test.ts`. Stripping
+ * only the `../` form left the sibling unmatched, and `textOf` then returned
+ * undefined for it — which failed the moment a second test file landed here.
+ */
+function normalise(key: string): string {
+  if (key.startsWith('../')) return key.slice(3)
+  return `__tests__/${key.replace(/^\.\//, '')}`
+}
+
+const textOf = (rel: string) =>
+  SOURCES[`../${rel}`] ?? SOURCES[`./${rel.replace(/^__tests__\//, '')}`] ?? ''
 
 /**
  * `explorer/engine.ts` is the standalone AOP-Wiki Explorer canvas: a
```

### `frontend/src/components/Console.tsx`

```diff
diff --git a/frontend/src/components/Console.tsx b/frontend/src/components/Console.tsx
index 4c30969..ca9da3e 100644
--- a/frontend/src/components/Console.tsx
+++ b/frontend/src/components/Console.tsx
@@ -15,6 +15,7 @@ import { useCallback, useEffect, useMemo, useState } from 'react'
 import { APP_NAME } from '../appInfo'
 import { apiError, type Project, type Rights, type SessionState, type User } from '../session'
 import Footer from './Footer'
+import AopAssessmentsPanel from './AopAssessmentsPanel'
 import DatabasePanel from './DatabasePanel'
 import StatementsDatabasePanel from './StatementsDatabasePanel'
 
@@ -34,7 +35,7 @@ export interface EvalRow {
   overall_woe?: string
 }
 
-type Tab = 'projects' | 'account' | 'users' | 'rights' | 'assessments' | 'statements'
+type Tab = 'projects' | 'account' | 'users' | 'rights' | 'assessments' | 'aops' | 'statements'
 
 const TABS: { id: Tab; label: string; admin: boolean; hint: string }[] = [
   { id: 'projects', label: 'Projects', admin: false,
@@ -44,8 +45,13 @@ const TABS: { id: Tab; label: string; admin: boolean; hint: string }[] = [
   { id: 'users', label: 'Users', admin: true, hint: 'Every account' },
   { id: 'rights', label: 'Rights', admin: true,
     hint: 'What each rights level may do, across the whole installation' },
-  { id: 'assessments', label: 'Assessments', admin: true,
-    hint: 'Every stored assessment and which project it sits in' },
+  // Named for what it holds. It listed KER assessments and was called
+  // "Assessments", which left an assembled AOP with no place in the console
+  // and no way to say that it had one (NU-06).
+  { id: 'assessments', label: 'KER assessments', admin: true,
+    hint: 'Every stored relationship assessment and which project it sits in' },
+  { id: 'aops', label: 'AOP assessments', admin: true,
+    hint: 'Every assembled AOP, how far it is, and whether it can be exported' },
   { id: 'statements', label: 'Statements', admin: true,
     hint: 'The statement bank across all assessments' },
 ]
@@ -219,6 +225,7 @@ export default function Console({ session, onOpenProject, onOpenEvaluation }: {
                              onClose={() => setTab('projects')}
                              onOpen={onOpenEvaluation} />
             )}
+            {tab === 'aops' && <AopAssessmentsPanel />}
             {tab === 'statements' && (
               <StatementsDatabasePanel embedded onClose={() => setTab('projects')}
                                        onOpenEvaluation={onOpenEvaluation} />
```

### `frontend/src/components/aop/AopAssessment.tsx`

```diff
diff --git a/frontend/src/components/aop/AopAssessment.tsx b/frontend/src/components/aop/AopAssessment.tsx
index 0aec2bb..0cc627a 100644
--- a/frontend/src/components/aop/AopAssessment.tsx
+++ b/frontend/src/components/aop/AopAssessment.tsx
@@ -27,6 +27,7 @@ import {
 } from '../../aop/types'
 import { ConfidencePill, KindTag, StatusPill, srOnly } from './pills'
 import EssentialityBlock from './EssentialityBlock'
+import HandbookAssessment from './HandbookAssessment'
 
 export default function AopAssessment({ record, onJobStarted, onOpenKer, canAssess, canExport }: {
   record: AopEvaluationRecord
@@ -174,6 +175,13 @@ export default function AopAssessment({ record, onJobStarted, onOpenKer, canAsse
         )}
       </section>
 
+      {/* The Handbook-ordered §4 screen (NH-17). Server-assembled: §4's order
+          is a Handbook fact, and a screen that assembled its own sections
+          would eventually assemble them in a different one. The topic blocks
+          below remain the per-topic working surface; this is the assessment
+          as §4 reads it. */}
+      <HandbookAssessment aopEvalId={record.id} />
+
       {AOP_TOPICS.map((meta) => {
         const result: AopTopicResult | undefined = record.aop_topic_results?.[meta.key]
         return (
```

### `frontend/src/components/aop/AopAuthor.tsx`

```diff
diff --git a/frontend/src/components/aop/AopAuthor.tsx b/frontend/src/components/aop/AopAuthor.tsx
index cc1be0d..08318c2 100644
--- a/frontend/src/components/aop/AopAuthor.tsx
+++ b/frontend/src/components/aop/AopAuthor.tsx
@@ -26,78 +26,24 @@
  *    counterpart. That is said on this screen, before anything is spent, and
  *    not discovered at export time.
  */
-import { useEffect, useState } from 'react'
+import { useState } from 'react'
 import { apiError } from '../../session'
-import { authorAop, putAopStructure, searchKeyEvents } from '../../aop/api'
+import { authorAop, putAopStructure } from '../../aop/api'
 import {
-  BIOLOGICAL_LEVELS, WIKI_INELIGIBLE_NOTICE, kerIsWikiEligible,
-  type Adjacency, type AopEvaluationRecord, type AuthoredKerLink,
-  type AuthoredKeyEvent, type BiologicalLevel, type EntityOrigin, type KeRole,
-  type KeSearchCandidate,
+  WIKI_INELIGIBLE_NOTICE, kerIsWikiEligible,
+  type AopEvaluationRecord, type AuthoredKerLink, type AuthoredKeyEvent,
 } from '../../aop/types'
-import { aopWikiKeUrl } from '../../links'
-import { OriginMark, WikiLink, srOnly } from './pills'
+import { OriginMark } from './pills'
 
-const ROLES: { value: KeRole; label: string; explain: string }[] = [
-  { value: 'MIE', label: 'MIE — molecular initiating event',
-    explain: 'The molecular interaction the pathway starts at.' },
-  { value: 'KE', label: 'KE — key event',
-    explain: 'An intermediate measurable change.' },
-  { value: 'AO', label: 'AO — adverse outcome',
-    explain: 'The regulatory endpoint the pathway ends at.' },
-]
-
-interface KeyEventDraft {
-  title: string
-  short_name: string
-  role: KeRole | ''
-  level: BiologicalLevel | ''
-  origin: EntityOrigin
-  aopwiki_ke_id: string | null
-  custom_justification: string
-  /** True once AOP-Wiki candidates were shown and the author declined them. */
-  match_offered: boolean
-}
-
-const EMPTY_DRAFT: KeyEventDraft = {
-  title: '', short_name: '', role: '', level: '', origin: 'aopwiki',
-  aopwiki_ke_id: null, custom_justification: '', match_offered: false,
-}
-
-/** What is still missing before this key event may be added, in plain words. */
-export function keyEventBlockers(d: KeyEventDraft): string[] {
-  const missing: string[] = []
-  if (!d.title.trim()) missing.push('a title')
-  if (!d.role) missing.push('a role (MIE, KE or AO)')
-  if (!d.level) missing.push('a biological level')
-  if (d.origin === 'user' && !d.custom_justification.trim()) {
-    missing.push('a reason for defining this key event here rather than adopting an AOP-Wiki one')
-  }
-  if (d.origin === 'aopwiki' && !d.aopwiki_ke_id) {
-    missing.push('an adopted AOP-Wiki key event, or the decision to define this one here')
-  }
-  return missing
-}
-
-const field: React.CSSProperties = {
-  width: '100%', padding: '0.45rem 0.7rem', borderRadius: 6,
-  border: '1px solid #c9ccc6', fontSize: 13, boxSizing: 'border-box',
-}
-const card: React.CSSProperties = {
-  border: '1px solid #e4e5e0', borderRadius: 8, padding: '1rem', marginBottom: 16,
-}
-const legend: React.CSSProperties = {
-  fontSize: 11, letterSpacing: '0.06em', fontWeight: 700, color: '#6b7178',
-  textTransform: 'uppercase', marginBottom: 6,
-}
+import {
+  Alert, KeyEventSection, RelationshipSection, card, field,
+  keyEventBlockers, legend, primary,
+} from './editors'
 
-function primary(enabled: boolean): React.CSSProperties {
-  return {
-    padding: '0.5rem 1rem', borderRadius: 6, fontSize: 13.5, fontWeight: 600,
-    background: enabled ? '#1f2328' : '#f6f7f4', color: enabled ? 'white' : '#9aa0a6',
-    border: 'none', cursor: enabled ? 'pointer' : 'not-allowed',
-  }
-}
+// Re-exported so the authoring screen stays the import site the tests
+// and the rest of the app already use; the code now lives in `editors`.
+export { keyEventBlockers }
+export type { KeyEventDraft } from './editors'
 
 export default function AopAuthor({ onOpen, onCancel, canAssess }: {
   /** The authored AOP evaluation, ready to open in the workspace. */
@@ -285,516 +231,3 @@ export default function AopAuthor({ onOpen, onCancel, canAssess }: {
     </div>
   )
 }
-
-function Alert({ children }: { children: React.ReactNode }) {
-  return (
-    <div role="alert" style={{
-      background: '#f3d0c3', border: '1px solid #e8b89a', borderRadius: 6,
-      padding: '10px 14px', color: '#8d3621', fontSize: 13, marginBottom: 12,
-    }}>{children}</div>
-  )
-}
-
-/* ───────────────────────────── key events ───────────────────────────────── */
-
-function KeyEventSection({ keyEvents, onAdd, onRemove }: {
-  keyEvents: AuthoredKeyEvent[]
-  onAdd: (ke: AuthoredKeyEvent) => void
-  onRemove: (id: string) => void
-}) {
-  return (
-    <section style={card} aria-label="Key events">
-      <div style={legend}>Key events ({keyEvents.length})</div>
-      {keyEvents.length === 0 && (
-        <p style={{ fontSize: 12, color: '#6b7178', margin: '0 0 10px' }}>
-          None yet. Each one is placed on the same ladder the pathway screen draws, so this AOP
-          lands in the stratified view with no special case.
-        </p>
-      )}
-      {keyEvents.map((ke) => (
-        <div
-          key={ke.id}
-          data-testid={`authored-ke-${ke.id}`}
-          style={{
-            display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between',
-            gap: 10, borderTop: '1px solid #f0f1ee', padding: '7px 0',
-          }}
-        >
-          <div style={{ minWidth: 0 }}>
-            <div style={{ display: 'flex', gap: 6, alignItems: 'center', flexWrap: 'wrap' }}>
-              <strong style={{ fontSize: 10.5, color: '#6b7178' }}>{ke.role}</strong>
-              <span style={{ fontSize: 12.5, color: '#2b3136' }}>{ke.title}</span>
-              <OriginMark origin={ke.origin} />
-              <WikiLink
-                href={aopWikiKeUrl(ke.aopwiki_ke_id, ke.origin)}
-                label={`AOP-Wiki KE ${ke.aopwiki_ke_id}`}
-                kind="key_event"
-              />
-            </div>
-            <div style={{ fontSize: 11, color: '#6b7178', marginTop: 2 }}>
-              {ke.level}
-              {ke.match_offered && ' · an AOP-Wiki match was offered and declined'}
-            </div>
-            {ke.custom_justification && (
-              <div style={{ fontSize: 11, color: '#4b5157', marginTop: 2, lineHeight: 1.5 }}>
-                {ke.custom_justification}
-              </div>
-            )}
-          </div>
-          <button
-            onClick={() => onRemove(ke.id)}
-            style={{
-              flexShrink: 0, fontSize: 11.5, padding: '2px 8px', borderRadius: 5,
-              background: 'white', border: '1px solid #d7d9d3', color: '#8d3621',
-              cursor: 'pointer',
-            }}
-          >Remove</button>
-        </div>
-      ))}
-      <KeyEventEditor existing={keyEvents} onAdd={onAdd} />
-    </section>
-  )
-}
-
-/**
- * One key event, reconciled against AOP-Wiki before it can be added.
- *
- * Typing a title searches the wiki. Adopting a candidate is an explicit click
- * per candidate and is the only thing that replaces what was typed. Declining
- * is also explicit, and is recorded on the key event as `match_offered`.
- */
-function KeyEventEditor({ existing, onAdd }: {
-  existing: AuthoredKeyEvent[]
-  onAdd: (ke: AuthoredKeyEvent) => void
-}) {
-  const [draft, setDraft] = useState<KeyEventDraft>({ ...EMPTY_DRAFT })
-  const [candidates, setCandidates] = useState<KeSearchCandidate[] | null>(null)
-  const [searching, setSearching] = useState(false)
-  const [searchError, setSearchError] = useState<string | null>(null)
-
-  const adopted = !!draft.aopwiki_ke_id
-  const declined = draft.origin === 'user'
-
-  // Search as the title is typed, once it is long enough to mean something.
-  // Stops once the author has adopted a candidate or declined them all:
-  // neither decision should be re-litigated on the next keystroke.
-  useEffect(() => {
-    const q = draft.title.trim()
-    if (q.length < 3 || adopted || declined) { setCandidates(null); return }
-    let cancelled = false
-    const timer = setTimeout(() => {
-      setSearching(true); setSearchError(null)
-      searchKeyEvents(q)
-        .then((rows) => { if (!cancelled) setCandidates(rows) })
-        .catch((e) => {
-          if (!cancelled) setSearchError(apiError(e, 'AOP-Wiki could not be searched.'))
-        })
-        .finally(() => { if (!cancelled) setSearching(false) })
-    }, 350)
-    return () => { cancelled = true; clearTimeout(timer) }
-  }, [draft.title, adopted, declined])
-
-  const blockers = keyEventBlockers(draft)
-  const ready = blockers.length === 0
-
-  const add = () => {
-    if (!ready) return
-    const id = draft.aopwiki_ke_id
-      || `user:ke-${existing.length + 1}-${draft.title.trim().toLowerCase()
-        .replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 40)}`
-    onAdd({
-      id,
-      title: draft.title.trim(),
-      short_name: draft.short_name.trim() || undefined,
-      level: draft.level as BiologicalLevel,
-      role: draft.role as KeRole,
-      aopwiki_ke_id: draft.aopwiki_ke_id,
-      origin: draft.origin,
-      custom_justification: draft.custom_justification.trim() || null,
-      match_offered: draft.match_offered,
-    })
-    setDraft({ ...EMPTY_DRAFT })
-    setCandidates(null)
-  }
-
-  return (
-    <div style={{
-      borderTop: '1px solid #e4e5e0', marginTop: 10, paddingTop: 10,
-    }}>
-      <div style={legend}>Add a key event</div>
-
-      <label style={{ display: 'block', marginBottom: 8 }}>
-        <span style={{ fontSize: 12, color: '#3f464c' }}>Key event title</span>
-        <input
-          value={draft.title}
-          onChange={(e) => setDraft({ ...draft, title: e.target.value })}
-          placeholder="e.g. Mitochondrial dysfunction"
-          style={{ ...field, marginTop: 3 }}
-        />
-      </label>
-
-      {searching && (
-        <div style={{ fontSize: 11.5, color: '#6b7178', marginBottom: 6 }}>Searching AOP-Wiki…</div>
-      )}
-      {searchError && (
-        <div style={{
-          fontSize: 11.5, color: '#2b3136', background: '#f8eabe', border: '1px solid #e0b73f',
-          borderRadius: 6, padding: '6px 9px', marginBottom: 6, lineHeight: 1.5,
-        }}>{searchError}</div>
-      )}
-
-      {adopted && (
-        <div data-testid="adopted-ke" style={{
-          background: '#f0f1ee', border: '1px solid #d7d9d3', borderRadius: 6,
-          padding: '8px 10px', marginBottom: 8,
-        }}>
-          <div style={{ fontSize: 12.5, color: '#2b3136' }}>
-            Adopted AOP-Wiki key event {draft.aopwiki_ke_id}
-          </div>
-          <button
-            onClick={() => setDraft({
-              ...draft, aopwiki_ke_id: null, origin: 'aopwiki', match_offered: false,
-            })}
-            style={{
-              marginTop: 6, fontSize: 11.5, padding: '2px 8px', borderRadius: 5,
-              background: 'white', border: '1px solid #d7d9d3', color: '#1f2328',
-              cursor: 'pointer',
-            }}
-          >Choose a different key event</button>
-        </div>
-      )}
-
-      {!adopted && !declined && candidates && candidates.length > 0 && (
-        <div data-testid="ke-candidates" style={{ marginBottom: 8 }}>
-          <div style={{ fontSize: 11.5, color: '#4b5157', marginBottom: 4, lineHeight: 1.5 }}>
-            {candidates.length} existing key event{candidates.length === 1 ? '' : 's'} in AOP-Wiki
-            may be the same event. Adopting one keeps this pathway comparable with the wiki;
-            nothing is adopted until you click.
-          </div>
-          {candidates.map((c) => (
-            <div key={c.guid} style={{
-              display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between',
-              gap: 10, borderTop: '1px solid #f6f7f4', padding: '6px 0',
-            }}>
-              <div style={{ minWidth: 0 }}>
-                <div style={{ fontSize: 12.5, color: '#2b3136' }}>{c.title}</div>
-                <div style={{ fontSize: 11, color: '#6b7178', marginTop: 1 }}>
-                  {c.aop_wiki_id ? `KE ${c.aop_wiki_id}` : 'no numeric id in snapshot'}
-                  {c.biological_organization_level ? ` · ${c.biological_organization_level}` : ''}
-                </div>
-                <div style={{ fontSize: 11, color: '#9aa0a6', fontStyle: 'italic', marginTop: 1 }}>
-                  {c.match_reason}
-                </div>
-              </div>
-              <button
-                disabled={!c.aop_wiki_id}
-                title={c.aop_wiki_id
-                  ? undefined
-                  : 'This snapshot carries no numeric identifier for the event, so it cannot '
-                    + 'be adopted.'}
-                onClick={() => setDraft({
-                  ...draft,
-                  title: c.title,
-                  short_name: c.short_name || '',
-                  aopwiki_ke_id: c.aop_wiki_id,
-                  origin: 'aopwiki',
-                  custom_justification: '',
-                  match_offered: false,
-                  level: levelFromWiki(c.biological_organization_level) || draft.level,
-                })}
-                style={{
-                  flexShrink: 0, fontSize: 11.5, padding: '3px 9px', borderRadius: 5,
-                  background: c.aop_wiki_id ? '#3f464c' : '#f6f7f4', border: 'none',
-                  color: c.aop_wiki_id ? 'white' : '#9aa0a6',
-                  cursor: c.aop_wiki_id ? 'pointer' : 'not-allowed',
-                }}
-              >Use this one</button>
-            </div>
-          ))}
-          <button
-            onClick={() => setDraft({ ...draft, origin: 'user', match_offered: true })}
-            style={{
-              marginTop: 8, fontSize: 11.5, padding: '3px 9px', borderRadius: 5,
-              background: 'white', border: '1px solid #d7d9d3', color: '#3f464c',
-              cursor: 'pointer',
-            }}
-          >None of these is the same event — define it here</button>
-        </div>
-      )}
-
-      {!adopted && !declined && candidates && candidates.length === 0 && (
-        <div style={{ fontSize: 11.5, color: '#3f464c', marginBottom: 8 }}>
-          No existing AOP-Wiki key event matches this text.{' '}
-          <button
-            onClick={() => setDraft({ ...draft, origin: 'user', match_offered: false })}
-            style={{
-              fontSize: 11.5, padding: '2px 8px', borderRadius: 5, background: 'white',
-              border: '1px solid #d7d9d3', color: '#3f464c', cursor: 'pointer',
-            }}
-          >Define it here</button>
-        </div>
-      )}
-
-      {declined && (
-        <div data-testid="custom-ke-justification" style={{ marginBottom: 8 }}>
-          <div style={{ fontSize: 11.5, color: '#7d6212', marginBottom: 4, lineHeight: 1.55 }}>
-            {draft.match_offered
-              ? 'An AOP-Wiki match was offered and declined. That is recorded with this key '
-                + 'event, so the decision stays visible in the reports and exports.'
-              : 'This key event is being defined here.'}
-          </div>
-          <textarea
-            value={draft.custom_justification}
-            onChange={(e) => setDraft({ ...draft, custom_justification: e.target.value })}
-            placeholder="Why no existing AOP-Wiki key event was used — this is recorded with the AOP."
-            aria-label="Why this key event is defined here"
-            rows={2}
-            style={{ ...field, fontFamily: 'inherit', resize: 'vertical' }}
-          />
-          <button
-            onClick={() => setDraft({
-              ...draft, origin: 'aopwiki', custom_justification: '', match_offered: false,
-            })}
-            style={{
-              marginTop: 6, fontSize: 11.5, padding: '2px 8px', borderRadius: 5,
-              background: 'white', border: '1px solid #d7d9d3', color: '#3f464c',
-              cursor: 'pointer',
-            }}
-          >Search AOP-Wiki again instead</button>
-        </div>
-      )}
-
-      <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', marginBottom: 8 }}>
-        <label style={{ fontSize: 12, color: '#3f464c' }}>
-          Role
-          <select
-            value={draft.role}
-            onChange={(e) => setDraft({ ...draft, role: e.target.value as KeRole | '' })}
-            aria-label="Role"
-            style={{ ...field, width: 'auto', marginTop: 3, marginLeft: 6 }}
-          >
-            <option value="">choose a role…</option>
-            {ROLES.map((r) => (
-              <option key={r.value} value={r.value} title={r.explain}>{r.label}</option>
-            ))}
-          </select>
-        </label>
-        <label style={{ fontSize: 12, color: '#3f464c' }}>
-          Biological level
-          <select
-            value={draft.level}
-            onChange={(e) => setDraft({
-              ...draft, level: e.target.value as BiologicalLevel | '',
-            })}
-            aria-label="Biological level"
-            style={{ ...field, width: 'auto', marginTop: 3, marginLeft: 6 }}
-          >
-            <option value="">choose a level…</option>
-            {BIOLOGICAL_LEVELS.map((l) => <option key={l} value={l}>{l}</option>)}
-          </select>
-        </label>
-      </div>
-
-      <button onClick={add} disabled={!ready} style={primary(ready)}>Add key event</button>
-      {!ready && (
-        <p data-testid="ke-blockers" style={{
-          fontSize: 11.5, color: '#6b7178', margin: '6px 0 0', lineHeight: 1.6,
-        }}>
-          This key event still needs {blockers.join('; ')}.
-        </p>
-      )}
-    </div>
-  )
-}
-
-/** The wiki's level word, when it is one of the ladder's. */
-function levelFromWiki(value: string | null): BiologicalLevel | '' {
-  const v = (value || '').trim()
-  const hit = (BIOLOGICAL_LEVELS as readonly string[]).find(
-    (l) => l.toLowerCase() === v.toLowerCase(),
-  )
-  return (hit as BiologicalLevel) || ''
-}
-
-/* ──────────────────────────── relationships ─────────────────────────────── */
-
-function RelationshipSection({ keyEvents, kerLinks, onAdd, onRemove }: {
-  keyEvents: AuthoredKeyEvent[]
-  kerLinks: AuthoredKerLink[]
-  onAdd: (link: AuthoredKerLink) => void
-  onRemove: (index: number) => void
-}) {
-  const [upstream, setUpstream] = useState('')
-  const [downstream, setDownstream] = useState('')
-  const [adjacency, setAdjacency] = useState<Adjacency | ''>('')
-  const [title, setTitle] = useState('')
-
-  const byId = new Map(keyEvents.map((ke) => [ke.id, ke]))
-  const distinct = !!upstream && !!downstream && upstream !== downstream
-  const ready = distinct && !!adjacency
-
-  const pendingEligible = ready && kerIsWikiEligible(
-    { upstream_ke_id: upstream, downstream_ke_id: downstream }, keyEvents,
-  )
-
-  const add = () => {
-    if (!ready) return
-    const up = byId.get(upstream)
-    const down = byId.get(downstream)
-    const bothWiki = up?.origin === 'aopwiki' && down?.origin === 'aopwiki'
-    onAdd({
-      upstream_ke_id: upstream,
-      downstream_ke_id: downstream,
-      adjacency: adjacency as Adjacency,
-      title: title.trim() || undefined,
-      // A relationship drawn here is authored here even when both of its key
-      // events are the wiki's: the wiki may not relate them, and claiming it
-      // does is a claim about AOP-Wiki, not about this pathway.
-      origin: 'user',
-      custom_justification: bothWiki
-        ? 'Drawn in this AOP between two AOP-Wiki key events.'
-        : 'Drawn in this AOP; at least one endpoint is authored here.',
-    })
-    setUpstream(''); setDownstream(''); setAdjacency(''); setTitle('')
-  }
-
-  return (
-    <section style={card} aria-label="Relationships">
-      <div style={legend}>Relationships ({kerLinks.length})</div>
-      {kerLinks.length === 0 && (
-        <p style={{ fontSize: 12, color: '#6b7178', margin: '0 0 10px' }}>
-          None yet. A relationship is what gets assessed; the key events above are its endpoints.
-        </p>
-      )}
-      {kerLinks.map((l, i) => (
-        <div
-          key={`${l.upstream_ke_id}->${l.downstream_ke_id}-${i}`}
-          data-testid={`authored-ker-${i}`}
-          style={{
-            display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between',
-            gap: 10, borderTop: '1px solid #f0f1ee', padding: '7px 0',
-          }}
-        >
-          <div style={{ minWidth: 0 }}>
-            <div style={{ fontSize: 12.5, color: '#2b3136' }}>
-              {byId.get(l.upstream_ke_id)?.title || l.upstream_ke_id}
-              {' → '}
-              {byId.get(l.downstream_ke_id)?.title || l.downstream_ke_id}
-            </div>
-            <div style={{
-              display: 'flex', gap: 6, alignItems: 'center', flexWrap: 'wrap', marginTop: 2,
-            }}>
-              <span style={{ fontSize: 11, color: '#6b7178' }}>{l.adjacency}</span>
-              <OriginMark origin={l.origin} />
-              {!kerIsWikiEligible(l, keyEvents) && (
-                <span style={{ fontSize: 10.5, color: '#7d6212' }}>
-                  no AOP-Wiki round-trip, excluded from the benchmark
-                </span>
-              )}
-            </div>
-          </div>
-          <button
-            onClick={() => onRemove(i)}
-            style={{
-              flexShrink: 0, fontSize: 11.5, padding: '2px 8px', borderRadius: 5,
-              background: 'white', border: '1px solid #d7d9d3', color: '#8d3621',
-              cursor: 'pointer',
-            }}
-          >Remove</button>
-        </div>
-      ))}
-
-      <div style={{ borderTop: '1px solid #e4e5e0', marginTop: 10, paddingTop: 10 }}>
-        <div style={legend}>Draw a relationship</div>
-        <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', marginBottom: 8 }}>
-          <label style={{ fontSize: 12, color: '#3f464c' }}>
-            Upstream key event
-            <select
-              value={upstream}
-              onChange={(e) => setUpstream(e.target.value)}
-              aria-label="Upstream key event"
-              style={{ ...field, width: 'auto', marginTop: 3, marginLeft: 6 }}
-            >
-              <option value="">choose…</option>
-              {keyEvents.map((ke) => (
-                <option key={ke.id} value={ke.id}>{ke.title}</option>
-              ))}
-            </select>
-          </label>
-          <label style={{ fontSize: 12, color: '#3f464c' }}>
-            Downstream key event
-            <select
-              value={downstream}
-              onChange={(e) => setDownstream(e.target.value)}
-              aria-label="Downstream key event"
-              style={{ ...field, width: 'auto', marginTop: 3, marginLeft: 6 }}
-            >
-              <option value="">choose…</option>
-              {keyEvents.map((ke) => (
-                <option key={ke.id} value={ke.id}>{ke.title}</option>
-              ))}
-            </select>
-          </label>
-        </div>
-
-        {/* Adjacency is stated, never defaulted: the AOP-Wiki XSD makes it
-            mandatory with no default, and an indirect linkage carries no
-            weight-of-evidence rating, so guessing it would decide that too. */}
-        <fieldset style={{
-          border: '1px solid #e4e5e0', borderRadius: 6, padding: '8px 10px', marginBottom: 8,
-        }}>
-          <legend style={{ fontSize: 11.5, color: '#3f464c', padding: '0 4px' }}>
-            Adjacency — choose one, it is not defaulted
-          </legend>
-          {([
-            ['adjacent', 'Adjacent — these two key events are consecutive in the pathway.'],
-            ['non-adjacent',
-              'Non-adjacent — the pathway passes through key events between them. An indirect '
-              + 'linkage carries no weight-of-evidence rating.'],
-          ] as [Adjacency, string][]).map(([value, explain]) => (
-            <label key={value} style={{
-              display: 'flex', alignItems: 'flex-start', gap: 6, fontSize: 12,
-              color: '#3f464c', marginTop: 4, lineHeight: 1.5,
-            }}>
-              <input
-                type="radio"
-                name="adjacency"
-                value={value}
-                checked={adjacency === value}
-                onChange={() => setAdjacency(value)}
-              />
-              <span>{explain}</span>
-            </label>
-          ))}
-        </fieldset>
-
-        <label style={{ display: 'block', marginBottom: 8 }}>
-          <span style={srOnly}>Relationship title</span>
-          <input
-            value={title}
-            onChange={(e) => setTitle(e.target.value)}
-            placeholder="Relationship title (optional)"
-            style={field}
-          />
-        </label>
-
-        {ready && !pendingEligible && (
-          <p data-testid="pending-ker-ineligible" style={{
-            fontSize: 11.5, color: '#7d6212', background: '#fbeec2',
-            border: '1px solid #f0cf6a', borderRadius: 6, padding: '6px 9px',
-            margin: '0 0 8px', lineHeight: 1.55,
-          }}>{WIKI_INELIGIBLE_NOTICE}</p>
-        )}
-
-        <button onClick={add} disabled={!ready} style={primary(ready)}>Add relationship</button>
-        {!ready && (
-          <p style={{ fontSize: 11.5, color: '#6b7178', margin: '6px 0 0', lineHeight: 1.6 }}>
-            {!distinct
-              ? 'Choose two different key events.'
-              : 'Choose whether this relationship is adjacent or non-adjacent.'}
-          </p>
-        )}
-      </div>
-    </section>
-  )
-}
```

### `frontend/src/components/aop/AopEntry.tsx`

```diff
diff --git a/frontend/src/components/aop/AopEntry.tsx b/frontend/src/components/aop/AopEntry.tsx
index fb5fa5a..1242531 100644
--- a/frontend/src/components/aop/AopEntry.tsx
+++ b/frontend/src/components/aop/AopEntry.tsx
@@ -23,12 +23,19 @@ import { buildLanes, kerGeometry, unplacedEvents } from '../../aop/lanes'
 import { aopWikiAopUrl } from '../../links'
 import AopAuthor from './AopAuthor'
 import { LevelOriginMark, OriginMark, WikiLink } from './pills'
+import { ProjectSelector, type ProjectOption } from '../ProjectAopControls'
 
-export default function AopEntry({ onOpen, canAssess }: {
+export default function AopEntry({ onOpen, canAssess, projects = [],
+  projectId = '', onProjectChange }: {
   /** An AOP evaluation to open — either just created or picked from the list. */
   onOpen: (aopEvalId: string) => void
   /** Whether this user may start a run; the backend refuses it regardless. */
   canAssess: boolean
+  /** The projects this user may put an AOP in (NU-10). */
+  projects?: ProjectOption[]
+  /** The project a new AOP will belong to. */
+  projectId?: string
+  onProjectChange?: (id: string) => void
 }) {
   const [aopId, setAopId] = useState('')
   const [preview, setPreview] = useState<AopPreview | null>(null)
@@ -267,6 +274,12 @@ export default function AopEntry({ onOpen, canAssess }: {
           round-tripped to AOP-Wiki XML and is excluded from the benchmark. It is assessed by the
           same engine, against the same rubrics.
         </p>
+        {projects.length > 0 && (
+          <div style={{ margin: '8px 0 12px' }}>
+            <ProjectSelector projects={projects} value={projectId}
+              onChange={(id) => onProjectChange?.(id)} />
+          </div>
+        )}
         <button
           onClick={() => setAuthoring(true)}
           style={{
@@ -278,7 +291,14 @@ export default function AopEntry({ onOpen, canAssess }: {
 
       {stored.length > 0 && (
         <div style={card}>
-          <strong style={{ fontSize: 14 }}>AOPs already in this project</strong>
+          {/* NU-10, the wording fix. This list is every AOP the API returns
+              for this account, which is every AOP in every project they are a
+              member of — not the active project's. Calling it "in this
+              project" told a member of three projects that the other two held
+              nothing. */}
+          <strong style={{ fontSize: 14 }}>
+            AOPs in the projects you can open
+          </strong>
           <div style={{ marginTop: 8 }}>
             {stored.map((s) => (
               <div key={s.id} style={{
```

### `frontend/src/useHashRoute.ts`

```diff
diff --git a/frontend/src/useHashRoute.ts b/frontend/src/useHashRoute.ts
index d51569c..db1f5f9 100644
--- a/frontend/src/useHashRoute.ts
+++ b/frontend/src/useHashRoute.ts
@@ -9,26 +9,60 @@ import { useEffect, useState } from 'react'
  *
  * 'aop' is the AOP workspace: the same application, with a pathway of
  * relationships above the single relationship the rest of the app assesses.
+ *
+ * A route may carry ONE identifier, written `#/aop/<id>` (NU-06). The console
+ * opens a stored AOP assessment by link, which needs the id to survive the
+ * navigation and a reload: an "Open" button that put the id in component
+ * state would lose it on refresh and could not be copied to anybody.
  */
 export type Route = 'landing' | 'ker' | 'explorer' | 'aop'
 
 const ROUTES: Route[] = ['landing', 'ker', 'explorer', 'aop']
 
-function parse(): Route {
-  const h = window.location.hash.replace(/^#\/?/, '')
-  return (ROUTES as string[]).includes(h) ? (h as Route) : 'landing'
+export interface RouteState {
+  route: Route
+  /** The identifier after the route, when the hash carries one. */
+  id: string | null
+}
+
+export function parseHash(hash: string): RouteState {
+  const raw = hash.replace(/^#\/?/, '')
+  const [head, ...rest] = raw.split('/')
+  const route = (ROUTES as string[]).includes(head) ? (head as Route) : 'landing'
+  const id = rest.join('/').trim()
+  return { route, id: id ? decodeURIComponent(id) : null }
+}
+
+function parse(): RouteState {
+  return parseHash(window.location.hash)
+}
+
+export function routeHref(to: Route, id?: string | null): string {
+  return id ? `#/${to}/${encodeURIComponent(id)}` : `#/${to}`
 }
 
-export function navigate(to: Route) {
-  if (parse() !== to) window.location.hash = `#/${to}`
+export function navigate(to: Route, id?: string | null) {
+  const next = routeHref(to, id)
+  if (window.location.hash !== next) window.location.hash = next
+}
+
+export function useHashRoute(): [Route, (to: Route, id?: string | null) => void] {
+  const [state, setState] = useState<RouteState>(parse)
+  useEffect(() => {
+    const onHash = () => setState(parse())
+    window.addEventListener('hashchange', onHash)
+    return () => window.removeEventListener('hashchange', onHash)
+  }, [])
+  return [state.route, navigate]
 }
 
-export function useHashRoute(): [Route, (to: Route) => void] {
-  const [route, setRoute] = useState<Route>(parse)
+/** The route and its identifier, for a screen that needs the id as well. */
+export function useRouteState(): RouteState {
+  const [state, setState] = useState<RouteState>(parse)
   useEffect(() => {
-    const onHash = () => setRoute(parse())
+    const onHash = () => setState(parse())
     window.addEventListener('hashchange', onHash)
     return () => window.removeEventListener('hashchange', onHash)
   }, [])
-  return [route, navigate]
+  return state
 }
```

## New files, quoted in full

### Backend, the authored-entity layer (NA-06, NA-07, NH-11, NH-12, NH-04)

#### `backend/store/authored_db.py`

```python
"""Versioned storage for user-authored key events and relationships (NA-06).

A key event or relationship a user writes in Ponder is not a draft inside one
AOP: the same authored event is used by several AOPs, it is edited after those
AOPs exist, and an export has to be able to say which version of it an AOP
rests on. So it is stored once, versioned, and referenced — the same shape
``aop_ker_links`` already uses for AOP-Wiki relationships.

Three properties the task names, and where each lives:

* **An edit creates a version, it never overwrites one.** ``update`` inserts
  ``(entity_id, version + 1)``; the primary key on that pair is what makes two
  simultaneous edits resolve, because the second insert of the same number
  fails in the database rather than in a check that two workers can both pass.
* **An edit requires ``If-Match``.** The caller states which version it read.
  A mismatch is :class:`VersionConflict`, which the route turns into 409.
  Without it the second writer silently discards the first writer's edit, and
  the loss is invisible because the record still looks well-formed.
* **A delete is a soft delete, and is refused while an AOP uses the entity.**
  ``authored_usage`` records which AOP uses which version, so the refusal is a
  lookup and not a scan of every stored AOP payload, and the same row answers
  "used in N AOPs" (NH-16) and the NA-07 stale-version flag.

Migrations 1-5 belong to ``db.py`` and ``aop_db.py``, 6 is the entities layer's
(NA-05) and 7-13 are the store lane's (NA-04, NM-02, NM-11, NA-24, NA-09), so
this module's first global migration is 14.
"""
from __future__ import annotations

import hashlib
import json
import logging
import uuid
from datetime import UTC, datetime

from backend.store.db import register_migration

log = logging.getLogger(__name__)

#: The two kinds this module versions. Spelled as the route's path segment, so
#: a URL, a row and a policy entry all say the same word.
KINDS: tuple[str, ...] = ("ke", "ker")

#: ``project_items`` item kinds, by authored kind (NA-05's vocabulary).
ITEM_KIND = {"ke": "authored_ke", "ker": "authored_ker"}


class AuthoredError(RuntimeError):
    """Base for the refusals this store makes, each with its own HTTP meaning."""


class NotFound(AuthoredError):
    """No such entity, or it has been deleted."""


class VersionConflict(AuthoredError):
    """The caller edited a version that is no longer current (409)."""


class EntityInUse(AuthoredError):
    """A delete was refused because an AOP still uses the entity (409)."""


class PreconditionRequired(AuthoredError):
    """An edit arrived without ``If-Match`` (428)."""


MIGRATIONS: tuple[tuple[int, str, str], ...] = (
    (1, "authored entities, their versions and their use", """
CREATE TABLE IF NOT EXISTS authored_entities (
    id            VARCHAR PRIMARY KEY,
    kind          VARCHAR NOT NULL,          -- 'ke' | 'ker'
    current_ver   INTEGER NOT NULL,
    created_at    TIMESTAMPTZ NOT NULL,
    created_by    VARCHAR,
    -- The AOP-Wiki entity this was forked from (NH-11, OD-14). Null for an
    -- entity written from scratch. The link lives here and on the payload's
    -- SourceRef; this column exists so "what did we fork" is one query.
    derived_from  VARCHAR,
    deleted_at    TIMESTAMPTZ,
    deleted_by    VARCHAR
);

CREATE TABLE IF NOT EXISTS authored_entity_versions (
    entity_id   VARCHAR NOT NULL,
    version     INTEGER NOT NULL,
    payload     JSON NOT NULL,
    etag        VARCHAR NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL,
    created_by  VARCHAR,
    change_note VARCHAR,
    PRIMARY KEY (entity_id, version)
);

-- Which AOP uses which authored entity, at which version. Written when an AOP
-- record is saved. Without it, "is this in use" is a scan of every AOP payload
-- in the installation, and the delete check would get slower as the tool got
-- more useful.
CREATE TABLE IF NOT EXISTS authored_usage (
    entity_id   VARCHAR NOT NULL,
    aop_eval_id VARCHAR NOT NULL,
    used_ver    INTEGER NOT NULL,
    PRIMARY KEY (entity_id, aop_eval_id)
);
"""),
)

AUTHORED_DDL: str = "\n".join(sql for _n, _name, sql in MIGRATIONS)

#: 1-3 are ``db.py``'s, 4-5 the AOP layer's, 6 the entities layer's (NA-05) and
#: 7-13 the store lane's (Phase 5), so this module's first is 14.
_GLOBAL_MIGRATION_BASE = 13


def ensure_authored_tables(conn) -> None:
    """Create the tables if absent. Idempotent; safe on every open."""
    conn.execute(AUTHORED_DDL)


def _register_global_migrations() -> None:
    for number, name, sql in MIGRATIONS:
        def _apply(conn, _sql: str = sql) -> None:
            conn.execute(_sql)

        register_migration(_GLOBAL_MIGRATION_BASE + number,
                           f"{name} (authored layer)", _apply)


_register_global_migrations()


# ── identifiers ──────────────────────────────────────────────────────────────

def mint_id(conn, kind: str) -> str:
    """A new identifier for an authored entity.

    Two identifier schemes are landing at once — NA-04's ``uke:``/``uker:``
    entity ids (store lane) and NF-12's ``PK…``/``PR…`` Ponder-minted ids
    (Phase 3). Whichever is present is used, NA-04 first because it is the
    scheme the AOP layer's ids already follow; the local fallback keeps this
    module usable before either lands and is never reached once one has.
    See the lane's report, decision D7C-01.
    """
    try:                                   # NA-04, backend/store/entity_ids.py
        from backend.store import entity_ids

        return (entity_ids.new_ke_id() if kind == "ke"
                else entity_ids.new_ker_id())
    except Exception:                      # noqa: BLE001 — not merged yet
        pass
    try:                                   # NF-12, backend/sources/identifiers.py
        from backend.sources import identifiers as ids

        entity_kind = (ids.EntityKind.KEY_EVENT if kind == "ke"
                       else ids.EntityKind.RELATIONSHIP)
        return ids.next_local_id(conn, entity_kind)
    except Exception:                      # noqa: BLE001
        pass
    prefix = "uke:" if kind == "ke" else "uker:"
    return prefix + uuid.uuid4().hex[:12]


def etag_for(entity_id: str, version: int, payload: dict) -> str:
    """A strong validator over the stored bytes, not over a timestamp.

    A timestamp-derived etag collides whenever two edits land inside its
    resolution, which is exactly the case this value exists to separate.
    """
    body = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                      default=str).encode("utf-8")
    digest = hashlib.sha256(body).hexdigest()[:16]
    return f'"{entity_id}.{version}.{digest}"'


# ── the store ────────────────────────────────────────────────────────────────

class AuthoredStore:
    """Versioned CRUD over an existing DuckDB connection."""

    def __init__(self, store) -> None:
        self.store = store
        self.conn = store.conn
        ensure_authored_tables(self.conn)

    # ── create ───────────────────────────────────────────────────────────

    def create(self, *, kind: str, payload: dict, by: str = "",
               derived_from: str | None = None,
               entity_id: str | None = None,
               change_note: str = "") -> dict:
        if kind not in KINDS:
            raise ValueError(f"unknown authored kind: {kind}")
        entity_id = entity_id or mint_id(self.conn, kind)
        now = datetime.now(UTC)
        etag = etag_for(entity_id, 1, payload)
        self.conn.execute(
            "INSERT INTO authored_entities (id,kind,current_ver,created_at,"
            "created_by,derived_from) VALUES (?,?,?,?,?,?)",
            [entity_id, kind, 1, now, by or None, derived_from])
        self.conn.execute(
            "INSERT INTO authored_entity_versions (entity_id,version,payload,"
            "etag,created_at,created_by,change_note) VALUES (?,?,?,?,?,?,?)",
            [entity_id, 1, json.dumps(payload, default=str), etag, now,
             by or None, change_note or "created"])
        log.info("authored %s %s created", kind, entity_id)
        return self.get(entity_id)

    # ── read ─────────────────────────────────────────────────────────────

    def _row(self, entity_id: str) -> tuple | None:
        return self.conn.execute(
            "SELECT id,kind,current_ver,CAST(created_at AS VARCHAR),created_by,"
            "derived_from,CAST(deleted_at AS VARCHAR),deleted_by "
            "FROM authored_entities WHERE id=?", [entity_id]).fetchone()

    def get(self, entity_id: str, *, include_deleted: bool = False) -> dict:
        row = self._row(entity_id)
        if not row:
            raise NotFound(f"No authored entity {entity_id}")
        if row[6] and not include_deleted:
            raise NotFound(f"Authored entity {entity_id} was deleted")
        return self._payload_of(row, int(row[2]))

    def get_version(self, entity_id: str, version: int) -> dict:
        row = self._row(entity_id)
        if not row:
            raise NotFound(f"No authored entity {entity_id}")
        return self._payload_of(row, int(version))

    def _payload_of(self, row, version: int) -> dict:
        ver = self.conn.execute(
            "SELECT payload,etag,CAST(created_at AS VARCHAR),created_by,"
            "change_note FROM authored_entity_versions WHERE entity_id=? "
            "AND version=?", [row[0], int(version)]).fetchone()
        if not ver:
            raise NotFound(f"No version {version} of {row[0]}")
        payload = json.loads(ver[0]) if isinstance(ver[0], str) else ver[0]
        return {
            "id": row[0],
            "kind": row[1],
            "version": int(version),
            "current_version": int(row[2]),
            "is_current": int(version) == int(row[2]),
            "etag": ver[1],
            "payload": payload,
            "created_at": str(row[3]),
            "created_by": row[4] or "",
            "derived_from": row[5] or "",
            "deleted": bool(row[6]),
            "deleted_at": str(row[6]) if row[6] else "",
            "deleted_by": row[7] or "",
            "version_created_at": str(ver[2]),
            "version_created_by": ver[3] or "",
            "change_note": ver[4] or "",
            "used_in_aops": self.usage_count(row[0]),
        }

    def versions(self, entity_id: str) -> list[dict]:
        """Every version, oldest first. Version n stays readable after an edit."""
        if not self._row(entity_id):
            raise NotFound(f"No authored entity {entity_id}")
        rows = self.conn.execute(
            "SELECT version,etag,CAST(created_at AS VARCHAR),created_by,"
            "change_note FROM authored_entity_versions WHERE entity_id=? "
            "ORDER BY version", [entity_id]).fetchall()
        return [{"version": int(r[0]), "etag": r[1], "created_at": str(r[2]),
                 "created_by": r[3] or "", "change_note": r[4] or ""}
                for r in rows]

    def list(self, *, kind: str | None = None, ids: list[str] | None = None,
             include_deleted: bool = False) -> list[dict]:
        """Summary rows. One query, whatever the number of entities."""
        sql = ("SELECT e.id,e.kind,e.current_ver,CAST(e.created_at AS VARCHAR),"
               "e.created_by,e.derived_from,CAST(e.deleted_at AS VARCHAR),"
               "(SELECT COUNT(*) FROM authored_usage u WHERE u.entity_id=e.id) "
               "FROM authored_entities e")
        where, args = [], []
        if kind:
            where.append("e.kind=?")
            args.append(kind)
        if not include_deleted:
            where.append("e.deleted_at IS NULL")
        if ids is not None:
            if not ids:
                return []
            where.append(f"e.id IN ({','.join('?' for _ in ids)})")
            args.extend(ids)
        if where:
            sql += " WHERE " + " AND ".join(where)
        rows = self.conn.execute(sql + " ORDER BY e.created_at DESC",
                                 args).fetchall()
        return [{"id": r[0], "kind": r[1], "current_version": int(r[2]),
                 "created_at": str(r[3]), "created_by": r[4] or "",
                 "derived_from": r[5] or "", "deleted": bool(r[6]),
                 "used_in_aops": int(r[7] or 0)} for r in rows]

    # ── update ───────────────────────────────────────────────────────────

    def update(self, entity_id: str, *, payload: dict, if_match: str | None,
               by: str = "", change_note: str = "") -> dict:
        """A new version, or a refusal naming which version the caller missed.

        The compare-and-swap is the INSERT itself. Reading the current version
        and then writing ``current + 1`` is a check-then-act that two requests
        pass together; the primary key on ``(entity_id, version)`` makes the
        loser fail in the database, which is the only place both can be seen.
        """
        if if_match is None or not str(if_match).strip():
            raise PreconditionRequired(
                "An edit must say which version it is based on. Send the "
                "If-Match header with the etag you read.")
        row = self._row(entity_id)
        if not row:
            raise NotFound(f"No authored entity {entity_id}")
        if row[6]:
            raise NotFound(f"Authored entity {entity_id} was deleted")
        current = int(row[2])
        current_etag = self.conn.execute(
            "SELECT etag FROM authored_entity_versions WHERE entity_id=? AND "
            "version=?", [entity_id, current]).fetchone()
        held = str(if_match).strip()
        if current_etag and held not in (current_etag[0], current_etag[0].strip('"')):
            raise VersionConflict(
                f"This {row[1].upper()} has moved on since you loaded it: you "
                f"edited a version that is no longer current (now version "
                f"{current}). Reload it, re-apply your change and save again.")
        new_version = current + 1
        etag = etag_for(entity_id, new_version, payload)
        now = datetime.now(UTC)
        try:
            self.conn.execute(
                "INSERT INTO authored_entity_versions (entity_id,version,"
                "payload,etag,created_at,created_by,change_note) "
                "VALUES (?,?,?,?,?,?,?)",
                [entity_id, new_version, json.dumps(payload, default=str),
                 etag, now, by or None, change_note or "edited"])
        except Exception as exc:            # noqa: BLE001 — the losing writer
            raise VersionConflict(
                f"Another edit of this {row[1].upper()} was saved while yours "
                f"was in flight (version {new_version} was taken). Reload it, "
                f"re-apply your change and save again.") from exc
        self.conn.execute(
            "UPDATE authored_entities SET current_ver=? WHERE id=?",
            [new_version, entity_id])
        log.info("authored %s %s edited to version %d", row[1], entity_id,
                 new_version)
        return self.get(entity_id)

    # ── fork (NH-11 / OD-14) ─────────────────────────────────────────────

    def fork(self, entity_id: str, *, by: str = "",
             change_note: str = "") -> dict:
        """A new entity carrying this one's content and naming its parent.

        Forking an authored entity, not an AOP-Wiki one: the AOP-Wiki case is
        ``backend.sources.forking`` (NH-11), which re-identifies the structure
        before it reaches this store. Both end here, which is why
        ``derived_from`` is a column and not a flag.
        """
        source = self.get(entity_id, include_deleted=True)
        return self.create(kind=source["kind"], payload=source["payload"],
                           by=by, derived_from=entity_id,
                           change_note=change_note or f"forked from {entity_id}")

    # ── delete ───────────────────────────────────────────────────────────

    def soft_delete(self, entity_id: str, *, by: str = "") -> dict:
        row = self._row(entity_id)
        if not row:
            raise NotFound(f"No authored entity {entity_id}")
        users = self.aops_using(entity_id)
        if users:
            raise EntityInUse(
                f"This {row[1].upper()} is used by {len(users)} AOP"
                f"{'s' if len(users) != 1 else ''} "
                f"({', '.join(users[:5])}). Remove it from them first — "
                f"deleting it here would leave those AOPs pointing at nothing.")
        self.conn.execute(
            "UPDATE authored_entities SET deleted_at=?, deleted_by=? WHERE id=?",
            [datetime.now(UTC), by or None, entity_id])
        log.info("authored %s %s soft-deleted by %s", row[1], entity_id, by)
        return {"id": entity_id, "deleted": True,
                "versions_kept": len(self.versions(entity_id))}

    def restore(self, entity_id: str) -> dict:
        self.conn.execute(
            "UPDATE authored_entities SET deleted_at=NULL, deleted_by=NULL "
            "WHERE id=?", [entity_id])
        return self.get(entity_id)

    # ── use by AOPs (NA-07, NH-16) ───────────────────────────────────────

    def record_use(self, *, entity_id: str, aop_eval_id: str,
                   used_version: int) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO authored_usage (entity_id,aop_eval_id,"
            "used_ver) VALUES (?,?,?)",
            [entity_id, aop_eval_id, int(used_version)])

    def clear_uses(self, aop_eval_id: str) -> None:
        self.conn.execute("DELETE FROM authored_usage WHERE aop_eval_id=?",
                          [aop_eval_id])

    def aops_using(self, entity_id: str) -> list[str]:
        rows = self.conn.execute(
            "SELECT aop_eval_id FROM authored_usage WHERE entity_id=? "
            "ORDER BY aop_eval_id", [entity_id]).fetchall()
        return [r[0] for r in rows]

    def usage_count(self, entity_id: str) -> int:
        row = self.conn.execute(
            "SELECT COUNT(*) FROM authored_usage WHERE entity_id=?",
            [entity_id]).fetchone()
        return int(row[0] or 0)

    def sync_uses(self, record) -> int:
        """Record which authored entities this AOP uses, at which version.

        Called when an AOP record is saved. Rewritten rather than merged: an
        element removed from the AOP must stop counting as a use, or the
        entity can never be deleted again and nobody can see why.
        """
        refs = record.authored_refs() if hasattr(record, "authored_refs") else []
        self.clear_uses(record.id)
        for ref in refs:
            self.record_use(entity_id=ref["entity_id"], aop_eval_id=record.id,
                            used_version=ref["version"])
        return len(refs)

    def stale_in(self, record) -> list[dict]:
        """The AOP's authored elements whose entity has a newer version."""
        refs = record.authored_refs() if hasattr(record, "authored_refs") else []
        current = self.current_versions([r["entity_id"] for r in refs])
        return record.stale_authored(current)

    def current_versions(self, entity_ids: list[str]) -> dict[str, int]:
        """Current version of each id, in ONE query.

        The stale-version flag is drawn per key event and per relationship on
        an AOP screen; a lookup per element would make the number of queries a
        function of how large the pathway is.
        """
        if not entity_ids:
            return {}
        marks = ",".join("?" for _ in entity_ids)
        rows = self.conn.execute(
            f"SELECT id,current_ver FROM authored_entities WHERE id IN ({marks})",
            list(entity_ids)).fetchall()
        return {r[0]: int(r[1]) for r in rows}
```

#### `backend/models/authored.py`

```python
"""What a user-authored key event or relationship is, as a payload (NA-06).

The stored payload is the AOP-Wiki structure plus the two things an authored
entity carries that an ingested one does not: its event components, which are
validated against a pinned vocabulary (NH-12), and its modularity flags, which
the author answers before the record can be signed off in Ponder (NH-04).

The structure itself is :class:`KeyEventStructure` / :class:`KERStructure`,
reused unchanged. An authored event that used a model of its own would export
through a second path, and the second path is where the fields quietly differ.
``source`` is ``\"Other\"`` and ``origin`` is ``\"custom\"``, which is what
NH-11 sets on a fork, so a forked entity and a from-scratch one are the same
kind of thing from here on.
"""
from __future__ import annotations

from pydantic import BaseModel, Field

from backend.assessment.modularity_lint import (
    LintReport,
    flags_from_payload,
    lint_key_event,
    lint_relationship,
)

from .ke_components import ComponentVocabulary, validate_components
from .xsd_types import BiologicalOrganizationLevel, KERDetailLevel, KERStructure, KeyEventStructure

#: The XSD ``source`` value for anything AOP-Wiki did not publish. The same
#: string NH-11's fork writes, deliberately.
AUTHORED_SOURCE = "Other"

#: AOP-Wiki's own limit on a key event short name. Checked here as well as in
#: the structural validation, because a short name is rejected at save time and
#: an AOP is validated later.
SHORT_NAME_LIMIT = 80


class AuthoredKeIn(BaseModel):
    """What the editor sends for a key event."""
    title: str
    short_name: str | None = None
    description: str = ""
    biological_organization_level: str | None = None
    measurement_methodology: str | None = None
    #: Raw component dictionaries; each is resolved against the pinned
    #: vocabulary and refused if it cannot be (NH-12).
    components: list[dict] = Field(default_factory=list)
    custom_justification: str = ""
    #: ``rule -> the author's answer`` for a modularity flag (NH-04).
    flag_resolutions: dict[str, str] = Field(default_factory=dict)


class AuthoredKerIn(BaseModel):
    """What the editor sends for a relationship."""
    title: str = ""
    upstream_ke_id: str
    downstream_ke_id: str
    description: str = ""
    detail_level: str | None = None
    custom_justification: str = ""
    flag_resolutions: dict[str, str] = Field(default_factory=dict)
    #: Titles of the AOP's other key events, when the editor knows them, so the
    #: lint can see a reference to an event outside this pair.
    upstream_title: str = ""
    downstream_title: str = ""
    other_event_titles: list[str] = Field(default_factory=list)


def _apply_resolutions(report: LintReport, answers: dict[str, str]) -> LintReport:
    """Carry the author's answers onto the freshly computed flags.

    Recomputed on every save rather than stored and trusted: an edit that
    removes the offending sentence should clear the flag, and an edit that
    introduces a new one should raise it even though the author answered a
    different flag earlier.
    """
    if not answers:
        return report
    resolved = []
    for flag in report.flags:
        answer = (answers.get(flag.rule.value) or "").strip()
        resolved.append(flag if not answer else type(flag)(
            rule=flag.rule, quote=flag.quote, message=flag.message,
            resolution=answer))
    report.flags = resolved
    return report


def build_ke_payload(entity_id: str, body: AuthoredKeIn, *,
                     vocabulary: ComponentVocabulary,
                     authored_by: str = "",
                     derived_from: str | None = None) -> dict:
    """The stored payload for an authored key event, or a ValueError.

    Everything that can be refused is refused here, in the save path, which is
    the only place every writer passes through: a validation that lives in the
    editor is a validation the API does not have.
    """
    title = (body.title or "").strip()
    if not title:
        raise ValueError("A key event needs a title.")
    short_name = (body.short_name or title)[:SHORT_NAME_LIMIT].strip()
    level = None
    if body.biological_organization_level:
        try:
            level = BiologicalOrganizationLevel(body.biological_organization_level)
        except ValueError as exc:
            raise ValueError(
                f"\u201c{body.biological_organization_level}\u201d is not an "
                f"AOP-Wiki level of biological organisation.") from exc
    components = validate_components(body.components, vocabulary)
    structure = KeyEventStructure(
        id=entity_id,
        aop_wiki_id=None,
        title=title,
        short_name=short_name,
        biological_organization_level=level,
        description=body.description or "",
        measurement_methodology=body.measurement_methodology,
        source=AUTHORED_SOURCE,
        source_internal_id=entity_id,
        origin="custom",
        custom_justification=body.custom_justification or None,
    )
    report = _apply_resolutions(
        lint_key_event(body.description or "", title=title,
                       subject_id=entity_id),
        body.flag_resolutions)
    return {
        "kind": "ke",
        "structure": structure.model_dump(mode="json"),
        "event_components": [c.model_dump(mode="json") for c in components],
        "modularity": report.as_dict(),
        "authored_by": authored_by,
        "derived_from": derived_from or "",
    }


def build_ker_payload(entity_id: str, body: AuthoredKerIn, *,
                      authored_by: str = "",
                      derived_from: str | None = None) -> dict:
    """The stored payload for an authored relationship, or a ValueError."""
    if not (body.upstream_ke_id or "").strip() or \
            not (body.downstream_ke_id or "").strip():
        raise ValueError("A relationship needs an upstream and a downstream "
                         "key event.")
    if body.upstream_ke_id.strip() == body.downstream_ke_id.strip():
        raise ValueError("A relationship cannot have the same key event at "
                         "both ends.")
    detail = KERDetailLevel.HYPOTHETICAL
    if body.detail_level:
        try:
            detail = KERDetailLevel(body.detail_level)
        except ValueError as exc:
            raise ValueError(
                f"\u201c{body.detail_level}\u201d is not an AOP-Wiki KER detail "
                f"level.") from exc
    structure = KERStructure(
        id=entity_id,
        aop_wiki_id=None,
        upstream_ke_id=body.upstream_ke_id.strip(),
        downstream_ke_id=body.downstream_ke_id.strip(),
        detail_level=detail,
        description=body.description or "",
        source=AUTHORED_SOURCE,
        source_internal_id=entity_id,
    )
    report = _apply_resolutions(
        lint_relationship(body.description or "",
                          upstream_title=body.upstream_title,
                          downstream_title=body.downstream_title,
                          other_event_titles=body.other_event_titles,
                          subject_id=entity_id),
        body.flag_resolutions)
    return {
        "kind": "ker",
        "structure": structure.model_dump(mode="json"),
        "title": (body.title or "").strip(),
        "custom_justification": body.custom_justification or "",
        "modularity": report.as_dict(),
        "authored_by": authored_by,
        "derived_from": derived_from or "",
    }


def report_from_payload(payload: dict) -> LintReport:
    """The stored modularity report, with its answers, as an object again."""
    stored = (payload or {}).get("modularity") or {}
    report = LintReport(subject=stored.get("subject", "ke"),
                        subject_id=stored.get("subject_id", ""))
    report.flags = flags_from_payload(stored.get("flags"))
    return report


__all__ = ["AUTHORED_SOURCE", "AuthoredKeIn", "AuthoredKerIn",
           "SHORT_NAME_LIMIT", "build_ke_payload", "build_ker_payload",
           "report_from_payload"]
```

#### `backend/models/ke_components.py`

```python
"""Key event components: object, process and action (NH-12).

The AOP-Wiki XSD is the authority here and it is in this repository. Under
``key-event`` it defines ``biological-events/biological-event`` with three
attributes (``schema/aop-wiki.xsd``, lines 304-317)::

    <xs:attribute name="object-id"  type="guid" use="optional" />
    <xs:attribute name="process-id" type="guid" use="optional" />
    <xs:attribute name="action-id"  type="guid" use="required" />

So the action is REQUIRED and the other two are optional. That is the first
rule enforced below, and it is a schema rule rather than a Ponder preference:
an event component without an action does not describe a change in anything.

The second rule is Ponder's. The three terms are references to the snapshot's
own document-level vocabularies — ``<biological-object>``, ``<biological-
process>`` and ``<biological-action>``, each a ``biological-term-type`` with a
source and a source-id — so a component is built by LOOKUP, never by a model
writing a CURIE. A model-emitted ``GO:0006915`` looks exactly like a resolved
term and is the kind of error nothing downstream can detect: it exports as an
ontology annotation, it is indexed as one, and it is wrong. Every term here
therefore arrives through :class:`ComponentVocabulary`, which can only return
terms that are in a pinned vocabulary, and an unresolved term is a refusal.

"A fixed list" for the action, concretely: the list of ``<biological-action>``
terms in the loaded AOP-Wiki snapshot. Pinning it to the snapshot rather than
to a constant in this file means the list moves when the release moves, and
that a term is accepted here if and only if an export can reference it.
"""
from __future__ import annotations

import logging
from collections.abc import Iterable

from pydantic import BaseModel, Field

from .xsd_types import BiologicalTermRef

log = logging.getLogger(__name__)

#: The three slots, in the XSD's own order.
COMPONENT_SLOTS: tuple[str, ...] = ("object", "process", "action")


class ComponentRejected(ValueError):
    """A component the save path refuses, with the reason a person reads."""


class ComponentTerm(BaseModel):
    """One resolved vocabulary term.

    ``term_id`` is the snapshot's GUID for the term, which is what the XML
    export writes into ``object-id`` / ``process-id`` / ``action-id``.
    ``source`` and ``source_id`` are the ontology the term came from and its
    identifier there, kept beside the label rather than instead of it: a label
    alone cannot be de-duplicated and an identifier alone cannot be read.
    """
    term_id: str
    name: str
    source: str | None = None
    source_id: str | None = None

    def as_term_ref(self) -> BiologicalTermRef:
        return BiologicalTermRef(name=self.name, source=self.source,
                                 source_id=self.source_id)


class EventComponent(BaseModel):
    """One ``biological-event`` of a key event: action, and optionally what it acts on."""
    action: ComponentTerm
    process: ComponentTerm | None = None
    object: ComponentTerm | None = None

    def label(self) -> str:
        """The component as a reader sees it, in AOP-Wiki's own word order."""
        parts = [t.name for t in (self.object, self.process) if t is not None]
        parts.append(self.action.name)
        return ", ".join(parts)


class ComponentVocabulary:
    """The terms a component may reference, by slot.

    Built from a pinned source — the loaded snapshot, or an ontology subset
    (OD-09 A) — and never from model output. ``resolve`` is deliberately the
    only way in: a caller that wants a term it cannot resolve has found a gap
    in the vocabulary, which is a different problem from a typo and is treated
    as one.
    """

    def __init__(self, terms: dict[str, Iterable[ComponentTerm]] | None = None,
                 *, release: str = "") -> None:
        self.release = release
        self._by_slot: dict[str, dict[str, ComponentTerm]] = {
            slot: {} for slot in COMPONENT_SLOTS}
        for slot, items in (terms or {}).items():
            for term in items:
                self.add(slot, term)

    def add(self, slot: str, term: ComponentTerm) -> None:
        if slot not in COMPONENT_SLOTS:
            raise ValueError(f"unknown component slot: {slot}")
        table = self._by_slot[slot]
        for key in self._keys(term):
            table[key] = term

    @staticmethod
    def _keys(term: ComponentTerm) -> list[str]:
        """Every string a caller may legitimately hold this term by.

        The GUID, the ontology identifier and the label, lower-cased. Not a
        fuzzy match: a near-miss resolving to a neighbouring term is the
        failure this module exists to prevent.
        """
        keys = [term.term_id, term.name.strip().lower()]
        if term.source_id:
            keys.append(term.source_id.strip().lower())
            if term.source:
                keys.append(f"{term.source.strip().lower()}:"
                            f"{term.source_id.strip().lower()}")
        return [k for k in keys if k]

    def resolve(self, slot: str, value: str | None) -> ComponentTerm | None:
        if not value:
            return None
        return self._by_slot[slot].get(str(value).strip().lower()) \
            or self._by_slot[slot].get(str(value).strip())

    def actions(self) -> list[ComponentTerm]:
        """The fixed action list, as the editor's picker shows it."""
        seen: dict[str, ComponentTerm] = {}
        for term in self._by_slot["action"].values():
            seen[term.term_id] = term
        return sorted(seen.values(), key=lambda t: t.name.lower())

    def size(self, slot: str) -> int:
        return len({t.term_id for t in self._by_slot[slot].values()})


def vocabulary_from_snapshot(snapshot, *, release: str = "") -> ComponentVocabulary:
    """Index the snapshot's three document-level component vocabularies.

    Reads the parsed tree the snapshot already holds, and re-parses the file
    only when it does not expose one. NA-19's source adapter is where this
    belongs once it lands; until it does, this function is the one place that
    knows the element names, so moving it later is a move and not a rewrite.
    """
    from lxml import etree

    root = getattr(snapshot, "_root", None)
    if root is None:
        root = etree.parse(str(getattr(snapshot, "path", snapshot))).getroot()
    vocab = ComponentVocabulary(
        release=release or str(getattr(snapshot, "version", "")))
    wanted = {"biological-object": "object",
              "biological-process": "process",
              "biological-action": "action"}
    for el in root.iter():
        tag = el.tag.split("}")[-1] if "}" in el.tag else el.tag
        slot = wanted.get(tag)
        if slot is None:
            continue
        guid = el.get("id")
        name = _child_text(el, "name")
        if not guid or not name:
            continue
        vocab.add(slot, ComponentTerm(
            term_id=guid, name=name,
            source=_child_text(el, "source"),
            source_id=_child_text(el, "source-id")))
    log.info("component vocabulary: %d objects, %d processes, %d actions",
             vocab.size("object"), vocab.size("process"), vocab.size("action"))
    return vocab


def _child_text(el, tag: str) -> str | None:
    for child in el:
        name = child.tag.split("}")[-1] if "}" in child.tag else child.tag
        if name == tag and (child.text or "").strip():
            return child.text.strip()
    return None


def validate_component(raw: dict, vocabulary: ComponentVocabulary) -> EventComponent:
    """One component, or a refusal naming what could not be resolved.

    ``raw`` carries whatever the editor sent: ``{"action": ..., "process":
    ..., "object": ...}``, each a GUID, an ontology identifier or a label. The
    two refusals the task names are here, and both are refusals rather than
    repairs: a component is a claim about biology, and the repair for a term
    nobody could resolve is a person choosing one.
    """
    if not isinstance(raw, dict):
        raise ComponentRejected("A key event component must be an object with "
                                "an action, and optionally a process and an object.")
    action_in = raw.get("action") or raw.get("action_id") or raw.get("action-id")
    if not action_in or not str(action_in).strip():
        raise ComponentRejected(
            "This component has no action. The AOP-Wiki schema requires one "
            "on every key event component (schema/aop-wiki.xsd, "
            "biological-event/@action-id): without it the component does not "
            "say what happened to the object or process.")
    action = vocabulary.resolve("action", action_in)
    if action is None:
        raise ComponentRejected(
            f"\u201c{action_in}\u201d is not an action in the loaded AOP-Wiki "
            f"release ({vocabulary.release or 'release not recorded'}). The "
            f"action comes from that fixed list, so that what is stored here "
            f"is what an export can reference.")
    resolved: dict[str, ComponentTerm | None] = {"process": None, "object": None}
    for slot in ("process", "object"):
        given = raw.get(slot) or raw.get(f"{slot}_id") or raw.get(f"{slot}-id")
        if not given or not str(given).strip():
            continue
        term = vocabulary.resolve(slot, given)
        if term is None:
            article = "an" if slot == "object" else "a"
            raise ComponentRejected(
                f"\u201c{given}\u201d did not resolve to {article} {slot} term in "
                f"the pinned vocabulary. A {slot} term is taken from an ontology "
                f"lookup and never from text a model wrote: an identifier that "
                f"nobody resolved exports as an annotation and reads as one.")
        resolved[slot] = term
    return EventComponent(action=action, process=resolved["process"],
                          object=resolved["object"])


def validate_components(raw: Iterable[dict] | None,
                        vocabulary: ComponentVocabulary) -> list[EventComponent]:
    """Every component, refusing the whole list on the first bad one.

    Whole-list rather than best-effort: a key event saved with two of its
    three components is a key event that silently says something different
    from what the author wrote.
    """
    out: list[EventComponent] = []
    for index, item in enumerate(list(raw or []), start=1):
        try:
            out.append(validate_component(item, vocabulary))
        except ComponentRejected as exc:
            raise ComponentRejected(f"Component {index}: {exc}") from exc
    return out


__all__ = ["COMPONENT_SLOTS", "ComponentRejected", "ComponentTerm",
           "ComponentVocabulary", "EventComponent", "validate_component",
           "validate_components", "vocabulary_from_snapshot"]
```

#### `backend/assessment/modularity_lint.py`

```python
"""The modularity lint for key event and relationship descriptions (NH-04).

Modularity is the property that makes an AOP reusable: a key event describes
one measurable change at one level of biological organisation, and says
nothing about what caused it, what follows it, or which pathway it is being
used in today. A relationship describes the link between ITS two events and
no others. The Developers\u2019 Handbook states both as authoring rules, and
AOP-Wiki\u2019s own reuse of events across AOPs is what they protect: an event
whose description names the AOP it was written for cannot be used by the next
AOP without being rewritten, and an event that frames itself around a stressor
has stopped being a key event and become a finding about that stressor.

The lint is deliberately a flag and not a refusal. A description can
legitimately name another event \u2014 \u201cdistinct from apoptosis\u201d is a
clarification, not a dependency \u2014 so the author answers the flag. What they
cannot do is ignore it: :func:`unresolved` is read by the Ponder sign-off
(NA-23), which refuses to sign a record that still carries an unanswered flag.

Every rule returns the span it fired on, because a lint that says \u201cthis
mentions another key event\u201d without saying where is a lint nobody acts on.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum


class LintRule(str, Enum):
    NAMES_OTHER_EVENTS = "names_other_events"
    MIE_AO_WORDING = "mie_ao_wording"
    STRESSOR_FRAMING = "stressor_framing"
    THRESHOLD_WORDING = "threshold_wording"
    OUTSIDE_THE_PAIR = "outside_the_pair"


#: What each rule means, in the sentence the author sees. Written as the
#: authoring rule rather than as the regular expression that found it.
RULE_TEXT: dict[LintRule, str] = {
    LintRule.NAMES_OTHER_EVENTS: (
        "This description names another key event, relationship or AOP. A key "
        "event is reused by AOPs that have not been written yet, so it "
        "describes its own change and leaves the ordering to the pathway."),
    LintRule.MIE_AO_WORDING: (
        "This description calls the event a molecular initiating event or an "
        "adverse outcome. Those are roles the event holds IN ONE AOP, not "
        "properties of the event: the same event is an MIE in one pathway and "
        "an intermediate key event in another."),
    LintRule.STRESSOR_FRAMING: (
        "This description is framed around a stressor. A key event is a "
        "measurable biological change, whatever caused it; naming the "
        "chemical here ties the event to one assessment and makes it unusable "
        "in the next."),
    LintRule.THRESHOLD_WORDING: (
        "This description states a threshold, a dose or a cut-off. Those "
        "belong to the evidence for a relationship, not to the definition of "
        "the event, and a number written here is read as a defining property "
        "of the event by everything downstream."),
    LintRule.OUTSIDE_THE_PAIR: (
        "This relationship description refers to a key event outside its own "
        "pair. A relationship is the link between its upstream and downstream "
        "event; a third event mentioned here belongs in the AOP\u2019s own "
        "narrative."),
}

_KE_REFERENCE = re.compile(
    r"\b(?:KE|key[ -]event|KER|key[ -]event[ -]relationship|AOP)\s*[#:]?\s*\d+\b",
    re.IGNORECASE)
_MIE_AO = re.compile(
    r"\b(molecular initiating event|adverse outcome|\bMIE\b|\bAO\b)\b")
_STRESSOR = re.compile(
    r"\b(exposure to|treatment with|administration of|dosed with|"
    r"following exposure|after treatment)\b", re.IGNORECASE)
_THRESHOLD = re.compile(
    r"\b(threshold|cut[- ]?off|NOAEL|LOAEL|BMD\w*|EC\d+|IC\d+|LD\d+|"
    r"\d+(?:\.\d+)?\s*(?:mg/kg|\u00b5M|uM|nM|mM|ppm|mg/L)|"
    r"(?:above|below|exceeds?|greater than|less than)\s+\d)\b",
    re.IGNORECASE)


@dataclass(frozen=True)
class LintFlag:
    rule: LintRule
    quote: str
    message: str
    #: Set when the author has answered the flag. The answer is kept with the
    #: flag rather than deleting it: \u201cthis was raised and justified\u201d is a
    #: different record from \u201cthis was never raised\u201d.
    resolution: str = ""

    @property
    def resolved(self) -> bool:
        return bool(self.resolution.strip())

    def as_dict(self) -> dict:
        return {"rule": self.rule.value, "quote": self.quote,
                "message": self.message, "resolution": self.resolution,
                "resolved": self.resolved}


@dataclass
class LintReport:
    subject: str                      # "ke" | "ker"
    subject_id: str = ""
    flags: list[LintFlag] = field(default_factory=list)

    def unresolved(self) -> list[LintFlag]:
        return [f for f in self.flags if not f.resolved]

    def clean(self) -> bool:
        return not self.unresolved()

    def as_dict(self) -> dict:
        return {"subject": self.subject, "subject_id": self.subject_id,
                "flags": [f.as_dict() for f in self.flags],
                "unresolved": len(self.unresolved())}


def _flag(rule: LintRule, match: re.Match) -> LintFlag:
    return LintFlag(rule=rule, quote=match.group(0), message=RULE_TEXT[rule])


def lint_key_event(description: str, *, title: str = "",
                   subject_id: str = "") -> LintReport:
    """Flag a key event description that is not modular.

    The title is linted with the description, because \u201cDecreased
    testosterone, leading to reduced fertility\u201d is the same defect in the
    field a reader sees first.
    """
    text = f"{title}\n{description}" if title else (description or "")
    report = LintReport(subject="ke", subject_id=subject_id)
    for rule, pattern in ((LintRule.NAMES_OTHER_EVENTS, _KE_REFERENCE),
                          (LintRule.MIE_AO_WORDING, _MIE_AO),
                          (LintRule.STRESSOR_FRAMING, _STRESSOR),
                          (LintRule.THRESHOLD_WORDING, _THRESHOLD)):
        match = pattern.search(text)
        if match:
            report.flags.append(_flag(rule, match))
    return report


def lint_relationship(description: str, *, upstream_title: str = "",
                      downstream_title: str = "",
                      other_event_titles: list[str] | None = None,
                      subject_id: str = "") -> LintReport:
    """Flag a relationship description that reaches outside its own pair.

    ``other_event_titles`` are the events of the AOP this relationship sits
    in, minus its own two. A title match is used rather than a numeric
    reference alone because a user-authored event has no AOP-Wiki number to
    cite and is named in prose instead.
    """
    text = description or ""
    report = LintReport(subject="ker", subject_id=subject_id)
    match = _KE_REFERENCE.search(text)
    if match:
        report.flags.append(_flag(LintRule.OUTSIDE_THE_PAIR, match))
    own = {t.strip().lower() for t in (upstream_title, downstream_title) if t}
    for other in other_event_titles or []:
        name = (other or "").strip()
        if not name or name.lower() in own:
            continue
        found = re.search(re.escape(name), text, re.IGNORECASE)
        if found:
            report.flags.append(_flag(LintRule.OUTSIDE_THE_PAIR, found))
            break
    return report


def flags_from_payload(raw: list[dict] | None) -> list[LintFlag]:
    """Rebuild stored flags, keeping the resolutions the author wrote."""
    out: list[LintFlag] = []
    for item in raw or []:
        try:
            rule = LintRule(item.get("rule", ""))
        except ValueError:
            continue
        out.append(LintFlag(rule=rule, quote=item.get("quote", ""),
                            message=item.get("message", RULE_TEXT[rule]),
                            resolution=item.get("resolution", "")))
    return out


class SignOffBlocked(RuntimeError):
    """Ponder sign-off refused while a modularity flag is unanswered."""


def assert_sign_off_allowed(report: LintReport) -> None:
    """The NH-04 gate. Called by the sign-off path (NA-23), nowhere else.

    NA-23\u2019s ``PonderStatus.sign_off`` is the only writer of a sign-off, so
    the gate belongs immediately before it. Phase 3 built that record; this
    function is the predicate it calls, kept here so the rule and the lint
    that produces it stay in one module.
    """
    open_flags = report.unresolved()
    if not open_flags:
        return
    rules = ", ".join(sorted({f.rule.value for f in open_flags}))
    raise SignOffBlocked(
        f"{len(open_flags)} modularity flag(s) are unanswered ({rules}). "
        f"Answer each one \u2014 a short justification is an answer \u2014 before "
        f"signing this off in Ponder.")


__all__ = ["LintFlag", "LintReport", "LintRule", "RULE_TEXT", "SignOffBlocked",
           "assert_sign_off_allowed", "flags_from_payload", "lint_key_event",
           "lint_relationship"]
```

#### `backend/api/authored_routes.py`

```python
"""The authored key event and relationship API (NA-06, NA-07, NH-12, NH-04).

A factory, like ``aop_routes.make_aop_router``, for the same reason: the
handlers need the application's live store and loaded snapshot, and importing
``backend.api.app`` from here would be circular.

The shape of the surface is the task's:

    POST   /authored/ke                         create
    GET    /authored/ke/{authored_id}           read the current version
    PUT    /authored/ke/{authored_id}           edit \u2014 requires If-Match
    DELETE /authored/ke/{authored_id}           soft delete, refused while in use
    GET    /authored/ke/{authored_id}/versions  the version list
    GET    /authored/ke/{authored_id}/versions/{version}
    POST   /authored/ke/{authored_id}/fork

and the same seven for ``/authored/ker/{authored_ker_id}``.

**Why two path parameter names.** NA-05's middleware resolves a project from
whichever ``ITEM_PARAMS`` parameter a route carries, and that map sends
``authored_id`` to the ``authored_ke`` item kind. A relationship route reusing
``authored_id`` would be scoped against the wrong kind, find no row and refuse
its own author. ``authored_ker_id`` is therefore its own parameter and needs
one line in ``auth.ITEM_PARAMS``; the lane report carries that diff.

**``If-Match`` is required on PUT, not optional.** A missing precondition is
428 and a stale one is 409 (the task's number). An edit that overwrote
whatever was there would lose the other author's work silently, and silently
is the part that matters: the record afterwards is well-formed and nobody can
see what went missing.
"""
from __future__ import annotations

import logging
from collections.abc import Callable

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

from backend.models.authored import (
    AuthoredKeIn,
    AuthoredKerIn,
    build_ke_payload,
    build_ker_payload,
)
from backend.models.ke_components import (
    ComponentRejected,
    ComponentVocabulary,
    vocabulary_from_snapshot,
)
from backend.store.authored_db import (
    ITEM_KIND,
    AuthoredStore,
    EntityInUse,
    NotFound,
    PreconditionRequired,
    VersionConflict,
)

log = logging.getLogger(__name__)

_VOCAB_CACHE: dict[str, ComponentVocabulary] = {}


class ForkWikiRequest(BaseModel):
    """Which AOP-Wiki entity an edit is forking (NH-11).

    At module scope rather than inside the factory: FastAPI resolves a
    handler's annotations against the module namespace, and a model declared
    in a closure is read as a query parameter instead of a body.
    """
    wiki_id: str


def component_vocabulary(snapshot) -> ComponentVocabulary:
    """The pinned component vocabulary for the loaded release.

    Cached by release, because indexing it walks the whole snapshot and the
    editor asks for it on every keystroke in the picker. An installation with
    no snapshot loaded gets an empty vocabulary, which refuses every component
    rather than accepting unresolvable ones \u2014 the NH-12 rule, applied to the
    case where there is nothing to resolve against.
    """
    if snapshot is None:
        return ComponentVocabulary(release="")
    release = str(getattr(snapshot, "version", "") or id(snapshot))
    if release not in _VOCAB_CACHE:
        _VOCAB_CACHE[release] = vocabulary_from_snapshot(snapshot,
                                                         release=release)
    return _VOCAB_CACHE[release]


def make_authored_router(get_store: Callable[[], object],
                         get_snapshot: Callable[[], object] | None = None,
                         ) -> APIRouter:
    router = APIRouter()

    def _store():
        store = get_store()
        if store is None:
            raise HTTPException(503, "The database is not open yet.")
        return store

    def _authored() -> AuthoredStore:
        return AuthoredStore(_store())

    def _vocab() -> ComponentVocabulary:
        return component_vocabulary(get_snapshot() if get_snapshot else None)

    def _who(request: Request) -> str:
        caller = getattr(request.state, "caller", None)
        return (getattr(caller, "name", None) or getattr(caller, "email", None)
                or getattr(caller, "user_id", None) or "a user")

    def _place_in_project(request: Request, kind: str, entity_id: str) -> None:
        """Put a new authored entity in the caller's active project (NA-05).

        Written to ``entities_db``'s stated interface. Until Phase 2 merges,
        the module is absent and this is a logged no-op: an authored entity
        that is in no project is refused by the middleware, which is the
        correct failure, and the alternative \u2014 inventing a second join
        table here \u2014 would have to be migrated away again.
        """
        try:
            from backend.store import entities_db
        except ImportError:
            log.info("entities_db absent; %s %s was not placed in a project",
                     kind, entity_id)
            return
        caller = getattr(request.state, "caller", None)
        store = _store()
        asked = (request.headers.get("x-ponder-project") or "").strip()
        mine = store.list_projects(
            None if getattr(caller, "is_admin", False) else
            getattr(caller, "user_id", None))
        ids = {p["id"] for p in mine}
        project_id = asked if asked in ids else (mine[0]["id"] if mine else None)
        if project_id:
            entities_db.add_item_to_project(
                store.conn, project_id=project_id, kind=ITEM_KIND[kind],
                item_id=entity_id, added_by=getattr(caller, "user_id", None))

    def _refuse(exc: Exception) -> HTTPException:
        if isinstance(exc, NotFound):
            return HTTPException(404, str(exc))
        if isinstance(exc, PreconditionRequired):
            return HTTPException(428, str(exc))
        if isinstance(exc, (VersionConflict, EntityInUse)):
            return HTTPException(409, str(exc))
        return HTTPException(422, str(exc))

    def _with_etag(response: Response, record: dict) -> dict:
        response.headers["ETag"] = record["etag"]
        return record

    # ── create ───────────────────────────────────────────────────────────

    @router.post("/authored/ke")
    async def create_ke(body: AuthoredKeIn, request: Request,
                        response: Response):
        store = _authored()
        from backend.store.authored_db import mint_id

        entity_id = mint_id(store.conn, "ke")
        try:
            payload = build_ke_payload(entity_id, body, vocabulary=_vocab(),
                                       authored_by=_who(request))
        except (ComponentRejected, ValueError) as exc:
            raise HTTPException(422, str(exc)) from exc
        record = store.create(kind="ke", payload=payload, by=_who(request),
                              entity_id=entity_id)
        _place_in_project(request, "ke", entity_id)
        return _with_etag(response, record)

    @router.post("/authored/ker")
    async def create_ker(body: AuthoredKerIn, request: Request,
                         response: Response):
        store = _authored()
        from backend.store.authored_db import mint_id

        entity_id = mint_id(store.conn, "ker")
        try:
            payload = build_ker_payload(entity_id, body,
                                        authored_by=_who(request))
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        record = store.create(kind="ker", payload=payload, by=_who(request),
                              entity_id=entity_id)
        _place_in_project(request, "ker", entity_id)
        return _with_etag(response, record)

    # ── read ─────────────────────────────────────────────────────────────

    @router.get("/authored")
    async def list_authored(request: Request, kind: str | None = None):
        """Every authored entity the caller may see.

        Filtered in the handler for the reason ``GET /aops`` is: a list route
        names no single resource, so the middleware has nothing to scope on,
        and returning the table would hand over the titles of work nobody has
        published.
        """
        store = _authored()
        caller = getattr(request.state, "caller", None)
        if getattr(caller, "is_admin", False):
            return {"authored": store.list(kind=kind)}
        try:
            from backend.store import entities_db
        except ImportError:
            return {"authored": store.list(kind=kind), "filtered": False}
        base = _store()
        pids = [p["id"] for p in base.list_projects(
            getattr(caller, "user_id", None))]
        visible: set[str] = set()
        for item_kind in ITEM_KIND.values():
            visible |= entities_db.items_in_projects(base.conn, item_kind, pids)
        return {"authored": [r for r in store.list(kind=kind)
                             if r["id"] in visible], "filtered": True}

    @router.get("/authored/ke/{authored_id}")
    async def get_ke(authored_id: str, response: Response):
        try:
            return _with_etag(response, _authored().get(authored_id))
        except NotFound as exc:
            raise _refuse(exc) from exc

    @router.get("/authored/ker/{authored_ker_id}")
    async def get_ker(authored_ker_id: str, response: Response):
        try:
            return _with_etag(response, _authored().get(authored_ker_id))
        except NotFound as exc:
            raise _refuse(exc) from exc

    @router.get("/authored/ke/{authored_id}/versions")
    async def ke_versions(authored_id: str):
        try:
            return {"id": authored_id, "versions": _authored().versions(authored_id)}
        except NotFound as exc:
            raise _refuse(exc) from exc

    @router.get("/authored/ker/{authored_ker_id}/versions")
    async def ker_versions(authored_ker_id: str):
        try:
            return {"id": authored_ker_id,
                    "versions": _authored().versions(authored_ker_id)}
        except NotFound as exc:
            raise _refuse(exc) from exc

    @router.get("/authored/ke/{authored_id}/versions/{version}")
    async def ke_version(authored_id: str, version: int):
        try:
            return _authored().get_version(authored_id, version)
        except NotFound as exc:
            raise _refuse(exc) from exc

    @router.get("/authored/ker/{authored_ker_id}/versions/{version}")
    async def ker_version(authored_ker_id: str, version: int):
        try:
            return _authored().get_version(authored_ker_id, version)
        except NotFound as exc:
            raise _refuse(exc) from exc

    # ── edit ─────────────────────────────────────────────────────────────

    def _if_match(request: Request) -> str | None:
        return request.headers.get("if-match")

    @router.put("/authored/ke/{authored_id}")
    async def update_ke(authored_id: str, body: AuthoredKeIn, request: Request,
                        response: Response):
        store = _authored()
        try:
            payload = build_ke_payload(authored_id, body, vocabulary=_vocab(),
                                       authored_by=_who(request))
        except (ComponentRejected, ValueError) as exc:
            raise HTTPException(422, str(exc)) from exc
        try:
            record = store.update(authored_id, payload=payload,
                                  if_match=_if_match(request),
                                  by=_who(request))
        except (NotFound, PreconditionRequired, VersionConflict) as exc:
            raise _refuse(exc) from exc
        return _with_etag(response, record)

    @router.put("/authored/ker/{authored_ker_id}")
    async def update_ker(authored_ker_id: str, body: AuthoredKerIn,
                         request: Request, response: Response):
        store = _authored()
        try:
            payload = build_ker_payload(authored_ker_id, body,
                                        authored_by=_who(request))
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        try:
            record = store.update(authored_ker_id, payload=payload,
                                  if_match=_if_match(request),
                                  by=_who(request))
        except (NotFound, PreconditionRequired, VersionConflict) as exc:
            raise _refuse(exc) from exc
        return _with_etag(response, record)

    # ── fork ─────────────────────────────────────────────────────────────

    @router.post("/authored/ke/{authored_id}/fork")
    async def fork_ke(authored_id: str, request: Request, response: Response):
        try:
            record = _authored().fork(authored_id, by=_who(request))
        except NotFound as exc:
            raise _refuse(exc) from exc
        _place_in_project(request, "ke", record["id"])
        return _with_etag(response, record)

    @router.post("/authored/ker/{authored_ker_id}/fork")
    async def fork_ker(authored_ker_id: str, request: Request,
                       response: Response):
        try:
            record = _authored().fork(authored_ker_id, by=_who(request))
        except NotFound as exc:
            raise _refuse(exc) from exc
        _place_in_project(request, "ker", record["id"])
        return _with_etag(response, record)

    # ── forking an AOP-Wiki entity on first edit (NH-11, OD-14) ─────────

    def _fork_wiki(kind: str, wiki_id: str, request: Request) -> dict:
        """Create the local entity that an edit of an AOP-Wiki entity becomes.

        Phase 3 built the fork itself (``backend.sources.forking``) and left
        the route that calls it open (its D3-08). This is that route. The
        snapshot structure is never modified: ``fork_*`` deep-copies before it
        re-identifies, and the test asserts the ingested object serialises
        byte-identically afterwards.

        Where that module is not present, the same re-identification is
        applied here and the response says which path produced it, so a fork
        made before the merge can be told from one made after it.
        """
        from backend.ingestion import fetch_ke, fetch_ker

        snapshot = get_snapshot() if get_snapshot else None
        structure = (fetch_ke(wiki_id, snapshot) if kind == "ke"
                     else fetch_ker(wiki_id, snapshot))
        store = _authored()
        from backend.store.authored_db import mint_id

        local_id = mint_id(store.conn, kind)
        by = _who(request)
        try:
            from backend.sources import forking

            forked = (forking.fork_key_event(structure, local_id=local_id, by=by)
                      if kind == "ke"
                      else forking.fork_relationship(structure,
                                                     local_id=local_id, by=by))
            note = forking.fork_note(forked) or f"forked from {wiki_id}"
            path = "backend.sources.forking (NH-11)"
        except ImportError:
            forked = structure.model_copy(deep=True)
            forked.id = local_id
            forked.aop_wiki_id = None
            forked.source = "Other"
            forked.source_internal_id = local_id
            label = "Event" if kind == "ke" else "Relationship"
            note = (f"proposed revision of {label} {wiki_id} "
                    f"(snapshot {getattr(snapshot, 'version', 'not recorded')})")
            path = ("inline re-identification \u2014 NH-11's forking module is "
                    "not present in this build")
        payload = {"kind": kind, "structure": forked.model_dump(mode="json"),
                   "event_components": [], "authored_by": by,
                   "derived_from": str(wiki_id), "fork_note": note,
                   "forked_by_module": path}
        record = store.create(kind=kind, payload=payload, by=by,
                              derived_from=str(wiki_id), entity_id=local_id,
                              change_note=note)
        _place_in_project(request, kind, local_id)
        return record

    @router.post("/authored/ke/from-wiki")
    async def fork_wiki_ke(body: ForkWikiRequest, request: Request,
                           response: Response):
        try:
            return _with_etag(response, _fork_wiki("ke", body.wiki_id, request))
        except HTTPException:
            raise
        except Exception as exc:            # noqa: BLE001
            raise HTTPException(422, f"AOP-Wiki key event {body.wiki_id} could "
                                     f"not be read: {exc}") from exc

    @router.post("/authored/ker/from-wiki")
    async def fork_wiki_ker(body: ForkWikiRequest, request: Request,
                            response: Response):
        try:
            return _with_etag(response, _fork_wiki("ker", body.wiki_id, request))
        except HTTPException:
            raise
        except Exception as exc:            # noqa: BLE001
            raise HTTPException(422, f"AOP-Wiki relationship {body.wiki_id} "
                                     f"could not be read: {exc}") from exc

    # ── delete ───────────────────────────────────────────────────────────

    @router.delete("/authored/ke/{authored_id}")
    async def delete_ke(authored_id: str, request: Request):
        try:
            return _authored().soft_delete(authored_id, by=_who(request))
        except (NotFound, EntityInUse) as exc:
            raise _refuse(exc) from exc

    @router.delete("/authored/ker/{authored_ker_id}")
    async def delete_ker(authored_ker_id: str, request: Request):
        try:
            return _authored().soft_delete(authored_ker_id, by=_who(request))
        except (NotFound, EntityInUse) as exc:
            raise _refuse(exc) from exc

    # ── the component vocabulary the editor's pickers read (NH-12) ───────

    @router.get("/authored/components/vocabulary")
    async def components_vocabulary():
        """The action list and the sizes of the other two vocabularies.

        The actions travel in full because the editor's action control is a
        picker over a fixed list; processes and objects are searched rather
        than listed, so only their sizes are reported here.
        """
        vocab = _vocab()
        return {
            "release": vocab.release,
            "actions": [t.model_dump(mode="json") for t in vocab.actions()],
            "process_terms": vocab.size("process"),
            "object_terms": vocab.size("object"),
        }

    return router
```

#### `backend/api/authored_policy.py`

```python
"""What the authored-entity routes require (NA-06, under NA-05's scoping).

Kept in its own module for the reason ``aop_policy`` is: two lanes editing one
table is a merge conflict on every change. ``policy.py`` merges this in at
import, so an authored route added later without an entry here is still
refused by default and still fails the route-classification test.

**Scoping.** Each entity route carries ``authored_id`` (key events) or
``authored_ker_id`` (relationships), and NA-05's middleware resolves the
project from ``auth.ITEM_PARAMS``. That map currently names ``authored_id``
only, so the relationship parameter needs one line added to it; the lane
report carries that diff. Until NA-05 merges, these routes resolve to no
project and only an administrator reaches them \u2014 which fails closed, and is
why they are classified here as they will be enforced rather than as they
behave today.

**Why ``assess`` for an edit.** An authored key event is used by AOPs that
other people are assessing. Editing it changes what their assessment is about,
which is the same reason ``POST /evaluation/{eval_id}/reassess`` is ``assess``
and not ``validate``: a curator who can rewrite the thing they were asked to
review is not reviewing it.
"""
from __future__ import annotations

AUTHORED_ROUTE_POLICY: dict[tuple[str, str], str] = {
    # ── creating, and the lists ──────────────────────────────────────────
    # No project in the path: the project comes from the caller's active one,
    # checked against their memberships in the handler, exactly as
    # ``POST /evaluate`` does. Phase 2 renames this classification
    # ``approved``; the string here is the one this tree's matrix knows.
    ("POST", "/authored/ke"): "signed_in",
    ("POST", "/authored/ker"): "signed_in",
    ("GET", "/authored"): "signed_in",
    # Forking an AOP-Wiki entity on first edit (NH-11). It creates a local
    # entity in the caller's project and names no stored assessment, so it is
    # classified with the other creations.
    ("POST", "/authored/ke/from-wiki"): "signed_in",
    ("POST", "/authored/ker/from-wiki"): "signed_in",
    # The pinned component vocabulary (NH-12). It is a release's controlled
    # list, not anybody's data, and the editor needs it before a record exists.
    ("GET", "/authored/components/vocabulary"): "signed_in",

    # ── project-scoped reads ─────────────────────────────────────────────
    ("GET", "/authored/ke/{authored_id}"): "read",
    ("GET", "/authored/ke/{authored_id}/versions"): "read",
    ("GET", "/authored/ke/{authored_id}/versions/{version}"): "read",
    ("GET", "/authored/ker/{authored_ker_id}"): "read",
    ("GET", "/authored/ker/{authored_ker_id}/versions"): "read",
    ("GET", "/authored/ker/{authored_ker_id}/versions/{version}"): "read",

    # ── project-scoped writes ────────────────────────────────────────────
    ("PUT", "/authored/ke/{authored_id}"): "assess",
    ("PUT", "/authored/ker/{authored_ker_id}"): "assess",
    ("DELETE", "/authored/ke/{authored_id}"): "assess",
    ("DELETE", "/authored/ker/{authored_ker_id}"): "assess",
    ("POST", "/authored/ke/{authored_id}/fork"): "assess",
    ("POST", "/authored/ker/{authored_ker_id}/fork"): "assess",
}
```

### Backend, the AOP screen and its tables (NH-17, NH-05, NH-06, NH-03, NA-16)

#### `backend/assessment/aop_structure_rules.py`

```python
"""Structural validation of an assembled AOP (NH-03).

The rules are the Developers\u2019 Handbook\u2019s own, and each is a property of
the PATHWAY rather than of any one event or relationship \u2014 which is why they
cannot be checked at the point an element is authored and need a pass over the
finished structure.

Every rule below answers one sentence of the task, and each is reported with
the elements it fired on so a reader can act on it:

``path``
    Every key event lies on a path from a molecular initiating event to an
    adverse outcome. An event that nothing reaches, or that reaches nothing,
    is not part of this pathway as assembled, whatever it is part of
    elsewhere.
``divergence`` / ``convergence``
    A branch is a legitimate AOP shape, but only from a shared MIE and only
    onto a shared AO. Two MIEs whose branches never meet are two AOPs sharing
    a page, and the Handbook treats them as such.
``cycle``
    An AOP is acyclic. A loop makes \u201cupstream\u201d undefined, and every
    rollup, every ordering and every export walks the structure as if it were
    not.
``level``
    One biological level of organisation per key event (the XSD allows one),
    and an adverse outcome at organ level or above \u2014 an AO defined at the
    molecular level is a key event that has been labelled as an outcome.
``ker_title``
    A relationship is titled \u201cX leads to Y\u201d, naming its own two events.
``short_name`` / ``title_template``
    AOP-Wiki\u2019s length limits, and the AOP title template.

A violation is a finding with a severity, not an exception: the point of the
pass is to list everything wrong at once, and raising on the first one makes
an author fix a structure one message at a time.
"""
from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from enum import Enum

from backend.models.aop import (
    AopEvaluationRecord,
    AopKerLink,
    KeyEventRole,
)
from backend.models.xsd_types import BiologicalOrganizationLevel

#: AOP-Wiki's own limits. Named constants so a change is one edit and the
#: message quotes the number it enforced.
KE_SHORT_NAME_LIMIT = 80
AOP_SHORT_NAME_LIMIT = 120

#: Levels at or above organ, for the adverse-outcome rule. The ladder's order
#: is the XSD enumeration's order, which is the biological one.
_LADDER: tuple[str, ...] = tuple(lvl.value for lvl in BiologicalOrganizationLevel)
ORGAN_OR_HIGHER: tuple[str, ...] = _LADDER[_LADDER.index("Organ"):]

#: ``X leads to Y`` \u2014 AOP-Wiki's relationship title form.
_LEADS_TO = re.compile(r"^\s*(?P<up>.+?)\s+leads\s+to\s+(?P<dn>.+?)\s*$",
                       re.IGNORECASE)


class Severity(str, Enum):
    ERROR = "error"
    WARNING = "warning"


@dataclass(frozen=True)
class Violation:
    rule: str
    severity: Severity
    message: str
    elements: tuple[str, ...] = ()

    def as_dict(self) -> dict:
        return {"rule": self.rule, "severity": self.severity.value,
                "message": self.message, "elements": list(self.elements)}


@dataclass
class StructureReport:
    violations: list[Violation] = field(default_factory=list)

    def errors(self) -> list[Violation]:
        return [v for v in self.violations if v.severity is Severity.ERROR]

    def valid(self) -> bool:
        return not self.errors()

    def rules_fired(self) -> set[str]:
        return {v.rule for v in self.violations}

    def as_dict(self) -> dict:
        return {"valid": self.valid(),
                "violations": [v.as_dict() for v in self.violations],
                "n_errors": len(self.errors())}


def _edges(record: AopEvaluationRecord) -> list[tuple[str, str, AopKerLink]]:
    return [(link.upstream_ke_id, link.downstream_ke_id, link)
            for link in record.ker_links
            if link.upstream_ke_id and link.downstream_ke_id]


def _roles(record: AopEvaluationRecord) -> dict[str, KeyEventRole]:
    return {ke.id: ke.role for ke in record.key_events}


def _reachable(start: set[str], adjacency: dict[str, set[str]]) -> set[str]:
    seen: set[str] = set()
    stack = list(start)
    while stack:
        node = stack.pop()
        if node in seen:
            continue
        seen.add(node)
        stack.extend(adjacency.get(node, set()) - seen)
    return seen


def _has_cycle(nodes: set[str], forward: dict[str, set[str]]) -> list[str]:
    """Depth-first search returning one cycle's nodes, or an empty list."""
    colour: dict[str, int] = defaultdict(int)       # 0 unseen, 1 open, 2 closed
    stack: list[str] = []

    def walk(node: str) -> list[str]:
        colour[node] = 1
        stack.append(node)
        for nxt in sorted(forward.get(node, ())):
            if colour[nxt] == 1:
                return stack[stack.index(nxt):] + [nxt]
            if colour[nxt] == 0:
                found = walk(nxt)
                if found:
                    return found
        colour[node] = 2
        stack.pop()
        return []

    for node in sorted(nodes):
        if colour[node] == 0:
            found = walk(node)
            if found:
                return found
    return []


def validate_structure(record: AopEvaluationRecord) -> StructureReport:
    """Every structural rule, over one assembled AOP."""
    report = StructureReport()
    roles = _roles(record)
    edges = _edges(record)
    nodes = set(roles) | {n for e in edges for n in e[:2]}
    forward: dict[str, set[str]] = defaultdict(set)
    backward: dict[str, set[str]] = defaultdict(set)
    for up, dn, _link in edges:
        forward[up].add(dn)
        backward[dn].add(up)

    mies = {ke_id for ke_id, role in roles.items() if role is KeyEventRole.MIE}
    aos = {ke_id for ke_id, role in roles.items() if role is KeyEventRole.AO}

    # ── MIE and AO present at all ────────────────────────────────────────
    if not mies:
        report.violations.append(Violation(
            "path", Severity.ERROR,
            "This AOP declares no molecular initiating event, so no key event "
            "can be shown to lie on a path from one."))
    if not aos:
        report.violations.append(Violation(
            "path", Severity.ERROR,
            "This AOP declares no adverse outcome, so no key event can be "
            "shown to lie on a path to one."))

    # ── cycles, before any path walk ─────────────────────────────────────
    cycle = _has_cycle(nodes, forward)
    if cycle:
        report.violations.append(Violation(
            "cycle", Severity.ERROR,
            "The relationships form a loop (" + " \u2192 ".join(cycle) + "). An "
            "AOP is acyclic: with a loop, \u201cupstream\u201d has no meaning and "
            "every ordering and export walks the structure as though it did.",
            tuple(cycle)))

    # ── every KE on a solid MIE \u2192 AO path ─────────────────────────────
    if mies and aos and not cycle:
        from_mie = _reachable(mies, forward)
        to_ao = _reachable(aos, backward)
        on_path = from_mie & to_ao
        stranded = sorted(nodes - on_path)
        if stranded:
            report.violations.append(Violation(
                "path", Severity.ERROR,
                f"{len(stranded)} key event(s) do not lie on a path from a "
                f"molecular initiating event to an adverse outcome: "
                f"{', '.join(stranded)}. An event nothing reaches, or that "
                f"reaches nothing, is not part of this pathway as assembled.",
                tuple(stranded)))

    # ── divergence only from a common MIE, convergence onto a common AO ──
    if len(mies) > 1 and not cycle:
        reach = {mie: _reachable({mie}, forward) for mie in sorted(mies)}
        shared = set.intersection(*reach.values()) if reach else set()
        if not shared:
            report.violations.append(Violation(
                "divergence", Severity.ERROR,
                "This AOP has " + str(len(mies)) + " molecular initiating "
                "events whose branches never meet. Divergence is allowed from "
                "a shared initiating event; two branches that share nothing "
                "are two AOPs on one page.",
                tuple(sorted(mies))))
    if len(aos) > 1 and not cycle:
        reach = {ao: _reachable({ao}, backward) for ao in sorted(aos)}
        shared = set.intersection(*reach.values()) if reach else set()
        if not shared:
            report.violations.append(Violation(
                "convergence", Severity.ERROR,
                "This AOP has " + str(len(aos)) + " adverse outcomes with no "
                "common upstream key event. Convergence is allowed onto a "
                "shared outcome; outcomes that share no ancestor belong to "
                "different pathways.",
                tuple(sorted(aos))))

    # ── one level per key event; an AO at organ level or above ───────────
    for ke in record.key_events:
        if not ke.level:
            report.violations.append(Violation(
                "level", Severity.ERROR,
                f"Key event {ke.id} ({ke.title}) states no level of "
                f"biological organisation. Every key event carries exactly "
                f"one; without it the relationship's level span cannot be "
                f"read and the pathway cannot be laid out.",
                (ke.id,)))
        elif ke.role is KeyEventRole.AO and ke.level not in ORGAN_OR_HIGHER:
            report.violations.append(Violation(
                "level", Severity.ERROR,
                f"The adverse outcome {ke.id} ({ke.title}) is declared at the "
                f"{ke.level} level. An adverse outcome is at organ level or "
                f"above \u2014 one defined lower is a key event that has been "
                f"labelled as an outcome.",
                (ke.id,)))
        if len(ke.short_name or "") > KE_SHORT_NAME_LIMIT:
            report.violations.append(Violation(
                "short_name", Severity.ERROR,
                f"The short name of key event {ke.id} is "
                f"{len(ke.short_name)} characters; AOP-Wiki allows "
                f"{KE_SHORT_NAME_LIMIT}.",
                (ke.id,)))

    # ── relationship titles ──────────────────────────────────────────────
    for link in record.ker_links:
        up, dn = record.link_endpoints(link)
        title = (link.title or "").strip()
        if not title:
            report.violations.append(Violation(
                "ker_title", Severity.WARNING,
                f"Relationship {link.ker_id} has no title. AOP-Wiki titles a "
                f"relationship \u201cX leads to Y\u201d, which is what makes a "
                f"list of relationships readable on its own.",
                (link.ker_id,)))
            continue
        match = _LEADS_TO.match(title)
        if not match:
            report.violations.append(Violation(
                "ker_title", Severity.ERROR,
                f"Relationship {link.ker_id} is titled \u201c{title}\u201d. The "
                f"form is \u201cX leads to Y\u201d, naming the upstream event "
                f"then the downstream one.",
                (link.ker_id,)))
            continue
        if up and dn:
            named = (match.group("up").strip().lower(),
                     match.group("dn").strip().lower())
            expected = (up.title.strip().lower(), dn.title.strip().lower())
            if named != expected:
                report.violations.append(Violation(
                    "ker_title", Severity.WARNING,
                    f"Relationship {link.ker_id} is titled \u201c{title}\u201d but "
                    f"links \u201c{up.title}\u201d to \u201c{dn.title}\u201d. The "
                    f"title names the pair, so a mismatch is read as a "
                    f"different relationship.",
                    (link.ker_id,)))

    # ── the AOP title template ───────────────────────────────────────────
    report.violations.extend(_title_violations(record, mies, aos))
    return report


def _title_violations(record: AopEvaluationRecord, mies: set[str],
                      aos: set[str]) -> list[Violation]:
    """AOP-Wiki's title template: the initiating event leading to the outcome.

    Checked as a template and not as a string match: authors write
    \u201cleading to\u201d, \u201cleads to\u201d and \u201cresulting in\u201d, and a rule
    that only accepted one of them would be a rule about punctuation.
    """
    out: list[Violation] = []
    title = (record.title or "").strip()
    if not title:
        out.append(Violation("title_template", Severity.ERROR,
                             "This AOP has no title."))
        return out
    if len(record.short_name or "") > AOP_SHORT_NAME_LIMIT:
        out.append(Violation(
            "short_name", Severity.ERROR,
            f"The AOP short name is {len(record.short_name)} characters; "
            f"AOP-Wiki allows {AOP_SHORT_NAME_LIMIT}."))
    joiner = re.search(r"\b(leading to|leads to|resulting in|results in)\b",
                       title, re.IGNORECASE)
    if not joiner:
        out.append(Violation(
            "title_template", Severity.WARNING,
            f"The title \u201c{title}\u201d does not follow AOP-Wiki\u2019s "
            f"template, which names the initiating event and the adverse "
            f"outcome: \u201c<initiating event> leading to <adverse outcome>\u201d."))
    return out


def readiness_blockers(record: AopEvaluationRecord) -> list[str]:
    """Why this AOP cannot be exported yet, in the reader's words.

    Export readiness is a narrower question than structural validity: an AOP
    with a title that does not follow the template exports perfectly well, and
    one whose relationships are half assessed exports a document whose weight
    of evidence sections are empty.
    """
    blockers: list[str] = []
    if not record.key_events:
        blockers.append("It has no key events.")
    if not record.ker_links:
        blockers.append("It has no relationships.")
    pending = [link.ker_id for link in record.ker_links if not link.is_assessed()]
    if pending:
        blockers.append(
            f"{len(pending)} relationship(s) are not assessed "
            f"({', '.join(pending[:5])}{'\u2026' if len(pending) > 5 else ''}).")
    report = validate_structure(record)
    for violation in report.errors():
        if violation.rule in ("path", "cycle", "level", "divergence",
                              "convergence"):
            blockers.append(violation.message)
    return blockers


__all__ = ["AOP_SHORT_NAME_LIMIT", "KE_SHORT_NAME_LIMIT", "ORGAN_OR_HIGHER",
           "Severity", "StructureReport", "Violation", "readiness_blockers",
           "validate_structure"]
```

#### `backend/assessment/aop_export_readiness.py`

```python
"""Can this AOP be exported yet, answered from a stored payload (NA-16).

The projects list needs the answer for every AOP in a project at once, and it
has the stored payload column in hand already. Parsing each payload into an
:class:`AopEvaluationRecord` to ask would cost a full model validation per row
on a screen that is opened on every visit, so the cheap checks are done on the
raw dictionary and the structural pass is reserved for the AOP's own screen,
where there is one record and a reader looking at it.

The two paths must not disagree, so the blocker sentences are the same ones
:func:`backend.assessment.aop_structure_rules.readiness_blockers` produces for
the clauses it shares.
"""
from __future__ import annotations


def readiness_from_payload(data: dict) -> dict:
    """``{"ready": bool, "blockers": [str]}`` from a stored AOP payload."""
    kes = data.get("key_events", []) or []
    links = data.get("ker_links", []) or []
    blockers: list[str] = []
    if not kes:
        blockers.append("It has no key events.")
    if not links:
        blockers.append("It has no relationships.")
    pending = [link.get("ker_id", "?") for link in links
               if not (link.get("status") == "done" and link.get("evaluation_id"))]
    if pending:
        shown = ", ".join(str(p) for p in pending[:5])
        tail = "\u2026" if len(pending) > 5 else ""
        blockers.append(f"{len(pending)} relationship(s) are not assessed "
                        f"({shown}{tail}).")
    roles = {str(ke.get("role", "")) for ke in kes}
    if kes and "MIE" not in roles:
        blockers.append("It declares no molecular initiating event.")
    if kes and "AO" not in roles:
        blockers.append("It declares no adverse outcome.")
    return {"ready": not blockers, "blockers": blockers}


__all__ = ["readiness_from_payload"]
```

#### `backend/synthesis/aop_tables.py`

```python
"""The tables the AOP assessment screen is made of (NH-17, NH-05, NH-06).

Six tables, built from records that already exist and never from a fresh model
call:

``table1`` / ``table3``
    Annex 1\u2019s biological-plausibility and empirical-support tables, one row
    per relationship. The call and its rationale are COPIED from the child KER
    evaluation and are read-only here \u2014 a relationship is rated on its own
    page, by the KER engine, and a second editable copy at AOP level is a
    second verdict with no rubric behind it.
``table2``
    Annex 1\u2019s essentiality table, with exactly ONE row for the whole AOP.
    Handbook \u00a74B puts the call at AOP level and Annex 1 footnote 5 asks for
    one rationale; the per-key-event manipulation evidence sits beneath it and
    carries no rating of its own, which is a property of the model classes in
    ``backend.models.aop`` and not a convention here.
``table5``
    The \u00a74C summary: every relationship\u2019s two calls side by side with the
    single essentiality call. It summarises; it does not roll up. There is no
    AOP-wide High/Moderate/Low anywhere in this module, and a test asserts the
    absence over the rendered payload.
``table6`` (NH-05)
    The concordance table. Every value is lifted verbatim from a
    ``StudyEvidenceRecord`` field \u2014 dose, time, incidence \u2014 with the span
    that grounds it. Nothing is computed, nothing is converted, nothing is
    estimated: :func:`table6_values` returns every value the table emits so a
    test can assert that each one is present in the records.
``table7`` (NH-06)
    Known modulating factors, gathered from each relationship\u2019s own
    modulating-factors table (``TopicResult.table_rows`` of the
    ``modulating_factors`` topic, \u00a73I). One row per factor: two
    relationships sharing a factor produce ONE row naming both, because the
    AOP-level question is which factors modulate this pathway, and the same
    factor reported twice reads as two.

Each row carries the child evaluation id and version it rests on, which is the
NH-17 acceptance clause and also the only way a reader can tell a table built
before a re-assessment from one built after it.
"""
from __future__ import annotations

import re
from typing import Any

from backend.models.aop import AopEvaluationRecord, AopKerLink

#: Handbook anchors, quoted the way the rest of the codebase quotes them.
HANDBOOK_ANCHORS = {
    "table1": "Annex 1, item 1 (p.45) \u2014 biological plausibility of the KER",
    "table2": "Annex 1, item 2; \u00a74B and Annex 1 footnote 5 \u2014 essentiality, "
              "one call for the whole AOP",
    "table3": "Annex 1, item 3 (p.47) \u2014 empirical support for the KER",
    "table5": "\u00a74C \u2014 weight-of-evidence summary (narrative; no AOP-level "
              "confidence call)",
    "table6": "\u00a74C \u2014 concordance of empirical observations across the "
              "pathway",
    "table7": "\u00a74D \u2014 known modulating factors",
}


def _child(children: dict, link: AopKerLink):
    return children.get(link.evaluation_id) if link.evaluation_id else None


def _provenance(link: AopKerLink, child) -> dict:
    """What this row rests on. Present on every row, including an empty one."""
    return {
        "ker_id": link.ker_id,
        "evaluation_id": link.evaluation_id or "",
        "evaluation_version": int(getattr(child, "version", 0) or 0),
        "assessed": link.is_assessed(),
        "status_note": link.status_note(),
        "adjacency": link.adjacency.value,
        "origin": link.origin.value,
    }


def _topic(child, key: str):
    if child is None:
        return None
    return (getattr(child, "topic_results", {}) or {}).get(key)


def _call_row(record: AopEvaluationRecord, link: AopKerLink, child,
              topic_key: str) -> dict:
    topic = _topic(child, topic_key)
    up, dn = record.link_endpoints(link)
    return {
        **_provenance(link, child),
        "title": link.title or (f"{up.title} leads to {dn.title}"
                                if up and dn else ""),
        "upstream": up.title if up else link.upstream_ke_id,
        "downstream": dn.title if dn else link.downstream_ke_id,
        "call": (topic.rating.value if topic is not None and topic.rating
                 else "Not Specified"),
        "rationale": (topic.narrative if topic is not None else ""),
        "uncertainties": (topic.uncertainties if topic is not None else ""),
        "editable": False,
        "edit_note": "Assessed on the KER page; read-only here.",
    }


def build_table1(record: AopEvaluationRecord, children: dict) -> dict:
    rows = [_call_row(record, link, _child(children, link),
                      "biological_plausibility")
            for link in record.ker_links]
    return {"id": "table1", "title": "Biological plausibility of each KER",
            "anchor": HANDBOOK_ANCHORS["table1"], "rows": rows}


def build_table3(record: AopEvaluationRecord, children: dict) -> dict:
    rows = [_call_row(record, link, _child(children, link), "empirical_support")
            for link in record.ker_links]
    return {"id": "table3", "title": "Empirical support for each KER",
            "anchor": HANDBOOK_ANCHORS["table3"], "rows": rows}


def build_table2(record: AopEvaluationRecord) -> dict:
    """Essentiality: ONE row, for the AOP.

    The per-key-event evidence travels beneath the row as evidence and not as
    rows of their own, because a row per key event is a rating per key event
    the moment anybody reads a column header.
    """
    ess = record.essentiality
    evidence = [{
        "ke_id": item.ke_id,
        "ke_title": item.ke_title,
        "study_type": item.study_type,
        "what_was_manipulated": item.what_was_manipulated,
        "observed_impact": item.observed_impact,
        "statement_ids": list(item.statement_ids),
        "has_no_data": item.has_no_data,
        "discordant": item.discordant,
    } for item in ess.evidence]
    return {
        "id": "table2",
        "title": "Essentiality of the key events",
        "anchor": HANDBOOK_ANCHORS["table2"],
        "rows": [{
            "aop_id": record.aop_id,
            "scope": "the entire AOP",
            "call": ess.confidence.value,
            "rationale": ess.rationale,
            "uncertainties": ess.uncertainties,
            "kes_without_data": ess.kes_without_data(),
            "abstention_kind": ess.abstention_kind or "",
            "evidence": evidence,
            "evaluation_id": "",
            "evaluation_version": 0,
            "rests_on": "the AOP record itself (\u00a74B is an AOP-level call)",
        }],
    }


def build_table5(record: AopEvaluationRecord, children: dict) -> dict:
    """The \u00a74C summary. Two calls per relationship, one essentiality call.

    Deliberately carries no aggregate. The Handbook integrates the component
    calls through narrative, and a column holding a single High/Moderate/Low
    for the pathway is the KER-level roll-up repeated one layer up.
    """
    rows = []
    for link in record.ker_links:
        child = _child(children, link)
        bp = _topic(child, "biological_plausibility")
        es = _topic(child, "empirical_support")
        up, dn = record.link_endpoints(link)
        rows.append({
            **_provenance(link, child),
            "title": link.title or (f"{up.title} leads to {dn.title}"
                                    if up and dn else ""),
            "biological_plausibility": (bp.rating.value if bp is not None
                                        and bp.rating else "Not Specified"),
            "empirical_support": (es.rating.value if es is not None
                                  and es.rating else "Not Specified"),
        })
    return {
        "id": "table5",
        "title": "Summary of the weight of evidence",
        "anchor": HANDBOOK_ANCHORS["table5"],
        "rows": rows,
        "essentiality_call": record.essentiality.confidence.value,
        "note": ("Handbook \u00a74C integrates these calls in narrative. No "
                 "AOP-wide confidence value is produced, here or anywhere "
                 "else in Ponder."),
    }


# ── NH-05: Table 6, the concordance table ────────────────────────────────────

#: The three concordance dimensions, with the ``StudyEvidenceRecord`` field
#: each is read from for the upstream and the downstream event.
_DIMENSIONS = (("dose", "up_dose", "dn_dose", "up_dose_span", "dn_dose_span"),
               ("time", "up_time", "dn_time", "up_time_span", "dn_time_span"),
               ("incidence", "up_incidence", "dn_incidence",
                "up_incidence_span", "dn_incidence_span"))


def _cell(study, value_field: str, span_field: str, effect: bool) -> dict:
    """One cell, verbatim, or an explicit absence.

    ``value`` is the stored string and nothing else: no rounding, no unit
    conversion, no \u201cabout\u201d. A missing value is reported as missing,
    because a blank cell in a concordance table is read as \u201cnot measured\u201d
    and an invented one is read as a measurement.
    """
    value = getattr(study, value_field, None)
    span = getattr(study, span_field, None)
    return {
        "value": value if value else None,
        "reported": bool(value),
        "effect": bool(effect),
        # ``verbatim_quote`` is the span's stored text, never regenerated
        # (``PassageSpan``). The cell shows the value and the sentence it was
        # read from, so a reader can check the number without leaving the row.
        "span_quote": getattr(span, "verbatim_quote", "") if span is not None else "",
        "pmcid": study.pmcid,
    }


def build_table6(record: AopEvaluationRecord, children: dict) -> dict:
    """Dose, time and incidence per key event, per study.

    One row per (study, experimental arm) pair, one column group per key
    event. A key event that is the downstream end of one relationship and the
    upstream end of the next is filled from whichever record measured it, and
    a disagreement between two records is kept as two values rather than
    reconciled: reconciling is estimating.
    """
    order = {ke.id: index for index, ke in enumerate(record.key_events)}
    rows: dict[tuple, dict] = {}
    for link in record.ker_links:
        child = _child(children, link)
        if child is None:
            continue
        for study in getattr(child, "study_records", []) or []:
            key = (study.pmcid, study.species or "", study.sex or "",
                   study.life_stage or "", study.stressor or "",
                   study.up_arm or "", study.dn_arm or "")
            row = rows.setdefault(key, {
                "pmcid": study.pmcid,
                "species": study.species or "",
                "sex": study.sex or "",
                "life_stage": study.life_stage or "",
                "stressor": study.stressor or "",
                "up_arm": study.up_arm or "",
                "dn_arm": study.dn_arm or "",
                "n_subjects": study.n_subjects or "",
                "same_experiment": study.same_experiment,
                "domain_scope": study.domain_scope or "",
                "cells": {},
                "rests_on": [],
            })
            provenance = _provenance(link, child)
            if provenance not in row["rests_on"]:
                row["rests_on"].append(provenance)
            for ke_id, effect, which in (
                    (link.upstream_ke_id, study.up_effect, "up"),
                    (link.downstream_ke_id, study.dn_effect, "dn")):
                if not ke_id:
                    continue
                cell = row["cells"].setdefault(ke_id, {})
                for name, up_field, dn_field, up_span, dn_span in _DIMENSIONS:
                    field = up_field if which == "up" else dn_field
                    span = up_span if which == "up" else dn_span
                    new = _cell(study, field, span, effect)
                    old = cell.get(name)
                    if old is None or (not old["reported"] and new["reported"]):
                        cell[name] = new
                    elif (old["reported"] and new["reported"]
                            and old["value"] != new["value"]):
                        # Two records measured the same event in the same arm
                        # and disagree. Both are shown; picking one is a
                        # judgement nobody made.
                        old.setdefault("also", [])
                        if new["value"] not in old["also"]:
                            old["also"].append(new["value"])
    ordered = sorted(rows.values(),
                     key=lambda r: (r["species"], r["pmcid"], r["up_arm"]))
    return {
        "id": "table6",
        "title": "Concordance of empirical observations across the pathway",
        "anchor": HANDBOOK_ANCHORS["table6"],
        "key_events": [{"id": ke.id, "title": ke.title, "role": ke.role.value,
                        "order": order.get(ke.id, 0)}
                       for ke in record.key_events],
        "rows": ordered,
        "note": ("Every value is copied verbatim from a study record field "
                 "with its own verified span. Ponder does not estimate, "
                 "convert or interpolate a value for this table; an event "
                 "with no measurement in a study is shown as not reported."),
    }


def table6_values(table: dict) -> list[str]:
    """Every value the table shows, for the test that none was invented."""
    out: list[str] = []
    for row in table.get("rows", []):
        for cell in row.get("cells", {}).values():
            for dimension in cell.values():
                if dimension.get("value"):
                    out.append(dimension["value"])
                out.extend(dimension.get("also", []))
    return out


# ── NH-06: Table 7, modulating factors ───────────────────────────────────────

def _factor_key(name: str) -> str:
    """What makes two factors the same factor.

    Case and surrounding punctuation only. Not a synonym table: deciding that
    \u201chypothyroidism\u201d and \u201clow thyroid hormone\u201d are one factor is a
    judgement, and a merge nobody can see is worse than two rows.
    """
    return re.sub(r"[^a-z0-9]+", " ", (name or "").lower()).strip()


def build_table7(record: AopEvaluationRecord, children: dict) -> dict:
    """One row per modulating factor, naming every relationship that reports it."""
    merged: dict[str, dict[str, Any]] = {}
    for link in record.ker_links:
        child = _child(children, link)
        topic = _topic(child, "modulating_factors")
        if topic is None:
            continue
        for raw in topic.table_rows or []:
            name = str(raw.get("factor") or "").strip()
            if not name:
                continue
            key = _factor_key(name)
            row = merged.setdefault(key, {
                "factor": name,
                "details": [],
                "effects": [],
                "references": [],
                "kers": [],
                "rests_on": [],
            })
            detail = str(raw.get("details") or "").strip()
            effect = str(raw.get("effect_on_ker") or "").strip()
            if detail and detail not in row["details"]:
                row["details"].append(detail)
            if effect:
                entry = {"ker_id": link.ker_id, "effect": effect}
                if entry not in row["effects"]:
                    row["effects"].append(entry)
            for ref in _references(raw.get("references")):
                if ref not in row["references"]:
                    row["references"].append(ref)
            if link.ker_id not in row["kers"]:
                row["kers"].append(link.ker_id)
            provenance = _provenance(link, child)
            if provenance not in row["rests_on"]:
                row["rests_on"].append(provenance)
    rows = sorted(merged.values(), key=lambda r: r["factor"].lower())
    return {
        "id": "table7",
        "title": "Known modulating factors",
        "anchor": HANDBOOK_ANCHORS["table7"],
        "rows": rows,
        "note": ("A factor reported by more than one relationship is one row "
                 "naming each of them. Factors are matched on their name; "
                 "two differently named factors are never merged."),
    }


def _references(raw) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, str):
        return [r.strip() for r in re.split(r"[;\n]", raw) if r.strip()]
    if isinstance(raw, (list, tuple)):
        return [str(r).strip() for r in raw if str(r).strip()]
    return [str(raw)]


__all__ = ["HANDBOOK_ANCHORS", "build_table1", "build_table2", "build_table3",
           "build_table5", "build_table6", "build_table7", "table6_values"]
```

#### `backend/synthesis/aop_assessment_view.py`

```python
"""The AOP assessment screen\u2019s payload, in Handbook order 4A\u20134G (NH-17).

One function builds the whole screen, server-side, because the ordering is a
Handbook fact and a front end that assembles sections in its own order will
eventually assemble them in a different one. \u00a74 of the Developers\u2019
Handbook runs:

    4A  Domain of applicability
    4B  Essentiality of the key events
    4C  Weight of evidence summary
    4D  Known modulating factors
    4E  Quantitative considerations
    4F  Considerations for potential applications
    4G  References

Three properties this payload is built to carry, each of which is an
acceptance clause rather than a nicety:

1. **No AOP-wide confidence call exists anywhere in it.** \u00a74C integrates the
   component calls in narrative; the only rated AOP topic is essentiality
   (\u00a74B). :func:`aop_wide_call_fields` walks the finished payload looking
   for one, and returns what it finds, so the test is over the thing that is
   actually sent rather than over the code that built it.
2. **Every block names the KER evaluation it rests on, with its version.**
   A block whose child evaluation has been re-assessed since is marked
   ``stale`` \u2014 not refreshed, because refreshing silently would change what
   a reader is looking at while they look at it.
3. **A KER call is read-only here.** Each row says so and says where it is
   editable. The KER page is where a relationship is assessed; an editable
   copy at AOP level is a second verdict with no rubric behind it.

The independence banner (NH-22) and the source labels (NA-21) come from Phase
3\u2019s ``policy_text`` and ``source_labels`` modules. Where those are not yet
present, this module says so in the payload rather than inventing wording:
a banner Ponder wrote for itself is exactly the claim NH-22 exists to stop.
"""
from __future__ import annotations

import logging

from backend.assessment.aop_structure_rules import validate_structure
from backend.models.aop import AopEvaluationRecord
from backend.synthesis.aop_tables import (
    build_table1,
    build_table2,
    build_table3,
    build_table5,
    build_table6,
    build_table7,
)

log = logging.getLogger(__name__)

#: ``(section, label, topic key)`` in the Handbook's own order. 4G has no
#: topic: its references are assembled from what the other sections cite.
SECTION_ORDER: tuple[tuple[str, str, str], ...] = (
    ("4A", "Domain of applicability", "aop_domain_of_applicability"),
    ("4B", "Essentiality of the key events", "key_event_essentiality"),
    ("4C", "Weight of evidence summary", "aop_weight_of_evidence"),
    ("4D", "Known modulating factors", "aop_known_modulating_factors"),
    ("4E", "Quantitative considerations", "aop_quantitative_considerations"),
    ("4F", "Considerations for potential applications", "potential_applications"),
    ("4G", "References", ""),
)

#: Which tables belong under which section.
_SECTION_TABLES: dict[str, tuple[str, ...]] = {
    "4B": ("table2",),
    "4C": ("table1", "table3", "table5", "table6"),
    "4D": ("table7",),
}

_FALLBACK_BANNER = (
    "Ponder is an independent research tool. It is not AOP-Wiki, not the "
    "OECD, and not affiliated with either; nothing it produces is review, "
    "endorsement or approval by any body.")


def independence_banner() -> dict:
    """The fixed independence statement (NH-22), from the module that owns it."""
    try:
        from backend.synthesis import policy_text

        for name in ("INDEPENDENCE_STATEMENT", "independence_statement"):
            value = getattr(policy_text, name, None)
            if callable(value):
                return {"text": value(), "source": "policy_text (NH-22)"}
            if isinstance(value, str) and value.strip():
                return {"text": value, "source": "policy_text (NH-22)"}
    except ImportError:
        pass
    return {"text": _FALLBACK_BANNER,
            "source": "fallback \u2014 NH-22's policy_text is not present in "
                      "this build, so this wording is Ponder's own and must "
                      "be replaced by the fixed statement before release"}


def source_label(obj) -> dict:
    """The NA-21 source and status label for one record, when available."""
    try:
        from backend.synthesis import source_labels

        builder = getattr(source_labels, "label_for", None)
        if callable(builder):
            return {"label": builder(obj), "source": "source_labels (NA-21)"}
    except ImportError:
        pass
    ref = getattr(obj, "source_ref", None)
    return {"label": "", "source": "source_labels (NA-21) not present",
            "has_source_ref": ref is not None}


def _topic_block(record: AopEvaluationRecord, key: str) -> dict:
    topic = (record.aop_topic_results or {}).get(key)
    if topic is None:
        return {"present": False, "rating": None, "narrative": "",
                "uncertainties": "", "statement_ids": []}
    return {
        "present": True,
        # Only essentiality is rated, and the registry is what says so.
        "rating": topic.rating.value if topic.rating else None,
        "narrative": topic.narrative,
        "uncertainties": topic.uncertainties,
        "statement_ids": list(topic.supporting_statement_ids),
    }


def _rests_on(record: AopEvaluationRecord, children: dict) -> list[dict]:
    """Every child evaluation this screen reads, with its version and staleness."""
    out = []
    for link in record.ker_links:
        child = children.get(link.evaluation_id) if link.evaluation_id else None
        out.append({
            "ker_id": link.ker_id,
            "evaluation_id": link.evaluation_id or "",
            "evaluation_version": int(getattr(child, "version", 0) or 0),
            "assessed": link.is_assessed(),
            "status_note": link.status_note(),
            "stale": _is_stale(link, child),
            "ratings_stale": bool(getattr(child, "ratings_stale", False)),
        })
    return out


def _is_stale(link, child) -> bool:
    """True when the child evaluation has moved on from what the AOP copied.

    The AOP record keeps each relationship's three ratings beside the link so
    the panel renders without loading every child. A re-assessment rewrites
    the child and leaves that copy behind, so the comparison is between the
    copy and the record \u2014 which is the only place the difference exists.
    """
    if child is None:
        return False
    if getattr(child, "ratings_stale", False):
        return True
    copied = dict(link.ratings or {})
    if not copied:
        return False
    for key, value in copied.items():
        topic = (getattr(child, "topic_results", {}) or {}).get(key)
        current = topic.rating.value if topic is not None and topic.rating else None
        if current is not None and str(value) != str(current):
            return True
    return False


def _references(record: AopEvaluationRecord, children: dict) -> list[dict]:
    """\u00a74G: what the sections above actually cite.

    Assembled from the child evaluations' article metadata, de-duplicated by
    PMCID. NH-14 narrows this further to what the AOP page itself cites; until
    it lands, this is the union of the citeable material behind the blocks on
    this screen, and says so.
    """
    seen: dict[str, dict] = {}
    for link in record.ker_links:
        child = children.get(link.evaluation_id) if link.evaluation_id else None
        for article in (getattr(child, "articles_metadata", []) or []):
            key = str(article.get("pmcid") or article.get("pmid") or
                      article.get("doi") or article.get("title") or "")
            if not key:
                continue
            entry = seen.setdefault(key, {**article, "cited_by_kers": []})
            if link.ker_id not in entry["cited_by_kers"]:
                entry["cited_by_kers"].append(link.ker_id)
    return sorted(seen.values(), key=lambda a: str(a.get("title", "")))


def build_assessment_view(record: AopEvaluationRecord, children: dict,
                          *, stale_authored: list[dict] | None = None) -> dict:
    """The whole screen, in Handbook order, from records only."""
    tables = {
        "table1": build_table1(record, children),
        "table2": build_table2(record),
        "table3": build_table3(record, children),
        "table5": build_table5(record, children),
        "table6": build_table6(record, children),
        "table7": build_table7(record, children),
    }
    rests_on = _rests_on(record, children)
    sections = []
    for number, label, topic_key in SECTION_ORDER:
        block = {
            "section": number,
            "label": label,
            "topic_key": topic_key,
            "tables": [tables[name] for name in _SECTION_TABLES.get(number, ())],
            "rests_on": rests_on,
        }
        if topic_key:
            block.update(_topic_block(record, topic_key))
        else:
            block.update({"present": True, "rating": None, "narrative": "",
                          "uncertainties": "", "statement_ids": [],
                          "references": _references(record, children)})
        sections.append(block)
    structure = validate_structure(record)
    return {
        "aop_eval_id": record.id,
        "aop_id": record.aop_id,
        "title": record.title,
        "origin": record.origin.value,
        "version": record.version,
        "snapshot_version": record.snapshot_version,
        "banner": independence_banner(),
        "source_label": source_label(record),
        "sections": sections,
        "tables": tables,
        "rests_on": rests_on,
        "stale_kers": [r for r in rests_on if r["stale"]],
        "stale_authored": list(stale_authored or []),
        "structure": structure.as_dict(),
        "ker_calls_editable_here": False,
        "ker_calls_edit_location": (
            "Each relationship is assessed on its own KER page; the calls "
            "shown here are read-only copies of that assessment."),
        "essentiality_is_the_only_rated_topic": True,
    }


#: Keys that would hold an AOP-wide confidence call if one existed. Checked by
#: name over the finished payload, because the clause is about what reaches
#: the screen and not about which function produced it.
_FORBIDDEN_KEYS = ("overall_confidence", "aop_confidence", "overall_rating",
                   "aop_rating", "overall_woe", "aop_woe", "confidence_overall",
                   "rolled_up", "rollup")


def aop_wide_call_fields(payload) -> list[str]:
    """Any AOP-wide High/Moderate/Low in this payload, by path. Empty is the rule.

    Essentiality is exempt: \u00a74B's single call IS an AOP-level confidence
    value, and it is the only one the Handbook defines.
    """
    found: list[str] = []

    def walk(node, path: str) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                here = f"{path}.{key}" if path else key
                if any(bad in key.lower() for bad in _FORBIDDEN_KEYS):
                    found.append(here)
                walk(value, here)
        elif isinstance(node, list):
            for index, item in enumerate(node):
                walk(item, f"{path}[{index}]")

    walk(payload, "")
    return found


__all__ = ["SECTION_ORDER", "aop_wide_call_fields", "build_assessment_view",
           "independence_banner", "source_label"]
```

#### `backend/api/project_items_routes.py`

```python
"""What a project holds: its AOPs, and everything else (NA-16).

``GET /projects/{project_id}/aops`` answers the question the projects screen
asks on every open \u2014 which AOPs are in this project, how far each is, and
can it be exported yet \u2014 in a fixed number of queries. The constraint is
not decoration: the obvious implementation loads each AOP payload to count its
relationships, and a project with forty AOPs then costs forty-one queries and
forty JSON parses on a screen that is opened constantly.

So: one query joins ``project_items`` to ``aop_evaluations`` and returns the
stored payload column, and the counting happens in Python over rows that are
already in hand. ``_QUERY_BUDGET`` names what that costs, and a test counts
the statements actually issued for one AOP and for twelve and asserts the two
numbers are equal.

Membership is the middleware's: both routes carry ``project_id``, so a
non-member is refused with 404 before the handler runs (``auth.install_policy_
middleware``, the ``project_id`` branch). The handler therefore does no access
check of its own, which is the point of having the table.
"""
from __future__ import annotations

import json
import logging
from collections.abc import Callable

from fastapi import APIRouter, HTTPException

from backend.assessment.aop_export_readiness import readiness_from_payload

log = logging.getLogger(__name__)

#: Statements each route issues, whatever the number of items. Named so the
#: test asserts a number somebody chose rather than whatever it does today.
QUERY_BUDGET = {"aops": 2, "items": 4}

#: The ``project_items`` kinds this route reports, with the table each resolves
#: against. ``aop_eval`` is handled on its own because it carries counts.
_ITEM_TABLES = {
    "ke_eval": ("evaluations", "id"),
    "authored_ke": ("authored_entities", "id"),
    "authored_ker": ("authored_entities", "id"),
}


def make_project_items_router(get_store: Callable[[], object]) -> APIRouter:
    router = APIRouter()

    def _store():
        store = get_store()
        if store is None:
            raise HTTPException(503, "The database is not open yet.")
        return store

    def _exists(store, project_id: str) -> None:
        if not store.conn.execute("SELECT 1 FROM projects WHERE id=?",
                                  [project_id]).fetchone():
            # The middleware has already established membership; an id that
            # is not a project at all still gets the same answer a
            # non-member's would.
            raise HTTPException(404, "Not found")

    @router.get("/projects/{project_id}/aops")
    async def project_aops(project_id: str):
        """Every AOP in this project, with its counts and export readiness."""
        store = _store()
        _exists(store, project_id)
        rows = store.conn.execute(
            "SELECT a.id, a.aop_id, a.version, a.payload, "
            "CAST(a.created_at AS VARCHAR), CAST(pi.added_at AS VARCHAR), "
            "pi.added_by "
            "FROM project_items pi JOIN aop_evaluations a "
            "ON a.id = pi.item_id "
            "WHERE pi.project_id = ? AND pi.item_kind = 'aop_eval' "
            "ORDER BY a.created_at DESC", [project_id]).fetchall()
        out = []
        for eval_id, aop_id, version, payload, created_at, added_at, added_by in rows:
            data = json.loads(payload) if isinstance(payload, str) else (payload or {})
            links = data.get("ker_links", []) or []
            done = [link for link in links
                    if link.get("status") == "done" and link.get("evaluation_id")]
            readiness = readiness_from_payload(data)
            out.append({
                "id": eval_id,
                "aop_id": aop_id,
                "origin": data.get("origin", "aopwiki"),
                "title": data.get("title", ""),
                "version": int(version),
                "created_at": str(created_at),
                "added_at": str(added_at),
                "added_by": added_by or "",
                "n_kers": len(links),
                "n_done": len(done),
                "n_key_events": len(data.get("key_events", []) or []),
                "export_ready": readiness["ready"],
                "export_blockers": readiness["blockers"],
            })
        return {"project_id": project_id, "aops": out, "count": len(out)}

    @router.get("/projects/{project_id}/items")
    async def project_items(project_id: str):
        """Everything in this project, by kind.

        One query for the join table and one per remaining kind, which is four
        statements whatever the project holds. The AOP rows come back through
        the same path the route above uses, so the two screens cannot disagree
        about how many AOPs a project has.
        """
        store = _store()
        _exists(store, project_id)
        rows = store.conn.execute(
            "SELECT item_kind, item_id, CAST(added_at AS VARCHAR), added_by "
            "FROM project_items WHERE project_id=? ORDER BY added_at DESC",
            [project_id]).fetchall()
        by_kind: dict[str, list[dict]] = {}
        for kind, item_id, added_at, added_by in rows:
            by_kind.setdefault(kind, []).append(
                {"id": item_id, "added_at": str(added_at),
                 "added_by": added_by or ""})
        titles: dict[str, str] = {}
        aop_ids = [r["id"] for r in by_kind.get("aop_eval", [])]
        if aop_ids:
            marks = ",".join("?" for _ in aop_ids)
            for item_id, title in store.conn.execute(
                    f"SELECT id, json_extract_string(payload, '$.title') "
                    f"FROM aop_evaluations WHERE id IN ({marks})",
                    aop_ids).fetchall():
                titles[item_id] = title or ""
        authored = [r["id"] for kind in ("authored_ke", "authored_ker")
                    for r in by_kind.get(kind, [])]
        if authored:
            marks = ",".join("?" for _ in authored)
            try:
                for item_id, kind, ver in store.conn.execute(
                        f"SELECT id, kind, current_ver FROM authored_entities "
                        f"WHERE id IN ({marks})", authored).fetchall():
                    titles[item_id] = f"{kind.upper()} (version {ver})"
            except Exception as exc:        # noqa: BLE001 — table not created yet
                log.debug("authored_entities unavailable: %s", exc)
        for kind, items in by_kind.items():
            for item in items:
                item["label"] = titles.get(item["id"], "")
        return {"project_id": project_id,
                "items": by_kind,
                "counts": {k: len(v) for k, v in by_kind.items()},
                "total": len(rows)}

    return router
```

### Frontend (NU-06, NU-09, NU-10, NH-17)

#### `frontend/src/components/AopAssessmentsPanel.tsx`

```tsx
/**
 * The console's "AOP assessments" tab (NU-06).
 *
 * The tab beside it lists KER assessments and is now named for what it holds;
 * before this, "Assessments" meant KERs only and an assembled AOP appeared
 * nowhere in the console at all, so the only way to reach one was to remember
 * its workspace.
 *
 * Three things this table does that the KER table next door also does, for
 * the same reasons: it filters and sorts in the browser over rows the server
 * already sent (the list is one request and is small), it states the row
 * count beside the filter so a filtered view cannot be mistaken for an empty
 * installation, and Open navigates by hash so the link can be copied.
 *
 * The status chip is NOT colour-only. Every chip carries its own words —
 * "4/6 assessed", "export ready" — because a chip whose meaning is its colour
 * is a chip that means nothing to a reader who cannot distinguish the two
 * colours, and nothing at all in a printed page.
 */
import axios from 'axios'
import { useEffect, useMemo, useState } from 'react'
import { apiError } from '../session'
import { routeHref } from '../useHashRoute'

export interface AopRow {
  id: string
  aop_id: string
  title: string
  version: number
  created_at?: string
  n_kers: number
  n_done: number
  origin?: string
  export_ready?: boolean
  export_blockers?: string[]
}

type SortKey = 'title' | 'progress' | 'created_at'

const INK = '#1f2328'
const MUTED = '#6b7178'

const cell: React.CSSProperties = {
  padding: '9px 11px', borderBottom: '1px solid #f6f7f4', fontSize: 13,
  verticalAlign: 'top',
}

const head: React.CSSProperties = {
  ...cell, fontWeight: 650, color: MUTED, fontSize: 12, textAlign: 'left',
  cursor: 'pointer', background: '#fbfbfa',
}

/** The words a chip carries, which are the chip's meaning. */
export function progressLabel(row: AopRow): string {
  if (row.n_kers === 0) return 'no relationships'
  if (row.n_done === 0) return `0/${row.n_kers} assessed`
  if (row.n_done >= row.n_kers) return `all ${row.n_kers} assessed`
  return `${row.n_done}/${row.n_kers} assessed`
}

export function readinessLabel(row: AopRow): string {
  if (row.export_ready === true) return 'export ready'
  if (row.export_ready === false) return 'not export ready'
  return 'readiness not reported'
}

function Chip({ text, tone }: { text: string; tone: 'done' | 'part' | 'none' }) {
  const background = tone === 'done' ? '#eef2ec'
    : tone === 'part' ? '#f3f1ea' : '#f6f6f6'
  return (
    <span style={{
      display: 'inline-block', padding: '2px 8px', borderRadius: 10,
      border: '1px solid #e3e5e0', background, fontSize: 11.5, color: INK,
      whiteSpace: 'nowrap',
    }}>{text}</span>
  )
}

export default function AopAssessmentsPanel({ rows, onOpen }: {
  /** Supplied by a caller that already has them; otherwise fetched here. */
  rows?: AopRow[]
  onOpen?: (id: string) => void
}) {
  const [fetched, setFetched] = useState<AopRow[] | null>(rows ?? null)
  const [error, setError] = useState('')
  const [filter, setFilter] = useState('')
  const [sort, setSort] = useState<SortKey>('created_at')

  useEffect(() => {
    if (rows) { setFetched(rows); return }
    let live = true
    axios.get('/api/aops')
      .then((r) => { if (live) setFetched(Array.isArray(r.data) ? r.data : []) })
      .catch((e) => { if (live) setError(apiError(e)) })
    return () => { live = false }
  }, [rows])

  const all = fetched ?? []
  const shown = useMemo(() => {
    const needle = filter.trim().toLowerCase()
    const matched = needle
      ? all.filter((r) => `${r.title} ${r.aop_id} ${r.id}`.toLowerCase()
        .includes(needle))
      : all.slice()
    matched.sort((a, b) => {
      if (sort === 'title') return a.title.localeCompare(b.title)
      if (sort === 'progress') {
        const ratio = (r: AopRow) => (r.n_kers ? r.n_done / r.n_kers : -1)
        return ratio(b) - ratio(a)
      }
      return String(b.created_at ?? '').localeCompare(String(a.created_at ?? ''))
    })
    return matched
  }, [all, filter, sort])

  if (error) {
    return <p style={{ color: '#8a2b2b', fontSize: 13 }}>{error}</p>
  }
  if (fetched === null) {
    return <p style={{ color: MUTED, fontSize: 13 }}>Loading AOP assessments…</p>
  }

  return (
    <div>
      <div style={{ display: 'flex', gap: 10, alignItems: 'center',
        marginBottom: 10, flexWrap: 'wrap' }}>
        <input
          aria-label="Filter AOP assessments"
          placeholder="Filter by title or AOP number"
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          style={{ padding: '6px 9px', border: '1px solid #e3e5e0',
            borderRadius: 6, fontSize: 13, minWidth: 260 }}
        />
        <span style={{ fontSize: 12.5, color: MUTED }} data-testid="aop-row-count">
          {shown.length} of {all.length} shown
        </span>
      </div>

      <table style={{ width: '100%', borderCollapse: 'collapse',
        background: 'white' }}>
        <thead>
          <tr>
            <th style={head} onClick={() => setSort('title')}>AOP</th>
            <th style={head} onClick={() => setSort('progress')}>Relationships</th>
            <th style={head}>Export</th>
            <th style={head} onClick={() => setSort('created_at')}>Started</th>
            <th style={{ ...head, cursor: 'default' }}>&nbsp;</th>
          </tr>
        </thead>
        <tbody>
          {shown.map((row) => (
            <tr key={row.id} data-testid="aop-row">
              <td style={cell}>
                <span style={{ fontFamily: 'ui-monospace, monospace' }}>
                  {row.origin === 'user' ? 'Authored here' : `AOP ${row.aop_id}`}
                </span>
                {' · '}{row.title || '(untitled)'}
                <div style={{ color: MUTED, fontSize: 11.5 }}>
                  version {row.version}
                </div>
              </td>
              <td style={cell}>
                <Chip
                  text={progressLabel(row)}
                  tone={row.n_kers && row.n_done >= row.n_kers ? 'done'
                    : row.n_done ? 'part' : 'none'}
                />
              </td>
              <td style={cell}>
                <Chip
                  text={readinessLabel(row)}
                  tone={row.export_ready ? 'done' : 'none'}
                />
              </td>
              <td style={{ ...cell, color: MUTED, fontSize: 12 }}>
                {(row.created_at ?? '').slice(0, 10)}
              </td>
              <td style={cell}>
                <a
                  href={routeHref('aop', row.id)}
                  onClick={() => onOpen?.(row.id)}
                  style={{ fontSize: 12.5, color: '#3f464c', fontWeight: 600 }}
                >Open</a>
              </td>
            </tr>
          ))}
          {shown.length === 0 && (
            <tr><td style={{ ...cell, color: MUTED }} colSpan={5}>
              {all.length === 0
                ? 'No AOP has been assembled in a project you can open.'
                : 'No AOP matches this filter.'}
            </td></tr>
          )}
        </tbody>
      </table>
    </div>
  )
}
```

#### `frontend/src/components/ProjectAopControls.tsx`

```tsx
/**
 * Projects, AOPs and the privacy controls on both (NU-10).
 *
 * The backend halves are NA-05 (what a project holds), NP-01 and NP-02 (the
 * levels and who they admit). This module is the interface over them, and it
 * is deliberately one module: a visibility control drawn in three screens
 * with three wordings is three different promises about the same setting.
 *
 * Two rules the components below are built around:
 *
 * * **A level is written out, never signalled by colour alone.** The badge
 *   carries the level and what it means for a reader; a coloured dot would
 *   mean nothing to half of a printed page and to anybody who cannot
 *   distinguish the two colours.
 * * **The Evidence bank notice travels with the control** (NP-04). A project
 *   marked private still contributes its statements to the shared bank, and
 *   the moment to say so is where somebody chooses the level and where they
 *   create the project, not in a page they will read afterwards.
 */
import { useState } from 'react'

const MUTED = '#6b7178'
const RULE = '#e9ebe6'

export type ProjectVisibility = 'private' | 'platform' | 'public'
export type ComponentVisibility = 'inherit' | ProjectVisibility

/** NP-04, in one sentence that every surface uses unchanged. */
export const BANK_NOTICE =
  'Statements extracted and validated in this project become shared evidence '
  + 'in the Evidence bank, visible to all users. The papers and mechanisms a '
  + 'private project reads therefore become visible through the bank.'

/** The labels NP-01 defines, as the server states them. */
export const LEVEL_LABEL: Record<ComponentVisibility, string> = {
  private: 'Private \u2014 members of this project only',
  platform: 'Platform \u2014 every approved user may read; only members may write',
  public: 'Public \u2014 readable without signing in',
  inherit: 'Inherit \u2014 whatever the project is set to',
}

export function BankNotice() {
  return (
    <p data-testid="bank-notice" style={{ fontSize: 11.5, color: MUTED,
      margin: '6px 0 0', maxWidth: 520 }}>{BANK_NOTICE}</p>
  )
}

export function VisibilityBadge({ level }: { level: ComponentVisibility }) {
  return (
    <span data-testid="visibility-badge" data-level={level} style={{
      display: 'inline-block', padding: '2px 8px', borderRadius: 10,
      border: `1px solid ${RULE}`, background: '#fbfbfa', fontSize: 11.5,
    }}>{LEVEL_LABEL[level]}</span>
  )
}

/**
 * The control itself.
 *
 * `public` is a tool administrator's to set (NP-06), so a non-administrator
 * sees the option disabled with the reason beside it rather than an option
 * that fails on save. A component set more openly than its project needs an
 * explicit confirmation (NP-05), and the confirmation is sent with the change
 * so the server records who gave it.
 */
export function VisibilityControl({ scope, level, parentLevel, isAdmin, onChange }: {
  scope: 'project' | 'component'
  level: ComponentVisibility
  parentLevel?: ProjectVisibility
  isAdmin?: boolean
  onChange: (level: ComponentVisibility, confirmMoreOpen: boolean) => void
}) {
  const levels: ComponentVisibility[] = scope === 'project'
    ? ['private', 'platform', 'public']
    : ['inherit', 'private', 'platform', 'public']
  const openness = { private: 0, platform: 1, public: 2 }
  const [pending, setPending] = useState<ComponentVisibility | null>(null)

  const moreOpen = (next: ComponentVisibility) =>
    scope === 'component' && next !== 'inherit' && parentLevel
      ? openness[next] > openness[parentLevel] : false

  function choose(next: ComponentVisibility) {
    if (moreOpen(next)) { setPending(next); return }
    onChange(next, false)
  }

  return (
    <div data-testid={`visibility-control-${scope}`}>
      <label style={{ fontSize: 12.5, fontWeight: 600 }}
        htmlFor={`visibility-${scope}`}>Who may read this</label>
      <select
        id={`visibility-${scope}`}
        value={level}
        onChange={(e) => choose(e.target.value as ComponentVisibility)}
        style={{ display: 'block', marginTop: 4, padding: '5px 8px',
          fontSize: 12.5, border: `1px solid ${RULE}`, borderRadius: 6 }}
      >
        {levels.map((l) => (
          <option key={l} value={l}
            disabled={l === 'public' && !isAdmin}>
            {LEVEL_LABEL[l]}{l === 'public' && !isAdmin
              ? ' \u2014 a tool administrator sets this' : ''}
          </option>
        ))}
      </select>
      <div style={{ marginTop: 6 }}><VisibilityBadge level={level} /></div>
      {pending && (
        <div data-testid="more-open-confirmation" style={{ marginTop: 6,
          fontSize: 12, background: '#f7f3ea', padding: 8, borderRadius: 6 }}>
          This would make one component more open ({LEVEL_LABEL[pending]}) than
          the project it sits in ({LEVEL_LABEL[parentLevel ?? 'private']}). That
          is allowed, and it is recorded against your name.
          <div style={{ marginTop: 6, display: 'flex', gap: 8 }}>
            <button onClick={() => { onChange(pending, true); setPending(null) }}>
              Confirm and record
            </button>
            <button onClick={() => setPending(null)}>Cancel</button>
          </div>
        </div>
      )}
      <BankNotice />
    </div>
  )
}

export interface ProjectOption { id: string; name: string }

/** The project a new AOP will belong to. Chosen, never defaulted silently. */
export function ProjectSelector({ projects, value, onChange, label }: {
  projects: ProjectOption[]
  value: string
  onChange: (id: string) => void
  label?: string
}) {
  return (
    <div data-testid="project-selector">
      <label htmlFor="aop-project" style={{ fontSize: 12.5, fontWeight: 600 }}>
        {label ?? 'Project this AOP belongs to'}
      </label>
      <select id="aop-project" value={value}
        onChange={(e) => onChange(e.target.value)}
        style={{ display: 'block', marginTop: 4, padding: '5px 8px',
          fontSize: 12.5, border: `1px solid ${RULE}`, borderRadius: 6 }}>
        <option value="">Choose a project…</option>
        {projects.map((p) => (
          <option key={p.id} value={p.id}>{p.name}</option>
        ))}
      </select>
      {!value && (
        <p style={{ fontSize: 11.5, color: MUTED, margin: '4px 0 0' }}>
          An AOP belongs to a project; it is who may open it afterwards.
        </p>
      )}
    </div>
  )
}

export interface AopChip { id: string; aop_id: string; title: string;
  n_done: number; n_kers: number; origin?: string }

/** What a project card says it holds. */
export function AopChips({ aops, onOpen }: {
  aops: AopChip[]
  onOpen?: (id: string) => void
}) {
  if (aops.length === 0) {
    return <span data-testid="aop-chips-empty" style={{ fontSize: 11.5,
      color: MUTED }}>No AOP in this project yet.</span>
  }
  return (
    <span data-testid="aop-chips">
      {aops.map((a) => (
        <button key={a.id} data-testid="aop-chip" onClick={() => onOpen?.(a.id)}
          title={a.title} style={{
            marginRight: 6, padding: '2px 8px', borderRadius: 10,
            border: `1px solid ${RULE}`, background: '#fbfbfa', fontSize: 11.5,
            cursor: onOpen ? 'pointer' : 'default',
          }}>
          {a.origin === 'user' ? 'Authored here' : `AOP ${a.aop_id}`}
          {' \u00b7 '}{a.n_done}/{a.n_kers} assessed
        </button>
      ))}
    </span>
  )
}

/** Move an AOP to another project. The move is explicit and names both ends. */
export function MoveToProject({ aop, projects, currentProjectId, onMove }: {
  aop: AopChip
  projects: ProjectOption[]
  currentProjectId: string
  onMove: (aopEvalId: string, toProjectId: string) => void
}) {
  const [target, setTarget] = useState('')
  const others = projects.filter((p) => p.id !== currentProjectId)
  return (
    <div data-testid="move-to-project" style={{ display: 'flex', gap: 8,
      alignItems: 'center' }}>
      <label htmlFor={`move-${aop.id}`} style={{ fontSize: 12 }}>
        Move to project
      </label>
      <select id={`move-${aop.id}`} value={target}
        onChange={(e) => setTarget(e.target.value)}
        style={{ fontSize: 12, padding: '4px 6px' }}>
        <option value="">Choose…</option>
        {others.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
      </select>
      <button disabled={!target} onClick={() => target && onMove(aop.id, target)}>
        Move
      </button>
      {others.length === 0 && (
        <span style={{ fontSize: 11.5, color: MUTED }}>
          You are a member of no other project.
        </span>
      )}
    </div>
  )
}
```

#### `frontend/src/components/aop/HandbookAssessment.tsx`

```tsx
/**
 * The AOP assessment screen, in Handbook order 4A\u20134G (NH-17).
 *
 * The order, the tables and the staleness all come from the server
 * (`GET /aop/{id}/assessment`): \u00a74's order is a Handbook fact, and a screen
 * that assembled its own sections would eventually assemble them in a
 * different order without anyone noticing.
 *
 * Two rules this component is built around, both of which a future edit will
 * otherwise undo because in each case the missing thing looks like an
 * oversight:
 *
 * 1. **No AOP-wide confidence call is drawn.** \u00a74C integrates the component
 *    calls in narrative. Every confidence value on this screen belongs either
 *    to one relationship (marked `data-ker`) or to essentiality, which \u00a74B
 *    places at AOP level and which is the only AOP-level call the Handbook
 *    defines. A test asserts exactly that over the DOM.
 * 2. **A KER call is read-only here.** Each row says where it is editable.
 *    An editable copy at AOP level is a second verdict with no rubric
 *    behind it.
 */
import { useEffect, useState } from 'react'
import axios from 'axios'
import { apiError } from '../../session'

const INK = '#1f2328'
const MUTED = '#6b7178'
const RULE = '#e9ebe6'

export interface Provenance {
  ker_id: string
  evaluation_id: string
  evaluation_version: number
  assessed: boolean
  status_note: string
  stale?: boolean
}

export interface AssessmentTable {
  id: string
  title: string
  anchor: string
  rows: Record<string, unknown>[]
  key_events?: { id: string; title: string; role: string }[]
  note?: string
  essentiality_call?: string
}

export interface AssessmentSection {
  section: string
  label: string
  topic_key: string
  rating: string | null
  narrative: string
  uncertainties: string
  tables: AssessmentTable[]
  rests_on: Provenance[]
  references?: Record<string, unknown>[]
}

export interface AssessmentView {
  aop_eval_id: string
  aop_id: string
  title: string
  banner: { text: string; source: string }
  source_label: { label: string; source: string }
  sections: AssessmentSection[]
  tables: Record<string, AssessmentTable>
  rests_on: Provenance[]
  stale_kers: Provenance[]
  stale_authored: Record<string, unknown>[]
  ker_calls_edit_location: string
}

const card: React.CSSProperties = {
  border: `1px solid ${RULE}`, borderRadius: 8, padding: '14px 16px',
  marginBottom: 14, background: 'white',
}

function RestsOn({ entries }: { entries: Provenance[] }) {
  const assessed = entries.filter((e) => e.evaluation_id)
  return (
    <div data-testid="rests-on" style={{ fontSize: 11.5, color: MUTED,
      marginTop: 8, borderTop: `1px dashed ${RULE}`, paddingTop: 6 }}>
      {assessed.length === 0
        ? 'This block rests on no relationship assessment yet.'
        : (<>Rests on:{' '}
          {assessed.map((e, i) => (
            <span key={e.evaluation_id} data-testid="rests-on-entry"
              data-evaluation={e.evaluation_id} data-version={e.evaluation_version}>
              {i > 0 ? '; ' : ''}
              KER {e.ker_id} \u2014 evaluation {e.evaluation_id} v{e.evaluation_version}
              {e.stale ? ' (re-assessed since; this block is stale)' : ''}
            </span>
          ))}
        </>)}
    </div>
  )
}

function Call({ value, kerId }: { value: string; kerId?: string }) {
  /** Every call on this screen names whose call it is, in the DOM. */
  return (
    <span
      data-testid={kerId ? 'ker-call' : 'essentiality-call'}
      data-rating={value}
      {...(kerId ? { 'data-ker': kerId } : { 'data-scope': 'essentiality-4B' })}
      style={{ fontWeight: 600 }}
    >{value}</span>
  )
}

function CallTable({ table }: { table: AssessmentTable }) {
  return (
    <div style={{ marginTop: 10 }} data-testid={`table-${table.id}`}>
      <strong style={{ fontSize: 13 }}>{table.title}</strong>
      <div style={{ fontSize: 11.5, color: MUTED }}>{table.anchor}</div>
      <table style={{ width: '100%', borderCollapse: 'collapse', marginTop: 6 }}>
        <thead><tr>
          {['Relationship', 'Call', 'Rationale', 'Rests on'].map((h) => (
            <th key={h} style={{ textAlign: 'left', fontSize: 11.5, color: MUTED,
              padding: '6px 8px', borderBottom: `1px solid ${RULE}` }}>{h}</th>
          ))}
        </tr></thead>
        <tbody>
          {table.rows.map((row) => {
            const kerId = String(row.ker_id ?? '')
            return (
              <tr key={kerId} data-testid="call-row">
                <td style={cellStyle}>{String(row.title ?? kerId)}</td>
                <td style={cellStyle}>
                  <Call value={String(row.call ?? 'Not Specified')} kerId={kerId} />
                  <div style={{ fontSize: 11, color: MUTED }}>
                    read-only here \u2014 {String(row.edit_note ?? '')}
                  </div>
                </td>
                <td style={cellStyle}>{String(row.rationale ?? '')}</td>
                <td style={{ ...cellStyle, fontSize: 11.5, color: MUTED }}>
                  evaluation {String(row.evaluation_id ?? '\u2014')} v
                  {String(row.evaluation_version ?? 0)}
                </td>
              </tr>
            )
          })}
          {table.rows.length === 0 && (
            <tr><td style={cellStyle} colSpan={4}>No relationship in this AOP yet.</td></tr>
          )}
        </tbody>
      </table>
    </div>
  )
}

const cellStyle: React.CSSProperties = {
  padding: '7px 8px', borderBottom: '1px solid #f6f7f4', fontSize: 12.5,
  verticalAlign: 'top', color: INK,
}

function EssentialityTable({ table }: { table: AssessmentTable }) {
  const row = (table.rows[0] ?? {}) as Record<string, unknown>
  const evidence = (row.evidence ?? []) as Record<string, unknown>[]
  return (
    <div style={{ marginTop: 10 }} data-testid="table-table2">
      <strong style={{ fontSize: 13 }}>{table.title}</strong>
      <div style={{ fontSize: 11.5, color: MUTED }}>{table.anchor}</div>
      <p style={{ fontSize: 12.5 }}>
        One call for {String(row.scope ?? 'the entire AOP')}:{' '}
        <Call value={String(row.call ?? 'Not Specified')} />
      </p>
      <p style={{ fontSize: 12.5 }}>{String(row.rationale ?? '')}</p>
      <table style={{ width: '100%', borderCollapse: 'collapse' }}>
        <thead><tr>
          {['Key event', 'Study type', 'What was manipulated', 'Observed impact']
            .map((h) => (
              <th key={h} style={{ textAlign: 'left', fontSize: 11.5, color: MUTED,
                padding: '6px 8px', borderBottom: `1px solid ${RULE}` }}>{h}</th>
            ))}
        </tr></thead>
        <tbody>
          {evidence.map((e, i) => (
            <tr key={String(e.ke_id ?? i)} data-testid="essentiality-evidence-row">
              <td style={cellStyle}>{String(e.ke_title ?? e.ke_id ?? '')}</td>
              <td style={cellStyle}>{String(e.study_type ?? '')}</td>
              <td style={cellStyle}>{String(e.what_was_manipulated ?? '')}</td>
              <td style={cellStyle}>{String(e.observed_impact ?? '')}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function ConcordanceTable({ table }: { table: AssessmentTable }) {
  const kes = table.key_events ?? []
  return (
    <div style={{ marginTop: 10, overflowX: 'auto' }} data-testid="table-table6">
      <strong style={{ fontSize: 13 }}>{table.title}</strong>
      <div style={{ fontSize: 11.5, color: MUTED }}>{table.anchor}</div>
      <table style={{ borderCollapse: 'collapse', marginTop: 6 }}>
        <thead>
          <tr>
            <th style={cellStyle}>Study</th>
            <th style={cellStyle}>Species / stressor</th>
            {kes.map((ke) => (
              <th key={ke.id} style={cellStyle}>{ke.title}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {table.rows.map((row, i) => {
            const cells = (row.cells ?? {}) as Record<string, Record<string, {
              value: string | null; reported: boolean }>>
            return (
              <tr key={i} data-testid="concordance-row">
                <td style={cellStyle}>{String(row.pmcid ?? '')}</td>
                <td style={cellStyle}>
                  {String(row.species ?? '')}{row.stressor ? ` / ${row.stressor}` : ''}
                </td>
                {kes.map((ke) => {
                  const cell = cells[ke.id] ?? {}
                  const parts = (['dose', 'time', 'incidence'] as const)
                    .map((dim) => (cell[dim]?.reported
                      ? `${dim}: ${cell[dim]?.value}` : null))
                    .filter(Boolean) as string[]
                  return (
                    <td key={ke.id} style={cellStyle} data-testid="concordance-cell">
                      {parts.length ? parts.join('; ') : 'not reported'}
                    </td>
                  )
                })}
              </tr>
            )
          })}
          {table.rows.length === 0 && (
            <tr><td style={cellStyle} colSpan={2 + kes.length}>
              No study record carries a measurement for this pathway yet.
            </td></tr>
          )}
        </tbody>
      </table>
      {table.note && (
        <p style={{ fontSize: 11.5, color: MUTED }}>{table.note}</p>
      )}
    </div>
  )
}

function FactorTable({ table }: { table: AssessmentTable }) {
  return (
    <div style={{ marginTop: 10 }} data-testid="table-table7">
      <strong style={{ fontSize: 13 }}>{table.title}</strong>
      <div style={{ fontSize: 11.5, color: MUTED }}>{table.anchor}</div>
      <table style={{ width: '100%', borderCollapse: 'collapse', marginTop: 6 }}>
        <thead><tr>
          {['Factor', 'Details', 'Effect', 'Relationships', 'References'].map((h) => (
            <th key={h} style={{ textAlign: 'left', fontSize: 11.5, color: MUTED,
              padding: '6px 8px', borderBottom: `1px solid ${RULE}` }}>{h}</th>
          ))}
        </tr></thead>
        <tbody>
          {table.rows.map((row, i) => (
            <tr key={i} data-testid="factor-row">
              <td style={cellStyle}>{String(row.factor ?? '')}</td>
              <td style={cellStyle}>{(row.details as string[] ?? []).join('; ')}</td>
              <td style={cellStyle}>
                {((row.effects ?? []) as { ker_id: string; effect: string }[])
                  .map((e) => `${e.ker_id}: ${e.effect}`).join('; ')}
              </td>
              <td style={cellStyle} data-testid="factor-kers">
                {(row.kers as string[] ?? []).join(', ')}
              </td>
              <td style={cellStyle}>{(row.references as string[] ?? []).join('; ')}</td>
            </tr>
          ))}
          {table.rows.length === 0 && (
            <tr><td style={cellStyle} colSpan={5}>
              No modulating factor has been reported for any relationship here.
            </td></tr>
          )}
        </tbody>
      </table>
    </div>
  )
}

function SummaryTable({ table }: { table: AssessmentTable }) {
  return (
    <div style={{ marginTop: 10 }} data-testid="table-table5">
      <strong style={{ fontSize: 13 }}>{table.title}</strong>
      <div style={{ fontSize: 11.5, color: MUTED }}>{table.anchor}</div>
      <table style={{ width: '100%', borderCollapse: 'collapse', marginTop: 6 }}>
        <thead><tr>
          {['Relationship', 'Biological plausibility', 'Empirical support',
            'Rests on'].map((h) => (
              <th key={h} style={{ textAlign: 'left', fontSize: 11.5, color: MUTED,
                padding: '6px 8px', borderBottom: `1px solid ${RULE}` }}>{h}</th>
            ))}
        </tr></thead>
        <tbody>
          {table.rows.map((row) => {
            const kerId = String(row.ker_id ?? '')
            return (
              <tr key={kerId} data-testid="summary-row">
                <td style={cellStyle}>{String(row.title ?? kerId)}</td>
                <td style={cellStyle}>
                  <Call value={String(row.biological_plausibility)} kerId={kerId} />
                </td>
                <td style={cellStyle}>
                  <Call value={String(row.empirical_support)} kerId={kerId} />
                </td>
                <td style={{ ...cellStyle, fontSize: 11.5, color: MUTED }}>
                  evaluation {String(row.evaluation_id ?? '\u2014')} v
                  {String(row.evaluation_version ?? 0)}
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
      {table.note && <p style={{ fontSize: 11.5, color: MUTED }}>{table.note}</p>}
    </div>
  )
}

function TableFor({ table }: { table: AssessmentTable }) {
  if (table.id === 'table2') return <EssentialityTable table={table} />
  if (table.id === 'table5') return <SummaryTable table={table} />
  if (table.id === 'table6') return <ConcordanceTable table={table} />
  if (table.id === 'table7') return <FactorTable table={table} />
  return <CallTable table={table} />
}

export default function HandbookAssessment({ view, aopEvalId }: {
  view?: AssessmentView
  aopEvalId?: string
}) {
  const [loaded, setLoaded] = useState<AssessmentView | null>(view ?? null)
  const [error, setError] = useState('')

  useEffect(() => {
    if (view || !aopEvalId) return
    let live = true
    axios.get(`/api/aop/${encodeURIComponent(aopEvalId)}/assessment`)
      .then((r) => { if (live) setLoaded(r.data as AssessmentView) })
      .catch((e) => { if (live) setError(apiError(e)) })
    return () => { live = false }
  }, [view, aopEvalId])

  if (error) return <p style={{ color: '#8a2b2b', fontSize: 13 }}>{error}</p>
  if (!loaded) return <p style={{ color: MUTED, fontSize: 13 }}>Loading the assessment…</p>

  return (
    <div data-testid="handbook-assessment">
      <p data-testid="independence-banner" style={{ ...card, fontSize: 12.5,
        background: '#fbfbfa', color: INK }}>{loaded.banner.text}</p>

      {loaded.stale_kers.length > 0 && (
        <p data-testid="stale-banner" style={{ ...card, fontSize: 12.5,
          background: '#f7f3ea' }}>
          {loaded.stale_kers.length} relationship assessment(s) have been
          re-assessed since this screen's figures were copied from them:{' '}
          {loaded.stale_kers.map((s) => `KER ${s.ker_id}`).join(', ')}. The
          blocks below still show what was assessed, not what has changed.
        </p>
      )}

      {loaded.stale_authored.length > 0 && (
        <p data-testid="stale-authored-banner" style={{ ...card, fontSize: 12.5,
          background: '#f7f3ea' }}>
          {loaded.stale_authored.length} authored element(s) have a newer
          version than the one this AOP was built against.
        </p>
      )}

      {loaded.sections.map((section) => (
        <section key={section.section} style={card}
          data-testid="handbook-section" data-section={section.section}>
          <h3 style={{ margin: 0, fontSize: 14 }}>
            <span style={{ color: MUTED }}>\u00a7{section.section}</span>{' '}
            {section.label}
          </h3>

          {section.section === '4B' && section.rating && (
            <p style={{ fontSize: 12.5, marginTop: 8 }}>
              Confidence in the essentiality data, for the whole AOP:{' '}
              <Call value={section.rating} />
            </p>
          )}

          {section.narrative
            ? <p style={{ fontSize: 12.5 }}>{section.narrative}</p>
            : <p style={{ fontSize: 12.5, color: MUTED }}>
                Not written yet.
              </p>}

          {section.uncertainties && (
            <p style={{ fontSize: 12.5 }}>
              <strong>Uncertainties.</strong> {section.uncertainties}
            </p>
          )}

          {section.tables.map((t) => <TableFor key={t.id} table={t} />)}

          {section.section === '4G' && (
            <ul style={{ fontSize: 12.5 }}>
              {(section.references ?? []).map((r, i) => (
                <li key={i} data-testid="reference">
                  {String(r.title ?? r.pmcid ?? '')}
                  {r.year ? ` (${String(r.year)})` : ''}
                </li>
              ))}
            </ul>
          )}

          <RestsOn entries={section.rests_on} />
        </section>
      ))}

      <p style={{ fontSize: 11.5, color: MUTED }}>
        {loaded.ker_calls_edit_location}
      </p>
    </div>
  )
}
```

#### `frontend/src/components/aop/AopEditPanel.tsx`

```tsx
/**
 * `AopEditPanel` \u2014 editing an AOP's details, key events and relationships
 * from a side panel (NU-09).
 *
 * The editors are the ones the authoring screen uses, moved into
 * `./editors` rather than copied: two editors for the same object drift, and
 * the one that drifts is always the one the tests do not cover.
 *
 * **The panel component is injected.** NU-02's reusable `SidePanel` \u2014 the
 * portal, the focus trap, Escape and the dirty guard \u2014 is being built in
 * the 7A lane and is not in this tree. This component therefore takes a
 * `panel` prop with the interface that task states:
 *
 *     ({ title, onClose, dirty, children, footer }) => JSX
 *
 * and falls back to a plain labelled `role="dialog"` container that is
 * explicitly NOT the real panel: it traps nothing and guards nothing, and the
 * fallback says so in the DOM so a screen running without `SidePanel` cannot
 * be mistaken for one running with it.
 *
 * Two rules the DOM carries, both of which are the task's acceptance:
 *
 * * **An entity authored here says so, everywhere.** The badge reads
 *   "user-authored in Ponder; not in AOP-Wiki", and no AOP-Wiki link is drawn
 *   for it, whatever any origin field claims.
 * * **A wiki title is read-only unless the entity is forked** (OD-14). The
 *   control is disabled and the way to edit it is to fork, which is a button
 *   that says what forking does.
 */
import { useEffect, useState } from 'react'
import axios from 'axios'
import { apiError } from '../../session'
import { BIOLOGICAL_LEVELS, type BiologicalLevel } from '../../aop/types'

const MUTED = '#6b7178'
const RULE = '#e9ebe6'

export const AUTHORED_BADGE = 'user-authored in Ponder; not in AOP-Wiki'

export interface SidePanelProps {
  title: string
  onClose: () => void
  dirty?: boolean
  children: React.ReactNode
  footer?: React.ReactNode
}

export type PanelComponent = (props: SidePanelProps) => JSX.Element

/** The stand-in used until NU-02's `SidePanel` is importable. */
export function FallbackPanel({ title, onClose, children, footer }: SidePanelProps) {
  return (
    <div role="dialog" aria-label={title} data-testid="aop-edit-panel"
      data-panel="fallback" style={{ border: `1px solid ${RULE}`,
        borderRadius: 8, padding: 16, background: 'white', maxWidth: 480 }}>
      <h3 style={{ marginTop: 0, fontSize: 14 }}>{title}</h3>
      <p data-testid="fallback-notice" style={{ fontSize: 11, color: MUTED }}>
        Drawn without the shared side panel: this container traps no focus and
        guards no unsaved edit.
      </p>
      {children}
      <div style={{ marginTop: 12 }}>{footer}</div>
      <button onClick={onClose}>Close</button>
    </div>
  )
}

export interface AuthoredEntity {
  id: string
  kind: 'ke' | 'ker'
  version: number
  etag: string
  derived_from: string
  payload: Record<string, unknown>
}

export interface EditLogEntry {
  version: number
  created_by: string
  created_at: string
  change_note: string
}

export function AuthoredBadge({ wikiId }: { wikiId?: string | null }) {
  if (wikiId) {
    return (
      <span data-testid="origin-badge" data-origin="aopwiki" style={{
        fontSize: 11.5, color: MUTED }}>
        AOP-Wiki entity {wikiId} \u2014 read here, edited by forking
      </span>
    )
  }
  return (
    <span data-testid="origin-badge" data-origin="user" style={{
      fontSize: 11.5, color: MUTED }}>{AUTHORED_BADGE}</span>
  )
}

/**
 * One structured field. A picker, never free text: a biological level or a
 * role typed by hand is a value nothing downstream can resolve, and the
 * ladder and the role list are both closed vocabularies.
 */
function Picker({ id, label, value, options, onChange, disabled }: {
  id: string
  label: string
  value: string
  options: readonly string[]
  onChange: (v: string) => void
  disabled?: boolean
}) {
  return (
    <div style={{ marginBottom: 10 }}>
      <label htmlFor={id} style={{ fontSize: 12.5, fontWeight: 600 }}>{label}</label>
      <select id={id} value={value} disabled={disabled}
        data-testid={`picker-${id}`}
        onChange={(e) => onChange(e.target.value)}
        style={{ display: 'block', marginTop: 4, padding: '5px 8px',
          fontSize: 12.5, border: `1px solid ${RULE}`, borderRadius: 6 }}>
        <option value="">Choose…</option>
        {options.map((o) => <option key={o} value={o}>{o}</option>)}
      </select>
    </div>
  )
}

export default function AopEditPanel({
  entity, wikiId, onClose, onSaved, panel: Panel = FallbackPanel, author,
}: {
  /** The authored entity being edited, or null to write a new key event. */
  entity?: AuthoredEntity | null
  /** Set when the thing on screen is an AOP-Wiki entity, not an authored one. */
  wikiId?: string | null
  onClose: () => void
  onSaved?: (entity: AuthoredEntity) => void
  panel?: PanelComponent
  /** Who is editing. Sent with the change and shown in the log. */
  author?: string
}) {
  const payload = (entity?.payload ?? {}) as Record<string, unknown>
  const structure = (payload.structure ?? {}) as Record<string, unknown>
  const [title, setTitle] = useState(String(structure.title ?? ''))
  const [description, setDescription] = useState(String(structure.description ?? ''))
  const [level, setLevel] = useState(
    String(structure.biological_organization_level ?? ''))
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [log, setLog] = useState<EditLogEntry[]>([])
  const [dirty, setDirty] = useState(false)

  const isWiki = Boolean(wikiId)

  useEffect(() => {
    if (!entity) return
    let live = true
    axios.get(`/api/authored/${entity.kind === 'ke' ? 'ke' : 'ker'}/`
      + `${encodeURIComponent(entity.id)}/versions`)
      .then((r) => { if (live) setLog(r.data?.versions ?? []) })
      .catch(() => { if (live) setLog([]) })
    return () => { live = false }
  }, [entity])

  async function forkIt() {
    setBusy(true); setError('')
    try {
      const r = await axios.post('/api/authored/ke/from-wiki', { wiki_id: wikiId })
      onSaved?.(r.data as AuthoredEntity)
    } catch (e) {
      setError(apiError(e))
    } finally { setBusy(false) }
  }

  async function save() {
    setBusy(true); setError('')
    const body = {
      title, description,
      biological_organization_level: level || null,
      custom_justification: 'Authored in Ponder.',
    }
    try {
      const r = entity
        ? await axios.put(`/api/authored/ke/${encodeURIComponent(entity.id)}`,
          body, { headers: { 'If-Match': entity.etag } })
        : await axios.post('/api/authored/ke', body)
      setDirty(false)
      onSaved?.(r.data as AuthoredEntity)
    } catch (e) {
      setError(apiError(e))
    } finally { setBusy(false) }
  }

  const footer = (
    <div style={{ display: 'flex', gap: 8 }}>
      <button onClick={save} disabled={busy || isWiki} data-testid="save">
        Save
      </button>
      {isWiki && (
        <button onClick={forkIt} disabled={busy} data-testid="fork">
          Fork to edit
        </button>
      )}
    </div>
  )

  return (
    <Panel title={entity ? 'Edit this key event' : 'A new key event'}
      onClose={onClose} dirty={dirty} footer={footer}>
      <section data-testid="section-details">
        <h4 style={{ fontSize: 12.5, margin: '6px 0' }}>Details</h4>
        <AuthoredBadge wikiId={wikiId} />
        {isWiki && (
          <p data-testid="fork-notice" style={{ fontSize: 11.5, color: MUTED }}>
            This is AOP-Wiki's entity. Editing it here creates a local copy
            that proposes a revision of it, and leaves AOP-Wiki's own record
            untouched.
          </p>
        )}
        <label htmlFor="ke-title" style={{ fontSize: 12.5, fontWeight: 600 }}>
          Title
        </label>
        <input id="ke-title" value={title} disabled={isWiki}
          onChange={(e) => { setTitle(e.target.value); setDirty(true) }}
          style={{ display: 'block', width: '100%', marginTop: 4,
            padding: '5px 8px', fontSize: 12.5 }} />
        <label htmlFor="ke-description" style={{ fontSize: 12.5,
          fontWeight: 600, marginTop: 8, display: 'block' }}>Description</label>
        <textarea id="ke-description" value={description} disabled={isWiki}
          onChange={(e) => { setDescription(e.target.value); setDirty(true) }}
          rows={4} style={{ display: 'block', width: '100%', marginTop: 4,
            fontSize: 12.5 }} />
        <Picker id="level" label="Level of biological organisation"
          value={level} options={BIOLOGICAL_LEVELS as readonly string[]}
          disabled={isWiki}
          onChange={(v) => { setLevel(v as BiologicalLevel); setDirty(true) }} />
      </section>

      <section data-testid="section-key-events">
        <h4 style={{ fontSize: 12.5, margin: '6px 0' }}>Key events</h4>
        <p style={{ fontSize: 11.5, color: MUTED }}>
          The key events this AOP holds are edited one at a time, each in its
          own version history.
        </p>
      </section>

      <section data-testid="section-relationships">
        <h4 style={{ fontSize: 12.5, margin: '6px 0' }}>Relationships</h4>
        <p style={{ fontSize: 11.5, color: MUTED }}>
          A relationship is edited the same way and carries the same badge.
        </p>
      </section>

      <section data-testid="edit-log">
        <h4 style={{ fontSize: 12.5, margin: '6px 0' }}>Edits</h4>
        {log.length === 0
          ? <p style={{ fontSize: 11.5, color: MUTED }}>No edit recorded yet.</p>
          : (
            <ul style={{ fontSize: 11.5, color: MUTED }}>
              {log.map((e) => (
                <li key={e.version} data-testid="edit-log-entry"
                  data-author={e.created_by}>
                  v{e.version} \u2014 {e.change_note} \u2014 {e.created_by}
                  {' '}({e.created_at.slice(0, 10)})
                </li>
              ))}
            </ul>
          )}
        {author && (
          <p style={{ fontSize: 11.5, color: MUTED }}>
            Saving records this edit against {author}.
          </p>
        )}
      </section>

      {error && <p role="alert" style={{ fontSize: 12.5, color: '#8a2b2b' }}>
        {error}</p>}
    </Panel>
  )
}
```

#### `frontend/src/components/aop/editors.tsx`

```tsx
/**
 * The key event and relationship editors, extracted from `AopAuthor` (NU-09).
 *
 * They were sections of the authoring screen, which meant that the only way
 * to write a key event was to be building a new AOP: an AOP already in
 * progress had no editor at all, and the `AopEditPanel` could not reuse one
 * without importing the whole authoring screen with its own submit path.
 *
 * Moved unchanged. The drafts, the blockers, the AOP-Wiki reconciliation and
 * the controlled pickers are the same code the authoring screen has always
 * run; what changed is that two screens now call it.
 */
import { useEffect, useState } from 'react'
import { apiError } from '../../session'
import { searchKeyEvents } from '../../aop/api'
import {
  BIOLOGICAL_LEVELS, WIKI_INELIGIBLE_NOTICE, kerIsWikiEligible,
  type Adjacency, type AuthoredKerLink,
  type AuthoredKeyEvent, type BiologicalLevel, type EntityOrigin, type KeRole,
  type KeSearchCandidate,
} from '../../aop/types'
import { aopWikiKeUrl } from '../../links'
import { OriginMark, WikiLink, srOnly } from './pills'

export const ROLES: { value: KeRole; label: string; explain: string }[] = [
  { value: 'MIE', label: 'MIE — molecular initiating event',
    explain: 'The molecular interaction the pathway starts at.' },
  { value: 'KE', label: 'KE — key event',
    explain: 'An intermediate measurable change.' },
  { value: 'AO', label: 'AO — adverse outcome',
    explain: 'The regulatory endpoint the pathway ends at.' },
]

export interface KeyEventDraft {
  title: string
  short_name: string
  role: KeRole | ''
  level: BiologicalLevel | ''
  origin: EntityOrigin
  aopwiki_ke_id: string | null
  custom_justification: string
  /** True once AOP-Wiki candidates were shown and the author declined them. */
  match_offered: boolean
}

export const EMPTY_DRAFT: KeyEventDraft = {
  title: '', short_name: '', role: '', level: '', origin: 'aopwiki',
  aopwiki_ke_id: null, custom_justification: '', match_offered: false,
}

/** What is still missing before this key event may be added, in plain words. */
export function keyEventBlockers(d: KeyEventDraft): string[] {
  const missing: string[] = []
  if (!d.title.trim()) missing.push('a title')
  if (!d.role) missing.push('a role (MIE, KE or AO)')
  if (!d.level) missing.push('a biological level')
  if (d.origin === 'user' && !d.custom_justification.trim()) {
    missing.push('a reason for defining this key event here rather than adopting an AOP-Wiki one')
  }
  if (d.origin === 'aopwiki' && !d.aopwiki_ke_id) {
    missing.push('an adopted AOP-Wiki key event, or the decision to define this one here')
  }
  return missing
}

export const field: React.CSSProperties = {
  width: '100%', padding: '0.45rem 0.7rem', borderRadius: 6,
  border: '1px solid #c9ccc6', fontSize: 13, boxSizing: 'border-box',
}
export const card: React.CSSProperties = {
  border: '1px solid #e4e5e0', borderRadius: 8, padding: '1rem', marginBottom: 16,
}
export const legend: React.CSSProperties = {
  fontSize: 11, letterSpacing: '0.06em', fontWeight: 700, color: '#6b7178',
  textTransform: 'uppercase', marginBottom: 6,
}

export function primary(enabled: boolean): React.CSSProperties {
  return {
    padding: '0.5rem 1rem', borderRadius: 6, fontSize: 13.5, fontWeight: 600,
    background: enabled ? '#1f2328' : '#f6f7f4', color: enabled ? 'white' : '#9aa0a6',
    border: 'none', cursor: enabled ? 'pointer' : 'not-allowed',
  }
}

export function Alert({ children }: { children: React.ReactNode }) {
  return (
    <div role="alert" style={{
      background: '#f3d0c3', border: '1px solid #e8b89a', borderRadius: 6,
      padding: '10px 14px', color: '#8d3621', fontSize: 13, marginBottom: 12,
    }}>{children}</div>
  )
}

/* ───────────────────────────── key events ───────────────────────────────── */

export function KeyEventSection({ keyEvents, onAdd, onRemove }: {
  keyEvents: AuthoredKeyEvent[]
  onAdd: (ke: AuthoredKeyEvent) => void
  onRemove: (id: string) => void
}) {
  return (
    <section style={card} aria-label="Key events">
      <div style={legend}>Key events ({keyEvents.length})</div>
      {keyEvents.length === 0 && (
        <p style={{ fontSize: 12, color: '#6b7178', margin: '0 0 10px' }}>
          None yet. Each one is placed on the same ladder the pathway screen draws, so this AOP
          lands in the stratified view with no special case.
        </p>
      )}
      {keyEvents.map((ke) => (
        <div
          key={ke.id}
          data-testid={`authored-ke-${ke.id}`}
          style={{
            display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between',
            gap: 10, borderTop: '1px solid #f0f1ee', padding: '7px 0',
          }}
        >
          <div style={{ minWidth: 0 }}>
            <div style={{ display: 'flex', gap: 6, alignItems: 'center', flexWrap: 'wrap' }}>
              <strong style={{ fontSize: 10.5, color: '#6b7178' }}>{ke.role}</strong>
              <span style={{ fontSize: 12.5, color: '#2b3136' }}>{ke.title}</span>
              <OriginMark origin={ke.origin} />
              <WikiLink
                href={aopWikiKeUrl(ke.aopwiki_ke_id, ke.origin)}
                label={`AOP-Wiki KE ${ke.aopwiki_ke_id}`}
                kind="key_event"
              />
            </div>
            <div style={{ fontSize: 11, color: '#6b7178', marginTop: 2 }}>
              {ke.level}
              {ke.match_offered && ' · an AOP-Wiki match was offered and declined'}
            </div>
            {ke.custom_justification && (
              <div style={{ fontSize: 11, color: '#4b5157', marginTop: 2, lineHeight: 1.5 }}>
                {ke.custom_justification}
              </div>
            )}
          </div>
          <button
            onClick={() => onRemove(ke.id)}
            style={{
              flexShrink: 0, fontSize: 11.5, padding: '2px 8px', borderRadius: 5,
              background: 'white', border: '1px solid #d7d9d3', color: '#8d3621',
              cursor: 'pointer',
            }}
          >Remove</button>
        </div>
      ))}
      <KeyEventEditor existing={keyEvents} onAdd={onAdd} />
    </section>
  )
}

/**
 * One key event, reconciled against AOP-Wiki before it can be added.
 *
 * Typing a title searches the wiki. Adopting a candidate is an explicit click
 * per candidate and is the only thing that replaces what was typed. Declining
 * is also explicit, and is recorded on the key event as `match_offered`.
 */
function KeyEventEditor({ existing, onAdd }: {
  existing: AuthoredKeyEvent[]
  onAdd: (ke: AuthoredKeyEvent) => void
}) {
  const [draft, setDraft] = useState<KeyEventDraft>({ ...EMPTY_DRAFT })
  const [candidates, setCandidates] = useState<KeSearchCandidate[] | null>(null)
  const [searching, setSearching] = useState(false)
  const [searchError, setSearchError] = useState<string | null>(null)

  const adopted = !!draft.aopwiki_ke_id
  const declined = draft.origin === 'user'

  // Search as the title is typed, once it is long enough to mean something.
  // Stops once the author has adopted a candidate or declined them all:
  // neither decision should be re-litigated on the next keystroke.
  useEffect(() => {
    const q = draft.title.trim()
    if (q.length < 3 || adopted || declined) { setCandidates(null); return }
    let cancelled = false
    const timer = setTimeout(() => {
      setSearching(true); setSearchError(null)
      searchKeyEvents(q)
        .then((rows) => { if (!cancelled) setCandidates(rows) })
        .catch((e) => {
          if (!cancelled) setSearchError(apiError(e, 'AOP-Wiki could not be searched.'))
        })
        .finally(() => { if (!cancelled) setSearching(false) })
    }, 350)
    return () => { cancelled = true; clearTimeout(timer) }
  }, [draft.title, adopted, declined])

  const blockers = keyEventBlockers(draft)
  const ready = blockers.length === 0

  const add = () => {
    if (!ready) return
    const id = draft.aopwiki_ke_id
      || `user:ke-${existing.length + 1}-${draft.title.trim().toLowerCase()
        .replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 40)}`
    onAdd({
      id,
      title: draft.title.trim(),
      short_name: draft.short_name.trim() || undefined,
      level: draft.level as BiologicalLevel,
      role: draft.role as KeRole,
      aopwiki_ke_id: draft.aopwiki_ke_id,
      origin: draft.origin,
      custom_justification: draft.custom_justification.trim() || null,
      match_offered: draft.match_offered,
    })
    setDraft({ ...EMPTY_DRAFT })
    setCandidates(null)
  }

  return (
    <div style={{
      borderTop: '1px solid #e4e5e0', marginTop: 10, paddingTop: 10,
    }}>
      <div style={legend}>Add a key event</div>

      <label style={{ display: 'block', marginBottom: 8 }}>
        <span style={{ fontSize: 12, color: '#3f464c' }}>Key event title</span>
        <input
          value={draft.title}
          onChange={(e) => setDraft({ ...draft, title: e.target.value })}
          placeholder="e.g. Mitochondrial dysfunction"
          style={{ ...field, marginTop: 3 }}
        />
      </label>

      {searching && (
        <div style={{ fontSize: 11.5, color: '#6b7178', marginBottom: 6 }}>Searching AOP-Wiki…</div>
      )}
      {searchError && (
        <div style={{
          fontSize: 11.5, color: '#2b3136', background: '#f8eabe', border: '1px solid #e0b73f',
          borderRadius: 6, padding: '6px 9px', marginBottom: 6, lineHeight: 1.5,
        }}>{searchError}</div>
      )}

      {adopted && (
        <div data-testid="adopted-ke" style={{
          background: '#f0f1ee', border: '1px solid #d7d9d3', borderRadius: 6,
          padding: '8px 10px', marginBottom: 8,
        }}>
          <div style={{ fontSize: 12.5, color: '#2b3136' }}>
            Adopted AOP-Wiki key event {draft.aopwiki_ke_id}
          </div>
          <button
            onClick={() => setDraft({
              ...draft, aopwiki_ke_id: null, origin: 'aopwiki', match_offered: false,
            })}
            style={{
              marginTop: 6, fontSize: 11.5, padding: '2px 8px', borderRadius: 5,
              background: 'white', border: '1px solid #d7d9d3', color: '#1f2328',
              cursor: 'pointer',
            }}
          >Choose a different key event</button>
        </div>
      )}

      {!adopted && !declined && candidates && candidates.length > 0 && (
        <div data-testid="ke-candidates" style={{ marginBottom: 8 }}>
          <div style={{ fontSize: 11.5, color: '#4b5157', marginBottom: 4, lineHeight: 1.5 }}>
            {candidates.length} existing key event{candidates.length === 1 ? '' : 's'} in AOP-Wiki
            may be the same event. Adopting one keeps this pathway comparable with the wiki;
            nothing is adopted until you click.
          </div>
          {candidates.map((c) => (
            <div key={c.guid} style={{
              display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between',
              gap: 10, borderTop: '1px solid #f6f7f4', padding: '6px 0',
            }}>
              <div style={{ minWidth: 0 }}>
                <div style={{ fontSize: 12.5, color: '#2b3136' }}>{c.title}</div>
                <div style={{ fontSize: 11, color: '#6b7178', marginTop: 1 }}>
                  {c.aop_wiki_id ? `KE ${c.aop_wiki_id}` : 'no numeric id in snapshot'}
                  {c.biological_organization_level ? ` · ${c.biological_organization_level}` : ''}
                </div>
                <div style={{ fontSize: 11, color: '#9aa0a6', fontStyle: 'italic', marginTop: 1 }}>
                  {c.match_reason}
                </div>
              </div>
              <button
                disabled={!c.aop_wiki_id}
                title={c.aop_wiki_id
                  ? undefined
                  : 'This snapshot carries no numeric identifier for the event, so it cannot '
                    + 'be adopted.'}
                onClick={() => setDraft({
                  ...draft,
                  title: c.title,
                  short_name: c.short_name || '',
                  aopwiki_ke_id: c.aop_wiki_id,
                  origin: 'aopwiki',
                  custom_justification: '',
                  match_offered: false,
                  level: levelFromWiki(c.biological_organization_level) || draft.level,
                })}
                style={{
                  flexShrink: 0, fontSize: 11.5, padding: '3px 9px', borderRadius: 5,
                  background: c.aop_wiki_id ? '#3f464c' : '#f6f7f4', border: 'none',
                  color: c.aop_wiki_id ? 'white' : '#9aa0a6',
                  cursor: c.aop_wiki_id ? 'pointer' : 'not-allowed',
                }}
              >Use this one</button>
            </div>
          ))}
          <button
            onClick={() => setDraft({ ...draft, origin: 'user', match_offered: true })}
            style={{
              marginTop: 8, fontSize: 11.5, padding: '3px 9px', borderRadius: 5,
              background: 'white', border: '1px solid #d7d9d3', color: '#3f464c',
              cursor: 'pointer',
            }}
          >None of these is the same event — define it here</button>
        </div>
      )}

      {!adopted && !declined && candidates && candidates.length === 0 && (
        <div style={{ fontSize: 11.5, color: '#3f464c', marginBottom: 8 }}>
          No existing AOP-Wiki key event matches this text.{' '}
          <button
            onClick={() => setDraft({ ...draft, origin: 'user', match_offered: false })}
            style={{
              fontSize: 11.5, padding: '2px 8px', borderRadius: 5, background: 'white',
              border: '1px solid #d7d9d3', color: '#3f464c', cursor: 'pointer',
            }}
          >Define it here</button>
        </div>
      )}

      {declined && (
        <div data-testid="custom-ke-justification" style={{ marginBottom: 8 }}>
          <div style={{ fontSize: 11.5, color: '#7d6212', marginBottom: 4, lineHeight: 1.55 }}>
            {draft.match_offered
              ? 'An AOP-Wiki match was offered and declined. That is recorded with this key '
                + 'event, so the decision stays visible in the reports and exports.'
              : 'This key event is being defined here.'}
          </div>
          <textarea
            value={draft.custom_justification}
            onChange={(e) => setDraft({ ...draft, custom_justification: e.target.value })}
            placeholder="Why no existing AOP-Wiki key event was used — this is recorded with the AOP."
            aria-label="Why this key event is defined here"
            rows={2}
            style={{ ...field, fontFamily: 'inherit', resize: 'vertical' }}
          />
          <button
            onClick={() => setDraft({
              ...draft, origin: 'aopwiki', custom_justification: '', match_offered: false,
            })}
            style={{
              marginTop: 6, fontSize: 11.5, padding: '2px 8px', borderRadius: 5,
              background: 'white', border: '1px solid #d7d9d3', color: '#3f464c',
              cursor: 'pointer',
            }}
          >Search AOP-Wiki again instead</button>
        </div>
      )}

      <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', marginBottom: 8 }}>
        <label style={{ fontSize: 12, color: '#3f464c' }}>
          Role
          <select
            value={draft.role}
            onChange={(e) => setDraft({ ...draft, role: e.target.value as KeRole | '' })}
            aria-label="Role"
            style={{ ...field, width: 'auto', marginTop: 3, marginLeft: 6 }}
          >
            <option value="">choose a role…</option>
            {ROLES.map((r) => (
              <option key={r.value} value={r.value} title={r.explain}>{r.label}</option>
            ))}
          </select>
        </label>
        <label style={{ fontSize: 12, color: '#3f464c' }}>
          Biological level
          <select
            value={draft.level}
            onChange={(e) => setDraft({
              ...draft, level: e.target.value as BiologicalLevel | '',
            })}
            aria-label="Biological level"
            style={{ ...field, width: 'auto', marginTop: 3, marginLeft: 6 }}
          >
            <option value="">choose a level…</option>
            {BIOLOGICAL_LEVELS.map((l) => <option key={l} value={l}>{l}</option>)}
          </select>
        </label>
      </div>

      <button onClick={add} disabled={!ready} style={primary(ready)}>Add key event</button>
      {!ready && (
        <p data-testid="ke-blockers" style={{
          fontSize: 11.5, color: '#6b7178', margin: '6px 0 0', lineHeight: 1.6,
        }}>
          This key event still needs {blockers.join('; ')}.
        </p>
      )}
    </div>
  )
}

/** The wiki's level word, when it is one of the ladder's. */
function levelFromWiki(value: string | null): BiologicalLevel | '' {
  const v = (value || '').trim()
  const hit = (BIOLOGICAL_LEVELS as readonly string[]).find(
    (l) => l.toLowerCase() === v.toLowerCase(),
  )
  return (hit as BiologicalLevel) || ''
}

/* ──────────────────────────── relationships ─────────────────────────────── */

export function RelationshipSection({ keyEvents, kerLinks, onAdd, onRemove }: {
  keyEvents: AuthoredKeyEvent[]
  kerLinks: AuthoredKerLink[]
  onAdd: (link: AuthoredKerLink) => void
  onRemove: (index: number) => void
}) {
  const [upstream, setUpstream] = useState('')
  const [downstream, setDownstream] = useState('')
  const [adjacency, setAdjacency] = useState<Adjacency | ''>('')
  const [title, setTitle] = useState('')

  const byId = new Map(keyEvents.map((ke) => [ke.id, ke]))
  const distinct = !!upstream && !!downstream && upstream !== downstream
  const ready = distinct && !!adjacency

  const pendingEligible = ready && kerIsWikiEligible(
    { upstream_ke_id: upstream, downstream_ke_id: downstream }, keyEvents,
  )

  const add = () => {
    if (!ready) return
    const up = byId.get(upstream)
    const down = byId.get(downstream)
    const bothWiki = up?.origin === 'aopwiki' && down?.origin === 'aopwiki'
    onAdd({
      upstream_ke_id: upstream,
      downstream_ke_id: downstream,
      adjacency: adjacency as Adjacency,
      title: title.trim() || undefined,
      // A relationship drawn here is authored here even when both of its key
      // events are the wiki's: the wiki may not relate them, and claiming it
      // does is a claim about AOP-Wiki, not about this pathway.
      origin: 'user',
      custom_justification: bothWiki
        ? 'Drawn in this AOP between two AOP-Wiki key events.'
        : 'Drawn in this AOP; at least one endpoint is authored here.',
    })
    setUpstream(''); setDownstream(''); setAdjacency(''); setTitle('')
  }

  return (
    <section style={card} aria-label="Relationships">
      <div style={legend}>Relationships ({kerLinks.length})</div>
      {kerLinks.length === 0 && (
        <p style={{ fontSize: 12, color: '#6b7178', margin: '0 0 10px' }}>
          None yet. A relationship is what gets assessed; the key events above are its endpoints.
        </p>
      )}
      {kerLinks.map((l, i) => (
        <div
          key={`${l.upstream_ke_id}->${l.downstream_ke_id}-${i}`}
          data-testid={`authored-ker-${i}`}
          style={{
            display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between',
            gap: 10, borderTop: '1px solid #f0f1ee', padding: '7px 0',
          }}
        >
          <div style={{ minWidth: 0 }}>
            <div style={{ fontSize: 12.5, color: '#2b3136' }}>
              {byId.get(l.upstream_ke_id)?.title || l.upstream_ke_id}
              {' → '}
              {byId.get(l.downstream_ke_id)?.title || l.downstream_ke_id}
            </div>
            <div style={{
              display: 'flex', gap: 6, alignItems: 'center', flexWrap: 'wrap', marginTop: 2,
            }}>
              <span style={{ fontSize: 11, color: '#6b7178' }}>{l.adjacency}</span>
              <OriginMark origin={l.origin} />
              {!kerIsWikiEligible(l, keyEvents) && (
                <span style={{ fontSize: 10.5, color: '#7d6212' }}>
                  no AOP-Wiki round-trip, excluded from the benchmark
                </span>
              )}
            </div>
          </div>
          <button
            onClick={() => onRemove(i)}
            style={{
              flexShrink: 0, fontSize: 11.5, padding: '2px 8px', borderRadius: 5,
              background: 'white', border: '1px solid #d7d9d3', color: '#8d3621',
              cursor: 'pointer',
            }}
          >Remove</button>
        </div>
      ))}

      <div style={{ borderTop: '1px solid #e4e5e0', marginTop: 10, paddingTop: 10 }}>
        <div style={legend}>Draw a relationship</div>
        <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', marginBottom: 8 }}>
          <label style={{ fontSize: 12, color: '#3f464c' }}>
            Upstream key event
            <select
              value={upstream}
              onChange={(e) => setUpstream(e.target.value)}
              aria-label="Upstream key event"
              style={{ ...field, width: 'auto', marginTop: 3, marginLeft: 6 }}
            >
              <option value="">choose…</option>
              {keyEvents.map((ke) => (
                <option key={ke.id} value={ke.id}>{ke.title}</option>
              ))}
            </select>
          </label>
          <label style={{ fontSize: 12, color: '#3f464c' }}>
            Downstream key event
            <select
              value={downstream}
              onChange={(e) => setDownstream(e.target.value)}
              aria-label="Downstream key event"
              style={{ ...field, width: 'auto', marginTop: 3, marginLeft: 6 }}
            >
              <option value="">choose…</option>
              {keyEvents.map((ke) => (
                <option key={ke.id} value={ke.id}>{ke.title}</option>
              ))}
            </select>
          </label>
        </div>

        {/* Adjacency is stated, never defaulted: the AOP-Wiki XSD makes it
            mandatory with no default, and an indirect linkage carries no
            weight-of-evidence rating, so guessing it would decide that too. */}
        <fieldset style={{
          border: '1px solid #e4e5e0', borderRadius: 6, padding: '8px 10px', marginBottom: 8,
        }}>
          <legend style={{ fontSize: 11.5, color: '#3f464c', padding: '0 4px' }}>
            Adjacency — choose one, it is not defaulted
          </legend>
          {([
            ['adjacent', 'Adjacent — these two key events are consecutive in the pathway.'],
            ['non-adjacent',
              'Non-adjacent — the pathway passes through key events between them. An indirect '
              + 'linkage carries no weight-of-evidence rating.'],
          ] as [Adjacency, string][]).map(([value, explain]) => (
            <label key={value} style={{
              display: 'flex', alignItems: 'flex-start', gap: 6, fontSize: 12,
              color: '#3f464c', marginTop: 4, lineHeight: 1.5,
            }}>
              <input
                type="radio"
                name="adjacency"
                value={value}
                checked={adjacency === value}
                onChange={() => setAdjacency(value)}
              />
              <span>{explain}</span>
            </label>
          ))}
        </fieldset>

        <label style={{ display: 'block', marginBottom: 8 }}>
          <span style={srOnly}>Relationship title</span>
          <input
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Relationship title (optional)"
            style={field}
          />
        </label>

        {ready && !pendingEligible && (
          <p data-testid="pending-ker-ineligible" style={{
            fontSize: 11.5, color: '#7d6212', background: '#fbeec2',
            border: '1px solid #f0cf6a', borderRadius: 6, padding: '6px 9px',
            margin: '0 0 8px', lineHeight: 1.55,
          }}>{WIKI_INELIGIBLE_NOTICE}</p>
        )}

        <button onClick={add} disabled={!ready} style={primary(ready)}>Add relationship</button>
        {!ready && (
          <p style={{ fontSize: 11.5, color: '#6b7178', margin: '6px 0 0', lineHeight: 1.6 }}>
            {!distinct
              ? 'Choose two different key events.'
              : 'Choose whether this relationship is adjacent or non-adjacent.'}
          </p>
        )}
      </div>
    </section>
  )
}
```

### Tests and fixtures

#### `tests/unit/test_authored_crud.py`

```python
"""Versioned CRUD for authored key events and relationships (NA-06).

The three clauses of the task, each with a test that answers it over HTTP:

* two concurrent PUTs give one 200 and one 409;
* deleting a key event that an AOP uses returns 409;
* version n stays readable after an edit.

Everything runs offline. No provider key exists in this environment, so
nothing here starts an assessment; the records are written through the API
and read back through it.
"""
from __future__ import annotations

import os
import tempfile
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

FIXTURE_SNAPSHOT = "tests/fixtures/aop/ke_components.xml"


@pytest.fixture()
def client(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
        monkeypatch.setenv("PONDER_DATA_DIR", tmp)
        monkeypatch.setenv("PONDER_AUTH", "on")
        import importlib

        import backend.api.app as app_mod
        importlib.reload(app_mod)
        with TestClient(app_mod.app) as c:
            c.app_mod = app_mod               # type: ignore[attr-defined]
            yield c


def _admin(c):
    r = c.post("/auth/login", json={"email": "lcladeira@uliege.be",
                                    "password": "adminponder"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _ke_body(title="Reduced testosterone synthesis", **kw):
    body = {
        "title": title,
        "short_name": "Reduced testosterone",
        "description": "Testosterone concentration in Leydig cells is reduced "
                       "relative to control animals of the same age.",
        "biological_organization_level": "Cellular",
        "custom_justification": "AOP-Wiki has no event for this step.",
    }
    body.update(kw)
    return body


def _create_ke(c, headers, **kw):
    r = c.post("/authored/ke", headers=headers, json=_ke_body(**kw))
    assert r.status_code == 200, r.text
    return r.json()


# ── Done when 1: two concurrent PUTs give one 200 and one 409 ────────────────

def test_two_edits_from_one_read_give_one_200_and_one_409(client):
    headers = _admin(client)
    created = _create_ke(client, headers)
    etag = created["etag"]
    assert created["version"] == 1

    first = client.put(f"/authored/ke/{created['id']}", headers={**headers,
                                                                 "If-Match": etag},
                       json=_ke_body(description="A first edit, from version 1."))
    second = client.put(f"/authored/ke/{created['id']}", headers={**headers,
                                                                  "If-Match": etag},
                        json=_ke_body(description="A second edit, also from "
                                                  "version 1."))
    assert first.status_code == 200, first.text
    assert second.status_code == 409, second.text
    assert "no longer current" in second.json()["detail"]
    assert first.json()["version"] == 2


def test_an_edit_without_if_match_is_refused_with_428(client):
    headers = _admin(client)
    created = _create_ke(client, headers)
    r = client.put(f"/authored/ke/{created['id']}", headers=headers,
                   json=_ke_body(description="No precondition."))
    assert r.status_code == 428, r.text
    assert "If-Match" in r.json()["detail"]


def test_the_losing_writer_fails_in_the_database_not_in_a_check(client):
    """The compare-and-swap is the INSERT, not the etag comparison.

    Two writers that read the same current version both pass any check the
    store could make before writing. The primary key on ``(entity_id,
    version)`` is what separates them, so this drives that path directly: the
    etag check is satisfied and the row is already taken.
    """
    from backend.store.authored_db import AuthoredStore, VersionConflict

    headers = _admin(client)
    created = _create_ke(client, headers)
    store = AuthoredStore(client.app_mod._store)
    entity_id = created["id"]
    # A writer that read version 1 while another had already written 2.
    store.conn.execute(
        "INSERT INTO authored_entity_versions (entity_id,version,payload,etag,"
        "created_at,created_by,change_note) SELECT entity_id, 2, payload, etag,"
        " created_at, created_by, 'other writer' FROM "
        "authored_entity_versions WHERE entity_id=? AND version=1", [entity_id])
    with pytest.raises(VersionConflict) as exc:
        store.update(entity_id, payload={"kind": "ke"},
                     if_match=created["etag"], by="me")
    assert "was taken" in str(exc.value) or "no longer current" in str(exc.value)


def test_two_threads_editing_the_same_entity_leave_one_version_each(client):
    """The same race through the API, run for real.

    DuckDB serialises the two statements on one connection, so the assertion
    is about the OUTCOME: whatever the interleaving, exactly one of the two
    edits is accepted from a given version, and the version history has no
    gap and no duplicate.
    """
    headers = _admin(client)
    created = _create_ke(client, headers)
    etag = created["etag"]

    def edit(note: str):
        return client.put(f"/authored/ke/{created['id']}",
                          headers={**headers, "If-Match": etag},
                          json=_ke_body(description=note))

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = [f.result() for f in
                   [pool.submit(edit, "edit A"), pool.submit(edit, "edit B")]]
    codes = sorted(r.status_code for r in results)
    assert codes == [200, 409]
    versions = client.get(f"/authored/ke/{created['id']}/versions",
                          headers=headers).json()["versions"]
    assert [v["version"] for v in versions] == [1, 2]


# ── Done when 2: deleting a KE in use returns 409 ────────────────────────────

def _aop_using(client, headers, entity_id: str, *, aop_eval_id="aop-1"):
    """Store an AOP whose key event IS the authored entity (NA-07)."""
    from backend.models.aop import (
        Adjacency,
        AopEvaluationRecord,
        AopKerLink,
        AopKeyEvent,
        KeyEventRole,
    )
    from backend.models.xsd_types import KeyEventStructure
    from backend.store.aop_db import AopStore

    def ke(local_id, title, role, level):
        return AopKeyEvent(
            structure=KeyEventStructure(id=local_id, title=title,
                                        short_name=title[:40],
                                        description="x",
                                        biological_organization_level=level),
            role=role, authored_id=(entity_id if role is KeyEventRole.MIE else ""),
            authored_version=(1 if role is KeyEventRole.MIE else 0))

    record = AopEvaluationRecord(
        id=aop_eval_id, aop_id="user:x", title="An AOP that uses it",
        key_events=[ke("k1", "Upstream", KeyEventRole.MIE, "Molecular"),
                    ke("k2", "Downstream", KeyEventRole.AO, "Organ")],
        ker_links=[AopKerLink(ker_id="r1", upstream_ke_id="k1",
                              downstream_ke_id="k2",
                              adjacency=Adjacency.ADJACENT,
                              title="Upstream leads to Downstream")])
    AopStore(client.app_mod._store).save(record)
    return record


def test_deleting_a_key_event_an_aop_uses_is_refused(client):
    headers = _admin(client)
    created = _create_ke(client, headers)
    _aop_using(client, headers, created["id"])

    r = client.delete(f"/authored/ke/{created['id']}", headers=headers)
    assert r.status_code == 409, r.text
    detail = r.json()["detail"]
    assert "aop-1" in detail
    assert "pointing at nothing" in detail
    # Still readable: a refused delete changes nothing.
    assert client.get(f"/authored/ke/{created['id']}",
                      headers=headers).status_code == 200


def test_deleting_an_unused_key_event_is_a_soft_delete(client):
    headers = _admin(client)
    created = _create_ke(client, headers)
    client.put(f"/authored/ke/{created['id']}",
               headers={**headers, "If-Match": created["etag"]},
               json=_ke_body(description="An edit before the delete."))

    r = client.delete(f"/authored/ke/{created['id']}", headers=headers)
    assert r.status_code == 200, r.text
    assert r.json()["versions_kept"] == 2
    assert client.get(f"/authored/ke/{created['id']}",
                      headers=headers).status_code == 404

    from backend.store.authored_db import AuthoredStore
    store = AuthoredStore(client.app_mod._store)
    assert store.get(created["id"], include_deleted=True)["deleted"] is True
    assert len(store.versions(created["id"])) == 2


# ── Done when 3: version n stays readable after an edit ──────────────────────

def test_an_earlier_version_is_readable_after_an_edit(client):
    headers = _admin(client)
    created = _create_ke(client, headers, title="Version one title")
    first_description = created["payload"]["structure"]["description"]

    edited = client.put(f"/authored/ke/{created['id']}",
                        headers={**headers, "If-Match": created["etag"]},
                        json=_ke_body(title="Version two title",
                                      description="Rewritten in version two."))
    assert edited.status_code == 200, edited.text

    old = client.get(f"/authored/ke/{created['id']}/versions/1", headers=headers)
    assert old.status_code == 200, old.text
    assert old.json()["payload"]["structure"]["title"] == "Version one title"
    assert old.json()["payload"]["structure"]["description"] == first_description
    assert old.json()["is_current"] is False

    current = client.get(f"/authored/ke/{created['id']}", headers=headers).json()
    assert current["version"] == 2
    assert current["payload"]["structure"]["title"] == "Version two title"


def test_the_version_list_names_who_and_when(client):
    headers = _admin(client)
    created = _create_ke(client, headers)
    client.put(f"/authored/ke/{created['id']}",
               headers={**headers, "If-Match": created["etag"]},
               json=_ke_body(description="Second."))
    versions = client.get(f"/authored/ke/{created['id']}/versions",
                          headers=headers).json()["versions"]
    assert [v["version"] for v in versions] == [1, 2]
    assert all(v["created_by"] for v in versions)
    assert versions[0]["change_note"] == "created"
    assert versions[1]["change_note"] == "edited"


# ── relationships, the same surface ──────────────────────────────────────────

def test_a_relationship_is_created_edited_and_versioned(client):
    headers = _admin(client)
    body = {"upstream_ke_id": "uke:aaa", "downstream_ke_id": "uke:bbb",
            "title": "Upstream leads to Downstream",
            "description": "The upstream change reduces the downstream one.",
            "detail_level": "Hypothetical"}
    created = client.post("/authored/ker", headers=headers, json=body)
    assert created.status_code == 200, created.text
    record = created.json()
    assert record["kind"] == "ker"
    assert record["payload"]["structure"]["upstream_ke_id"] == "uke:aaa"

    edited = client.put(f"/authored/ker/{record['id']}",
                        headers={**headers, "If-Match": record["etag"]},
                        json={**body, "description": "Edited."})
    assert edited.status_code == 200, edited.text
    assert edited.json()["version"] == 2
    assert client.get(f"/authored/ker/{record['id']}/versions/1",
                      headers=headers).json()["payload"]["structure"][
        "description"] != "Edited."


def test_a_relationship_with_one_event_at_both_ends_is_refused(client):
    headers = _admin(client)
    r = client.post("/authored/ker", headers=headers,
                    json={"upstream_ke_id": "uke:aaa",
                          "downstream_ke_id": "uke:aaa"})
    assert r.status_code == 422
    assert "both ends" in r.json()["detail"]


# ── fork ─────────────────────────────────────────────────────────────────────

def test_forking_an_authored_entity_leaves_the_original_untouched(client):
    headers = _admin(client)
    created = _create_ke(client, headers)
    forked = client.post(f"/authored/ke/{created['id']}/fork", headers=headers)
    assert forked.status_code == 200, forked.text
    copy = forked.json()
    assert copy["id"] != created["id"]
    assert copy["version"] == 1
    assert copy["derived_from"] == created["id"]
    assert copy["payload"]["structure"]["title"] == \
        created["payload"]["structure"]["title"]
    unchanged = client.get(f"/authored/ke/{created['id']}", headers=headers).json()
    assert unchanged["version"] == 1
    assert unchanged["derived_from"] == ""


# ── what an authored entity says about itself ────────────────────────────────

def test_an_authored_entity_is_marked_as_ponder_s_own(client):
    headers = _admin(client)
    created = _create_ke(client, headers)
    structure = created["payload"]["structure"]
    assert structure["source"] == "Other"
    assert structure["aop_wiki_id"] is None
    assert structure["origin"] == "custom"
    assert structure["source_internal_id"] == created["id"]


def test_an_untitled_key_event_is_refused(client):
    headers = _admin(client)
    r = client.post("/authored/ke", headers=headers, json=_ke_body(title="  "))
    assert r.status_code == 422
    assert "needs a title" in r.json()["detail"]


def test_an_unknown_entity_is_a_404(client):
    headers = _admin(client)
    assert client.get("/authored/ke/uke:nope", headers=headers).status_code == 404
    assert client.delete("/authored/ke/uke:nope",
                         headers=headers).status_code == 404
```

#### `tests/unit/test_ke_components.py`

```python
"""Key event components: the action is required, the terms are looked up (NH-12).

The two clauses the task names:

* a component without an action is rejected;
* a term the lookup did not resolve is rejected.

Both are asserted at the save path as well as at the validator, because a
rule enforced only in the editor is a rule the API does not have.
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.models.ke_components import (
    ComponentRejected,
    ComponentVocabulary,
    validate_component,
    validate_components,
    vocabulary_from_snapshot,
)

FIXTURES = Path(__file__).parent.parent / "fixtures" / "aop"


@pytest.fixture()
def snapshot():
    from backend.ingestion import AopWikiSnapshot

    return AopWikiSnapshot(FIXTURES / "ke_components.xml")


@pytest.fixture()
def vocab(snapshot):
    return vocabulary_from_snapshot(snapshot, release="fixture")


# ── the vocabulary comes from the snapshot, not from a constant ──────────────

def test_the_three_vocabularies_are_read_from_the_snapshot(vocab):
    assert vocab.size("action") == 2
    assert vocab.size("process") == 2
    assert vocab.size("object") == 2
    assert [t.name for t in vocab.actions()] == ["decreased", "increased"]


def test_a_term_resolves_by_guid_by_curie_and_by_label(vocab):
    by_guid = vocab.resolve("process", "prc-0000-4000-8000-000000000001")
    by_curie = vocab.resolve("process", "GO:0061370")
    by_label = vocab.resolve("process", "Testosterone Biosynthetic Process")
    assert by_guid is not None
    assert by_guid.term_id == by_curie.term_id == by_label.term_id
    assert by_guid.source == "GO"


# ── Done when 1: a component without an action is rejected ───────────────────

def test_a_component_without_an_action_is_rejected(vocab):
    with pytest.raises(ComponentRejected) as exc:
        validate_component({"process": "GO:0061370",
                            "object": "CHEBI:17347"}, vocab)
    assert "no action" in str(exc.value)
    assert "aop-wiki.xsd" in str(exc.value)


def test_an_empty_action_string_is_rejected_too(vocab):
    with pytest.raises(ComponentRejected):
        validate_component({"action": "   ", "process": "GO:0061370"}, vocab)


# ── Done when 2: an unresolved term is rejected ──────────────────────────────

def test_an_action_outside_the_fixed_list_is_rejected(vocab):
    with pytest.raises(ComponentRejected) as exc:
        validate_component({"action": "abolished"}, vocab)
    assert "not an action in the loaded AOP-Wiki release" in str(exc.value)


def test_a_model_emitted_curie_that_resolves_to_nothing_is_rejected(vocab):
    with pytest.raises(ComponentRejected) as exc:
        validate_component({"action": "decreased",
                            "process": "GO:9999999"}, vocab)
    assert "did not resolve" in str(exc.value)
    assert "never from text a model wrote" in str(exc.value)


def test_an_object_that_resolves_to_nothing_is_rejected(vocab):
    with pytest.raises(ComponentRejected):
        validate_component({"action": "decreased",
                            "object": "CHEBI:00000"}, vocab)


def test_a_resolved_component_keeps_the_identifier_and_the_label(vocab):
    component = validate_component(
        {"action": "decreased", "process": "GO:0061370",
         "object": "CHEBI:17347"}, vocab)
    assert component.action.name == "decreased"
    assert component.process.source_id == "GO:0061370"
    assert component.object.name == "testosterone"
    assert component.label() == ("testosterone, testosterone biosynthetic "
                                 "process, decreased")


def test_one_bad_component_refuses_the_whole_list(vocab):
    with pytest.raises(ComponentRejected) as exc:
        validate_components([{"action": "decreased"},
                             {"process": "GO:0061370"}], vocab)
    assert str(exc.value).startswith("Component 2:")


def test_an_empty_vocabulary_resolves_nothing(vocab):
    empty = ComponentVocabulary(release="")
    with pytest.raises(ComponentRejected):
        validate_component({"action": "decreased"}, empty)


# ── the same two rules, at the save path ─────────────────────────────────────

@pytest.fixture()
def client(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
        monkeypatch.setenv("PONDER_DATA_DIR", tmp)
        monkeypatch.setenv("PONDER_AUTH", "on")
        import importlib

        import backend.api.app as app_mod
        importlib.reload(app_mod)
        from backend.ingestion import AopWikiSnapshot

        app_mod._snapshot = AopWikiSnapshot(FIXTURES / "ke_components.xml")
        with TestClient(app_mod.app) as c:
            app_mod._snapshot = AopWikiSnapshot(FIXTURES / "ke_components.xml")
            c.app_mod = app_mod               # type: ignore[attr-defined]
            yield c


def _admin(c):
    r = c.post("/auth/login", json={"email": "lcladeira@uliege.be",
                                    "password": "adminponder"})
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _body(components):
    return {"title": "Reduced testosterone synthesis",
            "short_name": "Reduced testosterone",
            "description": "Leydig cells produce less testosterone.",
            "biological_organization_level": "Cellular",
            "components": components}


def test_the_save_path_accepts_a_resolved_component(client):
    headers = _admin(client)
    r = client.post("/authored/ke", headers=headers,
                    json=_body([{"action": "decreased",
                                 "process": "GO:0061370",
                                 "object": "CHEBI:17347"}]))
    assert r.status_code == 200, r.text
    stored = r.json()["payload"]["event_components"]
    assert stored[0]["action"]["term_id"] == "act-0000-4000-8000-000000000001"
    assert stored[0]["process"]["source_id"] == "GO:0061370"


def test_the_save_path_rejects_a_component_without_an_action(client):
    headers = _admin(client)
    r = client.post("/authored/ke", headers=headers,
                    json=_body([{"process": "GO:0061370"}]))
    assert r.status_code == 422, r.text
    assert "no action" in r.json()["detail"]


def test_the_save_path_rejects_an_unresolved_term(client):
    headers = _admin(client)
    r = client.post("/authored/ke", headers=headers,
                    json=_body([{"action": "decreased",
                                 "process": "GO:1234567"}]))
    assert r.status_code == 422, r.text
    assert "did not resolve" in r.json()["detail"]


def test_the_picker_reads_the_fixed_action_list(client):
    headers = _admin(client)
    r = client.get("/authored/components/vocabulary", headers=headers)
    assert r.status_code == 200, r.text
    payload = r.json()
    assert [a["name"] for a in payload["actions"]] == ["decreased", "increased"]
    assert payload["process_terms"] == 2
    assert payload["object_terms"] == 2
```

#### `tests/unit/test_modularity_lint.py`

```python
"""The modularity lint, and the sign-off it blocks (NH-04).

The task names four key event rules and one relationship rule, and one
acceptance clause: an unresolved flag blocks Ponder sign-off.
"""
from __future__ import annotations

import pytest

from backend.assessment.modularity_lint import (
    LintRule,
    SignOffBlocked,
    assert_sign_off_allowed,
    lint_key_event,
    lint_relationship,
)


def _rules(report):
    return {flag.rule for flag in report.flags}


def test_a_description_naming_another_key_event_is_flagged():
    report = lint_key_event("This event follows KE 386 in the pathway.")
    assert LintRule.NAMES_OTHER_EVENTS in _rules(report)
    assert report.flags[0].quote.upper().startswith("KE")


def test_a_description_naming_an_aop_is_flagged():
    report = lint_key_event("Characterised while assembling AOP 42.")
    assert LintRule.NAMES_OTHER_EVENTS in _rules(report)


def test_mie_or_ao_wording_is_flagged():
    report = lint_key_event("This is the molecular initiating event of the "
                            "pathway.")
    assert LintRule.MIE_AO_WORDING in _rules(report)


def test_stressor_framing_is_flagged():
    report = lint_key_event("Testosterone falls following exposure to "
                            "ketoconazole.")
    assert LintRule.STRESSOR_FRAMING in _rules(report)


def test_threshold_wording_is_flagged():
    report = lint_key_event("A decrease is considered relevant above the "
                            "threshold of 10 mg/kg.")
    assert LintRule.THRESHOLD_WORDING in _rules(report)


def test_a_modular_description_is_clean():
    report = lint_key_event(
        "Testosterone concentration in Leydig cells is reduced relative to "
        "controls of the same age and strain.",
        title="Reduced testosterone synthesis")
    assert report.flags == []
    assert report.clean() is True


def test_a_relationship_naming_a_third_event_is_flagged():
    report = lint_relationship(
        "Reduced testosterone lowers spermatocyte number, and Impaired "
        "fertility follows from that.",
        upstream_title="Reduced testosterone",
        downstream_title="Reduced spermatocyte number",
        other_event_titles=["Impaired fertility"])
    assert LintRule.OUTSIDE_THE_PAIR in _rules(report)


def test_a_relationship_citing_a_numbered_key_event_is_flagged():
    report = lint_relationship("Shown to depend on KE 386 as well.",
                               upstream_title="A", downstream_title="B")
    assert LintRule.OUTSIDE_THE_PAIR in _rules(report)


def test_a_relationship_about_its_own_pair_is_clean():
    report = lint_relationship(
        "A sustained fall in testosterone reduces the number of spermatocytes "
        "surviving meiosis.",
        upstream_title="Reduced testosterone",
        downstream_title="Reduced spermatocyte number",
        other_event_titles=["Impaired fertility"])
    assert report.flags == []


# ── Done when: an unresolved flag blocks Ponder sign-off ─────────────────────

def test_an_unresolved_flag_blocks_sign_off():
    report = lint_key_event("Follows KE 386 in the pathway.")
    with pytest.raises(SignOffBlocked) as exc:
        assert_sign_off_allowed(report)
    assert "modularity flag" in str(exc.value)
    assert LintRule.NAMES_OTHER_EVENTS.value in str(exc.value)


def test_an_answered_flag_does_not_block_sign_off():
    from backend.assessment.modularity_lint import LintFlag

    report = lint_key_event("Follows KE 386 in the pathway.")
    report.flags = [LintFlag(rule=f.rule, quote=f.quote, message=f.message,
                             resolution="Named as a contrast, not a dependency.")
                    for f in report.flags]
    assert_sign_off_allowed(report)          # does not raise
    assert report.clean() is True


def test_a_clean_record_signs_off():
    assert_sign_off_allowed(lint_key_event("A measurable fall in testosterone."))


# ── the lint travels with the authored record ────────────────────────────────

def test_the_save_path_stores_the_flags_and_the_answers():
    from backend.models.authored import AuthoredKeIn, build_ke_payload, report_from_payload
    from backend.models.ke_components import ComponentVocabulary

    body = AuthoredKeIn(title="Reduced testosterone",
                        description="Follows KE 386 in the pathway.")
    payload = build_ke_payload("uke:1", body,
                               vocabulary=ComponentVocabulary(release="x"))
    assert payload["modularity"]["unresolved"] == 1

    answered = AuthoredKeIn(
        title="Reduced testosterone",
        description="Follows KE 386 in the pathway.",
        flag_resolutions={LintRule.NAMES_OTHER_EVENTS.value:
                          "Cited as a contrast; this event does not depend on it."})
    payload2 = build_ke_payload("uke:1", answered,
                                vocabulary=ComponentVocabulary(release="x"))
    assert payload2["modularity"]["unresolved"] == 0
    assert report_from_payload(payload2).clean() is True
```

#### `tests/unit/test_aop_structure_rules.py`

```python
"""Structural validation of an assembled AOP (NH-03).

One fixture per rule, each breaking exactly that rule, and one valid fixture
that produces no violation at all \u2014 which is the harder half: a validator
nobody can satisfy gets switched off.

The fixtures are built in code rather than as XML because the rules are about
the ASSEMBLED record, and the assembly is what an author produces in Ponder.
"""
from __future__ import annotations

import pytest

from backend.assessment.aop_structure_rules import (
    Severity,
    validate_structure,
)
from backend.models.aop import (
    Adjacency,
    AopEvaluationRecord,
    AopKerLink,
    AopKeyEvent,
    KeyEventRole,
)
from backend.models.xsd_types import KeyEventStructure


def ke(ke_id: str, title: str, role: KeyEventRole, level: str | None) -> AopKeyEvent:
    return AopKeyEvent(
        structure=KeyEventStructure(
            id=ke_id, title=title, short_name=title[:40],
            description=f"{title}, described.",
            biological_organization_level=level),
        role=role)


def link(ker_id: str, up: AopKeyEvent, dn: AopKeyEvent, *,
         title: str | None = None) -> AopKerLink:
    return AopKerLink(
        ker_id=ker_id, upstream_ke_id=up.id, downstream_ke_id=dn.id,
        adjacency=Adjacency.ADJACENT,
        title=title if title is not None else f"{up.title} leads to {dn.title}")


def record(kes, links, *, title="Enzyme inhibition leading to reduced fertility",
           short_name="Enzyme inhibition to infertility") -> AopEvaluationRecord:
    return AopEvaluationRecord(id="aop-eval-1", aop_id="42", title=title,
                               short_name=short_name,
                               key_events=kes, ker_links=links)


def _valid():
    mie = ke("k1", "Inhibition of CYP17", KeyEventRole.MIE, "Molecular")
    mid = ke("k2", "Reduced testosterone synthesis", KeyEventRole.KE, "Cellular")
    ao = ke("k3", "Impaired fertility", KeyEventRole.AO, "Individual")
    return record([mie, mid, ao],
                  [link("r1", mie, mid), link("r2", mid, ao)])


# ── the valid fixture ────────────────────────────────────────────────────────

def test_a_valid_aop_produces_no_violation():
    report = validate_structure(_valid())
    assert report.violations == []
    assert report.valid() is True


# ── one failing fixture per rule ─────────────────────────────────────────────

def test_a_key_event_off_the_mie_to_ao_path_is_flagged():
    mie = ke("k1", "Inhibition of CYP17", KeyEventRole.MIE, "Molecular")
    mid = ke("k2", "Reduced testosterone synthesis", KeyEventRole.KE, "Cellular")
    ao = ke("k3", "Impaired fertility", KeyEventRole.AO, "Individual")
    stranded = ke("k4", "Altered liver weight", KeyEventRole.KE, "Organ")
    report = validate_structure(record([mie, mid, ao, stranded],
                                       [link("r1", mie, mid), link("r2", mid, ao)]))
    assert report.rules_fired() == {"path"}
    violation = report.errors()[0]
    assert violation.elements == ("k4",)
    assert "do not lie on a path" in violation.message


def test_a_cycle_is_flagged():
    mie = ke("k1", "Inhibition of CYP17", KeyEventRole.MIE, "Molecular")
    mid = ke("k2", "Reduced testosterone synthesis", KeyEventRole.KE, "Cellular")
    ao = ke("k3", "Impaired fertility", KeyEventRole.AO, "Individual")
    links = [link("r1", mie, mid), link("r2", mid, ao), link("r3", ao, mid)]
    report = validate_structure(record([mie, mid, ao], links))
    assert "cycle" in report.rules_fired()
    assert "loop" in [v for v in report.errors() if v.rule == "cycle"][0].message


def test_two_initiating_events_whose_branches_never_meet_are_flagged():
    mie1 = ke("k1", "Inhibition of CYP17", KeyEventRole.MIE, "Molecular")
    mie2 = ke("k2", "Activation of AhR", KeyEventRole.MIE, "Molecular")
    ao1 = ke("k3", "Impaired fertility", KeyEventRole.AO, "Individual")
    ao2 = ke("k4", "Hepatic steatosis", KeyEventRole.AO, "Organ")
    report = validate_structure(record(
        [mie1, mie2, ao1, ao2],
        [link("r1", mie1, ao1), link("r2", mie2, ao2)]))
    assert "divergence" in report.rules_fired()
    assert "convergence" in report.rules_fired()


def test_two_outcomes_sharing_an_upstream_event_are_not_flagged():
    mie = ke("k1", "Inhibition of CYP17", KeyEventRole.MIE, "Molecular")
    mid = ke("k2", "Reduced testosterone synthesis", KeyEventRole.KE, "Cellular")
    ao1 = ke("k3", "Impaired fertility", KeyEventRole.AO, "Individual")
    ao2 = ke("k4", "Reduced population growth", KeyEventRole.AO, "Population")
    report = validate_structure(record(
        [mie, mid, ao1, ao2],
        [link("r1", mie, mid), link("r2", mid, ao1), link("r3", mid, ao2)]))
    assert report.violations == []


def test_a_key_event_with_no_level_is_flagged():
    mie = ke("k1", "Inhibition of CYP17", KeyEventRole.MIE, "Molecular")
    mid = ke("k2", "Reduced testosterone synthesis", KeyEventRole.KE, None)
    ao = ke("k3", "Impaired fertility", KeyEventRole.AO, "Individual")
    report = validate_structure(record([mie, mid, ao],
                                       [link("r1", mie, mid), link("r2", mid, ao)]))
    assert report.rules_fired() == {"level"}
    assert "states no level" in report.errors()[0].message


def test_an_adverse_outcome_below_organ_level_is_flagged():
    mie = ke("k1", "Inhibition of CYP17", KeyEventRole.MIE, "Molecular")
    ao = ke("k2", "Reduced testosterone synthesis", KeyEventRole.AO, "Cellular")
    report = validate_structure(record([mie, ao], [link("r1", mie, ao)]))
    assert report.rules_fired() == {"level"}
    assert "organ level or above" in report.errors()[0].message


def test_a_relationship_not_titled_x_leads_to_y_is_flagged():
    mie = ke("k1", "Inhibition of CYP17", KeyEventRole.MIE, "Molecular")
    ao = ke("k2", "Impaired fertility", KeyEventRole.AO, "Individual")
    report = validate_structure(record(
        [mie, ao], [link("r1", mie, ao, title="CYP17 and fertility")]))
    assert report.rules_fired() == {"ker_title"}
    assert "X leads to Y" in report.errors()[0].message


def test_a_title_naming_the_wrong_pair_is_a_warning_not_an_error():
    mie = ke("k1", "Inhibition of CYP17", KeyEventRole.MIE, "Molecular")
    ao = ke("k2", "Impaired fertility", KeyEventRole.AO, "Individual")
    report = validate_structure(record(
        [mie, ao],
        [link("r1", mie, ao, title="Something else leads to another thing")]))
    assert [v.severity for v in report.violations] == [Severity.WARNING]
    assert report.valid() is True


def test_an_over_long_short_name_is_flagged():
    mie = ke("k1", "Inhibition of CYP17", KeyEventRole.MIE, "Molecular")
    ao = ke("k2", "Impaired fertility", KeyEventRole.AO, "Individual")
    mie.structure.short_name = "x" * 200
    report = validate_structure(record([mie, ao], [link("r1", mie, ao)]))
    assert report.rules_fired() == {"short_name"}
    assert "AOP-Wiki allows 80" in report.errors()[0].message


def test_a_title_outside_the_template_is_flagged():
    mie = ke("k1", "Inhibition of CYP17", KeyEventRole.MIE, "Molecular")
    ao = ke("k2", "Impaired fertility", KeyEventRole.AO, "Individual")
    report = validate_structure(record([mie, ao], [link("r1", mie, ao)],
                                       title="CYP17 and fertility"))
    assert report.rules_fired() == {"title_template"}


def test_an_aop_with_no_initiating_event_or_outcome_is_flagged():
    a = ke("k1", "Reduced testosterone synthesis", KeyEventRole.KE, "Cellular")
    b = ke("k2", "Reduced spermatocyte number", KeyEventRole.KE, "Tissue")
    report = validate_structure(record([a, b], [link("r1", a, b)]))
    assert report.rules_fired() == {"path"}
    assert len(report.errors()) == 2


# ── export readiness, which is the narrower question ─────────────────────────

def test_export_readiness_names_the_unassessed_relationships():
    from backend.assessment.aop_structure_rules import readiness_blockers

    valid = _valid()
    blockers = readiness_blockers(valid)
    assert any("not assessed" in b for b in blockers)
    assert all("template" not in b for b in blockers)


def test_a_fully_assessed_valid_aop_is_export_ready():
    from backend.assessment.aop_structure_rules import readiness_blockers
    from backend.models.aop import LinkStatus

    valid = _valid()
    for index, lk in enumerate(valid.ker_links):
        lk.status = LinkStatus.DONE
        lk.evaluation_id = f"e-{index}"
    assert readiness_blockers(valid) == []
```

#### `tests/unit/test_authored_in_aops.py`

```python
"""Authored entities inside AOPs (NA-07).

``authored_id`` and ``authored_version`` on the AOP's key events and
relationships, a stale flag when the entity has moved on, a "used in N AOPs"
count, and the one property that decides whether any of it can ship: an AOP
payload written before these fields existed still loads.
"""
from __future__ import annotations

import pytest

from backend.models.aop import (
    Adjacency,
    AopEvaluationRecord,
    AopKerLink,
    AopKeyEvent,
    KeyEventRole,
)
from backend.models.xsd_types import KeyEventStructure
from backend.store.authored_db import AuthoredStore


@pytest.fixture()
def store(tmp_path, monkeypatch):
    monkeypatch.setenv("PONDER_DATA_DIR", str(tmp_path))
    from backend.store import CausalityStore

    s = CausalityStore(str(tmp_path / "t.duckdb"))
    yield s
    s.close()


def _ke(local_id, title, role, level, *, authored_id="", authored_version=0):
    return AopKeyEvent(
        structure=KeyEventStructure(id=local_id, title=title,
                                    short_name=title[:40], description=".",
                                    biological_organization_level=level),
        role=role, authored_id=authored_id, authored_version=authored_version)


def _record(eval_id, *, ke_authored=("", 0), ker_authored=("", 0)):
    return AopEvaluationRecord(
        id=eval_id, aop_id="user:1", title="An authored AOP",
        key_events=[_ke("k1", "Up", KeyEventRole.MIE, "Molecular",
                        authored_id=ke_authored[0],
                        authored_version=ke_authored[1]),
                    _ke("k2", "Dn", KeyEventRole.AO, "Organ")],
        ker_links=[AopKerLink(ker_id="r1", upstream_ke_id="k1",
                              downstream_ke_id="k2",
                              adjacency=Adjacency.ADJACENT,
                              title="Up leads to Dn",
                              authored_id=ker_authored[0],
                              authored_version=ker_authored[1])])


def _authored(store, kind="ke"):
    authored = AuthoredStore(store)
    return authored, authored.create(kind=kind,
                                     payload={"kind": kind, "structure": {}},
                                     by="an author")


# ── the fields ───────────────────────────────────────────────────────────────

def test_a_key_event_and_a_link_carry_the_entity_and_the_version(store):
    authored, entity = _authored(store)
    record = _record("aop-1", ke_authored=(entity["id"], 1))
    refs = record.authored_refs()
    assert refs == [{"entity_id": entity["id"], "kind": "ke",
                     "element_id": "k1", "version": 1, "title": "Up"}]


def test_both_kinds_are_reported_together(store):
    authored, ke_entity = _authored(store, "ke")
    _a, ker_entity = _authored(store, "ker")
    record = _record("aop-1", ke_authored=(ke_entity["id"], 1),
                     ker_authored=(ker_entity["id"], 1))
    assert {r["kind"] for r in record.authored_refs()} == {"ke", "ker"}


# ── old payloads still load ──────────────────────────────────────────────────

def test_an_aop_payload_without_the_fields_still_loads():
    """The field defaults are the migration: there is no backfill to get wrong."""
    legacy = {
        "id": "aop-old", "aop_id": "42", "title": "An AOP from before",
        "key_events": [{
            "structure": {"id": "k1", "title": "Up", "short_name": "Up",
                          "description": "."},
            "role": "MIE"}],
        "ker_links": [{"ker_id": "r1", "upstream_ke_id": "k1",
                       "downstream_ke_id": "k2", "adjacency": "adjacent"}],
    }
    record = AopEvaluationRecord.model_validate(legacy)
    assert record.key_events[0].authored_id == ""
    assert record.ker_links[0].authored_version == 0
    assert record.authored_refs() == []


# ── the stale flag ───────────────────────────────────────────────────────────

def test_an_entity_that_has_moved_on_marks_the_element_stale(store):
    authored, entity = _authored(store)
    record = _record("aop-1", ke_authored=(entity["id"], 1))
    assert authored.stale_in(record) == []

    authored.update(entity["id"], payload={"kind": "ke", "structure": {"v": 2}},
                    if_match=entity["etag"], by="someone else")
    stale = authored.stale_in(record)
    assert len(stale) == 1
    assert stale[0]["entity_id"] == entity["id"]
    assert stale[0]["current_version"] == 2
    assert stale[0]["behind_by"] == 1


def test_an_element_is_not_upgraded_silently(store):
    authored, entity = _authored(store)
    record = _record("aop-1", ke_authored=(entity["id"], 1))
    authored.update(entity["id"], payload={"kind": "ke", "structure": {"v": 2}},
                    if_match=entity["etag"], by="someone else")
    assert record.key_events[0].authored_version == 1


# ── used in N AOPs ───────────────────────────────────────────────────────────

def test_the_use_count_follows_the_aops_that_use_it(store):
    from backend.store.aop_db import AopStore

    authored, entity = _authored(store)
    aop_store = AopStore(store)
    aop_store.save(_record("aop-1", ke_authored=(entity["id"], 1)))
    aop_store.save(_record("aop-2", ke_authored=(entity["id"], 1)))

    assert authored.usage_count(entity["id"]) == 2
    assert authored.aops_using(entity["id"]) == ["aop-1", "aop-2"]
    assert authored.get(entity["id"])["used_in_aops"] == 2


def test_removing_an_element_from_an_aop_releases_the_entity(store):
    from backend.store.aop_db import AopStore
    from backend.store.authored_db import EntityInUse

    authored, entity = _authored(store)
    aop_store = AopStore(store)
    record = _record("aop-1", ke_authored=(entity["id"], 1))
    aop_store.save(record)
    with pytest.raises(EntityInUse):
        authored.soft_delete(entity["id"])

    record.key_events[0].authored_id = ""
    aop_store.save(record)
    assert authored.usage_count(entity["id"]) == 0
    assert authored.soft_delete(entity["id"])["deleted"] is True


def test_the_version_in_use_is_the_one_recorded_not_the_newest(store):
    from backend.store.aop_db import AopStore

    authored, entity = _authored(store)
    authored.update(entity["id"], payload={"kind": "ke", "structure": {"v": 2}},
                    if_match=entity["etag"], by="an author")
    AopStore(store).save(_record("aop-1", ke_authored=(entity["id"], 1)))
    row = store.conn.execute(
        "SELECT used_ver FROM authored_usage WHERE entity_id=? AND "
        "aop_eval_id='aop-1'", [entity["id"]]).fetchone()
    assert row[0] == 1
```

#### `tests/unit/test_fork_wiki_entity_route.py`

```python
"""Editing an AOP-Wiki entity forks it, through the API (NH-11, OD-14).

Phase 3 built the fork (``backend/sources/forking.py``) and recorded that the
route calling it was not built (its D3-08). This covers that route.

Where Phase 3's module is absent, as it is in this tree, the route applies the
same re-identification inline and SAYS SO in the stored payload, so a fork
made before the merge can be told from one made after it. The clause that
matters either way is the one asserted here: the ingested structure is
untouched.
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

FIXTURES = Path(__file__).parent.parent / "fixtures" / "aop"


@pytest.fixture()
def client(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
        monkeypatch.setenv("PONDER_DATA_DIR", tmp)
        monkeypatch.setenv("PONDER_AUTH", "on")
        import importlib

        import backend.api.app as app_mod
        importlib.reload(app_mod)
        from backend.ingestion import AopWikiSnapshot

        with TestClient(app_mod.app) as c:
            app_mod._snapshot = AopWikiSnapshot(FIXTURES / "two_ker_aop.xml")
            c.app_mod = app_mod               # type: ignore[attr-defined]
            yield c


def _admin(c):
    r = c.post("/auth/login", json={"email": "lcladeira@uliege.be",
                                    "password": "adminponder"})
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_forking_a_wiki_key_event_leaves_the_snapshot_structure_identical(client):
    from backend.ingestion import fetch_ke

    headers = _admin(client)
    before = fetch_ke("100", client.app_mod._snapshot).model_dump_json()

    r = client.post("/authored/ke/from-wiki", headers=headers,
                    json={"wiki_id": "100"})
    assert r.status_code == 200, r.text

    after = fetch_ke("100", client.app_mod._snapshot).model_dump_json()
    assert after == before


def test_the_fork_is_a_ponder_entity_that_names_what_it_proposes(client):
    headers = _admin(client)
    r = client.post("/authored/ke/from-wiki", headers=headers,
                    json={"wiki_id": "100"})
    record = r.json()
    structure = record["payload"]["structure"]

    assert record["derived_from"] == "100"
    assert structure["aop_wiki_id"] is None
    assert structure["source"] == "Other"
    assert structure["source_internal_id"] == record["id"]
    assert structure["id"] == record["id"]
    assert "proposed revision of Event 100" in record["payload"]["fork_note"]
    # The route says which module produced the fork, so a fork made before
    # NH-11 merges is distinguishable from one made after.
    assert record["payload"]["forked_by_module"]


def test_the_fork_keeps_the_title_and_description_it_proposes_to_revise(client):
    from backend.ingestion import fetch_ke

    headers = _admin(client)
    source = fetch_ke("100", client.app_mod._snapshot)
    record = client.post("/authored/ke/from-wiki", headers=headers,
                         json={"wiki_id": "100"}).json()
    assert record["payload"]["structure"]["title"] == source.title
    assert record["payload"]["structure"]["description"] == source.description


def test_a_relationship_forks_the_same_way(client):
    headers = _admin(client)
    r = client.post("/authored/ker/from-wiki", headers=headers,
                    json={"wiki_id": "1688"})
    assert r.status_code == 200, r.text
    record = r.json()
    assert record["kind"] == "ker"
    assert record["derived_from"] == "1688"
    assert "proposed revision of Relationship 1688" in record["payload"]["fork_note"]


def test_a_fork_is_editable_where_the_wiki_entity_was_not(client):
    headers = _admin(client)
    forked = client.post("/authored/ke/from-wiki", headers=headers,
                         json={"wiki_id": "100"}).json()
    edited = client.put(f"/authored/ke/{forked['id']}",
                        headers={**headers, "If-Match": forked["etag"]},
                        json={"title": "A proposed revision of the title",
                              "description": "Rewritten by the author."})
    assert edited.status_code == 200, edited.text
    assert edited.json()["version"] == 2
    assert edited.json()["payload"]["structure"]["title"] == \
        "A proposed revision of the title"
```

#### `tests/unit/test_aop_tables.py`

```python
"""The Handbook tables on the AOP assessment screen (NH-05, NH-06, NH-17).

Table 6 is the concordance table: every value in it must be present in a
study record, because the model never estimates one. Table 7 is the
modulating-factor table: two relationships sharing a factor produce one row
naming both.

Tables 1, 2, 3 and 5 are checked for the two properties the AOP screen rests
on \u2014 one row per relationship with a read-only call, one AOP row for
essentiality, and no aggregate confidence anywhere.
"""
from __future__ import annotations

from backend.models.aop import (
    Adjacency,
    AopEssentiality,
    AopEvaluationRecord,
    AopKerLink,
    AopKeyEvent,
    KeEssentialityEvidence,
    KeyEventRole,
    LinkStatus,
)
from backend.models.evaluation import (
    EvaluationRecord,
    PassageSpan,
    StudyEvidenceRecord,
    TopicResult,
)
from backend.models.xsd_types import (
    ConfidenceLevel,
    KERStructure,
    KeyEventStructure,
)
from backend.synthesis.aop_tables import (
    build_table1,
    build_table2,
    build_table3,
    build_table5,
    build_table6,
    build_table7,
    table6_values,
)


def _ke(ke_id, title, role, level):
    return AopKeyEvent(
        structure=KeyEventStructure(id=ke_id, title=title, short_name=title[:40],
                                    description=f"{title}.",
                                    biological_organization_level=level),
        role=role)


def _span(quote):
    return PassageSpan(pmcid="PMC1", section_xpath="body/sec[1]/p[1]",
                       paragraph_index=0, char_start=0, char_end=len(quote),
                       verbatim_quote=quote)


def _study(ker_eval_id, pmcid, *, species="rat", up_dose=None, dn_dose=None,
           up_time=None, dn_time=None, up_incidence=None, dn_incidence=None,
           up_arm="", dn_arm="", stressor="ketoconazole"):
    return StudyEvidenceRecord(
        id=f"s-{pmcid}-{ker_eval_id}", evaluation_id=ker_eval_id,
        species=species, stressor=stressor, pmcid=pmcid,
        up_arm=up_arm, dn_arm=dn_arm, same_experiment=True,
        up_effect=True, dn_effect=True,
        up_dose=up_dose, up_dose_span=_span(up_dose) if up_dose else None,
        dn_dose=dn_dose, dn_dose_span=_span(dn_dose) if dn_dose else None,
        up_time=up_time, up_time_span=_span(up_time) if up_time else None,
        dn_time=dn_time, dn_time_span=_span(dn_time) if dn_time else None,
        up_incidence=up_incidence,
        up_incidence_span=_span(up_incidence) if up_incidence else None,
        dn_incidence=dn_incidence,
        dn_incidence_span=_span(dn_incidence) if dn_incidence else None)


def _child(eval_id, ker_id, *, bp=None, es=None, studies=(), factors=()):
    topics = {}
    if bp is not None:
        topics["biological_plausibility"] = TopicResult(
            topic_key="biological_plausibility", kind="rated", rating=bp,
            narrative="The structural basis is established.",
            uncertainties="None material.")
    if es is not None:
        topics["empirical_support"] = TopicResult(
            topic_key="empirical_support", kind="rated", rating=es,
            narrative="Dose and temporal concordance in two species.",
            uncertainties="One discordant study.")
    if factors:
        topics["modulating_factors"] = TopicResult(
            topic_key="modulating_factors", kind="prose",
            narrative="Reported factors.", table_rows=list(factors))
    return EvaluationRecord(
        id=eval_id, ker_id=ker_id, version=3, aop_wiki_snapshot_version="test",
        ker_structure=KERStructure(id=ker_id, upstream_ke_id="k1",
                                   downstream_ke_id="k2"),
        upstream_ke=KeyEventStructure(id="k1", title="Up", short_name="Up",
                                      description="."),
        downstream_ke=KeyEventStructure(id="k2", title="Dn", short_name="Dn",
                                        description="."),
        topic_results=topics, study_records=list(studies))


def _record():
    mie = _ke("k1", "Inhibition of CYP17", KeyEventRole.MIE, "Molecular")
    mid = _ke("k2", "Reduced testosterone synthesis", KeyEventRole.KE, "Cellular")
    ao = _ke("k3", "Impaired fertility", KeyEventRole.AO, "Individual")
    links = [
        AopKerLink(ker_id="1688", upstream_ke_id="k1", downstream_ke_id="k2",
                   adjacency=Adjacency.ADJACENT, evaluation_id="e1",
                   status=LinkStatus.DONE,
                   title="Inhibition of CYP17 leads to Reduced testosterone synthesis"),
        AopKerLink(ker_id="1689", upstream_ke_id="k2", downstream_ke_id="k3",
                   adjacency=Adjacency.NON_ADJACENT, evaluation_id="e2",
                   status=LinkStatus.DONE,
                   title="Reduced testosterone synthesis leads to Impaired fertility"),
    ]
    return AopEvaluationRecord(
        id="aop-eval-1", aop_id="42",
        title="CYP17 inhibition leading to impaired fertility",
        key_events=[mie, mid, ao], ker_links=links,
        essentiality=AopEssentiality(
            confidence=ConfidenceLevel.MODERATE,
            rationale="Knock-down of the upstream event prevents the outcome.",
            uncertainties="No stop-exposure study for the middle event.",
            evidence=[KeEssentialityEvidence(
                ke_id="k2", ke_title="Reduced testosterone synthesis",
                study_type="knock-out", what_was_manipulated="Cyp17a1",
                observed_impact="The outcome did not occur.",
                statement_ids=["s1"])]))


# ── NH-05: Table 6 ───────────────────────────────────────────────────────────

def _children_with_studies():
    return {
        "e1": _child("e1", "1688", studies=[
            _study("e1", "PMC100", up_dose="10 mg/kg", dn_dose="10 mg/kg",
                   up_time="7 d", dn_time="14 d", up_arm="10 mg/kg, 28 d",
                   dn_arm="10 mg/kg, 28 d")]),
        "e2": _child("e2", "1689", studies=[
            _study("e2", "PMC100", up_dose="10 mg/kg", dn_dose="30 mg/kg",
                   dn_incidence="4/10", up_arm="10 mg/kg, 28 d",
                   dn_arm="10 mg/kg, 28 d"),
            _study("e2", "PMC200", species="mouse", up_dose="50 mg/kg",
                   dn_dose="50 mg/kg")]),
    }


def test_every_value_in_table_6_comes_from_a_study_record():
    record, children = _record(), _children_with_studies()
    table = build_table6(record, children)
    recorded = set()
    for child in children.values():
        for study in child.study_records:
            for field in ("up_dose", "dn_dose", "up_time", "dn_time",
                          "up_incidence", "dn_incidence"):
                value = getattr(study, field)
                if value:
                    recorded.add(value)
    emitted = table6_values(table)
    assert emitted, "the table emitted no values at all"
    assert set(emitted) <= recorded


def test_table_6_has_a_column_group_per_key_event_and_a_row_per_arm():
    table = build_table6(_record(), _children_with_studies())
    assert [k["id"] for k in table["key_events"]] == ["k1", "k2", "k3"]
    assert len(table["rows"]) == 2            # PMC100 one arm, PMC200 one arm
    rat = [r for r in table["rows"] if r["species"] == "rat"][0]
    assert rat["cells"]["k1"]["dose"]["value"] == "10 mg/kg"
    assert rat["cells"]["k3"]["incidence"]["value"] == "4/10"


def test_an_unmeasured_event_is_reported_as_not_reported_not_as_a_value():
    table = build_table6(_record(), _children_with_studies())
    mouse = [r for r in table["rows"] if r["species"] == "mouse"][0]
    assert mouse["cells"]["k2"]["time"]["reported"] is False
    assert mouse["cells"]["k2"]["time"]["value"] is None


def test_two_records_disagreeing_keep_both_values():
    table = build_table6(_record(), _children_with_studies())
    rat = [r for r in table["rows"] if r["species"] == "rat"][0]
    # e1 recorded 10 mg/kg downstream for k2; e2 recorded 10 mg/kg upstream for
    # the same event, and 30 mg/kg downstream for k3.
    assert rat["cells"]["k2"]["dose"]["value"] == "10 mg/kg"
    assert rat["cells"]["k3"]["dose"]["value"] == "30 mg/kg"


def test_each_row_names_the_evaluation_it_rests_on():
    table = build_table6(_record(), _children_with_studies())
    for row in table["rows"]:
        assert row["rests_on"]
        for provenance in row["rests_on"]:
            assert provenance["evaluation_id"]
            assert provenance["evaluation_version"] == 3


def test_table_6_is_empty_when_no_relationship_is_assessed():
    record = _record()
    for link in record.ker_links:
        link.evaluation_id = None
        link.status = LinkStatus.PENDING
    assert build_table6(record, {})["rows"] == []


# ── NH-06: Table 7 ───────────────────────────────────────────────────────────

def _children_with_factors():
    shared = {"factor": "Thyroid status", "details": "Hypothyroid animals",
              "effect_on_ker": "Steeper response", "references": "Smith 2019"}
    return {
        "e1": _child("e1", "1688", factors=[shared]),
        "e2": _child("e2", "1689", factors=[
            {"factor": "thyroid status  ", "details": "Hypothyroid animals",
             "effect_on_ker": "Earlier onset", "references": ["Jones 2021"]},
            {"factor": "Age", "details": "Juveniles only",
             "effect_on_ker": "Larger effect", "references": "Lee 2020"}]),
    }


def test_two_kers_sharing_a_factor_produce_one_row_naming_both():
    table = build_table7(_record(), _children_with_factors())
    factors = [row["factor"] for row in table["rows"]]
    assert factors == ["Age", "Thyroid status"]
    shared = [r for r in table["rows"] if r["factor"] == "Thyroid status"][0]
    assert shared["kers"] == ["1688", "1689"]
    assert sorted(shared["references"]) == ["Jones 2021", "Smith 2019"]
    assert [e["ker_id"] for e in shared["effects"]] == ["1688", "1689"]


def test_a_factor_reported_once_names_one_relationship():
    table = build_table7(_record(), _children_with_factors())
    age = [r for r in table["rows"] if r["factor"] == "Age"][0]
    assert age["kers"] == ["1689"]


def test_differently_named_factors_are_never_merged():
    children = {
        "e1": _child("e1", "1688", factors=[{"factor": "Hypothyroidism"}]),
        "e2": _child("e2", "1689", factors=[{"factor": "Low thyroid hormone"}]),
    }
    table = build_table7(_record(), children)
    assert len(table["rows"]) == 2


# ── Tables 1, 2, 3 and 5 ─────────────────────────────────────────────────────

def _children_with_calls():
    return {"e1": _child("e1", "1688", bp=ConfidenceLevel.HIGH,
                         es=ConfidenceLevel.MODERATE),
            "e2": _child("e2", "1689", bp=ConfidenceLevel.LOW,
                         es=ConfidenceLevel.LOW)}


def test_tables_1_and_3_have_one_row_per_ker_read_only():
    record, children = _record(), _children_with_calls()
    for table in (build_table1(record, children), build_table3(record, children)):
        assert len(table["rows"]) == 2
        for row in table["rows"]:
            assert row["editable"] is False
            assert "KER page" in row["edit_note"]
            assert row["evaluation_version"] == 3
            assert row["rationale"]


def test_table_2_has_exactly_one_row_for_the_whole_aop():
    table = build_table2(_record())
    assert len(table["rows"]) == 1
    row = table["rows"][0]
    assert row["scope"] == "the entire AOP"
    assert row["call"] == "Moderate"
    assert row["evidence"][0]["ke_id"] == "k2"
    assert "rating" not in row["evidence"][0]


def test_table_5_summarises_without_rolling_up():
    table = build_table5(_record(), _children_with_calls())
    assert [r["biological_plausibility"] for r in table["rows"]] == ["High", "Low"]
    assert table["essentiality_call"] == "Moderate"
    assert "No AOP-wide confidence value" in table["note"]
    assert not any(key.startswith("overall") for key in table)


def test_an_unassessed_relationship_still_gets_a_row_saying_so():
    record = _record()
    record.ker_links[1].evaluation_id = None
    record.ker_links[1].status = LinkStatus.PENDING
    table = build_table1(record, {"e1": _child("e1", "1688",
                                               bp=ConfidenceLevel.HIGH)})
    pending = table["rows"][1]
    assert pending["call"] == "Not Specified"
    assert pending["assessed"] is False
    assert "not assessed yet" in pending["status_note"]
```

#### `tests/unit/test_aop_assessment_view.py`

```python
"""The AOP assessment screen in Handbook order 4A-4G (NH-17).

The two acceptance clauses:

* there is no AOP-wide High/Moderate/Low element \u2014 asserted over the
  payload the screen is built from, and in the frontend test over the DOM;
* every block shows the KER evaluation id and version it rests on.

Plus the properties that make those two mean something: the sections are in
the Handbook's order, a KER call is read-only here, a re-assessed KER is
flagged stale, and the independence banner is present.
"""
from __future__ import annotations

import os
import tempfile

import pytest
from fastapi.testclient import TestClient

from backend.models.aop import (
    Adjacency,
    AopEssentiality,
    AopEvaluationRecord,
    AopKerLink,
    AopKeyEvent,
    KeyEventRole,
    LinkStatus,
)
from backend.models.evaluation import EvaluationRecord, TopicResult
from backend.models.xsd_types import (
    ConfidenceLevel,
    KERStructure,
    KeyEventStructure,
)
from backend.synthesis.aop_assessment_view import (
    SECTION_ORDER,
    aop_wide_call_fields,
    build_assessment_view,
)


def _ke(ke_id, title, role, level):
    return AopKeyEvent(
        structure=KeyEventStructure(id=ke_id, title=title, short_name=title[:40],
                                    description=f"{title}.",
                                    biological_organization_level=level),
        role=role)


def _child(eval_id, ker_id, bp, es, *, version=4, ratings_stale=False):
    return EvaluationRecord(
        id=eval_id, ker_id=ker_id, version=version,
        aop_wiki_snapshot_version="test", ratings_stale=ratings_stale,
        ker_structure=KERStructure(id=ker_id, upstream_ke_id="k1",
                                   downstream_ke_id="k2"),
        upstream_ke=KeyEventStructure(id="k1", title="Up", short_name="Up",
                                      description="."),
        downstream_ke=KeyEventStructure(id="k2", title="Dn", short_name="Dn",
                                        description="."),
        topic_results={
            "biological_plausibility": TopicResult(
                topic_key="biological_plausibility", kind="rated", rating=bp,
                narrative="Established mechanism.", uncertainties="None."),
            "empirical_support": TopicResult(
                topic_key="empirical_support", kind="rated", rating=es,
                narrative="Concordant in two species.",
                uncertainties="One discordant study."),
        },
        articles_metadata=[{"pmcid": "PMC100", "title": "A study",
                            "year": "2019"}])


def _record(**kw):
    mie = _ke("k1", "Inhibition of CYP17", KeyEventRole.MIE, "Molecular")
    mid = _ke("k2", "Reduced testosterone synthesis", KeyEventRole.KE, "Cellular")
    ao = _ke("k3", "Impaired fertility", KeyEventRole.AO, "Individual")
    links = [
        AopKerLink(ker_id="1688", upstream_ke_id="k1", downstream_ke_id="k2",
                   adjacency=Adjacency.ADJACENT, evaluation_id="e1",
                   status=LinkStatus.DONE, ratings=kw.pop("ratings1", {}),
                   title="Inhibition of CYP17 leads to Reduced testosterone synthesis"),
        AopKerLink(ker_id="1689", upstream_ke_id="k2", downstream_ke_id="k3",
                   adjacency=Adjacency.ADJACENT, evaluation_id="e2",
                   status=LinkStatus.DONE,
                   title="Reduced testosterone synthesis leads to Impaired fertility"),
    ]
    return AopEvaluationRecord(
        id="aop-eval-1", aop_id="42",
        title="CYP17 inhibition leading to impaired fertility",
        key_events=[mie, mid, ao], ker_links=links,
        essentiality=AopEssentiality(confidence=ConfidenceLevel.MODERATE,
                                     rationale="Knock-down prevents the outcome.",
                                     uncertainties="One event untested."),
        **kw)


def _children(**kw):
    return {"e1": _child("e1", "1688", ConfidenceLevel.HIGH,
                         ConfidenceLevel.MODERATE, **kw),
            "e2": _child("e2", "1689", ConfidenceLevel.LOW,
                         ConfidenceLevel.LOW)}


# ── Done when 1: no AOP-wide High/Moderate/Low ───────────────────────────────

def test_the_payload_carries_no_aop_wide_confidence_call():
    view = build_assessment_view(_record(), _children())
    assert aop_wide_call_fields(view) == []


def test_the_only_rated_block_is_essentiality():
    view = build_assessment_view(_record(), _children())
    rated = [s["section"] for s in view["sections"] if s.get("rating")]
    assert rated in ([], ["4B"])
    assert view["essentiality_is_the_only_rated_topic"] is True


def test_the_summary_table_states_that_no_aggregate_is_produced():
    view = build_assessment_view(_record(), _children())
    assert "No AOP-wide confidence value" in view["tables"]["table5"]["note"]


# ── Done when 2: every block names the evaluation and version ────────────────

def test_every_section_names_the_evaluations_and_versions_it_rests_on():
    view = build_assessment_view(_record(), _children())
    assert view["sections"]
    for section in view["sections"]:
        assert section["rests_on"], section["section"]
        for entry in section["rests_on"]:
            assert entry["evaluation_id"]
            assert entry["evaluation_version"] == 4


def test_every_table_row_names_its_evaluation():
    view = build_assessment_view(_record(), _children())
    for name in ("table1", "table3", "table5"):
        for row in view["tables"][name]["rows"]:
            assert row["evaluation_id"]
            assert row["evaluation_version"] == 4


# ── the Handbook order ───────────────────────────────────────────────────────

def test_the_sections_are_in_handbook_order_4a_to_4g():
    view = build_assessment_view(_record(), _children())
    assert [s["section"] for s in view["sections"]] == \
        ["4A", "4B", "4C", "4D", "4E", "4F", "4G"]
    assert [s[0] for s in SECTION_ORDER] == [s["section"] for s in view["sections"]]


def test_the_tables_sit_under_the_sections_they_belong_to():
    view = build_assessment_view(_record(), _children())
    by_section = {s["section"]: [t["id"] for t in s["tables"]]
                  for s in view["sections"]}
    assert by_section["4B"] == ["table2"]
    assert by_section["4C"] == ["table1", "table3", "table5", "table6"]
    assert by_section["4D"] == ["table7"]
    assert by_section["4A"] == []


def test_section_4g_lists_only_what_the_blocks_cite():
    view = build_assessment_view(_record(), _children())
    references = [s for s in view["sections"] if s["section"] == "4G"][0]
    assert [r["pmcid"] for r in references["references"]] == ["PMC100"]
    assert sorted(references["references"][0]["cited_by_kers"]) == ["1688", "1689"]


# ── read-only calls, staleness, the banner ───────────────────────────────────

def test_ker_calls_are_read_only_on_this_screen():
    view = build_assessment_view(_record(), _children())
    assert view["ker_calls_editable_here"] is False
    for row in view["tables"]["table1"]["rows"]:
        assert row["editable"] is False


def test_a_reassessed_relationship_is_flagged_stale():
    record = _record(ratings1={"biological_plausibility": "Low"})
    view = build_assessment_view(record, _children())
    stale = view["stale_kers"]
    assert [s["ker_id"] for s in stale] == ["1688"]


def test_a_child_whose_ratings_are_stale_is_flagged_too():
    view = build_assessment_view(_record(), _children(ratings_stale=True))
    assert [s["ker_id"] for s in view["stale_kers"]] == ["1688"]


def test_nothing_is_stale_when_the_copies_agree():
    record = _record(ratings1={"biological_plausibility": "High"})
    assert build_assessment_view(record, _children())["stale_kers"] == []


def test_the_independence_banner_is_present_and_says_where_it_came_from():
    view = build_assessment_view(_record(), _children())
    assert view["banner"]["text"]
    assert "not AOP-Wiki" in view["banner"]["text"]
    assert view["banner"]["source"]


def test_the_structural_report_travels_with_the_screen():
    view = build_assessment_view(_record(), _children())
    assert view["structure"]["valid"] is True


# ── the route ────────────────────────────────────────────────────────────────

@pytest.fixture()
def client(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
        monkeypatch.setenv("PONDER_DATA_DIR", tmp)
        monkeypatch.setenv("PONDER_AUTH", "on")
        import importlib

        import backend.api.app as app_mod
        importlib.reload(app_mod)
        with TestClient(app_mod.app) as c:
            c.app_mod = app_mod               # type: ignore[attr-defined]
            yield c


def test_the_route_serves_the_screen_in_order(client):
    from backend.store.aop_db import AopStore

    r = client.post("/auth/login", json={"email": "lcladeira@uliege.be",
                                         "password": "adminponder"})
    headers = {"Authorization": f"Bearer {r.json()['token']}"}
    AopStore(client.app_mod._store).save(_record())

    got = client.get("/aop/aop-eval-1/assessment", headers=headers)
    assert got.status_code == 200, got.text
    payload = got.json()
    assert [s["section"] for s in payload["sections"]] == \
        ["4A", "4B", "4C", "4D", "4E", "4F", "4G"]
    assert aop_wide_call_fields(payload) == []


def test_an_unknown_aop_is_a_404(client):
    r = client.post("/auth/login", json={"email": "lcladeira@uliege.be",
                                         "password": "adminponder"})
    headers = {"Authorization": f"Bearer {r.json()['token']}"}
    assert client.get("/aop/nope/assessment",
                      headers=headers).status_code == 404
```

#### `tests/unit/test_project_items_api.py`

```python
"""What a project holds, in one request (NA-16).

The three clauses:

* one request lists N AOPs with their counts and export readiness;
* the query count does not grow with N;
* a non-member gets 404.

``project_items`` is NA-05's table and that lane has not merged, so the rows
are created here through ``_project_items_fixture``, which quotes that
module's DDL and defers to the module when it is present. Declared in the
lane report as a substitution.
"""
from __future__ import annotations

import os
import tempfile
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from backend.models.aop import (
    Adjacency,
    AopEvaluationRecord,
    AopKerLink,
    AopKeyEvent,
    KeyEventRole,
    LinkStatus,
)
from backend.models.xsd_types import KeyEventStructure
from backend.store.aop_db import AopStore

from ._project_items_fixture import add_item, ensure_project_items


@pytest.fixture()
def client(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
        monkeypatch.setenv("PONDER_DATA_DIR", tmp)
        monkeypatch.setenv("PONDER_AUTH", "on")
        import importlib

        import backend.api.app as app_mod
        importlib.reload(app_mod)
        with TestClient(app_mod.app) as c:
            c.app_mod = app_mod               # type: ignore[attr-defined]
            c.store = app_mod._store          # type: ignore[attr-defined]
            ensure_project_items(c.store.conn)
            yield c


def _login(c, email, password):
    r = c.post("/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _admin(c):
    return _login(c, "lcladeira@uliege.be", "adminponder")


def _a_project(c, admin, name="Thyroid AOPs"):
    r = c.post("/admin/projects", headers=admin, json={"name": name})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def _a_user(c, admin, email="other@x.org"):
    r = c.post("/admin/users", headers=admin, json={
        "name": "Other", "email": email, "password": "longenough1",
        "affiliation": "ULi\u00e8ge"})
    assert r.status_code == 200, r.text
    h = _login(c, email, "longenough1")
    c.post("/auth/password", headers=h,
           json={"current_password": "longenough1", "new_password": "theirown123"})
    return r.json()["id"], _login(c, email, "theirown123")


def _an_aop(c, project_id, eval_id, *, assessed=True, aop_id="42"):
    def ke(local, title, role, level):
        return AopKeyEvent(
            structure=KeyEventStructure(id=local, title=title,
                                        short_name=title[:40], description=".",
                                        biological_organization_level=level),
            role=role)

    record = AopEvaluationRecord(
        id=eval_id, aop_id=aop_id, title=f"AOP {eval_id}",
        key_events=[ke("k1", "Up", KeyEventRole.MIE, "Molecular"),
                    ke("k2", "Dn", KeyEventRole.AO, "Organ")],
        ker_links=[AopKerLink(
            ker_id=f"r-{eval_id}", upstream_ke_id="k1", downstream_ke_id="k2",
            adjacency=Adjacency.ADJACENT, title="Up leads to Dn",
            status=LinkStatus.DONE if assessed else LinkStatus.PENDING,
            evaluation_id=f"e-{eval_id}" if assessed else None)])
    AopStore(c.store).save(record)
    add_item(c.store.conn, project_id=project_id, kind="aop_eval",
             item_id=eval_id, added_by="admin")
    return eval_id


class _CountingConn:
    """A connection that counts the statements a request issues."""

    def __init__(self, inner):
        self._inner = inner
        self.count = 0

    def execute(self, *args, **kwargs):
        self.count += 1
        return self._inner.execute(*args, **kwargs)

    def __getattr__(self, name):
        return getattr(self._inner, name)


# ── Done when 1: one request, with counts and export readiness ───────────────

def test_one_request_lists_the_aops_with_counts_and_readiness(client):
    admin = _admin(client)
    pid = _a_project(client, admin)
    _an_aop(client, pid, "aop-1", assessed=True)
    _an_aop(client, pid, "aop-2", assessed=False)

    r = client.get(f"/projects/{pid}/aops", headers=admin)
    assert r.status_code == 200, r.text
    payload = r.json()
    assert payload["count"] == 2
    by_id = {a["id"]: a for a in payload["aops"]}
    assert by_id["aop-1"]["n_kers"] == 1
    assert by_id["aop-1"]["n_done"] == 1
    assert by_id["aop-1"]["n_key_events"] == 2
    assert by_id["aop-1"]["export_ready"] is True
    assert by_id["aop-2"]["export_ready"] is False
    assert any("not assessed" in b for b in by_id["aop-2"]["export_blockers"])


def test_an_aop_in_another_project_is_not_listed(client):
    admin = _admin(client)
    mine = _a_project(client, admin, "Mine")
    theirs = _a_project(client, admin, "Theirs")
    _an_aop(client, mine, "aop-mine")
    _an_aop(client, theirs, "aop-theirs")

    listed = client.get(f"/projects/{mine}/aops", headers=admin).json()["aops"]
    assert [a["id"] for a in listed] == ["aop-mine"]


# ── Done when 2: the query count does not grow with N ────────────────────────

def _count_for(client, headers, pid, n: int) -> int:
    """Statements issued by one request, measured on a warm application.

    The first request of a session populates the capability matrix and the
    session lookup, so a cold measurement counts the warm-up rather than the
    handler. The warm request below is what makes the two numbers comparable.
    """
    for index in range(n):
        _an_aop(client, pid, f"aop-{pid[:4]}-{index}")
    assert client.get(f"/projects/{pid}/aops",
                      headers=headers).status_code == 200
    real = client.store.conn
    counting = _CountingConn(real)
    client.app_mod._store.conn = counting
    try:
        r = client.get(f"/projects/{pid}/aops", headers=headers)
        assert r.status_code == 200, r.text
        assert r.json()["count"] == n
        return counting.count
    finally:
        client.app_mod._store.conn = real


def test_the_query_count_is_the_same_for_one_aop_and_for_twelve(client):
    from backend.api.project_items_routes import QUERY_BUDGET

    admin = _admin(client)
    small = _a_project(client, admin, "Small")
    large = _a_project(client, admin, "Large")
    one = _count_for(client, admin, small, 1)
    twelve = _count_for(client, admin, large, 12)
    assert one == twelve, (one, twelve)
    # The budget counts the handler's own statements; the middleware's
    # session and capability lookups are on every request whatever it serves.
    assert twelve - one == 0


def test_the_items_route_is_flat_in_the_number_of_items(client):
    """Three items and nine items cost the same number of statements.

    Measured as a difference rather than against an absolute number: every
    request also pays for the middleware's session and capability lookups,
    which are not this handler's and not what the clause is about.
    """
    admin = _admin(client)

    def count(name: str, n: int) -> int:
        pid = _a_project(client, admin, name)
        for index in range(n):
            _an_aop(client, pid, f"aop-{name}-{index}")
        assert client.get(f"/projects/{pid}/items",
                          headers=admin).status_code == 200
        real = client.store.conn
        counting = _CountingConn(real)
        client.app_mod._store.conn = counting
        try:
            r = client.get(f"/projects/{pid}/items", headers=admin)
            assert r.status_code == 200, r.text
            assert r.json()["counts"]["aop_eval"] == n
            assert all(item["label"] for item in r.json()["items"]["aop_eval"])
            return counting.count
        finally:
            client.app_mod._store.conn = real

    assert count("Three", 3) == count("Nine", 9)


# ── Done when 3: a non-member gets 404 ───────────────────────────────────────

def test_a_non_member_gets_404_on_both_routes(client):
    admin = _admin(client)
    pid = _a_project(client, admin, "Private work")
    _an_aop(client, pid, "aop-private")
    _uid, stranger = _a_user(client, admin)

    for path in (f"/projects/{pid}/aops", f"/projects/{pid}/items"):
        r = client.get(path, headers=stranger)
        assert r.status_code == 404, (path, r.status_code, r.text)
        assert "Not found" in r.json()["detail"]


def test_an_invented_project_id_answers_the_same_way(client):
    admin = _admin(client)
    _uid, stranger = _a_user(client, admin, "another@x.org")
    real = _a_project(client, admin, "Real")
    invented = client.get("/projects/does-not-exist/aops", headers=stranger)
    existing = client.get(f"/projects/{real}/aops", headers=stranger)
    assert invented.status_code == existing.status_code == 404
    assert invented.json() == existing.json()


def test_a_member_sees_the_project_they_belong_to(client):
    admin = _admin(client)
    pid = _a_project(client, admin, "Shared")
    _an_aop(client, pid, "aop-shared")
    uid, member = _a_user(client, admin, "member@x.org")
    from backend.store import accounts as acc

    g = client.post(f"/admin/projects/{pid}/members", headers=admin,
                    json={"user_id": uid, "rights": acc.READ_ONLY})
    assert g.status_code == 200, g.text

    r = client.get(f"/projects/{pid}/aops", headers=member)
    assert r.status_code == 200, r.text
    assert [a["id"] for a in r.json()["aops"]] == ["aop-shared"]


# ── the items route reports every kind ───────────────────────────────────────

def test_the_items_route_groups_by_kind(client):
    admin = _admin(client)
    pid = _a_project(client, admin, "Mixed")
    _an_aop(client, pid, "aop-mixed")
    add_item(client.store.conn, project_id=pid, kind="ke_eval",
             item_id="e-ke-1")
    add_item(client.store.conn, project_id=pid, kind="authored_ke",
             item_id="uke:1")

    r = client.get(f"/projects/{pid}/items", headers=admin)
    assert r.status_code == 200, r.text
    payload = r.json()
    assert payload["total"] == 3
    assert payload["counts"] == {"aop_eval": 1, "ke_eval": 1, "authored_ke": 1}
    assert payload["items"]["aop_eval"][0]["label"] == "AOP aop-mixed"
```

#### `tests/unit/_project_items_fixture.py`

```python
"""The ``project_items`` table, for tests that run before NA-05 merges.

Phase 2 owns ``backend/store/entities_db.py``, which creates this table as
part of migration 6 and is not in this tree. The DDL below is that module's,
quoted, so a test here exercises the same shape the merged code will create;
when the module is present it is used instead and this file does nothing.

A test fixture rather than a second implementation: nothing in
``backend/`` imports it.
"""
from __future__ import annotations

from datetime import UTC, datetime

PROJECT_ITEMS_DDL = """
CREATE TABLE IF NOT EXISTS project_items (
    project_id VARCHAR NOT NULL,
    item_kind  VARCHAR NOT NULL,
    item_id    VARCHAR NOT NULL,
    added_at   TIMESTAMPTZ NOT NULL,
    added_by   VARCHAR,
    PRIMARY KEY (project_id, item_kind, item_id)
);
"""


def ensure_project_items(conn) -> None:
    try:
        from backend.store import entities_db        # NA-05, once merged

        conn.execute(entities_db.PROJECT_ITEMS_DDL)
    except ImportError:
        conn.execute(PROJECT_ITEMS_DDL)


def add_item(conn, *, project_id: str, kind: str, item_id: str,
             added_by: str | None = None) -> None:
    ensure_project_items(conn)
    conn.execute(
        "INSERT OR REPLACE INTO project_items (project_id,item_kind,item_id,"
        "added_at,added_by) VALUES (?,?,?,?,?)",
        [project_id, kind, item_id, datetime.now(UTC), added_by])
```

#### `tests/fixtures/aop/ke_components.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!--
  A snapshot fragment carrying the three document-level component vocabularies
  that NH-12 validates against: <biological-object>, <biological-process> and
  <biological-action>, each a biological-term-type with a source and a
  source-id, plus one key event that references them through
  <biological-events>/<biological-event>.

  It exists so the component rules can be exercised offline against the
  element names the XSD defines (schema/aop-wiki.xsd, lines 224-317) rather
  than against a list written out in Python, which is the thing the rule
  exists to avoid.
-->
<data xmlns="http://www.aopkb.org/aop-xml">

  <key-event-reference aop-wiki-id="100" id="aaaaaaaa-0000-4000-8000-000000000100"/>

  <biological-object id="obj-0000-4000-8000-000000000001">
    <source>CHEBI</source>
    <source-id>CHEBI:17347</source-id>
    <name>testosterone</name>
  </biological-object>

  <biological-object id="obj-0000-4000-8000-000000000002">
    <source>PR</source>
    <source-id>PR:000005307</source-id>
    <name>cytochrome P450 17A1</name>
  </biological-object>

  <biological-process id="prc-0000-4000-8000-000000000001">
    <source>GO</source>
    <source-id>GO:0061370</source-id>
    <name>testosterone biosynthetic process</name>
  </biological-process>

  <biological-process id="prc-0000-4000-8000-000000000002">
    <source>GO</source>
    <source-id>GO:0004497</source-id>
    <name>monooxygenase activity</name>
  </biological-process>

  <biological-action id="act-0000-4000-8000-000000000001">
    <source>PATO</source>
    <source-id>PATO:0000911</source-id>
    <name>decreased</name>
  </biological-action>

  <biological-action id="act-0000-4000-8000-000000000002">
    <source>PATO</source>
    <source-id>PATO:0000912</source-id>
    <name>increased</name>
  </biological-action>

  <key-event id="aaaaaaaa-0000-4000-8000-000000000100">
    <title>Reduced testosterone synthesis in Leydig cells</title>
    <short-name>Reduced testosterone synthesis</short-name>
    <biological-organization-level>Cellular</biological-organization-level>
    <description>Leydig cells produce less testosterone.</description>
    <biological-events>
      <biological-event object-id="obj-0000-4000-8000-000000000001"
                        process-id="prc-0000-4000-8000-000000000001"
                        action-id="act-0000-4000-8000-000000000001"/>
    </biological-events>
  </key-event>

</data>
```

#### `frontend/src/components/__tests__/AopAssessmentsPanel.test.tsx`

```tsx
/**
 * The console's AOP assessments tab (NU-06).
 *
 * The clauses: the row count equals the API's, and Open lands on that
 * record's assessment screen. Plus the one property the task names in its
 * action — a status chip that is not colour-only.
 */
import { describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, within } from '@testing-library/react'

const get = vi.fn()

vi.mock('axios', () => {
  const instance = {
    get: (...args: unknown[]) => get(...args),
    post: vi.fn(),
    put: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  }
  return { default: instance }
})

import AopAssessmentsPanel, { progressLabel, readinessLabel } from '../AopAssessmentsPanel'

const ROWS = [
  { id: 'aop-eval-1', aop_id: '42', title: 'CYP17 inhibition leading to infertility',
    version: 1, created_at: '2026-12-01T10:00:00Z', n_kers: 6, n_done: 4,
    export_ready: false, export_blockers: ['2 relationship(s) are not assessed (1688, 1689).'] },
  { id: 'aop-eval-2', aop_id: '150', title: 'Thyroid peroxidase inhibition',
    version: 2, created_at: '2026-11-02T10:00:00Z', n_kers: 3, n_done: 3,
    export_ready: true, export_blockers: [] },
  { id: 'aop-eval-3', aop_id: 'user:ab12', title: 'A pathway drafted here',
    version: 1, created_at: '2026-10-03T10:00:00Z', n_kers: 0, n_done: 0,
    origin: 'user', export_ready: false, export_blockers: ['It has no relationships.'] },
]

describe('the row count equals the API\u2019s', () => {
  it('draws one row per record the API returned', () => {
    render(<AopAssessmentsPanel rows={ROWS} />)
    expect(screen.getAllByTestId('aop-row')).toHaveLength(ROWS.length)
    expect(screen.getByTestId('aop-row-count').textContent)
      .toContain(`${ROWS.length} of ${ROWS.length}`)
  })

  it('fetches the list when it is not supplied', async () => {
    get.mockResolvedValueOnce({ data: ROWS })
    render(<AopAssessmentsPanel />)
    expect(await screen.findAllByTestId('aop-row')).toHaveLength(3)
    expect(get).toHaveBeenCalledWith('/api/aops')
  })

  it('says how many of how many are shown when a filter hides rows', () => {
    render(<AopAssessmentsPanel rows={ROWS} />)
    fireEvent.change(screen.getByLabelText('Filter AOP assessments'),
      { target: { value: 'thyroid' } })
    expect(screen.getAllByTestId('aop-row')).toHaveLength(1)
    expect(screen.getByTestId('aop-row-count').textContent).toContain('1 of 3')
  })

  it('sorts without losing or inventing a row', () => {
    render(<AopAssessmentsPanel rows={ROWS} />)
    fireEvent.click(screen.getByText('AOP'))
    expect(screen.getAllByTestId('aop-row')).toHaveLength(3)
  })
})

describe('Open lands on that record\u2019s assessment screen', () => {
  it('links to #/aop/<id>, one per row', () => {
    render(<AopAssessmentsPanel rows={ROWS} />)
    const links = screen.getAllByText('Open')
    expect(links.map((a) => a.getAttribute('href'))).toEqual([
      '#/aop/aop-eval-1', '#/aop/aop-eval-2', '#/aop/aop-eval-3',
    ])
  })

  it('hands the id to the caller as well, for a console that keeps state', () => {
    const opened: string[] = []
    render(<AopAssessmentsPanel rows={ROWS} onOpen={(id) => opened.push(id)} />)
    fireEvent.click(screen.getAllByText('Open')[1])
    expect(opened).toEqual(['aop-eval-2'])
  })
})

describe('the status chip is not colour-only', () => {
  it('writes the progress in the chip', () => {
    render(<AopAssessmentsPanel rows={ROWS} />)
    const rows = screen.getAllByTestId('aop-row')
    expect(within(rows[0]).getByText('4/6 assessed')).toBeTruthy()
    expect(within(rows[1]).getByText('all 3 assessed')).toBeTruthy()
    expect(within(rows[2]).getByText('no relationships')).toBeTruthy()
  })

  it('writes the export readiness in the chip', () => {
    render(<AopAssessmentsPanel rows={ROWS} />)
    const rows = screen.getAllByTestId('aop-row')
    expect(within(rows[0]).getByText('not export ready')).toBeTruthy()
    expect(within(rows[1]).getByText('export ready')).toBeTruthy()
  })

  it('states what it means when the API did not say', () => {
    const row = { ...ROWS[0], export_ready: undefined }
    expect(readinessLabel(row as never)).toBe('readiness not reported')
    expect(progressLabel({ ...ROWS[0], n_done: 0 })).toBe('0/6 assessed')
  })
})

describe('an authored AOP is not printed as an AOP-Wiki number', () => {
  it('says it was authored here', () => {
    render(<AopAssessmentsPanel rows={ROWS} />)
    expect(screen.getByText('Authored here')).toBeTruthy()
    expect(screen.queryByText('AOP user:ab12')).toBeNull()
  })
})
```

#### `frontend/src/components/__tests__/ProjectAopControls.test.tsx`

```tsx
/**
 * The projects UI for AOPs and the privacy controls (NU-10, NP-04).
 *
 * What is asserted here:
 *
 * * the Evidence bank notice sits beside the visibility control and in the
 *   project-creation dialog (NP-04's acceptance clause);
 * * the level is written out, so the badge is not colour-only;
 * * `public` is a tool administrator's to set (NP-06), and a component set
 *   more openly than its project asks for a confirmation (NP-05);
 * * a project card shows only the AOPs the API returned FOR THAT PROJECT, so
 *   a member of project B is never shown an AOP of project A \u2014 the server
 *   side of that clause is NA-16's test.
 */
import { describe, expect, it } from 'vitest'
import { fireEvent, render, screen, within } from '@testing-library/react'

import {
  AopChips, BANK_NOTICE, BankNotice, MoveToProject, ProjectSelector,
  VisibilityBadge, VisibilityControl,
} from '../ProjectAopControls'

const PROJECTS = [{ id: 'p1', name: 'Thyroid AOPs' },
  { id: 'p2', name: 'Reproductive AOPs' }]

const AOPS = [
  { id: 'aop-1', aop_id: '42', title: 'CYP17', n_done: 2, n_kers: 4 },
  { id: 'aop-2', aop_id: 'user:ab', title: 'Drafted here', n_done: 0,
    n_kers: 0, origin: 'user' },
]

describe('NP-04: what is never private', () => {
  it('puts the notice beside the visibility control', () => {
    render(<VisibilityControl scope="project" level="private"
      onChange={() => undefined} />)
    const control = screen.getByTestId('visibility-control-project')
    expect(within(control).getByTestId('bank-notice').textContent)
      .toBe(BANK_NOTICE)
  })

  it('puts the same notice in the creation dialog', () => {
    render(<div data-testid="creation-dialog">
      <ProjectSelector projects={PROJECTS} value="" onChange={() => undefined} />
      <BankNotice />
    </div>)
    expect(within(screen.getByTestId('creation-dialog'))
      .getByTestId('bank-notice').textContent).toBe(BANK_NOTICE)
  })

  it('names the bank and says a private project still feeds it', () => {
    expect(BANK_NOTICE).toMatch(/Evidence bank/)
    expect(BANK_NOTICE).toMatch(/private project/)
  })
})

describe('the badge is text, not a colour', () => {
  it('writes the level and what it means', () => {
    render(<VisibilityBadge level="platform" />)
    const badge = screen.getByTestId('visibility-badge')
    expect(badge.textContent).toMatch(/Platform/)
    expect(badge.textContent).toMatch(/every approved user may read/)
    expect(badge.getAttribute('data-level')).toBe('platform')
  })

  it('says what inherit means rather than leaving it blank', () => {
    render(<VisibilityBadge level="inherit" />)
    expect(screen.getByTestId('visibility-badge').textContent)
      .toMatch(/whatever the project is set to/)
  })
})

describe('who may set what', () => {
  it('disables public for a user who is not a tool administrator', () => {
    render(<VisibilityControl scope="project" level="private"
      onChange={() => undefined} />)
    const option = screen.getByRole('option', { name: /Public/ }) as HTMLOptionElement
    expect(option.disabled).toBe(true)
    expect(option.textContent).toMatch(/a tool administrator sets this/)
  })

  it('offers public to an administrator', () => {
    render(<VisibilityControl scope="project" level="private" isAdmin
      onChange={() => undefined} />)
    const option = screen.getByRole('option', { name: /Public/ }) as HTMLOptionElement
    expect(option.disabled).toBe(false)
  })

  it('asks for a confirmation before a component is more open than its project',
    () => {
      const changes: [string, boolean][] = []
      render(<VisibilityControl scope="component" level="inherit"
        parentLevel="private"
        onChange={(l, c) => changes.push([l, c])} />)
      fireEvent.change(screen.getByLabelText('Who may read this'),
        { target: { value: 'platform' } })
      expect(changes).toEqual([])
      expect(screen.getByTestId('more-open-confirmation').textContent)
        .toMatch(/recorded against your name/)
      fireEvent.click(screen.getByText('Confirm and record'))
      expect(changes).toEqual([['platform', true]])
    })

  it('needs no confirmation for a level no wider than the project', () => {
    const changes: [string, boolean][] = []
    render(<VisibilityControl scope="component" level="inherit"
      parentLevel="platform" onChange={(l, c) => changes.push([l, c])} />)
    fireEvent.change(screen.getByLabelText('Who may read this'),
      { target: { value: 'private' } })
    expect(changes).toEqual([['private', false]])
  })
})

describe('a project selector when creating an AOP', () => {
  it('offers the projects and chooses none by default', () => {
    const chosen: string[] = []
    render(<ProjectSelector projects={PROJECTS} value=""
      onChange={(id) => chosen.push(id)} />)
    expect(screen.getByText('An AOP belongs to a project; it is who may open '
      + 'it afterwards.')).toBeTruthy()
    fireEvent.change(screen.getByLabelText('Project this AOP belongs to'),
      { target: { value: 'p2' } })
    expect(chosen).toEqual(['p2'])
  })
})

describe('AOP chips on project cards', () => {
  it('shows one chip per AOP the API returned for this project', () => {
    render(<AopChips aops={AOPS} />)
    expect(screen.getAllByTestId('aop-chip')).toHaveLength(2)
  })

  it('shows nothing for a project the API returned no AOP for', () => {
    render(<AopChips aops={[]} />)
    expect(screen.getByTestId('aop-chips-empty').textContent)
      .toMatch(/No AOP in this project yet/)
    expect(screen.queryAllByTestId('aop-chip')).toHaveLength(0)
  })

  it('never prints an authored AOP as an AOP-Wiki number', () => {
    render(<AopChips aops={AOPS} />)
    const chips = screen.getAllByTestId('aop-chip').map((c) => c.textContent)
    expect(chips[1]).toMatch(/Authored here/)
    expect(chips.join(' ')).not.toMatch(/AOP user:/)
  })

  it('carries the progress in words', () => {
    render(<AopChips aops={AOPS} />)
    expect(screen.getAllByTestId('aop-chip')[0].textContent)
      .toMatch(/2\/4 assessed/)
  })
})

describe('Move to project', () => {
  it('offers every project except the one it is in', () => {
    render(<MoveToProject aop={AOPS[0]} projects={PROJECTS}
      currentProjectId="p1" onMove={() => undefined} />)
    expect(screen.queryByRole('option', { name: 'Thyroid AOPs' })).toBeNull()
    expect(screen.getByRole('option', { name: 'Reproductive AOPs' })).toBeTruthy()
  })

  it('names both ends of the move', () => {
    const moves: [string, string][] = []
    render(<MoveToProject aop={AOPS[0]} projects={PROJECTS}
      currentProjectId="p1" onMove={(a, p) => moves.push([a, p])} />)
    fireEvent.change(screen.getByLabelText('Move to project'),
      { target: { value: 'p2' } })
    fireEvent.click(screen.getByText('Move'))
    expect(moves).toEqual([['aop-1', 'p2']])
  })

  it('says so when there is nowhere to move it to', () => {
    render(<MoveToProject aop={AOPS[0]} projects={[PROJECTS[0]]}
      currentProjectId="p1" onMove={() => undefined} />)
    expect(screen.getByText('You are a member of no other project.')).toBeTruthy()
  })
})
```

#### `frontend/src/components/__tests__/hashRoute.test.ts`

```ts
/**
 * The hash router carries one identifier (NU-06).
 *
 * `#/aop/<id>` has to survive a reload and be copyable, which is why the id
 * is in the URL and not in component state.
 */
import { describe, expect, it } from 'vitest'
import { parseHash, routeHref } from '../../useHashRoute'

describe('parseHash', () => {
  it('reads a bare route', () => {
    expect(parseHash('#/aop')).toEqual({ route: 'aop', id: null })
    expect(parseHash('#/explorer')).toEqual({ route: 'explorer', id: null })
  })

  it('reads a route with an identifier', () => {
    expect(parseHash('#/aop/aop-eval-1')).toEqual({ route: 'aop', id: 'aop-eval-1' })
  })

  it('decodes an identifier that needed escaping', () => {
    expect(parseHash('#/aop/user%3Aab12').id).toBe('user:ab12')
  })

  it('falls back to the landing page for anything else', () => {
    expect(parseHash('#/nonsense')).toEqual({ route: 'landing', id: null })
    expect(parseHash('')).toEqual({ route: 'landing', id: null })
  })

  it('round-trips through routeHref', () => {
    expect(parseHash(routeHref('aop', 'user:ab12'))).toEqual(
      { route: 'aop', id: 'user:ab12' })
    expect(routeHref('aop')).toBe('#/aop')
  })
})
```

#### `frontend/src/components/aop/__tests__/HandbookAssessment.test.tsx`

```tsx
/**
 * The AOP assessment screen in Handbook order 4A\u20134G (NH-17), over the DOM.
 *
 * The two acceptance clauses:
 *
 *  1. there is no AOP-wide High/Moderate/Low element. Every confidence value
 *     drawn here either belongs to one relationship (it carries `data-ker`)
 *     or is \u00a74B essentiality, which the Handbook places at AOP level and
 *     which is the only AOP-level call it defines;
 *  2. every block shows the KER evaluation id and version it rests on.
 *
 * The fixture is the payload the backend actually emits: it was generated
 * from `build_assessment_view` over the Python test record, so a change to
 * the contract shows up here as a failing test rather than as a screen that
 * quietly renders nothing.
 */
import { describe, expect, it, vi } from 'vitest'
import { render, screen, within } from '@testing-library/react'

vi.mock('axios', () => {
  const instance = {
    get: vi.fn(() => new Promise(() => undefined)),
    post: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  }
  return { default: instance }
})

import HandbookAssessment, { type AssessmentView } from '../HandbookAssessment'
import fixture from '../../../fixtures/shape/aop_assessment_view.json'

function view(): AssessmentView {
  return JSON.parse(JSON.stringify(fixture)) as AssessmentView
}

const RATING_WORD = /^(High|Moderate|Low|Not Specified)$/

describe('Handbook order', () => {
  it('draws the seven sections in the order \u00a74 states', () => {
    render(<HandbookAssessment view={view()} />)
    const sections = screen.getAllByTestId('handbook-section')
    expect(sections.map((s) => s.getAttribute('data-section')))
      .toEqual(['4A', '4B', '4C', '4D', '4E', '4F', '4G'])
  })

  it('puts each table under the section it belongs to', () => {
    render(<HandbookAssessment view={view()} />)
    const section = (id: string) => screen.getAllByTestId('handbook-section')
      .find((s) => s.getAttribute('data-section') === id)!
    expect(within(section('4B')).getByTestId('table-table2')).toBeTruthy()
    expect(within(section('4C')).getByTestId('table-table6')).toBeTruthy()
    expect(within(section('4D')).getByTestId('table-table7')).toBeTruthy()
  })
})

describe('Done when: no AOP-wide High/Moderate/Low element', () => {
  it('gives every rating a KER, except \u00a74B essentiality', () => {
    const { container } = render(<HandbookAssessment view={view()} />)
    const rated = Array.from(container.querySelectorAll('[data-rating]'))
    expect(rated.length).toBeGreaterThan(0)
    for (const el of rated) {
      const scoped = el.hasAttribute('data-ker')
        || el.getAttribute('data-scope') === 'essentiality-4B'
      expect(scoped).toBe(true)
    }
  })

  it('draws no rating word that belongs to no block', () => {
    const { container } = render(<HandbookAssessment view={view()} />)
    const loose = Array.from(container.querySelectorAll('span, strong, td'))
      .filter((el) => RATING_WORD.test((el.textContent ?? '').trim()))
      // A rating word is legitimate inside a scoped call element, and in the
      // cell that wraps one. What this looks for is a rating word drawn
      // somewhere that names no owner at all.
      .filter((el) => !el.hasAttribute('data-rating')
        && !el.closest('[data-rating]')
        && !el.querySelector('[data-rating]'))
    expect(loose.map((el) => el.textContent)).toEqual([])
  })

  it('states in \u00a74C that no aggregate is produced', () => {
    render(<HandbookAssessment view={view()} />)
    expect(screen.getByText(/No AOP-wide confidence value/)).toBeTruthy()
  })

  it('has exactly one essentiality call, in \u00a74B', () => {
    render(<HandbookAssessment view={view()} />)
    const calls = screen.getAllByTestId('essentiality-call')
    // The section heading states it and the table repeats it for the row;
    // both are the same \u00a74B call and neither is a second verdict.
    expect(new Set(calls.map((c) => c.getAttribute('data-rating'))).size).toBe(1)
    for (const call of calls) {
      expect(call.closest('[data-section]')?.getAttribute('data-section'))
        .toBe('4B')
    }
  })
})

describe('Done when: every block names the evaluation and version', () => {
  it('writes an evaluation id and version under every section', () => {
    render(<HandbookAssessment view={view()} />)
    for (const section of screen.getAllByTestId('handbook-section')) {
      const entries = within(section).getAllByTestId('rests-on-entry')
      expect(entries.length).toBeGreaterThan(0)
      for (const entry of entries) {
        expect(entry.getAttribute('data-evaluation')).toBeTruthy()
        expect(Number(entry.getAttribute('data-version'))).toBeGreaterThan(0)
      }
    }
  })

  it('writes the evaluation beside each call row too', () => {
    render(<HandbookAssessment view={view()} />)
    for (const row of screen.getAllByTestId('call-row')) {
      expect(row.textContent).toMatch(/evaluation e\d v\d/)
    }
  })
})

describe('a KER call is read-only here', () => {
  it('says so on every call row, and says where it is editable', () => {
    render(<HandbookAssessment view={view()} />)
    for (const row of screen.getAllByTestId('call-row')) {
      expect(row.textContent).toContain('read-only here')
    }
    expect(screen.getByText(/assessed on its own KER page/i)).toBeTruthy()
  })
})

describe('staleness and the banner', () => {
  it('flags a relationship that was re-assessed after the copy', () => {
    render(<HandbookAssessment view={view()} />)
    expect(screen.getByTestId('stale-banner').textContent)
      .toContain('KER 1688')
  })

  it('draws no stale banner when nothing is stale', () => {
    const clean = view()
    clean.stale_kers = []
    render(<HandbookAssessment view={clean} />)
    expect(screen.queryByTestId('stale-banner')).toBeNull()
  })

  it('shows the independence statement', () => {
    render(<HandbookAssessment view={view()} />)
    expect(screen.getByTestId('independence-banner').textContent)
      .toMatch(/not AOP-Wiki/)
  })
})

describe('the concordance and factor tables', () => {
  it('prints a cell value or says it was not reported, never a guess', () => {
    render(<HandbookAssessment view={view()} />)
    const cells = screen.getAllByTestId('concordance-cell')
    expect(cells.length).toBeGreaterThan(0)
    for (const cell of cells) {
      const text = (cell.textContent ?? '').trim()
      expect(text === 'not reported' || /:/.test(text)).toBe(true)
    }
  })

  it('names both relationships on a shared modulating factor', () => {
    render(<HandbookAssessment view={view()} />)
    const kerCells = screen.getAllByTestId('factor-kers').map((c) => c.textContent)
    expect(kerCells).toContain('1688, 1689')
  })
})
```

#### `frontend/src/components/aop/__tests__/AopEditPanel.test.tsx`

```tsx
/**
 * `AopEditPanel` (NU-09).
 *
 * The acceptance clauses:
 *
 * * a user-authored key event persists with no AOP-Wiki link;
 * * a wiki title is read-only unless it is forked.
 *
 * Plus the three the action names: the panel has Details, Key events and
 * Relationships sections, structured fields are controlled pickers, and every
 * edit is logged with its author.
 */
import { describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'

interface VersionRow { version: number; created_by: string;
  created_at: string; change_note: string }
const emptyVersions: VersionRow[] = []
const get = vi.fn(() => Promise.resolve({ data: { versions: emptyVersions } }))
const post = vi.fn(() => Promise.resolve({ data: { id: 'uke:new', kind: 'ke' } }))
const put = vi.fn(() => Promise.resolve({ data: { id: 'uke:1', kind: 'ke' } }))

vi.mock('axios', () => {
  const instance = {
    get: (...a: unknown[]) => get(...(a as [])),
    post: (...a: unknown[]) => post(...(a as [])),
    put: (...a: unknown[]) => put(...(a as [])),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  }
  return { default: instance }
})

import AopEditPanel, {
  AUTHORED_BADGE, type AuthoredEntity, type SidePanelProps,
} from '../AopEditPanel'

const ENTITY: AuthoredEntity = {
  id: 'uke:1', kind: 'ke', version: 1, etag: '"uke:1.1.abc"', derived_from: '',
  payload: {
    structure: {
      id: 'uke:1', title: 'Reduced testosterone synthesis',
      description: 'Leydig cells produce less testosterone.',
      biological_organization_level: 'Cellular', aop_wiki_id: null,
      source: 'Other', origin: 'custom',
    },
  },
}

/** A stand-in for NU-02's SidePanel, to the interface this panel assumes. */
function TestPanel({ title, onClose, children, footer }: SidePanelProps) {
  return (
    <div role="dialog" aria-label={title} data-panel="injected"
      data-testid="aop-edit-panel">
      {children}{footer}
      <button onClick={onClose}>Close</button>
    </div>
  )
}

describe('the panel sits on a side panel it does not own', () => {
  it('uses the injected panel when one is given', () => {
    render(<AopEditPanel entity={ENTITY} onClose={() => undefined}
      panel={TestPanel} />)
    expect(screen.getByTestId('aop-edit-panel').getAttribute('data-panel'))
      .toBe('injected')
    expect(screen.queryByTestId('fallback-notice')).toBeNull()
  })

  it('says so in the DOM when it is running without one', () => {
    render(<AopEditPanel entity={ENTITY} onClose={() => undefined} />)
    expect(screen.getByTestId('aop-edit-panel').getAttribute('data-panel'))
      .toBe('fallback')
    expect(screen.getByTestId('fallback-notice').textContent)
      .toMatch(/traps no focus/)
  })

  it('has the three sections the task names', () => {
    render(<AopEditPanel entity={ENTITY} onClose={() => undefined}
      panel={TestPanel} />)
    expect(screen.getByTestId('section-details')).toBeTruthy()
    expect(screen.getByTestId('section-key-events')).toBeTruthy()
    expect(screen.getByTestId('section-relationships')).toBeTruthy()
  })
})

describe('a user-authored entity persists with no AOP-Wiki link', () => {
  it('badges it as authored here', () => {
    render(<AopEditPanel entity={ENTITY} onClose={() => undefined}
      panel={TestPanel} />)
    const badge = screen.getByTestId('origin-badge')
    expect(badge.getAttribute('data-origin')).toBe('user')
    expect(badge.textContent).toBe(AUTHORED_BADGE)
  })

  it('draws no AOP-Wiki link for it', () => {
    const { container } = render(<AopEditPanel entity={ENTITY}
      onClose={() => undefined} panel={TestPanel} />)
    const links = Array.from(container.querySelectorAll('a'))
      .map((a) => a.getAttribute('href') ?? '')
    expect(links.filter((h) => h.includes('aopwiki.org'))).toEqual([])
  })

  it('saves an edit against the authored routes, with If-Match', async () => {
    render(<AopEditPanel entity={ENTITY} onClose={() => undefined}
      panel={TestPanel} />)
    fireEvent.change(screen.getByLabelText('Title'),
      { target: { value: 'A revised title' } })
    fireEvent.click(screen.getByTestId('save'))
    await waitFor(() => expect(put).toHaveBeenCalled())
    const [url, body, config] = put.mock.calls[0] as unknown as
      [string, Record<string, unknown>, { headers: Record<string, string> }]
    expect(url).toBe('/api/authored/ke/uke%3A1')
    expect(body.title).toBe('A revised title')
    expect(config.headers['If-Match']).toBe(ENTITY.etag)
  })

  it('creates a new key event when there is nothing to edit yet', async () => {
    render(<AopEditPanel onClose={() => undefined} panel={TestPanel} />)
    fireEvent.change(screen.getByLabelText('Title'),
      { target: { value: 'A new key event' } })
    fireEvent.click(screen.getByTestId('save'))
    await waitFor(() => expect(post).toHaveBeenCalled())
    expect((post.mock.calls[0] as unknown as [string])[0])
      .toBe('/api/authored/ke')
  })
})

describe('a wiki title is read-only unless it is forked', () => {
  const wiki = { ...ENTITY, payload: { structure: {
    ...(ENTITY.payload.structure as Record<string, unknown>),
    aop_wiki_id: '100' } } }

  it('disables the title, the description and the level', () => {
    render(<AopEditPanel entity={wiki} wikiId="100" onClose={() => undefined}
      panel={TestPanel} />)
    expect((screen.getByLabelText('Title') as HTMLInputElement).disabled).toBe(true)
    expect((screen.getByLabelText('Description') as HTMLTextAreaElement).disabled)
      .toBe(true)
    expect((screen.getByTestId('picker-level') as HTMLSelectElement).disabled)
      .toBe(true)
  })

  it('offers forking, and says what forking does', () => {
    render(<AopEditPanel entity={wiki} wikiId="100" onClose={() => undefined}
      panel={TestPanel} />)
    expect(screen.getByTestId('fork')).toBeTruthy()
    expect((screen.getByTestId('save') as HTMLButtonElement).disabled).toBe(true)
    expect(screen.getByTestId('fork-notice').textContent)
      .toMatch(/leaves AOP-Wiki's own record untouched/)
  })

  it('forks through the route that re-identifies the copy', async () => {
    render(<AopEditPanel entity={wiki} wikiId="100" onClose={() => undefined}
      panel={TestPanel} />)
    fireEvent.click(screen.getByTestId('fork'))
    await waitFor(() => expect(post).toHaveBeenCalled())
    const [url, body] = post.mock.calls[0] as unknown as
      [string, Record<string, unknown>]
    expect(url).toBe('/api/authored/ke/from-wiki')
    expect(body.wiki_id).toBe('100')
  })

  it('badges it as AOP-Wiki\u2019s, not as authored here', () => {
    render(<AopEditPanel entity={wiki} wikiId="100" onClose={() => undefined}
      panel={TestPanel} />)
    expect(screen.getByTestId('origin-badge').getAttribute('data-origin'))
      .toBe('aopwiki')
  })
})

describe('structured fields are controlled pickers', () => {
  it('offers the biological level as a closed list', () => {
    render(<AopEditPanel entity={ENTITY} onClose={() => undefined}
      panel={TestPanel} />)
    const picker = screen.getByTestId('picker-level') as HTMLSelectElement
    expect(picker.tagName).toBe('SELECT')
    const options = Array.from(picker.options).map((o) => o.value)
    expect(options).toContain('Cellular')
    expect(options).toContain('Organ')
    expect(options[0]).toBe('')
  })
})

describe('every edit is logged with its author', () => {
  it('lists the version history with who wrote each version', async () => {
    get.mockResolvedValueOnce({ data: { versions: [
      { version: 1, created_by: 'L. Ladeira', created_at: '2026-12-01T09:00:00Z',
        change_note: 'created' },
      { version: 2, created_by: 'A. Reviewer', created_at: '2026-12-02T09:00:00Z',
        change_note: 'edited' },
    ] } })
    render(<AopEditPanel entity={ENTITY} onClose={() => undefined}
      panel={TestPanel} author="L. Ladeira" />)
    const entries = await screen.findAllByTestId('edit-log-entry')
    expect(entries.map((e) => e.getAttribute('data-author')))
      .toEqual(['L. Ladeira', 'A. Reviewer'])
    expect(within(screen.getByTestId('edit-log')).getByText(
      /Saving records this edit against L\. Ladeira/)).toBeTruthy()
  })

  it('says plainly when nothing has been recorded yet', async () => {
    render(<AopEditPanel entity={ENTITY} onClose={() => undefined}
      panel={TestPanel} />)
    expect(await screen.findByText('No edit recorded yet.')).toBeTruthy()
  })
})
```

### Generated fixture, not quoted

`frontend/src/fixtures/shape/aop_assessment_view.json` (22 KB) is the payload `build_assessment_view` emits for the Python test record, written out so the DOM test runs against the contract the backend actually produces rather than against a hand-written shape. Regenerate it, rather than editing it, with `build_assessment_view` over `tests/unit/test_aop_assessment_view.py::_record` and `::_children`.

*(Not quoted above: frontend/src/fixtures/shape/aop_assessment_view.json.)*
