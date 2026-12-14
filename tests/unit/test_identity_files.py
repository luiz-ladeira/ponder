"""NF-01a: the repository identity files agree, whatever the licence value is.

``CITATION.cff``, ``codemeta.json`` and ``pyproject.toml`` state the same name,
the same version and the same licence. The test compares them against each
other rather than against a hard-coded licence string, so it keeps working on
the day a licence is chosen — and fails on the day one of the three is bumped
alone.

No ``LICENSE`` file is asserted ABSENT: Ponder is all rights reserved, and a
LICENSE file would grant something.
"""

from __future__ import annotations

import json
import tomllib
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def identity() -> dict[str, dict]:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    citation = yaml.safe_load((ROOT / "CITATION.cff").read_text(encoding="utf-8"))
    codemeta = json.loads((ROOT / "codemeta.json").read_text(encoding="utf-8"))
    return {"pyproject": pyproject, "citation": citation, "codemeta": codemeta}


def test_all_three_files_exist():
    for name in ("CITATION.cff", "codemeta.json", "pyproject.toml"):
        assert (ROOT / name).exists(), f"{name} is missing"


def test_they_agree_on_the_name(identity):
    project = identity["pyproject"]["project"]["name"]
    assert identity["citation"]["title"].lower() == project.lower()
    assert identity["codemeta"]["name"].lower() == project.lower()


def test_they_agree_on_the_version(identity):
    version = identity["pyproject"]["project"]["version"]
    assert str(identity["citation"]["version"]) == version
    assert str(identity["codemeta"]["version"]) == version


def test_they_agree_on_the_licence_whatever_it_is(identity):
    """The comparison is between the files, never against a fixed value."""
    declared = identity["pyproject"]["project"]["license"]
    licence = declared if isinstance(declared, str) else declared.get("text", "")
    assert licence, "pyproject declares no licence"
    assert str(identity["citation"]["license"]) == licence
    assert str(identity["codemeta"]["license"]) == licence


def test_the_version_also_matches_the_two_in_code(identity):
    """``backend.version`` and ``backend.app_info`` are two more copies of it."""
    from backend.app_info import APP_VERSION as INFO_VERSION
    from backend.version import APP_VERSION

    version = identity["pyproject"]["project"]["version"]
    assert APP_VERSION == version
    assert INFO_VERSION == version


def test_no_license_file_is_committed():
    """All rights reserved: a LICENSE file would grant something (owner decision)."""
    for name in ("LICENSE", "LICENSE.txt", "LICENSE.md", "COPYING"):
        assert not (ROOT / name).exists(), f"{name} must not be committed"


def test_the_identity_files_state_the_independent_tool_scope(identity):
    from backend.synthesis.policy_text import INDEPENDENCE_STATEMENT

    first_sentence = INDEPENDENCE_STATEMENT.split(".")[0]
    for key in ("citation", "codemeta"):
        text = (identity[key].get("abstract") or identity[key].get("description") or "")
        assert "independent third-party tool" in text, \
            f"{key} does not state the independent-tool scope (OD-07)"
        assert first_sentence.split(",")[0] in text
