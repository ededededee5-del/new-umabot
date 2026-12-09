"""Let the NEW bot's decision code play a simulated career.

Each simulated turn is shown to the policy as the reads the live readers would produce, perfectly read: a `TurnState`
for the turn screen, five `FacilityRead`s for the training screen, a `RaceListRead` for a fan check, the Lessons
screen's `LessonCard`s, an `EventRead` for a choice event, and the skill list's offers. The policy pieces are the live
ones, called in the order the live flows call them (umabot/policy/flows/turn.py `TurnFlow.step`, race.py, lessons.py,
concert.py, end.py, skills.py):

1. race day: the goal race is run (RaceFlow enters the goal's race; nothing else is offered on that screen);
2. the turn screen: Lessons once a turn when `lessons_due` (the live function), learning `lesson_pick`'s card until it
   returns None; then the skill list when `skills_due` (the live function) says so, buying `plan_skills`' set; then the
   fan check when `GoalPlanner.needs_fan_check`, entering `GoalPlanner.fan_choice`'s race (or noting the goal met);
3. the scenario's gates (`GrandConcert.gates`), else the scan and `TurnDecider.decide`;
4. events with choices: `EventChooser.choose`;
5. before each concert, and once at the career's end: Lessons again; at the end, the skill list
   (`skills_at_end`'s rule).

Ported in spirit from the owner's old UmaBot (C:/Users/edede/uma_ref/own/umabot @ 68f5fb9, uma_bot/sim/adapter.py
`RulesPlayer`), which drove the old `Rules.decide` with simulated GameState frames.
What the simulator decides itself (no policy code exists for it): the goal race on race day, alarm-clock retries (the
new bot has none, so a lost goal race ends the career), New Year's / Shrine choices are the policy's but the support
events are UmaAi's generic ones (no choice), and the race outcome.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from types import SimpleNamespace
from typing import cast

from umabot.core.config import CareerConfig as BotCareerConfig
from umabot.core.state import (
    PERF,
    Bond,
    Effect,
    EventChoice,
    EventRead,
    FacilityRead,
    Goal,
    Mood,
    RaceListRead,
    RaceRow,
    TurnState,
    distance_class,
)
from umabot.perception.readers.goal import fans_to_go, goal_label
from umabot.policy.events.chooser import EventChooser
from umabot.policy.flows.base import FlowContext
from umabot.policy.flows.lessons import MAX_LEARNS_PER_TURN, lessons_due
from umabot.policy.flows.skills import SKILL_RESERVE, skills_due
from umabot.policy.memory import CareerMemory
from umabot.policy.planner.lessons import LessonContext, energy_pick, lesson_pick
from umabot.policy.planner.races import GoalPlanner, goal_planner
from umabot.policy.planner.turn import TurnDecider
from umabot.policy.scenarios.grand_concert import GrandConcert
from umabot.policy.skills.pick import Offer, plan_skills
from umabot.policy.trainees.plan import TraineePlan
from umabot.policy.types import TurnDecision
from umabot.sim import career as C
from umabot.sim.data import Race, catalogue, facts, rating_tables
from umabot.sim.mechanics import STATS

YEARS = ("junior", "classic", "senior")
MAX_GAIN, MAX_FAILURE, MAX_HINTS = 100, 99, 6  # the readers' ranges (core/state.py FacilityRead)


def bond_colour(value: int) -> Bond:
    """The friendship gauge's colour. ASSUMPTION (the game's gauge): blue below 60, green 60-79, orange 80-99 (a
    rainbow from 80: mechanics.BOND_RAINBOW), max at 100."""
    return "max" if value >= 100 else "orange" if value >= 80 else "green" if value >= 60 else "blue"


@dataclass
class _Scratch:
    """What the live functions read from the turn's scratch (flows/base.py TurnScratch)."""

    lessons_opened: set[str] = field(default_factory=set)
    skills_opened: set[str] = field(default_factory=set)


class _Store:
    def __init__(self, memory: CareerMemory) -> None:
        self.memory = memory


@dataclass
class PlayerStats:
    decisions: Counter[str] = field(default_factory=Counter)  # "<layer>:<chosen>"
    rules: Counter[str] = field(default_factory=Counter)
    lessons: int = 0
    skill_visits: int = 0
    fan_checks: int = 0
    events: Counter[str] = field(default_factory=Counter)  # event chooser layer (value / override / default)


class PolicyPlayer:
    """Plays a simulated career with the new policy. `buy_skills` is the live config's `career.buy_skills`."""

    def __init__(self, scenario: GrandConcert | None = None, buy_skills: bool = True) -> None:
        self.scenario = scenario or GrandConcert()
        self.buy_skills = buy_skills
        self.chooser = EventChooser(rating_tables(), self.scenario.event_weights(), self.scenario.event_overrides())
        self.stats = PlayerStats()
        self.trace: list[tuple[int, str, str, tuple[str, ...]]] = []  # (turn, what, chosen, rules)
        self.turns: dict[int, TurnState] = {}  # the turn screen as the live reader would see it, by turn (M6)

    # ------------------------------------------------------------ reads
    def goal_of(self, car: C.Career) -> Goal | None:
        g = car.next_goal()
        if g is None or g.kind == "other":
            return None
        if g.kind == "fans":
            return Goal(kind="fans", fans=g.fans)
        assert g.race is not None
        return Goal(kind="race", race=g.race.name, place=g.place or None)

    def turn_state(self, car: C.Career) -> TurnState:
        t = car.turn
        f = facts()
        nxt = f.next_concert(t)
        lessons_open = f.turn(t).lessons and nxt is not None
        g = car.next_goal()
        left = g.turn - t if g is not None and g.kind != "other" and 0 <= g.turn - t <= 72 else None
        stats = car.display_stats()
        criteria = None  # a race goal's entry criteria line, as the live reader reads it (readers/goal.py fans_to_go)
        if g is not None and g.race is not None:
            short = g.race.fans_needed - car.fans
            criteria = "Entry criteria met!" if short <= 0 else f"Criteria: {short:,} fans to go"
        return TurnState(
            year=YEARS[min(2, (t - 1) // 24)],
            turn=t,
            date_text=f"turn {t}",
            goal_text=g.text if g is not None else "",
            goal_turns_left=left,
            goal_criteria=criteria,
            energy=min(100, car.energy * 100 // car.max_energy),
            mood=Mood(car.mood),
            stats={s: max(1, min(stats[s], car.caps[s])) for s in STATS},
            caps=dict(car.caps),
            skill_pts=min(9999, car.skill_pts),
            infirmary_active=bool(car.conditions),
            concert_in=nxt - t if lessons_open and nxt is not None else None,
            performance=dict(car.gc.wallet) if lessons_open else None,
        )

    def facility_reads(self, car: C.Career) -> dict[str, FacilityRead]:
        out = {}
        for s, p in car.options().items():
            values = [car.bond[w] for w, _ in p.supports if isinstance(w, int)]
            values += [car.noncard_bond[w] for w, _ in p.supports if w in car.noncard_bond]
            gains = {k: min(MAX_GAIN, p.raw.get(k, 0)) for k in STATS}
            gains["sp"] = min(MAX_GAIN, p.raw.get("skill_pts", 0))
            out[s] = FacilityRead(
                facility=s,
                level=p.level,
                gains=gains,
                failure=min(MAX_FAILURE, p.failure),
                bonds=tuple(bond_colour(v) for v in values),
                bond_fill=tuple(min(100, v) for v in values),
                hints=min(MAX_HINTS, sum(h for _, h in p.supports)),
                performance_gain={k: v for k, v in p.performance.items() if v > 0 and k in PERF},
            )
        return out

    def akikawa_bonds(self, car: C.Career) -> dict[str, int]:
        """KB U5: facility -> Director Akikawa's bond, for each facility she's on this turn (live: the packets)."""
        bond = car.noncard_bond["director"]
        return {s: bond for s, p in car.options().items() if any(w == "director" for w, _ in p.supports)}

    def race_list(self, car: C.Career, races: list[Race]) -> RaceListRead:
        rows = tuple(
            RaceRow(
                grade=r.grade,
                surface=r.surface,
                distance_m=r.distance,
                distance=distance_class(r.distance),
                fans_reward=r.fans[0] if r.fans else 0,
                selected=i == 0,
                y=200 + 120 * i,
            )
            for i, r in enumerate(races)
        )
        return RaceListRead(fans=car.fans, selected_name=races[0].name, rows=rows)

    def event_read(self, ev: C.PendingEvent) -> EventRead:
        choices = []
        for i, (label, eff) in enumerate(ev.choices, start=1):
            effects: list[Effect] = []
            for k, v in eff.items():
                if k == "all":
                    effects += [Effect(kind="stat", key=s, amount=v) for s in STATS]
                elif k in STATS:
                    effects.append(Effect(kind="stat", key=k, amount=v))
                elif k == "skill_pts":
                    effects.append(Effect(kind="sp", key="sp", amount=v))
                elif k in ("energy", "mood") or k in ("hint", "bond"):
                    effects.append(Effect(kind=k, key=k, amount=v))
            choices.append(EventChoice(index=i, label=label, effects=tuple(effects), parsed=True))
        return EventRead(title=ev.title, choices=tuple(choices))

    # ------------------------------------------------------------ the live functions' context
    def _fx(self, memory: CareerMemory, scratch: _Scratch) -> FlowContext:
        """lessons_due / skills_due read only cfg.buy_skills, scratch.*_opened and store.memory."""
        ns = SimpleNamespace(
            cfg=BotCareerConfig(buy_skills=self.buy_skills), scratch=scratch, store=_Store(memory), scenario=None
        )
        return cast(FlowContext, ns)

    def _log(self, turn: int, what: str, chosen: str, rules: tuple[str, ...], layer: str) -> None:
        self.stats.decisions[f"{layer}:{chosen}"] += 1
        for r in rules:
            self.stats.rules[r] += 1
        self.trace.append((turn, what, chosen, rules))

    # ------------------------------------------------------------ the pieces
    def spend_lessons(self, car: C.Career, energy: int | None) -> None:
        for _ in range(MAX_LEARNS_PER_TURN):
            cards = car.gc.cards()
            kb = self.scenario.kb()
            ctx = LessonContext(
                points=dict(car.gc.wallet),
                energy=energy,
                turn=car.turn,
                concert_turns=self.scenario.concert_turns(),
                period_songs=car.gc.interval_songs,  # bought songs only, as the live memory counts them
                period_techniques=car.gc.interval_techniques,
                songs_total=len(car.gc.learned),
                cfg=kb.songs,
                tokens=kb.tokens,
                hold_energy=kb.energy_lessons.enabled and car.turn >= kb.energy_lessons.from_turn,
            )
            card = lesson_pick(cards, ctx)
            if card is None:
                return
            car.gc.buy(card.index - 1)
            self.stats.lessons += 1
            self._log(car.turn, "lessons", f"lesson:{card.name}", ("GC-LESSON-PICK",), "planner")
            if card.kind == "energy" and energy is not None:
                energy = min(100, car.energy)

    def visit_skills(self, car: C.Career, memory: CareerMemory, final: bool = False) -> CareerMemory:
        self.stats.skill_visits += 1
        offers = [Offer(n, c) for n, c in car.skill_offers()]
        budget = car.skill_pts - SKILL_RESERVE
        kb = self.scenario.kb()
        want = plan_skills(
            offers,
            car.owned,
            budget,
            car.plan,
            catalogue(),
            apt_rule=kb.skill_filter,
            finish_leftovers=final and kb.finish_leftovers,
        )
        cost = {o.name: o.cost for o in offers}
        for name in want:
            car.learn(name, cost[name])
        self._log(car.turn, "skills", ",".join(want) or "nothing", ("GC-SKILL-01",), "planner")
        nobuy = car.skill_pts if not want else None
        return memory.model_copy(update={"skills_bought": tuple(car.bought), "skills_nobuy_sp": nobuy})

    def choose_event(self, car: C.Career, ev: C.PendingEvent) -> int:
        pick = self.chooser.choose(self.event_read(ev), self.turn_state(car))
        self.stats.events[pick.layer] += 1
        self._log(car.turn, "event", f"{ev.title}:{pick.index}", pick.rules, pick.layer)
        return pick.index - 1

    def decide(self, car: C.Career, state: TurnState, memory: CareerMemory) -> TurnDecision:
        st = self.scenario.scenario_state(state)
        decision = self.scenario.gates(state, st, memory)
        if decision is None:
            decider = TurnDecider(self.scenario, rating_tables(), car.plan, self.scenario.scorer)
            decision = decider.decide(state, st, memory, self.facility_reads(car), self.akikawa_bonds(car))
        return decision

    # ------------------------------------------------------------ one career
    def play(self, car: C.Career) -> dict[str, object]:
        memory = CareerMemory(career_id=f"sim-{car.seed}", trainee=car.plan.card, scenario=self.scenario.name)
        return self.finish(car, memory)

    def finish(self, car: C.Career, memory: CareerMemory, first_action: str | None = None) -> dict[str, object]:
        """Play `car` to its end from where it is (after `first_action` on the turn already begun, if given)."""
        planner = goal_planner(car.plan, self.scenario)
        mem = [memory]

        def concert(c: C.Career) -> None:  # ConcertFlow: Lessons once, then the concert
            last = mem[0].last_state
            self.spend_lessons(c, last.energy if last is not None else None)

        car.before_concert = concert
        if first_action is not None:
            car.step(first_action, choose_event=self.choose_event)
        while not car.done:
            car.begin_turn()
            mem[0] = self._turn(car, mem[0], planner)
        memory = mem[0]
        # EndFlow: Lessons once at Career complete, then the skill list once (skills_at_end)
        self.spend_lessons(car, None)
        if self.buy_skills:
            memory = self.visit_skills(car, memory, final=True)
        res = car.result()
        res["policy"] = {
            "decisions": dict(self.stats.decisions),
            "rules": dict(self.stats.rules),
            "lessons": self.stats.lessons,
            "skill_visits": self.stats.skill_visits,
            "fan_checks": self.stats.fan_checks,
            "events": dict(self.stats.events),
        }
        return res

    def _turn(self, car: C.Career, memory: CareerMemory, planner: GoalPlanner) -> CareerMemory:
        state = self.turn_state(car)
        self.turns[car.turn] = state
        goal = self.goal_of(car)
        memory = memory.model_copy(update={"turn": car.turn, "last_state": state, "goal": goal, "fans": car.fans})
        if car.goal_race_today() is not None:  # race day: the goal race (RaceFlow)
            self._log(car.turn, "race_day", "race", ("M4-GOAL-RACE",), "gate")
            car.step("race", choose_event=self.choose_event)
            return memory
        scratch = _Scratch()
        st = self.scenario.scenario_state(state)
        if lessons_due(state, st.lessons_open, self._fx(memory, scratch)):
            scratch.lessons_opened.add("turn")
            self.spend_lessons(car, state.energy)
            state = self.turn_state(car)
            memory = memory.model_copy(update={"last_state": state})
        why = skills_due(state, self._fx(memory, scratch))
        if why is not None:
            scratch.skills_opened.add("turn")
            memory = memory.model_copy(update={"skills_checked": (state.turn, state.skill_pts)})
            memory = self.visit_skills(car, memory)
            state = self.turn_state(car)
            memory = memory.model_copy(update={"last_state": state})
        if goal is not None and planner.needs_fan_check(goal, state, memory):
            races = car.available_races()
            if races:
                self.stats.fan_checks += 1
                read = self.race_list(car, races)
                # entry fans, as the race flow: the criteria line or the next goal race's requirement
                to_go = (
                    max(fans_to_go(state.goal_criteria) or 0, planner.entry_short(car.turn, read.fans))
                    if goal.kind == "race"
                    else None
                )
                pick = planner.fan_choice(goal, read, to_go, planner.milestone_short(car.turn, read.fans))
                if pick is None:
                    if goal.kind == "fans":
                        memory = memory.model_copy(update={"goal_met": goal_label(goal)})
                    self._log(car.turn, "fan_check", "fans_met", ("GC-RACE-02",), "gate")
                else:
                    self._log(car.turn, "fan_check", f"race:{races[pick.index - 1].name}", (pick.rule,), "planner")
                    car.step("race", races[pick.index - 1], choose_event=self.choose_event)
                    return memory
        decision = self.decide(car, state, memory)
        el = self.scenario.kb().energy_lessons
        if el.enabled and car.turn >= el.from_turn and st.lessons_open and decision.chosen.kind in REST_KINDS:
            # KB U4: an energy lesson replaces the Rest, then the turn is decided again (once)
            concerts = self.scenario.concert_turns()
            ctx = LessonContext(points=dict(car.gc.wallet), energy=state.energy, turn=car.turn, concert_turns=concerts)
            card = energy_pick(car.gc.cards(), ctx)
            if card is not None:
                car.gc.buy(card.index - 1)
                self.stats.lessons += 1
                self._log(car.turn, "energy_lesson", f"lesson:{card.name}", (ENERGY_LESSON_RULE,), "planner")
                state = self.turn_state(car)
                memory = memory.model_copy(update={"last_state": state})
                decision = self.decide(car, state, memory)
        chosen = decision.chosen
        self._log(car.turn, "turn", chosen.key, decision.rules, decision.layer)
        action = _action(chosen.kind, chosen.facility)
        if chosen.kind == "infirmary":
            memory = memory.model_copy(update={"infirmary_turn": car.turn})
        car.step(action, choose_event=self.choose_event)
        return memory


REST_KINDS = ("rest", "rest_recreation")
ENERGY_LESSON_RULE = "KB-U4"  # an energy lesson replaces a Rest (umabot/policy/scenarios/kb.py EnergyLessonsConfig)


def _action(kind: str, facility: str | None) -> str:
    if kind == "train" and facility is not None:
        return f"train:{facility}"
    if kind in ("rest", "rest_recreation"):
        return "rest"  # the camp's merged button is the Rest (GC-ENERGY-04)
    if kind in ("recreation", "infirmary"):
        return kind
    raise ValueError(f"the policy chose {kind!r}, which the simulator cannot play")


def play_career(
    card: str,
    seed: int,
    deck: list[tuple[int | str, int]] | None = None,
    scenario: GrandConcert | None = None,
    buy_skills: bool = True,
    cfg: Mapping[str, object] | None = None,
    rollouts: int = 0,
    plan_of: Callable[[TraineePlan], TraineePlan] | None = None,
) -> tuple[dict[str, object], PolicyPlayer]:
    """One career with the new policy (`rollouts` > 0: the M6 rollout decider). Returns (result, player) so callers
    can read the trace. `plan_of` swaps the trainee plan (a CM-mode career: umabot/meta/cm/mode.py)."""
    from umabot.sim.data import deck_from, plan_deck, trainee

    tr = trainee(card)
    if plan_of is not None:
        tr = replace(tr, plan=plan_of(tr.plan))
    specs = deck if deck is not None else [(n, 4) for n in plan_deck(tr.plan.card)]
    ccfg = C.CareerConfig(deck=deck_from(specs, tr.plan.character), **dict(cfg or {}))  # type: ignore[arg-type]
    if rollouts > 0:
        from umabot.sim.rollout import RolloutPlayer

        player: PolicyPlayer = RolloutPlayer(scenario, buy_skills, rollouts=rollouts)
    else:
        player = PolicyPlayer(scenario, buy_skills)
    return player.play(C.Career(tr, ccfg, seed=seed)), player
