"""The Trackblazer scenario plugin (M8): Make a New Track, master.mdb's "TS Climax" (single_mode_scenario 4).

Caps 1200 / 1900 / 1200 / 1200 / 1500 (+700 Stamina, +300 Wit). The calendar's free bonuses are in config.yaml: energy
on turns 29, 60, 72 (old UmaBot knowledge.py ENERGY_EVENTS_TRACKBLAZER) and a mood step on 27, 42, 68 (MQA
career_bot/scenarios/mant_free_bonus.py); the gates wait for them instead of resting or taking Recreation the turn
before (an improvement on MQA, which only waits for the mood: here the energy floor waits too, as the old UmaBot did).
The coin shop, its items and the Twinkle Star Climax races are registered unverified (config.yaml): no frame yet.
"""

from __future__ import annotations

from umabot.policy.scenarios.common import CommonScenario

__all__ = ["Trackblazer"]


class Trackblazer(CommonScenario):
    name = "trackblazer"
