"""The frozen-evidence fixture and the replay path.

Tier 1 of the evaluation design: a stored record, its statements frozen, no
retrieval and no extraction. It answers one question — does the RATING layer
change between two arms — and it is the cheap tier, roughly 20 rating calls per
KER against the ~95 extraction calls a tier-2 arm costs.

What "frozen" means here is precise, because the 20-run study showed that an
identical corpus is not an identical evidence set:

* the **corpus** is the ordered PMCID list plus a sha256 per JATS body
  (``record.corpus_digest``), so a re-typeset paper is detected rather than
  silently read;
* the **admitted set** is every stored statement that is not REJECTED, with its
  verbatim span offsets;
* the **selected set** is what ``statement_selection.select_for_rating`` returns
  over that admitted set, which is deterministic by construction — paper rank,
  then paragraph, then span start, then statement id — and is asserted identical
  on replay rather than assumed;
* the **arm** is the fingerprint, and a replay whose fingerprint differs from the
  fixture's is a different arm, not a replicate.

Nothing in this module calls a model. :func:`replay` takes a ``rate`` callable,
which is a provider stub in CI and a live client under ``make eval``.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable

from backend.assessment.statement_selection import _STANCE_MARK
from backend.eval.arms import Arm, arm_from_fingerprint

#: Quantities that MUST be identical between two arms. If one of these moves, the
#: arm changed something it was not supposed to change, and the comparison of the
#: sampled quantities is not interpretable.
INVARIANT_KEYS = (
    "corpus_order", "corpus_digest", "admitted_ids", "selected_ids",
    "selection_report", "public_id_sequence", "prisma_counts",
    "statement_span_digest",
)


@dataclass
class FrozenFixture:
    """One KER's frozen evidence, loadable without a database or a network."""
    ker_id: str
    fixture_id: str
    fingerprint: dict
    corpus_order: list[str]
    corpus_digest: dict[str, str]
    cap: int
    statements: list[dict]
    axes: list[str]
    source_record: str = ""
    minted_at: str = ""
    notes: list[str] = field(default_factory=list)

    @property
    def arm(self) -> Arm:
        return arm_from_fingerprint(self.fingerprint)

    def to_dict(self) -> dict:
        from dataclasses import asdict
        return asdict(self)

    @classmethod
    def load(cls, path: Path | str) -> "FrozenFixture":
        data = json.loads(Path(path).read_text())
        data.pop("schema", None)
        return cls(**data)

    def save(self, path: Path | str) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"schema": "ponder.frozen_fixture/1", **self.to_dict()}
        path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
        return path


def _digest(parts: Iterable[str]) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(p.encode("utf-8", "replace"))
        h.update(b"\x1f")
    return h.hexdigest()[:16]


def mint_fixture(record: Any, *, cap: int, fixture_id: str | None = None,
                 keep_claim_text: bool = False) -> FrozenFixture:
    """Trim a stored record to what a tier-1 replay needs.

    ``keep_claim_text`` is False by default and that is a licensing decision, not
    a size one: a statement's ``claim`` is a verbatim quote from an open-access
    paper, and a fixture committed to the repository should carry the span
    coordinates that locate the quote rather than the quote itself. A replay that
    needs the text reads it from the JATS cache the digest pins.
    """
    from datetime import datetime, timezone

    stmts = []
    for s in (record.statements or []):
        span = s.span
        stmts.append({
            "id": str(s.id),
            "public_id": getattr(s, "public_id", None),
            "consideration_key": str(s.consideration_key),
            "stance": s.stance.value,
            "supports": bool(s.supports),
            "status": str(getattr(s.status, "value", s.status)),
            "pmcid": str(getattr(span, "pmcid", "") or ""),
            "paragraph_index": getattr(span, "paragraph_index", None),
            "start": getattr(span, "char_start", None),
            "end": getattr(span, "char_end", None),
            "claim": (s.claim if keep_claim_text else ""),
        })
    axes = sorted({s["consideration_key"] for s in stmts})
    fp = record.run_fingerprint
    fp = fp.model_dump() if hasattr(fp, "model_dump") else dict(fp or {})
    fid = fixture_id or f"KER{record.ker_id}-{_digest([str(record.id)])}"
    return FrozenFixture(
        ker_id=str(record.ker_id),
        fixture_id=fid,
        fingerprint=json.loads(json.dumps(fp, default=str)),
        corpus_order=[str(p) for p in (record.pmcids_retrieved or [])],
        corpus_digest=dict(getattr(record, "corpus_digest", {}) or {}),
        cap=cap,
        statements=stmts,
        axes=axes,
        source_record=str(record.id),
        minted_at=datetime.now(timezone.utc).isoformat(),
        notes=([] if getattr(record, "corpus_digest", None) else [
            "This record carries no corpus_digest, so the fixture cannot detect a "
            "re-typeset paper. Replays against it are reproducible in selection and "
            "not in text."]),
    )


# ── the deterministic invariants ─────────────────────────────────────────────

def invariants(fixture: FrozenFixture) -> dict:
    """Quantities a replay must reproduce exactly, whatever the model does.

    ``selected_ids`` is the one that matters: it is the evidence set the rating
    call reads, and the 20-run study measured it overlapping between 16 and 27
    per cent across replicates of an identical corpus, because the cap was applied
    at admission inside a thread pool. Selection now runs once, afterwards, in an
    order that does not depend on thread timing — and this function is how that
    claim is checked rather than asserted.
    """
    from backend.models.evaluation import StatementStatus

    admitted = [s for s in fixture.statements
                if s["status"] != StatementStatus.REJECTED.value]
    ranks = {p: i for i, p in enumerate(fixture.corpus_order)}

    def key(s: dict) -> tuple:
        return (ranks.get(s["pmcid"], len(ranks)),
                s["paragraph_index"] if s["paragraph_index"] is not None else 1 << 30,
                s["start"] if s["start"] is not None else 1 << 30,
                s["id"])

    buckets: dict[str, list[dict]] = {}
    for s in admitted:
        buckets.setdefault(f"{s['consideration_key']}{_STANCE_MARK[s['stance']]}",
                           []).append(s)
    selected: list[str] = []
    report: dict[str, dict] = {}
    for label, group in sorted(buckets.items()):
        group.sort(key=key)
        limit = len(group) if fixture.cap is None or fixture.cap <= 0 else fixture.cap
        selected.extend(s["id"] for s in group[:limit])
        report[label] = {"admitted": len(group), "selected": min(limit, len(group)),
                         "cut": max(0, len(group) - limit),
                         "saturated": bool(fixture.cap and len(group) >= fixture.cap)}
    return {
        "corpus_order": list(fixture.corpus_order),
        "corpus_digest": dict(fixture.corpus_digest),
        "admitted_ids": sorted(s["id"] for s in admitted),
        "selected_ids": sorted(selected),
        "selection_report": report,
        "public_id_sequence": [s["public_id"] for s in fixture.statements
                               if s.get("public_id")],
        "prisma_counts": {},
        "statement_span_digest": _digest(
            f"{s['pmcid']}:{s['paragraph_index']}:{s['start']}:{s['end']}"
            for s in sorted(fixture.statements, key=lambda x: x["id"])),
    }


def invariants_from_record(record: Any, *, cap: int) -> dict:
    """The same quantities computed through the LIVE code path.

    This is the check that matters for NL-63: the fixture's own arithmetic and
    ``statement_selection.select_for_rating`` must agree. If they drift, the
    fixture is measuring itself.
    """
    from backend.assessment.statement_selection import select_for_rating
    report = select_for_rating(record, cap)
    selected = sorted(str(s.id) for s in (record.statements or [])
                      if getattr(s, "selected_for_rating", False))
    return {"selected_ids": selected,
            "selection_report": {k: dict(v) for k, v in report["buckets"].items()},
            "admitted": report["admitted"]}


def compare_invariants(a: dict, b: dict) -> list[dict]:
    """Every invariant that moved, named. An empty list is the pass condition."""
    moved: list[dict] = []
    for key in INVARIANT_KEYS:
        va, vb = a.get(key), b.get(key)
        if va != vb:
            moved.append({"quantity": key,
                          "arm_a": _summarise(va), "arm_b": _summarise(vb)})
    return moved


def _summarise(value: Any) -> Any:
    if isinstance(value, list) and len(value) > 6:
        return {"n": len(value), "head": value[:3], "tail": value[-3:]}
    if isinstance(value, dict) and len(value) > 6:
        return {"n": len(value), "keys": sorted(value)[:6]}
    return value


# ── replay ───────────────────────────────────────────────────────────────────

@dataclass
class ReplayOutcome:
    """One rating call's result, as the harness records it."""
    ker_id: str
    axis: str
    run_id: str
    arm_id: str
    level: str
    abstention_kind: str | None
    vote_levels: tuple[str, ...]
    narrative: str = ""
    n_selected: int = 0


def replay(fixture: FrozenFixture, *, rate: Callable[..., dict], axes: list[str],
           k: int, arm_id: str, run_prefix: str = "rep") -> list[ReplayOutcome]:
    """Rate each axis ``k`` times over the fixture's frozen selected set.

    ``rate(axis=..., statement_ids=..., replicate=...)`` returns a dict with
    ``rating`` (a level string or None), optional ``narrative``, and optional
    ``__call_failed__``. Everything that makes the call — the client, the model,
    the retry ladder — belongs to the caller; this function owns only the design.
    """
    inv = invariants(fixture)
    selected_by_axis: dict[str, list[str]] = {}
    by_id = {s["id"]: s for s in fixture.statements}
    for sid in inv["selected_ids"]:
        s = by_id[sid]
        if s["stance"] == "supports":
            selected_by_axis.setdefault(s["consideration_key"], []).append(sid)

    out: list[ReplayOutcome] = []
    for axis in axes:
        ids = selected_by_axis.get(axis, [])
        for i in range(k):
            reply = rate(axis=axis, statement_ids=ids, replicate=i,
                         fixture_id=fixture.fixture_id)
            level, kind = classify_reply(reply)
            out.append(ReplayOutcome(
                ker_id=fixture.ker_id, axis=axis,
                run_id=f"{run_prefix}{i + 1}", arm_id=arm_id,
                level=level, abstention_kind=kind,
                vote_levels=tuple(reply.get("vote_levels") or ()),
                narrative=str(reply.get("narrative") or ""),
                n_selected=len(ids)))
    return out


#: The four outcomes a rating reply can have. The distinction between an explicit
#: abstention and an unparseable reply is NL-61's, and it is made here as well as
#: in the engine so the harness never folds a parse failure into a level.
def classify_reply(reply: dict) -> tuple[str, str | None]:
    from backend.models.evaluation import ConfidenceLevel
    valid = {cl.value for cl in ConfidenceLevel}
    if reply.get("__call_failed__"):
        return "Not Specified", "call_failed"
    raw = reply.get("rating")
    if isinstance(raw, str) and raw.strip() in valid:
        value = raw.strip()
        if value == ConfidenceLevel.NOT_SPECIFIED.value:
            return value, "model_abstained"
        return value, None
    return "Not Specified", "unparseable"
