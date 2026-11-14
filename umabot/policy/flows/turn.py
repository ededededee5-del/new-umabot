"""The Career turn screen (M4.0 form): take a gate if one applies, otherwise open Training to scan it.

Task 9 completes it: the scan, the scorer and the training itself.
"""

from __future__ import annotations

from umabot.navigation.navigator import Observation
from umabot.perception.readers.base import Unsure
from umabot.policy.flows.base import FlowContext, pause
from umabot.supervisor.bot import Do, Step

GATE_EDGES = ("rest", "recreation", "rest_recreation", "infirmary")  # a gate's action kind is its graph edge's id


class TurnFlow:
    def step(self, obs: Observation, fx: FlowContext) -> Step:
        state = fx.ctx.state
        if state is None:
            pause(fx, obs, "no turn state: the turn screen was not read")
        fx.scratch.state = state
        try:
            st = fx.scenario.scenario_state(state)
        except Unsure as e:
            pause(fx, obs, f"turn {state.turn}: the scenario state is unsure: {e}")
        inputs: dict[str, object] = {
            "energy": state.energy,
            "mood": int(state.mood),
            "infirmary_active": state.infirmary_active,
            "phase": st.phase,
            "camp": st.camp,
        }
        decision = fx.scenario.gates(state, st, fx.store.memory)
        if decision is None:
            fx.decisions.write(state.turn, obs.screen.value, layer="gate", chosen="scan", inputs=inputs)
            return Do("open_training")
        edge = decision.chosen.kind
        if edge not in GATE_EDGES:
            pause(fx, obs, f"turn {state.turn}: the gate chose {decision.chosen.key}, which this flow can't take")
        fx.scratch.decision = decision
        fx.decisions.write(state.turn, obs.screen.value, decision, inputs=inputs)
        return Do(edge)
