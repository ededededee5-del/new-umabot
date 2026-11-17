"""The skill list ("Learn") and its "Learn the above skills?" confirm (E6, M4.3). Raises Unsure; never guesses.

Adapted from the owner's old UmaBot (uma_ref/own/umabot @ 68f5fb9, uma_bot/game/reader.py `read_skills`,
`plus_buttons`, `list_sig`, `grade_by_cost`; the owner's own code). The old reader found each row by its green '+'
(HSV), read the cost left of it and the name above it with Tesseract, and settled ○ / ◎ by the price. This one uses
templates and the RapidOCR wrapper, and checks every row against the Global skill catalogue (umabot/data/skills.py):

- a row to buy is found by its bright '+' (`skill_plus`: a dimmed '+', a row the points can't pay for, is left out by
  the template's `min_mean`); a ticked or learned row by its pink "Obtained" tag (`skill_obtained`), ticked when the
  '-' beside it is lit (mean grey 222-224 on the dev frames, <= 152 otherwise). Rows are 156 px apart; a row whose name
  line is cut by the list's edges is skipped;
- the name must be one Global skill (or the ○ / × versions of one: the OCR drops the marks), and a buy row's cost must
  be a price that skill's row can show: its base cost less the hint level's discount read on its tag (10/20/30/35/40%,
  with or without Fast Learner's 10% more, rounded either way), plus, for a gold or ◎ whose lower version isn't owned,
  that version's own price (half to full base: dev frame golden-e a7059865c350, Lie in Wait 306 = 126 + Be Still 180).
  A row that fits no skill, or more than one version, is skipped with the reason (`skipped`), never bought;
- the skill points are read on the bar above the list; Confirm is lit (mean grey 180-185, dim 113) when a row is ticked;
  the scrollbar's thumb (grey 124 on a 211 track, x 838-842, y 404-866) says whether the list is at its top or bottom.

The confirm lists the ticked skills' names on fixed slots 153 px apart (up to five without scrolling); they are returned
as read, for the flow to compare with what it ticked.
"""

from __future__ import annotations

import math
import re

import cv2
import numpy as np

from umabot.core.state import SkillConfirmRead, SkillListRead, SkillRow, SkillRowState
from umabot.data.skills import Catalogue, SkillInfo, load_catalogue, norm
from umabot.device.port import Frame
from umabot.perception.match.templates import TemplateLibrary, to_reference
from umabot.perception.ocr.rapid import Box, Ocr, number_from, parse_number
from umabot.perception.readers.base import Unsure

PLUS = "skill_plus"  # a row's bright '+'
OBTAINED = "skill_obtained"  # a learned or ticked row's "Obtained" tag
DRAWN = "skill_reset"  # "Reset" under the list: the list is drawn
LEARN_BUTTON = "learn_button"  # the confirm's Learn button (box y 983 when settled)
POINTS: Box = (690, 336, 140, 38)  # "Skill Points  664" over the list
LIST_TOP, LIST_BOTTOM = 400, 866  # a row's name line must lie within these (reference y)
NAME_FROM_PLUS, NAME_FROM_TAG = -42, -54  # the name line's top from the '+' box's top / the Obtained tag's top
NAME_X, NAME_W, NAME_H = 360, 300, 30
COST_X, COST_W, COST_H = 712, 64, 34  # the cost, from the '+' box's top
HINT_X, HINT_W, HINT_H = 692, 105, 19  # "Hint Lvl N", from the name line's top
MINUS_X, MINUS_W, MINUS_DY, MINUS_H = 678, 22, -2, 24  # the '-' beside an Obtained tag
MINUS_LIT = 190  # mean grey of a lit '-' (a ticked row): 222-224; learned rows <= 152
CONFIRM_BOX: Box = (508, 898, 92, 30)  # the list's Confirm label
CONFIRM_LIT = 150  # its mean grey: dim 113, lit 180-185
SCROLL_X0, SCROLL_X1, TRACK_TOP, TRACK_BOTTOM = 838, 842, 404, 866
THUMB_GREY, TRACK_GREY = 170, 235  # the thumb is darker than this; the track (211) too, the background (255) not
SCROLL_SLACK = 2  # px: the thumb this close to an end is at it (golden-e a7059865c350, the bottom: thumb ends at 855)
THUMB_END_AT_BOTTOM = 853
MIN_SCORE = 0.85  # OCR score for a name
MAX_SP = 9999
HINT_OFF = {0: 0.0, 1: 0.10, 2: 0.20, 3: 0.30, 4: 0.35, 5: 0.40}  # 03_rating_and_rank.md §3
FAST_LEARNER = 0.10  # Fast Learner: 10% more off, 50% at most
# The confirm (relative to its Learn button's box): name slots 153 px apart
CONFIRM_Y = 983
CONFIRM_SLACK = 3
CONFIRM_SLOTS = 5
SLOT_X, SLOT_W, SLOT_H, SLOT_DY, SLOT_STEP = 378, 440, 30, -867, 153

_HINT = re.compile(r"(\d)")


class _Skip(Exception):
    """A row that can't be used (cut, unknown, ambiguous): skipped with the reason, never bought."""


def _discounts(hint: int | None) -> list[float]:
    levels = HINT_OFF.values() if hint is None else (HINT_OFF[hint],)
    return sorted({min(0.5, d + fl) for d in levels for fl in (0.0, FAST_LEARNER)})


def _prices(base: int, hint: int | None) -> set[int]:
    out: set[int] = set()
    for d in _discounts(hint):
        v = base * (1 - d)
        out |= {math.floor(v + 1e-9), math.ceil(v - 1e-9)}
    return out


def cost_fits(info: SkillInfo, cost: int, hint: int | None, cat: Catalogue) -> bool:
    """Can `info`'s row show `cost`? Its own price at the hint read, plus a lower version's price (half to full base)
    when the lower version comes along (a gold whose white, a ◎ whose ○, isn't owned)."""
    assert info.base_cost is not None
    own = _prices(info.base_cost, hint)
    if cost in own:
        return True
    for low in cat.lower(info):
        assert low.base_cost is not None
        lo, hi = math.floor(low.base_cost * 0.5), low.base_cost
        if any(lo <= cost - p <= hi for p in own):
            return True
    return False


def resolve(read: str, cost: int | None, hint: int | None, cat: Catalogue) -> str:
    """The one catalogue name this row is; `_Skip` when none or several fit."""
    names = cat.names_like(read)
    if not names:
        raise _Skip(f"{read!r} is no known skill")
    if cost is None:  # a learned or ticked row: never the × version (golden-b 9e2e3857a83e, Corner Recovery ○ ticked)
        positive = [n for n in names if (i := cat.buyable(n)) is not None and not i.negative]
        if len(positive) != 1:
            raise _Skip(f"{read!r} may be {', '.join(names)}")
        return positive[0]
    fits = [n for n in names if (i := cat.buyable(n)) is not None and cost_fits(i, cost, hint, cat)]
    if len(fits) != 1:
        why = "no version of it" if not fits else ", ".join(fits)
        raise _Skip(f"{read!r} at {cost} (hint {hint}): {why} fits that price")
    return fits[0]


def _mean(img: np.ndarray, box: Box) -> float:
    x, y, w, h = box
    return float(cv2.cvtColor(img[y : y + h, x : x + w], cv2.COLOR_BGR2GRAY).mean())


def scroll_ends(img: np.ndarray) -> tuple[bool, bool]:
    """(at the top, at the bottom) from the scrollbar's thumb. No thumb on a bare track: Unsure."""
    gray = cv2.cvtColor(img[TRACK_TOP : TRACK_BOTTOM + 1, SCROLL_X0:SCROLL_X1], cv2.COLOR_BGR2GRAY).mean(axis=1)
    thumb = np.flatnonzero(gray < THUMB_GREY)
    if thumb.size == 0:
        if (gray < TRACK_GREY).any():
            raise Unsure("skill_list", "the scrollbar shows no thumb")
        return True, True  # no scrollbar: the whole list is in view
    runs = np.split(thumb, np.flatnonzero(np.diff(thumb) > 1) + 1)
    run = max(runs, key=len)
    top, end = TRACK_TOP + int(run[0]), TRACK_TOP + int(run[-1])
    return top <= TRACK_TOP + SCROLL_SLACK, end >= THUMB_END_AT_BOTTOM


def _hint(text: str, score: float) -> int | None:
    if not text.strip():
        return 0
    m = _HINT.search(text)
    if score < MIN_SCORE or "lvl" not in text.lower().replace(" ", "") or m is None or int(m.group(1)) not in HINT_OFF:
        return None
    return int(m.group(1))


# A lone "0" (live 2026-11-15: OCR reads it at 0.50 every time): the orange ink in the points box is one blob, the size
# of a digit, with one hole in its middle taking a good share of it. No other digit has that (6, 9, 4 have a smaller
# hole off centre; 8 has two).
ZERO_INK_S, ZERO_INK_V = 120, 150  # HSV: the orange digits (the bar behind them is grey: low saturation)
ZERO_MIN_AREA = 20  # px: smaller ink blobs are specks
ZERO_H = (18, 34)  # px: a digit's height on the bar
ZERO_ASPECT = (0.5, 0.95)  # its width over its height
ZERO_HOLE_SHARE = 0.2  # the hole's area over the blob's box, at least
ZERO_HOLE_OFF = 0.2  # the hole's centre within this share of the box's size from the box's centre


ONE_ASPECT = (0.2, 0.45)  # a lone "1": one thin blob of a digit's height, no hole (live 2026-11-16: 7 x 19 px)


def lone_one(img: np.ndarray, box: Box) -> bool:
    """One thin orange blob of a digit's height and nothing else in the points box: a lone "1" (OCR read it 'TL' at
    0.45, live 2026-11-16). Counted only when the caller expects exactly 1 (`_points`)."""
    x, y, w, h = box
    hsv = cv2.cvtColor(img[y : y + h, x : x + w], cv2.COLOR_BGR2HSV)
    ink = ((hsv[..., 1] >= ZERO_INK_S) & (hsv[..., 2] >= ZERO_INK_V)).astype(np.uint8)
    n, _labels, stats, _ = cv2.connectedComponentsWithStats(ink)
    blobs = [i for i in range(1, n) if stats[i, cv2.CC_STAT_AREA] >= ZERO_MIN_AREA]
    if len(blobs) != 1:
        return False
    _bx, _by, bw, bh, _ = (int(v) for v in stats[blobs[0]])
    return ZERO_H[0] <= bh <= ZERO_H[1] and ONE_ASPECT[0] <= bw / bh <= ONE_ASPECT[1]


def lone_zero(img: np.ndarray, box: Box) -> bool:
    x, y, w, h = box
    hsv = cv2.cvtColor(img[y : y + h, x : x + w], cv2.COLOR_BGR2HSV)
    ink = ((hsv[..., 1] >= ZERO_INK_S) & (hsv[..., 2] >= ZERO_INK_V)).astype(np.uint8)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(ink)
    blobs = [i for i in range(1, n) if stats[i, cv2.CC_STAT_AREA] >= ZERO_MIN_AREA]
    if len(blobs) != 1:
        return False
    bx, by, bw, bh, _ = (int(v) for v in stats[blobs[0]])
    if not (ZERO_H[0] <= bh <= ZERO_H[1] and ZERO_ASPECT[0] <= bw / bh <= ZERO_ASPECT[1]):
        return False
    blob = (labels[by : by + bh, bx : bx + bw] == blobs[0]).astype(np.uint8)
    contours, hierarchy = cv2.findContours(blob, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    holes = [c for c, hh in zip(contours, hierarchy[0], strict=True) if hh[3] >= 0]
    if len(holes) != 1:
        return False
    hx, hy, hw, hh_ = cv2.boundingRect(holes[0])
    if hw * hh_ < ZERO_HOLE_SHARE * bw * bh:
        return False
    return abs(hx + hw / 2 - bw / 2) <= ZERO_HOLE_OFF * bw and abs(hy + hh_ / 2 - bh / 2) <= ZERO_HOLE_OFF * bh


def _points(img: np.ndarray, text: str, score: float, expect: int | None) -> int:
    try:
        return number_from(text, score, 0, MAX_SP, "skill points").value
    except Unsure:
        value = parse_number(text, 0, MAX_SP)
        if expect is not None and value == expect:
            return expect
        if value == 0 and lone_zero(img, POINTS):
            return 0
        if expect == 1 and lone_one(img, POINTS):
            return 1
        raise


def read_skill_list(
    frame: Frame,
    ocr: Ocr,
    lib: TemplateLibrary,
    cat: Catalogue | None = None,
    expect_points: int | None = None,
) -> SkillListRead:
    """`expect_points`: what the caller's last tick should have left. A points read below the OCR score floor counts
    only when it says exactly that (live 2026-11-15: a lone orange "0" reads at 0.50); otherwise Unsure as ever."""
    img = to_reference(frame.image)
    known = load_catalogue() if cat is None else cat
    if lib.find(img, DRAWN) is None:
        raise Unsure("skill_list", f"the list is not drawn (no {DRAWN})")
    top, bottom = scroll_ends(img)
    pluses = sorted(lib.find_all(img, PLUS), key=lambda m: m.box[1])
    tags = sorted(lib.find_all(img, OBTAINED), key=lambda m: m.box[1])
    # (name line top, state, '+' index, '+' top) for every row; the name boxes, costs and hint tags read in one batch
    rows: list[tuple[int, SkillRowState, int | None, int | None]] = []
    rows += [(m.box[1] + NAME_FROM_PLUS, "buy", i, m.box[1]) for i, m in enumerate(pluses, start=1)]
    for m in tags:
        y = m.box[1]
        lit = _mean(img, (MINUS_X, y + MINUS_DY, MINUS_W, MINUS_H)) >= MINUS_LIT
        rows.append((y + NAME_FROM_TAG, "ticked" if lit else "owned", None, None))
    rows.sort(key=lambda r: r[0])
    boxes: list[Box] = [POINTS]
    for ny, state, _, py in rows:
        boxes.append((NAME_X, ny, NAME_W, NAME_H))
        if state == "buy":
            assert py is not None
            boxes += [(COST_X, py, COST_W, COST_H), (HINT_X, ny, HINT_W, HINT_H)]
    reads = iter(ocr.read_texts_scored(img, boxes))
    points = _points(img, *next(reads), expect_points)
    out: list[SkillRow] = []
    skipped: list[str] = []
    for ny, state, plus, _ in rows:
        name_text, name_score = next(reads)
        cost_read = next(reads) if state == "buy" else None
        hint_read = next(reads) if state == "buy" else None
        where = f"row at y {ny}"
        try:
            if ny < LIST_TOP or ny + NAME_H > LIST_BOTTOM:
                raise _Skip("its name is cut by the list's edge")
            if name_score < MIN_SCORE or not norm(name_text):
                raise _Skip(f"name read {name_text!r} with score {name_score:.2f}")
            cost = hint = None
            if cost_read is not None and hint_read is not None:
                try:
                    cost = number_from(*cost_read, 1, 999, "cost").value
                except Unsure as e:
                    raise _Skip(f"{name_text!r}: {e}") from None
                hint = _hint(*hint_read)
            name = resolve(name_text, cost, hint, known)
        except _Skip as e:
            skipped.append(f"{where} ({state}): {e}")
            continue
        out.append(SkillRow(name=name, read=name_text.strip(), state=state, y=ny, cost=cost, hint=hint, plus=plus))
    return SkillListRead(
        points=points,
        rows=tuple(out),
        top=top,
        bottom=bottom,
        confirm_lit=_mean(img, CONFIRM_BOX) >= CONFIRM_LIT,
        skipped=tuple(skipped),
    )


# OCR look-alikes folded before names are compared (live 2026-11-17: "G00 1st. F∞;" read GOO on the Learn confirm)
_LOOKALIKE = str.maketrans({"o": "0", "i": "1", "l": "1"})


def same_skill(read: str, name: str) -> bool:
    """A name as the confirm shows it is this catalogue name (the ○ / ◎ / × marks aside; O/0 and I/l/1 alike)."""
    a, b = norm(read).translate(_LOOKALIKE), norm(name).translate(_LOOKALIKE)
    return a == b or (bool(a) and _ratio(a, b) >= 0.9)


def _ratio(a: str, b: str) -> float:
    import difflib

    return difflib.SequenceMatcher(None, a, b).ratio()


def read_skill_confirm(frame: Frame, ocr: Ocr, lib: TemplateLibrary) -> SkillConfirmRead:
    img = to_reference(frame.image)
    learn = lib.find(img, LEARN_BUTTON)
    if learn is None or abs(learn.box[1] - CONFIRM_Y) > CONFIRM_SLACK:
        where = "no Learn button" if learn is None else f"the Learn button at y {learn.box[1]}"
        raise Unsure("skill_confirm", f"the confirm is not settled ({where}, want y {CONFIRM_Y})")
    yb = learn.box[1]
    boxes: list[Box] = [(SLOT_X, yb + SLOT_DY + SLOT_STEP * i, SLOT_W, SLOT_H) for i in range(CONFIRM_SLOTS)]
    names: list[str] = []
    for i, (text, score) in enumerate(ocr.read_texts_scored(img, boxes)):
        if not norm(text):
            break  # the list ends
        if score < MIN_SCORE:
            raise Unsure("skill_confirm", f"slot {i + 1}: read {text!r} with score {score:.2f}")
        names.append(text.strip())
    if not names:
        raise Unsure("skill_confirm", "no skill names on the confirm")
    return SkillConfirmRead(names=tuple(names))
