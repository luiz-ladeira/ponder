# Decisions

Design decisions taken for Ponder, with the reasoning that produced them. A
decision is recorded here when it changes what the software claims, not merely
how it is built: anyone reading an assessment should be able to find out why it
says what it says.

Each entry states the decision, what it replaced, and what would have to be true
for it to be revisited.

---

## D-01 — The confidence indicator never exceeds its anchor
*2026-10-22*

**Decision.** In the roll-up matrix (`verdict_engine._WOE_MATRIX`), biological
plausibility **Low** with empirical support **High** now yields **Low**. It
previously yielded Moderate.

**Why.** The indicator is anchored on biological plausibility, which the OECD
Handbook describes as the most influential consideration in assessing confidence.
A cell that returns Moderate when plausibility is Low puts the indicator one
level above its own anchor, which cannot be defended against the Low
plausibility descriptor: an assessor reading "the relationship is not plausible
on current biological understanding" alongside a Moderate confidence call sees a
contradiction, and is right to.

**What is not lost.** Strong observed concordance under a Low plausibility call
is not discarded — the empirical support rating is reported unmodified beside
the indicator, and the study-record table shows the concordance it rests on. The
indicator is a convenience that integrates two of the axes; it is not the result,
and the three axis calls remain the headline.

**Revisit if.** The Handbook's own guidance changes on the relative influence of
the considerations, or a worked case shows a relationship where Low plausibility
with High concordance should read as better than Low overall. The matrix figure
and this document must be updated together with the code.

---

## D-02 — The count anchor applies to empirical support only
*2026-10-22*

**Decision.** `ordinal_cross_check` now runs on empirical support alone, and
counts the unit that axis's descriptors actually name: distinct stressors for
which a dependent change was measured in **both** key events, within the
relationship's authored applicability domain. Biological plausibility and
quantitative understanding get no count anchor at all.

**Why.** Of the three axes, only the empirical-support descriptors contain a
quantity — "multiple studies" against "a small number of specific stressors"
against "limited or no studies". The biological-plausibility descriptors concern
the extent of documentation and its acceptance; the quantitative-understanding
descriptors concern predictive precision and domain coverage. Nothing in either
is counted, so a count cannot anchor them: doing so was a category error, and in
practice it read High on any run that produced statements from three papers,
making every disagreement uninformative.

The old unit was also wrong on empirical support itself. It counted distinct
PMCIDs with any grounded statement, so a paper that measured only one of the two
key events counted the same as a study that measured both under a defined
stressor.

**Still advisory.** The anchor never sets a rating. It is reported as a
disagreement when it differs from the model's call, and nothing else.

**Revisit if.** The counting unit proves unobtainable on relationships whose
literature does not yield study records, in which case the anchor should be
withheld rather than recomputed on a looser unit.

---

## D-03 — The evidence base is characterised in its own call, not graded
*2026-10-22, revised the same day*

**Decision.** Each rated axis carries an `EvidenceAppraisal`, produced by a model
call separate from the rating call. It characterises the evidence base — what it
consists of, which studies carry it, how they were designed, what it can and
cannot support — and classifies it as **direct**, **indirect**, **mixed** or
**none** per Annex 1 footnote 3. It returns no grade and no rating. The
distinct-source count is still reported, unchanged, beside it.

**Why there is no grade.** The first implementation returned a
Sufficient / Limited / Insufficient judgement. That was withdrawn on reading
Annex 1 again: the Handbook's unit is a call plus its rationale — a defining
question, three descriptors, a "Rationale:" line, with footnote 4 requiring
separate rationales per relationship — and it defines no second scale anywhere.
A parallel grade beside a High/Moderate/Low rating is read as a competing
verdict, and nothing in the Handbook authorises one.

**Why this shape instead.** Two things in Annex 1 are exactly what an appraisal
is for. Footnote 3 distinguishes direct evidence — "specifically designed
experiments to consider the relevant element" — from indirect evidence inferred
from studies designed for other ends; that is a statement about the kind of
evidence, not its amount, and it is what a reviewer needs in order to read a
rating. Footnote 2 warns that the High/Moderate/Low guidance "draws on limited
current experience", which invites explicit reasoning about descriptor fit rather
than mechanical bucketing. The characterisation supplies the material the
Handbook expects a rationale to be built from.

**What it replaced.** `evidence_confidence` was published under a rubric claiming
multiple independent sources, consistent with each other, at low risk of bias —
while being computed as nothing more than a count of distinct PMCIDs, so three
reviews of the same primary studies read as High. Two repairs were available:
compute an independence-adjusted cluster count, which needs author, cohort and
citation data the pipeline does not hold; or delete the rubric and publish a bare
number, which abandons the question the axis exists to answer. This answers it
with reasoning over the evidence instead of arithmetic over it, and keeps the
count visible so a reader can see what the characterisation was given.

**Why a separate call.** A characterisation written by the call that chose the
rating is a justification of that rating, not an independent reading of the
evidence — precisely the thing a reviewer most needs. The cost is one extra model
call per rated axis, and the possibility that the characterisation and the rating
sit awkwardly together. That tension is informative and is shown rather than
reconciled.

**Never load-bearing.** It sets no rating, and an absent appraisal (no client,
failed call) is reported as absent rather than substituted with the count.

## D-04 — MeSH expansion removed, not repaired
*2026-10-22*

**Decision.** `epmc._mesh_expand` and the `mesh_expand` parameter are deleted.
The evidence-collection-strategy topic no longer reports synonym expansion, and
the documentation no longer describes it.

**Why.** The function never worked. Its per-identifier lookup loop ran after the
HTTP client context had closed, so every call raised, the exception was swallowed
by a bare `except`, and it returned an empty list — while the strategy topic and
the docs both reported expansion as applied. Every assessment ever produced was
therefore run without it.

Repairing it would have changed the retrieved corpus, making results before and
after incomparable, in exchange for a feature no assessment has ever depended on.
Removing it makes the search exactly what the query says it is.

**Revisit if.** A worked case shows that author vocabulary and literature
vocabulary diverge enough to lose relevant papers. Expansion would then be
reintroduced as an explicit, reported step — with the synonyms it contributed
recorded on the run, so the claim can be checked.

---

## Open — the agreement study
*Carried in the roadmap, not yet scheduled*

Sizing for an agreement study against authored AOP-Wiki calls came out at roughly
100 relationships per axis for a usable interval. It is deliberately not
scheduled yet. Two cautions belong with it whenever it is: agreement on Low — the
floor of the scale — is nearly uninformative, so the sample must be stratified to
include authored Moderate and High calls; and inter-expert agreement on these
judgements is itself modest, so a Ponder-versus-wiki kappa at the human ceiling
is a pass, not a disappointment.

---

## D-05 — The indicator abstains when the empirical axis abstains
*2026-10-22*

**Decision.** Empirical support = Not Specified no longer shares the matrix's Low
column. It returns **Not Specified** for the indicator, whatever the plausibility
call, as a guardrail applied before the matrix is consulted.

**Why.** "No admissible empirical evidence was found" and "the empirical evidence
is weak" are different claims about the world, and collapsing them let the
indicator report Moderate over an axis that had abstained — asserting a
confidence no evidence supported. With the Low plausibility row now capped
(D-01), this was the remaining place where the indicator could stand on an
absence.

**What the reader sees instead.** The axis's `empty_reason` states which absence
it was: no open-access full text indexed at all, no retrieval attributed to the
axis, or retrieval that found nothing meeting the grounding requirement. That
distinction is the informative part, and it survives where a Moderate indicator
would have buried it.

**Cost.** Relationships with strong mechanistic documentation and no retrievable
concordance studies now show Not Specified rather than Moderate. That is the
intended reading: the plausibility rating still says High on its own line, and
the indicator declines to turn documentation alone into confidence.

**Revisit if.** A worked case shows an abstaining empirical axis that should
still support a graded indicator — most plausibly where the authored relationship
is itself mechanistic-only and no empirical study could exist.

---

## D-06 — The count-derived confidence band is withdrawn
*2026-10-22*

**Decision.** `evidence_confidence` — the High / Moderate / Low band derived from
the distinct-source count alone — is no longer displayed or exported. The count
itself is reported, and the characterisation of the evidence base (D-03) carries
the qualitative reading. The field stays on the model so evaluations written
before this still load.

**Why.** The band printed the same four words as the rating, immediately beside
it, over a value computed from nothing but a count of distinct PMCIDs. That is
the defect that retired the appraisal's own grade earlier the same day, and the
band was the larger instance of it: a reader seeing "Empirical support: Low ·
High" has no way to know that the second word is a source count and the first is
a reasoned descriptor match. The Handbook's unit is a call plus its rationale and
defines no second scale, so there was nothing the band could be aligned to.

**What replaces it.** In the reports and the XML export, the distinct-source
count and the direct/indirect characterisation. In the interface, the count with
a note that it tests neither independence, consistency nor risk of bias, beside
the characterisation.

**Revisit if.** An independence-adjusted cluster count is ever built (it needs
author, cohort and citation data the pipeline does not hold). A band over *that*
would mean what the withdrawn rubric claimed.

---

## D-07 — The applicability topics rate the relationship, not the measurement
*2026-10-22*

**Decision.** The three applicability axes now use the Handbook's KER-level
descriptors (§3D, p.27 l.1055 – p.28 l.1068) instead of the Key-Event descriptors
(p.23 ll.865-877) the prompt library had been using under a §3D label. The
Key-Event text is retained as `KE_APPLICABILITY_DESCRIPTORS` for KE-level work.
The §3D structure / function / regulation questions are quoted in the prompt, and
the per-group study records are passed in.

**Why.** The two rubrics ask different questions. The KE call is whether a
*measurement* can be made in a group; the KER call is whether the *relationship*
is conserved in it — which is why its High cell requires "evidence of temporal,
dose-response, and/or incidence concordance between the two KEs for the group in
question". Ponder was asking the measurement question, and then explicitly
forbidding the concordance evidence the correct High cell requires ("applicability
is … NOT about causal dose-response / temporal / incidence concordance … Do not
conflate them"). No group could reach the real High bar, and the roll-up topic —
which already encoded structure, function and regulation correctly — was
synthesising three tables that had answered a different question.

**Cost.** Groups previously placed at High on repeated measurement of a key event
will now be Moderate unless concordance has been observed in that group. That is
the intended reading.

**Revisit if.** A future Handbook version merges the two rubrics, or KE-level
assessment is added to Ponder and the two need to coexist in one interface.

---

## D-08 — A run must spend a disconfirming-search budget before it concludes
*2026-10-22*

**Decision.** The evidence gather no longer terminates on supporting statements
alone. Each rated axis must additionally hold an admitted counter statement or
have issued its disconfirming-query budget (`_COUNTER_QUERY_BUDGET = 2`). When
support saturates with the obligation outstanding, the loop tells the model which
axes still owe a disconfirming search and what would count as one. The per-axis
counter-query count is recorded on the run.

**Why.** The loop exited as soon as support reached target on all three axes, so
counter-evidence was only ever found incidentally, and the counter-query
telemetry would have read zero by construction — a property of the loop reported
as a property of the literature. Annex 1's Moderate and Low cells both turn on
inconsistency; an instrument that can only saturate on confirmation cannot
populate them.

**Cost.** Two to six additional retrieval calls per run, and more runs that
surface an inconsistency. "Searched for and found none" is now distinguishable
from "never searched", which is the point.

**Revisit if.** Measured on real KERs the budget proves either wasteful (counter
queries that never admit anything on well-established mechanisms) or too small.

---

## D-09 — Study design travels with each statement
*2026-10-22*

**Decision.** Both evidence renderers now carry `study_type` on every rendered
statement, for the rating prompts and for the appraisal.

**Why.** The appraisal prompt instructs that study design matters in both
directions and asks which studies carry the evidence and how they were designed,
while the renderers emitted citation, claim and quote only and the designs
arrived as an aggregate histogram. The model could see that an in vivo study
existed but not which citation it was, so the instruction was unexecutable.

**Revisit if.** Never; this is a defect fix. The open question it leaves is
whether the publication-type filter should differ per axis, which is a separate
decision.

---

## D-10 — Quantitative understanding is assessed before empirical support
*2026-10-22*

**Decision.** The rated axes no longer all run in parallel. Biological
plausibility and quantitative understanding run first, then empirical support runs
with the quantitative rating and narrative supplied as context.

**Why.** Annex 1, footnote b: information from the Quantitative Understanding
section "should be considered as part of the overall weight of evidence evaluation
of the concordance of empirical observations". A call that has not seen the
quantitative findings cannot do that.

**Cost.** One lost parallel slot on a three-call stage. The empirical prompt is
told explicitly not to restate the quantitative rating and not to treat a model as
a substitute for co-measurement.

---

## D-11 — Concordance requires the same experimental arm
*2026-10-22*

**Decision.** `StudyEvidenceRecord` gains `up_arm`, `dn_arm` and `n_subjects`,
extracted as the paper names them and never inferred. `dependent_change_in_both`
is now true only when both events changed in the same arm; both-changed records
whose arms cannot be matched are `concordance_unit() == "undetermined"` and are
counted and reported separately.

**Why.** The predicate was `up_effect and dn_effect` on one record, so a paper
reporting an upstream change in one experiment and a downstream change in another
satisfied the Handbook's unit. With the count anchor restricted to this unit
(D-02), that defect became load-bearing.

**Cost.** The in-domain concordance count will fall on real runs, and the anchor
will disagree with the model's rating more often. Both are the intended effect:
the count now measures what the descriptors describe.

---

## D-12 — Each axis that needs its own corpus gets its own retrieval pass
*2026-10-22*

**Decision.** `build_topic_queries()` is wired into the live `/evaluate` path and
emits a pass ONLY for the axes whose evidence the mechanism query cannot retrieve:
the three applicability axes and empirical support. Prose, synthesis and
structural topics carry no retrieval hint at all. Every secondary pass — the axis
passes and the date-relaxed plausibility pass — is reserved a share of the
full-text budget (25% and 20%) instead of being appended behind the main pool.
Title/abstract screening (`screen_articles_for_relevance`) is wired as the PRISMA
screening step over the main pool, and its exclusions are recorded in the funnel.

**Why.** Three defects of one kind. The per-axis query helpers were built, tested,
exported and documented in the present tense, and had no production caller — the
same shape as the MeSH claim (D-04). The search prompt is instructed to discard
species, sex and life-stage scoping, which is right for a reusable mechanistic
module but left three axes filling their tables from a corpus never searched for
them. And `screen_articles_for_relevance` was called only by a test that
documented it as the PRISMA screening step, which is false assurance about the
one diagram claiming to show how papers were excluded.

Axis-pass sources bypass screening by design: they were retrieved for a declared
purpose ("in which groups has this been shown?") that the screening prompt does
not ask about, so screening them against "direct evidence of the causal link"
would discard exactly what they were fetched for.

**Cost.** Two to four additional Europe PMC searches per run, one additional LLM
call when the main pool exceeds twice the full-text target, and a smaller share of
the full-text budget for the main pool.

**Revisit if.** The reserved shares prove wrong once runs report how many sources
from each pass actually reached extraction.

---

## D-11 — A non-adjacent relationship is assessed and marked, not rated under a borrowed rubric
*2026-12-01 — PROVISIONAL, awaiting the project owner (roadmap A-11)*

**Decision.** When an AOP declares a relationship non-adjacent, Ponder assesses
it with the same KER engine it uses for an adjacent one, and MARKS it: the link
carries a caveat, and that caveat is rendered on the AOP page, in the Markdown
report and in the XML export beside the relationship it concerns. The behaviour
is configurable through `PONDER_NON_ADJACENT_POLICY`, whose other value is
`skip`; the default is `assess_with_caveat`.

**Why this is provisional.** A non-adjacent relationship has one or more key
events between its endpoints, so its empirical support is indirect by
construction: a study showing the upstream and downstream events changing
together is not evidence of a direct step, because there is no direct step. The
Handbook's empirical-support descriptors are written for a relationship whose two
events are measured in the same experiment. Whether a non-adjacent relationship
should be rated under those descriptors at all, rated under modified ones, or
carried without an empirical rating is a question about what Ponder claims, and
it is the owner's to settle.

**What the default avoids.** Rating it silently under the adjacent rubric would
publish a confidence call the rubric does not support. Refusing to assess it
would hide a relationship AOP-Wiki declares and leave the pathway with a gap no
reader could see. Assessing and marking does neither, and leaves the record
correctable: when a policy is adopted, the caveat is what has to change.

**Revisit when.** The owner decides. Until then every non-adjacent relationship
in every AOP carries the caveat, and
`backend.agent.aop_orchestrator.NON_ADJACENT_CAVEAT` is the single text to edit.

---

## D-12 — Essentiality is one call for the whole AOP, and the per-key-event table carries no rating
*2026-12-01 (roadmap A-01)*

**Decision.** The essentiality block holds exactly one `ConfidenceLevel`, one
rationale and one uncertainties narrative for the entire AOP, plus per-key-event
evidence rows that carry **no rating field of any kind**. An earlier expansion
plan declared `ke_essentiality: list[ConsiderationResult]` — a rating plus
narrative per key event — and registered essentiality as rated per key event.
That is declined.

**Why.** Handbook §4B: "Based on the assembled evidence on essentiality for the
KEs, confidence in the supporting data on essentiality is considered for the
entire AOP, including KERs and KEs." Annex 1 footnote 5 is explicit that the
per-key-event evidence is gathered separately but the confidence call is not:
"delineation of the degree of confidence is based on consideration of evidence
for all of the KEs within the AOP and therefore, only one rationale is required".
The Annex 1 item-2 table has a single AOP-level cell, and the XSD agrees —
`aop/overall-assessment/key-event-essentiality-summary` is one string.

**How it is held.** Structurally, not by convention:
`backend.models.aop.KeEssentialityEvidence` has no rating field, and
`tests/unit/test_aop_layer.py::test_no_per_key_event_rating_field_exists` walks
the model and fails if one is added. The exported evidence table has no
confidence column for the same reason.

**Revisit if.** A future Handbook edition moves the call to the key-event level.
The rubric constants in `backend.assessment.essentiality` and this entry must be
updated together.

---

## D-13 — No rolled-up AOP-level High/Moderate/Low
*2026-12-01 (roadmap A-03)*

**Decision.** `aop_weight_of_evidence` is an UNRATED synthesis topic producing a
narrative keyed to `overall-assessment/weight-of-evidence-summary`. Essentiality
is the only rated AOP topic. The synthesis agent discards any aggregate rating a
model returns for an unrated section, and records that it did.

**Why.** Handbook §4 states that its purpose is not to reproduce or reiterate the
component assessments: the confidence calls stay separate and are integrated
through a holistic narrative. An AOP-level roll-up would repeat, one layer up,
the error the KER-level roll-up was corrected for (D-01, D-06): a single letter
standing in front of the assessments it was derived from, read as if it were
itself a finding.

**Revisit if.** The Handbook introduces an AOP-level confidence call. Until then
the AOP page reports each relationship's ratings as the facts they are, and
reasons in prose about what the pattern of them means.

## D-26 — The third-party scope, and what it binds
*2026-12-11 · NH-26 · data-steward lane (7F, 7G, 7H)*

**Decision.** Ponder's relationship to the AOP Knowledge Base is a read-through-
public-interfaces relationship, and the seven principles of the revised plan's
§3 are recorded here as binding on the work, not as guidance. The items each
principle binds, as the plan states them:

| § | Principle | Items it binds |
|---|---|---|
| 3.1 | Public interfaces only, through one adapter | NA-19, NR-01, NA-25 |
| 3.2 | Source, release, checksum, retrieval time and status on every derived field | NA-20, NA-21, NF-04, NM-03 (`source_record`), NM-06 (`wiki_span`) |
| 3.3 | Two status systems, never merged: `wiki_status` and `ponder_status` | NA-21, NM-10 (the authority ladder keeps `aopwiki_authoritative` distinct from every `ponder_*` value) |
| 3.4 | AI output is not authoritative | NH-22, NA-23, NM-06, NM-10, NO-07 |
| 3.5 | Exports are proposals for human submission; Ponder never writes to AOP-Wiki | NA-22, NF-06, NF-08 |
| 3.6 | No Core functions in Ponder | the catalogue carries no review workflow and no endorsement state; NM-08 keeps it out of weight-of-evidence |
| 3.7 | Ready for 3.0 and EMOD | NA-19, NA-24, NM-03, NA-25 |

**OD-12 is closed, answered B: federation is ruled out** for this release. The
consequence for 7H is recorded rather than left implicit. Federation readiness as
a goal is withdrawn; what survives, and is built, is **adapter hygiene**: the
`KnowledgeSource` protocol now has two implementations — the AOP-Wiki 2.x adapter
and an EMOD-shaped stub — and one contract suite runs against both
(`tests/unit/test_knowledge_source_contract.py`, NA-25).

**What that suite found on its first run**, which is the argument for keeping it:
three defects in the 2.x adapter that had been invisible while it was the only
implementation. Relationships came back with both endpoint ids empty, because the
adapter read `upstream_ke` (a field of an evaluation record) instead of
`upstream_ke_id` (the field the structure has). AOPs came back with empty
membership, because `key_event_ids` holds `(id, role)` pairs and the adapter took
`.id` off each pair. And a missing entity was reported as an availability error
after a network attempt, because the adapter did not ask the pinned snapshot
whether it held the id before falling through to the live feed.

**Why a decision and not a note.** Federation being ruled out could be read as
"7H is cancelled", and the EMOD alignment with it. It is not: §3.7 binds the
adapter, the crosswalk and the EMOD-aligned catalogue regardless, and those three
are what turn a 3.0 migration into mapping work. A decision recorded now is what
stops the alignment being re-litigated as scope creep later.

**Revisit if.** OD-12 is reopened, or the Core publishes an EMOD release whose
class names differ from the ones pinned at
`tests/fixtures/emod/emod_names.json`. The pinned inventory is what the schema
test compares against, and a Core release is the event that should change it.

---

---

## D-27 — Any approved user creates projects; custom items are private by default
*2026-12-15 · project console plan, steps 1 to 7*

**Decision.**

1. **Reverses OD-02.** Any approved user may create a project and becomes its owner. Roles stay per project
   (full access, curator, read only). The owner, or a tool administrator, edits the project and may transfer
   ownership; both are audited.
2. **Supersedes NP-07 and OD-P2-05 for custom entities.** A custom KE, KER or AOP, and the statements
   extracted for it, are private to their project by default. They never enter the Evidence bank and are never
   placed in a second project unless a member with full access explicitly shares them. Evidence mined for
   AOP-Wiki entities keeps the NP-07 rule. Custom items get Ponder ids (PK, PR, PA), never ids derived from
   titles; older stored ids stay valid through `entity_aliases`.
3. **Sharing vocabulary.** A project, assessment or custom item is `private` (project members only) or
   `platform` (every approved user, read only). Only full-access members change it, and moving to a wider
   level is never implicit. `public` is a read-only, anonymised demo project and only a tool administrator can
   set it. Anonymous (no sign-in) reading of a public project is not enabled; signed-in non-members can read it.
4. **Annotations** means three things, all read by the next reassessment: ontology-term annotations (suggested
   by a script, chosen from a fixed ontology list, stored with who made them), rating overrides, and free-text
   notes. Notes and terms are visible to project members only. Note text reaches a prompt only as quoted data,
   never as instructions.

**Why a decision.** Who may create projects, and what leaves a project, change what a reader may assume about
an assessment's provenance and about where their own work can end up.

**Revisit if.** Project creation needs to be limited again, or a project has to publish custom items to the
Evidence bank (it would then need its own explicit, audited step).

---
