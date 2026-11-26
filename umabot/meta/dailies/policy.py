"""The dailies policy (M7 dailies, plan Task 9): the switched-on flows in the plan's order, then done.

Team Trials, then the daily races, then the gift box and missions, each only when its `dailies:` switch is on (all are
off by default). Each look goes to the current flow; when a flow is done (None) the same look goes to the next one, so
the Race menu Team Trials ends on is where the daily races start. A flow's pause is the bot's pause.

The dailies start from Home (they run after a finished career); anywhere else the bot first walks Home by the graph.
"""

from __future__ import annotations

from collections.abc import Sequence

from umabot.core.config import DailiesConfig
from umabot.meta.dailies.base import DailyContext, DailyFlow
from umabot.meta.dailies.collect import CollectFlow
from umabot.meta.dailies.daily_race import DailyRaceFlow
from umabot.meta.dailies.team_trials import TeamTrialsFlow
from umabot.navigation.navigator import Observation
from umabot.perception.classify.screens import Screen
from umabot.supervisor.bot import BotContext, Done, Go, Step


def flows_for(cfg: DailiesConfig) -> list[DailyFlow]:
    """The flows the switches turn on, in the plan's order."""
    flows: list[DailyFlow] = []
    if cfg.team_trials:
        flows.append(TeamTrialsFlow())
    if cfg.daily_races:
        flows.append(DailyRaceFlow())
    if cfg.collect:
        flows.append(CollectFlow())
    return flows


class DailyPolicy:
    def __init__(self, flows: Sequence[DailyFlow], dx: DailyContext) -> None:
        self.flows = list(flows)
        self.dx = dx
        self.i = 0  # the current flow
        self.started = False  # a flow has had a look (before that, the bot walks Home)
        self.finished: list[str] = []

    def next(self, obs: Observation, ctx: BotContext) -> Step:
        self.dx.ctx = ctx
        if not self.started and self.i < len(self.flows):
            if obs.dialog is None and obs.screen is not Screen.HOME:
                return Go(Screen.HOME)
            self.started = True
        while self.i < len(self.flows):
            flow = self.flows[self.i]
            step = flow.step(obs, self.dx)
            if step is not None:
                return step
            self.finished.append(flow.name)
            self.dx.log(f"dailies: {flow.name} done")
            self.i += 1
        return Done()

    def summary(self) -> dict[str, object]:
        """What each flow did, for the run DB's day record and the log."""
        out: dict[str, object] = {}
        for f in self.flows:
            if isinstance(f, TeamTrialsFlow):
                out[f.name] = f.runs
            elif isinstance(f, DailyRaceFlow):
                out[f.name] = f.races
            elif isinstance(f, CollectFlow):
                out[f.name] = f.gift_done and f.missions_done and f.event_done
        out["finished"] = list(self.finished)
        return out
