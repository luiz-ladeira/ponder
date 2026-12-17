"""One claim, many papers: matching a new statement to the ones already stored (P7).

Runs once per assessment, after its statements are stored, and only for statements
whose quote verified (an unverified claim never reaches the store). For each fresh
statement, in the order they were stored:

1. **Same passage.** Same paper, overlapping span, and the existing statement already
   has a use on the same axis with the same stance: the new item folds into the
   existing one and ``extraction_runs`` goes up. No model call.
2. **Nearest claims.** The claim is embedded (the vector is stored) and compared by
   exact cosine with every statement the assessment's projects may see; the top
   ``CLAIM_MATCH_TOP_K`` above ``CLAIM_MATCH_COSINE`` go on.
3. **One judge call** with the candidates and both quotes: SAME, NARROWER, BROADER,
   DIFFERENT or CONFLICT, and whether the conditions match. Cached by (item,
   candidate, prompt hash).
4. **Decision.** SAME with matching conditions waits in the review queue for a
   person (``AUTO_MERGE_SAME`` is off until precision has been measured). NARROWER,
   BROADER and CONFLICT are logged as links and counted nowhere. There is no
   transitive closure: a new claim is compared with each statement's own claim.
"""

from __future__ import annotations

import hashlib
import logging
from typing import Callable

import numpy as np

from backend.assessment import prompts
from backend.store import claim_links as cl
from backend.store import source_relations
from backend.store.statement_model import visible_clause

log = logging.getLogger(__name__)

#: The whole matching step. False: every statement stays standalone.
CLAIM_MATCHING_ENABLED = True
#: A SAME with matching conditions joins the existing statement without a person.
#: Off until the SAME precision is near 100% on about 200 labelled pairs.
AUTO_MERGE_SAME = False
#: Starting cosine for a candidate (a tuning value; the 0.45 of mechanism reuse is another thing).
CLAIM_MATCH_COSINE = 0.60
CLAIM_MATCH_TOP_K = 5

_VERDICTS = ("SAME", "NARROWER", "BROADER", "DIFFERENT", "CONFLICT")
_LINK_KIND = {"NARROWER": "narrower", "BROADER": "broader", "CONFLICT": "conflict"}


def prompt_hash() -> str:
    """SHA-256 of the judge prompt as the pipeline sends it (placeholders for the claims)."""
    text = prompts.CLAIM_MATCH_SYSTEM + "\n" + prompts.build_claim_match_prompt("<new>", "<candidates>")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _flat(text: str | None) -> str:
    return " ".join((text or "").split())


def _block(claim: str, quote: str, ref: int | None = None) -> str:
    head = f"[{ref}] " if ref is not None else ""
    return f'{head}CLAIM: {_flat(claim)}\n    QUOTE: "{_flat(quote)}"'


def match_evaluation(store, evaluation_id: str, *, judge: Callable[[str], dict],
                     judge_model: str | None = None,
                     embed: Callable[[list[str]], np.ndarray] | None = None,
                     embed_model: str | None = None,
                     progress_cb: Callable[[str], None] | None = None) -> dict:
    """Match the fresh statements of one stored assessment. Returns the counts.

    ``judge`` takes the prompt text and returns the parsed JSON reply. ``embed``
    and ``embed_model`` default to the process-level sentence embedder. A failed
    judge call leaves that statement standalone and is counted, never raised.
    """
    counts = dict.fromkeys(("statements", "exact_span", "judged", "queued", "auto_merged",
                            "related", "failed"), 0)
    if not CLAIM_MATCHING_ENABLED:
        return counts
    if embed is None:
        from backend.assessment import embedder
        embed, embed_model = embedder.encode, embedder.MODEL_NAME
    embed_model = embed_model or "custom"
    conn = store.conn
    projects = store.projects_of_evaluation(evaluation_id)
    fresh = _fresh_statements(conn, evaluation_id)
    counts["statements"] = len(fresh)
    later = {s["statement_id"] for s in fresh}      # not yet compared: not candidates
    for stmt in fresh:
        later.discard(stmt["statement_id"])
        if _merge_same_passage(conn, stmt, projects, evaluation_id):
            counts["exact_span"] += 1
            continue
        try:
            _match_one(conn, stmt, projects, evaluation_id, later, judge, judge_model,
                       embed, embed_model, counts)
        except Exception as exc:   # noqa: BLE001 - matching never fails an assessment
            counts["failed"] += 1
            log.warning("claim matching failed for statement %s: %s", stmt["statement_id"], exc)
    if progress_cb and counts["statements"]:
        progress_cb(
            f"Claim matching: {counts['exact_span']} same passage merged, "
            f"{counts['queued']} possible same claim(s) queued for review, "
            f"{counts['auto_merged']} merged, {counts['related']} related link(s)"
            + (f", {counts['failed']} failed." if counts["failed"] else "."))
    return counts


def _fresh_statements(conn, evaluation_id: str) -> list[dict]:
    """The statements this assessment grounded itself (not reused), in storage order,
    each with its one item and its (axis, stance) uses."""
    rows = conn.execute(
        "SELECT u.statement_id, u.axis, u.stance FROM statement_use u "
        "JOIN statement s ON s.id = u.statement_id "
        "WHERE u.evaluation_id = ? AND u.origin <> 'bank' AND s.merged_into IS NULL "
        "ORDER BY u.position, u.id", [evaluation_id]).fetchall()
    order: dict[str, set] = {}
    for sid, axis, stance in rows:
        order.setdefault(sid, set()).add((axis, stance))
    out = []
    for sid, uses in order.items():
        item = conn.execute(
            "SELECT i.id, i.pmcid, i.paragraph_index, i.char_start, i.char_end, i.quote, "
            "s.claim FROM evidence_item i JOIN statement s ON s.id = i.statement_id "
            "WHERE i.statement_id = ? AND i.origin_evaluation_id = ? ORDER BY i.created_at, i.id",
            [sid, evaluation_id]).fetchall()
        if len(item) != 1:      # a statement that already holds other papers is not new
            continue
        iid, pmcid, para, c0, c1, quote, claim = item[0]
        if conn.execute("SELECT 1 FROM claim_links WHERE item_id = ?", [iid]).fetchone():
            continue            # matched already: a rerun leaves it alone
        out.append({"statement_id": sid, "item_id": iid, "pmcid": pmcid, "paragraph": para,
                    "char_start": c0, "char_end": c1, "quote": quote, "claim": claim,
                    "uses": uses})
    return out


def _merge_same_passage(conn, stmt: dict, projects, evaluation_id: str) -> bool:
    """Rule (a): same paper, overlapping span, same axis and stance on a visible statement."""
    if None in (stmt["paragraph"], stmt["char_start"], stmt["char_end"]):
        return False
    clause, params = visible_clause(projects)
    rows = conn.execute(
        "SELECT i.id, i.statement_id FROM evidence_item i JOIN statement s ON s.id = i.statement_id "
        "WHERE i.pmcid = ? AND i.paragraph_index = ? AND i.char_start < ? AND ? < i.char_end "
        "AND i.statement_id <> ? AND s.merged_into IS NULL "
        "AND (i.origin_evaluation_id IS NULL OR i.origin_evaluation_id <> ?) "
        f"AND {clause} ORDER BY i.created_at, i.id",
        [stmt["pmcid"], stmt["paragraph"], stmt["char_end"], stmt["char_start"],
         stmt["statement_id"], evaluation_id, *params]).fetchall()
    for item_id, statement_id in rows:
        have = {tuple(r) for r in conn.execute(
            "SELECT axis, stance FROM statement_use WHERE statement_id = ?",
            [statement_id]).fetchall()}
        if stmt["uses"] <= have:
            cl.merge_exact(conn, new_item_id=stmt["item_id"],
                           new_statement_id=stmt["statement_id"],
                           into_item_id=item_id, into_statement_id=statement_id)
            return True
    return False


def _match_one(conn, stmt, projects, evaluation_id, later, judge, judge_model,
               embed, embed_model, counts) -> None:
    sid = stmt["statement_id"]
    pool = cl.candidate_statements(conn, projects, evaluation_id)
    stored = cl.embeddings(conn, embed_model)
    texts = {k: v["claim"] for k, v in pool.items() if k not in stored}
    if sid not in stored:
        texts[sid] = stmt["claim"]
    if texts:
        ids = sorted(texts)
        for k, vec in zip(ids, embed([texts[k] for k in ids])):
            cl.save_embedding(conn, k, embed_model, vec)
            stored[k] = np.asarray(vec, dtype=np.float32)
    ranked = sorted(
        ((float(stored[k] @ stored[sid]), k) for k in pool
         if k != sid and k not in later and k in stored),
        reverse=True)
    near = [(score, k) for score, k in ranked if score >= CLAIM_MATCH_COSINE][:CLAIM_MATCH_TOP_K]
    near = [(score, k) for score, k in near if not cl.frozen(conn, stmt["item_id"], k)]
    if not near:
        return
    verdicts = _judge(conn, stmt, near, pool, projects, judge, judge_model, counts)
    best_same = None
    for score, k in near:
        v = verdicts.get(k)
        if v is None or cl.link_exists(conn, stmt["item_id"], k):
            continue
        if v["verdict"] == "SAME" and v["conditions_match"]:
            best_same = best_same or (score, k, v)
        elif v["verdict"] in _LINK_KIND:
            cl.add_link(conn, item_id=stmt["item_id"], statement_id=k, from_statement_id=sid,
                        kind=_LINK_KIND[v["verdict"]], method="llm_judge", score=score,
                        confidence=v["confidence"], judge_model=judge_model,
                        prompt_hash=prompt_hash())
            counts["related"] += 1
    if best_same:
        _relate_papers(conn, stmt, best_same[1], projects)
        score, k, v = best_same
        link = cl.add_link(conn, item_id=stmt["item_id"], statement_id=k, from_statement_id=sid,
                           kind="same", method="llm_judge", score=score,
                           confidence=v["confidence"], judge_model=judge_model,
                           prompt_hash=prompt_hash(), in_force=False)
        if AUTO_MERGE_SAME:
            cl.confirm(conn, link, None)
            counts["auto_merged"] += 1
        else:
            counts["queued"] += 1


def _relate_papers(conn, stmt: dict, statement_id: str, projects) -> None:
    """P8: the statement is about to get a second paper, so look up (once, cached
    for good) whether that paper and the ones already there are independent. Never
    fails the match; shown on the card, never counted into a rating."""
    others = [i["pmcid"] for i in cl.visible_items(conn, statement_id, projects)]
    source_relations.ensure_pairs(conn, stmt["pmcid"], others)


def _judge(conn, stmt, near, pool, projects, judge, judge_model, counts) -> dict[str, dict]:
    """The verdict per candidate: from the cache where there is one, else one call."""
    ph = prompt_hash()
    out: dict[str, dict] = {}
    todo = []
    for score, k in near:
        hit = cl.cached_judgement(conn, stmt["item_id"], k, ph)
        if hit:
            out[k] = hit
        else:
            todo.append((score, k))
    if not todo:
        return out
    quotes = {}
    for _score, k in todo:
        items = cl.visible_items(conn, k, projects)
        quotes[k] = items[0]["quote"] if items else ""
    prompt = prompts.build_claim_match_prompt(
        _block(stmt["claim"], stmt["quote"]),
        "\n".join(_block(pool[k]["claim"], quotes[k], n) for n, (_s, k) in enumerate(todo)))
    try:
        reply = judge(prompt) or {}
    except Exception as exc:   # noqa: BLE001 - one failed call leaves the statement standalone
        counts["failed"] += 1
        log.warning("claim judge call failed: %s", exc)
        return out
    counts["judged"] += 1
    for entry in reply.get("pairs") or []:
        try:
            score, k = todo[int(entry["ref"])]
        except (KeyError, TypeError, ValueError, IndexError):
            continue
        verdict = str(entry.get("verdict") or "").strip().upper()
        if verdict not in _VERDICTS:
            continue
        v = {"verdict": verdict, "conditions_match": bool(entry.get("conditions_match")),
             "confidence": str(entry.get("confidence") or "").lower() or None,
             "judge_model": judge_model, "cosine": score}
        cl.save_judgement(conn, stmt["item_id"], k, ph, verdict=verdict,
                          conditions_match=v["conditions_match"], confidence=v["confidence"],
                          judge_model=judge_model, cosine=score)
        out[k] = v
    return out
