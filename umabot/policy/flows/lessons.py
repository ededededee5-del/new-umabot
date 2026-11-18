"""Grand Concert lessons (M4.2): the Lessons screen and its Learn confirm.

Adapted from the owner's old UmaBot (uma_ref/own/umabot @ 68f5fb9, uma_bot/game/decide/dialogs.py `lessons`, and the
lesson steps of `concert`, `_career_end` and decide/home.py; the owner's own code): learn what the points allow, one
card at a time (a Learn replaces all three cards), songs first, then Back. Lessons are opened once a turn from the
turn screen (`lessons_due`, TurnFlow), before every concert (ConcertFlow) and once at Career complete (EndFlow).

Every Learn is checked twice, and nothing here guesses:
- before: the confirm must name the card that was tapped and show "Points Left Over" equal to the totals less that
  card's cost. Anything else (another title, other numbers, an unreadable confirm, a carat on it) is Cancelled, and the
  flow pauses with the frame on its next look;
- after: the Lessons screen must show exactly those totals (held a few looks while it settles, then a pause); only
  then is the Learn counted in memory (`lessons_learned`, `songs_learned`: measurements, no decision reads them).
The Learn itself is the registry's commit (`lesson_confirm`): `Confirm` goes through the navigator, which confirms
only a dialog this run opened, through `Actor.confirm` and its carat guard. Cards are tapped only when the reader saw
"Learnable!" on them, so the "Schedule this song?" dialog (an unaffordable song: not recorded yet) is never opened on
purpose; if it opens anyway, the pick edge never reaches `lesson_confirm` and the navigator's recovery takes over
(nothing is confirmed: only `lesson_confirm` reaches this flow's Confirm).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from umabot.core.state import PERF, LessonCard, LessonsRead, TurnState
from umabot.navigation.navigator import Observation
from umabot.perception.readers.base import Unsure
from umabot.perception.readers.lessons import gc_catalogue, same_lesson
from umabot.policy.flows.base import FlowContext, PendingLesson, pause
from umabot.policy.planner.lessons import LESSON_RULE, LessonContext, lesson_pick, period_counts
from umabot.supervisor.bot import Cancel, Confirm, Do, Hold, Step

CONFIRM_DIALOG = "lesson_confirm"
MAX_UNSURE = 3  # Lessons reads refused (or totals not yet right after a Learn) in a row, held, before a pause
UNSURE_WAIT_S = 1.0
MAX_LEARNS_PER_TURN = 40  # far above any real visit (the owner's career end: 22 Learns in one visit, dev-d)
LESSONS_RULE = "GC-LESSON-09"  # Lessons opened once a turn from the turn screen, before each concert, at the end


class LessonsFlow:
    """`lessons` -> learn the pick or Back; `lesson_confirm` -> Confirm only the picked card's confirm."""

    def step(self, obs: Observation, fx: FlowContext) -> Step:
        if obs.dialog is not None:
            return self._confirm(obs, fx)
        return self._lessons(obs, fx)

    # --- the Lessons screen --------------------------------------------------------------------------------------

    def _lessons(self, obs: Observation, fx: FlowContext) -> Step:
        s = fx.scratch
        if s.lesson_abort is not None:
            reason, s.lesson_abort = s.lesson_abort, None
            pause(fx, obs, reason)
        s.lesson_pick = None  # a tap whose confirm never came (or was answered) is forgotten
        try:
            read = fx.readers.lessons(obs.frame)
        except Unsure as e:
            return self._unsure(obs, fx, f"the Lessons screen could not be read: {e}")
        learned = s.lesson_learning
        if learned is not None:
            if read.points != learned.left:
                why = f"after learning {learned.name} the totals read {read.points}, not {learned.left}"
                return self._unsure(obs, fx, why)
            s.lesson_learning = None  # the Learn went through: count it (measurements only)
            fx.store.bump("lessons_learned")
            if learned.song:
                fx.store.bump("songs_learned")
            _count_period(fx, learned.song)
        s.lesson_unsure = 0
        if s.lessons_learned >= MAX_LEARNS_PER_TURN:
            pause(fx, obs, f"{s.lessons_learned} learns on turn {fx.ctx.turn}: the Lessons screen looks stuck")
        state = fx.store.memory.last_state
        energy = state.energy if state is not None else None
        turn = state.turn if state is not None else fx.ctx.turn
        ctx = lesson_context(fx, read.points, energy, turn)
        card = lesson_pick(read.cards, ctx)
        inputs = {**_inputs(read, energy), "period_songs": ctx.period_songs, "songs_total": ctx.songs_total}
        if card is None:
            # speed: remember the shop this visit left unbought, for the next turn's lessons_due (shop_can_buy)
            fx.store.update(lesson_shop=read.cards, lesson_shop_concert=_next_concert(fx, turn))
            fx.decisions.write(fx.ctx.turn, obs.screen.value, layer="planner", chosen="lessons_done", inputs=inputs)
            return Do("back_lessons")
        left = {t: read.points[t] - card.cost[t] for t in PERF}
        s.lesson_pick = PendingLesson(index=card.index, name=card.name, song=card.song, left=left)
        fx.decisions.write(
            fx.ctx.turn,
            obs.screen.value,
            layer="planner",
            chosen=f"lesson:{card.name}",
            rules=(LESSON_RULE,),
            inputs=inputs,
        )
        return Do(f"pick_lesson_{card.index}")

    def _unsure(self, obs: Observation, fx: FlowContext, reason: str) -> Step:
        fx.scratch.lesson_unsure += 1
        if fx.scratch.lesson_unsure > MAX_UNSURE:
            pause(fx, obs, f"{reason} ({MAX_UNSURE} looks)")
        fx.log(f"lessons: {reason}; looking again ({fx.scratch.lesson_unsure}/{MAX_UNSURE})")
        return Hold(UNSURE_WAIT_S)

    # --- the Learn confirm ---------------------------------------------------------------------------------------

    def _confirm(self, obs: Observation, fx: FlowContext) -> Step:
        assert obs.dialog is not None
        s = fx.scratch
        pick, s.lesson_pick = s.lesson_pick, None
        problem = self._check(obs, fx, pick)
        if problem is not None:
            s.lesson_abort = f"Learn confirm cancelled: {problem}"
            fx.log(f"lessons: {s.lesson_abort}")
            return Cancel()
        assert pick is not None
        s.lesson_learning = pick
        s.lessons_learned += 1
        return Confirm()

    def _check(self, obs: Observation, fx: FlowContext, pick: PendingLesson | None) -> str | None:
        assert obs.dialog is not None
        if obs.dialog.id != CONFIRM_DIALOG:
            return f"{obs.dialog.id} is not the Learn confirm"
        if pick is None:
            return "no card was picked this turn (the confirm was open already)"
        if fx.readers.has(obs.frame, "carat_icon"):
            return "a carat icon is on the confirm"
        try:
            read = fx.readers.lesson_confirm(obs.frame)
        except Unsure as e:
            return f"the confirm could not be read: {e}"
        if not same_lesson(read.name, pick.name):
            return f"it names {read.name}, not {pick.name}"
        if read.points_left != pick.left:
            return f"points left over {read.points_left}, expected {pick.left}"
        return None


def _next_concert(fx: FlowContext, turn: int | None) -> int | None:
    return None if turn is None else min((c for c in fx.scenario.concert_turns() if c >= turn), default=None)


def lesson_context(fx: FlowContext, points: Mapping[str, int], energy: int | None, turn: int | None) -> LessonContext:
    """The pick's context: this period's counts from memory (KB U2), the song planner's and token price's config."""
    m = fx.store.memory
    songs, techniques = period_counts(m.period_concert, m.period_songs, m.period_techniques, _next_concert(fx, turn))
    kb = fx.scenario.kb()
    return LessonContext(
        points=points,
        energy=energy,
        turn=turn,
        concert_turns=fx.scenario.concert_turns(),
        period_songs=songs,
        period_techniques=techniques,
        songs_total=m.songs_learned,
        cfg=kb.songs,
        tokens=kb.tokens,
    )


def _count_period(fx: FlowContext, song: bool) -> None:
    """A verified Learn counts toward the next concert's period; a new period starts the counts again."""
    m = fx.store.memory
    nxt = _next_concert(fx, fx.ctx.turn)
    songs, techniques = period_counts(m.period_concert, m.period_songs, m.period_techniques, nxt)
    fx.store.update(
        period_concert=nxt,
        period_songs=songs + (1 if song else 0),
        period_techniques=techniques + (0 if song else 1),
    )


def _inputs(read: LessonsRead, energy: int | None) -> dict[str, object]:
    return {
        "points": dict(read.points),
        "energy": energy,
        "cards": [_card(c) for c in read.cards],
    }


def _card(c: LessonCard) -> dict[str, object]:
    return {"name": c.name, "kind": c.kind, "effect": c.effect, "cost": dict(c.cost), "learnable": c.learnable}


def affordable(points: Mapping[str, int]) -> bool:
    """Some lesson master.mdb knows costs no more than these totals (else opening Lessons can buy nothing)."""
    return any(all(points.get(t, 0) >= v for t, v in k.cost.items()) for k in gc_catalogue())


def shop_can_buy(
    shop: Sequence[LessonCard] | None, shop_concert: int | None, next_concert: int | None, points: Mapping[str, int]
) -> bool:
    """Whether a Lessons visit can buy anything, from the last visit that bought nothing: its three cards stay until a
    Learn or a concert changes them, so with the same concert ahead and none of them affordable, the visit is skipped.
    Nothing remembered, or another concert ahead: True (look)."""
    if shop is None or shop_concert is None or shop_concert != next_concert:
        return True
    return any(all(points.get(t, 0) >= v for t, v in c.cost.items()) for c in shop)


def lessons_due(state: TurnState, lessons_open: bool, fx: FlowContext) -> bool:
    """The turn screen's lesson step: once a turn, while lessons are open and the totals can buy something (with
    `career.skip_empty_lessons`: something on the shop the last empty visit saw, or a new shop)."""
    if not (
        lessons_open
        and "turn" not in fx.scratch.lessons_opened
        and state.performance is not None
        and affordable(state.performance)
    ):
        return False
    if not fx.cfg.skip_empty_lessons:
        return True
    m = fx.store.memory
    return shop_can_buy(m.lesson_shop, m.lesson_shop_concert, _next_concert(fx, state.turn), state.performance)
