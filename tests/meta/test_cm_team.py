"""M9 offline: the CM plan, veterans from a run DB copy, and the team picker (umabot/meta/cm)."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from umabot.meta.cm.plan import CMPlan, PlanError, load_plan
from umabot.meta.cm.team import Roster, pick_team, render_report, score
from umabot.meta.cm.veterans import Veteran, copy_db, load_veterans
from umabot.telemetry.rundb import RunDb

ROOT = Path(__file__).resolve().parents[2]
PLAN = ROOT / "config" / "cm" / "cm22.yaml"
PASA = "[El☆Número 1] El Condor Pasa"
GRASS = "[Stone-Piercing Blue] Grass Wonder"
TACHYON = "[Tach-nology] Agnes Tachyon"
NATURE = "[Poinsettia Ribbon] Nice Nature"
URARA = "[Bestest Prize ♪] Haru Urara"


def vet(trainee: str, cid: str = "c1", rank: str = "S", skills: tuple[str, ...] = (), **stats: int) -> Veteran:
    base = {"speed": 1600, "stamina": 700, "power": 1200, "guts": 600, "wit": 1200}
    base.update(stats)
    return Veteran(career_id=cid, trainee=trainee, rank=rank, rating=15000, stats=base, skills=skills, ended=1.0)


@pytest.fixture(scope="module")
def plan() -> CMPlan:
    return load_plan(PLAN)


@pytest.fixture(scope="module")
def roster() -> Roster:
    return Roster.load(ROOT / "data" / "roster.json")


# --- plan ---------------------------------------------------------------------------------------------------------


def test_cm22_plan_loads(plan: CMPlan) -> None:
    assert plan.cm == 22
    assert (plan.course.course_id, plan.course.surface, plan.course.distance) == (10611, "Dirt", 1600)
    assert [s.role for s in plan.slots] == ["ace", "debuffer", "debuffer"]
    assert plan.slots[0].trainees == (PASA,)
    assert plan.slots[2].trainees == (TACHYON, NATURE)


def test_plan_rejects_a_surface_table_without_every_grade(tmp_path: Path) -> None:
    text = PLAN.read_text(encoding="utf-8").replace("G: -59.97", "")
    p = tmp_path / "bad.yaml"
    p.write_text(text, encoding="utf-8")
    with pytest.raises(PlanError, match="surface_lengths"):
        load_plan(p)


def test_plan_rejects_a_trainee_in_two_slots(tmp_path: Path) -> None:
    text = PLAN.read_text(encoding="utf-8").replace(f'["{TACHYON}", "{NATURE}"]', f'["{GRASS}"]')
    p = tmp_path / "bad.yaml"
    p.write_text(text, encoding="utf-8")
    with pytest.raises(PlanError, match="two slots"):
        load_plan(p)


def test_gains_file_overrides_plan_numbers(plan: CMPlan, tmp_path: Path) -> None:
    g = tmp_path / "gains.json"
    g.write_text(json.dumps({"slots": [{"Head-On": 9.0}, {}, {}]}), encoding="utf-8")
    p2 = plan.with_gains(g)
    head_on = next(k for k in p2.slots[0].skills if k.name == "Head-On")
    assert head_on.gain == 9.0
    assert next(k for k in plan.slots[0].skills if k.name == "Head-On").gain == 2.20  # the original is untouched


# --- veterans from the run DB ---------------------------------------------------------------------------------------


def _memory(cid: str, trainee: str, finished: bool, rank: str = "S") -> str:
    final = {
        "rank": rank,
        "rating": 14000,
        "stats": {"speed": 1200, "stamina": 600, "power": 500, "guts": 400, "wit": 900},
    }
    return json.dumps(
        {
            "version": 1,
            "career_id": cid,
            "trainee": trainee,
            "finished": finished,
            "final": final if finished else None,
            "skills_bought": ["Head-On"] if finished else [],
        }
    )


def test_veterans_are_finished_careers_latest_memory_row(tmp_path: Path) -> None:
    db = RunDb(tmp_path / "umabot.sqlite")
    a = db.open_career("run")
    b = db.open_career("run")
    db.save_memory(a, 10, _memory(a, PASA, finished=False))
    db.save_memory(a, None, _memory(a, PASA, finished=True))
    db.save_memory(b, 5, _memory(b, GRASS, finished=False))  # still running: not a veteran
    db.end_career(a)
    db.close()
    vets = load_veterans(tmp_path / "umabot.sqlite")
    assert [(v.career_id, v.trainee, v.rank, v.skills) for v in vets] == [(a, PASA, "S", ("Head-On",))]
    assert vets[0].stats["wit"] == 900


def test_copy_db_takes_the_wal_and_leaves_the_original_alone(tmp_path: Path) -> None:
    src = tmp_path / "live"
    src.mkdir()
    db = RunDb(src / "umabot.sqlite")  # WAL mode: recent rows live in -wal until a checkpoint
    cid = db.open_career("run")
    db.save_memory(cid, None, _memory(cid, PASA, finished=True))
    before = {p.name: p.stat().st_mtime_ns for p in src.iterdir()}
    with copy_db(src / "umabot.sqlite") as copy:
        assert copy.parent != src
        assert [v.career_id for v in load_veterans(copy, copy=False)] == [cid]
    assert {p.name: p.stat().st_mtime_ns for p in src.iterdir()} == before
    db.close()


def test_load_veterans_opens_read_only(tmp_path: Path) -> None:
    p = tmp_path / "x.sqlite"
    RunDb(p).close()
    # A write through the picker's connection must fail: it only ever reads.
    from umabot.meta.cm.veterans import _connect_ro

    con = _connect_ro(p)
    with pytest.raises(sqlite3.OperationalError):
        con.execute("DELETE FROM careers")
    con.close()


# --- scoring --------------------------------------------------------------------------------------------------------


def test_ace_score_counts_own_unique_groups_once_and_surface(plan: CMPlan, roster: Roster) -> None:
    ace = plan.slots[0]
    s = score(vet(PASA, skills=("Neck and Neck", "Head-On", "Forward, March!")), ace, plan, roster)
    # Victoria (own unique, 5.33) + Neck and Neck (best of its group, 3.91) + Forward, March! (1.99) + Dirt B (-1.81)
    assert s.skill_lengths == pytest.approx(5.33 + 3.91 + 1.99)
    assert s.surface == "B" and s.surface_lengths == pytest.approx(-1.81)
    assert s.shortfall_lengths == 0
    assert s.total == pytest.approx(5.33 + 3.91 + 1.99 - 1.81)


def test_shortfall_costs_lengths_and_floor_is_flagged(plan: CMPlan, roster: Roster) -> None:
    ace = plan.slots[0]
    s = score(vet(PASA, speed=1400, stamina=550), ace, plan, roster)
    # (200 speed + 100 stamina) under target at 0.5 L per 100
    assert s.shortfall_lengths == pytest.approx(1.5)
    assert any("stamina 550 < floor 600" in w for w in s.warnings)


def test_debuffer_ignores_surface(plan: CMPlan, roster: Roster) -> None:
    s = score(vet(GRASS, skills=("Watchful Eye", "Hesitant Front Runners")), plan.slots[1], plan, roster)
    assert s.surface_lengths == 0
    assert s.total == pytest.approx(0.26 + 0.30)


def test_missing_priority_one_skills_are_listed(plan: CMPlan, roster: Roster) -> None:
    s = score(vet(PASA), plan.slots[0], plan, roster)
    assert "Budding Blossom" in s.missing and "Louder! Tracen Cheer!" in s.missing
    assert "Victoria por plancha ☆" not in s.missing  # her own unique


# --- the team -------------------------------------------------------------------------------------------------------


def test_picks_best_veteran_per_slot_and_alternate_by_score(plan: CMPlan, roster: Roster) -> None:
    vets = [
        vet(PASA, "p1", skills=("Head-On",)),
        vet(PASA, "p2", skills=("Neck and Neck", "Budding Blossom")),
        vet(GRASS, "g1", skills=("Keen Eye",)),
        vet(TACHYON, "t1"),
        vet(NATURE, "n1", skills=("Hesitant Late Surgers",)),
        vet(URARA, "u1", skills=("Keen Eye",)),  # in no slot
    ]
    team = pick_team(vets, plan, roster)
    assert [m.veteran.career_id if m.veteran else None for m in team.members] == ["p2", "g1", "n1"]


def test_empty_slot_says_what_to_play(plan: CMPlan, roster: Roster) -> None:
    team = pick_team([vet(PASA, "p1")], plan, roster)
    assert team.members[1].veteran is None
    report = render_report(team, plan)
    assert "no finished career" in report and GRASS in report


def test_rank_limit_drops_higher_ranked_veterans(plan: CMPlan, roster: Roster) -> None:
    limited = plan.model_copy(update={"open_rank_max": "A+"})
    team = pick_team([vet(PASA, "p1", rank="S"), vet(PASA, "p2", rank="A+")], limited, roster)
    assert team.members[0].veteran is not None and team.members[0].veteran.career_id == "p2"


def test_one_character_per_team(plan: CMPlan, roster: Roster) -> None:
    # Two slots may list outfits of one character; the team never fields her twice.
    other_grass = "[Saintly Jade Cleric] Grass Wonder"
    slots = list(plan.slots)
    slots[2] = slots[2].model_copy(update={"trainees": (other_grass,)})
    p = plan.model_copy(update={"slots": tuple(slots)})
    team = pick_team([vet(GRASS, "g1", skills=("Keen Eye",)), vet(other_grass, "g2")], p, roster)
    chosen = [m.veteran.career_id for m in team.members if m.veteran]
    assert chosen == ["g1"]


def test_report_names_team_scores_and_gaps(plan: CMPlan, roster: Roster) -> None:
    team = pick_team([vet(PASA, "p1"), vet(GRASS, "g1"), vet(TACHYON, "t1")], plan, roster)
    report = render_report(team, plan)
    assert "Aquarius Cup" in report and "p1" in report and "Budding Blossom" in report


# --- CLI ------------------------------------------------------------------------------------------------------------


def test_cm_team_command_prints_the_report(tmp_path: Path) -> None:
    from typer.testing import CliRunner

    from umabot.cli.main import app

    db = RunDb(tmp_path / "umabot.sqlite")
    cid = db.open_career("run")
    db.save_memory(cid, None, _memory(cid, PASA, finished=True))
    db.close()
    r = CliRunner().invoke(app, ["cm-team", "--db", str(tmp_path / "umabot.sqlite")])
    assert r.exit_code == 0, r.output
    assert cid in r.output and "no finished career" in r.output


def test_cm_team_command_without_a_db_fails_cleanly(tmp_path: Path) -> None:
    from typer.testing import CliRunner

    from umabot.cli.main import app

    r = CliRunner().invoke(app, ["cm-team", "--db", str(tmp_path / "none.sqlite")])
    assert r.exit_code == 1 and "no run DB" in r.output


# --- CM23 C3: the career's recorded aptitudes (pink sparks included) -------------------------------------------------


def test_recorded_aptitudes_load_from_memory(tmp_path: Path) -> None:
    db = RunDb(tmp_path / "umabot.sqlite")
    cid = db.open_career("run")
    mem = json.loads(_memory(cid, PASA, finished=True))
    db.save_memory(cid, None, json.dumps({**mem, "aptitudes": {"Dirt": "A", "Mile": "A"}, "legacy_ids": [41, 57]}))
    old = db.open_career("run")
    db.save_memory(old, None, _memory(old, PASA, finished=True))  # recorded before C3: no aptitudes
    db.close()
    by_id = {v.career_id: v for v in load_veterans(tmp_path / "umabot.sqlite")}
    assert by_id[cid].aptitudes == {"Dirt": "A", "Mile": "A"} and by_id[cid].legacy_ids == (41, 57)
    assert by_id[old].aptitudes is None and by_id[old].legacy_ids is None


def test_a_recorded_pink_spark_lifts_the_surface_score(plan: CMPlan, roster: Roster) -> None:
    ace = plan.slots[0]
    base = score(vet(PASA), ace, plan, roster)  # Dirt B from the roster
    v = vet(PASA).model_copy(update={"aptitudes": {"Dirt": "A", "Mile": "A", "Pace": "A"}})
    sparked = score(v, ace, plan, roster)
    assert base.surface == "B" and any("base; this career's legacy was not recorded" in w for w in base.warnings)
    assert sparked.surface == "A" and sparked.surface_lengths == 0
    assert sparked.total == pytest.approx(base.total + 1.81)
    assert not any("Dirt" in w for w in sparked.warnings)


def test_a_weak_distance_or_style_aptitude_is_flagged(plan: CMPlan, roster: Roster) -> None:
    v = vet(PASA).model_copy(update={"aptitudes": {"Dirt": "A", "Mile": "B", "Pace": "C"}})
    s = score(v, plan.slots[0], plan, roster)
    assert "Mile B (recorded)" in s.warnings and "Pace C (recorded)" in s.warnings


def test_report_names_the_recorded_legacies(plan: CMPlan, roster: Roster) -> None:
    from umabot.legacy.store import Legacy

    v = vet(PASA).model_copy(update={"legacy_ids": (41, 57)})
    leg = Legacy("own:41", True, 100701, 500, {"dirt": 3})
    names = Roster(roster.cards, {100701: "[Card] Somebody"})
    text = render_report(pick_team([v], plan, names), plan, {41: leg}, names)
    assert "legacy: [Card] Somebody #41 (dirt 3*) + #57 (not in the legacy store" in text
