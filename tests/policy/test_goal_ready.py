"""Goal-ready training floors: Stamina, Speed and Power wanted before the placing goal races.

Ported from the owner's old UmaBot (C:/Users/edede/uma_ref/own/umabot @ 68f5fb9, tests/test_goal_ready_stats.py and
tests/test_rank_weights.py). The numbers are the 11-09 safety review's, at the Grand Concert tuning
(data/rank_weights_grand_concert.json there; config.yaml `scorer.goal_ready` here).
"""

from __future__ import annotations

import pytest

from tests.policy.states import turn_state
from umabot.core.state import STATS, FacilityRead, TurnState
from umabot.policy.memory import CareerMemory
from umabot.policy.planner.turn import TurnDecider
from umabot.policy.scenarios.grand_concert import GrandConcert
from umabot.policy.scenarios.grand_concert.config import GCConfig
from umabot.policy.trainees.goals import GoalRace, goal_races, goal_turn, load_race_distances, parse_goal
from umabot.policy.trainees.plan import find_plan, load_plans
from umabot.policy.value.goal_ready import (
    career_stamina_need,
    career_stat_need,
    floor_for,
    goal_ready_value,
    goal_stamina_floor,
    goal_stat_floor,
)
from umabot.policy.value.rating import RatingTables

# the goal-ready push on the rating model alone (with the old-bot terms: test_old_bot_terms.py)
GC = GrandConcert(cfg=GCConfig.load().with_old_bot(False))
W = GC.scorer.goal_ready
RATING = RatingTables.load()
MEM = CareerMemory(career_id="c1", trainee="t", scenario="grand_concert")
RACES = (
    GoalRace(turn=23, race="Asahi Hai Futurity Stakes", place=3, distance=1600),
    GoalRace(turn=31, race="Satsuki Sho", place=3, distance=2000),
    GoalRace(turn=34, race="Tokyo Yushun (Japanese Derby)", place=5, distance=2400),
)
STATS0 = {"speed": 300, "stamina": 300, "power": 300, "guts": 200, "wit": 300}


def floor_of(stat: str, turn: int, races: tuple[GoalRace, ...] = RACES) -> float | None:
    if stat == "stamina":
        return goal_stamina_floor(turn, races, W)
    return goal_stat_floor(stat, turn, races, W)


def weight_of(stat: str) -> float:
    return {"stamina": W.stamina_weight, "speed": W.speed_weight, "power": W.power_weight}[stat]


# ---------------------------------------------------------------- the old tables


def test_table_values() -> None:
    assert career_stat_need("wit", 23) is None and career_stat_need("stamina", 23) is None
    assert career_stat_need("power", 60) == 300  # flat past the last row
    assert career_stat_need("speed", 0) == 150  # flat before the first row
    assert career_stat_need("power", 17.5) == pytest.approx(162.5)
    assert career_stamina_need(2400, 34) == pytest.approx(380 * (0.8 + 0.4 * 34 / 72))
    assert career_stamina_need(None, 0) == pytest.approx(180 * 0.8)  # unknown distance: 2000 m


def test_gc_weights_are_the_old_tuning() -> None:  # stamina_weight: M6 tuning (old 1.3501), the rest the old tuning
    assert (W.stamina_weight, W.stamina_turns, W.stamina_margin) == (1.3501, 23, 1.0331)
    assert (W.speed_weight, W.power_weight, W.stat_turns, W.stat_margin, W.escalate) == (2.0, 2.0, 20, 1.05, 5.0)


@pytest.mark.parametrize(
    ("stat", "turn", "cur", "floor", "push"),
    [
        ("stamina", 33, 134, 379.78, 57.19),
        ("power", 33, 239, 291.77, 38.09),
        ("speed", 33, 342, 378.79, 29.71),
        ("stamina", 33, 205, 379.78, 44.57),
        ("power", 22, 145, 209.47, 50.78),  # from the Derby row: 285 x 1.05 x 0.7
        ("speed", 22, 240, 291.77, 37.74),  # from the Futurity row: 285 x 1.05 x 0.975
    ],
)
def test_safety_review_numbers(stat: str, turn: int, cur: int, floor: float, push: float) -> None:
    got = floor_of(stat, turn)
    assert got == pytest.approx(floor, abs=0.01)
    assert goal_ready_value(10, cur, got, weight_of(stat), W.escalate) == pytest.approx(push, abs=0.01)


@pytest.mark.parametrize(
    ("turn", "floor"), [(2, None), (3, 102.375), (4, 107.49), (22, 199.63), (23, 204.75), (24, None)]
)
def test_ramp_and_window(turn: int, floor: float | None) -> None:
    got = floor_of("power", turn, RACES[:1])  # only the Futurity: Power need 195 x 1.05
    assert got == (None if floor is None else pytest.approx(floor, abs=0.01))


def test_value_at_and_around_the_floor() -> None:
    f = 102.375
    assert goal_ready_value(10, 100, f, 2.0, 5.0) == pytest.approx(2.375 * 2 * (1 + 5 * 2.375 / f))  # floor - cur
    assert goal_ready_value(10, 102.375, f, 2.0, 5.0) == 0.0
    assert goal_ready_value(10, 103.375, f, 2.0, 5.0) == 0.0
    assert goal_ready_value(10, 50, f, 2.0, 0.0) == 20.0
    assert goal_ready_value(10, 50, None, 2.0, 5.0) == 0.0
    assert goal_ready_value(10, 50, f, 0.0, 5.0) == 0.0
    assert goal_ready_value(0, 50, f, 2.0, 5.0) == 0.0


def test_only_placing_races_count() -> None:
    races = (RACES[0]._replace(place=0), RACES[1]._replace(place=0))
    assert floor_of("power", 20, races) is None
    assert floor_of("stamina", 20, races) is None


def test_no_distance_counts_for_speed_and_power_only() -> None:
    races = (RACES[2]._replace(distance=None),)
    assert floor_of("stamina", 30, races) is None
    assert floor_of("power", 30, races) == pytest.approx(285 * 1.05 * (1 - 0.5 * 4 / 20))


def test_stamina_formula_matches_a_written_out_copy() -> None:
    for t in range(1, 40):
        h = W.stamina_turns
        want = None
        for g in RACES:
            ahead = g.turn - t
            if 0 <= ahead <= h and g.distance is not None:
                f = career_stamina_need(g.distance, g.turn) * W.stamina_margin * (1 - 0.5 * ahead / h)
                want = f if want is None else max(want, f)
        got = floor_of("stamina", t)
        assert got == (None if want is None else pytest.approx(want))


def test_a_big_stamina_shortfall_escalates() -> None:
    """Old live 11-08 career 2: Stamina 116 at turn 33, Wit picked 37 times; the flat push never won."""
    derby = (RACES[2],)
    f = floor_of("stamina", 26, derby)
    assert f is not None
    flat = goal_ready_value(12, 100, f, W.stamina_weight, 0.0)
    esc = goal_ready_value(12, 100, f, W.stamina_weight, W.escalate)
    assert esc > 2 * flat > 0


# ---------------------------------------------------------------- the trainee plan's goal races


@pytest.mark.parametrize(
    ("when", "turn"),
    [("Junior Early Jan", 1), ("Junior Late Jun", 12), ("Junior Early Dec", 23), ("Classic Early Apr", 31),
     ("Classic Late May", 34), ("Senior Late Dec", 72)],
)  # fmt: skip
def test_goal_turn(when: str, turn: int) -> None:
    assert goal_turn(when) == turn


def test_parse_goal() -> None:
    assert parse_goal("Classic Early Apr: Satsuki Sho (top 5)") == (31, "Satsuki Sho", 5)
    assert parse_goal("Senior Late Nov: Japan Cup (win)") == (70, "Japan Cup", 1)
    assert parse_goal("Junior Late Jun: Junior Make Debut (run)") == (12, "Junior Make Debut", 0)
    assert parse_goal("Classic Late Oct: Tenno Sho (Autumn) (top 2)") == (44, "Tenno Sho (Autumn)", 2)
    assert parse_goal("by Classic Late Mar: 5,000 fans") is None  # fan goals are not races
    assert parse_goal("by Senior Late Jun: top 3 in 3 G1 race(s)") is None


def test_plan_goal_races() -> None:
    plan = find_plan(load_plans(), "[Starry Nocturne] Admire Vega")
    races = goal_races(plan)
    assert races[0] == GoalRace(turn=12, race="Junior Make Debut", place=0, distance=2000)  # run only; longest Debut
    assert GoalRace(turn=24, race="Hopeful Stakes", place=5, distance=2000) in races
    assert GoalRace(turn=34, race="Tokyo Yushun (Japanese Derby)", place=5, distance=2400) in races
    assert GoalRace(turn=44, race="Kikuka Sho", place=0, distance=3000) in races


def test_every_placing_goal_race_has_a_distance() -> None:
    """data/races.json (tools/export_races.py) covers every placing goal race of every plan. The two 'race program'
    goals master.mdb names by number only are named by data/goal_corrections.json (20002 JBC Sprint, 20003 JBC
    Classic: GameTora's Haru Urara and Copano Rickey timelines)."""
    distances = load_race_distances()
    missing = {g.race for p in load_plans() for g in goal_races(p, distances) if g.place > 0 and g.distance is None}
    assert missing == set()


def test_an_ambiguous_distance_takes_the_longest() -> None:
    assert load_race_distances()["JBC Classic"] == 2100  # 1800, 2000 or 2100 m in master.mdb: Stamina for the most


# ---------------------------------------------------------------- the turn decider


def read(facility: str, **gains: int) -> FacilityRead:
    return FacilityRead.model_validate(
        {
            "facility": facility,
            "level": 1,
            "gains": {**dict.fromkeys(STATS, 0), "sp": 0, **gains},
            "failure": 0,
            "bonds": ("blue",),
            "bond_fill": (30,),
            "hints": 0,
            "performance_gain": {"vo": 12, "da": 8},
        }
    )


def decider() -> TurnDecider:
    plan = find_plan(load_plans(), "[Starry Nocturne] Admire Vega")
    return TurnDecider(GC, RATING, plan, GC.scorer, goals=RACES)


def test_term_is_the_rating_of_the_points_times_the_old_push() -> None:
    """Ruling: the old push counted stat points; here it counts the rating those points add (average over the
    gain), so a point short of the floor is worth `weight x (1 + escalate x share)` extra points of its kind."""
    s = turn_state(turn=22, stats={**STATS0, "power": 145})
    terms = decider().train_terms(s, read("power", power=10))
    base = RATING.sst(155) - RATING.sst(145)
    f = floor_for("power", 22, RACES, W, decider().plan.style)  # M7: Admire Vega runs End, a style_scale style
    assert f is not None
    assert terms["stat:power"] == base
    assert terms["goal:power"] == pytest.approx(base / 10 * goal_ready_value(10, 145, f, 2.0, 5.0))


def test_no_term_at_or_above_the_floor_or_for_other_stats() -> None:
    s = turn_state(turn=22, stats={**STATS0, "power": 400})
    terms = decider().train_terms(s, read("power", power=10, guts=5))
    assert "goal:power" not in terms and "goal:guts" not in terms


def test_no_term_without_goal_races() -> None:
    plan = find_plan(load_plans(), "[Starry Nocturne] Admire Vega")
    d = TurnDecider(GC, RATING, plan, GC.scorer, goals=())
    s = turn_state(turn=22, stats={**STATS0, "power": 145})
    assert "goal:power" not in d.train_terms(s, read("power", power=10))


def test_power_and_speed_beat_wit_before_the_futurity() -> None:
    """Old sim careers that failed the Futurity had Power 145 / Speed 245 at turn 22; the old code trained Wit."""
    s = turn_state(turn=20, stats={"speed": 240, "stamina": 160, "power": 140, "guts": 120, "wit": 300})
    d = decider()
    wit = sum(d.train_terms(s, read("wit", wit=12)).values())
    assert sum(d.train_terms(s, read("power", power=12)).values()) > wit
    assert sum(d.train_terms(s, read("speed", speed=12)).values()) > wit


def test_stamina_is_trained_before_the_derby() -> None:
    """Old live 11-07: Stamina 134 into the 2400 m Derby (top 5 needed), lost four times, career over."""
    s = turn_state(turn=30, stats={"speed": 477, "stamina": 134, "power": 248, "guts": 216, "wit": 492})
    reads = {"stamina": read("stamina", stamina=20), "wit": read("wit", wit=30)}
    d = decider().decide(s, GC.scenario_state(s), MEM, reads)
    assert d.chosen.key == "train:stamina"
    off = TurnDecider(GC, RATING, decider().plan, GC.scorer, goals=())
    assert off.decide(s, GC.scenario_state(s), MEM, reads).chosen.key == "train:wit"


# ---------------------------------------------------------------- M7: running style (weak trainees)


def gc_with(**goal_ready: object) -> GrandConcert:
    cfg = GCConfig.load().with_old_bot(False)
    gr = cfg.scorer.goal_ready.model_copy(update=goal_ready)
    return GrandConcert(cfg=cfg.model_copy(update={"scorer": cfg.scorer.model_copy(update={"goal_ready": gr})}))


def test_a_style_scale_raises_that_styles_floor_only() -> None:
    w = gc_with(style_scale={"power": {"late": 1.5}}).scorer.goal_ready
    front = floor_for("power", 22, RACES, w, "Front")
    assert front is not None and front == floor_for("power", 22, RACES, w)  # no style, no scale
    assert floor_for("power", 22, RACES, w, "Late") == pytest.approx(1.5 * front)
    assert floor_for("stamina", 22, RACES, w, "Late") == floor_for("stamina", 22, RACES, w, "Front")


def power_only(power: int) -> tuple[TurnState, dict[str, FacilityRead]]:
    s = turn_state(turn=22, stats={**STATS0, "power": power, "wit": 200})
    single = read("power", power=14).model_copy(update={"performance_gain": {"vo": 12}})  # not a rainbow
    return s, {"power": single, "wit": read("wit", wit=6)}


def test_power_short_of_its_floor_lifts_the_rainbow_rule_for_the_listed_styles() -> None:
    """M7: GC-TRAIN-09 ('Power only as a rainbow') kept every simulated Pace/Late/End career off Power training; they
    lost the Derby and Kikuka Sho at Power ~200-280. Admire Vega's plan runs End."""
    plan = find_plan(load_plans(), "[Starry Nocturne] Admire Vega")
    for styles, lifted in (((), False), (("end",), True), (("late",), False)):
        gc = gc_with(power_beats_rainbow_rule=styles)
        d = TurnDecider(gc, RATING, plan, gc.scorer, goals=RACES)
        s, reads = power_only(140)
        out = d.decide(s, gc.scenario_state(s), MEM, reads)
        assert any(c.key == "train:power" for c in out.candidates) is lifted
        assert any(r.rule == "GC-TRAIN-09" for r in out.removed) is not lifted
    gc = gc_with(power_beats_rainbow_rule=("end",))
    s, reads = power_only(600)  # above its floor: the rank rule stands
    out = TurnDecider(gc, RATING, plan, gc.scorer, goals=RACES).decide(s, gc.scenario_state(s), MEM, reads)
    assert any(r.rule == "GC-TRAIN-09" for r in out.removed)
