"""Shared reader types: a value with confidence, or Unsure naming the field (never a guess)."""

from __future__ import annotations

from dataclasses import dataclass


class Unsure(Exception):
    """A field couldn't be read with enough confidence. `.field` names it."""

    def __init__(self, field: str, detail: str = "") -> None:
        super().__init__(f"{field}: {detail}" if detail else field)
        self.field = field


@dataclass(frozen=True)
class Read[T]:
    value: T
    confidence: float  # 0..1


def require_range(value: int | None, lo: int, hi: int, field: str) -> int:
    if value is None:
        raise Unsure(field, "unreadable")
    if not lo <= value <= hi:
        raise Unsure(field, f"{value} outside {lo}..{hi}")
    return value
