# Ponder decision register, round 4

Raised by the five lanes that developed **Phase 6 and all of Phase 7** on 2026-12-11. Reproduced
unedited, grouped by lane, so nothing is lost in summary. Answer by identifier.

**30 decisions.**

| Lane | Count |
|---|---|
| Phase 6 · measure | 0 |
| 7A · interface and colour | 0 |
| 7B and 7C · projects, the AOP tab, authoring | 11 |
| 7D and 7E · page completion and export | 7 |
| 7F, 7G and 7H · catalogue, vocabulary, FAIR | 12 |

## Cross-lane conflicts, which must be settled before any merge

These are not preferences. Two lanes have built incompatible things, and the merge cannot proceed
until each is answered.

| # | Conflict | Raised by |
|---|---|---|
| 1 | **`backend/sources/__init__.py` is created twice, with different contents**, by Phase 3 and by Phase 5, and neither report mentions the other | `OD7G-01` |
| 2 | **Two id schemes mint an authored entity**: Phase 3's `NF-12` (`PK…`) and Phase 5's `NA-04` (`uke:`). The recommendation is NF-12 as canonical with NA-04 forms kept as aliases | `D7B` |
| 3 | **Global migration 6 is claimed twice**: Phase 2's `entities_db` and Phase 5's reservation for `NRL-03`. The recommendation is that `entities_db` keeps 6 | `D7B` |
| 4 | **EMOD means two different things**: "Evidence Model" in the published schema, "Effect Model Description" in the plan | `OD7F-02` |
| 5 | **Which hash-route shape survives**, NU-03's parameter array or the single identifier | `D7B` |

The first three are merge blockers in the strict sense: applying both diffs produces a tree that
does not build or does not migrate.

---

## Phase 6 · measure

*0 decisions, reproduced as the lane wrote them.*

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

## 7A · interface and colour

*0 decisions, reproduced as the lane wrote them.*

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

## 7B and 7C · projects, the AOP tab, authoring

*11 decisions, reproduced as the lane wrote them.*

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

## 7D and 7E · page completion and export

*7 decisions, reproduced as the lane wrote them.*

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

## 7F, 7G and 7H · catalogue, vocabulary, FAIR

*12 decisions, reproduced as the lane wrote them.*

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
