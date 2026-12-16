"""verify_corpus: a stored run's evidence must still match its source.

Ponder keeps no article text, so verification re-fetches each body through the
licence gate. These tests cover 0 changed bodies on a fresh record, exactly 1
after one body differs by a single character, and a refused paper reported as
unverifiable. The network is faked.
"""

from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "verify_corpus.py"


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()


class _FakeStore:
    """Only what verify_corpus touches."""

    def __init__(self, record, bodies):
        self._record = record
        self._bodies = bodies

    def get_evaluation(self, eval_id):
        return self._record if eval_id == self._record.id else None



class _Rec:
    def __init__(self, digests):
        self.id = "e1"
        self.corpus_digest = digests


def _run_main(monkeypatch, record, bodies, argv):
    """Invoke the script's main() against a fake store."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("verify_corpus", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    import backend.retrieval as retrieval
    import backend.retrieval.epmc as epmc_mod
    import backend.store.db as db

    class _FakeEpmc:
        def register_licences(self, articles):
            pass

        def fetch_fulltext_xml(self, pmcid):
            return bodies.get(pmcid)

    monkeypatch.setattr(db, "CausalityStore", lambda *a, **k: _FakeStore(record, bodies))
    monkeypatch.setattr(retrieval, "EpmcClient", _FakeEpmc)
    monkeypatch.setattr(epmc_mod, "fetch_metadata_for_pmcids", lambda ids: [])
    monkeypatch.setattr(sys, "argv", ["verify_corpus.py", *argv, "--refetch"])
    return mod.main()


def test_script_exists_and_documents_itself():
    assert SCRIPT.exists()
    out = subprocess.run([sys.executable, str(SCRIPT), "--help"],
                         capture_output=True, text=True, cwd=ROOT)
    assert out.returncode == 0
    assert "corpus_digest" in out.stdout


def test_unchanged_corpus_reports_zero_changed(monkeypatch, capsys):
    bodies = {"PMC1": "<article>one</article>", "PMC2": "<article>two</article>"}
    rec = _Rec({k: _sha(v) for k, v in bodies.items()})
    rc = _run_main(monkeypatch, rec, bodies, [rec.id])
    out = capsys.readouterr().out
    assert rc == 0
    assert "2 unchanged, 0 changed" in out


def test_one_character_change_is_detected(monkeypatch, capsys):
    """The acceptance criterion: exactly one changed body after a one-character
    mutation, and a non-zero exit so it can gate a replay."""
    original = {"PMC1": "<article>one</article>", "PMC2": "<article>two</article>"}
    rec = _Rec({k: _sha(v) for k, v in original.items()})
    mutated = dict(original)
    mutated["PMC2"] = "<article>twO</article>"          # one character
    rc = _run_main(monkeypatch, rec, mutated, [rec.id])
    out = capsys.readouterr().out
    assert rc == 1
    assert "1 unchanged, 1 changed" in out
    assert "CHANGED PMC2" in out


def test_a_body_missing_from_the_cache_is_unverifiable_not_unchanged(monkeypatch, capsys):
    """'Cannot verify' and 'verified as unchanged' must not collapse together."""
    rec = _Rec({"PMC1": _sha("<article>one</article>"), "PMC9": _sha("gone")})
    rc = _run_main(monkeypatch, rec, {"PMC1": "<article>one</article>"}, [rec.id])
    out = capsys.readouterr().out
    assert rc == 1
    assert "1 unverifiable" in out
    assert "MISSING PMC9" in out


def test_a_record_without_digests_says_so_rather_than_passing(monkeypatch, capsys):
    """A pre-digest record cannot be verified — only re-run. Reporting it as clean
    would be the same class of error as the acceptance rate printing 100%."""
    rec = _Rec({})
    rc = _run_main(monkeypatch, rec, {}, [rec.id])
    err = capsys.readouterr().err
    assert rc == 2
    assert "no corpus_digest" in err
    assert "cannot be verified" in err


def test_unknown_evaluation_exits_two(monkeypatch, capsys):
    rec = _Rec({"PMC1": "x"})
    rc = _run_main(monkeypatch, rec, {}, ["does-not-exist"])
    assert rc == 2
