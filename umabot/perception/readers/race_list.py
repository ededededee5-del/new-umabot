"""Read the race list (M4.1 Task 11, R14) into a RaceListRead. Raises Unsure; never guesses.

Boxes are reference pixels (1920x1080), measured on the 50 labelled dev race-list frames. The list shows up to two rows
(129 px apart; a third is cut off), each with a thumbnail, a grade badge, a course line ("Kyoto Turf 2200m (Med) Right /
Outer") and the fans the race pays ("+5,400 fans"). On a goal turn the goal race wears a red "Goal" ribbon and the
other rows are greyed over with "You can only compete in the goal race": those rows can't be picked and are only
counted (`locked_rows`).

What tells things apart (dev frames, none ambiguous):
- an empty slot: its thumbnail has no detail (pixel spread 2, against 14+);
- a locked row: its background grey is (184,166,169) where a live row's is white;
- the selected row: the yellow-green corner brackets round it (262-319 bracket pixels; 0 on the others);
- the goal ribbon: ~2200 red pixels over the thumbnail's top (0 without it);
- the grade: the badge's colour names the family (blue G1, pink G2, green G3, light green DEBUT, orange OP or EX),
  and OCR tells OP from EX and must agree with the colour for every other badge;
- a list that is not settled (fading in or out, an "Enter race?" dialog fading in): the green Race button's saturation
  is 237 on every settled frame and 122-147 on the three fading ones.

The banner title (the selected race's name, stylised art text over the scene) is the one slow read: only RapidOCR's
multi-line detection reads it (3-6 s, 'Kyoto Shimbun Hai' exactly on golden-b 51f5615aca40; single-line reads of it
are wrong on most frames). So it is read only when asked (`read_name=True`), for tests and dev tools; the bot decides
goal races on the Goal ribbon instead (policy/planner/races.py).
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

import cv2
import numpy as np

from umabot.core.state import DISTANCE_MAX, DISTANCE_MIN, FANS_MAX, Grade, RaceListRead, RaceRow, distance_class
from umabot.device.port import Frame
from umabot.perception.match.templates import TemplateLibrary, to_reference
from umabot.perception.ocr.rapid import Box, Ocr
from umabot.perception.readers.base import Unsure

RACE_ROW_STEP = 129  # px between two rows
SLOTS = 2  # rows visible in full
FANS_BOX: Box = (310, 452, 140, 40)  # "33,639 Fans" (the number sits right-aligned before the word)
BANNER_BOX: Box = (500, 205, 360, 100)  # the selected race's title over the scene
# Per row (the first slot; add RACE_ROW_STEP per slot):
COURSE_BOX: Box = (488, 612, 345, 30)
REWARD_BOX: Box = (520, 658, 200, 32)
BADGE_BOX: Box = (444, 614, 46, 24)
THUMB = (285, 620, 150, 75)  # x, y, w, h: the thumbnail
GAP = (716, 655, 15, 45)  # the strip of row background between the fans pill and the aptitude pills
CORNER = (268, 594, 24, 22)  # the selection bracket's top-left corner
RIBBON = (290, 597, 135, 20)  # the red "Goal" ribbon over the thumbnail
BADGE_PIXELS = (447, 619, 6, 15)  # the badge pill's left rim, clear of its letters
RACE_BUTTON = (450, 890, 200, 50)  # the green Race button
SETTLED_SATURATION = 200  # mean HSV saturation of the Race button; 237 settled, 122-147 fading (dev)
EMPTY_SPREAD = 8  # thumbnail pixel std below this: no row in the slot (2 empty, 14+ drawn)
LOCKED_BRIGHTNESS = 225  # row background mean below this: greyed over (173 locked, 252+ live)
GREEN_PIXELS = 150  # bracket pixels for a selected row (180-319 dev; 0 elsewhere)
RED_PIXELS = 1000  # ribbon pixels for the Goal ribbon (2200+ dev; 0 elsewhere)
MIN_SCORE = 0.85  # OCR score for the course and badge lines
MIN_NUMBER_SCORE = 0.9  # ... and for the fan counts
# The fans bar is see-through: a busy outfit behind it (Tosen Jordan's checks, live 2026-11-22) can drown its digits.
# A failed read is tried once more on the brown text alone (hue <= 30, saturation >= 60, value <= 190, measured on the
# text: hue 13, saturation 209, value 121), everything else painted white.
FANS_TEXT_HUE, FANS_TEXT_SAT, FANS_TEXT_VAL = 30, 60, 190

_FANS = re.compile(r"^([\d,]+)\s*fans?$", re.IGNORECASE)
_REWARD = re.compile(r"^\+\s*([\d,]+)\s*fans?$", re.IGNORECASE)
_COURSE = re.compile(r"(turf|dirt)\s*(\d{4})\s*m\s*\((sprint|mile|med|medium|long)\)", re.IGNORECASE)
_BADGE_TOKENS: tuple[tuple[str, Grade], ...] = (
    ("DEBUT", "Debut"),
    ("PRE-OP", "Pre-OP"),  # before OP: "PRE-OP" doesn't start with "OP", but keep the longer token first
    ("G1", "G1"),
    ("G2", "G2"),
    ("G3", "G3"),
    ("OP", "OP"),
    ("EX", "EX"),
)
CLASS_WORDS = {"sprint": "sprint", "mile": "mile", "med": "medium", "medium": "medium", "long": "long"}
# Badge colour families: OpenCV hue ranges (inclusive) of the badge pill's rim, measured on the dev frames: DEBUT 38,
# OP 20, EX 22, G3 66, G1 106, G2 171.
_FAMILIES: tuple[tuple[str, int, int, tuple[Grade, ...]], ...] = (
    ("orange", 12, 28, ("OP", "Pre-OP", "EX")),  # Pre-OP: live 2026-11-22 (Kigiku Sho), the same orange
    ("lime", 30, 48, ("Debut",)),
    ("green", 55, 80, ("G3",)),
    ("blue", 95, 118, ("G1",)),
    ("pink", 160, 178, ("G2",)),
)
BADGE_MIN_SAT = 100


@dataclass(frozen=True)
class _Slot:
    k: int
    present: bool
    locked: bool
    selected: bool
    goal: bool


def _crop(ref: np.ndarray, box: tuple[int, int, int, int], dy: int = 0) -> np.ndarray:
    x, y, w, h = box
    return ref[y + dy : y + dy + h, x : x + w]


def _shift(box: Box, dy: int) -> Box:
    x, y, w, h = box
    return (x, y + dy, w, h)


def _slot(ref: np.ndarray, k: int) -> _Slot:
    dy = k * RACE_ROW_STEP
    if float(_crop(ref, THUMB, dy).std()) < EMPTY_SPREAD:
        return _Slot(k, False, False, False, False)
    gap = _crop(ref, GAP, dy)
    locked = float(gap.mean()) < LOCKED_BRIGHTNESS
    hsv = cv2.cvtColor(_crop(ref, CORNER, dy), cv2.COLOR_BGR2HSV)
    green = (hsv[..., 0] >= 30) & (hsv[..., 0] <= 50) & (hsv[..., 1] >= 120) & (hsv[..., 2] >= 150)
    ribbon = _crop(ref, RIBBON, dy)
    red = (ribbon[..., 2] > 190) & (ribbon[..., 1] < 90) & (ribbon[..., 0] < 90)
    return _Slot(
        k,
        True,
        locked,
        int(green.sum()) >= GREEN_PIXELS and not locked,
        int(red.sum()) >= RED_PIXELS and not locked,
    )


def _number(text: str, pattern: re.Pattern[str], field: str, lo: int, hi: int) -> int:
    m = pattern.match(" ".join(text.split()))
    if m is None:
        raise Unsure(field, f"{text!r} is not what the {field} line says")
    value = int(m.group(1).replace(",", ""))
    if not lo <= value <= hi:
        raise Unsure(field, f"{value} outside {lo}..{hi}")
    return value


def _text_only(crop: np.ndarray) -> np.ndarray:
    """The fans bar's brown text in dark grey on white: what shows through the bar is dropped."""
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
    text = (hsv[..., 0] <= FANS_TEXT_HUE) & (hsv[..., 1] >= FANS_TEXT_SAT) & (hsv[..., 2] <= FANS_TEXT_VAL)
    out = np.full_like(crop, 255)
    out[text] = 40
    return out


def _fans(ref: np.ndarray, ocr: Ocr, text: str, score: float) -> int:
    """The trainee's fans from the plain read, or else from one read of the text alone; Unsure if neither passes."""
    try:
        if score < MIN_NUMBER_SCORE:
            raise Unsure("fans", f"read {text!r} with score {score:.2f}")
        return _number(text, _FANS, "fans", 0, FANS_MAX)
    except Unsure as plain:
        ((again, again_score),) = ocr.read_lines_scored([_text_only(_crop(ref, FANS_BOX))])
        if again_score < MIN_NUMBER_SCORE:
            first = str(plain).removeprefix("fans: ")
            raise Unsure("fans", f"{first}; the text alone {again!r} ({again_score:.2f})") from None
        return _number(again, _FANS, "fans", 0, FANS_MAX)


def _family(ref: np.ndarray, dy: int) -> tuple[str, tuple[Grade, ...]]:
    x, y, w, h = BADGE_PIXELS
    med = np.median(ref[y + dy : y + dy + h, x : x + w].reshape(-1, 3), axis=0).astype(np.uint8)
    hue, sat, _ = cv2.cvtColor(med.reshape(1, 1, 3), cv2.COLOR_BGR2HSV)[0, 0]
    if sat >= BADGE_MIN_SAT:
        for name, lo, hi, grades in _FAMILIES:
            if lo <= hue <= hi:
                return name, grades
    raise Unsure("grade", f"badge colour hue {hue} saturation {sat} is not a grade's")


def _grade(ref: np.ndarray, dy: int, text: str, score: float) -> Grade:
    """The badge colour names the family; OCR picks OP, Pre-OP or EX and may not contradict any other family's
    grade."""
    _, grades = _family(ref, dy)
    token = "".join(text.split()).upper().replace("0P", "OP").replace("GI", "G1")
    read: Grade | None = None
    if score >= MIN_SCORE:
        read = next((g for t, g in _BADGE_TOKENS if token.startswith(t)), None)
    if len(grades) == 1:
        if read is not None and read != grades[0]:
            raise Unsure("grade", f"badge colour says {grades[0]}, OCR read {text!r}")
        return grades[0]
    if read in grades:
        assert read is not None
        return read
    raise Unsure("grade", f"badge {text!r} (score {score:.2f}) is neither of {grades}")


def _course(text: str) -> tuple[str, int, str]:
    m = _COURSE.search(text)
    if m is None:
        raise Unsure("course", f"{text!r} has no <Turf|Dirt> <m>m (<class>)")
    metres = int(m.group(2))
    if not DISTANCE_MIN <= metres <= DISTANCE_MAX:
        raise Unsure("course", f"{metres} m outside {DISTANCE_MIN}..{DISTANCE_MAX}")
    word = CLASS_WORDS[m.group(3).lower()]
    try:
        right = distance_class(metres)
    except ValueError as e:
        raise Unsure("course", str(e)) from e
    if right != word:
        raise Unsure("course", f"{metres} m is {right}, the line says {word}")
    return m.group(1).lower(), metres, word


def read_banner_name(frame: Frame, ocr: Ocr) -> str:
    """The selected race's title from the banner: multi-line OCR, 3-6 s. Dev tools and tests only."""
    text = " ".join(ocr.read_text(frame.image, BANNER_BOX, multiline=True).split())
    if not text:
        raise Unsure("race", "no title text found on the banner")
    return text


def read_race_list(frame: Frame, ocr: Ocr, lib: TemplateLibrary, *, read_name: bool = False) -> RaceListRead:
    img = frame.image
    ref = to_reference(img)
    if lib.find(img, "cancel_button") is not None:
        raise Unsure("race_list", "a dialog is open over the list")
    if lib.find(img, "race_list_race") is None:
        raise Unsure("race_list", "the Race button is not on screen")
    race_btn = cv2.cvtColor(_crop(ref, RACE_BUTTON), cv2.COLOR_BGR2HSV)
    if float(race_btn[..., 1].mean()) < SETTLED_SATURATION:
        raise Unsure("race_list", "the list is fading in or out")
    slots = [_slot(ref, k) for k in range(SLOTS)]
    live = [s for s in slots if s.present and not s.locked]
    if not live:
        raise Unsure("race_list", "no pickable row on the list")
    boxes: list[Box] = [FANS_BOX]
    for s in live:
        dy = s.k * RACE_ROW_STEP
        boxes += [_shift(COURSE_BOX, dy), _shift(REWARD_BOX, dy), _shift(BADGE_BOX, dy)]
    reads = ocr.read_texts_scored(img, boxes)
    (fans_text, fans_score), rest = reads[0], reads[1:]
    fans = _fans(ref, ocr, fans_text, fans_score)
    rows: list[RaceRow] = []
    for i, s in enumerate(live):
        (course_text, course_score), (reward_text, reward_score), (badge_text, badge_score) = rest[3 * i : 3 * i + 3]
        if course_score < MIN_SCORE or reward_score < MIN_NUMBER_SCORE:
            raise Unsure("rows", f"row {i + 1}: course {course_text!r} ({course_score:.2f}), fans {reward_text!r}")
        surface, metres, word = _course(course_text)
        reward = _number(reward_text, _REWARD, "fans", 0, FANS_MAX)
        grade = _grade(ref, s.k * RACE_ROW_STEP, badge_text, badge_score)
        rows.append(
            RaceRow.model_validate(
                {
                    "grade": grade,
                    "surface": surface,
                    "distance_m": metres,
                    "distance": word,
                    "fans_reward": reward,
                    "selected": s.selected,
                    "y": 660 + s.k * RACE_ROW_STEP,
                    "goal": s.goal,
                }
            )
        )
    if sum(r.selected for r in rows) != 1:
        raise Unsure("selected", f"{sum(r.selected for r in rows)} rows look selected, not 1")
    name = read_banner_name(frame, ocr) if read_name else ""
    return RaceListRead(
        fans=fans,
        selected_name=name,
        rows=tuple(rows),
        locked_rows=sum(s.present and s.locked for s in slots),
    )


def rows_label(rows: Sequence[RaceRow]) -> str:
    """The rows as the dataset's `rows` label: `grade:surface:metres:fans`, `*` after the selected row, `|` between."""
    return "|".join(f"{r.grade}:{r.surface}:{r.distance_m}:{r.fans_reward}{'*' if r.selected else ''}" for r in rows)
