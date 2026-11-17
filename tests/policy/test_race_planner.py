"""The unique-level fan milestones in the race planner (knowledge-base plan Task 13, U5; KB-A 2.3)."""

from __future__ import annotations

from tests.policy.states import turn_state
from umabot.core.state import Goal, RaceListRead, RaceRow
from umabot.policy.memory import CareerMemory
from umabot.policy.planner.races import GoalPlanner, milestone_targets
from umabot.policy.scenarios.grand_concert import GrandConcert
from umabot.policy.scenarios.grand_concert.config import GCConfig
from umabot.policy.scenarios.kb import FanMilestonesConfig
from umabot.policy.trainees.plan import find_plan, load_plans

PLAN = find_plan(load_plans(), "[Hot☆Summer Night] Maruzensky")  # Turf, Mile A
GC = GrandConcert()
FEB = ((51, 60000),)


def planner(milestones: tuple[tuple[int, int], ...] = FEB) -> GoalPlanner:
    return GoalPlanner(PLAN, GC.races, milestones)


def races(fans: int) -> RaceListRead:
    rows = (
        RaceRow(grade="G2", surface="turf", distance_m=1600, distance="mile", fans_reward=8000, selected=True, y=300),
        RaceRow(grade="G1", surface="turf", distance_m=1600, distance="mile", fans_reward=15000, selected=False, y=400),
    )
    return RaceListRead(fans=fans, selected_name="", rows=rows)


def test_milestone_waits_while_turns_are_plenty() -> None:
    assert planner().milestone_short(30, 40000) == 0  # 21 turns left; 7 races needed + 2 in hand


def test_milestone_is_due_near_the_check() -> None:
    assert planner().milestone_short(43, 40000) == 20000  # 8 turns left <= 7 races + 2


def test_met_or_past_checks_give_nothing() -> None:
    assert planner().milestone_short(45, 60000) == 0
    assert planner().milestone_short(52, 1000) == 0


def test_a_milestone_opens_the_fan_check_for_a_race_goal() -> None:
    goal = Goal(kind="race", race="Osaka Hai", place=3)
    s = turn_state(turn=45, goal_turns_left=10)
    mem = CareerMemory(career_id="c", trainee="t", scenario="grand_concert", fans=40000)
    assert planner(()).needs_fan_check(goal, s, mem) is False
    assert planner().needs_fan_check(goal, s, mem) is True


def test_a_met_fan_goal_still_races_for_a_short_milestone() -> None:
    goal = Goal(kind="fans", fans=30000)
    assert planner(()).fan_choice(goal, races(40000)) is None
    pick = planner().fan_choice(goal, races(40000), milestone=planner().milestone_short(45, 40000))
    assert pick is not None and pick.row.grade == "G1"


def test_milestone_targets_follow_the_switch_and_the_surface() -> None:
    assert milestone_targets(GC, PLAN) == ()  # off by default
    cfg = GCConfig.load()
    on = GrandConcert(
        cfg=cfg.model_copy(
            update={"kb": cfg.kb.model_copy(update={"fan_milestones": FanMilestonesConfig(enabled=True)})}
        )
    )
    assert milestone_targets(on, PLAN) == ((51, 60000), (55, 70000), (71, 120000))


# --- the Akikawa term (U5): her bond until green, before the April check ---------------------------------------------

from tests.policy.test_turn_decider import PLAN as DPLAN  # noqa: E402
from tests.policy.test_turn_decider import RATING, read, state  # noqa: E402
from umabot.policy.planner.turn import TurnDecider  # noqa: E402


def _decider(weight: float) -> TurnDecider:
    cfg = GCConfig.load()
    fm = FanMilestonesConfig(akikawa_weight=weight)
    gc = GrandConcert(cfg=cfg.model_copy(update={"kb": cfg.kb.model_copy(update={"fan_milestones": fm})}))
    return TurnDecider(gc, RATING, DPLAN, gc.scorer)


def test_akikawa_term_from_her_bond_on_this_facility() -> None:
    terms = _decider(2.0).train_terms(state(turn=40), read("speed", speed=10), akikawa=40)
    assert terms["akikawa"] == 2.0 * (60 - 40)


def test_akikawa_term_absent_when_unknown_green_late_or_off() -> None:
    d = _decider(2.0)
    assert "akikawa" not in d.train_terms(state(turn=40), read("speed", speed=10))  # not on this facility / unknown
    assert "akikawa" not in d.train_terms(state(turn=40), read("speed", speed=10), akikawa=60)  # green already
    assert "akikawa" not in d.train_terms(state(turn=55), read("speed", speed=10), akikawa=30)  # the check is now
    assert "akikawa" not in _decider(0.0).train_terms(state(turn=40), read("speed", speed=10), akikawa=30)
