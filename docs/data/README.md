# docs/data

Census tables derived from the **AOP-Wiki quarterly XML export of 2026-10-01** (the release
`design/coverage-donuts/build_donuts.py` declares as `RELEASE`). They feed the coverage
donuts on the landing page. The AOP and KER counts (599 AOPs, 2,381 KERs) match the
2026-10-01 export.

| File | What it holds |
|---|---|
| `ker_assessment_census.csv` | One row per KER: number of AOPs using it, best WoE and QU ratings, lengths of the narrative fields, and whether each is present. |
| `ker_topic_completeness.csv`, `ker_topic_completeness_per_ker.csv` | Topic completeness of KER pages, aggregated and per KER. |
| `aop_full_assessment.csv` | One row per AOP: how many of its KERs are assessed. |
| `evidence_binding_metrics.json` | Evidence-binding metrics from Ponder's grounding evaluation (see `docs/roadmap/ROADMAP_2026-12-01.md`). |

Source content is AOP-Wiki (CC BY-SA 4.0). These derived tables carry the same licence and
need attribution to AOP-Wiki. The generator that wrote the census CSVs is not in this
repository; the revised plan tracks regenerating them from the pinned snapshot.
