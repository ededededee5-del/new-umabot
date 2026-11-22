"""The Grand Concert Lessons reader and its Learn confirm (M4.2, R2), on real recorded frames.

Expected values are what the frames show (checked by eye on full-size crops), not what the reader printed.
`tests/fixtures/readers/lessons/` and `.../lesson_confirm/` hold PNG copies of labelled dev frames (README).
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import cv2
import numpy as np
import pytest

from umabot.core.geometry import Rect, Viewport
from umabot.core.state import PERF, LessonsRead
from umabot.device.port import Frame
from umabot.perception.match.templates import TemplateLibrary
from umabot.perception.ocr.rapid import Ocr
from umabot.perception.readers.base import Unsure
from umabot.perception.readers.lessons import (
    CARD_Y,
    Known,
    _learnable,
    gc_catalogue,
    match_known,
    read_lesson_confirm,
    read_lessons,
    same_lesson,
)

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures"
LESSONS = FIX / "readers" / "lessons"
CONFIRM = FIX / "readers" / "lesson_confirm"
LIB = TemplateLibrary(ROOT / "assets" / "templates")
VP = Viewport(client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080))


def fx(path: Path) -> Frame:
    img = cv2.imread(str(path))
    assert img is not None, path
    return Frame(image=img, t=1.0, viewport=VP)


def pts(da: int, pa: int, vo: int, vi: int, co: int) -> dict[str, int]:
    return dict(zip(PERF, (da, pa, vo, vi, co), strict=True))


# name, kind, cost (Da Pa Vo Vi Co), learnable, words the effect must hold
Card = tuple[str, str, tuple[int, int, int, int, int], bool, tuple[str, ...]]
CASES: dict[str, tuple[dict[str, int], tuple[Card, Card, Card]]] = {
    # the owner's real full-screen setup; three techniques, all learnable
    "../../screens/lessons/fs-20261112-195207-831.png": (
        pts(10, 19, 23, 10, 19),
        (
            ("Dance Step Basics", "stat", (10, 0, 0, 0, 0), True, ("Speed", "5")),
            ("Group Lesson Basics", "hint", (0, 15, 0, 0, 0), True, ("Skill Hint", "Front Runner")),
            ("Composure Training Basics", "stat", (0, 0, 0, 0, 10), True, ("Wit", "5")),
        ),
    ),
    # three-digit totals, an energy technique
    "dev-d-54bb0aba32e1.png": (
        pts(142, 118, 147, 174, 144),
        (
            ("Dance Step Advanced Class", "stat", (24, 0, 0, 0, 0), True, ("Speed", "12")),
            ("Facial-Slimming Massage", "energy", (25, 0, 0, 0, 0), True, ("Energy", "20")),
            ("Composure Training Advanced Class", "stat", (0, 0, 0, 0, 24), True, ("Wit", "12")),
        ),
    ),
    # a two-stat technique: two short effect lines in one box
    "dev-d-c8b3def58c13.png": (
        pts(142, 118, 147, 174, 120),
        (
            ("Facial-Slimming Massage", "energy", (0, 0, 25, 0, 0), True, ("Energy", "20")),
            ("Group Lesson Advanced", "hint", (0, 30, 0, 0, 0), True, ("Skill Hint", "Mile")),
            ("Yoga Intermediate Class", "stat", (0, 14, 10, 0, 0), True, ("Stamina", "Skill Pts")),
        ),
    ),
    # cards 2 and 3 greyed: Vocal 7 is short of both
    "dev-d-e0c13fcd235d.png": (
        pts(132, 30, 7, 28, 96),
        (
            ("Audience Involvement Advanced Class", "stat", (0, 24, 0, 0, 0), True, ("Stamina", "12")),
            ("Group Lesson Advanced", "hint", (0, 0, 30, 0, 0), False, ("Skill Hint", "Long")),
            ("Vocal Expression Intermediate Class", "stat", (0, 12, 12, 0, 0), False, ("Stamina", "Power")),
        ),
    ),
    # three songs, none affordable
    "dev-a-198d8963160d.png": (
        pts(18, 26, 23, 10, 19),
        (
            ("Full Speed Ahead! Umadol Power☆", "song", (32, 0, 0, 12, 0), False, ("Speed",)),
            ("Zero Is Where the Center Stands!", "song", (21, 0, 0, 21, 0), False, ("Speed",)),
            ("Ring Ring Diary", "song", (0, 21, 0, 21, 0), False, ("Stamina",)),
        ),
    ),
    # two songs learnable, the third short of Passion
    "golden-b-0223f81048b4.png": (
        pts(54, 35, 86, 91, 69),
        (
            ("Run for Our Dream!", "song", (0, 21, 0, 21, 0), True, ("Skill Pt",)),
            ("Believe in Miracles!", "song", (0, 21, 0, 0, 21), True, ("Wit",)),
            ("Hoppity Sunny Days♪", "song", (0, 42, 21, 0, 0), False, ("Stamina",)),
        ),
    ),
    # every "Learnable!" caught mid-shimmer (template 0.50-0.52)
    "golden-b-74ecd6027777.png": (
        pts(43, 30, 67, 38, 39),
        (
            ("Audience Involvement Intermediate Class", "stat", (0, 16, 0, 0, 0), True, ("Stamina", "8")),
            ("Composure Training Intermediate Class", "stat", (0, 0, 0, 0, 16), True, ("Wit", "8")),
            ("Group Lesson Intermediate", "hint", (25, 0, 0, 0, 0), True, ("Skill Hint", "Long")),
        ),
    ),
    # card 1 unaffordable (Passion 14 < 16) but not greyed over: only its tag and cost row change
    "golden-b-6cc3fa789449.png": (
        pts(73, 14, 86, 70, 69),
        (
            ("Audience Involvement Intermediate Class", "stat", (0, 16, 0, 0, 0), False, ("Stamina", "8")),
            ("Group Lesson Basics", "hint", (15, 0, 0, 0, 0), True, ("Skill Hint", "Front Runner")),
            ("Visuals Research Basics", "stat", (6, 0, 0, 10, 0), True, ("Guts", "Skill Pts")),
        ),
    ),
    # the +10% friendship song (its second effect wraps onto two lines)
    "golden-c-b858f11c1b22.png": (
        pts(142, 88, 80, 72, 112),
        (
            ("Hoppity Sunny Days♪", "song", (0, 42, 21, 0, 0), True, ("Stamina",)),
            ("Precious Treasure Box", "song", (42, 0, 0, 26, 0), True, ("Speed", "26")),
            ("Ring Ring Diary", "song", (0, 21, 0, 21, 0), True, ("Stamina",)),
        ),
    ),
    # Live 2026-11-22 (laptop, Kitasan turn 11): every total plain, but Da '23' read at 0.88, under the number bar three
    # looks running; the run paused. The totals are checked by every card's Learnable! and by the Learn confirm.
    "laptop-20261122-045343.png": (
        pts(23, 30, 10, 21, 10),
        (
            ("Getaway! Fallin' Love", "song", (21, 0, 0, 21, 0), True, ("Guts",)),
            ("Full Speed Ahead! Umadol Power☆", "song", (32, 0, 0, 12, 0), False, ("Speed",)),
            ("Go This Way", "song", (0, 0, 21, 0, 21), False, ("Power",)),
        ),
    ),
    # live 2026-11-22 (laptop, Meisho Doto): card 3's Vo '25' on its pink tile read at 0.74, under the cut 0.8: paused
    "laptop-20261122-121930.png": (
        pts(34, 14, 7, 12, 21),
        (
            ("Vocal Training Intermediate Class", "stat", (0, 0, 16, 0, 0), False, ("Power",)),
            ("Makeup Intermediate Class", "stat", (0, 0, 0, 16, 0), False, ("Guts",)),
            ("Group Lesson Intermediate", "hint", (0, 0, 25, 0, 0), False, ("Skill Hint",)),
        ),
    ),
}
# Frames the reader must refuse: cards fading in, cards dimmed under an incoming dialog, a confirm fading out
REFUSED = ["dev-a-adf16619b1a8.png", "golden-c-9b9c5feb83ad.png", "golden-c-49ad37f2e61d.png"]


def check(read: LessonsRead, points: dict[str, int], cards: tuple[Card, Card, Card]) -> None:
    assert read.points == points
    for got, (name, kind, cost, learnable, words) in zip(read.cards, cards, strict=True):
        assert (got.name, got.kind, got.learnable) == (name, kind, learnable), got
        assert got.cost == pts(*cost), got
        for w in words:
            assert w.lower() in got.effect.lower(), (got.name, got.effect, w)


@pytest.mark.slow
@pytest.mark.parametrize("name", sorted(CASES))
def test_reads_the_lessons_screen(name: str) -> None:
    points, cards = CASES[name]
    check(read_lessons(fx(LESSONS / name), Ocr(), LIB), points, cards)


@pytest.mark.slow
@pytest.mark.parametrize("name", REFUSED)
def test_a_moving_lessons_screen_is_refused(name: str) -> None:
    with pytest.raises(Unsure, match=r"lessons|points|cost"):
        read_lessons(fx(LESSONS / name), Ocr(), LIB)


CONFIRMS = {
    "../../dialogs/lesson_confirm/dev-a-c9006a449de8.png": ("Dance Step Basics", pts(18, 26, 23, 10, 19)),
    "dev-d-eadb6e7e45e8.png": ("Composure Training Advanced Class", pts(142, 118, 147, 174, 120)),
    "dev-a-4aa9a49f7f93.png": ("Full Speed Ahead! Umadol Power☆", pts(32, 37, 44, 15, 29)),  # a song
    "golden-b-ca5197fb0567.png": ("Relaxing Body Massage", pts(43, 30, 67, 38, 39)),  # an energy lesson
}


@pytest.mark.slow
@pytest.mark.parametrize("name", sorted(CONFIRMS))
def test_reads_the_learn_confirm(name: str) -> None:
    title, left = CONFIRMS[name]
    read = read_lesson_confirm(fx(CONFIRM / name), Ocr(), LIB)
    assert same_lesson(read.name, title), read.name
    assert read.points_left == left


@pytest.mark.slow
def test_a_confirm_still_sliding_in_is_refused() -> None:  # dev-a ee5b9c3abc43: Learn at y 997, not 983
    with pytest.raises(Unsure, match="lesson_confirm"):
        read_lesson_confirm(fx(CONFIRM / "dev-a-ee5b9c3abc43.png"), Ocr(), LIB)


@pytest.mark.slow
def test_a_recorded_purchase_adds_up() -> None:
    """dev-d, the owner's career end: Lessons (54bb0aba32e1) -> Learn Composure Training Advanced Class (eadb6e7e45e8)
    -> Lessons again (c8b3def58c13). Points Left Over is the totals less the card's cost, and the next Lessons screen
    shows exactly those points: the two checks the flow makes around every Learn."""
    ocr = Ocr()
    before = read_lessons(fx(LESSONS / "dev-d-54bb0aba32e1.png"), ocr, LIB)
    confirm = read_lesson_confirm(fx(CONFIRM / "dev-d-eadb6e7e45e8.png"), ocr, LIB)
    after = read_lessons(fx(LESSONS / "dev-d-c8b3def58c13.png"), ocr, LIB)
    card = next(c for c in before.cards if same_lesson(confirm.name, c.name))
    assert card.index == 3
    assert confirm.points_left == {t: before.points[t] - card.cost[t] for t in PERF}
    assert after.points == confirm.points_left


DEV_SESSIONS = ["dev-a", "dev-d", "golden-b", "golden-c", "golden-d", "golden-e", "golden-f"]  # all dev now
# the six dev Lessons frames caught moving: cards fading (4), dimmed under a confirm (1), a confirm fading out (1)
MOVING = {"adf16619b1a8", "971125e05a5a", "488b1b6022de", "73c7dbc6b3e3", "9b9c5feb83ad", "49ad37f2e61d"}


@pytest.mark.slow
@pytest.mark.replay
def test_every_settled_dev_lessons_frame_reads() -> None:
    """All 74 labelled dev Lessons frames: the 68 settled ones read (every card a known lesson whose Learnable! tag
    agrees with the points), the 6 moving ones are refused."""
    from umabot.navigation.beats import read_dev_sessions

    datasets = ROOT / "datasets"
    if not (datasets / "sessions.json").exists():
        pytest.skip("no datasets/")
    labels = read_dev_sessions(datasets, DEV_SESSIONS)
    ocr = Ocr()
    read, refused = set(), set()
    for r in labels.frames(screen="lessons"):
        img = cv2.imread(str(datasets / r.session / f"{r.id}.webp"))
        assert img is not None, r.id
        try:
            read_lessons(Frame(image=img, t=1.0, viewport=VP), ocr, LIB)
            read.add(r.id)
        except Unsure:
            refused.add(r.id)
    assert refused == MOVING
    assert len(read) == 68


# --- without OCR -----------------------------------------------------------------------------------------------------


def test_learnable_tag_per_card() -> None:  # the template alone, on each card's own tag area
    def tags(name: str) -> list[bool]:
        img = cv2.imread(str(LESSONS / name))
        assert img is not None, name
        return [_learnable(img, LIB, y) for y in CARD_Y]

    assert tags("dev-d-e0c13fcd235d.png") == [True, False, False]
    assert tags("golden-b-74ecd6027777.png") == [True, True, True]  # mid-shimmer
    assert tags("dev-a-198d8963160d.png") == [False, False, False]
    assert tags("golden-b-6cc3fa789449.png") == [False, True, True]


def test_the_catalogue_is_master_data() -> None:
    cat = gc_catalogue()
    assert sum(k.kind == "song" for k in cat) == 21
    assert any(k.name == "Precious Treasure Box" and k.mastery == "Speed +26" for k in cat)


CAT = (
    Known("Expression Basics", "stat", {"da": 8, "pa": 8}),
    Known("Vocal Expression Basics", "stat", {"pa": 8, "vo": 8}),
    Known("Dance Step Basics", "stat", {"da": 10}),
    Known("Watch an Up-and-Coming Idol's Concert", "stat", {"da": 10}),
)


def test_a_card_is_matched_by_name_and_cost() -> None:
    assert match_known("Dance Step Basics", pts(10, 0, 0, 0, 0), CAT, "c").name == "Dance Step Basics"
    assert match_known("Watch an Up-and-Coming ldol's Concert", pts(10, 0, 0, 0, 0), CAT, "c").name.startswith("Watch")
    # Expression Basics reads within 0.87 of Vocal Expression Basics: the cost row tells them apart
    assert match_known("Expression Basics", pts(8, 8, 0, 0, 0), CAT, "c").name == "Expression Basics"


def test_a_misread_cost_or_title_is_refused() -> None:
    with pytest.raises(Unsure, match="no known lesson costs"):
        match_known("Dance Step Basics", pts(16, 0, 0, 0, 0), CAT, "c")  # a misread digit
    with pytest.raises(Unsure, match="no known lesson"):
        match_known("Dance Step Basics", pts(8, 8, 0, 0, 0), CAT, "c")  # the right cost of another lesson
    with pytest.raises(Unsure, match="more than one"):
        rival = Known("Dance Step Basicz", "stat", {"da": 10})
        match_known("Dance Step Basic", pts(10, 0, 0, 0, 0), (*CAT, rival), "c")


class FakeOcr:
    """Every box reads the same text, as if the screen held nothing but that."""

    def __init__(self, text: str, score: float = 0.99) -> None:
        self.text, self.score = text, score

    def read_texts_scored(self, img: np.ndarray, boxes: Sequence[tuple[int, int, int, int]]) -> list[tuple[str, float]]:
        return [(self.text, self.score)] * len(boxes)


def test_lessons_reader_refuses_points_above_the_cap() -> None:
    with pytest.raises(Unsure, match="points da"):
        read_lessons(fx(LESSONS / "dev-d-54bb0aba32e1.png"), FakeOcr("401"), LIB)  # type: ignore[arg-type]


def test_lessons_reader_refuses_a_blank_frame() -> None:
    with pytest.raises(Unsure, match="not settled"):
        read_lessons(Frame(np.zeros((1080, 1920, 3), np.uint8), 0.0, VP), FakeOcr("0"), LIB)  # type: ignore[arg-type]


def test_confirm_reader_refuses_a_frame_without_its_learn_button() -> None:
    with pytest.raises(Unsure, match="not settled"):
        read_lesson_confirm(fx(LESSONS / "dev-d-54bb0aba32e1.png"), FakeOcr("0"), LIB)  # type: ignore[arg-type]


class _LowNumberScores(Ocr):
    """Real OCR, but every number comes back with score 0.84 (live 2026-11-14: points left 'Vi' read '11' at 0.84)."""

    def read_texts_scored(self, img, boxes):  # type: ignore[no-untyped-def]
        return [(t, min(s, 0.84) if t.strip().isdigit() else s) for t, s in super().read_texts_scored(img, boxes)]


@pytest.mark.slow
def test_points_left_read_below_the_number_bar_still_counts() -> None:
    # the flow checks every points-left value against totals minus the card's cost, so a lower bar here is safe
    _title, left = CONFIRMS["golden-b-ca5197fb0567.png"]
    read = read_lesson_confirm(fx(CONFIRM / "golden-b-ca5197fb0567.png"), _LowNumberScores(), LIB)
    assert read.points_left == left


@pytest.mark.slow
def test_dimmed_cards_after_the_last_concert_are_read() -> None:
    # live 2026-11-17 Kitasan, after the Grand Concert: the cards are tinted ("This bonus won't take effect, as the
    # concert is over") and card 2's Da cost '14' scored 0.88. The costs are checked against master.mdb's lesson with
    # that title (match_known) and again on the Learn confirm, so a card cost may score down to CARD_COST_SCORE.
    read = read_lessons(fx(LESSONS / "live-20261117-201851-dimmed.png"), Ocr(), LIB)
    assert read.cards[1].cost == pts(14, 0, 0, 16, 14)
