# Plan: a better statement engine

*Date 2026-12-16. Status: DRAFT for the owner's decisions. Nothing in it is built. Prepared by the planner from six research notes (appendix) and from a read of `ponder-dev` at HEAD 7a8d4dd. Docs only: no code, no data directory, no protected record was touched.*

**Purpose.** The statement is the unit of evidence in Ponder: a claim, a verbatim quote from one paper, a direction, a study type, a topic, a validation status and a public code. The owner reports six problems with it (topic shown and used to organise the Evidence tab, an imprecise `supports=false`, a messy study type, a bank-reuse rule that does not do what was asked, claims and quotes that are far too long with one paper behind each statement, and a card header full of internal codes). This plan says what is wrong on main today, proposes one coherent design that meets the wishes without new machinery the requirement does not need, orders the work into phases that each ship alone, and lists the decisions the owner must take. It also critiques the owner's own ideas, as the owner asked.

---

## 1. Summary

**What is wrong today (all verified in the code, section 5).**

1. Reuse does not follow the owner's rule. `save_validation` (`backend/store/db.py:2538`) writes the LAST single vote into `statement_bank.validation_status`, and the reuse gate (`db.py:2349`) reads only that column. One reviewer rejects, a second accepts, and the statement is reusable. The card uses a different rule (simple majority, `backend/store/vote_tally.py:24`), so the card and the gate disagree, and the card's rule also lets 2 accepts outvote 1 rejection.
2. Votes cast on a reused copy (`app.py:3565`) are stored under the copy's id and never reach the bank row or its tally.
3. `supports=false` means at least four things (no effect, opposite direction, qualification, a different mechanism), and the prompts tell the model that an antagonist or blocker passage is "NOT support" (`assessor.py:2215`), which is wrong for rescue experiments.
4. Study type is one free string fed by a lossy mapping (`retrieval/epmc.py:145-156`), with `closed=False` in the vocabulary (`vocab/terms.py:232`), and it is baked into the public id.
5. The public id (`PSSBN00228`) embeds direction, topic and paper type, all of which can change; the card shows the id and the section number.
6. No cap exists on claim length or on the number of sentences in a quote, and a statement holds exactly one paper.
7. Every statement exists in three copies and validation updates only two of them.

**Recommended design in plain words.** Split today's flat statement into four ideas. A **statement** is one short, topic-free finding (claim of at most 25 words). Each statement owns a list of **evidence items**, one per paper, each with its own verified quote (one sentence by default) and a highlighted key phrase. A **paper** record holds study design as three closed, coded fields, assigned once per paper from metadata, rules, a model call that must quote the Methods sentence, and a human only when they disagree. A **use** row says "this statement is used in this assessment, for this KER, on this axis, with this stance". Stance is one of three values (supports, contradicts, context) with a reason for contradicts, and the owner's two booleans are derived from it. Votes belong to the statement and follow the owner's rule: one rejection blocks reuse until at least 5 votes with at least two thirds accepting.

**Phases (section 8).** P1 card and tab cleanup (no schema). P2 vote rule and reuse gate (migration 38, two nullable columns). P3 stance (enum, reasons, prompts, engine; no migration) and the new public id. P4 study design (migration 39). P5 short claims and quotes (no migration). P6 additive statement model with a read-compatible loader (migration 40). P7 one claim, many papers (migration 41). P8 and P9 are optional (independence rules, retiring legacy writes).

**Cost.** About 35 to 45 source files, 60 to 80 new or changed tests, about 9 PRs (F's estimate, kept). Extra model calls per paper: one study-design call (once per paper ever, shared by every project, skipped when metadata decides), plus at most three small batched calls on spans only (entailment, blind stance recheck on the contradicts and null minority, claim matching when candidates exist). No extra call per statement in the common case. These are estimates; none was measured.

**What could go wrong.** Splitting stance and topic changes what the rating prompts see, so ratings can move (every phase from P3 needs a before-and-after rating comparison on one corpus). A false claim merge manufactures corroboration (hence auto-merge stays off until measured). Counter-evidence counts will fall for new records because "qualifies" text stops counting as counter. Migration 38 onward is one-way for older builds (`SchemaVersionTooNew`). Many literature figures here come from abstracts or summarised pages (section 10).

---

## 2. Decisions for the owner

Ordered by how much they shape the design. "Rec" is the recommendation. "Needs none" in the last column means phase 1 and 2 can start without an answer. Where a decision has a number, the number is a named constant that can be changed later without migration.

| # | Decision | Options | Rec and reason | Default if unanswered | Blocks |
|---|---|---|---|---|---|
| 1 | How stance is stored | A: one enum per use: supports, contradicts, context; owner's booleans derived. B: two stored independent booleans `supports` and `counter`. C: keep one boolean plus a reason | A. (true,true) has no meaning for one atomic claim; (false,false) is a real state (context); SciFact, FEVER and GA4GH VA-Spec all use one direction per assertion with a neutral value. Booleans are derived, so the owner's wish is met | A | P3, P6 |
| 2 | Where the topic (axis) lives | A: on the use row only, set at extraction, never inferred at read time. B: statement carries none until a KER places it. C: keep on the statement, hide in UI only | A. Ratings are per axis and must stay reproducible; the statement itself is topic-free so it is reusable; the card never shows it | A | P3, P6 |
| 3 | One claim backed by many papers: matching rule | A: none now (same-paper merge only). B: embedding retrieval then LLM judge, auto-merge OFF, human queue. C: same as B with auto-merge ON after precision is measured | B first, move to C only if SAME precision on high confidence is near 100% on about 200 labelled pairs. A false merge is worse than a missed one | A until P7 ships, then B | P7 |
| 4 | How stance is checked | A: enum plus reason plus `stance_basis` phrase, blind second pass only on contradicts and null results. B: full observation tuple (x_change, y_change, manipulation, same_group, order) and a derivation rule. C: enum only | A now; B only if the 150-statement test misses kappa 0.7. B needs the KER's expected sign, which the notes could not confirm exists (VERIFY) | A | P3 |
| 5 | Reuse threshold for a statement that was rejected | A: at least N=5 votes and at least S=2/3 accept. B: N=3 (a 2-1 vote can overturn a rejection). C: N=4 for a small community | A (E). Smallest odd count where 3-2 is visibly no consensus; 2/3 needs 4 of 5. Check how many active reviewers exist; if below about 8, use C | A, constants named | Needs none |
| 6 | Ties and 2-1 splits | A: `unresolved`, not reused. B: reusable but flagged | A. Caution wins, as in ACMG and `rating_vote.py` | A | Needs none |
| 7 | Scope of a rejection | A: reason decides: faithfulness reasons (quote does not support, too vague, wrong design) count globally; relevance reasons (wrong direction, wrong key events) refuse only this use. B: every rejection global (the literal owner rule) | A is more accurate (a statement can be true and wrong for one KER) but needs the reason list from day one. B is the owner's words and simplest | B for P2; revisit with A at P6 | P2 |
| 8 | Study design fields | A: three coded fields per paper (record_type, system, design). B: two fields (record_type, system), no design. C: one cleaned list | A. The old list mixes four questions. Design uses the six OHAT designs and can stay `unverified`, which is a legitimate state. B is the fallback if kappa on design is poor | A | P4 |
| 9 | Study design: who clears the review list, and extras | A: owner confirms alone. B: two people agree. Also: accept `ex vivo` as the one new term; merge case series with case report as OHAT does | Confirm click by one person; yes to `ex vivo`; yes to merging | A, yes, yes | P4 |
| 10 | Public id | A: new ids carry no topic, direction or paper letters; one prefix; old ids keep resolving; code shown only as copy handle. B: hide in UI only. C: keep scheme and freeze letters | A. The id must not change when an annotation is corrected, and the direction letter is as mutable as the paper letter | A | P3 |
| 11 | Length caps | A: claim at most 25 words and 200 characters; quote one sentence by default, hard cap two sentences and 400 characters; `key_text` at most 240 characters; over cap means one retry, then rejected with reason. B: hard cap of one sentence. C: measure only | C for the first campaign (log-only) to get the M1 baseline, then A. Caps are judgement calls (SciFact allows up to 3 sentences) | C then A | P5 |
| 12 | Entailment check (claim against its own quote) | A: log-only first, blocking only if kappa against humans is at least 0.6. B: blocking now. C: none | A. ALCE shows automatic checks miss partial support | A | P5 |
| 13 | Counter reasons | A: five (no_effect, opposite_direction, order_or_time, dose_or_incidence, alternative_or_scope). B: three (no_effect, opposite_direction, other) | A, drop to B if kappa per reason is poor in the hand-label test | A | P3 |
| 14 | Existing `supports=false` rows | A: read as "contradicts, unchecked" and never rewrite. B: run a one-off classifier on unprotected records and report what changes. AOP189 and KERs 1198 and 1164 are never touched either way | B for unprotected records, A for protected ones. Counts will fall; ratings made under the old boolean are flagged, not re-rated | A | P3 |
| 15 | Selection budget (`MAX_STMTS_PER_KEY`) | A: count statements (today). B: count papers per bucket | B once P7 ships, or the budget silently shrinks | A until P7 | P7 |
| 16 | Legacy bank rows with a status but no votes | A: keep as an audited admin override. B: reset to pending | A. Nothing refused may become reusable by accident | A | P2 |
| 17 | May the person who ran an assessment vote on its statements | A: yes, counted once, with an admin indicator for one-project echo. B: no | A. B would leave small projects unable to validate anything | A | Needs none |
| 18 | Independence of papers | A: show "n papers" and mark reviews as secondary from record_type. B: add reference-list, preprint and dataset edges. C: nothing | A now; B later (P8) only if reviewers ask. Never fold counts into a rating | A | P8 |
| 19 | `key_text` outside a project | A: keep the existing 240-character cut of the stored quote; key_text is display only. B: ship key_text as the cut | A until counsel answers (section 10) | A | Needs none |
| 20 | Where the statement code is still visible | A: copy handle in the expanded view only. B: nowhere | A | A | P1 |
| 21 | Blind second-pass cost | A: contradicts and null only (about a quarter of statements, an estimate). B: every statement (about 3 times the calls) | A. No evidence B is needed | A | P3 |

Decisions 1, 2, 3, 4, 8 and 10 shape the data model. Decisions 5, 6, 16 and 17 have safe defaults, so P1 and P2 start now.

### Owner decisions, 2026-12-17

Statement engine decisions: all recommended options adopted unless listed here.

| # | Decision |
|---|---|
| 2 | The topic (axis) lives on the use row, never on the statement or card. Statements support KER assessments and also AOP and KE reporting, so a use row names its subject (`subject_kind` = ker, ke or aop), not only a KER. |
| 5 | B: `MIN_VOTERS_TO_REINSTATE = 3`, `REINSTATE_SHARE = 2/3`. |
| 7 | B: every rejection is global. |
| 10 | Old ids are deleted. AOP 189 and KERs 1198 and 1164, with all their statements, are deleted at the end of the build, after a backup (authorised 2026-12-17). Ponder starts fresh with AOP 277. New ids carry no topic, direction or paper letters. No legacy read layer, legacy id parsing or protected-record handling is built (this removes section 6.7 and decision 14 from the build). |
| 11 | C: measure first (log-only), then apply the caps. |
| 13 | Six counter reasons: no_effect, opposite_direction, order_or_time, dose_or_incidence, alternative_or_scope, other. |
| 14 | A: existing `supports=false` rows read as contradicts, unchecked, never rewritten. |
| 15 | Several papers per claim ship in this build, so the selection budget counts papers from the start. |
| 17 | A: the person who ran an assessment may vote. |
| Literature pass | None. Only Europe PMC retrieved full texts are read, never PDFs. Proceed with the plan as written. |
| Scope | All phases P1 to P9 are built, in order, working end to end. |
| Evaluation | After the engine is complete and the suite is green, run one assessment on AOP 277 (API key on the system) and use it to evaluate the engine. |

---

## 3. Critique of the owner's ideas

**Wish 1: the topic (Handbook consideration) must not organise the Evidence tab or appear on cards; statements must be reusable across topics and projects.** Right, and cheap: the card component does not render the topic today (`StatementCard.tsx`), but the Statements tab groups by it (`EvaluationPanel.tsx:1488`), the database panel has a Topic column, and the topic letter is in the public id. Adjustments. (a) The axis cannot disappear from the data: the three rated axes are the Handbook's questions, the rating prompts bucket on it (`statement_selection.py:101`, `verdict_engine.py:367`), and the extractor already tags a claim with several axes (`topic_tags`, `assessor.py:806`). It moves to the use row. (b) Do not classify the axis at read time with a model: that makes the evidence set of a stored rating non-reproducible and breaks the "corpus is pinned" guarantee that the replicate-stability work relies on. (c) Reuse across projects already respects visibility (private and custom rows stay in their project); that rule is kept, so a claim shown in project B lists only the evidence items B may see.

**Wish 2: `supports` true or false shows false as "counter-evidence"; add a separate `counter` flag; make it precise.** The diagnosis is right: `false` carries no effect, opposite direction, qualification, wrong order, a different mechanism and a species limit, and the code reads `not supports` as counter in every place (`verdict_engine.py:376`). Two independent booleans are the wrong fix, for three reasons. (a) For one atomic claim the pair (true,true) has no meaning, and (false,false) is a real state that the boolean pair would hide: a finding that is background or says only one key event was measured. SciFact-Open found that about 20% (16 of 81) of claims with two or more evidence pairs had both a supporting and a refuting paper, and most of that traced to scope mismatch (a finding about a narrower population), which is a reason to carry a `scope` reason and to split mixed text into two statements. (b) Stance is a relation between a finding and a hypothesis, not a property of the finding: "X rose and Y fell" supports a KER that expects opposite changes and contradicts a KER that expects the same direction. A stored boolean on a reusable statement is therefore wrong the first time it is reused. (c) A third value is needed anyway. So: one enum on the use (supports, contradicts, context) with a reason for contradicts, and the owner's `supports` and `counter` are derived booleans in the API and the exports. At the level of a KER axis or a claim with several papers, both flags can be true, which is the "mixed" the owner wanted, but never on one atomic statement.

**Wish 3: study type is a mess; annotate it so it is guaranteed correct.** The mess is real (section 5, defect 4). Nothing can guarantee correctness; what can be guaranteed is that every value is from a closed list, carries the quoted Methods sentence that justifies it (checked by substring against the cached text, as quotes are today), and says who assigned it and whether it is `auto`, `confirmed`, `disputed` or `unverified`. The literature supports modest ambition: zero-shot LLMs scored macro F1 0.54 to 0.65 on a 14-class study-type task while fine-tuned encoders reached about 0.84, human annotators agreed at kappa 0.55 until the rubric was rewritten (then 0.71), and NLM's own indexers were wrong on about 3% to 5% of RCT tags. So target at least 0.90 agreement on the coarse fields (record type, system), accept that fine design may stay `unverified`, and write the rubric down before labelling.

**Wish 4: refused statements never reused; many votes with accept majority reinstates.** Right, and the code does not do it today (section 5, defect 1). Adjustments. "Many votes" needs numbers (N=5 and two thirds, decision 5). The card's own rule also violates the owner's wish (2 accepts against 1 rejection shows "accepted"), so the card and the gate need one rule, not just the gate. The rule is asymmetric on purpose: acceptance needs no quorum, dispute does. A rejection reason must be required, because a bare rejection cannot be acted on. If the community has fewer than about 8 active reviewers N=5 may rarely be reached, and the administrator override becomes the real route (kept, audited, and visible beside the vote counts).

**Wish 5a: claims and quotes are too long.** Right. Two causes sit in the code: `sentence_end` has no bound and the span is widened to whole sentences (`span_canonical.py`), and `claim` has no length rule. Caveats from the literature: the minimum quote cannot be shorter than a sentence, and results sentences can run to 40 to 60 words (not measured here), so a sentence cap alone will not give short quotes; hence the `key_text` highlight. Over-splitting also hurts (FActScore experts merged 34% of machine-split facts), so the rule is "one event or state with its necessary modifiers", not "split as far as possible". Also, no study isolates quote length against human verification speed in biomedical text; "shorter is faster" is an inference to be measured (section 9).

**Wish 5b: only one paper backs a statement; do better.** Right, and the existing `corroboration_count` is not that: it counts the same passage extracted twice (its own docstring says so). Cautions. A false merge of two claims that differ in species, dose or direction manufactures corroboration. A review that cites a primary paper is not a second observation (Greenberg 2009 documents how citation creates unfounded authority). INDRA's belief engine groups by source database, not by paper, so ten sentences from one paper would each add belief; Ponder must count papers. There is no calibration data for a belief score, so the plan shows a list and a plain count, never a formula.

**Wish 6: no section number and no code with topic letters on the card.** Right and trivial (P1). Adjustment: the section locator and the code are useful on demand (an auditor wants "open in paper at section 4.2", and the code is the citation handle), so they move to the expanded view and a copy button rather than being deleted. The xpath stays in storage and exports.

**One more point.** Statement ids in the new scheme should not encode direction either (the S or C in `PSSBN`), for the same reason as topic and paper type.

---

## 4. Verification done for this plan

I read all six notes in full, then checked the load-bearing claims against `ponder-dev` myself.

| Claim | Where I looked | Result |
|---|---|---|
| Reuse gate reads the stored column; last vote wins | `db.py:2349` (`statuses = ["accepted"] + ...`), `db.py:2538-2560` (`save_validation` updates `grounded_statements.status` and `statement_bank.validation_status` with the latest action) | Confirmed |
| Card uses a different rule | `vote_tally.py:24-31` (accepts > rejects means accepted; equal and non-zero means unresolved); `app.py` `_bank_projection` overwrites `validation_status` with the tally verdict | Confirmed |
| Votes on a reused copy miss the bank row | `app.py:3565-3590` writes `statement_id=req.statement_id`, the copy's uuid; `statement_bank.py:166-172` gives copies a new uuid; `db.py:1885` banks only `origin != 'bank'`, so no bank row has the copy's id and the `UPDATE ... WHERE statement_id=?` matches nothing | Confirmed by reading code; NOT tested against data (no data directory touched) |
| Admin PATCH writes the column unaudited | `admin.py:845-870`: a raw `UPDATE`, no `record_audit` (which other routes in the file call) | Confirmed |
| `supports` split in the verdict engine | `verdict_engine.py:375-378`: `counter = [s for s in selected if not s.supports]` | Confirmed |
| Selection buckets on (axis, supports) | `statement_selection.py:101` | Confirmed |
| Card header shows pmcid, section, code | `StatementCard.tsx:150-169`; tooltip says the code encodes direction, topic and paper type | Confirmed |
| Prompt contract | `prompts.py:1098-1104` ("Set supports=false where the paper contradicts or qualifies"), `1165-1170` (claim "in your own words", `supports`, `study_type`); `assessor.py:1973-1974`, `2147`, `2214-2216`, `2235-2238` | Confirmed |
| Study-type mapping is lossy | `epmc.py:145-156`: clinical trial protocol mapped to clinical trial; scoping review to Narrative review; observational study to "Observational" | Confirmed |
| Scheme is not closed; `ex vivo` has no letter | `vocab/terms.py:232` `closed=False`; `statement_ids.py` `_PAPER_LETTERS` has no ex vivo entry and the fallback has no branch for it, so it returns X | Confirmed |
| The id embeds mutable annotations | `statement_ids.py` `prefix_for`: "PS" + S or C + topic letter + paper letter | Confirmed |
| Export cut | `export/source_licence.py:25` `EXPORT_QUOTE_MAX_CHARS = 240`; `statement_selection.py:157` `QUOTE_WINDOW_CHARS = 240` | Confirmed |
| Embedding model loaded inside a function | `statement_bank.py:139-141` instantiates `SentenceTransformer` in the function body | Appears per call (no cache seen); B says the same |

**Where the notes disagree with the code or with each other.**
1. E says the card uses "majority-of-latest-vote with unresolved on ties" (true) but frames the problem only as gate versus card. The card rule itself also contradicts the owner's wish (a 2-1 accept still reads "accepted"). Added to defect 1.
2. F says the vote-rule fix and UI work need no schema change. The admin override and reason code need two nullable columns, so P2 carries migration 38.
3. F proposes two booleans on the statement; C recommends one enum on a link; B puts stance on the evidence item. I chose the enum on the use (section 6.1), with the reasoning there.
4. D wants per-field method columns on the paper; I use one status, one assigner and one quote for the row (a simplification).
5. C's observation tuple needs the KER's expected sign; neither C nor F confirmed that the KER record holds one.
6. F's step list for ids says the letters are only parsed for display; I confirmed `prefix_for` is the only writer, but did not grep `scripts/` (F also left that open).

---

## 5. Defects on main today, with a minimal fix

| # | Defect | Where | Minimal fix |
|---|---|---|---|
| D1 | A later accept overrides an earlier rejection in the reuse gate. Gate reads the stored last-write column; card reads the tally; they disagree. The card's own majority rule also lets 2 accepts outvote 1 rejection | `db.py:2349`, `2538-2560`; `vote_tally.py:24-31` | Add `verdict(a, r, override)` (section 6.6) to `vote_tally.py`; one function `refresh_bank_status(statement_id)` is the only writer of `validation_status`; the card calls the same function |
| D2 | Votes on a reused copy never reach the bank tally | `app.py:3565-3590`, `db.py:2538`, `statement_bank.py:166-172` | In the validate route, if the copy has `reused_from_statement_id`, also write the vote under the origin id (backfill old votes by that link, with a count report, not silently) |
| D3 | Admin PATCH is unaudited and silently overwritten by the next vote; `resolve-split` writes the column directly | `admin.py:845-870`, `895-935` | Add `statement_bank.admin_override`; PATCH sets it and calls `record_audit`; tally never clears it |
| D4 | `supports=false` stands for several meanings; `not supports` is read as counter everywhere | `assessor.py:2147` (tool description), `prompts.py:1102`, `verdict_engine.py:375-378`, `statement_selection.py:101` | Three-value stance and a reason (P3) |
| D5 | The prompt calls antagonist and blocker passages "NOT support", at most counter-evidence. A blocker that prevents the downstream change supports the link (a rescue experiment); the passage is non-supportive only when it reports a different outcome | `assessor.py:1973-1974`, `2214-2220`, `2235-2238` | Replace those lines with: judge the stance from what changed (see C's worked example 4); remove the equation of opposite perturbation with counter-evidence |
| D6 | Study type lossy and unchecked: protocol becomes trial, scoping review becomes narrative review, "Observational" has no design; EPMC wins even where it says nothing about the system; vocabulary not closed; spelling variants split counts in the verdict engine | `epmc.py:145-156`, `assessor.py:1894-1897`, `terms.py:232` | Closed enum and a per-paper record (P4); until then fix the three mappings |
| D7 | The public id embeds direction, topic and paper type | `statement_ids.py` `prefix_for`; `db.py:2051` `_ensure_public_id` | New ids carry none of them (P3) |
| D8 | Three copies of every statement; validation updates `grounded_statements` and `statement_bank` but not `evaluations.payload`; `get_statements` overlays the column and `get_evaluation` does not | `db.py:1838-1848`, `2084-2102`, `2259-2305`, `2538-2560` | Declare one source of truth per field in the loader (status and votes from tables, text from items); retire legacy writes last (P9) |
| D9 | Prompt renderers cut quotes at 240 characters while the UI shows them whole, so the model rates text the user sees differently | `statement_selection.py:157, 180` | Resolved by the quote cap in P5 |

---

## 6. Target design

### 6.1 The model

```
statement      id, public_id, claim, created_at, legacy_id          topic-free, paper-free
evidence_item  id, statement_id, pmcid, paragraph_index, sentence_start, sentence_end,
               section_xpath, char_start, char_end, quote, key_start, key_end,
               table_ref_json, quote_sha256, context_sha256, quote_offsets, segmenter,
               licence columns (as migration 32), extraction_runs,
               system_override, system_override_quote          one per paper, own verified span
paper          pmcid PK, pmid, doi, record_type, system, design,
               design_status (auto|confirmed|disputed|unverified), design_by,
               design_quote, design_paragraph, checked_at        shared by every project
statement_use  id (= today's GroundedStatement.id), statement_id, evaluation_id, subject_kind,
               subject_id, axis, stance (supports|contradicts|context), counter_reason,
               stance_by (llm|rule|human), stance_status (auto|check|confirmed|legacy),
               stance_basis, ke_end, origin, reused_from_use_id, mechanism_similarity,
               local_status, selected_for_rating, selection_rank, scope_verdict,
               scope_reason, scope_excluded
user_validations   (existing table) + reason_code; keyed to the origin statement
claim_links    (P7) append-only log, section 6.4
```

The owner's flags: `supports = (stance == 'supports')`, `counter = (stance == 'contradicts')`; both false means context. For a KER axis or a claim with several papers, "has supporting" and "has counter" are computed over its uses.

**Conflicts between the notes and the choice made.**

| Conflict | Choice and why |
|---|---|
| (a) Where stance lives: B on the evidence item, C on a statement-to-KER link, F two flags beside `supports` | **On the use row only.** Stance needs a hypothesis, and the hypothesis is the KER, so the use row (statement, evaluation, KER, axis) is the natural home; it is also where selection and scope review already sit. Evidence items under one statement all report the SAME finding (the merge rule requires the same direction), so they need no stance of their own. A paper reporting the opposite finding is a different statement, linked as CONFLICT and shown as "related". This departs from B and F and removes the item-level versus use-level double bookkeeping. Cost: opposite findings are two cards, not one card with two stances. |
| (b) Topic | **Axis on the use**, written at extraction exactly as the key is today (the gather already runs per axis); a reused statement gets a use row per axis it is placed under, default the axis of its source use. Never classified at read time. |
| (c) Public id | **New ids drop direction, topic and paper letters.** One prefix, sequence from the existing `statement_id_seq` (a distinct, unambiguous shape such as `PS-000123`, to be fixed in P3 so it cannot collide with the legacy `PS` + 3 letters + 5 digits). Old ids keep parsing (`parse_public_id`) and resolving. The id is a copy handle, not displayed on the card. |
| (d) Caps | A's numbers: claim at most 25 words and 200 characters; quote one sentence by default, hard cap two contiguous sentences and 400 characters; `key_text` at most 240 characters, a substring of the quote, located by the server; table evidence is one cell as row label, column header and value, each checked against the indexed table. |
| (e) Study type | D's three closed fields, **one row per paper**, per-statement `system_override` with its own quoted sentence only when a paper mixes systems. The one new term is `ex vivo`. The methods catalogue's `m2a_study_type` is a different scheme and is NOT merged (F's warning); the system codes reuse its terms. |
| (f) Votes | E's rule with named constants `MIN_VOTERS_TO_REINSTATE = 5`, `REINSTATE_SHARE = 2/3`; `pending` is a withdrawal, not a vote; admin override audited and shown beside the tally; reason pick-list. C's second, link-level vote table is NOT added: decision 7 gets the same effect with the reason code. |

### 6.2 Claim, quote and key phrase

- **Claim**: one finding (agent, system, endpoint, direction, magnitude if given), at most 25 words, subject first, no leading "this", "it" or "these", names in full; inferred context only in square brackets (at most 8 words, shown lighter). Every digit-bearing token in the claim appears in the quote. If a sentence holds two findings, emit two statements pointing at the same sentence.
- **Quote**: sentence-addressed as now, default one sentence, never widened silently; over the cap the verifier returns it to the model once ("choose the single sentence that carries the value"), then rejects with a reason. The quote is never rewritten; decontextualisation lives in the claim.
- **`key_text`**: the shortest exact phrase carrying the value; stored as offsets; highlighted on the card; metadata only, not part of span identity, so replicate comparison is unchanged.
- **Verification**, in order, all deterministic: length caps, no pronoun start, numbers present in the quote, sentence count, `key_text` is a substring, table cell parts present. Then one batched entailment call per paper (claim against its quote only; result entails, partial, contradicts, unrelated), log-only first (decision 12).

### 6.3 Stance

- The extractor still proposes a stance, now with `stance_basis` (about 10 words naming the observed fact) and, for contradicts, a reason. The prompt states the hypothesis explicitly ("increased X leads to decreased Y") and the rules: context is the default when one end only is measured, when the text is background or the paper calls its own result inconclusive; contradicts only for an observed result, never for a limitation the authors list; "did not find" is `no_effect` only when both ends were measured in the same group.
- **Check**: a blind second pass only for contradicts and for null results (the classes where LLMs are least reliable: LLM stance work reports kappa 0.58 to 0.74 overall and weakest in neutral and middle cases). It sees the quote and the hypothesis but not the first stance; a mismatch sets `stance_status = check` and shows a Check badge. If the 150-statement test misses the bar (section 9), switch to C's observation tuple and derivation rule (decision 4, option B).
- Producers outside the LLM write structured stances directly: `essentiality.py:459` and `subject_extractor.py:210` (`supports = not discordant`) become `contradicts` with `dose_or_incidence` or `no_effect` when discordant.
- Reasons for contradicts: `no_effect`, `opposite_direction`, `order_or_time`, `dose_or_incidence`, `alternative_or_scope`. Mixed findings are split into two statements (female: supports; male: context with a scope note).
- Rating code reads three buckets. Context statements are shown, not rated, with a small fixed cap in the prompt budget, and never enter `n_sources`.

### 6.4 One claim, many papers

- At extraction, after the quote verifies (an unverified claim cannot create or join a statement): (1) same paper and overlapping span: merge, increment `extraction_runs` (today's `_find_corroborating` rule, renamed). (2) Otherwise embed the claim and compare by brute force against all statements (hundreds to a few thousand: exact cosine is milliseconds, no index); take the top 5 above a starting cosine of about 0.60 (a tuning value, not the 0.45 used for KER mechanisms). (3) One LLM judge call per new claim with its candidates, both quotes included because the quote carries the conditions the short claim drops. Verdict per pair: SAME, NARROWER, BROADER, DIFFERENT, CONFLICT, plus a `conditions_match` flag. SAME requires each claim to entail the other including species, system, direction and magnitude. (4) High-confidence SAME with matching conditions and the same direction: auto-link only after decision 3 allows it; until then every SAME goes to a review queue. NARROWER, BROADER and CONFLICT are links, never counted.
- `claim_links` is append-only: item, statement, kind, method (exact_span, llm_judge, human), score, judge model, prompt hash, decided_by, decided_at, undone_at. Undo is one update; a human decision is frozen against later batches; nothing is rewritten by a merge. No automatic transitive closure: a new item is matched against the statement's canonical claim and its items' conditions.
- Display count: "3 papers". Reviews and guidelines are marked secondary from `record_type`. Whether they count as a source is shown, not computed into a rating. Stronger independence rules (reference lists, same dataset, same lab) are P8 and optional.

### 6.5 Study design

Assignment runs once per paper when its full text is first cached, in this order.

1. **Metadata** (deterministic): Europe PMC publication types give record type for RCT, clinical trial, systematic review, meta-analysis, guideline, case report, and editorial-like items (a clinical trial protocol is "Other", a scoping review is a narrative review). "Journal Article" alone means nothing.
2. **Rules** on the full text: cheap cues (randomi[sz]ed with allocation, PRISMA, ARRIVE, CONSORT, STROBE, ethics committee, "cell line", "mice were", docking). They confirm or contradict, they never assign alone.
3. **Model** with a closed enum (a schema ENUM, not a STRING) and the exact Methods or abstract sentence that shows the design plus its paragraph index; checked by substring against the cached text. A failing quote stores UNC with status `unverified`. The model must pick UNC rather than guess.
4. **Status**: agree is `auto`; metadata specific and model different is `disputed`; failed quote is `unverified`. Disputed and unverified go to a short review list with the sentence beside three dropdowns; a click makes it `confirmed`, by a person, and it persists across projects.

Vocabulary (codes are stable, labels may change): record_type PRI, SYS, MAN, NAR, GDL, OTH; system HUM, ANI, EXV, VIT, CHM, SIL, FLD, UNC; design (human and animal only) RCT, NRT, COH, CCS, XSE, CAS, EXA, NA. Species and cell line stay with the subject extraction. Ponder computes no quality score and a design never changes a rating automatically; the summary reports counts ("4 papers: 2 in vitro, 1 controlled animal experiment, 1 human cohort; 1 review") and states absences ("no human evidence").

Old values migrate by D's table and are marked `migrated` or `unverified`, never silently trusted; the old column stays until the gold set passes.

### 6.6 Votes and reuse

```python
MIN_VOTERS_TO_REINSTATE = 5
REINSTATE_SHARE = 2 / 3

def verdict(a, r, override=None):
    if override in ("accepted", "rejected"):
        return override
    n = a + r
    if n == 0:
        return "pending"
    if r == 0 or (n >= MIN_VOTERS_TO_REINSTATE and a / n >= REINSTATE_SHARE):
        return "accepted"
    return "rejected" if r > a else "unresolved"
```

Reusable means `accepted` or `pending`. The latest vote per person counts once; history is append-only (no UNIQUE constraint). `validation_status` stays as a cache written only by `refresh_bank_status`. Votes are global per origin statement; names show only inside the originating project, everyone else sees counts and a plain sentence ("held back: 1 rejection, needs 5 votes at two thirds"); public views carry user ids only and QL-1 sharing stays off. Rejection needs a reason code from a pick-list (`quote_does_not_support`, `wrong_direction`, `wrong_study_type`, `wrong_key_events`, `too_vague`, `other`); accepting needs none. Health check on an admin page, not a gate: Krippendorff's alpha (nominal) with a bootstrap interval, shown only with about 30 statements that have two or more voters. No Dawid-Skene or reviewer weighting (too few votes per item to estimate it; unexplainable to a reviewer whose vote is ignored).

### 6.7 Read-compatible layer (AOP189 and KERs 1198 and 1164 are never rewritten)

- Nothing in the migrations updates an existing `evaluations.payload`, `grounded_statements`, `statement_bank` or `user_validations` row, except the explicit, audited vote backfill in P2 (class b and c, section 8), which never touches protected records' payloads.
- `GroundedStatement` stays as the in-memory "use view". It keeps `consideration_key`, `supports` and `study_type` as plain fields filled by the loader, so `verdict_engine`, `statement_selection`, `evidence_anchors` and the exports see the same object. New optional fields (`stance`, `counter_reason`, `key_text` offsets, evidence list) default to None in old payloads.
- Legacy mapping on read: `supports = true` reads as `supports`; `supports = false` reads as `contradicts` with `stance_status = legacy`. The engine therefore counts exactly what it counts today for protected records, so their ratings and replicate fingerprints do not move.
- Backfill into the new tables (P6) is a separate re-runnable admin step (like `backfill_public_ids`): one statement, one evidence item and one use per legacy row, use id = legacy id, so every stored `statement_ids` list keeps resolving. Rows sharing a `public_id` collapse to one statement with several uses. The protected records are backfilled read-only (inserts into new tables, no updates to old rows).
- Writers write the new tables and, until P9, the legacy rows too, so a code rollback still reads everything. The one-way schema guard (`SchemaVersionTooNew`) means a restored backup under old code is refused; take a backup before each migration.

### 6.8 What changes, by area

| Area | Change |
|---|---|
| Prompts | `prompts.py:1098-1104` and `1165-1170`: claim rule block, `key_text`, stance with basis and reason, `topic_tags` kept; `study_type` removed from the per-statement output and its 13-label block (`prompts.py:1193-1210`, `assessor.py:1994`) moves to the per-paper call. `assessor.py:1973-1995`, `2147`, `2187`, `2214-2220`, `2235-2238` rewritten as in D5. About 150 added tokens against a removed label list, so roughly neutral (estimate) |
| Verification | Deterministic gate, batched entailment, blind stance recheck, design-quote substring check, claim-match judge (6.2 to 6.5) |
| Selection | `statement_selection.py:101` bucket `(axis, stance)`; context has a small fixed cap; after P7 the cap counts papers (decision 15) |
| Rating code | `verdict_engine.py:375-378` split by stance; add `context` and `counter_by_reason` to the context dict; `n_sources` becomes the distinct papers across the evidence items of the supporting uses (today `{s.span.pmcid ...}`); design histogram keyed by codes (`verdict_engine.py:1111`). Ordinal cross-check counts study records and is untouched |
| Exports | `xml_builder.py:432-440` and `aopwiki_xml.py:434-439` emit `stance`, `reason`, derived `supports` and `counter`, and keep `consideration` (the use's axis) because ratings need it; one element per use. Quote licence tier stays per evidence item (`quote_for_release`, 240 characters). `export/release.py:150` reads `grounded_statements.payload` directly and must move to the loader. AOP-Wiki text never enters an evidence item (structure only) |
| Store | Migrations 38 to 41; split-mode wiring for every new statements-side table in `catalogue_map.TABLE_FILE`, `split_db.py` copy and verify lists, `reconcile.py` probes; data dictionary entries for every column (a test fails otherwise) |
| UI | Evidence tab is a flat list, sorted supports, contradicts, context, then by paper count. The card shows: claim (one or two lines); one stance chip ("Supports", "Contradicts: no effect", "Context"); a paper count chip; study chips from the paper record (for example "Primary research, Animal in vivo, Controlled experiment") or an "unverified" mark; vote and reuse chips as now. Expand: one row per paper with PMCID link, section, key phrase highlighted in its sentence, "show neighbouring sentences" (loaded from the indexed paragraph), "open in paper", copy code. No topic, no section number, no code on the collapsed card. Statements database panel loses the Topic column; the rating cards still show their axis because the rating is per axis |

---

## 7. Efficiency

**Calls per paper (estimates, nothing measured; the dominant cost today and after is the full-text reading in the gather loop, which does not change).**

| Step | Before | After |
|---|---|---|
| Statement extraction (claim, quote, stance, study type) | inside the existing gather loop | same loop; study type leaves it, claim rules and stance basis join it |
| Study design | inside the loop, unverified | 1 call per paper EVER (abstract plus Methods, about 2 to 4k tokens in); skipped when metadata is specific (RCT, review, guideline) and the cues agree; cached across projects |
| Claim and quote gate | none | 0 calls, deterministic |
| Entailment | none | 1 batched call per paper, spans only (about 120 tokens per statement), log-only at first |
| Stance recheck | none | 1 batched call per paper, only for contradicts and null results |
| Claim matching | none | 1 call per new statement that has candidates above threshold (up to 5 pairs per call); none when nothing is close |
| Reuse | no call | no call; votes are a query; reuse imports a statement with its items |

Net: one call per new paper plus at most three small batched calls on 400-character spans. Token cost is dominated by quotes, not papers, so the extra calls are cheap. Shorter quotes also shrink the rating prompts (the render cap is 240 characters today). Latency: the extra calls run after extraction in the existing worker pool and are not in the retrieval loop; a few seconds each is the expectation, unmeasured. Measure calls per paper, tokens per paper and wall time on one KER before and after P5 and P7 (M10 below).

**Where deterministic checks replace model calls**: caps, numbers in the quote, pronoun start, `key_text` substring, table cell parts, design-quote substring, exact-span merge, stance rule (if the tuple is adopted), vote verdict, same-subject entity-identifier match when a frame exists.

**When each runs**: at extraction, the gate, stance, design for a new paper and the match. At reuse, nothing beyond the query-time vote verdict. In batch (weekly or on demand), re-match unlinked statements with a looser threshold, clear the "possible same" queue, and re-run when the embedding model, judge model or prompt hash changes; the batch proposes and never undoes a human decision.

**Indexing at Ponder's scale**: no vector index. Store each statement's embedding when it is created (the current bank code loads the model inside a function at `statement_bank.py:139-141`, apparently on every call, so a process-level cache or stored vectors is an easy win) and compare with numpy. Cache judge results by (item id, candidate id, prompt hash).

---

## 8. Phases

Each phase ships alone and must pass the full suite. Next free migration is 38 (27 stays unused). "Gate" is a measured criterion.

| Phase | Scope | Files (approx) | Tests | Migration | Gate to proceed | Rollback | Owner decisions first |
|---|---|---|---|---|---|---|---|
| P1 Cleanup | Remove section, code (kept as hover/copy), topic chip, Topic column and topic grouping; Statements tab becomes a flat list; fields stay in the API | `StatementCard.tsx`, `EvidencePanel.tsx`, `StatementsDatabasePanel.tsx`, `EvaluationPanel.tsx` | adjust `ProjectConsole.test.tsx`, `EvaluationPanel.emptyReason.test.tsx`; 1 to 2 new | none | frontend build and tests pass; owner sees the card | revert PR | none (decision 20 default) |
| P2 Vote rule and reuse gate | `verdict()` and constants in `vote_tally.py`; `refresh_bank_status` as sole writer; gate and card use it; votes on copies written to the origin; admin PATCH and `resolve-split` audited and set `admin_override`; required `reason_code`; dry-run script then audited apply (class b rewrite; class c keep as override) | `db.py`, `statement_bank.py`, `app.py`, `admin.py`, `vote_tally.py` | edit `test_statement_bank`, `test_evidence_bank_sharing`, `test_accounts_e2e`; add the 17-row verdict table, flip scenario, reinstatement, revote, override, copy-vote, privacy, migration fixtures | 38: `statement_bank.admin_override`, `user_validations.reason_code` (nullable, additive) | dry-run report reviewed by owner: counts of classes (a), (b), (c); no row refused before is reusable after | restore backup; columns are additive | 5, 6, 16, 17 have defaults; 7 default B |
| P3 Stance and new id | Enum, reasons, `stance_basis`, `stance_status`; prompt rewrites (D5); blind recheck; engine, selection, exports read stance; derived booleans; legacy read mapping; new id scheme; frozen fixtures regenerated | `evaluation.py`, `verdict_engine.py`, `statement_selection.py`, `statement_ids.py`, `assessor.py`, `prompts.py`, `essentiality.py`, `subject_extractor.py`, exports | `test_verdict_engine` (47), `test_statement_selection`, `test_ponder_identifiers` (keep legacy parse tests), `test_evidence_anchors`; 10 to 12 new | none (payload fields are additive; id prefix row is allocated lazily; check `_next_public_id`) | 150-statement hand label (section 9): kappa at least 0.7 and contradicts precision above 0.9; rating comparison on one corpus shows no unexplained move for legacy records | revert PR (old records read the same) | 1, 2, 4, 10, 13, 14, 21 |
| P4 Study design | `paper` table and closed vocabulary; EPMC mapping fixes; per-paper call with quoted sentence; review list route; per-statement override; migrate by table; card chips | `vocab/terms.py` (+ generated), `epmc.py`, `assessor.py`, `prompts.py`, `statement_ids.py`, `app.py`, `verdict_engine.py`, dictionary | `test_epmc_hardening`, `test_ponder_identifiers`, vocab tests; 5 to 8 new; gold set frozen | 39 (`paper`, split-wired) | 150-paper gold set: record_type and system at least 0.90, every stored quote verifiable, review list clearable in an afternoon | revert PR; old column kept | 8, 9 |
| P5 Short claims and quotes | Prompt rules, deterministic gate, `key_text`, table cell reference, retry once, entailment log-only; measurement script first | `assessor.py`, `span_canonical.py`, `prompts.py`, `statement_selection.py` | `test_golden_spans`, `test_full_paper_extraction`, `test_anthropic_pipeline`; 4 to 6 new; golden fixture regenerated | none | M1 baseline taken first, then targets (section 9) with M8 rejected share under about 15% and M9 rating invariance | revert PR | 11, 12, 19 |
| P6 Additive statement model | `statement`, `evidence_item`, `statement_use`; loader; dual write; admin backfill; wire into `catalogue_map`, `split_db`, `reconcile`; `release.py` through the loader | `db.py`, new `store/statement_model.py`, `catalogue_map.py`, `split_db.py`, `reconcile.py`, `data_dictionary.py`, `DATA_DICTIONARY.md`, `release.py` | split suite (4 files) updated; 15 to 20 new migration, backfill and loader tests | 40 | every reader returns identical objects on a copy of the data; protected records byte-identical in old tables | restore backup (old builds refuse the file) | 1, 2 confirmed; 7 revisited |
| P7 Many papers per statement | Matching (6.4), `claim_links`, review queue, cards list papers, selection by papers | `assessor.py`, `statement_bank.py`, `statement_selection.py`, `evidence_anchors.py`, `StatementCard.tsx`, `EvidencePanel.tsx` | `test_statement_bank`, `test_selection_replay`, `test_evidence_anchors`; 8 to 12 new | 41 (`claim_links`) | 200 labelled pairs: precision of SAME at high confidence; auto-merge stays off unless near 100% | switch matching off by flag; links are an undoable log | 3, 15 |
| P8 Independence (optional) | Reference-list, preprint and dataset edges; same-lab chip | new module, UI | per edge type | 42 (`source_relations`) | owner asks for it | revert | 18 |
| P9 Retire legacy writes (built 2026-12-17) | `statement`, `evidence_item` and `statement_use` are the only statement store. `evaluations.payload` carries no statements (`get_evaluation` loads them); `grounded_statements` and `orphan_statements` are dropped; `statement_bank` is cut to the reuse index (relationship context, cached verdict, admin override, no statement text) and its candidate and listing queries join the use view | `db.py`, `statement_model.py`, `catalogue_map.py`, `reconcile.py`, `admin.py`, `backfill.py`, `release.py`, `prune_to_keep.py` | `test_split_*`, `test_write_order`, `test_reconcile`, `test_statement_model` | 44 | owner starts fresh: no read fallback to the legacy tables | restore backup (old builds refuse the file) | none |

P1 and P2 need no schema change to the statement tables (P2 adds two nullable columns). P3 to P5 meet wishes 1 to 4 and part of 5 with no new statement tables. P6 and P7 are the foundation for "many papers" and the only phases with real data-model risk; each of P3, P5 and P7 can move ratings and needs a before-and-after rating comparison.

---

## 9. Evaluation

One shared labelling sheet (a spreadsheet, one row per statement or paper) serves all protocols: columns statement or paper id (user ids only, no names), quote, claim, hypothesis text, then one column group per protocol (stance and reason; study fields and design sentence; claim-pair label), rater id and timestamp, and an adjudication column. Raters label blind to the system's answer. Who labels: the owner and one other domain reader; adjudicate disagreements together; freeze the adjudicated set and rerun it whenever a prompt, model or mapping changes. The labellers must see the quote, not the model's reasoning.

| Protocol | Sample | Metric and bar |
|---|---|---|
| A. Length and fidelity (existing eval harness, new arm) | stored statements, no new labels; harness arms are configurations (`backend/eval/arms.py`, `frozen.py`, `harness.py`; I read module headers, not the arm API, so registration is unverified) | M1 quote length share above 240, 360, 400 characters (median at most one sentence, 95th percentile at most 400); M2 claim at most 25 words (above 95%); M3 numbers in claim found in quote (100% after the gate); M4 pronoun-initial claims (under 2%); M5 information retained on 60 statements per arm (no drop); M6 bracketed share and length; M7 replicate stability of span and claim; M8 statements per paper and rejected share (review above about 15%); M9 rating invariance by paired concordance delta on the empirical-support and plausibility axes. Add M10 calls, tokens and wall time per paper. Human check: 100 statements per arm, two raters, claim interpretable alone and supported by the span (the AIS two steps), plus atomicity yes or no; a 20-statement timing check, because the literature has no direct number |
| C. Stance | 150 statements (50 per stance, 30 of them nulls) from existing runs, two raters | Cohen kappa at least 0.7 for LLM plus recheck against adjudicated labels, `contradicts` precision above 0.9, kappa per reason; compare LLM only, recheck, and rule |
| D. Study design | 150 papers, at least 15 per stratum plus 20 awkward ones, two labellers on Methods, not abstract only | kappa per field before adjudication; record_type and system at least 0.90 agreement with gold; every stored quote verifies; dispute list small |
| B. Claim matching | about 200 candidate pairs from at least 3 KERs (SAME, RELATED, DIFFERENT) | precision of SAME at high confidence near 100% before auto-merge; recall reported |
| E. Votes | the 17-row verdict table (E section 9) as table-driven tests, plus the tally and storage tests, plus a migration fixture with classes (a), (b), (c) | all pass; Krippendorff's alpha only after about 30 multi-voter statements |

---

## 10. Risks, what could not be verified, legal questions

**Risks.** Ratings move when stance, axis and caps change (compare before and after on one corpus per phase; all rating-quality results in `docs/audit/2026-12-09/` become non-comparable after a prompt change, so change the schema in the same phase as the measurement). Counts of counter-evidence fall for new records because "qualifies" text no longer counts (flag evaluations whose counter bucket changes; do not re-rate silently). Over-tight claims lose dose or species (required-modifier rule, M5). A two-sentence cap may discard design-level reasoning from Discussion sections; that belongs in a narrative summary, not a statement. A bracketed inference is a licence to invent (8-word cap, M6). Three-copy drift if a fourth representation appears (one source of truth per field). Split mode: a new table missing from `TABLE_FILE` fails closed and four split and reconcile test files go red; this is the largest hidden cost. The release export bypasses the model and must move to the loader. Frozen fixtures and golden spans hard-code the flat shape and the topic-in-code prefix and must be regenerated. LLM-judged equivalence is itself fallible and has unknown accuracy on this corpus.

**Not verified.** The reuse-gate and copy-vote defects are confirmed by code reading, not on data (no data directory touched), so the number of affected bank rows is unknown. Baseline claim and quote lengths in the live database were not measured. Whether a KER record already holds an expected sign (needed for C's rule). The eval-arm registration API. Whether `scripts/` uses code letters. The number of active reviewers (decides N). Europe PMC reference-list availability and rate limits (P8 only). Several literature numbers come from summarised pages (list below).

**Access limits of the literature** (from the notes).
- Read as full text, but through summarising fetches, so the final portions were not always returned: Dense X, FActScore (appendices unread), Decontextualization, ERASER, SciFact (full), SciFact-Open (full), ALCE, AIS, Liu et al., Claimify, VeriScore, WiCE (tails unread), Nanopublications 2018. Spot-check numbers against the PDFs before they enter a manuscript.
- Read in full or in part from PDF or page: Smalheiser et al. 2026 (full), OHAT risk-of-bias tool (full), StudyTypeTeller (first 100k characters), GA4GH VA-Spec Evidence Line (page), Wikidata ranking (page), ACMG 2015 (first 100,000 of 157,551 characters), AOP Developers' Handbook 2.8 (first 100,000 of 148,563; Section 4 unread), the INDRA preprint (200,000 of 295,850 characters, belief section not reached) and the INDRA belief source (read through a fetch summary).
- Abstract or search summary only: FEVER, COVID-Fact, CiTO, Micropublications, SEPIO, ECO, GRADE directness, Becker 2015, Evidence Inference 2.0 (its 13.6% figure is VERIFY), eTracer, MultiVerS, SciFact-Open (read in full by C, abstract only by B), SciTail, CLAIMCHECK, the CheckThat! papers, semantic entropy, Dawid-Skene, GLAD, MACE (PDF unreadable), Raykar (listed only), ClinVar review status (reCAPTCHA; secondary summary), Cochrane RCT classifier, RobotReviewer and Trialstreamer figures, weighted CCA, the BMC kappa paper.
- Not retrieved: OBI, MeSH publication types tree, CONSORT, PRISMA, STROBE, ARRIVE, SciRAP, OECD test guidelines, EFSA or ECHA categories, UniProt and GO curation rules, BEL and ECB+ papers, OHAT directness, SEPIO ClinGen profile.
- VERIFY items kept open: the 0.60 retrieval threshold, judge accuracy and the cost of a cheaper judge tier, the `cito:disputes` definition, the SEPIO author list, the "rule of thumb" for alpha quoted in one summary (ignored), and the projection-problem paper's authors (arXiv:2603.24231).
- No study was found that measures LLM stance accuracy for a causal hypothesis between two biological events, or LLM accuracy for in vitro versus in vivo versus human from full text, or quote length against verification speed.

**Questions for counsel.** (1) Under the NC and ND treatment in the licensing file (`DECISIONS_quote_licence.md`), is a `key_text` cut (a meaningful phrase of at most 240 characters) acceptable instead of a 240-character prefix? Until answered, `key_text` is display only (decision 19). (2) Does a claim paraphrase that names inferred context in brackets raise any issue for an ND article? (3) Does reading reference lists of papers held only as metadata (P8) need any licence beyond what is already held for full text? (4) Does storing a paper-level design record and an exact Methods sentence for an ND article differ from storing a quote? (5) Cross-project display of vote counts and reasons stays within the existing privacy rule (names only to project members; QL-1 sharing is off); confirm no reason text that could name a person or a private method leaves the originating project.

---

## 11. References (only items the notes retrieved; access in brackets)

Granularity and attribution
1. Chen T. et al. Dense X Retrieval. arXiv:2312.06648 [full via ar5iv].
2. Min S. et al. FActScore. arXiv:2305.14251 [full, appendices unread].
3. Choi E. et al. Decontextualization. arXiv:2102.05169 [full].
4. DeYoung J. et al. ERASER. arXiv:1911.03429 [full].
5. Wadden D. et al. SciFact. arXiv:2004.14974 [full via ar5iv].
6. Gao T. et al. ALCE. arXiv:2305.14627 [full, last 16k characters unread].
7. Rashkin H. et al. AIS. arXiv:2112.12870 [full, last 69k characters unread].
8. Liu N. F. et al. Verifiability in generative search engines. arXiv:2304.09848 [full].
9. Metropolitansky D., Larson J. Claimify. arXiv:2502.10855 [full, tail unread].
10. Song Y. et al. VeriScore. arXiv:2406.19276 [full, tail unread].
11. Kamoi R. et al. WiCE. arXiv:2303.01432 [full, tail unread].
12. DeYoung J. et al. Evidence Inference 2.0. arXiv:2005.04177 [abstract only].
13. Clark T., Ciccarese P., Goble C. Micropublications. J Biomed Semantics 5:28 (2014), doi 10.1186/2041-1480-5-28 [abstract and summaries].
14. Groth P., Gibson A., Velterop J. The anatomy of a nanopublication. Inf Serv Use 30:51-56 (2010) [metadata only]; nanopub.net guidelines [read]; Kuhn T. et al. Nanopublications, arXiv:1809.06532 [full via ar5iv].
15. eTracer, arXiv:2601.03669 [abstract]; arXiv:2501.18265 [snippet].

Claim identity and independence
16. Gyori B. M. et al. INDRA. Mol Syst Biol 13:954 (2017), bioRxiv 10.1101/119834 [200,000 of 295,850 characters]; INDRA belief source and docs [summary of code].
17. Wadden D. et al. MultiVerS, arXiv:2112.01640 [abstract]; SciFact-Open, arXiv:2210.13777 [full per C, abstract per B].
18. Khot T., Sabharwal A., Clark P. SciTaiL. AAAI 2018 [abstract page]; Ou et al. CLAIMCHECK, arXiv:2503.21717 [abstract].
19. Kuhn T., Gal Y., Farquhar S. Semantic uncertainty, arXiv:2302.09664 [summary]; CheckThat! 2025, arXiv:2508.17402 and 2509.11496 [summaries].
20. Greenberg S. A. How citation distortions create unfounded authority. BMJ 339:b2680 (2009) [record and summary]; weighted CCA, PMC12527530 and PMC12873615 [summaries].
21. SEPIO and ECO (obofoundry.org/ontology/sepio) [summaries]; Giglio M. et al. ECO, NAR 47:D1186 (2019) [summary].

Stance
22. Thorne J. et al. FEVER. arXiv:1803.05355 [abstract]; Saakyan A. et al. COVID-Fact, arXiv:2106.03794 [summary].
23. Shotton D. CiTO. J Biomed Semantics 1(Suppl 1):S6 (2010) [summary]; GA4GH VA-Spec Evidence Line v1.0 [page read].
24. Guyatt G. H. et al. GRADE 8, J Clin Epidemiol 64:1303 (2011) [summary]; Becker R. A. et al. Regul Toxicol Pharmacol 72:514 (2015) [summary]; AOP Developers' Handbook 2.8, aopwiki.org/handbooks/6 [first 100,000 of 148,563 characters]; OECD Users' Handbook ENV/JM/MONO(2016)12 [not read].
25. LLM-assisted stance detection in scientific discourse, arXiv:2606.15566 [page read; kappa 0.735 from a summary]; the projection problem in stance annotation, arXiv:2603.24231 [page read; authors not recorded].

Study design
26. Smalheiser N. R. et al. Indexing of publication types and study designs, arXiv:2601.18616 [full PDF].
27. Doneva S. E. et al. StudyTypeTeller. Res Synth Methods 16(6):1005 (2025), doi 10.1017/rsm.2025.10031 [first 100k characters].
28. NTP OHAT Risk of Bias Rating Tool, January 2015 [full PDF].
29. Thomas J. et al. RCT classifier, J Clin Epidemiol 2021 [summary]; Marshall I. J. et al. Trialstreamer, JAMIA 2020 [summary]; Menke J. D. et al., medRxiv 10.1101/2025.04.23.25326300 [summary]; Wilson P., J Med Libr Assoc 113:318 (2025) [cited in ref 26]; Klimisch, ToxRTool, CRED [summaries].

Votes
30. Dawid A. P., Skene A. M. Applied Statistics 28:20 (1979) [abstract]; Whitehill J. et al. NIPS 2009 [abstract]; Hovy D. et al. MACE, NAACL 2013 [landing page]; Raykar V. C. et al. JMLR 11 [listed only].
31. Wilson and Jeffreys intervals (Wikipedia, read); Richards S. et al. ACMG/AMP 2015, PMC4544753 [first 100,000 of 157,551 characters]; ClinVar review status [inaccessible; summary]; Wikidata Help:Ranking [read]; nanopub-users retraction thread [summary]; Fleiss and Krippendorff (Wikipedia, BMC Med Res Methodol 2016) [summaries].

## Appendix: the six research notes

| Note | Path |
|---|---|
| A. Granularity: short, atomic, verifiable statements | `/home/ladeira/stmt_research/A_granularity.md` |
| B. Claim identity: one claim, N independent sources | `/home/ladeira/stmt_research/B_claim_identity.md` |
| C. Stance: supports, counter, context | `/home/ladeira/stmt_research/C_stance.md` |
| D. Study type: a closed, verifiable annotation | `/home/ladeira/stmt_research/D_study_type.md` |
| E. Votes to reuse status | `/home/ladeira/stmt_research/E_votes_reuse.md` |
| F. Code map and impact analysis | `/home/ladeira/stmt_research/F_code_map.md` |
