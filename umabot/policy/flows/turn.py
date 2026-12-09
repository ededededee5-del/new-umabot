"""The Career turn screen and the confirm dialogs of the turn's actions (M4 Task 9).

`TurnFlow` takes a gate if one applies, otherwise opens Training so `TrainScanFlow` can scan and decide. When a
decision already exists for the turn (made in an earlier visit) it carries the decision out. It decides from the
screen plus the scratch and memory, never from "what I sent last", so a resume or a recovery repeats nothing.
`ConfirmFlow` answers the commit dialogs: Confirm only the one the decision asked for, Cancel any other.
"""

from __future__ import annotations

from umabot.core.state import TurnState
from umabot.navigation.navigator import Observation
from umabot.perception.readers.base import Unsure
from umabot.perception.readers.goal import goal_label
from umabot.policy.flows.base import FlowContext, pause
from umabot.policy.flows.lessons import LESSONS_RULE, lessons_due
from umabot.policy.flows.skills import open_from_turn, skills_due
from umabot.policy.planner.races import FAN_RULE, goal_planner
from umabot.policy.scenarios.base import ScenarioState
from umabot.policy.types import Candidate, TurnDecision
from umabot.supervisor.bot import Cancel, Confirm, Do, Step

GATE_EDGES = ("rest", "recreation", "rest_recreation", "infirmary")  # a gate's action kind is its graph edge's id
# Recreation opened a dialog nobody knows (plan ruling 6): Rest instead. Its partner picker is a screen of its own now
# (umabot/policy/flows/recreation.py); this stays for anything else Recreation might open.
NO_RECREATION_RULE = "M4-NO-RECREATION"
LOCK_RACES = "lock_races"  # the padlock on Races (graph open_races guard)
# the dialog each action opens -> the action it belongs to, and the memory counter a confirmed one bumps
DIALOG_ACTION = {
    "rest_confirm": "rest",
    "recreation_confirm": "recreation",
    "rest_recreation_confirm": "rest_recreation",
    "infirmary_confirm": "infirmary",
}
ACTION_COUNTER = {
    "rest": "rests_used",
    "rest_recreation": "rests_used",  # the camp's merged button is the Rest (GC-ENERGY-04)
    "recreation": "recreations_used",
    "infirmary": "infirmary_used",
}
UNREGISTERED_RECREATION = "unregistered_dialog:recreation"


def _record_legacy(fx: FlowContext, turn: int) -> None:
    """CM23 C3: this turn's packet's legacy ids and aptitudes into career memory, when they changed. Only a packet of
    this very turn counts; nothing is decided from them."""
    pt = fx.readers.packet_turn()
    if pt is None or pt.turn != turn:
        return
    mem = fx.store.memory
    changes: dict[str, object] = {}
    if pt.legacy_ids is not None and mem.legacy_ids != pt.legacy_ids:
        changes["legacy_ids"] = pt.legacy_ids
    if pt.aptitudes is not None and mem.aptitudes != pt.aptitudes:
        changes["aptitudes"] = pt.aptitudes
    if changes:
        fx.store.update(**changes)
        fx.log(f"turn {turn}: recorded from the packets: {', '.join(f'{k} {v}' for k, v in changes.items())}")


class TurnFlow:
    def step(self, obs: Observation, fx: FlowContext) -> Step:
        state = fx.ctx.state
        if state is None:
            pause(fx, obs, "no turn state: the turn screen was not read")
        fx.scratch.state = state
        if fx.store.memory.last_state != state:
            fx.store.update(last_state=state)
        _record_legacy(fx, state.turn)
        try:
            st = fx.scenario.scenario_state(state)
        except Unsure as e:
            pause(fx, obs, f"turn {state.turn}: the scenario state is unsure: {e}")
        inputs = _inputs(state, st)
        if fx.ctx.recovered == UNREGISTERED_RECREATION:
            fx.scratch.no_recreation = True
        try:
            goal = fx.readers.goal(state.goal_text)
        except Unsure as e:
            pause(fx, obs, f"turn {state.turn}: the goal line {state.goal_text!r} is not understood: {e}")
        if fx.store.memory.goal != goal:
            fx.store.update(goal=goal)
        decision = fx.scratch.decision
        visited = fx.store.memory.infirmary_turn == state.turn
        if decision is not None and decision.chosen.kind == "infirmary" and visited:
            decision = fx.scratch.decision = None  # visited this turn already: the gates decide again (M4-INFIRMARY)
        if decision is None and lessons_due(state, st.lessons_open, fx):
            fx.scratch.lessons_opened.add("turn")  # once a turn: Lessons backs out to here when it is done (M4.2)
            perf = {"performance": state.performance}
            fx.decisions.write(
                state.turn, obs.screen.value, layer="gate", chosen="lessons", rules=(LESSONS_RULE,), inputs=perf
            )
            return Do("open_lessons")
        if decision is None and (why := skills_due(state, fx)) is not None:
            return open_from_turn(state, why, obs, fx)  # M4.3: SkillsFlow backs out to here when it is done
        # Races locked (before the debut, live 2026-11-16 turn 11): no race list to look at
        if decision is None and not fx.scratch.fan_checked and not fx.readers.has(obs.frame, LOCK_RACES):
            planner = goal_planner(fx.plan, fx.scenario)
            if planner.needs_fan_check(goal, state, fx.store.memory):
                fx.scratch.fan_checked = True  # once a turn: the list is looked at, then the turn goes on as usual
                check = {**inputs, "goal": goal_label(goal), "turns_left": state.goal_turns_left}
                fx.decisions.write(
                    state.turn, obs.screen.value, layer="gate", chosen="fan_check", rules=(FAN_RULE,), inputs=check
                )
                # Do, not Go: the warning about a third race in a row comes back to the policy (open_races opens it)
                # instead of being Escaped by a walk that then sends Races again (live 2026-11-20 05:59)
                return Do("open_races")
        if decision is None:
            decision = fx.scenario.gates(state, st, fx.store.memory)
            if decision is None:
                fx.decisions.write(state.turn, obs.screen.value, layer="gate", chosen="scan", inputs=inputs)
                fx.scratch.expect = None
                return Do("open_training")
            fx.scratch.decision = decision
            fx.decisions.write(state.turn, obs.screen.value, decision, inputs=inputs)
        if decision.chosen.kind == "recreation" and fx.scratch.no_recreation:
            decision = _rest_instead(st)
            fx.scratch.decision = decision
            fx.decisions.write(state.turn, obs.screen.value, decision, inputs=inputs)
        return _carry_out(decision, st, obs, fx)


def _inputs(state: TurnState, st: ScenarioState) -> dict[str, object]:
    return {
        "energy": state.energy,
        "mood": int(state.mood),
        "infirmary_active": state.infirmary_active,
        "phase": st.phase,
        "camp": st.camp,
    }


def _rest_instead(st: ScenarioState) -> TurnDecision:
    c = Candidate(kind="rest_recreation" if st.camp else "rest", rules=(NO_RECREATION_RULE,))
    return TurnDecision(chosen=c, layer="gate", candidates=(c,), rules=c.rules)


def _carry_out(decision: TurnDecision, st: ScenarioState, obs: Observation, fx: FlowContext) -> Step:
    kind = decision.chosen.kind
    if kind == "train":
        fx.scratch.expect = None
        return Do("open_training")
    if kind == "rest":
        return Do("rest_recreation" if st.camp else "rest")
    if kind in GATE_EDGES:
        return Do(kind)
    pause(fx, obs, f"turn {fx.scratch.turn}: the decision {decision.chosen.key} can't be carried out by this flow")


class ConfirmFlow:
    """A commit dialog of the turn: Confirm when it is the one the decision asked for, otherwise Cancel."""

    def step(self, obs: Observation, fx: FlowContext) -> Step:
        assert obs.dialog is not None
        action = DIALOG_ACTION.get(obs.dialog.id)
        decision = fx.scratch.decision
        if action is None or decision is None or not _asked_for(decision.chosen.kind, action):
            return Cancel()
        fx.store.bump(ACTION_COUNTER[action])
        if action == "infirmary":
            # old UmaBot (uma_bot/game/decide/home.py at 68f5fb9) kept `infirmary_turn`: one visit a turn, never a loop
            fx.store.update(infirmary_turn=fx.scratch.turn)
        return Confirm()


def _asked_for(kind: str, action: str) -> bool:
    """A `rest` decision is taken on the camp's merged button too (`rest_recreation`)."""
    return kind == action or (kind == "rest" and action == "rest_recreation")
