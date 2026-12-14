# Ponder: legal and regulatory position for European and United States deployment
> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.

**Audit lane:** LS (legal, security and deployment readiness)
**Date of reading:** 2026-12-02
**Tree audited:** `/home/ladeira/Ponder`, working tree as at 2026-12-02 (233 paths ahead of git `ba415d1`: 62 modified, 4 deleted, 167 untracked)
**Companion report:** `DEPLOYMENT_SECURITY.md` (same lane; security findings are cited from there by identifier)

---

## ⚠ Standing caveat, which must not be removed, softened or moved

**This document is a reading of legal instruments against source code. It is not legal advice.**
It was prepared by a technical audit lane to give the University of Liege's data protection
officer and legal office a structured starting point: an inventory of what the software actually
holds and transmits, with file and line locators, set beside the obligations that may attach to
it. Every verdict below ("applies", "applies conditionally", "does not apply") is a hypothesis
for counsel to confirm or reject, not a determination. Three classes of question in particular
cannot be settled here and must go to a qualified lawyer:

1. whether Ponder falls inside the AI Act Article 2(6) scientific-research exclusion, and when it
   would leave it;
2. whether reproducing AOP-Wiki's stylesheet, logo and wordmark in an exported document is
   permitted by the CC BY-SA licence and by trade-mark law, which are separate questions;
3. whether and when any United States instrument reaches a service operated from Belgium.

No compliance determination, no risk acceptance and no sign-off follows from this document.
Where a remedy is proposed, it is proposed as engineering work whose legal sufficiency is for
the DPO and counsel to judge.

---

## 1. Scope and method

### 1.1 What this lane was asked to cover

Roadmap Part III (Legal and regulatory position, currently EU only), every L-prefixed item
(L-01 to L-11), the security half of topic 13, the security and readiness half of topic 16,
items P-10, O-01 to O-07, S-07 where its claims become legal exposure, and Part II. The United
States position was commissioned as new ground: the roadmap names no United States instrument
anywhere.

### 1.2 What I ran, and what I only read

This distinction is load-bearing and is kept throughout. The 2026-10-30 screening could execute
nothing on the backend because the project virtualenv's interpreter symlinks outside the granted
paths. That is still true (`/home/ladeira/Ponder/.venv/bin/python` resolves to
`/home/ladeira/.local/share/uv/python/cpython-3.12-linux-x86_64-gnu/bin/python3.12`, which is
not readable here), so I copied `backend/`, `tests/`, `schema/` and `pyproject.toml` into the
audit workspace and ran against a Python 3.11 interpreter with the declared dependencies
installed.

**Executed:**

| What | Command | Result |
|---|---|---|
| Lint, default rules | `ruff 0.17.6 check backend/` | 281 findings, including one `invalid-syntax` |
| Lint, security rules | `ruff check --select S backend/` | 27 findings (triaged in `DEPLOYMENT_SECURITY.md` §4) |
| Frontend dependency audit | `npm audit` on the committed `frontend/package-lock.json` | 10 advisories: 8 high, 2 moderate, over 160 resolved dependencies |
| Lockfile completeness | parsed `package-lock.json` against `package.json` | lockfileVersion 3, 0 declared-but-absent packages |
| Unit suite, collection | `pytest tests/unit --collect-only` | 444 tests collected, 32 modules error at import |
| Unit suite, security modules | `pytest tests/unit/test_route_policy.py tests/unit/test_auth.py tests/unit/test_accounts_e2e.py` | 25 passed, 1 failed, 75 errors |
| File modes and key presence on the live instance | `stat`, and a key-absent/present read of `data/settings.json` that printed lengths only | `data/settings.json` mode 0644 holding a 106-character `ANTHROPIC_API_KEY` and a 36-character `NCBI_API_KEY`; `data/causality.duckdb` mode 0644; `data/secret.key` mode 0600 |
| Database size | `ls -l data/` | `causality.duckdb` 413,413,376 bytes with a 1,285,197-byte `.wal` open |

**Read, not run:** every route handler, the policy table, the account store, the settings
manager, the retrieval client, the synthesis and export modules, `start.sh`, the CI workflow,
`notes.md`, `account_rights.md` and the roadmap itself. No pipeline was executed, no provider
call was made, no request was sent to Europe PMC or AOP-Wiki, and the live database was not
opened.

**Current authorities consulted, with dates.** The EU AI Act transparency position and the
United States accessibility position have both moved since the roadmap was written, so both were
re-checked against current sources in December 2026 and are dated in §4 and §5. The United States
privacy thresholds were checked against mid-2026 trackers. Where a source is a commentary and not
the instrument, that is said.

### 1.3 Relationship to the sibling lanes

A sibling lane audits the server architecture and process model. I rely on its findings for the
single-process, single-worker, single-writer shape of the deployment and do not re-derive it.
Where an obligation turns on that shape (Article 32 availability, the concurrency ceiling), I
cite the roadmap item (`O-03`, `O-04`) and state the legal consequence only. The reverse also
holds: the secrets, authentication, authorisation and exposure findings are mine, and the
architecture lane should take them as given.

---

## 2. The data inventory, established first

Everything in this report depends on what the software actually holds and transmits. The roadmap's
Part III §0 built this inventory from the schema and it is substantially correct; what follows
re-verifies it against the current tree, corrects four locators and adds two categories the
roadmap does not carry.

### 2.1 Personal data at rest

| Category | Where, with locator | Character |
|---|---|---|
| Account email, lower-cased, unique | `backend/store/accounts.py:176-195` (`users` DDL) | The only directly identifying field |
| Password material | `password_hash`, `password_salt`, `password_params` (`scrypt:16384:8:1`), `accounts.py:282-301` | A genuine memory-hard KDF, parameters stored beside each hash, constant-time comparison |
| Server-side sessions | `sessions` table, `accounts.py:197-205`; 14-day life (`_SESSION_DAYS = 14`, `accounts.py:48`); token in browser `localStorage` (`frontend/src/session.ts:46-51`) | `sessions.token` is a live bearer credential held in a database file at mode 0644 (see `LS-04`) |
| Stream tickets | `stream_tickets`, `accounts.py:218-223`; 15-minute life (`accounts.py:413`) | A purpose-scoped short-lived credential, deliberately separate from the session |
| Project membership and rights | `projects`, `project_members`, `rights_matrix_state`, `rights_capabilities`, `accounts.py:225-277` | Professional-context personal data |
| Provider API keys | `users.api_key_encrypted` (XOR keystream, `accounts.py:337-352`), `data/settings.json` (plaintext, mode 0644, observed), `sessions.api_key_ephemeral` (cleartext, `accounts.py:204`) | Not personal data as such, but Article 32 material and a direct financial exposure |
| Free text a user types | `user_validations.rationale`; expert-action text reaching the report | The principal route by which personal data can reach a prompt |
| Human validation decisions | `user_validations`, keyed to a **session string** and not to a user | Strong minimisation, and the scientific problem recorded as `D-06` |
| Evaluation content | `evaluations`, `grounded_statements`, `statement_bank` | Scientific content attributable to a project, and through the project to its members |

### 2.2 Third-party content at rest

| Category | Where | Licence recorded? |
|---|---|---|
| Cached full-text JATS bodies | `pmcid_cache (pmcid, jats_sha256, jats_xml, fetched_at)`, `backend/store/db.py:77-83` | **No licence column.** Confirms `L-02` |
| Article metadata | `ArticleMetadata.__slots__`, `backend/retrieval/epmc.py:167-181` | No licence slot |
| AOP-Wiki snapshot | `data/aop-wiki-snapshot.xml`, 51,986,317 bytes | CC BY-SA, read from the source, not recorded per record |
| AOP-Wiki presentation assets | `backend/synthesis/aopwiki_assets/` (Bootstrap 4.5.2, `application.css`, `logo.png`) | MIT header retained inside `bootstrap.min.css`; no NOTICE file. Confirms `L-01` |
| Grounding diagnostics | `/tmp/grounding_logs/grounding_<eval_id>_<timestamp>.json`, written by `backend/assessment/grounding_diagnostics.py:100-121` | **Not in the roadmap's inventory at all.** Holds 150-character previews of copyrighted full text and 300-character previews of raw model output. See `LS-10` |

### 2.3 What leaves the instance, and to whom

| Destination | What goes | Locator |
|---|---|---|
| Model provider (Anthropic) | Prompt content: paper full text, KER context, and any free text a user typed into a rationale or expert action | `backend/llm_provider.py` posts with `x-api-key` |
| Europe PMC | Search queries and full-text requests | `backend/retrieval/epmc.py:380-381`, `:460-461` |
| NCBI E-utilities | Search terms, taxonomy lookups | `backend/retrieval/pubmed_coverage.py:34, :94`; `backend/retrieval/taxonomy.py:20, :69` |
| AOP-Wiki | KER and KE identifiers, snapshot downloads | `frontend/src/links.ts`; `backend/api/settings_mgr.py` |
| Analytics, telemetry, third-party scripts | **Nothing.** No analytics, no telemetry, no third-party script in the frontend | Verified by grep |

### 2.4 What is not collected, which matters as much

No IP addresses, no user-agent strings, no server-set cookies, no analytics, no telemetry and no
third-party scripts. This is a genuine design choice and should be stated in the privacy notice as
one, because the absence of a consent banner on a public tool now reads as an oversight unless the
reason is given. One scoping correction to the roadmap's claim: the statement is true of the
*application's own stores*, and `uvicorn` writes an access log by default, so the notice should
say "the application records no IP address" and not "no IP address is recorded anywhere".

### 2.5 Two outbound identification gaps that are terms questions, not copyright questions

`backend/retrieval/epmc.py:380-381` and `:460-461` construct `httpx.Client(timeout=...)` and call
`.get(...)` with no `headers` argument, and no `User-Agent` string is set anywhere in `backend/`
(grep). `backend/retrieval/pubmed_coverage.py:94` does send `"tool": "ponder"` to E-utilities but
sends no `email`, which NCBI's usage policy asks for alongside the tool name. Identifying the
client is a condition the sources attach to automated access, and it is independent of whether the
mining itself is permitted. This is cheap to fix and belongs with `L-09`.

---

## 3. Obligation-by-obligation table

Columns as specified: instrument and article; jurisdictional trigger; applies to Ponder; what the
code does today with its locator; the gap; the remedy; the item identifier. Verdicts are
**Y** (applies), **C** (applies conditionally, with the condition named) and **N** (does not
apply, with the reason).

### 3.1 European Union

| Instrument and article | Jurisdictional trigger | Applies | What the code does today | Gap | Remedy | Item |
|---|---|---|---|---|---|---|
| GDPR Art. 4(7), establishment (Art. 3(1)) | Processing in the context of an establishment of a controller in the Union | **Y** | Accounts, sessions, projects and evaluations are stored; ULiege operates the instance | Controllership is not declared anywhere | Name ULiege as controller in the notice | `L-03` |
| GDPR Art. 5(1)(a) + Art. 6, lawful basis | Any processing of personal data by a controller | **Y** | No basis recorded | No basis identified; consent would be the wrong instrument for a tool a tester cannot use without processing | Record public-interest task (Art. 6(1)(e)) or legitimate interests (Art. 6(1)(f)) with the balancing test for the latter | `L-03` |
| GDPR Art. 13, transparency | Data collected from the data subject | **Y** | No privacy notice anywhere in the repository (checked at root: no `PRIVACY`, `TERMS`, `NOTICE` or `LICENSE`) | No notice, no DPO contact, no recipients list, no retention period | Notice reachable from the sign-in card (`LandingPage.tsx:299-325`) and the footer | `L-03` |
| GDPR Art. 30, records of processing | Controller with fewer than 250 employees still caught where processing is not occasional | **Y** | None | No Article 30 record | A short table in the repository beside the DDL it describes, so it stays current | `L-03` |
| GDPR Art. 28, processor | Any processor acting on the controller's instructions | **Y** | Prompts go to Anthropic; free-text rationale and expert-action text can reach them | No data processing addendum on file | Execute the provider's DPA; record its date | `L-04` |
| GDPR Arts. 44-49, transfers | Personal data transferred to a third country | **C**, conditional on any personal data actually reaching the provider. Given `user_validations.rationale` and expert-action text are free-text fields that reach prompts, treat as applying | No transfer mechanism recorded | No adequacy or SCC reference | Record the mechanism the provider operates; add a notice at the point of entry for rationale and expert-action fields | `L-04` |
| GDPR Art. 32, security | Any processing | **Y** | scrypt KDF, server-side revocable sessions, default-deny route policy: all good. Against that: provider key in plaintext in a 0644 file, session tokens in a 0644 database, cleartext key in `sessions.api_key_ephemeral`, encryption key inside the directory it protects, no login throttle, no TLS configuration, no security headers, no backup | Confidentiality, integrity *and* availability all deficient. Art. 32(1)(b) and 32(1)(c) are named explicitly in the Article | findings `LS-01` to `LS-07` in `DEPLOYMENT_SECURITY.md` §3, plus `P-10`, `O-02`, `O-01` | `P-10`, `O-01`, `O-02`, `LS-31`-`LS-34` |
| GDPR Art. 33, breach notification | Personal data breach | **Y** (the duty exists before any breach: the ability to notify within 72 hours must exist) | No incident-response procedure, no breach register, no contact path | `O-05` covers recovery, not notification | A one-page incident procedure naming who declares a breach, who contacts the DPO, and the 72-hour clock | `LS-25` (new) |
| GDPR Art. 5(1)(e), storage limitation | Any processing | **Y** | Only sessions expire (`accounts.py:197-205`, `:428-429`); nothing else has a retention or deletion path in `backend/store/` | No retention schedule, no end-of-pilot disposition | State a period per table; decide delete-or-anonymise before testers sign in | `L-05` |
| GDPR Arts. 15-20, data-subject rights | Any processing | **Partly met.** Access and portability: **not met**. Erasure: **partly built** | `DELETE /users/{user_id}` exists at `backend/api/admin.py:214-256` and removes `sessions`, `project_members` and `users` rows. No account-scoped export exists anywhere (grep over `backend/api/` for an export route returns nothing) | The roadmap records erasure as absent; it is not. Portability genuinely is | Build the export; document per table what erasure keeps and why | `L-06`, corrected |
| GDPR Art. 35, DPIA | Processing likely to result in high risk | **N** for a full DPIA on current facts (no special categories, no profiling of users, no automated decisions about people, small scale), **but the screening record is itself required** | No screening record | The decision exists only as a conclusion in the roadmap | One page against Art. 35(3) and the Belgian authority's list, countersigned by the DPO | `L-11` |
| ePrivacy Directive Art. 5(3) | Storing or accessing information on terminal equipment | **N** for a consent banner: the server sets no cookies and the session token lives in `localStorage` (`session.ts:46-51`), which is used for a service the user explicitly requested | None | State the reason in the notice so the absence of a banner reads as a choice | `L-03` |
| AI Act Art. 2(6), research exclusion | AI systems developed and put into service for the sole purpose of scientific research and development | **C**: defensible now for an invitation-only pilot; lost when an output feeds a regulatory submission, when a third party relies on a rating, or when the tool is offered as a service | No determination recorded | The determination does not exist in writing | Write it, date it, name the Article, name the trigger that would end it | `L-08` |
| AI Act Art. 4, AI literacy | Providers and deployers, since 2 February 2025 | **Y** (and it is in force now, whatever the Art. 2(6) answer, if Ponder is in scope at all) | The About panel carries two of the four standing statements (`AboutPanel.tsx:89-91`, `:154-157`); no limitations note for operators | No operator-facing limitations note | One short honest limitations note, shared with `S-07`'s constant | `L-08`, `S-07`, `P-24` |
| AI Act Art. 50(2), marking generated content | Providers of systems generating synthetic text, applicable since 2 August 2026 | **Y**, and see the correction in §4.1: the transitional relief to 2 December 2026 covered systems placed on the market **before** 2 August 2026, which Ponder was not | Reports, KER-page text and the AOP-Wiki XML carry no generation marker. `backend/synthesis/xml_builder.py` emits assessment prose with none; `aopwiki_page.py:365-371` carries a "Ponder draft" note that does not travel as machine-readable provenance | No marker, and no distinction between model output and human-validated output | A machine-readable provenance element naming system, model, run fingerprint and date, plus the human-validation state per statement | `L-07` |
| AI Act Art. 50(1), informing a person they interact with AI | Providers of systems intended to interact directly with natural persons | **C**: Ponder is a tool a researcher operates, not a conversational agent, so 50(1) is a weak fit; the disclosure is satisfied in substance by the About panel | Partly met | None material | Keep the About statement; no separate work | `S-07` |
| AI Act Annex III, high-risk | Listed use cases | **N**: no Annex III category fits an AOP evidence-appraisal tool. The Digital Omnibus deferral to 2 December 2027 is therefore not Ponder's date | n/a | n/a | Record the negative finding in the `L-08` determination so it is not re-litigated | `L-08` |
| AI Act Art. 5, prohibited practices | Listed practices | **N**: no biometric, emotion-recognition, social-scoring or manipulative practice | n/a | n/a | Record the negative finding | `L-08` |
| AI Act Ch. V, GPAI | Providers of general-purpose AI models | **N** for Ponder: these fall on Anthropic. Inherited only through the provider's terms | n/a | n/a | No action beyond `L-04` | `L-04` |
| DSM Directive (EU) 2019/790 Art. 3, TDM for research | Research organisations and cultural-heritage institutions carrying out TDM on lawfully accessible works | **Y**, and favourably: Art. 3 cannot be contractually overridden and permits retention for verification | Ponder downloads, caches and verbatim-quotes full text; no basis recorded | The basis is not written down, and the exception covers *mining*, not necessarily *redistribution* of quotes in an export | Record the basis and the conditions; capture per-article licence so the export can refuse a quote it may not redistribute | `L-09`, `L-02` |
| DSM Art. 4, general TDM | Anyone, subject to machine-readable reservation | **N** as the operative basis: Art. 3 is the better fit for a university research instance, and Art. 4's opt-out does not bind Art. 3 | n/a | n/a | State in the basis note which Article is relied on and why | `L-09` |
| AOP-Wiki CC BY-SA 4.0 | Use of AOP-Wiki content | **Y** | Snapshot ingested and displayed; `application.css` and `logo.png` inlined into every exported KER page (`aopwiki_page.py:409-416`, `:436-438`, `:339-349`) | No visible attribution in the interface, no NOTICE, share-alike not passed on to the user | Attribution in interface and exports; share-alike condition stated in the terms; and a decision on the logo, which is a trade-mark question separate from the licence | `L-01`, `L-10` |
| Copyright in bundled assets | Redistribution of third-party code | **Y** | `pyproject.toml:5-6` packages `backend`, which carries `aopwiki_assets/`; `bootstrap.min.css` retains its MIT header; no NOTICE, no LICENSE, no `license` field in `pyproject.toml:8-13` | Ponder's own code has no stated terms at all | LICENSE, NOTICE, `license` field, and a test asserting every asset is named in NOTICE | `L-01` |
| EU Web Accessibility Directive (EU) 2016/2102 and EN 301 549 | Websites and mobile applications of public-sector bodies | **C**: whether a research prototype on an institutional URL is inside scope is for the University. WCAG 2.1 AA (EN 301 549) is the standard either way | No form control has a programmatic label; a multi-minute run announces nothing to assistive technology; no narrow-viewport layout; AOP mark contrast unmeasured | Four known defects | `P-13`, `P-14`, `P-20`, `P-27` | `P-13`, `P-14`, `P-20`, `P-27` |
| Belgian implementation | Controller is a Belgian public research institution | **Y** | n/a | n/a | Supervisory authority is the Data Protection Authority; first route is the University's DPO, who should see `L-03` to `L-06` and countersign `L-11` | `L-03`-`L-06`, `L-11` |
| Contract: Europe PMC and NCBI terms | Automated access to the services | **Y**, and independent of copyright | No `User-Agent`, no contact `email`; `tool=ponder` is sent to E-utilities only (`pubmed_coverage.py:94`) | Client is not identified to the source as its policy asks | Set a `User-Agent` naming the tool and a contact address; add `email` to E-utilities calls | `LS-19` (new) |

### 3.2 United States

Every verdict here turns on a jurisdictional trigger, and in most cases the trigger is not met by
a research instance operated from Belgium. That is the finding, and it is a useful one: the
United States surface is small, but it is not empty, and the parts that do bite (FTC Act Section 5
on claim honesty, copyright, contract) bite hardest on exactly the areas the roadmap already has
items for.

| Instrument and article | Jurisdictional trigger | Applies | What the code does today | Gap | Remedy | Item |
|---|---|---|---|---|---|---|
| CCPA/CPRA (Cal. Civ. Code §1798.100 et seq.) | A for-profit "business" doing business in California that meets one of: gross revenue above the inflation-adjusted threshold (about USD 26.6 million for 2026), buying/selling/sharing the personal information of 100,000+ California consumers or households, or deriving 50%+ of revenue from selling or sharing personal information | **N** | Invitation-only accounts, admin-created (`auth.py:214-239`), tens of users | None | None. Record the negative finding so it is not re-asked | `LS-22` (new) |
| State comprehensive privacy laws (24 states as at mid-2026: VA, CO, CT, UT, TX, OR, MT, IA, DE, NJ, TN, MN, MD, RI, IN, KY, NE, NH, FL, OK, AL and others) | Generally: conducting business in the state or targeting its residents, **and** processing the personal data of a threshold number of that state's consumers in a year. Thresholds run 25,000 to 100,000 consumers; the lowest are around 10,000 to 35,000 (Delaware, Montana, Connecticut from 1 July 2026, Rhode Island, Maryland, Alabama) | **N** on two independent grounds | (a) No threshold is approached at pilot scale. (b) In most of these statutes "consumer" is defined as an individual acting in a personal or household context and expressly excludes someone acting in an employment or commercial context, which is what every Ponder user is | None | None at pilot scale. The trigger to revisit is a public instance with tens of thousands of United States accounts, which is also the `L-08` AI Act trigger | `LS-22` |
| Nonprofit and research exemptions in the state laws | Varies: most states exempt nonprofits entirely (Indiana, Kentucky, Utah, Oklahoma, Tennessee); Colorado, Oregon and New Jersey do not. Several exempt data processed under the Common Rule or for public-interest research | **C**, and secondary | Not reached, because no threshold is met | None | Note in the determination that the exemptions are a second line of defence and not the first | `LS-22` |
| HIPAA (45 CFR Parts 160, 164) | A covered entity (health plan, clearing house, provider transmitting in electronic standard transactions) or its business associate, handling protected health information | **N** | Ponder holds no patient data, no clinical record and no individually identifiable health information. Its subject matter is published toxicological literature | None | Record the negative finding. Revisit only if Ponder ever ingests clinical or patient-level data | `LS-22` |
| COPPA (15 U.S.C. §§6501-6506) | Operator of a website or online service directed to children under 13, or with actual knowledge of collecting from them | **N** | Accounts are created by an administrator for named researchers | None | Record; and state a minimum age in the terms as a cheap closure | `L-10` |
| FTC Act Section 5 (15 U.S.C. §45), unfair or deceptive acts | An entity in or affecting United States commerce. A foreign entity is reachable where its conduct causes reasonably foreseeable injury in the United States | **C**, conditional on Ponder being offered commercially or to United States users in a way that amounts to commerce. For a free research pilot the trigger is weak, **but the underlying discipline is the one Ponder most needs anyway** | This is where the roadmap's claim-honesty items become legal exposure. Live examples found in the tree: `app.py:1420`, `:1526`, `:1643`, `:1650`, `:1661` attribute the H/M/L rubric to "Becker Table 1, verbatim" after `becker_rubric.py` was deleted and the descriptors moved to Handbook constants (`H-19`); `app.py:1733-1734` documents `abstract_screened` as an LLM screening pass while `app.py:3453-3463` records that no abstract screening is applied and `screen_articles_for_relevance` has zero production callers (`R-30`); no Ponder surface states that its ratings have never been benchmarked against a reference set (`P-24`) | A tool that describes a stage it does not perform, and attributes a rubric to a source it no longer uses, is making claims about AI capability that the implementation does not support. Under Section 5 that is the textbook shape of a deceptive claim about an AI product, and the Commission has brought exactly this kind of case | Treat `H-19`, `R-30`, `S-07` and `P-24` as a single claim-honesty gate, not as four documentation chores. The remedy is already specified in those items; what this report adds is that they carry legal weight in a United States-reachable deployment | `H-19`, `R-30`, `S-07`, `P-24` |
| ADA Title II (42 U.S.C. §12131; 28 CFR part 35 subpart H, §§35.200-35.205) | A **public entity**: a state or local government, or an instrumentality of one, which includes United States public colleges and universities. The 2024 final rule sets WCAG 2.1 Level AA; an interim final rule published 20 April 2026 moved compliance to 26 April 2027 for entities serving 50,000 or more and 26 April 2028 for smaller entities and special districts | **N**: the University of Liege is a Belgian institution and not a United States state or local government entity | n/a | None | Record. **But:** if a United States public university deploys or co-hosts an instance, that university's own Title II duty attaches to it, and its procurement will ask for a conformance report. WCAG 2.1 AA is already the EN 301 549 standard, so one body of work satisfies both | `P-13`, `P-14`, `P-20`, `P-27` |
| ADA Title III (42 U.S.C. §12181) | A private entity operating a place of public accommodation. Circuit courts are split on whether a web-only service without a physical nexus qualifies | **N** on current facts, **C** if Ponder is ever offered as a commercial service with a United States nexus | n/a | None now | Record the condition. Do not treat the circuit split as a reason to defer accessibility work, which is required in the EU regardless | `P-13`, `P-14` |
| Rehabilitation Act Section 508 (29 U.S.C. §794d) | Electronic and information technology **developed, procured, maintained or used by a United States federal agency**. The standard is 36 CFR part 1194, which incorporates WCAG 2.0 AA | **C**, conditional on a United States federal agency procuring or deploying Ponder, or funding its development such that the funding instrument imposes 508 | No accessibility conformance report exists; four WCAG defects are open | No VPAT or ACR | Produce an Accessibility Conformance Report once `P-13`, `P-14`, `P-20` and `P-27` land. This is the artefact a federal procurement asks for, and it is also useful to EU procurement | `P-13`, `P-14`, `P-20`, `P-27`, and `LS-23` (new) |
| Section 504 of the Rehabilitation Act | Recipients of United States federal financial assistance | **C**, conditional on United States federal funding of the project | n/a | n/a | Record the condition | `LS-23` |
| United States copyright, 17 U.S.C. §106 and §107 fair use | Reproduction of copyrighted works with a United States nexus (United States-hosted copy, United States-directed distribution) | **C**, and this is **the material divergence from the EU position**. See §6 | Caches whole JATS bodies (`db.py:77-83`) and reproduces verbatim quotes in reports and exports, with no per-article licence recorded | There is no statutory TDM exception in the United States. The position rests on fair use, which is a defence assessed case by case, not a permission recorded in advance | Capture the per-article licence at fetch time, which converts a fair-use argument into a licence argument for the open-access majority, and let the export flag or refuse a quote it may not redistribute | `L-02`, `L-09` |
| DMCA §512 safe harbour | A service provider hosting user-posted material | **N**: Ponder hosts no user-uploaded third-party content. `P-08` (upload full-text PDFs) would change this | n/a | n/a | Revisit if `P-08` is built: a PDF upload path makes Ponder a host of user-supplied copyrighted material and brings a notice-and-takedown expectation with it | `P-08` |
| Contract: Europe PMC, PubMed and AOP-Wiki terms of use | Accepting the service's terms by using it. **Independent of copyright and of any statutory exception** | **Y**, in both jurisdictions | See §2.5: no `User-Agent`, no contact address, `tool=` on E-utilities only | The sources' identification and rate conditions are not met even though the technical rate handling is good (`epmc.py:157`, `:163`, `:425` implement backoff and retry) | Identify the client; keep to the stated rate policy; record which terms version was accepted and when | `LS-19` |
| Human-subjects research (45 CFR part 46, the Common Rule) and Belgian/EU equivalents | Research involving human subjects, defined as a living individual about whom an investigator obtains data through intervention or interaction, or identifiable private information | **N** for the assessment pipeline: the subject matter is published literature. **C** for any study *about the testers*: the moment Ponder's own users become the subject of a reliability or usability study, that study needs ethics review | `user_validations` records human accept/reject decisions keyed to a session (`D-06`). `S-04` plans to measure the reference's inter-rater reliability, and `S-03` an agreement design | **This is a real foreseeable trigger the roadmap does not name.** `S-03` and `S-04` are studies whose data are human judgements by identifiable researchers. Whether they need ethics approval is for the University's ethics board | Ask the ethics board before `S-03`/`S-04` are run, not after. `D-06`'s deliberate attribution of validations to users is what converts those records into human-subjects data, so the two decisions should be taken together | `LS-24` (new), `D-06`, `S-03`, `S-04` |
| FDA (21 CFR; Software as a Medical Device; 21 CFR part 11) | A device intended for diagnosis, cure, mitigation, treatment or prevention of disease; or electronic records submitted to FDA under a predicate rule | **N** for Ponder as built: it assesses causality in published AOP literature and makes no claim about an individual patient. **C** in one narrow and foreseeable way: if a Ponder output were ever included in a regulatory submission to FDA (an IND, an NDA, a TSCA or FIFRA package), the submitting sponsor inherits data-integrity expectations, and in some pathways 21 CFR part 11 expectations, for the record that output rests on | No part-11-grade audit trail: `user_validations` cannot say *who* validated anything (`D-06`); the run fingerprint stamps a `git_commit` four months stale with a `git_diff_sha256` that does not cover the untracked majority (`R-01`) | The AI Act Art. 2(6) research exclusion and the FDA boundary are **the same trigger seen from two sides**: both end when an output feeds a regulatory submission | State in the terms (`L-10`) that outputs are not fit for regulatory submission, and name the submission case as the trigger in the `L-08` determination. This is a disclosure remedy and not an engineering one | `L-08`, `L-10`, `D-06`, `R-01` |
| Export control (EAR, 15 CFR parts 730-774; ITAR) | Export of controlled technology or software | **N**, and dismissed briefly as instructed: Ponder is published-literature analysis software with no encryption functionality of its own beyond a SHA-256 keystream, no controlled technical data, and no dual-use application in the EAR's sense. Note that if `P-10` adopts `cryptography` the mass-market/publicly-available self-classification question is a formality and not a restriction | n/a | None | Record the negative finding in one line and do not revisit | `LS-22` |
| Brazilian LGPD (Lei 13.709/2018) | Processing carried out in Brazil, of data collected in Brazil, or offering goods or services to individuals in Brazil | **C**, conditional on Brazilian testers | Not addressed anywhere | **The owner's own backlog names this** (`notes.md:19`: "Data privacy statement (GDPR/LGPD if international users)") and the roadmap's Part III dropped it. LGPD's structure is close enough to the GDPR that an Article 13 notice plus a lawful basis substantially covers it, but the legal bases differ (LGPD Art. 7 has ten, including "research by a research body") and the ANPD is a separate authority | If any tester is in Brazil, extend the privacy notice to name the LGPD basis (Art. 7(IV), research by a research body, is the natural fit) and state whether a representative in Brazil is required | `LS-26` (new) |

---

## 4. The European position

### 4.1 Correction: the AI Act Article 50 date, and why the roadmap's framing is now wrong twice

The roadmap's Part III §2 and item `L-07` both rest on this sentence: "Article 50(2) received a
grace period ending **2 December 2026** ... Article 50 is [Ponder's date], and it is five weeks
away." Checked against current sources in December 2026, two things are wrong with that framing.

**First, the date has passed.** The roadmap was written on 2026-12-01 against a screening of
2026-10-30, and the "five weeks away" phrasing survived from the October text. As at 2026-12-02
the date is yesterday.

**Second, and more consequentially, the transitional relief never covered Ponder.** The
Article 50 transparency obligations became applicable on **2 August 2026**, in force since then.
The transitional arrangement running to 2 December 2026 applies to AI systems **placed on the
market before 2 August 2026**. Ponder has not been placed on the market at all: it has no public
URL, no users outside the owner, and no release. A system first made available on or after
2 August 2026 has **no transitional relief** and must comply from the day it is placed on the
market. The Commission published interpretive guidelines on Article 50 in July 2026, with the
marking and detection guidance that accompanies them.

The practical consequence is a change of character, not of urgency. `L-07` is not a deadline item
that has slipped; it is a **launch-gate item**. Marking generated content is a condition of the
first public release, in the same category as `L-01` and `L-03`, and it cannot be deferred past
the URL by waiting for a date. That is a modest strengthening of the roadmap's own sequencing,
which already placed `L-07` fourth.

**Recommended wording for the roadmap, replacing the dated sentence:**

> Article 50's transparency obligations have applied since 2 August 2026. The transitional
> arrangement to 2 December 2026 covered systems placed on the market before that date and does
> not cover Ponder, which has not been placed on the market. The duty therefore attaches on the
> day the first public instance is made available, with no transitional period. Confirm with the
> legal office whether the Article 2(6) research exclusion removes the duty entirely; `L-08` is
> the determination that answers it, which is why `L-08` should be written before `L-07` is
> implemented and not after.

### 4.2 The Article 2(6) determination should be written first

The roadmap sequences `L-08` sixth, after `L-07`. That ordering is inverted. `L-08` decides
whether Article 50 applies at all. Writing it first costs a page and may remove `L-07` from the
critical path entirely; writing it sixth means implementing `L-07` without knowing whether it is
required. The determination is cheap and it frames everything else, so it should be item 1 or 2.

The determination should state, at minimum:

1. the role Ponder occupies (provider, deployer, or outside scope under Art. 2(6)), and the
   grounds;
2. that no Annex III category fits, so the deferral to 2 December 2027 is not Ponder's date;
3. that no Article 5 prohibited practice is engaged;
4. that GPAI obligations fall on the model provider;
5. **the trigger that would end the exclusion**, named concretely: an assessment submitted to
   AOP-Wiki for curation, an assessment cited in a regulatory submission, a third party relying
   on a rating, or the tool being offered as a service and not as an experiment. Contributing to
   AOP-Wiki is the project's stated goal, so this trigger is foreseeable and the determination
   must say what happens when it fires.

Note the convergence worth recording: **this trigger and the FDA boundary in §3.2 are the same
event.** An output entering a regulatory submission simultaneously ends the AI Act research
exclusion and brings the submitting sponsor's data-integrity expectations to bear on Ponder's
provenance. One sentence in the terms (`L-10`) addresses both.

### 4.3 Where the code is already good, and should say so

Three things in the tree are better than a reviewer would expect and are worth stating in the
notice, because an unexplained good choice reads as an accident:

1. **Data minimisation is real, not aspirational.** No IP logging, no cookies, no analytics, no
   telemetry, no third-party scripts. `user_validations` is keyed to a session and not to a user,
   which is minimisation taken further than most tools manage.
2. **Authorisation is server-side and default-deny.** `backend/api/policy.py` carries 79
   classified routes and `policy_for` returns `None` for an unclassified one, which
   `auth.py:470-478` refuses with HTTP 500 and a message naming the route. A non-member gets 404
   and not 403 (`auth.py:542-546`), so the API is not an existence oracle. This is the correct
   design and it is tested (`tests/unit/test_route_policy.py`).
3. **Passwords use a genuine KDF with its parameters stored beside each hash**
   (`accounts.py:282-301`), compared in constant time, and the login response does not
   distinguish an unknown address from a wrong password (`auth.py:264-267`).

Against these, see `DEPLOYMENT_SECURITY.md`: the Article 32 defects are real and several are
worse than the roadmap records.

### 4.4 The TDM position, stated precisely

For a Belgian public research organisation mining lawfully accessible content, Article 3 of
Directive (EU) 2019/790 is the right basis and it is a strong one: it cannot be contractually
overridden, and it permits retention of copies for the purposes of scientific research, including
verification of results. That last clause is what makes `pmcid_cache` lawful as a cache.

Two boundaries the basis note must state, because the roadmap states one and not the other:

- **The exception covers mining, not redistribution.** A verbatim quote reproduced in an export
  that leaves the institution is a communication to the public, not a mining act. The export is
  governed by the source article's own licence, which is exactly why `L-02` (capture the licence
  at fetch time) is a prerequisite to circulating exports, and why it should be promoted from P2.
- **Article 3 is available to the research organisation, not to its users.** If a tester at
  another institution downloads an export containing a quote, their onward use is theirs. The
  terms (`L-10`) should say so.

### 4.5 The AOP-Wiki share-alike boundary

Three distinct questions get conflated and should not be:

1. **Content.** AOP-Wiki text is CC BY-SA. Ponder adapts it, so share-alike binds the adapted
   content and must be passed to the user in the terms.
2. **Software.** A share-alike obligation on content says nothing about the licence of the
   software that reads it. Ponder's own LICENSE is a free choice.
3. **Trade mark.** `aopwiki_page.py:413-416` base64-inlines `logo.png` and `:339-349` renders it
   in a navbar, so every exported KER page is an AOP-Wiki-marked document containing
   model-written prose. A CC BY-SA licence on content does not license a mark, and the AI Act
   Article 50 marking duty makes the combination sharper: an unmarked, AOP-Wiki-branded,
   model-authored page is the single most exposed artefact Ponder produces. **This is the one
   legal question in this report I would put to counsel first**, and `L-01`'s own text correctly
   declines to rule on it.

---

## 5. The United States position

### 5.1 Two deployment shapes, analysed separately as instructed

**Shape A: operated from a European university, reachable by United States users.** This is the
realistic near case. The analysis is in §3.2 and the summary is short: **no United States
instrument applies on current facts.** The privacy statutes fail on thresholds and on the
"consumer" definition; HIPAA and COPPA fail on subject matter; ADA Title II fails because ULiege
is not a United States public entity; Section 508 fails because no federal agency is procuring;
export control does not engage. Two things remain live and neither is a privacy statute:

- **FTC Act Section 5** is conditional on commerce but its discipline is the right one regardless,
  and it attaches to claims Ponder currently makes in its own documentation that the engine does
  not perform (`H-19`, `R-30`). This is the United States instrument most worth taking seriously,
  and the work is already in the roadmap.
- **Contract** with Europe PMC, PubMed and AOP-Wiki binds in both jurisdictions and is currently
  unmet in the small way described in §2.5.

**Shape B: a United States-hosted instance.** Hosting in the United States changes four things
and only four:

| Changes | Does not change |
|---|---|
| **Copyright basis.** The DSM Article 3 exception does not travel. A United States-hosted cache of full-text articles rests on fair use, a defence assessed case by case, not a recorded permission (§6) | Privacy thresholds: still not met at pilot scale |
| **GDPR transfers.** The instance itself becomes a third-country transfer of the account data, needing a Chapter V mechanism between ULiege and the host | HIPAA, COPPA, FDA: still not engaged |
| **State privacy exposure begins to accrue** against the thresholds, from zero | ADA Title II: still not a United States public entity |
| **Section 508 becomes reachable** if the host is a federal agency or a federally funded facility | The AI Act still applies, because ULiege remains the provider placing the system on the Union market |

The recommendation is plain: **do not host in the United States.** A European instance keeps the
Article 3 TDM exception, avoids the Chapter V transfer for the account data, and loses nothing.
If a United States collaborator needs an instance, give them a separate instance under their own
institution's control and their own legal analysis, and do not extend Ponder's over it.

### 5.2 Accessibility: the trigger that is actually likely

The ADA Title II rulemaking does not reach ULiege, but it reaches every United States public
university that might co-host, mirror or procure Ponder, and those institutions have compliance
dates of 26 April 2027 (serving 50,000 or more) and 26 April 2028 (smaller entities), under the
interim final rule published 20 April 2026. Their procurement will ask for an Accessibility
Conformance Report against WCAG 2.1 AA. Since EN 301 549 points at the same standard for a Belgian
public-sector body, the four open accessibility items (`P-13`, `P-14`, `P-20`, `P-27`) are the
whole of the work in both jurisdictions, and an ACR is a one-day artefact once they land. That is
the practical shape of the United States accessibility position: not an obligation on Ponder, but
a procurement gate on anyone who wants to use it.

### 5.3 Human-subjects research: the gap neither Part III nor topic 14 names

`S-03` (specify the agreement design) and `S-04` (measure the reference's own inter-rater
reliability) are studies in which the data are human judgements made by identifiable researchers.
`D-06` proposes to attribute validations to users deliberately, which is correct for the science
and which converts `user_validations` from pseudonymous records into identifiable research data
about people. Whether that combination needs ethics review is for the University's ethics board
and not for this report, but **the question must be asked before the study is run**, because
approval cannot be granted retrospectively for data already collected. The roadmap treats `D-06`,
`S-03` and `S-04` as scientific items with no ethics dimension. Adding one sentence to each is the
entire remedy.

---

## 6. The differences that matter

Three divergences change what Ponder should do, and the first is the one the brief singles out.

### 6.1 TDM exception against fair use: the material divergence

| | European Union | United States |
|---|---|---|
| Instrument | DSM Directive Art. 3 | 17 U.S.C. §107 |
| Character | A **statutory exception**: a permission, recorded in advance, that the rightholder cannot contract away | A **defence**: assessed case by case, after the fact, on four factors |
| Who may rely on it | Research organisations and cultural-heritage institutions | Anyone, but nobody knows they may until a court says so |
| Retention of copies | Expressly permitted for verification of results | Factor-dependent; a retained full corpus is harder to defend than a transient one |
| Contractual override | Prohibited | Not prohibited: a publisher's terms can forbid what fair use would allow, and the contract governs |
| What it covers | Mining. Not redistribution of quotes | Both are factor-dependent; verbatim quotation in an output is a separate factor-three question |

**Why this is material and not academic.** The roadmap's `L-09` records a basis for mining and
treats the per-article licence (`L-02`) as a P2 refinement. Under the EU analysis that ordering is
defensible: Article 3 permits the cache, and the licence only matters at export. Under a United
States analysis the ordering reverses, because there is no exception to lean on and the
**licence is the strongest available argument**: an article under CC BY is redistributable as a
matter of licence and never needs a fair-use defence at all. Europe PMC's open-access subset is
not uniform (it mixes CC BY, CC BY-NC, CC BY-NC-ND and "free to read"), and `ArticleMetadata`
(`epmc.py:167-181`) has no licence slot, so Ponder today cannot tell a freely redistributable
quote from a restricted one.

**Consequence for the roadmap: promote `L-02` from P2 to P1** and make it a precondition for
circulating any export beyond the institution, in either jurisdiction. It is the one change in
this report that is cheap, improves the position in both legal systems at once, and also
discharges a FAIR expectation. It is my first recommendation in §9.

### 6.2 Privacy: a structural duty against a threshold duty

The GDPR attaches to the **first** record of personal data: one account email makes ULiege a
controller with nine duties. The United States state laws attach at **scale**: 25,000 to 100,000
consumers in a state, and most of them exclude professional-context individuals from "consumer"
entirely. The practical effect is that a GDPR-compliant research pilot is automatically compliant
with every United States state privacy law, and the reverse is false. **Build to the GDPR and the
United States privacy surface closes by construction.** Nothing in §3.2's privacy rows generates
any engineering work that §3.1 does not already generate.

### 6.3 Accessibility: a public-sector duty against an entity-type duty

The EU Web Accessibility Directive binds a public-sector body's website by virtue of what the body
is. The ADA binds by entity type (Title II for United States state and local government, Title III
for public accommodations) and Section 508 by procurement. For Ponder, the EU duty is the one that
may bite and the United States duties bite only through a partner or a procurement. The technical
standard is WCAG 2.1 AA in all of them, so there is one body of work and four roadmap items for
it. No divergence in practice.

---

## 7. Status calls on the existing roadmap items in my legal scope

| Item | Roadmap status | My call | Basis |
|---|---|---|---|
| `L-01` | 🔲 open, P0 | **Confirmed open, P0 correct** | No `LICENSE`, `NOTICE`, `COPYING` or `CITATION.cff` at the repository root (checked). `pyproject.toml:8-13` has no `license` field. `backend/synthesis/aopwiki_assets/` is present in the tree and packaged by `pyproject.toml:5-6`. The logo is an AOP-Wiki wordmark, viewed directly |
| `L-02` | 🔲 open, P2 | **Confirmed open; priority should rise to P1** | `pmcid_cache` DDL at `db.py:77-83` carries `pmcid, jats_sha256, jats_xml, fetched_at` and no licence column. `ArticleMetadata.__slots__` at `epmc.py:167-181` has no licence slot. Reason for promotion in §6.1 |
| `L-03` | 🔲 open, P0 | **Confirmed open, P0 correct** | No privacy notice, terms or policy file anywhere in the repository |
| `L-04` | 🔲 open, P0 | **Confirmed open, P0 correct** | Provider posting confirmed; `user_validations.rationale` is a free-text field reaching reports |
| `L-05` | 🔲 open, P1 | **Confirmed open** | Only `sessions` expires (`accounts.py:197-205`, `:428-429`); no scheduled deletion anywhere in `backend/store/` |
| `L-06` | 🔲 open, P1 | **Partly built, and the item's evidence is wrong on two counts** | Account deletion exists at `admin.py:214-256`. Export genuinely does not exist. See corrections 2 and 3 in §8 |
| `L-07` | 🔲 open, P0 | **Confirmed open, P0 correct, but re-characterise from deadline to launch gate** | No generation marker in `xml_builder.py` or `aopwiki_page.py`; see §4.1 |
| `L-08` | 🔲 open, P1 | **Confirmed open; should be sequenced ahead of `L-07`, not behind it** | No determination exists. Reason in §4.2 |
| `L-09` | 🔲 open, P1 | **Confirmed open, and under-specified**: it omits the source-terms limb (§2.5) | No basis note; no client identification to Europe PMC |
| `L-10` | 🔲 open, P1 | **Confirmed open; scope should widen** to carry the regulatory-submission disclaimer (§3.2 FDA row) and a minimum age | No terms file; `notes.md:15-20` records the same gap |
| `L-11` | 🔲 open, P2 | **Confirmed open, P2 correct** | No screening record. The substantive conclusion (no DPIA required) is sound on the schema I read |
| `P-24` | 🔲 open, P1 | **Confirmed open; carries FTC Section 5 weight** in a United States-reachable deployment | `AboutPanel.tsx:89-91` and `:154-157` carry two of the four statements; no benchmark-status statement anywhere in `frontend/src` |
| `S-07` | 🔲 open, P2 | **Confirmed open; priority understated given `P-24`'s P1 and the Art. 4 literacy duty** | `report.py:325-331` and `aopwiki_page.py:365-371` carry generic disclaimers only |
| `H-19` | 🔲 open, P1 | **Confirmed open; is a claim-honesty exposure, not a documentation chore** | `app.py:1420`, `:1526`, `:1643`, `:1650`, `:1661` all still pair "Becker" with "Table 1" or "descriptors" |
| `R-30` | 🟡 partial | **Confirmed partial; the live contradiction it names is still live** | `app.py:1733-1734` against `app.py:3453-3463` |

Status calls on the security and operations items (`P-10`, `O-01` to `O-07`, `P-21`) are in
`DEPLOYMENT_SECURITY.md` §5, to keep each item's call in one place.

---

## 8. Corrections to the record

| # | Item | The roadmap says | The tree shows |
|---|---|---|---|
| 1 | `L-06` | "`backend/store/accounts.py:319-361` provides set_password, set_email and session deletion only" | Those lines are `server_secret`, `encrypt_key` and `decrypt_key`. `set_password` is `backend/store/db.py:601`; `set_email` is `db.py:608`; `close_session` is `db.py:722`. `accounts.py` is 433 lines and contains no `set_password` |
| 2 | `L-06` | "no deletion path for an account and the evaluations attached to it ... no user-scoped export or account deletion exists in `backend/api/admin.py`" | `DELETE /users/{user_id}` exists at `backend/api/admin.py:214-256`, classified `admin` in `policy.py`, and deletes rows from `sessions`, `project_members` and `users`. It deliberately keeps `user_validations` as part of the assessment record and refuses while the user owns a project. The **export** half of the claim is correct: no account-scoped export exists anywhere |
| 3 | `L-02` | "`backend/store/db.py:65-69` (`pmcid_cache` stores `jats_xml` with only a fetch timestamp)" | The `pmcid_cache` DDL is at `db.py:77-83`, and it carries `jats_sha256` as well, from the re-keying migration at `db.py:327-338`. The substance (no licence column) is right |
| 4 | `L-07`, Part III §2 | "Article 50(2) received a grace period ending 2 December 2026 ... it is five weeks away" | The date has passed, and the transitional relief applies to systems placed on the market before 2 August 2026, which Ponder was not. See §4.1 for replacement wording |
| 5 | Part III §1 | "no IP addresses, no user-agent strings" | True of the application's own stores. `uvicorn` writes an access log by default and `start.sh:54` starts it with no logging configuration, so the claim should be scoped to the application |
| 6 | Part III §0 | The inventory table | Omits `/tmp/grounding_logs/`, written unconditionally on every run (`app.py:3627`, `:3687`; `grounding_diagnostics.py:20`, `:100-121`), holding full-text previews and raw model output outside the database, outside any backup and outside any retention schedule. Add a row |
| 7 | Part III §4 | Lists ePrivacy, Belgian implementation, research integrity and accessibility under "Other instruments" | Omits LGPD, which the owner's own backlog names at `notes.md:19`, and omits any incident-response or Article 33 breach-notification duty |
| 8 | `O-01` | "data/causality.duckdb is 396 MB" | 413,413,376 bytes as at 2026-12-02, with a 1,285,197-byte `.wal` open. The 396 MB figure was correct on 2026-10-30 |
| 9 | `L-11`, `L-03` | Cite `accounts.py:177-196` and `:177-279` for the users and accounts schema | The `users` DDL is `accounts.py:176-195` and the accounts DDL block runs `accounts.py:176-277`. A one-line shift; noted so the next reader is not confused |

Corrections 10 to 16, which concern `P-10`, `O-02`, `R-36` and `R-50`, are in
`DEPLOYMENT_SECURITY.md` §6.

---

## 9. What is missing from the roadmap, in my legal scope

1. **The entire United States position.** Established centrally and supplied here as §3.2, §5 and
   §6.
2. **Brazil / LGPD.** The owner recorded it at `notes.md:19`; Part III dropped it. One paragraph
   closes it if any tester is in Brazil.
3. **GDPR Article 33 breach notification.** `O-05` covers recovery. Nothing covers who declares a
   breach, who tells the DPO, and the 72-hour clock.
4. **Human-subjects and research-ethics boundary** on `S-03`, `S-04` and `D-06`.
5. **Source terms as a constraint distinct from copyright.** `L-09` conflates the two; the client
   is not identified to Europe PMC at all.
6. **The FDA / regulatory-submission boundary** as the same trigger as the AI Act research
   exclusion.
7. **A minimum age and a no-regulatory-use statement** in the terms.
8. **An SBOM or provenance record for the wheel** that bundles third-party assets. `L-01` asks for
   a NOTICE, which is the licence half; the inventory half (what version, retrieved when, from
   where) is also what a dependency-vulnerability process needs.
9. **No pre-launch legal sign-off gate.** Part II's ten-item path lists `L-01`, `L-03`, `L-07` and
   `L-10` but has no step at which the DPO and the legal office actually sign. Release gate G5
   should carry it.

---

## 10. New items, in the roadmap's form

Identifiers carry the `LS` lane tag and are to be renumbered centrally.

- **[LS-19] Ponder does not identify itself to Europe PMC or to NCBI** · P1 · S · 🔲 open
  *Problem:* `backend/retrieval/epmc.py:380-381` and `:460-461` build `httpx.Client(timeout=...)`
  and call `.get(...)` with no `headers` argument, and no `User-Agent` is set anywhere in
  `backend/` (grep). `backend/retrieval/pubmed_coverage.py:94` sends `"tool": "ponder"` to
  E-utilities but no `email`, which NCBI's usage policy asks for alongside the tool name.
  Identifying the client is a condition the sources attach to automated access, independent of
  whether the mining is permitted. The technical rate behaviour is good (`epmc.py:157`, `:163`,
  `:425`), so the gap is identification and not courtesy.
  *Change:* Set one `User-Agent` for every outbound research-service request, naming the tool, its
  version and a contact address, from a single constant. Add `email` to the E-utilities parameter
  set. Record in the `L-09` basis note which terms version was accepted and on what date.
  *Accept:* `tests/unit/test_outbound_identity.py` asserts that every `httpx` client constructed
  in `backend/retrieval/` carries a `User-Agent` header containing the tool name and a contact
  address, and that every E-utilities call carries both `tool` and `email`; a test fails if a new
  client is added without one.
  *Deps:* none · *Blocks:* `L-09`'s per-source terms clause

- **[LS-22] No determination exists that the United States instruments do not apply** · P1 · S · 🔲 open
  *Problem:* Part III is EU-only. A publicly reachable instance will be read by United States
  users, and the absence of any recorded analysis means the question gets re-asked by every
  reviewer, every collaborator and every procurement. The answer is favourable and short, which is
  exactly why it should be written down once.
  *Change:* Record a one-page determination covering CCPA/CPRA and the state comprehensive privacy
  laws (thresholds not met, and professional-context users are outside most statutes' "consumer"
  definition), HIPAA (no protected health information), COPPA (no users under 13, and state a
  minimum age in the terms), ADA Title II (ULiege is not a United States public entity), Section
  508 and Section 504 (conditional on federal procurement or funding), FTC Act Section 5
  (conditional on commerce, and cross-referenced to the claim-honesty items), DMCA §512
  (conditional on `P-08`), FDA (conditional on regulatory submission) and export control (does not
  apply). State the threshold or trigger that would change each verdict.
  *Accept:* The determination exists, is dated, names each instrument with its jurisdictional
  trigger and a verdict of applies / applies conditionally / does not apply, and names the event
  that would change each conditional verdict; it is reviewed on the same trigger as `L-08`.
  *Deps:* none · *Blocks:* G5

- **[LS-23] No accessibility conformance report, which is what a partner's procurement asks for** · P2 · S · 🔲 open
  *Problem:* `P-13`, `P-14`, `P-20` and `P-27` are the accessibility defects. What no item
  produces is the artefact that a United States public university's procurement, or an EU
  public-sector procurement, actually requests: a conformance statement against WCAG 2.1 AA. The
  United States Title II compliance dates of 26 April 2027 and 26 April 2028 mean any such partner
  will ask within the project's lifetime.
  *Change:* Once `P-13`, `P-14`, `P-20` and `P-27` land, produce an Accessibility Conformance
  Report against WCAG 2.1 AA (EN 301 549 for the EU, the same criteria for Title II), stating
  supported / partially supported / not supported per criterion with the evidence, and publish it
  beside the terms.
  *Accept:* The report exists, is dated, cites the test method per criterion, and is regenerated
  when any of `P-13`, `P-14`, `P-20` or `P-27` changes state.
  *Deps:* `P-13`, `P-14`, `P-20`, `P-27`

- **[LS-24] `S-03`, `S-04` and `D-06` are human-subjects studies with no ethics step** · P1 · S · 🔲 open
  *Problem:* `S-03` specifies an agreement design and `S-04` measures the reference's own
  inter-rater reliability. Both treat human judgements by identifiable researchers as data.
  `D-06` proposes to attribute validations to users deliberately, which converts
  `user_validations` from session-keyed pseudonymous records into identifiable research data about
  people. Whether that needs ethics review is for the University's board, and approval cannot be
  granted retrospectively for data already collected.
  *Change:* Before `S-03` or `S-04` is run, and before `D-06`'s attribution lands, ask the ethics
  board whether the study and the attribution require review, and record the answer with its date.
  If review is required, obtain it before the first rater's judgement is recorded. State in the
  privacy notice that validation decisions are attributed and for how long they are kept.
  *Accept:* A dated record of the ethics enquiry and its outcome exists; `D-06`'s attribution is
  not merged until that record exists; the privacy notice states the attribution and its retention
  period.
  *Deps:* `D-06` · *Blocks:* `S-03`, `S-04`

- **[LS-25] No incident-response procedure and no way to meet the 72-hour notification duty** · P1 · S · 🔲 open
  *Problem:* GDPR Article 33 requires notification of a personal data breach to the supervisory
  authority within 72 hours of becoming aware of it. The duty is to be *able* to do that, which
  needs a procedure, a declared decision-maker and a contact path, none of which exist. `O-05`
  covers recovery from a lost database, a full disk, a provider outage and a stuck job; it does
  not cover a disclosure. The exposures in `DEPLOYMENT_SECURITY.md` make this concrete and not
  theoretical: a leaked session token, a copied database file or a disclosed provider key each
  needs a decision about whether a notification is owed.
  *Change:* Write a one-page incident procedure: what counts as a suspected breach (name the
  specific cases: a copied `data/` directory, a disclosed provider key, an unauthorised account
  read), who declares one, who contacts the DPO and within what time, what is recorded, and who
  tells affected testers. Keep an incident register in the repository. Rehearse it once against a
  simulated session-token disclosure.
  *Accept:* The procedure exists, names a decision-maker and the 72-hour clock, lists the breach
  cases by name, and its rehearsal is recorded with a date; the incident register exists and is
  empty.
  *Deps:* `O-05`

- **[LS-26] LGPD is not addressed, though the owner's own backlog names it** · P2 · S · 🔲 open
  *Problem:* `notes.md:19` records "Data privacy statement (GDPR/LGPD if international users)".
  Part III dropped LGPD. Lei 13.709/2018 reaches processing that offers a service to individuals
  in Brazil, its legal bases differ from the GDPR's (Art. 7 lists ten, including research by a
  research body), and the ANPD is a separate authority. Given that the project's collaboration
  network includes Brazilian researchers, the trigger is plausible and not hypothetical.
  *Change:* Decide whether any tester will be in Brazil. If yes, extend the `L-03` notice with the
  LGPD basis relied on (Art. 7(IV), research by a research body, is the natural fit), the data
  subject's rights under Art. 18, and whether a representative in Brazil is required. If no,
  record that decision and the trigger that would reopen it.
  *Accept:* The `L-03` notice either names an LGPD basis or the determination records that no
  Brazilian data subject is in scope, with the trigger that would change it.
  *Deps:* `L-03`

- **[LS-27] The terms do not disclaim regulatory use, and nothing names the trigger that ends the research exclusion** · P1 · S · 🔲 open
  *Problem:* Two instruments turn on the same event: the AI Act Article 2(6) research exclusion
  ends, and an FDA or other regulatory data-integrity expectation begins, the moment a Ponder
  output is relied on in a regulatory submission. Ponder's provenance is not built for that: the
  run fingerprint stamps a `git_commit` four months stale with a `git_diff_sha256` that does not
  cover the untracked majority (`R-01`), and `user_validations` cannot say who validated anything
  (`D-06`). The honest response is a disclosure, not an engineering programme.
  *Change:* State in the terms of use (`L-10`) that Ponder outputs are a draft for expert
  adjudication, are not validated against a reference set, and are not fit for inclusion in a
  regulatory submission; and name the submission case in the `L-08` determination as the trigger
  that ends the Article 2(6) exclusion.
  *Accept:* The terms carry the sentence; the `L-08` determination names the trigger; a render
  test asserts the sentence appears in the terms and in both report renderers, sourced from the
  same constant as `S-07`'s statements.
  *Deps:* `L-08`, `L-10`, `S-07`

- **[LS-28] Release gate G5 has no legal sign-off step** · P1 · S · 🔲 open
  *Problem:* Part II's shortest defensible path lists `L-01`, `L-03`, `L-07` and `L-10` as items
  6 to 9, which is the drafting. It does not include the step where the DPO and the legal office
  read them and say yes. A privacy notice the DPO has not seen is an artefact and not a
  compliance position, and `L-11` explicitly requires the DPO's acknowledgement.
  *Change:* Add to gate G5 an explicit sign-off step: the DPO has read `L-03` to `L-06` and
  countersigned `L-11`, and the legal office has given a view on the AOP-Wiki mark question
  (`L-01`) and the Article 2(6) determination (`L-08`). Record both with dates.
  *Accept:* G5 cannot be marked met without two dated acknowledgements recorded in the compliance
  note.
  *Deps:* `L-01`, `L-03`, `L-08`, `L-11`

---

## 11. Strategies, with options and a recommendation

### 11.1 The lawful basis for the pilot

| Option | Cost | What it gives up | Depends on |
|---|---|---|---|
| **A. Public-interest task, Art. 6(1)(e)** (recommended) | Lowest: one paragraph, no balancing test to document, fits a public university's research mission | Needs a basis in Union or Member State law for the task, which for a Belgian public research institution is its own enabling legislation. The DPO confirms this, not the project | DPO confirmation that ULiege's research mission is the Art. 6(1)(e) task |
| B. Legitimate interests, Art. 6(1)(f) | Moderate: requires a documented three-part balancing test | Nothing substantive, but the test is a living document that must be revisited | A written balancing assessment |
| C. Consent, Art. 6(1)(a) | Highest and wrong | Fails on its own terms: a tester cannot withdraw consent and keep using the tool, which makes the consent non-freely-given and unreliable. The roadmap reaches the same conclusion | n/a |

**Recommendation: A, with B as the documented fallback** if the DPO declines the public-task
reading. Write B's balancing test only if A is refused; drafting both is waste.

### 11.2 Marking generated content (`L-07`)

| Option | Cost | What it gives up | Depends on |
|---|---|---|---|
| **A. Provenance element at the point of production, with per-statement validation state** (recommended) | S to M. A machine-readable element in the XML and in the report front matter naming system, model, run fingerprint and date, plus the human-validation state per statement | Nothing. Ponder already tracks validation state per statement and already stamps a run fingerprint, so it is unusually well placed to do this properly | `R-01`, because a fingerprint that describes the wrong code is a marker that lies |
| B. A visible banner only | S, hours | Fails the "machine-readable" limb of Art. 50(2), and fails precisely where it matters: the XML enters a database curated by other people, where a banner does not travel | Nothing |
| C. Flatten everything to "AI-generated" | S | Loses the distinction between model output and human-validated output, which is Ponder's central scientific claim. A marking that says a human-adjudicated passage is machine output understates the work and misleads the curator in the other direction | Nothing |

**Recommendation: A.** Note the dependency honestly: `L-07` is not fully discharged until `R-01`
lands, because the provenance element's value is the fingerprint, and today that fingerprint
describes a commit from four months ago.

### 11.3 Per-article licence capture (`L-02`, `L-09`)

| Option | Cost | What it gives up | Depends on |
|---|---|---|---|
| **A. Capture at fetch time and let the export refuse** (recommended) | S. Request `license` and `isOpenAccess` in the Europe PMC result fields, add both to `ArticleMetadata` (`epmc.py:167-181`) and to the manifest, render the licence beside each reference as the AOP-Wiki side already does (`aopwiki_page.py:189-195`) | Nothing. It improves the position in both jurisdictions at once and discharges a FAIR expectation | `R-05` for the manifest |
| B. Record the TDM basis only, defer the licence | Minimal | Leaves every export unauditable against its sources' terms, and leaves the United States position resting entirely on fair use with no licence argument available. This is the current roadmap ordering | Nothing |
| C. Refuse all verbatim quotation | S, and destructive | Guts the grounding claim, which is the thing Ponder does better than comparable tools | n/a |

**Recommendation: A, and promote `L-02` from P2 to P1.** This is the single highest-value legal
change in this report: it is small, it strengthens the EU and the United States positions
simultaneously, and it converts a defence into a permission for the open-access majority of the
corpus.

### 11.4 Where to host

| Option | Cost | What it gives up | Depends on |
|---|---|---|---|
| **A. European instance only** (recommended) | None beyond what is already planned | Nothing | Nothing |
| B. United States-hosted instance | Loses the DSM Art. 3 exception, adds a Chapter V transfer for the account data, starts the state-privacy threshold clock, and may bring Section 508 in through the host | Gains nothing a European instance does not provide | A fair-use analysis for the cache, and an SCC or adequacy mechanism |
| C. A separate instance under a United States collaborator's own institution | Their cost, their analysis | Ponder's own legal position is unchanged and uncomplicated | Their institution's own determination. Do not extend Ponder's analysis over it |

**Recommendation: A, with C as the answer to a United States collaborator who wants their own.**

### 11.5 Erasure and portability (`L-06`)

| Option | Cost | What it gives up | Depends on |
|---|---|---|---|
| **A. One export mechanism serving three duties** (recommended) | M, but amortised: the same mechanism discharges the Art. 20 portability duty, the `O-01` backup requirement and the `D-02` reproducible-derivation expectation | Nothing. The roadmap already notices this convergence and should act on it by building it once | `O-01`'s manifest format |
| B. Export built separately for GDPR | M, paid three times | Three mechanisms that will drift apart | Nothing |
| C. Erasure only, no export | S | Leaves Art. 15 and Art. 20 unmet, which is the half of `L-06` that is genuinely absent | Nothing |

**Recommendation: A.** Build the account-scoped export as a thin projection over the `O-01` export
machinery, and document per table what erasure keeps (the `user_validations` audit trail) and the
Art. 17(3)(d) research-purposes ground for keeping it.

---

## 12. The sequenced compliance path

### 12.1 The minimum set that must be true on the day a URL is shared

This is the answer to "what blocks the launch". Legal items only; the security minimum is in
`DEPLOYMENT_SECURITY.md` §9 and both must hold.

| Order | Item | Why it is in the minimum | Effort |
|---|---|---|---|
| 1 | `L-08` | Decides whether Article 50 and Article 4 apply at all. One page, and it frames items 3 and 4. Sequenced ahead of `L-07`, correcting the roadmap | S |
| 2 | `L-01` | Redistributing Bootstrap and AOP-Wiki assets with no LICENSE and no NOTICE. Hours of work. The AOP-Wiki mark question goes to counsel in parallel and does not block the LICENSE itself | S |
| 3 | `L-03` | Transparency, lawful basis and the Article 30 record. No public URL without a notice | S |
| 4 | `L-07` | Article 50(2) applies from the day of placing on the market, with no transitional relief (§4.1). The XML export is the acute case | S-M |
| 5 | `L-04` | Processor agreement and transfer basis, plus the point-of-entry notice on the rationale and expert-action fields | S |
| 6 | `L-10` + `LS-27` | Terms, prototype status, share-alike passed on, no-regulatory-use, minimum age | S |
| 7 | `S-07` + `P-24` | The four standing statements where a rating is read, plus the benchmark-status sentence. Also the Article 4 literacy artefact and the FTC Section 5 exposure | S |
| 8 | `LS-28` | The DPO and the legal office actually sign. Without this the preceding seven are drafts | S |

Items 1 to 8 are roughly one week of writing plus two signatures, and perhaps two days of
engineering in item 4. `L-02` at P1 (§11.3) should ride along with item 4, because item 4 touches
the export anyway.

### 12.2 The second wave, before testers accumulate data

| Order | Item | Why here and not in the minimum |
|---|---|---|
| 9 | `L-05` | Retention and end-of-pilot disposition. Must be decided before testers sign in, stated in the notice at item 3, and implemented soon after |
| 10 | `L-06` + `D-02` + `O-01` | One export mechanism, three duties (§11.5) |
| 11 | `L-09` + `LS-19` | The mining basis and client identification, before exports circulate |
| 12 | `LS-25` | The incident procedure, before there is data worth breaching |
| 13 | `L-11` | The DPIA screening record, which the DPO will ask for at item 8 and which is a page |
| 14 | `LS-22`, `LS-26` | The United States and Brazil determinations, which are negative findings worth recording once |
| 15 | `LS-24` | Before `S-03` or `S-04` is run, and before `D-06` merges |
| 16 | `LS-23` | After the four accessibility items land |

---

## 13. The limits of my verification

Stated plainly, because an audit that does not say what it could not check is not an audit.

1. **I am not a lawyer and this is not legal advice.** Repeated here deliberately. Every verdict
   in §3 is a hypothesis for counsel.
2. **I did not read `.env`.** It is masked in this environment as a character device
   (`crw-rw-rw- nobody nogroup 1,3`, which is `/dev/null`), so I cannot say what environment
   variables the live instance actually sets. In particular I **cannot confirm whether
   `PONDER_AUTH` is on**, which `notes.md` block A lists as a launch blocker, nor whether
   `PONDER_ADMIN_PASSWORD` is set. Both must be checked by the owner on the host.
3. **I did not open the live database.** All statements about what it contains come from the DDL
   in `accounts.py:176-277` and `db.py`, not from its rows. I therefore cannot say how many
   accounts, sessions or validations exist, nor whether any `sessions.api_key_ephemeral` is
   currently populated.
4. **No network call was made** to Europe PMC, NCBI, AOP-Wiki or the model provider, so every
   statement about what is transmitted is read from the request-construction code and not observed
   on the wire.
5. **The Article 50 and accessibility positions rest partly on secondary sources.** The AI Act
   dates, the Digital Omnibus amendment and the DOJ interim final rule were checked against
   commentary and summaries in December 2026, not against the Official Journal and the Federal
   Register themselves. The dates and the scope limb (placing on the market before 2 August 2026)
   were consistent across independent sources, but counsel should verify against the primary texts
   before the determination is signed.
6. **United States state privacy thresholds were taken from mid-2026 trackers.** The landscape is
   moving (Connecticut's amended threshold took effect 1 July 2026; further states have passed
   laws with 2026 and 2027 effective dates), so the numeric thresholds in §3.2 should be treated
   as illustrative of magnitude and not as a current citation. The conclusion, that a pilot of
   tens of accounts crosses none of them, is robust to any plausible movement.
7. **I did not assess the Handbook-fidelity, causality-framework or export-correctness claims.**
   Those are other lanes'. Where I treat a claim as an FTC Section 5 exposure (§3.2), I rely on
   the roadmap's own evidence for the claim being wrong (`H-19`, `R-30`) and verified only that
   the cited lines still read as the roadmap says they do.
8. **I did not assess the frontend beyond grep and targeted reads.** `frontend/src` is 66 files
   and 18,670 lines; I read `session.ts`, the policy-relevant parts of `AboutPanel.tsx` and
   `LandingPage.tsx` by line reference, and grepped the rest. The `innerHTML` finding in
   `DEPLOYMENT_SECURITY.md` is a grep result I did not trace to a specific untrusted input path.
9. **Belgian national implementation was not read.** The Belgian Data Protection Act's provisions
   on public-interest processing and on research exemptions are exactly where the lawful-basis
   recommendation in §11.1 could change, and I read none of them.
10. **Not assessed at this depth:** the Europe PMC, PubMed and AOP-Wiki terms of use documents
    themselves. I established from the code that the client does not identify itself, which is a
    condition those terms impose, but I did not read the current terms to confirm the specific
    clause or its version.

---

*End of `LEGAL_US_EU.md`. Companion: `DEPLOYMENT_SECURITY.md`.*
