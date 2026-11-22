"""The career-setup readers (umabot run --new-career) on golden-d's frames, the owner's Kitasan Black start."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest

from umabot.core.geometry import Rect, Viewport
from umabot.device.port import Frame
from umabot.perception.match.templates import TemplateLibrary
from umabot.perception.ocr.rapid import Ocr
from umabot.perception.readers.base import Unsure
from umabot.perception.readers.career_start import (
    START_TEXT,
    friend_empty,
    grid_ends,
    legacy_empty,
    parse_tp,
    read_borrow_rows,
    read_final,
    read_scenario,
    read_tp,
    read_trainee,
    same_name,
    scenario_from_text,
    split_card,
    start_lit,
)

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures"
LIB = TemplateLibrary(ROOT / "assets" / "templates")
VP = Viewport(client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080))

SCENARIO = "screens/scenario_select/golden-d-2bef5bd1b534.png"
TRAINEE = "screens/trainee_select/golden-d-2ca73a7ec2bd.png"
LEGACY_EMPTY = "screens/legacy_select/golden-d-284267f8b75d.png"
LEGACY_FILLED = "screens/legacy_select/golden-d-99ca087b1906.png"
FORMATION_EMPTY = "screens/support_formation/golden-d-19cfa3adc5bc.png"  # Friends slot empty, Start Career! greyed
FORMATION_FULL = "screens/support_formation/golden-d-6f3b6e95c01b.png"  # Light Hello borrowed, Start Career! lit
BORROW = "screens/borrow_card/golden-d-f2eeef5e8690.png"
FINAL = "dialogs/career_start_confirm/golden-d-11aff0307f5a.png"
FINAL_BUSY = "dialogs/career_start_confirm/golden-d-6a3a42ba95bc.png"  # the loading mark over "100"


def fx(rel: str) -> Frame:
    img = cv2.imread(str(FIX / rel))
    assert img is not None, rel
    return Frame(image=img, t=1.0, viewport=VP)


# --- pixel tests (fast) ----------------------------------------------------------------------------------------------


def test_the_trainee_grids_scrollbar_says_top_or_bottom() -> None:
    # live 2026-11-17: Trainee Select opened scrolled to the last trainee played (Sakura Bakushin O, the bottom row),
    # and the picker's drags down had no effect
    assert grid_ends(fx(TRAINEE)) == (True, False)
    assert grid_ends(fx("screens/trainee_select/live-20261117-004723-bottom.png")) == (False, True)


def test_the_selected_cells_green_frame_over_the_scrollbar_still_reads_the_top() -> None:
    # live 2026-11-17 12:50: El Condor Pasa (last played) selected in the top row's last cell; her green frame covers
    # the bar at y 553-577 and 645-665, so the thumb read 578-644 and "not at the top": two no-effect drags up
    assert grid_ends(fx("screens/trainee_select/live-20261117-125013-top-selected.png")) == (True, False)


def test_a_green_frame_alone_is_no_thumb() -> None:
    img = cv2.imread(str(FIX / TRAINEE))
    img[540:870, 834:838] = 211  # the bare track ...
    img[553:578, 834:838] = (33, 233, 189)  # ... with only the selection frame's green on it
    with pytest.raises(Unsure):
        grid_ends(Frame(image=img, t=1.0, viewport=VP))


def test_a_grid_with_no_thumb_is_unsure() -> None:
    img = cv2.imread(str(FIX / TRAINEE))
    img[540:870, 834:838] = 211  # the bare track
    with pytest.raises(Unsure):
        grid_ends(Frame(image=img, t=1.0, viewport=VP))


def test_legacy_slots_empty_or_filled() -> None:
    assert legacy_empty(fx(LEGACY_EMPTY)) and not legacy_empty(fx(LEGACY_FILLED))


def test_friends_slot_and_start_career() -> None:
    assert friend_empty(fx(FORMATION_EMPTY)) and not start_lit(fx(FORMATION_EMPTY))
    assert not friend_empty(fx(FORMATION_FULL)) and start_lit(fx(FORMATION_FULL))


def test_start_career_half_lit_is_unsure() -> None:
    f = fx(FORMATION_FULL)
    img = f.image.copy()
    x, y, w, h = START_TEXT
    img[y : y + h, x : x + w] = (170, 170, 170)  # value 170: neither look
    with pytest.raises(Unsure, match="start_career"):
        start_lit(Frame(image=img, t=1.0, viewport=VP))


def test_parsers() -> None:
    assert parse_tp("100/100") == 100 and parse_tp("88 / 100") == 88
    assert parse_tp("88") is None and parse_tp("1000/100") is None and parse_tp("CO") is None
    assert scenario_from_text("planner suggests rekindling the Grand Concert—inspiring") == "grand_concert"
    assert scenario_from_text("Why do Umamusume sing for their fans?") is None
    assert split_card("[From the Ground Up] Light Hello") == ("[From the Ground Up]", "Light Hello")
    assert split_card("Light Hello") == ("", "Light Hello")
    assert same_name("[Q≠0]", "[Q≠0]") and same_name("KitasanBlack", "Kitasan Black")
    assert not same_name("Kitasan Black", "Light Hello") and not same_name("", "Light Hello")


# --- OCR (slow) ------------------------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def ocr() -> Ocr:
    return Ocr()


@pytest.mark.slow
def test_tp_on_the_setup_pages_and_home(ocr: Ocr) -> None:
    assert read_tp(fx(SCENARIO), ocr) == 100
    assert read_tp(fx("screens/home/dev-m3-home-idle.png"), ocr) == 100
    assert read_tp(fx("screens/home/dev-m3-home-kitasan.png"), ocr) == 88


@pytest.mark.slow
def test_scenario_and_trainee(ocr: Ocr) -> None:
    assert read_scenario(fx(SCENARIO), ocr) == "grand_concert"
    assert read_trainee(fx(TRAINEE), ocr) == "[Gilded Shrine to Glory] Kitasan Black"


@pytest.mark.slow
def test_borrow_rows(ocr: Ocr) -> None:
    rows = read_borrow_rows(fx(BORROW), ocr, LIB)
    assert [(r.index, r.title, r.name, r.level, r.lent) for r in rows] == [
        (1, "[Q≠0]", "Agnes Tachyon", 50, True),
        (2, "[Fire at My Heels]", "Kitasan Black", 50, False),  # the trainee's own character: tagged, not lent
        (3, "[From the Ground Up]", "Light Hello", 50, True),
        (4, "[Fire at My Heels]", "Kitasan Black", 50, False),
    ]  # row 5 sits under the filter bar: not offered


@pytest.mark.slow
def test_final_confirmation(ocr: Ocr) -> None:
    r = read_final(fx(FINAL), ocr)
    assert (r.scenario, r.tab, r.tp, r.tp_after) == ("grand_concert", "normal", 100, 70)
    assert r.question == "Spend 30 TP to begin training?"


@pytest.mark.slow
def test_final_confirmation_with_the_tp_covered_is_unsure(ocr: Ocr) -> None:
    with pytest.raises(Unsure, match="tp"):
        read_final(fx(FINAL_BUSY), ocr)


@pytest.mark.slow
def test_final_confirmation_on_independent_training(ocr: Ocr) -> None:
    img = fx(FINAL).image.copy()
    a = img[172:190, 280:530].copy()
    img[172:190, 280:530] = img[172:190, 570:820]  # swap the tabs' looks
    img[172:190, 570:820] = a
    assert read_final(Frame(image=img, t=1.0, viewport=VP), ocr).tab == "independent"


def test_unreadable_tp_is_unsure() -> None:
    class Blank:
        def read_scored(self, img: np.ndarray, box: object) -> tuple[str, float]:
            return "", 0.0

    with pytest.raises(Unsure, match="tp"):
        read_tp(fx(SCENARIO), Blank())  # type: ignore[arg-type]


def test_borrow_rows_stop_at_the_four_the_graph_can_tap() -> None:
    """Live 2026-11-22 (laptop): five "Last Login" labels sat above the filter bar after a scroll, and the starter asked
    for borrow_row_5, an edge the graph doesn't have (config/graph.yaml: rows 1-4). Rows past 4 are never offered."""
    from types import SimpleNamespace

    class Lib:
        def find_all(self, img: object, name: str) -> list[SimpleNamespace]:
            return [SimpleNamespace(box=(300, top, 80, 20)) for top in (180, 310, 440, 570, 700, 830)]

    class Ocr5:
        def read_texts_scored(self, img: object, boxes: list[object]) -> list[tuple[str, float]]:
            return [("[From the Ground Up]", 0.99), ("Light Hello", 0.99), ("Lvl 50", 0.99)]

    frame = Frame(np.zeros((1080, 1920, 3), np.uint8), 0.0, VP)
    rows = read_borrow_rows(frame, Ocr5(), Lib())  # type: ignore[arg-type]
    assert [r.index for r in rows] == [1, 2, 3, 4]


@pytest.mark.slow
@pytest.mark.parametrize(
    ("rel", "name"),
    [
        ("screens/support_formation/golden-d-19cfa3adc5bc.png", "Deck 2"),
        ("screens/support_formation/golden-d-6f3b6e95c01b.png", "Deck 3"),
        ("screens/support_formation/laptop-20261122-045113.png", "Deck 3"),
    ],
)
def test_reads_the_selected_decks_name(ocr: Ocr, rel: str, name: str) -> None:
    """Deck switching (owner 2026-11-22): the green title bar over the six cards names the deck."""
    from umabot.perception.readers.career_start import read_deck_name

    assert read_deck_name(fx(rel), ocr) == name


def test_deck_names_match_loosely() -> None:
    from umabot.perception.readers.career_start import same_deck

    assert same_deck("Deck 3", "deck 3") and same_deck(" Long-K ", "Long-K") and same_deck("Speed V", "Speed-V")
    assert not same_deck("Long", "Long-K") and not same_deck("Speed", "Speed-V") and not same_deck("Deck 3", "Deck 2")


@pytest.mark.parametrize(
    ("rel", "cell"),
    [
        ("screens/trainee_select/golden-d-2ca73a7ec2bd.png", 1),
        ("screens/trainee_select/laptop-20261122-064933.png", 3),
        ("screens/trainee_select/live-20261117-004723-bottom.png", 5),
        ("screens/trainee_select/live-20261117-125013-top-selected.png", 5),
    ],
)
def test_the_selected_trainee_cell_is_the_one_with_both_green_corners(rel: str, cell: int) -> None:
    """Live 2026-11-22: the starter tapped the cell of the trainee already selected (no change: no_effect, recovery,
    a game restart). The selected cell wears green brackets on both top corners; a neighbour shows one at most."""
    from umabot.perception.readers.career_start import selected_cell

    assert selected_cell(fx(rel)) == cell


def test_no_selected_cell_on_another_screen() -> None:
    from umabot.perception.readers.career_start import selected_cell

    assert selected_cell(fx("screens/support_formation/laptop-20261122-045113.png")) is None
