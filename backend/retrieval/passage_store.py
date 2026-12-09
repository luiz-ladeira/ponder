"""
Hybrid passage retrieval: BM25 + cosine similarity over sentence-transformer embeddings.
Enforces the no-quote-without-span invariant: every returned passage has a verified span.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer

from backend.models import PassageSpan

if TYPE_CHECKING:
    # Import only for type hints. A runtime import here would create a cycle:
    # retrieval.__init__ → jats → assessment.__init__ → assessor → passage_store
    # → jats (partially initialised). `Paragraph` is used only in annotations.
    from .jats import Paragraph

log = logging.getLogger(__name__)

_MODEL_NAME = "all-MiniLM-L6-v2"  # small, fast, MIT licence
_BM25_WEIGHT = 0.5
_EMBED_WEIGHT = 0.5
_MIN_SCORE = 0.10  # discard passages below this hybrid score
_MIN_PASSAGE_WORDS = 20  # too short lacks context
_MAX_PASSAGE_WORDS = 500  # too long confuses span extraction
_MAX_PASSAGE_CHARS = 2000  # hard limit for token budget


@dataclass
class RetrievedPassage:
    paragraph: Paragraph
    hybrid_score: float
    quote: str       # verbatim substring confirmed to exist in paragraph.text
    span: PassageSpan


class PassageStore:
    """Build an index over a list of Paragraphs, then retrieve for a query."""

    def __init__(self, paragraphs: list[Paragraph], lazy_embed: bool = True) -> None:
        self._paragraphs = paragraphs
        self._tokenized = [_tokenize(p.text) for p in paragraphs]
        self._bm25 = BM25Okapi(self._tokenized) if paragraphs else None
        self._embeddings: np.ndarray | None = None
        self._model: SentenceTransformer | None = None
        if not lazy_embed and paragraphs:
            self._build_embeddings()

    def _build_embeddings(self) -> None:
        log.info("Building sentence embeddings for %d paragraphs…", len(self._paragraphs))
        self._model = SentenceTransformer(_MODEL_NAME)
        texts = [p.text for p in self._paragraphs]
        self._embeddings = self._model.encode(texts, show_progress_bar=False, normalize_embeddings=True)

    def retrieve(self, query: str, top_k: int = 10) -> list[RetrievedPassage]:
        """Return top-k passages by hybrid score. Only passages with confirmed spans returned."""
        if not self._paragraphs:
            return []

        bm25_scores = np.array(self._bm25.get_scores(_tokenize(query)))
        bm25_norm = _norm01(bm25_scores)

        if self._embeddings is None:
            self._build_embeddings()
        q_emb = self._model.encode([query], normalize_embeddings=True)
        embed_scores = (self._embeddings @ q_emb.T).flatten()
        embed_norm = _norm01(embed_scores)

        hybrid = _BM25_WEIGHT * bm25_norm + _EMBED_WEIGHT * embed_norm
        top_indices = np.argsort(hybrid)[::-1][:top_k * 2]  # over-fetch then filter

        results: list[RetrievedPassage] = []
        for i in top_indices:
            if hybrid[i] < _MIN_SCORE:
                break
            para = self._paragraphs[i]

            # Step 4: Filter by passage length (word count + char count)
            if not _passage_within_bounds(para.text):
                log.debug("Passage filtered (length): %d words, %d chars; pmcid=%s",
                    len(para.text.split()), len(para.text), para.pmcid)
                continue

            quote = _extract_quote(para.text, query)
            if not quote:
                continue
            span_offsets = para.span_for_quote(quote)
            if span_offsets is None:
                # Quote extraction produced something not in the text — skip.
                log.warning("span_for_quote failed (skipping): pmcid=%s quote=%r", para.pmcid, quote[:60])
                continue
            span = PassageSpan(
                pmcid=para.pmcid,
                section_xpath=para.section_xpath,
                paragraph_index=para.paragraph_index,
                char_start=span_offsets[0],
                char_end=span_offsets[1],
                verbatim_quote=quote,
            )
            results.append(RetrievedPassage(
                paragraph=para,
                hybrid_score=float(hybrid[i]),
                quote=quote,
                span=span,
            ))
            if len(results) >= top_k:
                break
        return results


def _tokenize(text: str) -> list[str]:
    return re.findall(r"\b\w+\b", text.lower())


def _norm01(arr: np.ndarray) -> np.ndarray:
    lo, hi = arr.min(), arr.max()
    if hi == lo:
        return np.zeros_like(arr, dtype=float)
    return (arr - lo) / (hi - lo)


def _passage_within_bounds(text: str) -> bool:
    """Check if passage length is within optimal bounds for span extraction."""
    word_count = len(text.split())
    char_count = len(text)
    return (_MIN_PASSAGE_WORDS <= word_count <= _MAX_PASSAGE_WORDS and
            char_count <= _MAX_PASSAGE_CHARS)


def _extract_quote(text: str, query: str, max_len: int = 300) -> str | None:
    """
    Extract the most relevant verbatim substring from text for a given query.
    Returns None only if no suitable substring can be confirmed in the text.
    Strategy: find the sentence containing the highest-scoring query term overlap.
    """
    sentences = re.split(r"(?<=[.!?])\s+", text)
    query_terms = set(_tokenize(query))
    best_score = 0
    best_sentence = None
    for sent in sentences:
        terms = set(_tokenize(sent))
        overlap = len(terms & query_terms)
        if overlap > best_score:
            best_score = overlap
            best_sentence = sent
    if best_sentence is None or best_score == 0:
        return None
    # Confirm it actually exists verbatim in the text
    if best_sentence not in text:
        return None
    return best_sentence[:max_len]
