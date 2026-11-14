"""Per-trainee Grand Concert plans, loaded from the owner's `data/trainee_plans.json`."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from umabot.core.config import ROOT

PLANS_JSON = ROOT / "data" / "trainee_plans.json"

Aptitude = Literal["S", "A", "B", "C", "D", "E", "F", "G"]
_APTITUDES = frozenset("SABCDEFG")


class TraineeError(ValueError):
    """The trainee can't be chosen: unknown, ambiguous or not in use."""


@dataclass(frozen=True)
class PlannedRace:
    when: str
    race: str
    why: str


@dataclass(frozen=True)
class TraineePlan:
    card: str
    character: str
    stars: int
    use: bool
    style: str
    distance: str
    surface: str
    targets: dict[str, int]
    priority: tuple[str, ...]
    skills_buy: tuple[str, ...]
    skills_skip: tuple[str, ...]
    extra_races: tuple[PlannedRace, ...]
    aptitudes: dict[str, Aptitude]
    career_goals: tuple[str, ...]

    def aptitude(self, key: str) -> Aptitude:
        """Grade for Turf Dirt Sprint Mile Medium Long Front Pace Late End."""
        return self.aptitudes[key]


def _aptitude(grade: str) -> Aptitude:
    if grade not in _APTITUDES:
        raise TraineeError(f"bad aptitude grade {grade!r}")
    return grade  # type: ignore[return-value]


def _plan(row: dict[str, object]) -> TraineePlan:
    game = row.get("game") or {}
    assert isinstance(game, dict)
    races = row.get("extra_races") or []
    assert isinstance(races, list)
    return TraineePlan(
        card=str(row["card"]),
        character=str(row["character"]),
        stars=int(row["stars"]),  # type: ignore[call-overload]
        use=bool(row["use"]),
        style=str(row["style"]),
        distance=str(row["distance"]),
        surface=str(row["surface"]),
        targets={str(k): int(v) for k, v in dict(row["targets"]).items()},  # type: ignore[call-overload]
        priority=tuple(str(s) for s in row["priority"]),  # type: ignore[attr-defined]
        skills_buy=tuple(str(s) for s in row.get("skills_buy") or []),  # type: ignore[attr-defined]
        skills_skip=tuple(str(s) for s in row.get("skills_skip") or []),  # type: ignore[attr-defined]
        extra_races=tuple(PlannedRace(str(r["when"]), str(r["race"]), str(r.get("why", ""))) for r in races),
        aptitudes={str(k): _aptitude(str(v)) for k, v in dict(game.get("aptitudes") or {}).items()},
        career_goals=tuple(str(g) for g in game.get("career_goals") or []),
    )


def load_plans(path: Path = PLANS_JSON) -> tuple[TraineePlan, ...]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return tuple(_plan(row) for row in data["trainees"])


def find_plan(plans: Sequence[TraineePlan], card: str) -> TraineePlan:
    """Exact card first, then a unique case-insensitive substring."""
    exact = [p for p in plans if p.card == card]
    if exact:
        found = exact
    else:
        needle = card.casefold()
        found = [p for p in plans if needle in p.card.casefold()]
    if not found:
        raise TraineeError(f"no trainee matches {card!r}")
    if len(found) > 1:
        raise TraineeError(f"{card!r} is ambiguous, it matches: " + "; ".join(p.card for p in found))
    if not found[0].use:
        raise TraineeError(f"{found[0].card} is not in use (use: false)")
    return found[0]
