"""Boot and resume screens: get to the Career turn screen, or wait while the game loads."""

from __future__ import annotations

from umabot.navigation.navigator import Observation
from umabot.perception.classify.screens import Screen
from umabot.policy.flows.base import FlowContext
from umabot.supervisor.bot import Go, Hold, Step


class NavFlow:
    """`title`, `home` and `continue_career` go to the turn screen (the navigator walks the graph); `loading` waits."""

    def step(self, obs: Observation, fx: FlowContext) -> Step:
        if obs.screen is Screen.LOADING:
            return Hold(1.0)
        return Go(Screen.CAREER_TURN)
