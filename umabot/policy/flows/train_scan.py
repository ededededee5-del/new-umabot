"""The training screen (M4 Task 9): read each facility, decide once all five are read, then train or go back.

The flow keys on what the screen shows and on the turn's scratch, never on what it sent: a fresh policy on this
screen (after a resume or a recovery) has no scans and no decision, so it scans again before it trains.
"""

from __future__ import annotations

from functools import cache

from umabot.core.state import FacilityRead, TurnState
from umabot.device.packets.turn import packet_facility_reads
from umabot.navigation.navigator import Observation
from umabot.perception.readers.base import Unsure
from umabot.policy.flows.base import FlowContext, pause
from umabot.policy.planner.turn import FACILITIES, TurnDecider
from umabot.policy.value.rating import RatingTables
from umabot.supervisor.bot import Do, Hold, Step

MAX_UNSURE = 3  # facility reads refused in a row before the flow pauses
UNSURE_WAIT_S = 0.5  # a refusal is usually the panel still sliding in: look again


@cache
def rating_tables() -> RatingTables:
    return RatingTables.load()


class TrainScanFlow:
    def __init__(self, decider: TurnDecider | None = None) -> None:
        self._decider = decider

    def step(self, obs: Observation, fx: FlowContext) -> Step:
        state = self._turn_state(fx)
        if state is None:
            return Do("back_training")  # the turn is unknown (a resume): read it on the turn screen first
        scratch = fx.scratch
        try:
            read = fx.readers.facility(obs.frame, scratch.expect)
        except Unsure as e:
            crossed = self._unreadable(obs, fx, state, e)
            if crossed is not None:
                return crossed
            scratch.unsure += 1
            if scratch.unsure >= MAX_UNSURE:
                pause(fx, obs, f"turn {state.turn}: the training screen was unreadable {scratch.unsure} times: {e}")
            fx.log(f"scan: unreadable ({scratch.unsure}/{MAX_UNSURE}): {e}")
            return Hold(UNSURE_WAIT_S)
        scratch.unsure = 0
        scratch.scans[read.facility] = read
        decision = scratch.decision
        source = "screen"
        if decision is None and fx.cfg.packet_facilities and self._from_packets(fx, state, read):
            source = "packets"
        if decision is None:
            for f in FACILITIES:
                if f not in scratch.scans:
                    scratch.expect = f
                    return Do(f"select_{f}")
            decider = self._decider_for(fx)
            try:
                st = fx.scenario.scenario_state(state)
            except Unsure as e:
                pause(fx, obs, f"turn {state.turn}: the scenario state is unsure: {e}")
            decision = decider.decide(state, st, fx.store.memory, scratch.scans)
            scratch.decision = decision
            inputs: dict[str, object] = {
                "energy": state.energy,
                "mood": int(state.mood),
                "phase": st.phase,
                "camp": st.camp,
                "scans": {f: [r.failure, r.level, dict(r.gains)] for f, r in scratch.scans.items()},
                "source": source,
            }
            fx.decisions.write(state.turn, obs.screen.value, decision, inputs=inputs)
        chosen = decision.chosen
        if chosen.kind != "train" or chosen.facility is None:
            return Do("back_training")
        if read.facility == chosen.facility:
            return Do("train")
        scratch.expect = chosen.facility
        return Do(f"select_{chosen.facility}")

    def _unreadable(self, obs: Observation, fx: FlowContext, state: TurnState, err: Unsure) -> Step | None:
        """A selected facility whose read is refused (live 2026-11-22, Maruzensky turn 77: an "8" under the glyph
        margin, three times), when this turn's packets are in (career.packet_facilities); None leaves the usual
        retries and pause. With the turn decided and the facility's gains known, the banner alone must name the pick
        before Train. Undecided, at the last retry, another facility is read instead: when it matches the packets,
        they give all five (`_from_packets`), the unreadable one included. Nothing is guessed: the packets count only
        once the screen agrees with them on a facility, and Train only on a banner that names the pick."""
        scratch = fx.scratch
        if not fx.cfg.packet_facilities:
            return None
        pt = fx.readers.packet_turn()
        if pt is None or pt.turn != state.turn:
            return None
        decision = scratch.decision
        if decision is not None:
            pick = decision.chosen.facility
            if decision.chosen.kind != "train" or pick is None or pick not in scratch.scans:
                return None
            try:
                shown, _ = fx.readers.selected(obs.frame)
            except Unsure:
                return None
            if shown != pick:
                return Do(f"select_{pick}")
            fx.log(f"scan: {pick} unreadable ({err}); its banner names the pick, its gains are the packet's: Train")
            return Do("train")
        if scratch.unsure + 1 < MAX_UNSURE:
            return None
        try:
            shown, _ = fx.readers.selected(obs.frame)
        except Unsure:
            return None
        scratch.unreadable.add(shown)
        other = next((f for f in FACILITIES if f not in scratch.unreadable and f not in scratch.scans), None)
        if other is None:
            return None
        fx.log(f"scan: {shown} unreadable 3 times ({err}); reading {other} to check this turn's packets instead")
        scratch.unsure = 0
        scratch.expect = other
        return Do(f"select_{other}")

    def _from_packets(self, fx: FlowContext, state: TurnState, read: FacilityRead) -> bool:
        """Speed (career.packet_facilities): the facilities not read yet come from the game's packets when the packet
        is this turn's and the facility on screen reads exactly as the packet has it (gains and failure). Anything
        else leaves the scan as it was: the screen stays the source and nothing is guessed."""
        pt = fx.readers.packet_turn()
        if pt is None or pt.turn != state.turn:
            return False
        reads = packet_facility_reads(pt)
        mine = reads.get(read.facility)
        if mine is None or mine.gains != read.gains or mine.failure != read.failure or set(reads) != set(FACILITIES):
            fx.log(f"scan: the packets disagree with the screen on {read.facility}; scanning")
            return False
        for f, r in reads.items():
            fx.scratch.scans.setdefault(f, r)
        fx.log(f"scan: {read.facility} matches the packets; the other facilities come from them")
        return True

    def _turn_state(self, fx: FlowContext) -> TurnState | None:
        """The turn being played: the turn screen read this turn, or the last one saved in the memory (a resume that
        starts here has no turn yet, so any saved one stands; otherwise it must be this turn's)."""
        state = fx.scratch.state
        if state is not None:
            return state
        saved = fx.store.memory.last_state
        if saved is not None and fx.ctx.turn in (None, saved.turn):
            return saved
        return None

    def _decider_for(self, fx: FlowContext) -> TurnDecider:
        if self._decider is not None:
            return self._decider
        return TurnDecider(fx.scenario, rating_tables(), fx.plan, fx.scenario.scorer)
