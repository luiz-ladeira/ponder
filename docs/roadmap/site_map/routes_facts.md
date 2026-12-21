# Frontend navigation facts (read from source, no opinions)

Paths are under frontend/src. A = App.tsx, C = components/Console.tsx. Line numbers are from the
working tree on 2026-12-18. ProjectConsole.tsx, Console.tsx and App.tsx are being edited by the
console rework, so lines may shift.

> **Superseded 2026-12-21.** The library views, the run address, the row actions (Open replaces Review and Visualise) and the Explorer rule have changed; see the Build status 2026-12-21 section of `site_map_plan.md`. The rows below describe the 2026-12-18 code.

> **Check note (2026-12-18, site-map review).** Eleven claims were checked against the source and held: the JobProgress `href="#/console"` (JobProgress.tsx:382), the non-clickable KE chip (Console.tsx KE section), Explorer linked only from Landing (LandingPage.tsx:176), PlatformPanel unused, `ConsoleMenu current={null}` (ConsoleMenu.tsx:50), AccountMenu only in the app header (App.tsx:398), the KE page header without AccountMenu (App.tsx:339-345), running jobs without a link (PlatformStatus.tsx:243-248), the label variants, `toConsole` setting `view` only (App.tsx:284), and the `routeTab` effect (Console.tsx:184-185).
> Two corrections. (1) The run-progress page does have a cancel button, "Kill session" (JobProgress.tsx:311-321). Read "no cancel" in the KerEntry-to-Run-progress row and in the one-way list as "no link back to the progress page; cancel exists". (2) AopRail.tsx and AopWorkspace.tsx are under `components/aop/`. The project page already renders inside Console in the working tree (App.tsx `projectPage`, passed as `page`), as the table says.
> Addition (AOP, KE and KER links). Checked in components/aop/AopWorkspace.tsx, KeTab.tsx and EvaluationPanel.tsx. The AOP workspace opens one of its KERs inside itself (`selectedKerId` is component state, AopWorkspace.tsx:47, 71; breadcrumb at 140-146; opened from AopPathway and AopAssessment through `onOpenKer`). That KER view is not in the address. The AOP workspace has no link to the KE page (the only KE link in the app is the KEs tab, KeTab.tsx:155). The KE page names its AOPs and KERs as plain text (`partOf`, KeTab.tsx:89-93). The KER evaluation has no link to an AOP, and its KE names link only to AOP-Wiki (EvaluationPanel.tsx:421, 425).

> Owner decision: the Explorer is for logged-out users only, for now. The signed-in gate is missing in code (App.tsx:178), and the logo and "Open Ponder" link (ExplorerPage.tsx:41-47) assume a signed-in visitor can be there.

> Naming (owner, 2026-12-18): the three item pages are called KE workspace (this file says KE page, component KePage), AOP workspace and KER workspace (this file says KER evaluation, component EvaluationPanel). Source components keep their old names; code is not renamed.

## How routing works
- The router is a hash router (useHashRoute.ts:13-15). The routes are landing, ker, explorer, aop, console, project and ke. An unknown first segment resolves to 'landing' (useHashRoute.ts:40).
- Only three routes are read straight from the hash to pick a screen: explorer (A:178), project (A:293) and ke (A:323). Console tabs and the `#/console/<tab>`, `#/console/users/<id>` and `#/console/methods/<id>` sub-routes are read inside Console (C:155-185).
- Everything else is React state. `view` decides whether the console (A:343) or the KER/AOP layout (A:376) is shown, and `evalId` and `jobId` hold the open assessment and run. Neither is written to the URL.
- `navigate('ker')` and `navigate('aop')` change the hash only. They never select a screen on their own.

## 1. PAGES

| Page | Hash | Component | Who | Console left panel |
|---|---|---|---|---|
| Landing and sign-in | none (any unknown hash, or `#/landing`, when signed out) | LandingPage (A:193) | anonymous | n/a |
| AOP-Wiki explorer | `#/explorer` | ExplorerPage (A:178) | intended for logged-out visitors only (owner, for now); today it renders before the session gate, so a signed-in user who opens the hash also sees it | replaces everything; no left panel |
| Connecting, or "Cannot reach the API" | none | A:182, A:197 | any | replaces |
| Console: Projects tab | `#/console`, or none (state `tab`) | Console, ProjectsTab | member, admin | inside the console (left panel, ConsoleNav) |
| Console: KERs, KEs, AOPs, Evidence, Methods, Account, Settings | none for the tab (state only). `#/console/<tab>` is accepted (C:184-185), and `#/console/methods[/id]` and `#/console/kes` | Console (C:308-329) | member, admin | inside |
| Console: Users, Rights, Performance | `#/console/users[/id]`; no route for rights or performance | ConsoleNav shows them to admin only (ConsoleNav.tsx:32-35) | admin | inside |
| User drawer | `#/console/users/<id>` | UserEditDrawer (C:347) | admin | overlay on the console |
| Project page | `#/project/<id>` | ProjectConsole as `page` in Console (A:303, C:296) | member, owner, admin; a non-member sees a read-only demo if the project is public (ProjectConsole.tsx:132) | inside |
| New project, project settings | `#/project/new`, `#/project/<id>/settings` | ProjectSettings (A:296) | any approved user for new; owner or admin for settings | inside |
| KER entry | `#/ker` while `view=entry` | KerEntry (A:464) | member | replaces the console (app layout with SideNav) |
| Run progress | `#/ker` while `view=job` | JobProgress (A:474) | member | replaces |
| KER evaluation | `#/ker` while `view=evaluation` | EvaluationPanel (A:497) | member | replaces |
| PonderDB, Evidence bank, Prompt manager, Settings | `#/ker` with `view=database`, `statements`, `prompts` or `settings` | A:502-528, reached from SideNav only | member; Settings is admin only (A:446) | replaces |
| AOP workspace | `#/aop` (an id after it is ignored) | AopWorkspace (A:418) | member | replaces |
| KE page | `#/ke/<ke_id>` | KePage (A:334) | member | replaces; it has its own bar with a Menu button |
| Key / setup gate | none | KeyStep or SetupWizard (A:259-279) | member, admin | replaces |
| About | none | AboutPanel modal | member | overlay |
| API docs | `/api/docs-page`, opens in a new tab (A:403, C:256) | external to the SPA | member | n/a |

## 2. EDGES

"Back" column: B = a back button or breadcrumb exists, BR = browser Back works, none = no way back.

| From | Element | To | file:line | Back |
|---|---|---|---|---|
| Landing | nav "Explorer" | Explorer | LandingPage.tsx:176 | none in the page; BR yes |
| Landing | "Sign in" | scroll to the sign-in card | LandingPage.tsx:178 | n/a |
| Landing | sign-in success | Console | A:194, LandingPage.tsx:294, 312 | one-way; sign-out returns to Landing |
| Explorer | logo "home" | `#/landing` | ExplorerPage.tsx:41 | signed-out: Landing. Signed-in: no page named landing exists, so the user stays on the current view with the hash `#/landing` |
| Explorer | "Sign in" or "Open Ponder" | `#/landing`, or `#/console` if a token exists | ExplorerPage.tsx:46-47 | Console is shown only if `view=console` (A:343) |
| Console | tab buttons | other tab (state only, no hash) | C:273-279 | no history entry, so BR leaves the console |
| Console | "Open project →" | Project page | C:450, A:351-355 | B "← Projects"; BR yes |
| Console | "New project" | `#/project/new` | C:574 | B "← Projects" or Cancel; BR yes |
| Console | KER chip in a project | KER evaluation | C:620, A:356 | B "← Projects"; BR leaves `view` stuck |
| Console | AOP chip in a project | AOP workspace | C:616, A:359 | B "← Single KER assessment" (not to the console) |
| Console | KE chip in a project | none (a non-clickable span) | C:626-628 | n/a |
| Console | KERs tab "Open" | KER evaluation | C:316, DatabasePanel.tsx:239 | B "← Projects" |
| Console | Evidence tab row | KER evaluation | C:324-325, StatementsDatabasePanel.tsx:579-580 | B "← Projects" |
| Console | AOPs tab "Open" | AOP workspace | C:319, AopAssessmentsPanel.tsx:169-171 | as above |
| Console | KEs tab "Open" | KE page | KeTab.tsx:155 | B "← All key events" (KeTab.tsx:211, 261) goes to `#/console/kes`; BR yes |
| Console | Users "Edit" | User drawer | C:701-705 | close uses history.back (C:165-172) |
| Console | Platform button, "Open assessment" | KER evaluation or AOP workspace | PlatformStatus.tsx:254-257, A:249-257 | as above |
| Console | Logout, About, Docs | sign-out, modal, new tab | C:255-262 | n/a |
| Project page | "← Projects" | Console | ProjectConsole.tsx:111, A:306 | B |
| Project page | "New KER assessment" | KerEntry | ProjectConsole.tsx:307, A:240-245 | B via the app header "← Projects" |
| Project page | "Assemble an AOP" | AOP workspace | ProjectConsole.tsx:309, A:309 | B "← Single KER assessment" |
| Project page | AOP row: Run, Review, Visualise, Edit info | AOP workspace (four labels, same target) | ProjectConsole.tsx:158, 168, 170 | as above |
| Project page | KER row: Review, Visualise | KER evaluation | ProjectConsole.tsx:170 | B |
| Project page | KER row "Run assessment" | KerEntry (not that KER) | ProjectConsole.tsx:168 | B |
| Project page | KE row Visualise or Review | the first parent KER's evaluation (`from_kers[0]`), not the KE page | ProjectConsole.tsx:155, 170 | B |
| Project page | "Project settings" | Settings | ProjectConsole.tsx:316 | B "← Project" |
| Project page | method link | Console, Methods detail | ProjectMethods.tsx:81, A:317 | "← All methods" goes to the methods list, not the project (MethodsPanel.tsx:332) |
| Project settings | Save | Project page | ProjectSettings.tsx:83, A:299 | BR returns to the blank form |
| Project settings | Cancel, "← Project(s)" | Project or Console | ProjectSettings.tsx:104, 161; A:300 | B |
| App header (KER, AOP, DB views) | h1 logo | Console, view only | A:380 | the hash is unchanged |
| App header | "← Projects" | Console | A:384 | B |
| App header | "Project: name" link | Project page | A:390 | B |
| App header | ConsoleMenu item | `#/console/<tab>` | A:288-291, ConsoleMenu.tsx:50-51 | yes |
| App header | AccountMenu project select | Project page | AccountMenu.tsx:123 | B |
| App header | AccountMenu "Administration" | Console (projects tab, view only) | AccountMenu.tsx:144, A:398 | B |
| SideNav | "Evaluate a new KER" | KerEntry | SideNav.tsx:191, A:240-245 | n/a |
| SideNav | "Assemble an AOP" | AOP workspace | SideNav.tsx:203, A:448 | B |
| SideNav | PonderDB, Evidence bank, Prompt manager, Settings | views | SideNav.tsx:218, A:451-459 | no close button; PonderDB and Statements `onClose` are never rendered when embedded (DatabasePanel.tsx:281). Exit is via the SideNav or header only |
| SideNav (evaluation) | sections and TOC | in-page | SideNav.tsx:143-151 | n/a |
| KerEntry | "View" an existing evaluation | evaluation | KerEntry.tsx:244, A:468 | no hash change |
| KerEntry | start run | Run progress | A:466 | none (no cancel, no way out except the header) |
| Run progress | done | KER evaluation | JobProgress.tsx:143, 177; A:477 | no hash change |
| Run progress | auth-failure link | `#/console` | JobProgress.tsx:382 | the hash changes but `view` stays `job`, so the screen does not change |
| Evaluation | delete | KerEntry | A:494 | n/a |
| AOP rail | "← Single KER assessment" | KerEntry or the evaluation | AopRail.tsx:73, A:423 | n/a |
| AOP rail | "New AOP" | AOP entry screen | AopRail.tsx:201, AopWorkspace.tsx:81-84 | n/a |
| AOP workspace | KER open | in-workspace KER view | AopWorkspace.tsx:232, 241 | breadcrumb AopWorkspace.tsx:140-146 |
| AOP workspace | run done | stays in the workspace, reloads the record | AopWorkspace.tsx:174-177 | n/a |
| KE page | logo | Console, KEs tab | A:329 | B |
| KE page | ConsoleMenu | Console tab | A:288-291, 330 | yes |
| KE page | Platform button | KER or AOP | A:331 | yes |
| KE page | method link | Console, Methods detail | KeTab.tsx:362 | "← All methods" goes to the methods list, not the KE |
| Platform dropdown | running job | no link ("keeps going while you browse") | PlatformStatus.tsx:243-248 | n/a |
| Platform dropdown | failed or cancelled job | no link | PlatformStatus.tsx:260-263 | n/a |
| Footer | GitHub, Contact | external, mailto | Footer.tsx:36-41 | n/a |

One-way edges: Landing to Console; start run to Run progress, which has no way back from the progress view; KerEntry to the evaluation, which has no hash; the failure link to `#/console`, which does nothing.

## 3. ENTRY POINTS
- Landing sign-in (LandingPage.tsx:294, 312): sets `view` to console (A:194). A deep link survives sign-in for project, ke and console routes only.
- Token restored on load: the status probe sets `view` to console (A:160).
- Deep links that work: `#/explorer`, `#/project/<id>[/settings]`, `#/project/new`, `#/ke/<id>`, `#/console[/tab|users/id|methods/id|kes]`.
- Deep links that do not work: `#/ker` and `#/aop` on a fresh load show the console, because `view` becomes console (A:160, A:343). The `#/aop/<id>` href on the AOP "Open" anchor (AopAssessmentsPanel.tsx:156, ItemActions.tsx:57) opens the console and ignores the id.
- A finished run (PlatformStatus.tsx:254) opens through `openJob` (A:249-257). A job with neither an AOP kind nor an `evaluation_id` does nothing, but still closes the menu and marks the job seen.
- The Explorer is linked only from the Landing page (LandingPage.tsx:176). By design: owner decision 2026-12-18, it is a public page for logged-out users only, for now. Not a gap.
- The AccountMenu appears only in the app-layout header (A:398). The Console header and the KE header do not have it.

## 4. DEAD ENDS, ORPHANS, STATE LOSS, LABELS

Dead ends and wrong targets
- JobProgress.tsx:382 `href="#/console"` changes only the hash. `view` stays `job`, so nothing visible changes (A:343 requires `view==='console'`).
- `navigate('console')` never sets `view` by itself. Browser Back from `#/ker` to `#/console` leaves the evaluation or entry screen displayed with a hash that does not match. This also applies to the Explorer "Open Ponder" link when `view` is something other than console. Back to a `#/project/...` hash works, because the project route is read from the hash.
- The run-progress view (`view=job`) is reachable only by starting the run. After leaving it there is no way back to the progress view. A running job in the Platform dropdown has no link (PlatformStatus.tsx:243-248).
- `#/project` with no id: ProjectConsole stays on "Loading the project…" forever (ProjectConsole.tsx:98, 124).
- The `routeTab` effect (C:185) accepts `#/console/users`, `#/console/rights` and `#/console/performance` from a non-admin. Only the Performance tab is guarded in the render (C:330). The server refuses the data.
- AopWorkspace reopens the last AOP stored in `localStorage` (AopWorkspace.tsx:41-43). "Assemble an AOP" (A:309, A:448) does not clear it. The entry screen appears only via "New AOP" or when no AOP is remembered.
- PlatformPanel.tsx is not imported anywhere (orphan component).
- Prompt manager is reachable only from SideNav (A:502). PonderDB, the Evidence bank, the Prompt manager and the installation Settings are reachable only from the app-layout SideNav, so only after opening a KER or "Evaluate a new KER". The Console has its own KERs, Evidence and Settings tabs with different content.
- The public demo project page (ProjectConsole.tsx:132) has no inbound link. It is reachable by URL only.
- The Console logo (C:251) is plain text. The app h1 (A:380) and the KE logo (A:329) are clickable but are not links or buttons.
- A KE in a project has no link to its KE page (C:626-628, and the project KE rows).

State lost on back
- Console tab: it is state only (C:151), with no history entry. Leaving to a KER, KE or AOP and returning through "← Projects" remounts Console on the Projects tab. The KE page's "← All key events" returns to the KEs tab (A:324).
- `#/console/<tab>` stays in the hash after the user switches tab through ConsoleNav. A reload then opens the hash's tab, not the tab the user was on.
- Filters, search text and scroll in the KERs, KEs and AOPs lists and in the project list are component state. They are lost whenever the console unmounts (KE page, evaluation).
- The open evaluation, the run and the section are not in the URL (A:106-124). A reload on `#/ker` shows the console.
- After saving a new project, browser Back returns to the blank form (A:299).
- After deleting an evaluation, the user lands on KerEntry (A:494). After deleting a KE, the user lands on the KEs list (KeTab.tsx:262).

Inconsistent labels for the same destination
- Console: tab "Projects"; button "← Projects" (A:384, ProjectConsole.tsx:111); tooltips "Your projects" and "Back to your projects" (A:381, 385); the project-page link "Project: name" (A:394).
- KER list: tab "KERs" (ConsoleNav.tsx:21), "PonderDB" (SideNav.tsx:91) and "Key event relationships" (C:619).
- Evidence: tab "Evidence" (ConsoleNav.tsx:24) and "Evidence bank" (SideNav.tsx:92).
- Settings: tab "Settings" (ConsoleNav.tsx:30), SideNav "Settings" (installation setup, admin only) and AccountMenu "Administration" (AccountMenu.tsx:145, which goes to the Projects tab).
- Starting a KER: "Evaluate a new KER" (SideNav.tsx:201), "New KER assessment" (ProjectConsole.tsx:308) and "Run assessment" (ProjectConsole.tsx:260).
- Opening an item: "Open project →" (C:451), "Open" (ItemActions.tsx:60), "Open assessment" (PlatformStatus.tsx:256), "View" (KerEntry.tsx:247) and "Review" or "Visualise" (ProjectConsole.tsx:261-262).
- Leaving the AOP workspace: "← Single KER assessment" (AopRail.tsx:75). It leads to KerEntry, not to the AOPs list.
- ConsoleMenu button "☰ Menu" (ConsoleMenu.tsx:41). Its panel gives no current-tab marker (`current={null}`, ConsoleMenu.tsx:50).
