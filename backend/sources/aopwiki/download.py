"""
NA-19: obtaining the AOP-Wiki XML export, and saying how current it is.

This moved out of ``backend/api/settings_mgr.py`` (lines 131-203 of the
pre-NA-19 file). Downloading a source's data and scraping its release page are
properties of the source, not of the settings screen that happens to trigger
them; leaving them in the API layer is what made a second source impossible to
add without editing the settings manager.

``settings_mgr`` keeps the job orchestration — the progress stream, the
destination path, the write of ``.meta.json`` — and asks this module for the
URLs and the release discovery. Nothing here touches Ponder's configuration.
"""

from __future__ import annotations

import logging
import re
import time
from typing import Any

import httpx

from . import links

log = logging.getLogger(__name__)

#: Known XML download URLs, tried in order.
DOWNLOAD_URLS: tuple[str, ...] = links.DOWNLOAD_URLS
NIGHTLY_URL: str = links.NIGHTLY_URL
DOWNLOADS_PAGE: str = links.DOWNLOADS_PAGE

#: Quarterly releases are named by date on the downloads page.
QUARTERLY_RE = re.compile(r"aop-wiki-xml-(\d{4}-\d{2}-\d{2})\.gz")

#: In-process TTL cache, so a status poll does not hit the downloads page each
#: time. An injected fetcher bypasses it, so a test is never served a cached
#: answer from another test.
_latest_cache: dict[str, Any] = {"ts": 0.0, "value": None}
LATEST_TTL_S = 3600.0


def quarterly_url(release_date: str) -> str:
    """The XML export of one quarterly release, by ``YYYY-MM-DD`` date."""
    return links.quarterly_url(release_date)


def _default_fetch_html(url: str) -> str:
    with httpx.Client(timeout=20, follow_redirects=True) as client:
        r = client.get(url, headers={"Accept": "text/html"})
        r.raise_for_status()
        return r.text


def discover_latest_quarterly(force: bool = False, fetch_html=None) -> dict[str, Any]:
    """The newest quarterly XML release the source publishes.

    Returns ``{"date": "YYYY-MM-DD" | None, "url": str | None, "error": str | None}``.
    ISO date strings sort chronologically, so the maximum string is the newest
    release. A network or parse failure is REPORTED in ``error`` and never
    raised: a status page that cannot reach the source should say so, not 500.
    """
    now = time.time()
    use_cache = fetch_html is None
    cached = _latest_cache["value"]
    if not force and use_cache and cached is not None and (
            now - _latest_cache["ts"]) < LATEST_TTL_S:
        return cached
    fetch_html = fetch_html or _default_fetch_html
    try:
        html = fetch_html(DOWNLOADS_PAGE)
        dates = sorted(set(QUARTERLY_RE.findall(html)))
        if dates:
            latest = dates[-1]
            value = {"date": latest, "url": quarterly_url(latest), "error": None}
        else:
            value = {"date": None, "url": None,
                     "error": "No quarterly releases found on downloads page"}
    except Exception as exc:   # noqa: BLE001 — report, never raise
        value = {"date": None, "url": None, "error": str(exc)}
    if use_cache:
        _latest_cache["ts"] = now
        _latest_cache["value"] = value
    return value


def reset_cache() -> None:
    """Forget the discovered release. For tests and for a forced refresh."""
    _latest_cache["ts"] = 0.0
    _latest_cache["value"] = None
