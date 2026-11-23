"""Set up build's picker (spec: docs/superpowers/specs/2026-11-22-set-up-build-design.md, Career start): puts the
build's two legacies in Legacy Select's slots, each checked on screen before Confirm, or gives up with a reason (the
starter then Auto-Selects and tells the owner). Laptop frames, 2026-11-22 (config/graph.yaml legacy_open_* ...):

1. Any slot filled: Reset (empties both, no dialog).
2. Per slot: tap the slot (its list opens), the target's tab, the order back to Asc (Desc jumps to the top); a list
   sorted otherwise than Date Acquired, or filtered, gives up (the picker never drives Display Settings).
3. Up to the list's top (the Remove cell), then one drag per row until the target's row is the TOP row: only the top
   row's spark badges are whole (the second row's sit under the bar).
4. The whole top row is checked against the five legacies the store puts there (blue and pink spark with stars; a
   Trainee/Duplicate-marked cell is skipped, but the target can't be one). Any difference: back out and try once more,
   then give up: a stale store never confirms a wrong legacy.
5. Tap the target's cell, see it selected, Confirm; back on Legacy Select the slot must be filled.

Any read the picker can't make is a give-up, not a pause: the career still runs on Auto-Select.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from umabot.legacy.builds import BuildPlan, Target
from umabot.legacy.store import Legacy
from umabot.navigation.navigator import Observation
from umabot.perception.classify.screens import Screen
from umabot.perception.readers.base import Unsure
from umabot.supervisor.bot import Do, Step

MAX_TRIES = 2  # list openings per slot (the second after a row that didn't match the store)
MAX_UPS = 30  # drags up to the list's top (a 100-legacy list is 20 rows)
MAX_DOWNS = 30
MAX_TAB_TAPS = 2
MAX_ORDER_TAPS = 2
SORT = "date acquired"


@dataclass(frozen=True)
class Failed:
    reason: str


@dataclass
class _Slot:
    target: Target
    tries: int = 0
    confirmed: bool = False  # Confirm was pressed for this slot
    row: int | None = None  # the list's top row in view; None until the list was seen at its top
    tapped: bool = False
    descending: bool = False  # counted from the list's end (a target in its last rows can't reach the top row)
    cell: int = 0  # the target's cell in that order
    checked: bool = False  # the top row matched the store
    tab_taps: int = 0
    order_taps: int = 0
    ups: int = 0
    downs: int = 0


@dataclass
class BuildPicker:
    plan: BuildPlan
    readers: object  # StartReaders (slot_filled, list_tab, list_bar, list_at_top, cell_label, list_selected)
    log: Callable[[str], None]
    reset: bool = False
    slots: list[_Slot] = field(default_factory=list)
    at: int = 0  # index of the slot being filled

    def give_up_on_recovery(self, what: str) -> Failed:
        return Failed(f"recovery during the picker ({what})")

    def __post_init__(self) -> None:
        self.slots = [_Slot(t) for t in self.plan.targets]

    # --- Legacy Select -------------------------------------------------------------------------------------------------

    def on_select(self, obs: Observation) -> Step | Failed:
        r = self.readers
        f = obs.frame
        try:
            filled = {s: r.slot_filled(f, s) for s in (1, 2)}  # type: ignore[attr-defined]
        except Unsure as e:
            return Failed(f"slots unread ({e})")
        if not self.reset:
            self.reset = True
            if any(filled.values()):
                self.log("start: build: Reset (both slots emptied first)")
                return Do("legacy_reset")
        while self.at < len(self.slots) and self.slots[self.at].confirmed:
            s = self.slots[self.at]
            if not filled[s.target.slot]:
                return Failed(f"slot {s.target.slot} is empty after Confirm")
            self.at += 1
        if self.at == len(self.slots):
            self.log("start: build: both legacies set and checked: Next")
            return Do("legacy_next")
        s = self.slots[self.at]
        if filled[s.target.slot]:
            return Failed(f"slot {s.target.slot} holds a legacy the picker didn't put there")
        if s.tries >= MAX_TRIES:
            return Failed(f"slot {s.target.slot}: the list's row {s.target.position // 5} didn't match the store "
                          f"({MAX_TRIES} tries; the store may be stale)")
        n = len(self.plan.side(s.target.tab))
        asc, desc = s.target.position, n + 1 - s.target.position
        s.descending = desc // 5 < asc // 5
        s.cell = desc if s.descending else asc
        if s.cell // 5 > max(0, n // 5 - 1):  # the list shows two rows and stops at its end
            return Failed(f"slot {s.target.slot}: cell {s.cell} of {n} can't be brought to the list's top row")
        s.tries += 1
        s.row, s.tapped, s.checked = None, False, False
        s.ups = s.downs = s.tab_taps = s.order_taps = 0
        return Do(f"legacy_open_{s.target.slot}")

    # --- the list ------------------------------------------------------------------------------------------------------

    def on_list(self, obs: Observation) -> Step | Failed:
        if self.at >= len(self.slots):
            return Do("legacy_list_back")
        try:
            return self._list(obs, self.slots[self.at])
        except Unsure as e:
            return Failed(f"the legacy list: {e}")

    def _list(self, obs: Observation, s: _Slot) -> Step | Failed:
        r = self.readers
        f = obs.frame
        t = s.target
        if r.list_tab(f) != t.tab:  # type: ignore[attr-defined]
            s.tab_taps += 1
            if s.tab_taps > MAX_TAB_TAPS:
                return Failed(f"the list stays off the {t.tab} tab")
            s.row = None
            return Do(f"legacy_tab_{t.tab}")
        bar = r.list_bar(f)  # type: ignore[attr-defined]
        if bar.filters_on or SORT not in bar.sort:
            return Failed(f"the list is {'filtered' if bar.filters_on else 'sorted by ' + bar.sort}: "
                          "set Date Acquired and no filters in the game's list")
        if bar.ascending == s.descending:
            s.order_taps += 1
            if s.order_taps > MAX_ORDER_TAPS:
                return Failed(f"the list stays in {'Asc' if s.descending else 'Desc'} order")
            s.row = None
            return Do("legacy_list_order")
        want = s.cell // 5
        if s.row is None:
            if r.list_at_top(f):  # type: ignore[attr-defined]
                s.row = 0
            else:
                s.ups += 1
                if s.ups > MAX_UPS:
                    return Failed("the list's top (Remove) never showed")
                return Do("legacy_list_up")
        if s.row < want:
            s.downs += 1
            if s.downs > MAX_DOWNS:
                return Failed("too many drags down the list")
            s.row += 1
            s.checked = False
            return Do("legacy_list_down")
        col = s.cell % 5
        if not s.checked:
            bad = self._row_problem(obs, s, want, col)
            if bad:
                self.log(f"start: build: slot {t.slot}: {bad}: back out")
                return Do("legacy_list_back")
            s.checked = True
        selected = r.list_selected(f)  # type: ignore[attr-defined]
        if selected == col:
            s.confirmed = True
            self.log(f"start: build: slot {t.slot}: {t.legacy.key} checked and selected: Confirm")
            return Do("legacy_list_confirm")
        if s.tapped:
            return Failed(f"slot {t.slot}: the cell didn't stay selected after its tap")
        s.tapped = True
        return Do(f"legacy_list_col_{col}")

    def _row_problem(self, obs: Observation, s: _Slot, row: int, col: int) -> str | None:
        """Why the top row isn't the store's row `row` (None: it is)."""
        expected = self.plan.row_legacies(s.target.tab, row, s.descending)
        placed = {o.target.legacy.key for o in self.slots if o.confirmed and o is not s}
        for c, leg in enumerate(expected):
            if leg is None or leg.key in placed:  # the other slot's legacy wears a "Legacy 1" tag: not read
                continue
            read = self.readers.cell_label(obs.frame, c)  # type: ignore[attr-defined]
            if read.marked:
                if c == col:
                    return "the target's cell is marked (Trainee/Duplicate)"
                continue
            want = _label(leg)
            if want is None:
                if c == col:
                    return f"the store has no sparks to check {leg.key} by"
                continue
            if (read.blue, read.pink) != want:
                return f"row {row} cell {c} shows {read.blue}/{read.pink}, the store says {want[0]}/{want[1]} ({leg.key})"
        return None


def _label(leg: Legacy) -> tuple[tuple[str, int], tuple[str, int]] | None:
    """(blue, pink) as the cell shows them: the legacy's own blue and its one own pink spark."""
    if leg.blue is None or len(leg.pinks) != 1:
        return None
    ((spark, stars),) = leg.pinks.items()
    return leg.blue, (spark, stars)


def on_screen(picker: BuildPicker, obs: Observation) -> Step | Failed:
    return picker.on_list(obs) if obs.screen is Screen.LEGACY_LIST else picker.on_select(obs)
