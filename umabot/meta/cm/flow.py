"""The Champions Meeting screen flow (`config/cm/flow.yaml`): register -> entries -> rewards, step by step.

No CM screen has a real frame yet, so every step is `verified: false` and its only action is pause (the same rule
as an unverified dialog, umabot/navigation/dialogs.py: a click on an unseen screen is a guess). `CMFlow.next` answers
any screen with a `Pause` naming the frame the PC session must capture. Once frames exist, a step moves into
`config/graph.yaml` (screen rule, template, edge) and out of this file; a `verified: true` step here is refused
because this runner never taps.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, ValidationError, model_validator


class FlowError(ValueError):
    """The flow file is wrong; the message names the step."""


class Step(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    screen: str  # the CM screen this step acts on (a future Screen id; no classifier rule yet)
    does: str  # what a player does here, in words
    capture: str  # the frame(s) the PC session must capture to verify it
    action: Literal["pause", "tap"]
    verified: bool
    note: str = ""

    @model_validator(mode="after")
    def _pause_only(self) -> Step:
        if not self.verified and self.action != "pause":
            raise ValueError(f"step {self.id}: unverified (no real frame yet): may only pause, not {self.action}")
        if self.verified:
            raise ValueError(f"step {self.id}: verified steps belong in config/graph.yaml; this runner never taps")
        return self


class Pause(BaseModel):
    model_config = ConfigDict(frozen=True)

    reason: str
    step: str | None
    capture: str


class CMFlow:
    def __init__(self, steps: list[Step]) -> None:
        self.steps = steps
        self._by_screen: dict[str, Step] = {}
        for s in steps:
            self._by_screen.setdefault(s.screen, s)

    @classmethod
    def load(cls, path: Path) -> CMFlow:
        try:
            raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            steps = [Step.model_validate(s) for s in raw.get("steps") or []]
        except (ValidationError, yaml.YAMLError) as e:
            raise FlowError(f"{path}: {e}") from e
        ids = [s.id for s in steps]
        if len(ids) != len(set(ids)):
            raise FlowError(f"{path}: a step id is used twice")
        return cls(steps)

    def next(self, screen: str) -> Pause:
        """What to do on `screen`: always pause (module docstring)."""
        step = self._by_screen.get(screen)
        if step is None:
            return Pause(
                reason=f"unknown CM screen {screen!r}: no flow step", step=None, capture=f"{screen} (any frame)"
            )
        return Pause(reason=f"CM step {step.id} is unverified: {step.does}", step=step.id, capture=step.capture)

    def capture_list(self) -> list[str]:
        """One line per CM screen: what to capture (the PC session's list)."""
        out = []
        seen: set[str] = set()
        for s in self.steps:
            if s.screen in seen:
                continue
            seen.add(s.screen)
            out.append(f"{s.screen}: {s.capture}")
        return out
