"""The career starter (umabot run --new-career): its decisions on each setup page, with fake readers on blank frames.
The readers themselves are tested on golden-d's frames in tests/perception/test_career_start_reader.py; the pages,
edges and dialogs it names in tests/perception/test_screens.py, tests/navigation/test_graph_catalogue.py and
tests/navigation/test_dialogs.py."""

from __future__ import annotations

import dataclasses
import json
from collections.abc import Callable
from pathlib import Path

import numpy as np
import pytest

from umabot.core.config import ROOT
from umabot.core.geometry import Rect, Viewport
from umabot.device.port import Frame
from umabot.navigation.dialogs import DialogRegistry
from umabot.navigation.graph import ScreenGraph
from umabot.navigation.navigator import Observation, PauseRequested
from umabot.perception.classify.screens import Screen, ScreenGuess
from umabot.perception.match.templates import TemplateLibrary
from umabot.perception.readers.base import Unsure
from umabot.perception.readers.career_start import BorrowRow, FinalRead
from umabot.policy.start import MAX_ARROWS, MAX_SCROLLS, MAX_UNSURE, StartPolicy, StartReaders, same_card
from umabot.policy.trainees.plan import find_plan, load_plans
from umabot.supervisor.bot import BotContext, Confirm, Do, Hold, Step

LIB = TemplateLibrary(ROOT / "assets" / "templates")
GRAPH = ScreenGraph.load(ROOT / "config" / "graph.yaml", LIB.names())
REG = DialogRegistry.load(ROOT / "config" / "dialogs.yaml", LIB.names(), log=lambda s: None)
VP = Viewport(client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080))
KITASAN = find_plan(load_plans(), "[Gilded Shrine to Glory] Kitasan Black")
LIGHT_HELLO = BorrowRow(3, "[From the Ground Up]", "Light Hello", 50, lent=True)
GOLDEN_D_ROWS = [  # golden-d f2eeef5e8690, as the reader reads it
    BorrowRow(1, "[Q≠0]", "Agnes Tachyon", 50, lent=True),
    BorrowRow(2, "[Fire at My Heels]", "Kitasan Black", 50, lent=False),
    LIGHT_HELLO,
    BorrowRow(4, "[Fire at My Heels]", "Kitasan Black", 50, lent=False),
]
FINAL = FinalRead("grand_concert", "normal", 100, 70, "Spend 30 TP to begin training?")


def obs(screen: Screen, dialog: str | None = None) -> Observation:
    spec = REG.get(dialog) if dialog else None
    return Observation(Frame(np.zeros((1080, 1920, 3), np.uint8), 0.0, VP), ScreenGuess(screen, 1.0), spec)


CTX = BotContext("c1", None, None, None)


def unsure(field: str) -> Callable[..., object]:
    def read(*args: object) -> object:
        raise Unsure(field, "unreadable")

    return read


def readers(**over: object) -> StartReaders:
    base = StartReaders(
        has=lambda f, name: name == "career_idle",
        tp=lambda f: 100,
        scenario=lambda f: "grand_concert",
        trainee=lambda f: "[Gilded Shrine to Glory] Kitasan Black",
        grid_ends=lambda f: (True, False),
        legacy_empty=lambda f: False,
        friend_empty=lambda f: True,
        start_lit=lambda f: False,
        borrow_rows=lambda f: GOLDEN_D_ROWS,
        final=lambda f: FINAL,
    )
    return dataclasses.replace(base, **over)  # type: ignore[arg-type]


class Career:
    """The career policy behind the starter: records what it was handed."""

    def __init__(self) -> None:
        self.seen: list[Screen] = []

    def next(self, o: Observation, ctx: BotContext) -> Step:
        self.seen.append(o.screen)
        return Hold(0.5)


def starter(tmp_path: Path, plan=KITASAN, resumed: bool = False, **over: object) -> tuple[StartPolicy, Career]:  # type: ignore[no-untyped-def]
    career = Career()
    return StartPolicy(career, plan, readers(**over), tmp_path, resumed=resumed, log=lambda s: None), career


def paused(policy: StartPolicy, o: Observation, match: str, ctx: BotContext = CTX) -> None:
    with pytest.raises(PauseRequested, match=match):
        policy.next(o, ctx)


# --- every step names a real edge or dialog --------------------------------------------------------------------------


def test_every_edge_the_starter_runs_is_in_the_graph_from_its_page() -> None:
    edges = {
        "new_career": Screen.HOME,
        "scenario_next": Screen.SCENARIO_SELECT,
        "scenario_right": Screen.SCENARIO_SELECT,
        "trainee_next": Screen.TRAINEE_SELECT,
        "legacy_next": Screen.LEGACY_SELECT,
        "legacy_auto_select": Screen.LEGACY_SELECT,
        "open_borrow": Screen.SUPPORT_FORMATION,
        "start_career": Screen.SUPPORT_FORMATION,
        "borrow_close": Screen.BORROW_CARD,
        "borrow_scroll_down": Screen.BORROW_CARD,
        "skip_scene": Screen.OPENING,
        **{f"borrow_row_{i}": Screen.BORROW_CARD for i in range(1, 5)},
    }
    for edge_id, src in edges.items():
        assert GRAPH.edge(edge_id).src is src, edge_id
        assert not GRAPH.edge(edge_id).commit, edge_id  # the one spend is the registry's Start Career! confirm
    assert GRAPH.edge("start_career").opens == "career_start_confirm"
    assert GRAPH.edge("legacy_auto_select").opens == "legacy_auto_select"
    assert GRAPH.edge("skip_scene").opens == "skip_scene_confirm"
    for did in ("career_start_confirm", "legacy_auto_select", "skip_scene_confirm"):
        spec = REG.get(did)
        assert spec.kind == "commit" and spec.checkbox == "untick" and spec.verified, did


# --- the walk (golden-d: the owner's Kitasan Black start) ------------------------------------------------------------


def test_the_whole_walk_on_golden_d(tmp_path: Path) -> None:
    p, career = starter(tmp_path)
    assert p.next(obs(Screen.HOME), CTX) == Do("new_career")
    assert p.next(obs(Screen.SCENARIO_SELECT), CTX) == Do("scenario_next")
    assert p.next(obs(Screen.TRAINEE_SELECT), CTX) == Do("trainee_next")
    p.readers = readers(legacy_empty=lambda f: True)
    assert p.next(obs(Screen.LEGACY_SELECT), CTX) == Do("legacy_auto_select")
    assert p.next(obs(Screen.LEGACY_SELECT, "legacy_auto_select"), CTX) == Confirm()
    p.readers = readers()
    assert p.next(obs(Screen.LEGACY_SELECT), CTX) == Do("legacy_next")
    assert p.next(obs(Screen.SUPPORT_FORMATION), CTX) == Do("open_borrow")
    assert p.next(obs(Screen.BORROW_CARD), CTX) == Do("borrow_row_3")  # Light Hello; the tagged Kitasans are skipped
    p.readers = readers(friend_empty=lambda f: False, start_lit=lambda f: True)
    assert p.next(obs(Screen.SUPPORT_FORMATION), CTX) == Do("start_career")
    assert p.next(obs(Screen.DIALOG, "career_start_confirm"), CTX) == Confirm()
    assert p.next(obs(Screen.OPENING), CTX) == Do("skip_scene")
    assert p.next(obs(Screen.DIALOG, "skip_scene_confirm"), CTX) == Confirm()
    assert career.seen == []
    assert p.next(obs(Screen.EVENT_DIALOGUE), CTX) == Hold(0.5)  # handed over
    assert p.next(obs(Screen.CAREER_TURN), CTX) == Hold(0.5)
    assert career.seen == [Screen.EVENT_DIALOGUE, Screen.CAREER_TURN] and p.started


def test_the_highest_level_lent_copy_is_borrowed(tmp_path: Path) -> None:
    rows = [dataclasses.replace(LIGHT_HELLO, index=1, level=45), dataclasses.replace(LIGHT_HELLO, index=2)]
    p, _ = starter(tmp_path, borrow_rows=lambda f: rows)
    assert p.next(obs(Screen.BORROW_CARD), CTX) == Do("borrow_row_2")


def test_a_card_not_in_view_scrolls_then_pauses(tmp_path: Path) -> None:
    p, _ = starter(tmp_path, borrow_rows=lambda f: GOLDEN_D_ROWS[:2])
    for _ in range(MAX_SCROLLS):
        assert p.next(obs(Screen.BORROW_CARD), CTX) == Do("borrow_scroll_down")
    paused(p, obs(Screen.BORROW_CARD), "not on the Borrow Card list")


def test_the_end_of_the_borrow_list_pauses(tmp_path: Path) -> None:
    p, _ = starter(tmp_path)
    ctx = BotContext("c1", None, None, None, recovered="no_effect:borrow_scroll_down")
    paused(p, obs(Screen.SUPPORT_FORMATION), "list ended without", ctx)


def test_scenario_pages_are_turned_until_the_scenario_shows(tmp_path: Path) -> None:
    p, _ = starter(tmp_path, scenario=lambda f: "ura")
    for _ in range(MAX_ARROWS):
        assert p.next(obs(Screen.SCENARIO_SELECT), CTX) == Do("scenario_right")
    paused(p, obs(Screen.SCENARIO_SELECT), "not found after 6 pages")


# --- where it stops --------------------------------------------------------------------------------------------------


def test_never_a_second_career(tmp_path: Path) -> None:
    p, _ = starter(tmp_path, has=lambda f, name: False)  # Home's CAREER button with a trainee and a date
    paused(p, obs(Screen.HOME), "career in progress")
    p, career = starter(tmp_path)
    paused(p, obs(Screen.CAREER_TURN), "already running")
    assert career.seen == []


def test_a_watchdog_restart_plays_on_the_career_it_started(tmp_path: Path) -> None:
    p, career = starter(tmp_path, resumed=True)
    assert p.next(obs(Screen.HOME), CTX) == Hold(0.5) and career.seen == [Screen.HOME]


def test_tp_short_drinks_a_toughness_30_twice_at_most_then_pauses(tmp_path: Path) -> None:
    # live 2026-11-15: the owner allows TP items (75 held); carats never (the item entry taps only Toughness 30's Use)
    p, _ = starter(tmp_path, tp=lambda f: 29)
    p.use_tp_items = True  # off by default until the review fixes (2026-11-16)
    assert p.next(obs(Screen.HOME), CTX) == Do("open_recover_tp")
    assert p.next(obs(Screen.HOME), CTX) == Do("open_recover_tp")  # a second try (the first didn't take)
    paused(p, obs(Screen.HOME), "TP 29 < 30.*carats are never used")


def test_tp_short_without_items_pauses_never_carats(tmp_path: Path) -> None:
    p, _ = starter(tmp_path, tp=lambda f: 29)
    p.use_tp_items = False
    paused(p, obs(Screen.HOME), "TP 29 < 30.*carats are never used")


def test_the_recover_tp_edge_taps_the_tp_plus_from_home() -> None:
    e = GRAPH.edge("open_recover_tp")
    assert e.src is Screen.HOME and set(e.dst) == {Screen.HOME} and not e.commit


def test_another_trainee_is_picked_from_the_grid(tmp_path: Path) -> None:
    p, _ = starter(tmp_path, trainee=lambda f: "[Crane's Ambition] Kitasan Black")
    assert p.next(obs(Screen.TRAINEE_SELECT), CTX) == Do("trainee_cell_1")  # the roster's first: Kitasan Black


def test_legacies_still_empty_after_auto_select_pause(tmp_path: Path) -> None:
    p, _ = starter(tmp_path, legacy_empty=lambda f: True)
    assert p.next(obs(Screen.LEGACY_SELECT), CTX) == Do("legacy_auto_select")
    paused(p, obs(Screen.LEGACY_SELECT), "still empty after Auto-Select")


def test_a_plan_without_a_borrow(tmp_path: Path) -> None:
    bare = dataclasses.replace(KITASAN, borrow=None)
    p, _ = starter(tmp_path, plan=bare)
    paused(p, obs(Screen.SUPPORT_FORMATION), "names no borrow")  # the slot is empty
    p, _ = starter(tmp_path, plan=bare, friend_empty=lambda f: False, start_lit=lambda f: True)
    assert p.next(obs(Screen.SUPPORT_FORMATION), CTX) == Do("start_career")  # the slot is filled: kept, deck as is


def test_a_greyed_start_career_waits_then_pauses(tmp_path: Path) -> None:
    p, _ = starter(tmp_path, friend_empty=lambda f: False)
    p.borrowed = True
    assert p.next(obs(Screen.SUPPORT_FORMATION), CTX) == Hold(1.0)
    assert p.next(obs(Screen.SUPPORT_FORMATION), CTX) == Hold(1.0)
    paused(p, obs(Screen.SUPPORT_FORMATION), "stays greyed")


@pytest.mark.parametrize(
    "final,match",
    [
        (dataclasses.replace(FINAL, tab="independent"), "Normal Career is not selected"),
        (dataclasses.replace(FINAL, tab=None), "Normal Career is not selected"),
        (dataclasses.replace(FINAL, scenario="ura"), "names ura"),
        (dataclasses.replace(FINAL, tp_after=40), "not a 30 TP start"),  # Event Boost: TP x2
        (dataclasses.replace(FINAL, tp=20, tp_after=0), "not a 30 TP start"),
    ],
)
def test_the_final_confirmation_is_checked_before_tp_is_spent(tmp_path: Path, final: FinalRead, match: str) -> None:
    p, _ = starter(tmp_path, final=lambda f: final)
    paused(p, obs(Screen.DIALOG, "career_start_confirm"), match)
    assert not p.pressed


def test_unsure_reads_hold_then_pause(tmp_path: Path) -> None:
    p, _ = starter(tmp_path, tp=unsure("tp"))
    for _ in range(MAX_UNSURE):
        assert p.next(obs(Screen.HOME), CTX) == Hold(1.0)
    paused(p, obs(Screen.HOME), "tp")


def test_setup_pages_after_the_start_was_confirmed_pause(tmp_path: Path) -> None:
    p, _ = starter(tmp_path)
    assert p.next(obs(Screen.DIALOG, "career_start_confirm"), CTX) == Confirm()
    paused(p, obs(Screen.SUPPORT_FORMATION), "didn't start")


def test_an_opening_scene_before_the_start_pauses(tmp_path: Path) -> None:
    p, _ = starter(tmp_path)
    paused(p, obs(Screen.OPENING), "before Start Career")


def test_same_card() -> None:
    assert same_card("[Gilded Shrine to Glory] Kitasan Black", KITASAN.card)
    assert same_card("[Gilded Shrine to Glory] KitasanBlack", KITASAN.card)
    assert not same_card("[Crane's Ambition] Kitasan Black", KITASAN.card)
    assert not same_card("[Gilded Shrine to Glory] Satono Diamond", KITASAN.card)


def test_a_skip_without_its_confirm_arrives_on_the_inheritance_scene() -> None:
    # live 2026-11-15: no "skip this scene?" confirm; Quick Mode (an interrupt), then the inheritance scene
    assert set(GRAPH.edge("skip_scene").dst) == {Screen.DIALOG, Screen.EVENT_DIALOGUE}


def test_the_deck_is_saved_before_start_career(tmp_path: Path) -> None:  # M6 Task 2: the live deck for the simulator
    p, _ = starter(tmp_path, friend_empty=lambda f: False, start_lit=lambda f: True)
    p.borrowed = True
    assert p.next(obs(Screen.SUPPORT_FORMATION), CTX) == Do("start_career")
    assert (tmp_path / "support_formation.png").exists()


# --- picking the plan's trainee from the Trainee Select grid (2026-11-16: rotating the owner's 29 trainees) --------

TEIO = find_plan(load_plans(), "[Beyond the Horizon] Tokai Teio")
OWNED = [  # the owner's Trainee List order (data/owned_trainees.json); Trainee Select shows the same Stars/Desc sort
    "[Gilded Shrine to Glory] Kitasan Black",
    "[Beyond the Horizon] Tokai Teio",
    "[Hot☆Summer Night] Maruzensky",
    *[f"[Card {i}] Trainee {i}" for i in range(3, 12)],
    "[Murmuring Stream] Super Creek",  # index 12: the third row
]


class Shown:
    """Trainee Select's selected name, as the reader reads it: set by the test after each tap."""

    def __init__(self, name: str) -> None:
        self.name = name

    def __call__(self, f: Frame) -> str:
        return self.name


def picker(tmp_path: Path, plan, shown: Shown) -> StartPolicy:  # type: ignore[no-untyped-def]
    p = StartPolicy(Career(), plan, readers(trainee=shown), tmp_path, log=lambda s: None, roster=OWNED)
    return p


def test_the_plans_trainee_is_tapped_where_the_roster_says_then_checked(tmp_path: Path) -> None:
    shown = Shown(OWNED[0])
    p = picker(tmp_path, TEIO, shown)
    assert p.next(obs(Screen.TRAINEE_SELECT), CTX) == Do("trainee_cell_2")  # row 1, column 2
    shown.name = TEIO.card
    assert p.next(obs(Screen.TRAINEE_SELECT), CTX) == Do("trainee_next")


def test_a_wrong_guess_scans_the_shown_cells_then_scrolls_then_pauses(tmp_path: Path) -> None:
    shown = Shown(OWNED[0])  # never changes: the trainee is nowhere
    p = picker(tmp_path, TEIO, shown)
    steps = [p.next(obs(Screen.TRAINEE_SELECT), CTX) for _ in range(11)]
    assert steps[0] == Do("trainee_cell_2")
    assert set(steps[1:10]) == {Do(f"trainee_cell_{i}") for i in range(1, 11) if i != 2}  # each shown cell once
    assert steps[10] == Do("trainee_grid_down")
    with pytest.raises(PauseRequested, match="not found"):
        for _ in range(200):
            p.next(obs(Screen.TRAINEE_SELECT), CTX)


def test_a_trainee_further_down_scrolls_the_grid_first(tmp_path: Path) -> None:
    creek = find_plan(load_plans(), "[Murmuring Stream] Super Creek")
    shown = Shown(OWNED[0])
    p = picker(tmp_path, creek, shown)
    assert p.next(obs(Screen.TRAINEE_SELECT), CTX) == Do("trainee_grid_down")  # row 3: one drag shows rows 2 and 3
    assert p.next(obs(Screen.TRAINEE_SELECT), CTX) == Do("trainee_cell_8")  # second shown row, column 3
    shown.name = creek.card
    assert p.next(obs(Screen.TRAINEE_SELECT), CTX) == Do("trainee_next")


def test_the_grid_edges_only_change_the_selection() -> None:
    for i in range(1, 11):
        e = GRAPH.edge(f"trainee_cell_{i}")
        assert e.src is Screen.TRAINEE_SELECT and set(e.dst) == {Screen.TRAINEE_SELECT} and not e.commit
    for name in ("trainee_grid_down", "trainee_grid_up"):
        e = GRAPH.edge(name)
        assert e.src is Screen.TRAINEE_SELECT and set(e.dst) == {Screen.TRAINEE_SELECT} and not e.commit


class Grid:
    """The scrollbar as the reader reads it: `pos` rows down of `rows - 2` scrollable ones; the drags move it."""

    def __init__(self, pos: int, rows: int) -> None:
        self.pos, self.last = pos, rows - 2

    def __call__(self, f: Frame) -> tuple[bool, bool]:
        return self.pos == 0, self.pos == self.last

    def apply(self, step: Step) -> Step:
        if step == Do("trainee_grid_down"):
            assert self.pos < self.last, "a drag down at the bottom has no effect"
            self.pos += 1
        if step == Do("trainee_grid_up"):
            assert self.pos > 0, "a drag up at the top has no effect"
            self.pos -= 1
        return step


def test_a_grid_opened_scrolled_down_goes_back_to_the_top_first(tmp_path: Path) -> None:
    # live 2026-11-17: Trainee Select opened on the last trainee played, at the bottom of the grid
    creek = find_plan(load_plans(), "[Murmuring Stream] Super Creek")
    shown, grid = Shown(OWNED[0]), Grid(pos=1, rows=3)
    p = StartPolicy(Career(), creek, readers(trainee=shown, grid_ends=grid), tmp_path, log=lambda s: None, roster=OWNED)
    step = lambda: grid.apply(p.next(obs(Screen.TRAINEE_SELECT), CTX))  # noqa: E731
    assert step() == Do("trainee_grid_up")
    assert step() == Do("trainee_grid_down")  # row 3 (index 12): one drag from the top
    assert step() == Do("trainee_cell_8")
    shown.name = creek.card
    assert step() == Do("trainee_next")


def test_the_grid_is_never_dragged_past_its_bottom(tmp_path: Path) -> None:
    shown, grid = Shown(OWNED[0]), Grid(pos=0, rows=3)  # never changes: the trainee is nowhere
    p = StartPolicy(Career(), TEIO, readers(trainee=shown, grid_ends=grid), tmp_path, log=lambda s: None, roster=OWNED)
    with pytest.raises(PauseRequested, match="not found"):
        for _ in range(200):
            grid.apply(p.next(obs(Screen.TRAINEE_SELECT), CTX))
    assert grid.pos == 1


def test_a_trainee_past_the_bottom_row_guess_scans_the_bottom_view(tmp_path: Path) -> None:
    # the roster says row 3, but the grid has only one row to scroll: the guess stops at the bottom and scans
    creek = find_plan(load_plans(), "[Murmuring Stream] Super Creek")
    # Creek at index 17: the fourth row
    roster = [*OWNED[:-1], *[f"[Card {i}] Trainee {i}" for i in range(12, 17)], OWNED[-1]]
    shown, grid = Shown(OWNED[0]), Grid(pos=0, rows=3)
    rd = readers(trainee=shown, grid_ends=grid)
    p = StartPolicy(Career(), creek, rd, tmp_path, log=lambda s: None, roster=roster)
    steps = [grid.apply(p.next(obs(Screen.TRAINEE_SELECT), CTX)) for _ in range(3)]
    assert steps[:2] == [Do("trainee_grid_down"), Do("trainee_cell_1")]


# --- borrowing a followed trainer's legacy (owner 2026-11-16: "Yes, follow both") ----------------------------------


def test_with_guests_on_auto_select_runs_every_career_with_the_box_ticked(tmp_path: Path) -> None:
    career = Career()
    p = StartPolicy(career, KITASAN, readers(), tmp_path, log=lambda s: None, guest_legacy=True)
    assert p.next(obs(Screen.LEGACY_SELECT), CTX) == Do("legacy_auto_select")  # both slots set: still auto-selects
    assert p.next(obs(Screen.LEGACY_SELECT, "legacy_auto_select"), CTX) == Confirm(tick=True)
    assert p.next(obs(Screen.LEGACY_SELECT), CTX) == Do("legacy_next")  # once a start


def test_without_guests_the_box_is_never_ticked(tmp_path: Path) -> None:
    p, _ = starter(tmp_path, legacy_empty=lambda f: True)
    assert p.next(obs(Screen.LEGACY_SELECT), CTX) == Do("legacy_auto_select")
    assert p.next(obs(Screen.LEGACY_SELECT, "legacy_auto_select"), CTX) == Confirm()


def test_the_careers_own_end_screens_are_handed_over_after_a_restart(tmp_path: Path) -> None:
    # audit 2026-11-18 §3: a resumed run whose first look was one of these paused "career start: nothing to do on X"
    for screen in (Screen.ON_STAGE, Screen.GRAND_LIVE, Screen.SPARKS, Screen.REWARDS, Screen.RECREATION_PICKER):
        p, career = starter(tmp_path, resumed=True)
        assert p.next(obs(screen), CTX) == Hold(0.5) and career.seen == [screen], screen


def test_a_half_cost_promotion_start_of_15_tp_is_confirmed(tmp_path: Path) -> None:
    """Owner 2026-11-22: a 15 TP start (a half-cost promotion, live: "Spend 15 TP", TP 100 -> 85) is accepted too."""
    half = dataclasses.replace(FINAL, tp_after=85, question="Spend 15 TP to begin training?")
    p, _ = starter(tmp_path, final=lambda f: half)
    assert p.next(obs(Screen.DIALOG, "career_start_confirm"), CTX) == Confirm()
    assert p.pressed


@pytest.mark.parametrize("tp,after", [(100, 55), (14, 0), (100, 100)])
def test_any_other_start_cost_still_pauses(tmp_path: Path, tp: int, after: int) -> None:
    p, _ = starter(tmp_path, final=lambda f: dataclasses.replace(FINAL, tp=tp, tp_after=after))
    paused(p, obs(Screen.DIALOG, "career_start_confirm"), "not a 30 TP start")
    assert not p.pressed


# --- deck switching by name (owner 2026-11-22: a deck per trainee group) --------------------------------------------


def test_the_named_deck_already_selected_goes_straight_to_the_borrow(tmp_path: Path) -> None:
    p, _ = starter(tmp_path, deck_name=lambda f: "Long-K")
    p.deck = "Long-K"
    assert p.next(obs(Screen.SUPPORT_FORMATION), CTX) == Do("open_borrow")


def test_another_deck_is_paged_past_until_the_named_one(tmp_path: Path) -> None:
    names = iter(["Deck 3", "Speed", "Long-K"])
    p, _ = starter(tmp_path, deck_name=lambda f: next(names))
    p.deck = "Long-K"
    assert p.next(obs(Screen.SUPPORT_FORMATION), CTX) == Do("deck_next")
    assert p.next(obs(Screen.SUPPORT_FORMATION), CTX) == Do("deck_next")
    assert p.next(obs(Screen.SUPPORT_FORMATION), CTX) == Do("open_borrow")


def test_a_deck_name_not_among_the_decks_pauses_after_one_round(tmp_path: Path) -> None:
    names = iter(["Deck 1", "Deck 2", "Deck 3", "Deck 1"])
    p, _ = starter(tmp_path, deck_name=lambda f: next(names))
    p.deck = "Medium-T"
    for _ in range(3):
        assert p.next(obs(Screen.SUPPORT_FORMATION), CTX) == Do("deck_next")
    paused(p, obs(Screen.SUPPORT_FORMATION), "Medium-T.*not among")


def test_without_a_named_deck_the_selected_one_is_kept_and_not_read(tmp_path: Path) -> None:
    def boom(f: object) -> str:
        raise AssertionError("the deck name is read only when the plan names a deck")

    p, _ = starter(tmp_path, deck_name=boom)
    assert p.deck is None
    assert p.next(obs(Screen.SUPPORT_FORMATION), CTX) == Do("open_borrow")


def test_deck_paging_is_a_plain_tap_on_support_formation() -> None:
    e = GRAPH.edge("deck_next")
    assert e.src is Screen.SUPPORT_FORMATION and Screen.SUPPORT_FORMATION in e.dst and not e.commit


def test_every_owned_trainee_has_a_deck_from_the_run_plan() -> None:
    ROOT = Path(__file__).resolve().parents[2]
    from umabot.policy.start import trainee_deck
    from umabot.policy.trainees.plan import load_plans

    owned = json.loads((ROOT / "data" / "owned_trainees.json").read_text(encoding="utf-8"))["trainees"]
    names = [t if isinstance(t, str) else t.get("name") or t.get("card") for t in owned]
    decks = {trainee_deck(n) for n in names}
    assert decks <= {"Speed", "Speed-V", "Medium", "Medium-T", "Long", "Long-K"}
    assert trainee_deck("[Gilded Shrine to Glory] Kitasan Black") == "Long-K"
    assert trainee_deck("[Wild Top Gear] Vodka") == "Speed-V"
    assert trainee_deck("[Tach-nology] Agnes Tachyon") == "Medium-T"
    assert trainee_deck("not a card") is None
    assert {p.card for p in load_plans()} >= set(names)


def test_the_brute_force_never_taps_the_trainee_already_selected(tmp_path: Path) -> None:
    """Live 2026-11-22: a tap on the selected trainee's cell changes nothing (no_effect: recovery and a game restart).
    The starter skips the cell with the selection brackets, in its guess and in the cell-by-cell search."""
    roster = ["[A] a", "[B] b", "[C] c", "[Gilded Shrine to Glory] Kitasan Black"]  # her guess: cell 4
    p, _ = starter(tmp_path, trainee=lambda f: "[C] c", selected_cell=lambda f: 4, grid_ends=lambda f: (True, True))
    p.roster = roster
    steps = [p.next(obs(Screen.TRAINEE_SELECT), CTX) for _ in range(9)]
    assert Do("trainee_cell_4") not in steps
    assert steps[0] == Do("trainee_cell_1")


def test_back_on_scenario_select_the_grid_search_starts_over(tmp_path: Path) -> None:
    """Live 2026-11-22: after a recovery took the game back to Scenario Select, the starter went on with its old count
    of drags down and tapped cells of a grid the game had reopened elsewhere. The search starts over from there."""
    p, _ = starter(tmp_path, trainee=lambda f: "[C] c", grid_ends=lambda f: (True, False))
    p.roster = ["[A] a"] * 12 + ["[Gilded Shrine to Glory] Kitasan Black"]  # row 3, col 3: one drag, then cell 8
    first = [p.next(obs(Screen.TRAINEE_SELECT), CTX) for _ in range(3)]
    assert first == [Do("trainee_grid_down"), Do("trainee_cell_8"), Do("trainee_cell_1")]
    assert p.next(obs(Screen.SCENARIO_SELECT), CTX) == Do("scenario_next")
    again = [p.next(obs(Screen.TRAINEE_SELECT), CTX) for _ in range(3)]
    assert again == first


def test_after_a_wrong_guess_the_search_starts_at_the_top(tmp_path: Path) -> None:
    """Live 2026-11-22: the roster file's order no longer matched the game's grid; the guess (three rows down) missed
    and the cell-by-cell search went on from there, downwards only, so Sakura Bakushin O in a top row was never tapped.
    After a missed guess the grid goes back to its top and the search starts there."""
    pos = [0]  # the grid's top shown row, as the fake game scrolls
    p, _ = starter(tmp_path, trainee=lambda f: "[C] c", grid_ends=lambda f: (pos[0] == 0, pos[0] >= 5))
    p.roster = ["[A] a"] * 17 + ["[Gilded Shrine to Glory] Kitasan Black"]  # row 3: the guess drags down twice
    tapped_at_top = []
    for _ in range(120):  # the rows below the guess are searched first, then the top
        step = p.next(obs(Screen.TRAINEE_SELECT), CTX)
        if step == Do("trainee_grid_down"):
            pos[0] += 1
        elif step == Do("trainee_grid_up"):
            pos[0] = max(0, pos[0] - 1)
        elif isinstance(step, Do) and step.edge_id.startswith("trainee_cell_") and pos[0] == 0:
            tapped_at_top.append(step.edge_id)
        if len(tapped_at_top) == 10:
            break
    assert tapped_at_top == [f"trainee_cell_{n}" for n in range(1, 11)]


def test_the_named_deck_is_recorded_for_the_career_once_selected(tmp_path: Path) -> None:  # master prompt R-1
    recorded: list[tuple[str, str]] = []
    names = iter(["Speed", "long-k"])
    p, _ = starter(tmp_path, deck_name=lambda f: next(names))
    p.deck = "Long-K"
    p.record_deck = lambda career, deck: recorded.append((career, deck))
    assert p.next(obs(Screen.SUPPORT_FORMATION), CTX) == Do("deck_next")
    assert recorded == []  # not the named deck yet
    assert p.next(obs(Screen.SUPPORT_FORMATION), CTX) == Do("open_borrow")
    assert recorded == [("c1", "Long-K")]  # the plan's name, once, for this career
    p.next(obs(Screen.SUPPORT_FORMATION), CTX)
    assert recorded == [("c1", "Long-K")]


def test_without_a_named_deck_nothing_is_recorded(tmp_path: Path) -> None:
    recorded: list[tuple[str, str]] = []
    p, _ = starter(tmp_path)
    p.record_deck = lambda career, deck: recorded.append((career, deck))
    assert p.next(obs(Screen.SUPPORT_FORMATION), CTX) == Do("open_borrow")
    assert recorded == []
