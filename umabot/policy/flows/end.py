"""The end of the career (M4.1 Task 12, E3/E4): Career complete, its Finish confirm, and the Career Rank screen.

Points left at Finish are lost (the confirm says so), so `career_complete` spends them first, in the owner's old
UmaBot's order (uma_ref/own/umabot @ 68f5fb9, uma_bot/game/decide/dialogs.py `_career_end`; the owner's own code):
1. Lessons, once (M4.2): LessonsFlow reads the real totals on the Lessons screen, learns what they allow and backs
   out here; it backs straight out when nothing is affordable (the Career complete screen's "Remaining Performance
   Points" row has no reader, so whether they buy something is decided there). Techniques give skill points: first.
2. Skills, once (M4.3): the skill list's flow decides what to buy. SKILLS HOOK: until the SkillsFlow (built in
   parallel) is mapped to Screen.SKILL_LIST in policy/career.py `default_flows`, that flow is BackFlow, which backs
   straight out to Career complete (graph back_skills), so nothing is bought. `skills_due` is where a skill-points
   check goes (the old bot: 60+ points); today Skills opens whenever its button shows.
3. Complete Career; its Finish confirm is confirmed.
On the Career Rank screen the flow reads the rating and rank, writes the result to memory, ends the career row and
returns `Done`. The Sparks screen after it ("Reroll Sparks" costs TP; Confirm, then "Keep this set of Sparks?"
Confirm) and the Epithet dialog (its "Do not show again" box must not change) have no screen rule, template or
fixture yet (frames: datasets/dev-d 2b9653a7a158, 8bfee3ed1309, 6f4ea5823c07, 57cb98bff1cf), so they are left to the
owner (ruling 5) and nothing there is ever tapped.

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
SKILLS_BUTTON = "end_skills_button"  # Skills on the Career complete screen (graph edge career_complete_skills)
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
        scratch = fx.scratch
        if "end" not in scratch.lessons_opened and fx.readers.has(obs.frame, LESSONS_BUTTON):
            # Points left at Finish are lost (the confirm says so): spend them first, once (M4.2; dev-d: 22 Learns)
            scratch.lessons_opened.add("end")
            fx.decisions.write(turn, obs.screen.value, layer="gate", chosen="lessons", rules=(END_RULE,), inputs={})
            return Do("career_complete_lessons")
        # --- SKILLS HOOK (M4.3) -------------------------------------------------------------------------------------
        # Skill points left at Finish are lost too. The skill list's flow buys; until SkillsFlow is wired to
        # Screen.SKILL_LIST it is BackFlow, which backs straight out here (nothing bought).
        if "end" not in scratch.skills_opened and skills_due(obs, fx):
            scratch.skills_opened.add("end")
            fx.decisions.write(turn, obs.screen.value, layer="gate", chosen="skills", rules=(END_RULE,), inputs={})
            return Do("career_complete_skills")
        if not scratch.end_logged:
            lessons = "visited" if "end" in scratch.lessons_opened else f"no {LESSONS_BUTTON} on screen"
            skills = "visited" if "end" in scratch.skills_opened else f"no {SKILLS_BUTTON} on screen"
            fx.decisions.write(
                turn,
                obs.screen.value,
                layer="gate",
                chosen="complete_career",
                rules=(END_RULE,),
                inputs={"lessons": lessons, "skills": skills},
            )
            scratch.end_logged = True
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


def skills_due(obs: Observation, fx: FlowContext) -> bool:
    """SKILLS HOOK: whether Career complete opens Skills (once). The SkillsFlow (M4.3) puts its skill-points check here
    (the old UmaBot opened Skills at 60+ points); until then, whenever the Skills button shows."""
    return fx.readers.has(obs.frame, SKILLS_BUTTON)
