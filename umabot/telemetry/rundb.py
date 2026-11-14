"""The run DB (prompt §13; plan M3, call 12): one SQLite file, `runs/umabot.sqlite`, shared by every run.

- `careers`: one row per career the bot plays.
- `turns`: append-only, per career turn: `seen` (the turn screen was read), `intended` (written before a commit input),
  `done` (the input landed). A restart resumes from these rows; `reconcile` decides how.
- `events`: anything a later run must count (game restarts for the hourly budget, recoveries, pauses).
WAL mode, so the desktop app (M10) can read while the bot writes.
"""

from __future__ import annotations

import json
import sqlite3
import time
import uuid
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from umabot.core.state import TurnState
from umabot.perception.readers.base import Unsure

Phase = Literal["seen", "intended", "done"]
ResumeKind = Literal["fresh", "continue", "redecide", "next_turn"]

_SCHEMA = """
CREATE TABLE IF NOT EXISTS careers (
    career_id TEXT PRIMARY KEY,
    started REAL NOT NULL,
    ended REAL,
    note TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS turns (
    career_id TEXT NOT NULL REFERENCES careers(career_id),
    turn INTEGER NOT NULL,
    phase TEXT NOT NULL,
    action TEXT,
    state_json TEXT,
    screen TEXT NOT NULL,
    t REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS turns_by_career ON turns(career_id, turn);
CREATE TABLE IF NOT EXISTS events (
    run_id TEXT NOT NULL,
    t REAL NOT NULL,
    kind TEXT NOT NULL,
    data_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS events_by_kind ON events(kind, t);
"""


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class TurnRecord(_Frozen):
    career_id: str
    turn: int = Field(ge=1, le=78)
    phase: Phase
    action: str | None
    state_json: str | None  # the TurnState read on a `seen` row
    screen: str
    t: float  # wall-clock seconds


class EventRecord(_Frozen):
    run_id: str
    t: float
    kind: str
    data: dict[str, object]


class RunDb:
    def __init__(self, path: Path, clock: Callable[[], float] = time.time) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self.clock = clock
        self._db = sqlite3.connect(path, isolation_level=None)  # autocommit: every row is on disk when written
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("PRAGMA foreign_keys=ON")
        self._db.executescript(_SCHEMA)

    def close(self) -> None:
        self._db.close()

    # careers

    def open_career(self, note: str = "") -> str:
        career_id = uuid.uuid4().hex[:12]
        self._db.execute("INSERT INTO careers VALUES (?, ?, NULL, ?)", (career_id, self.clock(), note))
        return career_id

    def current_career(self) -> str | None:
        row = self._db.execute(
            "SELECT career_id FROM careers WHERE ended IS NULL ORDER BY started DESC, rowid DESC LIMIT 1"
        ).fetchone()
        return None if row is None else str(row[0])

    def end_career(self, career_id: str) -> None:
        cur = self._db.execute("UPDATE careers SET ended = ? WHERE career_id = ?", (self.clock(), career_id))
        if cur.rowcount == 0:
            raise KeyError(f"no career {career_id}")

    # turns

    def _turn(
        self, career_id: str, turn: int, phase: Phase, action: str | None, state_json: str | None, screen: str
    ) -> TurnRecord:
        rec = TurnRecord(
            career_id=career_id,
            turn=turn,
            phase=phase,
            action=action,
            state_json=state_json,
            screen=screen,
            t=self.clock(),
        )
        self._db.execute(
            "INSERT INTO turns VALUES (?, ?, ?, ?, ?, ?, ?)",
            (rec.career_id, rec.turn, rec.phase, rec.action, rec.state_json, rec.screen, rec.t),
        )
        return rec

    def seen(self, career_id: str, turn: int, state: TurnState | None, screen: str) -> TurnRecord:
        if state is not None and state.turn != turn:
            raise ValueError(f"the state read says turn {state.turn}, not {turn}")
        return self._turn(career_id, turn, "seen", None, state.model_dump_json() if state else None, screen)

    def intend(self, career_id: str, turn: int, action: str) -> TurnRecord:
        return self._turn(career_id, turn, "intended", action, None, "")

    def done(self, career_id: str, turn: int, action: str) -> TurnRecord:
        return self._turn(career_id, turn, "done", action, None, "")

    def last(self, career_id: str) -> TurnRecord | None:
        """The latest row of the highest turn."""
        row = self._db.execute(
            "SELECT career_id, turn, phase, action, state_json, screen, t FROM turns WHERE career_id = ? "
            "ORDER BY turn DESC, rowid DESC LIMIT 1",
            (career_id,),
        ).fetchone()
        if row is None:
            return None
        keys = ("career_id", "turn", "phase", "action", "state_json", "screen", "t")
        return TurnRecord.model_validate(dict(zip(keys, row, strict=True)))

    # events

    def event(self, run_id: str, kind: str, data: Mapping[str, object]) -> None:
        self._db.execute(
            "INSERT INTO events VALUES (?, ?, ?, ?)", (run_id, self.clock(), kind, json.dumps(dict(data), default=str))
        )

    def race_days_after(self, career_id: str, turn: int) -> int:
        """Race days the bot logged for this career after turn `turn` (the last turn it had read). By turn, not time:
        on race day the bot still records rows under that turn (the race entry), after the race_day event."""
        return sum(
            1 for e in self.events(RACE_DAY) if e.data.get("career") == career_id and e.data.get("after_turn") == turn
        )

    def events(
        self, kind: str | None = None, since_t: float | None = None, within_s: float | None = None
    ) -> list[EventRecord]:
        """Events in time order. `within_s` counts back from this DB's own clock (wall time by default): use it for
        budgets such as "restarts in the last hour", so a caller on another clock can't get the base wrong."""
        if within_s is not None:
            if since_t is not None:
                raise ValueError("give since_t or within_s, not both")
            since_t = self.clock() - within_s
        sql = "SELECT run_id, t, kind, data_json FROM events WHERE 1 = 1"
        args: list[object] = []
        if kind is not None:
            sql += " AND kind = ?"
            args.append(kind)
        if since_t is not None:
            sql += " AND t >= ?"
            args.append(since_t)
        rows = self._db.execute(sql + " ORDER BY t, rowid", args).fetchall()
        return [EventRecord(run_id=r[0], t=r[1], kind=r[2], data=json.loads(r[3])) for r in rows]


RACE_DAY = "race_day"  # event kind: the bot reached a race-day screen; data {"career", "after_turn"}


def reconcile(last: TurnRecord | None, screen_turn: int, race_days: int = 0) -> ResumeKind:
    """How to resume when the turn screen shows `screen_turn` and `last` is the stored record (pure). `race_days` is
    how many race-day screens the bot logged since `last`: a goal-race turn shows no turn screen, so each one may
    account for one more turn in between (replay gate, Task 11). Anything else is a mismatch: never a guess."""
    if last is None:
        return "fresh"
    if screen_turn == last.turn:
        return "redecide" if last.phase == "intended" else "continue"
    if last.turn + 1 <= screen_turn <= last.turn + 1 + race_days:
        return "next_turn"
    raise Unsure("turn", f"screen {screen_turn}, stored {last.turn}")
