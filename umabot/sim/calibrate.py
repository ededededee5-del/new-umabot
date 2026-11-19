"""Live careers against simulated ones, turn by turn (M6 Task 1): is the simulator a fair stand-in for the game?

A live curve is each turn's turn-screen read from the run DB (`turns.state_json`, the latest read of the turn); a
simulated curve is the same reads from `n` simulated careers (`PolicyPlayer.turns`), as p10/p50/p90 per turn. Turns a
live career has no read for are skipped, never interpolated; a simulated career that ended early (a lost goal race)
counts only up to its last turn. The fit score is the mean |log(live / simulated median)| over checkpoints and keys.
"""

from __future__ import annotations

import json
import math
import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from umabot.core.state import STATS, TurnState
from umabot.telemetry.rundb import read_only_uri

KEYS = (*STATS, "skill_pts", "energy")
CHECKPOINTS = (12, 24, 36, 48, 60, 72, 77)

Point = dict[str, int]


@dataclass(frozen=True)
class Band:
    p10: float
    p50: float
    p90: float


@dataclass(frozen=True)
class Row:
    turn: int
    key: str
    career: int  # index into the live careers
    live: int
    sim: Band

    @property
    def ratio(self) -> float:
        return self.live / self.sim.p50 if self.sim.p50 else math.inf

    @property
    def inside(self) -> bool:
        return self.sim.p10 <= self.live <= self.sim.p90


def point(s: TurnState) -> Point:
    return {**s.stats, "skill_pts": s.skill_pts, "energy": s.energy}


def live_curve(db: Path, career_id: str) -> dict[int, Point]:
    con = sqlite3.connect(read_only_uri(db), uri=True)
    try:
        rows = con.execute(
            "SELECT turn, state_json FROM turns WHERE career_id = ? AND state_json IS NOT NULL ORDER BY t, rowid",
            (career_id,),
        ).fetchall()
    finally:
        con.close()
    return {int(t): point(TurnState.model_validate(json.loads(s))) for t, s in rows}  # later reads overwrite


def _pct(xs: Sequence[float], q: float) -> float:
    ys = sorted(xs)
    return ys[min(len(ys) - 1, max(0, round(q * (len(ys) - 1))))]


def sim_curve(
    card: str, n: int, seed: int = 1, deck: list[tuple[int | str, int]] | None = None
) -> tuple[dict[int, dict[str, Band]], int]:
    """({turn: {key: Band}}, careers that ended early) over `n` simulated careers from `seed`."""
    from umabot.sim.adapter import play_career

    per_turn: dict[int, dict[str, list[float]]] = {}
    ended = 0
    for k in range(n):
        res, player = play_career(card, seed + k, deck=deck)
        ended += int(not res.get("completed", True))
        for turn, s in player.turns.items():
            slot = per_turn.setdefault(turn, {key: [] for key in KEYS})
            for key, v in point(s).items():
                slot[key].append(v)
    curve = {
        t: {key: Band(_pct(v, 0.1), _pct(v, 0.5), _pct(v, 0.9)) for key, v in keys.items() if v}
        for t, keys in per_turn.items()
    }
    return curve, ended


def compare(
    live: Sequence[dict[int, Point]], sim: dict[int, dict[str, Band]], checkpoints: Sequence[int] = CHECKPOINTS
) -> list[Row]:
    rows = []
    for i, curve in enumerate(live):
        for t in checkpoints:
            if t not in curve or t not in sim:
                continue
            for key, v in curve[t].items():
                if key in sim[t]:
                    rows.append(Row(t, key, i, v, sim[t][key]))
    return rows


def fit_score(rows: Sequence[Row]) -> float:
    """Mean |log(live / simulated median)| (0 = the medians match); rows with a zero on either side are left out."""
    logs = [abs(math.log(r.live / r.sim.p50)) for r in rows if r.live > 0 and r.sim.p50 > 0]
    return sum(logs) / len(logs) if logs else 0.0
