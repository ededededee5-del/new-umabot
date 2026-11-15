"""Experimental Grand Concert model, not calibrated to a live deck.

Ported from the owner's old UmaBot (C:/Users/edede/uma_ref/own/umabot @ 68f5fb9, uma_bot/sim/grand_concert.py; the
owner's own code; its sources were docs/grand_concert_playbook.md and docs/simulator_gc.md there). Changes:
- songs, techniques and their costs are master.mdb's (the scenario plugin's GCFacts: songs.json, lessons.json, the
  Global names the live Lessons reader matches), not the archived JP LiveStore list; a song's mastery is read from
  its master.mdb line ("Speed +22" now, "Training Speed Gain +2" on every later training of that stat);
- the techniques-per-song cadence is the plugin's playbook.yaml `cadence` (the old PROGRESSION, same numbers);
- the lesson cards are the live `LessonCard`s the new lesson pick reads (umabot/policy/planner/lessons.py);
- a "Group Lesson" skill hint adds a hint level to a skill one of the deck's cards can hint (the old model only logged
  it), because this simulator has a skill list.
No image/input dependencies. All random rolls use the career seed. Preview rolls are frozen for the turn, so repeated
inspections cannot change currency outcomes.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from umabot.core.state import PERF, LessonCard, LessonKind
from umabot.sim.data import facts
from umabot.sim.mechanics import STATS

if TYPE_CHECKING:
    from umabot.sim.career import Career

PRIMARY_WEIGHTS = (65, 26, 3, 3, 3)  # archived umasim, not independently measured Global (old file)
HEAD_MULT = (10, 11, 13, 15, 17, 20)  # archived umasim integer participant multipliers (old file)
# Facility -> (primary, secondary) token type (playbook GC-TRAIN-13; old knowledge.GC_TOKEN_TYPES)
TOKEN_TYPES = {
    "speed": ("da", "vi"),
    "stamina": ("pa", "vo"),
    "power": ("vo", "co"),
    "guts": ("vi", "da"),
    "wit": ("co", "pa"),
}
STAT_TOKEN = dict(
    zip(STATS, PERF, strict=True)
)  # technique stat <-> token (findings: Dance = Speed ... Composure = Wit)
# The scenario-linked characters (master.mdb single_mode_special_chara, scenario 3; findings section 2)
LINKED = frozenset({"Silence Suzuka", "Mihono Bourbon", "Agnes Tachyon", "Smart Falcon", "Light Hello"})
GREAT_SUCCESS_SONGS = 3  # master.mdb great_success_num, all five concerts
SPECIAL_FINAL_SONGS = 18  # old model: >= 18 songs before turn 71 and >= 2 bought this period (EN deadline, unverified)
HELLO = "Light Hello"
MASTERY_STAT = re.compile(r"^(Speed|Stamina|Power|Guts|Wit|Skill Pts) \+(\d+)$")
MASTERY_TRAINING = re.compile(r"^Training (Speed|Stamina|Power|Guts|Wit|Skill Pt) Gain \+(\d+)$")
KEY = {"Speed": "speed", "Stamina": "stamina", "Power": "power", "Guts": "guts", "Wit": "wit"}


@dataclass(frozen=True)
class Lesson:
    name: str
    kind: LessonKind  # stat / hint / energy / song (master.mdb square_type)
    cost: dict[str, int]  # PERF keys, nonzero only
    effect_text: str  # what the card shows (a technique's effect line; a song's mastery)
    effect: dict[str, int] = field(default_factory=dict)  # applied at once: stats, skill_pts, energy, hint_level
    training: dict[str, int] = field(default_factory=dict)  # a song's mastery: added to every later training's gain
    bonus: dict[str, int] = field(default_factory=dict)  # a song's concert bonus: activates at the next concert
    period: int = 0  # 0 = Junior's interval (the old model's period; the plugin's song period minus 1)

    @property
    def song(self) -> bool:
        return self.kind == "song"


def _song_lessons() -> tuple[Lesson, ...]:
    out = []
    for s in facts().songs:
        effect: dict[str, int] = {}
        training: dict[str, int] = {}
        m = MASTERY_STAT.match(s.mastery)
        t = MASTERY_TRAINING.match(s.mastery)
        if m:
            effect[KEY.get(m.group(1), "skill_pts")] = int(m.group(2))
        elif t:
            training[KEY.get(t.group(1), "skill_pts")] = int(t.group(2))
        else:
            raise ValueError(f"song {s.name}: mastery {s.mastery!r} is not understood")
        bonus: dict[str, int] = (
            {} if s.bonus == "chain" else {s.bonus: s.bonus_value}
        )  # chain-event bonus: logged, not simulated
        out.append(Lesson(s.name, "song", dict(s.cost), s.mastery, effect, training, bonus, (s.period or 1) - 1))
    return tuple(out)


def _technique_name(kind: str, cost: dict[str, int], sp: bool) -> str:
    """The master.mdb name of the technique with this kind and cost (SP techniques are the 'Watch ...' family)."""
    same = [x for x in facts().lessons if x.kind == kind and x.cost == cost]
    if kind == "stat":
        same = [x for x in same if ("Watch" in x.name) == sp] or same
    return same[0].name if same else f"{kind} {cost}"


class GrandConcert:
    def __init__(self, car: Career) -> None:
        self.car = car
        self.songs = _song_lessons()
        self.wallet = dict.fromkeys(PERF, 0)
        self.earned = dict.fromkeys(PERF, 0)
        self.spent = dict.fromkeys(PERF, 0)
        self.overflow = dict.fromkeys(PERF, 0)
        self.cap = facts().token_caps[0]
        self.period = 0
        self.training = dict.fromkeys((*STATS, "skill_pts"), 0)
        self.active = dict.fromkeys(("specialty", "friendship"), 0)
        self.pending = dict(self.active)
        self.learned: list[str] = []
        self.free: list[str] = []
        self.techniques = 0
        self.interval_songs = 0
        self.interval_free = 0
        self.interval_techniques = 0
        self.unlock_techniques = 0
        self.song_index = 0
        self.offers: list[Lesson] = []
        self.concerts: list[dict[str, object]] = []
        self.purchases: list[dict[str, object]] = []
        self.preview_tokens: dict[str, tuple[str, str | None]] = {}
        self.guests = 0
        self.special_final = False
        self.opened: set[int] = set()

    def grant(self, amounts: dict[str, int]) -> None:
        for t, n in amounts.items():
            if t not in self.wallet or n < 0:
                raise ValueError("invalid currency grant")
            self.earned[t] += n
            added = min(n, self.cap - self.wallet[t])
            self.wallet[t] += added
            self.overflow[t] += n - added

    def affordable(self, lesson: Lesson) -> bool:
        return all(self.wallet.get(t, 0) >= n >= 0 for t, n in lesson.cost.items())

    def open_turn(self) -> None:
        c = self.car
        if c.turn in self.opened:
            return
        self.opened.add(c.turn)
        if c.turn == facts().lessons_from():
            self.free.append("Make Debut!")
            self.interval_free += 1
            self.grant(dict.fromkeys(PERF, 10))
            self.pending["specialty"] += 5
        if c.turn == 71:
            # Conservative EN deadline; JP memo instead checks before turn 72.
            self.special_final = len(self.learned) + len(self.free) >= SPECIAL_FINAL_SONGS and self.interval_songs >= 2
            self.free.append("Girls' Legend U")
            self.interval_free += 1
            c.apply_effects({"all": 10})
            self.pending["friendship"] += 10
        # Guest counts/timing are an explicit assumption. Guests contribute headcount only; no invented guest
        # stat/support-card effects.
        self.guests = 0 if c.turn < facts().lessons_from() else min(c.cfg.gc_guest_limit, 2 + self.period * 2)

    def place_guests(self) -> None:
        c = self.car
        for i in range(self.guests):
            at = c.rng.choice((*STATS, None))
            if at:
                c.board[at].append(f"gc_guest_{i}")

    def roll_preview(self) -> None:
        c = self.car
        self.preview_tokens = {}
        for stat in STATS:
            primary, secondary = TOKEN_TYPES[stat]
            order = [primary, secondary] + [t for t in PERF if t not in (primary, secondary)]
            first = c.rng.choices(order, weights=PRIMARY_WEIGHTS)[0]
            cards = [i for i in c.board[stat] if isinstance(i, int)]
            rain = any(c.deck[i].stat == stat and c.bond[i] >= 80 for i in cards)
            second = None
            if rain:
                available = [t for t in PERF if t != first]
                minimum = min(self.wallet[t] for t in available)
                least = [t for t in available if self.wallet[t] == minimum]
                second = c.rng.choice(least) if c.rng.random() < 0.85 else c.rng.choice(available)
            self.preview_tokens[stat] = (first, second)

    def performance(self, stat: str, level: int) -> dict[str, int]:
        c = self.car
        people = c.board.get(stat, [])
        heads = sum(isinstance(i, int) or str(i).startswith("gc_guest_") for i in people)
        link_count = sum(isinstance(i, int) and c.deck[i].char_name in LINKED for i in people)
        n = ((5 if stat == "wit" else 9) + level) * HEAD_MULT[min(5, heads)] // 10 + 2 * link_count
        types = self.preview_tokens.get(stat) or (TOKEN_TYPES[stat][0], None)
        return {t: n for t in types if t is not None}

    def adjust(self, raw: dict[str, int], rainbow: bool) -> dict[str, int]:
        out = {}
        for k, v in raw.items():
            total = v + self.training.get(k, 0)
            if rainbow:
                total += (total * self.active["friendship"] + 50) // 100
            out[k] = total
        return out

    def trained(self, performance: dict[str, int], hello: bool) -> None:
        c = self.car
        self.grant(performance)
        if hello and c.rng.random() < c.cfg.gc_hello_rate:
            minimum = min(self.wallet.values())
            self.grant({c.rng.choice([t for t in PERF if self.wallet[t] == minimum]): 20})

    def _needs_song(self) -> bool:
        curve = facts().cadence[min(5, self.period + 1)]
        need = curve[min(len(curve) - 1, self.song_index)]
        return self.unlock_techniques >= need and self.period < 5

    def _technique(self, slot: int) -> Lesson:
        c = self.car
        tier = min(2, max(0, (c.turn - 1) // 24))
        stat = c.rng.choice(STATS)
        tok = STAT_TOKEN[stat]
        # Three slot category weights from LiveStore (old file). Hint identity and dual-stat shop probabilities
        # remain approximations.
        weights = (
            ((80, 6, 12, 2), (23, 2, 73, 2), (55, 7, 27, 11))
            if tier == 0
            else ((76, 9, 10, 5), (28, 3, 63, 6), (65, 3, 20, 12))
        )
        cat = c.rng.choices(("stat", "sp", "hint", "energy"), weights=weights[slot])[0]
        n, cost = (5, 10) if tier == 0 else (8, 16) if tier == 1 else (12, 24)
        if cat == "energy":
            n = c.rng.choices((20, 30, 40), weights=(60, 40, 0) if tier == 0 else (55, 40, 5))[0]
            price = {tok: {20: 25, 30: 30, 40: 35}[n]}
            return Lesson(_technique_name("energy", price, False), "energy", price, f"Energy +{n}", {"energy": n})
        if cat == "hint":
            price = {tok: 15}
            return Lesson(_technique_name("hint", price, False), "hint", price, "Skill Hint Lv +1", {"hint_level": 1})
        price = {tok: cost}
        if cat == "stat":
            name = _technique_name("stat", price, False)
            return Lesson(name, "stat", price, f"{stat.title()} +{n}", {stat: n})
        return Lesson(_technique_name("stat", price, True), "stat", price, f"Skill Pt +{n}", {"skill_pts": n})

    def refresh(self) -> None:
        if self._needs_song():
            songs = [s for s in self.songs if s.period <= self.period and s.name not in self.learned]
            if songs:
                self.offers = self.car.rng.sample(songs, min(3, len(songs)))
                return
        self.offers = [self._technique(i) for i in range(3)]

    def cards(self) -> tuple[LessonCard, ...]:
        """The Lessons screen as the live reader returns it."""
        if not self.offers:
            self.refresh()
        return tuple(
            LessonCard(
                index=i + 1,
                name=s.name,
                kind=s.kind,
                effect=s.effect_text,
                cost={t: s.cost.get(t, 0) for t in PERF},
                learnable=self.affordable(s),
            )
            for i, s in enumerate(self.offers)
        )

    def buy(self, index: int) -> None:
        """Learn offer `index` (0-based)."""
        lesson = self.offers[index]
        if not self.affordable(lesson):
            raise ValueError("lesson not affordable")
        for t, n in lesson.cost.items():
            self.wallet[t] -= n
            self.spent[t] += n
        effect = dict(lesson.effect)
        if effect.pop("hint_level", 0):
            self.car.hint_random_skill()
        self.car.apply_effects(effect)
        if lesson.song:
            self.learned.append(lesson.name)
            self.interval_songs += 1
            self.song_index += 1
            self.unlock_techniques = 0
            for k, v in lesson.training.items():
                self.training[k] += v
            for k, v in lesson.bonus.items():
                self.pending[k] += v
        else:
            self.techniques += 1
            self.interval_techniques += 1
            self.unlock_techniques += 1
        self.purchases.append({"turn": self.car.turn, "name": lesson.name, "song": lesson.song})
        self.car.log.append((self.car.turn, f"GC learn {lesson.name}: {lesson.cost}"))
        self.refresh()

    def concert(self) -> None:
        """Concert payouts (playbook source claims, old file): Great Success +10 all stats (final +12, special +15),
        otherwise +3 (+5 final); 25 SP per song bought this period and 5 per technique; fans; then +50 token caps and
        +10 of each token; the period's concert bonuses activate."""
        c = self.car
        if c.turn not in facts().concert_turns():
            raise ValueError("not a concert turn")
        n = self.interval_songs
        great = n + self.interval_free >= GREAT_SUCCESS_SONGS
        final = c.turn == facts().concert_turns()[-1]
        reward = (15 if self.special_final else 12 if great else 5) if final else 10 if great else 3
        sp = 25 * n + 5 * self.interval_techniques
        c.apply_effects({"all": reward, "skill_pts": sp})
        if final:
            c.fans += 9000 if self.special_final else 2000 if great else 200
        else:
            c.fans += int((1000, 2000, 5500, 6500)[self.period] * (1 if great else 0.1))
        for k, v in self.pending.items():
            self.active[k] += v
            self.pending[k] = 0
        self.concerts.append({"turn": c.turn, "songs": n, "free_songs": self.interval_free, "great": great})
        self.period += 1
        self.interval_songs = self.interval_free = self.interval_techniques = self.unlock_techniques = 0
        self.song_index = 0
        if not final:
            self.cap = facts().token_caps[min(self.period, len(facts().token_caps) - 1)]
            self.grant(dict.fromkeys(PERF, 10))

    def result(self) -> dict[str, object]:
        return {
            "wallet": dict(self.wallet),
            "earned": dict(self.earned),
            "spent": dict(self.spent),
            "overflow": dict(self.overflow),
            "songs": list(self.learned),
            "free_songs": list(self.free),
            "techniques": self.techniques,
            "concerts": list(self.concerts),
            "great_concerts": sum(bool(x["great"]) for x in self.concerts),
            "special_final": self.special_final,
        }
