"""Which shared legacies (other trainers' parents on uma.moe) suit each of the owner's trainees, and whom to follow.

For each trainee in data/owned_trainees.json, grouped by its plan distance (Long / Medium / Mile / Sprint):

- blue sparks it wants: its group's two stats (GROUP_BLUE: Long wants Stamina first, the others Speed);
- pink sparks it wants: every aptitude below A that its plan (surface, distance, style) or a career goal race's
  distance (data/races.json) needs, e.g. Long for a Medium trainee with Kikuka Sho as a goal;
- affinity with the trainee: GameTora's Global succession_relation tables (data/affinity.json, `--refresh-affinity`).

A candidate legacy scores the stars it carries for those needs, scaled by its spark trigger chance multiplier
(1 + affinity / 100): expected stars, so a 9-star parent with poor affinity can lose to a 7-star one with good
affinity. The followed list is a greedy cover: the fewest trainer IDs that give every trainee in a group a top pick.

uma.moe's search (`GET /api/v3/search`, docs at https://uma.moe/api/docs) needs an `X-API-Key` header (scripts may
not use the browser-proof flow). In a cloud session the network proxy injects it; locally set UMA_MOE_API_KEY.
Every response is cached under --cache (default: cache/parent_advisor, git-ignored) and re-used; `--offline` never
touches the network. Requests are spaced >= 1.5 s apart.

Usage:
  python tools/parent_advisor.py [--offline] [--cache DIR] [--top 3] [--json out.json]
  python tools/parent_advisor.py --refresh-affinity DIR   # DIR holds GameTora's en/db-files/succession_relation*.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

AFFINITY_JSON = ROOT / "data" / "affinity.json"
OWNED_JSON = ROOT / "data" / "owned_trainees.json"
ROSTER_JSON = ROOT / "data" / "roster.json"
RACES_JSON = ROOT / "data" / "races.json"
SEARCH_URL = "https://uma.moe/api/v3/search"
USER_AGENT = "parent-advisor/1 (cached, 1 request per 1.5 s)"  # generic: names no project, owner or account
MIN_GAP_S = 1.5
GROUPS = ("Long", "Medium", "Mile", "Sprint")

# uma.moe spark factor ids; a spark code is the decimal concatenation `<factor id><stars>` (Speed 9 stars = 109,
# Long 2 stars = 3402), as the site's own search builds it (profile-display chunk, function R, read 2026-11-17).
BLUE = {"speed": 10, "stamina": 20, "power": 30, "guts": 40, "wit": 50}
PINK = {
    "Turf": 110, "Dirt": 120,
    "Front": 210, "Pace": 220, "Late": 230, "End": 240,
    "Sprint": 310, "Mile": 320, "Medium": 330, "Long": 340,
}  # fmt: skip
FACTOR_NAME = {v: k.capitalize() for k, v in BLUE.items()} | {v: k for k, v in PINK.items()}
GOOD_GRADES = frozenset("SA")
PRIMARY_W, SECONDARY_W, PINK_W = 1.0, 0.5, 1.0  # star weights: first priority stat, second, a missing aptitude


def spark(code: int) -> tuple[int, int]:
    """(factor id, stars) from an uma.moe spark code."""
    return code // 10, code % 10


def codes(factor: int, min_stars: int, max_stars: int = 9) -> list[str]:
    return [f"{factor}{s}" for s in range(min_stars, max_stars + 1)]


def chara_of(unit_id: int) -> int:
    """Character id (4 digits) from a card id (6 digits, 100302) or a character id."""
    return unit_id // 100 if unit_id >= 10000 else unit_id


# --- affinity ------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Affinity:
    """Legacy affinity from master.mdb's succession_relation tables (as GameTora publishes them for Global)."""

    groups: tuple[tuple[int, frozenset[int]], ...]  # (relation_point, member chara ids)

    @classmethod
    def load(cls, path: Path = AFFINITY_JSON) -> Affinity:
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls(tuple((int(p), frozenset(int(c) for c in m)) for p, m in data["relations"]))

    def among(self, *charas: int) -> int:
        """Sum of relation points over every relation all the given characters share (0 when one is repeated)."""
        ids = set(charas)
        if len(ids) < len(charas):
            return 0
        return sum(p for p, members in self.groups if ids <= members)

    def legacy(self, trainee: int, parent: int, grand: Sequence[int] = (), race_bonus: int = 0) -> int:
        """One legacy's affinity with the trainee: pair + both triples + shared G1 wins of parent and grandparents.

        The owner's other legacy adds its own share and the pair term between the two parents, which this one can't
        know; it is the same for every candidate, so the ranking holds.
        """
        return self.among(trainee, parent) + sum(self.among(trainee, parent, g) for g in grand) + race_bonus


def build_affinity(
    relation: Sequence[Mapping[str, Any]], members: Sequence[Mapping[str, Any]], source: str
) -> dict[str, Any]:
    by_type: dict[int, set[int]] = {}
    for m in members:
        by_type.setdefault(int(m["relation_type"]), set()).add(int(m["chara_id"]))
    points = {int(r["relation_type"]): int(r["relation_point"]) for r in relation}
    rel = sorted((points[t], sorted(c)) for t, c in by_type.items() if t in points and len(c) >= 2)
    return {
        "source": source,
        "note": "master.mdb succession_relation(_member): relation_point per relation, its member chara ids; "
        "affinity of a set of characters = sum of points of the relations containing them all",
        "relations": rel,
    }


# --- what each trainee wants ---------------------------------------------------------------------------------------


# Blue sparks each group wants, first then second: stat gain at the start and a higher stat cap (uma.guide: 3 stars
# +16, 9 stars +48). Long careers run Kikuka Sho (3000 m) and Tenno Sho (Spring) (3200 m), so Stamina comes first;
# the shorter groups want Speed, then Stamina (Medium goals reach 2400-3000 m) or Power (Mile, Sprint).
GROUP_BLUE: dict[str, tuple[str, str]] = {
    "Long": ("stamina", "speed"),
    "Medium": ("speed", "stamina"),
    "Mile": ("speed", "power"),
    "Sprint": ("speed", "power"),
}


def distance_class(metres: int) -> str:
    """The game's distance classes: Sprint <= 1400, Mile <= 1800, Medium <= 2400, Long above."""
    return "Sprint" if metres <= 1400 else "Mile" if metres <= 1800 else "Medium" if metres <= 2400 else "Long"


def goal_race(goal: str) -> str:
    """'Classic Late Oct: Kikuka Sho (top 3)' -> 'Kikuka Sho'."""
    name = goal.split(": ", 1)[-1]
    return name.rsplit(" (", 1)[0] if name.endswith(")") else name


@dataclass(frozen=True)
class Need:
    card: str
    card_id: int
    chara: int
    group: str
    blue: tuple[str, str]  # first and second wanted stat
    pink: tuple[str, ...]  # aptitudes below A that its plan or a career goal races on

    def describe(self) -> str:
        pink = ", ".join(self.pink) if self.pink else "none"
        return f"blue {self.blue[0].capitalize()} > {self.blue[1].capitalize()}; pink {pink}"


def needs(owned: Sequence[Mapping[str, Any]], race_distances: Mapping[str, Sequence[int]]) -> list[Need]:
    """What each owned trainee wants from a legacy, from its plan (the repo's own loader) and goal-race distances."""
    from umabot.sim.data import trainee as sim_trainee

    out = []
    for t in owned:
        plan = sim_trainee(str(t["card"])).plan
        wanted = [plan.surface, plan.distance, plan.style]
        for goal in plan.career_goals:
            ds = race_distances.get(goal_race(goal), ())
            if len(ds) == 1:  # a race run at several distances (URA Finale) follows the plan's own distance
                wanted.append(distance_class(ds[0]))
        pink = tuple(dict.fromkeys(k for k in wanted if plan.aptitudes.get(k, "G") not in GOOD_GRADES))
        cid = int(t["card_id"])
        out.append(Need(plan.card, cid, chara_of(cid), plan.distance, GROUP_BLUE[plan.distance], pink))
    return out


# --- uma.moe search ------------------------------------------------------------------------------------------------


class Searcher(Protocol):
    def search(self, params: Mapping[str, str]) -> dict[str, Any]: ...


@dataclass
class Client:
    cache: Path
    offline: bool = False
    _last: float = field(default=0.0, repr=False)

    def search(self, params: Mapping[str, str]) -> dict[str, Any]:
        query = urllib.parse.urlencode(sorted(params.items()))
        path = self.cache / f"search-{hashlib.sha256(query.encode()).hexdigest()[:16]}.json"
        if path.exists():
            cached: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
            return dict(cached["response"])
        if self.offline:
            raise LookupError(f"not cached (offline): {query}")
        wait = self._last + MIN_GAP_S - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
        if key := os.environ.get("UMA_MOE_API_KEY"):
            headers["X-API-Key"] = key  # replaced by the proxy's saved key in a cloud session
        req = urllib.request.Request(f"{SEARCH_URL}?{query}", headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        finally:
            self._last = time.monotonic()
        self.cache.mkdir(parents=True, exist_ok=True)
        fetched = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        path.write_text(json.dumps({"query": query, "fetched": fetched, "response": body}), encoding="utf-8")
        return dict(body)


def _query(limit: int, **sparks: str) -> dict[str, str]:
    return {
        "search_type": "inheritance",
        "max_follower_num": "999",
        "sort_by": "parent_rank",
        "sort_order": "desc",
        "limit": str(limit),
        "page": "0",
        **sparks,
    }


def group_queries(group_needs: Sequence[Need], limit: int = 100) -> list[dict[str, str]]:
    """The candidate pool for a group, open to follow requests (fewer than 1000 followers), best parent rank first.

    7-9 lineage stars of each wanted blue stat, then for each missing aptitude: 4-9 stars of that pink spark with
    4-9 stars of the first blue stat.
    """
    blues = dict.fromkeys(b for n in group_needs for b in n.blue)
    pinks = dict.fromkeys(p for n in group_needs for p in n.pink)
    first = group_needs[0].blue[0]
    out = [_query(limit, blue_sparks=",".join(codes(BLUE[b], 7))) for b in blues]
    out += [
        _query(limit, blue_sparks=",".join(codes(BLUE[first], 4)), pink_sparks=",".join(codes(PINK[p], 4)))
        for p in pinks
    ]
    return out


# --- scoring -------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Legacy:
    account_id: str
    trainer_name: str
    followers: int | None
    parent: int  # chara id
    grand: tuple[int, ...]
    rank: int
    stars: dict[int, int]  # factor id -> lineage stars (blue and pink)
    race_bonus: int

    @classmethod
    def from_record(cls, rec: Mapping[str, Any]) -> Legacy | None:
        inh = rec.get("inheritance")
        if not inh or not inh.get("main_parent_id"):
            return None
        stars: dict[int, int] = {}
        for code in [*(inh.get("blue_sparks") or []), *(inh.get("pink_sparks") or [])]:
            f, s = spark(int(code))
            stars[f] = max(stars.get(f, 0), s)
        main = set(inh.get("main_win_saddles") or [])
        bonus = sum(len(main & set(inh.get(k) or [])) for k in ("left_win_saddles", "right_win_saddles"))
        grand = tuple(chara_of(int(inh[k])) for k in ("parent_left_id", "parent_right_id") if inh.get(k))
        return cls(
            account_id=str(rec.get("account_id") or inh.get("account_id")),
            trainer_name=str(rec.get("trainer_name") or ""),
            followers=rec.get("follower_num"),
            parent=chara_of(int(inh["main_parent_id"])),
            grand=grand,
            rank=int(inh.get("parent_rank") or 0),
            stars=stars,
            race_bonus=bonus,
        )

    def sparks(self) -> str:
        return ", ".join(f"{FACTOR_NAME.get(f, f)} {s}★" for f, s in sorted(self.stars.items()))


@dataclass(frozen=True)
class Pick:
    legacy: Legacy
    affinity: int
    raw: float  # weighted stars for this trainee's needs
    score: float  # raw x (1 + affinity / 100)


def score(need: Need, leg: Legacy, aff: Affinity) -> Pick:
    s = leg.stars
    raw = PRIMARY_W * s.get(BLUE[need.blue[0]], 0) + SECONDARY_W * s.get(BLUE[need.blue[1]], 0)
    raw += PINK_W * sum(s.get(PINK[p], 0) for p in need.pink)
    if leg.parent == need.chara:  # the game won't let a trainee inherit from herself
        return Pick(leg, 0, 0.0, 0.0)
    a = aff.legacy(need.chara, leg.parent, leg.grand, leg.race_bonus)
    return Pick(leg, a, raw, round(raw * (1 + a / 100), 2))


def rank(need: Need, pool: Iterable[Legacy], aff: Affinity, top: int) -> list[Pick]:
    picks = [score(need, leg, aff) for leg in pool]
    picks.sort(key=lambda p: (-p.score, -p.legacy.rank, p.legacy.account_id))
    return [p for p in picks if p.score > 0][:top]


def follow_cover(per_trainee: Mapping[str, Sequence[Pick]]) -> list[str]:
    """Greedy: the trainer ID that is a top pick for the most uncovered trainees, until all are covered."""
    left = {card for card, picks in per_trainee.items() if picks}
    chosen: list[str] = []
    while left:
        counts: dict[str, int] = {}
        for card in left:
            for p in per_trainee[card]:
                counts[p.legacy.account_id] = counts.get(p.legacy.account_id, 0) + 1
        best = max(sorted(counts), key=lambda a: counts[a])
        chosen.append(best)
        left = {c for c in left if best not in {p.legacy.account_id for p in per_trainee[c]}}
    return chosen


def best_parent_charas(need: Need, aff: Affinity, charas: Iterable[int], top: int = 5) -> list[tuple[int, int]]:
    """Characters with the highest pair affinity to the trainee: who to look for as the borrowed parent."""
    scored = [(c, aff.among(need.chara, c)) for c in charas if c != need.chara]
    return sorted(scored, key=lambda x: (-x[1], x[0]))[:top]


# --- report --------------------------------------------------------------------------------------------------------


def advise(client: Searcher, aff: Affinity, all_needs: Sequence[Need], top: int = 3) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for group in GROUPS:
        members = [n for n in all_needs if n.group == group]
        if not members:
            continue
        pool: dict[str, Legacy] = {}
        for params in group_queries(members):
            for rec in client.search(params).get("items") or []:
                leg = Legacy.from_record(rec)
                if leg and leg.account_id not in pool:
                    pool[leg.account_id] = leg
        per = {n.card: rank(n, pool.values(), aff, top) for n in members}
        out[group] = {
            "needs": {n.card: n.describe() for n in members},
            "picks": {
                card: [
                    {
                        "trainer": p.legacy.trainer_name,
                        "trainer_id": p.legacy.account_id,
                        "followers": p.legacy.followers,
                        "sparks": p.legacy.sparks(),
                        "affinity": p.affinity,
                        "score": p.score,
                    }
                    for p in picks
                ]
                for card, picks in per.items()
            },
            "follow": follow_cover(per),
            "pool_size": len(pool),
        }
    return out


def chara_names(roster: Sequence[Mapping[str, Any]]) -> dict[int, str]:
    return {chara_of(int(r["card_id"])): str(r["character"]) for r in roster}


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cache", type=Path, default=ROOT / "cache" / "parent_advisor")
    ap.add_argument("--offline", action="store_true", help="cached responses only")
    ap.add_argument("--top", type=int, default=3)
    ap.add_argument("--json", type=Path, help="write the advice as JSON here")
    ap.add_argument("--affinity-only", action="store_true", help="skip uma.moe: needs + best parent characters")
    ap.add_argument(
        "--refresh-affinity", type=Path, metavar="DIR", help="rebuild data/affinity.json from GameTora files"
    )
    args = ap.parse_args(argv)

    if args.refresh_affinity:
        rel = json.loads(next(args.refresh_affinity.glob("succession_relation.*.json")).read_text(encoding="utf-8"))
        mem = json.loads(next(args.refresh_affinity.glob("succession_relation_member.*.json")).read_text("utf-8"))
        src = f"GameTora data/umamusume/en/db-files/succession_relation(_member), fetched {time.strftime('%Y-%m-%d')}"
        AFFINITY_JSON.write_text(json.dumps(build_affinity(rel, mem, src), separators=(",", ":")) + "\n", "utf-8")
        print(f"wrote {AFFINITY_JSON}")
        return 0

    roster = json.loads(ROSTER_JSON.read_text(encoding="utf-8"))
    owned = json.loads(OWNED_JSON.read_text(encoding="utf-8"))["trainees"]
    distances = json.loads(RACES_JSON.read_text(encoding="utf-8"))["races"]
    aff, all_needs, names = Affinity.load(), needs(owned, distances), chara_names(roster)
    known = sorted({c for _, m in aff.groups for c in m} & set(names))
    if args.affinity_only:
        for group in GROUPS:
            print(f"\n## {group}")
            for n in (n for n in all_needs if n.group == group):
                best = ", ".join(f"{names[c]} {a}" for c, a in best_parent_charas(n, aff, known))
                print(f"- {n.card}: {n.describe()}; best parents: {best}")
        return 0

    advice = advise(Client(args.cache, args.offline), aff, all_needs, args.top)
    if args.json:
        args.json.write_text(json.dumps(advice, indent=1, ensure_ascii=False), encoding="utf-8")
    for group, g in advice.items():
        print(f"\n## {group} (pool {g['pool_size']}; follow: {', '.join(g['follow']) or '-'})")
        for card, picks in g["picks"].items():
            print(f"- {card} [{g['needs'][card]}]")
            for p in picks:
                print(
                    f"    {p['trainer_id']} {p['trainer']}: {p['sparks']}; affinity {p['affinity']}, score {p['score']}"
                )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
