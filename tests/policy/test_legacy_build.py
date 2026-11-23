"""Set up build's picker inside the career starter: fake readers on blank frames; the list's readers themselves are
tested on the laptop's frames in tests/perception/test_legacy_list.py."""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest

from umabot.legacy.builds import Build, BuildPlan, plan_build
from umabot.legacy.store import Legacy
from umabot.perception.classify.screens import Screen
from umabot.perception.readers.base import Unsure
from umabot.perception.readers.legacy_list import CellLabel, ListBar
from umabot.policy.start import StartPolicy
from umabot.supervisor.bot import Confirm, Do

from tests.policy.test_start_policy import CTX, GRAPH, KITASAN, Career, obs, readers

T = "2026-01-01 00:00:"


def leg(tid: int, card: int, pink: tuple[str, int], blue: tuple[str, int] = ("speed", 1), own: bool = True) -> Legacy:
    key = f"own:{tid}" if own else f"guest:{tid}:1"
    return Legacy(key, own, card, 0, {pink[0]: pink[1]}, ({}, {}), created=f"{T}{tid:02d}", blue=blue)


# twelve own veterans (rows 0-2 of the list: Remove + 4, then 5, then 3) and two guests; Kitasan Black is chara 1068
OWN = [leg(i, 100100 + i * 100, ("turf", 1)) for i in range(1, 13)]
OWN[6] = leg(7, 100800, ("dirt", 3), ("power", 2))  # position 7: row 1, column 2
OWN[10] = leg(11, 101200, ("dirt", 2), ("wit", 1))  # position 11: row 2, column 1
GUESTS = [leg(50, 106900, ("late", 1), own=False), leg(51, 102200, ("dirt", 3), ("stamina", 3), own=False)]
LEGS = OWN + GUESTS
PLAN = plan_build(LEGS, Build(("dirt",)), trainee_chara=1068)


def labels_for(plan: BuildPlan, tab: str, row: int, descending: bool = False) -> list[CellLabel]:
    out = []
    for leg_ in plan.row_legacies(tab, row, descending):  # type: ignore[arg-type]
        if leg_ is None:
            out.append(CellLabel(None, None, False))
        else:
            ((spark, stars),) = leg_.pinks.items()
            out.append(CellLabel(leg_.blue, (spark, stars), False))
    return out


class FakeList:
    """The game's list as the readers see it: a tab, a view row, a selection, slots."""

    def __init__(self, plan: BuildPlan) -> None:
        self.plan = plan
        self.tab = "veteran"
        self.row = 0
        self.selected: int | None = None
        self.filled = {1: False, 2: False}
        self.ascending = True
        self.sort = "date acquired"
        self.filters_on = False
        self.lie: dict[tuple[str, int, int], CellLabel] = {}  # (tab, row, col) -> what the cell shows instead
        self.unreadable: set[tuple[str, int, int]] = set()

    def cell(self, f: object, col: int) -> CellLabel:
        if (self.tab, self.row, col) in self.unreadable and self.filled[1]:  # tagged "Legacy 1" once in slot 1
            raise Unsure("legacy_cell", "a Legacy 1 tag over it")
        return self.lie.get((self.tab, self.row, col)) or labels_for(self.plan, self.tab, self.row, not self.ascending)[col]

    def max_row(self) -> int:
        """The last row that can be the top row: the list shows two rows and stops at its end."""
        n = sum(1 for leg_ in self.plan.legs if leg_.own == (self.tab == "veteran"))
        return max(0, n // 5 - 1)

    def readers(self, **over: object):  # type: ignore[no-untyped-def]
        base = readers(
            legacy_empty=lambda f: not all(self.filled.values()),
            slot_filled=lambda f, s: self.filled[s],
            list_tab=lambda f: self.tab,
            list_bar=lambda f: ListBar(self.filters_on, self.sort, self.ascending),
            list_at_top=lambda f: self.row == 0,
            cell_label=self.cell,
            list_selected=lambda f: self.selected,
        )
        return dataclasses.replace(base, **over)


def picker(tmp_path: Path, game: FakeList, plan: BuildPlan | None = PLAN, notes: list[str] | None = None,
           **over: object) -> StartPolicy:
    notes = notes if notes is not None else []
    return StartPolicy(Career(), KITASAN, game.readers(**over), tmp_path, log=lambda s: None,
                       build_targets=lambda: plan, notify=notes.append)


def play(p: StartPolicy, game: FakeList, steps: int = 60) -> list[object]:
    """Runs the starter against the fake list until it leaves Legacy Select; returns every step."""
    screen, seen = Screen.LEGACY_SELECT, []
    open_slot = 0
    for _ in range(steps):
        dialog = "legacy_auto_select" if seen and seen[-1] == Do("legacy_auto_select") else None
        step = p.next(obs(screen, dialog), CTX)
        seen.append(step)
        if step == Do("legacy_next") or isinstance(step, Confirm):
            if isinstance(step, Confirm):
                game.filled = {1: True, 2: True}
                continue
            return seen
        assert isinstance(step, Do), step
        e = step.edge_id
        if e == "legacy_reset":
            game.filled = {1: False, 2: False}
        elif e.startswith("legacy_open_"):
            open_slot, screen, game.row, game.selected = int(e[-1]), Screen.LEGACY_LIST, 0, None
        elif e.startswith("legacy_tab_"):
            game.tab, game.row, game.selected = e.removeprefix("legacy_tab_"), 0, None
        elif e == "legacy_list_order":
            game.ascending, game.row = not game.ascending, 0
        elif e == "legacy_list_down":
            assert game.row < game.max_row(), "dragged past the list's end"
            game.row += 1
        elif e == "legacy_list_up":
            game.row = max(0, game.row - 1)
        elif e.startswith("legacy_list_col_"):
            game.selected = int(e[-1])
        elif e == "legacy_list_confirm":
            game.filled[open_slot], screen = True, Screen.LEGACY_SELECT
        elif e == "legacy_list_back":
            screen = Screen.LEGACY_SELECT
        assert GRAPH.edge(e).src is (Screen.LEGACY_LIST if e.startswith(("legacy_list", "legacy_tab")) else Screen.LEGACY_SELECT), e
    raise AssertionError(f"no end in {steps} steps: {seen[-6:]}")


def edges(seen: list[object]) -> list[str]:
    return [s.edge_id for s in seen if isinstance(s, Do)]


def test_the_plan_is_what_the_picker_should_reach() -> None:
    (t1, t2) = PLAN.targets
    assert (t1.slot, t1.tab, t1.position, t1.legacy.key) == (1, "veteran", 7, "own:7")
    assert (t2.slot, t2.tab, t2.position, t2.legacy.key) == (2, "guests", 2, "guest:51:1")


def test_no_build_is_todays_auto_select(tmp_path: Path) -> None:
    game = FakeList(PLAN)
    p = picker(tmp_path, game, plan=None)
    assert p.next(obs(Screen.LEGACY_SELECT), CTX) == Do("legacy_auto_select")


def test_build_resets_then_fills_both_slots(tmp_path: Path) -> None:
    game = FakeList(PLAN)
    game.filled = {1: True, 2: True}  # whatever the last career left
    notes: list[str] = []
    seen = edges(play(picker(tmp_path, game, notes=notes), game))
    assert seen == [
        "legacy_reset",
        "legacy_open_1", "legacy_list_down", "legacy_list_col_2", "legacy_list_confirm",  # position 7: row 1, col 2
        "legacy_open_2", "legacy_tab_guests", "legacy_list_col_2", "legacy_list_confirm",  # guest position 2
        "legacy_next",
    ]
    assert notes == []


def test_a_target_two_rows_down_takes_two_drags(tmp_path: Path) -> None:
    own = many_own(30)  # rows 0-6; position 11 is row 2 Asc (Desc would be row 4)
    own[10] = leg(11, 109900, ("dirt", 3), ("power", 3))
    plan = plan_build(own + GUESTS, Build(("dirt",)), trainee_chara=1068)
    assert plan.targets[0].position == 11
    game = FakeList(plan)
    seen = edges(play(picker(tmp_path, game, plan=plan), game))
    assert seen[:5] == ["legacy_open_1", "legacy_list_down", "legacy_list_down", "legacy_list_col_1", "legacy_list_confirm"]


def test_list_put_back_to_ascending(tmp_path: Path) -> None:
    game = FakeList(PLAN)
    game.ascending = False
    seen = edges(play(picker(tmp_path, game), game))
    assert seen[:3] == ["legacy_open_1", "legacy_list_order", "legacy_list_down"]
    assert seen[-1] == "legacy_next"


def test_a_list_opened_mid_way_goes_up_first(tmp_path: Path) -> None:
    game = FakeList(PLAN)
    p = picker(tmp_path, game)
    assert p.next(obs(Screen.LEGACY_SELECT), CTX) == Do("legacy_open_1")
    game.row = 2  # the game kept the list scrolled
    assert p.next(obs(Screen.LEGACY_LIST), CTX) == Do("legacy_list_up")


@pytest.mark.parametrize("what", ["filters", "sort"])
def test_a_filtered_or_resorted_list_falls_back(tmp_path: Path, what: str) -> None:
    game = FakeList(PLAN)
    if what == "filters":
        game.filters_on = True
    else:
        game.sort = "rating"
    notes: list[str] = []
    seen = edges(play(picker(tmp_path, game, notes=notes), game))
    assert seen == ["legacy_open_1", "legacy_list_back", "legacy_auto_select", "legacy_next"]
    assert len(notes) == 1 and "build not applied" in notes[0]


def test_cell_mismatch_retries_once_then_falls_back(tmp_path: Path) -> None:
    game = FakeList(PLAN)
    game.lie[("veteran", 1, 4)] = CellLabel(("guts", 3), ("long", 3), False)  # a veteran the store doesn't know
    notes: list[str] = []
    seen = edges(play(picker(tmp_path, game, notes=notes), game))
    assert seen == [
        "legacy_open_1", "legacy_list_down", "legacy_list_back",
        "legacy_open_1", "legacy_list_down", "legacy_list_back",
        "legacy_auto_select", "legacy_next",
    ]
    assert len(notes) == 1 and "row" in notes[0]


def test_half_success_falls_back(tmp_path: Path) -> None:
    game = FakeList(PLAN)
    game.lie[("guests", 0, 2)] = CellLabel(("speed", 1), ("turf", 1), False)  # the guest's cell isn't the guest
    notes: list[str] = []
    seen = edges(play(picker(tmp_path, game, notes=notes), game))
    assert seen[:5] == ["legacy_open_1", "legacy_list_down", "legacy_list_col_2", "legacy_list_confirm", "legacy_open_2"]
    assert seen[-2:] == ["legacy_auto_select", "legacy_next"]  # Auto-Select fills both slots
    assert len(notes) == 1


def test_unsure_in_picker_falls_back_not_pause(tmp_path: Path) -> None:
    game = FakeList(PLAN)

    def bad(f: object, col: int) -> CellLabel:
        raise Unsure("legacy_cell", "unreadable")

    notes: list[str] = []
    seen = edges(play(picker(tmp_path, game, notes=notes, cell_label=bad), game))
    assert seen[-2:] == ["legacy_auto_select", "legacy_next"] and len(notes) == 1


def test_targets_error_is_no_build(tmp_path: Path) -> None:
    game = FakeList(PLAN)

    def broken() -> BuildPlan:
        raise ValueError("fewer than two legacies to pick from")

    p = StartPolicy(Career(), KITASAN, game.readers(), tmp_path, log=lambda s: None, build_targets=broken)
    assert p.next(obs(Screen.LEGACY_SELECT), CTX) == Do("legacy_auto_select")


def test_guest_tab_for_guest_target(tmp_path: Path) -> None:
    game = FakeList(PLAN)
    seen = edges(play(picker(tmp_path, game), game))
    i = seen.index("legacy_open_2")
    assert seen[i + 1] == "legacy_tab_guests"


def test_a_marked_target_cell_falls_back(tmp_path: Path) -> None:
    game = FakeList(PLAN)
    game.lie[("veteran", 1, 2)] = CellLabel(None, None, True)  # the target shows a Trainee/Duplicate banner
    notes: list[str] = []
    seen = edges(play(picker(tmp_path, game, notes=notes), game))
    assert "legacy_list_col_2" not in seen[:4] and seen[-2:] == ["legacy_auto_select", "legacy_next"]


def many_own(n: int) -> list[Legacy]:
    return [leg(i, 100100 + (i % 40) * 100, ("turf", 1 + i % 3), ("speed", 1 + i % 2)) for i in range(1, n + 1)]


def test_a_target_near_the_end_is_counted_from_the_end(tmp_path: Path) -> None:
    own = many_own(20)
    own[18] = leg(19, 109900, ("dirt", 3), ("power", 3))  # position 19 of 20: the last row (3), never the top row
    plan = plan_build(own + GUESTS, Build(("dirt",)), trainee_chara=1068)
    assert plan.targets[0].position == 19
    game = FakeList(plan)
    seen = edges(play(picker(tmp_path, game, plan=plan), game))
    # Desc: position 19 of 20 is Desc cell 2 (row 0)
    assert seen[:4] == ["legacy_open_1", "legacy_list_order", "legacy_list_col_2", "legacy_list_confirm"]
    assert seen[-1] == "legacy_next"


def test_a_recovery_during_the_picker_gives_up(tmp_path: Path) -> None:
    from umabot.supervisor.bot import BotContext

    game = FakeList(PLAN)
    notes: list[str] = []
    p = picker(tmp_path, game, notes=notes)
    assert p.next(obs(Screen.LEGACY_SELECT), CTX) == Do("legacy_open_1")
    rec = BotContext("c1", None, None, None, recovered="no_effect:legacy_list_down")
    assert p.next(obs(Screen.LEGACY_LIST), rec) == Do("legacy_list_back")
    assert p.next(obs(Screen.LEGACY_SELECT), CTX) == Do("legacy_auto_select")
    assert len(notes) == 1 and "recovery" in notes[0]


def test_the_other_slots_legacy_is_not_read(tmp_path: Path) -> None:
    # no guest with stars: both slots own, on the same row; the slot-1 legacy wears a "Legacy 1" tag the reader can't
    # read (live Desc frame, 2026-11-22)
    own = [leg(i, 100100 + i * 100, ("turf", 1)) for i in range(1, 9)]
    own[1] = leg(2, 100200, ("dirt", 3))
    own[2] = leg(3, 100300, ("dirt", 2))
    plan = plan_build(own, Build(("dirt",)), trainee_chara=1068)
    assert [t.position for t in plan.targets] == [2, 3]
    game = FakeList(plan)
    game.unreadable = {("veteran", 0, 2)}  # unreadable once slot 1 holds it
    p = picker(tmp_path, game, plan=plan)
    seen = edges(play(p, game))
    assert seen[-1] == "legacy_next" and "legacy_auto_select" not in seen
