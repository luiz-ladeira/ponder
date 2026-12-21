# Ponder: user walkthrough, today and target

Plan: [PLAN_project_console.md](PLAN_project_console.md). Roadmap entry: fourth week of December 2026 in
[Roadmap_Ponder.md](Roadmap_Ponder.md).

## Today (what the code does now)

Steps 1 to 7 of the plan are built on the `project-console` branch. What a user sees:

1. **Sign in.** The public landing page offers sign-in and a link to the public AOP-Wiki explorer.
2. **Projects.** After sign-in the top bar shows the app name, "Projects", the user's name and Sign out. The
   header link "Project: name" opens that project's page. "Console" no longer appears in labels.
3. **New project.** Any approved user can create a project (name, description, optional "Start as a KER
   project" or "Start as an AOP project") and becomes its owner. The owner, or an administrator, edits it on
   a settings page and can transfer ownership. Roles are per project.
4. **Project page.** Opens inside the console, with the left panel fixed. Header with name, code, owner and your
   role. Three tables: AOPs, KERs, KEs, each with Ponder id, AOP-Wiki or Ponder origin, title, rating, last run
   and a Private or Shared badge. KE rows come from KER assessments.
5. **Row actions** (greyed out with the missing right named): run, open, edit, export, share. "Open" replaced review and visualise on 2026-12-21. The
   KE table has no run of its own yet. Reassess and Annotate are not project-page actions (removed 2026-12-18);
   re-running is done from the item's own page.
6. ~~**Annotate** opens a drawer with ontology terms, rating override and free-text notes.~~ Removed 2026-12-18:
   the drawer is deleted and the project page sets no ontology terms, overrides or notes.
7. **Sharing.** Custom KEs, KERs and AOPs are private by default and cannot reach Evidence or a
   second project unless a full-access member shares them. Projects and items toggle Private or Shared. Public
   is a read-only anonymised demo set by an administrator; reading it needs sign-in.
8. **Ids.** Custom items get Ponder ids (PK, PR, PA), not title-derived ones. Old ids still resolve.
9. **Still not there:** anonymous reading of the public demo, a dedicated KE editor, rating override on AOP
   and KE rows, a project switcher dropdown in the header, more than one term suggester.

## Target (after the fourth-week work)

1. **Sign in** lands in the app console. The top bar no longer says "Console"; it shows the app name, the
   active project (click to switch) and the account menu.
2. **New project.** Any approved user clicks New project and arrives on the project settings page: name,
   description, and "Start as a KER project" or "Start as an AOP project". The choice is a starting point only;
   the user can add the other kind at any time. They are the project's owner.
3. **Roles are per project.** The same person can have full access in one project and read-only in another.
4. **Project console** (also what opens when entering an existing project). Header: name, project code, owner,
   your role. Three tables: AOPs, KERs, KEs. Each row shows the ponder id, whether it comes from AOP-Wiki or is
   custom, title, rating, last run, and a Private or Shared badge. KE rows come from KER assessments and link
   back to them.
5. **Row actions** (greyed out with a reason if the role does not allow them): run assessment, open, edit
   KE/KER/AOP information, export report. No annotate or reassess on the project page (2026-12-18).
6. ~~**Annotate** means three things, all used the next time an assessment is re-run.~~ Withdrawn 2026-12-18: the
   project page has no Annotate. Where ontology terms, overrides or notes would live is the owner's decision.
7. **Sharing.** Each assessment is Private (project members only) or Shared (all approved users). Only members
   with full access change it. Custom KEs, KERs, AOPs and what is extracted from them start Private, stay in
   their project, and never enter the shared Evidence unless the owner shares that item.
8. **Owner** edits the project's name, description and start mode, and can hand ownership to another member.
9. **Demo project.** An administrator can mark one project Public. Visitors can look at it, with nothing to run
   or edit and no user data shown.
10. **Custom ids.** Every custom KE, KER and AOP gets a unique ponder id (PK, PR, PA), tagged "ponder" rather
    than "AOP-Wiki", the same way in the interface and in exports.
