"""The installed application version, as one importable constant.

``run_provenance`` previously imported ``APP_VERSION`` from here inside a bare
``try/except`` and recorded ``code_version=None`` when the import failed — which
it always did, because this module did not exist. A fingerprint field that is
silently None is worse than an absent one: it reads as "no version" rather than
"never captured".

The value is kept in step with ``pyproject.toml``'s ``version``; the test suite
asserts they agree, so the two cannot drift unnoticed.
"""

from __future__ import annotations

APP_VERSION = "0.3.0.dev0"

__all__ = ["APP_VERSION"]
