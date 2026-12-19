# Projects and the project console: UX walkthrough, implementation plan, roadmap entry

*2026-12-18: the project page no longer has Annotate or Reassess row actions, so the action lists below are superseded; see [PLAN_console_pages_rework.md](PLAN_console_pages_rework.md).*

## Context
The owner wants the signed-in experience organised around projects: land in the app console, create a project
on a settings page (AOP-first or KER-first), and work from a project console that lists the project's AOPs,
KEs and KERs with every action (assess, annotate, reassess, review, visualise, edit, export). Custom content
is private by default. A DB-split is in progress in the working tree (107 modified files, ~45 untracked);
this work must sit on top of it. A read-only survey (8 agents + critic) compared R1-R9 with the code, the
uncommitted edits and the docs.

## Owner decisions (2026-12-15, this session)
1. **Any approved user may create a project** (reverses OD-02). Creator becomes owner. **Roles are per project**
   (a user can be full in one, read-only in another), which the rights model already does.
2. **Sharing = private | platform**, both editable only by members with full access. **Public stays**, but only
   as a read-only **demo project** (no run, no edit), set by a tool admin, with **all user data anonymised**.
3. **Custom KE/KER/AOP and their extracted statements never enter the Evidence bank** or cross-project reuse
   unless the owner explicitly shares that item. Supersedes NP-07 / OD-P2-05 for custom entities.
4. **"Annotations" = three things, all feed reassessment**: (a) ontology-term annotations with script-based
   annotators that suggest via autocomplete, user picks the ontology from a fixed dropdown; (b) rating overrides
   (exist); (c) free-text notes on items.

## What the survey found (reuse vs gap)
Already there (reuse):
- `projects`, `project_members` (full/curator/read_only matrix), `project_items`, `evaluation_projects`,
  `membership_requests`; `GET /projects/{id}/items`, `/aops`, `/members` (project_items_routes.py:63-146).
- Visibility model + middleware (api/visibility.py), `PATCH /projects/{id}/visibility` (administer = full),
  `PATCH /evaluation/{id}/visibility` (assess = full), audit rows; `ProjectAopControls.tsx`
  (`VisibilityControl`, `VisibilityBadge`) written but **not mounted anywhere**.
- Both engines and their triggers: KER (`/evaluate`, reassess, review, validate, export), AOP (`/aop/evaluate`,
  `/aop/author`, per-KER assess), AopPathway/NetworkGraph/KerFigure visualisation (mostly uncommitted),
  `AopEditPanel.tsx` (unmounted), export menus, rating overrides.
- Allocators for `PK`/`PR` canonical ids of authored KE/KER (entity_ids.py, `mint_canonical_id`); split-db
  per-file allocator tables (uncommitted).
- Uncommitted work that is a prerequisite, not a feature: split-db steps 1-4, reviewer id bound to caller
  (needed so private names/votes are trustworthy), secrets store, licence/full-text, export filenames,
  PRISMA, a11y on LandingPage/AccountMenu. Large diffs in the files we must touch: Console.tsx (+639),
  EvaluationPanel (+372), AopPathway (+390), App.tsx.

Gaps:
- R1 "Console" word: `Console.tsx:239` span, `App.tsx:264-272` "← Console" button + title, `AccountMenu.tsx:144`
  "Admin console", aria "Console sections". Tests match this text (Console.userDrawer.test).
- R4 no owner concept in UI or API; only `PATCH /admin/projects/{id}` (admin). No owner transfer.
- R5 no `POST /projects` for users, no settings page, no project "start as" field, `account_rights.md:61` stale.
- R3/R7 visibility columns only on `evaluations` and `aop_evaluations`; none on `ke_evaluations`, `authored_entities`;
  no AOP/KE/authored visibility routes; default is `inherit`, not private. Bank reuse reads the whole bank.
- R8 custom KE inside AOP (`aop_orchestrator.py:705`) and custom KER (`evaluation_ids.py` `custom:ke25--x-slug`)
  still title-derived (collide, leak titles); custom AOP = `user:<8hex>` unallocated (EntityKind.AOP exists,
  unused); PKU/PRU is a dead scheme next to canonical PK/PR; `mint_canonical_id` skips `retired_id`;
  `ITEM_PARAMS` lacks `authored_ker_id` (authored KER routes not project-resolvable); `_place_in_project`
  silently falls back to the first project.
- R6 no route starts a KE assessment (`KeEvaluateRequest` has no caller); KE content is not shown as derived from KER.
- R9 no project console: "Open project" drops into KerEntry. No annotation/notes UI or route. No single project
  summary endpoint. AopWorkspace remembers the open AOP in localStorage globally, not per project.

## Implementation plan (ordered; each step ships alone)
Step 0 (precondition) Land the uncommitted work in reviewable commits (split-db 1-4, reviewer id, a11y) so the UI
work does not rebase over Console.tsx/App.tsx diffs. New code uses the `catalogue_map`/`allocator_table`
abstractions, never hard-coded file names.

Step 1 Identity and tagging (backend). One `entity_origin(id)` -> `aopwiki | ponder | legacy-custom`; mint all
custom KE/KER/AOP through `allocate_checked` (PK/PR/PA, opaque, retired-id aware); keep old slugs/`user:` ids
as aliases; drop PKU/PRU; add `authored_ker_id` to ITEM_PARAMS; require an explicit project on creation (400
otherwise); one project-scoped write through `write_gate`. Files: store/entity_ids.py, sources/identifiers.py,
agent/aop_orchestrator.py, assessment/evaluation_ids.py, api/authored_*.py, api/auth.py.

Step 2 Projects, owner, roles. Migration: `projects.start_mode` (aop|ker|NULL, informational), `owner_id`
checks. `POST /projects` (approved users, creator = owner + full), `PATCH /projects/{id}` (name, description,
start_mode, owner-only), `POST /projects/{id}/transfer-owner`, audit rows, update policy.py + account_rights
generator. Files: store/accounts.py, api/policy.py, api/admin.py (keep admin route), docs/account_rights.md.

Step 3 Privacy. Add `visibility` to `ke_evaluations` and `authored_entities`; extend `_COMPONENT_TABLES`; generic
`PATCH /{aop|ke-eval|authored}/{id}/visibility` (capability `administer`, full only; two-state UI value
private|platform, `public` tool-admin only); custom items created `private` explicitly; custom origin items
refuse `add_item_to_project` into a second project; bank: skip custom-origin and private-source statements in
reuse selection and listing, scope `/statements/stats`. Public demo: read-only enforcement (no POST/PATCH for
non-members on a public project) and an anonymising serializer (no names, ids, ORCID, emails, reviewer names)
tested with a seeded-PII scan. Files: api/visibility.py, entities_db.py, authored_db.py, ke_db.py, app.py bank
code, models/evaluation.py.

Step 4 Project summary API. `GET /projects/{id}/summary`: project metadata, owner, caller rights and a per-item
`actions` list, three sections (AOPs, KERs, KEs) each row = ponder id, origin, title, visibility, rating,
last run, blockers. KE rows derive from KER assessments (document + show the "from KER" link). Add `ker_eval`
item kind or document `evaluation_projects`. Optional `POST /ke/evaluate` route only if the owner wants KE
runs (otherwise KE is read-through from KER; to confirm).

Step 5 Annotations. (a) `item_notes` table (item_kind, item_id, project_id, author id, text, versioned, private
to project); (b) ontology-term annotations: server-side annotator scripts behind
`GET /annotate/suggest?ontology=&q=` for autocomplete, fixed ontology dropdown, results stored in
`entity_term`/xref with provenance; (c) rating overrides surfaced from the console. All three feed the
reassessment input (extend the reassess pipeline to read notes/terms/overrides; show "annotations considered"
in the evaluation record). Files: store/annotations_db.py, new annotators module, agent reassess path.

Step 6 Frontend shell. Remove "Console" from the top bar (Console.tsx:239, App.tsx button -> "Projects",
AccountMenu "Administration", aria labels, update tests); keep the `console` route key internal. Landing after
login stays the app console (Projects). Header project label becomes a switcher/link to the project console.

Step 7 Frontend project flow. New views: `projectSettings` (create: name, description, "start as KER project /
AOP project", non-exclusive, then redirect; edit later for owner), `projectConsole` (#/project/<id>): contents
tables (AOPs, KERs, KEs), privacy toggle (mount `VisibilityControl`, gated by `session.may('administer')`),
ponder id chip + origin + Private badges, per-row actions deep-linking to existing panels: run assessment,
annotate (notes / terms / overrides), reassess, review, visualise AOP (AopPathway/NetworkGraph), edit info
(mount `AopEditPanel`, add edit mode to CustomKerBuilder, KE editor), export. "Open project" goes here, not
KerEntry. Scope AopWorkspace localStorage per project. Public demo project renders read-only banner.

Step 8 Docs and tests. UX walkthrough, data dictionary (new columns), account_rights regeneration, DECISIONS
entry superseding OD-02 / NP-07 for custom items.

Dependencies: 0 -> 1 -> (2, 3) -> 4 -> (5, 6) -> 7 -> 8. Steps 2-5 touch several files that move in the split
(projects/users file vs assessments file), so cross-file writes keep the parent-first order and run inside
the write gate; privacy checks that read `project_items` across files get a fail-closed test.

## Files to create when approved (per memory: plans live in docs/roadmap/)
- `docs/roadmap/UX_project_console_walkthrough.md`: brief walkthrough of the user experience, **today** (sign-in
  -> Console Projects tab -> Open project -> KerEntry -> job -> EvaluationPanel / AopWorkspace) and **target**
  (sign-in -> app console -> new project settings page -> project console -> actions), with the owner decisions.
  Written for the product owner (non-engineering, plain language).
- `docs/roadmap/PLAN_project_console.md`: this plan, saved copy.
- `docs/roadmap/Roadmap_Ponder.md`: insert, above the third-week sections (newest first), a
  "## Fourth week of December 2026: Projects and the project console" section in the file's style
  (link to the plan, Decisions, Rollout steps 1-8, Done when), and link both new files.
No code is changed in this task.

## Done when (roadmap entry)
- Word "Console" gone from the top nav; sign-in lands in the app console.
- Any approved user creates a project and lands on its settings page; owner edits metadata, can transfer it.
- Project console lists AOPs, KEs, KERs with ponder id, origin, privacy, and every R9 action reachable.
- Private/platform toggle on AOP, KE, KER assessments, full-access members only; custom items private by
  default, never in the bank or a second project (tested).
- No custom entity id is title-derived or collides; one origin tag everywhere, including exports.
- Public demo project is read-only and contains no user data (seeded-PII scan).
- Notes, ontology-term annotations and overrides are used by reassessment and recorded in the evaluation.
- Backend and frontend suites pass.

## Verification
Backend pytest (new: project create/owner/transfer, visibility per kind, bank exclusion, id collision and
alias, public anonymisation scan, notes -> reassess), frontend vitest (nav text, settings page, console,
gating by rights), and a manual run: sign in, create AOP-first project, author custom KE/KER, check ids and
Private badges, run, annotate, reassess, review, view pathway, export, flip to platform as full vs read-only
member, open the demo project anonymously.

## Open items to confirm during implementation
Whether KE assessment gets its own run route or stays derived from KER; whether the owner is distinct from
other full members for visibility changes (plan: any full member, as today); annotator ontology list.
