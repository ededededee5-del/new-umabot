"""The Grand Concert Lessons screen and its Learn confirm (M4.2, R2). Raises Unsure; never guesses.

Adapted from the owner's old UmaBot (uma_ref/own/umabot @ 68f5fb9, uma_bot/game/reader.py `read_lessons` and
`_learnable_tag`; the owner's own code): three cards 230 px apart, each read for its title, its cost row and the gold
"Learnable!" tag, plus the five point totals at the top. The old reader used Tesseract and took what it read; this one
uses the RapidOCR wrapper and checks every card against master.mdb's lesson table (scenarios/grand_concert/data):

- the cards are placed by `lesson_cost` ("Performance Point Cost"), which matches all three cards on every settled
  dev frame (greyed ones too) at y 368 / 598 / 827 (+-2 while they ease in); anything else is a screen still moving;
- a card's title must match a known lesson's name and its five costs must equal that lesson's costs, so a misread
  digit or a half-drawn card is refused instead of bought;
- "Learnable!" is a template (it shimmers: 0.50-1.00 where it is drawn, <= 0.23 where it is not, 74 dev frames) and
  must agree with the points: a card is learnable exactly when every cost is within the totals. A disagreement (a
  shimmer frame that hid the tag, or a rule this reader doesn't know) is Unsure, and the flow looks again;
- a technique's effect is read line by line (two-stat techniques print two short lines in the first effect box); a
  song's effect comes from master.mdb (every Global song is in the table).

The Learn confirm is read relative to its Learn button: the lesson's title and the "Points Left Over" row, which the
flow compares with the card it picked and the totals minus the cost before it confirms.
"""

from __future__ import annotations

import difflib
import re
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache

import cv2
import numpy as np

from umabot.core.state import PERF, LessonCard, LessonConfirmRead, LessonKind, LessonsRead
from umabot.device.port import Frame
from umabot.perception.match.templates import TemplateLibrary, to_reference
from umabot.perception.ocr.rapid import Box, Ocr, number_from
from umabot.perception.readers.base import Unsure

CARD_ANCHOR = "lesson_cost"  # "Performance Point Cost" on each card
CARD_Y = (368, 598, 827)  # lesson_cost's box y on each card, settled
ANCHOR_SLACK = 3  # px a card may sit off its place (the last frames of the cards easing in: +2)
LEARNABLE = "lesson_learnable"  # the gold "Learnable!" tag above a card's top right corner
LEARN_BUTTON = "learn_button"  # the confirm's Learn button (box y 983 when settled)
POINTS: tuple[Box, ...] = tuple((332 + 104 * i, 90, 72, 34) for i in range(5))  # Da Pa Vo Vi Co totals, top
# Per card, relative to its lesson_cost box (x absolute, y from the anchor's top):
TITLE = (295, -170, 375, 28)  # the card's title on its coloured bar
TAG_SEARCH = (700, -200, 128, 45)  # where "Learnable!" may sit
EFFECT = (470, -131, 340, 56)  # the first effect box (one line, or two short ones)
COSTS = ((450, 55), (530, 55), (610, 52), (686, 52), (763, 52))  # x, w of each cost number, Da..Co
COST_Y, COST_H = -5, 32
# The confirm, relative to its Learn button's box:
CONFIRM_TITLE = (300, -891, 365, 30)
LEFT_OVER: tuple[tuple[int, int], ...] = tuple((375 + 82 * i, 54) for i in range(5))  # "Points Left Over" numbers
LEFT_Y, LEFT_H = -138, 32
CONFIRM_Y = 983  # the Learn button's y on a settled confirm
MAX_POINTS = 400  # the token cap of the last period (facts EXPECTED_TOKEN_CAPS)
MAX_COST = 99  # master.mdb's dearest lesson costs 42 of one type
MIN_SCORE = 0.85  # OCR score for a title or an effect line
# Points left on the Learn confirm: the flow checks each one against the totals minus the card's cost and cancels on any
# mismatch, so a misread can't buy anything; the number bar can be lower (live 2026-11-14: 'Vi' read '11' at 0.84,
# the confirm was cancelled and the run paused).
CONFIRM_NUMBER_SCORE = 0.6
# A card's cost numbers must equal the costs of master.mdb's lesson with that title (match_known), and the Learn confirm
# checks them again, so a misread can't buy anything either; after the last concert the cards are tinted and read lower
# (live 2026-11-17: Da '14' at 0.88, the run paused; 2026-11-22, laptop: Vo '25' on its pink tile at 0.74, read right).
CARD_COST_SCORE = 0.7
# The five point totals are checked the same way: every card's Learnable! tag must agree with them (affordable exactly
# when every cost is within the totals, else Unsure) and the Learn confirm's Points Left Over must equal them minus the
# cost, so a misread total can't buy anything (live 2026-11-22, laptop: Da '23' at 0.88, read right, paused 3 looks).
POINTS_SCORE = 0.8
MIN_NAME_RATIO = 0.85  # difflib ratio of the title read to a known name (letters and digits only)
NAME_MARGIN = 0.03  # the best known name must beat any other by this
INK = 130  # grey level below which an effect box pixel is text (the brown letters are ~60, the box ~250)
MIN_LINE_PX = 8  # an effect text line is at least this tall

_EFFECT = re.compile(r"(speed|stamina|power|guts|wit|skill pts?|energy|skill hint lvl)\s*\+\s*(\d+)", re.IGNORECASE)


@dataclass(frozen=True)
class Known:
    """A lesson master.mdb knows: its Global name, kind, cost (PERF keys, nonzero only) and, for a song, its mastery."""

    name: str
    kind: LessonKind
    cost: dict[str, int]
    mastery: str = ""


@cache
def gc_catalogue() -> tuple[Known, ...]:
    """Every Grand Concert lesson and song (loaded once, only when a Lessons screen is read)."""
    from umabot.policy.scenarios.grand_concert.facts import load_facts  # the scenario's master.mdb export

    facts = load_facts()
    mastery = {s.name: s.mastery for s in facts.songs}
    return tuple(Known(x.name, x.kind, dict(x.cost), mastery.get(x.name, "")) for x in facts.lessons)


def norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def name_ratio(read: str, name: str) -> float:
    return difflib.SequenceMatcher(None, norm(read), norm(name)).ratio()


def same_lesson(read: str, name: str) -> bool:
    """The confirm's title as read names this lesson."""
    return name_ratio(read, name) >= MIN_NAME_RATIO


def _full(cost: dict[str, int]) -> dict[str, int]:
    return {t: cost.get(t, 0) for t in PERF}


def match_known(title: str, cost: dict[str, int], catalogue: Sequence[Known], where: str) -> Known:
    """The known lesson this title and cost row are: same costs, the closest name, and no other name nearly as close."""
    same_cost = [k for k in catalogue if _full(k.cost) == cost]
    if not same_cost:
        raise Unsure("lessons", f"{where}: no known lesson costs {cost} (title read {title!r})")
    scored = sorted(((name_ratio(title, k.name), k) for k in same_cost), key=lambda p: -p[0])
    best, known = scored[0]
    if best < MIN_NAME_RATIO:
        raise Unsure("lessons", f"{where}: title {title!r} is no known lesson costing {cost} (best {known.name!r})")
    rival = next((r for r, k in scored[1:] if k.name != known.name), 0.0)
    if best - rival < NAME_MARGIN:
        raise Unsure("lessons", f"{where}: title {title!r} fits more than one known lesson")
    return known


def _anchors(img: np.ndarray, lib: TemplateLibrary) -> list[int]:
    ys = sorted(m.box[1] for m in lib.find_all(img, CARD_ANCHOR))
    if len(ys) != len(CARD_Y) or any(abs(y - want) > ANCHOR_SLACK for y, want in zip(ys, CARD_Y, strict=True)):
        raise Unsure("lessons", f"the cards are not settled ({CARD_ANCHOR} at y {ys}, want {list(CARD_Y)})")
    return ys


def _effect_lines(img: np.ndarray, y_anchor: int) -> list[Box]:
    """The text lines of a card's first effect box: one, or two short ones (two-stat techniques)."""
    x, dy, w, h = EFFECT
    y = y_anchor + dy
    gray = cv2.cvtColor(img[y : y + h, x : x + w], cv2.COLOR_BGR2GRAY)
    rows = (gray < INK).sum(axis=1) >= 2
    lines: list[Box] = []
    start: int | None = None
    for i, ink in enumerate([*rows.tolist(), False]):
        if ink and start is None:
            start = i
        elif not ink and start is not None:
            if i - start >= MIN_LINE_PX:
                top, bottom = max(0, start - 3), min(h, i + 3)
                lines.append((x, y + top, w, bottom - top))
            start = None
    return lines


def _learnable(img: np.ndarray, lib: TemplateLibrary, y_anchor: int) -> bool:
    x, dy, w, h = TAG_SEARCH
    return lib.find(img, LEARNABLE, search=(x, y_anchor + dy, w, h)) is not None


def read_lessons(frame: Frame, ocr: Ocr, lib: TemplateLibrary, catalogue: Sequence[Known] | None = None) -> LessonsRead:
    img = to_reference(frame.image)
    known_all = gc_catalogue() if catalogue is None else catalogue
    anchors = _anchors(img, lib)
    effects = [_effect_lines(img, ya) for ya in anchors]
    boxes: list[Box] = list(POINTS)
    for ya, lines in zip(anchors, effects, strict=True):
        tx, tdy, tw, th = TITLE
        boxes.append((tx, ya + tdy, tw, th))
        boxes += [(cx, ya + COST_Y, cw, COST_H) for cx, cw in COSTS]
        boxes += lines
    reads = iter(ocr.read_texts_scored(img, boxes))
    points = {t: number_from(*next(reads), 0, MAX_POINTS, f"points {t}", POINTS_SCORE).value for t in PERF}
    cards: list[LessonCard] = []
    for n, (ya, lines) in enumerate(zip(anchors, effects, strict=True), start=1):
        where = f"card {n}"
        title, title_score = next(reads)
        cost = {t: number_from(*next(reads), 0, MAX_COST, f"{where} cost {t}", CARD_COST_SCORE).value for t in PERF}
        line_reads = [next(reads) for _ in lines]
        if title_score < MIN_SCORE:
            raise Unsure("lessons", f"{where}: title read {title!r} with score {title_score:.2f}")
        known = match_known(title, cost, known_all, where)
        effect = known.mastery if known.kind == "song" else _technique_effect(line_reads, where)
        learnable = _learnable(img, lib, ya)
        affordable = all(cost[t] <= points[t] for t in PERF)
        if learnable != affordable:
            raise Unsure(
                "lessons",
                f"{where} ({known.name}): Learnable! {'shown' if learnable else 'not shown'} but cost {cost} "
                f"against points {points}",
            )
        cards.append(
            LessonCard(index=n, name=known.name, kind=known.kind, effect=effect, cost=cost, learnable=learnable)
        )
    return LessonsRead(points=points, cards=tuple(cards))


def _technique_effect(line_reads: list[tuple[str, float]], where: str) -> str:
    if not line_reads:
        raise Unsure("lessons", f"{where}: no effect text")
    texts = []
    for text, score in line_reads:
        if score < MIN_SCORE or not _EFFECT.search(text):
            raise Unsure("lessons", f"{where}: effect line {text!r} (score {score:.2f}) is not understood")
        texts.append(text.strip())
    return " ".join(texts)


def read_lesson_confirm(frame: Frame, ocr: Ocr, lib: TemplateLibrary) -> LessonConfirmRead:
    img = to_reference(frame.image)
    learn = lib.find(img, LEARN_BUTTON)
    if learn is None or abs(learn.box[1] - CONFIRM_Y) > ANCHOR_SLACK:
        where = "no Learn button" if learn is None else f"the Learn button at y {learn.box[1]}"
        raise Unsure("lesson_confirm", f"the confirm is not settled ({where}, want y {CONFIRM_Y})")
    yb = learn.box[1]
    tx, tdy, tw, th = CONFIRM_TITLE
    boxes: list[Box] = [(tx, yb + tdy, tw, th)] + [(x, yb + LEFT_Y, w, LEFT_H) for x, w in LEFT_OVER]
    (title, score), *left = ocr.read_texts_scored(img, boxes)
    if score < MIN_SCORE or not norm(title):
        raise Unsure("lesson_confirm", f"title read {title!r} with score {score:.2f}")
    points_left = {
        t: number_from(text, s, 0, MAX_POINTS, f"points left {t}", CONFIRM_NUMBER_SCORE).value
        for t, (text, s) in zip(PERF, left, strict=True)
    }
    return LessonConfirmRead(name=title.strip(), points_left=points_left)
