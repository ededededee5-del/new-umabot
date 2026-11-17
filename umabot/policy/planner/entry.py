"""Entry fans for the trainee's goal races (live 2026-11-16: Arima Kinen needs 25,000 fans; the goal box shows that
only once the race before it is done, too late to race for them). The plan's career goals give each goal race and
its date; master.mdb's `single_mode_program.need_fan_count` (data/sim/races.json, tools/export_sim_data.py) gives the
fans a race needs to enter. The planner races for them ahead, within ENTRY_LOOKAHEAD turns of the race, but only when
it must (`entry_due`): the goal races before it pay at least the fans of the worst placing their goal allows,
and a race for fans waits while the free turns left exceed the races still needed plus ENTRY_MARGIN (live 2026-11-16:
from turn 36 four races for Arima's 25,000, 39,305 fans by turn 43, and the training lost showed at turn 55)."""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

from umabot.core.config import ROOT
from umabot.policy.trainees.plan import TraineePlan

ENTRY_LOOKAHEAD = 12  # turns before a goal race when its entry fans are looked at (two months ahead)
ENTRY_RACE_FANS = 3000  # what one race for fans is counted to pay (listed G2/G3 wins are 3,500-7,000, x~1.9 live)
ENTRY_MARGIN = 2  # free turns kept in hand (no fit race that turn, a poor placing)
RUN_PLACE = 5  # a goal race that only needs a run ("(run)") pays at least the 5th place's fans
# A goal race pays at least the listed fans of the worst placing that still meets it ("top 5" -> 5th, "win" -> 1st):
# it must be met anyway, or the career ends (cloud review 2026-11-17: every goal used to count as 3rd).
FIRST_FREE_TURN = 13  # before it only the debut can be raced (Junior Make Debut, turn 12; live 2026-11-16 turn 11)
RACES_JSON = ROOT / "data" / "sim" / "races.json"
YEARS = ("Junior", "Classic", "Senior")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
# "Classic Late Dec: Arima Kinen (top 3)"; fan goals ("by Classic Late Mar: 5,000 fans") don't match
_GOAL = re.compile(
    rf"^({'|'.join(YEARS)}) (Early|Late) ({'|'.join(MONTHS)}): (?P<race>.+?) \((?P<need>top \d|win|run)\)$"
)


@dataclass(frozen=True)
class Entry:
    turn: int
    race: str
    fans: int  # needed to enter


def goal_turn(year: str, half: str, month: str) -> int:
    """The live turn number of a half-month (Junior Early Jan = 1; Classic Late Dec = 48)."""
    return YEARS.index(year) * 24 + MONTHS.index(month) * 2 + (1 if half == "Late" else 0) + 1


@cache
def _rows(path: Path = RACES_JSON) -> dict[tuple[str, int], dict[str, Any]]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    rows = raw["values"] if isinstance(raw, dict) else raw
    return {(str(r["name"]), int(r["turn"])): r for r in rows}


def _needs() -> dict[tuple[str, int], int]:
    return {k: int(r["fans_needed"]) for k, r in _rows().items()}


def _goal_races(plan: TraineePlan) -> tuple[tuple[int, str, int], ...]:
    """(turn, race, the worst placing that meets it) for the plan's goal races."""
    out = []
    for g in plan.career_goals:
        m = _GOAL.match(g.strip())
        if m is not None:
            need = m["need"]
            place = 1 if need == "win" else RUN_PLACE if need == "run" else int(need.split()[1])
            out.append((goal_turn(m.group(1), m.group(2), m.group(3)), m["race"], place))
    return tuple(sorted(out))


def _race_turns(fans: int) -> frozenset[int]:
    """Turns whose calendar has a race these fans can enter (Maiden and Debut races don't count)."""
    return frozenset(
        t for (_, t), r in _rows().items() if r["grade"] not in ("Maiden", "Debut") and int(r["fans_needed"]) <= fans
    )


def _goal_pay(turn: int, race: str, place: int) -> int:
    row = _rows().get((race, turn))
    fans = row.get("fans") if row is not None else None
    return int(fans[place - 1]) if fans and len(fans) >= place else 0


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


def entry_due(plan: TraineePlan, turn: int, fans: int, lookahead: int = ENTRY_LOOKAHEAD) -> int:
    """The fans to race for now (0: none yet) for the goal races within `lookahead` turns that need fans to enter: the
    requirement less `fans` and the goal races' pay before it, when the free turns from `turn` up to it (no goal race,
    and a race these fans can enter on the calendar) are no more than the races needed (ENTRY_RACE_FANS each) plus
    ENTRY_MARGIN. The biggest due governs."""
    goals = _goal_races(plan)
    goal_turns = {t for t, _, _ in goals}
    open_turns = _race_turns(fans)
    due = 0
    for e in goal_entries(plan):
        if not turn < e.turn <= turn + lookahead:
            continue
        paid = sum(_goal_pay(t, r, place) for t, r, place in goals if turn <= t < e.turn)
        short = e.fans - fans - paid
        if short <= 0:
            continue
        free = sum(1 for t in range(max(turn, FIRST_FREE_TURN), e.turn) if t not in goal_turns and t in open_turns)
        if free <= math.ceil(short / ENTRY_RACE_FANS) + ENTRY_MARGIN:
            due = max(due, short)
    return due
