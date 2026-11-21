"""Watching frames for the navigator (plan M3 Task 7): is the screen still, frozen, or black?

Everything compares 64x36 grey thumbnails (`thumb`) by mean absolute difference (`diff`, 0..255), the same measure
the recorder uses to decide that the screen changed. Times come from `Frame.t` (capture time), never from the
caller's clock, so a slow poll can't make a moving screen look still. Callers that already have a frame's thumbnail
pass it as `th` (the navigator makes one per frame); otherwise it is computed.
"""

from __future__ import annotations

from collections import deque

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


def masked_diff(a: np.ndarray, b: np.ndarray, leave_out: np.ndarray | None) -> float:
    """`diff` without the cells in `leave_out` (a bool mask; None = all cells)."""
    if leave_out is None or not leave_out.any():
        return diff(a, b)
    return float(np.abs(a - b)[~leave_out].mean())


def is_black(img: np.ndarray, max_mean: float = 8.0, th: np.ndarray | None = None) -> bool:
    """A black (or nearly black) frame: a minimised or occluded capture, or a fade between scenes."""
    return float((thumb(img) if th is None else th).mean()) <= max_mean


# Screens whose whole background animates, so their pixels never settle: the title plays a video behind "TAP TO
# START" (live 2026-11-13: `nav` timed out there), the race view plays the race. The same screen held for still_s is
# enough, and the navigator's check just before an input is that a fresh frame still classifies as that screen. Keep
# this list to screens whose buttons stay put while the scene moves: a tap anywhere starts the game from the title; on
# the race view the only tap is its fixed skip button (Photo and the menu beside it are never tapped). The Grand
# Concert live (grand_live) plays for about two minutes and is never tapped at all: the policy holds until it ends.
# The result screen: confetti and the trainee's idle on the career-end rank screen moved for over 70 s (soak
# 2026-11-21: 14.5 grey levels between frames, twice STEADY_DIFF), so Next was never tapped and recovery restarted
# the game. Its only edges tap a template button (next_button, next_chibi) that stays put, and neither commits.
ANIMATED: frozenset[Screen] = frozenset({Screen.TITLE, Screen.RACE_VIEW, Screen.GRAND_LIVE, Screen.RESULT})


# Ambient motion: a character idling on a screen whose interface is still (live 2026-11-13: Kitasan's training preview
# moved the whole frame by 1.9-7.0 forever and the navigator timed out). A thumbnail cell that moved (by more than
# AMBIENT_CELL grey levels) in at least AMBIENT_SHARE of the last AMBIENT_WINDOW frames is ambient and left out of the
# stillness difference. A one-off change (choices sliding in) is never ambient, so it still resets stillness; and when
# more than AMBIENT_MAX of the frame is ambient (a video, a transition) nothing is left out.
AMBIENT_WINDOW = 12  # frames
AMBIENT_SHARE = 0.5  # 0.7 never settled on Kitasan (she doesn't move in every frame)
AMBIENT_CELL = 5  # grey levels (0..255); settles in 2.2 s at 0.16 s polling, 3.25 s at 0.25 s
AMBIENT_MAX = 0.4  # share of the frame


# Steady: only an idle animation moves. From the owner's old UmaBot (uma_bot/core/engine.py settle_rule, "steady";
# settings settle_steady_diff 7.5 / settle_steady_pairs 4 at 0.2 s): the Training screen's trainee idles at 4.0 p50,
# 6.7 max per pair, so it never passes still_diff. Every frame-to-frame difference under STEADY_DIFF for STEADY_S on
# the same screen counts as settled, without waiting AMBIENT_WINDOW frames for the ambient mask (2.2-3.25 s).
STEADY_DIFF = 7.5  # grey levels (0..255), the same thumbnail difference as still_diff
STEADY_S = 0.8  # seconds (4 pairs at 0.2 s)
# Only screens whose idling character is known to keep the pixels moving: elsewhere a fade between scenes would pass as
# steady and get an input (the replay fault suite caught that).
STEADY_SCREENS: frozenset[Screen] = frozenset({Screen.TRAINING_PREVIEW})


class Stillness:
    """True once the same screen has shown with consecutive thumbnails within `still_diff` for `still_s` seconds,
    leaving out ambient motion (above). For an `ANIMATED` screen, the same screen for `still_s` is enough."""

    def __init__(self, still_diff: float, still_s: float) -> None:
        self.still_diff = still_diff
        self.still_s = still_s
        self.reset()

    def reset(self) -> None:
        self._screen: Screen | None = None
        self._since = 0.0
        self._last: np.ndarray | None = None
        self._moves: deque[np.ndarray] = deque(maxlen=AMBIENT_WINDOW)
        self._ambient: np.ndarray | None = None
        self._steady_since = 0.0
        self._steady = False

    @property
    def steady(self) -> bool:
        """The last True came from the steady rule (idle motion under STEADY_DIFF), not from unchanged pixels."""
        return self._steady

    @property
    def ambient(self) -> np.ndarray | None:
        """The ambient cells left out of the last difference (a bool mask over the thumbnail), or None."""
        return self._ambient

    def _difference(self, th: np.ndarray, last: np.ndarray) -> float:
        d = np.abs(th - last)
        self._moves.append(d > AMBIENT_CELL)
        self._ambient = None
        if len(self._moves) < AMBIENT_WINDOW:
            return float(d.mean())
        ambient = np.mean(np.stack(self._moves), axis=0) >= AMBIENT_SHARE
        if not ambient.any() or ambient.mean() > AMBIENT_MAX:
            return float(d.mean())
        self._ambient = ambient
        return masked_diff(th, last, ambient)

    def update(self, f: Frame, screen: Screen, th: np.ndarray | None = None) -> bool:
        th = thumb(f.image) if th is None else th
        if screen != self._screen:
            self._moves.clear()  # another screen, another layout
        same = self._last is not None and screen == self._screen
        if not same or self._last is None or screen not in STEADY_SCREENS or diff(th, self._last) > STEADY_DIFF:
            self._steady_since = f.t
        moved = self._difference(th, self._last) > self.still_diff if self._last is not None else True
        if not same or (moved and screen not in ANIMATED):
            if not same:
                self._screen = screen
            self._since = f.t
            self._last = th
            self._steady = same and f.t - self._steady_since >= STEADY_S
            return self._steady
        self._last = th
        still = f.t - self._since >= self.still_s
        self._steady = not still and f.t - self._steady_since >= STEADY_S
        return still or self._steady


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
