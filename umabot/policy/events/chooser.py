"""The event chooser (M4 spec 4.4, plan Task 10): an override, else the best effect score, else the top choice.

The score is the current-stat form (plan ruling 15): stat gains through the rating table (halved above the line),
energy up to the bar's end, skill points, mood steps, tokens and hint levels at their weights. Performance points and
bond are not valued yet (M4.3). An event whose effects can't all be read never scores: it takes the top choice and
says so (`default`, rule EVENT-DEFAULT), so the caller can save the frame.
"""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict
from rapidfuzz import fuzz

from umabot.core.state import Effect, EventChoice, EventRead, Mood, TurnState
from umabot.policy.value.rating import RatingTables
from umabot.telemetry.rundb import Layer

OVERRIDE_MATCH = 90  # rapidfuzz ratio (0..100) of an override's title or label to what the screen shows
DEFAULT_RULE = "EVENT-DEFAULT"  # design call 1: the top choice when the effects can't be read
MAX_ENERGY = 100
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


class EventOverride(_Frozen):
    title: str | None = None
    label: str | None = None
    choice: int  # the choice's position (1 = top), used when only the title matches
    rule: str


class EventPick(_Frozen):
    index: int
    layer: Layer
    rules: tuple[str, ...]
    values: tuple[float, ...] = ()  # one rating value per choice (empty unless scored)


def _same(a: str, b: str) -> bool:
    return fuzz.ratio(a.lower().strip(), b.lower().strip()) >= OVERRIDE_MATCH


class EventChooser:
    def __init__(self, rating: RatingTables, weights: EventWeights, overrides: Sequence[EventOverride]) -> None:
        self.rating = rating
        self.weights = weights
        self.overrides = tuple(overrides)

    def choose(self, ev: EventRead | None, state: TurnState | None) -> EventPick:
        if ev is not None:
            hit = self._override(ev)
            if hit is not None:
                return hit
        if ev is not None and state is not None and ev.choices and all(c.parsed for c in ev.choices):
            values = tuple(self._value(c, state) for c in ev.choices)
            best = max(range(len(values)), key=lambda i: (values[i], -i))  # the lowest index wins a tie
            return EventPick(index=ev.choices[best].index, layer="value", rules=(), values=values)
        return EventPick(index=1, layer="default", rules=(DEFAULT_RULE,))

    def _override(self, ev: EventRead) -> EventPick | None:
        for o in self.overrides:
            if o.label is not None:
                for c in ev.choices:
                    if _same(o.label, c.label):
                        return EventPick(index=c.index, layer="override", rules=(o.rule,))
            elif o.title is not None and _same(o.title, ev.title) and any(c.index == o.choice for c in ev.choices):
                return EventPick(index=o.choice, layer="override", rules=(o.rule,))
        return None

    def _value(self, c: EventChoice, state: TurnState) -> float:
        return sum(self._effect(e, state) for e in c.effects)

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
            return w.energy_value * (min(e.amount, room) if e.amount >= 0 else max(e.amount, -state.energy))
        if e.kind == "sp":
            return w.sp_rating * e.amount
        if e.kind == "mood":
            m = int(state.mood)
            steps = min(e.amount, MAX_MOOD - m) if e.amount >= 0 else max(e.amount, MIN_MOOD - m)
            return w.mood_value * steps
        if e.kind == "hint":
            return w.hint_value * e.amount
        if e.kind == "other" and e.key == "token":
            return w.token_value * e.amount
        return 0.0  # performance and bond: M4.3
