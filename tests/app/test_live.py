import pytest
from pathlib import Path

from umabot.app.live import empty_snapshot, live_snapshot
from umabot.core.state import FinalResult, Mood, TurnState
from umabot.policy.memory import CareerMemory
from umabot.telemetry.rundb import RunDb

STATS = {"speed": 900, "stamina": 500, "power": 400, "guts": 330, "wit": 660}
CAPS = {"speed": 1600, "stamina": 1300, "power": 1300, "guts": 1500, "wit": 1300}
TRAINEE = "[Hot☆Summer Night] Maruzensky"


class Clock:
    def __init__(self, step: float = 30.0) -> None:
        self.t = 1_000_000.0
        self.step = step

    def now(self) -> float:
        self.t += self.step
        return self.t


def state(turn: int, energy: int = 64) -> TurnState:
    return TurnState(
        year="classic",
        turn=turn,
        date_text="Classic Year Late Jun",
        goal_text="Japanese Derby",
        goal_turns_left=2,
        energy=energy,
        mood=Mood.GOOD,
        stats=STATS,
        caps=CAPS,
        skill_pts=412,
        infirmary_active=False,
    )


def decide(db: RunDb, cid: str, turn: int, screen: str, chosen: str, inputs=None, candidates=None) -> None:
    db.decision(
        cid, turn, screen, "value", inputs or {}, candidates or [], [], chosen,
        config_hash="x", playbook_commit="y", shadow=False,
    )


def memory(db: RunDb, cid: str, **kw) -> None:
    mem = CareerMemory(career_id=cid, trainee=TRAINEE, scenario="grand_concert", **kw)
    db.save_memory(cid, kw.get("turn"), mem.model_dump_json())


def db_at(tmp_path: Path, step: float = 30.0) -> tuple[RunDb, Clock, Path]:
    clock = Clock(step)
    path = tmp_path / "umabot.sqlite"
    return RunDb(path, clock=clock.now), clock, path


def test_empty_db_is_idle(tmp_path):
    db, clock, path = db_at(tmp_path)
    db.close()
    snap = live_snapshot(path, now=clock.t)
    assert snap["mode"] == "idle"
    assert snap["career_id"] is None and snap["turn"] is None
    assert snap["activity"] == [] and snap["problems"] == []
    assert snap["stale"] is False


def test_open_run_career_with_turns_is_playing(tmp_path):
    db, clock, path = db_at(tmp_path)
    cid = db.open_career("run")
    db.seen(cid, 41, state(41), "career_turn")
    db.seen(cid, 42, state(42, energy=64), "career_turn")
    memory(db, cid, turn=42, songs_learned=9)
    scans = {
        "speed": [0, 5, {"speed": 24, "stamina": 0, "power": 11, "guts": 0, "wit": 0, "sp": 6}],
        "wit": [2, 3, {"speed": 3, "wit": 17, "sp": 7}],
    }
    cands = [{"key": "train:speed", "value": 120.0}, {"key": "train:wit", "value": 89.0}, {"key": "rest"}]
    decide(db, cid, 42, "training_preview", "train:speed", {"scans": scans}, cands)
    db.close()
    snap = live_snapshot(path, now=clock.t)
    assert snap["mode"] == "playing"
    assert snap["career_id"] == cid
    assert snap["turn"] == 42 and snap["energy"] == 64 and snap["mood"] == 4
    assert snap["stats"] == STATS and snap["caps"] == CAPS and snap["skill_pts"] == 412
    assert snap["songs"] == 9 and snap["trainee"] == TRAINEE
    last = snap["last_decision"]
    assert last["chosen"] == "train:speed" and last["turn"] == 42
    assert "+24 Spd" in last["why"] and "+11 Pow" in last["why"]
    assert "failure 0%" in last["why"] and "beat Wit by 31" in last["why"]
    assert snap["rating_estimate"]["value"] > 0 and snap["rating_estimate"]["rank"]


def test_shadow_career_without_turns_is_watching_from_memory(tmp_path):
    db, clock, path = db_at(tmp_path)
    cid = db.open_career("shadow")
    memory(db, cid, turn=12, last_state=state(12), songs_learned=1)
    db.close()
    snap = live_snapshot(path, now=clock.t)
    assert snap["mode"] == "watching"
    assert snap["turn"] == 12 and snap["stats"] == STATS and snap["songs"] == 1


def test_open_career_quiet_for_an_hour_is_idle(tmp_path):
    db, clock, path = db_at(tmp_path)
    cid = db.open_career("run")
    db.seen(cid, 42, state(42), "career_turn")
    db.close()
    assert live_snapshot(path, now=clock.t + 3600)["mode"] == "idle"


def test_activity_words_for_train_race_lessons_skills(tmp_path):
    db, clock, path = db_at(tmp_path)
    cid = db.open_career("run")
    db.seen(cid, 30, state(30), "career_turn")
    decide(db, cid, 30, "training_preview", "train:speed")
    decide(db, cid, 31, "race_list", "race", {"goal": "race:Satsuki Sho:3"})
    decide(db, cid, 32, "lessons", "lesson:Dance Step Advanced Class")
    decide(db, cid, 33, "skill_list", "skills:Focus,Straightaway Adept")
    decide(db, cid, 33, "career_turn", "scan")  # bookkeeping steps are not activity
    decide(db, cid, 33, "lessons", "lessons_done")
    db.close()
    titles = [a["title"] for a in live_snapshot(path, now=clock.t)["activity"]]
    assert titles == [
        "Bought Focus, Straightaway Adept",
        "Learned Dance Step Advanced Class",
        "Raced Satsuki Sho",
        "Trained Speed",
    ]


def test_pause_event_is_a_problem_and_an_activity_line(tmp_path):
    db, clock, path = db_at(tmp_path)
    cid = db.open_career("run")
    db.seen(cid, 30, state(30), "career_turn")
    db.event("run1", "pause", {"reason": "the Lessons screen could not be read", "frame": "C:/f.png"})
    db.close()
    snap = live_snapshot(path, now=clock.t)
    assert snap["problems"][0]["reason"] == "the Lessons screen could not be read"
    assert snap["problems"][0]["frame"] == "C:/f.png"
    assert snap["activity"][0]["title"] == "Paused: the Lessons screen could not be read"


def test_last_career_skips_shadow_and_unfinished(tmp_path):
    db, clock, path = db_at(tmp_path)
    done = db.open_career("run")
    final = FinalResult(rank="S", rating=15830, stats=STATS, stat_score=10176, residual=5654)
    memory(db, done, turn=78, final=final)
    db.end_career(done)
    unfinished = db.open_career("run")
    memory(db, unfinished, turn=40)
    db.end_career(unfinished)
    shadow = db.open_career("shadow")
    memory(db, shadow, turn=78, final=FinalResult(rank="SS", rating=20000, stats=STATS, stat_score=1, residual=1))
    db.end_career(shadow)
    db.close()
    last = live_snapshot(path, now=clock.t)["last_career"]
    assert last["rank"] == "S" and last["rating"] == 15830 and last["trainee"] == TRAINEE


def test_locked_db_returns_last_snapshot_marked_stale(tmp_path):
    last = {**empty_snapshot(), "mode": "playing", "turn": 42}
    snap = live_snapshot(tmp_path, last=last)  # a directory, not a DB
    assert snap["stale"] is True and snap["turn"] == 42 and snap["mode"] == "playing"


def test_minutes_left_from_turn_spacing(tmp_path):
    db, clock, path = db_at(tmp_path, step=60.0)
    cid = db.open_career("run")
    for t in (40, 41, 42):
        db.seen(cid, t, state(t), "career_turn")
    db.close()
    # 60 s per turn row, 36 turns left
    assert live_snapshot(path, now=clock.t)["minutes_left"] == 36


def test_api_live_keeps_the_last_snapshot_and_hides_names(tmp_path):
    from tests.app.test_history import api_for
    from umabot.app.settings_store import SettingsStore

    db, clock, path = db_at(tmp_path)
    cid = db.open_career("run")
    db.seen(cid, 42, state(42), "career_turn")
    memory(db, cid, turn=42)
    db.close()
    api = api_for(tmp_path, path)
    api._now = lambda: clock.t
    first = api.live()
    assert first["turn"] == 42 and first["trainee"] == TRAINEE
    api._run_db = tmp_path  # unreadable now: the last snapshot comes back, stale
    again = api.live()
    assert again["turn"] == 42 and again["stale"] is True
    SettingsStore(tmp_path / "s.json").update({"hide_names": True})
    api._run_db = path
    assert api.live()["trainee"] == "Trainee hidden"


def test_idle_problems_are_only_the_last_careers(tmp_path):
    db, clock, path = db_at(tmp_path)
    db.event("old", "pause", {"reason": "an old career's pause", "frame": None})
    cid = db.open_career("run")
    db.event("new", "pause", {"reason": "the last career's pause", "frame": None})
    db.end_career(cid)
    db.close()
    snap = live_snapshot(path, now=clock.t)
    assert snap["mode"] == "idle"
    assert [p["reason"] for p in snap["problems"]] == ["the last career's pause"]


def test_watching_activity_says_what_the_bot_would_do(tmp_path):
    db, clock, path = db_at(tmp_path)
    cid = db.open_career("shadow")
    memory(db, cid, turn=30, last_state=state(30))
    decide(db, cid, 30, "training_preview", "train:speed")
    decide(db, cid, 31, "race_list", "race", {"goal": "race:Satsuki Sho:3"})
    decide(db, cid, 32, "career_turn", "rest")
    decide(db, cid, 33, "skill_list", "skills:Focus")
    db.close()
    snap = live_snapshot(path, now=clock.t)
    assert snap["mode"] == "watching"
    assert [a["title"] for a in snap["activity"]] == [
        "Would buy Focus",
        "Would rest",
        "Would race Satsuki Sho",
        "Would train Speed",
    ]


def test_an_event_picked_blind_is_a_problem(tmp_path):
    # shortcuts audit "Should fix": an unread event takes choice 1 with no pause; it must at least show on Problems
    db, clock, path = db_at(tmp_path)
    cid = db.open_career("run")
    db.seen(cid, 30, state(30), "career_turn")
    db.decision(
        cid, 30, "event_choice", "default", {"title": "A Mysterious Letter", "why": "a choice was not understood"},
        [], ["M4-EVENT-DEFAULT"], "choice:1", config_hash="x", playbook_commit="y", shadow=False,
    )
    decide(db, cid, 30, "event_choice", "choice:2", inputs={"title": "Read fine"})  # a read pick: not a problem
    db.close()
    snap = live_snapshot(path, now=clock.t)
    reasons = [p["reason"] for p in snap["problems"]]
    assert reasons == ["Event picked without reading it (choice 1): A Mysterious Letter (a choice was not understood)"]


def test_the_snapshot_says_how_long_the_bot_played_today(tmp_path):
    # shortcuts audit: the daily play cap (safety.daily_cap_hours) is enforced by `umabot loop` but shown nowhere
    db, clock, path = db_at(tmp_path, step=1.0)
    db.event("r1", "start", {"career": "c"})
    clock.t += 3600.0
    db.event("r1", "exit", {"code": "OK"})
    db.close()
    snap = live_snapshot(path, now=clock.t)
    assert snap["play_hours_today"] == pytest.approx(1.0, abs=0.01)
