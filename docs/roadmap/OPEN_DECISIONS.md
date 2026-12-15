# Open decisions

Decisions that need the product owner. Each lists the options, my recommendation, and what it blocks.
Last updated 2026-12-15. When you decide, change the line to `Decided: <answer> (<date>)`.

## Project console

### PC-1. Anonymous viewing of the public demo project
The public demo is read-only and anonymised for signed-in users. Viewing it without signing in changes the
authentication surface (an unauthenticated route set).
- A. Signed-in only for now. Nothing to build. (Recommended until the demo content exists.)
- B. Anonymous read-only routes for the demo project only, behind one allow-list.
Blocks: showing the platform to prospects without an account.

### PC-2. Export of a public demo project
Zip and PDF exports are refused on public projects, because they bundle author names and files.
- A. Keep refusing. (Recommended.)
- B. Allow exports built from the same anonymising serializer; needs its own PII scan test.

### PC-3. Does a KE get its own assessment run?
Today KE content is read through from KER assessments, shown with a "from KER" link.
- A. Keep read-through only. (Recommended; matches requirement R6.)
- B. Add `POST /ke/evaluate` and a Run button on KE rows.

### PC-4. Edit surfaces for custom items
AOP "Reassess" and "Edit info" open the existing AOP workspace. There is no edit mode for a custom KER and no
dedicated KE editor.
- A. Ship as is, add the editors later. (Recommended.)
- B. Build a custom-KER edit mode and a KE editor before release.

### PC-5. Rating overrides on AOP and KE rows
Overrides exist for KER assessments only.
- A. KER only. (Recommended: AOP and KE ratings are derived from KERs.)
- B. Allow overrides on AOP and KE rows too.

### PC-6. Who may change sharing: any full member or only the owner
Currently any full-access member. Requirement R2 says "members with full access", so this follows it.
- A. Keep any full member. (Recommended.)
- B. Owner only.

### PC-7. Ontology list for the annotation dropdown
The annotator uses a fixed list of ontologies from the local ontology tables. Confirm the list the dropdown
should offer (and the order).

## Security follow-ups found in review (not blocking, but your call on priority)

### PC-8. Strategy-preview routes accept any authored id
The real assessment start is scoped to the caller's projects. The strategy-preview routes
(`_resolve_custom_endpoint`) still accept any authored id, so a user could preview another project's custom
entity by guessing its id. Recommendation: scope them the same way, before any external user is invited.

### PC-9. Override reviewer name still comes from the request body
Rating overrides take the reviewer name from the body when the caller is not resolved. Recommendation: bind it
to the authenticated caller, as already done for the other routes.

## Integration with the database split

### PC-10. When to rebase `project-console` onto the split-database branch
The other session owns the split. My migrations 40–43 need file targets (`dbs=(...)`): 40 users file, 41–43
assessments file. Recommendation: rebase after split steps 5–6 land, not before.

### PC-11. Decision-log number
My entry is D-27 (2026-12-15). Renumber if the main tree already used D-27.

### PC-12. Roadmap step 0
Step 0 ("commit the uncommitted split work") was dropped from this session because the other session owns it.
Confirm it should be struck from the roadmap or left as a note for that session.
