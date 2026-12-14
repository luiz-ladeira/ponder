# Lane report: interface, Console and export surfaces
> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.

**Lane tag for new issues:** `UX` · **Audit date:** 2026-12-02 · **Tree state:** working tree, far ahead
of git HEAD `ba415d1`; all line numbers are as read on 2026-12-02.

---

## 1. Scope and method

### Scope

The React interface and platform; the Console and every feature it offers; the user-facing export
surface including the formatted report and its HTML preview; readiness of the client side for public
web deployment; accessibility to WCAG 2.2 AA. Roadmap topics 12 (Front end and user experience) and
the interface half of 13 (Platform, accounts and security). Items P-01 to P-28 plus the front-end
parts of R-01, P-15, P-16.

### Measured size of the subject

| Measure | Value | How measured |
|---|---|---|
| Modules under `frontend/src` | 64 (`.ts` + `.tsx`) | `find -type f`, 2026-12-02 |
| Lines | 18,104 | `cat` + `wc -l` over the same set |
| Non-test modules | 54 | same, excluding `__tests__` |
| Test modules | 10 | `find -name '*.test.*'` |
| Test cases written | 99 `it()` / `test()` calls | per-file `grep -cE` |
| Form controls | 75 (49 `input`, 19 `select`, 7 `textarea`) | regex count over all `.tsx` |
| `<label>` elements | 39 | same |
| `htmlFor` attributes | **1** | same |

The task brief cites 66 files and 18,670 lines. My count under `frontend/src` is 64 and 18,104; the
difference is the configuration files above `src/` (`vite.config.ts`, `index.html` is not counted as
a module). Nothing in the report depends on which figure is used.

### What I ran

Every command below was executed against a copy of `frontend/` in my own workspace (`src`,
`package.json`, `package-lock.json`, `tsconfig.json`, `vite.config.ts`, `index.html`, `public`,
`node_modules`), because the repository is read-only to code in this session. Node v22.22.1,
npm 9.2.0.

| Command | Result | Exit |
|---|---|---|
| `npm run typecheck` (`tsc --noEmit`) | **27 errors across 11 files** | **2** |
| `npm run build` (`tsc && vite build`) | **fails at the `tsc` stage, no bundle produced** | **2** |
| `tsc --noEmit` with `__tests__` and `src/test` excluded | clean | 0 |
| `vite build` with tests excluded | `index-DdIa-HCN.js` **803,293 bytes**, `index-JouQIYne.css` 17,009 bytes, one chunk, Rollup emits its own over-500-kB warning | 0 |
| `npm test` | **no such script**; `package.json` declares `dev`, `typecheck`, `build`, `preview` only | n/a |
| `vitest run` after installing vitest 2.1.9 + jsdom + `@testing-library/{react,user-event,dom}` into my copy | **5 of 10 files pass, 41 tests pass; 5 files fail to collect** on a missing fixture | 1 |
| `pytest tests/unit/test_route_policy.py` (conda env `ponder-test`, Python 3.12.16) | **22 passed** | 0 |
| `pytest tests/unit/test_aop_authoring.py tests/unit/test_aop_cancellation.py` (same env) | **9 passed, 32 errors**, every error a missing fixture file | 1 |
| `pytest tests/unit/test_route_policy.py` on the sandbox Python 3.11 | collection error: `SyntaxError` at `backend/assessment/prompts.py:1033` | 2 |
| Import-graph walk from `src/main.tsx` (script written for this audit) | 47 of 54 non-test modules reachable | 0 |

### What I read but did not run

The components themselves, the backend route handlers and generators they call, `ROUTE_POLICY` and
`AOP_ROUTE_POLICY`, the report and page generators under `backend/synthesis/`, the CSS assets, and
the roadmap. No backend server was started, so no request was issued against a live instance: every
contract statement below is a comparison of client source against handler source, and is labelled as
such. No screen reader, no axe-core run, no responsive-mode screenshot, no colour-contrast
measurement with an instrument. The accessibility findings are structural (presence or absence of
the mechanism in the markup), never perceptual.

---

## 2. Inventory of what exists

### 2.1 The Console, feature by feature

`frontend/src/components/Console.tsx`, 1,143 lines. One component serves both the member view and
the administrator view; the administrator sees four extra tabs (`Console.tsx:7-11`, `:85`, `:128`).

| # | Feature | Component lines | Backend endpoint | State | To finish |
|---|---|---|---|---|---|
| 1 | Six-tab shell, admin tabs gated on role | 36-50, 85, 128, 168-190 | none (client gate on `session.user.role`, admin tabs also enforced server-side at `policy.py:118-132`) | real | nothing |
| 2 | Console data load, administrator | 95-100 | `GET /admin/overview` | real | nothing |
| 3 | Console data load, member | 101-115 | `GET /projects`, `GET /evaluations`, `GET /projects/{id}/members` (N+1, one call per project) | real | batch the member calls if a member can hold many projects |
| 4 | Identity line and Sign out | 149-162 | `POST /auth/logout` via `session.ts:336` | real | nothing |
| 5 | Error banner | 195-201 | n/a | real, **not announced**: a plain `<div>`, no `role="alert"` | add `role="alert"` |
| 6 | Project cards, collapse past three | 258-273, 251-257 | n/a | real | nothing |
| 7 | Open project, enters the assessment app | 305-307 | client navigation | real | nothing |
| 8 | Exclude a project (two-step confirm) | 311-318, 986-1019 | `DELETE /admin/projects/{id}` | real | nothing |
| 9 | Member table | 329-375 | from (2)/(3) | real | nothing |
| 10 | Change a member's rights | 343-355 | `POST /admin/projects/{id}/members` or `POST /projects/{id}/members` | real | nothing |
| 11 | Revoke a member | 360-370 | `DELETE /{admin/,}projects/{id}/members/{user_id}` | real | nothing |
| 12 | Grant access by picking an account (admin) | 376-379, 1021-1060 | `POST /admin/projects/{id}/members` | real | nothing |
| 13 | Grant access by email (project administrator) | 380-383, 1062-1088 | `POST /projects/{id}/members` | real | nothing |
| 14 | KER chips inside a project | 386-399 | client navigation | real | nothing |
| 15 | Create a project | 404-430 | `POST /admin/projects` or `POST /projects` | real | nothing |
| 16 | Account: name and affiliation | 855-874 | `PATCH /auth/profile` | real | nothing |
| 17 | Account: speed preset | 876-899 | `PATCH /auth/profile`, choices from `GET /auth/models` | real | nothing |
| 18 | Account: model | 901-921 | `PATCH /auth/profile`, choices from `GET /auth/models` | real | nothing |
| 19 | Account: Anthropic API key, save or clear | 923-951 | `POST /auth/api-key` | real | the note at `:925` says keys are "obfuscated at rest"; truthful today and must change with P-10 |
| 20 | Account: password change | 953-971 | `POST /auth/password` | real | nothing |
| 21 | Account: local-mode empty state | 851 | n/a | real | nothing |
| 22 | Users table | 441-511 | from `GET /admin/overview` | real | nothing |
| 23 | Change a user's role | 466-477 | `PATCH /admin/users/{id}` | real | nothing |
| 24 | Enable or disable a user | 489-496 | `PATCH /admin/users/{id}` | real | nothing |
| 25 | Exclude a user (two-step confirm) | 497-506 | `DELETE /admin/users/{id}` | real | nothing |
| 26 | Edit a user inline, changed fields only | 563-660 | `PATCH /admin/users/{id}` | real | nothing |
| 27 | Create an account | 513-549 | `POST /admin/users` | real | nothing |
| 28 | Capability matrix grid | 667-760 | `GET /admin/rights` | real | 36 unlabelled checkboxes, see F-04 |
| 29 | Consequence warnings from a dry-run save | 687-697 | `PUT /admin/rights` with `dry_run: true` | real | the `.catch(() => {})` at `:693` drops a malformed-draft error silently until save |
| 30 | Save the matrix | 765-779 | `PUT /admin/rights` | real | nothing |
| 31 | Discard changes, reset to shipped defaults | 780-786 | client | real | nothing |
| 32 | Assessments tab (embedded `DatabasePanel`) | 217-221; `DatabasePanel.tsx` 675 lines | `GET /evaluations`, `PATCH /admin/evaluations/{id}/project`, `DELETE /admin/evaluations/{id}`, `PATCH /admin/kers/{id}/projects`, `DELETE /admin/kers/{id}` | real | nothing |
| 33 | Statements tab (embedded `StatementsDatabasePanel`) | 222-226; `StatementsDatabasePanel.tsx` 529 lines | `GET /statements`, `GET /statements/stats`, `POST /statements/{id}/validate`, `POST /statements/backfill-ids` | real, **with a false attribution**: `:164` posts `user_session: 'anonymous'` | see F-01 |

Nothing in the Console is stubbed, placeholder, or dead. Every one of the 33 features reaches a
backend route that exists and is classified in `ROUTE_POLICY`. The Console is the most complete
surface in the product.

### 2.2 Every other interface surface

| Surface | Lines | State | Evidence |
|---|---|---|---|
| `App.tsx` | 401 | real, routing shell; `ErrorBoundary` at `:4-16` wraps the evaluation and evidence panels only | `:273` branches on `route === 'aop'`; `:231` is the clickable wordmark |
| `useHashRoute.ts` | 34 | real; routes are `landing \| ker \| explorer \| aop` (`:13`) | the `aop` route exists today, contrary to the 2026-10-30 reading |
| `SideNav.tsx` | 237 | real; section list plus four destinations (`PonderDB`, `Evidence bank`, `Prompt manager`, `Settings` when admin) at `:90-96` | wired through `onDestination` |
| `PlatformPanel.tsx` | 65 | real, reads `features.ts`; **no `role="dialog"`, no `aria-modal`, no Escape, no focus management** | whole file |
| `SetupWizard.tsx` | 684 | real; three steps (`:72`), writes `POST /settings`, triggers `POST /aopwiki/download`, polls `GET /aopwiki/latest` | `:121`, `:134`, `:572` |
| `AccountMenu.tsx` | 186 | real; project switch, rights line, API key, password | `:56`, `:68` |
| `AdminEditModal.tsx` | 215 | real; `role="dialog" aria-modal="true"` at `:45-46`, and its own comment at `:5` records the deliberate absence of Escape and backdrop dismissal | whole file |
| `RunConfiguration.tsx` | 65 | real; renders the run fingerprint, falls back to `<UnderConstruction/>` when `fp` is absent (`:26`) | marked `built` in `features.ts` |
| `JobProgress.tsx` | 368 | real; `[STEP]` driven ladder, authenticated cancel, failure panel with a session-log download and a developer mailto | `:86-94`, `:155-186`, `:334-348` |
| `EvaluationPanel.tsx` | 1,812 | real; the largest surface, six sections (`:1054-1066`) | `:251`, `:264`, `:279`, `:302`, `:318`, `:347`, `:354` |
| `EvidencePanel.tsx` | 566 | real; anchors from `GET /evaluation/{id}/anchors`, validation to `/validate` | `:93`, `:176` |
| `DatabasePanel.tsx` | 675 | real | see Console row 32 |
| `StatementsDatabasePanel.tsx` | 529 | real | see Console row 33 |
| `PromptManagerPanel.tsx` | 175 | real but **read-only**: it lists prompt specs from `GET /prompts` and `GET /prompts/{id}` and renders an `editable` flag (`:11`, `:124`); there is no write path | no `POST`/`PUT`/`PATCH` anywhere in the file |
| `CustomKerBuilder.tsx` | 329 | real; KE search at `:66`, KER lookup at `:247` | P-03 part 2 |
| `KerEntry.tsx` | 476 | real; the two-step search-strategy gate | `:81`, `:115`, `:121`, `:143`, `:179` |
| `AboutPanel.tsx` | 175 | real; `role="dialog" aria-modal="true"` at `:66`, closes on backdrop click, **no Escape** | `:89-91`, `:139-158`, `:170` |
| `UnderConstruction.tsx` | 49 | real; four call sites, all on `built` features | `EvaluationPanel.tsx:1507`, `:1544`, `RunConfiguration.tsx:26`, `StudyRecordTable.tsx:103` |
| `LandingPage.tsx` | 393 | real; public page plus the sign-in form at `:302-325` and the forced password change at `:274-291` | only surface with a `max-width` breakpoint (`:101`) |
| `WoeExplainer.tsx` | 267 | real; `GET /woe/rollup-modes` at `:98` | `.catch(() => setFailed(true))` |
| `Footer.tsx` | 37 | real; version, repository, contact; deliberately carries no licence notice (`:3-5`) | n/a |
| `aop/AopWorkspace.tsx` | 308 | **real, not a shell**: loads `GET /aop/{id}`, mounts the ordinary evaluation panel, breadcrumb at `:128` | `features.ts` still marks it `shell` |
| `aop/AopEntry.tsx` | 315 | real; preview, create, author, list; the only file in the tree with `htmlFor` | `:62-63` carries F-06 |
| `aop/AopPathway.tsx` | 699 | real; the only file with `aria-live` and `role="status"` | n/a |
| `aop/AopAssessment.tsx` | 291 | real; AOP-level assessment and a three-item export menu | `:87-123` |
| `aop/AopAuthor.tsx` | 800 | real; authoring with reconciliation | n/a |
| `aop/AopRail.tsx` | 209 | real; two-level rail, `aria-current` | n/a |
| `aop/EssentialityBlock.tsx`, `aop/pills.tsx` | 158, 244 | real | n/a |
| `explorer/engine.ts` | 1,517 | real but **untypechecked**: `/* eslint-disable */` and `// @ts-nocheck` at `:31-32`, `mountExplorer(root, DATA, opts = {})` untyped at `:40` | P-15 |
| `ExplorerPage.tsx` | 66 | real; the one legitimate bare `fetch()` (`:35`), with loading and error states | the loading copy hardcodes "the 2026-10-01 release" |
| `components/AopChain.tsx` | 7,898 bytes | **dead, no importer** | import-graph walk |
| `components/CoverageDonuts.tsx` | 7,486 bytes | **dead, no importer** | import-graph walk |
| `components/legacy/AboutPanel.v0.2.0.tsx` | 6,926 bytes | **dead, archived copy inside the compiled root** | import-graph walk |
| `aopwikiCoverage.ts` | 3,989 bytes | **dead, no importer; not named by P-22** | import-graph walk |
| `components/NetworkGraph.tsx` | 182 lines | **live again**: imported by `aop/AopWorkspace.tsx:15` and rendered at `:183` | import-graph walk |
| `fixtures/index.ts` | 3,264 bytes | unreferenced by design (R-03); `fixtures/recorded/` holds only `.gitkeep` | n/a |

### 2.3 The export surface, traced end to end

Every `<a href="/api/...">` in the application is intercepted by one document-level click and
auxclick handler at `session.ts:211-229`, which calls `openExport()` at `session.ts:142-175`. That
function fetches the path through axios (so the bearer token is attached), wraps the response in a
blob, and either saves it under the link's `download` attribute or points a pre-opened tab at the
blob URL. A failure is turned into the server's own words by `blobError()` (`session.ts:181-194`)
and shown either in the tab or as a `role="alert"` toast (`session.ts:196-209`). This is a sound
design: one place to fix, the token never enters a URL, and a refusal is surfaced instead of
swallowed.

**KER exports.** Offered twice, from the header dropdown (`EvaluationPanel.tsx:387-436`) and from
the Export section as a page (`ExportPanel`, `EvaluationPanel.tsx:712-765`).

| Affordance | Label in the UI | Path | Backend | Delivery | Provenance in the artefact |
|---|---|---|---|---|---|
| 1 | `📄 Plain text (.txt)` | `GET /evaluation/{id}/report` | `app.py` report endpoint | download, `KER-report-<8 chars>.txt` | yes |
| 2 | `🖨 Formatted report / PDF` | `GET /evaluation/{id}/report.html` | `_build_html_report`, `app.py:2229-2567` | **new tab, blob URL**, `target="_blank"` | version, snapshot release, generation time (`:2461-2463`), running print header (`:2469`), disclaimer (`:2476`), footer with version and repository (`:2564`) |
| 3 | `🌐 Formatted webpage / HTML (.zip)` | `GET /evaluation/{id}/aopwiki.zip` | `build_aopwiki_page_zip`, `aopwiki_page.py:502-506` | download, **always named `sample.zip`** | a "Ponder draft, for expert adjudication" note (`aopwiki_page.py:365-371`) |
| 4 | `📋 Session log (.txt)` | `GET /evaluation/{id}/session-log` | `app.py:2570-2630` | download, `KER-log-<8 chars>.txt` | name, version, export time, evaluation id, KER id, settings, PRISMA counts |

**How the PDF is actually produced.** There is no PDF renderer anywhere, client or server. The
"Formatted report / PDF" item opens `report.html` in a new tab and relies on the browser's own print
dialogue. The endpoint docstring says so (`app.py:1266`). `html-to-image` is a declared dependency
(`package.json:15`) but is imported nowhere in `src` outside the explorer's own export, so it plays
no part in the report path. The print stylesheet is real and correct: `app.py:2410-2419` sets
`@page { margin: 16mm 14mm; size: A4 }`, hides `.no-print`, shows a running `.print-header`, forces
a white background and a serif face at 10.5 pt, avoids breaking inside cards and tables, and sets
`print-color-adjust: exact` so the dark summary cards do not print as pale text on white. The
AOP-Wiki page export carries an equivalent block at `aopwiki_page.py:91-96`, and the AOP page export
inherits it by importing `_EXTRA_CSS` from that module (`aop_page.py:41`, `:685-687`).

**What the preview shows versus what the file contains.** For item 2 there is no separate preview:
the preview *is* the artefact. The user reads the same HTML the printer will lay out, so there is no
fidelity gap to measure, which is the right design. The one divergence is the print-only layer: the
running header at `app.py:2469` and the `.no-print` elements are invisible on screen and appear or
disappear only in the print preview, so what is read and what is printed differ at the edges without
the interface saying so.

**AOP exports.** `AopAssessment.tsx:87-123`, gated client-side on `canExport`.

| Affordance | Path | Backend | Delivery |
|---|---|---|---|
| AOP report (Markdown) | `GET /aop/{id}/report?format=md` | `render_aop_report`, `aop_page.py:716` | download, `AOP-<id>-report.md` |
| AOP report (HTML / print to PDF) | `GET /aop/{id}/report?format=html` | `build_aop_page_html`, `aop_page.py:684-687` | new tab |
| AOP-Wiki page replica (.zip) | `GET /aop/{id}/aopwiki.zip` | `build_aop_page_zip`, `aop_page.py:706` | download, `AOP-<aop_id>-aopwiki.zip` |

**Export endpoints the interface never offers.** `GET /evaluation/{id}/xml` (schema-valid AOP-Wiki
XML), `GET /evaluation/{id}/aopwiki.html` (the same page as item 3 without the zip wrapper),
`GET /evaluation/{id}/prompts`, and `GET /evaluation/{id}/completeness`. All four are implemented and
classified. The XML case is already known; the other three are not recorded anywhere.

### 2.4 What a first-time user on a public URL actually sees and does

Traced through `main.tsx` to `App.tsx` to the components, with `PONDER_AUTH` at its default of `on`.

1. **The browser downloads 803 kB of JavaScript and 17 kB of CSS before anything renders**
   (measured build; F-10). Nothing is code-split, so the explorer's drawing engine, the Console, the
   setup wizard, the evaluation panel and the whole AOP subtree are parsed before the first paint.
2. **A dark "Connecting…" screen** while `useSession` resolves (`App.tsx:154-161`), driven by
   `GET /auth/mode` and, if that reports authentication on, `GET /auth/me` (`session.ts:299-307`).
3. **The public landing page** (`App.tsx:164-166` to `LandingPage.tsx`). This is the only surface in
   the product with a responsive breakpoint (`LandingPage.tsx:101`), so the marketing page adapts and
   everything behind it does not. It offers three things: an **Explorer** link, an **About** anchor,
   and a **Sign in** panel.
4. **The Explorer is the only thing a visitor without an account can use.** `App.tsx:148-150` returns
   `ExplorerPage` ahead of both the connecting gate and the sign-in gate, which is correct. It fetches
   a 2.0 MB static JSON (`ExplorerPage.tsx:35`) with a loading state that names a release it has not
   read yet (UX-16) and a real error state (`:55-61`).
5. **Sign in, or stop.** There is no sign-up: `POST /auth/register` requires an administrator
   (`auth.py:216`), there is no registration form, and the Console states the policy at
   `Console.tsx:519-521`. A first-time visitor with no account has no path forward and the sign-in
   panel does not say so. It says the tool "is under development. At this stage we are testing it to
   get it ready for..." (`LandingPage.tsx:308-309`), which reads as an invitation to try, not as a
   closed instance. **This is the first break in the journey, and it is the one every
   uninvited visitor meets.**
6. **If the API is unreachable, the tab reloads forever.** `App.tsx:136-139` (F-09). The user is shown
   no message at any point.
7. **With credentials, sign-in posts to `/auth/login`** (`LandingPage.tsx:233`). A screen-reader user
   does not get this far: the two fields have no accessible name (F-04).
8. **A first sign-in on an administrator-created account forces a password change**
   (`LandingPage.tsx:274-291`), which is the right behaviour, with the same labelling defect.
9. **Then the status probe decides the screen.** `GET /settings/status` returns `is_configured`;
   `App.tsx:131-134` routes to the Console if configured and to the `SetupWizard` if not. A
   non-administrator on an unconfigured installation is sent to a wizard whose `POST /settings` is
   admin-only (`policy.py`), so they reach a screen they cannot complete. **Second break.**
10. **The Console opens on Projects.** A member with no project memberships sees the empty state at
    `Console.tsx:204-207`: "You are not a member of any project yet. An administrator has to grant you
    access before you can open or run an assessment." This is the best empty state in the product and
    it is the correct end of the journey for an uninvited user.
11. **A member with a project opens it and lands on the KER entry screen**
    (`App.tsx:217-223` to `KerEntry.tsx`), enters a numeric AOP-Wiki KER id, is shown the generated
    search strategy at the confirmation gate (`KerEntry.tsx:259-345`), and presses Assess.
12. **The run view appears and announces nothing** for the several minutes it lasts (F-05). If it
    fails, the failure panel offers a log download and a developer mailto (F-19). If it is partial,
    the review panel states an export restriction that does not exist (F-02).

**Where the journey breaks, in order of how many people meet it:** no account and no way to ask for
one (step 5); no accessible name on the sign-in fields (step 7); a reload loop with no message when
the backend is down (step 6); an admin-only wizard shown to a non-administrator (step 9); silence
during a multi-minute run (step 12).

### 2.5 Is the interface honest about what the tool is?

Every claim the interface makes about itself, checked against the code it describes.

| Claim | Where | Verdict |
|---|---|---|
| "A Ponder assessment is a draft for expert adjudication. It carries no OECD standing, and nothing it produces enters the AOP-Wiki review pipeline unless an author submits it." | `AboutPanel.tsx:89-91` | **true**, and the strongest statement in the product |
| "Development status is not endorsement. AOP-Wiki status tags are author-side. EAGMST approval, WNT/WPHA endorsement and Joint Meeting declassification are distinct steps..." | `AboutPanel.tsx:154-157` | **true** |
| "Ponder is a helper tool. Human validation is required before any usage of outputs." | `AboutPanel.tsx:170` | **true as a statement**, undermined by F-01: the tool records that validation against a constant and cannot name the validator |
| "Built with Python, FastAPI, DuckDB, React and TypeScript, the Europe PMC API, and a configurable LLM provider" | `AboutPanel.tsx:168-170` | **false.** The provider is Anthropic only: `App.tsx:47` types `llm_provider` as the literal `'anthropic'`, `settings_mgr.py:265-266` and `:475-476` enumerate `ANTHROPIC_*` and `NCBI_API_KEY` only, and `backend/llm_config.py` is deleted in the working tree. Not covered by P-21, which is about `.env.example` |
| "API keys are never shown anywhere in this console, only whether one is saved." | `Console.tsx:183-184` | **true**; no endpoint returns key material, which P-10's status also records |
| "Saved keys are obfuscated at rest and never shown again." | `Console.tsx:925` | **true today.** The word chosen is "obfuscated" and not "encrypted", which is the honest description of a SHA-256 keystream XOR. It must change when P-10 lands, in the other direction from the usual drift |
| "Accounts are created here; there is no public sign-up." | `Console.tsx:519-521` | **true** (`auth.py:216`) |
| "Changing a tick changes what the server enforces, everywhere in the app, from the next request." | `Console.tsx:735-736` | **true**; the policy middleware reads the same table |
| "Each export is generated from the stored evaluation at download time, so it always reflects the current accept/reject state and any human overrides in force." | `EvaluationPanel.tsx:743-746` | **true**; every export handler reads the record at request time |
| A partial assessment "can be read and exported as a report, but not exported as an AOP-Wiki page until the outstanding papers are retried or the run is accepted as complete." | `EvaluationPanel.tsx:1418-1421` | **false** (F-02), and the interface offers no way to do either of the two things it names (UX-03) |
| "Exporting needs export rights in this project." | `AopAssessment.tsx:123` | **false for these two routes** (F-08): both are classified `signed_in` |
| The AOP workspace screens "render a committed shape fixture; nothing in them has been run against a live backend yet" | `features.ts:63-66` | **false in both halves** (F-13): the screens call real routes, and the shape fixture does not exist (F-12) |
| "a list of fourteen unfinished surfaces" | `App.tsx:104` | **false**: six |
| "{n} of 18 are built, including accounts, per-user projects and the admin console" | `PlatformPanel.tsx:38-40` | **arithmetically correct, substantively understated**: three of the six counted as unbuilt are shipped |
| "a 'shell' renders `<UnderConstruction/>`" | `features.ts:9` | **false**: none of the six does, and all four call sites are on `built` features |
| No benchmark or stability statement anywhere in the interface | absence | **a gap**: the exported HTML report states replicate figures over 20 runs (`app.py:2554`) that the application never shows, so the artefact is more candid than the product |
| No licence or copyright notice in the footer, deliberately | `Footer.tsx:3-5` | **defensible and well reasoned**; it will need revisiting before a public release (Part III) |

One vocabulary note for the owner's own standing preference: `Console.tsx:106-107` uses the word
"list" in a code comment about reading a project's membership. The interface text does not.

---

## 3. Findings

Severity: **P0** blocks a public release or states something false to a user; **P1** is a defect a
user will meet; **P2** is a defect a user may meet or a maintenance hazard.

### F-01 · P0 · Every human curation decision is attributed to a hardcoded string

Four write paths in the interface send a literal identity instead of the signed-in caller:

- `EvaluationPanel.tsx:282`: statement validation posts `user_session: 'ui-user'`
- `EvaluationPanel.tsx:348`: a **human rating override** posts `user_session: 'ui-user'`
- `EvidencePanel.tsx:177`: statement validation posts `user_session: 'ui-user'`
- `StatementsDatabasePanel.tsx:164`: statement-bank validation posts `user_session: 'anonymous'`

The backend trusts the field and stores it verbatim: `app.py:2782` and `:2810` for validations,
`app.py:3036` for `overridden_by`. The interface then **renders it back**:
`EvaluationPanel.tsx:976` prints "Overridden to <rating> by ui-user". The authenticated caller is
available to every one of those handlers through `request.state.caller`, set by the policy middleware
at `auth.py:450-455`.

The product's central honesty claim is that human validation is required before any use of the
output (`AboutPanel.tsx:170`). The record of who performed that validation is a constant. D-06
(ROADMAP line 992) covers adding a `user_id` column to `user_validations`; it does not say that the
client supplies the value, that overrides are affected, or that the string is displayed on the
review surface. Fixing the schema without fixing the client leaves a populated column of `'ui-user'`.

### F-02 · P0 · The interface states an export restriction that neither side enforces

`EvaluationPanel.tsx:1411-1422` tells a user that a partial assessment "can be read and exported as a
report, but not exported as an AOP-Wiki page until the outstanding papers are retried or the run is
accepted as complete." Neither export affordance gates on completeness: the header menu
(`EvaluationPanel.tsx:419`) and the Export page (`:728`) offer the AOP-Wiki zip unconditionally,
their only condition being `mayExport`. The handlers apply no guard either
(`app.py:1275-1285` and `:1287-1298` go straight to `_store.get_evaluation`), and
`backend/synthesis/aopwiki_page.py` has no notion of a partial run, so the generated page carries no
marker.

The backend already computes the answer. `GET /evaluation/{eval_id}/completeness` returns
`may_export_aopwiki` at `app.py:987`. The interface never calls that endpoint: there is no request to
`/completeness` anywhere in `frontend/src`, and `EvaluationPanel` reads `eval_.completeness` off the
main record instead (`:1372`).

Compounding it, the two routes that clear a partial state,
`POST /evaluation/{eval_id}/accept-complete` and `POST /evaluation/{eval_id}/retry-unread`, are
implemented and classified (`policy.py:103-104`) and have **no caller in the interface**. The
sentence instructs the user to do two things the interface gives them no way to do.

This is the export most likely to be pasted into AOP-Wiki. A page replica produced from a run that
read less than its threshold of papers, with no marker and against the interface's own stated rule,
is the single worst outcome on this surface.

### F-03 · P0 · The front-end build and typecheck both fail, so CI is red on every push

`npm run typecheck` exits 2 with 27 errors across 11 files. `npm run build` is `tsc && vite build`
(`package.json:9`), so it fails at the same stage and produces no bundle. `.github/workflows/ci.yml`
runs both (`:26-31`), so the pipeline cannot have passed since the test files were added.

Every one of the 27 errors is a missing module in a test file or in `src/test/setup.ts`: `vitest`,
`@testing-library/react`, `@testing-library/user-event`, and
`../../fixtures/shape/aop_evaluation_record.json`. With `__tests__` and `src/test` excluded from
`tsconfig.json`, `tsc --noEmit` exits 0 and `vite build` succeeds, which localises the break exactly:
ten test modules and one setup module were committed under `src/` against four devDependencies that
`package.json` does not declare, in a `tsconfig.json` whose `include` is `["src"]` with no `exclude`
(`tsconfig.json:19`).

### F-04 · P0 · 74 of 75 form controls have no programmatic label

`htmlFor` appears exactly once in the whole interface, in `aop/AopEntry.tsx`. The other 38 `<label>`
elements are styled text nodes sitting beside an input they are not associated with, and the input
carries no `id`. Counted by file:

| File | input | select | textarea | `<label>` | `htmlFor` |
|---|---|---|---|---|---|
| `Console.tsx` | 18 | 8 | 0 | 1 | 0 |
| `SetupWizard.tsx` | 6 | 4 | 0 | 10 | 0 |
| `KerEntry.tsx` | 6 | 0 | 1 | 6 | 0 |
| `aop/AopAuthor.tsx` | 5 | 4 | 3 | 11 | 0 |
| `AccountMenu.tsx` | 4 | 1 | 0 | 2 | 0 |
| `CustomKerBuilder.tsx` | 3 | 0 | 1 | 1 | 0 |
| `AdminEditModal.tsx` | 2 | 0 | 0 | 2 | 0 |
| `LandingPage.tsx` | 2 | 0 | 0 | 4 | 0 |
| `EvaluationPanel.tsx` | 0 | 1 | 2 | 0 | 0 |
| `DatabasePanel.tsx` | 1 | 0 | 0 | 0 | 0 |
| `StatementsDatabasePanel.tsx` | 1 | 0 | 0 | 0 | 0 |
| `aop/AopPathway.tsx` | 0 | 1 | 0 | 1 | 0 |
| `aop/AopEntry.tsx` | 1 | 0 | 0 | 1 | **1** |

The front door is the worst case: `LandingPage.tsx:313-320` is the sign-in form, a label element
followed by a sibling input for email and the same for password, so a screen reader announces the
entry point to the application as two unlabelled edit fields. The forced password-change form at
`:281-291` is the same. `AccountMenu.tsx:140-142` and `:157-160` label an API-key field and three
password fields by placeholder only. The Rights grid is the largest single block: 36 checkboxes
(three rights levels across the capability list) at `Console.tsx:742-757`, each with no accessible
name at all, in the one screen whose ticks change what the server enforces.

This fails WCAG 2.2 AA 1.3.1, 3.3.2 and 4.1.2.

### F-05 · P1 · A multi-minute assessment still announces nothing

`aria-live` appears in one file in the tree, `aop/AopPathway.tsx`. The assessment run, the
longest-lived state in the product, has none. Current locators, which differ from the roadmap's
because `JobProgress` was extracted from `App.tsx`:

- `JobProgress.tsx:243-251`: the status heading ("Assessment in progress…", "Assessment complete",
  "Assessment cancelled", "Assessment failed") is a plain `<h2>`, no `role="status"`, no `aria-live`
- `JobProgress.tsx:226-232`: `stepIcon` returns bare `✓ / ✗ / ○` glyph spans and a spinner, with no
  text alternative
- `JobProgress.tsx:277-291`: the six-cell ladder is plain `<div>`s conveying state by background
  colour and glyph
- `JobProgress.tsx:293`: `role="alert"` on the cancel-refusal box is the only announcement in the
  whole run view, and it came in with the P-11 fix

A screen-reader user who presses Assess receives no indication that the run started, advanced,
failed, was cancelled, or finished.

### F-06 · P1 · Assembling the same AOP twice fails silently

`POST /aop/evaluate` returns two different shapes. When the AOP has no prior evaluation it returns
`record.api_payload()` (`aop_routes.py:188`). When one exists and `force_new` is not set it returns
`{status: 'existing', count, evaluations: [...], message}` with **no `id`** (`aop_routes.py:170-179`).

The client sends only `{aop_id}` (`aop/api.ts:104`), never `force_new`. `normaliseRecord`
(`aop/api.ts:79-88`) spreads the payload unchanged and fills three array fields, so the "existing"
envelope passes through with `id` undefined. `AopEntry.tsx:62-63` then calls
`onOpen(record.id)` with `undefined`, which makes `AopWorkspace` request `GET /api/aop/undefined`
and land in its load-error state. The server's own message, which tells the user to set
`force_new=true` to assemble a new version, is never shown.

This is read from both sides of the contract, not executed, so it is the finding P-26 was written to
catch and it should be confirmed by one live call before the fix is designed.

### F-07 · P1 · The AOP-Wiki zip always downloads as `sample.zip`

`EvaluationPanel.tsx:420` and `:729` both set `download="sample.zip"`, and
`openExport` prefers the attribute over the response header (`session.ts:159`). The backend agrees
with itself: `app.py:1297` sets `Content-Disposition: attachment; filename="sample.zip"`. A user who
exports three relationships gets `sample.zip`, `sample (1).zip`, `sample (2).zip` with nothing in the
names to tell them apart. The AOP equivalent does this correctly
(`AopAssessment.tsx:116`, `aop_routes.py:369-370`), which shows the KER name is an oversight.

### F-08 · P1 · The AOP exports are gated on the wrong capability

The KER exports are classified `export` (`policy.py:82-87`). The two AOP exports are classified
`signed_in` (`aop_policy.py:51-52`). The interface gates the AOP export menu on `canExport` and
tells a user without it that "Exporting needs export rights in this project"
(`AopAssessment.tsx:100-124`), which the server would not enforce. An administrator who revokes
`export` from a rights level therefore revokes it from the KER reports and not from the AOP reports,
and the interface says otherwise. The AOP routes are also not project-scoped (O-07), so any signed-in
caller can read any AOP evaluation; O-07 covers the scoping and does not mention the capability
mismatch on the two export routes.

### F-09 · P1 · An unbounded page-reload loop on a failing status probe

`App.tsx:136-139` still reads
`.catch(() => { setTimeout(() => window.location.reload(), 2000) })`, with the same comment. There is
no attempt counter, no backoff, no error screen. A backend fault presents as a tab that reloads
indefinitely and never says what is wrong. The second call to the same endpoint, at
`App.tsx:306-311` in the Settings destination handler, still has no `.catch`, so a failure there
leaves the navigation item inert with no message. Unchanged since the 2026-10-30 reading apart from
the line numbers.

### F-10 · P1 · The production bundle is 803 kB in one chunk, 58 % above the recorded baseline

Measured build today: `index-DdIa-HCN.js` **803,293 bytes** (243.46 kB gzipped) plus a 17,009-byte
stylesheet, as a single chunk. Rollup emits its own warning that chunks exceed 500 kB and names
`manualChunks` as the fix. The roadmap's P-23 baseline of 507,699 bytes is the 2026-10-26 build; the
build left on disk at `frontend/dist/assets/index-BAwtoNVp.js` is 528,129 bytes from 2026-10-30. The
stylesheet has grown from 1,141 bytes to 17,009. Nothing is lazily loaded:
`App.tsx:25` imports `ExplorerPage` eagerly and `ExplorerPage.tsx:4` imports the 1,517-line drawing
engine at module scope; `Console`, `SetupWizard`, `DatabasePanel`, `EvaluationPanel` and the whole
`aop/` subtree are static imports too. A visitor who reaches only the sign-in screen downloads and
parses all of it. `vite.config.ts` configures plugins and the dev proxy only, and `ci.yml` asserts
nothing about output size.

### F-11 · P1 · The signed-in shell has no narrow-viewport layout

`@media` appears four times in live code: `LandingPage.tsx:101` (`max-width: 900px`),
`PonderMark.tsx:96` (`prefers-reduced-motion`), and twice in the dead `CoverageDonuts.tsx`. The
explorer engine carries two of its own. `app.module.css` has no breakpoint at all. The signed-in
shell is a fixed three-pane row: `SideNav` at a persisted pixel width clamped to 184-520 px
(`SideNav.tsx:4-11`), content at `flex: 1`, `EvidencePanel` at its own persisted width clamped to
260-640 px (`EvidencePanel.tsx:43-49`). At 1024 px with the defaults (248 + 340) the content column
is 436 px, below the 600 px the acceptance clause asks for; with both panels at their stored maxima
the chrome is 1,160 px and the content column collapses to nothing with no control to collapse
either panel. `index.html` does set a correct viewport meta, so the page scales; it has no layout to
scale into. The marketing surface adapts and the tool does not.

### F-12 · P1 · 58 of the 99 written test cases cannot be collected, and none runs in the repository

With vitest 2.1.9, jsdom and the three testing-library packages installed into my copy of the tree:
**5 of 10 files pass, 41 tests pass, 5 files fail to collect.** Every collection failure is the same
missing file, `frontend/src/fixtures/shape/aop_evaluation_record.json`:
`aop/__tests__/laneLayout.test.ts:15`, `aop/__tests__/AopAssessment.test.tsx:29`,
`aop/__tests__/AopPathway.links.test.tsx:25`, `aop/__tests__/AopPathway.test.tsx:24`,
`aop/__tests__/AopStatus.test.tsx:32`. `frontend/src/fixtures/shape/` is an empty directory and the
file is not tracked by git.

The same pattern holds on the backend. `tests/unit/test_aop_authoring.py:46` and
`test_aop_cancellation.py:28` both resolve `FIXTURES` to `tests/fixtures/aop`, which is an empty
directory; `tests/fixtures/aop/two_ker_aop.xml` does not exist and is not tracked. Running the two
modules on Python 3.12 gives **9 passed, 32 errors**, every error a `FileNotFoundError` at fixture
setup, including `test_every_authoring_route_is_registered_and_classified`.

So the 41 backend tests and the 99 front-end cases the December pass recorded as its evidence rest on
two fixture files that are not in the working tree, and the 41 front-end tests that do pass pass only
in an environment the repository cannot produce.

### F-13 · P2 · `features.ts` describes an interface that no longer exists

`FEATURES` has 18 keys, of which 6 are not `built`: `contradictionBlock` and `rerunModes` (`shell`),
`encryptedApiKeys` (`blocked`), and `aopWorkspace`, `aopLevelPlacement`, `aopOverallAssessment`
(`shell`). Three claims in that registry are now false:

1. The three AOP entries say the screens "render a committed shape fixture; nothing in them has been
   run against a live backend yet" and are marked `shell`. The workspace loads `GET /aop/{id}`
   through `aop/api.ts:110`, the pathway persists placements through `PUT /aop/{id}/levels`
   (`aop/api.ts:146`), the assessment posts to `POST /aop/{id}/assess` (`:131`) and offers three real
   exports. These are shipped surfaces behind a `shell` flag. The shape fixture they are said to
   render does not exist (F-12).
2. `features.ts:9` states that a `shell` renders `<UnderConstruction/>`. None of the six does. All
   four call sites are on `built` features (`EvaluationPanel.tsx:1507`, `:1544`,
   `RunConfiguration.tsx:26`, `StudyRecordTable.tsx:103`), where the component is doing duty as an
   empty state for data that is legitimately absent. Both guarantees the registry exists for are
   inverted, exactly as P-17 says, and the AOP work has widened the gap.
3. `keReconciliation` is `built` while P-03 part 4 is unimplemented: `EvaluationPanel.tsx:1227` still
   renders "No referencing AOPs could be resolved from AOP-Wiki." with no user-defined-key-event
   branch.

`App.tsx:104` still describes "a list of fourteen unfinished surfaces"; the number is six.

### F-14 · P2 · No overlay in the interface can be dismissed from the keyboard

Three overlays and two menus, none of which traps focus, returns focus on close, or responds to
Escape:

| Overlay | `role="dialog"` | `aria-modal` | Escape | Backdrop | Focus trap | Focus return |
|---|---|---|---|---|---|---|
| `AboutPanel.tsx:66` | yes | yes | no | yes | no | no |
| `AdminEditModal.tsx:45-46` | yes | yes | no, by design (`:5`) | no, by design | no | no |
| `PlatformPanel.tsx:22-30` | **no** | **no** | no | yes | no | no |
| Export dropdown, `EvaluationPanel.tsx:395-435` | n/a | n/a | no | no | n/a | n/a |
| AOP export dropdown, `AopAssessment.tsx:95-125` | n/a | n/a | no | no | n/a | n/a |

Both export dropdowns close on `onMouseLeave` alone. A keyboard user can open one and tab through
its items but cannot close it; a touch user has no `mouseleave` at all. `AdminEditModal`'s refusal to
close on Escape is a defensible decision about losing work and should stay, but it needs a focus trap
to go with it, otherwise Tab walks out of a modal that cannot be left.

### F-15 · P2 · The clickable wordmark is not reachable from the keyboard

`App.tsx:231-232` renders `<h1 onClick={() => setView('console')} style={{cursor:'pointer'}}>` with
no `tabIndex`, no `role`, and no key handler. It is a navigation control that keyboard and screen
reader users cannot operate. The same destination is reachable from the `← Console` button at
`App.tsx:235-240`, so the consequence is duplicated navigation and not a dead end, but the heading
advertises itself as interactive with a pointer cursor and a tooltip while being inert to half the
input methods.

### F-16 · P2 · Dead code under the compiled source root, with one new orphan

The import-graph walk from `src/main.tsx` reaches 47 of 54 non-test modules. Unreached:
`components/AopChain.tsx` (7,898 bytes), `components/CoverageDonuts.tsx` (7,486),
`components/legacy/AboutPanel.v0.2.0.tsx` (6,926), **`aopwikiCoverage.ts` (3,989, not named by
P-22)**, plus `fixtures/index.ts` (unreferenced by design) and `vite-env.d.ts` (an ambient
declaration, correctly unreferenced). `components/NetworkGraph.tsx`, which P-22 lists as dead, is
live again through `aop/AopWorkspace.tsx:15`.

### F-17 · P2 · The four standing statements live on one surface only, and nothing states validation status

`AboutPanel.tsx:89-91` carries the no-OECD-standing statement and the nothing-enters-the-pipeline
statement, and `:154-157` carries the development-status and distinct-steps statements. So all four
S-07 statements are in the About panel, which is more than the 2026-10-30 reading of P-24 allows.
What is still absent:

- the statements appear on one surface only; `grep -rni 'EAGMST' backend/ docs/` returns nothing, so
  the Docs page carries none of them, and neither report renderer does
- no constant is shared between the About panel and the renderers, so the copies can drift
- `LandingPage.tsx:308-309` says only that the tool "is under development"
- the interface still says nothing about benchmark or stability status. The HTML report does:
  `app.py:2554` states replicate figures over 20 runs. So the exported artefact is more candid about
  its own validation than the application is.

### F-18 · P2 · The Prompt manager is a read-only viewer that renders an `editable` flag

`PromptManagerPanel.tsx` has no write path: `GET /prompts` and `GET /prompts/{id}` only, and `:124`
branches on `!p.editable` to say something about prompts that are not editable. There is no editor
behind the flag. This is consistent with the backlog item for prompt editing being unbuilt, but a
flag named `editable` on a surface with no editor reads as a feature to anyone auditing the
interface.

### F-19 · P2 · One in-app failure report exists; there is no general feedback path

`JobProgress.tsx:320-350` is more than P-25 credits: a failed run offers a session-log download and a
pre-filled mailto to the developer, with the instruction to attach the log. That is a working report
path for the one case that matters most. What is missing is the rest of P-25: no control outside the
failure panel, no `feedback` table, nothing attached automatically, and nothing recorded on the
server, so a report depends on the user having a mail client and the developer reading mail.

### F-20 · P2 · The Console error banner and several catches are silent

`Console.tsx:195-201` renders the console-wide error as a plain `<div>`, so a failure to load the
console is not announced. `Console.tsx:693` discards a dry-run error with `.catch(() => {})`,
deferring a malformed rights draft to the save. `Console.tsx:845` discards a failure to load the
model list, so the Model and Preset selectors silently fall back to "Installation default" with no
choices. `EvidencePanel.tsx:184-186` rolls back an optimistic validation on failure without telling
the user why it reverted.

### F-21 · P2 · Six inlined AOP-Wiki URLs in the explorer engine, not five

`frontend/src/__tests__/links.test.ts:93` exempts `explorer/engine.ts` from the rule that
`links.ts` is the only place AOP-Wiki link construction lives. P-28 says the exemption covers five
URLs; the engine contains **six** occurrences of `aopwiki.org/` today: two `/aops`, three `/events`,
one `/relationships`.

### F-22 · P2 · Cross-lane note: the backend does not import on the Python version it declares

`pyproject.toml:14` declares `requires-python = ">=3.11"`. On Python 3.11,
`backend/assessment/prompts.py:1033` raises `SyntaxError: f-string expression part cannot include a
backslash`; the construction is valid only from 3.12 (PEP 701). The project's own virtualenv is
3.12.16. Outside my lane and reported here because it was the first thing I hit when trying to run
the backend guard tests, and because a deployment that installs on the declared floor will not start.

---

## 4. Status calls on roadmap items in scope

| Item | Roadmap says | My call | Basis |
|---|---|---|---|
| P-01 Multi-user platform | ✅ done | ✅ **done** | 22 route-policy tests pass on 3.12; the console asks the server for the matrix (`session.ts:252-263`); the stale justification comment at `auth.py:422-425` is still there |
| P-02 Progress ladder on real events | ✅ done | ✅ **done** | `JobProgress.tsx:86-94` parses `[STEP] <key> <running\|done>`; `:54-60` marks the stopped stage failed |
| P-03 Manual KE entry with reconciliation | 🟡 partial | 🟡 **partial** | part 4 copy still absent at `EvaluationPanel.tsx:1227`; `features.ts` still says `built` |
| P-04 Confirmation gates between phases | ✅ done | ✅ **done** | `KerEntry.tsx:259-345`, the edited query is what `POST /evaluate` receives (`:179`) |
| P-06 AOP-level WoE heatmap | 🔲 open | 🔲 **open** | case-insensitive grep for `heatmap` returns nothing in `frontend/src` |
| P-07 Biological-level stratification | 🔲 open | 🟡 **partial** | `aop/AopPathway.tsx` (699 lines) now stratifies a pathway by biological level with a lane per level; the evidence-type view is unbuilt |
| P-08 Upload full-text PDFs | 🔲 open | 🔲 **open** | no file input anywhere; `<input type="file"` returns nothing |
| P-09 Build an AOP from scratch | 🔲 open in the queue, 🟡 partial in topic 12 | 🟡 **partial** | `aop/AopAuthor.tsx` 800 lines, `POST /aop/author` + `PUT /aop/{id}/structure`; the acceptance clause is still unwritten and F-06 is unresolved |
| P-10 Protect provider API keys at rest | 🔲 open | 🔲 **open** | no `cryptography` import in `backend/`; `Console.tsx:925` still says "obfuscated at rest", which is the honest wording while it is true |
| P-11 Cancel sends an unauthenticated request | ✅ done | 🟡 **partial** | the fix is real (`JobProgress.tsx:155-186`: axios, `role="alert"` refusal, `finally` reset), but the CI guard the status claims does not exist: `scripts/check_no_bare_api_fetch.sh` is absent and `ci.yml` has no such step |
| P-12 Unbounded reload loop | 🔲 open | 🔲 **open** | `App.tsx:136-139`; second uncaught call at `:306-311` |
| P-13 No programmatic labels | 🔲 open | 🔲 **open** | 1 `htmlFor` across 75 controls (F-04) |
| P-14 Nothing announced during a run | 🔲 open | 🔲 **open** | one `aria-live` in the tree, in `aop/AopPathway.tsx` (F-05) |
| P-15 Explorer engine excluded from typechecking | 🔲 open | 🔲 **open** | `engine.ts:31-32`, `:40`; no eslint in `package.json`, so the disable is still inert |
| P-16 Zero automated tests on the interface | 🟡 partial | 🔲 **open** | no runner in `package.json`, no `vitest.config.ts`, no `test` script, no CI step, no runner in `node_modules`; the four capability invariants the item names are still unasserted (F-03, F-12) |
| P-17 Build-status registry is wrong | 🔲 open | 🔲 **open, widened** | three more false claims since the AOP work (F-13) |
| P-20 No narrow-viewport layout | 🔲 open | 🔲 **open** | four `@media` in live code, none in the shell (F-11) |
| P-21 `PONDER_AUTH` undocumented | 🔲 open | 🔲 **open** | not re-derived; `.env.example` read, no `PONDER_AUTH` line |
| P-22 Components with no importers | 🔲 open | 🔲 **open, list changed** | `NetworkGraph` is live, `aopwikiCoverage.ts` is newly dead (F-16) |
| P-23 One 508 kB chunk | 🔲 open | 🔲 **open, worse** | 803,293 bytes measured today (F-10) |
| P-24 Four standing statements | 🔲 open | 🟡 **partial** | all four are in the About panel; absent from the Docs page, both renderers, the sign-in copy, and no shared constant (F-17) |
| P-25 No in-app bug report | 🔲 open | 🟡 **partial** | the failure-path report at `JobProgress.tsx:320-350` exists (F-19) |
| P-26 Verify the AOP API contract | 🔲 open | 🔲 **open, with one divergence found by reading** | F-06; the contract still needs one live walk |
| P-27 Contrast of AOP marks and pills | 🔲 open | 🔲 **open** | not assessed at this depth: no instrument was used |
| P-28 Five inlined AOP-Wiki URLs | 🔲 open | 🔲 **open** | six, not five (F-21) |
| R-01 front-end half | 🟡 partial | 🟡 **partial** | `ci.yml` exists and runs typecheck and build; both fail today (F-03) |
| R-50 Lockfile lacks the declared runner | 🔲 open | 🔲 **open, premise false** | `package.json` declares no runner at all (F-03) |

---

## 5. Corrections to the record

1. **P-16 status 2026-12-01** says vitest 2.1.9, jsdom, `@testing-library/react` and `user-event` are
   "configured in `frontend/vitest.config.ts` with `frontend/src/test/setup.ts`, and wired into CI".
   `frontend/vitest.config.ts` does not exist; `grep -c 'vitest\|jsdom\|testing-library'
   frontend/package.json` is 0; `node_modules` contains none of the four; `ci.yml` has no test step.
   `src/test/setup.ts` exists and is correct. The runner was never committed.
2. **R-50** says `package.json` "now declares vitest, jsdom, `@testing-library/react` and
   `@testing-library/user-event`, and the lockfile was deliberately left byte-identical". The lockfile
   matches the `package.json`, which declares none of them. The defect is larger and different: not a
   stale lockfile but an absent dependency block.
3. **P-16 status** says "41 tests across four files". There are **ten** test files carrying **99**
   `it()`/`test()` cases. 41 of them pass, in five files; the other 58 are in five files that cannot
   be collected because `frontend/src/fixtures/shape/aop_evaluation_record.json` does not exist.
4. **P-11 status 2026-12-01** says a CI guard was added, "`scripts/check_no_bare_api_fetch.sh` plus
   two steps in `.github/workflows/ci.yml`". Neither exists. `scripts/` contains
   `account_rights_doc.py`, `reference_run.py`, `timing_harness.py`, `verify_corpus.py`. `ci.yml` has
   four steps: `npm ci`, Typecheck, Build, and the fixtures-env guard. The grep invariant does hold
   today by inspection: the only bare `fetch(` on an API path is `ExplorerPage.tsx:35`.
5. **P-09 status 2026-12-01** says "27 backend tests in `tests/unit/test_aop_authoring.py`". The file
   has 27 test functions, and 32 of the 41 tests across it and `test_aop_cancellation.py` error at
   fixture setup: `tests/fixtures/aop/two_ker_aop.xml` is absent and untracked, the directory empty.
   9 pass.
6. **The priority queue contradicts topic 12 and 13 on four items.** Queue line 222 lists P-11 as
   🔲 open; topic 12 line 1068 marks it ✅ done. Queue line 150 lists P-09 as 🔲 open; topic 12 line
   1147 marks it 🟡 partial. Queue line 125 and topic 12 agree on P-03. Queue line 164-166 lists
   P-02, P-04 and P-01 under Done. The queue was not re-generated after the 2026-12-01 pass.
7. **P-13's evidence cites stale locators.** `App.tsx:229-230` for the clickable `<h1>` is now
   `:231-232`; `Console.tsx:932` is described as "admin API-key field" and is in fact the user's own
   Anthropic key field in the Account tab, correctly placeholder-only. The claim "`htmlFor` does not
   appear anywhere in `frontend/src`" is now false by one occurrence, in `aop/AopEntry.tsx`.
8. **P-14's evidence cites locators that no longer exist.** `App.tsx:576-582`, `:590-601`,
   `:626-640`, `:649-656` and `:658` were the progress view; `App.tsx` is 401 lines and the view is
   now `JobProgress.tsx:226-232`, `:243-251`, `:277-291`, `:293`. The finding is unchanged.
9. **P-17's UnderConstruction call sites are off by two lines.** `EvaluationPanel.tsx:1509` and
   `:1546` are now `:1507` and `:1544`. `RunConfiguration.tsx:26` and `StudyRecordTable.tsx:103` are
   current. The count of unbuilt surfaces behind `App.tsx:104`'s comment is six, not fourteen.
10. **P-22's list has changed in both directions.** `NetworkGraph.tsx` is no longer dead
    (`aop/AopWorkspace.tsx:15`, rendered at `:183`). `aopwikiCoverage.ts` (3,989 bytes) is newly dead
    and is not named.
11. **P-23's baseline is three builds out of date.** The item cites 507,699 bytes from the 2026-10-26
    build; `frontend/dist/assets/index-BAwtoNVp.js` on disk is 528,129 bytes from 2026-10-30; a build
    of today's tree is 803,293 bytes. The CSS has grown from 1,141 to 17,009 bytes.
12. **P-24 understates what the About panel carries.** The item says the panel carries the third
    statement and a general human-validation line but not the first or the fourth.
    `AboutPanel.tsx:89-91` carries both the no-OECD-standing statement and the
    nothing-enters-the-pipeline statement. The benchmark-status gap is real, and the HTML report at
    `app.py:2554` already states replicate figures the interface does not.
13. **P-28 undercounts by one.** Six occurrences of `aopwiki.org/` in `engine.ts`, not five.
14. **P-09's 2026-10-30 note that there is no AOP route is superseded.** `useHashRoute.ts:13` lists
    `landing | ker | explorer | aop` and `App.tsx:273` branches on it. The roadmap's own second-pass
    status records the workspace; the earlier note is still in the file above it and reads as current.
15. **P-15's baseline claim still holds and is worth recording as verified.** With the test files
    excluded, `tsc --noEmit` exits 0 across the rest of `src`. The eslint-disable at `engine.ts:31` is
    still inert: `grep -c eslint frontend/package.json` is 0.

---

## 6. What is missing from the roadmap

1. **Who performed a human validation, on the client side.** D-06 covers the database column. Nothing
   covers the four call sites that send a hardcoded string, the override path that stores it as
   `overridden_by`, or the review surface that prints it back to the reader (F-01).
2. **The partial-run export rule.** Nothing records that the interface states a restriction that
   neither side enforces, that `may_export_aopwiki` is computed and never read, or that the two routes
   which clear a partial state have no caller in the interface (F-02).
3. **A capability contract between the interface and the policy table.** P-16 asks for a test that
   `can()` agrees with the shipped defaults. Nothing asks for the inverse check: that every affordance
   the interface gates on a capability is gated on the *same* capability server-side. F-08 is one
   instance; a 79-entry table and a five-capability client will produce more.
4. **Keyboard dismissal and focus management for overlays.** P-13 covers labels and P-14 covers
   announcements. No item covers Escape, focus traps, focus return, or the two mouse-only dropdowns
   (F-14).
5. **An error-state and empty-state contract.** P-12 covers one reload loop. Nothing covers the
   pattern: silent `.catch` blocks, unannounced error banners, optimistic updates that roll back
   without explanation (F-20).
6. **The first-run experience on a public URL.** Part II section 4 covers user experience in general
   terms. Nothing describes what a first-time visitor actually encounters, which is the journey in
   section 7 below.
7. **Export filenames and their provenance.** The roadmap treats exports as content. Nothing covers
   the affordance: what the file is called, whether two exports are distinguishable, whether the
   download tells the user what it contains (F-07).
8. **Print-only content that the screen never shows.** The running header and `.no-print` elements
   mean the printed artefact is not what was read. No item records that divergence.
9. **The explorer's hardcoded release label.** `ExplorerPage.tsx:54` tells the user it is loading
   "the 2026-10-01 release" regardless of what `public/aopwiki_graph_data.json` holds.
10. **Fixture files as a release gate.** R-03 covers recorded fixtures for the backend pipeline.
    Nothing catches the case F-12 describes: a committed test that imports a fixture which is not in
    the tree, on either side.
11. **Stale provider claims inside the interface.** P-21 covers the Gemini lines in `.env.example`.
    Nothing covers `AboutPanel.tsx:168-170`, which tells a reader the tool uses "a configurable LLM
    provider" while the settings surface offers Anthropic only.
12. **Telling an uninvited visitor that access is by invitation.** Part II section 4 does not cover it
    and no item mentions the signed-out copy. Registration is administrator-only by design
    (`auth.py:216`) and the public sign-in panel never says so.

---

## 7. New items

Identifiers are lane-local and are to be renumbered centrally.

- **[UX-01] Human validations and rating overrides are attributed to a hardcoded string** · P0 · S
  *Problem:* The interface sends `user_session: 'ui-user'` on statement validation
  (`EvaluationPanel.tsx:282`, `EvidencePanel.tsx:177`) and on a human rating override
  (`EvaluationPanel.tsx:348`), and `'anonymous'` on statement-bank validation
  (`StatementsDatabasePanel.tsx:164`). The backend stores the field verbatim (`app.py:2782`, `:2810`,
  `:3036`) and the interface prints it back at `EvaluationPanel.tsx:976` as
  "Overridden to <rating> by ui-user". The authenticated caller is on `request.state.caller`.
  *Change:* Delete `user_session` from all four client payloads and have each handler take the
  identity from `request.state.caller`, keeping the request field only for the CLI. Render the
  person's name, and render "a user whose account has since been removed" when the row has no
  resolvable identity. Pair with D-06 so the column and the writer land together.
  *Accept:* `tests/unit/test_validation_attribution.py` asserts that a validation and an override
  posted by a signed-in caller store that caller's user id and not the request body's string, that a
  request body attempting to set another identity is ignored, and that a repository grep for
  `user_session:` in `frontend/src` returns nothing. A component test asserts the override line
  renders the person's name.
  *Deps:* D-06

- **[UX-02] A partial run can be exported as an AOP-Wiki page, against the interface's own statement** · P0 · S
  *Problem:* `EvaluationPanel.tsx:1411-1422` states that a partial assessment cannot be exported as an
  AOP-Wiki page until the outstanding papers are retried or the run is accepted as complete. Neither
  export affordance gates on it (`:419`, `:728`), neither handler guards it (`app.py:1275-1298`), and
  the generated page carries no marker. `GET /evaluation/{id}/completeness` already returns
  `may_export_aopwiki` (`app.py:987`) and the interface never calls it.
  *Change:* Disable both AOP-Wiki affordances when the run is partial, with the reason on the control,
  and refuse the two endpoints with the server's own sentence. Read the flag from the completeness
  endpoint so the client and the server read one source. Stamp any page produced from an
  accepted-as-complete run with who accepted it and when.
  *Accept:* `tests/unit/test_export_gating.py` asserts that `GET /evaluation/{id}/aopwiki.zip` and
  `/aopwiki.html` return 409 with a named reason for a record whose `completeness.partial` is true,
  and 200 once `accept-complete` has been posted, with the acceptance note present in the page. A
  component test asserts both affordances render disabled with the reason for a partial record.
  *Deps:* UX-03

- **[UX-03] The two routes that clear a partial run have no caller in the interface** · P0 · S
  *Problem:* `POST /evaluation/{eval_id}/accept-complete` and `POST /evaluation/{eval_id}/retry-unread`
  are implemented and classified `assess` (`policy.py:103-104`). No component calls either. The
  interface instructs the user to retry the outstanding papers or accept the run as complete and gives
  them no control for either.
  *Change:* Add both controls to the run-completeness block in the Review section, with the acceptance
  note as a required field on the accept path, gated on `may('assess')`.
  *Accept:* A component test asserts that a partial record renders both controls, that accepting
  without a note is refused client-side, and that each posts to its route exactly once. The
  completeness figure is re-read after a retry.
  *Deps:* none

- **[UX-04] The front-end typecheck and build both fail, so CI has not passed since the tests landed** · P0 · S
  *Problem:* `npm run typecheck` exits 2 with 27 errors across 11 files and `npm run build` fails at
  the same `tsc` stage, producing no bundle. Both run in `ci.yml:26-31`. Ten test modules and
  `src/test/setup.ts` were committed under `src/` against four devDependencies `package.json` does not
  declare, inside a `tsconfig.json` whose `include` is `["src"]` with no `exclude`
  (`tsconfig.json:19`).
  *Change:* Declare `vitest`, `jsdom`, `@testing-library/react`, `@testing-library/user-event` and
  `@testing-library/dom`, regenerate the lockfile in the same commit, add `vitest.config.ts` pointing
  at `src/test/setup.ts`, add a `test` script, and add the missing fixtures (UX-05). Add `npm test` to
  `ci.yml` after Build.
  *Accept:* `rm -rf node_modules && npm ci && npm run typecheck && npm run build && npm test -- --run`
  succeeds from a clean checkout. CI uses `npm ci`. Measured today as the baseline to beat: typecheck
  exit 2, 27 errors; build exit 2.
  *Deps:* UX-05 · Supersedes R-50

- **[UX-05] Two committed test fixtures are absent from the tree, disabling 58 front-end cases and 32 backend tests** · P0 · S
  *Problem:* `frontend/src/fixtures/shape/aop_evaluation_record.json` is imported by five test files
  (`aop/__tests__/laneLayout.test.ts:15`, `AopAssessment.test.tsx:29`,
  `AopPathway.links.test.tsx:25`, `AopPathway.test.tsx:24`, `AopStatus.test.tsx:32`) and does not
  exist; the directory is empty and the file untracked. `tests/fixtures/aop/two_ker_aop.xml` is
  resolved by `test_aop_authoring.py:46` and `test_aop_cancellation.py:28` and does not exist either.
  Measured: 5 of 10 front-end files collect (41 of 99 cases run); 9 of 41 backend tests pass, 32 error
  at fixture setup.
  *Change:* Commit both fixtures. Generate the shape fixture from the backend's own
  `AopEvaluationRecord.api_payload()` so it cannot drift from the contract, and record in the file how
  it was generated.
  *Accept:* `npm test -- --run` collects all ten files and `pytest tests/unit/test_aop_authoring.py
  tests/unit/test_aop_cancellation.py` passes 41 of 41 from a clean checkout. A CI step fails if any
  `import` of a path under `src/fixtures/` or `tests/fixtures/` names a file that is not tracked.
  *Deps:* none

- **[UX-06] Assembling an AOP that has been assembled before fails silently** · P1 · S
  *Problem:* `POST /aop/evaluate` returns `{status:'existing', count, evaluations, message}` with no
  `id` when a prior evaluation exists and `force_new` is unset (`aop_routes.py:170-179`). The client
  sends only `{aop_id}` (`aop/api.ts:104`), `normaliseRecord` passes the envelope through
  (`aop/api.ts:79-88`), and `AopEntry.tsx:62-63` calls `onOpen(undefined)`, so the workspace requests
  `GET /api/aop/undefined` and shows a load error. The server's instruction to set `force_new=true` is
  never shown.
  *Change:* Have `createAopEvaluation` return a discriminated union, and have `AopEntry` render the
  existing versions with an explicit choice between opening one and assembling a new version. Give the
  function a return type that makes reading `.id` off the existing-case a compile error.
  *Accept:* A component test asserts that the existing-case response renders the server's message and
  the list of prior versions with their dates, and that no request is made to `/api/aop/undefined`;
  choosing to assemble again posts `force_new: true`. Confirmed once against a running backend under
  P-26.
  *Deps:* P-26

- **[UX-07] 74 of 75 form controls have no accessible name** · P1 · M
  *Problem:* One `htmlFor` across 49 inputs, 19 selects and 7 textareas; 38 of the 39 `<label>`
  elements are text nodes beside a control they are not associated with. The sign-in form
  (`LandingPage.tsx:313-320`) and the forced password change (`:281-291`) are affected, as are the API
  key and three password fields in `AccountMenu.tsx:140-160`, and the 36 checkboxes of the Rights grid
  at `Console.tsx:742-757`.
  *Change:* Give every control an `id` and point a `<label htmlFor>` at it, or nest it; keep
  placeholders as format hints only. Label each Rights checkbox with "<capability> for <rights level>"
  through `aria-label`, since a visible label per cell would make the grid unreadable. Convert
  `App.tsx:231` to a `<button>` styled as a heading (UX-09).
  *Accept:* An automated accessible-name assertion over the rendered sign-in page, the account menu
  with both panels open, the Console account tab and the Rights grid finds a non-empty accessible name
  for every focusable control, and `grep -c htmlFor frontend/src -r` is at least the number of visible
  labelled controls. Baseline measured today: 75 controls, 1 `htmlFor`.
  *Deps:* UX-04 (a runner to assert it in) · Supersedes P-13, with its locators corrected

- **[UX-08] No overlay or menu in the interface can be dismissed from the keyboard** · P1 · S
  *Problem:* `AboutPanel` (`:66`) and `AdminEditModal` (`:45-46`) declare `role="dialog"` and
  `aria-modal="true"` without a focus trap, initial focus or focus return; `PlatformPanel` (`:22-30`)
  declares neither role nor modality. Both export dropdowns (`EvaluationPanel.tsx:395-435`,
  `AopAssessment.tsx:95-125`) close on `onMouseLeave` alone, so a keyboard user cannot close one and a
  touch user cannot either.
  *Change:* One `useDialog` hook: focus the first control on open, trap Tab within the overlay, return
  focus to the opener on close, and close on Escape. Apply it to the three overlays, keeping
  `AdminEditModal`'s refusal of backdrop dismissal and adding Escape with a confirm when the form is
  dirty. Close both dropdowns on Escape, on outside click and on focus leaving the menu, and give the
  triggers `aria-haspopup="menu"` and `aria-expanded`.
  *Accept:* A component test per overlay asserts that opening moves focus inside, that Tab from the
  last control returns to the first, that Escape closes and returns focus to the trigger, and that a
  dropdown closes on Escape and on blur with no pointer event involved.
  *Deps:* UX-04

- **[UX-09] The clickable wordmark is a navigation control no keyboard can reach** · P1 · XS
  *Problem:* `App.tsx:231-232` renders `<h1 onClick={...}>` with a pointer cursor and a tooltip, and
  with no `tabIndex`, `role` or key handler.
  *Change:* Convert to a `<button>` styled as a heading, consistent with the `← Console` button at
  `App.tsx:235-240`.
  *Accept:* Tabbing from the top of the assessment shell reaches the wordmark and Enter navigates to
  the console; an accessible-name assertion finds a button named for the application.
  *Deps:* none

- **[UX-10] The AOP exports are gated on `signed_in` while the interface says `export`** · P1 · XS
  *Problem:* `aop_policy.py:51-52` classifies `GET /aop/{id}/report` and `GET /aop/{id}/aopwiki.zip`
  as `signed_in`, whereas every KER export is `export` (`policy.py:82-87`).
  `AopAssessment.tsx:100-124` gates the menu on `canExport` and tells a user without it that
  "Exporting needs export rights in this project", which the server would not enforce.
  *Change:* Reclassify both routes as `export`. If project scoping is the blocker (O-07), say so in
  `aop_policy.py` against these two rows specifically, since an export is a read and not a write and
  does not need the scoping work to be gated correctly.
  *Accept:* `tests/unit/test_route_policy.py` gains an assertion that every route whose path ends
  `report`, `report.html`, `aopwiki.html`, `aopwiki.zip`, `session-log` or `xml` requires `export`; a
  read-only caller with `export` revoked is refused both AOP export routes.
  *Deps:* O-07 for the scoping half

- **[UX-11] Every AOP-Wiki page export downloads as `sample.zip`** · P1 · XS
  *Problem:* `EvaluationPanel.tsx:420` and `:729` set `download="sample.zip"`, which
  `openExport` prefers over the response header (`session.ts:159`); `app.py:1297` sets the same
  placeholder in `Content-Disposition`. Three exports give three indistinguishable files.
  *Change:* Name both after the relationship and its version, as the AOP path already does
  (`AopAssessment.tsx:116`, `aop_routes.py:369-370`): `KER-<ker_id>-v<version>-aopwiki.zip`, set on
  the server and with the client attribute removed so one place decides.
  *Accept:* A component test asserts neither affordance carries a literal `download` value; a backend
  test asserts the `Content-Disposition` filename contains the KER id and the version and matches
  `^KER-[0-9A-Za-z_.:-]+-v[0-9]+-aopwiki\.zip$`.
  *Deps:* none

- **[UX-12] `features.ts` marks three shipped AOP surfaces as shells and promises a placeholder none renders** · P2 · S
  *Problem:* `aopWorkspace`, `aopLevelPlacement` and `aopOverallAssessment` are `state: 'shell'` and
  say nothing in them has run against a live backend; all three are shipped and wired
  (`aop/api.ts:110`, `:146`, `:131`). `features.ts:9` states a `shell` renders
  `<UnderConstruction/>`; none of the six unbuilt keys does, and all four call sites are on `built`
  features. `keReconciliation` is `built` while P-03 part 4 is unimplemented
  (`EvaluationPanel.tsx:1227`). `App.tsx:104` says fourteen unfinished surfaces; there are six.
  *Change:* Split `UnderConstruction` into itself (for `state !== 'built'` only) and an `EmptyState`
  for "this run produced none of these", and move the four call sites to `EmptyState`. Set the three
  AOP keys to `built` once P-26 confirms the contract, keeping a separate `contractVerified` field so
  "built" and "spoken to a server" are not the same claim. Set `keReconciliation` to `shell` until
  P-03 part 4 lands. Correct the comment at `App.tsx:104`.
  *Accept:* A test enumerates `FEATURES` and fails if a `shell` key has no `UnderConstruction` call
  site or a `built` key has one, and if the count in `PlatformPanel.tsx:58` differs from the number of
  reachable `UnderConstruction` blocks.
  *Deps:* UX-04, P-26 · Supersedes P-17

- **[UX-13] Failures are caught and discarded in five places on the interface** · P2 · S
  *Problem:* `Console.tsx:195-201` renders the console-wide error without `role="alert"`;
  `Console.tsx:693` discards a dry-run rights error; `Console.tsx:845` discards a failure to load the
  model list, leaving the Model and Preset selectors silently empty; `App.tsx:306-311` has no catch on
  the Settings status call; `EvidencePanel.tsx:184-186` rolls back an optimistic validation without
  saying why.
  *Change:* Route all five through `apiError()` into a visible, announced message. Where a selector
  cannot populate, say that the choices could not be loaded instead of showing only the default.
  *Accept:* A component test per site asserts that a rejected request produces a `role="alert"`
  carrying the server's own words, and that a `grep` for `.catch(() => {})` and `catch { }` in
  `frontend/src` returns only sites with a comment stating why the failure is not actionable.
  *Deps:* UX-04

- **[UX-14] A general feedback path, beyond the failure panel** · P2 · S
  *Problem:* `JobProgress.tsx:320-350` offers a session-log download and a developer mailto on a
  failed run, which P-25 does not credit. There is no control anywhere else, no server-side record,
  and a report depends on the user having a mail client.
  *Change:* Keep the failure-path affordance and add a footer control that posts the evaluation id,
  the run fingerprint, the last console lines and a free-text description to a `feedback` table, with
  the attachment list shown before sending.
  *Accept:* Submitting from a failed run stores one row carrying the evaluation id and fingerprint;
  the pre-send notice lists every field attached; cancelling sends nothing.
  *Deps:* none · Narrows P-25

- **[UX-15] `aopwikiCoverage.ts` is dead and `NetworkGraph.tsx` is not** · P2 · XS
  *Problem:* An import-graph walk from `src/main.tsx` reaches 47 of 54 non-test modules.
  `aopwikiCoverage.ts` (3,989 bytes) is unreached and is not named by P-22; `NetworkGraph.tsx` is
  reached through `aop/AopWorkspace.tsx:15`.
  *Change:* Correct P-22's list, delete or relocate `aopwikiCoverage.ts`, and add the import-graph
  walk to CI as the item's own acceptance asks.
  *Accept:* A CI script walks the import graph from `src/main.tsx` and fails on any unreferenced module
  other than an allow-list naming `fixtures/index.ts` and `vite-env.d.ts` with the reason for each.
  *Deps:* none · Amends P-22

- **[UX-16] The explorer tells the user it is loading a release it has not read** · P2 · XS
  *Problem:* `ExplorerPage.tsx:54` renders "Loading the 2026-10-01 release…" as a literal, before the
  data is fetched and regardless of what `public/aopwiki_graph_data.json` contains.
  *Change:* Read the release label from the payload and say "Loading the AOP-Wiki network…" until it
  arrives.
  *Accept:* A component test asserts the loading state names no date and the ready state names the
  release from the fixture payload.
  *Deps:* none

- **[UX-17] A capability-contract test between the interface and the policy table** · P2 · M
  *Problem:* The interface gates affordances on five capabilities read from `GET /capabilities`
  (`session.ts:252-263`); the server enforces 79 route entries plus 14 AOP entries. Nothing checks
  that an affordance gated on capability X calls a route requiring capability X. F-08 is one instance
  found by reading.
  *Change:* Annotate each gated affordance with the capability it claims (a `data-capability`
  attribute or a typed wrapper), and add a test that, for every annotated affordance, the route its
  handler calls requires the same capability in `ROUTE_POLICY`.
  *Accept:* The test enumerates every affordance gated on `may(...)` and fails when its route's
  classification differs; changing `aop_policy.py` to `signed_in` for an export route turns it red.
  *Deps:* UX-04, UX-10

- **[UX-18] The About panel claims a configurable LLM provider the code no longer has** · P1 · XS
  *Problem:* `AboutPanel.tsx:168-170` tells the reader Ponder is built with "a configurable LLM
  provider". The provider is Anthropic only: `App.tsx:47` types `llm_provider` as the literal
  `'anthropic'`, `backend/api/settings_mgr.py:265-266` and `:475-476` enumerate `ANTHROPIC_*` and
  `NCBI_API_KEY` only, and `backend/llm_config.py` is deleted in the working tree. P-21 covers the
  same stale claim in `.env.example` and not this one, so a reader who checks the About panel is told
  something the settings surface contradicts.
  *Change:* Name the provider and the model family the installation is running, read from
  `GET /settings/status`, so the statement cannot go stale again. Keep the sentence about the rest of
  the stack.
  *Accept:* A component test asserts the About panel renders the provider reported by
  `/settings/status` and that the words "configurable LLM provider" do not appear in `frontend/src`.
  A grep check in CI fails if a provider name is hardcoded in user-facing copy.
  *Deps:* none · Sibling of P-21

- **[UX-19] A visitor who cannot have an account is not told so** · P2 · XS
  *Problem:* There is no sign-up and there cannot be one: `POST /auth/register` requires an
  administrator (`auth.py:216`) and the Console states the policy at `Console.tsx:519-521`. The
  public sign-in panel says only that the tool "is under development. At this stage we are testing it
  to get it ready for..." (`LandingPage.tsx:308-309`), which reads as an invitation. Every uninvited
  visitor to a public URL meets this, and the interface gives them neither an explanation nor a way
  to ask.
  *Change:* State under the sign-in form that access is by invitation, that accounts are created by
  an administrator, and how to request one, with the contact address already in `appInfo.ts`. Pair
  with the one-line standing statement P-24 asks for in the same place.
  *Accept:* A component test asserts the signed-out landing page renders both the invitation-only
  sentence and the contact route, and that the sentence is sourced from the same constant the About
  panel uses.
  *Deps:* P-24

---

## 8. Strategies

### 8.1 Getting the front end back to a passing build

The immediate problem is not accessibility or chunking; it is that nothing on this side of the
product is verified at all, because typecheck and build both fail and the test runner was never
committed. Every other item in this report is harder to land safely until that is fixed.

| Option | Cost | Gives up | Depends on |
|---|---|---|---|
| **A. Declare the runner, commit the two fixtures, add `npm test` to CI** | Half a day. Four devDependencies, one config file, one script entry, two fixture files, one CI step. | Nothing. The 41 passing tests and the 58 blocked ones all become real. | The shape fixture should be generated from `api_payload()` so it cannot drift |
| B. Exclude `__tests__` from `tsconfig.json` and leave the runner out | An hour. Typecheck and build go green immediately. | Every one of the 99 test cases stays dead code, and the next person reads ten test files as evidence of coverage that does not exist. The defect becomes invisible instead of fixed. | nothing |
| C. Delete the ten test files | An hour. | The December pass's only verification evidence. | nothing |

**Recommended: A.** B is the tempting one because CI goes green in an hour, and it is the worst
outcome available: ten test files that look like coverage and assert nothing, in a repository whose
roadmap already records them as passing. C is honest but throws away 41 tests that demonstrably pass.
A costs half a day and is the only option that makes the roadmap's existing claims true.

### 8.2 Accessibility remediation, ordered by user impact

The task asks for prioritisation by impact and not by effort, so the order below is by who is shut
out of what. It happens that the highest-impact item is also small.

1. **The sign-in form (UX-07, `LandingPage.tsx:313-320`).** Two unlabelled edit fields are the front
   door. A screen-reader user cannot establish which field is which, so they cannot enter the
   application at all. Nothing else in this list matters to someone who cannot sign in. Two `id`
   attributes and two `htmlFor` attributes.
2. **The run announcement (UX / P-14, `JobProgress.tsx:243-291`).** An assessment runs for minutes and
   spends the caller's credit. With no live region, a screen-reader user cannot tell a running job
   from a finished one, a failed one from a slow one. They can start a run and have no way to learn
   its outcome. One `role="status" aria-live="polite"` on the heading, one `aria-label` per ladder
   cell.
3. **The account and key fields (UX-07, `AccountMenu.tsx:140-160`, `Console.tsx:932-951`).** Four
   password-type inputs labelled by placeholder only. A placeholder is not read as a label and
   disappears on input, so a user cannot verify what they are typing into. This is where a mistake is
   a lockout or a key pasted into the wrong box.
4. **Overlay dismissal and focus (UX-08).** Three overlays with no focus trap and no Escape. A
   keyboard user who opens the About panel is tabbing through the page behind it; a user who opens
   `AdminEditModal` is in a dialog they cannot leave without finding the Cancel button by eye. Lower
   than the above because each overlay has a visible close control that a sighted keyboard user can
   reach, badly.
5. **The Rights grid (UX-07, `Console.tsx:742-757`).** 36 unnamed checkboxes. High consequence, since
   these ticks change what the server enforces, but it affects administrators only and there are few
   of them.
6. **The wordmark (UX-09, `App.tsx:231`).** Unreachable from the keyboard, with an equivalent button
   beside it. Lowest impact of the set; smallest fix.
7. **Narrow-viewport layout (P-20).** A tablet user, or anyone whose browser is not maximised on a
   wide monitor, gets a content column of 436 px at 1024 px and nothing at all with the panels at
   their stored maxima. Placed here and not higher because it degrades the experience without
   excluding anyone from a task.
8. **Contrast (P-27).** Unmeasured. It belongs last in the order only because nothing is known about
   it; if measurement shows a 2:1 pair on the rating pills it moves to the top of the list.

A single remediation strategy, over the three available:

| Option | Cost | Gives up | Depends on |
|---|---|---|---|
| **A. Fix in impact order with a test per fix** | Four to six days spread across the items above, each landing with the assertion that keeps it fixed. | Nothing, but it does not produce a "WCAG 2.2 AA" claim at the end, because contrast and screen-reader behaviour remain unmeasured. | UX-04 |
| B. Install axe-core and drive to zero violations | Two days. Automated, measurable, and catches the labelling in bulk. | Roughly half of 2.2 AA is not machine-detectable. Zero axe violations with a run that announces nothing would read as conformance and would not be. | UX-04 |
| C. Commission an external audit | Weeks of calendar, real money. | Nothing technically; it is the only route to a defensible public conformance statement. | A build that passes first |

**Recommended: A, with B's tooling added as a regression net after the first three items land.** Run
axe-core in CI once the obvious labelling is fixed, so it guards the fix instead of defining the
target. C is the right move only when a public conformance statement is actually needed, and the time
to buy it is after A.

### 8.3 The export surface

Two defects here state something false to a user (F-02, F-01) and two are cosmetic-but-confusing
(F-07, F-08). The question is whether to fix them as four patches or as one pass over the surface.

| Option | Cost | Gives up | Depends on |
|---|---|---|---|
| **A. One pass: a single export registry** | Three days. One table declaring, per export, its route, its required capability, its filename template, its preconditions and its provenance fields; the dropdown, the Export page and the AOP menu all render from it; a test walks it against `ROUTE_POLICY` and the handlers. | Three days instead of one. | UX-04 |
| B. Four separate patches | One day. Each defect fixed where it sits. | The next export added repeats the same four mistakes, because nothing holds the invariants. There are already two places that render the KER exports and one that renders the AOP exports, and they have already diverged on the `download` attribute. | nothing |
| C. Fix F-02 and F-01 now, defer the rest | Half a day. The two false statements go away. | The filename and capability defects stay, and they are the ones a user meets daily. | nothing |

**Recommended: A.** The evidence that B is insufficient is already in the tree: the same export is
offered from three components, and the `download` attribute is correct in one and a placeholder in
the other two. A registry is the only thing that makes "every export states its provenance and its
capability" a property instead of a habit.

### 8.4 Bundle size and first paint

| Option | Cost | Gives up | Depends on |
|---|---|---|---|
| **A. `React.lazy` the four heavy routes plus a CI size budget** | Half a day. `ExplorerPage`, `Console`, `SetupWizard` and the `aop/` subtree behind `Suspense`, each with a loading boundary; a `ci.yml` step that fails above an agreed entry-chunk ceiling. | A brief loading state on first navigation to each. | UX-04 for the CI step |
| B. `manualChunks` by vendor and feature | A day. Better caching across releases. | Does not reduce what the sign-in visitor downloads, which is the actual complaint; it only splits it. | nothing |
| C. Both | A day and a half. | nothing | nothing |

**Recommended: A, with the budget set from the measurement in this report (803,293 bytes today, 300 kB
as the entry ceiling P-23 proposes).** B without A moves bytes between files without changing what a
first-time visitor pays. Add B later if release-to-release cache behaviour becomes a concern.

### 8.5 The AOP contract (P-26), now that the suite is runnable

The route-policy suite passes on Python 3.12 in a conda environment I built for this audit, which
means the AOP contract can be asserted against the real FastAPI app with a seeded store instead of
against a mock. That is the harness P-26 asks for, and F-06 is already one divergence found by
reading. Fix the fixture problem (UX-05) first, since 32 of the 41 AOP tests cannot run without it,
then walk the fourteen AOP routes in one test module and fix whichever side diverges. The live-server
half of P-26 then reduces to a sanity check and stops being a gate on calling the workspace built.

---

## 9. The limits of my verification

- **No backend server was started.** Every contract statement in sections 2.3 and 3 (F-02, F-06, F-08)
  is a comparison of client source against handler source. F-06 in particular should be confirmed by
  one live call before the fix is designed, which is what P-26 asks for anyway.
- **The front-end tests pass in an environment I created, not in the repository.** The 41 passing
  tests were run after I installed four devDependencies into a copy of the tree with a
  `vitest.config.ts` I wrote. That result demonstrates the tests are sound; it does not demonstrate
  anything about the repository as committed, which cannot run them at all.
- **The backend tests ran in a conda environment, not the project's virtualenv.** `ponder-test`
  (Python 3.12.16) has the dependencies; the project's own `.venv` symlinks a uv-managed interpreter
  outside the granted paths. Dependency versions may differ from the project's resolution, which has
  no lockfile (R-02). The 22 route-policy passes and the 9 AOP passes should be read with that
  caveat.
- **No accessibility finding is perceptual.** No screen reader was run, no axe-core, no contrast
  instrument. Every accessibility claim is structural: the presence or absence of a mechanism in the
  markup, counted or located. **P-27 is therefore not assessed at this depth**, and a contrast failure
  would not have been detected by anything I did.
- **No viewport was rendered.** F-11 is arithmetic over the clamp constants
  (`SideNav.tsx:4-11`, `EvidencePanel.tsx:43-49`) and the absence of a breakpoint, not a screenshot.
  The 436 px figure at 1024 px follows from the defaults; it has not been observed.
- **The print path was not exercised.** The print stylesheets were read, not printed. Whether the
  running header at `app.py:2469` actually renders depends on `position: running(header)` support,
  which is uneven across browsers; I did not test it. Neither did I test whether a `blob:` URL opened
  with `window.open` prints correctly in every browser, which is how the "Formatted report / PDF" path
  works.
- **I did not read three large surfaces line by line.** `EvaluationPanel.tsx` (1,812 lines),
  `explorer/engine.ts` (1,517) and `aop/AopAuthor.tsx` (800) were read in the regions relevant to the
  questions asked: exports, validation and override payloads, the completeness block, the untyped
  module boundary, the inlined URLs. A full behavioural review of the evaluation panel's six sections
  is **not assessed at this depth**.
- **No per-feature review of the AOP workspace's assessment logic.** I established that each screen is
  wired to a real route and what each route returns. Whether the AOP-level assessment is correct is the
  AOP lane's question, not this one.
- **The 2.0 MB `public/aopwiki_graph_data.json` was not opened**, so the explorer's untyped payload
  (P-15) is characterised from the engine's reads only.
