"""Team Trials (M7 dailies, plan Task 6): the day's runs until the RP is spent.

Home -> Race tab -> Team Trials (a weekly CLASS PROMOTION first: Next) -> Team Race -> the configured banner ->
the matchup's Next -> Items Selected, confirmed only with both item slots empty (one RP) -> See All Results -> the
cut-ins skipped -> RACE FINISHED, NEW HIGH SCORE, the team result, WINNINGS -> the team result again with Race Again.
Race Again with RP left starts the next run; with none it opens "Not enough RP. Do you want to restore RP?" (the
edge names it), which the flow answers with Cancel: the registry's No (Navigator.cancel), never Restore. Then Next,
back to the Race menu, and the flow is done.

The Daily Sale, Story Unlocked and the class popups are the navigator's (registry interrupts: Cancel / Close); a
dialog this run didn't open never reaches the flow. Anything else it doesn't know pauses.
"""

from __future__ import annotations

from umabot.meta.dailies.base import DailyContext, items_left_empty, opened, pause
from umabot.navigation.navigator import Observation
from umabot.perception.classify.screens import Screen
from umabot.supervisor.bot import Cancel, Confirm, Do, Go, Hold, Step

RACE_AGAIN = "race_again"
LOAD_WAIT_S = 0.5
# RP shows n/5 and refills over the day; a sixth confirm in one run means the done signal was missed: pause
MAX_RUNS = 5

STEPS = {
    Screen.TT_CLASS_PROMOTION: "tt_class_promotion_next",
    Screen.TT_TOP: "team_race",
    Screen.TT_MATCHUP: "matchup_next",
    Screen.TT_RACES: "see_all_results",
    Screen.TT_CUTIN: "tt_skip",
    Screen.TT_FINISHED: "tt_finished_next",
    Screen.TT_HIGH_SCORE: "tt_high_score_tap",
    Screen.TT_WINNINGS: "tt_winnings_next",
}
TT_SCREENS = frozenset({*STEPS, Screen.TT_OPPONENTS, Screen.TT_RESULT})


class TeamTrialsFlow:
    name = "team_trials"

    def __init__(self) -> None:
        self.runs = 0  # Items Selected confirmed this run (one RP each)
        self.out = False  # the RP prompt came: no more runs today

    def step(self, obs: Observation, dx: DailyContext) -> Step | None:
        if obs.dialog is not None:
            return self._dialog(obs, dx)
        screen = obs.screen
        if screen is Screen.LOADING:
            return Hold(LOAD_WAIT_S)
        if self.out:
            if screen in (Screen.RACE_MENU, Screen.HOME):
                return None
            if screen is Screen.TT_RESULT:
                return Do("tt_result_next")  # never Race Again again
            if screen in TT_SCREENS:
                return Go(Screen.RACE_MENU)
            pause(dx, obs, f"team trials: done, but on {screen.value}, which isn't on the way out")
        if screen is Screen.HOME:
            return Do("open_race_tab")
        if screen is Screen.RACE_MENU:
            return Do("open_team_trials")
        if screen is Screen.TT_OPPONENTS:
            return Do(f"pick_banner_{dx.cfg.banner}")
        if screen is Screen.TT_RESULT:
            # first Next (to WINNINGS), then the same screen with Race Again beside Next
            return Do("race_again_tt") if dx.has(obs.frame, RACE_AGAIN) else Do("tt_result_next")
        edge = STEPS.get(screen)
        if edge is None:
            pause(dx, obs, f"team trials has no step for {screen.value}")
        return Do(edge)

    def _dialog(self, obs: Observation, dx: DailyContext) -> Step:
        assert obs.dialog is not None
        did = obs.dialog.id
        if did != opened(dx):
            pause(dx, obs, f"team trials: dialog {did} not opened by this run")
        if did == "items_selected":
            if self.runs >= MAX_RUNS:
                pause(dx, obs, f"team trials: {self.runs} runs already: more runs than the RP allows")
            if not items_left_empty(obs, dx):
                pause(dx, obs, "team trials: Items Selected shows an item: the bot never uses one")
            self.runs += 1
            dx.log(f"dailies: team trials run {self.runs}")
            return Confirm()
        if did == "rp_restore":
            self.out = True
            dx.log(f"dailies: team trials: RP spent after {self.runs} runs; restore declined (No)")
            return Cancel()
        pause(dx, obs, f"team trials has no answer for dialog {did}")
