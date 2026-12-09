"""The CM team picker: score each veteran for each plan slot in lengths, pick the best team, report the gaps.

score = skills (best gain per group owned; the trainee's own unique counts without buying)
      + surface (the plan's `surface_lengths` for her base surface aptitude, slots with `surface_counts`)
      - shortfall (`shortfall_lengths_per_100` per 100 stat points under the slot's targets)
A stat under a slot's floor is a warning only (gain.ts has no HP model). The team maximises the number of filled
slots, then the total; a character is fielded once. Aptitudes are the career's own, as the packets recorded them at
its last turn (pink sparks included; CM23 C3); a career from before that recording falls back to the roster's base
grades, and the report says so.
"""

from __future__ import annotations

import itertools
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from umabot.legacy.store import Legacy
from umabot.meta.cm.plan import STATS, CMPlan, Slot
from umabot.meta.cm.veterans import Veteran

ROOT = Path(__file__).resolve().parents[3]
RANKS_CSV = ROOT / "docs" / "reference" / "game-knowledge" / "data" / "rank_thresholds.csv"


@dataclass(frozen=True)
class RosterCard:
    character: str
    unique_skill: str
    surface: dict[str, str]
    distance: dict[str, str]
    style: dict[str, str]


@dataclass(frozen=True)
class Roster:
    cards: dict[str, RosterCard]
    names: dict[int, str] = field(default_factory=dict)  # card_id -> card name (a recorded legacy's card)

    @classmethod
    def load(cls, path: Path) -> Roster:
        rows = json.loads(path.read_text(encoding="utf-8"))
        return cls(
            {
                r["name"]: RosterCard(
                    r["character"], r.get("unique_skill") or "", r["surface"], r["distance"], r["style"]
                )
                for r in rows
            },
            {int(r["card_id"]): r["name"] for r in rows if isinstance(r.get("card_id"), int)},
        )

    def character(self, card: str) -> str:
        c = self.cards.get(card)
        return c.character if c else card


def rank_order(path: Path = RANKS_CSV) -> list[str]:
    """Career ranks low to high (the rank table's order)."""
    lines = path.read_text(encoding="utf-8").splitlines()[1:]
    return [ln.split(",")[0] for ln in lines if ln.strip()]


@dataclass(frozen=True)
class Score:
    total: float
    skill_lengths: float
    surface: str | None
    surface_lengths: float
    shortfall_lengths: float
    owned: tuple[str, ...]
    missing: tuple[str, ...]  # priority-1 and -2 picks with nothing of their group owned
    warnings: tuple[str, ...]


def aptitude(v: Veteran, card: RosterCard | None, key: str) -> str | None:
    """The grade for an aptitude key (Turf, Medium, Front, ...): the career's recorded one, else the roster's base."""
    if v.aptitudes is not None and key in v.aptitudes:
        return v.aptitudes[key]
    if card is None:
        return None
    return card.surface.get(key) or card.distance.get(key) or card.style.get(key)


def score(v: Veteran, slot: Slot, plan: CMPlan, roster: Roster) -> Score:
    card = roster.cards.get(v.trainee)
    bought = set(v.skills)
    best: dict[str, tuple[float, str]] = {}  # group -> (gain, name)
    for k in slot.skills:
        own = k.name in bought or (k.unique and card is not None and card.unique_skill == k.name)
        key = k.group or k.name
        if own and (key not in best or k.gain > best[key][0]):
            best[key] = (k.gain, k.name)
    missing = []
    for k in slot.skills:
        if k.priority <= 2 and (k.group or k.name) not in best and not (k.unique and card is None):
            missing.append(k.name)
    warnings = []
    if card is None:
        warnings.append(f"{v.trainee} is not in the roster: aptitude and unique unknown")
    grade: str | None = None
    surface_l = 0.0
    recorded = v.aptitudes is not None
    if slot.surface_counts:
        grade = aptitude(v, card, plan.course.surface)
        if grade in plan.surface_lengths:
            surface_l = plan.surface_lengths[grade]
        else:
            surface_l = plan.surface_lengths["G"]  # unknown aptitude: the worst case, never a guess upward
            warnings.append(f"no {plan.course.surface} aptitude for {v.trainee}: scored as G")
        if grade not in ("S", "A"):
            src = "recorded" if recorded else "base; this career's legacy was not recorded"
            warnings.append(f"{plan.course.surface} {grade} ({src})")
    for key in (plan.course.distance_type, slot.style):
        g = aptitude(v, card, key)
        if g is not None and g not in ("S", "A"):
            warnings.append(f"{key} {g} ({'recorded' if recorded else 'base'})")
    short = sum(max(0, t - v.stats.get(s, 0)) for s, t in slot.targets.items())
    short_l = plan.shortfall_lengths_per_100 * short / 100
    for s, floor in slot.floors.items():
        if v.stats.get(s, 0) < floor:
            warnings.append(f"{s} {v.stats.get(s, 0)} < floor {floor}")
    skill_l = sum(g for g, _ in best.values())
    return Score(
        total=skill_l + surface_l - short_l,
        skill_lengths=skill_l,
        surface=grade,
        surface_lengths=surface_l,
        shortfall_lengths=short_l,
        owned=tuple(n for _, n in best.values()),
        missing=tuple(missing),
        warnings=tuple(warnings),
    )


@dataclass(frozen=True)
class Member:
    slot: Slot
    veteran: Veteran | None
    score: Score | None
    others: tuple[tuple[Veteran, Score], ...] = ()  # the slot's other candidates, best first


@dataclass(frozen=True)
class Team:
    members: tuple[Member, ...]
    dropped_by_rank: tuple[Veteran, ...] = field(default=())

    @property
    def total(self) -> float:
        return sum(m.score.total for m in self.members if m.score)


def pick_team(vets: Sequence[Veteran], plan: CMPlan, roster: Roster, ranks: Sequence[str] | None = None) -> Team:
    dropped: list[Veteran] = []
    pool = list(vets)
    if plan.open_rank_max is not None:
        order = list(ranks) if ranks is not None else rank_order()
        if plan.open_rank_max not in order:
            raise ValueError(f"open_rank_max {plan.open_rank_max!r} is not a rank ({', '.join(order)})")
        cap = order.index(plan.open_rank_max)
        keep = [v for v in pool if v.rank in order and order.index(v.rank) <= cap]
        dropped = [v for v in pool if v not in keep]
        pool = keep
    options: list[list[tuple[Veteran, Score] | None]] = []
    for slot in plan.slots:
        cands = [(v, score(v, slot, plan, roster)) for v in pool if v.trainee in slot.trainees]
        cands.sort(key=lambda c: (-c[1].total, -(c[0].ended or 0)))
        options.append([*cands, None])
    best: tuple[tuple[int, float], tuple[tuple[Veteran, Score] | None, ...]] | None = None
    for combo in itertools.product(*options):
        chars = [roster.character(c[0].trainee) for c in combo if c is not None]
        ids = [c[0].career_id for c in combo if c is not None]
        if len(set(chars)) != len(chars) or len(set(ids)) != len(ids):
            continue
        key = (len(chars), sum(c[1].total for c in combo if c is not None))
        if best is None or key > best[0]:
            best = (key, combo)
    assert best is not None  # the all-None combo is always allowed
    members = []
    for slot, pick, opts in zip(plan.slots, best[1], options, strict=True):
        others = tuple(c for c in opts if c is not None and c is not pick)
        members.append(Member(slot, pick[0] if pick else None, pick[1] if pick else None, others))
    return Team(tuple(members), tuple(dropped))


def _stats(v: Veteran) -> str:
    return "/".join(str(v.stats.get(s, 0)) for s in STATS)


def legacy_line(v: Veteran, legacies: Mapping[int, Legacy], roster: Roster) -> str | None:
    """The career's two recorded legacies, named and with their own pink sparks when the legacy store has them."""
    if v.legacy_ids is None:
        return None
    parts = []
    for tid in v.legacy_ids:
        leg = legacies.get(tid)
        if leg is None:
            parts.append(f"#{tid} (not in the legacy store: a guest's or since transferred)")
            continue
        pinks = ", ".join(f"{k} {n}*" for k, n in sorted(leg.pinks.items())) or "no pink"
        parts.append(f"{roster.names.get(leg.card_id, str(leg.card_id))} #{tid} ({pinks})")
    return "legacy: " + " + ".join(parts)


def render_report(
    team: Team, plan: CMPlan, legacies: Mapping[int, Legacy] | None = None, roster: Roster | None = None
) -> str:
    c = plan.course
    out = [
        f"# CM{plan.cm} {plan.name}: team from finished careers",
        "",
        f"{c.racetrack} {c.surface} {c.distance} m ({c.distance_type}), {c.direction}, {c.season}, {c.weather}, "
        f"{c.ground}. League: {plan.league or 'not chosen'}. Plan: {plan.source}.",
        "Scores are lengths (gain.ts skill gains + surface cost - stat shortfall): relative value, not race results.",
        "",
        "| Slot | Style | Veteran | Rank | Stats S/St/P/G/W | Score | Skills counted |",
        "|---|---|---|---|---|---|---|",
    ]
    for i, m in enumerate(team.members, 1):
        if m.veteran is None or m.score is None:
            out.append(f"| {i} {m.slot.role} | {m.slot.style} | no finished career | | | | |")
            continue
        v, s = m.veteran, m.score
        out.append(
            f"| {i} {m.slot.role} | {m.slot.style} | {v.trainee} ({v.career_id}) | {v.rank} {v.rating} | "
            f"{_stats(v)} | {s.total:.2f} | {', '.join(s.owned) or '-'} |"
        )
    out += ["", "## Gaps"]
    for i, m in enumerate(team.members, 1):
        if m.veteran is None or m.score is None:
            out.append(
                f"- Slot {i} ({m.slot.role}): no finished career for {' or '.join(m.slot.trainees)}. "
                "Play one in CM mode."
            )
            continue
        s = m.score
        short = [
            f"{k} {m.veteran.stats.get(k, 0)}/{t}" for k, t in m.slot.targets.items() if m.veteran.stats.get(k, 0) < t
        ]
        parts = [f"missing {', '.join(s.missing)}"] if s.missing else []
        parts += [f"under target {', '.join(short)}"] if short else []
        parts += list(s.warnings)
        out.append(f"- Slot {i} ({m.veteran.trainee}): {'; '.join(parts) or 'none'}")
        if legacies is not None and roster is not None:
            line = legacy_line(m.veteran, legacies, roster)
            if line:
                out.append(f"  - {line}")
        for v2, s2 in m.others[:3]:
            out.append(f"  - also: {v2.career_id} {v2.rank} {_stats(v2)} score {s2.total:.2f}")
    if team.dropped_by_rank:
        out += [
            "",
            f"Dropped by the rank limit ({plan.open_rank_max}): "
            + ", ".join(f"{v.trainee} {v.rank} ({v.career_id})" for v in team.dropped_by_rank),
        ]
    return "\n".join(out) + "\n"
