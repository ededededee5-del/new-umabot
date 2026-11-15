"""The events database (data/events.json): an event's choices and their outcomes, looked up by its title.

The event chooser scores a choice from the side panel's effect lines. When the panel can't be read (not shown, still
sliding in, a line not understood), the choice's outcomes come from here instead of the top-choice default.

Data and matching are the owner's old UmaBot's (C:/Users/edede/uma_ref/own/umabot @ 68f5fb9): the database is its
`data/events.json` (imported by tools/import_events.py, provenance in the file's `meta`), the outcome sums are
uma_bot/game/data.py `outcome_effects` (stop at the first random/conditional branch) and the scope is `find_event`
(the trainee's own events, then scenario and common ones, then support cards'; other trainees' events never match).
Unlike the old matcher, an event whose candidates disagree on the outcomes is refused (None), never guessed.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from rapidfuzz import fuzz

from umabot.core.config import ROOT
from umabot.core.state import STATS, Effect

EVENTS_JSON = ROOT / "data" / "events.json"
MATCH_MIN = 90  # rapidfuzz ratio (0..100) of the read title to a database title, both normalised
NEAR = 2  # candidates within this of the best ratio count as equally good
OWNER_MATCH = 90  # rapidfuzz ratio of a record's owner to the trainee's card or character name
NEVER_EVENTS = frozenset({"tutorial", "loading", "event", "skip"})  # old GameData.NEVER_EVENTS: never looked up
_STAT_KINDS = {"speed": "speed", "stamina": "stamina", "power": "power", "guts": "guts", "wit": "wit"}


def norm(s: str | None) -> str:
    """Lower case, every run of other characters one space (old uma_bot/game/data.py `norm`)."""
    return re.sub(r"[^a-z0-9]+", " ", str(s or "").lower().replace("\u2019", "'")).strip()


def _num(v: str | None) -> int | None:
    try:
        return int(str(v).replace("+", ""))
    except (TypeError, ValueError):
        return None


def outcome_effects(outcomes: Sequence[Sequence[str]]) -> tuple[Effect, ...]:
    """The certain outcomes of a choice as effects: everything before the first branch marker (old `outcome_effects`).
    All-stats becomes five stat effects; a skill hint counts one level (the old bot valued any hint once)."""
    out: list[Effect] = []
    for o in outcomes:
        kind = o[0]
        if kind == "branch":
            break
        n = _num(o[1]) if len(o) > 1 else None
        if kind in _STAT_KINDS and n is not None:
            out.append(Effect(kind="stat", key=_STAT_KINDS[kind], amount=n))
        elif kind == "all_stats" and n is not None:
            out += [Effect(kind="stat", key=s, amount=n) for s in STATS]
        elif kind == "energy" and n is not None:
            out.append(Effect(kind="energy", key="energy", amount=n))
        elif kind == "skill_pts" and n is not None:
            out.append(Effect(kind="sp", key="sp", amount=n))
        elif kind == "mood" and n is not None:
            out.append(Effect(kind="mood", key="mood", amount=n))
        elif kind == "bond" and n is not None:
            out.append(Effect(kind="bond", key="bond", amount=n))
        elif kind == "skill_hint":
            out.append(Effect(kind="hint", key="hint", amount=1))
    return tuple(out)


@dataclass(frozen=True)
class DbEvent:
    title: str
    owner: str
    owner_type: str
    choices: tuple[tuple[Effect, ...], ...]  # the certain effects of choice 1, 2, ... (top first)


@dataclass(frozen=True)
class DbMatch:
    event: DbEvent
    score: float  # the title ratio, 0..100


def _owned(e: DbEvent, trainee: Sequence[str]) -> bool | None:
    """True: the trainee's own event; False: another trainee's; None: not a trainee event (scenario, card)."""
    if not e.owner_type.startswith("uma"):
        return None
    if not trainee:
        return True  # trainee unknown: any trainee's event may be this one
    own = norm(e.owner)
    return any(fuzz.ratio(own, norm(t)) >= OWNER_MATCH for t in trainee)


def _rank(e: DbEvent, trainee: Sequence[str]) -> int | None:
    """Scope and order (old `find_event` prio): the trainee's own 0, scenario and common 1, support cards 2."""
    owned = _owned(e, trainee)
    if owned is False:
        return None
    if owned:
        return 0
    return 1 if e.owner_type in ("scenario", "common") else 2


class EventDatabase:
    def __init__(self, events: Sequence[DbEvent]) -> None:
        self.events = tuple(events)
        self._norm = tuple(norm(e.title) for e in self.events)

    @classmethod
    def load(cls, path: Path = EVENTS_JSON) -> EventDatabase:
        return _load(path)

    def find(self, title: str, choices: int, trainee: Sequence[str] = ()) -> DbMatch | None:
        """The event with this title and number of choices, in the trainee's scope (`trainee`: the card and character
        names, empty when unknown). None when nothing matches or the best candidates disagree on the outcomes."""
        want = norm(title)
        if not want or want in NEVER_EVENTS:
            return None
        hits: list[tuple[float, int, DbEvent]] = []
        for e, t in zip(self.events, self._norm, strict=True):
            if len(e.choices) != choices:
                continue
            score = fuzz.ratio(want, t)
            rank = _rank(e, trainee) if score >= MATCH_MIN else None
            if rank is not None:
                hits.append((score, rank, e))
        if not hits:
            return None
        top = max(h[0] for h in hits)
        near = [h for h in hits if h[0] >= top - NEAR]
        best = min(h[1] for h in near)
        group = [h for h in near if h[1] == best]
        if len({h[2].choices for h in group}) > 1:
            return None  # the same title with different outcomes (several cards or outfits): refuse, don't guess
        score, _, event = max(group, key=lambda h: h[0])
        return DbMatch(event=event, score=score)


@cache
def _load(path: Path) -> EventDatabase:
    doc = json.loads(path.read_text(encoding="utf-8"))
    events = []
    for r in doc["records"]:
        idx = [c["index"] for c in r["choices"]]
        if not idx or idx != list(range(1, len(idx) + 1)):
            continue  # a choice listed twice (success / failure) or out of order: its outcome is not one row
        events.append(
            DbEvent(
                title=r["title"],
                owner=r.get("owner") or "",
                owner_type=r.get("owner_type") or "",
                choices=tuple(outcome_effects(c["outcomes"]) for c in r["choices"]),
            )
        )
    return EventDatabase(events)
