"""M7 dailies Task 8: the gift box and every mission tab, on the live frames of 2026-11-21.

The collect flow is driven against a small fake of the game: what each tap does to the selected tab and to each
tab's Collect All. The frames are real fixtures (for the templates the flow checks); the two readers are the fake's.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pytest

from tests.meta.dailies_rig import LIB, dx, first, image, obs
from tests.navigation.test_graph_catalogue import GRAPH
from umabot.device.port import Frame
from umabot.meta.dailies.collect import EVENT_TABS, MISSION_TABS, CollectFlow
from umabot.navigation.navigator import Observation, PauseRequested
from umabot.perception.classify.screens import Screen
from umabot.perception.readers.base import Unsure
from umabot.supervisor.bot import Do, Hold

MISSIONS = first("screens/missions")
EVENT_LIST = first("screens/event_missions_list")
EVENT = first("screens/event_missions")
GIFT = first("screens/gift_box")
HOME = first("screens/home")


def without_event_button(rel: str) -> np.ndarray:
    """A missions frame on a day with no story event: the Event Missions button painted out."""
    img = image(rel).copy()
    x, y, w, h = LIB.meta["event_missions_button"]["search"]
    img[y : y + h, x : x + w] = 235
    return img


@dataclass
class FakeGame:
    """Which screen is up, which tab is selected, and how many Collect Alls each tab (and the gift box) still has."""

    screen: Screen = Screen.HOME
    tab: str = "daily"
    gifts: int = 1
    pending: dict[str, int] = field(
        default_factory=lambda: (
            {"daily": 1, "main": 0, "titles": 1, "special": 0, "e:daily": 1, "e:titles": 0} | {"e:limited": 1}
        )
    )
    event_button: bool = True
    taps: list[str] = field(default_factory=list)

    def key(self) -> str:
        return ("e:" if self.screen is Screen.EVENT_MISSIONS else "") + self.tab

    def frame(self) -> np.ndarray | str:
        if self.screen is Screen.MISSIONS:
            return MISSIONS if self.event_button else without_event_button(MISSIONS)
        return {
            Screen.HOME: HOME,
            Screen.GIFT_BOX: GIFT,
            Screen.EVENT_MISSIONS_LIST: EVENT_LIST,
            Screen.EVENT_MISSIONS: EVENT,
        }[self.screen]

    def observe(self) -> Observation:
        f = self.frame()
        o = obs(self.screen, f if isinstance(f, str) else None)
        if not isinstance(f, str):
            o = Observation(Frame(f, 1.0, o.frame.viewport), o.guess, None)
        return o

    def collect_enabled(self, frame: Frame) -> bool:
        return (self.gifts if self.screen is Screen.GIFT_BOX else self.pending[self.key()]) > 0

    def mission_tab(self, frame: Frame) -> str:
        return self.tab

    def apply(self, edge: str) -> None:
        self.taps.append(edge)
        assert GRAPH.edge(edge).src is self.screen, f"{edge} from {self.screen.value}"
        if edge == "open_gift_box":
            self.screen = Screen.GIFT_BOX
        elif edge == "gift_collect_all":
            self.gifts -= 1
        elif edge == "gift_box_close":
            self.screen = Screen.HOME
        elif edge == "open_missions":
            self.screen, self.tab = Screen.MISSIONS, "daily"
        elif edge.startswith("mission_tab_") or edge.startswith("event_mission_tab_"):
            self.tab = edge.rsplit("_", 1)[1]
        elif edge in ("missions_collect_all", "event_missions_collect_all"):
            self.pending[self.key()] -= 1
        elif edge == "open_event_missions":
            self.screen = Screen.EVENT_MISSIONS_LIST
        elif edge == "open_story_event_missions":
            self.screen, self.tab = Screen.EVENT_MISSIONS, "daily"
        elif edge == "event_missions_back":
            self.screen = Screen.EVENT_MISSIONS_LIST
        elif edge == "event_missions_list_close":
            self.screen, self.tab = Screen.MISSIONS, "daily"
        elif edge == "missions_back":
            self.screen = Screen.HOME
        else:
            raise AssertionError(f"the fake has no {edge}")


def run(game: FakeGame, tmp_path: Path, limit: int = 60) -> CollectFlow:
    flow = CollectFlow()
    d = dx(tmp_path, mission=game.mission_tab, collect=game.collect_enabled)
    for _ in range(limit):
        step = flow.step(game.observe(), d)
        if step is None:
            return flow
        assert isinstance(step, Do), step
        game.apply(step.edge_id)
    raise AssertionError(f"no end after {limit} steps: {game.taps}")


def test_every_mission_tab_is_visited_once_and_everything_collected(tmp_path: Path) -> None:
    game = FakeGame()
    run(game, tmp_path)

    assert game.screen is Screen.HOME
    assert game.gifts == 0 and all(n == 0 for n in game.pending.values())
    tab_taps = [t for t in game.taps if "_tab_" in t]
    assert len(tab_taps) == len(set(tab_taps))  # no tab tapped twice
    # daily is already selected on opening; every other tab, then the event's, once each
    assert tab_taps == [f"mission_tab_{t}" for t in MISSION_TABS[1:]] + [
        f"event_mission_tab_{t}" for t in EVENT_TABS[1:]
    ]
    assert game.taps[:3] == ["open_gift_box", "gift_collect_all", "gift_box_close"]
    assert game.taps[-1] == "missions_back"


def test_greyed_collect_all_moves_on(tmp_path: Path) -> None:
    game = FakeGame(gifts=0, pending={k: 0 for k in FakeGame().pending})
    run(game, tmp_path)

    assert not [t for t in game.taps if "collect_all" in t]
    assert game.taps[:2] == ["open_gift_box", "gift_box_close"]


def test_no_story_event_skips_the_event_missions(tmp_path: Path) -> None:
    game = FakeGame(event_button=False)
    run(game, tmp_path)

    assert "open_event_missions" not in game.taps
    assert game.pending["e:daily"] == 1  # untouched: there is no event to collect from
    assert game.screen is Screen.HOME


def test_no_edge_from_these_screens_is_an_attempt() -> None:
    # by name and action only: no edge the collect flow could name is an Attempt (a fixed-point tap landing on an
    # Attempt row can't be seen here; Collect All's point is the button under the list, fixtures/screens/missions)
    screens = (Screen.GIFT_BOX, Screen.MISSIONS, Screen.EVENT_MISSIONS_LIST, Screen.EVENT_MISSIONS)
    for edge in [e for s in screens for e in GRAPH.edges_from(s)]:
        assert "attempt" not in str(edge.action).lower(), edge.id
        assert "attempt" not in edge.id, edge.id


def test_collect_all_that_stays_green_pauses(tmp_path: Path) -> None:
    game = FakeGame(gifts=1000)  # Collect All never greys
    with pytest.raises(PauseRequested, match="Collect All"):
        run(game, tmp_path)


def test_a_tab_that_will_not_select_pauses(tmp_path: Path) -> None:
    game = FakeGame(gifts=0, pending={k: 0 for k in FakeGame().pending})
    flow, d = CollectFlow(), dx(tmp_path, mission=lambda f: "daily", collect=game.collect_enabled)
    game.screen = Screen.MISSIONS
    with pytest.raises(PauseRequested, match="tab"):
        for _ in range(10):
            step = flow.step(game.observe(), d)
            assert step == Do("mission_tab_main")


def test_an_unreadable_tab_holds_then_pauses(tmp_path: Path) -> None:
    def unsure(frame: Frame) -> str:
        raise Unsure("mission_tab", "mid-animation")

    flow = CollectFlow()
    flow.gift_done = True
    d = dx(tmp_path, mission=unsure, collect=lambda f: False)
    o = obs(Screen.MISSIONS, MISSIONS)
    assert flow.step(o, d) == Hold(0.5) and flow.step(o, d) == Hold(0.5)
    with pytest.raises(PauseRequested):
        flow.step(o, d)


def test_a_dialog_or_unknown_screen_pauses(tmp_path: Path) -> None:
    d = dx(tmp_path, mission=lambda f: "daily", collect=lambda f: False)
    with pytest.raises(PauseRequested):
        CollectFlow().step(obs(Screen.DIALOG, first("dialogs/rewards_collected"), "rewards_collected"), d)
    for screen in (Screen.UNKNOWN, Screen.POPUP, Screen.TT_TOP, Screen.CAREER_TURN):
        with pytest.raises(PauseRequested):
            CollectFlow().step(obs(screen), d)


def test_the_real_readers_agree_with_the_fixtures(tmp_path: Path) -> None:
    # the default readers of the rig (readers/missions.py) on a missions frame: a tab is read, Collect All decided
    flow, d = CollectFlow(), dx(tmp_path)
    flow.gift_done = True
    step = flow.step(obs(Screen.MISSIONS, MISSIONS), d)
    assert isinstance(step, Do) and (step.edge_id.startswith("mission_tab_") or step.edge_id == "missions_collect_all")


def test_a_mission_tab_whose_collect_all_stays_green_pauses(tmp_path: Path) -> None:  # review S2
    game = FakeGame(gifts=0)
    game.pending["main"] = 1000  # Main's Collect All never greys: tapped forever without the cap
    with pytest.raises(PauseRequested, match="main tab's Collect All"):
        run(game, tmp_path)
    assert game.taps.count("missions_collect_all") == 1 + 3  # daily once, main three times (the cap), then the pause


def test_an_event_list_without_the_story_event_row_closes_and_says_so(tmp_path: Path) -> None:  # review S2, S3
    logs: list[str] = []
    flow, d = CollectFlow(), dx(tmp_path)
    d.log = logs.append
    flow.gift_done = flow.missions_done = True
    blank = obs(Screen.EVENT_MISSIONS_LIST)  # a list with no Story Event row
    assert flow.step(blank, d) == Do("event_missions_list_close")
    assert flow.event_done and any("Story Event" in s for s in logs)
    assert CollectFlow().step(obs(Screen.EVENT_MISSIONS_LIST, EVENT_LIST), d) == Do("open_story_event_missions")


def test_a_dialog_on_a_collect_screen_pauses(tmp_path: Path) -> None:  # review S2: not the "no step" pause
    d = dx(tmp_path, mission=lambda f: "daily", collect=lambda f: False)
    with pytest.raises(PauseRequested, match="dialog"):
        CollectFlow().step(obs(Screen.MISSIONS, MISSIONS, "rewards_collected"), d)


def test_a_loading_screen_that_never_ends_pauses(tmp_path: Path) -> None:  # review nit
    from umabot.meta.dailies.collect import MAX_LOADING_HOLDS

    flow, d = CollectFlow(), dx(tmp_path)
    for _ in range(MAX_LOADING_HOLDS):
        assert flow.step(obs(Screen.LOADING), d) == Hold(0.5)
    with pytest.raises(PauseRequested, match="loading"):
        flow.step(obs(Screen.LOADING), d)
