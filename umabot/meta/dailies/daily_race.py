"""The daily races (M7 dailies, plan Task 7): the free tickets spent on Moonlight Sho (Monies).

Race menu -> Daily Program -> Daily Races -> Moonlight Sho (Monies), never Jupiter Cup -> the topmost unlocked
difficulty row (the edge taps the first race card; a locked row is dimmed under its requirement and doesn't match) ->
Race Details' Race! -> Runner Selection, confirmed only when the selected veteran is `dailies.runner` (the bot never
changes the pick: another name, no name set or a name it can't read pauses) -> the line-up's Next -> Items Selected,
confirmed only with both item slots empty (one ticket) -> the career's race screens: View Results, or while it is
padlocked (a race never won) the race itself, Race Playback confirmed, skipped to the placing -> the result's Next ->
the rewards with Race Again. Race Again keeps the race and the runner; with no ticket left it opens "Purchase Daily
Race Ticket" (the edge names it), answered with Cancel: the registry's Cancel tap, never OK. Then out to the Race
menu, and the flow is done.
"""

from __future__ import annotations

from umabot.meta.dailies.base import MAX_UNSURE, UNSURE_WAIT_S, DailyContext, items_left_empty, opened, pause
from umabot.navigation.navigator import Observation
from umabot.perception.classify.screens import Screen
from umabot.perception.readers.base import Unsure
from umabot.supervisor.bot import Cancel, Confirm, Do, Go, Hold, Step

LOAD_WAIT_S = 0.5
SKIP_WAIT_S = 0.5
LOCK_VIEW_RESULTS = "lock_view_results"
RACE_SKIP, RACE_SKIP_LAND = "race_skip", "race_skip_land"
LINEUP_RACE_LAND = "lineup_race_land"
NEXT = "next_button"
# The daily races give 3 free tickets a day (Daily Races n/3); a sixth Items Selected in one run means the done signal
# was missed: pause
MAX_RACES = 5

STEPS = {
    Screen.DAILY_PROGRAMS: "open_daily_races",
    Screen.DAILY_RACES: "open_monies",
    Screen.DAILY_DIFFICULTY: "pick_difficulty",
    Screen.DAILY_LINEUP: "daily_lineup_next",
    Screen.RACE_PLACING: "tap_placing",
}
DAILY_SCREENS = frozenset(
    {
        Screen.DAILY_PROGRAMS,
        Screen.DAILY_RACES,
        Screen.DAILY_DIFFICULTY,
        Screen.RUNNER_SELECT,
        Screen.DAILY_LINEUP,
        Screen.DAILY_REWARDS,
    }
)
OURS = ("race_details", "items_selected", "race_playback", "ticket_purchase")


class DailyRaceFlow:
    name = "daily_races"

    def __init__(self) -> None:
        self.races = 0  # Items Selected confirmed this run (one ticket each)
        self.out = False  # the ticket prompt came: no more races today
        self.unsure = 0  # runner name reads refused in a row

    def step(self, obs: Observation, dx: DailyContext) -> Step | None:
        if obs.dialog is not None:
            return self._dialog(obs, dx)
        screen = obs.screen
        if screen is Screen.LOADING:
            return Hold(LOAD_WAIT_S)
        if self.out:
            if screen in (Screen.RACE_MENU, Screen.HOME):
                return None
            if screen is Screen.DAILY_REWARDS:
                return Do("daily_rewards_next")  # never Race Again again
            if screen in DAILY_SCREENS:
                return Go(Screen.RACE_MENU)
            pause(dx, obs, f"daily races: done, but on {screen.value}, which isn't on the way out")
        match screen:
            case Screen.HOME:
                return Do("open_race_tab")
            case Screen.RACE_MENU:
                return Do("open_daily_program")
            case Screen.RUNNER_SELECT:
                return self._runner(obs, dx)
            case Screen.PADDOCK:
                # never the locked View Results: it only opens Unlock Requirements
                return Do("watch_race") if dx.has(obs.frame, LOCK_VIEW_RESULTS) else Do("view_results")
            case Screen.RACE_LINEUP:
                return Do("start_race_land") if dx.has(obs.frame, LINEUP_RACE_LAND) else Do("start_race")
            case Screen.RACE_VIEW:
                if dx.has(obs.frame, RACE_SKIP):
                    return Do("race_skip")
                if dx.has(obs.frame, RACE_SKIP_LAND):
                    return Do("race_skip_land")
                return Hold(SKIP_WAIT_S)  # hidden while the gate opens, dimmed while a skip plays
            case Screen.RESULT:
                if not dx.has(obs.frame, NEXT):
                    pause(dx, obs, "daily races: a result with no Next")
                return Do("result_next")
            case Screen.DAILY_REWARDS:
                return Do("race_again_daily")
        edge = STEPS.get(screen)
        if edge is None:
            pause(dx, obs, f"daily races has no step for {screen.value}")
        return Do(edge)

    def _runner(self, obs: Observation, dx: DailyContext) -> Step:
        want = dx.cfg.runner
        if not want:
            pause(dx, obs, "daily races: no runner set (dailies.runner): pick the runner once by hand, then name it")
        try:
            name = dx.runner_name(obs.frame)
        except Unsure as e:
            self.unsure += 1
            if self.unsure >= MAX_UNSURE:
                pause(dx, obs, f"daily races: the selected runner can't be read ({e})")
            return Hold(UNSURE_WAIT_S)
        self.unsure = 0
        if name.casefold() != want.casefold():
            pause(dx, obs, f"daily races: the game has {name!r} selected, not {want!r}: pick the runner by hand")
        return Do("runner_confirm")

    def _dialog(self, obs: Observation, dx: DailyContext) -> Step:
        assert obs.dialog is not None
        did = obs.dialog.id
        if did not in OURS or did != opened(dx):
            pause(dx, obs, f"daily races: dialog {did} not opened by this run")
        if did == "items_selected":
            if self.races >= MAX_RACES:
                pause(dx, obs, f"daily races: {self.races} races already: more races than the tickets allow")
            if not items_left_empty(obs, dx):
                pause(dx, obs, "daily races: Items Selected shows an item: the bot never uses one")
            self.races += 1
            dx.log(f"dailies: daily race {self.races}")
            return Confirm()
        if did == "ticket_purchase":
            self.out = True
            dx.log(f"dailies: daily races: tickets spent after {self.races} races; purchase declined (Cancel)")
            return Cancel()
        return Confirm()  # race_details (opens Runner Selection), race_playback (Portrait; the navigator checks it)
