"""Read the Career turn screen into a TurnState (raises Unsure; never guesses).

Boxes are reference pixels (1920x1080), measured on full-screen frames (tests/fixtures/screens/career_turn and dev-a).
"""

from __future__ import annotations

import difflib
import re

import cv2
import numpy as np

from umabot.core.state import PERF, STATS, Mood, TurnState, Year
from umabot.device.port import Frame
from umabot.perception.match.templates import TemplateLibrary, to_reference
from umabot.perception.ocr.rapid import Ocr, number_from
from umabot.perception.readers.base import Unsure

Box = tuple[int, int, int, int]
_STAT_X = {"speed": 305, "stamina": 400, "power": 495, "guts": 590, "wit": 685}  # left edge of each stat column
_PERF_Y = {"da": 300, "pa": 355, "vo": 410, "vi": 465, "co": 520}  # top of each performance row
TURN_BOXES: dict[str, Box] = {
    "date": (388, 36, 190, 20),
    "goal": (448, 74, 312, 24),
    "goal_left": (272, 52, 50, 46),
    "concert_in": (272, 124, 100, 30),  # the box's lower line: "16 turn(s)" or "after this turn"
    "mood": (705, 120, 95, 36),
    "sp": (760, 724, 70, 36),
    **{s: (x, 722, 58, 26) for s, x in _STAT_X.items()},
    **{f"{s}_cap": (x, 746, 58, 18) for s, x in _STAT_X.items()},
    **{p: (205, y, 48, 28) for p, y in _PERF_Y.items()},
}
ENERGY_ROWS = (130, 144)  # y range across the middle of the energy bar
ENERGY_COLS = (446, 678)  # x range of the bar's inside
ENERGY_SATURATION = 80  # a column whose mean HSV saturation is above this is filled (the empty part is grey)
_MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
_DATE = re.compile(r"(junior|classic|senior)\s*year\s*(.*)", re.IGNORECASE)


def parse_date(text: str) -> tuple[Year, int | None]:
    """('classic', 25) for "Classic Year Early Jan"; ('junior', None) for "Junior Year Pre-Debut"."""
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


def energy_percent(img: np.ndarray) -> int:
    bar = to_reference(img)[ENERGY_ROWS[0] : ENERGY_ROWS[1], ENERGY_COLS[0] : ENERGY_COLS[1]]
    sat = cv2.cvtColor(bar, cv2.COLOR_BGR2HSV)[:, :, 1].mean(axis=0)
    return round(float((sat > ENERGY_SATURATION).mean()) * 100)


def turn_from(year: Year, date_turn: int | None, concert_in: int | None, concert_turns: tuple[int, ...]) -> int:
    from_concert = None
    if concert_in is not None and date_turn is not None:
        upcoming = [c for c in concert_turns if c >= date_turn]
        from_concert = upcoming[0] - concert_in if upcoming else None
    elif concert_in is not None and year == "junior":
        from_concert = concert_turns[0] - concert_in  # Pre-Debut shows no month; the first concert ends turn 24
    if date_turn is not None and from_concert is not None and date_turn != from_concert:
        raise Unsure("turn", f"date says {date_turn}, concert countdown says {from_concert}")
    turn = date_turn if date_turn is not None else from_concert
    if turn is None:
        raise Unsure("turn", "no month in the date and no concert countdown")
    return turn


def read_turn(
    frame: Frame, ocr: Ocr, lib: TemplateLibrary, concert_turns: tuple[int, ...] = (24, 36, 48, 60, 72)
) -> TurnState:
    img = to_reference(frame.image)
    # Every box in one OCR batch (one recognition call per padded width), then parsed in the old order.
    reads = dict(zip(TURN_BOXES, ocr.read_texts_scored(img, list(TURN_BOXES.values())), strict=True))

    def num(key: str, lo: int, hi: int, field: str | None = None) -> int:
        return number_from(*reads[key], lo, hi, field or key).value

    date_text = reads["date"][0]
    year, date_turn = parse_date(date_text)
    concert_text, concert_score = reads["concert_in"]
    concert_in = parse_concert(concert_text) if concert_score >= 0.9 else None
    if concert_in is None:
        raise Unsure("concert_in", f"{concert_text!r} ({concert_score:.2f})")
    goal_left = None if "GOAL" in reads["goal_left"][0].upper() else num("goal_left", 0, 72)
    mood = parse_mood(reads["mood"][0])
    if mood is None:
        raise Unsure("mood")
    if lib.find(img, "infirmary_off") is None and lib.find(img, "infirmary_off_summer") is None:
        raise Unsure("infirmary", "the greyed Infirmary button isn't there (active button not catalogued yet)")
    stats = {s: num(s, 1, 2500) for s in STATS}
    caps = {s: num(f"{s}_cap", 1000, 2500) for s in STATS}
    for s in STATS:
        if stats[s] > caps[s]:
            raise Unsure(s, f"{stats[s]} above its cap {caps[s]}")
    return TurnState(
        year=year,
        turn=turn_from(year, date_turn, concert_in, concert_turns),
        date_text=date_text,
        goal_text=reads["goal"][0],
        goal_turns_left=goal_left,
        energy=energy_percent(img),
        mood=mood,
        stats=stats,
        caps=caps,
        skill_pts=num("sp", 0, 9999, "skill_pts"),
        infirmary_active=False,
        concert_in=concert_in,
        performance={p: num(p, 0, 400) for p in PERF},
    )
