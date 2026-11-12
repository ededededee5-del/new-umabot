"""Reference-frame geometry.

All game coordinates in the bot are in a fixed 1920x1080 reference frame. Only the
platform layer converts them to real screen pixels of the game's client area.
"""
from __future__ import annotations

from dataclasses import dataclass

REF_W = 1920
REF_H = 1080


@dataclass(frozen=True)
class Rect:
    left: int
    top: int
    width: int
    height: int


def ref_to_screen(pt: tuple[int, int], client: Rect) -> tuple[int, int]:
    x, y = pt
    return (
        client.left + round(x * client.width / REF_W),
        client.top + round(y * client.height / REF_H),
    )


def screen_to_ref(pt: tuple[int, int], client: Rect) -> tuple[int, int]:
    x, y = pt
    return (
        round((x - client.left) * REF_W / client.width),
        round((y - client.top) * REF_H / client.height),
    )


def aspect_mismatch(client: Rect) -> float:
    """How far the client's aspect ratio is from 16:9 (0.0 = exact)."""
    return abs((client.width / client.height) / (REF_W / REF_H) - 1.0)
