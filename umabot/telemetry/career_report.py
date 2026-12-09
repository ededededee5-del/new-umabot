"""The career summary (speed and rank roadmap R0), from the run DB only: it reads, never writes.

- The rating split the result screen gives: rank, rating, stat score and the residual (unique level, skills, the rest).
- How the turns went: the last turn action decided on each turn (train by facility, rest, race, ...).
- SP left at Finish: the last skill-list plan's points less what it planned to buy (what a failed Learn leaves isn't
  seen here, so it is the planned figure).
- Where the career fell behind: the stats at the Grand Concert checkpoints against the playbook's source targets
  (docs/reference/grand-concert-playbook.md 3.3), and the stat score against its derived S+ floor. These are alarms,
  not targets (the playbook's words): the first short stat is named.
"""

from __future__ import annotations

import json
import sqlite3
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from umabot.core.state import STATS
from umabot.policy.value.rating import RatingTables
from umabot.telemetry.rundb import careers_columns, read_only_uri

TURN_ACTIONS = ("rest", "recreation", "rest_recreation", "infirmary", "race")  # plus every "train:<facility>"


@dataclass(frozen=True)
class Checkpoint:
    turn: int
    name: str
    targets: dict[str, int]  # stat -> the source target (playbook 3.3 "Source targets")
    floor: int  # the derived S+ floor of the stat score, run-like (playbook 3.3)


CHECKPOINTS = (
    Checkpoint(24, "end of Junior", {"speed": 400, "wit": 250}, 1000),
    Checkpoint(48, "end of Classic", {"speed": 900, "power": 600, "wit": 600}, 4000),
    Checkpoint(58, "before Senior summer", {"speed": 1200, "power": 800, "wit": 800}, 6100),
    Checkpoint(72, "Grand Concert", {}, 8250),
)


@dataclass(frozen=True)
class CheckpointRead:
    turn: int  # the checkpoint's turn
    seen_turn: int | None  # the first turn screen read at or after it (None: none was)
    stats: dict[str, int] | None
    stat_score: int | None
    floor: int
    short: dict[str, tuple[int, int]] = field(default_factory=dict)  # stat -> (had, target)


@dataclass(frozen=True)
class CareerSummary:
    career_id: str
    trainee: str | None
    minutes: float | None
    rank: str | None
    rating: int | None
    stat_score: int | None
    residual: int | None
    final_stats: dict[str, int] | None
    sp_left: int | None
    actions: dict[str, int]
    checkpoints: list[CheckpointRead]
    deck: str | None = None  # the Support Formation deck, when the start recorded one (R-1, 2026-12)

    @property
    def fell_behind(self) -> str | None:
        for c in self.checkpoints:
            if c.short:
                stat, (had, want) = next(iter(c.short.items()))
                return f"turn {c.turn}: {stat} {had} < {want}"
        return None


def _rows(con: sqlite3.Connection, sql: str, args: tuple[object, ...]) -> list[tuple[object, ...]]:
    return con.execute(sql, args).fetchall()


def finished_careers(db: Path) -> list[str]:
    """Ended careers that reached the result screen, newest first."""
    con = sqlite3.connect(read_only_uri(db), uri=True)
    try:
        rows = _rows(
            con,
            "SELECT c.career_id FROM careers c WHERE c.ended IS NOT NULL AND EXISTS (SELECT 1 FROM decisions d "
            "WHERE d.career_id = c.career_id AND d.chosen = 'career_rank') ORDER BY c.started DESC",
            (),
        )
        return [str(r[0]) for r in rows]
    finally:
        con.close()


def _is_action(chosen: str) -> bool:
    return chosen.startswith("train:") or chosen in TURN_ACTIONS


def career_summary(db: Path, career_id: str, tables: RatingTables | None = None) -> CareerSummary:
    rt = tables if tables is not None else RatingTables.load()
    con = sqlite3.connect(read_only_uri(db), uri=True)
    try:
        row = con.execute("SELECT started, ended FROM careers WHERE career_id = ?", (career_id,)).fetchone()
        if row is None:
            raise KeyError(f"no career {career_id}")
        started, ended = row
        deck = None
        if "deck" in careers_columns(con):  # a run DB from before 2026-12 has no deck column
            (d,) = con.execute("SELECT deck FROM careers WHERE career_id = ?", (career_id,)).fetchone()
            deck = None if d is None else str(d)
        minutes = None if ended is None else (float(ended) - float(started)) / 60.0
        mem = con.execute(
            "SELECT data_json FROM memory WHERE career_id = ? ORDER BY rowid DESC LIMIT 1", (career_id,)
        ).fetchone()
        trainee = None
        if mem is not None:
            trainee = json.loads(mem[0]).get("trainee")
        decisions = _rows(
            con,
            "SELECT turn, chosen, inputs_json FROM decisions WHERE career_id = ? ORDER BY rowid",
            (career_id,),
        )
        final: dict[str, object] = {}
        last_action: dict[int, str] = {}
        skills_plan: tuple[dict[str, object], str] | None = None
        for turn, chosen, inputs_json in decisions:
            chosen = str(chosen)
            if chosen == "career_rank":
                final = json.loads(str(inputs_json))
            elif turn is not None and _is_action(chosen):
                last_action[int(turn)] = chosen  # type: ignore[call-overload]
            elif chosen.startswith("skills:"):
                inputs = json.loads(str(inputs_json))
                if "points" in inputs:
                    skills_plan = (inputs, chosen)
        sp_left = None
        if skills_plan is not None:
            inputs, chosen = skills_plan
            offers = inputs.get("offers", {})
            names = [] if chosen == "skills:none" else chosen.removeprefix("skills:").split(",")
            cost = sum(int(offers.get(n, 0)) for n in names) if isinstance(offers, dict) else 0
            sp_left = int(inputs["points"]) - cost  # type: ignore[call-overload]
        seen = _rows(
            con,
            "SELECT turn, state_json FROM turns WHERE career_id = ? AND phase = 'seen' AND state_json IS NOT NULL "
            "ORDER BY turn, rowid",
            (career_id,),
        )
    finally:
        con.close()
    states: dict[int, dict[str, int]] = {}
    for turn, state_json in seen:
        states.setdefault(int(turn), json.loads(str(state_json))["stats"])  # type: ignore[call-overload]
    checkpoints = []
    for cp in CHECKPOINTS:
        at = min((t for t in states if t >= cp.turn), default=None)
        stats = states.get(at) if at is not None else None
        score = rt.stat_score(stats) if stats is not None and set(stats) == set(STATS) else None
        short = {} if stats is None else {s: (stats[s], v) for s, v in cp.targets.items() if stats[s] < v}
        checkpoints.append(CheckpointRead(cp.turn, at, stats, score, cp.floor, short))

    def num(key: str) -> int | None:
        v = final.get(key)
        return int(v) if isinstance(v, (int, float)) else None

    stats_final = final.get("stats")
    return CareerSummary(
        career_id=career_id,
        trainee=trainee,
        minutes=minutes,
        rank=str(final["rank"]) if "rank" in final else None,
        rating=num("rating"),
        stat_score=num("stat_score"),
        residual=num("residual"),
        final_stats=dict(stats_final) if isinstance(stats_final, dict) else None,
        sp_left=sp_left,
        actions=dict(Counter(last_action.values())),
        checkpoints=checkpoints,
        deck=deck,
    )


def _n(x: int | None) -> str:
    return "?" if x is None else f"{x:,}"


def summary_line(s: CareerSummary) -> str:
    """One line for the loop's log after each career."""
    total = sum(s.actions.values())
    train = {k.removeprefix("train:"): v for k, v in s.actions.items() if k.startswith("train:")}
    shares = ", ".join(f"{f} {v / total:.0%}" for f, v in sorted(train.items(), key=lambda kv: -kv[1])) if total else ""
    other = sum(v for k, v in s.actions.items() if not k.startswith("train:"))
    parts = [
        f"career {s.career_id}: {s.rank or '?'} {_n(s.rating)}",
        f"stat score {_n(s.stat_score)}",
        f"residual {_n(s.residual)}",
        f"SP left {_n(s.sp_left)}",
        f"{s.minutes:.0f} min" if s.minutes is not None else "? min",
        *([f"deck {s.deck}"] if s.deck else []),
        f"turns: {shares}" + (f", other {other / total:.0%}" if total and other else ""),
    ]
    behind = s.fell_behind
    parts.append(f"fell behind: {behind}" if behind else "no checkpoint short")
    return "; ".join(parts)


def render(s: CareerSummary) -> str:
    out = [f"# Career {s.career_id}" + (f" ({s.trainee})" if s.trainee else ""), "", summary_line(s), ""]
    out += ["| Checkpoint | Turn read | Stat score | S+ floor | Short |", "|---|---|---|---|---|"]
    for c, cp in zip(s.checkpoints, CHECKPOINTS, strict=True):
        short = ", ".join(f"{k} {a} < {b}" for k, (a, b) in c.short.items()) or "-"
        score = _n(c.stat_score)
        flag = " (under)" if c.stat_score is not None and c.stat_score < c.floor else ""
        out.append(f"| {cp.name} ({cp.turn}) | {c.seen_turn or '-'} | {score}{flag} | {c.floor:,} | {short} |")
    if s.final_stats:
        out += ["", "Final stats: " + ", ".join(f"{k} {s.final_stats.get(k)}" for k in STATS)]
    return "\n".join(out) + "\n"
