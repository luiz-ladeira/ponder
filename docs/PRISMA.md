# Is Ponder PRISMA? An item-by-item answer

*Assessed 2026-12-14 against PRISMA 2020 (Page et al., BMJ 2021;372:n71) and
PRISMA-S (Rethlefsen et al., Syst Rev 2021;10:39). Every claim below was checked
against the code or against the archived run records in `test_runs/`; where a
claim could not be checked it says so.*

---

## The straight answer

**Ponder is not a systematic review, and it should stop using the phrase.**

What Ponder is: **PRISMA-informed record-keeping over one database.** For each key
event relationship it issues a set of searches against Europe PMC — restricted to
the open-access full-text subset — downloads what the per-arm result ceiling
allows, reads full texts, and extracts claims that carry a verbatim quotation
whose character span is checked against the stored text. It records every one of
those steps in numbers that now add up, it stores each search query verbatim with
its filters and hit count, and it pins the text it read by SHA-256. That part of
the work is genuinely strong — on search reporting (PRISMA-S) it is better than
much of the published review literature.

What Ponder is not, structurally and not by omission:

- **no registered protocol.** The search strategy is generated per run from the
  relationship being assessed, so there is no pre-specified strategy that could
  have been registered before the review began.
- **no screening.** There is no title/abstract screening step. Every downloaded
  record is eligible for full-text retrieval; the corpus is bounded by Europe PMC
  relevance rank and two configured caps.
- **no dual independent review.** One model pass extracts; there is no second
  independent screener or extractor and no reconciliation.
- **one information source,** and only its open-access subset. No second database,
  no registry, no citation chasing, no grey literature, no contact with authors.
- **no risk-of-bias instrument.** Study type is recorded as a descriptor. It is
  not SYRCLE, not OHAT, not ToxRTool, and no reporting-bias assessment is made.

Those five are not gaps a careful implementation closes; four of them are
different projects and one (screening) was removed on purpose and for a
documented reason (`backend/api/app.py:4066-4080`). So the honest claims are:

> Ponder reports study selection in the **PRISMA 2020 flow-diagram layout** and
> reports its search **close to PRISMA-S**.

and the dishonest ones, which this pass removes from the product, are
"systematic review", "PRISMA flow", "PRISMA-compliant" and "Systematic Review
Protocol".

---

## The one measured defect, and its fix

Until this pass the product told every reader of a report that the bulk of its
funnel had been excluded by criteria that had already been applied inside the
query.

From `test_runs/KER302_r1_record.json`:

```
prisma_counts.identified             4429
prisma_counts.after_date_oa_filter    151
prisma_excluded.by_date_oa_filter    4278     <- 96.6% of every record identified
prisma_exclusion_reasons.by_date_oa_filter:
  "Excluded by Europe PMC OA + 15-year date filter
   (not OA full text, preprint, or out of window)."
```

That sentence was false. `backend/retrieval/epmc.py:331-356` builds the query as
`({query}) AND {OA clause}{date clause}[ AND (type clauses)]` — the open-access,
full-text, non-preprint, publication-type and date criteria are **inside the
query string** — and `:390-395` reads `hitCount` for that same query into
`identified`. Every one of the 4429 records therefore already met those criteria,
and not one of them could be excluded by them afterwards. The 4278 were simply
never downloaded: the per-arm result ceiling (`MAX_ARTICLES`) stopped the cursor
walk through Europe PMC's relevance ranking.

The difference matters to a reader. "Excluded by eligibility criteria" says the
review looked and rejected. The truth is that the review never looked, and the
records behind that box cannot be listed, characterised, or checked for the
direction of what they would have contributed.

**Fixed in this pass:**

| | |
|---|---|
| key | `by_date_oa_filter` → `not_retrieved_within_search_ceiling` (`backend/store/prisma_compat.py`, with an alias so every stored record still renders) |
| reason | "Not examined. These records matched the search, including its open-access, full-text, publication-type and date criteria, but were never downloaded: the per-arm result ceiling (MAX_ARTICLES) stopped the walk through the Europe PMC relevance ranking. This is a resource limit, not an eligibility criterion, and the records behind it cannot be listed individually because they were never fetched." (`backend/synthesis/prisma.py`) |
| label | `_after_filter_label` returned "After OA + 15-year date filter"; it now returns "Records downloaded and de-duplicated" (`backend/synthesis/report.py`) |

A second, smaller accounting error was found and fixed at the same time: the
exclusion arms did not tile. `not_screened_for_fulltext` was computed as
`after_date_oa_filter - fulltext_attempted`, which spans two transitions, so
anything the publication-type filter had already removed was counted twice. On
`test_runs/KER31_r1_record.json` the stored value is 90 where the queue actually
lost 88 (`after_date_oa_filter=150`, `review_excluded=2`,
`fulltext_queued=148`, `fulltext_attempted=60`). Arms are now derived from
adjacent present stages (`prisma_compat.derive_arms`), and every arm plus its
downstream box equals its upstream box on all 21 archived records.

---

## PRISMA 2020, item by item

27 numbered items, 42 including sub-items. Tally over sub-items:
**6 met, 20 partly met, 10 not met, 6 not applicable.**

### Title and abstract

| # | Item | Verdict | Evidence / what is missing |
|---|---|---|---|
| 1 | Title identifies the report as a systematic review | **n/a** | Deliberately not met: a Ponder report must *not* be identified as a systematic review. Reporting it as one would be the error. |
| 2 | Structured abstract | **n/a** | Same reason. A KER assessment carries a WoE verdict and its rationale, not a review abstract. |

### Introduction

| # | Item | Verdict | Evidence / what is missing |
|---|---|---|---|
| 3 | Rationale | **partly** | The relationship under assessment and the mechanistic rationale for the query are stored (`record.query_mechanism_rationale`, `topic_queries`). What is missing is a statement of the rationale *in the context of existing knowledge* — why this KER, now, against what is already known. |
| 4 | Objectives | **met** | The question is explicit and machine-stated: one key event relationship, assessed on the Handbook's axes. Each axis has its own stored query and its own evidence. |

### Methods

| # | Item | Verdict | Evidence / what is missing |
|---|---|---|---|
| 5 | Eligibility criteria | **partly** | Open-access, full-text, non-preprint, publication-type and date criteria are stated and enforced inside the query (`epmc.py:331-356`) and recorded per arm in `RetrievalSpec`. There are no population, comparator or study-design criteria. And the constraint that actually determines the corpus — relevance rank plus two caps — is not an eligibility criterion at all. |
| 6 | Information sources | **partly** | One source: Europe PMC, open-access subset, named with the date of each search. The **statement bank** is a second, non-systematic route into the evidence base; PRISMA would require it declared as an information source, and it now is — reported beside the flow as `papers_reused_from_bank`, drawn outside the funnel in the figure, and described in prose. |
| 7 | Search strategy | **met** | `RetrievalSpec` stores, per arm: `issued_query` verbatim as sent, `oa_filter`, `date_filter_absolute`, `article_types`, `page_size`, `max_results`, `retrieved_at`, `epmc_total_hit_count`, and a `spec_sha256` over the identity fields. This is fuller than most published reviews report. |
| 8 | Selection process | **not met** | There is no selection process. Records are ordered by Europe PMC relevance and truncated at `MAX_ARTICLES` and `MAX_FULL_TEXT`. No title/abstract screening, no independent second screener, no reconciliation, no automation-assisted screening to describe. |
| 9 | Data collection process | **partly** | Extraction is a single model pass per paper with 4-tier span verification against the stored JATS text — reproducible and checkable, but single and non-independent. Human accept/reject of statements exists *after* extraction, not as a second extraction. No contact with study authors. |
| 10a | Data items — outcomes | **partly** | The Handbook's descriptors are collected per statement (study type, species, stressor, direction, dose/response descriptors where present). There is no pre-specified list of outcome domains sought in every study, and no rule for what to do when a study reports several compatible outcomes. |
| 10b | Data items — other variables | **partly** | Same: collected consistently, not pre-specified. |
| 11 | Study risk of bias assessment | **not met** | No instrument. Study-type classification is a descriptor, not a judgement; nothing is rated for randomisation, blinding, attrition or selective reporting, and no assessor independence exists to report. |
| 12 | Effect measures | **n/a** | No effect measure is computed. Synthesis is narrative by design. |
| 13a | Eligibility for synthesis | **partly** | Statements are routed to axes by consideration key, and the routing is recorded. The grouping rule is stated in code and in the methodology page, not as a pre-specified synthesis plan. |
| 13b | Data preparation | **met** | JATS chunking, de-duplication, span re-anchoring and the four verification tiers are documented and their counts are stored. Nothing is silently dropped. |
| 13c | Tabulation and visual display | **partly** | The study-record table and the per-topic tables display every statement used; this pass adds the study-selection figure. Results are not displayed grouped by any study characteristic. |
| 13d | Synthesis methods | **met** | Narrative synthesis in the Handbook's own vocabulary, with the explicit decision that no numeric aggregation is performed. The absence of meta-analysis is a stated method, not an omission. |
| 13e | Heterogeneity exploration | **not met** | No heterogeneity is characterised or explored. |
| 13f | Sensitivity analyses | **not met** | None of the synthesis. The 20-run replicate study is a sensitivity analysis *of the method* and a good one, but it is not a sensitivity analysis of a result. |
| 14 | Reporting bias assessment | **not met** | And this is the one that bites hardest. An open-access-only corpus is selected on *accessibility*, which correlates with funder, discipline, country and publication era. Nothing in Ponder measures that selection or its direction. The PubMed coverage audit (`backend/retrieval/pubmed_coverage.py`) supplies an adjacent number — how much of the PubMed hit set is OA-reachable — which is the nearest thing to a denominator and is not the same thing. |
| 15 | Certainty assessment | **partly** | The Becker/OECD Handbook rubric is a certainty framework and is applied with its descriptors stated. GRADE is not used, and the quantitative confidence indicator is already labelled in the product as a convenience rather than a grade. |

### Results

| # | Item | Verdict | Evidence / what is missing |
|---|---|---|---|
| 16a | Study selection, with a flow diagram | **met** (as of this pass) | `backend/synthesis/prisma_figure.py` draws the flow in the PRISMA 2020 layout from the stored counts, with an exclusion arm at every transition, the bank aside outside the funnel, and the departures on the figure. Before this pass the report showed five unheaded count cards and an eight-row table with no exclusion arm. |
| 16b | Studies excluded, with reasons | **partly** | Counts and reasons exist for every arm, and the per-report roll-call for everything retrieved is in `corpus_manifest` and `unread_papers`. The records removed by the result ceiling **cannot** be listed individually, because they were never downloaded. That is a real and now-reported consequence of the design. |
| 17 | Study characteristics | **partly** | Characteristics are recorded per statement rather than per study, and the citation metadata is complete, but there is no per-study characteristics table of the kind item 17 asks for. |
| 18 | Risk of bias in studies | **not met** | Follows from item 11. |
| 19 | Results of individual studies | **partly** | Every admitted statement is shown with its verbatim quotation, its source and its span — stronger than most reviews at the quotation level. There are no per-study effect estimates or precision, because none are extracted. |
| 20a | Synthesis — characteristics and risk of bias of contributing studies | **partly** | Contributing studies are listed and described; risk of bias is absent (item 11). |
| 20b | Statistical synthesis results | **n/a** | No statistical synthesis. |
| 20c | Heterogeneity investigations | **n/a** | — |
| 20d | Sensitivity analyses of the synthesis | **n/a** | — |
| 21 | Reporting biases | **not met** | Follows from item 14. |
| 22 | Certainty of evidence | **partly** | The axis rating and its rationale are given per axis; certainty is not reported per outcome in the PRISMA sense, because outcomes are not the unit. |

### Discussion

| # | Item | Verdict | Evidence / what is missing |
|---|---|---|---|
| 23a | General interpretation | **partly** | The WoE verdict and its rationale are the interpretation. It is not set against other evidence or other reviews. |
| 23b | Limitations of the evidence | **partly** | Uncertainties and measurability constraints are recorded per topic; the OA-selection limitation is now stated on the figure but is not quantified. |
| 23c | Limitations of the review processes | **partly** → **met** for the selection process once this document is linked from the product. `record.degradations` records every departure of a run from its configuration, which is an unusually honest version of this item. |
| 23d | Implications | **partly** | Implications for AOP development are stated per topic; implications for future research are not systematically drawn. |

### Other information

| # | Item | Verdict | Evidence / what is missing |
|---|---|---|---|
| 24a | Registration | **not met** | No registration, and structurally so: the search strategy is generated at run time. |
| 24b | Protocol access | **not met** | No protocol exists to make available. The *configuration* of a run is fully recorded (`run_fingerprint`, `RetrievalSpec`, settings), which is reproducibility, not pre-specification — the two are often confused and are not the same guarantee. |
| 24c | Amendments | **partly** | `record.degradations` is a genuine partial analogue: every departure from the configured run is recorded and reported. |
| 25 | Support | **partly** | Authorship and institution are stated in the product; no funding statement or funder role is recorded per assessment. |
| 26 | Competing interests | **not met** | No competing-interests declaration is produced with an assessment. This is the cheapest unmet item on the list. |
| 27 | Availability of data, code and other materials | **met** | `corpus_manifest`, `corpus_digest` with pinned body SHA-256s, `prov.jsonld`, `origins.csv`, `PROVENANCE.txt`, the exported bundle, and a public code repository. |

---

## PRISMA-S, item by item

16 items: **6 met, 3 partly met, 4 not met, 3 not applicable.**

| # | Item | Verdict | Evidence / what is missing |
|---|---|---|---|
| S1 | Database name | **met** | Europe PMC, named, with its platform and the open-access restriction stated. |
| S2 | Multi-database searching | **not met** | One database. |
| S3 | Study registries | **not met** | None searched. |
| S4 | Online resources and browsing | **n/a** | None used. |
| S5 | Citation searching | **not met** | No forward or backward citation chasing. This is the cheapest real improvement in coverage available to Ponder, and it is named here as open rather than closed. |
| S6 | Contacts | **n/a** | No authors or experts contacted. |
| S7 | Other methods | **partly** | The statement bank is the other method: prior grounded statements matched by similarity. It is now declared, counted and drawn outside the funnel. What is missing is a stated rule for when a bank statement is admissible to a different relationship. |
| S8 | Full search strategies | **met** | Verbatim per arm, as issued, with the filters inside the string. |
| S9 | Limits and restrictions | **met** (as of this pass) | Open access, full text, non-preprint, publication type and date were already reported. The per-arm result ceiling and the full-text cap are *also* limits and are now reported as such instead of being mislabelled as an eligibility exclusion. |
| S10 | Search filters | **partly** | A bespoke publication-type exclusion is used and is stated verbatim; it is not a published, validated filter and is not cited as one. |
| S11 | Prior work | **n/a** | The strategy is not adapted from a published search. |
| S12 | Updates | **not met** | No re-run schedule; an assessment is a snapshot. Re-running produces a new version rather than an update with its own reported increment. |
| S13 | Dates of searches | **met** | `RetrievalSpec.retrieved_at` per arm. |
| S14 | Peer review of the search | **partly** | The two-step confirm flow lets a user read and edit the generated strategy before it is issued. That is the only analogue of peer review, it is optional, and it is not PRESS. |
| S15 | Total records | **met** | `epmc_total_hit_count` per arm, summed into `identified`. |
| S16 | Deduplication | **met** | De-duplicated on PMCID across search arms, with the method stated and the number reported (`duplicates_removed`), and the figure now subtracts it on the arm where it belongs. |

---

## Replacement wording register

Every surface that over-claimed, the words it used, and the words to use instead.
"Applied" means this pass changed it; "handoff" means the file belongs to another
owner this pass and the replacement string is given verbatim so it can be applied
without composing anything.

| File:line | Now | Instead | Status |
|---|---|---|---|
| `backend/synthesis/prisma.py` (reason string) | "Excluded by Europe PMC OA + 15-year date filter (not OA full text, preprint, or out of window)." | "Not examined. These records matched the search, including its open-access, full-text, publication-type and date criteria, but were never downloaded: the per-arm result ceiling (MAX_ARTICLES) stopped the walk through the Europe PMC relevance ranking. This is a resource limit, not an eligibility criterion, and the records behind it cannot be listed individually because they were never fetched." | **applied** |
| `backend/synthesis/report.py:214` `_after_filter_label` | `After OA + {dw}-year date filter` | `Records downloaded and de-duplicated` | **applied** |
| `backend/synthesis/report.py:560` | `## Systematic Review (PRISMA) Flow` | `## Study selection (PRISMA 2020 flow-diagram layout)`, followed by "Ponder is not a systematic review. This table uses the PRISMA 2020 layout so that every record retrieved is accounted for; the departures are listed beneath it." | **applied** |
| `frontend/src/components/EvaluationPanel.tsx:1639` | `<h3 …>Systematic Review Protocol</h3>` | `<h3 …>Search and screening for this run</h3>` | handoff |
| `frontend/src/components/EvaluationPanel.tsx:1640-1648` (the paragraph under the heading) | — | add: "The largest drop in the flow below is records the search matched and the run never downloaded, because the per-arm result ceiling stopped the walk through Europe PMC's relevance ranking. That is a resource limit, not an eligibility criterion, and the figure labels it as one." | handoff |
| `backend/api/app.py:1669` | `<a href="#prisma" class="section-link">9. PRISMA-style counts</a>` | `<a href="#prisma" class="section-link">9. Study selection</a>` | handoff |
| `backend/api/app.py:2050` | `<h2 id="prisma">9. PRISMA-style counts &amp; per-phase exclusions</h2>` | `<h2 id="prisma">9. Study selection: the flow Ponder reports, and where it departs from PRISMA 2020</h2>` | handoff |
| `backend/api/app.py:1809` | `The raw EPMC <code>hitCount</code> is captured as the PRISMA "identified" count.` | `The raw Europe PMC <code>hitCount</code> is captured as the "records identified" count. It counts records matching a query that already contains the open-access, full-text, non-preprint, publication-type and date clauses, so no record is later excluded by those criteria. It is summed across search arms, and a record returned by two arms is counted twice here and removed once at the next box.` | handoff |
| `backend/api/app.py:2059` | `<tr><td>identified</td><td>Raw EPMC <code>hitCount</code> for the search query + OA filter</td></tr>` | `<tr><td>identified</td><td>Europe PMC <code>hitCount</code> for the issued query, summed across search arms. The open-access, full-text, non-preprint, publication-type and date clauses are inside that query, so every identified record already meets them and none is excluded by them later.</td></tr>` | handoff |
| `backend/api/app.py:2060` | `<tr><td>after_date_oa_filter</td><td>Articles passing the date window (included in returned list)</td></tr>` | `<tr><td>after_date_oa_filter</td><td>Records actually downloaded and de-duplicated. The name is historical and does not describe the box: what stands between it and <code>identified</code> is the per-arm result ceiling (MAX_ARTICLES), not a filter.</td></tr>` | handoff |
| `backend/api/app.py:2061-2062` | `<tr><td>abstract_screened</td><td>Candidates that passed title/abstract screening (an LLM pass over the main pool; axis-pass sources bypass it, see §Retrieval)</td></tr>` | `<tr><td>abstract_screened</td><td>The whole candidate pool. No title/abstract screening is performed; the key is retained under its old name so stored records still render, and it does not mean what its name says.</td></tr>` | handoff |
| `backend/api/app.py:2258` | `<li>A registered PRISMA systematic-review protocol (pre-registered inclusion/exclusion criteria); the counts in §9 are record-keeping only</li>` | `<li>A systematic review. Ponder reports study selection in the PRISMA 2020 flow-diagram layout and reports its search close to PRISMA-S, but it registers no protocol, performs no title/abstract screening, uses one database restricted to its open-access subset, screens and extracts with a single non-independent reviewer, and applies no risk-of-bias instrument. See <code>docs/PRISMA.md</code> for the item-by-item assessment.</li>` | handoff |
| `backend/api/app.py:2800` (count card label) | `after OA + date filter` | `downloaded & de-duplicated` | handoff |
| `backend/api/app.py:2626` | `n_cited = pc.get("with_statement", len(ordered))` | `n_cited = pc.get("sources_cited", len(ordered))` — `with_statement` now excludes bank-reused papers, so the card would contradict the reference list printed beneath it on any run with bank reuse. `sources_cited` is written by `populate_prisma_counts` and is the union over both routes. | handoff |
| `backend/assessment/topic_engine.py:1048` | ``f"after OA + date filter: {pc.get('after_date_oa_filter', 0)}; "`` | ``f"downloaded and de-duplicated: {pc.get('after_date_oa_filter', 0)}; "`` — the same false label, on the Evidence Collection Strategy topic, which is the text that goes onto the KER page and into the AOP-Wiki proposal. | handoff |
| `frontend/src/components/EvaluationPanel.tsx:1757` | the per-phase exclusion list falls back to the raw dict key when no reason is stored | use `prisma_compat.EXCLUSION_PHRASES` for the label (the backend now stores a reason for every arm it writes, so the fallback should rarely fire — but when it does it prints `not_retrieved_within_search_ceiling` at a reader). | handoff |
| `frontend/src/components/AboutPanel.tsx:119` | `retrieval funnel and PRISMA flow.` | `retrieval funnel and the study-selection flow.` | handoff |
| `frontend/src/components/AboutPanel.tsx:167` | `the evidence-confidence rubric, the PRISMA flow and the reproducibility stance.` | `the evidence-confidence rubric, how study selection is accounted for, and the reproducibility stance.` | handoff |
| `backend/api/app.py:2803-2805` | five unheaded count cards | insert `backend.synthesis.prisma_figure.render_figure_html(record)` above (or instead of) the cards. It is WeasyPrint-safe inline SVG with no external asset. | handoff |

---

## What would actually move Ponder closer, in order of value for effort

1. **Citation chasing** (PRISMA-S S5). Forward and backward from the retrieved
   set. The single cheapest real improvement in coverage, and it does not need a
   second database licence.
2. **A competing-interests line** on each assessment (item 26). Minutes of work.
3. **Report the OA-selection denominator** (item 14). The PubMed coverage audit
   already computes the adjacent number; stating "this corpus is the X% of
   matching records that are open access" would turn an unmeasured bias into a
   measured one.
4. **A second information source** (S2). Real work, real gain.
5. **Reinstating screening** (item 8) is the largest single step towards
   conformance and is a pipeline decision, not a rendering one. It was removed
   because an unconstrained model screen, not the configuration, was setting the
   size of the evidence base (`backend/api/app.py:4066-4080`). Putting a screening
   box back into the diagram with a real count requires solving that first.
6. **Dual independent extraction** (item 9) and **a risk-of-bias instrument**
   (item 11) are each their own project, and the second is arguably its own
   research question when the reader is a model.

Until those land, the figure states each absence on its face, which is the point:
a reader should be able to see what the number does *not* cover without opening
this file.
