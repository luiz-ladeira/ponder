# Ponder audit 2026-12-02. Lane report: research usage, scientific fitness and policy
> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.

Lane tag for new issues: **TX**. Scope: what Ponder claims about itself against what it can
defensibly support; whether its output is usable by a working toxicologist and acceptable to a
regulatory reviewer; and the intended-use and usage policy a public instance needs. Roadmap
topic 15 in full, items S-07, S-08, S-09, H-19, P-17, P-21, P-24, R-30, the research-usage
dimension of topic 14, and the toxicological view on A-12 and A-13.

The legal lane holds statutory obligations and the AI Act. This lane holds scientific and
research policy: intended use, scope limits, human-in-the-loop, what the tool must never be
presented as doing, and the endorsement and publication path.

---

## 1. Scope and method: what was run and what was read

### 1.1 What was run

| What | Command or action | Result |
|---|---|---|
| Backend unit suite | `pytest tests/unit -q` on a workspace copy of `backend/`, `tests/`, `scripts/`, `schema/`, `test_runs/*.json` | **849 passed, 2 failed, 1 skipped, 68 errored** in 297 s |
| Python 3.11 compile sweep | `compile()` over all 84 modules under `backend/` | 83 compile, **1 fails**: `backend/assessment/prompts.py:1033` |
| Live evaluation store | `duckdb.connect()` on a workspace copy of `data/causality.duckdb` plus its `.wal` | 62 rows in `evaluations`; newest 2026-10-26 |
| Record analysis | Python over the stored payload of the newest evaluation (KER 31 v11, id `15c062cd…`) and of `test_runs/KER302_r101_record.json` (KER 302 v11, id `869537cb…`) | Counts reported in §4 |
| Claim inventory | `grep` sweeps over `backend/api/app.py`, `backend/synthesis/`, `frontend/src/`, `README.md`, `ARCHITECTURE.md`, `VERSIONS.md`, `account_rights.md`, `pyproject.toml`, `.env.example`, `.github/workflows/` | §3 |
| Git state | `git tag`, `git status --porcelain tests/`, `git ls-files` | `prototype` is the only tag; `tests/fixtures/` is untracked |

Two adjustments were needed to get the suite to execute, and both are declared because they
bound what the numbers mean.

1. **One-line compatibility patch.** `backend/assessment/prompts.py:1033` contains a nested
   f-string whose expression part holds a backslash escape (`\u2014`). That is a `SyntaxError`
   on Python 3.11 and legal only from 3.12 (PEP 701). The workspace copy hoists the expression
   into a module-level helper; nothing else was changed. Finding **TX-10**.
2. **Import shims for two packages.** `sentence_transformers` and `anthropic` are not installable
   in this sandbox within the time available (a `pip install sentence-transformers` ran for 79
   minutes without completing and was abandoned). Both were replaced by import-only shims whose
   every constructor and method raises, so that no test can pass on fabricated behaviour. All 15
   errors in `test_llm_provider.py` (10) and `test_anthropic_pipeline.py` (5) are attributable to
   the `anthropic` shim and are **not** repository defects.

With those two attributions removed, the suite result on the current tree is:

| Bucket | Count | Cause |
|---|---|---|
| Passed | 849 | n/a |
| Attributable to the `anthropic` shim | 15 errors | audit environment, not a defect |
| Attributable to the absent `frontend/` in the run copy | 1 failure (`test_evidence_anchors.py::test_the_panel_is_gated_to_the_two_narrative_pages`) | audit environment, not a defect |
| **Genuine, on the tree as it stands** | **54** (24 `test_aop_authoring`, 22 `test_aop_layer`, 8 `test_aop_cancellation`) | one missing file, `tests/fixtures/aop/two_ker_aop.xml`. Finding **TX-11** |

This is, as far as the audit record shows, the first execution of the backend suite in this audit
series. The 2026-10-30 screening recorded that it could not run it.

### 1.2 What was read, not run

The roadmap in the sections named above; `backend/api/app.py::_build_docs_html` (lines 1306 to
2055) in full; `backend/synthesis/report.py` and `backend/synthesis/aopwiki_page.py` in the
regions that render disclaimers, methodology and provenance; `AboutPanel.tsx`, `LandingPage.tsx`,
`Footer.tsx`, `WoeExplainer.tsx`, `StudyRecordTable.tsx`; `README.md`, `ARCHITECTURE.md`,
`VERSIONS.md`, `account_rights.md`, `ponder_tour_script.md`, the head of
`ponder_methodology_bundle.md`; `backend/assessment/topics.py`, `essentiality.py`,
`failure_ledger.py`, `study_extractor.py`, the concordance merge in `assessor.py`, and the
`StudyEvidenceRecord` and `QuantitativeFinding` models.

### 1.3 What was not assessed at this depth

The Console, the exports other than the Markdown report and the AOP-Wiki page block, the frontend
test suite and the typecheck (`npm` was not exercised), the prompt library beyond the regions
cited, the retrieval ranking implementation, and the 413 MB store beyond the `evaluations` table.
No pipeline run, no provider call and no network call to Europe PMC or AOP-Wiki were made.

---

## 2. Inventory: every surface on which Ponder describes itself

| # | Surface | Locator | What it is |
|---|---|---|---|
| 1 | About card | `frontend/src/components/AboutPanel.tsx:85-171` | lede, standing block, what it does, limits, footer |
| 2 | Landing hero | `frontend/src/components/LandingPage.tsx:167-186` | the public pitch, visible before sign-in |
| 3 | Sign-in note | `frontend/src/components/LandingPage.tsx:308-309` | "under development … testing access is by invitation" |
| 4 | Footer | `frontend/src/components/Footer.tsx:1-36` | version, GitHub, contact; deliberately carries no licence or terms |
| 5 | WoE explainer | `frontend/src/components/WoeExplainer.tsx:134-237` | how the overall call is formed; Handbook mode against Ponder matrix |
| 6 | Docs page | `backend/api/app.py:1306-2055` | 15 sections, references, How-to-Cite; the document a reviewer reads |
| 7 | Markdown report disclaimer | `backend/synthesis/report.py:384-390` | per-export disclaimer |
| 8 | Markdown report methodology note | `backend/synthesis/report.py:564-619` | the methods paragraph a reader cites |
| 9 | HTML report methodology | `backend/api/app.py:2542-2551` | the print-ready equivalent |
| 10 | AOP-Wiki page note | `backend/synthesis/aopwiki_page.py:411-414` | "Ponder draft, for expert adjudication" |
| 11 | AOP-Wiki page run configuration | `backend/synthesis/aopwiki_page.py:355-395` | fingerprint block |
| 12 | README | `README.md:1-12`, `:170-192` | the repository front door and the hard-constraints list |
| 13 | ARCHITECTURE | `ARCHITECTURE.md:1-300` | component and sequence diagrams |
| 14 | VERSIONS | `VERSIONS.md:8-30` | which versions exist and what identifies them |
| 15 | account_rights | `account_rights.md:1-60` | rights matrix, generated from code |
| 16 | methodology bundle | `ponder_methodology_bundle.md:1-8` | "Generated for a read-only audit. Each section is a repo file verbatim" |
| 17 | tour script | `ponder_tour_script.md:154`, `:186` | the spoken description and its sourcing note |

Two things are notable about the inventory itself. First, the strongest honesty text in the
project is in surfaces 1, 7 and 10, which are the ones a user sees least often or exports
occasionally; the Docs page (6), which is what a peer reviewer opens, is the weakest. Second,
there is **no surface at all** carrying an intended-use statement, an out-of-scope statement or
an acceptable-use policy; a repository-wide search for `acceptable use`, `terms of use`,
`intended use`, `research use only` and `research-only` returns hits only in `notes.md:15`,
`:17` and `:36`, which are owner backlog lines.

---

## 3. Findings: claim honesty

Severity is stated as it bears on research usage: **blocking** means the claim should not be
published in its current form; **material** means it misleads a reader who acts on it;
**minor** means it is wrong but unlikely to change a decision.

### 3.1 The tool does not know what version it is (blocking, TX-02)

`VERSIONS.md:8-9` states the project's own rule: "A version is fixed by an annotated git tag
`vMAJOR.MINOR.PATCH`; the tag, not a date or a branch name, is the identifier."
`VERSIONS.md:13` then lists **v1.0.0, 2026-11-25, tag `v1.0.0`, state current**.

On the tree today, `git tag` returns exactly one tag, `prototype`. There is no `v1.0.0`.
`backend/app_info.py:11` and `frontend/src/appInfo.ts:5` both set `APP_VERSION = "0.2.0"`, and
`pyproject.toml:11` sets `version = "0.2.0"`. Every user-facing surface therefore prints 0.2.0:
the About badge, the Docs page title, the report footers, and the citation line at
`backend/api/app.py:1988`, which renders as *Ladeira, L. (0.2.0). Ponder: …*.

The consequence for research usage is direct. A user who cites Ponder today cites a version
string the project's own version log calls superseded, and the version the log calls current
cannot be checked out, because the identifier it names does not exist. This is a reproducibility
claim that fails at the first step a reviewer would take.

**The honest version:** either tag `v1.0.0` and raise `APP_VERSION` in all three places, or
correct `VERSIONS.md` to say that v1.0.0 is prepared and untagged and that the running code is
0.2.0 plus an uncommitted working tree. The second is cheaper and is true today.

### 3.2 No intended-use statement, no out-of-scope statement, no acceptable-use policy (blocking, TX-01)

Nothing in the tree states what Ponder is for, what it is not for, or what a user of a public
instance may and may not do with it. What exists instead is a set of partial disclaimers
distributed across four surfaces with four different wordings:

| Surface | Locator | Wording |
|---|---|---|
| About footer | `AboutPanel.tsx:170` | "Ponder is a helper tool. Human validation is required before any usage of outputs." |
| Docs page banner | `app.py:1375-1377` | "helper/triage tool, not a guideline-compliant evaluation instrument. All assessments require human expert validation before use in regulatory or scientific decision-making." |
| Markdown report | `report.py:384-390` | "must not be submitted to the AOP-Wiki or any regulatory body as a validated KER assessment … **This tool is a research aid only.**" |
| AOP-Wiki page block | `aopwiki_page.py:411-413` | "Ponder draft, for expert adjudication … the human author is the accountable rater." |

Each is defensible on its own. Together they are four negotiating positions, not a policy, and
none of them states the positive case: which questions Ponder is fit to answer. A reviewer
asked to evaluate the tool, and a user asked to agree to terms, both need the positive statement
before the disclaimer means anything. §6 of this report supplies drafted text.

### 3.3 The Docs page attributes Handbook text to Becker, on five surfaces, not one (material; H-19, extended by TX-06)

H-19 is correct and its evidence is accurate. It is also incomplete. The mis-attribution appears
on **five** surfaces, not on the Docs page alone:

| Locator | Text |
|---|---|
| `backend/api/app.py:1433` | `verdict_engine.py ← derive_ratings() (Becker Table 1 rubric)` |
| `backend/api/app.py:1539` | "the Becker Table 1 H/M/L descriptors verbatim" |
| `backend/api/app.py:1656` | "the <strong>verbatim Becker Table 1 descriptors for biological plausibility</strong>" |
| `backend/api/app.py:1663` | "The prompt uses the verbatim Becker Table 1 empirical support descriptors" |
| `backend/api/app.py:1674` | `<h3>Rating rubric (Becker Table 1, verbatim)</h3>` |
| `backend/api/app.py:2545` | HTML report methodology: "using the Becker et al. (2015) Table 1 descriptors verbatim as the rubric" |
| `backend/synthesis/report.py:584` | Markdown report methodology: identical wording |

The descriptors actually in force are attributed in the code to the Handbook:
`backend/assessment/prompts.py:44` ("Handbook Annex 1, item 1 (p.45), the table cells,
reproduced VERBATIM"), `:79` (item 3, p.47), `:110-111` (Annex 2, p.48).

H-19's acceptance clause specifies "a grep test over `backend/api/app.py` and `frontend/src`".
That test passes while `backend/synthesis/report.py:584` still ships the same sentence into
**every exported Markdown report**, which is the artefact most likely to end up attached to a
manuscript. The acceptance criterion needs widening; see TX-06.

There is a second, separable problem at the same site. The table at `app.py:1675-1680` headed
"Rating rubric (Becker Table 1, verbatim)" is not verbatim anything: its cells read "Well-supported
by multiple independent lines of evidence; consistent; mechanism is robust" and three similar
one-line summaries. Publishing a paraphrase under the word "verbatim" is a distinct defect from
publishing it under the wrong author.

### 3.4 The Docs page describes a provider the code does not have, and contradicts itself about it (material; P-21, extended by TX-07)

P-21 names `.env.example`. The same claim is live on three further surfaces:

| Locator | Text |
|---|---|
| `README.md:23` | `LLM_PROVIDER=gemini + GEMINI_API_KEY (default)` |
| `README.md:55` | "Choice of LLM provider, Google Gemini or Anthropic Claude, switchable in …" |
| `ARCHITECTURE.md:27, 55, 89, 94, 120-121, 288` | Gemini as the AI service in both the component and the sequence diagrams |
| `backend/api/app.py:1417, 1478, 1538, 1625, 1768, 1991-1995, 1999` | seven statements in the Docs page that the pipeline calls Gemini |

`backend/api/app.py:1801-1803`, in the same document, states that "The Google Gemini provider was
removed". The Docs page therefore asserts and denies the same fact 260 lines apart. The FAQ entry
at `:1991-1995` is the sharpest instance: it is a troubleshooting answer whose closing sentence is
"The query building step *does* use Gemini." A user following that answer will look for usage in a
dashboard that will never show any.

### 3.5 The Docs page topic table is four topics short (material, TX-08)

`backend/assessment/topics.py` registers sixteen topics; the About card says "sixteen topics"
(`AboutPanel.tsx:97`) and the stored records carry sixteen `topic_results` keys. The Docs page
table at `app.py:1563-1576` lists **twelve** and omits `uncertainties_inconsistencies`
(registry `:129`), `response_response_relationship` (`:182`), `time_scale` (`:191`) and
`feedback_loops` (`:200`).

The three omitted Annex 2 topics are precisely the ones that carry the quantitative content a
reader interested in a quantitative AOP would look for, and `uncertainties_inconsistencies` is
the largest single narrative the pipeline writes (23,896 characters in KER 302 v11). A reviewer
checking Handbook coverage against the Docs page would conclude that Ponder does not address
response-response relationships, time-scale or feedback loops. It does.

### 3.6 The Docs page contradicts itself about what is indexed (material, TX-09)

`app.py:1545-1549` (§4a) states that what counts as "the paper" is "abstract paragraphs …, every
`<body>` section paragraph, **each table caption and each table row, and each figure caption**".
`app.py:1613-1616` (§5, JATS chunker) states that "**Tables and figures are skipped** (no coherent
verbatim text to ground)". One of these is the current behaviour and the other is the behaviour
before table and figure indexing was added. A reader deciding whether a concordance table reported
in a figure caption could have been captured gets opposite answers from the same document.

### 3.7 The citation instruction is given twice, differently, and neither is usable (material, TX-14)

| Locator | Instruction |
|---|---|
| `app.py:1987-1989` (FAQ §15) | "Until a preprint is available, cite the GitHub repository: Ladeira, L. (0.2.0). Ponder: Causal relationship assessment helper for adverse outcome pathways. <URL>" |
| `app.py:2032-2043` (How to Cite) | badge "🚧 Under construction"; "Ladeira, L. et al. Ponder: An AI-assisted evidence assessment tool for Adverse Outcome Pathway Key Event Relationships. [Journal, year, DOI, to be updated upon publication.]" |

Neither instructs a user to record the one thing that makes a Ponder output reproducible: the
evaluation id, the AOP-Wiki snapshot version, the model ids and the prompt-bundle hashes. All four
are already captured per run (`run_fingerprint`, verified present on KER 31 v11 with
`aopwiki_snapshot: 68d69ec06e92`, `models.verdict: claude-sonnet-5-5`, and nineteen
`prompt_hashes` entries) and all four are already rendered in the AOP-Wiki page block
(`aopwiki_page.py:374-395`). The citation policy does not ask for them.

Neither instruction mentions AI assistance disclosure, which several journals now require of
authors who used a generative tool in the preparation of a submission.

### 3.8 The landing page overstates fidelity (minor, but it is the public sentence; TX-19)

`LandingPage.tsx:183-185`: "Every assessment follows the **OECD AOP Developers' Handbook**, line
by line, and Ponder delivers the evaluation report for you to use in your AOP projects."

"Line by line" is a fidelity claim of a strength the Handbook lane's open H items contradict, and
it is the only description a visitor sees before signing in. The About card's careful standing
block (`AboutPanel.tsx:89-92`) is behind authentication. The second clause, "for you to use in
your AOP projects", is the closest thing the project has to an intended-use statement, and it
points in the opposite direction from the report disclaimer at `report.py:388-390`.

### 3.9 The methodology bundle is frozen at a superseded state (minor, TX-15)

`ponder_methodology_bundle.md` (266 KB, dated 2026-10-02) opens "Generated for a read-only audit.
Each section is a repo file verbatim." Its first embedded file is `backend/assessment/prompts.py`
at **422 lines**, headed "Gemini prompt library". The current `prompts.py` is **1,635 lines** and
no longer names Gemini. A bundle whose stated purpose is fidelity audit, and which is the
artefact most likely to be sent to a reviewer who asks "show me the prompts", is wrong by a factor
of four in size and names the wrong provider.

### 3.10 What the record gets right

This should be stated as plainly as the defects, because it is load-bearing for the publication
path. Five things are already better than the field norm:

1. The Markdown report disclaimer (`report.py:384-390`) is specific, names AOP-Wiki and regulatory
   bodies explicitly, and closes with "This tool is a research aid only."
2. The methodology note (`report.py:571-619`) correctly states that no call runs at temperature 0,
   and cites a **measured** reproducibility figure in place of a test name: 20 runs over 4
   relationships by 5 replicates, paper-set Jaccard 1.00, 73 per cent statement recurrence from the
   same passage, 30 per cent byte-identical quotes, 9 of 16 rating calls unanimous
   (`app.py:1923-1927` carries the same figure). That is exactly the form R-20 asks for, already
   present on the surfaces that matter most.
3. The roll-up is correctly labelled as a Ponder convenience and not a Handbook element, at
   `report.py:405-407` and in the stored `rollup_rationale` of both records examined.
4. The completeness sentence (`failure_ledger.py:238-247`) is written to resist the misreading it
   would otherwise invite: "Read 25 of the 25 full text(s) the cap allowed (MAX_FULL_TEXT=25) from
   150 queued candidate(s) … 125 candidate(s) were never requested because the cap was met."
5. The negative half of S-07's acceptance clause already holds: no Ponder surface describes its own
   output as compliant, endorsed or approved.

---

## 4. Findings: scientific fitness for AOP development practice

The judgement below rests on two stored assessments read in full: **KER 31 v11**
(`Agonism, Androgen receptor` → `Reduction, Gonadotropins, circulating concentrations`,
evaluation `15c062cd…`, 2026-10-26, the newest in the store) and **KER 302 v11**
(theca-cell testosterone → granulosa-cell 17β-estradiol, evaluation `869537cb…`, 2026-10-24,
the largest).

### 4.0 A prior observation that bounds everything below

**The newest assessment in the store predates the code by five weeks.** The newest row in
`evaluations` is dated 2026-10-26. The working tree carries November and December work that
changes what an assessment contains: `domain_scope.py` tagging, the concordance re-read,
`handbook_empirical_counts()`. No stored assessment exercises the current pipeline. Every count
in this section is therefore **provisional with respect to the current code**: it describes what
the last runs produced, and a fresh run is the only way to know which of these findings the
November work has already closed. This is itself a finding for the publication path: a project
cannot report what its tool produces when nothing it has produced came out of the version it ships.

### 4.1 Where the output is strong

A working toxicologist reading the KER 31 biological-plausibility output would accept the
reasoning. It identifies the correct weakness without being prompted to:

> "The retrieved evidence does not isolate AR activation from other routes: it is not known
> whether feedback is due to testosterone itself or its metabolites … The retrieved evidence does
> not include experiments with selective AR agonists or AR antagonists measuring LH and FSH. The
> AR attribution rests on a single background statement."

That is the right objection to an AR-agonism KER rated from clinical androgen-excess literature,
and the rating is Moderate, not High. The evidence appraisal classifies the base as `indirect`
with a reasoned justification referring to Annex 1 footnote 3. The empirical-support narrative
opens by stating that no record falls inside the authored domain and that the rating therefore
"rests on the out-of-domain, mechanism-wide picture and cannot establish concordance within the
domain", and rates Low. An expert would not have to be persuaded of any of that; it is what they
would have written.

The `StudyEvidenceRecord` schema (`backend/models/evaluation.py:141-200`) is the right object. It
carries species, sex, life stage, stressor, the upstream and downstream experimental arms as the
paper names them, group size, the three concordance characteristics, and a separately verified
span for each of the six numeric fields. Across the 101 study records of KER 302 v11, **every
numeric value that is present carries its own verified span: zero violations of the stated
invariant across all six value/span pairs.** That is a claim the project makes
(`README.md:177-178`) and it holds.

### 4.2 Where an expert would reject the output, and why

#### (a) The evidence base sits entirely outside the authored domain of applicability, and the gate does not notice

KER 31's authored applicability, read from the AOP-Wiki structure in the record itself, is
**fathead minnow, female, adult reproductively mature**, with the authored narrative stating that
"this relationship is assumed to operate in repeat spawning fish species with asynchronous oocyte
development" and that extension to other vertebrates "has not been extensively examined".

The 11 study records Ponder built for it are tagged **9 out-of-domain, 2 undetermined, 0
in-domain**. The species are *Camelus dromedarius*, *Homo sapiens* (×3), *Mus musculus* C57BL/6
(×3), *Anabas testudineus* (×2) and *Mus musculus* B6CBAF1/J (×2). KER 302 v11 is the same
picture at larger scale: **85 out-of-domain, 16 undetermined, 0 in-domain** across 101 records,
against an authored domain of fathead minnow and *Fundulus heteroclitus*.

One record's own `stressor` field reads **"none; no androgen receptor agonist applied"**. A study
in which no AR agonist was applied is in the evidence table of an AR-agonism KER.

The November `domain_scope` work is the right response to this and it is working: the tag is
computed, the basis string is recorded ("Camelus dromedarius is outside the authored taxa
(fathead minnow (WCS_90988))"), and it reaches the UI (`StudyRecordTable.tsx:140-160`), the
Markdown report (`report.py:93`), the AOP-Wiki page (`aopwiki_page.py:283`) and the HTML report
(`app.py:2120`). The narrative uses it. What is missing is a **consequence**: a KER whose entire
study-record set is out-of-domain still produces a rated empirical axis, an integrated indicator
and an exportable AOP-Wiki page, with the out-of-domain condition stated in prose only. For a
reader who reads the badge and not the paragraph, nothing distinguishes it from an in-domain
assessment.

#### (b) The concordance table is mostly empty, and the one field that decides concordance is discarded

Of the 11 KER 31 study records, **9 have an empty `dose_concordance`, 9 an empty
`temporal_concordance` and 9 an empty `incidence_concordance`**. Of the 101 KER 302 records,
**69 are empty on all three**. The by-species dose/temporal/incidence table that the Docs page
advertises as "matching the AOP-Wiki KER page format" (`app.py:1662-1663`) is, in the two
assessments on disk, around 15 to 30 per cent populated.

Worse, the field that decides whether a record is evidence of concordance at all is never stored.
`StudyEvidenceRecord.same_experiment` is documented at `backend/models/evaluation.py:173-177` as
"Written by the concordance re-read (Handbook A.3.2), which is the only pass that reads the two
arms as a pair", and `study_extractor.py:404-406` renders it into the rating prompt as "the two
events were measured in SEPARATE experiments". The re-read does compute it:
`assessor.py:1331-1332` counts `row.get("same_experiment") is False` into
`prisma_counts["concordance_separate_experiments"]`, which reads **1** on KER 31 v11. But
`_merge_concordance` writes only `_PAIRED_FIELDS` (`assessor.py:1311-1312`:
`up_dose, dn_dose, up_time, dn_time, up_incidence, dn_incidence`) and the three concordance
strings; **`same_experiment` is assigned nowhere in `backend/`**, verified by a repository-wide
grep. It is `None` in 11 of 11 KER 31 records and 101 of 101 KER 302 records.

So the pipeline detects the Handbook A.3.2 violation, counts it in PRISMA, and then drops it
before it reaches either the rating prompt or the reader. Finding **TX-04**. This is the single
most consequential scientific defect found in this lane: a paper reporting an upstream change in
one experiment and a downstream change in another is not evidence of dependent change, and the
code knows that (`evaluation.py:166-170` says so explicitly) and then forgets it.

#### (c) Incidence concordance is effectively unsupported

Across the 101 KER 302 study records, `up_incidence` is populated in **1** and `dn_incidence` in
**1**; `up_dose` in 56, `dn_dose` in 57, `up_time` in 46, `dn_time` in 52. Incidence concordance,
one of the three characteristics Annex 1 item 3 defines empirical support in terms of, has
essentially no quantitative substrate. A reviewer asked whether Ponder assesses incidence
concordance should be told that it asks for it and almost never gets it, not that it covers it.

#### (d) Species are free text, so concordance cannot be aggregated

The `species` values in the two records include `Rattus norvegicus`, `Rattus norvegicus
(Sprague-Dawley)` (en dash), `Rattus norvegicus (Sprague-Dawley)` (hyphen), `Sprague Dawley rats`
and `NMRI mice` as five distinct strings. `Mus musculus (C57BL/6)` and `Mus musculus (B6CBAF1/J)`
are two more. There is no NCBI taxon identifier on the study record. A "by-species concordance
table" built on these cannot group, cannot count distinct species, and cannot be compared across
assessments or to the AOP-Wiki taxonomic applicability entries, which do carry source ids
(`taxonomy_source_id: WCS_90988` in the KER 31 structure). Finding **TX-05**.

#### (e) The evidence base is bounded far more tightly than the disclosure conveys, and is severely recency-skewed

KER 31 v11 PRISMA: `identified` 16,749; `after_date_oa_filter` 151; `fulltext_retrieved` 25;
`papers_contributing` 7; `statements_admitted` 27. The three rated axes rest on 7, 3 and 3
distinct sources respectively. Twenty-five full texts out of 16,749 identified is **0.15 per cent**
of the identified pool.

The disclosure is split across two places that are not reconciled. The completeness sentence
(§3.10 item 4) is bounded by the **queued** pool of 150 and never mentions 16,749; the PRISMA
table carries 16,749 and is rendered elsewhere. Neither the report nor the UI states the ratio.

More seriously, of the 156 article metadata records on KER 31 v11, **127 are from 2026 and 23
from 2025**: 150 of 156 from the last two calendar years, against a declared 15-year window, and
with the biological-plausibility pass explicitly relaxing the window entirely (`app.py:1608-1610`).
Exactly one 2014 paper survives into the corpus (`Oduwole et al., 2014`, which the BP narrative
cites). For an axis whose descriptors turn on established mechanistic knowledge, a corpus that is
96 per cent two years old is a structural exclusion of the foundational literature, and the
window relaxation did not repair it. The mechanism was not determined in this lane: no `sort`
parameter is passed in `backend/retrieval/epmc.py:381-386`, so the ordering is Europe PMC's
default and the skew may originate there or in the query shape. Finding **TX-18**, flagged to the
retrieval lane for diagnosis.

#### (f) The export gate measures retrieval failure, not evidence adequacy

`backend/api/app.py:987` gates AOP-Wiki page export on `not comp.partial`.
`failure_ledger.py:212-213` computes `partial = fraction_unread > threshold_fraction` with
`threshold_fraction` 0.05, where `unread` counts papers queued **and not read because of a
failure**, excluding `beyond_cap` by construction (`RunCompleteness.beyond_cap` was 125 on KER 31
v11, `unread` was 0, `partial` was `False`).

So the only automated gate between a Ponder assessment and an AOP-Wiki page export passed a run
that read 0.15 per cent of its identified pool, rated three axes on 3 to 7 sources, had zero
in-domain study records, and had zero human-validated statements. The gate is not wrong about what
it measures; it is being asked to answer a question it cannot see. Finding **TX-03**.

#### (g) Nothing requires the human decision the tool says is required

`AboutPanel.tsx:170` states that "Human validation is required before any usage of outputs" and
the Docs page §10 describes accept and reject. In both assessments read, **`n_accepted` is 0 on
every rated axis** (KER 31: 12, 9, 6 admissible, 0 accepted; KER 302: 305, 238, 28 admissible, 0
accepted). `build_evidence_context()` admits every non-REJECTED statement, so the published
ratings rest entirely on unreviewed extraction, which is the intended first-run behaviour.

The disclosure of that fact does not survive export. `verdict_engine.py:577-590` computes
`n_admissible` and `n_accepted`, `EvaluationPanel.tsx:890-891` renders "rated over N admissible,
M human-validated", and **no occurrence of `n_accepted`, `n_admissible` or "human-validated"
exists in `backend/synthesis/report.py` or `backend/synthesis/aopwiki_page.py`**. A document that
leaves the application loses the one number that distinguishes a reviewed assessment from a raw
draft. That is V-08's remaining half, and this lane confirms it on the newest record.

Compounding it: `evidence_confidence` is stored as **High** on all three KER 31 axes while
`n_accepted` is 0 and the axes rest on 3 to 7 sources. The field is no longer rendered in the
backend renderers (consistent with D-06's withdrawal) but it is still **set on the record and
present in the stored payload and any JSON export**. A downstream consumer reading the record
sees `"evidence_confidence": "High"` beside `"n_accepted": 0`. Finding **TX-13**.

### 4.3 Does the output answer the questions an AOP developer and a regulatory reviewer ask?

| Question a KER assessment must answer | Handbook locus | Ponder today | Verdict |
|---|---|---|---|
| Is there a mechanistic basis? | §3G-i, Annex 1 item 1 | rated, narrative, uncertainties, appraisal, verbatim descriptors | **yes**, and well |
| Is the dose-response concordant? | Annex 1 item 3 | asked per study record; 15-30 % populated in the records on disk | **partly** |
| Is the temporal sequence concordant? | Annex 1 item 3 | asked; same coverage; `same_experiment` discarded | **no**, not reliably |
| Is incidence concordant? | Annex 1 item 3 | asked; 1 of 101 records carries an incidence value | **no** |
| Were both events measured in the same experiment? | Annex 1 item 3, A.3.2 | computed, counted, never stored | **detected and discarded** (TX-04) |
| Is the upstream event essential? | §4B | out of KER scope by design; AOP-level module exists (`essentiality.py`) | **correctly out of scope**, and the exclusion is stated |
| In which taxa, sexes and life stages does it hold? | §3D | three rated applicability topics plus a synthesis topic; authored applicability is read and the derived rows are explicitly marked as not filtered to it (`report.py:303-307`) | **yes**, and the authored/derived separation is handled better than most |
| What is known quantitatively? | §3I, Annex 2 | rated axis plus three dedicated topics (response-response, time scale, feedback loops) and a `QuantitativeFinding` object | **yes in structure**, thin in substance (31 findings in KER 302, 9 with no value) |
| What is uncertain or inconsistent? | §3G-ii | mandatory per topic plus a dedicated synthesis topic | **yes**, to the point of excess (23,896 characters on KER 302) |
| What would make this KER usable in a quantitative AOP? | Annex 2 | the three QU topics address it; no response-response function, no parameterisation, no uncertainty on a parameter | **no** |

The last row is the one that matters for a quantitative AOP. `QuantitativeFinding`
(`evaluation.py:612-630`) holds `kind` in {`response_response`, `threshold`, `time_scale`},
a statement, an optional string `value` and an optional span. On KER 302 v11 there are 31 findings:
15 response-response, 10 time-scale, 6 threshold; 9 carry no `value` and 2 carry no span. The
first is "r=0.886" from a correlation between serum androstenedione and follicular-fluid oestradiol.
A correlation coefficient is not a response-response function. Nothing in the object can hold a
slope with units, an EC50 with its confidence interval, a model form, or the parameter uncertainty
a qAOP needs. That is a scope statement Ponder should make, not a gap it should be criticised for
having, provided it says so: **Ponder characterises the quantitative understanding of a KER in
the Annex 2 sense and does not extract parameters for a quantitative AOP.** No surface says that
today.

### 4.4 The toxicological view on A-12 (methods that quantify a key event)

A-12's design is sound and its two load-bearing constraints are the right two: descriptive not
prescriptive, and `evidence_class` must separate a validated assay from a method used once. From a
test-guideline standpoint, the record it specifies is missing fields a user would need before the
catalogue is usable, and holds one that invites misuse.

**What a method record must hold to be scientifically useful**, judged against OECD TG practice
and the way AOP-Wiki curators fill the *How it is Measured or Detected* element:

| Field | Why | In A-12 as drafted |
|---|---|---|
| method name | identity | yes |
| **the readout actually quantified** | "CYP19A1 activity" and "CYP19A1 mRNA" are different events | yes (`readout`) |
| biological model system | an assay in a cell line is not the same measurement as in tissue | yes (`model_system`) |
| direct or proxy | a proxy measures something correlated with the KE | yes (`directness`) |
| **validation tier, as a controlled vocabulary** | OECD TG number / ISO / OECD-validated but not a TG / published method / single-use | `evidence_class` exists; **the vocabulary is not specified** |
| **the TG or guideline number itself** | a regulator checks the number, not the word "validated" | **absent** |
| **the endpoint's units and the typical dynamic range** | a method that cannot resolve the effect size of interest is not fit for the KE | **absent** |
| **the measured entity's relation to the KE definition** | KEs are defined as a change in a measurable biological state; the method must map to that state, not to the pathway | implied by `directness`, not explicit |
| regulatory acceptance status and jurisdiction | an assay accepted under REACH is not thereby accepted under TSCA | **absent** |
| span and source | provenance | yes |

**One hazard to design out.** A-12 keys the catalogue on the key event, which is correct, and
de-duplicates through the statement bank. A method extracted from a paper that used it on a
*different* species or life stage than the KE's applicability will enter the catalogue with no
field recording that mismatch, and will then be offered for a KE whose domain it does not cover.
The record needs the species and life stage the method was demonstrated in, separate from
`model_system`, and the UI must not offer a method for a KE whose authored applicability it falls
outside without saying so. That is the same `domain_scope` logic already written for study
records, applied to a second object.

**One thing to drop.** A-12 part (b) proposes a literature pass for methods. That is the expensive
half and it is the half most likely to produce entries whose validation tier is `unknown`. Part
(a), surfacing `measurement-methodology` and `associated-tests` that are already ingested and
discarded (`aopwiki.py:404`, `xsd_types.py:149-167`), is a lookup with no inference, is S-sized,
and gives a user most of the value. Ship (a) and the `evidence_class` vocabulary, and make (b)
conditional on whether (a) leaves a real gap.

### 4.5 The toxicological view on A-13 (prototypical stressors for the MIE)

A-13's central insight is the correct one and is stated precisely: `StudyRecord.stressor` and a
curated prototypical stressor are different objects, and conflating them would let a chemical that
appeared once in one experiment be presented as a prototypical initiator. Three additions from
test-guideline practice.

1. **Chemical identity must be an identifier with its registry named, not a name.** A-13 says
   "Carry chemical identity as an identifier, not a name, through A-10", which is right, but the
   AOP-Wiki `chemical-initiator` block carries a `chemical-id` and a `user-term`
   (`schema/aop-wiki.xsd:257-280`) whose registry is not self-describing. Store the registry
   (CAS, DTXSID, InChIKey, ChEBI) alongside the value. A DTXSID and a CAS number for the same
   substance are not interchangeable keys, and a user-term is a label.
2. **A stressor record must carry the form actually tested, not only the substance.** For an MIE,
   initiation depends on the species present: a metal salt, its free ion and a nanoparticulate
   form of the same element initiate different molecular events. The curated AOP-Wiki record
   often does not distinguish them; a proposed candidate from part (b) must record the form as the
   paper states it, with its span, or be rejected.
3. **Part (b)'s extraction contract needs one more exclusion than it states.** A-13 correctly
   rejects mere co-occurrence of a chemical with the event. It should also reject a statement in
   which the chemical produces the event **downstream of another initiator**, which is the common
   case in a mixture or a metabolically activated compound. The contract should require the
   statement to assert interaction with, or action upon, the molecular target the MIE names.
   The acceptance test A-13 specifies (a paragraph that merely mentions a chemical alongside the
   event yields no candidate) should gain a second fixture: a paragraph stating that the compound
   causes the event through a named upstream mechanism also yields no candidate.

One scope caution. A-13 says the MIE is where initiation is defined, which is right, and that
stressors attached to downstream KEs are ingested but not proposed. That asymmetry should be
visible in the interface, because a curator looking at a downstream KE's stressor list and seeing
it shorter than the MIE's will otherwise read the difference as evidence, not as policy.

---

## 5. Status calls on the roadmap items in this lane

| Item | Roadmap status | This lane's call | Basis |
|---|---|---|---|
| **S-07** State the endorsement pipeline honestly | 🟡 partial (AOP_WIKI_SPECIALIST) | 🟡 **partial, confirmed; one clause worse than recorded** | The About block at `AboutPanel.tsx:89-92` and `:154-157` carries statements (i)-(iv). The Docs page carries none (`grep EAGMST backend/` → no hits). `report.py:384-390` is a generic disclaimer; `aopwiki_page.py:411-414` is a draft note. No render test. No reference tier printed. **Additionally:** the negative half still holds, but `LandingPage.tsx:183-185` ("line by line") is a fidelity overstatement the Accept clause does not catch |
| **S-08** Method + validation paper | 🔲 open, no acceptance criterion | 🔲 **open; criterion proposed in §7** | Nothing written. The two [S-08] texts noted by COMPUTATIONAL_SCIENTIST are reconciled by Appendix B's renumbering of the duplicate to S-12; the Track S [S-08] is the paper item and is the one carried here |
| **S-09** Dissemination and funding | ❔ carried, not re-checked | ❔ **carried; still no acceptance criterion** | Not assessed at this depth; it is a project-management item, not a claim-honesty one, and should be split from topic 15 |
| **H-19** Becker Table 1 attribution | 🔲 open | 🔲 **open, and under-scoped** | All five cited `app.py` sites verified present at the stated lines. Two further sites found: `app.py:2545` and `report.py:584`. The Accept clause's grep would miss the second. See TX-06 |
| **P-21** `.env.example` provider | 🔲 open | 🔲 **open, and under-scoped** | `.env.example:2-3` verified. Three further surfaces carry the same claim: `README.md:23,55`, `ARCHITECTURE.md:27,55,89,94,120,288`, and seven statements in the Docs page. See TX-07 |
| **P-24** Four standing statements in the interface | 🔲 open | 🔲 **open, confirmed** | `AboutPanel.tsx:139-158` verified as described; statements (i) and (iv) are present in the separate standing block at `:89-92`, which the item's evidence does not note, so the About panel is **closer to done than recorded**: what is genuinely absent from the UI is the benchmark and stability status line. `grep -rn benchmark frontend/src` returns nothing, confirmed |
| **R-30** Documentation claim audit as a recurring check | 🟡 partial | 🟡 **partial, confirmed; three new contradicting claims found** | No caller-existence test exists. The `abstract_screened` instance cited at `app.py:1733-1734` is still live. Three further live instances found by this lane: the Gemini contradiction (§3.4), the twelve-of-sixteen topic table (§3.5), the tables-indexed contradiction (§3.6) |
| **P-17** Build-status registry | 🔲 open | ❔ **not assessed at this depth** | Out of this lane's verification path; the UX lane holds it. The one claim in scope is confirmed stale: `App.tsx:104` still describes "a list of fourteen unfinished surfaces" |
| **V-08** Human-validated fraction | 🟡 partial | 🟡 **partial, confirmed on the newest record** | `n_accepted` 0 on all three KER 31 axes; neither renderer carries the fraction; `evidence_confidence` High is stored uncapped. See TX-13 |
| **R-20** Stability harness | 🟡 partial / 🔲 open | 🟡 **partial; the citation half is further along than both status lines record** | The measured 20-run figure is now carried in user-facing prose at `app.py:1923-1927` and `report.py:_MEASURED_REPRODUCIBILITY`, with N and design stated. The harness, the `make stability` target and `tests/stability/` remain absent |
| **S-01** Blind the benchmark | 🔲 open | 🔲 **open, confirmed** | `grep -rni 'blinded|reference_blinded' backend/ scripts/ tests/` returns nothing |
| **A-12** KE method catalogue | 🔲 open | 🔲 **open; design sound, record incomplete** | See §4.4 |
| **A-13** Prototypical stressors | 🔲 open | 🔲 **open; design sound, contract needs one exclusion** | See §4.5 |

---

## 6. Corrections to the record

1. **H-19 Accept clause is too narrow.** It names `backend/api/app.py` and `frontend/src`. The
   same sentence ships from `backend/synthesis/report.py:584` into every exported Markdown report
   and from `backend/api/app.py:2545` into every HTML report. Widen to all of `backend/` and
   `frontend/src`.
2. **P-21 Problem statement is too narrow.** It describes `.env.example` as "the one file a new
   deployer copies". `README.md:23` gives the same instruction in the quick start,
   `README.md:55` lists provider choice as a feature, and `ARCHITECTURE.md` names Gemini in both
   diagrams. A deployer reads the README first.
3. **P-24 Evidence understates what the About panel already carries.** The item says the panel
   carries "the third statement and a general human-validation line, but not the first or the
   fourth". `AboutPanel.tsx:89-92` carries both the first and the fourth verbatim in a separate
   `.pab-standing` block above the one the item inspects. What is genuinely missing from the UI is
   the validation-status line, which is the part of the item worth keeping.
4. **S-07's AOP_WIKI_SPECIALIST status cites `aopwiki_page.py:365-371`.** The note is now at
   `aopwiki_page.py:411-414`; `:355-395` is `_run_configuration_html`. The substance of the status
   is unchanged.
5. **R-20's roadmap text cites `app.py:1105` and `report.py:408` as carrying the test-name
   citation.** LLM_AGENT_ENGINEER already corrected the first; this lane confirms the second:
   `report.py:408` is inside the rated-axes summary table, and the reproducibility prose is at
   `report.py:607-609`, where it now cites the measured figure and not the test name. That half of
   the item's Accept clause is **met** on both report surfaces and on the Docs page.
6. **The Docs page does not have fifteen accurate sections about the current pipeline.** Section 4
   describes twelve of sixteen topics; sections 4a and 5 contradict each other on table indexing;
   seven statements across sections 3, 5, 10 and 15 describe a provider section 12 says was
   removed. A reviewer told "the Docs page states how the engine works" should be told which parts
   do not.
7. **`tests/fixtures/` is untracked in git** (`git status --porcelain tests/` → `?? tests/fixtures/`),
   and `tests/fixtures/aop/` is an empty directory. 54 tests across three modules cannot run for
   anyone, including the owner. The roadmap records no item for this; R-01 covers landing the
   tree but not the specific fact that the suite is unrunnable without files that were never
   committed.
8. **The unit suite reads untracked live run output by CWD-relative path.**
   `tests/unit/test_evidence_anchors.py:30` globs `test_runs/{pattern}` and
   `:444` opens `frontend/src/App.tsx`. `git ls-files test_runs` returns nothing. The suite
   therefore only passes when run from the repository root of a machine that happens to hold 44
   JSON run records totalling about 20 MB.
9. **`pyproject.toml:13` declares `requires-python = ">=3.11"` and `[tool.ruff] target-version =
   "py311"`, and the code requires 3.12.** One module of 84 fails to compile on 3.11.
10. **The roadmap's "shortest defensible path" asserts that "Nothing in the science layer blocks
    a launch".** That is true of the engine's ability to produce output and it is not true of the
    policy layer: a public instance with no intended-use statement, no out-of-scope statement and
    no acceptable-use policy is not launchable on scientific-integrity grounds, independent of the
    legal position. TX-01 belongs in that ten-item table.

---

## 7. What is missing from the roadmap

1. **Intended use, out-of-scope and acceptable use as a research instrument.** Topic 15 covers
   what the project says about its own status and fidelity. It does not cover what the tool is
   for. L-10 covers terms of use as a legal instrument. Nothing covers the scientific
   intended-use statement.
2. **A human-in-the-loop requirement with an enforcement point.** Three surfaces say human
   validation is required. No code path requires it, and the one number that would show whether it
   happened does not survive export.
3. **An export-fitness gate.** `completeness.partial` is the only gate and it cannot see evidence
   adequacy, domain coverage or validation state.
4. **Persistence of the `same_experiment` determination.** No item covers it; A8 is cited in the
   model comment as the finding that motivated the field.
5. **Taxon binding on the study record.** A-10 covers chemical identity as an identifier; the
   equivalent for species is not in the roadmap.
6. **A scope statement about quantitative AOPs.** The project should state that it characterises
   quantitative understanding in the Annex 2 sense and does not extract qAOP parameters.
7. **A citation and attribution policy that names the reproducibility fields.** S-08 covers the
   paper; nothing covers what a user must record when they put an output in a manuscript.
8. **A declared minimum Python version and a backend CI job that would have caught its violation.**
   R-35 covers backend CI; the version floor itself is not stated as an item.
9. **Regeneration of `ponder_methodology_bundle.md`, or its withdrawal.**
10. **An "evidence sufficiency" disclosure reconciling the identified pool with what was read.**
    Both numbers exist; nothing states the ratio where a reader of a rating will see it.

---

## 8. New items

Each is in the roadmap's form. Identifiers are lane-local and are to be renumbered centrally.

- **[TX-01] No intended-use, out-of-scope or acceptable-use statement exists** · P0 · S · 🔲 open
  *Problem:* A repository-wide search for `acceptable use`, `terms of use`, `intended use`,
  `research use only` and `research-only` returns hits only in `notes.md:15`, `:17` and `:36`,
  which are backlog lines. Four surfaces carry four differently worded disclaimers
  (`AboutPanel.tsx:170`, `app.py:1375-1377`, `report.py:384-390`, `aopwiki_page.py:411-413`) and
  none states what Ponder is for. A public instance cannot be opened to users without it, and a
  reviewer cannot evaluate fitness for a purpose that has not been stated.
  *Change:* Adopt the text drafted in §9 of this report as five constants in one module
  (`backend/policy_text.py`), imported by the About panel, the Docs page, both report renderers
  and the AOP-Wiki page block: `INTENDED_USE`, `OUT_OF_SCOPE`, `HUMAN_IN_THE_LOOP`,
  `REGULATORY_BOUNDARY`, `ACCEPTABLE_USE`. Render the first three wherever a rating is read and
  all five on the Docs page and in a policy route served at `/api/policy`.
  *Accept:* `tests/unit/test_policy_text.py` asserts that each of the five constants appears in
  the Docs page render, in the Markdown report render, in the HTML report render and in the
  AOP-Wiki page render, and that `frontend/src` imports the same strings from one source; a test
  asserts no surface states an intended use not present in `INTENDED_USE`.
  *Deps:* none · *Blocks:* G5

- **[TX-02] Version identity is incoherent across the version log, the tags and the code** · P0 · S · 🔲 open
  *Problem:* `VERSIONS.md:8-9` states that an annotated tag is the identifier; `VERSIONS.md:13`
  lists v1.0.0 dated 2026-11-25 as current with tag `v1.0.0`. `git tag` returns only `prototype`.
  `backend/app_info.py:11`, `frontend/src/appInfo.ts:5` and `pyproject.toml:11` all set 0.2.0, so
  the About badge, the Docs title, both report footers and the citation line at `app.py:1988`
  print 0.2.0. A user citing Ponder cites a superseded version string, and the version the log
  calls current cannot be checked out.
  *Change:* Either create the annotated tag and raise `APP_VERSION` in the three declaration
  sites, or amend `VERSIONS.md` to record v1.0.0 as prepared and untagged with 0.2.0 as the
  running version. Add a single source for the version that the other two read, or a test that
  asserts the three agree.
  *Accept:* `tests/unit/test_app_info.py` asserts `backend.app_info.APP_VERSION` equals the
  `version` in `pyproject.toml` and the `APP_VERSION` in `frontend/src/appInfo.ts`, and that a
  git tag `v{APP_VERSION}` exists or that `VERSIONS.md` marks that version untagged.
  *Deps:* R-01

- **[TX-03] The AOP-Wiki export gate measures retrieval failure, not evidence adequacy** · P0 · M · 🔲 open
  *Problem:* `app.py:987` gates export on `not comp.partial`, and `failure_ledger.py:212-213`
  defines `partial` as the unread fraction exceeding 0.05, where unread excludes `beyond_cap` by
  construction. KER 31 v11 passed the gate with `identified` 16,749, `fulltext_retrieved` 25,
  `beyond_cap` 125, `papers_contributing` 7, zero in-domain study records and zero human-validated
  statements.
  *Change:* Keep `partial` as the retrieval-failure measure it is and add a separate
  `export_fitness` object computed at export time carrying: the read-to-identified ratio, the
  per-axis distinct source count, the in-domain study-record count against the authored
  applicability, and the human-validated fraction. Refuse the AOP-Wiki page export when the
  human-validated fraction is zero, and render every other quantity in the page block whether or
  not the export proceeds. Do not add a composite score.
  *Accept:* `tests/unit/test_export_fitness.py` asserts that a record with `n_accepted == 0` on
  any rated axis returns 403 from the AOP-Wiki page route with the reason named; that a record
  with zero in-domain study records exports with an explicit in-domain count of 0 rendered in the
  page block; and that `export_fitness` carries the read-to-identified ratio computed from
  `prisma_counts`.
  *Deps:* V-08 · *Blocks:* G5

- **[TX-04] The concordance re-read's same-experiment determination is counted and then discarded** · P0 · S · 🔲 open
  *Problem:* `StudyEvidenceRecord.same_experiment` is documented at `evaluation.py:173-177` as
  written by the concordance re-read, is rendered into the rating prompt at
  `study_extractor.py:404-406` as "the two events were measured in SEPARATE experiments", and is
  counted into `prisma_counts["concordance_separate_experiments"]` at `assessor.py:1331-1332`.
  `_merge_concordance` writes only `_PAIRED_FIELDS` (`assessor.py:1311-1312`) and the three
  concordance strings; a repository-wide grep finds no assignment to `same_experiment` anywhere in
  `backend/`. It is `None` in 11 of 11 KER 31 v11 records and 101 of 101 KER 302 v11 records,
  while KER 31's PRISMA reports `concordance_separate_experiments: 1`. The Handbook A.3.2
  criterion that both events must change in the same experiment is detected, counted and dropped
  before it reaches either the rating prompt or the reader.
  *Change:* Add `same_experiment` to the merge in `_merge_concordance`, writing it only when the
  target's value is `None` (the same first-read-wins rule as the paired fields). Render it in the
  study-record table in both report renderers and in the AOP-Wiki page block. Where it is `False`,
  exclude the record from `handbook_empirical_counts()`'s dependent-change count, which is the
  count the empirical anchor rests on.
  *Accept:* `tests/unit/test_concordance.py` asserts that a re-read payload carrying
  `same_experiment: false` leaves the stored record with `same_experiment is False`; that the
  rendered rating prompt for that record contains the separate-experiments sentence; and that
  `handbook_empirical_counts()` does not count that record as a dependent change in both events.
  *Deps:* none

- **[TX-05] Study-record species is free text, so concordance cannot be aggregated or matched to the authored domain** · P1 · M · 🔲 open
  *Problem:* `StudyEvidenceRecord.species` (`evaluation.py:161`) is a bare string. The two records
  on disk contain `Rattus norvegicus`, `Rattus norvegicus (Sprague-Dawley)` with an en dash,
  `Rattus norvegicus (Sprague-Dawley)` with a hyphen, `Sprague Dawley rats` and `NMRI mice` as
  five distinct values for two species, and `Mus musculus (C57BL/6)` and `Mus musculus (B6CBAF1/J)`
  as two more. The AOP-Wiki applicability block the record is compared against carries source
  identifiers (`taxonomy_source_id: WCS_90988` on KER 31). A "by-species concordance table"
  (`app.py:1662`) built on free text cannot group, cannot count distinct species, and
  `domain_scope`'s match is string-based against the same unnormalised values.
  *Change:* Add `taxon_id` and `taxon_source` to `StudyEvidenceRecord`, resolved through the
  existing taxonomy module, with the strain or stock kept separately in a `strain` field and the
  model's free-text `species` retained verbatim as the paper's own words. Resolve on extraction;
  an unresolved species stores `taxon_id = None` and is reported as unresolved, never guessed.
  Key `domain_scope` on the identifier where one exists and fall back to the string match only
  when it does not, recording which path was taken.
  *Accept:* `tests/unit/test_taxonomy.py` asserts that the five Rattus and Mus variants above
  resolve to two distinct `taxon_id` values with their strains preserved; `tests/unit/test_domain_scope.py`
  asserts that a record resolved by identifier records `match_basis == "taxon_id"` and that an
  unresolved species yields `undetermined` and never `in-domain`.
  *Deps:* A-10 (identifier discipline)

- **[TX-06] Widen H-19's acceptance criterion to the report renderers** · P1 · S · 🔲 open
  *Problem:* H-19's Accept clause greps `backend/api/app.py` and `frontend/src`. The same
  mis-attribution ships from `backend/synthesis/report.py:584` into every exported Markdown
  report and from `backend/api/app.py:2545` into every HTML report. The report is the artefact
  most likely to reach a reviewer.
  *Change:* Replace H-19's grep scope with all of `backend/` and `frontend/src`. Separately, the
  table at `app.py:1675-1680` headed "Rating rubric (Becker Table 1, verbatim)" is a paraphrase;
  generate it from the `prompts.py` constants or delete the word "verbatim".
  *Accept:* a grep test over `backend/` and `frontend/src` asserts no surface pairs "Becker" with
  "Table 1" or "descriptors"; a render test asserts the Docs rubric table text is identical to the
  corresponding `prompts.py` constants.
  *Deps:* H-19, H-07

- **[TX-07] Widen P-21 to the README, ARCHITECTURE and the Docs page** · P1 · S · 🔲 open
  *Problem:* `README.md:23` instructs a new deployer to set `LLM_PROVIDER=gemini` as the default,
  `README.md:55` lists provider choice as a feature, `ARCHITECTURE.md:27,55,89,94,120-121,288`
  names Gemini in both diagrams, and the Docs page asserts Gemini at `app.py:1417, 1478, 1538,
  1625, 1768, 1991-1995, 1999` while denying it at `app.py:1801-1803`.
  *Change:* Remove or correct every site. Fold the provider description into one generated block
  read from `PROVIDER_MODEL_CHOICES`, so a provider change cannot leave prose stale.
  *Accept:* a grep test over `README.md`, `ARCHITECTURE.md`, `.env.example`, `backend/` and
  `frontend/src` fails on any occurrence of a provider name not present in
  `PROVIDER_MODEL_CHOICES`.
  *Deps:* P-21

- **[TX-08] The Docs page topic table lists twelve of sixteen registered topics** · P1 · S · 🔲 open
  *Problem:* `backend/assessment/topics.py` registers sixteen topics and the About card says
  sixteen (`AboutPanel.tsx:97`). The Docs table at `app.py:1563-1576` lists twelve, omitting
  `uncertainties_inconsistencies` (`topics.py:129`), `response_response_relationship` (`:182`),
  `time_scale` (`:191`) and `feedback_loops` (`:200`). The three omitted Annex 2 topics are the
  quantitative ones. A reviewer checking Handbook coverage against the Docs page would conclude
  they are absent.
  *Change:* Generate the table from the registry at render time instead of maintaining it by
  hand. The registry already exposes key, label, handbook section, kind and rated flag
  (`topics.py:284`).
  *Accept:* `tests/unit/test_docs_page.py` asserts the rendered table has one row per entry in the
  topic registry and that each row's handbook section string equals the registry's.
  *Deps:* R-30

- **[TX-09] The Docs page gives opposite answers on whether tables and figures are indexed** · P1 · S · 🔲 open
  *Problem:* `app.py:1545-1549` states that table captions, table rows and figure captions are
  indexed; `app.py:1613-1616` states that tables and figures are skipped. A reader deciding
  whether concordance data reported in a table could have been captured gets both answers from one
  document.
  *Change:* Delete the stale paragraph; state the indexed unit types once, generated from or
  tested against `JatsChunker`'s actual unit kinds.
  *Accept:* `tests/unit/test_docs_page.py` asserts that every unit kind `JatsChunker.chunk()` can
  emit is named in the Docs page retrieval section, and that the phrase "Tables and figures are
  skipped" does not appear.
  *Deps:* R-30

- **[TX-10] `prompts.py` does not compile on the declared minimum Python version** · P0 · S · 🔲 open
  *Problem:* `pyproject.toml:13` declares `requires-python = ">=3.11"` and
  `[tool.ruff] target-version = "py311"`. `backend/assessment/prompts.py:1033` contains a nested
  f-string whose expression part holds a `\u2014` escape, which is a `SyntaxError` on 3.11 and
  legal only from 3.12 (PEP 701). A compile sweep over all 84 modules under `backend/` on Python
  3.11.15 fails on exactly that one. A third party installing per `pyproject.toml` on 3.11 cannot
  import the assessment package at all, which defeats the reproducibility a method paper requires.
  *Change:* Either raise the declared floor to `>=3.12` in `pyproject.toml` and the ruff target, or
  hoist the expression out of the f-string. Prefer the first if 3.12 syntax is wanted elsewhere;
  state the decision in `DECISIONS.md`.
  *Accept:* a CI job runs `python -m compileall backend/` on the lowest version `requires-python`
  admits and fails the build on any `SyntaxError`.
  *Deps:* R-35

- **[TX-11] 54 tests cannot run because `tests/fixtures/` was never committed** · P0 · S · 🔲 open
  *Problem:* `git status --porcelain tests/` reports `?? tests/fixtures/`, and
  `tests/fixtures/aop/` is an empty directory on disk. `pytest tests/unit` errors 53 tests and
  fails 1 on `FileNotFoundError: tests/fixtures/aop/two_ker_aop.xml`: 24 in
  `test_aop_authoring.py`, 22 in `test_aop_layer.py`, 8 in `test_aop_cancellation.py`. The entire
  AOP-layer suite is unrunnable for the owner and for anyone else.
  *Change:* Commit the fixture tree. If `two_ker_aop.xml` no longer exists anywhere, regenerate it
  from the snapshot and commit it with a note recording the AOP it was cut from.
  *Accept:* on a fresh clone with no untracked files, `pytest tests/unit` collects and runs every
  test with zero `FileNotFoundError`; CI runs the suite on every push (R-35) so the condition
  cannot recur.
  *Deps:* R-01, R-35 · *Blocks:* G1

- **[TX-12] The unit suite reads untracked live run output by CWD-relative path** · P1 · M · 🔲 open
  *Problem:* `tests/unit/test_evidence_anchors.py:30` resolves `glob.glob(f"test_runs/{pattern}")`
  and `:444` opens `frontend/src/App.tsx`, both relative to the process working directory.
  `git ls-files test_runs` returns nothing: the 44 JSON records the suite reads, about 20 MB of
  live assessment output, are untracked. The suite therefore passes only when run from the
  repository root of a machine that holds those files.
  *Change:* Cut small, committed fixtures from the records the tests actually need and resolve
  them from `Path(__file__).parent`, not from the working directory. Where a test genuinely needs
  a whole real record, commit one reduced record under `tests/fixtures/records/` with the fields
  it asserts on preserved.
  *Accept:* `pytest tests/unit` passes when invoked from a directory other than the repository
  root on a clone with no untracked files.
  *Deps:* TX-11

- **[TX-13] Exports lose the human-validated fraction, and `evidence_confidence` is stored uncapped** · P1 · S · 🔲 open
  *Problem:* `verdict_engine.py:577-590` computes `n_admissible` and `n_accepted`;
  `EvaluationPanel.tsx:890-891` renders them; no occurrence of either field or of
  "human-validated" exists in `backend/synthesis/report.py` or `backend/synthesis/aopwiki_page.py`.
  A document that leaves the application loses the only number distinguishing a reviewed
  assessment from a raw draft. On KER 31 v11 all three axes carry `n_accepted: 0` and
  `evidence_confidence: "High"`; the field is no longer rendered in the backend but is still set
  on the record and present in any JSON export, so a downstream consumer reads High beside zero.
  *Change:* Render "rated over N admissible statements, M human-validated" per axis in both report
  renderers and in the AOP-Wiki page rating badges, from one shared helper. Either stop setting
  `evidence_confidence` on the record (it has been withdrawn from display) or clamp it at Moderate
  while `n_accepted` is 0, and record which decision was taken in `DECISIONS.md`.
  *Accept:* `tests/unit/test_syntheses.py` asserts the fraction appears per axis in the Markdown
  report, the HTML report and the AOP-Wiki page block; a test asserts that a record with
  `n_accepted == 0` on an axis cannot carry `evidence_confidence == "High"` on that axis.
  *Deps:* V-08

- **[TX-14] There is no citation and attribution policy, and the two citation instructions disagree** · P1 · M · 🔲 open
  *Problem:* `app.py:1987-1989` tells a user to cite the GitHub repository with the version string,
  which currently renders 0.2.0; `app.py:2032-2043` carries an "under construction" badge and a
  placeholder journal citation for a paper that does not exist. Neither asks the user to record
  the evaluation id, the AOP-Wiki snapshot version, the model ids or the prompt-bundle hashes, all
  four of which are captured per run in `run_fingerprint` and already rendered in the AOP-Wiki page
  block (`aopwiki_page.py:374-395`). Neither mentions AI-assistance disclosure.
  *Change:* Replace both with one policy, drafted in §9.7, stating what to cite for the tool, what
  to cite for the assessment, and what run identifiers must accompany any reported result. Emit a
  ready-to-paste provenance block at the end of every report and page export, built from the
  fingerprint.
  *Accept:* `tests/unit/test_syntheses.py` asserts every exported report and page carries a
  provenance block containing the evaluation id, version, AOP-Wiki snapshot version, every model
  id in the fingerprint and the prompt-bundle hash; a grep test asserts only one citation
  instruction exists across all surfaces.
  *Deps:* TX-02, LA-02

- **[TX-15] The methodology bundle is a frozen snapshot of a superseded tree** · P2 · S · 🔲 open
  *Problem:* `ponder_methodology_bundle.md` opens "Generated for a read-only audit. Each section is
  a repo file verbatim" and embeds `backend/assessment/prompts.py` at 422 lines headed "Gemini
  prompt library". The current file is 1,635 lines and names no Gemini. The document most likely
  to be sent to a reviewer asking to see the prompts is wrong by a factor of four.
  *Change:* Either add a generator script and regenerate on release, stamping the commit it was
  cut from in the header, or delete the file and point reviewers at the repository at a tag.
  *Accept:* the bundle's header carries the commit sha it was generated from and a release-checklist
  step regenerates it; or the file is absent and no surface references it.
  *Deps:* TX-02

- **[TX-16] A-12's method record needs a validation tier vocabulary and a demonstration-domain field** · P1 · M · 🔲 open
  *Problem:* A-12 requires `evidence_class` to distinguish a validated assay from a single-use
  method but does not specify its vocabulary, and the record carries no guideline number, no units
  or dynamic range, no regulatory acceptance status, and no record of the species and life stage
  the method was demonstrated in. A method extracted from a paper that used it in a different
  species than the key event's applicability would be offered for that key event with nothing
  recording the mismatch.
  *Change:* Fix `evidence_class` as a closed vocabulary {`oecd_tg`, `iso_or_cen`,
  `validated_not_tg`, `published_method`, `single_use`, `unknown`} with a `guideline_ref` field
  holding the number where one applies. Add `readout_units`, `demonstrated_taxon_id` and
  `demonstrated_life_stage`, and apply `domain_scope`'s authored-applicability comparison to the
  method record as it is applied to the study record, so a method outside the key event's authored
  domain is labelled on display.
  *Accept:* `tests/unit/test_ke_methods.py` asserts that `evidence_class` outside the vocabulary is
  refused at the model boundary; that an entry naming an OECD TG number resolves to `oecd_tg` and
  carries `guideline_ref`; that an entry whose class cannot be determined stores `unknown` and is
  never promoted; and that a method whose `demonstrated_taxon_id` falls outside the key event's
  authored taxa renders with an out-of-domain label.
  *Deps:* A-12, TX-05

- **[TX-17] A-13's extraction contract must reject downstream causation, and must carry the chemical registry and tested form** · P1 · S · 🔲 open
  *Problem:* A-13's part (b) contract rejects mere co-occurrence, which is correct and
  insufficient. The common failure in mixture and metabolic-activation literature is a statement
  that a chemical causes the molecular event through a named upstream mechanism, which is not
  initiation of that event. Separately, `chemical-id` in the AOP-Wiki schema
  (`schema/aop-wiki.xsd:257-280`) is not self-describing: a CAS number and a DTXSID for the same
  substance are not interchangeable keys. And initiation depends on the form tested: a metal salt,
  its free ion and a nanoparticulate form of the same element initiate different molecular events.
  *Change:* Require the extraction contract to assert interaction with, or action upon, the
  molecular target the MIE names. Store `chemical_registry` alongside `chemical_ids`. Add
  `tested_form`, recorded as the paper states it with its span, or the candidate is rejected.
  *Accept:* `tests/unit/test_stressors.py` asserts that a fixture paragraph merely mentioning a
  chemical alongside the event yields no candidate; that a fixture paragraph stating the compound
  causes the event through a named upstream mechanism also yields no candidate; that a candidate
  with no `tested_form` span is refused; and that a stored `chemical_ids` entry without
  `chemical_registry` cannot be written.
  *Deps:* A-13, A-10

- **[TX-18] The retrieved corpus is severely recency-skewed, and relaxing the plausibility window does not repair it** · P1 · M · 🔲 open
  *Problem:* On KER 31 v11, 127 of 156 article metadata records are from 2026 and 23 from 2025:
  150 of 156 from the last two calendar years, against a declared 15-year window
  (`date_window_years: 15` on the record) and with the biological-plausibility pass relaxing the
  window entirely (`app.py:1608-1610`). Exactly one pre-2024 paper reaches the corpus. For an axis
  whose descriptors turn on established mechanistic knowledge, this is a structural exclusion of
  the foundational literature, and it is invisible to the reader: no surface reports the age
  distribution of the corpus. No `sort` parameter is passed in `epmc.py:381-386`, so the ordering
  is Europe PMC's default; the mechanism was not diagnosed in this lane.
  *Change:* Diagnose the cause in the retrieval lane. Independently of the fix, report the corpus
  year distribution in the PRISMA block and in both report renderers, so the reader can see what
  the rating rests on.
  *Accept:* every exported report carries the publication-year distribution of the papers read;
  `tests/unit/test_prisma_render.py` asserts it is present and matches `articles_metadata`; a
  retrieval test asserts the sort order actually requested from Europe PMC is the one documented.
  *Deps:* retrieval lane for the diagnosis

- **[TX-19] The landing page claims Handbook fidelity "line by line"** · P2 · S · 🔲 open
  *Problem:* `LandingPage.tsx:183-185` states "Every assessment follows the OECD AOP Developers'
  Handbook, line by line, and Ponder delivers the evaluation report for you to use in your AOP
  projects." It is the only description a visitor sees before signing in; the About card's standing
  block is behind authentication; and the second clause points the opposite way from the report
  disclaimer at `report.py:388-390`. The open H items contradict the first clause.
  *Change:* Replace with a claim the H lane can defend, and put a one-line version of the standing
  statement and the intended-use statement under the sign-in copy at `LandingPage.tsx:308`.
  *Accept:* `tests/unit/test_landing_claims.py` (or the frontend component test) asserts the hero
  text contains no fidelity claim stronger than "follows the structure of a Handbook KER page" and
  that the sign-in panel renders `INTENDED_USE`'s first sentence.
  *Deps:* TX-01, H lane

- **[TX-20] No workflow step requires the human decision three surfaces say is required** · P1 · M · 🔲 open
  *Problem:* `AboutPanel.tsx:170`, `app.py:1375-1377` and `report.py:388-390` all state that human
  validation is required. `build_evidence_context()` admits every non-REJECTED statement, so a
  first run publishes ratings over wholly unreviewed extraction, and both records on disk carry
  `n_accepted: 0` on every axis. Nothing in the workflow asks the user to make a decision, and the
  one number showing whether they did does not survive export (TX-13).
  *Change:* Define one mandatory human decision point and enforce it at the export boundary, not
  at the rating boundary, so the pipeline stays usable as a drafting tool: an assessment may
  be run, read and exported as a *draft* with no validation, and may be exported as an AOP-Wiki
  page only after an authenticated user has recorded a per-axis adjudication (accept the rating,
  change it, or decline to call it) with a rationale. Record the adjudicator, the timestamp and
  the rationale on the record, and render them in the provenance block.
  *Accept:* `tests/unit/test_route_policy.py` asserts the AOP-Wiki page route returns 403 with a
  named reason for a record carrying no per-axis adjudication; `tests/unit/test_syntheses.py`
  asserts the adjudication block appears in the page export; a test asserts the Markdown report
  renders for an unadjudicated record and is labelled a draft.
  *Deps:* TX-03, TX-13

---

## 9. The intended-use and policy position, as publishable text

What follows is drafted for adoption. Every statement is defensible from evidence in this report
or in the audit's other lanes; locators are given where a statement rests on a specific finding.

### 9.1 Intended-use statement

> **Ponder is a drafting and triage instrument for the evidence assessment of a single Adverse
> Outcome Pathway key event relationship.** Given a key event relationship, it builds a mechanism
> focused query over the Europe PMC Open Access full-text corpus, extracts statements that are
> each anchored to a verified verbatim span in a retrieved paper, assembles per-study records of
> the upstream and downstream measurements, and drafts the sixteen topics of a KER page, four of
> which carry a qualitative rating made against the OECD AOP Developers' Handbook descriptors.
>
> It is intended for use by a person competent to evaluate the evidence it presents: an AOP
> developer, a toxicologist, a risk assessor, or a reviewer. Its output is a **draft for expert
> adjudication**. The rating it proposes is a starting position, and the evidence beneath the
> rating, not the rating, is what the tool exists to deliver.
>
> It is intended for research use. It is suitable for preparing a KER assessment for submission to
> the AOP-Wiki by an author who has read and taken responsibility for every statement in it; for
> surveying the Open Access evidence available for a relationship before committing effort to it;
> and for identifying where the evidence for a relationship is thin, out of domain, or absent.

### 9.2 Out-of-scope statement

> Ponder does **not** do the following, and must not be described as doing them.
>
> - It does not perform a systematic review. There is no pre-registered protocol, no
>   pre-specified inclusion and exclusion criteria, no dual independent screening and no risk-of-bias
>   appraisal. Its retrieval is bounded by a configurable cap and a date window, and it reads a
>   small fraction of what its own query identifies.
> - It does not search the non-Open-Access literature, preprints, grey literature, regulatory
>   dossiers, theses or any source outside Europe PMC's Open Access full-text subset.
> - It does not assess essentiality. Essentiality is an AOP-level consideration (Handbook §4B) and
>   is addressed, if at all, by the separate AOP-level pass, not on the relationship page.
> - It does not perform formal causal inference. It applies the OECD tailored Bradford Hill
>   considerations as a structured expert-judgement framework. It builds no causal graph, states no
>   causal estimand, and makes no counterfactual or identifiability claim.
> - It does not extract parameters for a quantitative AOP. It characterises quantitative
>   understanding in the Annex 2 sense, describing whether response-response relationships,
>   thresholds and time-scale information exist and what they say. It does not fit, parameterise or
>   propagate a dose-response model, and the quantitative findings it records are descriptive
>   statements with a value and a span, not model inputs.
> - It does not evaluate chemical safety, derive a point of departure, a reference dose or a margin
>   of exposure, or support any exposure or risk calculation.
> - It does not give clinical, veterinary or regulatory advice, and nothing it produces is a
>   determination under any regulatory framework.
> - It does not score, rank or aggregate numerically. Ratings are ordinal and are not treated as
>   cardinal quantities.
> - Its ratings have not been benchmarked against any reference set, and its run-to-run stability
>   has been measured once, informally, over 20 runs of 4 relationships. Where the project reports
>   that figure it reports its design with it.

### 9.3 Human-in-the-loop requirement

> **Every Ponder output requires a human decision before it is used, and the decision point is
> defined as follows.**
>
> 1. **Statement level.** Each extracted statement carries a verbatim quote, its PMCID, its
>    paragraph index and its character offsets. A user may accept, reject or override any
>    statement. A first run admits every statement that passed span verification and no statement
>    has been reviewed; ratings on such a run rest entirely on unreviewed extraction, and the
>    proportion that has been validated is reported beside every rated axis.
> 2. **Axis level, mandatory before export as a KER page.** Before an assessment may be exported in
>    a form that could be submitted to the AOP-Wiki, a named user must adjudicate each rated axis:
>    accept the proposed rating, change it, or decline to make a call, with a recorded rationale.
>    The adjudicator, the time and the rationale are recorded on the assessment and travel with
>    every export.
> 3. **Accountability.** The human author is the accountable rater. Ponder is not an author and is
>    not a co-author. Where a user submits a Ponder-assisted assessment anywhere, the responsibility
>    for every statement in it is theirs.
>
> The parts of this requirement that are not yet enforced in code are named in items TX-13 and
> TX-20 of the project roadmap, and the interface states which of them hold today.

### 9.4 Research-only framing

> Ponder is research software, under development, offered to named testers by invitation. It is not
> a product, it carries no service-level commitment, and its outputs are not retained, validated or
> certified by any body. It has not been evaluated by, and carries no standing with, the OECD, the
> AOP-Wiki, EFSA, ECHA, the US EPA or any other authority.

### 9.5 The boundary with regulatory submission

> **A Ponder assessment is not a regulatory submission and cannot be made into one by review
> alone.** A submission that relies on an evidence assessment of a key event relationship would
> require, at minimum, the following, none of which Ponder provides:
>
> | Requirement | Ponder's position |
> |---|---|
> | A documented, pre-specified literature protocol with inclusion and exclusion criteria | not provided; retrieval is cap-bounded and the protocol is not pre-registered |
> | Coverage of the non-Open-Access literature | not provided; Open Access full text only |
> | Risk-of-bias or study-quality appraisal of each included study | not provided; the evidence appraisal characterises the base as direct, indirect, mixed or none, and carries no quality grade |
> | Dual independent screening and extraction with a reconciliation record | not provided; one automated pass, with an optional second read of silent papers |
> | A demonstrated analytical performance of the instrument against a reference | not provided; no benchmark has been run |
> | Reproducibility of the stated result | partial; the run is fingerprinted with model ids, prompt hashes, caps and the AOP-Wiki snapshot version, and the pipeline does not run deterministically |
> | A named, qualified assessor accountable for each judgement | provided only once the axis-level adjudication of §9.3 is recorded |
> | An audit trail from each conclusion to its source | provided; every statement resolves to a stored span |
>
> What Ponder can legitimately contribute to a regulatory process is the last row and the evidence
> beneath it: a traceable, span-anchored assembly of the Open Access evidence for a relationship,
> which a qualified assessor then evaluates, supplements and signs.

### 9.6 Acceptable-use policy for a public instance

> By using this instance you agree to the following.
>
> 1. **Use it for research on adverse outcome pathways.** Do not use it to generate content for any
>    other purpose.
> 2. **Do not present its output as a finished assessment.** Any output you share, publish or submit
>    must be adjudicated by a competent person and must carry the provenance block the tool emits.
> 3. **Do not present its output as having regulatory or OECD standing.** Do not describe a Ponder
>    assessment as compliant, endorsed, approved or validated.
> 4. **Do not submit an unadjudicated Ponder output to the AOP-Wiki** or to any review body.
> 5. **Do not enter personal data, confidential data, or data you are not entitled to process.**
>    Assessments and the statements beneath them are stored and are visible to the members of the
>    project they belong to.
> 6. **Do not use the instance to bulk-harvest Europe PMC or the AOP-Wiki.** Both are accessed under
>    their own terms, and the caps exist partly to respect them.
> 7. **Do not attempt to circumvent the project scoping, the rights matrix or the authentication.**
> 8. **Respect the licences of the content the tool retrieves.** Europe PMC Open Access articles and
>    AOP-Wiki content carry their own licences; a quote reproduced in an export carries the licence
>    of its source.
> 9. **Report a defect you find in an assessment**, particularly a quote that does not match its
>    source, to the contact address. An unverifiable quote is a defect the project wants to know
>    about.
> 10. Access may be withdrawn for a breach of any of the above.

### 9.7 Attribution and citation policy

> **Citing the tool.** Cite the software by name, version and repository, and state the version you
> ran. Until a method paper exists, this is the citation:
>
> > Ladeira, L. (YEAR). *Ponder: an evidence assessment assistant for adverse outcome pathway key
> > event relationships* (version X.Y.Z) [software]. University of Liège. URL.
>
> **Citing an assessment.** An assessment is not a citable work on its own. Cite the primary
> literature the statements rest on. Where you report a Ponder-derived rating, report it as a
> Ponder-proposed rating that you adjudicated, and give the provenance block the export carries:
>
> > evaluation id · assessment version · AOP-Wiki snapshot version · model identifiers per stage ·
> > prompt bundle hash · retrieval caps and date window · date of run
>
> **Disclosure.** State in the methods of any manuscript that an AI-assisted tool was used, what it
> was used for, and that the authors adjudicated and take responsibility for every statement
> derived from it. Ponder is not an author.
>
> **Reproducibility.** A reader cannot reproduce your assessment from the citation alone, because
> the pipeline does not run deterministically and because Europe PMC's corpus changes. Where
> reproducibility matters, archive the exported report and the statement set alongside the
> manuscript.

---

## 10. Strategies, with options and a recommendation

### 10.1 The claim surface: how to stop it going stale again

| Option | What it costs | What it gives up | Depends on |
|---|---|---|---|
| **A. Fix the current errors by hand** | hours | nothing now; the same drift recurs, as R-30 has already demonstrated once | nothing |
| **B. Generate the volatile sections from the code they describe** (topic table from the registry, provider block from `PROVIDER_MODEL_CHOICES`, rubric text from the `prompts.py` constants, standing and policy text from one module) | 2 to 3 days | some editorial freedom in those sections | TX-08, TX-07, TX-06, TX-01 |
| **C. Replace the hand-written Docs page with generated documentation** | 1 to 2 weeks | the Docs page's expository quality, which is high | a documentation toolchain |

**Recommended: B.** The project has already proved that A does not hold: the 2026-10-23 pass fixed
the claims it found and three new contradicting claims are in the page today, two of which this
lane found. B removes the possibility of drift in exactly the four places that have drifted, and it
preserves the page's expository writing in the sections that are genuinely narrative. C is
disproportionate and would lose the thing the page is good at. Pair B with R-30's caller-existence
test, which covers a different failure mode (a documented function with no production caller) and
does not subsume it.

### 10.2 The policy layer: how much to write before opening the instance

| Option | What it costs | What it gives up | Depends on |
|---|---|---|---|
| **A. One policy page served at `/api/policy`, linked from About and the sign-in card, with §9.1-9.7 as its content** | 1 to 2 days of writing, already drafted here | nothing of substance; a user must click to read it | TX-01 |
| **B. A. plus inline rendering of the intended-use and human-in-the-loop statements wherever a rating is read** | A. plus 1 day | some interface space | TX-01, S-07, P-24 |
| **C. Defer policy to the legal lane's terms of use (L-10)** | nothing now | the scientific statement, which a terms-of-use document will not contain: L-10 is about liability and licensing, not about fitness for purpose | L-10 |

**Recommended: B.** The statements in §9.1 and §9.3 are load-bearing exactly where a rating is
read, which is the argument P-24 already makes about S-07's four standing statements; the same
constant module should carry both sets, so the honesty text and the policy text cannot drift apart.
C is the option to reject: the legal lane's instrument answers a different question, and a reviewer
asking "what is this tool for" will not find the answer in a liability notice.

### 10.3 The human-in-the-loop gate: where to put it

| Option | What it costs | What it gives up | Depends on |
|---|---|---|---|
| **A. Disclosure only: render the validated fraction everywhere and leave the workflow unchanged** | 1 day | the tool still permits an unadjudicated export that looks finished | TX-13 |
| **B. Gate the AOP-Wiki page export on a recorded per-axis adjudication; leave the Markdown report ungated and labelled a draft** | 3 to 5 days | a user who wants a page export must do the adjudication, which is the point | TX-13, TX-20, TX-03 |
| **C. Gate every export** | same as B | the tool's usefulness as a drafting aid, which depends on getting a readable draft out quickly | TX-13, TX-20 |

**Recommended: B.** It places the mandatory decision at the only boundary where the output could be
mistaken for a finished assessment, namely the AOP-Wiki-styled page, while leaving the drafting
loop fast. A is insufficient on its own, because the AOP-Wiki page export is styled to resemble the
thing it is not. C would make the tool slower to use for the task it is best at.

### 10.4 The evidence-adequacy problem: what to do about 25 of 16,749

| Option | What it costs | What it gives up | Depends on |
|---|---|---|---|
| **A. Disclose the ratio and the corpus year distribution, change nothing in retrieval** | 1 to 2 days | nothing; the assessments stay as thin as they are, honestly labelled | TX-18 |
| **B. A. plus raise the caps** | compute and provider cost per run, roughly linear | money; and it does not fix the recency skew, which is an ordering problem | nothing |
| **C. A. plus diagnose and fix the ordering, then re-measure** | 3 to 5 days of retrieval work plus one run per test KER | time before any benchmark can be trusted | retrieval lane |

**Recommended: C, with A shipped first and immediately.** A is a day's work and it is the part that
makes the current output honest; it should not wait for C. C is the part that changes the science:
a biological-plausibility axis rated from a corpus that is 96 per cent two years old is not reading
the literature the Handbook descriptors refer to, and raising the cap (B) multiplies the same
ordering, so B alone would buy more papers of the same vintage. C must land before S-03's benchmark
is run, otherwise the benchmark measures the corpus.

### 10.5 Endorsement and publication path (S-07, S-08)

This is the item the lane was asked to design, and it has a required order, because several of the
measurements depend on each other.

**What the method and validation paper must contain.** A tool paper that a reviewer in regulatory
toxicology will accept needs six things, and the project currently has one and a half of them.

| # | Component | State today |
|---|---|---|
| 1 | The method: pipeline, prompts, rubric provenance, the grounding invariant, the roll-up and its status as a non-Handbook convenience | **largely written**, distributed across the Docs page, `DECISIONS.md` and the code comments; needs assembling, and needs H-19 and P-21 fixed first because the current text misattributes the rubric and misnames the provider |
| 2 | Reproducibility: the fingerprint, what is and is not deterministic, and a measured run-to-run stability figure per axis with N, model ids and date | **half present**: the 20-run figure exists and is honestly reported, but it covers 4 relationships, measures the whole pipeline and not frozen evidence, and has no harness, so it cannot be refreshed. R-20 and R-40 |
| 3 | Grounding integrity: the rate at which proposed statements pass span verification, the re-anchoring rate, and a hand-audited sample of quotes against their sources | **partial**: `grounding_acceptance_rate` and `statements_reanchored` are recorded per run; no hand audit exists |
| 4 | Agreement against a reference, blinded, with a pre-registered analysis plan | **absent and currently impossible**: the pipeline reads the reference's own description and evidence-collection strategy (S-01), so an unblinded agreement figure measures contamination. S-01 then S-02 then S-03 |
| 5 | The reference's own ceiling: human-human agreement on the same subset | **absent**. S-04 |
| 6 | Negative controls: implausible key event pairs, pre-registered to yield Not Specified or Low | **absent**. S-05 |

**The order in which the evidence has to be generated.** This is a dependency chain, not a
preference.

1. **G1 and G2 first.** The tree is landed and the inputs are pinned (R-01, R-02, R-05, R-06,
   R-07), plus TX-10 and TX-11 so that the suite runs for anyone. Nothing measured over a drifting
   corpus from an untracked tree is reportable.
2. **Fix the claim surface** (H-19, TX-06, P-21, TX-07, TX-08, TX-09, TX-15). A paper whose methods
   section is assembled from documents that misattribute the rubric and misname the provider will
   be caught in review, and the fix is days, not weeks.
3. **Fix the retrieval ordering** (TX-18). Everything downstream measures the corpus if this is not
   settled first.
4. **Build the frozen-evidence replay harness** (R-40, subsuming R-20 and sharing the bucket split
   with R-32). This is the single highest-leverage engineering item in the publication path:
   components 2 and 3 both fall out of it, and S-07's own one-call comparison and LA-05's framing
   A/B cannot be run without it.
5. **Measure stability and grounding integrity** over that harness, per axis, with N, model ids and
   date. At this point the project can honestly publish components 1, 2 and 3 as a **methods and
   engineering paper** with no agreement claim.
6. **Blind the benchmark** (S-01), define the endorsed reference mechanically (S-02), and
   pre-register the agreement design (S-03) including the sample size. S-03's own Monte Carlo puts
   roughly 100 KERs per axis on the requirement for an informative interval; that is the number to
   plan around, and the provisional nature of that estimate is flagged in the item itself.
7. **Run the benchmark and the negative controls** (S-03, S-05), and measure the human ceiling
   (S-04) on the same subset. Only now does a **validation paper** exist.
8. **Only then approach endorsement.** Nothing Ponder produces enters the OECD pipeline except
   through an author submitting an assessment, and the realistic first step is not endorsement of
   the tool but a small number of **author-adjudicated KER assessments submitted to the AOP-Wiki in
   the normal way**, with the tool's role disclosed. That is both the honest route and the one that
   generates the strongest evidence for the paper.

**What the project can honestly say in the meantime.** All of the following are supportable today:

- that Ponder drafts the sixteen topics of a KER page with every statement anchored to a verified
  verbatim span, and that the span invariant is enforced server-side with an unverifiable statement
  dropped and not shown;
- that every numeric value on a study record carries its own verified span, with zero violations
  across the 101 study records of the largest stored assessment;
- that the rubric reproduces the Handbook Annex 1 and Annex 2 descriptors verbatim, once H-19 is
  fixed;
- that the roll-up is a Ponder convenience and not a Handbook element, and that the Handbook's own
  result is the three axis calls reported separately;
- that run-to-run variation has been measured once, over 20 runs of 4 relationships by 5
  replicates, with the design stated;
- that the ratings have **never** been benchmarked against a reference set, and that no agreement
  figure exists;
- that the evidence base is a small, date-windowed, cap-bounded subset of the Open Access
  literature, with the ratio to the identified pool stated per run once TX-18's disclosure lands.

**Option for the first publication.** Three are available.

| Option | What it costs | What it gives up | Depends on |
|---|---|---|---|
| **A. A tool and methods paper now**, with no agreement claim, published in a methods or software venue | steps 1 to 3 above, roughly 4 to 6 weeks | the reviewer who wants performance numbers will ask for them; the paper carries a "no validation yet" limitation | steps 1 to 3 |
| **B. Wait for the full validation paper** | steps 1 to 7, realistically 6 to 12 months, and the 100-KER benchmark is the long pole | visibility and the chance to collect community feedback while the benchmark is built | all of S |
| **C. A. now and B. later as a companion**, with the methods paper explicitly stating the validation plan and its pre-registered criteria | A. plus the pre-registration writing | nothing substantive; it commits the project publicly to a criterion it might not meet | steps 1 to 3 plus S-03's plan |

**Recommended: C.** Publishing the method with an explicit, pre-registered validation plan is both
the honest position and the strongest one: it establishes priority, it puts the limitation in the
project's own words and not a reviewer's, and the pre-registration is the single thing that
makes the later agreement figure credible, whichever way it comes out. B risks the project being
unpublishable for a year while the benchmark is assembled, and A alone leaves the validation plan
unstated, which is the part a regulatory-toxicology reviewer will press hardest on.

---

## 11. The limits of this verification

- **No pipeline was run.** Every statement about what an assessment contains comes from two stored
  records, both produced on 2026-10-24 and 2026-10-26 by code five weeks older than the working
  tree. The November and December work (`domain_scope`, the concordance re-read,
  `handbook_empirical_counts`) is present in the code and absent from every stored output.
  **All counts in §4 are provisional with respect to the current pipeline.** The only way to
  settle them is one fresh run per test KER.
- **The study-record and concordance coverage figures are from n = 2 assessments** (11 and 101
  study records). They are the only two on disk at that depth. They are indicative, not a rate.
- **The suite result carries two declared adjustments**: a one-line Python 3.11 compatibility patch
  applied to a workspace copy, and import shims for `anthropic` and `sentence_transformers`. 15 of
  the 68 errors and 1 of the 2 failures are attributable to the audit environment and are named in
  §1.1. The 54 remaining are on the tree.
- **The frontend was not built, typechecked or tested.** `npm` was not exercised. Every frontend
  claim in this report rests on reading the source.
- **`ponder_methodology_bundle.md` was read only at its head** (first 40 lines and a targeted grep
  over 266 KB). The conclusion that it is a frozen snapshot rests on its header, its stated
  generation date, and the 422-against-1,635-line discrepancy in the one file checked.
- **The Console, the XML export, the AOP-level layer and the prompt library beyond the regions
  cited were not assessed at this depth.** Other lanes hold them.
- **The recency skew of the corpus (TX-18) was measured, not diagnosed.** The cause is in the
  retrieval layer and was not traced further than observing that no `sort` parameter is passed at
  `epmc.py:381-386`.
- **`evidence_confidence` semantics.** This lane reports that the field is set on the record with
  value High while `n_accepted` is 0, and that it is not rendered by the backend renderers. Whether
  the field should be removed or clamped is a decision for the owner; D-06's withdrawal of the band
  is noted but was not read in full.
- **No AOP-Wiki or Europe PMC call was made**, so the authored applicability values used in §4.2
  are those stored in the record, not those live on AOP-Wiki today.
