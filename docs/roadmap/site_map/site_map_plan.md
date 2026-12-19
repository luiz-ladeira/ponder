# Ponder site map: review and plan

Date 2026-12-18. Facts: `routes_facts.md` (checked against the source, two small corrections noted there). Figures: `site_map_current.svg/png` and `site_map_proposed.svg/png`.

## Summary

Getting into a page is easy. Getting back is not. Every page that opens from a console tab leaves the console, and every way back lands on the Projects tab, whatever tab you came from. The tab you were on, the filters and the scroll are lost, because the tab is not in the address.

Six links lead nowhere or are missing today: the "Console" link on the run-progress page, a running job in the Platform menu, the key events listed in a project, and the AOP, KE and KER pages, which do not link to each other. A running assessment can be reached only once, from the page that started it. A reload on a KER or AOP page shows the console.

The owner's rework already fixes two things: project pages load inside the console, and the KER, KE and AOP pages get a collapsed left panel with an expand button. The plan below keeps those decisions and adds a few small link fixes. No new features.

![Today](site_map_current.png)

## Findings, ranked by cost to the user

| # | Finding | Who it hurts | Fix (one line) | Links to |
|---|---|---|---|---|
| 1 | Back from a KER, KE or AOP page always lands on Projects. Tab and filters are lost. | Returning member, admin | Write the console tab in the address on every tab change; the page's back link returns to the tab it was opened from | the origin tab |
| 2 | A running assessment cannot be reopened. The Platform menu shows it with no link, and the run page is reached only by starting it. | First-time and returning member | Give the running row an "Open" link to the run page | Run progress |
| 3 | The AOP workspace, the KE workspace and the KER workspace cannot be moved between. A KER opens only inside the AOP (not in the address); the workspace has no link to the KE workspace; the KE workspace and the KER workspace do not link to their AOPs. | AOP assessors, returning member | Two-way links: the workspace opens its KE or KER, and the KE workspace and KER workspace list their AOPs as links. Back returns to the same AOP, KER, screen and tab | KE workspace, KER workspace, AOP workspace |
| 4 | The open KER workspace, AOP and run are not in the address. A reload on them shows the console, and browser Back leaves a screen that does not match the address. | All | Put the evaluation and AOP id in the address (`#/ker/<id>`, `#/aop/<id>`) and read it on load | KER workspace, AOP workspace |
| 5 | An AOP opened from a list or link can show another AOP: the workspace reopens the last one remembered and ignores the id. | Returning member | Open the AOP that was clicked | AOP workspace |
| 6 | Key events in a project have no link to the KE workspace; the row buttons open the first parent KER instead. | All, task "find a key event" | Link the KE row and chip to its KE workspace; remove the wrong target | KE workspace |
| 7 | The "Console" link in the run-failure notice changes the address but not the screen. | Member whose key failed | Use the same handler as the header "Projects" button | Console, Projects tab |
| 8 | AOP workspace "← Single KER assessment" goes to KER entry, not to the AOPs list or the project. | Returning member | Replace by a back link to the origin | AOPs tab or Project page |
| 9 | PonderDB, Evidence bank, Prompt manager and installation Settings are reached only from the side menu of a KER page, and duplicate the console tabs under other names. | First-time member, admin | Link them from the KERs, Evidence and Settings tabs, and use the tab names. Owner to decide whether to merge them later | Library views |
| 10 | The Explorer is for logged-out visitors only (owner decision, for now), but a signed-in user who opens `#/explorer` sees it, and its logo and "Open Ponder" can lead to a console view. | Returning member | Send a signed-in user to the console (replace the history entry); for a logged-out user the logo and "Sign in" go to Landing only | Console (signed in), Landing (logged out) |
| 11 | One destination, several names ("Projects", "Evaluate a new KER", "New KER assessment", "Run assessment", "Open", "View", "Review"; "Administration" opens Projects; Platform is both a tab and a button). | First-time member | One name per destination (table below); the three item pages are called KE workspace, AOP workspace and KER workspace everywhere in the interface (labels, headings, buttons, breadcrumbs); rename "Administration" and the Platform tab | all |
| 12 | The KE workspace header has no account menu, About or sign-out; each full page has its own header. | All | The shared collapsed-panel header from the rework covers it; check once built | KE workspace |
| 13 | Methods link from a project or KE: "← All methods" returns to the list, not to the page you came from. | Returning member | Back returns to the origin (browser history) | Project page, KE workspace |
| 14 | Small faults: `#/project` with no id loads forever; after saving a new project, Back shows the blank form; a non-admin can open `#/console/users`; the console logo is plain text. | Few | Show the Projects list; replace the history entry; guard the admin tabs; make the logo a link | Projects tab |

Judged by role. First-time member: 2, 9, 11. Returning member: 1, 3, 4, 5, 8, 10, 13. Admin: 9, 14. Tasks: open my project (works, 2 clicks); start an assessment (works, but finding 2 afterwards); check a running run (fails, 2); find a key event (works from the KEs tab, fails from a project, 6); look at methods (works, 13). Move between an AOP and its KEs and KERs: fails (3).

## Proposed wiring

![Proposed](site_map_proposed.png)

## Page to page (proposed)

"Back" is the way out. Pages with a collapsed panel also have the panel button, which opens every tab.

| Page | Links to | Back to |
|---|---|---|
| Landing | Explorer, Console (sign in) | n/a |
| Explorer (logged-out only, for now) | Landing (logo, "Sign in") | Landing |
| Console tabs (left panel) | every tab, Project page, New project, KER workspace, AOP workspace, KE workspace, Library views, API docs (new tab) | n/a |
| Project page, settings, new | KER entry, AOP workspace, KER workspace, KE workspace, Methods | Projects tab |
| KER entry | Run progress, KER workspace, Library views | origin (Project page or KERs tab) |
| Run progress | KER workspace when done | origin; reopened from the Platform menu |
| KER workspace | KER entry, Library views, each of its AOPs (AOP workspace) | origin: tab, or the AOP it was opened from |
| AOP workspace | its KERs (KER workspace) and KEs (KE workspace), Project page | origin: AOPs tab or Project page; from a KE or KER, the same AOP and KER |
| KE workspace | Methods, each of its AOPs (AOP workspace) | origin: KEs tab, or the AOP it was opened from |
| Library views | KER entry | KERs, Evidence or Settings tab |
| Platform menu (header) | KER workspace, AOP workspace (finished), Run progress (running) | closes in place |

One name per destination: **Projects**, **KERs** (not PonderDB or "Key event relationships"), **Evidence**, **New KER assessment** (not "Evaluate a new KER"), **KE workspace**, **AOP workspace** and **KER workspace** for the three item pages, **Open** for every list row, **Platform** for the header menu and **Platform health** for the tab.

## Build order

Steps 1 to 3 are not blocked by the rework. Steps 4 to 9 touch `App.tsx` and `Console.tsx`, so they follow the rework round.

1. Fix the failure-notice link (7). Test: the click shows the console.
2. Link running jobs in the Platform menu to the run page (2). Test: start a run, leave, open it again.
3. Link KE rows to the KE workspace and drop the wrong target (6). Test: click a KE in a project and land on its page.
4. Write the console tab in the address and use it for Back (1, 8, 13). Test: KERs tab, open one, Back, same tab and filter.
5. Put evaluation and AOP ids in the address; open the AOP that was clicked (4, 5). Test: reload on both.
6. AOP, KE and KER links, both ways (3). The address carries the AOP, the screen and the open KER: `#/aop/<id>/<screen>` and `#/aop/<id>/ker/<ker_id>`. The workspace lists its KEs as links to `#/ke/<id>`; the KE workspace and KER workspace show their AOPs as links to `#/aop/<id>`. Every move adds a history entry, so Back returns to the same AOP, KER, screen and tab. Test: open an AOP, open a KER, open a KE from it, press Back twice, and land on the AOP with the same KER; reload on each address. Depends on step 5 and on the rework of `App.tsx` and `Console.tsx`.
7. Rename by the table (11), including the three workspace names in every label, heading, button and breadcrumb; link Library views from the tabs (9); Test: a search of the interface text in the source finds none of "KE page", "KER evaluation", "Single KER assessment", "Evaluate a new KER" or "PonderDB".
8. Explorer for logged-out visitors only, for now (10): a signed-in user opening `#/explorer` goes to the console with the history entry replaced; its logo and "Sign in" go to Landing. Test: signed in, open `#/explorer`, land on the console, Back does not loop; logged out, the page shows as now. The owner may revisit this rule.
9. Small faults (14) and a final check of the KE header (12).

Open question for the owner: should Library views become tabs, so the second layout can go? This plan only links them.
