"""The run DB (prompt §13; plan M3, call 12): one SQLite file, `runs/umabot.sqlite`, shared by every run.

- `careers`: one row per career the bot plays, with its Support Formation deck when the start selected a named one
  (master prompt 2026-12 R-1: career reports and calibration split by deck).
- `turns`: append-only, per career turn: `seen` (the turn screen was read), `intended` (written before a commit input),
  `done` (the input landed). A restart resumes from these rows; `reconcile` decides how.
- `events`: anything a later run must count (game restarts for the hourly budget, recoveries, pauses).
- `dailies`: one row per game day whose dailies finished (M7), so `umabot loop` runs them once a day.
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

# The schema's version, kept in SQLite's `PRAGMA user_version` (D3, M10 shortcuts audit). Files written before it
# existed read 0 and hold the version-1 tables. Bump it with any change to _SCHEMA that an older bot can't write to.
SCHEMA_VERSION = 1  # careers.deck (R-1) is nullable and added in place: older bots still write, so no bump

_SCHEMA = """
CREATE TABLE IF NOT EXISTS careers (
    career_id TEXT PRIMARY KEY,
    started REAL NOT NULL,
    ended REAL,
    note TEXT NOT NULL DEFAULT '',
    deck TEXT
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
CREATE TABLE IF NOT EXISTS decisions (
    career_id TEXT NOT NULL,
    turn INTEGER,
    seq INTEGER NOT NULL,
    screen TEXT NOT NULL,
    layer TEXT NOT NULL,
    inputs_json TEXT NOT NULL,
    candidates_json TEXT NOT NULL,
    rules_json TEXT NOT NULL,
    chosen TEXT NOT NULL,
    config_hash TEXT NOT NULL,
    playbook_commit TEXT NOT NULL,
    shadow INTEGER NOT NULL,
    t REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS decisions_by_turn ON decisions(career_id, turn, seq);
CREATE TABLE IF NOT EXISTS memory (
    career_id TEXT NOT NULL,
    turn INTEGER,
    data_json TEXT NOT NULL,
    t REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS memory_by_career ON memory(career_id);
CREATE TABLE IF NOT EXISTS dailies (
    day TEXT PRIMARY KEY,
    summary_json TEXT NOT NULL,
    t REAL NOT NULL
);
CREATE VIEW IF NOT EXISTS outcomes AS
SELECT d.*,
    (SELECT s.state_json FROM turns s
      WHERE s.career_id = d.career_id AND s.turn = d.turn + 1 AND s.phase = 'seen' AND s.state_json IS NOT NULL
      ORDER BY s.rowid LIMIT 1) AS next_state_json
FROM decisions d;
"""

Layer = Literal["gate", "planner", "value", "override", "default"]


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


class DecisionRow(_Frozen):
    """One policy decision (spec 4.6): what it saw, what it weighed, which rules fired, what it chose."""

    career_id: str
    turn: int | None
    seq: int  # 1-based, counted per (career, turn)
    screen: str
    layer: Layer
    inputs: dict[str, object]
    candidates: list[dict[str, object]]
    rules: list[str]
    chosen: str
    config_hash: str
    playbook_commit: str
    shadow: bool
    t: float


class RunDb:
    def __init__(self, path: Path, clock: Callable[[], float] = time.time) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self.clock = clock
        self._db = sqlite3.connect(path, isolation_level=None)  # autocommit: every row is on disk when written
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("PRAGMA foreign_keys=ON")
        version = int(self._db.execute("PRAGMA user_version").fetchone()[0])
        if version > SCHEMA_VERSION:  # written by a newer bot: never write rows into a schema this one doesn't know
            self._db.close()
            raise RuntimeError(f"run DB {path} has schema version {version}, newer than this bot's {SCHEMA_VERSION}")
        self._db.executescript(_SCHEMA)
        self._add_deck_column()
        if version < SCHEMA_VERSION:
            self._db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

    def close(self) -> None:
        self._db.close()

    def _add_deck_column(self) -> None:
        """A run DB made before the `deck` column (2026-12) gains it; its older careers read None."""
        if "deck" not in careers_columns(self._db):
            self._db.execute("ALTER TABLE careers ADD COLUMN deck TEXT")

    # careers

    def open_career(self, note: str = "") -> str:
        career_id = uuid.uuid4().hex[:12]
        self._db.execute(
            "INSERT INTO careers (career_id, started, ended, note) VALUES (?, ?, NULL, ?)",
            (career_id, self.clock(), note),
        )
        return career_id

    def set_deck(self, career_id: str, deck: str) -> None:
        """The Support Formation deck (its name in the game) this career started with."""
        cur = self._db.execute("UPDATE careers SET deck = ? WHERE career_id = ?", (deck, career_id))
        if cur.rowcount == 0:
            raise KeyError(f"no career {career_id}")

    def deck(self, career_id: str) -> str | None:
        row = self._db.execute("SELECT deck FROM careers WHERE career_id = ?", (career_id,)).fetchone()
        return None if row is None or row[0] is None else str(row[0])

    def current_career(self) -> str | None:
        # a shadow run's row is never resumed (the app's Stop kills it before it can end its row, live 2026-11-17), nor
        # a dailies, nav or tour run's (no career; one killed mid-way leaves its row open: M7 review S1,
        # live 2026-11-26)
        row = self._db.execute(
            "SELECT career_id FROM careers WHERE ended IS NULL"
            " AND IFNULL(note, '') NOT IN ('shadow', 'dailies', 'nav', 'tour') "
            "ORDER BY started DESC, rowid DESC LIMIT 1"
        ).fetchone()
        return None if row is None else str(row[0])

    def close_other_careers(self, career_id: str) -> list[str]:
        """End every open career but `career_id` (the game holds one career at a time, so a new one means the others
        are over or were never started: a start that paused before turn 1). Returns the ids ended."""
        rows = self._db.execute(
            "SELECT career_id FROM careers WHERE ended IS NULL AND career_id != ? ORDER BY started", (career_id,)
        ).fetchall()
        for (cid,) in rows:
            self.end_career(str(cid))
        return [str(cid) for (cid,) in rows]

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

    # decisions and career memory

    def decision(
        self,
        career_id: str,
        turn: int | None,
        screen: str,
        layer: Layer,
        inputs: Mapping[str, object],
        candidates: list[dict[str, object]],
        rules: list[str],
        chosen: str,
        *,
        config_hash: str,
        playbook_commit: str,
        shadow: bool,
    ) -> DecisionRow:
        top = self._db.execute(
            "SELECT MAX(seq) FROM decisions WHERE career_id = ? AND turn IS ?", (career_id, turn)
        ).fetchone()[0]
        row = DecisionRow(
            career_id=career_id,
            turn=turn,
            seq=1 + (top or 0),
            screen=screen,
            layer=layer,
            inputs=dict(inputs),
            candidates=candidates,
            rules=rules,
            chosen=chosen,
            config_hash=config_hash,
            playbook_commit=playbook_commit,
            shadow=shadow,
            t=self.clock(),
        )
        self._db.execute(
            "INSERT INTO decisions VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                row.career_id,
                row.turn,
                row.seq,
                row.screen,
                row.layer,
                json.dumps(row.inputs, default=str),
                json.dumps(row.candidates, default=str),
                json.dumps(row.rules),
                row.chosen,
                row.config_hash,
                row.playbook_commit,
                int(row.shadow),
                row.t,
            ),
        )
        return row

    def decisions(self, career_id: str) -> list[DecisionRow]:
        rows = self._db.execute(
            "SELECT career_id, turn, seq, screen, layer, inputs_json, candidates_json, rules_json, chosen, "
            "config_hash, playbook_commit, shadow, t FROM decisions WHERE career_id = ? ORDER BY rowid",
            (career_id,),
        ).fetchall()
        return [
            DecisionRow(
                career_id=r[0],
                turn=r[1],
                seq=r[2],
                screen=r[3],
                layer=r[4],
                inputs=json.loads(r[5]),
                candidates=json.loads(r[6]),
                rules=json.loads(r[7]),
                chosen=r[8],
                config_hash=r[9],
                playbook_commit=r[10],
                shadow=bool(r[11]),
                t=r[12],
            )
            for r in rows
        ]

    def save_memory(self, career_id: str, turn: int | None, data_json: str) -> None:
        self._db.execute("INSERT INTO memory VALUES (?, ?, ?, ?)", (career_id, turn, data_json, self.clock()))

    def load_memory(self, career_id: str) -> str | None:
        """The latest saved memory for this career, or None."""
        row = self._db.execute(
            "SELECT data_json FROM memory WHERE career_id = ? ORDER BY rowid DESC LIMIT 1", (career_id,)
        ).fetchone()
        return None if row is None else str(row[0])

    # dailies (M7): one row per game day the dailies finished (umabot/supervisor/dailies_day.py names the day)

    def dailies_done(self, day: str) -> bool:
        return self._db.execute("SELECT 1 FROM dailies WHERE day = ?", (day,)).fetchone() is not None

    def mark_dailies(self, day: str, summary: Mapping[str, object]) -> None:
        self._db.execute(
            "INSERT OR REPLACE INTO dailies VALUES (?, ?, ?)",
            (day, json.dumps(dict(summary), default=str), self.clock()),
        )

    # events

    def event(self, run_id: str, kind: str, data: Mapping[str, object]) -> None:
        self._db.execute(
            "INSERT INTO events VALUES (?, ?, ?, ?)", (run_id, self.clock(), kind, json.dumps(dict(data), default=str))
        )

    def play_seconds_since(self, since_t: float) -> float:
        """Seconds of bot runs since `since_t` (the daily play cap): `play_seconds`."""
        return play_seconds(self._db, since_t)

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


def careers_columns(con: sqlite3.Connection) -> set[str]:
    """The `careers` table's columns (a read-only reader of an older run DB finds no `deck`)."""
    return {str(r[1]) for r in con.execute("PRAGMA table_info(careers)")}


def read_only_uri(path: Path | str) -> str:
    """A SQLite URI that opens `path` read-only (`sqlite3.connect(..., uri=True)`). `Path.as_uri()` escapes the path,
    so a '#', '?' or '%' in a folder name can't cut the URI and drop its `?mode=ro` (M5 review minor)."""
    return Path(path).resolve().as_uri() + "?mode=ro"


def play_seconds(con: sqlite3.Connection, since_t: float) -> float:
    """Seconds of bot runs since `since_t` (the daily play cap; also the app's Dashboard): each run that wrote a `start`
    event counts from it (or from `since_t`) to its `exit` event, or to its last event when it died without one."""
    rows = con.execute(
        "SELECT MIN(CASE WHEN kind = 'start' THEN t END), MAX(CASE WHEN kind = 'exit' THEN t END), MAX(t) "
        "FROM events GROUP BY run_id HAVING MIN(CASE WHEN kind = 'start' THEN t END) IS NOT NULL AND MAX(t) >= ?",
        (since_t,),
    ).fetchall()
    return float(sum(max(0.0, (end if end is not None else last) - max(start, since_t)) for start, end, last in rows))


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
