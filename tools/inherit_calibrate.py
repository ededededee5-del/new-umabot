"""Set up build, part 1 task 5: pink-spark inheritance in live careers against the simulator's model.

    python tools/inherit_calibrate.py --runs "runs/2026112*"

Observed: aptitude ups in the packets' chara_info (`proper_*`, 1-8 = G-S) across the inheritance turns (31, 55; the
start's ups can't be seen: turn 1 is the first state). Expected: the model's procs (umabot.sim.mechanics PINK_CHANCE,
PARENT_FACTOR) for the career's two legacies (`succession_trained_chara_id_1/2`, resolved through the legacy store).
Prints totals and the difference in standard errors (Poisson). Reads only; writes nothing."""

from __future__ import annotations

import argparse
import glob
import json
import math
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from umabot.legacy.store import Legacy, LegacyStore
from umabot.sim import mechanics as M

PROPER = {
    "proper_ground_turf": "turf",
    "proper_ground_dirt": "dirt",
    "proper_running_style_nige": "front",
    "proper_running_style_senko": "pace",
    "proper_running_style_sashi": "late",
    "proper_running_style_oikomi": "end",
    "proper_distance_short": "sprint",
    "proper_distance_mile": "mile",
    "proper_distance_middle": "medium",
    "proper_distance_long": "long",
}
ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Observed:
    run: str
    card_id: int
    legacy_ids: tuple[int, int]
    ups: list[tuple[int, str]]  # (inheritance turn, spark) of each aptitude grade gained there


def _states(path: Path) -> list[dict]:
    out = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            rec = json.loads(line)
            ci = rec["body"]["data"]["chara_info"]
        except (ValueError, KeyError, TypeError):
            continue
        if isinstance(ci, dict) and isinstance(ci.get("turn"), int):
            out.append(ci)
    return out


def observed(run_dirs: Sequence[Path]) -> list[Observed]:
    """One Observed per career: the runs of a career (resumes) are merged by (card, legacy ids), in run order."""
    careers: dict[tuple[int, tuple[int, int]], tuple[str, list[dict]]] = {}
    for run in run_dirs:
        f = Path(run) / "packets.jsonl"
        states = _states(f) if f.exists() else []
        if not states:
            continue
        last = states[-1]
        ids = (int(last.get("succession_trained_chara_id_1") or 0), int(last.get("succession_trained_chara_id_2") or 0))
        key = (int(last.get("card_id") or 0), ids)
        name, merged = careers.get(key, (Path(run).name, []))
        careers[key] = (name, merged + states)
    found = []
    for (card, ids), (name, states) in careers.items():
        ups: list[tuple[int, str]] = []
        for t in M.INHERIT_TURNS:
            before = [s for s in states if s["turn"] < t]
            after = [s for s in states if s["turn"] >= t]
            if not before or not after:
                continue
            a, b = before[-1], after[0]
            for field, spark in PROPER.items():
                if isinstance(a.get(field), int) and isinstance(b.get(field), int):
                    ups += [(t, spark)] * max(0, b[field] - a[field])
        found.append(Observed(name, card, ids, ups))
    return found


def expected_procs(legs: Sequence[Legacy], affinity: int = 100, inheritances: int = 1 + len(M.INHERIT_TURNS)) -> float:
    boost = 1 + affinity / 100
    per = 0.0
    for leg in legs:
        per += sum(M.PINK_CHANCE[min(3, s)] for s in leg.pinks.values()) * boost
        per += sum(M.PINK_CHANCE[min(3, s)] for p in leg.parents for s in p.values()) * boost * M.PARENT_FACTOR
    return per * inheritances


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", default="runs/2026112*")
    ap.add_argument("--affinity", type=int, default=100)
    args = ap.parse_args(argv)
    store = LegacyStore(ROOT / "data" / "legacies.local.json").all()
    own = {int(leg.key.split(":")[1]): leg for leg in store if leg.own}
    guests = {int(leg.key.split(":")[1]): leg for leg in store if not leg.own}
    obs_total = exp_total = 0.0
    careers = 0
    for o in observed([Path(p) for p in sorted(glob.glob(args.runs))]):
        legs = [own.get(i) or guests.get(i) for i in o.legacy_ids]
        known = [leg for leg in legs if leg is not None]
        if len(known) != 2:
            print(f"{o.run}: legacies {o.legacy_ids} not in the store; skipped")
            continue
        # only the two inheritance turns are seen
        e = expected_procs(known, args.affinity, inheritances=len(M.INHERIT_TURNS))
        careers += 1
        obs_total += len(o.ups)
        exp_total += e
        print(f"{o.run}: card {o.card_id}, ups {o.ups or '-'}, expected {e:.2f}")
    se = math.sqrt(exp_total) if exp_total else 0.0
    gap = (obs_total - exp_total) / se if se else 0.0
    print(
        f"careers {careers}: observed {obs_total:.0f} pink ups at turns {M.INHERIT_TURNS}, expected {exp_total:.2f}"
        f" (difference {gap:+.1f} SE, affinity {args.affinity})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
