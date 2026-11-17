"""Config A against config B on the knowledge-base test panel, with the acceptance rule.

Spec: docs/superpowers/specs/2026-11-17-knowledge-base-upgrades-design.md. Three owned trainees with different
distances on the owner's live deck; the same seeds on both sides (paired). An upgrade is kept only when, on the
holdout seeds:
  1. the gain pooled over the panel is over 2 SE;
  2. no trainee's paired difference is below -2 SE;
  3. no trainee's completed-career share drops by more than 1 %.

Usage:
    python tools/sim_panel.py --compare-set kb.tokens.enabled=true --seeds tune --jobs 6
    python tools/sim_panel.py --baseline-only --seeds tune --jobs 6
    python tools/sim_panel.py --set a.b=1 --compare-set a.b=2 --seeds holdout --trainees Maruzensky
"""

from __future__ import annotations

import argparse
import math
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

PANEL: tuple[str, ...] = (
    "[Gilded Shrine to Glory] Kitasan Black",  # medium, Front
    "[El☆Número 1] El Condor Pasa",  # mile, Pace
    "[Hot☆Summer Night] Maruzensky",  # sprint/mile, Front
)
SEEDS = {"tune": range(1, 201), "holdout": range(13001, 13401)}
GAIN_SE = 2.0  # pooled gain must exceed this many standard errors
LOSS_SE = 2.0  # no trainee may be worse than this many standard errors
COMPLETE_DROP = 0.01  # no trainee's completion may drop by more than this share


@dataclass(frozen=True)
class Verdict:
    keep: bool
    pooled: float
    pooled_se: float
    per_trainee: dict[str, dict[str, float]]
    reasons: list[str] = field(default_factory=list)


def verdict(per_trainee: Mapping[str, Mapping[str, float]]) -> Verdict:
    """The acceptance rule over `compare()` dicts (B - A), one per trainee."""
    if not per_trainee:
        raise ValueError("no trainees to judge")
    ns = {k: float(c["n"]) for k, c in per_trainee.items()}
    total = sum(ns.values())
    pooled = sum(ns[k] * float(c["rating_diff"]) for k, c in per_trainee.items()) / total
    pooled_se = math.sqrt(sum((ns[k] * float(c["rating_diff_se"])) ** 2 for k, c in per_trainee.items())) / total
    reasons: list[str] = []
    if pooled <= GAIN_SE * pooled_se:
        reasons.append(f"pooled gain {pooled:+.0f} is not over {GAIN_SE:g} SE ({pooled_se:.0f})")
    for k, c in per_trainee.items():
        if float(c["rating_diff"]) < -LOSS_SE * float(c["rating_diff_se"]):
            reasons.append(f"{k}: {float(c['rating_diff']):+.0f} is below -{LOSS_SE:g} SE")
        if float(c["complete_diff"]) < -COMPLETE_DROP:
            reasons.append(f"{k}: completion {float(c['complete_diff']):+.1%} drops over {COMPLETE_DROP:.0%}")
    return Verdict(not reasons, pooled, pooled_se, {k: dict(c) for k, c in per_trainee.items()}, reasons)


def _trainees(choice: str) -> Sequence[str]:
    if choice == "all":
        return PANEL
    hits = [t for t in PANEL if choice.lower() in t.lower()]
    if len(hits) != 1:
        raise SystemExit(f"--trainees {choice!r} matches {len(hits)} panel trainees")
    return hits


def main(argv: Sequence[str] | None = None) -> int:
    from umabot.cli.main import _sim_deck  # the CLI's deck parser (`--deck live`)
    from umabot.sim.runner import build_config, compare, format_compare, format_summary, run_many, summarize

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--set", dest="sets", action="append", default=[], help="config A key=value (dotted)")
    ap.add_argument("--compare-set", dest="csets", action="append", default=[], help="config B key=value")
    ap.add_argument("--seeds", choices=sorted(SEEDS), default="tune")
    ap.add_argument("--trainees", default="all", help="all, or a unique part of one panel trainee's name")
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--deck", default="live")
    ap.add_argument("--baseline-only", action="store_true", help="config A only: completion and rating per trainee")
    args = ap.parse_args(argv)

    seeds = SEEDS[args.seeds]
    a = build_config("A", None, args.sets)
    b = None if args.baseline_only else build_config("B", None, args.csets)
    per: dict[str, dict[str, float]] = {}
    for t in _trainees(args.trainees):
        cards = _sim_deck(args.deck, 4, t)
        ra = run_many(t, seeds, a, cards, args.jobs)
        print(format_summary(summarize(ra), f"A {t}"), flush=True)
        if b is None:
            continue
        rb = run_many(t, seeds, b, cards, args.jobs)
        c = compare(ra, rb)
        per[t] = c
        print(format_compare(c, "A", "B"), flush=True)
    if b is None:
        return 0
    v = verdict(per)
    print(f"pooled B - A over {len(per)} trainees: {v.pooled:+.0f} +- {v.pooled_se:.0f} (1 s.e.)")
    print("KEEP" if v.keep else "REJECT: " + "; ".join(v.reasons))
    if len(per) < len(PANEL):
        print("(a verdict needs the whole panel: this was a partial run)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
