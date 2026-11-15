"""M6 Task 5: a rollout decider in the simulator (each candidate played out with the greedy policy)."""

from __future__ import annotations

import pytest

from umabot.policy.memory import CareerMemory
from umabot.sim import career as C
from umabot.sim.data import deck_from, plan_deck, trainee
from umabot.sim.rollout import ROLLOUT_RULE, RolloutPlayer

CARD = "Gilded Shrine"


def new_career(seed: int) -> C.Career:
    tr = trainee(CARD)
    deck = deck_from([(n, 4) for n in plan_deck(tr.plan.card)], tr.plan.character)
    return C.Career(tr, C.CareerConfig(deck=deck), seed)


def first_training_turn(seed: int = 3) -> tuple[C.Career, RolloutPlayer]:
    car = new_career(seed)
    car.begin_turn()
    return car, RolloutPlayer(rollouts=2, top_k=3)


def memory(car: C.Career) -> CareerMemory:
    return CareerMemory(career_id="t", trainee=car.plan.card, scenario="grand_concert")


def test_the_pick_is_one_of_the_greedy_candidates_and_repeatable() -> None:
    car, p = first_training_turn()
    state = p.turn_state(car)
    a = p.decide(car, state, memory(car))
    b = p.decide(car, state, memory(car))
    assert a.chosen == b.chosen
    assert a.chosen in a.candidates
    assert car.turn == state.turn  # the real career is untouched by the rollouts


def test_a_spent_time_budget_falls_back_to_the_greedy_pick() -> None:
    car, _ = first_training_turn()
    ticks = iter(range(0, 10_000, 100))
    p = RolloutPlayer(rollouts=2, top_k=3, budget_s=50.0, clock=lambda: float(next(ticks)))
    greedy = RolloutPlayer(rollouts=0).decide(car, p.turn_state(car), memory(car))
    got = p.decide(car, p.turn_state(car), memory(car))
    assert got.chosen == greedy.chosen and ROLLOUT_RULE not in got.rules


@pytest.mark.slow
def test_a_whole_career_plays_with_rollouts() -> None:
    res = RolloutPlayer(rollouts=1, top_k=2).play(new_career(5))
    assert res["rating"] > 0
