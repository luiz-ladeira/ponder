"""Check the rating colours in frontend/src/design/rating.tokens.json.

Run after any colour change:  python scripts/check_rating_contrast.py

The same limits are asserted in frontend/src/design/__tests__/rating.test.ts;
this script prints the measured values so a new colour can be tuned before the
test is run. Exit status 1 when a limit is missed.

Limits (WCAG 2.x contrast ratio, CIE76 Delta-E under Vienot 1999 colour-vision
simulation):
  - ink on fill, ordinal states:        >= 4.5
  - edge on the panel, every state:     >= 3
  - edge on the ground, ordinal states: >= 3
  - Delta-E between ordinal fills, normal vision and each simulated
    deficiency:                          >= 15
"""
from __future__ import annotations

import itertools
import json
import math
import sys
from pathlib import Path

TOKENS = Path(__file__).resolve().parent.parent / "frontend/src/design/rating.tokens.json"
ORDINAL = ("high", "moderate", "low")

_CVD = {
    "protan": [[0.11238, 0.88762, 0], [0.11238, 0.88762, 0], [0.00401, -0.00401, 1]],
    "deutan": [[0.29275, 0.70725, 0], [0.29275, 0.70725, 0], [-0.02234, 0.02234, 1]],
    "tritan": [[1, 0.15236, -0.15236], [0, 0.86717, 0.13283], [0, 0.10527, 0.89473]],
}


def _rgb(hex_colour: str) -> list[int]:
    h = hex_colour.lstrip("#")
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)]


def _linear(channel: int) -> float:
    c = channel / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _luminance(hex_colour: str) -> float:
    r, g, b = (_linear(x) for x in _rgb(hex_colour))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    hi, lo = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def _lab(hex_colour: str, vision: str | None = None) -> tuple[float, float, float]:
    lin = [_linear(x) for x in _rgb(hex_colour)]
    if vision:
        m = _CVD[vision]
        lin = [min(1.0, max(0.0, sum(m[i][j] * lin[j] for j in range(3)))) for i in range(3)]
    r, g, b = lin
    x = 0.4124564 * r + 0.3575761 * g + 0.1804375 * b
    y = 0.2126729 * r + 0.7151522 * g + 0.0721750 * b
    z = 0.0193339 * r + 0.1191920 * g + 0.9503041 * b
    white = (0.95047, 1.0, 1.08883)

    def f(t: float) -> float:
        return t ** (1 / 3) if t > 216 / 24389 else (24389 / 27 * t + 16) / 116

    fx, fy, fz = f(x / white[0]), f(y), f(z / white[2])
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def delta_e(a: str, b: str, vision: str | None = None) -> float:
    return math.dist(_lab(a, vision), _lab(b, vision))


def main() -> int:
    tokens = json.loads(TOKENS.read_text(encoding="utf8"))
    ground, panel, states = tokens["ground"], tokens["panel"], tokens["states"]
    failures: list[str] = []

    def check(label: str, value: float, limit: float) -> None:
        ok = value >= limit
        print(f"{'ok  ' if ok else 'FAIL'} {label}: {value:.2f} (>= {limit:g})")
        if not ok:
            failures.append(label)

    for name in ORDINAL:
        s = states[name]
        check(f"{name} ink on fill", contrast(s["ink"], s["fill"]), 4.5)
        check(f"{name} edge on ground", contrast(s["edge"], ground), 3)
    for name, s in states.items():
        check(f"{name} edge on panel", contrast(s["edge"], panel), 3)
    for a, b in itertools.combinations(ORDINAL, 2):
        for vision in (None, *_CVD):
            check(f"{a} vs {b} fill, {vision or 'normal vision'}",
                  delta_e(states[a]["fill"], states[b]["fill"], vision), 15)
    print(f"\n{len(failures)} limit(s) missed" if failures else "\nall limits met")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
