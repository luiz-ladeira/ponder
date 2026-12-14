# Phase 4, "Withdraw what is not true": doc-updater report

**Agent:** doc-updater (core) · **Second reader:** data-steward · **Phase lead:** aop-wiki-specialist
**Base:** Ponder at `c74c6b7` plus the two approved Phase 1 patches · **Date:** 2026-12-10
**Nothing was written to `/home/ladeira/ponder_dev/ponder`.** Every change below is a proposed
diff, produced and tested in a private working copy.

## Declarations, before anything else

1. **No live LLM call was possible.** `.env` is masked to `/dev/null`, so there is no provider key.
   Nothing that needs a model call was exercised. This affects NH-01's "identical ratings" clause
   and every export rendered from a real run.
2. **No item was subsampled.** All 11 tasks of Phase 4 in my scope were opened, and the file set
   was enumerated by grep over the whole tree, not by sample.
3. **Behaviour was not changed.** Where a *Done when* requires a behaviour change, I say so and
   hand it to the phase that owns the file. Three tasks (NH-07, NH-08, NT-02) are almost entirely
   behaviour and are therefore almost entirely handed over.
4. **One test file outside my ownership was edited**: `tests/unit/test_aop_layer.py`, one line,
   because it pinned the exact wording of a string NH-01 retires. Two frontend test files likewise,
   one assertion each. No test logic changed.
5. **`backend/api/app.py` was edited** for five user-visible strings and comments. My brief says
   its *routes* are not mine. I applied the string edits so the suite could exercise them, and I
   present them in a **separate** diff for the aop-wiki-specialist to accept or drop.
6. The two landing HTML mocks **could not be regenerated**; they were patched directly. See NU-01.

---

## Verdict, four lines

**Passed its acceptance test:** NA-22's first clause (no UI or export string contains "replica"),
NA-26 (retired phrases absent, enforced by a new test), NA-29 clauses 2 and 3 (the documented
provider set equals `PROVIDERS`, enforced by a new test; all 19 dated records carry the header),
NH-01 clauses 1 and 3 (no "indirect by construction"; the report lists each non-adjacent KER with
its note, shown by an existing test that passes with the new text), NT-03 (register exists, a new
test fails when the code names an unregistered host), NU-01 (the grep is empty), and the three
standing truths (port, Windows, VERSIONS.md). Suite after: **914 passed, 21 skipped**, from a
baseline of 899 passed, 21 skipped; frontend `tsc --noEmit` clean and **99 vitest tests pass**.

**Failed its acceptance test:** none. No test I ran is red.

**Not exercised:** NA-22 clauses 2 and 3 (ZIP README present in every bundle; XML `status="proposal"`
with a per-field origin map) because both are behaviour. NH-07 and NH-08 entirely, NT-02 entirely,
NT-04's export clause, and NT-01's counsel sign-off, which no agent can produce. NH-01's "identical
ratings" clause was not run, because a rating needs a model call; I report a grep instead and label
it as such.

**The owner must decide:** eleven items, listed in "Decisions for the owner". The four that block
other work are D-2 (how many LLM providers the documents may name), D-3 (the group-C headers shift
line numbers the 2026-12-09 plan cites), D-4 (the code declares 0.2.0 while `VERSIONS.md` now says
0.3.0), and D-6 (the Terms of Service cannot be published until the operating entity, the
contribution licence, the governing law and the liability clause are settled).

---

## What I RAN, and what I only READ

**Ran**

| Command | Result |
|---|---|
| `TMPDIR=/tmp PYTHONPATH=$PWD python -m pytest -q -p no:cacheprovider` (baseline, before any edit) | 899 passed, 21 skipped, 165.6 s. Matches the lead's measurement exactly. |
| the same, after all edits | **914 passed, 21 skipped**, 125.4 s |
| `npm ci` then `npm run typecheck` (`tsc --noEmit`) | clean, no output |
| `npx vitest run` | 10 files, **99 tests passed** |
| `pytest tests/unit/test_retired_wording.py test_provider_claims.py test_subprocessor_register.py` | 15 passed |
| `python build_mock.py`, `python build_mock_aop.py` | **both fail**: `FileNotFoundError: logos/biomech-ulg.png` |
| grep for each retired phrase over `backend/` and `frontend/src` | see each task below |

The 15 new tests are the difference between 899 and 914. No existing test changed status.

**Read, not run**

- The rating path (`verdict_engine.py`, `rating_vote.py`, `assessor.py`) contains no reference to
  `Adjacency` or `non_adjacent`. Adjacency appears only in `models/aop.py`, `ingestion/`,
  `agent/aop_orchestrator.py` and `synthesis/aop_page.py`. This is evidence that ratings do not
  depend on adjacency, and it is **not** the test NH-01 asks for.
- `oecd_status` is assigned only inside `backend/ingestion/`. No route or model method in
  `backend/api/` assigns it. This is evidence for NH-08 and is **not** the test NH-08 asks for.
- The MINERVA Terms of Service were not fetched. I worked from the clause map in the plan, which
  the owner supplied. Their wording is copyright and none of it is reproduced.

---

## Task by task

### NA-22 · P0 · Present exports as submission proposals, not replicas

> *Done when:* no UI or export string contains "replica"; every ZIP contains the README; XML
> validation still passes, with `status="proposal"` and an origin entry for every field.

**Clause 1: MET, and now enforced.** `grep -E "\breplica\b"` over `backend/` and `frontend/src`
returns nothing. Four sites were changed:

| File | Was | Is |
|---|---|---|
| `EvaluationPanel.tsx:730` | `'AOP-Wiki page replica (.zip)'` | `'Submission proposal (.zip)'`, with a note saying Ponder never writes to AOP-Wiki |
| `AopAssessment.tsx:117` | `"AOP-Wiki page replica (.zip)"` | the same |
| `CustomKerBuilder.tsx:302` | "the page replica export" | "the submission-proposal export" |
| `app.py:1289` | `"""AOP-Wiki page as a ZIP bundle` | `"""Submission proposal as a ZIP bundle` (handover diff) |

`tests/unit/test_retired_wording.py` fails if any of them returns. The word `replicate` is
untouched; the test uses a word boundary, which I checked against the 25 pre-existing uses of
"replicates" in the reproducibility prose.

**Clause 2: NOT MET.** Nothing adds a README to the ZIP. The ZIP builders are
`backend/synthesis/aopwiki_page.py` and `backend/synthesis/aop_page.py`, which emit
`{"AOP-Wiki.htm": ..., "AOP-Wiki_files/...": ...}`. Adding a file to the bundle is behaviour.
**I drafted the README text** so the owning task has nothing left to write: it is
`docs/exports/PROPOSAL_README_TEMPLATE.md`, quoted in full below, and it is wired to nothing.

**Clause 3: NOT MET.** `status="proposal"` and the per-field origin map are XML-builder changes in
`backend/synthesis/aop_page.py::_build_vendor_specific`. Behaviour. Handed to the aop-wiki-specialist.

**Also not mine, listed so it is not lost:** the route rename to `proposal.zip` / `proposal.html`
with the old names kept as aliases (`app.py:1275,1287`, `aop_routes.py:362`, and the two policy
tables `policy.py:84-85`, `aop_policy.py:51`); the neutral template with no AOP-Wiki logo or navbar
and the "Proposal for human submission" banner; leaving `authors`, `point-of-contact` and
`wiki-license` empty. **Note the interim inconsistency this creates**: the menu item now reads
"Submission proposal (.zip)" while the URL still ends `/aopwiki.zip` and the downloaded file is
still named `sample.zip` in one place and `AOP-<id>-aopwiki.zip` in the other. That is decision D-10.

### NA-26 · P1 · Wording audit

> *Done when:* a grep over `backend/` and `frontend/src` finds none of the retired phrases outside
> quoted source text and tests.

**MET for the phrase set I defined, which is narrower than the literal reading of the task.**
This needs stating plainly, because it is a judgement I made and the owner may reverse it.

The task says to retire "AOP-Wiki page". That string appears in two senses:

1. **The claim**, which overstates what Ponder does: "AOP-Wiki page replica", "export as an
   AOP-Wiki page", "AOP-Wiki page as a ZIP bundle", "matches AOP-Wiki KER page layout",
   "AOP-Wiki page structure". **All retired.**
2. **The honest absence**: "Authored here, so it has no AOP-Wiki page", `>no AOP-Wiki page</span>`,
   "a custom relationship has no AOP-Wiki page". These say that an entity created in Ponder does
   not exist on aopwiki.org, and they exist so the interface does not render a dead link. They are
   true and they are the opposite of the overclaim. **Kept.** Twelve sites, in `links.ts`,
   `pills.tsx`, `EvaluationPanel.tsx`, `AopEntry.tsx`, `AopPathway.tsx` and `aop/types.ts`.

So the test enforces a phrase list, not the bare string. The list, with the reason each was retired,
is in `tests/unit/test_retired_wording.py`, quoted in full below. **Decision D-1** asks the owner to
confirm the narrowing.

What was retired, with evidence:

- `ker_page_order.py:2,6`: "Canonical KER-page topic order aligned to AOP-Wiki layout" and
  "# Canonical order: matches AOP-Wiki KER page layout" become a statement that the order is
  Ponder's own, following Handbook §3, and that a report in this order is a Ponder document.
- `EvaluationPanel.tsx:1048`, `report.py:13`, `EvaluationPanel.tsx:1108`: the same word "canonical"
  used for the same order.
- `aop_topics.py` (five sites): "reproduce AOP-Wiki page furniture" and "AOP-Wiki page structure"
  become "structural fields read from the pinned AOP-Wiki snapshot".
- The docs page's "Live" claim, `app.py:1788`: the row read
  `AOP-Wiki JSON feeds | Live (aopwiki.org/*.json)`. It now names the public JSON endpoints, says
  each field carries the time it was read, and names the pinned snapshot as the reference copy.
- **"AOP-Wiki-ready" does not occur in the tree.** The grep is empty at `c74c6b7`. Nothing to retire.
- `is_canonical`: the plan's §3 rewording is "Ponder-preferred version". The field is not surfaced
  in any user-visible string; it appears in `db.py:37,992`, `evaluation.py:921` and one JSON field
  at `app.py:601`. I documented it at the model: it is the version Ponder shows and exports by
  default, a local preference inside one installation, and not an authoritative or endorsed
  version. **Renaming the column and the JSON key is behaviour** and is handed over.

**A second finding, not in the task.** `app.py:1783-1784` carried the same Anthropic row twice, the
second reading "Same stages, when `LLM_PROVIDER=anthropic`". That is the Gemini row after a
mechanical find-and-replace. Collapsed to one row in the handover diff.

### NA-29 · P1 · Say truthfully which LLM providers work

> *Done when:* no current-facing file names a provider as "the" provider; the providers it lists
> equal the adapters registered in `PROVIDERS`, which a test checks; every group-C document carries
> the header.

**Clause 2: MET and enforced.** `tests/unit/test_provider_claims.py` imports `PROVIDERS` from
`backend.llm_provider` (which holds exactly `("anthropic",)` at this commit), asserts the
`.env.example` default is a registered adapter, and asserts that any paragraph of `README.md`,
`.env.example` or `docs/ARCHITECTURE.md` naming an unregistered provider also marks it as planned.
When an NL- task registers Gemini or OpenAI, this test fails until the documents follow.

**Clause 3: MET.** Nineteen dated records carry the header
`> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.`
inserted as exactly one line immediately after the first heading, so every file shifts by the same
+1: `docs/GROUNDING_FIX_PLAN.md`, `docs/IMPLEMENTATION_PLAN.md`, `docs/PHASE_0_AUDIT.md`, the
thirteen markdown files of `docs/audit/2026-12-02/`, `docs/roadmap/ROADMAP_2026-12-01.md` and
`docs/roadmap/archive/ROADMAP_2026-06_audit.md`. `CHANGELOG.md` carries an equivalent note scoped
to its dated entries. **`docs/audit/2026-12-02/ponder_new_items_crosswalk.csv` was skipped**: a
header line would corrupt the CSV. **This shifts line numbers that the 2026-12-09 plan cites**, for
instance `HANDBOOK_ALIGNMENT.md:1027-1030` is now at 1028-1031. That is decision D-3.

`docs/methodology/ponder_methodology_bundle.md` is marked superseded at the top, with the specific
reason: its `prompts.py` section is 422 lines and the current file is 1,635 lines with the heading
"Prompt library". NF-02 regenerates it.

**Clause 1: MET for `.env.example`, `README.md`, `docs/ARCHITECTURE.md` and the backend docstrings.
NOT met for the help page, deliberately.**

- `.env.example` defaulted `LLM_PROVIDER=gemini` with a `GEMINI_API_KEY` line, and the backend then
  fell back to Anthropic silently. It now defaults to `anthropic`, lists only Anthropic's keys, and
  says in a comment that Google and OpenAI keys are not read by this version. `GOOGLE_*` and
  `OPENAI_*` are **not** listed, per the task's "available from version X only once their adapters
  exist".
- `README.md:34,99` as cited in the plan no longer exist. ND-01 already cut the README, and at this
  commit it read "**LLM providers:** Anthropic today. Google Gemini and OpenAI support is planned".
  Tightened to name Anthropic as the only provider this version runs.
- Comments and docstrings, all nine sites the task names, made provider-neutral: `assessor.py:2,282,1464`,
  `study_extractor.py:5,13`, `topic_engine.py:48,133`, `topics.py:10`, `settings_mgr.py:63`,
  `verdict_engine.py:1591`, `fulltext.py:6`, `scripts/timing_harness.py:8-9`.
- `topic_engine.py:1042`, the method description that reaches exports, read
  "Gemini grounded-statement extraction". It now reads "LLM grounded-statement extraction (the
  provider and model that ran are recorded with the run)".
- `docs/ARCHITECTURE.md`: the six Gemini nodes in the three mermaid diagrams become a generic
  `LLM provider (Anthropic now; Google / OpenAI planned)` node and an `LLM provider` participant.
  `docs/LLM_PIPELINE_ROADMAP.md`, `docs/reassessment_redesign.md` and `docs/PHASES.md` likewise.
- **The help page keeps "Ponder runs on Anthropic Claude over the Messages API".** With one adapter
  registered, that sentence is true, and replacing it with "the LLM" would make the page less
  informative without making it more honest. The provider-neutral rewrite becomes correct when the
  NL- adapters land. **Decision D-2.**

**Group B was deliberately not touched**, because the plan settles it with the NL- adapter design
and says "no separate removal": `_MODEL_DEFAULT = "gemini-2.5-flash"` (four sites, defined and never
read), the `GEMINI_TPM_*` tiers, `log_gemini_*` and the `gemini_*` log types, and
`tests/conftest.py:7-25` forcing `LLM_PROVIDER=gemini` for every test. Changing conftest is
behaviour of the suite and would need the per-provider parametrisation that R-44 specifies.

### NH-01 · P1 · Non-adjacency is a topology fact, not a weaker-evidence fact

> *Done when:* no string contains "indirect by construction"; the same KER, adjacent in one AOP and
> non-adjacent in another, gets identical ratings; the §4C digest lists the non-adjacent KERs.

**Clause 1: MET and enforced.** The phrase occurred once, in `NON_ADJACENT_CAVEAT`
(`aop_orchestrator.py:70-77`). The constant now says that non-adjacency is a fact about where the
relationship sits in the pathway, that it is not a statement about the strength of its evidence, and
that it is rated under the same rubric. The policy comment above it (`:58-66`), which called the
question an open owner decision, now states the topology position and cites HB p.25 ll.954-987 and
p.40 ll.1601-1609. The model docstring at `aop.py:295` follows. Three user-visible strings follow:
`AopPathway.tsx:631`, `AopAssessment.tsx:170`, `AopAuthor.tsx:752`. The pill at
`AopAssessment.tsx:163` read "indirect, unrated" and now reads "non-adjacent".
`tests/unit/test_retired_wording.py` guards "indirect by construction", "carries no
weight-of-evidence rating" and "no rating policy for indirect linkage".

**Clause 3: MET, by a test that already existed.**
`tests/unit/test_aop_layer.py::test_a_non_adjacent_link_carries_its_caveat_everywhere` asserts the
note reaches `render_aop_report(record)` and that "non-adjacent" reaches
`build_aop_page_html(record)`. It passes with the new text. `aop_page.py:770-772` emits one line per
non-adjacent link, "**KER {id}, non-adjacent.** {note}", and `aop_orchestrator.py:234,240` puts the
count and the list of `non_adjacent_ker_ids` in the AOP overview. I changed one assertion in that
test, from the retired phrase to "non-adjacent in this AOP". **That edit is in my diff and the owner
should look at it**, because changing a test to match new prose is the move that hides a regression
when it is done carelessly. Here the test checks that the note travels, and it still does.

**Clause 2: NOT RUN.** A rating needs a model call and there is no key. What I can report is a read:
no module in the rating path refers to adjacency. **The A-11 rating cap turns out never to have
existed in code.** There is no branch anywhere that caps, suppresses or alters a rating for a
non-adjacent link. The only adjacency-dependent behaviour is the `skip` policy
(`aop_orchestrator.py:294-300`), which leaves the link unassessed when an operator asks for that.
So the thing being withdrawn was a claim in prose that contradicted the code: the interface told the
reader the ratings were produced under a rubric that did not fit, while the code rated identically.
That is exactly the shape Phase 4 exists to find. The behavioural test belongs to the
aop-wiki-specialist.

### NH-07 · P1 · Licensing per the Handbook

> *Done when:* no export of a wiki-sourced AOP says "All rights reserved", and the change list names
> every field that differs from the snapshot.

**NOT MET. Behaviour, handed over.** My part is the wording, and it is written:

- Terms of Service §8.3 to §8.6: AOP-Wiki-derived content stays CC BY-SA 4.0 with attribution, a
  licence link and a list of changes; an export of a wiki-sourced AOP is never marked all rights
  reserved; KE and KER exports are CC BY-SA 4.0; a user AOP defaults to CC BY-SA 4.0, may elect all
  rights reserved only at creation, the election lapses after twelve months and the change is
  irreversible.
- The proposal README repeats the licence statement for the reader of an export.

Two things the owner should see. First, **"Ponder stays all rights reserved" and NH-07 are about
different objects**: the software is all rights reserved (§8.1, no LICENSE file, no licence
identifier anywhere, which I verified), and the *content* licence is CC BY-SA 4.0 because the
Handbook and AOP-Wiki's own licence require it. The documents now say both, separately. Second, a
twelve-month all-rights-reserved election that lapses irreversibly is **flagged for counsel** in
§8.5; I did not assert that it is enforceable.

### NH-08 · P1 · OECD status and project number are read-only

> *Done when:* a test asserts that no route or model method writes these fields for a user AOP.

**NOT MET. Entirely behaviour and a test over routes, both outside my ownership.** Read evidence:
`oecd_status` and `saaop_status` are assigned only in `backend/ingestion/aopwiki.py:341,700` and
`backend/ingestion/aopwiki_native.py:280-306,404-407`, that is, from the snapshot or the public JSON.
No assignment exists in `backend/api/`. The display sites (`app.py:2147`, `aopwiki_page.py:194`,
`report.py:124-129`, `aop_page.py:187-189`) render the ingested value. The §3 rewording for H-18,
"displayed only as ingested", is therefore true of the code today; what is missing is the test that
keeps it true. Handed to the aop-wiki-specialist.

### NT-01 and NT-05 · Draft the Terms of Service and the privacy notice

> *Done when:* both documents exist under `docs/legal/` with a version and date, every row of the
> clause map is addressed or explicitly marked not applicable, and counsel's sign-off is recorded in
> the decision log.

**Clauses 1 and 2: MET. Clause 3: cannot be met by any agent.**

Three documents, each v0.1-draft, dated 2026-12-10, each headed **DRAFT, NOT IN FORCE**:

- `docs/legal/TERMS_OF_SERVICE.md`, sixteen clauses following the MINERVA structure in order,
  with a coverage table that answers **every one of the fourteen clause-map rows**. None is marked
  not applicable; every MINERVA clause has a Ponder counterpart.
- `docs/legal/PRIVACY_NOTICE.md`, eleven clauses, with a table of eleven data categories giving
  source, purpose, proposed legal basis and retention for each.
- `docs/legal/SUBPROCESSORS.md`, nineteen hosts plus three not yet reachable.

**Twenty-one clauses carry a `[COUNSEL]` marker.** A marker means the sentence beside it is a
placeholder for a decision, never a recommendation. I invented no legal position. The ones that
block publication are listed in the terms' own closing section and in decision D-6. No MINERVA
wording is reproduced; only the clause order is followed, and the documents say so.

The Ponder-specific content the clause map asks for is in: the independence statement (§2.2), the
intended-use and out-of-scope text (§2.3, §2.4), the "checked in Ponder" rule (§2.5), AI output
needing expert review (§2.6, §11.2), who pays for model calls (§4.2), the fact that text leaves the
instance as an ordinary part of how Ponder works (§5.2), the acceptable-use ban on personal, health
and confidential third-party data (§5.1), the Evidence bank clause (§9, five sub-clauses), referencing
(§7), and deletion against retention (§13.3, §13.4).

**NT-05 is NT-01's deliverable.** The lead's brief adds NT-05 as "draft them, modelled on MINERVA,
before the test instance is reachable by anyone but the owner". That is the same work as NT-01, and
I did it once. I did not create a second backlog identifier.

### NT-02 · P1 · Record acceptance at sign-up and on each change

> *Done when:* a test shows that sign-up without acceptance creates no account, that a version bump
> sends existing users to the accept screen with no other route reachable, and that the audit row
> records the version.

**NOT MET. Entirely behaviour: a schema change (`users.tos_version`, `tos_accepted_at`), a route
gate and an audit event.** My part is the clause, and it is written: Terms §14.2 states that the
version and the time of acceptance are recorded against the account, that acceptance is written to
the audit log, and that a user who has not accepted the current version can reach only the
acceptance screen. The privacy notice records "accepted terms version and the time of acceptance" as
a processed data category. **The terms cannot be put in force before NT-02 ships**, because §14.2
would describe behaviour that does not exist; that is stated in the terms' closing section.

### NT-03 · P1 · Sub-processor and data-flow register

> *Done when:* the test fails when code calls an outbound host that the register does not list.

**MET.** `docs/legal/SUBPROCESSORS.md` lists nineteen hosts with data sent, purpose, region,
transfer mechanism and a link to each one's terms, and distinguishes `server` (the backend sends
data), `browser` (a link shown to the user) and `install` (a model download with no user data).
`tests/unit/test_subprocessor_register.py` scans `backend/`, `frontend/src` and `scripts/` for
`https?://host`, drops loopback and anything without a dot, and fails when a host is missing from
the register. It passes now and it is the check the task asks for.

The hosts it found: `api.anthropic.com`, `www.ebi.ac.uk`, `europepmc.org`, `eutils.ncbi.nlm.nih.gov`,
`www.ncbi.nlm.nih.gov`, `pubmed.ncbi.nlm.nih.gov`, `doi.org`, `aopwiki.org`, `www.aopkb.org`,
`aopwiki.cloud.vhp4safety.nl`, `www.oecd.org`, `github.com`, `platform.claude.com`, `claude.ai`,
`www.biomech.ulg.ac.be`, `www.giga.uliege.be`, `www.uliege.be`, `www.w3.org`.
**`huggingface.co` is listed although no URL literal names it**: `sentence-transformers` downloads
`all-MiniLM-L6-v2` on first use (`passage_store.py:52-58`, `statement_bank.py:138-140`), which is a
real outbound call the scanner cannot see. **`aopwiki.cloud.vhp4safety.nl` is a third-party mirror
of AOP-Wiki** called from `ingestion/aopwiki_native.py`; the owner may not have intended a dependency
on a service other than AOP-Wiki itself. That is decision D-7.
Every transfer mechanism in the register is `[COUNSEL]`. I asserted none.

### NT-04 · P1 · Licence grant for shared contributions

> *Done when:* exports of user-authored content name the licence, and the NP-04 notice links the
> clause.

**NOT MET. Behaviour.** The wording exists: Terms §8.2 (the grant, scoped to OD-25 and marked
`[COUNSEL]` because OD-25 is open), §9.4 (what running an assessment grants) and §9.5 (the interface
states at the point a statement enters the bank that the entry is shared, and links to the clause).
The proposal README names the licence of each part of an export. Making an export carry it, and
making the NP-04 notice link the clause, are changes to the export builders and to the bank panel.

### NU-01 · P2 · Biomech link

> *Done when:* `grep -rn "biomech.ulg.ac.be/news"` (excluding `node_modules` and `.git`) is empty.

**MET**, with two findings that contradict the task's premises.

The grep now returns one line, which is the plan document quoting the grep command at
`PONDER_REVISED_PLAN_2026-12-09.md:614`. Every code and asset site is fixed.

1. **There is no `PARTNER_LINKS` in `frontend/src/links.ts`.** The task says
   `PARTNER_LINKS.biomech = 'http://www.biomech.ulg.ac.be/'` is there and that the four other sites
   should be fixed to match it. `grep -rn PARTNER_LINKS frontend/src design` is empty at `c74c6b7`.
   The URL is written inline in each of the four files. I fixed the four
   (`LandingPage.tsx:45`, `landing-archive/LandingPage.full.tsx:67`, `build_mock.py:20`,
   `build_mock_aop.py:71`). Creating the single source the task assumes is a small frontend change
   and is decision D-8.
2. **The two HTML mocks cannot be regenerated from a clean checkout.** `build_mock.py` imports
   `build_donuts`, which lives in `design/coverage-donuts/` and is not on the path the script
   assumes, and both scripts then fail on `FileNotFoundError: logos/biomech-ulg.png`:
   `design/landing-mocks/logos/` is not in the repository. I ran both and they failed, so I edited
   the one URL in each generated HTML directly. The diff is one line per file. The generators and
   their outputs will disagree again the next time anyone tries.

### The three standing truths

**Port 8000.** Already corrected before I started, except in one place. `README.md:29` says
`backend on :8010`, `Makefile:5` says `--port 8010`, `start.sh:4,9,15` says 8010, and
`frontend/vite.config.ts:9` proxies to `http://127.0.0.1:8010`. The one survivor was
`scripts/timing_harness.py:12,46`, both the usage example and the `--url` default. Fixed. A grep for
`8000` over the tree now returns only `_MAX_PASSAGE_CHARS = 8000`, two token-budget test comments and
UUID fixtures containing `-8000-`.

**Windows.** `README.md:17` offered "Linux, macOS, or Windows through WSL2" and `:35` had a Windows
paragraph. Both are gone; the quick start now reads "Linux, or Windows through WSL2 (Ubuntu) with the
checkout on the Linux filesystem", which is the WSL-and-Linux-VM position without a Windows target.
macOS also went, because the owner chose Linux and WSL only and I have no evidence anyone has run it
on macOS. **If macOS removal is wrong, say so**; it is a one-word revert.

**VERSIONS.md.** The file claimed `1.0.0`, dated 2026-11-25, tagged `v1.0.0`, state "current", and
said "From v1.0.0 onward every release is tagged". The tag does not exist. The file now states that
no version has been released or tagged, that the current line is **0.3.0, untagged**, declared as
`0.3.0.dev0` and `0.3.0-dev.0`, and it says in plain words that the earlier revision recorded a
release that never happened while the work it described is real. The `## v1.0.0` section heading
becomes `## 0.3.0, in development, untagged`; "Known exclusions at v1.0.0" becomes "at 0.3.0" and now
says Ponder is all rights reserved with no licence identifier anywhere.

**The code still declares 0.2.0** in `pyproject.toml:11`, `backend/version.py`, `backend/app_info.py:11`,
`frontend/src/appInfo.ts`, `frontend/package.json:3` and `frontend/package-lock.json`. A unit test
asserts the first two agree. `VERSIONS.md` now names those six files and says the bump is not made
here. **I did not bump them**: that is release mechanics (NRL-05) and touching six files including a
lockfile is not a prose change. Decision D-4.

### Plan §3, the rewording table

| §3 row | State |
|---|---|
| TX-03 export fitness: a safety check, never an approval status | **Not reached.** The export-fitness gate is in the export path and TX-03 is folded into NA-22's gating. No user-visible string at `c74c6b7` calls it an approval; the task is to keep it that way when the gate is written. Handed over. |
| `is_canonical` is "Ponder-preferred version" | **Documented** at the model. Renaming the column and the JSON key is behaviour. |
| `accept-complete` / `validate` routes are "Checked in Ponder by X" | **Not reached.** Both are routes (`app.py:996`, `:2793`), explicitly not mine. The rule is written into Terms §2.5 so the principle is recorded. Handed over. |
| DX-07, UX-01, TX-13 | Not reached, same reason. |
| P-09, benchmark, A-05: "comparison with source" | **Partly.** The two export notes that said "for side-by-side comparison with the authored page" are gone. The benchmark strings in `pills.tsx:193` and `AopEntry.tsx:266` ("excluded from the benchmark") were left: they are true statements about which entities the benchmark covers, and renaming the benchmark itself is a behaviour and naming decision. Handed over. |
| A-08 AOP networks from public exports only | Not reached. No network-building code exists at this commit to reword. |
| H-18 OECD status displayed only as ingested | **True of the code today**, evidenced under NH-08. The test that keeps it true is handed over. |
| "AOP-Wiki page replica" and "matches AOP-Wiki KER page layout" retired | **Done**, under NA-22 and NA-26. |

---

## Decisions for the owner

**D-1. The scope of NA-26's retired phrase "AOP-Wiki page".**
  a. **Sense-based, as implemented (recommended).** Retire the claim senses; keep the twelve honest
     "has no AOP-Wiki page" statements. *Technical:* the guard test lists phrases, not the bare
     string. *Plain:* the interface still tells you when something you authored does not exist on
     the wiki, which is the sentence that stops a dead link being drawn.
  b. **Literal.** Remove the string in every sense and find new words for the absence.
     *Technical:* twelve more sites and a new vocabulary for "this entity is not on AOP-Wiki".
     *Plain:* a week of rewording to delete true sentences.

**D-2. How many LLM providers the current-facing documents may name.**
  The binding list in my brief says Anthropic is the only provider until after the first release.
  NA-29 in the plan says the owner decided on three providers with identical prompts, and its
  *Done when* asks that no file name a provider as "the" provider.
  a. **Name Anthropic as the only adapter, mark Gemini and OpenAI as planned (recommended).**
     *Technical:* `test_provider_claims.py` enforces it and fails when an adapter is registered
     without a documentation update. *Plain:* the documents say what runs today and what is coming.
  b. **Provider-neutral prose now.** *Technical:* the help page stops naming Anthropic before any
     second adapter exists. *Plain:* vaguer text, and a reader who wants to know what their data
     reaches has to look it up.
  The help page is the only place where the two readings differ in practice.

**D-3. The group-C headers shift line numbers that the current plan cites.**
  Nineteen dated files gained one line each, so every citation into them moves by one, for example
  `HANDBOOK_ALIGNMENT.md:1027-1030` is now `1028-1031`, and the HB-13 *Done when* points at it.
  a. **Accept the shift and note it once in the plan (recommended).** *Technical:* uniform +1, no
     other file is affected. *Plain:* one sentence in the plan saves nineteen headers.
  b. **Put the headers at the end of each file.** *Technical:* no shift; the warning is where nobody
     looks. *Plain:* a reader who opens the file still starts reading an obsolete claim.
  c. **Skip the `docs/audit/2026-12-02/` set.** *Technical:* NA-29's third clause then fails for
     thirteen files. *Plain:* the audit set is exactly the set that needs the warning most.

**D-4. The code declares 0.2.0; `VERSIONS.md` now says 0.3.0, untagged.**
  a. **Bump the six declarations to `0.3.0.dev0` / `0.3.0-dev.0` under NRL-05 (recommended).**
     *Technical:* six files including `package-lock.json`, with a unit test already asserting two of
     them agree. *Plain:* the About panel stops showing a version that is two steps out of date.
  b. **Leave them until the first release.** *Technical:* `VERSIONS.md` and the running app disagree
     until then. *Plain:* anyone reporting a bug quotes the wrong version.

**D-5. The export menu now says "Submission proposal" while the URL still says `aopwiki.zip`.**
  a. **Accept the gap until NA-22's route rename lands (recommended).** *Technical:* labels and
     routes converge in one pull request. *Plain:* the download is named oddly for a short while.
  b. **Hold the label change until the routes are renamed.** *Technical:* the word "replica" stays
     in the interface meanwhile, and the guard test cannot be added yet. *Plain:* the interface keeps
     saying something untrue for longer.

**D-6. The Terms of Service cannot be published. Four of the twenty-one `[COUNSEL]` items block it.**
  The operating entity (OD-24), the licence for shared contributions (OD-25), the governing law, and
  the limitation of liability. Two more make clauses incomplete: `CITATION.cff` does not exist
  (NF-01), and acceptance is not recorded by the software (NT-02).
  a. **Settle OD-24 and OD-25, then send all three documents to counsel together (recommended).**
     *Technical:* the register and the privacy notice depend on the same entity; splitting them
     costs a second review. *Plain:* one legal review instead of two.
  b. **Send the drafts to counsel now with the entity blank.** *Technical:* governing law, liability
     and the supervisory authority cannot be answered without it. *Plain:* counsel will ask first.

**D-7. The register names a third-party AOP-Wiki mirror.**
  `backend/ingestion/aopwiki_native.py` calls `aopwiki.cloud.vhp4safety.nl` as well as
  `aopwiki.org`.
  a. **Keep it and disclose it (recommended as the interim position).** *Technical:* it is in the
     register with its own terms line marked `[COUNSEL]`. *Plain:* users are told where their
     queries go.
  b. **Remove the dependency.** *Technical:* NA-19 consolidates on one adapter anyway, and the
     mirror would be dropped there. *Plain:* one fewer organisation sees what you look up.
  This is a data-flow disclosure question, so it needs an answer before the terms are published, not
  before NA-19 lands.

**D-8. NU-01 assumes infrastructure that does not exist.**
  There is no `PARTNER_LINKS` in `links.ts`, and the two HTML mocks cannot be regenerated because
  `design/landing-mocks/logos/` is not in the repository and `build_donuts.py` sits in a sibling
  directory.
  a. **Accept the direct edits and create `PARTNER_LINKS` in a frontend task (recommended).**
     *Technical:* one exported constant and four call sites; the mocks stop mattering once the
     landing page is the source. *Plain:* the partner links get one place to be wrong in, instead of
     five.
  b. **Commit the logo assets and fix the generators.** *Technical:* binary assets in the repository
     for files the application does not use. *Plain:* keeping a design prototype runnable has a cost
     every time it is touched.

**D-9. macOS was removed from the README's supported platforms.**
  a. **Keep it removed (recommended).** *Technical:* the owner's target is Linux and WSL; nothing in
     the suite or CI exercises macOS. *Plain:* the README should not promise a platform nobody tests.
  b. **Restore it.** *Technical:* one word. *Plain:* only if someone actually runs it there.

**D-10. Prose guards as unit tests.**
  Three new test files assert things about wording rather than about behaviour.
  a. **Keep them in the unit suite (recommended).** *Technical:* +15 tests, 0.36 s, and the retired
     phrases cannot return unnoticed. *Plain:* the withdrawal stays withdrawn without anyone
     remembering it.
  b. **Move them behind a marker.** *Technical:* they stop running by default, which is most of
     their value. *Plain:* they become documentation that nobody checks.

**D-11. One test assertion was rewritten to match new prose.**
  `tests/unit/test_aop_layer.py:362` pinned "no rating policy for indirect linkage", and two frontend
  tests pinned the same phrase. All three now pin "non-adjacent in this AOP".
  a. **Accept (recommended).** *Technical:* the tests check that the note travels to the report and
     the HTML page, which they still do; only the phrase they look for moved. *Plain:* the test still
     asks the question it was written to ask.
  b. **Review each one before merging.** *Technical:* three assertions, three lines. *Plain:* this is
     the change that hides a regression when it is done without looking, so it is reasonable to look.

---

## Handed to other phases

| Item | Who | What |
|---|---|---|
| NA-22 routes | aop-wiki-specialist | Rename to `proposal.zip` / `proposal.html` with aliases; `app.py:1275,1287`, `aop_routes.py:362`, `policy.py:84-85`, `aop_policy.py:51` |
| NA-22 bundle | aop-wiki-specialist | Add the README to every ZIP; text drafted at `docs/exports/PROPOSAL_README_TEMPLATE.md` |
| NA-22 XML | aop-wiki-specialist, data-steward | `status="proposal"` and a per-field origin map in `_build_vendor_specific`; leave `authors`, `point-of-contact`, `wiki-license` empty |
| NA-22 template | frontend-ux, aop-wiki-specialist | Neutral template, no AOP-Wiki logo or navbar, "Proposal for human submission" banner |
| NA-26 field rename | data-steward | `is_canonical` → a name that says "Ponder-preferred version", in `db.py:37,992`, `evaluation.py:921`, `app.py:601` |
| NA-29 group B | llm-agent-engineer | Delete `_MODEL_DEFAULT`; per-provider budget tables; `log_gemini_*` → `log_llm_*`; replace the conftest provider force with per-provider parametrisation |
| NH-01 ratings test | aop-wiki-specialist | A test that the same KER rates identically whether adjacent or non-adjacent |
| NH-07 | aop-wiki-specialist | Export licence fields, the change list, the 12-month election |
| NH-08 | aop-wiki-specialist | The read-only test over routes and model methods |
| NT-02 | security-reviewer, fastapi-reviewer | `users.tos_version`, `tos_accepted_at`, the accept-screen gate, the audit event |
| NT-04 exports | data-steward | Exports naming the licence; the NP-04 notice linking the clause |
| §3: `accept-complete` / `validate` | aop-wiki-specialist | "Checked in Ponder by X" |
| D-8 | frontend-ux | `PARTNER_LINKS` as the single source for the three partner URLs |

---

## Proposed fixes, not applied

Two diffs. The first is mine under the file-ownership split. The second touches
`backend/api/app.py`, which my brief reserves, and is presented separately.

### Diff 1 of 2: files I own

```diff
diff --git a/.env.example b/.env.example
index df9f8f6..4a3d80a 100644
--- a/.env.example
+++ b/.env.example
@@ -1,15 +1,24 @@
-LLM_PROVIDER=gemini               # gemini | anthropic
-GEMINI_API_KEY=AIza...            # required when LLM_PROVIDER=gemini
-GEMINI_MODEL=gemini-2.5-flash
-ANTHROPIC_API_KEY=sk-ant-...      # required when LLM_PROVIDER=anthropic
+# Ponder environment. Copy to .env and fill in. Never commit .env.
+
+# ── LLM provider ─────────────────────────────────────────────────────────────
+# Anthropic is the only provider with an adapter in this version, so it is the
+# only accepted value. Google Gemini and OpenAI adapters are planned for after
+# the first release (the NL- tasks of the revised plan); their keys are not read
+# by this version and are deliberately not listed here.
+LLM_PROVIDER=anthropic            # anthropic
+ANTHROPIC_API_KEY=sk-ant-...      # required
 ANTHROPIC_MODEL=claude-sonnet-5-5
 # ANTHROPIC_EFFORT=                # low|medium|high|xhigh|max (unset = model default;
 #                                  # low/medium cut latency+cost on the gather loop)
 # ANTHROPIC_MAX_TOKENS=16384       # floor for max_tokens (thinking counts toward it)
 # ENABLE_FULL_PAPER_EXTRACTION=true  # read each paper in full before the gather loop
+
+# ── Literature and reference data ────────────────────────────────────────────
 NCBI_API_KEY=                     # optional, raises Europe PMC rate limit
 AOP_WIKI_API_BASE=https://aopwiki.org/aops.xml
 EPMC_API_BASE=https://www.ebi.ac.uk/europepmc/webservices/rest
+
+# ── Local storage ────────────────────────────────────────────────────────────
 DB_PATH=data/causality.duckdb
 CACHE_DIR=data/cache
 AOPWIKI_DUMP_PATH=data/aop-wiki-snapshot.xml
diff --git a/CHANGELOG.md b/CHANGELOG.md
index fe228c7..e920d2a 100644
--- a/CHANGELOG.md
+++ b/CHANGELOG.md
@@ -1,5 +1,28 @@
 # Changelog
 
+> Entries in this file are dated records and are never rewritten. Those that name Google
+> Gemini were written when Ponder ran on Google Gemini only; see the revised plan for the
+> current provider set.
+
+## Unreleased
+
+### Changed
+- **Withdrew statements that the system does not support** (revised plan, Phase 4). Exports
+  are presented as submission proposals and the word "replica" is gone from the interface
+  and from export prose (NA-22). The report topic order is described as Ponder's own
+  Handbook-ordered sequence, no longer as a reproduction of an AOP-Wiki page layout
+  (NA-26). `is_canonical` is documented as the Ponder-preferred version of an assessment,
+  a local preference and not an authoritative one. Non-adjacency is described as a fact
+  about where a relationship sits in a pathway, and a non-adjacent relationship is no
+  longer described as unrated or as weaker by construction (NH-01). Comments, docstrings
+  and current-facing documents name the LLM provider that actually runs, and the dated
+  records carry a header saying they were written in the Gemini period (NA-29). The
+  version log no longer claims a 1.0.0 release that was never tagged.
+
+### Added
+- Draft Terms of Service, privacy notice and sub-processor register under `docs/legal/`
+  (NT-01, NT-03, NT-04). Drafts, not in force, pending counsel review.
+
 ## Statement bank — reusable, validation-tagged evidence source
 
 A cross-evaluation **statement bank** (`statement_bank` table in PonderDB) that also feeds new
diff --git a/README.md b/README.md
index c202297..a15d710 100644
--- a/README.md
+++ b/README.md
@@ -14,8 +14,8 @@ open-access literature.
 
 ## Quick start
 
-Linux, macOS, or Windows through WSL2 (Ubuntu). Requires Python 3.12, Node 20+ and
-[`uv`](https://docs.astral.sh/uv/).
+Linux, or Windows through WSL2 (Ubuntu) with the checkout on the Linux filesystem.
+Requires Python 3.12, Node 20+ and [`uv`](https://docs.astral.sh/uv/).
 
 ```bash
 uv venv --python 3.12 .venv
@@ -32,11 +32,8 @@ set -a; . ./.env; set +a      # the backend does not read .env by itself yet
 Open http://localhost:5173. On the first start, a seed administrator is created from
 `PONDER_ADMIN_EMAIL` and `PONDER_ADMIN_PASSWORD` in `.env`.
 
-**Windows:** run the commands inside WSL2, with the checkout on the Linux filesystem (for
-example `~/ponder`), not under `/mnt/c`.
-
-**LLM providers:** Anthropic today. Google Gemini and OpenAI support is planned (NL- tasks
-in the plan).
+**LLM provider:** Anthropic Claude is the only provider this version runs. Google Gemini
+and OpenAI adapters are planned for after the first release (the NL- tasks in the plan).
 
 ## Repository layout
 
@@ -52,5 +49,13 @@ design/     design prototypes and brand assets (not used by the app)
 
 ## Licence and citation
 
-No licence has been chosen yet, so all rights are reserved until a `LICENSE` file is added.
-Content derived from AOP-Wiki is CC BY-SA 4.0 and must be attributed to AOP-Wiki.
+Ponder is all rights reserved. No `LICENSE` file is committed and no licence identifier is
+set anywhere in the repository. Content derived from AOP-Wiki is CC BY-SA 4.0 and must be
+attributed to AOP-Wiki.
+
+## Terms of use
+
+Draft Terms of Service, a privacy notice and a sub-processor register are in
+[`docs/legal/`](docs/legal/). **They are drafts, they are not in force, and no lawyer has
+read them.** They must be reviewed by counsel and accepted at sign-up before any person
+other than the owner can reach an instance.
diff --git a/VERSIONS.md b/VERSIONS.md
index c107200..f99269f 100644
--- a/VERSIONS.md
+++ b/VERSIONS.md
@@ -7,17 +7,28 @@ fixed, and how to find it in git. The narrative detail of each change lives in
 
 Versioning is semantic (`MAJOR.MINOR.PATCH`). A version is fixed by an annotated git
 tag `vMAJOR.MINOR.PATCH`; the tag, not a date or a branch name, is the identifier.
+**No version of Ponder has been released or tagged.** Every row below records a point
+in the development history.
 
 | Version | Date | Git tag | State | One-line summary |
 |---|---|---|---|---|
-| **1.0.0** | 2026-11-25 | `v1.0.0` | current | First fixed release: multi-user platform, Anthropic pipeline with named agent profiles, non-mutating review passes, citation and span integrity, run provenance, test suite and CI, and the interface converted to the landing palette. |
+| **0.3.0** | in development | *untagged* | current | Pre-release line: multi-user platform, Anthropic pipeline with named agent profiles, non-mutating review passes, citation and span integrity, run provenance, test suite and CI, and the interface converted to the landing palette. Declared as `0.3.0.dev0` (Python) and `0.3.0-dev.0` (npm). |
 | 0.2.0 | 2026-06-13 | *untagged* | superseded | Ponder/PonderDB naming, section-complete full-paper extraction, indexed abstracts, provider choice, raised retrieval caps, PRISMA and grounding funnel in-app. |
 | *prototype* | 2026-06-11 | `prototype` | historical | Marker on the early working system (commit `6f3a704`); no version string of its own. |
 | *initial* | 2026-06-09 | *untagged* | historical | First commit (`cd0efb1`), the original 11-phase assessment system. |
 
-Versions 0.2.0 and earlier were never tagged, so they cannot be checked out by version;
-the rows above record where they sit in history. From v1.0.0 onward every release is
-tagged.
+No row carries a release tag. `prototype` is a marker on a commit, not a version tag.
+Tagging begins at the first release, which has not happened.
+
+An earlier revision of this file recorded a `1.0.0` released on 2026-11-25 and tagged
+`v1.0.0`. **That tag was never created and that release never happened.** The work it
+described is real and is listed below under 0.3.0; the version number and the release
+date were not. The number is 0.3.0 because the first release is still ahead.
+
+The code currently declares `0.2.0` in `pyproject.toml`, `backend/version.py`,
+`backend/app_info.py`, `frontend/src/appInfo.ts`, `frontend/package.json` and
+`frontend/package-lock.json`. Bringing those six to `0.3.0.dev0` / `0.3.0-dev.0` is a
+release-mechanics change and is not made here.
 
 The `CHANGELOG.md` sections headed *v2* and *v3* are development iterations of the
 pre-0.2.0 period, not released versions. They are kept for the record and do not
@@ -25,14 +36,13 @@ correspond to tags.
 
 ---
 
-## v1.0.0 — 2026-11-25
+## 0.3.0, in development, untagged
 
-The release point for the work carried out between 2026-07-03 (`ba415d1`, the last
-commit of the 0.2.x line) and 2026-11-25. It is a major version because the
-installation model changed: Ponder went from a single-operator local tool to a
-multi-user application with accounts, per-user credentials and route-level
-authorisation, and the assessment pipeline gained review and provenance stages that
-alter what a run produces.
+The work carried out between 2026-07-03 (`ba415d1`, the last commit of the 0.2.x line)
+and 2026-11-25. The installation model changed: Ponder went from a single-operator
+local tool to a multi-user application with accounts, per-user credentials and
+route-level authorisation, and the assessment pipeline gained review and provenance
+stages that alter what a run produces.
 
 ### Platform and multi-user
 - **Accounts, sessions and projects** (`backend/store/accounts.py`), kept apart from the
@@ -131,13 +141,13 @@ alter what a run produces.
   `backend/version.py`.
 - **Continuous integration** (`.github/workflows/ci.yml`).
 - **Line-ending normalisation** (`.gitattributes`): text stored as LF, binary assets never
-  normalised. The v1.0.0 commit is where that normalisation takes effect.
+  normalised. The 2026-11-25 commit is where that normalisation takes effect.
 - Local run archives (`test_runs/`) and editor state are excluded from version control.
 
-### Known exclusions at v1.0.0
-- No licence, copyright line or rights notice, pending the institutional rights decision.
+### Known exclusions at 0.3.0
+- No licence file. Ponder is all rights reserved; no licence identifier is set anywhere.
 - API keys are stored unencrypted at rest (roadmap item P-10, deliberately deferred).
-- The release is local only: the tag has not been pushed to `origin`.
+- Nothing is tagged or released; there is no `v0.3.0` to check out.
 
 ---
 
diff --git a/backend/agent/aop_orchestrator.py b/backend/agent/aop_orchestrator.py
index 3bc4573..6d148c0 100644
--- a/backend/agent/aop_orchestrator.py
+++ b/backend/agent/aop_orchestrator.py
@@ -57,23 +57,23 @@ log = logging.getLogger(__name__)
 
 # ── roadmap A-11: how a non-adjacent relationship is handled ──────────────────
 
-#: An OPEN OWNER DECISION, recorded in ``docs/DECISIONS.md`` and awaiting the
-#: owner. A non-adjacent relationship's empirical support is indirect by
-#: construction — one or more key events sit between its endpoints — and no
-#: rating policy for indirect linkage has been adopted. The safe default is to
-#: assess the relationship exactly as any other and to MARK it, carrying the
-#: caveat into every surface that renders it, rather than to silently rate it
-#: under a rubric written for adjacent steps or to refuse to assess it at all.
+#: Non-adjacency is a topology fact: one or more key events sit between the two
+#: endpoints of the relationship in this AOP. It says where the relationship sits
+#: in the pathway and nothing about how strong its evidence is, so the same KER
+#: is rated identically whether it is adjacent in one AOP and non-adjacent in
+#: another (Handbook p.25 ll.954-987, p.40 ll.1601-1609). The relationship is
+#: assessed exactly as any other and MARKED, with the note carried into every
+#: surface that renders it. The "skip" policy exists only so an operator can
+#: leave the non-adjacent links of a pathway unassessed.
 NON_ADJACENT_POLICIES: tuple[str, ...] = ("assess_with_caveat", "skip")
 DEFAULT_NON_ADJACENT_POLICY = "assess_with_caveat"
 
 NON_ADJACENT_CAVEAT = (
     "This relationship is non-adjacent in this AOP: one or more key events lie "
-    "between its two endpoints, so its empirical support is indirect by "
-    "construction. Ponder has adopted no rating policy for indirect linkage "
-    "(roadmap A-11 is an open decision awaiting the project owner), so the "
-    "ratings below were produced by the same rubric used for an adjacent "
-    "relationship and should be read with that in mind."
+    "between its two endpoints. Non-adjacency is a fact about where the "
+    "relationship sits in this pathway, not a statement about the strength of "
+    "its evidence. It is assessed and rated under the same rubric as any other "
+    "relationship, and its ratings are read the same way."
 )
 
 
diff --git a/backend/api/settings_mgr.py b/backend/api/settings_mgr.py
index 90139d1..1e0301c 100644
--- a/backend/api/settings_mgr.py
+++ b/backend/api/settings_mgr.py
@@ -60,7 +60,7 @@ RECOMMENDED_CAPS: dict[str, int] = {
     # Merging after a bank-blind extraction makes the budget what it reads as: how
     # much prior evidence is carried forward beside this run's own.
     "MAX_BANK_REUSE": 40,
-    # Max concurrent Gemini calls admitted by the process-global token-aware
+    # Max concurrent LLM calls admitted by the process-global token-aware
     # limiter (backend/llm_concurrency.py). The limiter also meters input tokens,
     # output tokens and request count per minute across processes; see that module.
     "LLM_MAX_CONCURRENT": 8,
diff --git a/backend/assessment/aop_topics.py b/backend/assessment/aop_topics.py
index 664f560..94f664a 100644
--- a/backend/assessment/aop_topics.py
+++ b/backend/assessment/aop_topics.py
@@ -17,8 +17,8 @@ Handbook facts rather than by symmetry with the KER side:
    error this registry exists to prevent.
 
 Every key below either names a §4 subsection or is explicitly flagged
-``non_handbook`` (the two structural topics, which reproduce AOP-Wiki page
-furniture rather than Handbook content). ``xsd_target`` names the
+``non_handbook`` (the two structural topics, which carry structural fields read
+from the pinned AOP-Wiki snapshot rather than Handbook content). ``xsd_target`` names the
 ``aop/overall-assessment`` child the topic produces, so a test can assert that
 every prose child of that element has a producing topic.
 """
@@ -30,7 +30,7 @@ from enum import Enum
 
 
 class AopTopicKind(str, Enum):
-    STRUCTURAL = "structural"   # AOP-Wiki page structure, no model call
+    STRUCTURAL = "structural"   # structural fields from the snapshot, no model call
     PROSE = "prose"             # reasoned narrative over the child KER records
     SYNTHESIS = "synthesis"     # integrates several topics or every KER
     RATED = "rated"             # produces a ConfidenceLevel
@@ -47,7 +47,7 @@ class AopTopic:
     #: The ``aop/overall-assessment`` child this topic fills, or "" when the
     #: topic lands somewhere else in the AOP XML.
     xsd_target: str = ""
-    #: True when the topic reproduces AOP-Wiki page structure rather than a
+    #: True when the topic carries structural snapshot fields rather than a
     #: Handbook section. Flagged rather than silently filed under a section.
     non_handbook: bool = False
     notes: str = ""
@@ -75,7 +75,7 @@ _AOP_TOPICS: tuple[AopTopic, ...] = (
         rated=False,
         prompt_id="",
         non_handbook=True,
-        notes=("AOP-Wiki page structure: title, status, the MIE/KE/AO list with "
+        notes=("Structural fields from the snapshot: title, status, the MIE/KE/AO list with "
                "each event's biological level and where that level came from, and "
                "the ordered relationships with their adjacency. No model call."),
     ),
@@ -165,7 +165,7 @@ _AOP_TOPICS: tuple[AopTopic, ...] = (
         rated=False,
         prompt_id="",
         non_handbook=True,
-        notes="AOP-Wiki page structure: the declared prototypical stressors.",
+        notes="Structural field from the snapshot: the declared prototypical stressors.",
     ),
 )
 
diff --git a/backend/assessment/assessor.py b/backend/assessment/assessor.py
index d88a3af..4cb776b 100644
--- a/backend/assessment/assessor.py
+++ b/backend/assessment/assessor.py
@@ -1,5 +1,5 @@
 """
-KER assessor: orchestrates a Gemini function-calling loop to gather grounded
+KER assessor: orchestrates an LLM tool-calling loop to gather grounded
 statements (supporting AND counter-evidence) for the three tailored-BH
 considerations, then hands off to verdict_engine.derive_ratings for the
 qualitative verdict. No numeric scoring; no original Bradford Hill phase.
@@ -279,7 +279,7 @@ def topic_date_window(topic_key: str, default_years: int | None = 15) -> int | N
 
 class KERAssessor:
     """
-    Drives a Gemini function-calling loop to:
+    Drives an LLM tool-calling loop to:
     1. Retrieve supporting + counter passages per tailored-BH consideration.
     2. Ground every claim in a verified verbatim span.
     3. Hand off to verdict_engine.derive_ratings for the qualitative verdict.
@@ -1461,7 +1461,7 @@ class KERAssessor:
     ) -> None:
         """Parallel evidence gather: split the full-text corpus into ``n_shards``
         by ranked pmcid (whole papers, round-robin), run an independent gather agent
-        per shard concurrently (each gated by the global Gemini limiter), then merge
+        per shard concurrently (each gated by the global LLM limiter), then merge
         the accepted statements deterministically with dedup. Grounding counters are
         summed onto ``self`` for PRISMA. Reference semantics: the merged accepted set
         is a superset-or-equal of any single shard's; it approximates the single-agent
diff --git a/backend/assessment/ker_page_order.py b/backend/assessment/ker_page_order.py
index 83cf1ff..b3b2d11 100644
--- a/backend/assessment/ker_page_order.py
+++ b/backend/assessment/ker_page_order.py
@@ -1,11 +1,14 @@
 """
-Canonical KER-page topic order aligned to AOP-Wiki layout (OECD Handbook §3).
+Ponder's KER report topic order, following the OECD Handbook §3 section sequence.
 This is the single source of truth; all renderers import from here.
+
+The order is Ponder's own. It is not a reproduction of any AOP-Wiki page layout,
+and a report rendered in this order is a Ponder document, not a wiki page.
 """
 
-# Canonical order: matches AOP-Wiki KER page layout
+# Report order, Handbook §3 section sequence
 # Items 1-3 are rendered as special header sections (KER title + upstream/downstream events)
-# Items 4-14 are the standard topic results in KER-page order
+# Items 4-14 are the standard topic results in report order
 KER_PAGE_ORDER = [
     "aops_referencing",
     "taxonomic_applicability",
diff --git a/backend/assessment/study_extractor.py b/backend/assessment/study_extractor.py
index 214fe7b..f04fe0b 100644
--- a/backend/assessment/study_extractor.py
+++ b/backend/assessment/study_extractor.py
@@ -2,7 +2,7 @@
 Per-species StudyEvidenceRecord extraction for empirical_support (design §3, §5.2).
 
 Empirical support is about CONCORDANCE between the two KEs, which is relational and
-cannot be expressed by a single GroundedStatement. Gemini extracts per-species
+cannot be expressed by a single GroundedStatement. The LLM extracts per-species
 study records in which the upstream and downstream measurements (dose / time /
 incidence) sit side by side. Each numeric field is grounded by its OWN verbatim
 span verified against the passage store — a field whose span cannot be verified is
@@ -10,7 +10,7 @@ dropped (the same no-quote-without-span invariant). Table/figure-caption units
 (emitted by the JATS chunker) carry most of the BMD/dose/incidence numbers.
 
 This module performs extraction + grounding only; the concordance reasoning is the
-Gemini verdict step (prompts.build_empirical_support_prompt, §5.2).
+LLM verdict step (prompts.build_empirical_support_prompt, §5.2).
 """
 
 from __future__ import annotations
diff --git a/backend/assessment/topic_engine.py b/backend/assessment/topic_engine.py
index 25cf94d..2c26c44 100644
--- a/backend/assessment/topic_engine.py
+++ b/backend/assessment/topic_engine.py
@@ -45,7 +45,7 @@ from .ker_page_order import TOPIC_LABELS
 log = logging.getLogger(__name__)
 
 _MODEL_DEFAULT = "gemini-2.5-flash"
-# Model for this run — set by run_topics() from the configured GEMINI_MODEL so
+# Model for this run — set by run_topics() from the configured model setting so
 # every per-topic LLM call uses the model the user chose (not a hardcoded default).
 _ACTIVE_MODEL: str | None = None
 
@@ -130,8 +130,8 @@ def run_topics(
         return False
 
     # Applicability axes first (DOA depends on them). These three LLM calls are
-    # independent, so they run concurrently (Phase-2) — gated by the global Gemini
-    # limiter inside each generate_content. Results are assigned in canonical order
+    # independent, so they run concurrently (Phase-2) — gated by the global LLM
+    # limiter inside each generate_content. Results are assigned in a fixed order
     # so record.topic_results is identical to the serial walk.
     _do_descriptive = phase in ("all", "descriptive")
     _do_synthesis = phase in ("all", "synthesis")
@@ -1039,7 +1039,8 @@ def _evidence_strategy_topic(
                  if s.origin == "bank" and s.reused_from_evaluation_id}),
         ),
         "- Tools: Europe PMC REST search + fullTextXML, JATS chunker, hybrid "
-        "BM25+embedding retrieval, Gemini grounded-statement extraction.",
+        "BM25+embedding retrieval, LLM grounded-statement extraction (the provider "
+        "and model that ran are recorded with the run).",
     ]
     # Declare the KER-as-module scoping decision explicitly. The query builder is
     # instructed to discard AOP-specific organ/tissue/species/life-stage scoping, so
diff --git a/backend/assessment/topics.py b/backend/assessment/topics.py
index f044371..0defad1 100644
--- a/backend/assessment/topics.py
+++ b/backend/assessment/topics.py
@@ -7,7 +7,7 @@ the *selected* topics, synthesis topics auto-include their ``depends_on``, and
 the report renders topics in registry (KER-page) order.
 
 Nothing here counts evidence or assigns a number. ``rated`` topics produce a
-qualitative ``ConfidenceLevel`` by Gemini reasoning; ``prose``/``applicability``
+qualitative ``ConfidenceLevel`` by LLM reasoning; ``prose``/``applicability``
 topics produce narrative/table output; ``structural`` topics are fetched from
 AOP-Wiki; ``synthesis`` topics roll up other topics.
 
diff --git a/backend/assessment/verdict_engine.py b/backend/assessment/verdict_engine.py
index fca807d..8a238bf 100644
--- a/backend/assessment/verdict_engine.py
+++ b/backend/assessment/verdict_engine.py
@@ -1588,7 +1588,7 @@ def _active_override(record: EvaluationRecord, axis_key: str):
 
 
 def _as_text(value: Any) -> str | None:
-    """Coerce an LLM field that should be prose into a string. Gemini sometimes
+    """Coerce an LLM field that should be prose into a string. A model sometimes
     returns a JSON array or object for a free-text field; join those into one
     string rather than letting a list reach a ``str``-typed pydantic field.
     """
diff --git a/backend/models/aop.py b/backend/models/aop.py
index 9f23000..8b54032 100644
--- a/backend/models/aop.py
+++ b/backend/models/aop.py
@@ -291,9 +291,9 @@ class AopKerLink(BaseModel):
     ratings: dict[str, str] = Field(default_factory=dict)
     #: Why the link failed, when it did. A failed KER is reported, never hidden.
     error: str = ""
-    #: Set on a non-adjacent link. No rating policy for indirect linkage has been
-    #: adopted (roadmap A-11 is an open owner decision), so the caveat travels
-    #: with the link into every surface that renders it.
+    #: Set on a non-adjacent link. Non-adjacency is a topology fact about this
+    #: pathway, not a weaker-evidence fact, so the note travels with the link
+    #: into every surface that renders it and the ratings are unaffected.
     caveat: str = ""
 
     def is_assessed(self) -> bool:
diff --git a/backend/models/evaluation.py b/backend/models/evaluation.py
index 1535177..5505975 100644
--- a/backend/models/evaluation.py
+++ b/backend/models/evaluation.py
@@ -864,7 +864,7 @@ class RunCompleteness(BaseModel):
     """How much of what this run queued it actually read.
 
     ``partial`` is a product state, not a diagnostic: a partial run renders in the
-    UI and may export a report, but never an AOP-Wiki page. The threshold is
+    UI and may export a report, but never a submission proposal. The threshold is
     configurable and defended in the methods section, not hard-coded in a helper.
     """
     queued: int = 0                  # papers put on the fetch queue
@@ -918,6 +918,10 @@ class EvaluationRecord(BaseModel):
     ker_id: str
     version: int
     aop_wiki_snapshot_version: str
+    #: The Ponder-preferred version of this assessment: the one Ponder shows and
+    #: exports by default when several versions exist. It is a local preference
+    #: inside this installation. It is not an authoritative, endorsed or
+    #: canonical version of anything, and it says nothing about AOP-Wiki.
     is_canonical: bool = False
     ker_structure: KERStructure
     upstream_ke: KeyEventStructure
diff --git a/backend/retrieval/fulltext.py b/backend/retrieval/fulltext.py
index f05ec43..7e9ff01 100644
--- a/backend/retrieval/fulltext.py
+++ b/backend/retrieval/fulltext.py
@@ -3,7 +3,7 @@ Concurrent full-text fetch for the assessment Step-2 loop.
 
 Fetches JATS full texts for a relevance-ranked candidate pool in bounded concurrent
 waves (``asyncio`` + a semaphore; the per-call EPMC fetch is sync/blocking, run via
-``asyncio.to_thread``). This is NOT a Gemini call, so the Item-0 token limiter does
+``asyncio.to_thread``). This is NOT an LLM call, so the Item-0 token limiter does
 not apply.
 
 Semantics are byte-for-byte those of the former serial walk: fetch down the ranked
diff --git a/backend/synthesis/report.py b/backend/synthesis/report.py
index 31533af..edbe292 100644
--- a/backend/synthesis/report.py
+++ b/backend/synthesis/report.py
@@ -10,7 +10,7 @@ from backend.models import EvaluationRecord
 from backend.app_info import APP_NAME, APP_VERSIONED, GITHUB_URL
 from backend.assessment.ker_page_order import KER_PAGE_ORDER, TOPIC_LABELS, event_url, aop_url
 
-# Use canonical order from ker_page_order module
+# Use the report topic order from the ker_page_order module
 _KER_PAGE_ORDER = KER_PAGE_ORDER
 _TOPIC_LABELS = TOPIC_LABELS
 _NO_EVIDENCE_NOTE = "*No evidence found in the retrieved Open Access literature.*"
@@ -328,7 +328,7 @@ def _completeness_lines(record: EvaluationRecord) -> list[str]:
             out.append(
                 "**This assessment is PARTIAL.** More than "
                 f"{comp.threshold_fraction:.0%} of the papers it queued were not read, so it "
-                "is reported here but is not eligible for export as an AOP-Wiki page. The "
+                "is reported here but is not eligible for export as a submission proposal. The "
                 "ratings below were derived from the statements that were grounded; they are "
                 "not a judgement about the papers listed as unread."
             )
diff --git a/design/landing-mocks/build_mock.py b/design/landing-mocks/build_mock.py
index cd99d77..6af8e5f 100644
--- a/design/landing-mocks/build_mock.py
+++ b/design/landing-mocks/build_mock.py
@@ -17,7 +17,7 @@ CONTACT, GITHUB = 'lcladeira@uliege.be', 'https://github.com/luiz-ladeira/BH_age
 
 LOGOS = [
     ('logos/biomech-ulg.png', 'biomech — University of Liège Research Unit',
-     'http://www.biomech.ulg.ac.be/news/', 76),
+     'http://www.biomech.ulg.ac.be/', 76),
     ('logos/giga.png', 'GIGA Institute, University of Liège',
      'https://www.giga.uliege.be/cms/c_4113263/fr/giga', 74),
     ('logos/uliege.png', 'University of Liège',
diff --git a/design/landing-mocks/build_mock_aop.py b/design/landing-mocks/build_mock_aop.py
index d7b6cea..6d72b7d 100644
--- a/design/landing-mocks/build_mock_aop.py
+++ b/design/landing-mocks/build_mock_aop.py
@@ -68,7 +68,7 @@ STEPS = [
 ]
 LOGOS = [
     ('logos/biomech-ulg.png', 'biomech — University of Liège Research Unit',
-     'http://www.biomech.ulg.ac.be/news/', 76),
+     'http://www.biomech.ulg.ac.be/', 76),
     ('logos/giga.png', 'GIGA Institute, University of Liège',
      'https://www.giga.uliege.be/cms/c_4113263/fr/giga', 74),
     ('logos/uliege.png', 'University of Liège',
diff --git a/design/landing-mocks/ponder_landing_mock.html b/design/landing-mocks/ponder_landing_mock.html
# [one line changed, elided here: the generated mock is a single long line
#  carrying base64 image data. The change is
#  href="http://www.biomech.ulg.ac.be/news/" -> href="http://www.biomech.ulg.ac.be/"
#  Apply from diff_1_doc_updater.patch, which carries the full hunk.]
diff --git a/design/landing-mocks/ponder_landing_mock_aop.html b/design/landing-mocks/ponder_landing_mock_aop.html
# [one line changed, elided here: the generated mock is a single long line
#  carrying base64 image data. The change is
#  href="http://www.biomech.ulg.ac.be/news/" -> href="http://www.biomech.ulg.ac.be/"
#  Apply from diff_1_doc_updater.patch, which carries the full hunk.]
diff --git a/docs/ARCHITECTURE.md b/docs/ARCHITECTURE.md
index 97525f7..aa9a76c 100644
--- a/docs/ARCHITECTURE.md
+++ b/docs/ARCHITECTURE.md
@@ -24,7 +24,7 @@ graph TB
     subgraph External["🌐 External Services"]
         AOP["AOP-Wiki<br/>(KE/KER Data)"]
         EPMC["Europe PMC<br/>(Article Search)"]
-        Gemini["Google Gemini<br/>(AI Assessment)"]
+        LLM["LLM provider<br/>(Anthropic now; Google / OpenAI planned)"]
         NCBI["NCBI API<br/>(Metadata)"]
     end
 
@@ -52,7 +52,7 @@ graph TB
     Assessment -->|retrieve| Retrieval
     Retrieval -->|query| EPMC
     Retrieval -->|fetch full-text| EPMC
-    Assessment -->|grade evidence| Gemini
+    Assessment -->|grade evidence| LLM
 
     %% Data persistence
     Assessment -->|store results| DB
@@ -86,12 +86,12 @@ sequenceDiagram
     participant Frontend
     participant Backend as Backend/API
     participant EPMC as Europe PMC
-    participant Gemini
+    participant LLM as LLM provider
     participant DB as DuckDB
 
     rect rgb(200, 220, 255)
     Note over User,Backend: Setup (One-time)
-    User->>Frontend: Enter Gemini & NCBI keys
+    User->>Frontend: Enter LLM provider & NCBI keys
     Frontend->>Backend: POST /api/settings
     Backend->>Backend: Save to data/settings.json
     User->>Frontend: Download AOP-Wiki Snapshot
@@ -117,8 +117,8 @@ sequenceDiagram
         Backend->>EPMC: Search articles (PUB_TYPE filter; reviews excluded unless selected)
         EPMC->>Backend: Return metadata + URLs
         Backend->>EPMC: Fetch full-text XMLs
-        Backend->>Gemini: Grade evidence (LLM loop)
-        Gemini->>Backend: Assessment scores
+        Backend->>LLM: Grade evidence (LLM loop)
+        LLM->>Backend: Assessment scores
         Backend->>DB: Store progress_log + results
         Backend->>Frontend: Stream status line
     end
@@ -285,7 +285,7 @@ graph TD
 
     Bank["Statement Bank<br/>(prior grounded statements,<br/>mechanism-matched, validated preferred,<br/>up to MAX_BANK_REUSE)"]
 
-    Assessment["LLM Assessment<br/>(Gemini)"]
+    Assessment["LLM Assessment<br/>(configured provider and model)"]
     
     subgraph Topics["Topics Evaluated"]
         Structural["Structural<br/>(KE definitions)"]
diff --git a/docs/GROUNDING_FIX_PLAN.md b/docs/GROUNDING_FIX_PLAN.md
index 4908b8f..3ca02f8 100644
--- a/docs/GROUNDING_FIX_PLAN.md
+++ b/docs/GROUNDING_FIX_PLAN.md
@@ -1,4 +1,5 @@
 # Span-Grounding Failure Fix Plan
+> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.
 
 **Status:** Diagnosis Complete | **Target:** 20%+ acceptance → 70%+ acceptance
 
diff --git a/docs/IMPLEMENTATION_PLAN.md b/docs/IMPLEMENTATION_PLAN.md
index 0806a11..3358681 100644
--- a/docs/IMPLEMENTATION_PLAN.md
+++ b/docs/IMPLEMENTATION_PLAN.md
@@ -1,4 +1,5 @@
 # Implementation Plan — Handbook-Aligned KER Reporting
+> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.
 
 Running checklist for the redesign in `KER_handbook_alignment_design.md`. Built in
 the doc's §8 order, one working increment per step. After **every** step the app
diff --git a/docs/LLM_PIPELINE_ROADMAP.md b/docs/LLM_PIPELINE_ROADMAP.md
index e2cc7e0..2bf9fc2 100644
--- a/docs/LLM_PIPELINE_ROADMAP.md
+++ b/docs/LLM_PIPELINE_ROADMAP.md
@@ -39,12 +39,12 @@ AOP-Wiki structure (snapshot / native JSON, fail-loud on stub)
   → retrieve OA full-text (Europe PMC), 404-backfill
   → JATS chunk (table/figure-aware, section-tagged, provenance-preserving)
   → hybrid BM25 + MiniLM-embedding passage index
-  → evidence-gathering loop              [Gemini function-calling: retrieve_passages + add_grounded_statement]
+  → evidence-gathering loop              [LLM tool-calling: retrieve_passages + add_grounded_statement]
        · verbatim span verification (no-quote-without-span) + fuzzy re-anchoring
        · gather-to-target across many papers; stall guard
   → per-species StudyEvidenceRecord extraction (concordance; each numeric field span-grounded)
   → per-paper structural context (Methods quality, Discussion overstatement — credibility)
-  → per-topic qualitative verdict        [Gemini, temp 0, one call/axis; Handbook descriptors verbatim]
+  → per-topic qualitative verdict        [LLM, one call/axis; Handbook descriptors verbatim]
        · deterministic gates (admissibility, supporting-evidence gate, ordinal cross-check)
        · BP-anchored overall roll-up; sticky human overrides
   → prose / applicability / synthesis topics
diff --git a/docs/PHASES.md b/docs/PHASES.md
index a629ede..be531a7 100644
--- a/docs/PHASES.md
+++ b/docs/PHASES.md
@@ -44,7 +44,7 @@ evaluations still load and re-assess.
 ### Empirical support is real concordance
 `StudyEvidenceRecord` (one record per species, with the upstream and downstream
 dose/time/incidence side by side, each numeric field grounded by its own verified span)
-lets Gemini reason species-by-species about dose/temporal/incidence concordance and judge
+lets the LLM reason species-by-species about dose/temporal/incidence concordance and judge
 whether a discordance is a genuine contradiction or explicable by design/assay sensitivity
 (§3G-iii). The JATS chunker emits `<table-wrap>` cells and figure captions as spannable
 units so BMD/dose/incidence values can be grounded.
diff --git a/docs/PHASE_0_AUDIT.md b/docs/PHASE_0_AUDIT.md
index 1c41092..f9044b7 100644
--- a/docs/PHASE_0_AUDIT.md
+++ b/docs/PHASE_0_AUDIT.md
@@ -1,4 +1,5 @@
 # Phase 0 Audit Report — AOP Causality Assessment System
+> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.
 
 **Date:** 2026-06-13  
 **Status:** 🟢 **GREEN — READY FOR TESTING**
diff --git a/docs/audit/2026-12-02/CAUSALITY_FRAMEWORK.md b/docs/audit/2026-12-02/CAUSALITY_FRAMEWORK.md
index 24e8fb9..a036f2d 100644
--- a/docs/audit/2026-12-02/CAUSALITY_FRAMEWORK.md
+++ b/docs/audit/2026-12-02/CAUSALITY_FRAMEWORK.md
@@ -1,4 +1,5 @@
 # Formal causal assessment of Key Event Relationships in Ponder
+> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.
 
 **Lane:** causal framework (`CA`) of the Ponder full-scope audit
 **Date:** 2026-12-02
diff --git a/docs/audit/2026-12-02/DEPLOYMENT_SECURITY.md b/docs/audit/2026-12-02/DEPLOYMENT_SECURITY.md
index b0c5e28..952df15 100644
--- a/docs/audit/2026-12-02/DEPLOYMENT_SECURITY.md
+++ b/docs/audit/2026-12-02/DEPLOYMENT_SECURITY.md
@@ -1,4 +1,5 @@
 # Ponder: online deployment readiness and security position
+> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.
 
 **Audit lane:** LS (legal, security and deployment readiness)
 **Date of reading:** 2026-12-02
diff --git a/docs/audit/2026-12-02/HANDBOOK_ALIGNMENT.md b/docs/audit/2026-12-02/HANDBOOK_ALIGNMENT.md
index d05044f..8301548 100644
--- a/docs/audit/2026-12-02/HANDBOOK_ALIGNMENT.md
+++ b/docs/audit/2026-12-02/HANDBOOK_ALIGNMENT.md
@@ -1,4 +1,5 @@
 # Alignment of Ponder with the OECD AOP Developers' Handbook
+> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.
 
 **A standalone fidelity audit at the Key Event Relationship and Key Event level**
 
diff --git a/docs/audit/2026-12-02/LEGAL_US_EU.md b/docs/audit/2026-12-02/LEGAL_US_EU.md
index 1fbe9a9..217d249 100644
--- a/docs/audit/2026-12-02/LEGAL_US_EU.md
+++ b/docs/audit/2026-12-02/LEGAL_US_EU.md
@@ -1,4 +1,5 @@
 # Ponder: legal and regulatory position for European and United States deployment
+> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.
 
 **Audit lane:** LS (legal, security and deployment readiness)
 **Date of reading:** 2026-12-02
diff --git a/docs/audit/2026-12-02/PONDER_AUDIT_2026-12-02.md b/docs/audit/2026-12-02/PONDER_AUDIT_2026-12-02.md
index 16bc4c4..c2e773c 100644
--- a/docs/audit/2026-12-02/PONDER_AUDIT_2026-12-02.md
+++ b/docs/audit/2026-12-02/PONDER_AUDIT_2026-12-02.md
@@ -1,4 +1,5 @@
 # Ponder, full-scope audit, 2026-12-02
+> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.
 
 **Eleven specialists screened the working tree against the roadmap of 2026-12-01.** The previous
 screening, on 2026-10-30, used five specialists and could not execute a single test. This one used
diff --git a/docs/audit/2026-12-02/PONDER_CHECKLIST_2026-12-02.md b/docs/audit/2026-12-02/PONDER_CHECKLIST_2026-12-02.md
index 0063875..5331d9c 100644
--- a/docs/audit/2026-12-02/PONDER_CHECKLIST_2026-12-02.md
+++ b/docs/audit/2026-12-02/PONDER_CHECKLIST_2026-12-02.md
@@ -1,4 +1,5 @@
 # Ponder, development checklist from the 2026-12-02 audit
+> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.
 
 Every task below is an action item extracted from one of the thirteen audit documents, with a
 reference back to the document, the section and the line it came from. Nothing here is new: it is the
diff --git a/docs/audit/2026-12-02/lane_aop.md b/docs/audit/2026-12-02/lane_aop.md
index 8cd29b3..9f878d2 100644
--- a/docs/audit/2026-12-02/lane_aop.md
+++ b/docs/audit/2026-12-02/lane_aop.md
@@ -1,4 +1,5 @@
 # Lane AO: AOP-level evaluation, essentiality, AOP exports and the KE-to-method quantification mapping
+> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.
 
 *Ponder full-scope audit, 2026-12-02. Lane tag for new issues: `AO`. Scope: roadmap topic 9 in full, topic 11 for its AOP parts; items A-01 to A-15, H-10, H-11, H-12, H-17, H-20, and the AOP-Wiki XSD obligations.*
 
diff --git a/docs/audit/2026-12-02/lane_architecture.md b/docs/audit/2026-12-02/lane_architecture.md
index 5a7ae23..60c5cd8 100644
--- a/docs/audit/2026-12-02/lane_architecture.md
+++ b/docs/audit/2026-12-02/lane_architecture.md
@@ -1,4 +1,5 @@
 # Lane: engine and application architecture
+> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.
 
 **Lane tag:** `CS` · **Report:** `lane_architecture.md` · **Date of evidence:** 2026-12-02
 **Tree state:** `git rev-parse --short HEAD` = `ba415d1`; `git status --porcelain | wc -l` = **233**
diff --git a/docs/audit/2026-12-02/lane_data_exports.md b/docs/audit/2026-12-02/lane_data_exports.md
index a5629ed..8a28c3e 100644
--- a/docs/audit/2026-12-02/lane_data_exports.md
+++ b/docs/audit/2026-12-02/lane_data_exports.md
@@ -1,4 +1,5 @@
 # Ponder audit 2026-12-02, lane: grounding engine, data layer and exports
+> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.
 
 Lane tag for new issues: **DX**. Scope: the grounding engine end to end; the data layer and
 persistence; every export path the product produces, including the formatted report and the PDF it
diff --git a/docs/audit/2026-12-02/lane_interface.md b/docs/audit/2026-12-02/lane_interface.md
index 1af7b6c..8d5c0da 100644
--- a/docs/audit/2026-12-02/lane_interface.md
+++ b/docs/audit/2026-12-02/lane_interface.md
@@ -1,4 +1,5 @@
 # Lane report: interface, Console and export surfaces
+> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.
 
 **Lane tag for new issues:** `UX` · **Audit date:** 2026-12-02 · **Tree state:** working tree, far ahead
 of git HEAD `ba415d1`; all line numbers are as read on 2026-12-02.
diff --git a/docs/audit/2026-12-02/lane_llm.md b/docs/audit/2026-12-02/lane_llm.md
index 22c6385..7c1cbc5 100644
--- a/docs/audit/2026-12-02/lane_llm.md
+++ b/docs/audit/2026-12-02/lane_llm.md
@@ -1,4 +1,5 @@
 # Ponder audit 2026-12-02. Lane: LLM framework, prompts and agent architecture
+> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.
 
 Lane tag for new issues: **LLM**. Scope: the LLM framework; prompts; LLM architecture; agent
 orchestration; provider engineering; LLM evaluation and cost. Roadmap topics 4 (Agents,
diff --git a/docs/audit/2026-12-02/lane_research_usage.md b/docs/audit/2026-12-02/lane_research_usage.md
index b7a4409..4d76a9b 100644
--- a/docs/audit/2026-12-02/lane_research_usage.md
+++ b/docs/audit/2026-12-02/lane_research_usage.md
@@ -1,4 +1,5 @@
 # Ponder audit 2026-12-02. Lane report: research usage, scientific fitness and policy
+> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.
 
 Lane tag for new issues: **TX**. Scope: what Ponder claims about itself against what it can
 defensibly support; whether its output is usable by a working toxicologist and acceptable to a
diff --git a/docs/audit/2026-12-02/lane_statistics.md b/docs/audit/2026-12-02/lane_statistics.md
index 397856c..10c3e11 100644
--- a/docs/audit/2026-12-02/lane_statistics.md
+++ b/docs/audit/2026-12-02/lane_statistics.md
@@ -1,4 +1,5 @@
 # Lane ST: evidence evaluation, measurement and benchmark design
+> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.
 
 *Ponder full-scope audit, 2026-12-02. Lane tag for new issues: `ST`. Scope: how evidence is
 counted, weighted and converted into a rating; the statistical defensibility of every number the
diff --git a/docs/audit/2026-12-02/lane_visualisation.md b/docs/audit/2026-12-02/lane_visualisation.md
index c7cb529..1530c80 100644
--- a/docs/audit/2026-12-02/lane_visualisation.md
+++ b/docs/audit/2026-12-02/lane_visualisation.md
@@ -1,4 +1,5 @@
 # Lane report: visualisation
+> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.
 
 **Ponder full-scope audit, 2026-12-02. Lane tag for new issues: `VZ`.**
 Scope: every chart, graph, diagram and visual encoding the product shows or exports, judged on
diff --git a/docs/methodology/ponder_methodology_bundle.md b/docs/methodology/ponder_methodology_bundle.md
index bb56b6d..1b5608b 100644
--- a/docs/methodology/ponder_methodology_bundle.md
+++ b/docs/methodology/ponder_methodology_bundle.md
@@ -1,4 +1,12 @@
 # Ponder — backend methodology source bundle (for AOP-Wiki/Handbook fidelity audit)
+
+> **Superseded. Do not read this as current code.** This bundle is a verbatim snapshot
+> taken for one read-only audit, and the files it quotes have moved on. The
+> `backend/assessment/prompts.py` section below is a 422-line file; the current file is
+> 1,635 lines and its heading reads "Prompt library", not "Gemini prompt library". The
+> bundle was written when Ponder ran on Google Gemini only; see the revised plan for the
+> current provider set. Regenerating it from the current code is task NF-02.
+
 Generated for a read-only audit. Each section is a repo file verbatim.
 
 
diff --git a/docs/reassessment_redesign.md b/docs/reassessment_redesign.md
index 5542b96..2ef3f96 100644
--- a/docs/reassessment_redesign.md
+++ b/docs/reassessment_redesign.md
@@ -16,7 +16,7 @@ becomes safe *after* Change 1.
 
 These changes make the pipeline **honest, complete, and corroborating** — they do
 not make the output identical run-to-run. The irreducible stochastic sources
-(Gemini at T=0 is not bit-deterministic; live Europe PMC ranking) remain. What
+(an LLM call is not bit-deterministic; live Europe PMC ranking) remain. What
 changes:
 
 - the **bank feedback loop** (hidden mutable state that reshaped each run's seeds)
@@ -216,7 +216,7 @@ def _extract_all_papers(self, record, statements, papers,
                             progress_cb, cancel_check, diagnostics)
 ```
 
-**Parallelism:** `gated_generate` already serialises through the global Gemini
+**Parallelism:** `gated_generate` already serialises through the global LLM
 limiter, so `_extract_all_papers` can fan out one task per paper with a
 `ThreadPoolExecutor` exactly as `_sharded_gather` does today (shard = one whole
 paper). Statements append under the existing dispatch; keep the same dedup.
diff --git a/docs/roadmap/ROADMAP_2026-12-01.md b/docs/roadmap/ROADMAP_2026-12-01.md
index 214150a..960d3bb 100644
--- a/docs/roadmap/ROADMAP_2026-12-01.md
+++ b/docs/roadmap/ROADMAP_2026-12-01.md
@@ -1,3 +1,4 @@
+> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.
 <!-- Revised 2026-12-01: implementation pass over P-11, R-05, R-06, R-07, R-08, R-13,
      R-16, R-17, R-18 and A-01, with D-01, A-03, A-04, A-09 and A-11 pulled in. Seventeen
      items carry a new *Status 2026-12-01 (implemented)* line and twelve new items are in
diff --git a/docs/roadmap/archive/ROADMAP_2026-06_audit.md b/docs/roadmap/archive/ROADMAP_2026-06_audit.md
index 375ae53..4e4bb2e 100644
--- a/docs/roadmap/archive/ROADMAP_2026-06_audit.md
+++ b/docs/roadmap/archive/ROADMAP_2026-06_audit.md
@@ -1,4 +1,5 @@
 # Audit, Debug & Refinement Roadmap — superseded 2026-10-22
+> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.
 
 > This is the June 2026 audit roadmap. It was superseded by the consolidated
 > roadmap now at `ROADMAP.md`, which reorganised the work around three goals
diff --git a/frontend/landing-archive/LandingPage.full.tsx b/frontend/landing-archive/LandingPage.full.tsx
index cb62c58..a459d1f 100644
--- a/frontend/landing-archive/LandingPage.full.tsx
+++ b/frontend/landing-archive/LandingPage.full.tsx
@@ -64,7 +64,7 @@ const STEPS: { title: string; body: string }[] = [
 /** Where Ponder is developed. Files live in frontend/public/logos/. */
 const LOGOS: { src: string; alt: string; href: string; h: number }[] = [
   { src: '/logos/biomech-ulg.png', alt: 'biomech — University of Liège Research Unit',
-    href: 'http://www.biomech.ulg.ac.be/news/', h: 76 },
+    href: 'http://www.biomech.ulg.ac.be/', h: 76 },
   { src: '/logos/giga.png', alt: 'GIGA Institute, University of Liège',
     href: 'https://www.giga.uliege.be/cms/c_4113263/fr/giga', h: 74 },
   { src: '/logos/uliege.png', alt: 'University of Liège',
diff --git a/frontend/src/components/CustomKerBuilder.tsx b/frontend/src/components/CustomKerBuilder.tsx
index 0a1f84c..ccaa524 100644
--- a/frontend/src/components/CustomKerBuilder.tsx
+++ b/frontend/src/components/CustomKerBuilder.tsx
@@ -298,8 +298,8 @@ export default function CustomKerBuilder({
           fontSize: 11.5, color: '#2b3136', background: '#f8eabe', border: '1px solid #e0b73f',
           borderRadius: 6, padding: '7px 10px', marginBottom: 10, lineHeight: 1.55,
         }}>
-          This relationship will carry a custom key event, so it has no AOP-Wiki page: the page
-          replica export and any comparison against an authored assessment do not apply to it.
+          This relationship will carry a custom key event, so it has no page on AOP-Wiki: the
+          submission-proposal export and any comparison with a source page do not apply to it.
           The reason you gave is stored with the assessment.
         </div>
       )}
diff --git a/frontend/src/components/EvaluationPanel.tsx b/frontend/src/components/EvaluationPanel.tsx
index 780509a..f5ddc59 100644
--- a/frontend/src/components/EvaluationPanel.tsx
+++ b/frontend/src/components/EvaluationPanel.tsx
@@ -727,8 +727,8 @@ function ExportPanel({ evalId }: { evalId: string }) {
     {
       href: `/api/evaluation/${evalId}/aopwiki.zip`,
       download: 'sample.zip',
-      title: 'AOP-Wiki page replica (.zip)',
-      note: 'A standalone webpage following the AOP-Wiki KER layout, for side-by-side comparison with the authored page.',
+      title: 'Submission proposal (.zip)',
+      note: 'A standalone page of this assessment, laid out for a person to read, check and submit to AOP-Wiki through the wiki\'s own author interface. Ponder never writes to AOP-Wiki.',
     },
     {
       href: `/api/evaluation/${evalId}/session-log`,
@@ -1045,9 +1045,9 @@ function OverrideControl({
   )
 }
 
-// Canonical KER-page order (aligned to AOP-Wiki layout, design §7)
+// Ponder's KER report order (Handbook §3 section sequence, design §7)
 // Left-panel navigation. Section order is the review path: how the evidence was
-// collected, what was collected, how it was rated, then the AOP-Wiki page itself.
+// collected, what was collected, how it was rated, then the exports.
 export type Section =
   | 'review' | 'statements' | 'tailored' | 'topics' | 'findings' | 'export'
 
@@ -1105,7 +1105,7 @@ const TOPIC_ORDER: [string, string][] = [
   ['domain_of_applicability', 'Domain of Applicability'],
 ]
 
-/** Topic key → display label, derived from the canonical page order. */
+/** Topic key → display label, derived from the report topic order. */
 export const TOPIC_LABELS: Record<string, string> =
   Object.fromEntries(TOPIC_ORDER) as Record<string, string>
 
@@ -1416,7 +1416,7 @@ function CompletenessPanel({ eval_ }: { eval_: EvalData }) {
           <strong>This assessment is partial.</strong> More than{' '}
           {Math.round(comp.threshold_fraction * 100)}% of the papers it was configured to
           read were not read. It can
-          be read and exported as a report, but not exported as an AOP-Wiki page until the
+          be read and exported as a report, but not exported as a submission proposal until the
           outstanding papers are retried or the run is accepted as complete.
         </p>
       )}
diff --git a/frontend/src/components/LandingPage.tsx b/frontend/src/components/LandingPage.tsx
index 84d71c9..4c22657 100644
--- a/frontend/src/components/LandingPage.tsx
+++ b/frontend/src/components/LandingPage.tsx
@@ -42,7 +42,7 @@ const label: React.CSSProperties = {
 /** Where Ponder is developed. Files live in frontend/public/logos/. */
 const LOGOS: { src: string; alt: string; href: string; h: number }[] = [
   { src: '/logos/biomech-ulg.png', alt: 'biomech — University of Liège Research Unit',
-    href: 'http://www.biomech.ulg.ac.be/news/', h: 76 },
+    href: 'http://www.biomech.ulg.ac.be/', h: 76 },
   { src: '/logos/giga.png', alt: 'GIGA Institute, University of Liège',
     href: 'https://www.giga.uliege.be/cms/c_4113263/fr/giga', h: 74 },
   { src: '/logos/uliege.png', alt: 'University of Liège',
diff --git a/frontend/src/components/aop/AopAssessment.tsx b/frontend/src/components/aop/AopAssessment.tsx
index 0aec2bb..64dce7d 100644
--- a/frontend/src/components/aop/AopAssessment.tsx
+++ b/frontend/src/components/aop/AopAssessment.tsx
@@ -114,8 +114,8 @@ export default function AopAssessment({ record, onJobStarted, onOpenKer, canAsse
                   <ExportLink
                     href={aopWikiZipHref(record.id)}
                     download={`AOP-${record.aop_id}-aopwiki.zip`}
-                    title="AOP-Wiki page replica (.zip)"
-                    note="A standalone page following the AOP-Wiki AOP layout, for comparison with the authored page."
+                    title="Submission proposal (.zip)"
+                    note="A standalone page of this AOP assessment, laid out for a person to read, check and submit to AOP-Wiki through the wiki's own author interface. Ponder never writes to AOP-Wiki."
                   />
                 </>
               ) : (
@@ -160,7 +160,7 @@ export default function AopAssessment({ record, onJobStarted, onOpenKer, canAsse
               {l.ratings && <ConfidencePill rating={l.ratings.biological_plausibility} title="Biological plausibility" />}
               {l.ratings && <ConfidencePill rating={l.ratings.empirical_support} title="Empirical support" />}
               {l.adjacency === 'non-adjacent' && (
-                <span style={{ fontSize: 10.5, color: '#7d6212' }}>indirect, unrated</span>
+                <span style={{ fontSize: 10.5, color: '#7d6212' }}>non-adjacent</span>
               )}
             </button>
           ))}
@@ -168,8 +168,8 @@ export default function AopAssessment({ record, onJobStarted, onOpenKer, canAsse
         {links.some((l) => l.adjacency === 'non-adjacent') && (
           <p style={{ fontSize: 11.5, color: '#7d6212', lineHeight: 1.6, margin: '8px 0 0' }}>
             {links.find((l) => l.adjacency === 'non-adjacent')?.non_adjacent_caveat
-              || 'An indirect linkage carries no weight-of-evidence rating: no rating policy for '
-                 + 'indirect linkage has been adopted.'}
+              || 'Some relationships are non-adjacent in this AOP: key events lie between their '
+                 + 'endpoints. They are rated under the same rubric as the adjacent ones.'}
           </p>
         )}
       </section>
diff --git a/frontend/src/components/aop/AopAuthor.tsx b/frontend/src/components/aop/AopAuthor.tsx
index cc1be0d..c80baee 100644
--- a/frontend/src/components/aop/AopAuthor.tsx
+++ b/frontend/src/components/aop/AopAuthor.tsx
@@ -749,8 +749,8 @@ function RelationshipSection({ keyEvents, kerLinks, onAdd, onRemove }: {
           {([
             ['adjacent', 'Adjacent — these two key events are consecutive in the pathway.'],
             ['non-adjacent',
-              'Non-adjacent — the pathway passes through key events between them. An indirect '
-              + 'linkage carries no weight-of-evidence rating.'],
+              'Non-adjacent — the pathway passes through key events between them. It is rated '
+              + 'under the same rubric as an adjacent relationship.'],
           ] as [Adjacency, string][]).map(([value, explain]) => (
             <label key={value} style={{
               display: 'flex', alignItems: 'flex-start', gap: 6, fontSize: 12,
diff --git a/frontend/src/components/aop/AopPathway.tsx b/frontend/src/components/aop/AopPathway.tsx
index 60db8b0..24de0db 100644
--- a/frontend/src/components/aop/AopPathway.tsx
+++ b/frontend/src/components/aop/AopPathway.tsx
@@ -629,8 +629,8 @@ function KerRow({ link, kes, canAssess, onOpen, onEvaluate }: {
             padding: '5px 8px',
           }}>
             {link.non_adjacent_caveat
-              || 'Indirect linkage: no rating policy for indirect linkage has been adopted, so this '
-                 + 'relationship carries no weight-of-evidence rating.'}
+              || 'Non-adjacent in this AOP: one or more key events lie between its endpoints. '
+                 + 'It is rated under the same rubric as any other relationship.'}
           </div>
         )}
       </td>
diff --git a/frontend/src/components/aop/__tests__/AopAssessment.test.tsx b/frontend/src/components/aop/__tests__/AopAssessment.test.tsx
index 28e4ba0..bb0b051 100644
--- a/frontend/src/components/aop/__tests__/AopAssessment.test.tsx
+++ b/frontend/src/components/aop/__tests__/AopAssessment.test.tsx
@@ -141,10 +141,10 @@ describe('the derived account says what it is composed from', () => {
     )).toBeTruthy()
   })
 
-  it('shows the indirect-linkage caveat in the per-relationship strip', () => {
+  it('shows the non-adjacency note in the per-relationship strip', () => {
     renderAssessment()
     const strip = screen.getByLabelText('Per-relationship status')
-    expect(strip.textContent).toMatch(/no rating policy for indirect linkage/i)
+    expect(strip.textContent).toMatch(/non-adjacent in this AOP/i)
   })
 
   it('tags every block with its kind and its Handbook section', () => {
diff --git a/frontend/src/components/aop/__tests__/AopPathway.test.tsx b/frontend/src/components/aop/__tests__/AopPathway.test.tsx
index 9e522d7..cc68c70 100644
--- a/frontend/src/components/aop/__tests__/AopPathway.test.tsx
+++ b/frontend/src/components/aop/__tests__/AopPathway.test.tsx
@@ -162,10 +162,10 @@ describe('relationships', () => {
     expect(row.textContent).toContain('skips lanes')
   })
 
-  it('shows the indirect-linkage caveat rather than hiding it', () => {
+  it('shows the non-adjacency note rather than hiding it', () => {
     renderPathway()
     const row = screen.getByTestId('ker-row-1694')
-    expect(row.textContent).toMatch(/no rating policy for indirect linkage/i)
+    expect(row.textContent).toMatch(/non-adjacent in this AOP/i)
   })
 
   it('states the span is unknown when an endpoint has no level', () => {
diff --git a/scripts/timing_harness.py b/scripts/timing_harness.py
index 8537a37..861ed55 100644
--- a/scripts/timing_harness.py
+++ b/scripts/timing_harness.py
@@ -5,11 +5,11 @@ Drives a RUNNING Ponder backend over HTTP: POSTs /evaluate, streams the job's
 progress events, timestamps each one locally, and reports total time plus the
 slowest stages (largest gaps between consecutive progress messages). Stdlib only.
 
-The sandbox has no Gemini key/network, so run this on the machine hosting the
-backend, with GEMINI_API_KEY configured in Ponder:
+The sandbox has no provider key and no network, so run this on the machine hosting
+the backend, with the LLM provider's API key configured in Ponder:
 
     python scripts/timing_harness.py --ker 31 --force-new
-    python scripts/timing_harness.py --ker 31 --url http://127.0.0.1:8000 --top 12
+    python scripts/timing_harness.py --ker 31 --url http://127.0.0.1:8010 --top 12
 
 Compare presets by setting Fast/Balanced/Thorough in Settings between runs, or
 toggle ENABLE_SHARDED_GATHER / EXTRACTION_MODEL / VERDICT_MODEL and re-run.
@@ -43,7 +43,7 @@ def _stream(url: str):
 
 def main() -> int:
     ap = argparse.ArgumentParser(description="Ponder assessment timing harness")
-    ap.add_argument("--url", default="http://127.0.0.1:8000", help="backend base URL")
+    ap.add_argument("--url", default="http://127.0.0.1:8010", help="backend base URL")
     ap.add_argument("--ker", required=True, help="KER id to assess (e.g. 31)")
     ap.add_argument("--force-new", action="store_true", help="force a fresh run (ignore cache)")
     ap.add_argument("--top", type=int, default=10, help="how many slowest stages to report")
diff --git a/tests/unit/test_aop_layer.py b/tests/unit/test_aop_layer.py
index da3f1fe..b67a365 100644
--- a/tests/unit/test_aop_layer.py
+++ b/tests/unit/test_aop_layer.py
@@ -359,7 +359,7 @@ def test_a_missing_adjacency_raises_a_named_error():
 
 def test_a_non_adjacent_link_carries_its_caveat_everywhere(record):
     link = record.link("1689")
-    assert link.caveat and "no rating policy for indirect linkage" in link.caveat
+    assert link.caveat and "non-adjacent in this AOP" in link.caveat
     assert link.caveat in render_aop_report(record)
     assert "non-adjacent" in build_aop_page_html(record)
 
```

### Diff 2 of 2: `backend/api/app.py`, user-visible strings and comments only

No route, no handler signature and no logic is touched. Five hunks: one docstring, the duplicated
Anthropic row, the "Live" claim, one comment and one progress message.

```diff
diff --git a/backend/api/app.py b/backend/api/app.py
index 0736698..78461cc 100644
--- a/backend/api/app.py
+++ b/backend/api/app.py
@@ -1286,7 +1286,7 @@ async def get_aopwiki_page(eval_id: str):
 
 @app.get("/evaluation/{eval_id}/aopwiki.zip")
 async def get_aopwiki_zip(eval_id: str):
-    """AOP-Wiki page as a ZIP bundle (AOP-Wiki.htm + AOP-Wiki_files/ CSS) that
+    """Submission proposal as a ZIP bundle (AOP-Wiki.htm + AOP-Wiki_files/ CSS) that
     reproduces the page offline with this evaluation's content."""
     from backend.synthesis.aopwiki_page import build_aopwiki_page_zip
     record = _store.get_evaluation(eval_id)
@@ -1780,12 +1780,11 @@ and listed in the report's Expert Actions section.</p>
 
 <table>
   <tr><th>Tool / Model</th><th>Version / ID</th><th>Licence</th><th>Use</th></tr>
-  <tr><td>Anthropic Claude</td><td>claude-sonnet-5-5 (default); claude-haiku-5-5 / claude-opus-5-5 (optional)</td><td>Commercial API (Anthropic)</td><td>Query gen, evidence grounding loop, per-paper extraction, rating derivation, topic prose</td></tr>
-  <tr><td>Anthropic Claude</td><td>claude-sonnet-5-5 (default); claude-haiku-5-5 / claude-opus-5-5 (optional)</td><td>Commercial API (Anthropic)</td><td>Same stages, when <code>LLM_PROVIDER=anthropic</code></td></tr>
+  <tr><td>LLM provider: Anthropic Claude (the only adapter in this version)</td><td>claude-sonnet-5-5 (default); claude-haiku-5-5 / claude-opus-5-5 (optional)</td><td>Commercial API (Anthropic)</td><td>Query gen, evidence grounding loop, per-paper extraction, rating derivation, topic prose. The provider and model that actually ran are recorded with each run.</td></tr>
   <tr><td>sentence-transformers</td><td>all-MiniLM-L6-v2 (384-dim)</td><td>MIT</td><td>Passage embeddings for hybrid retrieval</td></tr>
   <tr><td>rank-bm25</td><td>0.2.2</td><td>Apache 2.0</td><td>BM25Okapi passage scoring</td></tr>
   <tr><td>Europe PMC REST API</td><td>v5 / v6 (search, fullTextXML)</td><td>CC BY 4.0 (API usage per EBI terms)</td><td>Article search, full-text JATS XML retrieval</td></tr>
-  <tr><td>AOP-Wiki JSON feeds</td><td>Live (<code>aopwiki.org/*.json</code>)</td><td>CC BY SA 4.0</td><td>KER / KE structure, AOP membership (structure only, not ratings)</td></tr>
+  <tr><td>AOP-Wiki public JSON endpoints</td><td><code>aopwiki.org/*.json</code>, read at the time shown on each field</td><td>CC BY SA 4.0</td><td>KER / KE structure, AOP membership (structure only, not ratings). Every field carries the source and the time it was read; the pinned snapshot is the reference copy.</td></tr>
   <tr><td>DuckDB</td><td>≥0.10</td><td>MIT</td><td>PonderDB — local evaluation storage (EvaluationRecord, statements, validations)</td></tr>
   <tr><td>FastAPI</td><td>≥0.110</td><td>MIT</td><td>REST API + SSE progress streaming</td></tr>
   <tr><td>lxml</td><td>≥4.9</td><td>BSD</td><td>AOP-Wiki snapshot XML parsing, JATS chunking</td></tr>
@@ -3724,7 +3723,7 @@ async def _run_evaluation_job(job_id: str, req: KerRequest) -> None:
             progress(f"  degraded: {_d}")
 
         # What the run actually read, and which papers it did not. A partial run
-        # renders and may export a report, but never an AOP-Wiki page; the unread
+        # renders and may export a report, but never a submission proposal; the unread
         # set is always listed, with enough detail to be judged by hand, because a
         # count of unread papers cannot be judged at all.
         _threshold = float(os.environ.get("PARTIAL_RUN_THRESHOLD", "0.05") or 0.05)
@@ -3737,8 +3736,8 @@ async def _run_evaluation_job(job_id: str, req: KerRequest) -> None:
             progress(
                 f"  \u26a0 This run is PARTIAL: {_comp.unread} of {_comp.queued} queued "
                 f"paper(s) were not read ({_comp.fraction_unread:.0%}, threshold "
-                f"{_threshold:.0%}). It can be reported, but not exported as an "
-                f"AOP-Wiki page until the outstanding papers are retried or the run "
+                f"{_threshold:.0%}). It can be reported, and not exported as a "
+                f"submission proposal until the outstanding papers are retried or the run "
                 f"is accepted as complete."
             )
         for _u in record.unread_papers[:20]:
```

---

## New files, quoted in full
Seven new files. Three legal drafts, one export template that is wired to nothing, and three
guard tests that run in the suite.

### `docs/legal/TERMS_OF_SERVICE.md`

```markdown
# Ponder: General Terms of Service

**Version:** 0.1-draft · **Date:** 2026-12-10 · **Status: DRAFT. NOT IN FORCE.**

> **This document has not been reviewed by a lawyer and may not be published or
> presented to any user in this state.** It is a drafting input prepared so that counsel
> has a complete, factually grounded starting text. Every clause marked **[COUNSEL]**
> states a position that Ponder's operator and its legal advisers must settle. A
> **[COUNSEL]** marker means the sentence beside it is a placeholder for a decision, and
> it is not a recommendation.
>
> Structure follows the MINERVA General Terms of Service (LCSB, University of Luxembourg,
> last updated 2019-06-13, https://minerva.pages.uni.lu/tos/), which are
> "© Université du Luxembourg, All rights reserved". Only the clause structure is
> followed. No wording is taken from that document.
>
> **Gate:** these terms and the privacy notice must be in force, with counsel's sign-off
> recorded in the decision log, before any person other than the owner can reach a Ponder
> instance (revised plan, gate G4/G6).

---

## 1. Definitions

| Term | Meaning in these terms |
|---|---|
| **Ponder** | The software and the instance of it operated by the Operator, including its web interface and its API. |
| **Operator** | **[COUNSEL]** The legal entity that operates this instance and acts as data controller for account data. The entity is owner decision OD-24 and is not yet named. |
| **User** | A natural person holding an account on this instance. |
| **Account states** | `pending` (requested, awaiting an administrator's approval), `approved`, `suspended`, `closed`. |
| **Project** | A workspace holding assessments, with a privacy level of private, platform or public. |
| **Component** | An assessment, entity or export inside a project. A component may be set more open than its project, with an explicit confirmation at the time of the change. `public` may be set only by a tool administrator. |
| **Assessment** | A weight-of-evidence draft produced by Ponder for a Key Event Relationship, a Key Event or an Adverse Outcome Pathway. |
| **Grounded statement** | A sentence extracted from a publication, stored with the verbatim span it was taken from and the identifier of its source. |
| **Evidence bank** | The installation-wide store of grounded statements and of the validation decisions recorded against them. |
| **Export** | A file Ponder produces from an assessment. Exports are proposals for a person to review and submit elsewhere. |
| **BYOK** | "Bring your own key": the User supplies their own LLM provider API key, which Ponder uses for that User's runs. |
| **Server key** | An LLM provider API key held by the Operator and used on behalf of Users, subject to quotas. |

## 2. The service

**2.1 What Ponder does.** Ponder searches open-access literature, extracts statements with
their verbatim spans, assembles weight-of-evidence assessment drafts against the OECD
AOP Developers' Handbook rubrics, keeps those statements in an Evidence bank, and produces
exports.

**2.2 What Ponder is not.** Ponder is an independent third-party tool. It is not part of
AOP-Wiki, of the AOP Knowledge Base, of the OECD, or of any body that maintains or endorses
Adverse Outcome Pathways. Nothing Ponder produces has authoritative status, and no output
of Ponder is an OECD or AOP-Wiki document. Ponder never writes to AOP-Wiki. An export is a
proposal for a person to review and to submit through AOP-Wiki's own author interface.

**2.3 Intended use.** Ponder is for scientific work on published literature and mechanistic
knowledge, by people competent to judge that literature.

**2.4 Out of scope.** Ponder is not a regulatory submission system, not a compliance check,
not a review or endorsement workflow, and not a publication queue. Its output is not
regulatory advice, is not a safety assessment, and is not a substitute for the judgement of
a qualified expert.

**2.5 Checks performed inside Ponder.** Where Ponder reports that an assessment was checked,
accepted, validated or found fit for export, that is a statement about a step taken inside
this installation by a named User or by an automated safety check. It is never a review, an
endorsement, an approval or a validation by any external body.

**2.6 AI output.** Assessment drafts, ratings and narrative text are produced by a large
language model. They can be wrong, incomplete or misleading, including where they are
presented beside a verbatim quotation. Every output requires expert review before use.

**2.7 Availability.** **[COUNSEL]** This instance is pre-release research software. No
availability, continuity or data-retention commitment is made. State whether any is.

## 3. Account data

**3.1 What is collected.** Email address, name, affiliation, ORCID iD, account state and its
history, the timestamp and version of the acceptance of these terms, and session records. An
account may exist with an ORCID iD and no password.

**3.2 Activity attribution.** Actions that change shared state are recorded in an audit log
with the acting User's identifier and a timestamp. Validation decisions in the Evidence bank
carry the identifier of the User who made them and are shown to other Users with that
attribution.

**3.3 Purpose and legal basis.** **[COUNSEL]** Account data is processed to provide the
service under GDPR Article 6(1)(b) (performance of a contract) and, for the audit log, under
Article 6(1)(f) (legitimate interests in the integrity and traceability of shared scientific
records). Confirm both bases and the balancing test for the second.

**3.4 Privacy notice.** The processing of personal data is described in the privacy notice,
which forms part of these terms: [`PRIVACY_NOTICE.md`](PRIVACY_NOTICE.md).

**3.5 Membership.** Project creators request membership for a User and an administrator
approves it. A User whose account is `pending` sees only their own account state and their
own ORCID iD, and nothing else on the instance.

## 4. Fees and the cost of model calls

**4.1 Ponder itself.** **[COUNSEL]** Access to this instance is provided free of charge.
Confirm.

**4.2 Who pays the LLM provider.** A User running with their own key (BYOK) pays their own
provider under their own contract with that provider, and that contract applies to their use
in addition to these terms. A User running against the Operator's server key does so inside
quotas set by the Operator, which may be changed or withdrawn at any time.

**4.3 No resale.** A User may not resell access, or use the server key to serve third
parties.

## 5. Processing, sub-processors, security and transfers

**5.1 Acceptable content.** Ponder is for published literature and mechanistic knowledge. A
User must not place personal data, health data about any identifiable person, or confidential
third-party data into prompts, notes, authored entities, uploaded files or any other field.
This applies to free-text fields as much as to structured ones.

**5.2 Text leaves this instance.** Ponder sends text to third parties as an ordinary part of
how it works. Running an assessment sends search terms, passages of retrieved publications,
and the User's own notes and instructions to the configured LLM provider, and sends queries
to literature services. A User who does not accept this cannot use the service.

**5.3 Sub-processor and data-flow register.** The third parties that receive data, what each
receives, the purpose, the region and the transfer mechanism are listed in
[`SUBPROCESSORS.md`](SUBPROCESSORS.md). That register is part of these terms. **[COUNSEL]**
MINERVA's clause requires prior approval before a sub-processor is added. Decide whether
Ponder commits to notice, to notice with a right to object, or to approval, and over what
period.

**5.4 Transfers outside the EU.** **[COUNSEL]** LLM providers and other services named in the
register may process data outside the EU and the EEA. Name the transfer mechanism for each
(adequacy decision, Standard Contractual Clauses, or an EU-region endpoint), confirm each
against the provider's current terms, and state the outcome in the register. No transfer
position is asserted in this draft.

**5.5 Security.** **[COUNSEL]** Describe only the measures that are in place at the time of
publication. At the date of this draft the open items include encryption of stored provider
keys, session-token hashing, rate limiting and security headers; they are tracked in Phase 2
of the revised plan. Do not publish a security description before that phase's gate passes.

**5.6 Breach notification.** **[COUNSEL]** The Operator will notify affected Users of a
personal-data breach without undue delay. The obligations under GDPR Articles 33 and 34 sit
with the controller; confirm the Operator's role and the notification path.

## 6. Ethics and research conduct

**6.1** A User is responsible for the lawfulness of their own research and for any approval
it requires from their institution.

**6.2** Ponder output must not be presented as the output of AOP-Wiki, of the OECD, or of any
other body, and must not be presented as an endorsed or validated assessment.

**6.3** Where Ponder output is used in a publication, a regulatory dossier or any document
relied on by others, the User is responsible for verifying every statement against its cited
source.

## 7. Referencing

**7.1** A User who publishes work that used Ponder cites Ponder, using the citation file
distributed with it. **[COUNSEL]** `CITATION.cff` does not yet exist (task NF-01); this
clause cannot be published until it does.

**7.2** The User also cites the AOP-Wiki snapshot release used, by its release identifier,
and the literature sources the work relies on, by their own identifiers.

## 8. Intellectual property

**8.1 Ponder itself.** Ponder is all rights reserved. No licence to the software is granted
by these terms and no open-source licence applies to it. **[COUNSEL]** Owner decision OD-07.

**8.2 User-authored content.** **[COUNSEL]** A User retains ownership of the content they
author. By using the service the User grants the Operator a non-exclusive, worldwide,
royalty-free licence to store, display and distribute that content inside this installation,
to the extent needed to run the service and to operate the Evidence bank as described in
clause 9. Owner decision OD-25 sets the scope of this grant and the licence under which
contributions are shared, and the clause cannot be published before it is settled.

**8.3 AOP-Wiki-derived content.** Content read from AOP-Wiki stays under CC BY-SA 4.0. It is
attributed to AOP-Wiki, carries a link to the licence and carries a list of the changes made
to it. An export of an AOP sourced from AOP-Wiki is distributed under CC BY-SA 4.0 and is
never marked all rights reserved.

**8.4 Key Event and Key Event Relationship exports.** Exports of Key Events and Key Event
Relationships are distributed under CC BY-SA 4.0.

**8.5 User-authored AOPs.** A User-authored AOP defaults to CC BY-SA 4.0. All rights reserved
may be chosen only at creation, lapses twelve months after creation, and the change to
CC BY-SA 4.0 is irreversible. **[COUNSEL]** Confirm that a time-limited, one-way licence
election is enforceable in the governing jurisdiction.

**8.6 Third-party sources.** Publications, ontologies, models and data read by Ponder keep
their own licences. They are listed in the sources register.

## 9. The Evidence bank

**9.1 Shared by design.** A grounded statement extracted in any project, including a private
one, enters the installation-wide Evidence bank and is visible to every approved User of this
instance, together with its verbatim span and its source identifier.

**9.2 Validation decisions are shared.** Accepting or rejecting a statement is recorded in the
bank with the deciding User's identifier. A statement rejected by one User may be validated by
another. Both decisions are kept and both are shown. An administrator may resolve a split.

**9.3 Survival.** Bank entries survive the deletion of the project they were created in and
the closure of the account that created them. After an account is closed the attribution is
pseudonymised. **[COUNSEL]** Owner decision OD-06 sets the pseudonymisation rule. Confirm
that it meets the erasure obligation under GDPR Article 17, and state the public-interest or
scientific-research ground relied on where an entry is retained.

**9.4 What a User grants.** By running an assessment the User accepts clauses 9.1 to 9.3 and
grants the licence in clause 8.2 for the statements and validation decisions their use
produces.

**9.5 Notice.** The interface states, at the point where a statement enters the bank, that the
entry is shared, and links to this clause.

## 10. Responsibilities of the User

**10.1** Keep account credentials and any provider API key confidential. A key placed in
Ponder is a credential; the User is responsible for revoking it at the provider if it is
exposed.

**10.2** Report a suspected security problem to the Operator and do not disclose it publicly
before it is fixed.

**10.3** Do not attempt to circumvent quotas, authorisation or rate limits, and do not use
automated access beyond what the interface provides.

**10.4** Do not use the service for anything unlawful, and do not upload content the User has
no right to process.

## 11. Representations and warranties

**11.1** The service is provided "as is" and "as available", with no warranty of any kind,
express or implied, including merchantability, fitness for a particular purpose and
non-infringement.

**11.2** No warranty is given that output is accurate, complete, current or fit for any
purpose. AI output can be wrong and requires expert judgement.

**11.3** No warranty is given that literature retrieval is exhaustive, that an assessment
reflects the state of the science, or that an export will be accepted by any recipient.

## 12. Limitation of liability

**[COUNSEL]** The Operator's liability is limited to the extent permitted by the governing
law, and liability for death, personal injury and wilful misconduct or gross negligence is not
excluded. The permitted exclusions, their limits and any cap depend on the entity and on the
governing law (clause 15), and are not drafted here.

## 13. Termination

**13.1** A membership request may be refused with no reason given, and an account may be
suspended or closed for breach of these terms.

**13.2** A User may close their account at any time.

**13.3 What is deleted.** Account data and sessions are deleted. Projects and their
assessments are **[COUNSEL]** deleted or transferred to an administrator; decide which.

**13.4 What is kept.** Evidence bank entries and validation decisions are kept under clause
9.3, pseudonymised. Audit-log rows are kept, including the ORCID iD and the name of a deleted
User, because the audit trail attributes changes to shared records. **[COUNSEL]** Confirm the
retention period for audit rows and the ground relied on.

**13.5 Export before closure.** A User may export their own content before closing their
account. **[COUNSEL]** Confirm that this satisfies the portability obligation under GDPR
Article 20 for data the User provided.

## 14. Modification of these terms

**14.1** These terms may be modified. A modification is notified to Users at least 30 days
before it takes effect. **[COUNSEL]** Confirm the notice period.

**14.2** Continued use after a new version takes effect requires acceptance of that version.
The version accepted and the time of acceptance are recorded against the account, and the
acceptance is written to the audit log. A User who has not accepted the current version can
reach only the acceptance screen.

## 15. Severability and governing law

**15.1** If a provision is held invalid, the remainder stays in force.

**15.2 [COUNSEL]** Governing law and the competent courts follow the Operator's seat
(OD-24). The MINERVA template is governed by Luxembourg law, which does not carry over to a
different entity in a different country. No governing law is asserted in this draft.

## 16. Contact

**[COUNSEL]** Name the Operator, its postal address, a contact address for these terms, and a
contact for data-protection questions, including a Data Protection Officer where one is
required.

---

## Coverage of the MINERVA clause map

Each row of the clause map in the revised plan (§4, Phase 4, Terms of Service and privacy
notice) is answered here.

| Clause map row | Where it is answered | State |
|---|---|---|
| §2 Services; operator role | 1 (Operator), 2.1 to 2.6, 2.2 independence, 2.3/2.4 intended use and boundaries | Drafted; Operator unnamed **[COUNSEL]** OD-24 |
| §3 Administrative data | 3.1 to 3.5; privacy notice §3 | Drafted; legal basis **[COUNSEL]** |
| §4 Free of charge | 4.1 to 4.3, BYOK and server-key quotas | Drafted; **[COUNSEL]** on 4.1 |
| §5.2 Sub-processors | 5.2, 5.3, `SUBPROCESSORS.md` | Register drafted; approval regime **[COUNSEL]** |
| §5.4 Transfers outside the EU | 5.4 and the register's transfer column | **[COUNSEL]**, not asserted |
| §5.1 Anonymised data only | 5.1 acceptable content | Drafted |
| Shared contributions (new) | 9.1 to 9.5, 8.2 | Drafted; licence scope **[COUNSEL]** OD-25 |
| §8 Intellectual property | 8.1 to 8.6 | Drafted; 8.2 and 8.5 **[COUNSEL]** |
| §7 Referencing | 7.1, 7.2 | Drafted; blocked on `CITATION.cff` (NF-01) |
| §9/§10 Responsibility and warranties | 10.1 to 10.4, 11.1 to 11.3 | Drafted |
| §5.3 Security and breach notice | 5.5, 5.6 | Deliberately not described; blocked on Phase 2 |
| §11 Liability | 12 | **[COUNSEL]**, not drafted |
| §12 Termination and deletion | 13.1 to 13.5 | Drafted; two **[COUNSEL]** points |
| §13 Modification and law | 14.1, 14.2, 15.1, 15.2 | Drafted; governing law **[COUNSEL]** |

**Not applicable from the MINERVA structure:** none. Every clause of the MINERVA structure
has a counterpart above.

## Open items that block publication

1. The Operator is not named (OD-24), so clauses 1, 5.6, 12, 15.2 and 16 cannot be completed.
2. The licence for shared contributions is not settled (OD-25), so clauses 8.2 and 9.4 are
   incomplete.
3. The code licence position is all rights reserved (OD-07); clause 8.1 states it and no
   LICENSE file is committed.
4. `CITATION.cff` does not exist (NF-01), so clause 7.1 names a file that is absent.
5. The security measures of Phase 2 have not shipped, so clause 5.5 is deliberately empty.
6. Acceptance is not recorded by the software yet (task NT-02), so clause 14.2 describes
   behaviour that does not exist. These terms cannot be put in force before NT-02 ships.
7. No counsel review has taken place. No sign-off is recorded in the decision log.
```

### `docs/legal/PRIVACY_NOTICE.md`

```markdown
# Ponder: privacy notice

**Version:** 0.1-draft · **Date:** 2026-12-10 · **Status: DRAFT. NOT IN FORCE.**

> **Not reviewed by a lawyer. Must not be published in this state.** Clauses marked
> **[COUNSEL]** hold a decision that the Operator and its legal advisers must make. This
> notice forms part of the [Terms of Service](TERMS_OF_SERVICE.md) and uses its definitions.

---

## 1. Who is responsible

**[COUNSEL]** The data controller is the Operator (owner decision OD-24), which is not yet
named. Its postal address, a contact address for privacy questions, and the contact details
of a Data Protection Officer where one is required, go here.

## 2. Scope

This notice covers personal data processed by this Ponder instance. It does not cover the
literature Ponder reads, which is published scientific work, and it does not cover a User's
own contract with an LLM provider when the User supplies their own key.

## 3. What is processed, why, and on what basis

| Data | Source | Purpose | Legal basis **[COUNSEL]** | Retention |
|---|---|---|---|---|
| Name, email address, affiliation | The User, at sign-up | Create and administer the account | Art. 6(1)(b) contract | Until the account is closed |
| ORCID iD and the ORCID sign-in token | ORCID, with the User's authorisation | Authenticate the User, attribute contributions | Art. 6(1)(b) contract | iD until closure; token until it expires or is revoked |
| Password hash, where a password is set | The User | Authenticate the User | Art. 6(1)(b) contract | Until the account is closed |
| Account state and its history (`pending`, `approved`, `suspended`, `closed`) | The instance | Administer membership and approval | Art. 6(1)(b) contract | Until the account is closed |
| Accepted terms version and the time of acceptance | The User's acceptance | Evidence of acceptance | Art. 6(1)(c) legal obligation, or Art. 6(1)(f) | **[COUNSEL]** Beyond closure; set the period |
| Session records and sign-in times | The instance | Keep the session, detect abuse | Art. 6(1)(f) legitimate interests | **[COUNSEL]** Set the period |
| Audit log of actions on shared records, with the acting User's identifier | The instance | Traceability of changes to shared scientific records | Art. 6(1)(f) legitimate interests | Kept after account closure, pseudonymised **[COUNSEL]** |
| Validation decisions in the Evidence bank, with the deciding User's identifier | The User | Show who judged a statement, and resolve disagreements | Art. 6(1)(f) legitimate interests | Kept after account closure, pseudonymised |
| LLM provider API key supplied by the User | The User | Run that User's assessments | Art. 6(1)(b) contract | Until the User removes it or the account is closed |
| Prompts, notes and authored text | The User | Produce the assessment the User asked for | Art. 6(1)(b) contract | Until deleted by the User, subject to clause 6 |

**Storage of provider keys.** **[COUNSEL]** At the date of this draft, provider API keys are
stored without encryption at rest. Encryption of stored keys is open work (Phase 2 of the
revised plan). This notice must state the position that is true on the day it is published,
and the instance must not be opened to any User other than the owner before that work ships.

## 4. What Ponder does not want

Do not enter personal data, health data about any identifiable person, or confidential
third-party data into prompts, notes, authored entities or any other field. Ponder is for
published literature and mechanistic knowledge. Text entered into those fields is sent to
third parties as described in clause 5.

## 5. Who receives data

Running an assessment sends text outside this instance. The recipients, what each receives,
the purpose and the region are listed in the sub-processor and data-flow register,
[`SUBPROCESSORS.md`](SUBPROCESSORS.md), which forms part of this notice.

In summary: search terms and passages of retrieved publications, together with the User's
own notes and instructions where these enter a prompt, are sent to the configured LLM
provider. Search queries and article identifiers are sent to the literature services. Account
identity is exchanged with ORCID when a User signs in with ORCID.

Where a User supplies their own provider key, the User's own contract with that provider
also governs what the provider does with the text.

## 6. The Evidence bank

A statement extracted from a publication, with its verbatim span and the identifier of the
User who validated or rejected it, becomes visible to every approved User of this instance,
including where it was produced inside a private project. These entries are kept after the
project is deleted and after the account is closed, with the attribution pseudonymised.

**[COUNSEL]** This retention is the point of greatest tension with the right to erasure
(GDPR Article 17). State the ground relied on, which is expected to be Article 17(3)(d),
scientific research, and confirm that the pseudonymisation rule (OD-06) is sufficient.

## 7. Transfers outside the EU and the EEA

**[COUNSEL]** Recipients named in the register may process data outside the EU and the EEA.
The transfer mechanism for each recipient, which may be an adequacy decision, Standard
Contractual Clauses, or an EU-region endpoint, must be confirmed against that recipient's
current terms and recorded in the register. No transfer position is asserted in this draft.

## 8. Automated decision-making

Ponder uses a large language model to draft assessments of scientific literature. It makes no
automated decision about a person and performs no profiling of Users. Approval of an account
is decided by a human administrator.

## 9. Rights of the data subject

Subject to the conditions in the GDPR, a User may request access to their personal data,
rectification, erasure, restriction of processing, portability, and may object to processing
based on legitimate interests. A User may also lodge a complaint with a supervisory
authority.

**[COUNSEL]** Name the competent supervisory authority, which follows the Operator's seat,
give the address for requests, and state the response time. Set out the limits that clause 6
and the audit log place on erasure.

## 10. Security

**[COUNSEL]** Describe only the measures in force on the day of publication. At the date of
this draft the open items include encryption of stored provider keys, session-token hashing,
rate limiting and security headers.

## 11. Changes to this notice

A change is notified in the same way as a change to the terms, with the same notice period,
and a new version requires acceptance.
```

### `docs/legal/SUBPROCESSORS.md`

```markdown
# Ponder: sub-processor and data-flow register

**Version:** 0.1-draft · **Date:** 2026-12-10 · **Status: DRAFT. NOT IN FORCE.**

> Part of the [Terms of Service](TERMS_OF_SERVICE.md) and the
> [Privacy notice](PRIVACY_NOTICE.md). Every transfer mechanism below is **[COUNSEL]** and
> must be confirmed against the recipient's current terms before publication.

This register lists every host outside this instance that Ponder's code contacts, or links
a User to. `tests/unit/test_subprocessor_register.py` fails when the code names an outbound
host that is absent from the table below, so the register cannot silently fall behind the
code.

**Direction** says who makes the request. `server` means the Ponder backend makes the
request and sends data. `browser` means the host appears as a link or an image in the
interface, and nothing is sent beyond what the User's browser sends when they follow it.
`install` means the request happens when Ponder is installed or when a model is first
loaded, and carries no User data.

| Host | Service | Direction | Data sent | Purpose | Region | Transfer mechanism | Terms |
|---|---|---|---|---|---|---|---|
| `api.anthropic.com` | Anthropic Claude | server | Search terms, passages of retrieved publications, the User's prompts, notes and instructions | Draft assessments, extract grounded statements, derive ratings | United States **[COUNSEL]** confirm | **[COUNSEL]** SCCs or an EU endpoint | https://www.anthropic.com/legal/commercial-terms |
| `www.ebi.ac.uk` | Europe PMC REST (EMBL-EBI) | server | Search queries, article identifiers | Find and retrieve open-access full texts | EU (United Kingdom) **[COUNSEL]** | **[COUNSEL]** adequacy decision for the UK | https://www.ebi.ac.uk/about/terms-of-use |
| `europepmc.org` | Europe PMC article pages | browser | Nothing beyond the request for the page | Link to the source article | EU (United Kingdom) | **[COUNSEL]** | https://europepmc.org/Help |
| `eutils.ncbi.nlm.nih.gov` | NCBI E-utilities | server | Taxonomy and publication queries, the NCBI API key where set | Resolve taxonomy terms and publication coverage | United States | **[COUNSEL]** | https://www.ncbi.nlm.nih.gov/home/about/policies/ |
| `www.ncbi.nlm.nih.gov` | NCBI web pages | browser, server | Taxonomy lookups; links shown to the User | Taxonomy resolution, source links | United States | **[COUNSEL]** | https://www.ncbi.nlm.nih.gov/home/about/policies/ |
| `pubmed.ncbi.nlm.nih.gov` | PubMed article pages | browser | Nothing beyond the request for the page | Link to the source article | United States | **[COUNSEL]** | https://www.ncbi.nlm.nih.gov/home/about/policies/ |
| `doi.org` | DOI resolver | browser | Nothing beyond the request for the page | Link to the source article | International | **[COUNSEL]** | https://www.doi.org/the-identifier/resources/factsheets/ |
| `aopwiki.org` | AOP-Wiki public JSON endpoints and pages | server, browser | Entity identifiers | Read Key Event, Key Event Relationship and AOP structure; link to the source page | **[COUNSEL]** confirm | **[COUNSEL]** | https://aopwiki.org/info_pages/5 |
| `www.aopkb.org` | AOP Knowledge Base | browser | Nothing beyond the request for the page | Reference link, XML namespace identifier | **[COUNSEL]** | **[COUNSEL]** | https://aopkb.oecd.org/ |
| `aopwiki.cloud.vhp4safety.nl` | VHP4Safety AOP-Wiki mirror service | server | Entity identifiers | Alternative source for AOP-Wiki JSON | Netherlands (EU) | Not applicable, EU | **[COUNSEL]** confirm the service's terms |
| `www.oecd.org` | OECD web pages | browser | Nothing beyond the request for the page | Reference link to Handbook and guidance documents | International | Not applicable | https://www.oecd.org/termsandconditions/ |
| `huggingface.co` | Hugging Face model hub | install | Nothing about any User | Download the sentence-transformers embedding model on first use | United States | Not applicable, no personal data | https://huggingface.co/terms-of-service |
| `github.com` | GitHub | browser | Nothing beyond the request for the page | Link to the repository and to version information | United States | **[COUNSEL]** | https://docs.github.com/site-policy |
| `platform.claude.com` | Anthropic console | browser | Nothing beyond the request for the page | Link shown in the setup wizard, where a User obtains their own API key | United States | Not applicable | https://www.anthropic.com/legal/consumer-terms |
| `claude.ai` | Anthropic product page | browser | Nothing beyond the request for the page | Link in the About panel | United States | Not applicable | https://www.anthropic.com/legal/consumer-terms |
| `www.biomech.ulg.ac.be` | University of Liège, Biomechanics Research Unit | browser | Nothing beyond the request for the page | Partner logo link on the landing page | Belgium (EU) | Not applicable, EU | Institutional site |
| `www.giga.uliege.be` | University of Liège, GIGA Institute | browser | Nothing beyond the request for the page | Partner logo link on the landing page | Belgium (EU) | Not applicable, EU | Institutional site |
| `www.uliege.be` | University of Liège | browser | Nothing beyond the request for the page | Partner logo link on the landing page | Belgium (EU) | Not applicable, EU | Institutional site |
| `www.w3.org` | W3C | none | Nothing | XML and SVG namespace identifier in markup. No request is made. | Not applicable | Not applicable | Not applicable |

## Recipients that are not yet reachable

These are named so the register does not have to be rediscovered when the adapters land.
Nothing is sent to them by this version.

| Host | Service | Status |
|---|---|---|
| Google Gemini endpoints | LLM provider | Adapter planned after the first release (NL- tasks). Not called by this version. |
| OpenAI endpoints | LLM provider | Adapter planned after the first release (NL- tasks). Not called by this version. |
| ORCID | Identity provider | ORCID sign-in is specified and is not yet implemented. Add the host and the data exchanged when it ships. |

## Hosting

**[COUNSEL]** Name the hosting provider of this instance, the country the server sits in,
and the data-processing agreement in force with that provider. The deployment target is a
university virtual machine, and the entry cannot be completed before the Operator is named
(OD-24).
```

### `docs/exports/PROPOSAL_README_TEMPLATE.md`

```markdown
# Draft: the README that ships inside a submission-proposal export

**Status: draft text for NA-22. Not wired to any export.** The ZIP builders
(`backend/synthesis/aopwiki_page.py`, `backend/synthesis/aop_page.py`) do not read this
file. Adding it to the bundle is a behaviour change and belongs to the task that renames
the routes to `proposal.zip` and `proposal.html`.

---

## What this file is

You are reading an export produced by Ponder, an independent third-party tool for
AI-assisted weight-of-evidence assessment of Adverse Outcome Pathways.

**This is a proposal for a person to review and submit. It is not a submission, and it is
not an AOP-Wiki page.** Ponder has no write access to AOP-Wiki and never contacts it to
deposit anything.

Ponder is not part of AOP-Wiki, of the AOP Knowledge Base or of the OECD. Nothing in this
bundle has authoritative status, and no part of it has been reviewed or endorsed by any
of those bodies.

## What is in the bundle

| Path | What it holds |
|---|---|
| `proposal.htm` | The assessment, laid out for reading and printing. |
| `proposal_files/` | The stylesheet and images the page needs. Nothing is fetched from the network. |
| `proposal.xml` | The same content in AOP-Wiki XML, with a `vendor-specific` block carrying `status="proposal"` and a per-field origin map. |
| `origins.csv` | One row per field: the field, where its value came from, the AOP-Wiki snapshot release where it came from a snapshot, and the time it was read. |
| `README.md` | This file. |

## Where each value came from

Every field carries an origin. A field read from AOP-Wiki names the snapshot release it was
read from and keeps its CC BY-SA 4.0 licence and its attribution. A field drafted by the
language model names the model and the run. A field edited by a person names that person.
Read `origins.csv` before relying on any value.

Three fields are deliberately empty, because inventing them would misattribute the work:
`authors`, `point-of-contact` and `wiki-license`. Complete them yourself before submitting.

## Submitting this proposal

1. Read the whole proposal and check every statement against the source it cites. The
   assessment was drafted by a language model and can be wrong.
2. Complete `authors`, `point-of-contact` and `wiki-license`.
3. Sign in to AOP-Wiki and create or edit the entry through the wiki's own author
   interface, at https://aopwiki.org.
4. Transfer the content yourself. There is no import path from this bundle into AOP-Wiki,
   and this bundle is not a file AOP-Wiki accepts.
5. Follow AOP-Wiki's own guidance on authorship, status and review. Ponder's internal
   states, such as "checked in Ponder", carry no meaning there.

## Licence

Content derived from AOP-Wiki stays under CC BY-SA 4.0, is attributed to AOP-Wiki, carries
a link to the licence and carries the list of changes in `origins.csv`. An export of an
AOP sourced from AOP-Wiki is distributed under CC BY-SA 4.0 and is never marked all rights
reserved. Exports of Key Events and Key Event Relationships are CC BY-SA 4.0. The licence
of user-authored content is stated in the file itself.

Ponder, the software, is all rights reserved and is not distributed with this bundle.
```

### `tests/unit/test_retired_wording.py`

```python
"""Phase 4 (NA-22, NA-26, NH-01): phrases that have been withdrawn stay withdrawn.

Each phrase below was removed because it asserted something Ponder does not do.
A grep is the acceptance test the plan asks for; this file is that grep, run on
every suite so the phrase cannot come back unnoticed.

Scope: ``backend/`` and ``frontend/src``, excluding test files and fixtures, which
may quote a retired phrase deliberately.

Not retired: "no AOP-Wiki page" and "has no AOP-Wiki page". Those sentences say
that an entity authored in Ponder does not exist on aopwiki.org, which is true and
is the opposite of the claim being withdrawn.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
ROOTS = (ROOT / "backend", ROOT / "frontend" / "src")
SUFFIXES = {".py", ".ts", ".tsx", ".js", ".jsx"}

#: phrase -> why it was retired
RETIRED: dict[str, str] = {
    r"\breplica\b":
        "NA-22: an export is a proposal for human submission, never a replica of an "
        "AOP-Wiki page.",
    r"AOP-Wiki-ready":
        "NA-26: Ponder does not certify that anything is ready for AOP-Wiki.",
    r"matches AOP-Wiki KER page layout":
        "NA-26: the report order is Ponder's own, following Handbook section order.",
    r"export(ed)? as an AOP-Wiki page":
        "NA-22: the export is a submission proposal.",
    r"indirect by construction":
        "NH-01: non-adjacency is a topology fact, not a weaker-evidence fact.",
    r"carries no weight-of-evidence rating":
        "NH-01: a non-adjacent relationship is rated under the same rubric.",
    r"no rating policy for indirect linkage":
        "NH-01: the A-11 rating cap is withdrawn.",
}


def _sources() -> list[Path]:
    out: list[Path] = []
    for root in ROOTS:
        for p in root.rglob("*"):
            if p.suffix not in SUFFIXES or not p.is_file():
                continue
            parts = set(p.parts)
            if "__tests__" in parts or "__pycache__" in parts or "fixtures" in parts:
                continue
            if p.name.startswith("test_") or ".test." in p.name:
                continue
            out.append(p)
    return out


SOURCES = _sources()


def test_the_source_tree_was_found():
    """A path mistake here would make every assertion below vacuous."""
    assert len(SOURCES) > 100


@pytest.mark.parametrize("phrase,reason", sorted(RETIRED.items()))
def test_retired_phrase_is_absent(phrase: str, reason: str):
    rx = re.compile(phrase, re.IGNORECASE)
    hits = []
    for p in SOURCES:
        for n, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if rx.search(line):
                hits.append(f"{p.relative_to(ROOT)}:{n}: {line.strip()[:110]}")
    assert not hits, f"retired phrase {phrase!r} is back. {reason}\n" + "\n".join(hits)
```

### `tests/unit/test_provider_claims.py`

```python
"""Phase 4 (NA-29): the providers the documents name equal the adapters that exist.

``backend.llm_provider.PROVIDERS`` is the registry of adapters that can actually
run. A current-facing document may name a provider that is in that registry as
something Ponder runs; it may name any other provider only as planned work. When
an NL- task registers a new adapter, this test fails until the documents are
updated, and that is its purpose.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from backend.llm_provider import PROVIDERS

ROOT = Path(__file__).resolve().parents[2]

#: provider name as it appears in prose -> registry key
KNOWN_PROVIDERS = {
    "anthropic": "anthropic",
    "claude": "anthropic",
    "gemini": "gemini",
    "openai": "openai",
    "gpt-4": "openai",
}

#: documents that describe what Ponder does now
CURRENT_FACING = [
    "README.md",
    ".env.example",
    "docs/ARCHITECTURE.md",
]

#: a paragraph naming an unregistered provider must say so in one of these words
PLANNED_WORDS = ("planned", "not called by this version", "after the first release")


def test_registry_is_not_empty():
    assert PROVIDERS, "no LLM adapter is registered"


def test_env_example_default_provider_is_registered():
    text = (ROOT / ".env.example").read_text(encoding="utf-8")
    line = next(ln for ln in text.splitlines() if ln.startswith("LLM_PROVIDER="))
    value = line.split("=", 1)[1].split("#", 1)[0].strip()
    assert value in PROVIDERS, (
        f".env.example defaults LLM_PROVIDER to {value!r}, which is not a registered "
        f"adapter {PROVIDERS}"
    )


@pytest.mark.parametrize("relpath", CURRENT_FACING)
def test_unregistered_providers_are_named_only_as_planned(relpath: str):
    text = (ROOT / relpath).read_text(encoding="utf-8")
    bad = []
    for para in text.split("\n\n"):
        low = para.lower()
        named = {key for word, key in KNOWN_PROVIDERS.items() if word in low}
        unregistered = named - set(PROVIDERS)
        if unregistered and not any(w in low for w in PLANNED_WORDS):
            bad.append(f"{sorted(unregistered)} in: {' '.join(para.split())[:160]}")
    assert not bad, (
        f"{relpath} names an adapter that is not registered {PROVIDERS}, without saying "
        "it is planned:\n" + "\n".join(bad)
    )
```

### `tests/unit/test_subprocessor_register.py`

```python
"""Phase 4 (NT-03): the sub-processor register covers every outbound host in the code.

The register in ``docs/legal/SUBPROCESSORS.md`` is part of the terms. A host that
the code contacts, or links a user to, and that the register does not list, is an
undisclosed data flow. This test fails in that case.

It does not check the other direction: the register may list a host the code does
not name yet, such as a provider whose adapter is planned.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCANNED = (ROOT / "backend", ROOT / "frontend" / "src", ROOT / "scripts")
SUFFIXES = {".py", ".ts", ".tsx"}
REGISTER = ROOT / "docs" / "legal" / "SUBPROCESSORS.md"

_URL = re.compile(r"https?://([A-Za-z0-9][A-Za-z0-9._-]*[A-Za-z0-9])")
_LOCAL = ("127.", "localhost", "0.0.0.0", "::1")


def _hosts_in_code() -> dict[str, str]:
    """host -> first file that names it."""
    found: dict[str, str] = {}
    for root in SCANNED:
        for p in sorted(root.rglob("*")):
            if p.suffix not in SUFFIXES or not p.is_file():
                continue
            if "__pycache__" in p.parts:
                continue
            for m in _URL.finditer(p.read_text(encoding="utf-8", errors="replace")):
                host = m.group(1).lower()
                if "." not in host or host.startswith(_LOCAL):
                    continue
                found.setdefault(host, str(p.relative_to(ROOT)))
    return found


def _hosts_in_register() -> set[str]:
    text = REGISTER.read_text(encoding="utf-8")
    return {m.group(1).lower() for m in re.finditer(r"`([a-z0-9][a-z0-9._-]*\.[a-z]{2,})`", text)}


def test_register_exists_and_lists_hosts():
    assert REGISTER.exists(), f"{REGISTER} is missing"
    assert len(_hosts_in_register()) >= 10


def test_every_outbound_host_is_registered():
    code = _hosts_in_code()
    registered = _hosts_in_register()
    missing = {h: where for h, where in code.items() if h not in registered}
    assert not missing, (
        "these hosts are named by the code and absent from "
        "docs/legal/SUBPROCESSORS.md:\n"
        + "\n".join(f"  {h}  (first seen in {where})" for h, where in sorted(missing.items()))
    )
```

### One-line change to a Phase 1 fixture

`frontend/src/fixtures/shape/aop_evaluation_record.json` was added by the Phase 1 patch and carried
the retired caveat verbatim at line 353. The value is now the new `NON_ADJACENT_CAVEAT` text, so the
shape fixture and the backend constant agree. It is one JSON string value; the file is otherwise
untouched and is not reproduced here.

---

## Reproducing this

```bash
tar xzf ponder_src_c74c6b7.tar.gz && cd ponder
git init -q . && git add -A && git -c user.email=a@b -c user.name=c commit -qm base
git apply --ignore-whitespace ponder_phase1_fixtures.patch.txt
git apply d_anchors.diff
# baseline: 899 passed, 21 skipped
git apply diff_1_doc_updater.patch
git apply diff_2_app_strings.patch     # optional, the aop-wiki-specialist's call
TMPDIR=/tmp PYTHONPATH=$PWD python -m pytest -q -p no:cacheprovider
# 914 passed, 21 skipped
cd frontend && npm ci && npm run typecheck && npx vitest run
# clean; 10 files, 99 tests passed
```
