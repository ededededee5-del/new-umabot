"""Entry fans for the trainee's goal races (live 2026-11-16: Arima Kinen needs 25,000 fans; the goal box shows that
only once the race before it is done, too late to race for them). The plan's career goals give each goal race and
its date; master.mdb's `single_mode_program.need_fan_count` (data/sim/races.json, tools/export_sim_data.py) gives the
fans a race needs to enter. The planner races for them ahead, within ENTRY_LOOKAHEAD turns of the race."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from umabot.core.config import ROOT
from umabot.policy.trainees.plan import TraineePlan

ENTRY_LOOKAHEAD = 12  # turns before a goal race when its entry fans are looked at (two months ahead)
RACES_JSON = ROOT / "data" / "sim" / "races.json"
YEARS = ("Junior", "Classic", "Senior")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
# "Classic Late Dec: Arima Kinen (top 3)"; fan goals ("by Classic Late Mar: 5,000 fans") don't match
_GOAL = re.compile(rf"^({'|'.join(YEARS)}) (Early|Late) ({'|'.join(MONTHS)}): (?P<race>.+?) \((?:top \d|win|run)\)$")


@dataclass(frozen=True)
class Entry:
    turn: int
    race: str
    fans: int  # needed to enter


def goal_turn(year: str, half: str, month: str) -> int:
    """The live turn number of a half-month (Junior Early Jan = 1; Classic Late Dec = 48)."""
    return YEARS.index(year) * 24 + MONTHS.index(month) * 2 + (1 if half == "Late" else 0) + 1


@cache
def _needs(path: Path = RACES_JSON) -> dict[tuple[str, int], int]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    rows = raw["values"] if isinstance(raw, dict) else raw
    return {(str(r["name"]), int(r["turn"])): int(r["fans_needed"]) for r in rows}


def goal_entries(plan: TraineePlan) -> tuple[Entry, ...]:
    """The plan's goal races that need fans to enter, in date order."""
    needs = _needs()
    out = []
    for g in plan.career_goals:
        m = _GOAL.match(g.strip())
        if m is None:
            continue
        turn = goal_turn(m.group(1), m.group(2), m.group(3))
        fans = needs.get((m["race"], turn), 0)
        if fans > 0:
            out.append(Entry(turn, m["race"], fans))
    return tuple(sorted(out, key=lambda e: e.turn))


def next_entry(plan: TraineePlan, turn: int, lookahead: int = ENTRY_LOOKAHEAD) -> Entry | None:
    """The goal race after `turn`, within `lookahead` turns, that needs the most fans to enter (None: none). The
    biggest governs: St. Lite Kinen's 1,750 must not hide Arima Kinen's 25,000 six turns later."""
    window = [e for e in goal_entries(plan) if turn < e.turn <= turn + lookahead]
    return max(window, key=lambda e: (e.fans, -e.turn)) if window else None
