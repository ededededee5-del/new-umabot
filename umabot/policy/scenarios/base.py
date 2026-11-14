"""The scenario plugin protocol. The career policy holds no scenario logic; it asks the plugin."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol

from pydantic import BaseModel, ConfigDict

from umabot.core.state import FacilityRead, TurnState
from umabot.policy.memory import CareerMemory
from umabot.policy.types import Candidate, Removed, TurnDecision


class ScenarioState(BaseModel):
    model_config = ConfigDict(frozen=True)

    turn: int
    phase: str
    camp: bool
    concert_turn: bool
    finale: bool
    lessons_open: bool


class ScenarioPolicy(Protocol):
    name: str

    def phase(self, turn: int) -> str: ...

    def concert_turns(self) -> tuple[int, ...]: ...

    def scenario_state(self, state: TurnState) -> ScenarioState:
        """Scenario facts for this turn. Raises `Unsure` when the screen breaks the turn map."""
        ...

    def gates(self, state: TurnState, st: ScenarioState, memory: CareerMemory) -> TurnDecision | None: ...

    def train_filter(self, c: Candidate, read: FacilityRead, st: ScenarioState) -> Removed | None: ...

    def recovery(self, state: TurnState, st: ScenarioState, reads: Mapping[str, FacilityRead]) -> TurnDecision: ...

    def weak_turn(self, st: ScenarioState) -> float: ...
