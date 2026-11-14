"""The end of the career (M4.1 Task 12, E3/E4): Career complete, its Finish confirm, and the Career Rank screen.

`career_complete` first opens Lessons once (M4.2: the points left are lost at Finish; LessonsFlow spends them and
backs out here), then taps Complete Career (skills are still left unbought: M4.3),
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
LESSONS_BUTTON = "end_lessons_button"  # Lessons on the Career complete screen (graph edge career_complete_lessons)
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
        state = fx.store.memory.last_state
        turn = state.turn if state is not None else fx.scratch.turn
        if "end" not in fx.scratch.lessons_opened and fx.readers.has(obs.frame, LESSONS_BUTTON):
            # Points left at Finish are lost (the confirm says so): spend them first, once (M4.2; dev-d: 22 Learns)
            fx.scratch.lessons_opened.add("end")
            fx.decisions.write(turn, obs.screen.value, layer="gate", chosen="lessons", rules=(END_RULE,), inputs={})
            return Do("career_complete_lessons")
        if not fx.scratch.end_logged:
            lessons = "visited" if "end" in fx.scratch.lessons_opened else f"no {LESSONS_BUTTON} on screen"
            fx.decisions.write(
                turn,
                obs.screen.value,
                layer="gate",
                chosen="complete_career",
                rules=(END_RULE,),
                inputs={"skills": "skipped (M4.3)", "lessons": lessons},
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
