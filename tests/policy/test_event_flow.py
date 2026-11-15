"""The event flow (M4 Task 10): skip/quick toggles, the effects panel, the chooser's pick and the decision log."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from tests.policy.states import turn_state
from tests.policy.test_turn_flow import GRAPH, PLAN, ctx, obs
from umabot.core.config import CareerConfig
from umabot.core.state import Effect, EventChoice, EventRead, SkipQuick
from umabot.device.port import Frame
from umabot.navigation.graph import Tap
from umabot.perception.classify.screens import Screen
from umabot.perception.readers.base import Unsure
from umabot.policy.career import CareerPolicy
from umabot.policy.flows.event import CHOICE_EDGES
from umabot.policy.memory import MemoryStore
from umabot.policy.readers import CareerReaders
from umabot.policy.scenarios import load_scenario
from umabot.policy.trainees.plan import TraineePlan, load_plans
from umabot.supervisor.bot import Do
from umabot.telemetry.rundb import RunDb

WALL0 = 1_700_000_000.0
MARUZENSKY = next(p for p in load_plans() if p.card == "[Hot☆Summer Night] Maruzensky")


@pytest.fixture
def db(tmp_path: Path) -> RunDb:
    return RunDb(tmp_path / "umabot.sqlite", clock=lambda: WALL0)


def stat(key: str, n: int) -> Effect:
    return Effect(kind="stat", key=key, amount=n)


def two_choices(a: tuple[Effect, ...], b: tuple[Effect, ...], parsed: bool = True) -> EventRead:
    return EventRead(
        title="Let's Cook!",
        choices=(
            EventChoice(index=1, label="soup", effects=a, parsed=parsed),
            EventChoice(index=2, label="stew", effects=b, parsed=parsed),
        ),
    )


COOK = two_choices((stat("speed", 20),), (Effect(kind="energy", key="energy", amount=10), stat("guts", 10)))


def raises(e: Unsure) -> Callable[[Frame], object]:
    def read(f: Frame) -> object:
        raise e

    return read


def make(
    tmp_path: Path,
    db: RunDb,
    event: Callable[[Frame], EventRead] | None = None,
    skip_quick: Callable[[Frame], SkipQuick] | None = None,
    present: frozenset[str] = frozenset({"effects_button"}),
    choice_labels: Callable[[Frame], tuple[str, ...]] | None = None,
    event_title: Callable[[Frame], str] | None = None,
    plan: TraineePlan = PLAN,
) -> CareerPolicy:
    def unused(f: Frame, expect: str | None = None) -> object:
        raise Unsure("unused", "not read here")

    kw: dict[str, object] = {}
    if event is not None:
        kw["event"] = event
    if skip_quick is not None:
        kw["skip_quick"] = skip_quick
    if choice_labels is not None:
        kw["choice_labels"] = choice_labels
    if event_title is not None:
        kw["event_title"] = event_title
    readers = CareerReaders(
        turn_state=unused,  # type: ignore[arg-type]
        facility=unused,  # type: ignore[arg-type]
        has=lambda f, name: name in present,
        **kw,  # type: ignore[arg-type]
    )
    return CareerPolicy(
        load_scenario("grand_concert"), plan, readers, db, CareerConfig(), GRAPH, tmp_path / "run", log=lambda s: None
    )


def anomalies(tmp_path: Path, kind: str) -> list[Path]:
    return sorted((tmp_path / "run" / "anomalies").glob(f"*-{kind}*.png"))


def test_choice_edges_cover_five() -> None:
    assert len(CHOICE_EDGES) == 5
    for e in CHOICE_EDGES:
        assert GRAPH.edge(e).commit  # the choice commits


def test_skip_off_turns_it_on(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = make(tmp_path, db, skip_quick=lambda f: SkipQuick(skip=False, quick=True))
    assert p.next(obs(Screen.EVENT_DIALOGUE), ctx(career, 8)) == Do("event_skip_on")
    assert p.next(obs(Screen.EVENT_DIALOGUE), ctx(career, 8)) == Do("event_skip_on")  # off -> x1 -> x2
    # tapped twice this turn: if it is still off, move on instead of tapping again
    assert p.next(obs(Screen.EVENT_DIALOGUE), ctx(career, 8)) == Do("advance_event")


def test_quick_is_never_tapped(tmp_path: Path, db: RunDb) -> None:
    # live 2026-11-14 (Task 13): only Quick's greyed look was ever recorded, so the reader can't tell on from off; a tap
    # on it ended the event at once and the edge timed out into a game restart. Quick stays as the owner set it.
    career = db.open_career()
    p = make(tmp_path, db, skip_quick=lambda f: SkipQuick(skip=True, quick=False, skip_x2=True))
    assert p.next(obs(Screen.EVENT_DIALOGUE), ctx(career, 8)) == Do("advance_event")


def test_both_on_advances(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = make(tmp_path, db, skip_quick=lambda f: SkipQuick(skip=True, quick=True, skip_x2=True))
    assert p.next(obs(Screen.EVENT_DIALOGUE), ctx(career, 8)) == Do("advance_event")


def test_unreadable_toggles_advance(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = make(tmp_path, db, skip_quick=raises(Unsure("skip_quick")))  # type: ignore[arg-type]
    assert p.next(obs(Screen.EVENT_DIALOGUE), ctx(career, 8)) == Do("advance_event")


def test_effect_score_picks_the_choice_and_logs_it(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = make(tmp_path, db, event=lambda f: COOK)
    s = turn_state(turn=8, energy=30)
    p._open(obs(Screen.EVENT_CHOICE), ctx(career, 8, s))
    p._store.update(last_state=s)  # type: ignore[union-attr]
    step = p.next(obs(Screen.EVENT_CHOICE), ctx(career, 8, s))
    row = db.decisions(career)[-1]
    assert step == Do(CHOICE_EDGES[1])  # energy 10 + guts 10 beats speed 20 at 30% energy
    assert (row.layer, row.chosen, row.screen) == ("value", "choice:2", "event_choice")
    assert row.inputs["title"] == "Let's Cook!"


def test_panel_not_shown_taps_effects_once_per_turn(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = make(tmp_path, db, event=raises(Unsure("panel")))  # type: ignore[arg-type]
    assert p.next(obs(Screen.EVENT_CHOICE), ctx(career, 8)) == Do("show_effects")
    # still no panel after the tap: choose by default, never tap Effects again this turn
    assert p.next(obs(Screen.EVENT_CHOICE), ctx(career, 8)) == Do("choose_top")
    assert db.decisions(career)[-1].layer == "default"


def test_no_effects_button_chooses_without_the_panel(tmp_path: Path, db: RunDb) -> None:
    # live 2026-11-14 (Task 13): a main-scenario event (the Grand Concert tutorial) has no Effects button; tapping it
    # was a no_target error that sent recovery home, where there is no way from an event choice
    career = db.open_career()
    p = make(tmp_path, db, event=raises(Unsure("panel")), present=frozenset())  # type: ignore[arg-type]
    assert p.next(obs(Screen.EVENT_CHOICE), ctx(career, 8)) == Do("choose_top")


def test_show_effects_only_once_per_turn(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = make(tmp_path, db, event=raises(Unsure("panel")))  # type: ignore[arg-type]
    first = p.next(obs(Screen.EVENT_CHOICE), ctx(career, 8))
    second = p.next(obs(Screen.EVENT_CHOICE), ctx(career, 8))
    third = p.next(obs(Screen.EVENT_CHOICE), ctx(career, 9))  # the next turn may tap it again
    assert (first, second, third) == (Do("show_effects"), Do("choose_top"), Do("show_effects"))


def test_panel_rows_mismatch_takes_top_default(tmp_path: Path, db: RunDb) -> None:  # Review Focus 2
    career = db.open_career()
    p = make(tmp_path, db, event=raises(Unsure("choices")))  # type: ignore[arg-type]
    step = p.next(obs(Screen.EVENT_CHOICE), ctx(career, 8))
    assert step == Do("choose_top")
    assert db.decisions(career)[-1].layer == "default"
    assert anomalies(tmp_path, "event_default")
    assert MemoryStore(db, career).open(PLAN.card, "grand_concert").event_defaults == 1


def test_unparsed_choice_takes_default_with_frame(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = make(tmp_path, db, event=lambda f: two_choices((stat("speed", 20),), (), parsed=False))
    s = turn_state(turn=8)
    p._open(obs(Screen.EVENT_CHOICE), ctx(career, 8, s))
    p._store.update(last_state=s)  # type: ignore[union-attr]
    assert p.next(obs(Screen.EVENT_CHOICE), ctx(career, 8, s)) == Do("choose_top")
    assert anomalies(tmp_path, "event_default")


def test_no_state_in_memory_takes_default(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = make(tmp_path, db, event=lambda f: COOK)
    assert p.next(obs(Screen.EVENT_CHOICE), ctx(career, 8)) == Do("choose_top")
    assert db.decisions(career)[-1].layer == "default"


def test_override_picks_by_label(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    tutorial = EventRead(
        title="Tutorial",
        choices=(
            EventChoice(index=1, label="Yes, I'd like to know more.", effects=(), parsed=True),
            EventChoice(index=2, label="No, I think I'm okay.", effects=(), parsed=True),
        ),
    )
    p = make(tmp_path, db, event=lambda f: tutorial)
    assert p.next(obs(Screen.EVENT_CHOICE), ctx(career, 8)) == Do("choose_2")
    row = db.decisions(career)[-1]
    assert (row.layer, row.rules) == ("override", ["GC-EVENT-07"])


def test_a_repeated_unread_choice_takes_the_last_option(tmp_path: Path, db: RunDb) -> None:
    # live 2026-11-14 (Task 13): the Grand Concert tutorial is a menu ("The Grand Concert", ..., "That's all, thank
    # you.") that comes back after each topic. The top default replayed a topic for 5 hours; the last row ends it.
    career = db.open_career()
    p = make(tmp_path, db, event=raises(Unsure("panel")), present=frozenset())  # type: ignore[arg-type]
    # Then "Are you sure?" with "Yep!" on top and "On second thought..." last (live: the last row looped again), so
    # repeats alternate: a topic, "That's all", "Yep!".
    steps = [p.next(obs(Screen.EVENT_CHOICE), ctx(career, 8)) for _ in range(4)]
    assert steps == [Do("choose_top"), Do("choose_last"), Do("choose_top"), Do("choose_last")]
    assert db.decisions(career)[-1].chosen == "choice:last"
    assert p.next(obs(Screen.EVENT_CHOICE), ctx(career, 9)) == Do("choose_top")  # a new turn starts over


def test_choose_last_taps_the_bottom_row() -> None:
    e = GRAPH.edge("choose_last")
    assert e.commit and e.action == Tap(template="choice_row", pick="bottom")


def test_an_unread_menu_is_answered_by_its_words(tmp_path: Path, db: RunDb) -> None:
    # live 2026-11-14: no Effects panel on the tutorial; the row labels say which choice leaves
    career = db.open_career()
    labels = iter([("Yes, I'd like to know more.", "No, I think I'm okay."), ("Yep!", "On second thought...")])
    p = make(tmp_path, db, event=raises(Unsure("panel")), present=frozenset(), choice_labels=lambda f: next(labels))  # type: ignore[arg-type]
    assert p.next(obs(Screen.EVENT_CHOICE), ctx(career, 8)) == Do("choose_2")
    assert p.next(obs(Screen.EVENT_CHOICE), ctx(career, 8)) == Do("choose_top")
    row = db.decisions(career)[-1]
    assert (row.layer, row.chosen, row.rules) == ("override", "choice:1", ["menu_confirm"])
    assert not anomalies(tmp_path, "event_default")  # a rule, not a default


def test_an_unread_panel_is_answered_from_the_title_and_rows(tmp_path: Path, db: RunDb) -> None:
    # the old UmaBot's fixed answers need only the title: Light Hello's "Embrace Those Emotions!" keeps her outings
    career = db.open_career()
    p = make(
        tmp_path,
        db,
        event=raises(Unsure("moving")),  # type: ignore[arg-type]
        choice_labels=lambda f: ("I'd be glad to!", "Sorry, I'm a little strapped for time..."),
        event_title=lambda f: "Embrace Those Emotions!",
    )
    assert p.next(obs(Screen.EVENT_CHOICE), ctx(career, 8)) == Do("choose_top")
    row = db.decisions(career)[-1]
    assert (row.layer, row.rules) == ("override", ["M4-EVENT-LIGHT-HELLO"])
    assert not anomalies(tmp_path, "event_default")


def test_an_unread_panel_is_scored_from_the_database(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = make(
        tmp_path,
        db,
        event=raises(Unsure("moving")),  # type: ignore[arg-type]
        choice_labels=lambda f: ("A filling soup", "A slow-cooked stew"),
        event_title=lambda f: "Let's Cook!",
        plan=MARUZENSKY,
    )
    s = turn_state(turn=8, energy=30)
    p._open(obs(Screen.EVENT_CHOICE), ctx(career, 8, s))
    p._store.update(last_state=s)  # type: ignore[union-attr]
    assert p.next(obs(Screen.EVENT_CHOICE), ctx(career, 8, s)) == Do("choose_2")  # energy +10, guts +10 at 30%
    row = db.decisions(career)[-1]
    assert (row.layer, row.rules, row.inputs["database"]) == ("value", ["EVENT-DATABASE"], "Let's Cook! (Maruzensky)")
    assert not anomalies(tmp_path, "event_default")


def test_skip_on_but_not_x2_taps_up_to_x2_twice_at_most(tmp_path: Path, db: RunDb) -> None:
    # the owner's old UmaBot (decide/dialogs.py): x2 skips whole events, ~80% of a career's clicks were story taps
    career = db.open_career()
    p = make(tmp_path, db, skip_quick=lambda f: SkipQuick(skip=True, quick=False, skip_x2=False))
    steps = [p.next(obs(Screen.EVENT_DIALOGUE), ctx(career, 8)) for _ in range(3)]
    assert steps == [Do("event_skip_on"), Do("event_skip_on"), Do("advance_event")]


def test_skip_x2_advances(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = make(tmp_path, db, skip_quick=lambda f: SkipQuick(skip=True, quick=False, skip_x2=True))
    assert p.next(obs(Screen.EVENT_DIALOGUE), ctx(career, 8)) == Do("advance_event")
