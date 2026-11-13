"""The device port: everything the bot needs from the game machine (ADR 0001)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import numpy as np

from umabot.core.geometry import NormPoint, Viewport


class StopRequested(Exception):
    """The bot must stop now (stop key, failsafe corner, owner activity, carat guard)."""


class OwnerActivity(StopRequested):
    """The owner moved the mouse: the bot pauses and clicks nothing."""


class GameUnavailable(Exception):
    """No usable frame: the game is closed, minimised, or capture stopped delivering."""


@dataclass(frozen=True)
class Frame:
    """One captured game image. A dataclass, not pydantic, because it holds a numpy array."""

    image: np.ndarray  # BGR, the game viewport only
    t: float  # monotonic seconds when it was captured
    viewport: Viewport  # where this image sits on screen


class Device(Protocol):
    last_click_t: float | None  # monotonic time of the last click (same clock as Frame.t), None before any

    def frame(self) -> Frame: ...

    def click(self, p: NormPoint, label: str) -> None: ...

    def is_foreground(self) -> bool: ...
