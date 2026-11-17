"""The Unity Cup scenario plugin (M8): Aoharu, master.mdb single_mode_scenario 2.

Caps 1300 for Speed, Stamina, Power and Guts, 1800 for Wit (+100 each, +600 Wit). The Unity Cup team race on turns 24,
36, 48, 60 and 72 (MQA career_bot/scenarios/unity.py) runs through screens with no frame yet (team, opponents, race,
result): on those turns the scenario state is Unsure, so the bot pauses and saves the frame instead of guessing.
MQA's spirit-burst and soul-gauge training terms need the facility's Unity icons read (`unity_training`, unverified);
not ported until a frame exists.
"""

from __future__ import annotations

from umabot.core.state import TurnState
from umabot.perception.readers.base import Unsure
from umabot.policy.scenarios.base import ScenarioState
from umabot.policy.scenarios.common import CommonConfig, CommonScenario

__all__ = ["Unity", "UnityConfig"]


class UnityConfig(CommonConfig):
    team_race_turns: tuple[int, ...]  # turns of a Unity Cup team race


class Unity(CommonScenario):
    name = "unity"
    config_class = UnityConfig

    def scenario_state(self, state: TurnState) -> ScenarioState:
        assert isinstance(self.cfg, UnityConfig)
        if state.turn in self.cfg.team_race_turns and "unity_cup_team" in self.unverified_screens:
            raise Unsure("unity_cup", f"turn {state.turn} is a Unity Cup team race: its screens are unverified")
        return super().scenario_state(state)
