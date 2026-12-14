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
