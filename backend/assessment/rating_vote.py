"""The plausibility rating as a k=3 ordinal median, with its agreement published.

Biological plausibility anchors the integrated indicator, so its variance
propagates to the headline number. Across the twenty-run study the axis was not
uniformly stable: KER302 split across replicates while KER972 and KER3356 were
unanimous. A single call publishes a point estimate that hides which of those a
reader is looking at.

Voting does not remove the instability — it measures it. That is why it comes
after the prompt fixes rather than instead of them: a well-posed prompt that still
splits 2-1 is telling you something about the evidence, while a split produced by
an underspecified prompt is telling you about the prompt.

Combination rules, in order:

* **Deterministic abstention wins outright.** If the evidence gate abstained the
  axis for a deterministic reason (no admissible evidence), no vote can produce a
  rating. A vote over nothing is not a measurement.
* **Model abstentions are excluded from the median and counted.** Two or more of
  three means the axis abstains: a majority that cannot rate is not a rating.
* **An unreadable reply is neither a level nor an abstention.** A reply that
  carries no parseable rating is an instrument failure, not a judgement about
  the evidence. It is passed to ``combine`` as ``UNPARSEABLE``, excluded from the
  median, counted separately as ``parse_failures``, and any outcome that has one
  and publishes no level is reported as ``unparseable`` rather than
  ``model_abstained``. It can never become a level.
* **A failed member is retried, and never counted.** A call that errored is not a
  vote for anything, and letting it reduce k would make the agreement fraction a
  function of the error rate.
* **Adjacent ties resolve downward.** With an even number of surviving votes a tie
  between adjacent levels takes the lower. The asymmetry is deliberate: over-
  claiming confidence in a causal relationship is the more costly error.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field

log = logging.getLogger(__name__)

#: Low → Moderate → High. The ordinal scale the median is taken over.
_ORDER = ("Low", "Moderate", "High")
_RANK = {level: i for i, level in enumerate(_ORDER)}

#: Marks a vote member whose reply carried no rating this code could read. It is
#: deliberately not None: None means the model ANSWERED Not Specified, which is a
#: judgement the Handbook allows, and folding an unreadable reply into that
#: conflated an instrument failure with a finding about the evidence.
UNPARSEABLE = "<unparseable>"


@dataclass
class VoteOutcome:
    """The combined rating and what the voting actually showed."""
    rating: str | None                     # None = the axis abstains
    k: int = 0                             # votes cast
    counted: int = 0                       # votes that carried a rating
    model_abstentions: int = 0
    failures: int = 0
    parse_failures: int = 0                # replies with no readable rating
    levels: list[str] = field(default_factory=list)
    abstained_deterministically: bool = False

    @property
    def abstention_kind(self) -> str | None:
        """Why no level was published, in the closed abstention vocabulary.

        None when a level was published. ``unparseable`` wins over
        ``model_abstained`` whenever any member's reply was unreadable: with an
        unreadable member the abstention cannot be called a finding about the
        evidence, because a readable third reply might have changed it.
        """
        if self.rating is not None:
            return None
        if self.abstained_deterministically:
            return "no_evidence"
        if self.parse_failures:
            return "unparseable"
        return "model_abstained"

    @property
    def agreement(self) -> float | None:
        """Fraction of counted votes that landed on the published level."""
        if not self.counted or self.rating is None:
            return None
        return sum(1 for level in self.levels if level == self.rating) / self.counted

    @property
    def spread(self) -> int | None:
        """How many ordinal levels the votes covered. 0 = unanimous."""
        if not self.levels:
            return None
        ranks = [_RANK[level] for level in self.levels if level in _RANK]
        return (max(ranks) - min(ranks)) if ranks else None

    @property
    def low_agreement(self) -> bool:
        """True at the minimum agreement a published level can have.

        With three counted votes that is 2/3 — one dissenter is ordinary, two
        different answers out of three is the matrix consuming a level that a
        third of the attempts disagreed with, and the indicator says so.
        """
        agreement = self.agreement
        return agreement is not None and agreement <= (1.0 / 3.0 * 2.0) + 1e-9

    def summary(self) -> str:
        if self.abstained_deterministically:
            return ("The axis abstained on the evidence gate, so no vote was taken: "
                    "a vote over no admissible evidence is not a measurement.")
        if self.rating is None:
            # The subject of this sentence is the UNION of the two ways a call
            # can fail to produce a level, because that union is what left the
            # axis without one. Reporting only the abstentions produced
            # "0 of 3 rating call(s) abstained, so the axis abstains" whenever
            # the cause was unreadable replies — a sentence that contradicts
            # itself, and that goes to the progress log and into
            # extra['vote']['summary'] where a reader sees it. The two causes
            # are still named separately inside the clause, because an
            # instrument failure is not a finding and an abstention is.
            could_not = self.model_abstentions + self.parse_failures
            causes = [f"{self.model_abstentions} abstained"] if self.model_abstentions else []
            if self.parse_failures:
                causes.append(f"{self.parse_failures} carried no readable rating, "
                              f"an instrument failure and not an abstention")
            detail = f" ({'; '.join(causes)})" if causes else ""
            return (f"{could_not} of {self.k} rating call(s) could not rate{detail}, "
                    f"so the axis abstains: a majority that cannot rate is not a "
                    f"rating.")
        agreement = self.agreement
        parts = [
            f"{self.rating} by ordinal median of {self.counted} rating call(s) "
            f"({', '.join(self.levels)})"
        ]
        if agreement is not None:
            parts.append(f"agreement {agreement:.0%}")
        if self.spread:
            parts.append(f"spread {self.spread} level(s)")
        if self.model_abstentions:
            parts.append(f"{self.model_abstentions} abstention(s) excluded")
        if self.parse_failures:
            parts.append(f"{self.parse_failures} unreadable reply(ies) excluded, "
                         f"not counted as abstentions")
        if self.failures:
            parts.append(f"{self.failures} failed call(s) retried and not counted")
        return "; ".join(parts) + "."


def combine(levels: list[str | None], *, failures: int = 0,
            deterministic_abstention: bool = False, k: int | None = None) -> VoteOutcome:
    """Combine k rating calls into one published level.

    ``levels`` carries one entry per call: a level name, None for a model
    abstention, or ``UNPARSEABLE`` for a reply with no readable rating. Failed
    calls are passed as ``failures`` and are not members of ``levels`` — they
    voted for nothing.
    """
    total = k if k is not None else len(levels) + failures
    if deterministic_abstention:
        return VoteOutcome(rating=None, k=total, failures=failures,
                           abstained_deterministically=True)

    rated = [str(x) for x in levels if x in _RANK]
    unreadable = sum(1 for x in levels if x == UNPARSEABLE)
    abstentions = sum(1 for x in levels if x not in _RANK and x != UNPARSEABLE)

    # Two or more members that cannot rate, of either kind, means the axis
    # abstains. Rating on a single surviving vote would publish a k=1 result
    # under a k=3 label. An unreadable reply is not an abstention, but it is
    # equally not a rating, so for this threshold the two are alike; for the
    # REASON they are not, which is why they are counted apart.
    if abstentions + unreadable >= 2:
        return VoteOutcome(rating=None, k=total, counted=len(rated),
                           model_abstentions=abstentions, failures=failures,
                           parse_failures=unreadable, levels=rated)
    if not rated:
        return VoteOutcome(rating=None, k=total, model_abstentions=abstentions,
                           failures=failures, parse_failures=unreadable)

    ranks = sorted(_RANK[level] for level in rated)
    mid = len(ranks) // 2
    if len(ranks) % 2:
        median_rank = ranks[mid]
    else:
        # Adjacent tie resolves DOWNWARD. Over-claiming confidence in a causal
        # relationship is the more costly error, so the asymmetry is deliberate
        # rather than a rounding convention.
        median_rank = min(ranks[mid - 1], ranks[mid])
    return VoteOutcome(rating=_ORDER[median_rank], k=total, counted=len(rated),
                       model_abstentions=abstentions, failures=failures,
                       parse_failures=unreadable, levels=rated)
