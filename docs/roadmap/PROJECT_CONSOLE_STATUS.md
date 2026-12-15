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

## Migrations to renumber at rebase onto the split-db branch

| Now | Change | Owning file (`dbs=`) |
|---|---|---|
| 29 | `projects.start_mode` | users |
| 31 | visibility columns on `ke_evaluations`, `authored_entities` | assessments |
| 34 | `item_notes` table | assessments |
| 35 | `entity_term.annotated_by` | assessments |

Numbers were chosen above both trees (highest then 26 to 28) with a gap. Step 1b used none.

## Files the split session also changes

`backend/store/db.py`, `entities_db.py`, `annotations_db.py`, `accounts.py`, `data_dictionary.py`,
`backend/api/app.py`, `auth.py`, `policy.py`, `admin.py`, `docs/DATA_DICTIONARY.md` (regenerate after merge).
