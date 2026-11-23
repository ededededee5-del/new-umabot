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
from dataclasses import dataclass, field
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
    grades_before: dict[int, dict[str, int]] = field(default_factory=dict)  # turn -> spark -> grade (1-8) before it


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


def _career_key(state: dict) -> tuple[object, ...]:
    """One key per career: the game's single_mode_chara_id when the state has it (two careers can share a legacy
    pair), else (card, legacy ids)."""
    sid = state.get("single_mode_chara_id")
    if sid:
        return ("sid", int(sid))
    ids = (int(state.get("succession_trained_chara_id_1") or 0), int(state.get("succession_trained_chara_id_2") or 0))
    return ("pair", int(state.get("card_id") or 0), ids)


def observed(run_dirs: Sequence[Path]) -> list[Observed]:
    """One Observed per career (its resume runs merged in run order). An up is the grade gained between the last state
    before an Inspiration turn and the last state of that turn (the up lands after the turn's first state)."""
    careers: dict[tuple[object, ...], tuple[str, list[dict]]] = {}
    for run in run_dirs:
        f = Path(run) / "packets.jsonl"
        for state in _states(f) if f.exists() else []:
            key = _career_key(state)
            name, merged = careers.get(key, (Path(run).name, []))
            careers[key] = (name, [*merged, state])
    found = []
    for name, states in careers.values():
        ups: list[tuple[int, str]] = []
        for t in M.INHERIT_TURNS:
            before = [s for s in states if s["turn"] < t]
            at_t = [s for s in states if s["turn"] == t] or [s for s in states if s["turn"] > t][:1]
            if not before or not at_t:
                continue
            a, b = before[-1], at_t[-1]
            for name_, spark in PROPER.items():
                if isinstance(a.get(name_), int) and isinstance(b.get(name_), int):
                    ups += [(t, spark)] * max(0, b[name_] - a[name_])
        last = states[-1]
        ids = (int(last.get("succession_trained_chara_id_1") or 0), int(last.get("succession_trained_chara_id_2") or 0))
        found.append(Observed(name, int(last.get("card_id") or 0), ids, ups, before_grades(states)))
    return found


def before_grades(states: list[dict]) -> dict[int, dict[str, int]]:
    """{inheritance turn: {spark: grade (1-8) just before it}}, for leaving capped sparks out of the expectation."""
    out: dict[int, dict[str, int]] = {}
    for t in M.INHERIT_TURNS:
        before = [s for s in states if s["turn"] < t]
        if before:
            out[t] = {spark: before[-1][f] for f, spark in PROPER.items() if isinstance(before[-1].get(f), int)}
    return out


def expected_procs(
    legs: Sequence[Legacy],
    affinity: int = 100,
    inheritances: int = 1 + len(M.INHERIT_TURNS),
    capped: frozenset[str] = frozenset(),
) -> float:
    """Expected pink procs that can show: sparks in `capped` (already at the top grade) can't raise anything."""
    boost = 1 + affinity / 100
    per = 0.0
    for leg in legs:
        per += sum(M.PINK_CHANCE[min(3, n)] for sp, n in leg.pinks.items() if sp not in capped) * boost
        per += (
            sum(M.PINK_CHANCE[min(3, n)] for p in leg.parents for sp, n in p.items() if sp not in capped)
            * boost
            * M.PARENT_FACTOR
        )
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
        # only the two inheritance turns are seen; a spark already at S there can't show
        e = sum(
            expected_procs(
                known, args.affinity, 1, frozenset(sp for sp, g in o.grades_before.get(t, {}).items() if g >= 8)
            )
            for t in M.INHERIT_TURNS
        )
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
