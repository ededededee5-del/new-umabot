"""Scenario plugins (Grand Concert first, then URA, Unity Cup, Make a New Track)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from umabot.policy.scenarios.base import ScenarioPolicy

SCENARIOS_DIR = Path(__file__).parent  # one folder per scenario: config.yaml, data/


def _grand_concert() -> ScenarioPolicy:
    from umabot.policy.scenarios.grand_concert import GrandConcert

    return GrandConcert()


_SCENARIOS: dict[str, Callable[[], ScenarioPolicy]] = {"grand_concert": _grand_concert}


def load_scenario(name: str) -> ScenarioPolicy:
    try:
        factory = _SCENARIOS[name]
    except KeyError:
        raise KeyError(f"unknown scenario {name!r}; known: {sorted(_SCENARIOS)}") from None
    return factory()
