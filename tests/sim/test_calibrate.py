"""M6 Task 1: live careers (run DB turn states) against simulated ones, turn by turn."""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from tests.policy.states import turn_state
from umabot.sim.calibrate import Band, compare, fit_score, live_curve, sim_curve
from umabot.sim.mechanics import STATS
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


def test_the_career_start_inheritance_adds_its_stats_before_turn_1() -> None:
    # live 2026-11-15 (Kitasan, the owner's legacies): "Their legacies live on! ... Speed +26, Stamina +26, Guts +5,
    # Wit +12" before the first turn
    from umabot.sim import career as C
    from umabot.sim.data import trainee

    tr = trainee("Gilded Shrine")
    plain = C.Career(tr, C.CareerConfig(inherit_start={}), seed=1).display_stats()
    start = C.Career(tr, C.CareerConfig(), seed=1).display_stats()
    assert {s: start[s] - plain[s] for s in plain} == {"speed": 26, "stamina": 26, "power": 0, "guts": 5, "wit": 12}


def test_the_race_scale_is_calibrated_to_the_live_grand_concert_careers() -> None:
    # M6: 1.8 lost a goal race in 19 % of simulated careers with the live deck; live careers lost none (3 of 3,
    # 14 races each); 2.2 -> 96 % complete, 2.6 -> 100 %: 2.4
    from umabot.sim import mechanics as M

    assert M.RACE_SCORE_SCALE == 2.4


def test_legacy_sparks_and_support_events_add_skill_hints() -> None:
    # M6: live careers bought 17-21 skills from a list fed by the legacies' sparks and the cards' events; the
    # simulator (training hints only) bought ~8 and kept ~1,600 points
    from umabot.sim import career as C
    from umabot.sim.data import trainee

    tr = trainee("Gilded Shrine")
    none = C.Career(tr, C.CareerConfig(legacy_sparks=(), event_hints=0.0), seed=1)
    sparks = C.Career(tr, C.CareerConfig(legacy_sparks=("A Kiss for Courage",), legacy_hint_prob=1.0), seed=1)
    assert "A Kiss for Courage" not in {n for n, _ in none.skill_offers()}
    assert "A Kiss for Courage" in {n for n, _ in sparks.skill_offers()}  # the start inheritance hints it


def test_the_fan_scale_and_the_entry_criteria_line() -> None:
    # live 2026-11-16 turn 47: 24,810 fans after 4 races; the simulator had 41,905 with the same races (x0.59)
    from umabot.perception.readers.goal import fans_to_go
    from umabot.sim import career as C
    from umabot.sim.adapter import PolicyPlayer
    from umabot.sim.data import trainee

    assert C.CareerConfig().fan_scale == 0.6
    tr = trainee("Gilded Shrine")
    car = C.Career(tr, C.CareerConfig(), seed=1)
    car.begin_turn()
    p = PolicyPlayer()
    g = car.next_goal()
    assert g is not None and g.race is not None
    car.fans = 0
    state = p.turn_state(car)
    expect = g.race.fans_needed  # nothing yet: the whole requirement to go (or met when it needs none)
    assert fans_to_go(state.goal_criteria) == expect
    car.fans = expect + 1
    assert fans_to_go(p.turn_state(car).goal_criteria) == 0


def test_a_support_event_raises_the_stats_of_that_cards_own_events() -> None:
    # The Power gap (sim ~35 % above live, M6): UmaAi's generic support event raised a uniformly random stat, a fifth
    # of every event on Power. The game's card events raise the card's own stats (data/events.json, GameTora): the
    # live deck's events are ~4 % Power. Live 2026-11-16 turn 38 (Classic Late Jul, Kitasan, live deck): Power 194,
    # Guts 322; the simulator's median before this fix: Power 274, Guts 240.
    from umabot.sim import career as C
    from umabot.sim.data import card_event_stats, support_card, trainee
    from umabot.sim.deck import Card

    riko = support_card("[Planned Perfection] Riko Kashimoto", 1)
    hello = support_card("[From the Ground Up] Light Hello", 4)
    daiwa = support_card("[Nothing Hard Work Can't Solve!] Daiwa Scarlet", 2)
    assert riko.event_stats == card_event_stats(riko.name, riko.char_name)
    # mostly Stamina and Guts, and nowhere near a fifth on Power. 0.85, not 0.9: the uma.guide cross-check (2303961,
    # two minutes after this test) gave her events their branch outcomes, and the share came out at 0.899
    assert riko.event_stats["stamina"] + riko.event_stats["guts"] > 0.85 * sum(riko.event_stats.values())
    assert riko.event_stats["power"] < 0.05 * sum(riko.event_stats.values())
    assert hello.event_stats["speed"] + hello.event_stats["guts"] > 0.9 * sum(hello.event_stats.values())
    assert set(daiwa.event_stats) == {"wit"}  # her card and shared events raise Wit only

    tr = trainee("Gilded Shrine")
    car = C.Career(tr, C.CareerConfig(deck=[daiwa]), seed=1)
    before = car.display_stats()
    for _ in range(30):
        car._support_event()
    after = car.display_stats()
    assert after["wit"] > before["wit"] and all(after[s] == before[s] for s in STATS if s != "wit")

    blank = Card(id=0, name="no events", char_name="nobody", type="speed")  # no event data: a random stat (UmaAi)
    car = C.Career(tr, C.CareerConfig(deck=[blank]), seed=1)
    before = car.display_stats()
    for _ in range(60):
        car._support_event()
    assert sum(car.display_stats()[s] > before[s] for s in STATS) >= 4
