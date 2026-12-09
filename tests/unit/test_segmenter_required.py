"""A missing sentence segmenter must stop a run, not degrade it silently.

Without pysbd every grounded quote is widened to its whole paragraph. A run made
that way is a different evidence base from one made with it, yet was stored
under the same KER, and the only sign was one warning per paragraph (~1000 in a
single run) in the server log.
"""
from __future__ import annotations

import logging
import os
import sys
import tempfile
from importlib.abc import MetaPathFinder

import pytest
from fastapi.testclient import TestClient

from backend.assessment import span_canonical as sc


class _BlockPysbd(MetaPathFinder):
    def find_spec(self, name, path=None, target=None):
        if name == "pysbd" or name.startswith("pysbd."):
            raise ModuleNotFoundError("No module named 'pysbd'")
        return None


@pytest.fixture()
def no_pysbd(monkeypatch):
    blocker = _BlockPysbd()
    saved = {k: v for k, v in sys.modules.items() if k.split(".")[0] == "pysbd"}
    for k in saved:
        del sys.modules[k]
    sys.meta_path.insert(0, blocker)
    sc._segmenter.cache_clear()
    monkeypatch.setattr(sc, "_missing_logged", False)
    try:
        yield
    finally:
        sys.meta_path.remove(blocker)
        sys.modules.update(saved)
        sc._segmenter.cache_clear()


def test_missing_segmenter_is_reported_once_not_per_paragraph(no_pysbd, caplog):
    assert sc.segmenter_available() is False
    with caplog.at_level(logging.WARNING, logger=sc.log.name):
        for _ in range(50):
            assert sc.sentence_bounds("One sentence. Another one.") == [(0, 26)]
    hits = [r for r in caplog.records if "pysbd" in r.getMessage()
            or "segment" in r.getMessage()]
    assert len(hits) == 1, [r.getMessage() for r in hits]
    assert sc.SEGMENTER_INSTALL_HINT in hits[0].getMessage()


def test_a_run_is_refused_while_the_segmenter_is_missing(no_pysbd, monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setenv("DB_PATH", os.path.join(tmp, "t.duckdb"))
        monkeypatch.setenv("PONDER_DATA_DIR", tmp)
        monkeypatch.setenv("PONDER_AUTH", "off")
        import importlib

        import backend.api.app as app_mod
        importlib.reload(app_mod)
        with TestClient(app_mod.app) as c:
            r = c.post("/evaluate", json={"ker_id": "302", "force_new": True})
            assert r.status_code == 503, r.text
            assert "pysbd" in r.json()["detail"]
            assert sc.SEGMENTER_INSTALL_HINT in r.json()["detail"]
            s = c.get("/settings/status").json()
            assert s["sentence_segmenter"] is None


def test_the_segmenter_is_present_in_the_test_environment():
    # The suite runs on .venv-agent. If pysbd vanished from it too, every span
    # test above would be checking paragraph fallbacks without saying so.
    assert sc.segmenter_version() == "pysbd 0.3.4"
