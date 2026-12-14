# Lane ST: evidence evaluation, measurement and benchmark design
> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.

*Ponder full-scope audit, 2026-12-02. Lane tag for new issues: `ST`. Scope: how evidence is
counted, weighted and converted into a rating; the statistical defensibility of every number the
product reports; the benchmark and agreement design; the quantitative and uncertainty layer.
Roadmap topic 14 (items R-20, R-32, R-40, S-01 to S-14) plus V-03 and V-08 on the counting side.*

---

## 1. Scope and method: what was run, what was read

### 1.1 What was run

The 2026-10-30 screening could not execute the backend suite because the project virtualenv's
interpreter symlinks outside the granted paths. That is still true of `/home/ladeira/Ponder/.venv`
(its `bin/python` points at `~/.local/share/uv/python/cpython-3.12-linux-x86_64-gnu`, which is not
granted). It is **not** true of the second virtualenv in the same directory:
`/home/ladeira/Ponder/.venv-agent/bin/python3.12` resolves to
`~/.claude-science/conda/envs/ponder-llm/bin/python3.12`, which runs. The repository was copied to
a writable workspace (excluding `data/`, `frontend/` and `.git`, with `test_runs/` symlinked back)
and the suite was executed against that interpreter.

| What | Command | Result |
|---|---|---|
| Backend unit suite | `pytest tests/unit` on `.venv-agent`, `test_agent_profiles.py` excluded | **848 passed, 2 failed, 1 skipped, 53 errors** (see §1.2) |
| Statistics-relevant modules | `pytest tests/unit/test_verdict_engine.py test_statement_selection.py test_quantitative_object.py test_review_endpoint.py test_concordance.py test_models.py` | **108 passed, 0 failed** |
| V-09 invariant | `python -O` against `priority_rollup` with `_WOE_MATRIX[Low]["Low"]` forced to `High` | **returns `High`**; the invariant does not hold (§4, V-09) |
| S-02 clause (a) | AST import-graph walk over `backend/**/*.py` | **passes today**, but nothing enforces it (§4, S-02) |
| 20-run replicate statistics | recomputed from `test_runs/KER*_r*_{record,summary}.json` | §3.1 |
| AOP-Wiki reference marginals and internal consistency | `lxml.iterparse` over `data/aop-wiki-snapshot.xml` (52 MB, read-only) | §3.4 |
| Sample size and criterion power | Monte Carlo under the **observed** endorsed marginals, 600-800 replicates per cell | §6.2 |

Two accommodations were needed and both are declared as deviations. First, `torch` in
`.venv-agent` is broken (`ImportError: cannot import name 'data' from partially initialized module
'torch.utils'`), so `sentence_transformers` cannot be imported; a workspace-local `conftest.py`
stubs it. The stub is sound for this suite because `PassageStore` builds the encoder lazily and no
unit test exercises it; `tests/unit/test_agent_profiles.py` could not be collected at all and was
excluded. Second, `frontend/` was not copied, so one test that reads a `.tsx` file fails on path.

### 1.2 Suite result, and what the failures actually are

With `test_runs/` symlinked back the suite reports **848 passed, 2 failed, 1 skipped, 53 errors**
in 135 s. Every failure and error resolves to one of two missing-input clusters, neither of which
is a code defect:

* **`tests/fixtures/aop/` is an empty directory.** `git ls-files tests/fixtures/aop` returns 0
  files and the directory on disk holds nothing, so `two_ker_aop.xml` is absent. Every test in
  `test_aop_layer.py`, `test_aop_authoring.py` and `test_aop_cancellation.py` that loads it errors
  with `FileNotFoundError` at `backend/ingestion/aopwiki.py:138`: **53 errors** (24 in
  `test_aop_authoring.py`, 21 in `test_aop_layer.py`, 8 in `test_aop_cancellation.py`) plus one
  failure. This is a real, reproducible breakage of the committed suite, not an artefact of the
  copy.
* **`tests/unit/test_evidence_anchors.py` reads `test_runs/`**, which `git ls-files test_runs`
  reports as 0 files. With the directory present, 36 of its 37 tests pass. On a clean checkout all
  22 that call `_archived()` (`test_evidence_anchors.py:30`) fail with `IndexError`. This is the
  test-side face of roadmap item D-05.

Measured once: **22 unit tests depend on an untracked directory and 53 more on an empty fixture
directory**, so the suite a new contributor runs is not the suite the project runs.

### 1.3 What was read, not run

No pipeline run, no provider call, no network call. The live `data/causality.duckdb` was not
opened (a `.wal` sits beside it and a backend may hold it). `backend/synthesis/report.py`,
`backend/api/app.py`, `docs/PHASES.md`, `docs/DECISIONS.md`, `frontend/src/components/EvaluationPanel.tsx`
and `scripts/reference_run.py` were read, not executed. The front end was not built or type-checked;
that belongs to another lane.

---

## 2. Inventory: how a statement becomes a rating

Line numbers are as read on 2026-12-02 and differ from the 2026-10-30 status lines in several
places (§5 of this report records the corrections).

### 2.1 The chain

| Step | Where | What it does | Deterministic? |
|---|---|---|---|
| Admission | `verdict_engine.py:335` | every statement whose status is not `REJECTED` is admissible; `PENDING` counts | yes |
| Selection | `statement_selection.py:71-122`, called from `verdict_engine.py:149-162` | per `(axis, polarity)` bucket, sort by paper relevance rank → paragraph → span start → id, keep the first `MAX_STMTS_PER_KEY` | yes |
| Evidence context | `verdict_engine.py:328-399` | per axis: `supporting`, `counter`, `n_sources` = `len({pmcid})` over **supporting only** (`:381`), admitted-vs-selected counts | yes |
| Advisory count anchor | `verdict_engine.py:402-442` | returns `{"__n_stressors__": n}` only, for empirical support only; no grade derived | yes |
| Rating call | `verdict_engine.py:672-675` | `biological_plausibility` runs `k = _BP_VOTE_K = 3` (`:1345`, `:1348-1393`); the other two axes run `k = 1` | **no** |
| Vote combination | `rating_vote.py:101-138` | ordinal median over surviving votes; ≥2 model abstentions abstains the axis; failed calls retried once then excluded; even-split ties resolve downward | yes, given the votes |
| Axis effort | `verdict_engine.py:554-590` | `n_distinct_sources`, `queries_issued`, `counter_queries_issued`, `n_admissible`, `n_accepted` | yes |
| Confidence band | `verdict_engine.py:686`, `:719`, `_parse_confidence` at `:1630-1649` | `0→Insufficient, 1→Low, 2→Moderate, ≥3→High` from the distinct-PMCID count | yes |
| Roll-up | `verdict_engine.py:465-483` (`_WOE_MATRIX`), `:507-550` (`priority_rollup`) | 3×3 lookup on (BP, empirical) plus three guardrails | yes |
| Overall narrative | `verdict_engine.py:820-878` | rating fixed by the matrix; prose from one LLM call | rating yes, prose no |

The architecture is honest about its own split: `verdict_engine.py:21-40` names which parts are
deterministic and which are LLM-reasoned, and `:42` states plainly that ratings are
"STABLE-IN-PRACTICE but NOT bit-reproducible". The measurement problem is not that the design hides
the sampling. It is that **every number the product publishes about that sampling describes a
configuration the product no longer runs** (§3.1).

### 2.2 The roll-up operator, stated exactly

`_WOE_MATRIX` (`verdict_engine.py:465-483`), rows = biological plausibility, columns = empirical
support:

|  | emp High | emp Moderate | emp Low |
|---|---|---|---|
| **BP High** | High | Moderate | Moderate |
| **BP Moderate** | Moderate | Moderate | Low |
| **BP Low** | Low | Low | Low |

Guardrails, in order (`:531-550`): BP `Not Specified` → overall `Not Specified`; empirical
`Not Specified` → overall `Not Specified`; a bare `assert` that a `High` result implies BP `High`
and empirical ≥ `Moderate`; a one-level downgrade when `genuine_unexplained_inconsistency` is set.
Quantitative understanding is **not** an input (`:521`).

This is a stated decision table over an ordinal scale, not an arithmetic rule, and that is the
right shape. Three things about it are not defensible as they stand, and they are taken up in
§4 (V-09), §3.3 and §6.

### 2.3 The quantitative and uncertainty layer

`quantitative_object.py` (196 lines) is a deterministic regex detector over the **verbatim quote**
(not the model's paraphrase, `:152-153`) plus the dossier's quantitative register, answering one
binary question: is there an equation, a named point estimate with units, or a lag measured from a
time course. It counts direction-only phrases separately (`:70-77`, `:155-156`) so that "nothing
quantitative was found" can be distinguished from "the detector missed the obvious". It is
conservative by design and says so. Two paired dose spans on one study record promote to
`has_point_estimate` (`:167-177`).

This module is the best-reasoned measurement object in the assessment package. It has no rate, no
threshold and no published proportion, which is exactly why it is defensible.

Against it, dose, temporal and incidence concordance are **free-text string fields** on
`StudyEvidenceRecord` (`models/evaluation.py:178-180`), with no value, no unit and no comparability
across records. `same_experiment` (`:177`) is the one field that carries the arm-matching
distinction, and `handbook_empirical_counts` (`domain_scope.py:270-303`) reports
`records_arm_undetermined` separately instead of folding it either way. That is correct handling.
But it means the only quantitative objects the system can aggregate are **counts of records**, and
the only uncertainty representation anywhere in the record is prose: `ConsiderationResult.uncertainties`
(a string), `measurability_constraints` (a string), `empty_reason` (a string) and
`abstention_kind` (a four-value enum). There is **no interval, no variance, no posterior and no
probability anywhere in the model layer.** The one numeric uncertainty quantity in the product is
the vote agreement fraction (`rating_vote.py:51-56`), which is a proportion of three.

### 2.4 The committed result files

| File | What it holds | Generator | Reproducible |
|---|---|---|---|
| `ker_assessment_census.csv` | 2,381 rows; `ker_id, n_aops, woe_rating_best, qu_rating_best`, per-field character counts, per-field presence booleans | none in the repository | no |
| `ker_topic_completeness.csv` | 16 rows: per AOP-Wiki field, `n_any`, `pct_any`, `n_substantive`, `pct_substantive`, median and max chars | none | no |
| `ker_topic_completeness_per_ker.csv` | per-KER character counts, same fields | none | no |
| `aop_full_assessment.csv` | 599 rows: `aop_id, title, oecd_status, n_kers, n_full_lenient, n_full_strict` | none | no |
| `evidence_binding_metrics.json` | citation-binding figures for **one** evaluation (`869537cb-…`, KER 302 v11) | none | no |

All five are untracked (`git ls-files --error-unmatch ker_assessment_census.csv` → "Did you forget
to `git add`?"). None carries a snapshot release, a snapshot hash or a code version. The four CSVs
state percentages without stating their denominator inside the file: `pct_any` for "KER description"
is 30.5% on `n_any` = 726, which implies a denominator of 2,381, but the file never says so.

The statistical claim each supports is narrow and should be stated as such: the three completeness
files support **descriptive coverage statements about the AOP-Wiki snapshot** ("30.5% of KERs carry
a description"), which are census quantities and need no inference. `aop_full_assessment.csv`
supports the same at AOP level. `evidence_binding_metrics.json` is the only one that makes a claim
about **Ponder's own behaviour**, and it is the one with n = 1 (§3.2).

---

## 3. Findings

Severity: **critical** = a published number is wrong or describes something other than what it is
presented as; **high** = a measurement the product depends on cannot be taken or cannot be read;
**medium** = a defensibility defect with no current external claim attached; **low** = cleanup.

### 3.0 Every currently reported number that is indefensible as presented

Direct answer to the lane's second question. "Presented as" is what a reader would take the number
to mean; "is" is what it measures.

| # | Number, and where it is published | Presented as | What it is | § |
|---|---|---|---|---|
| 1 | "the set of papers read was identical in every replicate (Jaccard 1.00)" (`report.py:22-23`, every exported report; `PHASES.md:118`) | the papers the rating read were the same every time | the **retrieved** corpus, which is 1.000 on 3 of 4 KERs and 0.993 on the fourth; the papers the ratings read have mean pairwise Jaccard 0.287 to 0.804 | 3.1b |
| 2 | "73% of statements recurred from the same passage" (`report.py:23-24`) | a reproducible recurrence rate | not reproducible under any definition tried: 0.551 pairwise, 0.811 any-other-replicate; no generator exists | 3.1c |
| 3 | "9 of 16 rating calls were unanimous" (`report.py:25`) | 16 rating calls, 56% unanimous | 12 calls plus 4 deterministic matrix outputs, one axis degenerate; 4 of 8 (Wilson CI [0.215, 0.785]) once both are removed; no interval given | 3.1d |
| 4 | "Ratings are stable in practice" (`report.py:607`) | a stability characterisation | half the discriminating rating cells changed level across replicates of an identical pinned query | 3.1d |
| 5 | All of 1-4, framed as "Measured over 20 runs" | the product's behaviour | `claude-haiku-5-5` at k = 1 with no prompt bundle sha, against today's `claude-sonnet-5-5` default at k = 3 on the anchoring axis | 3.1a |
| 6 | "statement counts held to about ±10%" (`PHASES.md:120`) | a bound | holds on 3 KERs of 4; KER31's replicate range is 27.9% of its own mean | 3.1e |
| 7 | `resolution_rate_pct: 84.9` (`evidence_binding_metrics.json`) | a citation-binding rate for the product | one assessment of one KER under a non-default configuration; 252 clustered citations, n(runs) = 1 | 3.2 |
| 8 | "Evaluation harness: quote faithfulness, verdict-variance contract ✅" (`PHASES.md:15`, `:122`) | a variance measurement exists | `test_verdict_variance` drives one deterministic fake and asserts `agreement == 1.0`; no model is called | 3.1, R-20 |
| 9 | "agreement 67%" per BP rating (`rating_vote.py:91`) and `bp_vote_agreement_pct` (`verdict_engine.py:757-758`) | a reproducibility percentage comparable with the other PRISMA rates | 2 of 3 draws; Wilson CI [0.208, 0.939]; `low_agreement` is identically "not unanimous" | 3.7 |
| 10 | `evidence_confidence` written to every new record (`verdict_engine.py:686`, `:719`) under a rubric claiming independence, consistency and low bias (`:116-123`) | a confidence band | `len({pmcid})` over supporting statements, withdrawn from display by decision D-06 but still stored, and asserted as `HIGH` by two tests even when the rating call failed entirely | 3.10 |
| 11 | `pct_any` / `pct_substantive` (`ker_topic_completeness.csv`) | field-completeness percentages | correct as census quantities, but the denominator (2,381) appears nowhere in the file and the file has no generator, snapshot or hash | 2.4 |
| 12 | `woe_rating_best` (`ker_assessment_census.csv`) | the AOP-Wiki rating for a KER | the **maximum** over the AOP-specific gradings (verified: in all 73 census rows whose AOP gradings disagree, the census value equals the maximum and never the minimum); 32.1% of multiply-graded endorsed KERs disagree, so "best" is an upward-biased collapse of a real disagreement | 3.4 |

### 3.1 CRITICAL: The reproducibility sentence printed in every exported report describes a configuration the product no longer runs

`backend/synthesis/report.py:19-26` defines `_MEASURED_REPRODUCIBILITY` and `:607-609` appends it
to the methods block of **every exported report**, under the lead sentence "Ratings are stable in
practice but not reproducible byte for byte." The same four figures appear at `docs/PHASES.md:118-122`.
The sentence reads:

> Measured over 20 runs (4 relationships x 5 replicates): the set of papers read was identical in
> every replicate (Jaccard 1.00), 73% of statements recurred from the same passage cut at slightly
> different boundaries, 30% recurred with a byte-identical quote, and 9 of 16 rating calls were
> unanimous across five replicates.

The archived runs are in `test_runs/` (`KER302_r1-r5` plus `r101`, `KER31_r1-r5`, `KER3356_r1-r5`,
`KER972_r1-r5`). Every figure above was recomputed from them.

**(a) The configuration.** Every one of the 20 runs carries
`run_fingerprint.models = {extraction: claude-haiku-5-5, verdict: claude-haiku-5-5}` and **no**
`prompt_bundle_sha`. The product's current default verdict model is `claude-sonnet-5-5`
(`backend/llm_provider.py:88`). None of the 20 records carries a `vote` key under
`topic_results["biological_plausibility"].extra`; only `KER302_r101` does, and that run used
`claude-sonnet-4-6` with `EXTRACTION_WORKERS: 1` and produced 571 statements against a 20-run mean
of 152.2 for the same KER (`test_runs/reference_run_metrics.json`). So the published figures were
measured on a different verdict model, with k = 1 instead of today's k = 3 on the anchoring axis,
and before the admission/selection split landed (`selected_for_rating` is absent from every stored
statement). They are not stale by a version; they describe a different instrument.

**(b) "the set of papers read was identical in every replicate (Jaccard 1.00)".** Two objects are
being conflated. The **retrieved** corpus (`pmcids_retrieved`, 60 papers per run) is identical
across replicates for KER302, KER31 and KER3356, and **not** identical for KER972 (mean pairwise
Jaccard 0.993, minimum 0.983). The **set of papers the rating calls read**, the distinct PMCIDs
behind the admissible supporting statements on each axis, which is literally "the papers read",
has these mean pairwise Jaccard values over the 10 replicate pairs per KER:

| KER | biological plausibility | empirical support | quantitative understanding |
|---|---|---|---|
| 302 | 0.779 (min 0.667) | 0.529 (min 0.435) | 0.287 (min 0.154) |
| 31 | 0.620 (min 0.529) | 0.562 (min 0.417) | 0.597 (min 0.400) |
| 3356 | 0.629 (min 0.560) | 0.730 (min 0.562) | 0.495 (min 0.167) |
| 972 | 0.804 (min 0.714) | 0.631 (min 0.524) | 0.357 (min 0.238) |

The project already knows this: `statement_selection.py:16-18` records that "on KER 302 the
empirical-support call read a sample whose source papers agreed only 53% between replicates of an
identical query", which reproduces exactly (0.529 here). The exported report asserts 1.00 for the
same quantity.

**(c) "73% … 30%".** The byte-identical figure reproduces: mean pairwise rate over 40 replicate
pairs is **0.302** (range 0.220-0.387). The 73% figure does not reproduce under any definition
tried. Pairwise same-passage overlapping-span recurrence is **0.551** (range 0.451-0.677);
recurrence in at least one of the other four replicates is **0.811** for same-passage and **0.605**
for byte-identical. No single definition yields the pair (0.73, 0.30). `span_canonical.py:4`
states the 30% with a *different denominator* ("30% of **recurring** statements had a
byte-identical quote"), which is a third reading and equals 0.548 on my pairwise computation. The
operational definition behind the published pair is recorded nowhere in the repository and no
script in `scripts/` or `test_runs/` computes it. This is roadmap item D-05 made concrete: **a
figure printed in every exported report cannot be reproduced from the archived data.**

**(d) "9 of 16 rating calls were unanimous".** Arithmetically correct, and misdescribed. The 16
cells are 4 KERs × {BP, empirical, QU, overall}:

| KER | BP | empirical | QU | overall |
|---|---|---|---|---|
| 302 | High, Mod, High, Mod, High | Low ×4, **Not Specified** | Low ×5 ✓ | Mod, Low, Mod, Low, NS |
| 31 | Mod, **NS**, Mod, Mod, Mod | Low ×5 ✓ | Low ×5 ✓ | Low, NS, Low, Low, Low |
| 3356 | Mod ×5 ✓ | Mod, **Low**, Mod, Mod, Mod | Low ×5 ✓ | Mod, Low, Mod, Mod, Mod |
| 972 | High ×5 ✓ | Low ×5 ✓ | Low ×5 ✓ | Mod ×5 ✓ |

Nine ticks, so 9/16. But `overall` is **not a rating call**: it is the deterministic output of
`_WOE_MATRIX` over BP and empirical, so four of the sixteen cells are derivations of the other
eight and contribute no independent information. Of the twelve actual calls, 8 were unanimous.
And quantitative understanding read `Low` in 20 of 20 runs across all four KERs, which the project
itself treats as a finding about reachability, not about the relationships
(`quantitative_object.py:3-8`); a degenerate axis is unanimous by construction. Excluding the
derived `overall` and the degenerate QU leaves **4 of 8 (50%)**. With Wilson 95% intervals:

| Denominator | Rate | Wilson 95% CI |
|---|---|---|
| 9/16 as published | 0.562 | [0.332, 0.769] |
| 8/12 genuine rating calls | 0.667 | [0.391, 0.862] |
| 4/8 excluding the degenerate QU axis | 0.500 | [0.215, 0.785] |

Those intervals assume 16 (or 12, or 8) independent units. The cells are nested in 4 KERs, so the
effective number of independent clusters is 4 and the true intervals are wider still. The sentence
publishes a point estimate with no interval and prefaces it with "Ratings are stable in practice",
a characterisation that **half the discriminating rating cells contradict**.

**(e) "statement counts held to about ±10%"** (`docs/PHASES.md:120`). Per-KER coefficient of
variation and maximum single-replicate deviation from the KER mean:

| KER | n per replicate | mean | CV | max deviation | range/mean |
|---|---|---|---|---|---|
| 302 | 151, 158, 147, 152, 153 | 152.2 | 0.026 | +3.8% | 7.2% |
| 31 | 111, 113, 97, 93, 123 | 107.4 | 0.114 | **+14.5%** | **27.9%** |
| 3356 | 141, 137, 134, 128, 130 | 134.0 | 0.039 | +5.2% | 9.7% |
| 972 | 140, 137, 127, 134, 134 | 134.4 | 0.036 | +5.5% | 9.7% |

The claim holds for three KERs of four and fails for KER31, whose replicate range is 28% of its
own mean.

**(f) Zero human validation.** Across all 21 stored runs, **3,211 of 3,211 statements carry status
`pending`**; not one is `ACCEPTED`. The entire evidence base behind every published reproducibility
figure, and behind the reference run that produced `evidence_binding_metrics.json`, is unreviewed
extraction. This is the case V-08's cap was written for, and it is the actual state of every
archived run.

### 3.2 CRITICAL: The citation-binding rate is an n = 1 measurement presented as a product property

`evidence_binding_metrics.json` reports `resolution_rate_pct: 84.9` over `citations_total: 252`,
`citations_bound: 214`. The file is internally consistent (author-year 49/52 plus accession
165/200 = 214/252; the per-topic resolved counts sum to 214 and unresolved to 38). Its own
`what_this_is` field is careful: "Citation-level evidence binding measured on the reference run
(KER 302 v11)."

The defect is the inference anyone will draw from it. The 252 citations are not 252 independent
observations: they are all citations within one assessment of one KER, written by one model run
against one 60-paper corpus, and they cluster hard by topic (the `uncertainties_inconsistencies`
section alone contributes 95 of the 252 markers). A binomial interval on 214/252 would read
[0.80, 0.89] and would be meaningless, because the sampling unit is the run, and n(runs) = 1.
Further, that run is `KER302_r101` (`claude-sonnet-4-6`, `EXTRACTION_WORKERS: 1`, 571 statements),
which is neither the product default nor the configuration of the 20-run study. The honest
statement of this number is: *"on one assessment of one relationship, 85% of citation markers
resolved to a retrieved paper."* Any sentence shorter than that overstates it.

The file also records that 36 of the 38 unresolved citations were "retrieved but outside the
ratings slice", which is an interesting and reportable finding about the prose citing more broadly
than the rating read. That finding survives n = 1; the **rate** does not.

### 3.3 HIGH: Every per-rating number the record holds is stored and not rendered

`ConsiderationResult` (`models/evaluation.py:262-320`) carries exactly the quantities a reader
needs to judge a rating: `n_distinct_sources`, `queries_issued`, `counter_queries_issued`,
`n_admissible`, `n_accepted`, `abstention_kind`, `empty_reason`, `ungrounded_citations`,
`narrative_claims`, `evidence_appraisal`. `_axis_effort` (`verdict_engine.py:554-590`) computes
them all and they are spread onto the result at `:655` and `:742`.

The interface renders the human-validated fraction (`frontend/src/components/EvaluationPanel.tsx:891`,
"· rated over {n_admissible} admissible, {n_accepted ?? 0} human-validated"). **No backend
renderer does.** `grep` for `n_accepted` or "human-validated" across `backend/synthesis/` returns
nothing. The exported report shows the distinct-source count (`report.py:50-59`) and the evidence
character (`:62-66`) and nothing else from that list. A document that leaves the application loses
the disclosures the application makes, which is the opposite of the intended direction: the
exported report is the artefact a regulator or a reviewer reads.

Severity is high, not medium, because of §3.1(f): the fraction that is not rendered is
`0 / n` on every archived run, and a report that omits it while printing a rating is making the
rating look better supported than it is.

### 3.4 HIGH: The reference standard the benchmark is designed against does not publish what S-03 assumes

This is the single most consequential design finding in the lane, and it inverts the agreement
design item.

The AOP-Wiki XML export carries graded, enumerated values (`confidence-level-type`) in exactly two
places, both inside the AOP element, not the KER element
(`schema/aop-wiki.xsd:496-508`):

```
<aop>/<key-event-relationships>/<relationship id=...>
    <adjacency>, <quantitative-understanding-value>, <evidence>
```

The standalone `<key-event-relationship>` element carries `<weight-of-evidence>` with
`<biological-plausibility>` and `<emperical-support-linkage>` typed as `xs:string`
(`schema/aop-wiki.xsd:385-386`): **free text, not grades.** Confirmed against the snapshot: a
sampled KER element's `biological-plausibility` and `emperical-support-linkage` are prose or empty.

Three consequences.

1. **There is no graded reference for biological plausibility or for empirical support.** S-03
   specifies the unit as one (KER, axis) rating with the three axes "compared separately" and
   explicitly excludes the combined indicator on the grounds that "the AOP-Wiki publishes no
   counterpart". The snapshot says the reverse: the combined `evidence` grade is the counterpart
   that exists, and the two axis grades are the ones that do not. The design as written cannot be
   executed.
2. **The reference unit is (AOP, KER), not KER.** The grade is a property of the relationship
   *within an AOP*. Parsed from the pinned snapshot: 42 AOPs carry `oecd-status = WPHA/WNT Endorsed`,
   covering **340 (AOP, KER) grading slots over 259 distinct KERs**. Any analysis keyed on KER has
   to decide what to do when one KER carries two grades, and the census file's
   `woe_rating_best` column has already silently decided (take the best), which biases upward.
3. **The achievable sample size is bounded.** 340 slots, of which 262 are strictly complete on
   every field (`aop_full_assessment.csv`, endorsed subset). Adding the 19 "Under Review" AOPs
   raises the pool to 465 slots. A study at n = 150 consumes 44% of the endorsed universe.

**Observed endorsed marginals**, which replace the assumed ones S-03's provisional note was
simulated under:

| Grade | `evidence` | `quantitative-understanding-value` |
|---|---|---|
| High | 152 (44.7%) | 30 (8.8%) |
| Moderate | 153 (45.0%) | 101 (29.7%) |
| Low | 25 (7.4%) | 141 (41.5%) |
| Not Specified | 10 (2.9%) | 68 (20.0%) |

S-03 warns that "endorsed marginals are High-heavy, where kappa is unstable". For `evidence` that
is not what the data shows: the marginal is bimodal (High 45%, Moderate 45%) with a thin Low cell,
which is a *better* configuration for kappa than S-03 feared. The kappa-paradox risk sits on the
other axis, and it sits there hard (§3.5).

### 3.5 HIGH: Gwet's AC is not a safe remedy here, and the quantitative-understanding comparison is degenerate

S-03 asks for "linear-weighted Cohen's kappa **and** Gwet's AC2" on the grounds that kappa is
unstable under skewed marginals. Measured against the observed endorsed QU marginal, with Ponder's
observed behaviour on that axis (`Low` in 20 of 20 runs):

| Statistic | Value for a rater that always answers `Low` |
|---|---|
| Raw agreement | 0.518 |
| Linear-weighted Cohen's kappa | **0.000** |
| Gwet's AC1 | **0.403** |
| Gwet's AC2 (linear weights) | **0.564** |
| Mean signed ordinal difference | −0.59 levels |

Kappa correctly reports that a constant rater carries no information. Gwet's AC2 awards it 0.564,
which on any conventional reading of these coefficients is "moderate to substantial". Reporting
the pair without the marginals would let the degenerate case be presented as a success. The
remedy is not to drop Gwet: it is to require that **any agreement coefficient is reported together
with both marginal distributions and the mean signed ordinal difference**, and that the
pre-registered criterion include the signed-difference and marginal-homogeneity components, not
only the coefficient. S-03 already asks for the mean signed difference and for a Bowker or
Stuart-Maxwell test; this measurement is the evidence for why those clauses are load-bearing and
not decorative.

### 3.6 HIGH: The reference's own internal consistency is measurable today, and it is 0.64

S-04 proposes recruiting 2-3 assessors to re-rate 20-25 KERs in order to establish the ceiling on
measurable agreement. A lower-cost first estimate is already in the snapshot and has never been
taken: 56 of the 259 distinct endorsed KERs appear in **more than one endorsed AOP**, and each
appearance carries its own grade.

| Quantity | `evidence` | `quantitative-understanding-value` |
|---|---|---|
| KERs with ≥2 endorsed gradings | 52 | 42 |
| Pairwise gradings | 113 | 99 |
| Raw agreement | 0.805 | 0.818 |
| Krippendorff's alpha (ordinal) | 0.655 | 0.753 |
| Krippendorff's alpha (nominal) | 0.632 | 0.690 |
| **Linear-weighted kappa** | **0.635** | **0.735** |
| …bootstrap 95% CI (resampling KERs) | **[0.417, 0.803]** | **[0.494, 0.897]** |
| Gwet's AC1 / AC2 | 0.729 / 0.784 | 0.742 / 0.821 |

32.1% of the endorsed KERs that are graded more than once carry a **different** `evidence` grade
in different AOPs (26.8% for QU). Across all AOPs of any status, 171 of 454 multiply-graded KERs
(37.7%) disagree with themselves.

Two readings, both defensible, and both should be carried. **Optimistic:** the two gradings may
share an author team or be copied between pages, so this overstates the independence of the two
judgements and the true inter-assessor reliability is lower. **Pessimistic:** two AOPs put the same
relationship in different biological contexts, so a different grade may be a correct contextual
judgement and not unreliability at all, in which case this understates the reference's quality and
overstates the noise. The reconciliation is that under either reading the number does the job it is
needed for: **an agreement target above ≈0.64 is not achievable in expectation**, and a criterion
set above the reference's own self-consistency would be a criterion no system could meet. It also
supplies a concrete prior for the Monte Carlo in §6.2 (true kappa 0.5-0.7 is the realistic band,
not 0.8).

### 3.7 MEDIUM: The vote agreement figure is a proportion of three, published without an interval

`rating_vote.py:51-56` defines `agreement` as the fraction of counted votes landing on the
published level, and `:66-75` defines `low_agreement` as `agreement ≤ 2/3`. At k = 3 the only
values `agreement` can take are 1.0, 2/3 and (when two of three abstain) `None`. So `low_agreement`
is identically "the three calls were not unanimous" and carries no finer information; the docstring
reasons about it as though it were a continuous measure. The figure is rendered as "agreement 67%"
(`:91`) and written to PRISMA accounting as `bp_vote_agreement_pct`
(`verdict_engine.py:757-758`), an integer percentage, beside counts of papers screened and read.
A Wilson 95% interval on 2 of 3 is [0.208, 0.939] and on 3 of 3 is [0.438, 1.000]. Publishing
"67%" with three draws behind it, in a column of percentages derived from 60-paper denominators,
invites a reader to compare quantities that are not comparable. The remedy is to publish the vote
levels themselves (`High, Moderate, High`), which is information the record already holds
(`verdict_engine.py:751`), and drop the percentage.

### 3.8 MEDIUM: Two of three rated axes carry no replication at all, and the absence is invisible

`verdict_engine.py:672` runs the vote only for `biological_plausibility`. Empirical support and
quantitative understanding are single-call point estimates. Both feed the published output: the
empirical axis is a direct input to `_WOE_MATRIX`, and QU is published as a rated axis in its own
right. A reader seeing an agreement figure on one axis and no field on the others cannot
distinguish "not replicated" from "unanimous". This is roadmap S-11 and the status call stands;
the measurement in §3.1(d) adds the quantitative case for it: in the 20-run study the empirical
axis was the second-least stable (non-unanimous on 2 of 4 KERs, including one flip to
`Not Specified`), so the unreplicated axis is not the stable one.

### 3.9 MEDIUM: Ordinal distance silently ignores abstention

R-20's proposed threshold is "max ordinal distance ≤ 1". `rating_vote.spread` (`:58-64`) computes
the span over `_RANK`, which maps only `Low / Moderate / High`; `Not Specified` is filtered out. In
the archived study, KER302's empirical axis went `Low, Low, Low, Low, Not Specified`: maximum
ordinal distance 0, a perfect score under the proposed threshold, while the axis actually flipped
between "rated Low" and "unassessable", which then propagated through guardrail 1b to abstain the
whole indicator (overall went `Moderate, Low, Moderate, Low, Not Specified`). An ordinal distance
threshold that treats abstention as missing will pass the most consequential instability the
study found. R-20's acceptance criterion needs a separate abstention-flip count.

### 3.10 MEDIUM: `evidence_confidence` is still computed and stored from the PMCID count

Decision D-06 (`docs/DECISIONS.md:189-215`) withdrew the band from display and export, and that is
done: `EVIDENCE_CONFIDENCE_RUBRIC` (`verdict_engine.py:116-123`) has zero consumers and the front
end marks the field legacy-only. But `verdict_engine.py:686` still calls
`_parse_confidence(None, c["n_sources"])` and `:719` still writes the result onto every new
`ConsiderationResult`, and `_parse_confidence`'s docstring (`:1630-1635`) still defends the
count-based derivation as "the accepted operationalisation of data quantity". The dead rubric still
asserts "Multiple independent Open Access sources, consistent with each other, low risk of bias"
(`:117-118`) for a value computed from `len({pmcid})` with no independence, consistency or bias
test anywhere.

A withdrawn-from-display field that is still written is a research-data defect and not a UI
defect: the stored records are what a reproducibility study or a secondary analysis would read, and
a researcher querying `evidence_confidence` out of the database will get a graded band with a
rubric attached and no indication that it was withdrawn. The tests reinforce it:
`tests/unit/test_verdict_engine.py:404` and `:414` assert that on total LLM failure the record
still carries `evidence_confidence == HIGH`, so a record whose rating failed entirely is stored
with a High confidence band.

### 3.11 MEDIUM: The reviewer's output cannot be used as a measurement, and the roadmap understates one part

S-10's three defects are all present as described (`reviewers.py:147` resolves the reviewer's model
through the `verdict` role; `:152` and `:168` both swallow to `{}`; `:255` sets
`no_findings = not findings`; `:245-251` filters `prompt_hashes` on `"review" in k` against a
registry with no review prompt). One addition from this lane's angle: `:152` returns `{}` when
`client is None`, which is the same empty payload as a failed call, so a review invoked without a
client is also stored as a clean bill of health. Until this is fixed, **no number derived from the
reviewer can enter a benchmark**, because the denominator (calls that actually ran) is unknown.

### 3.12 LOW: Grounding diagnostics writes outside the workspace and reports a rate with an undefined population

`grounding_diagnostics.py:20` defaults its output to `/tmp/grounding_logs`, and `:108-109` computes
`acceptance_rate` as `accepted / statement_count` where `statement_count` increments once per
`log_final_decision` call. The rate's population is therefore "decisions this session happened to
log", which is not a defined sampling frame. The module also still carries `log_gemini_request` and
`log_gemini_response` (`:42-59`) after the Gemini provider was removed. Not currently published
anywhere, so low severity, but it is the obvious place a future acceptance-rate claim would come
from and it should not be that place.

---

## 4. Status calls on the roadmap items in scope

Status vocabulary follows the roadmap: 🔲 open · 🟡 partial · ✅ done · ⛔ superseded.
"Basis" states what was checked and how (ran / read).

| Item | Roadmap status | **Call** | Basis |
|---|---|---|---|
| **R-20** Stability harness | 🟡 / 🔲 (two lanes) | **🔲 open, and larger than written** | Read + ran. No `scripts/stability_harness.py`, no `tests/stability/`, no `make stability` (Makefile targets: `dev, dev-backend, dev-frontend, test, typecheck, ci`). `test_verdict_variance` is unchanged at `tests/unit/test_verdict_engine.py:419-428` and passes. Beyond the roadmap's framing: the figures the harness is meant to replace were measured on `claude-haiku-5-5` at k=1 and the product now runs `claude-sonnet-5-5` at k=3 on the anchoring axis (§3.1a), so the harness is not refreshing stale numbers, it is taking the first measurement of the current instrument. The proposed "max ordinal distance ≤ 1" threshold is insufficient (§3.9). |
| **R-32** Reference run asserts an impossible property | 🔲 open | **🔲 open, confirmed** | Read. `scripts/reference_run.py:9-13` still puts the admitted statement list in the must-be-identical bucket; `:23-27` states in the same docstring that ratings may differ. `tests/fixtures/reference_run/ker302_reference_diff.json` records `identical: false` with `len_a 151 / len_b 158` and all three verdict prompts differing. The fixture has `identical`, `differences`, `sampled_outputs` and `note` keys and **no pass/fail field distinct from the residual**, exactly as the item says. |
| **R-40** No before/after measurement | 🔲 open | **🔲 open, confirmed** | Ran `ls scripts/` → `account_rights_doc.py, reference_run.py, timing_harness.py, verify_corpus.py`. No `make eval`. No eval set, no scored task, no held-out cases. |
| **S-01** Blind the benchmark | 🔲 open | **🔲 open, confirmed; line numbers moved** | Read. `backend/assessment/assessor.py:1960` injects `### AOP-Wiki KER Description` and `:1962` `### AOP-Wiki Evidence Collection Strategy` into the gather context; `:149` injects `## Evidence Collection Strategy (from AOP-Wiki KER author), CONTEXT ONLY` into the Step-A query build and `:157` a second copy. `grep -rni 'blinded|reference_blinded' backend/ scripts/ tests/` → no hits. The roadmap cites `:1890/:1892-1896`; the tree reads `:1960/:1962`. |
| **S-02** Mechanical quarantine, endorsed-reference definition | 🔲 open (two lanes) | **🟡 partial, the package now exists** | Ran. `backend/benchmark/` **exists**: `__init__.py` (32 lines, docstring naming S-02 and the no-reverse-dependency rule) and `eligibility.py` (156 lines). An AST import-graph walk confirms clause (a) **holds today**: no module under `backend/assessment`, `backend/retrieval` or `backend/agent` imports `backend.benchmark`, and `backend.benchmark` imports only `backend.models.aop`. The two importers are `backend/models/aop.py:495` and `backend/synthesis/aop_page.py:310,510,817`, all function-local. Still missing: `reference_reader.py`, the frozen `ReferenceRecord`, the OECD status tier recording, the import-graph **test** (nothing enforces what currently holds) and the determinism test. Clauses (b) and (c) fail. |
| **S-03** Specify the agreement design | ❔ carried | **🔲 open, and must be rewritten before it is worked** | Read + measured. The item's unit, axis list and exclusion are contradicted by the snapshot (§3.4): there is no graded BP or empirical-support reference, the unit is (AOP, KER) not KER, and the combined indicator is the only thing with a counterpart. Its provisional sample size **holds up**: recomputed under the observed endorsed marginal, the 95% CI half-width on a linear-weighted kappa of 0.60 is ±0.275 at n=30, ±0.167 at n=75, ±0.157 at n=100, against the item's ±0.26 / ±0.16 / ±0.15. Its kappa-paradox warning is aimed at the wrong axis (§3.4, §3.5). |
| **S-04** Reference inter-rater reliability | ❔ carried | **🟡 partial, a first estimate is now measured** | Measured from the snapshot (§3.6): linear-weighted kappa 0.635 [0.417, 0.803] for `evidence` over 52 KERs / 113 pairs, 0.735 [0.494, 0.897] for QU over 42 / 99. This does not replace the human re-rating arm, which is still the only way to get a ceiling for BP and empirical support, but it supplies the ceiling for the two axes that have a published reference and it costs nothing. The item should keep its human arm and gain this as a prerequisite. |
| **S-05** Thin-evidence arm with negative controls | ❔ carried | **🔲 open; the sizing clause needs work** | Read. No `tests/benchmark/negative_controls.json`; `tests/benchmark/` does not exist. The pre-registration is right in kind (any Moderate/High on a negative control blocks release) but "~5 negative controls … the benchmark reports the Moderate/High rate" is two different claims: a 0/5 result has a Wilson 95% upper bound of 0.43, so it supports the **blocking rule** and supports no **rate**. |
| **S-06** Reliability and discrimination instead of calibration | ❔ carried | **🔲 open** | Read. Nothing in `docs/` reports a reliability figure or a discrimination statistic; the only reliability-shaped number in the product is the k=3 vote agreement, which is one axis and three draws (§3.7). The item's substance is correct and should be retained. |
| **S-10** Reviewer independence and the swallowed failure | 🔲 open | **🔲 open, confirmed, one addition** | Read. `reviewers.py:147` resolves through the `verdict` role; `:152` **and** `:168` both return `{}`; `:255` `no_findings=not findings`; `:245-251` filters a registry with no review prompt. Addition: `:152` makes a no-client review indistinguishable from a clean one. |
| **S-11** Replication covers one of three axes | 🔲 open | **🔲 open, confirmed and strengthened** | Read + measured. `verdict_engine.py:672` gates the vote on `axis == "biological_plausibility"`; `_BP_VOTE_K = 3` at `:1345`. The 20-run study shows the unreplicated empirical axis was non-unanimous on 2 of 4 KERs including an abstention flip (§3.1d), so the unreplicated axes are not the stable ones. |
| **S-12** Before/after on one real KER | ❔ carried | **🔲 open** | Read. No comparison document in `docs/` carrying the four numbers; `docs/` holds `2026-12-01_gather_marginal_contribution.md`, which is a different comparison. |
| **S-14** Whole-AOP holistic LLM comparison | ❔ carried | **🔲 open, not admissible** | Read. Still no acceptance criterion, so by the roadmap's own house rule it cannot be worked. From this lane: an AOP-level comparison has a reference (`<overall-assessment>` prose and the per-AOP status) but no graded counterpart at all, so any acceptance criterion would have to be about a human-rated agreement, with n capped at 42 endorsed AOPs. |
| **V-03** `evidence_confidence` sold as independence | 🟡 partial | **🟡 partial, confirmed** | Read. `EVIDENCE_CONFIDENCE_RUBRIC` at `:116-123` has zero consumers; `:686` and `:719` still write the band; `_parse_confidence` at `:1630-1649` still defends the count. Addition: two tests (`test_verdict_engine.py:404`, `:414`) **assert** that a totally failed rating still stores `evidence_confidence == HIGH`, so the cleanup has to change tests as well as code. |
| **V-08** Human-validated fraction and the zero-validation cap | 🟡 partial | **🟡 partial, confirmed; the cap is not moot** | Read + measured. Computed at `verdict_engine.py:577-590`, stored at `:655` and `:742`, rendered **only** in `EvaluationPanel.tsx:891`; nothing in `backend/synthesis/` renders it. No cap at `:686`/`:719`. The 2026-10-30 note that the cap is "partly moot" because D-06 withdrew the band understates it: all 3,211 statements in all 21 archived runs are `pending`, so the fraction is 0/n on every record the project has, and it is the rating, not the withdrawn band, that needs the disclosure. |
| **V-09** No-High invariant as a clamp | 🔲 open | **🔲 open, measured** | **Ran.** With `_WOE_MATRIX[Low]["Low"]` monkeypatched to `High`: under the default interpreter `priority_rollup` raises `AssertionError: (ConfidenceLevel.LOW, ConfidenceLevel.LOW)`; under `python -O` it **returns `ConfidenceLevel.HIGH`**. Neither behaviour is the demote-and-log the acceptance criterion names: one crashes a run, the other publishes an invariant violation silently. The `assert` is at `verdict_engine.py:545`. "BP-anchored" still reads as current at `report.py:598`. |

---

## 5. Corrections to the record

1. **S-02: `backend/benchmark/` exists.** Both the DATA_STEWARD and AOP_WIKI_SPECIALIST status
   lines of 2026-10-30 state "`ls backend/benchmark` → No such file or directory". The tree today
   holds `backend/benchmark/__init__.py` (32 lines) and `backend/benchmark/eligibility.py`
   (156 lines), whose docstring cites S-02 by name. Clause (a) of the acceptance criterion holds
   today, verified by an AST import-graph walk; it is simply untested.
2. **S-01: the line numbers moved.** The roadmap cites `assessor.py:1890` and `:1892-1896`. The
   tree reads `:1960` and `:1962`. The Step-A injection is at `:149` and `:157`, not `:147-151`.
3. **R-20: the test is at `tests/unit/test_verdict_engine.py:419-428`, not `:354-363`.** Already
   corrected once by the LLM lane; the correction has not reached the item's `*Change:*` text,
   which still cites `:354-363`.
4. **R-20: `app.py:1105` and `report.py:408` no longer carry the variance claim.** The surviving
   citations are `docs/PHASES.md:15` (table row "Evaluation harness: quote faithfulness,
   verdict-variance contract ✅") and `docs/PHASES.md:122`. The report-side claim lives at
   `backend/synthesis/report.py:19-26` and `:607-609`, which no roadmap item currently names.
5. **S-03: the combined indicator is the only axis with a published reference.** The item
   excludes it "(no gold standard, the AOP-Wiki publishes no counterpart)" and compares the three
   axes separately. `schema/aop-wiki.xsd:385-386` types `biological-plausibility` and
   `emperical-support-linkage` as `xs:string`; `:507-508` types
   `quantitative-understanding-value` and `evidence` as `confidence-level-type`. The exclusion and
   the axis list are both wrong.
6. **S-03: the endorsed marginal is not High-heavy.** Measured from the pinned snapshot: endorsed
   `evidence` is High 152 / Moderate 153 / Low 25 / Not Specified 10. The kappa-paradox risk sits
   on quantitative understanding (Low 141 / Moderate 101 / High 30 / Not Specified 68), against
   which Ponder returned `Low` in 20 of 20 runs.
7. **S-03: the provisional sample size survives recomputation.** Under the observed marginal, in place of the
   assumed one, half-widths are ±0.275 (n=30), ±0.167 (n=75), ±0.157 (n=100). The item's
   provisional caveat can be lifted; its number can be kept, with the correction in §6 that
   half-width is the wrong target and power against the criterion is the right one.
8. **V-08: the cap is not moot.** See the status call above: 3,211 of 3,211 statements in the
   archived corpus are `pending`.
9. **Two separate `D-nn` namespaces are in use and they collide.** `docs/DECISIONS.md` numbers
   decisions D-01…D-07+ and the roadmap numbers data-layer items D-01…D-06. Decision D-06 (the
   withdrawn confidence band) and item D-06 (session-attributed validations) are different things,
   as are decision D-02 (the count anchor) and item D-02 (the committed result files), and
   decision D-05 (indicator abstention) and item D-05 (the unarchived study). The roadmap cites
   both namespaces without qualification, including in the same paragraph at line 710. Prefix one
   of them.
10. **The committed suite does not run on a clean checkout.** `git ls-files tests/fixtures/aop`
    and `git ls-files test_runs` both return 0, and 53 errors plus 22 failures follow from those
    two absences. No roadmap item records this.

---

## 6. The minimum study

*This is the lane's principal output. It specifies the smallest study that would let Ponder state
an agreement number at all, in enough detail to execute. Everything in it rests on quantities
measured in §3.4, §3.5 and §3.6 from the pinned snapshot, not on assumptions.*

### 6.1 What can be compared, and what cannot

The AOP-Wiki export publishes an enumerated grade in two fields only, both at
`<aop>/<key-event-relationships>/<relationship>`: `<evidence>` and
`<quantitative-understanding-value>` (`schema/aop-wiki.xsd:507-508`). Biological plausibility and
empirical support exist in the export as free prose (`:385-386`). Therefore:

| Ponder output | Reference available? | Arm |
|---|---|---|
| `overall_ker_woe` (the integrated indicator) | **yes**, `<evidence>` | Arm 1, snapshot |
| `quantitative_understanding` | **yes**, `<quantitative-understanding-value>` | Arm 1, snapshot |
| `biological_plausibility` | no graded reference | Arm 2, human |
| `empirical_support` | no graded reference | Arm 2, human |

Arm 1 is cheap and can run on the whole endorsed pool. Arm 2 requires assessors and is capped by
what they will read. Both are needed, and the study is not interpretable with only one: Arm 1
scores the quantity the Handbook does not define (the indicator is "a Ponder convenience, not a
Handbook element", `verdict_engine.py:458-460`), and Arm 2 scores the two quantities the Handbook
does define but for which no published reference exists.

### 6.2 Arm 1: concordance with the endorsed AOP-Wiki grades

**Unit of analysis.** One `(AOP, KER, field)` reference grading, where `field ∈ {evidence,
quantitative-understanding-value}`. Not the KER: 56 of 259 distinct endorsed KERs appear in more
than one endorsed AOP and 32.1% of those carry a different `evidence` grade in different AOPs.
KER is a **clustering variable**: every interval must come from a bootstrap that resamples KERs,
not rows.

**Population and sampling frame.** The 42 AOPs with `oecd-status = WPHA/WNT Endorsed` in a named,
sha256-pinned snapshot: 340 `(AOP, KER)` grading slots over 259 distinct KERs. Draw a random
sample stratified by AOP, with a declared seed, recorded in the pre-registration before any run.
Reserve the complement as a held-out set and say so; a study at n = 150 consumes 44% of the
universe and there is no second universe.

**Sample size.** Monte Carlo under the observed endorsed `evidence` marginal (Low 25 / Moderate
153 / High 152), with the second rater generated as a mixture that reproduces the reference
marginal (no systematic bias), 600-800 simulations per cell:

| n | 95% CI half-width at true κ_w = 0.60 | Power of "95% CI lower bound > 0.40" at true κ_w = 0.50 / 0.60 / 0.70 |
|---|---|---|
| 30 | ±0.275 | 0.15 / 0.33 / 0.60 |
| 50 | ±0.218 | 0.17 / 0.49 / 0.81 |
| 75 | ±0.167 | 0.22 / 0.60 / 0.92 |
| 100 | ±0.157 | 0.20 / 0.72 / 0.98 |
| 150 | ±0.124 | 0.32 / 0.85 / 0.99 |
| 200 | ±0.105 | 0.38 / 0.92 / 1.00 |

**n = 150 per field.** The reasoning is the power column, not the half-width column: the study
exists to decide a pre-registered criterion, and the criterion's power at n = 100 is 0.72, below
the conventional 0.80, while at n = 150 it is 0.85. The realistic prior for the true value is
0.5-0.7, because the reference agrees with *itself* at 0.635 (§3.6). If the true value is near
0.50 the study cannot distinguish it from the threshold at any attainable n, which is a property
of setting a threshold at 0.40 and should be stated in the pre-registration and not discovered
afterwards.

**Statistics, per field.**

1. The full **4×4 confusion matrix** including `Not Specified` as its own row and column.
   `Not Specified` is 2.9% of the endorsed `evidence` marginal but **20.0%** of the QU marginal,
   so folding it is not a rounding decision. Never route it through `_emp_column`
   (`verdict_engine.py:486-498`), which collapses everything that is not High or Moderate into the
   Low column: that is a roll-up convenience and would bias concordance toward agreement at the
   Low end.
2. On the ordered 3×3 subtable: **linear-weighted Cohen's kappa** with a **KER-clustered
   bootstrap** 95% CI (2,000 resamples of KERs, not of rows).
3. **Mean signed ordinal difference** (Ponder − reference) with its clustered CI, to separate
   systematic optimism from symmetric noise.
4. **Bowker's test** of marginal homogeneity on the 3×3 table (exact sign test on the signed level
   differences where cells are sparse).
5. **Gwet's AC2 reported only beside both marginal distributions** and the mean signed difference,
   with the measured caveat that AC2 reads 0.564 for a rater that always answers `Low` against
   the endorsed QU marginal (§3.5). An AC value is not interpretable here without its marginals.
6. **Coverage rates**, reported and never folded: the proportion of reference gradings that are
   `Not Specified`, and the proportion of Ponder outputs that are `Not Specified` with their
   `abstention_kind` broken out (`no_evidence` / `model_abstained` / `call_failed`). A run that
   abstains because a call failed is not an assessment and must be excluded from the agreement
   table with its count stated, not scored as a disagreement.
7. **Refuse to print kappa below the pre-registered n** and print the matrix instead.

**Blinding.** A `reference_blinded` run mode withholding `ker.description` and
`evidence_collection_strategy` from both the gather context (`assessor.py:1960`, `:1962`) and the
Step-A query build (`:149`, `:157`), passing KE titles, ids, ontology references and the structure
needed for topic scaffolding only. The blinding is verified **mechanically**, over the recorded
prompt strings of a full run, not by inspection. Both arms are run and reported separately with
their difference, because the unblinded arm is the one a user will actually get and the blinded
one is the one that measures anything.

**Quarantine.** The reference is read by `backend/benchmark/reference_reader.py`, which imports
models only. The import-graph check in §4 currently passes and must become a test that fails the
build. A determinism test asserts that a run's `topic_results` are byte-identical with and without
a reference loaded.

**Pre-registered criterion** (committed, with its git sha, before the first run):

* **Primary:** linear-weighted kappa on `evidence`, KER-clustered 95% CI lower bound **> 0.40**.
* **Secondary:** |mean signed ordinal difference| **< 0.3** levels and Bowker p **> 0.05**.
* **Ceiling disclosure:** the kappa is reported as a fraction of the reference's own internal
  consistency, measured at 0.635 [0.417, 0.803] for `evidence` and 0.735 [0.494, 0.897] for QU
  (§3.6). A target above the ceiling is not set.
* **Negative controls:** 5-8 KE pairs built from unrelated AOPs in different organ systems. Any
  `Moderate` or `High` on a negative control is a release blocker. No rate is claimed from them;
  a 0/5 result has a Wilson upper bound of 0.43.
* **Publication rule:** the confusion matrix is published whether or not the criterion is met.

**Arm identity.** Every row carries the run fingerprint: `models` (extraction and verdict ids),
`prompt_bundle_sha`, `corpus_hash`, the caps dictionary and the snapshot release and sha256. An
agreement number without these identifies nothing, as §3.1(a) demonstrates.

### 6.3 Arm 2: human reference for biological plausibility and empirical support

Two to three AOP assessors independently rate a **25-KER** subset drawn from the Arm 1 sample, on
biological plausibility and empirical support, from the verbatim Handbook descriptors, blinded to
the AOP-Wiki page and to Ponder's output. This arm delivers two things at once: the only graded
reference those two axes can have, and the human-human ceiling for them.

n = 25 is small, and the report must say what it buys. At n = 25 the 95% CI half-width on a
weighted kappa near 0.60 is roughly ±0.30, so this arm cannot support a criterion. It supports a
**descriptive** statement with its interval, and it supports the ceiling comparison, which is what
it is for. Do not pre-register a threshold against it.

Attribution is a prerequisite: `user_validations` keys to a session string, not a user
(`backend/store/db.py:55-63`, roadmap item D-06), so per-rater agreement cannot currently be
computed from anything the application stores. Arm 2 is blocked on that.

### 6.4 What the result would, and would not, license

**Would license**, with every clause present:

> On n = 150 (AOP, KER) gradings sampled at random from the 42 WPHA/WNT-endorsed AOPs of AOP-Wiki
> snapshot ⟨release, sha256⟩, run blinded to the reference description and evidence-collection
> strategy under ⟨model ids, prompt_bundle_sha⟩, Ponder's integrated confidence indicator agreed
> with the AOP-Wiki `evidence` grade at a linear-weighted kappa of K (KER-clustered 95% CI
> [a, b]), against a reference self-consistency of 0.635 [0.417, 0.803] measured on the same
> snapshot, with a mean signed ordinal difference of D levels.

**Would not license.** That Ponder is *correct*: the reference is a consensus of expert opinion
that disagrees with itself on a third of the relationships it grades twice, so this is concordance,
not accuracy, and the word "accuracy" should not appear. Any claim about biological plausibility
or empirical support, which Arm 1 does not touch. Any claim about non-endorsed KERs, which are
the majority of AOP-Wiki and have no reference at all. Any claim about a different model, prompt
bundle or cap set, because the arm is identified by its fingerprint and §3.1(a) is what happens
when that is forgotten. Any claim that a rating is stable, which is R-20's question and not this
study's. And no extrapolation from the indicator to the three axes it is derived from.

### 6.5 What must accompany every rating for a reader to judge it

Direct answer to the lane's fourth question. Nine of these ten elements already exist on
`ConsiderationResult` and are computed on every run; the gap is rendering, not measurement
(§3.3, ST-06).

| # | Element | Source | Rendered today? |
|---|---|---|---|
| 1 | the level, and the matrix cell used where the level is the indicator | `rating`, `_WOE_MATRIX` | level yes, cell no |
| 2 | k, and the per-call levels, or an explicit "not replicated (k = 1)" | `extra["vote"]["levels"]` (`verdict_engine.py:751`) | interface only, BP only |
| 3 | "rated over N admissible statements, M human-validated" | `n_admissible`, `n_accepted` (`:588-589`) | interface only (`EvaluationPanel.tsx:891`) |
| 4 | the selection cut: how many admitted statements did not reach the prompt, and which buckets saturated at the cap | `statement_selection.selection_sentence` | progress log only |
| 5 | distinct sources, with the sentence that the count tests neither independence, consistency nor bias | `n_distinct_sources` (`:585`) | count yes (`report.py:50-59`), sentence no |
| 6 | queries issued and counter-queries issued, with `None` rendered as "not recorded" and never as 0 | `queries_issued`, `counter_queries_issued` (`:586-587`) | no |
| 7 | `abstention_kind` and `empty_reason` whenever the level is Not Specified | `models/evaluation.py:284`, `:317` | partly, as prose inside the narrative |
| 8 | the ungrounded-citation count | `ungrounded_citations` (`:301`) | no |
| 9 | for quantitative understanding, the detector result and the reachability note | `extra["quantitative_object_*"]`, `REACHABILITY_NOTE` | yes |
| 10 | the run fingerprint: verdict and extraction model ids, `prompt_bundle_sha`, `corpus_hash`, caps, snapshot release | `run_fingerprint` | partly |

Elements 2, 3 and 10 are the ones a reader cannot substitute for by reading harder, and all three
are missing from the exported document. Element 3 in particular reads 0 of N on every record the
project currently holds (§3.1f).

---

## 7. What is missing from the roadmap

1. **Nothing owns the reproducibility sentence in `report.py:19-26`.** It is the most widely
   published number in the product (every exported report) and no item names it. R-20 names
   `app.py:1105` and `report.py:408`, which no longer carry the claim.
2. **No item says what the reference standard actually publishes.** The whole agreement design
   rests on an assumption about the AOP-Wiki data model that the XSD contradicts (§3.4).
3. **No item covers interval reporting.** Every proportion the product prints is a bare point
   estimate: the vote agreement, the binding rate, the unanimity figure, the completeness
   percentages. There is no project-wide rule that a published proportion carries its n and an
   interval.
4. **No item covers the clustering structure of any comparison.** KERs nest in AOPs, replicates
   nest in KERs, citations nest in narratives. Every interval the project might compute needs a
   cluster-aware variance and nothing says so.
5. **No item defines the sampling frame for a benchmark.** S-03 asks for n but not for how the
   KERs are drawn, from what population, with what seed, or what is held out.
6. **Nothing addresses exhaustion of the endorsed pool.** 340 slots exist; a 150-KER study uses
   44% of them and cannot be repeated independently.
7. **No item covers the uncertainty representation.** There is no interval, variance or
   probability anywhere in `models/evaluation.py`; uncertainty is four prose fields and one
   proportion-of-three. Whether that is adequate is a design question nobody has asked in writing.
8. **No item covers what accompanies a rating in an exported document.** V-08 covers one field of
   about ten (§3.3).
9. **No item records that the committed test suite does not run on a clean checkout** (§1.2).
10. **No item covers negative-control sizing or the difference between a blocking rule and a
    rate** (S-05 conflates them).

---

## 8. New items

Identifiers are lane-local (`ST-nn`) and are to be renumbered centrally.

- **[ST-01] Withdraw the reproducibility sentence from every exported report until it is re-measured** · P0 · S · 🔲 open
  *Problem:* `backend/synthesis/report.py:19-26` defines `_MEASURED_REPRODUCIBILITY` and `:607-609` prints it in the methods block of every exported report, under the lead "Ratings are stable in practice". Recomputed from `test_runs/`: the claim "the set of papers read was identical in every replicate (Jaccard 1.00)" is true of the retrieved corpus on 3 of 4 KERs (0.993 on KER972) and false of the papers the rating calls read, whose mean pairwise Jaccard runs 0.287 to 0.804 by axis and KER; "9 of 16 rating calls were unanimous" counts four deterministic matrix outputs as rating calls and one degenerate axis that read `Low` in 20 of 20 runs, and is 4 of 8 (Wilson 95% CI [0.215, 0.785]) once both are removed; "73%" reproduces under no definition tried (pairwise same-passage recurrence is 0.551, any-other-replicate is 0.811); "statement counts held to about ±10%" fails on KER31 (range 27.9% of its mean). All 20 runs used `claude-haiku-5-5` for the verdict role with k=1 and no prompt bundle sha, against today's `claude-sonnet-5-5` default (`backend/llm_provider.py:88`) with k=3 on the anchoring axis.
  *Change:* Replace the constant with a sentence that names only what the archived runs support and attaches its configuration: the retrieved-corpus Jaccard per KER, the byte-identical statement recurrence (0.302 pairwise), the per-axis read-set Jaccard, the rating-call unanimity with its Wilson interval and its denominator defined, and the verdict model id, k and date of the study. Mark it explicitly as measured on a superseded configuration until R-20 replaces it. Mirror the same text in `docs/PHASES.md:118-122` and strike the `✅` from `PHASES.md:15`.
  *Accept:* `tests/unit/test_report_claims.py` asserts that the methods block of a rendered report contains no proportion without an accompanying n, and that every reproducibility figure it prints names a verdict model id and a date; a string-match test asserts "Jaccard 1.00" and "stable in practice" do not appear.
  *Deps:* none · *Blocks:* nothing, and it should not wait for R-20

- **[ST-02] Rewrite S-03's unit, axis list and reference definition against what the snapshot publishes** · P0 · M · 🔲 open
  *Problem:* S-03 specifies the unit as one (KER, axis) rating, compares biological plausibility, empirical support and quantitative understanding separately, and excludes the combined indicator because "the AOP-Wiki publishes no counterpart". `schema/aop-wiki.xsd:385-386` types `biological-plausibility` and `emperical-support-linkage` as `xs:string`, and `:507-508` types `evidence` and `quantitative-understanding-value` as `confidence-level-type`. The graded reference exists for the combined value and for quantitative understanding, and does not exist for the two axes the item wants compared. The grade is also a property of the relationship within an AOP: 56 of 259 distinct endorsed KERs are graded by more than one endorsed AOP and 18 of those 56 (32.1%) carry different grades.
  *Change:* Set the unit to one `(AOP, KER, field)` reference grading with KER as a clustering variable; set the compared fields to `evidence` versus Ponder's integrated indicator and `quantitative-understanding-value` versus Ponder's quantitative-understanding axis; move biological plausibility and empirical support into S-04's human arm, which becomes a prerequisite and no longer a follow-up. Record in the item that the indicator is a non-Handbook convenience and that validating it is a measurement of Ponder's own construct, not of a Handbook quantity.
  *Accept:* `scripts/benchmark_agreement.py --field evidence` refuses to run when two rows share a KER id and the variance is not cluster-adjusted; a synthetic table with a known weighted kappa reproduces the published value; a table containing `Not Specified` yields identical kappa to the same table with those rows removed; the committed analysis plan names the unit, the fields, n, the seed and the criterion, and predates the first run in git history.
  *Deps:* S-01, S-02 · *Blocks:* S-04, S-05

- **[ST-03] Publish the reference's own internal consistency as the measured ceiling** · P0 · S · 🔲 open
  *Problem:* S-04 proposes recruiting assessors to establish the ceiling. A first estimate is already derivable from the pinned snapshot and has never been taken, so every agreement target the project might set is currently set against nothing. Measured: over the 52 endorsed KERs graded by more than one endorsed AOP (113 pairwise gradings), the `evidence` grade has raw agreement 0.805, Krippendorff's ordinal alpha 0.655 and linear-weighted kappa 0.635 with a KER-bootstrap 95% CI of [0.417, 0.803]; `quantitative-understanding-value` over 42 KERs and 99 pairs gives 0.818, 0.753 and 0.735 [0.494, 0.897].
  *Change:* Add `scripts/reference_consistency.py` computing these from the pinned snapshot and writing `reference_consistency.json` with the snapshot release and sha256; cite the figure wherever an agreement target is stated, and state both readings of what it measures (shared authorship may inflate it; legitimate contextual difference may deflate it).
  *Accept:* `make reference-consistency` regenerates the file from the pinned snapshot with identical values; the committed analysis plan (ST-02) quotes the figure and its CI; no agreement target in the repository exceeds the measured ceiling without a written justification.
  *Deps:* S-02 (the reference reader) · *Blocks:* S-04

- **[ST-04] Every published proportion carries its n and an interval** · P1 · S · 🔲 open
  *Problem:* The product prints proportions with no denominator and no interval in at least four places: the vote agreement rendered as "agreement 67%" (`rating_vote.py:91`) from three draws, `prisma_counts["bp_vote_agreement_pct"]` (`verdict_engine.py:757-758`) stored as an integer beside 60-paper denominators, the 84.9% binding rate in `evidence_binding_metrics.json` from one evaluation, and `pct_any` / `pct_substantive` in `ker_topic_completeness.csv` whose denominator appears nowhere in the file.
  *Change:* One helper, `backend/synthesis/proportions.py:render_proportion(k, n)`, returning "k of n (p%, 95% CI [lo, hi])" by the Wilson method, refusing to render a percentage when n < 10 and rendering "k of n" instead. Route every published proportion through it. Add the denominator as a column to the committed CSVs.
  *Accept:* `tests/unit/test_proportions.py` asserts `render_proportion(2, 3)` returns no percentage; a report-rendering test asserts no `%` appears in a rendered report without an n within the same sentence; `ker_topic_completeness.csv` gains an `n_total` column and `build_donuts.py` reads it.
  *Deps:* none

- **[ST-05] Stop writing `evidence_confidence` on new records, and change the two tests that lock it in** · P1 · S · 🔲 open
  *Problem:* D-06 withdrew the band from display and export, but `verdict_engine.py:686` still computes it from the distinct-PMCID count and `:719` writes it to every new `ConsiderationResult`. `_parse_confidence` (`:1630-1649`) defends the derivation in its docstring and `EVIDENCE_CONFIDENCE_RUBRIC` (`:116-123`) still asserts independence, consistency and low bias for a value that is `len({pmcid})`. Two tests actively require the behaviour: `tests/unit/test_verdict_engine.py:404` and `:414` assert that a record whose rating call failed entirely still carries `evidence_confidence == EvidenceConfidence.HIGH`. A stored record is what a secondary analysis reads, so the field is not harmless because the interface hides it.
  *Change:* Set `evidence_confidence` to `INSUFFICIENT` on every new record, or make the field optional and leave it unset; delete `EVIDENCE_CONFIDENCE_RUBRIC` and the independence sentence; rewrite `_parse_confidence`'s docstring to say the derivation is withdrawn and the function exists only to load pre-D-06 rows; rewrite the two tests to assert the withdrawal.
  *Accept:* a record produced by a run on the current tree has `evidence_confidence` unset or `Insufficient`; `grep EVIDENCE_CONFIDENCE_RUBRIC backend/` returns nothing; `tests/unit/test_verdict_engine.py` asserts that a failed rating does not store a High confidence band.
  *Deps:* V-03 (this is V-03's residual, scoped)

- **[ST-06] Render the per-rating evidence block in every exported document** · P1 · M · 🔲 open
  *Problem:* `ConsiderationResult` carries `n_admissible`, `n_accepted`, `n_distinct_sources`, `queries_issued`, `counter_queries_issued`, `abstention_kind`, `empty_reason` and `ungrounded_citations` (`models/evaluation.py:294-320`), all computed at `verdict_engine.py:554-590`. Only `n_distinct_sources` and the evidence character reach `backend/synthesis/report.py` (`:50-66`). The human-validated fraction reaches the interface only (`EvaluationPanel.tsx:891`), so the exported document, which is the artefact a reviewer reads, carries less than the screen. In every archived run that fraction is 0 of n.
  *Change:* One shared renderer, used by `report.py` and `aopwiki_page.py`, emitting a fixed block under every rated axis: level; k and the per-call levels or "not replicated (k=1)"; "rated over N admissible statements, M human-validated"; the selection cut and whether the bucket saturated at the cap (`statement_selection.selection_sentence`); distinct sources with the sentence that the count tests neither independence, consistency nor bias; queries issued and counter-queries issued with `None` rendered as "not recorded"; `abstention_kind` and `empty_reason` when the level is `Not Specified`; the ungrounded-citation count; and the run fingerprint line.
  *Accept:* `tests/unit/test_report_evidence_block.py` asserts the rendered Markdown and the AOP-Wiki page block each contain all ten elements for a rated axis and the abstention elements for an unrated one; a record with zero accepted statements renders "0 human-validated" in both.
  *Deps:* V-08 (this subsumes its rendering half)

- **[ST-07] Replace the vote agreement percentage with the vote itself** · P1 · S · 🔲 open
  *Problem:* At `_BP_VOTE_K = 3` the `agreement` property (`rating_vote.py:51-56`) can only take the values 1.0 and 2/3, so `low_agreement` (`:66-75`) is identically "not unanimous" and the published "agreement 67%" (`:91`) is a proportion of three rendered to the same precision as a 60-paper rate, and is written into PRISMA accounting as an integer percentage (`verdict_engine.py:757-758`).
  *Change:* Publish the ordered vote levels, which `extra["vote"]["levels"]` already holds (`verdict_engine.py:751`), as the primary rendering: "Moderate by ordinal median of 3 calls (High, Moderate, Moderate)". Keep the fraction in the stored record for analysis and remove it from PRISMA accounting, which is a counting ledger over papers.
  *Accept:* a report-rendering test asserts the vote levels appear and that no bare percentage derived from k ≤ 5 appears; `prisma_counts` no longer carries `bp_vote_agreement_pct`.
  *Deps:* S-11 (the disclosure half)

- **[ST-08] Commit the sample-size and power calculation instead of asserting n** · P1 · M · 🔲 open
  *Problem:* S-03 states a sample size with a provisional caveat and no code. Recomputed under the observed endorsed marginal the figure survives, but a number nobody can re-derive is not a pre-registration. The relevant quantity is also not the CI half-width S-03 reports but the power of the pre-registered criterion: at a true linear-weighted kappa of 0.60 the criterion "95% CI lower bound > 0.40" has power 0.72 at n = 100 and 0.85 at n = 150.
  *Change:* Add `scripts/benchmark_power.py` reading the reference marginals from the pinned snapshot and reporting, for a grid of n and true kappa, the CI half-width and the power of the stated criterion under a KER-clustered resampling model; commit its output as the sizing appendix to the analysis plan. Record that the endorsed universe is 340 (AOP, KER) slots over 259 KERs, so the chosen n must state what fraction of the universe it consumes and what is held out.
  *Accept:* `make benchmark-power` reproduces the committed table from the pinned snapshot; the analysis plan's n cites a row of that table; the plan names the held-out complement and the sampling seed.
  *Deps:* ST-02

- **[ST-09] An agreement coefficient is never reported without its marginals and signed difference** · P1 · S · 🔲 open
  *Problem:* S-03 proposes reporting Gwet's AC2 alongside weighted kappa as a remedy for marginal skew. Measured against the observed endorsed quantitative-understanding marginal, a rater that always answers `Low` (which is what Ponder did in 20 of 20 archived runs) scores raw agreement 0.518, linear-weighted kappa 0.000, Gwet's AC1 0.403 and Gwet's AC2 0.564. The AC pair would present a constant, information-free rater as moderately concordant.
  *Change:* Make the reporting unit a block, not a coefficient: both marginal distributions, the full confusion matrix, weighted kappa with its clustered CI, Gwet's AC2, the mean signed ordinal difference with its CI, and the Bowker statistic. Add to the pre-registered criterion a signed-difference clause and a marginal-homogeneity clause, so a degenerate rater fails on marginals even where a coefficient passes.
  *Accept:* `scripts/benchmark_agreement.py` refuses to emit a coefficient without the block; a regression test feeds the degenerate table (reference marginal 141/101/30, rater constant `Low`) and asserts the run is reported as failing the criterion.
  *Deps:* ST-02

- **[ST-10] R-20's ordinal-distance threshold must count abstention flips** · P1 · S · 🔲 open
  *Problem:* R-20 proposes "max ordinal distance ≤ 1" as a stability threshold. `rating_vote.spread` (`:58-64`) ranks only Low / Moderate / High and drops `Not Specified`. In the archived study KER302's empirical axis read `Low, Low, Low, Low, Not Specified` across five replicates: maximum ordinal distance 0, a perfect score, while the axis flipped between rated and unassessable and, through guardrail 1b, abstained the whole indicator on that replicate (`Moderate, Low, Moderate, Low, Not Specified`). The threshold as written would pass the most consequential instability the study found.
  *Change:* Report two quantities per axis in the stability harness: maximum ordinal distance over the rated levels, and the count of replicates whose `abstention_kind` differs from the modal one, with `call_failed` replicates excluded from both and counted separately. Thresholds on both.
  *Accept:* `tests/stability/test_verdict_variance.py` asserts that a fixture of five replicates reading `Low, Low, Low, Low, Not Specified` fails the stability gate.
  *Deps:* R-20

- **[ST-11] Commit the test fixtures the suite requires, or skip the tests that need them** · P1 · S · 🔲 open
  *Problem:* `git ls-files tests/fixtures/aop` returns 0 and the directory on disk is empty, so 53 unit tests error with `FileNotFoundError: tests/fixtures/aop/two_ker_aop.xml` at `backend/ingestion/aopwiki.py:138`. `git ls-files test_runs` returns 0, so the 22 tests in `test_evidence_anchors.py` that call `_archived()` (`:30`) fail with `IndexError` on a clean checkout. The suite that runs on the owner's machine is not the suite in the repository.
  *Change:* Commit `two_ker_aop.xml` (it is a fixture, not data). For `test_runs/`, either commit a single minimal archived record as a fixture, or mark the dependent tests `skipif` on the directory's absence with a message naming D-05, so a clean checkout reports 22 skips and not 22 failures.
  *Accept:* `git clone && pytest tests/unit` on a clean checkout reports zero errors and zero failures attributable to missing inputs; skipped tests name the reason.
  *Deps:* D-05 for the archival half

- **[ST-12] A review whose calls did not run cannot enter any denominator** · P1 · S · 🔲 open
  *Problem:* S-10 covers the reviewer's independence and its swallowed failures. One addition from the measurement side: `reviewers.py:152` returns `{}` when `client is None`, the same empty payload as a failed call at `:168`, so a review invoked without a client is also stored with `no_findings=True` (`:255`). Any rate computed over stored reviews therefore has an unknown denominator, and no reviewer-derived number can enter a benchmark until the denominator is knowable.
  *Change:* Beyond S-10's `calls_attempted` / `calls_failed`, add `calls_skipped_no_client` and make `no_findings` require `calls_attempted > 0 and calls_failed == 0`. Add a ledger query returning, per stored review, the three counts, so a benchmark can state its denominator.
  *Accept:* `tests/unit/test_review_endpoint.py` asserts that a review run with `client=None` stores `no_findings=False` and `calls_attempted == 0`; a store-level test returns the three counts for a mixed fixture.
  *Deps:* S-10

---

## 9. Strategies

Each option states its cost, what it gives up and what it depends on. The recommendation is named.

### 9.1 The published reproducibility claim

| Option | Cost | Gives up | Depends on |
|---|---|---|---|
| **A. Withdraw now, re-measure later** (ST-01 then R-20) | hours | the report temporarily says less about stability | nothing |
| B. Re-measure first, then correct the text | the full R-20 harness plus live key spend, weeks | the wrong number keeps shipping meanwhile | R-18, R-10, a provider budget |
| C. Qualify the existing text in place ("measured on a superseded configuration") | an hour | nothing is corrected; the Jaccard and 73% figures remain wrong, not just stale | nothing |

**Recommended: A.** The defect is not that the numbers are old. Two of the four are wrong against
the data they were drawn from, one cannot be reproduced under any definition, and all were taken
on a different verdict model at a different k. Option C would leave a wrong number under a
disclaimer, which is worse than a shorter sentence. The withdrawal is cheap and independent of
every other item, so it should not queue behind the harness.

### 9.2 What the benchmark compares

| Option | Cost | Gives up | Depends on |
|---|---|---|---|
| **A. Two arms: snapshot for the indicator and QU (n=150), humans for BP and empirical support (n=25)** | one engineering week plus 2-3 assessors for ~25 KERs | the two Handbook axes get a descriptive result, not a criterion | ST-02, S-01, S-02, D-06 (rater attribution) |
| B. Snapshot arm only | one engineering week | no measurement at all of the two axes the Handbook defines; validates only a Ponder convenience quantity | ST-02, S-01, S-02 |
| C. Human arm only | assessor recruitment, no engineering | n capped near 25, so no criterion is decidable; wastes an existing 340-slot graded reference | S-04, D-06 |
| D. Abandon agreement; report reliability and discrimination only (S-06) | lowest | no external comparison exists at all, and "how do we know it is right" has no answer | R-20 |

**Recommended: A.** B is what the data makes easy and it validates the wrong object: the
integrated indicator is explicitly a non-Handbook convenience, so a project whose only external
validation is of that quantity has validated its own construct. C leaves 340 graded reference
slots unused. D is a necessary complement, not a substitute, and should run regardless.

### 9.3 Sample size and criterion

| Option | Cost | Gives up | Depends on |
|---|---|---|---|
| n = 100 at criterion lower bound > 0.40 (S-03 as written) | 100 blinded runs | power 0.72, below convention; a null result is ambiguous | ST-08 |
| **n = 150 at criterion lower bound > 0.40** | 150 blinded runs, 44% of the endorsed universe | no independent replication pool remains at the endorsed tier | ST-08 |
| n = 150 drawn from endorsed plus Under Review (465 slots) | same run cost | the reference tier is mixed and must be reported as a stratum | ST-02, S-02 tier recording |
| n = 50 pilot, then decide | 50 runs | nothing is concluded; a pilot kappa at n=50 has a half-width of ±0.22 | ST-08 |

**Recommended: n = 150 drawn from the endorsed tier, with the Under Review tier declared as the
replication pool.** This is the only option that both reaches 0.85 power against the criterion and
leaves something to replicate in. The stratification must be recorded, and the pre-registration
must state that the endorsed pool is 340 slots and the draw consumes 44% of it.

### 9.4 How the per-topic ratings combine

The three axes are ordinal labels over heterogeneous considerations with different Handbook
descriptors and different evidence. **There is no arithmetic that applies to them**: they are not
measurements on a common scale, the levels are not equally spaced, and no weighting is derivable
from the Handbook, which keeps the three calls separate and integrates only at the AOP level.

| Option | Cost | Gives up | Depends on |
|---|---|---|---|
| **A. Keep the 3×3 decision table, publish it in every report, make the invariant a clamp** | days | the indicator stays a stated convention and not a derived quantity, which is what it is | V-09 |
| B. Drop the roll-up; publish the three axes as a profile | days, plus interface work | users want one number; and the AOP-Wiki `evidence` comparison loses its Ponder counterpart, which removes the only executable benchmark arm | ST-02 |
| C. Replace with `min()` over the axes | hours | min() is arithmetic over an ordinal scale, and makes the indicator a function of whichever axis retrieved least | nothing |
| D. Fit weights from the endorsed reference | weeks | the indicator becomes a model trained on the reference it is then scored against, which destroys the benchmark | ST-02, a training/test split |

**Recommended: A, with the profile shown first.** Keep the lookup table, publish the table itself
in the methods block so any reader can apply it, show the triple (BP, empirical, QU) above the
indicator, and name the matrix cell used. Replace the `assert` with a demote-and-log clamp (V-09),
which the measurement in the §4 status table shows is not currently enforced under `python -O`. Reject D explicitly
and in writing: a fitted roll-up cannot be validated against the data it was fitted to, and
nothing else is available.

### 9.5 What accompanies every rating

| Option | Cost | Gives up | Depends on |
|---|---|---|---|
| **A. One shared renderer emitting the fixed ten-element block in report and AOP-Wiki page** | days | report length | ST-06 |
| B. Render only the human-validated fraction (V-08 as written) | hours | nine of the ten elements, including the selection cut and the abstention reason | V-08 |
| C. Link out to the interface for the detail | hours | the exported document is the artefact a reviewer reads offline; a link is not a disclosure | nothing |

**Recommended: A.** The quantities already exist on the record and are computed on every run; this
is a rendering gap, not a measurement gap, and it is the cheapest substantial improvement to the
product's defensibility in the whole lane.

### 9.6 Interval discipline

| Option | Cost | Gives up | Depends on |
|---|---|---|---|
| **A. One `render_proportion(k, n)` helper, refusing a percentage below n = 10** | a day | some figures become "2 of 3" instead of "67%", which is the point | ST-04 |
| B. Add intervals case by case | the same work, spread out and incomplete | consistency; new proportions will be added without them | nothing |
| C. Document a convention and rely on review | nothing | enforcement | nothing |

**Recommended: A.** A helper that refuses is the only version of this that survives the next
feature.

### 9.7 Stability measurement

| Option | Cost | Gives up | Depends on |
|---|---|---|---|
| **A. Build the fixed-evidence replay once and let R-20, R-32 and R-40 consume it** | the largest single item in the lane's scope | nothing; the three items describe one harness | R-10, R-17, R-08, R-16, LA-02 |
| B. Build R-20's harness alone | less now | R-32 and R-40 rebuild the same replay | the same |
| C. Rename `test_verdict_variance` to what it asserts and defer the harness | an hour | any measurement of the current instrument | nothing |

**Recommended: A**, with **C as an immediate stopgap**. C costs an hour and removes a false
citation from `docs/PHASES.md` today; A is the real answer and the three items should be merged
into one before any of them is scheduled, because they specify the same replay three times.

### 9.8 Negative controls

| Option | Cost | Gives up | Depends on |
|---|---|---|---|
| **A. 5-8 controls as a blocking rule, no rate claimed** | hours to build the fixture | any quantitative statement about false-positive rate | S-05 |
| B. 30+ controls to support a rate | substantial run cost | nothing, but the money buys an interval of limited interest | S-05, ST-08 |

**Recommended: A.** The purpose of a negative control here is to catch a catastrophic failure
mode, not to estimate its frequency. S-05 should be amended to drop the word "rate".

---

## 10. The limits of this verification

* **No pipeline was run and no model was called.** Every statement about run-to-run behaviour comes
  from the 21 archived records in `test_runs/`, which were produced on `claude-haiku-5-5`
  (and `claude-sonnet-4-6` for `r101`) between, on the fingerprint evidence, a configuration that
  predates the admission/selection split and the k=3 vote. **Nothing in this report measures the
  current instrument.** That is R-20's job and it remains undone.
* **The replicate statistics rest on 4 KERs.** Every figure in §3.1 has an effective cluster count
  of 4. The intervals quoted are the naive ones and are stated as such; cluster-aware intervals
  would be wider. No KER-level generalisation should be drawn from them.
* **The read-set Jaccard in §3.1(b) is computed over admissible supporting statements per axis**,
  because `selected_for_rating` is absent from every stored statement (the records predate the
  split). At the time those runs were made the cap was applied at admission, so the admissible set
  *was* what the rating read; on a current run the two differ and the figure would have to be
  recomputed over the selected subset.
* **The reference internal-consistency figures in §3.6 are not an inter-rater reliability.** Two
  endorsed AOPs grading the same KER may share authors, or may be grading the relationship in
  genuinely different biological contexts. Both readings are given in §3.6 and neither is resolved
  here. They are a usable first bound on the ceiling and not a substitute for S-04's human arm.
* **The Monte Carlo in §6.2 assumes no systematic bias** (the simulated rater reproduces the
  reference marginal) and multinomial sampling of independent rows. A real comparison will have
  both a marginal shift and KER clustering, so the quoted powers are optimistic. ST-08 asks for
  the clustered version.
* **Gwet's AC1 and AC2 were implemented directly** because `irrCAC` could not be installed in this
  environment (dependency resolution failure). Krippendorff's alpha came from the `krippendorff`
  package (0.9.0) and Cohen's kappa machinery from `statsmodels` 0.15.0; the AC values should be
  re-checked against `irrCAC` before they are published anywhere outside this audit.
* **The suite was run with `sentence_transformers` stubbed** and `test_agent_profiles.py` excluded,
  because `torch` in `.venv-agent` is broken. The 848 passes do not cover the embedding path, and
  `test_agent_profiles.py` (whole module) was not run at all. The project's own `.venv` was not
  usable from here, so whether the suite is green under the real environment was not verified.
* **The front end was not read beyond two greps**, the live database was not opened, `app.py` was
  read only around the lines the roadmap cites, and no export was rendered. Statements about what
  the exported report contains come from reading `report.py`, not from rendering one.
* **Not assessed at this depth:** `backend/assessment/essentiality.py`, the AOP-level synthesis
  statistics, the statement bank's reuse accounting, the token ledger, `verify_corpus.py`, and the
  three completeness CSVs beyond their headers, denominators and the endorsed subset of
  `aop_full_assessment.csv`.
