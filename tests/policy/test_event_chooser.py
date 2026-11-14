"""The event chooser (M4 Task 10): override, effect score, default."""

from __future__ import annotations

from tests.policy.states import turn_state
from umabot.core.state import STATS, Effect, EventChoice, EventRead, Mood
from umabot.policy.events.chooser import EventChooser, EventOverride, EventWeights
from umabot.policy.scenarios import load_scenario
from umabot.policy.value.rating import RatingTables

RATING = RatingTables.load()
WEIGHTS = EventWeights(
    energy_value=4.0, mood_value=40.0, token_value=1.0, hint_value=15.0, sp_rating=2.0, halve_above=1200
)
STATE = turn_state(turn=8, energy=60)


def chooser(*overrides: EventOverride) -> EventChooser:
    return EventChooser(RATING, WEIGHTS, overrides)


def stat(key: str, amount: int) -> Effect:
    return Effect(kind="stat", key=key, amount=amount)


def choice(i: int, *effects: Effect, label: str | None = None, parsed: bool = True) -> EventChoice:
    return EventChoice(index=i, label=label or f"choice {i}", effects=effects, parsed=parsed)


def ev(*choices: EventChoice, title: str = "An Event") -> EventRead:
    return EventRead(title=title, choices=choices)


def energy(n: int) -> Effect:
    return Effect(kind="energy", key="energy", amount=n)


def test_energy_beats_a_small_stat_when_energy_is_low() -> None:
    e = ev(choice(1, stat("speed", 10)), choice(2, energy(15)))
    pick = chooser().choose(e, turn_state(turn=8, energy=40))
    assert pick.index == 2 and pick.layer == "value"
    assert pick.values[1] == 60.0  # 15 energy x 4.0


def test_energy_counts_only_up_to_100() -> None:
    e = ev(choice(1, energy(30)), choice(2, stat("speed", 5)))
    low = chooser().choose(e, turn_state(turn=8, energy=95))
    assert low.values[0] == 20.0  # only 5 of the 30 fit


def test_energy_loss_counts_down_to_zero() -> None:
    e = ev(choice(1, energy(-20)), choice(2, stat("speed", 5)))
    pick = chooser().choose(e, turn_state(turn=8, energy=60))
    assert pick.values[0] == -80.0 and pick.index == 2


def test_stat_gain_halves_above_the_line() -> None:
    state = turn_state(turn=8, stats=dict.fromkeys(STATS, 1195))
    pick = chooser().choose(ev(choice(1, stat("speed", 10))), state)
    expected = RATING.sst(1195 + 5 + 2) - RATING.sst(1195)  # 5 up to the line, the other 5 count 2 (floor of half)
    assert pick.values == (float(expected),)


def test_sp_mood_and_hint_use_their_weights() -> None:
    e = ev(
        choice(1, Effect(kind="sp", key="sp", amount=20)),
        choice(2, Effect(kind="mood", key="mood", amount=1)),
        choice(3, Effect(kind="hint", key="hint", amount=1)),
    )
    pick = chooser().choose(e, turn_state(turn=8, mood=Mood.GOOD))
    assert pick.values == (40.0, 40.0, 15.0)
    assert pick.index == 1  # a tie takes the lowest index


def test_mood_counts_only_up_to_great() -> None:
    e = ev(choice(1, Effect(kind="mood", key="mood", amount=2)), choice(2, stat("guts", 1)))
    pick = chooser().choose(e, turn_state(turn=8, mood=Mood.GOOD))
    assert pick.values[0] == 40.0


def test_override_by_label() -> None:
    o = EventOverride(title=None, label="No, I think I'm okay.", choice=2, rule="GC-EVENT-07")
    e = ev(choice(1, label="Yes, I'd like to know more."), choice(2, label="No, I think I'm okay."))
    pick = chooser(o).choose(e, STATE)
    assert (pick.index, pick.layer, pick.rules) == (2, "override", ("GC-EVENT-07",))


def test_override_by_title() -> None:
    o = EventOverride(title="Tutorial", label=None, choice=1, rule="X-1")
    pick = chooser(o).choose(ev(choice(1), choice(2, stat("speed", 99)), title="Tutorial"), STATE)
    assert (pick.index, pick.layer) == (1, "override")


def test_override_label_picks_the_choice_it_matches() -> None:
    o = EventOverride(title=None, label="No, I think I'm okay.", choice=1, rule="GC-EVENT-07")
    e = ev(choice(1, label="Yes!"), choice(2, label="No, I think I'm okay."))
    assert chooser(o).choose(e, STATE).index == 2  # the matching label wins over the declared position


def test_unparsed_choice_takes_default() -> None:
    e = ev(choice(1, stat("speed", 10)), choice(2, parsed=False))
    pick = chooser().choose(e, STATE)
    assert (pick.index, pick.layer, pick.rules) == (1, "default", ("EVENT-DEFAULT",))


def test_no_read_or_no_state_takes_default() -> None:
    assert chooser().choose(None, STATE).layer == "default"
    assert chooser().choose(ev(choice(1), choice(2)), None).layer == "default"


def test_the_grand_concert_plugin_supplies_the_tutorial_override() -> None:
    gc = load_scenario("grand_concert")
    c = EventChooser(RATING, gc.event_weights(), gc.event_overrides())
    e = ev(choice(1, label="Yes, I'd like to know more."), choice(2, label="No, I think I'm okay."), title="Tutorial")
    pick = c.choose(e, STATE)
    assert (pick.index, pick.layer, pick.rules) == (2, "override", ("GC-EVENT-07",))
