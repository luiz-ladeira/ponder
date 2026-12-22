# Ponder licensing inventory

Prepared 2026-12-10 for discussion with institutional counsel and the DPO. It lists every part of
Ponder that carries a licence question, what is known, and what must be decided. Nothing here is
legal advice. The dependency figures were measured on this tree; the rest is read from the code and
the documents.

**Current position:** no `LICENSE` file exists, so all rights are reserved by default. The plan's
own position (OD-07) is to stay there until counsel answers. An AGPL-3.0 text has been drafted but
not committed; committing it would itself be the decision.

---

## 1. Code and build artefacts you own

| # | Asset | Where | Question for counsel |
|---|---|---|---|
| 1 | Backend source | `backend/` | Code licence. Permissive (MIT, Apache-2.0) or network copyleft (AGPL-3.0)? |
| 2 | Frontend source | `frontend/src/` | Same licence, or may it differ from the backend? |
| 3 | Build and operations scripts | `start.sh`, `scripts/`, `Dockerfile`, `compose.yaml`, `.github/workflows/` | Usually follows the code licence; confirm |
| 4 | Database schema and migrations | `backend/store/`, `schema_meta` | Follows the code licence |
| 5 | Prompts | `backend/assessment/prompts.py` and the prompt bundle | Are prompts covered by the code licence, or are they a separate work? They are the part most easily copied and least easily attributed |
| 6 | The assessment method | `METHOD_VERSION`, `_WOE_MATRIX`, `essentiality.py` rubric constants | **See item 11.** The rubric is derived from an OECD document, so this is not purely yours |
| 7 | Documentation | `docs/`, the methodology bundle, the tour | Same licence as code, or a content licence such as CC BY 4.0? |
| 8 | Brand assets and the name | `design/`, favicons, the word "Ponder" | Trademark, not copyright. A clearance search is advisable before any public release |

---

## 2. Third-party content you redistribute or depend on

| # | Asset | Licence as it stands | What it constrains |
|---|---|---|---|
| 9 | AOP-Wiki XML snapshot | CC BY-SA 4.0, attribution to AOP-Wiki | Must be attributed. NA-27 already specifies the snapshot is **mounted read only and not baked into the image**, which keeps it out of what you distribute. Keep that property |
| 10 | AOP-Wiki nightly tables | CC BY-SA 4.0 | Now committed at `docs/data/aop_ke_*.tsv`. These **are** in the repository, so they are redistributed. Attribution and the share-alike term apply to them |
| 11 | OECD AOP Developers' Handbook v2.8 | OECD terms, recorded in the plan's sources register as "to record" | The rubric, Annex 1 and Annex 2 wording shape the method. Quoting it in code comments, prompts and exports needs the OECD's terms checked. This is the single most important item on this page |
| 12 | ENV/JM/MONO documents | OECD terms | Same question, smaller surface |
| 13 | AOP-Wiki XSD | AOP-Wiki's | `reference/aop-wiki.xsd` is committed |
| 14 | Test fixtures derived from AOP-Wiki | Derived content | `tests/fixtures/aop/*.xml` carry AOP-Wiki-shaped records |
| 15 | Europe PMC full texts and the verbatim spans quoted from them | **Per paper**, and heterogeneous: CC BY, CC BY-NC, CC0, and publisher-specific open-access terms | The Evidence bank stores and reuses **verbatim quoted spans**. The licence that governs a quote is the licence of its source paper, which varies row by row. This needs a rule, and the rule has to be enforceable per row |
| 16 | Methods2AOP | Paper and any associated data licence | Feeds the methods catalogue under your OD-12 answer |
| 17 | AOPWikiRDF | Its own licence, to record | Pinned enrichment dependency under OD-17 |
| 18 | `all-MiniLM-L6-v2` model weights | Apache-2.0 | NA-27 fetches the weights **at build time**, so the image redistributes them. Apache-2.0 permits this with attribution and the notice file |

---

## 3. Software dependencies, measured

### Python, 127 installed distributions

| Licence | Count |
|---|---|
| MIT | 23 |
| BSD family | 12 |
| Apache | 8 |
| MPL-2.0 | 2 (`certifi`, `tqdm`) |
| ISC | 1 |
| Unlicense | 1 |
| NVIDIA Proprietary Software | 1 (`nvidia-cusparselt-cu13`) |
| **No licence metadata at all** | **76** |

### npm, 114 packages under `frontend/node_modules`

| Licence | Count |
|---|---|
| MIT | 96 |
| ISC | 13 |
| Apache-2.0 | 2 |
| BSD-3-Clause | 2 |
| CC-BY-4.0 | 1 |

### What the measurements mean

- **Nothing blocks a copyleft choice.** MIT, BSD, ISC and Apache-2.0 are one-way compatible into
  AGPL-3.0, and MPL-2.0 permits the combination. Apache-2.0 is compatible with GPLv3 and AGPLv3,
  though not with GPLv2.
- **The 76 packages with no licence metadata are a real task,** not a formality. A release cannot
  honestly state its licence position while a majority of its Python dependencies are unresolved.
  Task NF-09.
- **Fifteen `nvidia-*` CUDA packages arrive through torch,** one of them explicitly proprietary. This
  is a redistribution question rather than a compatibility one, and NA-27's CPU-only torch removes
  them from the image. Confirm that the published image is built that way.
- **One npm package is CC-BY-4.0,** which requires attribution in the distributed build. Task NF-10.
- **Base images** (`node:22`, `python:3.12-slim`) carry their own aggregate of Debian licences. The
  usual position is that a distributed image is an aggregation rather than a derivative work, but it
  is worth one sentence from counsel.

---

## 4. Content Ponder itself produces

| # | Asset | Status | Question |
|---|---|---|---|
| 19 | Evidence-bank statements, with their verified spans | Undecided, OD-25 | The quoted span belongs to its source paper (item 15). The *selection, context and mechanism rationale* around it is Ponder's. Can these be licensed separately in one row? |
| 20 | Human validations and the two-vote record | Undecided, OD-25 | Is a validation a creative contribution at all? If yes, it needs a contributor licence |
| 21 | User-authored KEs and KERs | Undecided, OD-25 | The plan proposes CC BY 4.0 with ORCID attribution |
| 22 | Methods catalogue rows | Undecided | Partly derived from Methods2AOP and from full texts |
| 23 | LLM-generated ratings and narratives | Undecided | Two separate questions: what the provider's terms say about output ownership, and whether machine-generated text attracts copyright at all in the relevant jurisdiction |
| 24 | Forked entities derived from AOP-Wiki records | Undecided | **The share-alike question.** CC BY-SA 4.0 requires adaptations to be released under BY-SA. If a forked KE or a curated statement counts as an adaptation of AOP-Wiki content, then the plan's proposed CC BY 4.0 for user contributions may not be available for those rows. This is the second most important item here |
| 25 | Exports: XML, JSON-LD, CSV, PDF reports | Undecided | An export mixes items 15, 19 and 24, each with a different licence. What notice travels with the file? |

---

## 5. Personal data, for the DPO rather than counsel

These are not licence questions, and they sit beside them because the same conversation answers both.

| # | Item | Open decision |
|---|---|---|
| 26 | Accounts, ORCID iDs, affiliations | OD-24, who is controller |
| 27 | Audit log and attribution after deletion | OD-06, answered: iD and name stay on the audit trail; the privacy notice must say so |
| 28 | Retention periods | OD-26, counsel decides |
| 29 | API keys held per user (BYOK) | Encrypted under NS-06, OD-05 answered |
| 30 | Where the deployed instance runs | OD-30: a cloud VM you administer for testing, a university VM later. The two have different controllers |

---

## 6. The questions, in the order I would ask them

1. **May the project use AGPL-3.0**, given the university's policy and any funder conditions? If the
   institution wants to keep a commercial option, that answer is usually no, and the fallback is
   Apache-2.0 with a contributor licence agreement.
2. **What do the OECD's terms permit** for the Handbook v2.8 rubric wording that appears in code,
   prompts and exported reports?
3. **Does CC BY-SA 4.0's share-alike reach Ponder's curated rows** that derive from AOP-Wiki content?
   The answer decides whether item 21's CC BY 4.0 is available.
4. **What licence governs a verbatim span** quoted from an open-access paper, once it is stored in a
   shared bank and reused in a different assessment than the one that extracted it?
5. **Who is the controller** for the test instance and for the university instance, and does that
   change between them?
6. **Do machine-generated ratings and narratives attract any rights**, and do the provider's terms
   say anything that limits redistribution?
7. **Public or private container images** once the code licence is settled, which is OD-31.
8. **Is a contributor licence agreement needed** before anyone outside your group contributes code or
   bank content?

---

## 7. What I recommend holding until these are answered

Stay all-rights-reserved, as you said. Specifically: do not commit a `LICENSE` file, keep the
container registry private, set the image's OCI licence label to `NOASSERTION`, and keep the test
instance reachable only by you until the Terms of Service and privacy notice exist (task NT-05).

None of that blocks Phases 0 to 5. The first item that genuinely waits on a licence answer is the
public deployment itself, and gate G6 already names it.
