# Replicate stability of Ponder's axis ratings

Biostatistician review, 2026-12-10. Source tree: Ponder at commit `c74c6b7`, extracted from the
bundle into a private working copy. Data: 21 run records copied from `test_runs/` on the owner's
machine. Nothing was written to `/home/ladeira/ponder_dev/ponder`.

## Declarations, before anything else

1. **No live LLM call was possible.** `.env` is masked, so no provider key exists. Every number below
   comes from the 21 stored records plus code reading. No new replicate was generated, and no claim
   here rests on a run I made.
2. **The records do not come from the audited commit.** All 21 carry `git_commit = ba415d1` with
   `git_dirty = true`. The audited source is `c74c6b7`, which contains two modules that change the
   quantity being measured: `backend/assessment/statement_selection.py` (selection moved out of the
   threaded admission path) and `backend/assessment/rating_vote.py` (a k = 3 vote on biological
   plausibility). Every agreement figure below describes the October pipeline. Each is provisional as
   a description of `c74c6b7`.
3. **One of the 21 records is not a replicate of the other five in its group.** `KER302_r101` differs
   from `KER302_r1..r5` in prompt bundle (`prompt_hashes` 23ef20cd against 2be88ca4), caps
   (`EXTRACTION_WORKERS = 1`, `LLM_MAX_CONCURRENT = 2`, `GATHER_TARGET_PER_KEY = 6`), appraiser model
   (`claude-sonnet-4-6` against `claude-haiku-5-5`), fingerprint schema, statement count (571 against
   147 to 158) and retrieved corpus (PMCID Jaccard 0.26 against the other five). I excluded it from
   the agreement statistics and analysed it separately. The primary set is therefore 4 KERs x 5
   replicates = 20 runs, not 21.
4. **Subsampling: none.** All 21 records were read in full, all statements, all axes.
5. **Substitution: none.**

## Verdict

The plan's OD-54 note is half right, and the half that is wrong is the half it is being used for. The
overall KER level is deterministic given the three axis ratings; I verified that by running
`priority_rollup` over all 64 axis triples. The three axis ratings are LLM output and are not
reproducible, which `verdict_engine.py:36-42` already states in its own module docstring. Modal
reproduction over the primary set is 17/20 for biological plausibility and 18/20 for empirical
support, with per-KER rates between 0.6 and 1.0. The dominant variance source is upstream of the
rating: with the retrieved corpus byte-identical across replicates, the evidence set the rating call
reads overlaps between 16% and 27% (Jaccard on selected supporting spans), and the source papers
behind it overlap between 53% and 80%. The rating stage given a fixed evidence set is **not
identified** by these records: no two replicates share an evidence set, and exactly one axis-run in
the whole collection carries a fixed-evidence repeat.

**Passed its acceptance test.** The owner's table reproduces exactly on the comparable subset, and
the deterministic part of the claim in OD-54 holds: `priority_rollup` returned one value for each of
64 axis triples over 5 repeated calls, and the 21 records contain 5 distinct triples, each mapping to
a single overall value.

**Failed it.** OD-54's stated justification, "the rating is already deterministic", is false for the
three rated axes. The per-axis replicate agreement is 0.85 (biological plausibility) and 0.90
(empirical support) as pooled modal reproduction rates, with cluster-bootstrap intervals of width
0.30 and 0.20 over 4 KERs. OD-53's rating clause is circular as written.

**Not exercised.** Rating-stage variance with the evidence set held fixed; the effect of query
variation; any between-KER inference; the behaviour of `c74c6b7` itself, which no record samples
except the single, configuration-discordant `r101`.

**What the owner must decide.** Whether to extend the k = 3 vote from biological plausibility to the
other two rated axes (three times the rating cost, and the only mechanism in the current code that
measures rating variance with evidence fixed); whether the published artefact carries the agreement
qualifier on every axis; and the absolute reproducibility floor for the threshold file, since the
circular clause in OD-53 has to be replaced by a committed number and that number is a judgement
about what a published confidence level means.

## What I ran, and what I read

**Ran.**

- Extracted the bundle, copied 21 records into a private directory, parsed all of them.
- Recomputed the rating table, per-KER and pooled agreement, Clopper-Pearson intervals, Fleiss
  agreement terms, a KER-level cluster bootstrap (B = 2000, seed 20261210), pairwise Jaccard on
  retrieved PMCIDs, on all extracted statement spans, and on the supporting spans and source papers
  of each axis.
- `priority_rollup` from `backend/assessment/verdict_engine.py` over all 64 axis triples, 5 calls
  each, in the `ponder-test` environment on the extracted copy.
- The design sizing arithmetic for the protocol in section 7.
- `python -m pytest -q -p no:cacheprovider tests/unit -k "vote or select or verdict or rollup or
  determin"`: 89 passed, 2 failed, 829 deselected, 131 s. Both failures are
  `tests/unit/test_evidence_anchors.py::test_no_marker_points_outside_its_topics_selected_evidence`,
  an `IndexError` at `tests/unit/test_evidence_anchors.py:30`, in the test body. It is outside this
  finding and belongs to whoever owns the evidence-anchor path. I did not investigate it further.

**Read.**

- `backend/assessment/verdict_engine.py` (module docstring, `_WOE_MATRIX`, `priority_rollup`,
  `_resolve_axis`, `_vote_topic_verdict`), `backend/assessment/rating_vote.py`,
  `backend/assessment/statement_selection.py`, `backend/api/settings_mgr.py` caps.
- `docs/audit/2026-12-09/PONDER_REVISED_PLAN_2026-12-09.md`: NL-30 to NL-41 and the OD decision table.
- `.claude/agents/team/science/biostatistician.md`, `.../computational-scientist.md`,
  `.claude/agent-team/WORKFLOW.md`.

## 1. The table, reproduced

Primary set, `r101` excluded. Each cell is the count of replicates at that level, out of 5.

| KER | biological plausibility | empirical support | quantitative understanding | overall |
|---|---|---|---|---|
| KER302 | High 3, Moderate 2 | Low 4, Not Specified 1 | Low 5 | Moderate 2, Low 2, Not Specified 1 |
| KER31 | Moderate 4, Not Specified 1 | Low 5 | Low 5 | Low 4, Not Specified 1 |
| KER3356 | Moderate 5 | Moderate 4, Low 1 | Low 5 | Moderate 4, Low 1 |
| KER972 | High 5 | Low 5 | Low 5 | Moderate 5 |

The owner's table matches on every comparable cell. The two differences trace to `r101`: including it
turns KER302 biological plausibility into High 4 / Moderate 2 and empirical support into Low 5 /
Not Specified 1 over n = 6.

**Correction to the query finding.** The owner reports 2 distinct resolved queries for KER302 over 6
runs. The `run_fingerprint.resolved_query` field is absent (null) in `r1..r5` and present only in
`r101`, because the fingerprint schema changed between the two configurations. Among the five
comparable replicates the retrieved PMCID list is identical (pairwise Jaccard 1.00, 60 PMCIDs). The
same holds for KER31 and KER3356. KER972 has one small difference: `r1` against `r2..r5` gives
Jaccard 0.98, one or two papers out of 60. So the query and the corpus were effectively constant
within every primary set, and the apparent query variation is a difference between two code
configurations, not between replicates.

## 2. The statistic, and what this design can carry

**What the scale is.** The published levels are High, Moderate, Low and Not Specified. Only the first
three are ordinal; the code's own vote module orders `("Low", "Moderate", "High")` and treats Not
Specified as an abstention, excluded from the median (`rating_vote.py:36, 119-123`). Any ordinal
statistic (quadratic-weighted kappa, as NL-38 currently specifies; Krippendorff's alpha with an
ordinal metric) is misapplied to a 4-level scale in which the fourth level has no position. Not
Specified has to be analysed as a separate outcome with its own rate.

**The statistic I report.** Replicates are exchangeable, so the natural quantity is the per-KER
probability that two independent runs agree. I report two estimators per KER and axis: the pairwise
concordance, and the modal reproduction rate m/n with an exact Clopper-Pearson interval. Pooling is
over KERs, with KER as the cluster, and a cluster bootstrap for the interval.

| axis | per-KER modal rate (302, 31, 3356, 972) | pooled | cluster-boot 95% CI | mean pairwise concordance |
|---|---|---|---|---|
| biological plausibility | 0.6, 0.8, 1.0, 1.0 | 0.85 | 0.70 to 1.00 | 0.75 |
| empirical support | 0.8, 1.0, 0.8, 1.0 | 0.90 | 0.80 to 1.00 | 0.80 |
| quantitative understanding | 1.0, 1.0, 1.0, 1.0 | 1.00 | 1.00 to 1.00 | 1.00 |

Per-KER Clopper-Pearson intervals for 5/5 are [0.48, 1.00] and for 4/5 are [0.28, 0.99].

**Chance-corrected agreement cannot be reported on this design.** Fleiss's terms over the 4 KERs give
Pbar = 0.750, Pe = 0.465, kappa = 0.533 for biological plausibility and Pbar = 0.800, Pe = 0.605,
kappa = 0.494 for empirical support. Both are arithmetic, and neither is an estimate worth quoting:
the chance term is the marginal distribution of the same 20 observations, computed from 4 items, so
it carries no sampling stability. For quantitative understanding the computation is undefined,
Pbar = Pe = 1 and kappa = 0/0. A statistic that is undefined on a perfectly agreeing axis is the
wrong instrument for a release gate. I recommend concordance with a cluster bootstrap, and no kappa.

**What n = 5 over 4 KERs can and cannot support.** Perfect agreement in 5 replicates is consistent
with a per-run reproduction probability as low as 0.549 (exact one-sided 95% lower bound, 0 failures
in 5). The corresponding bounds are 0.368 at n = 3, 0.741 at n = 10 and 0.861 at n = 20. So KER3356
and KER972, both 5/5, support only the statement that their reproduction probability exceeds about
0.55. At the pooled level the limit is the number of KERs: the between-KER standard deviation of the
biological-plausibility rate is 0.191 on 3 degrees of freedom, and a cluster bootstrap over 4 clusters
has 35 distinct resamples, so the interval is a coarse grid of discrete values and its endpoints
should not be read as precise. The design can show that the instrument is not deterministic, which it
does: a single discordant replicate is proof. It cannot estimate how reproducible the instrument is,
and it cannot compare KERs.

## 3. Sources of variance: what is attributable, what is confounded

The pipeline hands evidence through three stages before a level is published: retrieval of a corpus,
extraction of grounded statements, and the rating call over the statements selected for it.

**Retrieval: constant, and therefore not a source here.** Within each primary set the PMCID list is
identical, with the single KER972 exception at Jaccard 0.98. Whatever varied between replicates, the
corpus did not.

**Extraction: the dominant source, and large.** On the same corpus, the full statement sets of two
replicates overlap at Jaccard 0.074 to 0.194 (span identity: PMCID, paragraph index, character
offsets). Restricting to the evidence each axis rated:

| axis | supporting-span Jaccard, mean per KER | source-paper Jaccard, mean per KER |
|---|---|---|
| biological plausibility | 0.176 to 0.267 | 0.620 to 0.804 |
| empirical support | 0.159 to 0.187 | 0.529 to 0.730 |
| quantitative understanding | 0.013 to 0.157 | 0.287 to 0.597 |

The KER302 empirical-support figure, 0.529 mean (range 0.435 to 0.632), reproduces the 53% quoted in
the `statement_selection.py` docstring for the same axis and KER. Statement counts also vary (93 to
123 for KER31, 127 to 140 for KER972) and the per-axis `queries_issued` ranges from 1 to 8 within a
single KER's replicates.

**Rating given a fixed evidence set: not identified.** No two replicates in the primary set share an
evidence set, so the rating-stage contribution is completely confounded with the extraction
contribution. The records contain exactly one fixed-evidence measurement, in `r101`: a k = 3 vote on
biological plausibility, levels High, High, High, agreement 100%, spread 0. That is one axis-run on
one KER under a configuration that no other record shares. It supports no estimate. It is consistent
with the hypothesis that the rating call is the smaller term, and it is also what KER972 and KER3356
look like between runs, so it does not discriminate.

**Gather loop against extraction: confounded.** Statements carry `origin = "epmc"` and no link to the
retrieval query that surfaced them; `retrieval_log` stores queries with a result count and no
statement ids. The number of gather queries varies run to run, and its effect cannot be separated
from extraction variance in these records.

**Code version: confounded with everything.** The 20 primary records were produced by a pipeline in
which the per-axis cap was applied at admission inside an 8-thread pool, so which statements survived
depended on which HTTP call returned first. `c74c6b7` admits everything that grounds and selects
afterwards in a deterministic order. Any replicate agreement measured on these records is a
measurement of retired behaviour, and using it as the baseline comparator in OD-53 would set the
acceptance threshold from code that no longer runs.

**Comparisons the existing records cannot make.** Rating variance with evidence fixed (except the
single `r101` vote). The effect of query or corpus variation (no replicate pair differs only there).
The gather loop's separate contribution. Any between-KER statement, at K = 4. The behaviour of the
audited commit.

## 4. Quantitative understanding does not behave like the other two

The axis returned Low in all 20 primary runs and in `r101`. Three things make that a different
finding from stability.

First, its evidence base is the *least* stable of the three. Supporting-span overlap between
replicates falls to a mean of 0.013 on KER302, and source-paper overlap to 0.287. The constant level
sits on top of the most variable evidence in the pipeline.

Second, the published payload under the constant level varies in every run. The structured fields
(`response_response`, `time_scale`, `feedback_loops`) and `n_distinct_sources` (2 to 5 within KER31
alone) differ across all five replicates, and the narrative text differs in 20 of 20 runs on every
axis. The variance is in what a reader reads, and the one field that is machine-comparable absorbs
none of it.

Third, 4 KERs all at Low gives the axis no measured discrimination in this sample. Constancy here is
consistent with a stable measurement and equally consistent with an axis that returns Low for every
input, and the data cannot separate the two. The code supports the second reading at least in part:
`priority_rollup` excludes quantitative understanding from the integrated indicator by design
(`verdict_engine.py:521`, verified by running all 64 triples), so the axis is a narrative qualifier
whose level never propagates.

So: do not report quantitative understanding as the reproducible axis. Report it as untested, with
the reason, and give it a discrimination check (does it ever return anything else?) before any
agreement statistic is computed on it.

## 5. The two Not Specified outcomes are instrument failures, not levels

KER302 r5 (empirical support) and KER31 r2 (biological plausibility) both published Not Specified
with `empty_reason = null`, 30 and 29 supporting statements, and a narrative reading that the
qualitative verdict call returned no parseable rating. That is the F8 abstention path at
`verdict_engine.py:676-707`, which fires when the reply does not parse, and it is a different event
from the evidence-gate abstention that `empty_reason` records. Both propagated to an overall
Not Specified through guardrails 1 and 1b.

Rate: 2 of 60 axis ratings, 3.3%, Clopper-Pearson 95% CI 0.4% to 11.5%, ignoring KER clustering.
Counting these as a disagreement in a reproducibility statistic mixes a parse failure with a
substantive change of level. They should be reported as a failure rate beside the agreement figure,
with their own threshold.

## 6. OD-54 and OD-53

**OD-54.** The decision (template the overall narrative) is sound and nothing here argues against it.
Its stated reason is wrong as written. What I verified by running the code: `priority_rollup` is a
pure function of the biological-plausibility and empirical-support levels, stable over 5 repeated
calls on each of 64 triples, and quantitative understanding never changes its output. What the
records show: 5 distinct axis triples across 21 records, each mapping to exactly one overall value.
What the code says about the axes themselves, in its own module docstring at `verdict_engine.py:36-42`:
temperature is not set, these calls are not deterministic, and ratings are "STABLE-IN-PRACTICE but
NOT bit-reproducible". The note in the decision table should say which of the two it means.

**OD-53's rating clause is circular, and I agree with the owner's reading.** "Ratings: no lower than
the baseline's own replicate agreement" has three defects.

1. The comparator is estimated from the same measurement campaign that the test uses, so the
   threshold moves with the data and no result can be committed in advance. The plan's own rule, that
   the threshold file is committed before any result exists, cannot be satisfied by a clause whose
   threshold is a statistic of the result.
2. The incentive runs backwards. A noisier baseline lowers the bar, so a replacement is easier to
   accept precisely when the thing it replaces is worst.
3. It conflates two estimands. Replicate agreement is the test-retest reproducibility of one arm.
   Non-inferiority of a replacement is agreement between arms. A replacement can reproduce itself
   perfectly while disagreeing with the baseline on every KER, and pass.

The replacement is in section 7: measure the baseline once, lock the number into the threshold file,
then test the replacement against the frozen number, and add an absolute floor so that two equally
unreproducible arms cannot both pass.

## 7. The measurement protocol that would answer this

**Estimand, in words.** For a key event relationship drawn from the frozen fixture, and for one rated
axis, the probability that two independent runs of the pipeline over the same frozen corpus publish
the same level. Secondary estimand: the probability that a single run reproduces the KER's modal
level. Both are properties of the instrument, over the fixture population. Generalisation is to that
fixture, and extends to AOP-Wiki only if the fixture is drawn as a probability sample of it, which
the sampling frame in NL-41 must state.

Two things this estimand is not. It is not correctness; agreement with expert gold is a separate
estimand on the OD-48 adjudicated sample. It is not agreement between a baseline and a replacement,
which is the third criterion below.

**Design.**

- Units and clustering: K = 20 KERs (the NL-38 fixture, which already names KER302, KER972 and
  KER3356), n = 5 independent full-pipeline runs per KER. 100 runs per arm. The cluster for every
  interval is the KER. NL-38 currently specifies a cluster bootstrap by paper within KER, which is
  the right cluster for a per-paper extraction metric and the wrong one for a rating; a rating has one
  value per run, and papers are not exchangeable units of it.
- Held fixed: the corpus (frozen JATS plus a sha256 manifest, NL-37), the query (deterministic after
  NL-32), the prompt bundle sha, the model identity and version, every cap including
  `MAX_STMTS_PER_KEY`, the quote window, the segmenter and the embedder. All are already in the run
  fingerprint, and a run whose fingerprint differs from the locked one is excluded, not analysed.
- Allowed to vary: the provider's sampling. That is the measurement.
- Nested level, which is what makes the decomposition possible: within each run, record the k vote
  members for every rated axis, not for biological plausibility alone. Vote members read an identical
  evidence set by construction (`verdict_engine.py:1348-1356`), so the within-run spread estimates
  rating-stage variance with evidence fixed, the between-run spread estimates the total, and the
  difference identifies the extraction and gather contribution. This is the comparison the existing
  records cannot make, and the code already has the mechanism.
- Analysis: variance components from a three-level model (vote member within run, run within KER,
  KER), reported per axis with profile-likelihood intervals; concordance and its intervals from a
  cluster bootstrap by KER, B = 2000, seed recorded. Not Specified is excluded from the ordinal
  comparison and analysed as a separate binary outcome.

**Statistics and acceptance thresholds.** Four criteria, all with numbers written into the threshold
file before the first run.

- **C1, reproducibility floor (absolute).** Per axis, the lower bound of the 95% cluster-bootstrap CI
  on pairwise concordance of the published level is at least 0.80. Reason for the number: at a
  concordance of 0.80, two runs of the same KER disagree once in five, and a published confidence
  level that changes that often is uninterpretable without its agreement qualifier. The number is a
  judgement about the artefact, which is why it is pre-committed and why the agreement qualifier is
  published beside the level. An arm that fails C1 is not accepted even if it matches the baseline.
- **C2, non-inferiority against a frozen baseline.** pi_new minus pi_base is at least -0.10, by TOST
  on the paired cluster-bootstrap difference over the same KERs. pi_base is measured first, in a
  baseline campaign that is completed and locked, and its point estimate is written into the
  threshold file before the replacement arm runs. That removes the circularity in OD-53 by turning
  the comparator into a committed constant.
- **C3, no systematic ordinal shift.** Over the 20 KERs, the signed change in modal level between
  arms (Low < Moderate < High) is tested with an exact sign test, two-sided, alpha 0.05, and the
  direction is reported whatever the p-value. Not Specified is excluded from this test and carried in
  C4.
- **C4, instrument failure.** Unparseable verdict replies at most 1% per axis with an upper 95% bound
  at most 3%; abstention rate (evidence gate plus parse failure, reported separately) non-inferior to
  baseline within 0.05 absolute.

**Power, and what the design can detect.** Using the only variance estimate available, from
biological plausibility on the current 4 KERs (between-KER variance 0.0367 on 3 df, within-KER
p(1-p) term 0.100), the half-width of a 95% interval on pooled concordance is:

| K \\ n | 3 | 5 | 10 | 20 |
|---|---|---|---|---|
| 4 | 0.259 | 0.233 | 0.212 | 0.200 |
| 10 | 0.164 | 0.148 | 0.134 | 0.127 |
| 20 | 0.116 | 0.104 | 0.095 | 0.089 |
| 30 | 0.095 | 0.085 | 0.077 | 0.073 |

Reaching a half-width of 0.10 needs K = 27 at n = 3, K = 22 at n = 5, K = 18 at n = 10, and K = 15 is
the floor imposed by between-KER variance alone even with unlimited replicates. The sizing is driven
by the number of KERs, not by replicates per KER, which is the opposite of how a replicate study is
usually scoped. K = 20 with n = 5 lands at a half-width of about 0.10 and is the minimum I would sign
off; it detects a shift of about 0.15 in concordance, and it does not detect 0.05. The variance
estimate behind this table rests on 4 KERs and 3 degrees of freedom and should be re-estimated after
the baseline campaign, with the sizing revisited once.

NL-38's existing power caveat, "about 60 rating units give a kappa CI of roughly +-0.15", should be
restated: with the KER as the cluster, 20 KERs at n = 3 give a concordance half-width of about 0.116,
and kappa is not estimable at all on an axis that is constant.

**Stopping rule.** Fixed sample. The threshold file (metrics, margins, K, n, cluster definition,
bootstrap B and seed, slice minimums) is committed before the first run of each arm. No interim
analysis for the success claim, no addition of KERs or replicates after seeing a result, and no
re-running of a KER whose result is disliked. One pre-planned futility look at 50% of the runs is
permitted, and it may stop an arm for failure only; stopping for failure spends no alpha on the
success claim, which is made at the full sample or not at all. Any slice below its minimum n (for
example an axis that abstained in more than half of its runs) fails closed, and the arm is not
accepted on the remaining slices.

## 8. Proposed plan tasks

No new prefix is needed. All five sit in the LLM layer, under NL-B, "Deterministic first", because
each one concerns a stage that calls a model or the measurement of such a stage. NL-60 to NL-64 are
free; the plan's highest existing NL identifier is NL-59.

```
- [ ] **NL-60** · P0 · S · **A replicate agreement published for every rated axis**
  *Action:*
  - Extend the k = 3 vote to empirical support and quantitative understanding. The gate is the axis
    name at `verdict_engine.py:672`; `rating_vote.combine` is already axis-agnostic.
  - Store `k`, `levels`, `agreement`, `spread`, `model_abstentions`, `failures` and `low_agreement`
    for every rated axis, and surface the qualifier wherever a level is shown.
  *Done when:* every rated axis in a new record carries a vote block; an axis at or below 2/3
  agreement shows the qualifier in the report and the API; the added cost and latency per KER are
  recorded in the run summary.
  *Depends on:* none (`rating_vote.py` exists).

- [ ] **NL-61** · P1 · S · **An unparseable verdict reply is a failure, not a level**
  *Action:*
  - Separate the two paths that produce Not Specified. An evidence-gate abstention keeps the level
    and its `empty_reason`; a reply that does not parse is retried as the vote members already are
    (`verdict_engine.py:1365-1370`), and if it still fails it is recorded in the failure ledger with a
    stored discriminator field.
  - Exclude parse failures from agreement statistics and report their rate beside the agreement.
  *Done when:* a record distinguishes abstention from parse failure in a stored field; the parse-
  failure rate appears in the run summary; the rollup guardrails state which of the two they fired on.
  *Rationale:* 2 of 60 axis ratings in the 2026-10-23 replicate set (3.3%, 95% CI 0.4 to 11.5%) were
  parse failures over 29 and 30 supporting statements, and both propagated to an overall Not
  Specified through guardrails 1 and 1b.
  *Depends on:* NL-24.

- [ ] **NL-62** · P1 · M · **Variance decomposition of the rating: within run, between runs, between
  KERs**
  *Action:*
  - On the NL-37 frozen corpus, run n = 5 full replicates of each of the 20 NL-41 fixture KERs, with
    per-axis vote members recorded (NL-60).
  - Fit a three-level model (vote member within run, run within KER, KER) and report the variance
    components per axis with intervals. The within-run term is rating-stage variance with the
    evidence set fixed; the between-run term adds gather and extraction.
  *Done when:* the three components are reported per axis with 95% intervals, and the report states
  what share of between-run variance survives when the evidence set is held fixed. The 2026-10-23
  records cannot make this comparison: no two replicates share an evidence set.
  *Depends on:* NL-37, NL-41, NL-60.

- [ ] **NL-63** · P1 · S · **Reproducibility of the evidence set the rating reads, as a release
  metric**
  *Action:*
  - Report per axis and per run the Jaccard overlap of selected supporting spans, and of their source
    papers, against the other replicates on the frozen corpus.
  - Assert in a test that selection is identical across replicates once the admitted set is identical
    (`statement_selection.py` already orders by paper rank, paragraph, span start, statement id).
  *Done when:* a replay with a fixed admitted set gives an identical selected set; the measured
  overlap of the admitted set is published with the determinism report. Baseline to beat, measured on
  the 2026-10-23 records under retired code: selected supporting spans overlapped at Jaccard 0.16 to
  0.27 and their source papers at 0.53 to 0.80 on an identical corpus.
  *Depends on:* NL-37, NL-62.

- [ ] **NL-64** · P1 · M · **Rating reproducibility protocol with pre-committed thresholds (replaces
  the rating clause of OD-53)**
  *Action:*
  - Write the estimand, the design (K = 20 KERs, n = 5 runs, KER as the cluster, corpus and
    fingerprint frozen), the four acceptance criteria (absolute reproducibility floor; non-inferiority
    against a baseline number locked before the replacement runs; exact sign test for ordinal shift;
    a parse-failure ceiling), and the stopping rule (fixed sample, one futility look, fail closed on
    thin slices) into the NL-38 threshold file.
  - Run and lock the baseline campaign first, and write its point estimates into the file.
  - Correct NL-38's CI method for rating estimands: cluster by KER, not by paper within KER.
  *Done when:* the threshold file carries the baseline numbers and is committed before any
  replacement result exists; a script returns pass/fail per criterion and fails closed on thin
  slices; OD-53's rating clause reads against a frozen number.
  *Depends on:* NL-38, NL-41, NL-62.
```

## 9. Proposed fixes, not applied

Three edits to `docs/audit/2026-12-09/PONDER_REVISED_PLAN_2026-12-09.md`. The owner applies them.

```diff
--- a/docs/audit/2026-12-09/PONDER_REVISED_PLAN_2026-12-09.md
+++ b/docs/audit/2026-12-09/PONDER_REVISED_PLAN_2026-12-09.md
@@ line 1571
-| OD-54 | Template the overall WoE narrative instead of generating it? | NL-34 | Yes; the rating is already deterministic. |
+| OD-54 | Template the overall WoE narrative instead of generating it? | NL-34 | Yes. The OVERALL level is deterministic given the three axis ratings (`priority_rollup`, verified over all 64 triples; the 21 replicate records contain 5 triples, each mapping to one value). The AXIS ratings are LLM output and are not reproducible (`verdict_engine.py:36-42`; measured modal reproduction 17/20 and 18/20 on the 2026-10-23 set). Templating removes the narrative's variance and leaves the axis variance to NL-60..NL-64. |
```

```diff
@@ line 1570
-| OD-53 | Non-inferiority margins | NL-28, NL-30..35, NL-38 | Closed-vocabulary fields: δ = 0.02 F1. Corpus recall: δ = 0.05. Ratings: no lower than the baseline's own replicate agreement. |
+| OD-53 | Non-inferiority margins | NL-28, NL-30..35, NL-38, NL-64 | Closed-vocabulary fields: δ = 0.02 F1. Corpus recall: δ = 0.05. Ratings, per axis, all three pre-committed (NL-64): (a) lower bound of the 95% cluster-bootstrap CI on replicate concordance ≥ 0.80 in absolute terms; (b) concordance no more than 0.10 below a baseline number measured and LOCKED before the replacement arm runs; (c) no systematic ordinal shift by exact sign test. The old clause compared a replacement against a comparator estimated from the same campaign, which no threshold file can commit in advance and which rewards a noisier baseline. |
```

```diff
@@ NL-38, the CI-method and power bullets
-  - Pre-register the metrics, the non-inferiority margins (OD-53), the CI method (cluster bootstrap by paper within KER, 2,000 resamples), per-slice minimums, and cost and latency ceilings. The threshold file is committed **before** any result exists.
+  - Pre-register the metrics, the non-inferiority margins (OD-53), the CI method (cluster bootstrap, 2,000 resamples; cluster by paper within KER for per-paper extraction metrics, by KER for every rating metric, since a rating has one value per run), per-slice minimums, and cost and latency ceilings. The threshold file is committed **before** any result exists.
-  - Downstream: per-axis quadratic-weighted κ no lower than the baseline's own replicate κ (TOST), plus a sign test for ordinal shift.
-  - Power caveat: about 60 rating units give a κ CI of roughly ±0.15. Rating-level equivalence therefore guards against systematic shift; it is not proof of equality.
+  - Downstream: per-axis replicate CONCORDANCE against the locked baseline number (TOST, margin 0.10), plus an exact sign test for ordinal shift. No weighted κ: "Not Specified" has no ordinal position (`rating_vote.py:36`), and κ is undefined on a constant axis (quantitative understanding was Low in 20 of 20 runs, Pbar = Pe = 1).
+  - Power: with the KER as the cluster, K = 20 at n = 3 gives a concordance half-width of about 0.116 and K = 20 at n = 5 about 0.104; K = 15 is the floor set by between-KER variance alone. The design detects a shift of about 0.15, not 0.05. The variance behind this rests on 4 KERs (3 df) and is re-estimated after the baseline campaign.
```

## Appendix. Figures quoted, and where they came from

| quantity | value | source |
|---|---|---|
| records read | 21 (20 in the primary set) | `test_runs/*_record.json` |
| KER302 r101 corpus overlap with r1..r5 | Jaccard 0.26 | `pmcids_retrieved` |
| within-set corpus overlap | 1.00 (KER302, KER31, KER3356); 0.98 for KER972 r1 | `pmcids_retrieved` |
| full statement-set overlap between replicates | Jaccard 0.074 to 0.194 | span identity over `statements` |
| modal reproduction, biological plausibility | 17/20 pooled, 0.6 to 1.0 per KER | `tailored_bh` |
| modal reproduction, empirical support | 18/20 pooled, 0.8 to 1.0 per KER | `tailored_bh` |
| quantitative understanding | Low in 21/21 | `tailored_bh` |
| distinct narratives | 20 of 20 on each axis | `tailored_bh.*.narrative` |
| parse failures | 2 of 60 axis ratings, 3.3% [0.4, 11.5] | `tailored_bh`, narrative text |
| `priority_rollup` stability | 64 triples x 5 calls, one value each | ran `verdict_engine.priority_rollup` |
| `r101` fixed-evidence vote | High, High, High; agreement 1.00; spread 0 | `topic_results.*.extra.vote` |
