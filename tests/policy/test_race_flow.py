"""Races and goals through the career policy (M4.1 Task 11): the goal is parsed into memory, a fan goal sends the bot to
the race list, goal races are entered only when the list's selected race is the goal, and the race's screens are
walked. The unit tests drive `CareerPolicy` with fake readers (as test_turn_flow does) and the real graph."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from tests.policy.states import turn_state
from tests.policy.test_turn_flow import GRAPH, PLAN, READS, dialog, obs
from tests.supervisor.test_bot import WALL0
from umabot.core.config import CareerConfig
from umabot.core.state import Goal, RaceListRead, RaceRow, TurnState, distance_class
from umabot.device.port import Frame
from umabot.navigation.navigator import PauseRequested
from umabot.perception.classify.screens import Screen
from umabot.perception.readers.base import Unsure
from umabot.policy.career import CareerPolicy
from umabot.policy.flows.base import TurnScratch
from umabot.policy.memory import CareerMemory, MemoryStore
from umabot.policy.planner.retry import RetryOffer, parse_offer
from umabot.policy.readers import CareerReaders
from umabot.policy.scenarios import load_scenario
from umabot.supervisor.bot import BotContext, Cancel, Confirm, Do, Hold
from umabot.telemetry.rundb import RunDb

DERBY = Goal(kind="race", race="Japanese Derby", place=5, fans=None)


@pytest.fixture
def db(tmp_path: Path) -> RunDb:
    return RunDb(tmp_path / "umabot.sqlite", clock=lambda: WALL0)


def row(grade: str = "G2", metres: int = 2200, fans: int = 5400, **kw: object) -> RaceRow:
    base: dict[str, object] = {
        "grade": grade,
        "surface": "turf",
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


# golden-b 51f5615aca40: the Kyoto Shimbun Hai selected, the NHK Mile Cup under it
KYOTO = lst(row(selected=True), row("G1", 1600, 10500, y=789), fans=33639, name="Kyoto Shimbun Hai")
G1_MILE = row("G1", 1600, 10500, selected=True)  # Kitasan: Mile C, not fit
G3_MEDIUM = row("G3", 2000, 3100, y=789)  # Medium A, fit


def unsure_list(f: Frame) -> RaceListRead:
    raise Unsure("race_list", "unreadable")


def policy(
    tmp_path: Path,
    db: RunDb,
    race_list: Callable[[Frame], RaceListRead] = unsure_list,
    has: Callable[[Frame, str], bool] = lambda f, n: False,
    state: TurnState | None = None,
    goal: Callable[[str], Goal] | None = None,
    race_name: Callable[[Frame], str] | None = None,
    try_again: Callable[[Frame], RetryOffer | None] | None = None,
) -> CareerPolicy:
    extra: dict[str, object] = {}
    if try_again is not None:
        extra["try_again"] = try_again
    if goal is not None:
        extra["goal"] = goal
    if race_name is not None:
        extra["race_name"] = race_name
    readers = CareerReaders(
        turn_state=lambda f: state or turn_state(),
        facility=lambda f, expect: READS[expect or "speed"],
        has=has,
        race_list=race_list,
        **extra,  # type: ignore[arg-type]
    )
    return CareerPolicy(
        load_scenario("grand_concert"), PLAN, readers, db, CareerConfig(), GRAPH, tmp_path / "run", log=lambda s: None
    )


def remember(db: RunDb, career: str, **changes: object) -> None:
    store = MemoryStore(db, career)
    store.open(PLAN.card, "grand_concert")
    store.update(**changes)


def memory(db: RunDb, career: str) -> CareerMemory:
    return MemoryStore(db, career).open(PLAN.card, "grand_concert")


def ctx(career: str, turn: int | None = 8, state: TurnState | None = None, opened: str | None = None) -> BotContext:
    return BotContext(career, turn, None, opened, state=state)


def fans_state(n: int = 5000, left: int = 4) -> TurnState:
    return turn_state(goal_text=f"Earn {n} fans", goal_turns_left=left)


# --- the goal on the turn screen ----------------------------------------------------------------------------------


def test_goal_parsed_into_memory(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = policy(tmp_path, db)
    s = turn_state(goal_text="Place top 5 in Japanese Derby", goal_turns_left=30)
    assert p.next(obs(Screen.CAREER_TURN), ctx(career, 8, s)) == Do("open_training")
    assert memory(db, career).goal == DERBY


def test_no_fan_check_while_the_races_button_is_locked(tmp_path: Path, db: RunDb) -> None:
    # live 2026-11-16 Maruzensky turn 11 (Pre-Debut): a fan check opened Races, locked before the debut; the run paused
    career = db.open_career()
    p = policy(tmp_path, db, has=lambda f, n: n == "lock_races")
    assert p.next(obs(Screen.CAREER_TURN), ctx(career, 8, fans_state(5000, left=4))) == Do("open_training")


def test_an_empty_race_list_is_backed_out_of(tmp_path: Path, db: RunDb) -> None:
    # live 2026-11-16 Maruzensky turn 13: "There are no races to compete in." read as an unreadable list: paused
    career = db.open_career()
    remember(db, career, goal=Goal(kind="fans", race=None, place=None, fans=5000))
    p = policy(tmp_path, db, has=lambda f, n: n == "no_races_text")
    assert p.next(obs(Screen.RACE_LIST), ctx(career, 13)) == Do("back_races")
    assert db.decisions(career)[-1].chosen == "back"


def test_unknown_goal_text_pauses(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = policy(tmp_path, db)
    with pytest.raises(PauseRequested, match="goal"):
        p.next(obs(Screen.CAREER_TURN), ctx(career, 8, turn_state(goal_text="Collect 3 shiny horseshoes")))
    assert memory(db, career).goal is None


def test_fan_check_once_per_turn(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = policy(tmp_path, db)
    s = fans_state(5000, left=4)
    assert p.next(obs(Screen.CAREER_TURN), ctx(career, 8, s)) == Do("open_races")
    last = db.decisions(career)[-1]
    assert (last.chosen, last.layer, last.rules) == ("fan_check", "gate", ["GC-RACE-02"])
    assert p.next(obs(Screen.CAREER_TURN), ctx(career, 8, s)) == Do(
        "open_training"
    )  # back from the list: scan as usual
    assert p.next(obs(Screen.CAREER_TURN), ctx(career, 9, fans_state(5000, left=3))) == Do("open_races")  # a new turn


def test_no_fan_check_far_from_the_deadline_or_once_met(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = policy(tmp_path, db)
    assert p.next(obs(Screen.CAREER_TURN), ctx(career, 8, fans_state(5000, left=20))) == Do("open_training")
    remember(db, career, goal_met="fans:5000")
    p2 = policy(tmp_path, db)
    assert p2.next(obs(Screen.CAREER_TURN), ctx(career, 9, fans_state(5000, left=3))) == Do("open_training")


# --- the race list: goal races ---------------------------------------------------------------------------------------


def test_goal_race_mismatch_pauses_without_entering(tmp_path: Path, db: RunDb) -> None:  # Review Focus 3
    career = db.open_career()
    remember(db, career, goal=DERBY)
    one = lst(row(selected=True), fans=33639, name="Kyoto Shimbun Hai")  # one row, and it is not the Derby
    p = policy(tmp_path, db, race_list=lambda f: one)
    with pytest.raises(PauseRequested, match="not on the race list"):
        p.next(obs(Screen.RACE_LIST), ctx(career))
    assert db.decisions(career) == []  # nothing decided, nothing sent


NHK = lst(row(), row("G1", 1600, 10500, selected=True, y=789), fans=33639, name="NHK Mile Cup")  # KYOTO, row 2 tapped


def test_goal_race_looked_for_by_name_on_the_other_row(tmp_path: Path, db: RunDb) -> None:
    # old UmaBot choose_race: the goal race by the goal line's name. Rows carry no name here, so the other row is
    # selected and its banner read; still not the goal -> pause, never enter (Review Focus 3)
    career = db.open_career()
    remember(db, career, goal=DERBY)
    reads = iter([KYOTO, NHK])
    p = policy(tmp_path, db, race_list=lambda f: next(reads))
    assert p.next(obs(Screen.RACE_LIST), ctx(career)) == Do("race_row_2")
    last = db.decisions(career)[-1]
    assert (last.chosen, last.layer, last.rules) == ("race_row_2", "gate", ["M4-GOAL-RACE"])
    with pytest.raises(PauseRequested, match="not on the race list"):
        p.next(obs(Screen.RACE_LIST), ctx(career))
    assert all(d.chosen != "race" for d in db.decisions(career))


def test_goal_race_found_by_name_on_the_other_row_is_entered(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    remember(db, career, goal=Goal(kind="race", race="NHK Mile Cup", place=3, fans=None))
    reads = iter([KYOTO, NHK])
    p = policy(tmp_path, db, race_list=lambda f: next(reads))
    assert p.next(obs(Screen.RACE_LIST), ctx(career)) == Do("race_row_2")
    assert p.next(obs(Screen.RACE_LIST), ctx(career)) == Do("enter_race")
    last = db.decisions(career)[-1]
    assert (last.chosen, last.rules) == ("race", ["M4-GOAL-RACE"])
    assert last.inputs["match"] == "name"


def test_goal_race_name_read_from_the_banner_when_no_ribbon(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    remember(db, career, goal=Goal(kind="race", race="Kyoto Shimbun Hai", place=3, fans=None))
    calls: list[int] = []

    def banner(f: Frame) -> str:
        calls.append(1)
        return "Kyoto Shimbun Hai"

    unnamed = lst(row(selected=True), fans=33639)  # the bot's reader leaves the (slow) banner unread
    p = policy(tmp_path, db, race_list=lambda f: unnamed, race_name=banner)
    assert p.next(obs(Screen.RACE_LIST), ctx(career)) == Do("enter_race")
    assert p.next(obs(Screen.RACE_LIST), ctx(career)) == Do("enter_race")  # a repeat frame: the name is remembered
    assert len(calls) == 1


def test_unreadable_banner_waits_then_pauses(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    remember(db, career, goal=DERBY)

    def banner(f: Frame) -> str:
        raise Unsure("race", "no title text found on the banner")

    p = policy(tmp_path, db, race_list=lambda f: lst(row(selected=True)), race_name=banner)
    assert p.next(obs(Screen.RACE_LIST), ctx(career)) == Hold(0.5)
    assert p.next(obs(Screen.RACE_LIST), ctx(career)) == Hold(0.5)
    with pytest.raises(PauseRequested, match="banner"):
        p.next(obs(Screen.RACE_LIST), ctx(career))
    assert db.decisions(career) == []


def test_goal_ribbon_on_the_other_row_is_selected_then_entered(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    remember(db, career, goal=DERBY)
    reads = iter(
        [
            lst(row(selected=True), row("G1", 2400, 20000, goal=True, y=789)),
            lst(row(), row("G1", 2400, 20000, goal=True, selected=True, y=789)),
        ]
    )
    p = policy(tmp_path, db, race_list=lambda f: next(reads))
    assert p.next(obs(Screen.RACE_LIST), ctx(career)) == Do("race_row_2")
    assert p.next(obs(Screen.RACE_LIST), ctx(career)) == Do("enter_race")
    assert db.decisions(career)[-1].inputs["match"] == "ribbon"


def test_two_goal_ribbons_pause(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    remember(db, career, goal=DERBY)
    both = lst(row(selected=True, goal=True), row("G1", 2400, 20000, goal=True, y=789))
    p = policy(tmp_path, db, race_list=lambda f: both)
    with pytest.raises(PauseRequested, match="Goal ribbon"):
        p.next(obs(Screen.RACE_LIST), ctx(career))
    assert db.decisions(career) == []


def test_finale_race_entered_by_its_ex_badge(tmp_path: Path, db: RunDb) -> None:  # dev-d e2fdcafbbcfb
    career = db.open_career()
    remember(db, career, goal=Goal(kind="race", race="URA Finale Qualifier", place=1, fans=None))
    p = policy(tmp_path, db, race_list=lambda f: lst(row("EX", 1600, 7000, selected=True), fans=153567))
    assert p.next(obs(Screen.RACE_LIST), ctx(career)) == Do("enter_race")
    assert db.decisions(career)[-1].inputs["match"] == "finale"


def test_goal_race_with_the_ribbon_is_entered(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    remember(db, career, goal=DERBY)
    read = lst(row("G1", 2400, 20000, selected=True, goal=True), fans=40942)
    p = policy(tmp_path, db, race_list=lambda f: read)
    assert p.next(obs(Screen.RACE_LIST), ctx(career)) == Do("enter_race")
    assert db.decisions(career)[-1].chosen == "race"


def test_goal_race_with_the_name_is_entered(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    remember(db, career, goal=Goal(kind="race", race="Kyoto Shimbun Hai", place=3, fans=None))
    p = policy(tmp_path, db, race_list=lambda f: KYOTO)
    assert p.next(obs(Screen.RACE_LIST), ctx(career)) == Do("enter_race")


def test_race_list_after_confirmed_entry_waits_not_reenters(tmp_path: Path, db: RunDb) -> None:  # Review Focus 1
    career = db.open_career()
    remember(db, career, goal=DERBY)
    p = policy(tmp_path, db, race_list=unsure_list)  # the list is not even read
    p._scratch = TurnScratch(turn=8, race_entered=True)
    assert p.next(obs(Screen.RACE_LIST), ctx(career, 8)) == Do("race_start_wait")


def test_no_goal_known_pauses(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = policy(tmp_path, db, race_list=lambda f: KYOTO)
    with pytest.raises(PauseRequested, match="goal"):
        p.next(obs(Screen.RACE_LIST), ctx(career))


def test_unreadable_list_waits_then_pauses(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    remember(db, career, goal=DERBY)
    p = policy(tmp_path, db)
    assert p.next(obs(Screen.RACE_LIST), ctx(career)) == Hold(0.5)
    assert p.next(obs(Screen.RACE_LIST), ctx(career)) == Hold(0.5)
    with pytest.raises(PauseRequested, match="race list"):
        p.next(obs(Screen.RACE_LIST), ctx(career))


# --- the race list: fan goals -----------------------------------------------------------------------------------------


def test_fans_met_needs_no_race(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    remember(db, career, goal=Goal(kind="fans", race=None, place=None, fans=5000))
    p = policy(tmp_path, db, race_list=lambda f: lst(G1_MILE, fans=5200))
    assert p.next(obs(Screen.RACE_LIST), ctx(career)) == Do("back_races")
    m = memory(db, career)
    assert (m.fans, m.goal_met) == (5200, "fans:5000")
    assert db.decisions(career)[-1].rules == ["GC-RACE-02"]


def test_fan_race_is_selected_then_entered(tmp_path: Path, db: RunDb) -> None:  # Kitasan: Mile C, Medium A
    career = db.open_career()
    remember(db, career, goal=Goal(kind="fans", race=None, place=None, fans=5000))
    p = policy(tmp_path, db, race_list=lambda f: lst(G1_MILE, G3_MEDIUM, fans=1200))
    assert p.next(obs(Screen.RACE_LIST), ctx(career)) == Do("race_row_2")  # the G3 on row 2, not the selected G1
    assert db.decisions(career)[-1].rules == ["GC-RACE-02"]
    fit = lst(
        G1_MILE.model_copy(update={"selected": False}), G3_MEDIUM.model_copy(update={"selected": True}), fans=1200
    )
    p2 = policy(tmp_path, db, race_list=lambda f: fit)
    assert p2.next(obs(Screen.RACE_LIST), ctx(career)) == Do("enter_race")
    assert memory(db, career).fans == 1200


def test_fan_race_fallback_rule_is_logged(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    remember(db, career, goal=Goal(kind="fans", race=None, place=None, fans=30000))
    p = policy(tmp_path, db, race_list=lambda f: lst(G1_MILE, fans=1200))  # nothing fits: the G1 anyway
    assert p.next(obs(Screen.RACE_LIST), ctx(career)) == Do("enter_race")
    assert db.decisions(career)[-1].rules == ["GC-RACE-02-fallback"]


def test_a_row_tap_that_does_not_select_pauses(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    remember(db, career, goal=Goal(kind="fans", race=None, place=None, fans=5000))
    p = policy(tmp_path, db, race_list=lambda f: lst(G1_MILE, G3_MEDIUM, fans=1200))
    assert p.next(obs(Screen.RACE_LIST), ctx(career)) == Do("race_row_2")
    assert p.next(obs(Screen.RACE_LIST), ctx(career)) == Do("race_row_2")
    with pytest.raises(PauseRequested, match="race_row_2"):
        p.next(obs(Screen.RACE_LIST), ctx(career))


# --- the entry dialog and the race's screens --------------------------------------------------------------------------


def test_race_entry_confirms_only_the_entry_it_opened(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = policy(tmp_path, db)
    assert p.next(obs(Screen.DIALOG, dialog("race_entry")), ctx(career, 8)) == Cancel()  # nobody asked for it
    assert memory(db, career).races_run == 0
    assert p.next(obs(Screen.DIALOG, dialog("race_entry")), ctx(career, 8, opened="race_entry")) == Confirm()
    assert memory(db, career).races_run == 1
    assert p._scratch is not None and p._scratch.race_entered
    assert p.next(obs(Screen.DIALOG, dialog("race_entry")), ctx(career, 8, opened="race_entry")) == Confirm()
    assert memory(db, career).races_run == 1  # a repeated confirm doesn't count the race twice


def test_race_screens(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = policy(tmp_path, db)
    assert p.next(obs(Screen.RACE_DAY), ctx(career)) == Do("race_day")
    assert p.next(obs(Screen.PADDOCK), ctx(career)) == Do("view_results")
    assert p.next(obs(Screen.RACE_PLACING), ctx(career)) == Do("tap_placing")


def test_a_locked_view_results_is_never_tapped_the_race_is_watched(tmp_path: Path, db: RunDb) -> None:
    # Live 2026-11-14, turn 25, G3 Shinzan Kinen: View Results locked (no trophy yet); a tap opened Unlock Requirements
    career = db.open_career()
    locked = policy(tmp_path, db, has=lambda f, n: n == "lock_view_results")
    assert locked.next(obs(Screen.PADDOCK), ctx(career)) == Do("watch_race")
    assert policy(tmp_path, db).next(obs(Screen.PADDOCK), ctx(career)) == Do("view_results")


def test_the_race_playback_dialog_is_confirmed_only_when_this_run_opened_it(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = policy(tmp_path, db)
    assert p.next(obs(Screen.DIALOG, dialog("race_playback")), ctx(career, opened="race_playback")) == Confirm()
    assert p.next(obs(Screen.DIALOG, dialog("race_playback")), ctx(career)) == Cancel()
    assert p.next(obs(Screen.DIALOG, dialog("race_playback")), ctx(career, opened="race_entry")) == Cancel()
    assert memory(db, career).races_run == 0  # watching is not another race


def test_the_watched_race_screens(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    assert policy(tmp_path, db).next(obs(Screen.RACE_LINEUP), ctx(career)) == Do("start_race")
    skip = policy(tmp_path, db, has=lambda f, n: n == "race_skip")
    assert skip.next(obs(Screen.RACE_VIEW), ctx(career)) == Do("race_skip")
    hidden = policy(tmp_path, db)  # the gate opening, or a skip playing: no skip button to tap
    step = hidden.next(obs(Screen.RACE_VIEW), ctx(career))
    assert isinstance(step, Hold) and 0 < step.seconds <= 1


def test_result_next_picks_the_present_button(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    chibi = policy(tmp_path, db, has=lambda f, n: n == "next_chibi")
    assert chibi.next(obs(Screen.RESULT), ctx(career)) == Do("result_next_chibi")
    plain = policy(tmp_path, db, has=lambda f, n: n == "next_button")
    assert plain.next(obs(Screen.RESULT), ctx(career)) == Do("result_next")
    with pytest.raises(PauseRequested, match="none of"):
        policy(tmp_path, db).next(obs(Screen.RESULT), ctx(career))


def test_race_day_after_an_entry_pauses(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = policy(tmp_path, db)
    p._scratch = TurnScratch(turn=8, race_entered=True)
    with pytest.raises(PauseRequested, match="race day"):  # a race day after an entry: the entry did not start the race
        p.next(obs(Screen.RACE_DAY), ctx(career, 8))


def test_a_race_day_straight_after_a_finished_race_is_a_new_turn(tmp_path: Path, db: RunDb) -> None:
    # live 2026-11-16: turn 41's fan race, its result and an event, then turn 42's goal race day (St. Lite Kinen)
    # with no turn screen between: the turn read stays 41, but the finished race's entry must not stand on it.
    career = db.open_career()
    p = policy(tmp_path, db, has=lambda f, n: n == "next_chibi")
    p._scratch = TurnScratch(turn=41, race_entered=True, race_backouts=1)
    assert p.next(obs(Screen.RESULT), ctx(career, 41)) == Do("result_next_chibi")
    assert p.next(obs(Screen.RACE_DAY), ctx(career, 41)) == Do("race_day")
    assert p._scratch is not None and not p._scratch.race_entered and p._scratch.race_backouts == 0


def test_a_race_day_after_another_turns_event_is_a_new_turn(tmp_path: Path, db: RunDb) -> None:
    # live 2026-11-16: turn 43 looked at the list for fans, rested, an event, then turn 44's Kikuka Sho race day; the
    # stale fan check read that list as a fan check and backed out of a mandatory race
    career = db.open_career()
    p = policy(tmp_path, db)
    p._scratch = TurnScratch(turn=43, fan_checked=True, race_backouts=1)
    p._last_plain = Screen.EVENT_DIALOGUE
    assert p.next(obs(Screen.RACE_DAY), ctx(career, 43)) == Do("race_day")
    assert p._scratch is not None and not p._scratch.fan_checked and p._scratch.race_backouts == 0


def test_a_race_list_straight_after_an_event_is_a_new_turn(tmp_path: Path, db: RunDb) -> None:
    # soak 2026-11-18 turn 41 (Kitasan): the turn's fan check backed out of the list, then the training's event (the
    # Reporter's Appraisal) led straight to turn 42's goal race list (St. Lite Kinen) with no turn screen and no race
    # day screen between. The stale fan check backed out again and paused as a loop.
    career = db.open_career()
    remember(db, career, goal=DERBY)
    read = lst(row("G2", 2200, 5400, selected=True, goal=True), fans=23509)
    p = policy(tmp_path, db, race_list=lambda f: read)
    p._scratch = TurnScratch(turn=41, fan_checked=True, race_backouts=1)
    p._last_plain = Screen.EVENT_DIALOGUE
    assert p.next(obs(Screen.RACE_LIST), ctx(career, 41)) == Do("enter_race")


def test_a_race_list_opened_from_the_turn_screen_is_the_same_turn(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    remember(db, career, goal=Goal(kind="fans", race=None, place=None, fans=5000))
    read = lst(row("G2", 2200, 5400, selected=True), fans=23509)
    p = policy(tmp_path, db, race_list=lambda f: read)
    p._scratch = TurnScratch(turn=41, fan_checked=True, race_backouts=1)
    p._last_plain = Screen.CAREER_TURN
    with pytest.raises(PauseRequested, match="backed out"):
        p.next(obs(Screen.RACE_LIST), ctx(career, 41))


def test_a_race_day_after_a_game_restart_enters_again(tmp_path: Path, db: RunDb) -> None:
    # soak 2026-11-18 turn 73 (Maruzensky): a Connection Error right after the entry's confirm, the game restarted
    # and came back on the race day: the entry never started a race, so it is entered again, not paused on.
    career = db.open_career()
    p = policy(tmp_path, db)
    p._scratch = TurnScratch(turn=73, race_entered=True)
    p._last_plain = Screen.RACE_LIST
    recovered = BotContext(career, 73, None, None, recovered="error_dialog:observe")
    assert p.next(obs(Screen.RACE_DAY), recovered) == Do("race_day")
    assert p._scratch is not None and not p._scratch.race_entered


# --- the back-out loop guard (old UmaBot home.py race_backouts) -------------------------------------------------------


def test_race_list_backed_out_twice_in_a_turn_pauses(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    remember(db, career, goal=Goal(kind="fans", race=None, place=None, fans=5000))
    p = policy(tmp_path, db, race_list=lambda f: lst(G1_MILE, fans=5200))
    assert p.next(obs(Screen.RACE_LIST), ctx(career, 8)) == Do("back_races")
    with pytest.raises(PauseRequested, match="backed out"):
        p.next(obs(Screen.RACE_LIST), ctx(career, 8))
    assert p.next(obs(Screen.RACE_LIST), ctx(career, 9)) == Do("back_races")  # a new turn starts afresh


def test_race_day_after_backing_out_pauses(tmp_path: Path, db: RunDb) -> None:
    # a race day's race is mandatory: Back from its list lands on the race day again, which opens the list again
    career = db.open_career()
    remember(db, career, goal=Goal(kind="fans", race=None, place=None, fans=5000))
    p = policy(tmp_path, db, race_list=lambda f: lst(G1_MILE, fans=5200))
    assert p.next(obs(Screen.RACE_DAY), ctx(career, 8)) == Do("race_day")
    assert p.next(obs(Screen.RACE_LIST), ctx(career, 8)) == Do("back_races")
    with pytest.raises(PauseRequested, match="race day"):
        p.next(obs(Screen.RACE_DAY), ctx(career, 8))


# --- the lost-goal-race retry hook (old UmaBot decide/races.py race_result; no real frame of the offer yet) -----------

CLOCK = "Use an Alarm Clock to try again"


def offered(text: str) -> Callable[[Frame], RetryOffer | None]:
    return lambda f: parse_offer(text, try_again=True)


def test_without_the_try_again_template_the_result_goes_on(tmp_path: Path, db: RunDb) -> None:
    # the default reader sees no offer (no template cut yet): the result screen's Next, as before
    career = db.open_career()
    p = policy(tmp_path, db, has=lambda f, n: n == "next_chibi")
    assert p.next(obs(Screen.RESULT), ctx(career)) == Do("result_next_chibi")


def test_a_lost_goal_race_offer_pauses_with_the_retry_decided(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    remember(db, career, goal=DERBY)
    p = policy(tmp_path, db, has=lambda f, n: n == "next_chibi", try_again=offered(CLOCK))
    p._scratch = TurnScratch(turn=8, race_entered=True)
    with pytest.raises(PauseRequested, match=r"retry with an alarm clock.*no verified frame"):
        p.next(obs(Screen.RESULT), ctx(career, 8))
    assert p._scratch.goal_retries == 0  # nothing was tapped


@pytest.mark.parametrize("screen", [Screen.RESULT, Screen.RACE_PLACING])
def test_a_carat_retry_offer_pauses_and_is_never_taken(tmp_path: Path, db: RunDb, screen: Screen) -> None:
    career = db.open_career()
    remember(db, career, goal=DERBY)
    p = policy(tmp_path, db, has=lambda f, n: True, try_again=offered("Purchase an Alarm Clock for 10 Carats?"))
    with pytest.raises(PauseRequested, match="carats"):
        p.next(obs(screen), ctx(career, 8))


def test_an_offer_with_the_outcome_unread_never_goes_on(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = policy(tmp_path, db, has=lambda f, n: True, try_again=offered(""))
    with pytest.raises(PauseRequested, match="outcome is unread"):
        p.next(obs(Screen.RESULT), ctx(career, 8))


# --- the lost-goal-race retry (live 2026-11-16: Kikuka Sho) --------------------------------------------------------


def test_the_try_again_offer_reads_as_an_alarm_clock_retry() -> None:
    import cv2

    from umabot.core.geometry import Rect, Viewport
    from umabot.perception.match.templates import TemplateLibrary
    from umabot.perception.ocr.rapid import Ocr
    from umabot.policy.readers import real_readers

    vp = Viewport(
        client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080)
    )

    root = Path(__file__).resolve().parents[2]
    lib = TemplateLibrary(root / "assets" / "templates")
    readers = real_readers(lib, Ocr())
    img = cv2.imread(str(root / "tests" / "fixtures" / "dialogs" / "goal_failed" / "live-20261116-023533.png"))
    offer = readers.try_again(Frame(image=img, t=1.0, viewport=vp))
    assert offer is not None and offer.try_again and offer.alarm_clock and not offer.mentions_carats


def test_an_opened_try_again_offer_is_confirmed_with_an_alarm_clock_three_times_at_most(
    tmp_path: Path, db: RunDb
) -> None:
    career = db.open_career()
    remember(db, career, goal=DERBY)
    p = policy(tmp_path, db, try_again=offered("Use an alarm clock to give your trainee another chance?"))
    offer = obs(Screen.DIALOG, dialog("goal_failed"))
    for n in (1, 2, 3):
        assert p.next(offer, ctx(career, 8, opened="goal_failed")) == Confirm()
        assert p._scratch is not None and p._scratch.goal_retries == n
    with pytest.raises(PauseRequested, match="retried 3 times"):
        p.next(offer, ctx(career, 8, opened="goal_failed"))


def test_a_try_again_offer_that_names_carats_is_never_confirmed(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    remember(db, career, goal=DERBY)
    p = policy(tmp_path, db, try_again=offered("Purchase an Alarm Clock for 10 Carats?"))
    with pytest.raises(PauseRequested, match="carats"):
        p.next(obs(Screen.DIALOG, dialog("goal_failed")), ctx(career, 8, opened="goal_failed"))


def test_a_race_day_back_from_the_skill_list_is_the_same_race_day(tmp_path: Path, db: RunDb) -> None:
    # cloud review 2026-11-17: race day -> skill list -> back must keep the turn's scratch (backouts, retries)
    career = db.open_career()
    p = policy(tmp_path, db)
    p._scratch = TurnScratch(turn=44, race_backouts=1)
    p._last_plain = Screen.SKILL_LIST
    with pytest.raises(PauseRequested, match="backing out"):
        p.next(obs(Screen.RACE_DAY), ctx(career, 44))


def test_a_retried_goal_race_keeps_its_placing_frame_and_a_decision_line(tmp_path: Path, db: RunDb) -> None:
    """Proposal 2 (Tenno Sho (Spring) 2026-11-16: retried, lost again, no further offer: the career just went on and
    nothing showed why). After a retry, the next placing screen is kept with a decision line, once per retry."""
    career = db.open_career()
    remember(db, career, goal=DERBY)
    p = policy(tmp_path, db, try_again=offered("Use an alarm clock to give your trainee another chance?"))
    assert p.next(obs(Screen.DIALOG, dialog("goal_failed")), ctx(career, 8, opened="goal_failed")) == Confirm()
    no_offer = policy(tmp_path, db)
    no_offer._scratch = p._scratch
    no_offer._last_plain = p._last_plain
    assert no_offer.next(obs(Screen.RACE_PLACING), ctx(career, 8)) == Do("tap_placing")
    assert no_offer.next(obs(Screen.RACE_PLACING), ctx(career, 8)) == Do("tap_placing")  # noted once
    rows = db._db.execute("SELECT chosen, rules_json, inputs_json FROM decisions WHERE turn = 8").fetchall()
    noted = [r for r in rows if "M4-GOAL-RETRY-OUTCOME" in r[1]]
    assert len(noted) == 1 and noted[0][0] == "placing_after_retry"
    assert '"retries": 1' in noted[0][2]
    assert len(list((tmp_path / "run").rglob("*retried_goal_race*.png"))) == 1


def test_a_placing_without_a_retry_is_not_noted(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    remember(db, career, goal=DERBY)
    p = policy(tmp_path, db)
    assert p.next(obs(Screen.RACE_PLACING), ctx(career, 8)) == Do("tap_placing")
    assert not list((tmp_path / "run").rglob("*retried_goal_race*.png"))


def test_the_three_consecutive_races_warning_is_declined_and_the_turn_trains(tmp_path: Path, db: RunDb) -> None:
    # live 2026-11-20: Races after two races in a row opens "Warning: This will put you at 3 consecutive races."
    career = db.open_career()
    p = policy(tmp_path, db)
    s = fans_state(5000, left=4)
    assert p.next(obs(Screen.CAREER_TURN), ctx(career, 8, s)) == Do("open_races")
    assert p.next(obs(Screen.DIALOG, dialog("consecutive_races")), ctx(career, 8, s, opened="consecutive_races")) == (
        Cancel()
    )
    assert p.next(obs(Screen.CAREER_TURN), ctx(career, 8, s)) == Do("open_training")


def test_the_landscape_watched_race_screens(tmp_path: Path, db: RunDb) -> None:
    """Live 2026-11-22 (the laptop): no Race Playback dialog; the runner list and the race come in landscape, with
    their own Race! and skip."""
    career = db.open_career()
    land = policy(tmp_path, db, has=lambda f, n: n == "lineup_race_land")
    assert land.next(obs(Screen.RACE_LINEUP), ctx(career)) == Do("start_race_land")
    skip = policy(tmp_path, db, has=lambda f, n: n == "race_skip_land")
    assert skip.next(obs(Screen.RACE_VIEW), ctx(career)) == Do("race_skip_land")
