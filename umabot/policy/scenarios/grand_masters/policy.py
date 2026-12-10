"""Grandmasters decisions that need the Insight Tree (Phase G3): when to absorb Wisdom, and the training terms.

Pure functions on what a reader would give: the eight fragment slots' colours, the facility's cards and friendship
cards, its facility points. The simulator (umabot/sim/grand_masters.py) plays them; live they wait for a reader (the
Grandmasters packet block, G5), so nothing here runs in a live career yet.

Rules (master prompt section 8.1/8.2 step 3, GameTora 2026-12-02; the knowledge base's 6.5 "Bot policy"):
- wisdom colour: guaranteed when the 1st and 5th fragments match (the two merged crystals take the colour of their
  left piece), else the majority of the eight, a tie is the game's coin flip;
- absorb Darley (red) when energy is low or before a summer camp or year-end race turn; Byerley (yellow) on a turn
  with a crowded facility (every card there trains as friendship); Barb (blue) likewise (every card gives a hint);
  any colour once the full tree has waited `absorb_hold_turns` (a full tree takes no fragments);
- training: a friendship training brings a second fragment (not on Wit for sure, and never past 7 slots); facility
  points (2 a training) count towards the facility's next level.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from umabot.core.state import FacilityRead

Colour = Literal["red", "blue", "yellow"]
COLOURS: tuple[Colour, ...] = ("red", "blue", "yellow")
GODDESS = {"red": "darley", "blue": "barb", "yellow": "byerley"}
SLOTS = 8
NO_DOUBLE_AT = 7  # 7 fragments: no double; 8: nothing
POINTS_PER_TRAINING = 2


class GMWeights(BaseModel):
    """The `gm:` section of grand_masters/config.yaml."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    year_end_turns: tuple[int, ...]
    final_turn: int
    fragment_value: float = Field(ge=0)
    wit_double_chance: float = Field(ge=0, le=1)
    facility_point_value: float = Field(ge=0)
    absorb_hold_turns: int = Field(ge=0)
    darley_energy_max: int = Field(ge=0, le=100)
    byerley_min_cards: int = Field(ge=1, le=5)
    barb_min_cards: int = Field(ge=1, le=5)


class GMTurn(BaseModel):
    """What the absorb decision reads this turn."""

    model_config = ConfigDict(frozen=True)

    turn: int
    energy: int
    slots: int  # fragments held (0..8)
    colour: Colour | None  # the Wisdom the full tree gives (None: a tie, the game decides)
    full_for: int  # turns the tree has been full
    max_cards: int  # support cards on the most crowded facility this turn
    camp_next: bool
    year_end_next: bool


def wisdom_colour(colours: Sequence[str]) -> Colour | None:
    """The colour of the Wisdom eight fragments make; None on a tie."""
    if len(colours) != SLOTS:
        raise ValueError(f"a Wisdom needs {SLOTS} fragments, got {len(colours)}")
    if colours[0] == colours[4] and colours[0] in COLOURS:
        return colours[0]
    top = Counter(colours).most_common()
    if len(top) > 1 and top[0][1] == top[1][1]:
        return None
    c = top[0][0]
    return c if c in COLOURS else None


def absorb_now(t: GMTurn, w: GMWeights) -> bool:
    if t.slots < SLOTS:
        return False
    if t.full_for >= w.absorb_hold_turns:
        return True
    if t.colour == "red":
        return t.energy <= w.darley_energy_max or t.camp_next or t.year_end_next
    if t.colour == "yellow":
        return t.max_cards >= w.byerley_min_cards
    if t.colour == "blue":
        return t.max_cards >= w.barb_min_cards
    return t.max_cards >= min(w.byerley_min_cards, w.barb_min_cards)  # a tie: either crowd-goddess pays


def gm_terms(read: FacilityRead, rainbow: int, points_to_next: int, slots: int, w: GMWeights) -> dict[str, float]:
    """Rating-point terms of training `read`'s facility: the second fragment of a friendship training, and the
    facility points towards its next level (`points_to_next` 0: Lv5, nothing to buy)."""
    terms: dict[str, float] = {}
    if rainbow > 0 and slots < NO_DOUBLE_AT:
        chance = w.wit_double_chance if read.facility == "wit" else 1.0
        if chance:
            terms["gm:double"] = w.fragment_value * chance
    if points_to_next > 0:
        terms["gm:facility"] = w.facility_point_value * min(POINTS_PER_TRAINING, points_to_next)
    return terms
