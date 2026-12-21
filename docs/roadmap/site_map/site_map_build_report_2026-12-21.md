# Console unification and navigation: build report, 2026-12-21

Owner decisions of 2026-12-21, built on top of the status above. Uncommitted. Nothing was exercised in a real browser: each item has a vitest or pytest test, and the last list says what is still untried.

| Item | Status | What was done |
|---|---|---|
| Explorer for logged-out visitors only | Done | A signed-in user, and local mode (no sign-in), is sent to the console with the history entry replaced. Nothing in the signed-in app links to the Explorer. New test for local mode in `App.guards.test.tsx`. |
| AOP from another project | Done | AOP links in the KE and KER workspaces, and a direct load of `#/aop/<id>`, ask "This AOP is in project X. Switch to it?" with Cancel and "Switch to X". Cancel on a link does nothing; Cancel on a direct load goes to `#/console/aops`. The console AOPs tab and the Platform menu still switch without asking, because the person chose the row. The record rule is unchanged (active project's record, then latest version). Records already have unique ids, so there is no data-model change. |
| Review and Visualise as one "Open" | Done | One "Open" row action. A KER row with no assessment shows Open disabled, with the reason. Server side, see Rights. |
| "Evidence" replaces "Evidence bank" | Done | In the interface and in the server's sharing notice ("shared in Evidence"). A source test rejects "Evidence bank". Other server messages still say "bank" (owner to decide). |
| Runs have an address | Done | `#/run/<job id>`: reload, Back, Forward and bookmarks return to the run. A finished run opens its KER or AOP workspace; an ended run says why; an unknown run says it is no longer available, with a link to the KERs tab. After a restart the server finds the run through its `run_usage` row, for the owner or an admin. Retry is disabled after a reload, with the reason on screen. `#/run` with no id goes to the KERs tab. Retry-unread jobs are not metered, so their address returns not found after a restart. |
| KERs and library views as tabs | Done | The full-page library views are retired and their panels are console tabs (table below). One layout, one left panel. |
| Prompt manager tab | Done | Console tab `#/console/prompts` for all users, in the section with Account and Settings. Read-only for everyone, admins included: the backend has only GET routes. Search queries stay editable in KER entry. |
| Console left panel width | Done | Drag handle on the right edge of the panel. Arrow keys resize; Home or double-click resets; End sets the maximum. 180 to 420 px, default 212, stored in localStorage `ponder.consoleNavWidth`. No handle in the narrow strip or the Menu dialog. The KER workspace side panel uses the same handle. |

## Retired views and where each feature lives

| Retired view (side menu of a KER page) | Now |
|---|---|
| PonderDB | KERs tab: same panel; admins also edit. |
| Evidence bank | Evidence tab: same panel; admins also get the paper-design review and the claim review queue. |
| Prompt manager | Prompt manager tab, read-only. |
| Installation Settings | Settings tab: the same wizard for admins, KeyStep for other users. "Return to app" goes to the Projects tab. |

The old addresses `#/database`, `#/statements`, `#/prompts` and `#/settings` redirect to `#/console/ker`, `/statements`, `/prompts` and `/settings`. The KER workspace keeps its side panel (sections, table of contents, New KER assessment, Assemble an AOP); its Menu button opens the console tabs.

## Rights

Found: the server action list had "review" (validate) and "visualise" (read) as two row actions. Changed: the action list only. `open` now needs the read right; `review` and `visualise` are removed. No route right changed, and `backend/api/policy.py` is untouched. The KER graph (`GET /evaluation/{id}/graph`) still needs export, as before. Tested: a read-only member can open an item, but cannot validate, reassess, override or add notes.

## Not tried in a real browser

- Native dialog focus and Escape on the switch confirmation.
- Dragging the panel handle with a pointer, and the 24 px hit strip.
- `location.replace`, and Back and Forward across the Explorer and run addresses.
- EventSource reconnect on reload of a running job.
- Screen-reader reading of the disabled-button reasons.
- The SideNav edge after removing `overflowX: hidden`.

Test counts (run by the main session): frontend 68 files, 649 tests passing, tsc clean; backend: see the final line below.


## Proposed site map

![Proposed site map](site_map_proposed.png)
