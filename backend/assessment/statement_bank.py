"""
Statement-bank evidence source (mechanism-similarity reuse).

The statement bank (``store.statement_bank``) is a cross-evaluation knowledge base
of every originally-grounded statement. This module lets it act as an evidence
*source* for a NEW assessment, alongside the fresh Europe PMC retrieval: it ranks
banked statements by how similar their KER mechanism is to the KER now under
assessment, and returns reusable, provenance-tagged ``GroundedStatement`` seeds.

Design decisions (confirmed with the product owner):
  - **Validated preferred, non-validated flagged.** Human-validated (``accepted``)
    statements are reused first; non-validated (``pending``) statements fill the
    remaining budget but are tagged so nothing is silently trusted. ``rejected``
    statements are never reused (enforced in the SQL query).
  - **Reuse across similar mechanisms, even without shared KEs.** Matching is by
    semantic similarity of the KER mechanism rationale (plus KE titles + the claim)
    — a KER is a reusable mechanistic module, so the same grounded fact can inform
    a different KER whose mechanism overlaps.

Reused seeds keep the original verified span (the no-quote-without-span invariant
holds — the quote was verbatim in its source paragraph when first grounded) and
enter as ``status=PENDING`` so the human re-validates them for THIS KER's context.
Best-effort: any failure degrades to "no reuse" rather than raising.
"""

from __future__ import annotations

import logging
import uuid
from typing import Any, Callable

from backend.models import GroundedStatement, StatementStatus

log = logging.getLogger(__name__)

_EMBED_MODEL = "all-MiniLM-L6-v2"   # same model as the passage store
_MIN_SIMILARITY = 0.45              # below this, mechanisms are too different to reuse


def gather_bank_evidence(
    store,
    record,
    *,
    limit: int,
    include_unvalidated: bool = True,
    min_similarity: float = _MIN_SIMILARITY,
    progress_cb: Callable[[str], None] | None = None,
) -> list[GroundedStatement]:
    """Return up to ``limit`` reused GroundedStatement seeds for ``record``,
    mechanism-matched from the bank (validated preferred). Mutates
    ``record.articles_metadata`` so reused citations resolve. Never raises."""
    def _log(msg: str) -> None:
        if progress_cb:
            progress_cb(msg)

    if limit <= 0:
        return []
    try:
        candidates = store.query_bank_candidates(
            exclude_evaluation_id=record.id,
            include_unvalidated=include_unvalidated,
            limit=2000,
            # Custom and private rows are candidates only for their own project.
            for_project_ids=store.projects_of_evaluation(record.id),
        )
    except Exception as exc:  # noqa: BLE001 — bank reuse is best-effort
        log.warning("statement-bank query failed (non-fatal): %s", exc)
        return []
    if not candidates:
        return []

    query_text = _query_text(record)
    scored = _rank_by_similarity(query_text, candidates)
    if not scored:
        return []

    # Validated preferred: take accepted matches first, then fill with pending —
    # both above the similarity threshold — up to the budget.
    above = [(c, s) for c, s in scored if s >= min_similarity]
    validated = [(c, s) for c, s in above if c["validation_status"] == "accepted"]
    unvalidated = [(c, s) for c, s in above if c["validation_status"] != "accepted"]
    picked = (validated + unvalidated)[:limit]
    if not picked:
        _log(
            f"Statement bank: {len(candidates)} candidate(s) scanned, none above the "
            f"mechanism-similarity threshold ({min_similarity:.2f}); no reuse."
        )
        return []

    seeds: list[GroundedStatement] = []
    for cand, sim in picked:
        seed = _build_seed(cand, record, sim)
        if seed is not None:
            seeds.append(seed)

    _merge_source_metadata(store, record, seeds)

    n_val = sum(1 for s in seeds if s.bank_validation_status == "accepted")
    _log(
        f"Statement bank: reused {len(seeds)} prior statement(s) matched by mechanism "
        f"({n_val} human-validated, {len(seeds) - n_val} unvalidated/flagged; "
        f"similarity ≥ {min_similarity:.2f})."
    )
    record.prisma_counts["bank_reused"] = len(seeds)
    record.prisma_counts["bank_reused_validated"] = n_val
    return seeds


# ── internals ───────────────────────────────────────────────────────────────────

def _query_text(record) -> str:
    """Text describing THIS KER's mechanism, for similarity matching."""
    parts = [
        record.query_mechanism_rationale or "",
        record.upstream_ke.title or "",
        record.downstream_ke.title or "",
        (record.ker_structure.description or "")[:600],
    ]
    return " ".join(p for p in parts if p).strip() or (
        f"{record.upstream_ke.title} {record.downstream_ke.title}"
    )


def _candidate_text(c: dict) -> str:
    return " ".join(
        p for p in (
            c.get("mechanism") or "",
            c.get("upstream_title") or "",
            c.get("downstream_title") or "",
            c.get("claim") or "",
        ) if p
    ).strip()


def _rank_by_similarity(query_text: str, candidates: list[dict]) -> list[tuple[dict, float]]:
    """Cosine similarity of query mechanism vs each candidate. Degrades to [] on any
    embedding failure (e.g. model unavailable offline)."""
    try:
        import numpy as np
        from sentence_transformers import SentenceTransformer

        model = SentenceTransformer(_EMBED_MODEL)
        cand_texts = [_candidate_text(c) for c in candidates]
        keep = [(c, t) for c, t in zip(candidates, cand_texts) if t]
        if not keep:
            return []
        cands = [c for c, _ in keep]
        texts = [t for _, t in keep]
        q_emb = model.encode([query_text], normalize_embeddings=True)
        c_emb = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        sims = (c_emb @ q_emb.T).flatten()
        scored = sorted(zip(cands, (float(s) for s in sims)), key=lambda x: x[1], reverse=True)
        return scored
    except Exception as exc:  # noqa: BLE001 — reuse is best-effort
        log.warning("statement-bank similarity ranking failed (non-fatal): %s", exc)
        return []


def _build_seed(cand: dict, record, similarity: float) -> GroundedStatement | None:
    """Reconstruct a reusable GroundedStatement from a bank row, tagged as reused."""
    try:
        original = GroundedStatement.model_validate_json(cand["payload"])
    except Exception as exc:  # noqa: BLE001
        log.warning("could not parse banked statement %s: %s", cand.get("statement_id"), exc)
        return None
    return original.model_copy(update={
        "id": str(uuid.uuid4()),
        "evaluation_id": record.id,
        "status": StatementStatus.PENDING,
        "origin": "bank",
        "reused_from_evaluation_id": cand["evaluation_id"],
        "reused_from_ker_id": cand["ker_id"],
        "reused_from_statement_id": cand.get("statement_id"),
        "bank_validation_status": cand["validation_status"],
        "mechanism_similarity": round(similarity, 3),
    })


def _merge_source_metadata(store, record, seeds: list[GroundedStatement]) -> None:
    """Pull the article metadata for reused PMCIDs from their source evaluations so
    reused statements cite correctly. Best-effort; skips on any miss."""
    have = {m.get("pmcid") for m in (record.articles_metadata or [])}
    needed_pmcids = {s.span.pmcid for s in seeds if s.span and s.span.pmcid not in have}
    if not needed_pmcids:
        return
    src_eval_ids = {s.reused_from_evaluation_id for s in seeds if s.reused_from_evaluation_id}
    for eval_id in src_eval_ids:
        try:
            src = store.get_evaluation(eval_id)
        except Exception:  # noqa: BLE001
            continue
        if src is None:
            continue
        for m in src.articles_metadata or []:
            pmcid = m.get("pmcid")
            if pmcid in needed_pmcids and pmcid not in have:
                record.articles_metadata.append(m)
                have.add(pmcid)
                needed_pmcids.discard(pmcid)
        if not needed_pmcids:
            break
