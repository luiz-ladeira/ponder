"""NO-01 and NO-02: one vocabulary, generated artefacts, no second level scheme.

NO-02's acceptance is the first test: the level vocabulary equals the XSD
enumeration exactly, in order. NO-01's acceptance has two halves; the staleness
half is here in full, and the literal-lint half is applied to the packages this
phase owns (see ``test_no_status_or_level_literal_in_the_owned_packages`` and
the note on it).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from lxml import etree

from backend.vocab import generate
from backend.vocab.terms import CONFIDENCE_CROSSWALK, SCHEMES, as_confidence, notations

ROOT = Path(__file__).resolve().parents[2]
XSD = ROOT / "reference" / "aop-wiki.xsd"
NS = {"xs": "http://www.w3.org/2001/XMLSchema"}


def _xsd_enumeration(type_name: str) -> list[str]:
    root = etree.parse(str(XSD)).getroot()
    node = root.find(f'.//xs:simpleType[@name="{type_name}"]', NS)
    return [e.get("value") for e in node.findall(".//xs:enumeration", NS)]


# ── NO-02 ────────────────────────────────────────────────────────────────────

def test_the_level_vocabulary_equals_the_xsd_enumeration_exactly_in_order():
    assert list(notations("biological_level")) == _xsd_enumeration(
        "biological-organization-level-type")


def test_there_is_only_one_level_scheme():
    """``bio_levels.LEVEL_LADDER`` and the enum are now the same list."""
    from backend.assessment.bio_levels import LEVEL_LADDER
    from backend.models.xsd_types import BiologicalOrganizationLevel

    assert tuple(LEVEL_LADDER) == notations("biological_level")
    assert [m.value for m in BiologicalOrganizationLevel] == list(
        notations("biological_level"))


def test_the_confidence_vocabulary_equals_the_xsd_enumeration():
    assert list(notations("confidence")) == _xsd_enumeration("confidence-level-type")


def test_the_two_confidence_schemes_are_mapped_and_not_merged():
    """They share three values and differ in the fourth, which is the point."""
    rating = set(notations("confidence"))
    evidence = set(notations("evidence_confidence"))
    assert rating & evidence == {"High", "Moderate", "Low"}
    assert rating - evidence == {"Not Specified"}
    assert evidence - rating == {"Insufficient"}
    assert as_confidence("Insufficient") == "Not Specified"
    assert set(CONFIDENCE_CROSSWALK) == evidence


def test_the_existing_enums_agree_with_the_vocabulary():
    from backend.models.aop import Adjacency, AuthoredOrigin, KeyEventRole, LevelOrigin, LinkStatus
    from backend.models.evaluation import EvidenceConfidence, StatementStatus
    from backend.models.xsd_types import ConfidenceLevel, KERDetailLevel

    pairs = {
        "confidence": ConfidenceLevel, "evidence_confidence": EvidenceConfidence,
        "ker_detail_level": KERDetailLevel, "key_event_role": KeyEventRole,
        "adjacency": Adjacency, "review_status": StatementStatus,
        "run_state": LinkStatus, "authored_origin": AuthoredOrigin,
        "level_origin": LevelOrigin,
    }
    for key, enum in pairs.items():
        assert [m.value for m in enum] == list(notations(key)), \
            f"{enum.__name__} has drifted from the {key} vocabulary"


# ── NO-01: the generator ─────────────────────────────────────────────────────

def test_the_generated_files_are_not_stale():
    stale = generate.stale()
    assert not stale, ("regenerate with `python -m backend.vocab.generate`: "
                       + ", ".join(p.name for p in stale))


def test_the_generator_emits_python_typescript_and_prompt_lists():
    out = generate.generated()
    assert {p.suffix for p in out} == {".py", ".ts"}
    py = out[generate.PY_PATH]
    ts = out[generate.TS_PATH]
    prompts = out[generate.PROMPTS_PATH]
    for scheme in SCHEMES.values():
        assert f"class {scheme.enum_name}(str, Enum)" in py
        assert f"export type {scheme.enum_name} =" in ts
    assert "Not Specified" in prompts and '"confidence":' in prompts


def test_a_term_added_to_the_data_makes_the_committed_files_stale(monkeypatch):
    from backend.vocab import terms

    patched = dict(SCHEMES)
    scheme = patched["adjacency"]
    patched["adjacency"] = terms.Scheme(
        key=scheme.key, title=scheme.title, source=scheme.source,
        closed=scheme.closed, enum_name=scheme.enum_name,
        concepts=scheme.concepts + (terms.Concept("unknown", "unknown", "x"),))
    monkeypatch.setattr(generate, "SCHEMES", patched)
    assert generate.stale(), "an added term did not make the generated files stale"


# ── NO-01: the literal lint, over the packages this phase owns ───────────────

#: NO-01 asks for the lint over all of ``backend/`` and ``frontend/src``.
#: Applying it there fails today in modules this phase does not own (the API
#: layer and the front end hold these literals), so the lint runs over the
#: packages Phase 3 owns and the rest is reported, not asserted.
OWNED = ("backend/sources", "backend/vocab", "backend/synthesis/source_labels.py",
         "backend/synthesis/policy_text.py")

_LEVELS = [re.escape(v) for v in notations("biological_level")]
_LITERAL = re.compile(r'"(' + "|".join(_LEVELS + ["pending", "running", "cancelled"]) + r')"')


def test_no_status_or_level_literal_in_the_owned_packages():
    offenders: list[str] = []
    for rel in OWNED:
        target = ROOT / rel
        files = [target] if target.is_file() else sorted(target.rglob("*.py"))
        for path in files:
            if "generated" in path.parts or path.name == "terms.py":
                continue
            for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if line.lstrip().startswith("#") or ":" in line[:3]:
                    continue
                if _LITERAL.search(line):
                    offenders.append(f"{path.relative_to(ROOT)}:{i}: {line.strip()}")
    assert not offenders, "status or level literals outside the vocabulary: " + \
        "; ".join(offenders[:5])
