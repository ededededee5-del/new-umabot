"""The skill list reader and its "Learn the above skills?" confirm (E6, M4.3), on real recorded frames.

Expected values are what the frames show (checked by eye on full-size crops), not what the reader printed.
`tests/fixtures/readers/skill_list/` and `.../skill_confirm/` hold PNG copies of labelled dev frames (README).
A sweep of all 130 recorded skill-list frames (dev-a, dev-d, golden-b..f, dev-m4a; 2026-11-14) gave no unknown or
wrongly priced row: 6 frames Unsure (5 fading in with no scrollbar thumb yet, 1 skill-point read at score 0.90),
one row skipped for a name read at 0.84, and learned ○/◎ rows of one skill left unnamed.
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest

from umabot.core.geometry import Rect, Viewport
from umabot.data.skills import SkillInfo, load_catalogue
from umabot.device.port import Frame
from umabot.perception.match.templates import TemplateLibrary
from umabot.perception.ocr.rapid import Ocr
from umabot.perception.readers.base import Unsure
from umabot.perception.readers.skills import (
    POINTS,
    _Skip,
    cost_fits,
    lone_zero,
    read_skill_confirm,
    read_skill_list,
    resolve,
    same_skill,
    scroll_ends,
)

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures"
LIST = FIX / "readers" / "skill_list"
CONFIRM = FIX / "readers" / "skill_confirm"
LIB = TemplateLibrary(ROOT / "assets" / "templates")
CAT = load_catalogue()
VP = Viewport(client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080))


def fx(path: Path) -> Frame:
    img = cv2.imread(str(path))
    assert img is not None, path
    return Frame(image=img, t=1.0, viewport=VP)


# --- pure checks (fast) -----------------------------------------------------------------------------------------------


def test_cost_fits_hint_discounts_and_a_gold_with_its_white() -> None:
    def info(name: str) -> SkillInfo:
        i = CAT.buyable(name)
        assert i is not None
        return i

    assert cost_fits(info("Gap Closer"), 144, 1, CAT)  # 160 less 10%
    assert not cost_fits(info("Gap Closer"), 14, 1, CAT)  # a dropped digit
    assert cost_fits(info("Sympathy"), 45, 4, CAT)  # 70 less 35%
    assert cost_fits(info("Lie in Wait"), 306, 3, CAT)  # 180 less 30%, plus Be Still at 180 (golden-e a7059865c350)
    assert not cost_fits(info("Be Still"), 306, 3, CAT)
    assert cost_fits(info("Gap Closer"), 128, None, CAT)  # tag unread: any discount (20%)


def test_resolve_settles_the_mark_by_price_and_skips_what_fits_nothing() -> None:
    assert resolve("Corner Adept", 162, 1, CAT) == "Corner Adept ○"  # the OCR drops the ○ (golden-b 9e2e3857a83e)
    assert resolve("Corner Recovery", None, None, CAT) == "Corner Recovery ○"  # learned or ticked: never the ×
    with pytest.raises(_Skip):
        resolve("Corner Adept", 999, 1, CAT)
    with pytest.raises(_Skip):
        resolve("Qwzzrt Plorb", 100, 0, CAT)


def test_same_skill_ignores_the_marks() -> None:
    assert same_skill("Corner Adept", "Corner Adept ○")
    assert same_skill("Leader's Pride", "Leader's Pride")
    assert not same_skill("Moxie", "Restless")


def test_scroll_ends_on_real_frames() -> None:
    assert scroll_ends(cv2.imread(str(LIST / "dev-d-db2e869aa7a5.png"))) == (True, False)
    assert scroll_ends(cv2.imread(str(LIST / "dev-d-eccd05afa54b.png"))) == (False, False)
    assert scroll_ends(cv2.imread(str(LIST / "golden-e-a7059865c350.png"))) == (False, True)


def test_scroll_ends_without_a_thumb_on_a_track_is_unsure() -> None:
    img = cv2.imread(str(LIST / "dev-d-db2e869aa7a5.png"))
    img[404:470, 836:846] = 211  # the thumb painted over with the track's grey
    with pytest.raises(Unsure):
        scroll_ends(img)


# --- the reader on recorded frames (OCR: slow) ------------------------------------------------------------------------

Row = tuple[str, str, int | None, int | None, int | None]  # name, state, cost, hint, '+' index
CASES: dict[str, tuple[int, tuple[bool, bool, bool], tuple[Row, ...]]] = {
    # the top of the list: the trainee's own unique learned, an inherited unique for sale, another learned
    "dev-d-db2e869aa7a5.png": (
        664,
        (True, False, False),
        (
            ("A Kiss for Courage", "owned", None, None, None),
            ("Chasing After You", "buy", 180, 1, 1),
            ("Triumphant Pulse", "owned", None, None, None),
        ),
    ),
    # three rows for sale, one without a hint
    "dev-d-eccd05afa54b.png": (
        664,
        (False, False, False),
        (
            ("Gap Closer", "buy", 144, 1, 1),
            ("Productive Plan", "buy", 160, 0, 2),
            ("Updrafters", "buy", 144, 1, 3),
        ),
    ),
    # Leader's Pride just ticked: 664 - 162 = 502, Confirm lit; Shifting Gears cut at the top, Restless at the bottom
    "dev-d-16c9f6823897.png": (
        502,
        (False, False, True),
        (("Speed Eater", "buy", 160, 0, 1), ("Leader's Pride", "ticked", None, None, None)),
    ),
    # Moxie and Triple 7s ticked too (502 - 180 - 160 = 162)
    "dev-d-331d72f93573.png": (
        162,
        (False, False, True),
        (
            ("Moxie", "ticked", None, None, None),
            ("Pace Chaser Savvy ○", "buy", 99, 1, 1),
            ("Triple 7s", "ticked", None, None, None),
        ),
    ),
    # after the Learn: the same rows learned, Confirm dim
    "dev-d-cc384abd089e.png": (
        162,
        (False, False, False),
        (
            ("Moxie", "owned", None, None, None),
            ("Pace Chaser Savvy ○", "buy", 99, 1, 1),
            ("Triple 7s", "owned", None, None, None),
        ),
    ),
    # 37 points: Pressure's '+' (144) is dimmed, so its row is not for sale
    "dev-d-abf92f7af2f4.png": (
        37,
        (False, False, True),
        (("Shifting Gears", "owned", None, None, None), ("Speed Eater", "ticked", None, None, None)),
    ),
    # Corner Adept's ○ settled by its price; Corner Recovery ○ ticked
    "golden-b-9e2e3857a83e.png": (
        215,
        (False, False, True),
        (
            ("Victory Cheer!", "buy", 180, 1, 1),
            ("Corner Adept ○", "buy", 162, 1, 2),
            ("Corner Recovery ○", "ticked", None, None, None),
        ),
    ),
    # the bottom of the list; a gold sold with its white (126 + 180); the first '+' belongs to a cut row
    "golden-e-a7059865c350.png": (
        391,
        (False, True, False),
        (("Lie in Wait", "buy", 306, 3, 2), ("Be Still", "buy", 180, 0, 3)),
    ),
    # another trainee (Kitasan Black): her unique learned, a hint level 2 row
    "golden-e-100cce6370bf.png": (
        613,
        (True, False, False),
        (
            ("Victory Cheer!", "owned", None, None, None),
            ("Chasing After You", "buy", 180, 1, 1),
            ("A Kiss for Courage", "buy", 160, 2, 2),
        ),
    ),
    # Career complete's list (no Skip / Quick under it)
    "dev-d-9a1920273813.png": (
        197,
        (True, False, False),
        (
            ("A Kiss for Courage", "owned", None, None, None),
            ("Chasing After You", "buy", 180, 1, 1),
            ("Triumphant Pulse", "owned", None, None, None),
        ),
    ),
}


@pytest.fixture(scope="module")
def ocr() -> Ocr:
    return Ocr()


@pytest.mark.slow
@pytest.mark.parametrize("name", sorted(CASES))
def test_skill_list_on_recorded_frames(name: str, ocr: Ocr) -> None:
    points, (top, bottom, lit), rows = CASES[name]
    read = read_skill_list(fx(LIST / name), ocr, LIB)
    assert read.points == points
    assert (read.top, read.bottom, read.confirm_lit) == (top, bottom, lit)
    assert tuple((r.name, r.state, r.cost, r.hint, r.plus) for r in read.rows) == rows


@pytest.mark.slow
def test_owners_full_screen_fixture(ocr: Ocr) -> None:
    read = read_skill_list(fx(FIX / "screens" / "skill_list" / "fs-20261112-195157-368.png"), ocr, LIB)
    assert read.points == 191
    assert [(r.name, r.state, r.cost) for r in read.rows] == [
        ("A Kiss for Courage", "owned", None),
        ("Chasing After You", "buy", 180),
        ("Victory Cheer!", "buy", 180),
    ]


@pytest.mark.slow
def test_a_list_not_drawn_is_unsure(ocr: Ocr) -> None:
    with pytest.raises(Unsure):
        read_skill_list(Frame(np.full((1080, 1920, 3), 255, np.uint8), 1.0, VP), ocr, LIB)


CONFIRMS = {
    "dev-d-956719f43c9e.png": ("Leader's Pride", "Moxie", "Triple 7s"),
    "dev-d-968263176a47.png": ("Speed Eater",),
    "golden-b-1602c34c5fe2.png": ("Triumphant Pulse", "Corner Recovery ○"),
    "golden-c-63dfe62d63b8.png": ("Victory Cheer!", "Corner Adept ○", "Straightaway Adept"),
}


@pytest.mark.slow
@pytest.mark.parametrize("name", sorted(CONFIRMS))
def test_skill_confirm_on_recorded_frames(name: str, ocr: Ocr) -> None:
    read = read_skill_confirm(fx(CONFIRM / name), ocr, LIB)
    want = CONFIRMS[name]
    assert len(read.names) == len(want)
    assert all(same_skill(r, w) for r, w in zip(read.names, want, strict=True))


@pytest.mark.slow
def test_a_list_frame_is_no_confirm(ocr: Ocr) -> None:
    with pytest.raises(Unsure):
        read_skill_confirm(fx(LIST / "dev-d-db2e869aa7a5.png"), ocr, LIB)


@pytest.mark.slow
def test_a_weak_points_read_counts_when_it_is_the_expected_number(ocr: Ocr, monkeypatch: pytest.MonkeyPatch) -> None:
    """Live 2026-11-15: after ticking the last skill the orange "0" read at 0.50. The flow knows what the tick should
    leave; a weak read that says exactly that is the cross-check. Without it (and without the lone-zero shape) a weak
    read is Unsure."""
    import umabot.perception.readers.skills as mod

    frame = fx(FIX / "screens" / "skill_list" / "plugin-finale-sp0-ticked.png")
    assert read_skill_list(frame, ocr, LIB).points == 0  # the shape says 0
    monkeypatch.setattr(mod, "lone_zero", lambda img, box: False)
    with pytest.raises(Unsure, match="skill points"):
        read_skill_list(frame, ocr, LIB)
    with pytest.raises(Unsure, match="skill points"):
        read_skill_list(frame, ocr, LIB, expect_points=99)
    assert read_skill_list(frame, ocr, LIB, expect_points=0).points == 0


@pytest.mark.parametrize(
    ("name", "zero"),
    [
        ("plugin-career-end-sp0.png", True),  # live 2026-11-15: a lone "0" OCR reads at 0.50
        ("plugin-finale-sp0-ticked.png", True),
        ("fs-20261112-195157-368.png", False),  # 191
        ("dev-m4a-career-end-learn.png", False),
    ],
)
def test_a_lone_zero_is_told_by_its_shape(name: str, zero: bool) -> None:
    img = cv2.imread(str(FIX / "screens" / "skill_list" / name))
    assert lone_zero(img, POINTS) is zero


@pytest.mark.parametrize(
    ("name", "one"),
    [
        ("live-20261116-214253-lone-one.png", True),  # live 2026-11-16: 131 - 130 = 1, OCR read 'TL' at 0.45
        ("plugin-career-end-sp0.png", False),  # a lone "0"
        ("fs-20261112-195157-368.png", False),  # 191
        ("dev-m4a-career-end-learn.png", False),
    ],
)
def test_a_lone_one_is_told_by_its_shape(name: str, one: bool) -> None:
    from umabot.perception.readers.skills import lone_one

    img = cv2.imread(str(FIX / "screens" / "skill_list" / name))
    assert lone_one(img, POINTS) is one


@pytest.mark.slow
def test_a_lone_one_counts_only_when_it_is_expected(ocr: Ocr) -> None:
    frame = fx(FIX / "screens" / "skill_list" / "live-20261116-214253-lone-one.png")
    assert read_skill_list(frame, ocr, LIB, expect_points=1).points == 1
    with pytest.raises(Unsure, match="skill points"):
        read_skill_list(frame, ocr, LIB)  # no expectation: a lone thin blob alone is not a number


def test_the_letter_o_and_the_digit_zero_are_the_same_on_the_confirm() -> None:
    # live 2026-11-17, Maruzensky's unique "G00 1st. F∞;": the list read G00, the Learn confirm GOO; on a name this
    # short the two misread letters dropped the ratio to 0.71 and a correct Learn was cancelled
    from umabot.perception.readers.skills import same_skill

    assert same_skill("GOO 1st. F∞;", "G00 1st. F∞;")
    assert same_skill("G00 Ist. F∞;", "G00 1st. F∞;")
    assert not same_skill("Focus", "Moxie")
    assert not same_skill("Restless", "Moxie")
