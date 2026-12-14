# Phase 7A, interface and colour

Lane: `frontend-ux`, with `a11y-architect` as second reader on every interactive change and
`dataviz-specialist` as second reader on the NV colour tasks. Base: `c74c6b7` plus the two approved
Phase 1 patches. Work done in a private copy; nothing was written to `/home/ladeira/ponder_dev/ponder`.

## Verdict

**Passed its acceptance test:** NU-03, NU-02, NU-04, NU-07, NU-08, NV-01, NV-02, NV-03, NV-06, and
the interface halves of NS-10, NP-04, UX-02 and UX-11; the frontend gate is green at 19 files and
215 tests, up from 10 and 99, with typecheck and build clean and the backend suite unmoved at 899
passed and 21 skipped.

**Failed its acceptance test:** none outright; UX-12 is **partly met** and is reported as such, because
its third clause asks for a placeholder on every `shell` surface and three of those surfaces are
written, wired and tested, so the clause cannot be satisfied without either a false placeholder or a
`built` claim that rests on P-26, which needs a live backend.

**Not exercised:** every server-side half. No backend file was edited, so the two export handlers
still accept a partial run, `Content-Disposition` still carries the placeholder name, and
`GET /admin/users/{id}` does not exist; `.env` is masked, so no provider call, no ORCID round trip
and no live route was touched, and nothing here is evidence about what any server does.

**The owner must decide:** six items, 7A-01 to 7A-06, below; the two that block other work are the
`adjacency` default that now carries a drawing meaning (7A-01) and the version channel for the
drawer's stale check (7A-04).

## Declarations

- **Scope reduction, stated up front.** NU-05 (P3, move the `AdminEditModal` consumers onto
  `SidePanel`) was **not reached**. It is the only item of my scope left untouched. Everything else
  in 7A was attempted and is reported with its evidence.
- **UX-12 was delivered in part**, three clauses of four. See its section for exactly which.
- **No backend diff is offered for any task.** Four tasks in my scope have a server half (UX-02,
  UX-11, UX-10, NS-10). Every file those halves live in was rewritten by the unmerged Phase 2 diff,
  so a patch from me would collide with it line for line. Each server half is specified in words and
  handed over.
- **No substitution of data or method.** The colour arithmetic runs on the shipped release census
  (`frontend/public/aopwiki_graph_data.json`, 2.0 MB, read from disk by the test), and the pathway
  tests run on the committed shape fixture, which is the full 12-relationship record.
- **One file outside my scope was edited**, `src/__tests__/links.test.ts`, one function. See
  "A latent defect my change exposed".

## What I RAN, and what I only READ

| Ran | Result |
|---|---|
| `npm ci` | clean install |
| `npm run typecheck` | clean, before and after |
| `npm run build` | clean, built in 3.1 s |
| `npx vitest run` at base | 10 files, 99 tests, all passed |
| `npx vitest run` after | **19 files, 215 tests, all passed** |
| `python -m pytest tests -q` after | **899 passed, 21 skipped**, unchanged from the stated baseline |
| Colour arithmetic in Python, then ported to TypeScript and re-run under vitest | both agree |

| Read, not run | Why it matters |
|---|---|
| `PONDER_PHASE2_SECURITY_REVIEW.md` | the policy tiers NS-10 is written against, and the four broken callers |
| `PONDER_PHASE4_doc_updater_report.md` | the retired phrase list, and two hunks that touch files I edit |
| `backend/api/app.py:977-988` | `may_export_aopwiki` exists and nothing called it |
| `backend/api/aop_policy.py` as Phase 2 rewrites it | UX-10 is already closed there |

Nothing in this report raises an item's status on a reading alone. Where the only evidence is a
reading, the item is marked read.

## Task by task

### UX-02 (P0) Export gating for a partial run

> *Accept:* `tests/unit/test_export_gating.py` asserts that `GET /evaluation/{id}/aopwiki.zip` and
> `/aopwiki.html` return 409 with a named reason for a record whose `completeness.partial` is true,
> and 200 once `accept-complete` has been posted, with the acceptance note present in the page. A
> component test asserts both affordances render disabled with the reason for a partial record.

**Component clause: MET and RAN.** `src/components/__tests__/exportGating.test.tsx`, 10 tests. Both
affordances, the header menu item and the export page row, render refused with the reason on them
for a partial record, and the reason is the server's own flag.

The flag is read from `GET /evaluation/{id}/completeness`, which already returns
`may_export_aopwiki` at `app.py:987` and which no client called. It is **not** recomputed from the
`completeness.partial` field embedded in the evaluation record, so the client and the server can
disagree only if the server disagrees with itself.

One judgement, stated because it is reversible: when the completeness request itself fails, the
control stays as it was and the server decides. A status request that did not complete is no
evidence that a run is partial, and an installation where that route is slow would otherwise lose
every export. The server refusal is the authority; the control is the courtesy of saying so before
the click.

**Server clause: NOT EXERCISED.** The two handlers still accept a partial run, and the generated page
still carries no acceptance stamp. What the handler needs: read `completeness.partial` on the stored
record, refuse with 409 and the sentence the panel shows, and stamp a page generated from an
accepted-as-complete run with who accepted it and when. The file is `backend/api/app.py`, which the
Phase 2 diff rewrites.

### UX-10 (P1) AOP exports gated on `signed_in` while the interface says `export`

> *Accept:* `tests/unit/test_route_policy.py` gains an assertion that every route whose path ends
> `report`, `report.html`, `aopwiki.html`, `aopwiki.zip`, `session-log` or `xml` requires `export`; a
> read-only caller with `export` revoked is refused both AOP export routes.

**Already closed by Phase 2. READ, not run.** The Phase 2 diff reclassifies
`GET /aop/{aop_eval_id}/report` and `GET /aop/{aop_eval_id}/aopwiki.zip` from `signed_in` to
`export`. The interface at `AopAssessment.tsx:100-124` already gates its menu on `canExport` and
tells a caller without it that exporting needs export rights in this project, so interface and
server now agree and **no frontend change was needed**. The suffix assertion belongs to the lane that
owns `test_route_policy.py` and is handed over.

### UX-11 (P1) Every AOP-Wiki page export downloads as `sample.zip`

> *Accept:* A component test asserts neither affordance carries a literal `download` value; a backend
> test asserts the `Content-Disposition` filename contains the KER id and the version and matches
> `^KER-[0-9A-Za-z_.:-]+-v[0-9]+-aopwiki\.zip$`.

**Component clause: MET and RAN.** Both `download="sample.zip"` literals are gone and two tests assert
their absence, including one that greps the rendered panel for the string. `grep -rn "sample.zip"
frontend/src` is now empty.

**Backend clause: NOT EXERCISED**, `app.py:1297` still sets the placeholder.

**One site deliberately left alone.** `AopAssessment.tsx:116` sets
`download={`AOP-${record.aop_id}-aopwiki.zip`}`, which is a distinguishing name and is the pattern
the audit held up as correct. Removing it so that one place decides is right in principle, and the
line sits inside the hunk the Phase 4 diff edits. Left for whoever applies that diff; see 7A-06.

### UX-12 (P2) `features.ts` marks shipped surfaces as shells

> *Accept:* A test enumerates `FEATURES` and fails if a `shell` key has no `UnderConstruction` call
> site or a `built` key has one, and if the count in `PlatformPanel.tsx:58` differs from the number of
> reachable `UnderConstruction` blocks.

**PARTLY MET. Three clauses of four, and the fourth is declared open.**

Met and run, `src/__tests__/features.test.ts`, 5 tests:

1. `UnderConstruction` is split. `EmptyState` is a new export of the same module and says "this run
   produced none of these" in the run's own terms. All four call sites move to it: they were
   `degradations`, `prismaCoverage`, `runConfiguration` and `studyRecordTable`, every one of them a
   `built` feature. A reader with a clean run was being told that four shipped surfaces were
   unimplemented.
2. No `built` key has an `UnderConstruction` call site. The test scans the source through Vite's own
   glob and fails if one appears.
3. The count in the build-status card is derived from `FEATURES`, and the comment at `App.tsx:104`,
   which said fourteen unfinished surfaces while the registry held six, no longer carries a number.
4. `contractVerified` exists as a separate field and is `false` on the three AOP keys, so "built" and
   "has spoken to a server" are two claims. A test fails if anything claims `contractVerified: true`,
   since no live check has been run from here.

**Not met, and why.** The clause "a `shell` key with no `UnderConstruction` call site fails" cannot
pass today. Making it pass means one of two things: render a placeholder over `aopWorkspace`,
`aopLevelPlacement` and `aopOverallAssessment`, which are written, wired and covered by 55 passing
tests, or set those three to `built`, which the task itself conditions on P-26 confirming the
contract against a live backend. I have no backend and no key, so I cannot confirm it. The three
keys stay `shell` with `contractVerified: false`, which is the strongest statement the evidence
supports. This is decision 7A-03.

`keReconciliation` was **not** moved to `shell`. The task asks for it on the ground that P-03 part 4
is unimplemented at `EvaluationPanel.tsx:1227`. Moving it would then require a placeholder on a
reconciliation surface that `AopAuthor.test.tsx` exercises in five passing tests, which is the same
contradiction as above. Handed to 7A-03 with the rest.

### NU-03 (P1) Hash routes with parameters

> *Done when:* the existing routes still resolve, and `#/console/users/abc` yields params
> `['users','abc']`.

**MET and RAN.** `src/__tests__/useHashRoute.test.ts`, 14 tests. Both clauses are asserted directly.
`parseHash` is pure and exported, so the route table is testable without a window.

The hook returns `[route, navigate, params]`, keeping the first two places exactly as they were, so
every existing call site compiles unchanged. `console` joins the route list, which is what lets a
drawer inside the console have an address. Unknown first segments still resolve to `landing`.
Trailing slashes, repeated separators, percent-encoding and a malformed escape are each covered;
the last one returns the raw segment instead of throwing, because a mistyped URL should land
somewhere instead of taking down the application shell.

### NU-02 (P1) Reusable `SidePanel`, absorbing UX-08's fix

> *Done when:* Tab never leaves the panel; Escape closes a clean panel and returns focus; Escape on a
> dirty panel prompts.

**MET and RAN.** `src/components/__tests__/SidePanel.test.tsx`, 12 tests, driven with
`@testing-library/user-event` so the Tab cycle is exercised with real key events. Twelve presses in
each direction, asserting containment after every one.

The three clauses, and the rest of the action list: portal into `document.body`, `role="dialog"` with
`aria-modal` and a name taken from its own heading, focus moved in on open and returned to the opener
on close, Escape, a dirty guard that offers "Keep editing" and "Discard changes", `min(480px, 100vw)`
so the width rule is one CSS expression, no slide transition under
`prefers-reduced-motion: reduce`, a sticky footer, and a `Field` helper that generates `htmlFor` and
`id` together.

UX-08's fix lives in `src/components/useDialog.ts`, which `SidePanel` consumes. It carries the focus
trap, the initial focus, the focus return and the Escape handler, plus `useMenuDismiss` for the
dropdown half of UX-08, which closes a menu on Escape, on an outside click and on focus leaving it,
with no pointer event involved. **The hook is written and used by `SidePanel`; the three legacy
overlays (`AboutPanel`, `PlatformPanel`, `AdminEditModal`) and the two export dropdowns are not yet
moved onto it.** That move is NU-05 and the dropdown half of UX-08, and it was not reached.

Accessibility notes from the second reader, applied: the close control is 32 CSS px against a floor of
24 (SC 2.5.8); the focus-return is guarded on the opener still being in the document; a `focusin`
listener pulls focus back if it escapes by a route other than Tab; the dirty prompt is an
`alertdialog` inside the panel, so it is inside the existing cycle instead of nesting a second trap.

### NU-04 (P1) User edit as a right-side drawer

> *Done when:* there is a deep link, Back closes the panel, and no inline-row edit remains.

**MET and RAN.** `src/components/__tests__/Console.userDrawer.test.tsx`, 10 tests, which render the
console and drive it.

All three clauses: `#/console/users/<id>` opens the drawer and selects the Users tab when it is the
entry point; the Edit control is an anchor carrying that href, so it can be copied and opened in a
new tab; `window.history.back()` closes the panel; the row count of the users table is identical
before and after opening, and the inline editor's own heading no longer exists anywhere.

`EditUserRow` and the `editing` state are deleted. The console tracks whether it pushed the drawer's
history entry, so closing pops that entry instead of pushing a second one, and a drawer that was
deep-linked into leaves Back to the browser.

The Edit link is named "Edit the account of {name}". A column of links all called "Edit" is the
anti-pattern the second reader lists first: a reader moving by links learns nothing about where any
of them goes.

### NS-10 (P1) Drawer authorisation contract

> *Done when:* a stale version gets 409, a non-admin gets 403, and the panel never renders a secret.

**Client half MET and RAN; server half NOT EXERCISED.**
`src/components/__tests__/UserEditDrawer.test.tsx`, 15 tests.

What is asserted, with the client driven into each answer:

- a 409 shows the server's sentence, adds that nothing was written, disables Save and offers
  "Re-read the account";
- a 403 renders a refusal that names administrators and no form at all;
- a 404 renders a refusal that says the server answers the same way for an unknown identifier and
  for one the caller may not see, which matches the Phase 2 rule that a route naming a resource
  answers 404;
- the panel renders no secret: a record seeded with `password_hash` and `api_key` is drawn without
  either value anywhere in the document, and `secretFieldsIn` names them so a development build
  logs the leak at the source;
- only changed fields are sent, with `If-Match` carrying the ETag from the GET;
- the pending state, the ORCID iD and the audit trail are shown;
- disable, exclude and "set a new password" are each behind a deliberate second press that states
  the consequence.

**The contract is written against the Phase 2 policy table, not invented.** Phase 2 classifies every
`/admin/...` route in the `admin` tier, and the drawer does not re-derive that rule: it asks the
server and renders the refusal. The four routes it needs are listed in the file's header comment.
`GET /admin/users/{id}` does not exist yet and is the server half of this task.

Nothing here is evidence that any server returns 409, 403 or 404. The three refusals are ones the
client was driven with.

### NU-07 (P1) Pathway edges per Handbook conventions, absorbing NH-02

> *Done when:* every `path[data-ker-id]` has `marker-end`; adjacent edges have no dasharray;
> non-adjacent edges have one; a level-crossing adjacent edge is solid.

**MET and RAN.** `src/components/aop/__tests__/AopPathway.edges.test.tsx`, 17 tests, against the
committed shape fixture and its 12 relationships. All four clauses are asserted over every link in
the record, and the fourth is asserted on KER 1685 by name, which is adjacent and crosses a level:
under the old rule it was drawn dashed and therefore said "non-adjacent" to anyone reading the key.

The rest of the action list:

- Every KER is directed. One marker per edge colour, `orient="auto-start-reverse"`.
- **Solid means adjacent and dashed means non-adjacent, and nothing else.** Level-crossing is now
  carried by the lane the edge runs between and by its colour.
- No two-headed arrows: a test asserts no `path[marker-start]` exists.
- The feedback glyph reads a structured `feedback_loop` field, which is added to `AopKerLink` as
  optional. **Nothing in the backend writes it**, so the glyph appears in no current record; the test
  sets it on a copy of the fixture to exercise the drawing rule.
- A toggle hides the non-adjacent edges from the diagram. It hides them from the **diagram only**:
  the table below keeps every row, because a view that silently drops rows misreports how many
  relationships there are.
- `#9aa0a6` is gone. It measures 2.57:1 against the pathway panel, below the 3:1 floor for a
  non-text graphic, and the test asserts that number so the replacement is justified by a
  measurement. The two edge colours are `#6b7178` at 4.8:1 and `#8a6d1b` at 4.78:1, separated by
  ΔE76 of about 50 under normal, protan, deutan and tritan vision.

**The `adjacency` default is confirmed and is a problem.** `aop/api.ts:60` reads
`adjacency: l.adjacency ?? 'adjacent'`. Under the new rule, that default draws a solid line, which
is now a positive claim of adjacency about a record that made none. Every link authored in Ponder
states it, since the author screen refuses to add one until it does, so the default bites only on
backend data that omits the field. I left it as it was, documented it at the line, and raise it as
7A-01, because changing the `Adjacency` type is a change to a type this lane does not own.

### NU-08 (P2) Legend, highlight and keyboard

> *Done when:* Tab reaches every edge, Enter opens its KER, hover dims the others, and the legend is
> present. The arrow keys keep their level-move meaning.

**MET and RAN**, in the same 17-test file.

Every edge is a `role="button"` group with `tabIndex={0}` and an accessible name that spells out the
direction, the endpoints, the adjacency and the span, because an arrowhead is not announced. Enter
and Space both open the relationship. Hover dims the others and so does focus, from one piece of
state, so the keyboard reader sees what the pointer reader sees. The legend names each of the four
marks in words beside a sample, so it works without colour. The arrow keys are left unbound on the
edges: a test presses ArrowDown and ArrowUp on a focused edge and asserts nothing opens, so the
level-move meaning they carry on the key event cards is intact.

The diagram is no longer `aria-hidden`. It was hidden on the ground that the table below is the
accessible path, which was true while the edges were decoration and stops being true when the task
asks for Enter to open a relationship from the diagram.

A pointer target note from the second reader, applied: a 1.5 px stroke is a target nobody can hit, so
each edge carries a 12 px transparent band along the same curve, and the focus ring is drawn as a
wider halo of the path, since several engines ignore `outline` on SVG.

### NU-05 (P3) Move the `AdminEditModal` consumers onto `SidePanel`

**NOT REACHED.** `DatabasePanel.tsx:579,643` still use `AdminEditModal`, which still has no focus
trap and no Escape. `SidePanel` and `useDialog` are built and tested, so the move is now mechanical:
`AdminEditModal`'s `dismissOnBackdrop={false}` behaviour is already a prop on `SidePanel`, and its
two-step removal maps onto the drawer's `ConfirmButton` pattern.

### NV-01 (P1) Token module

> *Done when:* no hex is shared between the two; the minimum ΔE76 between bar and donut is ≥ 15,
> including under protan, deutan and tritan simulation; every bar token has ≥ 3:1 contrast on white;
> r1 to r4 decrease in luminance.

**MET and RAN.** `src/design/__tests__/tokens.test.ts`, 22 tests, one clause per test so a failure
names the property that broke. The arithmetic lives in `src/design/colour.ts`: WCAG relative
luminance and contrast, CIELAB, ΔE76, and the Viénot, Brettel and Mollon (1999) LMS dichromat
reduction, which is named in the file because a ΔE measured under another model is another number.

Measured, with the hexes the plan specifies:

| Clause | Measured |
|---|---|
| no shared hex | 0 shared |
| min ΔE76 bar vs donut, normal | 29.3 |
| protan | 29.2 |
| deutan | 29.5 |
| tritan | 21.4 |
| contrast on white, lowest bar token | 3.17 (r1 `#9c85ca`) |
| r1 to r4 relative luminance | 0.281, 0.176, 0.101, 0.051 |

The module carries a third namespace, `PATHWAY`, for NU-07's two edge colours, measured by the same
test. It is separate from both of the others because it answers a different question: what kind of
claim an arrow makes.

### NV-02 (P1) Bars use the bar tokens

> *Done when:* bar fills come only from the bar namespace and donut fills only from the donut
> namespace.

**MET for the status panel, which is the scope owner decision OD-01 B leaves.** RAN:
`src/explorer/__tests__/barColours.test.ts`, 11 tests, against the shipped release census read from
`public/`.

Read this clause together with OD-01 B, because as written the two conflict. OD-01 B recolours the
status bars only and leaves the `alevel` and `klevel` bars on their donut colours, so a literal
reading of "bar fills come only from the bar namespace" cannot hold. The test states that scope
instead of hiding it: the status series are asserted to come only from the bar namespace and never
from the donut namespace, and the assessment-level series are asserted to keep their donut colours
and to match the donut above each panel. That correspondence is what OD-01 B protects.

The lookup is by series **name**, and the `col` each series carries in the release JSON is ignored
for the status panel. A test asserts that every drawn status colour differs from the one the data
ships, which is the point of the task: that `col` is a second palette travelling inside the data
file.

The 1 px white separator is a white outline on each segment. On a white panel only the boundaries
between stacked segments show, which is what two adjacent rungs of one ramp need.

**One thing the status panel exposed.** Its five series are Not Specified, Under Development, Under
Review, ESCA Approved and WPHA/WNT Endorsed. The canvas scheme `STATUSC` knew four of them and had
no entry for ESCA Approved, so a node carrying it would have been drawn in `undefined`. No node
carries it today. One map now covers all five, and both spellings of the unspecified category, since
the census says "Not Specified" and the nodes say "Not specified".

### NV-03 (P1) Fix the "lift the gaps" tour step

> *Done when:* the set of lifted segments is unchanged by the recolour.

**MET and RAN**, in the same file. The step identified completed work by comparing the drawn fill to
`#8cba6e`, so a recolour would silently move segments in and out of the lifted set. The flag is now
stamped on each rect from the series' **original** colour at render time, and the step reads the
flag. The test asserts, over every series of every census group, that the new predicate equals the
old one exactly, which is the clause stated as arithmetic.

**A finding this exposed, for the owner.** No status series was ever `#8cba6e`: the endorsed series
is `#4f7f3a`. So the tour step lifts every segment of the status panel, including the endorsed one,
and has always done so. Preserving that is what the acceptance clause demands and is what I did. It
looks unintended. This is 7A-02.

### NV-06 (P2) Canvas schemes on tokens

**MET and RAN.** `STATUSC` is now the one status-to-token map, so the OECD status of an AOP is drawn
the same way on the canvas and in the release bars. Two tests: every status value any node carries
resolves to a bar token, and a node and its bar segment get the same colour for the category whose
spelling differs between the two data sources.

### NV-07

**Cancelled by OD-01 B**, and correctly so: under B the assessment-level bars keep matching their
donuts, so there is no identity exception left to record.

### NP-04 (P1) Tell users what is never private

> *Done when:* a component test finds the notice beside the visibility control and in the creation
> dialog, and the privacy notice (NS-12) names the bank.

**PARTLY MET; the part that exists today is MET and RAN.**
`src/components/EvidenceBankNotice.tsx`, asserted by three tests in the console suite.

- **Creation dialog: met.** The notice stands beside the project-creation form, and beside the
  membership-request form for a user who cannot create a project, so both paths into a project carry
  it.
- **Visibility control: not possible here.** That control is NU-10, in workstream 7B, and does not
  exist in this tree. The notice is one exported component with its sentences exported separately,
  so the two places cannot drift into two different statements, and a test asserts the rendered text
  equals the exported constant.
- **NS-12: not in my scope.** The privacy notice is a document under `docs/legal/`, owned by NT-01.

The wording follows the task: statements extracted and validated in this project become shared
evidence in the Evidence bank, visible to all users. The second sentence is the one a shorter notice
would drop, and it is the one that matters: the papers a private project reads and the mechanisms it
looks at become visible through the bank, together with the verbatim quote and its identifier. The
names of the project, the assessment and anything authored inside it do not, which is the Phase 2
redaction, stated so the notice does not overclaim in the other direction.

### The four frontend callers Phase 2 breaks

Fixed, all four, and reported against the table in the Phase 2 review.

| Caller | What I did |
|---|---|
| `Console.tsx:424` `POST /api/projects` | The creation form is administrator-only now and posts to `/api/admin/projects`. A non-admin sees a membership-request form in its place. |
| `Console.tsx:347,382` `POST /api/projects/{id}/members` | Both non-admin arms are gone. The rights `select` and the grant control are administrator-only; the grant-by-address control is replaced by `POST /api/projects/request-membership`. |
| `Console.tsx:366` `DELETE /api/projects/{id}/members/{uid}` | Now `/api/admin/projects/{id}/members/{uid}`, administrator-only. |
| `JobProgress.tsx:121` `GET /api/jobs/{id}` | **READ, no change needed.** It reads `status`, `error` and `evaluation_id`, all three inside the eight-field projection. |

Two tests assert the split: a non-admin is offered "Request access" and no "Create", an
administrator the reverse.

The grant-by-address control is gone for a reason worth repeating in the interface, and the
replacement text says it: that control made every project creator an account-enumeration oracle,
because the server had to answer "no account with that address" to somebody not entitled to ask.

### A latent defect my change exposed

`src/__tests__/links.test.ts` scans the source through `import.meta.glob`. A **sibling** test file
comes back keyed `./name.test.ts`, and the directory filter only excluded `__tests__/`, so the first
second test file added to that directory turned the suite into a crash on `undefined`. Adding
`useHashRoute.test.ts` did exactly that. The filter now excludes both forms. One function, outside my
scope, changed because leaving it would have made the next sibling test file fail for a reason that
has nothing to do with it.

## Assumptions about unmerged work

1. **Phase 2's policy tiers hold.** Every `/admin/...` route is in the `admin` tier, and a pending
   account reaches nothing outside `PENDING_ALLOWLIST`. The drawer asks the server and renders what
   comes back, so if this is wrong the drawer is wrong in the safe direction.
2. **A route that names a resource answers 404, not 403**, for a caller who may not see it. The
   drawer's 404 text says the server answers identically for an invented identifier, which is
   Phase 2's own rule.
3. **`GET /admin/users/{id}` will exist and will carry an `ETag`.** The drawer sends `If-Match` from
   it and treats 409 as stale. If the version arrives as a body field instead, one line of the
   drawer changes. This is 7A-04.
4. **`GET /admin/audit` accepts `user_id` and `limit`** and returns either an array or `{rows: []}`.
   The drawer handles both shapes and treats a failure as "no trail", since a console that refuses to
   open an account because its history did not load helps nobody.
5. **`POST /projects/request-membership` takes `{project_id, note}`.** Phase 2 names the route and
   says it answers 404 identically for an invented project and for a real one the caller is not in,
   and does not quote its body. This is 7A-05.
6. **Phase 2's job projection is the eight named fields.** `JobProgress` reads three of them.
7. **Phase 4's retired phrases stay retired.** I introduced none of them. The pathway edge label now
   reads "non-adjacent" where it read "indirect", which moves toward Phase 4's wording. I did not
   touch the `non_adjacent_caveat` fallback string at `AopPathway.tsx:631`, which is Phase 4's to
   change, so its hunk still applies.
8. **UX-10 is closed by Phase 2's `aop_policy.py`.** If that reclassification does not merge, the
   interface is once again offering an export the server gates differently, and UX-10 returns.
9. **OD-01 B is final.** NV-02's acceptance clause is read as scoped to the status panel throughout.
10. **No live backend, no provider key, no ORCID.** `.env` is masked to `/dev/null`. Every statement
    about server behaviour in this report is a reading of code or of another lane's report.

## Decisions for the owner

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

## What is still open in 7A after this

- NU-05, not reached.
- The dropdown half of UX-08: `useMenuDismiss` is written and unused; the two export dropdowns still
  close on `onMouseLeave` alone, and `AboutPanel`, `PlatformPanel` and `AdminEditModal` are not yet
  on `useDialog`.
- Every server half: UX-02's 409, UX-11's `Content-Disposition`, NS-10's `GET /admin/users/{id}`,
  and UX-10's route-suffix assertion.
- NP-04 beside the visibility control, which waits on NU-10 in 7B.
- The feedback glyph has no data behind it until something writes `feedback_loop`.

---

# Proposed fixes, not applied

Unified diffs against the Phase 1 tree (base `c74c6b7` plus the two approved Phase 1 patches), then
the new files quoted in full. Nothing in this section has been applied to
`/home/ladeira/ponder_dev/ponder`.

## Modified files

### `frontend/src/useHashRoute.ts`

```diff
diff --git a/frontend/src/useHashRoute.ts b/frontend/src/useHashRoute.ts
index d51569c..b44b28b 100644
--- a/frontend/src/useHashRoute.ts
+++ b/frontend/src/useHashRoute.ts
@@ -10,25 +10,83 @@ import { useEffect, useState } from 'react'
  * 'aop' is the AOP workspace: the same application, with a pathway of
  * relationships above the single relationship the rest of the app assesses.
  */
-export type Route = 'landing' | 'ker' | 'explorer' | 'aop'
+export type Route = 'landing' | 'ker' | 'explorer' | 'aop' | 'console'
 
-const ROUTES: Route[] = ['landing', 'ker', 'explorer', 'aop']
+const ROUTES: Route[] = ['landing', 'ker', 'explorer', 'aop', 'console']
 
-function parse(): Route {
-  const h = window.location.hash.replace(/^#\/?/, '')
-  return (ROUTES as string[]).includes(h) ? (h as Route) : 'landing'
+/**
+ * NU-03 — a route is a known first segment plus the segments after it.
+ *
+ * The router had one segment and nothing after it, so anything the interface
+ * opened inside a screen was unaddressable: a drawer, a tab, a selected row
+ * existed only in React state and died on reload. `#/console/users/abc` now
+ * parses to the console route with `['users', 'abc']`, which is what makes a
+ * right-side drawer a place you can link to and leave with the Back button.
+ *
+ * An unknown first segment resolves to 'landing' with no parameters, as
+ * before: a typed URL that names nothing lands somewhere real.
+ */
+export interface HashRoute {
+  route: Route
+  /** The segments after the route, decoded. Empty for a bare route. */
+  params: string[]
+}
+
+/** Pure, so the route table is testable without a window. */
+export function parseHash(hash: string): HashRoute {
+  const raw = (hash || '').replace(/^#\/?/, '')
+  const segments = raw.split('/').filter((s) => s.length > 0)
+  const head = segments[0] || ''
+  if (!(ROUTES as string[]).includes(head)) return { route: 'landing', params: [] }
+  return {
+    route: head as Route,
+    params: segments.slice(1).map((s) => {
+      // A segment that is not valid percent-encoding is passed through rather
+      // than throwing: a malformed URL should land somewhere, not crash the
+      // application shell.
+      try { return decodeURIComponent(s) } catch { return s }
+    }),
+  }
+}
+
+/** The hash a route and its parameters are written as. */
+export function hashFor(to: Route, params: string[] = []): string {
+  const tail = params.filter((p) => p !== '' && p != null)
+    .map((p) => encodeURIComponent(p)).join('/')
+  return tail ? `#/${to}/${tail}` : `#/${to}`
 }
 
-export function navigate(to: Route) {
-  if (parse() !== to) window.location.hash = `#/${to}`
+function current(): HashRoute {
+  return parseHash(window.location.hash)
 }
 
-export function useHashRoute(): [Route, (to: Route) => void] {
-  const [route, setRoute] = useState<Route>(parse)
+/**
+ * Go to a route.
+ *
+ * Writing `location.hash` adds a history entry, which is the whole point for
+ * a deep-linked drawer: Back returns to the screen without it. Writing the
+ * hash it already has would add an entry for no movement, so that case is
+ * skipped.
+ */
+export function navigate(to: Route, params: string[] = []) {
+  const next = hashFor(to, params)
+  if (window.location.hash !== next) window.location.hash = next
+}
+
+/**
+ * The current route, its parameters, and the way to change them.
+ *
+ * The tuple keeps `[route, navigate]` in the first two places so existing
+ * call sites are untouched; the parameters are third.
+ */
+export function useHashRoute(): [Route, (to: Route, params?: string[]) => void, string[]] {
+  const [state, setState] = useState<HashRoute>(current)
   useEffect(() => {
-    const onHash = () => setRoute(parse())
+    const onHash = () => setState(current())
     window.addEventListener('hashchange', onHash)
+    // The hash can have changed between the first render and this effect.
+    onHash()
     return () => window.removeEventListener('hashchange', onHash)
   }, [])
-  return [route, navigate]
+  return [state.route, navigate, state.params]
 }
```

### `frontend/src/App.tsx`

```diff
diff --git a/frontend/src/App.tsx b/frontend/src/App.tsx
index 1be2936..38f513b 100644
--- a/frontend/src/App.tsx
+++ b/frontend/src/App.tsx
@@ -101,9 +101,11 @@ export default function App() {
   const [showAbout, setShowAbout] = useState(false)
   const [showPlatform, setShowPlatform] = useState(false)
   // The build-status card is addressed to whoever decides what gets built
-  // next, not to an assessor: a list of fourteen unfinished surfaces tells a
-  // curator nothing they can act on. Local mode counts as administrator,
-  // since there is nobody else there.
+  // next, not to an assessor: a list of unfinished surfaces tells a curator
+  // nothing they can act on. The count is read from FEATURES and stated in
+  // the card itself (UX-12); it is not repeated here, because the number
+  // written in this comment said fourteen while the registry held six. Local
+  // mode counts as administrator, since there is nobody else there.
   const isAdmin = !session.authEnabled || session.user?.role === 'admin'
   const [section, setSection] = useState<Section>('review')
   const showEvidence = view === 'evaluation' && !!evalId
```

### `frontend/src/components/Console.tsx`

```diff
diff --git a/frontend/src/components/Console.tsx b/frontend/src/components/Console.tsx
index 4c30969..fbd0ac5 100644
--- a/frontend/src/components/Console.tsx
+++ b/frontend/src/components/Console.tsx
@@ -11,12 +11,15 @@
  * so a second near-identical screen would only be two places to fix a bug.
  */
 import axios from 'axios'
-import { useCallback, useEffect, useMemo, useState } from 'react'
+import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
 import { APP_NAME } from '../appInfo'
 import { apiError, type Project, type Rights, type SessionState, type User } from '../session'
+import { navigate, useHashRoute } from '../useHashRoute'
 import Footer from './Footer'
 import DatabasePanel from './DatabasePanel'
 import StatementsDatabasePanel from './StatementsDatabasePanel'
+import UserEditDrawer from './UserEditDrawer'
+import EvidenceBankNotice from './EvidenceBankNotice'
 
 const INK = '#1f2328'
 const MUTED = '#6b7178'
@@ -76,6 +79,13 @@ const field: React.CSSProperties = {
   fontSize: 13, padding: '8px 10px', borderRadius: 8, border: '1px solid #c9ccc6',
   boxSizing: 'border-box', background: 'white',
 }
+/** Visible to a screen reader, not on screen. One definition, used by every
+ *  control in this console whose purpose is clear from its placeholder but
+ *  not to anybody who cannot see the placeholder. */
+const srOnlyLabel: React.CSSProperties = {
+  position: 'absolute', width: 1, height: 1, padding: 0, margin: -1,
+  overflow: 'hidden', clip: 'rect(0 0 0 0)', whiteSpace: 'nowrap', border: 0,
+}
 
 export default function Console({ session, onOpenProject, onOpenEvaluation }: {
   session: SessionState
@@ -85,6 +95,29 @@ export default function Console({ session, onOpenProject, onOpenEvaluation }: {
 }) {
   const isAdmin = session.user?.role === 'admin' || !session.authEnabled
   const [tab, setTab] = useState<Tab>('projects')
+  // NU-04. The console's deep links live in the hash: `#/console/users/<id>`
+  // opens that account's drawer. The drawer is therefore a place and not a
+  // state variable — it can be linked to, reloaded into, and left with Back.
+  const [, , routeParams] = useHashRoute()
+  const editingUserId = routeParams[0] === 'users' ? (routeParams[1] || '') : ''
+  // True when this console pushed the drawer's entry, so closing can pop it
+  // rather than push a second one. A drawer that was deep-linked into has no
+  // entry of ours behind it, and Back there belongs to the browser.
+  const pushedDrawer = useRef(false)
+  const openUser = (id: string) => {
+    pushedDrawer.current = true
+    navigate('console', ['users', id])
+  }
+  const closeUser = () => {
+    if (pushedDrawer.current) {
+      pushedDrawer.current = false
+      window.history.back()
+    } else {
+      navigate('console')
+    }
+  }
+  // A link straight into an account opens the tab that account belongs to.
+  useEffect(() => { if (editingUserId) setTab('users') }, [editingUserId])
   const [users, setUsers] = useState<User[]>([])
   const [projects, setProjects] = useState<Project[]>([])
   const [evaluations, setEvaluations] = useState<EvalRow[]>([])
@@ -211,7 +244,8 @@ export default function Console({ session, onOpenProject, onOpenEvaluation }: {
             )}
             {tab === 'account' && <AccountTab session={session} />}
             {tab === 'users' && (
-              <UsersTab users={users} meId={session.user?.id} busy={busy} act={act} />
+              <UsersTab users={users} meId={session.user?.id} busy={busy} act={act}
+                        editingUserId={editingUserId} onEdit={openUser} />
             )}
             {tab === 'rights' && <RightsTab onSaved={() => session.refresh()} />}
             {tab === 'assessments' && (
@@ -228,6 +262,21 @@ export default function Console({ session, onOpenProject, onOpenEvaluation }: {
       </div>
 
       <Footer />
+
+      {/* NU-04. Mounted at the console root rather than inside the table, so
+          the list keeps its scroll position and the drawer is not clipped by
+          it. Only an administrator reaches the users tab at all; the drawer
+          asks the server anyway and renders its refusal, because a control
+          the interface decides not to show is not an authorisation rule. */}
+      {editingUserId && (
+        <UserEditDrawer
+          userId={editingUserId}
+          meId={session.user?.id}
+          onClose={closeUser}
+          onSaved={() => { void load(); void session.refresh() }}
+          onRemoved={() => { void load() }}
+        />
+      )}
     </div>
   )
 }
@@ -340,11 +389,18 @@ function ProjectsTab({ projects, byProject, users, isAdmin, busy, act,
                       </td>
                       <td style={cell}>{m.affiliation || '—'}</td>
                       <td style={{ ...cell, width: 170 }}>
-                        {mayAdminister(p) ? (
+                        {/* Phase 2 removed `POST /projects/{id}/members`:
+                            granting access is an administrator's act now, and
+                            the route a project administrator used is gone.
+                            The control is therefore shown to a system
+                            administrator only; everyone else reads the level.
+                            Offering a select that the server refuses is worse
+                            than not offering it. */}
+                        {isAdmin ? (
                           <select value={m.rights} disabled={busy}
+                            aria-label={`Rights of ${m.name} in ${p.name}`}
                             onChange={(e) => act(() => axios.post(
-                              isAdmin ? `/api/admin/projects/${p.id}/members`
-                                      : `/api/projects/${p.id}/members`,
+                              `/api/admin/projects/${p.id}/members`,
                               { user_id: m.user_id, rights: e.target.value }))}
                             style={{ ...field, padding: '4px 7px', fontSize: 12 }}>
                             {RIGHTS.map((r) => (
@@ -358,12 +414,10 @@ function ProjectsTab({ projects, byProject, users, isAdmin, busy, act,
                         )}
                       </td>
                       <td style={{ ...cell, width: 110 }}>
-                        {mayAdminister(p) && m.user_id !== p.owner_id && (
+                        {isAdmin && m.user_id !== p.owner_id && (
                           <button style={btn} disabled={busy}
                             onClick={() => act(() => axios.delete(
-                              isAdmin
-                                ? `/api/admin/projects/${p.id}/members/${m.user_id}`
-                                : `/api/projects/${p.id}/members/${m.user_id}`))}>
+                              `/api/admin/projects/${p.id}/members/${m.user_id}`))}>
                             Revoke
                           </button>
                         )}
@@ -377,9 +431,14 @@ function ProjectsTab({ projects, byProject, users, isAdmin, busy, act,
                   onGrant={(uid, rights) => act(() => axios.post(
                     `/api/admin/projects/${p.id}/members`, { user_id: uid, rights }))} />
               ) : mayAdminister(p) ? (
-                <GrantByEmailRow busy={busy}
-                  onGrant={(email, rights) => act(() => axios.post(
-                    `/api/projects/${p.id}/members`, { email, rights }))} />
+                <p style={{ fontSize: 12, color: MUTED, lineHeight: 1.6, margin: '10px 0 0' }}>
+                  Access to a project is granted by an administrator of the
+                  installation. The grant-by-address control that stood here asked
+                  the server whether an address had an account, which answered a
+                  question about the installation to anyone who could create a
+                  project. Somebody who needs access to this project asks for it
+                  from their own console, and an administrator decides.
+                </p>
               ) : null}
             </div>
             )}
@@ -404,28 +463,50 @@ function ProjectsTab({ projects, byProject, users, isAdmin, busy, act,
         )
       })}
 
-      {(
+      {/* Phase 2 removed `POST /projects`. Creating a project is an
+          administrator's act; a user who needs one asks for it. Both halves
+          are shown here, each to the person who can act on it. */}
+      {isAdmin ? (
         <div style={{ marginTop: 20 }}>
           <SubHeading text="New project" />
           <p style={{ fontSize: 12.5, color: MUTED, margin: '0 0 10px',
                       lineHeight: 1.55 }}>
-            Whoever creates a project administers it: you hold full access on
-            it and decide who else may see it. That is a rights level inside
-            that project — it gives no access to anything else.
+            A project holds assessments and the people who may see them. You
+            decide who is in it; a rights level inside a project gives no
+            access to anything else.
           </p>
           <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
-            <input style={{ ...field, width: 230 }} placeholder="Name" value={draft.name}
+            <label style={{ ...srOnlyLabel }} htmlFor="new-project-name">Project name</label>
+            <input id="new-project-name" style={{ ...field, width: 230 }} placeholder="Name"
+                   value={draft.name}
                    onChange={(e) => setDraft({ ...draft, name: e.target.value })} />
-            <input style={{ ...field, width: 340 }} placeholder="Description (optional)"
+            <label style={{ ...srOnlyLabel }} htmlFor="new-project-desc">
+              Project description, optional
+            </label>
+            <input id="new-project-desc" style={{ ...field, width: 340 }}
+                   placeholder="Description (optional)"
                    value={draft.description}
                    onChange={(e) => setDraft({ ...draft, description: e.target.value })} />
             <button style={primaryBtn} disabled={busy || !draft.name.trim()}
               onClick={() => act(async () => {
-                await axios.post(isAdmin ? '/api/admin/projects' : '/api/projects',
-                                 draft)
+                await axios.post('/api/admin/projects', draft)
                 setDraft({ name: '', description: '' })
               })}>Create</button>
           </div>
+          {/* NP-04. Beside the decision, not in a document somebody reads
+              afterwards: whoever creates the project is choosing on behalf of
+              everyone who will work in it. */}
+          <div style={{ marginTop: 12 }}>
+            <EvidenceBankNotice />
+          </div>
+        </div>
+      ) : (
+        <div style={{ marginTop: 20 }}>
+          <SubHeading text="Access to another project" />
+          <RequestMembershipRow busy={busy} act={act} />
+          <div style={{ marginTop: 12 }}>
+            <EvidenceBankNotice />
+          </div>
         </div>
       )}
     </>
@@ -434,16 +515,19 @@ function ProjectsTab({ projects, byProject, users, isAdmin, busy, act,
 
 /* ── users ────────────────────────────────────────────────────────────── */
 
-function UsersTab({ users, meId, busy, act }: {
+function UsersTab({ users, meId, busy, act, editingUserId, onEdit }: {
   users: User[]
   meId?: string
   busy: boolean
   act: (fn: () => Promise<unknown>) => void
+  /** The account whose drawer is open, from the route. */
+  editingUserId: string
+  /** Open that account's drawer, which is a navigation (NU-04). */
+  onEdit: (id: string) => void
 }) {
   const [draft, setDraft] = useState({
     name: '', email: '', password: '', affiliation: '', role: 'user',
   })
-  const [editing, setEditing] = useState<string | null>(null)
   return (
     <>
       <Heading title="Users"
@@ -483,10 +567,21 @@ function UsersTab({ users, meId, busy, act }: {
               <td style={cell}>{u.has_saved_api_key ? 'saved' : '—'}</td>
               <td style={cell}>{u.disabled ? 'disabled' : 'active'}</td>
               <td style={{ ...cell, whiteSpace: 'nowrap' }}>
-                <button style={btn} disabled={busy}
-                  onClick={() => setEditing(editing === u.id ? null : u.id)}>
-                  {editing === u.id ? 'Close' : 'Edit'}
-                </button>{' '}
+                {/* Named for the account it opens. "Edit" repeated down a
+                    column tells a reader moving by links nothing about where
+                    any of them goes. */}
+                <a
+                  href={`#/console/users/${encodeURIComponent(u.id)}`}
+                  aria-label={`Edit the account of ${u.name}`}
+                  aria-current={editingUserId === u.id ? 'true' : undefined}
+                  onClick={(e) => { e.preventDefault(); onEdit(u.id) }}
+                  style={{
+                    ...btn, display: 'inline-block', textDecoration: 'none',
+                    borderColor: editingUserId === u.id ? PRIMARY : '#c9ccc6',
+                  }}
+                >
+                  Edit
+                </a>{' '}
                 <button style={btn} disabled={busy || u.id === meId}
                   title={u.id === meId ? 'You cannot disable your own account' : ''}
                   onClick={() => act(() => axios.patch(
@@ -504,14 +599,7 @@ function UsersTab({ users, meId, busy, act }: {
                 )}
               </td>
             </tr>
-          )).flatMap((row, i) => {
-            const u = users[i]
-            return editing === u.id
-              ? [row, <EditUserRow key={`${u.id}-edit`} user={u} busy={busy}
-                        isSelf={u.id === meId}
-                        onDone={() => setEditing(null)} act={act} />]
-              : [row]
-          })}
+          ))}
         </tbody>
       </table>
 
@@ -546,95 +634,11 @@ function UsersTab({ users, meId, busy, act }: {
   )
 }
 
-/**
- * Editing somebody else's account.
- *
- * Name, email and affiliation are corrections — a misspelt address locks a
- * person out of their own account, and nobody should need a database client
- * to fix that. The password field is different in kind, so it is separated
- * and labelled: setting it signs the person out everywhere and forces them
- * to choose a new one at next sign-in, because a password an administrator
- * typed is a credential two people know.
- *
- * Nothing is sent that was not changed. A PATCH carrying every field would
- * rewrite the email on every save, and an unchanged-but-rewritten unique
- * column is a conflict waiting for the day two accounts differ only by case.
- */
-function EditUserRow({ user, busy, isSelf, onDone, act }: {
-  user: User
-  busy: boolean
-  isSelf: boolean
-  onDone: () => void
-  act: (fn: () => Promise<unknown>) => void
-}) {
-  const [name, setName] = useState(user.name)
-  const [email, setEmail] = useState(user.email)
-  const [affiliation, setAffiliation] = useState(user.affiliation || '')
-  const [password, setPassword] = useState('')
-  const [showPw, setShowPw] = useState(false)
-
-  const changed: Record<string, string> = {}
-  if (name.trim() !== user.name) changed.name = name.trim()
-  if (email.trim().toLowerCase() !== user.email) changed.email = email.trim()
-  if (affiliation.trim() !== (user.affiliation || '')) changed.affiliation = affiliation.trim()
-  const willSetPassword = password.length > 0
-  const nothingToDo = Object.keys(changed).length === 0 && !willSetPassword
-
-  return (
-    <tr>
-      <td colSpan={8} style={{
-        padding: '14px 16px', background: '#fcfcfb',
-        borderBottom: '1px solid #e4e5e0',
-      }}>
-        <SubHeading text={`Editing ${user.email}`} />
-        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
-          <input style={{ ...field, width: 170 }} value={name} placeholder="Name"
-                 onChange={(e) => setName(e.target.value)} />
-          <input style={{ ...field, width: 220 }} value={email} placeholder="Email"
-                 onChange={(e) => setEmail(e.target.value)} />
-          <input style={{ ...field, width: 190 }} value={affiliation}
-                 placeholder="Affiliation"
-                 onChange={(e) => setAffiliation(e.target.value)} />
-        </div>
-
-        <div style={{ marginTop: 12 }}>
-          <SubHeading text="Set a new password" />
-          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
-            <input style={{ ...field, width: 240 }}
-                   type={showPw ? 'text' : 'password'} value={password}
-                   placeholder="Leave empty to keep the current one"
-                   autoComplete="new-password"
-                   onChange={(e) => setPassword(e.target.value)} />
-            <button style={btn} type="button" onClick={() => setShowPw(!showPw)}>
-              {showPw ? 'Hide' : 'Show'}
-            </button>
-            <span style={{ fontSize: 11.5, color: MUTED, maxWidth: 440, lineHeight: 1.5 }}>
-              {isSelf
-                ? 'Changing your own password here does not sign you out.'
-                : 'Signs them out everywhere and requires them to choose their own at next sign-in. At least 10 characters.'}
-            </span>
-          </div>
-        </div>
-
-        <div style={{ display: 'flex', gap: 8, marginTop: 14, alignItems: 'center' }}>
-          <button style={primaryBtn} disabled={busy || nothingToDo}
-            onClick={() => {
-              const payload = { ...changed }
-              if (willSetPassword) payload.password = password
-              act(async () => {
-                await axios.patch(`/api/admin/users/${user.id}`, payload)
-                onDone()
-              })
-            }}>Save changes</button>
-          <button style={btn} disabled={busy} onClick={onDone}>Cancel</button>
-          {nothingToDo && (
-            <span style={{ fontSize: 12, color: MUTED }}>Nothing changed yet.</span>
-          )}
-        </div>
-      </td>
-    </tr>
-  )
-}
+/* The inline `EditUserRow` that lived here is gone (NU-04). Editing one
+   account now opens `UserEditDrawer` at `#/console/users/<id>`: the list
+   stays on screen and keeps its place, the panel has an address, and Back
+   closes it. The authorisation contract it works to is documented in that
+   file. */
 
 /* ── rights ───────────────────────────────────────────────────────────── */
 
@@ -1053,35 +1057,55 @@ function GrantRow({ users, members, busy, onGrant }: {
 }
 
 /**
- * Granting access as a project administrator: by email address.
+ * Asking for access to a project (Phase 2, NS-05).
  *
- * Not from a list of accounts. A project administrator is an ordinary user
- * and has no business browsing the installation's user register — that
- * belongs to the system administrator. They know who they are inviting.
+ * What stood here granted access by email address, which made every project
+ * creator an account-enumeration oracle: the server had to answer "no account
+ * with that address" to somebody who was not entitled to ask. Both the route
+ * and the control are gone.
+ *
+ * What replaces it is a request. The caller names a project by its readable
+ * identifier, an administrator sees it in their console and decides. The
+ * server answers a request for an invented project exactly as it answers one
+ * for a real project the caller is not in, so this form cannot be used to
+ * discover which projects exist either.
  */
-function GrantByEmailRow({ busy, onGrant }: {
+function RequestMembershipRow({ busy, act }: {
   busy: boolean
-  onGrant: (email: string, rights: Rights) => void
+  act: (fn: () => Promise<unknown>) => void
 }) {
-  const [email, setEmail] = useState('')
-  const [rights, setRights] = useState<Rights>('curator')
+  const [projectId, setProjectId] = useState('')
+  const [note, setNote] = useState('')
+  const [sent, setSent] = useState(false)
   return (
-    <div style={{ display: 'flex', gap: 8, marginTop: 10, alignItems: 'center',
-                  flexWrap: 'wrap' }}>
-      <input style={{ ...field, width: 230, fontSize: 12.5 }} type="email"
-             placeholder="Give access by email address" value={email}
-             onChange={(e) => setEmail(e.target.value)} />
-      <select style={{ ...field, fontSize: 12.5 }} value={rights}
-              onChange={(e) => setRights(e.target.value as Rights)}>
-        {RIGHTS.map((r) => <option key={r.value} value={r.value}>{r.label}</option>)}
-      </select>
-      <button style={btn} disabled={busy || !email.trim()}
-              onClick={() => { onGrant(email.trim(), rights); setEmail('') }}>
-        Grant
-      </button>
-      <span style={{ fontSize: 11.5, color: MUTED }}>
-        {RIGHTS.find((r) => r.value === rights)?.hint}
-      </span>
+    <div>
+      <p style={{ fontSize: 12.5, color: MUTED, margin: '0 0 10px', lineHeight: 1.6 }}>
+        Ask for access to a project somebody else runs. An administrator
+        decides, and you are told either way. Whatever you type here, the
+        answer is the same for a project that does not exist and one you may
+        not see.
+      </p>
+      <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
+        <label style={srOnlyLabel} htmlFor="request-project-id">Project identifier</label>
+        <input id="request-project-id" style={{ ...field, width: 190, fontSize: 12.5 }}
+               placeholder="Project identifier (PJ0001)" value={projectId}
+               onChange={(e) => { setProjectId(e.target.value); setSent(false) }} />
+        <label style={srOnlyLabel} htmlFor="request-note">Why you need access</label>
+        <input id="request-note" style={{ ...field, width: 300, fontSize: 12.5 }}
+               placeholder="Why you need it (optional)" value={note}
+               onChange={(e) => setNote(e.target.value)} />
+        <button style={primaryBtn} disabled={busy || !projectId.trim()}
+          onClick={() => act(async () => {
+            await axios.post('/api/projects/request-membership',
+                             { project_id: projectId.trim(), note: note.trim() })
+            setProjectId(''); setNote(''); setSent(true)
+          })}>Request access</button>
+      </div>
+      {sent && (
+        <p role="status" style={{ fontSize: 12, color: MUTED, marginTop: 8 }}>
+          The request was recorded. An administrator decides on it.
+        </p>
+      )}
     </div>
   )
 }
```

### `frontend/src/components/EvaluationPanel.tsx`

```diff
diff --git a/frontend/src/components/EvaluationPanel.tsx b/frontend/src/components/EvaluationPanel.tsx
index 780509a..a2ab533 100644
--- a/frontend/src/components/EvaluationPanel.tsx
+++ b/frontend/src/components/EvaluationPanel.tsx
@@ -1,10 +1,11 @@
 import React, { useEffect, useState, useCallback } from 'react'
-import UnderConstruction from './UnderConstruction'
+import { EmptyState } from './UnderConstruction'
 import RunConfiguration, { type RunFingerprint } from './RunConfiguration'
 import StudyRecordTable, { type StudyEvidenceRecord } from './StudyRecordTable'
 import { aopWikiAopUrl, aopWikiKeUrl, aopWikiKerUrl, paperUrl } from '../links'
 import { type NavIconName } from './NavIcon'
 import axios from 'axios'
+import { useAopWikiExportGate, type AopWikiExportGate } from './useAopWikiExportGate'
 import { openStream } from '../session'
 import StatementCard from './StatementCard'
 import BoundNarrative from './BoundNarrative'
@@ -232,6 +233,9 @@ export default function EvaluationPanel({ evalId, section, onTopicsLoaded, onKer
   const [statements, setStatements] = useState<Statement[]>([])
   const tab = section
   const [exportOpen, setExportOpen] = useState(false)
+  // UX-02: the server's own answer about whether this run may leave as an
+  // AOP-Wiki submission export, read once per evaluation.
+  const aopwikiGate = useAopWikiExportGate(evalId)
   const [reassessing, setReassessing] = useState(false)
   // The re-assessment's own ladder, driven by the same `[STEP] <key> <state>`
   // events a full run emits. A re-assessment is minutes of model calls with no
@@ -415,14 +419,11 @@ export default function EvaluationPanel({ evalId, section, onTopicsLoaded, onKer
               >
                 🖨 Formatted report / PDF
               </a>
-              <a
-                href={`/api/evaluation/${evalId}/aopwiki.zip`}
-                download="sample.zip"
-                style={{ display: 'block', padding: '10px 14px', fontSize: 13, color: '#3f464c', textDecoration: 'none', borderTop: '1px solid #f6f7f4' }}
-                onClick={() => setExportOpen(false)}
-              >
-                🌐 Formatted webpage / HTML (.zip)
-              </a>
+              <AopWikiMenuItem
+                evalId={evalId}
+                gate={aopwikiGate}
+                onChoose={() => setExportOpen(false)}
+              />
               <a
                 href={`/api/evaluation/${evalId}/session-log`}
                 download={`KER-log-${evalId.slice(0, 8)}.txt`}
@@ -559,7 +560,7 @@ export default function EvaluationPanel({ evalId, section, onTopicsLoaded, onKer
           onRun={handleReview}
         />
       )}
-      {tab === 'export' && <ExportPanel evalId={evalId} />}
+      {tab === 'export' && <ExportPanel evalId={evalId} gate={aopwikiGate} />}
     </div>
   )
 }
@@ -709,9 +710,67 @@ function parseRollup(text: string): RollupParts {
   }
 }
 
+/**
+ * UX-02 and UX-11 — the AOP-Wiki item of the header export menu.
+ *
+ * Its own component so the refusal can be tested without mounting the
+ * assessment panel and the twelve requests it makes.
+ *
+ * A partial run does not leave as this export. The control says so and the
+ * server refuses the request as well; neither of the two is the other's
+ * substitute, and the one that was missing was both of them.
+ *
+ * No `download` attribute. The server names the file after the relationship
+ * and its version; the literal that used to be here overrode that header and
+ * gave three different exports one indistinguishable name.
+ */
+export function AopWikiMenuItem({ evalId, gate, onChoose }: {
+  evalId: string
+  gate: AopWikiExportGate
+  onChoose: () => void
+}) {
+  const base: React.CSSProperties = {
+    display: 'block', padding: '10px 14px', fontSize: 13, textDecoration: 'none',
+    borderTop: '1px solid #f6f7f4',
+  }
+  if (!gate.allowed) {
+    return (
+      <span
+        data-testid="aopwiki-export-refused"
+        aria-disabled="true"
+        title={gate.reason}
+        style={{ ...base, color: '#9aa0a6', cursor: 'not-allowed' }}
+      >
+        🌐 Formatted webpage / HTML (.zip)
+        <span style={{ display: 'block', fontSize: 11, lineHeight: 1.5, marginTop: 3 }}>
+          {gate.reason}
+        </span>
+      </span>
+    )
+  }
+  return (
+    <a
+      href={`/api/evaluation/${evalId}/aopwiki.zip`}
+      data-testid="aopwiki-export-link"
+      style={{ ...base, color: '#3f464c' }}
+      onClick={onChoose}
+    >
+      🌐 Formatted webpage / HTML (.zip)
+    </a>
+  )
+}
+
 /** The export formats, as a page rather than only a header dropdown. */
-function ExportPanel({ evalId }: { evalId: string }) {
-  const items: { href: string; download?: string; blank?: boolean; title: string; note: string }[] = [
+export function ExportPanel({ evalId, gate }: {
+  evalId: string
+  /** UX-02. Refuses the AOP-Wiki item, with the reason on it. */
+  gate: AopWikiExportGate
+}) {
+  const items: {
+    href: string; download?: string; blank?: boolean; title: string; note: string
+    /** UX-02: refused, with the reason the server gives. */
+    refusedBecause?: string
+  }[] = [
     {
       href: `/api/evaluation/${evalId}/report`,
       download: `KER-report-${evalId.slice(0, 8)}.txt`,
@@ -725,10 +784,13 @@ function ExportPanel({ evalId }: { evalId: string }) {
       note: 'The same content laid out for reading and printing; open and use the browser print dialogue for PDF.',
     },
     {
+      // UX-11: no `download` here. The server sets the filename from the
+      // relationship and its version; a literal overrode that header and gave
+      // three different exports the same name.
       href: `/api/evaluation/${evalId}/aopwiki.zip`,
-      download: 'sample.zip',
       title: 'AOP-Wiki page replica (.zip)',
       note: 'A standalone webpage following the AOP-Wiki KER layout, for side-by-side comparison with the authored page.',
+      refusedBecause: gate.allowed ? undefined : gate.reason,
     },
     {
       href: `/api/evaluation/${evalId}/session-log`,
@@ -744,21 +806,42 @@ function ExportPanel({ evalId }: { evalId: string }) {
         Each export is generated from the stored evaluation at download time, so it always reflects
         the current accept/reject state and any human overrides in force.
       </p>
-      {items.map((it) => (
-        <a
-          key={it.href}
-          href={it.href}
-          {...(it.download ? { download: it.download } : {})}
-          {...(it.blank ? { target: '_blank', rel: 'noreferrer' } : {})}
-          style={{
-            display: 'block', textDecoration: 'none', border: '1px solid #e4e5e0',
-            borderRadius: 8, padding: '10px 14px', marginBottom: 8, background: 'white',
-          }}
-        >
-          <div style={{ fontSize: 13, fontWeight: 600, color: '#3f464c' }}>{it.title}</div>
-          <div style={{ fontSize: 12, color: '#6b7178', marginTop: 2, lineHeight: 1.55 }}>{it.note}</div>
-        </a>
-      ))}
+      {items.map((it) => {
+        const box: React.CSSProperties = {
+          display: 'block', textDecoration: 'none', border: '1px solid #e4e5e0',
+          borderRadius: 8, padding: '10px 14px', marginBottom: 8, background: 'white',
+        }
+        if (it.refusedBecause) {
+          return (
+            <div
+              key={it.href}
+              data-testid="aopwiki-export-refused-panel"
+              aria-disabled="true"
+              style={{ ...box, background: '#fcfcfb', cursor: 'not-allowed' }}
+            >
+              <div style={{ fontSize: 13, fontWeight: 600, color: '#9aa0a6' }}>{it.title}</div>
+              <div style={{ fontSize: 12, color: '#6b7178', marginTop: 2, lineHeight: 1.55 }}>
+                {it.note}
+              </div>
+              <div style={{ fontSize: 12, color: '#7d5200', marginTop: 6, lineHeight: 1.55 }}>
+                {it.refusedBecause}
+              </div>
+            </div>
+          )
+        }
+        return (
+          <a
+            key={it.href}
+            href={it.href}
+            {...(it.download ? { download: it.download } : {})}
+            {...(it.blank ? { target: '_blank', rel: 'noreferrer' } : {})}
+            style={box}
+          >
+            <div style={{ fontSize: 13, fontWeight: 600, color: '#3f464c' }}>{it.title}</div>
+            <div style={{ fontSize: 12, color: '#6b7178', marginTop: 2, lineHeight: 1.55 }}>{it.note}</div>
+          </a>
+        )
+      })}
     </div>
   )
 }
@@ -1504,7 +1587,12 @@ function ReviewPanel({ eval_, statements }: { eval_: EvalData; statements: State
       <div style={{ marginBottom: 16 }}>
         <h4 style={{ fontSize: '0.8rem', fontWeight: 700, marginBottom: 6, color: '#3f464c' }}>Run degradations</h4>
         {eval_.degradations == null
-          ? <UnderConstruction feature="degradations" />
+          ? (
+            <EmptyState
+              what="Run degradations"
+              why="This assessment was stored before the run recorded its departures from configuration, so whether there were any is unknown for it."
+            />
+          )
           : eval_.degradations.length === 0
             ? <p style={{ fontSize: 12, color: '#3f464c' }}>None recorded — the run completed as configured.</p>
             : (
@@ -1541,7 +1629,12 @@ function ReviewPanel({ eval_, statements }: { eval_: EvalData; statements: State
               </p>
             )
           )
-          : <UnderConstruction feature="prismaCoverage" />}
+          : (
+            <EmptyState
+              what="PubMed coverage"
+              why="This assessment was stored before the counts-only coverage audit ran, so it carries no coverage line."
+            />
+          )}
       </div>
 
       {/* Filters applied — full transparency */}
```

### `frontend/src/components/aop/AopPathway.tsx`

```diff
diff --git a/frontend/src/components/aop/AopPathway.tsx b/frontend/src/components/aop/AopPathway.tsx
index 60db8b0..f646ba6 100644
--- a/frontend/src/components/aop/AopPathway.tsx
+++ b/frontend/src/components/aop/AopPathway.tsx
@@ -33,6 +33,7 @@ import {
   stepLevel, unplacedEvents, type LaneLayout,
 } from '../../aop/lanes'
 import { aopWikiKerUrl, aopWikiKeUrl } from '../../links'
+import { PATHWAY } from '../../design/tokens'
 import {
   ConfidencePill, LevelOriginMark, OriginMark, StatusPill, WikiLink, srOnly,
 } from './pills'
@@ -164,6 +165,20 @@ export default function AopPathway({
     else cardRefs.current.delete(id)
   }
 
+  // NU-08. The edge under the pointer, or the one holding focus — the two are
+  // one state, so the keyboard reader gets the same emphasis as the pointer
+  // reader rather than a second-class version of it.
+  const [highlighted, setHighlighted] = useState<string | null>(null)
+  // NU-07's toggle. Hidden from the DIAGRAM only: the table below keeps every
+  // relationship, because a view that quietly drops rows is a view that
+  // misreports how many there are.
+  const [hideNonAdjacent, setHideNonAdjacent] = useState(false)
+  const nonAdjacentCount = record.ker_links
+    .filter((l) => l.adjacency === 'non-adjacent').length
+  const drawnLinks = hideNonAdjacent
+    ? record.ker_links.filter((l) => l.adjacency !== 'non-adjacent')
+    : record.ker_links
+
   return (
     <div style={{ padding: '1.25rem 1.5rem 2rem' }}>
       <div style={{ display: 'flex', alignItems: 'baseline', gap: 12, marginBottom: 4 }}>
@@ -187,13 +202,38 @@ export default function AopPathway({
 
       <div style={srOnly} role="status" aria-live="polite">{announcement}</div>
 
+      <PathwayLegend
+        hideNonAdjacent={hideNonAdjacent}
+        onToggleNonAdjacent={setHideNonAdjacent}
+        nonAdjacentCount={nonAdjacentCount}
+      />
+
       {/* ---- the lanes ---- */}
       <div ref={containerRef} style={{ position: 'relative', marginBottom: 20 }}>
         <svg
-          width={box.w} height={box.h} aria-hidden="true"
+          width={box.w} height={box.h}
+          role="group"
+          aria-label="Relationships between the key events, drawn between their levels"
           style={{ position: 'absolute', inset: 0, pointerEvents: 'none', overflow: 'visible' }}
         >
-          {record.ker_links.map((link, i) => (
+          <defs>
+            {/* One marker per edge colour. `context-stroke` would be one
+                marker, and is not carried everywhere this has to run. */}
+            {[['ker-arrow-within', PATHWAY.withinLevel],
+              ['ker-arrow-cross', PATHWAY.crossesLevels]].map(([id, fill]) => (
+                <marker
+                  key={id} id={id} viewBox="0 0 10 10" refX="9" refY="5"
+                  markerWidth="6" markerHeight="6" orient="auto-start-reverse"
+                >
+                  <path d="M 0 0 L 10 5 L 0 10 z" fill={fill} />
+                </marker>
+            ))}
+          </defs>
+          <style>
+            {'[data-testid^="ker-edge-"]:focus-visible .ker-edge-focus'
+              + '{visibility:visible!important}'}
+          </style>
+          {drawnLinks.map((link, i) => (
             <KerEdge
               key={link.ker_id}
               link={link}
@@ -201,7 +241,10 @@ export default function AopPathway({
               pts={box.pts}
               width={box.w}
               rank={i}
-              total={record.ker_links.length}
+              total={drawnLinks.length}
+              dimmed={!!highlighted && highlighted !== link.ker_id}
+              onHighlight={setHighlighted}
+              onActivate={() => onOpenKer(link.ker_id)}
             />
           ))}
         </svg>
@@ -505,6 +548,80 @@ function KeCard({
   )
 }
 
+/**
+ * NU-08 — the legend, and the one control over what is drawn.
+ *
+ * The diagram uses four channels and each one means one thing. Said here, in
+ * words, beside a sample of the mark: a key that the reader has to infer from
+ * the drawing is not a key.
+ *
+ * The samples carry a text label each, so the legend works without colour.
+ */
+function PathwayLegend({ hideNonAdjacent, onToggleNonAdjacent, nonAdjacentCount }: {
+  hideNonAdjacent: boolean
+  onToggleNonAdjacent: (next: boolean) => void
+  nonAdjacentCount: number
+}) {
+  const item: React.CSSProperties = {
+    display: 'flex', alignItems: 'center', gap: 7, fontSize: 11.5, color: '#3f464c',
+  }
+  const sample = (stroke: string, dash?: string) => (
+    <svg width={34} height={10} aria-hidden="true" style={{ flex: '0 0 auto' }}>
+      <defs>
+        <marker id={`legend-${stroke.slice(1)}${dash ? '-d' : ''}`} viewBox="0 0 10 10"
+                refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">
+          <path d="M 0 0 L 10 5 L 0 10 z" fill={stroke} />
+        </marker>
+      </defs>
+      <line
+        x1={1} y1={5} x2={27} y2={5} stroke={stroke} strokeWidth={2}
+        strokeDasharray={dash}
+        markerEnd={`url(#legend-${stroke.slice(1)}${dash ? '-d' : ''})`}
+      />
+    </svg>
+  )
+  return (
+    <section
+      aria-label="How to read the pathway diagram"
+      style={{
+        border: '1px solid #e4e5e0', borderRadius: 9, background: '#fcfcfb',
+        padding: '10px 13px', marginBottom: 14, display: 'flex', gap: 20,
+        flexWrap: 'wrap', alignItems: 'center', maxWidth: 1000,
+      }}
+    >
+      <div style={item}>{sample(PATHWAY.withinLevel)}<span>Adjacent, within one level</span></div>
+      <div style={item}>
+        {sample(PATHWAY.crossesLevels)}<span>Adjacent, crossing levels</span>
+      </div>
+      <div style={item}>
+        {sample(PATHWAY.withinLevel, '6 4')}<span>Non-adjacent</span>
+      </div>
+      <div style={item}>
+        <svg width={16} height={16} aria-hidden="true" style={{ flex: '0 0 auto' }}>
+          <circle cx={8} cy={8} r={7} fill="#fcfcfb"
+                  stroke={PATHWAY.withinLevel} strokeWidth={1} />
+          <path d="M 4.8 9.6 a 3.2 3.2 0 1 1 3.2 2.4" fill="none"
+                stroke={PATHWAY.withinLevel} strokeWidth={1.2} />
+        </svg>
+        <span>Closes a feedback loop</span>
+      </div>
+      <div style={{ ...item, marginLeft: 'auto' }}>
+        <label style={{ display: 'flex', alignItems: 'center', gap: 7, cursor: 'pointer' }}>
+          <input
+            type="checkbox"
+            checked={hideNonAdjacent}
+            onChange={(e) => onToggleNonAdjacent(e.target.checked)}
+          />
+          <span>
+            Hide the {nonAdjacentCount} non-adjacent {nonAdjacentCount === 1
+              ? 'relationship' : 'relationships'} in the diagram
+          </span>
+        </label>
+      </div>
+    </section>
+  )
+}
+
 /** A point on a cubic bezier, used to put a label on its own curve. */
 function bezierAt(
   t: number, p0: [number, number], p1: [number, number],
@@ -527,7 +644,9 @@ function bezierAt(
  * top of each other; and the plate is clamped inside the measured box, so a
  * long label on an edge near the right margin cannot push the page sideways.
  */
-function KerEdge({ link, kes, pts, width, rank, total }: {
+function KerEdge({
+  link, kes, pts, width, rank, total, dimmed, onActivate, onHighlight,
+}: {
   link: AopKerLink
   kes: AopKeyEvent[]
   pts: Record<string, Pt>
@@ -535,18 +654,27 @@ function KerEdge({ link, kes, pts, width, rank, total }: {
   width: number
   rank: number
   total: number
+  /** Another edge is under the pointer or holds focus (NU-08). */
+  dimmed: boolean
+  /** Open this relationship. Enter and Space, and a click on the edge. */
+  onActivate: () => void
+  /** This edge took or lost the reader's attention. */
+  onHighlight: (kerId: string | null) => void
 }) {
   const a = pts[link.upstream_ke_id]
   const b = pts[link.downstream_ke_id]
   if (!a || !b) return null
   const g = kerGeometry(link, kes)
-  const indirect = link.adjacency === 'non-adjacent'
-  // Amber and dashed for a relationship that leaves its level; grey and solid
-  // for one that stays inside it. A relationship skipping two or more lanes is
-  // drawn heavier still, because that is the one a reader should question.
-  const colour = indirect ? '#7d6212' : g.crossesLevels ? '#e0b73f' : '#9aa0a6'
+  const nonAdjacent = link.adjacency === 'non-adjacent'
+  // NU-07, the whole of it: the dash pattern means adjacency and nothing
+  // else, so a reader can read one property off one channel. Level-crossing
+  // was the other thing the dashes used to mean; it is now the lane the edge
+  // runs between and the colour it runs in. An edge skipping two lanes or
+  // more is drawn heavier, because that is the one to question.
+  const colour = g.crossesLevels ? PATHWAY.crossesLevels : PATHWAY.withinLevel
   const strokeWidth = g.skipsLanes ? 3 : g.crossesLevels ? 2 : 1.5
-  const dash = indirect ? '2 4' : g.crossesLevels ? '6 4' : undefined
+  const dash = nonAdjacent ? '6 4' : undefined
+  const marker = g.crossesLevels ? 'url(#ker-arrow-cross)' : 'url(#ker-arrow-within)'
 
   const sameLane = !g.crossesLevels
   const x1 = sameLane ? a.right : a.cx
@@ -565,7 +693,17 @@ function KerEdge({ link, kes, pts, width, rank, total }: {
   const spanLabel = g.levelSpan === null ? 'span unknown'
     : g.levelSpan === 0 ? 'within level'
     : `${g.levelSpan} level${g.levelSpan === 1 ? '' : 's'}`
-  const text = `KER ${link.ker_id} · ${spanLabel}${indirect ? ' · indirect' : ''}`
+  const text = `KER ${link.ker_id} · ${spanLabel}`
+    + `${nonAdjacent ? ' · non-adjacent' : ''}${link.feedback_loop ? ' · feedback' : ''}`
+  const upstream = kes.find((k) => k.id === link.upstream_ke_id)
+  const downstream = kes.find((k) => k.id === link.downstream_ke_id)
+  // What a screen reader hears when the edge takes focus. The direction is
+  // spelled out, because an arrowhead is not announced.
+  const spoken = `Relationship ${link.ker_id}, from `
+    + `${upstream?.title || link.upstream_ke_id} to `
+    + `${downstream?.title || link.downstream_ke_id}, `
+    + `${nonAdjacent ? 'non-adjacent' : 'adjacent'}, ${spanLabel}`
+    + `${link.feedback_loop ? ', closes a feedback loop' : ''}`
 
   // Stagger the labels along their curves so edges leaving the same lane do
   // not put their plates in the same place.
@@ -577,17 +715,72 @@ function KerEdge({ link, kes, pts, width, rank, total }: {
     ? Math.min(Math.max(bx, half + 2), width - half - 2)
     : bx
 
+  const [fx, fy] = bezierAt(0.5, [x1, y1], c1, c2, [x2, y2])
+
   return (
-    <g>
+    <g
+      role="button"
+      tabIndex={0}
+      aria-label={`${spoken}. Opens this relationship.`}
+      data-testid={`ker-edge-${link.ker_id}`}
+      opacity={dimmed ? 0.25 : 1}
+      style={{ pointerEvents: 'stroke', cursor: 'pointer', outline: 'none' }}
+      onMouseEnter={() => onHighlight(link.ker_id)}
+      onMouseLeave={() => onHighlight(null)}
+      onFocus={() => onHighlight(link.ker_id)}
+      onBlur={() => onHighlight(null)}
+      onClick={onActivate}
+      onKeyDown={(e) => {
+        // Enter and Space only. The arrow keys keep the meaning they have on
+        // the cards — move a key event between levels — and binding them here
+        // would give one key two meanings on one screen.
+        if (e.key === 'Enter' || e.key === ' ') {
+          e.preventDefault()
+          onActivate()
+        }
+      }}
+    >
       <title>{text}</title>
-      <path d={d} fill="none" stroke={colour} strokeWidth={strokeWidth} strokeDasharray={dash} />
-      {(g.crossesLevels || indirect) && (
+      {/* A 12 px invisible band along the curve. A 1.5 px stroke is a target
+          nobody can hit with a pointer, and WCAG 2.2 SC 2.5.8 asks for 24. */}
+      <path d={d} fill="none" stroke="transparent" strokeWidth={12} />
+      <path
+        d={d}
+        data-ker-id={link.ker_id}
+        data-adjacency={link.adjacency}
+        fill="none"
+        stroke={colour}
+        strokeWidth={strokeWidth}
+        strokeDasharray={dash}
+        markerEnd={marker}
+      />
+      {/* The focus ring. SVG takes no outline in several engines, so the ring
+          is drawn: a wider halo of the same path, shown only while focused. */}
+      <path
+        className="ker-edge-focus"
+        d={d}
+        fill="none"
+        stroke={colour}
+        strokeWidth={strokeWidth + 5}
+        strokeOpacity={0.28}
+        style={{ visibility: 'hidden' }}
+      />
+      {link.feedback_loop && (
+        <g aria-hidden="true">
+          <circle cx={fx} cy={fy} r={7} fill="#fcfcfb" stroke={colour} strokeWidth={1} />
+          <path
+            d={`M ${fx - 3.2} ${fy + 1.6} a 3.2 3.2 0 1 1 3.2 2.4`}
+            fill="none" stroke={colour} strokeWidth={1.2}
+          />
+        </g>
+      )}
+      {(g.crossesLevels || nonAdjacent || link.feedback_loop) && (
         <>
           <rect
             x={mx - half} y={my - 8} width={plateWidth} height={15} rx={4}
             fill="#fcfcfb" stroke={colour} strokeWidth={0.75}
           />
-          <text x={mx} y={my + 3} textAnchor="middle" fontSize={9.5} fill="#4b5157">{text}</text>
+          <text x={mx} y={my + 3} textAnchor="middle" fontSize={9.5} fill="#3f464c">{text}</text>
         </>
       )}
     </g>
```

### `frontend/src/aop/types.ts`

```diff
diff --git a/frontend/src/aop/types.ts b/frontend/src/aop/types.ts
index 405d0b1..2dbfa8d 100644
--- a/frontend/src/aop/types.ts
+++ b/frontend/src/aop/types.ts
@@ -130,6 +130,19 @@ export interface AopKerLink {
    * non-adjacent KER; the view renders it and never hides it.
    */
   non_adjacent_caveat?: string | null
+  /**
+   * True when this relationship closes a loop in the pathway (NU-07).
+   *
+   * A structured field, deliberately, rather than a second arrowhead: a
+   * two-headed arrow says the relationship runs both ways, which is not what
+   * a feedback loop is. The pathway draws a small glyph on the edge when this
+   * is set, and nothing at all when it is absent.
+   *
+   * Nothing in the backend writes it yet, so the glyph does not appear in any
+   * current record. The field is here so the drawing rule exists before the
+   * data does, instead of the loop being inferred from the geometry.
+   */
+  feedback_loop?: boolean | null
   /** AOP-Wiki relationship, or drawn here. Decides whether a page exists. */
   origin: EntityOrigin
   /** Why this relationship was drawn rather than taken from AOP-Wiki. */
```

### `frontend/src/aop/api.ts`

```diff
diff --git a/frontend/src/aop/api.ts b/frontend/src/aop/api.ts
index 068d53d..548fc7c 100644
--- a/frontend/src/aop/api.ts
+++ b/frontend/src/aop/api.ts
@@ -57,7 +57,16 @@ function normaliseLinks(raw: unknown): AopKerLink[] {
     ker_id: String(l.ker_id ?? ''),
     evaluation_id: l.evaluation_id ?? null,
     order_index: typeof l.order_index === 'number' ? l.order_index : i,
+    // NU-07 asked for this default to be confirmed before the pathway made
+    // the dash pattern mean adjacency and nothing else, so: a link that
+    // arrives without an `adjacency` field is drawn as ADJACENT, which is a
+    // claim the record did not make. Every link authored in Ponder states it
+    // (the author screen refuses to add one until it does), so the default
+    // only applies to backend data that omits the field. It is left as it
+    // was and raised as a decision, rather than changed underneath a lane
+    // that does not own the type.
     adjacency: l.adjacency ?? 'adjacent',
+    feedback_loop: l.feedback_loop === true,
     // A word this frontend does not know is reported as unrecognised, never
     // folded into 'pending': a cancelled or finished relationship shown as
     // 'not assessed' is a false statement about the run.
```

### `frontend/src/explorer/engine.ts`

```diff
diff --git a/frontend/src/explorer/engine.ts b/frontend/src/explorer/engine.ts
index 781d950..0b2c4dc 100644
--- a/frontend/src/explorer/engine.ts
+++ b/frontend/src/explorer/engine.ts
@@ -31,8 +31,45 @@
 /* eslint-disable */
 // @ts-nocheck
 
+import { BAR_SEGMENT_SEPARATOR, DONUT, STATUS_BAR, barColour } from '../design/tokens'
+
 export const EXPLORER_DATA_URL = '/aopwiki_graph_data.json'
 
+/**
+ * NV-02 — which palette a bar series is drawn in, decided here and nowhere
+ * else.
+ *
+ * The status bars take the violet ramp, looked up by series NAME: the `col`
+ * the release JSON carries for each series is a second palette shipped as
+ * data, and a recolour that leaves it in place is a recolour of one of two
+ * definitions.
+ *
+ * The assessment-level bars (`alevel`, `klevel`) keep their JSON colours,
+ * which are the donut colours. That is owner decision OD-01 B and not an
+ * oversight: each of those panels sits directly under a donut of the same
+ * categories, and a reader matches the two by colour.
+ *
+ * Exported because this is the rule the acceptance test needs, and mounting
+ * the whole explorer to read a fill would test the canvas, not the rule.
+ */
+export function segColour(g, ser) {
+  return g.key === 'status' ? barColour(ser.name) : ser.col
+}
+
+/**
+ * NV-03 — whether a series counts as "work already done".
+ *
+ * The "lift the gaps" tour step dims the completed segments and lifts the
+ * rest. It found them by comparing the drawn fill to the donut green, so a
+ * recolour would silently change which segments the step lifts. The answer is
+ * taken from the series' ORIGINAL colour and stamped on the rect as
+ * `data-done`; the tour reads the flag. The set is therefore the same set
+ * before and after the recolour, which is what NV-03 asks for.
+ */
+export function isDoneSeries(ser) {
+  return ser.col === DONUT.done
+}
+
 export const EXPLORER_CSS = ".pex *{margin:0;padding:0;box-sizing:border-box}\n.pex{display:flex;flex-direction:column;flex:1;min-height:0;min-width:0;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#f6f7f4;display:flex;flex-direction:column;color:#1f2328}\n.pex #pex-header{background:#fff;border-bottom:1px solid #e4e5e0;padding:9px 18px;box-shadow:0 1px 3px rgba(31,35,40,.08);display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap}\n.pex #pex-header h1{font-size:18px;letter-spacing:-.2px}\n.pex .sub{font-size:11px;color:#6b7178;max-width:600px}\n.pex .hstats{display:flex;gap:15px;font-size:10px;color:#6b7178;text-align:center}\n.pex .hstats strong{color:#3f464c;font-size:13px;display:block}\n.pex .hgroup{display:flex;align-items:center;gap:18px;flex:1}\n.pex .hctl{display:flex;align-items:center;gap:13px}\n.pex .seg{display:flex;border:1px solid #d7d9d3;border-radius:5px;overflow:hidden}\n.pex .seg button{padding:7px 14px;background:#fff;color:#3f464c;border:none;border-right:1px solid #e4e5e0;cursor:pointer;font-size:12px;font-weight:600}\n.pex .seg button:last-child{border-right:none}\n.pex .seg button:hover{background:#f0f1ee}\n.pex .seg button.active{background:#3f464c;color:#fff}\n.pex .seg.sm button{padding:6px 11px;font-size:11px;font-weight:500}\n.pex .seg.sm button.active{background:#6b7178}\n.pex #pex-entityWrap{display:none;align-items:center;gap:7px}\n.pex #pex-entityWrap.on{display:flex}\n.pex .lbl{font-size:10px;text-transform:uppercase;letter-spacing:.6px;color:#8a9097}\n.pex #pex-main{display:flex;flex:1;gap:10px;padding:10px;overflow:hidden}\n.pex #pex-stage{flex:1;background:#fff;border-radius:6px;box-shadow:0 2px 8px rgba(31,35,40,.08);position:relative;overflow:hidden}\n.pex canvas{display:block;cursor:grab}\n.pex canvas.drag{cursor:grabbing}\n.pex canvas.hot{cursor:pointer}\n.pex #pex-side{width:348px;background:#fff;border-radius:6px;box-shadow:0 2px 8px rgba(31,35,40,.08);padding:14px;overflow-y:auto;display:flex;flex-direction:column;gap:10px;font-size:12px}\n.pex .sec{border:1px solid #e4e5e0;padding:10px;border-radius:4px;background:#f6f7f4}\n.pex .sec h3{font-size:11px;font-weight:600;color:#3f464c;margin-bottom:8px;text-transform:uppercase;letter-spacing:.4px}\n.pex .sg{margin-bottom:9px}\n.pex .sg:last-child{margin-bottom:0}\n.pex .sl{display:flex;flex-wrap:nowrap;align-items:baseline;justify-content:space-between;gap:10px;font-size:11px;margin-bottom:4px}\n.pex .sl strong{color:#1f2328;font-weight:400;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}\n.pex .sl span{color:#6b7178;white-space:nowrap;flex:0 0 auto}\n.pex input[type=range]{display:block;width:100%;height:4px;border-radius:2px;background:#e4e5e0;outline:none;accent-color:#3f464c;cursor:pointer}\n.pex select{width:100%;padding:5px 6px;font-size:11px;border:1px solid #d7d9d3;border-radius:3px;background:#fff;color:#1f2328;cursor:pointer;margin-bottom:7px}\n.pex .fi{display:flex;align-items:center;gap:7px;margin-bottom:5px;font-size:11px}\n.pex .fi:last-child{margin-bottom:0}\n.pex .fi input{accent-color:#3f464c;cursor:pointer;width:13px;height:13px;flex-shrink:0}\n.pex .fi label{cursor:pointer;user-select:none;display:flex;align-items:center;gap:6px;flex:1;min-width:0}\n.pex .dot{width:10px;height:10px;border-radius:50%;flex-shrink:0;display:inline-block}\n.pex .num{width:15px;height:15px;border-radius:50%;flex-shrink:0;display:inline-flex;align-items:center;justify-content:center;font-size:9px;font-weight:700;color:#fff}\n.pex .cnt{color:#9aa0a6;font-size:10px;margin-left:auto;flex-shrink:0}\n.pex .ell{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}\n.pex button.act{width:100%;padding:8px;background:#3f464c;color:#fff;border:none;border-radius:4px;cursor:pointer;font-size:11px;font-weight:600}\n.pex button.act:hover{background:#2b3136}\n.pex .mini{display:flex;gap:6px}\n.pex button.tiny{flex:1;padding:5px;background:#fff;color:#3f464c;border:1px solid #d7d9d3;border-radius:3px;cursor:pointer;font-size:10px}\n.pex button.tiny:hover{background:#eceee9}\n.pex #pex-tip{position:absolute;pointer-events:none;background:#1f2328;color:#fff;padding:7px 10px;border-radius:4px;font-size:11px;line-height:1.45;max-width:330px;display:none;z-index:20;box-shadow:0 4px 14px rgba(0,0,0,.25)}\n.pex #pex-tip .t{font-weight:600;margin-bottom:2px}\n.pex #pex-tip .m{color:#b9bfc5;font-size:10px}\n.pex #pex-note{position:absolute;left:12px;top:9px;font-size:10px;color:#9aa0a6;background:rgba(255,255,255,.9);padding:4px 8px;border-radius:3px;max-width:62%}\n.pex #pex-modal{display:none;position:fixed;inset:0;background:rgba(31,35,40,.45);z-index:1000;align-items:center;justify-content:center}\n.pex #pex-modal.on{display:flex}\n.pex #pex-mc{background:#fff;border-radius:8px;max-width:620px;width:90%;max-height:84vh;overflow-y:auto;padding:24px;box-shadow:0 12px 44px rgba(0,0,0,.3);position:relative}\n.pex #pex-mx{position:absolute;top:12px;right:12px;background:none;border:none;font-size:22px;color:#6b7178;cursor:pointer;line-height:1}\n.pex #pex-mx:hover{color:#1f2328}\n.pex .mt{font-size:18px;font-weight:600;margin-bottom:3px;padding-right:34px}\n.pex .mid{font-size:11px;color:#8a9097}\n.pex .mhead{border-bottom:1px solid #e4e5e0;padding-bottom:14px;margin-bottom:14px}\n.pex .ms{margin-bottom:14px;padding-bottom:14px;border-bottom:1px solid #e4e5e0}\n.pex .ms:last-child{border-bottom:none;margin-bottom:0;padding-bottom:0}\n.pex .ms h4{font-size:10px;font-weight:600;color:#6b7178;margin-bottom:7px;text-transform:uppercase;letter-spacing:.6px}\n.pex .kv{display:grid;grid-template-columns:158px 1fr;gap:5px 12px;font-size:12px;line-height:1.5}\n.pex .kv .k{color:#6b7178}\n.pex .tag{display:inline-block;background:#f6f7f4;border:1px solid #e4e5e0;padding:3px 7px;border-radius:3px;margin:0 4px 4px 0;font-size:11px;text-decoration:none;color:#3f464c}\n.pex .tag:hover{background:#eceee9}\n.pex .badge{display:inline-block;padding:3px 9px;border-radius:3px;font-size:11px;font-weight:600;border:1px solid}\n.pex .mlink{display:inline-block;margin-top:11px;padding:8px 13px;background:#3f464c;color:#fff;text-decoration:none;border-radius:4px;font-size:11px;font-weight:600}\n.pex .mlink:hover{background:#2b3136}\n.pex .bar{height:7px;background:#eceee9;border-radius:4px;overflow:hidden;margin-top:3px}\n.pex .bar i{display:block;height:100%}\n.pex .fl{display:flex;align-items:center;gap:8px;font-size:12px;padding:3px 0}\n.pex .fl .ck{width:15px;height:15px;border-radius:3px;display:inline-flex;align-items:center;justify-content:center;font-size:10px;font-weight:700;color:#fff;flex-shrink:0}\n.pex .fsum{font-size:12px;color:#6b7178;margin-bottom:8px}\n.pex::-webkit-scrollbar{width:7px}\n.pex::-webkit-scrollbar-thumb{background:#c9ccc6;border-radius:4px}\n.pex .brand{color:#1f2328;line-height:0;flex-shrink:0}\n.pex .brand svg{overflow:visible}\n.pex .fi{display:grid;grid-template-columns:13px 1fr 22px;align-items:center;gap:7px}\n.pex .fi label{min-width:0}\n.pex button.eye{background:none;border:none;padding:2px 0;cursor:pointer;color:#9aa0a6;line-height:0;\n  display:flex;align-items:center;justify-content:center}\n.pex button.eye:hover{color:#3f464c}\n.pex button.eye.off{color:#c9ccc6}\n.pex .fi2{display:flex;align-items:center;gap:7px;font-size:11px}\n.pex .fi2 input{accent-color:#3f464c;cursor:pointer;width:13px;height:13px}\n.pex .fi2 label{cursor:pointer;user-select:none}\n.pex .hint{font-size:10px;color:#9aa0a6;margin-top:6px;line-height:1.4}\n.pex .pex #pex-legend, .pex .pex #pex-edgeLegend{max-height:208px;overflow-y:auto;margin-top:2px;padding-right:2px}\n.pex #pex-legend, .pex #pex-edgeLegend{max-height:208px;overflow-y:auto;margin-top:2px;padding-right:2px}\n.pex .sec h3{position:sticky;top:0;background:#f6f7f4;z-index:1}\n.pex .searchwrap{position:relative}\n.pex #pex-q{width:100%;padding:7px 10px;font-size:12px;font-family:inherit;color:#1f2328;\n  border:1px solid #d7d9d3;border-radius:5px;background:#fff;outline:none}\n.pex #pex-q:focus{border-color:#9aa0a6;box-shadow:0 0 0 3px rgba(63,70,76,.08)}\n.pex #pex-sugg{display:none;position:fixed;overflow-y:auto;\n  background:#fff;border:1px solid #d7d9d3;border-radius:6px;box-shadow:0 8px 24px rgba(31,35,40,.16);z-index:400}\n.pex #pex-sugg.on{display:block}\n.pex .sgrow{padding:7px 10px;cursor:pointer;border-bottom:1px solid #f2f3f0;display:flex;gap:8px;align-items:baseline}\n.pex .sgrow:last-child{border-bottom:none}\n.pex .sgrow:hover, .pex .sgrow.sel{background:#f6f7f4}\n.pex .sgrow .kind{font-size:9px;text-transform:uppercase;letter-spacing:.6px;color:#fff;\n  background:#9aa0a6;border-radius:3px;padding:2px 5px;flex:none;min-width:34px;text-align:center}\n.pex .sgrow .kind.aop{background:#3f464c}\n.pex .sgrow .kind.ke{background:#8cba6e}\n.pex .sgrow .kind.ker{background:#7fa8c9}\n.pex .sgrow .t{font-size:12px;color:#1f2328;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}\n.pex .sgrow .s{font-size:10px;color:#9aa0a6;flex:none}\n.pex .sgrow .none{color:#9aa0a6;font-size:11px}\n.pex .fchip{display:flex;align-items:center;gap:7px;font-size:11px;background:#eef1ec;border:1px solid #d7d9d3;\n  border-radius:12px;padding:3px 5px 3px 9px;color:#3f464c;max-width:420px}\n.pex .fchip b{font-weight:600}\n.pex .fchip .x{background:none;border:none;cursor:pointer;color:#6b7178;font-size:14px;line-height:1;padding:0 4px}\n.pex .fchip .x:hover{color:#1f2328}\n.pex #pex-zoomctl{position:absolute;top:12px;right:12px;z-index:40;display:flex;flex-direction:column;gap:5px;\n  opacity:.34;transition:opacity .16s ease}\n.pex #pex-zoomctl:hover, .pex #pex-zoomctl:focus-within{opacity:1}\n.pex #pex-zoomctl button{width:30px;height:30px;display:flex;align-items:center;justify-content:center;\n  background:rgba(255,255,255,.92);color:#3f464c;border:1px solid #d7d9d3;border-radius:5px;\n  cursor:pointer;padding:0;box-shadow:0 1px 3px rgba(31,35,40,.12)}\n.pex #pex-zoomctl button:hover{background:#fff;border-color:#9aa0a6;color:#1f2328}\n.pex #pex-zoomctl button:active{background:#f0f1ee}\n.pex{display:flex;flex-direction:column;flex:1;min-height:0;min-width:0;overflow:hidden}\n.pex #pex-main{min-height:0;min-width:0}\n.pex #pex-stage{min-height:0;min-width:0}\n.pex #pex-side{flex:none;min-height:0}\n.pex #pex-grip{flex:none;width:7px;margin:0 -2px;cursor:col-resize;border-radius:4px;background:transparent;\n  position:relative;z-index:30}\n.pex #pex-grip::after{content:'';position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);\n  width:3px;height:40px;border-radius:2px;background:#d7d9d3}\n.pex #pex-grip:hover::after, .pex #pex-grip.on::after{background:#9aa0a6;height:64px}\nbody.resizing{cursor:col-resize;user-select:none}\n.pex #pex-chip{display:flex;flex-wrap:wrap;gap:6px;align-items:center}\n.pex .clearall{font-size:11px;padding:3px 9px;background:#fff;color:#3f464c;border:1px solid #d7d9d3;\n  border-radius:12px;cursor:pointer;font-family:inherit}\n.pex .clearall:hover{background:#f0f1ee;border-color:#9aa0a6;color:#1f2328}\n.pex #pex-dataview{display:none;position:absolute;inset:0;overflow-y:auto;padding:14px 16px 24px;background:#fff}\n.pex #pex-dataview.on{display:block}\n.pex .dsec{font-size:11px;font-weight:700;color:#3f464c;text-transform:uppercase;letter-spacing:.5px;\n  margin:4px 0 10px}\n.pex .drow{margin-bottom:26px}\n.pex .dpanel{border:1px solid #e4e5e0;border-radius:6px;background:#fff;padding:10px 12px 4px;margin-bottom:14px}\n.pex .dpanel svg{width:100%;height:auto;display:block}\n.pex .dhead{display:flex;flex-wrap:wrap;align-items:baseline;justify-content:space-between;gap:10px;margin-bottom:4px}\n.pex .dhead h4{font-size:13px;font-weight:700;color:#1f2328}\n.pex .dleg{display:flex;flex-wrap:wrap;gap:12px;font-size:10.5px;color:#6b7178}\n.pex .dlg{display:flex;align-items:center;gap:5px}\n.pex .dlg i{width:9px;height:9px;border-radius:2px;display:inline-block}\n.pex .dlg b{color:#3f464c;font-weight:600}\n.pex .dempty{color:#9aa0a6;font-size:12px;padding:30px;text-align:center}\n.pex .hint{font-size:10px;color:#9aa0a6;margin-top:7px;line-height:1.45}\n.pex #pex-dcard{display:none;position:fixed;z-index:500;width:330px;background:#fff;border:1px solid #d7d9d3;\n  border-radius:7px;box-shadow:0 10px 30px rgba(31,35,40,.18);padding:12px 14px;pointer-events:none}\n.pex #pex-dcard.on{display:block}\n.pex .dcard-h{display:flex;align-items:center;gap:8px;font-size:12.5px;color:#1f2328}\n.pex .dcard-h i{width:10px;height:10px;border-radius:2px;flex:none}\n.pex .dcard-h b{font-weight:700}\n.pex .dcard-n{font-size:11px;color:#3f464c;font-weight:600;margin:3px 0 7px}\n.pex .dcard-n span{color:#9aa0a6;font-weight:400}\n.pex #pex-dcard p{font-size:11.5px;line-height:1.5;color:#3f464c;margin:0}\n.pex #pex-dcard p.why{margin-top:8px;padding-top:8px;border-top:1px dashed #d7d9d3;color:#6b7178}\n.pex svg.dim .dseg, .pex svg.dim .bseg{opacity:.34}\n.pex svg.dim .dseg.lift, .pex svg.dim .bseg.lift{opacity:1}\n.pex .dseg, .pex .bseg{transition:opacity .12s ease,transform .12s ease}\n.pex .dseg.lift{filter:drop-shadow(0 2px 5px rgba(31,35,40,.22))}\n.pex .bseg.lift{stroke:#1f2328;stroke-width:1}\n.pex .ddonuts{display:grid;grid-template-columns:repeat(auto-fit,minmax(360px,1fr));gap:14px;align-items:start}\n.pex .ddonuts .dpanel{margin-bottom:0}\n.pex .dcols{display:grid;gap:14px;align-items:start}\n.pex .dcol{min-width:0;display:flex;flex-direction:column;gap:14px}\n.pex .dcol .dpanel{margin-bottom:0}\n.pex .subh{font-size:10px;font-weight:700;color:#9aa0a6;text-transform:uppercase;letter-spacing:.5px;margin:8px 0 4px}\n.pex .subh:first-child{margin-top:0}\n.pex .dfull{margin-top:14px}\n.pex .dfull .dpanel{margin-bottom:0}\n.pex .pnav{display:flex;align-items:center;gap:22px;font-size:13px;margin-right:4px}\n.pex .pnav a{color:#4b5157;text-decoration:none;padding:6px 0}\n.pex .pnav a:hover{color:#1f2328}\n.pex .pnav .on{color:#1f2328;font-weight:600;border-bottom:2px solid #3f464c;padding:6px 0}\n.pex a.brandlink{display:flex;align-items:center;gap:10px;text-decoration:none;color:#1f2328}\n.pex a.brandlink h1{font-size:18px;letter-spacing:-.2px}\n@media (max-width:900px){.pex .pnav a{display:none}}\n.pex #pex-playTour{display:inline-flex;align-items:center;gap:6px;border:1px solid #cfd4cd;background:#fff;color:#1f2328;font:600 12.5px/1 inherit;padding:7px 12px;border-radius:7px;cursor:pointer}\n.pex #pex-playTour:hover{background:#f3f5f2;border-color:#9aa49a}\n.pex #pex-playTour .tri{font-size:10px}\n.pex #pex-scrim{position:fixed;inset:0;background:rgba(24,27,31,.66);opacity:0;pointer-events:none;transition:opacity .4s ease;z-index:900}\n.pex.tour-on #pex-scrim{opacity:1;pointer-events:auto}\n.pex.tour-on #pex-stage{position:relative;z-index:950;border-radius:10px;box-shadow:0 0 0 1px rgba(255,255,255,.22),0 26px 90px rgba(0,0,0,.5)}\n.pex.tour-on #pex-modal{background:transparent}\n.pex.tour-on #pex-modal.tourpos{justify-content:flex-start;padding-left:3.5vw}\n.pex.tour-on #pex-modal.tourpos #pex-mc{max-height:76vh;max-width:min(560px,46vw)}\n.pex #pex-story{position:fixed;right:26px;bottom:26px;width:384px;max-width:calc(100vw - 52px);background:#fff;border-radius:12px;z-index:1200;display:none;overflow:hidden;box-shadow:0 30px 90px rgba(0,0,0,.42),0 0 0 1px rgba(31,35,40,.1)}\n.pex #pex-story.on{display:block}\n.pex #pex-story .shead{display:flex;align-items:center;justify-content:space-between;padding:11px 15px 0}\n.pex #pex-story .sn{font:600 11px/1 inherit;letter-spacing:.09em;text-transform:uppercase;color:#7d857c}\n.pex #pex-story .sx{border:0;background:none;color:#7d857c;font:600 11.5px/1 inherit;cursor:pointer;padding:3px}\n.pex #pex-story .sx:hover{color:#1f2328}\n.pex #pex-story .skick{padding:8px 15px 0;font:600 12px/1.35 inherit;color:#4f8a3d}\n.pex #pex-story .sfig{padding:9px 15px 0;font:700 25px/1.1 inherit;color:#1f2328;letter-spacing:-.015em}\n.pex #pex-story h4{margin:7px 15px 0;font:700 15.5px/1.3 inherit;color:#1f2328}\n.pex #pex-story p{margin:7px 15px 0;font:400 13.3px/1.58 inherit;color:#3f464c}\n.pex #pex-story p.sclose{margin-top:9px;padding-top:9px;border-top:1px solid #eceee9;font-style:italic;color:#1f2328}\n.pex #pex-story .sfoot{display:flex;gap:8px;align-items:center;padding:13px 15px 14px}\n.pex #pex-story .sfoot button{border:1px solid #cfd4cd;background:#fff;color:#1f2328;font:600 12px/1 inherit;padding:7px 11px;border-radius:7px;cursor:pointer}\n.pex #pex-story .sfoot button:hover{background:#f3f5f2}\n.pex #pex-story .sfoot button[disabled]{opacity:.4;cursor:default}\n.pex #pex-story .sfoot .srestart{margin-left:auto}\n.pex #pex-story .sfoot .snext{background:#1f2328;border-color:#1f2328;color:#fff}\n.pex #pex-story .sfoot .snext:hover{background:#000}\n.pex #pex-story .sbar{height:3px;background:#eceee9}\n.pex #pex-story .sbar i{display:block;height:3px;width:0;background:#4f8a3d}\n.pex #pex-helpCard{position:absolute;display:none;z-index:970;background:#fff;border-left:3px solid #8cba6e;border-radius:9px;padding:9px 13px;font:600 12.5px/1.2 inherit;color:#1f2328;pointer-events:none;box-shadow:0 12px 34px rgba(0,0,0,.24),0 0 0 1px rgba(31,35,40,.1)}\n.pex #pex-helpCard i{position:absolute;right:18px;bottom:-6px;width:12px;height:12px;background:#fff;transform:rotate(45deg);box-shadow:3px 3px 7px rgba(0,0,0,.07)}\n@media (prefers-reduced-motion:reduce){.pex #pex-story .sbar i{transition:none!important}}\n"
 
 const MARKUP = "\n<div id=\"pex-header\">\n  <div class=\"hgroup\">\n    <a class=\"brandlink\" href=\"__HOME__\"><svg class=\"pmark\" viewBox=\"0 0 100 100\" width=\"30\" height=\"30\" role=\"img\" aria-label=\"Ponder\"><g transform=\"rotate(-25 50 50)\" fill=\"none\" stroke=\"currentColor\" stroke-linecap=\"round\"><path d=\"M40.0,50 A12.5,12.5 0 0 1 15.0,50 A12.5,12.5 0 0 1 40.0,50 L58.0,50 A14.0,14.0 0 0 1 86.0,50 A14.0,14.0 0 0 1 58.0,50\" stroke-width=\"7\"/><circle cx=\"27.5\" cy=\"50\" r=\"12.5\" fill=\"currentColor\" stroke=\"none\"/><circle cx=\"72\" cy=\"50\" r=\"14\" fill=\"currentColor\" stroke=\"none\"/></g></svg><h1>Ponder&rsquo;s AOP-Wiki Explorer</h1></a>\n    <div><div class=\"sub\" id=\"pex-subtitle\">Release 2026-10-01</div></div>\n    <div class=\"hstats\">\n      <div><strong id=\"pex-s1\">&mdash;</strong>key events</div>\n      <div><strong id=\"pex-s2\">&mdash;</strong>relationships</div>\n      <div><strong id=\"pex-s3\">&mdash;</strong>AOPs</div>\n      <div><strong id=\"pex-s4\">&mdash;</strong>drawn</div>\n    </div>\n  </div>\n  <div class=\"hctl\">\n<nav class=\"pnav\"><a href=\"__HOME__\">About</a><span class=\"on\">Explorer</span><a href=\"mailto:__CONTACT__\">Contact</a></nav>\n    <button id=\"pex-playTour\" title=\"Play the guided tour\"><span class=\"tri\">&#9654;</span>Tour</button>\n    <div class=\"seg\" id=\"pex-vizSeg\"><button data-viz=\"network\" class=\"active\">Network</button><button data-viz=\"data\">Data</button></div>\n    <div id=\"pex-entityWrap\"><span class=\"lbl\">show</span>\n      <div class=\"seg sm\" id=\"pex-entSeg\"><button data-ent=\"aop\">AOPs</button><button data-ent=\"ke\" class=\"active\">Key events</button><button data-ent=\"ker\">Relationships</button></div>\n    </div>\n  </div>\n</div>\n<div id=\"pex-main\">\n  <div id=\"pex-stage\"><canvas id=\"pex-cv\"></canvas><div id=\"pex-dataview\"></div><div id=\"pex-zoomctl\"><button id=\"pex-zIn\" title=\"Zoom in\" aria-label=\"Zoom in\"><svg viewBox=\"0 0 16 16\" width=\"15\" height=\"15\"><path d=\"M8 3.5v9M3.5 8h9\" stroke=\"currentColor\" stroke-width=\"1.7\" stroke-linecap=\"round\" fill=\"none\"/></svg></button><button id=\"pex-zOut\" title=\"Zoom out\" aria-label=\"Zoom out\"><svg viewBox=\"0 0 16 16\" width=\"15\" height=\"15\"><path d=\"M3.5 8h9\" stroke=\"currentColor\" stroke-width=\"1.7\" stroke-linecap=\"round\" fill=\"none\"/></svg></button><button id=\"pex-zFit\" title=\"Centre the network\" aria-label=\"Centre the network\"><svg viewBox=\"0 0 16 16\" width=\"15\" height=\"15\"><circle cx=\"8\" cy=\"8\" r=\"3\" stroke=\"currentColor\" stroke-width=\"1.5\" fill=\"none\"/><path d=\"M8 1v2.2M8 12.8V15M1 8h2.2M12.8 8H15\" stroke=\"currentColor\" stroke-width=\"1.5\" stroke-linecap=\"round\"/></svg></button></div><div id=\"pex-tip\"></div><div id=\"pex-note\"></div></div>\n  <div id=\"pex-grip\" title=\"Drag to resize; double-click to reset\"></div>\n  <div id=\"pex-side\">\n    <div class=\"sec\" id=\"pex-searchSec\"><h3>Find</h3>\n      <div class=\"searchwrap\">\n        <input id=\"pex-q\" type=\"search\" autocomplete=\"off\" spellcheck=\"false\"\n               placeholder=\"AOP, key event or relationship&hellip;\" aria-label=\"Search\">\n        <div id=\"pex-sugg\"></div>\n      </div>\n      <div id=\"pex-chip\" style=\"display:none;margin-top:8px\"></div>\n    </div>\n    <div class=\"sec\" id=\"pex-dataSec\" style=\"display:none\"><h3>Data panels</h3>\n      <div class=\"seg sm\" id=\"pex-dataMode\" style=\"margin-bottom:8px\"><button data-dm=\"count\" class=\"active\">Counts</button><button data-dm=\"pct\">Share</button></div>\n      <div class=\"subh\">Current release &mdash; donuts</div>\n      <div class=\"fi\"><input type=\"checkbox\" id=\"pex-dpDaop\" checked><label for=\"pex-dpDaop\">AOP assessment level</label></div>\n      <div class=\"fi\"><input type=\"checkbox\" id=\"pex-dpDke\" checked><label for=\"pex-dpDke\">Key event description level</label></div>\n      <div class=\"fi\"><input type=\"checkbox\" id=\"pex-dpDker\" checked><label for=\"pex-dpDker\">Relationship level</label></div>\n      <div class=\"subh\">Every release &mdash; stacked bars</div>\n      <div class=\"fi\"><input type=\"checkbox\" id=\"pex-dpStatus\" checked><label for=\"pex-dpStatus\">AOP status</label></div>\n      <div class=\"fi\"><input type=\"checkbox\" id=\"pex-dpAlevel\" checked><label for=\"pex-dpAlevel\">AOP assessment level</label></div>\n      <div class=\"fi\"><input type=\"checkbox\" id=\"pex-dpKlevel\" checked><label for=\"pex-dpKlevel\">Relationship level</label></div>\n      <div class=\"hint\">Columns read AOP, KE, KER from left to right; bars sit under their own donut. Stacks run from the least-advanced category at the base.</div>\n    </div>\n    <div class=\"sec\" id=\"pex-axisSec\" style=\"display:none\">\n      <h3>Axes</h3>\n      <div class=\"sl\"><strong>X axis</strong></div><select id=\"pex-selX\"></select>\n      <div class=\"sl\"><strong>Y axis</strong></div><select id=\"pex-selY\"></select>\n      <div class=\"sg\"><div class=\"sl\"><strong>Jitter</strong><span id=\"pex-vJit\">0.45</span></div>\n        <input type=\"range\" id=\"pex-rJit\" min=\"0\" max=\"1\" step=\"0.05\" value=\"0.45\"></div>\n    </div>\n    <div class=\"sec\" id=\"pex-colourSec\"><h3>Colour nodes by</h3><select id=\"pex-selColour\"></select>\n      <div class=\"mini\"><button class=\"tiny\" id=\"pex-nAll\">All coloured</button><button class=\"tiny\" id=\"pex-nNone\">All grey</button></div>\n      <div class=\"mini\" style=\"margin-top:5px\"><button class=\"tiny\" id=\"pex-nShow\">Show all</button><button class=\"tiny\" id=\"pex-nHide\">Hide all</button></div>\n      <div id=\"pex-legend\"></div></div>\n    <div class=\"sec\" id=\"pex-edgeColourSec\"><h3>Colour relationships by</h3><select id=\"pex-selEdgeColour\"></select>\n      <div class=\"mini\" id=\"pex-edgeAllNone\" style=\"display:none\"><button class=\"tiny\" id=\"pex-eAll\">All coloured</button><button class=\"tiny\" id=\"pex-eNone\">All grey</button></div>\n      <div class=\"mini\" id=\"pex-edgeShowHide\" style=\"display:none;margin-top:5px\"><button class=\"tiny\" id=\"pex-eShow\">Show all</button><button class=\"tiny\" id=\"pex-eHide\">Hide all</button></div>\n      <div class=\"fi\" id=\"pex-rowGroup\" style=\"display:none\"><input type=\"checkbox\" id=\"pex-cGroup\"><label for=\"pex-cGroup\">Reorganise network into these clusters</label></div>\n      <div id=\"pex-edgeLegend\"></div></div>\n    <div class=\"sec\" id=\"pex-appearSec\">\n      <h3 id=\"pex-apTitle\">Appearance</h3>\n      <div class=\"sg\"><div class=\"sl\"><strong>Node size</strong><span id=\"pex-vSize\">1.0&times;</span></div>\n        <input type=\"range\" id=\"pex-rSize\" min=\"0.2\" max=\"10\" step=\"0.05\" value=\"1\"></div>\n      <div class=\"sg\"><div class=\"sl\"><strong>Node spacing</strong><span id=\"pex-vSpace\">1.00&times;</span></div>\n        <input type=\"range\" id=\"pex-rSpace\" min=\"0.2\" max=\"4\" step=\"0.02\" value=\"1\"></div>\n      <div class=\"sg\" id=\"pex-rowSpread\" style=\"display:none\"><div class=\"sl\"><strong>Cluster separation</strong><span id=\"pex-vSpread2\">1.00&times;</span></div>\n        <input type=\"range\" id=\"pex-rSpread\" min=\"0\" max=\"2.5\" step=\"0.01\" value=\"1\"></div>\n      <div class=\"sg\" id=\"pex-rowGrav\"><div class=\"sl\"><strong>Gravity</strong><span id=\"pex-vGrav\">0.50</span></div>\n        <input type=\"range\" id=\"pex-rGrav\" min=\"0\" max=\"1\" step=\"0.01\" value=\"0.5\"></div>\n      <div class=\"sg\" id=\"pex-rowIso\"><div class=\"sl\"><strong>Unconnected KE distance</strong><span id=\"pex-vIso\">0.90&times;</span></div>\n        <input type=\"range\" id=\"pex-rIso\" min=\"0\" max=\"3\" step=\"0.01\" value=\"0.9\"></div>\n      <div class=\"sg\" id=\"pex-rowEdge\"><div class=\"sl\"><strong>Edge thickness</strong><span id=\"pex-vEdge\">1.0&times;</span></div>\n        <input type=\"range\" id=\"pex-rEdge\" min=\"0.1\" max=\"10\" step=\"0.05\" value=\"1\"></div>\n      <div class=\"sg\" id=\"pex-rowOpac\"><div class=\"sl\"><strong>Edge opacity</strong><span id=\"pex-vOpac\">70%</span></div>\n        <input type=\"range\" id=\"pex-rOpac\" min=\"0\" max=\"100\" step=\"1\" value=\"70\"></div>\n      <div class=\"sg\"><div class=\"sl\"><strong>Node opacity</strong><span id=\"pex-vNodeOpac\">35%</span></div>\n        <input type=\"range\" id=\"pex-rNodeOpac\" min=\"0\" max=\"100\" step=\"1\" value=\"35\"></div>\n      <div class=\"sg\"><div class=\"sl\"><strong>Node outline</strong><span id=\"pex-vStroke\">0.0</span></div>\n        <input type=\"range\" id=\"pex-rStroke\" min=\"0\" max=\"3\" step=\"0.1\" value=\"0\"></div>\n      <div class=\"sg\" id=\"pex-rowMinDeg\"><div class=\"sl\"><strong>Min. relationships</strong><span id=\"pex-vMinDeg\">0</span></div>\n        <input type=\"range\" id=\"pex-rMinDeg\" min=\"0\" max=\"20\" step=\"1\" value=\"0\"></div>\n    </div>\n    <div class=\"sec\" id=\"pex-dispSec2\"><h3>Labels</h3>\n      <div class=\"fi2\"><input type=\"checkbox\" id=\"pex-cLabel\" checked><label for=\"pex-cLabel\">Number and name the clusters</label></div>\n      <div class=\"sg\" style=\"margin-top:9px\"><div class=\"sl\"><strong>Label opacity</strong><span id=\"pex-vLabelOpac\">100%</span></div>\n        <input type=\"range\" id=\"pex-rLabelOpac\" min=\"5\" max=\"100\" step=\"1\" value=\"100\"></div>\n      <div class=\"hint\" id=\"pex-labelHint\">Numbers mark each group's centre; the legend lists them.</div>\n    </div>\n    <div class=\"sec\" id=\"pex-dispSec\"><h3>Display</h3>\n      <div class=\"fi\"><input type=\"checkbox\" id=\"pex-cEdges\" checked><label for=\"pex-cEdges\">Show relationships</label></div>\n      <div class=\"fi\"><input type=\"checkbox\" id=\"pex-cIso\" checked><label for=\"pex-cIso\">Unconnected key events<span class=\"cnt\" id=\"pex-isoCount\">&mdash;</span></label></div>\n      <div class=\"fi\"><input type=\"checkbox\" id=\"pex-cArrow\"><label for=\"pex-cArrow\">Direction arrows (zoom in)</label></div>\n    </div>\n    <div class=\"sec\" id=\"pex-resetSec\"><button class=\"act\" id=\"pex-bReset\">Reset view</button></div>\n  </div>\n</div>\n<div id=\"pex-dcard\"></div>\n<div id=\"pex-scrim\"></div>\n<div id=\"pex-story\"><div class=\"shead\"><span class=\"sn\"></span><button class=\"sx\" type=\"button\">Exit tour</button></div><div class=\"skick\"></div><div class=\"sfig\"></div><h4></h4><p class=\"sbody\"></p><p class=\"sclose\" hidden></p><div class=\"sfoot\"><button class=\"sprev\" type=\"button\">Back</button><button class=\"splay\" type=\"button\">Pause</button><button class=\"srestart\" type=\"button\">Restart</button><button class=\"snext\" type=\"button\">Next</button></div><div class=\"sbar\"><i></i></div></div>\n<div id=\"pex-modal\"><div id=\"pex-mc\"><button id=\"pex-mx\">&times;</button><div id=\"pex-mb\"></div></div></div>\n"
@@ -54,7 +91,11 @@ const LEVELC={Molecular:'#8cba6e',Cellular:'#b4c98f',Tissue:'#f0cf6a',Organ:'#e8
 const SRCC={'organ-level AO':'#8cba6e','organ-level AO + AOP context':'#a8c98a',
   'AOP context':'#f0cf6a','AO text':'#e8b89a','constituent KEs':'#eebcaa',
   unanimous:'#8cba6e',majority:'#f0cf6a','split across AOPs':'#eebcaa',unclassified:'#7fa8c9'};
-const STATUSC={'WPHA/WNT Endorsed':'#8cba6e','Under Review':'#f0cf6a','Under Development':'#eebcaa','Not specified':'#7fa8c9'};
+/* NV-06. The OECD status of an AOP is an ordinal, and it was drawn in the
+   donut palette - the same green that means "fully assessed" one panel away.
+   It now reads from the one status-to-token map, so the canvas and the status
+   bars cannot say different things about the same AOP. */
+const STATUSC=STATUS_BAR;
 const DIRC={ascending:'#8cba6e','same level':'#f0cf6a',descending:'#eebcaa','level unknown':'#c9ccc6'};
 const ADJC={adjacent:'#8cba6e','non-adjacent':'#eebcaa',unknown:'#c9ccc6'};
 const FIELDC={all:'#8cba6e',most:'#b4c98f',some:'#f0cf6a',few:'#eebcaa',none:'#c9ccc6'};
@@ -1077,10 +1118,17 @@ function barPanel(g,cols){
       const raw=ser.v[i],val=dataMode==='pct'?(totals[i]?100*raw/totals[i]:0):raw;
       if(val<=0){acc+=val;return;}
       const h=(val/top)*ih,yy=y(acc+val);
+      const col=segColour(g,ser);
       // no native <title>: a browser tooltip beside the card was rejected before
+      // The 1 px white outline is the NV-02 separator. On a white panel only
+      // the boundaries BETWEEN stacked segments show, which is what two
+      // adjacent rungs of one ramp need to read as two segments.
       s+='<rect class="bseg" x="'+x.toFixed(1)+'" y="'+yy.toFixed(1)+'" width="'+bw.toFixed(1)+
-        '" height="'+Math.max(0.6,h).toFixed(1)+'" fill="'+ser.col+'" data-name="'+esc2(ser.name)+
-        '" data-n="'+raw+'" data-total="'+totals[i]+'" data-col="'+ser.col+'" data-rel="'+rel+'" data-ck="'+g.key+'|'+esc2(ser.name)+'"></rect>';
+        '" height="'+Math.max(0.6,h).toFixed(1)+'" fill="'+col+'" stroke="'+
+        BAR_SEGMENT_SEPARATOR.colour+'" stroke-width="'+BAR_SEGMENT_SEPARATOR.width+
+        '" data-name="'+esc2(ser.name)+
+        '" data-n="'+raw+'" data-total="'+totals[i]+'" data-col="'+col+'" data-done="'+
+        (isDoneSeries(ser)?'1':'0')+'" data-rel="'+rel+'" data-ck="'+g.key+'|'+esc2(ser.name)+'"></rect>';
       acc+=val;});
     s+='<text transform="translate('+(x+bw/2+fs*0.34).toFixed(1)+','+(PT+ih+8)+') rotate(90)" font-size="'+
       fs.toFixed(1)+'" fill="#6b7178" text-anchor="start">'+rel+'</text>';});
@@ -1088,7 +1136,7 @@ function barPanel(g,cols){
   s+='<text transform="translate('+(14*k).toFixed(0)+','+(PT+ih/2)+') rotate(-90)" text-anchor="middle" font-size="'+fsa.toFixed(1)+'" '+
     'fill="#3f464c" font-weight="600">'+esc2(dataMode==='pct'?'Share of '+g.unit+' (%)':g.unit+' (count)')+'</text>';
   const legend=g.series.slice().reverse().map(ser=>
-    '<span class="dlg"><i style="background:'+ser.col+'"></i>'+esc2(ser.name)+
+    '<span class="dlg"><i style="background:'+segColour(g,ser)+'"></i>'+esc2(ser.name)+
     '<b>'+ser.v[ser.v.length-1].toLocaleString()+'</b></span>').join('');
   return '<div class="dpanel"><div class="dhead"><h4>'+esc2(g.title)+'</h4><div class="dleg">'+legend+'</div></div>'+
     '<svg viewBox="0 0 '+W+' '+H+'" preserveAspectRatio="xMidYMid meet" role="img" aria-label="'+
@@ -1286,15 +1334,17 @@ function setPanels(donuts,bars){
   drawData();
 }
 /* Everything not written through - the yellow, red and grey segments of both
-   charts - stays at full strength while the completed green recedes. */
-const DONE_COL='#8cba6e';
+   charts - stays at full strength while the completed segment recedes. Which
+   segment counts as completed is decided where the bars are drawn (NV-03),
+   from the series' original colour, so the recolour moved no segment in or
+   out of this set. */
 function liftGaps(mode){
   const st=stage;
   const rel=DATA.census.releases,last=rel[rel.length-1];
   qsa('#pex-dataview svg').forEach(function(svg){
     svg.classList.toggle('dim',!!mode);
     svg.querySelectorAll('rect.bseg').forEach(function(r){
-      const ok=!!mode&&r.dataset.col!==DONE_COL&&(mode!=='last'||r.dataset.rel===last);
+      const ok=!!mode&&r.dataset.done!=='1'&&(mode!=='last'||r.dataset.rel===last);
       r.classList.toggle('lift',ok);});
     zoomLast(svg,mode==='last');});
   helpCard(!!mode);
```

### `frontend/src/features.ts`

```diff
diff --git a/frontend/src/features.ts b/frontend/src/features.ts
index 0d3c780..990a8f1 100644
--- a/frontend/src/features.ts
+++ b/frontend/src/features.ts
@@ -16,6 +16,18 @@ export interface Feature {
   what: string          // what the surface will show
   needs: string         // the backend contract it waits on
   state: FeatureState
+  /**
+   * UX-12 — whether this surface has been exercised against a live backend.
+   *
+   * "Built" and "has spoken to a server" were one claim and should be two.
+   * The three AOP surfaces are written and tested against a committed shape
+   * fixture; none of them has run against a live route. Saying `built` of
+   * them without this field would say more than anybody has checked.
+   *
+   * Absent means the question does not arise: the surface needs no contract,
+   * or the contract is the one the rest of the application already uses.
+   */
+  contractVerified?: boolean
 }
 
 export const FEATURES = {
@@ -61,16 +73,16 @@ export const FEATURES = {
                         needs: 'the AOP routes of the backend contract — GET /aop/{id}/preview, POST /aop/evaluate, '
                           + 'GET /aop/{id}, GET /aops. The screens are built against that contract and render a '
                           + 'committed shape fixture; nothing in them has been run against a live backend yet',
-                        state: 'shell' },
+                        state: 'shell', contractVerified: false },
   aopLevelPlacement:  { item: 'A-01', what: 'Drag-and-drop placement of key events on the biological-level ladder',
                         needs: 'PUT /aop/{id}/levels, which must return the record with level_origin set to '
                           + "'user' for the placements it accepted. The drag, the keyboard path and the PUT body "
                           + 'are built and tested; persistence is unverified until the route exists',
-                        state: 'shell' },
+                        state: 'shell', contractVerified: false },
   aopOverallAssessment: { item: 'A-01 / A-03', what: 'AOP-level assessment: essentiality, weight of evidence, roll-ups and exports',
                         needs: 'POST /aop/{id}/assess, the aop_topic_results registry and the essentiality block, '
                           + 'plus GET /aop/{id}/report and /aop/{id}/aopwiki.zip for the export menu',
-                        state: 'shell' },
+                        state: 'shell', contractVerified: false },
   evidenceConfidence: { item: 'V-03', what: 'Independence-adjusted evidence confidence',
                         needs: 'settled: the count-derived band is withdrawn and the distinct-source count is reported with a reasoned characterisation of the evidence base',
                         state: 'built' },
```

### `frontend/src/components/UnderConstruction.tsx`

```diff
diff --git a/frontend/src/components/UnderConstruction.tsx b/frontend/src/components/UnderConstruction.tsx
index a09b5e4..81975e4 100644
--- a/frontend/src/components/UnderConstruction.tsx
+++ b/frontend/src/components/UnderConstruction.tsx
@@ -1,11 +1,60 @@
 import { FEATURES, type FeatureKey, type FeatureState } from '../features'
 
+/**
+ * UX-12 — "this run produced none of these" is not "this is not built".
+ *
+ * The four call sites that used `UnderConstruction` were all on `built`
+ * features: a run with no degradations, no PRISMA coverage line, no run
+ * fingerprint, no study records. Each told the reader that a working surface
+ * was unimplemented and named a roadmap item that had already shipped. An
+ * empty result and an absent feature are different facts about the run, and
+ * conflating them makes the build-status card unreadable: it is the thing
+ * that is supposed to answer "what is still a stub?".
+ *
+ * So: `EmptyState` says the run produced nothing here. `UnderConstruction`
+ * says the surface does not exist yet, and takes a `FeatureKey` whose state
+ * is not `built`.
+ */
+export function EmptyState({ what, why, compact = false }: {
+  /** What would have been shown, as a noun phrase. */
+  what: string
+  /** Why there is none, in the run's terms rather than the code's. */
+  why: string
+  compact?: boolean
+}) {
+  if (compact) {
+    return (
+      <span
+        title={why}
+        style={{
+          fontSize: 11, color: '#3f464c', background: '#f6f7f4',
+          border: '1px solid #e4e5e0', borderRadius: 5, padding: '1px 6px',
+          whiteSpace: 'nowrap',
+        }}
+      >
+        {what}: none
+      </span>
+    )
+  }
+  return (
+    <div style={{
+      border: '1px solid #e4e5e0', background: '#fcfcfb', borderRadius: 8,
+      padding: '0.75rem 0.9rem', fontSize: 12.5, color: '#3f464c', lineHeight: 1.55,
+    }}>
+      <strong style={{ display: 'block', marginBottom: 2 }}>{what}: none</strong>
+      <span style={{ color: '#6b7178' }}>{why}</span>
+    </div>
+  )
+}
+
 /**
  * FE-02 — the only way an unbuilt surface may render.
  *
  * Frontend roadmap rules 1, 2 and 5: a placeholder states what will be there and
  * what it waits on, never synthesises a value that could read as a result, and
  * is visible rather than hidden. Do not add sample data to this component.
+ *
+ * For a run that simply produced nothing, use `EmptyState` above.
  */
 export default function UnderConstruction({ feature, compact = false }: {
   feature: FeatureKey
```

### `frontend/src/components/RunConfiguration.tsx`

```diff
diff --git a/frontend/src/components/RunConfiguration.tsx b/frontend/src/components/RunConfiguration.tsx
index 5fa6f91..0782069 100644
--- a/frontend/src/components/RunConfiguration.tsx
+++ b/frontend/src/components/RunConfiguration.tsx
@@ -1,4 +1,4 @@
-import UnderConstruction from './UnderConstruction'
+import { EmptyState } from './UnderConstruction'
 
 /** Mirrors backend ``models.evaluation.RunFingerprint``. */
 export interface RunFingerprint {
@@ -23,7 +23,12 @@ export interface RunFingerprint {
  * for those runs, and inventing it would be worse than saying so.
  */
 export default function RunConfiguration({ fp }: { fp?: RunFingerprint | null }) {
-  if (!fp) return <UnderConstruction feature="runConfiguration" />
+  if (!fp) return (
+    <EmptyState
+      what="Run configuration"
+      why="This assessment was stored before the run captured its provider, models, caps and code version, so there is nothing to show for it."
+    />
+  )
   const row = (k: string, v?: string | number | null, title?: string) =>
     v == null || v === '' ? null : (
       <div key={k} style={{ display: 'flex', gap: 8, fontSize: 12, lineHeight: 1.7 }}>
```

### `frontend/src/components/StudyRecordTable.tsx`

```diff
diff --git a/frontend/src/components/StudyRecordTable.tsx b/frontend/src/components/StudyRecordTable.tsx
index 913ae4c..6b33f69 100644
--- a/frontend/src/components/StudyRecordTable.tsx
+++ b/frontend/src/components/StudyRecordTable.tsx
@@ -1,4 +1,4 @@
-import UnderConstruction from './UnderConstruction'
+import { EmptyState } from './UnderConstruction'
 import { paperUrl } from '../links'
 
 /** Mirrors backend ``models.evaluation.StudyEvidenceRecord`` (span fields omitted). */
@@ -100,7 +100,12 @@ export default function StudyRecordTable({
     _suffix?: string
   }>
 }) {
-  if (!records || records.length === 0) return <UnderConstruction feature="studyRecordTable" />
+  if (!records || records.length === 0) return (
+    <EmptyState
+      what="Study records"
+      why="No statement in this assessment carried a species, stressor, dose, time and incidence that could be read into a study row."
+    />
+  )
   const th: React.CSSProperties = {
     textAlign: 'left', padding: '5px 8px', background: '#3f464c', color: '#ffffff',
     fontWeight: 600, fontSize: 11.5, borderBottom: '1px solid #d7d9d3',
```

### `frontend/src/__tests__/links.test.ts`

```diff
diff --git a/frontend/src/__tests__/links.test.ts b/frontend/src/__tests__/links.test.ts
index 300cd1d..377041d 100644
--- a/frontend/src/__tests__/links.test.ts
+++ b/frontend/src/__tests__/links.test.ts
@@ -74,11 +74,20 @@ const SOURCES = import.meta.glob('../**/*.{ts,tsx}', {
   query: '?raw', import: 'default', eager: true,
 }) as Record<string, string>
 
-/** Paths relative to src/, with the test and fixture trees left out. */
+/**
+ * Paths relative to src/, with the test and fixture trees left out.
+ *
+ * A sibling test file comes back keyed `./name.test.ts` rather than
+ * `../__tests__/name.test.ts`, because the glob is written from inside this
+ * directory. The directory filter alone therefore missed it, and the first
+ * second test file added here turned this suite into a crash on `undefined`.
+ * Suffix and directory are both excluded, so neither form gets through.
+ */
 function sourceFiles(): string[] {
   return Object.keys(SOURCES)
     .map((k) => k.replace(/^\.\.\//, ''))
-    .filter((rel) => !rel.includes('__tests__/') && !rel.startsWith('fixtures/'))
+    .filter((rel) => !rel.includes('__tests__/') && !rel.startsWith('./')
+      && !rel.startsWith('fixtures/') && !/\.test\.tsx?$/.test(rel))
     .sort()
 }
```

## New files, quoted in full

### `frontend/src/design/tokens.ts`

```ts
/**
 * NV-01 — the colour tokens, in two namespaces that never share a hex.
 *
 * Before this module the same semantic had several definitions: the green
 * `#8cba6e` meant "completed" in a donut, "molecular" on the canvas, "all
 * fields present" in a card and "high" in a rating pill, and a fix applied to
 * one of them left the others as they were. A token layer is the only way a
 * palette claim stays true, which is why the colour literals are counted here
 * rather than tidied away.
 *
 * Two namespaces, deliberately far apart in CIELAB:
 *
 *  - DONUT — the part-to-whole rings of the AOP-Wiki explorer. Unchanged, so
 *    a reader returning to the explorer sees the chart they remember.
 *  - BAR — the ordinal ramp for the release bars and for the OECD status of
 *    an AOP on the canvas. Violet, monotone in luminance, each step at or
 *    above 3:1 against the white panel.
 *
 * The distance between them is the point. A bar and a ring sitting on the
 * same screen say different kinds of thing — a count over time and a share of
 * a whole — and a reader who sees the same green in both reads a connection
 * that is not there.
 *
 * What is NOT in here: the rating ramp (VZ-05) and the alevel/klevel bar
 * series. The second is owner decision OD-01 B — the assessment-level bars
 * keep their donut colours, because those bars and the donut above them are
 * the same categories counted the same way, and separating them would break a
 * correspondence the reader uses.
 *
 * `design/__tests__/tokens.test.ts` asserts every property claimed above.
 */

/** Part-to-whole rings. Unchanged from the explorer's original palette. */
export const DONUT = {
  /** Completed, fully described, fully assessed. */
  done: '#8cba6e',
  /** Partly reported. */
  partial: '#f0cf6a',
  /** Nothing reported. */
  absent: '#eebcaa',
  /** Nothing declared, so nothing could be reported. */
  undeclared: '#c9ccc6',
} as const

/**
 * The ordinal ramp. `neutral` is outside the order: it is the category that
 * states no position ("Not specified"), and giving it a rung would rank an
 * absence. r1 to r4 descend in luminance as the thing they count advances.
 */
export const BAR = {
  neutral: '#7a8087',
  r1: '#9c85ca',
  r2: '#7f67b5',
  r3: '#624c9a',
  r4: '#463575',
} as const

export type DonutToken = keyof typeof DONUT
export type BarToken = keyof typeof BAR

export const DONUT_HEXES = Object.values(DONUT) as string[]
export const BAR_HEXES = Object.values(BAR) as string[]
/** The rungs, weakest first. `neutral` is not one of them. */
export const BAR_RAMP: string[] = [BAR.r1, BAR.r2, BAR.r3, BAR.r4]

/**
 * OECD status to a bar token — NV-02 for the status release bars and NV-06
 * for the canvas, from one definition rather than two that drift.
 *
 * Both spellings of the unspecified category are listed because the data
 * carries both: the release census says "Not Specified" and the AOP nodes say
 * "Not specified", and a lookup that misses returns a colour nobody chose.
 *
 * "ESCA Approved" appears in the release census and in no node, so the canvas
 * never asks for it. It holds r3 anyway, so that the day a node carries it the
 * bars and the canvas already agree.
 */
export const STATUS_BAR: Record<string, string> = {
  'Not specified': BAR.neutral,
  'Not Specified': BAR.neutral,
  'Under Development': BAR.r1,
  'Under Review': BAR.r2,
  'ESCA Approved': BAR.r3,
  'WPHA/WNT Endorsed': BAR.r4,
}

/**
 * The bar colour for a series, by name, with the series' own colour ignored.
 *
 * NV-02: the release JSON carries a `col` per series, which is a second
 * palette shipped as data. A series this map does not know keeps nothing from
 * it and falls back to the neutral, which is visibly wrong rather than
 * quietly wrong.
 */
export function barColour(seriesName: string): string {
  return STATUS_BAR[seriesName] || BAR.neutral
}

/** True when a hex belongs to the bar namespace. */
export function isBarHex(hex: string): boolean {
  return BAR_HEXES.includes(hex.toLowerCase())
}

/** True when a hex belongs to the donut namespace. */
export function isDonutHex(hex: string): boolean {
  return DONUT_HEXES.includes(hex.toLowerCase())
}

/**
 * The separator drawn between two stacked bar segments (NV-02).
 *
 * One device, named once: a 1 px white rule, so two adjacent rungs of a ramp
 * that differ only in luminance still read as two segments.
 */
export const BAR_SEGMENT_SEPARATOR = { colour: '#ffffff', width: 1 } as const

/** The page the bar tokens are measured against. */
export const PAGE_BACKGROUND = '#ffffff'

/**
 * The pathway diagram's edges (NU-07).
 *
 * A third namespace, because this surface answers a different question from
 * both of the others: not how much of something there is, but what kind of
 * claim an arrow makes. It is listed here so the hexes are counted with the
 * rest and measured by the same test.
 *
 * `withinLevel` replaces `#9aa0a6`, which sits at 2.6:1 against the panel and
 * is below the 3:1 floor WCAG 2.2 sets for a non-text graphic. An edge the
 * reader cannot see is not a diagram.
 *
 * Colour here carries the level relation and nothing else. Adjacency is
 * carried by the dash pattern, and the two are deliberately separate: an edge
 * that is dashed because it crosses levels and an edge that is dashed because
 * it is non-adjacent are indistinguishable, and one of those is a claim about
 * evidence.
 */
export const PATHWAY = {
  /** Upstream and downstream sit in the same lane. */
  withinLevel: '#6b7178',
  /** The edge spans lanes. The geometry says so too; this reinforces it. */
  crossesLevels: '#8a6d1b',
} as const

export const PATHWAY_HEXES = Object.values(PATHWAY) as string[]

/** The panel the pathway is drawn on, which its edges are measured against. */
export const PATHWAY_BACKGROUND = '#fcfcfb'
```

### `frontend/src/design/colour.ts`

```ts
/**
 * Colour arithmetic, so a palette claim is a test and not an opinion.
 *
 * Everything here is pure and takes `#rrggbb`. It exists because the three
 * properties the token module promises — a contrast floor against the page, a
 * perceptual distance between two namespaces, and a monotone ramp — are
 * numbers, and a number nobody computes drifts the first time a hex is nudged.
 *
 * The dichromat simulation is Viénot, Brettel & Mollon (1999): the LMS
 * reduction used by most palette checkers. It is one model among several and
 * it is named here rather than left implicit, because a ΔE measured under a
 * different model is a different number.
 */

export type Hex = string

function channels(hex: Hex): [number, number, number] {
  const h = hex.replace('#', '')
  if (!/^[0-9a-fA-F]{6}$/.test(h)) throw new Error(`not a #rrggbb colour: ${hex}`)
  return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16) / 255) as [number, number, number]
}

/** sRGB transfer function, inverted: gamma-encoded channel to linear light. */
function toLinear(c: number): number {
  return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
}

function linearRgb(hex: Hex): [number, number, number] {
  const [r, g, b] = channels(hex)
  return [toLinear(r), toLinear(g), toLinear(b)]
}

/** WCAG relative luminance. */
export function relativeLuminance(hex: Hex): number {
  const [r, g, b] = linearRgb(hex)
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}

/** WCAG contrast ratio, 1 to 21. Order of the two arguments does not matter. */
export function contrastRatio(a: Hex, b: Hex): number {
  const la = relativeLuminance(a)
  const lb = relativeLuminance(b)
  const hi = Math.max(la, lb)
  const lo = Math.min(la, lb)
  return (hi + 0.05) / (lo + 0.05)
}

const RGB_TO_XYZ = [
  [0.4124564, 0.3575761, 0.1804375],
  [0.2126729, 0.7151522, 0.0721750],
  [0.0193339, 0.1191920, 0.9503041],
]
const D65: [number, number, number] = [0.95047, 1.0, 1.08883]

function matmul(m: number[][], v: number[]): [number, number, number] {
  return [
    m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2],
    m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2],
    m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2],
  ]
}

/** CIELAB of a linear-light sRGB triple, D65. */
function labOfLinear(rgb: [number, number, number]): [number, number, number] {
  const xyz = matmul(RGB_TO_XYZ, rgb)
  const f = xyz.map((c, i) => {
    const t = c / D65[i]
    return t > (6 / 29) ** 3 ? Math.cbrt(t) : t / (3 * (6 / 29) ** 2) + 4 / 29
  })
  return [116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])]
}

export function lab(hex: Hex): [number, number, number] {
  return labOfLinear(linearRgb(hex))
}

/** CIE76 colour difference. Roughly: below 2.3 is a just-noticeable step. */
export function deltaE76(a: Hex, b: Hex): number {
  const [l1, a1, b1] = lab(a)
  const [l2, a2, b2] = lab(b)
  return Math.hypot(l1 - l2, a1 - a2, b1 - b2)
}

export type Vision = 'normal' | 'protan' | 'deutan' | 'tritan'

const RGB_TO_LMS = [
  [17.8824, 43.5161, 4.11935],
  [3.45565, 27.1554, 3.86714],
  [0.0299566, 0.184309, 1.46709],
]
// Inverse of the above, written out so the module needs no linear algebra.
const LMS_TO_RGB = [
  [0.080944448, -0.130504409, 0.116721066],
  [-0.010248534, 0.054019327, -0.113614708],
  [-0.000365297, -0.004121615, 0.693511405],
]
const REDUCE: Record<Exclude<Vision, 'normal'>, number[][]> = {
  protan: [[0, 2.02344, -2.52581], [0, 1, 0], [0, 0, 1]],
  deutan: [[1, 0, 0], [0.494207, 0, 1.24827], [0, 0, 1]],
  tritan: [[1, 0, 0], [0, 1, 0], [-0.395913, 0.801109, 0]],
}

/** CIELAB of a colour as a dichromat sees it (Viénot et al. 1999). */
export function labUnder(hex: Hex, vision: Vision): [number, number, number] {
  if (vision === 'normal') return lab(hex)
  const scaled = linearRgb(hex).map((c) => c * 255) as [number, number, number]
  const lms = matmul(RGB_TO_LMS, scaled)
  const reduced = matmul(REDUCE[vision], lms)
  const back = matmul(LMS_TO_RGB, reduced).map((c) => Math.min(1, Math.max(0, c / 255)))
  return labOfLinear(back as [number, number, number])
}

/** CIE76 difference between two colours as a given vision type sees them. */
export function deltaE76Under(a: Hex, b: Hex, vision: Vision): number {
  const [l1, a1, b1] = labUnder(a, vision)
  const [l2, a2, b2] = labUnder(b, vision)
  return Math.hypot(l1 - l2, a1 - a2, b1 - b2)
}
```

### `frontend/src/components/useDialog.ts`

```ts
/**
 * UX-08 — one dialog behaviour, used by every overlay.
 *
 * The finding: `AboutPanel` and `AdminEditModal` declared `role="dialog"` and
 * `aria-modal="true"` with no focus trap, no initial focus and no focus
 * return, `PlatformPanel` declared neither, and both export dropdowns closed
 * on `onMouseLeave` alone. A keyboard user could not close any of them, and a
 * touch user could not close the dropdowns at all.
 *
 * `aria-modal="true"` is a promise to assistive technology that the rest of
 * the page is inert. This hook is what makes the promise true:
 *
 *  - focus moves into the overlay when it opens;
 *  - Tab and Shift+Tab cycle inside it and never reach the page behind;
 *  - focus returns to whatever opened it when it closes;
 *  - Escape asks to dismiss, and the caller decides whether that closes.
 *
 * WCAG 2.2: 2.1.2 No Keyboard Trap (the cycle has an exit, Escape), 2.4.3
 * Focus Order, 2.4.11 Focus Not Obscured, 4.1.2 Name, Role, Value.
 */
import { useCallback, useEffect, useRef } from 'react'

const FOCUSABLE = [
  'a[href]',
  'button:not([disabled])',
  'input:not([disabled]):not([type="hidden"])',
  'select:not([disabled])',
  'textarea:not([disabled])',
  '[tabindex]:not([tabindex="-1"])',
].join(',')

/**
 * The controls inside `root`, in tab order.
 *
 * Visibility is judged by attributes rather than by layout: jsdom reports no
 * layout at all, and a trap that only works in a browser is a trap nobody
 * tests.
 */
export function focusableWithin(root: HTMLElement): HTMLElement[] {
  return Array.from(root.querySelectorAll<HTMLElement>(FOCUSABLE))
    .filter((el) => !el.hasAttribute('hidden')
      && el.getAttribute('aria-hidden') !== 'true'
      && !el.closest('[hidden]'))
}

export interface DialogHandle<T extends HTMLElement> {
  /** Attach to the overlay element that carries `role="dialog"`. */
  ref: React.RefObject<T>
  /** Attach to the same element. Handles Escape and the Tab cycle. */
  onKeyDown: (e: React.KeyboardEvent) => void
  /** Move focus to the first control inside, or to the overlay itself. */
  focusFirst: () => void
}

export function useDialog<T extends HTMLElement>({ onDismiss, active = true }: {
  /** Escape was pressed. The caller decides what that means. */
  onDismiss: () => void
  /** False while the overlay is not shown, so nothing is trapped. */
  active?: boolean
}): DialogHandle<T> {
  const ref = useRef<T>(null)
  const opener = useRef<Element | null>(null)
  // Held in a ref so the effect below does not re-run, and re-focus the
  // overlay, every time the caller re-renders with a new closure.
  const dismiss = useRef(onDismiss)
  dismiss.current = onDismiss

  const focusFirst = useCallback(() => {
    const root = ref.current
    if (!root) return
    const first = focusableWithin(root)[0]
    if (first) first.focus()
    else {
      // An overlay with nothing to focus still takes focus itself, so the
      // reading position moves into it and Escape reaches this handler.
      root.setAttribute('tabindex', '-1')
      root.focus()
    }
  }, [])

  useEffect(() => {
    if (!active) return
    opener.current = document.activeElement
    focusFirst()
    const pullBack = (e: FocusEvent) => {
      const root = ref.current
      if (!root) return
      const target = e.target as Node | null
      if (target && !root.contains(target)) focusFirst()
    }
    // Focus can enter the page behind by means other than Tab — a click, a
    // browser control, a script. The cycle below handles the keyboard; this
    // handles the rest.
    document.addEventListener('focusin', pullBack)
    return () => {
      document.removeEventListener('focusin', pullBack)
      const back = opener.current
      if (back instanceof HTMLElement && document.contains(back)) back.focus()
    }
  }, [active, focusFirst])

  const onKeyDown = useCallback((e: React.KeyboardEvent) => {
    if (e.key === 'Escape') {
      e.stopPropagation()
      dismiss.current()
      return
    }
    if (e.key !== 'Tab') return
    const root = ref.current
    if (!root) return
    const items = focusableWithin(root)
    if (items.length === 0) { e.preventDefault(); return }
    const first = items[0]
    const last = items[items.length - 1]
    const here = document.activeElement
    if (e.shiftKey && (here === first || !root.contains(here))) {
      e.preventDefault()
      last.focus()
    } else if (!e.shiftKey && (here === last || !root.contains(here))) {
      e.preventDefault()
      first.focus()
    }
  }, [])

  return { ref, onKeyDown, focusFirst }
}

/**
 * The dropdown half of UX-08: a menu closes on Escape, on an outside click
 * and when focus leaves it, with no pointer event required.
 *
 * Returned rather than applied, so a trigger keeps its own `aria-haspopup`
 * and `aria-expanded` where a reader can see them in the markup.
 */
export function useMenuDismiss(open: boolean, close: () => void, ids: {
  menu: React.RefObject<HTMLElement>
  trigger: React.RefObject<HTMLElement>
}) {
  const shut = useRef(close)
  shut.current = close
  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        shut.current()
        ids.trigger.current?.focus()
      }
    }
    const outside = (e: Event) => {
      const t = e.target as Node | null
      if (!t) return
      if (ids.menu.current?.contains(t) || ids.trigger.current?.contains(t)) return
      shut.current()
    }
    document.addEventListener('keydown', onKey)
    document.addEventListener('mousedown', outside)
    document.addEventListener('focusin', outside)
    return () => {
      document.removeEventListener('keydown', onKey)
      document.removeEventListener('mousedown', outside)
      document.removeEventListener('focusin', outside)
    }
  }, [open, ids.menu, ids.trigger])
}
```

### `frontend/src/components/SidePanel.tsx`

```tsx
/**
 * NU-02 — the one side panel.
 *
 * Every screen that edits one record out of a list had invented its own way
 * of showing the form: an inline row that pushed the table apart, a centred
 * modal, a section that appeared below the fold. A drawer is the shape that
 * fits the task — the list stays on screen and keeps its scroll position, the
 * record being edited is beside it, and the thing has an address.
 *
 * What this component is responsible for, so no caller has to be:
 *
 *  - a portal, so the panel is never clipped by a scrolling ancestor;
 *  - `role="dialog"` with `aria-modal` and a name taken from its heading;
 *  - focus into the panel on open, a Tab cycle that stays inside it, focus
 *    back to the opener on close (UX-08, through `useDialog`);
 *  - Escape closes a clean panel and prompts on a dirty one;
 *  - 480 px wide, the full width below 640 px;
 *  - no slide when the reader asked for no motion;
 *  - a footer that stays visible while the body scrolls.
 *
 * The heading is written by the caller and is a statement of what the panel
 * shows, never a verdict about it.
 */
import { useEffect, useId, useRef, useState, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { useDialog } from './useDialog'

const INK = '#1f2328'
const MUTED = '#6b7178'
const LINE = '#e4e5e0'

/** 480 px, or the whole viewport on a narrow screen. One CSS expression. */
export const SIDE_PANEL_WIDTH = 'min(480px, 100vw)'

function prefersReducedMotion(): boolean {
  if (typeof window === 'undefined' || !window.matchMedia) return false
  try { return window.matchMedia('(prefers-reduced-motion: reduce)').matches } catch { return false }
}

export interface SidePanelProps {
  /** What the panel shows, as a statement. Becomes its accessible name. */
  title: string
  /** One line of context under the title. */
  subtitle?: string
  /** Asked to close: Escape on a clean panel, the close button, the backdrop. */
  onClose: () => void
  /** Unsaved edits. Escape and the backdrop prompt instead of closing. */
  dirty?: boolean
  /** What is lost, in the caller's own words. */
  discardWarning?: string
  /** Sticky at the bottom: the save and cancel controls belong here. */
  footer?: ReactNode
  /** Refuse backdrop dismissal entirely, as the admin edit dialog does. */
  dismissOnBackdrop?: boolean
  children: ReactNode
}

export default function SidePanel({
  title, subtitle, onClose, dirty = false, discardWarning,
  footer, dismissOnBackdrop = true, children,
}: SidePanelProps) {
  const headingId = useId()
  const [confirming, setConfirming] = useState(false)
  const keepEditingRef = useRef<HTMLButtonElement>(null)

  const requestClose = () => {
    if (dirty) setConfirming(true)
    else onClose()
  }

  const dialog = useDialog<HTMLDivElement>({ onDismiss: requestClose })

  // The prompt is inside the panel, so the Tab cycle already contains it. It
  // takes focus itself so Escape and Enter land on the decision, not on
  // whatever the reader was typing.
  useEffect(() => { if (confirming) keepEditingRef.current?.focus() }, [confirming])

  const motion = prefersReducedMotion() ? 'none' : 'transform 160ms ease-out'

  return createPortal(
    <div
      style={{
        position: 'fixed', inset: 0, zIndex: 2300, display: 'flex',
        justifyContent: 'flex-end', background: 'rgba(31,35,40,0.45)',
      }}
      onMouseDown={(e) => {
        if (!dismissOnBackdrop) return
        if (e.target === e.currentTarget) requestClose()
      }}
    >
      <div
        ref={dialog.ref}
        role="dialog"
        aria-modal="true"
        aria-labelledby={headingId}
        data-testid="side-panel"
        onKeyDown={dialog.onKeyDown}
        style={{
          width: SIDE_PANEL_WIDTH, maxWidth: '100vw', height: '100%',
          background: 'white', color: INK, display: 'flex', flexDirection: 'column',
          boxShadow: '-18px 0 48px rgba(31,35,40,0.28)', transition: motion,
        }}
      >
        <header style={{
          padding: '18px 20px 14px', borderBottom: `1px solid ${LINE}`,
          display: 'flex', alignItems: 'flex-start', gap: 12,
        }}>
          <div style={{ flex: 1, minWidth: 0 }}>
            <h2 id={headingId} style={{ fontSize: 16, margin: 0, lineHeight: 1.35 }}>{title}</h2>
            {subtitle && (
              <p style={{ fontSize: 12.5, color: MUTED, margin: '5px 0 0', lineHeight: 1.55 }}>
                {subtitle}
              </p>
            )}
          </div>
          <button
            type="button"
            onClick={requestClose}
            aria-label={`Close the panel: ${title}`}
            style={{
              // 2.5.8 Target Size: 24 CSS px is the floor, this is 32.
              width: 32, height: 32, borderRadius: 8, border: `1px solid ${LINE}`,
              background: 'white', color: '#3f464c', cursor: 'pointer', fontSize: 15,
              lineHeight: 1, flex: '0 0 auto',
            }}
          >
            <span aria-hidden="true">×</span>
          </button>
        </header>

        <div style={{ flex: 1, minHeight: 0, overflowY: 'auto', padding: '16px 20px' }}>
          {children}
        </div>

        {confirming && (
          <div
            role="alertdialog"
            aria-label="Unsaved changes"
            style={{
              margin: '0 16px 12px', padding: '12px 14px', borderRadius: 10,
              background: '#fbeec2', border: '1px solid #f0cf6a', color: '#5b4a0f',
            }}
          >
            <p style={{ margin: '0 0 10px', fontSize: 12.5, lineHeight: 1.55 }}>
              {discardWarning || 'This panel has changes that have not been saved.'}
            </p>
            <div style={{ display: 'flex', gap: 8 }}>
              <button
                type="button"
                ref={keepEditingRef}
                onClick={() => setConfirming(false)}
                style={{
                  fontSize: 12.5, padding: '6px 12px', borderRadius: 7,
                  border: '1px solid #c9ccc6', background: 'white', color: '#3f464c',
                  cursor: 'pointer', minHeight: 24,
                }}
              >
                Keep editing
              </button>
              <button
                type="button"
                onClick={() => { setConfirming(false); onClose() }}
                style={{
                  fontSize: 12.5, padding: '6px 12px', borderRadius: 7,
                  border: '1px solid #8d3621', background: '#8d3621', color: 'white',
                  cursor: 'pointer', fontWeight: 600, minHeight: 24,
                }}
              >
                Discard changes
              </button>
            </div>
          </div>
        )}

        {footer && (
          <footer style={{
            position: 'sticky', bottom: 0, background: 'white',
            borderTop: `1px solid ${LINE}`, padding: '12px 20px',
            display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap',
          }}>
            {footer}
          </footer>
        )}
      </div>
    </div>,
    document.body,
  )
}

/**
 * A labelled control.
 *
 * `htmlFor` and the control's `id` are generated together here, because the
 * audit's count was 74 of 75 form controls with no accessible name: every
 * place that pairs them by hand is a place one of them is missing.
 */
export function Field({ label, hint, children }: {
  label: string
  hint?: string
  children: (id: string) => ReactNode
}) {
  const id = useId()
  const hintId = `${id}-hint`
  return (
    <div style={{ marginBottom: 14 }}>
      <label htmlFor={id} style={{
        display: 'block', fontSize: 12, fontWeight: 600, color: '#3f464c',
        marginBottom: 5,
      }}>{label}</label>
      {children(id)}
      {hint && (
        <div id={hintId} style={{ fontSize: 11.5, color: MUTED, marginTop: 5, lineHeight: 1.5 }}>
          {hint}
        </div>
      )}
    </div>
  )
}
```

### `frontend/src/components/UserEditDrawer.tsx`

```tsx
/**
 * NU-04 and NS-10 — editing one account, in a drawer, under a stated
 * authorisation contract.
 *
 * What it replaces: an inline row that opened inside the users table, pushing
 * the rows apart, holding its state in the table's `editing` variable, and
 * reachable only by finding the person again and pressing Edit. It had no
 * address, so an administrator could not send a colleague to the account they
 * were discussing.
 *
 * ── The contract with the server (NS-10) ─────────────────────────────────
 *
 * This component is written against the Phase 2 policy table, which classes
 * every `/admin/...` route as the `admin` tier. It does not re-derive the
 * rule: a drawer that decides for itself who may edit an account is a second
 * copy of the policy, and the copy is the one that goes stale.
 *
 *   GET    /api/admin/users/{id}   admin tier. The record this drawer shows.
 *                                  Carries an `ETag`; the version travels in
 *                                  the header, not in the body, so a client
 *                                  that forgets it sends no `If-Match` and is
 *                                  refused rather than winning a race.
 *   PATCH  /api/admin/users/{id}   admin tier. Only the fields that changed.
 *                                  `If-Match` carries the ETag from the GET.
 *                                  409 when the record moved underneath.
 *   DELETE /api/admin/users/{id}   admin tier. Behind a typed confirmation.
 *   GET    /api/admin/audit        admin tier, filtered by `user_id`.
 *
 * Three refusals, three different screens, because they are three different
 * situations: 403 means this account may not administer users at all, 404
 * means there is no such account (Phase 2 answers 404 rather than 403 on a
 * route that names a resource, so a refusal confirms no identifier), and 409
 * means somebody else saved first and the drawer must be re-read before it
 * can be saved.
 *
 * ── What is never drawn ──────────────────────────────────────────────────
 *
 * No secret. Not the password, not its hash, not an API key, not a session
 * token, not a reset link. The API key appears as "saved" or "—" and nothing
 * else, and `assertNoSecret` below fails loudly in development if a field
 * that looks like a credential ever arrives with a value in it.
 */
import axios from 'axios'
import { useCallback, useEffect, useRef, useState } from 'react'
import { apiError } from '../session'
import SidePanel, { Field } from './SidePanel'

const MUTED = '#6b7178'
const LINE = '#e4e5e0'

const btn: React.CSSProperties = {
  fontSize: 12.5, padding: '6px 12px', borderRadius: 7, border: '1px solid #c9ccc6',
  background: 'white', color: '#3f464c', cursor: 'pointer', minHeight: 24,
}
const primaryBtn: React.CSSProperties = {
  ...btn, background: '#3f464c', color: 'white', borderColor: '#3f464c', fontWeight: 600,
}
const dangerBtn: React.CSSProperties = {
  ...btn, color: '#8d3621', borderColor: '#f3cdbd',
}
const field: React.CSSProperties = {
  fontSize: 13, padding: '8px 10px', borderRadius: 8, border: '1px solid #c9ccc6',
  boxSizing: 'border-box', background: 'white', width: '100%',
}

/** The account record, as the admin route returns it. */
export interface AdminUserRecord {
  id: string
  name: string
  email: string
  affiliation?: string
  /** Phase 2 roles. `pending` and `rejected` are states, not lesser roles. */
  role: 'pending' | 'rejected' | 'user' | 'admin'
  status?: string
  disabled?: boolean
  must_change_password?: boolean
  has_saved_api_key?: boolean
  orcid_id?: string | null
  created_at?: string
  memberships?: { project_id: string; name: string; rights: string }[]
}

export interface AuditRow {
  at?: string
  actor_name?: string
  action?: string
  field?: string
  before?: string
  after?: string
}

/** Field names that must never arrive with a value in them. */
const SECRET_LIKE = /(password|secret|token|api_key|apikey|hash|salt)/i

/**
 * Shout in development if the server ever hands this drawer a credential.
 *
 * `must_change_password` and `has_saved_api_key` are booleans about a
 * credential rather than the credential, so they are allowed by name.
 */
export function secretFieldsIn(record: Record<string, unknown>): string[] {
  const allowed = new Set(['must_change_password', 'has_saved_api_key'])
  return Object.entries(record)
    .filter(([k, v]) => !allowed.has(k) && SECRET_LIKE.test(k)
      && v !== null && v !== undefined && v !== false && v !== '')
    .map(([k]) => k)
}

export interface UserEditDrawerProps {
  userId: string
  /** The signed-in administrator, so self-edits can be labelled. */
  meId?: string
  /** Close the drawer. The caller also drops the route parameter. */
  onClose: () => void
  /** A save landed; the list behind the drawer should re-read itself. */
  onSaved: () => void
  /** The account was excluded. */
  onRemoved?: () => void
}

export default function UserEditDrawer({
  userId, meId, onClose, onSaved, onRemoved,
}: UserEditDrawerProps) {
  const [record, setRecord] = useState<AdminUserRecord | null>(null)
  const [etag, setEtag] = useState<string>('')
  const [audit, setAudit] = useState<AuditRow[]>([])
  const [loadError, setLoadError] = useState<{ status?: number; message: string } | null>(null)
  const [saveError, setSaveError] = useState<string>('')
  const [stale, setStale] = useState(false)
  const [busy, setBusy] = useState(false)

  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [affiliation, setAffiliation] = useState('')
  const [password, setPassword] = useState('')
  const [showPw, setShowPw] = useState(false)
  const [armPassword, setArmPassword] = useState(false)
  const loaded = useRef(false)

  const applyRecord = useCallback((u: AdminUserRecord, tag: string) => {
    setRecord(u)
    setEtag(tag)
    setName(u.name || '')
    setEmail(u.email || '')
    setAffiliation(u.affiliation || '')
    setPassword('')
    setArmPassword(false)
    setStale(false)
  }, [])

  const load = useCallback(async () => {
    setLoadError(null)
    try {
      const r = await axios.get(`/api/admin/users/${encodeURIComponent(userId)}`)
      const tag = String(r.headers?.etag || r.headers?.ETag || '')
      applyRecord(r.data, tag)
      loaded.current = true
      if (import.meta.env?.DEV) {
        const leaked = secretFieldsIn(r.data || {})
        if (leaked.length) console.error('NS-10: credential field in the admin user record:', leaked)
      }
    } catch (e) {
      const status = (e as { response?: { status?: number } })?.response?.status
      setLoadError({ status, message: apiError(e, 'The account could not be read.') })
    }
    try {
      const a = await axios.get('/api/admin/audit', { params: { user_id: userId, limit: 20 } })
      setAudit(Array.isArray(a.data) ? a.data : (a.data?.rows || []))
    } catch {
      // The trail is context, not the record. A console that refuses to open
      // an account because its history did not load helps nobody.
      setAudit([])
    }
  }, [userId, applyRecord])

  useEffect(() => { void load() }, [load])

  const changed: Record<string, string> = {}
  if (record) {
    if (name.trim() !== record.name) changed.name = name.trim()
    if (email.trim().toLowerCase() !== (record.email || '').toLowerCase()) changed.email = email.trim()
    if (affiliation.trim() !== (record.affiliation || '')) changed.affiliation = affiliation.trim()
  }
  const willSetPassword = armPassword && password.length > 0
  const dirty = Object.keys(changed).length > 0 || password.length > 0
  const nothingToDo = Object.keys(changed).length === 0 && !willSetPassword

  const patch = async (payload: Record<string, unknown>) => {
    setBusy(true)
    setSaveError('')
    try {
      await axios.patch(`/api/admin/users/${encodeURIComponent(userId)}`, payload, {
        headers: etag ? { 'If-Match': etag } : undefined,
      })
      await load()
      onSaved()
    } catch (e) {
      const status = (e as { response?: { status?: number } })?.response?.status
      if (status === 409) {
        setStale(true)
        setSaveError(apiError(e, 'This account changed while the panel was open.'))
      } else {
        setSaveError(apiError(e, 'The change was not saved.'))
      }
    } finally {
      setBusy(false)
    }
  }

  const save = () => {
    const payload: Record<string, unknown> = { ...changed }
    if (willSetPassword) payload.password = password
    void patch(payload)
  }

  const isSelf = !!meId && meId === userId

  if (loadError) {
    return (
      <SidePanel title="This account could not be opened" onClose={onClose}>
        <div role="alert" style={{
          padding: '10px 12px', borderRadius: 8, background: '#f3d0c3',
          border: '1px solid #e8b89a', color: '#8d3621', fontSize: 13, lineHeight: 1.55,
        }}>
          {loadError.status === 403
            ? 'This account may not administer users. Administration of accounts is '
              + 'restricted to administrators of the installation.'
            : loadError.status === 404
              ? 'There is no account with that identifier, or it is not visible to you. '
                + 'The server answers the same way in both cases.'
              : loadError.message}
        </div>
        <div style={{ marginTop: 14 }}>
          <button style={btn} onClick={onClose}>Close</button>
        </div>
      </SidePanel>
    )
  }

  if (!record) {
    return (
      <SidePanel title="Opening the account" onClose={onClose}>
        <p style={{ fontSize: 13, color: MUTED }}>Reading the record…</p>
      </SidePanel>
    )
  }

  const pending = record.role === 'pending' || record.role === 'rejected'

  return (
    <SidePanel
      title={`Account of ${record.name || record.email}`}
      subtitle="Name, address, affiliation, access and the record of what was changed"
      dirty={dirty}
      discardWarning="This panel has edits that have not been saved."
      onClose={onClose}
      footer={(
        <>
          <button style={primaryBtn} disabled={busy || nothingToDo || stale} onClick={save}>
            {busy ? 'Saving…' : 'Save changes'}
          </button>
          <button style={btn} disabled={busy} onClick={onClose}>Cancel</button>
          {stale && (
            <button style={btn} disabled={busy} onClick={() => void load()}>
              Re-read the account
            </button>
          )}
          {nothingToDo && !stale && (
            <span style={{ fontSize: 12, color: MUTED }}>Nothing changed yet.</span>
          )}
        </>
      )}
    >
      {saveError && (
        <div role="alert" data-testid="save-error" style={{
          padding: '9px 12px', borderRadius: 8, marginBottom: 14, fontSize: 12.5,
          lineHeight: 1.55,
          background: stale ? '#fbeec2' : '#f3d0c3',
          border: `1px solid ${stale ? '#f0cf6a' : '#e8b89a'}`,
          color: stale ? '#5b4a0f' : '#8d3621',
        }}>
          {stale
            ? `${saveError} Nothing was written. Re-read the account to see what it says now, `
              + 'then make the change again.'
            : saveError}
        </div>
      )}

      {/* State of the account: a pending account is waiting for a decision,
          and that is the first thing an administrator opening it needs. */}
      <dl style={{
        margin: '0 0 18px', display: 'grid', gridTemplateColumns: 'auto 1fr',
        gap: '6px 14px', fontSize: 12.5, alignItems: 'baseline',
      }}>
        <dt style={{ color: MUTED }}>State</dt>
        <dd style={{ margin: 0 }} data-testid="account-state">
          {pending
            ? (record.role === 'pending'
              ? 'Waiting for approval. It holds no memberships and can reach nothing but its own status.'
              : 'Rejected. Its memberships and sessions were revoked.')
            : record.disabled ? 'Disabled' : 'Active'}
          {' · '}
          {record.role}
        </dd>
        <dt style={{ color: MUTED }}>ORCID iD</dt>
        <dd style={{ margin: 0 }} data-testid="orcid">
          {record.orcid_id
            ? (
              <a href={`https://orcid.org/${record.orcid_id}`} target="_blank" rel="noreferrer">
                {record.orcid_id}
              </a>
            )
            : <span style={{ color: MUTED }}>None recorded</span>}
        </dd>
        <dt style={{ color: MUTED }}>API key</dt>
        <dd style={{ margin: 0 }}>{record.has_saved_api_key ? 'Saved' : '—'}</dd>
        <dt style={{ color: MUTED }}>Projects</dt>
        <dd style={{ margin: 0 }}>
          {(record.memberships || []).length === 0
            ? <span style={{ color: MUTED }}>None</span>
            : (record.memberships || []).map((m) => (
              <div key={m.project_id}>{m.name} <span style={{ color: MUTED }}>· {m.rights}</span></div>
            ))}
        </dd>
      </dl>

      <Field label="Name">
        {(id) => (
          <input id={id} style={field} value={name} disabled={busy}
                 onChange={(e) => setName(e.target.value)} />
        )}
      </Field>
      <Field label="Email" hint="A misspelt address locks the person out of their own account.">
        {(id) => (
          <input id={id} style={field} value={email} disabled={busy} type="email"
                 onChange={(e) => setEmail(e.target.value)} />
        )}
      </Field>
      <Field label="Affiliation">
        {(id) => (
          <input id={id} style={field} value={affiliation} disabled={busy}
                 onChange={(e) => setAffiliation(e.target.value)} />
        )}
      </Field>

      <section style={{ marginTop: 18, paddingTop: 14, borderTop: `1px solid ${LINE}` }}>
        <h3 style={{ fontSize: 13, margin: '0 0 8px' }}>Set a new password</h3>
        <p style={{ fontSize: 11.5, color: MUTED, margin: '0 0 10px', lineHeight: 1.55 }}>
          {isSelf
            ? 'Changing your own password here does not sign you out.'
            : 'Signs them out everywhere and requires them to choose their own at next '
              + 'sign-in. A password an administrator typed is a credential two people know.'}
        </p>
        {!armPassword ? (
          <button style={dangerBtn} type="button" disabled={busy}
                  onClick={() => setArmPassword(true)}>
            Set a new password
          </button>
        ) : (
          <>
            <Field label="New password" hint="At least 10 characters.">
              {(id) => (
                <div style={{ display: 'flex', gap: 8 }}>
                  <input id={id} style={field} type={showPw ? 'text' : 'password'}
                         autoComplete="new-password" value={password} disabled={busy}
                         onChange={(e) => setPassword(e.target.value)} />
                  <button style={btn} type="button" onClick={() => setShowPw(!showPw)}>
                    {showPw ? 'Hide' : 'Show'}
                  </button>
                </div>
              )}
            </Field>
            <button style={btn} type="button" disabled={busy}
                    onClick={() => { setArmPassword(false); setPassword('') }}>
              Leave the password alone
            </button>
          </>
        )}
      </section>

      <section style={{ marginTop: 18, paddingTop: 14, borderTop: `1px solid ${LINE}` }}>
        <h3 style={{ fontSize: 13, margin: '0 0 8px' }}>Access</h3>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <ConfirmButton
            label={record.disabled ? 'Enable this account' : 'Disable this account'}
            consequence={record.disabled
              ? 'The account can sign in again. Its memberships are not restored by this.'
              : 'The account cannot sign in, its sessions end and its memberships are revoked. '
                + 'Enabling it again does not restore them.'}
            confirmLabel={record.disabled ? 'Yes, enable it' : 'Yes, disable it'}
            disabled={busy || isSelf}
            disabledReason={isSelf ? 'You cannot disable your own account' : undefined}
            onConfirm={() => void patch({ disabled: !record.disabled })}
          />
          <ConfirmButton
            label="Exclude this account"
            consequence={'The account is removed and its sessions end. Their review history '
              + 'on existing assessments is kept. This cannot be undone.'}
            confirmLabel="Yes, remove permanently"
            disabled={busy || isSelf}
            disabledReason={isSelf ? 'You cannot exclude your own account' : undefined}
            onConfirm={async () => {
              setBusy(true)
              try {
                await axios.delete(`/api/admin/users/${encodeURIComponent(userId)}`)
                ;(onRemoved || onSaved)()
                onClose()
              } catch (e) {
                setSaveError(apiError(e, 'The account was not removed.'))
              } finally {
                setBusy(false)
              }
            }}
          />
        </div>
      </section>

      <section style={{ marginTop: 18, paddingTop: 14, borderTop: `1px solid ${LINE}` }}>
        <h3 style={{ fontSize: 13, margin: '0 0 8px' }}>What was changed on this account</h3>
        {audit.length === 0 ? (
          <p style={{ fontSize: 12, color: MUTED, margin: 0 }}>
            No recorded changes.
          </p>
        ) : (
          <ul style={{ margin: 0, paddingLeft: 18, fontSize: 12, lineHeight: 1.6 }}>
            {audit.map((row, i) => (
              <li key={`${row.at || ''}-${i}`}>
                <span style={{ color: MUTED }}>{row.at || 'date unknown'}</span>
                {' · '}{row.actor_name || 'unknown actor'}
                {' · '}{row.action || 'change'}
                {row.field ? ` · ${row.field}` : ''}
                {row.before || row.after
                  ? ` (${row.before ?? '—'} → ${row.after ?? '—'})`
                  : ''}
              </li>
            ))}
          </ul>
        )}
      </section>
    </SidePanel>
  )
}

/**
 * A destructive action, armed before it fires.
 *
 * One press shows what will happen and offers the decision; the second press
 * does it. The consequence is written out, because "Are you sure?" asks a
 * question the reader has no way to answer.
 */
function ConfirmButton({
  label, consequence, confirmLabel, onConfirm, disabled, disabledReason,
}: {
  label: string
  consequence: string
  confirmLabel: string
  onConfirm: () => void
  disabled?: boolean
  disabledReason?: string
}) {
  const [armed, setArmed] = useState(false)
  if (!armed) {
    return (
      <button style={dangerBtn} type="button" disabled={disabled} title={disabledReason}
              onClick={() => setArmed(true)}>
        {label}
      </button>
    )
  }
  return (
    <div role="group" aria-label={label} style={{
      background: '#f3d0c3', border: '1px solid #f3cdbd', borderRadius: 9,
      padding: '11px 13px', width: '100%',
    }}>
      <div style={{ fontSize: 12.5, color: '#8d3621', lineHeight: 1.55, marginBottom: 10 }}>
        {consequence}
      </div>
      <div style={{ display: 'flex', gap: 8 }}>
        <button style={btn} type="button" onClick={() => setArmed(false)}>Keep it</button>
        <button
          type="button"
          style={{ ...btn, background: '#8d3621', color: 'white', borderColor: '#8d3621', fontWeight: 600 }}
          onClick={() => { setArmed(false); onConfirm() }}
        >
          {confirmLabel}
        </button>
      </div>
    </div>
  )
}
```

### `frontend/src/components/EvidenceBankNotice.tsx`

```tsx
/**
 * NP-04 — what is never private, said where the decision is made.
 *
 * Phase 2 settled the behaviour: every grounded statement and its validation
 * records enter the shared bank and are readable by every approved user,
 * whatever the visibility of the project they came from. Phase 2 also left
 * the telling to the interface, which is this file.
 *
 * The second sentence is the one that matters and the one a shorter notice
 * would drop. A reader who is told "statements are shared" hears something
 * about sentences. What is actually disclosed is which papers were read and
 * which mechanisms were looked at — the shape of the work, not only its
 * output. Somebody deciding whether to mark a project private is deciding
 * about that, and has to be told so before they choose, not after.
 *
 * One component, used in every place the decision appears, so the three
 * places cannot come to say three different things:
 *
 *   - the project-creation form;
 *   - the visibility control on a project and on each component (NU-10,
 *     which is not built yet — the component is exported ready for it);
 *   - the privacy notice (NS-12), which is a document and names the bank in
 *     its own words.
 */

const MUTED = '#6b7178'

export const EVIDENCE_BANK_NOTICE_TESTID = 'evidence-bank-notice'

/**
 * The sentences themselves, exported so a test can assert that the notice in
 * one place is the notice in the other and not a paraphrase of it.
 */
export const EVIDENCE_BANK_NOTICE = {
  heading: 'What stays shared, whatever you choose here',
  shared: 'Statements extracted and validated in this project become shared evidence in '
    + 'the Evidence bank, visible to all users.',
  consequence: 'The papers a private project reads and the mechanisms it looks at therefore '
    + 'become visible through the bank, together with the verbatim quote and its '
    + 'identifier. The names of the project, of the assessment and of anything authored '
    + 'inside it are not.',
} as const

export default function EvidenceBankNotice({ compact = false }: {
  /** One paragraph instead of two, for a control with little room. */
  compact?: boolean
}) {
  return (
    <aside
      data-testid={EVIDENCE_BANK_NOTICE_TESTID}
      style={{
        border: '1px solid #e4e5e0', borderLeft: '3px solid #3f464c', borderRadius: 8,
        background: '#fcfcfb', padding: compact ? '8px 11px' : '11px 13px',
        fontSize: 12, color: '#3f464c', lineHeight: 1.6, maxWidth: 620,
      }}
    >
      {!compact && (
        <div style={{ fontWeight: 650, marginBottom: 5 }}>
          {EVIDENCE_BANK_NOTICE.heading}
        </div>
      )}
      <p style={{ margin: 0 }}>{EVIDENCE_BANK_NOTICE.shared}</p>
      <p style={{ margin: '6px 0 0', color: MUTED }}>
        {EVIDENCE_BANK_NOTICE.consequence}
      </p>
    </aside>
  )
}
```

### `frontend/src/components/useAopWikiExportGate.ts`

```ts
/**
 * UX-02 — whether this run may leave as an AOP-Wiki submission export.
 *
 * The defect: the panel told the reader, in so many words, that a partial
 * assessment cannot be exported that way until the outstanding papers are
 * retried or the run is accepted as complete. Neither export control acted on
 * it, neither handler refused it, and the file that came out said nothing
 * about being partial. The interface stated a rule that nothing enforced.
 *
 * `GET /evaluation/{id}/completeness` already answers the question, in
 * `may_export_aopwiki`, and nothing called it. So the flag is read from there
 * rather than recomputed from `completeness.partial` in the record: the
 * client and the server then disagree only if the server disagrees with
 * itself.
 *
 * What a failed check does: nothing. The control stays as it was and the
 * server decides when the request arrives. A read that did not complete is
 * not evidence that the run is partial, and refusing an export because a
 * status request timed out would be a worse failure than the one being
 * fixed. The server's own refusal is the authority; this is the courtesy of
 * saying so before the click.
 */
import axios from 'axios'
import { useEffect, useState } from 'react'

export interface AopWikiExportGate {
  /** False only when the server said so. */
  allowed: boolean
  /** Why not, for the control's title and its visible note. */
  reason: string
  /** The check has not answered yet. */
  checking: boolean
}

export const PARTIAL_EXPORT_REASON =
  'This run is partial: more of the papers it was configured to read were left '
  + 'unread than the threshold allows. Retry the unread papers, or accept the run '
  + 'as complete, and this export becomes available.'

export function useAopWikiExportGate(evalId: string | null): AopWikiExportGate {
  const [gate, setGate] = useState<AopWikiExportGate>({
    allowed: true, reason: '', checking: true,
  })
  useEffect(() => {
    let live = true
    if (!evalId) { setGate({ allowed: true, reason: '', checking: false }); return }
    setGate((g) => ({ ...g, checking: true }))
    axios.get(`/api/evaluation/${evalId}/completeness`)
      .then((r) => {
        if (!live) return
        const may = r.data?.may_export_aopwiki
        setGate({
          allowed: may !== false,
          reason: may === false ? PARTIAL_EXPORT_REASON : '',
          checking: false,
        })
      })
      .catch(() => {
        if (!live) return
        setGate({ allowed: true, reason: '', checking: false })
      })
    return () => { live = false }
  }, [evalId])
  return gate
}
```

### `frontend/src/test/node-shims.d.ts`

```ts
/**
 * The two Node calls the test suite makes, declared rather than depended on.
 *
 * One test reads the shipped release census from `public/` so that the colour
 * rules are checked against the data the application actually loads, not
 * against a fixture written to agree with them. That needs `readFileSync`.
 *
 * `@types/node` would supply it, and adding it would move `package.json` and
 * `package-lock.json` for two function signatures — and `npm ci` fails on a
 * lockfile that does not match. So the two signatures are written here, in
 * the test folder, where their scope is obvious.
 */
declare module 'node:fs' {
  export function readFileSync(path: string, encoding: 'utf8'): string
}

declare module 'node:path' {
  export function join(...parts: string[]): string
}

declare const process: {
  cwd(): string
}
```

### `frontend/src/__tests__/features.test.ts`

```ts
/**
 * UX-12 — the build-status registry says what is true of the tree.
 *
 * *Accept (the audit's wording):* a test enumerates `FEATURES` and fails if a
 * `shell` key has no `UnderConstruction` call site or a `built` key has one,
 * and if the count in `PlatformPanel` differs from the number of reachable
 * `UnderConstruction` blocks.
 *
 * Two clauses are asserted here and one is NOT, deliberately.
 *
 *  - A `built` key with an `UnderConstruction` call site: asserted. This was
 *    the defect — all four call sites were on built features, so the card
 *    that answers "what is still a stub?" counted working surfaces.
 *  - The count: asserted, against the registry rather than against a literal.
 *  - A `shell` key with NO call site: NOT asserted. Making that pass means
 *    rendering a placeholder over three AOP screens that are written, wired
 *    and tested, and the decision about whether they are `built` rests on
 *    P-26, a live-backend check that cannot be made from here. The three
 *    carry `contractVerified: false` instead, which is the part that can be
 *    stated truthfully today. See the lane report, NU-DEC-03.
 */
import { describe, expect, it } from 'vitest'
import { FEATURES, UNBUILT, type Feature, type FeatureKey } from '../features'

const SOURCES = import.meta.glob('../**/*.{ts,tsx}', {
  query: '?raw', import: 'default', eager: true,
}) as Record<string, string>

/** Application source: no tests, no fixtures, not the component itself. */
function appSources(): [string, string][] {
  return Object.entries(SOURCES)
    .filter(([k]) => !k.includes('__tests__') && !k.startsWith('./')
      && !k.includes('/fixtures/') && !k.endsWith('UnderConstruction.tsx'))
}

function placeholderKeys(): string[] {
  const keys: string[] = []
  for (const [, text] of appSources()) {
    for (const m of text.matchAll(/<UnderConstruction\s+feature="([A-Za-z]+)"/g)) {
      keys.push(m[1])
    }
  }
  return keys
}

const entries = Object.entries(FEATURES) as [FeatureKey, Feature][]

describe('the registry and the tree agree', () => {
  it('renders no placeholder on a surface the registry calls built', () => {
    const built = new Set(entries.filter(([, f]) => f.state === 'built').map(([k]) => k))
    const offenders = placeholderKeys().filter((k) => built.has(k as FeatureKey))
    expect(offenders).toEqual([])
  })

  it('names a real feature in every placeholder it does render', () => {
    for (const key of placeholderKeys()) {
      expect(Object.keys(FEATURES)).toContain(key)
    }
  })

  it('counts the unbuilt surfaces from the registry, not from a literal', () => {
    expect(UNBUILT.length).toBe(entries.filter(([, f]) => f.state !== 'built').length)
    expect(UNBUILT.length).toBeLessThan(entries.length)
  })
})

describe('built is not the same claim as checked against a server', () => {
  it('records the three AOP surfaces as unverified against a live route', () => {
    // Read through `Feature`: `satisfies` narrows each entry to the literal
    // it was written with, so the optional field is invisible on the ones
    // that do not set it.
    const byKey = Object.fromEntries(entries) as Record<FeatureKey, Feature>
    for (const key of ['aopWorkspace', 'aopLevelPlacement', 'aopOverallAssessment'] as FeatureKey[]) {
      expect(byKey[key].contractVerified, key).toBe(false)
    }
  })

  it('claims no verified contract anywhere it has not been checked', () => {
    for (const [key, f] of entries) {
      if (f.contractVerified === true) {
        throw new Error(`${key} claims a verified contract; no live check has been run`)
      }
    }
  })
})
```

### `frontend/src/__tests__/useHashRoute.test.ts`

```ts
/**
 * NU-03's acceptance criterion.
 *
 * *Done when:* the existing routes still resolve, and `#/console/users/abc`
 * yields params `['users','abc']`.
 */
import { describe, expect, it } from 'vitest'
import { hashFor, parseHash } from '../useHashRoute'

describe('the routes that existed before still resolve', () => {
  it.each(['landing', 'ker', 'explorer', 'aop'])('resolves #/%s', (name) => {
    expect(parseHash(`#/${name}`)).toEqual({ route: name, params: [] })
  })

  it('accepts the hash without its slash', () => {
    expect(parseHash('#ker').route).toBe('ker')
  })

  it('takes an empty or unknown hash to the landing route', () => {
    expect(parseHash('')).toEqual({ route: 'landing', params: [] })
    expect(parseHash('#/')).toEqual({ route: 'landing', params: [] })
    expect(parseHash('#/nowhere/at/all')).toEqual({ route: 'landing', params: [] })
  })
})

describe('parameters after the route', () => {
  it('yields ["users","abc"] for #/console/users/abc', () => {
    expect(parseHash('#/console/users/abc')).toEqual({
      route: 'console', params: ['users', 'abc'],
    })
  })

  it('ignores a trailing slash and repeated separators', () => {
    expect(parseHash('#/console/users/abc/').params).toEqual(['users', 'abc'])
    expect(parseHash('#/console//users//abc').params).toEqual(['users', 'abc'])
  })

  it('decodes a segment that was encoded', () => {
    expect(parseHash('#/console/users/a%20b').params).toEqual(['users', 'a b'])
  })

  it('passes a malformed segment through rather than throwing', () => {
    expect(() => parseHash('#/console/users/%E0%A4%A')).not.toThrow()
    expect(parseHash('#/console/users/%E0%A4%A').params[1]).toBe('%E0%A4%A')
  })
})

describe('writing a hash', () => {
  it('round-trips a route with parameters', () => {
    expect(hashFor('console', ['users', 'abc'])).toBe('#/console/users/abc')
    expect(parseHash(hashFor('console', ['users', 'abc'])).params).toEqual(['users', 'abc'])
  })

  it('writes a bare route with no trailing slash', () => {
    expect(hashFor('ker')).toBe('#/ker')
  })

  it('encodes a parameter that needs it', () => {
    expect(hashFor('console', ['users', 'a b'])).toBe('#/console/users/a%20b')
  })

  it('drops empty parameters rather than emitting an empty segment', () => {
    expect(hashFor('console', ['users', ''])).toBe('#/console/users')
  })
})
```

### `frontend/src/components/__tests__/Console.userDrawer.test.tsx`

```tsx
/**
 * NU-04 in the console, and NP-04 beside the project-creation form.
 *
 * *NU-04 done when:* there is a deep link, Back closes the panel, and no
 * inline-row edit remains.
 *
 * *NP-04 done when:* a component test finds the notice beside the visibility
 * control and in the creation dialog. The visibility control is NU-10 and is
 * not built; what is asserted here is the creation form, and that the notice
 * is one component so the two places cannot drift.
 */
import { describe, expect, it, vi, beforeEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

vi.mock('axios', () => {
  const instance = {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
    put: vi.fn(),
    delete: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  }
  return { default: instance }
})

import axios from 'axios'
import Console from '../Console'
import { EVIDENCE_BANK_NOTICE, EVIDENCE_BANK_NOTICE_TESTID } from '../EvidenceBankNotice'
import type { SessionState, User } from '../../session'

const get = axios.get as unknown as ReturnType<typeof vi.fn>

const ADMIN: User = {
  id: 'me', name: 'Root', email: 'root@example.test', affiliation: '',
  role: 'admin', must_change_password: false,
}
const MEMBER: User = {
  id: 'u-7', name: 'M. Example', email: 'm@example.test', affiliation: 'Somewhere',
  role: 'user', must_change_password: false, memberships: [],
}

function session(user: User = ADMIN): SessionState {
  return {
    loading: false, authEnabled: true, user, projects: [], activeProject: null,
    rights: 'full', signedIn: true, matrix: null, may: () => true,
    isAdmin: user.role === 'admin',
    setProject: () => undefined,
    refresh: async () => undefined,
    signOut: async () => undefined,
  }
}

function serverAnswers() {
  get.mockImplementation((url: string) => {
    if (url === '/api/admin/overview') {
      return Promise.resolve({
        data: { users: [ADMIN, MEMBER], projects: [], evaluations: [] },
      })
    }
    if (String(url).startsWith('/api/admin/users/')) {
      return Promise.resolve({ data: MEMBER, headers: { etag: 'W/"1"' } })
    }
    if (url === '/api/admin/audit') return Promise.resolve({ data: { rows: [] } })
    return Promise.resolve({ data: {} })
  })
}

function renderConsole(user: User = ADMIN) {
  return render(
    <Console session={session(user)} onOpenProject={() => undefined}
             onOpenEvaluation={() => undefined} />,
  )
}

beforeEach(() => {
  get.mockReset()
  window.location.hash = ''
  serverAnswers()
})

describe('editing an account is a place', () => {
  it('writes the account into the hash when Edit is pressed', async () => {
    const user = userEvent.setup()
    renderConsole()
    await user.click(screen.getByRole('button', { name: 'Users' }))
    await user.click(await screen.findByRole('link', { name: 'Edit the account of M. Example' }))
    await waitFor(() => expect(window.location.hash).toBe('#/console/users/u-7'))
    expect(await screen.findByRole('dialog')).toBeDefined()
  })

  it('offers the drawer as a real link, so it can be copied', async () => {
    const user = userEvent.setup()
    renderConsole()
    await user.click(screen.getByRole('button', { name: 'Users' }))
    expect((await screen.findByRole('link', { name: 'Edit the account of M. Example' })).getAttribute('href'))
      .toBe('#/console/users/u-7')
  })

  it('opens the drawer and its tab when the hash is the entry point', async () => {
    window.location.hash = '#/console/users/u-7'
    renderConsole()
    expect(await screen.findByRole('dialog')).toBeDefined()
    expect(await screen.findByText(/Account of M. Example/)).toBeDefined()
  })

  it('closes the panel when the reader goes Back', async () => {
    const user = userEvent.setup()
    renderConsole()
    await user.click(screen.getByRole('button', { name: 'Users' }))
    await user.click(await screen.findByRole('link', { name: 'Edit the account of M. Example' }))
    await screen.findByRole('dialog')
    window.history.back()
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
  })

  it('leaves no inline-row editor behind', async () => {
    const user = userEvent.setup()
    const { container } = renderConsole()
    await user.click(screen.getByRole('button', { name: 'Users' }))
    const rowsBefore = container.querySelectorAll('tbody tr').length
    await user.click(await screen.findByRole('link', { name: 'Edit the account of M. Example' }))
    await screen.findByRole('dialog')
    expect(container.querySelectorAll('tbody tr').length).toBe(rowsBefore)
    // The old row announced itself this way; nothing should now.
    expect(screen.queryByText(/^Editing /)).toBeNull()
  })
})

describe('NP-04, what is never private', () => {
  it('stands beside the project-creation form', async () => {
    renderConsole()
    const notice = await screen.findByTestId(EVIDENCE_BANK_NOTICE_TESTID)
    expect(notice.textContent).toContain(EVIDENCE_BANK_NOTICE.shared)
  })

  it('says which papers and mechanisms become visible, not only which statements', async () => {
    renderConsole()
    const notice = await screen.findByTestId(EVIDENCE_BANK_NOTICE_TESTID)
    expect(notice.textContent).toContain('papers a private project reads')
    expect(notice.textContent).toContain('Evidence bank')
  })

  it('is shown to a user who cannot create a project either', async () => {
    get.mockImplementation((url: string) => {
      if (url === '/api/projects') return Promise.resolve({ data: { projects: [] } })
      if (url === '/api/evaluations') return Promise.resolve({ data: [] })
      return Promise.resolve({ data: {} })
    })
    renderConsole(MEMBER)
    expect(await screen.findByTestId(EVIDENCE_BANK_NOTICE_TESTID)).toBeDefined()
  })
})

describe('the routes Phase 2 removed', () => {
  it('offers a non-admin the request route and no creation form', async () => {
    get.mockImplementation((url: string) => {
      if (url === '/api/projects') return Promise.resolve({ data: { projects: [] } })
      if (url === '/api/evaluations') return Promise.resolve({ data: [] })
      return Promise.resolve({ data: {} })
    })
    renderConsole(MEMBER)
    expect(await screen.findByRole('button', { name: 'Request access' })).toBeDefined()
    expect(screen.queryByRole('button', { name: 'Create' })).toBeNull()
  })

  it('offers an administrator the creation form', async () => {
    renderConsole()
    expect(await screen.findByRole('button', { name: 'Create' })).toBeDefined()
    expect(screen.queryByRole('button', { name: 'Request access' })).toBeNull()
  })
})
```

### `frontend/src/components/__tests__/SidePanel.test.tsx`

```tsx
/**
 * NU-02's acceptance criterion, and UX-08's.
 *
 * *Done when:* Tab never leaves the panel; Escape closes a clean panel and
 * returns focus; Escape on a dirty panel prompts.
 *
 * The three are tested with a real keyboard driver rather than by firing
 * `keyDown` at a node: a focus trap that passes under synthetic events and
 * fails under Tab is the defect, not the test.
 */
import { useState } from 'react'
import { describe, expect, it, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import SidePanel, { Field, SIDE_PANEL_WIDTH } from '../SidePanel'

function Harness({ dirty = false, onClose = () => undefined }: {
  dirty?: boolean
  onClose?: () => void
}) {
  const [open, setOpen] = useState(false)
  return (
    <div>
      <button onClick={() => setOpen(true)}>Open the panel</button>
      <button>A control behind the panel</button>
      {open && (
        <SidePanel
          title="Editing the account of M. Example"
          subtitle="Name, address and affiliation"
          dirty={dirty}
          onClose={() => { setOpen(false); onClose() }}
          footer={<button>Save changes</button>}
        >
          <Field label="Name">
            {(id) => <input id={id} defaultValue="M. Example" />}
          </Field>
          <Field label="Affiliation">
            {(id) => <input id={id} defaultValue="Somewhere" />}
          </Field>
        </SidePanel>
      )}
    </div>
  )
}

describe('the panel announces itself', () => {
  it('is a modal dialog named by its heading', async () => {
    const user = userEvent.setup()
    render(<Harness />)
    await user.click(screen.getByRole('button', { name: 'Open the panel' }))
    const panel = screen.getByRole('dialog')
    expect(panel).toHaveProperty('ariaModal', 'true')
    expect(panel.getAttribute('aria-labelledby')).toBeTruthy()
    expect(screen.getByRole('heading', { level: 2 }).textContent)
      .toBe('Editing the account of M. Example')
  })

  it('names every control it renders', async () => {
    const user = userEvent.setup()
    render(<Harness />)
    await user.click(screen.getByRole('button', { name: 'Open the panel' }))
    expect(screen.getByLabelText('Name')).toBeDefined()
    expect(screen.getByLabelText('Affiliation')).toBeDefined()
  })

  it('is 480 px wide, and the full width on a narrow screen', async () => {
    const user = userEvent.setup()
    render(<Harness />)
    await user.click(screen.getByRole('button', { name: 'Open the panel' }))
    expect(SIDE_PANEL_WIDTH).toBe('min(480px, 100vw)')
    expect(screen.getByRole('dialog').style.width).toBe(SIDE_PANEL_WIDTH)
  })

  it('renders through a portal, outside the opener`s subtree', async () => {
    const user = userEvent.setup()
    const { container } = render(<Harness />)
    await user.click(screen.getByRole('button', { name: 'Open the panel' }))
    expect(container.querySelector('[role="dialog"]')).toBeNull()
    expect(document.body.querySelector('[role="dialog"]')).not.toBeNull()
  })
})

describe('focus', () => {
  it('moves into the panel when it opens', async () => {
    const user = userEvent.setup()
    render(<Harness />)
    await user.click(screen.getByRole('button', { name: 'Open the panel' }))
    await waitFor(() => {
      expect(screen.getByRole('dialog').contains(document.activeElement)).toBe(true)
    })
  })

  it('never leaves the panel on Tab', async () => {
    const user = userEvent.setup()
    render(<Harness />)
    await user.click(screen.getByRole('button', { name: 'Open the panel' }))
    const panel = screen.getByRole('dialog')
    // More presses than there are controls, so the cycle has to wrap.
    for (let i = 0; i < 12; i++) {
      await user.tab()
      expect(panel.contains(document.activeElement)).toBe(true)
    }
  })

  it('never leaves the panel on Shift+Tab either', async () => {
    const user = userEvent.setup()
    render(<Harness />)
    await user.click(screen.getByRole('button', { name: 'Open the panel' }))
    const panel = screen.getByRole('dialog')
    for (let i = 0; i < 12; i++) {
      await user.tab({ shift: true })
      expect(panel.contains(document.activeElement)).toBe(true)
    }
  })
})

describe('Escape on a clean panel', () => {
  it('closes it and returns focus to the control that opened it', async () => {
    const user = userEvent.setup()
    const onClose = vi.fn()
    render(<Harness onClose={onClose} />)
    const opener = screen.getByRole('button', { name: 'Open the panel' })
    await user.click(opener)
    await user.keyboard('{Escape}')
    expect(onClose).toHaveBeenCalledTimes(1)
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    await waitFor(() => expect(document.activeElement).toBe(opener))
  })

  it('closes on the close button as well', async () => {
    const user = userEvent.setup()
    render(<Harness />)
    await user.click(screen.getByRole('button', { name: 'Open the panel' }))
    await user.click(screen.getByRole('button', {
      name: 'Close the panel: Editing the account of M. Example',
    }))
    expect(screen.queryByRole('dialog')).toBeNull()
  })
})

describe('Escape on a dirty panel', () => {
  it('prompts instead of closing', async () => {
    const user = userEvent.setup()
    const onClose = vi.fn()
    render(<Harness dirty onClose={onClose} />)
    await user.click(screen.getByRole('button', { name: 'Open the panel' }))
    await user.keyboard('{Escape}')
    expect(onClose).not.toHaveBeenCalled()
    expect(screen.getByRole('alertdialog')).toBeDefined()
    expect(screen.getByRole('dialog')).toBeDefined()
  })

  it('keeps the panel open when the reader keeps editing', async () => {
    const user = userEvent.setup()
    const onClose = vi.fn()
    render(<Harness dirty onClose={onClose} />)
    await user.click(screen.getByRole('button', { name: 'Open the panel' }))
    await user.keyboard('{Escape}')
    await user.click(screen.getByRole('button', { name: 'Keep editing' }))
    expect(screen.queryByRole('alertdialog')).toBeNull()
    expect(onClose).not.toHaveBeenCalled()
  })

  it('closes once the reader discards', async () => {
    const user = userEvent.setup()
    const onClose = vi.fn()
    render(<Harness dirty onClose={onClose} />)
    await user.click(screen.getByRole('button', { name: 'Open the panel' }))
    await user.keyboard('{Escape}')
    await user.click(screen.getByRole('button', { name: 'Discard changes' }))
    expect(onClose).toHaveBeenCalledTimes(1)
    expect(screen.queryByRole('dialog')).toBeNull()
  })
})
```

### `frontend/src/components/__tests__/UserEditDrawer.test.tsx`

```tsx
/**
 * NU-04 and NS-10.
 *
 * *NU-04 done when:* there is a deep link, Back closes the panel, and no
 * inline-row edit remains. The deep link and the Back behaviour are the
 * console's, and are tested in `Console.userDrawer.test.tsx`; what is tested
 * here is the drawer itself.
 *
 * *NS-10 done when:* a stale version gets 409, a non-admin gets 403, and the
 * panel never renders a secret.
 *
 * No server is reachable from this suite and no provider key exists, so the
 * three refusals are the ones the client is driven with, not ones a live API
 * produced. What this file can pin is the request the drawer sends and what
 * it does with each answer.
 */
import { describe, expect, it, vi, beforeEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

vi.mock('axios', () => {
  const instance = {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
    put: vi.fn(),
    delete: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  }
  return { default: instance }
})

import axios from 'axios'
import UserEditDrawer, { secretFieldsIn } from '../UserEditDrawer'

const get = axios.get as unknown as ReturnType<typeof vi.fn>
const patch = axios.patch as unknown as ReturnType<typeof vi.fn>
const del = axios.delete as unknown as ReturnType<typeof vi.fn>

const RECORD = {
  id: 'u-7',
  name: 'M. Example',
  email: 'm@example.test',
  affiliation: 'Somewhere',
  role: 'pending' as const,
  orcid_id: '0000-0002-1825-0097',
  has_saved_api_key: true,
  must_change_password: false,
  memberships: [],
}

const AUDIT = [
  { at: '2026-12-01T10:00:00Z', actor_name: 'Root', action: 'created' },
  { at: '2026-12-02T11:00:00Z', actor_name: 'Root', action: 'updated', field: 'email', before: 'a@b', after: 'm@example.test' },
]

function answerWith(record: unknown, etag = 'W/"3"') {
  get.mockImplementation((url: string) => {
    if (String(url).startsWith('/api/admin/users/')) {
      return Promise.resolve({ data: record, headers: { etag } })
    }
    return Promise.resolve({ data: { rows: AUDIT } })
  })
}

function refuseWith(status: number, detail: string) {
  get.mockImplementation((url: string) => {
    if (String(url).startsWith('/api/admin/users/')) {
      return Promise.reject({ response: { status, data: { detail } } })
    }
    return Promise.resolve({ data: { rows: [] } })
  })
}

function renderDrawer(props: Partial<Parameters<typeof UserEditDrawer>[0]> = {}) {
  return render(
    <UserEditDrawer
      userId="u-7"
      onClose={props.onClose || (() => undefined)}
      onSaved={props.onSaved || (() => undefined)}
      {...props}
    />,
  )
}

beforeEach(() => { get.mockReset(); patch.mockReset(); del.mockReset() })

describe('the record it reads', () => {
  it('reads the one account, not the whole list', async () => {
    answerWith(RECORD)
    renderDrawer()
    await waitFor(() => expect(get).toHaveBeenCalledWith('/api/admin/users/u-7'))
  })

  it('shows the pending state in words', async () => {
    answerWith(RECORD)
    renderDrawer()
    expect(await screen.findByTestId('account-state')).toHaveProperty(
      'textContent', expect.stringContaining('Waiting for approval'),
    )
  })

  it('shows the ORCID iD and links it', async () => {
    answerWith(RECORD)
    renderDrawer()
    const orcid = await screen.findByTestId('orcid')
    expect(orcid.textContent).toContain('0000-0002-1825-0097')
    expect(orcid.querySelector('a')?.getAttribute('href'))
      .toBe('https://orcid.org/0000-0002-1825-0097')
  })

  it('shows the audit trail for this account', async () => {
    answerWith(RECORD)
    renderDrawer()
    await screen.findByText(/What was changed on this account/)
    await waitFor(() => expect(get).toHaveBeenCalledWith('/api/admin/audit',
      { params: { user_id: 'u-7', limit: 20 } }))
    expect(await screen.findByText(/updated · email/)).toBeDefined()
  })
})

describe('the panel never renders a secret', () => {
  it('names the credential fields in a record that carries them', () => {
    expect(secretFieldsIn({
      id: 'u-7', password_hash: 'abc', api_key: 'sk-123', session_token: 't',
      has_saved_api_key: true, must_change_password: false,
    }).sort()).toEqual(['api_key', 'password_hash', 'session_token'])
  })

  it('draws none of them, even when the server sends them', async () => {
    answerWith({ ...RECORD, password_hash: 'scrypt$notarealhash', api_key: 'sk-abc123' })
    const { container } = renderDrawer()
    await screen.findByTestId('account-state')
    expect(container.ownerDocument.body.textContent).not.toContain('scrypt$notarealhash')
    expect(container.ownerDocument.body.textContent).not.toContain('sk-abc123')
  })

  it('says only whether an API key is saved', async () => {
    answerWith(RECORD)
    renderDrawer()
    expect(await screen.findByText('Saved')).toBeDefined()
  })
})

describe('what it sends', () => {
  it('submits only the fields that changed, with If-Match', async () => {
    answerWith(RECORD)
    patch.mockResolvedValue({ data: {} })
    const user = userEvent.setup()
    renderDrawer()
    const affiliation = await screen.findByLabelText('Affiliation')
    await user.clear(affiliation)
    await user.type(affiliation, 'Elsewhere')
    await user.click(screen.getByRole('button', { name: 'Save changes' }))
    await waitFor(() => expect(patch).toHaveBeenCalledWith(
      '/api/admin/users/u-7',
      { affiliation: 'Elsewhere' },
      { headers: { 'If-Match': 'W/"3"' } },
    ))
  })

  it('offers no save until something changes', async () => {
    answerWith(RECORD)
    renderDrawer()
    const save = await screen.findByRole('button', { name: 'Save changes' })
    expect(save).toHaveProperty('disabled', true)
  })
})

describe('the three refusals', () => {
  it('reports a 409 as a stale record and writes nothing further', async () => {
    answerWith(RECORD)
    patch.mockRejectedValue({
      response: { status: 409, data: { detail: 'The account changed since it was read.' } },
    })
    const user = userEvent.setup()
    renderDrawer()
    const name = await screen.findByLabelText('Name')
    await user.clear(name)
    await user.type(name, 'M. Changed')
    await user.click(screen.getByRole('button', { name: 'Save changes' }))
    const alert = await screen.findByTestId('save-error')
    expect(alert.textContent).toContain('The account changed since it was read.')
    expect(alert.textContent).toContain('Nothing was written')
    expect(screen.getByRole('button', { name: 'Save changes' })).toHaveProperty('disabled', true)
    expect(screen.getByRole('button', { name: 'Re-read the account' })).toBeDefined()
  })

  it('tells a non-admin that accounts are administrators` business', async () => {
    refuseWith(403, 'This action is restricted to administrators.')
    renderDrawer()
    expect((await screen.findByRole('alert')).textContent)
      .toContain('restricted to administrators')
    expect(screen.queryByLabelText('Name')).toBeNull()
  })

  it('does not distinguish an unknown id from one it may not see', async () => {
    refuseWith(404, 'Not found')
    renderDrawer()
    expect((await screen.findByRole('alert')).textContent)
      .toContain('the same way in both cases')
  })
})

describe('destructive actions', () => {
  it('asks before excluding an account, and says what is lost', async () => {
    answerWith(RECORD)
    const user = userEvent.setup()
    renderDrawer()
    await user.click(await screen.findByRole('button', { name: 'Exclude this account' }))
    expect(del).not.toHaveBeenCalled()
    expect(screen.getByText(/cannot be undone/)).toBeDefined()
    await user.click(screen.getByRole('button', { name: 'Yes, remove permanently' }))
    await waitFor(() => expect(del).toHaveBeenCalledWith('/api/admin/users/u-7'))
  })

  it('asks before disabling one', async () => {
    answerWith(RECORD)
    patch.mockResolvedValue({ data: {} })
    const user = userEvent.setup()
    renderDrawer()
    await user.click(await screen.findByRole('button', { name: 'Disable this account' }))
    expect(patch).not.toHaveBeenCalled()
    await user.click(screen.getByRole('button', { name: 'Yes, disable it' }))
    await waitFor(() => expect(patch).toHaveBeenCalledWith(
      '/api/admin/users/u-7', { disabled: true }, { headers: { 'If-Match': 'W/"3"' } },
    ))
  })

  it('hides the password field behind a deliberate press', async () => {
    answerWith(RECORD)
    const user = userEvent.setup()
    renderDrawer()
    await screen.findByTestId('account-state')
    expect(screen.queryByLabelText('New password')).toBeNull()
    await user.click(screen.getByRole('button', { name: 'Set a new password' }))
    expect(screen.getByLabelText('New password')).toBeDefined()
  })
})
```

### `frontend/src/components/__tests__/exportGating.test.tsx`

```tsx
/**
 * UX-02 and UX-11, the interface halves.
 *
 * *UX-02 accept (component half):* both AOP-Wiki affordances render disabled
 * with the reason for a partial record. The backend half — the two handlers
 * refusing with 409 and the acceptance note stamped on the page — is a
 * separate change in `app.py` and is NOT exercised here. Nothing in this file
 * is evidence that the server refuses anything.
 *
 * *UX-11 accept (component half):* neither affordance carries a literal
 * `download` value.
 */
import { describe, expect, it, vi, beforeEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'

vi.mock('axios', () => {
  const instance = {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  }
  return { default: instance }
})

import axios from 'axios'
import { AopWikiMenuItem, ExportPanel } from '../EvaluationPanel'
import {
  PARTIAL_EXPORT_REASON, useAopWikiExportGate, type AopWikiExportGate,
} from '../useAopWikiExportGate'

const get = axios.get as unknown as ReturnType<typeof vi.fn>

const REFUSED: AopWikiExportGate = {
  allowed: false, reason: PARTIAL_EXPORT_REASON, checking: false,
}
const ALLOWED: AopWikiExportGate = { allowed: true, reason: '', checking: false }

/** The hook, mounted on its own so its one request can be inspected. */
function GateProbe({ evalId }: { evalId: string }) {
  const gate = useAopWikiExportGate(evalId)
  return (
    <div data-testid="gate">
      {gate.checking ? 'checking' : gate.allowed ? 'allowed' : `refused: ${gate.reason}`}
    </div>
  )
}

beforeEach(() => { get.mockReset() })

describe('the flag comes from the server', () => {
  it('asks the completeness route, which nothing used to call', async () => {
    get.mockResolvedValue({ data: { may_export_aopwiki: true } })
    render(<GateProbe evalId="e-1" />)
    await waitFor(() => expect(get).toHaveBeenCalledWith('/api/evaluation/e-1/completeness'))
  })

  it('refuses when the server says the run may not be exported that way', async () => {
    get.mockResolvedValue({ data: { may_export_aopwiki: false } })
    render(<GateProbe evalId="e-1" />)
    await waitFor(() => expect(screen.getByTestId('gate').textContent)
      .toContain('refused'))
    expect(screen.getByTestId('gate').textContent).toContain('accept the run')
  })

  it('leaves the control alone when the check itself fails', async () => {
    get.mockRejectedValue(new Error('network'))
    render(<GateProbe evalId="e-1" />)
    // A status request that did not complete is not evidence that the run is
    // partial. The server refuses the export if it must.
    await waitFor(() => expect(screen.getByTestId('gate').textContent).toBe('allowed'))
  })
})

describe('the header menu affordance', () => {
  it('is refused, with the reason on it, for a partial run', () => {
    render(<AopWikiMenuItem evalId="e-1" gate={REFUSED} onChoose={() => undefined} />)
    const refused = screen.getByTestId('aopwiki-export-refused')
    expect(refused.getAttribute('aria-disabled')).toBe('true')
    expect(refused.textContent).toContain('This run is partial')
    expect(screen.queryByTestId('aopwiki-export-link')).toBeNull()
  })

  it('is offered for a run that is not partial', () => {
    render(<AopWikiMenuItem evalId="e-1" gate={ALLOWED} onChoose={() => undefined} />)
    expect(screen.getByTestId('aopwiki-export-link').getAttribute('href'))
      .toBe('/api/evaluation/e-1/aopwiki.zip')
  })

  it('carries no literal download name (UX-11)', () => {
    render(<AopWikiMenuItem evalId="e-1" gate={ALLOWED} onChoose={() => undefined} />)
    expect(screen.getByTestId('aopwiki-export-link').hasAttribute('download')).toBe(false)
  })
})

describe('the export page affordance', () => {
  it('is refused, with the reason on it, for a partial run', () => {
    render(<ExportPanel evalId="e-1" gate={REFUSED} />)
    const refused = screen.getByTestId('aopwiki-export-refused-panel')
    expect(refused.getAttribute('aria-disabled')).toBe('true')
    expect(refused.textContent).toContain('This run is partial')
  })

  it('leaves the report exports alone, which a partial run may have', () => {
    render(<ExportPanel evalId="e-1" gate={REFUSED} />)
    expect(screen.getByText('Plain text report (.txt)')).toBeDefined()
    expect(screen.getByText('Session log (.txt)')).toBeDefined()
  })

  it('offers the export and names no file itself when the run is complete', () => {
    const { container } = render(<ExportPanel evalId="e-1" gate={ALLOWED} />)
    const zip = container.querySelector('a[href$="/aopwiki.zip"]') as HTMLAnchorElement
    expect(zip).not.toBeNull()
    expect(zip.hasAttribute('download')).toBe(false)
  })

  it('leaves no sample.zip anywhere in the panel', () => {
    const { container } = render(<ExportPanel evalId="e-1" gate={ALLOWED} />)
    expect(container.innerHTML).not.toContain('sample.zip')
  })
})
```

### `frontend/src/components/aop/__tests__/AopPathway.edges.test.tsx`

```tsx
/**
 * NU-07 and NU-08 — the drawing conventions and the keyboard path.
 *
 * *NU-07 done when:* every `path[data-ker-id]` has `marker-end`; adjacent
 * edges have no dasharray; non-adjacent edges have one; a level-crossing
 * adjacent edge is solid.
 *
 * *NU-08 done when:* Tab reaches every edge, Enter opens its KER, hover dims
 * the others, and the legend is present. The arrow keys keep their level-move
 * meaning.
 *
 * The committed shape fixture carries the case that matters: KER 1685 is
 * adjacent AND crosses a level, which under the old rule was drawn dashed and
 * therefore said "non-adjacent" to anyone reading the key.
 */
import { describe, expect, it, vi, beforeEach } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

vi.mock('axios', () => {
  const instance = {
    get: vi.fn(() => new Promise(() => undefined)),
    post: vi.fn(),
    put: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  }
  return { default: instance }
})

import AopPathway from '../AopPathway'
import fixtureRecord from '../../../fixtures/shape/aop_evaluation_record.json'
import { type AopEvaluationRecord } from '../../../aop/types'
import { PATHWAY } from '../../../design/tokens'

function record(): AopEvaluationRecord {
  return JSON.parse(JSON.stringify(fixtureRecord)) as AopEvaluationRecord
}

function renderPathway(over: Partial<AopEvaluationRecord> = {}) {
  const onOpenKer = vi.fn()
  const rec = { ...record(), ...over }
  const view = render(
    <AopPathway
      record={rec}
      onRecordChange={() => undefined}
      onOpenKer={onOpenKer}
      onEvaluateKer={() => undefined}
      canAssess
    />,
  )
  return { rec, onOpenKer, view }
}

const edgePaths = () => Array.from(document.querySelectorAll('path[data-ker-id]'))
const edgeFor = (kerId: string) =>
  document.querySelector(`path[data-ker-id="${kerId}"]`) as SVGPathElement

beforeEach(() => { /* nothing to reset: the pathway reads only its props */ })

describe('every relationship is directed', () => {
  it('draws one edge per relationship in the record', () => {
    const { rec } = renderPathway()
    expect(edgePaths().length).toBe(rec.ker_links.length)
  })

  it('gives every edge an arrowhead', () => {
    renderPathway()
    for (const p of edgePaths()) {
      expect(p.getAttribute('marker-end'), p.getAttribute('data-ker-id') || '')
        .toMatch(/^url\(#ker-arrow-/)
    }
  })

  it('draws no two-headed arrow', () => {
    renderPathway()
    expect(document.querySelectorAll('path[marker-start]').length).toBe(0)
  })
})

describe('the dash means adjacency, and nothing else', () => {
  it('draws every adjacent relationship solid', () => {
    const { rec } = renderPathway()
    for (const link of rec.ker_links.filter((l) => l.adjacency === 'adjacent')) {
      expect(edgeFor(link.ker_id).getAttribute('stroke-dasharray'), `KER ${link.ker_id}`)
        .toBeNull()
    }
  })

  it('draws every non-adjacent relationship dashed', () => {
    const { rec } = renderPathway()
    const nonAdjacent = rec.ker_links.filter((l) => l.adjacency === 'non-adjacent')
    expect(nonAdjacent.length).toBeGreaterThan(0)
    for (const link of nonAdjacent) {
      expect(edgeFor(link.ker_id).getAttribute('stroke-dasharray')).toBeTruthy()
    }
  })

  it('keeps a level-crossing ADJACENT relationship solid', () => {
    const { rec } = renderPathway()
    const crossing = rec.ker_links.find(
      (l) => l.adjacency === 'adjacent' && l.crosses_levels,
    )!
    expect(crossing.ker_id).toBe('1685')
    const path = edgeFor(crossing.ker_id)
    expect(path.getAttribute('stroke-dasharray')).toBeNull()
    // The crossing is said by colour and by the lanes it runs between.
    expect(path.getAttribute('stroke')).toBe(PATHWAY.crossesLevels)
  })

  it('uses the within-level colour inside a lane', () => {
    renderPathway()
    expect(edgeFor('1684').getAttribute('stroke')).toBe(PATHWAY.withinLevel)
  })
})

describe('the feedback glyph', () => {
  it('appears only on a relationship whose record declares a loop', () => {
    const rec = record()
    renderPathway()
    expect(screen.queryByTestId('ker-edge-1687')!.querySelector('circle')).toBeNull()
    document.body.innerHTML = ''
    const looped = {
      ...rec,
      ker_links: rec.ker_links.map((l) => (
        l.ker_id === '1687' ? { ...l, feedback_loop: true } : l)),
    }
    renderPathway(looped)
    expect(screen.getByTestId('ker-edge-1687').querySelector('circle')).not.toBeNull()
    expect(screen.getByTestId('ker-edge-1687').getAttribute('aria-label'))
      .toContain('closes a feedback loop')
  })
})

describe('the keyboard reaches the diagram', () => {
  it('puts every edge in the tab order', () => {
    const { rec } = renderPathway()
    for (const link of rec.ker_links) {
      expect(screen.getByTestId(`ker-edge-${link.ker_id}`).getAttribute('tabindex'))
        .toBe('0')
    }
  })

  it('reaches an edge by tabbing and opens it with Enter', async () => {
    const user = userEvent.setup()
    const { onOpenKer } = renderPathway()
    const edge = screen.getByTestId('ker-edge-1684')
    edge.focus()
    expect(document.activeElement).toBe(edge)
    await user.keyboard('{Enter}')
    expect(onOpenKer).toHaveBeenCalledWith('1684')
  })

  it('opens it with Space as well', async () => {
    const user = userEvent.setup()
    const { onOpenKer } = renderPathway()
    screen.getByTestId('ker-edge-1694').focus()
    await user.keyboard(' ')
    expect(onOpenKer).toHaveBeenCalledWith('1694')
  })

  it('leaves the arrow keys to the key event cards', async () => {
    const user = userEvent.setup()
    const { onOpenKer } = renderPathway()
    screen.getByTestId('ker-edge-1684').focus()
    await user.keyboard('{ArrowDown}{ArrowUp}')
    expect(onOpenKer).not.toHaveBeenCalled()
  })

  it('names the edge for a reader who cannot see the arrowhead', () => {
    renderPathway()
    const label = screen.getByTestId('ker-edge-1694').getAttribute('aria-label') || ''
    expect(label).toContain('Relationship 1694')
    expect(label).toContain('non-adjacent')
    expect(label).toMatch(/from .+ to .+/)
  })
})

describe('highlighting one relationship', () => {
  it('dims the others while one is under the pointer', () => {
    renderPathway()
    const one = screen.getByTestId('ker-edge-1684')
    const other = screen.getByTestId('ker-edge-1685')
    expect(one.getAttribute('opacity')).toBe('1')
    fireEvent.mouseEnter(one)
    expect(one.getAttribute('opacity')).toBe('1')
    expect(Number(other.getAttribute('opacity'))).toBeLessThan(1)
    fireEvent.mouseLeave(one)
    expect(other.getAttribute('opacity')).toBe('1')
  })

  it('does the same for focus, so the keyboard reader sees what the pointer does', () => {
    renderPathway()
    const one = screen.getByTestId('ker-edge-1684')
    const other = screen.getByTestId('ker-edge-1685')
    fireEvent.focus(one)
    expect(Number(other.getAttribute('opacity'))).toBeLessThan(1)
    fireEvent.blur(one)
    expect(other.getAttribute('opacity')).toBe('1')
  })
})

describe('the legend and the toggle', () => {
  it('says what each mark means', () => {
    renderPathway()
    const legend = screen.getByLabelText('How to read the pathway diagram')
    expect(legend.textContent).toContain('Adjacent, within one level')
    expect(legend.textContent).toContain('Adjacent, crossing levels')
    expect(legend.textContent).toContain('Non-adjacent')
    expect(legend.textContent).toContain('Closes a feedback loop')
  })

  it('hides the non-adjacent edges from the diagram and keeps their rows', async () => {
    const user = userEvent.setup()
    const { rec } = renderPathway()
    const nonAdjacent = rec.ker_links.filter((l) => l.adjacency === 'non-adjacent')
    await user.click(screen.getByRole('checkbox', {
      name: /Hide the 1 non-adjacent relationship in the diagram/,
    }))
    for (const link of nonAdjacent) {
      expect(document.querySelector(`path[data-ker-id="${link.ker_id}"]`)).toBeNull()
      expect(screen.getByTestId(`ker-row-${link.ker_id}`)).toBeDefined()
    }
    expect(edgePaths().length).toBe(rec.ker_links.length - nonAdjacent.length)
  })
})
```

### `frontend/src/design/__tests__/tokens.test.ts`

```ts
/**
 * NV-01's acceptance criterion, as arithmetic.
 *
 * *Done when:* no hex is shared between the two namespaces; the minimum ΔE76
 * between a bar token and a donut token is at least 15, including under
 * protan, deutan and tritan simulation; every bar token has at least 3:1
 * contrast on white; r1 to r4 decrease in luminance.
 *
 * Each clause is one test, so a failure names the property that broke.
 */
import { describe, expect, it } from 'vitest'
import {
  BAR, BAR_HEXES, BAR_RAMP, DONUT_HEXES, PAGE_BACKGROUND, PATHWAY, PATHWAY_BACKGROUND,
  STATUS_BAR, barColour,
} from '../tokens'
import {
  contrastRatio, deltaE76, deltaE76Under, relativeLuminance, type Vision,
} from '../colour'

describe('the two namespaces are disjoint', () => {
  it('shares no hex', () => {
    const shared = BAR_HEXES.filter((h) => DONUT_HEXES.includes(h))
    expect(shared).toEqual([])
  })

  it('defines each colour once inside its own namespace', () => {
    expect(new Set(BAR_HEXES).size).toBe(BAR_HEXES.length)
    expect(new Set(DONUT_HEXES).size).toBe(DONUT_HEXES.length)
  })
})

describe('the namespaces stay apart perceptually', () => {
  const visions: Vision[] = ['normal', 'protan', 'deutan', 'tritan']

  it.each(visions)('keeps ΔE76 ≥ 15 under %s vision', (vision) => {
    let worst = Infinity
    let pair = ''
    for (const b of BAR_HEXES) {
      for (const d of DONUT_HEXES) {
        const dist = deltaE76Under(b, d, vision)
        if (dist < worst) { worst = dist; pair = `${b} vs ${d}` }
      }
    }
    expect(worst, `closest pair under ${vision}: ${pair}`).toBeGreaterThanOrEqual(15)
  })

  it('agrees with the unsimulated distance for normal vision', () => {
    expect(deltaE76Under(BAR.r1, '#8cba6e', 'normal'))
      .toBeCloseTo(deltaE76(BAR.r1, '#8cba6e'), 6)
  })
})

describe('the bar tokens are legible on the panel', () => {
  it.each(Object.entries(BAR))('%s reaches 3:1 on white', (_name, hex) => {
    expect(contrastRatio(hex, PAGE_BACKGROUND)).toBeGreaterThanOrEqual(3)
  })
})

describe('the ramp is monotone', () => {
  it('descends in luminance from r1 to r4', () => {
    const ls = BAR_RAMP.map(relativeLuminance)
    for (let i = 1; i < ls.length; i++) expect(ls[i]).toBeLessThan(ls[i - 1])
  })

  it('keeps the neutral outside the ramp', () => {
    expect(BAR_RAMP).not.toContain(BAR.neutral)
  })
})

describe('the pathway edges (NU-07)', () => {
  it.each(Object.entries(PATHWAY))('%s clears 3:1 on the pathway panel', (_name, hex) => {
    expect(contrastRatio(hex, PATHWAY_BACKGROUND)).toBeGreaterThanOrEqual(3)
  })

  it('leaves behind the grey that did not', () => {
    // The literal this namespace replaces, kept here as the measurement that
    // justifies replacing it rather than as a preference.
    expect(contrastRatio('#9aa0a6', PATHWAY_BACKGROUND)).toBeLessThan(3)
  })

  it('keeps the two edge kinds apart under every vision type', () => {
    for (const vision of ['normal', 'protan', 'deutan', 'tritan'] as Vision[]) {
      expect(deltaE76Under(PATHWAY.withinLevel, PATHWAY.crossesLevels, vision))
        .toBeGreaterThanOrEqual(15)
    }
  })
})

describe('status lookup', () => {
  it('gives every status in the release census a bar token', () => {
    for (const name of ['Not Specified', 'Under Development', 'Under Review',
      'ESCA Approved', 'WPHA/WNT Endorsed']) {
      expect(BAR_HEXES).toContain(barColour(name))
    }
  })

  it('answers both spellings of the unspecified category with the neutral', () => {
    expect(barColour('Not specified')).toBe(BAR.neutral)
    expect(barColour('Not Specified')).toBe(BAR.neutral)
  })

  it('orders the statuses by how far the AOP has got', () => {
    const order = ['Under Development', 'Under Review', 'ESCA Approved', 'WPHA/WNT Endorsed']
    const ls = order.map((s) => relativeLuminance(STATUS_BAR[s]))
    for (let i = 1; i < ls.length; i++) expect(ls[i]).toBeLessThan(ls[i - 1])
  })

  it('takes a name it does not know to the neutral rather than to a rung', () => {
    expect(barColour('Something nobody declared')).toBe(BAR.neutral)
  })
})
```

### `frontend/src/explorer/__tests__/barColours.test.ts`

```ts
/**
 * NV-02 and NV-03, against the release census the application actually ships.
 *
 * The shipped JSON is read from disk rather than mocked. The defect being
 * closed is that a second palette travels INSIDE that file, so a fixture of
 * my own invention would test the fixture.
 *
 * *NV-02 done when:* bar fills come only from the bar namespace and donut
 * fills only from the donut namespace. Scoped by owner decision OD-01 B to
 * the status panel: the assessment-level bars keep the colours of the donut
 * they sit under. The test states that scope rather than hiding it.
 *
 * *NV-03 done when:* the set of lifted segments is unchanged by the recolour.
 */
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'
import { isDoneSeries, segColour } from '../engine'
import { BAR_HEXES, DONUT, DONUT_HEXES, STATUS_BAR } from '../../design/tokens'

const DATA = JSON.parse(
  readFileSync(join(process.cwd(), 'public/aopwiki_graph_data.json'), 'utf8'),
)
const GROUPS: { key: string; series: { name: string; col: string }[] }[] = DATA.census.groups
const group = (key: string) => {
  const g = GROUPS.find((x) => x.key === key)
  if (!g) throw new Error(`no census group ${key}; the shipped data changed shape`)
  return g
}

/** The predicate the tour step used BEFORE the recolour: fill is donut green. */
const liftedBefore = (ser: { col: string }) => ser.col !== DONUT.done

describe('the status bars take the bar namespace', () => {
  const status = group('status')

  it('has a series for every OECD status the census counts', () => {
    expect(status.series.map((s) => s.name)).toEqual([
      'Not Specified', 'Under Development', 'Under Review',
      'ESCA Approved', 'WPHA/WNT Endorsed',
    ])
  })

  it('draws every segment from a bar token', () => {
    for (const ser of status.series) {
      expect(BAR_HEXES, `series ${ser.name}`).toContain(segColour(status, ser))
    }
  })

  it('draws no segment in a donut colour', () => {
    for (const ser of status.series) {
      expect(DONUT_HEXES).not.toContain(segColour(status, ser))
    }
  })

  it('ignores the colour the release JSON ships for the series', () => {
    // Every status series carried its own hex in the data; none of them is
    // what gets drawn now.
    for (const ser of status.series) {
      expect(segColour(status, ser)).not.toBe(ser.col)
    }
  })
})

describe('the assessment-level bars keep their donut colours (OD-01 B)', () => {
  it.each(['alevel', 'klevel'])('leaves %s on the donut namespace', (key) => {
    const g = group(key)
    for (const ser of g.series) {
      expect(segColour(g, ser)).toBe(ser.col)
      expect(DONUT_HEXES, `series ${ser.name}`).toContain(ser.col)
    }
  })

  it('keeps the donut above each panel on the donut namespace', () => {
    for (const key of ['alevel', 'klevel']) {
      for (const ser of group(key).series) expect(DONUT_HEXES).toContain(ser.col)
    }
    for (const ser of DATA.ke_donut.series as { col: string }[]) {
      expect(DONUT_HEXES).toContain(ser.col)
    }
  })
})

describe('the canvas status scheme (NV-06)', () => {
  it('gives every OECD status a node carries a bar token', () => {
    const seen = new Set<string>((DATA.aop as { s: string }[]).map((a) => a.s))
    expect(seen.size).toBeGreaterThan(0)
    for (const s of seen) {
      expect(STATUS_BAR[s], `node status ${s}`).toBeDefined()
      expect(BAR_HEXES).toContain(STATUS_BAR[s])
    }
  })

  it('colours a node and its bar segment alike', () => {
    // The census spells it "Not Specified" and the nodes "Not specified".
    // One map, both spellings, one colour.
    const bar = group('status').series.find((s) => s.name === 'Not Specified')!
    expect(STATUS_BAR['Not specified']).toBe(segColour(group('status'), bar))
  })
})

describe('the lifted set survives the recolour', () => {
  it('marks exactly the series the old colour comparison would have dimmed', () => {
    for (const g of GROUPS) {
      for (const ser of g.series) {
        expect(!isDoneSeries(ser), `${g.key}/${ser.name}`).toBe(liftedBefore(ser))
      }
    }
  })

  it('reads the flag from the series colour and not from the drawn fill', () => {
    // A status series is recoloured, so its drawn fill and its flag disagree
    // about the donut green. The flag is the one that decides.
    const endorsed = group('status').series.find((s) => s.name === 'WPHA/WNT Endorsed')!
    expect(segColour(group('status'), endorsed)).not.toBe(endorsed.col)
    expect(isDoneSeries(endorsed)).toBe(endorsed.col === DONUT.done)
  })
})
```

