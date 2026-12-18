"""
NCBI PMC (E-utilities efetch): the second full-text source, for DOWNLOADS only.

Searches always run on Europe PMC. When Europe PMC will not serve an article body,
``EpmcClient`` asks this client for the same PMCID. The licence gate, the byte cap,
the digest pin and the cache all run on the body afterwards, exactly as they do for
a Europe PMC body, so this module only fetches.

Rules kept here:
  * https on one allowlisted host (the same rule as ``EPMC_API_BASE``);
  * ``tool=ponder`` always; ``api_key`` only when ``NCBI_API_KEY`` is set;
    ``email`` only when the optional ``NCBI_EMAIL`` setting is set. Ponder has no
    contact address of its own, so none is sent by default;
  * a throttle that keeps under the NCBI limits (3 requests a second without a
    key, 10 with one);
  * the key and the address are never logged and never put in an error message.
"""

from __future__ import annotations

import logging
import os
import threading
import time
from urllib.parse import urlparse

import httpx
from tenacity import (
    Retrying, retry_if_exception, stop_after_attempt, wait_random_exponential,
)

from backend.retrieval.licence import MAX_FULLTEXT_BYTES

log = logging.getLogger(__name__)

_DEFAULT_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
_ALLOWED_HOSTS = frozenset({"eutils.ncbi.nlm.nih.gov"})
_MIN_GAP_NO_KEY = 0.4     # 3 requests a second is the NCBI limit without a key
_MIN_GAP_WITH_KEY = 0.12  # 10 requests a second with one
_TIMEOUT = 30
_ATTEMPTS = 3

# httpx logs every request URL at INFO, and the URL carries the key and address.
logging.getLogger("httpx").setLevel(logging.WARNING)


class NcbiUnavailable(RuntimeError):
    """NCBI PMC did not serve the article. The message is safe to show: it never
    holds the request URL, the key or the address."""


class NcbiTooLarge(RuntimeError):
    """The body is over the byte cap."""


def checked_ncbi_base(raw: str | None) -> str:
    """The E-utilities base URL, which must be https on an allowlisted host.
    ``PONDER_DEV_EPMC_BASE=1`` lifts the rule for local development."""
    base = (raw or _DEFAULT_BASE).rstrip("/")
    parsed = urlparse(base)
    if parsed.scheme == "https" and parsed.hostname in _ALLOWED_HOSTS:
        return base
    if os.getenv("PONDER_DEV_EPMC_BASE") == "1":
        log.warning("NCBI_EUTILS_BASE %r is outside the allowlist (PONDER_DEV_EPMC_BASE=1).", base)
        return base
    raise RuntimeError(
        f"NCBI_EUTILS_BASE {base!r} must be https on one of {sorted(_ALLOWED_HOSTS)}.")


_EFETCH_URL = f"{checked_ncbi_base(os.getenv('NCBI_EUTILS_BASE'))}/efetch.fcgi"

#: The throttle is process-wide: the NCBI limit is per address, not per client.
_gate = threading.Lock()
_last_request = 0.0


def _setting(key: str) -> str:
    from backend.api.settings_mgr import get_setting
    return (get_setting(key) or "").strip()


def request_params(pmcid: str) -> dict[str, str]:
    """The efetch query for one PMCID: ``tool`` always, ``api_key`` and ``email``
    only when set."""
    params = {"db": "pmc", "id": pmcid.upper().removeprefix("PMC"),
              "rettype": "xml", "tool": "ponder"}
    key = _setting("NCBI_API_KEY")
    if key:
        params["api_key"] = key
    email = _setting("NCBI_EMAIL")
    if email:
        params["email"] = email
    return params


def _throttle(has_key: bool) -> None:
    global _last_request
    gap = _MIN_GAP_WITH_KEY if has_key else _MIN_GAP_NO_KEY
    with _gate:
        wait = _last_request + gap - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        _last_request = time.monotonic()


def _retryable(exc: BaseException) -> bool:
    if isinstance(exc, (httpx.TimeoutException, httpx.ConnectError)):
        return True
    return (isinstance(exc, httpx.HTTPStatusError)
            and exc.response.status_code in (429, 500, 502, 503, 504))


def _why(exc: BaseException) -> str:
    if isinstance(exc, httpx.HTTPStatusError):
        return f"HTTP {exc.response.status_code}"
    return exc.__class__.__name__


def get_once(pmcid: str, timeout: float = _TIMEOUT) -> str | None:
    """One request, no retry: the article XML, or None when NCBI holds none."""
    params = request_params(pmcid)
    _throttle("api_key" in params)
    with httpx.Client(timeout=timeout) as client, \
            client.stream("GET", _EFETCH_URL, params=params) as r:
        r.raise_for_status()
        body = bytearray()
        for chunk in r.iter_bytes():
            body += chunk
            if len(body) > MAX_FULLTEXT_BYTES:
                raise NcbiTooLarge(
                    f"Full text for {pmcid} exceeds the {MAX_FULLTEXT_BYTES} byte cap.")
        text = body.decode(r.encoding or "utf-8", errors="replace")
    # A missing or embargoed article is HTTP 200 with a short <error> body.
    return text if "<article" in text else None


def fetch_pmc_xml(pmcid: str) -> str | None:
    """The JATS XML of ``pmcid`` from NCBI, or None when NCBI holds no full text.

    Raises ``NcbiUnavailable`` after the retries, and ``NcbiTooLarge`` over the cap.
    """
    try:
        for attempt in Retrying(
                stop=stop_after_attempt(_ATTEMPTS),
                wait=wait_random_exponential(min=2, max=10),
                retry=retry_if_exception(_retryable), reraise=True):
            with attempt:
                return get_once(pmcid)
    except httpx.HTTPError as exc:
        # ``from None``: an httpx error's text is the request URL, key included.
        raise NcbiUnavailable(
            f"NCBI PMC did not serve {pmcid} ({_why(exc)}).") from None
    return None
