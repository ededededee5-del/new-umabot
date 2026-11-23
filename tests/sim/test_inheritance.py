"""Pink-spark inheritance in the simulator (Set up build part 1, task 4; spec: Simulator first)."""

import random

import pytest

from umabot.legacy.store import Legacy
from umabot.policy.scenarios.grand_concert import GrandConcert  # noqa: F401 (umabot.sim.adapter alone imports circularly)
from umabot.sim import mechanics as M
from umabot.sim.adapter import play_career
from umabot.sim.career import Career, CareerConfig
from umabot.sim.data import deck_from, plan_deck, trainee

KITASAN = "[Gilded Shrine to Glory] Kitasan Black"


def leg(pinks=None, p1=None, p2=None) -> Legacy:
    return Legacy("own:1", True, 100101, 10000, dict(pinks or {}), (dict(p1 or {}), dict(p2 or {})))


@pytest.fixture(scope="module")
def tr():
    return trainee(KITASAN)


@pytest.fixture(scope="module")
def deck(tr):
    return deck_from([(n, 4) for n in plan_deck(tr.plan.card)], tr.plan.character)


class Always(random.Random):
    def random(self) -> float:
        return 0.0


def test_no_legacies_is_todays_career() -> None:
    a, _ = play_career(KITASAN, 7)
    b, _ = play_career(KITASAN, 7, cfg={"legacies": ()})
    assert a == b


def test_a_proc_raises_the_aptitude_one_grade(tr, deck) -> None:
    c = Career(tr, CareerConfig(deck=deck, legacies=(leg({"dirt": 3}),)), seed=1)
    c.apt["Dirt"], c.rng = "B", Always()
    c._pink_inheritance(31)
    assert c.apt["Dirt"] == "A" and (31, "dirt") in c.pink_procs


def test_an_inspiration_can_raise_a_to_s_but_never_past(tr, deck) -> None:
    """Final review: the reference doc (06_inheritance_and_skills.md: "At an Inspiration, A -> S is possible") and two
    live packets (Turf 7 -> 8 at turns 31 and 55) show A -> S at the Inspiration events."""
    c = Career(tr, CareerConfig(deck=deck, legacies=(leg({"dirt": 3, "mile": 3}),)), seed=1)
    c.apt["Dirt"], c.apt["Mile"], c.rng = "A", "S", Always()
    c._pink_inheritance(55)
    assert (c.apt["Dirt"], c.apt["Mile"]) == ("S", "S")


def test_the_start_inheritance_never_raises_to_s(tr, deck) -> None:
    """The doc: before the run an aptitude rises "up to 4 steps (not to S)"."""
    c = Career(tr, CareerConfig(deck=deck, legacies=(leg({"dirt": 3}),)), seed=1)
    c.apt["Dirt"], c.rng = "A", Always()
    c._pink_inheritance(0)
    assert c.apt["Dirt"] == "A"


def test_parent_sparks_roll_at_half(tr, deck) -> None:
    c = Career(tr, CareerConfig(deck=deck, legacies=(leg(p1={"dirt": 3}),), affinity=0), seed=3)
    n = 20000
    for _ in range(n):
        c.apt["Dirt"] = "G"
        c._pink_inheritance(31)
    rate = sum(1 for t, s in c.pink_procs if s == "dirt" and t == 31) / n
    assert abs(rate - M.PINK_CHANCE[3] * M.PARENT_FACTOR) < 0.004


def test_procs_happen_only_at_start_and_inherit_turns(tr, deck) -> None:
    from umabot.sim.adapter import PolicyPlayer

    sparks = {s: 3 for s in ("turf", "dirt", "sprint", "mile", "medium", "long", "front", "pace", "late", "end")}
    car = Career(tr, CareerConfig(deck=deck, legacies=(leg(sparks, sparks, sparks),), affinity=900), seed=5)
    PolicyPlayer().play(car)
    assert car.pink_procs and {t for t, _ in car.pink_procs} <= {0, *M.INHERIT_TURNS}


def test_the_result_carries_the_final_aptitudes() -> None:
    res, _ = play_career(KITASAN, 7)
    assert isinstance(res["aptitudes"], dict) and res["aptitudes"]["Turf"] in ("A", "S")
