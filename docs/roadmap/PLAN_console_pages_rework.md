# Plan: console pages rework

> Superseded in part 2026-12-21: Review and Visualise are one "Open" row action, and the library views are console tabs. See `site_map/site_map_plan.md`, Build status 2026-12-21.

Started 2026-12-18. Four console tabs open pages that leave the console: Projects (the open project,
`#/project/<id>`), KERs, KEs and AOPs. The owner reworks them one at a time. This plan covers the first
round: the project pages, cancelling an assessment, and a collapsible console panel on the KER, KE and
AOP pages.

Simplicity rule (CLAUDE.md): do not overengineer it. If a simpler change meets the requirement and
security, make the simpler change.

## Goals and decisions (owner, 2026-12-18)

1. **Project pages**
   - Load inside the console page, with the console's left panel fixed, instead of leaving the console.
   - Rework the project's internal pages (project console, project settings, new-project form) with a
     real design that matches the rest of the app (console tabs, Methods tab, `frontend/src/design`,
     `app.module.css`, SideNav). `frontend-ux` leads: design note first, then build.
   - Remove "Annotate" from the project's actions.
   - Remove every "Reassess" button from the project pages. Other pages keep theirs. Code that only the
     removed buttons used is deleted.
2. **Cancelling an assessment** must abort at once and must not stop the platform from responding.
   Find the root cause first, then make the simplest fix. Separating the running assessment from
   navigation is the owner's suggestion: the UI may leave and return to a running or cancelled job.
3. **KER, KE and AOP pages**: the console's left panel is hidden, and a button expands it so the user
   can still move to other pages. One shared mechanism, not three copies. It overlays or pushes
   cleanly, closes after navigating, and keeps keyboard access and aria attributes right. Nothing
   else changes on these pages in this round.

Untouched: the owner's tab-order change in `Console.tsx` and `Console.tabs.test.tsx` (Users and Rights,
then Performance last), which this work builds on.

## Design note: project page

Task the page serves: a member opens a project to see what it holds, how far each item has got, who
can read it, and to start or open the next piece of work.

**Shell.** The page renders in the console's main area, left panel fixed, Projects shown as current.
`#/project/<id>`, `/settings` and `#/project/new` stay the addresses (reload and Back land on the same
page). The left panel is the way out; the page keeps a "← Projects" crumb for the person who looks
for it there.

**Hierarchy, top to bottom** (one card each, console `Card`/`Heading`/`SubHeading`, `th`/`cell`
tables, `btn`/`primaryBtn`, no new tokens):
1. Identity: name as the page heading, description under it, then one line of facts: permanent code
   (mono), your role, "you own this project", started-as, sharing badge. Counts follow
   ("2 AOPs, 3 KERs, 1 KE") so the size is known before the tables.
2. Actions: primary "New KER assessment", then "Assemble an AOP", "Export", "Project settings"
   (owner or admin only). A person without assess or export rights sees them disabled, and one line
   of visible text says which rights are missing (the tooltip alone is unreachable by keyboard).
3. Sharing (only for someone who may administer): the project's visibility control, with the
   Evidence-bank notice it already carries.
4. AOPs, then KERs, then KEs: one card and one table each. Columns: item (id chip, title, any
   blocker under it), origin, sharing, rating (the shared `RatingMark`, word always shown), last run,
   actions. Rows scroll sideways inside the card on a narrow screen.
5. Methods for the key events assessed here (unchanged component, restyled card).

**Row actions** (what the server lists stays the rule; the rest is disabled with its reason):
Run assessment (only where the item has not been assessed, or the caller lacks the right), Review,
Visualise, Edit info (custom items only), Export, Share on platform / Make private. No Annotate and
no Reassess on any project page; a stale rating is shown as a blocker line, and re-running is done
from the item's own page.

**States.**
- Loading: a status card "Loading the project…" in place of the cards (never a blank page).
- Error, nothing loaded: an alert card with the server's reason, "Try again" and the crumb back.
- Error after the page loaded (a share change refused): an alert banner above the cards; the data
  stays on screen.
- Empty: each of AOPs, KERs and KEs says what is missing and which button above fills it ("No KER
  assessment yet. Use New KER assessment."), as a dashed `Empty` box, not a bare table.
- Running: the summary carries no job state, so the page does not invent a per-row spinner. A running
  assessment is in the header Platform button, which opens it; the page itself announces "Saving…"
  in a status region and disables the share buttons while a sharing change is in flight.
- Read-only demo (public project, not a member): the existing note, and no action that needs
  membership.

**Settings and new project.** Same shell, one narrow card for the form (Name, Description, Start-as
cards), a second card "Transfer ownership" for the owner. Loading, refusal ("Only the project owner
may change these settings") and error states use the same status and alert cards.

## Console menu on the KER, KE and AOP pages

One component, `ConsoleMenu.tsx`, places a "Menu" button in the page's top bar. The button opens the
console's own left panel (`ConsoleNav.tsx`, the same component the console uses) in a native modal
`<dialog>`. Choosing a tab closes the dialog and opens the console on that tab (`#/console/<tab>`).

## Cancel: root cause and fix

Traced 2026-12-18 and reproduced in tests before the fix.

- **Root cause: synchronous work on the event loop.** Jobs run as FastAPI background tasks on the
  one event loop. `_reassess_body` (`backend/api/app.py`) called the synchronous `derive_ratings` and
  `run_topics` directly, and `_run_download_job` called the 50 MB AOP-Wiki download and its XML parse
  directly. Each held the loop for seconds to minutes, so the cancel request, the job stream, `/jobs`
  and every page request queued behind it: the platform stopped responding. Reproduced: with a model
  call held in flight, `GET /jobs/{id}` took 20.01 s (the whole hold). The `/evaluate`, AOP KER and
  AOP derive jobs already used `asyncio.to_thread`; re-assess and the download had been missed.
- **Second defect: a cancel was overwritten.** `assess()` and `fetch_full_texts` return quietly on
  cancel, after which `/evaluate` and retry-unread saved the partial record and set status `done`
  over `cancelled`. In `/evaluate` the one later check sat inside an `except Exception` that
  swallowed `JobCancelled`. Re-assess and the two AOP bodies had the same race at their last step.
- **Fix (no new machinery).** The blocking calls run through `asyncio.to_thread` (also
  `_resolve_ker_inputs`, which can make a REST call). Each job re-checks the cancel flag after its
  long steps and before any final `done` write, and a cancelled job ends as `cancelled` without
  saving. AOP work the engine had already saved is kept.
- **Cancel aborts the job.** The job's cancel check travels on the run meter bound to the model
  client, so every call through `gated_generate` sees it (also in the thread pools). Retry pauses,
  the wait for a gate slot and the wait for the reply poll it every 0.25 s and raise `JobCancelled`.
  A reply that comes after the stop is discarded (not counted, not saved) and the gate slot is
  released at once. Only the provider call itself is abandoned, not killed: it ends in a daemon
  thread when its own HTTP timeout expires.
- Tests: `tests/unit/test_cancel_responsive.py` (re-assess, AOP KER, `/evaluate`, retry-unread,
  download). Each failed before its fix, except the AOP KER case, which guards a path that was
  already correct.

## Order of work

1. `frontend-ux` writes the design note above, then builds item 1 (owns `App.tsx`, `Console.tsx`,
   the `Project*.tsx` components and their tests).
2. In parallel, `performance-optimizer` traces the cancel root cause and fixes it (owns `backend/` and
   `tests/unit/`; frontend changes are reported, not made, to keep file ownership disjoint).
3. After item 1, `frontend-ux` builds item 3 (shares `App.tsx` and `Console.tsx` with item 1, so it
   runs second).
4. Review: `react-reviewer` and `a11y-architect` on the frontend, `fastapi-reviewer` on the cancel fix.
5. `doc-updater` corrects documentation that no longer holds (project console walkthrough, plan).

## Tests

- Frontend: `npx tsc --noEmit` and `npx vitest run` in `frontend/`. Project page rendered inside the
  console with the left panel present; no Annotate and no Reassess on project pages; the collapsible
  panel on the KER, KE and AOP pages opens, navigates, closes, and carries `aria-expanded` and
  `aria-controls`.
- Backend: a cancel returns at once while a model call is in flight, and another request is served
  meanwhile. No real model or network calls. Existing `tests/unit/test_aop_cancellation.py` and the
  concurrency tests stay green.
- Full suite once at the end. Known flake: `tests/unit/test_query_builder.py` and
  `test_review_endpoint.py` fail in the full run but pass alone.
