"""
Is the literature we depend on answering? One cheap probe per source.

Europe PMC search is required for every assessment. Full text can come from
Europe PMC or, when the ``PMC_FALLBACK`` setting is on, from NCBI PMC. The probes
read one tiny open-access article (PMC3257301) and run one search of page size 1.
The answer is cached for a minute per process so many users do not multiply the
probes; ``refresh`` skips the cache but not more than once every ten seconds.
"""

from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any, Callable

import httpx

from backend.retrieval import epmc, ncbi_pmc

PROBE_PMCID = "PMC3257301"
PROBE_TIMEOUT = 8.0          # NCBI PMC
SEARCH_TIMEOUT = 30.0        # Europe PMC search answers in 1 to 5 s on a normal day
FULLTEXT_TIMEOUT = 40.0      # a small article can take 10 to 30 s on a busy day
KNOWN_DOWN_TIMEOUT = 30.0    # one try, once downloads have already moved to NCBI PMC
EPMC_ATTEMPTS = 3           # a Europe PMC probe is "down" only after this many failures
RETRY_PAUSE = 2.0
CACHE_SECONDS = 60.0
MIN_REFRESH_GAP = 10.0
#: Full text that arrives but takes longer than this (retry pauses included) is
#: "degraded", and downloads go to NCBI PMC while it stays that way. A normal day
#: is 10 to 27 s for the probe article. "Down" means no answer in any attempt.
SLOW_SECONDS = 25.0
#: A start accepts a status up to this old rather than waiting for a new check.
START_MAX_AGE = 300.0

_lock = threading.Lock()
_cached: dict[str, Any] | None = None
_probed_at = 0.0

_Probe = tuple[bool, str, float]   # ok, detail, seconds taken


def _timed(call: Callable[[], str], attempts: int = 1) -> _Probe:
    """Run ``call`` (which returns a detail or raises), up to ``attempts`` times
    until it answers; never raise. The seconds taken cover every attempt, so an
    answer that needed a retry reads as slow."""
    start = time.monotonic()
    detail = ""
    for attempt in range(attempts):
        if attempt:
            time.sleep(RETRY_PAUSE)
        try:
            return True, call(), time.monotonic() - start
        except httpx.HTTPStatusError as exc:
            detail = f"HTTP {exc.response.status_code}"
        except httpx.TimeoutException:
            detail = "timed out"
        except Exception as exc:   # noqa: BLE001 — a probe reports, it does not fail
            # The class only: an httpx message holds the request URL.
            detail = exc.__class__.__name__
    if attempts > 1:
        detail += f" ({attempts} attempts)"
    return False, detail, time.monotonic() - start


def _probe_epmc_search() -> _Probe:
    def call() -> str:
        r = httpx.get(epmc._SEARCH_URL, timeout=SEARCH_TIMEOUT, params={
            "query": "OPEN_ACCESS:Y", "pageSize": 1, "format": "json"})
        r.raise_for_status()
        r.json()
        return "answering"
    return _timed(call, EPMC_ATTEMPTS)


def _probe_epmc_fulltext() -> _Probe:
    # While Europe PMC is already known to be failing, downloads are on NCBI PMC,
    # so one try is enough to notice recovery; three tries of 40 s only make a
    # status check wait for a source nobody is using.
    known_down = epmc.BREAKER.state()["failures"] >= epmc._Breaker.THRESHOLD
    timeout = KNOWN_DOWN_TIMEOUT if known_down else FULLTEXT_TIMEOUT

    def call() -> str:
        r = httpx.get(epmc._FT_URL.format(pmcid=PROBE_PMCID), timeout=timeout)
        r.raise_for_status()
        if "<article" not in r.text:
            raise ValueError("no article")
        return "answering"
    return _timed(call, 1 if known_down else EPMC_ATTEMPTS)


def _probe_ncbi() -> _Probe:
    def call() -> str:
        if ncbi_pmc.get_once(PROBE_PMCID, timeout=PROBE_TIMEOUT) is None:
            raise ValueError("no article")
        return "answering"
    return _timed(call, 2)


def _assemble(search: _Probe, ft: _Probe, ncbi: _Probe | None,
              fallback: bool) -> dict[str, Any]:
    breaker = epmc.BREAKER.state()
    ft_state = "down"
    if ft[0]:
        slow = ft[2] > SLOW_SECONDS
        ft_state = "degraded" if slow or breaker["failures"] else "up"
    ft_detail = ft[1]
    if breaker["open"]:
        ft_detail += (f"; downloads are going to NCBI PMC for another "
                      f"{breaker['retry_in']} s after repeated failures")
    elif breaker["failures"]:
        ft_detail += f"; {breaker['failures']} recent download(s) failed"
    ncbi_state = "disabled" if ncbi is None else ("up" if ncbi[0] else "down")
    ncbi_detail = "switched off in settings" if ncbi is None else ncbi[1]

    possible = search[0] and (ft_state != "down" or ncbi_state == "up")
    if not search[0]:
        message = ("Can't start right now: Europe PMC search is unavailable. "
                   "Nothing was lost. Try again in a few minutes.")
    elif ft_state in ("down", "degraded") and ncbi_state == "up":
        message = ("Europe PMC full text is having trouble, so papers are downloading "
                   "from NCBI PMC, an equivalent source. Ponder switches back by "
                   "itself when Europe PMC recovers. Your assessments are not affected.")
    elif ft_state == "down" and ncbi_state == "disabled":
        message = ("Can't start right now: Europe PMC full text is unavailable and "
                   "the NCBI PMC backup is switched off in settings. Switch it on "
                   "in settings, or try again in a few minutes.")
    elif ft_state == "down":
        message = ("Can't start right now: no source can supply full text. "
                   "Try again in a few minutes.")
    elif ft_state == "degraded":
        message = "Europe PMC full text is slow. Downloads may take longer."
    elif ncbi_state == "down":
        message = ("Europe PMC is responding. The backup source is unavailable, "
                   "which does not affect you.")
    else:
        message = "Europe PMC is responding."
    return {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "europe_pmc": {"search": "up" if search[0] else "down",
                       "fulltext": ft_state,
                       "detail": ft_detail if search[0] else f"search: {search[1]}; full text: {ft_detail}",
                       "search_detail": search[1], "fulltext_detail": ft_detail},
        "ncbi_pmc": {"fulltext": ncbi_state, "detail": ncbi_detail},
        "fallback_enabled": fallback,
        "probe_seconds": {"search": round(search[2], 1), "fulltext": round(ft[2], 1),
                          "ncbi": round(ncbi[2], 1) if ncbi else None},
        "assessment_possible": possible,
        "message": message,
    }


def probe_all() -> dict[str, Any]:
    """Probe the sources now, concurrently."""
    fallback = epmc.pmc_fallback_enabled()
    with ThreadPoolExecutor(max_workers=3) as pool:
        f_search = pool.submit(_probe_epmc_search)
        f_ft = pool.submit(_probe_epmc_fulltext)
        f_ncbi = pool.submit(_probe_ncbi) if fallback else None
        search, ft = f_search.result(), f_ft.result()
        ncbi = f_ncbi.result() if f_ncbi else None
    # Slow or down Europe PMC full text sends downloads to NCBI PMC at once, when
    # NCBI PMC answers; a healthy check undoes a switch it made itself. When NCBI
    # PMC does not answer, a switch made by a check is undone: Europe PMC is the
    # only source left to try.
    if ncbi is not None and ncbi[0] and not (ft[0] and ft[2] <= SLOW_SECONDS):
        epmc.BREAKER.trip()
    else:
        epmc.BREAKER.release()
    return _assemble(search, ft, ncbi, fallback)


def get_status(refresh: bool = False, max_age: float = CACHE_SECONDS) -> dict[str, Any]:
    """The cached status, probing again when it is older than ``max_age`` (or on
    ``refresh``, at most once every ten seconds). While another caller is probing,
    a cached answer is returned at once, however old, so nobody queues behind a
    slow check; only a caller with nothing cached waits for it."""
    global _cached, _probed_at
    if not _lock.acquire(blocking=False):
        if _cached is not None:
            return _cached
        _lock.acquire()
    try:
        age = time.monotonic() - _probed_at
        if _cached is not None and age < max_age and not (
                refresh and age >= MIN_REFRESH_GAP):
            return _cached
        _cached = probe_all()
        _probed_at = time.monotonic()
        return _cached
    finally:
        _lock.release()


def get_cached(max_age: float = CACHE_SECONDS) -> dict[str, Any] | None:
    """The cached status without probing. When it is missing or older than
    max_age and no probe is running, start one probe in the background."""
    if (_cached is None or time.monotonic() - _probed_at >= max_age) and not _lock.locked():
        threading.Thread(target=get_status, daemon=True, name="source-probe").start()
    return _cached


def clear_cache() -> None:
    """Forget the cached answer (a setting changed, or a test starts)."""
    global _cached, _probed_at
    with _lock:
        _cached, _probed_at = None, 0.0
