"""
What produced a run, captured rather than reconstructed.

Two things are recorded here. The fingerprint is the configuration a run started
with: provider, per-stage models, effective caps, feature flags, the named preset
when the caps match one exactly, and the code version. The degradation list is
everything the run then had to do differently from that configuration — a cap
that bound, a stage that fell back, a source that failed.

Both exist for the same reason: a rating is only interpretable next to the
conditions that produced it. A run that read 25 of 90 eligible papers because a
cap bound is not the same result as one that read all of them, and a reader
cannot tell the two apart from the ratings alone.
"""

from __future__ import annotations

import hashlib
import logging
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from backend.models import RunFingerprint

log = logging.getLogger(__name__)

_CAP_KEYS = (
    "MAX_ARTICLES", "MAX_FULL_TEXT", "MAX_QUANT_FULL_TEXT",
    "MAX_STMTS_PER_KEY", "GATHER_TARGET_PER_KEY", "MAX_ITER",
    "EXTRACTION_WORKERS",
    "MAX_BANK_REUSE", "LLM_MAX_CONCURRENT", "GATHER_SHARDS",
    "MAX_PAPER_CHARS",
)
# Flags are NOT listed here. The capture iterates RECOMMENDED_FLAGS so a flag
# added to the registry is fingerprinted automatically — a hard-coded tuple here
# is how ENABLE_CONCURRENT_AXES stayed out of the record after being registered.


def _git_state() -> tuple[str | None, bool | None, str | None, list[str]]:
    """``(commit, dirty, diff_sha256, dirty_paths)`` for the working tree.

    A short commit alone does not identify the code when the tree is dirty, which
    it was for every run of the 20-run study. The diff hash makes two dirty runs
    comparable (same hash = same uncommitted code), and the path list says which
    files to look at. Returns ``(None, None, None, [])`` outside a git checkout.
    """
    repo = Path(__file__).resolve().parents[2]
    if not (repo / ".git").exists():
        return None, None, None, []
    def _git(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=repo, capture_output=True,
                              text=True, timeout=10, check=True).stdout
    try:
        commit = _git("rev-parse", "--short", "HEAD").strip() or None
        porcelain = _git("status", "--porcelain").strip()
        dirty = bool(porcelain)
        diff_sha, paths = None, []
        if dirty:
            paths = sorted(
                line[3:].strip().strip('"') for line in porcelain.splitlines() if len(line) > 3
            )
            # Tracked modifications only: untracked files have no diff, and the
            # path list above already names them.
            diff = _git("diff", "HEAD")
            diff_sha = hashlib.sha256(diff.encode("utf-8", "replace")).hexdigest()
        return commit, dirty, diff_sha, paths
    except Exception as exc:   # noqa: BLE001 — provenance is best-effort, never fatal
        log.debug("git state unavailable: %s", exc)
        return None, None, None, []


def capture_fingerprint(snapshot_version: str | None = None) -> RunFingerprint:
    """The configuration this run is starting with."""
    from backend.api.settings_mgr import (
        PRESETS, RECOMMENDED_FLAGS, get_cap, get_flag, settings_status,
    )

    caps: dict[str, int] = {}
    for key in _CAP_KEYS:
        try:
            caps[key] = int(get_cap(key))
        except Exception:   # noqa: BLE001 — an unknown cap key must not stop a run
            continue

    # Flags are read with get_flag, NOT get_setting. get_setting only sees keys
    # written into settings.json; a flag left at its RECOMMENDED_FLAGS default —
    # which is the normal case — returned None and was dropped, so feature_flags
    # was recorded as {} on every run of the 20-run study even though
    # ENABLE_FULL_PAPER_EXTRACTION was on and was the single most consequential
    # setting in the pipeline. get_flag resolves env > settings.json > default and
    # therefore reports what the run actually used.
    flags: dict[str, bool] = {}
    for key in sorted(RECOMMENDED_FLAGS):
        try:
            flags[key] = bool(get_flag(key))
        except Exception as exc:   # noqa: BLE001 — an unknown flag must not stop a run
            log.debug("flag %s unavailable for the fingerprint: %s", key, exc)

    # A preset is named only when every cap it fixes still matches it; one edited
    # cap means the run was not that preset, and saying otherwise would be wrong.
    preset = next(
        (name for name, bundle in PRESETS.items()
         if all(caps.get(k) == v for k, v in bundle.items())),
        None,
    )

    try:
        status = settings_status()
        provider = str(status.get("llm_provider") or "")
    except Exception:   # noqa: BLE001
        provider = ""

    models: dict[str, str] = {}
    try:
        from backend.api.settings_mgr import get_model
        for role in ("extraction", "verdict"):
            models[role] = get_model(role)
    except Exception as exc:   # noqa: BLE001
        log.debug("model ids unavailable for the fingerprint: %s", exc)

    prompt_hashes, prompt_bundle = capture_prompt_hashes()
    commit, dirty, diff_sha, dirty_paths = _git_state()
    # backend.version is part of this package: if it cannot be imported something
    # is wrong with the install, and recording code_version=None would report that
    # as "no version" rather than as a broken environment.
    from backend.version import APP_VERSION
    code_version = APP_VERSION

    return RunFingerprint(
        llm_provider=provider,
        models=models,
        caps=caps,
        feature_flags=flags,
        preset=preset,
        code_version=code_version,
        git_commit=commit,
        git_dirty=dirty,
        aopwiki_snapshot=snapshot_version or None,
        recorded_at=datetime.now(timezone.utc),
        prompt_hashes=prompt_hashes,
        prompt_bundle_sha=prompt_bundle,
        decoding=_decoding_parameters(),
        retrieval_embedding_model=_embedding_model_name(),
        span_segmenter=_span_segmenter_name(),
        quote_window_chars=_quote_window(),
        agent_profiles=_agent_profiles(),
        extraction_workers=_extraction_workers(),
        git_diff_sha256=diff_sha,
        git_dirty_paths=dirty_paths,
    )


def _agent_profiles() -> dict[str, dict]:
    """The three named profiles as this run resolved them."""
    try:
        from backend.llm_profiles import resolve_all
        return {name: p.as_record() for name, p in resolve_all().items()}
    except Exception as exc:   # noqa: BLE001 — provenance detail, never fatal
        log.debug("agent profiles unavailable for the fingerprint: %s", exc)
        return {}


def _quote_window() -> int | None:
    """The one quote window applied wherever a statement is rendered into a prompt."""
    try:
        from .statement_selection import QUOTE_WINDOW_CHARS
        return None if QUOTE_WINDOW_CHARS is None else int(QUOTE_WINDOW_CHARS)
    except Exception as exc:   # noqa: BLE001 — provenance detail, never fatal
        log.debug("quote window unavailable for the fingerprint: %s", exc)
        return None


def _decoding_parameters() -> dict[str, object]:
    """What the client will actually send, including the floor it applies.

    ``temperature_applied`` is deliberately present and False. The pipeline passed
    temperature=0 at nine call sites for months while the adapter dropped every
    one — the request type no longer even defines the field — so a stored run has
    to say so rather than leave a reader to assume the documented behaviour.
    """
    out: dict[str, object] = {"temperature_applied": False}
    try:
        from backend import llm_provider as _lp
        out["effort"] = _lp._effort()
        out["max_tokens_floor"] = _lp._max_tokens_for(None)
        out["request_timeout_s"] = _lp._REQUEST_TIMEOUT_S
    except Exception as exc:   # noqa: BLE001
        log.debug("decoding parameters unavailable: %s", exc)
    return out


def _span_segmenter_name() -> str | None:
    """The sentence segmenter whose boundaries every stored span depends on."""
    try:
        from backend.assessment.span_canonical import segmenter_version
        return segmenter_version()
    except Exception as exc:   # noqa: BLE001
        log.debug("span segmenter name unavailable: %s", exc)
        return None


def _embedding_model_name() -> str | None:
    """The passage store's embedding model — part of what decides which paragraphs
    a query reaches, and therefore part of the run's configuration."""
    try:
        from backend.retrieval.passage_store import _MODEL_NAME
        return str(_MODEL_NAME)
    except Exception as exc:   # noqa: BLE001
        log.debug("embedding model name unavailable: %s", exc)
        return None


def _extraction_workers() -> int | None:
    """Width of the per-paper extraction pool. Recorded because it sets the order
    results come back in, and the per-axis cap is filled first-come-first-served —
    so this number participates in deciding which evidence a rating reads."""
    try:
        from backend.api.settings_mgr import get_cap
        return int(get_cap("EXTRACTION_WORKERS"))
    except Exception as exc:   # noqa: BLE001 — provenance detail, never fatal
        log.debug("extraction worker count unavailable: %s", exc)
        return None


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def capture_prompt_hashes() -> tuple[dict[str, str], str | None]:
    """Per-prompt hashes and one bundle hash, from the prompt registry.

    The registry hashes each prompt's RENDERED text — builder plus the rubric
    constants it interpolates — so an edit to a descriptor block is caught, which
    hashing builder source alone would miss. The per-prompt hashes say *which*
    prompt differs between two runs; the bundle hash answers "did any prompt
    change at all?" in one comparison.
    """
    try:
        from backend.assessment.prompt_registry import prompt_bundle_sha, prompt_hashes
        return prompt_hashes(), prompt_bundle_sha()
    except Exception as exc:   # noqa: BLE001 — provenance is best-effort
        log.debug("prompt hashes unavailable: %s", exc)
        return {}, None


def capture_corpus_hash(pmcids) -> str | None:
    """Hash the ordered list of PMCIDs the run actually indexed.

    Order is preserved deliberately. Retrieval is relevance-ranked and the caps
    cut the ranked list, so two runs can index the same papers in a different
    order and select different evidence from them; a set hash would call those
    runs identical when they are not.
    """
    ids = [str(p).strip() for p in (pmcids or []) if str(p).strip()]
    if not ids:
        return None
    return _hash("|".join(ids))


def note_degradation(record, message: str) -> None:
    """Record, once, that the run had to depart from its configuration."""
    if message not in record.degradations:
        record.degradations.append(message)
        log.info("run degradation: %s", message)


def detect_cap_degradations(record) -> None:
    """
    Compare what the run was asked to read with what it read, and say so.

    Every sentence here names the step that bound the run and the numbers that
    show it. The earlier version inferred the cause from ``fetched < cap`` alone
    and asserted "some eligible articles had no retrievable open-access full
    text" — a claim it had no evidence for and that was false whenever title/
    abstract screening, not the cap, set the size of the fetch queue. A
    provenance note that guesses at a cause is worse than one that reports a
    count, so each clause below is emitted only when the counts it quotes exist.

    Only differences the counts actually show are reported. A cap that did not
    bind is not mentioned: a degradation list that fills up with non-events
    stops being read.
    """
    fp = record.run_fingerprint
    pc = record.prisma_counts or {}
    if fp is None:
        return

    eligible = pc.get("after_date_oa_filter")
    fetched = pc.get("fulltext_retrieved")
    queued = pc.get("fulltext_queued")
    reviewed = pc.get("abstract_screen_reviewed")
    # What the screen kept, not the pool it fed: sources from the targeted
    # passes enter the queue unscreened, so counting them as "selected" would
    # overstate the screen's yield by exactly their number.
    selected = pc.get("abstract_screen_selected")
    if selected is None:
        selected = pc.get("abstract_screened")
    missing_404 = pc.get("fulltext_404") or 0
    missing_500 = pc.get("fulltext_unrenderable") or 0
    cap_ft = fp.caps.get("MAX_FULL_TEXT")

    # 1. What bounded the corpus: screening, or the full-text cap.
    if reviewed and selected is not None and queued is not None and cap_ft and queued < cap_ft:
        extra = queued - selected
        added = (
            f" with {extra} further source(s) from the targeted passes," if extra > 0 else ""
        )
        note_degradation(
            record,
            f"Title/abstract screening reviewed {reviewed} abstracts and selected "
            f"{selected};{added} the fetch queue held {queued} paper(s), below the "
            f"full-text cap of {cap_ft}. The size of the evidence base was set by "
            f"screening, not by the cap: {reviewed - selected} abstract(s) were "
            f"judged not to address the relationship directly.",
        )
    elif eligible and cap_ft and eligible > cap_ft:
        note_degradation(
            record,
            f"{eligible} articles passed the open-access and date filters but the "
            f"full-text cap admitted {cap_ft}, so the assessment rests on a "
            f"relevance-ranked subset rather than on every eligible article.",
        )

    # 2. What the queue lost on the way in, by cause — never "some".
    if queued is not None and fetched is not None and queued > fetched:
        unread = queued - fetched
        accounted = missing_404 + missing_500
        causes = []
        if missing_404:
            causes.append(f"{missing_404} had no open-access full text (HTTP 404)")
        if missing_500:
            causes.append(
                f"{missing_500} returned a Europe PMC server error (HTTP 500: the "
                f"source holds no servable full text for that record)"
            )
        if unread > accounted:
            # The remainder were never requested: the walk stops at the target.
            causes.append(
                f"{unread - accounted} were never requested (the walk stops once the "
                f"full-text target is met)"
            )
        note_degradation(
            record,
            f"{fetched} of {queued} queued paper(s) were read; "
            + ", ".join(causes) + ".",
        )

    if fp.git_dirty:
        note_degradation(
            record,
            "The code had uncommitted changes when this run executed, so the commit recorded "
            "in the run configuration does not fully identify the code that produced it.",
        )
