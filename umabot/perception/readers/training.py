"""Read the training screen (one facility selected) into a FacilityRead. Raises Unsure; never guesses.

Boxes are reference pixels (1920x1080), measured on dev-a frames and tests/fixtures/screens/training_preview.

- Gains: a '+' (template gain_plus) in a column means that stat rises; no '+' means 0. The number after it is read
  by OCR from a box anchored on the '+'; reads that aren't clean, or that disagree, make the field Unsure.
- Bond bars: a 5-segment gauge under each support card portrait, with four dark dividers between the segments
  (that is what tells a bar from grass or sky behind it). Colour comes from the fill's hue and must agree with how
  full the bar is: blue below 60 %, green 60-79 %, orange 80 % and up, max when full (fact C3, r-m2-data.md).
- Hints: a red '!' on a portrait (template hint_card) for the selected facility; a red '!' on a facility button
  (template hint_badge) for any facility.
"""

from __future__ import annotations

import difflib
import re

import cv2
import numpy as np

from umabot.core.geometry import NormPoint, ref_to_norm
from umabot.core.state import STATS, Bond, FacilityRead
from umabot.device.port import Frame
from umabot.perception.match.templates import TemplateLibrary, to_reference
from umabot.perception.ocr.rapid import Ocr
from umabot.perception.readers.base import Unsure

Box = tuple[int, int, int, int]
FACILITIES = ("speed", "stamina", "power", "guts", "wit")
FACILITY_CX = {"speed": 337, "stamina": 445, "power": 552, "guts": 660, "wit": 768}  # button centres
BUTTON_Y = 880  # centre of an unraised button; the raised (selected) one still covers it
FACILITY_PTS: dict[str, NormPoint] = {f: ref_to_norm(x, BUTTON_Y) for f, x in FACILITY_CX.items()}

BANNER_BOX: Box = (225, 168, 200, 28)  # "Speed Lvl 1" over the top-left banner
GAIN_X = {"speed": 275, "stamina": 370, "power": 465, "guts": 560, "wit": 655, "sp": 750}  # column left edges
GAIN_SEARCH_Y = (664, 40)  # rows where a column's '+' sits
PERF_Y = {"da": 300, "pa": 355, "vo": 410, "vi": 465, "co": 520}  # Grand Concert performance rows (top)
PERF_SEARCH_X = (240, 100)
# The blue "Failure N%" bubble over the selected button. It bounces when a facility is picked (top 757-790) and
# fades while sliding to another facility; only a settled one (opaque, full size, centred on the button) is read.
BUBBLE_SEARCH_Y = (730, 110)
BUBBLE_HALF_W = 110
# Blue up to ~20 % failure, orange above (golden-b: 21 % blue, 24-33 % orange); same shape and place either way.
BUBBLE_HUES = ((95, 115), (8, 22))
BUBBLE_MIN_S, BUBBLE_MIN_V = 150, 200
BUBBLE_AREA, BUBBLE_W, BUBBLE_CENTRE = (5600, 6300), (156, 164), 6  # dev-a settled: area 5918-5950, width 160
PERCENT_IN_BUBBLE: Box = (35, 24, 90, 28)  # offset/size of "N%" from the bubble's top-left
GAIN_WIDTHS = (70, 60, 80)  # OCR box widths tried from the '+': the first clean read at >= GAIN_SURE wins outright
GAIN_SURE = 0.95
GAIN_MIN_SCORE = 0.9
_GAIN = re.compile(r"^\+(\d{1,3})$")

# The stat panel slides up into place after a facility is picked; while it moves, the gains sit below their rows.
# Settled, the orange label strip ("Speed  Stamina ...") and the teal "Skill Pts" label fill these boxes
# (dev-a: 0.60 and 0.54 on all 111 settled frames, 0.0 while sliding).
LABEL_STRIP: Box = (280, 702, 460, 12)
SKILL_LABEL: Box = (756, 702, 70, 12)
LABEL_MIN_ORANGE, LABEL_MIN_TEAL = 0.5, 0.45

CARD_SLOTS = 6
BAR_TOP0, SLOT_PITCH, BAR_SLACK = 234, 97, 4  # first bar's inner top row; distance between portraits
BAR_X = (859, 924)  # inside of the gauge, left to right (exclusive end)
BAR_DIVIDERS = (871, 884, 897, 910)  # each divider is two pixels wide, starting here
DIVIDER_CONTRAST = 25  # a divider is at least this much darker (HSV value) than the segments beside it
BAR_INSIDE = 0.9  # share of the gauge's inside that must be slate (empty) or saturated (filled)
HINT_SLOT_Y0, HINT_SLOT_H = 140, 50

# Hue ranges (OpenCV 0-179) of the bar fill, and the fill each colour allows (percent, with a few points of slack
# for the pixel measurement). A maxed bond has no gauge: a gold "MAX" plate replaces it (fact C3, golden-b), so a
# full orange gauge is still orange.
BOND_HUES: dict[Bond, tuple[int, int]] = {"blue": (88, 115), "green": (30, 55), "orange": (5, 25)}
BOND_FILL: dict[Bond, tuple[int, int]] = {"blue": (0, 62), "green": (57, 82), "orange": (77, 100)}
BADGE_HUE = (6, 160)  # a card's red/pink '!' badge (hue <= 6 or >= 160) can overlap the gauge above it: not fill


def bond_colour(hue: int, fill: int) -> Bond:
    """The bar's colour from its fill hue, checked against how full it is. An empty bar (fill 0) is blue."""
    if fill == 0:
        return "blue"
    colour = next((c for c, (lo, hi) in BOND_HUES.items() if lo <= hue <= hi), None)
    if colour is None:
        raise Unsure("bond", f"fill hue {hue} is no known bond colour")
    lo, hi = BOND_FILL[colour]
    if not lo <= fill <= hi:
        raise Unsure("bond", f"{colour} bar but {fill}% full")
    return colour


def read_selected(frame: Frame, ocr: Ocr) -> tuple[str, int]:
    """(facility, level) from the banner, e.g. ("wit", 2) for "Wit Lvl 2"."""
    text, score = ocr.read_scored(frame.image, BANNER_BOX)
    m = re.match(r"^\s*([A-Za-z]+)\s*Lv\w*\s*([1-5])\s*$", text or "")
    if score < GAIN_MIN_SCORE or not m:
        raise Unsure("selected", f"banner {text!r} ({score:.2f})")
    name = m.group(1).lower()
    best = max(FACILITIES, key=lambda f: difflib.SequenceMatcher(None, name, f).ratio())
    if difflib.SequenceMatcher(None, name, best).ratio() < 0.8:
        raise Unsure("selected", f"banner {text!r}")
    return best, int(m.group(2))


def _panel_settled(img: np.ndarray) -> bool:
    x, y, w, h = LABEL_STRIP
    strip = cv2.cvtColor(img[y : y + h, x : x + w], cv2.COLOR_BGR2HSV)
    hue = strip[..., 0]
    orange = ((hue <= 12) | (hue >= 170)) & (strip[..., 1] > 110) & (strip[..., 2] > 220)
    x, y, w, h = SKILL_LABEL
    label = cv2.cvtColor(img[y : y + h, x : x + w], cv2.COLOR_BGR2HSV)
    teal = (label[..., 0] >= 85) & (label[..., 0] <= 100) & (label[..., 1] > 150)
    return float(orange.mean()) >= LABEL_MIN_ORANGE and float(teal.mean()) >= LABEL_MIN_TEAL


def _percent_box(img: np.ndarray, facility: str) -> Box:
    """Where "N%" is, inside the settled failure bubble over `facility`'s button; Unsure if no settled bubble."""
    cx = FACILITY_CX[facility]
    y0, h = BUBBLE_SEARCH_Y
    hsv = cv2.cvtColor(img[y0 : y0 + h, cx - BUBBLE_HALF_W : cx + BUBBLE_HALF_W], cv2.COLOR_BGR2HSV)
    seen = ""
    for lo, hi in BUBBLE_HUES:
        mask = (hsv[..., 0] >= lo) & (hsv[..., 0] <= hi) & (hsv[..., 1] > BUBBLE_MIN_S) & (hsv[..., 2] > BUBBLE_MIN_V)
        n, _, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8))
        if n < 2:
            continue
        i = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
        x, y, w, _, area = (int(v) for v in stats[i])
        bx, by = cx - BUBBLE_HALF_W + x, y0 + y
        if (
            BUBBLE_AREA[0] <= area <= BUBBLE_AREA[1]
            and BUBBLE_W[0] <= w <= BUBBLE_W[1]
            and abs(bx + w // 2 - cx) <= BUBBLE_CENTRE
        ):
            ox, oy, ow, oh = PERCENT_IN_BUBBLE
            return bx + ox, by + oy, ow, oh
        seen += f" (area {area}, width {w}, centre {bx + w // 2})"
    if not seen:
        raise Unsure("failure", f"no bubble over {facility}")
    raise Unsure("failure", f"bubble over {facility} not settled{seen}")


def _gain(img: np.ndarray, ocr: Ocr, lib: TemplateLibrary, search: Box, field: str) -> int:
    plus = lib.find(img, "gain_plus", search=search)
    if plus is None:
        return 0
    px, py, _, _ = plus.box
    clean: list[int] = []
    for w in GAIN_WIDTHS:
        text, score = ocr.read_scored(img, (px - 2, py - 6, w, 32))
        m = _GAIN.match(text.replace(" ", ""))
        if not m or score < GAIN_MIN_SCORE:
            continue
        if score >= GAIN_SURE and not clean:
            return _gain_range(int(m.group(1)), field)
        clean.append(int(m.group(1)))
    if not clean or len(set(clean)) > 1:
        raise Unsure(field, f"'+' at {px},{py} but no agreeing clean read ({clean})")
    return _gain_range(clean[0], field)


def _gain_range(v: int, field: str) -> int:
    if not 1 <= v <= 100:
        raise Unsure(field, f"gain {v} outside 1..100")
    return v


def _bar(hsv: np.ndarray, top: int) -> int | None:
    """Fill percent of a bond bar whose inside starts at row `top`, or None if no bar is there."""
    x0, x1 = BAR_X
    inner = hsv[top + 1 : top + 9, x0:x1]
    s, v = inner[..., 1].astype(int), inner[..., 2].astype(int)
    h = inner[..., 0].astype(int)
    slate = (s < 50) & (v > 60) & (v < 140)
    badge = ((h <= BADGE_HUE[0]) | (h >= BADGE_HUE[1])) & (s > 90)
    filled = (s > 90) & (v > 120) & ~badge
    if float((slate | filled | badge).mean()) < BAR_INSIDE:
        return None
    vv = hsv[top + 2 : top + 8, :, 2].astype(int)
    for d in BAR_DIVIDERS:
        div = float(np.median(vv[:, d : d + 2].min(axis=1)))
        side = min(float(np.median(vv[:, d - 3])), float(np.median(vv[:, d + 4])))
        if side - div < DIVIDER_CONTRAST:
            return None
    mid = filled[3:5].any(axis=0)  # middle rows: filled columns, read left to right
    if not mid.any():
        return 0
    last = int(np.flatnonzero(mid)[-1])
    return min(100, round((last + 1) / (x1 - x0) * 100))


def read_bonds(frame: Frame) -> tuple[tuple[Bond, ...], tuple[int, ...]]:
    """Colour and fill percent of each support card's bond bar, top to bottom (portraits without a bar skipped)."""
    hsv = cv2.cvtColor(to_reference(frame.image), cv2.COLOR_BGR2HSV)
    bonds: list[Bond] = []
    fills: list[int] = []
    for k in range(CARD_SLOTS):
        base = BAR_TOP0 + SLOT_PITCH * k
        for top in sorted(range(base - BAR_SLACK, base + BAR_SLACK + 1), key=lambda t: abs(t - base)):
            fill = _bar(hsv, top)
            if fill is None:
                continue
            inner = hsv[top + 1 : top + 9, BAR_X[0] : BAR_X[1]]
            hh = inner[..., 0]
            sat = (inner[..., 1] > 90) & (inner[..., 2] > 120) & (hh > BADGE_HUE[0]) & (hh < BADGE_HUE[1])
            hue = int(np.median(inner[..., 0][sat])) if sat.any() else -1
            bonds.append(bond_colour(hue, fill))
            fills.append(fill)
            break
    return tuple(bonds), tuple(fills)


def _hints(img: np.ndarray, lib: TemplateLibrary) -> int:
    x, _, w, _ = lib.meta["hint_card"]["search"]
    return sum(
        lib.find(img, "hint_card", search=(x, HINT_SLOT_Y0 + SLOT_PITCH * k, w, HINT_SLOT_H)) is not None
        for k in range(CARD_SLOTS)
    )


def hinted_facilities(frame: Frame, lib: TemplateLibrary) -> frozenset[str]:
    """Facilities whose button shows the red '!' (some card there has a skill hint)."""
    out = set()
    for m in lib.find_all(to_reference(frame.image), "hint_badge"):
        cx = m.center[0] - 30  # the badge sits on the button's top-right
        out.add(min(FACILITIES, key=lambda f: abs(FACILITY_CX[f] - cx)))
    return frozenset(out)


def read_facility(frame: Frame, ocr: Ocr, lib: TemplateLibrary, expect: str | None = None) -> FacilityRead:
    """Everything shown for the selected facility. `expect`: the facility the caller just selected."""
    img = to_reference(frame.image)
    facility, level = read_selected(frame, ocr)
    if expect is not None and facility != expect:
        raise Unsure("selected", f"banner says {facility}, expected {expect}")
    if not _panel_settled(img):
        raise Unsure("gains", "the stat panel is not in place (still sliding in)")
    failure = ocr.read_number(img, _percent_box(img, facility), 0, 99, "failure")
    sy, sh = GAIN_SEARCH_Y
    gains = {k: _gain(img, ocr, lib, (x - 4, sy, 68, sh), k) for k, x in GAIN_X.items()}
    if not any(gains.values()):
        raise Unsure("gains", "no gain shown at all (every training raises something)")
    px, pw = PERF_SEARCH_X
    perf = {p: _gain(img, ocr, lib, (px, y - 8, pw, 44), f"perf_{p}") for p, y in PERF_Y.items()}
    bonds, fills = read_bonds(frame)
    hints = _hints(img, lib)
    if (hints > 0) != (facility in hinted_facilities(frame, lib)):
        raise Unsure("hints", f"{hints} card hint(s) but the {facility} button badge says otherwise")
    return FacilityRead(
        facility=facility,
        level=level,
        gains=gains,
        failure=failure.value,
        bonds=bonds,
        bond_fill=fills,
        hints=hints,
        performance_gain={p: v for p, v in perf.items() if v},
    )


def facility_fields(r: FacilityRead) -> dict[str, int | str | None]:
    """Flat label fields for the dataset (what a person checks against the frame)."""
    return {
        "facility": r.facility,
        "level": r.level,
        **{f"g_{k}": r.gains[k] for k in (*STATS, "sp")},
        "failure": r.failure,
        "perf": ",".join(f"{p}+{v}" for p, v in r.performance_gain.items()),
        "bonds": ",".join(r.bonds),
        "hints": r.hints,
    }
