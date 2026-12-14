# Ponder decision register

Every decision that is yours, with options. Answer by identifier, for example `OD-19: A, OD-27: A,
D-01: B`. Where the plan recorded a recommendation it is option A and marked.

Sixty-eight decisions: 57 from §6 of the plan (OD-00 to OD-56) and 11 opened by the 2026-12-10 run
(D-01 to D-11). The first group blocks work that is already written.

---

## Group 1. Blocking finished work

These hold diffs that exist, are measured, and are waiting on a word.


**1. OD-19 · Python floor 3.12**
*Blocks:* LS-35

- **A.** **Yes, floor 3.12** *(plan's recommendation)*. LS-35's diff is written and measured; this answer makes it final
- **B.** Floor 3.11, which needs the backslash hoisted out of the nested f-string at `prompts.py:1032`
- **C.** Floor 3.13, narrowing the supported range further

**2. OD-27 · Version numbering in the development phase. `VERSIONS.md` says 1.0.0 was tagged; it was not, and the code says 0.2.0.**
*Blocks:* NRL-01

- **A.** **Yes, 0.3.0**, import commit `0.3.0.dev0` / `0.3.0-dev.0`, untagged, 1.0.0 recorded as prepared and renumbered *(plan's recommendation)*. Every NRL diff is contingent on this
- **B.** Keep 0.2.0 until the first gate passes
- **C.** Honour the 1.0.0 in `VERSIONS.md` and tag it retrospectively

**3. D-01 · `test_runs/` and the 21 tests that glob it (AO-16/D-05)**
*Blocks:* DX-03 does not cover it; the clean-checkout suite and CI

- **A.** Apply the optional diff: skip with a named reason and root the paths at the repository, giving 905 passed / 21 skipped / exit 0 on a clean checkout *(recommended, the diff exists)*
- **B.** Commit a small set of `test_runs/*.json` fixtures and un-ignore that path, so the 21 tests actually run in CI
- **C.** Leave it; the suite stays red on any clean checkout and in CI

**4. D-02 · Where the three fixture files and the frontend harness land**
*Blocks:* DX-03, UX-04, and NA-27's first blocker

- **A.** You apply the 2026-12-01 patch yourself with `git apply --ignore-whitespace`, restricted to the fixture and frontend paths *(recommended, and the only route for `.xml` and `.json` files, which the transfer path refuses)*
- **B.** I hand you the five files individually as artifacts for manual placement
- **C.** Defer both tasks

**5. D-03 · `backend/api/serve.py`, the static-file mount NA-27 needs**
*Blocks:* NA-27's second blocker

- **A.** Route it to `fastapi-reviewer` as a new task *(recommended)*
- **B.** Give it back to the Phase 0 lane and widen that lane's ownership
- **C.** Drop the single-container serving model and keep Vite in front of FastAPI in deployment too

**6. D-04 · `.gitattributes` line-ending rule**
*Blocks:* NA-02 step 6, and why the patch needs `--ignore-whitespace`

- **A.** `* text=auto eol=lf` plus `*.cmd` and `*.ps1` as `eol=crlf` *(recommended by the Phase 0 lane)*
- **B.** Leave `* text=auto` as it is and rely on each machine's `core.autocrlf`
- **C.** `* -text`, storing bytes exactly as committed

**7. D-05 · OCI licence label on the Docker image**
*Blocks:* NA-27, and it follows OD-07

- **A.** Leave it `NOASSERTION` until OD-07 is answered *(recommended)*
- **B.** Set it now to the licence you intend to choose
- **C.** Omit the licence label entirely

**8. D-06 · One private standard-library call in `scripts/ponder.py`**
*Blocks:* NA-03's acceptance by the security reviewer

- **A.** Accept `ssl._ssl._test_decode_cert`, wrapped so a failure degrades the report *(recommended by the lane, flagged for review)*
- **B.** Reject it and lose the signing-CA and expiry detail from the report
- **C.** Send it to `security-reviewer` for a verdict before NA-03 is applied

**9. D-07 · NRL-02's dependency on `/about`**
*Blocks:* NRL-02, a P1 task, depends on NRL-08, a P2 task in Phase 5

- **A.** Pull NRL-08's `/about` route into Phase 1; the 12-line draft exists *(recommended)*
- **B.** Let NRL-02 close with NRL-08 in Phase 5
- **C.** Rewrite NRL-02's acceptance test so it does not require `/about`

**10. D-08 · `tests/unit/test_run_provenance.py:101` under OD-27**
*Blocks:* the single new test failure the versioning diffs introduce

- **A.** Amend the assertion to allow the PEP 440 and SemVer spellings to differ *(recommended)*
- **B.** Record the packaging spelling on records and show two numbers for one build
- **C.** Use one spelling everywhere and accept that it is wrong for one of the two ecosystems

**11. D-09 · `frontend/src/components/legacy/AboutPanel.v0.2.0.tsx`**
*Blocks:* it is one of two allowlist entries the version scan needs

- **A.** Keep it and keep the allowlist entry *(recommended)*
- **B.** Delete the legacy component and drop the allowlist entry

**12. D-10 · Migration 6's number**
*Blocks:* `backend/store/db.py` in the NRL-03 diff, shared with the Phase 5 data-steward lane

- **A.** Reserve 6 for NRL-03's build-identity columns now *(recommended)*
- **B.** Let the Phase 5 lane take 6 and renumber NRL-03's migration later

**13. D-11 · The `legacy/bh-agents` history branch**
*Blocks:* NA-02's remaining clause; `git branch -a` shows `main` alone

- **A.** Create it from the transfer repository as OD-18 describes *(recommended)*
- **B.** Skip it; the history stays only in the transfer repository
- **C.** Import the history into `main` instead

**14. OD-20 · Fix Avast HTTPS scanning (export the CA, or turn scanning off)**
*Blocks:* NA-03, any install

- **A.** **Closed 2026-12-10: Avast disabled.** Confirm and NA-03 becomes a diagnostic, not a fix
- **B.** Re-enable scanning and export the CA to PEM instead

**15. OD-18 · Import method into `ponder` (NA-02), and moving the transfer folder out of the repo**
*Blocks:* NA-02

- **A.** Copy plus a `legacy/bh-agents` branch *(plan's recommendation)*. Note: the copy is **already committed**; only the branch is outstanding
- **B.** Copy only, no legacy history branch at all
- **C.** Full history rewrite into the new repository

---

## Group 2. Identity, privacy and secrets (Phase 2)


**16. OD-02 · Membership admin-only without exception, or creators may *request* members for an admin to approve?**
*Blocks:* NS-05

- **A.** Creators may request members, an admin approves *(plan's recommendation)*
- **B.** Admin-only without exception
- **C.** Creators add members freely inside their own project

**17. OD-03 · What may a `pending` user see?**
*Blocks:* NS-01

- **A.** A pending user sees only their own status and ORCID iD *(plan's recommendation)*
- **B.** A pending user sees the public product framing as well
- **C.** A pending user sees nothing until approved, not even a status page

**18. OD-04 · May ORCID-only accounts exist without a local password?**
*Blocks:* NS-02

- **A.** Yes, ORCID-only accounts with `password_hash` nullable *(plan's recommendation)*
- **B.** No, every account also carries a local password
- **C.** Yes, but an admin may force a local password per account

**19. OD-05 · Can `cryptography` be installed, and where does the KEK live (environment variable, file outside `data/`, KMS)?**
*Blocks:* NS-06, NS-07

- **A.** Install `cryptography`; KEK in an environment variable or a file outside `data/` *(plan's recommendation)*
- **B.** Install `cryptography`; KEK in a managed KMS from the start
- **C.** Do not install `cryptography`; secrets stay unencrypted until a KMS exists

**20. OD-06 · Pseudonymise attribution when a user is deleted?**
*Blocks:* NS-11, NS-12

- **A.** Keep the iD and name on the audit trail, documented in the privacy notice *(plan's recommendation)*
- **B.** Pseudonymise attribution on deletion
- **C.** Keep attribution only where the user contributed to the shared bank, pseudonymise elsewhere

**21. OD-21 · Privacy levels, who sets them, and whether a component may be *more open* than its project**
*Blocks:* NP-01, NP-02

- **A.** private / platform / public, set by the project administrator, component may only be more restrictive, `public` waits for G6 *(plan's recommendation)*
- **B.** private / platform only; drop `public` entirely until a legal review
- **C.** Allow a component to be more open than its project, with an explicit confirmation

**22. OD-22 · Bank scope: every grounded statement with its validation status, or only validated ones? Are rejected statements shared too (marked rejected)?**
*Blocks:* NP-03

- **A.** Every grounded statement with its status, rejected ones shared and marked; reuse takes accepted or pending only *(plan's recommendation)*
- **B.** Only validated statements enter the bank
- **C.** Every statement, but rejected ones are never shared

---

## Group 3. Legal, licensing and retention


**23. OD-07 · Code licence, and the licence for Ponder-curated content**
*Blocks:* NF-01

- **A.** Ask institutional counsel before choosing *(plan's recommendation)*; wiki-derived content stays BY-SA either way
- **B.** Choose a permissive code licence now (MIT or Apache-2.0)
- **C.** Choose a copyleft code licence now (AGPL-3.0)
- **D.** Stay all-rights-reserved until the first public deployment

**24. OD-24 · Which legal entity operates a hosted Ponder (and so its governing law and its controller/processor role)?**
*Blocks:* NT-01

- **A.** Ask the institution's legal office or DPO *(plan's recommendation)*
- **B.** The university is the operator and controller
- **C.** A separate legal entity operates it
- **D.** No hosted instance; distribute the image and let each operator decide

**25. OD-25 · Licence for user contributions: bank statements, validations, authored KEs/KERs**
*Blocks:* NT-04, NF-01

- **A.** CC BY 4.0 with ORCID attribution; wiki-derived content stays BY-SA *(plan's recommendation)*
- **B.** CC0 for user contributions
- **C.** CC BY-SA 4.0 throughout, matching the wiki

**26. OD-26 · Retention: inactive accounts, pending accounts never approved, audit log**
*Blocks:* NT-01, NS-12

- **A.** Counsel decides retention *(plan's recommendation)*
- **B.** Set a default now: inactive 24 months, pending 6 months, audit log 7 years
- **C.** No automatic deletion; retain until a user asks

**27. OD-31 · Container registry visibility: public or private images on ghcr.io?**
*Blocks:* NA-28, OD-07

- **A.** Private images until the code licence is decided, public from then on *(plan's recommendation)*
- **B.** Public from the start
- **C.** Private permanently

---

## Group 4. Deployment and release


**28. OD-28 · Sign release tags (GPG or SSH)?**
*Blocks:* NRL-06

- **A.** Yes, sign release tags *(plan's recommendation)*
- **B.** No signing until a public release
- **C.** Sign with SSH rather than GPG

**29. OD-29 · Run locally through WSL2, with the checkout in `~/ponder`, and keep a native Windows launcher only as an optional extra?**
*Blocks:* NA-01, NA-02

- **A.** Yes, WSL2 with the checkout in `~/ponder`, native launcher stays P2 *(plan's recommendation)*
- **B.** Native Windows first, WSL as the fallback
- **C.** WSL only, drop the native launcher entirely

**30. OD-30 · Where does the deployed instance run (university VM, cloud VM, other), and who administers the host?**
*Blocks:* NA-28, OD-24

- **A.** **Decided 2026-12-09:** dev on uv in WSL, deployed as Docker images. Still open: a university VM with Docker and Caddy *(plan's recommendation)*
- **B.** A cloud VM, administered by you
- **C.** An office desktop exposed through a tunnel
- **D.** Defer the host until G5

**31. OD-16 · Accept a server-side PDF dependency?**
*Blocks:* NA-15

- **A.** No server-side PDF dependency now; print-ready HTML *(plan's recommendation)*
- **B.** Accept a server-side PDF dependency (WeasyPrint or similar)
- **C.** Client-side PDF from the browser's print pipeline only

---

## Group 5. AOP rules, export and federation


**32. OD-12 · Become a federated capability later (Methods2AOP, AI-assisted evidence)?**
*Blocks:* NA-25, NH-26

- **A.** Keep the option open, decide after Phase 7F *(plan's recommendation)*
- **B.** Rule federation out now and simplify the adapter
- **C.** Commit to federation now and design for it from Phase 5

**33. OD-13 · KE export format**
*Blocks:* NA-14

- **A.** AOP-Wiki-format XML plus JSON-LD, CSV for tables *(plan's recommendation)*
- **B.** AOP-Wiki-format XML only
- **C.** JSON-LD only, with XML deferred

**34. OD-14 · Does editing an AOP-Wiki entity always fork it?**
*Blocks:* NH-11

- **A.** Yes, editing an AOP-Wiki entity always forks it *(plan's recommendation)*
- **B.** No, edits annotate the original without forking
- **C.** Fork only when the edit changes a field that AOP-Wiki also carries

**35. OD-15 · Does an AOP's project carry over to its KER assessments?**
*Blocks:* NA-05

- **A.** Yes, as an added project, never a move *(plan's recommendation)*
- **B.** No, KER assessments carry their own project independently
- **C.** Yes, and the assessment moves with the AOP

**36. OD-17 · Use AOPWikiRDF as a pinned enrichment dependency?**
*Blocks:* NR-01..05

- **A.** Yes, AOPWikiRDF behind the adapter with a release-match check *(plan's recommendation)*
- **B.** No, parse the XML export only
- **C.** Yes, but as an optional enrichment that may be absent

---

## Group 6. Data, ontology and catalogue


**37. OD-08 · Base URL for persistent ids and the SKOS namespace; Zenodo DOIs for releases?**
*Blocks:* NF-05, NO-01

- **A.** `urn:uuid:` until a domain exists, Zenodo DOIs for releases *(plan's recommendation)*
- **B.** Register a domain now and mint `https://` persistent ids from the start
- **C.** Use the institution's existing persistent-identifier service

**38. OD-09 · Ontology list for v1, the life-stage ontology, local snapshots vs OLS**
*Blocks:* NM-02, NO-05

- **A.** Local pinned ontology subsets, OLS as a helper only *(plan's recommendation)*
- **B.** Query OLS live, with no local snapshots
- **C.** Local snapshots for the core ontologies, live OLS for the long tail

**39. OD-10 · Are catalogue rows shared across projects or private to one?**
*Blocks:* NM-07

- **A.** Shared once curated, private while proposed *(plan's recommendation)*
- **B.** Always private to one project
- **C.** Always shared, proposed or curated

**40. OD-11 · Show LLM-proposed rows (labelled) to non-curators?**
*Blocks:* NM-06

- **A.** No, until NM-10 is in place *(plan's recommendation)*
- **B.** Yes, clearly labelled as LLM-proposed
- **C.** Yes, but only to users with the curator capability

**41. OD-23 · Should catalogue rows (7F) follow the bank rule?**
*Blocks:* NM-07, OD-10

- **A.** Curated catalogue rows shared like the bank, LLM-proposed rows stay with their project *(plan's recommendation)*
- **B.** All catalogue rows private to their project
- **C.** All catalogue rows shared regardless of origin

---

## Group 7. Interface and colour


**42. OD-01 · Recolour only the status bars, or also the alevel/klevel bars (which then stop matching their donuts)?**
*Blocks:* NV-02, NV-07

- **A.** Recolour all bars, status and alevel/klevel, and record the donut mismatch as exception NV-07 *(plan's recommendation)*
- **B.** Recolour only the status bars, so alevel/klevel keep matching their donuts
- **C.** Recolour all and also recolour the donuts to match, a larger change

---

## Group 8. The LLM layer


**43. OD-32 · What is "prompt" (must be byte-identical across providers) and what is "transport"?**
*Blocks:* NL-05, NL-07

- **A.** Prompt = system and user text, directives, tool names and descriptions, schema descriptions, serialised tool results; transport = role names, system placement, schema dialect, cache markers, effort and tool-mode parameters *(plan's recommendation)*
- **B.** Narrower prompt: system and user text only; everything else is transport
- **C.** Wider prompt: include native schema enforcement in the byte-identical set

**44. OD-33 · Forced-tool policy**
*Blocks:* NL-09

- **A.** AUTO plus the identical directive on every provider; `finish_gathering` tool only after NL-17 with a METHOD_VERSION bump *(plan's recommendation)*
- **B.** Forced tool use on every provider that supports it
- **C.** No tool forcing and no `finish_gathering` tool at all

**45. OD-34 · Enforce native structured output?**
*Blocks:* NL-08

- **A.** Directive always in the prompt; native schema enforcement allowed as transport and recorded per call; OpenAI strict mode off *(plan's recommendation)*
- **B.** Enforce native structured output everywhere, strict mode on
- **C.** No native enforcement anywhere, directive only

**46. OD-35 · OpenAI API surface**
*Blocks:* NL-04

- **A.** Responses API with `store=false` *(plan's recommendation)*
- **B.** Chat Completions API
- **C.** Responses API with storage enabled for debugging

**47. OD-36 · Google endpoint**
*Blocks:* NL-03, NL-16

- **A.** Gemini Developer API for BYOK first, with a free-tier training warning; Vertex AI (EU) later *(plan's recommendation)*
- **B.** Vertex AI in an EU region from the start
- **C.** No Google provider for now

**48. OD-37 · More than one provider in one run?**
*Blocks:* NL-11, NL-43

- **A.** One hosted provider per run; Tier-A/B stages may use the local provider in the same run *(plan's recommendation)*
- **B.** One provider per run, no exceptions
- **C.** Allow mixing hosted providers within a run

**49. OD-38 · Which providers does the server key fund?**
*Blocks:* NL-14, NL-16

- **A.** Server key funds Anthropic only; Google and OpenAI are BYOK *(plan's recommendation)*
- **B.** Server key funds every provider
- **C.** No server key at all, BYOK throughout

**50. OD-39 · When does a provider stop being "experimental"?**
*Blocks:* NL-15, NL-17

- **A.** When cross-provider rating agreement and acceptance rate fall inside the within-Claude noise band, k = 3 *(plan's recommendation)*
- **B.** A fixed trial period instead of a statistical criterion
- **C.** Keep every non-Anthropic provider marked experimental indefinitely

**51. OD-40 · Does a provider change bump METHOD_VERSION?**
*Blocks:* NL-13, NRL-04

- **A.** No, a provider change is a recorded run parameter printed beside every rating *(plan's recommendation)*
- **B.** Yes, a provider change bumps METHOD_VERSION
- **C.** Only a provider *family* change bumps it

**52. OD-41 · Skills**
*Blocks:* NL-19

- **A.** No Anthropic Agent Skills; one provider-neutral extractor pack, gated on NL-17, or none *(plan's recommendation)*
- **B.** Adopt Anthropic Agent Skills where they help
- **C.** No skills of any kind

**53. OD-42 · What are local models for: cost, privacy, reproducibility?**
*Blocks:* NL-40, NL-38

- **A.** Privacy and reproducibility first; the cost saving is small *(plan's recommendation)*
- **B.** Cost first
- **C.** Reproducibility only, with privacy out of scope

**54. OD-43 · Tier A only, or also a generative sidecar?**
*Blocks:* NL-42, NL-54

- **A.** Tier A first: encoders, rerankers, NLI in process; the sidecar waits for NL-41 and NL-38 *(plan's recommendation)*
- **B.** Tier A and a generative sidecar together
- **C.** No local models at all for now

**55. OD-44 · May a private project require local-only stages?**
*Blocks:* NL-55, NP-01

- **A.** Not a hard block; show egress per stage and let the project administrator choose local-where-possible *(plan's recommendation)*
- **B.** Allow a hard local-only block, accepting that heavy stages fail
- **C.** No local-only option at all

**56. OD-45 · Model licence policy**
*Blocks:* NL-44, NL-56

- **A.** Apache-2.0 or MIT by default; Llama and Gemma only with per-operator acknowledgement *(plan's recommendation)*
- **B.** Permissive licences only, no acknowledgement path
- **C.** Any licence, with the operator responsible

**57. OD-46 · Does the identical-prompt rule apply to local models too?**
*Blocks:* NL-42, NL-48

- **A.** Yes, identical prompts for local models too; a named versioned local prompt only after a documented loss *(plan's recommendation)*
- **B.** Allow local-specific prompts from the start
- **C.** No local models, so the question does not arise

**58. OD-47 · Embedding model**
*Blocks:* NL-45, NL-46

- **A.** Pin MiniLM now, test alternatives under NL-46 with a METHOD_VERSION bump *(plan's recommendation)*
- **B.** Move to a larger embedding model now
- **C.** Make the embedding model configurable per deployment

**59. OD-48 · Gold labels: source, annotators, size**
*Blocks:* NL-41, NL-38, NL-49

- **A.** AOP-Wiki-cited references plus an expert-adjudicated sample: two annotators, about 200 papers across 20 KERs *(plan's recommendation)*
- **B.** A smaller pilot first, one annotator, about 50 papers
- **C.** Buy or reuse an external labelled set

**60. OD-49 · Minimum VM; GPU later?**
*Blocks:* NL-54, NL-58, OD-30

- **A.** CPU, 8 vCPU / 16 GB; GPU a later option *(plan's recommendation)*
- **B.** Provision a GPU from the start
- **C.** A smaller VM, 4 vCPU / 8 GB, and scale later

**61. OD-50 · Retire the LLM gather loop once the deterministic counter-search exists?**
*Blocks:* NL-33

- **A.** Yes, retire the gather loop if its unique contribution's upper 95% bound is at or under 5% of admitted statements and no rating changes on the 20-KER fixture; keep it behind a flag *(plan's recommendation)*
- **B.** Keep the LLM gather loop regardless
- **C.** Retire it now, without the measurement

**62. OD-51 · Search query: deterministic by default, or LLM first?**
*Blocks:* NL-32

- **A.** Deterministic by default; LLM terms optional, shown in the preview and recorded *(plan's recommendation)*
- **B.** LLM-first query construction
- **C.** Deterministic only, no LLM terms at all

**63. OD-52 · NLP dependencies (scispaCy, about 100 MB) or dictionary-only?**
*Blocks:* NL-30, NL-51

- **A.** Dictionary matching on pinned ontology subsets first; scispaCy only if the measured recall gap exceeds δ *(plan's recommendation)*
- **B.** Adopt scispaCy now
- **C.** Dictionary only, permanently

**64. OD-53 · Non-inferiority margins**
*Blocks:* NL-28, NL-30..35, NL-38

- **A.** Closed-vocabulary δ = 0.02 F1; corpus recall δ = 0.05; ratings no lower than the baseline's own replicate agreement *(plan's recommendation)*
- **B.** Tighter margins throughout
- **C.** Looser margins, to let deterministic paths land sooner

**65. OD-54 · Template the overall WoE narrative instead of generating it?**
*Blocks:* NL-34

- **A.** Yes, template the overall WoE narrative *(plan's recommendation)*
- **B.** Keep generating the narrative
- **C.** Template it with an optional generated variant, chosen per run

**66. OD-55 · Delete the dead LLM paths?**
*Blocks:* NL-36

- **A.** Yes, delete the dead LLM paths; git history keeps them *(plan's recommendation)*
- **B.** Keep them behind a flag
- **C.** Keep them untouched

**67. OD-56 · `study_design_tier`: drop it or compute it?**
*Blocks:* NL-28

- **A.** Drop `study_design_tier` until a defined scale exists *(plan's recommendation)*
- **B.** Compute it against a scale you define now
- **C.** Keep it as a constant and label it unused

---

## Group 9. Still open in the plan itself


**68. OD-00 · Your message of 2026-12-09 was cut off at "After including all": what should follow?**
*Blocks:* —

- **A.** Tell me what followed "After including all" in your 2026-12-09 message
- **B.** Nothing was lost, close OD-00 as void

---

Total: 68 decisions.
