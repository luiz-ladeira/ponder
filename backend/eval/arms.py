"""What makes two runs comparable, and what makes a comparison illegitimate.

An **arm** is the triple ``(prompt_bundle_sha, model ids by role, cap bundle)``.
``RunFingerprint`` already carries all three, plus the fields that were added
after the 20-run study showed the first three were not enough to tell two runs
apart: the per-prompt hashes, the quote window, the decoding parameters, the
segmenter, the embedder and the corpus hash.

The rule that matters: **the harness refuses to compare two arms whose
``prompt_bundle_sha`` is equal while their ``prompt_hashes`` differ.** Until the
bundle hash covers every system instruction (LLM-08), two genuinely different
arms can present as one, and a comparison between them would attribute a prompt
change to a model change. The check is cheap and it is the reason LLM-08 blocks
this item.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any

#: Fingerprint fields that must match for two runs to belong to the SAME arm.
#: ``recorded_at``, ``git_dirty_paths`` and ``resolved_date_range`` are excluded:
#: they vary between runs of one arm and carry no configuration.
ARM_FIELDS = (
    "llm_provider", "models", "caps", "feature_flags", "preset",
    "prompt_bundle_sha", "prompt_hashes", "quote_window_chars", "decoding",
    "retrieval_embedding_model", "span_segmenter", "extraction_workers",
    "agent_profiles", "git_commit", "git_diff_sha256",
)


class ArmMismatch(Exception):
    """Two runs that cannot be pooled, or two arms that cannot be compared."""


@dataclass(frozen=True)
class Arm:
    """The configuration a set of runs shares."""
    prompt_bundle_sha: str | None
    models: dict[str, str]
    caps: dict[str, int]
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @property
    def triple(self) -> dict:
        return {"prompt_bundle_sha": self.prompt_bundle_sha,
                "models": dict(sorted(self.models.items())),
                "caps": dict(sorted(self.caps.items()))}

    @property
    def arm_id(self) -> str:
        """A short, stable id over every field that defines the arm."""
        payload = {k: self.raw.get(k) for k in ARM_FIELDS}
        blob = json.dumps(payload, sort_keys=True, default=str)
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:12]

    def differences(self, other: "Arm") -> dict[str, tuple[Any, Any]]:
        return {k: (self.raw.get(k), other.raw.get(k))
                for k in ARM_FIELDS if self.raw.get(k) != other.raw.get(k)}


def arm_from_fingerprint(fingerprint: Any) -> Arm:
    """Build an :class:`Arm` from a ``RunFingerprint`` or its ``model_dump``."""
    raw = fingerprint if isinstance(fingerprint, dict) else _dump(fingerprint)
    return Arm(prompt_bundle_sha=raw.get("prompt_bundle_sha"),
               models=dict(raw.get("models") or {}),
               caps=dict(raw.get("caps") or {}),
               raw={k: raw.get(k) for k in ARM_FIELDS})


def _dump(obj: Any) -> dict:
    if hasattr(obj, "model_dump"):
        return obj.model_dump()
    return dict(getattr(obj, "__dict__", {}) or {})


def check_comparable(a: Arm, b: Arm) -> None:
    """Raise when the two arms cannot honestly be compared.

    Two refusals, both for the same reason — a comparison must not attribute a
    change to the wrong cause:

    * equal ``prompt_bundle_sha`` with different ``prompt_hashes``: the bundle
      hash is not covering the instruction that changed;
    * identical arms: there is nothing to compare, and reporting a delta of zero
      as a result invites it being read as a finding.
    """
    a_hashes = a.raw.get("prompt_hashes") or {}
    b_hashes = b.raw.get("prompt_hashes") or {}
    if (a.prompt_bundle_sha and a.prompt_bundle_sha == b.prompt_bundle_sha
            and a_hashes != b_hashes):
        raise ArmMismatch(
            f"both arms carry prompt_bundle_sha {a.prompt_bundle_sha} but their "
            f"per-prompt hashes differ. The bundle hash is not covering every "
            f"instruction that was sent (LLM-08), so these two arms are not the one "
            f"arm the sha claims. Fix the hash before comparing them."
        )
    if a.arm_id == b.arm_id:
        raise ArmMismatch(
            f"both arms resolve to {a.arm_id}: nothing differs between them across "
            f"{len(ARM_FIELDS)} fingerprint fields. There is no comparison to make.")


def group_runs_by_arm(fingerprints: dict[str, Any]) -> dict[str, list[str]]:
    """``run_id -> fingerprint`` into ``arm_id -> [run_id]``."""
    out: dict[str, list[str]] = {}
    for run_id, fp in fingerprints.items():
        out.setdefault(arm_from_fingerprint(fp).arm_id, []).append(run_id)
    return {k: sorted(v) for k, v in sorted(out.items())}


def assert_single_arm(fingerprints: dict[str, Any]) -> Arm:
    """Every run in a campaign arm must share one fingerprint. No exceptions.

    A run whose fingerprint differs from the locked one is EXCLUDED, not analysed:
    the 21-record collection contains one such run, and including it moved two
    cells of the published table.
    """
    groups = group_runs_by_arm(fingerprints)
    if len(groups) != 1:
        detail = "; ".join(f"{k}: {', '.join(v)}" for k, v in groups.items())
        raise ArmMismatch(
            f"these runs span {len(groups)} arms and cannot be pooled ({detail}). "
            f"Exclude the discordant runs by name and say so in the report; do not "
            f"average over them.")
    return arm_from_fingerprint(next(iter(fingerprints.values())))
