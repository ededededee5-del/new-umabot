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
    # The guide's main deck, six cards, the Friends slot (a borrowed card) last; a guide, not a saved deck: the career
    # starter keeps the game's selected deck and never edits it (owner rule: never overwrite the saved decks).
    deck: tuple[str, ...] = ()
    borrow: str | None = None  # the card to borrow for the Friends slot, "[title] character" (no rarity)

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


def _plan(row: dict[str, object]) -> TraineePlan:
    game = row.get("game") or {}
    assert isinstance(game, dict)
    races = row.get("extra_races") or []
    assert isinstance(races, list)
    raw_deck = row.get("deck") or {}
    deck = tuple(str(c) for c in (raw_deck.get("main") or [])) if isinstance(raw_deck, dict) else ()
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
        deck=deck,
        borrow=_borrow(row, deck),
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
