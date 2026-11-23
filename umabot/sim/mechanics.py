"""Career mechanics: pure formulas and constants. Every number cites its source; see docs/simulator.md.

Ported from the owner's old UmaBot (C:/Users/edede/uma_ref/own/umabot @ 68f5fb9, uma_bot/sim/mechanics.py, and the
numbers it took from uma_bot/game/knowledge.py; the owner's own code). The old file's sources, unchanged (all MIT,
read 2026-11-03, nothing run):
  UmaAi    hzyhhzy/UmaAi @e855d52 UmaSimulator/Game/Game.cpp + GameDatabase/GameConstants.cpp (base formulas there
           come from mee1080/umasim); xulai1001/UmaSimulator is a fork of the same code.
  derby    NateScarlet/auto-derby @b6b673f auto_derby/single_mode/race/running_style_score.py, race.py
  umasim   numbers the old knowledge.py quotes from mee1080/umasim (rest / outing odds, failure outcomes, race rewards)
Changes from the old file: the rating is the new repo's game formula (umabot/policy/value/rating.py: the stat table by
*shown* stat, docs/reference/game-knowledge/03), not UmaAi's raw-indexed table plus 2 x skill points; the career
Stamina need is the live policy's own table (umabot/policy/value/goal_ready.py, the same numbers as the old one).
ASSUMPTION marks a number with no source: a guess kept in one place so it can be changed.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence

from umabot.core.mathtools import interpolate
from umabot.policy.trainees.plan import Aptitude
from umabot.policy.value.goal_ready import career_stamina_need

STATS = ("speed", "stamina", "power", "guts", "wit")
MOOD_MIN, MOOD_MAX = 1, 5  # awful .. great (umabot.core.state.Mood)
MOOD_NAMES = {1: "awful", 2: "bad", 3: "normal", 4: "good", 5: "great"}

# ------------------------------------------------------------------ stats above 1200
SOFT_CAP = 1200  # UmaAi addStatus: past 1200 the game halves gains; UmaAi stores those points doubled ("raw")


def to_display(raw: int) -> int:
    return raw if raw <= SOFT_CAP else SOFT_CAP + (raw - SOFT_CAP) // 2


def to_raw(display: int) -> int:
    return display if display <= SOFT_CAP else SOFT_CAP + 2 * (display - SOFT_CAP)


def add_stat(raw: int, gain: int, cap_display: int) -> int:
    """UmaAi addStatus: clamp to [1, cap]; above 1200 raw values stay even (1 display point = 2 raw)."""
    t = max(1, min(raw + gain, to_raw(cap_display)))
    return (t // 2) * 2 if t > SOFT_CAP else t


def display_delta(raw: int, gain: int, cap_display: int) -> int:
    """What a raw gain adds to the shown stat. Gains go into raw in full, so past 1200 they show at half
    (UmaAi convention); losses past 1200 are applied doubled to raw for the same reason."""
    return to_display(add_stat(raw, gain, cap_display)) - to_display(raw)


def loss(raw: int, display_loss: int) -> int:
    """UmaAi failure penalties: a loss is doubled in raw above 1200 (the game doesn't halve losses)."""
    return display_loss * (2 if raw > SOFT_CAP else 1)


# ------------------------------------------------------------------ training
TRAININGS_PER_LEVEL = 4  # UmaAi getTrainingLevel (trainLevelCount / 4)
MAX_LEVEL = 5
SUMMER_TURNS = frozenset(range(37, 41)) | frozenset(range(61, 65))  # UmaAi isXiahesu -> level 5
HEAD_BONUS = 0.05  # UmaAi calculateTrainingValueSingle: (1 + 0.05 * headNum)
MOOD_STEP = 0.10  # UmaAi: (1 + 0.1 * (motivation - 3) * (1 + mood effect %))
MAX_PER_FACILITY = 5  # UmaAi personDistribution[5][5]
ABSENT_WEIGHT = 50  # UmaAi Person::setCard: probs {100,100,100,100,100,50} + specialty priority on own type
NONCARD_ABSENT_WEIGHT = 200  # UmaAi distribution_noncard {100 x5, 200}: director / reporter
REPORTER_FROM_TURN = 13  # UmaAi randomDistributeCards: reporter comes from turn 13, not during summer camp
BOND_RAINBOW = 80  # UmaAi isCardShining: bond >= 80 and facility == card type
BOND_TRAIN = 7  # UmaAi applyTraining: +7 bond per support card trained with (+5 more when its hint fires)
BOND_TRAIN_FRIEND = 4  # UmaAi: friend card +4
BOND_HINT = 5
HINT_BASE_PROB = 0.06  # UmaAi: hintProb = 0.06 * (1 + hint frequency %)
NONCARD_BOND = 7  # UmaAi: director / reporter bond +7 per training together
MAX_HINT_LEVEL = 5


def facility_level(count: int, turn: int) -> int:
    if turn in SUMMER_TURNS:
        return MAX_LEVEL
    return min(MAX_LEVEL, 1 + count // TRAININGS_PER_LEVEL)


def failure_rate(failure_const: int, energy: int, fail_mult: float = 1.0) -> int:
    """umasim calcTrainingFailureRate (old knowledge.failure_rate): (E-100)(10E-F)/400 x card multipliers, rounded up,
    0..99. F is master.mdb single_mode_training.failure_rate (the training table's failure_const)."""
    if energy >= 100:
        return 0
    base = (energy - 100) * (energy * 10 - failure_const) / 400.0
    return max(0, min(99, math.ceil(base * fail_mult - 1e-9)))


def failure_outcome(stat: str, fail: int) -> dict[str, int]:
    """What a failed training costs (umasim, old knowledge.failure_outcome): energy, mood, the trained stat, and
    `random_n` random stats by `random_v`. Wit only loses the turn and keeps its +5 energy."""
    if stat == "wit":
        return {"energy": 5}
    if fail >= 30:
        return {"energy": 10, "mood": -2, "stat": -10, "random_n": 2, "random_v": -10}
    return {"mood": -1, "stat": -5}


# ------------------------------------------------------------------ rest / recreation / races
REST_TABLE = ((25, 70, 0), (62, 50, 0), (10, 30, 0), (3, 30, -1))  # umasim predictNormalSleep: % / energy / mood
RECREATION = ((10, 0, 2), (4, 10, 1), (2, 20, 1), (1, 30, 1), (8, 10, 1))  # umasim: weight / energy / mood
SUMMER_REST = {"energy": 40, "mood": 1}  # master.mdb command 304 (findings: +40 energy, mood +1, cures conditions)
INFIRMARY_ENERGY = 20  # Erzzy: +20 energy
RACE_ENERGY = -15  # UmaAi TRA_race: energy -15 (optional races only; goal races cost none)
RACE_MOOD_UP = 0.10  # UmaAi: 10% chance of mood +1 after a race
# umasim defaultBaseRaceStatus (old knowledge.race_reward): (random stats, value each, skill points), before race bonus
RACE_REWARD_GOAL = {
    "Debut": (3, 3, 30),
    "Pre-OP": (3, 3, 30),
    "OP": (3, 3, 30),
    "Maiden": (3, 3, 30),
    "G3": (4, 3, 35),
    "G2": (4, 3, 35),
    "G1": (5, 3, 45),
}
RACE_REWARD_OPTIONAL = {
    "Debut": (1, 5, 30),
    "Maiden": (1, 5, 30),
    "Pre-OP": (1, 5, 30),
    "OP": (1, 5, 30),
    "G3": (1, 8, 35),
    "G2": (1, 8, 35),
    "G1": (1, 10, 45),
}
FINALE_REWARD = {74: (5, 10, 40), 76: (5, 10, 60), 78: (5, 10, 80)}
FINALE_TURNS = (74, 76, 78)
PLACE_REWARD = (1.0, 0.75, 0.75, 0.5, 0.5)  # ASSUMPTION: UmaAi ignores placing; 6th+ gets PLACE_REWARD_LOW
PLACE_REWARD_LOW = 0.3
# Optional races in a row (old knowledge.STREAK_PENALTY, Erzzy; resets each year; goal races exempt):
# Nth race in a row -> chance of mood -1, of Skin Outbreak, of -10 to 3 random stats
STREAK_PENALTY = {1: (0.0, 0.0, 0.0), 2: (0.0, 0.0, 0.0), 3: (0.6, 0.135, 0.0), 4: (1.0, 0.33, 0.4)}
ENTRY_COUNT = {"G1": 18, "G2": 16, "G3": 16, "OP": 14, "Pre-OP": 12, "Debut": 10, "Maiden": 12}  # ASSUMPTION
FINALE_DISTANCE = {"Sprint": 1200, "Mile": 1600, "Medium": 2000, "Long": 2500}  # ASSUMPTION (old FINALE_DISTANCE)
TURNS_PER_YEAR = 24


def race_reward(grade: str, goal: bool, turn: int, race_bonus: float) -> tuple[int, int, int]:
    if goal and turn in FINALE_REWARD:
        n, v, sp = FINALE_REWARD[turn]
    else:
        n, v, sp = (RACE_REWARD_GOAL if goal else RACE_REWARD_OPTIONAL).get(grade, (1, 5, 30))
    return n, int(v * (100 + race_bonus) / 100), int(sp * (100 + race_bonus) / 100)


def streak_penalty(nth: int) -> tuple[float, float, float]:
    return STREAK_PENALTY[min(4, max(1, nth))]


def race_streak(turn: int, race_turns: Sequence[int]) -> int:
    """Races in a row just before this turn (old knowledge.race_streak). The counter resets at each year's end."""
    raced, n = set(race_turns), 0
    while (turn - n - 1) in raced and (turn - n - 2) // TURNS_PER_YEAR == (turn - 1) // TURNS_PER_YEAR:
        n += 1
    return n


# ------------------------------------------------------------------ random events (UmaAi checkRandomEvents)
EVENT_PROB = 0.35  # support card event each turn (GameConstants::EventProb)
EVENT_STRENGTH = 20  # generic support event: one random stat +20 and skill pts +20 (EventStrengthDefault)
RANDOM_EVENTS: tuple[tuple[float, dict[str, int], int], ...] = (  # (prob, effects, from_turn)
    (0.10, {"all": 3}, 0),
    (0.10, {"energy": 5}, 0),
    (0.02, {"energy": 30}, 0),
    (0.02, {"mood": 1}, 0),
    (0.04, {"mood": -1}, 12),
)
CONDITION_PROB = 0.01  # ASSUMPTION: chance per turn of a bad condition (cured only at the infirmary)
CONDITION_NAME = "skin_outbreak"
CONDITION_MOOD_DROP = 0.25  # ASSUMPTION: chance per turn that a bad condition costs 1 mood
# % / energy / mood / all stats. uma.guide: tissue 10, carrot 45, bushel 30, steak 10, hot spring 5 (old
# knowledge.RAFFLE; the hot spring's effect isn't published: assumed equal to the steak's)
RAFFLE = ((10, 0, -1, 0), (45, 20, 0, 0), (30, 20, 1, 5), (10, 30, 1, 10), (5, 30, 1, 10))
RAFFLE_TURN = 50
INHERIT_TURNS = (31, 55)  # Classic + Senior early April (game calendar; inheritance events)
# Pink (aptitude) sparks at each inheritance (the start and INHERIT_TURNS): base chance by stars, times
# (1 + affinity / 100); a parent's spark at PARENT_FACTOR of it
# (docs/reference/game-knowledge/06_inheritance_and_skills.md). A proc raises the aptitude one grade (ASSUMPTION:
# steps per star unsettled; tools/inherit_calibrate.py checks the rate), up to A at the start ("not to S") and up to S
# at an Inspiration (the doc; two live A -> S Turf ups at turns 31 and 55, 2026-11-22)
PINK_CHANCE = {1: 0.01, 2: 0.03, 3: 0.05}
PARENT_FACTOR = 0.5
APT_ORDER: tuple[Aptitude, ...] = ("G", "F", "E", "D", "C", "B", "A", "S")

# ------------------------------------------------------------------ skills (hints are discounts: old knowledge.py)
HINT_DISCOUNT = {0: 0.0, 1: 0.10, 2: 0.20, 3: 0.30, 4: 0.35, 5: 0.40}  # doc 03 s3


def skill_cost(base: int, hint_level: int) -> int:
    """Old knowledge.skill_cost (no Fast Learner)."""
    return int(base * (1 - HINT_DISCOUNT.get(min(MAX_HINT_LEVEL, hint_level), 0.0)))


# ------------------------------------------------------------------ race outcome (auto-derby running_style_score)
GROUND_RATE = {"S": 1.05, "A": 1.0, "B": 0.9, "C": 0.8, "D": 0.7, "E": 0.5, "F": 0.3, "G": 0.1}
DIST_RATE = {
    "S": (1.05, 1.0),
    "A": (1.0, 1.0),
    "B": (0.9, 1.0),
    "C": (0.8, 1.0),
    "D": (0.6, 1.0),
    "E": (0.4, 0.6),
    "F": (0.2, 0.5),
    "G": (0.1, 0.4),
}
STYLE_RATE = {"S": 1.1, "A": 1.0, "B": 0.85, "C": 0.75, "D": 0.6, "E": 0.4, "F": 0.2, "G": 0.1}
# auto-derby factors (block, hp, wisdom): LEAD=front, HEAD=pace, MIDDLE=late, LAST=end
STYLE_FACTORS = {
    "front": (0.5, 0.95, 1.1),
    "pace": (0.8, 0.89, 1.0),
    "late": (1.0, 1.0, 0.95),
    "end": (1.1, 0.995, 0.9),
}
MOOD_RACE_RATE = {1: 0.95, 2: 0.98, 3: 1.0, 4: 1.05, 5: 1.1}  # auto-derby Mood, by mood 1 (awful) .. 5 (great)
GRADE_KEY = {"G1": "G1", "G2": "G2", "G3": "G3", "OP": "OP", "Pre-OP": "OP", "Debut": "Debut", "Maiden": "Debut"}
SPD_GRADE = {"G1": 1, "G2": 0.9, "G3": 0.8, "OP": 0.7, "Debut": 0.6}
HP_GRADE = {"G1": 1, "G2": 0.9, "G3": 0.85, "OP": 0.8, "Debut": 0.7}
POW_GRADE = {"G1": 1, "G2": 0.95, "G3": 0.9, "OP": 0.8, "Debut": 0.6}
RACE_NOISE_SIGMA = 0.08  # ASSUMPTION: log-normal spread of race-day performance around the score
# auto-derby's score scale means "10000 = 1st place 90% of the time": performance = score * exp(N(0, s)) * k with
# P(exp(N) * k >= 1) = 0.9  ->  k = exp(1.2816 * s)
RACE_P90_SHIFT = math.exp(1.2816 * RACE_NOISE_SIGMA)
# ASSUMPTION (old calibration, URA, docs/simulator.md): auto-derby's expected-stat curves are far stricter than career
# rivals (at 1.0 the old default rules failed Special Week's Classic Derby top-5 in 71% of careers, 3 retries included).
# 1.8: ~80% of careers complete and the median rating sat at uma.moe's real median for her URA careers.
# M6 calibration (2026-11-15, Grand Concert, the owner's live deck): 1.8 lost a goal race in 19 % of simulated careers,
# the live careers lost none (3 of 3, 14 races each); 2.2 -> 96 % complete, 2.6 -> 100 %: 2.4.
RACE_SCORE_SCALE = 2.4


def race_score(
    stats: dict[str, int],
    mood: int,
    grade: str,
    distance: int,
    turn: int,
    ground_apt: str,
    dist_apt: str,
    style: str,
    style_apt: str,
) -> float:
    """auto-derby running_style_score.compute for one running style (display stats). Course target statuses
    (+10% speed per 300 of a course's key stat) are not in our race data, so that coefficient is 1.
    auto-derby converts wisdom to speed/stamina by interpolating on *guts* (a bug); we use wit there."""
    r = MOOD_RACE_RATE.get(mood, 1.0)
    spd, sta, pow_, _gut, wis = (stats[s] * r + 400 for s in STATS)  # + single_mode_bonus
    d_spd, d_pow = DIST_RATE.get(dist_apt, (0.1, 0.4))
    block_f, hp_f, wis_f = STYLE_FACTORS.get(style, STYLE_FACTORS["pace"])
    spd *= d_spd
    pow_ *= d_pow
    wis *= STYLE_RATE.get(style_apt, 0.1)
    pow_ *= GROUND_RATE.get(ground_apt, 0.1)
    sta *= hp_f
    wis *= wis_f
    raw_gut, raw_wis = stats["guts"], stats["wit"]
    sta += interpolate(raw_gut, ((0, 0), (1200, 100), (1600, 150)))
    spd += interpolate(raw_wis, ((0, 0), (900, 200), (1600, 350)))
    sta += interpolate(raw_wis, ((0, 0), (900, 100), (1600, 200)))
    g = GRADE_KEY.get(grade, "OP")
    hp = distance + hp_f * 0.8 * sta
    exp_spd = (
        interpolate(turn, ((0, 700), (24, 700), (48, 900), (72, 1100)))
        * SPD_GRADE[g]
        * interpolate(distance, ((0, 1.1), (1200, 1.05), (1600, 1.0), (3200, 0.9)))
    )
    exp_hp = distance * interpolate(turn, ((0, 1.0), (24, 1.4), (48, 1.6), (72, 1.8), (75, 2.0))) * HP_GRADE[g]
    exp_pow = (
        interpolate(turn, ((0, 550), (24, 700), (48, 850), (72, 1000)))
        * interpolate(distance, ((0, 0.8), (1600, 1), (3200, 1.2), (4800, 1.4)))
        * POW_GRADE[g]
    )
    exp_wis = interpolate(turn, ((0, 500), (24, 650), (48, 700), (72, 750)))
    block = (
        interpolate(
            pow_ / exp_pow * 10000, ((0, 10.0), (6000, 1.0), (7000, 0.6), (8000, 0.4), (10000, 0.1), (12000, 0.01))
        )
        * interpolate(spd / exp_spd * 10000, ((6000, 10.0), (8000, 2.0), (10000, 1.0), (12000, 0.8)))
        * interpolate(distance, ((0, 2.0), (1200, 2.0), (2000, 1.0), (3200, 0.6)))
        * block_f
    )
    block_pen = interpolate(min(1.0, block) * 10000, ((0, 0), (1000, 0.2), (2000, 0.5), (3000, 0.7)))
    hp_pen = min(1.0, interpolate(hp / exp_hp * 10000, ((0, 1.0), (5000, 0.6), (8000, 0.4), (9000, 0.2), (10000, 0))))
    wis_pen = interpolate(wis / exp_wis * 10000, ((0, 0.3), (7000, 0.2), (9000, 0.1), (10000, 0.0)))
    return spd / exp_spd * 10000 * (1 - block_pen) * (1 - hp_pen) * (1 - wis_pen)


def order_from_score(score: float, entries: int) -> int:
    """auto-derby Race._raw_estimate_order: score -> finishing place."""
    o = math.ceil(interpolate(score, ((0, 100), (5000, entries * 0.5), (6500, 5), (7000, 3), (9000, 2), (10000, 1))))
    return max(1, min(entries, o))


# Running out of HP. auto-derby's score lets +400 hidden stamina and the score scale carry a short horse: the old
# simulator put Maruzensky (Stamina 134) top 5 in the 2400 m Derby 100% of the time; live 11-07 she placed 8th four
# times out of four. Career fields are far weaker than the stamina chart's end-game ones (the same career passed the
# 1600 m and 1800 m goals with ~130 Stamina), so the need is fitted to that career (goal_ready.CAREER_STAMINA_NEED).
# Each share of the need missing costs STAMINA_SHORT_K of that share of the performance (floor 0.25).
# ASSUMPTION (one live career): Sta 134 -> out of the top 5 in the Classic Derby, top 3 in the 1800 m Spring Stakes.
STAMINA_SHORT_K = 0.8


def stamina_factor(stamina: int, distance: int, turn: int) -> float:
    need = career_stamina_need(distance, turn)
    if need <= 0 or stamina >= need:
        return 1.0
    return max(0.25, 1.0 - STAMINA_SHORT_K * (need - stamina) / need)


def race_place(score: float, entries: int, rng: random.Random, scale: float = RACE_SCORE_SCALE) -> int:
    perf = score * scale * math.exp(rng.gauss(0.0, RACE_NOISE_SIGMA)) * RACE_P90_SHIFT
    return order_from_score(perf, entries)
