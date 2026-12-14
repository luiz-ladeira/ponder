# Ponder: explanations for the open decisions

Written 2026-12-10 in answer to the questions you left in the decision register. Each section ends
with the options as they now stand. Where your own run records settle a question, the evidence is
from `test_runs/` on your machine: 21 records, 4 KERs, 5 or 6 replicate runs each.

---

## 1. D-06 · The private standard-library call in `scripts/ponder.py`

### What the code does

`doctor` probes five hosts over TLS. When a handshake **fails** verification, CPython does not hand
back the peer certificate: `getpeercert()` returns an empty dict. So at the exact moment the operator
most needs to know *who signed this* and *when it expired*, the normal API gives nothing.

Those two facts are what separate the two diagnoses the tool exists to tell apart:

- an antivirus or corporate proxy re-signing traffic, where the issuer is "Avast Web/Mail Shield" and
  the dates are fine, which the operator fixes by trusting a CA;
- a genuinely expired server certificate, like `*.aopwiki.org` on 2026-12-09, which the operator
  cannot fix at all and must route around with `AOPWIKI_DUMP_PATH`.

So `_read_certificate_without_verifying` opens a **second** socket with `check_hostname=False` and
`verify_mode=CERT_NONE`, reads the certificate, and discards it. No request is sent over that socket,
no data is exchanged, and the probe still fails. The function's docstring says exactly this.

That second socket returns the certificate as raw DER bytes. To turn DER into fields, the standard
library offers exactly one parser, `ssl._ssl._test_decode_cert`, and it is private: a leading
underscore, no API guarantee, written for CPython's own test suite, and it takes a PEM **file path**
rather than bytes. The code therefore writes a temporary PEM, calls it, deletes the file, and wraps
the whole thing so that any failure degrades the report to "unreadable" instead of breaking the probe.

### What the risks actually are

1. **Maintenance, not security.** A private function can change signature or disappear in any CPython
   release with no deprecation cycle. The wrapper means that would downgrade one line of the report.
2. **The unverified socket is the real review item.** It is a deliberate, documented exception to
   "never connect without verification". It is safe as written because nothing is sent and nothing is
   returned to a caller that could act on it. The hazard is future reuse: someone later calls that
   helper from a data path.
3. **The temporary file** holds a server's public certificate, which is public by construction.

### A fourth option your other answers have opened

NA-01 and NA-03 specify a standard-library-only script, which is why the private call exists. But you
answered **OD-05 as A: `cryptography` may be installed.** That library has a public, supported DER
parser, `x509.load_der_x509_certificate`. If `doctor` may import it, the private call and the
temporary file both disappear and only the documented unverified read remains for review.

The cost is that `doctor` stops being runnable on a bare interpreter, which matters because `doctor`
is the thing you run *when the environment is broken*. A middle route is to try `cryptography` and
fall back to printing a fingerprint only.

### Options

- **A.** Accept the private call as written, wrapped, with the docstring.
- **B.** Reject it; the report loses issuer and expiry and keeps only "handshake failed".
- **C.** Send it to `security-reviewer` for a verdict before NA-03 is applied *(your current answer)*.
- **D.** Use `cryptography` for the parse, since OD-05 permits it, and keep only the unverified read
  for review. *(New, and my recommendation: it removes two of the three concerns outright.)*

---

## 2. OD-14 · "We do not access AOP-Wiki from their server. How will it fork?"

You are right that nothing is written to AOP-Wiki, and "fork" here is not a git word and not a
network operation. It is about **identity inside PonderDB**.

Ponder ingests the quarterly XML snapshot. Entities arrive carrying AOP-Wiki identity: a GUID, and a
numeric id such as `Event:142` or `Relationship:324`. A user then edits one in Ponder, say correcting
a KE title, rewriting a KER description, or attaching an annotation. Two behaviours are possible.

**Without forking,** the edit overwrites the ingested row. Two things follow. The next snapshot
re-ingest either silently reverts the edit or collides with it, and nothing records which happened.
And any export still carries GUID and id of `Event:142`, so a file leaves Ponder claiming to be an
AOP-Wiki record while containing text AOP-Wiki never published.

**With forking,** the edit creates a *new local entity* with its own Ponder identifier and
`derived_from=<wiki id>`, and the ingested copy is never touched. The export then carries a new GUID,
`source=Other`, and the vendor note "proposed revision of Event N (snapshot X)". That is NH-11's
action, and its acceptance test is simply "the ingested structure stays byte-identical".

Two things make this close to forced rather than optional. Principle 2 of the compliance layer says
every piece of AOP-Wiki-derived content shows its source, release and status per field; an edited row
that keeps the wiki identity cannot honour that. Principle 5 says exports are proposals for human
submission; a proposal that impersonates the record it proposes to change is the one thing the
Sustainability Plan is most concerned about.

The connection to your OD-12 answer: you want unique Ponder identifiers minted with the same logic as
the Evidence bank. A fork is precisely where such an identifier gets minted, so OD-14 and your
identifier scheme are the same mechanism seen from two sides.

### Options

- **A.** Yes, any edit to an ingested entity forks it *(plan's recommendation)*.
- **B.** No, edits annotate the original in place, with the annotation kept separate from the
  ingested field.
- **C.** Fork only when the edit changes a field AOP-Wiki also carries; free-text Ponder-only
  annotations attach in place.

---

## 3. OD-51 · Deterministic search query, with examples

### What happens today

`build_search_query()` in `backend/assessment/assessor.py:115` makes one LLM call per KER. It returns
a mechanism rationale and a Europe PMC query string as separate fields. If the key is missing or the
call fails, line 140 falls back to a bare concatenation:
`f"{upstream_title} {downstream_title} key event relationship causality"`.

From your own KER302 run, the query the model produced:

```
("two-cell" OR "two cell" OR "theca" OR "granulosa") AND ("testosterone" OR "androgen")
AND ("aromatase" OR "CYP19" OR "CYP19A1" OR "aromatization")
AND ("estradiol" OR "17beta-estradiol" OR "estrogen" OR "oestradiol")
AND ("substrate" OR "precursor" OR "biosy...
```

That is a good query. It groups synonyms correctly, and it includes `CYP19A1` and the "two-cell"
phrasing, neither of which appears in the KE titles.

### What I measured across your replicates

| KER | replicate runs | distinct resolved queries |
|---|---|---|
| KER302 | 6 | **2** |
| KER31 | 5 | 1 |
| KER3356 | 5 | 1 |
| KER972 | 5 | 1 |

So the LLM query is mostly stable and not reliably so. One KER in four produced two different
literature searches from identical inputs, which means two different candidate corpora and therefore
potentially two different ratings, with nothing in the record explaining the difference.

### What "deterministic by default" would mean

NL-32 builds the query in code from the KE titles, the component synonyms from NO-03, and MeSH entry
terms, through a tested Europe PMC query builder with a grammar check. The ontology terms for that
are already in the repository: `docs/data/aop_ke_ec.tsv` carries object and process terms for 899 key
events, with PR, CHEBI, GO, CL, MESH and UBERON identifiers. The LLM terms are still generated, but
recorded separately and shown in the preview as an optional addition.

Its acceptance test: the same KER and snapshot always give a byte-identical query, and recall of the
gold PMCIDs is at least the LLM query's recall minus δ, where OD-53 sets δ = 0.05.

The honest trade-off: a code-built query cannot invent "two-cell, two-gonadotropin model", because no
ontology carries that phrase. That is exactly what option A keeps the LLM for.

**One conflict you should know about before answering.** NL-32 depends on NO-03 and NM-02, the pinned
ontology subsets. You answered **OD-09 as B, live OLS with no local snapshots**. If the synonym
source can change between runs, the deterministic builder is no longer deterministic and its
acceptance test cannot pass. OD-09 and OD-51 need to be answered together. See §7.

### Options

- **A.** Deterministic by default; LLM terms optional, shown in the preview and recorded
  *(plan's recommendation)*.
- **B.** LLM-first query construction, as today.
- **C.** Deterministic only, no LLM terms at all.

---

## 4. OD-54 · Templating the overall narrative, with examples

### What happens today

`verdict_engine.py:1413` sends a prompt built from the three axis ratings and their narratives to the
model, and asks it to write the overall narrative. There is no citation guard and no check that the
prose agrees with the stored rating.

### What I measured across your replicates

Narrative text, same KER, same inputs:

| KER | replicate runs | distinct BP narratives | distinct empirical narratives |
|---|---|---|---|
| KER302 | 6 | 6 | 6 |
| KER31 | 5 | 5 | 5 |
| KER3356 | 5 | 5 | 5 |
| KER972 | 5 | 5 | 5 |

Every run writes a different text. Two KER302 biological-plausibility narratives, 1,738 and 1,711
characters, share a character-level similarity of **0.20**. These are not paraphrases of each other.

And the ratings moved too:

| KER | biological plausibility | empirical support |
|---|---|---|
| KER302 | High ×4, Moderate ×2 | Low ×5, Not Specified ×1 |
| KER31 | Moderate ×4, Not Specified ×1 | Low ×5 |
| KER3356 | Moderate ×5 | Moderate ×4, Low ×1 |
| KER972 | High ×5 | Low ×5 |

Three of four KERs changed at least one axis rating between identical replicate runs.

### What templating does, and what it does not do

NL-34 builds the overall narrative from the matrix cell, the guardrails, `empty_reason` and vote
agreement, so identical axis results always produce identical sentences; and it flags any sentence
stating a level different from the stored rating. Its acceptance test is byte-identical narratives
across replicates with the same axis results.

**It does not stabilise the ratings.** The plan's note on OD-54 says "the rating is already
deterministic". That is true of the *rollup* given the axis ratings, and the table above shows the
axis ratings themselves are not. Templating removes narrative variance and narrative-versus-rating
contradiction. Axis variance is a separate problem, and it belongs to NL-38, OD-53 and OD-48. I have
recorded that correction in the dev log.

Put plainly: templating makes the write-up follow the numbers. It does not make the numbers repeat.

### Options

- **A.** Template the overall narrative *(plan's recommendation)*.
- **B.** Keep generating it.
- **C.** Template it, with an optional generated variant chosen per run.

---

## 5. OD-56 · `study_design_tier`: why, and which scale

### Why it is flagged

Three lines of code:

- `backend/models/evaluation.py:77` — `study_design_tier: int = Field(default=3, ge=1, le=6)`, with
  the comment "legacy; metadata only, not used in score formula".
- `backend/assessment/assessor.py:1916` — `study_design_tier=int(inp.get("study_design_tier", 3))`.
- `backend/synthesis/xml_builder.py:310` — `s_el.set("tier", str(s.study_design_tier))`.

In your KER302 run, **all 571 statements carry tier 3**. The default is 3, the model is not asked for
it in any prompt that sets it, and so the value is a constant.

That constant is written into every exported statement as `tier="3"`. A reader opening that XML sees
a per-statement integer on a 1 to 6 scale and will reasonably take it for a study-quality grade. It
grades nothing.

### "Which scale do you mean?"

There is none. The 1 to 6 bound is a Pydantic validator, not a published rubric. Nothing in the
repository defines what tier 1 or tier 6 would mean, and no document tells a reader how to read a 3.

The contrast is instructive: `study_type` on those same 571 statements is real and carries six
values, Experimental in vivo, in vitro and ex vivo, In silico, Narrative review, and Observational.

### What NL-28 does instead

Compute `paper_study_type` once per PMCID from Europe PMC publication types, MeSH publication types
and Methods-section lexicons, record `study_type_source`, use the LLM label only when no rule fires,
and drop `study_design_tier` from exports. Its test requires every statement from one paper to carry
the same type, and no constant `tier="3"` to remain.

If you do want a graded reliability score later, the field has established scales to borrow from
rather than invent: Klimisch 1 to 4 for toxicological study reliability, or an OHAT or SciRAP
risk-of-bias instrument. Each needs a documented rubric and, realistically, human adjudication.
That is a Phase 6 measurement task, not a field default.

### Options

- **A.** Drop `study_design_tier` until a defined scale exists *(plan's recommendation)*.
- **B.** Compute it against a scale adopted now, naming which one (Klimisch, OHAT, SciRAP).
- **C.** Keep it as a constant and label it unused in the export.

---

## 6. D-05 and OD-07 · My opinion on MIT against AGPL-3.0

I am not a lawyer and this is not legal advice. What follows is the engineering shape of the choice,
for you to take to counsel.

### What I checked

The `LICENSE` you attached is the full **AGPL-3.0** text, 34,523 bytes. I scanned the dependency
tree, because a copyleft choice is only available if nothing beneath it forbids it.

| Layer | Packages | Licences found |
|---|---|---|
| Python (installed env) | 127 | 20 MIT, 10 BSD, 7 Apache, 2 MPL-2.0 (`certifi`, `tqdm`), 1 NVIDIA Proprietary (`nvidia-cusparselt-cu13`), 76 with no licence metadata |
| npm (`frontend/node_modules`) | 114 | 96 MIT, 13 ISC, 2 Apache-2.0, 2 BSD-3-Clause, 1 CC-BY-4.0 |

Nothing there blocks AGPL-3.0. MIT, BSD, ISC and Apache-2.0 are all one-way compatible into
AGPL-3.0, and MPL-2.0 permits combination with it. The 15 `nvidia-*` CUDA packages, one of which is
explicitly proprietary, arrive through torch and are a **distribution** question rather than a
licence-compatibility one; NA-27 already specifies CPU-only torch for the image, which removes them.
The single CC-BY-4.0 npm package needs attribution in the distributed build. The 76 Python packages
with no licence metadata need resolving by hand before any public release, and that is a task in its
own right.

### The actual trade-off

**AGPL-3.0** closes the hosting loophole. Anyone who runs a modified Ponder as a network service must
offer its source to the people using it. For a scientific tool whose credibility rests on its method
being inspectable, that is a close match: a competitor cannot take Ponder, change the rubric, host it,
and show ratings no one can audit.

**MIT** maximises uptake. Any group can embed Ponder anywhere with no obligations. It also means a
company can host a closed, modified Ponder and owe you nothing, including the modifications.

The costs of AGPL are real and worth naming. Some institutions and most companies refuse AGPL
software by policy, so collaborators may decline to build on it. If you ever want to dual-license, or
let a spin-off host a closed version, you need to own all the copyright, which means a contributor
licence agreement from anyone outside your group. And AGPL obligations attach to *your own* hosted
instance too: when you deploy for testing, users of that instance can ask for the source.

### What I would recommend

Keep the two decisions separate and in this order.

1. **Do not add a LICENSE file yet.** Committing the AGPL text *is* the decision. Your own OD-07
   answer says stay all-rights-reserved until counsel answers, and that is the right call while the
   dependency metadata is unresolved and the content licences are open.
2. **If the aim is an open scientific tool that stays auditable, AGPL-3.0 is the better fit than
   MIT**, and your instinct is sound. The one question to put to counsel is whether the university's
   policy and any funder conditions permit it, and whether they want the option to commercialise.
3. **Note the conflict in your current answers.** D-05 says set the OCI label to MIT now, and OD-07
   says stay all-rights-reserved. They cannot both hold. My recommendation is `NOASSERTION` on the
   image label until OD-07 closes, which costs nothing and states the truth.

The full inventory of what needs a licence decision is in the separate licensing report.

---

## 7. The conflict between OD-09 and OD-52, and OD-51

You answered **OD-09 as B**, query OLS live with no local snapshots, and **OD-52 as A**, dictionary
matching on the pinned ontology subsets first. Those are incompatible: option A of OD-52 matches
against a pinned subset, and option B of OD-09 says nothing is pinned.

Three further things depend on pinned subsets. NL-32's deterministic query builder, whose test
demands a byte-identical query for the same KER and snapshot. NRL-03's build identity, which stamps
ontology releases on every record so a rating can be reproduced. And NO-05 term harmonisation, which
needs a stable mapping to dedup against.

Live OLS also introduces a runtime dependency on a third-party service in the assessment path, so an
OLS outage or a term revision changes what Ponder produces, with nothing in the record to show it.

- **A.** Local pinned subsets, OLS as a helper for lookup and for proposing new terms *(the plan's
  recommendation; the only option consistent with your OD-52, NL-32 and NRL-03 answers)*.
- **B.** Live OLS only, accepting that annotations, queries and dedup are not reproducible, and
  changing the OD-52, NL-32 and NRL-03 acceptance tests to match.
- **C.** Pinned subsets for the core ontologies that drive search, dedup and export (GO, CHEBI, PR,
  CL, UBERON, MESH), live OLS for the long tail and for curator lookup.

---

## 8. OD-18 and D-11 · The `legacy/bh-agents` history branch

You said the history matters for development and not for deployment, and that you want a finished
tool before pushing to GitHub. That reasoning points somewhere slightly different from the plan.

The history is cheap to keep and impossible to recreate once discarded. But a branch in the repository
you later make public **is published with it**, and development history is the single most common
source of leaked credentials: every `.env`, key or token ever committed is still in those objects,
reachable by commit hash even with no branch pointing at it. Your current repository is clean because
the import was a copy rather than a history graft; grafting the history back in gives that property
away.

- **A.** Create `legacy/bh-agents` in the `ponder` repository now, as OD-18 says, and strip it before
  going public.
- **B.** Keep the legacy history only in the private transfer repository, and never bring it into the
  repository you intend to publish *(my recommendation, and it matches your stated aim)*.
- **C.** Discard the legacy history entirely.

Under B, nothing is lost: the transfer repository stays on your machine, and a note in
`docs/DECISIONS.md` records where the history lives and which commit the import was taken from.
