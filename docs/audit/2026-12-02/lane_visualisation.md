# Lane report: visualisation
> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.

**Ponder full-scope audit, 2026-12-02. Lane tag for new issues: `VZ`.**
Scope: every chart, graph, diagram and visual encoding the product shows or exports, judged on
whether it represents the evidence honestly and readably. Roadmap items in scope: P-06, P-07, the
network and pathway views, and the visual layer of the export path.

---

## 1. Scope and method: what was run, what was read

### 1.1 Executed

The sandbox grants `/home/ladeira/Ponder` read-only, so nothing was executed in the repository
itself. The frontend was copied into a writable workspace (`src`, `public`, `index.html`,
`package.json`, `package-lock.json`, `tsconfig.json`, `vite.config.ts`, `node_modules`) and the
following were run against that copy. The repository is unchanged.

| Command | Result |
|---|---|
| `./node_modules/.bin/tsc --noEmit` (in `/home/ladeira/Ponder/frontend`, read-only is sufficient) | **exit 2**, 27 errors. All 27 are in test files and `src/test/setup.ts`. **Zero errors in application source.** |
| `./node_modules/.bin/vite build` (workspace copy) | **exit 0**. Entry chunk `index-DdIa-HCN.js` = **803,293 bytes**, CSS 17,009 bytes, 301 modules, 7.52 s. |
| `npm install --save-dev vitest@^2 @testing-library/react@^16 @testing-library/user-event@^14 @testing-library/jest-dom@^6 jsdom@^25` (workspace copy) | exit 0, 90 packages added. Needed because the repository declares none of them. |
| `vitest run` over the whole suite, with a `vitest.config.ts` I had to author because the repository has none | **5 files passed (41 tests), 5 files failed to collect.** All five collection failures are the same cause: `src/fixtures/shape/aop_evaluation_record.json` does not exist in the tree. |
| `vitest run src/aop/__tests__/lanes.test.ts src/__tests__/links.test.ts` | **26 passed.** The lane arithmetic in scope for P-07 is correct against its own assertions. |

Colorimetry was computed in the Python kernel, not asserted: sRGB relative luminance per WCAG 2.1,
colour-vision-deficiency simulation by the Machado, Oliveira and Oliveira (2009) severity-1.0
matrices for protanopia, deuteranopia and tritanopia, and CIE ΔE76 in CIELAB over the simulated
pairs. Every colour-separation number in section 3 is the output of that computation over the
literal hex values read from the source files cited.

### 1.2 Read, not run

Read in full: `NetworkGraph.tsx`, `AopChain.tsx`, `aop/AopPathway.tsx`, `aop/lanes.ts`,
`aop/pills.tsx`, `aop/EssentialityBlock.tsx`, `aop/AopRail.tsx` (rating region),
`aop/AopAssessment.tsx` (rating region), `CoverageDonuts.tsx`, `aopwikiCoverage.ts`,
`StatementCard.tsx`, `StudyRecordTable.tsx`, `BoundNarrative.tsx`, `WoeExplainer.tsx`,
`PonderMark.tsx`, `UnderConstruction.tsx`, `useHashRoute.ts`, the colour and scheme declarations and
the canvas entry of `explorer/engine.ts`, `backend/synthesis/prisma.py`, the report-rendering and
PRISMA regions of `backend/api/app.py`, the badge, table and print-CSS primitives of
`backend/synthesis/aopwiki_page.py`, the table and export regions of `backend/synthesis/aop_page.py`,
the PRISMA and table regions of `backend/synthesis/report.py`, and the docstrings and CSS heads of
`build_donuts.py`, `ponder_mark.py`, `build_mock.py`, `build_mock_aop.py`,
`ponder_gap_donuts.html`, `ponder_mark_interactive.html`, `ponder_landing_mock.html`,
`ponder_landing_mock_aop.html`.

Not assessed at this depth, and stated as such: the 1,517-line drawing loop of `explorer/engine.ts`
beyond its colour tables, scheme definitions and canvas entry point; the two 115 KB landing mocks
beyond their stylesheet heads and generators; `aopwiki_assets/application.css` (18.5 KB) beyond the
badge rules; the rendered appearance of any surface in a browser. There is no browser or headless
renderer in this sandbox, so **no finding in this report rests on a screenshot**. Every colour
finding is derived from the source literal and the colorimetric computation over it; every layout
finding is derived from the geometry in the source. Where a claim would have needed a rendered
pixel, it is marked as not assessed.

---

## 2. Inventory of visual surfaces

Twenty-seven surfaces. "Live" means reachable in the running application or emitted by an endpoint;
"orphaned" means the module exists and typechecks but no import site reaches it.

| # | Surface | Locator | What it encodes | Data field | Visual channel | Rendered by | State |
|---|---|---|---|---|---|---|---|
| 1 | KER graph | `NetworkGraph.tsx:34-181`, mounted `aop/AopWorkspace.tsx:183` | one relationship, its roll-up verdict, staleness, adjacency | `edges[].woe`, `.ratings_stale`, `.adjacency` from `app.py:2683` | edge colour, edge width, dash pattern, arrowhead, text label | `@xyflow/react` 12 | live |
| 2 | PNG of the KER graph | `NetworkGraph.tsx:112-135` | the graph as pixels | DOM | raster, `pixelRatio: 3`, transparent ground | `html-to-image` 1.11 | live |
| 3 | Stratified pathway (lanes) | `aop/AopPathway.tsx:56-320`, geometry `aop/lanes.ts:206-299` | biological level per key event, level span per relationship, level provenance | `key_events[].level`, `.level_origin`; `ker_links[].level_span`, `.crosses_levels`, `.adjacency` | lane position, card left border by role, edge colour and width and dash by level crossing, label plate | hand-written SVG over measured HTML cards | live |
| 4 | Relationship table under the lanes | `aop/AopPathway.tsx:265-300`, `KerRow` at `:571-700` | status, three Handbook ratings, level span, indirect caveat | same record | table rows, pills, prefixed axis letters BP / ES / QU | HTML table | live |
| 5 | Rail rating strip | `aop/AopRail.tsx:136-149` | status and three ratings per relationship | `ker_links[].ratings` | three pills in a row, **no visible axis label** | HTML | live |
| 6 | AOP assessment chip strip | `aop/AopAssessment.tsx:146-167` | status, biological plausibility, empirical support | `ker_links[].ratings` | pills, **quantitative understanding omitted** | HTML | live |
| 7 | AOP topic headers | `aop/AopAssessment.tsx:190-215` | topic kind, Handbook section, whether rated | `aop_topic_results[]` | `KindTag` outline chip, conditional pill, alert band when a non-rated topic carries a rating | HTML | live |
| 8 | Essentiality block | `aop/EssentialityBlock.tsx:40-100` | one AOP-level confidence, per-key-event manipulation evidence | `essentiality.confidence`, `.evidence[]` | one pill, table with **no rating column**, amber cell for `has_no_data` | HTML | live |
| 9 | Confidence pill | `aop/pills.tsx:16-36` | rating level | any `Confidence` | background, foreground, border, and the word | HTML | live |
| 10 | Status pill | `aop/pills.tsx:50-100` | run status, five states plus `unknown` | `KerLinkStatus` | colour plus a distinct word per state | HTML | live |
| 11 | Level-provenance mark | `aop/pills.tsx:103-140` | AOP-Wiki lookup, model inference, reader placement | `level_origin` | glyph ◆ / ~ / ✎, colour, word | HTML | live |
| 12 | Entity-origin mark | `aop/pills.tsx:170-200` | whether the entity exists on AOP-Wiki | `origin` | glyph, colour, word | HTML | live |
| 13 | Bound-narrative markers | `BoundNarrative.tsx:38-56`, `:69-99`, `:200-230` | review state of the statements behind a citation, and their count | `cards[].status` | superscript pill colour plus numeral; `∅` for a claim with no statement; `?` for an unresolved citation | HTML | live |
| 14 | Statement card | `StatementCard.tsx:25-29`, `:44-48` | validation status, direction, study type, bank reuse, corroboration | `status`, `supports`, `origin`, `corroboration_count` | whole-card background, `opacity 0.6` when rejected, chips | HTML | live |
| 15 | Study record table | `StudyRecordTable.tsx:25-41`, `:120-200` | applicability-domain scope, per-arm concordance | `domain_scope`, `up_*` / `dn_*` | chip colour plus word, coloured text, dotted-underline help | HTML table | live |
| 16 | Weight-of-evidence matrix card | `WoeExplainer.tsx:85-250` | the BP × ES convenience matrix and the cell this run landed on | `/api/woe/rollup-modes` from `verdict_engine._WOE_MATRIX` | cell background, 2 px border on the current cell, "this KER" caption | HTML table | live |
| 17 | Job progress ladder | `JobProgress.tsx:277-291` | run phase | SSE events | segmented bar, colour by step state | HTML | live |
| 18 | AOP-Wiki Explorer canvas | `explorer/engine.ts:67` (canvas), colour tables `:50-92`, schemes `:179-213` | ten or more different variables, all through one three-hue triad | `public/aopwiki_graph_data.json`, 2.0 MB of pre-solved coordinates | node fill, edge colour, legend swatches, bar fills | plain DOM and a 2-D `<canvas>` | live at `#/explorer` |
| 19 | Explorer legend and filters | `engine.ts:374-404` | the active colour-by scheme | scheme tables | swatch plus label, eye toggles | DOM | live |
| 20 | Coverage donuts | `CoverageDonuts.tsx:76-160`, data `aopwikiCoverage.ts` | share of AOP-Wiki carrying an assessment | generated counts, 2026-10-01 release | arc angle, fill, 45° hatch for the fourth class, permanent leader-line labels, centre figure | hand-written SVG | **orphaned** |
| 21 | Landing AOP chain | `AopChain.tsx:69-200` | an illustrative pathway with illustrative grades | hard-coded constants at `:33-51` | node border, rail thickness, pill colour | HTML | **orphaned** |
| 22 | Landing three-colour rule | `LandingPage.tsx:168-173` | nothing | none | three coloured spans | HTML | live |
| 23 | Ponder mark | `PonderMark.tsx:26-107` | brand | none | SVG path, Web Animations, `prefers-reduced-motion` honoured | SVG | live at `LandingPage.tsx:150` |
| 24 | Favicon sets | `frontend/public/favicon*.{svg,png}` and `public/legacy-favicon/` | brand | none | SVG and raster at 16 / 32 / 180 / 512 | static | live, two sets on disk |
| 25 | KER HTML report | `app.py:2403-2660`, PRISMA cards at `:2487-2490`, pills at `:2071-2085` | PRISMA inclusion counts, the three considerations, the roll-up, topics, references | record fields | five count cards, pills, dark narrative panel, tables | f-string HTML, `window.print()` at `:2452` | live, `GET /evaluation/{id}/report.html` |
| 26 | KER Markdown report | `report.py:360-700`, PRISMA at `:510-540` | the same content as tables | record fields | Markdown tables, per-phase exclusion list | text | live |
| 27 | AOP-Wiki-styled pages (KER and AOP) and the zip bundle | `aopwiki_page.py:35-38`, `:91-96`, `:105-110`; `aop_page.py:436-470`, `:534-566`, `:673-712` | AOP-Wiki look-alike tables and badges | records | Bootstrap 4 badges, tables, A4 print block | bundled `bootstrap.min.css` 160 KB and `application.css` 18.5 KB | live, `GET /aop/{id}/page`, `/aopwiki.zip` |

Repository-root artefacts outside the application: `build_donuts.py` (369 lines, the donut
generator, reads `ker_assessment_census.csv`, `ker_topic_completeness_per_ker.csv` and
`aop_full_assessment.csv` from the working directory, all three present),
`ponder_gap_donuts.html` (168 lines, the standalone donut page), `ponder_mark.py` and
`ponder_mark_interactive.html` (the mark and its demonstration page), `build_mock.py` and
`build_mock_aop.py` with their two rendered mocks `ponder_landing_mock.html` (461 lines) and
`ponder_landing_mock_aop.html` (454 lines).

### 2.1 The single most important structural fact in this inventory

**There is no view anywhere in the product that shows the shape of a pathway and the strength of
its evidence at the same time.** The lane diagram (surface 3) encodes biological level and level
crossing, and no rating at all. The ratings appear only in the table beneath it (surface 4), in the
rail (5), in the chip strip (6) and in the per-relationship reports. The KER graph (1) does encode a
rating, but the endpoint that feeds it returns exactly two nodes and one edge
(`app.py:2683-2704`: `G.add_node(upstream)`, `G.add_node(downstream)`, one `G.add_edge`), so it is
not a network view of an AOP at all. That absence is precisely what P-06 names, and it is the
gap the rest of this report is organised around.

---

## 3. Findings

Severity is assigned on one axis: **could this cause a reader to overstate the strength of the
evidence.** P0 means a reader acting on the surface as rendered would reach a stronger conclusion
than the data supports. P1 means the surface degrades to that state in a common condition (print,
colour-vision deficiency, export). P2 and P3 are correctness or legibility defects that do not by
themselves inflate a reading.

### 3.1 Ranked by risk of overstating evidence strength

| Rank | Item | Finding | Locator | Severity |
|---|---|---|---|---|
| 1 | VZ-01 | The AOP assessment chip strip omits quantitative understanding | `aop/AopAssessment.tsx:160-161` | **P0** |
| 2 | VZ-02 | The AOP page relationship table publishes the non-Handbook roll-up and none of the three Handbook calls | `aop_page.py:451`, `:455`, `:748-754` | **P0** |
| 3 | VZ-13 | The explorer paints ten variables, rating among them, with one three-hue triad, and labels AOP-Wiki's own ratings "Weight of evidence" with no statement of whose rating it is | `engine.ts:50-92`, `:182-205` | **P0** |
| 4 | VZ-04 | No weight-of-evidence palette in the product separates High from Low under deuteranopia | five palettes, section 3.3 | **P1** |
| 5 | VZ-05 | Greyscale lightness is non-monotone in every palette; in the AOP-Wiki-styled export Low and Not Specified are 1 % of luminance apart | `aopwiki_page.py:35-38` with bundled Bootstrap 4 | **P1** |
| 6 | VZ-06 | The KER graph width ramp places "Not Specified" below "Low", so unassessed reads as weaker than weak | `NetworkGraph.tsx:74-76` | **P1** |
| 7 | VZ-07 | The KER graph uses one grey for both "Not Specified" and "stale", and a stale indirect edge loses its indirect dash | `NetworkGraph.tsx:80-82` | **P1** |
| 8 | VZ-08 | The PNG export of the KER graph drops the legend | `NetworkGraph.tsx:116-135` with `:153-166` | **P1** |
| 9 | VZ-09 | PRISMA is not rendered as a flow in either report, and the HTML report omits the exclusion arm entirely | `app.py:2487-2490`; `report.py:510-540` | **P1** |
| 10 | VZ-10 | The rail shows three identically shaped rating pills with no visible axis key | `aop/AopRail.tsx:140-142` | **P2** |
| 11 | VZ-11 | The public landing page spends the rating triad decoratively | `LandingPage.tsx:168-173` | **P2** |
| 12 | VZ-12 | Two orphaned visual components, including the only honest part-to-whole graphic in the codebase | `CoverageDonuts.tsx`, `AopChain.tsx` | **P2** |
| 13 | VZ-16 | No exported graphic carries a caption, a legend or a provenance stamp | surfaces 2, 25, 27 | **P2** |
| 14 | VZ-14 | The explorer canvas has no text alternative | `engine.ts:67` | **P2** |
| 15 | VZ-17 | Two competing landing palettes are both in the tree with no recorded decision | `build_mock.py` against `build_mock_aop.py` | **P3** |
| n/a | VZ-03 | No view relates pathway position to evidence strength (the P-06 gap; a missing surface, not a misleading one) | section 2.1 | **P1** |
| n/a | VZ-15 | The visual layer's own test cover does not run as checked in | `frontend/package.json:6-25`; no `vitest.config.ts`; missing shape fixture | **P0** (verification) |

### 3.2 Group A: surfaces that under-report the evidence

**VZ-01 (P0). The AOP overall-assessment screen shows two of the three Handbook considerations.**
`aop/AopAssessment.tsx:160-161` renders a `ConfidencePill` for `biological_plausibility` and one
for `empirical_support`. There is no third pill. `quantitative_understanding` is present on the
same `l.ratings` object and is rendered three lines apart in the rail
(`aop/AopRail.tsx:142`) and in the relationship table (`aop/AopPathway.tsx:660`), so this is an
omission in one component and not a data gap. The consequence is direct: a relationship rated
High / High / Low presents on the AOP screen as two High pills, and the weakest of the three
Handbook considerations is invisible on the screen whose heading is "AOP overall assessment". The
same strip is the reader's entry point into each relationship, so the omission is read before the
detail that would correct it.

**VZ-02 (P0). The AOP page publishes the roll-up and suppresses the Handbook calls.**
`aop_page.py:455` declares the relationship table columns as `["KER", "Relationship", "Source",
"Adjacency", "Crosses levels", "KER confidence summary", "Assessment status"]`, and `:451` fills the
rating cell from `link.ratings.get('ker_confidence_summary')`. The Markdown rendition at `:748-754`
is the same seven columns. Biological plausibility, empirical support and quantitative
understanding do not appear in the AOP-level export in any form. `ker_confidence_summary` is the
BP × empirical convenience indicator that `WoeExplainer.tsx:7-11` and `app.py:2500` both describe as
a Ponder addition the Handbook does not define, and that `aop/AopAssessment.tsx:203-215` raises an
alert over when it appears on a topic the registry marks unrated. The AOP page therefore exports,
as the single rating of each relationship, the one value the product elsewhere declines to treat as
a Handbook result, and omits the three values the Handbook does define. The honesty note at
`aop_page.py:462-468` is good and should be kept: it states in words that "Not Specified" here means
not assessed. It does not address the column choice.

The reconciliation worth recording: there is a defensible reason for the current column, namely
that the AOP-Wiki schema requires one value on `relationship/evidence` (`aop_page.py:224`), so the
export must carry one. That argument applies to the **XML**. It does not apply to the human-readable
HTML and Markdown page beside it, which has no schema constraint and can carry four columns.

**VZ-13 (P0). The explorer's one triad carries ten meanings, and its rating is not Ponder's.**
`engine.ts:50-92` declares eleven colour tables. Ten of the selectable colour-by schemes at
`engine.ts:179-213` resolve into the same three hues, `#8cba6e` green, `#f0cf6a` yellow and
`#eebcaa` salmon:

| Scheme | Locator | Variable | Ordered? |
|---|---|---|---|
| `role` | `:182`, `:50` | MIE / KE / AO classification | **no** |
| `lo`, `kl` | `:185`, `:196`, `:53` | biological level | yes, a different ladder |
| `role` (KER mode) | `:192`, `:52` | AOP-Wiki weight of evidence | yes |
| `q` | `:194`, `:52` | AOP-Wiki quantitative understanding | yes, **same ramp as the line above** |
| `dir` | `:198`, `:58` | direction across levels | **no** |
| `j` | `:199`, `:59` | adjacency | **no** |
| `role` (AOP mode) | `:205`, `:57` | OECD development status | yes |
| `es` | `:188`, `:54-56` | how the endpoint was assigned, and agreement across AOPs | **no** |
| `nf` | `:190`, `:60` | field completeness | yes |
| literature | `:92` | full / partly / none | yes |

Three consequences follow. First, green reads as "good, more, first" and salmon as "bad, less,
last" whatever the variable is, so an **adverse outcome** node is painted in the hue that, one
dropdown position away, means **Low confidence**. Second, weight of evidence and quantitative
understanding are the same four colours in the same order, so the only thing distinguishing them on
screen is the state of a control. Third, and most consequential: `engine.ts:192` labels the scheme
plainly "Weight of evidence" and reads `k.w` from the pinned AOP-Wiki snapshot. That is **AOP-Wiki's
own rating, not Ponder's**, and the methodology note in the KER report states that AOP-Wiki was used
as a structural source only and its causality ratings were not consulted (`app.py:2548-2556`). The
explorer presents those same unconsulted ratings in the identical colour language the assessment
side uses for Ponder's results, with nothing on the canvas or in the legend saying whose judgement
is being painted. A reader who moves between the explorer and an assessment carries one colour
language across two different authorities.

### 3.3 Group B: colour as the sole carrier of an ordinal scale

**VZ-04 (P1). No palette in the product separates High from Low for a deuteranope.** Eight
declaration sites define a High / Moderate / Low / Not Specified colour mapping, resolving to five
visually distinct palettes:

| # | Palette | Locator |
|---|---|---|
| 1 | KER graph edge strokes | `NetworkGraph.tsx:16-21` |
| 2 | KER graph edge widths (not a colour map, listed for completeness) | `NetworkGraph.tsx:74-76` |
| 3 | Landing chain pills | `AopChain.tsx:53-57` |
| 4 | Application confidence pills | `aop/pills.tsx:16-21` |
| 5 | Matrix card cells | `WoeExplainer.tsx:41-46` |
| 6 | Explorer fills | `engine.ts:52` |
| 7 | HTML report pills, declared twice with identical literals | `app.py:2072-2074` and `:2081-2083` |
| 8 | AOP-Wiki-styled badges, via bundled Bootstrap 4 | `aopwiki_page.py:35-38` |

Across the whole frontend and backend, 111 distinct hex colours appear in 1,866 occurrences in
`.ts`, `.tsx` and `.py` sources. Palettes 3, 4 and 5 are near-duplicates that differ by a few units
and should be one: Moderate foreground is `#7d5200` in `AopChain.tsx:55` and `WoeExplainer.tsx:45`
but `#7d6212` in `pills.tsx:18`; Moderate background is `#f8eabe` in the first two and `#fbeec2` in
the third; High background is `#d9e8cf` and `#dcebd1`; Low background `#f3d0c3` and `#f7d7cb`; "Not
Specified" background is `#d9dbde` in `WoeExplainer.tsx:42` and `#f0f1ee` in `pills.tsx:20`. None of
these differences encodes anything.

ΔE76 between the High and the Low swatch, simulated at full severity:

| Palette | normal vision | deuteranopia | protanopia |
|---|---|---|---|
| Application pills (`pills.tsx`) | 19.1 | **2.2** | 6.1 |
| Chain and matrix pills | 20.1 | **3.9** | 6.5 |
| HTML report pills | 24.4 | **3.1** | 9.0 |
| KER graph strokes | 64.2 | **5.4** | 15.3 |
| Bootstrap badges (AOP page and KER page export) | 119.2 | **4.4** | 39.6 |

A ΔE76 of about 2.3 is the just-noticeable-difference threshold. Four of the five palettes are at or
below 4.4 for the High / Low pair under deuteranopia, which affects roughly 6 % of men of northern
European descent. The pair that matters most for an evidence product is the pair that collapses
first in every one of them.

The mitigation that is already in place and should be preserved: **every one of these surfaces also
prints the word.** The pill contains "High" or "Low" as text (`pills.tsx:33`), the badge contains it
(`aopwiki_page.py:109`), the graph edge label contains it (`NetworkGraph.tsx:85`). So no current
surface is colour-only, and the practical severity is "the colour adds nothing for a
colour-blind reader and misleads nobody", not "a reader is deceived". That is also exactly
why a heatmap cannot be built on these palettes: a heatmap cell is too small to carry a word, and
the moment the word is dropped the encoding becomes colour-only and the table above becomes the
actual failure mode.

Contrast is not a defect: every foreground-on-background pair in the application pills measures
4.99 to 7.09 against the WCAG AA 4.5 floor, and the HTML report pills 4.57 to 6.80. One exception:
Bootstrap's `badge-success` specifies `#fff` on `#28a745`, which is **3.13:1** and fails AA for
small text; `badge-warning` specifies `#212529` on `#ffc107` at 9.46:1 and passes. So in the
AOP-Wiki-styled export the High badge is the least legible of the four, which inverts the emphasis.

**VZ-05 (P1). Greyscale ordering is non-monotone in every palette.** An ordinal scale printed in
monochrome must have monotone lightness or it is not a scale. Measured sRGB relative luminance:

| Palette | High | Moderate | Low | Not Specified | Monotone? |
|---|---|---|---|---|---|
| Application pills | 0.792 | 0.856 | 0.727 | 0.876 | **no**: Moderate lighter than High; Not Specified lightest of all |
| Chain and matrix pills | 0.770 | 0.825 | 0.681 | 0.707 | **no** |
| HTML report pills | 0.906 | 0.928 | 0.810 | 0.802 | **no**; Low and Not Specified 0.008 apart |
| KER graph strokes | 0.094 | 0.104 | 0.084 | 0.348 | **no**; all three ratings within 0.02, the unrated edge is the only visually distinct one |
| Bootstrap badges | 0.285 | 0.594 | 0.182 | 0.174 | **no**; Low and Not Specified 0.008 apart |

Two readings follow. In a monochrome print of the HTML report or the AOP-Wiki-styled page, **"Low"
and "Not Specified" are the same shade.** That is the central failure the audit brief names: a
relationship with no evidence found looks identical to one assessed and found weak. In a monochrome
print of the KER graph, all three rating colours are the same dark line and the only distinguishable
edge is the one carrying no rating, which reads as the exception when it is the absence.

Again the word saves the current surfaces and will not save a heatmap.

### 3.4 Group C: missing, zero and low

This is the group the product gets most nearly right in prose and least right in encoding.

What is right, and should be protected by the acceptance tests of any redesign:

- `aop_page.py:462-468` states in the export that "Not Specified" means not assessed and not
  assessed-and-found-weak, and names the relationships it applies to.
- `aop/pills.tsx:50-83` gives `pending`, `running`, `done`, `failed`, `cancelled` and `unknown` six
  distinct words, and the comment explains why `cancelled` is neither `failed` nor `pending`.
  `unknown` prints the unrecognised word the backend sent instead of guessing.
- `aop/EssentialityBlock.tsx:100-124` renders a key event with no manipulation evidence as an amber
  row saying its essentiality is unestablished, and the component's docstring explains why no
  per-key-event rating column exists.
- `BoundNarrative.tsx:200-215` gives a claim resting on no statement its own `∅` glyph with a dashed
  border, distinct from the `?` of an unresolved citation at `:168-180` and from the counted marker.
  Three different kinds of absence, three different marks.
- `aop/lanes.ts:95-105` refuses to render a stored `level_span` of 0 beside a missing level, because
  a stored zero and "never computed" are indistinguishable and rendering it would assert "within one
  level", a claim nobody made.
- `aop/pills.tsx:205-220` renders the statement "no AOP-Wiki page" instead of a dead anchor.
- `UnderConstruction.tsx` is the only permitted empty state and is forbidden from synthesising a
  value.

What is wrong:

**VZ-06 (P1). The KER graph width ramp treats "not assessed" as a fourth, weaker level.**
`NetworkGraph.tsx:74-76` sets `{High: 6, Moderate: 4, Low: 2.5, 'Not Specified': 1.5}`. Width is the
right channel for an ordinal scale and the ramp over the three ratings is correct. Putting the
absence of a rating at 1.5, below Low at 2.5, places it on the same ramp and reads as "even weaker
than Low". The absence of a rating is not a point on the rating scale.

**VZ-07 (P1). One grey carries two unrelated meanings, and one dash pattern erases another.**
`NetworkGraph.tsx:80` resolves the edge colour as `stale ? '#9aa0a6' : (WOE_COLORS[e.woe] ||
'#9aa0a6')`, and `WOE_COLORS['Not Specified']` is itself `#9aa0a6` (`:20`). So a never-assessed
relationship and an assessed-but-stale one are drawn in the identical grey; only the label text
("Not Specified" against "High ⚠ stale") separates them. Separately, `:82` computes
`dash = stale ? '4 4' : (adjacency === 'non-adjacent' ? '6 3' : undefined)`, so **a stale indirect
relationship loses its indirect dash entirely** and is drawn exactly like a stale adjacent one. The
legend at `:165` documents only "Dashed = non-adjacent" and does not mention the stale dash, so a
reader who sees a dashed edge is told to read it as non-adjacent when it may be stale.

**VZ-08 (P1). The legend does not survive the export.** `NetworkGraph.tsx:116-117` targets
`containerRef.current.querySelector('.react-flow__renderer')`. The legend at `:153-166` is a sibling
of `<ReactFlow>` inside the same container, so it is not a descendant of the renderer and is
excluded by construction. The `filter` at `:121-126` explicitly removes the zoom controls and the
attribution; the legend was never in scope to be filtered. The exported PNG therefore carries edge
colours, widths and dash patterns with **nothing on the image explaining any of them**, and the
legend was already under-documenting three of the five channels before it was dropped. The ground is
set to `transparent` at `:119`, so the dark nodes (`#2b3136` fill, white text, `:60-62`) become
invisible if the image is placed on a dark background, and the `Background` dot grid at `:149` is
inside the renderer and is exported.

### 3.5 Group D: the PRISMA flow is not a flow

**VZ-09 (P1).** `backend/synthesis/prisma.py` is a well-built single source of truth: it computes
six inclusion counts into `record.prisma_counts` and four exclusion counts into
`record.prisma_excluded`, each with a reason string in `record.prisma_exclusion_reasons`
(`prisma.py:23-57`). Both renderings fall short of it, in different ways.

The **Markdown report** (`report.py:510-540`) prints an eight-row `| Phase | Count |` table and then
a bulleted "Per-phase exclusions" list with the reasons. The content is complete and honest. It is a
table, not a flow: a reader cannot see which exclusion belongs to which transition without matching
the key names by eye, and the key names are the raw dict keys (`by_date_oa_filter`,
`not_screened_for_fulltext`) and not phrases.

The **HTML report** (`app.py:2487-2490`), which is the one with the "Save as PDF" button and
therefore the one that reaches a reviewer, renders five independent count cards in a
`repeat(auto-fit, minmax(140px, 1fr))` grid: records identified, after OA and date filter, full
texts fetched, grounded statements, sources cited. There are no arrows, no stages, and **no
exclusion arm at all**. Grepping `app.py` for `prisma_excluded` and `prisma_exclusion_reasons`
returns only the methodology prose page (`:1741`, `:1755`) and the write sites (`:3480`, `:3507`,
`:3613`); neither dict is ever rendered into the report HTML. A reviewer reading the PDF sees, say,
1,240 and 12 as two large numbers side by side, with no account of where the other 1,228 went. That
is the opposite of what a PRISMA diagram exists to do, and the counts needed to draw it correctly
are already computed and stored.

The report also calls the section "PRISMA / literature counts" in a comment at `:2487` and does not
label it on screen at all, so the five cards are unheaded figures.

### 3.6 Group E: legibility of the live surfaces

**VZ-10 (P2). Three unlabelled pills in the rail.** `aop/AopRail.tsx:140-142` places the biological
plausibility, empirical support and quantitative understanding pills in a row with the axis name
only in the `title` attribute. The relationship table does this correctly at
`aop/AopPathway.tsx:655-661`, where each pill is prefixed with a visible `BP`, `ES` or `QU`. In the
rail a reader sees three coloured chips reading, for example, "High Moderate Low" and cannot tell
which consideration is which without hovering, and a touch user cannot hover at all. The same
applies to `aop/AopAssessment.tsx:160-161`, compounded there by VZ-01.

**VZ-11 (P2). The rating triad is spent decoratively on the public page.**
`LandingPage.tsx:168-173` draws three spans filled `#8cba6e`, `#f0cf6a` and `#eebcaa`, and the
file's own docstring at `:5` calls it "the green/yellow/red rule". A further `#f0cf6a` left border
appears at `:306`. These are the identical three hues the explorer uses for High, Moderate and Low
(`engine.ts:52`) and the coverage donuts use for fully assessed, partly written and nothing written
(`aopwikiCoverage.ts:29-60`). A visitor meets the triad on the front page carrying no meaning, then
meets it again carrying two different meanings, before meeting any actual rating.

**VZ-12 (P2). Two orphaned visual components.** An exhaustive import search over
`frontend/src/**/*.ts{,x}` excluding `__tests__` returns **zero import sites** for
`CoverageDonuts.tsx` and zero for `AopChain.tsx`. The only consumer of `CoverageDonuts` is
`frontend/landing-archive/LandingPage.full.tsx`, which `landing-archive/README.md` states is held
outside `src/` on purpose and is neither typechecked nor bundled. `aopwikiCoverage.ts` is therefore
also reachable only from the archive. Both components are nonetheless inside `tsconfig.json`'s
`include: ["src"]`, so they are compiled on every typecheck and, as unreferenced modules, tree-shaken
out of the bundle.

This is worth more than a dead-code note, because `CoverageDonuts.tsx` is the **best-built graphic in
the repository** and the only one that has solved the problems the rest of the product has not:
permanent leader-line labels with name, count and share so nothing depends on hover
(`CoverageDonuts.tsx:124-133`); a 45° hatch pattern in place of a fifth colour for the "no pathway
drawn" class (`:104-110`), which is exactly the absence-off-the-ramp convention section 8.1 specifies;
a `prefers-reduced-motion` rule (`:47`); `role="list"` and `role="listitem"` with per-segment
`aria-label` carrying the figures (`:99`, `:114`); a generated data module whose header forbids hand
editing (`aopwikiCoverage.ts:1-3`); and arithmetic that checks out, 54 + 169 + 262 + 114 = 599 and
392 + 381 + 1608 = 2381, with percentages summing to 100.000 in both charts. Its chart titles are
descriptive statements of what the panel shows, "Adverse outcome pathways" and "Key event
relationships", which matches the owner's standing rule.

Two caveats against it. A donut is a weak encoding of proportion and four arcs at 9.0 %, 28.2 %,
43.7 % and 19.0 % are hard to compare by arc length; the permanent labels carry the comparison and
the arcs are decoration over them, which is an acceptable but inefficient arrangement. And two of
the hover cards state conclusions where they should state content: the "No KER assessed" card calls
that class "the largest group, and the one a regulator cannot yet act on", and the "All KERs assessed" card
asserts "Two-thirds of these are OECD-endorsed" with no locator to a count. The first claim is
arithmetically true against the four figures; the second is uncheckable from the module.

**VZ-16 (P2). No exported graphic carries a caption, a legend or a provenance stamp.** The PNG
(surface 2) carries its evaluation id only in the download filename,
`KER-graph-${evalId.slice(0,8)}.png` (`NetworkGraph.tsx:130`). The five PRISMA cards carry no
heading. No figure in any report is numbered or captioned. The KER zip is served with a hard-coded
`filename="sample.zip"` (`app.py:1297`), so two exports of different relationships arrive under the
same name. The reports themselves do carry provenance well in their page chrome, version, snapshot
release and generation timestamp at `app.py:2461-2465`, and the AOP page carries a provenance note
(`aop_page.py:136-146`); the defect is that a graphic lifted out of a report, which is what happens
to figures, carries none of it.

**VZ-14 (P2). The explorer canvas has no text alternative.** `engine.ts:67` obtains a 2-D context
on `#cv` and draws the entire graph into it. A canvas is opaque to assistive technology and the file
carries 11 `aria-` attributes across 1,517 lines, on the brand mark, the eye toggles and two
`<svg role="img">` minimaps (`:1094`, `:1147`), not on the graph. The legend and filter list at
`:374-404` are real DOM with `aria-pressed`, so the controls are reachable and the picture is not.
Contrast this with the lane diagram, which does it correctly: the SVG is `aria-hidden` at
`AopPathway.tsx:194` and the component's comment at `:258-262` states that the diagram cannot be
tabbed and that the table below is the same information in operable form. That is the right pattern
and the explorer does not follow it.

**VZ-17 (P3). Two landing palettes, both in the tree.** `build_mock.py` generates a slate and blue
skin (`--ink:#0f172a`, `--primary:#0b5fa5`) and `build_mock_aop.py` generates a warm-grey skin (`--ink:#1f2328`, `--primary:#3f464c`) whose
docstring says the trio is spent only where it carries meaning. The second is the palette the
shipped application uses. Both mocks and both generators are dated 30 October and no record in the
repository says which was chosen. The shipped `LandingPage.tsx:168-173` contradicts the second
mock's own stated rule by spending the trio decoratively.

Minor, recorded for completeness: `frontend/public/` carries two favicon sets, the current link mark
and a `legacy-favicon/` letterform `P`, both complete at 16, 32, 180 and 512 px.
`frontend/index.html:6-9` references only the current set, so the legacy set is unreferenced bytes.
At 16 px the mark's bridge stroke disappears and the glyph reads as two dots; whether that is
acceptable was not assessed, since it needs a rendered comparison.

### 3.7 Group F: verification infrastructure for the visual layer

**VZ-15 (P0 for verification, not for a reader).** The visual layer's own test cover does not run as
checked in, and the build script fails.

- `frontend/package.json` declares no `test` script and lists neither `vitest`, `@testing-library/react`,
  `@testing-library/user-event` nor `jsdom` in `devDependencies` (`package.json:6-25`).
- There is no `frontend/vitest.config.ts`, and `vite.config.ts` carries no `test` block, so
  `src/test/setup.ts` is referenced by nothing. A repository-wide grep for `setupFiles` and
  `test/setup` outside `node_modules` returns the file itself only.
- `src/fixtures/shape/aop_evaluation_record.json` does not exist. `src/fixtures/` contains
  `index.ts` and `recorded/.gitkeep`; there is no `shape/` directory. Five test files import that
  path: `aop/__tests__/laneLayout.test.ts:15`,
  `components/aop/__tests__/AopPathway.test.tsx:24`, `AopPathway.links.test.tsx:25`,
  `AopStatus.test.tsx:32` and `AopAssessment.test.tsx:29`.
- Consequently `tsc --noEmit` exits **2** with 27 errors, all of them missing-module errors in the
  test files and `setup.ts`, and **zero** in application source. Because `"build": "tsc && vite build"`
  (`package.json:9`), `npm run build` fails before Vite is reached. Vite itself is sound: run
  directly against the same sources it exits 0 and emits a bundle.
- With a runner and a config supplied, 5 of 10 test files pass (41 tests) and 5 fail to collect on
  the missing fixture. The five that cannot run are precisely the AOP-visual ones, including
  `laneLayout.test.ts`, which is the regression test for the lane-legibility defect the owner
  reported on AOP 17, and `AopAssessment.test.tsx:62`, which asserts that the per-key-event
  essentiality table renders no rating column, the single most important visual invariant in the
  product.

So every visual invariant the project has written down is currently unenforced.

---

## 4. Status calls on existing roadmap items in scope

| Item | Roadmap status | My call | Basis |
|---|---|---|---|
| **P-06** AOP-level KER WoE heatmap | 🔲 open, P2, S | **🔲 open, but its stated blocker no longer holds. Re-rate P1 and unblock.** | Case-insensitive grep for `heatmap` over `frontend/src` and `backend/` still returns **0**, so "open" is right. The status line's two reasons are both stale: `useHashRoute.ts:12` now defines `Route` as `'landing' \| 'ker' \| 'explorer' \| 'aop'`, and the AOP workspace exists; and the three per-relationship Handbook ratings the heatmap needs are already on the wire and already rendered as a table at `aop/AopPathway.tsx:655-661`. The dependency on A-02's Annex 1 tables is a dependency for the *authoritative tabular artefact*, not for the matrix. Effort S is also wrong once the encoding system in section 5 is part of it; call it M. |
| **P-07** Biological-level stratification and evidence-type view | 🔲 open, P3, M | **🟡 partial.** The stratification half is built; the evidence-type half is unbuilt. | The status line reads "No lane or level view in frontend/src/components (no component groups KERs by biological_organization_level)". That is now false. `aop/AopPathway.tsx` is exactly a lane view, `aop/lanes.ts:40-56` groups key events by level into lanes over `BIOLOGICAL_LEVELS`, `laneLayout()` at `:206-299` sizes each lane by the relationships passing through it, and `aop/__tests__/lanes.test.ts` (15 tests, **run, passing**) covers the arithmetic. The evidence-type recommendation table the item also names does not exist, and the item's caution that it has no Handbook basis is still the right constraint. |
| **P-15** Explorer engine excluded from typechecking | 🔲 open, P1, M | **🔲 open, and its measured baseline is stale.** | `engine.ts:31-32` still carries `/* eslint-disable */` and `// @ts-nocheck`, and it is still the only such directive in the frontend. Two numbers in the item have moved: the file is **118,347 bytes**, not 91,337, and the Accept clause's baseline, "`./node_modules/.bin/tsc --noEmit` exits 0 across the rest of src", no longer holds, because tsc now exits 2. The *rest of src* still produces zero errors, so the item's intent survives; the sentence as written does not. |
| **P-16** Zero automated tests on the interface | 🟡 partial | **🔴 regressed to open for the visual layer.** | See VZ-15 and section 5 of the corrections. The 2026-12-01 status describes a runner and a config the tree does not contain. |
| **P-20** No narrow-viewport layout | 🔲 open, P2, M | **🔲 open, evidence enumeration stale by one.** | `frontend/src/app.module.css` (75 lines) still contains zero `@media` rules. The item lists four `@media` hits in `frontend/src`; there are now **five**: `LandingPage.tsx:101`, `CoverageDonuts.tsx:19` and `:47`, `PonderMark.tsx:96`, and a `prefers-reduced-motion` rule inside `EXPLORER_CSS` at `engine.ts:36`. The conclusion is unaffected. |
| **P-23** One 508 KB chunk | 🔲 open, P2, S | **🔲 open, baseline understated by 58 %.** | The item's baseline is 507,699 bytes for `index-DTlpm_oY.js`. The committed `frontend/dist/assets/` holds `index-BAwtoNVp.js` at **528,129 bytes** from a 30 October build. A build of today's source emits **803,293 bytes**. The Accept clause's "below 300 KB" target and "Baseline to beat: 507,699 bytes" both need restating against 803,293. |
| **A-02 / H-item at ROADMAP line 863** Annex 1 tables | (within its own item) | **Identifier error in the prose.** | The sentence reads "the heatmap (P-07) becomes its visualisation". The heatmap is **P-06**; P-07 is the stratification and evidence-type view. |

---

## 5. Corrections to the record

1. **ROADMAP line 449, P-16 status 2026-12-01.** States: "vitest 2.1.9 with jsdom,
   `@testing-library/react` and `user-event`, configured in `frontend/vitest.config.ts` with
   `frontend/src/test/setup.ts`, and wired into CI". The tree shows no `frontend/vitest.config.ts`,
   no `test` script, and none of those four packages in `frontend/package.json:19-25`.
   `src/test/setup.ts` exists and is referenced by nothing. The "41 tests" figure is exactly the
   number that passes once a runner is supplied, so the statement was true when written; the
   configuration and the devDependencies have since left the tree.
2. **ROADMAP line 880, P-11 status, second pass.** States "frontend 99 tests / `tsc` clean / build
   green on the merged tree". Today: `tsc --noEmit` exits 2 with 27 errors; 5 of 10 test files
   cannot be collected; `npm run build` fails at the `tsc` step. Vite alone builds clean.
3. **ROADMAP line 880, P-11 status.** Refers to "the committed 10-key-event fixture" and quotes
   measurements taken over it (113 px of clearance, a stack growing from 260 px to 747 px). That
   fixture, `frontend/src/fixtures/shape/aop_evaluation_record.json`, is **not in the tree**. The
   measurements are therefore not reproducible today, and `laneLayout.test.ts`, which asserts them,
   cannot run.
4. **P-07 status 2026-10-30.** "No lane or level view in frontend/src/components" is false:
   `aop/AopPathway.tsx` and `aop/lanes.ts`.
5. **P-06 status 2026-10-30.** "No AOP-level view exists: frontend/src/useHashRoute.ts:10 defines
   Route as 'landing' | 'ker' | 'explorer' only" is false: `useHashRoute.ts:12` defines four routes
   including `'aop'`, and `components/aop/` holds seven components. The `heatmap` grep in the same
   status line still returns 0 and remains correct.
6. **P-15 Accept clause.** "Baseline measured today: `./node_modules/.bin/tsc --noEmit` exits 0
   across the rest of src" is no longer true as written. Restate as: exits 0 over application source,
   exits 2 overall because of the test files.
7. **P-15 and P-23 evidence.** `explorer/engine.ts` is 118,347 bytes, not 91,337.
8. **P-23 baseline.** 507,699 bytes is superseded by 528,129 (committed dist) and 803,293 (today's
   source).
9. **P-20 evidence.** Five `@media` hits in `frontend/src`, not four.
10. **ROADMAP line 863.** "the heatmap (P-07)" should read "the heatmap (P-06)".
11. **P-20 evidence, parenthetical.** Describes `CoverageDonuts.tsx` as "a component with zero
    importers". Confirmed and still true, and `AopChain.tsx` has zero importers as well and is not
    mentioned.

---

## 6. What the roadmap does not cover

1. **There is no item for a visual encoding system.** Eight declaration sites, five palettes, 111
   distinct hex colours. No item owns the question of what colour means in this product, and P-06 and
   P-07 both presuppose an answer that does not exist.
2. **Colour-vision deficiency and monochrome print are not mentioned anywhere.** The accessibility
   items in scope (P-13 labels, P-14 live regions) are input and announcement items. No item asks
   whether a rating is readable without colour, and that is the one accessibility question an
   evidence product cannot defer.
3. **No item covers the "missing is not weak" rule as an encoding invariant.** The rule is honoured
   in prose in several places and in three good glyph conventions, and it is violated in the width
   ramp, in the shared grey, and in greyscale across every palette. Nothing asserts it.
4. **The PRISMA flow is not an item.** `prisma.py` computes a complete flow; neither renderer draws
   one, and the HTML report drops the exclusion arm. No item notices.
5. **The export rendition of figures is not an item.** No item covers what happens to a graphic at
   the HTML, print, PNG or zip hop: resolution, legend survival, caption, provenance stamp,
   monochrome behaviour.
6. **The explorer's authority problem is not an item.** No item records that the explorer paints
   AOP-Wiki's own weight-of-evidence ratings in the product's own rating colours without saying so.
   P-15 covers the file's typing and P-23 its size; neither covers what it claims.
7. **No item owns the dead visual components.** P-20's evidence notices `CoverageDonuts` in passing
   while making a different point. Nothing decides whether the coverage graphic returns to the
   landing page or is deleted, and nothing covers `AopChain.tsx` at all.
8. **No item covers figure captions and panel titles as a house rule.** The owner's standing rule,
   that a panel title states what the panel shows and never what it means, is nowhere in the
   roadmap, and the two donut hover cards already violate it.

---

## 7. New items

Identifiers are lane-local and are to be renumbered centrally.

---

**[VZ-01] The AOP overall-assessment screen omits quantitative understanding** · P0 · S · 🔲 open

*Problem:* `aop/AopAssessment.tsx:160-161` renders a confidence pill for biological plausibility and
one for empirical support, and none for quantitative understanding. The value is present on the same
`ker_links[].ratings` object and is rendered in the rail (`aop/AopRail.tsx:142`) and in the
relationship table (`aop/AopPathway.tsx:660`). A relationship rated High / High / Low presents on
the AOP screen as two High pills.

*Evidence:* `frontend/src/components/aop/AopAssessment.tsx:160-161`; the third value at
`frontend/src/aop/types.ts` on the `ratings` object; the correct three-pill rendering at
`frontend/src/components/aop/AopRail.tsx:140-142`.

*Change:* Render all three considerations in the chip strip, each prefixed with its visible axis
letter (`BP`, `ES`, `QU`) exactly as `AopPathway.tsx:655-661` does. Where a relationship carries no
ratings, render the three slots as "not assessed" and not as empty space.

*Accept:* `frontend/src/components/aop/__tests__/AopAssessment.test.tsx`, asserts that for a
relationship whose ratings are `{biological_plausibility: 'High', empirical_support: 'High',
quantitative_understanding: 'Low'}` the chip strip contains the text `Low` and three pills, and that
each pill is preceded by a visible axis abbreviation in the accessible name.

*Deps:* VZ-10 (the axis-label convention) · *Blocks:* none

---

**[VZ-02] The AOP page exports the non-Handbook roll-up and omits the three Handbook calls** · P0 · M · 🔲 open

*Problem:* The relationship table of the AOP page carries one rating column,
`ker_confidence_summary`, which the product elsewhere describes as a Ponder convenience the Handbook
does not define, and carries no column for biological plausibility, empirical support or
quantitative understanding. The Markdown rendition is identical. The AOP-level export therefore
publishes the one value the Handbook declines to produce and suppresses the three it defines.

*Evidence:* `backend/synthesis/aop_page.py:451` and `:455` (HTML columns), `:748-754` (Markdown
columns); the roll-up's own description at `frontend/src/components/WoeExplainer.tsx:7-11` and
`backend/api/app.py:2500`; the alert raised over a rating on a non-rated topic at
`frontend/src/components/aop/AopAssessment.tsx:203-215`.

*Change:* Replace the single rating column with four: `Biological plausibility`, `Empirical
support`, `Quantitative understanding`, and the roll-up retained in a fifth column explicitly headed
`KER confidence summary (Ponder, outside the Handbook)`. Keep the XML as it is: the schema
constraint at `aop_page.py:224` is real and applies to `relationship/evidence` only. Keep the
"Not Specified means not assessed" note at `:462-468` unchanged.

*Accept:* `tests/unit/test_aop_page.py`, asserts that the rendered HTML relationship table contains
the four column headers and that the roll-up header contains the substring `outside the Handbook`;
and that for a record whose three ratings are High, High and Low the table row contains all three
words. A second assertion fixes the XML: `build_aop_xml` still writes exactly one `evidence` element
per relationship.

*Deps:* none · *Blocks:* VZ-03 (the heatmap reads the same four values)

---

**[VZ-03] Build the P-06 heatmap on the encoding system of VZ-05** · P1 · M · 🔲 open

*Problem:* P-06 has no acceptance criterion and was deferred behind A-02 on the stated grounds that
no AOP-level view exists and there is nothing to render. Both grounds have lapsed. There is still no
view in the product that relates pathway position to evidence strength.

*Evidence:* `heatmap` returns 0 matches over `frontend/src` and `backend/`;
`frontend/src/useHashRoute.ts:12` defines the `aop` route; the three per-relationship ratings are
already rendered as a table at `frontend/src/components/aop/AopPathway.tsx:655-661`.

*Change:* The design in section 8.3 of this report. Rows are relationships in pathway order,
columns are exactly the three Handbook considerations, a per-endpoint essentiality strip sits on the
row axis, the non-Handbook roll-up is deliberately excluded, and absence states are off the
lightness ramp.

*Accept:* `frontend/src/components/aop/__tests__/WoeHeatmap.test.tsx`, asserts that (a) the matrix
renders exactly three rating columns and no cell derived from `ker_confidence_summary`; (b) a
relationship with `status: 'pending'` renders all three cells with
`data-state="not-assessed"` and none with a rating state; (c) a relationship with
`adjacency: 'non-adjacent'` renders `data-state="not-rated-by-policy"` and carries the caveat text;
(d) row order equals `record.ker_links` order and no control re-sorts by rating; (e) every cell
carries an accessible name containing both the consideration name and the state word.

*Deps:* VZ-02, VZ-05 · *Blocks:* none

---

**[VZ-04] No single place defines what a colour means** · P1 · M · 🔲 open

*Problem:* Eight sites declare a High / Moderate / Low / Not Specified mapping, resolving to five
visually distinct palettes, three of which are near-duplicates differing by a few units with no
encoded meaning. 111 distinct hex colours appear across the frontend and backend sources. There is
no token module and no test that two surfaces showing the same rating show the same thing.

*Evidence:* `frontend/src/components/NetworkGraph.tsx:16-21`; `AopChain.tsx:53-57`;
`aop/pills.tsx:16-21`; `WoeExplainer.tsx:41-46`; `explorer/engine.ts:52`;
`backend/api/app.py:2072-2074` and `:2081-2083`; `backend/synthesis/aopwiki_page.py:35-38` with the
bundled Bootstrap 4. Divergences: Moderate foreground `#7d5200` against `#7d6212`; Moderate
background `#f8eabe` against `#fbeec2`; High background `#d9e8cf` against `#dcebd1`; Low background
`#f3d0c3` against `#f7d7cb`; Not Specified background `#d9dbde` against `#f0f1ee`.

*Change:* One token module per side. `frontend/src/design/tokens.ts` exports the ramp, the absence
states, the status colours and the neutrals; every component imports from it and no component
declares a hex literal for a rating. `backend/synthesis/tokens.py` exports the same values and the
two report families read from it, replacing `_woe_pill`, `_rating_pill` and `_BADGE_CLASS`. A
generated `tokens.json` is the single source both read, so the two sides cannot drift.

*Accept:* `tests/unit/test_design_tokens.py`, asserts that `frontend/src/design/tokens.ts` and
`backend/synthesis/tokens.py` resolve every rating state to byte-identical hex values, and a
repository grep assertion that no file under `frontend/src/components/` or
`backend/synthesis/` contains a hex literal matching the rating palette outside the token module.

*Deps:* none · *Blocks:* VZ-03, VZ-05

---

**[VZ-05] An ordinal rating must survive greyscale and colour-vision deficiency** · P1 · M · 🔲 open

*Problem:* Measured at full severity, the High / Low pair separates by ΔE76 2.2 to 5.4 under
deuteranopia in all five palettes, and greyscale lightness is non-monotone in all five. In the
AOP-Wiki-styled export and the HTML report, Low and Not Specified are 0.008 of relative luminance
apart, so a relationship with no evidence found and one assessed and found weak print as the same
shade. Every current surface also prints the rating word, which is what keeps this from being a live
deception; the moment any surface drops the word, which a heatmap cell must, the encoding becomes
colour-only.

*Evidence:* the palettes above; computed relative luminance and Machado-simulated ΔE76 in section
3.3 of this report; `aopwiki_page.py:109` and `aop/pills.tsx:33` for the word that currently
rescues it; Bootstrap's `badge-success` at `#fff` on `#28a745`, 3.13:1, failing WCAG AA.

*Change:* Adopt the five-state encoding of section 8.1: a single-hue lightness ramp for the three
ordered levels, monotone and verified, with a redundant glyph; the two absence states off the ramp
with no solid fill, carrying a dotted border and a hatch respectively. Retire the
success/warning/danger vocabulary: a Low weight of evidence is not a danger state.

*Accept:* `tests/unit/test_rating_encoding.py`, for every rating state in the token module,
asserts that (a) relative luminance is strictly monotone across High, Moderate and Low; (b) the
minimum pairwise ΔE76 over all five states is at least 15 under each of protanopia, deuteranopia and
tritanopia simulated at severity 1.0; (c) each state's text-on-fill contrast is at least 4.5:1;
(d) each state carries a non-empty glyph distinct from every other state's.

*Deps:* VZ-04 · *Blocks:* VZ-03

---

**[VZ-06] The KER graph places "not assessed" on the rating ramp** · P1 · S · 🔲 open

*Problem:* `RATING_WIDTH` sets High 6, Moderate 4, Low 2.5 and Not Specified 1.5, so the absence of
a rating is drawn as a fourth, thinner point on the same ordinal ramp and reads as weaker than Low.

*Evidence:* `frontend/src/components/NetworkGraph.tsx:74-76` and `:81`.

*Change:* Keep the width ramp for the three ratings. Draw an unrated relationship at the Low width
with no fill continuity: a hairline double stroke or an open stroke with the ground showing through,
so it is visibly off the ramp and not at its weak end.

*Accept:* `frontend/src/components/__tests__/NetworkGraph.test.tsx`, asserts that the edge style
produced for `woe: 'Not Specified'` carries `data-state="not-assessed"` and that its `strokeWidth`
is not strictly less than the `strokeWidth` produced for `woe: 'Low'`.

*Deps:* VZ-05 · *Blocks:* none

---

**[VZ-07] One grey means two things, and the stale dash erases the indirect dash** · P1 · S · 🔲 open

*Problem:* The stale colour and the Not Specified colour are both `#9aa0a6`, so a never-assessed
relationship and an assessed-but-stale one are drawn identically. The dash expression is a ternary,
so a stale relationship that is also non-adjacent is drawn with the stale dash and loses the
indirect signal entirely. The legend documents the indirect dash and not the stale dash, so a
reader is told to read every dashed edge as indirect.

*Evidence:* `frontend/src/components/NetworkGraph.tsx:20` (`'Not Specified': '#9aa0a6'`), `:80`
(`stale ? '#9aa0a6' : ...`), `:82` (the dash ternary), `:165` (the legend line).

*Change:* Put staleness on its own channel: a hatched overlay or a halo on the edge, not a colour
that another state already owns, and composable with the indirect dash so a stale indirect edge
shows both. Extend the legend to document every channel in use: the three rating colours, the width
ramp, the indirect dash, the stale mark and the unrated state.

*Accept:* `frontend/src/components/__tests__/NetworkGraph.test.tsx`, asserts that an edge with
`ratings_stale: true, adjacency: 'non-adjacent'` carries both the stale marker and the
non-adjacent dash; that the stale marker is not the colour assigned to `'Not Specified'`; and that
the rendered legend contains one entry per channel the component can draw.

*Deps:* VZ-06 · *Blocks:* VZ-08

---

**[VZ-08] An exported figure carries no legend, no caption and no provenance** · P1 · M · 🔲 open

*Problem:* `toPng` is called on `.react-flow__renderer`, and the legend is a sibling of
`<ReactFlow>`, so the legend is excluded from the export by construction. The exported PNG carries
five visual channels and no explanation of any of them. Its only provenance is the first eight
characters of the evaluation id in the download filename. No figure in any report is captioned or
numbered, and the KER zip is served under a hard-coded `sample.zip`.

*Evidence:* `frontend/src/components/NetworkGraph.tsx:116-117` (the target element), `:153-166`
(the legend, a sibling), `:121-126` (the filter, which removes controls and attribution and never
sees the legend), `:119` (`backgroundColor: 'transparent'`), `:130` (the filename);
`backend/api/app.py:1297` (`filename="sample.zip"`).

*Change:* Export a composed figure, not a viewport: render the graph, the legend and a caption block
into one offscreen container and rasterise that. Set an opaque ground. Stamp the caption with the
evaluation id, the version, the AOP-Wiki snapshot release and the generation timestamp, which the
report chrome already assembles at `app.py:2461-2465`. Name the zip after the record.

*Accept:* `frontend/src/components/__tests__/NetworkGraph.test.tsx`, asserts that the element
passed to the rasteriser contains the legend node and a caption node, and that the caption text
contains the full evaluation id, the version and the snapshot release.
`tests/unit/test_export_filenames.py`, asserts the KER zip Content-Disposition filename contains the
evaluation id and the version.

*Deps:* VZ-07 · *Blocks:* none

---

**[VZ-09] PRISMA is stored as a flow and rendered as neither** · P1 · M · 🔲 open

*Problem:* `prisma.py` computes six inclusion counts and four exclusion counts with reasons. The
Markdown report prints both as tables and a bulleted list keyed by raw dict names. The HTML report,
which is the one with the "Save as PDF" button, prints five inclusion counts as unheaded cards with
no arrows and renders the exclusion arm nowhere at all. A reviewer reading the PDF cannot account
for the difference between records identified and grounded statements.

*Evidence:* `backend/synthesis/prisma.py:23-57` (both dicts and the reason strings);
`backend/api/app.py:2487-2490` (the five cards, the only PRISMA rendering in the HTML report);
a grep for `prisma_excluded` over `app.py` returning only the methodology prose at `:1741` and
`:1755` and the write sites at `:3480`, `:3507`, `:3613`; `backend/synthesis/report.py:510-540` (the
Markdown table and list).

*Change:* Render one PRISMA diagram from `prisma_counts` and `prisma_excluded`, as inline SVG with
no JavaScript so it survives print and the zip bundle: a single identification-to-included column
with an excluded box beside each transition carrying its count and its reason phrase. Replace the
raw dict keys with phrases. Use the same figure in the HTML report, the AOP page and the Markdown
report, the last as a text ladder derived from the same function.

*Accept:* `tests/unit/test_prisma_figure.py`, asserts that for a record whose counts and exclusions
are populated, the rendered figure contains one node per phase in `prisma_counts` and one excluded
box per key in `prisma_excluded`; that every excluded box carries its reason string from
`prisma_exclusion_reasons`; and that the sum of each transition's excluded count and its downstream
count equals its upstream count.

*Deps:* none · *Blocks:* none

---

**[VZ-10] Rating pills are shown without a visible axis key** · P2 · S · 🔲 open

*Problem:* In the rail, three identically shaped pills sit in a row with the consideration named
only in a `title` attribute, which a touch user never sees. The relationship table does it correctly
with visible `BP`, `ES` and `QU` prefixes.

*Evidence:* `frontend/src/components/aop/AopRail.tsx:140-142` against
`frontend/src/components/aop/AopPathway.tsx:655-661`.

*Change:* Prefix every rating pill, everywhere it appears outside a labelled table column, with its
visible axis abbreviation, and give the abbreviation an `abbr` title carrying the full name.

*Accept:* `frontend/src/components/aop/__tests__/AopRail.test.tsx`, asserts that each of the three
pills in a relationship entry is preceded by a visible text node matching `/^(BP|ES|QU)$/` and that
the accessible name of the group names all three considerations.

*Deps:* none · *Blocks:* VZ-01

---

**[VZ-11] The rating triad is spent decoratively on the public page** · P2 · S · 🔲 open

*Problem:* Three spans filled with the exact hues the explorer uses for High, Moderate and Low and
the coverage donuts use for three coverage classes carry no meaning on the front page. A visitor
learns the colour language before learning that it means anything.

*Evidence:* `frontend/src/components/LandingPage.tsx:168-173` and `:306`;
`frontend/src/explorer/engine.ts:52`; `frontend/src/aopwikiCoverage.ts:29-60`.

*Change:* Either replace the rule with a neutral device, or replace it with the real three-class
coverage figure it resembles, labelled. A colour that means a rating anywhere in the product should
not appear anywhere in the product meaning nothing.

*Accept:* `frontend/src/components/__tests__/LandingPage.test.tsx`, asserts that no element in the
landing page carries a background colour belonging to the rating ramp unless it is inside a figure
with a legend.

*Deps:* VZ-04 · *Blocks:* none

---

**[VZ-12] Decide the fate of the two orphaned visual components** · P2 · S · 🔲 open

*Problem:* `CoverageDonuts.tsx` and `AopChain.tsx` have zero import sites and are compiled on every
typecheck. `CoverageDonuts.tsx` is the best-built graphic in the repository, the only one with
permanent labels, a hatch for an absence class, a reduced-motion rule and a list-semantics
alternative, and the only one with a generated, checkable data module. Its only consumer is a page
held outside the build. `AopChain.tsx` carries illustrative ratings for a real AOP-Wiki pathway and
says so on screen, which is the right handling, but it is unreachable.

*Evidence:* an exhaustive import search over `frontend/src` excluding `__tests__` returns zero sites
for both; `frontend/landing-archive/README.md` records that the archived page is outside `src` and
is not typechecked or bundled; `frontend/src/aopwikiCoverage.ts` is reachable only from the archive.

*Change:* Restore the coverage band to the landing page, and bring its conventions forward as the
house pattern for every figure. Delete `AopChain.tsx`, or restore it with its illustrative-ratings
notice intact; do not leave it compiled and unreachable.

*Accept:* `frontend/src/components/__tests__/LandingPage.test.tsx`, asserts that the coverage
figure renders, that every segment carries a permanent visible label with its count and share, and
that the class with no pathway drawn is distinguished by a pattern and not only by a colour. And a
repository assertion that `frontend/src` contains no module with zero import sites outside
`__tests__`.

*Deps:* none · *Blocks:* none

---

**[VZ-13] The explorer paints AOP-Wiki's ratings in Ponder's rating colours** · P1 · M · 🔲 open

*Problem:* Ten of the explorer's selectable colour-by schemes resolve into one three-hue triad, so
green reads as good whatever the variable is and an adverse outcome node is painted in the hue that
means Low confidence one control position away. Weight of evidence and quantitative understanding
use the identical ramp. And the weight-of-evidence scheme reads AOP-Wiki's own declared rating and
labels it plainly "Weight of evidence", in the same colour language the assessment side uses for
Ponder's results, while the methodology note states AOP-Wiki's causality ratings were not consulted.

*Evidence:* `frontend/src/explorer/engine.ts:50-92` (eleven colour tables), `:182-205` (the
schemes), `:192` (`label:'Weight of evidence', get:k=>k.w`), `:194` (the same `RATING` ramp for
quantitative understanding); `backend/api/app.py:2548-2556` (the methodology note).

*Change:* Split the palette by variable type. Nominal variables (classification, direction,
adjacency, endpoint assignment) take a categorical palette with no implied order; ordinal variables
(rating, status, completeness, literature) take the sequential ramp of VZ-05; the biological level
takes its own ordered ramp distinct from both. Label every AOP-Wiki-sourced scheme with its
authority in the legend heading, for example "Weight of evidence, as declared on AOP-Wiki", and
state in the legend that it is not a Ponder assessment.

*Accept:* `frontend/src/explorer/__tests__/schemes.test.ts`, asserts that no colour value appears
in both the nominal and the ordinal palette; that the weight-of-evidence and quantitative-understanding
schemes do not resolve to identical colour sequences; and that every scheme whose source is the
AOP-Wiki snapshot carries a legend heading containing the substring `as declared on AOP-Wiki`.

*Deps:* VZ-04, P-15 (typing the module boundary) · *Blocks:* none

---

**[VZ-14] The explorer canvas has no text alternative** · P2 · M · 🔲 open

*Problem:* The graph is drawn into a 2-D canvas, which assistive technology cannot read, and the
file carries no text equivalent for it. The lane diagram solves the same problem correctly by
marking the SVG `aria-hidden` and placing an operable table beside it.

*Evidence:* `frontend/src/explorer/engine.ts:67` (`cv.getContext('2d', {alpha:false})`); 11 `aria-`
attributes in 1,517 lines, on the brand mark, the eye toggles and two minimaps at `:1094` and
`:1147`; the correct pattern at `frontend/src/components/aop/AopPathway.tsx:194` and `:258-262`.

*Change:* Mark the canvas `aria-hidden` and add a table equivalent of the current view, reading the
same filtered node and edge set and the same colour-by grouping, with the group names and counts as
text. One table, re-rendered when the view changes, not a parallel data path.

*Accept:* `frontend/src/explorer/__tests__/alt.test.ts`, asserts that the canvas carries
`aria-hidden="true"`, that a table equivalent is present, and that its row count equals the number
of visible nodes after the current filters.

*Deps:* none · *Blocks:* none

---

**[VZ-15] Restore the frontend test runner, the config and the shape fixture** · P0 · S · 🔲 open

*Problem:* `package.json` declares no `test` script and none of vitest, `@testing-library/react`,
`@testing-library/user-event` or jsdom. There is no `vitest.config.ts`, so `src/test/setup.ts` is
referenced by nothing. `src/fixtures/shape/aop_evaluation_record.json` is absent and five test files
import it. As a result `tsc --noEmit` exits 2, `npm run build` fails at its `tsc` step, and the five
AOP-visual test files cannot be collected, including the lane-layout regression test and the
no-rating-column invariant on the essentiality table. Every visual invariant the project has written
down is unenforced.

*Evidence:* `frontend/package.json:6-25`; no `frontend/vitest.config.ts`; `frontend/vite.config.ts`
has no `test` block; `frontend/src/fixtures/` contains only `index.ts` and `recorded/.gitkeep`; the
five importers at `src/aop/__tests__/laneLayout.test.ts:15`,
`src/components/aop/__tests__/AopPathway.test.tsx:24`, `AopPathway.links.test.tsx:25`,
`AopStatus.test.tsx:32`, `AopAssessment.test.tsx:29`. Measured: `tsc --noEmit` exits 2 with 27
errors, all in test files and `src/test/setup.ts`, none in application source; with a runner and a
config supplied, 5 of 10 files pass (41 tests) and 5 fail to collect on the missing fixture; `vite
build` alone exits 0.

*Change:* Add the four devDependencies at the versions the 2026-12-01 status names, add a `test`
script, restore `frontend/vitest.config.ts` pointing `setupFiles` at `src/test/setup.ts`, and
restore the shape fixture under the `_shape_fixture` banner that `src/fixtures/index.ts:40-57`
describes. The fixture must be the 10-key-event, 5-occupied-level pathway the tests assert against,
including the relationship `1693` spanning three levels, Tissue to Individual. Make CI fail on a
non-zero `tsc` exit.

*Accept:* `npm run typecheck` exits 0 and `npm run test` collects all ten files and passes;
`npm run build` exits 0; CI fails if `tsc --noEmit` exits non-zero.

*Deps:* none · *Blocks:* VZ-01, VZ-03, VZ-06, VZ-07, VZ-08, VZ-10, VZ-11, VZ-12, VZ-13, VZ-14 (each
of which proposes a test that cannot run without this)

---

**[VZ-16] A figure caption states what the figure shows** · P2 · S · 🔲 open

*Problem:* No figure in the product carries a caption, and two of the coverage-donut hover cards
state conclusions where they should state content: the "No KER assessed" card calls that class "the one a
regulator cannot yet act on", and the "All KERs assessed" card asserts "Two-thirds of these are
OECD-endorsed" with no locator to a count.

*Evidence:* `frontend/src/aopwikiCoverage.ts:31` and `:35`; no `<figcaption>` or caption element in
`frontend/src` or in either report generator.

*Change:* Give every figure a caption whose text is a descriptive statement of what the figure
shows, never an interpretation, with the provenance line beneath it. Move interpretive claims out of
tooltips and into the surrounding prose, where they can be cited. Every figure in a report takes a
number.

*Accept:* `tests/unit/test_figure_captions.py`, asserts that every figure emitted by the report
generators carries a caption element and a provenance line naming the record version and the
AOP-Wiki snapshot release, and a repository assertion that no `what` string in
`aopwikiCoverage.ts` contains an evaluative phrase from an agreed list.

*Deps:* none · *Blocks:* none

---

**[VZ-17] Two landing palettes are in the tree with no recorded decision** · P3 · S · 🔲 open

*Problem:* Two generators produce two complete skins of the same landing page in two palettes, both
dated 30 October, and nothing in the repository records which was chosen. The warm-grey skin matches
the shipped application and its own docstring states that the rating trio is spent only where it
carries meaning; the shipped landing page contradicts that rule at `LandingPage.tsx:168-173`.

*Evidence:* `build_mock.py` (`--ink:#0f172a`, `--primary:#0b5fa5`) and `ponder_landing_mock.html`;
`build_mock_aop.py` (`--ink:#1f2328`, `--primary:#3f464c`) and `ponder_landing_mock_aop.html`;
`frontend/src/components/LandingPage.tsx:168-173`.

*Change:* Record the decision in `docs/DECISIONS.md`, delete the generator and the mock that were not
chosen, and make the shipped landing page obey the chosen skin's own stated rule on where the trio
may be spent.

*Accept:* `docs/DECISIONS.md` carries a dated entry naming the chosen palette and its reason, and the
repository root contains one landing mock and one generator.

*Deps:* VZ-11 · *Blocks:* none

---

## 8. The visual system the product lacks

The product has no encoding system. It has eight palettes, three careful glyph conventions, one
well-built orphaned graphic and a great deal of honest prose compensating for encodings that do not
carry what the prose says. This section specifies the system.

### 8.1 Encoding rules for evidence level and for absence of evidence

**Five states, three of them ordered and two of them off the ramp.** The distinction is structural,
not cosmetic: a reader must be able to see at a glance that two of the five are not positions on the
scale.

| State | Meaning | Fill | Text | Glyph | On the ramp? |
|---|---|---|---|---|---|
| High | assessed, High | `#1f3f5c` | `#ffffff` | `●●●` | yes |
| Moderate | assessed, Moderate | `#7ba0bf` | `#1f2328` | `●●○` | yes |
| Low | assessed, Low | `#b9ccdb` | `#1f2328` | `●○○` | yes |
| Not Specified | assessed, no rating issued | **no fill**, 1 px dotted `#8e9499` border | `#1f2328` | `, ` | **no** |
| Not assessed | never run, cancelled, or failed | **no fill**, 45° hatch, 2.2 px `#cfd2cc` on paper | `#1f2328` | `∅` | **no** |
| Not rated by policy | indirect linkage, no rating policy adopted | **no fill**, cross-hatch | `#1f2328` | `⊘` | **no** |

Measured properties of this ramp, computed the same way as the audit in section 3.3:

- Relative luminance 0.046, 0.331, 0.586 across High, Moderate, Low: **strictly monotone**, so the
  ordering survives a monochrome print, which no current palette does.
- Minimum pairwise ΔE76 over the five states: 17.4 normal, **18.1 deuteranopia, 16.0 protanopia,
  18.7 tritanopia**. The current palettes measure 2.2 to 5.4 on the High / Low pair alone.
- The pair that matters most, Low against Not Specified: ΔE76 21.2 normal, 20.9 deuteranopia, 21.4
  protanopia, and a greyscale lightness separation of 0.294 against the 0.008 of the two export
  palettes today.
- Text-on-fill contrast 10.92, 5.73, 9.57, 5.15 and 14.69, all above the WCAG AA 4.5 floor. The
  current Bootstrap `badge-success` is 3.13.

Five rules govern its use.

1. **Ordinal variables take the ramp. Nominal variables never do.** Classification, direction,
   adjacency and provenance take a categorical palette sharing no value with the ramp. The current
   explorer violates this ten times over.
2. **Absence is never a point on the ramp.** It has no fill, it has its own glyph, and it is drawn
   so a reader can see it is not a level. This replaces the width ramp's 1.5 px Not Specified, the
   shared `#9aa0a6`, and the greyscale collapse of Low into Not Specified.
3. **The three kinds of absence stay distinct.** No rating issued, never assessed and not rated by
   policy are three different facts. `BoundNarrative.tsx` already does this correctly for citations
   with `∅` and `?` and the counted marker; the rating surfaces do not.
4. **Colour is never the only channel.** Every state carries a glyph. Where the cell is large enough
   it also carries the word, which is what every current surface does and what a heatmap cell cannot.
5. **Blue, not green and red.** Green and red are already spent on supporting and counter evidence
   (`StatementCard.tsx:44-48`, `StudyRecordTable.tsx:138-141`), which is a genuinely bipolar
   variable and the right place for a diverging pair. Using the same hues for an ordinal confidence
   level is what creates the collision, and the success / warning / danger vocabulary that comes
   with it is a value judgement the Handbook does not make: a Low weight of evidence is not a
   failure state.

### 8.2 How the KER level and the AOP level relate

Three views, one encoding, each answering a question the others cannot.

- **KER level, the evaluation panel.** One relationship in full: three considerations, their
  narratives, the statements behind every claim, the study records. Encoding: pills with the word
  and the axis prefix. Unchanged except for the token source.
- **AOP level, the heatmap (8.3).** Every relationship of the pathway against the three
  considerations, at a glance, with absence visible. Answers "where is this pathway thin". Each row
  links into the KER view.
- **AOP level, the stratified pathway (existing).** Where the key events sit on the ladder and which
  relationships cross levels. Answers "what shape is this pathway". It should **not** gain rating
  colour: its two channels, level position and level crossing, are already doing work, and adding a
  third encoding to the edges would make the one diagram carry both the biology and the evidence
  with no room for either.

The heatmap is the bridge. It shares the row order of the pathway and the row identity of the
relationship table beneath the lanes, so a reader moves from shape to evidence by looking down the
page and from evidence to detail by clicking a row.

### 8.3 The P-06 heatmap

**Rows.** One per relationship, in `record.ker_links` order, which is pathway order upstream to
downstream. Row label: `KER {ker_id}`, then the relationship title, then the endpoint short names as
`{upstream} → {downstream}`. **No control re-sorts the rows by rating.** Sorting a matrix by its
values turns it into a ranking, and a ranking of relationships by confidence is a claim the Handbook
does not support.

**Columns.** Exactly three: Biological plausibility, Empirical support, Quantitative understanding.
The header carries the Handbook section for each. **`ker_confidence_summary` is deliberately
excluded.** It is not a Handbook consideration, the product says so in three places, and putting it
in a fourth column of a Handbook matrix would make it read as a fourth consideration. Where a
reader needs it, it stays in the relationship table where it is labelled as a Ponder addition.

**The essentiality strip.** A narrow strip on the row axis, to the left of the three cells, carrying
two marks: one per endpoint key event, filled when that key event has manipulation evidence in the
assessed set and hatched when it does not. This is a **presence fact**, drawn from
`essentiality.evidence[].has_no_data`, which `EssentialityBlock.tsx:100-124` already renders per key
event. It is not a rating and carries no ramp colour. The one AOP-level essentiality confidence
that §4B actually asks for is printed **once**, in the caption, with its own pill. The invariant
that `EssentialityBlock.tsx` exists to protect, that no per-key-event rating is ever drawn, holds
here by construction and is asserted in VZ-03's acceptance test.

**Cells.** The five-state encoding of 8.1: fill plus glyph, with the state word as the accessible
name. A relationship whose run never completed renders all three cells in the not-assessed state and
its row label carries the status word. An indirect relationship renders all three in the
not-rated-by-policy state and the row carries its caveat text, which `AopPathway.tsx:620-630`
already supplies.

**Caption.** Descriptive, never interpretive. "Handbook considerations for each key event
relationship of AOP {aop_id}, with the key events whose essentiality was tested." Beneath it: the
record version, the AOP-Wiki snapshot release, the generation timestamp, the count of relationships
assessed against the count declared, and the single AOP-level essentiality confidence. Nothing in
the caption says where the evidence is strong or weak; that belongs in the prose that cites the
figure.

**Implementation.** Inline SVG in the component, not a canvas and not a charting dependency: it must
print, it must go into the zip bundle, it must be readable by assistive technology through its
accessible names, and it must render identically on the server for the report. The matrix is at most
a few dozen rows by three columns; the geometry is a grid and needs no layout engine.

### 8.4 Export rendition rules

Four hops, with what is lost at each as it stands today, and the rule that should replace it.

| Hop | Today | Rule |
|---|---|---|
| Component to HTML preview | The KER graph is interactive and lives only in the application; the HTML report contains no graph at all. The five PRISMA cards are unheaded. | Every figure has a static server-rendered rendition. A view that cannot be rendered statically does not belong in a report. |
| HTML to print and PDF | `window.print()` only (`app.py:2452`). Both report families carry an A4 block with `print-color-adjust: exact` and `break-inside: avoid` on tables, rows and badges (`app.py:2410-2419`, `aopwiki_page.py:91-96`), which is correct as far as it goes. The report also switches to Georgia 10.5 pt in print (`app.py:2415`), so the printed page is a different typeface from the screen. No figure survives to be laid out, so figure page-fit at A4 is **not assessed**: there are no figures. | Every figure declares its printed width against the A4 text block (182 mm at the report's 14 mm margins) and carries `break-inside: avoid` together with its caption, so a figure never separates from its caption across a page break. |
| HTML to PNG | `toPng` at `pixelRatio: 3` on the renderer element only: legend excluded, transparent ground, no caption, provenance only in the filename. | Rasterise a composed figure block containing the graphic, its legend and its caption, on an opaque ground, at a declared pixel ratio, with the provenance stamp in the caption. |
| HTML to zip bundle | `aop_page.build_aop_page_bundle` ships Bootstrap 4, `application.css` and the logo alongside the page (`aop_page.py:690-712`), so the bundle is self-contained, which is right. Any future SVG figure inherits that correctly as inline markup. The KER zip is named `sample.zip`. | Figures are inline SVG in the bundled HTML, never external raster files and never data URIs of raster; the bundle is named after the record. |

Two rules cut across all four hops.

**Monochrome is a first-class target, not a degradation.** A reviewer prints. The ramp of 8.1 is
monotone in lightness specifically so that the printed figure carries the ordering, and the absence
states are patterns specifically so that they survive a greyscale driver, which
`print-color-adjust: exact` does nothing to help.

**A figure lifted out of a report must still be checkable.** That is what the caption and provenance
stamp are for. Today a PNG of the KER graph, pasted into a slide, is a picture of some relationship
with some colours, and nothing on it says which relationship, which version, which snapshot, or what
the colours mean.

---

## 9. Strategies, with options and a recommendation

### 9.1 The encoding system

| Option | Cost | Gives up | Depends on |
|---|---|---|---|
| **A. Token module both sides, one ramp, verified by test** (VZ-04 + VZ-05) | M. Two token modules, a generated JSON both read, a test with the colorimetry in it, and a mechanical replacement across eight sites. | Nothing of substance. The three near-duplicate pastel palettes have no meaning to lose. | Nothing. |
| B. Frontend tokens only, leave the backend palettes | S. Half the work. | The export, which is the artefact that reaches a reviewer, keeps the Bootstrap red and green pair whose High and Low differ by ΔE76 4.4 and whose Low and Not Specified print identically. | Nothing. |
| C. Keep the palettes, add glyphs everywhere | S. | Nothing is unified, so the next surface adds a ninth palette, and the greyscale ordering stays non-monotone. | Nothing. |

**Recommend A.** The export palette is the one that reaches a regulator and it is the worst of the
five, so B solves the wrong half. C treats the symptom. A is the only option that makes VZ-03's
acceptance test possible, and the test is what stops the ninth palette appearing.

### 9.2 The P-06 heatmap and its sequencing

| Option | Cost | Gives up | Depends on |
|---|---|---|---|
| **A. Build the matrix now, on the existing per-relationship ratings, with the encoding system** | M. The component, the server rendition, the token work. | The Annex 1 tables remain the authoritative tabular artefact and the matrix is a second view of the same values, so there is a period where both exist and must agree. | VZ-02, VZ-04, VZ-05, VZ-15. |
| B. Hold P-06 behind A-02 as the roadmap has it | S today, M later. | The product ships a public version with no view relating pathway position to evidence strength, which is the question an AOP reader asks first. | A-02. |
| C. Build the matrix as a rendition of the Annex 1 tables once those exist | M, but later. | Couples the matrix's schedule to the Annex 1 work and leaves the AOP screen with the two-pill strip of VZ-01 in the meantime. | A-02. |

**Recommend A, with one constraint.** The matrix reads `ker_links[].ratings`, the same object the
relationship table reads, so it cannot disagree with the table by construction. When the Annex 1
tables land, the matrix is re-pointed at the same function that fills them, and a test asserts the
two agree cell for cell. Option B's cost is paid by every reader of the first public version.

### 9.3 The PRISMA flow

| Option | Cost | Gives up | Depends on |
|---|---|---|---|
| **A. One server-rendered inline-SVG diagram, shared by all three renderings** | M. One function, three call sites, phrase names for the dict keys. | Nothing. The counts and reasons already exist. | Nothing. |
| B. Add the exclusion arm to the HTML report as a second table | S. | The flow is still not a flow; a reviewer matches transitions by eye. Honest but not readable. | Nothing. |
| C. Client-side diagram in the application only | S. | The report and the PDF, the artefacts that reach a reviewer, keep the five unheaded cards. | Nothing. |

**Recommend A.** A PRISMA diagram is a required artefact of a systematic review and the product
already stores everything needed to draw one correctly. Inline SVG rendered on the server satisfies
print, the zip bundle and assistive technology in one implementation. B is a reasonable interim if
the schedule forces it, and should be explicitly labelled interim.

### 9.4 The explorer

| Option | Cost | Gives up | Depends on |
|---|---|---|---|
| **A. Split the palette by variable type and label every AOP-Wiki-sourced scheme with its authority** (VZ-13) | M. A categorical palette, a re-point of ten scheme definitions, legend headings. | Nothing. | VZ-04, and P-15's typing of the module boundary makes it safe. |
| B. Label the authority only, keep the triad | S. One string per scheme. | Green still reads as good on an adverse outcome and on an unordered direction variable. Fixes the authority problem and not the ordering problem. | Nothing. |
| C. Leave it; the explorer explores a third-party snapshot and is not an assessment surface | 0. | A reader who cannot tell AOP-Wiki's rating from Ponder's, in a product whose stated methodology is that it does not consult AOP-Wiki's ratings. | Nothing. |

**Recommend A.** The authority label is the urgent half and B delivers it cheaply, so if only one
thing is done this quarter, do B and record that A is outstanding. C is not defensible for a product
that makes a point of not consulting those ratings.

### 9.5 The KER graph

| Option | Cost | Gives up | Depends on |
|---|---|---|---|
| **A. Retire it and let the heatmap and the lane diagram carry the AOP level** | S, a deletion. | The PNG export, which no other surface offers. | VZ-03. |
| B. Fix it in place: width ramp, stale channel, legend, composed export (VZ-06 to VZ-08) | M. | Nothing, but the result is a two-node graph with five visual channels and one edge. | VZ-15. |
| C. Make the graph endpoint return the whole AOP and make it a real network view | L. Backend work, layout, and a second encoding of the same evidence the heatmap encodes. | Simplicity; two AOP-level evidence views that must agree. | VZ-03, backend. |

**Recommend B, scoped to the export path only.** The component draws one relationship, which the
lane diagram and the relationship table both already show better, so C is building a second AOP-level
evidence view the product does not need. A is the honest end state once the heatmap exists and
carries a PNG export of its own. In the interval, fix the three defects that could mislead (VZ-06,
VZ-07) and the export that drops the legend (VZ-08), and do not invest in the layout.

### 9.6 Verification

| Option | Cost | Gives up | Depends on |
|---|---|---|---|
| **A. Restore the runner, the config, the four devDependencies and the shape fixture; fail CI on non-zero `tsc`** (VZ-15) | S. The versions are named in the 2026-12-01 status; the fixture's content is fully specified by the assertions in `laneLayout.test.ts` and `AopPathway.test.tsx`. | Nothing. | Nothing. |
| B. Delete the five fixture-dependent test files to make `tsc` pass | S. | The lane-layout regression test for the defect the owner reported on AOP 17, and the no-rating-column invariant on the essentiality table. | Nothing. |
| C. Leave it and verify visually | 0. | Every acceptance test in section 7 of this report. | Nothing. |

**Recommend A, and treat it as the first item in the lane.** Ten of the sixteen new items propose a
test that cannot run until it is done. B is the option that will be taken by accident if nobody
decides, because deleting five files is the fastest way to make `npm run build` green.

### 9.7 Suggested gate placement

| Gate | Items | Reason |
|---|---|---|
| Before any further visual work | VZ-15 | Nothing else in this lane is verifiable first. |
| **G5, fit to be used by others** | VZ-01, VZ-02, VZ-13 (authority label), VZ-05, VZ-06, VZ-07, VZ-09 | Each one can cause a reader of the first public version to overstate evidence strength, or to be unable to account for a review. |
| First release after G5 | VZ-03, VZ-04 (full token work), VZ-08, VZ-10, VZ-11, VZ-12, VZ-16 | Needed for a coherent product; none of them is a live misreading risk once the G5 set is done. |
| Backlog | VZ-14, VZ-17, and the full palette split of VZ-13 | Real, and none of them blocks a release. |

---

## 10. Limits of this verification

- **No surface was rendered.** There is no browser and no headless renderer in this sandbox. Every
  colour finding is computed from the hex literal in the source and the colorimetric simulation over
  it; every layout finding is derived from the geometry in the source. Claims that would need a
  rendered pixel are marked not assessed: figure page-fit at A4, the legibility of the 16 px favicon,
  the rendered appearance of the two landing mocks, whether any label collides in practice, and how
  `html-to-image` handles the specific box-shadows and SVG in the graph on a given browser.
- **Five test files could not be run**, because `src/fixtures/shape/aop_evaluation_record.json` is
  absent from the tree. I did not reconstruct the fixture from the assertions in the test files.
  Everything those five tests would have verified, including the lane-layout clearance measurements
  quoted in the P-11 status and the no-rating-column invariant, is therefore **unverified today**.
  The 26 tests I did run on the lane arithmetic and the link builders passed.
- **The build was verified on a workspace copy**, not in place, because the repository is read-only
  to code here. The copy carried the same `src`, `package.json`, `tsconfig.json`, `vite.config.ts`
  and `node_modules`. `tsc --noEmit` was run in the repository itself and needs no write access; its
  exit code of 2 is a direct measurement.
- **The vitest config is mine, not the project's.** The 41 passing tests are evidence that the test
  code is sound, not evidence that the project can run it. The project cannot.
- **Four devDependencies were installed into the copy** (vitest 2.1.9, `@testing-library/react` 16,
  `@testing-library/user-event` 14, `@testing-library/jest-dom` 6, jsdom 25) to obtain that result.
  Nothing was installed into the repository.
- **The 1,517-line drawing loop of `explorer/engine.ts` was not read in full.** Its colour tables,
  its ten scheme definitions, its canvas entry point and its legend construction were read, which is
  what the findings rest on. What the loop does with those colours between declaration and pixel was
  not traced, and a finding about the drawing itself would need the render I cannot do.
- **`aopwiki_assets/application.css` (18.5 KB) was read only for its badge rules.** Whatever else it
  contributes to the appearance of the AOP-Wiki-styled export was not assessed.
- **The live database was not opened.** Nothing in this lane needed a record; every finding is about
  the code that would render one.
- **The ΔE76 figures are first-order.** ΔE76 overstates differences in some regions of CIELAB
  relative to ΔE2000, and the Machado matrices model dichromacy at full severity, so a real
  anomalous-trichromat reader sees something between the simulated and the unsimulated figure. The
  direction of every finding is robust to that: a pair at ΔE76 2.2 is not rescued by a better metric,
  and the monotone-lightness findings do not depend on a colour metric at all.
- **Two readings are defensible on VZ-02 and both are kept.** The AOP-Wiki schema does require one
  value on `relationship/evidence`, so the roll-up must exist in the XML; the finding is that the
  human-readable page beside the XML has no such constraint and carries the roll-up as the only
  rating anyway.
