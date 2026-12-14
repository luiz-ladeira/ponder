# Ponder development log

**This file is the working tracker.** It is the 2026-12-09 revised plan copied whole, with a
`DEV LOG` block inserted at every task the team has touched. The plan text itself is never edited, so
a disagreement between the plan and a DEV LOG block is a finding, not a silent correction. New
entries append to §9 at the foot of the file.

- **Source:** `docs/audit/2026-12-09/PONDER_REVISED_PLAN_2026-12-09.md`, sha256 `578971c4a123…`
- **Opened:** 2026-12-10 against `c74c6b7`
- **Rule in force:** no modification to the app. Work is done in disposable copies and lands as
  diffs the owner applies. Nothing recorded here has been written into the repository.
- **Decisions:** `docs/dev_decisions_r2_2026-12-10.md`. Explanations:
  `docs/dev_explanations_2026-12-10.md`. Licensing: `docs/licensing_inventory_2026-12-10.md`.

## Status at a glance

187 tasks. 42 now carry a status; 145 are unstarted.

| Status | Count | Meaning |
|---|---|---|
| MET IN A COPY | 2 | the acceptance test passes, measured, in a disposable copy; not applied |
| DIFF READY | 8 | written and exercised, waiting for the owner to apply |
| PARTLY DONE | 1 | some clauses already satisfied by the tree |
| BLOCKED | 3 | waiting on another task |
| SPECIFIED | 3 | written up, not implemented |
| DEFERRED | 22 | moved out of scope by an owner decision of 2026-12-10 |
| CANCELLED | 3 | removed by an owner decision of 2026-12-10 |
| unstarted | 145 | untouched |

| Task | Pri | Phase | Status | Note |
|---|---|---|---|---|
| `NA-03` | P0 | Phase 0 | **DIFF READY** |  |
| `NA-01` | P0 | Phase 0 | **DIFF READY** |  |
| `NA-02` | P0 | Phase 0 | **PARTLY DONE** |  |
| `NA-18` | P1 | Phase 0 | **DIFF READY (rescoped)** |  |
| `NA-27` | P1 | Phase 0 | **BLOCKED** |  |
| `LS-35` | P0 | Phase 1 | **BLOCKED→CLEARED (OD-19 A)** |  |
| `DX-03` | P0 | Phase 1 | **MET IN A COPY** |  |
| `UX-04` | P0 | Phase 1 | **MET IN A COPY** |  |
| `NRL-01` | P0 | Phase 1 | **DIFF READY** |  |
| `NRL-02` | P1 | Phase 1 | **BLOCKED→CLEARED (D-07 A)** |  |
| `NRL-05` | P1 | Phase 1 | **DIFF READY** |  |
| `NRL-03` | P0 | Phase 1 | **DIFF READY** |  |
| `NRL-04` | P1 | Phase 1 | **DIFF READY** |  |
| `NRL-06` | P1 | Phase 1 | **DIFF READY** |  |
| `NRL-08` | P2 | Phase 1 | **SPECIFIED→PULLED TO PHASE 1** |  |
| `NRL-07` | P2 | Phase 1 | **SPECIFIED** |  |
| `NRL-09` | P2 | Phase 1 | **SPECIFIED** |  |
| `NV-07` | P3 | Phase 7 | **CANCELLED** | OD-01 B, no donut mismatch to record |
| `NA-25` | P2 | Phase 7 | **CANCELLED** | OD-12 B, federation ruled out |
| `NH-26` | P2 | Phase 7 | **CANCELLED** | OD-12 B, federation ruled out |
| `NL-03` | P0 | LLM layer | **DEFERRED** | Anthropic only until after first release |
| `NL-04` | P0 | LLM layer | **DEFERRED** | Anthropic only until after first release |
| `NL-16` | P1 | LLM layer | **DEFERRED** | Anthropic only until after first release |
| `NL-19` | P2 | LLM layer | **DEFERRED** | OD-41, prompts only for now |
| `NL-40` | P1 | LLM layer | **DEFERRED** | OD-43 C, no local models until the university server |
| `NL-41` | P0 | LLM layer | **DEFERRED** | OD-43 C, no local models until the university server |
| `NL-42` | P1 | LLM layer | **DEFERRED** | OD-43 C, no local models until the university server |
| `NL-43` | P1 | LLM layer | **DEFERRED** | OD-43 C, no local models until the university server |
| `NL-44` | P1 | LLM layer | **DEFERRED** | OD-43 C, no local models until the university server |
| `NL-45` | P1 | LLM layer | **DEFERRED** | OD-43 C, no local models until the university server |
| `NL-46` | P1 | LLM layer | **DEFERRED** | OD-43 C, no local models until the university server |
| `NL-48` | P2 | LLM layer | **DEFERRED** | OD-43 C, no local models until the university server |
| `NL-49` | P2 | LLM layer | **DEFERRED** | OD-43 C, no local models until the university server |
| `NL-50` | P2 | LLM layer | **DEFERRED** | OD-43 C, no local models until the university server |
| `NL-51` | P2 | LLM layer | **DEFERRED** | OD-43 C, no local models until the university server |
| `NL-52` | P1 | LLM layer | **DEFERRED** | OD-43 C, no local models until the university server |
| `NL-53` | P1 | LLM layer | **DEFERRED** | OD-43 C, no local models until the university server |
| `NL-54` | P1 | LLM layer | **DEFERRED** | OD-43 C, no local models until the university server |
| `NL-55` | P1 | LLM layer | **DEFERRED** | OD-43 C, no local models until the university server |
| `NL-56` | P2 | LLM layer | **DEFERRED** | OD-43 C, no local models until the university server |
| `NL-58` | P2 | LLM layer | **DEFERRED** | OD-43 C, no local models until the university server |
| `NL-59` | P2 | LLM layer | **DEFERRED** | OD-43 C, no local models until the university server |

## Corrected baseline, 2026-12-10

The plan records that the suite, the backend and the frontend were never run. They have been run.

| Tree state | Result |
|---|---|
| Clean extraction of `c74c6b7` | 920 collected, 844 passed, 1 skipped, 22 failed, 53 errors (3 identical runs) |
| Owner's working tree at `c74c6b7` | 866 passed, 1 failed, 53 errors |
| Owner's tree, fixtures applied | **920 passed, 0 failed, 0 errors in 139.8 s** |
| Clean checkout, fixtures applied | 899 passed, 21 failed, 0 errors |
| Clean checkout, fixtures plus D-01 | 905 passed, 21 skipped, exit 0 |

The first two reconcile exactly: 844 + 21 `test_runs`-dependent failures + 1 test that passes only in
a dirty tree = 866.

## Where we now depart from the original plan

Each of these is a deliberate change, with the reason. The plan text above is left as written.

| # | The plan says | We do | Why |
|---|---|---|---|
| 1 | NA-01 ships a native Windows launcher as P2, with `ponder.cmd` and `start.ps1` | Linux and WSL only; both files dropped | OD-29 C: the tool runs on a Linux VM only |
| 2 | NA-18's suite "passes on Windows" | Re-scoped to the `/tmp` removal and the UTF-8 round trip | Same decision; Windows is no longer a target |
| 3 | NA-15 avoids a server-side PDF dependency | A server-side renderer is accepted | OD-16 B. NA-27's image must then carry cairo and pango, and the 2.5 GB budget is re-checked |
| 4 | Three providers, prompts byte-identical across them | Anthropic only until after the first release | Owner, 2026-12-10. NL-05 and NL-07 stay buildable and become untestable until a second provider exists |
| 5 | Local models in Tier A, with a possible sidecar | No local models until the tool is on the university server | OD-43 C, OD-44 C. 18 NL tasks deferred |
| 6 | Federation kept open as an option (NA-25, NH-26) | Ruled out; methods arrive by API or MCP through a dedicated extraction agent | OD-12 B, with new tasks NM-11 to NM-14 and NF-08 |
| 7 | A component may only be **more restrictive** than its project | A component may be **more open**, with an explicit confirmation; `public` only by a tool administrator | OD-21. NP-01 and NP-02 need their text changed, not extended |
| 8 | Bank validation is accept or reject | Two-vote model: a rejected statement may still be validated by another user, both votes shown, an administrator may untie | OD-22 |
| 9 | "The rating is already deterministic" (note on OD-54) | True of the rollup; **false of the axis ratings**, measured | 3 of 4 KERs changed an axis rating between identical replicate runs |
| 10 | Recolour all bars and record the donut mismatch (NV-07) | Recolour the status bars only | OD-01 B. NV-07 is cancelled |
| 11 | DX-03 covers the fixtures | DX-03 plus a separate fix for the 21 `test_runs` tests | D-01 A. The plan does not carry AO-16/D-05 |
| 12 | NRL-02 closes with NRL-08 in Phase 5 | NRL-08's `/about` route is pulled into Phase 1 | D-07 A. A P1 test cannot depend on a P2 task |
| 13 | OD-18 creates `legacy/bh-agents` in the `ponder` repository | Open; recommendation is to keep the history in the private transfer repository only | O-8, pending |

## New tasks opened by the 2026-12-10 decisions

Not in the plan. Proposed, awaiting confirmation in `dev_decisions_r2`.

| Task | What |
|---|---|
| NM-11 | Dedicated methods-extraction agent, own prompt, full texts, methods matched to KEs, provenance per row |
| NM-12 | Methods reusable across KEs, the reuse recorded rather than copied |
| NM-13 | Method rows carry a Ponder identifier minted by the Evidence-bank logic |
| NM-14 | Human curation before a method row is shared |
| NF-08 | One documented identifier scheme for every Ponder-minted entity. Also the mechanism OD-14 needs |
| NP-05 | A component may be more open than its project, with explicit confirmation |
| NP-06 | `public` set only by a tool administrator |
| NP-07 | Mined evidence and verified spans always shared through the bank |
| NP-08 | A rejected statement may still be validated by another user; both votes registered and shown |
| NP-09 | An administrator may untie a split assessment |
| NF-09 | Resolve the 76 Python dependencies with no licence metadata |
| NF-10 | Carry the CC-BY-4.0 attribution for one npm package into the distributed build |
| NF-11 | `CITATION.cff`, which NRL-07 also needs |
| NT-05 | Terms of Service and privacy notice before the test instance is reachable by anyone but the owner |

**Ordering note.** NF-08 should land before NP-07. A custom KER id is built from its KE titles
(`custom:ke25--x-slug`, plan §1.5), so a bank row leaks private titles today, and NP-05 with NP-07
widens that path rather than narrowing it.

## Findings the plan does not carry

1. **`test_runs/` glob, AO-16/D-05.** `tests/unit/test_evidence_anchors.py:30` globs `test_runs/`
   relative to the working directory; the directory is gitignored at `.gitignore:15` and tracked
   nowhere, so 21 tests can never pass in CI.
2. **Orphaned Vite in `start.sh`.** After SIGINT port 5173 stays busy with one surviving process, and
   the `.env` sentinel never reaches the backend process. Both measured A/B.
3. **NRL-02 depends on a P2 task three phases later.**
4. **NA-27 cannot build at `c74c6b7`**, for two reasons, one of which UX-04 dissolves.
5. **NA-02's status line is false:** the import is committed, 3 commits, 400 tracked files.
6. **Axis ratings are not reproducible.** Across the owner's own replicate runs: KER302 biological
   plausibility High ×4 and Moderate ×2, empirical support Low ×5 and Not Specified ×1; KER31
   biological plausibility Moderate ×4 and Not Specified ×1; KER3356 empirical support Moderate ×4
   and Low ×1. Only KER972 was stable on both axes.
7. **`study_design_tier` is a constant.** All 571 statements in the KER302 record carry 3, and it is
   exported as `tier="3"` on every statement.
8. **The LLM search query is not reliably stable.** KER302 produced 2 distinct queries over 6
   replicate runs; the other three KERs produced 1 each.

---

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
8. **Two environments, dev and deployed (owner, 2026-12-09).**
   - Development stays on uv in WSL (`start.sh`).
   - The deployed instance runs a versioned Docker image built from a release tag.
   - Upgrading from dev to deployed is a scripted path: release, image, backup, migrate, health check, with rollback.
   - Tasks: NA-27 (image, Phase 0) and NA-28 (publish and upgrade, Phase 5).
9. **The LLM layer (owner, 2026-12-09):**
   - three providers (Anthropic, Google, OpenAI);
   - prompts identical whatever the provider;
   - deterministic code wherever possible;
   - an evaluation of light open-weight models and of agent "skills".
   Three specialists reviewed the code. The result is the NL- section, placed after Phase 7, with its tasks distributed across the phases.
10. **Minimal README now, full documentation at the end** (owner, 2026-12-09): ND-01, ND-02.
11. **Duplicates removed.** Each merged item is listed once below, with what it absorbs:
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

> **DEV LOG 2026-12-10 · DIFF READY, NOT APPLIED · code-architect**
> `scripts/ponder.py doctor` written and run. It names the failing host and the per-host variable
> (`PIP_CERT` for pypi.org, `NODE_EXTRA_CA_CERTS` for registry.npmjs.org), separates an expired
> server certificate from an untrusted issuer by OpenSSL verify code, and never suggests disabling
> verification. The expired branch was exercised against a real expired certificate,
> `*.aopwiki.org` issued by Go Daddy.
> **Deviation from the plan.** The TLS blocker described at plan line 162 no longer applies: the
> owner disabled Avast HTTPS scanning on 2026-12-10, closing OD-20. NA-03 was still built, because
> its job is to diagnose the condition if it returns.
> **Not exercised.** The europepmc.org probe was blocked by the sandbox allowlist and returned no
> certificate. Reported as an egress block, never as a fault at that host.
> **Flagged for the security reviewer.** One private standard-library call,
> `ssl._ssl._test_decode_cert`, wrapped so a failure degrades the report instead of breaking the
> probe. See decision D-06.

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

> **DEV LOG 2026-12-10 · DIFF READY, NOT APPLIED · code-architect**
> Measured A/B in one sandbox, same interpreter. Original `start.sh` at `c74c6b7`: `/health` 200,
> `:5173` 200, `.env` sentinel **absent** from the backend process, and after SIGINT **port 5173
> stays busy with one orphaned Vite process**. Proposed launcher: sentinel present in
> `/proc/<pid>/environ`, both ports free, 0 survivors, out-of-range Python refused at both ends with
> exit 1, `shellcheck -S style` clean.
> **Deviation from the plan.** The plan describes NA-01 as `.env` export plus a version guard. The
> orphaned-Vite leak was found by measurement and is not in the plan text; the diff fixes it too.
> **Not exercised.** The Windows half: no Windows host, so `wsl.exe` was never invoked. Only the
> Linux command `ponder.cmd` calls was verified. The 2026-12-01 patch's `start.sh` hunk (+82/-1) was
> read and judged on its merits rather than carried in with the Phase 1 fixtures.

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

> **DEV LOG 2026-12-10 · PARTLY SUPERSEDED · verified read-only**
> The status line above is **false as of `c74c6b7`**: the repository holds 3 commits and 400 tracked
> files, so the import IS committed. First *Done when* clause passes: `git ls-files` contains no
> `ponder_transfer`, `.env`, `data/` or `test_runs/` path.
> **Outstanding.** `git branch -a` shows `main` alone, so the `legacy/bh-agents` history branch has
> not been created. Step 6 is only half done: `.gitattributes` carries `* text=auto` **without**
> `eol=lf`, and 399 of 400 tracked files have eol unspecified, so working-tree line endings depend on
> each machine's `core.autocrlf`. That is why the 2026-12-01 patch needs `--ignore-whitespace` on its
> two JSON files. See decision D-04.

- [ ] **NA-18** · P1 · S · **Windows hygiene**
  *Action:* UTF-8 on every `read_text`/`write_text` (`settings_mgr.py:268-280`). Replace the `/tmp/grounding_logs` default (`grounding_diagnostics.py:20`). Add `"test"` to `frontend/package.json` (shared with UX-04).
  *Done when:* the unit suite passes on Windows with a non-ASCII settings value, and no `/tmp` path remains in `backend/`.

> **DEV LOG 2026-12-10 · DIFF READY, NOT APPLIED · code-architect**
> Second clause met mechanically: `grep -rn '/tmp' backend/` now returns nothing, exit 1. The
> `grounding_diagnostics.py` default becomes `PONDER_DATA_DIR/grounding_logs`, resolved per call,
> matching the convention in `backend/store/accounts.py`. UTF-8 round trip verified.
> **Deviation from the plan.** The *Done when* names Windows, which cannot be run here. An
> equivalent condition was substituted on Linux: `LC_ALL=C` gives CPython an ASCII default encoding,
> the same failure class as cp1252. Faithful to the failure mode, not the same run.
> The `"test"` script clause of this task was delivered by the UX-04 lane, which owns
> `frontend/package.json`.

- [ ] **NA-27** · P1 · M · **Docker image and Compose file** (the deployed environment; the dev route stays uv in WSL)
  *Why:* one command runs Ponder on any machine, and the image is the unit that gets deployed and upgraded (NA-28).
  *Action:*
  - **Multi-stage `Dockerfile`:**
    - stage 1, `node:22`: `npm ci && npm run build` of the frontend;
    - stage 2, `python:3.12-slim`: install the backend with **CPU-only torch** (`--index-url https://download.pytorch.org/whl/cpu`) and serve the built frontend as static files from FastAPI. Production does not run the Vite dev server.
  - **Image rules:**
    - base images pinned by digest;
    - runs as a non-root user;
    - `HEALTHCHECK` on `/health`;
    - OCI labels: `org.opencontainers.image.version`, `.revision` (commit), `.source` and `.licenses`;
    - the `all-MiniLM-L6-v2` model fetched at build time, so the container needs no Hugging Face access when it starts.
  - **`.dockerignore`:** mirrors `.gitignore` and also excludes `.git`, `docs/`, `design/` and `tests/`.
  - **Nothing secret or stateful in the image:**
    - API keys and the NS-06 key-encryption key arrive as environment variables or Docker secrets at run time;
    - `PONDER_DATA_DIR` and `DB_PATH` point to a named volume `/data`, which holds the DuckDB file and `secret.key`;
    - the AOP-Wiki snapshot is mounted read-only from the host. It is not baked in, so CC BY-SA content is not redistributed inside the image.
  - **`compose.yaml`:**
    - one `ponder` service; the image tag comes from `${PONDER_VERSION}`, never `latest`;
    - `env_file: .env`, the `/data` volume, the snapshot mount and `restart: unless-stopped`;
    - **one backend replica with one worker,** because DuckDB allows one writer per file.
  - **CI:** build the image on every pull request without pushing it, and fail the job if the image contains a `.env`, `secret.key` or `*.duckdb`.
  *Done when:*
  - on a clean machine with Docker and a `.env`, `docker compose up` serves `:8010/health` and the UI, with the 2026-10-01 snapshot loaded;
  - `docker compose down && docker compose up` keeps users, assessments and the bank;
  - the CI scan finds no secret or data file in the image, and the image is under 2.5 GB;
  - `docker inspect` shows the version and commit labels, and they match `/about` (NRL-08).
  *Depends on:* NA-01 (`.env` handling), LS-35 (Python floor) and NRL-01 (one version source).


> **DEV LOG 2026-12-10 · BLOCKED · code-architect**
> `Dockerfile`, `compose.yaml` and `.dockerignore` are written to the plan's specification. None of
> the *Done when* could be tested: no docker binary in this sandbox and auth.docker.io blocked by the
> allowlist, so both base-image digests are unresolved and no layer was produced.
> **Two blockers found by measurement, neither in the plan.**
> 1. Stage 1 runs `npm run build`, which exits 2 at `c74c6b7` with the 27 TypeScript errors. UX-04
>    clears exactly those, so this blocker dissolves once the Phase 1 patch lands.
> 2. `backend/api/app.py` has no `StaticFiles` mount, and the interface calls `/api/*` while the
>    backend serves those paths at the root. FastAPI cannot serve the built frontend without a new
>    `backend/api/serve.py`. That file falls outside the lane's ownership; the lead routes it to
>    `fastapi-reviewer`. See decision D-05 for the OCI licence label.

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

> **DEV LOG 2026-12-10 · BLOCKED ON OD-19 · tdd-guide**
> `python -m compileall -q backend/` on Python 3.12.16 exits 0, silent, over 84 modules.
> `tests/unit/test_python_floor.py` written, 6 tests, measured red then green. The `pyproject.toml`
> and ruff changes and the CI job are drafted and contingent on OD-19.
> **Deviation from the plan.** The *Done when* names the floor interpreter in CI. Only 3.12.16 is
> installed here, so the interpreter itself was never run; the unit test detects PEP 701 usage by
> source inspection instead. `ast.parse(feature_version=(3,11))` was tried first and does **not**
> reject the construct, which is why the *Done when* needs both halves.
> **If OD-19 is answered no,** the alternative fix is hoisting the backslash out of the nested
> f-string at `backend/assessment/prompts.py:1032`.
> **Not measured.** ruff is absent from the environment, so `target-version = "py312"` was not
> linted and the 111-error figure from the 2026-12-02 audit is read, not reproduced.

- [ ] **DX-03** · P0 · S · **Commit every test fixture** (absorbs HB-16, AO-01, TX-11, UX-05)
  *Action:* commit `tests/fixtures/` in full, including `two_ker_aop.xml` (one adjacent and one non-adjacent KER, as AO-01 specifies), `missing_adjacency_aop.xml`, and the frontend shape fixture generated from `AopEvaluationRecord.api_payload()`. Add a CI step that fails on an untracked fixture.
  *Done when:* `pytest tests/unit` runs with 0 errors, the three AOP modules run 75 tests, and `npm test -- --run` collects all ten files.

> **DEV LOG 2026-12-10 · DONE WHEN MET IN A COPY, NOT APPLIED · tdd-guide**
> The three fixtures were never lost: they sit in the 2026-12-01 patch of nine files that could not
> be written into the owner's folder. Applied with `git apply --ignore-whitespace -p1` in a
> disposable copy.
> **Measured.** Backend 920 collected before and after; errors 53 to 0; the three AOP modules
> (`test_aop_layer` 34, `test_aop_authoring` 27, `test_aop_cancellation` 14) collect exactly **75**,
> the figure this plan predicted, and all 75 pass in 16.65 s. `npm test -- --run` collects all ten
> files and runs 99 tests, all passing. AO-01's substantive requirement holds on reading the fixture:
> `two_ker_aop.xml` carries KER 1688 `adjacent` (KE100 to KE200) and KER 1689 `non-adjacent`.
> In the owner's tree configuration the full suite is **920 passed, 0 failed, 0 errors in 139.8 s**
> (lead's own run).
> **Scope gap in the task as written.** The *Done when* is met literally, yet `pytest tests/unit`
> still does not pass on a clean checkout: 21 tests in `tests/unit/test_evidence_anchors.py` fail
> because line 30 globs `test_runs/` relative to the working directory and `test_runs/` is gitignored
> at `.gitignore:15` and tracked nowhere. This is AO-16/D-05 from the 2026-12-02 audit and this plan
> does not carry it. It passes 37/37 in the owner's tree only because his `test_runs/` holds 78
> files. See decision D-03.

- [ ] **UX-04** · P0 · S · **Frontend typecheck, build and test** (absorbs VZ-15)
  *Done when:* `npm ci && npm run typecheck && npm run build && npm test -- --run` succeeds from a clean checkout, and CI uses `npm ci`.


> **DEV LOG 2026-12-10 · DONE WHEN MET IN A COPY, NOT APPLIED · tdd-guide**
> `node_modules` deleted, then `npm ci` exit 0 with the patched `package.json` and
> `package-lock.json`: the lock is in step and nothing needs regenerating. `npm run typecheck` exit 0
> with **0 errors, from 27 in 11 files**. `npm run build` succeeds. `npm test -- --run` runs 99 tests
> across all ten files, all passing.
> **Correction to an expectation.** The TS7006 implicit `any` at `AopAssessment.test.tsx(65,69)` is
> cleared by the type packages and needs no separate fix.
> **Deviation.** Measured on node v26.5.0 with npm 11.17.0, not the owner's 22.22 and not the node 20
> that CI pins. The 27-error baseline reproduced exactly, so that result is unaffected, but the
> `npm ci` / build / test results are provisional for node 20.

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

> **DEV LOG 2026-12-10 · DIFF READY, NOT APPLIED · code-architect, contingent on OD-27**
> `tests/unit/test_app_info.py` (5 tests) passes: `app_info.APP_VERSION` equals the SemVer form of
> the `pyproject` version, the generated `frontend/src/appVersion.ts` and both npm version keys
> agree, and `VERSIONS.md` records the untagged version and names no tag that does not exist.
> `scripts/version_sync.py --check` exits 0 after the change and 1 before it. A new
> `backend/version.py` is the single source; the lane flagged it as a file its ownership list did not
> name.

- [ ] **NRL-02** · P1 · S · **`docs/VERSIONING.md` policy**
  *Action:* write down the SemVer meanings above, the component table, the deprecation window, and API versioning: OpenAPI `info.version` equals the app version, and a breaking API change moves to a `/v2` prefix.
  *Done when:* the document exists, and a test asserts that every component in the table is exposed by `/about` (NRL-08).

> **DEV LOG 2026-12-10 · BLOCKED · defect in the plan itself**
> `docs/VERSIONING.md` is written in full. The *Done when* also requires a test asserting that every
> component in the table is exposed by `/about`, and **no `/about` route exists in this tree**: a
> grep over `backend/` finds only `/health` at `app.py:255` returning `{'status':'ok'}`.
> `/about` is NRL-08, a **P2 task in Phase 5**, so this P1 task's acceptance test depends on a P2 task
> three phases later. A 12-line draft route is supplied and not counted as done. See decision D-09.

- [ ] **NRL-05** · P1 · S · **Release notes discipline**
  *Action:*
  - Convert `CHANGELOG.md` to the format above. Move the existing feature-themed content under "Pre-1.0 history".
  - CI checks that a change to `backend/`, `frontend/src`, `schema/` or the prompts adds an `Unreleased` entry. A `no-changelog` label skips the check for chores.
  - CI checks commit-message format.
  *Done when:* the CI check fails on a fixture PR with no changelog entry, and the changelog parses into versions and categories.

> **DEV LOG 2026-12-10 · DIFF READY, NOT APPLIED**
> Rehearsed on a throwaway git repository: a watched change with no changelog entry exits 1 naming
> the file, with an entry exits 0, `PONDER_NO_CHANGELOG=1` exits 0, and a non-Conventional commit
> message exits 1.
> **Deviation.** The CHANGELOG conversion moved the existing content verbatim under one
> "Pre-1.0 history" heading and demoted heading levels. No entry was rewritten or reclassified into
> Keep a Changelog categories.

- [ ] **NRL-03** · P0 · M · **Build identity on every record and export** (Phase 3; extends AO-02, DX-04, NA-20)
  *Action:*
  - Stamp app version, commit and dirty flag on KER, AOP and KE records, bank entries and every export's provenance block, together with schema, method, prompt, rubric, export-format, vocabulary and snapshot versions.
  - A run from a dirty tree is labelled `+dirty` and can never be tagged as a release.
  *Done when:* a new record carries every component; the export provenance block prints them; a fixture run from a dirty tree is marked `+dirty`.

> **DEV LOG 2026-12-10 · DIFF READY, NOT APPLIED · contingent on OD-27**
> `tests/unit/test_build_identity.py`, 10 tests, all passing, one per clause plus a legacy-record
> test. Exercised against a real git tree: build `0.3.0-dev.0+4962aba.dirty`, `is_releasable()`
> False. Stamp sites identified and patched across the record and export paths.

- [ ] **NRL-04** · P1 · S · **Assessment-method version** (Phase 3)
  *Action:* add a `METHOD_VERSION` constant plus a recorded map from `prompt_bundle_sha` and rubric constants to method version.
  *Done when:* CI fails when the prompt bundle or a rubric constant changes without both a `METHOD_VERSION` bump and an entry under "Assessment-affecting changes". Reports print the method version beside every rating.

> **DEV LOG 2026-12-10 · DIFF READY, NOT APPLIED**
> `backend/assessment/method_version.py` declares `METHOD_VERSION` 1.0.0 over seven rubric constants,
> with `METHOD_INPUTS` recording the prompt bundle sha and the rubric digest measured from the tree.
> `check_method_version.py` exits 1 when a rubric constant is edited with no bump.

- [ ] **NRL-06** · P1 · M · **Release procedure** (Phase 5): `docs/RELEASING.md` plus `scripts/release.py`
  *Action:*
  - Preflight: clean tree; the gate test suites (G1 to G6) green.
  - Bump the version; date the changelog section; update `CITATION.cff` and `codemeta.json` (NF-01).
  - Create an annotated, signed tag `vX.Y.Z` (OD-28).
  - Publish a GitHub release with the notes, a CycloneDX SBOM, `pip-audit` and `npm audit` reports, and sha256 checksums of the artefacts.
  - Pushing the tag triggers the image build and publication (NA-28). The release notes record the image digest.
  *Done when:* a dry run on a fixture repo produces the tag, the notes, the SBOM and the checksums, and it refuses on a dirty tree or a failing gate.

> **DEV LOG 2026-12-10 · DIFF READY, NOT APPLIED**
> `release.py --dry-run` refuses on a dirty tree and on a failing gate, and on a fixture repository at
> 0.3.0 it produced `RELEASE_NOTES.md`, a real CycloneDX SBOM, `npm-audit.json`, `SHA256SUMS` and an
> inspectable tag `v0.3.0`.
> **Deviation.** The SBOM step was proven only after installing `cyclonedx-bom` into a throwaway
> directory; it is not a dependency of the tree. `pip-audit` is absent and was not exercised. Tag
> signing (OD-28) was not exercised: no key in this sandbox.

- [ ] **NRL-08** · P2 · S · **Version visible to users** (Phase 5)
  *Action:* `/health` and `/about` return every component version; the UI footer and About panel show the app version and short commit; every export's footer carries them.
  *Done when:* a component test reads them from the About panel and an API test reads them from `/about`.

> **DEV LOG 2026-12-10 · SPECIFIED ONLY (P2), BUT IT BLOCKS NRL-02**
> Drafted: `/about` returns `component_versions()` plus both version spellings and the build string;
> `/health` gains the same block under a `version` key while keeping `status: ok`; `policy.py` needs
> `('GET','/about'): 'public'`. The UI footer needs the short commit from the `/about` payload.

- [ ] **NRL-07** · P2 · S · **Archive each release on Zenodo with a DOI** (7G, OD-08)
  *Done when:* the DOI of release N appears in `VERSIONS.md` and in `CITATION.cff`.

> **DEV LOG 2026-12-10 · SPECIFIED ONLY (P2)**
> Specified, not implemented: the Zenodo deposition happens after the tag is pushed, so it belongs in
> `docs/RELEASING.md` §6 and not in `scripts/release.py`. The DOI lands in a new `doi` column in the
> `VERSIONS.md` table and in `CITATION.cff`, which does not exist yet (NF-01).

- [ ] **NRL-09** · P2 · S · **Versioned data releases** (7G)
  *Action:* Evidence-bank and catalogue dumps as CalVer datasets, each with its own changelog and DOI, recording the generating app version and snapshot release.
  *Done when:* a dataset export carries its version, the app version and the snapshot release, and a second export with no changes reproduces the same content hash.


> **DEV LOG 2026-12-10 · SPECIFIED ONLY (P2)**
> Specified: CalVer `YYYY.MM.N` on the dump, with the app version from `build_identity()`, the
> snapshot release, and a content hash over the serialised rows in a fixed order. The
> reproducibility clause requires the dump writer to be ordered and to exclude timestamps, which is
> the expensive part of this task.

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
- [ ] **NA-29** · P1 · S · **Say truthfully which LLM providers work, and clear out Gemini leftovers** (absorbs R-44 from `ROADMAP_2026-12-01.md`; owner, 2026-12-09)
  *Finding:*
  - The Gemini provider was removed from the code in step 0.2 (`llm_provider.py:4`; `PROVIDERS` has one entry, Anthropic).
  - **The owner has decided that Ponder supports Anthropic, Google Gemini and OpenAI, with the same prompts for every provider.** The NL- tasks bring the three adapters (re)in.
  - Until they land, the code runs Claude only, but 261 lines in 49 tracked files describe Gemini as if it were the running provider.

  This task makes every text say what actually runs at each point, and removes the Gemini-era leftovers that the NL- adapter would not reuse.
  *A. Correct now: today these texts describe Gemini as the running provider.*
  - **Setup:**
    - `.env.example:1-3` sets `LLM_PROVIDER=gemini`, and the backend then silently falls back to Anthropic. Default it to `anthropic`.
    - List `GOOGLE_*` and `OPENAI_*` keys as "available from version X" only once their adapters exist.
  - **README:** `README.md:34,99` offers "Google Gemini or Anthropic Claude". State the providers that are supported now, and point to the NL- plan for the others.
  - **User-visible text, written provider-neutral ("the LLM", with the configured provider and model shown):**
    - the methodology/help page (`app.py:1417-1999`);
    - the method description at `topic_engine.py:1042`, which can reach exports.

    The provider and model that actually ran belong in the record (NRL-03), not in fixed text.
  - **Comments and docstrings describing the current pipeline,** made provider-neutral:
    - `assessor.py:2,282,1464`
    - `study_extractor.py:5,13`
    - `topic_engine.py:48,133`
    - `topics.py:10`
    - `settings_mgr.py:63`
    - `verdict_engine.py:1591`
    - `fulltext.py:6`
    - `scripts/timing_harness.py:8-9`
  - **Current-facing docs:**
    - `docs/ARCHITECTURE.md` diagrams: a generic "LLM provider (Anthropic / Google / OpenAI)" node;
    - `docs/LLM_PIPELINE_ROADMAP.md`;
    - `docs/reassessment_redesign.md`.
  *B. Leftovers, settled together with the NL- adapter design (no separate removal):*
  - `_MODEL_DEFAULT = "gemini-2.5-flash"` (`assessor.py:35`, `study_extractor.py:31`, `topic_engine.py:47`, `verdict_engine.py:89`) is defined but never read. Delete it; per-provider defaults live in one place.
  - The `GEMINI_TPM_*` tiers (`llm_concurrency.py:69,541-542`) become per-provider budget tables.
  - `log_gemini_*` and the log types `gemini_*` (`grounding_diagnostics.py:42-55`) become `llm_*`, still reading the old names.
  - `tests/conftest.py:7-25` forces `LLM_PROVIDER=gemini` for every test (R-44). Replace it with explicit per-provider test parametrisation.
  *C. Dated records, never rewritten:*
  - `CHANGELOG.md` past entries;
  - `docs/audit/2026-12-02/`, `docs/roadmap/` and its `archive/`;
  - `PHASE_0_AUDIT.md`, `GROUNDING_FIX_PLAN.md` and `IMPLEMENTATION_PLAN.md`.

  Each gets a one-line header: "Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set." `docs/methodology/ponder_methodology_bundle.md` is a verbatim snapshot of an old, 422-line `prompts.py` (the source of the "Gemini prompt library" heading). The current file has 1,635 lines and reads "Prompt library". Mark the bundle superseded, or regenerate it from the current code (NF-02).
  *Done when:*
  - no current-facing file (README, `.env.example`, `docs/ARCHITECTURE.md`, the help page, `backend/` docstrings) names a provider as "the" provider;
  - the providers it lists equal the adapters registered in `PROVIDERS`, which a test checks;
  - every group-C document carries the header.
  *Changelog:* "Changed", with no version bump of its own (NRL-05).
- [x] **ND-01** · P1 · XS · **Minimal README now** (owner, 2026-12-09; done 2026-12-09)
  *What was done:* the README was cut to a one-sentence description, the status and independence notice, the quick start, the layout and the licence. The description now covers AOPs, not only KER causality, and drops "agentic", which only the gather loop is.
  *Removed:* the v0.2.0 "What's new" notes, the topic-module table, the hard constraints, the XSD schema mapping and the references. They remain in git history (`bae3ffb`) and are the input to ND-02.
  *Rule until ND-02:* the README states only what is true of the current code. Every later task that changes the quick start (NA-01, NA-27, NL-16) updates it in the same pull request.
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
| §5.2 No sub-processors without approval | Ponder **inherently** sends text to third parties. Publish a sub-processor and data-flow register: the LLM providers (Anthropic, Google, OpenAI; NL-), any local-model host (NL-), Europe PMC, NCBI, ORCID, the hosting provider, HuggingFace (model download only). With BYOK, the user's own terms with their provider also apply. |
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

- [ ] **NA-28** · P1 · M · **Publish images and upgrade the deployed instance from dev** (with NRL-06; needs NA-27)
  *Flow:*
  ```
  feature branch ─PR, CI green─► main ─NRL-06 release─► tag vX.Y.Z-rc.N / vX.Y.Z
     ─CI─► ghcr.io image :X.Y.Z (+ digest, SBOM, provenance)
     ─scripts/deploy.sh upgrade X.Y.Z─► staging (rc) ─► production (final)
  ```
  *Action:*
  - **Publishing (GitHub Actions):**
    - On a `v*` tag, build the image and push `ghcr.io/<owner>/ponder:X.Y.Z` and `:X.Y`. An rc tag pushes only `:X.Y.Z-rc.N`.
    - Attach a build-provenance attestation and an SBOM.
    - Never push from a branch, and never move a version tag.
    - Registry visibility follows OD-31.
  - **`scripts/deploy.sh`,** run on the host:
    - `upgrade <version>`:
      1. Check that the image exists and that its digest matches the release notes.
      2. **Back up** `/data` (DuckDB file, `secret.key`) to `backups/<timestamp>-<old version>/`, with checksums.
      3. Set `PONDER_VERSION` in the host's `.env`.
      4. Run `docker compose pull && docker compose up -d`.
      5. Wait for `/health`, then check that `/about` reports the new version.
      6. If any step fails, roll back automatically.
    - `rollback`: restore the previous `PONDER_VERSION` and the matching backup. Restoring the backup is required: the numbered migrations (`db.py:133`) are forward-only, and a newer schema must never reach an older image.
    - `status`: print the running version, the image digest, the schema version and the latest backup.
  - **Migrations at start-up:**
    - The backend refuses to start on a database whose schema version is newer than its own.
    - It takes its own pre-migration copy of the DuckDB file before applying pending migrations, as a second safety net after the script's backup.
  - **Staging:**
    - a second Compose project on the same host, with a copy of production data;
    - every rc runs there first;
    - a final tag goes to production only after the staging run passes the G5 walk (LS-43).
  - **`docs/DEPLOYING.md`:** host requirements, first install, upgrade, rollback, and backup restore drills. HTTPS comes from a reverse proxy (Caddy or nginx) in front of `:8010`, and only the proxy port is exposed.
  *Done when:*
  - **upgrade drill:** on a test host with fixture data, `deploy.sh upgrade` from rc.1 to rc.2 (rc.2 carries a new migration) keeps every row, and `/about` shows rc.2;
  - **rollback drill:** a failing `/health` triggers an automatic rollback to rc.1 with the data restored and the checksums matching;
  - the old image refuses to start on the migrated database;
  - pushing a tag publishes an image whose digest appears in the GitHub release.
  *Gate:* until G6 passes, the deployed instance is reachable only by the owner (§2), for example behind the proxy's IP allow-list or on localhost through an SSH tunnel.

- [ ] **ND-02** · P1 · L · **Full documentation, written once the features are final** (owner, 2026-12-09; before the first non-owner release)
  *Action:*
  - Write `docs/` as a user guide, an administrator and deployment guide (NA-28 `DEPLOYING.md`), a methods document and a developer guide.
  - The methods document is the citable description of the method:
    - pipeline;
    - topic modules and the Handbook sections they follow;
    - hard constraints (open-access only, no quote without a span, qualitative ratings only, explicit uncertainties);
    - deterministic versus LLM stages (NL-40 register);
    - providers and prompt parity;
    - the XSD export mapping;
    - limitations;
    - references.
  - Rebuild the README as an entry point to these documents. Base the content on the removed README sections (ND-01) and on `docs/ARCHITECTURE.md`; verify each against the code, without copying.
  - Every factual statement cites a file, a test or a source register entry (NF-02).
  - Wording follows §3: "in Ponder", never "validated" or "approved".
  *Done when:*
  - a docs CI job checks every relative link and every `file:line` reference;
  - a test asserts that the providers, ports and environment variables named in the docs equal those in the code;
  - the aop-wiki-specialist and a second reader (§5) sign off the methods document;
  - `docs/ARCHITECTURE.md`'s outdated diagrams are replaced, and superseded documents carry the NA-29 header.
  *Depends on:* NL-40, NA-28, NA-29, NF-01, NF-02; written after the Phase 7 features it describes are merged, and updated per release (NRL-05).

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

### The LLM layer (NL-): providers, identical prompts, deterministic first, local models, skills

*Owner, 2026-12-09:*
1. Ponder supports **Anthropic, Google (Gemini) and OpenAI**.
2. **Prompts are exactly the same whatever the provider.**
3. Evaluate **light community (open-weight) LLMs** for some tasks.
4. Use **deterministic, non-LLM code wherever possible.**
5. Evaluate **skills** to improve how the app's agents perform.

Three specialists reviewed the code on 2026-12-09:
- llm-agent-engineer: providers, prompt parity and skills (NL-01 to NL-19);
- computational-scientist: an inventory of every LLM call and what code can do instead (NL-20 to NL-39);
- mle-reviewer: open-weight models (NL-40 to NL-59).

Their overlapping proposals are merged below; the crosswalk is in §8. All three worked by reading the code; only small offline probes were run, because no venv exists yet (G0). Where a finding was checked by running code, it says so.

**What they found (summary):**
- **Only Anthropic runs today** (`llm_provider.py:48-49`). The prompt text itself is not tied to a provider: `prompts.py` builds plain text. But:
  - **the adapter writes prompt text of its own.** It appends a JSON directive and a forced-tool directive to the system prompt (`llm_provider.py:110-113`, `:468-486`, `:593-600`). A Gemini or OpenAI adapter would naturally leave these out, so the prompts would differ by provider. *Run:* a mocked call shows that text in the request's `system`.
  - **`prompt_bundle_sha` misses model-visible text:**
    - five system constants (`verdict_engine.py:1652`, `topic_engine.py:1080`, `prompts.py:974,1151,1215`);
    - the loop directives (`assessor.py:2183,2191`);
    - the tool declarations (`assessor.py:2109,2138`);
    - the concordance re-read, missed-pass and review prompts.

    As a result `ReviewResult.prompt_hashes` is always `{}` (`reviewers.py:245-249`).
  - **The fingerprint records an effort setting that is never sent** (`llm_provider.py:621` vs `llm_profiles.py:259`, `run_provenance.py:157`). *Run.*
  - `build_search_query` bypasses the token gate, the retry ladder and the failure ledger (`assessor.py:168`).
- **About 22 LLM call sites cover 16 purposes; about 10 run on every KER.** Model output is stored without deterministic checks in several places:
  - `bool("false")` is `True` at `verdict_engine.py:766`, which can lower an overall rating by one level. *Run.*
  - `section_xpath` is copied from the model, although the server already holds it (`assessor.py:1889`).
  - Value checks use plain substring matching, so `"5"` matches "25 mg/kg" (`study_extractor.py:281`). *Run.*
  - Taxon ids and reference PMCIDs are published without verification (`taxonomy.py:71`, `topic_engine.py:491`).
  - `study_type` is guessed per statement, so one paper can carry different labels.
  - The XML export writes `tier="3"` for everything (`xml_builder.py:310`).
  - The essentiality collector uses whatever model the last topic run set (`topic_engine.py:50,112`, `essentiality.py:339`).
  - Retrieval ties are ordered by an unstable sort (`passage_store.py:77`). *Run.*
  - Three LLM paths are dead: `screen_articles_for_relevance` has no caller (checked), and so do the legacy extractor and `build_level_inference_prompt`.
- **Most of the token cost is double work.** The retrieve-driven gather loop (up to 60 turns, re-sending the whole history each turn) runs on top of the per-paper dossier pass. The code itself says the dossier pass yields 94% of statements and the loop a median of 6% (`assessor.py:1077-1080`; not re-verified).
- **Open-weight models fit only narrow tasks** on a CPU-only VM: reranking, NLI checks, tagging fallbacks, and perhaps query generation and the scope reviewer. The tool loop, full-paper extraction, rubric verdicts and synthesis stay on frontier models.

  The local embedder `all-MiniLM-L6-v2` is loaded unpinned from the Hub at run time (`passage_store.py:58`, `statement_bank.py:140`), so it breaks in an offline container. Its licence comment says MIT; the model card says Apache-2.0, to be verified.
- **Skills:** **Anthropic Agent Skills are rejected.** They are provider-specific (code-execution container, server-side loading) and would break the identical-prompt rule. At most, one provider-neutral "procedure pack" for the extractor gets a gated trial (NL-19).

**Rules that bind every NL- task:**
1. **One rendering of each prompt.** The prompt layer produces the final text: system text, turn texts, directives, tool names and descriptions, schema descriptions, and serialised tool results. Adapters only encode transport. The line between prompt and transport is OD-32.
2. **Code before LLM.** A value that can be computed (identifiers, sections read, study type from metadata, domains, ratings already fixed by the matrix) is computed. Where both paths exist, each field records its `source` (`rule|ontology|llm`).
3. **Every LLM reply passes a deterministic gate** before it is stored: schema, closed vocabularies, strict booleans, span and value checks, and identifiers checked to exist.
4. **No replacement without measurement.** A switch from LLM to code, or from a frontier to a local model, needs a pre-registered non-inferiority test (NL-38).
5. **Identity on every call:** provider, model requested and returned, revision or quantisation for local models, the parameters actually sent, and the prompt hash (NL-13, NL-52).

**Where the NL- tasks sit in the phases:**

| Phase | Tasks |
|---|---|
| 1 Checkable/CI | NL-20, NL-21, NL-27, NL-36, NL-37, NL-40; NL-07 (Anthropic only at first) |
| 2 Security/identity | NL-14, NL-55, NL-56 |
| 3 Traceability | NL-05, NL-06, NL-10, NL-13, NL-24, NL-26, NL-44, NL-52 |
| 4 Withdraw what is not true | NL-16 (setup part, with NA-29), NL-22, NL-23, NL-28, NL-29, NL-34, NL-59 |
| 5 Deployable/foundations | NL-01, NL-02, NL-08, NL-09, NL-11, NL-12, NL-03, NL-04, NL-15, NL-16 (rest), NL-42, NL-43, NL-45, NL-54 |
| 6 Measure | NL-38, NL-41, NL-17, NL-18, NL-46, NL-49, NL-53, NL-58; measurement half of NL-33 |
| 7 Extend | NL-19, NL-30, NL-31, NL-32, NL-33 (switch-over), NL-35, NL-39, NL-48, NL-50, NL-51 |

**Order:**
1. Close the trust gaps, which are small and touch no provider: NL-20, NL-21, NL-23, NL-27.
2. Make the prompt complete and singular: NL-05, NL-06, NL-07.
3. Build the neutral types and the Anthropic adapter: NL-01, NL-02.
4. Add Gemini and OpenAI: NL-03, NL-04, marked "experimental" until NL-17 passes.
5. Measure: NL-37, NL-41, NL-38.
6. Only then make any switch to code or to a local model.

#### NL-A. Providers and identical prompts (llm-agent-engineer)

- [ ] **NL-01** · P0 · M · **Provider-neutral request/response types**
  *Action:*
  - Replace the Gemini-named `llm_types.py` dataclasses with `LLMRequest`:
    - `system`;
    - `turns[{role, parts}]`;
    - `tools[ToolSpec{name, description, schema}]`;
    - `tool_mode: AUTO|REQUIRED|NONE`;
    - `output: TEXT|JSON(schema?)`;
    - `max_output_tokens`, `effort: low|medium|high|None`, `cache_hints`;
    - `meta{stage, profile, prompt_id}`.
  - Add `LLMResponse`:
    - `text` and `tool_calls[{id, name, args}]`;
    - `stop`, an enum: `END|TOOL|MAX_TOKENS|CONTEXT|SAFETY|OTHER`;
    - `usage{input, output, reasoning, cache_read, cache_write}`;
    - `provider`, `model_returned`, `request_id`;
    - an opaque `provider_state`, which carries thinking blocks, thought signatures and reasoning items.
  - Replace every `endswith("MAX_TOKENS")` test (e.g. `assessor.py:178`) with the enum.
  - Derive tool-call ids deterministically; today they use `hash()`, which changes per process (`llm_provider.py:503`).
  *Done when:*
  - grep finds no `finish_reason`, `candidates[0]`, `function_call` or `anthropic_block` outside `backend/llm/adapters/`;
  - every `stop` value has a test;
  - the same request built in two processes gives identical tool ids.
- [ ] **NL-02** · P0 · M · **Adapter protocol, the Anthropic adapter, and a single retry owner**
  *Action:*
  - Add a `ProviderAdapter` protocol: `encode`, `send`, `decode`, `classify_error → Transient(retry_after) | Fatal` and `rate_headers`.
  - Keep a `PROVIDERS` registry and move today's code into `AnthropicAdapter`.
  - Remove the inner retry in `post_messages` (`llm_provider.py:680-717`), so that `gated_generate` is the only retrier. Today one logical call can make about 8 HTTP calls.
  *Done when:*
  - a capture-transport test shows one HTTP attempt per `gated_generate` attempt;
  - the existing Anthropic pipeline tests pass unchanged.
  *Depends on:* NL-01, NL-21.
- [ ] **NL-03** · P0 · M · **Gemini adapter** (httpx against the Gemini REST API, no SDK)
  *Action:*
  - Map: system text → `systemInstruction`; tools → `functionDeclarations` (through NL-08); `tool_mode` → `functionCallingConfig` (under NL-09); JSON → `responseMimeType` (plus a schema where NL-08 allows it); effort → `thinkingConfig`.
  - Map the finish reasons, including SAFETY, RECITATION and a malformed function call.
  - Normalise usage: thought tokens to `reasoning`, cached tokens to `cache_read`.
  - Round-trip thought signatures through `provider_state`.
  - Treat 429/RESOURCE_EXHAUSTED and 5xx as transient.
  - Check field names against the current docs when implementing, and record the access date (NF-02).
  *Done when:* recorded-fixture tests, with no network, pass for text, JSON, a multi-turn tool loop with signatures, and truncation; NL-07 passes for Gemini.
  *Depends on:* NL-01, NL-02, NL-05, NL-08, NL-09, OD-36.
- [ ] **NL-04** · P0 · M · **OpenAI adapter** (the API surface chosen in OD-35, with `store=false`)
  *Action:*
  - Send the system text as `instructions`.
  - Map tools to function tools, `tool_mode` → `tool_choice` (under NL-09), JSON → `json_schema` (under NL-08), effort → `reasoning.effort`.
  - Map an incomplete/length response to MAX_TOKENS, and a refusal or content filter to SAFETY.
  - Normalise usage: reasoning tokens to `reasoning`, cached tokens to `cache_read`.
  - Read the `x-ratelimit-*` headers.
  *Done when:* the same fixture set as NL-03 passes, and so does NL-07 for OpenAI.
  *Depends on:* NL-01, NL-02, NL-05, NL-08, NL-09, OD-35.
- [ ] **NL-05** · P0 · S · **Render prompts once, outside the adapters**
  *Action:*
  - Move `_JSON_DIRECTIVE` and `forced_tool_directive` into `prompts.py` and register them. Every provider then receives them.
  - Render tool results to one canonical string in the neutral layer: `json.dumps(sort_keys=True, ensure_ascii=False)`. Adapters wrap that string and never re-serialise it.
  - Either send `EXTRACTOR_INSTRUCTION` and `APPRAISER_INSTRUCTION`, or remove them from the profiles. Today they are recorded but never sent.
  *Done when:*
  - an AST test finds no string literal reaching a text field inside `backend/llm/adapters/`;
  - the captured gather-loop request contains the directive exactly as `prompts.py` renders it.
  *Depends on:* NL-01, LLM-08.
- [ ] **NL-06** · P0 · S · **`prompt_bundle_sha` covers everything the model reads** (absorbs the computational-scientist's NL-25)
  *Action:* register and hash:
  - every system constant: `_VERDICT_SYSTEM_INSTRUCTION`, `_TOPIC_SYSTEM_INSTRUCTION`, `PAPER_DOSSIER_SYSTEM`, `CONCORDANCE_REREAD_SYSTEM`, `MISSED_PASS_SYSTEM`, the reviewer profile text, and the inline system text at `study_extractor.py:203`;
  - the concordance re-read, missed-pass, scope-review and rubric-review prompts;
  - `_TOOL_CALL_NUDGE` and `_COUNTER_SEARCH_DIRECTIVE`;
  - `citation_guard.retry_instruction`;
  - the NL-05 directives;
  - each `ToolSpec`, the reply schemas, and the version of the tool-result serialiser.

  Unregister dead prompts.
  *Done when:*
  - changing one character in any of these changes the bundle hash and exactly one `prompt_hashes` entry;
  - a recording stub fails CI when a text reaches `gated_generate` that is not in the registry;
  - `ReviewResult.prompt_hashes` is never empty.
  *Depends on:* LLM-08, NL-05.
- [ ] **NL-07** · P0 · M · **Prompt-parity test across adapters**
  *Action:*
  - Build one `LLMRequest` for every registered prompt, plus a scripted 3-turn gather loop.
  - Encode each through every adapter with a capture transport.
  - Extract the model-visible text, and assert that it is byte-identical across adapters and equal to the rendered source.
  - Assert that `prompt_bundle_sha` does not depend on the provider.
  - The permitted differences are listed in one table (OD-32).
  *Done when:* the test runs in CI with no network, and a deliberately injected adapter string makes it fail. It runs on Anthropic alone first, and covers each new adapter as it arrives.
  *Depends on:* NL-02, NL-05; NL-03 and NL-04 as they land.
- [ ] **NL-08** · P1 · S · **One schema dialect for tools and replies**
  *Action:*
  - Allow only the subset all three providers accept: `type`, `properties`, `required`, `items`, `enum`, `description` and nullable. No `format`, `oneOf` or `$ref`.
  - Each adapter has a transformer to its own dialect.
  - Whether native structured output is enforced is OD-34. The directive stays in the prompt either way.
  *Done when:* a validator rejects any schema outside the subset; the transformer output is snapshot-tested per provider.
- [ ] **NL-09** · P0 · S · **One forced-tool and loop-ending policy for every provider** (OD-33)
  *Action:*
  - The gather loop ends on a turn with no tool call (`assessor.py:694-708`). Native "required" modes, Gemini ANY and OpenAI required, remove that exit, so the loop would run to `max_iter`.
  - Use `tool_mode=AUTO` plus the identical directive everywhere, or else add a `finish_gathering` tool, which is a method change.
  *Done when:* a scripted test shows each adapter ending the loop before `max_iter`; the tool mode sent is recorded per call.
- [ ] **NL-10** · P0 · S · **A neutral effort setting, and an effort record that is true**
  *Action:*
  - Pass the profile to the adapter, so that `<PROFILE>_EFFORT` reaches the wire.
  - Map low/medium/high to Anthropic `output_config.effort`, the Gemini thinking level and OpenAI `reasoning.effort`.
  - `ANTHROPIC_EFFORT` becomes `LLM_EFFORT`; the old name is still read.
  - `_decoding_parameters` (`run_provenance.py:174`) records the value actually sent.
  *Done when:* with `EXTRACTOR_EFFORT=low`, the captured request carries low, and the fingerprint matches the wire value for every adapter.
- [ ] **NL-11** · P1 · M · **Model catalogue and role routing per provider**
  *Action:*
  - Add one table, `PROVIDER_CATALOGUE[provider] = {models, role_defaults, heavy_model}`, served to the UI.
  - Generalise `_get_anthropic_model` (`settings_mgr.py:410`).
  - Delete `ANTHROPIC_ROLE_DEFAULTS` (`llm_provider.py:86`), `is_anthropic_model` and the four dead `_MODEL_DEFAULT = "gemini-2.5-flash"` constants.
  *Done when:*
  - choosing another provider's model is rejected with a 400;
  - `get_model(role)` gives each provider's default;
  - no provider-specific model id exists outside the catalogue and the tests.
  *Depends on:* NL-02, OD-37.
- [ ] **NL-12** · P1 · M · **Limiter, usage and retries per provider**
  *Action:*
  - The budget key becomes `(provider, sha256(api_key)[:8], model_family)`. Today BYOK users share the server key's budget (`llm_concurrency.py:168-182`).
  - Keep per-provider ITPM/OTPM/RPM tables. Gemini and OpenAI publish a combined TPM, so they get a single bucket.
  - Reconcile budgets from normalised usage, with reasoning tokens counted as output.
  - Classify errors through each adapter's `classify_error`.
  - The `GEMINI_TPM_*` settings become rows in these tables.
  *Done when:*
  - two BYOK keys and the server key fill separate windows;
  - each provider's simulated 429 is retried, honouring retry-after;
  - an authentication error is never retried.
- [ ] **NL-13** · P1 · M · **Provider identity on every call and every record**
  *Action:*
  - Keep a per-call ledger row: provider, adapter and API version, model requested and returned, effort, tool mode and structured-output mode sent, `prompt_id`, prompt hash, usage, `stop`, latency.
  - In `RunFingerprint`, take the provider from the client actually used, not from `settings_status` (`run_provenance.py:110`). Add `prompt_bundle_sha` and an `adapter_bundle_sha`.
  - Link each statement and rating to the call that produced it.
  - Exports print the provider and model beside every rating.
  *Done when:* two runs on different providers show the same `prompt_bundle_sha` and different `provider`, and the export prints both.
  *Depends on:* NRL-03, NRL-04, NL-02.
- [ ] **NL-14** · P1 · M · **Keys and BYOK per provider** (with NS-06/NS-07)
  *Action:*
  - Replace the single `users.api_key_encrypted` and `sessions.api_key_ephemeral` (`store/accounts.py:187,204`) with `user_provider_keys(user_id, provider, ciphertext_aead, last4, created_at)`.
  - Tag the session key with its provider.
  - Add `GOOGLE_API_KEY` and `OPENAI_API_KEY` to the settings lists (`settings_mgr.py:284,463,494`).
  - Use `make_client(provider, key)` everywhere (`aop_routes.py:519`, `app.py:2870`).
  *Done when:*
  - a user can hold three keys, each round-trips through AEAD, and a tampered ciphertext fails;
  - a key never reaches another provider's adapter;
  - existing rows migrate as `anthropic`.
- [ ] **NL-15** · P1 · S · **Setup wizard and settings for three providers**
  *Action:*
  - The UI reads the catalogue from the API instead of its own lists (`SetupWizard.tsx:13-33`).
  - Provider picker, with one key field per provider.
  - When a key is entered, show a notice: "your text is sent to <provider>", linking SUBPROCESSORS.
  - Label providers that have not passed NL-17 "experimental".
  *Done when:* a frontend test renders all three from a mocked catalogue; no model id is hard-coded in `frontend/src`.
  *Depends on:* NL-11, NL-14, NL-17.
- [ ] **NL-16** · P1 · S · **Setup files, sub-processors and the provider list** (with NA-29 and NT-03)
  *Action:*
  - `.env.example` defaults to `LLM_PROVIDER=anthropic`. Add `GOOGLE_API_KEY=` and `OPENAI_API_KEY=` when NL-03 and NL-04 land.
  - In `docs/legal/SUBPROCESSORS.md`, add Google (Gemini API) and OpenAI, with the data sent, the region, the retention/training terms and the BYOK note.
  - Replace `conftest.py`'s forced `gemini` with per-provider test parametrisation.
  *Done when:*
  - the providers named in `.env.example`, the README and SUBPROCESSORS equal `PROVIDERS` (test);
  - the outbound-host test includes both new hosts.
- [ ] **NL-17** · P1 · L · **Cross-provider evaluation harness** (method signed off by the biostatistician)
  *Action:*
  - Inputs: the frozen offline corpus (NL-37), `tests/fixtures/golden_spans` (23 triples), `reference_run`, and at least 10 KERs with held-out papers.
  - Run each (provider, model) k ≥ 3 times. No temperature is set, so first measure the noise within one provider.
  - Metrics: grounded-statement acceptance rate, span validity and rejection reasons, agreement with golden, rating agreement per axis within and across providers, abstention, truncation and tool-protocol error rates, tokens, cost and wall time.
  *Done when:* `scripts/eval_providers.py` writes a versioned report keyed by `prompt_bundle_sha`, and each provider's "supported" status comes from the OD-39 threshold.
  *Depends on:* NL-03, NL-04, NL-13, NL-37, NL-38.
- [ ] **NL-18** · P2 · M · **Prompt caching, as transport only**
  *Action:*
  - Anthropic: `cache_control` on the system text, the tools and a stable history prefix.
  - Gemini: implicit or explicit caching. OpenAI: prefix caching, with a stable prefix order.
  - Markers stay out of the text.
  *Done when:* NL-07 still passes, and the NL-17 report shows the cache-read share and cost before and after, with metrics unchanged within noise.
- [ ] **NL-19** · P2 · M · **"Skills" as provider-neutral procedure packs: a gated trial, not a feature** (OD-41)
  *Action:*
  - Do **not** adopt Anthropic Agent Skills.
  - Build one pack, `skills/extractor-grounding@v1/`, containing:
    - `procedure.md`;
    - 3 to 5 worked `add_grounded_statement` examples, taken from papers outside the evaluation set;
    - a counter-evidence search procedure.
  - Render the pack into the extractor prompt, register it and hash it (NL-06).
  - A/B it against no pack on NL-17.
  - No packs or examples for the appraiser or the verdicts: examples anchor ratings and dilute the verbatim rubric.
  *Done when:* the A/B shows an acceptance rate above the noise band, no loss of span validity or rating agreement, and token cost no more than +15% after caching. Otherwise the pack is deleted and the decision recorded.
  *Depends on:* NL-06, NL-17, NL-18.

#### NL-B. Deterministic first (computational-scientist)

- [ ] **NL-20** · P0 · S · **Stop trusting fields the model types into the grounding gate**
  *Action:*
  - Take `section_xpath` from the server's candidate (`assessor.py:1889`), and keep the model's copy only as `model_section_xpath`.
  - Add a `strict_bool()` helper and use it at `assessor.py:1918`, `verdict_engine.py:766`, `essentiality.py:450,460` and the dossier `supports`.
  - Check `consideration_key` against `_VALID_AXES` (`assessor.py:1757`).
  - Isolate each dossier item in its own try (`assessor.py:1112,1424`), so one bad item no longer fails the whole paper.
  *Done when:*
  - a wrong `section_xpath` stores the paragraph's own xpath;
  - `supports="false"` is never stored as `True`;
  - a dossier with one malformed item still admits its other valid items, and the paper is not counted as failed.
- [ ] **NL-21** · P0 · S · **Route query generation through the gate**
  *Action:* replace `client.models.generate_content` at `assessor.py:168` with `gated_generate(stage="search query")`, and record `query_source` (`llm|fallback`).
  *Done when:*
  - `models.generate_content` appears only in `llm_concurrency.py` and the adapters (CI test);
  - a forced failure records `query_source="fallback"` in the ledger.
- [ ] **NL-22** · P1 · S · **Verify identifiers published in applicability rows**
  *Action:*
  - Resolve the taxon name even when the model gives an `ncbi_id` (`taxonomy.py:71`). If they disagree, replace the id and record the mismatch.
  - Drop `references` whose PMCID is not in the run's corpus, and rebuild `label` from `citations.short_citation`.
  - Check `evidence`, `structure`, `function` and `regulation` against closed vocabularies.
  *Done when:*
  - a wrong taxon id is corrected;
  - a reference outside the corpus is removed and counted;
  - no published row cites outside `pmcids_retrieved` (test).
  *Depends on:* NM-02.
- [ ] **NL-23** · P1 · S · **Number-aware value verification**
  *Action:*
  - At `study_extractor.py:281`, match on token boundaries, after normalising whitespace and unicode (µ/u, −/-, ×).
  - Add a shape check for incidence values.
  *Done when:*
  - `"5"` is rejected for "25 mg/kg" and accepted for "5 mg/kg";
  - an incidence of "12 ng/mL" is rejected;
  - every previously admitted value now rejected on the reference fixtures is listed and hand-checked.
- [ ] **NL-24** · P1 · M · **Schema-validate every LLM reply**
  *Action:*
  - Write one Pydantic reply model per prompt id, with enum fields and case-normalising validators.
  - Validate after `json_salvage`. Record violations in the failure ledger, and drop only the offending field or row.
  - This also fixes the case-sensitive `_parse_rating` (`verdict_engine.py:1618`).
  *Done when:*
  - every `gated_generate` call site parses through a named model (a test lists them);
  - `"high"` parses to `High`;
  - violation counts per stage appear in `prisma_counts`.
  *Depends on:* LLM-08.
- [ ] **NL-26** · P1 · S · **Version the deterministic methods**
  *Action:*
  - Give each module that changes outputs a `__method_version__`: `quantitative_object`, `domain_scope`, `citation_guard`, `statement_selection`, `span_canonical`, the verdict matrix, `rating_vote`, `taxonomy`, `bio_levels`, and the new extractors.
  - Record them in `RunFingerprint`.
  *Done when:* CI fails when a module's golden-output hash changes without a version bump.
  *Depends on:* NRL-04.
- [ ] **NL-27** · P1 · S · **Remove hidden model state**
  *Action:*
  - Delete the global `_ACTIVE_MODEL` (`topic_engine.py:50,112`) and pass `model` explicitly.
  - The essentiality collector uses `self.model` (`essentiality.py:339,401`).
  *Done when:* two concurrent jobs with different verdict models each record their own model on every call.
- [ ] **NL-28** · P1 · S · **Study type per paper, computed in code**
  *Action:*
  - Compute `paper_study_type` once per PMCID, from Europe PMC pubTypes, MeSH publication types and Methods-section lexicons, with `study_type_source`.
  - Use the LLM label only when no rule fires.
  - Drop `study_design_tier` from exports (OD-56).
  *Done when:*
  - every statement from one paper has the same type;
  - rule-vs-LLM agreement is reported (κ, confusion matrix);
  - no constant `tier="3"` remains.
- [ ] **NL-29** · P1 · S · **Section coverage computed in code**
  *Action:* derive `sections_read` from the paragraphs actually sent and the truncation point (`assessor.py:944`); the model's `sections_unusable` stays an advisory field.
  *Done when:* a truncated fixture paper lists exactly the sections that were rendered, and names the cut-off.
- [ ] **NL-30** · P1 · M · **Systems register from code, with the LLM as fallback**
  *Action:*
  - Species and strain: NCBITaxon dictionary matching over Methods, with strain normalisation.
  - Sex: regex to `canonical_sex`. Life stage: lexicon to an ontology term.
  - An LLM row is admitted only if its term appears in the sentence it cites.
  *Done when:* code-first F1 ≥ LLM F1 − δ (OD-53) on the gold subset; each row carries a CURIE and a `source`.
  *Depends on:* NM-02, NO-03, NL-38, OD-52.
- [ ] **NL-31** · P1 · M · **Applicability rows and domain of applicability from code first**
  *Action:*
  - Pre-fill the three tables from NL-30 and the verified study records.
  - Compute `out_of_declared_scope` with `domain_scope`, and `most_restrictive` with NCBITaxon lineage.
  - The LLM judges conservation and evidence level, and writes the prose.
  *Done when:*
  - the LLM cannot add a term absent from the verified systems;
  - the row set is identical across replicate runs on a frozen corpus.
  *Depends on:* NL-22, NL-30.
- [ ] **NL-32** · P1 · M · **Deterministic search query, with LLM terms as an optional addition** (OD-51)
  *Action:*
  - Build the query from KE titles, NO-03 component synonyms and MeSH entry terms, through a tested Europe PMC query builder with a grammar check.
  - LLM terms are recorded separately and shown in the preview.
  *Done when:*
  - the same KER and snapshot always give a byte-identical query;
  - recall of the gold PMCIDs ≥ the LLM query's recall − δ.
  *Depends on:* NO-03, NM-02, NL-38.
- [ ] **NL-33** · P1 · M · **Deterministic counter-search, and a decision on the gather loop** (OD-50)
  *Action:*
  - Run fixed counter-query templates per axis (KE terms × a negation/null-result lexicon) over the passage store, and pass the hits to the dossier or missed-pass reader.
  - Measure the LLM gather loop's unique admitted statements, and whether they change ratings.
  *Done when:*
  - the counter-search budget is met with the gather loop off;
  - the loop's unique contribution is reported with a 95% CI;
  - the owner sets the default.
  *Depends on:* NL-37, NL-38.
- [ ] **NL-34** · P2 · S · **Templated overall narrative, and a narrative–rating consistency check** (OD-54)
  *Action:*
  - Build the overall narrative from the matrix cell, the guardrails, `empty_reason` and vote agreement. Today it is an LLM call with no citation guard (`verdict_engine.py:1413`).
  - Flag any sentence that states a level different from the stored rating.
  *Done when:* the narrative is byte-identical across replicates with the same axis results; "High" under a stored "Moderate" is flagged.
- [ ] **NL-35** · P2 · S · **Rubric review: Q1 and Q3 checked in code**
  *Action:* Q3 (is a descriptor paraphrased?) uses fuzzy matching; Q1 reuses `resolve_claim_refs`. Only Q2 goes to the LLM.
  *Done when:* one LLM call per axis; Q1 and Q3 are reproducible offline; agreement with the old LLM Q3 is reported as κ.
- [ ] **NL-36** · P2 · S · **Delete dead LLM paths** (absorbs the mle-reviewer's screening task; OD-55)
  *Action:* remove `screen_articles_for_relevance` (`epmc.py:605`; it has no caller, checked 2026-12-09), the legacy `extract_study_records` path (`study_extractor.py:51-92,188`) and `build_level_inference_prompt` (`aop_prompts.py:274,418`).
  *Done when:* every remaining `gated_generate` caller is reachable from a route or the CLI (call-graph test), and dead prompts are out of the bundle.
- [ ] **NL-37** · P1 · M · **Record/replay harness and an offline determinism test**
  *Action:*
  - Add a cassette client keyed by (prompt sha, provider, model).
  - Freeze a corpus (JATS cache plus a sha256 manifest).
  - Make ranking ties stable: `np.lexsort((para_idx, pmcid, -score))` at `passage_store.py:77`.
  *Done when:* two offline CI runs of a full KER give an identical `EvaluationRecord` hash (ids and timestamps excluded), and a cassette miss fails the test.
  *Depends on:* NL-06, NL-26, NL-45.
- [ ] **NL-38** · P1 · L · **Measurement protocol and acceptance thresholds for every replacement** (absorbs the mle-reviewer's NL-57; biostatistician signs off)
  *Action:*
  - Fixture: 20 KERs (including KER302, KER972 and KER3356) with frozen corpora and baseline cassettes, k = 3.
  - Pre-register the metrics, the non-inferiority margins (OD-53), the CI method (cluster bootstrap by paper within KER, 2,000 resamples), per-slice minimums, and cost and latency ceilings. The threshold file is committed **before** any result exists.
  - Component level: precision/recall/F1 per field against gold, and κ between code and LLM. Missed-pass triage sensitivity ≥ 0.95, with a lower bound ≥ 0.90.
  - Downstream: per-axis quadratic-weighted κ no lower than the baseline's own replicate κ (TOST), plus a sign test for ordinal shift.
  - Power caveat: about 60 rating units give a κ CI of roughly ±0.15. Rating-level equivalence therefore guards against systematic shift; it is not proof of equality.
  *Done when:* a script returns pass/fail per task, failing closed on thin slices, and each replacement PR attaches its report.
  *Depends on:* NL-37, NL-41, OD-48, OD-53, LLM-07.
- [ ] **NL-39** · P2 · S · **Bring essentiality onto the KER grounding path**
  *Action:*
  - Use `span_for_quote` and record the `segmenter` (`essentiality.py:434-447`).
  - Classify manipulation type with a lexicon, keeping the LLM as fallback.
  - Filter unknown `statement_ids` out of AOP `claims` (`aop_synthesis.py:156-163`).
  *Done when:* spans carry `segmenter`; a near-miss quote is re-anchored as on the KER path; claims contain only known ids.
  *Depends on:* NL-27.

#### NL-C. Open-weight local models (mle-reviewer)

**Tiers:** A, encoders, rerankers and NLI models, run in-process; B, small generative models in a sidecar; C, frontier only. Tier C covers the gather loop, full-paper extraction, the concordance and missed passes, appraisal, verdicts, narratives and synthesis.

**Order:** pin the embedder (NL-45), then tier A (NL-46), then the gold data and thresholds (NL-41, NL-38). A tier-B sidecar comes only after that, and only for stages that use no tools (OD-43). CPU figures are estimates until NL-58 measures them: a 7–8B model at Q4 needs about 5 GB of RAM and generates about 3–8 tokens/s on 8 vCPUs.

- [ ] **NL-40** · P1 · S · **Register of LLM stages, each with a tier**
  *Action:* give every call site a stable `stage` name and exactly one tier (A, B or C), recorded in code.
  *Done when:* a test fails for a call with no stage name, or a stage with no tier.
- [ ] **NL-41** · P0 · M · **Frozen gold fixtures, shared by NL-17, NL-38 and every local-model trial** (OD-48)
  *Action:* gold sets for retrieval/rerank, query recall, scope verdicts, entailment, tagging and the NL-30 fields. Each set has a manifest: n, sampling frame, labelling procedure, licence, source ids and sha256. Tuning and test splits are kept separate.
  *Done when:* every fixture has its manifest, and field gold reaches inter-annotator κ ≥ 0.8.
- [ ] **NL-42** · P1 · M · **A "local" provider: an OpenAI-compatible endpoint behind the same adapter**
  *Action:* add a fourth `PROVIDERS` entry with a configurable base URL. It refuses stages that use tools, and produces JSON through `response_format` or a grammar.
  *Done when:*
  - NL-07 shows the same prompt bytes as the hosted providers (OD-46);
  - a tool-using stage routed to it fails closed at start-up.
  *Depends on:* NL-02, NL-40.
- [ ] **NL-43** · P1 · M · **Routing per stage**
  *Action:*
  - Map `stage → (provider, model)`, within OD-37's rule: one hosted provider per run, with tier-A/B stages allowed on the local provider.
  - Split query generation and screening out of the "extraction" role (`settings_mgr.py:383`).
  *Done when:* a test runs query generation locally and the verdicts on a hosted provider, and the fingerprint lists the provider per stage.
  *Depends on:* NL-40, NL-42, NRL-03.
- [ ] **NL-44** · P1 · M · **Model manifest: pinned revisions and checksums**
  *Action:* one manifest lists, for each local model: Hub repo, commit revision, file sha256, SPDX licence, quantisation, tokenizer revision, source URL and access date. Checksums are verified at start-up.
  *Done when:* a mismatched file stops start-up; every entry carries an id, version, licence and access date.
  *Depends on:* NA-27.
- [ ] **NL-45** · P1 · S · **Pin the embedder and load it offline** (absorbs the pinning parts of NL-26 and NL-37)
  *Action:*
  - Load `all-MiniLM-L6-v2` from the models volume, at a pinned revision, with `local_files_only`, through one loader shared by `passage_store.py:58` and `statement_bank.py:140`.
  - Correct the licence comment (`passage_store.py:27`).
  *Done when:* the backend runs with the network off, and the run record carries the embedder's revision and sha256.
  *Depends on:* NL-44, NA-27, NRL-03.
- [ ] **NL-46** · P1 · M · **Optional cross-encoder rerank in `PassageStore.retrieve`**
  *Action:* rerank the top `2*top_k` hybrid results. The flag is off by default. Candidate models are `ms-marco-MiniLM-L-6-v2` (Apache-2.0) and `bge-reranker-base` (MIT).
  *Done when:* recall@k and MRR are reported with and without the rerank on NL-41 data; switching it on bumps METHOD_VERSION.
  *Depends on:* NL-38, NL-41, NL-44.
- [ ] **NL-48** · P2 · M · **Trial of local-model query generation**
  *Action:* run candidate local models with the identical prompt, compared against the NL-32 deterministic query and the frontier query.
  *Done when:* a table gives the recall delta with a CI for each model, and is recorded even when the result is negative.
  *Depends on:* NL-32, NL-41, NL-42, NL-43.
- [ ] **NL-49** · P2 · M · **Measure the scope reviewer before any switch**
  *Action:* label gold for the five `SCOPE_VERDICTS` (`reviewers.py:34-45`). Measure the frontier model first; its precision has never been measured. Then measure local candidates.
  *Done when:* per-class precision/recall and κ are reported; `exclude_off_scope` stays False until the NL-38 threshold is met.
- [ ] **NL-50** · P2 · M · **Flag quotes that don't support their claim (NLI)**
  *Action:* after grounding, score whether the verified quote entails the statement, and store the score and label. The flag never excludes a statement.
  *Done when:* accuracy and F1 are reported on NL-41 data, and a test proves no statement's status changes because of the flag.
- [ ] **NL-51** · P2 · S · **Encoder/NER fallback for tagging**
  *Action:* after the NL-30 rules, an encoder or scispaCy fallback handles only unresolved terms, with the span still verified verbatim (OD-52).
  *Done when:* macro-F1 is reported against the rules-only baseline, and unresolved terms are counted in the funnel.
- [ ] **NL-52** · P1 · M · **Identity and sampling parameters recorded for local models**
  *Action:*
  - Per stage, record: provider, model id, revision, quantisation, runtime and version, and the sampling parameters actually applied (temperature, top_p, seed, max tokens).
  - Correct `temperature_applied` (`run_provenance.py:177-182`).
  *Done when:* changing the quantisation or the runtime changes the fingerprint.
  *Depends on:* NL-13, NL-44.
- [ ] **NL-53** · P1 · M · **Determinism harness for local generation**
  *Action:* greedy decoding with a fixed seed and thread count; 5 repeats per prompt, across batch sizes.
  *Done when:* the rate of identical outputs is reported per model and quantisation, and any non-determinism is noted in the manifest.
- [ ] **NL-54** · P1 · M · **Sidecar deployment and image-size guard** (with NA-27)
  *Action:* a Compose profile with a llama.cpp server, a models volume, a healthcheck, memory and CPU limits, and no external network. The backend starts normally without it.
  *Done when:* the backend image stays under the NA-27 target (CPU-only torch or ONNX), and no layer contains model weights.
- [ ] **NL-55** · P1 · S · **Egress declared per stage, and project privacy** (OD-44)
  *Action:*
  - Record per stage whether text left the host, and show "local" or "third-party" in the UI and in exports.
  - The project privacy setting (NP-01) can request local stages where they exist.
  *Done when:* a test with a mock transport shows that a project set to local-where-possible sends no tier-A/B stage to a hosted provider, and that the report lists egress per stage.
- [ ] **NL-56** · P2 · S · **Licence allow-list** (OD-45)
  *Action:* the manifest loader checks SPDX licences against an allow-list. Custom licences (Llama, Gemma, research-only) need an operator's acknowledgement.
  *Done when:* a model with a licence outside the list refuses to load until it is acknowledged, and the licence prints on the run record.
- [ ] **NL-58** · P2 · M · **Shadow mode and CPU cost measurement**
  *Action:* local candidates run beside the frontier model on real runs. Their output is stored and never used downstream. Record tokens/s, peak RAM and P95 latency per stage.
  *Done when:*
  - a report gives agreement, latency and memory on the target VM (OD-49);
  - a test proves shadow output never alters a stored assessment.
- [ ] **NL-59** · P2 · S · **A frontier-only register, with re-test triggers**
  *Action:* document why the tier-C stages stay on hosted models, and what result would reopen each decision.
  *Done when:* the register is linked from the settings help, and no UI text or document implies local models run those stages.

---

## 5. Which specialist owns which part

| Part | Lead agent | Second reader |
|---|---|---|
| Phase 0, NA-* | code-architect | build-error-resolver |
| NA-27, NA-28 (containers, deployment) | code-architect | security-reviewer |
| NL-01..19 (providers, prompt parity, skills) | llm-agent-engineer | typescript-reviewer (NL-15), security-reviewer (NL-14) |
| NL-20..39 (deterministic first) | computational-scientist | biostatistician (NL-38) |
| NL-40..59 (local models) | mle-reviewer | computational-scientist |
| ND-01, ND-02 (README, documentation) | doc-updater | scicomm-storyteller |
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
| OD-30 | Where does the deployed instance run (university VM, cloud VM, other), and who administers the host? | NA-28, OD-24 | **Decided 2026-12-09:** dev on uv in WSL, deployed as Docker images. Host still open: one Linux VM with Docker and Caddy is enough. A university VM keeps data under the institution, which also helps OD-24. |
| OD-31 | Container registry visibility: public or private images on ghcr.io? | NA-28, OD-07 | Private until the code licence (OD-07) is decided; public from then on, since the image holds no data or secrets. |
| OD-32 | What is "prompt" (must be byte-identical across providers) and what is "transport"? | NL-05, NL-07 | **Prompt:** system and user text, directives, tool names and descriptions, schema descriptions, serialised tool results. **Transport:** role names, where the system text sits, schema dialect keywords, cache markers, and the effort and tool-mode parameters. |
| OD-33 | Forced-tool policy | NL-09 | AUTO plus the identical directive on every provider. A `finish_gathering` tool only after NL-17, with a METHOD_VERSION bump. |
| OD-34 | Enforce native structured output? | NL-08 | The directive is always in the prompt. Native schema enforcement is allowed as transport and recorded per call. OpenAI strict mode is off. |
| OD-35 | OpenAI API surface | NL-04 | Responses API with `store=false`. |
| OD-36 | Google endpoint | NL-03, NL-16 | Gemini Developer API for BYOK first, with a warning that free-tier keys may be used for training. Vertex AI (EU region) later. |
| OD-37 | More than one provider in one run? | NL-11, NL-43 | One hosted provider per run. Tier-A/B stages may run on the local provider in the same run. |
| OD-38 | Which providers does the server key fund? | NL-14, NL-16 | The server key is Anthropic only; Google and OpenAI are BYOK only. |
| OD-39 | When does a provider stop being "experimental"? | NL-15, NL-17 | When cross-provider rating agreement and acceptance rate fall inside the within-Claude noise band (k = 3). |
| OD-40 | Does a provider change bump METHOD_VERSION? | NL-13, NRL-04 | No. It is a recorded run parameter, printed beside every rating. |
| OD-41 | Skills | NL-19 | No Anthropic Agent Skills. One provider-neutral extractor pack, as a trial gated on NL-17, or none. |
| OD-42 | What are local models for: cost, privacy, reproducibility? | NL-40, NL-38 | Privacy and reproducibility first. The cost saving is small, because the heavy stages stay hosted. |
| OD-43 | Tier A only, or also a generative sidecar? | NL-42, NL-54 | Tier A first (encoders, rerankers, NLI in process). The sidecar waits until NL-41 and NL-38 exist. |
| OD-44 | May a private project require local-only stages? | NL-55, NP-01 | Not as a hard block: the heavy stages need a hosted provider. Show egress per stage; the project administrator can choose local-where-possible. |
| OD-45 | Model licence policy | NL-44, NL-56 | Apache-2.0 or MIT by default. Llama and Gemma licences only with per-operator acknowledgement. |
| OD-46 | Does the identical-prompt rule apply to local models too? | NL-42, NL-48 | Yes, for comparability. A separately named, versioned local prompt is allowed only after a documented loss. |
| OD-47 | Embedding model | NL-45, NL-46 | Pin MiniLM now. Test alternatives under NL-46, with a METHOD_VERSION bump. |
| OD-48 | Gold labels: source, annotators, size | NL-41, NL-38, NL-49 | AOP-Wiki-cited references plus an expert-adjudicated sample: two annotators, about 200 papers stratified across 20 KERs. Never frontier output as the only gold. |
| OD-49 | Minimum VM; GPU later? | NL-54, NL-58, OD-30 | CPU, 8 vCPU / 16 GB. A GPU is a later option, not an assumption. |
| OD-50 | Retire the LLM gather loop once the deterministic counter-search exists? | NL-33 | Yes, if the upper 95% bound of its unique contribution is ≤ 5% of admitted statements and it changes no rating on the 20-KER fixture. Keep it behind a flag. |
| OD-51 | Search query: deterministic by default, or LLM first? | NL-32 | Deterministic by default; the LLM terms are an optional addition, shown in the preview and recorded. |
| OD-52 | NLP dependencies (scispaCy, about 100 MB) or dictionary-only? | NL-30, NL-51 | Dictionary matching on the pinned ontology subsets (NM-02) first. scispaCy only if the measured recall gap exceeds δ. |
| OD-53 | Non-inferiority margins | NL-28, NL-30..35, NL-38 | Closed-vocabulary fields: δ = 0.02 F1. Corpus recall: δ = 0.05. Ratings: no lower than the baseline's own replicate agreement. |
| OD-54 | Template the overall WoE narrative instead of generating it? | NL-34 | Yes; the rating is already deterministic. |
| OD-55 | Delete the dead LLM paths? | NL-36 | Yes; git history keeps them. |
| OD-56 | `study_design_tier`: drop it or compute it? | NL-28 | Drop it until a defined scale exists; today it is a constant. |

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
| NA-29 | R-44 (`ROADMAP_2026-12-01.md`) |
| NL-06 | computational-scientist's NL-25 (prompt bundle completeness), part of LLM-08 |
| NL-21 | llm-agent-engineer's gate bullet in NL-02 |
| NL-36 | mle-reviewer's NL-47 (screening: the function has no caller) |
| NL-38 | mle-reviewer's NL-57 (switch protocol and thresholds) |
| NL-45 | the embedder-pinning parts of NL-26 and NL-37 |
| ND-01 | the README rewording proposed on 2026-12-09 |

---

## 9. Log entries

### 2026-12-10 (a) · Phases 0 and 1 run with the team

Three lanes, 6,814 s of specialist time. Reports: `PHASE0_CODE_ARCHITECT_REPORT_2026-12-10.md`,
`PHASE1_tdd-guide_DX-03_UX-04_LS-35_2026-12-10.md`, `NRL_versioning_report_2026-12-10.md`, with the
lead's consolidation in `PONDER_PHASE0_PHASE1_LEAD_REPORT_2026-12-10.md`.

| Task | Outcome |
|---|---|
| DX-03 | Done when met in a copy, 75/75 AOP tests pass |
| UX-04 | Done when met in a copy, typecheck 27 errors to 0, 99 frontend tests pass |
| LS-35 | Blocked on OD-19; `compileall` green on 3.12 |
| NA-01 | Diff ready; found and fixed an orphaned-Vite leak not in the plan |
| NA-03 | Diff ready; exercised against a real expired certificate |
| NA-18 | Diff ready; Windows clause substituted with an ASCII-locale equivalent |
| NA-27 | Blocked on the frontend build and on a missing static-file mount |
| NA-02 | Partly superseded; import committed, legacy branch outstanding |
| NRL-01, 03, 04, 05, 06 | Diff ready, contingent on OD-27 |
| NRL-02 | Blocked by NRL-08 |
| NRL-07, 08, 09 | Specified only (P2) |

**Environment limits that qualify every number above.** Node measured at 26.5.0, not the owner's
22.22 or CI's node 20. The Docker image was written and never built. The Windows launchers were
written and never executed. No CI job was run anywhere. Only Python 3.12.16 is installed, so the
floor interpreter was never run. ruff, `pip-audit` and tag signing were not exercised. `.env` is
masked in the sandbox, so no live-provider path ran.

### 2026-12-10 (b) · First decision round closed

The owner answered the register. 47 decisions closed, 9 left open as O-1 to O-9, 5 resolved as
consequences of "Anthropic only until after the first release", 2 parked with counsel.

Closed answers that change work already written: OD-19 A makes LS-35's diff final; OD-27 A makes the
five NRL diffs final; D-01 A, D-02 A, D-03 A, D-04 A, D-07 A, D-08 A, D-09 A, D-10 A clear the
Phase 0 and Phase 1 blockers; OD-29 C drops the Windows launcher; OD-16 B accepts a server-side PDF
dependency; OD-43 C and the Anthropic-only instruction defer 22 NL tasks; OD-12 B cancels the two
federation tasks; OD-01 B cancels NV-07.

Four questions were sent back for explanation and are answered in `dev_explanations_2026-12-10.md`:
the private `ssl` call, what forking an AOP-Wiki entity means when nothing is written to AOP-Wiki,
deterministic against LLM-first search queries, templating the overall narrative, and
`study_design_tier`. Two conflicts between the owner's own answers were found and returned: OD-09
against OD-52, and D-05 against OD-07.

Measurements made to answer them, all from the owner's `test_runs/`: 21 records, 4 KERs, 5 or 6
replicates each. See findings 6, 7 and 8 above.

A licensing inventory was produced at the owner's request, covering 30 licensable assets across code,
redistributed content, dependencies and Ponder-produced content, with a measured dependency scan:
127 Python distributions of which 76 carry no licence metadata, and 114 npm packages of which one is
CC-BY-4.0.


---

## 10. Plan amendments, 2026-12-10 (b)

Produced by three specialist lanes against the "Findings the plan does not carry" list, after the
owner closed the first decision round. Full task text lives in the lane reports named in the last
column. Nothing here has been applied to any file.

### 10.1 Corrections to figures this log previously carried

Three numbers I reported were wrong, and the lanes re-measured them.

| Was reported | Correct, and how it was measured |
|---|---|
| "76 Python distributions carry no licence metadata" | **One.** `cuda-toolkit`. The 76 came from reading only the legacy `License:` field; 94 of 127 omit it, but all except one declare a licence through `License-Expression` or a trove classifier. The proposed hand-resolution of 76 packages is struck |
| "1 NVIDIA proprietary package" | **Fifteen.** All `nvidia-*` distributions carry `LicenseRef-NVIDIA-Proprietary` |
| "KER302: 6 replicates, biological plausibility High ×4 / Moderate ×2" | **Five comparable replicates.** `KER302_r101` is not a replicate of `r1..r5`: different prompt bundle hash, caps, appraiser model, fingerprint schema, 571 statements against 147 to 158, and a retrieved corpus overlapping at Jaccard 0.26. The primary set is 20 runs over 4 KERs, not 21 |

Two further qualifications on the replicate work. All 21 records were produced at commit `ba415d1`,
not at the audited `c74c6b7`, which has since added `statement_selection.py` and `rating_vote.py`;
the agreement figures therefore describe code that has moved. And the single CC-BY-4.0 npm package
is `caniuse-lite`, marked `dev` in the lockfile, so the attribution obligation on the distributed
build is probably moot pending one check.

### 10.2 What the lanes established

**Rating reproducibility.** Pooled modal reproduction is 17/20 for biological plausibility and 18/20
for empirical support, with cluster-bootstrap intervals 0.30 and 0.20 wide over 4 KERs. The rollup
*is* deterministic: `priority_rollup` returned one value over all 64 axis triples × 5 calls. So the
plan's claim under OD-54 is true of the rollup and false of the three rated axes, and
`verdict_engine.py:36-42` already says so in a comment. Chance-corrected agreement cannot be reported
on this design: Fleiss kappa is 0/0 on quantitative understanding. **OD-53's rating clause is
circular as written** and NL-64 replaces it. Rating-stage variance with the evidence set held fixed
remains unidentified, because no two replicates share an evidence set.

**Study quality.** Of the 1,265 stored statements that carry a `study_type`, **all 1,265 carry tier
3**; the tier varies only among the 871 rows written before `study_type` existed. Two of NL-28's
three acceptance clauses fail by measurement, and one of them is wrong as a target: "every statement
from one paper has the same type" fails for 13 of 58 source papers, at least three of which are
genuinely mixed-design. The recommendation is **to adopt no instrument as a score**. Klimisch and
ToxRTool are built for guideline study reports and would return a near-constant here, since 5 of 151
retrieved articles carry a specific Europe PMC design tag. OHAT needs a PECO a KER does not supply.
SciRAP fits best and refuses an aggregate score, which matches Ponder's own position under D-06.

**Licensing.** A new finding, **corrected by the lead on 2026-12-10 after verification**: the
verbatim OECD Handbook descriptors are held in source, sent in prompts, and exposed through
`GET /prompts/{prompt_id}` (`app.py:280-288`), which the earlier inventory did not surface. The lane
reported that route as **public and it is not**: `policy.py:55` classifies it `signed_in`, as it does
`GET /prompts` at line 54, and `GET /evaluation/{eval_id}/prompts` sits behind the `export`
capability at line 81. The public routes are `/health`, `/docs-page`, `/woe/rollup-modes`, `/topics`
and the `auth/*` group, and none of them emits a descriptor string: the `High` biological-plausibility
descriptor text appears in `prompts.py` alone and in none of `app.py`, `report.py`, `aop_page.py`.
The lane's marker counts were also high: **11 VERBATIM markers in `prompts.py` and 2 in
`essentiality.py`**, not 19 and 15.

So the exposure is real but narrower than reported. The audience is every signed-in account, and
registration is admin-invite only; the wider channel is the exported report, whose methods section
prints the phase, prompt, purpose and rubric table. `PONDER_AUTH=off`, the documented single-user
local bypass, removes the check altogether.

Also found, and not affected by the correction: `app.py:1787` states a single CC BY 4.0 for the whole
Europe PMC corpus, which is wrong per article; and three code sites call the embedding model MIT
while the plan records Apache-2.0.

### 10.3 Tasks added

| ID | Pri | Title | Lane | Full text in |
|---|---|---|---|---|
| DX-18 | P0 | `test_runs/` fixtures: skip with a named reason, paths rooted at the repository (D-01 A) | lead | tdd-guide report §6.5 |
| NL-60 | P0 | A replicate agreement published for every rated axis | biostatistician | rating_replicate_stability |
| NL-61 | P1 | An unparseable verdict reply is a failure, not a level | biostatistician | rating_replicate_stability |
| NL-62 | P1 | Variance decomposition: within run, between runs, between KERs | biostatistician | rating_replicate_stability |
| NL-63 | P1 | Reproducibility of the evidence set the rating reads | biostatistician | rating_replicate_stability |
| NL-64 | P1 | Rating reproducibility protocol with pre-committed thresholds, replacing OD-53's rating clause | biostatistician | rating_replicate_stability |
| NH-27 | P0 | Remove the constant study-design tier from every surface (OD-56 A) | toxicologist | study_quality |
| NH-28 | P0 | Declare study-quality appraisal as not performed (§3F element iii) | toxicologist | study_quality |
| NH-29 | P1 | Per-paper evidence reporting record, computed, with no roll-up | toxicologist | study_quality |
| NH-30 | P1 | Study type per experiment with a recorded source, correcting NL-28 | toxicologist | study_quality |
| NH-31 | P1 | (see report) | toxicologist | study_quality |
| NL-LIC-01 | P0 | Hash-locked Python resolution and a generated SBOM | data-steward | licensing decisions §6 |
| NL-LIC-02 | P1 | CI assertions on what the image must not contain | data-steward | licensing decisions §6 |
| NL-LIC-03 | P1 | Attribution on AOP-Wiki-derived files and surfaces | data-steward | licensing decisions §6 |
| NL-LIC-04 | P0 | Per-article licence on every bank statement | data-steward | licensing decisions §6 |
| NL-LIC-05 | P1 | ~~Prompt text behind authentication~~ **already satisfied**: the route is `signed_in` at `policy.py:55`. Re-scope to the export path and the report methods table | data-steward | licensing decisions §6 |
| NL-LIC-06 | P1 | Embedding model licence and pinned revision | data-steward | licensing decisions §6 |
| NL-LIC-07 | P2 | Export licence block and per-entity licence references | data-steward | licensing decisions §6 |
| NL-LIC-08 | P1 | Written position from the OECD on the Handbook wording; blocks G6 | data-steward | licensing decisions §6 |
| NM-11 to NM-14 | — | Methods catalogue: extraction agent, reuse, identifiers, curation (OD-12) | owner's answers | dev_decisions_r2 §4 |
| NP-05 to NP-09 | — | Privacy levels and two-vote validation (OD-21, OD-22) | owner's answers | dev_decisions_r2 §4 |
| NF-12 | — | One documented identifier scheme for every Ponder-minted entity | owner's answers | dev_decisions_r2 §4 |
| NT-05 | — | Terms of Service and privacy notice before the test instance is reachable | owner's answers | dev_decisions_r2 §4 |

**`DX-18`, written out**, since it is the lead's and has no report of its own:

> - [ ] **DX-18** · P0 · S · **The `test_runs/` fixtures 21 tests read** (D-01 A; AO-16/D-05)
>   *Action:* root the glob at `tests/unit/test_evidence_anchors.py:30` on the repository rather than
>   the working directory, and skip with a named reason when the directory is absent, since
>   `test_runs/` is gitignored at `.gitignore:15` and tracked nowhere.
>   *Done when:* a clean checkout gives 905 passed, 21 skipped, exit 0; the same 21 tests still pass
>   in a tree where `test_runs/` is present.

### 10.4 Tasks struck or amended

| ID | Change | Why |
|---|---|---|
| NF-09 (proposed) | **Struck** | It was scoped to 76 packages; there is one. NL-LIC-01 covers it |
| NF-10 (proposed) | **Struck** | `caniuse-lite` is a dev dependency; entry D3 holds the one check that would revive it |
| NF-11 (proposed) | **Superseded** by NF-01a, which adds `CITATION.cff` with `codemeta.json` and a parse test |
| NF-08 (proposed) | **Renumbered to NF-12.** `NF-08` already exists in the plan | identifier collision found by the lead |
| NF-01 | **Split** into NF-01a (identity metadata, P0) and NF-01b (licence files, blocked on OD-07) | licensing lane |
| NF-08 (existing) | **Criterion extended:** a test fails when an export contains a wiki-derived field with no CC BY-SA attribution block | licensing lane |
| D-05 | **Amended to `NOASSERTION`**, confirming the owner's O-6 answer | removes the conflict with OD-07 |
| OD-53 | **Rating clause replaced** by NL-64; the closed-vocabulary clauses stand | the clause is circular as written |
| NL-28 | **Corrected by NH-30.** Its "same type per paper" clause is wrong as a target | 13 of 58 papers are legitimately mixed-design |
| NH-07 and OD-25 | **Conflict recorded.** The two give different licences for the same object, user-authored KEs and KERs | for counsel, entry C3 |

### 10.5 A new owner decision the lanes opened

**OD-57 · Study-quality appraisal: how far to go.** Stop at removing the tier plus a declared
non-performance statement (NH-27, NH-28), or additionally build the computed per-paper evidence
reporting record (NH-29)? And may any appraisal ever reach a rating prompt? The toxicologist's
recommendation is to adopt no instrument as a score, and that nothing of this kind reaches a rating.

Five further judgements are open in the reproducibility lane: whether to extend the k = 3 vote to all
three axes at three times the rating cost, whether the agreement qualifier is published on every axis
or only when the anchoring axis splits, what absolute reproducibility floor to write into the
threshold file (0.80 lower 95% bound is proposed), whether to size the fixture at K = 20 and n = 5,
and whether `KER302_r101` should remain in `test_runs/` labelled as a replicate when it is not one.


---


### 2026-12-10 (c) · Findings addressed, plan amended

The owner closed all nine open questions: O-1 A, O-2 A, O-3 A, O-4 A with "work on a scale using the
team of agents", O-5 A, O-6 A, O-7 D, O-8 B, O-9 B, and confirmed §1.4 with "no second provider for
now". The fourteen proposed tasks in `dev_decisions_r2` §4 stand as written.

Three lanes then addressed the findings this plan does not carry: a biostatistician on rating
reproducibility, a toxicologist on the study-quality scale the owner asked for, and a data-steward
with a science-communication second reader on the licensing document. Their amendments are §10.

Each lane corrected a figure the lead had reported. See §10.1; the licence-metadata count was wrong
by a factor of 76, and the KER302 replicate set was wrong by one non-comparable run.


---

## 11. Phases 2 to 5, developed 2026-12-10 (c)

Four lanes, 12,557 s of specialist time, each starting from the Phase 1 state (899 passed, 21
skipped). Nothing applied to the repository. Decisions are in `dev_decisions_r3_2026-12-10.md`.

### 11.1 What each lane did

| Lane | Agent | Suite in its own copy | Headline |
|---|---|---|---|
| Phase 2 | security-reviewer, with fastapi-reviewer | **1037 passed, 21 skipped** (+138 tests) | Closed three live exposures; 21 tasks |
| Phase 3 | aop-wiki-specialist, with data-steward | **984 passed, 22 skipped** (+85 tests) | `backend/sources`, source labels, the fork rule, the identifier scheme |
| Phase 4 | doc-updater, with data-steward | **914 passed, 21 skipped** (+15 tests) | Retired wording across 56 files, guarded by tests; legal drafts |
| Phase 5 | data-steward, with database-reviewer | **1002 passed, 23 skipped** | Both P0 tasks, migrations 7 to 13, the methods catalogue |

**These four counts are not additive and not comparable.** Each lane measured in its own copy of the
same base. Merging them is a separate job, described in §11.4.

### 11.2 Phase 2: three live exposures closed

The security lane found and closed three things that were reachable in the running app: the provider
key appeared in job responses, so job routes now project an allowlist of eight named fields with the
owner stamped at every one of the five creation sites; CORS accepted a wildcard, so the origin
allowlist is now exact, with no pattern matching and a production refusal on an empty setting; and a
personal address with the password `adminponder` was committed in source, now removed from the code
and from four test files, with the seed admin generating a 144-bit password printed once to stderr.

Secrets are now AES-256-GCM under HKDF with the record id as additional authenticated data, and a
byte search of the data directory after driving the app through sign-in, a saved key, a session key,
a ticket and a settings write finds none of five sentinels, with a canary test proving the haystack
is actually read. ORCID sign-in is built with PKCE S256, server-side single-use state and nonce, and
refusals tested for replayed state, wrong nonce, wrong `aud` and `iss`, an expired token, a foreign
signing key and `alg:none`.

Your privacy answers are implemented: a component set more open than its project is refused without
an explicit confirmation and the confirmation is recorded with who and when, and `public` is refused
to a project administrator and allowed to a tool administrator.

### 11.3 What the lanes could not exercise

- **No live model call anywhere**, since `.env` is masked. `NM-11`'s extraction agent was driven by a
  stub in all 19 catalogue tests, so its own logic is tested and the model's behaviour on that prompt
  is not. `NH-01`'s "identical rating whether adjacent or non-adjacent" clause was not run.
- **No live ORCID round trip.** `NS-02` and `NS-03` ran against a stub minting real RS256 tokens from
  a fixture key; nothing confirms orcid.org behaves as the stub does.
- **No Docker host**, so `NA-28`'s upgrade drill, rollback drill and registry publish were not run,
  and `scripts/deploy.sh`, the Actions workflow and `docs/DEPLOYING.md` were not written.
- **Counsel's sign-off** on `NT-01` cannot be produced by an agent; 21 `[COUNSEL]` markers name what
  it must settle.
- `NP-02`'s full access matrix is reduced: the anonymous-by-public cell has no route to exercise
  until G6.

### 11.4 The merge is the next piece of real work

Every lane edited files outside its own ownership to make its acceptance tests runnable, and quoted
those edits as separate labelled blocks. Phase 5 did so most widely, across `app.py`,
`settings_mgr.py`, the models, the assessment, synthesis and agent packages and seven test modules.
Phase 2 touched `store/db.py`, `aop_routes.py`, `aop_policy.py`, `pyproject.toml`, `conftest.py` and
four existing test files whose assertions it deliberately reverses. Phase 4 changed five strings in
`app.py` and one assertion in each of three test files. Phase 3 changed four lines in
`aop_orchestrator.py` and `bio_levels.py`.

So four diff sets touch one base and overlap in `app.py`, `pyproject.toml`, the models and the test
suite. They cannot be applied in sequence without reconciliation, and the reconciled suite count is
not any of the four numbers above. That merge, with one measured figure at the end of it, is the
next task.

### 11.5 Two contradictions between the plan and the code

Both are now decisions rather than guesses.

1. **The confidence enums.** The plan asks for the two to be merged; `backend/models/evaluation.py`
   states their orthogonality as an invariant. Phase 3 built a documented crosswalk instead and
   raised `D3-01`.
2. **`license = "NOASSERTION"`** satisfies the all-rights-reserved position and is not an SPDX
   identifier, so strict `CITATION.cff` validators reject it. `D3-02`.

### 11.6 Tasks reached, and not

Phase 2 met 17 of its acceptance tests and left `NP-01`/`NP-02` plan text, `NP-04`'s interface
notice, the frontend caller updates for three removed routes, and `LLM-01`, `LLM-04` and `LLM-06`
for the LLM lane. Phase 3 met ten and left `NO-01`'s literal lint at full scope, the docs-page and
catalogue surfaces of `NA-21`, and `NH-11`'s API route. Phase 4 met eleven and left `NA-22`'s ZIP
README and XML `status="proposal"`, `NH-07`, `NH-08`, `NT-02` and `NT-04`'s export clause, all of
which are behaviour rather than prose. Phase 5 met thirteen and left `NA-28`'s three drills and
`ND-02`.

---


### 2026-12-10 (d) · Phases 2 to 5 developed

Four lanes ran in parallel on the owner's instruction: security-reviewer on Phase 2, aop-wiki-specialist
on Phase 3, doc-updater on Phase 4, data-steward on Phase 5, each with the second reader plan §5
names. Details in §11. Phases 6 and 7 were deliberately not started: the owner deferred them to the
next session, and they depend on these diffs being merged first.

42 owner decisions were raised, reproduced unedited in `dev_decisions_r3_2026-12-10.md`.


---

## 12. Phase 6 and Phase 7, developed 2026-12-11

Five lanes, 17,241 s of specialist time. Each started from `c74c6b7` plus the two approved Phase 1
patches, a base of 899 passed and 21 skipped. Nothing applied to the repository. Decisions are in
`dev_decisions_r4_2026-12-11.md`.

### 12.1 What each lane did

| Lane | Agent | Suite in its own copy | Tasks met | Not reached |
|---|---|---|---|---|
| Phase 6, measure | biostatistician | 983 passed, 21 skipped (+84 tests) | 8 | 5 |
| 7A, interface and colour | frontend-ux | frontend 215 tests in 19 files (base 99 in 10); backend untouched | 16 | 4 |
| 7B and 7C | aop-wiki-specialist | 1004 passed; frontend 159 in 15 files | 13 | 5 |
| 7D and 7E | aop-wiki-specialist | 990 passed, 21 skipped (+91 tests) | 11 | 5 |
| 7F, 7G, 7H | data-steward | 1039 passed, 21 skipped (+140 tests) | 26 | 4 |

As with Phases 2 to 5, **these counts are not additive**: each lane measured its own copy of the
same base.

### 12.2 Phase 6 built the instrument, not the measurement

No rating was produced, by design: `.env` is masked, so no provider key exists. What landed is the
frozen-evidence harness, the campaign driver, the replay path, the threshold gate and the analysis
code, tested against synthetic data with known answers.

**The campaign the owner must authorise is costed:** 100 runs, 11,700 calls, about 310 M input
tokens and roughly 26 h of serial wall time per arm. Provisional, and it should be read before the
campaign is approved rather than after.

Two defects were found on the way: a span-field defect in statement selection, and a parse-failure
criterion that cannot be attained as written. `NL-62` returns `identified=False` rather than a number
when no vote members are recorded, which is the right behaviour for an unidentified variance
component.

One figure did not reproduce and is declared rather than reconciled: the audit's linear-weighted
kappa of 0.635 and 0.735 came back as 0.662 and 0.728, while counts, raw agreement and both
Krippendorff alphas did reproduce.

### 12.3 Phase 7

**7A** closed NU-02, NU-03, NU-04, NU-07 and NU-08 with 54 new interactive tests, built the colour
token module and moved the status bars, the canvas scheme and the tour step onto it, added the NP-04
notice, and fixed the four frontend callers that Phase 2's route removals break. It wrote no backend
diff for the four tasks with a server half, because every file concerned is rewritten by the unmerged
Phase 2 diff; each half is specified in words instead.

**7B and 7C** delivered NA-06's versioned authored CRUD, the AOP assessment screen in Handbook order,
Tables 6 and 7, the modularity lint and structural validation, and closed the route gap Phase 3 left
open on the fork rule, with a byte-identity test. It had to substitute Phase 2's `project_items`
table from a fixture quoting that lane's own DDL, because the module does not exist in this tree.

**7D and 7E** made the AOP export a self-contained, XSD-valid AOP-Wiki document with every reference
resolving, and put provenance, a README, an `origins.csv` and a PROV-O sidecar in every KE, KER and
AOP bundle. It finished the two NA-22 clauses Phase 4 could not reach.

**7F, 7G and 7H** built the EMOD-aligned catalogue over migrations 14 to 20, seeded it from the
fetched Zenodo record, closed the vocabulary, FAIR and AOPWikiRDF tasks with pinned and
digest-recorded sources, and ran one `KnowledgeSource` contract suite over three adapters, which
**found three defects in the 2.x adapter**. On 7H it reported what survives as adapter hygiene rather
than building toward federation, as OD-12 requires.

### 12.4 Five cross-lane conflicts, three of them merge blockers

1. **`backend/sources/__init__.py` is created twice with different contents**, by Phase 3 and by
   Phase 5, and neither report mentions the other.
2. **Two schemes mint an authored entity id**, Phase 3's `NF-12` and Phase 5's `NA-04`.
3. **Global migration 6 is claimed twice**, by Phase 2's `entities_db` and by Phase 5's reservation
   for `NRL-03`.
4. **EMOD** means "Evidence Model" in the published schema and "Effect Model Description" in the plan.
5. **Two hash-route shapes** survive, NU-03's parameter array and the single identifier.

The first three produce a tree that does not build or does not migrate if both diffs are applied.

### 12.5 What no lane could do

No live model call, ORCID call or network call anywhere. Consequences carried forward: NA-10's
drafting step is driven by a supplied callable and NA-11's drafting was not written; NM-06's proposal
path ran on stubs; the NL-60 qualifier is stored and served but its rendering is unverified; NA-15's
PDF path has only its refusal branch tested, because WeasyPrint and its Pango and Cairo libraries are
absent here.

Two data files the work depends on are not in the repository and must be committed before several
tests can run on a clean checkout: `docs/data/aop_ke_ec.tsv` and the pinned AOP-Wiki snapshot. Every
release date, checksum and retrieval time in the 7D and 7E acceptance tests is a fixture value drawn
from `two_ker_aop.xml`, which holds 3 key events and 2 relationships, so counts taken from it are
fixture-scale.

One lane went further than the others to make its work runnable: 7F reconstructed 38 files from the
Phase 3 and Phase 5 reports as a separate local commit, so its diffs sit on top of that
reconstruction rather than on the shared base.

---


### 2026-12-11 · Phase 6 and Phase 7 developed

Five lanes on the owner's instruction, completing the plan's seven stages in development: Phase 6
under biostatistician, 7A under frontend-ux with a11y-architect and dataviz-specialist, 7B and 7C
under aop-wiki-specialist with code-architect, 7D and 7E likewise, and 7F to 7H under data-steward.
Details in §12, decisions in `dev_decisions_r4_2026-12-11.md`.

Because Phases 2 to 5 remain unmerged, each lane was given the reports it depended on and wrote
against those contracts, declaring its assumptions. That surfaced five cross-lane conflicts, three of
which block a merge outright.

Every one of the seven stages has now been developed. None of it is applied, and the merge is the
work that stands between this state and a tree that runs.

### Next entry

_(append below this line)_


## 13. The merge, 2026-12-11 (d)

Seven lane trees were reconciled into one. Two merge lanes ran: a backend lane over
Phases 2, 3, 5, 6, 7B/7C, 7D/7E and 7F/7G/7H, and a frontend and documentation lane
over Phase 4, 7A and the frontend halves of the 7-series. Two owner rulings arrived
during the merge and were built as separate increments.

### 13.1 What was measured, by the team lead, on the assembled stack

| Suite | Result |
|---|---|
| Backend, `python -m pytest -q` | 1652 passed, 59 skipped, 0 failed, 635 s |
| Frontend, `npx vitest run` | 25 files, 282 tests passed |
| Frontend typecheck and build | clean |

Base for comparison, same machine: 898 passed, 22 skipped. Python 3.12.16, duckdb 2.0.0.

The 59 skips each name a missing input. 21 need the untracked `test_runs/`, 20 need
`docs/data/methods2aop/fields.tsv`, 11 need the eval fixtures, 2 need
`docs/data/aop_ke_ec.tsv`, 2 need the 52 MB AOP-Wiki snapshot, 2 are the PDF refusal
path which cannot be exercised where the engine is installed, and 1 skips when the git
working tree is clean. No test was deleted and none was weakened.

### 13.2 The three hard conflicts

**`backend/sources/__init__.py`, created twice.** Phase 3 wrote a provenance surface of
16 names, Phase 5 a knowledge-source adapter surface of 12. The intersection of the two
`__all__` lists was computed and is empty, so the two were merged into one module that
re-exports both halves. Whichever lane merged second would otherwise have overwritten
the other silently, surfacing as an `ImportError` in a third lane.

**Two schemes minting an authored entity id.** Resolved as the owner directed: NF-12
canonical, NA-04 forms kept as resolvable aliases. This was a live failure, not a
theoretical one: `test_fork_wiki_entity_route` failed with `'uke:...' is not a Ponder
local id`. `backend.store.entity_ids.mint_canonical_id` is now the single minting path.

**Global migration 6, claimed twice.** Resolved as the owner directed: `entities_db`
keeps 6. Three further lanes collided above 14 and were renumbered. Migrations 1 to 26
were verified to apply in order, idempotently, on an empty and on a populated database.
NRL-03's reservation went to 27 and not to the register's 15, because 15 was taken by
`ke_db` once all seven lanes merged.

### 13.3 Nine cross-lane defects, fixed in the code

Each was invisible to the lane that caused it because it only appears when two lanes
meet: vocabulary literals in the fake source, seven unclassified catalogue routes,
seventeen 7-series routes sitting at a tier Phase 2 had redefined to admit unapproved
accounts, two imports of a deprecated shim, an AOP-Wiki XML parser outside
`backend/sources`, 64 undocumented columns caught by the NF-07 data dictionary, and a
cross-reference that did not resolve in-document. Six test assertions moved, each to a
mechanism that had shifted or to a strictly stronger claim.

Four patch misapplications were caught and repaired, three of them syntactically valid
and therefore silent: two `MIGRATION_MODULES` entries landed inside a SQL string, a
router registration landed inside a start-up `try:` leaving it without an `except`, and
a PDF footer line landed in the middle of an argument list.

### 13.4 OD7E-06, the PDF engine

Answered on 2026-12-11: the engine goes in the image. `weasyprint==70.0` is declared in
`pyproject.toml`, pinned exactly on the OD5-03 treatment because pagination and font
fallback move between renderer releases and an export that repaginates between two
installs is a reproducibility defect. The eight system libraries are recorded in
`SUBPROCESSORS.md` with the licence each declares, read from installed package metadata
and not recalled.

**The finding this surfaced: the repository has no image build.** There is no
`Dockerfile`, no `build:` stanza in `compose.yaml`, and no image job in CI;
`compose.yaml` only pulls a published image. So the half of the decision that puts
libraries into an image is **recorded and unexecuted**, and the claim that the image
carries them is unmeasured. What was measured is that an environment carrying them
renders a PDF through the real export path. The `apt-get` line is written down in the
note and in `pdf.SYSTEM_PACKAGES`, and a test holds that list and the register mutually
binding so it cannot rot while it waits for a build to live in.

### 13.5 OD-P2-07 and the statement bank scoping

Answered on 2026-12-11 as option (d), with a wider ruling: bank evidence is visible at
project level only, a member sees what the project generated plus what it reused, the
complete bank is administrator-only, and no identity is displayed outside the
originating project.

Built: `GET /statements` is scoped to the caller's projects and keeps its path, so an
un-updated client fails closed. `GET /admin/statements` is the unscoped listing at the
`admin` tier. Outside the originating project the `votes` list is **not constructed at
all**, which is stronger than emptying it, and validation counts travel instead.
`_vote_summary` now implements the tally set on 2026-10-24: each user's most recent
action counts once, a withdrawal counts as neither, equal and non-zero is `unresolved`.
`validation_status` loses the value `split`, which survives as a boolean beside the
verdict.

One schema addition was needed for the rule to be implementable precisely: a reused copy
recorded which evaluation it came from and not which bank row, so project membership of
a reused statement could only be answered at evaluation granularity, which would have
shown a project every sibling statement from that evaluation.
`GroundedStatement.reused_from_statement_id` closes that.

The Phase 2 test that asserted a validator's name reaches a non-member was split along
the new boundary rather than deleted, and both halves run. Three guards were
mutation-checked: unscoping the listing, leaking identity to everyone, and adding a
second validation-to-user join each turn the suite red.

### 13.6 Two defects left undone, because they need an owner decision

Stated rather than chosen, per the standing instruction.

**A validation's author is supplied by the caller.** `BankValidationRequest.user_session`
is a request-body field defaulting to `"anonymous"`, written into `user_validations`
without reference to the authenticated caller. Any approved user can record a validation
attributed to somebody else. The name now shown inside the originating project is
therefore a claim and not a record. The fix is about one line per route. It is already
filed as D-06, it is what blocks S-04 inter-rater reliability, and the interface posts
the literal string `ui-user`, so binding it to the caller changes the frontend contract
too. It is a decision about curation attribution.

**`GET /statements/stats` is installation-wide.** It returns totals over the whole bank
to any approved caller. It carries no evidence and no identity, so it does not breach
"never display identity", and it does disclose the size and KER spread of work in
projects the caller is not in. Scoping it is a four-line change.

### 13.7 What the merge could not reconstruct

Six data files, each derived and quoted in no lane report: the two Methods2AOP seed
tables, `docs/data/aop_ke_ec.tsv`, the four eval fixtures, and the 52 MB AOP-Wiki
snapshot. Nothing was substituted. Where a file was absent the dependent test skips with
a reason naming the file and, where one exists, the command that regenerates it. The
owner's `OD7G-05` answer to commit `aop_ke_ec.tsv` stands and is unexecuted for want of
the file.

Counts of catalogue rows, census figures and eval-agreement statistics are therefore
**not measured** in this tree, and no such number is reported anywhere in the merge
documents.

### 13.8 Delivery

Four patches applying in order to a clean extraction of `c74c6b7`, and the same tree as
an archive. The two Phase 1 patches of 2026-12-10 are superseded: the frontend patch
carries their content. Instructions in `docs/PONDER_MERGE_APPLY.md`.
