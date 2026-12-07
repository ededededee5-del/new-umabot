"""The career-setup pages (umabot run --new-career): what the career starter reads before each input.

Ported from the owner's old UmaBot (uma_ref/own/umabot @ 68f5fb9, uma_bot/game/launch.py `LaunchReader`, the owner's
own code): the boxes TP_BOX, SCENARIO_DESC, TRAINEE_TITLE / TRAINEE_NAME, SLOT_FACE / SLOT_PLUS, SF_START_FACE,
TAB_NORMAL / TAB_INDEP, FC_TP / FC_TP_AFTER, FC_QUESTION and the Borrow Card row layout (text right of the thumbnail,
"Lvl NN" under it, the red tag of a row the game won't lend) and SCENARIO_WORDS. It read them with Tesseract in several
binarisations; here RapidOCR reads each line once (umabot/perception/ocr/rapid.py) and a read below MIN_SCORE is
`Unsure`. Every box was re-measured on golden-d's frames (the owner's Kitasan Black start, tests/fixtures/screens and
tests/fixtures/dialogs), all reference pixels (x, y, w, h).

Pixel tests (no OCR), measured on golden-d:
- an empty legacy slot shows a green "+" (green share 0.48-0.51 in LEGACY_PLUS; a filled slot 0.0);
- an empty Friends slot is a white face (mean saturation 6, value 247) with a green "+" (0.53); a borrowed card is art
  (saturation 93, value 185, no "+");
- Start Career! on Support Formation is lit when its letters are white (mean value 216) and greyed before the deck is
  complete (136): between START_DIM and START_LIT is unsure;
- the Final Confirmation's selected tab is solid green (0.885-0.89; the other 0.0);
- the Borrow Card rows tagged red ("Trainee": a card of the trainee's own character, which the game won't lend) show
  red over 0.68 in TAG_BOX above the row; untagged rows 0.0.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

import cv2
import numpy as np
from rapidfuzz import fuzz

from umabot.device.port import Frame
from umabot.perception.match.templates import TemplateLibrary, to_reference
from umabot.perception.ocr.rapid import Ocr
from umabot.perception.readers.base import Unsure

Box = tuple[int, int, int, int]  # reference px x, y, w, h

MIN_SCORE = 0.9  # RapidOCR's score below which a read is refused
TP_COST = 30  # a career costs 30 TP ("Spend 30 TP to begin training?"; 60 with Event Boost, which stays unticked)
# The starts the bot confirms: 30, or 15 under a half-cost promotion (owner 2026-11-22; live 1.35.5, "Spend 15 TP",
# TP 100 -> 85). Anything else (Event Boost doubling it, an unknown price) pauses. Never carats: this dialog spends TP.
TP_COSTS = (TP_COST, 15)
TP_MAX = 999  # items can take TP over 100; more than this is a misread

TP_BOX: Box = (472, 24, 84, 30)  # "100/100" on the top bar of Home and every setup page
SCENARIO_LINES: tuple[Box, ...] = ((300, 742, 510, 26), (300, 768, 510, 26), (300, 794, 510, 26))  # the blurb
TRAINEE_TITLE: Box = (282, 324, 240, 24)  # "[Gilded Shrine to Glory]" on Trainee Select's name plate
TRAINEE_NAME: Box = (282, 346, 240, 26)  # "Kitasan Black"
LEGACY_PLUS: tuple[Box, ...] = ((328, 657, 30, 30), (615, 657, 30, 30))  # the "+" of each empty legacy slot
FRIEND_FACE: Box = (660, 480, 140, 160)  # the Friends slot (sixth card)
FRIEND_PLUS: Box = (715, 560, 30, 30)
START_TEXT: Box = (518, 900, 132, 24)  # the letters of Support Formation's Start Career!
START_LIT, START_DIM = 180.0, 160.0  # mean HSV value of those letters: lit >= START_LIT, greyed <= START_DIM
FC_SCENARIO: tuple[Box, ...] = ((360, 96, 260, 28), (360, 122, 260, 28))  # "Brighter Together" / "Our Grand Concert"
FC_TAB_NORMAL: Box = (280, 172, 250, 18)
FC_TAB_INDEPENDENT: Box = (570, 172, 260, 18)
FC_QUESTION: Box = (400, 878, 310, 34)  # "Spend 30 TP to begin training?"
FC_TP: Box = (520, 920, 80, 32)  # TP now ...
FC_TP_AFTER: Box = (612, 920, 70, 32)  # ... and after the start
TAB_SELECTED, TAB_OTHER = 0.6, 0.1  # green share of the selected tab / at most of the other one

# Borrow Card rows, relative to the row's "Last Login" label (template borrow_login): the card title and the character
# on two lines above it, "Lvl NN" left of it under the thumbnail, the red tag above the row's top edge.
BORROW_LABEL = "borrow_login"
ROW_TITLE = (378, -54, 382, 26)  # x, dy, w, h
ROW_NAME = (378, -30, 382, 26)
ROW_LEVEL = (322, 0, 45, 18)
ROW_TAG = (300, -112, 60, 16)
TAG_RED = 0.3
MAX_ROW_Y = 850  # a row's label lower than this sits under the list's filter bar (graph: borrow rows 1-4 only)
MAX_ROWS = 4  # the graph's borrow_row_1..4: a fifth row above the bar (live 2026-11-22, laptop) is never offered

# Words each scenario's Scenario Select blurb uses (old UmaBot SCENARIO_WORDS; only Grand Concert's was seen here).
SCENARIO_WORDS: dict[str, tuple[str, ...]] = {
    "grand_concert": ("grand concert",),
    "ura": ("ura finale",),
    "unity": ("unity cup", "aoharu"),
    "trackblazer": ("trackblazer", "make a new track", "twinkle star"),
    "grand_masters": ("grandmasters", "legacies immortal"),  # master.mdb text_data 237/5; Global's subtitle (unseen)
}
NAME_MATCH = 85  # rapidfuzz ratio (0..100) for a card title or character name read against the plan's


@dataclass(frozen=True)
class BorrowRow:
    index: int  # 1 = the top row in view (graph edge borrow_row_<index>)
    title: str  # "[From the Ground Up]"
    name: str  # "Light Hello"
    level: int | None  # "Lvl 50"; None when unread
    lent: bool  # False: tagged red (the trainee's own character), the game won't lend it


@dataclass(frozen=True)
class FinalRead:
    scenario: str | None  # grand_concert / ura / ... from the title lines, None when no known words
    tab: str | None  # "normal" / "independent" / None (unsure)
    tp: int
    tp_after: int
    question: str  # "Spend 30 TP to begin training?"


def _crop(img: np.ndarray, box: Box) -> np.ndarray:
    x, y, w, h = box
    return img[max(0, y) : y + h, max(0, x) : x + w]


def _hsv(img: np.ndarray, box: Box) -> np.ndarray:
    return cv2.cvtColor(_crop(img, box), cv2.COLOR_BGR2HSV)


def green_share(img: np.ndarray, box: Box) -> float:
    """Share of the UI's solid green (selected tabs, '+' marks, buttons) in box."""
    h = _hsv(img, box)
    return float(((h[..., 0] >= 30) & (h[..., 0] <= 85) & (h[..., 1] > 100) & (h[..., 2] > 120)).mean())


def red_share(img: np.ndarray, box: Box) -> float:
    h = _hsv(img, box)
    return float((((h[..., 0] <= 12) | (h[..., 0] >= 168)) & (h[..., 1] > 120) & (h[..., 2] > 150)).mean())


def letters(text: str) -> str:
    """Lower case letters, digits and single spaces: what names are compared on."""
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text.lower()).split())


def same_name(read: str, want: str) -> bool:
    a, b = letters(read), letters(want)
    return bool(a) and bool(b) and fuzz.ratio(a, b) >= NAME_MATCH


def split_card(card: str) -> tuple[str, str]:
    """A card's title and character: "[From the Ground Up] Light Hello" -> ("[From the Ground Up]", "Light Hello")."""
    m = re.match(r"\s*(\[.*?\])\s*(.*)$", card)
    return (m.group(1), m.group(2).strip()) if m else ("", card.strip())


def scenario_from_text(text: str) -> str | None:
    low = letters(text)
    for key, words in SCENARIO_WORDS.items():
        if any(w in low for w in words):
            return key
    return None


def _line(ocr: Ocr, img: np.ndarray, box: Box, field: str) -> str:
    text, score = ocr.read_scored(img, box)
    if score < MIN_SCORE or not text.strip():
        raise Unsure(field, f"read {text!r} with score {score:.2f}")
    return text.strip()


def parse_tp(text: str) -> int | None:
    """TP now from the top bar's "82/100" (spaces dropped); anything else is None, never a guess."""
    t = text.replace(" ", "")
    m = re.fullmatch(r"(\d{1,3})/(\d{2,3})", t)
    if m is None:
        return None
    tp = int(m.group(1))
    return tp if tp <= TP_MAX else None


def read_tp(frame: Frame, ocr: Ocr) -> int:
    """TP now, from the top bar (Home, every setup page)."""
    img = to_reference(frame.image)
    text, score = ocr.read_scored(img, TP_BOX)
    tp = parse_tp(text)
    if tp is None or score < MIN_SCORE:
        raise Unsure("tp", f"read {text!r} with score {score:.2f}")
    return tp


def read_scenario(frame: Frame, ocr: Ocr) -> str | None:
    """The scenario Scenario Select shows (from its blurb); None when the blurb names none we know."""
    img = to_reference(frame.image)
    reads = ocr.read_texts_scored(img, list(SCENARIO_LINES))
    if not any(score >= MIN_SCORE for _, score in reads):
        raise Unsure("scenario", f"blurb unread: {reads}")
    return scenario_from_text(" ".join(t for t, s in reads if s >= MIN_SCORE))


# Support Formation's deck title: the white name in the green bar over the six cards, left of the pencil (golden-d
# 19cfa3adc5bc "Deck 2", 6f3b6e95c01b and the laptop's 2026-11-22 frame "Deck 3"). A renamed deck shows its name here.
DECK_TITLE: Box = (288, 188, 370, 34)


def read_deck_name(frame: Frame, ocr: Ocr) -> str:
    """The selected deck's name on Support Formation ("Deck 3", or the owner's own name for it). Unsure, never a
    guess."""
    return _line(ocr, to_reference(frame.image), DECK_TITLE, "deck")


def same_deck(read: str, want: str) -> bool:
    """A deck name read against the plan's: case, spaces and dashes don't count, every other letter and digit does
    (so "Long" is not "Long-K", "Deck 3" is not "Deck 2")."""
    a, b = letters(read).replace(" ", ""), letters(want).replace(" ", "")
    return bool(a) and a == b


def read_trainee(frame: Frame, ocr: Ocr) -> str:
    """The selected trainee on Trainee Select, "[Gilded Shrine to Glory] Kitasan Black"."""
    img = to_reference(frame.image)
    return f"{_line(ocr, img, TRAINEE_TITLE, 'trainee')} {_line(ocr, img, TRAINEE_NAME, 'trainee')}"


# Trainee Select's grid scrollbar (golden-d 2ca73a7ec2bd: thumb y 552-667 at the top; live 2026-11-17 004723: 738-854
# at the bottom): a grey ~124 thumb on a ~211 track, x 834-837, the track y 552-855.
GRID_BAR_X0, GRID_BAR_X1, GRID_BAR_TOP, GRID_BAR_BOTTOM = 834, 838, 545, 862
GRID_THUMB_GREY = (100, 150)
GRID_THUMB_MIN = 40  # px: shorter grey runs are the portraits' frames brushing the bar
GRID_THUMB_TOP, GRID_THUMB_END = 552, 854  # the thumb's first row at the top, its last at the bottom
GRID_SLACK = 3
# The selected cell's green frame crosses the bar when that cell is in the last column (live 2026-11-17: El Condor Pasa,
# top row: green at y 553-577 and 645-665 split the thumb). Such rows hide the bar: they join a thumb they touch.
GRID_FRAME_HUE = (30, 50)  # OpenCV hue of the selection frame's green (measured 37-45)
GRID_FRAME_SAT = 130


def grid_ends(frame: Frame) -> tuple[bool, bool]:
    """(at the top, at the bottom) of Trainee Select's portrait grid, from its scrollbar's thumb. The game opens the
    grid scrolled to the last trainee played (live 2026-11-17), so the picker can't assume the top."""
    img = to_reference(frame.image)
    gray = cv2.cvtColor(img[GRID_BAR_TOP : GRID_BAR_BOTTOM + 1, GRID_BAR_X0:GRID_BAR_X1], cv2.COLOR_BGR2GRAY)
    lo, hi = GRID_THUMB_GREY
    grey = [bool(lo <= v <= hi) for v in gray.mean(axis=1)]
    hsv = cv2.cvtColor(img[GRID_BAR_TOP : GRID_BAR_BOTTOM + 1, GRID_BAR_X0:GRID_BAR_X1], cv2.COLOR_BGR2HSV)
    green = (hsv[..., 0] >= GRID_FRAME_HUE[0]) & (hsv[..., 0] <= GRID_FRAME_HUE[1]) & (hsv[..., 1] >= GRID_FRAME_SAT)
    covered = [bool(r.mean() >= 0.5) for r in green]
    # runs of thumb or covered rows; the thumb is the run with the most grey rows (covered rows alone are no thumb)
    best: tuple[int, int] | None = None
    best_grey = 0
    start: int | None = None
    for i, v in enumerate([*(g or c for g, c in zip(grey, covered, strict=True)), False]):
        if v and start is None:
            start = i
        elif not v and start is not None:
            n = sum(grey[start:i])
            if n > best_grey:
                best, best_grey = (start, i), n
            start = None
    if best is None or best_grey < GRID_THUMB_MIN:
        raise Unsure("trainee_grid", "the grid's scrollbar shows no thumb")
    top, end = GRID_BAR_TOP + best[0], GRID_BAR_TOP + best[1] - 1
    return top <= GRID_THUMB_TOP + GRID_SLACK, end >= GRID_THUMB_END - GRID_SLACK


# Trainee Select's portrait cells (config/graph.yaml trainee_cell_1..10) and the selected cell's green brackets: both
# top corners of the selected cell are green (measured 0.52-0.66 on four fixtures); a neighbour shows one corner at most
# (0.38), the bracket of the selected cell next to it.
GRID_CELL_X = (324, 437, 551, 665, 779)
GRID_CELL_Y = (600, 733)
BRACKET_LEFT = (-62, -52, 22, 22)  # dx, dy, w, h from the cell's centre
BRACKET_RIGHT = (40, -52, 22, 22)
BRACKET_HUE = (35, 75)
BRACKET_SAT = 150
BRACKET_VAL = 120
BRACKET_MIN = 0.45


def _bracket(img: np.ndarray, cx: int, cy: int, corner: Box) -> float:
    dx, dy, w, h = corner
    hsv = _hsv(img, (cx + dx, cy + dy, w, h))
    lo, hi = BRACKET_HUE
    return float(
        ((hsv[..., 0] >= lo) & (hsv[..., 0] <= hi) & (hsv[..., 1] > BRACKET_SAT) & (hsv[..., 2] > BRACKET_VAL)).mean()
    )


def selected_cell(frame: Frame) -> int | None:
    """The Trainee Select cell (1-10, rows of five) wearing the selection brackets, or None when no cell or more than
    one does. Tapping the selected cell changes nothing (live 2026-11-22: no_effect, recovery, a game restart)."""
    img = to_reference(frame.image)
    hits = [
        row * len(GRID_CELL_X) + col + 1
        for row, cy in enumerate(GRID_CELL_Y)
        for col, cx in enumerate(GRID_CELL_X)
        if min(_bracket(img, cx, cy, BRACKET_LEFT), _bracket(img, cx, cy, BRACKET_RIGHT)) >= BRACKET_MIN
    ]
    return hits[0] if len(hits) == 1 else None


def legacy_empty(frame: Frame) -> bool:
    """True when either legacy slot is empty (its green '+')."""
    img = to_reference(frame.image)
    return any(green_share(img, b) >= 0.3 for b in LEGACY_PLUS)


def friend_empty(frame: Frame) -> bool:
    """The Friends slot is empty: a white face with a green '+' (old UmaBot `friend_empty`)."""
    img = to_reference(frame.image)
    h = _hsv(img, FRIEND_FACE)
    return float(h[..., 1].mean()) < 40 and float(h[..., 2].mean()) > 200 and green_share(img, FRIEND_PLUS) >= 0.3


def start_lit(frame: Frame) -> bool:
    """Support Formation's Start Career! is lit (the deck is complete). Unsure between the two looks."""
    v = float(_hsv(to_reference(frame.image), START_TEXT)[..., 2].mean())
    if v >= START_LIT:
        return True
    if v <= START_DIM:
        return False
    raise Unsure("start_career", f"Start Career! letters at value {v:.0f} (lit >= {START_LIT}, greyed <= {START_DIM})")


def _level(text: str) -> int | None:
    m = re.search(r"[Ll][vVlI1]+\s*([1-5]?\d)\b", text)
    return int(m.group(1)) if m else None


def read_borrow_rows(frame: Frame, ocr: Ocr, lib: TemplateLibrary) -> list[BorrowRow]:
    """The Borrow Card rows in view that a tap can reach (their "Last Login" label above the filter bar), top first.
    A row whose card title or name doesn't read is left out (never guessed); its index stays its place on screen."""
    img = to_reference(frame.image)
    labels = sorted(lib.find_all(img, BORROW_LABEL), key=lambda m: m.box[1])
    rows: list[BorrowRow] = []
    for i, m in enumerate(labels, start=1):
        top = m.box[1]
        if top > MAX_ROW_Y or i > MAX_ROWS:
            break
        boxes: Sequence[Box] = [(x, top + dy, w, h) for x, dy, w, h in (ROW_TITLE, ROW_NAME, ROW_LEVEL)]
        (title, ts), (name, ns), (lv, _) = ocr.read_texts_scored(img, list(boxes))
        if ts < MIN_SCORE or ns < MIN_SCORE:
            continue
        x, dy, w, h = ROW_TAG
        tagged = red_share(img, (x, top + dy, w, h)) >= TAG_RED
        rows.append(BorrowRow(i, title.strip(), name.strip(), _level(lv), lent=not tagged))
    return rows


def read_final(frame: Frame, ocr: Ocr) -> FinalRead:
    """The Final Confirmation: scenario, the selected tab, TP now and after, the question line."""
    img = to_reference(frame.image)
    reads = ocr.read_texts_scored(img, [*FC_SCENARIO, FC_QUESTION, FC_TP, FC_TP_AFTER])
    (s1, _), (s2, _), (question, qs), (tp_text, tps), (after_text, afs) = reads
    if qs < MIN_SCORE:
        raise Unsure("final_confirmation", f"question read {question!r} with score {qs:.2f}")
    if tps < MIN_SCORE or afs < MIN_SCORE or not tp_text.strip().isdigit() or not after_text.strip().isdigit():
        raise Unsure("tp", f"TP read {tp_text!r} > {after_text!r}")  # golden-d 6a3a42: the loading mark over it
    tp, after = int(tp_text), int(after_text)
    if not (0 <= after <= tp <= TP_MAX):
        raise Unsure("tp", f"TP {tp} > {after} is impossible")
    normal, indep = green_share(img, FC_TAB_NORMAL), green_share(img, FC_TAB_INDEPENDENT)
    tab = None
    if normal >= TAB_SELECTED and indep <= TAB_OTHER:
        tab = "normal"
    elif indep >= TAB_SELECTED and normal <= TAB_OTHER:
        tab = "independent"
    return FinalRead(scenario_from_text(f"{s1} {s2}"), tab, tp, after, question.strip())
