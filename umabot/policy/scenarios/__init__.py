"""Scenario plugins (Grand Concert first, then URA, Unity Cup, Make a New Track, Grandmasters)."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from umabot.policy.scenarios.base import ScenarioPolicy

SCENARIOS_DIR = Path(__file__).parent  # one folder per scenario: config.yaml, data/


def _grand_concert(distance: str | None = None, overrides: Mapping[str, Any] | None = None) -> ScenarioPolicy:
    from umabot.policy.scenarios.grand_concert import GrandConcert
    from umabot.policy.scenarios.grand_concert.config import GCConfig

    return GrandConcert(cfg=GCConfig.load(distance=distance, overrides=overrides))


def _ura(distance: str | None = None, overrides: Mapping[str, Any] | None = None) -> ScenarioPolicy:
    from umabot.policy.scenarios.ura import Ura

    return Ura()  # no distance groups (groups.yaml) outside Grand Concert yet


def _unity(distance: str | None = None, overrides: Mapping[str, Any] | None = None) -> ScenarioPolicy:
    from umabot.policy.scenarios.unity import Unity

    return Unity()


def _trackblazer(distance: str | None = None, overrides: Mapping[str, Any] | None = None) -> ScenarioPolicy:
    from umabot.policy.scenarios.trackblazer import Trackblazer

    return Trackblazer()


def _grand_masters(distance: str | None = None, overrides: Mapping[str, Any] | None = None) -> ScenarioPolicy:
    from umabot.policy.scenarios.grand_masters import GrandMasters

    return GrandMasters()


# the names are Scenario Select's (perception/readers/career_start.py SCENARIO_WORDS)
_SCENARIOS: dict[str, Callable[..., ScenarioPolicy]] = {
    "grand_concert": _grand_concert,
    "ura": _ura,
    "unity": _unity,
    "trackblazer": _trackblazer,
    "grand_masters": _grand_masters,
}


def load_scenario(name: str, distance: str | None = None, overrides: Mapping[str, Any] | None = None) -> ScenarioPolicy:
    """The scenario plugin; `distance` (the trainee plan's) picks its distance group's weights, if it has any.
    `overrides` (a CM-mode career's scorer, umabot/meta/cm/mode.py) go over both; Grand Concert only so far: another
    scenario refuses them rather than ignore them."""
    try:
        factory = _SCENARIOS[name]
    except KeyError:
        raise KeyError(f"unknown scenario {name!r}; known: {sorted(_SCENARIOS)}") from None
    if overrides and name != "grand_concert":
        raise ValueError(f"config overrides (a CM-mode career) are Grand Concert only, not {name!r}")
    return factory(distance=distance, overrides=overrides)
