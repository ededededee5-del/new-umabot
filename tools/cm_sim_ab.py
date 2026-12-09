"""Paired simulator A/B for CM-mode careers (CM23 C4): a rating career (A) against a CM-mode one (B), same seeds.

    python tools/cm_sim_ab.py --plan config/cm/cm23.yaml --trainee "Kitasan Black" --seeds 0:300 --holdout 1000:1150

Scored on the CM team picker's own slot score (umabot.meta.cm.team.score: skill gains + surface - stat shortfall, in
lengths) of each simulated career; also completion, the slot's stat floors, the mean of each stat and rating. Write the
pass rule down before running (docs/notes/sim-2026-12-09-cm-mode-careers.md); this prints the numbers, it doesn't judge.
`--set key=value` changes side B's scenario config (as tools/sim_ab.py), `--base-set` both sides.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from umabot.cli.main import _sim_deck
from umabot.meta.cm.mode import slot_index
from umabot.meta.cm.plan import STATS, CMPlan, load_plan
from umabot.meta.cm.team import Roster, score
from umabot.meta.cm.veterans import Veteran
from umabot.policy.trainees.plan import find_plan, load_plans
from umabot.sim.runner import build_config, run_many

ROOT = Path(__file__).resolve().parents[1]


def _span(text: str) -> range:
    a, b = text.split(":")
    return range(int(a), int(b))


def veteran(r: dict[str, Any]) -> Veteran:
    """A simulated career as the team picker sees a finished one."""
    return Veteran(
        career_id=f"sim-{r['seed']}",
        trainee=str(r["trainee"]),
        rank=str(r.get("rank", "")),
        rating=int(r["rating"]),
        stats={k: int(r["stats"][k]) for k in STATS},
        skills=tuple(r.get("skills_bought") or ()),
        ended=None,
        aptitudes=dict(r.get("aptitudes") or {}) or None,
    )


def _mean_se(d: Sequence[float]) -> tuple[float, float]:
    return statistics.fmean(d), (statistics.stdev(d) / len(d) ** 0.5 if len(d) > 1 else 0.0)


def report(
    label: str, a: list[dict[str, Any]], b: list[dict[str, Any]], plan: CMPlan, slot: int, roster: Roster
) -> str:
    s = plan.slots[slot]
    sa = [score(veteran(r), s, plan, roster).total for r in a]
    sb = [score(veteran(r), s, plan, roster).total for r in b]
    d, se = _mean_se([y - x for x, y in zip(sa, sb, strict=True)])
    n = len(a)

    def share(rs: list[dict[str, Any]], f: Any) -> float:
        return sum(1 for r in rs if f(r)) / n

    lines = [
        f"{label} ({n} paired careers)",
        f"  CM slot score (L): A {statistics.fmean(sa):.2f}  B {statistics.fmean(sb):.2f}  B-A {d:+.2f} +- {se:.2f}"
        f"  ({d / se if se else float('inf'):+.1f} SE)",
        f"  completion: A {share(a, lambda r: r.get('complete')):.1%}  B {share(b, lambda r: r.get('complete')):.1%}",
    ]
    for k, floor in s.floors.items():
        lines.append(
            f"  {k} >= floor {floor}: A {share(a, lambda r, k=k, floor=floor: r['stats'][k] >= floor):.1%}  "
            f"B {share(b, lambda r, k=k, floor=floor: r['stats'][k] >= floor):.1%}"
        )
    stats_a = " ".join(f"{k[:3]} {statistics.fmean(r['stats'][k] for r in a):.0f}" for k in STATS)
    stats_b = " ".join(f"{k[:3]} {statistics.fmean(r['stats'][k] for r in b):.0f}" for k in STATS)
    lines += [f"  mean stats A: {stats_a}", f"  mean stats B: {stats_b}  (targets {s.targets})"]
    ra, rb = statistics.fmean(r["rating"] for r in a), statistics.fmean(r["rating"] for r in b)
    lines.append(f"  rating (reported, not judged): A {ra:.0f}  B {rb:.0f}")
    listed = {x.name for x in s.skills}
    ca = statistics.fmean(len(listed & set(r.get("skills_bought") or ())) for r in a)
    cb = statistics.fmean(len(listed & set(r.get("skills_bought") or ())) for r in b)
    lines.append(f"  slot-list skills bought: A {ca:.1f}  B {cb:.1f}")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plan", type=Path, default=ROOT / "config" / "cm" / "cm23.yaml")
    ap.add_argument("--trainee", default="[Gilded Shrine to Glory] Kitasan Black")
    ap.add_argument("--slot", type=int, default=None, help="1-based plan slot (default: the first naming her)")
    ap.add_argument("--seeds", default="0:300")
    ap.add_argument("--holdout", default=None)
    ap.add_argument("--deck", default="live")
    ap.add_argument("--deck-b", default=None, help="side B's deck, when it differs (a CM deck)")
    ap.add_argument("--set", dest="sets", action="append", default=[], help="key=value for side B (repeat)")
    ap.add_argument("--base-set", action="append", default=[], help="key=value for both sides (repeat)")
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--dump", type=Path, default=None, help="write both sides' results to this JSON file")
    args = ap.parse_args(argv)
    plan = load_plan(args.plan)
    card = find_plan(load_plans(), args.trainee).card
    slot = slot_index(plan, card, None if args.slot is None else args.slot - 1)
    roster = Roster.load(ROOT / "data" / "roster.json")
    a_cfg = build_config("A", sets=args.base_set)
    b_cfg = build_config("B", sets=[*args.base_set, *args.sets])
    b_cfg.cm = (str(args.plan), slot)
    deck = _sim_deck(args.deck, 4, card)
    deck_b = deck if args.deck_b is None else _sim_deck(args.deck_b, 4, card)
    dump: dict[str, Any] = {}
    for label, span in (("seeds", args.seeds), ("holdout", args.holdout)):
        if span is None:
            continue
        seeds = _span(span)
        a = run_many(card, seeds, a_cfg, deck=deck, jobs=args.jobs)
        b = run_many(card, seeds, b_cfg, deck=deck_b, jobs=args.jobs)
        print(
            report(
                f"{card}, CM{plan.cm} slot {slot + 1} ({plan.slots[slot].role}), {label} {span}",
                a,
                b,
                plan,
                slot,
                roster,
            )
        )
        dump[label] = {"A": a, "B": b}
    if args.dump is not None:
        args.dump.write_text(json.dumps(dump, ensure_ascii=False, default=str), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
