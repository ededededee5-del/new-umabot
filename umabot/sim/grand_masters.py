"""Experimental Grandmasters career (Phase G3), not calibrated to a live career: no Grandmasters career has been played.

`GMCareer` is the Grand Concert `Career` (career.py) with the concert machinery replaced by the Insight Tree:
- the training table is the scenario's (umasim's 'gm' rows in docs/reference/game-knowledge/data/
  training_tables_umasim_JP.csv, Lv1-Lv6; the test checks Lv1 and camp against master.mdb's training.json);
- facility levels come from facility points (2 a successful training outside camp, 1 a fragment of that type, 8 to
  every facility for a year-end win, 4 for a loss; a level every 12 points; GameTora 2026-12-02 = UmaAi grandMasters
  Game.cpp); camp is Lv5; Darley's absorb turn is Lv6 ("facilities above Lv5");
- fragments (from turn 3, one an action, at most 8): a friendship training gives 2 (Wit 45 %: umasim GmCalculator
  predictKnowledgeCount; UmaAi says 40 %), a goal / year-end race 2, rest, recreation and optional races 2 with 20 %
  (umasim), normal training 1; at 7 slots never 2. Colours: each turn the five facilities draw from a shuffled R R B B
  Y Y (umasim), other actions a random colour; a double takes its facility's colour twice (ASSUMPTION). Types: the
  training's own stats 0.8 (Guts 0.85) of the time (umasim);
- the tree's bonus: a pair of slots is a crystal worth +2 (same colour) or +3 (mixed) on its left piece's type, a lone
  fragment +1; the bonus goes to the stats the training already raises, before the multiplier (umasim GmStatus;
  merged crystals' extra levels are not modelled);
- Wisdom (the 8th fragment, absorbed by the player): the goddess of `policy.wisdom_colour` (a tie: a coin flip) levels
  up (max 5); her passive effects are master.mdb's (goddesses.json: training +5/8/11/13/15 % each, Darley's energy
  discount, Barb's hint rate); the absorb turn's effect: Darley +50 energy, Great mood, Lv6, race x1.35; Barb a hint
  and +6 stat / +20 SP for each card on the trained facility; Byerley every card on a facility trains as friendship;
  no fragments from that turn's action (ASSUMPTION: GameTora "no fragments on the turn after absorbing");
- year-end races on 24 / 48 / 72 and the final on 78 replace the URA finale: GUR / WBC / SWBC +10 / 15 / 20 all and
  +50 / 60 / 70 SP for a win, +5 / 10 / 15 and +40 / 50 / 60 for a loss (GameTora); goddess extras at her level >= the
  year (UmaAi: Darley +20/30/45 SP, Barb +10/20/30 SP, Byerley +2/4/6 all); the final +20 all +80 SP for a win,
  ASSUMPTION +10 all +60 SP for a loss. A loss is no game over. The race runs at the trainee's plan distance (the game
  uses the type she raced most). Fans: the turn's G1 fan table (ASSUMPTION). A trainee goal on one of those turns is
  not checked (the year-end race takes the turn; ASSUMPTION).
Not modelled: Byerley's support-event bonus and chain chance, Barb's after-training event chance, 'Those Who Ran
Before', the turn-77 ending bonus, the scenario link card.

`GMPlayer` is the sim adapter's PolicyPlayer with no lessons, the Grandmasters plugin, and the Insight Tree rules
(umabot/policy/scenarios/grand_masters/policy.py): absorb when `absorb_now`, and `gm_terms` added to the training
scorer.
"""

from __future__ import annotations

import csv
import json
import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from functools import cache

from umabot.core.state import PERF, FacilityRead, TurnState
from umabot.policy.memory import CareerMemory
from umabot.policy.planner.turn import TurnDecider
from umabot.policy.scenarios.common import ScenarioFacts
from umabot.policy.scenarios.grand_masters import DATA_DIR, GrandMasters, load_gm_facts
from umabot.policy.scenarios.grand_masters.policy import (
    COLOURS,
    GODDESS,
    NO_DOUBLE_AT,
    SLOTS,
    GMTurn,
    absorb_now,
    gm_terms,
    wisdom_colour,
)
from umabot.policy.types import TurnDecision
from umabot.sim import career as C
from umabot.sim import mechanics as M
from umabot.sim.adapter import PolicyPlayer
from umabot.sim.data import TRAINING_CSV, Race, Trainee, TrainingRow, races_on, rating_tables
from umabot.sim.deck import Card
from umabot.sim.mechanics import STATS

GM_TRAINING_ROWS = "Grand Masters (gm, Global Dec 2026)"
FINAL_TURN = 78
YEAR_END = {24: ("Growth Race", 10, 50, 5, 40), 48: ("WBC", 15, 60, 10, 50), 72: ("SWBC", 20, 70, 15, 60)}
FINAL = ("Grandmasters", 20, 80, 10, 60)  # win all / SP, loss all / SP (loss: ASSUMPTION)
GODDESS_EXTRA = {  # UmaAi grandMasters GameConstants: per year (1..3) at her level >= the year
    "darley": ("skill_pts", (20, 30, 45)),
    "barb": ("skill_pts", (10, 20, 30)),
    "byerley": ("all", (2, 4, 6)),
}
FRAGMENT_FROM = 3
POINTS_PER_LEVEL = 12
TRAIN_POINTS = 2
RACE_POINTS_WIN, RACE_POINTS_LOSS = 8, 4
WIT_DOUBLE = 0.45  # umasim GmCalculator (UmaAi 0.40)
OTHER_DOUBLE = 0.20  # rest / recreation / optional race (umasim)
DARLEY_ENERGY, DARLEY_RACE = 50, 1.35
BARB_STAT, BARB_SP = 6, 20
FRAGMENT_TYPES = (*STATS, "skill_pts")
ABSORB_RULE = "GM-ABSORB"
# master.mdb single_mode_venus_spirit_effect effect types (docs/notes/grandmasters-data-2026-12-07.md: inferred)
EFFECT_TRAINING, EFFECT_ENERGY_CUT, EFFECT_HINT = 2, 7, 3


@cache
def gm_facts() -> ScenarioFacts:
    return load_gm_facts()


@cache
def gm_training_table() -> dict[tuple[str, int], TrainingRow]:
    out: dict[tuple[str, int], TrainingRow] = {}
    with TRAINING_CSV.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["scenario"] != GM_TRAINING_ROWS:
                continue
            gains = {s: int(r[s]) for s in STATS if int(r[s])}
            if int(r["skill_pts"]):
                gains["skill_pts"] = int(r["skill_pts"])
            out[(r["facility"], int(r["level"]))] = TrainingRow(int(r["failure_const"]), gains, int(r["energy"]))
    if len(out) != 30:
        raise ValueError(f"{TRAINING_CSV}: expected 30 Grandmasters training rows (Lv1-6), got {len(out)}")
    return out


@cache
def passive_table() -> dict[str, dict[int, dict[int, int]]]:
    """goddess -> level -> effect type -> value (master.mdb goddesses.json; level 0 = nothing)."""
    raw = json.loads((DATA_DIR / "goddesses.json").read_text(encoding="utf-8"))
    out: dict[str, dict[int, dict[int, int]]] = {}
    for key, g in raw.items():
        out[key] = {0: {}}
        for lv in g["levels"]:
            out[key][lv["level"]] = {e["type"]: e["values"][1] for e in lv["passive"]}
    return out


@dataclass
class GMState:
    """The Insight Tree, the goddesses' levels and the facility points."""

    levels: dict[str, int] = field(default_factory=lambda: dict.fromkeys(GODDESS.values(), 0))
    slots: list[tuple[str, str]] = field(default_factory=list)  # (colour, type), in arrival order
    points: dict[str, int] = field(default_factory=lambda: dict.fromkeys(STATS, 0))
    active: str | None = None  # the goddess absorbed this turn
    full_since: int | None = None
    no_fragment_turn: int | None = None
    absorbed: list[tuple[int, str]] = field(default_factory=list)
    year_end: list[tuple[int, int]] = field(default_factory=list)  # (turn, place)
    fragments: int = 0

    def level(self, stat: str, turn: int) -> int:
        if self.active == "darley":
            return M.MAX_LEVEL + 1
        if turn in M.SUMMER_TURNS:
            return M.MAX_LEVEL
        return min(M.MAX_LEVEL, 1 + self.points[stat] // POINTS_PER_LEVEL)

    def points_to_next(self, stat: str) -> int:
        if self.points[stat] >= (M.MAX_LEVEL - 1) * POINTS_PER_LEVEL:
            return 0
        return POINTS_PER_LEVEL - self.points[stat] % POINTS_PER_LEVEL

    def add_fragments(self, n: int, colours: Sequence[str], types: str | Sequence[str], rng: random.Random) -> int:
        """Add up to `n` fragments (never a double at 7, nothing at 8); returns how many went in."""
        if len(self.slots) >= NO_DOUBLE_AT:
            n = min(n, SLOTS - len(self.slots))
        added = 0
        for i in range(n):
            t = types if isinstance(types, str) else types[i]
            self.slots.append((colours[min(i, len(colours) - 1)], t))
            if t in self.points:
                self.points[t] += 1
            added += 1
        self.fragments += added
        return added

    def bonus(self, gains: Mapping[str, int]) -> dict[str, int]:
        """The tree's training bonus for a training whose gains are `gains` (stats and skill_pts)."""
        out: dict[str, int] = {}
        for i in range(0, len(self.slots), 2):
            pair = self.slots[i : i + 2]
            kind = pair[0][1]
            value = 1 if len(pair) == 1 else 2 if pair[0][0] == pair[1][0] else 3
            if gains.get(kind, 0) > 0:
                out[kind] = out.get(kind, 0) + value
        return out

    def passive(self, effect: int) -> int:
        return sum(passive_table()[g][lv].get(effect, 0) for g, lv in self.levels.items())

    def training_bonus(self) -> int:
        return self.passive(EFFECT_TRAINING)

    def result(self) -> dict[str, object]:
        return {
            "levels": dict(self.levels),
            "absorbed": list(self.absorbed),
            "year_end": list(self.year_end),
            "fragments": self.fragments,
            "points": dict(self.points),
        }


class _NoConcert:
    """Career's Grand Concert hooks, emptied (Grandmasters has no concerts, tokens or lessons)."""

    def __init__(self) -> None:
        self.active = {"specialty": 0, "friendship": 0}
        self.wallet: dict[str, int] = dict.fromkeys(PERF, 0)  # the adapter reads it; never shown (no lessons)
        self.interval_songs = self.interval_techniques = 0
        self.learned: list[str] = []

    def open_turn(self) -> None: ...
    def place_guests(self) -> None: ...
    def roll_preview(self) -> None: ...
    def trained(self, performance: dict[str, int], hello: bool) -> None: ...
    def concert(self) -> None: ...

    def adjust(self, raw: dict[str, int], rainbow: bool) -> dict[str, int]:
        return raw

    def performance(self, stat: str, level: int) -> dict[str, int]:
        return {}

    def cards(self) -> tuple[()]:
        return ()

    def result(self) -> dict[str, object]:
        return {"songs": [], "free_songs": [], "concerts": [], "great_concerts": 0}


def _type_weights(row: TrainingRow) -> list[float]:
    """umasim GmCalculator: a training's own stats (and SP) share 0.8 (0.85 for Guts' four), the rest 0.2 (0.15)."""
    own = [t for t in FRAGMENT_TYPES if row.gains.get(t, 0) > 0]
    share = 0.85 if len(own) >= 4 else 0.8
    rest = [t for t in FRAGMENT_TYPES if t not in own]
    return [share / len(own) if t in own else (1 - share) / max(1, len(rest)) for t in FRAGMENT_TYPES]


class GMCareer(C.Career):
    def __init__(
        self, tr: Trainee, cfg: C.CareerConfig | None = None, seed: int = 0, deck: Sequence[Card] | None = None
    ) -> None:
        if cfg is None and deck is not None:
            cfg = C.CareerConfig(deck=list(deck))
        super().__init__(tr, cfg, seed)
        self.gc = _NoConcert()  # type: ignore[assignment]
        self.caps = dict(gm_facts().stat_caps)
        self.gm = GMState()
        self.colours: dict[str, str] = {}
        races = self._year_end_races()
        kept = []
        for g in self.goals:
            if g.kind == "finale":
                continue  # no URA finale
            if g.turn in races and g.kind in ("race", "fans"):
                g.status, g.kind = "unchecked", "other"  # the year-end race takes the turn (ASSUMPTION)
            kept.append(g)
        for turn, race in races.items():
            kept.append(C.Goal(turn, "gm", f"{race.name} (year-end)", race, 0))
        self.goals = sorted(kept, key=lambda g: g.turn)

    def _year_end_races(self) -> dict[int, Race]:
        dist = M.FINALE_DISTANCE.get(self.plan.distance, 2000)
        surface = self.plan.surface.lower()
        out = {}
        for turn, name in [*((t, v[0]) for t, v in YEAR_END.items()), (FINAL_TURN, FINAL[0])]:
            g1 = [r for r in races_on(min(turn, 72)) if r.grade == "G1"]
            fans = C._pick(g1, surface, dist).fans if g1 else ()  # type: ignore[union-attr]
            out[turn] = Race(turn, name, "G1", dist, surface, 0, fans)
        return out

    # ------------------------------------------------------------ goals the turn screen shows
    def next_goal(self) -> C.Goal | None:
        return next((g for g in self.goals if g.status == "pending" and g.kind != "gm"), None)

    def goal_race_today(self) -> Race | None:
        g = next((g for g in self.goals if g.status == "pending" and g.turn == self.turn), None)
        return g.race if g is not None and g.kind in ("race", "finale", "gm") else None

    # ------------------------------------------------------------ the turn
    def begin_turn(self) -> None:
        if self._began == self.turn:
            return
        super().begin_turn()
        pool = ["red", "red", "blue", "blue", "yellow", "yellow"]
        self.rng.shuffle(pool)
        self.colours = dict(zip(STATS, pool, strict=False))
        barb = self.gm.passive(EFFECT_HINT)
        if barb:
            for s in STATS:
                for i in self.board[s]:
                    if isinstance(i, int) and i not in self.hints and self.deck[i].stat:
                        p = M.HINT_BASE_PROB * (1 + self.deck[i].get("hint_freq") / 100.0) * barb / 100.0
                        if self.rng.random() < p:
                            self.hints.add(i)

    def absorb(self) -> str:
        """Absorb the full tree's Wisdom (the green button): the goddess levels up and her turn effect starts."""
        if len(self.gm.slots) < SLOTS:
            raise ValueError("the tree is not full")
        colour = wisdom_colour([c for c, _ in self.gm.slots])
        picked: str
        if colour is None:
            top = max(sum(c == x for c, _ in self.gm.slots) for x in COLOURS)
            picked = self.rng.choice([x for x in COLOURS if sum(c == x for c, _ in self.gm.slots) == top])
        else:
            picked = colour
        goddess = GODDESS[picked]
        self.gm.levels[goddess] = min(5, self.gm.levels[goddess] + 1)
        self.gm.slots = []
        self.gm.full_since = None
        self.gm.active = goddess
        self.gm.no_fragment_turn = self.turn
        self.gm.absorbed.append((self.turn, goddess))
        if goddess == "darley":
            self._energy(DARLEY_ENERGY)
            self.mood = M.MOOD_MAX
        self.log.append((self.turn, f"GM absorb {goddess} -> Lv{self.gm.levels[goddess]}"))
        return goddess

    def preview(self, stat: str) -> C.Preview:
        """Career.preview (UmaAi calculateTrainingValueSingle) with the Grandmasters table, level, tree bonus,
        Wisdom training bonus, Darley's energy discount and Byerley's all-friendship turn."""
        lvl = self.gm.level(stat, self.turn)
        row = gm_training_table()[(stat, lvl)]
        people = self.board.get(stat, [])
        cards = [p for p in people if isinstance(p, int)]
        basic = {k: float(v) for k, v in row.gains.items()}
        for i in cards:
            for k in list(basic):
                basic[k] += self.deck[i].get(f"bonus_{k}")
        for k, extra in self.gm.bonus(row.gains).items():
            basic[k] = basic.get(k, 0.0) + extra
        if self.gm.active == "byerley":
            shining = [i for i in cards if self.deck[i].stat]
        else:
            shining = [i for i in cards if self.deck[i].stat == stat and self.bond[i] >= M.BOND_RAINBOW]
        youqing = 1.0
        for i in shining:
            youqing *= 1 + self.deck[i].get("friendship") / 100.0
        xunlian = sum(self.deck[i].get("training_eff") for i in cards)
        ganjing = sum(self.deck[i].get("mood_effect") for i in cards)
        heads = sum(1 for p in people if p not in C.NONCARDS)
        mult = (
            (1 + M.HEAD_BONUS * heads)
            * (1 + 0.01 * xunlian)
            * (1 + M.MOOD_STEP * (self.mood - 3) * (1 + 0.01 * ganjing))
            * youqing
            * (1 + 0.01 * self.gm.training_bonus())
        )
        raw: dict[str, int] = {}
        for k, v in basic.items():
            grow = 1 + self.growth.get(k, 0) / 100.0 if k in STATS else 1.0
            raw[k] = int(v * mult * grow * self.cfg.gain_scale.get(stat, 1.0))
        cost = -row.energy
        if cost > 0:
            cut = 1 - self.gm.passive(EFFECT_ENERGY_CUT) / 100.0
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
        # the read's level stops at 5 (FacilityRead; ASSUMPTION: the screen shows Darley's push as Lv5 with the
        # Lv6 gains); the gains above are Lv6's
        return C.Preview(stat, min(lvl, M.MAX_LEVEL), raw, energy, fail, sups, len(shining), {})

    def _train(self, stat: str) -> None:
        fails = self.stat["fail"]
        super()._train(stat)
        if self.stat["fail"] != fails:
            return
        if self.turn not in M.SUMMER_TURNS:
            self.gm.points[stat] += TRAIN_POINTS
        if self.gm.active == "barb":
            for i in self.board[stat]:
                if isinstance(i, int):
                    self.hint_random_skill(i)
                    self._add(self.deck[i].stat or stat, BARB_STAT)
                    self.skill_pts += BARB_SP

    def _run_race(self, r: Race, need_place: int | None) -> int:
        if self.turn not in YEAR_END and self.turn != FINAL_TURN:
            return super()._run_race(r, need_place)
        entries = M.ENTRY_COUNT["G1"]
        score = self.race_score(r)
        place = M.race_place(score, entries, self.rng, self.cfg.race_scale)
        win = place == 1
        if self.turn == FINAL_TURN:
            _, w_all, w_sp, l_all, l_sp = FINAL
        else:
            _, w_all, w_sp, l_all, l_sp = YEAR_END[self.turn]
        stats, sp = (w_all, w_sp) if win else (l_all, l_sp)
        stats, sp = int(stats), int(sp)
        if self.turn in YEAR_END:
            year = sorted(YEAR_END).index(self.turn) + 1
            for g, (kind, by_year) in GODDESS_EXTRA.items():
                if self.gm.levels[g] >= year:
                    if kind == "all":
                        stats += by_year[year - 1]
                    else:
                        sp += by_year[year - 1]
            for s in STATS:
                self.gm.points[s] += RACE_POINTS_WIN if win else RACE_POINTS_LOSS
        mult = DARLEY_RACE if self.gm.active == "darley" else 1.0
        self.apply_effects({"all": int(stats * mult), "skill_pts": int(sp * mult)})
        base = r.fans[place - 1] if place <= len(r.fans) else 0
        self.fans += int(base * (1 + self.card_bonus("fan_bonus") / 100.0) * self.cfg.fan_scale)
        if win:
            self.won_any = True
            self.stat["race_wins"] += 1
        self.stat["race"] += 1
        self.stat["race_goal"] += 1
        self.race_turns.append(self.turn)
        self.gm.year_end.append((self.turn, place))
        self.log.append((self.turn, f"GM race {r.name} place {place}/{entries} score {score:.0f}"))
        return place

    def step(self, action: str, race: Race | None = None, choose_event: C.EventChooser | None = None) -> None:
        if self.done:
            raise RuntimeError("career is over")
        self.begin_turn()
        t = self.turn
        forced = self.goal_race_today() is not None
        stat = action[6:] if action.startswith("train:") and not forced else None
        p = self.preview(stat) if stat else None
        fails = self.stat["fail"]
        super().step(action, race, choose_event)
        self.gm.active = None
        if self.failed_goal is not None or t < FRAGMENT_FROM or t == self.gm.no_fragment_turn:
            return
        if forced:
            n, colours, types = 2, [str(self.rng.choice(COLOURS))], [self.rng.choice(FRAGMENT_TYPES) for _ in range(2)]
        elif stat is not None and p is not None:
            double = p.rainbow > 0 and (stat != "wit" or self.rng.random() < WIT_DOUBLE)
            n = 2 if double else 1
            colours = [self.colours[stat]]
            row = gm_training_table()[(stat, min(p.level, M.MAX_LEVEL))]
            types = self.rng.choices(FRAGMENT_TYPES, weights=_type_weights(row), k=n)
            del fails  # a failed training still gives its fragment (ASSUMPTION: one an action)
        else:
            n = 2 if self.rng.random() < OTHER_DOUBLE else 1
            colours, types = [str(self.rng.choice(COLOURS))], [self.rng.choice(FRAGMENT_TYPES) for _ in range(n)]
        self.gm.add_fragments(n, colours, types, self.rng)
        if len(self.gm.slots) >= SLOTS and self.gm.full_since is None:
            self.gm.full_since = t + 1

    def result(self) -> dict[str, object]:
        res = super().result()
        res["facility_levels"] = {s: self.gm.level(s, FINAL_TURN) for s in STATS}
        res["gm"] = self.gm.result()
        return res


class _GMDecider(TurnDecider):
    """The training scorer plus the Insight Tree terms (policy.gm_terms) from the simulated facility."""

    def __init__(self, scenario: GrandMasters, car: GMCareer) -> None:
        super().__init__(scenario, rating_tables(), car.plan, scenario.scorer)
        self.car = car
        self.gm_weights = scenario.gm

    def train_terms(self, state: TurnState, read: FacilityRead, akikawa: int | None = None) -> dict[str, float]:
        terms = super().train_terms(state, read, akikawa)
        p = self.car.preview(read.facility)
        gm = self.car.gm
        terms.update(gm_terms(read, p.rainbow, gm.points_to_next(read.facility), len(gm.slots), self.gm_weights))
        return terms


class GMPlayer(PolicyPlayer):
    """The sim adapter's player for a Grandmasters career: no lessons; the tree's absorb rule before the gates."""

    def __init__(self, scenario: GrandMasters | None = None, buy_skills: bool = True) -> None:
        super().__init__(scenario or GrandMasters(), buy_skills)  # type: ignore[arg-type]
        self.gm_scenario: GrandMasters = self.scenario  # type: ignore[assignment]

    def turn_state(self, car: C.Career) -> TurnState:
        return super().turn_state(car).model_copy(update={"concert_in": None, "performance": None})

    def spend_lessons(self, car: C.Career, energy: int | None) -> None:
        return None

    def decide(self, car: C.Career, state: TurnState, memory: CareerMemory) -> TurnDecision:
        assert isinstance(car, GMCareer)
        w = self.gm_scenario.gm
        if len(car.gm.slots) >= SLOTS:
            board = [sum(isinstance(i, int) for i in car.board[s]) for s in STATS]
            camp_next = car.turn + 1 in M.SUMMER_TURNS and car.turn not in M.SUMMER_TURNS
            t = GMTurn(
                turn=car.turn,
                energy=state.energy,
                slots=len(car.gm.slots),
                colour=wisdom_colour([c for c, _ in car.gm.slots]),
                full_for=car.turn - (car.gm.full_since or car.turn),
                max_cards=max(board),
                camp_next=camp_next,
                year_end_next=car.turn + 1 in (*w.year_end_turns, w.final_turn),
            )
            if absorb_now(t, w):
                goddess = car.absorb()
                self._log(car.turn, "absorb", f"absorb:{goddess}", (ABSORB_RULE,), "planner")
                self.stats.rules[ABSORB_RULE] += 1
                state = self.turn_state(car)
        st = self.scenario.scenario_state(state)
        decision = self.scenario.gates(state, st, memory)
        if decision is None:
            decision = _GMDecider(self.gm_scenario, car).decide(
                state, st, memory, self.facility_reads(car), self.akikawa_bonds(car)
            )
        return decision


def play_gm_career(
    card: str,
    seed: int,
    deck: list[tuple[int | str, int]] | None = None,
    scenario: GrandMasters | None = None,
    buy_skills: bool = True,
    cfg: Mapping[str, object] | None = None,
) -> tuple[dict[str, object], GMPlayer]:
    """One Grandmasters career with the new policy (sim adapter play_career's twin)."""
    from umabot.sim.data import deck_from, plan_deck, trainee

    tr = trainee(card)
    specs = deck if deck is not None else [(n, 4) for n in plan_deck(tr.plan.card)]
    ccfg = C.CareerConfig(deck=deck_from(specs, tr.plan.character), **dict(cfg or {}))  # type: ignore[arg-type]
    player = GMPlayer(scenario, buy_skills)
    return player.play(GMCareer(tr, ccfg, seed=seed)), player


__all__ = ["FINAL_TURN", "GMCareer", "GMPlayer", "GMState", "gm_facts", "gm_training_table", "play_gm_career"]
