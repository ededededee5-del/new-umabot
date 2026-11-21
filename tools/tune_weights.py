"""Coordinate search over Grand Concert scorer weights on the simulator (offline, no game).

Each round tries every key at value x each factor against the current set, on the same seeds for every trainee, and
keeps a change when its pooled paired gain is over 2 standard errors and no career is lost (`accept`). A kept change
becomes the new current set at once (greedy, as M6's scratchpad tune.py did). At the end the final set is checked
against the starting one on fresh holdout seeds. Nothing is written to config.yaml: the result is a JSON report and a
YAML file of overrides (`umabot sim --config` takes it) for the owner to review.

  python tools/tune_weights.py --trainee "Gilded Shrine" --trainee "Hot☆Summer" --careers 200 --out runs/tune
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "umabot" / "policy" / "scenarios" / "grand_concert" / "config.yaml"

# Stamina keys are left out on purpose: the M6 stamina cuts gained in the simulator and lost Kikuka Sho live
# (reverted 2026-11-16), so the simulator can't be trusted on them.
DEFAULT_KEYS = (
    "scorer.sp_rating",
    "scorer.fail_cost",
    "scorer.goal_ready.speed_weight",
    "scorer.goal_ready.power_weight",
    "scorer.old_bot.need_weight",
    "scorer.old_bot.overflow_weight",
    "scorer.old_bot.stat_weight.speed",
    "scorer.old_bot.stat_weight.power",
    "scorer.old_bot.stat_weight.guts",
    "scorer.old_bot.stat_weight.wit",
    "scorer.old_bot.untargeted_weight",
    "scorer.old_bot.bond_weight",
    "scorer.old_bot.hint_weight",
    "scorer.old_bot.train_energy_weight",
)


def lookup(tree: Mapping[str, Any], dotted: str) -> float:
    """The number at `dotted` in the config tree; KeyError when missing, TypeError when not a number."""
    node: Any = tree
    for k in dotted.split("."):
        if not isinstance(node, Mapping) or k not in node:
            raise KeyError(dotted)
        node = node[k]
    if isinstance(node, bool) or not isinstance(node, int | float):
        raise TypeError(f"{dotted} is not a number")
    return node


def scaled(value: float, factor: float) -> float:
    """`value` x `factor`, rounded to 4 places; an integer setting stays an integer."""
    if isinstance(value, int):
        return round(value * factor)
    return round(value * factor, 4)


def paired(a: Mapping[str, Sequence[Mapping[str, Any]]], b: Mapping[str, Sequence[Mapping[str, Any]]]) -> dict:
    """b - a pooled over every trainee's shared seeds: mean rating gain, its s.e., change in careers finished."""
    d: list[float] = []
    done = 0
    for card, ra in a.items():
        rb = b[card]
        if [r["seed"] for r in ra] != [r["seed"] for r in rb]:
            raise ValueError(f"{card}: the two sides ran different seeds")
        for x, y in zip(ra, rb, strict=True):
            d.append(float(y["rating"]) - float(x["rating"]))
            done += int(bool(y["complete"])) - int(bool(x["complete"]))
    n = len(d)
    return {
        "n": n,
        "diff": statistics.fmean(d),
        "se": statistics.stdev(d) / n**0.5 if n > 1 else 0.0,
        "complete_diff": done / n,
    }


def accept(p: Mapping[str, float]) -> bool:
    """Keep a change only when its gain is over 2 s.e. and it finishes every career the current set finishes."""
    return p["diff"] > 2 * p["se"] and p["complete_diff"] >= 0


def _sets(over: Mapping[str, float]) -> list[str]:
    return [f"{k}={v}" for k, v in over.items()]


def _run(cards: Sequence[str], seeds: range, over: Mapping[str, float], deck: Any, jobs: int) -> dict:
    from umabot.sim.runner import build_config, run_many

    cfg = build_config("tune", None, _sets(over))
    return {c: run_many(c, seeds, cfg, deck, jobs) for c in cards}


def _mean(results: Mapping[str, Sequence[Mapping[str, Any]]]) -> float:
    return statistics.fmean(float(r["rating"]) for rs in results.values() for r in rs)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--trainee", action="append", required=True, help="trainee card (repeat for several)")
    ap.add_argument("--careers", type=int, default=200, help="search seeds per trainee")
    ap.add_argument("--seed", type=int, default=20001, help="first search seed")
    ap.add_argument("--holdout-seed", type=int, default=30001, help="first holdout seed (fresh)")
    ap.add_argument("--holdout", type=int, default=200, help="holdout seeds per trainee")
    ap.add_argument("--key", action="append", help="a key to search (default: DEFAULT_KEYS)")
    ap.add_argument("--factor", action="append", type=float, help="factors to try (default 0.7, 1.3)")
    ap.add_argument("--rounds", type=int, default=2)
    ap.add_argument("--deck", default="live", help="as umabot sim --deck")
    ap.add_argument("--jobs", type=int, default=12)
    ap.add_argument("--out", type=Path, required=True, help="folder for log.jsonl, report.json, overrides.yaml")
    args = ap.parse_args(argv)

    sys.path.insert(0, str(ROOT))
    from umabot.cli.main import _sim_deck

    keys = args.key or list(DEFAULT_KEYS)
    factors = args.factor or [0.7, 1.3]
    tree = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    start = {k: lookup(tree, k) for k in keys}
    deck = _sim_deck(args.deck, 4, args.trainee[0])
    seeds = range(args.seed, args.seed + args.careers)
    args.out.mkdir(parents=True, exist_ok=True)
    log = (args.out / "log.jsonl").open("a", encoding="utf-8")

    def note(**row: Any) -> None:
        row["t"] = time.strftime("%H:%M:%S")
        log.write(json.dumps(row) + "\n")
        log.flush()
        print(json.dumps(row), flush=True)

    current: dict[str, float] = {}
    base = _run(args.trainee, seeds, current, deck, args.jobs)
    note(event="base", mean=_mean(base))
    for rnd in range(1, args.rounds + 1):
        kept = 0
        for key in keys:
            value = current.get(key, start[key])
            for f in factors:
                trial = {**current, key: scaled(value, f)}
                res = _run(args.trainee, seeds, trial, deck, args.jobs)
                p = paired(base, res)
                ok = accept(p)
                note(event="try", round=rnd, key=key, old=value, new=trial[key], kept=ok, **p)
                if ok:
                    current, base, kept = trial, res, kept + 1
                    break  # the next factor would scale the new value: go on to the next key
        note(event="round", round=rnd, kept=kept, current=current)
        if not kept:
            break

    hseeds = range(args.holdout_seed, args.holdout_seed + args.holdout)
    h0 = _run(args.trainee, hseeds, {}, deck, args.jobs)
    h1 = _run(args.trainee, hseeds, current, deck, args.jobs)
    hold = paired(h0, h1)
    note(event="holdout", old_mean=_mean(h0), new_mean=_mean(h1), **hold)
    report = {"trainees": args.trainee, "start": start, "final": current, "holdout": hold, "accepted": accept(hold)}
    (args.out / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    nested: dict[str, Any] = {}
    for k, v in current.items():
        node = nested
        *head, last = k.split(".")
        for h in head:
            node = node.setdefault(h, {})
        node[last] = v
    (args.out / "overrides.yaml").write_text(yaml.safe_dump(nested, sort_keys=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
