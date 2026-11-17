"""Support cards as simulator parameters, from data/sim/support_cards.json (master.mdb, tools/export_sim_data.py).

Ported from the owner's old UmaBot (C:/Users/edede/uma_ref/own/umabot @ 68f5fb9, uma_bot/sim/deck.py; the owner's own
code). The old file read GameTora's effect names; this one reads master.mdb's effect type ids. The effect names map
onto UmaAi's CardTrainingEffect fields (youQing = friendship, ganJing = mood effect, xunLian = training effectiveness,
bonus[] = stat bonus, deYiLv = specialty priority, ...). The card's unique effect is added when its unlock level is
within the max level at that limit break.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from itertools import pairwise

from umabot.sim.mechanics import STATS

# master.mdb support_card_effect_table.type -> simulator key. ASSUMPTION (community data, GameTora / UmaAi naming; the
# ids are not named in master.mdb): checked against [Fire at My Heels] Kitasan Black (30028: friendship 25, mood 30,
# training 10, specialty 80 at level 50) and Light Hello's Energy Cost Reduction (type 28, findings section 2).
EFFECT_TYPES = {
    1: "friendship",
    2: "mood_effect",
    3: "bonus_speed",
    4: "bonus_stamina",
    5: "bonus_power",
    6: "bonus_guts",
    7: "bonus_wit",
    8: "training_eff",
    9: "init_speed",
    10: "init_stamina",
    11: "init_power",
    12: "init_guts",
    13: "init_wit",
    14: "init_bond",
    15: "race_bonus",
    16: "fan_bonus",
    17: "hint_levels",
    18: "hint_freq",
    19: "specialty",
    25: "event_recovery",
    26: "event_eff",
    27: "fail_protect",
    28: "energy_cut",
    30: "bonus_skill_pts",
    31: "wit_recovery",
}
LEVELS = (1, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50)  # the effect table's columns (init, limit_lv5 ... limit_lv50)
FIRST_MAX_LEVEL = {1: 20, 2: 25, 3: 30}  # R / SR / SSR max level at LB0; +5 per limit break
# multiplicative effects combine as (1+a)(1+b) for friendship and 1-(1-a)(1-b) for reductions (UmaAi apply())
_MULT_UP = {"friendship"}
_MULT_DOWN = {"fail_protect", "energy_cut"}


@dataclass
class Card:
    id: int
    name: str
    char_name: str
    type: str  # speed / stamina / power / guts / wit / friend / group
    rarity: int = 3
    lb: int = 4
    fx: dict[str, float] = field(default_factory=dict)  # simulator effect key -> value
    hint_skills: tuple[int, ...] = ()  # skill ids this card can hint (master.mdb single_mode_hint_gain)
    # stat -> share of the stat points its events give (data/events.json; sim.data.card_event_stats); empty = no data
    event_stats: dict[str, float] = field(default_factory=dict)

    @property
    def stat(self) -> str | None:
        return self.type if self.type in STATS else None

    def get(self, key: str, default: float = 0.0) -> float:
        return self.fx.get(key, default)


def max_level(rarity: int, lb: int) -> int:
    return FIRST_MAX_LEVEL.get(rarity, 30) + 5 * lb


def value_at(columns: Sequence[int], level: int) -> int:
    """The effect at `level`. -1 columns have no value of their own. ASSUMPTION: the game interpolates linearly between
    the levels that have one (floored) and holds the last; before the first, the effect is 0."""
    pts = [(lv, v) for lv, v in zip(LEVELS, columns, strict=True) if v != -1]
    if not pts or level < pts[0][0]:
        return 0
    for (l0, v0), (l1, v1) in pairwise(pts):
        if l0 <= level <= l1:
            return int(v0 + (v1 - v0) * (level - l0) / (l1 - l0))
    return pts[-1][1]


def _combine(fx: dict[str, float], key: str, value: float) -> None:
    if key in _MULT_UP:
        fx[key] = ((100 + fx.get(key, 0)) * (100 + value)) / 100 - 100
    elif key in _MULT_DOWN:
        fx[key] = 100 - (100 - fx.get(key, 0)) * (100 - value) / 100
    else:
        fx[key] = fx.get(key, 0) + value


def card_from_record(rec: Mapping[str, object], lb: int = 4, level: int | None = None) -> Card:
    """`level`: the card's actual level (the owner's cards are often below their limit break's maximum, 2026-11-16);
    None = the maximum at `lb`."""
    if lb not in range(5):
        raise ValueError("lb must be 0..4")
    rarity = int(rec["rarity"])  # type: ignore[call-overload]
    lvl = max_level(rarity, lb) if level is None else max(1, min(level, max_level(rarity, lb)))
    fx: dict[str, float] = {}
    effects = rec.get("effects") or {}
    assert isinstance(effects, dict)
    for t, cols in effects.items():
        key = EFFECT_TYPES.get(int(t))
        v = value_at(cols, lvl)
        if key and v > 0:
            fx[key] = v
    unique = rec.get("unique")
    if isinstance(unique, dict) and int(unique["lv"]) <= lvl:
        for t, v in unique["effects"]:
            key = EFFECT_TYPES.get(int(t))  # types 101+ are conditional effects: not modelled
            if key:
                _combine(fx, key, float(v))
    hints = rec.get("hint_skills") or []
    assert isinstance(hints, list)
    return Card(
        id=int(rec["id"]),  # type: ignore[call-overload]
        name=str(rec["name"]),
        char_name=str(rec["character"]),
        type=str(rec["type"]),
        rarity=rarity,
        lb=lb,
        fx=fx,
        hint_skills=tuple(int(h) for h in hints),
    )
