"""NF-02: the sources register is complete, and nothing is attributed off-register.

The tracker's acceptance: the test fails on any entry missing a version,
licence, access date or checksum where applicable, and fails on a name in
``NOTICE`` that is absent from the register.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.sources import register

ROOT = Path(__file__).resolve().parents[2]
NOTICE = ROOT / "NOTICE"


def test_the_register_exists_and_parses():
    data = register.load()
    assert data["meta"]["seeded_from"].endswith("PONDER_REVISED_PLAN_2026-12-09.md")
    assert len(register.entries()) >= 19


def test_every_entry_is_complete():
    problems = register.incomplete_entries()
    assert not problems, "incomplete register entries: " + "; ".join(
        f"{name}: {what}" for name, what in problems)


def test_an_entry_missing_a_licence_fails(tmp_path):
    bad = tmp_path / "SOURCES.yaml"
    bad.write_text(
        "meta: {}\nsources:\n"
        "  - name: A source\n    identifier: x\n    version: '1'\n"
        "    access_date: '2026-12-09'\n    used_for: y\n    verified: full\n")
    problems = register.incomplete_entries(bad)
    assert ("A source", "missing licence") in problems


def test_an_entry_that_pins_a_file_without_a_checksum_fails(tmp_path):
    bad = tmp_path / "SOURCES.yaml"
    bad.write_text(
        "meta: {}\nsources:\n"
        "  - name: A pinned file\n    identifier: x\n    version: '1'\n"
        "    licence: CC0\n    access_date: '2026-12-09'\n    used_for: y\n"
        "    verified: full\n    checksum_applicable: true\n    checksum: null\n")
    assert ("A pinned file", "pins a file but records no checksum") in \
        register.incomplete_entries(bad)


def test_the_active_snapshot_row_carries_the_digest_the_code_pins():
    row = next(e for e in register.entries()
               if e["name"] == "AOP-Wiki quarterly XML export")
    assert row["checksum"].startswith("sha256:")
    assert len(row["checksum"].split(":")[1]) == 64
    assert row["version"].startswith("2026-10-01")


def test_a_name_attributed_in_notice_must_be_in_the_register():
    if not NOTICE.exists():
        pytest.skip("no NOTICE file is committed; see the owner decision on "
                    "whether one is added (NF-01 named it, NF-01a did not)")
    attributed = [line.strip() for line in NOTICE.read_text().splitlines()
                  if line.strip() and not line.strip().startswith("#")]
    unknown = register.unregistered_names(attributed)
    assert not unknown, f"attributed but not registered: {unknown}"


def test_a_source_not_yet_pinned_says_why_and_names_the_task():
    """A blank checksum reads like "none applies"; a pending one says otherwise."""
    pending = register.pending_checksums()
    assert pending, "the register claims every pinned file already has a digest"
    for name, reason in pending:
        assert reason, f"{name} has no checksum and no reason for it"
    assert "AOP-Wiki XML schema" not in {n for n, _ in pending}, \
        "a file committed in this repository can always be hashed"


def test_the_vendored_xsd_digest_matches_the_file():
    import hashlib

    row = next(e for e in register.entries() if e["name"] == "AOP-Wiki XML schema")
    actual = hashlib.sha256((ROOT / "reference" / "aop-wiki.xsd").read_bytes()).hexdigest()
    assert row["checksum"] == f"sha256:{actual}"
