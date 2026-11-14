"""Grand Concert turn state: the generic scenario state plus the concert countdown and performance."""

from __future__ import annotations

from umabot.policy.scenarios.base import ScenarioState


class GCState(ScenarioState):
    concert_in: int | None
    performance: dict[str, int] | None
