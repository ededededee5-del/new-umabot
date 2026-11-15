"""Concerts and the result screens after them (M4.1 Task 12, R10b).

`ConcertFlow` owns the `concert` screen, the concert's start confirm and the live view. Since M4.2 it opens Lessons
once before the concert (LessonsFlow learns what the points allow: songs before a concert make its Great Success),
then starts the concert. `ResultFlow` owns the `result` screen: it counts
a concert's GREAT SUCCESS banner (a measurement, so a refusal only logs), hands the Career Rank screen to the end
flow once the career is finished, and otherwise presses whichever Next button is there.

Like the other flows these key on what the screen shows plus the turn's scratch and the memory, never on what they
sent last: a fresh policy on a result screen (a resume) has no concert in its scratch and so counts nothing.
"""

from __future__ import annotations

from umabot.navigation.navigator import Observation
from umabot.perception.classify.screens import Screen
from umabot.perception.readers.base import Unsure
from umabot.policy.flows.base import Flow, FlowContext, first_present, pause
from umabot.supervisor.bot import Confirm, Do, Hold, Step

LIVE_WAIT_S = 3.0  # the Grand Concert live: look again this often until its result shows
CONCERT_START_EDGES = ("grand_concert_start", "concert_start")  # the finale's button first: it names itself
NEXT_EDGES = ("result_next", "result_next_chibi")
CONCERT_RULE = "GC-CONCERT-02"  # the lesson step first (M4.2), then Concert
LESSONS_BUTTON = "concert_lessons"  # "Lessons" on the concert screen (graph edge concert_lessons)


class ConcertFlow:
    """`concert` -> start it; its confirm dialog -> Confirm; `concert_live` -> fast-forward to the result.

    The Grand Concert finale (live 2026-11-14, the owner's walk, dev-m4a 17:12-17:16): its Start opens Confirm
    Playback (Confirm: the navigator selects Portrait first); `on_stage` -> ON STAGE! (never its Back, which returns to
    the dialog); `grand_live` -> hold while the live plays (no skip, about two minutes); then GREAT SUCCESS -> result.
    """

    def step(self, obs: Observation, fx: FlowContext) -> Step:
        if obs.dialog is not None:
            return Confirm()  # the navigator refuses a dialog this run didn't open (a resume meets it as an interrupt)
        if obs.screen is Screen.CONCERT_LIVE:
            fx.scratch.concert = True
            return Do("concert_ff")
        if obs.screen is Screen.ON_STAGE:
            fx.scratch.concert = True
            return Do("on_stage")
        if obs.screen is Screen.GRAND_LIVE:
            fx.scratch.concert = True
            return Hold(LIVE_WAIT_S)
        return self._start(obs, fx)

    def _start(self, obs: Observation, fx: FlowContext) -> Step:
        try:
            read = fx.readers.concert_turn(obs.frame)
        except Unsure as e:
            pause(fx, obs, f"the concert screen could not be read: {e}")
        turns = fx.scenario.concert_turns()
        if read.turn not in turns or read.concert_in != 0:  # GC-CONCERT-01: a mismatch with the turn map stops
            pause(
                fx,
                obs,
                f"the concert screen reads turn {read.turn}, concert_in {read.concert_in}: not on the turn map {turns}",
            )
        if "concert" not in fx.scratch.lessons_opened and fx.readers.has(obs.frame, LESSONS_BUTTON):
            fx.scratch.lessons_opened.add("concert")  # once: Lessons backs out to this screen (graph back_lessons)
            fx.decisions.write(
                read.turn, obs.screen.value, layer="gate", chosen="lessons", rules=(CONCERT_RULE,), inputs={}
            )
            return Do("concert_lessons")
        edge = first_present(fx, obs, CONCERT_START_EDGES)
        last = fx.decisions.last
        if last is None or (last.turn, last.layer, last.chosen) != (read.turn, "gate", "concert"):
            fx.decisions.write(
                read.turn,
                obs.screen.value,
                layer="gate",
                chosen="concert",
                rules=(CONCERT_RULE,),
                inputs={"button": edge, "turn": read.turn},
            )
        fx.scratch.concert = True
        return Do(edge)


class ResultFlow:
    """`result`: the Career Rank screen when the career is finished, a concert's banner, or any other result."""

    def __init__(self, end: Flow, fallback: Flow | None = None) -> None:
        self._end = end
        self._fallback = fallback or NextFlow()

    def step(self, obs: Observation, fx: FlowContext) -> Step:
        if fx.store.memory.finished:
            return self._end.step(obs, fx)
        if fx.scratch.concert and not fx.scratch.concert_counted:
            self._count_banner(obs, fx)
        return self._fallback.step(obs, fx)

    def _count_banner(self, obs: Observation, fx: FlowContext) -> None:
        try:
            outcome = fx.readers.concert_result(obs.frame)
        except Unsure as e:
            fx.log(f"concert result not read on turn {fx.scratch.turn}: {e}")  # a measurement: never a pause
            return
        fx.scratch.concert_counted = True
        fx.log(f"concert result: {outcome}")
        if outcome == "great_success":
            fx.store.bump("great_successes")


class NextFlow:
    """Any result, goal or fan screen: press the Next button that is on it."""

    def step(self, obs: Observation, fx: FlowContext) -> Step:
        return Do(first_present(fx, obs, NEXT_EDGES))
