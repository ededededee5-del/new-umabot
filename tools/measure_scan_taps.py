"""Speed roadmap S3/S11: facility-select taps per career on simulated careers, for each way the scan could go.

    python tools/measure_scan_taps.py "[Hot☆Summer Night] Maruzensky" 30

The training screen opens on the last facility selected; the bot reads it, selects and reads the other four, then
re-selects its pick unless it is the one on screen, and trains. Counted per career (owner's live deck):

- today: the other four in FACILITIES order (speed .. wit).
- most-picked last: the other four ordered so the most-picked facility is read last.
- + bound: stop scanning once every unread facility's optimistic value is under the best read value minus the tie
  margin. Optimistic = every card and non-card on that facility, every card at full bond for the gains, every bond still
  growing and a hint on every card for the bond/hint terms, failure 0: an upper bound in the simulator's world only.
- oracle: the best any full scan can do (4 selects, +1 when the pick is the facility the screen opened on).

Result 2026-11-21 (30 + 30 careers): today 297 / 281 selects per career (Maruzensky / Kitasan), bound 291 / 278,
oracle 280 / 265. Neither is worth building; the packet facilities (roadmap S1) skip the four selects instead.
"""

from __future__ import annotations

import collections
import copy
import sys
from collections.abc import Callable
from typing import Any

from umabot.cli.main import _sim_deck
from umabot.core.state import STATS, FacilityRead
from umabot.policy.planner.turn import FACILITIES, TurnDecider
from umabot.sim import career as C
from umabot.sim.adapter import MAX_GAIN, PERF, PolicyPlayer, rating_tables
from umabot.sim.data import deck_from, trainee
from umabot.sim.runner import SimConfig

Order = Callable[[list[str]], list[str]]


class Recorder(PolicyPlayer):
    """The normal policy; on every turn that opens the training screen it records each facility's value, its optimistic
    value and the pick. The pick is the policy's own: recording changes nothing."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.scans: list[dict[str, Any]] = []

    def decide(self, car: C.Career, state: Any, memory: Any) -> Any:  # type: ignore[override]
        d = super().decide(car, state, memory)
        st = self.scenario.scenario_state(state)
        if self.scenario.gates(state, st, memory) is not None:
            return d  # a gate: the training screen isn't opened
        decider = TurnDecider(self.scenario, rating_tables(), car.plan, self.scenario.scorer)
        vals = {f: sum(decider.train_terms(state, r).values()) for f, r in self.facility_reads(car).items()}
        saved_board, saved_bond = copy.deepcopy(car.board), list(car.bond)
        noncards = [p for ps in saved_board.values() for p in ps if not isinstance(p, int)]
        for i in range(len(car.deck)):
            car.bond[i] = 100
        opt = {}
        for f in STATS:
            car.board = {s: [] for s in STATS}
            car.board[f] = [*range(len(car.deck)), *noncards]
            r = self._optimistic(car, f, car.preview(f))
            opt[f] = sum(v for k, v in decider.train_terms(state, r).items() if k != "fail")
        car.board, car.bond = saved_board, saved_bond
        pick = d.chosen.facility if d.chosen.kind == "train" else None
        self.scans.append({"pick": pick, "kind": d.chosen.kind, "vals": vals, "opt": opt,
                           "tie": self.scenario.scorer.tie_margin})  # fmt: skip
        return d

    @staticmethod
    def _optimistic(car: C.Career, f: str, p: Any) -> FacilityRead:
        gains = {k: min(MAX_GAIN, p.raw.get(k, 0)) for k in STATS}
        gains["sp"] = min(MAX_GAIN, p.raw.get("skill_pts", 0))
        people = car.board.get(f, [])
        cards = sum(1 for x in people if isinstance(x, int))
        return FacilityRead(
            facility=f,  # type: ignore[arg-type]
            level=p.level,
            gains=gains,
            failure=0,
            bonds=("blue",) * len(people),
            bond_fill=(0,) * len(people),
            hints=min(6, cards),
            performance_gain={k: v for k, v in p.performance.items() if v > 0 and k in PERF},
        )


def selects(turns: list[dict[str, Any]], order: Order, bound: bool) -> int:
    opening, total = "speed", 0
    for t in turns:
        read = [opening]
        rest = order([f for f in FACILITIES if f != opening])
        for f in rest:
            if bound:
                best = max(t["vals"][x] for x in read)
                if all(t["opt"][u] < best - t["tie"] for u in rest if u not in read):
                    break
            read.append(f)
            total += 1
        if t["pick"] is not None and t["pick"] != read[-1]:
            total += 1
        opening = t["pick"] if t["pick"] is not None else read[-1]
    return total


def oracle(turns: list[dict[str, Any]]) -> int:
    opening, total = "speed", 0
    for t in turns:
        total += 4 + (1 if t["pick"] is not None and t["pick"] == opening else 0)
        opening = t["pick"] if t["pick"] is not None else opening
    return total


def fixed(order: tuple[str, ...] | list[str]) -> Order:
    return lambda rest: [f for f in order if f in rest]


def main() -> None:
    card = sys.argv[1] if len(sys.argv) > 1 else "[Hot☆Summer Night] Maruzensky"
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 20
    tr = trainee(card)
    spec = _sim_deck("live", 4, card)
    turns: list[dict[str, Any]] = []
    for seed in range(n):
        player = Recorder(SimConfig().scenario(tr.plan.distance), True)
        player.play(C.Career(tr, C.CareerConfig(deck=deck_from(spec, tr.plan.character)), seed=seed))
        turns += player.scans
    picks = collections.Counter(t["pick"] or t["kind"] for t in turns)
    print(f"{card}: {n} careers, {len(turns)} training-screen turns ({len(turns) / n:.1f} per career)")
    print("picks:", dict(picks.most_common()))
    freq = [f for f, _ in picks.most_common() if f in FACILITIES]
    likely_last = [*reversed(freq), *(f for f in FACILITIES if f not in freq)]
    for name, order, bound in (
        ("today (speed..wit)", fixed(FACILITIES), False),
        ("most-picked last", fixed(likely_last), False),
        ("today + bound", fixed(FACILITIES), True),
        ("most-picked last + bound", fixed(likely_last), True),
    ):
        print(f"  {name:28s} {selects(turns, order, bound) / n:.0f} selects per career")
    print(f"  {'oracle (best possible)':28s} {oracle(turns) / n:.0f} selects per career")


if __name__ == "__main__":
    main()
