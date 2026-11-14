"""Races and goals (M4.1 Task 11): the race day, the race list, the entry dialog and the screens after the race.

Like every flow this keys on what the screen shows and on the turn's scratch, never on what it sent. A race list seen
again after a confirmed entry waits for the race to load (`scratch.race_entered`); it never enters twice. The list is
read with the policy's own reader; a refusal is looked at again twice (a list sliding in or fading) and then pauses.

What the list is for comes from the memory's goal, which the turn screen's goal line set (`TurnFlow`):
- a race goal: the selected race must be the goal's (the Goal ribbon or the banner name, `GoalPlanner.name_matches`),
  otherwise the flow pauses with the frame and sends nothing (Review Focus 3);
- a fan goal: this is a fan check (GC-RACE-02). The fans are written to the memory, the goal is marked met when they
  are there, otherwise the best fit race is selected and entered.

No Escape and no guessing after the race: `view_results` and `tap_placing` pause on an unknown screen (plan ruling 3).
"""

from __future__ import annotations

from umabot.core.state import Goal, RaceListRead
from umabot.navigation.navigator import Observation
from umabot.perception.classify.screens import Screen
from umabot.perception.readers.base import Unsure
from umabot.perception.readers.goal import goal_label
from umabot.perception.readers.race_list import rows_label
from umabot.policy.flows.base import FlowContext, first_present, pause
from umabot.policy.planner.races import FAN_RULE, GoalPlanner
from umabot.supervisor.bot import Cancel, Confirm, Do, Hold, Step

MAX_UNSURE = 3  # race list reads refused in a row before the flow pauses
UNSURE_WAIT_S = 0.5
MAX_ROW_TAPS = 2  # taps on one race row that left another row selected before the flow pauses
GOAL_RACE_RULE = "M4-GOAL-RACE"
RESULT_BUTTONS = ("result_next", "result_next_chibi")


class RaceFlow:
    def step(self, obs: Observation, fx: FlowContext) -> Step:
        if obs.dialog is not None:
            return self._entry_dialog(obs, fx)
        match obs.screen:
            case Screen.RACE_DAY:
                if fx.scratch.race_entered:
                    pause(fx, obs, "a race day while the last race's entry stands: the entry did not start a race")
                return Do("race_day")
            case Screen.RACE_LIST:
                return self._race_list(obs, fx)
            case Screen.PADDOCK:
                return Do("view_results")
            case Screen.RACE_PLACING:
                return Do("tap_placing")
            case Screen.RESULT:
                return Do(first_present(fx, obs, RESULT_BUTTONS))
        pause(fx, obs, f"the race flow has no step for {obs.screen.value}")

    # --- the entry dialog --------------------------------------------------------------------------------------------

    def _entry_dialog(self, obs: Observation, fx: FlowContext) -> Step:
        """Confirm the entry this run opened; any other race dialog is cancelled."""
        assert obs.dialog is not None
        if obs.dialog.id != "race_entry" or fx.ctx.opened != "race_entry":
            return Cancel()
        if not fx.scratch.race_entered:
            fx.scratch.race_entered = True
            fx.store.bump("races_run")
        return Confirm()

    # --- the race list -----------------------------------------------------------------------------------------------

    def _race_list(self, obs: Observation, fx: FlowContext) -> Step:
        scratch = fx.scratch
        if scratch.race_entered:
            return Do("race_start_wait")  # confirmed already: the race is loading, never enter twice
        try:
            read = fx.readers.race_list(obs.frame)
        except Unsure as e:
            scratch.unsure += 1
            if scratch.unsure >= MAX_UNSURE:
                pause(fx, obs, f"turn {fx.ctx.turn}: the race list was unreadable {scratch.unsure} times: {e}")
            fx.log(f"race list: unreadable ({scratch.unsure}/{MAX_UNSURE}): {e}")
            return Hold(UNSURE_WAIT_S)
        scratch.unsure = 0
        goal = fx.store.memory.goal
        if goal is None:
            pause(fx, obs, "the race list is open but no goal is known (the turn screen's goal line was never read)")
        planner = GoalPlanner(fx.plan, fx.scenario.races)
        if goal.kind == "race":
            return self._goal_race(obs, fx, planner, goal, read)
        return self._fan_check(obs, fx, planner, goal, read)

    def _goal_race(
        self, obs: Observation, fx: FlowContext, planner: GoalPlanner, goal: Goal, read: RaceListRead
    ) -> Step:
        if not planner.name_matches(goal, read):
            seen = read.selected_name or f"{read.selected_row.grade} {read.selected_row.distance_m} m, no Goal ribbon"
            pause(fx, obs, f"race {seen} is not the goal {goal.race}")
        inputs = {"goal": goal_label(goal), "rows": rows_label(read.rows), "ribbon": read.selected_row.goal}
        fx.decisions.write(
            fx.ctx.turn, obs.screen.value, layer="gate", chosen="race", rules=(GOAL_RACE_RULE,), inputs=inputs
        )
        return Do("enter_race")

    def _fan_check(
        self, obs: Observation, fx: FlowContext, planner: GoalPlanner, goal: Goal, read: RaceListRead
    ) -> Step:
        assert goal.fans is not None
        if fx.store.memory.fans != read.fans:
            fx.store.update(fans=read.fans)
        pick = planner.fan_choice(goal, read)
        inputs: dict[str, object] = {
            "goal": goal_label(goal),
            "fans": read.fans,
            "needed": goal.fans,
            "rows": rows_label(read.rows),
            "turns_left": fx.scratch.state.goal_turns_left if fx.scratch.state is not None else None,
        }
        if pick is None:
            fx.store.update(goal_met=goal_label(goal))
            fx.decisions.write(
                fx.ctx.turn, obs.screen.value, layer="gate", chosen="back", rules=(FAN_RULE,), inputs=inputs
            )
            return Do("back_races")
        if not pick.row.selected:
            if fx.scratch.failures["race_row"] >= MAX_ROW_TAPS:
                pause(fx, obs, f"race_row_{pick.index} was tapped {MAX_ROW_TAPS} times and another row stays selected")
            fx.scratch.failures["race_row"] += 1
            fx.decisions.write(
                fx.ctx.turn,
                obs.screen.value,
                layer="gate",
                chosen=f"race_row_{pick.index}",
                rules=(pick.rule,),
                inputs=inputs,
            )
            return Do(f"race_row_{pick.index}")
        fx.decisions.write(
            fx.ctx.turn, obs.screen.value, layer="gate", chosen="race", rules=(pick.rule,), inputs=inputs
        )
        return Do("enter_race")
