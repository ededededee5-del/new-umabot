"""Normalised game coordinates.

Code refers to game positions as `NormPoint`s (0..1 across the detected game viewport). Fixtures and templates are
captured at a 1920x1080 reference frame, so `ref_to_norm` converts reference pixels. Only the device layer turns a
point into screen pixels, through the current `Viewport`.
"""

from __future__ import annotations

import math

from pydantic import BaseModel, ConfigDict, Field, field_validator

REF_W = 1920
REF_H = 1080


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Rect(_Frozen):
    left: int
    top: int
    width: int = Field(gt=0)
    height: int = Field(gt=0)


class NormPoint(_Frozen):
    x: float
    y: float

    @field_validator("x", "y")
    @classmethod
    def _in_unit_range(cls, v: float) -> float:
        if math.isnan(v) or not 0.0 <= v <= 1.0:
            raise ValueError(f"must be within 0..1, got {v}")
        return v


class Viewport(_Frozen):
    """Where the game is: the window's client area on screen, and the game's area inside that client."""

    client: Rect  # screen pixels
    game: Rect  # pixels relative to the client's top-left

    def to_screen(self, p: NormPoint) -> tuple[int, int]:
        g = self.game
        gx = min(g.width - 1, math.floor(p.x * g.width))
        gy = min(g.height - 1, math.floor(p.y * g.height))
        return self.client.left + g.left + gx, self.client.top + g.top + gy

    def from_screen(self, x: int, y: int) -> NormPoint:
        g = self.game
        nx = (x - self.client.left - g.left + 0.5) / g.width
        ny = (y - self.client.top - g.top + 0.5) / g.height
        return NormPoint(x=min(1.0, max(0.0, nx)), y=min(1.0, max(0.0, ny)))


def ref_to_norm(x: float, y: float, ref_w: int = REF_W, ref_h: int = REF_H) -> NormPoint:
    return NormPoint(x=x / ref_w, y=y / ref_h)
