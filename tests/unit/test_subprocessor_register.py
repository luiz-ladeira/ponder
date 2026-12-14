"""Phase 4 (NT-03): the sub-processor register covers every outbound host in the code.

The register in ``docs/legal/SUBPROCESSORS.md`` is part of the terms. A host that
the code contacts, or links a user to, and that the register does not list, is an
undisclosed data flow. This test fails in that case.

It does not check the other direction: the register may list a host the code does
not name yet, such as a provider whose adapter is planned.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCANNED = (ROOT / "backend", ROOT / "frontend" / "src", ROOT / "scripts")
SUFFIXES = {".py", ".ts", ".tsx"}
REGISTER = ROOT / "docs" / "legal" / "SUBPROCESSORS.md"

_URL = re.compile(r"https?://([A-Za-z0-9][A-Za-z0-9._-]*[A-Za-z0-9])")
_LOCAL = ("127.", "localhost", "0.0.0.0", "::1")


def _hosts_in_code() -> dict[str, str]:
    """host -> first file that names it."""
    found: dict[str, str] = {}
    for root in SCANNED:
        for p in sorted(root.rglob("*")):
            if p.suffix not in SUFFIXES or not p.is_file():
                continue
            if "__pycache__" in p.parts:
                continue
            for m in _URL.finditer(p.read_text(encoding="utf-8", errors="replace")):
                host = m.group(1).lower()
                if "." not in host or host.startswith(_LOCAL):
                    continue
                found.setdefault(host, str(p.relative_to(ROOT)))
    return found


def _hosts_in_register() -> set[str]:
    text = REGISTER.read_text(encoding="utf-8")
    return {m.group(1).lower() for m in re.finditer(r"`([a-z0-9][a-z0-9._-]*\.[a-z]{2,})`", text)}


def test_register_exists_and_lists_hosts():
    assert REGISTER.exists(), f"{REGISTER} is missing"
    assert len(_hosts_in_register()) >= 10


def test_every_outbound_host_is_registered():
    code = _hosts_in_code()
    registered = _hosts_in_register()
    missing = {h: where for h, where in code.items() if h not in registered}
    assert not missing, (
        "these hosts are named by the code and absent from "
        "docs/legal/SUBPROCESSORS.md:\n"
        + "\n".join(f"  {h}  (first seen in {where})" for h, where in sorted(missing.items()))
    )
