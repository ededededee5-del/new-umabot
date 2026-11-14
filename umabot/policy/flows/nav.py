"""Boot and resume screens: get to the Career turn screen, or wait while the game loads."""

from __future__ import annotations

from umabot.navigation.navigator import Observation
from umabot.perception.classify.screens import Screen
from umabot.policy.flows.base import FlowContext
from umabot.supervisor.bot import Do, Go, Hold, Step


class NavFlow:
    """`title`, `home` and `continue_career` go to the turn screen (the navigator walks the graph); `loading` waits."""

    def step(self, obs: Observation, fx: FlowContext) -> Step:
        if obs.screen is Screen.LOADING:
            return Hold(1.0)
        return Go(Screen.CAREER_TURN)


BACK_EDGES = {Screen.SKILL_LIST: "back_skills", Screen.LESSONS: "back_lessons"}


class BackFlow:
    """Back out to where the screen was opened from (live 2026-11-14: a run started on the skill list paused with no
    flow for it). `skill_list` has SkillsFlow since M4.3 and `lessons` LessonsFlow since M4.2; this stays for a policy
    that buys no skills and takes no lessons."""

    def step(self, obs: Observation, fx: FlowContext) -> Step:
        return Do(BACK_EDGES[obs.screen])
