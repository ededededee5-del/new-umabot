"""Which skills to buy: a multiple-choice knapsack on rating points (M4.3, GC-SKILL-01/02, design §4.5 SkillBuyer).

Adapted from the owner's old UmaBot (uma_ref/own/umabot @ 68f5fb9, uma_bot/game/decide/skills.py: `skill_plan`,
`_skill_groups`, `_knapsack`, `_obtained`, `skills_learned`; the owner's own code). The old bot's "rank" goal valued a
skill by its aptitude-adjusted rating, as here; its tier and weight terms (race and parent goals) are left out.

- A skill's value is the rating it adds (`grade_value x aptitude multiplier`), less what an owned lower version in its
  group already counts (03 §1: only the higher version's score counts). A × skill's removal is worth its penalty.
- The trainee plan's `skills_skip` is never bought; `skills_buy` gets BUY_PRIOR on top (design: "a small prior").
  Anything not listed must match her A/S aptitudes (GP "Spend everything").
- The cost is the one the list shows (hint discounts, and a gold's white when the white isn't owned, included).
- One skill per group (white or gold, ○ or ◎): the knapsack picks the best value for the points, ties to less spend.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, replace
from functools import cache
from itertools import combinations
from pathlib import Path

import yaml

from umabot.core.config import ROOT
from umabot.core.state import TurnState
from umabot.data.skills import Catalogue, SkillInfo, apt_mult, matches_aptitudes
from umabot.policy.trainees.plan import TraineePlan
from umabot.sim.skill_gain import STRATEGY, GainSim, SimUma

BUY_PRIOR = 50.0  # rating points added to a skill on the trainee plan's skills_buy list
SKILL_RULE = "GC-SKILL-01"
# M5 Task 6: rating points per バ身 of mean simulated gain (uma-skill-tools, ADR 0009) on the plan's course. A starting
# weight: a white's ~0.4-0.6 adds 25-35 to its ~240, so the rating still leads; tuned in M6.
GAIN_RATING = 60.0
SIM_COURSES = ROOT / "config" / "sim_courses.yaml"
# CM-mode careers (CM23 C4): a skill off the CM slot's list keeps this share of its rating value, so it only takes the
# points the listed skills leave (a listed skill's value is 300+ per umabot/meta/cm/mode.py)
CM_OFF_LIST = 0.05
# Seconds of simulating per shop visit. Checked before each call, so one more call (its 20 s timeout) can follow:
# 45 + 20 stays well under the watchdog's hang_s (90 s) with nothing beating in between (final review, M5).
SIM_BUDGET_S = 45.0

Item = tuple[float, int, "Offer"]  # (value, on-screen order, offer)


@dataclass(frozen=True)
class Offer:
    """A skill the list sells, at the cost it shows."""

    name: str
    cost: int


def owned_versions(owned: Collection[str], cat: Catalogue) -> set[str]:
    """Owned names plus every lower version of an owned one (a gold owns its white, a ◎ its ○: old `_obtained`)."""
    out = set(owned)
    for name in owned:
        info = cat.buyable(name)
        if info is not None:
            out |= {s.name for s in cat.lower(info)}
    return out


def skill_value(
    info: SkillInfo,
    plan: TraineePlan,
    owned: Collection[str],
    cat: Catalogue,
    gain: float | None = None,
    apt_rule: str = "strict",
) -> float | None:
    """The rating this purchase adds (plus the plan prior and GAIN_RATING per バ身 of simulated gain), or None when it
    is never bought."""
    if info.name in plan.skills_skip:
        return None
    if info.negative:
        return float(-info.grade)  # removing a × skill gives back its penalty (~3 rating per SP, 03 §1)
    if plan.cm_skills:
        cm = dict(plan.cm_skills).get(info.name)
        if cm is not None:
            return cm  # CM mode: the race value on the CM course (the plan's gains), not rating
        off = skill_value(info, replace(plan, cm_skills=()), owned, cat, None, apt_rule)
        return None if off is None else off * CM_OFF_LIST
    listed = info.name in plan.skills_buy
    if not listed and not matches_aptitudes(info, plan.aptitudes, apt_rule):
        return None
    m = apt_mult(info, plan.aptitudes)
    have = [s.grade for s in cat.lower(info) if s.name in owned]
    value = (info.grade - max(have, default=0)) * m + (BUY_PRIOR if listed else 0.0)
    if gain is not None:
        value += GAIN_RATING * max(gain, 0.0)
    return value if value > 0 else None


def knapsack(groups: Sequence[Sequence[Item]], budget: int) -> list[Item]:
    """Multiple-choice 0/1 knapsack: max total value, at most one item per group. Ties prefer less spend, then the
    earlier on-screen items. Returns the chosen items in on-screen order (old `_knapsack`)."""
    if budget <= 0:
        return []
    neg = float("-inf")
    best = [0.0] + [neg] * budget  # best[c] = max value spending exactly c
    picks: list[list[Item]] = [[] for _ in range(budget + 1)]
    for g in groups:
        nb, npk = best[:], [p[:] for p in picks]
        for c in range(budget + 1):
            if best[c] == neg:
                continue
            for it in g:
                nc = c + it[2].cost
                if nc <= budget and best[c] + it[0] > nb[nc] + 1e-9:
                    nb[nc], npk[nc] = best[c] + it[0], [*picks[c], it]
        best, picks = nb, npk
    top = max(best)
    c = min(i for i, v in enumerate(best) if v >= top - 1e-9)
    return sorted(picks[c], key=lambda it: it[1])


def plan_skills(
    offers: Sequence[Offer],
    owned: Collection[str],
    budget: int,
    plan: TraineePlan,
    cat: Catalogue,
    gains: Mapping[str, float] | None = None,
    apt_rule: str = "strict",
    finish_leftovers: bool = False,
) -> dict[str, float]:
    """{name: value} of the best set of offered skills for `budget` points. Deterministic for the same inputs.
    `apt_rule`: which aptitude conditions may be bought (data/skills.py matches_aptitudes; KbConfig.skill_filter).
    `finish_leftovers` (roadmap R1, the last visit only; KbConfig.finish_leftovers): the points that best set leaves go
    on the plan's `skills_skip` skills that still add rating (never a × skill, never a second version of a group the
    set already has). The best set itself is the same either way."""
    have = owned_versions(owned, cat)
    groups: dict[int, list[Item]] = {}
    skipped: dict[int, list[Item]] = {}
    for i, offer in enumerate(offers):
        info = cat.buyable(offer.name)
        if info is None or offer.name in have or offer.cost <= 0:
            continue
        v = skill_value(info, plan, have, cat, (gains or {}).get(offer.name), apt_rule)
        if v is not None:
            groups.setdefault(info.group, []).append((v, i, offer))
        elif finish_leftovers and offer.name in plan.skills_skip and not info.negative:
            unskipped = replace(plan, skills_skip=())
            v = skill_value(info, unskipped, have, cat, (gains or {}).get(offer.name), apt_rule)
            if v is not None:
                skipped.setdefault(info.group, []).append((v, i, offer))
    chosen = knapsack(list(groups.values()), budget)
    if finish_leftovers and skipped:
        taken = {g for g, items in groups.items() for it in items if it in chosen}
        left = budget - sum(it[2].cost for it in chosen)
        extra = knapsack([items for g, items in skipped.items() if g not in taken], left)
        chosen = sorted([*chosen, *extra], key=lambda it: it[1])
    return {o.name: v for v, _, o in chosen}


def learned_by_drop(ticked: dict[str, int], before: int, now: int) -> set[str] | None:
    """Which ticked skills a Learn really bought, from the skill points before and after: the one ticked set whose
    costs add up to the drop. None while that isn't known (no drop yet, more than everything ticked, or two sets fit).
    Old `skills_learned` (live 11-08: Inner Post Proficiency ○ and Professor of Curvature ticked, 1240 -> 970: only
    Professor was learned)."""
    drop = before - now
    if drop <= 0 or drop > sum(ticked.values()):
        return None
    names = list(ticked)
    fits = [
        set(c) for k in range(1, len(names) + 1) for c in combinations(names, k) if sum(ticked[n] for n in c) == drop
    ]
    return fits[0] if len(fits) == 1 else None


@cache
def _courses(path: Path = SIM_COURSES) -> dict[tuple[str, str], int]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    return {(surface, distance): int(cid) for surface, row in raw.items() for distance, cid in row.items()}


def sim_course(plan: TraineePlan) -> int | None:
    """The course skills are simulated on: config/sim_courses.yaml by the plan's surface and distance."""
    return _courses().get((plan.surface, plan.distance))


def skill_gains(
    offers: Sequence[Offer],
    plan: TraineePlan,
    state: TurnState | None,
    cat: Catalogue,
    sim: GainSim,
    budget_s: float = SIM_BUDGET_S,
    clock: Callable[[], float] = time.monotonic,
    points: int | None = None,
) -> tuple[dict[str, float], dict[str, str]]:
    """({name: mean バ身 gain}, {name: why there is none}) for the offers, on the plan's course with the trainee's
    current stats, for the offers `points` can buy. Stops asking once `budget_s` is spent (about 4 s a skill
    uncached). Without a turn read or a course, nothing is asked: the shop then values by rating alone."""
    course = sim_course(plan)
    if state is None or course is None:
        return {}, {}
    if plan.style not in STRATEGY:  # the simulator runs Front / Pace / Late / End only (M5 review minor: a KeyError)
        why = f"no simulator strategy for the plan's style {plan.style!r}"
        return {}, {offer.name: why for offer in offers}
    st = state.stats
    uma = SimUma(
        speed=st["speed"],
        stamina=st["stamina"],
        power=st["power"],
        guts=st["guts"],
        wit=st["wit"],
        style=plan.style,
        distance_apt=plan.aptitude(plan.distance),
        surface_apt=plan.aptitude(plan.surface),
        style_apt=plan.aptitude(plan.style),
    )
    gains: dict[str, float] = {}
    errors: dict[str, str] = {}
    start = clock()
    for offer in offers:
        info = cat.buyable(offer.name)
        if info is None or info.negative or offer.name in plan.skills_skip or not sim.known(info.id):
            continue
        if points is not None and offer.cost > points:
            continue  # the points can't buy it: not worth a simulation
        if clock() - start >= budget_s:
            errors[offer.name] = "time budget spent"
            continue
        g = sim.gain(course, uma, info.id)
        if g is None:
            errors[offer.name] = sim.last_error
        else:
            gains[offer.name] = g
    return gains, errors
