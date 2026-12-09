"""CM-mode careers (CM23 C4; master prompt "CM-mode careers: run the career engine with CM utility weights"): a
career played for one Champions Meeting slot instead of for rating.

The same career engine, with three changes, all from the CM plan (`config/cm/cm<N>.yaml`):
- **Stat targets:** the slot's targets replace the trainee plan's (stats the slot doesn't name keep theirs), and the
  training value stays on targets for the whole career (`CM_SCORER`: the rating blend never starts).
- **Skills:** the shop buys from the slot's list, valued by race value on the CM course: `CM_LENGTH` per length of
  simulated gain plus a floor by the plan's priority (position and debuff skills read 0 L in gain.ts but are what the
  guides buy first). Skills off the list only take the points the list leaves (`pick.CM_OFF_LIST`).
- **Everything else** (goal races, events, lessons, safety) is the normal career: a CM-mode career must still finish.

The owner picks the trainee (2026-12-09: Kitasan Black first, Super Creek second); `cm_trainee_plan` refuses a trainee
the slot doesn't name.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Any

from umabot.meta.cm.plan import STATS, CMPlan, PlanError, load_plan
from umabot.policy.trainees.plan import TraineePlan

CM_LENGTH = 100.0  # shop value per length of simulated gain on the CM course
# shop value floor by plan priority (1 = the guides' must-haves): 1 L of gain is worth about one priority step
CM_PRIORITY = {1: 300.0, 2: 150.0, 3: 50.0}
# scenario config overrides for a CM-mode career: target value all career long (old_bot.rank_share stays 0 while the
# turn is at most rank_from_turn: 78 is the last turn), and Stamina weighted 2.0 (0.93 in rating careers): without it
# the CM target (750, below the Long plan's 1000) left 48 % of simulated careers under the ace's 570 HP floor
# (docs/notes/sim-2026-12-09-cm-mode-careers.md, the one retune round)
CM_SCORER: dict[str, Any] = {
    "scorer": {"old_bot": {"rank_from_turn": 78, "rank_full_turn": 78, "stat_weight": {"stamina": 2.0}}}
}


class CMModeError(ValueError):
    """The CM-mode career can't be set up: the slot or the trainee doesn't fit the plan."""


def slot_index(plan: CMPlan, card: str, slot: int | None = None) -> int:
    """The plan slot (0-based) the trainee plays: `slot` when given (checked), else the first slot that names her."""
    if slot is not None:
        if not 0 <= slot < len(plan.slots):
            raise CMModeError(f"CM{plan.cm} has slots 1-{len(plan.slots)}, not {slot + 1}")
        if card not in plan.slots[slot].trainees:
            raise CMModeError(f"{card} is not a candidate for CM{plan.cm} slot {slot + 1} ({plan.slots[slot].role})")
        return slot
    for i, s in enumerate(plan.slots):
        if card in s.trainees:
            return i
    raise CMModeError(f"{card} is in no slot of CM{plan.cm} ({plan.name})")


def cm_skill_values(plan: CMPlan, slot: int) -> tuple[tuple[str, float], ...]:
    """(name, shop value) of the slot's skills, best first."""
    vals = [(k.name, CM_LENGTH * max(k.gain, 0.0) + CM_PRIORITY[k.priority]) for k in plan.slots[slot].skills]
    return tuple(sorted(vals, key=lambda nv: -nv[1]))


def cm_trainee_plan(base: TraineePlan, plan: CMPlan, slot: int | None = None) -> TraineePlan:
    """The trainee plan for a CM-mode career of `base.card` in the plan's slot (see the module docstring)."""
    i = slot_index(plan, base.card, slot)
    s = plan.slots[i]
    targets = {**base.targets, **{k: v for k, v in s.targets.items() if k in STATS}}
    values = cm_skill_values(plan, i)
    listed = {n for n, _ in values}
    return replace(
        base,
        targets=targets,
        skills_buy=tuple(n for n, _ in values),
        skills_skip=tuple(n for n in base.skills_skip if n not in listed),
        cm_skills=values,
    )


def cm_career(base: TraineePlan, plan_path: Path, slot: int | None = None) -> TraineePlan:
    """`cm_trainee_plan` from a plan file and a 1-based slot (the config's `career.cm_plan` / `career.cm_slot`).
    Raises CMModeError (a bad plan file included) so the command refuses before anything opens."""
    try:
        plan = load_plan(plan_path)
    except (PlanError, OSError) as e:
        raise CMModeError(f"CM plan {plan_path}: {e}") from e
    return cm_trainee_plan(base, plan, None if slot is None else slot - 1)
