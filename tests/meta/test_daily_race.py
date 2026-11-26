"""M7 dailies Task 7: the daily race flow, step by step on the live frames of 2026-11-21."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.meta.dailies_rig import LIB, REG, dx, first, image, obs
from tests.navigation.test_graph_catalogue import GRAPH
from umabot.core.config import DailiesConfig
from umabot.device.port import Frame
from umabot.meta.dailies.daily_race import MAX_RACES, DailyRaceFlow
from umabot.navigation.graph import Tap
from umabot.navigation.navigator import PauseRequested
from umabot.perception.classify.screens import Screen
from umabot.perception.readers.base import Unsure
from umabot.supervisor.bot import Cancel, Confirm, Do, Go, Hold

DAILY_PADDOCK = "screens/paddock/live-20261121-330565facb71.png"  # View Results padlocked: never won this one
DAILY_LINEUP_RACE = "screens/race_lineup/live-20261121-92689fa9d376.png"
DAILY_RESULT = "screens/result/live-20261121-c3867a452991.png"


def kitasan(frame: Frame) -> str:
    return "Kitasan Black"


def test_one_race_walks_from_the_race_menu_to_race_again(tmp_path: Path) -> None:
    f, d = DailyRaceFlow(), dx(tmp_path, runner_name=kitasan)
    walk = [
        (Screen.HOME, first("screens/home"), Do("open_race_tab")),
        (Screen.RACE_MENU, first("screens/race_menu"), Do("open_daily_program")),
        (Screen.DAILY_PROGRAMS, first("screens/daily_programs"), Do("open_daily_races")),
        (Screen.DAILY_RACES, first("screens/daily_races"), Do("open_monies")),  # never Jupiter Cup
        (Screen.DAILY_DIFFICULTY, first("screens/daily_difficulty"), Do("pick_difficulty")),
        (Screen.RUNNER_SELECT, first("screens/runner_select"), Do("runner_confirm")),
        (Screen.DAILY_LINEUP, first("screens/daily_lineup"), Do("daily_lineup_next")),
        (Screen.PADDOCK, DAILY_PADDOCK, Do("watch_race")),  # locked View Results: the race is watched
        (Screen.RACE_LINEUP, DAILY_LINEUP_RACE, Do("start_race")),
        (Screen.RACE_VIEW, first("screens/race_view"), Do("race_skip")),
        (Screen.RACE_PLACING, first("screens/race_placing"), Do("tap_placing")),
        (Screen.RESULT, DAILY_RESULT, Do("result_next")),
        (Screen.DAILY_REWARDS, first("screens/daily_rewards"), Do("race_again_daily")),
    ]
    for screen, rel, want in walk:
        assert f.step(obs(screen, rel), d) == want, screen.value


FIRST_UNLOCKED_Y = 688  # both live frames: the top row is locked; the row under it is the hardest unlocked one


def test_topmost_unlocked_row_is_picked() -> None:
    # pick_difficulty taps the first daily_row_card from the top. On both live frames the top row is locked (frame
    # 41121baa5ec2: a locked Normal over Easy; 6d7b99021bed: a locked Hard over Normal and Easy), so the tap must land
    # on the row under it, at y 688, and nothing in the locked row may reach the template's threshold.
    action = GRAPH.edge("pick_difficulty").action
    assert isinstance(action, Tap) and (action.template, action.index) == ("daily_row_card", 1)
    frames = sorted((Path(__file__).resolve().parents[1] / "fixtures" / "screens" / "daily_difficulty").glob("*.png"))
    assert len(frames) == 2
    sx, sy, sw, _ = LIB.meta["daily_row_card"]["search"]
    threshold = LIB.meta["daily_row_card"]["threshold"]
    for path in frames:
        img = image(f"screens/daily_difficulty/{path.name}")
        rows = sorted(LIB.find_all(img, "daily_row_card"), key=lambda m: m.box[1])
        assert rows and rows[0].box[1] == FIRST_UNLOCKED_Y, path.name
        above = LIB.find(img, "daily_row_card", search=(sx, sy, sw, FIRST_UNLOCKED_Y - sy))
        assert above is None, f"{path.name}: the locked row matched ({above}), threshold {threshold}"


def test_wrong_runner_pauses(tmp_path: Path) -> None:
    d = dx(tmp_path, runner_name=lambda frame: "Gold Ship")
    with pytest.raises(PauseRequested, match="Gold Ship"):
        DailyRaceFlow().step(obs(Screen.RUNNER_SELECT, first("screens/runner_select")), d)


def test_no_runner_set_pauses(tmp_path: Path) -> None:
    d = dx(tmp_path, DailiesConfig(daily_races=True, runner=None), runner_name=kitasan)
    with pytest.raises(PauseRequested, match="runner"):
        DailyRaceFlow().step(obs(Screen.RUNNER_SELECT, first("screens/runner_select")), d)


def test_an_unreadable_runner_name_holds_then_pauses(tmp_path: Path) -> None:
    def unsure(frame: Frame) -> str:
        raise Unsure("runner_name", "blurred")

    f, d = DailyRaceFlow(), dx(tmp_path, runner_name=unsure)
    o = obs(Screen.RUNNER_SELECT, first("screens/runner_select"))
    assert f.step(o, d) == Hold(0.5) and f.step(o, d) == Hold(0.5)
    with pytest.raises(PauseRequested):
        f.step(o, d)


def test_race_details_and_items_selected_are_confirmed_only_when_ours(tmp_path: Path) -> None:
    f = DailyRaceFlow()
    assert (
        f.step(obs(Screen.DIALOG, first("dialogs/race_details"), "race_details"), dx(tmp_path, opened="race_details"))
        == Confirm()
    )
    items = obs(Screen.DIALOG, first("dialogs/items_selected"), "items_selected")
    assert f.step(items, dx(tmp_path, opened="items_selected")) == Confirm() and f.races == 1
    with pytest.raises(PauseRequested):
        f.step(items, dx(tmp_path, opened=None))
    filled = dx(tmp_path, opened="items_selected")
    filled.count = lambda frame, name: 1
    with pytest.raises(PauseRequested, match="item"):
        f.step(items, filled)


def test_ticket_prompt_is_cancelled_and_ends(tmp_path: Path) -> None:
    f = DailyRaceFlow()
    prompt = obs(Screen.DIALOG, first("dialogs/ticket_purchase"), "ticket_purchase")
    assert f.step(prompt, dx(tmp_path, opened="ticket_purchase")) == Cancel()
    assert REG.get("ticket_purchase").button == "cancel_button"  # what Navigator.cancel taps: never OK
    d = dx(tmp_path)
    assert f.step(obs(Screen.DAILY_REWARDS, first("screens/daily_rewards")), d) == Do("daily_rewards_next")
    assert f.step(obs(Screen.DAILY_DIFFICULTY, first("screens/daily_difficulty")), d) == Go(Screen.RACE_MENU)
    assert f.step(obs(Screen.RACE_MENU, first("screens/race_menu")), d) is None


def test_locked_view_results_races_instead(tmp_path: Path) -> None:
    d = dx(tmp_path)
    assert DailyRaceFlow().step(obs(Screen.PADDOCK, DAILY_PADDOCK), d) == Do("watch_race")
    unlocked = first("screens/paddock")  # a career paddock without the padlock
    assert not LIB.find(image(unlocked), "lock_view_results")
    assert DailyRaceFlow().step(obs(Screen.PADDOCK, unlocked), d) == Do("view_results")


def test_race_playback_is_confirmed_only_when_ours(tmp_path: Path) -> None:
    o = obs(Screen.DIALOG, first("dialogs/race_playback"), "race_playback")
    assert DailyRaceFlow().step(o, dx(tmp_path, opened="race_playback")) == Confirm()
    with pytest.raises(PauseRequested):
        DailyRaceFlow().step(o, dx(tmp_path))


def test_more_races_than_tickets_pauses(tmp_path: Path) -> None:
    f = DailyRaceFlow()
    f.races = MAX_RACES
    with pytest.raises(PauseRequested, match="races"):
        f.step(
            obs(Screen.DIALOG, first("dialogs/items_selected"), "items_selected"), dx(tmp_path, opened="items_selected")
        )


def test_unknown_screen_pauses(tmp_path: Path) -> None:
    for screen in (Screen.UNKNOWN, Screen.POPUP, Screen.CAREER_TURN, Screen.TT_TOP):
        with pytest.raises(PauseRequested):
            DailyRaceFlow().step(obs(screen), dx(tmp_path))
