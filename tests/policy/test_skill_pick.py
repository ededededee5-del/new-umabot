"""The skill buy (M4.3, GC-SKILL-01/02): the Global skill catalogue and the pure pick, ported from the owner's old
UmaBot (uma_ref/own/umabot @ 68f5fb9, uma_bot/game/decide/skills.py: skill_plan, _skill_groups, _knapsack,
_obtained, skills_learned). Values are rating points (docs/reference/game-knowledge/03_rating_and_rank.md §1, §9)."""

from __future__ import annotations

from dataclasses import replace

import pytest

from tests.policy.states import turn_state
from umabot.data.skills import apt_mult, load_catalogue
from umabot.policy.skills.pick import (
    BUY_PRIOR,
    GAIN_RATING,
    Offer,
    knapsack,
    learned_by_drop,
    plan_skills,
    sim_course,
    skill_gains,
    skill_value,
)
from umabot.policy.trainees.plan import TraineePlan, load_plans
from umabot.sim.skill_gain import SimUma

CAT = load_catalogue()
# Maruzensky (dev-d): Front Runner, Mile A, Sprint B, Turf A
MARU = next(p for p in load_plans() if p.card == "[Hot☆Summer Night] Maruzensky")


def plan(**kw: object) -> TraineePlan:
    return replace(MARU, **kw)  # type: ignore[arg-type]


def test_catalogue_knows_global_names_groups_and_conditions() -> None:
    moxie, restless = CAT.buyable("Moxie"), CAT.buyable("Restless")
    assert moxie is not None and restless is not None
    assert (moxie.grade, moxie.base_cost, moxie.rarity) == (217, 180, 1)
    assert restless.rarity == 2 and restless.group == moxie.group
    assert moxie.styles == ("Front",) and moxie.distances == ()
    assert [s.name for s in CAT.lower(restless)] == ["Moxie"]
    speed_eater = CAT.buyable("Speed Eater")
    assert speed_eater is not None and speed_eater.distances == ("Mile",)


def test_inherited_unique_is_the_buyable_one() -> None:
    # "Victory Cheer!" is both a unique (rarity 5, no cost) and its inherited white (base 200): the list sells the white
    vc = CAT.buyable("Victory Cheer!")
    assert vc is not None and vc.rarity == 1 and vc.base_cost == 200


def test_aptitude_multiplier_style_and_distance_multiply() -> None:
    leader = CAT.buyable("Leader's Pride")  # Front Runner
    huge = CAT.buyable("Huge Lead")  # Sprint
    assert leader is not None and huge is not None
    assert apt_mult(leader, MARU.aptitudes) == pytest.approx(1.1)  # Front A
    assert apt_mult(huge, MARU.aptitudes) == pytest.approx(0.9)  # Sprint B


def test_value_is_rating_with_aptitude_and_a_prior_for_the_plan_list() -> None:
    leader = CAT.buyable("Leader's Pride")
    assert leader is not None
    assert skill_value(leader, plan(skills_buy=(), skills_skip=()), set(), CAT) == pytest.approx(217 * 1.1)
    listed = plan(skills_buy=("Leader's Pride",), skills_skip=())
    assert skill_value(leader, listed, set(), CAT) == pytest.approx(217 * 1.1 + BUY_PRIOR)
    assert skill_value(leader, plan(skills_buy=(), skills_skip=("Leader's Pride",)), set(), CAT) is None


def test_unlisted_skill_must_match_a_or_s_aptitudes() -> None:
    # GP "Spend everything": after the listed skills, only skills matching her A/S aptitudes
    huge = CAT.buyable("Huge Lead")  # Sprint: Maruzensky has B
    be_still = CAT.buyable("Be Still")  # Late Surger: G
    triple = CAT.buyable("Triple 7s")  # no condition
    assert huge is not None and be_still is not None and triple is not None
    p = plan(skills_buy=(), skills_skip=())
    assert skill_value(huge, p, set(), CAT) is None
    assert skill_value(be_still, p, set(), CAT) is None
    assert skill_value(triple, p, set(), CAT) == pytest.approx(217)
    # listed: bought whatever the aptitude, at its real rating
    assert skill_value(huge, plan(skills_buy=("Huge Lead",), skills_skip=()), set(), CAT) == pytest.approx(
        262 * 0.9 + BUY_PRIOR
    )


def test_an_upgrade_is_worth_the_difference_over_the_owned_version() -> None:
    restless = CAT.buyable("Restless")
    assert restless is not None
    p = plan(skills_buy=(), skills_skip=())
    assert skill_value(restless, p, set(), CAT) == pytest.approx(508 * 1.1)
    assert skill_value(restless, p, {"Moxie"}, CAT) == pytest.approx((508 - 217) * 1.1)


def test_negative_skill_removal_is_worth_its_penalty() -> None:
    bad = CAT.buyable("Corner Adept ×")
    assert bad is not None and bad.grade < 0
    assert skill_value(bad, plan(skills_buy=(), skills_skip=()), set(), CAT) == pytest.approx(262)


def test_knapsack_one_per_group_best_value_then_least_spend() -> None:
    a = (10.0, 0, Offer("A", 50))
    b = (12.0, 1, Offer("B", 60))  # same group as A
    c = (5.0, 2, Offer("C", 40))
    got = knapsack([[a, b], [c]], 100)
    assert [o.name for _, _, o in got] == ["B", "C"]  # 17 for 100 beats A+C (15)
    assert [o.name for _, _, o in knapsack([[a, b], [c]], 59)] == ["A"]
    assert knapsack([[a]], 0) == []


def test_plan_spends_the_budget_on_the_best_set() -> None:
    p = plan(skills_buy=(), skills_skip=())
    offers = [Offer("Leader's Pride", 162), Offer("Moxie", 180), Offer("Triple 7s", 160), Offer("Speed Eater", 160)]
    got = plan_skills(offers, set(), 502, p, CAT)
    # three of the four fit 502; Leader's Pride (Front A, 238.7), Moxie (Front A 238.7), Speed Eater (Mile A 238.7)
    # beat Triple 7s (217): 162 + 180 + 160 = 502
    assert set(got) == {"Leader's Pride", "Moxie", "Speed Eater"}


def test_plan_never_buys_two_versions_or_an_owned_one() -> None:
    p = plan(skills_buy=(), skills_skip=())
    offers = [Offer("Restless", 306), Offer("Moxie", 180)]
    got = plan_skills(offers, set(), 1000, p, CAT)
    assert list(got) == ["Restless"]  # one per group: the gold is worth more
    assert plan_skills([Offer("Moxie", 180)], {"Moxie"}, 1000, p, CAT) == {}
    # a lower version of something owned is owned too (buying the gold owns its white)
    assert plan_skills([Offer("Moxie", 180)], {"Restless"}, 1000, p, CAT) == {}


def test_plan_skips_unknown_names_and_respects_the_budget() -> None:
    p = plan(skills_buy=(), skills_skip=())
    assert plan_skills([Offer("No Such Skill", 10)], set(), 1000, p, CAT) == {}
    assert plan_skills([Offer("Triple 7s", 160)], set(), 159, p, CAT) == {}


@pytest.mark.parametrize(
    ("ticked", "before", "now", "want"),
    [
        ({"Leader's Pride": 162, "Moxie": 180, "Triple 7s": 160}, 664, 162, {"Leader's Pride", "Moxie", "Triple 7s"}),
        # live 11-08 (old UmaBot): two ticked, only one learned
        ({"Inner Post Proficiency ○": 72, "Professor of Curvature": 270}, 1240, 970, {"Professor of Curvature"}),
        ({"A": 100, "B": 100}, 500, 400, None),  # two sets fit: no answer
        ({"A": 100}, 500, 500, None),  # nothing dropped yet
        ({"A": 100}, 500, 300, None),  # more than everything ticked: a misread
    ],
)
def test_learned_by_drop(ticked: dict[str, int], before: int, now: int, want: set[str] | None) -> None:
    assert learned_by_drop(ticked, before, now) == want


# --- M5 Task 6: the simulated length gain --------------------------------------------------------------------------


def test_a_simulated_gain_adds_to_the_rating_value() -> None:
    leader = CAT.buyable("Leader's Pride")
    assert leader is not None
    p = plan(skills_buy=(), skills_skip=())
    assert GAIN_RATING == 60.0
    assert skill_value(leader, p, set(), CAT, gain=1.0) == pytest.approx(217 * 1.1 + 60)
    assert skill_value(leader, p, set(), CAT, gain=-0.3) == pytest.approx(217 * 1.1)  # a negative gain adds nothing
    assert skill_value(leader, p, set(), CAT, gain=None) == pytest.approx(217 * 1.1)


def test_the_gain_can_change_the_pick() -> None:
    p = plan(skills_buy=(), skills_skip=())
    offers = [Offer("Leader's Pride", 170), Offer("Moxie", 170)]  # same rating (Front A), same cost; one fits
    assert set(plan_skills(offers, set(), 180, p, CAT)) == {"Leader's Pride"}  # a tie: the first on screen
    assert set(plan_skills(offers, set(), 180, p, CAT, gains={"Leader's Pride": 0.2, "Moxie": 1.1})) == {"Moxie"}


def test_the_course_follows_the_plan() -> None:
    assert sim_course(plan()) == 10602  # Maruzensky: Turf Mile -> Tokyo 1600
    assert sim_course(plan(surface="Turf", distance="Long")) == 10811  # Kyoto 3200


class ClockSim:
    def __init__(self, clock: list[float]) -> None:
        self.clock = clock
        self.asked: list[int] = []
        self.last_error = ""

    def known(self, skill_id: int) -> bool:
        return True

    def gain(self, course_id: int, uma: SimUma, skill_id: int) -> float | None:
        self.asked.append(skill_id)
        self.clock[0] += 40.0  # each call takes 40 s
        return 0.5


def test_skill_gains_stops_at_its_time_budget() -> None:
    clock = [0.0]
    sim = ClockSim(clock)
    offers = [Offer("Leader's Pride", 162), Offer("Moxie", 180), Offer("Triple 7s", 160), Offer("Speed Eater", 160)]
    state = turn_state(turn=73)
    gains, errors = skill_gains(offers, plan(skills_buy=(), skills_skip=()), state, CAT, sim, clock=lambda: clock[0])
    # the default budget (45 s) plus one call's timeout (20 s) stays under the watchdog's 90 s: asked at 0 and 40 s
    assert len(sim.asked) == 2 and len(gains) == 2
    assert errors == {"Triple 7s": "time budget spent", "Speed Eater": "time budget spent"}


def test_skill_gains_asks_only_about_skills_the_points_can_buy() -> None:
    sim = ClockSim([0.0])
    offers = [Offer("Leader's Pride", 162), Offer("Moxie", 180)]
    gains, _ = skill_gains(offers, plan(skills_buy=(), skills_skip=()), turn_state(turn=73), CAT, sim, points=170)
    assert set(gains) == {"Leader's Pride"}


def test_skill_gains_without_a_state_asks_nothing() -> None:
    sim = ClockSim([0.0])
    assert skill_gains([Offer("Moxie", 180)], plan(), None, CAT, sim) == ({}, {})
    assert sim.asked == []


def test_skill_gains_with_a_style_the_simulator_cant_run_asks_nothing_and_says_why() -> None:
    # M5 review minor: SimUma.to_json raised KeyError for a plan style outside Front/Pace/Late/End, mid-shop
    sim = ClockSim([0.0])
    gains, errors = skill_gains([Offer("Moxie", 180)], plan(style="Runaway"), turn_state(turn=73), CAT, sim)
    assert gains == {} and sim.asked == []
    assert errors == {"Moxie": "no simulator strategy for the plan's style 'Runaway'"}


# --- knowledge-base plan Task 5 (U8): the aptitude filter rule --------------------------------------------------------

from umabot.data.skills import SkillInfo, matches_aptitudes  # noqa: E402
from umabot.policy.scenarios.grand_concert.config import GCConfig  # noqa: E402
from umabot.policy.scenarios.kb import KbConfig  # noqa: E402

APT = {"Front": "A", "Mile": "A", "Sprint": "B", "Long": "G", "Turf": "A", "Dirt": "C"}


def _skill(distances: tuple[str, ...] = (), grounds: tuple[str, ...] = ()) -> SkillInfo:
    return SkillInfo(1, "x", 1, 180, 100, 1, (), distances, grounds)


def test_strict_drops_a_b_distance_skill() -> None:
    assert not matches_aptitudes(_skill(distances=("Sprint",)), APT)
    assert not matches_aptitudes(_skill(distances=("Sprint",)), APT, "strict")


def test_multiplier_keeps_a_b_distance_skill_at_point_nine() -> None:
    s = _skill(distances=("Sprint",))
    assert matches_aptitudes(s, APT, "multiplier")
    assert apt_mult(s, APT) == pytest.approx(0.9)


def test_multiplier_still_drops_a_g_distance_skill_unless_any() -> None:
    s = _skill(distances=("Long",))
    assert not matches_aptitudes(s, APT, "multiplier")
    assert matches_aptitudes(s, APT, "multiplier_any")
    assert apt_mult(s, APT) == pytest.approx(0.7)


def test_multiplier_still_drops_c_ground_unless_surface_rule() -> None:
    s = _skill(grounds=("Dirt",))
    assert not matches_aptitudes(s, APT, "multiplier")
    assert not matches_aptitudes(s, APT, "multiplier_any")
    assert matches_aptitudes(s, APT, "multiplier_surface")


def test_plan_skills_passes_the_rule_through() -> None:
    sprint = next(i for i in CAT.skills if i.distances == ("Sprint",) and i.rarity == 1 and i.base_cost)
    offers = [Offer(sprint.name, sprint.base_cost or 100)]
    mile_only = plan(aptitudes={**MARU.aptitudes, "Sprint": "B"}, skills_buy=(), skills_skip=())
    assert sprint.name not in plan_skills(offers, set(), 10_000, mile_only, CAT)
    assert sprint.name in plan_skills(offers, set(), 10_000, mile_only, CAT, apt_rule="multiplier")


def test_kb_section_defaults_leave_behaviour_unchanged() -> None:
    assert KbConfig().skill_filter == "strict"  # a scenario without a kb section buys as before


def test_grand_concert_ships_the_kept_skill_filter() -> None:
    assert GCConfig.load().kb.skill_filter == "multiplier_any"  # r-kb-report §U8: holdout +608 +- 6


def test_finish_leftovers_buy_skipped_skills_only_with_what_is_left() -> None:
    """Roadmap R1 (off by default): at the last visit, points the plan can't use go on skills_skip skills that still add
    rating. The main pick is unchanged: the leftovers only spend what it leaves."""
    p = plan(skills_buy=(), skills_skip=("Moxie",))
    offers = [Offer("Leader's Pride", 162), Offer("Moxie", 180)]
    base = plan_skills(offers, set(), 400, p, CAT)
    assert list(base) == ["Leader's Pride"]
    got = plan_skills(offers, set(), 400, p, CAT, finish_leftovers=True)
    assert set(got) == {"Leader's Pride", "Moxie"} and got["Leader's Pride"] == base["Leader's Pride"]
    # not enough left for the skipped one: nothing more
    assert plan_skills(offers, set(), 300, p, CAT, finish_leftovers=True) == base


def test_finish_leftovers_never_buy_a_negative_or_second_version() -> None:
    p = plan(skills_buy=(), skills_skip=("Moxie", "Restless"))
    offers = [Offer("Moxie", 180), Offer("Restless", 306)]
    got = plan_skills(offers, set(), 1000, p, CAT, finish_leftovers=True)
    assert list(got) == ["Restless"]  # one per group, the better one
    neg = next(s for s in CAT.skills if s.negative and s.base_cost)
    p2 = plan(skills_buy=(), skills_skip=(neg.name,))
    assert neg.name not in plan_skills([Offer(neg.name, 50)], set(), 1000, p2, CAT, finish_leftovers=True)
