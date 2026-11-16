"""The goal planner (M4.1 Task 11): goal races by name or Goal ribbon, fan goals, which race earns the fans."""

from __future__ import annotations

import pytest

from tests.policy.states import turn_state
from umabot.core.state import Goal, RaceListRead, RaceRow
from umabot.perception.readers.goal import goal_label
from umabot.policy.memory import CareerMemory
from umabot.policy.planner.races import FALLBACK_RULE, FAN_RULE, GoalPlanner
from umabot.policy.scenarios.grand_concert.config import GCConfig
from umabot.policy.trainees.plan import load_plans

KITASAN = next(p for p in load_plans() if "Kitasan Black" in p.card and p.use)
WEIGHTS = GCConfig.load().races


def planner() -> GoalPlanner:
    return GoalPlanner(KITASAN, WEIGHTS)


def row(grade: str = "G2", surface: str = "turf", metres: int = 2200, fans: int = 5400, **kw: object) -> RaceRow:
    from umabot.core.state import distance_class

    base: dict[str, object] = {
        "grade": grade,
        "surface": surface,
        "distance_m": metres,
        "distance": distance_class(metres),
        "fans_reward": fans,
        "selected": False,
        "y": 660,
    }
    base.update(kw)
    return RaceRow.model_validate(base)


def lst(*rows: RaceRow, fans: int = 1200, name: str = "") -> RaceListRead:
    return RaceListRead(fans=fans, selected_name=name, rows=rows)


def race_goal(race: str, place: int | None = 5) -> Goal:
    return Goal(kind="race", race=race, place=place, fans=None)


def fans_goal(n: int) -> Goal:
    return Goal(kind="fans", race=None, place=None, fans=n)


def mem(**kw: object) -> CareerMemory:
    return CareerMemory(career_id="c", trainee=KITASAN.card, scenario="grand_concert", **kw)  # type: ignore[arg-type]


# --- the goal race ----------------------------------------------------------------------------------------------------


def test_name_matches_fuzzily() -> None:
    read = lst(row(selected=True), name="Kyoto Shimbun Hai")
    assert planner().name_matches(race_goal("Kyoto Shimbun Hai"), read)
    assert planner().name_matches(race_goal("kyoto shimbun hai"), read)  # lower case
    assert planner().name_matches(race_goal("Kyoto Shimbun Hal"), read)  # an OCR slip in the goal line
    assert not planner().name_matches(race_goal("Japanese Derby"), read)
    assert not planner().name_matches(fans_goal(5000), read)


def test_goal_ribbon_vouches_for_the_selected_row() -> None:
    # the banner name is stylised art text and not read on the bot's path; the game's own Goal ribbon says which race
    # the goal wants (dev frames: ribbon on the goal race on all 37 goal turns, never elsewhere)
    ribbon = lst(row(selected=True, goal=True))
    assert planner().name_matches(race_goal("Asahi Hai F.S."), ribbon)
    assert not planner().name_matches(race_goal("Asahi Hai F.S."), lst(row(selected=True)))


def test_ribbon_on_another_row_is_not_the_selected_race() -> None:
    read = lst(row(selected=True), row(goal=True, y=789))
    assert not planner().name_matches(race_goal("Japanese Derby"), read)


# --- goal_choice: which row is the goal race (old UmaBot choose_race: tag, goal-line name, finale) --------------------


def test_goal_choice_takes_the_ribboned_row_even_unselected() -> None:
    read = lst(row(selected=True), row("G1", metres=2400, goal=True, y=789))
    pick = planner().goal_choice(race_goal("Japanese Derby"), read)
    assert pick is not None and (pick.index, pick.how) == (2, "ribbon") and not pick.row.selected


def test_goal_choice_by_banner_name_when_no_ribbon_is_read() -> None:
    read = lst(row(selected=True), row("G1", metres=1600, y=789), name="Kyoto Shimbun Hai")
    pick = planner().goal_choice(race_goal("Kyoto Shimbun Hai", 3), read)
    assert pick is not None and (pick.index, pick.how) == (1, "name")
    assert planner().goal_choice(race_goal("Japanese Derby"), read) is None  # the name says another race
    assert planner().goal_choice(race_goal("Japanese Derby"), lst(row(selected=True))) is None  # no name, no ribbon
    assert planner().goal_choice(fans_goal(5000), read) is None


def test_goal_choice_finale_by_its_ex_badge() -> None:
    # URA Finale races are the only EX races (dev-d e2fdcafbbcfb); the old bot ran them untagged (finale fallback)
    ex = row("EX", metres=1600, fans=7000, selected=True)
    pick = planner().goal_choice(race_goal("URA Finale Qualifier", 1), lst(ex))
    assert pick is not None and (pick.index, pick.how) == (1, "finale")
    assert planner().goal_choice(race_goal("Arima Kinen", 1), lst(ex)) is None  # EX is no evidence for other goals
    two = lst(ex, ex.model_copy(update={"selected": False, "y": 789}))
    assert planner().goal_choice(race_goal("URA Finale Qualifier", 1), two) is None  # two EX rows: which?


def test_goal_choice_refuses_two_ribbons() -> None:
    read = lst(row(selected=True, goal=True), row(goal=True, y=789), name="Japanese Derby")
    assert planner().goal_choice(race_goal("Japanese Derby"), read) is None


# --- fan goals --------------------------------------------------------------------------------------------------------


def test_needs_fan_check_only_near_the_deadline_and_until_met() -> None:
    p = planner()
    g = fans_goal(5000)
    near = turn_state(goal_turns_left=WEIGHTS.fan_check_turns)
    far = turn_state(goal_turns_left=WEIGHTS.fan_check_turns + 1)
    assert p.needs_fan_check(g, near, mem())
    assert not p.needs_fan_check(g, far, mem())
    assert not p.needs_fan_check(g, turn_state(goal_turns_left=None), mem())
    assert not p.needs_fan_check(g, near, mem(goal_met=goal_label(g)))  # met already
    assert p.needs_fan_check(g, near, mem(goal_met="fans:3000"))  # an earlier goal's flag
    assert not p.needs_fan_check(race_goal("Arima Kinen"), near, mem())
    assert not p.needs_fan_check(None, near, mem())


def test_fans_met_needs_no_race() -> None:
    read = lst(row(selected=True), fans=5000)
    assert planner().fan_race(fans_goal(5000), read) is None
    assert planner().fan_race(fans_goal(4000), read) is None


def test_fan_race_respects_aptitude() -> None:  # Kitasan: Mile C, Medium A
    assert KITASAN.aptitude("Mile") == "C" and KITASAN.aptitude("Medium") == "A"
    g1_mile = row("G1", metres=1600, fans=10500, selected=True)
    g3_medium = row("G3", metres=2000, fans=3100, y=789)
    assert planner().fan_race(fans_goal(5000), lst(g1_mile, g3_medium)) == g3_medium


def test_fan_race_takes_the_highest_grade_then_the_most_fans() -> None:
    a = row("G3", metres=2000, fans=3100, selected=True)
    b = row("G2", metres=2200, fans=5400, y=789)
    assert planner().fan_race(fans_goal(9000), lst(a, b)) == b
    c = row("G2", metres=2400, fans=6200, selected=True)
    assert planner().fan_race(fans_goal(9000), lst(b.model_copy(update={"selected": False}), c)) == c


def test_surface_aptitude_counts_too() -> None:
    dirt = KITASAN.aptitude("Dirt")
    assert dirt not in ("S", "A", "B")  # a turf trainee: dirt races are not "fit"
    dirt_g1 = row("G1", surface="dirt", metres=2000, fans=9000, selected=True)
    turf_op = row("OP", metres=2000, fans=1600, y=789)
    assert planner().fan_race(fans_goal(5000), lst(dirt_g1, turf_op)) == turf_op


def test_fallback_rule_logged() -> None:
    only_bad = lst(row("G1", metres=1600, fans=10500, selected=True), row("G2", metres=1200, fans=5900, y=789))
    pick = planner().fan_choice(fans_goal(30000), only_bad)
    assert pick is not None
    assert pick.rule == FALLBACK_RULE
    assert pick.row.fans_reward == 10500  # the most fans among the unfit
    fit = lst(row("G3", metres=2000, fans=3100, selected=True))
    pick = planner().fan_choice(fans_goal(30000), fit)
    assert pick is not None and pick.rule == FAN_RULE
    assert planner().fan_choice(fans_goal(100), lst(row(selected=True), fans=500)) is None


@pytest.mark.parametrize("n", [1, 2])
def test_fan_choice_names_the_row_to_tap(n: int) -> None:
    rows = (
        row("G3", metres=2000, fans=3100, selected=(n == 1)),
        row("G2", metres=2200, fans=5400, selected=(n == 2), y=789),
    )
    pick = planner().fan_choice(fans_goal(9000), lst(*rows))
    assert pick is not None and pick.index == 2  # the G2 is always the second row


# --- a race goal's entry criteria (live 2026-11-16: Arima Kinen, "N fans to go"; the bot never raced for them) ----


def test_a_race_goal_short_of_its_entry_fans_needs_a_fan_check_near_its_deadline() -> None:
    p = planner()
    g = race_goal("Arima Kinen", 3)
    near, far = WEIGHTS.fan_check_turns, WEIGHTS.fan_check_turns + 1
    assert p.needs_fan_check(g, turn_state(goal_turns_left=near, goal_criteria="Criteria: 1,190 fans to go"), mem())
    assert not p.needs_fan_check(g, turn_state(goal_turns_left=far, goal_criteria="1,190 fans to go"), mem())
    assert not p.needs_fan_check(g, turn_state(goal_turns_left=near, goal_criteria="Entry criteria met!"), mem())
    assert not p.needs_fan_check(g, turn_state(goal_turns_left=near, goal_criteria=None), mem())  # unread: nothing


def test_entry_fans_take_the_same_pick_as_a_fan_goal() -> None:
    a = row("G3", metres=2000, fans=3100, selected=True)
    b = row("G2", metres=2200, fans=5400, y=789)
    g = race_goal("Arima Kinen", 3)
    pick = planner().fan_choice(g, lst(a, b), to_go=1190)
    assert pick is not None and pick.row == b and pick.rule == FAN_RULE
    assert planner().fan_choice(g, lst(a, b), to_go=0) is None  # met
    assert planner().fan_choice(g, lst(a, b)) is None  # no criteria read: a race goal never races for fans


def test_the_plans_goal_races_and_their_entry_fans() -> None:  # master.mdb need_fan_count (data/sim/races.json)
    from umabot.policy.planner.entry import goal_entries, goal_turn, next_entry

    assert goal_turn("Classic", "Late", "Dec") == 48 and goal_turn("Junior", "Early", "Jan") == 1
    entries = {(e.race, e.turn): e.fans for e in goal_entries(KITASAN)}
    assert entries[("Arima Kinen", 48)] == 25000 and entries[("Kikuka Sho", 44)] == 7500
    e = next_entry(KITASAN, 40)  # St. Lite (42, 1,750), Kikuka (44, 7,500), Arima (48, 25,000): the biggest
    assert e is not None and (e.race, e.turn, e.fans) == ("Arima Kinen", 48, 25000)
    e = next_entry(KITASAN, 32)  # St. Lite and Kikuka in reach, Arima not yet
    assert e is not None and (e.race, e.turn) == ("Kikuka Sho", 44)
    assert next_entry(KITASAN, 48, lookahead=2) is None


def test_an_entry_requirement_ahead_needs_a_fan_check_until_the_fans_are_seen() -> None:
    p = planner()
    g = race_goal("Kikuka Sho", 3)
    st = turn_state(turn=40, goal_turns_left=4)  # Arima (turn 48, 25,000 fans) within the lookahead
    assert p.needs_fan_check(g, st, mem(fans=9000))
    assert not p.needs_fan_check(g, st, mem(fans=26000))
    # St. Lite (42) and Kikuka (44) pay at least their 3rd-place fans (1,350 + 3,000) before Arima: 25,000 - 9,000 -
    # 4,350 = 11,650 short, four races at 3,000; six free turns (40, 41, 43, 45-47) are four plus the margin: due
    assert p.entry_short(40, 9000) == 11650 and p.entry_short(40, 26000) == 0


def test_entry_fans_wait_while_the_free_turns_leave_room() -> None:
    # live 2026-11-16: from turn 36 the bot raced 4 times for Arima's 25,000 and had 39,305 fans by turn 43 (the goal
    # races in between paid); the training lost left it short at Tenno Sho (Spring). Ten free turns from 36: not yet.
    p = planner()
    assert p.entry_short(36, 8851) == 0
    assert p.entry_short(45, 17000) == 25000 - 17000  # after Kikuka: 3 free turns (45-47) for 3 races + 2: due
    g = race_goal("St. Lite Kinen", 3)
    assert not p.needs_fan_check(g, turn_state(turn=36, goal_turns_left=6), mem(fans=8851))


def test_no_turn_before_the_debut_counts_for_entry_fans() -> None:
    # live 2026-11-16: from turn 11 (Pre-Debut) a future goal's entry fans looked due; before the debut nothing can
    # be raced but the debut itself, so those turns are not free turns
    from umabot.policy.planner.entry import FIRST_FREE_TURN, entry_due

    assert FIRST_FREE_TURN == 13
    p = planner()
    # turns 11 and 12 add no free turns: what is due from 11 is at least what is due from 13
    assert entry_due(p.plan, 11, 0) >= entry_due(p.plan, 13, 0)
