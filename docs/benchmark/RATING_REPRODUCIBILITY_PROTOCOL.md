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
