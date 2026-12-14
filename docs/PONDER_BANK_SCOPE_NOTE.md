# The statement bank, scoped to the project

**Owner's ruling, 2026-12-11**, delivered as `ponder_backend_bank_scope.patch.txt`
(7 files, +647 / −86). It applies on top of `ponder_backend_merge.patch.txt`
and then `ponder_backend_pdf_engine.patch.txt`; all three were verified in
sequence against a fresh extraction and the result is byte-identical to the
tree the figure below was measured on. Neither earlier patch was re-emitted.

> "evidence from the bank should be visible to users only at the project
> level. That means, for a user member of a project, they will see only what
> was generated in that project + what was reused. Never the complete bank.
> The complete bank stays private to the tool administrators. Never display
> identity, only validation counts."
>
> OD-P2-07: "(d) Name inside the originating project, count outside it."

---

## 1. The Phase 2 test, before and after

**Requirement 1.** `test_a_validator_is_named_and_the_session_handle_is_not`
asserted this, and it passed:

```python
body = world["c"].get("/statements", headers=world["outsider"]).text
assert "owner" in body                  # the validator's display name
assert world["owner_id"] not in body    # but not the session handle
```

The caller is `outsider` — an approved user who is **not** a member of the
project the statement was generated in. So the test asserted, as a desired
property, that a validator's display name reaches a non-member. That is the
exact thing the owner has now ruled out.

It was **not deleted**. It was split along the boundary the owner drew, and
both halves still run:

* **`test_a_validator_is_named_inside_the_originating_project`** keeps the first assertion, moved to the caller for whom it is still true — a member of the originating project — and keeps the second assertion unchanged, because the session handle is returned to nobody, member or not.
* **`test_a_validator_is_a_count_and_not_a_name_outside_it`** is the first assertion inverted. The caller is a member of a *different* project that carried the row in by reuse, so the row genuinely arrives and this tests the projection rather than the filter. It asserts the counts are there, `votes` is absent, and neither the name nor the id appears anywhere in the row.

The other change inside that module worth naming: **`validation_status` for a
statement with one accept and one reject is now `"unresolved"`, not
`"split"`.** The tally the owner set on 2026-10-24 says equal-and-non-zero is
unresolved; the old code called any votes-on-both-sides "split", which
conflated "contested" with "unsettled". Two accepts and one reject is both
contested and settled. The two are now separate fields: `verdict` carries the
tally, `split` carries votes-on-both-sides, and NP-09's untie reads `split`,
so the administrator route is unaffected.

## 2. What was built

### A. Attribution

`_vote_summary(statement_id, *, named)` now implements the owner's tally
rather than counting rows: **each user's most recent action counts once**, a
most recent action of `pending` is the three-state toggle's withdrawal and
counts as neither, more accepts is `accepted`, more rejects is `rejected`,
equal and non-zero is `unresolved`. Both counts are always carried.

When `named` is false the `votes` list is **not built at all** — not emptied,
not pseudonymised, not reduced to initials. A field that is never constructed
cannot be forgotten by the next person to touch the function, which is how
identity leaks in practice.

### B. Visibility

`GET /statements` is scoped to the caller's project: rows **generated** in it,
plus rows **carried in** by reuse. `GET /admin/statements` is the unscoped
listing, at the `admin` tier in `ROUTE_POLICY`. The path of the public route
did not change, so an un-updated client gets the scoped answer and fails
closed rather than seeing more, exactly as the brief required.

An administrator gets the project-level answer from the project-level route
too. The whole bank is at one path and that path is admin-only.

**One thing had to be built for the rule to be implementable precisely.** A
reused copy recorded `reused_from_evaluation_id` and `reused_from_ker_id` but
**not which bank row it came from**, so "was this statement reused into
project P" could only be answered at the granularity of the source
evaluation — which would have shown a project every sibling statement from
that evaluation, including ones it never reused. `GroundedStatement` gains
`reused_from_statement_id`, `statement_bank.py` records it, and
`CausalityStore.bank_ids_reused_into()` reads it.

### C. What kept working

`list_bank_statements(project_ids=None)` is untouched and reuse candidate
selection still calls it, so the server still reads the whole bank. The
scoping is applied at the route, not pushed into the store, precisely so that
reuse across projects keeps working — `test_reuse_selection_still_reads_the_whole_bank`
asserts it, and would fail if someone later "tidied" the scope downwards.

`_evidence_strategy_topic` was not touched.
`test_the_evidence_strategy_line_is_untouched` reads its source and asserts
the line still states K as a count, and that no project id, project name,
user session, validator or ORCID has entered it.

## 3. Requirement 3: does anything else leak the same thing

**Audited, and the answer is no — but it is now asserted, not reported.**

The join from a validation to a person existed in exactly one query, in
`_vote_summary`. Nothing in `backend/synthesis/`, `backend/export/`, the XML
builder, the export bundle, the print and PDF paths, or the catalogue and FAIR
exports reaches for a validator's name, id, session or ORCID. `admin.py`
mentions `user_validations` twice — once in a docstring and once in a
`COUNT(*) … GROUP BY action` for the untie precondition — and neither joins
`users`.

A finding like that decays the moment somebody writes a second join, so two
guards now hold it:

* **`test_no_other_module_turns_a_validation_into_a_person`** walks every module under `backend/`, reassembles SQL from implicitly-concatenated string literals with `ast` (a per-line grep cannot see that `FROM user_validations v` and `LEFT JOIN users u` are one query), and fails on any query joining the two tables from a module not named in `IDENTITY_JOIN_ALLOWED`. **Mutation-checked**: adding such a query to `backend/api/visibility.py` turns it red; removing it returns green with the file byte-identical.
* **`test_no_export_or_renderer_carries_a_validator`** names nine render and export modules, asserts at least seven are present so it cannot pass vacuously, and fails if any mentions `user_validations`, `validated_by`, `validator_name`, `orcid` or `u.name`.

**No site needed fixing.** The list of sites checked is above; none leaked.

## 4. Two findings I am leaving undone, because they need your decision

Per your instruction to state rather than choose.

### 4.1 A validation's author is supplied by the caller, so a name can be forged

`BankValidationRequest.user_session` is a **field in the request body**,
defaulting to `"anonymous"`, and `POST /statements/{id}/validate` writes it
straight into `user_validations` without reference to the authenticated
caller. The same is true of the other two validation routes.

So any approved user can record a validation **attributed to somebody else**
by putting that user's id in the body. That makes the name this patch shows
inside the originating project a claim rather than a record — the half of
OD-P2-07 (d) you just chose is only as good as the field it reads.

The fix is roughly one line per route: take `request.state.caller.user_id`
and ignore the body field. I have **not** made it, for three reasons: it
changes who can write a validation and under what name, it is already filed
as **D-06** (validations attribute to a session string, not a user id, which
is also what blocks S-04 inter-rater reliability), and the interface currently
posts the literal string `ui-user`, so binding it to the caller changes the
front end's contract as well as the backend's. That is a decision about
curation attribution, not a detail of your visibility rule.

### 4.2 `GET /statements/stats` is installation-wide

It returns `total`, `validated`, `unvalidated`, `rejected` and
`distinct_kers` over the **whole** bank, to any approved caller, and it is
still at the `approved` tier. It carries no evidence and no identity, so it
does not break "never display identity"; it does disclose the size and KER
spread of work in projects the caller is not in, which sits against "never the
complete bank".

Scoping it is a four-line change mirroring the listing. I have not made it
because you ruled on *evidence* visibility and an aggregate count is not
evidence, and because the number is on screen today — shrinking it silently
would look like data loss. Say the word and it becomes a project-level count.

## 5. The suite

**1637 passed, 59 skipped, 0 failed** — `python -m pytest -q`, Python 3.12.16.

| | passed | skipped |
|---|---|---|
| merge patch | 1617 | 57 |
| + PDF engine | 1623 | 59 |
| **+ bank scope** | **1637** | **59** |

+14 passed, no change in skips. All of it is in one module, which went from 14
tests to 28; nothing else moved. Every test whose status changed:

**Renamed, with the subject preserved (2):**

| Was | Is | Why |
|---|---|---|
| `test_a_statement_from_a_private_project_reaches_a_non_member` | `test_a_reused_statement_reaches_the_project_that_carried_it_in` | The evidence assertions are unchanged; the caller now has the row through reuse rather than through having an account |
| `test_a_validator_is_named_and_the_session_handle_is_not` | `test_a_validator_is_named_inside_the_originating_project` **and** `test_a_validator_is_a_count_and_not_a_name_outside_it` | §1 |

**Re-anchored on the reuse path, assertions otherwise unchanged (6):**
`test_no_private_string_survives_the_projection`,
`test_an_aop_wiki_relationship_keeps_its_terms`,
`test_a_custom_relationship_withholds_its_id_and_its_titles`,
`test_an_opaque_provenance_token_is_carried_instead`,
`test_the_origin_is_described_without_naming_it` (the string changed from
`"a prior assessment"` to `"carried in from another project"`; it still names
neither the run nor the project),
`test_deleting_the_evaluation_leaves_the_bank_entry_readable` (now asserts the
row survives in **two** places — the project that carried it in, and the
administrator's listing).

**Changed verdict (1):** `test_both_votes_are_registered_and_shown` now
asserts `verdict == "unresolved"` and `validation_status == "unresolved"`
alongside the unchanged `split is True`.

**New (16):** the three positions a caller can be in
(`test_a_statement_never_reused_does_not_reach_another_project_at_all`,
`test_the_originating_project_still_sees_its_own`,
`test_no_caller_facing_route_lists_the_whole_bank`,
`test_a_non_admin_is_refused_the_whole_bank`,
`test_the_admin_listing_carries_the_identity_the_scoped_one_withholds`), the
leak guards (`test_no_identity_bearing_field_of_any_kind_survives_the_projection`,
`test_no_other_module_turns_a_validation_into_a_person`,
`test_no_export_or_renderer_carries_a_validator`), the tally
(`test_only_a_users_most_recent_action_counts`,
`test_a_withdrawal_counts_as_neither`,
`test_a_majority_settles_and_the_minority_count_is_still_shown`), and what must
not have changed (`test_reuse_selection_still_reads_the_whole_bank`,
`test_the_evidence_strategy_line_is_untouched`), plus the renamed pair above.

### Each new boundary test can fail

**Requirement 2.** Verified by mutation, not asserted:

| Mutation | Result |
|---|---|
| `named=member` → `named=True` in `_bank_projection` (leak identity to everyone) | `test_no_identity_bearing_field_…` and `test_a_validator_is_a_count_…` **both fail** |
| `project_ids=mine` → `project_ids=None` in the listing (unscope it) | `test_a_statement_never_reused_does_not_reach_another_project_at_all` **fails** |
| A second validation-to-user join added to `backend/api/visibility.py` | `test_no_other_module_turns_a_validation_into_a_person` **fails** |

Each file was restored afterwards and checked byte-identical, and the module
returns 28 passed.

The identity guard is written to go red for a field **added later**: it walks
the out-of-project projection at any depth and fails on any key whose name is
in `IDENTITY_KEYS` (28 names, from `by` and `orcid` to `pseudonym` and
`handle`), independently of any value check, and then separately asserts that
no seeded user's id, email or display name appears anywhere in the serialised
row. It also asserts the counts **did** travel, so it cannot pass by the row
being empty.

## 6. For the frontend lane: exactly what changed shape

No file under `frontend/` was touched. What the browser must now do:

**`GET /statements` — same path, narrower result.**

* Returns only statements generated in, or reused into, the caller's projects. A statement-bank browser that showed the installation will now show a subset, and for an account in no project it returns `[]`.
* For a row the caller's project **generated**, the shape is unchanged, including `validation.votes[]` with `by`, `orcid`, `at`, `rationale`.
* For a row the caller's project **carried in by reuse**, `validation.votes` **is absent** — the key does not exist, so read it defensively. Present instead: `validation.accepted`, `validation.rejected`, `validation.total`, `validation.verdict`, `validation.split`, `validation.withdrawn`.
* `origin` changed from `"a prior assessment"` to `"carried in from another project"`.
* New on the out-of-project projection: `attribution`, a sentence explaining that only counts are shown and where the names are.
* `provenance`, `terms_source`, `terms_note` and the withholding of a custom relationship's id are all unchanged.

**`validation_status` and `validation.verdict` have a new value.** Both can
now be `"unresolved"`. `"split"` is **no longer a value of
`validation_status`**; it survives as the boolean `validation.split`. Any
switch on `validation_status` needs an `unresolved` arm, and any code reading
`validation_status === "split"` must move to `validation.split === true`.

**`GET /admin/statements` — new, admin only.** The unscoped listing. Rows come
back in the member shape, votes included. This is what a tool-administrator
bank browser should call; a non-admin gets 403.

**Not changed:** `GET /statements/stats` (see §4.2),
`POST /statements/{id}/validate` (see §4.1), and every evaluation-scoped
statement route.
