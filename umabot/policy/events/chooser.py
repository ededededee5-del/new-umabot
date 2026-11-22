"""The event chooser (M4 spec 4.4, plan Task 10): an override, else the best effect score, else the top choice.

The score is the current-stat form (plan ruling 15): stat gains through the rating table (halved above the line),
energy up to the bar's end (more when energy is low), skill points, mood steps, tokens, hint levels and bond at their
weights. Performance points are not valued yet (M4.3).

The effects come from the side panel. A choice the panel couldn't give (not shown, still sliding, a line not
understood) takes its outcomes from the events database (data/events.json, `database.py`) when the event's title and
choice count match one event in the trainee's scope (rule EVENT-DATABASE). Otherwise the event never scores: it takes
the top choice and says so (`default`, rule EVENT-DEFAULT), so the caller can save the frame.

Overrides fix a choice by title or label. The old UmaBot's fixed answers (uma_ref/own/umabot @ 68f5fb9,
uma_bot/game/decide/events.py `choose_event`) are overrides with conditions: the number of choices on screen, an
energy ceiling, a turn range (events.yaml).
"""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict
from rapidfuzz import fuzz

from umabot.core.state import Effect, EventRead, Mood, TurnState
from umabot.policy.events.database import DbMatch, EventDatabase, norm
from umabot.policy.scenarios.kb import TokensConfig
from umabot.policy.value.rating import RatingTables
from umabot.policy.value.tokens import token_value
from umabot.telemetry.rundb import Layer

OVERRIDE_MATCH = 90  # rapidfuzz ratio (0..100) of an override's title or label to what the screen shows
DEFAULT_RULE = "EVENT-DEFAULT"  # design call 1: the top choice when the effects can't be read
DATABASE_RULE = "EVENT-DATABASE"  # a choice's effects came from the events database
MAX_ENERGY = 100
LAST_TURN = 78  # the career's last turn
MAX_MOOD, MIN_MOOD = int(Mood.GREAT), int(Mood.AWFUL)


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class EventWeights(_Frozen):
    energy_value: float  # rating points per energy percent
    mood_value: float  # rating points per mood step
    token_value: float  # rating points per token
    hint_value: float  # rating points per hint level
    sp_rating: float  # rating points per skill point
    halve_above: int  # stat value above which a gain counts half
    bond_value: float = 0.0  # rating points per bond point
    low_energy_below: int = 0  # percent; below this energy an energy gain counts low_energy_mult times
    low_energy_mult: float = 1.0
    tokens: TokensConfig = TokensConfig()  # KB U1: performance lines valued like training's tokens (off: worth 0)
    last_concert: int = 0  # the scenario's last concert turn (token prices are 0 after it)
    # R6 (roadmap): mood as a multiplier on the training still to come. 0 = the flat mood_value per step (before).
    # Otherwise a step is worth mood_step_gain x mood_turn_rating for each of the next mood_horizon turns left.
    mood_horizon: int = 0
    mood_turn_rating: float = 0.0  # rating points a training turn adds, about
    mood_step_gain: float = 0.1  # the gain one mood step adds to a training (Normal -> Good: +10%)


class EventOverride(_Frozen):
    title: str | None = None
    label: str | None = None
    choice: int  # the choice's position (1 = top), used when only the title matches
    rule: str
    enabled: bool = True
    choices: int | None = None  # the override holds only with this many choices on screen
    energy_max: int | None = None  # ... only at or below this energy (percent)
    turn_min: int | None = None  # ... only from this turn
    turn_max: int | None = None  # ... only up to this turn


class EventPick(_Frozen):
    index: int
    layer: Layer
    rules: tuple[str, ...]
    values: tuple[float, ...] = ()  # one rating value per choice (empty unless scored)
    source: str | None = None  # the database event the unread choices were scored from


def _same(a: str, b: str) -> bool:
    return fuzz.ratio(a.lower().strip(), b.lower().strip()) >= OVERRIDE_MATCH


def _same_title(a: str, b: str) -> bool:
    return fuzz.ratio(norm(a), norm(b)) >= OVERRIDE_MATCH


def _holds(o: EventOverride, ev: EventRead, state: TurnState | None) -> bool:
    """The override's conditions. One that needs the energy or the turn never holds without a state."""
    if not o.enabled or (o.choices is not None and len(ev.choices) != o.choices):
        return False
    if o.energy_max is None and o.turn_min is None and o.turn_max is None:
        return True
    if state is None:
        return False
    return (
        (o.energy_max is None or state.energy <= o.energy_max)
        and (o.turn_min is None or state.turn >= o.turn_min)
        and (o.turn_max is None or state.turn <= o.turn_max)
    )


class EventChooser:
    def __init__(
        self,
        rating: RatingTables,
        weights: EventWeights,
        overrides: Sequence[EventOverride],
        database: EventDatabase | None = None,
        trainee: Sequence[str] = (),
    ) -> None:
        self.rating = rating
        self.weights = weights
        self.overrides = tuple(overrides)
        self.database = database
        self.trainee = tuple(trainee)  # the trainee's card and character names: the database's scope

    def choose(self, ev: EventRead | None, state: TurnState | None) -> EventPick:
        if ev is not None:
            hit = self._override(ev, state)
            if hit is not None:
                return hit
        if ev is not None and state is not None and ev.choices and all(c.parsed for c in ev.choices):
            values = tuple(self._value(c.effects, state) for c in ev.choices)
            return EventPick(index=self._best(ev, values), layer="value", rules=(), values=values)
        found = self._lookup(ev) if ev is not None and state is not None else None
        if found is not None and ev is not None and state is not None:
            values = tuple(
                self._value(c.effects if c.parsed else found.event.choices[c.index - 1], state) for c in ev.choices
            )
            source = f"{found.event.title} ({found.event.owner})"
            return EventPick(
                index=self._best(ev, values), layer="value", rules=(DATABASE_RULE,), values=values, source=source
            )
        return EventPick(index=1, layer="default", rules=(DEFAULT_RULE,))

    @staticmethod
    def _best(ev: EventRead, values: tuple[float, ...]) -> int:
        best = max(range(len(values)), key=lambda i: (values[i], -i))  # the lowest index wins a tie
        return ev.choices[best].index

    def _lookup(self, ev: EventRead) -> DbMatch | None:
        if self.database is None or not ev.choices:
            return None
        if [c.index for c in ev.choices] != list(range(1, len(ev.choices) + 1)):
            return None  # the database lists choices top to bottom from 1
        return self.database.find(ev.title, len(ev.choices), self.trainee)

    def _override(self, ev: EventRead, state: TurnState | None) -> EventPick | None:
        for o in self.overrides:
            if not _holds(o, ev, state):
                continue
            if o.label is not None:
                for c in ev.choices:
                    if _same(o.label, c.label):
                        return EventPick(index=c.index, layer="override", rules=(o.rule,))
                continue
            known = any(c.index == o.choice for c in ev.choices)
            if o.title is not None and known and _same_title(o.title, ev.title):
                return EventPick(index=o.choice, layer="override", rules=(o.rule,))
        return None

    def _value(self, effects: Sequence[Effect], state: TurnState) -> float:
        return sum(e.chance * self._effect(e, state) for e in effects)  # a branch's effects at its odds

    def _effect(self, e: Effect, state: TurnState) -> float:
        w = self.weights
        if e.kind == "stat":
            p, cap = state.stats[e.key], state.caps[e.key]
            if e.amount >= 0:
                full = max(0, min(e.amount, w.halve_above - p))  # the part of the gain up to the halving line
                eff = full + (e.amount - full) // 2
            else:
                eff = e.amount
            after = max(1, min(p + eff, cap))
            return float(self.rating.sst(after) - self.rating.sst(p))
        if e.kind == "energy":
            room = MAX_ENERGY - state.energy
            if e.amount < 0:
                return w.energy_value * max(e.amount, -state.energy)
            # old UmaBot (decide/events.py score_effects): an energy gain counts more when energy is low
            mult = w.low_energy_mult if state.energy < w.low_energy_below else 1.0
            return w.energy_value * min(e.amount, room) * mult
        if e.kind == "sp":
            return w.sp_rating * e.amount
        if e.kind == "mood":
            m = int(state.mood)
            steps = min(e.amount, MAX_MOOD - m) if e.amount >= 0 else max(e.amount, MIN_MOOD - m)
            if w.mood_horizon > 0:
                left = max(0, min(w.mood_horizon, LAST_TURN - state.turn))
                return w.mood_step_gain * w.mood_turn_rating * left * steps
            return w.mood_value * steps
        if e.kind == "hint":
            return w.hint_value * e.amount
        if e.kind == "bond":
            return w.bond_value * e.amount  # old UmaBot event_bond_weight (decide/events.py score_effects)
        if e.kind == "other" and e.key == "token":
            return w.token_value * e.amount
        if e.kind == "perf" and w.tokens.enabled:  # KB U1 (KB-A 8.3)
            return token_value({e.key: e.amount}, state.performance, state.turn, w.last_concert, w.tokens)
        return 0.0  # performance with the token value off
