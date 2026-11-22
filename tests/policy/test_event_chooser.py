"""The event chooser (M4 Task 10): override, effect score, default."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.policy.states import turn_state
from umabot.core.state import STATS, Effect, EventChoice, EventRead, Mood
from umabot.policy.events.chooser import EventChooser, EventOverride, EventWeights
from umabot.policy.events.database import EventDatabase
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


def test_bond_counts_at_its_weight_and_energy_more_when_low() -> None:
    w = WEIGHTS.model_copy(update={"bond_value": 1.2, "low_energy_below": 50, "low_energy_mult": 1.5})
    e = ev(choice(1, Effect(kind="bond", key="Riko", amount=5)), choice(2, energy(10)))
    low = EventChooser(RATING, w, ()).choose(e, turn_state(turn=8, energy=49))
    high = EventChooser(RATING, w, ()).choose(e, turn_state(turn=8, energy=50))
    assert low.values == (6.0, 60.0)  # 5 bond x 1.2; 10 energy x 4.0 x 1.5
    assert high.values == (6.0, 40.0)


# --- the old UmaBot's fixed answers (uma_bot/game/decide/events.py @ 68f5fb9), ported as conditional overrides ------


def gc_chooser(**kw: object) -> EventChooser:
    gc = load_scenario("grand_concert")
    return EventChooser(RATING, gc.event_weights(), gc.event_overrides(), **kw)  # type: ignore[arg-type]


def bare(title: str, n: int) -> EventRead:
    """What the flow builds when the panel can't be read: the title and the rows, no effects."""
    return ev(*(choice(i, parsed=False) for i in range(1, n + 1)), title=title)


def test_new_year_resolutions_takes_energy_unless_nearly_full() -> None:
    e = bare("New Year's Resolutions", 3)
    low = gc_chooser().choose(e, turn_state(turn=25, energy=80))
    high = gc_chooser().choose(e, turn_state(turn=25, energy=81))
    assert (low.index, low.layer, low.rules) == (2, "override", ("M4-EVENT-NEW-YEAR",))
    assert (high.index, high.layer) == (1, "override")  # the stats, never the skill points


def test_new_year_shrine_visit_has_energy_on_top() -> None:
    e = bare("New Year's Shrine Visit", 3)
    assert gc_chooser().choose(e, turn_state(turn=49, energy=50)).index == 1
    assert gc_chooser().choose(e, turn_state(turn=49, energy=95)).index == 2


def test_new_year_without_a_state_takes_the_stats() -> None:
    # the old bot's `energy is not None and energy <= NEW_YEAR_ENERGY_MAX`: unread energy takes the stats option
    assert gc_chooser().choose(bare("New Year's Shrine Visit", 3), None).index == 2


def test_infirmary_events() -> None:
    assert gc_chooser().choose(bare("Get Well Soon!", 2), STATE).index == 2  # a chance of Practice Perfect
    assert gc_chooser().choose(bare("Don't Overdo It!", 2), STATE).index == 1


def test_light_hello_keeps_her_outings() -> None:
    pick = gc_chooser().choose(bare("Embrace Those Emotions!", 2), STATE)
    assert (pick.index, pick.layer, pick.rules) == (1, "override", ("M4-EVENT-LIGHT-HELLO",))


def test_acupuncturist_charm_early_recovery_late() -> None:
    e = bare("Just an Acupuncturist, No Worries!", 5)  # the title's star is not read
    assert gc_chooser().choose(e, turn_state(turn=48)).index == 4
    assert gc_chooser().choose(e, turn_state(turn=49)).index == 2


def test_extra_training_override_is_off_like_the_old_default() -> None:
    gc = load_scenario("grand_concert")
    (o,) = [o for o in gc.event_overrides() if o.title == "Extra Training"]
    assert not o.enabled  # old skip_extra_training defaulted to False
    e = ev(choice(1, energy(-5), stat("speed", 5)), choice(2, energy(5)), title="Extra Training")
    assert gc_chooser().choose(e, STATE).layer == "value"


def test_override_needs_the_choice_count() -> None:
    assert gc_chooser().choose(bare("Get Well Soon!", 3), STATE).layer == "default"


# --- the events database fills a choice the panel couldn't read ------------------------------------------------------

MARUZENSKY = ("[Hot☆Summer Night] Maruzensky", "Maruzensky")


def test_database_scores_an_unread_panel() -> None:
    db = EventDatabase.load()
    e = bare("Let's Cook!", 2)  # Maruzensky: speed +20 | energy +10, guts +10
    pick = gc_chooser(database=db, trainee=MARUZENSKY).choose(e, turn_state(turn=8, energy=40))
    assert pick.layer == "value" and pick.rules == ("EVENT-DATABASE",)
    assert pick.index == 2  # 10 energy at energy 40 and guts +10 beat speed +20 at 100
    assert pick.source == "Let's Cook! (Maruzensky)"


def test_database_fills_only_the_unparsed_choices() -> None:
    db = EventDatabase.load()
    e = ev(choice(1, stat("speed", 99)), choice(2, parsed=False), title="Let's Cook!")
    pick = gc_chooser(database=db, trainee=MARUZENSKY).choose(e, turn_state(turn=8, energy=40))
    assert pick.index == 1  # the panel's +99 speed is what the screen says, not the database's +20


def test_database_miss_is_still_the_default() -> None:
    db = EventDatabase.load()
    pick = gc_chooser(database=db, trainee=MARUZENSKY).choose(bare("No Such Event Here", 2), STATE)
    assert pick.layer == "default"


def test_database_refuses_another_trainees_event() -> None:
    db = EventDatabase.load()
    kitasan = ("[Gilded Shrine to Glory] Kitasan Black", "Kitasan Black")
    assert gc_chooser(database=db, trainee=kitasan).choose(bare("Let's Cook!", 2), STATE).layer == "default"


def test_victory_takes_the_branch_choice() -> None:
    # Live 2026-11-15 (Classic Early Jan): the panel's "Stat gains based on race grade" and "Branch 1/2" lines are not
    # effects the reader knows, so the event fell to the default. Both choices give the same stats and skill chance;
    # energy -15 against -5 or -20 at even odds (-12.5 on average).
    pick = gc_chooser().choose(bare("Victory!", 2), STATE)
    assert (pick.index, pick.layer, pick.rules) == (2, "override", ("M5-EVENT-VICTORY",))


def test_branch_effects_count_by_their_chance() -> None:
    def half(n: int) -> Effect:
        return Effect(kind="energy", key="energy", amount=n, chance=0.5)

    e = ev(choice(1, energy(-15)), choice(2, half(-5), half(-20)))
    assert chooser().choose(e, STATE).index == 2  # -12.5 beats -15


@pytest.mark.parametrize("title", ["Nostalgia Fever", "Eat up the Festival!"])
def test_the_eat_events_take_the_top_choice(title: str) -> None:
    # Soak 2026-11-21 (careers e8ae084cbae1 turns 26 and 70, 713d2b630d58 turn 55): the bottom choice ends with "Become
    # Slow Metabolism" (no Speed from training until cured), a line the panel reader doesn't parse, so the event fell
    # to the default. The top choice (energy +10, SP +5) carries no condition.
    import yaml

    folder = Path(__file__).resolve().parents[2] / "umabot" / "policy" / "scenarios" / "grand_concert"
    raw = yaml.safe_load((folder / "events.yaml").read_text(encoding="utf-8"))
    overrides = [EventOverride.model_validate(o) for o in raw["overrides"]]
    pick = chooser(*overrides).choose(bare(title, 2), STATE)
    assert (pick.index, pick.layer, pick.rules) == (1, "override", ("M5-EVENT-SLOW-METABOLISM",))


def mood(n: int) -> Effect:
    return Effect(kind="mood", key="mood", amount=n)


def test_mood_as_a_multiplier_is_worth_the_gain_on_the_training_still_to_come() -> None:
    """Roadmap R6 (off by default: mood_horizon 0 keeps the flat mood_value): a mood step is worth mood_step_gain of a
    training turn's rating for each of the next mood_horizon turns, fewer when the career ends sooner."""
    w = WEIGHTS.model_copy(update={"mood_horizon": 6, "mood_turn_rating": 200.0, "mood_step_gain": 0.1})
    c = EventChooser(RATING, w, ())
    e = ev(choice(1, mood(1)), choice(2, stat("speed", 1)))
    early = c.choose(e, turn_state(turn=8, mood=Mood.NORMAL))
    assert early.values[0] == pytest.approx(0.1 * 200 * 6)
    late = c.choose(e, turn_state(turn=76, mood=Mood.NORMAL))
    assert late.values[0] == pytest.approx(0.1 * 200 * 2)  # turns 77 and 78 are left
    assert c.choose(e, turn_state(turn=78, mood=Mood.NORMAL)).values[0] == 0.0
    # a step that can't happen (already Great) is worth nothing either way
    assert c.choose(e, turn_state(turn=8, mood=Mood.GREAT)).values[0] == 0.0


def test_the_flat_mood_value_is_the_default() -> None:
    e = ev(choice(1, mood(1)), choice(2, stat("speed", 1)))
    assert chooser().choose(e, turn_state(turn=8, mood=Mood.NORMAL)).values[0] == 40.0
