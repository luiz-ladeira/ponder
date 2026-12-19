# Resume: project console (written 2026-12-15)

## Where things stand
All work is committed on branch `project-console` (worktree
`/home/ladeira/ponder_dev/ponder-project-console`), head `8b6ceef`. Steps 1–8 of the roadmap are built and
reviewed; review findings are fixed. Tests: backend 1717 passed / 1 failed (known XSD line-ending test, passes
in the main repo), frontend 304 passed, `tsc --noEmit` clean. Nothing is half-done.

Status detail: [PROJECT_CONSOLE_STATUS.md](PROJECT_CONSOLE_STATUS.md). Plan: [PLAN_project_console.md](PLAN_project_console.md).
Walkthrough: [UX_project_console_walkthrough.md](UX_project_console_walkthrough.md).
Decisions waiting on you: [OPEN_DECISIONS.md](OPEN_DECISIONS.md).

**Update 2026-12-16 (evening):** rebased onto `merge-2026-12-11` (backup ref
`refs/ponder/project-console-before-rebase`), migrations renumbered 33 to 36 with `dbs=`, data dictionary
regenerated. Ready for review and merge; the owner moves `merge-2026-12-11`.

**Update 2026-12-16 (earlier):** security fixes (PC-8, PC-9), AOP overrides (PC-5) and the ten KE-gap additions are built
(backend 1734 passed, 1 known XSD failure; frontend 306 passed, before the rebase). Only PC-7 (ontology list) is open
on the console side; QL-1 to QL-9 (quotes and licences) are open on the split side.

## Rules to keep
- The main repo (`/home/ladeira/ponder_dev/ponder`, branch `split-db-step1-reviewer-identity`) holds ~160 uncommitted
  files from the database-split session. Never write, stash, check out or commit there, except docs under
  `docs/roadmap/` which are untracked and shared.
- Keep it simple: do not overengineer; elegant and functional, within the requirements and security.
- Untracked and never staged in the worktree: `frontend/node_modules` (symlink to the main repo's) and `start.sh`
  (line endings).

## How to work in the worktree
- Git from WSL needs the worktree's own metadata dir because its `.git` file holds a Windows-style path:
  `export GIT_DIR=/home/ladeira/ponder_dev/ponder/.git/worktrees/ponder-project-console GIT_WORK_TREE=/home/ladeira/ponder_dev/ponder-project-console`
  and `git -c safe.directory='*' -c core.autocrlf=false ...`.
- Edit files with the Edit tool (files are CRLF; a Windows-Python string replace on `\n` silently does nothing).
- Backend tests: from WSL, the shared venv, `pytest tests/unit -q`. Frontend: `npx vitest run` and `npx tsc --noEmit`
  in `frontend/`.

## Tomorrow, in this order
1. Read [OPEN_DECISIONS.md](OPEN_DECISIONS.md) and answer PC-1 to PC-12 (most have a recommended default; "go with
   the recommendations" is enough).
2. Quick wins that need no decision, if you want them: PC-8 (scope strategy-preview routes) and PC-9 (bind
   override reviewer to the caller). Each is a small backend change plus a test in `tests/unit/test_project_privacy.py`.
3. Done 2026-12-16: the rebase onto the split, migration numbers 33 to 36 with `dbs=`, conflicts resolved.
4. Run the app and walk the flow once by hand (sign in, create a project, author a custom KE/KER, run, flip sharing, open the demo project; Annotate and Reassess left the project page on 2026-12-18) and note any rough edges.
5. Update `Roadmap_Ponder.md` as items close, and open a PR when you are happy.
