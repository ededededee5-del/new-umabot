"""The trainee plans' goal lists as the game runs them (data/goal_corrections.json, checked against GameTora).

The guide flattens a goal the game picks from several races into one goal per race: Agnes Tachyon had both the
Japanese Derby and the NHK Mile Cup (Mile D, top 5) to clear, and failed the NHK Mile Cup in 94 of 100 simulated
careers.
"""

from __future__ import annotations

import json

import pytest

from umabot.core.config import ROOT
from umabot.policy.trainees.goals import goal_races, parse_goal
from umabot.policy.trainees.plan import GoalCorrections, TraineeError, find_plan, load_plans
from umabot.sim.data import races_on

PLANS = load_plans()
OWNED = [t["card"] for t in json.loads((ROOT / "data" / "owned_trainees.json").read_text(encoding="utf-8"))["trainees"]]


def plan(card: str):
    return find_plan(PLANS, card)


def _band(metres: int) -> str:
    return "Sprint" if metres <= 1400 else "Mile" if metres <= 1800 else "Medium" if metres <= 2400 else "Long"


def test_tachyon_runs_the_derby_and_the_nhk_mile_cup_is_her_mood_branch() -> None:
    p = plan("[Tach-nology] Agnes Tachyon")
    names = [g.race for g in goal_races(p)]
    assert "NHK Mile Cup" not in names and "Tokyo Yushun (Japanese Derby)" in names
    (b,) = p.branches
    assert b.goals == (
        "Classic Late May: Tokyo Yushun (Japanese Derby) (top 5)",
        "Classic Early May: NHK Mile Cup (top 5)",
    )
    assert (b.pick, b.after, b.mood_at_most) == ("mood", "Satsuki Sho", 3)


def test_fukukitaru_has_one_race_of_destiny_each_time() -> None:
    for card in ("[Rising☆Fortune] Matikanefukukitaru", "[Lucky Tidings] Matikanefukukitaru"):
        p = plan(card)
        names = [g.race for g in goal_races(p)]
        assert sum(n in ("Yayoi Sho", "Spring Stakes", "Mainichi Hai") for n in names) == 1
        assert sum(n in ("Hakodate Kinen", "Kokura Kinen", "Sapporo Kinen") for n in names) == 1
        assert [b.pick for b in p.branches] == ["random", "random"]


def test_daiwa_scarlet_runs_the_oaks_or_the_derby_not_both() -> None:
    names = [g.race for g in goal_races(plan("[Peak Blue] Daiwa Scarlet"))]
    assert names.count("Japanese Oaks") + names.count("Tokyo Yushun (Japanese Derby)") == 1


def test_a_repeated_goal_line_counts_once() -> None:
    names = [g.race for g in goal_races(plan("[Maverick] Narita Brian"))]
    assert names.count("Tenno Sho (Spring)") == 1 and names.count("Japan Cup") == 1 and names.count("Arima Kinen") == 2


def test_a_goal_the_story_cancels_is_not_a_goal() -> None:
    names = [g.race for g in goal_races(plan("[Clippety-Tippety-Clop] Matikanetannhauser"))]
    assert "Japan Cup" not in names and "Arima Kinen" in names


def test_race_programs_get_their_race_names() -> None:
    urara = goal_races(plan("[Bestest Prize ♪] Haru Urara"))
    assert any(g.race == "JBC Sprint" and g.turn == 69 and g.place == 1 for g in urara)


def test_a_branch_must_name_goals_the_plan_has() -> None:
    from umabot.policy.trainees.plan import GoalBranch

    fixes = GoalCorrections({}, {}, {"x": (GoalBranch(("A: B (win)", "C: D (win)"), "first"),)})
    with pytest.raises(TraineeError, match="not in the plan"):
        fixes.apply("x", ["A: B (win)"])


@pytest.mark.parametrize("card", OWNED)
def test_every_owned_goal_race_is_on_the_calendar_in_order_and_suits_her(card: str) -> None:
    """The cheap per-trainee check: one goal a turn, in date order, each race on the simulator's calendar on its
    turn, and a placing goal only on a surface and distance she has at C or better ('run' goals may be off-aptitude:
    Haru Urara's and Vodka's Arima Kinen)."""
    p = plan(card)
    turns = [g[0] for g in (parse_goal(t) for t in p.career_goals) if g is not None]
    assert turns == sorted(turns) and len(turns) == len(set(turns)), p.career_goals
    for g in goal_races(p):
        rows = [r for r in races_on(g.turn) if r.name == g.race]
        assert rows, f"{card}: {g.race} is not on the calendar at turn {g.turn}"
        if g.place and g.race != "Junior Make Debut":
            fits = [
                r for r in rows if p.aptitude(r.surface.title()) in "SABC" and p.aptitude(_band(r.distance)) in "SABC"
            ]
            assert fits, f"{card}: {g.race} (top {g.place}) is off her aptitudes"
