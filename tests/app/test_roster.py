import json
from pathlib import Path

from tests.app.test_history import Clock
from umabot.app.roster import roster
from umabot.core.state import FinalResult
from umabot.policy.memory import CareerMemory
from umabot.telemetry.rundb import RunDb

STATS = {"speed": 900, "stamina": 700, "power": 800, "guts": 400, "wit": 600}
MARU = "[Hot☆Summer Night] Maruzensky"
KITA = "[Gilded Shrine to Glory] Kitasan Black"


def files(tmp_path: Path) -> tuple[Path, Path]:
    owned = tmp_path / "owned.json"
    owned.write_text(json.dumps({"trainees": [
        {"card_id": 100402, "card": MARU, "distance": "Mile", "style": "Front", "surface": "Turf"},
        {"card_id": 106801, "card": KITA},
    ]}), encoding="utf-8")
    plans = tmp_path / "plans.json"
    plans.write_text(json.dumps({"trainees": [
        {"card": KITA, "distance": "Long", "style": "Front", "surface": "Turf"},
    ]}), encoding="utf-8")
    return owned, plans


def career(db: RunDb, trainee: str, rating: int | None, rank: str = "S", note: str = "run", end: bool = True) -> None:
    cid = db.open_career(note)
    final = FinalResult(rank=rank, rating=rating, stats=STATS, stat_score=1, residual=1) if rating else None
    db.save_memory(cid, 78, CareerMemory(career_id=cid, trainee=trainee, scenario="gc", final=final).model_dump_json())
    if end:
        db.end_career(cid)


def test_roster_lists_owned_trainees_with_plan_fields(tmp_path):
    owned, plans = files(tmp_path)
    rows = {r["card"]: r for r in roster(tmp_path / "none.sqlite", owned, plans)}
    assert rows[MARU]["distance"] == "Mile" and rows[MARU]["style"] == "Front"
    assert rows[KITA]["distance"] == "Long" and rows[KITA]["surface"] == "Turf"  # from the plan
    assert rows[MARU]["name"] == "Maruzensky" and rows[MARU]["outfit"] == "[Hot☆Summer Night]"
    assert rows[KITA]["careers"] == 0 and rows[KITA]["best_rank"] is None


def test_roster_counts_finished_non_shadow_careers_and_best_rank(tmp_path):
    owned, plans = files(tmp_path)
    path = tmp_path / "umabot.sqlite"
    db = RunDb(path, clock=Clock().now)
    career(db, MARU, 15830, "S")
    career(db, MARU, 17366, "S+")
    career(db, MARU, 20000, "SS", note="shadow")
    career(db, MARU, 21000, "SS", end=False)
    career(db, KITA, 16596, "S+")
    career(db, KITA, None)  # ended unfinished: counts as played, no result
    career(db, KITA, None)
    db.close()
    rows = roster(path, owned, plans)
    assert [r["card"] for r in rows] == [KITA, MARU]  # 3 careers before 2
    kita, maru = rows
    assert kita["careers"] == 3 and kita["best_rating"] == 16596 and kita["best_rank"] == "S+"
    assert maru["careers"] == 2 and maru["best_rating"] == 17366 and maru["best_rank"] == "S+"


def test_chara_id_is_card_id_floor_100(tmp_path):
    owned, plans = files(tmp_path)
    rows = {r["card"]: r for r in roster(tmp_path / "none.sqlite", owned, plans)}
    assert rows[MARU]["card_id"] == 100402 and rows[MARU]["chara_id"] == 1004


def test_api_roster_hides_names(tmp_path):
    from tests.app.test_history import api_for
    from umabot.app.settings_store import SettingsStore

    owned, plans = files(tmp_path)
    api = api_for(tmp_path, tmp_path / "none.sqlite")
    api._owned, api._plans = owned, plans
    assert {r["card"] for r in api.roster()} == {MARU, KITA}
    SettingsStore(tmp_path / "s.json").update({"hide_names": True})
    rows = api.roster()
    assert {r["name"] for r in rows} == {"Trainee hidden"} and {r["card"] for r in rows} == {"Trainee hidden"}
    assert {r["outfit"] for r in rows} == {""}
