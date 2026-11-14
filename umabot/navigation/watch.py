"""Watching frames for the navigator (plan M3 Task 7): is the screen still, frozen, or black?

Everything compares 64x36 grey thumbnails (`thumb`) by mean absolute difference (`diff`, 0..255), the same measure
the recorder uses to decide that the screen changed. Times come from `Frame.t` (capture time), never from the
caller's clock, so a slow poll can't make a moving screen look still. Callers that already have a frame's thumbnail
pass it as `th` (the navigator makes one per frame); otherwise it is computed.
"""

from __future__ import annotations

import cv2
import numpy as np

from umabot.device.port import Frame
from umabot.perception.classify.screens import Screen
from umabot.perception.match.templates import to_reference

THUMB = (64, 36)  # width, height


def thumb(img: np.ndarray) -> np.ndarray:
    """A 64x36 grey thumbnail as int16 (so differences don't wrap)."""
    grey = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    return cv2.resize(grey, THUMB, interpolation=cv2.INTER_AREA).astype(np.int16)


def region_thumb(img: np.ndarray, box: tuple[int, int, int, int]) -> np.ndarray:
    """A grey thumbnail (64 wide, int16) of one area, given in reference pixels (1920x1080)."""
    x, y, w, h = box
    ref = to_reference(img)
    crop = ref[y : y + h, x : x + w]
    grey = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY) if crop.ndim == 3 else crop
    size = (64, max(4, round(64 * h / w)))
    return cv2.resize(grey, size, interpolation=cv2.INTER_AREA).astype(np.int16)


def diff(a: np.ndarray, b: np.ndarray) -> float:
    """Mean absolute difference of two thumbnails (0..255)."""
    return float(np.abs(a - b).mean())


def is_black(img: np.ndarray, max_mean: float = 8.0, th: np.ndarray | None = None) -> bool:
    """A black (or nearly black) frame: a minimised or occluded capture, or a fade between scenes."""
    return float((thumb(img) if th is None else th).mean()) <= max_mean


# Screens whose whole background animates, so their pixels never settle: the title plays a video behind "TAP TO
# START" (live 2026-11-13: `nav` timed out there). A tap anywhere starts the game, so acting on a moving title is safe;
# the same screen held for still_s is enough. Keep this list to screens where any tap position is harmless.
ANIMATED: frozenset[Screen] = frozenset({Screen.TITLE})


class Stillness:
    """True once the same screen has shown with consecutive thumbnails within `still_diff` for `still_s` seconds
    (for an `ANIMATED` screen, the same screen for `still_s` is enough)."""

    def __init__(self, still_diff: float, still_s: float) -> None:
        self.still_diff = still_diff
        self.still_s = still_s
        self.reset()

    def reset(self) -> None:
        self._screen: Screen | None = None
        self._since = 0.0
        self._last: np.ndarray | None = None

    def update(self, f: Frame, screen: Screen, th: np.ndarray | None = None) -> bool:
        th = thumb(f.image) if th is None else th
        moved = diff(th, self._last) > self.still_diff if self._last is not None else True
        if self._last is None or screen != self._screen or (moved and screen not in ANIMATED):
            self._screen = screen
            self._since = f.t
            self._last = th
            return False
        self._last = th
        return f.t - self._since >= self.still_s


class Frozen:
    """True once the pixels have stayed within `max_diff` of a reference frame for `after_s` seconds. The reference
    moves to the current frame whenever the difference grows past `max_diff`, so a slow drift counts as movement."""

    def __init__(self, after_s: float, max_diff: float) -> None:
        self.after_s = after_s
        self.max_diff = max_diff
        self.reset()

    def reset(self) -> None:
        self._ref: np.ndarray | None = None
        self._since = 0.0

    def update(self, f: Frame, th: np.ndarray | None = None) -> bool:
        th = thumb(f.image) if th is None else th
        if self._ref is None or diff(th, self._ref) > self.max_diff:
            self._ref = th
            self._since = f.t
            return False
        return f.t - self._since >= self.after_s
