# Ponder: licensing and data-governance decisions

**Prepared** 2026-12-10 · **Code state** commit `c74c6b7` · **Owner** Luiz Ladeira
**Purpose** a working document for two meetings, one with scientific colleagues and one with
institutional counsel and the Data Protection Officer. It is written to be marked up by hand and
returned for implementation.

> **This document is not legal advice.** It was written by a research-data-stewardship specialist
> and a science-communication specialist, neither of which is a lawyer. Every statement about what a
> licence permits or requires is a description of the usual reading of that licence, offered so that
> the meeting can start from a shared picture. The determinations belong to institutional counsel,
> the DPO and the technology-transfer office. Where an item crosses that line the entry says so.

> **Standing position, which this document does not ask you to change.** Ponder is **all rights
> reserved**. No `LICENSE` file exists at `c74c6b7`, and `README.md` line 55 already states the
> position in those words. Nothing in this document recommends committing a `LICENSE` file now.
> Committing one is the decision, so it waits for the answers the meetings produce.

---

## 0. How to use this document

Each entry has the same shape, so that you can skim the parts you already know.

| Field | What it holds |
|---|---|
| What it is | The asset or the question, in one or two sentences |
| Who owns it | You, a third party, or a user of a hosted instance |
| Current status at `c74c6b7` | What is true of the code today, with the file and line |
| Who must answer | **Counsel**, **DPO**, **TTO**, or **Owner alone** |
| Options | Every realistic option, each with a technical note and a plain-language note |
| Recommendation | Given where one is defensible; withheld where it is not, with the reason |
| Comment rule | Ruled space for your handwriting |

**Who must answer** uses four labels.

- **Owner alone**: an engineering decision with no legal content. You can take it today.
- **Counsel**: needs the institution's legal office or the technology-transfer office.
- **DPO**: needs the Data Protection Officer. These are not licence questions and they sit here
  because the same meeting answers both.
- **TTO**: technology transfer, which is where the commercialisation option is decided.

The plain-language note in every entry is written for a scientist colleague who is neither a lawyer
nor a software engineer. It carries the same facts as the technical note at a different level of
detail, and no entry depends on reading only one of the two.

The groups are ordered so that one meeting can cover one group.

| Group | Subject | Audience | Entries |
|---|---|---|---|
| A | The code licence | Counsel, TTO | A1 to A5 |
| B | Third-party text and data Ponder reproduces | Counsel | B1 to B7 |
| C | Content Ponder and its users produce | Counsel | C1 to C6 |
| D | Software dependencies | Owner alone, one item for Counsel | D1 to D5 |
| E | Personal data and the hosted instance | DPO, Counsel | E1 to E6 |
| F | Name, citation and repository identity | TTO, Owner alone | F1 to F4 |

---

## 1. Abbreviations and acronyms

Every abbreviation used anywhere in this document appears here. Plurals and hyphenated compounds of
these forms (`KEs`, `AOP-Wiki-derived`, `CPU-only`) are not listed separately.

Identifiers of the form `OD-07`, `NF-01`, `NH-07`, `NA-27`, `NS-06`, `NR-01`, `NM-05`, `NT-05`,
`NL-LIC-01`, `D-05`, `R-15` and `G6` are task and decision identifiers from
`docs/audit/2026-12-09/PONDER_REVISED_PLAN_2026-12-09.md`. `OD` marks an owner decision, `D` a
recorded decision, `G` a release gate, and the remaining prefixes are task series. Identifiers of
the form `A1`, `B4` and `C6` belong to this document.

| Short form | Expansion | One-line gloss |
|---|---|---|
| AGPL | Affero General Public License | The licence family of AGPL-3.0 |
| AGPL-3.0 | GNU Affero General Public License, version 3.0 | Copyleft whose obligations are triggered by network use |
| AO | Adverse Outcome | The endpoint of an AOP |
| AOP | Adverse Outcome Pathway | The structured causal description Ponder assesses |
| AOP-KB | AOP Knowledge Base | The OECD-hosted family of AOP resources, of which AOP-Wiki is one |
| AOP-Wiki | The AOP Wiki | The public AOP repository; its content is CC BY-SA 4.0 |
| AOPWikiRDF | The AOPWikiRDF project | A third-party RDF rendering of AOP-Wiki; code MIT, data CC BY-SA 4.0 |
| Apache-2.0 | Apache License, version 2.0 | A permissive licence with an express patent grant and a notice requirement |
| API | Application Programming Interface | The machine-facing routes of the backend |
| BM25 | Best Match 25 | A keyword ranking function used in Ponder's retrieval |
| BSD | Berkeley Software Distribution licence family | Permissive licences, mainly 2-clause and 3-clause |
| BUSL | Business Source License | A source-available licence that converts to open source after a set period |
| BY-SA | Attribution-ShareAlike | The Creative Commons term requiring adaptations to carry the same licence |
| CC | Creative Commons | The organisation and the licence family |
| CC BY 4.0 | Creative Commons Attribution 4.0 | Reuse permitted with attribution |
| CC BY-NC | Creative Commons Attribution-NonCommercial | Reuse with credit, commercial use excluded |
| CC BY-NC-ND | Creative Commons Attribution-NonCommercial-NoDerivatives | As above, and modified versions excluded |
| CC BY-SA 4.0 | Creative Commons Attribution-ShareAlike 4.0 | Reuse permitted with attribution, adaptations carry the same licence |
| CC0 | Creative Commons Zero | A public-domain dedication |
| CI | Continuous Integration | The automated build and test job that runs on every change |
| CLA | Contributor License Agreement | A document by which a contributor grants rights to the project |
| CPU | Central Processing Unit | Used here to mean a build without GPU libraries |
| CSS | Cascading Style Sheets | The styling language the frontend build emits |
| CSV | Comma-Separated Values | A tabular text format |
| CUDA | Compute Unified Device Architecture | NVIDIA's GPU computing platform |
| CycloneDX | The CycloneDX standard | One of the two common SBOM formats, with SPDX |
| DCO | Developer Certificate of Origin | A per-commit sign-off stating the contributor had the right to contribute |
| DOI | Digital Object Identifier | A persistent identifier for a document or dataset |
| DPO | Data Protection Officer | The institutional role that answers GDPR questions |
| DuckDB | The DuckDB database | The embedded analytical database Ponder stores evaluations in |
| EBI | European Bioinformatics Institute | Operator of Europe PMC and related services |
| EU | European Union | The jurisdiction GDPR applies in |
| FastAPI | The FastAPI framework | The Python web framework serving Ponder's API |
| GB | Gigabyte | Unit of memory or storage |
| GD 184 | OECD Guidance Document 184 | Revised Guidance on Adverse Outcome Pathways, ENV/JM/MONO(2013)6 |
| GDPR | General Data Protection Regulation | EU Regulation 2016/679 |
| GHCR | GitHub Container Registry | Where the plan proposes to publish images |
| GitHub | The GitHub platform | Where the repository and the CI jobs are hosted |
| GPL | General Public License | The copyleft licence family of GPL-3.0 and AGPL-3.0 |
| GPL-3.0 | GNU General Public License, version 3.0 | Copyleft triggered by distribution, without the network clause |
| GPU | Graphics Processing Unit | The hardware the NVIDIA components target |
| HB | Handbook | The OECD AOP Developers' Handbook, v2.8 here |
| HTTP | Hypertext Transfer Protocol | How the API is reached |
| IP | Intellectual Property | Copyright, trademarks and related rights |
| ISC | Internet Systems Consortium licence | A permissive licence equivalent in effect to MIT |
| JATS | Journal Article Tag Suite | The XML format Europe PMC serves full texts in |
| JSON | JavaScript Object Notation | A data interchange format |
| JSON-LD | JSON for Linked Data | A JSON serialisation carrying semantic context |
| KB | Kilobyte | Unit of file size |
| KE | Key Event | A node in an AOP |
| KEK | Key-Encryption Key | The key that protects stored user API keys |
| KER | Key Event Relationship | An edge between two KEs |
| LGPD | Lei Geral de Proteção de Dados | Brazil's data protection law |
| LLM | Large Language Model | The model that drafts ratings and narratives |
| Methods2AOP | The Methods2AOP publication and dataset | A CC BY 4.0 source for the methods catalogue |
| MIE | Molecular Initiating Event | The first KE of an AOP |
| MINERVA | The MINERVA platform (LCSB, University of Luxembourg) | Whose Terms of Service structure was used as a model for NT-01 |
| MIT | MIT licence | A short permissive licence |
| MPL | Mozilla Public License | The licence family of MPL-2.0 |
| MPL-2.0 | Mozilla Public License, version 2.0 | File-level copyleft; modified files stay open, surrounding code need not |
| NOASSERTION | SPDX value meaning no licence assertion is made | Used on metadata fields where the position is undecided |
| NOTICE | The attribution file Apache-2.0 and similar licences expect | Lists third-party components and their notices |
| NVIDIA | NVIDIA Corporation | Publisher of the CUDA components that arrive through torch |
| OCI | Open Container Initiative | The standard whose labels a container image carries |
| OECD | Organisation for Economic Co-operation and Development | Publisher of the Handbook and the guidance documents |
| ORCID | Open Researcher and Contributor ID | A persistent identifier for a researcher |
| OSI | Open Source Initiative | The body that approves licences as open source |
| PDF | Portable Document Format | The format of the OECD source documents and of exported reports |
| PEP | Python Enhancement Proposal | The Python specification series; PEP 639 is the one relevant here |
| PEP 639 | Python Enhancement Proposal 639 | Moved package licence metadata to the `License-Expression` field |
| PMC | PubMed Central | The archive behind Europe PMC |
| PMCID / PMID | PubMed Central ID / PubMed ID | Article identifiers stored with every quote |
| PolyForm | The PolyForm licence family | Source-available licences that restrict commercial use |
| PSF-2.0 | Python Software Foundation License 2.0 | The permissive licence of the Python standard distribution |
| PyTorch | The PyTorch library | The library the embedding model runs on; its package is `torch` |
| QU | Quantitative Understanding | One of the two rating axes Ponder produces |
| RDF | Resource Description Framework | The graph format of AOPWikiRDF |
| README | The README file | The repository's front-page description |
| REST | Representational State Transfer | The style of the Europe PMC and Ponder APIs |
| RO-Crate | Research Object Crate | A packaging convention for research data and its metadata |
| SBOM | Software Bill of Materials | A machine-readable list of every component and its licence |
| SPDX | Software Package Data Exchange | The standard vocabulary for licence identifiers |
| SSE | Server-Sent Events | How run progress reaches the browser |
| ToS | Terms of Service | The contract between the operator of a hosted instance and its users |
| TSV | Tab-Separated Values | A tabular text format |
| TTO | Technology Transfer Office | The institutional office that handles commercialisation and IP |
| URL | Uniform Resource Locator | A web address |
| Vite | The Vite build tool | The frontend bundler |
| VM | Virtual Machine | The host a deployed instance runs on |
| WoE | Weight of Evidence | The assessment Ponder performs |
| WSL | Windows Subsystem for Linux | The owner's development environment |
| XML | Extensible Markup Language | The format of the AOP-Wiki export and of Europe PMC full texts |
| XSD | XML Schema Definition | `reference/aop-wiki.xsd`, which validates the AOP-Wiki export |
| Zenodo | The Zenodo repository | Where a version DOI for software or data is minted |

---

## 2. What was measured, and three corrections to the earlier inventory

### 2.1 How the measurement was done

The dependency figures below were produced on 2026-12-10 by reading package metadata, in the conda
environment `ponder-test` (Python 3.12.16) for Python and in `frontend/package-lock.json`
(lockfileVersion 3) for npm. The source tree is the `c74c6b7` bundle. `node_modules` is absent from
that bundle, so the npm figures come from the lockfile, which records a `license` field for every
entry it holds.

### 2.2 Correction 1: the "76 packages with no licence metadata" figure does not hold

The earlier inventory reported 76 of 127 Python distributions as carrying no licence metadata at
all, and proposed a task to resolve them by hand before release. That figure is an artefact of the
field that was read.

| Reading | Result |
|---|---|
| Distributions installed | 127 |
| Missing the legacy `License:` metadata field | 94 |
| Missing `License-Expression`, a `License ::` classifier **and** `License:` | **1** (`cuda-toolkit`) |

PEP 639 moved the licence out of the free-text `License:` field into the SPDX-valued
`License-Expression` field, and most current packages publish it there or in a trove classifier. A
scan that reads only `License:` reports a modern, fully-labelled package as unknown. Resolving the
licences of 76 packages by hand is work that does not need doing. One package needs resolving.

The licence families, after reading all three fields and normalising:

| Family | Count |
|---|---|
| MIT | 47 |
| BSD family (2-clause, 3-clause) | 29 |
| Apache-2.0 | 27 |
| NVIDIA proprietary | 15 |
| ISC | 2 |
| MPL-2.0 | 2 (`certifi`, `tqdm`) |
| PSF-2.0 | 2 |
| Unlicense | 1 |
| Compound (`BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0`) | 1 |
| Unresolved | 1 (`cuda-toolkit`) |

### 2.3 Correction 2: all fifteen NVIDIA packages are proprietary, not one

The earlier inventory named one proprietary package, `nvidia-cusparselt-cu13`. Reading
`License-Expression` shows all fifteen `nvidia-*` distributions carrying
`LicenseRef-NVIDIA-Proprietary` or the equivalent free-text string. They arrive through `torch`,
which arrives through `sentence-transformers`. The consequence is unchanged in direction and larger
in size: a redistributed image built from the development environment would carry fifteen
proprietary components. Plan task NA-27 specifies CPU-only torch for the image, which removes them.

### 2.4 Correction 3: the CC-BY-4.0 npm package is a build-time package

| npm measurement, from the lockfile | Count |
|---|---|
| Package entries in `package-lock.json` | 160 |
| Of which marked `dev` (build time only) | 103 |
| Of which reach the shipped bundle (`dev` absent) | 57 |
| Entries with no `license` field | 0 |

| Licence | Runtime | Dev only |
|---|---|---|
| MIT | 48 | 94 |
| ISC | 8 | 5 |
| Apache-2.0 | 0 | 2 (`typescript`, `baseline-browser-mapping`) |
| BSD-3-Clause | 1 (`d3-ease`) | 1 (`source-map-js`) |
| CC-BY-4.0 | 0 | 1 (`caniuse-lite`) |

The single CC-BY-4.0 package is `caniuse-lite`, the browser-support data table consumed by the build
toolchain. It is marked `dev` in the lockfile, so it is a build input and does not reach the emitted
bundle. The attribution obligation the earlier inventory described applies to distributed copies of
the data. Whether any of that data is inlined into the build output is an engineering check worth
one command (entry D3) before any attribution claim is made either way.

### 2.5 Two facts taken as given, because they could not be verified in this copy

Declared here so that the meeting does not treat them as measured.

1. **`docs/data/aop_ke_*.tsv`.** The brief states that AOP-Wiki nightly tables are now committed at
   that path. They are **not present at `c74c6b7`**. What is present in `docs/data/` is a different
   set of AOP-Wiki-derived files: `ker_assessment_census.csv`, `ker_topic_completeness.csv`,
   `ker_topic_completeness_per_ker.csv`, `aop_full_assessment.csv` and
   `evidence_binding_metrics.json`. Entry B2 covers the files that are there. If the TSV tables were
   committed after `c74c6b7`, entry B2 applies to them unchanged, because they share a source and a
   licence.
2. **npm package counts under an installed `node_modules`.** The earlier figure of 114 packages was
   taken from an installed tree. The 160/103/57 split above comes from the lockfile and counts a
   superset. Both are reported so that the difference is visible.

### 2.6 What was read, and what was run

**Run** on the extracted copy: the Python metadata scan (127 distributions), the npm lockfile scan
(160 entries), and file-presence and content searches across `backend/`, `frontend/src/`, `docs/`,
`schema/` and `tests/`.

**Read, not run**: `PONDER_REVISED_PLAN_2026-12-09.md`, `PONDER_EXPLANATIONS_2026-12-10.md` §6, the
earlier inventory, `README.md`, `docs/data/README.md`, and the agent definitions.

**Not exercised**: the test suite, which has no bearing on any figure in this document; the OECD
Handbook PDF itself, which is not in the repository; the Hugging Face model card for
`all-MiniLM-L6-v2`, which is a network fetch (entry B5 turns on it); and any live instance, since
`.env` is masked and no provider key exists.

---

# Group A. The code licence

**Audience:** institutional counsel and the technology transfer office.
**One meeting covers this group.** A1 is the decision the other four depend on.
*Nothing in this group is legal advice. The dependency measurement is a fact about the tree; the
reading of each licence is offered as background for counsel to confirm or replace.*

## A1 · The licence of the Ponder source code

**What it is.** The licence that will govern `backend/`, `frontend/src/`, `scripts/`, `schema/`,
the build files and the database migrations. One decision covers all of them unless A2 separates
them.

**Who owns it.** You, as author, subject to whatever your employment contract and your institution's
intellectual-property policy assign to the institution. That assignment question comes before the
licence choice and is the first thing to put to the TTO.

**Current status at `c74c6b7`.** No `LICENSE` file. `README.md` line 55 states that all rights are
reserved until one is added. An AGPL-3.0 text exists as a draft outside the repository and has not
been committed. `pyproject.toml` has no `license` field.

**Who must answer:** Counsel and TTO. The engineering half is settled, see below.

**Technical note.** The dependency measurement in §2 answers the only question engineering can
answer: nothing beneath Ponder forbids any of the candidate licences. MIT, BSD, ISC, Apache-2.0 and
PSF-2.0 are all one-way compatible into GPL-3.0 and AGPL-3.0. MPL-2.0 permits the combination. The
fifteen proprietary NVIDIA components are a question about what a distributed image contains (entry
D2), and they place no constraint on the licence of your own source. There is no GPL-licensed
dependency that would force a copyleft choice either.

**Plain-language note.** Think of a licence as the terms you attach to the work when you let someone
else have it. Right now you have attached none, which under copyright means nobody may copy, modify
or redistribute Ponder at all. The software Ponder is built from does not restrict your choice: you
can pick a licence that keeps modified versions open, or one that lets anyone do anything, and
either is available. What the meeting decides is which of those two outcomes you want, and whether
the institution permits it.

### Options

**Option A1-i. Stay all rights reserved, with no licence file. (This is the current state.)**
*Technically:* copyright defaults apply. Nobody outside your group may copy, modify or redistribute.
A private deployment for your own testing is unaffected. Any collaborator who wants to run the code
needs a direct written permission from you.
*In plain terms:* the status quo. It costs nothing and closes nothing, and it blocks outside
contributions and public deployment until it changes.

**Option A1-ii. AGPL-3.0.**
*Technically:* strong copyleft with a network clause (§13). Anyone who modifies Ponder and offers it
to users over a network must offer those users the corresponding source. Derivative works must be
AGPL-3.0. Apache-2.0 dependencies are compatible in this direction; GPL-2.0-only dependencies would
not be, and none are present.
*In plain terms:* the method stays inspectable no matter who runs it. A group that takes Ponder,
changes how it scores evidence, and runs it as a website has to show the changed code to the people
using that website. The cost is that many companies and some institutions refuse AGPL software by
policy, so some collaborators will decline to build on it.

**Option A1-iii. AGPL-3.0 plus a separate commercial licence (dual licensing).**
*Technically:* the public licence is AGPL-3.0 and the copyright holder separately sells or grants
other terms. It requires that one party hold or control all the copyright, which means a CLA from
every outside contributor (entry A5) and clarity on the institution's share.
*In plain terms:* the open version keeps everyone honest while the institution keeps the option of a
commercial arrangement later. It is the most administratively demanding of the options, because
every contribution has to be papered before it is merged.

**Option A1-iv. MPL-2.0.**
*Technically:* file-level copyleft. Modifications to Ponder's own files must be published under
MPL-2.0; code that merely links to or sits alongside Ponder may stay closed. There is no network
clause, so a hosted modified version triggers nothing.
*In plain terms:* a middle position. Improvements to Ponder itself come back; anything built around
it does not have to. Most corporate policies accept MPL where they refuse AGPL.

**Option A1-v. Apache-2.0.**
*Technically:* permissive, with an express patent grant from contributors and a requirement to
preserve notices and state changes. Compatible with almost everything downstream.
*In plain terms:* anyone may use Ponder in anything, including closed products, as long as they keep
your copyright notice. The patent clause gives users more comfort than MIT does, which is why
institutions often prefer it. You receive nothing back automatically.

**Option A1-vi. MIT or BSD-3-Clause.**
*Technically:* permissive and short, with no patent grant. Maximum downstream compatibility and the
lowest reading cost for anyone evaluating adoption.
*In plain terms:* the simplest possible terms. Anyone may do anything provided they keep your name
on it. A company could host a modified Ponder and owe you nothing, including the modifications.

**Option A1-vii. A source-available, non-OSI licence (for example PolyForm Noncommercial, or BUSL
with a conversion date).**
*Technically:* the source is published and reuse is restricted, usually by excluding commercial use
or hosted competition. These licences are not OSI-approved, so the project cannot be described as
open source, and most funder open-science conditions will not accept them.
*In plain terms:* people can read the code and cannot build a business on it. It protects a
commercial option while losing the open-source label, which for a scientific tool whose credibility
rests on openness is a real cost.

### Recommendation

The engineering recommendation is narrow and it is this: **the dependency tree eliminates none of
these options, so this decision should be made on institutional policy and on the goal you have for
the project, and not on technical constraint.**

Where a reasoned preference exists, it is conditional on the goal, and the two goals point in
different directions:

- If the goal is that a Ponder-derived service remains auditable by the scientists using it, then
  AGPL-3.0 (A1-ii) matches that goal most closely, because it is the only option whose obligations
  are triggered by hosting. A weight-of-evidence tool whose credibility rests on an inspectable
  method has an unusually good fit with that clause.
- If the goal is the widest possible uptake by other groups, including those inside companies and
  inside institutions with a no-copyleft policy, then Apache-2.0 (A1-v) matches that goal most
  closely, and its patent grant is the reason to prefer it over MIT.

MPL-2.0 (A1-iv) is worth keeping in the discussion because it is the option most often reached for
when those two goals are both held, and the earlier inventory did not raise it.

The question that decides between the branches is one counsel and the TTO answer, not one you or any
engineer can: does the institution's policy permit copyleft, and does the institution want to retain
a commercial option. Ask that first, because a negative answer to either removes A1-ii and A1-iii
and shortens the meeting.

**Do not commit any `LICENSE` file before this entry is closed.** Committing the AGPL text is the
decision, taken silently.

```
Decision:  ______________________________________________________________

Reason given: ___________________________________________________________

Counsel / TTO said: _____________________________________________________

_________________________________________________________________________

_________________________________________________________________________
```

## A2 · Whether the frontend may carry a different licence from the backend

**What it is.** Whether `frontend/src/` is licensed on the same terms as `backend/`.

**Who owns it.** You.

**Current status at `c74c6b7`.** Both unlicensed. `frontend/package.json` declares no `license`
field. Plan task NA-27 builds the frontend and serves it as static files from the FastAPI backend,
so in the deployed form the two are shipped together as one artefact.

**Who must answer:** Owner alone, with one line from counsel if A1 lands on AGPL-3.0.

**Technical note.** Because NA-27 serves the built frontend from the backend process, a split
licence would have to survive the question of whether the combined image is one work or an
aggregation. Keeping both halves on one licence removes the question. The one case for splitting is
a permissive frontend intended for embedding in other people's pages while the backend stays
copyleft, which is a pattern some projects use deliberately.

**Plain-language note.** The web interface and the server are shipped as a single thing. Giving them
two different sets of terms creates a question about where one ends and the other begins, and that
question has to be answered by a lawyer every time someone reuses a piece. Using one licence for
both avoids inventing a problem.

### Options

**Option A2-i. One licence for the whole repository.**
*Technically:* a single `LICENSE` at the root governs everything, with per-file headers optional.
*In plain terms:* one set of terms, one answer to give anyone who asks.

**Option A2-ii. Permissive frontend, copyleft backend.**
*Technically:* `frontend/src/LICENSE` carries MIT or Apache-2.0 and the root carries AGPL-3.0, with
a `README` paragraph stating the boundary explicitly. The combined distributed image then needs a
statement about which terms govern it.
*In plain terms:* other groups could reuse your interface components freely while the assessment
engine stays protected. It gives away the part that took least work and keeps the part that took
most, at the price of a boundary that must be explained to every reuser.

### Recommendation

**A2-i, one licence for the repository**, unless a specific external group has asked to reuse the
interface. The split has a cost that is paid continuously and a benefit that is hypothetical until
someone asks.

```
Decision:  ______________________________________________________________

_________________________________________________________________________
```

## A3 · The prompt library as a work in its own right

**What it is.** `backend/assessment/prompts.py` (1,636 lines, 98 KB) and
`backend/assessment/aop_prompts.py` hold the instructions sent to the language model. They are the
part of Ponder that is most easily copied and least easily attributed, because a prompt can be
lifted into any other system by hand.

**Who owns it.** Mixed. The prompts are your composition, and they embed OECD Handbook wording
reproduced verbatim by design (entry B1).

**Current status at `c74c6b7`.** The prompt text is served over HTTP: `GET /prompts` lists every
prompt and `GET /prompts/{prompt_id}` returns the text it sends, with the docstring at
`backend/api/app.py` lines 280 to 288 stating that rubric blocks are included in what is shown. The
registry is read-only.

**Who must answer:** Counsel for the OECD half (entry B1); Owner alone for the rest.

**Technical note.** The prompts are source code in the licensing sense, since they live in `.py`
modules and are distributed with the package. Whatever A1 decides governs them. The separate
question is whether publishing their text over an unauthenticated route is intended, because that
route makes the Handbook-derived blocks publicly retrievable from any deployed instance, and it also
makes your own prompt engineering copyable without attribution regardless of the licence.

**Plain-language note.** The prompts are both the most valuable and the most exposed part of the
system. Ponder deliberately shows them, because an assessment nobody can inspect is not worth
trusting. That same openness means anyone can read them off a running instance and paste them into
their own tool. A licence tells them they may not; it does not stop them.

### Options

**Option A3-i. Prompts are covered by the code licence, and the route stays open.**
*Technically:* no change. The transparency argument that justifies the route is unchanged, and
enforcement rests on the licence alone.
*In plain terms:* you keep the openness that makes the method checkable and accept that copying is
easy to do and hard to detect.

**Option A3-ii. Prompts are covered by the code licence, and the route requires authentication once
the instance is public.**
*Technically:* gate `/prompts/{id}` behind the existing sign-in, leaving `GET /prompts` (the list
without text) open. Methodological transparency is preserved for registered users and for anyone
reading the repository.
*In plain terms:* anyone who signs in can still read every instruction. A passing scraper cannot.
This is also the cheapest way to limit the public republication surface of the OECD wording until
entry B1 is answered.

**Option A3-iii. Give the prompts a separate, more restrictive licence from the code.**
*Technically:* possible, and it creates the same boundary problem as A2-ii inside a single Python
package. A prompt is executed by the code that holds it, so the separation is hard to express.
*In plain terms:* trying to put different terms on the instructions than on the program that sends
them is more complicated than it sounds, and the complication is permanent.

### Recommendation

**A3-i or A3-ii on the licence question** (they agree: the code licence covers the prompts), and
**A3-ii on the route**, as an interim engineering measure to be taken before any instance is
reachable by anyone other than you. It is reversible, it costs one dependency on the existing auth,
and it narrows the exposure described in entry B1 while that entry is open. A3-iii is not
recommended.

```
Decision:  ______________________________________________________________

Route stays open / requires sign-in (circle one), from: _________________

_________________________________________________________________________
```

## A4 · The licence label on the container image, and a conflict between two existing answers

**What it is.** The `org.opencontainers.image.licenses` label that plan task NA-27 specifies for the
built image, and the registry visibility that OD-31 covers.

**Who owns it.** You.

**Current status at `c74c6b7`.** No `Dockerfile` and no `compose.yaml` exist yet; NA-27 is open at
plan line 222 and specifies the OCI labels at line 230. Two recorded answers conflict: decision D-05
says to set the image licence label to MIT now, and OD-07 (plan line 1524) says to stay all rights
reserved until counsel answers. Both cannot hold.

**Who must answer:** Owner alone.

**Technical note.** `org.opencontainers.image.licenses` takes an SPDX expression. SPDX defines
`NOASSERTION` for exactly this situation, where the licence has not been determined. Writing `MIT`
into the label of an image built from an unlicensed repository publishes a licence grant that the
repository does not make, and a downstream user who relies on it has a reasonable argument that they
were told they could.

**Plain-language note.** The label is a short machine-readable statement on the image that says
"these are the terms". Putting MIT there while the project has no licence is a statement that is not
true yet, and people and tools do read it. There is a standard value that means "undecided", and
using it costs nothing.

### Options

**Option A4-i. `NOASSERTION` until A1 closes, private registry.**
*Technically:* the label states the true position, scanners report the image as undetermined, and
OD-31's "private until OD-07 is decided" is satisfied.
*In plain terms:* the image says what is true, and only you can pull it.

**Option A4-ii. Omit the label entirely.**
*Technically:* tools then report the field as absent, which some scanners treat as a policy failure
and others treat as the same thing as `NOASSERTION`. Less explicit.
*In plain terms:* saying nothing instead of saying "undecided". Slightly worse, because silence is
read in more than one way.

**Option A4-iii. Set the label to MIT now, as D-05 says.**
*Technically:* publishes a grant the repository does not make; inconsistent with OD-07 and with
`README.md` line 55.
*In plain terms:* the one option to avoid, because it is the only one that states something untrue.

### Recommendation

**A4-i.** Set `org.opencontainers.image.licenses=NOASSERTION` in NA-27, keep the registry private
per OD-31, and amend the D-05 record so the two answers agree. This is an engineering decision you
can take today without the meeting.

```
Decision:  ______________________________________________________________

D-05 amended?  yes / no  ________________________________________________
```

## A5 · A contributor licence agreement, and who may contribute

**What it is.** Whether anyone outside your group may contribute code or Evidence-bank content, and
on what written terms.

**Who owns it.** You, with the institution.

**Current status at `c74c6b7`.** No `CONTRIBUTING.md`, no CLA, no Developer Certificate of Origin.
Plan task NF-01 (line 494) adds `LICENSE`, `NOTICE`, `CITATION.cff` and `codemeta.json` and does not
mention a contributor agreement.

**Who must answer:** Counsel, and TTO if A1 lands on A1-iii.

**Technical note.** Without an agreement, each outside contribution is owned by its author and
licensed to the project under the project's inbound licence, which by convention equals the outbound
licence. That is sufficient for a single-licence open project. It is not sufficient for dual
licensing, because relicensing later would need every contributor's permission. The lightweight
alternative is a Developer Certificate of Origin, which records that the contributor had the right
to contribute without transferring copyright.

**Plain-language note.** If someone sends you an improvement and you have not agreed anything in
writing, they still own it. That is fine as long as the project keeps one set of terms forever. It
becomes a problem the day you want to offer a commercial version, because you would have to track
down everyone who ever contributed and ask permission.

### Options

**Option A5-i. No agreement; inbound equals outbound.**
*Technically:* state the rule in `CONTRIBUTING.md`. Simple, standard, and it closes dual licensing
unless every contributor later agrees.
*In plain terms:* contributions come in on the same terms the project goes out on. Easiest for
contributors, and it gives up the commercial option.

**Option A5-ii. Developer Certificate of Origin, with a sign-off line on each commit.**
*Technically:* a `Signed-off-by` trailer, checkable in CI. Records provenance and does not transfer
copyright, so dual licensing stays closed.
*In plain terms:* each contributor states that the code is theirs to give. It protects you from
contributed code of unclear origin and adds almost no friction.

**Option A5-iii. A full CLA assigning rights, or a broad licence, to you or the institution.**
*Technically:* required for A1-iii. Needs a signed document per contributor, usually administered
by the institution.
*In plain terms:* the only route that keeps a commercial version possible, and the one that makes
outside contributors stop and think before sending a patch. Some will decline.

**Option A5-iv. Closed to outside contributions for now.**
*Technically:* state it in `CONTRIBUTING.md`; no inbound rights question arises.
*In plain terms:* nobody outside your group contributes yet, so nothing needs papering yet. It
reflects where the project stands today and can be revisited.

### Recommendation

**A5-iv now, and A5-ii or A5-iii when the project opens**, with the choice between them following
A1 directly: A5-iii if A1-iii is chosen, A5-ii otherwise. Add the statement to `CONTRIBUTING.md`
under NF-01 so that the position is written down before the repository is visible to anyone.

```
Decision now:  __________________________________________________________

Decision at opening: ____________________________________________________

_________________________________________________________________________
```

---

# Group B. Third-party text and data that Ponder reproduces

**Audience:** institutional counsel.
**One meeting covers this group.** B1 is the largest item in the whole document.
*None of this is legal advice. Each entry states what the code does, what the source's own terms say
where they are recorded, and what the options are. The determination is counsel's.*

## B1 · OECD AOP Developers' Handbook v2.8 wording reproduced verbatim

**What it is.** Ponder reproduces OECD Handbook text character-for-character in three places: in
source-code constants, in the instructions sent to the language model, and in the methods section of
every exported report. This is a deliberate design property, documented in the code and in the
sources register, and the reason for it is that a rating said to apply a rubric must apply that
rubric and not a paraphrase of it.

**Who owns it.** The OECD.

**Current status at `c74c6b7`.** Measured in the extracted copy:

| Where | Measurement |
|---|---|
| `backend/assessment/prompts.py` | 1,636 lines, 98,268 bytes; 19 `VERBATIM` markers; 20 page or line citations |
| `backend/assessment/essentiality.py` | 517 lines, 23,778 bytes; 15 `VERBATIM` markers |
| Cited sections | Annex 1 p.45 and p.47, Annex 2 p.48, §3D p.23 and p.27-28, §4B |
| Attribution in output | `ESSENTIALITY_RUBRIC_PROVENANCE`, `essentiality.py` lines 123-134 |
| What that attribution names | Document, section, verification date, one declared elision |
| Where it is printed | The methods section of every exported AOP report |
| Public retrieval surface | `GET /prompts/{prompt_id}` returns prompt text, rubric blocks included (`app.py` 280-288) |
| Licence recorded | "OECD terms; to record" in the plan's sources register, line 1583 |

A second fact in the code bears on the question. `essentiality.py` lines 127-130 record that the
same wording was checked against the Handbook as served by AOP-Wiki (`aopwiki.org/handbooks/3` and
`/5`, versions 2.5 and 2.7) and against OECD `ENV/JM/MONO(2016)12`, and that those sources carry the
same wording.

**Who must answer:** Counsel. This is the entry most likely to need a letter to the OECD.

**Technical note.** The reproduction is substantial in extent and it is the expressive core of the
source documents (the rubric tables and the descriptor cells), which is the combination that makes a
quotation defence least comfortable. Two features work in the other direction: attribution is
present, precise and machine-generated into every output, and the elision is declared instead of
being reconstructed. Three distinct acts need separate consideration, because they may have
different answers: holding the text in source code, transmitting it to a third-party language-model
provider as part of a prompt, and publishing it to end users through `/prompts/{id}` and in exported
reports.

**Plain-language note.** Ponder quotes the OECD's assessment rules word for word, on purpose,
because a tool that claims to apply the OECD rubric has to use the OECD's actual words. That means
Ponder is republishing a meaningful chunk of someone else's document, in the software, in what it
sends to the model, and in the reports it prints. The OECD generally wants its guidance used and is
usually permissive about it, and "usually permissive" is not the same as "permitted", which is why
this needs a real answer in writing. A second question sits underneath: the same rubric text appears
on AOP-Wiki, whose content is CC BY-SA 4.0, and if that route is the one Ponder relies on then the
answer may already exist, with a share-alike condition attached.

### Options

**Option B1-i. Write to the OECD AOP programme and obtain a written permission or confirmation of
terms.**
*Technically:* the request should name the exact extent (the Annex 1 and Annex 2 table cells, the
§3D and §4B descriptor text), the three acts above, and the intended distribution channels. The
answer is then recorded in the sources register under NF-02 and in `NOTICE` under NF-01.
*In plain terms:* ask, in writing, and keep the reply. It is the only option that ends the question
instead of managing it. It costs an email and some waiting.

**Option B1-ii. Rely on the AOP-Wiki-served copy and its CC BY-SA 4.0 terms.**
*Technically:* if the Handbook text Ponder reproduces is the text AOP-Wiki serves, then AOP-Wiki's
content licence may cover it, with attribution, a licence link, a statement of changes, and
share-alike on adaptations. The version question matters: the code cites v2.8 while AOP-Wiki serves
2.5 and 2.7, so the chain of provenance has to be stated for each constant.
*In plain terms:* the same rules are published on AOP-Wiki under a licence that permits reuse with
credit. Leaning on that route is cheap and it drags a share-alike condition along with it, which
then reaches the question in entry C4.

**Option B1-iii. Reduce the reproduced extent, keeping only what the method requires.**
*Technically:* retain the descriptor cells that the rating is derived from, and replace the
surrounding guidance prose with citations. The reproduction becomes smaller and the "applies the
rubric, does not paraphrase it" property is preserved for the parts that carry it.
*In plain terms:* quote less, cite more. It weakens nothing scientifically as long as the scored
descriptors themselves stay exact, and it shrinks the problem without solving it.

**Option B1-iv. Keep the current extent and narrow the publication surface while B1-i is pending.**
*Technically:* entry A3-ii (authenticate `/prompts/{id}`) plus holding the instance private under
gate G6. The source-code and report surfaces remain.
*In plain terms:* stop handing the text to the open internet while you wait for an answer. It is a
holding measure and not a resolution.

**Option B1-v. Paraphrase the rubric.**
*Technically:* removes the copyright question and breaks the method. A rating produced against
paraphrased descriptors cannot be described as an OECD Handbook rating, and the plan's own design
rule at `prompts.py` lines 4-6 forbids it.
*In plain terms:* rewriting the rules in your own words would make the legal question go away and
would also make Ponder's central claim false. It is listed for completeness and it should be
rejected.

### Recommendation

**B1-i, and B1-iv while B1-i is pending.** Put the question to the OECD in writing before any
instance is reachable by anyone other than you, and authenticate the prompt-text route in the
meantime. Raise B1-ii in the same letter as the alternative route you believe may already cover it,
because the OECD's answer to that is useful whichever way it goes. B1-iii is worth preparing as the
fallback and should not be done pre-emptively. B1-v should be rejected on methodological grounds.

A point in your favour when you write: the attribution Ponder generates is more precise than most
reuse of this material, down to the section, the verification date and a declared elision. That is
worth saying in the letter.

```
Who writes to the OECD, and by when: ____________________________________

Counsel's position on B1-ii (AOP-Wiki route): ___________________________

_________________________________________________________________________

_________________________________________________________________________
```

## B2 · AOP-Wiki-derived census tables committed in the repository

**What it is.** Four tables and one metrics file under `docs/data/`, derived from the AOP-Wiki
quarterly XML export of 2026-10-01 and used to draw the landing-page coverage figures. Unlike the
XML snapshot, these files are committed, so they travel with every copy of the repository.

**Who owns it.** The source content is AOP-Wiki's, under CC BY-SA 4.0. The derivation is yours.

**Current status at `c74c6b7`.** `docs/data/` holds `ker_assessment_census.csv` (219 KB),
`ker_topic_completeness_per_ker.csv` (184 KB), `aop_full_assessment.csv` (69 KB),
`ker_topic_completeness.csv` and `evidence_binding_metrics.json`. `docs/data/README.md` already
states the source, the release, and that the files carry CC BY-SA 4.0 and need attribution to
AOP-Wiki. The CSV files themselves carry no licence header. The string "CC BY-SA" does not appear
anywhere in `backend/` or `frontend/src/`, so no running surface of the application displays the
attribution.

The `docs/data/aop_ke_*.tsv` files named in the brief are not present at this commit. If they were
added later, everything in this entry applies to them without change.

**Who must answer:** Owner alone for the mechanics; Counsel for the share-alike reach, which is
entry C4.

**Technical note.** CC BY-SA 4.0 requires, for any distributed copy, attribution to the creator, a
link to the licence, an indication of changes made, and that adaptations be released under the same
or a compatible licence. A per-file header comment in each CSV satisfies the first three at the point
where the file is most likely to be separated from its README. The fourth interacts with the code
licence only if these tables are argued to be part of the software, which is a question worth one
line from counsel given that they are rendered into the landing page.

**Plain-language note.** These tables are counts extracted from AOP-Wiki. AOP-Wiki's licence lets you
redistribute them as long as you say where they came from and pass the same freedom on. The README
says it; the files do not, and files get copied out of repositories without their README. Writing two
lines at the top of each file is cheap insurance.

### Options

**Option B2-i. Add a licence and attribution header to each derived file.**
*Technically:* a comment line in each CSV (`# Source: AOP-Wiki quarterly XML export 2026-10-01, CC
BY-SA 4.0, https://creativecommons.org/licenses/by-sa/4.0/ ; derived counts, see docs/data/README.md`)
plus the same text in the figure caption on the landing page. CSV readers that do not accept comment
lines need the alternative in B2-ii.
*In plain terms:* stamp the files themselves. Whoever ends up holding one knows what it is.

**Option B2-ii. Add a sidecar metadata file per table.**
*Technically:* a `.json` or `.yaml` sidecar carrying source, release, checksum, licence and the
derivation, which is also what NF-02 and NF-07 want for the sources register and data dictionary.
Keeps the CSVs machine-readable without a comment convention.
*In plain terms:* a small label file next to each table. More work, and it is the form the rest of
the plan is already moving toward.

**Option B2-iii. Remove the derived tables from the repository and regenerate them at build time.**
*Technically:* the plan already notes the generator is not in the repository and tracks regenerating
from the pinned snapshot. Removing them ends the redistribution question and makes the landing page
depend on a build step.
*In plain terms:* stop shipping the numbers and compute them when needed. It removes a problem that
attribution also removes, at a higher cost.

### Recommendation

**B2-i now, B2-ii when NF-02 lands.** The header is a few minutes of work and makes the repository's
position true today; the sidecars arrive with the sources register. Add the attribution to the
landing-page figure caption at the same time, since that is the surface users see. B2-iii is not
recommended while the generator is still outside the repository.

```
Decision:  ______________________________________________________________

_________________________________________________________________________
```

## B3 · The AOP-Wiki XML snapshot and the XSD schema file

**What it is.** The quarterly AOP-Wiki XML export that Ponder ingests, and `reference/aop-wiki.xsd`,
which validates it.

**Who owns it.** AOP-Wiki, with the content under CC BY-SA 4.0 per the Handbook p.9 as recorded in
the plan's sources register.

**Current status at `c74c6b7`.** `reference/aop-wiki.xsd` is committed. The XML export itself is not in
the repository; the sources register records the 2026-10-01 release with the gz and XML sha256
checksums. NA-27 specifies that the snapshot is mounted read-only from the host and is not baked into
the image, with the stated reason that CC BY-SA content is then not redistributed inside the image.

**Who must answer:** Counsel for the XSD; Owner alone for keeping the mount property.

**Technical note.** The XSD is a schema document, so the question is whether AOP-Wiki's content
licence covers it, whether it carries separate terms, or whether its structure is uncopyrightable in
the relevant jurisdiction. It is committed, which makes it redistributed either way. The snapshot
arrangement under NA-27 is a well-chosen property and the main risk to it is drift: a later
convenience change that bakes the snapshot into the image would reverse the position silently.

**Plain-language note.** The schema file is the rulebook describing the shape of AOP-Wiki's data
export. It is in your repository, so you are handing it on to anyone who clones. The data itself is
not in the repository and is deliberately kept out of the container image, which is the right call
and one that someone could undo without noticing. A test that fails if the snapshot ever appears
inside the image would keep it that way.

### Options

**Option B3-i. Record the XSD's terms in the sources register and keep it committed.**
*Technically:* add the determination to `docs/SOURCES.yaml` under NF-02 with the AOP-Wiki release it
came from, and attribute it in `NOTICE`.
*In plain terms:* write down what it is and where it came from, and carry on.

**Option B3-ii. Fetch the XSD at build time instead of committing it.**
*Technically:* removes it from the distributed repository and adds a network dependency to the
build, which conflicts with the offline-container property NA-27 is aiming for.
*In plain terms:* stop shipping it and download it when needed. It trades a small question for a
build fragility.

**Option B3-iii. Add a CI assertion that the image contains no AOP-Wiki snapshot.**
*Technically:* extends the NA-27 CI check, which already fails the job if the image contains `.env`,
`secret.key` or `*.duckdb`, to also fail on a snapshot file. Keeps the property enforced instead of
remembered.
*In plain terms:* make the build refuse to produce an image with the wiki data inside it, so nobody
can undo the decision by accident.

### Recommendation

**B3-i and B3-iii.** B3-iii is an engineering decision you can take alone and it is the one that
makes NA-27's reasoning durable. B3-ii is not recommended.

```
Decision:  ______________________________________________________________

_________________________________________________________________________
```

## B4 · Verbatim spans quoted from Europe PMC full texts

**What it is.** The Evidence bank stores verbatim quoted spans from open-access papers, with their
character offsets, their PMCID or PMID or DOI, and their section. Those spans are reused across
assessments and across projects, and they appear in exported reports.

**Who owns it.** The publisher or the author of each source paper, individually. The licence of a
span is the licence of the paper it came from.

**Current status at `c74c6b7`.** `backend/api/app.py` line 1787 states a single licence for the
whole source: "Europe PMC REST API ... CC BY 4.0 (API usage per EBI terms)". That is a blanket claim
over a heterogeneous corpus. The Europe PMC open-access subset contains articles under CC BY, CC
BY-NC, CC BY-NC-ND, CC0 and publisher-specific terms, and the licence varies article by article. No
per-article licence field was found stored with bank statements.

**Who must answer:** Counsel for the rule; Owner alone for the field that carries it.

**Technical note.** The practical requirement is a per-row licence field captured at ingestion from
the article metadata, carried through the bank, surfaced in the interface and written into exports.
Without it, no downstream consumer of an export can tell which spans they may redistribute, and the
single statement on the methodology page cannot be made true by editing it, because no single
statement is true of the corpus. A quotation of a short span for assessment purposes is a different
question from redistributing a bank of such spans as a dataset, and the second is what Ponder does.

**Plain-language note.** Every quote in the Evidence bank came from a specific paper, and papers in
the open-access collection do not all carry the same permissions. Some allow any reuse with credit,
some forbid commercial reuse, some forbid modified versions. Ponder currently records the quote and
the paper it came from and does not record which of those rules applies. The methodology page tells
users that everything is CC BY 4.0, which is not accurate for the collection as a whole. The fix is
to store the licence with each quote, which the data model can carry and does not carry yet.

### Options

**Option B4-i. Capture the per-article licence at ingestion and carry it on every span.**
*Technically:* read the licence from the Europe PMC article metadata, store it on the statement row,
display it in the bank, and write it into every export alongside the PMCID. Refuse to ingest where
the licence cannot be established, or ingest with an explicit `NOASSERTION`.
*In plain terms:* label every quote with the rules of the paper it came from. It is the only option
that lets anyone receiving an export know what they may do with it.

**Option B4-ii. Restrict ingestion to a known-permissive subset.**
*Technically:* accept only CC BY and CC0 articles into the bank. Simple to enforce and it discards a
substantial part of the open-access corpus, which reduces evidence coverage.
*In plain terms:* only quote from papers with the most permissive terms. Legally the simplest, and
it throws away evidence you would want.

**Option B4-iii. Treat stored spans as quotation and rely on the quotation exception.**
*Technically:* quotation exceptions exist in EU and national copyright law and are bounded by
purpose, extent and attribution. Whether they extend to a reusable shared bank, queried
independently of the assessment that created it, is exactly the question counsel must answer.
*In plain terms:* argue that these are short quotes used for scholarship, which is normally allowed.
The argument is stronger for a quote inside one report and weaker for a searchable collection of
quotes that others draw on, which is what the bank is.

**Option B4-iv. Correct the methodology page and defer the rest.**
*Technically:* replace the blanket CC BY 4.0 claim at `app.py` line 1787 with a statement that
licences vary per article. Costs one edit, and it makes a user-facing claim true.
*In plain terms:* stop telling users something inaccurate while the real answer is being worked out.

### Recommendation

**B4-iv immediately** (it is a one-line correction of a claim the application currently makes), and
**B4-i as the target**, with counsel's answer on B4-iii determining whether B4-ii becomes necessary.
B4-i is also what makes exports usable by anyone else, so it earns its cost outside the legal
question. This is the second largest item in the document after B1, and it is the one most likely to
require a change to the data model.

```
Decision:  ______________________________________________________________

Counsel on the shared-bank question (B4-iii): ___________________________

_________________________________________________________________________

_________________________________________________________________________
```

## B5 · The `all-MiniLM-L6-v2` model weights, and a licence claim that disagrees with its source

**What it is.** The sentence-embedding model Ponder uses for passage retrieval. Plan task NA-27
fetches the weights at image build time so the container needs no Hugging Face access at startup,
which means the published image would redistribute the weights.

**Who owns it.** The model's authors, under the terms on its model card.

**Current status at `c74c6b7`.** Three places in the code state the licence as MIT:
`backend/retrieval/passage_store.py` line 27, `backend/api/app.py` line 1614 and `app.py` line 1785,
the last two being the user-facing methodology page. The plan records at line 1057 that the model
card states Apache-2.0 and that the discrepancy is to be verified. The model is loaded by bare name
with no pinned revision at `passage_store.py` line 27 and `statement_bank.py` line 36.

**Who must answer:** Owner alone.

**Technical note.** The licence claim should be read off the model card and copied exactly, and the
model revision should be pinned at the single load site that plan task R-15 creates, so that the
licence statement refers to a determinate artefact. Apache-2.0 permits redistribution and requires
that the licence and notices travel with the copy, which for a container image means an entry in
`NOTICE` and, if the image carries the weights, the weights' own licence file alongside them.

**Plain-language note.** Ponder tells its users, on the methodology page, that this model is MIT
licensed. The model's own page appears to say Apache-2.0. Both licences permit what Ponder does; the
problem is that the application is publishing a statement about someone else's terms without having
checked it, in a document whose whole purpose is that its claims can be checked. Read the page, copy
what it says, and pin the exact version so the statement keeps meaning the same thing.

### Options

**Option B5-i. Verify the model card, correct all three code sites, pin the revision.**
*Technically:* one fetch of the model card, three string edits, and a revision pin at the cached load
site. Add the model and its licence to `NOTICE` under NF-01.
*In plain terms:* check, fix, and pin. An afternoon at most, and it removes a claim that is probably
wrong.

**Option B5-ii. Keep the weights out of the image and fetch at first run.**
*Technically:* reverses NA-27's offline property and makes startup depend on Hugging Face
availability. The redistribution question disappears and an operational dependency appears.
*In plain terms:* do not ship the model inside the image, download it when the container starts. It
trades a licence notice you can write once for a network dependency you live with forever.

**Option B5-iii. Replace the model with one whose terms are unambiguous.**
*Technically:* any change of embedding model changes retrieval behaviour and invalidates comparisons
with previous runs. Disproportionate, since both candidate licences permit the use.
*In plain terms:* swapping the model would change Ponder's results to solve a paperwork problem. Not
worth it.

### Recommendation

**B5-i.** Keep NA-27's build-time fetch, correct the licence statement to whatever the model card
says, pin the revision, and add the entry to `NOTICE`. This is an engineering decision you can take
alone and it should be taken before any instance is public, because two of the three wrong statements
are on a page shown to users.

```
Decision:  ______________________________________________________________

Model card says: ________________________________________________________
```

## B6 · AOPWikiRDF and Methods2AOP

**What it is.** Two third-party research outputs the plan draws on: AOPWikiRDF as a pinned enrichment
dependency under OD-17 and task NR-01, and Methods2AOP as a seed for the methods catalogue under
OD-12 and NM-05.

**Who owns it.** Their respective authors.

**Current status at `c74c6b7`.** Both are recorded in the sources register at plan lines 1583-1589.
AOPWikiRDF is recorded as MIT for the code and CC BY-SA 4.0 for the RDF data, with a concept DOI.
Methods2AOP is recorded as CC BY 4.0 for both the paper and the supplementary data, and the register
notes the agents did not fetch it. The plan also records four known defects in AOPWikiRDF, including
that the RDF does not record which AOP-Wiki dump it was built from.

**Who must answer:** Owner alone, with Counsel only if the share-alike interaction in C4 applies.

**Technical note.** Both licences are recorded and both permit the planned use with attribution. The
AOPWikiRDF data being CC BY-SA 4.0 puts it in the same share-alike family as AOP-Wiki itself, so
whatever counsel decides for C4 governs enrichment-derived rows as well. NR-01's release-match check,
which refuses a dataset whose AOP-Wiki release cannot be established, is the right mechanism and it
also happens to protect the attribution chain.

**Plain-language note.** These two are the cleanest items in this group. Their terms are written
down, they allow what you want to do, and they ask for credit. The only thing to keep an eye on is
that the RDF dataset carries the same share-alike condition as AOP-Wiki, so it is caught by whatever
answer C4 receives.

### Options

**Option B6-i. Attribute both in `NOTICE` and the sources register, and keep NR-01's release check.**
*Technically:* cite by version DOI, record the sha256, and label every enrichment-derived field in
the interface under NA-21.
*In plain terms:* credit them properly, pin the versions, and label the data in the application so a
user can see where a field came from.

**Option B6-ii. Defer the AOPWikiRDF dependency until the version-labelling defects are resolved
upstream.**
*Technically:* OD-17 is already answered yes, behind the adapter, with a release-match check. This
option would hold NR-01 until the upstream version disagreement is settled.
*In plain terms:* wait for them to fix their version labels before depending on them. It is a
data-quality judgement and not a licensing one.

### Recommendation

**B6-i.** The licences are recorded and permissive, and the engineering mechanism is already
specified. No further question for counsel unless C4 lands on a broad reading of share-alike.

```
Decision:  ______________________________________________________________
```

## B7 · The other OECD documents, and the MINERVA Terms of Service used as a structural model

**What it is.** Two further OECD documents inform the method (GD 184, `ENV/JM/MONO(2013)6`, and No.
344, `ENV/CBC/MONO(2021)22`), and the MINERVA General Terms of Service was used as a structural model
for Ponder's future Terms of Service under task NT-01.

**Who owns it.** The OECD; and the University of Luxembourg for the MINERVA text.

**Current status at `c74c6b7`.** Both OECD documents are in the sources register as "OECD terms; to
record". The MINERVA entry records the terms as all rights reserved and states that the structure
only was used, with no text reused.

**Who must answer:** Counsel, as a short addendum to B1.

**Technical note.** The surface is smaller than B1's: these documents inform the framework and are
cited, with no verbatim reproduction found in the code search. The MINERVA position as recorded (use
the section structure, reuse no text) is the standard approach and the thing that makes it safe is
the "no text reused" property, which is worth verifying once against the final NT-01 draft instead
of assuming.

**Plain-language note.** These are cited sources and not copied ones, which puts them in a different
and much easier category than the Handbook. The one thing to check later is that the Terms of Service
you eventually write borrowed the headings from MINERVA and none of the sentences.

### Options

**Option B7-i. Record the terms in the sources register and cite normally; verify the MINERVA
no-reuse property against the NT-01 draft when it exists.**
*Technically:* two sources-register entries carrying the OECD terms once established, plus a comparison of the NT-01 draft against the MINERVA text to confirm that no sentence was carried over.
*In plain terms:* write down the terms, keep citing, and check the final text once.

**Option B7-ii. Include these documents in the B1 letter to the OECD.**
*Technically:* the same letter can ask about all three documents at no extra cost, and the answer is
then on record for the whole family.
*In plain terms:* since you are writing to the OECD anyway, ask about all of it at once.

### Recommendation

**B7-i and B7-ii together.** Add one sentence to the B1 letter covering GD 184 and No. 344, and add a
check against the MINERVA text to the NT-01 acceptance criteria.

```
Decision:  ______________________________________________________________

_________________________________________________________________________
```

---

# Group C. Content that Ponder and its users produce

**Audience:** institutional counsel. C4 is the entry that controls the others.
*None of this is legal advice.*

**A conflict between two recorded answers, which this group has to resolve.** Plan task NH-07 (line
538) states that KE and KER exports are **always CC BY-SA**. Owner decision OD-25 (line 1542) states
that user contributions, including authored KEs and KERs, are **CC BY 4.0 with ORCID attribution**,
with wiki-derived content staying BY-SA. For a user-authored KE that contains no wiki-derived
material, those two answers give different licences. CC BY 4.0 material can be incorporated into a
BY-SA work, so a workable resolution exists, and the two statements as written disagree and should
not both be implemented.

## C1 · Evidence-bank statements: the quote and the layer around it

**What it is.** Each bank row holds a verbatim span from a paper (entry B4), together with Ponder's
own layer: which span was selected, the KE or KER it was bound to, the mechanism rationale, the
section and the context.

**Who owns it.** The span belongs to its source paper. The selection and the rationale are produced
by Ponder's pipeline on behalf of the user who ran it.

**Current status at `c74c6b7`.** Undecided, tracked as OD-25. The plan's Terms of Service outline
(line 631) contains an Evidence-bank clause under which statements extracted and validated in any
project, including private ones, become shared evidence visible to all users, with the user granting
a licence for this and bank entries surviving account deletion, pseudonymised per OD-06.

**Who must answer:** Counsel.

**Technical note.** One row carries two layers with different owners, and a single licence field on
the row cannot express that. Two fields express it: `source_licence`, read from the article metadata
at ingestion (entry B4), and `contribution_licence`, set by the Terms of Service. Exports then carry
both, and a consumer can filter on either.

**Plain-language note.** Think of each bank entry as a quotation with a note attached. The quotation
belongs to the journal or the authors. The note, meaning the decision that this sentence is the
evidence for this step and the reason why, is work done in Ponder. Those two parts need separate
labels, because someone who may reuse the note may not be allowed to reuse the quotation.

### Options

**Option C1-i. Two licence fields per row, one for the span and one for the surrounding layer.**
*Technically:* `source_licence` plus `contribution_licence`, both in the schema, both in exports,
both visible in the bank interface.
*In plain terms:* label the two parts separately, so the rules travel with each part.

**Option C1-ii. One licence per row, set to the more restrictive of the two.**
*Technically:* simpler schema, and it propagates the strictest source licence onto Ponder's own
contribution, which gives away more than is necessary and blocks reuse of the rationale layer.
*In plain terms:* treat the whole row by the strictest rule that applies to any part of it. Easy to
implement and it over-restricts your own work.

**Option C1-iii. Keep the layers separable but do not license the span at all; export it by reference
only.**
*Technically:* exports carry the identifier, the offsets and the rationale, and reconstruct the quote
from the source at read time. The export then redistributes nothing owned by the publisher, and it
becomes useless without access to the source.
*In plain terms:* ship the address of the quote instead of the quote. It solves the permission
question and makes the exports much less useful, especially to a reader without journal access.

### Recommendation

**C1-i.** Two fields is the only option that keeps both the accuracy and the usefulness of an export.
It depends on B4-i being implemented, so the two entries should be scheduled together.

```
Decision:  ______________________________________________________________

_________________________________________________________________________
```

## C2 · Human validations and the two-vote record

**What it is.** The record that a named human validated or rejected a statement, and the two-vote
confirmation state built from those records.

**Who owns it.** The validating user, if the record attracts rights at all.

**Current status at `c74c6b7`.** Undecided, tracked as OD-25. OD-06 is answered: the ORCID iD and
name stay on the audit trail after a user is deleted, and the privacy notice must say so.

**Who must answer:** Counsel on the rights question, DPO on the attribution-after-deletion question
(entry E2).

**Technical note.** A validation is a binary judgement plus a timestamp and an identity. In most
jurisdictions a single yes-or-no decision carries no copyright, because there is no expressive
choice in it. Where a validation carries a free-text comment, the comment is expressive and the
judgement is not. The database can hold both under one row, and the licence question applies only to
the comment field.

**Plain-language note.** Ticking a box to say "yes, this quote supports this step" is a judgement
and almost certainly not a creative work, so there is probably nothing to license. If the validator
also writes a sentence explaining why, that sentence is their writing. The practical consequence is
small, and it is worth one line in the Terms of Service so that nobody has to work it out later.

### Options

**Option C2-i. Terms of Service state that validation records carry no separate licence, and that
free-text comments are licensed on the same terms as other contributions.**
*Technically:* one clause in the terms, and a schema that keeps the comment field separable from the judgement field so the clause can be applied per field.
*In plain terms:* the tick needs no licence, the comment does. One sentence in the terms.

**Option C2-ii. Treat the whole validation record as a contribution under the OD-25 licence.**
*Technically:* uniform and over-inclusive, and it costs nothing to implement.
*In plain terms:* license everything the validator produces, including the tick. Simpler to state and
it claims a licence over something that probably has no rights to license.

**Option C2-iii. Leave it unstated.**
*Technically:* no clause and no schema change. The question surfaces the first time a validator asks to withdraw a comment.
*In plain terms:* say nothing and deal with it if it ever matters. The cost of stating it is one
sentence, so this option saves very little.

### Recommendation

**C2-i.** It is accurate, it is one sentence, and it avoids claiming rights that do not exist.

```
Decision:  ______________________________________________________________
```

## C3 · User-authored KEs, KERs and AOPs

**What it is.** Entities a user creates in Ponder from scratch, with no AOP-Wiki ancestor.

**Who owns it.** The authoring user.

**Current status at `c74c6b7`.** OD-25 answers CC BY 4.0 with ORCID attribution. NH-07 states that
KE and KER exports are always CC BY-SA, that user AOPs default to BY-SA, and that "All rights
reserved" may be chosen only at creation, expires after 12 months and cannot be reversed once
switched. NH-07 cites Handbook p.9 lines 347-404 and Table 2 p.10 as its source, so it is a rule read
off the Handbook and not one invented for Ponder.

**Who must answer:** Counsel, with the conflict above as the first question.

**Technical note.** The cleanest resolution is to follow the Handbook rule NH-07 encodes, because it
is the convention of the field Ponder is built for and because AOP-Wiki itself runs on BY-SA. CC BY
4.0 contributions remain usable inside a BY-SA work, so choosing BY-SA for exported entities does not
block a user who prefers BY for their own separate purposes. The 12-month all-rights-reserved window
is a Handbook provision and it needs a mechanism: a date field, a scheduled transition and a test
that no export of an expired entity still says "All rights reserved".

**Plain-language note.** If a colleague builds a new key event in Ponder, whose is it and what may
others do with it. The AOP field has a convention, written in the Handbook: this material is shared
under terms that require credit and require that anyone who builds on it shares on the same terms.
Ponder's own notes currently give two different answers to this, and picking one is a ten-minute
decision once counsel confirms there is no institutional reason to differ from the field convention.

### Options

**Option C3-i. Follow NH-07: user-authored entities export as CC BY-SA 4.0, with the 12-month
all-rights-reserved window at creation.**
*Technically:* one licence value per entity, a creation-time choice of the 12-month window, a scheduled transition at expiry, and a test that no export of an expired entity still says "All rights reserved".
*In plain terms:* match what the AOP field already does. Credit required, share-alike required, with
a one-year private window for work in progress.

**Option C3-ii. Follow OD-25: CC BY 4.0 with ORCID attribution for everything the user authors.**
*Technically:* more permissive for reusers and it diverges from AOP-Wiki, so content moving from
Ponder into AOP-Wiki changes licence on the way.
*In plain terms:* credit required, no share-alike. Friendlier to reuse and out of step with the
repository Ponder feeds.

**Option C3-iii. Let the author choose per entity, from a short list.**
*Technically:* a licence field per entity with an allowed set, enforced at export. Most flexible,
and it produces mixed-licence exports that then need per-entity notices.
*In plain terms:* let each person decide for their own work. It respects authorship and it makes
every export a mixture that has to be explained.

### Recommendation

**C3-i**, subject to counsel confirming there is no institutional reason to diverge from the field
convention, and subject to C4. The reason to prefer it is that it is the rule the Handbook states for
this material and the rule AOP-Wiki already runs on, so content can move between the two without a
licence change. If C3-i is adopted, amend the OD-25 record so the two no longer conflict.

```
Decision:  ______________________________________________________________

OD-25 / NH-07 conflict resolved as: _____________________________________

_________________________________________________________________________
```

## C4 · How far CC BY-SA share-alike reaches into Ponder's curated rows

**What it is.** The question that controls C1, C3 and C6. When a user edits an AOP-Wiki entity,
Ponder forks it (OD-14, answered yes; task NH-11). The forked entity is derived from CC BY-SA 4.0
content. Whether Ponder's added layer on such a row is an adaptation of that content, or a separate
work sitting beside it, decides which licence the row can carry.

**Who owns it.** AOP-Wiki for the ancestry; the user and Ponder for the additions.

**Current status at `c74c6b7`.** Undecided. OD-25 records "Wiki-derived content stays BY-SA" as the
answer in principle, with no rule for where the boundary falls on a mixed row.

**Who must answer:** Counsel. This is the second question to put to them, after A1.

**Technical note.** CC BY-SA 4.0's share-alike obligation attaches to adapted material. The
candidates for a boundary are: the whole forked entity is adapted material; only the fields copied
or modified from the wiki record are adapted and newly authored fields are not; or the rating and
rationale are commentary on the wiki record and so a separate work. Whichever reading counsel
adopts, it must be expressible as a per-field or per-row rule, because the export mechanism has to
apply it without a human in the loop. A rule nobody can implement is not an answer.

**Plain-language note.** Suppose a colleague takes an existing AOP-Wiki key event, corrects one
field, and Ponder scores the evidence behind it. That page now contains material from AOP-Wiki,
material the colleague changed, and material Ponder produced. AOP-Wiki's licence says that anything
built on its content has to be shared on the same terms. The question is how much of that page counts
as "built on", and the answer has to be precise enough that the software can apply it automatically
to thousands of rows.

### Options

**Option C4-i. Broad reading: the whole forked entity carries BY-SA.**
*Technically:* one licence field per entity, trivially implementable, and it propagates BY-SA onto
Ponder's own rating layer. Consistent with C3-i, so the whole system runs on one licence.
*In plain terms:* if any part of it came from AOP-Wiki, the whole page is shared on AOP-Wiki's terms.
Simplest to implement, simplest to explain, and it gives away the most.

**Option C4-ii. Field-level reading: BY-SA attaches to wiki-derived and wiki-modified fields; newly
authored fields carry the C3 licence.**
*Technically:* needs per-field provenance, which task NA-21 is already building for the source and
status labels on every surface, and a change list, which NH-07 already requires. The export then
carries a field-level licence map.
*In plain terms:* label each part of the page by where it came from and apply the right rule to each.
More accurate and more work, and the machinery for it is already being built for another reason.

**Option C4-iii. Separate-work reading: the rating and rationale are commentary and carry Ponder's
own licence.**
*Technically:* the most favourable to the project and the hardest to defend, because the rating is
derived from the wiki record's content and refers to it continuously.
*In plain terms:* argue that Ponder's assessment is a new piece of writing about the wiki page and not
a new version of it. Attractive and the one most likely to be challenged.

**Option C4-iv. Avoid the question by not forking.**
*Technically:* contradicts OD-14 and NH-11, which are already decided and are a core interaction.
*In plain terms:* do not let people edit wiki entities at all. It removes a central feature to solve
a licensing question, which is the wrong order.

### Recommendation

**No recommendation between C4-i, C4-ii and C4-iii.** This is a determination about the scope of a
licence term applied to a specific data model, and it is counsel's to make. What can be recommended
is how to ask: bring the field-level provenance that NA-21 produces to the meeting, show counsel a
single real forked entity with each field labelled by origin, and ask them to draw the line on that
example. A boundary drawn on a concrete row can be implemented. A boundary described in the abstract
cannot.

C4-iv should be rejected, since OD-14 and NH-11 are already decided.

```
Counsel's boundary, drawn on the example row: ___________________________

_________________________________________________________________________

_________________________________________________________________________

_________________________________________________________________________
```

## C5 · Ratings and narratives generated by the language model

**What it is.** The ratings, the topic prose and the overall narrative that the language model
drafts, before and after human review.

**Who owns it.** Two separate questions: what the provider's terms say about the output, and whether
machine-generated text attracts copyright at all in the relevant jurisdiction.

**Current status at `c74c6b7`.** Undecided. The methodology page at `backend/api/app.py` lines
1783-1784 records the provider and models used. No provider key exists in this environment, so no
live call was made and the provider terms were not fetched.

**Who must answer:** Counsel.

**Technical note.** The two questions are independent and both need answers. Commercial model
providers commonly assign output rights to the customer and disclaim their own, subject to terms
about not using the output to train competing models. Separately, several jurisdictions require human
authorship for copyright to subsist, so purely machine-generated text may have no owner at all, while
the same text after substantive human editing may. Ponder's two-vote human review means that much of
the output has passed through a human judgement, which is relevant to the second question and does
not settle it.

**Plain-language note.** When the model writes a paragraph of assessment, two things are unclear: what
the company whose model wrote it allows you to do with it, and whether that paragraph is owned by
anyone at all. The first is answered by reading the provider's contract. The second is a live legal
question in most countries. For Ponder the practical consequence is modest, because a paragraph
nobody owns is a paragraph anyone may reuse, and the parts of a report that carry real value are the
quotes and the human judgements, which are covered elsewhere.

### Options

**Option C5-i. Read the provider terms, record them in the sources register, and state the position
in the Terms of Service.**
*Technically:* a sources-register entry for the provider terms with their version and access date, and a sentence in the Terms of Service stating the position on output ownership.
*In plain terms:* find out what the contract says, write it down, and tell users.

**Option C5-ii. Treat machine-generated output as unowned and label it as such in exports.**
*Technically:* a `generated` provenance flag per field, which NA-21's labelling already provides the
place for. Honest and it forecloses a claim you might later want.
*In plain terms:* say openly that this text was machine-written and claim nothing over it. Clear, and
it gives up any argument that the reviewed version is yours.

**Option C5-iii. Claim the output under the project's content licence on the basis of the human
review step.**
*Technically:* defensible for fields a human materially edited and weak for fields a human only
approved. It would need the edit history to distinguish them, which the audit trail may already
support.
*In plain terms:* argue that because a person checked and changed it, it is a human work. The
argument is only as strong as the amount of actual human editing, which varies field by field.

### Recommendation

**C5-i, plus C5-ii's labelling.** Reading the provider terms is unavoidable and cheap. The
machine-generated provenance label is worth adding regardless of the ownership answer, because it is
information a reader of a weight-of-evidence report should have. No recommendation on C5-iii, which
is counsel's call and depends on the jurisdiction.

```
Decision:  ______________________________________________________________

Provider terms say: _____________________________________________________

_________________________________________________________________________
```

## C6 · Exports, and the notice that travels with a file

**What it is.** The XML, JSON-LD, CSV, RO-Crate and PDF exports, each of which mixes material with
different owners: quoted spans (B4), wiki-derived fields (C4), user-authored fields (C3) and
machine-generated text (C5).

**Who owns it.** Everyone above, in one file.

**Current status at `c74c6b7`.** Task NF-06 specifies JSON-LD, CSV and RO-Crate exports with licence
and provenance. Task NF-08 specifies BY-SA attribution on wiki-derived exports. Task NA-22 requires
exports to be presented as submission proposals and not as replicas. The string "CC BY-SA" appears
nowhere in `backend/` or `frontend/src/` at this commit, so no export currently carries the
attribution those tasks require.

**Who must answer:** Owner alone for the mechanism; Counsel for the content of the notice, which
follows from B4, C3 and C4.

**Technical note.** An export needs a licence block at the file level and a licence reference per row
or per entity. The file-level block names every licence present and attributes AOP-Wiki, the source
publishers and the authoring users. RO-Crate is the format that carries this most naturally, since
its metadata descriptor has a place for per-entity licences, and the CSV and PDF forms need a header
block instead. A test that fails when any export contains a wiki-derived field with no BY-SA
attribution is the way to keep this true, and NF-08's acceptance criterion should say so.

**Plain-language note.** An exported report is a mixture: quotes from journals, material from
AOP-Wiki, your colleague's own writing, and text the model produced. Whoever receives that file needs
to be told which rules apply to which part, and they will not go and look it up. The notice has to be
in the file. The exact wording waits on the answers to B4, C3 and C4; the mechanism that will carry
it can be built now.

### Options

**Option C6-i. File-level licence block plus per-entity licence references, enforced by a test.**
*Technically:* an RO-Crate metadata descriptor carrying per-entity licences, an equivalent header block in the CSV and PDF forms, and the NF-08 test extension.
*In plain terms:* every export says what is in it and where each part came from, and the build fails
if one does not.

**Option C6-ii. File-level block only, naming every licence present without mapping it to rows.**
*Technically:* cheaper, and it leaves a recipient unable to tell which rows they may redistribute,
which defeats the purpose for anyone doing further work with the file.
*In plain terms:* a single paragraph at the top listing all the rules that apply somewhere in the
file. Better than nothing and not enough to act on.

**Option C6-iii. Hold exports until B4, C3 and C4 are answered.**
*Technically:* exports already exist in the product, so this would mean withdrawing a feature.
*In plain terms:* stop exporting until the rules are settled. Disproportionate, given that a correct
notice can be added once the answers arrive.

### Recommendation

**C6-i**, built now with the notice text left as a configurable constant that the answers to B4, C3
and C4 fill in. Building the mechanism does not presume any answer, and it means the answers can be
implemented in a day instead of a sprint. Add the attribution test to NF-08's acceptance criterion.

```
Decision:  ______________________________________________________________

_________________________________________________________________________
```

---

# Group D. Software dependencies

**Audience:** you, alone, for four of the five entries. D4 needs one sentence from counsel.
**This group needs no meeting.** It is here so that the meetings can see that the dependency tree
constrains nothing, and so that the earlier inventory's two incorrect figures do not travel into the
discussion. The measurements are in §2.

## D1 · A machine-readable bill of materials and a `NOTICE` file

**What it is.** The list of every component Ponder ships, with its licence, generated from metadata
instead of maintained by hand.

**Who owns it.** You produce it; the entries describe other people's work.

**Current status at `c74c6b7`.** No `NOTICE`, no SBOM, no lockfile for Python. `pyproject.toml`
declares lower bounds only (lines 14 to 34, with `pysbd==0.3.4` the single pin). The frontend has
`package-lock.json`. Plan task NF-01 adds `NOTICE` and NF-02 adds the sources register, and neither
specifies generation from metadata.

**Who must answer:** Owner alone.

**Technical note.** With a Python lockfile in place, an SPDX or CycloneDX SBOM is one command in CI
and the `NOTICE` file can be generated from it, which keeps the two consistent by construction.
NF-02's acceptance criterion already fails on a name in `NOTICE` that is absent from the sources
register, so generation from a single source satisfies it directly. The one package that resolves to
nothing, `cuda-toolkit`, is handled in D2.

**Plain-language note.** Instead of listing by hand every piece of software Ponder is built from,
have the build produce the list. It stays correct when dependencies change, which a hand-maintained
list does not. This is also the artefact counsel will ask for if they want to see what is inside the
product.

### Options

**Option D1-i. Commit a hash-locked Python resolution, generate the SBOM in CI, generate `NOTICE`
from the SBOM.**
*Technically:* one lockfile, one CI step emitting SPDX or CycloneDX, and a generator writing `NOTICE` from that output, which satisfies NF-02 by construction.
*In plain terms:* pin the versions, let the build write the list, and let the list write the credits
file. One setup, then it maintains itself.

**Option D1-ii. Maintain `NOTICE` by hand from the §2 measurement.**
*Technically:* correct on the day it is written and stale after the next dependency change.
*In plain terms:* type the list once. Faster today and wrong within a month.

**Option D1-iii. Defer until the code licence is decided.**
*Technically:* the SBOM is independent of the licence choice and is an input to it.
*In plain terms:* waiting gains nothing, because this list is the thing that tells you whether a
licence choice is available.

### Recommendation

**D1-i**, and it is the item in this group worth doing first. It is also the prerequisite for the
NA-27 image labels in A4 and for the `NOTICE` entries that B5, B6 and D3 each need.

```
Decision:  ______________________________________________________________
```

## D2 · Fifteen proprietary NVIDIA components in the development environment

**What it is.** Fifteen `nvidia-*` distributions carrying `LicenseRef-NVIDIA-Proprietary`, which
arrive through `torch`, which arrives through `sentence-transformers`. One further distribution,
`cuda-toolkit`, publishes no licence in any metadata field.

**Who owns it.** NVIDIA.

**Current status at `c74c6b7`.** Present in the `ponder-test` environment. Plan task NA-27 specifies
CPU-only torch for the image, installed from the PyTorch CPU index, which removes them from what is
distributed.

**Who must answer:** Owner alone.

**Technical note.** This is a redistribution question and places no constraint on the licence of
Ponder's own source. NVIDIA's end-user terms permit redistribution of the runtime components under
conditions; the simpler path is to not include them. The risk is drift between the development
environment and the image, which a CI assertion removes.

**Plain-language note.** Installing the machine-learning library pulls in a pile of NVIDIA graphics
components, most of which carry NVIDIA's own commercial terms. Ponder does not need them, because
the embedding model runs perfectly well on an ordinary processor. The plan already says to build the
image without them. The thing to add is a check that fails the build if they ever come back.

### Options

**Option D2-i. CPU-only torch in the image, plus a CI assertion that no `nvidia-*` distribution is
present in the built image.**
*Technically:* the CPU wheel index in the image build, plus a check over the installed distributions in the built image that fails on any name beginning `nvidia-`.
*In plain terms:* build without them and make the build refuse to ship them.

**Option D2-ii. CPU-only torch, with no assertion.**
*Technically:* the install line alone carries the property, and nothing detects a later change to it.
*In plain terms:* the current plan. It depends on nobody changing the install line later.

**Option D2-iii. Keep GPU torch and satisfy NVIDIA's redistribution conditions.**
*Technically:* relevant only if a GPU deployment is planned. OD-49 records CPU, 8 vCPU and 16 GB as
the minimum, with a GPU as a later option.
*In plain terms:* only worth considering the day a GPU deployment is planned.

### Recommendation

**D2-i.** The assertion is three lines in the CI job that NA-27 already defines, which currently
fails on `.env`, `secret.key` and `*.duckdb` in the image.

```
Decision:  ______________________________________________________________
```

## D3 · The build-time package carrying CC-BY-4.0 data

**What it is.** `caniuse-lite`, the browser-support data table, licensed CC-BY-4.0. The earlier
inventory treated it as an attribution obligation on the distributed build and proposed a task for
it.

**Who owns it.** The caniuse project.

**Current status at `c74c6b7`.** Marked `dev` in `package-lock.json`, so it is a build input. Whether
any of its data is inlined into the emitted bundle by the build toolchain was not checked.

**Who must answer:** Owner alone.

**Technical note.** The check is to search the production bundle for caniuse-derived data after
`npm run build`. CC BY 4.0 attaches to distributed copies of the licensed material; a build tool that
reads a data table and emits CSS prefixes does not normally copy the table into its output.

**Plain-language note.** One of the build tools uses a table of browser capabilities that carries a
Creative Commons licence. That table is consulted while the site is being built and does not normally
end up in the finished site. One search of the built files settles it, and if the answer is that
nothing is copied through, there is no obligation and no task.

### Options

**Option D3-i. Check the built bundle once and record the result in the sources register.**
*Technically:* run the production build and search the emitted assets for caniuse-derived data; record the finding in the sources register under NF-02.
*In plain terms:* look, write down what you found, and move on.

**Option D3-ii. Attribute it unconditionally in `NOTICE`.**
*Technically:* costs one line and over-attributes.
*In plain terms:* credit it anyway, in case. Harmless, and it leaves a reader of `NOTICE` believing
something is in the product that is not.

### Recommendation

**D3-i**, and if nothing is inlined, record that finding so the question does not have to be asked
again.

```
Result of the check: ____________________________________________________
```

## D4 · Base images and the aggregate of Debian licences

**What it is.** The `node:22` and `python:3.12-slim` base images that NA-27 builds on, each carrying
hundreds of Debian packages with their own licences, including GPL-licensed system components.

**Who owns it.** The Debian contributors and the image maintainers.

**Current status at `c74c6b7`.** Specified in NA-27, not yet built.

**Who must answer:** Counsel, for one sentence.

**Technical note.** The usual position is that a container image is an aggregation of independent
works and not a derivative of them, so the GPL components in the base layer do not reach the
application layer. That position is widely held and is not universal, and since a published image is
a distribution it is worth one line from counsel on record.

**Plain-language note.** A container image is like a shipping box holding an operating system and
your program side by side. The usual view is that putting two things in the same box does not make
one a version of the other, so the operating system's rules stay with the operating system. It is
the standard view and it is worth hearing counsel say it once, because publishing an image is
publishing all of it.

### Options

**Option D4-i. Pin base images by digest, include the base layer in the SBOM, and get counsel's one
sentence on aggregation.**
*Technically:* digest pinning is already in NA-27; the addition is an SBOM pass over the base layer so its components are listed instead of assumed.
*In plain terms:* know exactly which base you shipped, list what is in it, and have the aggregation
view confirmed once.

**Option D4-ii. Use a minimal or distroless base to shrink the aggregate.**
*Technically:* fewer components and a harder build, since the Python and Node runtimes have to be
assembled.
*In plain terms:* ship a smaller box with less in it. It reduces the surface and costs build effort.

**Option D4-iii. Keep images private indefinitely.**
*Technically:* no distribution, so no question. Conflicts with OD-31's intent to publish once OD-07
closes.
*In plain terms:* never publish the image. It removes the question and also the convenience that
made the image worth building.

### Recommendation

**D4-i.** NA-27 already specifies digest pinning. The addition is the SBOM coverage of the base layer
and the question to counsel, which can ride along with the Group B meeting.

```
Counsel's sentence: _____________________________________________________

_________________________________________________________________________
```

## D5 · Two tasks in the earlier inventory that do not exist and are not needed

**What it is.** The earlier inventory referred to tasks NF-09 (resolve 76 unlicensed Python packages)
and NF-10 (attribute the CC-BY npm package in the distributed build). Neither identifier exists in
`PONDER_REVISED_PLAN_2026-12-09.md`, whose NF series runs NF-01 to NF-08.

**Who must answer:** Owner alone.

**Technical note.** Both were created to address the two measurements §2 corrects. The work that
remains is smaller: one package to resolve (`cuda-toolkit`, D2), one check to run (D3), and
one generation pipeline to build (D1). Proposed replacement entries are in §6 of this document, with
identifiers that do not collide with the existing series.

**Plain-language note.** Two jobs on the earlier list came from the two mismeasurements. They can be
struck. What is left is much smaller.

### Options

**Option D5-i. Strike NF-09 and NF-10; add the three real tasks proposed in §6.**
*Technically:* two strikes and three insertions in the plan, with the replacement task texts given in §6.3.
*In plain terms:* remove the two phantom jobs and add the three that are real.

**Option D5-ii. Keep a reduced NF-09 covering the single unresolved package.**
*Technically:* the scope becomes one distribution, which NL-LIC-01 already covers, so the identifier would duplicate it.
*In plain terms:* keep one of them, scoped down to the one package it applies to.

### Recommendation

**D5-i.** The proposed task texts are in §6 and can be pasted into the plan as they stand.

```
Decision:  ______________________________________________________________
```

---

# Group E. Personal data and the hosted instance

**Audience:** the Data Protection Officer, with counsel for E1 and E3.
**One meeting covers this group.** These are not licence questions and they sit here because the
same conversation answers both. Nothing in this group is legal advice; GDPR determinations belong to
the DPO.

## E1 · Who is the controller, for the test instance and for the later university instance

**What it is.** Under GDPR the controller is whoever determines the purposes and means of processing,
and it is the role that carries the obligations. Ponder will have two deployments with potentially
different answers.

**Who owns it.** You personally, or the institution, depending on the answer.

**Current status at `c74c6b7`.** Open as OD-24 (which legal entity operates a hosted Ponder, and so
its governing law and its controller or processor role). OD-30 is partly decided: development runs on
uv in WSL and deployment is by Docker image; the host is still open, with the plan noting that a
university VM keeps data under the institution and helps OD-24.

**Who must answer:** DPO and Counsel.

**Technical note.** A cloud VM you administer personally, holding other researchers' accounts and
their uploaded project content, makes you the controller personally. That carries the full set of
obligations, including the records of processing, the privacy notice, the breach notification duty
and the data-subject rights machinery. A university VM under an institutional agreement usually makes
the institution the controller, with you as the person operating it. The two cases differ in who is
exposed, not in what has to be built.

**Plain-language note.** The question is whose name is on the data. If you run Ponder on a machine
you rented yourself and colleagues use it, the legal responsibility for their personal data is yours
personally. If it runs on a university machine under a university agreement, the responsibility is
the university's. The second is almost always better for an individual researcher, and it takes
longer to arrange, which is the only reason to consider the first.

### Options

**Option E1-i. University VM, institution as controller, from the first instance that anyone other
than you can reach.**
*Technically:* the deployment target changes and the application does not; the image and compose file NA-27 produces run the same either way.
*In plain terms:* arrange the institutional hosting before you let any colleague in. Slower to start
and it puts the responsibility where it belongs.

**Option E1-ii. Personal cloud VM for a closed test with named colleagues, under a written
understanding, then move.**
*Technically:* needs a privacy notice, a defined purpose and a short retention period even for a
closed test, since the data is personal data regardless of how few people are involved. Task NT-05
covers the notice.
*In plain terms:* a small private trial on your own machine while the university route is arranged.
Workable, and it needs the privacy notice written first, not after.

**Option E1-iii. Single-user instance, reachable only by you, until the institutional route exists.**
*Technically:* no third-party personal data, so the controller question does not arise yet. This is
what gate G6 already requires.
*In plain terms:* nobody else uses it until the hosting question is settled. It is the current plan
and it costs you external feedback for a while.

### Recommendation

**E1-iii now, E1-i as the target.** E1-ii is available if the institutional route is slow and it is
the option that needs the privacy notice (NT-05) in place first. Gate G6 already states the
condition; this entry supplies the reason.

```
Decision:  ______________________________________________________________

DPO said: _______________________________________________________________

_________________________________________________________________________
```

## E2 · Attribution that survives account deletion

**What it is.** When a user is deleted, their ORCID iD and name remain on the audit trail and on the
validations they made.

**Who owns it.** The data subject.

**Current status at `c74c6b7`.** OD-06 is answered: the iD and name stay on the audit trail, and the
privacy notice must document it. Tasks NS-11 and NS-12 implement it.

**Who must answer:** DPO, to confirm the basis.

**Technical note.** Retaining an identifier after an erasure request needs a stated basis, and the
usual ones here are the integrity of the scientific record and the legitimate interest in an
auditable assessment trail. The basis has to be in the privacy notice before the first user signs
up, since it is an exception to an expectation most users will have. The scope matters too: an iD on
an audit entry is different from an iD displayed next to a validation in the shared bank, and the
DPO may answer differently for the two.

**Plain-language note.** If a colleague asks to have their account deleted, their name stays attached
to the judgements they made, because an assessment whose reviewers can vanish is not auditable. That
is a defensible position and it is an exception to what people normally expect when they ask to be
deleted, so it has to be stated plainly before they sign up, and not explained afterwards.

### Options

**Option E2-i. Retain iD and name on the audit trail and on validations, documented in the privacy
notice and shown at sign-up.**
*Technically:* NS-11 and NS-12 already implement the retention; the addition is the notice text and a sign-up screen that shows it before the account exists.
*In plain terms:* keep the attribution, say so clearly up front.

**Option E2-ii. Retain on the audit trail, pseudonymise in the shared bank display.**
*Technically:* the trail stays complete and the public surface shows a stable pseudonym. Preserves
auditability for an administrator and reduces the visible footprint.
*In plain terms:* the record keeps the name, the screen shows a code. A middle position the DPO may
prefer.

**Option E2-iii. Full erasure including the audit trail.**
*Technically:* breaks the two-vote record and the ability to say who validated what.
*In plain terms:* delete everything. It satisfies the most literal reading of the right to erasure
and destroys the audit property Ponder exists to provide.

### Recommendation

**E2-i or E2-ii, with the choice being the DPO's.** E2-i is what OD-06 already records. E2-ii is
worth putting to the DPO as the alternative, since it preserves the same audit property with a
smaller visible footprint. E2-iii should be argued against, and the argument is that the record of
who validated a piece of evidence is the thing that makes the assessment checkable.

```
Decision:  ______________________________________________________________

_________________________________________________________________________
```

## E3 · Retention periods

**What it is.** How long inactive accounts, pending accounts that were never approved, project
content and the audit log are kept.

**Current status at `c74c6b7`.** Open as OD-26, recorded as "Counsel decides".

**Who must answer:** DPO and Counsel.

**Technical note.** Each class needs its own period and its own basis, and the implementation needs a
scheduled job plus a test. Pending accounts never approved are the easiest case and the one most
often forgotten, since they hold personal data for an account that never existed.

**Plain-language note.** Keeping personal data forever is not allowed, so each kind of record needs a
stated lifetime. The one most likely to be overlooked is the pile of sign-up requests you never
approved, which still contain names and email addresses.

### Options

**Option E3-i. Per-class periods proposed by you, confirmed by the DPO, enforced by a scheduled job
with a test.**
*Technically:* a retention table in configuration, one scheduled job per class, and a test asserting that a record past its period is gone after the job runs.
*In plain terms:* propose numbers, have them checked, and make the software do the deleting.

**Option E3-ii. One short period for everything except the audit trail.**
*Technically:* simplest to implement and it may delete project content a user still wants.
*In plain terms:* one rule for everything. Easy to build and blunt in use.

**Option E3-iii. Retain until the user asks.**
*Technically:* conflicts with the storage-limitation principle.
*In plain terms:* keep it all until someone complains. Not available under GDPR.

### Recommendation

**E3-i.** Bring draft numbers to the DPO meeting instead of an open question, because a DPO reviewing
a proposal moves faster than a DPO writing one. Suggested starting points to put in front of them:
pending unapproved accounts 90 days, inactive accounts 24 months after last sign-in with a warning at
23, project content for the life of the account, audit log for the period the institution's own
policy sets for research records.

```
Pending accounts: ______  Inactive accounts: ______  Audit log: ______

Project content: ________________________________________________________
```

## E4 · Per-user provider API keys

**What it is.** Each user supplies their own language-model provider key, which Ponder stores
encrypted.

**Current status at `c74c6b7`.** OD-05 is answered, and task NS-06 implements authenticated
encryption with a key-encryption key held outside `data/`, supplied as an environment variable or a
Docker secret at run time. NA-27 specifies that keys and the KEK arrive at run time and are never in
the image.

**Who must answer:** Owner alone; mention to the DPO for completeness.

**Technical note.** A provider key is a credential and not personal data in itself, and it is
attributable to a named user, which brings it inside the account record. The design is sound. The
residual question is what happens to stored keys when the KEK is rotated or lost, and what the user
is told about where their key goes.

**Plain-language note.** Users paste their own API key in, and Ponder keeps it scrambled with a
master key kept outside the data directory. That is the right design. The two things to write down
are what happens if the master key is lost, which is that every stored key becomes unrecoverable and
users must re-enter theirs, and a plain sentence in the terms telling users their key is sent to the
provider on their behalf.

### Options

**Option E4-i. Keep the NS-06 design, document the key-loss behaviour and the provider forwarding in
the Terms of Service.**
*Technically:* no code change beyond NS-06; two clauses in the Terms of Service and a line in the operator runbook covering KEK rotation and loss.
*In plain terms:* build as planned, and tell users the two things they need to know.

**Option E4-ii. Do not store keys; hold them for the session only.**
*Technically:* removes the storage question and breaks any background or scheduled run.
*In plain terms:* ask for the key every session. Safer and much less convenient, and it rules out
long runs that outlive a session.

### Recommendation

**E4-i.** OD-05 and NS-06 already settle the mechanism. The addition is two sentences in the Terms of
Service.

```
Decision:  ______________________________________________________________
```

## E5 · The Evidence-bank sharing clause and what users are agreeing to

**What it is.** Statements extracted and validated in any project, including private ones, become
shared evidence visible to all users, and bank entries survive account or project deletion.

**Current status at `c74c6b7`.** Specified in the plan's Terms of Service outline at line 631, with
the user granting a licence for it under OD-25 and pseudonymisation per OD-06.

**Who must answer:** DPO and Counsel together. This entry sits across both.

**Technical note.** The clause is unusual enough that burying it in a long Terms of Service is a
poor fit for the expectation it defeats. A user working in a project marked private will reasonably
expect its contents to be private. The content shared is a quote from a published paper plus its
binding, which is low-sensitivity, and the surprise is in the mechanism and not in the sensitivity.
A separate, explicit acknowledgement at sign-up and a visible marker on the project screen are the
two mechanisms that make the expectation match the behaviour.

**Plain-language note.** If a colleague works in a project they marked private, the quotes they pull
out of papers still become visible to everyone else on the instance. That is a deliberate and
sensible design, since evidence found once should not have to be found again. It also directly
contradicts what the word "private" leads people to expect. Telling them once at sign-up and showing
it on the project screen is what makes it fair.

### Options

**Option E5-i. Explicit separate acknowledgement at sign-up, plus a persistent marker on every
project screen.**
*Technically:* a separate consent checkbox recorded with its timestamp and the terms version, plus a persistent banner on the project view.
*In plain terms:* make them tick a box that says it, and show it where they work.

**Option E5-ii. Terms of Service clause only.**
*Technically:* legally the minimum and it leaves the expectation gap intact.
*In plain terms:* put it in the terms and rely on people reading them, which they do not.

**Option E5-iii. Let the user opt a project out of bank sharing.**
*Technically:* weakens the shared-evidence property that makes the bank valuable and is the option a
cautious reviewer will ask for.
*In plain terms:* allow a fully private project. It costs the shared benefit and removes the
objection entirely.

### Recommendation

**E5-i.** It keeps the design property that makes the bank worth having and closes the expectation
gap. Put E5-iii to the DPO as the fallback, since a DPO uncomfortable with E5-i will propose
something like it, and it is better to arrive with it already considered.

```
Decision:  ______________________________________________________________

DPO said: _______________________________________________________________

_________________________________________________________________________
```

## E6 · ORCID iDs and affiliations inside exported files

**What it is.** Exports attribute contributions by ORCID iD and name, which means personal data
leaves the system inside a file.

**Current status at `c74c6b7`.** Implied by OD-25's ORCID attribution and by the NF-06 export tasks.
Not separately tracked.

**Who must answer:** DPO.

**Technical note.** An ORCID iD is a public professional identifier the researcher chose to publish,
which puts it at the low end of the range, and it remains personal data. The point worth raising is
that an export is a copy outside Ponder's control, so erasure and rectification cannot reach it. The
privacy notice should say so.

**Plain-language note.** When someone exports a report, the names and ORCID identifiers of the people
who contributed go into the file. Once that file is on somebody's laptop, Ponder cannot delete or
correct it. That is unavoidable and it needs saying in the privacy notice, because a user who later
asks to be deleted should not be surprised.

### Options

**Option E6-i. Attribute by ORCID iD in exports, with a statement in the privacy notice that exported
copies are outside Ponder's control.**
*Technically:* no change to the export schema; one paragraph in the privacy notice covering copies that leave Ponder's control.
*In plain terms:* keep the credit, warn about the copies.

**Option E6-ii. Attribute by ORCID iD only where the contributor has opted in; pseudonym otherwise.**
*Technically:* a per-user preference, and it produces exports with mixed attribution.
*In plain terms:* let each person choose whether their name goes into exported files.

**Option E6-iii. Pseudonymous attribution in exports, with the mapping held inside Ponder.**
*Technically:* protects the identifier and weakens the scientific attribution that OD-25 is built on.
*In plain terms:* use codes in exported files. It protects privacy and takes away the credit that
makes people willing to validate.

### Recommendation

**E6-i**, with E6-ii as the DPO's likely amendment and an acceptable one. E6-iii works against the
attribution model OD-25 adopts.

```
Decision:  ______________________________________________________________
```

---

# Group F. Name, citation and repository identity

**Audience:** the technology transfer office for F1, you alone for the rest.

## F1 · The name "Ponder" and the brand assets

**What it is.** The word "Ponder" as a product name, and the visual assets under `design/brand/` and
`frontend/public/`.

**Who owns it.** You, or the institution, depending on the same assignment question as A1.

**Current status at `c74c6b7`.** `design/brand/favicon` and 24 image assets under
`frontend/public/`. No trademark search has been recorded. "Ponder" is an ordinary English word in
common use, including as the name of existing software products.

**Who must answer:** TTO.

**Technical note.** Trademark is separate from copyright and is not addressed by any licence choice
in Group A. A permissive code licence does not grant rights in the name, and projects commonly add a
sentence reserving the mark. The risk here is a collision in the relevant class, which a search
answers and guesswork does not.

**Plain-language note.** The licence decides what people may do with the code. It does not decide
who may use the name. "Ponder" is a common word and other software already uses it, so the question
is whether anyone has registered it in a way that would stop you using it for a scientific tool. A
search before any public launch is cheap; discovering a conflict after a paper is published is not.

### Options

**Option F1-i. Trademark clearance search through the TTO before any public release.**
*Technically:* a search in the relevant trademark classes, in the jurisdictions where the tool will be published, commissioned through the TTO.
*In plain terms:* ask the office that does this to check, before the name is on a paper.

**Option F1-ii. Use the name without a search and add a name-reservation sentence to the licence
file.**
*Technically:* common practice for research software and it leaves the collision risk unexamined.
*In plain terms:* carry on and reserve the name in writing. It is what most academic projects do, and
it does not tell you whether the name is free.

**Option F1-iii. Choose a distinctive name before publication.**
*Technically:* a rename touches the package name, the image name, the repository, the interface strings and any DOI already minted, so the cost rises sharply after the first release.
*In plain terms:* pick a word nobody else uses. It removes the risk and costs the recognition the
current name has already built.

### Recommendation

**F1-i, before the first publication that names the tool**, with F1-ii's reservation sentence added
to whatever licence file Group A eventually produces. No recommendation on F1-iii, which depends on
what the search finds.

```
Decision:  ______________________________________________________________

TTO said: _______________________________________________________________
```

## F2 · Repository identity files

**What it is.** `LICENSE`, `NOTICE`, `CITATION.cff`, `codemeta.json` and a `license` field in
`pyproject.toml`, which plan task NF-01 bundles together.

**Current status at `c74c6b7`.** None of them exist. `pyproject.toml` has no `license` field.
NF-01's acceptance criterion is a test that parses `CITATION.cff` and `codemeta.json` and checks
that both agree with `pyproject.toml` on name, version and licence.

**Who must answer:** Owner alone, with the `LICENSE` half waiting on A1.

**Technical note.** NF-01 as written cannot be completed while A1 is open, because three of the five
files carry a licence field and the test asserts they agree. The task should be split so that the
citation and metadata half can land now and the licence half lands with A1.

**Plain-language note.** The plan bundles the licence file together with the citation and metadata
files. The citation files are useful immediately and have nothing to do with the licence decision.
Splitting the task lets you do the useful half now without taking the decision by accident.

### Options

**Option F2-i. Split NF-01 into a metadata half (now) and a licence half (after A1).**
*Technically:* `CITATION.cff` and `codemeta.json` land with the licence field set to `NOASSERTION`,
and the consistency test checks agreement and not any particular value.
*In plain terms:* write the citation files now, saying the licence is undecided, and fill in the
value when the decision arrives.

**Option F2-ii. Hold all of NF-01 until A1 closes.**
*Technically:* the single task stays as written, and its acceptance test cannot pass while the licence value is undetermined.
*In plain terms:* wait for everything. It delays files that would be useful today.

### Recommendation

**F2-i.** The proposed split is in §6. Make sure the consistency test checks that the three files
agree with each other, and does not assert a particular licence string, so that it keeps passing
across the change.

```
Decision:  ______________________________________________________________
```

## F3 · Funder and institutional open-science conditions

**What it is.** Whether any grant funding Ponder's development carries an open-science or
open-source obligation, or a restriction, that constrains A1.

**Current status at `c74c6b7`.** Not recorded anywhere in the repository. No funder is named in
`README.md` or `pyproject.toml`.

**Who must answer:** Counsel and the institution's research office; you supply the grant references.

**Technical note.** Horizon Europe, national funders and institutional policies increasingly require
that research software be made open under a recognised licence, and some require a specific family.
Several explicitly accept copyleft; some exclude non-OSI licences, which would remove option A1-vii.
This is an input to A1 and should be established before the A1 meeting, not during it.

**Plain-language note.** Whoever paid for the work may already have decided part of this. Many
funders now require that software produced with their money be released openly, and some say which
licences count. Finding the clause in the grant agreement before the meeting saves the meeting.

### Options

**Option F3-i. Retrieve the relevant grant agreements, extract the software and data clauses, and
bring them to the A1 meeting.**
*Technically:* the clauses go into the sources register alongside the other recorded terms, so the constraint is visible to anyone reading the project's provenance.
*In plain terms:* read the contracts first.

**Option F3-ii. Ask counsel to establish it as part of the A1 discussion.**
*Technically:* no preparation, and the meeting may have to adjourn while the agreements are retrieved.
*In plain terms:* let the meeting find out. Slower, and the meeting may have to reconvene.

### Recommendation

**F3-i.** It is the cheapest way to shorten the A1 meeting, and a funder clause that mandates an open
licence would settle a large part of A1 before it is discussed.

```
Funder(s) and grant number(s): __________________________________________

Clause found: ___________________________________________________________
```

## F4 · A persistent identifier and a citation for the software

**What it is.** A DOI for the software itself, so that the tool can be cited in the papers that use
it, separately from any methods paper.

**Current status at `c74c6b7`.** No `CITATION.cff`, no DOI. Plan task NF-05 covers persistent
identifiers under OD-08.

**Who must answer:** Owner alone.

**Technical note.** A Zenodo deposit tied to a GitHub release mints a version DOI plus a concept DOI,
which is the convention for research software and the one AOPWikiRDF already follows. The deposit
requires a licence to be selected in Zenodo's metadata, so this step waits on A1, and
`CITATION.cff` does not.

**Plain-language note.** Researchers who use Ponder will need something to cite. A DOI minted from a
release gives them a stable reference that points at the exact version they used, which matters for a
tool whose outputs depend on its version. The deposit asks for a licence, so it waits for the Group A
decision. The citation file can be written now.

### Options

**Option F4-i. `CITATION.cff` now; Zenodo deposit and DOI after A1.**
*Technically:* `CITATION.cff` carries no licence requirement; the Zenodo deposit form requires a licence selection, which is what defers the DOI.
*In plain terms:* write the citation file today, mint the identifier when the licence is settled.

**Option F4-ii. Both after A1.**
*Technically:* the NF-01a consistency test then has nothing to parse until A1 closes.
*In plain terms:* wait for the decision before doing either. It holds back a file that costs ten
minutes and helps immediately.

**Option F4-iii. Zenodo deposit with restricted access now.**
*Technically:* a closed deposit still mints a DOI and the metadata would carry no licence, which is
unusual and confusing for anyone who finds it.
*In plain terms:* reserve an identifier now and show nothing behind it. It creates a record that
cannot be acted on.

### Recommendation

**F4-i**, as part of the F2-i split.

```
Decision:  ______________________________________________________________
```

---

## 3. Licence decision matrices

### 3.1 How to read these

Two tables cover the same seven candidate licences across the seven dimensions that differ for this
project. They are split only so that each prints on a portrait page. The rows are the realistic
choices for entry A1; MIT and BSD-3-Clause share a row because their practical effect here is the
same.

Each cell describes the usual effect of that licence. None of it is a legal determination, and where
a cell matters to your decision it should be confirmed by counsel.

### 3.2 Matrix 1: what each licence does to use and to forks

| Licence | Someone hosts a modified Ponder | Someone ships a closed fork | Obligations on your own test instance |
|---|---|---|---|
| No licence (current) | Not permitted at all | Not permitted at all | None; nobody else may run it |
| AGPL-3.0 | Must offer source to its users | Not permitted | Source must be offered to your users |
| AGPL-3.0 + commercial | Same, unless they buy other terms | Permitted under the paid terms | Same as AGPL |
| MPL-2.0 | Permitted, no source duty | Permitted around modified files | None |
| Apache-2.0 | Permitted, no source duty | Permitted | None |
| MIT / BSD-3-Clause | Permitted, no source duty | Permitted | None |
| Source-available | Usually forbidden by the terms | Forbidden | None |

### 3.3 Matrix 2: what each licence does to adoption and to your options

| Licence | Institutional policy | Collaborator uptake | Dual licensing stays open | Fits the current tree |
|---|---|---|---|---|
| No licence (current) | Always acceptable | None possible | Yes | Yes |
| AGPL-3.0 | Often refused by companies, varies by institution | Reduced | Only with a CLA | Yes |
| AGPL-3.0 + commercial | Needs TTO involvement | Reduced | Yes, by design | Yes |
| MPL-2.0 | Widely accepted | Good | Only with a CLA | Yes |
| Apache-2.0 | Widely accepted | Highest | No, once released | Yes |
| MIT / BSD-3-Clause | Widely accepted | Highest | No, once released | Yes |
| Source-available | Often refused by funders | Low | Yes | Yes, and not open source |

**"Fits the current tree"** is the only column engineering can answer on its own, and it reports the
§2 measurement: every row is available. The remaining columns are judgements about institutions and
people, offered as background for the meeting.

### 3.4 Matrix 3: the content licence, which is a separate decision

This matrix covers entries C3 and C4. The choice here is constrained by AOP-Wiki's CC BY-SA 4.0
ancestry in a way the code licence is not.

| Content licence | Content can move into AOP-Wiki | Reuse by others | Mixed exports | Fits NH-07 |
|---|---|---|---|---|
| CC BY-SA 4.0 | Yes, same terms | Credit and share-alike | Single rule, simplest | Yes |
| CC BY 4.0 | Yes, absorbed into BY-SA | Credit only | Two rules per export | Conflicts with NH-07 |
| CC0 | Yes | No conditions | Two rules per export | Conflicts with NH-07 |
| Author's choice per entity | Depends per entity | Varies | Per-entity notices | Partly |

**The constraint that makes this different from Matrix 1:** the code licence is unconstrained by the
dependency tree, and the content licence is constrained by the share-alike term on the AOP-Wiki
material that much of Ponder's content descends from. Entry C4 is where that constraint is measured.

---

## 4. Checklist to complete and hand back

Tick the box when the item is answered, write the answer on the rule, and initial the margin. Items
are ordered so that the ones that unblock others come first.

### 4.1 Before the meetings (you, on your own)

- [ ] **F3** Grant agreements retrieved and the software clause extracted
      `_____________________________________________________________________`
- [ ] **A1 pre-work** Institutional IP policy located; is Ponder assigned to the institution?
      `_____________________________________________________________________`
- [ ] **D1** Python lockfile committed and an SBOM generated
      `_____________________________________________________________________`
- [ ] **C4 pre-work** One real forked entity printed with every field labelled by origin, to take
      into the meeting
      `_____________________________________________________________________`

### 4.2 Counsel and TTO (Group A, one meeting)

- [ ] **A1** Code licence chosen: `______________________________________________`
- [ ] **A1** Does institutional policy permit copyleft? yes / no `________________`
- [ ] **A1** Does the institution want to retain a commercial option? yes / no `___`
- [ ] **A2** One licence for the whole repository? yes / no `_____________________`
- [ ] **A5** Contributor arrangement: none / DCO / CLA / closed for now `_________`
- [ ] **F1** Trademark clearance search on "Ponder" requested? yes / no `_________`
- [ ] **A1** Date the `LICENSE` file may be committed: `__________________________`

### 4.3 Counsel (Group B, one meeting)

- [ ] **B1** Letter to the OECD sent on `___________` by `_______________________`
- [ ] **B1** Interim position on the verbatim Handbook text: `____________________`
- [ ] **B1** Is the AOP-Wiki-served route (option B1-ii) available? yes / no / ask
      `_____________________________________________________________________`
- [ ] **B4** Rule for a verbatim span stored in a shared, reusable bank
      `_____________________________________________________________________`
- [ ] **B4** Is the quotation exception relied on? yes / no `_____________________`
- [ ] **B3** Terms of `reference/aop-wiki.xsd` recorded: `__________________________`
- [ ] **D4** Container image treated as an aggregation? yes / no `________________`
- [ ] **B7** GD 184 and No. 344 included in the OECD letter? yes / no `___________`

### 4.4 Counsel (Group C, same meeting or the next)

- [ ] **C4** Where share-alike stops, drawn on the example row
      `_____________________________________________________________________`
      `_____________________________________________________________________`
- [ ] **C3** Licence for user-authored KEs, KERs and AOPs: `_____________________`
- [ ] **C3** NH-07 and OD-25 conflict resolved in favour of: `___________________`
- [ ] **C1** Two licence fields per bank row approved? yes / no `________________`
- [ ] **C2** Validation records carry no separate licence? yes / no `____________`
- [ ] **C5** Provider output terms read and recorded? yes / no `_________________`
- [ ] **C5** Position on copyright in machine-generated text: `__________________`

### 4.5 Data Protection Officer (Group E, one meeting)

- [ ] **E1** Controller for the test instance: `_________________________________`
- [ ] **E1** Controller for the university instance: `___________________________`
- [ ] **E2** Attribution after deletion: full / pseudonymous in bank / erased `___`
- [ ] **E3** Retention, pending accounts `_______` inactive accounts `___________`
- [ ] **E3** Retention, audit log `______________` project content `_____________`
- [ ] **E5** Evidence-bank sharing: explicit acknowledgement at sign-up? yes / no
      `_____________________________________________________________________`
- [ ] **E5** Per-project opt-out offered? yes / no `_____________________________`
- [ ] **E6** ORCID iD in exports: always / opt-in / pseudonymous `_______________`
- [ ] **E4** Key-loss behaviour and provider forwarding stated in the terms? yes / no

### 4.6 Engineering decisions you can take alone, with no meeting

- [ ] **A4** `org.opencontainers.image.licenses=NOASSERTION` set in NA-27
- [ ] **A4** D-05 record amended so it no longer says MIT
- [ ] **A3** `GET /prompts/{id}` requires sign-in before any shared instance
- [ ] **B2** Attribution header added to each file under `docs/data/`
- [ ] **B2** Attribution added to the landing-page figure caption
- [ ] **B3** CI assertion added: no AOP-Wiki snapshot inside the image
- [ ] **B4** Methodology page corrected: Europe PMC licences vary per article
- [ ] **B5** `all-MiniLM-L6-v2` licence read off the model card and the three code sites corrected
- [ ] **B5** Embedding model revision pinned at the single load site
- [ ] **D1** `NOTICE` generated from the SBOM
- [ ] **D2** CI assertion added: no `nvidia-*` distribution in the built image
- [ ] **D3** Built bundle checked for inlined `caniuse-lite` data; result recorded
- [ ] **D5** NF-09 and NF-10 struck from the plan
- [ ] **F2** NF-01 split; `CITATION.cff` and `codemeta.json` written with `NOASSERTION`
- [ ] **C6** Export licence-block mechanism built, with the notice text left configurable

### 4.7 The one thing that must not happen before 4.2 is complete

- [ ] No `LICENSE` file is committed.
- [ ] No image is pushed to a public registry.
- [ ] No instance is reachable by anyone other than the owner.

---

## 5. Crosswalk to the plan's identifiers

Every entry in this document maps to something already tracked, except where the final column says
otherwise. Plan references are to `docs/audit/2026-12-09/PONDER_REVISED_PLAN_2026-12-09.md`.

| Entry | Plan identifiers | Plan line | Status of the plan's answer |
|---|---|---|---|
| A1 | OD-07, D-05 | 1524 | Open; "ask institutional counsel" |
| A2 | NF-01 | 494 | Not separately tracked |
| A3 | prompt registry routes | app.py 267-304 | Not tracked as a licensing item |
| A4 | OD-31, NA-27, D-05 | 1548, 222 | Conflict between D-05 and OD-07 |
| A5 | NF-01 | 494 | Not tracked |
| B1 | sources register | 1583 | "OECD terms; to record" |
| B2 | docs/data/README.md | n/a | Stated in the README, absent from the files |
| B3 | NA-27, sources register | 230, 1591 | Mount property specified, not asserted in CI |
| B4 | OD-25, NF-04 | 1542, 976 | Open; no per-article licence field |
| B5 | R-15, NA-27 | 1057, 233 | Discrepancy recorded, not resolved |
| B6 | OD-17, OD-12, NR-01 | 1534, 1529, 997 | Licences recorded; permissive |
| B7 | sources register | 1584-1585 | "OECD terms; to record" |
| C1 | OD-25 | 1542 | Open |
| C2 | OD-25, OD-06 | 1542, 1523 | Open; OD-06 answered |
| C3 | OD-25, NH-07 | 1542, 538 | **Two answers that disagree** |
| C4 | OD-14, NH-11, OD-25 | 1531, 844 | Fork decided; share-alike reach open |
| C5 | OD-25 | 1542 | Open |
| C6 | NF-06, NF-08, NA-22 | 981, 985, 547 | Specified; no attribution in the code yet |
| D1 | NF-01, NF-02 | 494, 497 | Specified; generation not specified |
| D2 | NA-27, OD-49 | 228, 1566 | CPU-only specified; no assertion |
| D3 | none | n/a | Earlier NF-10 does not exist |
| D4 | NA-27 | 229 | Digest pinning specified |
| D5 | NF-09, NF-10 | n/a | **Neither identifier exists in the plan** |
| E1 | OD-24, OD-30, G6 | 1541, 1547, 122 | Open; host partly decided |
| E2 | OD-06, NS-11, NS-12 | 1523 | Answered |
| E3 | OD-26 | 1543 | Open; "counsel decides" |
| E4 | OD-05, NS-06 | 1522, 379 | Answered |
| E5 | ToS outline | 631 | Clause drafted; mechanism not specified |
| E6 | OD-25, NF-06 | 1542, 981 | Not separately tracked |
| F1 | none | n/a | Not tracked |
| F2 | NF-01 | 494 | Tracked as one task; needs splitting |
| F3 | none | n/a | Not tracked |
| F4 | NF-05, OD-08 | 979 | Tracked |

---

## 6. Proposed additions and amendments to the plan

Offered as text that can be pasted into the plan. Identifiers use the `NL-LIC-*` prefix so that they
collide with nothing in the existing series. **These are proposals and have not been applied to any
file.**

### 6.1 Strike

- **NF-09** and **NF-10**, as referenced in the earlier inventory. Neither exists in the plan and
  both rest on the two measurements corrected in §2.

### 6.2 Amend

- **NF-01** · split into **NF-01a** (identity metadata, P0) and **NF-01b** (licence files, blocked on
  OD-07).
  *NF-01a action:* add `CITATION.cff`, `codemeta.json` and a `license = "NOASSERTION"` field in
  `pyproject.toml`; add `CONTRIBUTING.md` stating the contribution position chosen under entry A5.
  *NF-01a done when:* a test parses `CITATION.cff` and `codemeta.json` and asserts that the two agree
  with `pyproject.toml` on name, version and licence, whatever the licence value is.
  *NF-01b action:* add `LICENSE` and `NOTICE` once OD-07 closes.
  *NF-01b done when:* the same test passes with the chosen licence identifier in all three files, and
  `NOTICE` is generated from the SBOM produced by NL-LIC-01.
- **NH-07 and OD-25** · record which of the two governs user-authored KEs and KERs, per entry C3.
  The two as written give different licences for the same object.
- **D-05** · amend so that the OCI licence label is `NOASSERTION` and not MIT, per entry A4, which
  removes the conflict with OD-07.
- **NF-08** · extend the acceptance criterion to: a test fails when any export contains a
  wiki-derived field and no CC BY-SA attribution block.

### 6.3 Add

- [ ] **NL-LIC-01** · P0 · M · **Hash-locked Python resolution and a generated SBOM**
  *Action:* commit a hash-locked resolution of the Python dependencies; generate an SPDX or CycloneDX
  SBOM in CI; generate `NOTICE` from it. Resolve the one distribution that publishes no licence in
  any metadata field (`cuda-toolkit`).
  *Done when:* the build produces an SBOM in which every component carries a licence identifier or an
  explicit `NOASSERTION`, and `NOTICE` is regenerated from it and never edited.
  *Note:* replaces the proposed NF-09. The scope is one unresolved package, not 76; see §2.2.

- [ ] **NL-LIC-02** · P1 · S · **CI assertions on what the image must not contain**
  *Action:* extend the NA-27 CI check, which already fails on `.env`, `secret.key` and `*.duckdb`, to
  also fail when the built image contains any `nvidia-*` distribution or any AOP-Wiki snapshot file.
  *Done when:* a deliberately broken build that installs GPU torch, and one that copies the snapshot
  in, both fail the job.

- [ ] **NL-LIC-03** · P1 · S · **Attribution on AOP-Wiki-derived files and surfaces**
  *Action:* add a source, release and CC BY-SA 4.0 header to every file under `docs/data/`; add the
  attribution to the landing-page coverage figure caption.
  *Done when:* a test fails for any file under `docs/data/` with no attribution header, and the
  rendered landing page contains the attribution string.

- [ ] **NL-LIC-04** · P0 · M · **Per-article licence on every bank statement**
  *Action:* capture the article licence from Europe PMC metadata at ingestion, store it on the
  statement row, display it in the bank, and write it into every export. Where the licence cannot be
  established, store `NOASSERTION` and label it in the interface.
  *Done when:* no statement row has a null licence field, and an export of a mixed set lists every
  distinct licence present. Correct `backend/api/app.py` line 1787, which currently states a single
  CC BY 4.0 for the whole Europe PMC corpus.

- [ ] **NL-LIC-05** · P1 · S · **Prompt text behind authentication**
  *Action:* require sign-in for `GET /prompts/{prompt_id}`, leaving `GET /prompts` open. Interim
  measure under entry B1 while the OECD position is pending.
  *Done when:* an unauthenticated request for prompt text returns 401 and the prompt list still
  returns 200.

- [ ] **NL-LIC-06** · P1 · S · **Embedding model licence and revision**
  *Action:* read the `all-MiniLM-L6-v2` model card, correct `passage_store.py` line 27,
  `app.py` line 1614 and `app.py` line 1785 to match it, pin the model revision at the cached load
  site that R-15 creates, and add the model to `NOTICE`.
  *Done when:* the licence string in the three code sites matches the model card, and the pinned
  revision appears in the run fingerprint.

- [ ] **NL-LIC-07** · P2 · M · **Export licence block and per-entity licence references**
  *Action:* every export carries a file-level licence block naming every licence present, plus a
  per-entity or per-row licence reference. The notice text is a configurable constant filled in by
  the answers to entries B4, C3 and C4.
  *Done when:* an export containing wiki-derived, user-authored, quoted and machine-generated content
  carries all four licence references, and a test fails when any one is missing.

- [ ] **NL-LIC-08** · P1 · S · **Written position from the OECD on the Handbook wording**
  *Action:* send the letter described in entry B1, naming the extent reproduced, the three acts
  (holding in source, transmitting in prompts, publishing in reports and over the API) and the
  distribution channels. Record the reply in `docs/SOURCES.yaml`.
  *Done when:* the sources register entry for the Handbook carries a licence determination instead of
  "to record".
  *Blocks:* gate G6.

---

## 7. Notes

### 7.1 Group A meeting, counsel and TTO

Date: `________________`  Present: `_________________________________________`

```
_________________________________________________________________________

_________________________________________________________________________

_________________________________________________________________________

_________________________________________________________________________

_________________________________________________________________________

_________________________________________________________________________

_________________________________________________________________________

_________________________________________________________________________
```

### 7.2 Group B meeting, counsel, third-party content

Date: `________________`  Present: `_________________________________________`

```
_________________________________________________________________________

_________________________________________________________________________

_________________________________________________________________________

_________________________________________________________________________

_________________________________________________________________________

_________________________________________________________________________

_________________________________________________________________________

_________________________________________________________________________
```

### 7.3 Group C meeting, counsel, produced content

Date: `________________`  Present: `_________________________________________`

```
_________________________________________________________________________

_________________________________________________________________________

_________________________________________________________________________

_________________________________________________________________________

_________________________________________________________________________

_________________________________________________________________________

_________________________________________________________________________

_________________________________________________________________________
```

### 7.4 Group E meeting, Data Protection Officer

Date: `________________`  Present: `_________________________________________`

```
_________________________________________________________________________

_________________________________________________________________________

_________________________________________________________________________

_________________________________________________________________________

_________________________________________________________________________

_________________________________________________________________________

_________________________________________________________________________

_________________________________________________________________________
```

### 7.5 Questions raised in a meeting that this document did not anticipate

```
_________________________________________________________________________

_________________________________________________________________________

_________________________________________________________________________

_________________________________________________________________________

_________________________________________________________________________

_________________________________________________________________________

_________________________________________________________________________

_________________________________________________________________________

_________________________________________________________________________

_________________________________________________________________________
```

### 7.6 Actions agreed, with owner and date

| Action | Who | By when |
|---|---|---|
| `__________________________________________` | `__________` | `__________` |
| `__________________________________________` | `__________` | `__________` |
| `__________________________________________` | `__________` | `__________` |
| `__________________________________________` | `__________` | `__________` |
| `__________________________________________` | `__________` | `__________` |
| `__________________________________________` | `__________` | `__________` |
| `__________________________________________` | `__________` | `__________` |
| `__________________________________________` | `__________` | `__________` |

---

## 8. Scope of this document, and what it is not

**It is not legal advice.** It was prepared by a research-data-stewardship specialist with a
science-communication specialist for the plain-language halves. Neither is a lawyer, neither is
qualified to determine what a licence requires in any jurisdiction, and nothing here should be
relied on as a compliance determination. Every statement about the effect of a licence is a
description of its usual reading, included so that a meeting with counsel can begin from a shared
picture instead of from first principles.

**It does not presume an outcome.** Ponder remains all rights reserved. No entry recommends
committing a `LICENSE` file, and entry A1 presents copyleft and permissive options on the same
footing, with the recommendation stated conditionally on the goal because the goal is yours to set.

**Three categories of statement appear here, and they carry different weight.**

| Category | Where it comes from | How much to trust it |
|---|---|---|
| Measured | A command run against the `c74c6b7` copy on 2026-12-10, reported in §2 | High; reproducible |
| Read | A file in the repository, cited by path and line | High for what the file says; the file may itself be wrong |
| Judgement | The options, consequences and recommendations | Background for a decision, and not a determination |

**Two figures were taken as given and could not be verified here**, and they are declared in §2.5:
the `docs/data/aop_ke_*.tsv` files, which are absent at `c74c6b7`, and the installed-`node_modules`
package counts, for which the lockfile was substituted.

**Items left for the owner alone**, with no meeting required, are collected in checklist §4.6. None
of them presumes a licence outcome, and all fifteen can be done this week.

---

*Prepared 2026-12-10 against Ponder commit `c74c6b7`. Measurements in §2 were run on that copy.
Technical entries: data-steward. Plain-language entries: scicomm-storyteller. For discussion with
institutional counsel, the technology transfer office and the Data Protection Officer.*

---

## 9. Quotation questions for counsel (added 2026-12-16)

Ponder stores short quotations from articles as evidence, and shows them to project members in full. Outside
the project (exports and release files) a quotation is cut at 240 characters unless the article is CC0,
public domain or CC BY. Short quotation with attribution is recognised in UK fair dealing (CDPA s.30) and
in EU law (InfoSoc Directive, Art. 5(3)(d)). Three points are for counsel to answer:

| # | Question | Why it matters to Ponder |
|---|---|---|
| Q1 | Does a quotation that is stored and served again by a platform count as quotation under those provisions? | The quote is kept in the database and re-served on each request, and the text is not written fresh for each reader. |
| Q2 | Is 240 characters "no more than required" for the purpose? | The cap is a design choice; a lower or higher figure changes how much evidence a reviewer can read without opening the article. |
| Q3 | Does a platform open to all approved users count as "public"? | It decides whether a public or platform project needs the cut quote for every reader outside the owning project. |

Related, already listed above: B4-iii (whether quoting and chunking an article under a no-derivatives licence
is a derivative) and C4 (share-alike). The owner has set the rule that nothing reaches a non-member of a
project while the public option is switched off (decision QL-1, 2026-12-16).

*The PDF of this document, `licensing_decisions_2026-12-10.pdf`, was built from the earlier text and does not
contain this section; rebuild it before the next meeting.*

---

## 10. Methods catalogue: questions for counsel (added 2026-12-16)

The catalogue of methods for quantifying key events holds facts extracted from papers, rows built from the
Methods2AOP workbook (CC BY 4.0) and links to external resources. Plan: `docs/roadmap/PLAN_methods_catalogue.md`.
The answers below wait for counsel; the plan's VERIFY items are not resolved before then (owner, 2026-12-16).

1. Does share-alike reach a catalogue row that carries only AOP-Wiki structure (id, title, adjacency,
   level) plus Methods2AOP or paper-derived facts? My position is that structure-only rows do not
   adapt AOP-Wiki prose, and counsel decides. This links to C4.
2. Can Ponder apply "all rights reserved", or a later AGPL, to the catalogue as a compilation while the
   Methods2AOP rows inside it stay CC BY 4.0? CC BY forbids extra restrictions on the licensed
   material itself, not on Ponder's own selection and arrangement.
3. Is "Adapted by Ponder" with a change note enough to satisfy the "indicate changes" duty for rows
   built from mapped cells, or does counsel want a per-row diff?
4. Which licence do the ontology definitions inside the workbook carry, and does copying them into
   `fields.tsv` need separate notices? VERIFY first, then ask.
5. Is a CC BY-NC article's extracted fact a derivative of the article, or an uncopyrightable fact?
   The memory note permits NC caching on the basis that no commercial instance is planned. Counsel to
   confirm, and to say what happens if that plan changes.
6. For CC BY-ND articles, does storing a bare fact with a locator count as an adaptation? The default
   here is to extract nothing.
7. Is a 240-character quote, or a one-sentence paraphrase, within the quotation exceptions the quote
   decision cites (CDPA s.30, InfoSoc Art. 5(3)(d))? Also the Brazilian position (Lei 9.610/1998
   Art. 46), if the instance is hosted in Brazil. VERIFY the article numbers.
8. If the catalogue is shown to every approved user, does that count as public communication for the
   quotation exception? Open already in `DECISIONS_quote_licence.md`.
9. Do the CAMERA and CEBS terms allow a link-out column and a name list, and any later import?
