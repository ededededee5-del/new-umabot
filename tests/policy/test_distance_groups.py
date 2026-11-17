"""Per-distance-group scorer overrides (2026-11-16): the Long trainees' weights tuned on the fixed calendar and the
owner's true deck (holdout +860 +- 262); the other groups keep config.yaml."""

from __future__ import annotations

from umabot.policy.scenarios import load_scenario
from umabot.policy.scenarios.grand_concert.config import GCConfig, group_overrides


def test_long_trainees_get_the_long_groups_weights() -> None:
    base = GCConfig.load()
    long = GCConfig.load(distance="Long")
    assert long.scorer.goal_ready.stamina_weight == 0.9451 and long.scorer.goal_ready.escalate == 3.5
    assert base.scorer.goal_ready.stamina_weight != 0.9451
    assert long.scorer.old_bot == base.scorer.old_bot  # nothing else moves


def test_other_groups_keep_the_base_config() -> None:
    base = GCConfig.load()
    for d in ("Medium", "Mile", "Sprint", None):
        assert GCConfig.load(distance=d) == base
        assert group_overrides(d) == {}


def test_the_scenario_loads_for_a_distance() -> None:
    gc = load_scenario("grand_concert", distance="Long")
    assert gc.scorer.goal_ready.stamina_weight == 0.9451
