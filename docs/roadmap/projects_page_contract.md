# Projects page: backend contract

**POST /projects** (approved users). Body: `name` (required), `description`, `visibility`
("private" default, or "platform"; "public" is admin-only and refused here), `members`
(optional list of `{user_id, rights}`, at most 20, rights "read_only" or "curator" only).
A body `start_mode` is ignored.

- 200: `{id, public_id, name, description, owner_id, created_at, rights: "full",
  is_owner: true, visibility, members: [{user_id, name, rights}]}` (the creator is listed first,
  as "full").
- 400, nothing created: no name; visibility refused (text from the visibility rules, for example
  sharing switched off); more than 20 members ("Add at most 20 members at creation.");
  rights other than read_only or curator ("Members start as read_only or curator.");
  any unknown, unapproved, disabled, erased or unshared person: always exactly
  "Choose from people you share a project with." (same body for every cause).
- Audit: one `project.create`, one `membership.grant` per member (note "at creation by owner"),
  one `visibility.change` when platform.

**GET /people/known** (approved users). 200: `{"people": [{"id", "name", "affiliation"}]}`,
sorted by name, no emails. Eligible set: approved, enabled, non-erased people holding a real
project membership on any project the caller is a member of, excluding the caller. Reading a
platform-visible project does not count.

**Retired:** `start_mode` is gone from GET /projects, the summary `project` object and all
responses. PATCH /projects/{id} ignores it.

**Export** (`GET /projects/{id}/export.zip`) now holds every AOP, KER and KE. Items with no
stored assessment get a short `report.txt`; incomplete KEs are exported with a first line
"PARTIAL RUN". README.txt lists each under "Summary only, partial or changed".
