"""Read the Career turn screen into a TurnState (raises Unsure; never guesses).

Boxes are reference pixels (1920x1080), measured on full-screen frames (tests/fixtures/screens/career_turn and dev-a).

Numbers on the white panels (stats, caps, skill points, performance points) are read by digit glyphs (ocr/glyphs.py,
"solid" fonts turn_* in assets/glyphs; ~1 ms each). So are three of the text boxes (golden round 2, for latency):
the turns left (`turn_goal`, lavender digits on white), the mood word (`turn_mood`, one light glyph per word, the
bouncing icon left out) and the concert line ("16 turn(s)": `concert_digit` per digit and `concert_word` for "turn(s)";
"after this turn" is one `concert_word` glyph). So is the date (golden round 3, for latency): "<year> Year
<Early|Late> <month>" or "Junior Year Pre-Debut", one `turn_date` glyph per word, read on `glyphs.max_channel` of the
line (brown letters with a white rim on a translucent pill: the pill and the sky behind it go white). OCR reads the goal
and whatever the glyphs refused (a char, word or mood not cut yet, a glyph cut by its box, a line of another shape),
in one batch. A value read by glyphs is not read again by OCR: OCR costs ~30 ms a line on this laptop (ADR 0007), and
OCR on these boxes had no wrong and no unsure read on the dev turn frames, so it stays the fallback rather than a
second vote.

Before the Grand Concert starts (golden round 3: turns 1-4; the scenario starts on turn 4 and the countdown shows from
turn 5) the concert box shows a "?" and there is no performance panel: `concert_not_yet` reads that "?" (one glyph of
`concert_mark`, dark on the greyed box, with the residual and pixel-difference checks: a countdown cross-fading in
or a fading box is Unsure). The reading then has no countdown and no performance (None, None), and the turn comes
from the Make Debut goal, due on turn MAKE_DEBUT_TURN: turn = 12 - turns left (ruling in the M2 ledger). Whenever the
date shows no month (Pre-Debut) and the goal names Make Debut, that goal is one more source the others must agree
with.
"""

from __future__ import annotations

import contextlib
import difflib
import re
from dataclasses import dataclass
from typing import Literal, overload

import cv2
import numpy as np

from umabot.core.state import PERF, STATS, ConcertTurn, Mood, TurnState, Year
from umabot.device.port import Frame
from umabot.perception.match.templates import TemplateLibrary, to_reference
from umabot.perception.ocr.glyphs import (
    Font,
    char_at,
    dark_region,
    ink_parts,
    light_region,
    read_solid_number,
    shipped_font,
    union_box,
)
from umabot.perception.ocr.rapid import Ocr, number_from, parse_number
from umabot.perception.readers.base import Unsure

Box = tuple[int, int, int, int]
_STAT_X = {"speed": 305, "stamina": 400, "power": 495, "guts": 590, "wit": 685}  # left edge of each stat column
_PERF_Y = {"da": 300, "pa": 355, "vo": 410, "vi": 465, "co": 520}  # top of each performance row
TURN_BOXES: dict[str, Box] = {
    "date": (388, 36, 190, 20),
    "goal": (448, 74, 312, 24),
    "goal_criteria": (448, 92, 312, 22),  # a race goal's second line: "Entry criteria met!" / "... N fans to go"
    "goal_left": (272, 52, 50, 46),
    "concert_in": (272, 124, 100, 30),  # the box's lower line: "16 turn(s)" or "after this turn"
    "mood": (705, 120, 95, 36),
    "sp": (760, 724, 70, 36),
    **{s: (x, 722, 58, 26) for s, x in _STAT_X.items()},
    **{f"{s}_cap": (x, 746, 58, 18) for s, x in _STAT_X.items()},
    # Right-aligned; three digits (golden-c: 100-188) start at x 203. The panel is white from x 188-189 (dev).
    **{p: (191, y, 62, 28) for p, y in _PERF_Y.items()},
}
TEXT_BOXES = (
    "date",
    "goal",
    "goal_criteria",
    "goal_left",
    "concert_in",
    "mood",
)  # OCR boxes (all but the goal: when glyphs refuse)
OCR_ALWAYS = ("goal", "goal_criteria")
# Glyph boxes for three text fields (dev, 143 turn frames). Turns left: the panel is white from x 263; one digit sits at
# x 279-308, two at 269-325 ("turn(s) left" starts right of 326). Mood: the word sits at x 731-789, y 129-143; the
# icon left of it bounces (right edge 724-730, top above y 122 on 13 frames), so it stays out. Concert: the countdown
# line, white on lavender.
GOAL_DIGITS: Box = (266, 56, 60, 46)
MOOD_WORD: Box = (730, 126, 62, 21)
CONCERT_LINE: Box = (272, 124, 100, 30)
CONCERT_WORD_GAP = 4  # px between the blobs of one word; dev: digits and words 5+ apart, letters <= 3
# The "?" the concert box shows before the scenario starts: one dark-outlined glyph at x 312-325, y 122-143 on all six
# dev frames (golden-d turns 2-4); the box's gradient (bottom left) and border stay outside this box.
CONCERT_MARK: Box = (296, 118, 44, 30)
NOT_YET = "?"
MAKE_DEBUT_TURN = 12  # Junior Year Late Jun; "Run in Junior Make Debut" counts down to it (ruling in the M2 ledger)
_MAKE_DEBUT = re.compile(r"make\s*debut", re.IGNORECASE)
CRITERIA_MIN_SCORE = 0.85  # the criteria line is acted on only when read this clearly
GOAL_MIN_SCORE = 0.9  # the goal line names Make Debut only when OCR reads it at least this clearly
# URA Finale (golden round 4 fixes): master.mdb `single_mode_route_race`, scenario_group_id 701, race_type 1/2/3, the
# same turns for every trainee. The goal line names the stage last ("Place 1st in URA Finale Qualifier"); OCR reads it
# roughly ("Place Tst in ORA Finale Quallfier", 0.96 on dev-d), so the word after "Finale" is matched loosely.
FINALE_STAGE_TURNS = {"qualifier": 74, "semifinal": 76, "finals": 78}
_FINALE_STAGE = re.compile(r"finale\s+([a-z]+)\s*$", re.IGNORECASE)
STAGE_MATCH = 0.8  # difflib ratio of the read word to its stage name (dev: 0.89 "quallfier"; the stages differ by more)
FINALE_DATE = "Finale Underway"  # the date line during the URA Finale: no year, no month
FINISHED = "FINISHED"  # the concert box once the Grand Concert is over (URA Finale turns)
TEXT_MATCH = 0.8  # difflib ratio for those two fixed texts read by OCR
# The date line: brown words with a white rim on a translucent pill, read on its max_channel. Dev (216 labelled turn
# frames): at ink 60-80 the letters of a word are <= 2 px apart and words 5+, and every line splits into its 3 or 4
# words; at 40 the pill's edge joins the letters (147 frames), at 100 letters break up (37). Ink 70 in the font.
DATE_LINE: Box = TURN_BOXES["date"]
DATE_WORD_GAP = 3
YEAR_WORDS = ("Junior", "Classic", "Senior")
HALF_WORDS = ("Early", "Late")
PRE_DEBUT = "Pre-Debut"
MONTH_WORDS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
AFTER_THIS_TURN = "after this turn"
TURNS = "turn(s)"
NUMBER_FONTS: dict[str, str] = {  # box -> glyph font
    **dict.fromkeys(STATS, "turn_stat"),
    **{f"{s}_cap": "turn_cap" for s in STATS},
    "sp": "turn_sp",
    **dict.fromkeys(PERF, "turn_perf"),
}
ENERGY_ROWS = (130, 144)  # y range across the middle of the energy bar
ENERGY_COLS = (446, 678)  # x range of the bar's inside
ENERGY_SATURATION = 80  # a column whose mean HSV saturation is above this is filled (the empty part is grey)
_MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
_DATE = re.compile(r"(junior|classic|senior)\s*year\s*(.*)", re.IGNORECASE)


GREY_EDGE_COLS = 3  # px at a stat box's left edge where a grade badge's digit can reach in (UG8, live 2026-11-20)
BADGE_SAT = (30, 80)  # HSV saturation of a grade badge's digit at the edge: 45-50 measured; a digit's dark outline is
# 1-4 and its colour (brown, or gold past 1200) 107-213 (every turn fixture, the box walked 0-29 px across the digits)
BADGE_MIN_H = 9  # px: the badge's 8 at the edge is 11-12 tall; the outlines' slivers at the edge are 2-7
BADGE_HUE = (90, 150)  # OpenCV hue (0-180): the badge's 8 is blue-grey (~117); digits are brown or gold (~13)
INK = 90  # the turn_stat font's ink (255 minus the darkest channel above this)


def without_grey_left_edge(img: np.ndarray, box: Box) -> np.ndarray:
    """`img` with a grade badge's digit in `box`'s leftmost GREY_EDGE_COLS columns made white. A "UG8" grade
    badge's grey 8 reaches 2 px into the Speed box (live 2026-11-20), and the glyph reader refuses any blob at the
    box's edge (it may be a digit cut in half). Only a blob entirely inside those columns, at least BADGE_MIN_H tall
    and with the badge's blue-grey hue and saturation goes; a digit (brown or gold, dark outline) stays and is still
    refused."""
    x, y, w, h = box
    region = img[y : y + h, x : x + w]
    ink = ((255 - region.min(axis=2).astype(np.int16)) > INK).astype(np.uint8)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(ink, connectivity=8)
    hsv = cv2.cvtColor(region, cv2.COLOR_BGR2HSV)
    blank = np.zeros(ink.shape, dtype=bool)
    for i in range(1, n):
        bx, _, bw, _, _ = (int(v) for v in stats[i])
        part = labels == i
        bh = int(stats[i][3])
        s, hue = float(hsv[..., 1][part].mean()), float(hsv[..., 0][part].mean())
        badge = BADGE_SAT[0] <= s <= BADGE_SAT[1] and BADGE_HUE[0] <= hue <= BADGE_HUE[1]
        if bx == 0 and bw <= GREY_EDGE_COLS and bh >= BADGE_MIN_H and badge:
            blank |= part
    if not blank.any():
        return img
    out = img.copy()
    out[y : y + h, x : x + w][blank] = 255
    return out


def _like(text: str, fixed: str) -> bool:
    return difflib.SequenceMatcher(None, (text or "").strip().lower(), fixed.lower()).ratio() >= TEXT_MATCH


def parse_date(text: str) -> tuple[Year, int | None]:
    """('classic', 25) for "Classic Year Early Jan"; ('junior', None) for "Junior Year Pre-Debut"; ('senior', None)
    for "Finale Underway" (the URA Finale, after Senior Year Late Dec)."""
    if _like(text, FINALE_DATE):
        return "senior", None
    m = _DATE.search(text or "")
    if not m:
        raise Unsure("date", repr(text))
    year: Year = m.group(1).lower()  # type: ignore[assignment]
    rest = m.group(2).lower()
    if "debut" in rest:
        return year, None
    half = 1 if "late" in rest else 0 if "early" in rest else -1
    month = next((i for i, mo in enumerate(_MONTHS) if mo in rest), -1)
    if half < 0 or month < 0:
        raise Unsure("date", repr(text))
    return year, ("junior", "classic", "senior").index(year) * 24 + month * 2 + half + 1


_CONCERT = re.compile(r"^(\d{1,2})\s*turn", re.IGNORECASE)


def parse_concert(text: str) -> int | None:
    """Turns until the concert from the countdown's lower line; 0 on the concert turn itself; None if no number."""
    t = (text or "").strip()
    if difflib.SequenceMatcher(None, t.lower(), "after this turn").ratio() >= 0.8:
        return 0
    m = _CONCERT.match(t)
    return int(m.group(1)) if m else None


def parse_mood(text: str) -> Mood | None:
    word = re.sub(r"[^A-Z]", "", (text or "").upper().replace("0", "O"))
    best = max(Mood, key=lambda m: difflib.SequenceMatcher(None, word, m.name).ratio())
    return best if difflib.SequenceMatcher(None, word, best.name).ratio() >= 0.7 else None


@dataclass(frozen=True)
class TextFonts:
    goal: Font  # turn_goal: the turns-left digits
    mood: Font  # turn_mood: one light glyph per mood word
    concert_digit: Font  # light digits of the concert countdown
    concert_word: Font  # light whole glyphs: "turn(s)", "after this turn"
    concert_mark: Font  # the "?" before the scenario starts (dark on the greyed box)
    date: Font  # turn_date: one glyph per word of the date line


def text_fonts() -> TextFonts:
    return TextFonts(
        goal=shipped_font("turn_goal"),
        mood=shipped_font("turn_mood"),
        concert_digit=shipped_font("concert_digit"),
        concert_word=shipped_font("concert_word"),
        concert_mark=shipped_font("concert_mark"),
        date=shipped_font("turn_date"),
    )


def goal_glyphs(img: np.ndarray, fonts: TextFonts) -> int:
    """Turns left until the goal, by glyphs (Unsure unless every digit reads clearly)."""
    r = read_solid_number(img, fonts.goal, GOAL_DIGITS, "goal_left")
    value = parse_number(r.text, 0, 72)
    if value is None or (len(r.text) > 1 and r.text[0] == "0"):
        raise Unsure("goal_left", f"glyphs read {r.text!r}")
    return value


def mood_glyphs(img: np.ndarray, fonts: TextFonts) -> Mood:
    """The mood from its word (one glyph of `turn_mood`); Unsure for a word not cut yet."""
    lt, box = light_region(img, MOOD_WORD, "mood")
    try:
        parts = ink_parts(lt, box, fonts.mood.ink)
    except ValueError as e:
        raise Unsure("mood", str(e)) from e
    if not parts:
        raise Unsure("mood", "no word")
    word, _ = char_at(lt, fonts.mood, union_box(parts), "mood", "mood word")
    return Mood[word.char]


def concert_words(img: np.ndarray, ink: int) -> tuple[np.ndarray, list[list[Box]]]:
    """`light_text` of the concert line (CONCERT_LINE plus a margin) and its blobs grouped into words, left to right,
    in that image's pixels. Unsure when a glyph is cut by the box."""
    lt, box = light_region(img, CONCERT_LINE, "concert_in")
    try:
        parts = ink_parts(lt, box, ink)
    except ValueError as e:
        raise Unsure("concert_in", str(e)) from e
    words: list[list[Box]] = []
    for p in parts:
        if words and p[0] - max(q[0] + q[2] for q in words[-1]) <= CONCERT_WORD_GAP:
            words[-1].append(p)
        else:
            words.append([p])
    return lt, words


def concert_glyphs(img: np.ndarray, fonts: TextFonts) -> int:
    """Turns until the concert from the countdown line: "<n> turn(s)" (each digit a glyph, then the word) or
    "after this turn" (0, one glyph). Unsure for a line of any other shape or a glyph that doesn't read clearly."""
    lt, words = concert_words(img, fonts.concert_word.ink)
    shape = [len(w) for w in words]
    if shape == [5, 4, 4]:
        line, _ = char_at(lt, fonts.concert_word, union_box([p for w in words for p in w]), "concert_in", "line")
        if line.char != AFTER_THIS_TURN:
            raise Unsure("concert_in", f"line read {line.char!r}")
        return 0
    if not (2 <= len(shape) <= 3 and shape[-1] == 7 and all(n == 1 for n in shape[:-1])):
        raise Unsure("concert_in", f"line blobs grouped {shape}, not '<n> turn(s)'")
    word, _ = char_at(lt, fonts.concert_word, union_box(words[-1]), "concert_in", "word")
    if word.char != TURNS:
        raise Unsure("concert_in", f"word read {word.char!r}")
    digits = "".join(char_at(lt, fonts.concert_digit, w[0], "concert_in", "digit")[0].char for w in words[:-1])
    if len(digits) > 1 and digits[0] == "0":
        raise Unsure("concert_in", f"leading zero in {digits}")
    return int(digits)


def date_words(img: np.ndarray, ink: int) -> tuple[np.ndarray, list[list[Box]]]:
    """`max_channel` of the date line (DATE_LINE plus a margin) and its blobs grouped into words, left to right, in
    that image's pixels. Unsure when a glyph is cut by the box."""
    dark, box = dark_region(img, DATE_LINE, "date")
    try:
        parts = ink_parts(dark, box, ink)
    except ValueError as e:
        raise Unsure("date", str(e)) from e
    words: list[list[Box]] = []
    for p in parts:
        if words and p[0] - max(q[0] + q[2] for q in words[-1]) <= DATE_WORD_GAP:
            words[-1].append(p)
        else:
            words.append([p])
    return dark, words


def date_glyphs(img: np.ndarray, fonts: TextFonts) -> str:
    """The date line by glyphs, one per word: "Classic Year Early Jan" or "Junior Year Pre-Debut". Unsure unless
    every word reads clearly and the words make a date."""
    dark, words = date_words(img, fonts.date.ink)
    got = [char_at(dark, fonts.date, union_box(w), "date", f"word {i + 1}")[0].char for i, w in enumerate(words)]
    debut = got == ["Junior", "Year", PRE_DEBUT]
    dated = len(got) == 4 and got[0] in YEAR_WORDS and got[1] == "Year" and got[2] in HALF_WORDS
    if not (debut or (dated and got[3] in MONTH_WORDS)):
        raise Unsure("date", f"words read {got}, not a date")
    return " ".join(got)


def concert_not_yet(img: np.ndarray, fonts: TextFonts) -> bool:
    """True when the concert box shows its "?" (the scenario has not started: no countdown, no performance panel).
    Unsure unless that one glyph reads clearly: anything else in its box, a faded or blended "?", no "?" at all."""
    r = read_solid_number(img, fonts.concert_mark, CONCERT_MARK, "concert_in")
    if r.text != NOT_YET:
        raise Unsure("concert_in", f"mark read {r.text!r}")
    return True


def energy_percent(img: np.ndarray) -> int:
    bar = to_reference(img)[ENERGY_ROWS[0] : ENERGY_ROWS[1], ENERGY_COLS[0] : ENERGY_COLS[1]]
    sat = cv2.cvtColor(bar, cv2.COLOR_BGR2HSV)[:, :, 1].mean(axis=0)
    return round(float((sat > ENERGY_SATURATION).mean()) * 100)


def goal_race_turn(text: str, score: float) -> int | None:
    """The turn of the goal's race when it is one on a fixed turn (Make Debut 12; URA Finale Qualifier, Semifinal,
    Finals 74, 76, 78) and OCR read the goal line clearly (score >= GOAL_MIN_SCORE); None otherwise."""
    if score < GOAL_MIN_SCORE:
        return None
    if _MAKE_DEBUT.search(text or ""):
        return MAKE_DEBUT_TURN
    m = _FINALE_STAGE.search(text or "")
    if not m:
        return None
    word = m.group(1).lower()
    stage = max(FINALE_STAGE_TURNS, key=lambda s: difflib.SequenceMatcher(None, word, s).ratio())
    return FINALE_STAGE_TURNS[stage] if difflib.SequenceMatcher(None, word, stage).ratio() >= STAGE_MATCH else None


def turn_from(
    year: Year,
    date_turn: int | None,
    concert_in: int | None,
    concert_turns: tuple[int, ...],
    debut_left: int | None = None,
    goal_race: tuple[int, int] | None = None,
) -> int:
    """The turn from the date, the concert countdown and, when the date shows no month, the goal race on a fixed turn
    (`goal_race`: its turn and the turns left until it; `debut_left` is the same for Make Debut, turn 12). Every source
    there is must agree; none at all is Unsure."""
    from_concert = None
    if concert_in is not None and date_turn is not None:
        upcoming = [c for c in concert_turns if c >= date_turn]
        from_concert = upcoming[0] - concert_in if upcoming else None
    elif concert_in is not None and year == "junior":
        from_concert = concert_turns[0] - concert_in  # Pre-Debut shows no month; the first concert ends turn 24
    if goal_race is None and debut_left is not None:
        goal_race = (MAKE_DEBUT_TURN, debut_left)
    from_goal = goal_race[0] - goal_race[1] if goal_race is not None and date_turn is None else None
    said = {"date": date_turn, "concert countdown": from_concert, "goal race": from_goal}
    known = {k: v for k, v in said.items() if v is not None}
    if len(set(known.values())) > 1:
        raise Unsure("turn", ", ".join(f"{k} says {v}" for k, v in known.items()))
    if not known:
        raise Unsure("turn", "no month in the date, no concert countdown and no goal race on a fixed turn")
    return next(iter(known.values()))


GC_CONCERT_TURNS = (24, 36, 48, 60, 72)  # Grand Concert's concerts (= grand_concert/facts.py EXPECTED_CONCERTS)
CONCERT_TITLE: Box = (430, 125, 260, 85)  # the concert screen's "1st" / "2nd" / "3rd" / "4th" / "Grand" ...
CONCERT_TITLE_WORD: Box = (440, 190, 240, 70)  # ... and its second line, "Concert"
CONCERT_ORDINALS = ("1st", "2nd", "3rd", "4th", "grand")  # the n-th concert of the career (dev: 36 frames, 5 titles)
CONCERT_TITLE_SCORE = 0.9  # OCR read both title lines at least this clearly (dev: 0.99+)
INFIRMARY_BUTTON_ACTIVE = "infirmary_button"
INFIRMARY_GREYED = ("infirmary_off", "infirmary_off_summer")


def _year_of(turn: int) -> Year:
    return "junior" if turn <= 24 else "classic" if turn <= 48 else "senior"


def read_concert_turn(frame: Frame, ocr: Ocr, concert_turns: tuple[int, ...] = GC_CONCERT_TURNS) -> ConcertTurn:
    """The concert screen (R10a): the title ("2nd Concert", "Grand Concert") names which concert it is, so the turn is
    that concert's turn in `concert_turns`. The screen shows no stats, mood or date; there is no Infirmary button and
    the countdown is 0. Unsure (turn) when the title is unclear or names a concert the map doesn't have."""
    img = to_reference(frame.image)
    (word, w_score), (second, s_score) = ocr.read_texts_scored(img, [CONCERT_TITLE, CONCERT_TITLE_WORD])
    if min(w_score, s_score) < CONCERT_TITLE_SCORE or second.strip().lower() != "concert":
        raise Unsure("turn", f"concert title read {word!r} {second!r} ({w_score:.2f}, {s_score:.2f})")
    key = word.strip().lower()
    if key not in CONCERT_ORDINALS:
        raise Unsure("turn", f"concert title {word!r} is not a known concert")
    n = CONCERT_ORDINALS.index(key)
    if n >= len(concert_turns):
        raise Unsure("turn", f"the {word} concert isn't in the turn map {concert_turns}")
    return ConcertTurn(year=_year_of(concert_turns[n]), turn=concert_turns[n])


def infirmary_active(img: np.ndarray, lib: TemplateLibrary) -> bool:
    """True when the Infirmary button is the bright, usable one. The greyed buttons (templates with a brightness cap,
    so the active button never matches them) mean False. No button at all, or both greyed looks at once, is Unsure."""
    greyed = [lib.find(img, name) is not None for name in INFIRMARY_GREYED]
    if all(greyed):
        raise Unsure("infirmary", "both greyed Infirmary buttons match")
    if any(greyed):
        return False
    if lib.find(img, INFIRMARY_BUTTON_ACTIVE) is None:
        raise Unsure("infirmary", "no Infirmary button on the screen (neither the active nor a greyed one)")
    return True


@overload
def read_turn(
    frame: Frame,
    ocr: Ocr,
    lib: TemplateLibrary,
    concert_turns: tuple[int, ...] = ...,
    fonts: TextFonts | None = ...,
    screen: Literal["career_turn"] = ...,
) -> TurnState: ...
@overload
def read_turn(
    frame: Frame,
    ocr: Ocr,
    lib: TemplateLibrary,
    concert_turns: tuple[int, ...] = ...,
    fonts: TextFonts | None = ...,
    *,
    screen: Literal["concert"],
) -> ConcertTurn: ...
def read_turn(
    frame: Frame,
    ocr: Ocr,
    lib: TemplateLibrary,
    concert_turns: tuple[int, ...] = GC_CONCERT_TURNS,
    fonts: TextFonts | None = None,
    screen: Literal["career_turn", "concert"] = "career_turn",
) -> TurnState | ConcertTurn:
    if screen == "concert":
        return read_concert_turn(frame, ocr, concert_turns)
    return _read_career_turn(frame, ocr, lib, concert_turns, fonts)


def _read_career_turn(
    frame: Frame,
    ocr: Ocr,
    lib: TemplateLibrary,
    concert_turns: tuple[int, ...],
    fonts: TextFonts | None,
) -> TurnState:
    img = to_reference(frame.image)
    fonts = fonts or text_fonts()
    concerts = bool(concert_turns)  # M8: URA, Unity Cup and Trackblazer show no concert box and no performance panel
    texts: dict[str, int | Mood] = {}
    glyph_reads = (("goal_left", goal_glyphs), ("mood", mood_glyphs), ("concert_in", concert_glyphs))
    for key, read in glyph_reads if concerts else glyph_reads[:2]:
        with contextlib.suppress(Unsure):  # refused: OCR reads it
            texts[key] = read(img, fonts)
    date_text: str | None = None
    with contextlib.suppress(Unsure):  # refused: OCR reads it
        date_text = date_glyphs(img, fonts)
    not_yet = False  # the concert box shows "?": no countdown and no performance panel yet
    if concerts and "concert_in" not in texts:
        with contextlib.suppress(Unsure):  # refused: OCR reads the box, as before
            not_yet = concert_not_yet(img, fonts)
    no_perf = not_yet or not concerts
    numbers = [k for k in NUMBER_FONTS if not (no_perf and k in PERF)]
    glyphs: dict[str, str] = {}
    for key in numbers:
        with contextlib.suppress(Unsure):  # refused: OCR reads it
            src = without_grey_left_edge(img, TURN_BOXES[key]) if key in STATS else img
            glyphs[key] = read_solid_number(src, shipped_font(NUMBER_FONTS[key]), TURN_BOXES[key], key).text
    # The goal and what the glyphs refused (the date among them), in one OCR batch; then everything parsed in order.
    ocr_keys = [
        *(k for k in TEXT_BOXES if k in OCR_ALWAYS or (k == "date" and date_text is None)),
        *(k for k in ("goal_left", "concert_in", "mood") if k not in texts and not (no_perf and k == "concert_in")),
        *(k for k in numbers if k not in glyphs),
    ]
    reads = dict(zip(ocr_keys, ocr.read_texts_scored(img, [TURN_BOXES[k] for k in ocr_keys]), strict=True))

    def num(key: str, lo: int, hi: int, field: str | None = None) -> int:
        if key in glyphs:
            value = parse_number(glyphs[key], lo, hi)
            if value is None:
                raise Unsure(field or key, f"glyphs read {glyphs[key]!r}, not a number in {lo}..{hi}")
            return value
        return number_from(*reads[key], lo, hi, field or key).value

    if date_text is None:
        date_text = reads["date"][0]
    year, date_turn = parse_date(date_text)
    finale = _like(date_text, FINALE_DATE)
    if finale:
        date_text = FINALE_DATE
    if no_perf:
        concert_in: int | None = None
    elif "concert_in" in texts:
        concert_in = int(texts["concert_in"])
    else:
        concert_text, concert_score = reads["concert_in"]
        if finale and concert_score >= 0.9 and _like(concert_text, FINISHED):
            concert_in = None  # the Grand Concert is over: no countdown; the performance panel stays
        else:
            concert_in = parse_concert(concert_text) if concert_score >= 0.9 else None
            if concert_in is None:
                raise Unsure("concert_in", f"{concert_text!r} ({concert_score:.2f})")
    if "goal_left" in texts:
        goal_left: int | None = int(texts["goal_left"])
    else:
        goal_left = None if "GO" in reads["goal_left"][0].upper() else num("goal_left", 0, 72)  # "GOAL", or a bit of it
    mood = Mood(texts["mood"]) if "mood" in texts else parse_mood(reads["mood"][0])
    if mood is None:
        raise Unsure("mood")
    infirmary = infirmary_active(img, lib)
    stats = {s: num(s, 1, 2500) for s in STATS}
    caps = {s: num(f"{s}_cap", 1000, 2500) for s in STATS}
    for s in STATS:
        if stats[s] > caps[s]:
            raise Unsure(s, f"{stats[s]} above its cap {caps[s]}")
    goal_text, goal_score = reads["goal"]
    race_turn = goal_race_turn(goal_text, goal_score) if date_turn is None and goal_left is not None else None
    goal_race = (race_turn, goal_left) if race_turn is not None and goal_left is not None else None
    return TurnState(
        year=year,
        turn=turn_from(year, date_turn, concert_in, concert_turns, goal_race=goal_race),
        date_text=date_text,
        goal_text=goal_text,
        goal_turns_left=goal_left,
        goal_criteria=reads["goal_criteria"][0] if reads["goal_criteria"][1] >= CRITERIA_MIN_SCORE else None,
        energy=energy_percent(img),
        mood=mood,
        stats=stats,
        caps=caps,
        skill_pts=num("sp", 0, 9999, "skill_pts"),
        infirmary_active=infirmary,
        concert_in=concert_in,
        performance=None if no_perf else {p: num(p, 0, 400) for p in PERF},
    )
