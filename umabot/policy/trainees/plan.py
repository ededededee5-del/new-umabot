"""Per-trainee Grand Concert plans, loaded from the owner's `data/trainee_plans.json`."""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from umabot.core.config import ROOT

PLANS_JSON = ROOT / "data" / "trainee_plans.json"
GOAL_CORRECTIONS_JSON = ROOT / "data" / "goal_corrections.json"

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
class GoalBranch:
    """One career goal the game picks from several races (data/goal_corrections.json). `goals[0]` is the planned one
    (kept in `career_goals`); the others replace it when `pick` says: "mood" (when the mood after the `after` goal race
    is at most `mood_at_most`, 1 awful .. 5 great), "random" (the game draws one) or "first" (condition unknown)."""

    goals: tuple[str, ...]
    pick: str
    after: str | None = None
    mood_at_most: int | None = None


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
    # The guide's main deck, six cards, the Friends slot (a borrowed card) last; a guide, not a saved deck: the career
    # starter keeps the game's selected deck and never edits it (owner rule: never overwrite the saved decks).
    deck: tuple[str, ...] = ()
    borrow: str | None = None  # the card to borrow for the Friends slot, "[title] character" (no rarity)
    branches: tuple[GoalBranch, ...] = ()  # goals the game picks from several races; career_goals holds goals[0]
    # CM-mode career (CM23 C4, umabot/meta/cm/mode.py): (skill name, value) of the CM slot's skill list. Non-empty, the
    # shop values a listed skill by its race value on the CM course instead of rating; others only use leftover points
    cm_skills: tuple[tuple[str, float], ...] = ()

    def aptitude(self, key: str) -> Aptitude:
        """Grade for Turf Dirt Sprint Mile Medium Long Front Pace Late End."""
        return self.aptitudes[key]


def _aptitude(grade: str) -> Aptitude:
    if grade not in _APTITUDES:
        raise TraineeError(f"bad aptitude grade {grade!r}")
    return grade  # type: ignore[return-value]


_RARITY = re.compile(r"\s+(SSR|SR|R)$")
FRIENDS_SLOT = 6  # a deck is five owned cards and the Friends slot's borrowed card (the guide lists it last)


def card_title(text: str) -> str:
    """The card without the rarity the guide adds: "[From the Ground Up] Light Hello SSR" -> "... Light Hello"."""
    return _RARITY.sub("", text.strip())


def _borrow(row: dict[str, object], deck: tuple[str, ...]) -> str | None:
    """The plan's `borrow` when it names one, else the deck's Friends card (every guide deck: Light Hello, the Pal the
    owner borrowed when starting golden-d's career). No deck, no borrow: the career starter pauses at an empty slot."""
    named = row.get("borrow")
    if named:
        return card_title(str(named))
    return card_title(deck[FRIENDS_SLOT - 1]) if len(deck) == FRIENDS_SLOT else None


@dataclass(frozen=True)
class GoalCorrections:
    """data/goal_corrections.json: what the guide's flattened goal list gets wrong (checked against GameTora)."""

    program_names: dict[str, str]  # "race program 20002" (master.mdb names the JBC races by number) -> "JBC Sprint"
    cancelled: dict[str, frozenset[str]]  # card -> goals the story always scratches
    branches: dict[str, tuple[GoalBranch, ...]]  # card -> goals picked from several races

    @classmethod
    def load(cls, path: Path = GOAL_CORRECTIONS_JSON) -> GoalCorrections:
        if not path.exists():
            return cls({}, {}, {})
        raw = json.loads(path.read_text(encoding="utf-8"))
        cancelled: dict[str, set[str]] = {}
        for c in raw.get("cancelled") or []:
            for card in c["cards"]:
                cancelled.setdefault(card, set()).add(str(c["goal"]))
        branches: dict[str, list[GoalBranch]] = {}
        for b in raw.get("branches") or []:
            if b["pick"] not in ("mood", "random", "first") or len(b["goals"]) < 2:
                raise TraineeError(f"{path.name}: bad branch {b}")
            mood = b.get("mood_at_most")
            branch = GoalBranch(
                tuple(str(g) for g in b["goals"]), str(b["pick"]), b.get("after"), None if mood is None else int(mood)
            )
            for card in b["cards"]:
                branches.setdefault(card, []).append(branch)
        return cls(
            {str(k): str(v) for k, v in (raw.get("program_names") or {}).items()},
            {k: frozenset(v) for k, v in cancelled.items()},
            {k: tuple(v) for k, v in branches.items()},
        )

    def apply(self, card: str, goals: Sequence[str]) -> tuple[tuple[str, ...], tuple[GoalBranch, ...]]:
        """The goals as the game runs them on the planned path: program numbers named, a line the guide repeats kept
        once, cancelled goals and the alternatives of a branch (all but its first race) left out."""
        branches = self.branches.get(card, ())
        drop = set(self.cancelled.get(card, ())) | {g for b in branches for g in b.goals[1:]}
        out: list[str] = []
        for g in goals:
            for number, name in self.program_names.items():
                g = g.replace(f": {number} (", f": {name} (")
            if g not in drop and g not in out:
                out.append(g)
        for b in branches:
            missing = [g for g in b.goals if g not in goals]
            if missing:
                raise TraineeError(f"{card}: branch goals {missing} are not in the plan's career goals")
        return tuple(out), branches


def _plan(row: dict[str, object], fixes: GoalCorrections | None = None) -> TraineePlan:
    game = row.get("game") or {}
    assert isinstance(game, dict)
    races = row.get("extra_races") or []
    assert isinstance(races, list)
    raw_deck = row.get("deck") or {}
    deck = tuple(str(c) for c in (raw_deck.get("main") or [])) if isinstance(raw_deck, dict) else ()
    goals, branches = (fixes or GoalCorrections({}, {}, {})).apply(
        str(row["card"]), [str(g) for g in game.get("career_goals") or []]
    )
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
        career_goals=goals,
        deck=deck,
        borrow=_borrow(row, deck),
        branches=branches,
    )


def load_plans(path: Path = PLANS_JSON, corrections: Path = GOAL_CORRECTIONS_JSON) -> tuple[TraineePlan, ...]:
    data = json.loads(path.read_text(encoding="utf-8"))
    fixes = GoalCorrections.load(corrections)
    return tuple(_plan(row, fixes) for row in data["trainees"])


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
