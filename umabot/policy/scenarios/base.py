"""The scenario plugin protocol. The career policy holds no scenario logic; it asks the plugin."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol

from pydantic import BaseModel, ConfigDict

from umabot.core.state import FacilityRead, TurnState
from umabot.policy.events.chooser import EventOverride, EventWeights
from umabot.policy.memory import CareerMemory
from umabot.policy.scenarios.kb import KbConfig
from umabot.policy.types import Candidate, Removed, TurnDecision
from umabot.policy.value.goal_ready import GoalReadyWeights
from umabot.policy.value.old_bot import OldBotWeights


class ScenarioState(BaseModel):
    model_config = ConfigDict(frozen=True)

    turn: int
    phase: str
    camp: bool
    concert_turn: bool
    finale: bool
    lessons_open: bool


class ScorerWeights(Protocol):
    """The scorer's weights as the turn decider reads them (a scenario's `config.yaml` section `scorer`)."""

    @property
    def sp_rating(self) -> float: ...  # rating points per skill point

    @property
    def fail_cost(self) -> float: ...  # rating points lost per failure percent

    @property
    def halve_above(self) -> int: ...  # stat value above which a gain counts half

    @property
    def tie_margin(self) -> float: ...  # rating points; closer candidates are a tie

    @property
    def goal_ready(self) -> GoalReadyWeights: ...  # the goal-ready training floors

    @property
    def old_bot(self) -> OldBotWeights: ...  # the old UmaBot's training terms (value/old_bot.py)


class RaceWeights(Protocol):
    """The race planner's thresholds (a scenario's `config.yaml` section `races`)."""

    @property
    def fan_check_turns(self) -> int: ...  # turns before a fan goal's deadline when the race list is checked

    @property
    def name_match_min(self) -> int: ...  # rapidfuzz ratio of a goal race name to the banner title

    @property
    def min_aptitude(self) -> str: ...  # a fan race's surface and distance aptitude must be at least this grade


class ScenarioPolicy(Protocol):
    name: str
    # screens with no real frame yet in this scenario: their readers pause (M8); () when every one is verified
    unverified_screens: tuple[str, ...]

    @property
    def scorer(self) -> ScorerWeights: ...

    @property
    def races(self) -> RaceWeights: ...

    def phase(self, turn: int) -> str: ...

    def concert_turns(self) -> tuple[int, ...]: ...

    def scenario_state(self, state: TurnState) -> ScenarioState:
        """Scenario facts for this turn. Raises `Unsure` when the screen breaks the turn map."""
        ...

    def gates(self, state: TurnState, st: ScenarioState, memory: CareerMemory) -> TurnDecision | None: ...

    def train_filter(self, c: Candidate, read: FacilityRead, st: ScenarioState) -> Removed | None: ...

    def recovery(self, state: TurnState, st: ScenarioState, reads: Mapping[str, FacilityRead]) -> TurnDecision: ...

    def weak_turn(self, st: ScenarioState) -> float: ...

    def camp_prep(self, state: TurnState, st: ScenarioState) -> bool:
        """The turn is a camp-preparation turn and the energy is below what camp needs (GC-ENERGY-03)."""
        ...

    def rest_value(self, state: TurnState, st: ScenarioState) -> float | None:
        """A Rest's expected value this turn in rating points, to weigh against the best training; None when Rest
        isn't weighed this turn."""
        ...

    def event_weights(self) -> EventWeights:
        """The event chooser's weights (this scenario's `events:` and `scorer:` config)."""
        ...

    def kb(self) -> KbConfig:
        """The knowledge-base upgrade switches (this scenario's `kb:` config; defaults without one)."""
        ...

    def event_overrides(self) -> tuple[EventOverride, ...]:
        """Events whose choice is fixed by a playbook rule (by title or choice label)."""
        ...
