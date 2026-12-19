# Project console: status

| Step | Scope | State | Commit |
|---|---|---|---|
| 1a | Origin tagging, placement, authored KER ids | done | c37349f |
| 1b | PA ids, minted custom KE/KER ids, aliases | done | f9ec0bc |
| 2 | Any user creates projects, owner, transfer | done | e5e4922 |
| 3 | Privacy of custom items, bank scoping, public demo | partial: no anonymous public read; binary exports refused for non-members of a public project | 4e32265 |
| 4 | GET /projects/{id}/summary | done | 09bb9a7 |
| 5 | Notes, term annotations, reassessment input | partial: one suggester; AOP-level annotations not read by KER reassessment | a647fcb |
| 6 | Header and routing, "Console" label removed | done | a9578b9 |
| 7 | Project page, settings, annotation drawer | partial: no KE editor, override on KER rows only | abdd721 |
| 8 | Docs | done | this commit |

2026-12-18: the annotation drawer (step 7) was deleted; Annotate and Reassess are no longer project-page row actions.

## Migrations: numbers 33 to 36

The split tree ends at 32. After the rebase onto it (2026-12-16) the console takes 33 to 36, each with its file.
Per-file ceilings: assessments 36, users 33, statements 32 (asserted in `test_split_migration`).

| Number | Change | Owning file (`dbs=`) |
|---|---|---|
| 33 | `projects.start_mode` | `dbs=("users",)` |
| 34 | visibility columns on `ke_evaluations`, `authored_entities` | `dbs=("assessments",)` |
| 35 | `item_notes` table (also in `TABLE_FILE`, assessments) | `dbs=("assessments",)` |
| 36 | `entity_term.annotated_by` | `dbs=("assessments",)` |

Step 1b used none.

## After the rebase

`docs/DATA_DICTIONARY.md` is regenerated from a split store. Quotes in the key-event block, the release export and
public reads are cut with `quote_for_release`. Notes and term annotations hold user ids only and never enter the
release export.
