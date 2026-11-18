"""Boot and resume screens: get to the Career turn screen, or wait while the game loads."""

from __future__ import annotations

from umabot.navigation.navigator import Observation
from umabot.perception.classify.screens import Screen
from umabot.policy.flows.base import FlowContext, pause
from umabot.supervisor.bot import Confirm, Do, Go, Hold, Step

MAX_OPENING_SKIPS = 3  # opening-scene skips in one run before it pauses (the start policy's MAX_SKIPS)


class NavFlow:
    """`title`, `home` and `continue_career` go to the turn screen (the navigator walks the graph); `loading` waits."""

    def step(self, obs: Observation, fx: FlowContext) -> Step:
        if obs.screen is Screen.LOADING:
            return Hold(1.0)
        return Go(Screen.CAREER_TURN)


class OpeningFlow:
    """A new career's opening scene met by the career policy: a resume after a game restart lands on it, and only the
    start policy (--new-career) knew it (audit 2026-11-18: "no flow for opening" stopped the loop). Its skip button,
    then "Would you like to skip this scene?" Skip, as the start policy does; the navigator unticks "Do not show
    again" before confirming."""

    def __init__(self) -> None:
        self.skips = 0

    def step(self, obs: Observation, fx: FlowContext) -> Step:
        if obs.dialog is not None:
            return Confirm()  # skip_scene_confirm, the only dialog this flow is given
        if self.skips >= MAX_OPENING_SKIPS:
            pause(fx, obs, f"still an opening scene after {self.skips} skips")
        self.skips += 1
        return Do("skip_scene")


BACK_EDGES = {Screen.SKILL_LIST: "back_skills", Screen.LESSONS: "back_lessons"}


class BackFlow:
    """Back out to where the screen was opened from (live 2026-11-14: a run started on the skill list paused with no
    flow for it). `skill_list` has SkillsFlow since M4.3 and `lessons` LessonsFlow since M4.2; this stays for a policy
    that buys no skills and takes no lessons."""

    def step(self, obs: Observation, fx: FlowContext) -> Step:
        return Do(BACK_EDGES[obs.screen])
