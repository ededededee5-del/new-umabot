"""A Champions Meeting plan (`config/cm/cm<N>.yaml`): the CM's course and the team's slots, targets and skill picks.

Game numbers live in the YAML (copied from the CM's research doc), never here. `load_plan` validates and raises
`PlanError` naming what is wrong.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

GRADES = ("S", "A", "B", "C", "D", "E", "F", "G")
STATS = ("speed", "stamina", "power", "guts", "wit")
Style = Literal["Front", "Pace", "Late", "End"]


class PlanError(ValueError):
    """The plan file is wrong; the message says where."""


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Course(_Frozen):
    course_id: int  # uma-skill-tools course id
    racetrack: str
    surface: Literal["Turf", "Dirt"]
    distance: int
    distance_type: Literal["Sprint", "Mile", "Medium", "Long"]
    direction: Literal["left", "right", "straight"]
    season: str
    weather: str
    ground: Literal["good", "yielding", "soft", "heavy"]


class SkillPick(_Frozen):
    name: str  # Global skill name, as the career's skills_bought records it
    gain: float  # lengths (gain.ts mean); for a debuff, how far it slows one runner
    priority: int = Field(ge=1, le=3)
    group: str | None = None  # a gold and its white (or rivals for one role): only the best owned one counts
    unique: bool = False  # the trainee's own unique: owned without buying when the roster names it hers


class Slot(_Frozen):
    role: Literal["ace", "debuffer", "runner"]
    style: Style
    trainees: tuple[str, ...]  # card names ("[El☆Número 1] El Condor Pasa"), preferred first
    surface_counts: bool  # the CM surface aptitude costs lengths (the ace); debuffers stay at G on purpose
    targets: dict[str, int]
    floors: dict[str, int] = {}
    skills: tuple[SkillPick, ...]

    @model_validator(mode="after")
    def _check(self) -> Slot:
        if not self.trainees:
            raise ValueError("a slot needs at least one trainee")
        for k in (*self.targets, *self.floors):
            if k not in STATS:
                raise ValueError(f"unknown stat {k!r} (one of {', '.join(STATS)})")
        for k, floor in self.floors.items():
            if k in self.targets and floor > self.targets[k]:
                raise ValueError(f"{k} floor {floor} is above its target {self.targets[k]}")
        names = [s.name for s in self.skills]
        if len(names) != len(set(names)):
            raise ValueError("a skill is listed twice")
        return self


class SimSettings(_Frozen):
    """How `tools/cm_skill_check.py --plan` simulates this plan's skills (gain.ts). Without it: the tool's defaults
    (stats 1600/700/1200/600/1000, no HP model, 300 samples), as CM22 was run."""

    stats: dict[str, int]  # all five, the line the cup's research note recommends
    hp: bool = False  # gain.ts --hp: the game's HP model (recoveries and stamina debuffs count; a short HP costs)
    nsamples: int = Field(default=300, ge=1)

    @model_validator(mode="after")
    def _check(self) -> SimSettings:
        if set(self.stats) != set(STATS):
            raise ValueError(f"sim stats need all of {', '.join(STATS)}")
        return self

    def stat_list(self) -> list[int]:
        return [self.stats[k] for k in STATS]


class CMPlan(_Frozen):
    cm: int
    name: str
    source: str
    course: Course
    league: Literal["open", "graded"] | None = None
    open_rank_max: str | None = None
    surface_lengths: dict[str, float]
    shortfall_lengths_per_100: float = Field(ge=0)
    sim: SimSettings | None = None
    slots: tuple[Slot, ...]

    @model_validator(mode="after")
    def _check(self) -> CMPlan:
        if set(self.surface_lengths) != set(GRADES):
            raise ValueError(f"surface_lengths needs every grade {'/'.join(GRADES)}")
        if not 1 <= len(self.slots) <= 3:
            raise ValueError("a CM team has 1 to 3 slots")
        seen: set[str] = set()
        for s in self.slots:
            for t in s.trainees:
                if t in seen:
                    raise ValueError(f"{t} is in two slots")
                seen.add(t)
        return self

    def with_gains(self, path: Path) -> CMPlan:
        """A copy with skill gains replaced by a refresh file (`tools/cm_skill_check.py --plan --out`):
        `{"slots": [{skill name: gain}, ...]}`, one map per slot, in slot order."""
        data = json.loads(path.read_text(encoding="utf-8"))
        maps = data.get("slots")
        if not isinstance(maps, list) or len(maps) != len(self.slots):
            raise PlanError(f"{path}: needs `slots`, one map per plan slot ({len(self.slots)})")
        slots = []
        for slot, gains in zip(self.slots, maps, strict=True):
            skills = tuple(
                k.model_copy(update={"gain": float(gains[k.name])}) if k.name in gains else k for k in slot.skills
            )
            slots.append(slot.model_copy(update={"skills": skills}))
        return self.model_copy(update={"slots": tuple(slots)})


def load_plan(path: Path) -> CMPlan:
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        return CMPlan.model_validate(raw)
    except (ValidationError, yaml.YAMLError) as e:
        raise PlanError(f"{path}: {e}") from e
