"""Replicate-agreement statistics for a rated axis.

The quantity. Replicates of one KER are exchangeable, so the natural estimand is
the probability that two independent runs publish the same level. Two estimators
are reported for every KER and axis: **pairwise concordance** (the probability
directly) and the **modal reproduction rate** m/n with an exact interval. Pooling
is over KERs, with the KER as the cluster.

Four things this module refuses to do, each because it was measured to mislead:

* **No chance-corrected coefficient by default.** Fleiss's chance term is the
  marginal distribution of the same observations; over 4 KERs it carries no
  sampling stability, and on a constant axis the coefficient is 0/0. A statistic
  that is undefined on a perfectly agreeing axis is the wrong instrument for a
  release gate. :func:`fleiss_kappa` exists, returns ``None`` where it is
  undefined, and says why in its companion note.
* **No ordinal statistic over ``Not Specified``.** It is an abstention, not a
  level below Low.
* **No bare maximum ordinal distance.** An axis that read Low, Low, Low, Low,
  Not Specified across five replicates has a maximum ordinal distance of 0 — a
  perfect score for the most consequential instability a replicate study found.
  :func:`stability_block` reports the distance and the abstention-flip count
  together, and a caller cannot get one without the other.
* **No interval from resampling runs.** Runs within a KER are not independent
  units of a rating; the KER is.
"""
from __future__ import annotations

import math
import random
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from itertools import combinations
from typing import Callable, Iterable, Sequence

ORDER: tuple[str, ...] = ("Low", "Moderate", "High")
RANK: dict[str, int] = {level: i for i, level in enumerate(ORDER)}
NOT_SPECIFIED = "Not Specified"

#: Abstention kinds, as `models/evaluation.py` defines them, plus the
#: discriminator NL-61 adds. ``call_failed`` is excluded from every agreement
#: statistic: a call that did not complete voted for nothing.
EXCLUDED_FROM_AGREEMENT = ("call_failed",)


@dataclass(frozen=True)
class AxisRun:
    """One run's published outcome on one axis of one KER."""
    ker_id: str
    axis: str
    run_id: str
    level: str                       # a rated level, or "Not Specified"
    abstention_kind: str | None = None   # None | no_evidence | model_abstained
                                         # | unparseable | call_failed
    vote_levels: tuple[str, ...] = ()    # the k members, when the axis was voted
    arm: str = ""

    @property
    def counts_toward_agreement(self) -> bool:
        return self.abstention_kind not in EXCLUDED_FROM_AGREEMENT


# ── point estimators ─────────────────────────────────────────────────────────

def modal_level(levels: Sequence[str]) -> tuple[str | None, int]:
    """The most frequent level and its count. Ties resolve DOWNWARD.

    The tie rule matches ``rating_vote.combine``: over-claiming confidence in a
    causal relationship is the more costly error, so a 2-2 split between adjacent
    levels publishes the lower one, and the modal statistic must agree with the
    combination rule or the two measure different things.
    """
    if not levels:
        return None, 0
    counts = Counter(levels)
    best = max(counts.values())
    tied = [lv for lv, n in counts.items() if n == best]
    tied.sort(key=lambda lv: (RANK.get(lv, -1), lv))
    return tied[0], best


def modal_reproduction(levels: Sequence[str]) -> float | None:
    """Fraction of replicates that published the KER's modal level."""
    if not levels:
        return None
    _, best = modal_level(levels)
    return best / len(levels)


def pairwise_concordance(levels: Sequence[str]) -> float | None:
    """Probability that two independent replicates published the same level."""
    pairs = list(combinations(levels, 2))
    if not pairs:
        return None
    return sum(1 for a, b in pairs if a == b) / len(pairs)


def max_ordinal_distance(levels: Sequence[str]) -> int | None:
    """Widest ordinal gap over the RATED levels. ``None`` when none are rated."""
    ranks = [RANK[lv] for lv in levels if lv in RANK]
    return (max(ranks) - min(ranks)) if ranks else None


def abstention_flips(runs: Sequence[AxisRun]) -> int:
    """Replicates whose abstention state differs from the modal one.

    ST-10: the quantity a bare ordinal distance misses. A run that abstained where
    the others rated is a flip between assessable and unassessable, and through
    rollup guardrails 1 and 1b it abstains the whole indicator.
    """
    usable = [r for r in runs if r.counts_toward_agreement]
    if not usable:
        return 0
    kinds = [r.abstention_kind or "" for r in usable]
    modal = Counter(kinds).most_common(1)[0][0]
    return sum(1 for k in kinds if k != modal)


def clopper_pearson(k: int, n: int, *, alpha: float = 0.05) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    from scipy.stats import beta
    lo = 0.0 if k == 0 else float(beta.ppf(alpha / 2, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(1 - alpha / 2, k + 1, n - k))
    return lo, hi


def one_sided_lower_bound(n_failures: int, n: int, *, alpha: float = 0.05) -> float:
    """Exact one-sided lower bound on a reproduction probability.

    Why it is printed beside every perfect result: 5 replicates agreeing is
    consistent with a per-run reproduction probability as low as 0.549. A
    campaign that reports 5/5 without this number is reporting certainty it does
    not have.
    """
    if n == 0:
        return 0.0
    if n_failures == 0:
        return float(alpha ** (1.0 / n))
    from scipy.stats import beta
    k = n - n_failures
    return float(beta.ppf(alpha, k, n - k + 1))


def fleiss_kappa(by_ker: dict[str, Sequence[str]]) -> tuple[float | None, str]:
    """Fleiss's kappa, with the reason it should not be quoted here.

    Returned as ``(value, note)``. ``value`` is ``None`` when the chance term
    makes it undefined, which is exactly the case on an axis that never varies.
    """
    rows = {k: [lv for lv in v if lv in RANK] for k, v in by_ker.items()}
    rows = {k: v for k, v in rows.items() if len(v) > 1}
    if not rows:
        return None, "No KER has two or more rated replicates."
    n = len(next(iter(rows.values())))
    if any(len(v) != n for v in rows.values()):
        return None, ("Fleiss's kappa needs an equal number of ratings per item; "
                      "this collection does not have one.")
    p_bar = sum(
        (sum(c * (c - 1) for c in Counter(v).values()) / (n * (n - 1)))
        for v in rows.values()
    ) / len(rows)
    total = sum(len(v) for v in rows.values())
    marginal = Counter(lv for v in rows.values() for lv in v)
    p_e = sum((marginal[lv] / total) ** 2 for lv in ORDER)
    if abs(1.0 - p_e) < 1e-12:
        return None, (
            f"Undefined: the chance term is 1.0 because every rating in this "
            f"collection read the same level. Reported as constant, not as perfect "
            f"agreement; an axis that never varies has no measured discrimination.")
    value = (p_bar - p_e) / (1.0 - p_e)
    return value, (
        f"Chance term computed from the marginal of the same {total} observations "
        f"over {len(rows)} KER(s); it carries no sampling stability at this K and is "
        f"reported for comparability only. Concordance with a KER-cluster bootstrap "
        f"is the quantity to read.")


def exact_sign_test(pairs: Sequence[tuple[str, str]]) -> dict:
    """Two-sided exact sign test for an ordinal shift between two arms.

    ``pairs`` is ``(baseline_level, replacement_level)`` per KER. Ties are
    dropped, which is the standard sign test; the direction is reported whatever
    the p-value, because a non-significant systematic direction over 20 KERs is
    still the thing a reader needs to see.
    """
    rated = [(a, b) for a, b in pairs if a in RANK and b in RANK]
    ups = sum(1 for a, b in rated if RANK[b] > RANK[a])
    downs = sum(1 for a, b in rated if RANK[b] < RANK[a])
    n = ups + downs
    p = None
    if n:
        from scipy.stats import binomtest
        p = float(binomtest(ups, n, 0.5, alternative="two-sided").pvalue)
    direction = "none" if ups == downs else ("higher" if ups > downs else "lower")
    return {"n_pairs": len(rated), "n_discordant": n, "up": ups, "down": downs,
            "p_value": p, "direction": direction,
            "ties_dropped": len(rated) - n}


def jaccard(a: Iterable, b: Iterable) -> float | None:
    sa, sb = set(a), set(b)
    if not sa and not sb:
        return None
    return len(sa & sb) / len(sa | sb)


# ── clustering ───────────────────────────────────────────────────────────────

def ker_cluster_bootstrap(
    by_ker: dict[str, Sequence[str]],
    statistic: Callable[[Sequence[str]], float | None],
    *,
    b: int = 2000,
    seed: int = 20261210,
    alpha: float = 0.05,
) -> dict:
    """Percentile interval for a pooled per-KER statistic, resampling KERs.

    ``n_clusters`` is returned and must be printed with the interval: at 4
    clusters there are 35 distinct resamples, so the endpoints sit on a coarse
    grid and are an order of magnitude, not a bound.
    """
    keys = sorted(by_ker)
    per_ker = [statistic(by_ker[k]) for k in keys]
    usable = [v for v in per_ker if v is not None]
    point = (sum(usable) / len(usable)) if usable else None
    if len(keys) < 2:
        return {"point": point, "lo": None, "hi": None, "n_clusters": len(keys),
                "b": b, "seed": seed,
                "note": "Fewer than two clusters: no interval is estimable."}
    rng = random.Random(seed)
    draws: list[float] = []
    for _ in range(b):
        vals = [statistic(by_ker[k]) for k in rng.choices(keys, k=len(keys))]
        vals = [v for v in vals if v is not None]
        if vals:
            draws.append(sum(vals) / len(vals))
    if not draws:
        return {"point": point, "lo": None, "hi": None, "n_clusters": len(keys),
                "b": b, "seed": seed, "note": "No resample yielded a value."}
    draws.sort()
    lo = draws[max(0, int(math.floor((alpha / 2) * len(draws))))]
    hi = draws[min(len(draws) - 1, int(math.ceil((1 - alpha / 2) * len(draws))) - 1)]
    note = ""
    if len(keys) <= 6:
        note = (f"{len(keys)} clusters only: the resample space is small and these "
                f"endpoints sit on a coarse grid. Read them as an order of magnitude.")
    return {"point": point, "lo": lo, "hi": hi, "n_clusters": len(keys),
            "b": b, "seed": seed, "note": note}


# ── the reporting block ──────────────────────────────────────────────────────

@dataclass
class StabilityBlock:
    """Everything an axis must publish together. No field is optional."""
    axis: str
    n_kers: int
    n_runs: int
    per_ker: dict
    pooled_concordance: dict
    pooled_modal: dict
    max_ordinal_distance: dict
    abstention_flips: dict
    not_specified_rate: dict
    parse_failure_rate: dict
    call_failure_count: int
    fleiss: dict
    constant: bool
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        from dataclasses import asdict
        return asdict(self)


def stability_block(runs: Sequence[AxisRun], *, axis: str, b: int = 2000,
                    seed: int = 20261210) -> StabilityBlock:
    """Build the per-axis block from a flat list of run outcomes."""
    by_ker_runs: dict[str, list[AxisRun]] = defaultdict(list)
    for r in runs:
        if r.axis == axis:
            by_ker_runs[r.ker_id].append(r)

    usable: dict[str, list[AxisRun]] = {
        k: [r for r in v if r.counts_toward_agreement] for k, v in by_ker_runs.items()
    }
    levels: dict[str, list[str]] = {k: [r.level for r in v] for k, v in usable.items()}
    levels = {k: v for k, v in levels.items() if v}

    per_ker = {}
    for ker, lv in sorted(levels.items()):
        mode, best = modal_level(lv)
        lo, hi = clopper_pearson(best, len(lv))
        per_ker[ker] = {
            "n": len(lv),
            "levels": list(lv),
            "modal_level": mode,
            "modal_rate": best / len(lv),
            "modal_ci": [lo, hi],
            "one_sided_lower_bound": one_sided_lower_bound(len(lv) - best, len(lv)),
            "pairwise_concordance": pairwise_concordance(lv),
            "max_ordinal_distance": max_ordinal_distance(lv),
            "abstention_flips": abstention_flips(usable[ker]),
        }

    all_runs = [r for v in by_ker_runs.values() for r in v]
    agree_runs = [r for v in usable.values() for r in v]
    ns = sum(1 for r in agree_runs if r.level == NOT_SPECIFIED)
    parse = sum(1 for r in agree_runs if r.abstention_kind == "unparseable")
    failed = sum(1 for r in all_runs if r.abstention_kind == "call_failed")
    rated_levels = {lv for v in levels.values() for lv in v if lv in RANK}
    constant = len(rated_levels) <= 1 and bool(rated_levels)

    fk, fk_note = fleiss_kappa(levels)
    notes: list[str] = []
    if constant:
        notes.append(
            f"Every rated replicate on this axis read {next(iter(rated_levels))}. "
            f"Constancy is consistent with a stable measurement and equally "
            f"consistent with an axis that returns one level for every input; this "
            f"design cannot separate the two. Report the axis as UNTESTED for "
            f"discrimination, not as the reproducible one, until a discrimination "
            f"check shows it can return something else.")
    if any(v["abstention_flips"] for v in per_ker.values()):
        notes.append(
            "At least one KER flipped between rated and abstaining across "
            "replicates. Through rollup guardrails 1 and 1b that abstains the whole "
            "indicator on that replicate, and a bare ordinal distance scores it 0.")

    ns_lo, ns_hi = clopper_pearson(ns, len(agree_runs)) if agree_runs else (None, None)
    pf_lo, pf_hi = clopper_pearson(parse, len(agree_runs)) if agree_runs else (None, None)

    return StabilityBlock(
        axis=axis,
        n_kers=len(levels),
        n_runs=len(agree_runs),
        per_ker=per_ker,
        pooled_concordance=ker_cluster_bootstrap(levels, pairwise_concordance,
                                                 b=b, seed=seed),
        pooled_modal=ker_cluster_bootstrap(levels, modal_reproduction, b=b, seed=seed),
        max_ordinal_distance={
            "max": max((v["max_ordinal_distance"] or 0) for v in per_ker.values())
            if per_ker else None,
            "per_ker": {k: v["max_ordinal_distance"] for k, v in per_ker.items()},
        },
        abstention_flips={
            "total": sum(v["abstention_flips"] for v in per_ker.values()),
            "per_ker": {k: v["abstention_flips"] for k, v in per_ker.items()},
        },
        not_specified_rate={"count": ns, "n": len(agree_runs),
                            "rate": (ns / len(agree_runs)) if agree_runs else None,
                            "ci_lo": ns_lo, "ci_hi": ns_hi},
        parse_failure_rate={"count": parse, "n": len(agree_runs),
                            "rate": (parse / len(agree_runs)) if agree_runs else None,
                            "ci_lo": pf_lo, "ci_hi": pf_hi},
        call_failure_count=failed,
        fleiss={"value": fk, "note": fk_note},
        constant=constant,
        notes=notes,
    )


# ── variance decomposition (NL-62) ───────────────────────────────────────────

def variance_components(runs: Sequence[AxisRun], *, axis: str) -> dict:
    """Split rating variance into within-run, between-run and between-KER parts.

    The identification argument, in one line: vote members inside one run read an
    identical evidence set by construction, so their spread is rating-stage
    variance with the evidence FIXED; replicate runs of the same KER differ in the
    evidence the selection handed the rating, so their spread adds extraction and
    gather; and the difference between the two is the contribution of everything
    upstream of the rating call.

    Reported on two scales, because neither alone is honest:

    * **Concordance scale**, non-parametric and primary. The probability that two
      vote members of one run agree, and the probability that two runs of one KER
      agree. Both are proportions of the published level, which is the quantity
      the acceptance criteria are written on.
    * **Ordinal rank scale**, a nested random-effects decomposition by the method
      of moments. It is reported because a variance share is what the task asks
      for, and it is reported second because it treats Low/Moderate/High as
      equally spaced, which they are not known to be.

    A run with no recorded vote members contributes to the between-run term only,
    and ``within_run.n_runs_with_votes`` says how many did. When that number is
    zero the within-run term is ``None`` and the decomposition is NOT identified:
    this is the state the 2026-10-23 records are in, and the reason NL-60 is a
    prerequisite for NL-62.
    """
    rows = [r for r in runs if r.axis == axis and r.counts_toward_agreement]
    by_ker: dict[str, list[AxisRun]] = defaultdict(list)
    for r in rows:
        by_ker[r.ker_id].append(r)

    # within-run concordance, over vote members
    within_pairs, within_same, runs_with_votes = 0, 0, 0
    for r in rows:
        members = [lv for lv in r.vote_levels if lv in RANK]
        if len(members) > 1:
            runs_with_votes += 1
            for a, b in combinations(members, 2):
                within_pairs += 1
                within_same += int(a == b)

    # between-run concordance, over runs within a KER
    between_pairs, between_same = 0, 0
    for v in by_ker.values():
        for a, b in combinations([r.level for r in v], 2):
            between_pairs += 1
            between_same += int(a == b)

    within_conc = (within_same / within_pairs) if within_pairs else None
    between_conc = (between_same / between_pairs) if between_pairs else None
    share = None
    if within_conc is not None and between_conc is not None:
        d_within, d_between = 1.0 - within_conc, 1.0 - between_conc
        share = (d_within / d_between) if d_between > 0 else None

    components = _nested_components(by_ker)
    identified = within_pairs > 0
    return {
        "axis": axis,
        "identified": identified,
        "within_run": {
            "concordance": within_conc, "n_pairs": within_pairs,
            "n_runs_with_votes": runs_with_votes,
            "meaning": "rating-stage agreement with the evidence set held fixed",
        },
        "between_run": {
            "concordance": between_conc, "n_pairs": between_pairs,
            "n_kers": len(by_ker),
            "meaning": "total run-to-run agreement; adds gather and extraction",
        },
        "disagreement_share_from_rating_stage": share,
        "rank_scale_components": components,
        "note": (
            "Identified." if identified else
            "NOT identified: no run in this collection recorded more than one vote "
            "member, so the rating stage cannot be separated from extraction. This "
            "is what NL-60 exists to fix; without it the between-run figure is the "
            "only estimable quantity and it is a sum of at least three stages."
        ),
    }


def _nested_components(by_ker: dict[str, list[AxisRun]]) -> dict:
    """Method-of-moments variance components on the ordinal rank.

    Three levels: vote member within run, run within KER, KER. Negative estimates
    are reported as ``0.0`` with a flag rather than silently clipped, because a
    negative component means the model is wrong for the data, not that the
    variance is small.
    """
    member_ss, member_df = 0.0, 0
    run_means: dict[str, list[float]] = defaultdict(list)
    for ker, runs in by_ker.items():
        for r in runs:
            members = [RANK[lv] for lv in r.vote_levels if lv in RANK]
            if members:
                m = sum(members) / len(members)
                member_ss += sum((x - m) ** 2 for x in members)
                member_df += len(members) - 1
                run_means[ker].append(m)
            elif r.level in RANK:
                run_means[ker].append(float(RANK[r.level]))
    if not run_means:
        return {"member_within_run": None, "run_within_ker": None, "between_ker": None,
                "negative_estimate": False,
                "note": "No rated observation; components are not estimable."}

    sigma_member = (member_ss / member_df) if member_df else None

    run_ss, run_df = 0.0, 0
    ker_means: list[float] = []
    for ker, means in run_means.items():
        m = sum(means) / len(means)
        ker_means.append(m)
        run_ss += sum((x - m) ** 2 for x in means)
        run_df += len(means) - 1
    sigma_run = (run_ss / run_df) if run_df else None

    grand = sum(ker_means) / len(ker_means)
    ker_ss = sum((x - grand) ** 2 for x in ker_means)
    sigma_ker = (ker_ss / (len(ker_means) - 1)) if len(ker_means) > 1 else None

    negative = any(v is not None and v < 0 for v in (sigma_member, sigma_run, sigma_ker))
    return {
        "member_within_run": sigma_member,
        "run_within_ker": sigma_run,
        "between_ker": sigma_ker,
        "df": {"member": member_df, "run": run_df,
               "ker": (len(ker_means) - 1) if len(ker_means) > 1 else 0},
        "negative_estimate": negative,
        "note": ("Rank scale treats Low, Moderate and High as equally spaced, which "
                 "is an assumption the Handbook does not make. Read the concordance "
                 "scale first."),
    }
