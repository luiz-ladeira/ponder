# Ponder decision register, round 2

Supersedes `PONDER_DECISIONS_REGISTER_2026-12-10.md`. Your answers are recorded below. What remains
is in §1, and it is nine real questions, six confirmations and two items parked with counsel.

Explanations for the questions you flagged are in `PONDER_EXPLANATIONS_2026-12-10.md`. Read §1 to §8
there before answering §1 here.

---

## 1. Still open

### 1.1 Questions you asked me to explain, now answerable

**O-1 · OD-14 · Does editing an AOP-Wiki entity always fork it?** *(explanation §2)*
- **A.** Yes, any edit forks it *(plan's recommendation)*
- **B.** No, edits annotate the original in place
- **C.** Fork only when the edit changes a field AOP-Wiki also carries

**O-2 · OD-51 · Deterministic search query or LLM-first?** *(explanation §3; measured: one KER in
four produced two different queries from identical inputs)*
- **A.** Deterministic by default, LLM terms optional and recorded *(plan's recommendation)*
- **B.** LLM-first, as today
- **C.** Deterministic only

**O-3 · OD-54 · Template the overall narrative?** *(explanation §4; measured: every replicate wrote a
different narrative, two sharing 0.20 similarity, and three of four KERs also changed an axis rating)*
- **A.** Template it *(plan's recommendation)*
- **B.** Keep generating it
- **C.** Template with an optional generated variant per run

**O-4 · OD-56 · `study_design_tier`** *(explanation §5; measured: all 571 statements in your KER302
run carry the constant 3, exported as `tier="3"`)*
- **A.** Drop it until a defined scale exists *(plan's recommendation)*
- **B.** Adopt a published scale now and compute it: Klimisch, OHAT or SciRAP
- **C.** Keep the constant, labelled unused

### 1.2 Conflicts between two of your own answers

**O-5 · OD-09 against OD-52 and NL-32** *(explanation §7)*. You chose live OLS with no local
snapshots, and also dictionary matching on pinned subsets. Pinned subsets are also what make the
deterministic query and the build-identity stamp reproducible.
- **A.** Local pinned subsets, OLS as a lookup helper *(consistent with your other answers)*
- **B.** Live OLS only, and rewrite the OD-52, NL-32 and NRL-03 acceptance tests
- **C.** Pinned for the six ontologies that drive search, dedup and export; live OLS for the long tail

**O-6 · D-05 against OD-07** *(explanation §6)*. You asked for the image label set to MIT now, and
also to stay all-rights-reserved until counsel answers.
- **A.** `NOASSERTION` on the image label until OD-07 closes *(my recommendation; it states the truth
  and costs nothing)*
- **B.** Label it MIT now and change it if counsel disagrees
- **C.** Label it AGPL-3.0 now

### 1.3 Reconsiderations your other answers opened

**O-7 · D-06 · The private `ssl` call** *(explanation §1)*. You chose C, send it to the security
reviewer. Your OD-05 answer permits installing `cryptography`, which removes the need for the private
call entirely.
- **A.** Accept the private call as written
- **B.** Reject it and lose issuer and expiry from the report
- **C.** Security reviewer decides *(your current answer)*
- **D.** Use `cryptography` for the parse and send only the unverified read to review
  *(my recommendation)*

**O-8 · OD-18 and D-11 · The legacy history branch** *(explanation §8)*. You answered A but wrote
that you are unsure, and that history matters for development and not deployment.
- **A.** Create `legacy/bh-agents` in the `ponder` repository now and strip it before going public
- **B.** Keep the legacy history only in the private transfer repository *(my recommendation, and it
  matches your stated aim; development history is the commonest source of leaked credentials in a
  repository that later becomes public)*
- **C.** Discard it

**O-9 · OD-00** · Your message of 2026-12-09 was cut off at "After including all".
- **A.** Tell me what followed
- **B.** Close it as void

### 1.4 Confirmations following "Anthropic only until after the first release"

You wrote that at the head of Group 8. These five follow from it, and I have written in what I
believe you mean. Correct any that are wrong; silence confirms them.

| ID | Question | Resolution under Anthropic-only |
|---|---|---|
| OD-35 | OpenAI API surface | **Deferred.** No OpenAI adapter before the first release. NL-04 moves to the post-release section |
| OD-36 | Google endpoint | **C, no Google provider for now.** NL-03 and NL-16 move with it |
| OD-37 | More than one provider in one run | **Moot.** One provider exists; the rule is recorded for when a second arrives |
| OD-38 | Which providers the server key funds | **A, Anthropic only**, which is now the whole set |
| OD-45 | Model licence policy | **Moot** under your OD-43 answer; no local model weights are shipped |

One thing this costs, and you should see it: **NL-05 and NL-07 cannot be tested.** Their acceptance
tests compare byte-identical prompts *across providers*, and after this there is one provider. The
prompt-and-transport split from OD-32 is still worth building, and its test waits for a second
provider.

### 1.5 Parked with counsel

OD-25 (licence for user contributions) and OD-31 (registry visibility) are in the licensing report
for discussion, with OD-07 and OD-24. Nothing in Phases 0 to 5 waits on them.

---

## 2. Closed, with your answer

| ID | Your answer |
|---|---|
| OD-19 | A, Python floor 3.12. LS-35's diff is final |
| OD-27 | A, 0.3.0 with `0.3.0.dev0` / `0.3.0-dev.0`, untagged |
| D-01 | A, skip the `test_runs` tests with a named reason and root the paths at the repository |
| D-02 | A, you apply the 2026-12-01 patch with `--ignore-whitespace` |
| D-03 | A, `backend/api/serve.py` routed to `fastapi-reviewer` |
| D-04 | A, `* text=auto eol=lf` plus `*.cmd` and `*.ps1` as `eol=crlf` |
| D-07 | A, pull `/about` into Phase 1 |
| D-08 | A, amend the provenance assertion |
| D-09 | A, keep the legacy AboutPanel and its allowlist entry |
| D-10 | A, reserve migration 6 for NRL-03 |
| OD-20 | A, closed; Avast disabled, NA-03 stays as a diagnostic |
| OD-02 | A, creators request members, an admin approves |
| OD-03 | A, a pending user sees only their own status and ORCID iD |
| OD-04 | A, ORCID-only accounts allowed |
| OD-05 | A, install `cryptography`; KEK in an environment variable or a file outside `data/` |
| OD-06 | A, keep iD and name on the audit trail |
| OD-26 | A, counsel decides retention |
| OD-28 | A, sign release tags |
| OD-29 | **C, WSL and Linux VM only; the native Windows launcher is dropped** |
| OD-30 | A, modified: **test instance on a cloud VM you administer, final instance on the university VM** |
| OD-16 | **B, accept a server-side PDF dependency** |
| OD-13 | A, AOP-Wiki XML plus JSON-LD, CSV for tables |
| OD-15 | A, an AOP's project is added to its KER assessments, never moved |
| OD-17 | A, AOPWikiRDF behind the adapter with a release-match check |
| OD-08 | A, `urn:uuid:` until a domain exists, Zenodo DOIs for releases |
| OD-10 | A, shared once curated, private while proposed |
| OD-11 | A, no LLM-proposed rows to non-curators until NM-10 |
| OD-23 | A, curated rows shared, LLM-proposed rows stay with their project |
| OD-01 | **B, recolour only the status bars**, so alevel and klevel keep matching their donuts |
| OD-32 | A, the prompt and transport split as written |
| OD-33 | A, AUTO plus the identical directive |
| OD-34 | A, directive always in the prompt, native enforcement as transport |
| OD-39 | A, the k = 3 noise-band criterion |
| OD-40 | A, a provider change does not bump METHOD_VERSION |
| OD-41 | **B later, C now: prompts only, no skills, until a measured comparison** |
| OD-42 | A, privacy and reproducibility first |
| OD-43 | **C, no local models until the tool is on the university server** |
| OD-44 | C, no local-only option |
| OD-46 | A, recorded for when local models return |
| OD-47 | A, pin MiniLM |
| OD-48 | **Sequenced: a pilot of 1 annotator and about 50 papers, then 2 annotators and about 200 papers across 20 KERs** |
| OD-49 | A, CPU 8 vCPU / 16 GB |
| OD-50 | A, retire the gather loop on the stated criterion, behind a flag |
| OD-52 | A, dictionary matching first *(see O-5)* |
| OD-53 | A, δ = 0.02 F1, δ = 0.05 recall |
| OD-55 | A, delete the dead LLM paths |
| OD-07, OD-24 | A, counsel decides; licensing report produced |
| OD-12 | **B, federation ruled out**, with new requirements recorded in §4 |
| OD-21, OD-22 | A, with amendments recorded in §4 |

---

## 3. Consequences I will apply, no decision needed

These follow mechanically from your answers. They change work already written, so they are listed
rather than assumed.

1. **OD-29 C drops two files from the NA-01 diff.** `ponder.cmd` and `start.ps1` are no longer
   wanted, and NA-01's native Windows part, already P2, is cancelled. `start.sh` keeps the `.env`
   export, the interpreter-range guard and the orphaned-Vite fix.
2. **NA-18 is re-scoped.** Its acceptance clause names Windows, which no longer exists as a target.
   What remains is the `/tmp` removal and the UTF-8 round trip, both already measured.
3. **OD-16 B adds a dependency to the image.** WeasyPrint or its equivalent needs cairo and pango
   system libraries in the runtime stage, so NA-27's 2.5 GB budget must be re-checked after NA-15.
4. **OD-43 C and OD-44 C move NL-40 to NL-59 out of scope** until the tool is on the university
   server. That is 20 of the 56 LLM-layer tasks.
5. **Anthropic-only moves NL-03, NL-04 and NL-16 to post-release**, and leaves NL-05 and NL-07
   buildable but untestable.
6. **OD-12 B removes NA-25 and NH-26**, the federation tasks.
7. **OD-01 B removes the NV-07 exception**, which existed only to record the donut mismatch.
8. **OD-30 gives NA-28 two targets**, a cloud VM you administer for testing and a university VM for
   the final instance, with different administrators and therefore different answers to OD-24.
9. **D-01 A changes the clean-checkout suite** to 905 passed and 21 skipped, exit 0.

---

## 4. New requirements from your answers, to become tasks

Your answers to OD-12, OD-21 and OD-22 contain requirements that no existing task covers. I propose
them as tasks in the dev log; tell me if any is wrong.

**From OD-12 (methods catalogue)**
- **NM-11** Dedicated methods-extraction agent with its own prompt, reading full texts, matching
  methods to KEs. Provenance recorded per row.
- **NM-12** Methods are reusable across KEs where relevant, with the reuse recorded rather than
  copied.
- **NM-13** Method rows carry a Ponder identifier minted by the same logic as the Evidence bank.
- **NM-14** Human curation step before a method row is shared.
- **NF-08** One documented identifier scheme for every Ponder-minted entity: bank statements, method
  rows, forked entities, authored KEs and KERs. Written into the documentation, not left implicit.
  This is also the mechanism OD-14 needs.

**From OD-21 (privacy)**
- **NP-05** A component may be set **more open** than its project, with an explicit confirmation.
  This reverses the plan's rule that a component may only be more restrictive, so NP-01 and NP-02
  need their text changed rather than extended.
- **NP-06** `public` may be set only by a tool administrator, never by a project administrator.
- **NP-07** Mined evidence and verified quoted spans are always shared through the Evidence bank,
  whatever the project's privacy.

  **One interaction you should see.** Plan §1.5 records that a custom KER id is built from its KE
  titles, `custom:ke25--x-slug`, so a bank row leaks private titles today. NP-05 and NP-07 make that
  path wider, not narrower. NF-08's identifier scheme is what closes it, so NF-08 should land before
  NP-07.

**From OD-22 (validation as votes)**
- **NP-08** A rejected statement may still be validated by another user. Both votes are registered
  and both are shown.
- **NP-09** An administrator may untie a split assessment and set the statement validated.

**From OD-07 (licensing)**
- **NF-09** Resolve the 76 Python packages whose licence metadata is absent.
- **NF-10** Carry the CC-BY-4.0 attribution for the one npm package into the distributed build.
- **NF-11** `CITATION.cff`, which does not exist, and which NRL-07 also needs for its DOI.
- **NT-05** Terms of Service and privacy notice, modelled on MINERVA's structure, before the test
  instance is reachable by anyone but you.

---

## 5. How to answer

Nine questions, O-1 to O-9, plus any correction to §1.4 and §4. For example:

```
O-1: A   O-2: A   O-3: A   O-4: A   O-5: C
O-6: A   O-7: D   O-8: B   O-9: B
§1.4 confirmed. §4: NM-12 is wrong, methods should be copied not referenced.
```
