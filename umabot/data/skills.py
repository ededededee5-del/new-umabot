"""Every Global skill the skill list can sell: name, rarity, rating value, base cost, group and conditions.

Read from `docs/reference/game-knowledge/data/skill_rating_global.csv` (UmaTools' export of master.mdb `skill_data`,
Global v1.35.3: the official `grade_value`, docs/reference/game-knowledge/03_rating_and_rank.md §1, §3). A group
(`group_id`) holds one skill's versions: white and gold (rarity 1 and 2), ○ and ◎, and its × (negative) version.
Uniques (rarity 3-5) carry no cost; an inherited unique is sold as a white of the same name, which is the one returned.

Aptitude multiplier on the rating (03 §1): S/A x1.1, B/C x0.9, D/E/F x0.8, G x0.7 for a skill tied to a running style or
a distance (surface doesn't count); an OR of styles takes the best, style and distance multiply.
"""

from __future__ import annotations

import csv
import difflib
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from umabot.core.config import ROOT

SKILLS_CSV = ROOT / "docs" / "reference" / "game-knowledge" / "data" / "skill_rating_global.csv"
STYLES = {1: "Front", 2: "Pace", 3: "Late", 4: "End"}  # master.mdb running_style
DISTANCES = {1: "Sprint", 2: "Mile", 3: "Medium", 4: "Long"}  # distance_type
GROUNDS = {1: "Turf", 2: "Dirt"}  # ground_type
MULT = {"S": 1.1, "A": 1.1, "B": 0.9, "C": 0.9, "D": 0.8, "E": 0.8, "F": 0.8, "G": 0.7}
GOOD = frozenset("SA")  # "matches her aptitudes" (GP "Spend everything": A or S)
MIN_NAME_RATIO = 0.85  # difflib ratio of a read name to a catalogue name (letters and digits only)
NAME_MARGIN = 0.03  # the best name must beat any other base name by this


@dataclass(frozen=True)
class SkillInfo:
    id: int
    name: str
    rarity: int  # 1 white (○ and ◎ too), 2 gold, 3-5 unique
    grade: int  # rating points (negative for a × skill)
    base_cost: int | None  # skill points before hint discounts; None for a unique
    group: int
    styles: tuple[str, ...]  # running styles its condition names (empty: any)
    distances: tuple[str, ...]
    grounds: tuple[str, ...]

    @property
    def negative(self) -> bool:
        return self.grade < 0


def _values(cond: str, key: str, names: Mapping[int, str]) -> tuple[str, ...]:
    found = {int(v) for v in re.findall(rf"{key}==(\d)", cond)}
    return tuple(names[v] for v in sorted(found) if v in names)


def norm(text: str) -> str:
    """Letters and digits only, lower case; the ○ / ◎ / × marks dropped (the OCR reads them as O, ©, x or nothing)."""
    return re.sub(r"[^a-z0-9]", "", re.sub(r"\s*[○◎×]\s*$", "", text).lower())


class Catalogue:
    def __init__(self, skills: Sequence[SkillInfo]) -> None:
        self.skills = tuple(skills)
        self._by_name: dict[str, list[SkillInfo]] = {}
        for s in self.skills:
            self._by_name.setdefault(s.name, []).append(s)
        self._by_base: dict[str, list[str]] = {}
        for name in self._by_name:
            if self.buyable(name) is not None:
                self._by_base.setdefault(norm(name), []).append(name)

    def buyable(self, name: str) -> SkillInfo | None:
        """The version of `name` the list sells (it has a cost), or None."""
        sold = [s for s in self._by_name.get(name, ()) if s.base_cost is not None]
        return sold[0] if sold else None

    def group(self, info: SkillInfo) -> list[SkillInfo]:
        return [s for s in self.skills if s.group == info.group and s.base_cost is not None]

    def lower(self, info: SkillInfo) -> list[SkillInfo]:
        """The versions `info` replaces: same group, positive and worth less (the white of a gold, the ○ of a ◎)."""
        if info.negative:
            return []
        return sorted((s for s in self.group(info) if 0 < s.grade < info.grade), key=lambda s: s.grade)

    def names_like(self, read: str) -> list[str]:
        """The catalogue names a read name may be: every version (○, ◎, ×) of the one closest base name, or []."""
        key = norm(read)
        if not key:
            return []
        scored = sorted(((difflib.SequenceMatcher(None, key, b).ratio(), b) for b in self._by_base), reverse=True)
        best, base = scored[0]
        rival = scored[1][0] if len(scored) > 1 else 0.0
        if best < MIN_NAME_RATIO or best - rival < NAME_MARGIN:
            return []
        return sorted(self._by_base[base])


def apt_mult(info: SkillInfo, aptitudes: Mapping[str, str]) -> float:
    m = 1.0
    for keys in (info.styles, info.distances):
        if keys:
            m *= max(MULT.get(aptitudes.get(k, "G"), 0.7) for k in keys)
    return m


FAIR = frozenset("SABC")  # B or C: the rating counts at x0.9 (KB-A 2.4)


def matches_aptitudes(info: SkillInfo, aptitudes: Mapping[str, str], rule: str = "strict") -> bool:
    """Every condition the skill names (style, distance, surface) is one the trainee may buy under `rule`.

    strict: A or S for all three (GP "Spend everything"). multiplier: B or better for style and distance (the rating
    scales by apt_mult), surface still A or S. multiplier_any: any grade for style and distance. multiplier_surface:
    multiplier_any, and any surface too (the in-game multiplier ignores surface: KB-A 2.4, tags 101-104 / 201-204)."""
    if rule not in ("strict", "multiplier", "multiplier_any", "multiplier_surface"):
        raise ValueError(f"unknown skill filter rule {rule!r}")
    style_ok = {"strict": GOOD, "multiplier": FAIR}.get(rule)  # None: any grade

    def ok(keys: tuple[str, ...], allowed: frozenset[str] | None) -> bool:
        return not keys or allowed is None or any(aptitudes.get(k) in allowed for k in keys)

    ground_ok = None if rule == "multiplier_surface" else GOOD
    return ok(info.styles, style_ok) and ok(info.distances, style_ok) and ok(info.grounds, ground_ok)


def _read(path: Path) -> list[SkillInfo]:
    out: list[SkillInfo] = []
    with path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            cond = row["condition_1"] or ""
            out.append(
                SkillInfo(
                    id=int(row["id"]),
                    name=row["name"].strip(),
                    rarity=int(row["rarity"]),
                    grade=int(row["grade_value"]),
                    base_cost=int(row["base_cost"]) if row["base_cost"].strip() else None,
                    group=int(row["group_id"]),
                    styles=_values(cond, "running_style", STYLES),
                    distances=_values(cond, "distance_type", DISTANCES),
                    grounds=_values(cond, "ground_type", GROUNDS),
                )
            )
    return out


@cache
def load_catalogue(path: Path = SKILLS_CSV) -> Catalogue:
    return Catalogue(_read(path))
