"""The trainee plan's goal races: turn, race, placing needed and distance.

The plan's `career_goals` are the owner's guide text ("Classic Early Apr: Satsuki Sho (top 5)"); the distance comes
from `data/races.json` (tools/export_races.py, master.mdb). Fan goals and "top 3 in 3 G1 race(s)" goals are not
single races and are left out.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from functools import cache
from pathlib import Path
from typing import NamedTuple

from umabot.core.config import ROOT
from umabot.policy.trainees.plan import TraineePlan

RACES_JSON = ROOT / "data" / "races.json"
_YEARS = ("junior", "classic", "senior")
_MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
_WHEN = re.compile(r"^(junior|classic|senior) (early|late) ([a-z]{3})$", re.IGNORECASE)
_GOAL = re.compile(r"^([A-Za-z]+ [A-Za-z]+ [A-Za-z]{3}): (.+) \((run|win|top [1-9])\)$")


class GoalRace(NamedTuple):
    turn: int  # 1..72, Junior Early Jan = 1 (the turn reader's numbering)
    race: str
    place: int  # the placing needed: 1 = win, 3 = top 3; 0 = run only (no placing needed)
    distance: int | None  # metres; None when data/races.json does not know the race


def goal_turn(when: str) -> int:
    """'Classic Early Apr' -> 31, the same numbering as the turn reader (perception/readers/turn.parse_date)."""
    m = _WHEN.match(when.strip())
    if not m:
        raise ValueError(f"not a career date: {when!r}")
    year, half, month = (g.lower() for g in m.groups())
    if month not in _MONTHS:
        raise ValueError(f"not a career date: {when!r}")
    return _YEARS.index(year) * 24 + _MONTHS.index(month) * 2 + (1 if half == "late" else 0) + 1


def parse_goal(text: str) -> tuple[int, str, int] | None:
    """(turn, race, place) of a single-race career goal; None for any other goal."""
    m = _GOAL.match(text.strip())
    if not m:
        return None
    try:
        turn = goal_turn(m.group(1))
    except ValueError:
        return None
    cond = m.group(3)
    place = 0 if cond == "run" else 1 if cond == "win" else int(cond.split()[1])
    return turn, m.group(2), place


@cache
def _distances(path: Path) -> Mapping[str, int]:
    races = json.loads(path.read_text(encoding="utf-8"))["races"]
    # a name master.mdb runs at several distances (JBC Classic) takes the longest: Stamina is planned for the most
    return {str(name): max(int(d) for d in ds) for name, ds in races.items() if ds}


def load_race_distances(path: Path = RACES_JSON) -> Mapping[str, int]:
    return _distances(path)


def goal_races(plan: TraineePlan, distances: Mapping[str, int] | None = None) -> tuple[GoalRace, ...]:
    """The plan's single-race career goals in turn order."""
    dist = load_race_distances() if distances is None else distances
    out: list[GoalRace] = []
    for text in plan.career_goals:
        g = parse_goal(text)
        if g is not None:
            turn, race, place = g
            out.append(GoalRace(turn, race, place, dist.get(race)))
    return tuple(sorted(out, key=lambda r: r.turn))
