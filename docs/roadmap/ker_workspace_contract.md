# KER workspace: API contract

## Study type

A method carries one study type. The field already existed on the catalogue method row; this change widens its closed list.

- Field name: `study_type`, a string. An empty string means "not stated". Existing rows keep their value.
- Allowed values (exact strings, case-sensitive): `in vitro`, `in vivo`, `ex vivo`, `in silico`, `in chemico`, `human observational`, `clinical`, `ecological`, `other/unclear`, and the legacy `human`.
- Display labels: show `human observational` as "human observational (epidemiological)". `human` is kept for rows and seed data that already carry it; a form should offer the other values and show `human` only when a row already has it.
- Create and update: `POST /catalogue/custom-methods` and `PATCH /catalogue/custom-methods/{method_id}` accept `study_type` in the body. A value outside the list is refused with HTTP 400, an empty string clears it.
- Filter: `GET /catalogue/explore?study_type=<value>` and `GET /catalogue/methods?study_type=<value>`. An unknown value on `/catalogue/methods` returns HTTP 400.
- Facet: `GET /catalogue/explore` returns `facets.study_types`, the values present in the rows listed.
- Every method row returned by the list, explore and key-event routes carries `study_type`, and the catalogue exports (method and observation tables) include the column.
- Extraction: the extractor offers the same list and keeps an answer only when it is on it; otherwise the field stays empty.

## Exports

Report, PDF and workspace ZIP exist for a relationship (KER), a key event (KE) and an AOP. All of them need the `export` right on the item, the same as the other report routes, and a stranger gets HTTP 404.

| Item | HTML report | PDF | Workspace ZIP |
|---|---|---|---|
| KER | `GET /evaluation/{eval_id}/report.html` | `GET /evaluation/{eval_id}/report.pdf` | `GET /evaluation/{eval_id}/export.zip` |
| KE | `GET /ke-eval/{eval_id}/report.html` | `GET /ke-eval/{eval_id}/report.pdf` | `GET /ke-eval/{eval_id}/export.zip` |
| AOP | `GET /aop/{aop_eval_id}/report.html` | `GET /aop/{aop_eval_id}/report.pdf` | `GET /aop/{aop_eval_id}/export.zip` |

The existing text reports stay: `GET /evaluation/{eval_id}/report`, `GET /ke-eval/{eval_id}/report?format=md|html|xml|pdf` and `GET /aop/{aop_eval_id}/report?format=md|html`. The KE routes answer 409 for an incomplete run, as before. The KER and AOP routes have no such gate.

- **HTML report.** The complete report, following the AOP-Wiki section order. Everything that is Ponder's own sits in a trailing "About this Ponder draft" section, in this order: Ponder WoE evaluation, run configuration, provenance, how the page was produced, expert actions and methodology. In the KER page the biological plausibility, empirical evidence and quantitative understanding sections show the rating, a short summary and a link to the matching anchor in the WoE evaluation (`#woe_bio_plausibility`, `#woe_empirical`, `#woe_quantitative`, and `#woe_overall` for the four values). The full narrative appears once, in the appendix. A section with nothing in it reads "Not completed." in the KE and AOP pages.
- **PDF.** Rendered on the server from the same HTML with WeasyPrint, as `application/pdf` with `Content-Disposition: attachment` and a name from the shared export grammar (`ponder_<subject>_report_v<n>_<stamp>.pdf`). When the server has no PDF engine the route answers HTTP 501 and the body says what is missing.
- **Workspace ZIP.** `application/zip`, attachment name `ponder_<subject>_workspace_v<n>_<stamp>.zip`, holding `report.txt` (the complete report, Markdown markup), `report.pdf`, `log.txt` (the session log) and `README.txt` (what each file is). Without a PDF engine the ZIP leaves out `report.pdf` and the README says so.
- **Project ZIP.** `GET /projects/{project_id}/export.zip` has one folder per item under `AOPs/`, `KERs/` and `KEs/`, each holding the same four files, plus a top-level `README.txt` that lists what was included and what was summary only, partial or changed. An item without a stored assessment gets `report.txt` and `README.txt` only.
- **Retired.** The submission proposal is removed from every export, with its routes `GET /evaluation/{eval_id}/aopwiki.html`, `GET /evaluation/{eval_id}/aopwiki.zip`, `GET /ke-eval/{eval_id}/proposal.zip` and `GET /aop/{aop_eval_id}/aopwiki.zip`. `GET /evaluation/{eval_id}/export-fitness` stays as a read.
- **Not stored for an AOP.** Point of contact, contributors, coaches, development strategy and the network figure are not held on the AOP record, so the AOP page shows them as "Not completed". The References section lists the papers cited by the assessed relationships.

## Override

`POST /evaluation/{eval_id}/override` (full access) records a sticky rating override.

- Body: `{consideration_key, rating, rationale, references}`. `references` is a list of `{type: "doi" | "pmid", value}`. A bare string is still read and classified by its shape.
- Validation, each failure HTTP 422 with a sentence in `detail`: the rationale must not be blank; at least one reference is required; a DOI matches `10.<4-9 digits>/<non-space>` (a `https://doi.org/` or `doi:` prefix is stripped); a PMID is 1 to 9 digits; duplicates are refused ignoring case; at most 20 references.
- Stored on the override as `references: [{type, kind, value, apa7, added_by, added_at}]`. `kind` repeats `type` for older clients; `apa7` is null when Europe PMC does not know the reference (it is kept anyway); `added_by` is a user id, never a name. The evaluation record is a JSON payload, so no migration was needed (the next free global migration is still 53).
- `DELETE /evaluation/{eval_id}/override/{consideration_key}` releases the override as before.
- `POST /evaluation/override/check-reference` (any approved user, stores nothing): body `{type, value}`, answer `{status: "found" | "not_found" | "error", citation}`. `citation` is an APA-style text and empty unless `found`. A malformed value is HTTP 422.
- Reassessment: each reference of a live override is resolved to a PMCID, its open full text is fetched through the usual licence-gated path (Europe PMC, then NCBI PMC) and the paper joins the record's article metadata. A reference without open full text is recorded as `abstract/metadata only`. The outcome is kept as `reviewer_references` on the record, and the prompts read "reviewer-supplied reference supporting an override to <rating>, rationale: <text>" with the citation and access level. The papers are not run through statement extraction. The report lists them under "Added by reviewers".

## Progress

Each job in `GET /jobs` and `GET /jobs/{job_id}` carries three more fields: `percent` (integer 0 to 100 or null), `stage` (short label or null) and `eta_seconds` (integer or null).

- Full runs and reassessments have a stage table (`backend/job_progress.py`). Percent is the weight of the stages before the current one plus the current stage's weight times the share of its units done. It stays at or below 99 until the job is done, then reads 100. AOP jobs and jobs that have not started a stage answer null for all three.
- Units are the papers read in the assessment stage and the references read in a reassessment. A stage with no unit count adds nothing until it is done.
- `eta_seconds` is null until two units of the current stage are done. After that it is extrapolated from the percentage gained in the stage so far.
- `GET /jobs/{job_id}/stream` sends a named SSE event `progress` with `{percent, stage, eta_seconds}` after each batch of messages. Clients that listen for plain messages are not affected.

## Evidence collection strategy

`GET /evaluation/{eval_id}/strategy` (read right) returns, derived on every read and never stored:

- `narrative`: one paragraph in British English built from the counts the record holds. A clause whose numbers are missing is left out, so the string can be empty.
- `searches`: `[{query, database, filters, date_window, records_returned, run_date, source}]` with `source` `ponder` or `user`. `date_window` reads "2011 to 2026" or null; `records_returned` and `run_date` may be null.
- `counter_evidence`: the same row shape for the counter-evidence searches.
- `added_by_reviewers`: `[{kind: "search" | "reference", value, who, when, access?}]`. `who` is the member's name; `access` is `full text` or `abstract/metadata only` once a reassessment has read a reference.

Adding (full access, each answers with the new strategy payload):

- `POST /evaluation/{eval_id}/strategy/searches` with `{query, database?, filters?, date_from?, date_to?}`. The record count comes from Europe PMC at that moment and is null when the lookup fails. Both ends of the window or neither; HTTP 422 otherwise.
- `POST /evaluation/{eval_id}/strategy/references` with `{references: [{type, value}]}`, validated like override references and counted together with them against the limit of 20 and the duplicate check. The assessment is marked stale so a reassessment reads them.

The HTML and Markdown reports start the Evidence Collection Strategy section with the narrative and end it with an "Added by reviewers" list. Reports name no one ("added by a reviewer" and a date).

## KE structure

`GET /ke-eval/{eval_id}` also returns `structure`, read from the key event's structure and the AOP-Wiki snapshot (structure only, no free text):

```json
{"components": [{"process": "", "object": "", "action": ""}],
 "stressors": ["name"],
 "organ_term": "", "cell_term": "",
 "aops": [{"aop_id": "7", "title": "", "role": "MIE|KE|AO", "status": ""}]}
```

`status` is the OECD status held in the snapshot, empty when none. A custom key event, or a server without a snapshot, has an empty `aops` list. KE list rows (`/ke-evals`) and key-event directory rows (`/kes`) carry `public_id`, the assessment code `KE-<ke_id>-v<version>`; it is empty on a `/kes` row without an assessment.
