"""The old UmaBot's Grand Concert training terms that the current-stat rating model lacks.

Ported from the owner's old UmaBot, C:/Users/edede/uma_ref/own/umabot @ 68f5fb9 (read with git show, nothing run),
which reached S+ on Maruzensky in Grand Concert:
- `stat_points`: uma_bot/game/decide/training.py `_stat_value_base` (lines 73-108): points toward the trainee's target
  at need_weight, past it at overflow_weight, times the stat's weight; Wit's target never above wit_soft_cap; a stat
  with no target at untargeted_weight. The scenario cap less finale_stat_reserve before the finale (lines 82-87).
- `rank_share`: the same function's goal-'rank' blend (lines 101-107): pure target value up to rank_from_turn, pure
  rating value from rank_full_turn, linear in between. The old rating value projected the stat to the career's end
  (`_rating_value`); this port blends with the current-stat rating gain the new model already computes.
- `phase_factor`, `support_points`: training.py `_phase_factor` (127-132) and `score_training` (210-218): bond_weight
  per support card under bond_cap, fading to bond_late_factor by early_turns; hint_weight per card with a hint.
- `facility_energy`, `energy_urgency`: training.py `_facility_energy` (311-322) and decide/home.py `_energy_urgency`
  (102-104): the facility's energy cost (or Wit's +5) at train_energy_weight, mattering less as energy fills.
  The old per-card Wit rainbow energy (+5 per orange Wit card) needs card types the training reader doesn't read.
- `failure_cutoff`: training.py `score_training` (247-249) and home.py `_cutoff` (89-91): no training above
  failure_cutoff percent, except up to failure_cutoff_exceptional with exceptional_friendship friendship cards, and
  failure_cutoff_finale in the finale; never above hard_failure_cap (rules_base.py HARD_FAILURE_CAP).
- `rest_points`: uma_bot/game/knowledge.py `rest_value` and REST_ODDS, home.py `rest_value` / `_rest_beats_training`
  (106-125): the expected value of a Rest, weighed against the best facility.
The weights are the Grand Concert tuning (data/rank_weights_grand_concert.json, round 2 2026-11-08 + GC3 2026-11-10),
else rules_base.py WEIGHTS; config.yaml `scorer.old_bot` holds them with their old names. Old scores are in stat-point
units; the turn decider turns them into rating points at points_to_rating.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol

from umabot.core.state import FacilityRead
from umabot.policy.scenarios.kb import BondConfig

FINALE_FROM = 73  # old rules_base.py: turns 73-78 are the finale (`(state.turn or 0) >= 73` / `< 73`)
FRIENDSHIP_BONDS = ("orange", "max")  # a bond bar at or past the friendship line (orange needs >= 80)
RAINBOW_PERF_TYPES = 2  # Grand Concert: a facility showing this many performance types is a rainbow (GC-TRAIN-09)


class OldBotWeights(Protocol):
    """A scenario's `scorer.old_bot` config (names as in the old WEIGHTS)."""

    @property
    def enabled(self) -> bool: ...

    @property
    def points_to_rating(self) -> float: ...

    @property
    def need_weight(self) -> float: ...

    @property
    def overflow_weight(self) -> float: ...

    @property
    def stat_weight(self) -> Mapping[str, float]: ...

    @property
    def wit_soft_cap(self) -> int: ...

    @property
    def untargeted_weight(self) -> float: ...

    @property
    def rank_from_turn(self) -> int: ...

    @property
    def rank_full_turn(self) -> int: ...

    @property
    def finale_stat_reserve(self) -> int: ...

    @property
    def bond_weight(self) -> float: ...

    @property
    def bond_cap(self) -> int: ...

    @property
    def early_turns(self) -> int: ...

    @property
    def bond_late_factor(self) -> float: ...

    @property
    def hint_weight(self) -> float: ...

    @property
    def train_energy_weight(self) -> float: ...

    @property
    def facility_energy(self) -> Mapping[str, tuple[int, ...]]: ...

    @property
    def low_energy_failure_mult(self) -> float: ...

    @property
    def low_energy_below(self) -> int: ...

    @property
    def failure_cutoff(self) -> int: ...

    @property
    def failure_cutoff_exceptional(self) -> int: ...

    @property
    def exceptional_friendship(self) -> int: ...

    @property
    def failure_cutoff_finale(self) -> int: ...

    @property
    def hard_failure_cap(self) -> int: ...

    @property
    def rest_energy_value(self) -> float: ...

    @property
    def rest_mood_weight(self) -> float: ...

    @property
    def rest_odds(self) -> tuple[tuple[int, int, int], ...]: ...

    @property
    def project_end(self) -> bool: ...

    @property
    def project_pace(self) -> float: ...


def stat_points(stat: str, gain: int, cur: int, target: int | None, w: OldBotWeights) -> float:
    """Old `_stat_value_base` race value of `gain` points of `stat` at `cur`, in old points (gain already capped)."""
    if gain <= 0:
        return 0.0
    sw = w.stat_weight.get(stat, 1.0)
    if target is None:
        return gain * w.untargeted_weight * sw
    if stat == "wit" and w.wit_soft_cap:
        target = min(target, w.wit_soft_cap)
    under = max(0, min(gain, target - cur))
    return (under * w.need_weight + (gain - under) * w.overflow_weight) * sw


def projected_end(cur: int, turn: int, pace: float) -> int:
    """Where a stat at `cur` on `turn` ends the career at `pace` times its rate so far (old training.py
    `_rating_value`, uma_ref/own/umabot @ 68f5fb9: `cur + max(0, cur - 100) / t * (78 - t) * 0.8`; the old blend with
    the target before turn 48 is left out: the rating share is 0 there)."""
    t = max(1, turn)
    return cur + int(max(0, cur - 100) / t * max(0, 78 - t) * pace)


def rank_share(turn: int, w: OldBotWeights) -> float:
    """The rating value's share of a stat's value: 0 up to rank_from_turn, 1 from rank_full_turn."""
    return min(1.0, max(0.0, (turn - w.rank_from_turn) / max(1, w.rank_full_turn - w.rank_from_turn)))


def phase_factor(turn: int, w: OldBotWeights) -> float:
    """1 at the start, falling linearly to bond_late_factor by early_turns."""
    return 1.0 - (1.0 - w.bond_late_factor) * min(1.0, max(0, turn) / w.early_turns)


def support_points(
    read: FacilityRead, turn: int, w: OldBotWeights, multi: BondConfig | None = None
) -> tuple[float, float]:
    """(bond, hint) in old points: bond_weight x phase factor per card under bond_cap; hint_weight per hint. With
    `multi` on (KB U6), a facility with at least multi_bond_min cards under the cap adds multi_bond_value."""
    under = sum(1 for fill in read.bond_fill if fill < w.bond_cap)
    bond = under * w.bond_weight * phase_factor(turn, w)
    if multi is not None and multi.enabled and under >= multi.multi_bond_min:
        bond += multi.multi_bond_value
    return bond, read.hints * w.hint_weight


def energy_urgency(energy: int) -> float:
    """How much an energy point matters now: 1 at 50 and below, falling to 0 at 100."""
    return min(1.0, max(0.0, (100 - energy) / 50.0))


def facility_energy(facility: str, level: int, w: OldBotWeights) -> int:
    """The facility's energy change at this level (negative: it costs energy)."""
    row = w.facility_energy[facility]
    return row[min(level, len(row)) - 1]


def energy_points(facility: str, level: int, energy: int, w: OldBotWeights) -> float:
    return facility_energy(facility, level, w) * w.train_energy_weight * energy_urgency(energy)


def rainbow_cards(read: FacilityRead) -> int:
    """Friendship cards training together. The old bot counted orange cards of the facility's own type; the training
    reader doesn't read card types, so: the orange cards on a facility that shows a Grand Concert rainbow."""
    if len(read.performance_gain) < RAINBOW_PERF_TYPES:
        return 0
    return sum(1 for b in read.bonds if b in FRIENDSHIP_BONDS)


def failure_cutoff(turn: int, rainbow: int, w: OldBotWeights) -> int:
    """The highest failure percent a facility may be trained at."""
    if turn >= FINALE_FROM:
        cut = w.failure_cutoff_finale
    elif rainbow >= w.exceptional_friendship:
        cut = max(w.failure_cutoff, w.failure_cutoff_exceptional)
    else:
        cut = w.failure_cutoff
    return min(cut, w.hard_failure_cap)


def rest_points(energy: int, w: OldBotWeights) -> float:
    """The expected value of a normal Rest in old points: the energy that fits under 100 at rest_energy_value times
    its urgency, the Night Owl roll's mood step at rest_mood_weight (old knowledge.rest_value)."""
    per_point = w.rest_energy_value * energy_urgency(energy)
    room = max(0, 100 - energy)
    return sum(p * (min(e, room) * per_point + m * w.rest_mood_weight) for p, e, m in w.rest_odds) / 100.0
