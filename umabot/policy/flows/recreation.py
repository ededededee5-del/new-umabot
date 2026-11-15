"""Recreation's partner picker (the screen Recreation opens first with a friend card in the deck).

Only a Recreation decision of this turn takes a row: the topmost friend row whose chain isn't spent, else the trainee's
row (`umabot.policy.planner.recreation`, ported from the owner's old UmaBot with AkiraVD's spent-row guard). The row's
edge opens the usual `recreation_confirm`, which `ConfirmFlow` confirms. A picker this turn didn't ask for is
cancelled; one that stays up after every row's taps, or can't be read three times running, pauses with the frame.
"""

from __future__ import annotations

from umabot.navigation.navigator import Observation
from umabot.perception.readers.base import Unsure
from umabot.policy.flows.base import FlowContext, pause
from umabot.policy.planner.recreation import pick_row
from umabot.supervisor.bot import Do, Hold, Step

MAX_UNSURE = 3  # picker reads refused in a row before the flow pauses
UNSURE_WAIT_S = 0.5


class RecreationFlow:
    def step(self, obs: Observation, fx: FlowContext) -> Step:
        scratch = fx.scratch
        decision = scratch.decision
        if decision is None or decision.chosen.kind != "recreation":
            return Do("recreation_picker_cancel")  # not this turn's choice: Cancel, like any dialog nobody asked for
        try:
            read = fx.readers.recreation_picker(obs.frame)
        except Unsure as e:
            scratch.picker_unsure += 1
            if scratch.picker_unsure >= MAX_UNSURE:
                pause(fx, obs, f"turn {fx.ctx.turn}: the Recreation picker was unreadable {MAX_UNSURE} times: {e}")
            fx.log(f"recreation picker: unreadable ({scratch.picker_unsure}/{MAX_UNSURE}): {e}")
            return Hold(UNSURE_WAIT_S)
        scratch.picker_unsure = 0
        pick = pick_row(read, scratch.picker_taps)
        if pick is None:
            pause(fx, obs, f"turn {fx.ctx.turn}: the Recreation picker stays up after taps on every row")
        scratch.picker_taps[pick.row] += 1
        inputs: dict[str, object] = {
            "partners": [(p.row, "spent" if p.spent else "open") for p in read.partners],
            "trainee": read.trainee,
            "taps": dict(scratch.picker_taps),
            "why": pick.reason,
        }
        fx.decisions.write(
            fx.ctx.turn,
            obs.screen.value,
            layer="gate",
            chosen=f"recreation_row_{pick.row}",
            rules=(pick.rule,),
            inputs=inputs,
        )
        return Do(f"recreation_row_{pick.row}")
