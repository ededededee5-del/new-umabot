"""Legacy Select's legacy list (opened by tapping a slot): what the Set up build picker reads. Laptop frames,
2026-11-22 (tests/fixtures/screens/legacy_list/):

- Tabs Veteran Umamusume | Guests (the selected one solid green), a 5-column grid (cell 0 of the list is Remove), two
  rows in view, then a bar: View Sparks, Filters: OFF, the sort ("Date Acquired"), the order ("Asc"/"Desc").
- With View Sparks on, each cell shows its own blue spark (blue badge: SPD/STA/PWR/GUTS/WIT) and pink spark (pink
  badge: TURF/DIRT/SPRNT/MILE/MED/LONG/... ) with three stars under each, the filled ones yellow; guests and some
  veterans add a green UNIQ. Only the top row's badges are whole: the second row's sit under the bar, so the picker
  reads and taps the top row only.
- A cell the game won't take carries a red banner at its top: "Trainee" (the trainee's own character) or "Duplicate"
  (the other slot's character); its badges are greyed.
- The selected cell wears green arcs around its ring; only the top-left one is always in view.

Every reader raises Unsure rather than guess.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

import cv2
import numpy as np
from rapidfuzz import fuzz

from umabot.device.port import Frame
from umabot.perception.ocr.rapid import Ocr
from umabot.perception.readers.base import Unsure
from umabot.perception.readers.career_start import LEGACY_PLUS, green_share, letters, red_share
from umabot.perception.match.templates import to_reference

Box = tuple[int, int, int, int]

CELL_X = (323, 437, 551, 665, 779)  # the grid's columns (config/graph.yaml legacy_list_col_0..4)
ROW_Y = 650  # the top row's portraits (the tap point)
CELL_HALF = 57  # half a cell's width
BADGE_BAND = (680, 722)  # y range of the top row's badges and their stars
BADGE_TEXT_H = 17  # the badge's lettering from its top
STAR_BAND = (701, 716)
STAR_PITCH = 11  # px between star centres
STAR_FILL = 0.15  # share of yellow in a star's slot (filled 0.3+, grey 0)
WORD_MATCH = 75  # rapidfuzz ratio for a badge word ("ERONT" is FRONT)
MIN_BADGE_AREA = 200  # px of badge colour: smaller blobs are star outlines or portraits
BANNER = (-55, 592, 80, 20)  # dx, y, w, h: the red Trainee / Duplicate banner over a cell
BANNER_RED = 0.3
# The selection's top-left arc (dx, y, w, h): the lower arcs hide behind a guest's three badges (live 2026-11-22).
# Selected 0.48-0.54 on the fixtures, every other cell <= 0.07.
ARC = (-60, 600, 22, 28)
ARC_GREEN = 0.3
TAB_VETERAN: Box = (300, 545, 200, 22)
TAB_GUESTS: Box = (600, 545, 200, 22)
TAB_ON = 0.5
REMOVE: Box = (278, 642, 92, 30)  # "Remove", the list's cell 0, when the list is at its top
BAR_FILTERS: Box = (480, 826, 105, 26)
BAR_SORT: Box = (598, 826, 120, 26)
BAR_ORDER: Box = (758, 826, 40, 26)

HSV = tuple[tuple[int, int, int], tuple[int, int, int]]
BLUE: HSV = ((95, 120, 150), (110, 255, 255))
PINK: HSV = ((160, 100, 150), (178, 255, 255))
YELLOW: HSV = ((18, 120, 170), (32, 255, 255))

BLUE_WORDS = {"spd": "speed", "sta": "stamina", "pwr": "power", "guts": "guts", "wit": "wit"}
PINK_WORDS = {
    "turf": "turf",
    "dirt": "dirt",
    "sprnt": "sprint",
    "sprint": "sprint",
    "mile": "mile",
    "med": "medium",
    "long": "long",
    "front": "front",
    "frnt": "front",
    "pace": "pace",
    "late": "late",
    "end": "end",
}


@dataclass(frozen=True)
class CellLabel:
    blue: tuple[str, int] | None  # (stat, stars); None on a marked (greyed) cell
    pink: tuple[str, int] | None  # (spark, stars)
    marked: bool  # a Trainee / Duplicate banner: the game won't take it


@dataclass(frozen=True)
class ListBar:
    filters_on: bool
    sort: str  # lower-case letters, e.g. "date acquired"
    ascending: bool


def _img(frame: Frame) -> np.ndarray:
    return to_reference(frame.image)


def _mask(hsv: np.ndarray, rng: HSV) -> np.ndarray:
    return cv2.inRange(hsv, np.array(rng[0]), np.array(rng[1]))


def _badges(img: np.ndarray, col: int, rng: HSV) -> list[Box]:
    """Boxes (frame coordinates) of one colour's badges in the top row's cell `col`."""
    x0, y0, y1 = CELL_X[col] - CELL_HALF, BADGE_BAND[0], BADGE_BAND[1]
    hsv = cv2.cvtColor(img[y0:y1, x0 : x0 + 2 * CELL_HALF], cv2.COLOR_BGR2HSV)
    n, _, stats, _ = cv2.connectedComponentsWithStats(_mask(hsv, rng))
    return [(int(s[0]) + x0, int(s[1]) + y0, int(s[2]), int(s[3])) for s in stats[1:] if s[4] >= MIN_BADGE_AREA]


def _stars(img: np.ndarray, box: Box) -> int:
    """Filled (yellow) stars under a badge: three slots STAR_PITCH apart, centred under it (filled stars touch, so
    blobs won't do; a long word's badge is wider than its stars)."""
    x, _, w, _ = box
    c = x + w // 2
    hsv = cv2.cvtColor(img[STAR_BAND[0] : STAR_BAND[1], c - 17 : c + 17], cv2.COLOR_BGR2HSV)
    yellow = _mask(hsv, YELLOW) > 0
    return sum(1 for i in (-1, 0, 1) if yellow[:, 17 + i * STAR_PITCH - 4 : 17 + i * STAR_PITCH + 4].mean() >= STAR_FILL)


def _word(ocr: Ocr, img: np.ndarray, box: Box, words: dict[str, str], field: str) -> str:
    x, y, w, _ = box
    text, score = ocr.read_scored(img, (x - 2, y, w + 4, BADGE_TEXT_H))
    key = re.sub(r"[^a-z]", "", text.lower())
    if key in words:
        return words[key]
    scored = sorted(((fuzz.ratio(key, w), w) for w in words), reverse=True)
    if key and scored[0][0] >= WORD_MATCH and scored[0][0] > scored[1][0]:
        return words[scored[0][1]]
    raise Unsure(field, f"badge read {text!r} ({score:.2f})")


def _one(boxes: list[Box], field: str) -> Box:
    if len(boxes) != 1:
        raise Unsure(field, f"{len(boxes)} badges of that colour")
    return boxes[0]


def cell_label(frame: Frame, col: int, ocr: Ocr) -> CellLabel:
    """The top row's cell `col` (0-4): its own blue and pink spark with stars, or `marked` (greyed, no badges)."""
    img = _img(frame)
    marked = red_share(img, (CELL_X[col] + BANNER[0], BANNER[1], BANNER[2], BANNER[3])) >= BANNER_RED
    if marked:  # greyed: not read (the game won't take it; the picker only checks it is marked)
        return CellLabel(None, None, True)
    blues, pinks = _badges(img, col, BLUE), _badges(img, col, PINK)
    field = f"legacy_cell_{col}"
    b, p = _one(blues, field + "_blue"), _one(pinks, field + "_pink")
    bs, ps = _stars(img, b), _stars(img, p)
    if not (1 <= bs <= 3 and 1 <= ps <= 3):
        raise Unsure(field, f"stars {bs}/{ps}")
    return CellLabel(
        (_word(ocr, img, b, BLUE_WORDS, field), bs), (_word(ocr, img, p, PINK_WORDS, field), ps), marked
    )


def selected_col(frame: Frame) -> int | None:
    """The top row's cell wearing the selection arcs, or None (none, or more than one)."""
    img = _img(frame)
    hits = [
        c
        for c, cx in enumerate(CELL_X)
        if green_share(img, (cx + ARC[0], ARC[1], ARC[2], ARC[3])) >= ARC_GREEN
    ]
    return hits[0] if len(hits) == 1 else None


def list_tab(frame: Frame) -> Literal["veteran", "guests"]:
    img = _img(frame)
    v, g = green_share(img, TAB_VETERAN), green_share(img, TAB_GUESTS)
    if v >= TAB_ON > g:
        return "veteran"
    if g >= TAB_ON > v:
        return "guests"
    raise Unsure("legacy_tab", f"tab greens {v:.2f}/{g:.2f}")


def at_top(frame: Frame, ocr: Ocr) -> bool:
    """The list shows its first row (the Remove cell)."""
    text, _ = ocr.read_scored(_img(frame), REMOVE)
    return "remove" in letters(text)


def bar(frame: Frame, ocr: Ocr) -> ListBar:
    img = _img(frame)
    f, _ = ocr.read_scored(img, BAR_FILTERS)
    s, _ = ocr.read_scored(img, BAR_SORT)
    o, _ = ocr.read_scored(img, BAR_ORDER)
    fl, ol = letters(f), letters(o)
    if "filters" not in fl or not ("off" in fl or fl.endswith(" on")):
        raise Unsure("legacy_bar", f"filters read {f!r}")
    if ol not in ("asc", "desc"):
        raise Unsure("legacy_bar", f"order read {o!r}")
    if not letters(s):
        raise Unsure("legacy_bar", "sort unread")
    return ListBar(filters_on="off" not in fl, sort=letters(s), ascending=ol == "asc")


def slot_filled(frame: Frame, slot: int) -> bool:
    """Legacy Select's slot (1 or 2) holds a legacy: its green "+" is gone."""
    return green_share(_img(frame), LEGACY_PLUS[slot - 1]) < 0.3
