"""The gift box and the mission lists (M7 dailies Task 3): which mission tab is selected, and whether Collect All is
live or greyed.

Boxes are reference pixels (1920x1080), measured on datasets/dailies-20261121 (live 2026-11-21, Global 1.35.5). The
selected tab and a live Collect All are the game's bright green; a greyed Collect All is a dark olive with grey text,
and the other tabs are white. Template matching can't tell them apart (it is brightness-normalised: a greyed button
and its live twin both score ~0.99), so these readers count green pixels instead. Measured green shares: the selected
tab 0.81-0.91, every other tab 0.00 (12 frames); a live Collect All 0.77-0.91, a greyed one 0.00 (14 frames, gift
box and missions). Anything in between (a tab or button mid-animation) is `Unsure`: the flow reads again.
"""

from __future__ import annotations

import cv2
import numpy as np

from umabot.device.port import Frame
from umabot.perception.match.templates import TemplateLibrary, to_reference
from umabot.perception.readers.base import Unsure

Box = tuple[int, int, int, int]

GIFT_NOTE = "gift_box_note"  # "Up to 100 gifts can be collected at once." under the gift list
HDR_MISSIONS = "hdr_missions"
HDR_EVENT = "hdr_event_missions"

# Tab bar (y 396-426): Missions has four equal tabs, the Story Event's missions three.
TAB_Y, TAB_H, TAB_PAD = 400, 22, 12
MISSION_TABS: tuple[tuple[str, int, int], ...] = (
    ("daily", 263, 408),
    ("main", 408, 553),
    ("titles", 553, 698),
    ("special", 698, 843),
)
EVENT_TABS: tuple[tuple[str, int, int], ...] = (("daily", 263, 456), ("titles", 456, 650), ("limited", 650, 843))

# Collect All's inner area (the label and the button face, clear of its rounded edge).
GIFT_COLLECT: Box = (588, 975, 197, 42)  # the gift box: Close | Collect All at the bottom of the panel
MISSION_COLLECT: Box = (455, 890, 197, 44)  # the mission lists: Back | Collect All | (Event Missions)

ON, OFF = 0.5, 0.1  # green share: above ON is selected / live, below OFF is not; between is mid-animation


def green_share(img: np.ndarray, box: Box) -> float:
    """Share of the box's pixels in the game's bright button green (hue 30-50 on OpenCV's 0-180 scale)."""
    x, y, w, h = box
    hsv = cv2.cvtColor(img[y : y + h, x : x + w], cv2.COLOR_BGR2HSV)
    hue, sat, val = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    return float(((hue > 30) & (hue < 50) & (sat > 120) & (val > 170)).mean())


def _tabs(img: np.ndarray, lib: TemplateLibrary) -> tuple[tuple[str, int, int], ...]:
    if lib.find(img, HDR_EVENT) is not None:
        return EVENT_TABS
    if lib.find(img, HDR_MISSIONS) is not None:
        return MISSION_TABS
    raise Unsure("mission_tab", "neither Missions nor Event Missions on the screen")


def mission_tab(frame: Frame, lib: TemplateLibrary) -> str:
    """The selected tab: "daily" | "main" | "titles" | "special" (Missions) or "daily" | "titles" | "limited"."""
    img = to_reference(frame.image)
    tabs = _tabs(img, lib)
    shares = [(name, green_share(img, (a + TAB_PAD, TAB_Y, b - a - 2 * TAB_PAD, TAB_H))) for name, a, b in tabs]
    on = [name for name, s in shares if s > ON]
    if len(on) != 1 or any(OFF <= s <= ON for _, s in shares):
        raise Unsure("mission_tab", f"tab greens {[(n, round(s, 2)) for n, s in shares]}")
    return on[0]


def collect_all_enabled(frame: Frame, lib: TemplateLibrary) -> bool:
    """Collect All is live (green) rather than greyed: on the gift box, or on a Missions / Event Missions tab."""
    img = to_reference(frame.image)
    if lib.find(img, GIFT_NOTE) is not None:
        box = GIFT_COLLECT
    else:
        _tabs(img, lib)  # a mission list, or Unsure
        box = MISSION_COLLECT
    share = green_share(img, box)
    if share > ON:
        return True
    if share < OFF:
        return False
    raise Unsure("collect_all", f"button green {share:.2f}")
