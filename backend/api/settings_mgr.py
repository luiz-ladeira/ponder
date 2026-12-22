"""
Settings management: API keys + AOP-Wiki snapshot download.
Keys are stored in data/settings.json (never committed).
"""

from __future__ import annotations

import gzip
import hashlib
import json
import logging
import os
import re
import shutil
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from backend.sources.aopwiki import download as _aopwiki_download
from tenacity import retry, stop_after_attempt, wait_exponential

log = logging.getLogger(__name__)

_SETTINGS_PATH = Path(os.getenv("SETTINGS_PATH", "data/settings.json"))

# One source of truth for recommended cap defaults.
# Raised in v0.2.0: the evidence loop now gathers toward these per-key targets
# (not minimal 1-per-axis coverage) and full-text retrieval backfills past 404s,
# so higher caps translate into broader paper coverage and more grounded statements.
RECOMMENDED_CAPS: dict[str, int] = {
    "MAX_ARTICLES": 150,
    "MAX_FULL_TEXT": 60,
    # How many supporting statements per axis the GATHER aims for, which is not
    # the same number as the rating ceiling (MAX_STMTS_PER_KEY). Conflating them
    # ANDed the disconfirming-search obligation to a target the quantitative axis
    # cannot reach, so that obligation fired in 0 of 20 runs of the study.
    # Raised from 6 to 15 on the owner's instruction after the first AOP 277 run
    # read only 4 to 6 papers per relationship.
    "GATHER_TARGET_PER_KEY": 15,
    # How many papers the dossier read processes at once. It was reported in the
    # run fingerprint and hard-coded at 8 in the assessor, so a stored run
    # asserted a worker count the run had no way to honour — and the reference
    # run needs it to be 1 to tell an order dependence from concurrency noise.
    "EXTRACTION_WORKERS": 8,
    # The quantitative corpus pass has its own budget rather than drawing on
    # MAX_FULL_TEXT: letting it share meant a pass that found papers carrying a
    # BMD would displace the mechanism papers the plausibility axis needs.
    "MAX_QUANT_FULL_TEXT": 15,
    "MAX_STMTS_PER_KEY": 30,
    "MAX_ITER": 60,
    # Statement-bank reuse: max prior grounded statements MERGED INTO a new
    # assessment's evidence pool AFTER its own extraction has finished (validated
    # preferred). 0 disables reuse.
    #
    # Raised 12 -> 40 together with the bank-blind extraction change (R-17), and
    # deliberately not before it. While seeds were prepended to the pool and
    # described to the extraction model, every extra seed both displaced fresh
    # extraction (seeds counted toward the gather target) and told the model what
    # not to look for, so raising the budget would have widened a feedback loop.
    # Merging after a bank-blind extraction makes the budget what it reads as: how
    # much prior evidence is carried forward beside this run's own.
    "MAX_BANK_REUSE": 40,
    # Max concurrent LLM calls admitted by the process-global token-aware
    # limiter (backend/llm_concurrency.py). The limiter also meters input tokens,
    # output tokens and request count per minute across processes; see that module.
    "LLM_MAX_CONCURRENT": 8,
    # Number of parallel gather shards when ENABLE_SHARDED_GATHER is on. Papers are
    # split round-robin by rank (whole papers per shard); each shard gathers toward
    # ceil(MAX_STMTS_PER_KEY / N) and the accepted statements are merged + deduped.
    "GATHER_SHARDS": 3,
    # Per-paper character ceiling for the full-text block the dossier read is given,
    # mirroring backend.assessment.full_text.MAX_PAPER_CHARS (the fallback used when
    # the settings layer is unavailable). It was a hard-coded module constant, so a
    # stored run recorded every other budget it ran under and not the one that
    # decides how much of a long paper the extraction ever saw: a paper over the
    # ceiling is truncated and the tail is simply absent from the evidence, which
    # no other recorded field would reveal. ~400K chars is about 100K tokens; a long
    # paper is ~80K chars, so the default truncates nothing in practice.
    "MAX_PAPER_CHARS": 400_000,
}

# Boolean feature flags.
# FILTER_EXPERIMENTAL_ONLY is now a per-evaluation setting (KerRequest), not global.
# BANK_REUSE_ENABLED gates whether the statement bank feeds new assessments as a
# source alongside Europe PMC (default on; MAX_BANK_REUSE=0 also disables it).
RECOMMENDED_FLAGS: dict[str, bool] = {
    "BANK_REUSE_ENABLED": True,
    # Parallel sharded evidence gathering (experimental, latency). Splits the
    # full-text corpus into GATHER_SHARDS parallel gather agents and merges the
    # accepted statements. Off by default — the single-agent walk is the reference.
    "ENABLE_SHARDED_GATHER": False,
    # Section-complete evidence extraction: before the retrieve-driven gather, read
    # each indexed paper IN FULL (one paper per LLM call, all sections, addressed by
    # paragraph) and ground statements from it. Without this the model only ever sees
    # the passages its own queries surfaced, so whole sections can stay invisible and
    # the evidence set varies run to run. Statements go through the same verbatim-quote
    # verification either way. Turn OFF to reproduce the retrieve-only behaviour.
    "ENABLE_FULL_PAPER_EXTRACTION": True,
    # Run the three rated axes (and the applicability/QU topic groups) concurrently.
    # Previously read straight from os.environ in two modules, so it never appeared
    # in a run fingerprint even though it changes the order calls are issued in —
    # and ordering is one of the few determinism levers left once temperature is
    # unavailable. Default ON; set to 0/false for a serial walk.
    "ENABLE_CONCURRENT_AXES": True,
    # Europe PMC full text is intermittently down. With this on, a download that
    # Europe PMC will not serve is fetched from NCBI PMC instead (searches always
    # stay on Europe PMC). Turn off to use Europe PMC only.
    "PMC_FALLBACK": True,
}

_CAP_BOUNDS: dict[str, tuple[int, int]] = {
    "MAX_ARTICLES": (1, 500),
    "MAX_FULL_TEXT": (1, 500),
    "GATHER_TARGET_PER_KEY": (1, 100),
    "EXTRACTION_WORKERS": (1, 16),
    "MAX_QUANT_FULL_TEXT": (0, 100),
    "MAX_STMTS_PER_KEY": (1, 100),
    "MAX_ITER": (1, 100),
    "MAX_BANK_REUSE": (0, 60),
    "LLM_MAX_CONCURRENT": (1, 64),
    "GATHER_SHARDS": (1, 8),
    "MAX_PAPER_CHARS": (1_000, 4_000_000),
}

# Speed presets: cap bundles trading breadth for latency (individually
# overridable). Columns: MAX_FULL_TEXT, MAX_ITER, MAX_STMTS_PER_KEY, GATHER_SHARDS.
PRESETS: dict[str, dict[str, int]] = {
    "fast":     {"MAX_FULL_TEXT": 25, "MAX_ITER": 20, "MAX_STMTS_PER_KEY": 10, "GATHER_SHARDS": 4},
    "balanced": {"MAX_FULL_TEXT": 40, "MAX_ITER": 30, "MAX_STMTS_PER_KEY": 12, "GATHER_SHARDS": 4},
    "thorough": {"MAX_FULL_TEXT": 60, "MAX_ITER": 40, "MAX_STMTS_PER_KEY": 15, "GATHER_SHARDS": 6},
}

# The source owns its own URLs and its own release discovery (NA-19,
# backend/sources/aopwiki/download.py). What stays here is the job: where the
# file lands, what the progress stream says, and the .meta.json beside it.
_AOPWIKI_DOWNLOAD_URLS = list(_aopwiki_download.DOWNLOAD_URLS)
_AOPWIKI_SNAPSHOT_PATH = Path(os.getenv("AOPWIKI_DUMP_PATH", "data/aop-wiki-snapshot.xml"))
_AOPWIKI_META_PATH = Path(str(_AOPWIKI_SNAPSHOT_PATH) + ".meta.json")
_AOPWIKI_DOWNLOADS_PAGE = _aopwiki_download.DOWNLOADS_PAGE
_AOPWIKI_NIGHTLY_URL = _aopwiki_download.NIGHTLY_URL
_QUARTERLY_RE = _aopwiki_download.QUARTERLY_RE

# In-process TTL cache so the status page does not hit the downloads page on every poll.
_latest_cache: dict[str, Any] = {"ts": 0.0, "value": None}
_LATEST_TTL_S = 3600.0


def discover_latest_quarterly(force: bool = False, fetch_html=None) -> dict[str, Any]:
    """The newest quarterly release the source publishes. Delegated to the source
    (NA-19); the name is kept because the settings routes and their tests use it."""
    return _aopwiki_download.discover_latest_quarterly(force=force, fetch_html=fetch_html)


def _read_snapshot_meta() -> dict[str, Any] | None:
    if not _AOPWIKI_META_PATH.exists():
        return None
    try:
        return json.loads(_AOPWIKI_META_PATH.read_text())
    except Exception:
        return None


def _write_snapshot_meta(release: str | None, source_url: str | None, sha256: str | None) -> None:
    meta = {
        "release": release,            # quarterly date 'YYYY-MM-DD', or 'nightly'
        "source_url": source_url,
        "sha256": sha256,
        "downloaded_at": datetime.now(timezone.utc).isoformat(),
    }
    try:
        _AOPWIKI_META_PATH.write_text(json.dumps(meta, indent=2))
    except Exception as exc:
        log.warning("Could not write snapshot meta %s: %s", _AOPWIKI_META_PATH, exc)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


#: When the AOP-Wiki downloads page was last read by the daily check (ISO time, UTC).
_daily_check: dict[str, Any] = {"checked_at": None}


def check_snapshot_daily() -> dict[str, Any]:
    """Read the AOP-Wiki downloads page now, remember when, and return the comparison.

    The server runs this once a day (``app._snapshot_daily_check``); the Platform
    button shows the answer. Nothing is downloaded: replacing the snapshot changes
    what every user reads, so an administrator does that.
    """
    discover_latest_quarterly(force=True)
    _daily_check["checked_at"] = datetime.now(timezone.utc).isoformat()
    return snapshot_currency()


def snapshot_currency() -> dict[str, Any]:
    """Compare the local snapshot's recorded release against the newest quarterly.

    Network call (cached). A local snapshot of unknown provenance or sourced from
    the rolling nightly export is reported as outdated, so the UI recommends pinning
    to the newest citable quarterly release.
    """
    exists = _AOPWIKI_SNAPSHOT_PATH.exists()
    meta = _read_snapshot_meta()
    local_release = meta.get("release") if meta else None
    latest = discover_latest_quarterly()
    latest_date = latest["date"]
    known = bool(meta and local_release not in (None, "nightly"))
    if not exists or latest_date is None:
        outdated = False  # nothing to compare, or could not check → do not nag
    elif not known:
        outdated = True   # unknown provenance or nightly → recommend a pinned quarterly
    else:
        outdated = local_release < latest_date
    return {
        "exists": exists,
        "local_release": local_release,
        "local_release_known": known,
        "latest_quarterly": latest_date,
        "latest_url": latest["url"],
        "outdated": outdated,
        "error": latest["error"],
        "checked_at": _daily_check["checked_at"],
    }


def snapshot_release_label(version: str | None = None) -> str:
    """Human-readable provenance for the local AOP-Wiki snapshot.

    Leads with the quarterly RELEASE DATE recorded in the ``.meta.json`` sidecar
    (the citable, human-meaningful identifier for a quarterly export) rather than
    the opaque content hash. ``version`` is the snapshot's content id (sha256[:12]);
    the sidecar date is used only when it describes that same file. Falls back to
    the technical id when provenance was not recorded (e.g. a hand-placed file).
    """
    meta = _read_snapshot_meta() or {}
    release = meta.get("release")
    meta_id = (meta.get("sha256") or "")[:12]
    matches = version is None or (bool(meta_id) and meta_id == (version or "")[:12])
    if matches and release and release != "nightly":
        return f"{release} quarterly release"
    if matches and release == "nightly":
        return "rolling nightly export (not a pinned quarterly)"
    if version:
        return f"id {version[:12]}"
    return "release date not recorded"


#: Settings whose value is a credential. Stored encrypted; never copied into
#: the process environment, because an environment variable is readable by
#: anything the process spawns and is printed by every crash reporter that
#: dumps the environment.
SECRET_SETTINGS = ("ANTHROPIC_API_KEY", "NCBI_API_KEY", "GEMINI_API_KEY",
                   "OPENAI_API_KEY", "ORCID_CLIENT_SECRET")

#: Optional plain-text settings (not secrets) that the user may clear again.
#: ``NCBI_EMAIL`` is the contact address NCBI asks heavy users to send; Ponder has
#: none of its own, so it is sent only when the instance admin sets one.
CLEARABLE_SETTINGS = ("NCBI_EMAIL",)

_ENC_PREFIX = "enc:"


def _write_private(path, text: str) -> None:
    """Write atomically at mode 0600 (LS-32).

    Atomically because a settings file truncated by a crash mid-write is an
    installation with no provider key and no record of what it had. 0600
    because the file holds credentials and lands in the same directory the
    operator tars up and emails when something goes wrong.
    """
    import tempfile as _tempfile
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = _tempfile.mkstemp(dir=str(path.parent), prefix=".settings-")
    try:
        with os.fdopen(fd, "w") as fh:
            fh.write(text)
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    try:
        os.chmod(path, 0o600)
    except OSError as exc:          # noqa: BLE001
        log.warning("could not set mode 0600 on %s: %s", path, exc)


def _decrypt_setting(key: str, value: Any) -> Any:
    from backend.store import accounts as acc
    if not isinstance(value, str) or not value.startswith(_ENC_PREFIX):
        return value
    try:
        return acc.decrypt_secret(value[len(_ENC_PREFIX):], aad="setting:" + key)
    except acc.SecretUnreadable as exc:
        # Reported with the setting's NAME and never its value. Returning the
        # ciphertext would send it to the provider as a key; returning "" would
        # look like a key that was never set.
        log.error("setting %s cannot be decrypted (%s); treating it as unset",
                  key, exc)
        return ""


def load_settings(*, raw: bool = False) -> dict[str, Any]:
    """The saved settings, with secrets decrypted unless ``raw`` is set."""
    if _SETTINGS_PATH.exists():
        try:
            data = json.loads(_SETTINGS_PATH.read_text())
        except Exception:
            return {}
        if raw:
            return data
        return {k: _decrypt_setting(k, v) for k, v in data.items()}
    return {}


def save_settings(settings: dict[str, Any]) -> None:
    from backend.store import accounts as acc

    existing = load_settings(raw=True)
    # A blank optional, non-secret value clears it; any other blank is "keep".
    for key in CLEARABLE_SETTINGS:
        if settings.get(key) == "":
            existing.pop(key, None)
            os.environ.pop(key, None)
    incoming = {k: v for k, v in settings.items() if v not in (None, "")}
    for key, value in incoming.items():
        if key in SECRET_SETTINGS and isinstance(value, str):
            existing[key] = _ENC_PREFIX + acc.encrypt_secret(
                value, aad="setting:" + key)
        else:
            existing[key] = value
    _write_private(_SETTINGS_PATH, json.dumps(existing, indent=2))
    # Apply to environment immediately so downstream code picks them up —
    # EXCEPT the credentials, which stay out of os.environ. They are resolved
    # through get_setting(), which decrypts on read.
    for key in ("LLM_PROVIDER", "ANTHROPIC_MODEL", "EXTRACTION_MODEL",
                "VERDICT_MODEL", *CLEARABLE_SETTINGS):
        if key in existing and existing[key]:
            os.environ[key] = existing[key]
    for key in RECOMMENDED_CAPS:
        if key in existing and existing[key] not in (None, ""):
            os.environ[key] = str(existing[key])
    for key in RECOMMENDED_FLAGS:
        if key in existing and existing[key] is not None:
            os.environ[key] = str(existing[key]).lower()
    log.info("Settings saved.")


def get_cap(key: str) -> int:
    """Return the effective cap for *key*, clamped to valid bounds.

    Priority: env var > saved settings.json > RECOMMENDED_CAPS default.
    Blank / missing → RECOMMENDED_CAPS[key].
    """
    if key not in RECOMMENDED_CAPS:
        raise KeyError(f"Unknown cap key: {key!r}")
    lo, hi = _CAP_BOUNDS[key]
    recommended = RECOMMENDED_CAPS[key]
    # Check environment first
    env_val = os.environ.get(key)
    if env_val:
        try:
            return max(lo, min(hi, int(env_val)))
        except ValueError:
            pass
    # Then the signed-in caller's own preset. A preset decides how much work a
    # run does — how many full texts are read, how many statements each key
    # keeps — and the run is charged to that user's API key, so the breadth is
    # theirs to choose. It sits below an explicit environment variable, which
    # is the operator overriding everything on purpose, and above the
    # installation's saved caps, which are only a default for whoever has not
    # chosen.
    try:
        from backend.api.caller_key import CURRENT_PRESET
        preset = CURRENT_PRESET.get()
    except Exception:       # noqa: BLE001 — no request context
        preset = ""
    if preset:
        bundle = PRESETS.get(preset, {})
        if key in bundle:
            return max(lo, min(hi, int(bundle[key])))
    # Then saved settings
    saved = load_settings().get(key)
    if saved not in (None, ""):
        try:
            return max(lo, min(hi, int(saved)))
        except ValueError:
            pass
    return recommended


def get_flag(key: str) -> bool:
    """Return the effective boolean flag for *key*.

    Priority: env var > saved settings.json > RECOMMENDED_FLAGS default.
    """
    if key not in RECOMMENDED_FLAGS:
        raise KeyError(f"Unknown flag key: {key!r}")
    recommended = RECOMMENDED_FLAGS[key]
    # Check environment first
    env_val = os.environ.get(key)
    if env_val is not None:
        return env_val.lower() in ("true", "1", "yes")
    # Then saved settings
    saved = load_settings().get(key)
    if saved is not None:
        if isinstance(saved, bool):
            return saved
        return str(saved).lower() in ("true", "1", "yes")
    return recommended


def get_setting(key: str, default: str | None = None) -> str | None:
    """Environment first, then the saved settings, decrypting a secret on read.

    The environment still wins, so a deployment can supply a key without ever
    writing it to disk — which is the configuration this module would prefer.
    """
    val = os.environ.get(key)
    if val:
        return val
    return load_settings().get(key, default)


# ── per-stage model routing (latency) ────────────────────────────────────────
# Fast/cheap work (evidence gather loop + per-species study extraction) can run on
# a smaller model than the reasoning work (rated verdict + prose/applicability
# topics). Each role resolves: explicit role setting > ANTHROPIC_MODEL (the single
# UI picker) > role default. A cheap model drives the mechanical gather /
# extraction loop, a reasoning model writes the verdict and prose topics; the
# extraction stage is NEVER routed to a reasoning-heavy model.
_ANTHROPIC_ROLE_DEFAULTS: dict[str, str] = {
    "extraction": "claude-haiku-5-5",
    "verdict": "claude-sonnet-5-5",
}
#: Claude models too slow/costly to drive the mechanical extraction loop.
_HEAVY_CLAUDE = ("opus", "fable", "mythos")
_ANTHROPIC_EXTRACTION_FALLBACK = "claude-sonnet-5-5"
_ROLE_SETTING_KEY: dict[str, str] = {
    "extraction": "EXTRACTION_MODEL",
    "verdict": "VERDICT_MODEL",
}


def _active_preset_name() -> str | None:
    """Return the preset whose full cap bundle matches the current effective caps, else None."""
    for name, bundle in PRESETS.items():
        if all(get_cap(k) == v for k, v in bundle.items()):
            return name
    return None


def get_model(role: str) -> str:
    """Resolve the model id for a pipeline stage role, for the active provider.

    role in {"extraction", "verdict"}. Priority: role setting (EXTRACTION_MODEL /
    VERDICT_MODEL) > the single model picker (ANTHROPIC_MODEL) > role default.

    The extraction stage is downgraded off an Opus/Fable/Mythos model to
    claude-sonnet-5-5: the gather and per-paper extraction loops are mechanical and
    do not benefit from a reasoning-heavy model, while being by far the
    highest-volume calls in the pipeline.
    """
    return _get_anthropic_model(role)


def _get_anthropic_model(role: str) -> str:
    """get_model() for the Anthropic provider (see that docstring).

    A signed-in user's own choice outranks the installation setting: they are
    spending their own key, so the model is theirs to pick. The per-stage
    guards below still apply to it — a user choosing Opus does not get Opus on
    the mechanical extraction loop, because that is a cost decision with no
    quality gain, and the downgrade is logged rather than silent.
    """
    role_default = _ANTHROPIC_ROLE_DEFAULTS.get(role, "claude-sonnet-5-5")
    explicit = get_setting(_ROLE_SETTING_KEY[role]) if role in _ROLE_SETTING_KEY else None
    try:
        from backend.api.caller_key import CURRENT_MODEL
        chosen = CURRENT_MODEL.get()
    except Exception:       # noqa: BLE001 — no request context
        chosen = ""
    base = (chosen or explicit or get_setting("ANTHROPIC_MODEL")
            or role_default).strip()
    if not base.lower().startswith("claude"):
        log.warning(
            "Model %r is not a Claude model but the provider is Anthropic \u2014 using %s "
            "for the %s stage.", base, role_default, role,
        )
        return role_default
    if role == "extraction" and any(tag in base.lower() for tag in _HEAVY_CLAUDE):
        log.warning(
            "Extraction stage resolved to %s; downgrading to %s \u2014 the gather loop and "
            "study extraction do not benefit from a reasoning-tier model.",
            base, _ANTHROPIC_EXTRACTION_FALLBACK,
        )
        return _ANTHROPIC_EXTRACTION_FALLBACK
    return base


def is_configured() -> bool:
    """Returns True only when the active provider's API key is present."""
    from backend.llm_provider import API_KEY_SETTING, active_provider
    return bool(get_setting(API_KEY_SETTING[active_provider()]))


def _segmenter_version():
    from backend.assessment.span_canonical import segmenter_version
    return segmenter_version()


def _caller_key() -> str:
    from backend.api.caller_key import CURRENT_API_KEY
    return CURRENT_API_KEY.get()


def settings_status() -> dict[str, Any]:
    s = load_settings()
    snap = _AOPWIKI_SNAPSHOT_PATH
    from backend.api.caller_key import llm_key
    from backend.llm_provider import PROVIDER_MODEL_CHOICES, active_provider
    provider = active_provider()
    return {
        "llm_provider": provider,
        "provider_model_choices": PROVIDER_MODEL_CHOICES,
        # Whether a key is set, never the key. The value is not read here at
        # all: presence is decided from the stored record, so a decryption
        # failure cannot put a ciphertext into a status payload.
        "anthropic_api_key_set": bool(s.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_API_KEY")),
        "anthropic_model": s.get("ANTHROPIC_MODEL") or os.environ.get("ANTHROPIC_MODEL") or "claude-sonnet-5-5",
        "extraction_model": s.get("EXTRACTION_MODEL") or os.environ.get("EXTRACTION_MODEL") or "",
        "verdict_model": s.get("VERDICT_MODEL") or os.environ.get("VERDICT_MODEL") or "",
        "extraction_model_effective": get_model("extraction"),
        "verdict_model_effective": get_model("verdict"),
        "ncbi_api_key_set": bool(s.get("NCBI_API_KEY") or os.environ.get("NCBI_API_KEY")),
        "ncbi_email_set": bool(s.get("NCBI_EMAIL") or os.environ.get("NCBI_EMAIL")),
        "pmc_fallback_enabled": get_flag("PMC_FALLBACK"),
        "aopwiki_snapshot_exists": snap.exists(),
        "aopwiki_snapshot_path": str(snap),
        "aopwiki_snapshot_size_mb": round(snap.stat().st_size / 1_048_576, 1) if snap.exists() else None,
        "aopwiki_snapshot_mtime": datetime.fromtimestamp(snap.stat().st_mtime, tz=timezone.utc).isoformat() if snap.exists() else None,
        "aopwiki_snapshot_release": (_read_snapshot_meta() or {}).get("release"),
        "is_configured": is_configured(),
        # The caller's own key (this session's or saved) is in force, so
        # their runs do not need the installation key. Only the fact.
        "caller_key_set": bool(_caller_key()),
        # A key is in force for THIS caller: their own, or the installation's
        # where they may use it. The Platform notice reads this, not
        # is_configured, which is about the installation alone.
        "key_ready": bool(llm_key()),
        #: None when pysbd is missing; runs are refused in that state.
        "sentence_segmenter": _segmenter_version(),
        # Effective cap values (user-saved or recommended defaults)
        "cap_max_articles": get_cap("MAX_ARTICLES"),
        "cap_max_full_text": get_cap("MAX_FULL_TEXT"),
        "cap_max_stmts_per_key": get_cap("MAX_STMTS_PER_KEY"),
        "cap_max_iter": get_cap("MAX_ITER"),
        "cap_gather_shards": get_cap("GATHER_SHARDS"),
        "presets": PRESETS,
        "active_preset": _active_preset_name(),
        # Recommended defaults (for UI placeholder hints)
        "recommended_caps": RECOMMENDED_CAPS,
    }


def apply_saved_settings() -> None:
    """Push the saved NON-secret settings into os.environ at startup.

    The provider keys used to be pushed here too. They are not any more: an
    environment variable is inherited by every subprocess, is dumped by most
    crash reporters, and is readable from ``/proc`` by the same user. The keys
    are resolved on demand by ``get_setting``, which decrypts them.
    """
    s = load_settings(raw=True)
    for key in ("LLM_PROVIDER", "ANTHROPIC_MODEL", "EXTRACTION_MODEL",
                "VERDICT_MODEL"):
        if key in s and s[key] and not os.environ.get(key):
            os.environ[key] = s[key]


def reset_caps_to_recommended() -> None:
    """Clear any persisted retrieval caps so every new session starts from
    RECOMMENDED_CAPS. Called at startup; API keys and other settings are preserved.
    An explicit env-var cap (e.g. MAX_ARTICLES) still overrides, by design.
    """
    s = load_settings(raw=True)
    removed = [k for k in RECOMMENDED_CAPS if k in s]
    if not removed:
        return
    for k in removed:
        s.pop(k, None)
    try:
        _write_private(_SETTINGS_PATH, json.dumps(s, indent=2))
        log.info("Reset retrieval caps to recommended (cleared: %s).", ", ".join(removed))
    except Exception as exc:
        log.warning("Could not reset caps to recommended: %s", exc)


# ── AOP-Wiki download ─────────────────────────────────────────────────────────

def download_aopwiki_snapshot(progress_cb=None, release: str | None = None) -> dict[str, Any]:
    """
    Download the AOP-Wiki XML snapshot (structure-only source).

    By default fetches the newest *quarterly* release (reproducible / citable).
    Pass release="YYYY-MM-DD" to pin a specific quarterly, or release="nightly"
    for the rolling nightly export. Falls back to the legacy URL list if the
    downloads page cannot be read. Writes a sidecar <snapshot>.meta.json that
    records which release was stored (used by snapshot_currency()).
    Returns {"ok", "path", "size_mb", "release", "error"}.
    """
    _AOPWIKI_SNAPSHOT_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = _AOPWIKI_SNAPSHOT_PATH.with_suffix(".tmp")

    # Build an ordered (url, release-tag) candidate list: preferred release first,
    # then legacy fallbacks (nightly + alternate archive shapes).
    candidates: list[tuple[str, str | None]] = []
    if release == "nightly":
        candidates.append((_AOPWIKI_NIGHTLY_URL, "nightly"))
    else:
        if release:
            q = {"date": release, "url": _aopwiki_download.quarterly_url(release), "error": None}
        else:
            q = discover_latest_quarterly()
        if q["url"]:
            candidates.append((q["url"], q["date"]))
            if progress_cb:
                progress_cb(f"Newest quarterly release: {q['date']}")
        elif progress_cb and q["error"]:
            progress_cb(f"Could not read downloads page ({q['error']}); trying fallbacks …")
    for u in _AOPWIKI_DOWNLOAD_URLS:
        tag = "nightly" if u == _AOPWIKI_NIGHTLY_URL else None
        if (u, tag) not in candidates:
            candidates.append((u, tag))

    last_error: str | None = None
    for url, tag in candidates:
        if progress_cb:
            progress_cb(f"Trying {url} …")
        result = _try_download(url, tmp_path, progress_cb)
        if result["ok"]:
            try:
                sha = _sha256_file(_AOPWIKI_SNAPSHOT_PATH)
            except Exception:
                sha = None
            _write_snapshot_meta(tag, url, sha)
            result["release"] = tag
            if progress_cb:
                label = tag if tag else "snapshot"
                progress_cb(f"Recorded local release: {label}")
            return result
        last_error = result.get("error") or last_error

    return {
        "ok": False,
        "path": None,
        "size_mb": None,
        "release": None,
        "error": (
            (f"{last_error}. " if last_error else "")
            + "Could not download AOP-Wiki snapshot from any known URL. "
            f"Please download it manually from {_aopwiki_download.DOWNLOADS_PAGE} "
            f"and place the XML file at {_AOPWIKI_SNAPSHOT_PATH}"
        ),
    }


@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=2, max=8))
def _try_download(url: str, tmp_path: Path, progress_cb=None) -> dict[str, Any]:
    try:
        with httpx.Client(timeout=120, follow_redirects=True) as client:
            with client.stream("GET", url) as r:
                if r.status_code in (403, 404):
                    return {"ok": False, "error": f"HTTP {r.status_code} from {url}"}
                r.raise_for_status()
                total = int(r.headers.get("content-length", 0))
                downloaded = 0
                with open(tmp_path, "wb") as f:
                    for chunk in r.iter_bytes(chunk_size=65536):
                        f.write(chunk)
                        downloaded += len(chunk)
                        if progress_cb and total:
                            pct = int(downloaded / total * 100)
                            progress_cb(f"Downloading… {pct}% ({downloaded // 1024} KB)")

        # Handle gz / zip / plain xml
        if url.endswith(".gz") or _is_gzip(tmp_path):
            xml_path = _extract_xml_from_gz(tmp_path)
        elif url.endswith(".zip") or _is_zip(tmp_path):
            xml_path = _extract_xml_from_zip(tmp_path)
        else:
            xml_path = _AOPWIKI_SNAPSHOT_PATH
            shutil.move(str(tmp_path), str(xml_path))

        if progress_cb:
            size_mb = xml_path.stat().st_size / 1_048_576
            progress_cb(f"AOP-Wiki snapshot saved ({size_mb:.1f} MB) → {xml_path}")

        return {
            "ok": True,
            "path": str(xml_path),
            "size_mb": round(xml_path.stat().st_size / 1_048_576, 1),
            "error": None,
        }

    except httpx.HTTPStatusError as exc:
        return {"ok": False, "error": str(exc)}
    except Exception as exc:
        log.warning("Download attempt failed for %s: %s", url, exc)
        return {"ok": False, "error": str(exc)}


def _is_gzip(path: Path) -> bool:
    try:
        with open(path, "rb") as f:
            return f.read(2) == b"\x1f\x8b"
    except Exception:
        return False


def _is_zip(path: Path) -> bool:
    try:
        with open(path, "rb") as f:
            return f.read(4) == b"PK\x03\x04"
    except Exception:
        return False


def _extract_xml_from_gz(gz_path: Path) -> Path:
    with gzip.open(gz_path, "rb") as f_in:
        with open(_AOPWIKI_SNAPSHOT_PATH, "wb") as f_out:
            shutil.copyfileobj(f_in, f_out)
    gz_path.unlink(missing_ok=True)
    return _AOPWIKI_SNAPSHOT_PATH


def _extract_xml_from_zip(zip_path: Path) -> Path:
    with zipfile.ZipFile(zip_path) as zf:
        xml_names = [n for n in zf.namelist() if n.endswith(".xml")]
        if not xml_names:
            raise ValueError("No XML file found inside the downloaded zip archive.")
        xml_name = xml_names[0]
        extracted = _AOPWIKI_SNAPSHOT_PATH.parent / xml_name
        zf.extract(xml_name, _AOPWIKI_SNAPSHOT_PATH.parent)
        extracted.rename(_AOPWIKI_SNAPSHOT_PATH)
    zip_path.unlink(missing_ok=True)
    return _AOPWIKI_SNAPSHOT_PATH
