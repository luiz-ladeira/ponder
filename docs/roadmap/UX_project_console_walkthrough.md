# Ponder: user walkthrough, today and target

Plan: [PLAN_project_console.md](PLAN_project_console.md). Roadmap entry: fourth week of December 2026 in
[Roadmap_Ponder.md](Roadmap_Ponder.md).

## Today (what the code does now)

1. **Sign in.** The public landing page offers sign-in and a link to the public AOP-Wiki explorer.
2. **Console.** After sign-in the user sees the Console: a dark top bar with the app name, the grey word
   "Console", the user's name and Sign out. The left bar has Projects and Account (administrators also see
   Users, Rights, Assessments, AOPs, Statements).
3. **Projects tab.** One card per project: name, code (PJ0001), your rights (Full access, Curator, Read only),
   number of assessments. Expanding a card shows members and KER assessments. It does not show AOPs or KEs.
   Only administrators can create a project (a name and a description in one line, no settings page). Other
   users can only request access to an existing project by its code.
4. **Open project.** The button sets the active project and drops the user on the KER entry form, whatever
   the project contains. The header shows "← Console", "Project: name" (plain text) and the account menu,
   where the project can be switched.
5. **KER route.** Enter a KER (or build a custom one), watch progress, then the evaluation page: re-evaluate
   topics, run review, accept or reject statements, export.
6. **AOP route.** "Assemble an AOP" from the side menu: load an AOP-Wiki AOP or author a new one, view the
   pathway, assess each KER, assess the whole AOP, export.
7. **Sharing.** There is no private/shared switch on assessments in the interface. Project privacy exists in
   the backend; the control is written but not shown anywhere.
8. **Not there:** project settings page, "start as AOP or KER" question, owner editing, a page listing a
   project's contents, notes on items, a KE page or KE editor, ponder ids on custom items (custom ids come from
   titles and can collide).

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
5. **Row actions** (greyed out with a reason if the role does not allow them): run assessment, annotate,
   reassess, review, visualise the AOP, edit KE/KER/AOP information, export report.
6. **Annotate** means three things, all used the next time an assessment is re-run: ontology terms (type to get
   suggestions, pick the ontology from a list), rating overrides, and free-text notes.
7. **Sharing.** Each assessment is Private (project members only) or Shared (all approved users). Only members
   with full access change it. Custom KEs, KERs, AOPs and what is extracted from them start Private, stay in
   their project, and never enter the shared Evidence bank unless the owner shares that item.
8. **Owner** edits the project's name, description and start mode, and can hand ownership to another member.
9. **Demo project.** An administrator can mark one project Public. Visitors can look at it, with nothing to run
   or edit and no user data shown.
10. **Custom ids.** Every custom KE, KER and AOP gets a unique ponder id (PK, PR, PA), tagged "ponder" rather
    than "AOP-Wiki", the same way in the interface and in exports.
