"""M7 dailies Task 9: the dailies policy runs the switched-on flows in order, then is done."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.meta.dailies_rig import ctx, dx, first, obs
from umabot.core.config import DailiesConfig
from umabot.meta.dailies.base import DailyContext
from umabot.meta.dailies.collect import CollectFlow
from umabot.meta.dailies.policy import DailyPolicy, flows_for
from umabot.navigation.navigator import Observation, PauseRequested
from umabot.perception.classify.screens import Screen
from umabot.supervisor.bot import Do, Done, Go, Step


class Scripted:
    """A flow that names its steps in turn, then is done (None)."""

    def __init__(self, name: str, steps: list[Step]) -> None:
        self.name = name
        self.steps = list(steps)
        self.seen: list[Screen] = []

    def step(self, o: Observation, d: DailyContext) -> Step | None:
        self.seen.append(o.screen)
        return self.steps.pop(0) if self.steps else None


def test_policy_runs_enabled_flows_in_order(tmp_path: Path) -> None:
    a, b = Scripted("a", [Do("a1"), Do("a2")]), Scripted("b", [Do("b1")])
    p = DailyPolicy([a, b], dx(tmp_path))
    home = obs(Screen.HOME, first("screens/home"))
    got = [p.next(home, ctx()) for _ in range(4)]
    assert got == [Do("a1"), Do("a2"), Do("b1"), Done()]
    assert p.finished == ["a", "b"]
    # the look that ends a flow goes straight to the next one: no look is lost between flows
    assert len(a.seen) == 3 and len(b.seen) == 2


def test_the_flows_follow_the_switches_in_the_plans_order() -> None:
    names = lambda cfg: [f.name for f in flows_for(cfg)]  # noqa: E731
    assert names(DailiesConfig(team_trials=True, daily_races=True, collect=True)) == [
        "team_trials",
        "daily_races",
        "collect",
    ]
    assert names(DailiesConfig(collect=True, team_trials=True)) == ["team_trials", "collect"]
    assert names(DailiesConfig()) == []


def test_all_off_is_done_at_once(tmp_path: Path) -> None:
    p = DailyPolicy(flows_for(DailiesConfig()), dx(tmp_path))
    assert p.next(obs(Screen.HOME, first("screens/home")), ctx()) == Done()


def test_the_policy_starts_from_home(tmp_path: Path) -> None:
    # dailies run after a finished career, from Home; anywhere else (the career's end screens) the bot walks Home first
    p = DailyPolicy([Scripted("a", [Do("a1")])], dx(tmp_path))
    assert p.next(obs(Screen.CAREER_COMPLETE), ctx()) == Go(Screen.HOME)
    assert p.next(obs(Screen.HOME, first("screens/home")), ctx()) == Do("a1")


def test_each_look_carries_its_context_to_the_flow(tmp_path: Path) -> None:
    d = dx(tmp_path)
    p = DailyPolicy([Scripted("a", [Do("a1")])], d)
    c = ctx(opened="items_selected")
    p.next(obs(Screen.HOME, first("screens/home")), c)
    assert d.ctx is c


def test_daily_races_end_on_the_race_menu_and_collect_walks_home(tmp_path: Path) -> None:
    assert CollectFlow().step(obs(Screen.RACE_MENU, first("screens/race_menu")), dx(tmp_path)) == Go(Screen.HOME)


def test_a_flow_pause_reaches_the_bot(tmp_path: Path) -> None:
    p = DailyPolicy(flows_for(DailiesConfig(team_trials=True)), dx(tmp_path))
    with pytest.raises(PauseRequested):
        p.next(obs(Screen.TT_TOP, first("screens/tt_top"), "items_selected"), ctx())  # a dialog it didn't open


def test_the_summary_names_what_each_flow_did(tmp_path: Path) -> None:
    flows = flows_for(DailiesConfig(team_trials=True, daily_races=True, collect=True))
    p = DailyPolicy(flows, dx(tmp_path))
    flows[0].runs, flows[1].races = 5, 3  # type: ignore[attr-defined]
    assert p.summary() == {"team_trials": 5, "daily_races": 3, "collect": False, "finished": []}
