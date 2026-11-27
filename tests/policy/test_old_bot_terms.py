"""The old UmaBot's Grand Concert training terms (value/old_bot.py, config.yaml `scorer.old_bot`), on by default."""

from __future__ import annotations

import pytest

from tests.policy.states import turn_state
from umabot.core.state import STATS, Bond, FacilityRead, TurnState
from umabot.policy.memory import CareerMemory
from umabot.policy.planner.turn import TurnDecider
from umabot.policy.scenarios.grand_concert import GrandConcert
from umabot.policy.scenarios.grand_concert.config import GCConfig
from umabot.policy.trainees.goals import GoalRace
from umabot.policy.trainees.plan import find_plan, load_plans
from umabot.policy.types import Candidate
from umabot.policy.value.goal_ready import floor_for, goal_ready_value, weight_for
from umabot.policy.value.old_bot import energy_urgency, phase_factor, rest_points
from umabot.policy.value.rating import RatingTables

RATING = RatingTables.load()
GC = GrandConcert()
OB = GC.scorer.old_bot
P2R = OB.points_to_rating
PLAN = find_plan(load_plans(), "[Hot☆Summer Night] Maruzensky")  # targets speed 1600, wit 1000
MEM = CareerMemory(career_id="c1", trainee="t", scenario="grand_concert")
FACILITIES = ("speed", "stamina", "power", "guts", "wit")


def decider(gc: GrandConcert = GC) -> TurnDecider:
    return TurnDecider(gc, RATING, PLAN, gc.scorer, goals=())  # no goal races: no goal-ready push in these numbers


def state(turn: int = 30, energy: int = 70, **stats: int) -> TurnState:
    return turn_state(turn=turn, energy=energy, stats={**dict.fromkeys(STATS, 300), **stats})


def read(
    facility: str,
    failure: int = 0,
    level: int = 1,
    bonds: tuple[Bond, ...] = (),
    fill: tuple[int, ...] = (),
    hints: int = 0,
    perf: dict[str, int] | None = None,
    **gains: int,
) -> FacilityRead:
    return FacilityRead.model_validate(
        {
            "facility": facility,
            "level": level,
            "gains": {**dict.fromkeys(STATS, 0), "sp": 0, **gains},
            "failure": failure,
            "bonds": bonds,
            "bond_fill": fill,
            "hints": hints,
            "performance_gain": perf if perf is not None else {"vo": 10},
        }
    )


def test_the_grand_concert_tuning_is_loaded() -> None:
    assert OB.enabled and OB.failure_cutoff == 7 and OB.bond_cap == 82 and OB.stat_weight["guts"] == 0.1513


def test_early_stat_value_is_the_old_target_value() -> None:
    terms = decider().train_terms(state(turn=10), read("speed", speed=20))
    assert terms["stat:speed"] == pytest.approx(20 * OB.need_weight * OB.stat_weight["speed"] * P2R)


def test_late_stat_value_is_the_rating_gain() -> None:
    terms = decider().train_terms(state(turn=72), read("speed", speed=20))
    assert terms["stat:speed"] == RATING.sst(320) - RATING.sst(300)


def test_stat_value_blends_between_turns_48_and_72() -> None:
    terms = decider().train_terms(state(turn=60), read("guts", guts=20))
    old = 20 * OB.need_weight * OB.stat_weight["guts"] * P2R
    assert terms["stat:guts"] == pytest.approx(0.5 * old + 0.5 * (RATING.sst(320) - RATING.sst(300)))


def test_past_the_target_counts_at_overflow() -> None:
    target = min(PLAN.targets["wit"], OB.wit_soft_cap)  # Wit's target, never above the soft cap (KB U3: 1100)
    terms = decider().train_terms(state(turn=10, wit=target - 5), read("wit", wit=10))
    assert terms["stat:wit"] == pytest.approx(
        (5 * OB.need_weight + 5 * OB.overflow_weight) * OB.stat_weight["wit"] * P2R
    )


def test_cap_keeps_room_for_the_finale_races() -> None:
    stats = {**dict.fromkeys(STATS, 300), "stamina": 1260}
    s = turn_state(turn=72, stats=stats, caps=dict.fromkeys(STATS, 1300))
    assert decider().train_terms(s, read("stamina", stamina=10))["stat:stamina"] == 0.0  # past 1300 - 45 already
    s = turn_state(turn=73, stats=stats, caps=dict.fromkeys(STATS, 1300), performance=None)
    assert decider().train_terms(s, read("stamina", stamina=10))["stat:stamina"] > 0


def test_bond_and_hint_per_card() -> None:
    r = read("speed", speed=10, bonds=("green", "orange"), fill=(60, 90), hints=2)
    early = decider().train_terms(state(turn=1), r)
    late = decider().train_terms(state(turn=40), r)
    assert early["bond"] == pytest.approx(OB.bond_weight * phase_factor(1, OB) * P2R)  # only the card under 82
    assert late["bond"] == pytest.approx(OB.bond_weight * OB.bond_late_factor * P2R)
    assert early["hint"] == pytest.approx(2 * OB.hint_weight * P2R)


def test_energy_term_matters_less_as_energy_fills() -> None:
    low = decider().train_terms(state(energy=40), read("speed", level=2, speed=10))
    full = decider().train_terms(state(energy=100), read("speed", level=2, speed=10))
    wit = decider().train_terms(state(energy=40), read("wit", wit=10))
    assert low["energy"] == pytest.approx(-20 * OB.train_energy_weight * P2R)  # level 2 Speed costs 20
    assert full["energy"] == 0.0 and energy_urgency(75) == 0.5
    assert wit["energy"] == pytest.approx(5 * OB.train_energy_weight * P2R)


def test_failure_costs_more_at_low_energy() -> None:
    low = decider().train_terms(state(energy=39), read("speed", failure=5, speed=10))
    ok = decider().train_terms(state(energy=40), read("speed", failure=5, speed=10))
    assert ok["fail"] == -50.0 and low["fail"] == pytest.approx(-50.0 * OB.low_energy_failure_mult)


def test_failure_cutoff() -> None:
    st = GC.scenario_state(state())
    c = Candidate(kind="train", facility="speed")
    assert GC.train_filter(c, read("speed", failure=7, speed=30), st) is None
    gone = GC.train_filter(c, read("speed", failure=8, speed=30), st)
    assert gone is not None and gone.rule == "M4-FAIL-CUTOFF"
    rainbow = {"bonds": ("orange", "max"), "fill": (90, 100), "perf": {"vo": 10, "da": 8}}
    assert GC.train_filter(c, read("speed", failure=20, speed=60, **rainbow), st) is None  # 2 friendship cards
    assert GC.train_filter(c, read("speed", failure=21, speed=60, **rainbow), st) is not None  # never above 20
    finale = GC.scenario_state(turn_state(turn=73, performance=None))
    assert GC.train_filter(c, read("speed", failure=15, speed=40), finale) is None


def test_rest_wins_over_a_poor_training_at_low_energy() -> None:
    s = state(turn=30, energy=30)
    reads = {f: read(f, failure=2, **{f: 5}) for f in FACILITIES}
    d = decider().decide(s, GC.scenario_state(s), MEM, reads)
    assert d.chosen.kind == "rest" and d.rules == ("M4-REST-EV",)
    assert d.chosen.value == pytest.approx(rest_points(30, OB) * P2R)


def test_rest_is_not_weighed_before_an_energy_event_or_in_camp() -> None:
    assert GC.rest_value(state(turn=24, energy=30), GC.scenario_state(state(turn=24))) is None  # New Year next turn
    camp = state(turn=38, energy=30)
    assert GC.rest_value(camp, GC.scenario_state(camp)) is None


def test_goal_ready_push_is_in_old_points_too() -> None:
    # the old bot added the push (stat points) to the stat value unblended; with its terms on, both are old points
    derby = GoalRace(turn=34, race="Tokyo Yushun (Japanese Derby)", place=1, distance=2400)
    d = TurnDecider(GC, RATING, PLAN, GC.scorer, goals=(derby,))
    terms = d.train_terms(state(turn=30, stamina=150), read("stamina", stamina=20))
    w = GC.scorer.goal_ready
    floor = floor_for("stamina", 30, (derby,), w)
    points = goal_ready_value(20, 150, floor, weight_for("stamina", w), w.escalate)
    assert points > 0 and terms["goal:stamina"] == pytest.approx(points * P2R)


def test_off_is_the_rating_model() -> None:
    off = GrandConcert(cfg=GCConfig.load().with_old_bot(False))
    r = read("speed", failure=3, bonds=("green",), fill=(50,), hints=1, speed=20)
    terms = decider(off).train_terms(state(turn=10, energy=30), r)
    assert set(terms) == {"stat:speed", "fail"}
    assert terms == {"stat:speed": float(RATING.sst(320) - RATING.sst(300)), "fail": -30.0}
    assert off.rest_value(state(), off.scenario_state(state())) is None
    c = Candidate(kind="train", facility="speed")
    assert off.train_filter(c, read("speed", failure=15, speed=40), off.scenario_state(state())) is None


# --- knowledge-base plan Task 11 (U6): the multi-bond bonus -----------------------------------------------------------


def _fills(*fills: int) -> FacilityRead:
    return FacilityRead.model_validate(
        {
            "facility": "speed",
            "level": 1,
            "gains": {**dict.fromkeys(STATS, 0), "sp": 0, "speed": 10},
            "failure": 0,
            "bonds": ("blue",) * len(fills),
            "bond_fill": fills,
            "hints": 0,
            "performance_gain": {},
        }
    )


def test_multi_bond_bonus_needs_three_unorange_cards() -> None:
    from umabot.policy.scenarios.kb import BondConfig
    from umabot.policy.value.old_bot import support_points

    on = BondConfig(enabled=True, multi_bond_value=10.0)
    base3, _ = support_points(_fills(30, 40, 50), 10, OB)
    assert support_points(_fills(30, 40, 50), 10, OB, on)[0] == pytest.approx(base3 + 10.0)
    base2, _ = support_points(_fills(30, 40, 90), 10, OB)  # one is orange already: two under the cap
    assert support_points(_fills(30, 40, 90), 10, OB, on)[0] == pytest.approx(base2)


def test_multi_bond_disabled_is_unchanged() -> None:
    from umabot.policy.scenarios.kb import BondConfig
    from umabot.policy.value.old_bot import support_points

    assert support_points(_fills(30, 40, 50), 10, OB, BondConfig(multi_bond_value=10.0)) == support_points(
        _fills(30, 40, 50), 10, OB
    )


# --- decision review 2026-11-26: the rating value at the stat's projected end (scorer.old_bot.project_end, off) ---


def projecting(pace: float = 0.8) -> GrandConcert:
    cfg = GC.cfg.model_copy(deep=True)
    ob = cfg.scorer.old_bot.model_copy(update={"project_end": True, "project_pace": pace})
    return GrandConcert(cfg=cfg.model_copy(update={"scorer": cfg.scorer.model_copy(update={"old_bot": ob})}))


def test_projection_is_off_by_default() -> None:
    assert OB.project_end is False


def test_projected_end_follows_the_pace_so_far() -> None:
    from umabot.policy.value.old_bot import projected_end

    assert projected_end(900, 72, 0.8) == 900 + int(800 / 72 * 6 * 0.8)
    assert projected_end(900, 78, 0.8) == 900
    assert projected_end(80, 40, 0.8) == 80  # no pace below 100


def test_late_rating_value_is_taken_where_the_stat_will_end() -> None:
    terms = decider(projecting()).train_terms(state(turn=72, wit=900), read("wit", wit=20))
    end = 900 + int(800 / 72 * 6 * 0.8)
    assert terms["stat:wit"] == RATING.sst(end + 20) - RATING.sst(end)
    assert terms["stat:wit"] > decider().train_terms(state(turn=72, wit=900), read("wit", wit=20))["stat:wit"]


def test_projection_counts_half_above_the_halving_line() -> None:
    terms = decider(projecting()).train_terms(state(turn=74, speed=1180), read("speed", speed=40))
    end = 1180 + int(1080 / 74 * 4 * 0.8)  # 1226: past 1200, a gain shows at half (finale: no reserve)
    assert terms["stat:speed"] == RATING.sst(end + 20) - RATING.sst(end)


def test_projection_stays_just_under_the_cap() -> None:
    s = state(turn=74, wit=1280)  # finale: no reserve, cap 1300
    terms = decider(projecting()).train_terms(s, read("wit", wit=30))
    assert terms["stat:wit"] == RATING.sst(1300) - RATING.sst(1285)  # +30 shows as +15 past 1200


def test_projection_blends_like_the_rating_value_and_leaves_early_turns_alone() -> None:
    early = decider(projecting()).train_terms(state(turn=10), read("speed", speed=20))
    assert early == decider().train_terms(state(turn=10), read("speed", speed=20))
    mid = decider(projecting()).train_terms(state(turn=60), read("guts", guts=20))
    old = 20 * OB.need_weight * OB.stat_weight["guts"] * P2R
    end = 300 + int(200 / 60 * 18 * 0.8)
    assert mid["stat:guts"] == pytest.approx(0.5 * old + 0.5 * (RATING.sst(end + 20) - RATING.sst(end)))
