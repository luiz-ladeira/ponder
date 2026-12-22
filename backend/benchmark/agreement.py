"""Agreement statistics for Ponder's benchmark arms, with the scale taken seriously.

Four decisions are made here once, so no caller re-decides them:

**``Not Specified`` has no ordinal position.** ``confidence-level-type`` enumerates
High, Moderate, Low and Not Specified (`reference/aop-wiki.xsd:181-188`), and Ponder's
own vote module ranks only the first three (`rating_vote.py:36`). A weighted
coefficient needs a distance between every pair of categories, and there is no
defensible distance from Not Specified to Low. Every ordinal statistic here is
computed over the rated levels only; the Not Specified rate is returned beside it
as its own proportion. This is what makes ``kappa`` identical on a table with
Not Specified rows and on the same table with them removed.

**A coefficient is never returned alone.** :func:`agreement_block` returns the
marginals, the confusion matrix, raw agreement, the weighted coefficient, Gwet's
AC2, the mean signed ordinal difference and — for a two-rater table — Bowker's
test of marginal homogeneity. A rater that answers one level for every item scores
raw agreement 0.52 and AC2 0.56 against the endorsed quantitative-understanding
marginal while carrying no information; the block is what makes that visible.

**Items are clustered.** The same KER is graded by several AOPs, and the same KER
is run several times. Both make gradings within a KER dependent, so every interval
here comes from a bootstrap that resamples KERs, never rows.

**Undefined is returned as None, never as a number.** Kappa on a constant axis is
0/0. The quantitative-understanding axis read Low in 20 of 20 archived Ponder runs,
so this is the live case, not a corner one.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from itertools import combinations
from typing import Callable, Iterable, Sequence

#: The rated levels, low to high. ``Not Specified`` is deliberately absent.
ORDER: tuple[str, ...] = ("Low", "Moderate", "High")
RANK: dict[str, int] = {level: i for i, level in enumerate(ORDER)}
NOT_SPECIFIED = "Not Specified"


# ── distance metrics ─────────────────────────────────────────────────────────

def linear_weight(a: str, b: str) -> float:
    """Disagreement in ordinal steps, scaled to [0, 1]."""
    return abs(RANK[a] - RANK[b]) / (len(ORDER) - 1)


def quadratic_weight(a: str, b: str) -> float:
    return (abs(RANK[a] - RANK[b]) / (len(ORDER) - 1)) ** 2


def identity_weight(a: str, b: str) -> float:
    return 0.0 if a == b else 1.0


WEIGHTS: dict[str, Callable[[str, str], float]] = {
    "linear": linear_weight,
    "quadratic": quadratic_weight,
    "identity": identity_weight,
}


# ── the data shape ───────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Grading:
    """One rating of one item by one rater.

    ``cluster`` is the unit intervals are resampled over — a KER id for the
    reference-consistency reading, a KER id for a replicate campaign. ``item`` is
    what the raters are agreeing about. For the reference's internal consistency
    the two coincide; for a benchmark against Ponder they do not, because an
    (AOP, KER) slot is the item and the KER is the cluster.
    """
    item: str
    rater: str
    level: str
    cluster: str = ""

    @property
    def cluster_key(self) -> str:
        return self.cluster or self.item


#: How ``Not Specified`` is removed before an ordinal statistic is computed.
#:
#: ``"item"`` drops every grading of an item where ANY rater answered Not
#: Specified. This is the policy for a two-rater benchmark, and it is what makes
#: the coefficient on a table containing Not Specified identical to the
#: coefficient on the same table with those rows removed: dropping only the
#: abstaining grading would leave its partner behind and move the marginal.
#:
#: ``"grading"`` drops the abstaining grading and keeps the rest of the item.
#: This is the policy for a reference-consistency reading, where the number of
#: raters per item already varies and an item graded by four AOPs, one of which
#: abstained, still carries three comparable judgements.
NS_POLICY_ITEM = "item"
NS_POLICY_GRADING = "grading"


def _rated(gradings: Iterable[Grading],
           ns_policy: str = NS_POLICY_ITEM) -> list[Grading]:
    gradings = list(gradings)
    if ns_policy == NS_POLICY_ITEM:
        tainted = {g.item for g in gradings if g.level not in RANK}
        return [g for g in gradings if g.item not in tainted]
    return [g for g in gradings if g.level in RANK]


def not_specified_rate(gradings: Sequence[Grading]) -> tuple[int, int]:
    """``(count, denominator)`` of gradings on the unpositioned level."""
    total = len(gradings)
    return sum(1 for g in gradings if g.level == NOT_SPECIFIED), total


# ── coefficients ─────────────────────────────────────────────────────────────

def _within_item_pairs(gradings: Sequence[Grading]) -> list[tuple[str, str]]:
    by_item: dict[str, list[str]] = defaultdict(list)
    for g in gradings:
        by_item[g.item].append(g.level)
    pairs: list[tuple[str, str]] = []
    for levels in by_item.values():
        pairs.extend(combinations(levels, 2))
    return pairs


def raw_agreement(gradings: Sequence[Grading], *,
                  ns_policy: str = NS_POLICY_ITEM) -> float | None:
    """Fraction of within-item pairs that landed on the same level."""
    pairs = _within_item_pairs(_rated(gradings, ns_policy))
    if not pairs:
        return None
    return sum(1 for a, b in pairs if a == b) / len(pairs)


def weighted_kappa(gradings: Sequence[Grading], *, weights: str = "linear",
                   ns_policy: str = NS_POLICY_ITEM) -> float | None:
    """Fleiss-type generalised weighted kappa, variable raters per item.

    Observed disagreement is the mean weight over within-item pairs; expected
    disagreement is the mean weight over the pooled marginal product. Returns
    ``None`` when expected disagreement is zero, which is what a constant column
    produces: 0/0 is not 1.0 and must not be rendered as agreement.
    """
    w = WEIGHTS[weights]
    rated = _rated(gradings, ns_policy)
    pairs = _within_item_pairs(rated)
    if not pairs:
        return None
    observed = sum(w(a, b) for a, b in pairs) / len(pairs)
    marginal = Counter(g.level for g in rated)
    n = sum(marginal.values())
    expected = sum(
        (marginal[a] / n) * (marginal[b] / n) * w(a, b)
        for a in ORDER for b in ORDER
    )
    if expected <= 0:
        return None
    return 1.0 - observed / expected


def krippendorff_alpha(gradings: Sequence[Grading], *, metric: str = "ordinal",
                       ns_policy: str = NS_POLICY_ITEM) -> float | None:
    """Krippendorff's alpha with the ordinal or the nominal metric.

    The ordinal metric spaces the levels by the marginal counts between them
    (Krippendorff 2004, §11.3.2), so it is not the same quantity as a linear
    weighted kappa and the two are reported side by side rather than swapped.
    """
    rated = _rated(gradings, ns_policy)
    by_item: dict[str, list[str]] = defaultdict(list)
    for g in rated:
        by_item[g.item].append(g.level)
    units = {k: v for k, v in by_item.items() if len(v) > 1}
    if not units:
        return None
    marginal = Counter(level for levels in units.values() for level in levels)
    n = sum(marginal.values())
    if n < 2:
        return None

    if metric == "nominal":
        def delta(a: str, b: str) -> float:
            return 0.0 if a == b else 1.0
    elif metric == "ordinal":
        def delta(a: str, b: str) -> float:
            lo, hi = sorted((RANK[a], RANK[b]))
            between = sum(marginal[ORDER[g]] for g in range(lo, hi + 1))
            return (between - (marginal[a] + marginal[b]) / 2.0) ** 2
    else:  # pragma: no cover - guarded by the caller
        raise ValueError(f"unknown metric {metric!r}")

    observed = 0.0
    for levels in units.values():
        m = len(levels)
        observed += sum(delta(a, b) for a, b in combinations(levels, 2)) * (2.0 / (m - 1))
    observed /= n
    expected = sum(
        marginal[a] * marginal[b] * delta(a, b)
        for a, b in combinations(ORDER, 2)
    ) * 2.0 / (n * (n - 1))
    if expected <= 0:
        return None
    return 1.0 - observed / expected


def gwet_ac2(gradings: Sequence[Grading], *, weights: str = "linear",
             ns_policy: str = NS_POLICY_ITEM) -> float | None:
    """Gwet's AC2. Reported because the project proposed it, never alone.

    Its chance term is deliberately insensitive to marginal skew, which is the
    property that makes a constant rater score moderately. The block this is
    returned inside carries the marginals that expose that.
    """
    w = WEIGHTS[weights]
    rated = _rated(gradings, ns_policy)
    pairs = _within_item_pairs(rated)
    if not pairs:
        return None
    observed = sum(1.0 - w(a, b) for a, b in pairs) / len(pairs)
    marginal = Counter(g.level for g in rated)
    n = sum(marginal.values())
    q = len(ORDER)
    pi = {level: marginal[level] / n for level in ORDER}
    tw = sum(1.0 - w(a, b) for a in ORDER for b in ORDER) / (q * q)
    chance = tw * sum(pi[level] * (1.0 - pi[level]) for level in ORDER) / (q - 1)
    if chance >= 1.0:
        return None
    return (observed - chance) / (1.0 - chance)


def mean_signed_difference(gradings: Sequence[Grading], *, rater_a: str,
                           rater_b: str) -> float | None:
    """Mean ordinal steps by which ``rater_b`` sits above ``rater_a``.

    A coefficient is symmetric and cannot show direction. This can, and it is the
    quantity that distinguishes "disagrees" from "systematically higher".
    """
    by_item: dict[str, dict[str, str]] = defaultdict(dict)
    for g in _rated(gradings):
        by_item[g.item][g.rater] = g.level
    diffs = [
        RANK[v[rater_b]] - RANK[v[rater_a]]
        for v in by_item.values() if rater_a in v and rater_b in v
    ]
    if not diffs:
        return None
    return sum(diffs) / len(diffs)


def confusion_matrix(gradings: Sequence[Grading], *, rater_a: str,
                     rater_b: str) -> dict[str, dict[str, int]]:
    by_item: dict[str, dict[str, str]] = defaultdict(dict)
    for g in gradings:
        by_item[g.item][g.rater] = g.level
    levels = list(ORDER) + [NOT_SPECIFIED]
    matrix = {a: {b: 0 for b in levels} for a in levels}
    for v in by_item.values():
        if rater_a in v and rater_b in v:
            matrix.setdefault(v[rater_a], {}).setdefault(v[rater_b], 0)
            matrix[v[rater_a]][v[rater_b]] += 1
    return matrix


def bowker_symmetry(gradings: Sequence[Grading], *, rater_a: str,
                    rater_b: str) -> dict[str, float | int | None]:
    """Bowker's test of marginal homogeneity on a two-rater table.

    Only meaningful when exactly two raters grade each item, which is the
    benchmark shape (reference against Ponder) and not the reference-consistency
    shape (a variable number of AOPs per KER).
    """
    matrix = confusion_matrix(gradings, rater_a=rater_a, rater_b=rater_b)
    levels = [lv for lv in list(ORDER) + [NOT_SPECIFIED]]
    stat = 0.0
    df = 0
    for a, b in combinations(levels, 2):
        n_ab = matrix.get(a, {}).get(b, 0)
        n_ba = matrix.get(b, {}).get(a, 0)
        if n_ab + n_ba == 0:
            continue
        stat += (n_ab - n_ba) ** 2 / (n_ab + n_ba)
        df += 1
    if df == 0:
        return {"statistic": None, "df": 0, "p_value": None}
    try:
        from scipy.stats import chi2
        p = float(chi2.sf(stat, df))
    except Exception:                      # pragma: no cover - scipy is a hard dep
        p = None
    return {"statistic": stat, "df": df, "p_value": p}


# ── intervals ────────────────────────────────────────────────────────────────

def clopper_pearson(k: int, n: int, *, alpha: float = 0.05) -> tuple[float, float]:
    """Exact binomial interval. Used for proportions over independent units only."""
    if n == 0:
        return (0.0, 1.0)
    from scipy.stats import beta
    lo = 0.0 if k == 0 else float(beta.ppf(alpha / 2, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(1 - alpha / 2, k + 1, n - k))
    return lo, hi


def cluster_bootstrap(
    gradings: Sequence[Grading],
    statistic: Callable[[Sequence[Grading]], float | None],
    *,
    b: int = 2000,
    seed: int = 20261210,
    alpha: float = 0.05,
) -> dict[str, float | int | None]:
    """Percentile interval from resampling CLUSTERS with replacement.

    Resampling rows would treat several gradings of the same KER as independent
    and return an interval that is too narrow. ``n_clusters`` is returned because
    with few clusters the resample space is small and the endpoints sit on a
    coarse grid: at 4 clusters there are 35 distinct resamples, and the interval
    should be read as an order of magnitude, not a bound.
    """
    import random

    by_cluster: dict[str, list[Grading]] = defaultdict(list)
    for g in gradings:
        by_cluster[g.cluster_key].append(g)
    keys = sorted(by_cluster)
    point = statistic(gradings)
    if not keys:
        return {"point": point, "lo": None, "hi": None, "n_clusters": 0,
                "b": b, "seed": seed, "n_resamples_ok": 0}
    rng = random.Random(seed)
    draws: list[float] = []
    for _ in range(b):
        sample: list[Grading] = []
        for j, key in enumerate(rng.choices(keys, k=len(keys))):
            # Re-key the duplicate so a cluster drawn twice contributes two
            # independent items rather than collapsing into one.
            for g in by_cluster[key]:
                sample.append(Grading(item=f"{g.item}#{j}", rater=g.rater,
                                      level=g.level, cluster=f"{key}#{j}"))
        value = statistic(sample)
        if value is not None and not math.isnan(value):
            draws.append(value)
    if not draws:
        return {"point": point, "lo": None, "hi": None, "n_clusters": len(keys),
                "b": b, "seed": seed, "n_resamples_ok": 0}
    draws.sort()
    lo = draws[max(0, int(math.floor((alpha / 2) * len(draws))))]
    hi = draws[min(len(draws) - 1, int(math.ceil((1 - alpha / 2) * len(draws))) - 1)]
    return {"point": point, "lo": lo, "hi": hi, "n_clusters": len(keys),
            "b": b, "seed": seed, "n_resamples_ok": len(draws)}


# ── the block ────────────────────────────────────────────────────────────────

@dataclass
class AgreementBlock:
    """Everything that must be published together. Never a coefficient alone."""
    n_gradings: int
    n_items: int
    n_clusters: int
    n_pairs: int
    marginals: dict[str, int]
    marginals_by_rater: dict[str, dict[str, int]]
    raw_agreement: float | None
    kappa_linear: float | None
    kappa_linear_ci: dict
    krippendorff_ordinal: float | None
    gwet_ac2: float | None
    not_specified: dict[str, float | int]
    confusion: dict = field(default_factory=dict)
    mean_signed_difference: float | None = None
    bowker: dict = field(default_factory=dict)
    degenerate_rater: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        from dataclasses import asdict
        return asdict(self)


def agreement_block(
    gradings: Sequence[Grading],
    *,
    rater_a: str | None = None,
    rater_b: str | None = None,
    b: int = 2000,
    seed: int = 20261210,
    ns_policy: str = NS_POLICY_ITEM,
) -> AgreementBlock:
    """Compute the full reporting block for one field.

    ``rater_a``/``rater_b`` turn on the two-rater extras (confusion matrix, signed
    difference, Bowker). Leave them unset for a reference-consistency reading,
    where the number of raters per item varies.
    """
    rated = _rated(gradings, ns_policy)
    ns_count, ns_total = not_specified_rate(gradings)
    ns_lo, ns_hi = clopper_pearson(ns_count, ns_total) if ns_total else (None, None)
    marginals_by_rater: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for g in gradings:
        marginals_by_rater[g.rater][g.level] += 1
    degenerate = [
        rater for rater, counts in marginals_by_rater.items()
        if len([lv for lv, n in counts.items() if n and lv in RANK]) == 1
        and sum(n for lv, n in counts.items() if lv in RANK) > 1
    ]
    notes: list[str] = []
    if degenerate:
        notes.append(
            "A rater answered one rated level for every item it graded "
            f"({', '.join(sorted(degenerate))}). Its coefficients are not evidence of "
            "concordance: a constant rater carries no information, and the criterion "
            "must fail on the marginals whatever the coefficient says."
        )
    if ns_count:
        notes.append(
            f"{ns_count} of {ns_total} gradings read Not Specified. That level has no "
            "ordinal position, so it is excluded from every coefficient here and "
            f"reported as its own rate (deletion policy: {ns_policy})."
        )

    block = AgreementBlock(
        n_gradings=len(gradings),
        n_items=len({g.item for g in gradings}),
        n_clusters=len({g.cluster_key for g in gradings}),
        n_pairs=len(_within_item_pairs(rated)),
        marginals=dict(Counter(g.level for g in gradings)),
        marginals_by_rater={r: dict(c) for r, c in marginals_by_rater.items()},
        raw_agreement=raw_agreement(gradings, ns_policy=ns_policy),
        kappa_linear=weighted_kappa(gradings, weights="linear",
                                    ns_policy=ns_policy),
        kappa_linear_ci=cluster_bootstrap(
            gradings,
            lambda gs: weighted_kappa(gs, weights="linear", ns_policy=ns_policy),
            b=b, seed=seed),
        krippendorff_ordinal=krippendorff_alpha(gradings, metric="ordinal",
                                                ns_policy=ns_policy),
        gwet_ac2=gwet_ac2(gradings, weights="linear", ns_policy=ns_policy),
        not_specified={"count": ns_count, "n": ns_total,
                       "rate": (ns_count / ns_total) if ns_total else None,
                       "ci_lo": ns_lo, "ci_hi": ns_hi},
        degenerate_rater=sorted(degenerate),
        notes=notes,
    )
    if rater_a and rater_b:
        block.confusion = confusion_matrix(gradings, rater_a=rater_a, rater_b=rater_b)
        block.mean_signed_difference = mean_signed_difference(
            gradings, rater_a=rater_a, rater_b=rater_b)
        block.bowker = bowker_symmetry(gradings, rater_a=rater_a, rater_b=rater_b)
    return block
