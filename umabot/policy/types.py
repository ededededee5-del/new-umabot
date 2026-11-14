"""Turn-decision types shared by scenario plugins and the career policy (M4 spec 4.2)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

from umabot.telemetry.rundb import Layer

Facility = Literal["speed", "stamina", "power", "guts", "wit"]
ActionKind = Literal["train", "rest", "recreation", "rest_recreation", "infirmary", "race", "fan_check"]


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True)


class Candidate(_Frozen):
    kind: ActionKind
    facility: Facility | None = None
    value: float = 0.0
    terms: dict[str, float] = {}
    rules: tuple[str, ...] = ()

    @property
    def key(self) -> str:
        return f"train:{self.facility}" if self.kind == "train" else self.kind


class Removed(_Frozen):
    key: str
    rule: str
    why: str


class TurnDecision(_Frozen):
    chosen: Candidate
    layer: Layer
    candidates: tuple[Candidate, ...] = ()
    removed: tuple[Removed, ...] = ()
    rules: tuple[str, ...] = ()
