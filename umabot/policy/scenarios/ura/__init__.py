"""The URA Finale scenario plugin (M8): the shared base, nothing more.

URA has no scenario resource the screen shows: its 78-turn calendar, camp and finale races (74, 76, 78) are the
others' (master.mdb turn set 1), its caps are 1400 for every stat (single_mode_scenario 1: +200 each). Its goal races
are mandatory, which the goal planner already treats as such (MQA career_bot/scenarios/ura.py `ura_force_races`).
MQA's versus-duel bonus (ura_data_set.command_info_array) is a packet field with no screen reading yet; not ported.
"""

from __future__ import annotations

from umabot.policy.scenarios.common import CommonScenario

__all__ = ["Ura"]


class Ura(CommonScenario):
    name = "ura"
