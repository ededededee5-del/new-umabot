"""The gift box and the missions (M7 dailies, plan Task 8): every Collect All, receive only.

Home -> the gift box: Collect All while the reader sees it green ("You collected the above presents!" is the
registry's to close; one Collect All takes up to 100 gifts), then Close. Home -> Missions: each tab in turn (Daily,
Main, Titles, Special), its Collect All while green (Rewards Collected is the registry's to close). Then, when the
Event Missions button is there (a day with a story event), Event Missions -> Story Event -> the same for its tabs
(Daily, Titles, Limited-Time), back, Close, back home. A day with no story event has no button: that part is skipped.

A mission's own Collect or Attempt and a gift's own Collect are never tapped (no edge names them). A tab that won't
select, a Collect All that stays green, a read that stays unsure, a dialog or a screen with no step pauses.
"""

from __future__ import annotations

from umabot.meta.dailies.base import MAX_UNSURE, UNSURE_WAIT_S, DailyContext, pause
from umabot.navigation.navigator import Observation
from umabot.perception.classify.screens import Screen
from umabot.perception.readers.base import Unsure
from umabot.supervisor.bot import Do, Go, Hold, Step

LOAD_WAIT_S = 0.5
MISSION_TABS = ("daily", "main", "titles", "special")
EVENT_TABS = ("daily", "titles", "limited")
EVENT_BUTTON = "event_missions_button"
STORY_EVENT_ROW = "story_event_row"
MAX_GIFT_COLLECTS = 10  # 100 gifts each: a box that still has gifts after ten is a button that won't grey
MAX_TAB_COLLECTS = 3  # one Collect All empties a tab: still green after three taps means they don't take: pause
MAX_TAB_TAPS = 3  # taps on one tab that leave another selected: a fourth look pauses
MAX_LOADING_HOLDS = 120  # 60 s of loading screen in a row: the game is stuck, pause (review nit)


class CollectFlow:
    name = "collect"

    def __init__(self) -> None:
        self.gift_done = False
        self.gift_collects = 0
        self.missions_done = False  # every Missions tab collected
        self.event_done = False  # the story event's tabs collected, or no story event today
        self.tab_i = 0  # the next tab to collect, in MISSION_TABS or EVENT_TABS
        self.tab_taps = 0
        self.collects = 0  # Collect Alls on the current tab
        self.unsure = 0
        self.loading = 0  # loading-screen holds in a row

    def step(self, obs: Observation, dx: DailyContext) -> Step | None:
        if obs.dialog is not None:
            pause(dx, obs, f"collect: dialog {obs.dialog.id} reached the flow (the registry closes the reward ones)")
        if obs.screen is not Screen.LOADING:
            self.loading = 0
        match obs.screen:
            case Screen.LOADING:
                self.loading += 1
                if self.loading > MAX_LOADING_HOLDS:
                    pause(dx, obs, f"collect: still loading after {MAX_LOADING_HOLDS * LOAD_WAIT_S:g} s")
                return Hold(LOAD_WAIT_S)
            case Screen.RACE_MENU:
                return Go(Screen.HOME)  # where the daily races (or Team Trials) end
            case Screen.HOME:
                if not self.gift_done:
                    return Do("open_gift_box")
                if not (self.missions_done and self.event_done):
                    return Do("open_missions")
                return None
            case Screen.GIFT_BOX:
                return self._gift(obs, dx)
            case Screen.MISSIONS:
                if self.missions_done:
                    if not self.event_done:
                        if dx.has(obs.frame, EVENT_BUTTON):
                            return Do("open_event_missions")
                        self.event_done = True
                        dx.log("dailies: collect: no Event Missions button (no story event today)")
                    return Do("missions_back")
                return self._tabs(obs, dx, MISSION_TABS, "mission_tab_", "missions_collect_all")
            case Screen.EVENT_MISSIONS_LIST:
                if not self.event_done:
                    if dx.has(obs.frame, STORY_EVENT_ROW):
                        return Do("open_story_event_missions")
                    dx.log("dailies: collect: Event Missions has no Story Event row: its missions skipped")
                self.event_done = True
                return Do("event_missions_list_close")
            case Screen.EVENT_MISSIONS:
                if self.event_done:
                    return Do("event_missions_back")
                return self._tabs(obs, dx, EVENT_TABS, "event_mission_tab_", "event_missions_collect_all")
        pause(dx, obs, f"collect has no step for {obs.screen.value}")

    def _enabled(self, obs: Observation, dx: DailyContext) -> bool | None:
        """Collect All green (True) or greyed (False); None while the read is unsure (the caller holds)."""
        try:
            on = dx.collect_enabled(obs.frame)
        except Unsure as e:
            self._unsure(obs, dx, e)
            return None
        self.unsure = 0
        return on

    def _unsure(self, obs: Observation, dx: DailyContext, e: Unsure) -> None:
        self.unsure += 1
        if self.unsure >= MAX_UNSURE:
            pause(dx, obs, f"collect: a read stays unsure ({e})")

    def _gift(self, obs: Observation, dx: DailyContext) -> Step:
        if self.gift_done:
            return Do("gift_box_close")
        on = self._enabled(obs, dx)
        if on is None:
            return Hold(UNSURE_WAIT_S)
        if not on:
            self.gift_done = True
            dx.log(f"dailies: collect: gift box empty after {self.gift_collects} Collect All")
            return Do("gift_box_close")
        if self.gift_collects >= MAX_GIFT_COLLECTS:
            pause(dx, obs, f"collect: the gift box's Collect All is still green after {self.gift_collects} taps")
        self.gift_collects += 1
        return Do("gift_collect_all")

    def _tabs(self, obs: Observation, dx: DailyContext, tabs: tuple[str, ...], tab_edge: str, collect: str) -> Step:
        try:
            selected = dx.mission_tab(obs.frame)
        except Unsure as e:
            self._unsure(obs, dx, e)
            return Hold(UNSURE_WAIT_S)
        self.unsure = 0
        want = tabs[self.tab_i]
        if selected != want:
            if self.tab_taps >= MAX_TAB_TAPS:
                pause(dx, obs, f"collect: the {want} tab won't select ({selected} stays selected)")
            self.tab_taps += 1
            return Do(tab_edge + want)
        self.tab_taps = 0
        on = self._enabled(obs, dx)
        if on is None:
            return Hold(UNSURE_WAIT_S)
        if on:
            if self.collects >= MAX_TAB_COLLECTS:
                pause(dx, obs, f"collect: the {want} tab's Collect All is still green after {self.collects} taps")
            self.collects += 1
            return Do(collect)
        # this tab is done: the next one, or the end of this list
        dx.log(f"dailies: collect: {tab_edge}{want} done ({self.collects} Collect All)")
        self.collects = 0
        self.tab_i += 1
        if self.tab_i == len(tabs):
            self.tab_i = 0
            if tabs is MISSION_TABS:
                self.missions_done = True
            else:
                self.event_done = True
        step = self.step(obs, dx)  # the same frame again: the next tab, or the way out of this list
        if step is None:  # Missions and Event Missions are never the end (home is)
            pause(dx, obs, f"collect: no way on from {obs.screen.value} after its last tab")
        return step
