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
presses Next. Then, as the owner walked it (datasets/dev-d, the Career Rank to Home; the old UmaBot stopped at
Complete Career and closed only the Career Complete and Story Unlocked popups, reader.py 68f5fb9):
4. Sparks: Confirm (`keep_sparks`), then "Keep this set of Sparks?" Confirm (`sparks_keep`). Reroll Sparks costs TP
   and has no edge: never tapped. Every confirm goes through Actor.confirm and its carat guard.
5. The trainee summary popup (Close), the Epithet dialog ("Do not show again" unticked, then Confirm!), the Rewards
   Collected, Career Complete (Close, never Edit Team) and Story Unlocked popups: the navigator's registry closes them
   as they come (config/dialogs.yaml); this flow only holds when the Sparks confirm arrives on the summary popup.
6. Every result page after it (the trainee's rank, the REWARDS pages, the Event Reward): Next. A REWARDS page whose
   counters are still running has no Next: held a little, then one tap where the Next shows (`rewards_next`).
7. Home: `Done`.

Complete Career is the one step nothing can undo, so the memory's `finished` flag is set when Finish is confirmed
and the result is only read after it: a Career Rank screen with the flag unset is just another result screen. The
rank is read once (memory `final`); the result screens after it only get Next.
"""

from __future__ import annotations

from umabot.core.state import FinalResult
from umabot.navigation.navigator import Observation
from umabot.perception.classify.screens import Screen
from umabot.perception.readers.base import Unsure
from umabot.policy.flows.base import FlowContext, first_present, pause
from umabot.policy.flows.nav import NavFlow
from umabot.policy.flows.skills import skills_at_end
from umabot.policy.flows.train_scan import rating_tables
from umabot.supervisor.bot import Confirm, Do, Done, Hold, Step

END_RULE = "GC-END-03"
LESSONS_BUTTON = "end_lessons_button"  # Lessons on the Career complete screen (graph edge career_complete_lessons)
SKILLS_BUTTON = "end_skills_button"  # Skills on the Career complete screen (graph edge career_complete_skills)
MAX_UNSURE = 3  # Career Rank reads refused in a row (held) before the flow pauses
UNSURE_WAIT_S = 1.0  # the screen is still animating in
FINISH_DIALOG = "complete_career_confirm"
SPARKS_DIALOG = "sparks_keep"  # "Keep this set of Sparks?" (opened by keep_sparks)
SUMMARY_POPUP = "career_summary"  # the trainee summary the Sparks confirm arrives on: the navigator closes it
NEXT_EDGES = ("result_next", "result_next_chibi")
POPUP_HOLD_S = 0.5  # an info popup the policy is shown: the navigator's next look closes it
REWARDS_HOLDS = 2  # looks at a REWARDS page with no Next (its counters running) before one tap where Next shows
REWARDS_WAIT_S = 2.0


class EndFlow:
    def step(self, obs: Observation, fx: FlowContext) -> Step:
        if obs.dialog is not None:
            return self._dialog(obs, fx)
        match obs.screen:
            case Screen.RESULT:
                return self._result(obs, fx)
            case Screen.SPARKS:
                return self._sparks(obs, fx)
            case Screen.REWARDS:
                return self._rewards(fx)
            case Screen.HOME:
                return self._home(obs, fx)
        return self._complete(obs, fx)

    def _dialog(self, obs: Observation, fx: FlowContext) -> Step:
        assert obs.dialog is not None
        did = obs.dialog.id
        if did == FINISH_DIALOG:
            fx.store.update(finished=True)
            return Confirm()
        if did == SPARKS_DIALOG:  # the run opened it (keep_sparks); the navigator refuses any other
            return Confirm()
        if did == SUMMARY_POPUP:
            return Hold(POPUP_HOLD_S)
        pause(fx, obs, f"the end flow has no step for dialog {did}")

    def _turn(self, fx: FlowContext) -> int:
        state = fx.store.memory.last_state
        return state.turn if state is not None else fx.scratch.turn

    def _result(self, obs: Observation, fx: FlowContext) -> Step:
        if fx.store.memory.final is None:
            return self._rank(obs, fx)
        return Do(first_present(fx, obs, NEXT_EDGES))  # the pages after the Career Rank: Next

    def _sparks(self, obs: Observation, fx: FlowContext) -> Step:
        """Keep the sparks: Confirm. Reroll Sparks (it costs TP) has no edge and is never tapped."""
        last = fx.decisions.last
        if last is None or last.chosen != "keep_sparks":
            fx.decisions.write(
                self._turn(fx), obs.screen.value, layer="gate", chosen="keep_sparks", rules=(END_RULE,), inputs={}
            )
        return Do("keep_sparks")

    def _rewards(self, fx: FlowContext) -> Step:
        """A REWARDS page without its Next: its counters are still running. Hold, then one tap where Next shows."""
        scratch = fx.scratch
        if scratch.rewards_holds < REWARDS_HOLDS:
            scratch.rewards_holds += 1
            return Hold(REWARDS_WAIT_S)
        scratch.rewards_holds = 0
        return Do("rewards_next")

    def _home(self, obs: Observation, fx: FlowContext) -> Step:
        if not fx.store.memory.finished:
            return NavFlow().step(obs, fx)  # not the end of a career: on to the turn screen
        fx.log("career over: back on Home")
        return Done()

    def _complete(self, obs: Observation, fx: FlowContext) -> Step:
        turn = self._turn(fx)
        scratch = fx.scratch
        if "end" not in scratch.lessons_opened and fx.readers.has(obs.frame, LESSONS_BUTTON):
            # Points left at Finish are lost (the confirm says so): spend them first, once (M4.2; dev-d: 22 Learns)
            scratch.lessons_opened.add("end")
            fx.decisions.write(turn, obs.screen.value, layer="gate", chosen="lessons", rules=(END_RULE,), inputs={})
            return Do("career_complete_lessons")
        # --- SKILLS HOOK (M4.3) -------------------------------------------------------------------------------------
        # Skill points left at Finish are lost too. The skill list's flow buys; until SkillsFlow is wired to
        # Screen.SKILL_LIST it is BackFlow, which backs straight out here (nothing bought).
        open_list = skills_at_end(obs, fx)  # SkillsFlow (M4.3): opens the list once; it backs out here when done
        if open_list is not None:
            return open_list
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
            chosen="career_rank",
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
        return Do(first_present(fx, obs, NEXT_EDGES))  # on to the Sparks
