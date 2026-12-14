# Phase 6, "Then measure": biostatistician report

Ponder at `c74c6b7` plus the two approved Phase 1 patches, extracted into a private
working copy. Nothing was written to `/home/ladeira/ponder_dev/ponder`. Every diff below
is labelled **Proposed fixes, not applied**; the owner applies them.

Second reader for this lane: `computational-scientist`.

## Declarations, before any number is used

1. **No campaign was run and no rating was produced.** `.env` is masked, so no provider key
   exists. Nothing in this report is a measurement of any model's behaviour. What was built is
   the instrument; what the owner must authorise before it produces a number is in
   "The campaign the owner has to authorise" below.
2. **No live LLM call, no ORCID call, no network call of any kind** was made.
3. **The reference-consistency figures ARE measured**, from the pinned AOP-Wiki snapshot
   release `2026-10-01`, sha256 `68d69ec06e92b3ca86f5107caed32a318544b4f272de6b9d7a757afaa39a313e`,
   51,986,317 bytes, read read-only from the owner's `data/` directory and symlinked into the
   working copy. That file is gitignored and is NOT in the repository; the ST-03 test skips when
   it is absent.
4. **Subsampling: none.** All 21 archived run records, all 599 AOPs and all 2,381 key event
   relationships in the snapshot were read in full.
5. **Substitution: one.** The four frozen-evidence fixtures were minted from the owner's
   `test_runs/` records, which carry `git_commit = ba415d1` with `git_dirty = true`, not from
   `c74c6b7`. They are fixtures for an instrument, not a measurement of the audited commit, and
   `tests/eval` asserts only properties that do not depend on which commit produced them.
6. **Arm B in the committed replies file is synthetic.** It is a constructed, perfectly
   reproducible arm that exists to exercise the harness. The A-versus-B delta in any
   `eval_report.json` produced from it is an instrument check and is not a finding about a model.
7. **Scope reached in full: LLM-07, TX-03, ST-02, ST-03, NL-60, NL-61, NL-63, NL-64.**
   **NL-62 is partially reached**: the design, the driver, the recorded-replay path and the
   analysis code are built and tested against synthetic data with a known answer; the campaign
   that would fill in the three variance components was not run, and cannot be without a key.

---

## Verdict, four lines

**Passed its acceptance test.** TX-03 (403 on an unvalidated AOP-Wiki page export, reason named,
`export_fitness` carrying the read-to-identified ratio from `prisma_counts`, page block rendered
whether or not the export proceeds); ST-02 (`benchmark_agreement.py --field evidence` refuses a
table with a repeated KER and no cluster adjustment, a synthetic table reproduces a hand-computed
weighted kappa, a table containing `Not Specified` yields an identical kappa to the same table
with those rows removed, and the analysis plan is committed); ST-03 (`make reference-consistency`
regenerates `reference_consistency.json` byte for byte from the pinned snapshot, both readings
carried, and the measured ceiling quoted in the ST-02 plan); LLM-07 (`make eval-offline` writes
`eval_report.json` over four stored KER fixtures carrying both arm ids, N, k, per-axis agreement
and the per-axis deltas, with the deterministic-invariance result first); NL-60 (every rated axis
now carries a vote block, with its cost and latency recorded); NL-61 (a reply that does not parse
is retried, then recorded as `unparseable` in the failure ledger and excluded from agreement);
NL-63 (a replay with a fixed admitted set gives an identical selected set, asserted in a test
that first failed); NL-64 (the threshold file carries the estimand, the design, four criteria and
a stopping rule, with every baseline number as a named blank, and `check_thresholds.py` returns
pass or fail per criterion and fails closed on thin slices). Suite after the work:
**983 passed, 21 skipped, 0 failed**, against a baseline of 899 passed and 21 skipped.

**Failed its acceptance test.** Nothing in this lane failed. Two defects found in existing code
and fixed here, both with a test that fails before the fix: `statement_selection._sort_key` read
`span.start`, a field `PassageSpan` does not have (it is `char_start`), so the documented
third sort key was the constant 0 and a saturated bucket kept a uuid-ordered subset of each
paragraph rather than the earliest spans — and 51 of 120 buckets saturated in the 20-run study;
and criterion C4 as the reproducibility lane wrote it is **unattainable at its own committed
design**, because 100 observations per axis with zero failures still bound at 0.036 against a
stated 0.03 ceiling.

**Not exercised.** Any number about a model. NL-62's three variance components, which need a
campaign. The live rating path of the eval harness, which is wired to refuse rather than to
degrade to a stub. The discrimination check on quantitative understanding, which needs a
fixture on which the axis can return something other than Low. Judge-based tasks 6 and 7 of the
tier-1 design, which need the two-human labelling the audit specifies.

**What the owner must decide.** Eight items in "Decisions for the owner", BS-01 to BS-08. The
ones that block: BS-01, the absolute reproducibility floor, which is a judgement about what a
published confidence level means and not a statistic; BS-03, whether to pay for a k = 3 vote on
all three axes; and BS-06, that `may_export_aopwiki` changes meaning in the API.

---

## What I RAN, and what I READ

**RAN.**

- Extracted the bundle, applied both Phase 1 patches, confirmed the baseline of 899 passed and
  21 skipped is the tree I started from.
- The full suite four times. Every new test module individually, each first in its failing state
  where the defect it pins was live.
- `scripts/reference_consistency.py` against the 52 MB pinned snapshot, twice, plus `--check`:
  340 endorsed `(AOP, KER)` gradings over 259 distinct KERs, 52 KERs graded by more than one
  endorsed AOP for `evidence` (113 pairwise gradings) and 42 for
  `quantitative-understanding-value` (99 pairwise gradings).
- `scripts/eval_harness.py` end to end over four minted fixtures at k = 5, writing
  `eval_report.json`.
- `scripts/rating_campaign.py` in both its cost-only and its recorded-replay modes, and
  `scripts/check_thresholds.py` against both an undersized campaign and a sized synthetic one.
- `scripts/mint_eval_fixture.py` over four archived records, with its own cross-check that the
  fixture's arithmetic equals `statement_selection.select_for_rating`.
- The C4 attainability arithmetic: exact Clopper-Pearson upper bounds at n = 100, 150, 200, 300.
- The campaign cost arithmetic from the 2026-12-02 cost envelope and the 21 archived summaries.

**READ, not run.**

- `docs/audit/2026-12-02/`: the LLM lane §8.1 (the harness design), the statistics lane §8
  (ST-01 to ST-10), the research-usage lane §8 (TX-03), and the checklist's Phase 6 block.
- `docs/audit/2026-12-09/PONDER_REVISED_PLAN_2026-12-09.md`: Phase 6, NL-37, NL-38, NL-41, the
  OD table.
- The reproducibility lane's `rating_replicate_stability_2026-12-10.md` in full, and the Phase 5
  data-steward report's verdict, deviations and section index.
- `verdict_engine.py`, `rating_vote.py`, `statement_selection.py`, `failure_ledger.py`,
  `domain_scope.py`, `prisma.py`, `run_provenance.py`, `models/evaluation.py`, `api/app.py`,
  `api/policy.py`, `schema/aop-wiki.xsd`.
- `.claude/agents/team/science/biostatistician.md`, `.../computational-scientist.md`,
  `.claude/agent-team/WORKFLOW.md`.

---

## Assumptions about unmerged work

Phases 2 to 5 are not in my base. Where this lane needed them it wrote to a stated interface and
said so. Each assumption below is a thing the owner should check when the lanes merge.

1. **The Phase 5 report does not contain the frozen-corpus machinery.** My brief describes it as
   "migrations 7 to 13, the frozen-corpus machinery". The report contains migrations 7 to 13
   (entity ids, ontology, catalogue, `entity_xrefs`, polymorphic statements) and I found no
   frozen-corpus, replay, `corpus_digest` or JATS-cache work anywhere in its 7,209 lines. I have
   therefore treated **NL-37 as unbuilt**, and the frozen-evidence fixture here is my own: a
   stored record trimmed to the replay essentials, with the `corpus_digest` field read from the
   record if present and a note recorded when it is absent (the archived records carry none).
   If NL-37 lands with its own fixture format, `backend/eval/frozen.py` should be rewritten
   against it and `FrozenFixture` deleted.
2. **NL-41's 20-KER fixture does not exist yet.** The threshold file commits K = 20 and the
   campaign driver refuses to run below it without `--allow-undersized`. The four fixtures I
   minted are the three the plan names (KER302, KER972, KER3356) plus KER31, and they are a
   development set, not the NL-41 sample. The sampling frame is NL-41's to state.
3. **NL-38's threshold file does not exist yet**, so `docs/benchmark/rating_thresholds.json` is a
   new file rather than an addition to one. When NL-38 lands, its file should absorb this one or
   this one should be referenced from it; two threshold files would be worse than either.
4. **LLM-08 is assumed NOT done.** The harness's refusal to compare two arms with an equal
   `prompt_bundle_sha` and differing `prompt_hashes` exists precisely because the bundle hash can
   miss five of six system instructions. When LLM-08 lands the refusal stays: it costs nothing
   and it is the check that catches a regression in the hash.
5. **NL-32 (a deterministic resolved query) is assumed not done.** The design holds the query
   fixed by freezing the corpus instead, which is weaker: it makes retrieval constant without
   making it reproducible. The threshold file names the resolved query among the held-fixed
   quantities so the campaign fails loudly if it moves.
6. **NL-24 (the failure ledger's discriminator field) is assumed not done.** NL-61 writes
   `kind="unparseable_rating"` into the existing ledger, whose `kind` is a free string with a
   documented closed vocabulary. If NL-24 makes the vocabulary an enum, that value must be added
   to it or this call will start raising.
7. **The Phase 3 lane owns `backend/models/**` and the Phase 5 lane has pending edits to
   `api/app.py`.** My TX-03 change touches `app.py` and `api/policy.py`, neither of which is this
   lane's file. Both are quoted as diffs and are a block for whoever owns them.
8. **OD-01's status-bar recolouring and NV-07's cancellation** do not interact with anything
   here; no interface work was done in this lane.

---

## The campaign the owner has to authorise

`make campaign-cost` prints this before anything runs. The figures are PROVISIONAL: the call
count comes from the 2026-12-02 cost envelope at default caps, and the per-call token means come
from one 2.5-minute ledger window on one model family (26,376 input and 3,242 output tokens,
n = 59 reconciled). The wall time is measured, from the 21 archived run summaries: mean 931 s,
median 770 s, range 620 s to 4,014 s per run.

| | runs | calls | input tokens | output tokens | serial wall time |
|---|---|---|---|---|---|
| **Baseline arm, full pipeline (NL-62), K = 20 x n = 5** | 100 | 11,700 | ~310 M | ~38 M | ~26 h |
| A replacement arm, same design | 100 | 11,700 | ~310 M | ~38 M | ~26 h |
| Frozen-evidence replay only (LLM-07 tier 1), same K and n | 100 | 900 | ~24 M | ~2.9 M | — |

Three things the owner should weigh before authorising.

**The full-pipeline campaign is 13 times the calls of the replay campaign and answers a different
question.** The replay campaign measures the rating layer with the evidence fixed. The full
campaign measures the whole instrument, which is what C1 and C2 are written about, and it is the
only one that can produce NL-62's decomposition.

**Two arms is twice that bill.** A non-inferiority test needs a baseline campaign that is
completed and locked before the replacement arm runs, so the committed design costs about 620 M
input tokens across both arms, not 310 M.

**Extending the vote to all three axes (NL-60) adds about 3 per cent**, not 200 per cent: the
rating calls go from 5 to 9 per KER against a default-caps run of about 117 calls. That is the
cheapest line in this table and it is the only one that buys the within-run term.

---

## Task by task

Each *Done when* is quoted from the backlog and answered with evidence. "RAN" means a command
in this working copy whose output I read.

### LLM-07 · P0 · L · Build the frozen-evidence evaluation harness

> *Done when:* `make eval ARM_A=<sha> ARM_B=<sha>` writes `eval_report.json` over at least three
> stored KER fixtures carrying both bundle shas, both model id sets, N, k, per-axis agreement and
> kappa, and the per-axis deltas between arms; CI runs the same harness against a provider stub on
> every push and fails when a deterministic quantity differs between arms.

**Met, with one substitution stated.** RAN: `make eval-offline ARM_A=… ARM_B=…` writes
`eval_report.json` over **four** minted fixtures (KER302, KER31, KER3356, KER972) at k = 5. The
report carries both arm ids and both triples `(prompt_bundle_sha, models, caps)`, `N_fixtures`,
`k`, per-axis blocks for both arms, the signed per-axis delta with a **paired** KER-cluster
bootstrap interval, the exact sign test, and the deterministic-invariance result as a pass/fail
list naming any quantity that moved.

The substitution: `make eval` is the live target and it **refuses to start** without a configured
provider key rather than falling back to a stub, so the acceptance was exercised through
`make eval-offline`, which is the same harness driven by recorded replies. A harness that
silently degrades from live to stub publishes a stub's agreement as a measurement, and I would
rather the target fail.

Three design decisions where I depart from §8.1 of the LLM lane, each because the quantity it
names cannot carry the weight:

1. **Kappa is computed and is not the headline.** §8.1 names Fleiss' kappa. Its chance term is
   the marginal distribution of the same observations; over 4 KERs it carries no sampling
   stability, and on a constant axis it is 0/0. The harness returns it as `None` with the reason
   where it is undefined, and reports **pairwise concordance with a KER-cluster bootstrap** as
   the quantity to read. On the archived arm, quantitative understanding returns
   `fleiss.value = null` with the note that every rating read the same level, and biological
   plausibility returns `null` too, because one replicate abstained and Fleiss' kappa is not
   defined when the number of rated ratings per item is unequal. Both are real cases, not corner
   ones.
2. **Maximum ordinal distance never travels alone.** It is reported with the abstention-flip
   count, because an axis reading Low, Low, Low, Low, Not Specified scores a perfect 0 while
   abstaining the whole indicator on that replicate (ST-10).
3. **Narrative/rating consistency is not computed.** §8.1's task 7 needs a calibrated judge, and
   a judge needs the two-human labelled set the audit specifies. Reporting a lexical proxy under
   that name would be worse than reporting nothing. It is listed as not exercised.

**CI.** `tests/eval/test_arm_invariance.py` is 9 tests that run offline in 2.3 s, and the `test`
target now runs `tests/unit tests/eval` so a push exercises them. One of them asserts that a
moved `selected_ids` is NAMED in the report rather than absorbed into a delta.

**Cross-check against an independent computation.** Arm A of the committed replies file replays
the levels the archived 2026-10-23 replicates published. The harness reports per-KER modal rates
of 0.6, 0.8, 1.0, 1.0 for biological plausibility and 0.8, 1.0, 0.8, 1.0 for empirical support,
pooled 0.85 and 0.90, mean pairwise concordance 0.75 and 0.80, and quantitative understanding
constant at 1.00. Those are the reproducibility lane's numbers to three decimal places, from an
implementation written without reference to theirs.

### TX-03 · P0 · M · The AOP-Wiki export gate measures retrieval failure, not evidence adequacy

> *Done when:* `tests/unit/test_export_fitness.py` asserts that a record with `n_accepted == 0`
> on any rated axis returns 403 from the AOP-Wiki page route with the reason named; that a record
> with zero in-domain study records exports with an explicit in-domain count of 0 rendered in the
> page block; and that `export_fitness` carries the read-to-identified ratio computed from
> `prisma_counts`.

**Met.** RAN: `tests/unit/test_export_fitness.py`, 13 tests, all passing. The record they are
written against is the real one: KER 31 v11 with 16,749 identified, 25 full texts read, 125
beyond the cap, 7 papers contributing, zero in-domain study records and zero human-validated
statements, with `partial = False`.

- the 403 names the reason and carries the whole `export_fitness` object and the page block in
  its detail;
- `/evaluation/{id}/aopwiki.zip` is gated on the same condition, which the audit did not name and
  which would otherwise be the way around the gate;
- a new read-only route `/evaluation/{id}/export-fitness` serves the four quantities whether or
  not an export would proceed, classified `export` in `ROUTE_POLICY`;
- `partial` is untouched and travels beside the verdict with a sentence saying what it measures;
- **no composite score**, and the absent field says in the payload why it is absent;
- every payload and the 403 body carry the sentence that this is a Ponder safety check and never
  an approval status, which is plan §3's requirement and the distinction the interface blurs.

One behaviour change the owner must sign off: `GET /evaluation/{id}/completeness` used to return
`may_export_aopwiki = not partial`. It now returns the export-fitness verdict, and `partial`
appears beside it unchanged. See BS-06.

### ST-02 · P0 · M · Rewrite S-03's unit, axis list and reference definition

> *Done when:* `scripts/benchmark_agreement.py --field evidence` refuses to run when two rows
> share a KER id and the variance is not cluster-adjusted; a synthetic table with a known weighted
> kappa reproduces the published value; a table containing `Not Specified` yields identical kappa
> to the same table with those rows removed; the committed analysis plan names the unit, the
> fields, n, the seed and the criterion, and predates the first run in git history.

**Met on the first three; the fourth is the owner's to complete.** RAN:
`tests/unit/test_benchmark_agreement.py`, 14 tests, all passing.

- the refusal fires with the repeated KER ids in the message and exit status 1;
- perfect agreement gives kappa 1.0, a constant column gives `None` rather than 1.0, and a
  hand-built table reproduces its hand-computed value;
- the `Not Specified` invariance holds by deleting the ITEM, not the grading: dropping only the
  abstaining row would leave its partner behind and move the marginal. The policy is a named
  constant with both branches documented, because the reference-consistency reading needs the
  other one (BS-05);
- the unit is `(AOP, KER, field)` with the KER as the cluster, enforced in the script; the
  compared fields are `evidence` and `quantitative-understanding-value`; the two prose axes are
  refused by name with the xsd line that makes them prose;
- `docs/benchmark/ANALYSIS_PLAN_ST02.md` names the unit, the fields, the universe (340 endorsed
  slots over 259 KERs, measured), the seed (20261210), B (2000) and the criterion with its
  marginal, signed and ceiling clauses. **It predates no run because no run has happened**; the
  owner commits it before the first one, which is what the clause is for.

The script also refuses to run at all when the analysis plan is absent, and fails the criterion
on a degenerate rater whatever the coefficient says. That second rule is ST-09's, implemented
here because a criterion without it passes a rater that answers Low for everything — which is
what Ponder did in 20 of 20 archived runs.

### ST-03 · P0 · S · Publish the reference's own internal consistency as the measured ceiling

> *Done when:* `make reference-consistency` regenerates the file from the pinned snapshot with
> identical values; the committed analysis plan (ST-02) quotes the figure and its CI; no agreement
> target in the repository exceeds the measured ceiling without a written justification.

**Met.** RAN: `make reference-consistency` then `make reference-consistency-check`, which
reproduces `docs/benchmark/reference_consistency.json` byte for byte and prints the snapshot
release and sha. Measured, from release `2026-10-01`:

| field | KERs graded >1x | pairwise gradings | raw agreement | Krippendorff ordinal alpha | linear-weighted kappa | KER-bootstrap 95% CI |
|---|---|---|---|---|---|---|
| `evidence` | 52 | 113 | 0.805 | 0.655 | 0.662 | 0.452 to 0.828 |
| `quantitative-understanding-value` | 42 | 99 | 0.818 | 0.753 | 0.728 | 0.493 to 0.884 |

**One discrepancy with the audit, stated.** The audit's ST-03 entry reports linear-weighted kappa
0.635 and 0.735; I get 0.662 and 0.728. The counts (52/113, 42/99), the raw agreements (0.805,
0.818) and both Krippendorff ordinal alphas (0.655, 0.753) reproduce exactly, so the data and the
subsetting are the same and the weighted-kappa definition differs. Mine is a Fleiss-type
generalised weighted kappa with the expected disagreement taken over the pooled marginal product;
I tried the finite-population variant (0.664, 0.731) and Krippendorff's alpha with the nominal
metric (0.632, 0.690) and neither is the audit's figure either. The definition is written out in
`backend/benchmark/agreement.py` and is regenerable; the audit's is not recoverable from the
text. **Quote the alpha, which transfers.**

Both readings are in the file and in the plan: shared authorship inflates the figure, legitimate
contextual difference deflates it, and the two cannot be separated in this snapshot. The file
carries the release, the sha256, the size, the bootstrap settings and the universe census.

The third clause — no agreement target in the repository exceeds the ceiling without a written
justification — is checkable now that the ceiling exists. C1's floor of 0.80 is a reproducibility
figure on a different estimand and is not comparable to it; the ST-02 criterion is the one the
clause binds, and the plan states it.

### NL-60 · P0 · S · A replicate agreement published for every rated axis

> *Done when:* every rated axis in a new record carries a vote block; an axis at or below 2/3
> agreement shows the qualifier in the report and the API; the added cost and latency per KER are
> recorded in the run summary.

**Met on the first and third; the second is partially met.** RAN:
`tests/unit/test_rating_vote_axes.py`, 13 tests, all passing.

- the gate at `verdict_engine.py` is now the presence of a client and `_RATING_VOTE_K > 1`, not
  the axis name, so all three axes are voted; `_BP_VOTE_K` survives as an alias so existing
  callers and tests keep resolving;
- the full vote block (`k`, `counted`, `levels`, `agreement`, `spread`, `model_abstentions`,
  `failures`, `low_agreement`, `summary`) already travelled on `TopicResult.extra["vote"]` and
  now does so for every axis, which is where the report and the API read it;
- cost and latency are recorded per axis as `rating_vote_calls_<axis>` and
  `rating_vote_ms_<axis>`, plus `rating_vote_calls_total`.

**One correction to the task as written.** It asks for the block to be stored in a way that put
nested dictionaries into `prisma_counts`, which is typed `dict[str, int]`; doing that breaks the
store on reload, and a test here pins that `prisma_counts` stays a ledger of integers. The
per-axis scalars go there; the block stays on the `TopicResult`.

**Partially met:** the qualifier is in the stored record and reaches the API through the existing
`extra` payload, and `low_agreement` is computed per axis. Whether the **interface** renders it
beside every level is a frontend question this lane did not touch, and the acceptance should be
read as open until the Phase 7 interface lane confirms it.

### NL-61 · P1 · S · An unparseable verdict reply is a failure, not a level

> *Done when:* a record distinguishes abstention from parse failure in a stored field; the
> parse-failure rate appears in the run summary; the rollup guardrails state which of the two they
> fired on.

**Met.** `abstention_kind` now takes four values rather than three: `None` for a rated axis,
`model_abstained` when the model answered `Not Specified` (a judgement the Handbook allows),
`unparseable` when the reply carried no readable rating (an instrument failure), and
`call_failed`. An unparseable reply is **retried once**, exactly as a vote member is, before it
is recorded; the retry is counted in `rating_parse_retries` and a surviving failure in
`rating_parse_failures` and in the failure ledger under `kind="unparseable_rating"`. The
agreement machinery excludes `call_failed` from every statistic, counts `unparseable` as its own
rate with an exact interval, and counts `model_abstained` in the abstention rate — which is the
distinction the 2026-10-23 records could not make, where 2 of 60 axis ratings were parse failures
carrying `empty_reason = null`.

The rollup guardrails are unchanged in behaviour and now say in the code why: an unassessable
mechanism is unassessable whichever path produced it, and a reader must still be able to tell
"no evidence was found" from "the call returned nothing readable".

### NL-62 · P1 · M · Variance decomposition of the rating

> *Done when:* the three components are reported per axis with 95% intervals, and the report
> states what share of between-run variance survives when the evidence set is held fixed.

**Not met. The instrument is built and tested; the campaign was not run and cannot be.**

`backend/eval/metrics.variance_components` reports, per axis, the within-run concordance over
vote members (rating-stage agreement with the evidence fixed), the between-run concordance over
runs within a KER (the total), the share of disagreement attributable to the rating stage, and a
nested method-of-moments decomposition on the ordinal rank with its degrees of freedom. It is
tested against two synthetic cases with answers computed by hand. **On a collection where no run
recorded more than one vote member it returns `identified: False` and refuses to report a
number**, which is the state the 2026-10-23 records are in and the reason NL-60 is its
prerequisite.

`scripts/rating_campaign.py` is the driver. It refuses to run below the committed K and n without
`--allow-undersized`, and an undersized report is marked so and fails every criterion closed.

### NL-63 · P1 · S · Reproducibility of the evidence set the rating reads

> *Done when:* a replay with a fixed admitted set gives an identical selected set; the measured
> overlap of the admitted set is published with the determinism report.

**Met on the first; the second needs the campaign.** RAN:
`tests/unit/test_selection_replay.py`, 7 tests, all passing — selection is identical across
replays, a shuffled statement list selects the same set, a rejected statement is in neither
population, the fixture's arithmetic equals `select_for_rating`, and every committed fixture
replays to its own invariants.

**And a defect, found by writing the assertion rather than by reading the code.**
`statement_selection._sort_key` reads `getattr(span, "start", 0)`. `PassageSpan` has no attribute
`start`; the field is `char_start` (`models/evaluation.py:32`). So the third sort key was the
constant 0 on every statement and the order fell through to the statement id, which is a uuid.
Selection stayed deterministic, because the id is a total order — the module's determinism claim
holds — but it was never the reading order the docstring describes, and in the 20-run study 51 of
120 buckets saturated at the cap, so which statements the cut KEPT was decided by uuid rather
than by position in the paper. The one-character fix and a test that fails before it are below.
This changes which statements a saturated bucket selects, so it changes results; see BS-07.

The overlap FIGURE is a property of full replicate runs. The driver records it, and on a frozen
fixture it records 1.0 with a flag saying the value is degenerate by construction and quoting the
2026-10-23 baseline on retired code (0.16 to 0.27 on selected supporting spans, 0.53 to 0.80 on
their source papers). A frozen fixture must not report 1.0 as a measurement of the extraction
layer.

### NL-64 · P1 · M · Rating reproducibility protocol with pre-committed thresholds

> *Done when:* the threshold file carries the baseline numbers and is committed before any
> replacement result exists; a script returns pass/fail per criterion and fails closed on thin
> slices; OD-53's rating clause reads against a frozen number.

**Met except for the baseline numbers, which no one can supply without a campaign.** RAN:
`tests/unit/test_rating_thresholds.py`, 11 tests, all passing, and `make check-thresholds`
against both an undersized real campaign and a sized synthetic one.

`docs/benchmark/rating_thresholds.json` carries the estimand (with the two things it is not), the
design, the four criteria with their numbers and rationales, the stopping rule, the power table,
the forbidden statistics with reasons, and a `baseline` block in which **every number is the
named blank `UNMEASURED`**. A literal `null` would be read as "no constraint"; `UNMEASURED` is
read as "not measured yet", and `check_thresholds.py` fails C2 closed against it rather than
waiving it. `docs/benchmark/RATING_REPRODUCIBILITY_PROTOCOL.md` is the prose form.

Demonstrated behaviour of the gate, RAN:

- a campaign of 4 KERs against a committed 20 fails C1 closed on every axis with the counts in
  the message;
- an `UNMEASURED` baseline fails C2 closed on every axis;
- the baseline arm is not asked to beat itself on C2, and **is** still held to C1;
- a sized, perfectly reproducible synthetic baseline passes all ten criteria;
- a synthetic arm at a concordance of exactly 0.60 fails C1 at a floor of 0.80;
- a missing sign test fails C3 rather than being skipped;
- a measurement with no axis fails closed with no criteria at all.

**And a defect in the protocol as the reproducibility lane wrote it.** C4 reads "at most 1% per
axis with an upper 95% bound at most 3%". At the committed design an axis has 100 rating
observations, and the exact upper bound with **zero** failures is 0.0362 — above 0.03. The
criterion as written could not be met by a perfect instrument at its own design. Pooling over the
three axes, which is also the right statistical move because a parse failure is a property of the
verdict call rather than of the axis, gives 300 observations: zero failures bound at 0.0122, one
at 0.0184, two at 0.0239, three at 0.0289. The checker pools, reports the per-axis rates beside
the pooled figure, and the threshold file records the arithmetic. See BS-02.

**OD-53.** The rating clause now reads against a frozen number by construction: C2's comparator
is a constant in a committed file, and C1 is an absolute floor that does not move with the data.
The three diffs to the plan document that the reproducibility lane proposed are still the right
ones and I do not restate them; the only change I would make to theirs is to C4's wording, which
is BS-02.

---

## Decisions for the owner

### BS-01 · The absolute reproducibility floor (C1)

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

### BS-02 · C4's parse-failure ceiling, and whether it is pooled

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

### BS-03 · Pay for a k = 3 vote on all three axes (NL-60)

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

### BS-04 · Does C1 bind the baseline arm?

**A (recommended): yes.** Implemented that way. Technically: the first arm can fail its own gate,
and a campaign can end with "nothing is acceptable yet". Plainly: the standard is set by what a
published number has to mean, not by whatever the first thing measured happened to do.

**B: no, C1 binds replacements only.** Technically: the incumbent is grandfathered and C2 then
measures everything against it. Plainly: the current tool defines "good enough" by existing,
which is the OD-53 defect in a different place.

**Recommendation: A.**

### BS-05 · How `Not Specified` is deleted

**A (recommended): item-level deletion for the two-rater benchmark, grading-level for the
reference ceiling.** Implemented, with both branches named and documented. Technically: ST-02's
acceptance ("identical kappa with those rows removed") requires item-level; the ceiling's
variable number of AOPs per KER makes item-level discard comparable judgements and bias the
figure towards KERs nobody abstained on. Plainly: an abstention removes a comparison, not a
whole relationship, except where a comparison is exactly two judgements.

**B: item-level everywhere.** Simpler to explain; shrinks the ceiling sample and changes the
published ST-03 numbers.

**Recommendation: A**, and say so in one sentence wherever either figure is quoted.

### BS-06 · `may_export_aopwiki` changes meaning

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

### BS-07 · The `char_start` fix changes which statements a saturated bucket keeps

**A (recommended): take the fix and bump `METHOD_VERSION`.** Technically: within a paragraph the
cut now keeps the earliest spans rather than a uuid-ordered subset, so a re-run of an existing
KER can select a different evidence set and publish a different level. 51 of 120 buckets in the
20-run study were saturated, so this is not hypothetical. Plainly: the tool starts doing what its
documentation says, and old and new runs stop being comparable.

**B: take the fix, do not bump.** Cheaper; two runs on the same code version become
incomparable with nothing in the record to say why.

**C: leave it and correct the docstring to say the order is by statement id.** Nothing changes
and nothing is incomparable; the cap keeps an arbitrary subset of each paragraph for ever.

**Recommendation: A.** This is exactly the case `METHOD_VERSION` exists for, and the baseline
campaign must be run after it, not before.

### BS-08 · What a committed frozen fixture may contain

**A (recommended): span coordinates, no quote text.** Implemented; `--with-claims` is opt-in.
Four fixtures total 178 KB. Technically: a replay that needs the text reads it from the JATS
cache the corpus digest pins, so the fixture is useless without the cache. Plainly: the
repository locates the quotes rather than republishing them.

**B: include the quote text.** Fixtures become self-contained and roughly five times larger, and
the repository then redistributes verbatim passages from open-access papers under whatever
licence each carries.

**Recommendation: A**, and if B is ever wanted it is a question for the legal sign-off the
release checklist already requires, not an engineering one.

---

## Findings for the second reader

Five, with file and line, in the order I would have them checked.

1. **`backend/assessment/statement_selection.py:67`** — `getattr(span, "start", 0)` on a type
   whose field is `char_start`. Deterministic but not the documented order; changes which
   statements a saturated bucket keeps. Fixed, with a test that fails before the fix.
2. **C4 of the reproducibility protocol is unattainable at its own design** — 100 observations
   per axis cannot bound a 3% rate even at zero failures. Pooled in the implementation; the
   wording needs the owner's decision (BS-02).
3. **`verdict_engine.py` vote block into `prisma_counts`** — the obvious implementation of
   NL-60 puts nested dictionaries into a `dict[str, int]` and breaks the store on reload. Caught
   by the suite, pinned by a test, and worth knowing before anyone adds a second structured
   counter.
4. **The ST-03 weighted-kappa figure does not reproduce the audit's** (0.662 against 0.635 for
   `evidence`) while the counts, the raw agreement and both Krippendorff alphas reproduce
   exactly. Someone should decide which definition the project quotes; mine is written out and
   regenerable.
5. **`/evaluation/{id}/aopwiki.zip` was ungated** in the audit's TX-03 wording, which names only
   the page route. A gate on one of two routes serving the same artefact is not a gate.

---

## Proposed fixes, not applied

Everything below is a diff against `c74c6b7` plus the two Phase 1 patches, or a new file quoted
in full. Nothing was written to the owner's tree.

### Modified files

```diff
diff --git a/Makefile b/Makefile
index 87962d6..30e7638 100644
--- a/Makefile
+++ b/Makefile
@@ -8,9 +8,51 @@ dev-frontend:
 	cd frontend && npm run dev
 
 test:
-	.venv/bin/python -m pytest tests/unit -q
+	.venv/bin/python -m pytest tests/unit tests/eval -q
 
 typecheck:
 	cd frontend && npm run typecheck
 
 ci: typecheck test
+
+# ── measurement (Phase 6) ─────────────────────────────────────────────────────
+#
+# Four targets, three of which run offline. `eval` is the only one that needs a
+# provider key, and it refuses to start without one rather than degrading to a
+# stub: a stub's agreement is not a measurement.
+
+ARM_A ?=
+ARM_B ?=
+K ?= 5
+
+eval:
+	@test -n "$(ARM_A)" -a -n "$(ARM_B)" || \
+	  (echo "usage: make eval ARM_A=<prompt_bundle_sha> ARM_B=<prompt_bundle_sha>"; exit 2)
+	python scripts/eval_harness.py --arm-a $(ARM_A) --arm-b $(ARM_B) --k $(K) \
+	  --rater live --out eval_report.json
+
+eval-offline:
+	@test -n "$(ARM_A)" -a -n "$(ARM_B)" || \
+	  (echo "usage: make eval-offline ARM_A=<sha> ARM_B=<sha>"; exit 2)
+	python scripts/eval_harness.py --arm-a $(ARM_A) --arm-b $(ARM_B) --k $(K) \
+	  --out eval_report.json
+
+reference-consistency:
+	python scripts/reference_consistency.py \
+	  --out docs/benchmark/reference_consistency.json
+
+reference-consistency-check:
+	python scripts/reference_consistency.py \
+	  --out docs/benchmark/reference_consistency.json --check
+
+campaign-cost:
+	python scripts/rating_campaign.py --out /dev/null --arm baseline
+
+check-thresholds:
+	@test -n "$(MEASUREMENT)" || \
+	  (echo "usage: make check-thresholds MEASUREMENT=<campaign.json> [ARM=baseline]"; exit 2)
+	python scripts/check_thresholds.py --measurement $(MEASUREMENT) \
+	  --arm $(or $(ARM),replacement)
+
+.PHONY: eval eval-offline reference-consistency reference-consistency-check \
+	campaign-cost check-thresholds
diff --git a/backend/api/app.py b/backend/api/app.py
index 0736698..93069bd 100644
--- a/backend/api/app.py
+++ b/backend/api/app.py
@@ -984,10 +984,22 @@ async def get_completeness(eval_id: str):
         "failure_counts": _ledger.failure_counts(record),
         "unread_papers": [u.model_dump() for u in (record.unread_papers or [])],
         "failures": [f.model_dump() for f in (record.failures or [])],
-        "may_export_aopwiki": not (comp.partial if comp else False),
+        "may_export_aopwiki": _export_fitness_summary(record)["may_export"],
+        "export_fitness": _export_fitness_summary(record),
     }
 
 
+def _export_fitness_summary(record) -> dict:
+    """TX-03. ``may_export_aopwiki`` used to mean ``not partial``.
+
+    That answered a retrieval question with a retrieval measure and was read as an
+    evidence-adequacy answer. It now reports the export-fitness verdict, and
+    ``partial`` travels beside it carrying its own, unchanged meaning.
+    """
+    from backend.assessment.export_fitness import compute_export_fitness
+    return compute_export_fitness(record).to_dict()
+
+
 class AcceptCompletePayload(BaseModel):
     accepted_by: str
     note: str = ""
@@ -1272,6 +1284,44 @@ async def get_report_html(eval_id: str):
     return Response(content=html, media_type="text/html")
 
 
+def _gate_aopwiki_export(record):
+    """TX-03. Refuse an AOP-Wiki page export that no person has validated.
+
+    ``partial`` stays where it is and keeps measuring what it measures, which is
+    retrieval failure. This gate answers the separate question: is there evidence
+    adequacy behind the ratings this page would publish. It is a Ponder safety
+    check and never an approval status, and the 403 body says so rather than
+    leaving the reader to infer that a passing export was approved by someone.
+    """
+    from backend.assessment.export_fitness import compute_export_fitness, page_block
+    fitness = compute_export_fitness(record)
+    if not fitness.may_export:
+        raise HTTPException(403, detail={
+            "error": "export_refused",
+            "reasons": fitness.block_reasons,
+            "export_fitness": fitness.to_dict(),
+            "page_block": page_block(fitness),
+        })
+    return fitness
+
+
+@app.get("/evaluation/{eval_id}/export-fitness")
+async def get_export_fitness(eval_id: str):
+    """The four export-fitness quantities, whether or not an export would proceed.
+
+    Always available. A reader needs the read-to-identified ratio, the per-axis
+    source counts, the in-domain study-record count and the human-validated
+    fraction to judge an assessment, and those do not become relevant only at the
+    moment of an export.
+    """
+    from backend.assessment.export_fitness import compute_export_fitness, page_block
+    record = _store.get_evaluation(eval_id)
+    if not record:
+        raise HTTPException(404, "Evaluation not found")
+    fitness = compute_export_fitness(record)
+    return {"export_fitness": fitness.to_dict(), "page_block": page_block(fitness)}
+
+
 @app.get("/evaluation/{eval_id}/aopwiki.html")
 async def get_aopwiki_page(eval_id: str):
     """AOP-Wiki KER *page* export — print-ready HTML in the AOP-Wiki layout
@@ -1280,6 +1330,7 @@ async def get_aopwiki_page(eval_id: str):
     record = _store.get_evaluation(eval_id)
     if not record:
         raise HTTPException(404, "Evaluation not found")
+    _gate_aopwiki_export(record)
     html = build_aopwiki_page_html(record)
     return Response(content=html, media_type="text/html")
 
@@ -1292,6 +1343,7 @@ async def get_aopwiki_zip(eval_id: str):
     record = _store.get_evaluation(eval_id)
     if not record:
         raise HTTPException(404, "Evaluation not found")
+    _gate_aopwiki_export(record)
     data = build_aopwiki_page_zip(record)
     return Response(content=data, media_type="application/zip",
                     headers={"Content-Disposition": 'attachment; filename="sample.zip"'})
diff --git a/backend/api/policy.py b/backend/api/policy.py
index 298a0d5..551e532 100644
--- a/backend/api/policy.py
+++ b/backend/api/policy.py
@@ -75,6 +75,10 @@ ROUTE_POLICY: dict[tuple[str, str], str] = {
     ("GET", "/evaluation/{eval_id}"): "read",
     ("GET", "/evaluation/{eval_id}/anchors"): "read",
     ("GET", "/evaluation/{eval_id}/completeness"): "export",
+    # TX-03. Read-only, and classified with the other export-facing reads: it says
+    # what an export would rest on, and a user who may see the completeness figure
+    # may see the evidence-adequacy figures beside it.
+    ("GET", "/evaluation/{eval_id}/export-fitness"): "export",
     # Reviewing is a read of the assessment, but it reports on how the
     # assessment was produced, so it sits with the audit surfaces.
     ("GET", "/evaluation/{eval_id}/statements"): "read",
diff --git a/backend/assessment/statement_selection.py b/backend/assessment/statement_selection.py
index 92321b6..0ac7385 100644
--- a/backend/assessment/statement_selection.py
+++ b/backend/assessment/statement_selection.py
@@ -60,10 +60,18 @@ def _sort_key(stmt: Any, ranks: dict[str, int]) -> tuple:
     # A paper absent from the ranked list (a bank-reused statement, say) sorts
     # after every ranked paper rather than first — it was not retrieved for this
     # question, so it should not displace evidence that was.
+    # ``char_start``, not ``start``. PassageSpan has no attribute called ``start``
+    # (models/evaluation.py:32), so the previous spelling resolved to the default
+    # on every statement and the third key was the constant 0: within a paragraph
+    # the order fell through to the statement id, which is a uuid. Selection stayed
+    # deterministic, because the id is a total order, but it was not the reading
+    # order the docstring above describes — and in the 2026-10-23 study 51 of 120
+    # buckets saturated at the cap, so which statements the cut KEPT was decided by
+    # uuid rather than by position in the paper.
     return (
         ranks.get(pmcid, len(ranks)),
         int(getattr(span, "paragraph_index", 0) or 0),
-        int(getattr(span, "start", 0) or 0),
+        int(getattr(span, "char_start", 0) or 0),
         str(getattr(stmt, "id", "")),
     )
 
diff --git a/backend/assessment/verdict_engine.py b/backend/assessment/verdict_engine.py
index fca807d..04d5f7b 100644
--- a/backend/assessment/verdict_engine.py
+++ b/backend/assessment/verdict_engine.py
@@ -528,7 +528,13 @@ def priority_rollup(
     if emp is None:
         emp = ratings.get("tbh_empirical_support", ConfidenceLevel.NOT_SPECIFIED)
 
-    # Guardrail 1: BP unassessable → overall unassessable.
+    # Guardrail 1: BP unassessable → overall unassessable. Which of the three
+    # abstention paths fired — an evidence gate, a model abstention, or a reply
+    # that did not parse — is recorded on the axis as ``abstention_kind`` and is
+    # reported beside this result (NL-61). The guardrail treats them alike
+    # because an unassessable mechanism is unassessable either way; a READER
+    # must not, because "no evidence was found" and "the call returned nothing
+    # readable" are different claims about the same output.
     if bp == ConfidenceLevel.NOT_SPECIFIED:
         return ConfidenceLevel.NOT_SPECIFIED
 
@@ -662,14 +668,22 @@ def _resolve_rated_topic(
         )
         return cr, tr
 
-    # Biological plausibility runs k=3 over the SAME selected evidence. It anchors
-    # the integrated indicator, so its variance propagates to the headline number,
-    # and the twenty-run study showed that variance is not uniform across KERs
-    # (KER302 split; KER972 and KER3356 unanimous). One call publishes a point
-    # estimate that hides which of those a reader is looking at. The vote does not
-    # remove the instability — it measures it, and publishes the measurement.
+    # EVERY rated axis runs k over the SAME selected evidence (NL-60). Biological
+    # plausibility was voted first because it anchors the integrated indicator, but
+    # the measurement argument does not stop at that axis: the twenty-run study
+    # found empirical support reproducing its modal level in 18 of 20 runs and
+    # biological plausibility in 17 of 20, so both carry variance a single call
+    # hides, and quantitative understanding read one level in 20 of 20 runs, which
+    # is a claim about discrimination that only a vote can start to test. The vote
+    # does not remove the instability — it measures it, and publishes the
+    # measurement beside the level.
+    #
+    # Vote members read an IDENTICAL evidence set by construction, which is what
+    # makes the within-run spread the only estimate of rating-stage variance with
+    # the evidence held fixed. That is the quantity the 2026-10-23 records cannot
+    # produce, because no two of their replicates share an evidence set.
     _vote = None
-    if axis == "biological_plausibility" and client is not None and _BP_VOTE_K > 1:
+    if client is not None and _RATING_VOTE_K > 1:
         llm, _vote = _vote_topic_verdict(axis, ctx, client, progress_cb, model, record)
     else:
         llm = _llm_topic_verdict(axis, ctx, client, progress_cb, model)
@@ -686,6 +700,26 @@ def _resolve_rated_topic(
     conf = _parse_confidence(None, c["n_sources"])
     _parsed_ok = (isinstance(llm.get("rating"), str)
                   and llm["rating"].strip() in {cl.value for cl in ConfidenceLevel})
+    # NL-61. An unparseable reply is retried once, exactly as a vote member is
+    # (`_vote_topic_verdict`), before it is recorded as an instrument failure. A
+    # reply that still does not parse enters the failure ledger under its own
+    # kind, so the parse-failure rate is a quantity the run summary can report
+    # rather than something a reader reconstructs from narrative text.
+    if not _parsed_ok and not _call_failed and client is not None:
+        llm = _llm_topic_verdict(axis, ctx, client, progress_cb, model)
+        _call_failed = llm.get("__call_failed__")
+        rating = _parse_rating(llm.get("rating"))
+        _parsed_ok = (isinstance(llm.get("rating"), str)
+                      and llm["rating"].strip() in {cl.value for cl in ConfidenceLevel})
+        if not _parsed_ok and not _call_failed:
+            _ledger.record_failure(
+                record, stage="rating", target=axis, kind="unparseable_rating",
+                message=("the verdict reply carried no parseable rating after one "
+                         "retry; recorded as an instrument failure, not as a level"))
+            record.prisma_counts["rating_parse_failures"] = int(
+                record.prisma_counts.get("rating_parse_failures", 0)) + 1
+        record.prisma_counts["rating_parse_retries"] = int(
+            record.prisma_counts.get("rating_parse_retries", 0)) + 1
     if _as_text(llm.get("narrative")):
         narrative = _as_text(llm.get("narrative"))
     elif _parsed_ok:
@@ -719,9 +753,18 @@ def _resolve_rated_topic(
         evidence_confidence=conf,
         narrative=narrative,
         uncertainties=uncertainties,
+        # NL-61. Four outcomes, not three. ``model_abstained`` means the model
+        # answered Not Specified, which is a judgement the Handbook allows and
+        # which the evidence may well support. ``unparseable`` means the reply
+        # carried no rating this code could read, which is an INSTRUMENT FAILURE
+        # and is not a finding about the evidence. Counting the second as the
+        # first mixes a parse failure into an agreement statistic and, through
+        # rollup guardrails 1 and 1b, abstains the whole indicator on a run where
+        # nothing was actually assessed.
         abstention_kind=(
-            None if _parsed_ok
-            else ("call_failed" if _call_failed else "model_abstained")
+            None if (_parsed_ok and rating != ConfidenceLevel.NOT_SPECIFIED)
+            else ("call_failed" if _call_failed
+                  else ("model_abstained" if _parsed_ok else "unparseable"))
         ),
         supporting_statement_ids=supporting_ids,
         counter_statement_ids=counter_ids,
@@ -754,9 +797,19 @@ def _resolve_rated_topic(
             "failures": _vote.failures, "low_agreement": _vote.low_agreement,
             "summary": _vote.summary(),
         }
-        record.prisma_counts["bp_vote_agreement_pct"] = (
+        # The full per-axis vote block already travels on the TopicResult, under
+        # ``extra["vote"]``, which is where a reader and a renderer find it. PRISMA
+        # accounting is a ledger of INTEGER counts (``prisma_counts`` is typed
+        # ``dict[str, int]``), so only scalars go here, one key per axis, and the
+        # existing ``bp_*`` keys are kept so stored records keep resolving.
+        record.prisma_counts[f"vote_agreement_pct_{axis}"] = (
             int(round((_vote.agreement or 0) * 100)))
-        record.prisma_counts["bp_vote_spread_levels"] = int(_vote.spread or 0)
+        record.prisma_counts[f"vote_spread_levels_{axis}"] = int(_vote.spread or 0)
+        record.prisma_counts[f"vote_counted_{axis}"] = int(_vote.counted)
+        if axis == "biological_plausibility":
+            record.prisma_counts["bp_vote_agreement_pct"] = (
+                int(round((_vote.agreement or 0) * 100)))
+            record.prisma_counts["bp_vote_spread_levels"] = int(_vote.spread or 0)
     for k in ("response_response", "time_scale", "feedback_loops"):
         if k in llm:
             extra[k] = _as_text(llm[k])          # free-text → coerce list/obj to str
@@ -1340,9 +1393,17 @@ def _axis_status_block(*axes: tuple[str, ConsiderationResult]) -> str:
     return "\n".join(lines)
 
 
-#: How many times the anchoring axis is rated. 1 disables voting; 3 is the
+#: How many times EVERY rated axis is rated. 1 disables voting; 3 is the
 #: configured default and the k the combination rules are written for.
-_BP_VOTE_K = 3
+#: Cost: three rating calls per axis instead of one, so 9 rating calls per KER
+#: against the previous 5. Against a default-caps run of about 117 calls that is
+#: roughly a 3 per cent increase, and it is the only mechanism in the code that
+#: measures rating variance with the evidence set fixed.
+_RATING_VOTE_K = 3
+
+#: Retained so a caller or test written against the biological-plausibility-only
+#: vote keeps resolving. The vote is no longer specific to that axis.
+_BP_VOTE_K = _RATING_VOTE_K
 
 
 def _vote_topic_verdict(axis: str, ctx: dict, client, progress_cb, model, record):
@@ -1354,17 +1415,22 @@ def _vote_topic_verdict(axis: str, ctx: dict, client, progress_cb, model, record
     the agreement fraction a function of the error rate.
     """
     from .rating_vote import combine
+    import time as _time
 
     levels: list[str | None] = []
     failures = 0
     payloads: list[dict] = []
-    for i in range(_BP_VOTE_K):
+    _calls = 0
+    _t0 = _time.monotonic()
+    for i in range(_RATING_VOTE_K):
         if progress_cb:
-            progress_cb(f"  Rating {axis.replace('_', ' ')} ({i + 1} of {_BP_VOTE_K})\u2026")
+            progress_cb(f"  Rating {axis.replace('_', ' ')} ({i + 1} of {_RATING_VOTE_K})\u2026")
         out = _llm_topic_verdict(axis, ctx, client, progress_cb, model)
+        _calls += 1
         if out.get("__call_failed__"):
             # One retry, then it is not a member. A failed call voted for nothing.
             out = _llm_topic_verdict(axis, ctx, client, progress_cb, model)
+            _calls += 1
             if out.get("__call_failed__"):
                 failures += 1
                 _ledger.record_failure(
@@ -1376,7 +1442,15 @@ def _vote_topic_verdict(axis: str, ctx: dict, client, progress_cb, model, record
         levels.append(raw.strip() if isinstance(raw, str) and raw.strip() in
                       {cl.value for cl in ConfidenceLevel} else None)
 
-    outcome = combine(levels, failures=failures, k=_BP_VOTE_K)
+    outcome = combine(levels, failures=failures, k=_RATING_VOTE_K)
+    # NL-60: what the vote COST, recorded per axis. Extending the vote from one
+    # axis to three is a spend the owner authorises, and a spend nobody records
+    # is a spend nobody can revisit.
+    record.prisma_counts[f"rating_vote_calls_{axis}"] = int(_calls)
+    record.prisma_counts[f"rating_vote_ms_{axis}"] = int(
+        round((_time.monotonic() - _t0) * 1000))
+    record.prisma_counts["rating_vote_calls_total"] = int(
+        record.prisma_counts.get("rating_vote_calls_total", 0)) + _calls
     if progress_cb:
         progress_cb(f"  {outcome.summary()}")
```

### New files: the measurement library

#### `backend/eval/__init__.py` (7 lines)

```python
"""Measurement instruments for Ponder: arms, replay, agreement, thresholds.

Nothing here calls a model. The harness takes a rating function and the campaign
driver takes a pipeline function, so every module in this package runs offline,
against a stub, in CI. That is deliberate: an instrument that can only be
exercised with a provider key is an instrument nobody checks.
"""
```

#### `backend/eval/arms.py` (128 lines)

```python
"""What makes two runs comparable, and what makes a comparison illegitimate.

An **arm** is the triple ``(prompt_bundle_sha, model ids by role, cap bundle)``.
``RunFingerprint`` already carries all three, plus the fields that were added
after the 20-run study showed the first three were not enough to tell two runs
apart: the per-prompt hashes, the quote window, the decoding parameters, the
segmenter, the embedder and the corpus hash.

The rule that matters: **the harness refuses to compare two arms whose
``prompt_bundle_sha`` is equal while their ``prompt_hashes`` differ.** Until the
bundle hash covers every system instruction (LLM-08), two genuinely different
arms can present as one, and a comparison between them would attribute a prompt
change to a model change. The check is cheap and it is the reason LLM-08 blocks
this item.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any

#: Fingerprint fields that must match for two runs to belong to the SAME arm.
#: ``recorded_at``, ``git_dirty_paths`` and ``resolved_date_range`` are excluded:
#: they vary between runs of one arm and carry no configuration.
ARM_FIELDS = (
    "llm_provider", "models", "caps", "feature_flags", "preset",
    "prompt_bundle_sha", "prompt_hashes", "quote_window_chars", "decoding",
    "retrieval_embedding_model", "span_segmenter", "extraction_workers",
    "agent_profiles", "git_commit", "git_diff_sha256",
)


class ArmMismatch(Exception):
    """Two runs that cannot be pooled, or two arms that cannot be compared."""


@dataclass(frozen=True)
class Arm:
    """The configuration a set of runs shares."""
    prompt_bundle_sha: str | None
    models: dict[str, str]
    caps: dict[str, int]
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @property
    def triple(self) -> dict:
        return {"prompt_bundle_sha": self.prompt_bundle_sha,
                "models": dict(sorted(self.models.items())),
                "caps": dict(sorted(self.caps.items()))}

    @property
    def arm_id(self) -> str:
        """A short, stable id over every field that defines the arm."""
        payload = {k: self.raw.get(k) for k in ARM_FIELDS}
        blob = json.dumps(payload, sort_keys=True, default=str)
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:12]

    def differences(self, other: "Arm") -> dict[str, tuple[Any, Any]]:
        return {k: (self.raw.get(k), other.raw.get(k))
                for k in ARM_FIELDS if self.raw.get(k) != other.raw.get(k)}


def arm_from_fingerprint(fingerprint: Any) -> Arm:
    """Build an :class:`Arm` from a ``RunFingerprint`` or its ``model_dump``."""
    raw = fingerprint if isinstance(fingerprint, dict) else _dump(fingerprint)
    return Arm(prompt_bundle_sha=raw.get("prompt_bundle_sha"),
               models=dict(raw.get("models") or {}),
               caps=dict(raw.get("caps") or {}),
               raw={k: raw.get(k) for k in ARM_FIELDS})


def _dump(obj: Any) -> dict:
    if hasattr(obj, "model_dump"):
        return obj.model_dump()
    return dict(getattr(obj, "__dict__", {}) or {})


def check_comparable(a: Arm, b: Arm) -> None:
    """Raise when the two arms cannot honestly be compared.

    Two refusals, both for the same reason — a comparison must not attribute a
    change to the wrong cause:

    * equal ``prompt_bundle_sha`` with different ``prompt_hashes``: the bundle
      hash is not covering the instruction that changed;
    * identical arms: there is nothing to compare, and reporting a delta of zero
      as a result invites it being read as a finding.
    """
    a_hashes = a.raw.get("prompt_hashes") or {}
    b_hashes = b.raw.get("prompt_hashes") or {}
    if (a.prompt_bundle_sha and a.prompt_bundle_sha == b.prompt_bundle_sha
            and a_hashes != b_hashes):
        raise ArmMismatch(
            f"both arms carry prompt_bundle_sha {a.prompt_bundle_sha} but their "
            f"per-prompt hashes differ. The bundle hash is not covering every "
            f"instruction that was sent (LLM-08), so these two arms are not the one "
            f"arm the sha claims. Fix the hash before comparing them."
        )
    if a.arm_id == b.arm_id:
        raise ArmMismatch(
            f"both arms resolve to {a.arm_id}: nothing differs between them across "
            f"{len(ARM_FIELDS)} fingerprint fields. There is no comparison to make.")


def group_runs_by_arm(fingerprints: dict[str, Any]) -> dict[str, list[str]]:
    """``run_id -> fingerprint`` into ``arm_id -> [run_id]``."""
    out: dict[str, list[str]] = {}
    for run_id, fp in fingerprints.items():
        out.setdefault(arm_from_fingerprint(fp).arm_id, []).append(run_id)
    return {k: sorted(v) for k, v in sorted(out.items())}


def assert_single_arm(fingerprints: dict[str, Any]) -> Arm:
    """Every run in a campaign arm must share one fingerprint. No exceptions.

    A run whose fingerprint differs from the locked one is EXCLUDED, not analysed:
    the 21-record collection contains one such run, and including it moved two
    cells of the published table.
    """
    groups = group_runs_by_arm(fingerprints)
    if len(groups) != 1:
        detail = "; ".join(f"{k}: {', '.join(v)}" for k, v in groups.items())
        raise ArmMismatch(
            f"these runs span {len(groups)} arms and cannot be pooled ({detail}). "
            f"Exclude the discordant runs by name and say so in the report; do not "
            f"average over them.")
    return arm_from_fingerprint(next(iter(fingerprints.values())))
```

#### `backend/eval/frozen.py` (291 lines)

```python
"""The frozen-evidence fixture and the replay path.

Tier 1 of the evaluation design: a stored record, its statements frozen, no
retrieval and no extraction. It answers one question — does the RATING layer
change between two arms — and it is the cheap tier, roughly 20 rating calls per
KER against the ~95 extraction calls a tier-2 arm costs.

What "frozen" means here is precise, because the 20-run study showed that an
identical corpus is not an identical evidence set:

* the **corpus** is the ordered PMCID list plus a sha256 per JATS body
  (``record.corpus_digest``), so a re-typeset paper is detected rather than
  silently read;
* the **admitted set** is every stored statement that is not REJECTED, with its
  verbatim span offsets;
* the **selected set** is what ``statement_selection.select_for_rating`` returns
  over that admitted set, which is deterministic by construction — paper rank,
  then paragraph, then span start, then statement id — and is asserted identical
  on replay rather than assumed;
* the **arm** is the fingerprint, and a replay whose fingerprint differs from the
  fixture's is a different arm, not a replicate.

Nothing in this module calls a model. :func:`replay` takes a ``rate`` callable,
which is a provider stub in CI and a live client under ``make eval``.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable

from backend.eval.arms import Arm, arm_from_fingerprint

#: Quantities that MUST be identical between two arms. If one of these moves, the
#: arm changed something it was not supposed to change, and the comparison of the
#: sampled quantities is not interpretable.
INVARIANT_KEYS = (
    "corpus_order", "corpus_digest", "admitted_ids", "selected_ids",
    "selection_report", "public_id_sequence", "prisma_counts",
    "statement_span_digest",
)


@dataclass
class FrozenFixture:
    """One KER's frozen evidence, loadable without a database or a network."""
    ker_id: str
    fixture_id: str
    fingerprint: dict
    corpus_order: list[str]
    corpus_digest: dict[str, str]
    cap: int
    statements: list[dict]
    axes: list[str]
    source_record: str = ""
    minted_at: str = ""
    notes: list[str] = field(default_factory=list)

    @property
    def arm(self) -> Arm:
        return arm_from_fingerprint(self.fingerprint)

    def to_dict(self) -> dict:
        from dataclasses import asdict
        return asdict(self)

    @classmethod
    def load(cls, path: Path | str) -> "FrozenFixture":
        data = json.loads(Path(path).read_text())
        data.pop("schema", None)
        return cls(**data)

    def save(self, path: Path | str) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"schema": "ponder.frozen_fixture/1", **self.to_dict()}
        path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
        return path


def _digest(parts: Iterable[str]) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(p.encode("utf-8", "replace"))
        h.update(b"\x1f")
    return h.hexdigest()[:16]


def mint_fixture(record: Any, *, cap: int, fixture_id: str | None = None,
                 keep_claim_text: bool = False) -> FrozenFixture:
    """Trim a stored record to what a tier-1 replay needs.

    ``keep_claim_text`` is False by default and that is a licensing decision, not
    a size one: a statement's ``claim`` is a verbatim quote from an open-access
    paper, and a fixture committed to the repository should carry the span
    coordinates that locate the quote rather than the quote itself. A replay that
    needs the text reads it from the JATS cache the digest pins.
    """
    from datetime import datetime, timezone

    stmts = []
    for s in (record.statements or []):
        span = s.span
        stmts.append({
            "id": str(s.id),
            "public_id": getattr(s, "public_id", None),
            "consideration_key": str(s.consideration_key),
            "supports": bool(s.supports),
            "status": str(getattr(s.status, "value", s.status)),
            "pmcid": str(getattr(span, "pmcid", "") or ""),
            "paragraph_index": getattr(span, "paragraph_index", None),
            "start": getattr(span, "char_start", None),
            "end": getattr(span, "char_end", None),
            "claim": (s.claim if keep_claim_text else ""),
        })
    axes = sorted({s["consideration_key"] for s in stmts})
    fp = record.run_fingerprint
    fp = fp.model_dump() if hasattr(fp, "model_dump") else dict(fp or {})
    fid = fixture_id or f"KER{record.ker_id}-{_digest([str(record.id)])}"
    return FrozenFixture(
        ker_id=str(record.ker_id),
        fixture_id=fid,
        fingerprint=json.loads(json.dumps(fp, default=str)),
        corpus_order=[str(p) for p in (record.pmcids_retrieved or [])],
        corpus_digest=dict(getattr(record, "corpus_digest", {}) or {}),
        cap=cap,
        statements=stmts,
        axes=axes,
        source_record=str(record.id),
        minted_at=datetime.now(timezone.utc).isoformat(),
        notes=([] if getattr(record, "corpus_digest", None) else [
            "This record carries no corpus_digest, so the fixture cannot detect a "
            "re-typeset paper. Replays against it are reproducible in selection and "
            "not in text."]),
    )


# ── the deterministic invariants ─────────────────────────────────────────────

def invariants(fixture: FrozenFixture) -> dict:
    """Quantities a replay must reproduce exactly, whatever the model does.

    ``selected_ids`` is the one that matters: it is the evidence set the rating
    call reads, and the 20-run study measured it overlapping between 16 and 27
    per cent across replicates of an identical corpus, because the cap was applied
    at admission inside a thread pool. Selection now runs once, afterwards, in an
    order that does not depend on thread timing — and this function is how that
    claim is checked rather than asserted.
    """
    from backend.models.evaluation import StatementStatus

    admitted = [s for s in fixture.statements
                if s["status"] != StatementStatus.REJECTED.value]
    ranks = {p: i for i, p in enumerate(fixture.corpus_order)}

    def key(s: dict) -> tuple:
        return (ranks.get(s["pmcid"], len(ranks)),
                s["paragraph_index"] if s["paragraph_index"] is not None else 1 << 30,
                s["start"] if s["start"] is not None else 1 << 30,
                s["id"])

    buckets: dict[str, list[dict]] = {}
    for s in admitted:
        buckets.setdefault(f"{s['consideration_key']}{'+' if s['supports'] else '-'}",
                           []).append(s)
    selected: list[str] = []
    report: dict[str, dict] = {}
    for label, group in sorted(buckets.items()):
        group.sort(key=key)
        limit = len(group) if fixture.cap is None or fixture.cap <= 0 else fixture.cap
        selected.extend(s["id"] for s in group[:limit])
        report[label] = {"admitted": len(group), "selected": min(limit, len(group)),
                         "cut": max(0, len(group) - limit),
                         "saturated": bool(fixture.cap and len(group) >= fixture.cap)}
    return {
        "corpus_order": list(fixture.corpus_order),
        "corpus_digest": dict(fixture.corpus_digest),
        "admitted_ids": sorted(s["id"] for s in admitted),
        "selected_ids": sorted(selected),
        "selection_report": report,
        "public_id_sequence": [s["public_id"] for s in fixture.statements
                               if s.get("public_id")],
        "prisma_counts": {},
        "statement_span_digest": _digest(
            f"{s['pmcid']}:{s['paragraph_index']}:{s['start']}:{s['end']}"
            for s in sorted(fixture.statements, key=lambda x: x["id"])),
    }


def invariants_from_record(record: Any, *, cap: int) -> dict:
    """The same quantities computed through the LIVE code path.

    This is the check that matters for NL-63: the fixture's own arithmetic and
    ``statement_selection.select_for_rating`` must agree. If they drift, the
    fixture is measuring itself.
    """
    from backend.assessment.statement_selection import select_for_rating
    report = select_for_rating(record, cap)
    selected = sorted(str(s.id) for s in (record.statements or [])
                      if getattr(s, "selected_for_rating", False))
    return {"selected_ids": selected,
            "selection_report": {k: dict(v) for k, v in report["buckets"].items()},
            "admitted": report["admitted"]}


def compare_invariants(a: dict, b: dict) -> list[dict]:
    """Every invariant that moved, named. An empty list is the pass condition."""
    moved: list[dict] = []
    for key in INVARIANT_KEYS:
        va, vb = a.get(key), b.get(key)
        if va != vb:
            moved.append({"quantity": key,
                          "arm_a": _summarise(va), "arm_b": _summarise(vb)})
    return moved


def _summarise(value: Any) -> Any:
    if isinstance(value, list) and len(value) > 6:
        return {"n": len(value), "head": value[:3], "tail": value[-3:]}
    if isinstance(value, dict) and len(value) > 6:
        return {"n": len(value), "keys": sorted(value)[:6]}
    return value


# ── replay ───────────────────────────────────────────────────────────────────

@dataclass
class ReplayOutcome:
    """One rating call's result, as the harness records it."""
    ker_id: str
    axis: str
    run_id: str
    arm_id: str
    level: str
    abstention_kind: str | None
    vote_levels: tuple[str, ...]
    narrative: str = ""
    n_selected: int = 0


def replay(fixture: FrozenFixture, *, rate: Callable[..., dict], axes: list[str],
           k: int, arm_id: str, run_prefix: str = "rep") -> list[ReplayOutcome]:
    """Rate each axis ``k`` times over the fixture's frozen selected set.

    ``rate(axis=..., statement_ids=..., replicate=...)`` returns a dict with
    ``rating`` (a level string or None), optional ``narrative``, and optional
    ``__call_failed__``. Everything that makes the call — the client, the model,
    the retry ladder — belongs to the caller; this function owns only the design.
    """
    inv = invariants(fixture)
    selected_by_axis: dict[str, list[str]] = {}
    by_id = {s["id"]: s for s in fixture.statements}
    for sid in inv["selected_ids"]:
        s = by_id[sid]
        if s["supports"]:
            selected_by_axis.setdefault(s["consideration_key"], []).append(sid)

    out: list[ReplayOutcome] = []
    for axis in axes:
        ids = selected_by_axis.get(axis, [])
        for i in range(k):
            reply = rate(axis=axis, statement_ids=ids, replicate=i,
                         fixture_id=fixture.fixture_id)
            level, kind = classify_reply(reply)
            out.append(ReplayOutcome(
                ker_id=fixture.ker_id, axis=axis,
                run_id=f"{run_prefix}{i + 1}", arm_id=arm_id,
                level=level, abstention_kind=kind,
                vote_levels=tuple(reply.get("vote_levels") or ()),
                narrative=str(reply.get("narrative") or ""),
                n_selected=len(ids)))
    return out


#: The four outcomes a rating reply can have. The distinction between an explicit
#: abstention and an unparseable reply is NL-61's, and it is made here as well as
#: in the engine so the harness never folds a parse failure into a level.
def classify_reply(reply: dict) -> tuple[str, str | None]:
    from backend.models.evaluation import ConfidenceLevel
    valid = {cl.value for cl in ConfidenceLevel}
    if reply.get("__call_failed__"):
        return "Not Specified", "call_failed"
    raw = reply.get("rating")
    if isinstance(raw, str) and raw.strip() in valid:
        value = raw.strip()
        if value == ConfidenceLevel.NOT_SPECIFIED.value:
            return value, "model_abstained"
        return value, None
    return "Not Specified", "unparseable"
```

#### `backend/eval/metrics.py` (501 lines)

```python
"""Replicate-agreement statistics for a rated axis.

The quantity. Replicates of one KER are exchangeable, so the natural estimand is
the probability that two independent runs publish the same level. Two estimators
are reported for every KER and axis: **pairwise concordance** (the probability
directly) and the **modal reproduction rate** m/n with an exact interval. Pooling
is over KERs, with the KER as the cluster.

Four things this module refuses to do, each because it was measured to mislead:

* **No chance-corrected coefficient by default.** Fleiss's chance term is the
  marginal distribution of the same observations; over 4 KERs it carries no
  sampling stability, and on a constant axis the coefficient is 0/0. A statistic
  that is undefined on a perfectly agreeing axis is the wrong instrument for a
  release gate. :func:`fleiss_kappa` exists, returns ``None`` where it is
  undefined, and says why in its companion note.
* **No ordinal statistic over ``Not Specified``.** It is an abstention, not a
  level below Low.
* **No bare maximum ordinal distance.** An axis that read Low, Low, Low, Low,
  Not Specified across five replicates has a maximum ordinal distance of 0 — a
  perfect score for the most consequential instability a replicate study found.
  :func:`stability_block` reports the distance and the abstention-flip count
  together, and a caller cannot get one without the other.
* **No interval from resampling runs.** Runs within a KER are not independent
  units of a rating; the KER is.
"""
from __future__ import annotations

import math
import random
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from itertools import combinations
from typing import Callable, Iterable, Sequence

ORDER: tuple[str, ...] = ("Low", "Moderate", "High")
RANK: dict[str, int] = {level: i for i, level in enumerate(ORDER)}
NOT_SPECIFIED = "Not Specified"

#: Abstention kinds, as `models/evaluation.py` defines them, plus the
#: discriminator NL-61 adds. ``call_failed`` is excluded from every agreement
#: statistic: a call that did not complete voted for nothing.
EXCLUDED_FROM_AGREEMENT = ("call_failed",)


@dataclass(frozen=True)
class AxisRun:
    """One run's published outcome on one axis of one KER."""
    ker_id: str
    axis: str
    run_id: str
    level: str                       # a rated level, or "Not Specified"
    abstention_kind: str | None = None   # None | no_evidence | model_abstained
                                         # | unparseable | call_failed
    vote_levels: tuple[str, ...] = ()    # the k members, when the axis was voted
    arm: str = ""

    @property
    def counts_toward_agreement(self) -> bool:
        return self.abstention_kind not in EXCLUDED_FROM_AGREEMENT


# ── point estimators ─────────────────────────────────────────────────────────

def modal_level(levels: Sequence[str]) -> tuple[str | None, int]:
    """The most frequent level and its count. Ties resolve DOWNWARD.

    The tie rule matches ``rating_vote.combine``: over-claiming confidence in a
    causal relationship is the more costly error, so a 2-2 split between adjacent
    levels publishes the lower one, and the modal statistic must agree with the
    combination rule or the two measure different things.
    """
    if not levels:
        return None, 0
    counts = Counter(levels)
    best = max(counts.values())
    tied = [lv for lv, n in counts.items() if n == best]
    tied.sort(key=lambda lv: (RANK.get(lv, -1), lv))
    return tied[0], best


def modal_reproduction(levels: Sequence[str]) -> float | None:
    """Fraction of replicates that published the KER's modal level."""
    if not levels:
        return None
    _, best = modal_level(levels)
    return best / len(levels)


def pairwise_concordance(levels: Sequence[str]) -> float | None:
    """Probability that two independent replicates published the same level."""
    pairs = list(combinations(levels, 2))
    if not pairs:
        return None
    return sum(1 for a, b in pairs if a == b) / len(pairs)


def max_ordinal_distance(levels: Sequence[str]) -> int | None:
    """Widest ordinal gap over the RATED levels. ``None`` when none are rated."""
    ranks = [RANK[lv] for lv in levels if lv in RANK]
    return (max(ranks) - min(ranks)) if ranks else None


def abstention_flips(runs: Sequence[AxisRun]) -> int:
    """Replicates whose abstention state differs from the modal one.

    ST-10: the quantity a bare ordinal distance misses. A run that abstained where
    the others rated is a flip between assessable and unassessable, and through
    rollup guardrails 1 and 1b it abstains the whole indicator.
    """
    usable = [r for r in runs if r.counts_toward_agreement]
    if not usable:
        return 0
    kinds = [r.abstention_kind or "" for r in usable]
    modal = Counter(kinds).most_common(1)[0][0]
    return sum(1 for k in kinds if k != modal)


def clopper_pearson(k: int, n: int, *, alpha: float = 0.05) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    from scipy.stats import beta
    lo = 0.0 if k == 0 else float(beta.ppf(alpha / 2, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(1 - alpha / 2, k + 1, n - k))
    return lo, hi


def one_sided_lower_bound(n_failures: int, n: int, *, alpha: float = 0.05) -> float:
    """Exact one-sided lower bound on a reproduction probability.

    Why it is printed beside every perfect result: 5 replicates agreeing is
    consistent with a per-run reproduction probability as low as 0.549. A
    campaign that reports 5/5 without this number is reporting certainty it does
    not have.
    """
    if n == 0:
        return 0.0
    if n_failures == 0:
        return float(alpha ** (1.0 / n))
    from scipy.stats import beta
    k = n - n_failures
    return float(beta.ppf(alpha, k, n - k + 1))


def fleiss_kappa(by_ker: dict[str, Sequence[str]]) -> tuple[float | None, str]:
    """Fleiss's kappa, with the reason it should not be quoted here.

    Returned as ``(value, note)``. ``value`` is ``None`` when the chance term
    makes it undefined, which is exactly the case on an axis that never varies.
    """
    rows = {k: [lv for lv in v if lv in RANK] for k, v in by_ker.items()}
    rows = {k: v for k, v in rows.items() if len(v) > 1}
    if not rows:
        return None, "No KER has two or more rated replicates."
    n = len(next(iter(rows.values())))
    if any(len(v) != n for v in rows.values()):
        return None, ("Fleiss's kappa needs an equal number of ratings per item; "
                      "this collection does not have one.")
    p_bar = sum(
        (sum(c * (c - 1) for c in Counter(v).values()) / (n * (n - 1)))
        for v in rows.values()
    ) / len(rows)
    total = sum(len(v) for v in rows.values())
    marginal = Counter(lv for v in rows.values() for lv in v)
    p_e = sum((marginal[lv] / total) ** 2 for lv in ORDER)
    if abs(1.0 - p_e) < 1e-12:
        return None, (
            f"Undefined: the chance term is 1.0 because every rating in this "
            f"collection read the same level. Reported as constant, not as perfect "
            f"agreement; an axis that never varies has no measured discrimination.")
    value = (p_bar - p_e) / (1.0 - p_e)
    return value, (
        f"Chance term computed from the marginal of the same {total} observations "
        f"over {len(rows)} KER(s); it carries no sampling stability at this K and is "
        f"reported for comparability only. Concordance with a KER-cluster bootstrap "
        f"is the quantity to read.")


def exact_sign_test(pairs: Sequence[tuple[str, str]]) -> dict:
    """Two-sided exact sign test for an ordinal shift between two arms.

    ``pairs`` is ``(baseline_level, replacement_level)`` per KER. Ties are
    dropped, which is the standard sign test; the direction is reported whatever
    the p-value, because a non-significant systematic direction over 20 KERs is
    still the thing a reader needs to see.
    """
    rated = [(a, b) for a, b in pairs if a in RANK and b in RANK]
    ups = sum(1 for a, b in rated if RANK[b] > RANK[a])
    downs = sum(1 for a, b in rated if RANK[b] < RANK[a])
    n = ups + downs
    p = None
    if n:
        from scipy.stats import binomtest
        p = float(binomtest(ups, n, 0.5, alternative="two-sided").pvalue)
    direction = "none" if ups == downs else ("higher" if ups > downs else "lower")
    return {"n_pairs": len(rated), "n_discordant": n, "up": ups, "down": downs,
            "p_value": p, "direction": direction,
            "ties_dropped": len(rated) - n}


def jaccard(a: Iterable, b: Iterable) -> float | None:
    sa, sb = set(a), set(b)
    if not sa and not sb:
        return None
    return len(sa & sb) / len(sa | sb)


# ── clustering ───────────────────────────────────────────────────────────────

def ker_cluster_bootstrap(
    by_ker: dict[str, Sequence[str]],
    statistic: Callable[[Sequence[str]], float | None],
    *,
    b: int = 2000,
    seed: int = 20261210,
    alpha: float = 0.05,
) -> dict:
    """Percentile interval for a pooled per-KER statistic, resampling KERs.

    ``n_clusters`` is returned and must be printed with the interval: at 4
    clusters there are 35 distinct resamples, so the endpoints sit on a coarse
    grid and are an order of magnitude, not a bound.
    """
    keys = sorted(by_ker)
    per_ker = [statistic(by_ker[k]) for k in keys]
    usable = [v for v in per_ker if v is not None]
    point = (sum(usable) / len(usable)) if usable else None
    if len(keys) < 2:
        return {"point": point, "lo": None, "hi": None, "n_clusters": len(keys),
                "b": b, "seed": seed,
                "note": "Fewer than two clusters: no interval is estimable."}
    rng = random.Random(seed)
    draws: list[float] = []
    for _ in range(b):
        vals = [statistic(by_ker[k]) for k in rng.choices(keys, k=len(keys))]
        vals = [v for v in vals if v is not None]
        if vals:
            draws.append(sum(vals) / len(vals))
    if not draws:
        return {"point": point, "lo": None, "hi": None, "n_clusters": len(keys),
                "b": b, "seed": seed, "note": "No resample yielded a value."}
    draws.sort()
    lo = draws[max(0, int(math.floor((alpha / 2) * len(draws))))]
    hi = draws[min(len(draws) - 1, int(math.ceil((1 - alpha / 2) * len(draws))) - 1)]
    note = ""
    if len(keys) <= 6:
        note = (f"{len(keys)} clusters only: the resample space is small and these "
                f"endpoints sit on a coarse grid. Read them as an order of magnitude.")
    return {"point": point, "lo": lo, "hi": hi, "n_clusters": len(keys),
            "b": b, "seed": seed, "note": note}


# ── the reporting block ──────────────────────────────────────────────────────

@dataclass
class StabilityBlock:
    """Everything an axis must publish together. No field is optional."""
    axis: str
    n_kers: int
    n_runs: int
    per_ker: dict
    pooled_concordance: dict
    pooled_modal: dict
    max_ordinal_distance: dict
    abstention_flips: dict
    not_specified_rate: dict
    parse_failure_rate: dict
    call_failure_count: int
    fleiss: dict
    constant: bool
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        from dataclasses import asdict
        return asdict(self)


def stability_block(runs: Sequence[AxisRun], *, axis: str, b: int = 2000,
                    seed: int = 20261210) -> StabilityBlock:
    """Build the per-axis block from a flat list of run outcomes."""
    by_ker_runs: dict[str, list[AxisRun]] = defaultdict(list)
    for r in runs:
        if r.axis == axis:
            by_ker_runs[r.ker_id].append(r)

    usable: dict[str, list[AxisRun]] = {
        k: [r for r in v if r.counts_toward_agreement] for k, v in by_ker_runs.items()
    }
    levels: dict[str, list[str]] = {k: [r.level for r in v] for k, v in usable.items()}
    levels = {k: v for k, v in levels.items() if v}

    per_ker = {}
    for ker, lv in sorted(levels.items()):
        mode, best = modal_level(lv)
        lo, hi = clopper_pearson(best, len(lv))
        per_ker[ker] = {
            "n": len(lv),
            "levels": list(lv),
            "modal_level": mode,
            "modal_rate": best / len(lv),
            "modal_ci": [lo, hi],
            "one_sided_lower_bound": one_sided_lower_bound(len(lv) - best, len(lv)),
            "pairwise_concordance": pairwise_concordance(lv),
            "max_ordinal_distance": max_ordinal_distance(lv),
            "abstention_flips": abstention_flips(usable[ker]),
        }

    all_runs = [r for v in by_ker_runs.values() for r in v]
    agree_runs = [r for v in usable.values() for r in v]
    ns = sum(1 for r in agree_runs if r.level == NOT_SPECIFIED)
    parse = sum(1 for r in agree_runs if r.abstention_kind == "unparseable")
    failed = sum(1 for r in all_runs if r.abstention_kind == "call_failed")
    rated_levels = {lv for v in levels.values() for lv in v if lv in RANK}
    constant = len(rated_levels) <= 1 and bool(rated_levels)

    fk, fk_note = fleiss_kappa(levels)
    notes: list[str] = []
    if constant:
        notes.append(
            f"Every rated replicate on this axis read {next(iter(rated_levels))}. "
            f"Constancy is consistent with a stable measurement and equally "
            f"consistent with an axis that returns one level for every input; this "
            f"design cannot separate the two. Report the axis as UNTESTED for "
            f"discrimination, not as the reproducible one, until a discrimination "
            f"check shows it can return something else.")
    if any(v["abstention_flips"] for v in per_ker.values()):
        notes.append(
            "At least one KER flipped between rated and abstaining across "
            "replicates. Through rollup guardrails 1 and 1b that abstains the whole "
            "indicator on that replicate, and a bare ordinal distance scores it 0.")

    ns_lo, ns_hi = clopper_pearson(ns, len(agree_runs)) if agree_runs else (None, None)
    pf_lo, pf_hi = clopper_pearson(parse, len(agree_runs)) if agree_runs else (None, None)

    return StabilityBlock(
        axis=axis,
        n_kers=len(levels),
        n_runs=len(agree_runs),
        per_ker=per_ker,
        pooled_concordance=ker_cluster_bootstrap(levels, pairwise_concordance,
                                                 b=b, seed=seed),
        pooled_modal=ker_cluster_bootstrap(levels, modal_reproduction, b=b, seed=seed),
        max_ordinal_distance={
            "max": max((v["max_ordinal_distance"] or 0) for v in per_ker.values())
            if per_ker else None,
            "per_ker": {k: v["max_ordinal_distance"] for k, v in per_ker.items()},
        },
        abstention_flips={
            "total": sum(v["abstention_flips"] for v in per_ker.values()),
            "per_ker": {k: v["abstention_flips"] for k, v in per_ker.items()},
        },
        not_specified_rate={"count": ns, "n": len(agree_runs),
                            "rate": (ns / len(agree_runs)) if agree_runs else None,
                            "ci_lo": ns_lo, "ci_hi": ns_hi},
        parse_failure_rate={"count": parse, "n": len(agree_runs),
                            "rate": (parse / len(agree_runs)) if agree_runs else None,
                            "ci_lo": pf_lo, "ci_hi": pf_hi},
        call_failure_count=failed,
        fleiss={"value": fk, "note": fk_note},
        constant=constant,
        notes=notes,
    )


# ── variance decomposition (NL-62) ───────────────────────────────────────────

def variance_components(runs: Sequence[AxisRun], *, axis: str) -> dict:
    """Split rating variance into within-run, between-run and between-KER parts.

    The identification argument, in one line: vote members inside one run read an
    identical evidence set by construction, so their spread is rating-stage
    variance with the evidence FIXED; replicate runs of the same KER differ in the
    evidence the selection handed the rating, so their spread adds extraction and
    gather; and the difference between the two is the contribution of everything
    upstream of the rating call.

    Reported on two scales, because neither alone is honest:

    * **Concordance scale**, non-parametric and primary. The probability that two
      vote members of one run agree, and the probability that two runs of one KER
      agree. Both are proportions of the published level, which is the quantity
      the acceptance criteria are written on.
    * **Ordinal rank scale**, a nested random-effects decomposition by the method
      of moments. It is reported because a variance share is what the task asks
      for, and it is reported second because it treats Low/Moderate/High as
      equally spaced, which they are not known to be.

    A run with no recorded vote members contributes to the between-run term only,
    and ``within_run.n_runs_with_votes`` says how many did. When that number is
    zero the within-run term is ``None`` and the decomposition is NOT identified:
    this is the state the 2026-10-23 records are in, and the reason NL-60 is a
    prerequisite for NL-62.
    """
    rows = [r for r in runs if r.axis == axis and r.counts_toward_agreement]
    by_ker: dict[str, list[AxisRun]] = defaultdict(list)
    for r in rows:
        by_ker[r.ker_id].append(r)

    # within-run concordance, over vote members
    within_pairs, within_same, runs_with_votes = 0, 0, 0
    for r in rows:
        members = [lv for lv in r.vote_levels if lv in RANK]
        if len(members) > 1:
            runs_with_votes += 1
            for a, b in combinations(members, 2):
                within_pairs += 1
                within_same += int(a == b)

    # between-run concordance, over runs within a KER
    between_pairs, between_same = 0, 0
    for v in by_ker.values():
        for a, b in combinations([r.level for r in v], 2):
            between_pairs += 1
            between_same += int(a == b)

    within_conc = (within_same / within_pairs) if within_pairs else None
    between_conc = (between_same / between_pairs) if between_pairs else None
    share = None
    if within_conc is not None and between_conc is not None:
        d_within, d_between = 1.0 - within_conc, 1.0 - between_conc
        share = (d_within / d_between) if d_between > 0 else None

    components = _nested_components(by_ker)
    identified = within_pairs > 0
    return {
        "axis": axis,
        "identified": identified,
        "within_run": {
            "concordance": within_conc, "n_pairs": within_pairs,
            "n_runs_with_votes": runs_with_votes,
            "meaning": "rating-stage agreement with the evidence set held fixed",
        },
        "between_run": {
            "concordance": between_conc, "n_pairs": between_pairs,
            "n_kers": len(by_ker),
            "meaning": "total run-to-run agreement; adds gather and extraction",
        },
        "disagreement_share_from_rating_stage": share,
        "rank_scale_components": components,
        "note": (
            "Identified." if identified else
            "NOT identified: no run in this collection recorded more than one vote "
            "member, so the rating stage cannot be separated from extraction. This "
            "is what NL-60 exists to fix; without it the between-run figure is the "
            "only estimable quantity and it is a sum of at least three stages."
        ),
    }


def _nested_components(by_ker: dict[str, list[AxisRun]]) -> dict:
    """Method-of-moments variance components on the ordinal rank.

    Three levels: vote member within run, run within KER, KER. Negative estimates
    are reported as ``0.0`` with a flag rather than silently clipped, because a
    negative component means the model is wrong for the data, not that the
    variance is small.
    """
    member_ss, member_df = 0.0, 0
    run_means: dict[str, list[float]] = defaultdict(list)
    for ker, runs in by_ker.items():
        for r in runs:
            members = [RANK[lv] for lv in r.vote_levels if lv in RANK]
            if members:
                m = sum(members) / len(members)
                member_ss += sum((x - m) ** 2 for x in members)
                member_df += len(members) - 1
                run_means[ker].append(m)
            elif r.level in RANK:
                run_means[ker].append(float(RANK[r.level]))
    if not run_means:
        return {"member_within_run": None, "run_within_ker": None, "between_ker": None,
                "negative_estimate": False,
                "note": "No rated observation; components are not estimable."}

    sigma_member = (member_ss / member_df) if member_df else None

    run_ss, run_df = 0.0, 0
    ker_means: list[float] = []
    for ker, means in run_means.items():
        m = sum(means) / len(means)
        ker_means.append(m)
        run_ss += sum((x - m) ** 2 for x in means)
        run_df += len(means) - 1
    sigma_run = (run_ss / run_df) if run_df else None

    grand = sum(ker_means) / len(ker_means)
    ker_ss = sum((x - grand) ** 2 for x in ker_means)
    sigma_ker = (ker_ss / (len(ker_means) - 1)) if len(ker_means) > 1 else None

    negative = any(v is not None and v < 0 for v in (sigma_member, sigma_run, sigma_ker))
    return {
        "member_within_run": sigma_member,
        "run_within_ker": sigma_run,
        "between_ker": sigma_ker,
        "df": {"member": member_df, "run": run_df,
               "ker": (len(ker_means) - 1) if len(ker_means) > 1 else 0},
        "negative_estimate": negative,
        "note": ("Rank scale treats Low, Moderate and High as equally spaced, which "
                 "is an assumption the Handbook does not make. Read the concordance "
                 "scale first."),
    }
```

#### `backend/eval/harness.py` (199 lines)

```python
"""Assemble a campaign or an arm comparison into the report the gate reads.

Two products, one set of statistics:

* :func:`campaign_report` — one arm, K KERs by n replicates, per axis. This is
  what NL-62 produces and what :mod:`backend.eval.thresholds` evaluates.
* :func:`eval_report` — two arms over the same fixtures: the deterministic
  invariance result as a pass/fail list naming every quantity that moved, then
  the sampled quantities with their signed per-axis delta and a paired interval.

The order is not cosmetic. A delta in a sampled quantity is uninterpretable while
a deterministic quantity is moving, because the two arms were then not reading the
same evidence, and the report puts the invariance result first for that reason.
"""
from __future__ import annotations

import math
import random
from collections import defaultdict
from typing import Any, Sequence

from backend.eval.arms import Arm, check_comparable
from backend.eval.frozen import ReplayOutcome, compare_invariants
from backend.eval.metrics import (
    AxisRun, exact_sign_test, modal_level, pairwise_concordance, stability_block,
    variance_components,
)


def _as_axis_runs(outcomes: Sequence[ReplayOutcome]) -> list[AxisRun]:
    return [AxisRun(ker_id=o.ker_id, axis=o.axis, run_id=o.run_id, level=o.level,
                    abstention_kind=o.abstention_kind, vote_levels=o.vote_levels,
                    arm=o.arm_id)
            for o in outcomes]


def _levels_by_ker(runs: Sequence[AxisRun], axis: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = defaultdict(list)
    for r in runs:
        if r.axis == axis and r.counts_toward_agreement:
            out[r.ker_id].append(r.level)
    return dict(out)


def paired_concordance_delta(base: dict[str, list[str]], new: dict[str, list[str]],
                             *, b: int = 2000, seed: int = 20261210,
                             alpha: float = 0.05) -> dict:
    """KER-cluster bootstrap on the PAIRED difference in concordance.

    Paired, because the two arms run the same KERs: the between-KER variance is
    common to both and differencing within a KER removes it. An unpaired interval
    over the same data is wider for no reason and would make C2 harder to pass
    than its margin says.
    """
    keys = sorted(set(base) & set(new))
    if len(keys) < 2:
        return {"point": None, "lo": None, "hi": None, "n_clusters": len(keys),
                "note": "fewer than two shared KERs: no paired interval is estimable."}

    def delta(ks: Sequence[str]) -> float | None:
        diffs = []
        for k in ks:
            a, bb = pairwise_concordance(base[k]), pairwise_concordance(new[k])
            if a is not None and bb is not None:
                diffs.append(bb - a)
        return (sum(diffs) / len(diffs)) if diffs else None

    point = delta(keys)
    rng = random.Random(seed)
    draws = []
    for _ in range(b):
        d = delta(rng.choices(keys, k=len(keys)))
        if d is not None:
            draws.append(d)
    if not draws:
        return {"point": point, "lo": None, "hi": None, "n_clusters": len(keys)}
    draws.sort()
    lo = draws[max(0, int(math.floor((alpha / 2) * len(draws))))]
    hi = draws[min(len(draws) - 1, int(math.ceil((1 - alpha / 2) * len(draws))) - 1)]
    return {"point": point, "lo": lo, "hi": hi, "n_clusters": len(keys),
            "b": b, "seed": seed}


def campaign_report(outcomes: Sequence[ReplayOutcome], *, arm: Arm | None = None,
                    axes: Sequence[str] | None = None, b: int = 2000,
                    seed: int = 20261210, cost: dict | None = None) -> dict:
    """One arm's measurement, in the shape the threshold checker consumes."""
    runs = _as_axis_runs(outcomes)
    axis_list = list(axes) if axes else sorted({r.axis for r in runs})
    report: dict = {
        "arm": (arm.triple if arm else None),
        "arm_id": (arm.arm_id if arm else None),
        "n_outcomes": len(runs),
        "axes": {},
        "variance": {},
        "cost": cost or {},
    }
    for axis in axis_list:
        block = stability_block(runs, axis=axis, b=b, seed=seed)
        report["axes"][axis] = block.to_dict()
        report["variance"][axis] = variance_components(runs, axis=axis)
    return report


def eval_report(*, arm_a: Arm, arm_b: Arm,
                outcomes_a: Sequence[ReplayOutcome],
                outcomes_b: Sequence[ReplayOutcome],
                invariants_a: dict[str, dict], invariants_b: dict[str, dict],
                k: int, fixtures: Sequence[Any],
                b: int = 2000, seed: int = 20261210,
                cost_a: dict | None = None, cost_b: dict | None = None) -> dict:
    """The LLM-07 before/after report over a shared fixture set."""
    check_comparable(arm_a, arm_b)

    moved: list[dict] = []
    for fixture_id in sorted(set(invariants_a) | set(invariants_b)):
        if fixture_id not in invariants_a or fixture_id not in invariants_b:
            moved.append({"fixture": fixture_id, "quantity": "fixture presence",
                          "arm_a": fixture_id in invariants_a,
                          "arm_b": fixture_id in invariants_b})
            continue
        for item in compare_invariants(invariants_a[fixture_id],
                                       invariants_b[fixture_id]):
            moved.append({"fixture": fixture_id, **item})

    runs_a, runs_b = _as_axis_runs(outcomes_a), _as_axis_runs(outcomes_b)
    axis_list = sorted({r.axis for r in runs_a} | {r.axis for r in runs_b})

    per_axis: dict[str, dict] = {}
    sign: dict[str, dict] = {}
    for axis in axis_list:
        la, lb = _levels_by_ker(runs_a, axis), _levels_by_ker(runs_b, axis)
        block_a = stability_block(runs_a, axis=axis, b=b, seed=seed).to_dict()
        block_b = stability_block(runs_b, axis=axis, b=b, seed=seed).to_dict()
        delta = paired_concordance_delta(la, lb, b=b, seed=seed)
        pairs = []
        for ker in sorted(set(la) & set(lb)):
            ma, _ = modal_level(la[ker])
            mb, _ = modal_level(lb[ker])
            if ma and mb:
                pairs.append((ma, mb))
        sign[axis] = exact_sign_test(pairs)
        per_axis[axis] = {
            "arm_a": block_a, "arm_b": block_b,
            "delta_concordance": {
                "point": _sub(block_b["pooled_concordance"].get("point"),
                              block_a["pooled_concordance"].get("point")),
                "paired_ci": delta},
            "delta_modal": {
                "point": _sub(block_b["pooled_modal"].get("point"),
                              block_a["pooled_modal"].get("point"))},
            "max_ordinal_distance": {"arm_a": block_a["max_ordinal_distance"],
                                     "arm_b": block_b["max_ordinal_distance"]},
            "abstention_flips": {"arm_a": block_a["abstention_flips"]["total"],
                                 "arm_b": block_b["abstention_flips"]["total"]},
            "sign_test": sign[axis],
        }

    return {
        "schema": "ponder.eval_report/1",
        "arms": {"A": {"id": arm_a.arm_id, **arm_a.triple},
                 "B": {"id": arm_b.arm_id, **arm_b.triple}},
        "N_fixtures": len(fixtures),
        "fixtures": [getattr(f, "fixture_id", str(f)) for f in fixtures],
        "k": k,
        "deterministic_invariance": {
            "passed": not moved,
            "moved": moved,
            "checked": list(sorted({m["quantity"] for m in moved})) or "all equal",
            "read_this_first": (
                "A delta in a sampled quantity is uninterpretable while a "
                "deterministic quantity is moving: the two arms were not reading "
                "the same evidence."),
        },
        "axes": per_axis,
        "sign_test": sign,
        "cost": {"arm_a": cost_a or {}, "arm_b": cost_b or {}},
        "summary": _summary(per_axis, moved),
    }


def _sub(a: float | None, b: float | None) -> float | None:
    return None if a is None or b is None else a - b


def _summary(per_axis: dict, moved: list[dict]) -> dict:
    """The three largest changes, each with the axis it is on."""
    ranked = sorted(
        ((axis, v["delta_concordance"]["point"]) for axis, v in per_axis.items()
         if v["delta_concordance"]["point"] is not None),
        key=lambda t: abs(t[1]), reverse=True)
    return {
        "invariants_moved": len(moved),
        "largest_changes": [
            {"axis": axis, "delta_concordance": value,
             "direction": "arm B more reproducible" if value > 0
                          else ("arm B less reproducible" if value < 0 else "no change")}
            for axis, value in ranked[:3]],
    }
```

#### `backend/eval/thresholds.py` (257 lines)

```python
"""Pre-committed acceptance criteria, and the rule that they fail closed.

The defect this replaces. OD-53's rating clause reads "no lower than the
baseline's own replicate agreement". It has three faults and all three are
structural rather than numerical:

1. the comparator is estimated from the same campaign the test uses, so the
   threshold moves with the data and no number can be committed in advance —
   which the plan's own rule requires;
2. the incentive runs backwards, because a noisier baseline lowers the bar, so a
   replacement is easiest to accept exactly when the thing it replaces is worst;
3. it conflates test-retest reproducibility of one arm with agreement between
   arms. A replacement can reproduce itself perfectly, disagree with the baseline
   on every KER, and pass.

The replacement is four criteria. C1 is absolute and is the one that stops two
equally unreproducible arms from both passing. C2 is non-inferiority against a
number MEASURED FIRST and written into the file before the replacement runs. C3
is a direction test. C4 is the instrument-failure ceiling.

Fail closed is not a style choice. A criterion whose slice is thinner than its
stated minimum returns ``False`` with a reason, never ``True`` and never
``None``: an arm accepted on a slice that was too thin to test is an arm accepted
on no evidence.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SCHEMA = "ponder.rating_thresholds/1"

#: Written into the file as a named blank until the baseline campaign fills it.
#: A literal ``null`` would be read as "no constraint"; this is read as "not
#: measured yet", and the checker refuses to evaluate C2 against it.
UNMEASURED = "UNMEASURED"


class ThresholdError(Exception):
    """The threshold file cannot be used as a gate."""


@dataclass
class CriterionResult:
    id: str
    name: str
    passed: bool
    value: Any
    threshold: Any
    reason: str
    slice_n: int = 0
    slice_minimum: int = 0

    def to_dict(self) -> dict:
        from dataclasses import asdict
        return asdict(self)


@dataclass
class GateResult:
    passed: bool
    criteria: list[CriterionResult] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"passed": self.passed,
                "criteria": [c.to_dict() for c in self.criteria],
                "notes": list(self.notes)}


def load(path: Path | str) -> dict:
    spec = json.loads(Path(path).read_text())
    if spec.get("schema") != SCHEMA:
        raise ThresholdError(
            f"{path} carries schema {spec.get('schema')!r}, expected {SCHEMA!r}.")
    for key in ("estimand", "design", "criteria", "stopping_rule"):
        if key not in spec:
            raise ThresholdError(f"{path} has no {key!r} section. A threshold file "
                                 f"without it is not a pre-registration.")
    return spec


def evaluate(spec: dict, measurement: dict, *, arm: str = "replacement") -> GateResult:
    """Apply the four criteria to one campaign's measurement.

    ``measurement`` is the shape :func:`backend.eval.harness.campaign_report`
    writes: ``{"axes": {axis: {...stability block...}}, "baseline": {...}}``.
    """
    criteria: list[CriterionResult] = []
    notes: list[str] = []
    design = spec["design"]
    c = spec["criteria"]
    min_kers = int(design.get("K_minimum", 0))
    min_runs = int(design.get("n_minimum_per_ker", 0))

    axes = measurement.get("axes") or {}
    if not axes:
        return GateResult(passed=False, criteria=[], notes=[
            "No axis was measured. The gate fails closed: an arm with no "
            "measurement is not an arm that passed."])

    for axis, block in sorted(axes.items()):
        n_kers = int(block.get("n_kers") or 0)
        thin = n_kers < min_kers
        per_ker = block.get("per_ker") or {}
        thin_kers = [k for k, v in per_ker.items() if int(v.get("n", 0)) < min_runs]

        # ── C1, absolute reproducibility floor ───────────────────────────────
        floor = float(c["C1"]["lower_bound_at_least"])
        lo = (block.get("pooled_concordance") or {}).get("lo")
        if thin or thin_kers:
            criteria.append(CriterionResult(
                id=f"C1[{axis}]", name=c["C1"]["name"], passed=False, value=lo,
                threshold=floor, slice_n=n_kers, slice_minimum=min_kers,
                reason=(f"FAIL CLOSED: {n_kers} KER(s) against a minimum of "
                        f"{min_kers}" + (f"; {len(thin_kers)} KER(s) below "
                        f"{min_runs} runs" if thin_kers else "") +
                        ". A slice too thin to test is not a slice that passed.")))
        elif lo is None:
            criteria.append(CriterionResult(
                id=f"C1[{axis}]", name=c["C1"]["name"], passed=False, value=None,
                threshold=floor, slice_n=n_kers, slice_minimum=min_kers,
                reason="FAIL CLOSED: no interval was estimable. Undefined is not a pass."))
        else:
            criteria.append(CriterionResult(
                id=f"C1[{axis}]", name=c["C1"]["name"], passed=bool(lo >= floor),
                value=lo, threshold=floor, slice_n=n_kers, slice_minimum=min_kers,
                reason=(f"lower bound of the 95% KER-cluster-bootstrap interval on "
                        f"pairwise concordance is {lo:.3f}, floor {floor:.2f}.")))
        if block.get("constant"):
            notes.append(
                f"{axis} was constant across every rated replicate. C1 can pass on "
                f"an axis that returns one level for every input; the discrimination "
                f"check in the protocol, not C1, is what rules that out.")

        # ── C2, non-inferiority against a locked baseline ────────────────────
        margin = float(c["C2"]["margin"])
        base = (spec.get("baseline") or {}).get(axis, {}).get("concordance", UNMEASURED)
        point = (block.get("pooled_concordance") or {}).get("point")
        if arm == "baseline":
            # The baseline arm is not asked to beat itself. It is still subject to
            # C1: an absolute floor that only a replacement had to clear would let
            # the first arm set the standard by being the first arm.
            criteria.append(CriterionResult(
                id=f"C2[{axis}]", name=c["C2"]["name"], passed=True, value=point,
                threshold=base, slice_n=n_kers, slice_minimum=min_kers,
                reason="not applicable: this arm IS the baseline."))
        elif base == UNMEASURED or base is None:
            criteria.append(CriterionResult(
                id=f"C2[{axis}]", name=c["C2"]["name"], passed=False, value=point,
                threshold=f"baseline {UNMEASURED}", slice_n=n_kers,
                slice_minimum=min_kers,
                reason=("FAIL CLOSED: the baseline number for this axis is a named "
                        "blank. C2 compares against a number measured and LOCKED "
                        "before this arm ran; there is nothing to compare to.")))
        elif point is None or thin or thin_kers:
            criteria.append(CriterionResult(
                id=f"C2[{axis}]", name=c["C2"]["name"], passed=False, value=point,
                threshold=base, slice_n=n_kers, slice_minimum=min_kers,
                reason="FAIL CLOSED: the slice is below its minimum or no point "
                       "estimate was returned."))
        else:
            delta = point - float(base)
            diff_lo = (block.get("paired_delta") or {}).get("lo")
            if diff_lo is None:
                criteria.append(CriterionResult(
                    id=f"C2[{axis}]", name=c["C2"]["name"], passed=False, value=delta,
                    threshold=-margin, slice_n=n_kers, slice_minimum=min_kers,
                    reason=("FAIL CLOSED: C2 is a TOST on the paired cluster-bootstrap "
                            "difference and no paired difference interval was supplied. "
                            "A point delta is not a non-inferiority test.")))
            else:
                criteria.append(CriterionResult(
                    id=f"C2[{axis}]", name=c["C2"]["name"],
                    passed=bool(diff_lo > -margin), value=delta, threshold=-margin,
                    slice_n=n_kers, slice_minimum=min_kers,
                    reason=(f"paired delta {delta:+.3f}, lower bound {diff_lo:+.3f}, "
                            f"margin {-margin:+.2f}.")))

        # ── C4 is NOT evaluated per axis. See below. ─────────────────────────

    # ── C3, ordinal shift, over all axes at once ─────────────────────────────
    sign = measurement.get("sign_test") or {}
    alpha = float(c["C3"]["alpha"])
    if not sign:
        criteria.append(CriterionResult(
            id="C3", name=c["C3"]["name"], passed=False, value=None, threshold=alpha,
            reason="FAIL CLOSED: no sign test was supplied. C3 is not optional."))
    else:
        for axis, result in sorted(sign.items()):
            p = result.get("p_value")
            if p is None:
                criteria.append(CriterionResult(
                    id=f"C3[{axis}]", name=c["C3"]["name"], passed=True, value=None,
                    threshold=alpha,
                    reason=(f"no discordant pair over {result.get('n_pairs')} KER(s): "
                            f"no shift to test. Direction "
                            f"{result.get('direction')}.")))
            else:
                criteria.append(CriterionResult(
                    id=f"C3[{axis}]", name=c["C3"]["name"], passed=bool(p >= alpha),
                    value=p, threshold=alpha,
                    reason=(f"exact two-sided sign test p = {p:.4f} over "
                            f"{result.get('n_discordant')} discordant pair(s); "
                            f"direction {result.get('direction')} "
                            f"({result.get('up')} up, {result.get('down')} down). "
                            f"The direction is reported whatever the p-value.")))

    # ── C4, instrument failure, POOLED over axes ─────────────────────────────
    #
    # A parse failure is a property of the verdict CALL, not of the axis: all
    # three axes go through one call path and one reply parser. Evaluating the
    # ceiling per axis also makes it unattainable at the committed design — at
    # K=20 and n=5 an axis has 100 observations, and even ZERO failures leave an
    # exact upper bound of 0.036, above the stated 0.03. Pooled over three axes
    # the same campaign has 300 observations, where zero failures bound at 0.012
    # and two at 0.024. So the ceiling is applied once, to the pooled rate, and
    # the per-axis rates are reported beside it as context.
    ceiling = float(c["C4"]["parse_failure_rate_at_most"])
    upper = float(c["C4"]["parse_failure_upper_bound_at_most"])
    pooled_k = sum(int((b.get("parse_failure_rate") or {}).get("count") or 0)
                   for b in axes.values())
    pooled_n = sum(int((b.get("parse_failure_rate") or {}).get("n") or 0)
                   for b in axes.values())
    if pooled_n == 0:
        criteria.append(CriterionResult(
            id="C4", name=c["C4"]["name"], passed=False, value=None,
            threshold=ceiling, slice_n=0, slice_minimum=min_kers * min_runs * len(axes),
            reason="FAIL CLOSED: no rating observation carried a parse-failure "
                   "record. An unmeasured failure rate is not a zero failure rate."))
    else:
        from backend.eval.metrics import clopper_pearson
        rate = pooled_k / pooled_n
        hi = clopper_pearson(pooled_k, pooled_n)[1]
        expected_n = min_kers * min_runs * len(axes)
        thin = pooled_n < expected_n
        passed = (not thin) and rate <= ceiling and hi <= upper
        criteria.append(CriterionResult(
            id="C4", name=c["C4"]["name"], passed=bool(passed), value=rate,
            threshold=ceiling, slice_n=pooled_n, slice_minimum=expected_n,
            reason=(("FAIL CLOSED: " if thin else "") +
                    f"{pooled_k} parse failure(s) in {pooled_n} rating(s), rate "
                    f"{rate:.4f} (ceiling {ceiling:.3f}), upper 95% bound {hi:.4f} "
                    f"(ceiling {upper:.3f})" +
                    (f"; {pooled_n} observations against an expected {expected_n}."
                     if thin else "."))))
        notes.append(
            "Per-axis parse-failure rates: " + ", ".join(
                f"{a} {((b.get('parse_failure_rate') or {}).get('count') or 0)}"
                f"/{((b.get('parse_failure_rate') or {}).get('n') or 0)}"
                for a, b in sorted(axes.items())) +
            ". The ceiling is applied to the pooled rate; these are context.")

    return GateResult(passed=all(c.passed for c in criteria), criteria=criteria,
                      notes=notes)
```

#### `backend/benchmark/agreement.py` (455 lines)

```python
"""Agreement statistics for Ponder's benchmark arms, with the scale taken seriously.

Four decisions are made here once, so no caller re-decides them:

**``Not Specified`` has no ordinal position.** ``confidence-level-type`` enumerates
High, Moderate, Low and Not Specified (`schema/aop-wiki.xsd:181-188`), and Ponder's
own vote module ranks only the first three (`rating_vote.py:36`). A weighted
coefficient needs a distance between every pair of categories, and there is no
defensible distance from Not Specified to Low. Every ordinal statistic here is
computed over the rated levels only; the Not Specified rate is returned beside it
as its own proportion. This is what makes ``kappa`` identical on a table with
Not Specified rows and on the same table with them removed.

**A coefficient is never returned alone.** :func:`agreement_block` returns the
marginals, the confusion matrix, raw agreement, the weighted coefficient, Gwet's
AC2, the mean signed ordinal difference and — for a two-rater table — Bowker's
test of marginal homogeneity. A rater that answers one level for every item scores
raw agreement 0.52 and AC2 0.56 against the endorsed quantitative-understanding
marginal while carrying no information; the block is what makes that visible.

**Items are clustered.** The same KER is graded by several AOPs, and the same KER
is run several times. Both make gradings within a KER dependent, so every interval
here comes from a bootstrap that resamples KERs, never rows.

**Undefined is returned as None, never as a number.** Kappa on a constant axis is
0/0. The quantitative-understanding axis read Low in 20 of 20 archived Ponder runs,
so this is the live case, not a corner one.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from itertools import combinations
from typing import Callable, Iterable, Sequence

#: The rated levels, low to high. ``Not Specified`` is deliberately absent.
ORDER: tuple[str, ...] = ("Low", "Moderate", "High")
RANK: dict[str, int] = {level: i for i, level in enumerate(ORDER)}
NOT_SPECIFIED = "Not Specified"


# ── distance metrics ─────────────────────────────────────────────────────────

def linear_weight(a: str, b: str) -> float:
    """Disagreement in ordinal steps, scaled to [0, 1]."""
    return abs(RANK[a] - RANK[b]) / (len(ORDER) - 1)


def quadratic_weight(a: str, b: str) -> float:
    return (abs(RANK[a] - RANK[b]) / (len(ORDER) - 1)) ** 2


def identity_weight(a: str, b: str) -> float:
    return 0.0 if a == b else 1.0


WEIGHTS: dict[str, Callable[[str, str], float]] = {
    "linear": linear_weight,
    "quadratic": quadratic_weight,
    "identity": identity_weight,
}


# ── the data shape ───────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Grading:
    """One rating of one item by one rater.

    ``cluster`` is the unit intervals are resampled over — a KER id for the
    reference-consistency reading, a KER id for a replicate campaign. ``item`` is
    what the raters are agreeing about. For the reference's internal consistency
    the two coincide; for a benchmark against Ponder they do not, because an
    (AOP, KER) slot is the item and the KER is the cluster.
    """
    item: str
    rater: str
    level: str
    cluster: str = ""

    @property
    def cluster_key(self) -> str:
        return self.cluster or self.item


#: How ``Not Specified`` is removed before an ordinal statistic is computed.
#:
#: ``"item"`` drops every grading of an item where ANY rater answered Not
#: Specified. This is the policy for a two-rater benchmark, and it is what makes
#: the coefficient on a table containing Not Specified identical to the
#: coefficient on the same table with those rows removed: dropping only the
#: abstaining grading would leave its partner behind and move the marginal.
#:
#: ``"grading"`` drops the abstaining grading and keeps the rest of the item.
#: This is the policy for a reference-consistency reading, where the number of
#: raters per item already varies and an item graded by four AOPs, one of which
#: abstained, still carries three comparable judgements.
NS_POLICY_ITEM = "item"
NS_POLICY_GRADING = "grading"


def _rated(gradings: Iterable[Grading],
           ns_policy: str = NS_POLICY_ITEM) -> list[Grading]:
    gradings = list(gradings)
    if ns_policy == NS_POLICY_ITEM:
        tainted = {g.item for g in gradings if g.level not in RANK}
        return [g for g in gradings if g.item not in tainted]
    return [g for g in gradings if g.level in RANK]


def not_specified_rate(gradings: Sequence[Grading]) -> tuple[int, int]:
    """``(count, denominator)`` of gradings on the unpositioned level."""
    total = len(gradings)
    return sum(1 for g in gradings if g.level == NOT_SPECIFIED), total


# ── coefficients ─────────────────────────────────────────────────────────────

def _within_item_pairs(gradings: Sequence[Grading]) -> list[tuple[str, str]]:
    by_item: dict[str, list[str]] = defaultdict(list)
    for g in gradings:
        by_item[g.item].append(g.level)
    pairs: list[tuple[str, str]] = []
    for levels in by_item.values():
        pairs.extend(combinations(levels, 2))
    return pairs


def raw_agreement(gradings: Sequence[Grading], *,
                  ns_policy: str = NS_POLICY_ITEM) -> float | None:
    """Fraction of within-item pairs that landed on the same level."""
    pairs = _within_item_pairs(_rated(gradings, ns_policy))
    if not pairs:
        return None
    return sum(1 for a, b in pairs if a == b) / len(pairs)


def weighted_kappa(gradings: Sequence[Grading], *, weights: str = "linear",
                   ns_policy: str = NS_POLICY_ITEM) -> float | None:
    """Fleiss-type generalised weighted kappa, variable raters per item.

    Observed disagreement is the mean weight over within-item pairs; expected
    disagreement is the mean weight over the pooled marginal product. Returns
    ``None`` when expected disagreement is zero, which is what a constant column
    produces: 0/0 is not 1.0 and must not be rendered as agreement.
    """
    w = WEIGHTS[weights]
    rated = _rated(gradings, ns_policy)
    pairs = _within_item_pairs(rated)
    if not pairs:
        return None
    observed = sum(w(a, b) for a, b in pairs) / len(pairs)
    marginal = Counter(g.level for g in rated)
    n = sum(marginal.values())
    expected = sum(
        (marginal[a] / n) * (marginal[b] / n) * w(a, b)
        for a in ORDER for b in ORDER
    )
    if expected <= 0:
        return None
    return 1.0 - observed / expected


def krippendorff_alpha(gradings: Sequence[Grading], *, metric: str = "ordinal",
                       ns_policy: str = NS_POLICY_ITEM) -> float | None:
    """Krippendorff's alpha with the ordinal or the nominal metric.

    The ordinal metric spaces the levels by the marginal counts between them
    (Krippendorff 2004, §11.3.2), so it is not the same quantity as a linear
    weighted kappa and the two are reported side by side rather than swapped.
    """
    rated = _rated(gradings, ns_policy)
    by_item: dict[str, list[str]] = defaultdict(list)
    for g in rated:
        by_item[g.item].append(g.level)
    units = {k: v for k, v in by_item.items() if len(v) > 1}
    if not units:
        return None
    marginal = Counter(level for levels in units.values() for level in levels)
    n = sum(marginal.values())
    if n < 2:
        return None

    if metric == "nominal":
        def delta(a: str, b: str) -> float:
            return 0.0 if a == b else 1.0
    elif metric == "ordinal":
        def delta(a: str, b: str) -> float:
            lo, hi = sorted((RANK[a], RANK[b]))
            between = sum(marginal[ORDER[g]] for g in range(lo, hi + 1))
            return (between - (marginal[a] + marginal[b]) / 2.0) ** 2
    else:  # pragma: no cover - guarded by the caller
        raise ValueError(f"unknown metric {metric!r}")

    observed = 0.0
    for levels in units.values():
        m = len(levels)
        observed += sum(delta(a, b) for a, b in combinations(levels, 2)) * (2.0 / (m - 1))
    observed /= n
    expected = sum(
        marginal[a] * marginal[b] * delta(a, b)
        for a, b in combinations(ORDER, 2)
    ) * 2.0 / (n * (n - 1))
    if expected <= 0:
        return None
    return 1.0 - observed / expected


def gwet_ac2(gradings: Sequence[Grading], *, weights: str = "linear",
             ns_policy: str = NS_POLICY_ITEM) -> float | None:
    """Gwet's AC2. Reported because the project proposed it, never alone.

    Its chance term is deliberately insensitive to marginal skew, which is the
    property that makes a constant rater score moderately. The block this is
    returned inside carries the marginals that expose that.
    """
    w = WEIGHTS[weights]
    rated = _rated(gradings, ns_policy)
    pairs = _within_item_pairs(rated)
    if not pairs:
        return None
    observed = sum(1.0 - w(a, b) for a, b in pairs) / len(pairs)
    marginal = Counter(g.level for g in rated)
    n = sum(marginal.values())
    q = len(ORDER)
    pi = {level: marginal[level] / n for level in ORDER}
    tw = sum(1.0 - w(a, b) for a in ORDER for b in ORDER) / (q * q)
    chance = tw * sum(pi[level] * (1.0 - pi[level]) for level in ORDER) / (q - 1)
    if chance >= 1.0:
        return None
    return (observed - chance) / (1.0 - chance)


def mean_signed_difference(gradings: Sequence[Grading], *, rater_a: str,
                           rater_b: str) -> float | None:
    """Mean ordinal steps by which ``rater_b`` sits above ``rater_a``.

    A coefficient is symmetric and cannot show direction. This can, and it is the
    quantity that distinguishes "disagrees" from "systematically higher".
    """
    by_item: dict[str, dict[str, str]] = defaultdict(dict)
    for g in _rated(gradings):
        by_item[g.item][g.rater] = g.level
    diffs = [
        RANK[v[rater_b]] - RANK[v[rater_a]]
        for v in by_item.values() if rater_a in v and rater_b in v
    ]
    if not diffs:
        return None
    return sum(diffs) / len(diffs)


def confusion_matrix(gradings: Sequence[Grading], *, rater_a: str,
                     rater_b: str) -> dict[str, dict[str, int]]:
    by_item: dict[str, dict[str, str]] = defaultdict(dict)
    for g in gradings:
        by_item[g.item][g.rater] = g.level
    levels = list(ORDER) + [NOT_SPECIFIED]
    matrix = {a: {b: 0 for b in levels} for a in levels}
    for v in by_item.values():
        if rater_a in v and rater_b in v:
            matrix.setdefault(v[rater_a], {}).setdefault(v[rater_b], 0)
            matrix[v[rater_a]][v[rater_b]] += 1
    return matrix


def bowker_symmetry(gradings: Sequence[Grading], *, rater_a: str,
                    rater_b: str) -> dict[str, float | int | None]:
    """Bowker's test of marginal homogeneity on a two-rater table.

    Only meaningful when exactly two raters grade each item, which is the
    benchmark shape (reference against Ponder) and not the reference-consistency
    shape (a variable number of AOPs per KER).
    """
    matrix = confusion_matrix(gradings, rater_a=rater_a, rater_b=rater_b)
    levels = [lv for lv in list(ORDER) + [NOT_SPECIFIED]]
    stat = 0.0
    df = 0
    for a, b in combinations(levels, 2):
        n_ab = matrix.get(a, {}).get(b, 0)
        n_ba = matrix.get(b, {}).get(a, 0)
        if n_ab + n_ba == 0:
            continue
        stat += (n_ab - n_ba) ** 2 / (n_ab + n_ba)
        df += 1
    if df == 0:
        return {"statistic": None, "df": 0, "p_value": None}
    try:
        from scipy.stats import chi2
        p = float(chi2.sf(stat, df))
    except Exception:                      # pragma: no cover - scipy is a hard dep
        p = None
    return {"statistic": stat, "df": df, "p_value": p}


# ── intervals ────────────────────────────────────────────────────────────────

def clopper_pearson(k: int, n: int, *, alpha: float = 0.05) -> tuple[float, float]:
    """Exact binomial interval. Used for proportions over independent units only."""
    if n == 0:
        return (0.0, 1.0)
    from scipy.stats import beta
    lo = 0.0 if k == 0 else float(beta.ppf(alpha / 2, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(1 - alpha / 2, k + 1, n - k))
    return lo, hi


def cluster_bootstrap(
    gradings: Sequence[Grading],
    statistic: Callable[[Sequence[Grading]], float | None],
    *,
    b: int = 2000,
    seed: int = 20261210,
    alpha: float = 0.05,
) -> dict[str, float | int | None]:
    """Percentile interval from resampling CLUSTERS with replacement.

    Resampling rows would treat several gradings of the same KER as independent
    and return an interval that is too narrow. ``n_clusters`` is returned because
    with few clusters the resample space is small and the endpoints sit on a
    coarse grid: at 4 clusters there are 35 distinct resamples, and the interval
    should be read as an order of magnitude, not a bound.
    """
    import random

    by_cluster: dict[str, list[Grading]] = defaultdict(list)
    for g in gradings:
        by_cluster[g.cluster_key].append(g)
    keys = sorted(by_cluster)
    point = statistic(gradings)
    if not keys:
        return {"point": point, "lo": None, "hi": None, "n_clusters": 0,
                "b": b, "seed": seed, "n_resamples_ok": 0}
    rng = random.Random(seed)
    draws: list[float] = []
    for _ in range(b):
        sample: list[Grading] = []
        for j, key in enumerate(rng.choices(keys, k=len(keys))):
            # Re-key the duplicate so a cluster drawn twice contributes two
            # independent items rather than collapsing into one.
            for g in by_cluster[key]:
                sample.append(Grading(item=f"{g.item}#{j}", rater=g.rater,
                                      level=g.level, cluster=f"{key}#{j}"))
        value = statistic(sample)
        if value is not None and not math.isnan(value):
            draws.append(value)
    if not draws:
        return {"point": point, "lo": None, "hi": None, "n_clusters": len(keys),
                "b": b, "seed": seed, "n_resamples_ok": 0}
    draws.sort()
    lo = draws[max(0, int(math.floor((alpha / 2) * len(draws))))]
    hi = draws[min(len(draws) - 1, int(math.ceil((1 - alpha / 2) * len(draws))) - 1)]
    return {"point": point, "lo": lo, "hi": hi, "n_clusters": len(keys),
            "b": b, "seed": seed, "n_resamples_ok": len(draws)}


# ── the block ────────────────────────────────────────────────────────────────

@dataclass
class AgreementBlock:
    """Everything that must be published together. Never a coefficient alone."""
    n_gradings: int
    n_items: int
    n_clusters: int
    n_pairs: int
    marginals: dict[str, int]
    marginals_by_rater: dict[str, dict[str, int]]
    raw_agreement: float | None
    kappa_linear: float | None
    kappa_linear_ci: dict
    krippendorff_ordinal: float | None
    gwet_ac2: float | None
    not_specified: dict[str, float | int]
    confusion: dict = field(default_factory=dict)
    mean_signed_difference: float | None = None
    bowker: dict = field(default_factory=dict)
    degenerate_rater: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        from dataclasses import asdict
        return asdict(self)


def agreement_block(
    gradings: Sequence[Grading],
    *,
    rater_a: str | None = None,
    rater_b: str | None = None,
    b: int = 2000,
    seed: int = 20261210,
    ns_policy: str = NS_POLICY_ITEM,
) -> AgreementBlock:
    """Compute the full reporting block for one field.

    ``rater_a``/``rater_b`` turn on the two-rater extras (confusion matrix, signed
    difference, Bowker). Leave them unset for a reference-consistency reading,
    where the number of raters per item varies.
    """
    rated = _rated(gradings, ns_policy)
    ns_count, ns_total = not_specified_rate(gradings)
    ns_lo, ns_hi = clopper_pearson(ns_count, ns_total) if ns_total else (None, None)
    marginals_by_rater: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for g in gradings:
        marginals_by_rater[g.rater][g.level] += 1
    degenerate = [
        rater for rater, counts in marginals_by_rater.items()
        if len([lv for lv, n in counts.items() if n and lv in RANK]) == 1
        and sum(n for lv, n in counts.items() if lv in RANK) > 1
    ]
    notes: list[str] = []
    if degenerate:
        notes.append(
            "A rater answered one rated level for every item it graded "
            f"({', '.join(sorted(degenerate))}). Its coefficients are not evidence of "
            "concordance: a constant rater carries no information, and the criterion "
            "must fail on the marginals whatever the coefficient says."
        )
    if ns_count:
        notes.append(
            f"{ns_count} of {ns_total} gradings read Not Specified. That level has no "
            "ordinal position, so it is excluded from every coefficient here and "
            f"reported as its own rate (deletion policy: {ns_policy})."
        )

    block = AgreementBlock(
        n_gradings=len(gradings),
        n_items=len({g.item for g in gradings}),
        n_clusters=len({g.cluster_key for g in gradings}),
        n_pairs=len(_within_item_pairs(rated)),
        marginals=dict(Counter(g.level for g in gradings)),
        marginals_by_rater={r: dict(c) for r, c in marginals_by_rater.items()},
        raw_agreement=raw_agreement(gradings, ns_policy=ns_policy),
        kappa_linear=weighted_kappa(gradings, weights="linear",
                                    ns_policy=ns_policy),
        kappa_linear_ci=cluster_bootstrap(
            gradings,
            lambda gs: weighted_kappa(gs, weights="linear", ns_policy=ns_policy),
            b=b, seed=seed),
        krippendorff_ordinal=krippendorff_alpha(gradings, metric="ordinal",
                                                ns_policy=ns_policy),
        gwet_ac2=gwet_ac2(gradings, weights="linear", ns_policy=ns_policy),
        not_specified={"count": ns_count, "n": ns_total,
                       "rate": (ns_count / ns_total) if ns_total else None,
                       "ci_lo": ns_lo, "ci_hi": ns_hi},
        degenerate_rater=sorted(degenerate),
        notes=notes,
    )
    if rater_a and rater_b:
        block.confusion = confusion_matrix(gradings, rater_a=rater_a, rater_b=rater_b)
        block.mean_signed_difference = mean_signed_difference(
            gradings, rater_a=rater_a, rater_b=rater_b)
        block.bowker = bowker_symmetry(gradings, rater_a=rater_a, rater_b=rater_b)
    return block
```

#### `backend/benchmark/reference_reader.py` (140 lines)

```python
"""Read the graded reference out of the pinned AOP-Wiki snapshot.

What the AOP-Wiki publishes as a GRADE, and what it publishes as prose, is the
fact this module exists to enforce. `schema/aop-wiki.xsd:385-386` types
``biological-plausibility`` and ``emperical-support-linkage`` as ``xs:string``;
`:507-508` types ``evidence`` and ``quantitative-understanding-value`` as
``confidence-level-type``. So a graded reference exists for the integrated
``evidence`` value and for quantitative understanding, and does NOT exist for the
two axes a benchmark would most like to compare. Any comparison of those two axes
needs a human arm.

The grade is a property of the relationship **within an AOP**, not of the
relationship. The same KER graded by two endorsed AOPs can carry two different
grades, and in this snapshot it often does. The unit returned here is therefore
one ``(AOP, KER, field)`` grading, with the KER carried as the clustering
variable.
"""
from __future__ import annotations

import hashlib
import os
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

_NS = {"a": "http://www.aopkb.org/aop-xml"}

#: The two fields the snapshot publishes as a graded confidence level.
GRADED_FIELDS: tuple[str, ...] = ("evidence", "quantitative-understanding-value")

#: OECD status strings. "Endorsed" is the tier a benchmark should default to;
#: anything wider must be reported as a stratum, not merged.
ENDORSED = "WPHA/WNT Endorsed"
UNDER_REVIEW = "Under Review"


@dataclass(frozen=True)
class ReferenceGrading:
    """One graded ``(AOP, KER, field)`` slot, with the stratum it came from."""
    aop_id: str
    ker_id: str
    field: str
    level: str
    adjacency: str
    oecd_status: str


@dataclass(frozen=True)
class SnapshotIdentity:
    """What was read, so a regenerated file can be compared to this one."""
    path: str
    release: str | None
    sha256: str
    size_bytes: int


def default_snapshot_path() -> Path:
    return Path(os.getenv("AOPWIKI_DUMP_PATH", "data/aop-wiki-snapshot.xml"))


def snapshot_identity(path: Path | str) -> SnapshotIdentity:
    """Hash the snapshot. The release string comes from the sidecar when present."""
    path = Path(path)
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    release = None
    meta = Path(str(path) + ".meta.json")
    if meta.exists():
        import json
        try:
            release = json.loads(meta.read_text()).get("release")
        except Exception:                  # pragma: no cover - a bad sidecar is not fatal
            release = None
    return SnapshotIdentity(path=str(path), release=release,
                            sha256=digest.hexdigest(), size_bytes=path.stat().st_size)


def read_gradings(path: Path | str, *,
                  statuses: tuple[str, ...] = (ENDORSED,)) -> list[ReferenceGrading]:
    """Every ``(AOP, KER, field)`` grading in the snapshot, filtered by OECD status.

    Empty and missing elements are skipped; ``Not Specified`` is KEPT, because its
    rate is a reported quantity even though it enters no ordinal statistic.
    """
    root = ET.parse(str(path)).getroot()
    vendor = root.find("a:vendor-specific", _NS)
    ker_ids: dict[str, str] = {}
    aop_ids: dict[str, str] = {}
    if vendor is not None:
        ker_ids = {r.get("id", ""): r.get("aop-wiki-id", "")
                   for r in vendor.findall("a:key-event-relationship-reference", _NS)}
        aop_ids = {r.get("id", ""): r.get("aop-wiki-id", "")
                   for r in vendor.findall("a:aop-reference", _NS)}

    out: list[ReferenceGrading] = []
    for aop in root.findall("a:aop", _NS):
        status_el = aop.find("a:status", _NS)
        status = ""
        if status_el is not None:
            status = (status_el.findtext("a:oecd-status", default="", namespaces=_NS) or "").strip()
        if statuses and status not in statuses:
            continue
        aop_guid = aop.get("id", "")
        aop_id = aop_ids.get(aop_guid) or aop_guid
        parent = aop.find("a:key-event-relationships", _NS)
        if parent is None:
            continue
        for rel in parent.findall("a:relationship", _NS):
            guid = rel.get("id", "")
            ker_id = ker_ids.get(guid) or guid
            adjacency = (rel.findtext("a:adjacency", default="", namespaces=_NS) or "").strip()
            for field in GRADED_FIELDS:
                level = (rel.findtext(f"a:{field}", default="", namespaces=_NS) or "").strip()
                if not level:
                    continue
                out.append(ReferenceGrading(
                    aop_id=str(aop_id), ker_id=str(ker_id), field=field,
                    level=level, adjacency=adjacency, oecd_status=status))
    out.sort(key=lambda g: (g.field, g.ker_id, g.aop_id))
    return out


def universe_census(gradings: list[ReferenceGrading]) -> dict:
    """How many slots a benchmark could draw from, and over how many KERs.

    A sample size means nothing without this: a plan that names ``n = 150`` is
    consuming a stated fraction of a finite universe, and must name the held-out
    complement.
    """
    by_field: dict[str, dict] = {}
    for field in GRADED_FIELDS:
        rows = [g for g in gradings if g.field == field]
        by_field[field] = {
            "slots": len(rows),
            "distinct_kers": len({g.ker_id for g in rows}),
            "distinct_aops": len({g.aop_id for g in rows}),
        }
    return by_field
```

#### `backend/assessment/export_fitness.py` (297 lines)

```python
"""TX-03. Whether an assessment is fit to leave Ponder as an AOP-Wiki page.

The gap this closes. The only automated gate between a Ponder assessment and an
AOP-Wiki page export was ``not comp.partial``. ``partial`` is a RETRIEVAL-failure
measure: the fraction of papers the run was asked to read and did not, with
``beyond_cap`` excluded by construction. It is correct about what it measures and
it cannot see evidence adequacy. KER 31 v11 passed it with 16,749 papers
identified, 25 full texts retrieved, 125 beyond the cap, 7 papers contributing a
statement, zero in-domain study records and zero human-validated statements.

So ``partial`` stays exactly as it is, and this module adds a separate object
that answers the question the gate was being asked. Four quantities, reported
individually:

* the **read-to-identified ratio**, from ``prisma_counts``;
* the **distinct source count per rated axis**;
* the **in-domain study-record count** against the authored applicability;
* the **human-validated fraction**, per axis and overall.

**No composite score.** A single number would be ranked, thresholded and then
quoted, and there is no defensible weighting between "read 0.15 per cent of the
pool" and "zero statements reviewed by a person". The four stand separately and a
reader does the integration.

**This is a Ponder safety check and never an approval status.** A record that
passes it has not been validated, endorsed or approved by anyone; it has cleared
the minimum Ponder will let out of the door. The refusal reason and the passing
summary both say so, in those words, because the distinction is the one the
interface has been shown to blur.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

#: The axes a KER page publishes a rating for.
RATED_AXES = ("biological_plausibility", "empirical_support",
              "quantitative_understanding")

#: The one blocking condition. Everything else is rendered and not gated: the
#: audit asked for exactly one refusal, and a second one added quietly here would
#: be a policy change wearing a bug fix's clothes.
BLOCK_REASON_NO_VALIDATION = (
    "No statement behind this rating has been validated by a person. Ponder's own "
    "interface states that human validation is required before any use of its "
    "outputs, and an AOP-Wiki page export is a use. This is a Ponder safety check, "
    "not an approval status: clearing it would mean the minimum was met, never that "
    "the assessment was validated, endorsed or approved."
)


@dataclass
class AxisFitness:
    axis: str
    rated: bool
    rating: str | None
    n_admissible: int
    n_accepted: int
    n_distinct_sources: int
    abstention_kind: str | None = None

    @property
    def human_validated_fraction(self) -> float | None:
        if not self.n_admissible:
            return None
        return self.n_accepted / self.n_admissible

    def to_dict(self) -> dict:
        return {
            "axis": self.axis, "rated": self.rated, "rating": self.rating,
            "n_admissible": self.n_admissible, "n_accepted": self.n_accepted,
            "n_distinct_sources": self.n_distinct_sources,
            "abstention_kind": self.abstention_kind,
            "human_validated_fraction": self.human_validated_fraction,
            "human_validated_sentence": (
                f"{self.n_accepted} of {self.n_admissible} statement(s) behind this "
                f"rating have been validated by a person."
                if self.n_admissible else
                "No statement was admitted for this axis."),
        }


@dataclass
class ExportFitness:
    """The four quantities, the refusal, and the sentence that frames them."""
    evaluation_id: str
    ker_id: str
    identified: int
    fulltext_retrieved: int
    papers_contributing: int
    beyond_cap: int
    read_to_identified: float | None
    study_records_total: int
    study_records_in_domain: int
    authored_domain_declared: bool
    axes: list[AxisFitness] = field(default_factory=list)
    partial: bool | None = None
    may_export: bool = False
    block_reasons: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def human_validated_total(self) -> tuple[int, int]:
        return (sum(a.n_accepted for a in self.axes),
                sum(a.n_admissible for a in self.axes))

    def to_dict(self) -> dict:
        accepted, admissible = self.human_validated_total
        return {
            "evaluation_id": self.evaluation_id,
            "ker_id": self.ker_id,
            "read_to_identified": {
                "identified": self.identified,
                "fulltext_retrieved": self.fulltext_retrieved,
                "papers_contributing": self.papers_contributing,
                "beyond_cap": self.beyond_cap,
                "ratio": self.read_to_identified,
                "sentence": (
                    f"{self.fulltext_retrieved} of {self.identified} identified "
                    f"record(s) were read as full text"
                    + (f" ({self.read_to_identified:.4%})"
                       if self.read_to_identified is not None else "")
                    + f"; {self.papers_contributing} contributed at least one "
                    f"statement; {self.beyond_cap} were never requested because a "
                    f"cap was met."),
            },
            "per_axis": [a.to_dict() for a in self.axes],
            "study_records": {
                "total": self.study_records_total,
                "in_domain": self.study_records_in_domain,
                "authored_domain_declared": self.authored_domain_declared,
                "sentence": (
                    f"{self.study_records_in_domain} of {self.study_records_total} "
                    f"study record(s) fall inside the authored applicability domain."
                    if self.authored_domain_declared else
                    f"{self.study_records_total} study record(s); the KER authors "
                    f"declared no applicability domain, so none can be placed inside "
                    f"or outside it."),
            },
            "human_validated": {
                "accepted": accepted, "admissible": admissible,
                "fraction": (accepted / admissible) if admissible else None,
                "sentence": (f"{accepted} of {admissible} admitted statement(s) "
                             f"across all rated axes have been validated by a person."),
            },
            "partial": self.partial,
            "partial_note": (
                "`partial` is the retrieval-failure measure and is reported "
                "unchanged. It answers whether the run read what it was asked to "
                "read, not whether the evidence is adequate."),
            "may_export": self.may_export,
            "block_reasons": list(self.block_reasons),
            "status_note": (
                "export_fitness is a Ponder safety check. It is never an approval "
                "status, and clearing it is not validation, endorsement or approval "
                "by Ponder, the AOP-Wiki or the OECD."),
            "composite_score": None,
            "composite_note": (
                "Deliberately absent. There is no defensible weighting between the "
                "four quantities above; a reader integrates them."),
            "notes": list(self.notes),
        }


def _axis_result(record: Any, axis: str):
    """The per-axis result, whether ``tailored_bh`` is a dict or the typed model.

    A record built in memory carries a dict; one loaded from the store carries a
    ``TailoredBHAssessment``. Reading only the dict form is how a gate passes in a
    unit test and reports "no axis carries a rating" against a stored record.
    """
    tb = getattr(record, "tailored_bh", None)
    if tb is None:
        return None
    if isinstance(tb, dict):
        return tb.get(axis)
    return getattr(tb, axis, None)


def compute_export_fitness(record: Any) -> ExportFitness:
    """Build the fitness object from a stored record. Reads, never writes."""
    prisma = dict(getattr(record, "prisma_counts", {}) or {})
    identified = int(prisma.get("identified") or 0)
    retrieved = int(prisma.get("fulltext_retrieved") or 0)
    contributing = int(prisma.get("with_statement") or 0)
    comp = getattr(record, "completeness", None)
    beyond_cap = int(getattr(comp, "beyond_cap", 0) or 0)
    ratio = (retrieved / identified) if identified else None

    axes: list[AxisFitness] = []
    for axis in RATED_AXES:
        result = _axis_result(record, axis)
        if result is None:
            axes.append(AxisFitness(axis=axis, rated=False, rating=None,
                                    n_admissible=0, n_accepted=0,
                                    n_distinct_sources=0,
                                    abstention_kind="not_present"))
            continue
        rating = _get(result, "rating")
        rating = getattr(rating, "value", rating)
        axes.append(AxisFitness(
            axis=axis,
            rated=bool(rating) and str(rating) != "Not Specified",
            rating=str(rating) if rating is not None else None,
            n_admissible=int(_get(result, "n_admissible") or 0),
            n_accepted=int(_get(result, "n_accepted") or 0),
            n_distinct_sources=int(_get(result, "n_distinct_sources") or 0),
            abstention_kind=_get(result, "abstention_kind"),
        ))

    records = list(getattr(record, "study_records", None) or [])
    in_domain = sum(1 for r in records if _get(r, "domain_scope") == "in_domain")
    declared = _authored_domain_declared(record)

    fitness = ExportFitness(
        evaluation_id=str(getattr(record, "id", "")),
        ker_id=str(getattr(record, "ker_id", "")),
        identified=identified, fulltext_retrieved=retrieved,
        papers_contributing=contributing, beyond_cap=beyond_cap,
        read_to_identified=ratio,
        study_records_total=len(records), study_records_in_domain=in_domain,
        authored_domain_declared=declared,
        axes=axes,
        partial=bool(getattr(comp, "partial", False)) if comp else None,
    )

    rated_axes = [a for a in axes if a.rated]
    starved = [a.axis for a in rated_axes if a.n_accepted == 0]
    if not rated_axes:
        fitness.block_reasons.append(
            "No axis carries a rating, so there is no page to export.")
    elif starved:
        fitness.block_reasons.append(
            f"{BLOCK_REASON_NO_VALIDATION} Axes with zero validated statements: "
            f"{', '.join(starved)}.")

    if records and not declared:
        fitness.notes.append(
            "The KER authors declared no applicability domain, so the in-domain "
            "count is 0 by absence of a domain rather than by a study falling "
            "outside one. The two are different findings and the page block says "
            "which this is.")
    if ratio is not None and ratio < 0.05:
        fitness.notes.append(
            f"{retrieved} of {identified} identified records were read "
            f"({ratio:.4%}). The rating rests on that sample and on the relevance "
            f"ranking that chose it, not on the identified pool.")

    fitness.may_export = not fitness.block_reasons
    return fitness


def _get(obj: Any, name: str):
    if isinstance(obj, dict):
        return obj.get(name)
    return getattr(obj, name, None)


def _authored_domain_declared(record: Any) -> bool:
    """True when the KER authors declared an applicability domain to test against."""
    try:
        from backend.assessment.domain_scope import authored_domain
    except Exception:                       # pragma: no cover - import guard only
        return False
    applicability = _get(record, "applicability")
    if applicability is None:
        structure = _get(record, "ker_structure") or {}
        applicability = _get(structure, "applicability")
    try:
        return not authored_domain(applicability).is_empty
    except Exception:
        return False


def page_block(fitness: ExportFitness) -> list[str]:
    """The lines rendered under every exported page, export or refusal.

    Rendered whether or not the export proceeds. A refused export still tells the
    user what the assessment rests on; a page that only appears when the numbers
    are good is a page whose numbers nobody reads.
    """
    payload = fitness.to_dict()
    lines = [
        "Export fitness (a Ponder safety check, not an approval status)",
        payload["read_to_identified"]["sentence"],
        payload["study_records"]["sentence"],
        payload["human_validated"]["sentence"],
    ]
    for axis in payload["per_axis"]:
        lines.append(
            f"- {axis['axis'].replace('_', ' ')}: "
            + (f"rated {axis['rating']}" if axis["rated"] else "not rated")
            + f"; {axis['n_distinct_sources']} distinct source(s); "
            + axis["human_validated_sentence"])
    lines.append(payload["partial_note"])
    lines.extend(payload["notes"])
    return lines
```

### New files: the scripts

#### `scripts/eval_harness.py` (177 lines)

```python
#!/usr/bin/env python
"""LLM-07. The frozen-evidence evaluation harness, tier 1.

Four roadmap items each name a measurement that cannot currently be taken. This
is the instrument that takes them. Tier 1 only: a frozen evidence set loaded from
stored records, no retrieval and no extraction, k repetitions per arm, and three
scored tasks — rating agreement under repetition, deterministic invariance, and
citation binding.

    make eval ARM_A=<sha> ARM_B=<sha>
    python scripts/eval_harness.py --fixtures tests/fixtures/eval \
        --arm-a <sha> --arm-b <sha> --k 5 --out eval_report.json

**An arm is the triple (prompt_bundle_sha, model ids by role, cap bundle).** The
harness refuses to compare two arms whose bundle sha is equal while their
per-prompt hashes differ: until the bundle hash covers every system instruction,
two genuinely different arms can present as one, and the comparison would
attribute a prompt change to a model change.

**Raters.** ``--rater replay:<file>`` reads recorded replies and makes no network
call; it is what CI runs. ``--rater live`` requires a configured provider and is
what ``make eval`` runs. There is no third option: a harness that silently
degrades from live to stub would publish a stub's agreement as a measurement.

Exit status: 0 both arms ran and every deterministic quantity held; 1 a
deterministic quantity moved or an arm was refused; 2 usage.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.eval.arms import ArmMismatch, arm_from_fingerprint   # noqa: E402
from backend.eval.frozen import FrozenFixture, invariants, replay  # noqa: E402
from backend.eval.harness import eval_report                       # noqa: E402

AXES = ("biological_plausibility", "empirical_support", "quantitative_understanding")


class ReplayRater:
    """Replies read from a recorded file. Deterministic, offline, auditable.

    The file is ``{arm_id: {fixture_id: {axis: [reply, ...]}}}``. A missing reply
    is an ERROR, not an empty rating: a harness that invents a reply when its
    recording runs out is measuring itself.
    """

    def __init__(self, path: Path, arm_id: str):
        self._data = json.loads(Path(path).read_text())
        self._arm = arm_id

    def __call__(self, *, axis: str, statement_ids, replicate: int,
                 fixture_id: str) -> dict:
        try:
            return self._data[self._arm][fixture_id][axis][replicate]
        except (KeyError, IndexError) as exc:
            raise KeyError(
                f"the replay file has no reply for arm {self._arm}, fixture "
                f"{fixture_id}, axis {axis}, replicate {replicate}. Record it or "
                f"lower --k; the harness will not invent one.") from exc


def live_rater(arm_id: str):
    """A live provider call. Refuses to start without a configured key."""
    import os
    if not (os.getenv("ANTHROPIC_API_KEY") or "").strip():
        raise SystemExit(
            "refused: --rater live needs a configured provider key and none is set. "
            "No rating can be produced without one, and a stub's agreement is not a "
            "measurement. Use --rater replay:<file> for an offline run.")

    from backend.assessment import verdict_engine   # imported late: it pulls the stack

    def rate(*, axis: str, statement_ids, replicate: int, fixture_id: str) -> dict:
        raise SystemExit(
            "refused: the live rating path needs the frozen-evidence context builder "
            "that NL-37's replay harness owns. Wire it here when NL-37 lands; until "
            "then this harness runs offline against --rater replay. "
            f"(arm {arm_id}, axis {axis}, fixture {fixture_id}, replicate {replicate}, "
            f"{len(statement_ids)} selected statement(s), verdict_engine "
            f"{verdict_engine.__name__} present.)")
    return rate


def load_fixtures(path: Path) -> list[FrozenFixture]:
    """Every frozen fixture under *path*, and nothing else.

    A file in the directory that is not a fixture is SKIPPED rather than coerced:
    a recorded-replies file living beside the fixtures must not become a fixture
    with a plausible-looking empty statement list.
    """
    out: list[FrozenFixture] = []
    for f in sorted(Path(path).glob("*.json")):
        try:
            if json.loads(f.read_text()).get("schema") != "ponder.frozen_fixture/1":
                continue
        except Exception:
            continue
        out.append(FrozenFixture.load(f))
    if not out:
        raise SystemExit(f"refused: no frozen fixture found under {path}.")
    return out


def run_arm(fixtures, *, arm_id: str, rater, k: int, axes):
    outcomes, invs, = [], {}
    for fx in fixtures:
        invs[fx.fixture_id] = invariants(fx)
        outcomes.extend(replay(fx, rate=rater, axes=list(axes), k=k, arm_id=arm_id,
                               run_prefix=f"{arm_id}-"))
    return outcomes, invs


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fixtures", default="tests/fixtures/eval")
    ap.add_argument("--arm-a", required=True, help="prompt_bundle_sha of arm A")
    ap.add_argument("--arm-b", required=True, help="prompt_bundle_sha of arm B")
    ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--axes", nargs="*", default=list(AXES))
    ap.add_argument("--rater", default="replay:tests/fixtures/eval_replies.json")
    ap.add_argument("--out", default="eval_report.json")
    ap.add_argument("--bootstrap", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=20261210)
    args = ap.parse_args()

    fixtures = load_fixtures(Path(args.fixtures))
    if len(fixtures) < 3:
        print(f"refused: {len(fixtures)} fixture(s) under {args.fixtures}; the item "
              f"names at least three stored KER fixtures.", file=sys.stderr)
        return 1

    arm_a = arm_from_fingerprint({**fixtures[0].fingerprint,
                                  "prompt_bundle_sha": args.arm_a})
    arm_b = arm_from_fingerprint({**fixtures[0].fingerprint,
                                  "prompt_bundle_sha": args.arm_b})

    def make_rater(arm_id: str):
        if args.rater.startswith("replay:"):
            return ReplayRater(Path(args.rater.split(":", 1)[1]), arm_id)
        if args.rater == "live":
            return live_rater(arm_id)
        raise SystemExit(f"refused: unknown rater {args.rater!r}.")

    try:
        out_a, inv_a = run_arm(fixtures, arm_id=arm_a.arm_id,
                               rater=make_rater(arm_a.arm_id), k=args.k, axes=args.axes)
        out_b, inv_b = run_arm(fixtures, arm_id=arm_b.arm_id,
                               rater=make_rater(arm_b.arm_id), k=args.k, axes=args.axes)
        report = eval_report(arm_a=arm_a, arm_b=arm_b, outcomes_a=out_a,
                             outcomes_b=out_b, invariants_a=inv_a, invariants_b=inv_b,
                             k=args.k, fixtures=fixtures, b=args.bootstrap,
                             seed=args.seed)
    except ArmMismatch as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 1

    Path(args.out).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    inv = report["deterministic_invariance"]
    print(f"{args.out}: N={report['N_fixtures']} fixtures, k={report['k']}, "
          f"arms {report['arms']['A']['id']} and {report['arms']['B']['id']}")
    print(f"deterministic invariance: "
          f"{'PASS' if inv['passed'] else 'FAIL'} "
          f"({len(inv['moved'])} quantity/quantities moved)")
    for change in report["summary"]["largest_changes"]:
        print(f"  {change['axis']}: delta concordance "
              f"{change['delta_concordance']:+.3f} ({change['direction']})")
    return 0 if inv["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
```

#### `scripts/mint_eval_fixture.py` (60 lines)

```python
#!/usr/bin/env python
"""Mint a frozen-evidence fixture from a stored run record.

The fixture carries span COORDINATES, not quote text, unless ``--with-claims`` is
passed. That is a licensing decision rather than a size one: a statement's claim
is a verbatim quote from an open-access paper, and a fixture committed to the
repository should locate the quote rather than copy it. A replay that needs the
text reads it from the JATS cache the corpus digest pins.

    python scripts/mint_eval_fixture.py test_runs/KER302_r1_record.json \
        --cap 30 --out tests/fixtures/eval/
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.eval.frozen import invariants, invariants_from_record, mint_fixture  # noqa: E402
from backend.models.evaluation import EvaluationRecord                            # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("records", nargs="+")
    ap.add_argument("--cap", type=int, default=30, help="MAX_STMTS_PER_KEY in force")
    ap.add_argument("--out", default="tests/fixtures/eval")
    ap.add_argument("--with-claims", action="store_true")
    ap.add_argument("--id", default=None, help="fixture id (single record only)")
    args = ap.parse_args()

    out = Path(args.out)
    for path in args.records:
        record = EvaluationRecord.model_validate(json.loads(Path(path).read_text()))
        fixture = mint_fixture(record, cap=args.cap, fixture_id=args.id,
                               keep_claim_text=args.with_claims)
        # The fixture's own arithmetic must agree with the live selection code, or
        # the fixture is measuring itself rather than the pipeline.
        mine = invariants(fixture)
        live = invariants_from_record(record, cap=args.cap)
        if mine["selected_ids"] != live["selected_ids"]:
            print(f"refused: {path} — the fixture's selected set differs from "
                  f"statement_selection.select_for_rating "
                  f"({len(mine['selected_ids'])} against "
                  f"{len(live['selected_ids'])}).", file=sys.stderr)
            return 1
        target = fixture.save(out / f"{fixture.fixture_id}.json")
        print(f"{target}: KER {fixture.ker_id}, {len(fixture.statements)} statement(s), "
              f"{len(mine['selected_ids'])} selected, "
              f"{len(fixture.corpus_order)} paper(s), "
              f"{target.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

#### `scripts/rating_campaign.py` (224 lines)

```python
#!/usr/bin/env python
"""NL-62. Run K KERs by n replicates and write the per-axis vote block.

This is the campaign driver. It owns the DESIGN — which KERs, how many
replicates, which arm, what is recorded — and nothing else: the pipeline call is
injected, so the driver runs offline in a test and against a live key under
``make campaign``.

    python scripts/rating_campaign.py --plan docs/benchmark/rating_thresholds.json \
        --fixtures tests/fixtures/eval --out eval/campaign_baseline.json \
        --arm baseline --runner replay:recorded.json

What it records per (KER, run, axis), and why each field is not optional:

* the published level and its ``abstention_kind`` — a parse failure is not a
  level, and an evidence-gate abstention is not a parse failure;
* the ``k`` vote members (NL-60). Vote members read an identical evidence set by
  construction, so this is the only field that identifies rating-stage variance
  with the evidence fixed. Without it the variance decomposition is NOT
  identified and the driver says so in the output rather than reporting a number;
* the selected supporting spans and their source papers, so NL-63's evidence-set
  reproducibility is computed from the same campaign rather than a second one;
* the arm fingerprint of every run. A run whose fingerprint differs from the
  locked arm is EXCLUDED by name.

The driver refuses to start when the threshold file has not been committed, and
refuses to run fewer KERs or replicates than the committed design: a campaign
sized after the fact is not the campaign that was pre-registered.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.eval.arms import arm_from_fingerprint              # noqa: E402
from backend.eval.frozen import FrozenFixture, replay           # noqa: E402
from backend.eval.harness import campaign_report                # noqa: E402
from backend.eval.metrics import jaccard                        # noqa: E402
from backend.eval.thresholds import load as load_thresholds     # noqa: E402

#: Measured on the 21 archived runs and the 2026-12-02 cost envelope. Printed
#: before any live campaign starts, because the owner authorises the spend.
COST_PER_FULL_RUN = {
    "calls": 117,
    "input_tokens": 3_100_000,
    "output_tokens": 380_000,
    "wall_seconds_mean": 931,
    "wall_seconds_median": 770,
    "source": ("call count and tokens from the 2026-12-02 LLM lane cost envelope "
               "(default caps, P=60); wall time from the 21 archived run summaries. "
               "Both provisional: the token means come from one 2.5-minute ledger "
               "window on one model family."),
}


def estimate_cost(k_kers: int, n_runs: int, *, tier: str) -> dict:
    """What the owner is being asked to authorise, before anything runs."""
    runs = k_kers * n_runs
    if tier == "full":
        per = COST_PER_FULL_RUN
        return {"tier": "full pipeline (NL-62)", "runs": runs,
                "calls": runs * per["calls"],
                "input_tokens": runs * per["input_tokens"],
                "output_tokens": runs * per["output_tokens"],
                "wall_seconds_serial": runs * per["wall_seconds_mean"],
                "note": per["source"]}
    # tier 1: rating calls only, 3 axes, k vote members each
    per_run_calls = 3 * 3
    return {"tier": "frozen-evidence replay (LLM-07 tier 1)", "runs": runs,
            "calls": runs * per_run_calls,
            "input_tokens": runs * per_run_calls * 26_376,
            "output_tokens": runs * per_run_calls * 3_242,
            "note": ("rating calls only, three axes at k=3; token means from the "
                     "same provisional ledger window.")}


class ReplayRunner:
    """A recorded pipeline. Offline, deterministic, and never invents a reply."""

    def __init__(self, path: Path):
        self._data = json.loads(Path(path).read_text())

    def __call__(self, *, axis: str, statement_ids, replicate: int,
                 fixture_id: str) -> dict:
        try:
            return self._data[fixture_id][axis][replicate]
        except (KeyError, IndexError) as exc:
            raise KeyError(f"no recorded reply for {fixture_id}/{axis}/"
                           f"replicate {replicate}.") from exc


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plan", default="docs/benchmark/rating_thresholds.json")
    ap.add_argument("--fixtures", default="tests/fixtures/eval")
    ap.add_argument("--out", required=True)
    ap.add_argument("--arm", default="replacement", choices=("baseline", "replacement"))
    ap.add_argument("--runner", default=None,
                    help="replay:<file>, or omit to print the cost and stop")
    ap.add_argument("--k", type=int, default=None, help="replicates per KER")
    ap.add_argument("--allow-undersized", action="store_true",
                    help="run below the committed K or n. The output is marked "
                         "UNDERSIZED and every criterion on it fails closed.")
    ap.add_argument("--bootstrap", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=20261210)
    args = ap.parse_args()

    spec = load_thresholds(args.plan)
    design = spec["design"]
    k_target, n_target = int(design["K"]), int(design["n_per_ker"])
    n_runs = args.k or n_target

    files = []
    for f in sorted(Path(args.fixtures).glob("*.json")):
        try:
            if json.loads(f.read_text()).get("schema") == "ponder.frozen_fixture/1":
                files.append(f)
        except Exception:
            continue
    fixtures = [FrozenFixture.load(f) for f in files]

    cost = estimate_cost(len(fixtures), n_runs, tier="full")
    print(f"design: K={k_target}, n={n_target} (committed in {args.plan})")
    print(f"this run: K={len(fixtures)}, n={n_runs}")
    print(f"estimated spend: {cost['runs']} runs, {cost['calls']:,} calls, "
          f"{cost['input_tokens'] / 1e6:.1f} M input tokens, "
          f"{cost['output_tokens'] / 1e6:.2f} M output tokens, "
          f"{cost['wall_seconds_serial'] / 3600:.1f} h serial wall time.")
    print(f"  {cost['note']}")

    committed = estimate_cost(k_target, n_target, tier="full")
    tier1 = estimate_cost(k_target, n_target, tier="tier1")
    print(f"\nTHE COMMITTED DESIGN, K={k_target} by n={n_target} — what the owner "
          f"is asked to authorise:")
    print(f"  full pipeline: {committed['runs']} runs, {committed['calls']:,} calls, "
          f"{committed['input_tokens'] / 1e6:.0f} M input tokens, "
          f"{committed['output_tokens'] / 1e6:.1f} M output tokens, "
          f"{committed['wall_seconds_serial'] / 3600:.0f} h serial wall time.")
    print(f"  frozen-evidence replay only: {tier1['calls']:,} calls, "
          f"{tier1['input_tokens'] / 1e6:.0f} M input tokens.")
    print("  Both figures are PROVISIONAL. Nothing here has been run: no provider "
          "key is configured, so no rating can be produced.\n")

    undersized = len(fixtures) < k_target or n_runs < n_target
    if not args.runner:
        print("no --runner given: cost printed, nothing run.")
        return 0
    if undersized and not args.allow_undersized:
        print(f"refused: the committed design is K={k_target}, n={n_target} and this "
              f"would run K={len(fixtures)}, n={n_runs}. A campaign sized after the "
              f"fact is not the campaign that was pre-registered. Pass "
              f"--allow-undersized to produce a report marked UNDERSIZED, on which "
              f"every criterion fails closed.", file=sys.stderr)
        return 1

    if not args.runner.startswith("replay:"):
        print(f"refused: unknown runner {args.runner!r}. A live campaign needs a "
              f"configured provider and is started by `make campaign`.",
              file=sys.stderr)
        return 2

    runner = ReplayRunner(Path(args.runner.split(":", 1)[1]))
    arm = arm_from_fingerprint(fixtures[0].fingerprint) if fixtures else None
    outcomes = []
    evidence_overlap = {}
    for fx in fixtures:
        outcomes.extend(replay(fx, rate=runner, axes=list(design["axes"]),
                               k=n_runs, arm_id=arm.arm_id if arm else "",
                               run_prefix="run"))
        evidence_overlap[fx.ker_id] = _selected_overlap(fx)

    report = campaign_report(outcomes, arm=arm, axes=design["axes"],
                             b=args.bootstrap, seed=args.seed, cost=cost)
    report["undersized"] = undersized
    report["arm_role"] = args.arm
    report["evidence_set_overlap"] = evidence_overlap
    if undersized:
        report["warning"] = (
            f"UNDERSIZED: K={len(fixtures)} against a committed {k_target}, "
            f"n={n_runs} against a committed {n_target}. Every criterion read off "
            f"this report fails closed.")
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(f"written: {args.out}")
    for axis, block in sorted(report["axes"].items()):
        pc = block["pooled_concordance"]
        print(f"  {axis}: concordance {pc['point']} "
              f"[{pc['lo']}, {pc['hi']}] over {pc['n_clusters']} KER(s)")
    return 0


def _selected_overlap(fixture: FrozenFixture) -> dict:
    """NL-63 on a frozen fixture: the selected set is one set, so overlap is 1.0.

    Recorded anyway, and recorded as a degenerate case rather than omitted: the
    quantity NL-63 publishes is the overlap of the ADMITTED set between full
    replicate runs, which a frozen fixture holds constant by construction. A
    campaign that replays one fixture must not report 1.0 as a measurement of the
    extraction layer.
    """
    from backend.eval.frozen import invariants
    inv = invariants(fixture)
    by_paper = {s["pmcid"] for s in fixture.statements if s["id"] in set(inv["selected_ids"])}
    return {
        "selected_span_jaccard": 1.0,
        "source_paper_jaccard": 1.0,
        "n_selected": len(inv["selected_ids"]),
        "n_source_papers": len(by_paper),
        "degenerate": True,
        "note": ("A frozen fixture holds the admitted set constant, so these are 1.0 "
                 "by construction and measure the replay path, not the extraction "
                 "layer. The NL-63 figure to publish comes from full replicate runs: "
                 "the 2026-10-23 baseline on retired code was 0.16 to 0.27 on "
                 "selected supporting spans and 0.53 to 0.80 on their source papers."),
    }


if __name__ == "__main__":
    raise SystemExit(main())
```

#### `scripts/check_thresholds.py` (58 lines)

```python
#!/usr/bin/env python
"""NL-64. Apply the committed acceptance criteria to a campaign. Pass or fail.

    python scripts/check_thresholds.py --plan docs/benchmark/rating_thresholds.json \
        --measurement eval/campaign_replacement.json --arm replacement

Exit status is the gate: 0 every criterion passed, 1 any criterion failed or
failed closed, 2 usage or an unusable threshold file. There is no third outcome,
and a thin slice is a failure rather than a skip.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.eval.thresholds import ThresholdError, evaluate, load  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plan", default="docs/benchmark/rating_thresholds.json")
    ap.add_argument("--measurement", required=True)
    ap.add_argument("--arm", default="replacement", choices=("baseline", "replacement"))
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    try:
        spec = load(args.plan)
    except (ThresholdError, OSError) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2

    measurement = json.loads(Path(args.measurement).read_text())
    if measurement.get("undersized"):
        print(f"note: {measurement.get('warning')}", file=sys.stderr)

    result = evaluate(spec, measurement, arm=args.arm)
    for c in result.criteria:
        mark = "PASS" if c.passed else "FAIL"
        print(f"{mark}  {c.id:<34} {c.name}")
        print(f"      {c.reason}")
    for note in result.notes:
        print(f"note: {note}")
    print(f"\ngate: {'PASS' if result.passed else 'FAIL'} "
          f"({sum(1 for c in result.criteria if not c.passed)} of "
          f"{len(result.criteria)} criteria failed)")
    if args.out:
        Path(args.out).write_text(json.dumps(result.to_dict(), indent=2) + "\n")
    return 0 if result.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
```

#### `scripts/benchmark_agreement.py` (224 lines)

```python
#!/usr/bin/env python
"""ST-02. Agreement between the graded reference and Ponder, on the unit that exists.

The unit is one ``(AOP, KER, field)`` reference grading, with the KER as a
clustering variable. Three things force that choice and the script enforces all
three.

1. **The reference grades a relationship inside an AOP, not a relationship.** In
   the pinned snapshot, 56 of the 259 distinct endorsed KERs are graded by more
   than one endorsed AOP, and a quarter of those carry different grades. Treating
   a KER as one row throws away real gradings; treating the rows as independent
   understates the variance. So: (AOP, KER, field) is the row, KER is the cluster,
   and every interval resamples clusters.
2. **Only two fields have a graded counterpart.** ``evidence`` and
   ``quantitative-understanding-value`` are typed ``confidence-level-type``
   (`schema/aop-wiki.xsd:507-508`); biological plausibility and empirical support
   are ``xs:string`` prose (`:385-386`). Those two axes need a human arm and this
   script refuses to pretend otherwise.
3. **The integrated indicator is a Ponder construct.** Comparing Ponder's roll-up
   against ``evidence`` measures a Ponder convenience quantity against a Handbook
   one. That is worth doing and is not a validation of a Handbook element; the
   output says so in every report it writes.

    python scripts/benchmark_agreement.py --field evidence --table bench.csv
    python scripts/benchmark_agreement.py --field evidence --table bench.csv \
        --plan docs/benchmark/ANALYSIS_PLAN_ST02.md --out eval/agreement.json

The table is CSV with the columns ``aop_id, ker_id, field, reference_level,
ponder_level``. Exit status: 0 pass, 1 the criterion fails or the table is
refused, 2 usage.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.benchmark.agreement import (          # noqa: E402
    Grading, RANK, agreement_block, cluster_bootstrap, weighted_kappa,
)
from backend.benchmark.reference_reader import GRADED_FIELDS   # noqa: E402

REFERENCE_RATER = "reference"
PONDER_RATER = "ponder"

#: Fields with no graded counterpart in the snapshot. Naming them here, with the
#: reason, is what stops the refusal reading as a missing feature.
PROSE_ONLY = {
    "biological-plausibility": "xs:string prose in the snapshot (aop-wiki.xsd:385)",
    "emperical-support-linkage": "xs:string prose in the snapshot (aop-wiki.xsd:386)",
    "biological_plausibility": "no graded counterpart; needs the human arm (S-04)",
    "empirical_support": "no graded counterpart; needs the human arm (S-04)",
}


class Refused(Exception):
    """The table cannot be analysed as asked. Never downgraded to a warning."""


def load_table(path: Path, field: str) -> list[Grading]:
    rows = list(csv.DictReader(path.open(newline="")))
    required = {"aop_id", "ker_id", "field", "reference_level", "ponder_level"}
    if not rows:
        raise Refused(f"{path} is empty.")
    missing = required - set(rows[0])
    if missing:
        raise Refused(f"{path} is missing column(s): {', '.join(sorted(missing))}")
    gradings: list[Grading] = []
    for r in rows:
        if r["field"] != field:
            continue
        item = f"{r['aop_id']}|{r['ker_id']}"
        gradings.append(Grading(item=item, rater=REFERENCE_RATER,
                                level=r["reference_level"].strip(), cluster=r["ker_id"]))
        gradings.append(Grading(item=item, rater=PONDER_RATER,
                                level=r["ponder_level"].strip(), cluster=r["ker_id"]))
    if not gradings:
        raise Refused(f"{path} carries no rows for field {field!r}.")
    return gradings


def guard(gradings: list[Grading], *, cluster_adjusted: bool) -> None:
    """Refuse a clustered table analysed as if it were independent.

    This is the whole point of the item. A table in which the same KER appears
    twice has correlated rows; an interval computed from row resampling is too
    narrow, and a criterion read off that interval passes more often than its
    stated error rate. The script will not emit such a number.
    """
    per_cluster = Counter(g.cluster_key for g in gradings)
    repeated = sorted(k for k, n in per_cluster.items() if n > 2)
    if repeated and not cluster_adjusted:
        raise Refused(
            f"{len(repeated)} key event relationship(s) appear in more than one row "
            f"({', '.join(repeated[:5])}{'...' if len(repeated) > 5 else ''}) and the "
            f"variance was not cluster-adjusted. Rows within a KER are not "
            f"independent: the same relationship graded by two AOPs is one cluster, "
            f"not two observations. Re-run with clustering on, or drop to one row "
            f"per KER and say in the plan which one was kept and why."
        )


def analyse(gradings: list[Grading], *, field: str, b: int, seed: int,
            criterion_lower_bound: float | None) -> dict:
    block = agreement_block(gradings, rater_a=REFERENCE_RATER, rater_b=PONDER_RATER,
                            b=b, seed=seed)
    signed_ci = cluster_bootstrap(
        gradings,
        lambda gs: _mean_signed(gs),
        b=b, seed=seed,
    )
    criterion: dict = {"stated": criterion_lower_bound, "passed": None, "why": []}
    if criterion_lower_bound is not None:
        lo = block.kappa_linear_ci.get("lo")
        if lo is None:
            criterion["passed"] = False
            criterion["why"].append(
                "The weighted coefficient is undefined on this table, so the "
                "criterion fails closed. Undefined is not a pass.")
        else:
            ok = lo > criterion_lower_bound
            criterion["passed"] = bool(ok)
            criterion["why"].append(
                f"lower bound of the 95% cluster-bootstrap interval on linear-weighted "
                f"kappa is {lo:.3f}, criterion > {criterion_lower_bound:.2f}.")
        if block.degenerate_rater:
            criterion["passed"] = False
            criterion["why"].append(
                f"Marginal clause: {', '.join(block.degenerate_rater)} answered one "
                f"rated level for every item. A constant rater fails on the marginals "
                f"whatever the coefficient says.")
    return {
        "schema": "ponder.benchmark_agreement/1",
        "field": field,
        "unit": "(AOP, KER, field) reference grading",
        "cluster": "key event relationship id",
        "construct_note": (
            "Ponder's integrated indicator is a Ponder convenience quantity, not a "
            "Handbook element. Agreement with the AOP-Wiki `evidence` grade measures "
            "Ponder's own construct against a Handbook one; it does not validate a "
            "Handbook quantity."
        ) if field == "evidence" else "",
        "block": block.to_dict(),
        "mean_signed_difference_ci": signed_ci,
        "criterion": criterion,
    }


def _mean_signed(gradings) -> float | None:
    by_item: dict[str, dict[str, str]] = {}
    for g in gradings:
        if g.level in RANK:
            by_item.setdefault(g.item, {})[g.rater] = g.level
    diffs = [RANK[v[PONDER_RATER]] - RANK[v[REFERENCE_RATER]]
             for v in by_item.values()
             if REFERENCE_RATER in v and PONDER_RATER in v]
    return (sum(diffs) / len(diffs)) if diffs else None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--field", required=True)
    ap.add_argument("--table", required=True)
    ap.add_argument("--out", default=None)
    ap.add_argument("--plan", default="docs/benchmark/ANALYSIS_PLAN_ST02.md",
                    help="the committed analysis plan; its absence is refused")
    ap.add_argument("--no-cluster", action="store_true",
                    help="analyse rows as independent (refused when a KER repeats)")
    ap.add_argument("--bootstrap", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=20261210)
    ap.add_argument("--criterion-lower-bound", type=float, default=None,
                    help="the pre-registered lower bound the interval must clear")
    args = ap.parse_args()

    if args.field in PROSE_ONLY:
        print(f"refused: {args.field} has no graded counterpart in the snapshot "
              f"({PROSE_ONLY[args.field]}). Comparing it needs the human arm, not this "
              f"script.", file=sys.stderr)
        return 1
    if args.field not in GRADED_FIELDS:
        print(f"refused: {args.field!r} is not a graded snapshot field. "
              f"Graded fields: {', '.join(GRADED_FIELDS)}.", file=sys.stderr)
        return 2
    if not Path(args.plan).exists():
        print(f"refused: no committed analysis plan at {args.plan}. A criterion read "
              f"off a table with no pre-registered plan is not a pre-registration.",
              file=sys.stderr)
        return 1

    try:
        gradings = load_table(Path(args.table), args.field)
        guard(gradings, cluster_adjusted=not args.no_cluster)
    except Refused as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 1

    result = analyse(gradings, field=args.field, b=args.bootstrap, seed=args.seed,
                     criterion_lower_bound=args.criterion_lower_bound)
    text = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text)
    else:
        print(text)
    block = result["block"]
    print(f"{args.field}: n={block['n_items']} items over {block['n_clusters']} "
          f"cluster(s); raw {block['raw_agreement']}; kappa_linear "
          f"{block['kappa_linear']} CI {block['kappa_linear_ci']['lo']} to "
          f"{block['kappa_linear_ci']['hi']}", file=sys.stderr)
    for note in block["notes"]:
        print(f"note: {note}", file=sys.stderr)
    if result["criterion"]["stated"] is not None and not result["criterion"]["passed"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

#### `scripts/reference_consistency.py` (170 lines)

```python
#!/usr/bin/env python
"""ST-03. The reference's own internal consistency, as the measured ceiling.

Every agreement target this project might set is currently set against nothing.
Before recruiting assessors to establish a ceiling (S-04), a first estimate is
already derivable from the pinned snapshot, because the AOP-Wiki grades the same
key event relationship more than once: a KER that appears in two endorsed AOPs
carries two independent ``evidence`` grades, written by two author teams.

That number is the ceiling in the strict sense. A tool cannot agree with the
reference more reliably than the reference agrees with itself, so an agreement
target above this figure is a target to beat the data.

**It has two readings and the file carries both.** Shared authorship INFLATES it:
AOP author teams overlap, and a grade copied from a sibling AOP is not an
independent second judgement. Legitimate contextual difference DEFLATES it: the
Handbook grades a relationship *within* an AOP, so the same KER can honestly carry
different grades in two AOPs with different stressors or life stages. Neither
reading can be separated from the other in this snapshot, and the figure should be
quoted with both.

    python scripts/reference_consistency.py
    python scripts/reference_consistency.py --snapshot data/aop-wiki-snapshot.xml \
        --out docs/benchmark/reference_consistency.json
    python scripts/reference_consistency.py --check      # regenerate and diff

Exit status: 0 on success, 1 when ``--check`` finds the committed file stale, 2 on
a usage or lookup error.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.benchmark.agreement import (          # noqa: E402
    Grading, RANK, agreement_block,
)
from backend.benchmark.reference_reader import (   # noqa: E402
    ENDORSED, GRADED_FIELDS, UNDER_REVIEW, default_snapshot_path, read_gradings,
    snapshot_identity, universe_census,
)

#: Bootstrap settings are constants, not flags: a figure the project cites must be
#: regenerable byte for byte, and a seed that can be passed on the command line is
#: a seed that can be searched over.
BOOTSTRAP_B = 2000
BOOTSTRAP_SEED = 20261210

_READINGS = [
    "Shared authorship inflates this figure: AOP author teams overlap, and a grade "
    "copied from a sibling AOP is not an independent second judgement.",
    "Legitimate contextual difference deflates it: the Handbook grades a "
    "relationship within an AOP, so the same KER can honestly carry different "
    "grades in two AOPs with different stressors, species or life stages.",
    "The two cannot be separated in this snapshot. Quote the figure with both "
    "readings or do not quote it.",
]


def _multi_graded(gradings, field: str) -> list[Grading]:
    """Gradings of KERs that more than one AOP graded on a RATED level."""
    rows = [g for g in gradings if g.field == field]
    rated_per_ker = Counter(g.ker_id for g in rows if g.level in RANK)
    return [
        Grading(item=g.ker_id, rater=f"AOP:{g.aop_id}", level=g.level, cluster=g.ker_id)
        for g in rows if rated_per_ker[g.ker_id] > 1
    ]


def build(snapshot: Path, *, statuses: tuple[str, ...]) -> dict:
    identity = snapshot_identity(snapshot)
    gradings = read_gradings(snapshot, statuses=statuses)
    out: dict = {
        "schema": "ponder.reference_consistency/1",
        "snapshot": {
            "release": identity.release,
            "sha256": identity.sha256,
            "size_bytes": identity.size_bytes,
            "filename": Path(identity.path).name,
        },
        "strata": list(statuses),
        "bootstrap": {"b": BOOTSTRAP_B, "seed": BOOTSTRAP_SEED,
                      "cluster": "key event relationship id"},
        "universe": universe_census(gradings),
        "readings": _READINGS,
        "fields": {},
    }
    for field in GRADED_FIELDS:
        subset = _multi_graded(gradings, field)
        block = agreement_block(subset, b=BOOTSTRAP_B, seed=BOOTSTRAP_SEED)
        disagreeing = sum(
            1 for ker in {g.item for g in subset}
            if len({g.level for g in subset if g.item == ker and g.level in RANK}) > 1
        )
        out["fields"][field] = {
            "n_kers_graded_more_than_once": block.n_items,
            "n_pairwise_gradings": block.n_pairs,
            "n_kers_with_a_disagreement": disagreeing,
            "block": block.to_dict(),
            "ceiling_statement": (
                f"Over {block.n_items} endorsed key event relationships graded by more "
                f"than one endorsed AOP ({block.n_pairs} pairwise gradings), the "
                f"{field} grade has raw agreement "
                f"{_fmt(block.raw_agreement)}, Krippendorff's ordinal alpha "
                f"{_fmt(block.krippendorff_ordinal)} and linear-weighted kappa "
                f"{_fmt(block.kappa_linear)} with a KER-bootstrap 95% interval of "
                f"[{_fmt(block.kappa_linear_ci.get('lo'))}, "
                f"{_fmt(block.kappa_linear_ci.get('hi'))}]."
            ),
        }
    return out


def _fmt(x) -> str:
    return "undefined" if x is None else f"{x:.3f}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--snapshot", default=None,
                    help="path to the pinned AOP-Wiki XML (default AOPWIKI_DUMP_PATH)")
    ap.add_argument("--out", default="docs/benchmark/reference_consistency.json")
    ap.add_argument("--include-under-review", action="store_true",
                    help="add the Under Review tier as a SECOND stratum, reported "
                         "separately; never merged into the endorsed figure")
    ap.add_argument("--check", action="store_true",
                    help="regenerate and compare against the committed file")
    args = ap.parse_args()

    snapshot = Path(args.snapshot) if args.snapshot else default_snapshot_path()
    if not snapshot.exists():
        print(f"snapshot not found: {snapshot}\n"
              f"Set AOPWIKI_DUMP_PATH or pass --snapshot. This figure is a property "
              f"of a PINNED release and is not computable without it.", file=sys.stderr)
        return 2

    statuses = (ENDORSED, UNDER_REVIEW) if args.include_under_review else (ENDORSED,)
    payload = build(snapshot, statuses=statuses)
    text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    out = Path(args.out)

    if args.check:
        if not out.exists():
            print(f"{out} does not exist; run without --check to create it.",
                  file=sys.stderr)
            return 1
        if out.read_text() != text:
            print(f"{out} does not match a regeneration from "
                  f"{payload['snapshot']['sha256'][:12]}.", file=sys.stderr)
            return 1
        print(f"{out} reproduces exactly from snapshot "
              f"{payload['snapshot']['release']} ({payload['snapshot']['sha256'][:12]}).")
        return 0

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text)
    for field, blk in payload["fields"].items():
        print(blk["ceiling_statement"])
    print(f"written: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

### New files: the tests

#### `tests/eval/__init__.py` (0 lines)

```python

```

#### `tests/eval/test_arm_invariance.py` (147 lines)

```python
"""LLM-07. The harness runs offline, in CI, against recorded replies.

Two things are checked here and nothing else: that a comparison the harness
should refuse is refused, and that a deterministic quantity which moves is named
rather than averaged into a delta. The sampled quantities are checked in
`tests/unit/test_eval_metrics.py`, against synthetic data with a known answer.

No model is called. `make eval` is the live path and it refuses to start without
a configured provider rather than degrading to a stub, because a stub's agreement
is not a measurement.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from backend.eval.arms import ArmMismatch, arm_from_fingerprint, check_comparable
from backend.eval.frozen import FrozenFixture, compare_invariants, invariants

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests/fixtures/eval"
REPLIES = ROOT / "tests/fixtures/eval_replies.json"


def _fixtures():
    return [FrozenFixture.load(p) for p in sorted(FIXTURES.glob("KER*.json"))]


pytestmark = pytest.mark.skipif(
    not list(FIXTURES.glob("KER*.json")) or not REPLIES.exists(),
    reason="frozen fixtures or recorded replies absent")


# ── arm identity ─────────────────────────────────────────────────────────────

def test_an_arm_is_the_triple_and_its_id_covers_more_than_the_triple():
    fixture = _fixtures()[0]
    arm = arm_from_fingerprint(fixture.fingerprint)
    assert set(arm.triple) == {"prompt_bundle_sha", "models", "caps"}
    assert len(arm.arm_id) == 12


def test_two_arms_sharing_a_bundle_sha_with_different_prompts_are_refused():
    """LLM-08 blocks this item for exactly this reason."""
    base = dict(_fixtures()[0].fingerprint)
    a = arm_from_fingerprint({**base, "prompt_bundle_sha": "same",
                              "prompt_hashes": {"verdict": "v1:aaa"}})
    b = arm_from_fingerprint({**base, "prompt_bundle_sha": "same",
                              "prompt_hashes": {"verdict": "v1:bbb"}})
    with pytest.raises(ArmMismatch, match="not covering every"):
        check_comparable(a, b)


def test_comparing_an_arm_with_itself_is_refused():
    arm = arm_from_fingerprint(_fixtures()[0].fingerprint)
    with pytest.raises(ArmMismatch, match="nothing differs"):
        check_comparable(arm, arm)


# ── deterministic invariance ─────────────────────────────────────────────────

def test_the_same_fixture_yields_identical_invariants():
    for fixture in _fixtures():
        assert compare_invariants(invariants(fixture), invariants(fixture)) == []


def test_a_moved_invariant_is_named_not_absorbed_into_a_delta():
    fixture = _fixtures()[0]
    before = invariants(fixture)
    after = dict(before)
    after["selected_ids"] = before["selected_ids"][:-1]
    moved = compare_invariants(before, after)
    assert [m["quantity"] for m in moved] == ["selected_ids"]


# ── the harness, end to end ──────────────────────────────────────────────────

def _run(*args, out: Path):
    return subprocess.run(
        [sys.executable, "scripts/eval_harness.py",
         "--arm-a", "ARM_A_ARCHIVED_2026-10-23",
         "--arm-b", "ARM_B_SYNTHETIC_INSTRUMENT_CHECK",
         "--k", "5", "--bootstrap", "200", "--out", str(out), *args],
        cwd=ROOT, capture_output=True, text=True)


def test_the_harness_writes_a_report_over_at_least_three_fixtures(tmp_path):
    out = tmp_path / "eval_report.json"
    result = _run(out=out)
    assert result.returncode == 0, result.stderr
    report = json.loads(out.read_text())
    assert report["N_fixtures"] >= 3
    assert report["k"] == 5
    assert report["arms"]["A"]["id"] != report["arms"]["B"]["id"]
    assert set(report["arms"]["A"]) >= {"prompt_bundle_sha", "models", "caps"}
    assert report["deterministic_invariance"]["passed"] is True
    for axis, block in report["axes"].items():
        assert block["arm_a"]["n_kers"] >= 3
        assert "delta_concordance" in block
        assert "sign_test" in block


def test_the_report_carries_per_axis_agreement_and_a_guarded_kappa(tmp_path):
    out = tmp_path / "eval_report.json"
    assert _run(out=out).returncode == 0
    report = json.loads(out.read_text())
    qu = report["axes"]["quantitative_understanding"]["arm_a"]
    assert qu["constant"] is True
    assert qu["fleiss"]["value"] is None
    assert "constant" in qu["fleiss"]["note"]
    # Biological plausibility abstained on one replicate of KER302, so the rated
    # counts per KER are 4, 5, 5, 5 and Fleiss's kappa is not defined on the
    # collection at all. It is returned as None with the reason, not as a number.
    bp = report["axes"]["biological_plausibility"]["arm_a"]
    assert bp["fleiss"]["value"] is None
    assert "equal number of ratings" in bp["fleiss"]["note"]
    assert bp["not_specified_rate"]["count"] == 1
    assert bp["pooled_concordance"]["point"] is not None


def test_fewer_than_three_fixtures_is_refused(tmp_path):
    only_one = tmp_path / "fixtures"
    only_one.mkdir()
    source = sorted(FIXTURES.glob("KER*.json"))[0]
    (only_one / source.name).write_text(source.read_text())
    result = _run("--fixtures", str(only_one), out=tmp_path / "r.json")
    assert result.returncode == 1
    assert "at least three" in result.stderr


def test_the_live_rater_refuses_without_a_provider_key(tmp_path, monkeypatch):
    """A harness that silently falls back to a stub publishes a stub's agreement."""
    import os

    env = dict(os.environ)
    env.pop("ANTHROPIC_API_KEY", None)
    result = subprocess.run(
        [sys.executable, "scripts/eval_harness.py",
         "--arm-a", "a", "--arm-b", "b", "--rater", "live",
         "--out", str(tmp_path / "r.json")],
        cwd=ROOT, capture_output=True, text=True, env=env)
    assert result.returncode != 0
    assert "needs a configured provider key" in result.stderr
```

#### `tests/unit/test_export_fitness.py` (216 lines)

```python
"""TX-03. The AOP-Wiki export gate measures evidence adequacy, not retrieval.

The run these tests are written against is real: KER 31 v11 passed the old gate
with 16,749 records identified, 25 full texts read, 125 beyond the cap, 7 papers
contributing a statement, zero in-domain study records and zero human-validated
statements. ``partial`` was False, and the gate was correct about what it
measured.
"""
from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient

from backend.assessment.export_fitness import compute_export_fitness, page_block
from backend.models import (
    ConfidenceLevel, ConsiderationResult, EvaluationRecord, KERDetailLevel,
    KERStructure, KeyEventStructure,
)
from backend.models.evaluation import RunCompleteness


def _ke(i, title, wid):
    return KeyEventStructure(id=i, aop_wiki_id=wid, title=title, short_name=i,
                             description="")


def _axis(rating, *, admissible, accepted, sources):
    from backend.models.evaluation import EvidenceConfidence
    return ConsiderationResult(
        rating=rating, evidence_confidence=EvidenceConfidence.INSUFFICIENT,
        narrative="n", uncertainties="u",
        n_admissible=admissible, n_accepted=accepted, n_distinct_sources=sources)


def _record(*, accepted=0, identified=16749, retrieved=25, contributing=7,
            beyond_cap=125, study_records=None, qu_rating=ConfidenceLevel.LOW):
    rec = EvaluationRecord(
        id=str(uuid.uuid4()), ker_id="31", version=11,
        aop_wiki_snapshot_version="68d69ec06e92",
        ker_structure=KERStructure(id="k", aop_wiki_id="31", upstream_ke_id="u",
                                   downstream_ke_id="d",
                                   detail_level=KERDetailLevel.HYPOTHETICAL),
        upstream_ke=_ke("u", "Up", "1"), downstream_ke=_ke("d", "Down", "2"))
    rec.prisma_counts.update({"identified": identified,
                              "fulltext_retrieved": retrieved,
                              "with_statement": contributing})
    rec.completeness = RunCompleteness(queued=150, indexed=retrieved,
                                       contributed=contributing, unread=0,
                                       full_text_cap=60, beyond_cap=beyond_cap,
                                       retrieval_failed=0, threshold_fraction=0.05)
    rec.completeness.partial = False
    rec.tailored_bh = {
        "biological_plausibility": _axis(ConfidenceLevel.MODERATE, admissible=12,
                                         accepted=accepted, sources=3),
        "empirical_support": _axis(ConfidenceLevel.LOW, admissible=9,
                                   accepted=accepted, sources=5),
        "quantitative_understanding": _axis(qu_rating, admissible=6,
                                            accepted=accepted, sources=7),
        "overall_ker_woe": ConfidenceLevel.LOW,
        "rollup_rationale": "matrix",
    }
    rec.study_records = study_records or []
    return rec


@pytest.fixture()
def client(monkeypatch):
    """The app with its store replaced by one record.

    The app module resolves ``_store`` during start-up, so the client is entered
    as a context manager and the store is replaced afterwards. Patching before
    start-up would be overwritten by it.
    """
    import os
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
        monkeypatch.setenv("PONDER_DATA_DIR", tmp)
        import importlib

        import backend.api.app as app_module
        importlib.reload(app_module)
        with TestClient(app_module.app) as api:
            login = api.post("/auth/login", json={"email": "lcladeira@uliege.be",
                                                  "password": "adminponder"})
            assert login.status_code == 200, login.text
            api.headers.update(
                {"Authorization": f"Bearer {login.json()['token']}"})
            yield app_module, api


def _serve(app_module, record):
    """Persist the record in the running app's own store.

    Replacing ``_store`` wholesale is not enough: the request middleware resolves
    a project from the evaluation id before the handler runs, so the record has
    to exist where the middleware looks for it.
    """
    app_module._store.save_evaluation(record)
    return record


# ── the quantities ───────────────────────────────────────────────────────────

def test_read_to_identified_comes_from_prisma_counts():
    fitness = compute_export_fitness(_record()).to_dict()
    assert fitness["read_to_identified"]["identified"] == 16749
    assert fitness["read_to_identified"]["fulltext_retrieved"] == 25
    assert fitness["read_to_identified"]["ratio"] == pytest.approx(25 / 16749)
    assert fitness["read_to_identified"]["beyond_cap"] == 125


def test_per_axis_source_counts_and_validated_fraction_are_reported():
    fitness = compute_export_fitness(_record(accepted=2)).to_dict()
    by_axis = {a["axis"]: a for a in fitness["per_axis"]}
    assert by_axis["empirical_support"]["n_distinct_sources"] == 5
    assert by_axis["empirical_support"]["human_validated_fraction"] == pytest.approx(2 / 9)
    assert fitness["human_validated"]["accepted"] == 6
    assert fitness["human_validated"]["admissible"] == 27


def test_no_composite_score_is_published():
    """A single number would be ranked, thresholded and quoted. There is none."""
    fitness = compute_export_fitness(_record(accepted=1)).to_dict()
    assert fitness["composite_score"] is None
    assert "no defensible weighting" in fitness["composite_note"]


def test_partial_is_untouched_and_reported_with_its_own_meaning():
    fitness = compute_export_fitness(_record()).to_dict()
    assert fitness["partial"] is False
    assert "retrieval-failure measure" in fitness["partial_note"]


def test_it_is_a_safety_check_and_never_an_approval_status():
    fitness = compute_export_fitness(_record(accepted=4)).to_dict()
    assert fitness["may_export"] is True
    assert "never an approval status" in fitness["status_note"]
    assert "validation, endorsement or approval" in fitness["status_note"]


# ── the gate ─────────────────────────────────────────────────────────────────

def test_zero_accepted_on_any_rated_axis_refuses_the_export():
    fitness = compute_export_fitness(_record(accepted=0))
    assert fitness.may_export is False
    assert any("validated by a person" in r for r in fitness.block_reasons)


def test_aopwiki_page_route_returns_403_naming_the_reason(client, monkeypatch):
    app_module, api = client
    record = _record(accepted=0)
    _serve(app_module, record)
    response = api.get(f"/evaluation/{record.id}/aopwiki.html")
    assert response.status_code == 403
    detail = response.json()["detail"]
    assert detail["error"] == "export_refused"
    assert any("validated by a person" in r for r in detail["reasons"])
    assert detail["export_fitness"]["read_to_identified"]["identified"] == 16749


def test_aopwiki_zip_route_is_gated_on_the_same_condition(client, monkeypatch):
    app_module, api = client
    record = _record(accepted=0)
    _serve(app_module, record)
    assert api.get(f"/evaluation/{record.id}/aopwiki.zip").status_code == 403


def test_a_validated_record_exports(client, monkeypatch):
    app_module, api = client
    record = _record(accepted=3)
    _serve(app_module, record)
    assert api.get(f"/evaluation/{record.id}/aopwiki.html").status_code == 200


# ── the page block ───────────────────────────────────────────────────────────

def test_zero_in_domain_study_records_renders_an_explicit_zero():
    """Exports, and says 0. Absent is not the same claim as zero."""
    record = _record(accepted=1)
    block = "\n".join(page_block(compute_export_fitness(record)))
    assert "0 study record(s)" in block or "0 of 0" in block
    assert "applicability" in block


def test_the_block_renders_whether_or_not_the_export_proceeds():
    refused = page_block(compute_export_fitness(_record(accepted=0)))
    allowed = page_block(compute_export_fitness(_record(accepted=3)))
    for lines in (refused, allowed):
        text = "\n".join(lines)
        assert "identified record(s) were read as full text" in text
        assert "validated by a person" in text
        assert "biological plausibility" in text


def test_export_fitness_route_is_available_on_a_refused_record(client, monkeypatch):
    app_module, api = client
    record = _record(accepted=0)
    _serve(app_module, record)
    response = api.get(f"/evaluation/{record.id}/export-fitness")
    assert response.status_code == 200
    assert response.json()["export_fitness"]["may_export"] is False


def test_completeness_route_no_longer_equates_may_export_with_not_partial(
        client, monkeypatch):
    app_module, api = client
    record = _record(accepted=0)
    assert record.completeness.partial is False
    _serve(app_module, record)
    payload = api.get(f"/evaluation/{record.id}/completeness").json()
    assert payload["may_export_aopwiki"] is False
    assert payload["export_fitness"]["partial"] is False
```

#### `tests/unit/test_eval_metrics.py` (158 lines)

```python
"""The replicate-agreement statistics, against synthetic data with a known answer.

Every case here has an answer that can be worked out by hand, which is the point:
a measurement instrument whose own arithmetic is only checked against its own
output measures itself.
"""
from __future__ import annotations

import pytest

from backend.eval.metrics import (
    AxisRun, abstention_flips, clopper_pearson, exact_sign_test, fleiss_kappa,
    jaccard, ker_cluster_bootstrap, max_ordinal_distance, modal_level,
    modal_reproduction, one_sided_lower_bound, pairwise_concordance,
    stability_block, variance_components,
)

AXIS = "biological_plausibility"


def _runs(ker: str, levels, *, kinds=None, votes=None):
    kinds = kinds or [None] * len(levels)
    votes = votes or [()] * len(levels)
    return [AxisRun(ker_id=ker, axis=AXIS, run_id=f"r{i + 1}", level=lv,
                    abstention_kind=kind, vote_levels=tuple(v))
            for i, (lv, kind, v) in enumerate(zip(levels, kinds, votes))]


# ── point estimators ─────────────────────────────────────────────────────────

def test_concordance_of_three_high_and_two_moderate_is_four_tenths():
    """10 pairs, 3 High-High and 1 Moderate-Moderate agree: 4/10."""
    assert pairwise_concordance(["High"] * 3 + ["Moderate"] * 2) == pytest.approx(0.4)


def test_modal_reproduction_counts_the_mode_not_the_majority():
    assert modal_reproduction(["High", "High", "Moderate", "Low", "Low"]) == 0.4


def test_a_tie_between_adjacent_levels_resolves_downward():
    """The same asymmetry rating_vote.combine applies: over-claiming costs more."""
    assert modal_level(["High", "High", "Moderate", "Moderate"])[0] == "Moderate"


def test_not_specified_has_no_ordinal_position():
    assert max_ordinal_distance(["Low", "Low", "Low", "Low", "Not Specified"]) == 0


def test_an_abstention_flip_is_counted_where_the_ordinal_distance_is_blind():
    """ST-10. The most consequential instability the 20-run study found."""
    runs = _runs("302", ["Low"] * 4 + ["Not Specified"],
                 kinds=[None] * 4 + ["model_abstained"])
    assert max_ordinal_distance([r.level for r in runs]) == 0
    assert abstention_flips(runs) == 1


def test_a_failed_call_is_excluded_from_agreement_and_counted_separately():
    runs = _runs("302", ["High", "High", "Not Specified"],
                 kinds=[None, None, "call_failed"])
    block = stability_block(runs, axis=AXIS, b=200)
    assert block.n_runs == 2
    assert block.call_failure_count == 1
    assert block.per_ker["302"]["modal_rate"] == 1.0


def test_a_parse_failure_is_reported_as_its_own_rate():
    runs = _runs("302", ["High", "High", "Not Specified"],
                 kinds=[None, None, "unparseable"])
    block = stability_block(runs, axis=AXIS, b=200)
    assert block.parse_failure_rate["count"] == 1
    assert block.parse_failure_rate["n"] == 3


# ── intervals ────────────────────────────────────────────────────────────────

def test_five_of_five_supports_only_a_probability_above_about_0_55():
    """0.05 ** (1/5) = 0.5493. Perfect agreement at n=5 is not certainty."""
    assert one_sided_lower_bound(0, 5) == pytest.approx(0.549, abs=5e-4)
    assert one_sided_lower_bound(0, 3) == pytest.approx(0.368, abs=5e-4)
    assert one_sided_lower_bound(0, 20) == pytest.approx(0.861, abs=5e-4)


def test_clopper_pearson_on_five_of_five_is_wide():
    lo, hi = clopper_pearson(5, 5)
    assert lo == pytest.approx(0.478, abs=2e-3)
    assert hi == 1.0


def test_the_bootstrap_resamples_kers_and_says_how_many_there_were():
    result = ker_cluster_bootstrap(
        {"a": ["High"] * 5, "b": ["Low"] * 5}, pairwise_concordance, b=200)
    assert result["point"] == 1.0
    assert result["n_clusters"] == 2
    assert "coarse grid" in result["note"]


def test_a_single_cluster_yields_no_interval():
    result = ker_cluster_bootstrap({"a": ["High"] * 5}, pairwise_concordance, b=50)
    assert result["lo"] is None and result["hi"] is None


# ── the statistics that must refuse ──────────────────────────────────────────

def test_kappa_is_undefined_on_a_constant_axis_and_returns_none():
    value, note = fleiss_kappa({"a": ["Low"] * 5, "b": ["Low"] * 5})
    assert value is None
    assert "constant" in note


def test_a_constant_axis_is_flagged_untested_not_reproducible():
    runs = _runs("a", ["Low"] * 5) + _runs("b", ["Low"] * 5)
    block = stability_block(runs, axis=AXIS, b=200)
    assert block.constant is True
    assert block.pooled_concordance["point"] == 1.0
    assert any("UNTESTED" in n for n in block.notes)


# ── between arms ─────────────────────────────────────────────────────────────

def test_the_sign_test_reports_direction_whatever_the_p_value():
    result = exact_sign_test([("Low", "Moderate"), ("Low", "Moderate"),
                              ("Moderate", "Moderate")])
    assert result["up"] == 2 and result["down"] == 0
    assert result["direction"] == "higher"
    assert result["ties_dropped"] == 1
    assert result["p_value"] == pytest.approx(0.5)


def test_jaccard_of_disjoint_sets_is_zero_and_of_empty_sets_is_none():
    assert jaccard([1, 2], [3, 4]) == 0.0
    assert jaccard([], []) is None


# ── variance decomposition ───────────────────────────────────────────────────

def test_without_vote_members_the_decomposition_is_not_identified():
    runs = _runs("a", ["High"] * 5) + _runs("b", ["Low", "Low", "Moderate"])
    result = variance_components(runs, axis=AXIS)
    assert result["identified"] is False
    assert result["within_run"]["concordance"] is None
    assert "NOT identified" in result["note"]


def test_with_vote_members_the_rating_stage_share_is_estimable():
    """Members unanimous within every run, runs splitting between runs.

    Within-run concordance is 1.0 by construction, between-run is 0.5 over two
    runs of one KER, so the share of disagreement attributable to the rating
    stage is 0.0: everything that moved, moved upstream of the rating call.
    """
    runs = _runs("a", ["High", "Moderate"],
                 votes=[("High", "High", "High"),
                        ("Moderate", "Moderate", "Moderate")])
    result = variance_components(runs, axis=AXIS)
    assert result["identified"] is True
    assert result["within_run"]["concordance"] == 1.0
    assert result["between_run"]["concordance"] == 0.0
    assert result["disagreement_share_from_rating_stage"] == pytest.approx(0.0)
```

#### `tests/unit/test_benchmark_agreement.py` (197 lines)

```python
"""ST-02 and ST-03. The agreement block, the clustering refusal, and the ceiling.

The synthetic tables here have answers computed by hand from the definitions, so
the module is checked against arithmetic rather than against itself.
"""
from __future__ import annotations

import csv
import json
import subprocess
import sys
from pathlib import Path

import pytest

from backend.benchmark.agreement import (
    Grading, agreement_block, bowker_symmetry, gwet_ac2, krippendorff_alpha,
    raw_agreement, weighted_kappa,
)

ROOT = Path(__file__).resolve().parents[2]
SNAPSHOT = Path("data/aop-wiki-snapshot.xml")


def _two_rater(pairs, cluster=None):
    out = []
    for i, (a, b) in enumerate(pairs):
        item = f"i{i}"
        out.append(Grading(item=item, rater="reference", level=a,
                           cluster=(cluster or item)))
        out.append(Grading(item=item, rater="ponder", level=b,
                           cluster=(cluster or item)))
    return out


# ── the coefficients, against hand arithmetic ────────────────────────────────

def test_perfect_agreement_gives_raw_one_and_kappa_one():
    g = _two_rater([("High", "High"), ("Low", "Low"), ("Moderate", "Moderate")])
    assert raw_agreement(g) == 1.0
    assert weighted_kappa(g) == 1.0


def test_a_constant_column_makes_the_coefficient_undefined_not_one():
    """Both raters answer Low everywhere: expected disagreement is 0, so 0/0."""
    g = _two_rater([("Low", "Low")] * 5)
    assert raw_agreement(g) == 1.0
    assert weighted_kappa(g) is None


def test_kappa_is_identical_with_and_without_not_specified_rows():
    """ST-02's acceptance. Not Specified has no ordinal position, so it is out."""
    base = [("High", "High"), ("Moderate", "Low"), ("Low", "Low"),
            ("High", "Moderate")]
    with_ns = base + [("Not Specified", "Low"), ("High", "Not Specified")]
    assert weighted_kappa(_two_rater(with_ns)) == weighted_kappa(_two_rater(base))
    assert krippendorff_alpha(_two_rater(with_ns)) == krippendorff_alpha(
        _two_rater(base))


def test_the_not_specified_rate_is_reported_separately():
    block = agreement_block(
        _two_rater([("High", "High"), ("Not Specified", "Low")]),
        rater_a="reference", rater_b="ponder", b=200)
    assert block.not_specified["count"] == 1
    assert block.not_specified["n"] == 4
    assert any("no ordinal position" in n for n in block.notes)


def test_a_degenerate_rater_is_named_even_where_the_coefficients_look_fine():
    """ST-09: a constant rater scores moderately on AC2 and carries no information."""
    pairs = [("High", "Low"), ("Moderate", "Low"), ("Low", "Low"),
             ("Moderate", "Low"), ("High", "Low")]
    block = agreement_block(_two_rater(pairs), rater_a="reference",
                            rater_b="ponder", b=200)
    assert block.degenerate_rater == ["ponder"]
    assert gwet_ac2(_two_rater(pairs)) is not None
    assert any("constant rater carries no information" in n for n in block.notes)


def test_the_signed_difference_shows_a_direction_a_coefficient_cannot():
    block = agreement_block(
        _two_rater([("Low", "Moderate"), ("Moderate", "High"), ("Low", "Moderate")]),
        rater_a="reference", rater_b="ponder", b=200)
    assert block.mean_signed_difference == pytest.approx(1.0)
    assert block.raw_agreement == 0.0


def test_bowker_is_defined_only_where_the_table_is_asymmetric():
    symmetric = _two_rater([("High", "Low"), ("Low", "High")])
    assert bowker_symmetry(symmetric, rater_a="reference",
                           rater_b="ponder")["statistic"] == pytest.approx(0.0)


# ── the clustering refusal ───────────────────────────────────────────────────

def _table(tmp_path, rows) -> Path:
    path = tmp_path / "bench.csv"
    with path.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=["aop_id", "ker_id", "field",
                                                "reference_level", "ponder_level"])
        writer.writeheader()
        writer.writerows(rows)
    return path


def _row(aop, ker, ref, pon):
    return {"aop_id": aop, "ker_id": ker, "field": "evidence",
            "reference_level": ref, "ponder_level": pon}


def _run(*args):
    return subprocess.run([sys.executable, "scripts/benchmark_agreement.py", *args],
                          cwd=ROOT, capture_output=True, text=True)


def test_a_repeated_ker_without_cluster_adjustment_is_refused(tmp_path):
    """ST-02's acceptance. The same KER graded by two AOPs is one cluster."""
    table = _table(tmp_path, [_row("1", "302", "High", "High"),
                              _row("2", "302", "Moderate", "High"),
                              _row("3", "31", "Low", "Low")])
    result = _run("--field", "evidence", "--table", str(table), "--no-cluster")
    assert result.returncode == 1
    assert "not cluster-adjusted" in result.stderr
    assert "302" in result.stderr


def test_the_same_table_runs_when_the_variance_is_cluster_adjusted(tmp_path):
    table = _table(tmp_path, [_row("1", "302", "High", "High"),
                              _row("2", "302", "Moderate", "High"),
                              _row("3", "31", "Low", "Low"),
                              _row("4", "972", "Moderate", "Moderate")])
    result = _run("--field", "evidence", "--table", str(table),
                  "--out", str(tmp_path / "out.json"), "--bootstrap", "200")
    assert result.returncode == 0, result.stderr
    payload = json.loads((tmp_path / "out.json").read_text())
    assert payload["cluster"] == "key event relationship id"
    assert payload["block"]["n_clusters"] == 3
    assert "convenience quantity" in payload["construct_note"]


def test_a_prose_only_field_is_refused_with_the_reason(tmp_path):
    table = _table(tmp_path, [_row("1", "302", "High", "High")])
    result = _run("--field", "biological_plausibility", "--table", str(table))
    assert result.returncode == 1
    assert "human arm" in result.stderr


def test_a_missing_analysis_plan_is_refused(tmp_path):
    table = _table(tmp_path, [_row("1", "302", "High", "High")])
    result = _run("--field", "evidence", "--table", str(table),
                  "--plan", str(tmp_path / "absent.md"))
    assert result.returncode == 1
    assert "pre-registration" in result.stderr


def test_the_criterion_fails_closed_on_a_degenerate_rater(tmp_path):
    table = _table(tmp_path, [_row(str(i), f"k{i}", lv, "Low")
                              for i, lv in enumerate(
                                  ["High", "Moderate", "Low", "High", "Moderate"])])
    result = _run("--field", "evidence", "--table", str(table),
                  "--criterion-lower-bound", "0.40", "--bootstrap", "200",
                  "--out", str(tmp_path / "out.json"))
    assert result.returncode == 1
    payload = json.loads((tmp_path / "out.json").read_text())
    assert payload["criterion"]["passed"] is False
    assert any("Marginal clause" in w for w in payload["criterion"]["why"])


# ── ST-03, the ceiling ───────────────────────────────────────────────────────

@pytest.mark.skipif(not (ROOT / SNAPSHOT).exists(),
                    reason="pinned AOP-Wiki snapshot not present")
def test_reference_consistency_regenerates_identically(tmp_path):
    out = tmp_path / "reference_consistency.json"
    first = subprocess.run(
        [sys.executable, "scripts/reference_consistency.py", "--out", str(out)],
        cwd=ROOT, capture_output=True, text=True)
    assert first.returncode == 0, first.stderr
    payload = json.loads(out.read_text())
    assert payload["fields"]["evidence"]["n_kers_graded_more_than_once"] > 0
    assert len(payload["readings"]) == 3
    check = subprocess.run(
        [sys.executable, "scripts/reference_consistency.py", "--out", str(out),
         "--check"], cwd=ROOT, capture_output=True, text=True)
    assert check.returncode == 0, check.stderr


@pytest.mark.skipif(not (ROOT / "docs/benchmark/reference_consistency.json").exists(),
                    reason="committed ceiling file absent")
def test_the_committed_ceiling_carries_its_snapshot_and_both_readings():
    payload = json.loads(
        (ROOT / "docs/benchmark/reference_consistency.json").read_text())
    assert len(payload["snapshot"]["sha256"]) == 64
    assert payload["snapshot"]["release"]
    joined = " ".join(payload["readings"])
    assert "inflates" in joined and "deflates" in joined
```

#### `tests/unit/test_rating_thresholds.py` (152 lines)

```python
"""NL-64. The acceptance criteria, and the rule that they fail closed.

The behaviour under test is mostly refusal, which is deliberate: the clause this
replaces could be satisfied by a campaign that measured nothing, because its
comparator came from the campaign itself.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.eval.metrics import AxisRun, stability_block
from backend.eval.thresholds import ThresholdError, evaluate, load

PLAN = Path(__file__).resolve().parents[2] / "docs/benchmark/rating_thresholds.json"
AXES = ("biological_plausibility", "empirical_support", "quantitative_understanding")


def _campaign(*, k_kers: int, n: int, agreeing: bool = True,
              parse_failures: int = 0) -> dict:
    """A synthetic campaign with a known answer.

    ``agreeing`` True: every replicate of a KER publishes the same level, so
    concordance is 1.0 and the bootstrap interval is [1, 1]. ``agreeing`` False:
    one replicate per KER dissents, so concordance is the known
    1 - 2(n-1)/(n(n-1)) = 1 - 2/n.
    """
    runs: list[AxisRun] = []
    failures_left = parse_failures
    for axis in AXES:
        for i in range(k_kers):
            base = ("Low", "Moderate", "High")[i % 3]
            for j in range(n):
                kind = None
                level = base
                if not agreeing and j == n - 1:
                    level = "Moderate" if base != "Moderate" else "Low"
                if failures_left and axis == AXES[0] and j == 0:
                    level, kind, failures_left = "Not Specified", "unparseable", failures_left - 1
                runs.append(AxisRun(ker_id=f"K{i}", axis=axis, run_id=f"r{j}",
                                    level=level, abstention_kind=kind,
                                    vote_levels=(level, level, level)))
    report = {"axes": {}, "sign_test": {}}
    for axis in AXES:
        block = stability_block(runs, axis=axis, b=200).to_dict()
        block["paired_delta"] = {"lo": 0.0, "hi": 0.0, "point": 0.0}
        report["axes"][axis] = block
        report["sign_test"][axis] = {"n_pairs": k_kers, "n_discordant": 0, "up": 0,
                                     "down": 0, "p_value": None, "direction": "none"}
    return report


def test_the_committed_plan_loads_and_names_its_four_criteria():
    spec = load(PLAN)
    assert set(spec["criteria"]) == {"C1", "C2", "C3", "C4"}
    assert spec["design"]["K"] == 20 and spec["design"]["n_per_ker"] == 5
    assert spec["design"]["cluster"] == "key event relationship"


def test_the_plan_refuses_a_file_with_no_estimand(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"schema": "ponder.rating_thresholds/1",
                               "design": {}, "criteria": {}, "stopping_rule": {}}))
    with pytest.raises(ThresholdError):
        load(bad)


def test_a_thin_slice_fails_closed_rather_than_passing(tmp_path):
    spec = load(PLAN)
    result = evaluate(spec, _campaign(k_kers=4, n=5), arm="baseline")
    c1 = [c for c in result.criteria if c.id.startswith("C1")]
    assert all(not c.passed for c in c1)
    assert all("FAIL CLOSED" in c.reason for c in c1)
    assert result.passed is False


def test_an_unmeasured_baseline_fails_c2_rather_than_waiving_it():
    spec = load(PLAN)
    assert spec["baseline"]["biological_plausibility"]["concordance"] == "UNMEASURED"
    result = evaluate(spec, _campaign(k_kers=20, n=5), arm="replacement")
    c2 = [c for c in result.criteria if c.id.startswith("C2")]
    assert all(not c.passed for c in c2)
    assert all("named blank" in c.reason for c in c2)


def test_the_baseline_arm_is_not_asked_to_beat_itself():
    spec = load(PLAN)
    result = evaluate(spec, _campaign(k_kers=20, n=5), arm="baseline")
    c2 = [c for c in result.criteria if c.id.startswith("C2")]
    assert all(c.passed for c in c2)
    assert all("IS the baseline" in c.reason for c in c2)


def test_a_sized_perfectly_reproducible_baseline_passes_every_criterion():
    """The known-answer case: concordance 1.0, no parse failure, no shift."""
    spec = load(PLAN)
    result = evaluate(spec, _campaign(k_kers=20, n=5), arm="baseline")
    assert result.passed is True, [c.reason for c in result.criteria if not c.passed]
    c1 = [c for c in result.criteria if c.id.startswith("C1")][0]
    assert c1.value == 1.0


def test_an_arm_below_the_absolute_floor_fails_c1_even_as_the_baseline():
    """Concordance 1 - 2/5 = 0.60 by construction, against a floor of 0.80."""
    spec = load(PLAN)
    measurement = _campaign(k_kers=20, n=5, agreeing=False)
    assert measurement["axes"][AXES[0]]["pooled_concordance"]["point"] == pytest.approx(0.6)
    result = evaluate(spec, measurement, arm="baseline")
    c1 = [c for c in result.criteria if c.id.startswith("C1")]
    assert all(not c.passed for c in c1)
    assert result.passed is False


def test_c4_is_pooled_over_axes_and_four_parse_failures_fail_it():
    """300 observations. 3 failures sit exactly at the 0.01 ceiling and pass;
    4 give a rate of 0.0133 and fail. Per axis the ceiling would be unattainable:
    100 observations with ZERO failures still bound at 0.036."""
    spec = load(PLAN)
    assert evaluate(spec, _campaign(k_kers=20, n=5, parse_failures=3),
                    arm="baseline").passed is True
    result = evaluate(spec, _campaign(k_kers=20, n=5, parse_failures=4),
                      arm="baseline")
    c4 = [c for c in result.criteria if c.id == "C4"][0]
    assert c4.slice_n == 300
    assert c4.passed is False
    assert any("Per-axis parse-failure rates" in n for n in result.notes)


def test_a_missing_sign_test_fails_c3_rather_than_being_skipped():
    spec = load(PLAN)
    measurement = _campaign(k_kers=20, n=5)
    measurement.pop("sign_test")
    result = evaluate(spec, measurement, arm="baseline")
    c3 = [c for c in result.criteria if c.id.startswith("C3")][0]
    assert c3.passed is False and "not optional" in c3.reason


def test_a_measurement_with_no_axis_fails_closed():
    spec = load(PLAN)
    result = evaluate(spec, {"axes": {}}, arm="baseline")
    assert result.passed is False
    assert result.criteria == []


def test_the_plan_records_why_weighted_kappa_is_forbidden():
    spec = load(PLAN)
    forbidden = spec["forbidden_statistics"]
    assert "no ordinal position" in forbidden["weighted_kappa"]
    assert "constant axis" in forbidden["weighted_kappa"]
    assert "abstention-flip" in forbidden["bare_max_ordinal_distance"]
```

#### `tests/unit/test_selection_replay.py` (125 lines)

```python
"""NL-63. The evidence set a rating reads is reproducible once admission is.

The baseline this replaces, measured on the 2026-10-23 records under retired
code: selected supporting spans overlapped between replicates at Jaccard 0.16 to
0.27, and their source papers at 0.53 to 0.80, on a byte-identical corpus. The
cause was a cap applied at admission inside an 8-thread pool, so which statements
survived depended on which HTTP call returned first.
"""
from __future__ import annotations

import json
import uuid
from pathlib import Path

import pytest

from backend.assessment.statement_selection import select_for_rating
from backend.eval.frozen import (
    FrozenFixture, invariants, invariants_from_record, mint_fixture,
)
from backend.models import (
    EvaluationRecord, GroundedStatement, KERDetailLevel, KERStructure,
    KeyEventStructure, PassageSpan, StatementStatus,
)

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures/eval"


def _record(n_per_paper=4, papers=("PMC1", "PMC2", "PMC3")):
    rec = EvaluationRecord(
        id=str(uuid.uuid4()), ker_id="302", version=1,
        aop_wiki_snapshot_version="68d69ec06e92",
        ker_structure=KERStructure(id="k", aop_wiki_id="302", upstream_ke_id="u",
                                   downstream_ke_id="d",
                                   detail_level=KERDetailLevel.HYPOTHETICAL),
        upstream_ke=KeyEventStructure(id="u", aop_wiki_id="1", title="Up",
                                      short_name="u", description=""),
        downstream_ke=KeyEventStructure(id="d", aop_wiki_id="2", title="Down",
                                        short_name="d", description=""))
    rec.pmcids_retrieved = list(papers)
    statements = []
    for pmcid in papers:
        for i in range(n_per_paper):
            span = PassageSpan(pmcid=pmcid, section_xpath="b", paragraph_index=0,
                               char_start=100 - i * 10, char_end=100 - i * 10 + 5,
                               verbatim_quote="xxxxx")
            statements.append(GroundedStatement(
                id=str(uuid.uuid4()), evaluation_id=rec.id,
                consideration_key="biological_plausibility", claim="c", span=span,
                study_design_tier=2, supports=True,
                status=StatementStatus.PENDING))
    rec.statements = statements
    return rec


def test_selection_is_identical_across_replays_of_one_admitted_set():
    record = _record()
    first = [s.id for s in record.statements
             if select_for_rating(record, 30) or s.selected_for_rating]
    second = [s.id for s in record.statements
              if select_for_rating(record, 30) or s.selected_for_rating]
    assert first == second


def test_selection_orders_by_character_offset_inside_a_paragraph():
    """`PassageSpan` has no attribute `start`; the field is `char_start`.

    Spelled `start`, the third sort key resolved to the default on every
    statement and fell through to the statement id, which is a uuid. Selection
    stayed deterministic and stopped being the reading order the module
    documents, and in the 2026-10-23 study 51 of 120 buckets saturated at the cap,
    so the cut kept a uuid-ordered subset of each paragraph.
    """
    record = _record(n_per_paper=4, papers=("PMC1",))
    select_for_rating(record, 2)
    kept = sorted((s.span.char_start for s in record.statements
                   if s.selected_for_rating))
    assert kept == [70, 80], "the cap must keep the earliest spans in the paragraph"


def test_a_shuffled_statement_list_selects_the_same_set():
    import random

    record = _record()
    select_for_rating(record, 5)
    expected = sorted(str(s.id) for s in record.statements if s.selected_for_rating)
    random.Random(7).shuffle(record.statements)
    select_for_rating(record, 5)
    assert sorted(str(s.id) for s in record.statements
                  if s.selected_for_rating) == expected


def test_a_rejected_statement_is_in_neither_population():
    record = _record()
    record.statements[0].status = StatementStatus.REJECTED
    report = select_for_rating(record, 30)
    assert report["admitted"] == len(record.statements) - 1
    assert record.statements[0].selected_for_rating is False


def test_the_fixture_arithmetic_agrees_with_the_live_selection_code():
    """A fixture whose own arithmetic drifts from the code is measuring itself."""
    record = _record()
    fixture = mint_fixture(record, cap=5)
    assert invariants(fixture)["selected_ids"] == invariants_from_record(
        record, cap=5)["selected_ids"]


@pytest.mark.skipif(not list(FIXTURES.glob("KER*.json")),
                    reason="no committed frozen fixture")
def test_every_committed_fixture_replays_to_its_own_invariants():
    for path in sorted(FIXTURES.glob("KER*.json")):
        fixture = FrozenFixture.load(path)
        first, second = invariants(fixture), invariants(fixture)
        assert first == second
        assert first["selected_ids"], path.name


@pytest.mark.skipif(not list(FIXTURES.glob("KER*.json")),
                    reason="no committed frozen fixture")
def test_a_committed_fixture_carries_spans_and_not_quote_text():
    """Span coordinates locate the quote. Copying it into the repository does not."""
    fixture = FrozenFixture.load(sorted(FIXTURES.glob("KER*.json"))[0])
    assert all(s["claim"] == "" for s in fixture.statements)
    assert all(s["start"] is not None for s in fixture.statements)
```

#### `tests/unit/test_rating_vote_axes.py` (165 lines)

```python
"""NL-60 and NL-61. A vote on every rated axis, and a parse failure that is not a level.

NL-60: the k = 3 vote was specific to biological plausibility. Vote members read
an identical evidence set by construction, so the within-run spread is the only
estimate of rating-stage variance with the evidence held fixed — and the
2026-10-23 records cannot produce it for the other two axes, because no two of
their replicates share an evidence set.

NL-61: ``Not Specified`` arrived from two different events. The model answering
Not Specified is a judgement the Handbook allows. A reply that carried no
parseable rating is an instrument failure. Both published the same level, with
``empty_reason`` null, and both abstained the whole indicator through rollup
guardrails 1 and 1b.
"""
from __future__ import annotations

import uuid

import pytest

from backend.assessment import verdict_engine as VE
from backend.models import ConfidenceLevel


class _Replies:
    """A rating client that returns a scripted reply per call."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = 0

    def __call__(self, axis, ctx, client, progress_cb, model):
        self.calls += 1
        return dict(self.replies[min(self.calls - 1, len(self.replies) - 1)])


@pytest.fixture()
def record():
    from backend.models import (
        EvaluationRecord, KERDetailLevel, KERStructure, KeyEventStructure,
    )
    return EvaluationRecord(
        id=str(uuid.uuid4()), ker_id="302", version=1,
        aop_wiki_snapshot_version="68d69ec06e92",
        ker_structure=KERStructure(id="k", aop_wiki_id="302", upstream_ke_id="u",
                                   downstream_ke_id="d",
                                   detail_level=KERDetailLevel.HYPOTHETICAL),
        upstream_ke=KeyEventStructure(id="u", aop_wiki_id="1", title="Up",
                                      short_name="u", description=""),
        downstream_ke=KeyEventStructure(id="d", aop_wiki_id="2", title="Down",
                                        short_name="d", description=""))


# ── NL-60 ────────────────────────────────────────────────────────────────────

def test_the_vote_k_is_no_longer_specific_to_one_axis():
    assert VE._RATING_VOTE_K == 3
    assert VE._BP_VOTE_K == VE._RATING_VOTE_K


@pytest.mark.parametrize("axis", VE.RATED_AXES)
def test_every_rated_axis_is_voted_and_records_its_block(axis, record, monkeypatch):
    replies = _Replies([{"rating": "High", "narrative": "n"},
                        {"rating": "Moderate", "narrative": "n"},
                        {"rating": "High", "narrative": "n"}])
    monkeypatch.setattr(VE, "_llm_topic_verdict", replies)
    chosen, outcome = VE._vote_topic_verdict(axis, {}, object(), None, None, record)
    assert replies.calls == 3
    assert outcome.k == 3 and outcome.counted == 3
    assert outcome.rating == "High"
    assert outcome.agreement == pytest.approx(2 / 3)
    assert outcome.low_agreement is True
    assert chosen["rating"] == "High"


def test_the_vote_cost_and_latency_are_recorded_per_axis(record, monkeypatch):
    monkeypatch.setattr(VE, "_llm_topic_verdict",
                        _Replies([{"rating": "Low", "narrative": "n"}]))
    for axis in VE.RATED_AXES:
        VE._vote_topic_verdict(axis, {}, object(), None, None, record)
    for axis in VE.RATED_AXES:
        assert record.prisma_counts[f"rating_vote_calls_{axis}"] == 3
        assert f"rating_vote_ms_{axis}" in record.prisma_counts
    assert record.prisma_counts["rating_vote_calls_total"] == 9


def test_prisma_counts_stay_a_ledger_of_integers(record, monkeypatch):
    """``prisma_counts`` is typed ``dict[str, int]``; a nested block breaks the store."""
    monkeypatch.setattr(VE, "_llm_topic_verdict",
                        _Replies([{"rating": "Low", "narrative": "n"}]))
    VE._vote_topic_verdict("empirical_support", {}, object(), None, None, record)
    assert all(isinstance(v, int) for v in record.prisma_counts.values())


def test_a_failed_member_is_retried_and_never_counted(record, monkeypatch):
    replies = _Replies([{"__call_failed__": "timeout"},
                        {"rating": "Moderate", "narrative": "n"},
                        {"rating": "Moderate", "narrative": "n"},
                        {"rating": "Moderate", "narrative": "n"}])
    monkeypatch.setattr(VE, "_llm_topic_verdict", replies)
    _, outcome = VE._vote_topic_verdict("empirical_support", {}, object(), None,
                                        None, record)
    assert outcome.failures == 0
    assert outcome.counted == 3
    assert record.prisma_counts["rating_vote_calls_empirical_support"] == 4


def test_two_abstentions_of_three_abstain_the_axis(record, monkeypatch):
    replies = _Replies([{"rating": "Not Specified"}, {"rating": "Not Specified"},
                        {"rating": "High"}])
    monkeypatch.setattr(VE, "_llm_topic_verdict", replies)
    _, outcome = VE._vote_topic_verdict("quantitative_understanding", {}, object(),
                                        None, None, record)
    assert outcome.rating is None
    assert outcome.model_abstentions == 2


# ── NL-61 ────────────────────────────────────────────────────────────────────

def test_an_explicit_not_specified_is_an_abstention_not_a_parse_failure():
    from backend.eval.frozen import classify_reply
    assert classify_reply({"rating": "Not Specified"}) == ("Not Specified",
                                                           "model_abstained")


def test_a_reply_with_no_readable_rating_is_an_instrument_failure():
    from backend.eval.frozen import classify_reply
    assert classify_reply({"narrative": "it depends"}) == ("Not Specified",
                                                           "unparseable")
    assert classify_reply({"rating": "fairly strong"}) == ("Not Specified",
                                                           "unparseable")


def test_a_failed_call_is_neither_of_those():
    from backend.eval.frozen import classify_reply
    assert classify_reply({"__call_failed__": "timeout"})[1] == "call_failed"


def test_the_four_kinds_are_distinguishable_in_agreement_statistics():
    from backend.eval.metrics import AxisRun, stability_block

    runs = [AxisRun("302", "empirical_support", f"r{i}", level, kind)
            for i, (level, kind) in enumerate([
                ("Low", None), ("Low", None), ("Not Specified", "model_abstained"),
                ("Not Specified", "unparseable"), ("Not Specified", "call_failed")])]
    block = stability_block(runs, axis="empirical_support", b=200)
    assert block.call_failure_count == 1
    assert block.parse_failure_rate["count"] == 1
    assert block.not_specified_rate["count"] == 2
    assert block.n_runs == 4
    assert block.abstention_flips["total"] == 2


def test_the_rollup_still_abstains_on_either_kind_and_says_why():
    """The guardrail treats them alike; a reader must not."""
    for kind in ("model_abstained", "unparseable"):
        result = VE.priority_rollup({
            "biological_plausibility": ConfidenceLevel.NOT_SPECIFIED,
            "empirical_support": ConfidenceLevel.HIGH})
        assert result == ConfidenceLevel.NOT_SPECIFIED, kind
    import inspect

    source = inspect.getsource(VE.priority_rollup)
    assert "abstention_kind" in source
    assert "different claims about the same output" in source
```

### New files: the committed documents

#### `docs/benchmark/rating_thresholds.json` (166 lines)

```json
{
  "schema": "ponder.rating_thresholds/1",
  "title": "Rating reproducibility: estimand, design, acceptance criteria and stopping rule",
  "replaces": "the rating clause of OD-53",
  "status": "PRE-COMMITTED, BASELINE NOT YET MEASURED",
  "committed_before_any_result": true,
  "prose": "docs/benchmark/RATING_REPRODUCIBILITY_PROTOCOL.md",
  "estimand": {
    "primary": "For a key event relationship drawn from the frozen fixture, and for one rated axis, the probability that two independent runs of the pipeline over the same frozen corpus publish the same level.",
    "secondary": "The probability that a single run reproduces that KER's modal level.",
    "population": "the NL-41 frozen fixture",
    "generalisation": "to the fixture. It extends to the AOP-Wiki only if the fixture is drawn as a probability sample of it, which the NL-41 sampling frame must state.",
    "is_not": [
      "correctness. Agreement with expert gold is a separate estimand on the OD-48 adjudicated sample.",
      "agreement between a baseline and a replacement. That is C2, and it is a different quantity from test-retest reproducibility."
    ],
    "scale_note": "High, Moderate and Low are ordinal. Not Specified is an abstention with no ordinal position (rating_vote.py:36) and is excluded from every ordinal statistic and analysed as its own binary outcome."
  },
  "design": {
    "K": 20,
    "K_minimum": 20,
    "n_per_ker": 5,
    "n_minimum_per_ker": 5,
    "cluster": "key event relationship",
    "bootstrap_B": 2000,
    "bootstrap_seed": 20261210,
    "axes": [
      "biological_plausibility",
      "empirical_support",
      "quantitative_understanding"
    ],
    "held_fixed": [
      "the corpus: frozen JATS plus a sha256 manifest (NL-37)",
      "the query, deterministic after NL-32",
      "prompt_bundle_sha and every per-prompt hash",
      "model identity and version for every role",
      "every cap, including MAX_STMTS_PER_KEY",
      "quote_window_chars, the span segmenter and the retrieval embedder"
    ],
    "allowed_to_vary": "the provider's sampling. That is the measurement.",
    "excluded": "a run whose fingerprint differs from the locked arm is EXCLUDED by name, not analysed.",
    "nested_level": "within each run, the k vote members of EVERY rated axis are recorded (NL-60). Vote members read an identical evidence set by construction, so the within-run spread estimates rating-stage variance with the evidence fixed and the between-run spread estimates the total.",
    "analysis": "pairwise concordance of the published level with a KER-cluster bootstrap; variance components from the three-level structure (vote member within run, run within KER, KER); Not Specified as a separate binary outcome.",
    "ci_method_correction": "NL-38 specifies a cluster bootstrap by PAPER within KER. That is the right cluster for a per-paper extraction metric and the wrong one for a rating: a rating has one value per run, and papers are not exchangeable units of it. Every rating metric clusters by KER."
  },
  "criteria": {
    "C1": {
      "name": "absolute reproducibility floor",
      "statistic": "lower bound of the 95% KER-cluster-bootstrap interval on pairwise concordance of the published level, per axis",
      "lower_bound_at_least": 0.8,
      "owner_decision": "BS-01",
      "rationale": "At a concordance of 0.80 two runs of the same KER disagree once in five. A published confidence level that changes that often is uninterpretable without its agreement qualifier. The number is a judgement about what a published confidence level means, not a statistic, which is why it is pre-committed and why the agreement qualifier is published beside the level.",
      "applies_to_every_arm": true,
      "note": "An arm that fails C1 is not accepted even if it matches the baseline."
    },
    "C2": {
      "name": "non-inferiority against a frozen baseline",
      "statistic": "TOST on the paired KER-cluster-bootstrap difference in concordance, replacement minus baseline",
      "margin": 0.1,
      "comparator": "the baseline point estimate in the baseline block below, MEASURED AND LOCKED before the replacement arm runs",
      "rationale": "Turning the comparator into a committed constant is what removes OD-53's circularity. A margin of 0.10 is one disagreement in ten runs of the same KER."
    },
    "C3": {
      "name": "no systematic ordinal shift",
      "statistic": "exact two-sided sign test on the signed change in modal level between arms, over the K KERs",
      "alpha": 0.05,
      "scale": [
        "Low",
        "Moderate",
        "High"
      ],
      "note": "Not Specified is excluded here and carried in C4. The direction is reported whatever the p-value."
    },
    "C4": {
      "name": "instrument failure",
      "parse_failure_rate_at_most": 0.01,
      "parse_failure_upper_bound_at_most": 0.03,
      "abstention_non_inferiority_margin": 0.05,
      "rationale": "2 of 60 axis ratings in the 2026-10-23 replicate set (3.3%, 95% CI 0.4 to 11.5) were unparseable verdict replies over 29 and 30 supporting statements, and both propagated to an overall Not Specified through rollup guardrails 1 and 1b. A parse failure is an instrument failure and is not a level.",
      "reported_separately": [
        "evidence-gate abstention",
        "unparseable reply"
      ],
      "pooled_over_axes": true,
      "owner_decision": "BS-02",
      "pooling_rationale": "A parse failure is a property of the verdict call, not of the axis: the three axes share one call path and one reply parser. Pooling is also what makes the ceiling attainable at the committed design. Per axis at K=20, n=5 there are 100 observations and even zero failures leave an exact upper bound of 0.036, above the stated 0.03; pooled over three axes the campaign has 300 observations, where zero failures bound at 0.012, one at 0.018 and two at 0.024. Per-axis rates are reported beside the pooled figure as context. See decision BS-02."
    }
  },
  "stopping_rule": {
    "type": "fixed sample",
    "committed_before_first_run": true,
    "interim_analyses": "one pre-planned futility look at 50% of the runs of each arm. It may stop an arm for FAILURE only. Stopping for failure spends no alpha on the success claim, which is made at the full sample or not at all.",
    "forbidden": [
      "adding KERs or replicates after seeing a result",
      "re-running a KER whose result is disliked",
      "reporting a success claim at an interim look"
    ],
    "thin_slice_rule": "any slice below its minimum n fails CLOSED. The arm is not accepted on the remaining slices."
  },
  "baseline": {
    "_note": "Named blanks until the baseline campaign is run and locked. The checker refuses to evaluate C2 against UNMEASURED and reports C2 as failed closed; it does not treat a blank as no constraint.",
    "arm_id": "UNMEASURED",
    "campaign_id": "UNMEASURED",
    "locked_at": "UNMEASURED",
    "biological_plausibility": {
      "concordance": "UNMEASURED",
      "concordance_ci": "UNMEASURED",
      "modal_rate": "UNMEASURED",
      "parse_failure_rate": "UNMEASURED",
      "abstention_rate": "UNMEASURED"
    },
    "empirical_support": {
      "concordance": "UNMEASURED",
      "concordance_ci": "UNMEASURED",
      "modal_rate": "UNMEASURED",
      "parse_failure_rate": "UNMEASURED",
      "abstention_rate": "UNMEASURED"
    },
    "quantitative_understanding": {
      "concordance": "UNMEASURED",
      "concordance_ci": "UNMEASURED",
      "modal_rate": "UNMEASURED",
      "parse_failure_rate": "UNMEASURED",
      "abstention_rate": "UNMEASURED",
      "discrimination_check": "UNMEASURED"
    }
  },
  "power": {
    "source": "half-width of a 95% interval on pooled concordance, from the only variance estimate available: biological plausibility over the 4 KERs of the 2026-10-23 set, between-KER variance 0.0367 on 3 degrees of freedom.",
    "half_width_by_K_and_n": {
      "K=4": {
        "n=3": 0.259,
        "n=5": 0.233,
        "n=10": 0.212,
        "n=20": 0.2
      },
      "K=10": {
        "n=3": 0.164,
        "n=5": 0.148,
        "n=10": 0.134,
        "n=20": 0.127
      },
      "K=20": {
        "n=3": 0.116,
        "n=5": 0.104,
        "n=10": 0.095,
        "n=20": 0.089
      },
      "K=30": {
        "n=3": 0.095,
        "n=5": 0.085,
        "n=10": 0.077,
        "n=20": 0.073
      }
    },
    "detects": "a shift of about 0.15 in concordance at K=20, n=5. It does not detect 0.05.",
    "driver": "the number of KERs, not the replicates per KER. K=15 is the floor imposed by between-KER variance alone even with unlimited replicates.",
    "revisit": "re-estimate the variance after the baseline campaign and revisit the sizing once.",
    "provisional": true
  },
  "forbidden_statistics": {
    "weighted_kappa": "Not Specified has no ordinal position, and kappa is undefined on a constant axis. Quantitative understanding read Low in 20 of 20 archived runs, giving Pbar = Pe = 1 and kappa = 0/0. A statistic that is undefined on a perfectly agreeing axis is the wrong instrument for a release gate.",
    "fleiss_kappa": "its chance term is the marginal of the same observations, computed from K items; at this K it carries no sampling stability.",
    "bare_max_ordinal_distance": "an axis reading Low, Low, Low, Low, Not Specified scores 0, a perfect result, while flipping between assessable and unassessable. Report the distance and the abstention-flip count together or neither."
  }
}
```

#### `docs/benchmark/RATING_REPRODUCIBILITY_PROTOCOL.md` (192 lines)

````markdown
# Rating reproducibility: the protocol

Status: **committed before any result exists.** Machine-readable form:
`rating_thresholds.json`, which `scripts/check_thresholds.py` reads. Identifier:
NL-64. Replaces the rating clause of OD-53.

**No campaign has been run.** Every baseline number in the threshold file is the
named blank `UNMEASURED`, and the checker refuses to evaluate the non-inferiority
criterion against it. What is committed here is the instrument and the decision
rule, not a result.

## 1. Why the clause this replaces cannot be committed

OD-53 reads "Ratings: no lower than the baseline's own replicate agreement."

1. **The comparator is estimated from the campaign that the test uses.** The
   threshold moves with the data, so no number can be written down in advance,
   and the project's own rule — the threshold file is committed before any result
   exists — cannot be satisfied by it.
2. **The incentive runs backwards.** A noisier baseline lowers the bar, so a
   replacement is easiest to accept exactly when the thing it replaces is worst.
3. **It conflates two estimands.** Replicate agreement is the test-retest
   reproducibility of one arm. Non-inferiority is agreement between arms. A
   replacement can reproduce itself perfectly, disagree with the baseline on every
   KER, and pass.

## 2. The estimand

For a key event relationship drawn from the frozen fixture, and for one rated
axis, **the probability that two independent runs of the pipeline over the same
frozen corpus publish the same level**. Secondary: the probability that a single
run reproduces that KER's modal level.

Both are properties of the instrument over the fixture population. Generalisation
is to the fixture, and extends to the AOP-Wiki only if the fixture is drawn as a
probability sample of it, which the NL-41 sampling frame must state.

Two things this is **not**. It is not correctness; agreement with expert gold is a
separate estimand on the OD-48 adjudicated sample. It is not agreement between a
baseline and a replacement, which is criterion C2 below.

**The scale.** High, Moderate and Low are ordinal. `Not Specified` is an
abstention with no ordinal position (`rating_vote.py:36`), it enters no ordinal
statistic, and it is analysed as its own binary outcome.

## 3. The design

| | |
|---|---|
| Units | K = 20 KERs from the NL-41 fixture, n = 5 independent full-pipeline runs each |
| Cluster | the KER. Every interval resamples KERs, never runs |
| Held fixed | frozen corpus with a sha256 manifest (NL-37); the resolved query; `prompt_bundle_sha` and every per-prompt hash; model identity and version per role; every cap including `MAX_STMTS_PER_KEY`; `quote_window_chars`; the span segmenter; the retrieval embedder |
| Allowed to vary | the provider's sampling. That is the measurement |
| Excluded | a run whose fingerprint differs from the locked arm, by name, never averaged in |
| Nested level | the k vote members of **every** rated axis (NL-60) |

**Why NL-38's clustering is corrected.** NL-38 specifies a cluster bootstrap by
paper within KER. That is the right cluster for a per-paper extraction metric and
the wrong one for a rating: a rating has one value per run, and papers are not
exchangeable units of it. Every rating metric clusters by KER.

**Why the nested level is what makes the decomposition possible.** Vote members
inside one run read an identical evidence set by construction
(`verdict_engine._vote_topic_verdict`), so their spread estimates rating-stage
variance with the evidence FIXED. Replicate runs of one KER differ in the evidence
that selection handed the rating, so their spread estimates the total. The
difference identifies everything upstream of the rating call. The 2026-10-23
records cannot make this comparison: no two of their replicates share an evidence
set, and exactly one axis-run in the whole collection carries a fixed-evidence
repeat.

## 4. The four acceptance criteria

All four are numbers in `rating_thresholds.json`, committed before the first run.

**C1, absolute reproducibility floor.** Per axis, the lower bound of the 95%
KER-cluster-bootstrap interval on pairwise concordance of the published level is
at least **0.80**. At a concordance of 0.80, two runs of the same KER disagree
once in five. The number is a judgement about what a published confidence level
means, not a statistic, which is why it is pre-committed and why the agreement
qualifier is published beside the level. **An arm that fails C1 is not accepted
even if it matches the baseline.** This criterion applies to the baseline arm too:
a floor that only a replacement had to clear would let the first arm set the
standard by being first. See decision BS-01.

**C2, non-inferiority against a frozen baseline.** TOST on the paired
KER-cluster-bootstrap difference in concordance, margin **0.10**. The comparator
is a point estimate measured in a completed baseline campaign and written into the
threshold file **before the replacement arm runs**. That is what removes the
circularity: the comparator becomes a committed constant. The difference is
paired, because both arms run the same KERs and the between-KER variance is common
to both. The checker refuses to evaluate C2 against a blank and refuses to accept
a point delta in place of an interval.

**C3, no systematic ordinal shift.** Over the K KERs, the signed change in modal
level between arms is tested with an exact two-sided sign test, alpha 0.05. The
direction is reported whatever the p-value. `Not Specified` is excluded here and
carried in C4.

**C4, instrument failure.** Unparseable verdict replies at most **1%** with an
upper 95% bound at most **3%**, **pooled over the three axes**; abstention rate
non-inferior to baseline within 0.05 absolute, reported separately for the
evidence gate and for parse failures.

*Why pooled.* A parse failure is a property of the verdict call, not of the axis:
the three axes share one call path and one reply parser. Pooling is also what
makes the ceiling attainable. Per axis at K = 20 and n = 5 there are 100
observations, and even zero failures leave an exact upper bound of 0.036, above
the stated 0.03 — the criterion as written per axis could not be met by a perfect
instrument. Pooled over three axes the campaign has 300 observations, where zero
failures bound at 0.012, one at 0.018, two at 0.024 and three at 0.029. Per-axis
rates are reported beside the pooled figure. See decision BS-02.

*Why the criterion exists at all.* 2 of 60 axis ratings in the 2026-10-23
replicate set (3.3%, 95% CI 0.4 to 11.5) were unparseable verdict replies over 29
and 30 supporting statements, and both propagated to an overall `Not Specified`
through rollup guardrails 1 and 1b.

## 5. The stopping rule

Fixed sample. The threshold file — metrics, margins, K, n, the cluster definition,
bootstrap B and seed, slice minimums — is committed before the first run of each
arm.

- No interim analysis for the success claim. The claim is made at the full sample
  or not at all.
- One pre-planned futility look at 50% of the runs of an arm is permitted, and it
  may stop that arm **for failure only**. Stopping for failure spends no alpha on
  the success claim.
- No adding KERs or replicates after seeing a result, and no re-running a KER
  whose result is disliked.
- **Any slice below its minimum n fails closed.** An axis that abstained in more
  than half of its runs, or a campaign of fewer than K KERs or n replicates, is a
  failure and not a skip, and the arm is not accepted on the remaining slices.

## 6. Power, and what this design can and cannot detect

From the only variance estimate available — biological plausibility over the 4
KERs of the 2026-10-23 set, between-KER variance 0.0367 on 3 degrees of freedom —
the half-width of a 95% interval on pooled concordance:

| K \ n | 3 | 5 | 10 | 20 |
|---|---|---|---|---|
| 4 | 0.259 | 0.233 | 0.212 | 0.200 |
| 10 | 0.164 | 0.148 | 0.134 | 0.127 |
| 20 | 0.116 | 0.104 | 0.095 | 0.089 |
| 30 | 0.095 | 0.085 | 0.077 | 0.073 |

The sizing is driven by the **number of KERs**, not by replicates per KER, which
is the opposite of how a replicate study is usually scoped. K = 15 is the floor
imposed by between-KER variance alone even with unlimited replicates. K = 20 at
n = 5 lands at a half-width of about 0.10; it detects a shift of about 0.15 in
concordance and it does not detect 0.05.

This variance estimate rests on 4 KERs and 3 degrees of freedom. **Re-estimate it
after the baseline campaign and revisit the sizing once.**

## 7. Statistics this protocol forbids, and why

- **Weighted kappa.** `Not Specified` has no ordinal position, and kappa is
  undefined on a constant axis: quantitative understanding read Low in 20 of 20
  archived runs, giving Pbar = Pe = 1 and kappa = 0/0. A statistic that is
  undefined on a perfectly agreeing axis is the wrong instrument for a release
  gate.
- **Fleiss's kappa as a headline.** Its chance term is the marginal distribution
  of the same observations; at this K it carries no sampling stability. It is
  computed, returned as `None` where undefined, and never read as the result.
- **A bare maximum ordinal distance.** An axis reading Low, Low, Low, Low,
  Not Specified scores 0 — a perfect result — while flipping between assessable
  and unassessable and abstaining the whole indicator on that replicate. The
  distance and the abstention-flip count are reported together or not at all.

## 8. The discrimination check that C1 does not perform

An axis that returns one level for every input passes C1 with a concordance of
1.0. Constancy is consistent with a stable measurement and equally consistent with
an axis that cannot discriminate, and no replicate design separates the two. The
campaign therefore reports, per axis, whether any rated level other than the modal
one was ever published across the whole fixture. An axis that never varies is
reported as **untested for discrimination**, not as the reproducible one, and the
C1 result for it carries that sentence.

## 9. Running it

```
make campaign-cost                     # what the design would spend, before anything runs
make check-thresholds MEASUREMENT=eval/campaign_baseline.json ARM=baseline
make check-thresholds MEASUREMENT=eval/campaign_replacement.json
```

Order: run and LOCK the baseline arm first, write its point estimates into
`rating_thresholds.json`, commit that, and only then run the replacement arm.
````

#### `docs/benchmark/ANALYSIS_PLAN_ST02.md` (126 lines)

````markdown
# Analysis plan: agreement between Ponder and the graded AOP-Wiki reference

Status: **committed before any result exists.** Nothing in this file may be
changed after the first run of the benchmark; a change is a new plan with a new
file and the old one stays in git history.

Identifier: ST-02. Ceiling: ST-03. Thresholds for rating reproducibility, which is
a different estimand, live in `rating_thresholds.json`.

## 1. The unit

One **(AOP, KER, field) reference grading**, with the **KER as a clustering
variable**.

The AOP-Wiki grades a relationship *within* an AOP, not a relationship. In the
pinned 2026-10-01 snapshot the endorsed tier holds **340 (AOP, KER) slots over 259
distinct key event relationships**; 56 of those KERs are graded by more than one
endorsed AOP. Collapsing to one row per KER discards real gradings. Treating the
rows as independent understates the variance. So the row is the slot, the cluster
is the KER, and every interval resamples clusters.

## 2. The fields

| Compared | Reference field | Ponder counterpart | Type in the snapshot |
|---|---|---|---|
| yes | `evidence` | the integrated indicator | `confidence-level-type` (`aop-wiki.xsd:508`) |
| yes | `quantitative-understanding-value` | the quantitative-understanding axis | `confidence-level-type` (`aop-wiki.xsd:507`) |
| no | `biological-plausibility` | the biological-plausibility axis | `xs:string` prose (`aop-wiki.xsd:385`) |
| no | `emperical-support-linkage` | the empirical-support axis | `xs:string` prose (`aop-wiki.xsd:386`) |

The two prose fields have no graded counterpart. They move into the human arm,
which becomes a prerequisite of this plan and not a follow-up to it.
`scripts/benchmark_agreement.py` refuses them by name.

**What comparing `evidence` measures.** Ponder's integrated indicator is a Ponder
convenience, not a Handbook element. Agreement with the AOP-Wiki `evidence` grade
measures a Ponder construct against a Handbook one. It is worth measuring and it
is not a validation of a Handbook quantity, and every report this script writes
carries that sentence.

## 3. The scale

High, Moderate and Low are ordinal. **Not Specified has no ordinal position** and
enters no coefficient. For this two-rater benchmark the deletion is at the level
of the ITEM: an (AOP, KER) slot where either side answered Not Specified leaves
the ordinal analysis entirely, so a table containing Not Specified yields exactly
the same coefficient as the same table with those rows removed. The Not Specified
rate is reported separately, with its own exact interval, per rater.

## 4. The reported block

A coefficient is never reported alone. Every field reports:

1. both marginal distributions and the full confusion matrix;
2. raw agreement over within-item pairs;
3. linear-weighted kappa with a 95% KER-cluster-bootstrap interval, B = 2000, seed 20261210;
4. Krippendorff's ordinal alpha;
5. Gwet's AC2;
6. the mean signed ordinal difference with its clustered interval;
7. Bowker's test of marginal homogeneity;
8. the Not Specified rate per rater.

**Why the block and not a coefficient.** Against the endorsed
quantitative-understanding marginal (Low 141, Moderate 101, High 30), a rater that
answers Low for every item — which is what Ponder did in 20 of 20 archived runs —
scores raw agreement 0.518, linear-weighted kappa 0.000, Gwet's AC1 0.403 and
Gwet's AC2 0.564. The AC pair alone would present a constant, information-free
rater as moderately concordant. The marginals are what expose it, and the
criterion below fails on them whatever the coefficient says.

## 5. The criterion

Pre-registered, per field:

- **primary** — the lower bound of the 95% KER-cluster-bootstrap interval on
  linear-weighted kappa exceeds a stated value, passed to the script as
  `--criterion-lower-bound`;
- **marginal clause** — a rater whose rated marginal is concentrated on one level
  FAILS, whatever the coefficient. A degenerate rater is not a concordant one;
- **signed clause** — the mean signed ordinal difference and its interval are
  reported, and a systematic direction is reported whatever the p-value;
- **ceiling clause** — no agreement target in this repository exceeds the measured
  reference ceiling (ST-03) without a written justification in this file.

**The ceiling, measured.** From the pinned snapshot `2026-10-01`
(sha256 `68d69ec06e92…`), over 52 endorsed KERs graded by more than one endorsed
AOP (113 pairwise gradings), the `evidence` grade has raw agreement **0.805**,
Krippendorff's ordinal alpha **0.655**, linear-weighted kappa **0.662** with a
KER-bootstrap 95% interval of **[0.452, 0.828]**. For
`quantitative-understanding-value`, over 42 KERs and 99 pairwise gradings: raw
agreement **0.818**, ordinal alpha **0.753**, linear-weighted kappa **0.728**
with **[0.493, 0.884]**. Regenerate with `make reference-consistency`.

Both readings travel with that figure. Shared authorship inflates it: AOP author
teams overlap, and a grade copied from a sibling AOP is not an independent second
judgement. Legitimate contextual difference deflates it: the same KER can honestly
carry different grades in two AOPs with different stressors or life stages. The
two cannot be separated in this snapshot.

## 6. Sampling, n and the held-out complement

The universe is the 340 endorsed (AOP, KER) `evidence` slots over 259 KERs. A
chosen n states the fraction of that universe it consumes, names the held-out
complement and records the sampling seed. Sampling is **by KER**, not by slot, so
a KER's several gradings travel together and the cluster is not split across the
analysis and the held-out set.

| n (slots) | fraction of the endorsed universe | held out |
|---|---|---|
| 100 | 29.4% | 240 slots |
| 150 | 44.1% | 190 slots |

The power of the criterion, not the width of the interval, sets n: at a true
linear-weighted kappa of 0.60 the criterion "95% lower bound > 0.40" has power
0.72 at n = 100 and 0.85 at n = 150. `scripts/benchmark_power.py` is the ST-08
item that commits that table; until it exists these two rows are provisional and
are labelled so here.

**Seed: 20261210.** Bootstrap B = 2000. Both are constants in the code, not
command-line flags: a seed that can be passed on the command line is a seed that
can be searched over.

## 7. What this plan does not cover

Rating reproducibility (NL-60 to NL-64 and `rating_thresholds.json`), correctness
against expert gold (OD-48), and the two prose axes (the human arm, S-04).
````

#### `docs/benchmark/reference_consistency.json` (314 lines)

```json
{
  "bootstrap": {
    "b": 2000,
    "cluster": "key event relationship id",
    "seed": 20261210
  },
  "fields": {
    "evidence": {
      "block": {
        "bowker": {},
        "confusion": {},
        "degenerate_rater": [
          "AOP:150",
          "AOP:156",
          "AOP:21",
          "AOP:470"
        ],
        "gwet_ac2": 0.8626583293724979,
        "kappa_linear": 0.6615185064650586,
        "kappa_linear_ci": {
          "b": 2000,
          "hi": 0.8276697946373094,
          "lo": 0.4516516228154407,
          "n_clusters": 52,
          "n_resamples_ok": 2000,
          "point": 0.6615185064650586,
          "seed": 20261210
        },
        "krippendorff_ordinal": 0.6554520462251959,
        "marginals": {
          "High": 61,
          "Low": 13,
          "Moderate": 55
        },
        "marginals_by_rater": {
          "AOP:12": {
            "High": 1,
            "Low": 3,
            "Moderate": 3
          },
          "AOP:13": {
            "High": 1,
            "Low": 4,
            "Moderate": 1
          },
          "AOP:15": {
            "High": 1
          },
          "AOP:150": {
            "High": 3
          },
          "AOP:155": {
            "High": 1,
            "Moderate": 5
          },
          "AOP:156": {
            "Moderate": 5
          },
          "AOP:157": {
            "High": 1,
            "Low": 1,
            "Moderate": 4
          },
          "AOP:158": {
            "Low": 1,
            "Moderate": 4
          },
          "AOP:159": {
            "High": 2,
            "Moderate": 5
          },
          "AOP:17": {
            "High": 1,
            "Moderate": 2
          },
          "AOP:21": {
            "High": 3
          },
          "AOP:23": {
            "High": 4,
            "Moderate": 3
          },
          "AOP:25": {
            "High": 4,
            "Moderate": 3
          },
          "AOP:272": {
            "High": 7,
            "Moderate": 3
          },
          "AOP:296": {
            "High": 6,
            "Moderate": 1
          },
          "AOP:38": {
            "High": 1
          },
          "AOP:42": {
            "High": 3,
            "Moderate": 1
          },
          "AOP:455": {
            "High": 2,
            "Moderate": 3
          },
          "AOP:456": {
            "High": 4,
            "Moderate": 2
          },
          "AOP:470": {
            "High": 5
          },
          "AOP:478": {
            "High": 5,
            "Low": 2,
            "Moderate": 5
          },
          "AOP:48": {
            "Low": 1,
            "Moderate": 2
          },
          "AOP:482": {
            "High": 1
          },
          "AOP:483": {
            "High": 3,
            "Moderate": 2
          },
          "AOP:54": {
            "High": 2,
            "Low": 1,
            "Moderate": 1
          }
        },
        "mean_signed_difference": null,
        "n_clusters": 52,
        "n_gradings": 129,
        "n_items": 52,
        "n_pairs": 113,
        "not_specified": {
          "ci_hi": 0.028190969749726368,
          "ci_lo": 0.0,
          "count": 0,
          "n": 129,
          "rate": 0.0
        },
        "notes": [
          "A rater answered one rated level for every item it graded (AOP:150, AOP:156, AOP:21, AOP:470). Its coefficients are not evidence of concordance: a constant rater carries no information, and the criterion must fail on the marginals whatever the coefficient says."
        ],
        "raw_agreement": 0.8053097345132744
      },
      "ceiling_statement": "Over 52 endorsed key event relationships graded by more than one endorsed AOP (113 pairwise gradings), the evidence grade has raw agreement 0.805, Krippendorff's ordinal alpha 0.655 and linear-weighted kappa 0.662 with a KER-bootstrap 95% interval of [0.452, 0.828].",
      "n_kers_graded_more_than_once": 52,
      "n_kers_with_a_disagreement": 14,
      "n_pairwise_gradings": 113
    },
    "quantitative-understanding-value": {
      "block": {
        "bowker": {},
        "confusion": {},
        "degenerate_rater": [
          "AOP:296"
        ],
        "gwet_ac2": 0.8917455751538335,
        "kappa_linear": 0.7283877396090339,
        "kappa_linear_ci": {
          "b": 2000,
          "hi": 0.8840636945900103,
          "lo": 0.4930588990531215,
          "n_clusters": 42,
          "n_resamples_ok": 2000,
          "point": 0.7283877396090339,
          "seed": 20261210
        },
        "krippendorff_ordinal": 0.7529433604164275,
        "marginals": {
          "High": 10,
          "Low": 53,
          "Moderate": 44
        },
        "marginals_by_rater": {
          "AOP:15": {
            "Moderate": 1
          },
          "AOP:150": {
            "Low": 1,
            "Moderate": 2
          },
          "AOP:155": {
            "Low": 5,
            "Moderate": 1
          },
          "AOP:156": {
            "Low": 3,
            "Moderate": 2
          },
          "AOP:157": {
            "Low": 5,
            "Moderate": 1
          },
          "AOP:158": {
            "Low": 3,
            "Moderate": 2
          },
          "AOP:159": {
            "Low": 5,
            "Moderate": 2
          },
          "AOP:21": {
            "Low": 1,
            "Moderate": 2
          },
          "AOP:23": {
            "Low": 2,
            "Moderate": 5
          },
          "AOP:25": {
            "Low": 1,
            "Moderate": 6
          },
          "AOP:272": {
            "High": 3,
            "Low": 5,
            "Moderate": 2
          },
          "AOP:296": {
            "Low": 7
          },
          "AOP:42": {
            "Low": 1,
            "Moderate": 3
          },
          "AOP:455": {
            "Low": 1,
            "Moderate": 4
          },
          "AOP:456": {
            "Low": 2,
            "Moderate": 4
          },
          "AOP:470": {
            "High": 2,
            "Low": 1,
            "Moderate": 2
          },
          "AOP:478": {
            "High": 4,
            "Low": 7,
            "Moderate": 1
          },
          "AOP:482": {
            "Moderate": 1
          },
          "AOP:483": {
            "High": 1,
            "Low": 2,
            "Moderate": 2
          },
          "AOP:54": {
            "Low": 1,
            "Moderate": 1
          }
        },
        "mean_signed_difference": null,
        "n_clusters": 42,
        "n_gradings": 107,
        "n_items": 42,
        "n_pairs": 99,
        "not_specified": {
          "ci_hi": 0.033887999474011485,
          "ci_lo": 0.0,
          "count": 0,
          "n": 107,
          "rate": 0.0
        },
        "notes": [
          "A rater answered one rated level for every item it graded (AOP:296). Its coefficients are not evidence of concordance: a constant rater carries no information, and the criterion must fail on the marginals whatever the coefficient says."
        ],
        "raw_agreement": 0.8181818181818182
      },
      "ceiling_statement": "Over 42 endorsed key event relationships graded by more than one endorsed AOP (99 pairwise gradings), the quantitative-understanding-value grade has raw agreement 0.818, Krippendorff's ordinal alpha 0.753 and linear-weighted kappa 0.728 with a KER-bootstrap 95% interval of [0.493, 0.884].",
      "n_kers_graded_more_than_once": 42,
      "n_kers_with_a_disagreement": 9,
      "n_pairwise_gradings": 99
    }
  },
  "readings": [
    "Shared authorship inflates this figure: AOP author teams overlap, and a grade copied from a sibling AOP is not an independent second judgement.",
    "Legitimate contextual difference deflates it: the Handbook grades a relationship within an AOP, so the same KER can honestly carry different grades in two AOPs with different stressors, species or life stages.",
    "The two cannot be separated in this snapshot. Quote the figure with both readings or do not quote it."
  ],
  "schema": "ponder.reference_consistency/1",
  "snapshot": {
    "filename": "aop-wiki-snapshot.xml",
    "release": "2026-10-01",
    "sha256": "68d69ec06e92b3ca86f5107caed32a318544b4f272de6b9d7a757afaa39a313e",
    "size_bytes": 51986317
  },
  "strata": [
    "WPHA/WNT Endorsed"
  ],
  "universe": {
    "evidence": {
      "distinct_aops": 42,
      "distinct_kers": 259,
      "slots": 340
    },
    "quantitative-understanding-value": {
      "distinct_aops": 42,
      "distinct_kers": 259,
      "slots": 340
    }
  }
}
```

### Not quoted

Four frozen-evidence fixtures (`tests/fixtures/eval/KER{302,31,3356,972}-*.json`, 178 KB total)
and the recorded replies (`tests/fixtures/eval_replies.json`, 17 KB) are data, not source, and
are regenerated by the owner from his own `test_runs/` records with:

```
python scripts/mint_eval_fixture.py test_runs/KER302_r1_record.json \
    test_runs/KER31_r1_record.json test_runs/KER3356_r1_record.json \
    test_runs/KER972_r1_record.json --cap 30 --out tests/fixtures/eval
```

The minting script cross-checks each fixture against `statement_selection.select_for_rating` and
refuses any that disagrees. `tests/eval` and two tests in `tests/unit/test_selection_replay.py`
skip when the fixtures are absent, so a clean checkout without them still passes.
