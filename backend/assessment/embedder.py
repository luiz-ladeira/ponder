"""One sentence embedder per process.

``SentenceTransformer(...)`` reads the model from disk and used to be built inside
every call that needed it (statement-bank ranking, once per assessment). It is
built once here, on first use, and shared. Tests replace ``encode`` with a stub, so
no model is ever downloaded in a test run.
"""

from __future__ import annotations

import threading

import numpy as np

MODEL_NAME = "all-MiniLM-L6-v2"   # the same model as the passage store

_model = None
_lock = threading.Lock()


def _get_model():
    global _model
    with _lock:
        if _model is None:
            from sentence_transformers import SentenceTransformer
            _model = SentenceTransformer(MODEL_NAME)
        return _model


def encode(texts: list[str]) -> np.ndarray:
    """Unit-length float32 vectors, one row per text."""
    vectors = _get_model().encode(list(texts), normalize_embeddings=True,
                                  show_progress_bar=False)
    return np.asarray(vectors, dtype=np.float32)
