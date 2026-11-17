"""Small shared maths helpers."""

from __future__ import annotations

from collections.abc import Sequence
from itertools import pairwise


def interpolate(x: float, pts: Sequence[tuple[float, float]]) -> float:
    """auto-derby mathtools.interpolate: piecewise linear through `pts`, clamped to the end points."""
    if x <= pts[0][0]:
        return pts[0][1]
    for (x0, y0), (x1, y1) in pairwise(pts):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return pts[-1][1]
