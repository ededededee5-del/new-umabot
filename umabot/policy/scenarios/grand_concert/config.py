"""Grand Concert config.yaml, validated. Unknown keys are refused."""

from __future__ import annotations

import copy
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

from umabot.core.state import STATS, Mood
from umabot.policy.scenarios.kb import KbConfig

CONFIG_YAML = Path(__file__).parent / "config.yaml"
GROUPS_YAML = Path(__file__).parent / "groups.yaml"  # per-distance-group overrides (2026-11-16)


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class GoalReadyConfig(_Frozen):
    """The goal-ready training floors (umabot/policy/value/goal_ready.py)."""

    stamina_weight: float = Field(ge=0)
    stamina_turns: int = Field(ge=1, le=72)
    stamina_margin: float = Field(gt=0)
    speed_weight: float = Field(ge=0)
    power_weight: float = Field(ge=0)
    stat_turns: int = Field(ge=1, le=72)
    stat_margin: float = Field(gt=0)
    escalate: float = Field(ge=0)
    # stat -> running style -> a multiplier on that stat's floor (goal_ready.floor_for); a style not listed is 1.0
    style_scale: dict[str, dict[str, float]] = Field(default_factory=dict)
    # running styles whose Power under its floor lifts GC-TRAIN-09 ("Power only as a rainbow"; planner/turn.py)
    power_beats_rainbow_rule: tuple[str, ...] = ()


class OldBotConfig(_Frozen):
    """The old UmaBot's training terms (umabot/policy/value/old_bot.py); the names are the old WEIGHTS keys."""

    enabled: bool
    points_to_rating: float = Field(gt=0)
    need_weight: float = Field(ge=0)
    overflow_weight: float = Field(ge=0)
    stat_weight: dict[str, float]
    wit_soft_cap: int = Field(ge=0)
    untargeted_weight: float = Field(ge=0)
    rank_from_turn: int = Field(ge=1, le=78)
    rank_full_turn: int = Field(ge=1, le=78)
    finale_stat_reserve: int = Field(ge=0)
    bond_weight: float = Field(ge=0)
    bond_cap: int = Field(ge=0, le=100)
    early_turns: int = Field(ge=1)
    bond_late_factor: float = Field(ge=0, le=1)
    hint_weight: float = Field(ge=0)
    train_energy_weight: float = Field(ge=0)
    facility_energy: dict[str, tuple[int, ...]]
    low_energy_failure_mult: float = Field(ge=1)
    low_energy_below: int = Field(ge=0, le=100)
    failure_cutoff: int = Field(ge=0, le=99)
    failure_cutoff_exceptional: int = Field(ge=0, le=99)
    exceptional_friendship: int = Field(ge=1, le=6)
    failure_cutoff_finale: int = Field(ge=0, le=99)
    hard_failure_cap: int = Field(ge=0, le=99)
    rest_energy_value: float = Field(ge=0)
    rest_mood_weight: float = Field(ge=0)
    rest_odds: tuple[tuple[int, int, int], ...]
    pre_summer_energy: int = Field(ge=0, le=100)
    # decision review 2026-11-26 (docs/notes/sim-2026-11-26-decision-review.md): the rating share of a stat's value
    # taken at the stat's projected end of career instead of where it is now (old `_rating_value`); off = as before
    project_end: bool = False
    project_pace: float = Field(default=0.8, ge=0)  # share of the pace so far expected over the turns left

    @field_validator("stat_weight", "facility_energy")
    @classmethod
    def _per_stat(cls, v: dict[str, object]) -> dict[str, object]:
        if set(v) != set(STATS):
            raise ValueError(f"needs exactly {STATS}, got {sorted(v)}")
        return v

    @field_validator("facility_energy")
    @classmethod
    def _five_levels(cls, v: dict[str, tuple[int, ...]]) -> dict[str, tuple[int, ...]]:
        if any(len(row) != 5 for row in v.values()):
            raise ValueError("facility_energy needs one value per level 1-5")
        return v

    @field_validator("rest_odds")
    @classmethod
    def _odds(cls, v: tuple[tuple[int, int, int], ...]) -> tuple[tuple[int, int, int], ...]:
        if sum(p for p, _, _ in v) != 100:
            raise ValueError("rest_odds percentages must sum to 100")
        return v


class ScorerConfig(_Frozen):
    sp_rating: float
    fail_cost: float
    halve_above: int
    tie_margin: float
    weak_turn: dict[str, float]
    goal_ready: GoalReadyConfig
    old_bot: OldBotConfig


class GatesConfig(_Frozen):
    failure_max: int
    failure_ratio: float
    camp_prep_turns: tuple[int, ...]
    camp_energy_min: int
    recreation_mood_max: Mood
    # ported from the owner's old UmaBot (uma_bot/game/rules_base.py WEIGHTS and decide/home.py, commit 68f5fb9)
    rest_floor_energy: int = Field(ge=0, le=100)
    camp_rest_floor_energy: int = Field(ge=0, le=100)
    energy_event_turns: tuple[int, ...]
    pre_camp_energy_min: int = Field(ge=0, le=100)
    pre_camp_mood_max: Mood
    pre_goal_mood_max: Mood

    @field_validator("recreation_mood_max", "pre_camp_mood_max", "pre_goal_mood_max", mode="before")
    @classmethod
    def _mood_by_name(cls, v: object) -> object:
        if isinstance(v, str):
            try:
                return Mood[v.upper()]
            except KeyError:
                raise ValueError(f"unknown mood {v!r}") from None
        return v


class RacesConfig(_Frozen):
    fan_check_turns: int = Field(ge=1, le=72)  # turns before a fan goal's deadline when the race list is checked
    name_match_min: int = Field(ge=1, le=100)  # rapidfuzz ratio of a goal race name to the banner title
    min_aptitude: str  # a fan race's surface and distance aptitudes must be at least this grade

    @field_validator("min_aptitude")
    @classmethod
    def _grade(cls, v: str) -> str:
        if v not in tuple("SABCDEFG"):
            raise ValueError(f"unknown aptitude grade {v!r}")
        return v


class EventsConfig(_Frozen):
    energy_value: float
    mood_value: float
    token_value: float
    hint_value: float
    bond_value: float = Field(ge=0)
    low_energy_below: int = Field(ge=0, le=100)
    low_energy_mult: float = Field(ge=0)
    mood_horizon: int = Field(0, ge=0, le=78)  # R6; 0 = the flat mood_value
    mood_turn_rating: float = Field(200.0, ge=0)
    mood_step_gain: float = Field(0.1, ge=0, le=1)


class GCConfig(_Frozen):
    scorer: ScorerConfig
    gates: GatesConfig
    races: RacesConfig
    events: EventsConfig
    kb: KbConfig = KbConfig()  # knowledge-base upgrade switches (umabot/policy/scenarios/kb.py)

    @classmethod
    def load(cls, path: Path = CONFIG_YAML, distance: str | None = None) -> GCConfig:
        """config.yaml, with the distance group's overrides (groups.yaml) when `distance` is the trainee plan's."""
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        return cls.model_validate(merge(raw, group_overrides(distance)))

    def with_old_bot(self, enabled: bool) -> GCConfig:
        """This config with the old UmaBot's terms on or off (to compare the two)."""
        ob = self.scorer.old_bot.model_copy(update={"enabled": enabled})
        return self.model_copy(update={"scorer": self.scorer.model_copy(update={"old_bot": ob})})


def group_overrides(distance: str | None, path: Path = GROUPS_YAML) -> dict[str, Any]:
    """The overrides for a trainee plan's distance ("Long", "Medium", ...); {} for none or a group with none."""
    if not distance or not path.exists():
        return {}
    groups = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return dict(groups.get(distance.lower()) or {})


def merge(base: Mapping[str, Any], over: Mapping[str, Any]) -> dict[str, Any]:
    """`over` merged into a copy of `base`, mappings key by key."""
    out = copy.deepcopy(dict(base))
    for k, v in over.items():
        if isinstance(v, Mapping) and isinstance(out.get(k), Mapping):
            out[k] = merge(out[k], v)
        else:
            out[k] = v
    return out
