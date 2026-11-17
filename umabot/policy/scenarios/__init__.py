"""Scenario plugins (Grand Concert first, then URA, Unity Cup, Make a New Track)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from umabot.policy.scenarios.base import ScenarioPolicy

SCENARIOS_DIR = Path(__file__).parent  # one folder per scenario: config.yaml, data/


def _grand_concert(distance: str | None = None) -> ScenarioPolicy:
    from umabot.policy.scenarios.grand_concert import GrandConcert
    from umabot.policy.scenarios.grand_concert.config import GCConfig

    return GrandConcert(cfg=GCConfig.load(distance=distance))


_SCENARIOS: dict[str, Callable[..., ScenarioPolicy]] = {"grand_concert": _grand_concert}


def load_scenario(name: str, distance: str | None = None) -> ScenarioPolicy:
    """The scenario plugin; `distance` (the trainee plan's) picks its distance group's weights, if it has any."""
    try:
        factory = _SCENARIOS[name]
    except KeyError:
        raise KeyError(f"unknown scenario {name!r}; known: {sorted(_SCENARIOS)}") from None
    return factory(distance=distance)
