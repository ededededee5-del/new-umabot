import contextlib
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pytest

from umabot.core.geometry import Rect, Viewport
from umabot.core.state import Mood
from umabot.device.port import Frame
from umabot.perception.match.templates import TemplateLibrary
from umabot.perception.ocr.rapid import Box, Ocr
from umabot.perception.readers.base import Unsure
from umabot.perception.readers.turn import energy_percent, parse_date, parse_mood, read_turn, turn_from

ROOT = Path(__file__).resolve().parents[2]
FS_TURN = ROOT / "tests" / "fixtures" / "screens" / "career_turn" / "fs-20261112-195119-792.png"
LIB = TemplateLibrary(ROOT / "assets" / "templates")
VP = Viewport(client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080))


def frame(img: np.ndarray) -> Frame:
    return Frame(image=img, t=1.0, viewport=VP)


def test_parse_date() -> None:
    assert parse_date("Classic Year Late Jun") == ("classic", 36)
    assert parse_date("Classic Year Early Jan") == ("classic", 25)
    assert parse_date("Junior Year Pre-Debut") == ("junior", None)
    with pytest.raises(Unsure):
        parse_date("Classic Year Jun")


@pytest.mark.parametrize(
    "text,mood",
    [
        ("GOOD", Mood.GOOD),
        ("G00D", Mood.GOOD),
        ("GREAT", Mood.GREAT),
        ("NORMAL", Mood.NORMAL),
        ("BAD", Mood.BAD),
        ("AWFUL", Mood.AWFUL),
    ],
)
def test_parse_mood(text: str, mood: Mood) -> None:
    assert parse_mood(text) is mood


def test_parse_mood_rejects_noise() -> None:
    assert parse_mood("Xq") is None


def test_turn_from_concert_countdown_in_pre_debut() -> None:
    assert turn_from("junior", None, 16, (24, 36, 48, 60, 72)) == 8


def test_turn_sources_must_agree() -> None:
    assert turn_from("classic", 25, 11, (24, 36, 48, 60, 72)) == 25
    with pytest.raises(Unsure, match="turn"):
        turn_from("classic", 25, 9, (24, 36, 48, 60, 72))


def test_energy_full_and_half() -> None:
    img = cv2.imread(str(FS_TURN))
    assert energy_percent(img) >= 95
    half = img.copy()
    half[124:150, 562:680] = 120  # grey out the right half of the bar
    assert 45 <= energy_percent(half) <= 55


@pytest.fixture(scope="module")
def ocr() -> Ocr:
    return Ocr()


@pytest.mark.slow
def test_reads_full_screen_turn(ocr: Ocr) -> None:
    s = read_turn(frame(cv2.imread(str(FS_TURN))), ocr, LIB)
    assert s.year == "junior" and s.turn == 8
    assert s.goal_text == "Run in Junior Make Debut" and s.goal_turns_left == 4
    assert s.stats == {"speed": 233, "stamina": 74, "power": 126, "guts": 132, "wit": 173}
    assert s.caps == {"speed": 1624, "stamina": 1300, "power": 1304, "guts": 1504, "wit": 1309}
    assert s.skill_pts == 191 and s.mood is Mood.GOOD and s.energy >= 95
    assert s.concert_in == 16 and s.performance == {"da": 10, "pa": 19, "vo": 23, "vi": 10, "co": 19}
    assert s.infirmary_active is False


class _OneBatchOcr(Ocr):
    """Real OCR that counts batch reads and refuses single-box reads (each is a separate engine call)."""

    def __init__(self) -> None:
        super().__init__()
        self.batches = 0

    def read_texts_scored(self, img: np.ndarray, boxes: Sequence[Box]) -> list[tuple[str, float]]:
        self.batches += 1
        return super().read_texts_scored(img, boxes)

    def read_scored(self, img: np.ndarray, box: Box | None) -> tuple[str, float]:
        raise AssertionError("single-box OCR call in a reader")

    def read_text(self, img: np.ndarray, box: Box | None = None, multiline: bool = False) -> str:
        raise AssertionError("single-box OCR call in a reader")


@pytest.mark.slow
def test_turn_read_is_one_ocr_batch() -> None:
    o = _OneBatchOcr()
    s = read_turn(frame(cv2.imread(str(FS_TURN))), o, LIB)
    assert o.batches == 1 and s.stats["speed"] == 233


TEXT_ANSWERS = {  # what OCR reads in the text boxes of FS_TURN
    "date": "Junior Year Pre-Debut",
    "goal": "Run in Junior Make Debut",
    "goal_left": "4",
    "concert_in": "16 turn(s)",
    "mood": "GOOD",
}


class ScriptedTurnOcr(Ocr):
    """No engine: each box reads as scripted (by box name); records the boxes of each batch."""

    def __init__(self, answers: dict[str, str]) -> None:
        super().__init__()
        self.answers = answers
        self.batches: list[list[str]] = []

    def read_texts_scored(self, img: np.ndarray, boxes: Sequence[Box]) -> list[tuple[str, float]]:
        from umabot.perception.readers.turn import TURN_BOXES

        names = [next(k for k, b in TURN_BOXES.items() if b == box) for box in boxes]
        self.batches.append(names)
        return [(self.answers.get(n, ""), 0.99 if n in self.answers else 0.0) for n in names]


def test_turn_numbers_come_from_glyphs() -> None:  # OCR only reads the goal (the date: glyphs, golden round 3)
    o = ScriptedTurnOcr(TEXT_ANSWERS)
    s = read_turn(frame(cv2.imread(str(FS_TURN))), o, LIB)
    assert o.batches == [["goal", "goal_criteria"]]
    assert s.stats == {"speed": 233, "stamina": 74, "power": 126, "guts": 132, "wit": 173}
    assert s.caps == {"speed": 1624, "stamina": 1300, "power": 1304, "guts": 1504, "wit": 1309}
    assert s.skill_pts == 191 and s.performance == {"da": 10, "pa": 19, "vo": 23, "vi": 10, "co": 19}


TURN_C = ROOT / "tests" / "fixtures" / "readers" / "turn"
WRONG_TEXTS = {"goal_left": "9", "concert_in": "9 turn(s)", "mood": "BAD"}  # what OCR must not be asked for


@pytest.mark.parametrize(
    "path,goal_left,concert_in,mood",
    [
        (FS_TURN, 4, 16, Mood.GOOD),
        (TURN_C / "golden-c-8710f9b38d05.png", 2, 6, Mood.GREAT),
        (TURN_C / "golden-c-6a7eb0a45e8e.png", 2, 0, Mood.GREAT),  # "after this turn"
        (TURN_C / "golden-b-7711fcbd06e4.png", 13, 1, Mood.GREAT),  # two digits from the panel's left edge
        (TURN_C / "golden-b-6a1713417569.png", 11, 11, Mood.GREAT),  # summer camp
    ],
)
def test_text_boxes_come_from_glyphs(path: Path, goal_left: int, concert_in: int, mood: Mood) -> None:
    from umabot.perception.readers.turn import concert_glyphs, goal_glyphs, mood_glyphs, text_fonts

    img, fonts = cv2.imread(str(path)), text_fonts()
    assert (goal_glyphs(img, fonts), concert_glyphs(img, fonts), mood_glyphs(img, fonts)) == (
        goal_left,
        concert_in,
        mood,
    )
    if path == FS_TURN:
        o = ScriptedTurnOcr({**TEXT_ANSWERS, **WRONG_TEXTS})
        s = read_turn(frame(img), o, LIB)
        assert (s.goal_turns_left, s.concert_in, s.mood) == (goal_left, concert_in, mood)
        assert o.batches == [["goal", "goal_criteria"]]


DATES = [  # (frame, its date line), every year word, both halves and Pre-Debut
    (FS_TURN, "Junior Year Pre-Debut"),
    (TURN_C / "golden-d-79e2c5a1b3f0.png", "Junior Year Pre-Debut"),
    (TURN_C / "golden-b-7711fcbd06e4.png", "Classic Year Early Jun"),
    (TURN_C / "golden-b-6a1713417569.png", "Classic Year Early Jul"),  # summer camp
    (TURN_C / "golden-c-8710f9b38d05.png", "Senior Year Late Sep"),
    (TURN_C / "golden-c-6a7eb0a45e8e.png", "Senior Year Late Dec"),
]


@pytest.mark.parametrize("path,text", DATES)
def test_the_date_comes_from_glyphs(path: Path, text: str) -> None:  # golden round 3, for latency: one OCR run less
    from umabot.perception.readers.turn import date_glyphs, text_fonts

    assert date_glyphs(cv2.imread(str(path)), text_fonts()) == text


def test_a_date_the_glyphs_refuse_is_read_by_ocr() -> None:  # a word not cut yet (e.g. a URA finale date)
    img = cv2.imread(str(FS_TURN)).copy()
    img[38:55, 480:545] = img[38:55, 479:480]  # "Pre-Debut" smeared over with the line's background beside it
    o = ScriptedTurnOcr(TEXT_ANSWERS)
    s = read_turn(frame(img), o, LIB)
    assert o.batches == [["date", "goal", "goal_criteria"]] and (s.year, s.turn) == ("junior", 8)


def _date_word(img: np.ndarray, k: int) -> tuple[int, int]:
    """Top-left of word `k` of the date line (reference px; `date_words` gives it on the line's region)."""
    from umabot.perception.ocr.glyphs import LIGHT_MARGIN, union_box
    from umabot.perception.readers.turn import DATE_LINE, date_words, text_fonts

    x, y, _, _ = union_box(date_words(img, text_fonts().date.ink)[1][k])
    return DATE_LINE[0] - LIGHT_MARGIN + x, DATE_LINE[1] - LIGHT_MARGIN + y


DATE_SWAPS = [  # (frame, word index, the words of its kind that could take its place)
    (TURN_C / "golden-c-8710f9b38d05.png", 3, "months"),  # "Sep" in "Senior Year Late Sep"
    (TURN_C / "golden-b-7711fcbd06e4.png", 3, "months"),  # "Jun" in "Classic Year Early Jun"
    (TURN_C / "golden-c-8710f9b38d05.png", 2, ("Early",)),  # "Late"
    (TURN_C / "golden-c-8710f9b38d05.png", 0, ("Junior", "Classic")),  # "Senior"
]


def _rivals(original: str, k: int, rivals: object) -> list[str]:
    from umabot.perception.readers.turn import MONTH_WORDS

    return [w for w in MONTH_WORDS if w != original.split()[k]] if rivals == "months" else list(rivals)  # type: ignore[call-overload]


@pytest.mark.parametrize("path,k,rivals", DATE_SWAPS)
def test_a_date_word_drawn_over_never_reads_as_the_original(path: Path, k: int, rivals: object) -> None:
    """Any other word of its kind (every variant) drawn over one word of the date, shifted up to 1 px, 75 % or fully
    opaque: Unsure or another date, never the original one. (At 50 % over a word still drawn in full, the original
    can still read: 10 of the 432 such pastes on these frames, e.g. a half "Jul" over "Jun". A real change of date fades
    the old word out as the new one comes in: the cross-fades below.)"""
    from umabot.perception.readers.turn import date_glyphs, text_fonts

    fonts = text_fonts()
    base = cv2.imread(str(path))
    original = date_glyphs(base, fonts)
    x, y = _date_word(base, k)
    for word in _rivals(original, k, rivals):
        for g in fonts.date.glyphs[word]:
            for dx, dy, alpha in SWAPS:
                if alpha < 0.75:
                    continue
                img = base.copy()
                _paste(img, g, x + g.dx + dx, y + g.dy + dy, alpha)
                with contextlib.suppress(Unsure):
                    assert date_glyphs(img, fonts) != original, (word, g.sources[0], dx, dy, alpha)


@pytest.mark.parametrize("path,k,rivals", DATE_SWAPS)
def test_a_date_word_cross_faded_never_reads_as_the_original(path: Path, k: int, rivals: object) -> None:
    """The date changing: the word's box blended between itself and another word of its kind (every variant, up to
    1 px off) at 50 % and 75 %: Unsure or another date, never the original one."""
    from umabot.perception.ocr.glyphs import LIGHT_MARGIN, union_box
    from umabot.perception.readers.turn import DATE_LINE, date_glyphs, date_words, text_fonts

    fonts = text_fonts()
    base = cv2.imread(str(path))
    original = date_glyphs(base, fonts)
    _, words = date_words(base, fonts.date.ink)
    bx, by, bw, bh = union_box(words[k])
    x0, y0 = DATE_LINE[0] - LIGHT_MARGIN + bx, DATE_LINE[1] - LIGHT_MARGIN + by
    box = (slice(y0 - 2, y0 + bh + 6), slice(x0 - 2, x0 + bw + 30))  # room for a longer word
    for word in _rivals(original, k, rivals):
        for g in fonts.date.glyphs[word]:
            for dx, dy, alpha in [(dx, dy, a) for dx in (-1, 0, 1) for dy in (-1, 0, 1) for a in (0.5, 0.75)]:
                other = base.copy()
                other[box] = 255  # the old word gone (the pill reads white on max_channel) ...
                _paste(other, g, x0 + g.dx + dx, y0 + g.dy + dy, 1.0)  # ... and the new one in its place
                img = base.copy()
                img[box] = ((1 - alpha) * base[box] + alpha * other[box]).astype(np.uint8)
                with contextlib.suppress(Unsure):
                    assert date_glyphs(img, fonts) != original, (word, g.sources[0], dx, dy, alpha)


@pytest.mark.parametrize("towards", [0, 255])
def test_a_fading_date_is_unsure(towards: int) -> None:  # the line drawn half way in: correlation alone can't tell
    from umabot.perception.readers.turn import date_glyphs, text_fonts

    img = cv2.imread(str(TURN_C / "golden-c-8710f9b38d05.png")).astype(np.float32)
    img[34:58, 386:580] = 0.5 * img[34:58, 386:580] + 0.5 * towards
    with pytest.raises(Unsure, match="date"):
        date_glyphs(img.astype(np.uint8), text_fonts())


def test_a_mood_the_glyphs_refuse_is_read_by_ocr() -> None:  # e.g. BAD, AWFUL: dev has shown neither yet
    img = cv2.imread(str(FS_TURN)).copy()
    img[127:146, 745:790] = img[127:146, 744:745]  # the word smeared over with the button colour beside it
    o = ScriptedTurnOcr(TEXT_ANSWERS)
    assert read_turn(frame(img), o, LIB).mood is Mood.GOOD
    assert o.batches == [["goal", "goal_criteria", "mood"]]


@pytest.mark.parametrize("value", ["4", "16"])
def test_a_concert_line_of_another_shape_is_unsure(value: str) -> None:  # the word gone: not "<n> turn(s)"
    from umabot.perception.readers.turn import concert_glyphs, text_fonts

    img = cv2.imread(str(FS_TURN)).copy()
    img[128:152, 300:370] = img[128:152, 371:372]
    with pytest.raises(Unsure, match="concert_in"):
        concert_glyphs(img, text_fonts())


def _paste(img: np.ndarray, g: Any, x: int, y: int, alpha: float) -> None:  # a glyph variant blended in at (x, y)
    h, w = g.mask.shape
    region = img[y : y + h, x : x + w]
    on = g.mask[: region.shape[0], : region.shape[1]].astype(bool)
    region[on] = (alpha * g.image[: region.shape[0], : region.shape[1]][on] + (1 - alpha) * region[on]).astype(np.uint8)


SWAPS = [(dx, dy, alpha) for dx in (-1, 0, 1) for dy in (-1, 0, 1) for alpha in (0.5, 0.75, 1.0)]


def test_a_swapped_turns_left_digit_never_reads_as_the_original() -> None:
    """Review Focus 3 for the new digit fonts: every other digit, every variant, pasted over the turns-left "4"
    (shifted up to 1 px, half or fully opaque) gives Unsure or another number, never 4."""
    from umabot.perception.ocr.glyphs import ink_parts, read_solid_number
    from umabot.perception.readers.turn import GOAL_DIGITS, text_fonts

    font, base = text_fonts().goal, cv2.imread(str(FS_TURN))
    x, y, _, _ = ink_parts(base, GOAL_DIGITS, font.ink)[0]
    for new in "012356789":
        for g in font.glyphs[new]:
            for dx, dy, alpha in SWAPS:
                img = base.copy()
                _paste(img, g, x + g.dx + dx, y + g.dy + dy, alpha)
                with contextlib.suppress(Unsure):
                    assert read_solid_number(img, font, GOAL_DIGITS, "goal_left").text != "4", (new, dx, dy, alpha)


def test_a_swapped_concert_digit_never_reads_as_the_original() -> None:
    """The same for the concert countdown: any other digit pasted over the 6 of "16 turn(s)" never reads 16."""
    from dataclasses import replace

    from umabot.perception.ocr.glyphs import char_at, ink_parts
    from umabot.perception.readers.turn import concert_words, text_fonts

    fonts = text_fonts()
    lt, words = concert_words(cv2.imread(str(FS_TURN)), fonts.concert_word.ink)
    font = replace(fonts.concert_digit, light=False)  # pasted on the light_text image the reader matches on
    x, y, w, h = words[1][0]
    for new in "012345789":
        for g in font.glyphs[new]:
            for dx, dy, alpha in SWAPS:
                img = lt.copy()
                _paste(img, g, x + g.dx + dx, y + g.dy + dy, alpha)
                with contextlib.suppress(Unsure, ValueError):
                    parts = ink_parts(img, (x - 4, y - 4, w + 8, h + 8), font.ink)
                    got = [char_at(img, font, p, "concert_in", "digit")[0].char for p in parts]
                    assert got != ["6"], (new, dx, dy, alpha)


FOUR_DIGITS = {  # golden-c (now dev): speed passed 1,000; round 2 read these stats by OCR (slow)
    "golden-c-6a7eb0a45e8e.png": (
        {"date": "Senior Year Late Dec", "goal_left": "2", "concert_in": "after this turn", "mood": "GREAT"},
        {"speed": 1164, "stamina": 332, "power": 512, "guts": 353, "wit": 493},
        611,
    ),
    "golden-c-8710f9b38d05.png": (
        {"date": "Senior Year Late Sep", "goal_left": "2", "concert_in": "6 turn(s)", "mood": "GREAT"},
        {"speed": 1023, "stamina": 319, "power": 452, "guts": 340, "wit": 470},
        465,
    ),
}


@pytest.mark.parametrize("name", sorted(FOUR_DIGITS))
def test_four_digit_stats_need_no_ocr(name: str) -> None:
    from umabot.perception.readers.turn import NUMBER_FONTS

    texts, stats, sp = FOUR_DIGITS[name]
    o = ScriptedTurnOcr({"goal": "Win the Grand Concert", **texts})
    s = read_turn(frame(cv2.imread(str(TURN_C / name))), o, LIB)
    assert not [n for b in o.batches for n in b if n in NUMBER_FONTS]  # no number went to OCR
    assert s.stats == stats and s.skill_pts == sp
    assert s.caps == {"speed": 1638, "stamina": 1300, "power": 1308, "guts": 1506, "wit": 1311}


# --- golden round 3: before the Grand Concert starts (turn 5) the concert box shows "?" and there is no performance
# panel. The turn then comes from the Make Debut goal, due on turn 12 (golden-d 79e2c5: turn 5, concert 19, goal 7).

EARLY = {  # golden-d (now dev), labels set by eye: turn 2 and turn 4
    "golden-d-2b7b6f6d7d8d.png": (2, 10, {"speed": 212, "stamina": 163, "power": 92, "guts": 131, "wit": 109}, 125),
    "golden-d-059f11cbb8e2.png": (4, 8, {"speed": 217, "stamina": 173, "power": 92, "guts": 137, "wit": 119}, 139),
}
PRE_DEBUT = {"date": "Junior Year Pre-Debut", "goal": "Run in Junior Make Debut", "mood": "NORMAL"}
CT = (24, 36, 48, 60, 72)


@pytest.mark.parametrize("name", sorted(EARLY))
def test_before_the_concert_starts_there_is_no_countdown_and_no_performance(name: str) -> None:
    turn, goal_left, stats, sp = EARLY[name]
    o = ScriptedTurnOcr(PRE_DEBUT)
    s = read_turn(frame(cv2.imread(str(TURN_C / name))), o, LIB)
    assert (s.turn, s.concert_in, s.performance) == (turn, None, None)
    assert (s.goal_turns_left, s.mood) == (goal_left, Mood.NORMAL)
    assert s.stats == stats and s.skill_pts == sp
    assert s.caps == {"speed": 1620, "stamina": 1320, "power": 1300, "guts": 1504, "wit": 1309}
    assert o.batches == [["goal", "goal_criteria"]]  # no concert box, no performance; the date and NORMAL by glyphs


def test_the_concert_mark_is_read_by_a_glyph() -> None:
    from umabot.perception.readers.turn import concert_not_yet, text_fonts

    fonts = text_fonts()
    assert concert_not_yet(cv2.imread(str(TURN_C / "golden-d-2b7b6f6d7d8d.png")), fonts)
    for countdown in (FS_TURN, TURN_C / "golden-d-79e2c5a1b3f0.png", TURN_C / "golden-c-6a7eb0a45e8e.png"):
        with pytest.raises(Unsure, match="concert_in"):
            concert_not_yet(cv2.imread(str(countdown)), fonts)


def test_turn_from_the_make_debut_goal() -> None:
    assert turn_from("junior", None, None, CT, debut_left=10) == 2
    assert turn_from("junior", None, 19, CT, debut_left=7) == 5  # golden-d 79e2c5: both sources agree
    assert turn_from("junior", None, 16, CT, debut_left=4) == 8  # FS_TURN
    with pytest.raises(Unsure, match="turn"):
        turn_from("junior", None, 16, CT, debut_left=5)
    with pytest.raises(Unsure, match="turn"):
        turn_from("junior", None, None, CT)


def test_without_the_make_debut_goal_an_early_turn_is_unsure() -> None:  # nothing else says which turn it is
    img = cv2.imread(str(TURN_C / "golden-d-2b7b6f6d7d8d.png"))
    with pytest.raises(Unsure, match="turn"):
        read_turn(frame(img), ScriptedTurnOcr({**PRE_DEBUT, "goal": "Win the Grand Concert"}), LIB)


Q_BOX = (262, 112, 124, 48)  # the concert box, "?" or countdown


@pytest.mark.parametrize("alpha", [0.15, 0.25, 0.5, 0.75])
def test_a_countdown_blended_over_the_mark_is_never_read_as_no_countdown(alpha: float) -> None:
    """A "?" that can't be told from a cross-fade with the countdown box is Unsure, never 'no countdown'."""
    from umabot.perception.readers.turn import concert_not_yet, text_fonts

    img = cv2.imread(str(TURN_C / "golden-d-2b7b6f6d7d8d.png")).astype(np.float32)
    other = cv2.imread(str(TURN_C / "golden-d-79e2c5a1b3f0.png")).astype(np.float32)
    x, y, w, h = Q_BOX
    img[y : y + h, x : x + w] = (1 - alpha) * img[y : y + h, x : x + w] + alpha * other[y : y + h, x : x + w]
    mixed = img.astype(np.uint8)
    with pytest.raises(Unsure, match="concert_in"):
        concert_not_yet(mixed, text_fonts())
    with pytest.raises(Unsure):
        read_turn(frame(mixed), ScriptedTurnOcr(PRE_DEBUT), LIB)


@pytest.mark.parametrize("towards", [0, 255])
def test_a_fading_mark_is_unsure(towards: int) -> None:  # the box drawn half way in (or out) over black or white
    from umabot.perception.readers.turn import concert_not_yet, text_fonts

    img = cv2.imread(str(TURN_C / "golden-d-2b7b6f6d7d8d.png")).astype(np.float32)
    x, y, w, h = Q_BOX
    img[y : y + h, x : x + w] = 0.5 * img[y : y + h, x : x + w] + 0.5 * towards
    with pytest.raises(Unsure, match="concert_in"):
        concert_not_yet(img.astype(np.uint8), text_fonts())


def test_a_digit_pasted_beside_the_mark_is_unsure() -> None:  # stray ink in the mark's box: not the plain "?"
    from umabot.perception.readers.turn import concert_not_yet, text_fonts

    img = cv2.imread(str(TURN_C / "golden-d-2b7b6f6d7d8d.png"))
    img[124:142, 330:338] = (120, 60, 90)  # a dark purple stroke right of the "?"
    with pytest.raises(Unsure, match="concert_in"):
        concert_not_yet(img, text_fonts())


def test_a_number_the_glyphs_refuse_is_read_by_ocr() -> None:  # e.g. a cap with an 8: no '8' cut for caps yet
    img = cv2.imread(str(FS_TURN)).copy()
    img[730:742, 330:342] = img[730:742, 329:330]  # smudge the middle 3 of "233"
    o = ScriptedTurnOcr({**TEXT_ANSWERS, "speed": "238"})
    s = read_turn(frame(img), o, LIB)
    assert o.batches == [["goal", "goal_criteria", "speed"]] and s.stats["speed"] == 238


def test_a_number_neither_can_read_is_unsure() -> None:
    img = cv2.imread(str(FS_TURN)).copy()
    img[722:748, 305:363] = 255
    with pytest.raises(Unsure, match="speed"):
        read_turn(frame(img), ScriptedTurnOcr(TEXT_ANSWERS), LIB)


@pytest.mark.slow
def test_painted_stat_is_unsure(ocr: Ocr) -> None:
    img = cv2.imread(str(FS_TURN)).copy()
    img[722:748, 305:363] = 255
    with pytest.raises(Unsure, match="speed"):
        read_turn(frame(img), ocr, LIB)


@pytest.mark.slow
def test_missing_greyed_infirmary_is_unsure(ocr: Ocr) -> None:
    img = cv2.imread(str(FS_TURN)).copy()
    img[930:990, 300:400] = (40, 180, 240)  # an active-looking button
    with pytest.raises(Unsure, match="infirmary"):
        read_turn(frame(img), ocr, LIB)


@pytest.mark.parametrize(
    "text,n", [("16 turn(s)", 16), ("7 turn(s)", 7), ("after this turn", 0), ("afer this turn", 0)]
)
def test_parse_concert_line(text: str, n: int) -> None:
    from umabot.perception.readers.turn import parse_concert

    assert parse_concert(text) == n


@pytest.mark.parametrize("text", ["turn(s)", "", "7a turn(s)"])
def test_parse_concert_line_rejects(text: str) -> None:  # the count is mid-animation: unsure, not 0
    from umabot.perception.readers.turn import parse_concert

    assert parse_concert(text) is None


DATASETS = ROOT / "datasets"
TURN_FIELDS = ("speed", "stamina", "power", "guts", "wit", "sp", "turn", "concert_in", "goal_left", "mood")


def _labelled_turns():  # type: ignore[no-untyped-def]
    if not (DATASETS / "sessions.json").exists():
        return []
    from umabot.perception.dataset import Dataset

    ds = Dataset(DATASETS)
    return [r for r in ds.frames(split="dev", screen="career_turn") if "speed" in r.fields]


@pytest.mark.slow
@pytest.mark.parametrize("rec", _labelled_turns(), ids=lambda r: r.id[:12])
def test_dev_turn_frames_match_their_labels(ocr: Ocr, rec) -> None:  # type: ignore[no-untyped-def]
    from umabot.perception.dataset import Dataset

    s = read_turn(frame(Dataset(DATASETS).image(rec.id)), ocr, LIB)
    got = {
        **s.stats,
        "sp": s.skill_pts,
        "turn": s.turn,
        "concert_in": s.concert_in,
        "goal_left": s.goal_turns_left,
        "mood": s.mood.name,
    }
    assert {k: got[k] for k in TURN_FIELDS} == {k: rec.fields[k] for k in TURN_FIELDS}


@pytest.mark.slow
def test_reads_summer_camp_turn(ocr: Ocr) -> None:  # 3 buttons in the bottom row: Infirmary sits further right
    img = cv2.imread(str(ROOT / "tests" / "fixtures" / "readers" / "turn" / "golden-b-6a1713417569.png"))
    s = read_turn(frame(img), ocr, LIB)
    assert s.stats == {"speed": 538, "stamina": 178, "power": 285, "guts": 226, "wit": 313}
    assert (s.skill_pts, s.turn, s.concert_in, s.goal_turns_left, s.mood) == (471, 37, 11, 11, Mood.GREAT)
    assert s.infirmary_active is False


# --- URA Finale turns (dev-d, the owner's Maruzensky career; seen again on golden-e/f): the date line says "Finale
# Underway" (no month) and the concert box FINISHED; stats, caps, skill points, mood, turns left and performance are
# all on screen. The turn comes from the goal race: master.mdb `single_mode_route_race` has the URA Finale Qualifier,
# Semifinal and Finals on turns 74, 76 and 78 for every trainee (ruling in the M2 ledger), so turn = race turn - turns
# left, as Make Debut (turn 12) does before the debut. Labels set by eye on the five dev-d frames.

FINALE_CAPS = {"speed": 1638, "stamina": 1300, "power": 1308, "guts": 1506, "wit": 1311}
FINALE = {  # fixture: (the goal line as RapidOCR read it, turn, stats, skill points, performance)
    "dev-d-57e0f4c3b94e.png": (
        "Place Tst in ORA Finale Quallfier",
        73,
        {"speed": 1208, "stamina": 361, "power": 535, "guts": 380, "wit": 498},
        664,
        {"da": 142, "pa": 98, "vo": 147, "vi": 156, "co": 144},
    ),
    "dev-d-ecb9de25aad7.png": (
        "Place Tst in ORA Finale Semifinal",
        75,
        {"speed": 1214, "stamina": 373, "power": 547, "guts": 392, "wit": 510},
        212,
        {"da": 142, "pa": 98, "vo": 147, "vi": 156, "co": 144},
    ),
    "dev-d-702b10e09db8.png": (
        "Place Tst in ORA Finale Finals",
        77,
        {"speed": 1220, "stamina": 401, "power": 559, "guts": 414, "wit": 522},
        298,
        {"da": 142, "pa": 118, "vo": 147, "vi": 156, "co": 144},
    ),
}
FINALE_TEXTS = {"date": "Finale Underway", "concert_in": "FINISHED"}  # what OCR reads there (0.98, 1.0)
# The speed glyphs refuse 702b10's "1220" (a 2x12 blob of the rank badge touches the box edge): OCR reads it.
FINALE_OCR_NUMBERS = {"dev-d-702b10e09db8.png": {"speed": "1220"}}


@pytest.mark.parametrize("name", sorted(FINALE))
def test_a_finale_turn_reads(name: str) -> None:
    goal, turn, stats, sp, perf = FINALE[name]
    texts = {**FINALE_TEXTS, "goal": goal, **FINALE_OCR_NUMBERS.get(name, {})}
    s = read_turn(frame(cv2.imread(str(TURN_C / name))), ScriptedTurnOcr(texts), LIB)
    assert (s.year, s.turn, s.date_text, s.concert_in, s.goal_turns_left, s.mood) == (
        "senior",
        turn,
        "Finale Underway",
        None,
        1,
        Mood.GREAT,
    )
    assert s.stats == stats and s.caps == FINALE_CAPS and s.skill_pts == sp and s.performance == perf


def test_the_finale_turn_comes_from_its_goal_race() -> None:
    from umabot.perception.readers.turn import goal_race_turn

    assert goal_race_turn("Place 1st in URA Finale Qualifier", 0.99) == 74
    assert goal_race_turn("Place Tst in ORA Finale Semifinal", 0.97) == 76
    assert goal_race_turn("Place Tst in ORA Finale Finals", 0.96) == 78
    assert goal_race_turn("Run in Junior Make Debut", 0.99) == 12
    assert goal_race_turn("Place 1st in URA Finale Qualifier", 0.6) is None  # not read clearly
    assert goal_race_turn("Place top 3 in Kikuka Sho", 0.99) is None  # a race on no fixed turn
    assert turn_from("senior", None, None, CT, goal_race=(74, 1)) == 73


def test_a_finale_turn_whose_goal_names_no_finale_race_is_unsure() -> None:  # no month, no countdown: nothing else
    img = cv2.imread(str(TURN_C / "dev-d-57e0f4c3b94e.png"))
    with pytest.raises(Unsure, match="turn"):
        read_turn(frame(img), ScriptedTurnOcr({**FINALE_TEXTS, "goal": "Place 1st in Arima Kinen"}), LIB)


def test_finished_with_a_month_in_the_date_is_unsure() -> None:  # FINISHED belongs with "Finale Underway" only
    img = cv2.imread(str(TURN_C / "dev-d-57e0f4c3b94e.png"))
    texts = {"date": "Senior Year Late Dec", "concert_in": "FINISHED", "goal": FINALE["dev-d-57e0f4c3b94e.png"][0]}
    with pytest.raises(Unsure, match="concert_in"):
        read_turn(frame(img), ScriptedTurnOcr(texts), LIB)


@pytest.mark.slow
@pytest.mark.parametrize("name", sorted(FINALE))
def test_a_finale_turn_reads_with_real_ocr(ocr: Ocr, name: str) -> None:
    _, turn, stats, sp, perf = FINALE[name]
    s = read_turn(frame(cv2.imread(str(TURN_C / name))), ocr, LIB)
    assert (s.turn, s.concert_in, s.stats, s.skill_pts, s.performance) == (turn, None, stats, sp, perf)


# --- Task 8 (M4.1): active Infirmary, the concert screen, the "GO" box --------------------------------------------


@pytest.mark.slow
@pytest.mark.parametrize("name", ["golden-b-f1769bdd4566.png", "golden-b-7711fcbd06e4.png"])
def test_active_infirmary_read(ocr: Ocr, name: str) -> None:  # the bright, usable button
    assert read_turn(frame(cv2.imread(str(TURN_C / name))), ocr, LIB).infirmary_active is True


@pytest.mark.slow
def test_greyed_infirmary_reads_inactive(ocr: Ocr) -> None:
    assert read_turn(frame(cv2.imread(str(FS_TURN))), ocr, LIB).infirmary_active is False


def test_neither_infirmary_button_is_unsure(ocr: Ocr) -> None:
    img = cv2.imread(str(FS_TURN)).copy()
    img[900:1020, 270:480] = img[890:891, 270:480]  # the button region smeared with the row above it
    with pytest.raises(Unsure, match="infirmary"):
        read_turn(frame(img), ScriptedTurnOcr(TEXT_ANSWERS), LIB)


CONCERT_FRAMES = [  # (frame, the turn its title names): "1st" 24 ... "Grand" 72 (the dev concert screens, read by eye)
    ("dev-a-d70ff2017956.png", 24),
    ("golden-c-7e2a77bd8a6a.png", 72),
]


@pytest.mark.slow
@pytest.mark.parametrize(("name", "turn"), CONCERT_FRAMES)
def test_concert_turn_reads_zero(ocr: Ocr, name: str, turn: int) -> None:
    s = read_turn(frame(cv2.imread(str(TURN_C / name))), ocr, LIB, screen="concert")
    assert s.concert_in == 0 and s.turn == turn and s.infirmary_active is False


@pytest.mark.slow
def test_concert_turn_not_in_map_is_unsure(ocr: Ocr) -> None:
    with pytest.raises(Unsure, match="turn"):
        read_turn(
            frame(cv2.imread(str(TURN_C / "golden-c-7e2a77bd8a6a.png"))),
            ocr,
            LIB,
            concert_turns=(24, 36),
            screen="concert",
        )


def test_concert_title_read_poorly_is_unsure() -> None:
    o = ScriptedConcertOcr({"1st": 0.5})
    with pytest.raises(Unsure, match="turn"):
        read_turn(frame(cv2.imread(str(TURN_C / CONCERT_FRAMES[0][0]))), o, LIB, screen="concert")


def test_concert_screen_without_the_concert_word_is_unsure() -> None:
    o = ScriptedConcertOcr({"1st": 0.99}, second="Lessons")
    with pytest.raises(Unsure, match="turn"):
        read_turn(frame(cv2.imread(str(TURN_C / CONCERT_FRAMES[0][0]))), o, LIB, screen="concert")


class ScriptedConcertOcr(Ocr):
    """No engine: the concert title reads `first` (a dict word -> score) and its second line `second`."""

    def __init__(self, first: dict[str, float], second: str = "Concert") -> None:
        super().__init__()
        (self.word, self.score), self.second = next(iter(first.items())), second

    def read_texts_scored(self, img: np.ndarray, boxes: Sequence[Box]) -> list[tuple[str, float]]:
        return [(self.word, self.score), (self.second, 0.99)][: len(boxes)]


@pytest.mark.parametrize("text", ["GO", "GOAL", "GO!", "goal!"])
def test_a_go_box_is_no_number(
    text: str,
) -> None:  # race day / goal turn: the turns-left box says GOAL (or a bit of it)
    img = cv2.imread(str(FS_TURN)).copy()
    img[56:102, 266:326] = img[56:57, 262:263]  # the digits gone: glyphs refuse, OCR reads the box
    s = read_turn(frame(img), ScriptedTurnOcr({**TEXT_ANSWERS, "goal_left": text}), LIB)
    assert s.goal_turns_left is None


def test_a_scenario_without_concerts_reads_no_concert_box() -> None:  # M8: URA, Unity Cup, Trackblazer
    # A Pre-Debut frame: the turn comes from the Make Debut goal (turn 12, 4 turns left), not the concert countdown
    o = ScriptedTurnOcr({k: v for k, v in TEXT_ANSWERS.items() if k != "concert_in"})
    s = read_turn(frame(cv2.imread(str(FS_TURN))), o, LIB, concert_turns=())
    assert s.turn == 8 and s.concert_in is None and s.performance is None
    assert o.batches == [["goal", "goal_criteria"]]
    assert s.stats == {"speed": 233, "stamina": 74, "power": 126, "guts": 132, "wit": 173}


UG8 = ROOT / "tests" / "fixtures" / "screens" / "career_turn" / "live-20261120-071216-ug8.png"


def test_a_grey_grade_badge_at_a_stat_boxs_left_edge_is_left_out() -> None:
    # live 2026-11-20 07:12: Speed 1280 (gold) beside a "UG8" grade badge; the badge's grey 8 reaches 2 px into the
    # box, the glyphs refused ("a 2x11 blob touches the box edge"), OCR read 0.88 and the career stopped
    from umabot.perception.ocr.glyphs import read_solid_number, shipped_font
    from umabot.perception.readers.turn import TURN_BOXES, without_grey_left_edge

    img = cv2.imread(str(UG8))
    box = TURN_BOXES["speed"]
    assert read_solid_number(without_grey_left_edge(img, box), shipped_font("turn_stat"), box, "speed").text == "1280"


def test_coloured_ink_at_the_left_edge_is_never_blanked() -> None:
    # a digit's sliver at the box's edge is coloured: the cleanup leaves it, so the glyph reader decides as before
    from umabot.perception.ocr.glyphs import read_solid_number, shipped_font
    from umabot.perception.readers.turn import TURN_BOXES, without_grey_left_edge

    img = cv2.imread(str(UG8))
    x, y, w, h = TURN_BOXES["speed"]
    font = shipped_font("turn_stat")
    for dx in range(6, 30):  # the box's left edge walks across the digits of "1280"
        box = (x + dx, y, w - dx, h)
        cleaned = without_grey_left_edge(img, box)
        assert np.array_equal(cleaned, img)  # only the badge's grey is ever blanked, and it's left of these boxes

        def outcome(src: np.ndarray, b: tuple[int, int, int, int] = box) -> str:
            try:
                return read_solid_number(src, font, b, "speed").text
            except Unsure as e:
                return f"unsure: {e}"

        assert outcome(cleaned) == outcome(img)
