# Ponder: the decisions only you can take

Assembled 2026-12-11. 24 decisions, drawn out of the 91 in
`dev_decisions_all_open_2026-12-11.md`, on the test that no specialist should settle them on your
behalf. Each is reproduced in the words of the lane that raised it, with its options and its
recommendation where one was offered.

**Licensing is not in this document.** Everything stays all rights reserved until you decide
otherwise: no `LICENSE` file, no licence identifier anywhere, `NOASSERTION` on the image label, the
registry private, and the test instance reachable only by you. The 37 licensing and data-protection
items wait in `licensing_decisions_2026-12-10.md` for your meetings, and nothing in Phases 0 to 7
is blocked on them.

## Why these and not the rest

The other 67 are decided by the code: a version pin, which of two files survives, where a module
lives, which identifier scheme is canonical. Each already carries a recommendation from the lane
that hit it, and a merge lane could take them and show you a reconciled tree with one measured suite
figure as evidence. These 24 are different. They spend money, set what a user may see,
change what a number means, or decide what Ponder says about itself.

## The list

| Group | ID | In one line |
|---|---|---|
| Security | `OD-P2-01` | Security posture of every development install |
| Security | `OD-P2-04` | What an unapproved account may see |
| Privacy | `OD-P2-05` | A privacy exposure in the shared bank |
| Privacy | `OD-P2-06` | Whether an administrator may read another user's run |
| Privacy | `OD-P2-07` | What the bank shows about the people who validated |
| Privacy | `OD7G-05` | Whether AOP-Wiki data is committed to the repository |
| Cost | `BS-03` | Triple the rating cost for a three-axis vote |
| Cost | `OD7E-06` | Whether the PDF engine goes in the image now |
| Cost | `R-02` | The size, and therefore the cost, of the measurement campaign |
| Method | `BS-01` | What a published confidence level means |
| Method | `BS-02` | The parse-failure ceiling |
| Method | `BS-04` | Whether the floor binds the baseline arm |
| Method | `D7C-07` | How strict the lint is before a sign-off is blocked |
| Method | `OD-57` | How far to take study-quality appraisal |
| Method | `OD7G-06` | Whether an obsolete-term re-annotation can ever be automatic |
| Method | `R-03` | A mislabelled run in the record directory |
| Claims | `7A-02` | What the tour step tells a visitor |
| Claims | `7A-03` | What the application claims about itself |
| Claims | `BS-06` | What export fitness claims |
| Claims | `D-1` | What Ponder says about AOP-Wiki pages |
| Claims | `D-2` | How many providers the documents may name |
| Claims | `D-8` | A promise the interface makes about infrastructure |
| Claims | `D7B-11` | What the concordance table does with disagreement |
| Claims | `R-01` | Where the agreement qualifier is published |

## How to answer

By identifier, in any form. For example: `OD-P2-01: a   BS-03: b   D-2: a`.

Where a decision has a second half stated in its text, answer both. `OD-57` is the clearest case:
how far to take the appraisal, and separately whether any appraisal may ever reach a rating prompt.

---

# 1. Security posture

Who can reach what, and what happens when a key is absent. Getting these wrong is not recoverable by a later patch, because the exposure has already happened.

## OD-P2-01 · Security posture of every development install

*Raised by the Phase 2 lane.*

**OD-P2-01. A development installation with no `PONDER_KEK`.**
Production refuses to start without one. Development has to do something.
- **(a) Create one at `~/.config/ponder/kek`, mode 0600, and warn. (Recommended)**
  Technical: a fresh checkout runs; the key is outside the data directory by
  construction; the warning names the file.
  Plain: Ponder works out of the box and tells you there is a file to keep.
- (b) Require `PONDER_KEK` always, in every environment.
  Technical: no implicit key anywhere; `start.sh` and the README must set it.
  Plain: one more thing to configure before anything runs.
- (c) Keep falling back to the legacy `data/secret.key` when it exists.
  Technical: an upgrading installation opens with no action; the key stays in
  the directory it protects.
  Plain: nothing breaks on upgrade, and the weakness this task removed stays.
  (a) and (c) are both implemented; (c) only applies when that file is already
  there, and it warns.

## OD-P2-04 · What an unapproved account may see

*Raised by the Phase 2 lane.*

**OD-P2-04. `signed_in` now admits an unapproved account, on four routes.**
- **(a) `/auth/me`, `/auth/pending-status`, `/auth/logout`, `/auth/password`. (Recommended)**
  Technical: a pending account can see its status and replace a password an
  administrator set for it.
  Plain: somebody waiting for approval can see that they are waiting.
- (b) Drop `/auth/password` from the list.
  Technical: a pending account cannot change the password it was given.
  Plain: an invited user has to wait for approval before securing their account.

---

# 2. Privacy and what users see about each other

Ponder holds named people's work and their validations. These decide what one user learns about another.

## OD-P2-05 · A privacy exposure in the shared bank

*Raised by the Phase 2 lane.*

**OD-P2-05. Whether `GET /statements` ships before NF-12.**
A custom relationship identifier is built from its key event titles.
- **(a) Ship NP-07 now, with the identifier and both titles withheld for custom
  relationships. (Recommended)**
  Technical: fails closed; a non-member sees the quote, the paper and the
  validation record and no relationship terms; one function becomes `True`
  when NF-12 lands.
  Plain: the evidence is shared and the private names are not, at the cost of a
  reader not knowing which relationship a shared statement came from.
- (b) Hold NP-07 until NF-12.
  Technical: the bank stays project-scoped, which is the behaviour the owner's
  decision reverses.
  Plain: everyone keeps re-reading the same papers until the identifier work is
  done.
- (c) Ship with the identifier included.
  Technical: the titles leak through the id.
  Plain: not recommended under any framing.

## OD-P2-06 · Whether an administrator may read another user's run

*Raised by the Phase 2 lane.*

**OD-P2-06. Should an administrator be able to read another user's job record?**
The projection holds no credential either way; the progress log can hold
substantive text.
- **(a) Yes, as now. (Recommended)**
  Technical: consistent with every other surface, where an admin passes.
  Plain: the administrator can see why somebody's run failed.
- (b) No, owner only.
  Technical: one more branch; an administrator debugging a failed run cannot.
  Plain: nobody reads anybody else's progress, including to help.

## OD-P2-07 · What the bank shows about the people who validated

*Raised by the Phase 2 lane.*

**OD-P2-07. Validator attribution in the shared bank projection.**

## OD7G-05 · Whether AOP-Wiki data is committed to the repository

*Raised by the 7F, 7G and 7H lane.*

###### OD7G-05. Whether `aop_ke_ec.tsv` is committed

**A. Commit it** (3,379 rows, 899 key events), so NO-03's census tests and
NO-04's dedup report run on a clean checkout.
**B. Leave it out** and keep both skipped.
*Technical:* two Phase 5 tests already skip without it, and NO-04 has no real
data to run on at all; the file is a derivative of AOP-Wiki content and carries
the BY-SA obligations NF-08 implements.
*Plain:* without the file, "how many key events are duplicates" cannot be
answered by anyone who clones the repository.
**Recommendation: A**, with the attribution block NF-08 generates committed
beside it. Phase 5 raised this and it is still open.

---

# 3. Money

Each of these spends your budget or your image size. No specialist should commit either on your behalf.

## BS-03 · Triple the rating cost for a three-axis vote

*Raised by the Phase 6 lane.*

###### BS-03 · Pay for a k = 3 vote on all three axes (NL-60)

**A (recommended): yes, k = 3 on all three.** Rating calls go from 5 to 9 per KER, about +3 per
cent on a default-caps run of 117 calls. It is the only mechanism in the code that measures
rating variance with the evidence set fixed, and without it NL-62 is not identified.

**B: k = 3 on biological plausibility and empirical support, k = 1 on quantitative
understanding.** Saves about 1 per cent. Gives up the only instrument that could tell a stable
quantitative-understanding axis from one that returns Low for every input — which is the open
question about that axis.

**C: keep k = 3 on biological plausibility only.** No added cost, and NL-62 stays unidentified
for two of three axes.

**Recommendation: A.** The cost is a rounding error against the paper-proportional extraction
pass, and B gives up precisely the measurement that is missing.

## OD7E-06 · Whether the PDF engine goes in the image now

*Raised by the 7D and 7E lane.*

##### OD7E-06. Whether the server-side PDF engine goes in the image now

## R-02 · The size, and therefore the cost, of the measurement campaign

*Raised by the Carried forward from earlier rounds lane.*

#### R-02 · The size of the measurement fixture

- **(a) K = 20 KERs, n = 5 replicates, as NL-64 specifies. Recommended.** *Technical:* 100 runs per
  arm, half-width about 0.10, detects a shift of about 0.15 and not 0.05. *Plain:* enough to catch a
  big change in reliability, not enough to catch a small one.
- (b) K = 15, the floor. *Technical:* cheaper; the interval widens and the detectable shift grows.
  *Plain:* a quicker answer you can rely on less.
- (c) More than 20 KERs. *Technical:* the cost scales with K, and K drives the precision far more
  than n does. *Plain:* the only honest way to detect a small change, and it costs proportionally.

---

# 4. Scientific method

These change what a rating, a threshold or an appraisal means. They are the substance of the tool rather than its plumbing.

## BS-01 · What a published confidence level means

*Raised by the Phase 6 lane.*

###### BS-01 · The absolute reproducibility floor (C1)

The reproducibility lane proposed a lower 95% bound of 0.80 per axis on replicate concordance.
That is a judgement about what a published confidence level means, not a statistic, so it is the
owner's.

| | Floor | Technical consequence | Plain-language consequence |
|---|---|---|---|
| **A (recommended)** | **0.80** | At K = 20, n = 5 the interval half-width is about 0.10, so a point estimate of about 0.90 is needed to clear a lower bound of 0.80. On the archived set biological plausibility sat at 0.75 and empirical support at 0.80, so the current pipeline would probably fail this on at least one axis. | Two runs of the same relationship disagree at most about once in five. A level that changes more often than that cannot be read without its agreement qualifier. |
| B | 0.70 | Clearable with a point estimate of about 0.80, which is roughly where the archived empirical-support axis already sat. | Nearly one disagreement in three is tolerated. The published level becomes a summary of a distribution, and the interface has to say so everywhere. |
| C | 0.90 | Needs a point estimate of about 0.97 at this design, or a larger K. Realistically reachable only by raising k and publishing the vote median rather than a single call. | A published level is close to a fact about the tool. Expensive, and it forces the vote to become the product rather than a diagnostic. |
| D | No absolute floor, C2 only | Two equally unreproducible arms can both pass, which is the defect in OD-53 that C1 exists to close. | A replacement can be accepted for matching a bad baseline. |

**Recommendation: A, 0.80**, and expect the current pipeline to fail it on at least one axis. A
floor the incumbent already clears is not a floor; it is a description. Failing C1 is
informative — it says the agreement qualifier must be published beside every level, which NL-60
now makes possible.

## BS-02 · The parse-failure ceiling

*Raised by the Phase 6 lane.*

###### BS-02 · C4's parse-failure ceiling, and whether it is pooled

**A (recommended): pool over the three axes, keep 1% and a 3% upper bound.** 300 observations;
zero to three failures pass, four fail. Technically coherent: one call path, one parser, one
failure mode. Plainly: at most about one unreadable reply in a hundred, across the whole
campaign.

**B: keep it per axis and raise the upper bound to 4%.** 100 observations per axis; only zero
failures pass. Technically this is a zero-tolerance rule wearing a 1% label. Plainly: one
unreadable reply anywhere on an axis fails the arm.

**C: keep it per axis at 3% and raise n to 8 per KER.** Costs 60 per cent more than the committed
design for a criterion that is not the binding one. Plainly: pay a lot to measure the rarest
failure precisely.

**Recommendation: A.** B is defensible as a policy but it should be stated as "zero parse
failures permitted", not as 1%.

## BS-04 · Whether the floor binds the baseline arm

*Raised by the Phase 6 lane.*

###### BS-04 · Does C1 bind the baseline arm?

**A (recommended): yes.** Implemented that way. Technically: the first arm can fail its own gate,
and a campaign can end with "nothing is acceptable yet". Plainly: the standard is set by what a
published number has to mean, not by whatever the first thing measured happened to do.

**B: no, C1 binds replacements only.** Technically: the incumbent is grandfathered and C2 then
measures everything against it. Plainly: the current tool defines "good enough" by existing,
which is the OD-53 defect in a different place.

**Recommendation: A.**

## D7C-07 · How strict the lint is before a sign-off is blocked

*Raised by the 7B and 7C lane.*

###### D7C-07 · How strict NH-04's lint should be

Five regular expressions over prose. On the fixtures they fire where they
should, but the word lists have not been validated against real KE descriptions.

* **(a) Flag-and-answer, blocking sign-off only** (what this lane built).
  *Technical:* a flag never blocks a save. *Plain:* authors can work, and the
  record cannot be signed off with an unanswered flag.
* **(b) Block the save as well.** *Technical:* `build_ke_payload` raises.
  *Plain:* nobody can store a description that mentions another event, including
  the cases where mentioning one is correct.
* **(c) Advisory only.** *Technical:* drop `assert_sign_off_allowed`. *Plain:*
  the lint becomes decoration.

**Recommendation: (a)**, with a review of the word lists against twenty real
descriptions before release.

## OD-57 · How far to take study-quality appraisal

*Raised by the Carried forward from earlier rounds lane.*

#### OD-57 · How far to take study-quality appraisal

Raised by the toxicologist lane, which recommends adopting no instrument as a score.

- **(a) Remove the constant tier and declare that no appraisal was performed (NH-27, NH-28).
  Recommended.** *Technical:* the export stops carrying `tier="3"`; the evidence-collection narrative
  names the instruments considered and why none applies. *Plain:* Ponder stops implying a quality
  grade it never computed, and says so in the open.
- (b) Also build the computed per-paper evidence reporting record (NH-29). *Technical:* eleven items
  per paper from fields already extracted, no roll-up, no LLM call. *Plain:* a reader sees what each
  paper did and did not report, without a score pretending to summarise it.
- (c) Adopt a published instrument as a score. *Technical:* SciRAP is the only candidate that fits,
  and it refuses an aggregate; Klimisch and ToxRTool would return a near-constant on this corpus.
  *Plain:* a number that looks authoritative and would not be.

A second half of the same question: **may any appraisal ever reach a rating prompt?** The lane's
recommendation is no.

---

## With counsel and the Data Protection Officer

These are not engineering choices and no agent can settle them. They are listed so the register is
complete; the full text, with options and a plain-language note for each, is in
`docs/licensing_decisions_2026-12-10.md` and its PDF, which is the document built for your meetings.

| Group | Entries | What it covers |
|---|---|---|
| A | A1 to A5 | The code licence, the contribution position, the OCI label |
| B | B1 to B7 | Reproduced third-party content: the OECD Handbook wording, AOP-Wiki data, the XSD, Europe PMC spans, the embedding weights |
| C | C1 to C6 | Content Ponder produces: bank statements, validations, authored entities, forked entities, exports, model output |
| D | D1 to D5 | Dependencies, including the one package with no licence metadata and the proprietary CUDA packages |
| E | E1 to E6 | Personal data, for the DPO: accounts, ORCID iDs, audit trail, retention, the bank-sharing clause |
| F | F1 to F4 | The name, repository identity files, funder conditions, a citation and a persistent identifier |

Four decisions from the original plan sit with the same people: **OD-07** the code licence, **OD-24**
the operating entity, **OD-25** the licence for user contributions, **OD-31** registry visibility.

**The two heaviest**, in the lanes' own judgement: whether the OECD's terms permit the verbatim
Handbook rubric that Ponder holds in source, sends in prompts and prints in reports; and whether CC
BY-SA's share-alike reaches Ponder's curated rows, which decides whether CC BY 4.0 is even available
for user contributions.

## OD7G-06 · Whether an obsolete-term re-annotation can ever be automatic

*Raised by the 7F, 7G and 7H lane.*

###### OD7G-06. Whether an obsolete-term re-annotation can ever be automatic

**A. Never** (what is built): the report lists, a curator decides, and
`reannotate` refuses without a named curator and without a replacement.
**B. Automatic where the release names exactly one replacement**, with the
change recorded as a curation event attributed to the release.
*Technical:* B removes a queue that will grow with every ontology update; it
also rewrites an annotation a person made, which is the thing NM-02's design
note says Ponder does not do.
*Plain:* the ontology sometimes says "this term is now that one"; should Ponder
follow it on its own.
**Recommendation: A.** The queue is the cost of the annotations staying true to
what was asserted.

## R-03 · A mislabelled run in the record directory

*Raised by the Carried forward from earlier rounds lane.*

#### R-03 · Whether `KER302_r101` stays in `test_runs/` labelled as a replicate

It is not one: different prompt bundle, caps, appraiser model and fingerprint schema, 571 statements
against 147 to 158, and a retrieved corpus overlapping the others at Jaccard 0.26.

- **(a) Keep it, renamed so it is not read as a replicate. Recommended.** *Technical:* a filename and
  a note; no code change. *Plain:* the record survives and stops corrupting any count taken over the
  directory.
- (b) Delete it. *Technical:* removes the only run carrying a fixed-evidence k = 3 vote. *Plain:*
  tidier, and you lose the one example of the thing Phase 6 is about to measure.
- (c) Leave it exactly as it is. *Technical:* every future count over `test_runs/` must special-case
  it. *Plain:* the trap stays set for whoever looks next.

---

# 5. What Ponder claims

What the interface, the exports and the documents assert. The compliance layer turns an overstatement here into a third-party problem, not only an inaccuracy.

## 7A-02 · What the tour step tells a visitor

*Raised by the 7A lane.*

**7A-02. The "lift the gaps" tour step lifts the endorsed status segment.**
No status series is the donut green it tested for, so the step has always lifted every status
segment, endorsed included. NV-03 required me to preserve that exactly.
- **(a) Leave it and say so in the tour text. Recommended.** *Technical:* no code change; NV-03 stays
  met as written. *Plain:* the status panel lights up whole during that step, which reads as "this is
  the panel about status" instead of "this is the work still missing".
- (b) Mark WPHA/WNT Endorsed as the done series for the status panel. *Technical:* one entry in the
  done test; **NV-03's acceptance clause then fails by construction**, since the lifted set changes.
  *Plain:* the step dims endorsed AOPs with the rest of the completed work, which is what the step
  seems to mean.

*My recommendation: (b) is probably what was intended, and it needs you to reopen NV-03's wording
first, because I cannot both change the set and keep it unchanged.*

## 7A-03 · What the application claims about itself

*Raised by the 7A lane.*

**7A-03. UX-12's third clause and the three AOP surfaces.**
- **(a) Keep them `shell` with `contractVerified: false`, and reword the clause. Recommended.**
  *Technical:* what the diff does; the test asserts the two clauses that can be checked. *Plain:* the
  build-status card says three AOP screens exist but have never spoken to a server, which is true.
- (b) Set them `built` now. *Technical:* satisfies the clause; rests on P-26, which nobody has run.
  *Plain:* the card claims a check that has not happened.
- (c) Render `UnderConstruction` over them. *Technical:* satisfies the clause; hides three working
  screens covered by 55 passing tests. *Plain:* the application tells the reader that a screen they
  can use is not built.

*The same question decides `keReconciliation`, which I also left as it was.*

## BS-06 · What export fitness claims

*Raised by the Phase 6 lane.*

###### BS-06 · `may_export_aopwiki` changes meaning

**A (recommended): change it, as implemented.** `GET /evaluation/{id}/completeness` now returns
the export-fitness verdict in `may_export_aopwiki`, with `partial` beside it unchanged and a new
`export_fitness` object. Technically: a client that reads that boolean as "the run read what it
was asked to read" is now reading something else. Plainly: the field means "may this be
exported", which is what its name says and what it was being used for.

**B: keep `may_export_aopwiki = not partial` and add `may_export_fitness` beside it.** No client
breaks; two booleans with similar names, one of which no longer gates anything.

**C: rename to `retrieval_complete` and add `may_export_aopwiki` as the gate.** Honest about
both; breaks the same clients as A and costs a frontend change.

**Recommendation: A**, with C as the better answer if the frontend lane has capacity. B leaves a
misleading name in the API.

## D-1 · What Ponder says about AOP-Wiki pages

*Raised by the Phase 4 lane.*

**D-1. The scope of NA-26's retired phrase "AOP-Wiki page".**
  a. **Sense-based, as implemented (recommended).** Retire the claim senses; keep the twelve honest
     "has no AOP-Wiki page" statements. *Technical:* the guard test lists phrases, not the bare
     string. *Plain:* the interface still tells you when something you authored does not exist on
     the wiki, which is the sentence that stops a dead link being drawn.
  b. **Literal.** Remove the string in every sense and find new words for the absence.
     *Technical:* twelve more sites and a new vocabulary for "this entity is not on AOP-Wiki".
     *Plain:* a week of rewording to delete true sentences.

## D-2 · How many providers the documents may name

*Raised by the Phase 4 lane.*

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

## D-8 · A promise the interface makes about infrastructure

*Raised by the Phase 4 lane.*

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

## D7B-11 · What the concordance table does with disagreement

*Raised by the 7B and 7C lane.*

###### D7B-11 · What Table 6 does with two records that disagree

* **(a) Show both values** (what this lane built). *Technical:* the cell carries
  `value` and `also`. *Plain:* the reader sees the disagreement and judges it.
* **(b) Show the first and flag the cell.** *Technical:* one value per cell.
  *Plain:* tidier table, a hidden disagreement.
* **(c) Refuse to build the row.** *Technical:* the row is dropped with a
  reason. *Plain:* a concordance table that goes blank where the evidence is
  most interesting.

**Recommendation: (a).**

---

---

## 7D and 7E · page completion and export

*7 decisions · aop-wiki-specialist*

## R-01 · Where the agreement qualifier is published

*Raised by the Carried forward from earlier rounds lane.*

#### R-01 · Where the agreement qualifier is published

The reproducibility lane stores an agreement figure per axis. Two of its five open judgements are
now answered inside Phase 6 (the floor is `BS-01`, the three-axis vote is `BS-03`). This one is not.

- **(a) Publish the qualifier on every rated axis, always. Recommended.** *Technical:* one field per
  axis in the record, the API payload and the report. *Plain:* every rating says how steady it was,
  so a reader is never left guessing which numbers to trust.
- (b) Publish it only when the anchoring axis splits. *Technical:* a conditional in the renderer.
  *Plain:* less noise on a page, and the reader cannot tell a quiet rating from an unmeasured one.
