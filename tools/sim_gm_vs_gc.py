"""Paired simulator comparison: Grandmasters against Grand Concert on the same trainees, decks and seeds (Phase G3).

    python tools/sim_gm_vs_gc.py --trainee five --deck own --seeds 0:300 --holdout 1000:1150 --jobs 4

Side A is Grand Concert (umabot/sim/career.py through the sim runner, config.yaml as shipped), side B Grandmasters
(umabot/sim/grand_masters.py, the grand_masters plugin). Same seed = same starting luck; the two scenarios then draw
different rolls, so the pairing only removes the start's spread. Scored on P(rating >= SS 17,500), the mean rating as
the tie-break, also P >= SS+ and completion. Write the pass rule down before running; this prints, it doesn't judge.
"""

from __future__ import annotations

import argparse
import statistics
import sys
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sim_ab import EVAL_FIVE, ROTATION, SS, SS_PLUS, _span, deck_for

from umabot.sim.grand_masters import play_gm_career
from umabot.sim.runner import build_config, run_many


def _gm_one(args: tuple[str, int, list[tuple[int | str, int]]]) -> dict[str, Any]:
    card, seed, deck = args
    res, _ = play_gm_career(card, seed, deck=deck)
    return res


def run_gm(card: str, seeds: Sequence[int], deck: list[tuple[int | str, int]], jobs: int) -> list[dict[str, Any]]:
    work = [(card, s, deck) for s in seeds]
    if jobs <= 1:
        return [_gm_one(w) for w in work]
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        return list(pool.map(_gm_one, work))


def _p(rs: Sequence[dict[str, Any]], floor: int) -> float:
    return sum(float(r["rating"]) >= floor for r in rs) / len(rs)


def _se(xs: Sequence[float]) -> float:
    return statistics.stdev(xs) / len(xs) ** 0.5 if len(xs) > 1 else 0.0


def paired(a: Sequence[dict[str, Any]], b: Sequence[dict[str, Any]]) -> dict[str, float]:
    """b - a per seed: rating mean and s.e., P>=SS difference and its paired s.e., P>=SS+, completion."""
    if [r["seed"] for r in a] != [r["seed"] for r in b]:
        raise ValueError("paired needs the same seeds on both sides")
    n = len(a)
    d = [float(y["rating"]) - float(x["rating"]) for x, y in zip(a, b, strict=True)]
    ss = [float(y["rating"] >= SS) - float(x["rating"] >= SS) for x, y in zip(a, b, strict=True)]
    return {
        "n": n,
        "a_mean": statistics.fmean(float(r["rating"]) for r in a),
        "b_mean": statistics.fmean(float(r["rating"]) for r in b),
        "diff": statistics.fmean(d),
        "diff_se": _se(d),
        "a_ss": _p(a, SS),
        "b_ss": _p(b, SS),
        "ss_diff": statistics.fmean(ss),
        "ss_diff_se": _se(ss),
        "a_ssp": _p(a, SS_PLUS),
        "b_ssp": _p(b, SS_PLUS),
        "a_complete": sum(bool(r["complete"]) for r in a) / n,
        "b_complete": sum(bool(r["complete"]) for r in b) / n,
    }


def report(label: str, a: Sequence[dict[str, Any]], b: Sequence[dict[str, Any]]) -> str:
    p = paired(a, b)
    return (
        f"{label}: n={p['n']}  GC mean {p['a_mean']:.0f}  GM mean {p['b_mean']:.0f}  "
        f"diff {p['diff']:+.0f} +- {p['diff_se']:.0f}  |  P>=SS GC {p['a_ss']:.1%} GM {p['b_ss']:.1%} "
        f"(diff {p['ss_diff']:+.1%} +- {p['ss_diff_se']:.1%})  |  P>=SS+ GC {p['a_ssp']:.1%} GM {p['b_ssp']:.1%}  |  "
        f"complete GC {p['a_complete']:.1%} GM {p['b_complete']:.1%}"
    )


def detail(label: str, b: Sequence[dict[str, Any]]) -> str:
    """Grandmasters-only figures: Wisdom levels, year-end wins, stats."""
    lv = statistics.fmean(sum(r["gm"]["levels"].values()) for r in b)
    wins = statistics.fmean(sum(p == 1 for _, p in r["gm"]["year_end"]) for r in b)
    stats = {s: statistics.fmean(r["stats"][s] for r in b) for s in b[0]["stats"]}
    return f"{label} GM: Wisdom levels {lv:.1f}  year-end wins {wins:.2f}/4  stats " + " ".join(
        f"{k} {v:.0f}" for k, v in stats.items()
    )


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seeds", default="0:300")
    ap.add_argument("--holdout", default=None)
    ap.add_argument("--trainee", action="append", default=None)
    ap.add_argument("--deck", default="own")
    ap.add_argument("--jobs", type=int, default=1)
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # trainee names carry a star
    if args.jobs > 4:
        ap.error("--jobs at most 4 (shared machine)")
    gc = build_config("GC")
    trainees = EVAL_FIVE if args.trainee == ["five"] else (args.trainee or ROTATION)
    spans = [("dev", _span(args.seeds))] + ([("holdout", _span(args.holdout))] if args.holdout else [])
    for label, seeds in spans:
        all_a: list[dict[str, Any]] = []
        all_b: list[dict[str, Any]] = []
        for card in trainees:
            deck = deck_for(args.deck, card)
            a = run_many(card, seeds, gc, deck=deck, jobs=args.jobs)
            b = run_gm(card, list(seeds), deck, args.jobs)
            print(report(f"  {label} {card}", a, b))
            print(detail(f"  {label} {card}", b))
            sys.stdout.flush()
            all_a += a
            all_b += b
        print(report(f"{label} pooled", all_a, all_b))
        print(detail(f"{label} pooled", all_b))
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
