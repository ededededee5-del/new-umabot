"""Builds: per trainee card, the pink sparks the owner set in the app (spec: Set up build, Data and Ranking), and the
two legacies a career start puts in the slots. `config/builds.json` is written by the app and git-ignored."""

from __future__ import annotations

import json
import os
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

from umabot.core.config import ROOT
from umabot.legacy.factors import PINK_GROUPS
from umabot.legacy.order import list_position
from umabot.legacy.rank import pick_pair, rank
from umabot.legacy.store import Legacy

DEFAULT_BUILDS = ROOT / "config" / "builds.json"
SPARKS = tuple(PINK_GROUPS.values())
MAX_SPARKS = 3


@dataclass(frozen=True)
class Build:
    sparks: tuple[str, ...]
    pin_own: str | None = None
    pin_guest: str | None = None
    updated: str = ""

    def __post_init__(self) -> None:
        s = tuple(self.sparks)
        if not 1 <= len(s) <= MAX_SPARKS or len(set(s)) != len(s) or any(x not in SPARKS for x in s):
            raise ValueError(f"a build takes 1-{MAX_SPARKS} different pink sparks, got {list(s)}")
        object.__setattr__(self, "sparks", s)


def _build(d: object) -> Build:
    if not isinstance(d, dict):
        raise ValueError("not a build")
    return Build(
        tuple(str(x) for x in d["sparks"]),
        str(d["pin_own"]) if d.get("pin_own") else None,
        str(d["pin_guest"]) if d.get("pin_guest") else None,
        str(d.get("updated") or ""),
    )


class BuildFile:
    def __init__(self, path: Path = DEFAULT_BUILDS) -> None:
        self.path = Path(path)

    def all(self) -> dict[str, Build]:
        """Every build; a missing or broken file is no builds (never an error: no build is today's behaviour)."""
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            return {str(card): _build(d) for card, d in raw.items()}
        except Exception:
            return {}

    def get(self, card: str) -> Build | None:
        return self.all().get(card)

    def _write(self, builds: dict[str, Build]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        data = {card: {**asdict(b), "sparks": list(b.sparks)} for card, b in builds.items()}
        tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)

    def put(self, card: str, build: Build) -> None:
        self._write({**self.all(), card: build})

    def clear(self, card: str) -> None:
        builds = self.all()
        builds.pop(card, None)
        self._write(builds)


@dataclass(frozen=True)
class Choice:
    first: Legacy  # own, slot 1
    second: Legacy  # the guest, or the second own veteran when no guest scores above zero
    ranked: list[Legacy]


def choose(legs: Sequence[Legacy], build: Build, trainee_chara: int) -> Choice:
    """The build's pair, two different characters. Legacies of the trainee's own character are left out: Legacy
    Select badges them "Trainee" and won't take them (laptop frame, 2026-11-22). Pins win when the pinned legacy is
    still there and allowed."""
    allowed = [leg for leg in legs if leg.chara_id != trainee_chara]
    pins = {"own": build.pin_own, "guest": build.pin_guest}
    first, _ = pick_pair(allowed, build.sparks, pins)
    # the second slot can't hold the first's character (the list marks it "Duplicate", laptop frame 2026-11-22)
    rest = [first] + [leg for leg in allowed if leg.chara_id != first.chara_id]
    first, second = pick_pair(rest, build.sparks, pins)
    return Choice(first, second, rank(allowed, build.sparks))


@dataclass(frozen=True)
class Target:
    slot: int
    legacy: Legacy
    tab: Literal["veteran", "guests"]
    position: int  # the list cell (cell 0 is Remove)


def targets(choice: Choice, legs: Sequence[Legacy]) -> tuple[Target, Target]:
    """Both slots' targets; positions count every legacy of that side (an excluded one still takes a cell)."""

    def one(slot: int, leg: Legacy) -> Target:
        return Target(slot, leg, "veteran" if leg.own else "guests", list_position(legs, leg.key))

    return one(1, choice.first), one(2, choice.second)
