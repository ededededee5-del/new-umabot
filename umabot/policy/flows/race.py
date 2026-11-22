"""Races and goals (M4.1 Task 11): the race day, the race list, the entry dialog and the screens after the race.

Like every flow this keys on what the screen shows and on the turn's scratch, never on what it sent. A race list seen
again after a confirmed entry waits for the race to load (`scratch.race_entered`); it never enters twice. The list is
read with the policy's own reader; a refusal is looked at again twice (a list sliding in or fading) and then pauses.

What the list is for comes from the memory's goal, which the turn screen's goal line set (`TurnFlow`):
- a race goal: the goal's row is found (`GoalPlanner.goal_choice`: the Goal ribbon, the URA Finale's EX badge, or the
  banner name), selected if it isn't, and entered. With no ribbon the selected race's banner is read (slow, once per
  row) and the other row is selected to read its banner too; when no row is the goal's the flow pauses with the frame
  and never enters another race (Review Focus 3): missing a goal race ends the career;
- a fan goal: this is a fan check (GC-RACE-02). The fans are written to the memory, the goal is marked met when they
  are there, otherwise the best fit race is selected and entered.

Back from the list is taken once a turn. A second back-out, or a race day after one (its race is mandatory and Back
lands on the race day again), would loop: the flow pauses instead (old UmaBot's `race_backouts` guard).

No Escape and no guessing after the race: `view_results` and `tap_placing` pause on an unknown screen (plan ruling 3).

A lost goal race ends the career unless it is retried. The placing's tap opens the Try Again offer, which the registry
names `goal_failed` (a commit dialog, found by its `try_again_button` template; live 2026-11-16, commit 97dfe86).
`goal_retry` reads the offer (`readers.try_again`), decides with `umabot.policy.planner.retry` (ported from the old
UmaBot's `race_result`: only a lost goal race, only with an alarm clock, at most MAX_RETRIES_PER_RACE, nothing that
mentions carats) and returns `Confirm()`, which goes through Actor.confirm and its carat guard. It pauses when the
decision is not "retry", when `career.use_alarm_clocks` is off, or when the offer can't be read. It never taps Cancel:
that gives the goal, and the career, up.

`goal_retry_hook` is the older path, for a Try Again button that shows on the placing or result screen itself instead
of as a dialog. It decides the same way, but only pauses with the decision and never taps (that path has no verified
frame). The Try Again dialog reaches `goal_retry` first.

View Results is locked (a padlock at its left) for a graded race whose trophy the account doesn't have yet (live
2026-11-14, turn 25, G3 Shinzan Kinen: the tap opened "Unlock Requirements" and the run paused). Then the race is
watched: the paddock's Race (`watch_race`), the Race Playback dialog confirmed (Portrait, "Do not show again"
unticked: the navigator's confirm), the runner list's Race! (`start_race`), and skip in the race view until the result
(`race_skip`; held while the skip button is hidden). A first win's TROPHY WON! popup is the registry's (Close).
"""

from __future__ import annotations

from umabot.core.state import Goal, RaceListRead
from umabot.navigation.navigator import Observation
from umabot.perception.classify.screens import Screen
from umabot.perception.readers.base import Unsure
from umabot.perception.readers.goal import fans_to_go, goal_label
from umabot.perception.readers.race_list import rows_label
from umabot.policy.flows.base import FlowContext, first_present, pause
from umabot.policy.planner.races import FAN_RULE, GoalPlanner, goal_planner
from umabot.policy.planner.retry import retry_choice
from umabot.supervisor.bot import Cancel, Confirm, Do, Hold, Step
from umabot.telemetry.anomaly import save_anomaly

MAX_UNSURE = 3  # race list (or banner) reads refused in a row before the flow pauses
UNSURE_WAIT_S = 0.5
MAX_ROW_TAPS = 2  # taps on one race row that left another row selected before the flow pauses
# Back taps on the race list in one turn. Adapted from the owner's old UmaBot (uma_ref/own/umabot @ 68f5fb9)
# uma_bot/game/decide/home.py lines 14-20 and uma_bot/game/plugin.py lines 391-395 (live 2026-11-03: 'planned race
# today' <-> 'no race' every 2 s). The old bot reopened up to twice; here the fan check is already once a turn, so the
# only way back to the list is a loop.
MAX_RACE_BACKOUTS = 1
GOAL_RACE_RULE = "M4-GOAL-RACE"
RETRY_OUTCOME_RULE = "M4-GOAL-RETRY-OUTCOME"
RESULT_BUTTONS = ("result_next", "result_next_chibi")
LOCK_VIEW_RESULTS = "lock_view_results"  # the padlock on a locked View Results (graph: view_results' guard)
RACE_SKIP = "race_skip"
LINEUP_RACE_LAND = "lineup_race_land"  # the landscape runner list's Race! (no Race Playback dialog: the laptop)
RACE_SKIP_LAND = "race_skip_land"  # the landscape race view's skip
NO_RACES = "no_races_text"  # the empty list's line
SKIP_WAIT_S = 0.5


class RaceFlow:
    def step(self, obs: Observation, fx: FlowContext) -> Step:
        if obs.dialog is not None and obs.dialog.id == "goal_failed":
            return goal_retry(obs, fx)
        if obs.dialog is not None:
            return self._entry_dialog(obs, fx)
        match obs.screen:
            case Screen.RACE_DAY:
                if fx.scratch.race_entered and fx.ctx.recovered is not None:
                    # soak 2026-11-18 turn 73: a Connection Error right after the entry's confirm, a game restart, back
                    # on the race day: the entry never started a race, so it is entered again (recoveries per edge
                    # stay bounded by MAX_RECOVERIES_PER_EDGE)
                    fx.log(f"race: back on the race day after a recovery ({fx.ctx.recovered}): entering again")
                    fx.scratch.race_entered = False
                if fx.scratch.race_entered:
                    pause(fx, obs, "a race day while the last race's entry stands: the entry did not start a race")
                if fx.scratch.race_backouts:
                    pause(
                        fx,
                        obs,
                        f"turn {fx.ctx.turn}: a race day again after backing out of the race list: its race is "
                        "mandatory and reopening the list would loop",
                    )
                return Do("race_day")
            case Screen.RACE_LIST:
                return self._race_list(obs, fx)
            case Screen.PADDOCK:
                if fx.readers.has(obs.frame, LOCK_VIEW_RESULTS):
                    return Do("watch_race")  # never the locked View Results: it only opens Unlock Requirements
                return Do("view_results")
            case Screen.RACE_LINEUP:
                if fx.readers.has(obs.frame, LINEUP_RACE_LAND):
                    return Do("start_race_land")
                return Do("start_race")
            case Screen.RACE_VIEW:
                if fx.readers.has(obs.frame, RACE_SKIP):
                    return Do("race_skip")
                if fx.readers.has(obs.frame, RACE_SKIP_LAND):
                    return Do("race_skip_land")
                return Hold(SKIP_WAIT_S)  # hidden while the gate opens, dimmed while a skip plays
            case Screen.RACE_PLACING:
                goal_retry_hook(obs, fx)
                note_retry_outcome(obs, fx)
                return Do("tap_placing")
            case Screen.RESULT:
                goal_retry_hook(obs, fx)
                return Do(first_present(fx, obs, RESULT_BUTTONS))
        pause(fx, obs, f"the race flow has no step for {obs.screen.value}")

    # --- the entry dialog --------------------------------------------------------------------------------------------

    def _entry_dialog(self, obs: Observation, fx: FlowContext) -> Step:
        """Confirm the entry, or the Race Playback, this run opened; any other race dialog is cancelled."""
        assert obs.dialog is not None
        if obs.dialog.id == "race_playback" and fx.ctx.opened == "race_playback":
            return Confirm()  # the navigator selects Portrait and keeps "Do not show again" unticked first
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
        if fx.readers.has(obs.frame, NO_RACES):  # "There are no races to compete in." (live 2026-11-16 turn 13)
            return self._back(obs, fx, FAN_RULE, {"list": "empty"})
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
        planner = goal_planner(fx.plan, fx.scenario)
        # Opened for fans (scratch.fan_checked): a race goal's entry fans, its criteria line ("N fans to go") or the
        # next goal race's entry requirement (planner/entry.py) against the fans this list shows
        if scratch.fan_checked:
            criteria = fans_to_go(scratch.state.goal_criteria) if scratch.state is not None else None
            to_go = max(criteria or 0, planner.entry_short(fx.ctx.turn or 0, read.fans))
            return self._fan_check(obs, fx, planner, goal, read, to_go if goal.kind == "race" else None)
        if goal.kind == "race":
            return self._goal_race(obs, fx, planner, goal, read)
        return self._fan_check(obs, fx, planner, goal, read)

    def _goal_race(
        self, obs: Observation, fx: FlowContext, planner: GoalPlanner, goal: Goal, read: RaceListRead
    ) -> Step:
        scratch = fx.scratch
        ribbons = sum(r.goal for r in read.rows)
        if ribbons > 1:
            pause(fx, obs, f"{ribbons} rows wear the Goal ribbon ({rows_label(read.rows)}): the game draws one")
        selected = next(i for i, r in enumerate(read.rows, start=1) if r.selected)
        if read.selected_name:
            scratch.race_names[selected] = read.selected_name
        pick = planner.goal_choice(goal, read)
        if pick is None:
            # no ribbon read: the goal line's race name against the banner (old UmaBot choose_race, lines 44-49)
            name = scratch.race_names.get(selected)
            if name is None:
                try:
                    name = fx.readers.race_name(obs.frame)
                except Unsure as e:
                    scratch.name_unsure += 1
                    if scratch.name_unsure >= MAX_UNSURE:
                        pause(
                            fx,
                            obs,
                            f"turn {fx.ctx.turn}: the race banner was unreadable {scratch.name_unsure} times: {e}",
                        )
                    fx.log(f"race list: banner unreadable ({scratch.name_unsure}/{MAX_UNSURE}): {e}")
                    return Hold(UNSURE_WAIT_S)
                scratch.name_unsure = 0
                scratch.race_names[selected] = name
            read = read.model_copy(update={"selected_name": name})
            pick = planner.goal_choice(goal, read)
        inputs: dict[str, object] = {
            "goal": goal_label(goal),
            "rows": rows_label(read.rows),
            "ribbon": read.selected_row.goal,
            "names": dict(scratch.race_names),
        }
        if pick is None:
            untried = [i for i in range(1, len(read.rows) + 1) if i not in scratch.race_names]
            if not untried:
                seen = ", ".join(f"row {i} {n!r}" for i, n in sorted(scratch.race_names.items()))
                pause(
                    fx,
                    obs,
                    f"the goal {goal.race} is not on the race list ({seen}; no Goal ribbon): "
                    "missing it ends the career",
                )
            return self._select(obs, fx, untried[0], GOAL_RACE_RULE, inputs)
        inputs["match"] = pick.how
        if not pick.row.selected:
            return self._select(obs, fx, pick.index, GOAL_RACE_RULE, inputs)
        fx.decisions.write(
            fx.ctx.turn, obs.screen.value, layer="gate", chosen="race", rules=(GOAL_RACE_RULE,), inputs=inputs
        )
        return Do("enter_race")

    def _fan_check(
        self,
        obs: Observation,
        fx: FlowContext,
        planner: GoalPlanner,
        goal: Goal,
        read: RaceListRead,
        to_go: int | None = None,
    ) -> Step:
        if fx.store.memory.fans != read.fans:
            fx.store.update(fans=read.fans)
        milestone = planner.milestone_short(fx.ctx.turn or 0, read.fans)  # KB U5 (0 when off)
        pick = planner.fan_choice(goal, read, to_go, milestone)
        inputs: dict[str, object] = {
            "goal": goal_label(goal),
            "fans": read.fans,
            "milestone_short": milestone,
            "needed": goal.fans if goal.kind == "fans" else f"{to_go} to go (entry criteria)",
            "rows": rows_label(read.rows),
            "turns_left": fx.scratch.state.goal_turns_left if fx.scratch.state is not None else None,
        }
        if pick is None:
            if goal.kind == "fans":
                fx.store.update(goal_met=goal_label(goal))
            return self._back(obs, fx, FAN_RULE, inputs)
        if not pick.row.selected:
            return self._select(obs, fx, pick.index, pick.rule, inputs)
        fx.decisions.write(
            fx.ctx.turn, obs.screen.value, layer="gate", chosen="race", rules=(pick.rule,), inputs=inputs
        )
        return Do("enter_race")

    # --- shared steps ------------------------------------------------------------------------------------------------

    def _select(self, obs: Observation, fx: FlowContext, index: int, rule: str, inputs: dict[str, object]) -> Step:
        """Tap race row `index`; a row that stays unselected after MAX_ROW_TAPS taps this turn pauses."""
        if fx.scratch.failures["race_row"] >= MAX_ROW_TAPS:
            pause(fx, obs, f"race_row_{index} was tapped {MAX_ROW_TAPS} times and another row stays selected")
        fx.scratch.failures["race_row"] += 1
        fx.decisions.write(
            fx.ctx.turn, obs.screen.value, layer="gate", chosen=f"race_row_{index}", rules=(rule,), inputs=inputs
        )
        return Do(f"race_row_{index}")

    def _back(self, obs: Observation, fx: FlowContext, rule: str, inputs: dict[str, object]) -> Step:
        """Back from the list, once a turn: the next back-out would only reopen the list (loop guard)."""
        if fx.scratch.race_backouts >= MAX_RACE_BACKOUTS:
            pause(
                fx,
                obs,
                f"turn {fx.ctx.turn}: the race list was backed out of {fx.scratch.race_backouts} time(s) already "
                "this turn; opening it again is a loop",
            )
        fx.scratch.race_backouts += 1
        fx.decisions.write(fx.ctx.turn, obs.screen.value, layer="gate", chosen="back", rules=(rule,), inputs=inputs)
        return Do("back_races")


class DeclineFlow:
    """A warning the bot's own tap opened and that it declines: Cancel (Escape). The 3-races-in-a-row warning (live
    2026-11-20): the turn's fan check is already marked done, so the turn goes on with training."""

    def step(self, obs: Observation, fx: FlowContext) -> Step:
        assert obs.dialog is not None
        fx.decisions.write(
            fx.ctx.turn, obs.screen.value, layer="gate", chosen="decline", inputs={"dialog": obs.dialog.id}
        )
        return Cancel()


# --- the lost-goal-race retry ----------------------------------------------------------------------------------------


def goal_retry(obs: Observation, fx: FlowContext) -> Step:
    """The Try Again offer the placing's tap opened (registry goal_failed, live 2026-11-16): decide (planner.retry:
    alarm clocks only, never carats, at most MAX_RETRIES_PER_RACE) and confirm it (Actor.confirm reads the whole view
    for "carat" first), or pause. Never Cancel: that gives the goal, and the career, up."""
    offer = fx.readers.try_again(obs.frame)
    if offer is None:
        pause(fx, obs, "the Try Again offer is open but its button or words weren't read")
    goal = fx.store.memory.goal
    goal_race = True if goal is not None and goal.kind == "race" else None
    choice = retry_choice(offer, goal_race=goal_race, goal_met=None, retries=fx.scratch.goal_retries)
    inputs: dict[str, object] = {
        "words": offer.words,
        "tries_left": offer.tries_left,
        "alarm_clock": offer.alarm_clock,
        "carat_cost": offer.carat_cost,
        "goal": goal_label(goal) if goal is not None else None,
        "retries": fx.scratch.goal_retries,
    }
    fx.decisions.write(
        fx.ctx.turn, obs.screen.value, layer="gate", chosen=choice.action, rules=(choice.rule,), inputs=inputs
    )
    if choice.action != "retry":
        pause(fx, obs, f"retry offer: {choice.reason}")
    if not fx.cfg.use_alarm_clocks:
        pause(fx, obs, f"retry offer: {choice.reason}, but career.use_alarm_clocks is off")
    fx.scratch.goal_retries += 1
    fx.scratch.race_entered = False  # the race runs again from its paddock
    fx.log(f"race: Try Again with an alarm clock (retry {fx.scratch.goal_retries}): {choice.reason}")
    return Confirm()


def goal_retry_hook(obs: Observation, fx: FlowContext) -> None:
    """A Try Again offer on screen: decide (planner.retry) and pause with the decision. Returns only when no offer is
    seen, or the decision is to go on: the caller's Next then goes ahead. Never taps (module docstring)."""
    offer = fx.readers.try_again(obs.frame)
    if offer is None:
        return
    goal = fx.store.memory.goal
    goal_race = True if goal is not None and goal.kind == "race" and fx.scratch.race_entered else None
    choice = retry_choice(offer, goal_race=goal_race, goal_met=None, retries=fx.scratch.goal_retries)
    inputs: dict[str, object] = {
        "words": offer.words,
        "tries_left": offer.tries_left,
        "alarm_clock": offer.alarm_clock,
        "carat_cost": offer.carat_cost,
        "goal": goal_label(goal) if goal is not None else None,
        "retries": fx.scratch.goal_retries,
    }
    fx.decisions.write(
        fx.ctx.turn, obs.screen.value, layer="gate", chosen=choice.action, rules=(choice.rule,), inputs=inputs
    )
    if choice.action == "next":
        return
    if choice.action == "retry":
        pause(
            fx,
            obs,
            f"{choice.reason}: decided to retry with an alarm clock, but there is no verified frame of the offer yet "
            "and its tap is never sent blind; the owner retries by hand",
        )
    pause(fx, obs, f"retry offer: {choice.reason}")  # pause and escape_pause alike: nothing is tapped here


def note_retry_outcome(obs: Observation, fx: FlowContext) -> None:
    """After a Try Again, keep the next placing screen and a decision line, once per retry: won, or lost again with no
    further offer (the game's own limit; Tenno Sho (Spring) 2026-11-16 went on with nothing showing why). Proposal 2
    of the 2026-11-16 goal-failure review. Nothing is tapped or decided here."""
    if fx.scratch.goal_retries <= fx.scratch.retry_noted:
        return
    fx.scratch.retry_noted = fx.scratch.goal_retries
    frame = save_anomaly(fx.run_dir, obs.frame, "retried_goal_race")
    goal = fx.store.memory.goal
    inputs: dict[str, object] = {
        "retries": fx.scratch.goal_retries,
        "goal": goal_label(goal) if goal is not None else None,
        "frame": str(frame) if frame is not None else None,
    }
    fx.decisions.write(
        fx.ctx.turn,
        obs.screen.value,
        layer="gate",
        chosen="placing_after_retry",
        rules=(RETRY_OUTCOME_RULE,),
        inputs=inputs,
    )
    fx.log(f"race: the placing after retry {fx.scratch.goal_retries} kept: {frame}")
