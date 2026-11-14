"""What the bot reads off the screen, as validated, frozen domain types (prompt §8.1, ADR 0011)."""

from __future__ import annotations

from enum import IntEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

STATS = ("speed", "stamina", "power", "guts", "wit")
PERF = ("da", "pa", "vo", "vi", "co")  # Grand Concert performance types: Dance, Passion, Vocal, Visual, Composure
Year = Literal["junior", "classic", "senior"]
Bond = Literal["blue", "green", "orange", "max"]


class Mood(IntEnum):
    AWFUL = 1
    BAD = 2
    NORMAL = 3
    GOOD = 4
    GREAT = 5


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


def _keys_exactly(d: dict[str, int], keys: tuple[str, ...], what: str) -> None:
    if set(d) != set(keys):
        raise ValueError(f"{what} needs exactly {keys}, got {sorted(d)}")


class TurnState(_Frozen):
    year: Year
    turn: int = Field(ge=1, le=78)
    date_text: str
    goal_text: str
    goal_turns_left: int | None = Field(default=None, ge=0, le=72)
    energy: int = Field(ge=0, le=100)  # percent of the energy bar
    mood: Mood
    stats: dict[str, int]
    caps: dict[str, int]
    skill_pts: int = Field(ge=0, le=9999)
    infirmary_active: bool
    concert_in: int | None = Field(default=None, ge=0, le=72)  # Grand Concert only
    performance: dict[str, int] | None = None  # Grand Concert only

    @model_validator(mode="after")
    def _check(self) -> TurnState:
        _keys_exactly(self.stats, STATS, "stats")
        _keys_exactly(self.caps, STATS, "caps")
        for s in STATS:
            if not 1 <= self.stats[s] <= self.caps[s] <= 2500:
                raise ValueError(f"{s} {self.stats[s]} / cap {self.caps[s]} is impossible")
        if self.performance is not None:
            _keys_exactly(self.performance, PERF, "performance")
        return self


class FacilityRead(_Frozen):
    facility: Literal["speed", "stamina", "power", "guts", "wit"]
    level: int = Field(ge=1, le=5)
    gains: dict[str, int]  # every stat plus "sp"; 0 when the facility doesn't raise it
    failure: int = Field(ge=0, le=99)  # percent
    bonds: tuple[Bond, ...]  # one per support card bar, top to bottom
    bond_fill: tuple[int, ...]  # how full each of those bars is, percent (≈ the bond value)
    hints: int = Field(ge=0, le=6)  # cards on this facility showing a skill hint
    performance_gain: dict[str, int]  # Grand Concert: type -> points; empty in other scenarios

    @model_validator(mode="after")
    def _check(self) -> FacilityRead:
        _keys_exactly(self.gains, (*STATS, "sp"), "gains")
        if any(v < 0 or v > 100 for v in self.gains.values()):
            raise ValueError(f"gains out of range: {self.gains}")
        if len(self.bond_fill) != len(self.bonds) or any(f < 0 or f > 100 for f in self.bond_fill):
            raise ValueError(f"bond_fill needs one percent per bond: {self.bonds} {self.bond_fill}")
        if not set(self.performance_gain) <= set(PERF) or any(v < 1 for v in self.performance_gain.values()):
            raise ValueError(f"performance_gain keys must be {PERF} with positive points: {self.performance_gain}")
        return self


class Goal(_Frozen):
    """What the turn screen's goal line asks for (M4.1 Task 8): a race (run, place 1st or top N) or fans."""

    kind: Literal["race", "fans"]
    race: str | None = None  # the race as the game's goal line names it
    place: int | None = Field(default=None, ge=1, le=18)  # race goals: None = just run
    fans: int | None = Field(default=None, ge=1)  # fan goals: the fan count to reach

    @model_validator(mode="after")
    def _check(self) -> Goal:
        if self.kind == "race" and not self.race:
            raise ValueError("a race goal needs its race")
        if self.kind == "fans" and self.fans is None:
            raise ValueError("a fans goal needs its fans")
        return self


class ConcertTurn(_Frozen):
    """The concert screen read as a turn (M4.1 Task 8, R10a): it shows the concert's title and no stats, so only
    the turn comes from it. `concert_in` is 0 and there is no Infirmary button."""

    year: Year
    turn: int = Field(ge=1, le=78)
    concert_in: int = Field(default=0, ge=0, le=0)
    infirmary_active: bool = False


class Effect(_Frozen):
    """One effect line of an event choice, as the side panel lists it (M4.1 Task 10)."""

    kind: Literal["stat", "energy", "sp", "mood", "perf", "hint", "bond", "other"]
    key: str  # a stat or performance key, "energy", "sp", "mood", "hint", the bonded card's name, or "random"
    amount: int


class EventChoice(_Frozen):
    index: int = Field(ge=1, le=5)  # 1 = the top choice
    label: str
    effects: tuple[Effect, ...]
    parsed: bool  # every line was understood; a "random" line or an unknown one makes it False


class EventRead(_Frozen):
    title: str
    choices: tuple[EventChoice, ...]


class SkipQuick(_Frozen):
    """The Skip and Quick toggles under an event's text: True = on."""

    skip: bool
    quick: bool
