# Ponder: revised audit and checklist, 2026-12-09

**Status:** plan only. No code, migration or commit has been made. Every task stays unstarted until the owner gives an explicit go-ahead.
**Base:** the 2026-12-02 audit (`docs/audit/2026-12-02/`, 187 tasks, 51 P0), which this document revises. It does not replace it.
**Inputs:**
- Owner requests of 2026-12-09.
- OECD AOP Developers' Handbook v2.8 (PDF).
- ENV/JM/MONO(2013)6 and ENV/CBC/MONO(2021)22.
- The Methods2AOP paper.
- The AOP-KB / AOP-Wiki Sustainability Plan v1.
- The AOPWikiRDF repository.
- Seven specialist reviews: frontend-ux, security-reviewer, dataviz-specialist, code-architect, aop-wiki-specialist, data-steward (two passes) and a web survey.

**How to read a task.** It is written as `ID · priority · effort · title`, followed by *Action*, *Done when* and *Depends*.
- **Done when:** the falsifiable test. A task is finished when that test exists and passes, not when the code looks right. This is the audit's rule, unchanged.
- **Priority:** P0 means it blocks the goal it sits under; it does not mean urgent.
- **Existing task IDs** (LS-, CS-, HB-, AO-, DX-, UX-, LLM-, TX-, ST-, VZ-, CA-) refer to `PONDER_CHECKLIST_2026-12-02.md`.
- **New-task prefixes:**

| Prefix | Lane | Reviewer |
|---|---|---|
| NU | interface | frontend-ux |
| NS | identity and secrets | security-reviewer |
| NV | chart colour | dataviz-specialist |
| NA | architecture | code-architect |
| NH | Handbook and third-party rules | aop-wiki-specialist |
| NM | methods catalogue | data-steward |
| NF | FAIR and citation | data-steward |
| NO | ontology and vocabulary | data-steward |
| NR | AOPWikiRDF reuse | coordinator, from the web survey |

**What was run and what was only read.**
- **Run:**
  - Text extraction of the three OECD PDFs, and a substring comparison of the Handbook constants in `prompts.py` and `essentiality.py` against the 2.8 PDF.
  - A colour-contrast and colour-vision script for the chart palettes.
  - A dependency install into a scratch venv. It **failed** on TLS (see Phase 0).
- **Not run:** the test suite, the backend and the frontend.
- **Everything else** in this document comes from reading code and documents.

---

## 1. What changed since the 2026-12-02 audit

1. **The owner wants to run the app from the `ponder` repo on Windows.** That needs a new Phase 0 (run locally) ahead of the audit's Phase 1.
2. **Ponder is an independent third-party tool** (Sustainability Plan v1, §6–§8). It is not part of AOP-Wiki or AOP-KB. This adds a compliance layer that runs through every phase (§3). Four P0 tasks follow from it: source labels, the non-authoritative statement, framing exports as proposals, and a single source adapter.
3. **The Handbook 2.8 PDF changes several Handbook findings.**
   - The PDF has lettered sections, page numbers and line numbers.
   - HB-02's premise is false against the PDF: the variants the audit reported come from the 2.8 web page. HB-02 drops from P0/M to P1/S.
   - HB-05 and AO-07 were wrong in substance. The default licence is CC BY-SA, not "All rights reserved".
   - The non-adjacency caveat in `aop_orchestrator.py:70-77` misstates the Handbook (p.25 ll.957-958).
4. **New features requested:**
   - ORCID sign-in, with administrator approval and admin-granted project membership;
   - all secrets encrypted;
   - user editing in a right-side panel;
   - an AOP assessment tab in the Console;
   - AOPs inside projects;
   - KE and AOP pages completed from full texts;
   - KE and AOP export;
   - Handbook edge conventions on the pathway diagram;
   - editable annotations, including user-authored KEs and KERs;
   - separate bar and donut colours;
   - the biomech link.
5. **Privacy model (owner, 2026-12-09):**
   - Users control the privacy of their projects and of each project component.
   - Statements that are extracted and validated are **always** shared with every user through the Evidence bank, whatever the project's privacy.
   - Today projects are members-only, with no visibility setting (`accounts.py:225-249`). `GET /statements` is open to any signed-in user (`policy.py:61`). Bank entries survive deletion of their evaluation (`admin.py:381-392`).
   - Bank rows carry `evaluation_id` and `ker_id`. A custom KER id is made from its KE titles (`custom:ke25--x-slug`), so the bank leaks private titles today.
   - Tasks NP-01 to NP-04 cover this.
6. **Professional versioning and release notes,** so that everything can be traced (NRL-). **Terms of Service**, modelled on the structure of MINERVA's (NT-).
7. **New infrastructure workstreams:**
   - a KE-to-methods catalogue based on Methods2AOP;
   - FAIR and citation tracking;
   - ontology annotation and term harmonisation, which must drive search, dedup, validation and export, not only labels;
   - reuse of AOPWikiRDF.
6. **Duplicates removed.** Each merged item is listed once below, with what it absorbs:
   - The four Python-floor tasks and the six fixture tasks become one task each.
   - LS-31 and CS-04 become one task.
   - Overlapping proposals from the specialists are merged (crosswalk in §8).

---

## 2. Critical path, in one screen

```
Phase 0  Run it locally (Windows, TLS, launcher, import into ponder repo)
   │
Phase 1  Make it checkable (Python floor, fixtures, frontend toolchain, CI)
   │
   ├──► Phase 4  Withdraw what is not true  (parallel with everything from here on)
   │
Phase 2  Close exposures; identity and secrets (jobs, CORS, AEAD, pending tier, admin audit,
   │      project scoping incl. AOPs, then ORCID)
   │
Phase 3  Traceability and third-party identity (fingerprints, spans, provenance block,
   │      source labels, vocabulary module, repository identity files)
   │
Phase 5  Deployable and foundations (DuckDB cursors, source adapter, entity ids,
   │      ontology layer, snapshot releases)
   │
Phase 6  Measure (unchanged)
   │
Phase 7  Extend: 7A interface · 7B projects and AOP assessment · 7C authoring ·
          7D page completion · 7E export · 7F methods catalogue · 7G vocabulary and FAIR ·
          7H federation readiness
```

**Gates.**
- The audit's gates G1 to G5 stand.
- **G0 (new):** the owner can run the app locally and the unit suite collects.
- **G6 (new):** third-party compliance. NA-21, NH-22, NA-22 and NA-26 must pass before any instance is reachable by anyone except the owner.

---

## 3. Third-party compliance (Sustainability Plan v1, doi:10.5281/zenodo.23232616)

> The coordinator read the owner's copy of the Plan. The agents worked from a summary of §6, §7.2, §7.3, §8.1.4 and §8.3, so their citations of the Plan are **unverified**. Before G6, check them against the Plan.

**Principles that bind every task:**
1. **Public interfaces only.** Ponder reads AOP-KB content only through public exports and interfaces, and only through one adapter (NA-19).
2. **Source, version and status on everything.** Every piece of AOP-Wiki-derived content shows its source, release, snapshot checksum, retrieval time and status. This applies per field, not once per page (NA-20, NA-21).
3. **Two status systems, never merged.**
   - `wiki_status`: OECD status and licence, quoted as ingested and labelled "per AOP-Wiki snapshot X".
   - `ponder_status`: machine-drafted / human-edited / checked in Ponder by a named user.
4. **AI output is not authoritative.** A Ponder sign-off is local quality control. It is never "review", "endorsement", "validated" or "approved" unless qualified with "in Ponder" (NH-22, NA-23).
5. **Exports are proposals for human submission** through AOP-Wiki's own author interface. Ponder never writes to AOP-Wiki (NA-22).
6. **No Core functions in Ponder.** Ponder builds no scientific review, compliance check, endorsement, publication queue or AOP-KB snapshot (No.344 ¶10-11, ¶17, ¶32). The aop-wiki-specialist withdrew its earlier suggestion of a review workflow.
7. **Ready for AOP-Wiki 3.0 / EMOD.** The adapter (NA-19), the id crosswalk (NA-24) and the EMOD-aligned catalogue (NM-03: Assay, Observation for KEs, Evidence for KERs) turn a 3.0 migration, or a later decision to federate, into mapping work rather than a rewrite. Federation is owner decision OD-12.

**Existing items that must be reworded, not removed:**

| Item | Rewording |
|---|---|
| TX-03 export fitness | A Ponder safety check, never an approval status. |
| `is_canonical` (DX-04 field 4) | Label it "Ponder-preferred version". |
| `accept-complete` / `validate` routes (`app.py:996`, `:2793`) | "Checked in Ponder by X". |
| DX-07, UX-01, TX-13 | Same rule as above. |
| P-09, benchmark, A-05 | "Comparison with source", never correct or incorrect against an authority. Not a re-assessment of an endorsed AOP. |
| A-08 AOP networks | Built from public exports only, carrying snapshot labels, with no parallel registry. |
| H-18 OECD status | Displayed only as ingested. |
| "AOP-Wiki page replica" (`AopAssessment.tsx:114-118`, `EvaluationPanel.tsx:730`) and "matches AOP-Wiki KER page layout" (`ker_page_order.py:6`) | NA-22 and NA-26 retire these phrases. |

---

## 4. The revised checklist

### Phase 0. Run it locally (new; ahead of everything)

*The owner must be able to verify work from the `ponder` repo on this Windows 10 machine (Python 3.12, Node 24).*

**Blocker found on this machine.** Python and Git Bash `curl` fail TLS verification for pypi.org and aopwiki.org: `SSLCertVerificationError: unable to get local issuer certificate`. Avast's HTTPS scanning re-signs traffic with a root CA that Python's `certifi` does not trust. `npm ping` works.
- **Effect:** `pip install` fails. The running app could not reach AOP-Wiki, Europe PMC or NCBI either, because `httpx` uses `certifi` and `backend/` has no `verify=` setting.
- **Fix, either one:**
  - export the Avast root CA to PEM and set `SSL_CERT_FILE`, `PIP_CERT` and `REQUESTS_CA_BUNDLE`;
  - or turn off Avast's HTTPS scanning.
- **Never** use `--trusted-host`.

- [ ] **NA-03** · P0 (locally) · S · **TLS trust diagnostics**
  *Action:* `scripts/ponder.py doctor` probes pypi.org, aopwiki.org, europepmc.org, huggingface.co and registry.npmjs.org. On failure it names the failing host and the environment variable to set.
  *Done when:* with an untrusted proxy CA, `doctor` names the host and the variable. With the CA set, every probe passes. `doctor` also reports an **expired server certificate** separately from an untrusted issuer, and never suggests turning verification off. On 2026-12-09 aopwiki.org's own GoDaddy certificate (`*.aopwiki.org`) expired at 17:25 UTC, and that is not a local fault. The offline route through `AOPWIKI_DUMP_PATH` is documented for that case.
**Primary route: WSL2.** The owner proposed running Ponder through WSL. Checked 2026-12-09:
- WSL2 is installed, with Ubuntu 26.04 LTS running as the default distribution.
- 8 cores, 15 GB RAM, 852 GB free.
- Python 3.14 is the system Python, and `ensurepip` is absent (`python3-venv` is not installed).
- `uv 0.12.21`, Node 22.22 and npm 9.2 are present.
- pypi.org is reachable from inside WSL.

`start.sh` then runs unchanged: `.venv/bin/python`, `curl`, `seq` and `kill` all behave on Linux. WSL2 forwards `localhost`, so the Windows browser opens `http://localhost:5173`.

Three things to get right:
1. **Use Python 3.12, not the system 3.14.** `uv venv --python 3.12 .venv` makes uv fetch its own 3.12, which needs no `ensurepip`. Python 3.14 is above the floor (LS-35), but torch and duckdb wheels for it are not guaranteed.
2. **Keep the checkout on the Linux filesystem** (`~/ponder`) and open it with VS Code's WSL extension. On `/mnt/c`, `npm install` and file watching are slow. A single folder also cannot hold both a Windows and a Linux `.venv` or `node_modules`.
3. **`.env` must reach the environment.** Neither the backend nor `start.sh` reads `.env`. Until NA-01 lands, run `set -a; . ./.env; set +a; ./start.sh`. Inside WSL the snapshot is at `/mnt/c/Users/Luiz Ladeira/dox/ponder-data/aop-wiki-snapshot-2026-10-01.xml`; quote it in `.env` because the path has a space.

From Windows, one command: `wsl -d Ubuntu --cd ~/ponder -- bash -lc 'set -a; . ./.env; set +a; ./start.sh'`

- [ ] **NA-01** · P0 · S · **Launcher** (absorbs NU-12). **Rescoped:** WSL first, native Windows second.
  *WSL part, P0:*
  - `start.sh` exports `.env` when it exists.
  - It also refuses a venv whose Python is outside the supported range.
  - Add a `ponder.cmd` / `start.ps1` that is a single `wsl --cd` call into the checkout.
  *Native Windows part, demoted to P2:* the `scripts/ponder.py` launcher described below.
  *Done when, WSL part:* from Windows, `ponder.cmd` brings up `:8010/health` and `:5173` with `.env` values in effect, and Ctrl-C leaves both ports free.
  *Native Windows part (P2), details:*
  *Action:*
  - Add `scripts/ponder.py` (standard library only) with subcommands `doctor`, `setup` and `run`, plus thin `start.ps1` and `start.sh` shims.
  - Resolve the venv interpreter as `.venv/Scripts/python.exe` on Windows and `.venv/bin/python` elsewhere.
  - **Load `.env` into the child environment.** The backend never reads `.env`; it has no dotenv import.
  - Set `PYTHONUTF8=1`, resolve `npm.cmd` with `shutil.which`, and poll `/health` with `urllib`.
  - On exit, kill both process trees (`taskkill /T`).
  *Done when:*
  - on a clean Windows checkout, `doctor` exits 0;
  - `python scripts/ponder.py` makes `:8010/health` and `:5173` return 200;
  - after Ctrl-C, nothing is listening on either port;
  - the same command passes in Linux CI.
- [ ] **NA-02** · P0 · M · **Bring the code into the `ponder` repo** *(owner approval required: this is a commit)*
  *Status 2026-12-09:* the working tree has been copied into the `ponder` repo and organised: loose root files moved to `docs/` and `design/`, a new `.gitignore` excludes the transfer folder, `.env`, `data/` and keys, `SECURITY.md` added, README updated. Nothing is committed yet, and the legacy-history branch has not been created.
  *Action:*
  1. Move `ponder_transfer_2026-12-09/` out of the working tree first. It contains a nested `.git`, which `git add .` would embed as a gitlink.
  2. `git fetch <transfer repo> claude/relaxed-hopper-lyaya2:legacy/bh-agents`, keeping the history read-only.
  3. Copy the working tree, without `.git`, `.env`, `data/`, `test_runs/` or other artefacts, as one commit citing base `ba415d1`.
  4. Resolve the README, `docs/` and `.claude/` collisions. Drop `BH_agents.Rproj`.
  5. Remove `.claude/` from the imported `.gitignore`.
  6. Add `.gitattributes` (`* text=auto eol=lf`, `*.sh eol=lf`).
  *Done when:*
  - `git ls-files` contains no `ponder_transfer*`, `.env`, `data/` or `test_runs/`;
  - a fresh clone plus `ponder.py setup` reaches `pytest tests/unit` collection (green after Phase 1).
- [ ] **NA-18** · P1 · S · **Windows hygiene**
  *Action:* UTF-8 on every `read_text`/`write_text` (`settings_mgr.py:268-280`). Replace the `/tmp/grounding_logs` default (`grounding_diagnostics.py:20`). Add `"test"` to `frontend/package.json` (shared with UX-04).
  *Done when:* the unit suite passes on Windows with a non-ASCII settings value, and no `/tmp` path remains in `backend/`.

**First-run notes for the owner:**
- `data/` was deliberately left out of the transfer, so the app starts empty: no 62 stored assessments and no statement bank.
- **The AOP-Wiki snapshot is already in place (2026-12-09), outside any repo.** aopwiki.org was unreachable that day, so the snapshot was prepared from the local copy of the quarterly release.
  - **File:** `C:\Users\Luiz Ladeira\dox\ponder-data\aop-wiki-snapshot-2026-10-01.xml` (49.6 MB), with a `.meta.json` sidecar in the format `settings_mgr._write_snapshot_meta` writes.
  - **Release:** 2026-10-01 quarterly.
  - **Checksums:** XML sha256 `68d69ec0…a313e`; source `.gz` sha256 `317c591d…4c70b`.
  - **Use it:** set `AOPWIKI_DUMP_PATH` to that path in `.env` (NA-01 loads it).
  - **Contents checked:** 599 AOPs, 1,602 KEs, 2,381 KERs, 757 stressors, 440 chemicals, 357 taxa and 1,121 KE components. 605 KEs have a non-empty `measurement-methodology`, matching NA-08's figure. The AOP and KER counts match `aop_full_assessment.csv` and `ker_assessment_census.csv` in the repo root.
  - **Not yet checked:** validation against the XSD, which needs lxml once the venv is set up.
  - **OECD status values in this release:** WPHA/WNT Endorsed 42, Under Development 91, Under Review 19. No AOP carries "ESCA Approved" or a legacy "EAGMST Approved", which is relevant to AO-14.
- The seed admin's default password must be changed on first login. LS-13 removes the default altogether.
- `PONDER_AUTH=off` is a single-user bypass for local checks only.
- `sentence-transformers` pulls in torch (a large install) and downloads `all-MiniLM-L6-v2` on first use.

**G0:** the owner opens `http://localhost:5173`, signs in, opens an AOP, and `pytest tests/unit` collects.

### Phase 1. Make it checkable (deduplicated: 11 tasks become 3)

- [ ] **LS-35** · P0 · S · **Python floor** (absorbs HB-15, CS-01, TX-10)
  *Action:* the recommendation is `requires-python >=3.12` with ruff `target-version = "py312"`. Record the decision in `DECISIONS.md` and add a CI job on the declared floor.
  *Done when:* the union of the four tests passes: `compileall backend/` on the floor interpreter in CI, and `tests/unit/test_python_floor.py`.
- [ ] **DX-03** · P0 · S · **Commit every test fixture** (absorbs HB-16, AO-01, TX-11, UX-05)
  *Action:* commit `tests/fixtures/` in full, including `two_ker_aop.xml` (one adjacent and one non-adjacent KER, as AO-01 specifies), `missing_adjacency_aop.xml`, and the frontend shape fixture generated from `AopEvaluationRecord.api_payload()`. Add a CI step that fails on an untracked fixture.
  *Done when:* `pytest tests/unit` runs with 0 errors, the three AOP modules run 75 tests, and `npm test -- --run` collects all ten files.
- [ ] **UX-04** · P0 · S · **Frontend typecheck, build and test** (absorbs VZ-15)
  *Done when:* `npm ci && npm run typecheck && npm run build && npm test -- --run` succeeds from a clean checkout, and CI uses `npm ci`.

**Versioning and release notes** (NRL-; started in Phase 1 so that every later change is recorded)

*Current state (read):*
- `VERSIONS.md` lists **1.0.0 (2026-11-25, tag `v1.0.0`, "current")**, but the only tag in the transfer repo is `prototype`.
- The code says `0.2.0` in four places: `pyproject.toml:11`, `frontend/package.json:3`, `backend/app_info.py:11`, `frontend/src/appInfo.ts:6`.
- `CHANGELOG.md` is organised by feature theme, not by version.
- Records carry a prompt bundle sha, a snapshot version and a schema migration number, but no app version or commit.

*Scheme.*
- **The application** follows SemVer 2.0.0, with Ponder-specific meanings:
  - **MAJOR:** a breaking change to the public API, the export formats or the vocabulary IDs; a schema change without an automatic migration; or a change to the assessment method that alters what a rating means.
  - **MINOR:** new features, backward-compatible migrations, new export fields.
  - **PATCH:** fixes that change no output contract.
  - Pre-releases are `-rc.N`.
  - Deprecated routes and fields live for one MINOR release (for example the `aopwiki.zip` alias in NA-22).
- **Components are versioned independently** and stamped on every record and export, because any one of them can change an output:

| Component | Identifier | Where it comes from |
|---|---|---|
| Application | SemVer + git commit + dirty flag | `pyproject.toml` (single source) |
| Database schema | migration number | `schema_meta` |
| Assessment method | `METHOD_VERSION` (SemVer) | NRL-04 |
| Prompts | `prompt_bundle_sha` | LLM-08 |
| Handbook rubric | edition, e.g. "2.8 PDF" | HB-02 |
| Export formats | `EXPORT_FORMAT_VERSION`, JSON-LD context version | NA-12, NF-06 |
| Vocabulary | vocabulary module version; ontology releases | NO-01, NM-02 |
| Source data | AOP-Wiki release + sha256 | NA-20 |
| Models | provider model ids | AO-02 |
| Data releases (Evidence bank, catalogue) | CalVer `YYYY.MM.N` + DOI | NRL-09 |

*Release notes:*
- `CHANGELOG.md` in Keep a Changelog 1.1.0 format, with an `Unreleased` section and the headings Added / Changed / Deprecated / Removed / Fixed / Security.
- Two Ponder-specific headings, mandatory in every release:
  - **Assessment-affecting changes:** anything that could change a rating or a statement if a run were repeated.
  - **Migrations:** what to back up, and what runs.
- Every entry cites its task ID (e.g. `NS-06`) and its PR or commit.
- Commit messages follow Conventional Commits; the team's commit-reviewer agent checks them.

- [ ] **NRL-01** · P0 · S · **One source for the version number** (absorbs TX-02)
  *Action:*
  - `pyproject.toml` is the only place the version is written.
  - `app_info.py` reads it through `importlib.metadata`.
  - `frontend/package.json` and `appInfo.ts` are generated or checked at build time.
  - Correct `VERSIONS.md` so that 1.0.0 is shown as "prepared, never tagged" (OD-27).
  *Done when:* TX-02's test passes, and a grep finds no other hard-coded version string in `backend/` or `frontend/src`.
- [ ] **NRL-02** · P1 · S · **`docs/VERSIONING.md` policy**
  *Action:* write down the SemVer meanings above, the component table, the deprecation window, and API versioning: OpenAPI `info.version` equals the app version, and a breaking API change moves to a `/v2` prefix.
  *Done when:* the document exists, and a test asserts that every component in the table is exposed by `/about` (NRL-08).
- [ ] **NRL-05** · P1 · S · **Release notes discipline**
  *Action:*
  - Convert `CHANGELOG.md` to the format above. Move the existing feature-themed content under "Pre-1.0 history".
  - CI checks that a change to `backend/`, `frontend/src`, `schema/` or the prompts adds an `Unreleased` entry. A `no-changelog` label skips the check for chores.
  - CI checks commit-message format.
  *Done when:* the CI check fails on a fixture PR with no changelog entry, and the changelog parses into versions and categories.
- [ ] **NRL-03** · P0 · M · **Build identity on every record and export** (Phase 3; extends AO-02, DX-04, NA-20)
  *Action:*
  - Stamp app version, commit and dirty flag on KER, AOP and KE records, bank entries and every export's provenance block, together with schema, method, prompt, rubric, export-format, vocabulary and snapshot versions.
  - A run from a dirty tree is labelled `+dirty` and can never be tagged as a release.
  *Done when:* a new record carries every component; the export provenance block prints them; a fixture run from a dirty tree is marked `+dirty`.
- [ ] **NRL-04** · P1 · S · **Assessment-method version** (Phase 3)
  *Action:* add a `METHOD_VERSION` constant plus a recorded map from `prompt_bundle_sha` and rubric constants to method version.
  *Done when:* CI fails when the prompt bundle or a rubric constant changes without both a `METHOD_VERSION` bump and an entry under "Assessment-affecting changes". Reports print the method version beside every rating.
- [ ] **NRL-06** · P1 · M · **Release procedure** (Phase 5): `docs/RELEASING.md` plus `scripts/release.py`
  *Action:*
  - Preflight: clean tree; the gate test suites (G1 to G6) green.
  - Bump the version; date the changelog section; update `CITATION.cff` and `codemeta.json` (NF-01).
  - Create an annotated, signed tag `vX.Y.Z` (OD-28).
  - Publish a GitHub release with the notes, a CycloneDX SBOM, `pip-audit` and `npm audit` reports, and sha256 checksums of the artefacts.
  *Done when:* a dry run on a fixture repo produces the tag, the notes, the SBOM and the checksums, and it refuses on a dirty tree or a failing gate.
- [ ] **NRL-08** · P2 · S · **Version visible to users** (Phase 5)
  *Action:* `/health` and `/about` return every component version; the UI footer and About panel show the app version and short commit; every export's footer carries them.
  *Done when:* a component test reads them from the About panel and an API test reads them from `/about`.
- [ ] **NRL-07** · P2 · S · **Archive each release on Zenodo with a DOI** (7G, OD-08)
  *Done when:* the DOI of release N appears in `VERSIONS.md` and in `CITATION.cff`.
- [ ] **NRL-09** · P2 · S · **Versioned data releases** (7G)
  *Action:* Evidence-bank and catalogue dumps as CalVer datasets, each with its own changelog and DOI, recording the generating app version and snapshot release.
  *Done when:* a dataset export carries its version, the app version and the snapshot release, and a second export with no changes reproduces the same content hash.

**G1:** both suites are green in CI on Linux and Windows, and NRL-01 and NRL-05 are in force.

### Phase 2. Close the exposures, then identity and secrets

*The order follows the security review's principle: get the server's tiers right before adding a second way in.*

**2a. Exposures that already exist** (the audit's Phase 2, corrected)

- [ ] **LS-31** · P0 · S · **Job routes: no key in responses, owner check** (absorbs CS-04)
  *Action:* CS-04's allowlist projection, plus an `owner_id` on every job, with a missing owner treated as deny. Covers `_jobs`, the AOP jobs dict (`aop_routes.py:299-322`) and `_download_jobs` (`app.py:398`).
  *Done when:* CS-04's test passes, and a pending user also gets 404.
- [ ] **NS-08** · P0 · S · **No secret in any response** (written first, as a failing test)
  *Action:* seed known values (user key, ephemeral key, server key, session token, ORCID client secret, KEK), then walk every `ROUTE_POLICY` route as admin, member and non-member.
  *Done when:* no body, header or log line contains any seeded value, and a deliberately added `api_key` field turns the test red.
- [ ] **LS-32** · P0 · S · **File modes** — extended to the KEK, rotated keys, `settings.json`, `.wal`, the ledger and backups. The KEK file must not live under `PONDER_DATA_DIR`.
- [ ] **LS-33** · P0 · S · **Throttling** — extended to `/auth/orcid/*`, the token exchange and the admin password reset. Counted by account and by address. The refusal must not leak whether an account exists.
- [ ] **LS-34** · P0 · S · **Headers and CORS** — an exact origin allowlist from the environment; `Cache-Control: no-store` on `/auth/*`; `frame-ancestors 'none'`; `form-action` allowing the ORCID host; HTTPS required for any OAuth redirect outside localhost.
- [ ] **LS-13** · P0 (raised) · S · **Seed admin** — random password printed once, `PONDER_ADMIN_EMAIL` required, and the personal address committed in source removed.
- [ ] **LLM-01, LLM-04, LLM-06** · P0 — unchanged from the audit.

**2b. Secrets at rest** (the audit's P-10/O-02 were missing from the checklist; these tasks replace them)

- [ ] **NS-06** · P0 · M · **Authenticated encryption with a key-encryption key (KEK) outside `data/`** (absorbs LS-42, raised from P2)
  *Action:*
  - Add `cryptography` as a pinned dependency (owner decision OD-05).
  - Envelope encryption: AES-256-GCM under `PONDER_KEK`. Ciphertext is prefixed `v2:kid:` and binds the record id as associated data.
  - Decryption raises `SecretUnreadable`, never returns `""`.
  - Production refuses to start without a KEK.
  - `scripts/rotate_kek.py` rotates keys.
  *Done when:*
  - a round trip works;
  - one flipped byte raises;
  - a ciphertext moved to another row fails;
  - rotation re-wraps every row;
  - starting without a KEK names `PONDER_KEK`.
- [ ] **NS-07** · P0 · M · **Encrypt or remove every other secret; migrate clear-text rows**
  *Action:*
  - `sessions.api_key_ephemeral`: keep in memory only, or encrypt.
  - Session tokens and stream tickets: store `SHA-256(token)` instead of the token.
  - `settings.json` keys: store as `enc:v2:` values, written atomically at mode 0600, and no longer copied into `os.environ`.
  - `scripts/migrate_secrets.py`: idempotent; run on a backup first.
  *Done when:* a byte search of the database, `.wal` and `settings.json` for a seeded key and a seeded token finds nothing, and a second migration run is a no-op.

**2c. Identity tiers, membership and ORCID**

- [ ] **NS-01** · P0 · M · **`pending` and `rejected` roles; an `approved` tier below `signed_in`**
  *Done when:* a walk of every route as a pending user returns 403 for everything outside the allowlist (`/auth/me`, logout, mode, pending-status), and adding a new route as `signed_in` without placing it in a tier fails a test.
- [ ] **NS-04** · P0 · M · **Approval workflow, append-only admin audit log, transactional `PATCH /admin/users`, last-admin guard**
  *Done when:* each mutation writes one audit row with before and after values; a failing PATCH leaves the user unchanged; demoting the last admin is refused; the audit table has no update or delete route.
- [ ] **NA-05** · P0 · M · **AOPs and KEs in projects, with a policy hook** (absorbs NH-16's join table and NU-10's backend half; raises O-07 and LS-41 to P0)
  *Action:*
  - `project_items(project_id, item_kind, item_id, added_at, added_by)` in a new `entities_db.py` migration module.
  - Backfill existing AOPs into the Legacy project.
  - Extend the resolver at `auth.py:~520-545` to `aop_eval_id`, `ke_eval_id`, `authored_id` and `project_id`.
  - Re-class the 14 AOP routes from `signed_in` to project-scoped capabilities.
  *Done when:*
  - a non-member gets 404 on `GET /aop/{id}`, with the same body for an existing and an invented id;
  - a member of project A cannot read an AOP that is only in project B;
  - every route has a policy entry.
- [ ] **NS-05** · P0 · L · **Admin-granted membership** (owner decision OD-02)
  *Action:* `POST /projects` and the member routes become admin-only. Remove `grant_on_own_project`, or replace it with requests that an admin approves. Revoke membership on disable, reject or demotion.
  *Done when:* a creator who is not an admin cannot add members, and a revoked member loses access immediately, even with an existing session. The one route family allowed to return data that originates in a project is the Evidence-bank projection (NP-03), and the route-table test whitelists it explicitly.
- [ ] **NP-01** · P1 · M · **Project privacy, controlled by the project's owner** (OD-21)
  *Action:*
  - Add `projects.visibility` with three levels: `private` (members only; the default and the current behaviour), `platform` (every approved user can read, only members can write) and `public` (read without signing in, allowed only after G6 and the legal review).
  - The control belongs to the holder of `administer` on the project. A system admin can override.
  - Every change writes an NS-04 audit row.
  - The policy middleware decides access, in one place.
- [ ] **NP-02** · P1 · M · **Privacy per component**
  *Action:*
  - Components are AOP evaluations, KER evaluations, KE evaluations, authored KEs and KERs, and catalogue rows.
  - Each carries `visibility = inherit | private | platform | public`, defaulting to `inherit`.
  - A component may be *more* restrictive than its project. It may be more open only if OD-21 allows.
  - A component that sits in several projects (`evaluation_projects`, `project_items`) is readable by members of any of them, plus whoever its own visibility admits. Document the rule and test it.
  *Done when:* a matrix test covers {private, platform, public} × {member, non-member approved, pending, anonymous} × each component kind. Denials return 404 with identical bodies for existing and invented ids, and a member of project A never reads a private component of project B through a shared component.
- [ ] **NP-03** · P0 · M · **The Evidence bank is always shared, through a redacted projection**
  *Action:*
  - Every grounded statement (verbatim span + PMCID) and its validation records enter `statement_bank` and are readable by every approved user, whatever the visibility of the project or component they came from (OD-22 sets the exact scope).
  - The bank route returns a fixed projection only: statement text, quote and span, PMCID/PMID/DOI, section, KE/KER terms where the KER comes from AOP-Wiki, validation status and counts, and validator attribution (OD-06).
  - When the origin is private, the projection **omits** `evaluation_id`, project ids and names, the ids and titles of user-authored KEs and KERs, and run notes. It carries an opaque provenance token instead, which resolves only for members.
  - Bank reuse in other users' runs (`gather_bank_evidence`) stays on.
  - DX-05's "reused from KER x" wording becomes "reused from a prior assessment" when the source is private.
  - NA-04 removes the title-derived custom ids.
  *Done when:*
  - a statement extracted in a private project's evaluation appears in `GET /statements` for an approved non-member;
  - a grep over that response finds none of the seeded private strings (evaluation id, project name, authored KE title);
  - a pending user gets 403;
  - deleting the evaluation leaves the bank entry readable;
  - a run in another project can reuse the statement, and its export names no private origin.
- [ ] **NP-04** · P1 · S · **Tell users what is never private**
  *Action:* the project-creation dialog, the visibility control and the docs state that "statements extracted and validated in this project become shared evidence in the Evidence bank, visible to all users". The papers and mechanisms a private project reads therefore become visible through the bank, and the notice says so.
  *Done when:* a component test finds the notice beside the visibility control and in the creation dialog, and the privacy notice (NS-12) names the bank.
- [ ] **NS-02** · P0 · L · **ORCID sign-in** (authorization code with PKCE S256, `state` and `nonce`, `openid` scope only)
  *Action:*
  - Sandbox and production registrations are configured by environment; the client secret never goes in `settings.json`.
  - Verify the ID token (`iss`, `aud`, `exp`, `nonce`, JWKS) and the iD checksum.
  - Store the iD and display name only, and discard the provider tokens.
  - Hand the session to the SPA through a one-time `POST /auth/exchange`, never in a URL.
  *Done when:* against a stub provider:
  - a bad, replayed or missing `state`, `nonce`, `aud` or `iss` is refused;
  - no provider token is persisted;
  - a first sign-in creates a `pending` user with no memberships;
  - no session token appears in any `Location` header.
- [ ] **NS-03** · P0 · M · **Account linking**
  *Action:* never link by email. Linking happens only from a signed-in owner's session; an iD that is already bound is refused; an admin link writes an audit row.
- [ ] **NS-09** · P1 · S · **ORCID abuse limits**: caps on pending-account creation, generic errors, `no-store`, and an admin notice of new pending users.

**G2:** the audit's G2 plus NS-08, and the extended LS-43 route walk over six states: no session, pending, rejected, approved with no membership, each rights level, admin.

### Phase 3. Traceability and third-party identity

**The audit's Phase 3, unchanged:** AO-02, DX-01, DX-02, DX-04, DX-05, LLM-05, LLM-08.
**Changes:**
- **DX-07 and UX-01** are implemented as **NS-11**: attribution keyed on `users.id`; the ORCID iD shown as `https://orcid.org/<iD>` in exports; wording "checked in Ponder by X".
- **DX-04's 14 fields** gain the `SourceRef` block from NA-20.

- [ ] **NA-20** · P0 · M · **`SourceRef` on every derived record; `snapshot_releases` table** (absorbs DX-17, raised to P0, and NF-03)
  *Action:*
  - Add release date, sha256, source, platform version and retrieval time to KER, AOP, KE and authored records.
  - Legacy rows render "snapshot checksum not recorded".
  - Stub structures (`"stub"`) cannot be exported.
  *Done when:* a new record carries every field, a legacy record renders the "not recorded" sentence, and exporting a stub-based record is refused.
- [ ] **NA-21** · P0 · M · **Source and status labels on every surface** (absorbs NH-21 and the data-steward's "common source block")
  *Action:*
  - One module, `backend/synthesis/source_labels.py`, consumed by the UI payloads, MD, HTML, XML, ZIP, the docs page and the catalogue.
  - Labels are per field and per block.
  - `wiki_status` and `ponder_status` stay separate.
  *Done when:*
  - every renderer's output for a wiki-derived fixture contains the source, release date, checksum prefix and both statuses;
  - a block mixing wiki text and Ponder text shows both labels;
  - no ingested string renders without a label.
- [ ] **NH-22** · P0 · S · **Fixed independence statement** (absorbs NH-10; lives in TX-01's `policy_text.py`)
  *Action:* render this text on every page, report and XML `vendor-specific` block: "Ponder is an independent third-party tool, not part of AOP-Wiki or the AOP-KB. AI-generated or AI-assisted content here has no authoritative status unless it goes through expert review in the AOP-KB process."
  *Done when:* a grep test finds the constant in every renderer. A rendered-output test finds "endorsed", "reviewed", "approved" and "validated" only inside quoted AOP-Wiki values or qualified with "in Ponder".
- [ ] **NA-23** · P1 · M · **Ponder sign-off record for AI-drafted fields**
  *Action:* fields carry `drafted_by=llm` and `approved_in_ponder_by=<user>`, with a draft hash.
  *Done when:* an unsigned field shows "AI-drafted, not expert reviewed", and editing after sign-off resets the status.
- [ ] **NF-01** · P0 · S · **Repository identity files** (absorbs the data-steward's independent-tool statement task)
  *Action:* add `LICENSE`, `NOTICE`, `CITATION.cff`, `codemeta.json` and a licence field in `pyproject.toml`. The README and About page state the independent-tool scope (OD-07).
  *Done when:* a test parses `CITATION.cff` and `codemeta.json` and checks that both agree with `pyproject.toml` on name, version and licence.
- [ ] **NF-02** · P1 · S · **Sources register `docs/SOURCES.yaml`**, seeded from §7 of this document.
  *Done when:* a test fails on any entry missing a version, licence, access date or checksum where applicable, and fails on a name in `NOTICE` that is absent from the register.
- [ ] **NO-01** · P1 · M · **One vocabulary module and generator** (`backend/vocab/`, SKOS data)
  *Action:* the module emits the Python enums, the TypeScript types and the prompt enum lists, covering confidence, review status, run state, origin, adjacency, role, level, polarity and study type.
  *Done when:* a test fails if a status or level string literal appears in `backend/` or `frontend/src` outside the generated modules, and fails if generated files are stale.
- [ ] **NO-02** · P1 · S · **Merge the duplicated vocabularies**
  *Action:*
  - Merge the two confidence enums (`xsd_types.py:11-16` with "Not Specified", and `evaluation.py:16-19` with "Insufficient") with a documented mapping.
  - Keep one level scheme, replacing `bio_levels.LEVEL_LADDER` and the enum.
  - Settle on one spelling, organisation or organization.
  *Done when:* a test asserts the level vocabulary equals the XSD enumeration exactly, in order.

**G3:** the audit's G3, plus NA-20 and NA-21.

### Phase 4. Withdraw what is not true (can run in parallel from Phase 1 onwards)

**The audit's Phase 4 stands, with these corrections:**
- **HB-01:** citations confirmed. Becker 2015 may be cited as an origin of the considerations (GD184 ¶9), but never as the source of the descriptor text.
- **HB-02** · **P1 · S** (was P0 · M):
  - Declare the 2.8 PDF normative and commit a fixture built from it.
  - Declare or remove the three end-of-cell full stops the code adds (BP High, Empirical High, Empirical Low).
  - Withdraw the "prototypical" argument; that text is not in the PDF.
- **HB-03:** quote the §4C-ii prose verbatim (p.40 ll.1578-1582). The Annex 1 cell reads "at the same dose of **stressor**", not "prototypical stressor".
- **H-23 (add):** `ESSENTIALITY_SECTION_INTRO` (`essentiality.py:41-46`) must read "manipulation of" (p.37 ll.1457-1459).
- **HB-05 (corrected):** `handbook-version` carries the source AOP's own value verbatim. Ponder writes "2.8" only for AOPs created in Ponder, and records its rubric edition in `vendor-specific`. Drop the regex.
- **HB-06, HB-12, HB-13, H-03, H-04, H-18:** citation fixes per the Handbook review. HB-13's *Done when* at checklist line 740 must be replaced with the Accept clause at `HANDBOOK_ALIGNMENT.md:1027-1030`.
- **AO-07 is replaced by NH-07** (its proposed default was backwards).

**New tasks:**

- [ ] **NH-01** · P1 · S · **Non-adjacency is a topology fact, not a weaker-evidence fact**
  *Action:*
  - Rewrite `NON_ADJACENT_CAVEAT` (`aop_orchestrator.py:70-77`).
  - Remove "carries no weight-of-evidence rating" (`AopPathway.tsx:629-632`).
  - Withdraw the A-11 rating cap.
  - The §4C narrative names the non-adjacent KERs that bridge weaker adjacent ones.
  *Done when:*
  - no string contains "indirect by construction";
  - the same KER, adjacent in one AOP and non-adjacent in another, gets identical ratings;
  - the §4C digest lists the non-adjacent KERs.
  *Source:* HB p.25 ll.954-987, p.40 ll.1601-1609.
- [ ] **NH-07** · P1 · S · **Licensing per the Handbook** (replaces AO-07)
  *Action:*
  - KE and KER exports are always CC BY-SA.
  - Exports of AOPs sourced from AOP-Wiki are BY-SA with attribution, a licence link and a list of changes.
  - User AOPs default to BY-SA. "All rights reserved" can be chosen only at creation, expires after 12 months, and the switch to BY-SA cannot be undone.
  *Done when:* no export of a wiki-sourced AOP says "All rights reserved", and the change list names every field that differs from the snapshot.
  *Source:* HB p.9 ll.347-404, Table 2 p.10.
- [ ] **NH-08** · P1 · S · **OECD status and project number are read-only**
  *Done when:* a test asserts that no route or model method writes these fields for a user AOP.
- [ ] **NA-22** · P0 · M · **Present exports as submission proposals, not replicas** (absorbs NH-23 and the data-steward's "proposal framing" task)
  *Action:*
  - Rename the routes to `proposal.zip` and `proposal.html`, keeping the old names as aliases for one release.
  - Use a neutral template with no AOP-Wiki logo or navbar, and a "Proposal for human submission" banner.
  - Add a README to the ZIP with the submission steps.
  - The XML `vendor-specific` block carries `status="proposal"` and a per-field origin map.
  - Leave `authors`, `point-of-contact` and `wiki-license` for the submitter to complete; never invent them.
  - Fold in UX-02 and TX-03 gating.
  *Done when:*
  - no UI or export string contains "replica";
  - every ZIP contains the README;
  - XML validation still passes, with `status="proposal"` and an origin entry for every field.
- [ ] **NA-26** · P1 · S · **Wording audit**
  *Action:* retire "AOP-Wiki page", "AOP-Wiki-ready", the docs page's "Live" claim (`app.py:1788`) and "canonical".
  *Done when:* a grep over `backend/` and `frontend/src` finds none of the retired phrases outside quoted source text and tests.
- [ ] **NU-01** · P2 · XS · **Biomech link** — `PARTNER_LINKS.biomech = 'http://www.biomech.ulg.ac.be/'` in `frontend/src/links.ts`.
  *Action:* fix `LandingPage.tsx:44-45`, `landing-archive/LandingPage.full.tsx:67`, `build_mock.py:20` and `build_mock_aop.py:71`, then regenerate the two HTML mocks.
  *Done when:* `grep -rn "biomech.ulg.ac.be/news"` (excluding `node_modules` and `.git`) is empty.

**Terms of Service and privacy notice** (NT-; the owner supplied the MINERVA terms as a model)

The MINERVA General Terms of Service (LCSB, University of Luxembourg, last updated 2019-06-13, https://minerva.pages.uni.lu/tos/) provide the **structure** to follow:
definitions; services; processing of administrative data; fees; privacy and processing (processor role, sub-processing, security, transfers outside the EU); ethics; referencing; intellectual property; responsibility; representations and warranties; limitation of liability; termination; modification, with 30 days' notice; severability; governing law.

Their text is "© Université du Luxembourg, All rights reserved", so Ponder takes the structure only and writes its own wording, reviewed by counsel. Where Ponder differs from MINERVA:

| MINERVA clause | What Ponder must say instead |
|---|---|
| §2 Services; operator acts as processor | Name the operating entity and its role (OD-24). Services: grounded literature extraction, KER/KE/AOP assessment drafts, the Evidence bank, exports framed as proposals. Include the independence statement (NH-22) and the TX-01 intended-use, out-of-scope and regulatory-boundary text. Ponder output is not regulatory advice and not AOP-Wiki or OECD content. |
| §3 Administrative data (email, name, date of subscription) | Email, name, affiliation, ORCID iD, account state (pending/approved), and the timestamp and version of acceptance of the terms. Also the activity attribution kept in the audit log and on validations (NS-04, NS-11). Legal basis per GDPR Art. 6(1)(b). Link the privacy notice (NS-12). |
| §4 Free of charge | State who pays for LLM calls: BYOK users pay their own provider; use of the server key is subject to quotas (LLM-04). |
| §5.2 No sub-processors without approval | Ponder **inherently** sends text to third parties. Publish a sub-processor and data-flow register: the LLM providers (Anthropic, Google), Europe PMC, NCBI, ORCID, the hosting provider, HuggingFace (model download only). With BYOK, the user's own terms with their provider also apply. |
| §5.4 No transfers outside the EU | LLM providers may process outside the EU. Name the transfer mechanism (SCCs / adequacy) per provider, or offer EU-region endpoints. Counsel decides. |
| §5.1 Upload only anonymised data | Acceptable use: Ponder is for published literature and mechanistic knowledge. **No personal or health data, and no confidential third-party data**, in prompts, notes or authored entities. |
| (not in MINERVA) Shared contributions | **Evidence bank clause:** statements extracted and validated in any project, including private ones, become shared evidence visible to all users (NP-03, NP-04). The user grants a licence for this (OD-25), and bank entries survive account or project deletion, pseudonymised per OD-06. |
| §8 Intellectual property | Licence of the code (OD-07). Licence of user-authored content (OD-25). AOP-Wiki-derived content stays CC BY-SA 4.0 with attribution (NH-07). Third-party sources keep their own licences (sources register). |
| §7 Referencing | Cite Ponder (CITATION.cff, NF-01) **and** the AOP-Wiki snapshot and literature sources it used. |
| §9 Responsibility; §10 Warranties | Keep credentials and API keys confidential; report breaches; no misuse of quotas. |
| §5.3 Security; breach notice | Describe the NS-06/NS-07 measures truthfully, only once they ship. Commit to notify users of a breach without undue delay (GDPR Art. 33/34 obligations sit with the controller). |
| §11 Liability, "as is" | Same, plus: AI output may be wrong and requires expert judgement. |
| §12 Termination, deletion | Pending accounts may be refused. State what is deleted and what is kept (bank entries, audit log). Data export before account closure. |
| §13 Modification, law | Notice period and re-acceptance. Governing law follows the operating entity (OD-24); the MINERVA template is Luxembourgish and does not transfer. |

- [ ] **NT-01** · P1 · M · **Draft the Terms of Service and the privacy notice** (with NS-12 and the `LEGAL_US_EU.md` items)
  *Action:* Ponder's own wording, following the clause map above. Counsel review is required before publication.
  *Done when:* both documents exist under `docs/legal/` with a version and date, every row of the clause map is addressed or explicitly marked not applicable, and counsel's sign-off is recorded in the decision log.
- [ ] **NT-02** · P1 · S · **Record acceptance at sign-up and on each change**
  *Action:* store `users.tos_version` and `tos_accepted_at`, captured during ORCID or local sign-up before the account enters `pending`. A new version prompts for re-acceptance after the notice period. Acceptance is an NS-04 audit event.
  *Done when:* a test shows that sign-up without acceptance creates no account, that a version bump sends existing users to the accept screen with no other route reachable, and that the audit row records the version.
- [ ] **NT-03** · P1 · S · **Sub-processor and data-flow register**
  *Action:* `docs/legal/SUBPROCESSORS.md`, listing per provider: data sent, purpose, region, transfer mechanism and link to its terms. The About page links it. A test cross-checks it against the outbound hosts the code calls.
  *Done when:* the test fails when code calls an outbound host that the register does not list.
- [ ] **NT-04** · P1 · S · **Licence grant for shared contributions**
  *Action:* the terms and the sign-up screen state the licence under which bank statements, validations and authored entities are shared (OD-25). Exports carry it.
  *Done when:* exports of user-authored content name the licence, and the NP-04 notice links the clause.

**G4 (as in the audit), plus G6 (third-party compliance and terms):** NA-21, NH-22, NA-22 and NA-26 pass, and NT-01 and NT-02 are complete with counsel's sign-off recorded, before any non-owner can reach an instance.

### Phase 5. Deployable and foundations

**The audit's Phase 5 stands:** CS-02, CS-03, LLM-02. CS-03 (per-thread DuckDB cursors) is a hard prerequisite for any new job type (NA-10, NM-06).

- [ ] **NA-19** · P0 · L · **One AOP-Wiki source adapter** (absorbs NH-24 and the data-steward's adapter and public-interface tasks)
  *Action:*
  - Add `backend/sources/base.py` (a `KnowledgeSource` protocol returning neutral records plus `source_identity()`).
  - Move code into `backend/sources/aopwiki/{snapshot,download,native_json,adapter}.py`: the snapshot and parsing from `ingestion/aopwiki.py`, the download and currency check from `settings_mgr.py:131-203` and `app.py:405`, the native JSON and SPARQL fallbacks, and the inline `aopwiki.org` links (`app.py:513,555,2144`).
  - Keep a shim in `backend/ingestion/` for one release.
  - Select the source with `PONDER_SOURCE=aopwiki2`.
  - Map Ponder concepts to EMOD up front: KE measurement → Assay; `StudyEvidenceRecord` per KE → Observation; KER axis evidence → Evidence.
  *Done when:*
  - `test_source_isolation.py` finds no module outside `backend/sources/` that contains `aopwiki.org`, parses the AOP-Wiki XML or imports `backend.ingestion.aopwiki`;
  - the full suite passes unchanged;
  - a fake source drives a KER assessment offline.
  *Order:* after G1, and before any 7C/7D/7E work.
- [ ] **NA-04** · P0 · M · **Entity id scheme** (`entity_ids.py`)
  *Action:*
  - Wiki ids stay bare.
  - Authored entities get `uke:<uuid>` / `uker:<uuid>` with public ids `PKU…` / `PRU…`, never shaped like a wiki number.
  - An `entity_aliases` table keeps the legacy `custom-ke:slug` and `custom:` ids readable.
  *Done when:* two users' identically titled KEs get distinct ids; an id survives a title edit; legacy ids resolve; the migration is idempotent.
- [ ] **NA-24** · P1 · S · **`entity_xrefs` crosswalk table** — loading a synthetic `aopwiki2→aopkb3` crosswalk makes either id resolve.
- [ ] **NA-09** · P1 · M · **Polymorphic statements**
  *Action:* rebuild `grounded_statements` without the foreign key to `evaluations` (`db.py:45`), adding `subject_kind` and `subject_id`. Land it together with DX-01.
  *Done when:* KE and KER statements are both stored, the DX-01 sweep covers both, and row counts are preserved on a copy of the existing database.
- [ ] **NA-08** · P1 · M · **Ingest the fields the parser drops** (absorbs NH-13's parsing part, the `associated-tests` part of NM-01, and AO-08's widening)
  *Action:* parse KE `references`, `associated-tests`, AOP `development-strategy`, AO `regulatory-relevance` and `examples`, `coaches` and `contributors`. Show `measurement_methodology`, which today is parsed and then thrown away.
  *Done when:* the pinned fixture has 605 non-empty `measurement-methodology` values, and every field has a reader.
- [ ] **NM-02** · P1 · M · **Ontology layer with pinned local snapshots** (OD-09)
  *Action:*
  - `ontology_release` (version IRI, sha256, licence) and `ontology_term` (IRI, CURIE, label, release, obsolete, `replaced_by`).
  - A loader that records each release's checksum.
  - Load only the subsets curators use, plus their ancestors.
  - OLS is an optional, labelled helper that never writes silently.
  *Done when:* a tiny OBO fixture loads, and an obsolete term resolves to its replacement with the release recorded.
- [ ] **NO-03** · P1 · M · **KE components with ontology IRIs** (absorbs NM-01's components part)
  *Action:* parse `biological-events` (action, object and process ids, `aop-wiki.xsd:308-320`) and resolve them to terms. AOPWikiRDF's resolution can serve as the cross-check (NR-01).
  *Done when:* a fixture KE yields components with IRIs, and **a search for a GO parent term returns KEs annotated with its children**.

**G5:** the audit's G5, with the extended LS-43 walk.

### Phase 6. Measure (unchanged)

LLM-07, TX-03, ST-02, ST-03. TX-03 is labelled a Ponder safety check (§3).

### Phase 7. Extend

Each workstream lists its internal order. Workstreams can run in parallel once their dependencies are met.

#### 7A. Interface and colour

Order: NU-03 → NU-02 → NU-04 + NS-10 → NU-07 → NU-08 → NU-05 → NV-01..07. Before starting, fix UX-10, UX-11, UX-02 and UX-12.

- [ ] **NU-03** · P1 · S · **Hash routes with parameters** (`useHashRoute.ts`)
  *Done when:* the existing routes still resolve, and `#/console/users/abc` yields params `['users','abc']`.
- [ ] **NU-02** · P1 · M · **Reusable `SidePanel`** (absorbs UX-08's fix)
  *Action:* portal, `role=dialog`, focus trap, Escape, focus return, dirty guard, 480 px width (full width under 640 px), reduced-motion support, sticky footer, labels using `htmlFor`.
  *Done when:* Tab never leaves the panel; Escape closes a clean panel and returns focus; Escape on a dirty panel prompts.
- [ ] **NU-04** · P1 · M · **User edit as a right-side drawer**
  *Action:* replace the inline `EditUserRow` (`Console.tsx:563`) and the `editing` state (`:446`).
  *Done when:* there is a deep link, Back closes the panel, and no inline-row edit remains.
- [ ] **NS-10** · P1 · M · **Drawer authorisation contract**
  *Action:* add `GET /admin/users/{id}`; submit only changed fields; send `If-Match` and return 409 when stale; show the pending state, ORCID iD and audit trail; confirm destructive actions.
  *Done when:* a stale version gets 409, a non-admin gets 403, and the panel never renders a secret.
- [ ] **NU-07** · P1 · M · **Pathway edges per Handbook conventions** (absorbs NH-02)
  *Action:*
  - Every KER is directed, with an arrowhead.
  - **Solid means adjacent and dashed means non-adjacent**, and nothing else. Level-crossing is shown by lane position or colour, not by dashing (`AopPathway.tsx:545-549`).
  - No two-headed arrows.
  - Optional feedback glyph from a structured `feedback_loop` field.
  - Toggle to hide non-adjacent edges.
  - Darken `#9aa0a6`, which is below 3:1 contrast.
  - First confirm the `adjacency` default in `aop/api.ts` normalisation.
  *Done when:* every `path[data-ker-id]` has `marker-end`; adjacent edges have no dasharray; non-adjacent edges have one; a level-crossing adjacent edge is solid.
- [ ] **NU-08** · P2 · M · **Legend, highlight and keyboard**
  *Done when:* Tab reaches every edge, Enter opens its KER, hover dims the others, and the legend is present. The arrow keys keep their level-move meaning.
- [ ] **NU-05** · P3 · S · **Move the `AdminEditModal` consumers** (`DatabasePanel.tsx:579,643`) onto `SidePanel`.
- [ ] **NV-01** · P1 · S · **Token module** `frontend/src/design/tokens.ts` (merged into VZ-04)
  *Action:* two separate namespaces.
  - Donut, unchanged: `#8cba6e`, `#f0cf6a`, `#eebcaa`, `#c9ccc6`.
  - Bar, a violet ramp: neutral `#7a8087`, r1 `#9c85ca`, r2 `#7f67b5`, r3 `#624c9a`, r4 `#463575`.
  *Done when:* no hex is shared between the two; the minimum ΔE76 between bar and donut is ≥ 15, including under protan, deutan and tritan simulation; every bar token has ≥ 3:1 contrast on white; r1 to r4 decrease in luminance.
- [ ] **NV-02** · P1 · S · **Bars use the bar tokens** (`engine.ts:1054`)
  *Action:* look colours up by series name and ignore `ser.col` from the JSON. Add a 1 px white separator between stacked segments.
  *Done when:* bar fills come only from the bar namespace and donut fills only from the donut namespace.
- [ ] **NV-03** · P1 · S · **Fix the "lift the gaps" tour step** (`engine.ts:1290-1297` `DONE_COL`)
  *Done when:* the set of lifted segments is unchanged by the recolour.
- [ ] **NV-04** · P2 · S · donut segment edges at ≥ 3:1.
- [ ] **NV-05** · P2 · S · align `CoverageDonuts.tsx`, `aopwikiCoverage.ts` and `build_donuts.py`, or delete them (VZ-12).
- [ ] **NV-06** · P2 · M · **Canvas schemes on tokens**: `STATUSC` (`engine.ts:57`) moves to the bar ramp.
- [ ] **NV-07** · P3 · S · **Record the bar/donut identity exception** (OD-01).

Corrections to the audit's colour tasks:
- **VZ-13:** rating variables take the VZ-05 blue ramp; status and completeness bars take the NV violet ramp; donuts keep the donut set.
- **VZ-04:** one token module, and the Python mirror leaves out the donut and bar tokens.
- **VZ-05:** there are now two ordinal ramps, each confined to its own surface.

#### 7B. Projects and the AOP assessment tab

Order: NA-16 → NU-06 → NU-10 → NH-17 (+ NH-05, NH-06) → NA-17.

- [ ] **NA-16** · P1 · M · **`GET /projects/{pid}/aops` and `/items`**
  *Done when:* one request lists N AOPs with counts and export-readiness; the query count does not grow with N; a non-member gets 404.
- [ ] **NU-06** · P1 · M · **Console tab "AOP assessments"** beside the existing admin tab, renamed "KER assessments"
  *Action:* a table with a status chip that is not colour-only, filter, sort and Open, where Open goes to `#/aop/<id>`.
  *Done when:* the row count equals the API's, and Open lands on that record's assessment screen.
- [ ] **NU-10** · P1 · M · **Projects UI for AOPs and privacy controls** (the backend halves are NA-05, NP-01 and NP-02)
  *Action:* a project selector when creating an AOP, AOP chips on project cards, "Move to project", and the wording fix at `AopEntry.tsx:281`. Add a visibility control on the project and on each component, with a text badge and the NP-04 notice.
  *Done when:* a member of project B only never sees an AOP that belongs to project A.
- [ ] **NH-17** · P1 · L · **AOP assessment screen in Handbook order 4A–4G**
  *Action:* Annex 1 tables 1 and 3 with one row per KER, each showing a read-only call and its rationale; table 2 with one AOP row; Tables 5, 6 and 7; KER calls editable only in the KER tab; a stale flag when a KER is re-assessed; the NH-22 banner and NA-21 labels.
  *Done when:* there is **no AOP-wide High/Moderate/Low element** (a DOM test), and every block shows the KER evaluation id and version it rests on.
- [ ] **NH-05** · P1 · M · **Table 6, the AOP concordance table**
  *Action:* values come only from `StudyEvidenceRecord` dose fields. The model never estimates a value.
  *Done when:* no cell value appears that is absent from the records.
- [ ] **NH-06** · P1 · S · **Table 7, modulating factors**
  *Done when:* two KERs sharing a factor produce one row naming both.
- [ ] **NA-17** · P2 · S · **One project-membership table**: unify `evaluation_projects` into `project_items`.

#### 7C. Authoring and editing (every annotation editable, including user-authored KEs and KERs)

Order: NA-06 → NA-07 → NH-11 → NH-12 → NH-04 → NH-03 → NU-09.

- [ ] **NA-06** · P0 · M · **Versioned CRUD for authored KEs and KERs**
  *Action:* `POST /authored/ke|ker`; `PUT` creates a new version and requires `If-Match`; `GET …/versions`; `fork`; `DELETE` is a soft delete and is refused while an AOP uses the entity.
  *Done when:* two concurrent PUTs give one 200 and one 409; deleting a KE in use returns 409; version n stays readable after an edit.
- [ ] **NA-07** · P1 · M · **Authored entities inside AOPs**
  *Action:* `authored_id` and `authored_version` on `AopKeyEvent` and `AopKerLink`; a stale-version flag; a "used in N AOPs" count (from NH-16). Old inline payloads still load.
- [ ] **NH-11** · P1 · M · **Editing an AOP-Wiki entity forks it** (OD-14)
  *Action:* the edit creates a local entity with `derived_from=<wiki id>`. The export carries a new GUID, `source=Other` and the vendor note "proposed revision of Event N (snapshot X)".
  *Done when:* the ingested structure stays byte-identical.
- [ ] **NH-12** · P1 · M · **KE event components**
  *Action:* the action term is required and comes from a fixed list. Process and object terms come only from ontology lookup, never from a model-emitted CURIE.
  *Done when:* a component without an action is rejected, and a term the lookup did not resolve is rejected.
- [ ] **NH-04** · P1 · S · **Modularity lint**
  *Action:* flag a KE description that names other KEs or AOPs, uses MIE/AO wording, frames itself around a stressor, or uses threshold words. Flag a KER description that refers to KEs outside its pair.
  *Done when:* an unresolved flag blocks Ponder sign-off.
- [ ] **NH-03** · P1 · M · **Structural validation**
  *Action:* every KE lies on a solid MIE→AO path; divergence only from a common MIE and convergence on a common AO; no cycles; one level per KE; an AO at organ level or higher; KER titles "X leads to Y"; short-name limits; the title template.
  *Done when:* there is one failing fixture per rule, and a valid fixture produces no violation.
- [ ] **NU-09** · P1 · L · **`AopEditPanel` on `SidePanel`**
  *Action:* extract `KeyEventEditor` and `RelationshipSection` from `AopAuthor.tsx`. The panel has Details, Key events and Relationships sections. Badges read "user-authored in Ponder; not in AOP-Wiki". Structured fields use controlled pickers only. Every edit is logged with its author.
  *Done when:* a user-authored KE and KER persist with no AOP-Wiki link, and a wiki title is read-only unless it is forked.

#### 7D. Completing KE and AOP pages from full texts

Order: NA-10 → NA-11 → NH-15 → NH-14. Depends on CS-03, NA-09, NA-19, AO-02, DX-02, LLM-06 and LLM-08.

- [ ] **NA-10** · P1 · L · **KE topic registry, record and extraction pipeline** (absorbs NH-18's field policy)
  *Action:*
  - Generalise `LiveEssentialityCollector` into `SubjectExtractor`. Each claim must be backed by a verbatim span.
  - Add `ke_topics.py`, `models/ke.py`, `ke_orchestrator.py` and the `/ke/...` routes.
  - A `FIELD_POLICY` map assigns each field one of `llm_draft_grounded`, `structured_lookup`, `system` or `human_only`, enforced in the save path:
    - 2G description and 2H how-measured are drafted from spans.
    - The 2I evidence calls are owned by a human.
    - 2J regulatory significance is human-only.
    - 2K references come from admitted spans only.
    - Validated or test-guideline status of a method is never generated.
  *Done when:*
  - every field has a policy entry;
  - a `human_only` draft is rejected;
  - every sentence of a grounded field carries a verified span id;
  - a quote absent from the paper is rejected;
  - the KER suite still passes unchanged.
- [ ] **NA-11** · P2 · L · **AOP page completion** (absorbs NH-19)
  *Action:* abstract, development strategy and background are drafted from the child records. The abstract is 200–400 words, and any confidence call it states must match the record. Authors, contacts, coaches and the Context part of the development strategy are human-only. The Strategy part comes from the search record. AOP-level essentiality remains the only rated topic.
- [ ] **NH-15** · P2 · S · **Prototypical stressors**
  *Action:* a stressor qualifies only with grounded responses at two or more non-MIE KEs. Chemical identity comes from a deterministic lookup (NO-06 / NR-05).
- [ ] **NH-14** · P2 · S · **§4G references** contain only what the AOP page itself cites.

#### 7E. Exporting KEs and AOPs

Order: NA-12 → NA-13 → NA-14 → NU-11 → NH-09 → NA-15.

- [ ] **NA-12** · P0 · L · **Self-contained AOP-Wiki-format XML** (absorbs NH-20)
  *Action:*
  - Emit the document-level `<key-event>` and `<key-event-relationship>` entities in XSD sequence, plus `build_ke_xml`.
  - User entities get UUID5 GUIDs, `source=Other` and `source-internal-id`.
  - Per-axis rationales go in `weight-of-evidence/*`.
  - Framing follows NA-22.
  - Document that the XML carries free text that AOP-Wiki's own export omits.
  *Done when:*
  - exporting and then re-ingesting reproduces the fields;
  - XSD validation passes;
  - every `key-event-id` resolves within the same document.
- [ ] **NA-13** · P0 · M · **Provenance on KE and AOP exports** (DX-04 + `SourceRef` + authored rows)
  *Done when:* all fields appear in MD, HTML and XML, and the ZIP contains `PROVENANCE.txt`.
- [ ] **NH-25** · P1 · M · **PROV-O sidecar** (JSON-LD) on every export
  *Done when:* every `wasDerivedFrom` resolves to a snapshot entity and every `wasGeneratedBy` to a run fingerprint.
- [ ] **NA-14** · P1 · S · **KE export routes**: `/ke-eval/{id}/report?format=md|html|xml` and `proposal.zip` (format: OD-13).
  *Done when:* a partial run gets 409 with a named reason.
- [ ] **NU-11** · P2 · M · **Shared `ExportMenu`** in the workspace header, the AOP list rows and the KE card, plus a pathway PNG/SVG export.
  *Done when:* each item downloads a non-empty, sensibly named file, and a user without rights sees why the item is disabled.
- [ ] **NH-09** · P1 · M · **Immutable Ponder snapshots**
  *Action:* each snapshot is content-hashed, pins its KER versions, the AOP-Wiki release and the rubric edition, and is labelled **not an AOP-KB snapshot**.
  *Done when:* re-assessing a KER leaves the snapshot's bytes unchanged.
- [ ] **NA-15** · P2 · M · **PDF output**: print-ready HTML that shows the source sha256. A server-side PDF engine only if the owner accepts the dependency (OD-16).

#### 7F. KE-to-methods catalogue (Methods2AOP, EMOD-aligned)

**Design** (data-steward):
- A new `backend/store/methods_db.py` module, registered through `MIGRATION_MODULES`.
- Entities: `source`, `method`, `assay`, `test_system`, `observation` (the KE-level link, carrying polarity supports/null/contradicts, direction, relevance, proxy-for-effect and status), `method_ref` and `provenance` (PROV-O mapping).
- An `authority` column holds `aopwiki_authoritative`, `ponder_curated`, `ponder_proposed` or `ponder_llm_proposed`.
- Field tiers follow Methods2AOP. **Required:** study type, method name, targeted endpoint (a term, or free text with a flag), detection technology, at least one KE link with its relevance, at least one source.
- The catalogue stays **out of KER weight-of-evidence**.

Order: NM-03 → NM-04 → NM-05 → NM-06 → NM-10 → NM-07 → NM-08 → NM-09. Depends on NM-02, NA-04, NA-19, NS-11 and LLM-06.

- [ ] **NM-03** · P1 · M · **Schema and migration**, with EMOD names. Check them against the Core's published EMOD before freezing.
  *Done when:* the migration is idempotent on both an empty and a populated database.
- [ ] **NM-04** · P1 · S · **Observation-link semantics**
  *Done when:* one row of each polarity is returned by "methods for KE", with a filter.
- [ ] **NM-05** · P1 · M · **Seed from Zenodo doi:10.5281/zenodo.18400991** (CC BY 4.0): the field list and the four worked examples (hCLAT, EpiSensA, rat ECG, ADRA), status `ponder_curated`, with a `source` row.
  *Done when:* running it twice leaves identical row counts. *First confirm the record's file formats; the record has not been fetched.*
- [ ] **NM-06** · P1 · L · **LLM-proposed structuring of "how measured", confirmed by a human**
  *Action:* a new span anchor for wiki text: source id, snapshot sha256 and character range.
  *Done when:* a non-verbatim quote is rejected; a `proposed` row never appears in an export; confirmation without an authenticated user fails.
- [ ] **NM-10** · P1 · S · **Authority on catalogue rows and exports** (the data-steward's "authority field" task)
  *Done when:* an LLM-proposed row with no named confirmer never exports above `ponder_llm_proposed`.
- [ ] **NM-07** · P2 · M · **Curation API and screen** (read-only first).
- [ ] **NM-08** · P2 · S · **Import-graph test**: no KER prompt or verdict module imports the catalogue.
- [ ] **NM-09** · P3 · M · **CAMERA / OHT references, then an OHT 201 mapping** (v2).

#### 7G. Vocabulary, FAIR and AOPWikiRDF reuse

**The "not cosmetic" rule:**
- A controlled value is stored as IRI + label + ontology + release, with the original free text beside it.
- Every NO task's *Done when* proves a functional effect: search, dedup, filtering, validation or a failure on drift. Being present is not enough.

**Ontology per field** (OD-09 confirms the list):

| Field | Ontology |
|---|---|
| KE action | PATO |
| KE object | GO, CL, UBERON, ChEBI, PR, as AOP-Wiki carries them |
| KE process | GO BP |
| Organ, cell | UBERON, CL |
| Taxonomy | NCBITaxon |
| Stressor | ChEBI, with CAS and DTXSID as cross-references |
| Sex | PATO |
| Life stage | OD-09 |
| Study type, assay | OBI, CLO, plus a local SKOS vocabulary for the six Methods2AOP study types |
| Units | UO |
| Level, confidence, review status, run state, origin, polarity, adjacency, role | Ponder SKOS, with `skos:exactMatch` to Handbook wording |

- [ ] **NO-04** · P2 · M · **KE dedup report**
  *Done when:* two KEs that share action, object and process are paired, and KEs with no shared component are not.
- [ ] **NO-05** · P2 · M · **Taxonomy, sex and life stage as terms**
  *Done when:* filtering on an NCBITaxon parent returns its descendants' KEs and study records.
- [ ] **NO-06** · P2 · M · **Stressor identifiers**
  *Done when:* a fixture name resolves to ChEBI; an unresolved name is stored as unmapped and never guessed.
- [ ] **NO-09** · P1 · M · **LLM output constrained to term ids, with a validator**
  *Done when:* an unknown id is rejected, and a free-text label is stored as unmapped.
- [ ] **NO-07** · P2 · S · **Wording audit of reports and UI** against the vocabulary. This gates NO-08.
- [ ] **NO-08** · P2 · M · **Reports show label plus linked id, and a Terms appendix**
  *Done when:* the appendix lists exactly the terms used in the report.
- [ ] **NO-10** · P2 · M · **JSON-LD context and SHACL shapes generated from the vocabulary**
  *Done when:* an export validates, and removing a required term makes validation fail.
- [ ] **NO-11** · P3 · M · **Obsolete-term re-annotation report** when an ontology release changes.
- [ ] **NF-04** · P1 · M · **Shared source/citation register**
  *Action:* map `corpus_manifest` and `ArticleMetadata` into `source`, with licence and access date (extends L-02).
  *Done when:* every cited PMCID has a licence or an explicit "unknown".
- [ ] **NF-05** · P1 · M · **Persistent identifiers** (OD-08)
  *Done when:* an id is stable across export, re-import and rename, and an id is never reused after deletion.
- [ ] **NF-06** · P1 · L · **JSON-LD, CSV and RO-Crate exports** with licence and provenance.
  *Done when:* RO-Crate validation passes.
- [ ] **NF-07** · P2 · M · **Data dictionary** generated from the schema
  *Done when:* a test fails for any column that has no entry.
- [ ] **NF-08** · P2 · S · **BY-SA attribution on wiki-derived exports** (with L-10 and TX-14).

**AOPWikiRDF reuse** (github.com/marvinm2/AOPWikiRDF):
- Code is MIT and the RDF is CC BY-SA 4.0.
- Releases are on Zenodo, concept doi:10.5281/zenodo.13353286.
- It is a third-party derivative too, so it carries the same labels as everything else.
- Known issues:
  - The version labels disagree (GitHub v2.1 against CITATION 2026.05).
  - The RDF does not record the AOP-Wiki dump date it was built from.
  - Prefixes are inconsistent: two different GO namespaces, a probable `chebio:` typo, and differing ChEBI and MeSH bases.
  - The live endpoint has not been verified.

- [ ] **NR-01** · P2 · M · **Pinned AOPWikiRDF enrichment source** behind NA-19 (OD-17)
  *Action:* fetch by Zenodo version DOI, record the sha256 in the sources register, and label it. Also put the existing VHP4Safety SPARQL fallback behind the same adapter and label it.
  *Done when:* the loader refuses a dataset whose AOP-Wiki release does not match the active XML snapshot, or whose release cannot be established.
- [ ] **NR-02** · P2 · S · **identifiers.org IRIs for wiki entities** in exports and `entity_xrefs` (`https://identifiers.org/aop/<n>`, `aop.events`, `aop.relationships`, `aop.stressor`).
  *Done when:* a JSON-LD export uses them, and a pattern test passes.
- [ ] **NR-03** · P2 · S · **AOPO terms in the JSON-LD context**, each IRI checked against AOPO.
  *Done when:* the context's IRIs come from a verified list, and the prefix inconsistencies are documented.
- [ ] **NR-04** · P2 · M · **Adapt the AOPWikiRDF SHACL shapes** (`shapes/*.ttl`) for NO-10.
  *Done when:* a Ponder export validates, and removing a required property fails.
- [ ] **NR-05** · P2 · M · **Chemical and gene cross-references from the pinned RDF** (CAS → ChEBI / PubChem / DTXSID via BridgeDb; HGNC) for NO-06, NO-04 and NH-15. Never from the LLM.
  *Done when:* a fixture stressor resolves with `source=AOPWikiRDF <version>`; an unresolved one stays unmapped.

#### 7H. Federation readiness and the decision record

- [ ] **NA-25** · P2 · M · **Contract tests for `KnowledgeSource`**: the same suite passes against the 2.x adapter and a stub 3.0 adapter backed by an EMOD-shaped fixture.
- [ ] **NH-26** · P2 · S · **Decision-log entry for the third-party scope**, listing the items it binds (§3) and leaving OD-12 open.

**Unchanged from the audit:** CA-01, CA-02, CA-03 and TX-04 stay in Phase 7.

---

## 5. Which specialist owns which part

| Part | Lead agent | Second reader |
|---|---|---|
| Phase 0, NA-* | code-architect | build-error-resolver |
| Phase 1 | tdd-guide | react-build-resolver |
| Phase 2, NS-* | security-reviewer | fastapi-reviewer |
| Phase 3 and 4, Handbook wording | aop-wiki-specialist | data-steward |
| Prompts, LLM-*, NO-09 | llm-agent-engineer | rag-pipeline-reviewer |
| 7A interface | frontend-ux | a11y-architect |
| 7A colour (NV-*) | dataviz-specialist | a11y-architect |
| 7B–7D | aop-wiki-specialist (rules), code-architect (build) | toxicologist |
| 7F–7G | data-steward | database-reviewer |
| Phase 6 | biostatistician | computational-scientist |

Every merge needs its *Done when* test passing and a second reader from this table.

---

## 6. Decisions only the owner can make

| ID | Decision | Blocks | Recommendation |
|---|---|---|---|
| OD-00 | Your message of 2026-12-09 was cut off at "After including all": what should follow? | — | — |
| OD-01 | Recolour only the status bars, or also the alevel/klevel bars (which then stop matching their donuts)? | NV-02, NV-07 | Recolour all, as you asked, and record the exception (NV-07). |
| OD-02 | Membership admin-only without exception, or creators may *request* members for an admin to approve? | NS-05 | Requests approved by an admin. |
| OD-03 | What may a `pending` user see? | NS-01 | Only their own status and ORCID iD. |
| OD-04 | May ORCID-only accounts exist without a local password? | NS-02 | Yes (`password_hash` becomes nullable). |
| OD-05 | Can `cryptography` be installed, and where does the KEK live (environment variable, file outside `data/`, KMS)? | NS-06, NS-07 | Yes; an environment variable or a file outside `data/` to begin with. |
| OD-06 | Pseudonymise attribution when a user is deleted? | NS-11, NS-12 | Keep the iD and name on the audit trail, and document it in the privacy notice. |
| OD-07 | Code licence, and the licence for Ponder-curated content | NF-01 | Ask institutional counsel. Wiki-derived content is BY-SA regardless. |
| OD-08 | Base URL for persistent ids and the SKOS namespace; Zenodo DOIs for releases? | NF-05, NO-01 | `urn:uuid:` until a domain exists; Zenodo for releases. |
| OD-09 | Ontology list for v1, the life-stage ontology, local snapshots vs OLS | NM-02, NO-05 | Local pinned subsets; OLS as a helper only. |
| OD-10 | Are catalogue rows shared across projects or private to one? | NM-07 | Shared once curated; private while proposed. |
| OD-11 | Show LLM-proposed rows (labelled) to non-curators? | NM-06 | No, until NM-10 is in place. |
| OD-12 | Become a federated capability later (Methods2AOP, AI-assisted evidence)? | NA-25, NH-26 | Keep the option open; decide after Phase 7F. |
| OD-13 | KE export format | NA-14 | AOP-Wiki-format XML plus JSON-LD; CSV for tables. |
| OD-14 | Does editing an AOP-Wiki entity always fork it? | NH-11 | Yes. |
| OD-15 | Does an AOP's project carry over to its KER assessments? | NA-05 | Yes, as an added project, never a move. |
| OD-16 | Accept a server-side PDF dependency? | NA-15 | Not now; print-ready HTML. |
| OD-17 | Use AOPWikiRDF as a pinned enrichment dependency? | NR-01..05 | Yes, behind the adapter, with a release-match check. |
| OD-18 | Import method into `ponder` (NA-02), and moving the transfer folder out of the repo | NA-02 | Copy + `legacy/bh-agents` branch. |
| OD-19 | Python floor 3.12 | LS-35 | Yes. |
| OD-20 | Fix Avast HTTPS scanning (export the CA, or turn scanning off) | NA-03, any install | Export the CA. |
| OD-21 | Privacy levels, who sets them, and whether a component may be *more open* than its project | NP-01, NP-02 | private / platform / public. Set by the project's administrator. A component may only be more restrictive. `public` waits for G6 and the legal review. |
| OD-22 | Bank scope: every grounded statement with its validation status, or only validated ones? Are rejected statements shared too (marked rejected)? | NP-03 | Every grounded statement, with its status, so validation work is visible and reusable. Rejected ones shared and marked. Reuse in runs takes only accepted or pending statements, as today. |
| OD-23 | Should catalogue rows (7F) follow the bank rule? | NM-07, OD-10 | Curated rows are shared like the bank. LLM-proposed rows stay with their project. |
| OD-24 | Which legal entity operates a hosted Ponder (and so its governing law and its controller/processor role)? | NT-01 | Ask the institution's legal office or DPO. |
| OD-25 | Licence for user contributions: bank statements, validations, authored KEs/KERs | NT-04, NF-01 | CC BY 4.0, with ORCID attribution. Wiki-derived content stays BY-SA. |
| OD-26 | Retention: inactive accounts, pending accounts never approved, audit log | NT-01, NS-12 | Counsel decides. |
| OD-27 | Version numbering in the development phase. `VERSIONS.md` says 1.0.0 was tagged; it was not, and the code says 0.2.0. | NRL-01 | **Proposed 2026-12-09: 0.3.0.** The import commit is `0.3.0.dev0` (PEP 440, in `pyproject.toml`) / `0.3.0-dev.0` (SemVer, in `package.json`), untagged. Record the 2026-11-25 "1.0.0" in `VERSIONS.md` as prepared, never tagged, renumbered 0.3.0. Releases follow the gates: `0.3.0` at G0+G1; `0.4.0` at G2; `0.5.0` at G3+G4+G6; `0.6.0` at G5; one minor per Phase 7 workstream; **`1.0.0` only when every gate has passed and the first public deployment declares the export formats, API and vocabulary IDs stable.** Patch versions for fixes. Tags: `vX.Y.Z-rc.N`, then `vX.Y.Z`. |
| OD-28 | Sign release tags (GPG or SSH)? | NRL-06 | Yes. |
| OD-29 | Run locally through WSL2, with the checkout in `~/ponder`, and keep a native Windows launcher only as an optional extra? | NA-01, NA-02 | Yes. WSL is installed and works; the native launcher is P2. |

---

## 7. Sources register (seed for NF-02)

Accessed 2026-12-09 unless stated. "Verified" means a reviewer read the source itself, not a summary of it.

| Source | Identifier / version | Licence | Used for | Verified |
|---|---|---|---|---|
| OECD AOP Developers' Handbook | v2.8 (PDF supplied by the owner) | OECD terms; to record | Rubric, Annexes 1–2, §1–§4, licensing, graphical conventions | Yes; page and line cited |
| OECD GD 184, Revised Guidance on AOPs | ENV/JM/MONO(2013)6, 2nd ed. | OECD terms; to record | WoE framework, modularity | Yes |
| OECD No. 344, AOP review guidance | ENV/CBC/MONO(2021)22 | OECD terms; to record | Review and endorsement scope (what Ponder does not do) | Yes |
| Sustainability Plan for the AOP-KB and AOP-Wiki | v1, doi:10.5281/zenodo.23232616 | to record | Third-party rules, EMOD, 2.x→3.0 | Owner's copy; agents worked from a summary, so §-level citations are unverified |
| Methods2AOP (Karmaus et al.) | F1000Research 14:1375 v2, doi:10.12688/f1000research.172881.2 | CC BY 4.0 | Catalogue fields, tiers, ontologies | Owner's copy; the agents did not fetch it |
| Methods2AOP supplementary data | doi:10.5281/zenodo.18400991 | CC BY 4.0 | Seed for NM-05 | Not fetched |
| AOPWikiRDF (Martens, Evelo, Willighagen) | Appl. In Vitro Toxicol. 8(1):2–13 (2022), doi:10.1089/aivt.2021.0010 | publisher | RDF model, mappings | README and CITATION read |
| AOPWikiRDF dataset | concept doi:10.5281/zenodo.13353286; GitHub v2.1 / CITATION 2026.05 | CC BY-SA 4.0 (data), MIT (code) | NR-01..05 | Partly (see 7G) |
| AOP-Wiki XML and XSD | `schema/aop-wiki.xsd` in repo; snapshot release per NA-20 | AOP-Wiki content CC BY-SA 4.0 (HB p.9) | Ingestion, export | Yes |
| AOP-Wiki quarterly XML export, 2026-10-01 | `https://aopwiki.org/downloads/aop-wiki-xml-2026-10-01.gz`, gz sha256 `317c591d24427f2772fee434d77f0bfa8f918edf4f69f3e44d5218ab6564c70b`; XML sha256 `68d69ec06e92b3ca86f5107caed32a318544b4f272de6b9d7a757afaa39a313e`; local copy downloaded 2026-10-26 | CC BY-SA 4.0 | Active local snapshot for Phase 0 | Counts checked; XSD validation pending |
| MINERVA General Terms of Service (LCSB, University of Luxembourg) | last updated 2019-06-13; https://minerva.pages.uni.lu/tos/ | © Université du Luxembourg, all rights reserved: used for structure only, no text reused | Model for NT-01 | Yes; full text supplied by the owner |
| Gawron et al. 2016, MINERVA | npj Syst. Biol. Appl. 2:16020, doi:10.1038/npjsba.2016.20 | publisher | Context for the ToS model | Not read |
| Ives et al. 2017, KE ontology annotation | doi:10.1089/aivt.2017.0017 | publisher | KE component ontologies | Not read; cited via Methods2AOP |
| Meek et al. 2014; Becker et al. 2015 | as cited in HB Annex 1 fn 1 and GD184 ¶9 | — | Attribution of the WoE considerations (HB-01) | Via HB and GD184 only |
| Machado, Oliveira & Oliveira 2009, colour-vision simulation | IEEE TVCG 15(6) | — | NV checks | Method applied in the script |
| WCAG 2.1 (W3C) | 2.1 | W3C | Contrast thresholds | General knowledge |
| ORCID OAuth / OpenID Connect | orcid.org and sandbox.orcid.org | — | NS-02 | Not fetched; verify before implementing |
| W3C PROV-O, SKOS, SHACL, JSON-LD; RO-Crate | current W3C recommendations; RO-Crate 1.1+ | W3C / CC0 | NF-06, NO-10, NH-25 | General knowledge |
| OBO ontologies (GO, PATO, CL, UBERON, ChEBI, NCBITaxon, OBI, CLO, UO, PR), AOPO | release pinned per NM-02 | per ontology (mostly CC BY 4.0 / CC0) | NO-* | Not fetched |

---

## 8. Crosswalk of merged and absorbed items

| Kept | Absorbs |
|---|---|
| LS-35 | HB-15, CS-01, TX-10 |
| DX-03 | HB-16, AO-01, TX-11, UX-05 |
| UX-04 | VZ-15 |
| LS-31 | CS-04 |
| NS-06 | LS-42 (raised from P2) |
| NS-06 + NS-07 | P-10, O-02 (missing from the checklist) |
| NA-05 | NH-16 (join table), NU-10 backend, O-07, LS-41 (both raised to P0) |
| NA-01 | NU-12 |
| NA-19 | NH-24, data-steward's NA-01 and NA-02 |
| NA-20 | DX-17 (raised to P0), NF-03 |
| NA-21 | NH-21, data-steward's NH-01 |
| NH-22 | NH-10 |
| NA-22 | NH-23, data-steward's NH-02 |
| NF-01 | data-steward's NH-04 |
| NM-10 | data-steward's NH-03 |
| NU-07 | NH-02 |
| NU-02 | UX-08 (the fix) |
| NA-08 | NH-13 (parsing), NM-01 (`associated-tests`), AO-08 / A-14 (widened) |
| NO-03 | NM-01 (components) |
| NA-10 | NH-18 |
| NA-11 | NH-19 |
| NA-12 | NH-20 |
| NH-07 | AO-07 (corrected) |
| NS-11 | UX-01, DX-07 (implementation) |
| NV-01 | merged into VZ-04 |
| NRL-01 | TX-02 |
