# Span-Grounding Failure Fix Plan
> Written when Ponder ran on Google Gemini only; see the revised plan for the current provider set.

**Status:** Diagnosis Complete | **Target:** 20%+ acceptance → 70%+ acceptance

---

## 1. Files Containing the Grounding Loop

| File | Component | Role |
|------|-----------|------|
| `backend/assessment/assessor.py` | `KERAssessor._tool_add_statement()` | Validation entry point; calls `span_for_quote` on user quote |
| `backend/retrieval/jats.py` | `Paragraph.span_for_quote()` | Quote-to-span mapping (exact → case-insensitive → whitespace-normalized) |
| `backend/retrieval/jats.py` | `Paragraph._span_via_normalised_whitespace()` | Fallback: whitespace-normalized matching with offset mapping |
| `backend/retrieval/passage_store.py` | `PassageStore.retrieve()` | Retrieves candidate passages for grounding |
| `backend/assessment/assessor.py` | `_SYSTEM_INSTRUCTION` + function schema | LLM prompt telling Gemini to extract verbatim quotes |
| `backend/assessment/study_extractor.py` | (similar span extraction for tables) | Dose/incidence extraction via `span_for_quote` |

---

## 2. Current Gemini Prompt (Issue)

**Location:** `backend/assessment/assessor.py` lines 548-569 (`_SYSTEM_INSTRUCTION`)

**Key Text:**
```
"GROUNDING RULE: Every statement MUST be grounded in a verbatim quote from a specific 
paragraph, added via add_grounded_statement. The server verifies the quote exists 
verbatim — never fabricate, paraphrase, or invent quotes."
```

**Problem:**
- No explicit instruction to extract EXACT character spans
- No validation loop shown to the LLM
- No passage length context given to Gemini
- LLM is told what to do but NOT HOW to validate its own work
- Gemini function-calling schema expects `verbatim_quote` (string) but NO span coordinates — forcing all validation to happen server-side

---

## 3. Current Validation Logic (Bottleneck)

**Location:** `backend/retrieval/jats.py` lines 41-97

**Three-tier approach (current):**
1. **Exact match:** `text.find(quote)` — fails if whitespace differs
2. **Case-insensitive:** `text.lower().find(quote.lower())` — fails if casing is different
3. **Whitespace-normalized:** Collapse runs of whitespace, match on normalized forms, remap offsets to original

**Why 80%+ rejection occurs:**
- Gemini returns PARAPHRASED quotes ("95% mortality at 10 mg/kg dose") instead of EXACT substrings from passage
- Gemini adds punctuation or slight edits ("95% mortality at the 10 mg/kg dose")
- Gemini extracts from different sections than the one it's claiming (passage mismatch)
- Whitespace normalization catches some cases but not all variations
- No diagnostic logging — we see "rejected" but not WHY

---

## 4. What Will Change

### Step 1: Add Diagnostic System
- **New file:** `backend/assessment/grounding_diagnostics.py`
- **Class:** `GroundingDiagnosticsSession` — logs every step: passage received, Gemini request, response, JSON parse, each validation step, final decision
- **Output:** JSON file per evaluation to `/tmp/grounding_logs/` with entry-level timestamps, error details, and summary (acceptance rate, top rejection reasons)

### Step 2: Tighten Gemini Prompt  
- **Update:** `backend/assessment/assessor.py` — NEW prompt template with:
  - Explicit instruction to quote EXACT substrings (character-for-character)
  - Example showing (claim, quote, span) with validation: `passage[start:end] == quote`
  - Passage length given upfront so Gemini knows bounds
  - Clear statement: "Do not paraphrase; extract exactly as written"
- **Change function schema:** (backward compat) remain on function calling, but add diagnostic logging in the dispatch layer

### Step 3: Harden Server-Side Validation
- **Update:** `backend/retrieval/jats.py` `span_for_quote()` — add detailed error messages
- **Update:** `backend/assessment/assessor.py` `_tool_add_statement()` — pass diagnostics logger, log each validation step

### Step 4: Passage Filtering
- **Update:** `backend/retrieval/passage_store.py` — filter by word count (20–500 words) and char count (< 2000)
- **Rationale:** Very short passages (<20 words) offer little context; very long passages (>2000 chars) confuse Gemini's span extraction

### Step 5: Frontend Reporting
- **Update:** `frontend/src/components/EvaluationPanel.tsx` — display grounding acceptance rate prominently
- **Color:** green if ≥70%, orange if 50–70%, red if <50%

### Step 6: Integration
- **Update:** `backend/api/app.py` in `_run_evaluation_job()` — create + pass diagnostics session through the evaluator loop; save + report at the end

---

## 5. Deferred Items (Iteration 2)

### Low-Hanging Fruit for Next Sprint
1. **Fuzzy matching fallback:** If whitespace-normalized fails, use difflib.SequenceMatcher to find partial matches (90%+ similarity)
2. **Passage extension:** If a passage is <50 words and quote extraction fails, try re-fetching with surrounding context (prev + current + next paragraph)
3. **Model upgrade:** If acceptance rate stays <60% after all fixes, try `gemini-1.5-pro` (larger context window, better reasoning)
4. **Per-paper dashboard:** In frontend, show by-PMCID acceptance rate to identify papers with unusual XML/parsing issues

### Why Deferred
- These are optimization + diagnostic enhancements, not critical fixes
- The tightened prompt + diagnostics should unlock 70%+ acceptance in most cases
- Fuzzy matching adds complexity that we don't need if exact extraction works

---

## 6. Integration Checklist

- [ ] Step 1: Create `grounding_diagnostics.py` and verify imports
- [ ] Step 2: Refine Gemini prompt in `assessor.py`
- [ ] Step 3: Add validation diagnostics in `_tool_add_statement()`
- [ ] Step 4: Update passage filtering in `passage_store.py`
- [ ] Step 5: Add acceptance rate display in frontend
- [ ] Step 6: Integrate diagnostics into `_run_evaluation_job()`
- [ ] Syntax check: all files compile, no import errors
- [ ] Local test: run one full evaluation, inspect `/tmp/grounding_logs/`
- [ ] Verify: old evaluations still load (backward compat)
- [ ] Commit + merge

---

## 7. Success Criteria

| Metric | Current | Target | Acceptance |
|--------|---------|--------|-----------|
| **Acceptance Rate** | ~20% | ≥70% | Grounding loop viable for assessment |
| **Diagnostic Coverage** | 0% (silent failures) | 100% (every decision logged) | Root-cause analysis possible |
| **Prompt Clarity** | Implicit (LLM guesses) | Explicit (example + validation rule shown) | LLM aligns with server expectations |

---

## 8. Why This Fix Works

1. **Diagnostics reveal the actual failure modes** — we'll see whether rejections are due to paraphrasing, mismatched passages, or whitespace quirks
2. **Explicit prompt + example** — Gemini will see exactly what "correct" looks like (claim + exact quote + validated span)
3. **Passage constraints** — 20–500 words is the "Goldilocks zone" for span extraction (not too sparse, not too confusing)
4. **Server-side hardening** — even if Gemini returns a slightly off quote, the three-tier matching (exact → case-insensitive → whitespace-normalized) will catch it

---

## Files Modified / Created

- ✅ **Created:** `backend/assessment/grounding_diagnostics.py` (new)
- 🔧 **Updated:** `backend/assessment/assessor.py` (prompt + validation)
- 🔧 **Updated:** `backend/retrieval/jats.py` (span_for_quote diagnostics)
- 🔧 **Updated:** `backend/retrieval/passage_store.py` (filtering)
- 🔧 **Updated:** `backend/api/app.py` (diagnostic integration)
- 🔧 **Updated:** `frontend/src/components/EvaluationPanel.tsx` (UI)
- ✅ **Document:** This plan

