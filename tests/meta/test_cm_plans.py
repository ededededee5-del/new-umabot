"""Every Champions Meeting plan in config/cm (and the template a new cup starts from) is consistent with the repo's
data: the course id matches uma-skill-tools' course data, every skill name is in the catalog, every trainee is in the
roster, a slot's own unique is its trainee's, and a committed gains file fits its plan. A new cup's YAML is checked
here without writing a test of its own (docs/runbooks/new-cm.md)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from umabot.meta.cm.plan import CMPlan, PlanError, load_plan

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import cm_skill_check as cm  # noqa: E402

CM_DIR = ROOT / "config" / "cm"
PLANS = sorted(CM_DIR.glob("cm[0-9]*.yaml"))
TEMPLATE = CM_DIR / "TEMPLATE.yaml"
COURSES = json.loads((ROOT / "tools" / "sim" / "uma-skill-tools" / "data" / "course_data.json").read_text("utf-8"))
# master.mdb race_track ids (uma-skill-tools course_data raceTrackId)
TRACKS = {
    "Sapporo": 10001, "Hakodate": 10002, "Niigata": 10003, "Fukushima": 10004, "Nakayama": 10005,
    "Tokyo": 10006, "Chukyo": 10007, "Kyoto": 10008, "Hanshin": 10009, "Kokura": 10010, "Oi": 10101,
}  # fmt: skip
SURFACE = {"Turf": 1, "Dirt": 2}
TURN = {"right": 1, "left": 2}
DISTANCE_TYPE = {"Sprint": 1, "Mile": 2, "Medium": 3, "Long": 4}


@pytest.fixture(scope="module")
def names() -> dict[int, str]:
    return cm.skill_names(json.loads(cm.latest_catalog().read_text(encoding="utf-8")))


@pytest.fixture(scope="module")
def roster() -> dict[str, dict]:
    return {r["name"]: r for r in json.loads((ROOT / "data" / "roster.json").read_text(encoding="utf-8"))}


ALL = [*PLANS, TEMPLATE]
IDS = [p.name for p in ALL]


def test_there_is_a_plan_per_cup_and_a_template() -> None:
    assert {p.name for p in PLANS} >= {"cm22.yaml", "cm23.yaml", "cm24.yaml"}
    assert TEMPLATE.is_file()


@pytest.mark.parametrize("path", ALL, ids=IDS)
def test_plan_loads(path: Path) -> None:
    assert isinstance(load_plan(path), CMPlan)


@pytest.mark.parametrize("path", PLANS, ids=[p.name for p in PLANS])
def test_plan_number_matches_its_file_name(path: Path) -> None:
    assert path.stem == f"cm{load_plan(path).cm}"


@pytest.mark.parametrize("path", ALL, ids=IDS)
def test_course_id_matches_the_course_data(path: Path) -> None:
    c = load_plan(path).course
    d = COURSES[str(c.course_id)]
    assert d["raceTrackId"] == TRACKS[c.racetrack]
    assert d["distance"] == c.distance
    assert d["surface"] == SURFACE[c.surface]
    assert d["distanceType"] == DISTANCE_TYPE[c.distance_type]
    assert d["turn"] == TURN[c.direction]


@pytest.mark.parametrize("path", ALL, ids=IDS)
def test_every_skill_name_is_in_the_catalog(path: Path, names: dict[int, str]) -> None:
    for slot in load_plan(path).slots:
        for k in slot.skills:
            cm.find_skill(k.name, names, prefer_inherited=not k.unique)  # raises KeyError naming the skill


@pytest.mark.parametrize("path", ALL, ids=IDS)
def test_trainees_are_in_the_roster_and_own_uniques_are_theirs(path: Path, roster: dict[str, dict]) -> None:
    for slot in load_plan(path).slots:
        for t in slot.trainees:
            assert t in roster, t
        kit = {roster[t].get("unique_skill") for t in slot.trainees}
        for k in slot.skills:
            if k.unique:
                assert k.name in kit, f"{k.name} is no unique of {slot.trainees}"


@pytest.mark.parametrize("path", PLANS, ids=[p.name for p in PLANS])
def test_committed_gains_file_fits_its_plan(path: Path) -> None:
    gains = ROOT / "data" / "cm" / f"{path.stem}_gains.json"
    if not gains.is_file():
        pytest.skip(f"no {gains.name} yet")
    plan = load_plan(path)
    maps = json.loads(gains.read_text(encoding="utf-8"))["slots"]
    for slot, m in zip(plan.slots, maps, strict=True):
        assert set(m) <= {k.name for k in slot.skills}
    plan.with_gains(gains)


def test_cm23_plan() -> None:
    p = load_plan(CM_DIR / "cm23.yaml")
    assert p.cm == 23 and p.name == "Pisces Cup"
    c = p.course
    assert (c.course_id, c.racetrack, c.surface, c.distance, c.direction, c.ground) == (
        10504, "Nakayama", "Turf", 2000, "right", "good"
    )  # fmt: skip
    assert [s.role for s in p.slots] == ["ace", "debuffer", "debuffer"]
    assert p.slots[0].trainees[0] == "[Gilded Shrine to Glory] Kitasan Black"
    assert p.slots[0].style == "Front"
    assert p.sim is not None and p.sim.hp
    for s in p.slots:
        assert "stamina" in s.floors  # HP survival at 2000 m is checked on every slot


def test_cm24_plan() -> None:
    p = load_plan(CM_DIR / "cm24.yaml")
    assert p.cm == 24 and p.name == "Aries Cup"
    c = p.course
    assert (c.course_id, c.racetrack, c.surface, c.distance, c.distance_type, c.ground) == (
        10811, "Kyoto", "Turf", 3200, "Long", "good"
    )  # fmt: skip
    assert [(s.role, s.style) for s in p.slots] == [("ace", "Front"), ("runner", "Late"), ("debuffer", "Late")]
    assert p.slots[0].trainees[0] == "[Gilded Shrine to Glory] Kitasan Black"
    assert p.slots[2].trainees[0] == "[Poinsettia Ribbon] Nice Nature"
    assert p.sim is not None and p.sim.hp
    # 3200 m: the racing slots carry a stamina floor that needs a gold heal, and list one at priority 1
    for s in p.slots[:2]:
        assert s.floors["stamina"] >= 1000
        assert any(k.name == "Swinging Maestro" and k.priority == 1 for k in s.skills)


def test_a_floor_above_its_target_is_refused(tmp_path: Path) -> None:
    text = (CM_DIR / "cm23.yaml").read_text(encoding="utf-8")
    bad = text.replace("floors: {stamina: 570}", "floors: {stamina: 9999}", 1)
    assert bad != text
    p = tmp_path / "bad.yaml"
    p.write_text(bad, encoding="utf-8")
    with pytest.raises(PlanError, match="floor"):
        load_plan(p)


def test_sim_block_needs_all_five_stats(tmp_path: Path) -> None:
    text = (CM_DIR / "cm23.yaml").read_text(encoding="utf-8")
    bad = text.replace("guts: 800, ", "", 1)
    assert bad != text
    p = tmp_path / "bad.yaml"
    p.write_text(bad, encoding="utf-8")
    with pytest.raises(PlanError, match="stats"):
        load_plan(p)
