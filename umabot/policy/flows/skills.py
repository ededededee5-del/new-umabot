"""Skills (M4.3, GC-SKILL-01): the skill list, its "Learn the above skills?" confirm and the Skills Learned popup.

Adapted from the owner's old UmaBot (uma_ref/own/umabot @ 68f5fb9, uma_bot/game/decide/skills.py `choose_skills`,
`skills_learned`, `tick_missed`, and decide/home.py `_want_skill_shop` with rules_base.py's skill_* weights; the
owner's own code). One visit:

1. scan: from the top (dragged up first if it opened lower), read the rows in view and drag the list down until the
   scrollbar says it is at the bottom (old: "reading the whole list first"); every row for sale goes into the visit's
   offers, every learned row into its owned set;
2. plan: the knapsack on rating points over everything seen (umabot/policy/skills/pick.py), for the points shown;
3. buy: going back up, tap the '+' of each planned row in view (at most MAX_TICKS a Learn: the confirm lists five
   without scrolling). Each tick is checked on the next look: the points must drop by the row's cost and the row show
   as ticked; a tap that changed nothing is tried again (MAX_TICK_MISSES), anything else pauses;
4. Confirm opens "Learn the above skills?": its names must be exactly the ticked ones and no carat may show, else it
   is cancelled and the flow pauses. Learn is the registry's commit (`skill_confirm`): `Confirm` goes through the
   navigator, which confirms only a dialog this run opened, through `Actor.confirm` and its carat guard. The Skills
   Learned popup is the navigator's to close (Hold: its next look taps Close);
5. back on the list, the points must show exactly what the ticks left (the ticked set the drop proves, old
   `skills_learned`); only then are the skills counted as bought (memory `skills_bought`). Another round if planned
   skills are left, else Back.

The flow never guesses: an unreadable list is looked at again (MAX_UNSURE) and then pauses; a list the bot didn't
open (a run started on it) is backed out of, as before M4.3. Screens with no recorded frame (a confirm listing more
than five skills, a tick that opens a dialog) never come up on purpose: at most MAX_TICKS ticks per Learn, and a
dialog after a tick is the navigator's recovery.

Where it is opened: `skills_due` on the turn screen (TurnFlow; the old bot's visit points), and `skills_at_end` for
Career complete (the end flow calls it: points left there are lost).
"""

from __future__ import annotations

from collections.abc import Collection, Mapping

from umabot.core.state import SkillListRead, TurnState
from umabot.data.skills import Catalogue, load_catalogue
from umabot.navigation.navigator import Observation
from umabot.perception.readers.base import Unsure
from umabot.perception.readers.skills import same_skill
from umabot.policy.flows.base import FlowContext, PendingTick, SkillVisit, pause
from umabot.policy.skills.pick import SKILL_RULE, Offer, learned_by_drop, owned_versions, plan_skills, skill_gains
from umabot.sim.skill_gain import GainSim
from umabot.supervisor.bot import Cancel, Confirm, Do, Hold, Step

CONFIRM_DIALOG = "skill_confirm"
LEARNED_POPUP = "skills_learned"
MAX_TICKS = 5  # ticks per Learn: the confirm lists five skills without scrolling (dev-d 956719f43c9e: three)
MAX_TICK_MISSES = 2  # taps on one '+' that changed nothing, tried again before a pause (old SKILL_TICK_MISSES: 3)
MAX_SCROLLS = 20  # drags down while scanning (~2 rows each; the longest recorded list, golden-e, is ~25 rows)
MAX_UNSURE = 3  # list reads refused (or a Learn not yet shown) in a row, held, before a pause
UNSURE_WAIT_S = 1.0
SKILL_RESERVE = 0  # skill points kept unspent (old rules_base `skill_reserve`)
# When the turn screen opens the list (old rules_base.py: skill_visit_points, skill_pre_goal_points,
# skill_final_turn / skill_final_points; decide/home.py `_want_skill_shop` with the "rank" goal's rule): Grand Concert
# is a rating build, so hints keep stacking until the last Inspiration (knowledge.py LAST_INSPIRATION_TURN, Senior
# early April) and only the turn before a race goal opens it earlier.
VISIT_POINTS = 600
PRE_GOAL_POINTS = 150
FINAL_TURN, FINAL_POINTS = 72, 120
LAST_INSPIRATION_TURN = 55
NOBUY_WAIT_POINTS = 100  # after a visit that bought nothing, wait for this many more points (unless late)
VISIT_RULE = "M4.3-SKILL-VISIT"


class SkillsFlow:
    """`skill_list` -> scan, tick, Confirm, Back; `skill_confirm` -> Confirm only the ticked set; Skills Learned ->
    the navigator closes it. With `sim` (and `career.sim_skills`), the plan adds each offer's simulated length gain
    (M5 Task 6); without one, or where the simulator gives no answer, skills are valued by rating alone."""

    def __init__(self, sim: GainSim | None = None) -> None:
        self.sim = sim

    def step(self, obs: Observation, fx: FlowContext) -> Step:
        if obs.dialog is not None:
            if obs.dialog.id == LEARNED_POPUP:
                return Hold(0.0)  # the navigator's next look taps its Close (an info popup this run didn't open)
            return self._confirm(obs, fx)
        return self._list(obs, fx)

    # --- the list ------------------------------------------------------------------------------------------------

    def _list(self, obs: Observation, fx: FlowContext) -> Step:
        v = fx.scratch.skill_visit
        if v is None or not fx.cfg.buy_skills:
            fx.log("skills: the list wasn't opened by a flow this turn (or buy_skills is off): Back")
            return Do("back_skills")
        if v.abort is not None:
            reason, v.abort = v.abort, None
            pause(fx, obs, reason)
        try:
            # after a tick the points should drop by its cost, after Learn show what the ticks left, after a scroll
            # stay as last read: that number cross-checks a weak OCR read of it (a lone orange or grey "0" reads at
            # 0.50; live 2026-11-16: "477" at 0.84 after a scroll up)
            expect = v.pending.points - v.pending.cost if v.pending is not None else v.points
            if v.phase == "learning":
                expect = v.confirm_points
            read = fx.readers.skill_list(obs.frame, expect)
        except Unsure as e:
            return self._unsure(obs, fx, f"the skill list could not be read: {e}")
        if v.phase == "learning":
            # the Learn's result is checked against confirm_points; once it says exactly that, later looks (a scroll
            # after the Learn, live 2026-11-16 "243" at 0.84) expect it too
            v.points = read.points if read.points == v.confirm_points else None
            return self._after_learn(obs, fx, v, read)
        if v.phase == "confirming":  # the confirm closed without a Learn (recovery's Escape?): the ticks are unsure
            pause(fx, obs, f"the Learn confirm closed without a Learn; ticked {sorted(v.ticked)}")
        if v.pending is not None:
            held = self._check_tick(obs, fx, v, read)
            if held is not None:
                return held
        v.unsure = 0
        v.points = read.points
        for r in read.rows:
            if r.state == "owned":
                v.owned.add(r.name)
            elif r.state == "buy" and r.cost is not None:
                v.offers.setdefault(r.name, r.cost)
        if v.phase == "rewind":  # the list may open where it was left: the scan starts at the top
            if not read.top and v.ups < MAX_SCROLLS:
                v.ups += 1
                return Do("skill_scroll_up")
            v.phase, v.ups = "scan", 0
        if v.phase == "scan":
            if not read.bottom and v.scrolls < MAX_SCROLLS:
                v.scrolls += 1
                return Do("skill_scroll_down")
            self._plan(obs, fx, v, read)
        if v.phase == "buy":
            return self._buy(obs, fx, v, read)
        return self._leave(obs, fx, v)

    def _plan(self, obs: Observation, fx: FlowContext, v: SkillVisit, read: SkillListRead) -> None:
        owned = v.owned | set(fx.store.memory.skills_bought)
        offers = [Offer(n, c) for n, c in v.offers.items()]
        budget = read.points - SKILL_RESERVE
        cat = load_catalogue()
        gains: dict[str, float] = {}
        errors: dict[str, str] = {}
        if self.sim is not None and fx.cfg.sim_skills:
            gains, errors = skill_gains(offers, fx.plan, fx.store.memory.last_state, cat, self.sim, points=budget)
        kb = fx.scenario.kb()
        finish = kb.finish_leftovers and v.where == "end"  # R1: the last visit only
        v.want = plan_skills(offers, owned, budget, fx.plan, cat, gains, kb.skill_filter, finish_leftovers=finish)
        fx.decisions.write(
            fx.ctx.turn,
            obs.screen.value,
            layer="planner",
            chosen="skills:" + ",".join(v.want) if v.want else "skills:none",
            rules=(SKILL_RULE,),
            inputs={
                "points": read.points,
                "offers": dict(v.offers),
                "owned": sorted(owned),
                "values": {n: round(x, 1) for n, x in v.want.items()},
                "scrolls": v.scrolls,
                "skipped": list(read.skipped),
                "gains": {n: round(g, 2) for n, g in gains.items()},
                "sim_errors": errors,
            },
        )
        v.phase = "buy" if v.want else "done"

    def _buy(self, obs: Observation, fx: FlowContext, v: SkillVisit, read: SkillListRead) -> Step:
        cat = load_catalogue()
        owned = v.owned | set(fx.store.memory.skills_bought)
        room = confirm_lines(list(v.ticked), owned, cat) < MAX_TICKS  # the confirm's lines, a gold's white counted
        if room:
            for r in read.rows:
                if r.state != "buy" or r.name not in v.want or r.name in v.ticked or r.cost is None or r.plus is None:
                    continue
                if r.cost > read.points:
                    continue  # the points left can't pay for it (its '+' would be dimmed): the plan was for less
                if not tick_fits(list(v.ticked), r.name, owned, cat):
                    continue  # its white would push the confirm past MAX_TICKS lines: the next Learn buys it
                if v.round_points is None:
                    v.round_points = read.points
                v.pending = PendingTick(name=r.name, cost=r.cost, points=read.points)
                fx.log(f"skills: tick {r.name} ({r.cost} of {read.points} points)")
                return Do(f"skill_plus_{r.plus}")
        left = [n for n in v.want if n not in v.ticked]
        if left and room and not read.top and v.ups < 2 * MAX_SCROLLS + 2:
            v.ups += 1
            return Do("skill_scroll_up")
        if v.ticked:
            if not read.confirm_lit:
                pause(fx, obs, f"skills ticked ({', '.join(v.ticked)}) but Confirm is not lit")
            v.phase = "confirming"
            v.confirm_points = read.points
            return Do("open_skill_confirm")
        if left:
            fx.log(f"skills: planned skills not found on the list: {', '.join(left)}")
        v.phase = "done"
        return self._leave(obs, fx, v)

    def _check_tick(self, obs: Observation, fx: FlowContext, v: SkillVisit, read: SkillListRead) -> Step | None:
        """The last '+' tapped: ticked (points down by its cost, the row ticked), missed (nothing changed: tried again,
        MAX_TICK_MISSES), or anything else (pause)."""
        p = v.pending
        assert p is not None
        ticked = [r for r in read.rows if r.state == "ticked" and same_skill(r.read, p.name)]
        still = [r for r in read.rows if r.state == "buy" and r.name == p.name]
        if read.points == p.points - p.cost and not still:
            v.ticked[p.name] = p.cost
            v.pending = None
            if not ticked:
                fx.log(f"skills: {p.name} ticked (points {p.points} -> {read.points}; its row is out of view)")
            return None
        if read.points == p.points and still:
            v.pending = None
            v.tick_misses[p.name] += 1
            if v.tick_misses[p.name] > MAX_TICK_MISSES:
                pause(fx, obs, f"the '+' of {p.name} did nothing {v.tick_misses[p.name]} times")
            fx.log(f"skills: the tap on {p.name}'s '+' did nothing; trying again")
            return None
        pause(
            fx,
            obs,
            f"after ticking {p.name} ({p.cost}) the points read {read.points}, not {p.points - p.cost}"
            f"{' (its row still shows a +)' if still else ''}",
        )

    def _after_learn(self, obs: Observation, fx: FlowContext, v: SkillVisit, read: SkillListRead) -> Step:
        assert v.round_points is not None and v.confirm_points is not None
        learned = learned_by_drop(v.ticked, v.round_points, read.points)
        if learned is None or read.confirm_lit:
            # the list sits under "Connecting" for a moment after Learn (old LEARN_WAIT_FRAMES), then shows the points
            why = f"after Learn the points read {read.points} (before {v.round_points}, ticked {v.ticked})"
            return self._unsure(obs, fx, why + (", Confirm still lit" if read.confirm_lit else ""))
        if learned != set(v.ticked) or read.points != v.confirm_points:
            pause(fx, obs, f"Learn bought {sorted(learned)} of {sorted(v.ticked)} (points {read.points})")
        v.unsure = 0
        v.bought += list(v.ticked)
        fx.store.update(skills_bought=tuple(dict.fromkeys([*fx.store.memory.skills_bought, *v.ticked])))
        fx.log(f"skills: learned {', '.join(v.ticked)} ({v.round_points} -> {read.points} points)")
        for name in v.ticked:
            v.want.pop(name, None)
            v.offers.pop(name, None)
        v.ticked = {}
        v.round_points = v.confirm_points = None
        v.phase = "buy" if v.want else "done"
        if v.phase == "buy":
            return self._buy(obs, fx, v, read)
        return self._leave(obs, fx, v)

    def _leave(self, obs: Observation, fx: FlowContext, v: SkillVisit) -> Step:
        v.phase = "done"
        if v.where == "turn":
            state = fx.store.memory.last_state
            points = state.skill_pts if state is not None else None
            fx.store.update(skills_nobuy_sp=None if v.bought else points)
        return Do("back_skills")

    def _unsure(self, obs: Observation, fx: FlowContext, reason: str) -> Step:
        v = fx.scratch.skill_visit
        assert v is not None
        v.unsure += 1
        if v.unsure > MAX_UNSURE:
            pause(fx, obs, f"{reason} ({MAX_UNSURE} looks)")
        fx.log(f"skills: {reason}; looking again ({v.unsure}/{MAX_UNSURE})")
        return Hold(UNSURE_WAIT_S)

    # --- the confirm ---------------------------------------------------------------------------------------------

    def _confirm(self, obs: Observation, fx: FlowContext) -> Step:
        assert obs.dialog is not None
        v = fx.scratch.skill_visit
        problem = self._check_confirm(obs, fx, v)
        if problem is not None:
            if v is not None:
                v.abort = f"Learn confirm cancelled: {problem}"
            fx.log(f"skills: Learn confirm cancelled: {problem}")
            return Cancel()
        assert v is not None
        v.phase = "learning"
        return Confirm()

    def _check_confirm(self, obs: Observation, fx: FlowContext, v: SkillVisit | None) -> str | None:
        assert obs.dialog is not None
        if obs.dialog.id != CONFIRM_DIALOG:
            return f"{obs.dialog.id} is not the skill confirm"
        if v is None or v.phase != "confirming" or not v.ticked:
            return "no skills were ticked this visit (the confirm was open already)"
        if fx.readers.has(obs.frame, "carat_icon"):
            return "a carat icon is on the confirm"
        try:
            read = fx.readers.skill_confirm(obs.frame)
        except Unsure as e:
            return f"the confirm could not be read: {e}"
        owned = v.owned | set(fx.store.memory.skills_bought)
        return confirm_problem(read.names, list(v.ticked), owned, load_catalogue())


def confirm_lines(ticked: list[str], owned: Collection[str], cat: Catalogue) -> int:
    """How many names the Learn confirm will list: the ticked skills plus the white of each ticked gold whose white is
    neither owned nor ticked (the game buys it with its gold). The confirm shows MAX_TICKS lines without scrolling
    (live 2026-11-17, Kitasan turn 41: five ticks with Taking the Lead made six and the sixth was out of view)."""
    have = owned_versions(owned, cat)
    extras: set[str] = set()
    for name in ticked:
        info = cat.buyable(name)
        if info is not None:
            extras |= {s.name for s in cat.lower(info) if s.name not in have and s.name not in ticked}
    return len(ticked) + len(extras)


def tick_fits(ticked: list[str], name: str, owned: Collection[str], cat: Catalogue) -> bool:
    """Ticking `name` keeps the Learn confirm within MAX_TICKS lines (confirm_lines)."""
    return confirm_lines([*ticked, name], owned, cat) <= MAX_TICKS


def confirm_problem(reads: tuple[str, ...], ticked: list[str], owned: Collection[str], cat: Catalogue) -> str | None:
    """None when the Learn confirm lists exactly the ticked skills, plus the white of a ticked gold whose white isn't
    owned (live 2026-11-17: Restless brought Moxie; the game buys the white with its gold, and the gold's row price
    already includes it). Anything else is a problem: the confirm is cancelled."""
    have = owned_versions(owned, cat)
    extras: list[str] = []
    for name in ticked:
        info = cat.buyable(name)
        if info is not None:
            extras += [s.name for s in cat.lower(info) if s.name not in have and s.name not in extras]
    left = list(reads)
    for name in ticked:
        hit = next((r for r in left if same_skill(r, name)), None)
        if hit is None:
            return f"it lists {list(reads)}, not the ticked {ticked}"
        left.remove(hit)
    unexpected = [r for r in left if not any(same_skill(r, e) for e in extras)]
    if unexpected or len(left) != len({e for e in extras if any(same_skill(r, e) for r in left)}):
        return f"it lists {list(reads)}, not the ticked {ticked}"
    return None


def _same_set(reads: tuple[str, ...], names: list[str]) -> bool:
    left = list(names)
    for r in reads:
        hit = next((n for n in left if same_skill(r, n)), None)
        if hit is None:
            return False
        left.remove(hit)
    return not left


# --- where the list is opened -----------------------------------------------------------------------------------------


def open_skills(fx: FlowContext, where: str, points: int | None = None) -> None:
    """Start a visit: the next skill-list look scans, plans and buys (call before the Do that opens the list).
    `points`: what the screen that opened it showed (the turn screen's read): the list's first read must say it too,
    which cross-checks a weak read of it (live 2026-11-16 turn 73: "274" at 0.84 on opening)."""
    fx.scratch.skills_opened.add(where)
    fx.scratch.skill_visit = SkillVisit(where=where, points=points)


def skills_due(state: TurnState, fx: FlowContext) -> str | None:
    """The turn screen's skill step (old UmaBot `_want_skill_shop`, the "rank" goal): why the list should open now,
    or None. Once per turn and per (turn, points)."""
    if not fx.cfg.buy_skills or "turn" in fx.scratch.skills_opened:
        return None
    mem = fx.store.memory
    sp, turn = state.skill_pts, state.turn
    late = turn >= FINAL_TURN and sp >= FINAL_POINTS
    goal = mem.goal
    pre_goal = state.goal_turns_left == 1 and sp >= PRE_GOAL_POINTS and goal is not None and goal.kind == "race"
    if not (late or pre_goal or sp >= fx.cfg.skill_visit_points):  # VISIT_POINTS unless the config says (speed)
        return None
    if turn < LAST_INSPIRATION_TURN and not pre_goal:
        return None  # hints keep stacking until the last Inspiration: buy after it
    if mem.skills_nobuy_sp is not None and sp < mem.skills_nobuy_sp + NOBUY_WAIT_POINTS and not late:
        return None  # the last visit bought nothing: wait for more points
    if mem.skills_checked == (turn, sp):
        return None
    return "late" if late else "pre_goal" if pre_goal else "points"


def open_from_turn(state: TurnState, why: str, obs: Observation, fx: FlowContext) -> Step:
    """TurnFlow's skill step: remember the visit, log the gate, open the list."""
    fx.store.update(skills_checked=(state.turn, state.skill_pts))
    open_skills(fx, "turn", state.skill_pts)
    inputs: Mapping[str, object] = {"skill_pts": state.skill_pts, "why": why, "turns_left": state.goal_turns_left}
    fx.decisions.write(state.turn, obs.screen.value, layer="gate", chosen="skills", rules=(VISIT_RULE,), inputs=inputs)
    return Do("open_skills")


END_SKILLS_BUTTON = "end_skills_button"  # Skills on the Career complete screen (graph edge career_complete_skills)


def skills_at_end(obs: Observation, fx: FlowContext) -> Step | None:
    """For the end flow on Career complete: open the skill list once (points left at Finish are lost: GC-SKILL-01),
    or None when it was opened already, buying is off, or the button isn't there. SkillsFlow backs out to Career
    complete when it is done."""
    if not fx.cfg.buy_skills or "end" in fx.scratch.skills_opened or not fx.readers.has(obs.frame, END_SKILLS_BUTTON):
        return None
    open_skills(fx, "end")
    turn = fx.ctx.turn
    fx.decisions.write(turn, obs.screen.value, layer="gate", chosen="skills", rules=(SKILL_RULE,), inputs={})
    return Do("career_complete_skills")
