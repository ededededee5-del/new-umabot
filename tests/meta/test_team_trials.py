"""M7 dailies Task 6: the Team Trials flow, step by step on the live frames of 2026-11-21."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.meta.dailies_rig import REG, dx, first, obs
from umabot.core.config import DailiesConfig
from umabot.meta.dailies.team_trials import MAX_RUNS, TeamTrialsFlow
from umabot.navigation.navigator import PauseRequested
from umabot.perception.classify.screens import Screen
from umabot.supervisor.bot import Cancel, Confirm, Do, Go, Hold

RESULT_WITH_RACE_AGAIN = "screens/tt_result/live-20261121-76415df4265f.png"
RESULT_FIRST_NEXT = "screens/tt_result/live-20261121-c61ec4de78ea.png"  # before WINNINGS: Next only


def test_one_run_walks_from_home_to_race_again(tmp_path: Path) -> None:
    f, d = TeamTrialsFlow(), dx(tmp_path, DailiesConfig(team_trials=True, banner=2))
    walk = [
        (Screen.HOME, first("screens/home"), Do("open_race_tab")),
        (Screen.RACE_MENU, first("screens/race_menu"), Do("open_team_trials")),
        (Screen.TT_CLASS_PROMOTION, first("screens/tt_class_promotion"), Do("tt_class_promotion_next")),
        (Screen.TT_TOP, first("screens/tt_top"), Do("team_race")),
        (Screen.TT_OPPONENTS, first("screens/tt_opponents"), Do("pick_banner_2")),  # the owner's banner
        (Screen.TT_MATCHUP, first("screens/tt_matchup"), Do("matchup_next")),
        (Screen.TT_RACES, first("screens/tt_races"), Do("see_all_results")),
        (Screen.TT_CUTIN, first("screens/tt_cutin"), Do("tt_skip")),
        (Screen.TT_FINISHED, first("screens/tt_finished"), Do("tt_finished_next")),
        (Screen.TT_HIGH_SCORE, first("screens/tt_high_score"), Do("tt_high_score_tap")),
        (Screen.TT_RESULT, RESULT_FIRST_NEXT, Do("tt_result_next")),
        (Screen.TT_WINNINGS, first("screens/tt_winnings"), Do("tt_winnings_next")),
        (Screen.TT_RESULT, RESULT_WITH_RACE_AGAIN, Do("race_again_tt")),
    ]
    for screen, rel, want in walk:
        assert f.step(obs(screen, rel), d) == want, screen.value
    assert f.step(obs(Screen.LOADING), d) == Hold(0.5)


def test_items_selected_is_confirmed_with_both_slots_empty_and_counts_a_run(tmp_path: Path) -> None:
    f, d = TeamTrialsFlow(), dx(tmp_path, opened="items_selected")
    assert f.step(obs(Screen.DIALOG, first("dialogs/items_selected"), "items_selected"), d) == Confirm()
    assert f.runs == 1


def test_an_item_slot_filled_pauses(tmp_path: Path) -> None:
    f, d = TeamTrialsFlow(), dx(tmp_path, opened="items_selected")
    d.count = lambda frame, name: 1  # one slot shows an item
    with pytest.raises(PauseRequested, match="item"):
        f.step(obs(Screen.DIALOG, first("dialogs/items_selected"), "items_selected"), d)
    assert f.runs == 0


def test_items_selected_not_opened_by_this_run_pauses(tmp_path: Path) -> None:
    f, d = TeamTrialsFlow(), dx(tmp_path, opened=None)
    with pytest.raises(PauseRequested):
        f.step(obs(Screen.DIALOG, first("dialogs/items_selected"), "items_selected"), d)


def test_rp_restore_answers_no_and_ends(tmp_path: Path) -> None:
    f = TeamTrialsFlow()
    d = dx(tmp_path, opened="rp_restore")
    assert f.step(obs(Screen.DIALOG, first("dialogs/rp_restore"), "rp_restore"), d) == Cancel()  # its registry No
    assert REG.get("rp_restore").button == "no_button"  # what Navigator.cancel taps: never Restore
    d.ctx = None
    # out of RP: Race Again is never tapped again; out by Next, back to the Race menu, then done
    assert f.step(obs(Screen.TT_RESULT, RESULT_WITH_RACE_AGAIN), d) == Do("tt_result_next")
    assert f.step(obs(Screen.TT_TOP, first("screens/tt_top")), d) == Go(Screen.RACE_MENU)
    assert f.step(obs(Screen.RACE_MENU, first("screens/race_menu")), d) is None
    assert f.step(obs(Screen.HOME, first("screens/home")), d) is None


def test_daily_sale_is_cancelled_never_shop(tmp_path: Path) -> None:
    # The sale after a run is the navigator's (an info interrupt: Cancel); it never reaches the flow as its own. If it
    # did, the flow pauses rather than confirm anything.
    spec = REG.get("daily_sale")
    assert (spec.kind, spec.action, spec.button) == ("info", "tap", "cancel_button")
    with pytest.raises(PauseRequested):
        TeamTrialsFlow().step(obs(Screen.DIALOG, first("dialogs/daily_sale"), "daily_sale"), dx(tmp_path))


def test_unknown_screen_pauses(tmp_path: Path) -> None:
    for screen in (Screen.UNKNOWN, Screen.POPUP, Screen.CAREER_TURN, Screen.DAILY_RACES):
        with pytest.raises(PauseRequested):
            TeamTrialsFlow().step(obs(screen), dx(tmp_path))


def test_more_runs_than_rp_allows_pauses(tmp_path: Path) -> None:
    f, d = TeamTrialsFlow(), dx(tmp_path, opened="items_selected")
    f.runs = MAX_RUNS
    with pytest.raises(PauseRequested, match="runs"):
        f.step(obs(Screen.DIALOG, first("dialogs/items_selected"), "items_selected"), d)


@pytest.mark.parametrize("banner", [1, 2, 3])
def test_the_configured_banner_is_picked(tmp_path: Path, banner: int) -> None:
    d = dx(tmp_path, DailiesConfig(team_trials=True, banner=banner))
    assert TeamTrialsFlow().step(obs(Screen.TT_OPPONENTS, first("screens/tt_opponents")), d) == Do(
        f"pick_banner_{banner}"
    )
