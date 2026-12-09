import sqlite3
from pathlib import Path

import pytest
from pydantic import ValidationError

from umabot.core.config import UmabotConfig
from umabot.core.state import Mood, TurnState
from umabot.perception.readers.base import Unsure
from umabot.telemetry.rundb import EventRecord, RunDb, TurnRecord, reconcile

STATS = {"speed": 300, "stamina": 250, "power": 200, "guts": 150, "wit": 180}
CAPS = dict.fromkeys(STATS, 1200)


class Clock:
    def __init__(self, t: float = 1000.0) -> None:
        self.t = t

    def now(self) -> float:
        self.t += 1.0
        return self.t


def state(turn: int) -> TurnState:
    return TurnState(
        year="classic",
        turn=turn,
        date_text="Classic Year Early Jun",
        goal_text="Win the Japanese Derby",
        energy=70,
        mood=Mood.GOOD,
        stats=STATS,
        caps=CAPS,
        skill_pts=120,
        infirmary_active=False,
    )


def rec(turn: int, phase: str, action: str | None = None) -> TurnRecord:
    return TurnRecord(career_id="c1", turn=turn, phase=phase, action=action, state_json=None, screen="", t=1.0)  # type: ignore[arg-type]


def test_reconcile_without_a_record_is_fresh() -> None:
    assert reconcile(None, 12) == "fresh"


def test_reconcile_same_turn_continues() -> None:
    assert reconcile(rec(turn=30, phase="seen"), 30) == "continue"
    assert reconcile(rec(turn=30, phase="done", action="rest"), 30) == "continue"


def test_reconcile_same_turn_after_intent_redecides() -> None:
    assert reconcile(rec(turn=30, phase="intended", action="rest"), 30) == "redecide"


def test_reconcile_next_turn() -> None:
    assert reconcile(rec(turn=30, phase="intended", action="rest"), 31) == "next_turn"


def test_reconcile_mismatch_is_unsure() -> None:  # Review Focus 5
    last = rec(turn=30, phase="seen")
    for screen in (12, 29, 32):
        with pytest.raises(Unsure, match=f"screen {screen}, stored 30") as err:
            reconcile(last, screen)
        assert err.value.field == "turn"


def test_reconcile_allows_one_turn_per_race_day_in_between() -> None:
    # Replay gate (Task 11): a goal-race turn shows the race-day screen, never the turn screen, so no turn row is
    # written for it; after a game restart the next turn screen is 2 ahead. Each race day the bot logged counts once.
    last = rec(turn=11, phase="done", action="train_speed")
    assert reconcile(last, 13, race_days=1) == "next_turn"
    assert reconcile(last, 14, race_days=2) == "next_turn"
    with pytest.raises(Unsure, match="screen 14, stored 11"):
        reconcile(last, 14, race_days=1)
    with pytest.raises(Unsure, match="screen 10, stored 11"):
        reconcile(last, 10, race_days=1)


def test_race_days_are_counted_per_career_after_a_turn(tmp_path: Path) -> None:
    db = RunDb(tmp_path / "umabot.sqlite", clock=Clock().now)
    db.event("r1", "race_day", {"career": "c1", "after_turn": 11})
    db.event("r1", "race_day", {"career": "c1", "after_turn": 11})  # two goal races in a row
    db.event("r1", "race_day", {"career": "c1", "after_turn": 9})
    db.event("r1", "race_day", {"career": "c2", "after_turn": 11})
    db.event("r1", "race_day", {"career": "c1", "after_turn": None})  # before any turn was read: never counted
    assert db.race_days_after("c1", 11) == 2 and db.race_days_after("c1", 9) == 1 and db.race_days_after("c3", 11) == 0


def test_a_row_written_on_the_race_day_does_not_hide_it(tmp_path: Path) -> None:
    # Replay gate: on race day the bot records the race entry under the last turn it read (11), after the race_day
    # event; counting by time from the last row found 0 race days and reconcile paused. Counting is by turn.
    db = RunDb(tmp_path / "umabot.sqlite", clock=Clock().now)
    c = db.open_career()
    db.seen(c, 11, None, "career_turn")
    db.event("r1", "race_day", {"career": c, "after_turn": 11})
    db.intend(c, 11, "enter_race")
    db.done(c, 11, "enter_race")
    last = db.last(c)
    assert last is not None and reconcile(last, 13, db.race_days_after(c, last.turn)) == "next_turn"


def test_open_career_ids_are_12_hex(tmp_path: Path) -> None:
    db = RunDb(tmp_path / "umabot.sqlite")
    a, b = db.open_career("first"), db.open_career()
    assert a != b and all(len(x) == 12 and int(x, 16) >= 0 for x in (a, b))
    db.close()


def test_records_survive_reopen(tmp_path: Path) -> None:
    path = tmp_path / "runs" / "umabot.sqlite"
    db = RunDb(path, clock=Clock().now)
    career = db.open_career("Maruzensky")
    seen = db.seen(career, 30, state(30), "career_turn")
    db.intend(career, 30, "rest")
    db.close()
    db = RunDb(path)
    assert db.current_career() == career
    last = db.last(career)
    assert last is not None and (last.turn, last.phase, last.action) == (30, "intended", "rest")
    assert seen.state_json is not None and TurnState.model_validate_json(seen.state_json) == state(30)
    assert seen.screen == "career_turn" and seen.phase == "seen" and seen.action is None
    db.close()


def test_last_is_highest_turn_latest_row(tmp_path: Path) -> None:
    db = RunDb(tmp_path / "u.sqlite", clock=lambda: 5.0)  # same time on every row: order of writing decides
    career = db.open_career()
    db.seen(career, 7, None, "career_turn")
    db.intend(career, 7, "train speed")
    db.done(career, 7, "train speed")
    db.seen(career, 8, None, "career_turn")
    db.intend(career, 8, "rest")
    db.seen(career, 6, None, "career_turn")  # an out-of-order row never wins over a higher turn
    last = db.last(career)
    assert last is not None and (last.turn, last.phase, last.action) == (8, "intended", "rest")
    assert db.last(db.open_career()) is None
    db.close()


def test_turns_are_per_career(tmp_path: Path) -> None:
    db = RunDb(tmp_path / "u.sqlite")
    a, b = db.open_career(), db.open_career()
    db.seen(a, 40, None, "career_turn")
    db.seen(b, 3, None, "career_turn")
    assert db.last(a).turn == 40 and db.last(b).turn == 3  # type: ignore[union-attr]
    db.close()


def test_current_career_ignores_ended(tmp_path: Path) -> None:
    db = RunDb(tmp_path / "u.sqlite", clock=Clock().now)
    assert db.current_career() is None
    a = db.open_career()
    b = db.open_career()
    assert db.current_career() == b
    db.end_career(b)
    assert db.current_career() == a
    db.end_career(a)
    assert db.current_career() is None
    with pytest.raises(KeyError):
        db.end_career("000000000000")
    db.close()


def test_turn_outside_1_to_78_is_refused(tmp_path: Path) -> None:
    db = RunDb(tmp_path / "u.sqlite")
    career = db.open_career()
    for bad in (0, 79):
        with pytest.raises(ValidationError):
            db.seen(career, bad, None, "career_turn")
    assert db.last(career) is None
    db.close()


def test_state_must_match_the_turn(tmp_path: Path) -> None:
    db = RunDb(tmp_path / "u.sqlite")
    career = db.open_career()
    with pytest.raises(ValueError, match="turn"):
        db.seen(career, 31, state(30), "career_turn")
    db.close()


def test_turn_rows_need_a_known_career(tmp_path: Path) -> None:
    db = RunDb(tmp_path / "u.sqlite")
    with pytest.raises(sqlite3.IntegrityError):
        db.seen("ffffffffffff", 3, None, "career_turn")
    db.close()


def test_events_round_trip_and_filter_since(tmp_path: Path) -> None:
    clk = Clock()
    db = RunDb(tmp_path / "u.sqlite", clock=clk.now)
    db.event("r1", "restart", {"reason": "frozen", "n": 1})
    db.event("r1", "recovery", {"rung": "back", "ok": True})
    db.event("r2", "restart", {"reason": "closed"})
    every = db.events()
    assert [(e.run_id, e.kind) for e in every] == [("r1", "restart"), ("r1", "recovery"), ("r2", "restart")]
    assert every[0] == EventRecord(run_id="r1", t=1001.0, kind="restart", data={"reason": "frozen", "n": 1})
    assert [e.data["reason"] for e in db.events("restart")] == ["frozen", "closed"]
    assert [e.kind for e in db.events(since_t=1002.0)] == ["recovery", "restart"]
    assert [e.run_id for e in db.events("restart", since_t=1002.0)] == ["r2"]
    db.close()


def test_events_within_a_window_use_the_dbs_own_clock(tmp_path: Path) -> None:
    clk = Clock(1_800_000_000.0)  # wall-clock seconds, as the default time.time stamps them
    db = RunDb(tmp_path / "u.sqlite", clock=clk.now)
    db.event("r1", "restart", {})
    clk.t += 4000
    db.event("r1", "restart", {})
    db.event("r1", "recovery", {})
    assert len(db.events("restart", within_s=3600)) == 1  # a caller on time.monotonic can't get the base wrong
    assert len(db.events(within_s=3600)) == 2 and len(db.events("restart")) == 2
    with pytest.raises(ValueError):
        db.events("restart", since_t=1.0, within_s=10)
    db.close()


def test_events_survive_reopen(tmp_path: Path) -> None:  # the restart budget outlives a bot restart
    path = tmp_path / "u.sqlite"
    db = RunDb(path)
    db.event("r1", "restart", {})
    db.close()
    db = RunDb(path)
    assert [e.kind for e in db.events("restart")] == ["restart"]
    db.close()


def test_second_connection_reads_while_open(tmp_path: Path) -> None:  # WAL: the app reads while the bot writes
    path = tmp_path / "u.sqlite"
    db = RunDb(path)
    career = db.open_career()
    db.seen(career, 5, None, "career_turn")
    other = sqlite3.connect(path)
    try:
        assert other.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        assert other.execute("SELECT turn, phase FROM turns").fetchall() == [(5, "seen")]
        db.intend(career, 5, "rest")
        assert other.execute("SELECT count(*) FROM turns").fetchone()[0] == 2
    finally:
        other.close()
        db.close()


def test_run_db_path_default() -> None:
    assert UmabotConfig().paths.run_db == Path("runs/umabot.sqlite")


# decisions, outcomes and memory (M4 Task 3)


def _decide(db: RunDb, c: str, turn: int | None, screen: str, chosen: str, rules: list[str] | None = None):  # type: ignore[no-untyped-def]
    return db.decision(
        c, turn, screen, "gate", {"energy": 70}, [{"key": chosen, "value": 1.5}], rules or [], chosen,
        config_hash="h", playbook_commit="p", shadow=False,
    )  # fmt: skip


def test_decision_seq_counts_per_turn(tmp_path: Path) -> None:
    db = RunDb(tmp_path / "r.sqlite")
    c = db.open_career()
    a = _decide(db, c, 9, "career_turn", "rest", ["GC-TRAIN-10"])
    b = _decide(db, c, 9, "training_preview", "train:speed")
    n1, n2 = _decide(db, c, None, "home", "x"), _decide(db, c, None, "home", "y")
    assert (a.seq, b.seq, n1.seq, n2.seq) == (1, 2, 1, 2)
    rows = db.decisions(c)
    assert rows[1].rules == [] and rows[0].rules == ["GC-TRAIN-10"]
    assert rows[0].candidates == [{"key": "rest", "value": 1.5}]
    assert rows[0].inputs == {"energy": 70} and rows[0].shadow is False


def test_outcome_joins_next_turn_state(tmp_path: Path) -> None:
    db = RunDb(tmp_path / "r.sqlite")
    c = db.open_career()
    _decide(db, c, 9, "career_turn", "rest")
    assert db._db.execute("SELECT next_state_json FROM outcomes").fetchone()[0] is None
    db.seen(c, 10, None, "career_turn")  # a seen row without a state does not count
    db.seen(c, 10, state(10), "career_turn")
    db.seen(c, 10, state(10).model_copy(update={"energy": 1}), "career_turn")  # only the first counts
    assert db._db.execute("SELECT next_state_json FROM outcomes").fetchone()[0] == state(10).model_dump_json()
    assert db._db.execute("SELECT COUNT(*) FROM outcomes").fetchone()[0] == 1


def test_decisions_survive_reopen(tmp_path: Path) -> None:
    db = RunDb(tmp_path / "r.sqlite")
    c = db.open_career()
    _decide(db, c, 3, "career_turn", "rest")
    db.close()
    assert [d.chosen for d in RunDb(tmp_path / "r.sqlite").decisions(c)] == ["rest"]


def test_old_db_file_gains_the_new_tables(tmp_path: Path) -> None:
    path = tmp_path / "old.sqlite"
    old = sqlite3.connect(path)
    old.executescript(
        "CREATE TABLE careers (career_id TEXT PRIMARY KEY, started REAL NOT NULL, ended REAL,"
        " note TEXT NOT NULL DEFAULT '');"
        "CREATE TABLE turns (career_id TEXT NOT NULL, turn INTEGER NOT NULL, phase TEXT NOT NULL, action TEXT,"
        " state_json TEXT, screen TEXT NOT NULL, t REAL NOT NULL);"
        "CREATE TABLE events (run_id TEXT NOT NULL, t REAL NOT NULL, kind TEXT NOT NULL, data_json TEXT NOT NULL);"
        "INSERT INTO careers VALUES ('old', 1.0, NULL, '');"
    )
    old.close()
    db = RunDb(path)
    assert db.current_career() == "old"
    _decide(db, "old", 1, "career_turn", "rest")
    db.save_memory("old", 1, "{}")
    assert len(db.decisions("old")) == 1 and db.load_memory("old") == "{}"


def test_memory_latest_wins(tmp_path: Path) -> None:
    db = RunDb(tmp_path / "r.sqlite")
    c = db.open_career()
    assert db.load_memory(c) is None
    db.save_memory(c, 1, '{"a": 1}')
    db.save_memory(c, None, '{"a": 2}')
    assert db.load_memory(c) == '{"a": 2}'


def test_closing_stale_careers_leaves_only_the_new_one_open(tmp_path: Path) -> None:
    """Live 2026-11-17: a start that paused before turn 1 left its row open (no memory); hours later `loop --resume`
    found it as "the career in progress" and refused. The game holds one career: a new one ends the others."""
    db = RunDb(tmp_path / "umabot.sqlite", clock=Clock().now)
    stale, done = db.open_career("run"), db.open_career("run")
    db.end_career(done)
    new = db.open_career("run")
    assert db.close_other_careers(new) == [stale]
    assert db.current_career() == new
    assert db.close_other_careers(new) == []
    db.close()


def test_a_shadow_career_left_open_is_never_resumed(tmp_path: Path) -> None:
    # live 2026-11-17: the app's Stop kills a shadow run, so its career row stays open; the app's Go Live runs
    # `umabot loop --resume`, which must resume the real career, not the shadow's
    db = RunDb(tmp_path / "u.sqlite", clock=Clock().now)
    real = db.open_career("run")
    db.open_career("shadow")
    assert db.current_career() == real
    db.end_career(real)
    assert db.current_career() is None
    db.close()


def test_a_dailies_row_left_open_is_never_resumed(tmp_path: Path) -> None:
    # M7 review S1: a dailies run killed mid-way leaves its row open; `run --resume` must find the career, not it
    db = RunDb(tmp_path / "u.sqlite", clock=Clock().now)
    real = db.open_career("run")
    db.open_career("dailies")
    assert db.current_career() == real
    db.end_career(real)
    assert db.current_career() is None
    db.close()


def test_play_time_counts_each_run_from_start_to_exit_within_the_day(tmp_path: Path) -> None:
    # safety.daily_cap_hours (audit 2026-11-18 §5): the loop needs the day's play time, whoever started the runs
    t = [0.0]
    db = RunDb(tmp_path / "r.sqlite", clock=lambda: t[0])

    def at(s: float, run: str, kind: str) -> None:
        t[0] = s
        db.event(run, kind, {})

    at(500.0, "a", "start")  # began before the day: counted from the day's start (1000)
    at(1600.0, "a", "exit")
    at(2000.0, "b", "start")
    at(2100.0, "b", "recovery")
    at(2900.0, "b", "pause")  # no exit (it died): its last event ends it
    at(3000.0, "c", "start")
    at(3500.0, "c", "exit")
    at(100.0, "old", "start")
    at(900.0, "old", "exit")  # ended before the day: not counted
    assert db.play_seconds_since(1000.0) == 600.0 + 900.0 + 500.0


def test_a_read_only_uri_keeps_mode_ro_whatever_the_folder_is_called(tmp_path):
    # M5 review minor: f"file:{path.as_posix()}?mode=ro" lets a '#' in the path cut the URI (and its ?mode=ro)
    import sqlite3

    from umabot.telemetry.rundb import read_only_uri

    folder = tmp_path / "runs #2 %20x"  # Windows allows "#" and "%" in a folder name (not "?")
    folder.mkdir()
    db = folder / "umabot.sqlite"
    with sqlite3.connect(db) as w:
        w.execute("CREATE TABLE t (x)")
    con = sqlite3.connect(read_only_uri(db), uri=True)
    assert con.execute("SELECT name FROM sqlite_master").fetchone() == ("t",)
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        con.execute("INSERT INTO t VALUES (1)")
    con.close()


# --- M7 dailies: the day record (plan Task 5) ---------------------------------------------------------------------


def test_dailies_done_after_mark(tmp_path: Path) -> None:
    db = RunDb(tmp_path / "r.sqlite")
    assert not db.dailies_done("2026-11-21")
    db.mark_dailies("2026-11-21", {"team_trials_runs": 5, "daily_races": 3})
    assert db.dailies_done("2026-11-21") and not db.dailies_done("2026-11-22")
    db.mark_dailies("2026-11-21", {"again": True})  # marking twice keeps one row, the latest summary
    db.close()
    again = RunDb(tmp_path / "r.sqlite")  # on disk, for the next run
    assert again.dailies_done("2026-11-21")
    again.close()


# --- the career's Support Formation deck (master prompt 2026-12 R-1: reports and calibration split by deck) ---------


def test_a_careers_deck_is_recorded_and_survives_reopen(tmp_path: Path) -> None:
    path = tmp_path / "umabot.sqlite"
    db = RunDb(path)
    a, b = db.open_career("run"), db.open_career("run")
    assert db.deck(a) is None  # nothing recorded yet: the deck kept as it was, unread
    db.set_deck(a, "Long-K")
    db.close()
    db = RunDb(path)
    assert (db.deck(a), db.deck(b)) == ("Long-K", None)
    db.close()


def test_a_deck_for_an_unknown_career_is_refused(tmp_path: Path) -> None:
    db = RunDb(tmp_path / "umabot.sqlite")
    with pytest.raises(KeyError, match="no career"):
        db.set_deck("nope", "Speed")
    db.close()


def test_a_run_db_from_before_the_deck_column_gains_it(tmp_path: Path) -> None:
    path = tmp_path / "umabot.sqlite"
    old = sqlite3.connect(path)
    old.execute("CREATE TABLE careers (career_id TEXT PRIMARY KEY, started REAL NOT NULL, ended REAL, "
                "note TEXT NOT NULL DEFAULT '')")  # fmt: skip  # the schema up to 2026-12
    old.execute("INSERT INTO careers VALUES ('aaaaaaaaaaaa', 1.0, 2.0, 'run')")
    old.commit()
    old.close()
    db = RunDb(path)
    assert db.deck("aaaaaaaaaaaa") is None
    c = db.open_career("run")
    db.set_deck(c, "Medium-T")
    assert db.deck(c) == "Medium-T"
    db.close()
