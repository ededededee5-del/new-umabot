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

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from itertools import combinations

from umabot.data.skills import Catalogue, SkillInfo, apt_mult, matches_aptitudes
from umabot.policy.trainees.plan import TraineePlan

BUY_PRIOR = 50.0  # rating points added to a skill on the trainee plan's skills_buy list
SKILL_RULE = "GC-SKILL-01"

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


def skill_value(info: SkillInfo, plan: TraineePlan, owned: Collection[str], cat: Catalogue) -> float | None:
    """The rating this purchase adds (plus the plan prior), or None when it is never bought."""
    if info.name in plan.skills_skip:
        return None
    if info.negative:
        return float(-info.grade)  # removing a × skill gives back its penalty (~3 rating per SP, 03 §1)
    listed = info.name in plan.skills_buy
    if not listed and not matches_aptitudes(info, plan.aptitudes):
        return None
    m = apt_mult(info, plan.aptitudes)
    have = [s.grade for s in cat.lower(info) if s.name in owned]
    value = (info.grade - max(have, default=0)) * m + (BUY_PRIOR if listed else 0.0)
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
    offers: Sequence[Offer], owned: Collection[str], budget: int, plan: TraineePlan, cat: Catalogue
) -> dict[str, float]:
    """{name: value} of the best set of offered skills for `budget` points. Deterministic for the same inputs."""
    have = owned_versions(owned, cat)
    groups: dict[int, list[Item]] = {}
    for i, offer in enumerate(offers):
        info = cat.buyable(offer.name)
        if info is None or offer.name in have or offer.cost <= 0:
            continue
        v = skill_value(info, plan, have, cat)
        if v is not None:
            groups.setdefault(info.group, []).append((v, i, offer))
    chosen = knapsack(list(groups.values()), budget)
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
