# What the retrieve-driven gather adds on top of the dossier pass

**Dated 2026-12-01. Measured on the post-R-17 code** (the gather's termination
counters changed with that item: a bank statement no longer discharges the per-axis
support target, so a measurement taken before R-17 does not describe this pipeline).

## Why this note exists

R-18 shipped full-paper extraction (`assessor._full_paper_extraction`), but it did not
retire the retrieve-driven gather: `assess()` runs the dossier pass over every indexed
paper and then runs `_gather()` / `_sharded_gather()` on top, so a run pays for both.
Whether the second pass earns its cost is the owner's decision, and this note is the
evidence under it. **Nothing was removed.**

Before this change a run reported one admitted set and no way to apportion it. Three
counts are now recorded on every run, in `record.prisma_counts`:

| key | meaning |
|---|---|
| `dossier_statements` | admitted by the per-paper dossier pass |
| `gather_statements` | admitted by everything that ran after it (gather, shards, floor-axis sweeps) |
| `gather_duplicates_of_dossier` | proposed after the dossier pass on a span the dossier had already grounded |

The third was previously invisible: every duplicate landed in the single
`duplicate_skipped` counter, which also holds duplicates internal to one pass, so the
quantity the keep-or-remove decision turns on could not be read out of a stored run.

## The fixture measurement

Offline fixture, committed at
`tests/unit/test_full_paper_extraction.py::measure_gather_contribution`
(asserted by `test_the_gathers_marginal_contribution_is_attributable`). Four papers,
two findings each, a stubbed model on each pass, both passes driven in the order
`assess()` runs them. The dossier reads all four papers and grounds both findings in
three of them; it returns nothing for the fourth. The gather then proposes four
statements: three on spans the dossier already holds, one on the paper the dossier
never reached.

| quantity | value |
|---|---|
| papers in the index | 4 |
| admitted from the dossier pass | 6 |
| statements the gather proposed | 4 |
| of those, duplicates of a dossier span | 3 |
| admitted from the gather | 1 |
| admitted in total | 7 |

So on this fixture the gather's marginal contribution is 1 of 7 admitted statements
(14%), and 3 of its 4 proposals (75%) were evidence the dossier pass already held.

## What this measurement is, and is not

It is a **structural** measurement: it establishes that the two passes' contributions
are separately attributable, that a gather proposal landing on a dossier span is
counted as such, and that the instrumentation reports the quantity the decision needs.

It is **not an empirical estimate** of the live gather's marginal yield. The split
above is a property of the stubbed proposals in the fixture, not of what a model
proposes against a real corpus; a different stub would give a different ratio. No live
LLM call was made (no API key, and none is wanted for a committed fixture). The real
figure can only come from the counters above on live runs.

## Recommended next step (owner's call, not taken here)

Run the three counters over a handful of live KER assessments and read
`gather_statements` against `gather_duplicates_of_dossier`. If the gather's unique
admissions stay in the low single digits per run while it re-proposes what the dossier
already holds, retiring it removes a whole LLM pass without losing evidence. Until
those numbers exist on live runs, the gather stays.
