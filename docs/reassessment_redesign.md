# Honest re-assessment: full-paper extraction + additive/corroborative bank

**Goal (from Luiz):** every re-assessment of the same KER reads the papers fresh,
the same way, as if for the first time. The bank is **additive** — it may add
statements this run didn't find, but it must **never dominate** the pool with the
prior run's own copies. When the fresh run independently re-derives a banked
statement, that counts as a **verification level** (same claim mined again), not a
duplicate — and nothing auto-changes (human validation still required).

This touches three places. Changes 1–3 are code; Change 4 is config and only
becomes safe *after* Change 1.

---

## Why this does NOT buy bitwise reproducibility (read first)

These changes make the pipeline **honest, complete, and corroborating** — they do
not make the output identical run-to-run. The irreducible stochastic sources
(Gemini at T=0 is not bit-deterministic; live Europe PMC ranking) remain. What
changes:

- the **bank feedback loop** (hidden mutable state that reshaped each run's seeds)
  is removed — runs stop drifting *because of each other*;
- **passage-retrieval variance** (the agent choosing which paragraphs to read) is
  removed — every paragraph of every fetched paper is read every run;
- run-to-run **stability becomes observable** via `corroboration_count` instead of
  being faked by recycling.

So the deliverable is *stability you can measure and corroboration you can trust*,
not identity. That is the correct target for an LLM-grounded system.

---

## Change 1 — Decouple bank seeds from the gather quota (additive post-merge)

### Current behaviour (the bug)
`assessor.assess()` (backend/assessment/assessor.py ~L265) prepends bank seeds into
the working `statements` list **before** gathering, and the gather loop's
termination counter (`_gather` ~L369) counts them toward the per-axis target:

```python
# assess() — CURRENT
statements: list[GroundedStatement] = list(seed_statements or [])
for s in statements:
    record.statements.append(s)
...
self._gather(record, statements, ...)   # supp counter includes the seeds
```

```python
# _gather() — CURRENT termination
supp = {k: 0 for k in _TBH_KEYS}
for s in statements:                     # <-- seeds counted here
    if s.supports and s.consideration_key in supp:
        supp[s.consideration_key] += 1
if all(supp[k] >= target_per_key for k in _TBH_KEYS):
    break
```

And `_build_context` injects `_bank_seed_block(record)` telling the model *"do NOT
re-add these same claims"* — which actively **suppresses** the independent
re-derivation you want to count as verification.

Net effect: seeds pre-fill the quota, suppress fresh extraction, and the model is
told to avoid re-deriving them → the pool is dominated by prior-run copies.

### Proposed behaviour
Fresh extraction runs **blind to the bank** and to completion over the full corpus.
The bank is merged **afterwards**, additively:

- a banked statement independently re-derived this run (same axis + same source
  paragraph + overlapping span) → record corroboration on the fresh statement, drop
  the bank copy;
- a banked statement **not** re-derived (e.g. from a mechanism-similar *other* KER,
  different paper) → add it as genuinely complementary evidence (`origin="bank"`).

```python
# assess() — PROPOSED (replaces the seed-prepend block)
statements: list[GroundedStatement] = []          # fresh run is bank-blind
# ... run full-paper extraction (Change 2) into `statements` ...

# Bank consulted ONLY here, after fresh extraction is complete:
if seed_statements:
    self._merge_bank_seeds(record, statements, seed_statements, progress_cb)
```

```python
# NEW helpers in KERAssessor
def _merge_bank_seeds(self, record, statements, seeds, progress_cb=None):
    added = corroborated = 0
    for seed in seeds:
        match = self._find_corroborating(seed, statements)
        if match is not None:
            match.corroboration_count += 1
            src = seed.reused_from_evaluation_id
            if src and src not in match.corroborated_by_evaluation_ids:
                match.corroborated_by_evaluation_ids.append(src)
            corroborated += 1
        else:
            statements.append(seed)
            record.statements.append(seed)      # genuinely new, keep origin='bank'
            added += 1
    if progress_cb and (added or corroborated):
        progress_cb(
            f"  Bank merge: {added} complementary prior statement(s) added; "
            f"{corroborated} independently re-derived this run (corroborated)."
        )

def _find_corroborating(self, seed, statements):
    if not seed.span:
        return None
    for s in statements:
        if (getattr(s, "origin", "epmc") != "bank"
                and s.consideration_key == seed.consideration_key
                and s.supports == seed.supports
                and s.span
                and s.span.pmcid == seed.span.pmcid
                and s.span.paragraph_index == seed.span.paragraph_index
                and s.span.char_start < seed.span.char_end
                and seed.span.char_start < s.span.char_end):   # span overlap
            return s
    return None
```

Also **remove the `_bank_seed_block(record)` call** from the extraction prompt so
the fresh run never sees the bank — that is what makes a match true *independent*
corroboration.

The `/evaluate` seed block (app.py ~L2251) stays as-is in spirit — it still calls
`gather_bank_evidence(...)` and passes `seed_statements=` into `assess()`. The only
difference is `assess()` now treats them as a post-merge layer, not a pre-seed.

---

## Change 2 — Full-paper extraction replaces the retrieve_passages agentic loop

### Current behaviour
`_gather` / `_sharded_gather` run an agentic loop: the model issues
`retrieve_passages` queries, gets top-k hybrid-ranked paragraphs, and decides what
to `add_grounded_statement`, stopping on quota or a 3-iteration stall. Two problems:
(a) **which paragraphs get read is a stochastic model choice** → run-to-run
variance; (b) **coverage is incomplete** — paragraphs the agent never queried are
never assessed, so a Results-section number that feeds `quantitative_understanding`
can be missed in one run and caught in another.

### Proposed behaviour
One extraction pass **per fetched paper**, with the **entire paper in context**
(every paragraph, in order, annotated with its `paragraph_index` and
`section_xpath`). The model emits `add_grounded_statement` calls for every relevant
passage across all three axes. The quote-verification path
(`_tool_add_statement`) is **unchanged** — it still checks each quote verbatim
against `PassageStore._paragraphs` by `pmcid + paragraph_index`, so the
no-quote-without-span invariant holds exactly.

```python
def _papers_by_pmcid(self):
    """Group the fetched corpus into whole papers, paragraphs in document order."""
    papers: dict[str, list] = {}
    for p in self._ps._paragraphs:
        papers.setdefault(p.pmcid, []).append(p)
    for paras in papers.values():
        paras.sort(key=lambda x: x.paragraph_index)
    return papers

def _build_paper_context(self, record, pmcid, paras) -> str:
    meta = next((m for m in (record.articles_metadata or [])
                 if m.get("pmcid") == pmcid), {})
    header = self._build_context(record)      # KER scope + axis defs + rules
    body = [f"## FULL PAPER {pmcid}  ({meta.get('pub_types','')})",
            "Read the WHOLE paper. Extract EVERY on-mechanism grounded statement "
            "for the three axes — supporting AND counter-evidence — each tied to a "
            "verbatim quote from the paragraph it came from. Different sections feed "
            "different axes (Methods/Results → empirical_support & "
            "quantitative_understanding; Intro/Discussion → biological_plausibility)."]
    for p in paras:
        body.append(f"[¶{p.paragraph_index} | {p.section_xpath}]\n{p.text}")
    return header + "\n\n" + "\n\n".join(body)

def _extract_paper(self, record, pmcid, paras, statements,
                   progress_cb, cancel_check, diagnostics):
    history = [types.Content(role="user",
               parts=[types.Part(text=self._build_paper_context(record, pmcid, paras))])]
    tool_config = types.ToolConfig(function_calling_config=
        types.FunctionCallingConfig(mode="ANY",
            allowed_function_names=["add_grounded_statement"]))   # no retrieve_passages
    for _turn in range(3):                      # whole paper in context → 1-2 passes
        if cancel_check and cancel_check():
            break
        response = gated_generate(self._client, model=self._extraction_model,
            contents=history,
            config=types.GenerateContentConfig(tools=self._tools,
                tool_config=tool_config, system_instruction=_SYSTEM_INSTRUCTION))
        # ... same retry-on-503 wrapper as _gather ...
        cand = response.candidates[0] if response.candidates else None
        parts = cand.content.parts if cand and cand.content else []
        history.append(types.Content(role="model", parts=parts))
        fn_calls = [p for p in parts if p.function_call is not None]
        if not fn_calls:
            break                                # paper exhausted
        fn_responses = []
        for part in fn_calls:
            fc = part.function_call
            result = self._dispatch(fc.name, dict(fc.args), record,
                                    statements, progress_cb, diagnostics)
            fn_responses.append(types.Part(function_response=
                types.FunctionResponse(name=fc.name, response={"result": result})))
        history.append(types.Content(role="user", parts=fn_responses))

def _extract_all_papers(self, record, statements, papers,
                        progress_cb, cancel_check, diagnostics):
    for i, (pmcid, paras) in enumerate(papers.items(), 1):
        if progress_cb:
            progress_cb(f"  [{i}/{len(papers)}] extracting {pmcid} "
                        f"({len(paras)} paragraphs)…")
        self._extract_paper(record, pmcid, paras, statements,
                            progress_cb, cancel_check, diagnostics)
```

**Parallelism:** `gated_generate` already serialises through the global Gemini
limiter, so `_extract_all_papers` can fan out one task per paper with a
`ThreadPoolExecutor` exactly as `_sharded_gather` does today (shard = one whole
paper). Statements append under the existing dispatch; keep the same dedup.

**Caps:** keep `MAX_STMTS_PER_KEY` as a **global ceiling** inside
`_tool_add_statement` (it already enforces it) to prevent runaway — but it is no
longer a *stop-early-on-seeds* mechanism, because seeds aren't in `statements`
during extraction.

**Long-paper guard:** if a single paper's concatenated text exceeds a char budget
(e.g. ~200k chars — rare for JATS), split it into section-group chunks and run one
pass per chunk. Most papers fit in one pass.

**Retire:** `_gather`, `_sharded_gather`, the `retrieve_passages` tool, and
`_bank_seed_block`. `retrieve_passages` stays available to `topic_engine` /
applicability scans if those still use it — check before deleting the tool itself;
only the *gather* loop is replaced.

---

## Change 3 — Corroboration metadata on independent re-derivation

Add two Optional fields to `GroundedStatement` (backend/models/evaluation.py ~L59).
Statements persist as full JSON payloads, so new Optional fields are
backward-compatible — **no DDL change** needed.

```python
# GroundedStatement — ADD after mechanism_similarity
# Independent re-derivation count (corroboration). 1 = derived once (this run).
# Each time a bank statement is independently re-mined this run, +1 and the prior
# evaluation id is recorded. Advisory provenance only: does NOT change ratings and
# does NOT bypass human validation.
corroboration_count: int = 1
corroborated_by_evaluation_ids: list[str] = Field(default_factory=list)
```

Surfacing (optional, non-blocking): show `×N` next to a statement in the UI when
`corroboration_count > 1`, and/or expose it in the report as a stability signal.
No rating logic reads it.

---

## Change 4 — MAX_BANK_REUSE = 40 (config; safe only after Change 1)

backend/api/settings_mgr.py L39: default `"MAX_BANK_REUSE": 12` → `40`
(cap range at L66 is `(0, 60)`, so 40 is already valid; it can also be set live in
the Settings panel).

**Why it is safe only after Change 1:** today, 40 seeds would pre-fill the per-axis
quota and dominate the pool even harder (reproducibility-by-recycling — the exact
artifact you want gone). After Change 1 seeds never fill the quota and never enter
the fresh run; a larger budget only means *more complementary prior statements can
be added when genuinely missing*, and more opportunities to register corroboration.
So raise it **with** Change 1, not before.

---

## Order of work
1. Change 3 (model fields) — additive, zero risk.
2. Change 1 (post-merge) — decouples seeds; immediately removes the feedback loop.
3. Change 2 (full-paper extraction) — the larger change; removes retrieval variance
   and the coverage gap.
4. Change 4 (config bump) — last, once 1 is in.

## Cost / latency note
Full-paper extraction sends every paragraph of every fetched paper (vs. retrieving
top-k), so token use rises with `MAX_FULL_TEXT` (80 in current settings) — one
extraction call per paper. This is the explicit trade: deterministic full coverage
for more tokens. Parallelising per-paper keeps wall-clock close to the current
sharded gather.
