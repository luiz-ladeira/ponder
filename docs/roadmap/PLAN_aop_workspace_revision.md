# Plan: AOP workspace revision (2026-12-21)

Written for: the agent team building the change. The owner's request is in
`AOP_workspace_revision_request.md` (same folder). Worktree `ponder-dev`, branch `ker-workspace`.
Rules for every agent: CLAUDE.md simplicity rule; British English; no em-dashes in prose, comments or UI
text; no "not X but Y" phrasing; AOP-Wiki structure only (never copy AOP-Wiki free text); nothing under
`data/` is opened; no credentials in files; agents never commit (the lead commits).

## Owner decisions (answered 2026-12-21)

1. Overall assessment keeps **schema elements only**, in AOP-Wiki order: Domain of applicability;
   Essentiality of the Key Events; Evidence assessment (weight of evidence); Known Modulating Factors;
   Quantitative Understanding. The legacy sub-headings (concordance, temporal concordance across the AOP,
   summary of proposed KEs, limitations) are not built. Potential applications and References move to
   the AOP page section.
2. MIE and AO lose the anchor label and can be moved between levels like any other KE.
3. The OECD status and project statements leave **everywhere** except the AOP overview disclaimer. The
   exported AOP-Wiki XML keeps its element (schema validity) but leaves it empty.
4. AOP-level essentiality evidence may call the model for this one purpose, **only when the user
   triggers it** with a button. No automatic query. Everything else in AOP assessments rests on the
   evidence already collected by the KER assessments; papers are re-fetched only when not cached.

Defaults taken (not asked): the development strategy draft button overrides the NA-11 `human_only` rule
for that one user-triggered action and labels the text a model draft; the sign "Open AOP-Wiki version" /
"User created entry" sits only next to Edit in the left panel of the three workspaces, while KE cards in
the pathway show "User-created KE"; the old per-KER AOP endpoint stays in the backend; KE annotation
edits (level, organ term, cell term, ontology terms) write to the KE entry and so apply in every AOP
that uses it; for an authored KE the edit creates a new version; the KE workspace also gets Export
below Evidence.

## Work packages (disjoint file ownership)

| WP | Scope | Files owned |
|---|---|---|
| P1 Backend structure, routes, jobs | `development_strategy` field, `PUT /aop/{id}/overview`, `POST /aop/{id}/development-strategy/draft` (409 until every KER is assessed); `PUT /aop/{id}/layout` with `grid_col`/`grid_row` on key events; `PUT /aop/{id}/ke/{ke_id}/annotations`; `existing_evaluation_id` per link in `GET /aop/{id}`; `aop_eval_id` on `KerRequest` so a New KER assessment attaches to the AOP on completion; user-triggered essentiality extraction from KER statements and cached papers; policy entries | `backend/models/aop.py`, `backend/api/aop_routes.py`, `backend/api/aop_policy.py`, `backend/api/app.py`, `backend/agent/aop_orchestrator.py`, `backend/agent/aop_completion.py`, `backend/assessment/essentiality.py`, `backend/assessment/aop_prompts.py` (only the development-strategy prompt) |
| P2 Backend assessment, page, evidence | overall assessment order and removal of duplicates; AOP page section builder (Summary with subtopics, Considerations for potential applications if present, References; no abstract, strategy or graphic); AOP anchors and statements adapter and routes; OECD removal in page, report and aopwiki_page | `backend/assessment/aop_topics.py`, `backend/agent/aop_synthesis.py`, `backend/synthesis/aop_assessment_view.py`, `aop_page.py`, `aopwiki_page.py`, `report.py`, new `backend/assessment/aop_anchors.py`, new `backend/api/aop_evidence_routes.py` |
| P3 Shell, KER and KE workspaces, cancel | shared `EntryOrigin` sign beside Edit; SideNav header; KER and KE section order (Evidence, then Export); JobProgress cancel fix; EvidencePanel per-card evaluation id; KerEntry prefill from the AOP; OECD text removal on the KER page | `frontend/src/components/SideNav.tsx`, `EvaluationPanel.tsx`, `KeTab.tsx`, `JobProgress.tsx`, `EvidencePanel.tsx`, `KerEntry.tsx`, `App.tsx`, new `EntryOrigin.tsx` |
| P4 AOP workspace pages | overview first; overview content and OECD disclaimer; development strategy editor and draft button; rail reduced (no KER level, no key events, no Load another AOP); Overall assessment, AOP page, Evidence, Export pages; remove the embedded KER view and Relationship graph; Assess goes to the New KER assessment flow | `frontend/src/components/aop/AopWorkspace.tsx`, `AopRail.tsx`, `AopEntry.tsx`, `pills.tsx`, `AopAssessment.tsx`, `HandbookAssessment.tsx`, `EssentialityBlock.tsx`, `frontend/src/aop/types.ts`, `api.ts`, new `AopOverview.tsx`, `AopPageView.tsx`, `AopEvidence.tsx`, `AopExport.tsx` |
| P5 Pathway | single edge colour, KE cards, annotation panel, free placement in lanes on a transparent grid, wider lane spacing, lane text, intro text, relationship table fixes, scripted SVG and PNG export | `frontend/src/components/aop/AopPathway.tsx`, `frontend/src/aop/lanes.ts`, `frontend/src/design/tokens.ts`, `frontend/src/components/pathwayExport.ts`, new `frontend/src/aop/pathwaySvg.ts`, new `frontend/src/components/aop/KeAnnotationPanel.tsx` |

Waves: wave 1 is P1, P2, P3 and P4 step 0 (only `aop/types.ts` and `aop/api.ts`); wave 2 is P4 (rest) and
P5; wave 3 is integration, review and real-browser testing.

## Per-item notes (from the architect's reading of the code)

- Overview first: `AopWorkspace.tsx` defaults to `pathway` in two places; change both.
- Coaches, References, Point of contact and Contributors are phantom fields (the model has none);
  remove the blocks, the type lines and the aop_page sections.
- Single edge colour: `edgeInfo` colour and `strokeWidth` in `AopPathway.tsx`; drop `crossesLevels` from
  `PATHWAY` in `design/tokens.ts` and its test; remove the "Heavier line" legend item.
- KE card: remove the coloured left border and the level select; add Edit (opens `KeAnnotationPanel`)
  and Open KE page; "User-created KE" for authored KEs.
- Lane text: remove "level n of 12" and "n relationships cross below"; widen `LANE_GEOMETRY` spacing.
- Free placement: `grid_col`, `grid_row` on `AopKeyEvent`; moves inside a lane go to `/layout` and do not
  mark the level as the user's placement; a cross-lane drop calls `/levels` and `/layout`.
- Relationship table: ratings pills inline in one row; Open when `evaluation_id` or
  `existing_evaluation_id` exists; Assess opens the New KER assessment flow (`#/ker` with the KER id
  prefilled and `aop_eval_id` carried, returning to the AOP on Back).
- Cancel: `JobProgress` closes its stream after the POST, so the "cancelled" line never arrives and the
  AOP workspace never clears `jobId`. Add `onCancelled`, keep the stream open, hold callbacks in refs.
  Reproduce in a real browser before and after.
- Export: scripted `buildPathwaySvg(record)` (pure, no DOM, Ponder disclaimer in the footer), PNG by
  client canvas rasterising that SVG string. Offered on the Export page and used on the overview.
- Evidence: statements cited by AOP topics belong to the child KER evaluations; an adapter resolves
  anchors over the union of the children's statements and each card carries its owning evaluation id so
  validation posts to the right evaluation.
- Route policy: every new route needs an entry in `backend/api/aop_policy.py` or `policy.py`.

## Tests

Update the tests listed by the architect for each package and add: `test_aop_layout.py`,
`test_aop_development_strategy.py`, `test_aop_page_sections.py`, `test_aop_anchors.py`,
`test_evaluate_attaches_to_aop.py`, `test_ke_annotations_route.py`, a test that essentiality extraction
runs only on the user trigger, and the vitest files `pathwaySvg`, `KeAnnotationPanel`, `AopRail`,
`AopOverview`, `JobProgress.cancelled`, `EntryOrigin`, `AopExport`, `AopEvidence`.

## How to run checks (WSL)

Write a script with a new name under `\\wsl.localhost\Ubuntu\home\ladeira\` and run it with
`wsl.exe -d Ubuntu -- bash /home/ladeira/<name>.sh`. Backend: `env -u PONDER_SPLIT_DB
TMPDIR=/home/ladeira/tmp_tests PYTHONPATH=/home/ladeira/ponder_dev/ponder-dev
/home/ladeira/ponder_dev/ponder/.venv/bin/python -m pytest <files> -q -W ignore -p no:cacheprovider`.
Frontend (in `frontend/`): `npx tsc --noEmit -p .` and `npx vitest run <files>` with TMPDIR under
`/home/ladeira`.
