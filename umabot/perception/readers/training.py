"""Read the training screen (one facility selected) into a FacilityRead. Raises Unsure; never guesses.

Boxes are reference pixels (1920x1080), measured on dev-a frames and tests/fixtures/screens/training_preview.

- Gains: a '+' (template gain_plus) in a column means that stat rises; no '+' means 0. The "+N" is read by the
  digit-glyph matcher (ocr/glyphs.py, fonts in assets/glyphs: `gain` above the stat panel, `gain_small` beside the
  Grand Concert rows) and cross-checked by OCR (ADR 0007). The OCR reads one line: every glyph-read "+N", cropped to
  its glyphs, side by side ("+16 +8 +8 +19"; one model run instead of one per gain). Then, per gain:
  glyphs and a clean line agree -> the value; they disagree -> Unsure; the line not clean (score < GAIN_MIN_SCORE,
  or not one "+N" per gain) -> the glyph value (the glyph matcher has its own thresholds and margins; RapidOCR
  stumbling on these outlined digits over busy art is the failure golden round 1 found); glyphs unsure -> Unsure,
  whatever OCR says. A stat gain is centred in its column: a "+N" off the column's centre (a lost digit) is Unsure.
  A boosted gain is gold behind a chevron ("︽+37", golden-c): the `gain` font has the chevron and gold variants, the
  chevron counts as the start of the number for the centre check, and the OCR line holds only the "+N" part.
- Banner ("Speed Lvl 1") and failure percent: glyphs first (`light` solid fonts in assets/glyphs, ADR 0007: white text
  on a colour, read on glyphs.light_text). The banner's blobs must group as "<word> Lvl <n>"; the word is one glyph of
  `banner_word`, the level one of `banner_level`; the failure "N%" is read by `failure`. OCR reads only what the glyphs
  refuse (a char not cut yet, e.g. a failure digit dev never showed; a sparkle over the bubble), as before.
- OCR: what the glyphs refused, and the gains line, go to RapidOCR in one batch (none at all when there is nothing to
  read). Frames that will be refused before the gains matter (panel still sliding in, no settled failure bubble)
  read only the banner.
- Bond bars: a 5-segment gauge under each support card portrait, with four dark dividers between the segments
  (that is what tells a bar from grass or sky behind it). Colour comes from the fill's hue and must agree with how
  full the bar is: blue below 60 %, green 60-79 %, orange 80 % and up, max when full (fact C3, r-m2-data.md).
- Hints: a red '!' on a portrait (template hint_card) for the selected facility; a red '!' on a facility button
  (template hint_badge) for any facility.
"""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass

import cv2
import numpy as np

from umabot.core.geometry import NormPoint, ref_to_norm
from umabot.core.state import STATS, Bond, FacilityRead
from umabot.device.port import Frame
from umabot.perception.match.templates import TemplateLibrary, to_reference
from umabot.perception.ocr.glyphs import (
    Font,
    GlyphRead,
    char_at,
    ink_parts,
    light_region,
    read_plus_number,
    read_solid_number,
    shipped_font,
    union_box,
)
from umabot.perception.ocr.rapid import Ocr, number_from
from umabot.perception.readers.base import Unsure

Box = tuple[int, int, int, int]
FACILITIES = ("speed", "stamina", "power", "guts", "wit")
FACILITY_CX = {"speed": 337, "stamina": 445, "power": 552, "guts": 660, "wit": 768}  # button centres
BUTTON_Y = 880  # centre of an unraised button; the raised (selected) one still covers it
FACILITY_PTS: dict[str, NormPoint] = {f: ref_to_norm(x, BUTTON_Y) for f, x in FACILITY_CX.items()}

BANNER_BOX: Box = (225, 168, 200, 28)  # "Speed Lvl 1" over the top-left banner (OCR)
# The banner's text for the glyphs: inside the banner (its slanted top edge and the light scene right of it stay out).
# Dev: every settled frame's text splits into "<word> Lvl <n>" here; between words 6-13 px, within a word <= 3 px.
BANNER_TEXT: Box = (231, 172, 138, 22)
BANNER_WORD_GAP = 5
GAIN_X = {"speed": 275, "stamina": 370, "power": 465, "guts": 560, "wit": 655, "sp": 750}  # column left edges
GAIN_SEARCH_Y = (664, 40)  # rows where a column's '+' sits
PERF_Y = {"da": 300, "pa": 355, "vo": 410, "vi": 465, "co": 520}  # Grand Concert performance rows (top)
PERF_SEARCH_X = (240, 100)
# The blue "Failure N%" bubble over the selected button. It bounces when a facility is picked (top 757-790) and
# fades while sliding to another facility; only a settled one (opaque, full size, centred on the button) is read.
BUBBLE_SEARCH_Y = (730, 110)
BUBBLE_HALF_W = 110
BUBBLE_X0 = min(FACILITY_CX.values()) - BUBBLE_HALF_W  # the strip searched over all five buttons
BUBBLE_X1 = max(FACILITY_CX.values()) + BUBBLE_HALF_W
# Blue up to ~20 % failure, orange above (golden-b: 21 % blue, 24-33 % orange); same shape and place either way.
BUBBLE_HUES = ((95, 115), (8, 22))
BUBBLE_MIN_S, BUBBLE_MIN_V = 150, 200
BUBBLE_AREA, BUBBLE_W, BUBBLE_CENTRE = (5600, 6300), (156, 164), 6  # dev-a settled: area 5918-5950, width 160
PERCENT_IN_BUBBLE: Box = (35, 24, 90, 28)  # offset/size of "N%" from the bubble's top-left (OCR)
FAILURE_IN_BUBBLE: Box = (35, 20, 90, 21)  # the same for the glyphs: the digits (rows 23-38) clear of every edge
GAIN_MIN_SCORE = 0.9  # an OCR read of a gain (or the banner) below this score is not clean
# A stat gain "+N" is centred in its column: centre ('+' to last digit) = column left + GAIN_CENTRE_DX. Dev: 45-48
# for one and two digits in all six columns; a lost last digit moves it ~10 px.
GAIN_CENTRE_DX, GAIN_CENTRE_TOL = 46, 3
GAIN_OCR_PAD = 4  # each gain's crop in the OCR line spans its glyphs plus this on each side
# A glyph read is confident when every glyph scores at least CONFIDENT_SCORE and every digit leads its runner-up by at
# least CONFIDENT_LEAD: it needs no OCR cross-check (ADR 0007, ruling of golden round 2); only the other gains go to
# the OCR line. Dev (337 settled frames, 1,445 gains): a clean OCR line never disagreed with the glyphs; 1,444 reads
# score >= 0.95 (a digit half blended with another scored 0.85-0.88); leads run from 0.134 (3 vs 8, 5 vs 6), and the
# reads under 0.15 (26) keep OCR's second vote. 316 of the 337 frames need no OCR line.
CONFIDENT_SCORE = 0.95
CONFIDENT_LEAD = 0.15
GAIN_LINE_GAP = 16  # white px between two gains in the OCR line (dev: the line agreed with the glyphs on 212/212)


@dataclass(frozen=True)
class GainFonts:
    stat: Font  # the gains above the stat panel
    perf: Font  # the smaller Grand Concert performance gains


def gain_fonts() -> GainFonts:
    return GainFonts(stat=shipped_font("gain"), perf=shipped_font("gain_small"))


@dataclass(frozen=True)
class NumberFonts:
    failure: Font  # "N%" in the failure bubble
    word: Font  # the banner's facility name, one glyph per word
    level: Font  # the banner's level digit


def number_fonts() -> NumberFonts:
    return NumberFonts(
        failure=shipped_font("failure"), word=shipped_font("banner_word"), level=shipped_font("banner_level")
    )


# The stat panel slides up into place after a facility is picked; while it moves, the gains sit below their rows.
# Settled, the orange label strip ("Speed  Stamina ...") and the teal "Skill Pts" label fill these boxes
# (dev-a: 0.60 and 0.54 on all 111 settled frames, 0.0 while sliding).
LABEL_STRIP: Box = (280, 702, 460, 12)
SKILL_LABEL: Box = (756, 702, 70, 12)
LABEL_MIN_ORANGE, LABEL_MIN_TEAL = 0.5, 0.45
LABEL_HUE_SPREAD = 6  # the header strip's hue around its most common value
LABEL_MIN_VALUE = 180  # the strip's brightness: Tosen Jordan's teal is 200 (live 2026-11-22); orange/pink/blue 220+

CARD_SLOTS = 6
BAR_TOP0, SLOT_PITCH, BAR_SLACK = 234, 97, 4  # first bar's inner top row; distance between portraits
BAR_X = (859, 924)  # inside of the gauge, left to right (exclusive end)
BAR_DIVIDERS = (871, 884, 897, 910)  # each divider is two pixels wide, starting here
DIVIDER_CONTRAST = 25  # a divider is at least this much darker (HSV value) than the segments beside it
BAR_INSIDE = 0.9  # share of the gauge's inside that must be slate (empty) or saturated (filled)
HINT_SLOT_Y0, HINT_SLOT_H = 120, 70  # a card's '!' sits 128-160 px below its slot top, depending on scroll

# Hue ranges (OpenCV 0-179) of the bar fill, and the fill each colour allows (percent, with a few points of slack
# for the pixel measurement). A maxed bond has no gauge: a gold "MAX" plate replaces it (fact C3, golden-b), so a
# full orange gauge is still orange.
BOND_HUES: dict[Bond, tuple[int, int]] = {"blue": (88, 115), "green": (30, 55), "orange": (5, 25)}
BOND_FILL: dict[Bond, tuple[int, int]] = {"blue": (0, 62), "green": (57, 82), "orange": (77, 100)}
BADGE_HUE = (6, 160)  # a card's red/pink '!' badge (hue <= 6 or >= 160) can overlap the gauge above it: not fill
# The badge bounces (its hint_card match 16-37 px below the slot's search top on dev); at the top of the bounce it hides
# the right end of the gauge above (golden round 4, d02d8c: last segment and divider). Such a gauge is read on the part
# in view, left of the badge: a gauge column with BADGE_MIN_PX badge pixels (dev: hue 165-172, value 255) is covered,
# and BADGE_RIM px left of the first one are its anti-aliased rim. The part in view must show MIN_DIVIDERS_SEEN dividers
# and the fill must end FILL_CLEAR px short of the badge (it could run on under it), or the card is Unsure. One pixel
# is enough: with the badge's top edge just inside the gauge, its rim (neither pink nor slate) read as fill and took
# an orange 94 % to 100 % in the dev badge grid when two were asked for. On dev no gauge shows a badge-coloured pixel
# except the two covered ones (85b586, d02d8c); the fills are hue 17-19, 40-42, 99-103.
BADGE_MIN_PX, BADGE_RIM, MIN_DIVIDERS_SEEN, FILL_CLEAR = 1, 3, 2, 3
# A slot where no gauge reads is skipped (no card, a Grand Concert guest) only when nothing says a gauge is there:
# badge pixels (hue >= 160) over BADGE_COVER_PX of its gauge rows, or any three segments of a gauge in view (inside and
# both dividers; on dev only d02d8c's covered gauge shows that among 2,686 empty slots, two segments 243) -> Unsure.
BADGE_COVER_PX, EVIDENCE_SEGMENTS = 40, 3
BAR_EDGES = (BAR_X[0], *BAR_DIVIDERS, BAR_X[1])  # segment i spans BAR_EDGES[i] (+2 after a divider) .. BAR_EDGES[i+1]
COLUMN_X = (840, 960)  # the card column: only this strip is converted to HSV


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


def read_selected(frame: Frame, ocr: Ocr, fonts: NumberFonts | None = None) -> tuple[str, int]:
    """(facility, level) from the banner, e.g. ("wit", 2) for "Wit Lvl 2": glyphs, OCR when they refuse."""
    try:
        return banner_glyphs(to_reference(frame.image), fonts or number_fonts())
    except Unsure:
        return _selected(*ocr.read_scored(frame.image, BANNER_BOX))


def banner_words(img: np.ndarray, ink: int) -> tuple[np.ndarray, list[list[Box]]]:
    """`light_text` of the banner text (BANNER_TEXT plus a margin) and its ink blobs grouped into words, left to right
    ("Speed", "Lvl", "1"), in that image's pixels. Unsure when a glyph is cut by the box (the banner not in place)."""
    lt, box = light_region(img, BANNER_TEXT, "selected")
    try:
        parts = ink_parts(lt, box, ink)
    except ValueError as e:
        raise Unsure("selected", f"banner: {e}") from e
    words: list[list[Box]] = []
    for p in parts:
        if words and p[0] - max(q[0] + q[2] for q in words[-1]) <= BANNER_WORD_GAP:
            words[-1].append(p)
        else:
            words.append([p])
    return lt, words


def banner_glyphs(img: np.ndarray, fonts: NumberFonts) -> tuple[str, int]:
    """(facility, level) from the banner by glyphs: "<word> Lvl <n>", the word one `banner_word` glyph, the level one
    `banner_level` glyph, each passing the font's accept, margin and pixel checks. Unsure otherwise."""
    lt, words = banner_words(img, fonts.word.ink)
    shape = [len(w) for w in words]
    if len(words) != 3 or shape[1:] != [3, 1]:
        raise Unsure("selected", f"banner blobs grouped {shape}, not '<word> Lvl <n>'")
    word, _ = char_at(lt, fonts.word, union_box(words[0]), "selected", "banner word")
    level, _ = char_at(lt, fonts.level, words[2][0], "selected", "banner level")
    if word.char not in FACILITIES or level.char not in "12345":
        raise Unsure("selected", f"banner glyphs {word.char!r} {level.char!r}")
    return word.char, int(level.char)


def failure_glyph_box(percent_box: Box) -> Box:
    """The glyphs' "N%" box in the bubble whose OCR box (`_percent_box`) is `percent_box`."""
    ox, oy, _, _ = PERCENT_IN_BUBBLE
    gx, gy, gw, gh = FAILURE_IN_BUBBLE
    return percent_box[0] - ox + gx, percent_box[1] - oy + gy, gw, gh


def failure_glyphs(img: np.ndarray, percent_box: Box, font: Font) -> int:
    """The failure percent by glyphs ("0%" .. "99%"); Unsure unless every char reads clearly."""
    r = read_solid_number(img, font, failure_glyph_box(percent_box), "failure")
    m = re.fullmatch(r"([1-9]?\d)%", r.text)
    if not m:
        raise Unsure("failure", f"glyphs read {r.text!r}, not a percent")
    return int(m.group(1))


def _selected(text: str, score: float) -> tuple[str, int]:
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
    # the header strip takes the trainee's own colour: orange (hue ~5) for most, pink (~159) Mihono Bourbon, rose
    # (~168) Haru Urara, blue (~117) Meisho Doto (live 2026-11-16/17), teal (~88, darker) Tosen Jordan (2026-11-22).
    # Any one strong colour filling the strip counts
    # (hue within LABEL_HUE_SPREAD of its most common value, wrapping at 180); a strip still sliding in shows the
    # varied background there, and the teal Skill Pts label below must be in place too.
    strong = (strip[..., 1] > 110) & (strip[..., 2] > LABEL_MIN_VALUE)
    if not strong.any():
        return False
    mode = int(np.bincount(hue[strong].astype(np.int64).ravel(), minlength=180).argmax())
    dist = np.abs(hue.astype(np.int16) - mode)
    orange = strong & (np.minimum(dist, 180 - dist) <= LABEL_HUE_SPREAD)
    x, y, w, h = SKILL_LABEL
    label = cv2.cvtColor(img[y : y + h, x : x + w], cv2.COLOR_BGR2HSV)
    teal = (label[..., 0] >= 85) & (label[..., 0] <= 100) & (label[..., 1] > 150)
    return float(orange.mean()) >= LABEL_MIN_ORANGE and float(teal.mean()) >= LABEL_MIN_TEAL


def _bubble_masks(img: np.ndarray) -> list[np.ndarray]:
    """Per bubble hue, the bubble-coloured pixels of the strip over all five buttons (x from BUBBLE_X0)."""
    y0, h = BUBBLE_SEARCH_Y
    hsv = cv2.cvtColor(img[y0 : y0 + h, BUBBLE_X0:BUBBLE_X1], cv2.COLOR_BGR2HSV)
    sat = (hsv[..., 1] > BUBBLE_MIN_S) & (hsv[..., 2] > BUBBLE_MIN_V)
    return [((hsv[..., 0] >= lo) & (hsv[..., 0] <= hi) & sat).astype(np.uint8) for lo, hi in BUBBLE_HUES]


def _percent_box(img: np.ndarray, facility: str, masks: list[np.ndarray] | None = None) -> Box:
    """Where "N%" is, inside the settled failure bubble over `facility`'s button; Unsure if no settled bubble.
    `masks`: `_bubble_masks(img)`, when the caller looks over several buttons."""
    cx = FACILITY_CX[facility]
    y0, _ = BUBBLE_SEARCH_Y
    seen = ""
    for full in masks if masks is not None else _bubble_masks(img):
        mask = full[:, cx - BUBBLE_HALF_W - BUBBLE_X0 : cx + BUBBLE_HALF_W - BUBBLE_X0]
        n, _, stats, _ = cv2.connectedComponentsWithStats(mask)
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


def _glyph_gain(
    img: np.ndarray, lib: TemplateLibrary, font: Font, search: Box, field: str, centre: int | None = None
) -> GlyphRead | Unsure | None:
    """The "+N" in `search` by digit glyphs; None when there is no '+' (gain 0). An Unsure (returned, raised only if
    the field is needed) when the glyphs aren't sure, or when `centre` is given and the number isn't centred there."""
    plus = lib.find(img, "gain_plus", search=search)
    if plus is None:
        return None
    try:
        r = read_plus_number(img, font, (plus.box[0], plus.box[1]), field, ambiguous_ok=True)
        mid = (r.left + r.right) / 2  # a boosted gain's chevron is part of the centred number
        if centre is not None and abs(mid - centre) > GAIN_CENTRE_TOL:
            raise Unsure(field, f"{r.text} centred at {mid:.0f}, not at the column's {centre}")
        _gain_range(r.value, field)
    except Unsure as e:
        return e
    return r


def _cut(img: np.ndarray, box: Box) -> np.ndarray:
    x, y, w, h = box
    return img[y : y + h, x : x + w]


def _ocr_box(r: GlyphRead) -> Box:
    """The OCR cross-check box: the glyphs' span, padded."""
    x, y = r.plus
    return x - GAIN_OCR_PAD, y - 6, r.right - x + 2 * GAIN_OCR_PAD, 32


def _gains_line(img: np.ndarray, reads: list[GlyphRead]) -> np.ndarray:
    """The OCR cross-check line: each glyph-read gain's crop, in order, white between them."""
    parts: list[np.ndarray] = []
    for r in reads:
        x, y, w, h = _ocr_box(r)
        if parts:
            parts.append(np.full((h, GAIN_LINE_GAP, 3), 255, np.uint8))
        parts.append(img[y : y + h, x : x + w])
    return np.hstack(parts)


def _line_values(text: str, score: float, n: int) -> list[int] | None:
    """The n gains OCR read in the line, or None when the line isn't clean (low score, not n "+N" in a row)."""
    t = text.replace(" ", "")
    if score < GAIN_MIN_SCORE or not re.fullmatch(r"(\+\d{1,3})+", t):
        return None
    values = [int(v) for v in re.findall(r"\+(\d{1,3})", t)]
    return values if len(values) == n else None


def confident(r: GlyphRead) -> bool:
    """A glyph read clear enough to need no OCR cross-check (CONFIDENT_SCORE, CONFIDENT_LEAD)."""
    return r.score >= CONFIDENT_SCORE and r.margin >= CONFIDENT_LEAD and not r.ambiguous


def _cross_check(r: GlyphRead, ocr_value: int | None, field: str) -> int:
    """The glyph value unless a clean OCR read says another number (module docstring). An ambiguous glyph read (a digit
    under the font's margin over its runner-up) counts only when a clean OCR read says the same number (live
    2026-11-22, Maruzensky turn 77: "+18" under a song bubble, its 8 at 0.90 against a 3 at 0.80)."""
    if ocr_value is not None and ocr_value != r.value:
        raise Unsure(field, f"glyphs read {r.text}, OCR read +{ocr_value}")
    if r.ambiguous and ocr_value is None:
        raise Unsure(field, f"glyphs read {r.text} with a digit under the margin, and OCR gave no clean read")
    return r.value


def _gain_range(v: int, field: str) -> int:
    if not 1 <= v <= 100:
        raise Unsure(field, f"gain {v} outside 1..100")
    return v


def _gauge(hsv: np.ndarray, top: int, x0: int, x1: int) -> tuple[np.ndarray, np.ndarray]:
    """The gauge's inside rows (top+1 .. top+8) over reference columns x0..x1 of the card column's HSV, as int
    (hue, saturation, value) planes stacked, and the 'filled' mask over them (saturated, bright, not badge-coloured)."""
    c0 = COLUMN_X[0]
    inner = hsv[top + 1 : top + 9, x0 - c0 : x1 - c0].astype(int)
    h, s, v = inner[..., 0], inner[..., 1], inner[..., 2]
    badge = ((h <= BADGE_HUE[0]) | (h >= BADGE_HUE[1])) & (s > 90)
    return inner, (s > 90) & (v > 120) & ~badge


def _divider_contrast(hsv: np.ndarray, top: int, d: int) -> float:
    """How much darker the divider starting at column d is than the segments either side of it (HSV value)."""
    vv = hsv[top + 2 : top + 8, :, 2].astype(int)
    c = d - COLUMN_X[0]
    div = float(np.median(vv[:, c : c + 2].min(axis=1)))
    return min(float(np.median(vv[:, c - 3])), float(np.median(vv[:, c + 4]))) - div


def _in_view(hsv: np.ndarray, top: int) -> int:
    """Where the gauge's inside stops being in view (exclusive x): BAR_X[1], or the first column a hint badge covers,
    less the badge's rim."""
    inner, _ = _gauge(hsv, top, *BAR_X)
    h, s, v = inner[..., 0], inner[..., 1], inner[..., 2]
    badge = ((h <= BADGE_HUE[0]) | (h >= BADGE_HUE[1])) & (s > 90) & (v > 150)
    cols = np.flatnonzero(badge.sum(axis=0) >= BADGE_MIN_PX)
    return BAR_X[1] if cols.size == 0 else BAR_X[0] + int(cols[0]) - BADGE_RIM


def _bar(hsv: np.ndarray, top: int) -> tuple[int, int] | None:
    """(fill percent, fill hue) of a bond bar whose inside starts at row `top`, or None if no bar is there. A gauge
    whose right end a hint badge covers is read on the part in view; Unsure when too little of it shows or the fill
    reaches the badge (it could run on under it). `hsv`: the card column (COLUMN_X) in HSV."""
    x0, x1 = BAR_X
    end = _in_view(hsv, top)
    seen = [d for d in BAR_DIVIDERS if d + 4 < end]
    if end < x1 and len(seen) < MIN_DIVIDERS_SEEN:
        return None
    inner, filled = _gauge(hsv, top, x0, end)
    s, v = inner[..., 1], inner[..., 2]
    slate = (s < 50) & (v > 60) & (v < 140)
    if float((slate | filled).mean()) < BAR_INSIDE:
        return None
    if any(_divider_contrast(hsv, top, d) < DIVIDER_CONTRAST for d in seen):
        return None
    hue = int(np.median(inner[..., 0][filled])) if filled.any() else -1
    mid = filled[3:5].any(axis=0)  # middle rows: filled columns, read left to right
    if not mid.any():
        return 0, hue
    last = int(np.flatnonzero(mid)[-1])
    if end < x1 and last >= end - x0 - FILL_CLEAR:
        raise Unsure("bond", f"the fill runs under a hint badge (in view up to x {end})")
    return min(100, round((last + 1) / (x1 - x0) * 100)), hue


def _gauge_hidden(hsv: np.ndarray, base: int) -> str | None:
    """Why a slot with no readable gauge may still have one (a reason), or None: a hint badge over its gauge rows, or
    three segments of a gauge in view at any top within the slack."""
    for top in range(base - BAR_SLACK, base + BAR_SLACK + 1):
        inner, _ = _gauge(hsv, top, *BAR_X)
        h, s, v = inner[..., 0], inner[..., 1], inner[..., 2]
        if int(((h >= BADGE_HUE[1]) & (s > 90) & (v > 150)).sum()) >= BADGE_COVER_PX:
            return f"a hint badge over the gauge rows at y {top}"
        for i in range(len(BAR_EDGES) - EVIDENCE_SEGMENTS):
            a, b = BAR_EDGES[i] + (2 if i else 0), BAR_EDGES[i + EVIDENCE_SEGMENTS]
            part, filled = _gauge(hsv, top, a, b)
            slate = (part[..., 1] < 50) & (part[..., 2] > 60) & (part[..., 2] < 140)
            dividers = BAR_DIVIDERS[i : i + EVIDENCE_SEGMENTS - 1]
            if float((slate | filled).mean()) >= BAR_INSIDE and all(
                _divider_contrast(hsv, top, d) >= DIVIDER_CONTRAST for d in dividers
            ):
                return f"segments {i + 1}-{i + EVIDENCE_SEGMENTS} of a gauge in view at y {top}"
    return None


def read_bonds(frame: Frame, lib: TemplateLibrary) -> tuple[tuple[Bond, ...], tuple[int, ...]]:
    """Colour and fill percent of each support card's bond, top to bottom (portraits without a bond skipped). A maxed
    bond has a gold MAX plate (template bond_max) where the gauge would be: "max", 100 %. A gauge partly covered (a
    hint badge, anything else) is read on the part in view or the read is Unsure: a card is never dropped for it."""
    img = to_reference(frame.image)
    hsv = cv2.cvtColor(img[:, COLUMN_X[0] : COLUMN_X[1]], cv2.COLOR_BGR2HSV)
    sx, sy, sw, sh = lib.meta["bond_max"]["search"]
    bonds: list[Bond] = []
    fills: list[int] = []
    for k in range(CARD_SLOTS):
        base = BAR_TOP0 + SLOT_PITCH * k
        if lib.find(img, "bond_max", search=(sx, sy + SLOT_PITCH * k, sw, sh)) is not None:
            bonds.append("max")
            fills.append(100)
            continue
        for top in sorted(range(base - BAR_SLACK, base + BAR_SLACK + 1), key=lambda t: abs(t - base)):
            bar = _bar(hsv, top)
            if bar is not None:
                fill, hue = bar
                bonds.append(bond_colour(hue, fill))
                fills.append(fill)
                break
        else:
            why = _gauge_hidden(hsv, base)
            if why is not None:
                raise Unsure("bond", f"card {k + 1}: no gauge reads, but {why}")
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


def read_facility(
    frame: Frame,
    ocr: Ocr,
    lib: TemplateLibrary,
    expect: str | None = None,
    fonts: GainFonts | None = None,
    numbers: NumberFonts | None = None,
) -> FacilityRead:
    """Everything shown for the selected facility. `expect`: the facility the caller just selected."""
    img = to_reference(frame.image)
    fonts = fonts or gain_fonts()
    numbers = numbers or number_fonts()
    settled = _panel_settled(img)
    bubbles: dict[str, Box | Unsure] = {}
    masks = _bubble_masks(img)
    for f in FACILITIES:
        try:
            bubbles[f] = _percent_box(img, f, masks)
        except Unsure as e:
            bubbles[f] = e
    # Glyph reads first (no OCR), only when the gains can matter; then one OCR batch for everything.
    sy, sh = GAIN_SEARCH_Y
    px, pw = PERF_SEARCH_X
    reads: dict[str, GlyphRead | Unsure | None] = {}
    if settled and any(not isinstance(b, Unsure) for b in bubbles.values()):
        for k, x in GAIN_X.items():
            reads[k] = _glyph_gain(img, lib, fonts.stat, (x - 4, sy, 68, sh), k, x + GAIN_CENTRE_DX)
        for p, y in PERF_Y.items():
            reads[f"perf_{p}"] = _glyph_gain(img, lib, fonts.perf, (px, y - 8, pw, 44), f"perf_{p}")
    # Banner and failure percent by glyphs; OCR reads what they refuse (the failure only of the selected facility
    # once the banner is known, of every settled bubble otherwise).
    lines: dict[str, np.ndarray] = {}
    try:
        selected: tuple[str, int] | None = banner_glyphs(img, numbers)
    except Unsure:
        selected = None
        lines["banner"] = _cut(img, BANNER_BOX)
    failures: dict[str, int] = {}
    if reads:
        for f, b in bubbles.items():
            if isinstance(b, Unsure) or (selected is not None and f != selected[0]):
                continue
            try:
                failures[f] = failure_glyphs(img, b, numbers.failure)
            except Unsure:
                lines[f"failure_{f}"] = _cut(img, b)
    checked = {k: r for k, r in reads.items() if isinstance(r, GlyphRead) and not confident(r)}
    if checked:
        lines["gains"] = _gains_line(img, list(checked.values()))
    ocr_reads = dict(zip(lines, ocr.read_lines_scored(list(lines.values())), strict=True)) if lines else {}
    line = _line_values(*ocr_reads["gains"], len(checked)) if checked else None
    ocr_gains = dict(zip(checked, line, strict=True)) if line is not None else {}

    facility, level = selected if selected is not None else _selected(*ocr_reads["banner"])
    if expect is not None and facility != expect:
        raise Unsure("selected", f"banner says {facility}, expected {expect}")
    if not settled:
        raise Unsure("gains", "the stat panel is not in place (still sliding in)")
    bubble = bubbles[facility]
    if isinstance(bubble, Unsure):
        raise bubble
    failure = (
        failures[facility]
        if facility in failures
        else number_from(*ocr_reads[f"failure_{facility}"], 0, 99, "failure").value
    )

    def value(key: str) -> int:
        r = reads[key]
        if isinstance(r, Unsure):
            raise r
        return 0 if r is None else _cross_check(r, ocr_gains.get(key), key)

    gains = {k: value(k) for k in GAIN_X}
    if not any(gains.values()):
        raise Unsure("gains", "no gain shown at all (every training raises something)")
    perf = {p: value(f"perf_{p}") for p in PERF_Y}
    bonds, fills = read_bonds(frame, lib)
    hints = _hints(img, lib)
    # The selected button's '!' can sit under the failure bubble (golden-b 85b586, 42c94d), so only a visible badge
    # with no card hint found is a disagreement (a card '!' was missed).
    if hints == 0 and facility in hinted_facilities(frame, lib):
        raise Unsure("hints", f"the {facility} button shows a hint badge but no card hint was found")
    return FacilityRead(
        facility=facility,
        level=level,
        gains=gains,
        failure=failure,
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
