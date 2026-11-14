"""Events (M4 Task 10): turn Skip on (Quick stays as it is), show the effects panel, and pick a choice.

On the event text the flow only advances (after tapping each toggle at most once per turn, so a toggle that does not
change never loops). On a choice screen it reads the panel, scores the choices and taps the pick. When the panel can't
be shown or read, or a choice isn't understood, it takes the top choice and says so: the decision is `default`, the
career's `event_defaults` counts it and the frame is saved as `event_default` (design call 1).
"""

from __future__ import annotations

from umabot.core.state import EventRead
from umabot.navigation.navigator import Observation
from umabot.perception.classify.screens import Screen
from umabot.perception.readers.base import Unsure
from umabot.policy.events.chooser import EventChooser, EventPick
from umabot.policy.events.menu import menu_choice
from umabot.policy.flows.base import FlowContext
from umabot.policy.value.rating import RatingTables
from umabot.supervisor.bot import Do, Step
from umabot.telemetry.anomaly import save_anomaly

CHOICE_EDGES = ("choose_top", "choose_2", "choose_3", "choose_4", "choose_5")  # choice n is CHOICE_EDGES[n - 1]


class EventFlow:
    def __init__(self) -> None:
        self._chooser: EventChooser | None = None

    def step(self, obs: Observation, fx: FlowContext) -> Step:
        if obs.screen is Screen.EVENT_DIALOGUE:
            return self._dialogue(obs, fx)
        return self._choice(obs, fx)

    def _dialogue(self, obs: Observation, fx: FlowContext) -> Step:
        try:
            toggles = fx.readers.skip_quick(obs.frame)
        except Unsure:
            return Do("advance_event")
        # Each tap moves Skip one step (off -> x1 -> x2); x2 skips whole events (owner's old UmaBot,
        # decide/dialogs.py: ~80% of a career's clicks were story taps). Two taps a turn at most, so a toggle that
        # doesn't change never loops.
        if not toggles.skip_x2 and fx.scratch.skip_taps < 2:
            fx.scratch.skip_taps += 1
            return Do("event_skip_on")
        # Quick is never tapped: only its greyed look was recorded, so on and off can't be told apart, and a tap
        # ended the event at once (live 2026-11-14). It stays as the owner set it.
        return Do("advance_event")

    def _choice(self, obs: Observation, fx: FlowContext) -> Step:
        ev: EventRead | None = None
        why = ""
        try:
            ev = fx.readers.event(obs.frame)
        except Unsure as e:
            if e.field == "panel" and not fx.scratch.effects_shown and fx.readers.has(obs.frame, "effects_button"):
                fx.scratch.effects_shown = True
                return Do("show_effects")
            why = f"unsure: {e}"
        pick = self._get_chooser(fx).choose(ev, fx.store.memory.last_state)
        if pick.layer == "default":
            menu = self._menu(obs, fx)
            if menu is not None:
                return menu
        last = pick.layer == "default" and fx.scratch.default_choices % 2 == 1
        self._log(pick, ev, why, obs, fx, last)
        if pick.layer == "default":
            fx.scratch.default_choices += 1
            fx.store.bump("event_defaults")
            save_anomaly(fx.run_dir, obs.frame, "event_default")
        # Unread choices repeating on one turn are most likely a menu event come back, so repeats alternate top and
        # last. The Grand Concert tutorial (live 2026-11-14): the top row replayed a topic for 5 hours; the last
        # ("That's all, thank you.") then asks "Are you sure?", where the last row ("On second thought...") loops
        # back and the top ("Yep!") ends it. Anything longer stops at MAX_STEPS_PER_TURN.
        return Do("choose_last") if last else Do(CHOICE_EDGES[pick.index - 1])

    def _menu(self, obs: Observation, fx: FlowContext) -> Step | None:
        """A menu event answered by its row labels (the Grand Concert tutorial), or None."""
        try:
            labels = fx.readers.choice_labels(obs.frame)
        except Unsure:
            return None
        found = menu_choice(labels)
        if found is None or found[0] > len(CHOICE_EDGES):
            return None
        index, rule = found
        fx.decisions.write(
            fx.ctx.turn,
            obs.screen.value,
            layer="override",  # a fixed rule by label, like the scenario overrides
            chosen=f"choice:{index}",
            rules=[rule],
            inputs={"labels": list(labels)},
        )
        return Do(CHOICE_EDGES[index - 1])

    def _get_chooser(self, fx: FlowContext) -> EventChooser:
        if self._chooser is None:
            self._chooser = EventChooser(
                RatingTables.load(), fx.scenario.event_weights(), fx.scenario.event_overrides()
            )
        return self._chooser

    def _log(
        self, pick: EventPick, ev: EventRead | None, why: str, obs: Observation, fx: FlowContext, last: bool = False
    ) -> None:
        inputs: dict[str, object] = {"title": ev.title if ev else None}
        if ev is not None:
            inputs["choices"] = [
                {
                    "index": c.index,
                    "label": c.label,
                    "parsed": c.parsed,
                    "effects": [f"{e.kind}:{e.key}{e.amount:+d}" for e in c.effects],
                }
                for c in ev.choices
            ]
        if pick.values:
            inputs["values"] = list(pick.values)
        if why:
            inputs["why"] = why
        elif pick.layer == "default":
            inputs["why"] = "a choice was not understood" if ev is not None else "no read"
        fx.decisions.write(
            fx.ctx.turn,
            obs.screen.value,
            layer=pick.layer,
            chosen="choice:last" if last else f"choice:{pick.index}",
            rules=pick.rules,
            inputs=inputs,
        )
