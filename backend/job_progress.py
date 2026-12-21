"""Progress of a job as a percentage, a stage label and an ETA.

A job announces its stage with ``[STEP] <key> running|done`` and, where it
counts work, reports ``units(done, total)`` (papers read, references fetched).
The percentage is the weight of the stages before the current one plus the
current stage's weight times the fraction of its units done. A stage that never
reports units contributes nothing until it is done, and a number that cannot be
worked out is ``None``, never a guess.

The ETA is extrapolated from the percentage gained in the current stage, and
only once two units of that stage are done.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable

#: ``(step key, label, weight, share)`` in run order. The weights are relative:
#: the share of each stage in a typical run, not a promise of its duration.
#: ``share`` is the part of the stage the counted units cover (paper reading is
#: about 60% of the assessment stage; the rest is ratings and syntheses).
KER_STAGES = (
    ("fetch", "Fetching the relationship", 2, 1.0),
    ("query", "Building the search", 3, 1.0),
    ("search", "Searching and screening", 10, 1.0),
    ("fulltext", "Retrieving full texts", 20, 1.0),
    ("assess", "Extracting and assessing the evidence", 65, 0.6),
)
REASSESS_STAGES = (
    ("load", "Loading the assessment", 3, 1.0),
    ("references", "Reading reviewer-supplied references", 12, 1.0),
    ("ratings", "Re-deriving ratings", 40, 1.0),
    ("topics", "Re-writing topics and synthesis", 40, 1.0),
    ("save", "Saving", 5, 1.0),
)
STAGES_BY_KIND = {"ker": KER_STAGES, "reassess": REASSESS_STAGES}

MIN_UNITS_FOR_ETA = 2


class JobProgress:
    def __init__(self, stages, clock: Callable[[], float] = time.monotonic) -> None:
        self._stages = list(stages)
        self._clock = clock
        self._lock = threading.Lock()
        self._index: int | None = None      # the stage now running
        self._started = 0.0                 # when it started
        self._done = 0
        self._total = 0
        self._finished = False

    def step(self, key: str, state: str = "running") -> None:
        keys = [s[0] for s in self._stages]
        with self._lock:
            if key == "done" or (state != "running" and key == keys[-1]):
                self._finished = True
            elif key in keys and state == "running":
                self._index, self._started = keys.index(key), self._clock()
                self._done = self._total = 0

    def units(self, done: int, total: int) -> None:
        with self._lock:
            self._done, self._total = done, total

    def snapshot(self) -> dict:
        with self._lock:
            if self._finished:
                return {"percent": 100, "stage": "Done", "eta_seconds": None}
            if self._index is None:
                return {"percent": None, "stage": None, "eta_seconds": None}
            whole = sum(s[2] for s in self._stages)
            before = sum(s[2] for s in self._stages[:self._index])
            _key, label, weight, share = self._stages[self._index]
            fraction = min(1.0, self._done / self._total) if self._total else 0.0
            gained = 100 * weight * share * fraction / whole
            percent = min(99, int(100 * before / whole + gained))
            eta = None
            elapsed = self._clock() - self._started
            if self._done >= MIN_UNITS_FOR_ETA and gained > 0 and elapsed > 0:
                eta = int(round((100 - percent) * elapsed / gained))
            return {"percent": percent, "stage": label, "eta_seconds": eta}
