# Site map and navigation audit, 2026-12-21

Scope: the working tree of `main` (HEAD `5118a25` plus uncommitted edits) and the planned redesign in `PLAN_uncertainty_statements.md`. The audit itself was read-only. The fixes came afterwards the same day; see "Status after the fixes" (frontend `tsc` clean, 811 tests passing). Four reviewers read the source (route graph, usability, accessibility, router correctness). Nothing was run in a browser, so every finding comes from reading code. Paths are under `frontend/src`.

![Site map today](site_map_current_2026-12-21.png)

## Summary

The structure is sound and much better than the 2026-12-18 review. Every item has an address that survives a reload (`#/ker/<id>`, `#/run/<id>`, `#/aop/<id>[/screen|/ker/<k>]`, `#/ke/<id>`, `#/project/<id>`, `#/console/<tab>`). The console tab is in the address, back links name their origin, the old library views are tabs, and redirects use `replace`, so no loop was found. The uncommitted frontend edits (Performance tab, charts, `AopAssessment`, `api.ts`) do not touch navigation.

What is left falls in four groups:

1. **One real fault:** a KER address with an unknown id, or an id from another project, loads forever.
2. **Item links still run one way.** The planned redesign closes only one direction.
3. **Two headers and three homes for settings.** The console header lacks the account menu and project switch.
4. **The planned Methods stage has no place yet** in the run page and the KE page.

Accessibility has two High gaps: no skip link, and focus is pulled out of the tab list on every tab click.

## What was fixed since the earlier reviews (read in code)

Reload on a KER, AOP, KE or run page; a running job opens its run page; the run-failure link; the tab in the address; AOP rail links to KEs; AOPs from another project ask before switching; one "Open" action; back labels name the real origin; admin tabs are guarded by address; the Explorer bounces signed-in users; old library addresses redirect.

## Findings, ranked

| # | Sev | Finding | Evidence | Who it hurts | Simple fix |
|---|---|---|---|---|---|
| 1 | High | `#/ker/<unknown or other-project id>` shows the loading state forever. The two requests have no `.catch`. AOP and run addresses handle this. | EvaluationPanel.tsx:446-459 | Bookmarks, stale links, a second user on the same hash | Add an error state with a link to the KERs tab, as `RunPage` does for "gone" |
| 2 | High | Item links are one way. The KE workspace names its AOPs and KERs as plain text (KERs) or links (AOPs). The KER workspace links its AOP but not its KEs. The plan adds KER to KE only. | KeTab.tsx:92-95; EvaluationPanel.tsx:1538; plan 4.7 | Returning member moving AOP, KE, KER | Render `partOf` as links to `#/ker/<id>` and `#/aop/<id>`; show the KE chips in the KER header |
| 3 | High | Two shells. The console header has Platform, About, Docs, Logout only. Workspaces add Back, Project, Account, Menu. Project switch and API-key shortcuts exist only inside a workspace. | Console.tsx:268-288; App.tsx:433-465 | Everyone | Use one header component, with `AccountMenu`, in both |
| 4 | High | Settings have three homes: the AccountMenu (key, password), the Account tab, the Settings tab. The admin-only AccountMenu button reads "Projects" and duplicates the logo. | AccountMenu.tsx:138-147; ConsoleNav.tsx:43-46 | First-time member, admin | AccountMenu links open the Account and Settings tabs; delete the "Projects" button |
| 5 | High | No skip link anywhere. Console users tab through up to 12 tabs before the content. | grep "skip": none | Keyboard users (WCAG 2.4.1) | One "Skip to main content" link per shell; `id` and `tabIndex=-1` on each `<main>` |
| 6 | High | Focus moves to `<main>` on every tab change, including a keypress on a tab in the list. The user loses their place in the nav. | Console.tsx:200; App.tsx:269 | Keyboard users (2.4.3, 3.2.2) | Skip the focus move when focus is already inside the nav |
| 7 | High, planned | The KE and Methods stage runs inside the KER job. `RunPage` leaves as soon as the verdict is done, so the user lands on a KE page whose content is still arriving. | plan 4.2; RunPage.tsx:31 | Anyone starting a run | Mark the verdict done first; show the stage as a status line on the run page and a "still being completed" state on the KE page |
| 8 | Med, planned | Methods will live in three places (Methods tab, KE section, KER block). Method links leave the KE page and "back" goes to the list. | KeTab.tsx:219, 461, 484 | Users reading a method's evidence | Say in the plan that the catalogue is the one detail page; open it with back label "← KE <id>" (`ORIGIN_KEY` exists) |
| 9 | Med | Late replies overwrite the screen. `EvaluationPanel` and `ProjectConsole` have no stale-reply guard and are not keyed by id. Back from `#/ker/B` to `#/ker/A` can show B's data under A. | EvaluationPanel.tsx:445-463; ProjectConsole.tsx:100-107; App.tsx:418, 615 | Fast clickers, Back and Forward | `let live = true` in each effect; `key={evalId}` and `key={pid}` |
| 10 | Med | The AOP switch dialog does not ask again after sign-in or a project change while on `#/aop/<id>`. | AopSwitch.tsx:21-31 | Signed-out deep link; project switch | Add `signedIn` and the active project id to the effect deps and to the workspace `key` |
| 11 | Med | Back to a bare `#/console` leaves the previous tab showing under an address that names none. | Console.tsx:163, 193 | Browser Back users | `else if (!routeTab) setTab('projects')`, after checking the user drawer case |
| 12 | Med | Page titles are generic. Every console tab reads "Console · Ponder"; items do not name themselves. `ConsoleMenu` is given `current={null}`, so the menu marks no current tab. | App.tsx:85-88, 267; ConsoleMenu.tsx:46 | Everyone with several tabs; screen readers (2.4.2, 2.4.8) | Add the tab name and item id to the title; pass the real tab to the menu |
| 13 | Med | Navigation is made of `<button>`s (tabs, Open, Platform Open), so open in new tab and copy link do not work. | ConsoleNav.tsx:89; Console.tsx:479 | Everyone | Use `<a href>` with a click handler, as the Users "Edit" link already does |
| 14 | Med | The Platform popover is a `role="dialog"` with no focus move, no Escape and no focus return. | PlatformStatus.tsx:313 | Keyboard users (4.1.2) | Reuse `useDialog` or `useMenuDismiss` |
| 15 | Med | Landmarks: the Explorer, the "Connecting" screen and the key gate have no `<main>`; the KER, AOP and console `<main>` have no name. | App.tsx:282, 297, 366, 541; Console.tsx:299 | Screen readers (1.3.1) | Wrap and name them; `role="status"` on "Connecting" |
| 16 | Med | A pasted link or a new tab has no stored origin, so the back label is "← Projects" whatever the item. The key gate replaces the screen with no address; Back leaves the app. | App.tsx:78-83, 200-205, 363-383 | Link recipients; first-time member | Label the fallback by item kind ("← Key events"); show the key gate as a banner on the entry page |
| 17 | Med | Section state is not in the address: the KER section, the KE section, the AOP KER section. A reload returns to the first section. | App.tsx:171, 181; AopWorkspace.tsx:52 | Returning member | Optional. Do it only if users report it |
| 18 | Low | Several smaller faults, listed below. | | | |

Low items:

- `pushedDrawer` can go stale, so closing the user drawer may call `history.back()` out of the app (Console.tsx:168-180).
- A finished job with no `evaluation_id` does nothing when clicked in the Platform menu (App.tsx:351-361). Send it to `#/run/<id>`, which explains why it ended.
- The AccountMenu project `<select>` navigates on every arrow key (AccountMenu.tsx:124). Add an "Open" button.
- The run page "console" link sets two hashes: the handler, then the anchor default (JobProgress.tsx:359). Add `preventDefault`.
- Local mode shows the Explorer for one frame before the bounce (App.tsx:276).
- The Platform menu has no link to Platform health for admins.
- Small targets under 24 px: the Platform clear "×", SideNav and AopRail "Edit", ToC entries (WCAG 2.5.8).
- Orphans: `PlatformPanel.tsx`, `AopChain.tsx`, `CoverageDonuts.tsx`, `components/legacy/AboutPanel.v0.2.0.tsx`; the `#/console/kes` alias has no link.

## Status after the fixes

Checked in the code of the working tree on 2026-12-21, after the navigation fixes. The table above stays as the record. Nothing was run in a browser. "Fixed" means the code shows the change named; "Partly" and "Not done" say what is still open.

| # | Status | What changed, or why not |
|---|---|---|
| 1 | Fixed | A 404 from `/api/evaluation/:id` shows "This assessment is not available." with a link to the KERs tab (EvaluationPanel.tsx:445-470, 592-595). Other failures show the error with "Try again" (EvaluationPanel.tsx:598-603). |
| 2 | Partly | The KE workspace links each KER to its latest record (KeTab.tsx:377-379, aopLinks.tsx `KerRefs`). The KER header links to its upstream and downstream KE (EvaluationPanel.tsx:635-637). The `partOf` text in the console list stays plain text, because it is a list label and a search field. |
| 3 | Partly | The console header now shows the account menu, with the project switch, in place of Logout (Console.tsx:303, App.tsx:571). The two headers are still separate components (Console.tsx:292-304, App.tsx:488-511). |
| 4 | Fixed | AccountMenu has no key or password forms. "Set/Change API key" and "Change password" go to the Settings and Account tabs (AccountMenu.tsx:127-130). The "Projects" button is gone. |
| 5 | Fixed | SkipLink in the console shell (Console.tsx:287), the KE and KER/AOP shells (App.tsx:535, 597), the Explorer and the Landing page. Each `<main>` has `id="main"` and `tabIndex={-1}`. |
| 6 | Fixed | Focus is not moved when it is already inside a nav (Console.tsx:217; App.tsx:309-310). |
| 7 | Not done | Decided 2026-12-22 (verdict first), not built. It waits for WP 7a: the backend has no stage status field, and the frontend has no "still being completed" state (grep finds none). The per-record `complete` and `incomplete_reason` flags cannot stand in, because they are also false for a finished run with failed topics and for a KE with no record. |
| 8 | Partly | Decided 2026-12-22 and built in the frontend. The method link on the KE page (KeTab.tsx:465) writes the current hash under `ORIGIN_KEY` on a plain click; the href is unchanged, so open-in-new-tab still works. `MethodsPanel.tsx:109-113` reads it and labels the way back "← KE <id>" when the origin is a KE, and returns there. Other origins and direct loads keep "← All methods". Known edge, not fixed: AOP, then KE, then method, then back to KE, then back: the AOP back link returns to that KE until a console tab is visited. The fix would be in `App.tsx` (outside this item's files). |
| 9 | Fixed | Late replies are dropped by a `shownId` check in EvaluationPanel.tsx:445-487 and ProjectConsole.tsx:101-109. Keys: `key={evalId}` (App.tsx:674) and `key={pid}` (App.tsx:472). |
| 10 | Fixed | The AopSwitch effect depends on the user and the active project (AopSwitch.tsx:31). The AOP workspace is keyed on them (App.tsx:610). |
| 11 | Fixed | A bare `#/console` opens Projects (Console.tsx:202). |
| 12 | Partly | Titles name the tab or item (App.tsx:104-117). The console tabs carry `aria-current` (ConsoleNav). `ConsoleMenu` now gets the current tab (App.tsx:453), but it is rendered only in the workspace header, which never shows on the console route, so it marks no tab. |
| 13 | Fixed | Console tabs (ConsoleNav.tsx:94-95) and the project Open (Console.tsx:499) are `<a href>`. Plain left clicks are handled in the app; modified clicks go to the browser. |
| 14 | Fixed | PlatformStatus uses `useMenuDismiss` (PlatformStatus.tsx:246): Escape, outside click and focus return. The trigger has `aria-haspopup` (line 299). |
| 15 | Fixed | `<main>` on the Explorer and Landing pages (ExplorerPage.tsx:60, LandingPage.tsx:186). Key gate in a named `<main>` (App.tsx:415). "Connecting" has `role="status"` (App.tsx:332, 359). KER, AOP and console mains are named (App.tsx:600, Console.tsx:319). |
| 16 | Partly | The back label falls back to the item's kind (App.tsx:83-91). The key gate still replaces the screen with no address (App.tsx:412-428). The banner on the entry page is not built. |
| 17 | Not done | Skipped by the owner. Section state is still local (App.tsx:199, 215). |
| 18 | Partly | Fixed: the `pushedDrawer` reset (Console.tsx:186); a finished job with no evaluation opens its run page (App.tsx:399-409); the account project Open button; the JobProgress `preventDefault` (JobProgress.tsx:362); 24 px minimum on the SideNav, AopRail and Platform clear targets. Not done: the Explorer flash in local mode (session.ts:324 starts `authEnabled` as true); the Platform health link for admins; the orphan files (PlatformPanel.tsx, AopChain.tsx, CoverageDonuts.tsx, legacy/AboutPanel.v0.2.0.tsx are still present); `#/console/kes` still has no link. |

## Owner decisions, 2026-12-22

| Open point | Decision |
|---|---|
| 7. Run page and the KE and Methods stage | Verdict first: the run page marks the verdict done and opens the KER. The stage shows as a status line and a "still being completed" state on the KE workspace. Not built: waits for WP 7a (see Status row 7). |
| 8. Method detail | The Methods catalogue is the one detail page. KE method links open it with back label "← KE <id>". Built in the frontend (see Status row 8). |
| KER workspace side panel without "New KER assessment" and "Assemble an AOP" | Accepted. Menu and the console tabs cover it. |
| Explorer banner landmark (needs `explorer/engine.ts`), `ConsoleMenu` marking no tab on the console route, Explorer flash in local mode | Left as known open points. |

## Stale documentation

- `site_map_plan.md` says Cancel on an AOP switch goes to `#/console/aops`. The code goes to `#/console/aop` (AopSwitch.tsx:40), which is the real tab. The doc is wrong.
- The plan says the KER workspace side panel keeps "New KER assessment" and "Assemble an AOP". `SideNav` has neither (App.tsx:562-579). From a KER workspace, starting a new assessment now needs Menu, then the KERs tab. Decided 2026-12-22: accepted as it is.
- Both site-map documents say "uncommitted". The navigation files are committed.
- `routes_facts.md` is superseded in most rows. Use the table in this audit instead.

## Test gaps

No test covers: `#/ker/<unknown id>` (finding 1); a deep link kept through sign-in; fast A to B address changes (9); a project switch while on a project or AOP page; the AOP ask after sign-in (10); Back to a bare `#/console` (11); a drawer opened by link, then closed.

## Suggested order

1. Findings 1, 9, 11 and the `preventDefault` low item. Small, and each is a real wrong screen.
2. Findings 5 and 6. A skip link and the focus rule.
3. Findings 3 and 4, together. One header, one place per setting.
4. Finding 2, before the KE and KER page work in WP 4 and 7d, so the redesign is built on two-way links.
5. Findings 7 and 8 belong in the plan before WP 7a and 7d start.
6. Titles, landmarks, links instead of buttons (12 to 15), then the rest.

## Not verified

Nothing was run in a browser. The last build report's list of untried items still stands (dialog focus, handle dragging, `location.replace` with Back and Forward, EventSource reconnect, screen-reader output). The accessibility reviewer did not measure focus-ring contrast. One of its notes about `SideNav` and `aria-current` contradicted its own "verified OK" list, so it is left out.

Diagram source: `build/build_audit_map.py` (fails if edges overlap or cross a node or label).
