"""M6 Task 1: live careers (run DB turn states) against simulated ones, turn by turn."""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from tests.policy.states import turn_state
from umabot.sim.calibrate import Band, compare, fit_score, live_curve, sim_curve
from umabot.telemetry.rundb import RunDb


def test_live_curve_reads_the_latest_state_of_each_turn(tmp_path: Path) -> None:
    db = RunDb(tmp_path / "run.sqlite")
    career = db.open_career()
    db.seen(career, 12, turn_state(turn=12, energy=50), "career_turn")
    db.seen(career, 12, turn_state(turn=12, energy=40), "career_turn")  # a later read of the same turn wins
    db.seen(career, 13, None, "event_dialogue")  # no state: skipped
    db.close()
    curve = live_curve(tmp_path / "run.sqlite", career)
    assert set(curve) == {12} and curve[12]["energy"] == 40 and "speed" in curve[12] and "skill_pts" in curve[12]


def test_compare_gives_the_ratio_to_the_simulated_median_and_whether_live_is_inside() -> None:
    live = [{24: {"speed": 400}}, {24: {"speed": 500}, 48: {"speed": 700}}]
    sim = {24: {"speed": Band(300, 450, 600)}, 48: {"speed": Band(800, 900, 1000)}}
    rows = {(r.turn, r.key, r.career): r for r in compare(live, sim, checkpoints=(24, 48))}
    assert rows[(24, "speed", 0)].ratio == pytest.approx(400 / 450) and rows[(24, "speed", 0)].inside
    assert rows[(48, "speed", 1)].ratio == pytest.approx(700 / 900) and not rows[(48, "speed", 1)].inside
    assert (48, "speed", 0) not in rows  # a turn the live career has no state for is skipped, never interpolated


def test_the_fit_score_is_the_mean_absolute_log_ratio() -> None:
    live = [{24: {"speed": 400, "wit": 450}}]
    sim = {24: {"speed": Band(0, 400, 900), "wit": Band(0, 900, 1000)}}
    assert fit_score(compare(live, sim, checkpoints=(24,))) == pytest.approx((0 + abs(math.log(0.5))) / 2)


def test_sim_curve_gives_bands_per_turn_and_drops_ended_careers() -> None:
    curve, ended = sim_curve("Gilded Shrine", n=3, seed=1)
    assert ended <= 3
    assert {"speed", "skill_pts", "energy"} <= set(curve[24])
    b = curve[24]["speed"]
    assert b.p10 <= b.p50 <= b.p90 and b.p50 > 0


# --- M6 Task 3: the trainee's own skills are on the simulated skill list (live 2026-11-15: Early Lead and Long
# Straightaways, both in Kitasan's available_skill_set at rank 0, were the first live buys) -------------------------


def test_the_trainee_skill_set_is_on_the_skill_list_at_her_potential() -> None:
    from umabot.sim import career as C
    from umabot.sim.data import trainee

    tr = trainee("Gilded Shrine")
    assert (200532, 0) in tr.skills and (201272, 4) in tr.skills  # Early Lead (rank 0), Leader's Pride (rank 4)
    names = {n for n, _ in C.Career(tr, C.CareerConfig(), seed=1).skill_offers()}
    assert {"Early Lead", "Long Straightaways ○", "Focus"} <= names and "Leader's Pride" not in names
    names4 = {n for n, _ in C.Career(tr, C.CareerConfig(potential=4), seed=1).skill_offers()}
    assert "Leader's Pride" in names4 and "Blast Forward" not in names4  # rank 5 needs potential 5
