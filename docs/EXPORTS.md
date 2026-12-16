# Exports: what Ponder produces, and what every file is called

Ponder's assessments leave the application as files. This document is the
convention for naming them and the inventory of what each one contains.

It exists because the convention did not. Before `backend/synthesis/export_names.py`
there were roughly fifteen places that built a download name, each in the route
or renderer that happened to need one, and they did not agree:

| Name it produced | Where |
|---|---|
| `sample.zip` — for *every* evaluation | `backend/api/app.py` |
| `KER-log-<uuid8>.txt` | `backend/api/app.py` |
| `aop_<id>_v<n>.zip` | `backend/api/aop_routes.py` |
| `ke_<id>_v<n>_proposal.zip` | `backend/api/ke_routes.py` |
| `ker_<id>_v<n>.xml` | `backend/synthesis/aopwiki_page.py` |
| `ke_<id>_v<n>_report.md` | `backend/synthesis/ke_page.py` |
| `KER-report-<uuid8>.txt` | `frontend/.../EvaluationPanel.tsx` |
| `KER-<id>-v<n>.txt` | `frontend/.../DatabasePanel.tsx` |
| `ponder-aop-<id>-v<n>-pathway.svg` | `frontend/.../pathwayExport.ts` |
| `KER-graph-<uuid8>.png` | `frontend/.../NetworkGraph.tsx` |
| `ponder-failed-job-<id8>.txt` | `frontend/.../JobProgress.tsx` |

`sample.zip` is the one worth dwelling on: every AOP-Wiki ZIP of every
evaluation downloaded under that one name, so the second one a user saved
became `sample (1).zip` and the third `sample (2).zip`, and nothing in the file
said which assessment it held. The reason a bug like that survives is not that
anybody chose it. It is that there was nowhere to put a name except beside the
other fourteen, and no document saying what a name should look like. Hence this
one.

---

## 1. The grammar

```
ponder_<subject>_<kind>_v<version>_<stamp>.<ext>

ponder_AOP-37_report_v3_20261214T1042Z.md
ponder_KER-31_proposal_v2_20261210T0900Z.zip
ponder_KEx-uke-a1b2c3d4_page_v1_20261101T1615Z.html
```

Built in exactly one place, `backend/synthesis/export_names.py`. Nothing else in
the backend may construct a download name; `tests/unit/test_export_filenames.py`
enumerates the source tree and fails if a new site appears.

### `ponder_`

A fixed prefix. It says who made the file, and it also guarantees that no name
Ponder produces can collide with a Windows reserved device name (`CON.txt`,
`AUX.md` and the rest), because none of them can start with `ponder_`.

### `<subject>` — what the export is about

| Identifier on the record | Subject written | Why |
|---|---|---|
| `37` (an AOP) | `AOP-37` | The way the page and AOP-Wiki write it |
| `31` (a relationship) | `KER-31` | " |
| `100` (a key event) | `KE-100` | " |
| `PRU00007` (Ponder-authored KER) | `KERx-PRU00007` | The `x` marks it as **not** an AOP-Wiki accession |
| `uke:a1b2c3d4` (authored KE) | `KEx-uke-a1b2c3d4` | " |
| `user:a1b2c3d4` (from-scratch AOP) | `AOPx-user-a1b2c3d4` | " |
| none (a stub record) | `record-<uuid8>` | Stated, not silently blank |

The `x` matters because a file name is often the only thing a reader keeps. A
Ponder-minted identifier printed as `KER-00007` would read as a citation to
AOP-Wiki relationship 7, which is a different relationship assessed by different
people. `KERx-` cannot be read that way.

Every subject is NFKD-folded to ASCII, collapsed to `[A-Za-z0-9-]`, and capped
at 48 characters, so no name can carry `: \ / * ? " < > |` or a path separator.
A subject that is entirely non-ASCII degrades to the record's uuid prefix rather
than to an empty component.

### `<kind>` — what the file is

A **closed** vocabulary, `EXPORT_KINDS`. `export_filename` raises `ValueError`
on anything outside it. That refusal is the mechanism: a sixteenth name cannot
be added without adding a kind here and a row to the table in §2.

| Kind | Default extension | What it is |
|---|---|---|
| `report` | `.md` | The assessment as Markdown (also served as plain text) |
| `page` | `.html` | The same assessment as a styled, printable page |
| `proposal` | `.zip` | The submission bundle — page, XML, provenance, README |
| `aopwiki-xml` | `.xml` | The AOP-Wiki XML rendition |
| `handbook-assessment` | `.md` | The Handbook §4A–4G account with its Annex 1 tables |
| `summary-rollup` | `.md` | The KER confidence summary — a Ponder indicator, outside the Handbook |
| `origins` | `.csv` | One row per field: where its value came from |
| `provenance` | `.txt` | Source, release, checksum, retrieval time, run |
| `prov` | `.jsonld` | The same provenance as a W3C PROV-O graph |
| `readme` | `.md` | The bundle README on its own |
| `session-log` | `.txt` | The run's session log |
| `job-log` | `.txt` | A failed job's log — the one name no record can supply |
| `pathway` | `.svg` | **Reserved.** The AOP pathway figure |
| `ker-graph` | `.png` | **Reserved.** The relationship graph figure |
| `prisma` | `.svg` | **Reserved.** The study-selection flow figure |

The three reserved kinds are declared here and produced by nothing. They belong
to the visualisation and study-selection work, which can name its figures
without editing `export_names.py`.

### `v<version>` — the record's own version

Two assessments of the same relationship are two artefacts. `v2` is not a
revision of `v1`'s file; it is a different assessment of the same subject.

### `<stamp>` — when the content last changed

`YYYYMMDDTHHMMZ` in UTC, read from the record's `last_recomputed_at` and falling
back to `created_at`. **Never `datetime.now()`.**

This is the one decision in the module that earns its keep. Downloading an
unchanged record twice gives you the same file name twice, so you can tell "the
same export again" from "a new export" without opening either file. A name
stamped with the download time tells you only when you clicked.

The cost, stated rather than discovered: **re-assessing a record changes every
one of its export names.** A user who re-downloads after a recompute gets a
second file beside the first rather than an overwrite. That is correct — the two
files hold different assessments and should not share a name — but it is the
behaviour, and it is not a bug.

A record carrying neither timestamp (only a hand-built stub does) is stamped
`undated`. A name that looks stamped but is not would be worse.

### `<ext>`

Lower-cased and stripped of everything but letters and digits, so no extension
can smuggle a path separator. The whole name is capped at 120 characters.

---

## 2. Open owner decision: zero-padding numeric identifiers

`ZERO_PAD_NUMERIC_IDS` in `backend/synthesis/export_names.py`. One constant,
and the whole of the implementation.

| Setting | Name | Consequence |
|---|---|---|
| `False` **(the default today)** | `ponder_AOP-37_report_v3_….md` | Writes the identifier the way every Ponder page, and AOP-Wiki itself, writes it. A folder of exports sorts `AOP-37` before `AOP-9`. |
| `True` | `ponder_AOP-0037_report_v3_….md` | A folder of exports sorts in numeric order. The file name writes the identifier differently from every other surface, and a reader may take the padding for part of the id. |

Padding is the only mechanism that delivers correct sorting; writing the
identifier as everything else writes it is the only mechanism that keeps the
file name quotable. There is no setting that does both. The default is unpadded
because a wrong identifier is a worse failure than a wrong sort order, and
because the sort order is recoverable (sort by date, which the stamp makes
exact) while the identifier is not.

**This is unresolved and is in the owner's queue.** Flipping it is a one-line
change with no call-site edits, and `tests/unit/test_export_names.py`
`::test_zero_padding_is_one_constant_and_is_off_by_default` asserts both forms.

---

## 3. Inventory: every export, and what it contains

Produced on the **server** unless the last column says otherwise. Each route
names its file through `export_names.content_disposition`; the browser honours
that header (`frontend/src/session.ts` reads it), so the client displays names
and does not build them.

### Key event relationship (KER)

| Route | Kind | Media type | Contains |
|---|---|---|---|
| `GET /evaluation/{id}/report` | `report` | `text/plain` | The full assessment as Markdown: the three Handbook calls (§3G-i biological plausibility, §3G-ii empirical support, §3I quantitative understanding) with their narratives and uncertainties, the KER confidence summary, the evidence table, the grounded statements with their spans, the study records, the PRISMA counts, the run's provenance block |
| `GET /evaluation/{id}/report.html` | `report` | `text/html` | The same content as a printable page (served `inline`) |
| `GET /evaluation/{id}/aopwiki.html` | `page` | `text/html` | The AOP-Wiki KER page layout, section by section, with a per-block origin label on every section (served `inline`) |
| `GET /evaluation/{id}/aopwiki.zip` | `proposal` | `application/zip` | The submission bundle — see §4 |
| `GET /evaluation/{id}/xml` | `aopwiki-xml` | `application/xml` | The AOP-Wiki XML rendition, framed `status="proposal"`, with an origin entry per field |
| `GET /evaluation/{id}/session-log` | `session-log` | `text/plain` | Every step the run took, in order, with timings |
| `GET /evaluation/{id}/graph` | — | `application/json` | A graph payload, read by the UI; not a download |

### AOP

| Route | Kind | Media type | Contains |
|---|---|---|---|
| `GET /aop/{id}/report?format=md` | `report` | `text/markdown` | The AOP assessment: the key-event table, the relationship table, essentiality (one call for the whole AOP, §4B), the weight-of-evidence account, provenance |
| `GET /aop/{id}/report?format=html` | `page` | `text/html` | The same as a printable page (served `inline`) |
| `GET /aop/{id}/aopwiki.zip` | `proposal` | `application/zip` | The submission bundle — see §4 |

### Key event (KE)

| Route | Kind | Media type | Contains |
|---|---|---|---|
| `GET /ke-eval/{id}/report?format=md` | `report` | `text/markdown` | Each completed field with its Handbook section, its policy label (who wrote it) and, for a grounded draft, a sentence-to-span table; then the sections not completed, listed rather than omitted |
| `GET /ke-eval/{id}/report?format=html` | `page` | `text/html` | The same as a printable page |
| `GET /ke-eval/{id}/report?format=xml` | `aopwiki-xml` | `application/xml` | The key event as an AOP-Wiki `<data>` document with a machine-readable field-policy block |
| `GET /ke-eval/{id}/report?format=pdf` | `page` | `application/pdf` | The page, rendered by WeasyPrint. Returns 503 naming the missing library when the engine is not installed |
| `GET /ke-eval/{id}/proposal.zip` | `proposal` | `application/zip` | The submission bundle — see §4 |
| `GET /ke-eval/{id}/prov.jsonld` | `prov` | `application/ld+json` | The PROV-O provenance graph on its own |

### Produced in the browser

These cannot be named by the server, because the server never sees the file.
They follow the same grammar, built from the names the record's payload carries.

| File | Kind | Where |
|---|---|---|
| Pathway figure | `pathway` (reserved) | `frontend/src/components/pathwayExport.ts` |
| Relationship graph | `ker-graph` (reserved) | `frontend/src/components/NetworkGraph.tsx` |
| Failed job log | `job-log` | `frontend/src/components/JobProgress.tsx` |

The failed-job log is the **one** documented exception to "the server names the
file". A job that failed before a record existed has no record to take a
subject, a version or a stamp from. It is named
`ponder_job-<jobid8>_job-log_<stamp>.txt` from the job's own start time.

---

## 4. What a proposal bundle contains

Every bundle (`aopwiki.zip`, `proposal.zip`) carries the same four provenance
files, attached by one function — `export_bundle.attach_bundle_files` — so
"every ZIP contains the README" cannot be true of one export and false of
another.

| Entry | Grammar? | What it holds |
|---|---|---|
| `proposal.htm` | **fixed** | The assessment, laid out for reading and printing |
| `AOP-Wiki.htm` | **fixed** | The same page under its previous file name, kept for one more MINOR release |
| `README.md` | **fixed** | What the bundle is, how to submit it, and what it is not |
| `PROVENANCE.txt` | **fixed** | Source, release, checksum, retrieval time, run fingerprint |
| `origins.csv` | **fixed** | One row per field: where its value came from |
| `prov.jsonld` | **fixed** | The same provenance as a W3C PROV-O graph |
| `fields.csv` (KE only) | **fixed** | One row per field: its policy, its author, its spans |
| `AOP-Wiki_files/…` | **fixed** | The CSS and logo the page needs offline |
| `ponder_<subject>_aopwiki-xml_v<n>_<stamp>.xml` | yes | The AOP-Wiki XML rendition |
| `ponder_<subject>_report_v<n>_<stamp>.md` | yes | The same assessment as Markdown |
| `XML_NOT_EXPORTED.txt` | **fixed** | Present only when the XML builder refused the record, and it says why |

**Why the split.** The grammar governs names that *leave* Ponder — what lands in
a downloads folder, where collisions and sort order are the user's problem.
Inside a ZIP, an entry path is a contract with whatever script reads the bundle,
so the entries a script is likeliest to have hardcoded keep their names
permanently. The two that moved to the grammar are the two that already carried
an ad-hoc, version-dependent stem (`ker_31_v1.xml`, `ke_100_v1_report.md`) — no
script can have hardcoded those, because they already changed with every
version.

The bundle's own README states this split too, so a submitter reading the ZIP
does not have to come here.

---

## 5. The Handbook / non-Handbook split

Two kinds exist to keep one distinction visible in the file name itself.

- **`handbook-assessment`** — the OECD AOP Handbook account. For a relationship
  that is three separate calls: biological plausibility (§3G-i), empirical
  support (§3G-ii) and quantitative understanding (§3I). **These are the
  headline result.** Each is rated independently and each carries its own
  narrative and uncertainties.

- **`summary-rollup`** — the *KER confidence summary*. This is a Ponder
  convenience computed from the three calls; it is **not a Handbook element**.
  The Handbook defines no single confidence value for a relationship, and
  AOP-Wiki has no field for one.

The rule both kinds exist to enforce: **no export carries one without the
other.** A file that showed only the roll-up would present a Ponder indicator as
if it were the Handbook's verdict. A file that showed only the three calls would
leave the number the UI displays unexplained. Where the AOP-Wiki XSD requires a
single value on an element (`relationship/evidence`), the roll-up goes there,
because the schema permits nothing else — and the human-readable renditions
carry all four values, each labelled.

**`Not Specified` means not assessed.** The AOP-Wiki schema requires a value on
every relationship, so an unassessed relationship exports as `Not Specified`
rather than being omitted. It does not mean *assessed and found weak*. Every
surface that prints it says so beside it.

There is no AOP-level High/Moderate/Low anywhere in any export. Essentiality
(§4B) is one call for the whole AOP and is printed as such; nothing else at AOP
level is rated, because nothing else at AOP level was assessed.

---

## 6. The cut-over

Names changed on the release that introduced this document. Files already
downloaded are not renamed and no redirect exists — there is no registry of what
was downloaded, and a redirect would have nothing to redirect to.

A script that hardcodes a *downloaded* file name breaks: `sample.zip`,
`aop_<id>_v<n>.zip`, `ke_<id>_v<n>_proposal.zip`, `KER-log-<uuid8>.txt`, and the
two stemmed entries inside each ZIP. A script that reads a *fixed* bundle entry
— `proposal.htm`, `AOP-Wiki.htm`, `README.md`, `PROVENANCE.txt`, `origins.csv`,
`prov.jsonld`, `fields.csv` — is unaffected, by design.

---

## 7. Where this is enforced

| File | What it holds |
|---|---|
| `backend/synthesis/export_names.py` | The grammar. The only place a name is built. |
| `tests/unit/test_export_names.py` | The grammar's properties: determinism, the content-time stamp, the closed vocabulary, filesystem safety, the padding switch. |
| `tests/unit/test_export_filenames.py` | That the grammar is *used*: bundle entries conform, `sample.zip` is gone, and no new site in `backend/` builds a name of its own. Carries an explicit, shrink-only list of the sites that still do. |
| `backend/synthesis/export_bundle.py` | The four provenance files and the README that describes the split. |
