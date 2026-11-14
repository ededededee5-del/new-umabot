"""The end of the career (M4.1 Task 12, E3/E4): Career complete, its Finish confirm, and the Career Rank screen.

M4.1 spends nothing here (GC-END-03's skills and lessons come in M4.2-M4.3): `career_complete` taps Complete Career,
the Finish confirm is confirmed, and on the Career Rank screen the flow reads the rating and rank, writes the result
to memory, ends the career row and returns `Done`. The Sparks screen after it, and its "Reroll Sparks" button, are
left to whoever starts the next career (ruling 5); the Epithet dialog's "Do not show again" box is never reached.

Complete Career is the one step nothing can undo, so the memory's `finished` flag is set when Finish is confirmed
and the result is only read after it: a Career Rank screen with the flag unset is just another result screen.
"""

from __future__ import annotations

from umabot.core.state import FinalResult
from umabot.navigation.navigator import Observation
from umabot.perception.classify.screens import Screen
from umabot.perception.readers.base import Unsure
from umabot.policy.flows.base import FlowContext, pause
from umabot.policy.flows.train_scan import rating_tables
from umabot.supervisor.bot import Confirm, Do, Done, Hold, Step

END_RULE = "GC-END-03"
MAX_UNSURE = 3  # Career Rank reads refused in a row (held) before the flow pauses
UNSURE_WAIT_S = 1.0  # the screen is still animating in


class EndFlow:
    def step(self, obs: Observation, fx: FlowContext) -> Step:
        if obs.dialog is not None:  # complete_career_confirm
            fx.store.update(finished=True)
            return Confirm()
        if obs.screen is Screen.RESULT:
            return self._rank(obs, fx)
        return self._complete(obs, fx)

    def _complete(self, obs: Observation, fx: FlowContext) -> Step:
        if not fx.scratch.end_logged:
            state = fx.store.memory.last_state
            fx.decisions.write(
                state.turn if state is not None else fx.scratch.turn,
                obs.screen.value,
                layer="gate",
                chosen="complete_career",
                rules=(END_RULE,),
                inputs={"skills": "skipped (M4.2-M4.3)", "lessons": "skipped (M4.2-M4.3)"},
            )
            fx.scratch.end_logged = True
        return Do("complete_career")

    def _rank(self, obs: Observation, fx: FlowContext) -> Step:
        scratch = fx.scratch
        try:
            rank = fx.readers.career_rank(obs.frame)
        except Unsure as e:
            scratch.rank_unsure += 1
            if scratch.rank_unsure > MAX_UNSURE:
                pause(fx, obs, f"the career rank could not be read after {MAX_UNSURE} holds: {e}")
            fx.log(f"career rank unsure ({scratch.rank_unsure}/{MAX_UNSURE}): {e}")
            return Hold(UNSURE_WAIT_S)
        state = fx.store.memory.last_state
        if state is None:
            pause(
                fx, obs, "the career is finished but the last turn's stats are unknown (no last turn state in memory)"
            )
        score = rating_tables().stat_score(state.stats)
        final = FinalResult(
            rank=rank.rank, rating=rank.rating, stats=dict(state.stats), stat_score=score, residual=rank.rating - score
        )
        fx.store.update(final=final)
        fx.log(
            f"career over: rank {final.rank}, rating {final.rating}, stat score {final.stat_score}, "
            f"residual {final.residual} (skills, fans and the rest)"
        )
        fx.decisions.write(
            state.turn,
            obs.screen.value,
            layer="gate",
            chosen="done",
            rules=(END_RULE,),
            inputs={
                "rank": final.rank,
                "rating": final.rating,
                "stat_score": final.stat_score,
                "residual": final.residual,
                "stats": final.stats,
                "great_successes": fx.store.memory.great_successes,
            },
        )
        if not fx.decisions.shadow:  # a shadow run never ends the career row (it may be the real one)
            fx.decisions.db.end_career(fx.decisions.career_id)
        return Done()
