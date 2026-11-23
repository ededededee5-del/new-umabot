"""Turn-by-turn Grand Concert career. Seeded, no game, no screen: a stand-in for the real career the policy plays.

    car = Career(trainee("Kitasan"), CareerConfig(), seed=1)
    while not car.done:
        car.begin_turn()                    # supports move between facilities, hints appear, tokens are rolled
        opts = car.options()                # stat -> Preview (gains, energy, failure %, supports, tokens)
        car.step("train:speed")             # or rest / recreation / infirmary / race (with a Race)
    car.result()

Ported from the owner's old UmaBot (C:/Users/edede/uma_ref/own/umabot @ 68f5fb9, uma_bot/sim/career.py; the owner's
own code). Mechanics live in mechanics.py (with sources); everything here is bookkeeping. Turns: 1-72 Junior /
Classic / Senior (24 half-months each, Junior Early Jan = 1: the live turn reader's numbering), 73-78 the finale
(races on 74 / 76 / 78). Changes from the old file:
- Grand Concert only (the new bot plays nothing else); the URA branch and the events.json support events are gone
  (UmaAi's generic support event stands in; since the M6 Power fix it raises the stats of the card's own events);
- the trainee, deck, training table, race calendar and goals come from the new repo's data (umabot/sim/data.py);
- hints are skill hint levels on the skills the hinting card can teach (master.mdb single_mode_hint_gain), so the
  skill list can be simulated; the old model turned each hint into (1 + hint levels) x 4 skill points;
- the rating is the game's (stats + unique level + skills owned; unspent points count nothing); `rating_proxy` adds
  the old 2 x unspent skill points for comparison;
- the unique skill level: stars at the start, +1 at each fan milestone (GCFacts fan_milestones; the second also needs
  Director Akikawa's bond green, 60+), at most 6 (03_rating_and_rank.md section 4);
- Summer Rest also cures conditions (master.mdb command 304, findings section 2).
"""

from __future__ import annotations

import random
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from umabot.data.skills import apt_mult
from umabot.legacy.factors import APT_KEY
from umabot.legacy.store import Legacy
from umabot.policy.planner.retry import MAX_RETRIES_PER_RACE as ALARM_PER_RACE
from umabot.policy.trainees.goals import goal_turn, parse_goal
from umabot.sim import mechanics as M
from umabot.sim.data import (
    Race,
    Trainee,
    catalogue,
    facts,
    races_on,
    rating_tables,
    skills_by_id,
    training_table,
)
from umabot.sim.deck import Card
from umabot.sim.grand_concert import GrandConcert
from umabot.sim.mechanics import STATS

if TYPE_CHECKING:
    from umabot.core.state import Effect
    from umabot.policy.events.database import DbEvent

NONCARDS = ("director", "reporter")
FIXED_EVENTS: dict[int, tuple[str, tuple[tuple[str, dict[str, int]], ...]]] = {
    # doc 04 (old career.py): 'wit' stands for New Year's random +10 stat
    25: ("New Year's Resolutions", (("Train", {"wit": 10}), ("Rest up", {"energy": 20}), ("Study", {"skill_pts": 20}))),
    49: (
        "New Year's Shrine Visit",
        (("Health", {"energy": 30}), ("Growth", {"all": 5}), ("Skills", {"skill_pts": 35})),
    ),
}
FAN_GOAL = re.compile(r"^by ([A-Za-z]+ [A-Za-z]+ [A-Za-z]{3}): ([\d,]+) fans$")
FINALE_NAMES = {74: "URA Finale Qualifier", 76: "URA Finale Semifinal", 78: "URA Finale Finals"}
START_SKILL_PTS = 120  # ASSUMPTION (old): a career starts with 120 skill points
MAX_UNIQUE_LEVEL = 6
AKIKAWA_GREEN = 60
LAST_TURN = 78
FIRST_TRAINING_TURN = 1


@dataclass
class CareerConfig:
    deck: list[Card] = field(default_factory=list)
    # Goal-race retries, as the bot's Try Again (umabot/policy/planner/retry.py, wired 97dfe86): the game allows 3 in a
    # whole career (live 2026-11-16: two used on Kikuka Sho left "1 more time(s)" for Tenno Sho Spring), and the bot
    # spends at most ALARM_PER_RACE on one race
    alarm_clocks: int = 3
    # ASSUMPTION (old): what two parents give at each inheritance (blue sparks + the flat part), display points
    inherit_stats: dict[str, int] = field(
        default_factory=lambda: {"speed": 28, "stamina": 28, "power": 8, "guts": 8, "wit": 8}
    )
    gc_hello_rate: float = 0.45  # uncertain; EN guide (JP memo ~0.375) (old)
    gc_guest_limit: int = 8  # assumed join-count ceiling; 0 disables guests (old)
    race_scale: float = M.RACE_SCORE_SCALE  # race-outcome calibration (mechanics.RACE_SCORE_SCALE)
    # per-facility scale on every gain of that facility (old: data/live_gain_scale.json measured Wit ~18% higher and
    # the others ~5% lower live than simulated, 11-07/08, Maruzensky's deck); empty = 1.0
    gain_scale: dict[str, float] = field(default_factory=dict)
    # M6 calibration: the inheritance at the career start (Global: before turn 1), display points. ASSUMPTION: the
    # owner's Kitasan legacies, live 2026-11-15 ("Speed +26, Stamina +26, Guts +5, Wit +12"); other legacies differ
    inherit_start: dict[str, int] = field(
        default_factory=lambda: {"speed": 26, "stamina": 26, "power": 0, "guts": 5, "wit": 12}
    )
    # M6 calibration: skill hints the simulator otherwise lacks. ASSUMPTION: the owner's Kitasan legacies' white sparks
    # (Support Formation frame, 2026-11-15; the start inheritance hinted A Kiss for Courage +2 and Chasing After You
    # +1 live); each gets a hint level with `legacy_hint_prob` at every inheritance (the start, then INHERIT_TURNS)
    legacy_sparks: tuple[str, ...] = (
        "A Kiss for Courage",
        "Chasing After You",
        "Firm Conditions ○",
        "Maverick ○",
        "Corner Adept ○",
        "Victory Cheer!",
    )
    legacy_hint_prob: float = 0.5
    # M6 calibration: race fans x this. ASSUMPTION: one live point (2026-11-16 turn 47: 24,810 fans after 4 races; the
    # simulator had 41,905 with the same races): 0.6. Entry criteria (fans_needed) then bite as they do live
    fan_scale: float = 0.6
    # hints from the cards' own events, per deck card per career (spread evenly over the turns). ASSUMPTION: fitted
    # to the live careers' skill buys (17-21 a career): 2 -> 14.7, 4 -> 15.8, 8 -> 17.1, 12 -> 17.6 (M6 report)
    event_hints: float = 8.0
    # M6: the trainee's potential level (1-5): her own skills with need_rank <= it are on the skill list (rank 0
    # always). ASSUMPTION: 1 (the live Kitasan list showed her rank-0 skills, none of rank 2-5)
    potential: int = 1
    # Roadmap R6/R7 (off: the generic UmaAi event, as before): a support event is one of that card's own events from
    # data/events.json (certain outcomes; stats and skill points x the card's event bonus), its choice picked by the
    # policy's event chooser like a live event. Same rate (EVENT_PROB), so only what an event gives changes.
    choice_events: bool = False
    # with choice_events: the trainee's own events (her outfit's and her character's, data/events.json), each at most
    # once a career, this likely a turn before the finale. ASSUMPTION: 0.15 (~11 a career; live careers showed ~21
    # events with choices, the card events give ~14); R7 fits it against the live run DB
    trainee_event_prob: float = 0.15
    # Set up build: the career's two legacies (umabot/legacy), whose pink sparks may raise aptitudes at each
    # inheritance; empty = no pink inheritance (as before). ASSUMPTION: affinity 100 (a middling one) until master.mdb's
    # succession_relation tables are read
    legacies: tuple[Legacy, ...] = ()
    affinity: int = 100


@dataclass
class Preview:
    stat: str
    level: int
    raw: dict[str, int]  # the gains as the training screen shows them (stats + skill_pts), before the >1200 halving
    energy: int
    failure: int
    supports: list[tuple[int | str, bool]]  # (card index | 'director' | 'reporter' | guest, has_hint)
    rainbow: int = 0
    performance: dict[str, int] = field(default_factory=dict)


@dataclass
class Goal:
    turn: int
    kind: str  # race / fans / finale / other (not simulated)
    text: str
    race: Race | None = None
    place: int = 0  # placing needed; 0 = just run
    fans: int = 0
    status: str = "pending"  # pending / met / failed / unchecked


@dataclass
class PendingEvent:
    title: str
    choices: list[tuple[str, dict[str, int]]]
    card: int | None = None  # the deck card whose event it is (choice events); its hints and bond go to that card
    trainee: bool = False  # one of the trainee's own events (choice events)


EventChooser = Callable[["Career", PendingEvent], int]


def _mood(v: int) -> int:
    return max(M.MOOD_MIN, min(M.MOOD_MAX, v))


class Career:
    def __init__(self, tr: Trainee, cfg: CareerConfig | None = None, seed: int = 0) -> None:
        self.cfg = cfg = cfg or CareerConfig()
        if not 0 <= cfg.gc_hello_rate <= 1 or not 0 <= cfg.gc_guest_limit <= 20:
            raise ValueError("invalid GC probability/guest limit")
        self.trainee = tr
        self.plan = tr.plan
        self.rng = random.Random(seed)
        self.seed = seed
        self._card_events: dict[int, list[DbEvent]] = {}  # deck card -> its own events (choice_events)
        self._trainee_events: list[DbEvent] | None = None
        self._trainee_seen: set[str] = set()  # titles of her events already played this career
        self.apt = dict(tr.plan.aptitudes)
        self.style = tr.plan.style.lower()
        self.growth = {s: tr.growth.get(s, 0) for s in STATS}
        self.deck = list(cfg.deck)
        self.caps = dict(facts().stat_caps)
        self.stats = {
            s: M.add_stat(0, tr.base_stats[s] + int(sum(c.get(f"init_{s}") for c in self.deck)), self.caps[s])
            for s in STATS
        }
        for s, v in cfg.inherit_start.items():
            self._add(s, int(v))
        self.pink_procs: list[tuple[int, str]] = []  # (turn, spark) of each pink spark that raised an aptitude
        self._pink_inheritance(0)
        self.hint_levels: dict[int, int] = {}  # skill id -> hint level (the skill list's discount)
        self._legacy_hints()
        self.bond = [min(100, int(c.get("init_bond"))) for c in self.deck]
        self.noncard_bond = dict.fromkeys(NONCARDS, 0)
        self.energy, self.max_energy = 100, 100
        self.mood = 3
        self.skill_pts = START_SKILL_PTS
        self.fans = 0
        self.won_any = False
        self.debuted = False
        self.conditions: list[str] = []
        self.counts = dict.fromkeys(STATS, 0)  # facility attempts (GC: failures count too); level up every 4
        self.alarm = cfg.alarm_clocks
        self.turn = FIRST_TRAINING_TURN
        self.done = False
        self.failed_goal: str | None = None
        self.race_turns: list[int] = []
        self.board: dict[str, list[int | str]] = {s: [] for s in STATS}
        self.hints: set[int] = set()
        self._began: int | None = None
        # Skills the trainee has: only what she buys. M6 calibration (live 2026-11-15): her own rank-0 skills (the
        # plan's "innate" ones) are FOR SALE on the Global skill list, not owned (the live bot bought Early Lead and
        # Long Straightaways at turn 11); `skill_offers` lists them
        self.owned: list[str] = []
        self.bought: list[str] = []
        self.unique_level = min(MAX_UNIQUE_LEVEL, tr.plan.stars)
        self.goals = _goals(tr)
        self.stat = dict.fromkeys(
            (
                "train",
                "fail",
                "big_fail",
                "rest",
                "recreation",
                "infirmary",
                "race",
                "race_wins",
                "race_goal",
                "race_optional",
                "retries",
                "events",
                "summer_train",
            ),
            0,
        )
        self.log: list[tuple[int, str]] = []
        self.branch_picks: dict[str, str] = {}  # planned goal -> the race the game picked instead (plan.branches)
        self._mood_branches = [b for b in tr.plan.branches if b.pick == "mood"]
        for i, b in enumerate(tr.plan.branches):
            if b.pick == "random":  # drawn on its own stream: the career's rolls stay the same as without the branch
                self._swap_goal(b.goals[0], random.Random(f"{seed}:branch:{i}").choice(b.goals))
        self.before_concert: Callable[[Career], None] | None = None
        self.gc = GrandConcert(self)

    # ------------------------------------------------------------ helpers
    def display_stats(self) -> dict[str, int]:
        return {s: M.to_display(self.stats[s]) for s in STATS}

    def card_bonus(self, key: str) -> float:
        return sum(c.get(key) for c in self.deck)

    def _add(self, stat: str, gain: int) -> None:
        self.stats[stat] = M.add_stat(self.stats[stat], gain, self.caps[stat])

    def _lose(self, stat: str, display_loss: int) -> None:
        self._add(stat, -M.loss(self.stats[stat], display_loss))

    def _energy(self, v: float) -> None:
        self.energy = max(0, min(self.max_energy, self.energy + int(v)))

    def _mood(self, v: int) -> None:
        self.mood = _mood(self.mood + int(v))

    # ------------------------------------------------------------ goals
    def next_goal(self) -> Goal | None:
        """The goal the turn screen shows: the next pending one (goals the simulator doesn't check are skipped)."""
        return next((g for g in self.goals if g.status == "pending"), None)

    def _swap_goal(self, planned: str, picked: str) -> None:
        """The game picked `picked` for the goal the plan has as `planned` (a branch goal)."""
        if picked == planned:
            return
        i = next(i for i, g in enumerate(self.goals) if g.text == planned)
        self.goals[i] = _goal(self.trainee, picked)
        self.goals.sort(key=lambda g: g.turn)
        self.branch_picks[planned] = picked
        self.log.append((self.turn, f"goal changed: {planned} -> {picked}"))

    def _mood_branch(self) -> None:
        """A mood branch is decided after its `after` goal race: the mood at that point picks the alternative
        (Agnes Tachyon: Normal or worse after the Satsuki Sho turns the Derby goal into the NHK Mile Cup)."""
        for b in list(self._mood_branches):
            met = any(g.status == "met" and g.race is not None and g.race.name == b.after for g in self.goals)
            if met:
                self._mood_branches.remove(b)
                if b.mood_at_most is not None and self.mood <= b.mood_at_most:
                    self._swap_goal(b.goals[0], b.goals[1])

    def goal_race_today(self) -> Race | None:
        g = next((g for g in self.goals if g.status == "pending" and g.turn == self.turn), None)
        return g.race if g is not None and g.kind in ("race", "finale") else None

    def available_races(self) -> list[Race]:
        """Optional races on the list this turn (the goal race is run by `step` on its own day). Before the first win
        only Maiden races (auto-derby is_available: graded races need a win; old career.py); entry needs the fans."""
        t = self.turn
        if t >= 73 or t <= 12:  # camp turns have races too (live 2026-11-16: turns 37, 39 and 40 raced)
            return []
        out = []
        for r in races_on(t):
            if r.grade == "Debut":
                continue
            if not self.won_any:
                if self.debuted and r.grade == "Maiden":
                    out.append(r)
                continue
            if r.grade != "Maiden" and r.fans_needed <= self.fans:
                out.append(r)
        return out

    # ------------------------------------------------------------ races
    def race_score(self, r: Race) -> float:
        band = _band(r.distance)
        stats = self.display_stats()
        return M.race_score(
            stats,
            self.mood,
            r.grade,
            r.distance,
            self.turn,
            self.apt.get(r.surface.title(), "G"),
            self.apt.get(band, "G"),
            self.style,
            self.apt.get(self.style.title(), "G"),
        ) * M.stamina_factor(stats["stamina"], r.distance, self.turn)

    def _run_race(self, r: Race, need_place: int | None) -> int:
        entries = M.ENTRY_COUNT.get(r.grade, 16)
        score = self.race_score(r)
        place = M.race_place(score, entries, self.rng, self.cfg.race_scale)
        tries = 0
        while need_place and place > need_place and self.alarm > 0 and tries < ALARM_PER_RACE:
            tries += 1
            self.alarm -= 1
            self.stat["retries"] += 1
            place = M.race_place(score, entries, self.rng, self.cfg.race_scale)
        is_goal = need_place is not None
        n, st, sp = M.race_reward(r.grade, is_goal, self.turn, self.card_bonus("race_bonus"))
        pf = M.PLACE_REWARD[place - 1] if place <= len(M.PLACE_REWARD) else M.PLACE_REWARD_LOW
        for s in self.rng.sample(STATS, min(n, len(STATS))):
            self._add(s, int(st * pf))
        self.skill_pts += int(sp * pf)
        base = r.fans[place - 1] if place <= len(r.fans) else 0  # master.mdb single_mode_fan_count by placing
        self.fans += int(base * (1 + self.card_bonus("fan_bonus") / 100.0) * self.cfg.fan_scale)
        if not is_goal:
            self._energy(M.RACE_ENERGY)
        if self.rng.random() < M.RACE_MOOD_UP:
            self._mood(1)
        if place == 1:
            self.won_any = True
            self.stat["race_wins"] += 1
        self.stat["race"] += 1
        self.stat["race_goal" if is_goal else "race_optional"] += 1
        if not is_goal:
            mood_p, skin_p, stats_p = M.streak_penalty(M.race_streak(self.turn, self.race_turns) + 1)
            if self.rng.random() < mood_p:
                self._mood(-1)
            if self.rng.random() < skin_p and M.CONDITION_NAME not in self.conditions:
                self.conditions.append(M.CONDITION_NAME)
            if self.rng.random() < stats_p:
                for s in self.rng.sample(STATS, 3):
                    self._lose(s, 10)
        self.race_turns.append(self.turn)
        self.log.append(
            (self.turn, f"race {r.name} ({r.grade} {r.distance} m) place {place}/{entries} score {score:.0f}")
        )
        return place

    # ------------------------------------------------------------ training
    def begin_turn(self) -> None:
        """Distribute the supports over the facilities (UmaAi randomDistributeCards), roll hints and tokens."""
        if self._began == self.turn:
            return
        self._began = self.turn
        self.board = {s: [] for s in STATS}
        self.hints = set()
        for i, c in enumerate(self.deck):  # the cards' own events (M6 calibration: `event_hints` per card per career)
            if c.hint_skills and self.rng.random() < self.cfg.event_hints / 72.0:
                self.hint_random_skill(i)
        self.gc.open_turn()
        slots: list[str | None] = [*STATS, None]
        for i, c in enumerate(self.deck):
            if c.stat:
                w = [100.0] * 5 + [M.ABSENT_WEIGHT]
                w[STATS.index(c.stat)] += c.get("specialty") + self.gc.active["specialty"]
            else:
                w = [100.0] * 6  # friend / group: no specialty, absent as often
            at = self.rng.choices(slots, weights=w)[0]
            if at:
                self.board[at].append(i)
                if c.stat and self.rng.random() < M.HINT_BASE_PROB * (1 + c.get("hint_freq") / 100.0):
                    self.hints.add(i)
        for n in NONCARDS:
            if n == "reporter" and (self.turn < M.REPORTER_FROM_TURN or self.turn in M.SUMMER_TURNS):
                continue
            at = self.rng.choices(slots, weights=[100] * 5 + [M.NONCARD_ABSENT_WEIGHT])[0]
            if at:
                self.board[at].append(n)
        self.gc.place_guests()
        for s in STATS:
            if len(self.board[s]) > M.MAX_PER_FACILITY:
                self.board[s] = self.rng.sample(self.board[s], M.MAX_PER_FACILITY)
        self.gc.roll_preview()

    def preview(self, stat: str) -> Preview:
        """UmaAi calculateTrainingValueSingle with the Grand Concert table, then the song mastery (old career.py)."""
        lvl = M.facility_level(self.counts[stat], self.turn)
        row = training_table()[(stat, lvl)]
        people = self.board.get(stat, [])
        cards = [p for p in people if isinstance(p, int)]
        basic = {k: float(v) for k, v in row.gains.items()}
        for i in cards:
            for k in list(basic):
                basic[k] += self.deck[i].get(f"bonus_{k}")
        shining = [i for i in cards if self.deck[i].stat == stat and self.bond[i] >= M.BOND_RAINBOW]
        youqing = 1.0
        for i in shining:
            youqing *= 1 + self.deck[i].get("friendship") / 100.0
        xunlian = sum(self.deck[i].get("training_eff") for i in cards)
        ganjing = sum(self.deck[i].get("mood_effect") for i in cards)
        # head count: cards and scenario guests, not the director or reporter (UmaAi Game.cpp
        # calculateTrainingValueSingle: "理事长记者不算"; umasim does the same). hzyhhzy/UmaAi, MIT.
        heads = sum(1 for p in people if p not in NONCARDS)
        mult = (
            (1 + M.HEAD_BONUS * heads)
            * (1 + 0.01 * xunlian)
            * (1 + M.MOOD_STEP * (self.mood - 3) * (1 + 0.01 * ganjing))
            * youqing
        )
        raw: dict[str, int] = {}
        for k, v in basic.items():
            grow = 1 + self.growth.get(k, 0) / 100.0 if k in STATS else 1.0
            raw[k] = int(v * mult * grow * self.cfg.gain_scale.get(stat, 1.0))
        raw = self.gc.adjust(raw, bool(shining))
        cost = -row.energy
        if cost > 0:
            cut = 1.0
            for i in cards:
                cut *= 1 - self.deck[i].get("energy_cut") / 100.0
            energy = -int(cost * cut)
        else:
            energy = -cost + (int(sum(self.deck[i].get("wit_recovery") for i in shining)) if stat == "wit" else 0)
        fmult = 1.0
        for i in cards:
            fmult *= 1 - self.deck[i].get("fail_protect") / 100.0
        fail = M.failure_rate(row.failure_const, self.energy, fmult)
        sups = [(p, isinstance(p, int) and p in self.hints) for p in people]
        return Preview(stat, lvl, raw, energy, fail, sups, len(shining), self.gc.performance(stat, lvl))

    def options(self) -> dict[str, Preview]:
        self.begin_turn()
        return {s: self.preview(s) for s in STATS}

    def _pink_inheritance(self, turn: int) -> None:
        """Each pink spark of the legacies (their own, and their parents' at M.PARENT_FACTOR) may raise its aptitude a
        grade (up to A at the start, S at an Inspiration). Draws from the career's rng only when there are legacies,
        so careers without keep their seeds' sequences."""
        boost = 1 + self.cfg.affinity / 100
        cap = "S" if turn in M.INHERIT_TURNS else "A"  # the start inheritance stops short of S
        for leg in self.cfg.legacies:
            sources = [(leg.pinks, 1.0), *((p, M.PARENT_FACTOR) for p in leg.parents)]
            for pinks, factor in sources:
                for spark, stars in pinks.items():
                    if self.rng.random() < M.PINK_CHANCE[min(3, stars)] * boost * factor:
                        key = APT_KEY[spark]
                        cur = self.apt.get(key, "G")
                        if cur in M.APT_ORDER and M.APT_ORDER.index(cur) < M.APT_ORDER.index(cap):
                            self.apt[key] = M.APT_ORDER[M.APT_ORDER.index(cur) + 1]
                        self.pink_procs.append((turn, spark))

    def _legacy_hints(self) -> None:
        """An inheritance: each legacy spark skill gets a hint level with `legacy_hint_prob` (M6 calibration)."""
        # an inherited unique shares its name with the unique: the buyable id (it has a cost) is the one hinted
        by_name = {info.name: sid for sid, info in skills_by_id().items() if info.base_cost is not None}
        for name in self.cfg.legacy_sparks:
            sid = by_name.get(name)
            if sid is not None and self.rng.random() < self.cfg.legacy_hint_prob:
                self.hint_levels[sid] = min(M.MAX_HINT_LEVEL, self.hint_levels.get(sid, 0) + 1)

    def hint_random_skill(self, card: int | None = None) -> None:
        """A hint: +1 (+ the card's Hint Levels) to one skill the card can teach (any deck card when None)."""
        pool = self.deck if card is None else [self.deck[card]]
        ids = [s for c in pool for s in c.hint_skills if _buyable_id(s)]
        if not ids:
            return
        sid = self.rng.choice(ids)
        extra = int(self.deck[card].get("hint_levels")) if card is not None else 0
        self.hint_levels[sid] = min(M.MAX_HINT_LEVEL, self.hint_levels.get(sid, 0) + 1 + extra)

    def _train(self, stat: str) -> None:
        p = self.preview(stat)
        if self.turn in M.SUMMER_TURNS:
            self.stat["summer_train"] += 1
        self.counts[stat] += 1  # GC: every real attempt, including failure
        if self.rng.random() * 100 < p.failure:
            self.stat["fail"] += 1
            o = M.failure_outcome(stat, p.failure)
            self._energy(o.get("energy", 0))
            self._mood(o.get("mood", 0))
            if "stat" in o:
                self._lose(stat, -o["stat"])
            if o.get("random_n"):
                self.stat["big_fail"] += 1
                for s in self.rng.sample(STATS, o["random_n"]):
                    self._lose(s, -o["random_v"])
            self.log.append((self.turn, f"train {stat}: failure ({p.failure}%) {o}"))
            return
        self.stat["train"] += 1
        for k, v in p.raw.items():
            if k in STATS:
                self._add(k, v)
            elif k == "skill_pts":
                self.skill_pts += v
        self._energy(p.energy)
        hinted: list[int] = []
        hello = False
        for who, hint in p.supports:
            if isinstance(who, int):
                c = self.deck[who]
                self.bond[who] = min(100, self.bond[who] + (M.BOND_TRAIN if c.stat else M.BOND_TRAIN_FRIEND))
                hello = hello or c.char_name == "Light Hello"
                if hint:
                    hinted.append(who)
            elif who in self.noncard_bond:
                b = self.noncard_bond[who]
                g = 2 if b < 40 else 3 if b < 60 else 4 if b < 80 else 5  # UmaAi director / reporter
                if who == "director":
                    self.skill_pts += g
                else:
                    self._add(stat, g)
                self.noncard_bond[who] = min(100, b + M.NONCARD_BOND)
        if hinted:  # UmaAi: one random hint card fires
            h = self.rng.choice(hinted)
            self.bond[h] = min(100, self.bond[h] + M.BOND_HINT)
            self.hint_random_skill(h)
        self.gc.trained(p.performance, hello)
        self.log.append((self.turn, f"train {stat} lv{p.level} +{p.raw} energy {p.energy:+d} rainbow {p.rainbow}"))

    # ------------------------------------------------------------ events
    def apply_effects(self, eff: dict[str, int], card: int | None = None) -> None:
        for k, v in eff.items():
            if k in STATS:
                if v >= 0:
                    self._add(k, int(v))
                else:
                    self._lose(k, -int(v))
            elif k == "all":
                for s in STATS:
                    self._add(s, int(v))
            elif k == "skill_pts":
                self.skill_pts = max(0, self.skill_pts + int(v))
            elif k == "energy":
                self._energy(v)
            elif k == "mood":
                self._mood(v)
            elif k == "hint" and v > 0:
                for _ in range(int(v)):
                    self.hint_random_skill(card)
            elif k == "bond" and card is not None:
                self.bond[card] = max(0, min(100, self.bond[card] + int(v)))

    def card_events(self, i: int) -> list[DbEvent]:
        """Deck card `i`'s own events with outcomes (data/events.json via the event database; sim/data.py's matching
        of a card to its events: its own title or its character's shared events)."""
        if i not in self._card_events:
            from umabot.policy.events.database import EventDatabase, norm

            card = self.deck[i]
            own, shared = norm(card.name), norm(card.char_name)
            self._card_events[i] = [
                e
                for e in EventDatabase.load().events
                if e.owner_type.startswith("support") and norm(e.owner) in (own, shared) and any(e.choices)
            ]
        return self._card_events[i]

    def trainee_events(self) -> list[DbEvent]:
        """The trainee's own events with outcomes: her outfit's (the card she is) and her character's."""
        if self._trainee_events is None:
            from umabot.policy.events.database import EventDatabase, norm

            outfit, character = norm(self.plan.card), norm(self.plan.character)
            self._trainee_events = [
                e
                for e in EventDatabase.load().events
                if any(e.choices)
                and (
                    (e.owner_type == "uma_outfit" and norm(e.owner) == outfit)
                    or (e.owner_type == "uma" and norm(e.owner) == character)
                )
            ]
        return self._trainee_events

    def _trainee_event(self, choose_event: EventChooser | None) -> None:
        left = [e for e in self.trainee_events() if e.title not in self._trainee_seen]
        if not left:
            return
        e = self.rng.choice(left)
        self._trainee_seen.add(e.title)
        self.stat["events"] += 1
        choices = [(f"choice {n}", _effects_dict(effects)) for n, effects in enumerate(e.choices, start=1)]
        self.play_choice_event(PendingEvent(e.title, choices, trainee=True), choose_event)

    def choice_event_from(self, i: int, title: str, choices: list[tuple[str, dict[str, int]]]) -> PendingEvent:
        """An event of deck card `i` with its choices' effects (stats, skill_pts, energy, mood, hint, bond); stats and
        skill points x the card's event bonus (Event Effectiveness)."""
        mult = 1 + self.deck[i].get("event_eff") / 100.0
        out = []
        for label, eff in choices:
            out.append(
                (label, {k: (int(v * mult) if k in (*STATS, "skill_pts") and v > 0 else v) for k, v in eff.items()})
            )
        return PendingEvent(title, out, card=i)

    def play_choice_event(self, ev: PendingEvent, choose_event: EventChooser | None) -> None:
        k = choose_event(self, ev) if choose_event else 0
        k = k if 0 <= k < len(ev.choices) else 0
        self.apply_effects(ev.choices[k][1], card=ev.card)
        self.log.append((self.turn, f"event '{ev.title}' -> choice {k}: {ev.choices[k][1]}"))

    def _db_event(self, i: int, choose_event: EventChooser | None) -> bool:
        """A choice event of card `i` (CareerConfig.choice_events); False when the card has none in the database."""
        events = self.card_events(i)
        if not events:
            return False
        e = self.rng.choice(events)
        choices = [(f"choice {n}", _effects_dict(effects)) for n, effects in enumerate(e.choices, start=1)]
        self.stat["events"] += 1
        self.bond[i] = min(100, self.bond[i] + 5)
        self.play_choice_event(self.choice_event_from(i, e.title, choices), choose_event)
        return True

    def _support_event(self, choose_event: EventChooser | None = None) -> None:
        """UmaAi's generic support event (its strength, skill points, bond, mood and energy), on a stat drawn from the
        card's own events (Card.event_stats, data/events.json) rather than UmaAi's uniformly random one: the game's
        card events raise the card's own stats. Uniform only for a card with no event data. M6 Power gap: with the
        live deck the uniform draw put ~120 Power a career where its events give ~20 (live turn 38, 2026-11-16:
        Power 194 / Guts 322; simulated median before: 274 / 240)."""
        if not self.deck:
            return
        i = self.rng.randrange(len(self.deck))
        if self.cfg.choice_events and self._db_event(i, choose_event):
            return
        self.stat["events"] += 1
        self.bond[i] = min(100, self.bond[i] + 5)
        card = self.deck[i]
        mult = 1 + card.get("event_eff") / 100.0
        if card.event_stats:
            stat = self.rng.choices(STATS, weights=[card.event_stats.get(s, 0.0) for s in STATS])[0]
        else:
            stat = self.rng.choice(STATS)
        self._add(stat, int(M.EVENT_STRENGTH * mult))
        self.skill_pts += int(M.EVENT_STRENGTH * mult)
        if self.rng.random() < 0.4 * (1.0 - self.turn / 78.0):
            self._mood(1)
        if self.rng.random() < 0.5:
            self._energy(10 * (1 + self.deck[i].get("event_recovery") / 100.0))
        elif self.rng.random() < 0.03:
            self._energy(-10)

    def _random_events(self, choose_event: EventChooser | None = None) -> None:
        if self.turn >= 72:  # UmaAi: no random events in the finale
            return
        if self.rng.random() < M.EVENT_PROB:
            self._support_event(choose_event)
        if self.cfg.choice_events and self.rng.random() < self.cfg.trainee_event_prob:
            self._trainee_event(choose_event)
        for p, eff, from_turn in M.RANDOM_EVENTS:
            if self.turn >= from_turn and self.rng.random() < p:
                self.apply_effects(eff)
        if self.conditions and self.rng.random() < M.CONDITION_MOOD_DROP:
            self._mood(-1)
        if not self.conditions and self.turn > 12 and self.rng.random() < M.CONDITION_PROB:
            self.conditions.append(M.CONDITION_NAME)

    # ------------------------------------------------------------ the turn
    def _fail_goal(self, g: Goal, why: str) -> None:
        g.status = "failed"
        self.failed_goal = f"{g.text} ({why})"
        self.done = True
        self.log.append((self.turn, f"GOAL FAILED: {self.failed_goal}"))

    def step(self, action: str, race: Race | None = None, choose_event: EventChooser | None = None) -> None:
        """Play one turn. action: train:<stat> | rest | recreation | infirmary | race (with `race`). On a goal race's
        day the goal race is run whatever the action says (the race day screen offers nothing else)."""
        if self.done:
            raise RuntimeError("career is over")
        self.begin_turn()
        t = self.turn
        goal = next((g for g in self.goals if g.status == "pending" and g.turn == t), None)
        goal_race = self.goal_race_today()
        summer = t in M.SUMMER_TURNS
        if goal_race is not None and goal is not None:
            if goal_race.fans_needed > self.fans:
                self._fail_goal(goal, f"{goal_race.fans_needed - self.fans} more fans needed to enter")
                return
            if goal.kind == "race" and goal_race.grade != "Debut" and not self.won_any:
                self._fail_goal(goal, "no race won yet (maiden)")
                return
            place = self._run_race(goal_race, goal.place)
            if goal_race.grade == "Debut":
                self.debuted = True
            if goal.place and place > goal.place:
                self._fail_goal(goal, f"placed {place}")
                return
            goal.status = "met"
        elif action == "race":
            if race is None or race not in self.available_races():
                raise ValueError(f"race {race} not available on turn {t}")
            self._run_race(race, None)
        elif action.startswith("train:"):
            self._train(action[6:])
        elif action == "rest" or (action == "recreation" and summer):
            self.stat["rest"] += 1
            if summer:
                self.apply_effects(M.SUMMER_REST)
                self.conditions.clear()
            else:
                _, e, m = self.rng.choices(M.REST_TABLE, weights=[x[0] for x in M.REST_TABLE])[0]
                self._energy(e)
                self._mood(m)
        elif action == "recreation":
            self.stat["recreation"] += 1
            _, e, m = self.rng.choices(M.RECREATION, weights=[x[0] for x in M.RECREATION])[0]
            self._energy(e)
            self._mood(m)
        elif action == "infirmary":
            self.stat["infirmary"] += 1
            self.conditions.clear()
            self._energy(M.INFIRMARY_ENERGY)
        else:
            raise ValueError(f"unknown action '{action}'")
        if not action.startswith(("race", "train:")):
            self.log.append((t, action))
        self._random_events(choose_event)
        if self._mood_branches:
            self._mood_branch()
        if goal is not None and goal.status == "pending" and goal.kind == "fans":
            if self.fans < goal.fans:
                self._fail_goal(goal, f"{self.fans} fans")
                return
            goal.status = "met"
        if t in M.INHERIT_TURNS:
            self._pink_inheritance(t)
            self._legacy_hints()
            for s, v in self.cfg.inherit_stats.items():
                self._add(s, int(v))
            self.log.append((t, f"inheritance {self.cfg.inherit_stats}"))
        self._fan_milestone(t)
        if t in facts().concert_turns():
            if self.before_concert:
                self.before_concert(self)
            self.gc.concert()
        self.turn += 1
        if self.turn > LAST_TURN:
            self.done = True
            return
        self._fixed_events(choose_event)

    def _fan_milestone(self, t: int) -> None:
        """Unique-skill level-ups at the fan milestones (GCFacts; dirt trainees have lower bars)."""
        for i, m in enumerate(facts().fan_milestones):
            if m.turn != t:
                continue
            need = m.fans_dirt if self.plan.surface.lower() == "dirt" else m.fans
            akikawa_ok = i != 1 or self.noncard_bond["director"] >= AKIKAWA_GREEN
            if self.fans >= need and akikawa_ok:
                self.unique_level = min(MAX_UNIQUE_LEVEL, self.unique_level + 1)
                self.log.append((t, f"unique skill level {self.unique_level} ({self.fans} fans)"))

    def _fixed_events(self, choose_event: EventChooser | None) -> None:
        """Calendar events that open a turn: New Year's choice (Classic), Shrine visit and raffle (Senior). Doc 04."""
        if self.turn in FIXED_EVENTS:
            title, choices = FIXED_EVENTS[self.turn]
            ev = PendingEvent(title, [(c, dict(e)) for c, e in choices])
            k = choose_event(self, ev) if choose_event else 0
            k = k if 0 <= k < len(choices) else 0
            self.apply_effects(choices[k][1])
            self.log.append((self.turn, f"event '{title}' -> choice {k}: {choices[k][1]}"))
        elif self.turn == M.RAFFLE_TURN:
            _, e, m, a = self.rng.choices(M.RAFFLE, weights=[x[0] for x in M.RAFFLE])[0]
            self._energy(e)
            self._mood(m)
            if a:
                self.apply_effects({"all": a})

    # ------------------------------------------------------------ skills and rating
    def skill_offers(self) -> list[tuple[str, int]]:
        """The skill list: the trainee's own skills her potential unlocks and every hinted skill, not owned, at its
        discounted cost (name, cost)."""
        cat = catalogue()
        out = []
        levels = dict(self.hint_levels)
        for sid, rank in self.trainee.skills:
            if rank <= self.cfg.potential:
                levels.setdefault(sid, 0)
        for sid, level in sorted(levels.items()):
            info = skills_by_id().get(sid)
            if info is None or info.base_cost is None or info.name in self.owned:
                continue
            out.append((info.name, M.skill_cost(info.base_cost, level)))
        return [(n, c) for n, c in out if cat.buyable(n) is not None]

    def learn(self, name: str, cost: int) -> None:
        if cost > self.skill_pts:
            raise ValueError(f"{name} costs {cost}, {self.skill_pts} points left")
        self.skill_pts -= cost
        self.owned.append(name)
        self.bought.append(name)
        self.log.append((self.turn, f"learn skill {name} for {cost}"))

    def skill_score(self) -> int:
        """Owned skills' rating: grade x aptitude multiplier, the best version per group (a gold replaces its white)."""
        cat = catalogue()
        best: dict[int, float] = {}
        for name in self.owned:
            info = cat.buyable(name)
            if info is None:
                continue
            v = info.grade * apt_mult(info, self.apt)
            best[info.group] = max(best.get(info.group, v), v)
        return int(sum(best.values()))

    def unique_score(self) -> int:
        return self.unique_level * (170 if self.plan.stars >= 3 else 120)  # 03_rating_and_rank.md section 4

    def rating(self) -> int:
        return rating_tables().stat_score(self.display_stats()) + self.unique_score() + self.skill_score()

    def result(self) -> dict[str, object]:
        rating = self.rating()
        stat_score = rating_tables().stat_score(self.display_stats())
        checked = [g for g in self.goals if g.kind != "other"]
        return {
            "seed": self.seed,
            "trainee": self.plan.card,
            "turn": min(self.turn, LAST_TURN),
            "stats": self.display_stats(),
            "skill_pts": self.skill_pts,
            "fans": self.fans,
            "rating": rating,
            "rank": rating_tables().rank(rating),
            "aptitudes": dict(self.apt),  # at the career's end (pink inheritance may have raised some)
            "stat_score": stat_score,
            "unique_score": self.unique_score(),
            "skill_score": self.skill_score(),
            "rating_proxy": rating + 2 * self.skill_pts,  # the old simulator's 2 x unspent skill points
            "skills_bought": list(self.bought),
            "failed_goal": self.failed_goal,
            "branch_picks": dict(self.branch_picks),
            "complete": self.done and self.failed_goal is None,
            "goals_met": sum(1 for g in checked if g.status == "met"),
            "goals": len(checked),
            "energy": self.energy,
            "mood": self.mood,
            "gc": self.gc.result(),
            "facility_levels": {s: M.facility_level(self.counts[s], self.turn) for s in STATS},
            **{f"n_{k}": v for k, v in self.stat.items()},
        }


# ---------------------------------------------------------------- setup helpers
def _band(distance: int) -> str:
    return "Sprint" if distance <= 1400 else "Mile" if distance <= 1800 else "Medium" if distance <= 2400 else "Long"


def _pick(rows: list[Race], surface: str, distance: int | None) -> Race | None:
    if not rows:
        return None
    return min(rows, key=lambda r: (r.surface != surface, abs(r.distance - (distance or r.distance)), r.distance))


def _goal(tr: Trainee, text: str) -> Goal:
    plan = tr.plan
    g = parse_goal(text)
    if g is not None:
        turn, name, place = g
        rows = [r for r in races_on(turn) if r.name == name]
        debut = M.FINALE_DISTANCE.get(plan.distance) if name == "Junior Make Debut" else None
        race = _pick(rows, plan.surface.lower(), debut)
        if race is None:
            return Goal(turn, "other", text, status="unchecked")
        return Goal(turn, "race", text, race, place)
    m = FAN_GOAL.match(text.strip())
    if m:
        return Goal(goal_turn(m.group(1)), "fans", text, fans=int(m.group(2).replace(",", "")))
    return Goal(0, "other", text, status="unchecked")


def _goals(tr: Trainee) -> list[Goal]:
    """The plan's career goals (single races and fan goals) and the three finale races (ASSUMPTION, old: each must be
    won). Other goals ("top 3 in 3 G1 races") are kept as 'other' and not checked. A branch goal (plan.branches) starts
    as its planned race; Career swaps in the race the game picks."""
    plan = tr.plan
    surface = plan.surface.lower()
    out = [_goal(tr, text) for text in plan.career_goals]
    for turn, name in FINALE_NAMES.items():
        race = _pick([r for r in races_on(turn) if r.name == name], surface, M.FINALE_DISTANCE.get(plan.distance))
        if race is not None:
            out.append(Goal(turn, "finale", f"{name} (win)", race, 1))
    return sorted(out, key=lambda g: g.turn)


def _buyable_id(sid: int) -> bool:
    info = skills_by_id().get(sid)
    return info is not None and info.base_cost is not None


def _effects_dict(effects: tuple[Effect, ...]) -> dict[str, int]:
    """A database choice's certain effects as the simulator's dict (stats, skill_pts, energy, mood, hint, bond)."""
    out: dict[str, int] = {}
    keys = {"energy": "energy", "sp": "skill_pts", "mood": "mood", "hint": "hint", "bond": "bond"}
    for e in effects:
        key = e.key if e.kind == "stat" else keys.get(e.kind)
        if key is not None:
            out[key] = out.get(key, 0) + e.amount
    return out
