from pathlib import Path

from tests.app.test_api import FakeBridge, FakeDialogs, FakeWindow
from umabot.app.api import AppApi
from umabot.app.history import history, rating_trend
from umabot.app.settings_store import SettingsStore
from umabot.core.state import FinalResult
from umabot.policy.memory import CareerMemory
from umabot.telemetry.rundb import RunDb

STATS = {"speed": 900, "stamina": 700, "power": 800, "guts": 400, "wit": 600}


class Clock:
    def __init__(self) -> None:
        self.t = 1_000_000.0

    def now(self) -> float:
        self.t += 600.0
        return self.t


def play(db: RunDb, trainee: str, rating: int | None, rank: str = "S", skills: int = 3, end: bool = True) -> str:
    cid = db.open_career("test")
    final = None
    if rating is not None:
        final = FinalResult(rank=rank, rating=rating, stats=STATS, stat_score=rating - 1000, residual=1000)
    mem = CareerMemory(
        career_id=cid,
        trainee=trainee,
        scenario="grand_concert",
        turn=78,
        skills_bought=tuple(f"s{i}" for i in range(skills)),
        final=final,
    )
    db.save_memory(cid, 78, mem.model_dump_json())
    if end:
        db.end_career(cid)
    return cid


def make_db(tmp_path: Path) -> Path:
    path = tmp_path / "runs" / "umabot.sqlite"
    db = RunDb(path, clock=Clock().now)
    play(db, "Maru", 14000, "A+")
    play(db, "Maru", 15000, "S")
    play(db, "Vodka", 16000, "S+", skills=7)
    play(db, "Vodka", None, end=True)  # ended without a read rank screen
    play(db, "Vodka", 17000, end=False)  # still running: not listed
    db.close()
    return path


def api_for(tmp_path: Path, db: Path, **kw) -> AppApi:
    return AppApi(
        SettingsStore(tmp_path / "s.json"),
        tmp_path / "p",
        FakeBridge(),
        settings_toml=tmp_path / "x.toml",
        changelog=tmp_path / "c.md",
        find_window=lambda: FakeWindow(None),
        screen_size=lambda: (1920, 1080),
        dialogs=FakeDialogs(),
        run_db=db,
        **kw,
    )


def test_history_newest_first_and_fields(tmp_path):
    rows = history(make_db(tmp_path))
    assert [r["rating"] for r in rows] == [None, 16000, 15000, 14000]
    top = rows[1]
    assert (top["trainee"], top["rank"], top["skills"], top["result"], top["minutes"]) == (
        "Vodka",
        "S+",
        7,
        "complete",
        10.0,  # opened, then the memory 10 min later (the row's end 10 min after that is not play time)
    )
    assert top["stats"] == STATS
    assert rows[0]["rank"] is None and rows[0]["result"] == "unfinished"  # unread stays None, never 0


def test_history_missing_or_empty_db(tmp_path):
    assert history(tmp_path / "none.sqlite") == []
    RunDb(tmp_path / "e.sqlite").close()
    assert history(tmp_path / "e.sqlite") == []
    (tmp_path / "junk.sqlite").write_text("not a database")
    assert history(tmp_path / "junk.sqlite") == []


def test_history_is_read_only(tmp_path):
    path = make_db(tmp_path)
    before = path.read_bytes()
    history(path)
    assert path.read_bytes() == before


def test_trend_points_mean_and_summary(tmp_path):
    t = rating_trend(history(make_db(tmp_path)))
    assert [p["rating"] for p in t["points"]] == [14000, 15000, 16000]  # oldest first, unrated skipped
    assert [p["mean"] for p in t["points"]] == [14000, 14500, 15000]
    by = {s["trainee"]: s for s in t["summary"]}
    assert by["Maru"] == {"trainee": "Maru", "careers": 2, "mean": 14500, "best": 15000, "s_rate": 0.5}
    assert by["Vodka"]["s_rate"] == 1.0
    assert t["bands"] == {"S": 14500, "S+": 15900}


def test_trend_filter_by_trainee(tmp_path):
    rows = history(make_db(tmp_path))
    t = rating_trend(rows, "Maru")
    assert [p["rating"] for p in t["points"]] == [14000, 15000]
    assert len(t["summary"]) == 2  # the summary lists everyone
    assert rating_trend(rows, "Nobody")["points"] == []
    assert rating_trend([])["summary"] == []


def test_api_methods_and_hidden_names(tmp_path):
    api = api_for(tmp_path, make_db(tmp_path))
    assert len(api.history()) == 4
    assert api.rating_trend("Vodka")["points"][0]["trainee"] == "Vodka"
    api.save_settings({"hide_names": True})
    assert {r["trainee"] for r in api.history()} == {"Trainee hidden"}
    assert {p["trainee"] for p in api.rating_trend()["points"]} == {"Trainee hidden"}


def test_api_without_a_db(tmp_path):
    api = api_for(tmp_path, tmp_path / "nope.sqlite")
    assert api.history() == []
    assert api.rating_trend()["points"] == []


def test_history_leaves_out_shadow_careers(tmp_path):
    path = tmp_path / "umabot.sqlite"
    db = RunDb(path, clock=Clock().now)
    play(db, "Maru", 15000)
    cid = db.open_career("shadow")
    mem = CareerMemory(career_id=cid, trainee="Shadow", scenario="grand_concert", turn=78)
    db.save_memory(cid, 78, mem.model_dump_json())
    db.end_career(cid)
    db.close()
    assert [r["trainee"] for r in history(path)] == ["Maru"]


def test_history_rows_carry_the_songs_learned(tmp_path):
    path = tmp_path / "umabot.sqlite"
    db = RunDb(path, clock=Clock().now)
    cid = db.open_career("run")
    db.save_memory(cid, 78, CareerMemory(career_id=cid, trainee="Maru", scenario="gc", songs_learned=17).model_dump_json())
    db.end_career(cid)
    db.close()
    assert history(path)[0]["songs"] == 17


def test_history_leaves_out_dev_tool_rows_and_careers_that_never_read_a_trainee(tmp_path):
    # owner 2026-11-18: blank "Trainee · unfinished" cards from `umabot tour`/`nav` and runs that died at the start
    path = tmp_path / "umabot.sqlite"
    db = RunDb(path, clock=Clock().now)
    play(db, "Maru", 15000)
    for note in ("tour", "nav"):
        cid = db.open_career(note)
        db.save_memory(cid, 1, CareerMemory(career_id=cid, trainee="Tool", scenario="gc").model_dump_json())
        db.end_career(cid)
    db.end_career(db.open_career("run"))  # no memory: no trainee was ever read
    db.close()
    assert [r["trainee"] for r in history(path)] == ["Maru"]


def test_minutes_stop_at_the_last_thing_the_bot_wrote(tmp_path):
    # a career row left open is ended by a later run, days afterwards (live DB: 2,000-5,000 "minutes")
    path = tmp_path / "umabot.sqlite"
    clock = Clock()
    db = RunDb(path, clock=clock.now)
    cid = play(db, "Maru", None, end=False)  # opened at t, memory at t + 10 min
    clock.t += 3 * 24 * 3600
    db.end_career(cid)
    db.close()
    assert history(path)[0]["minutes"] == 10.0
