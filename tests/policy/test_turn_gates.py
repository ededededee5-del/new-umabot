"""Turn gates ported from the owner's old UmaBot (`uma_bot/game/decide/home.py` `decide_turn`, commit 68f5fb9).

Each test names the old rule it carries over. The gates run before the training scan (`TurnDecider.before_scan`).
"""

from __future__ import annotations

from tests.policy.states import turn_state
from umabot.core.state import Goal, Mood, TurnState
from umabot.policy.memory import CareerMemory
from umabot.policy.planner.turn import TurnDecider
from umabot.policy.scenarios.grand_concert import GrandConcert
from umabot.policy.scenarios.grand_concert.config import GCConfig
from umabot.policy.trainees.plan import load_plans
from umabot.policy.types import TurnDecision
from umabot.policy.value.rating import RatingTables

MEM = CareerMemory(career_id="c1", trainee="t", scenario="grand_concert")
RACE_GOAL = MEM.model_copy(update={"goal": Goal(kind="race", race="Japanese Oaks")})
FAN_GOAL = MEM.model_copy(update={"goal": Goal(kind="fans", fans=3000)})
GC = GrandConcert()
DECIDER = TurnDecider(GC, RatingTables.load(), next(p for p in load_plans() if p.use), GC.scorer)


def gate(s: TurnState, memory: CareerMemory = MEM) -> TurnDecision | None:
    return DECIDER.before_scan(s, GC.scenario_state(s), memory)


# --- rest floor (old home.py: `if state.energy < floor: ... rest`, floor from `_rest_floor`) ----------------------


def test_energy_under_the_floor_rests_without_a_scan() -> None:
    d = gate(turn_state(turn=30, energy=15))
    assert d is not None and d.chosen.kind == "rest" and d.layer == "gate" and d.rules == ("M4-REST-FLOOR",)
    assert gate(turn_state(turn=30, energy=20)) is None  # at the floor: the scan weighs Rest against training


def test_rest_floor_in_camp_is_higher_and_takes_the_merged_button() -> None:
    d = gate(turn_state(turn=38, energy=25))  # camp floor 30 (old: plan.rest_energy in SUMMER_TURNS)
    assert d is not None and d.chosen.kind == "rest_recreation" and d.rules == ("M4-REST-FLOOR",)
    assert gate(turn_state(turn=38, energy=30)) is None


def test_rest_floor_waits_for_an_energy_event_next_turn() -> None:
    # turn 24 -> 25 is the Classic New Year (+20 energy): spend first, the scan decides (old `_energy_event_next`)
    assert gate(turn_state(turn=24, energy=15)) is None
    d = gate(turn_state(turn=23, energy=15))
    assert d is not None and d.chosen.kind == "rest"


def test_rest_floor_comes_before_recreation() -> None:
    d = gate(turn_state(turn=30, energy=10, mood=Mood.BAD))
    assert d is not None and d.chosen.kind == "rest" and d.rules == ("M4-REST-FLOOR",)


# --- the finale (old home.py: `if t >= 73 and b.get("training")`: train instead of resting) ------------------------


def test_finale_scans_at_low_energy_and_bad_mood() -> None:
    assert gate(turn_state(turn=73, energy=10, mood=Mood.BAD, performance=None)) is None


def test_finale_still_takes_the_infirmary() -> None:
    d = gate(turn_state(turn=73, infirmary_active=True, performance=None))
    assert d is not None and d.chosen.kind == "infirmary"


# --- the turn before summer camp (old home.py: `t in PRE_SUMMER_TURNS` rest and recreation) ------------------------


def test_turn_before_camp_rests_under_57_energy() -> None:
    # old Grand Concert tuning pre_summer_energy 57 (scorer.old_bot); the old default 70 (gates) with the terms off
    off = TurnDecider(
        GrandConcert(cfg=GCConfig.load().with_old_bot(False)), RatingTables.load(), DECIDER.plan, GC.scorer
    )
    for turn in (36, 60):
        d = gate(turn_state(turn=turn, energy=56))
        assert d is not None and d.chosen.kind == "rest" and d.rules == ("M4-PRE-CAMP-REST",), turn
        assert gate(turn_state(turn=turn, energy=57)) is None
        d = off.before_scan(turn_state(turn=turn, energy=65), off.scenario.scenario_state(turn_state(turn=turn)), MEM)
        assert d is not None and d.rules == ("M4-PRE-CAMP-REST",)
    assert gate(turn_state(turn=35, energy=65)) is None  # two turns before camp: GC-ENERGY-03 after the scan


def test_turn_before_camp_lifts_a_normal_mood() -> None:
    d = gate(turn_state(turn=36, energy=90, mood=Mood.NORMAL))
    assert d is not None and d.chosen.kind == "recreation" and d.rules == ("M4-PRE-CAMP-MOOD",)
    assert gate(turn_state(turn=36, energy=90, mood=Mood.GOOD)) is None
    d = gate(turn_state(turn=36, energy=50, mood=Mood.NORMAL))  # energy first, as in the old order
    assert d is not None and d.chosen.kind == "rest"


def test_camp_turns_are_not_pre_camp() -> None:
    assert gate(turn_state(turn=40, energy=65, mood=Mood.NORMAL)) is None  # turn 41 is not camp, 40 is


# --- before a goal race (old home.py: `pre_goal_recreation`, goal race next turn and mood <= normal) ----------------


def test_goal_race_next_turn_lifts_a_normal_mood() -> None:
    s = turn_state(turn=30, mood=Mood.NORMAL, goal_turns_left=1)
    d = gate(s, RACE_GOAL)
    assert d is not None and d.chosen.kind == "recreation" and d.rules == ("M4-PRE-GOAL-MOOD",)
    assert gate(s.model_copy(update={"mood": Mood.GOOD}), RACE_GOAL) is None
    assert gate(s.model_copy(update={"goal_turns_left": 2}), RACE_GOAL) is None
    assert gate(s, FAN_GOAL) is None  # a fan goal has no race next turn
    assert gate(s, MEM) is None  # no goal read


def test_goal_race_next_turn_in_camp_takes_the_merged_button() -> None:
    d = gate(turn_state(turn=38, mood=Mood.NORMAL, goal_turns_left=1), RACE_GOAL)
    assert d is not None and d.chosen.kind == "rest_recreation" and d.rules == ("M4-PRE-GOAL-MOOD",)


# --- the Infirmary once per turn (old home.py: `plan.memory["infirmary_turn"] != t`) ---------------------------------


def test_infirmary_taken_once_per_turn() -> None:
    s = turn_state(turn=30, infirmary_active=True)
    d = gate(s)
    assert d is not None and d.chosen.kind == "infirmary"
    visited = MEM.model_copy(update={"infirmary_turn": 30})
    assert gate(s, visited) is None  # already visited this turn: the turn goes on
    d = gate(turn_state(turn=31, infirmary_active=True), visited)  # the next turn: a new visit is allowed
    assert d is not None and d.chosen.kind == "infirmary"
