"""Batch careers, summaries and paired comparisons (the `umabot sim` command).

Ported from the owner's old UmaBot (C:/Users/edede/uma_ref/own/umabot @ 68f5fb9, uma_bot/sim/runner.py `summarize`,
`format_summary`; the owner's own code). Same seeds -> same careers, so two configs compared on one seed list see the
same luck at the start (common random numbers); once their choices differ they draw different rolls, so the paired
difference is mostly, not only, the policy (old docs/simulator_gc.md).

A config is the scenario's config.yaml with overrides: a YAML file (any subset of the sections) and/or `key=value`
pairs with dotted keys (`scorer.fail_cost=12`, `gates.rest_floor_energy=25`). Keys under `sim.` set the simulator
instead (`sim.race_scale=1.5`, `sim.gc_hello_rate=0.375`, `sim.alarm_clocks=3`, `sim.inherit_stats.speed=40`).
"""

from __future__ import annotations

import copy
import re
import statistics
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from umabot.policy.scenarios.grand_concert import GrandConcert
from umabot.policy.scenarios.grand_concert.config import CONFIG_YAML, GCConfig, group_overrides
from umabot.policy.trainees.plan import TraineePlan
from umabot.sim.adapter import play_career
from umabot.sim.mechanics import STATS

S_RATING, S_PLUS_RATING = 14500, 15900  # rank thresholds (docs/reference/game-knowledge/data/rank_thresholds.csv)


@dataclass
class SimConfig:
    """One side of a run: the policy config (overrides on config.yaml) and the simulator knobs."""

    name: str = "default"
    overrides: dict[str, Any] = field(default_factory=dict)  # nested, merged over config.yaml
    sim: dict[str, Any] = field(default_factory=dict)  # Career config keys (race_scale, gc_hello_rate, ...)
    buy_skills: bool = True
    rollouts: int = 0  # M6: rollouts per candidate (`sim.rollouts=N`); 0 = the greedy policy
    cm: tuple[str, int | None] | None = None  # CM-mode careers (CM23 C4): (plan YAML path, 0-based slot or None)

    def scenario(self, distance: str | None = None) -> GrandConcert:
        """config.yaml, the trainee's distance group (groups.yaml, like the live bot), then this side's overrides."""
        raw = yaml.safe_load(CONFIG_YAML.read_text(encoding="utf-8"))
        raw = _merge(raw, group_overrides(distance))
        if self.cm is not None:
            from umabot.meta.cm.mode import CM_SCORER

            raw = _merge(raw, CM_SCORER)  # this side's own overrides still win
        return GrandConcert(cfg=GCConfig.model_validate(_merge(raw, self.overrides)))


def _merge(base: Mapping[str, Any], over: Mapping[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(dict(base))
    for k, v in over.items():
        if isinstance(v, Mapping) and isinstance(out.get(k), Mapping):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def _set(tree: dict[str, Any], dotted: str, value: Any) -> None:
    keys = dotted.split(".")
    for k in keys[:-1]:
        tree = tree.setdefault(k, {})
    tree[keys[-1]] = value


def build_config(name: str, file: Path | None = None, sets: Sequence[str] = (), buy_skills: bool = True) -> SimConfig:
    """A config from a YAML file of overrides and `key=value` pairs (values parsed as YAML: numbers, lists, names)."""
    tree: dict[str, Any] = {}
    if file is not None:
        loaded = yaml.safe_load(Path(file).read_text(encoding="utf-8")) or {}
        if not isinstance(loaded, dict):
            raise ValueError(f"{file}: expected a mapping of config sections")
        tree = loaded
    for item in sets:
        if "=" not in item:
            raise ValueError(f"--set needs key=value, got {item!r}")
        key, value = item.split("=", 1)
        _set(tree, key.strip(), yaml.safe_load(value))
    sim = dict(tree.pop("sim", {}) or {})
    rollouts = int(sim.pop("rollouts", 0))
    cfg = SimConfig(name=name, overrides=tree, sim=sim, buy_skills=buy_skills, rollouts=rollouts)
    cfg.scenario()  # validate now: an unknown key fails before any career runs
    return cfg


def _one(args: tuple[str, int, SimConfig, list[tuple[int | str, int]] | None]) -> dict[str, Any]:
    card, seed, cfg, deck = args
    from umabot.sim.data import trainee

    scenario = cfg.scenario(trainee(card).plan.distance)
    plan_of = None
    if cfg.cm is not None:
        from umabot.meta.cm.mode import cm_trainee_plan
        from umabot.meta.cm.plan import load_plan

        cm_plan, slot = load_plan(Path(cfg.cm[0])), cfg.cm[1]

        def plan_of(p: TraineePlan) -> TraineePlan:
            return cm_trainee_plan(p, cm_plan, slot)

    res, _ = play_career(
        card,
        seed,
        deck=deck,
        scenario=scenario,
        buy_skills=cfg.buy_skills,
        cfg=cfg.sim,
        rollouts=cfg.rollouts,
        plan_of=plan_of,
    )
    return res


def run_many(
    card: str, seeds: Iterable[int], cfg: SimConfig, deck: list[tuple[int | str, int]] | None = None, jobs: int = 1
) -> list[dict[str, Any]]:
    """One result per seed, in seed order; `jobs` > 1 runs careers in that many processes (same results)."""
    work = [(card, s, cfg, deck) for s in seeds]
    if jobs <= 1:
        return [_one(w) for w in work]
    from concurrent.futures import ProcessPoolExecutor

    with ProcessPoolExecutor(max_workers=jobs) as pool:
        return list(pool.map(_one, work))


def _pct(xs: Sequence[float], q: float) -> float:
    s = sorted(xs)
    k = (len(s) - 1) * q
    lo, hi = int(k), min(len(s) - 1, int(k) + 1)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def _dist(xs: Sequence[float]) -> dict[str, float]:
    return {"mean": statistics.fmean(xs), "p10": _pct(xs, 0.1), "p50": _pct(xs, 0.5), "p90": _pct(xs, 0.9)}


def summarize(results: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    n = len(results)
    if not n:
        raise ValueError("no careers to summarize")
    ratings = [float(r["rating"]) for r in results]
    out: dict[str, Any] = {
        "n": n,
        "complete": sum(bool(r["complete"]) for r in results) / n,
        "rating": _dist(ratings),
        "rating_se": statistics.stdev(ratings) / n**0.5 if n > 1 else 0.0,
        "s_share": sum(x >= S_RATING for x in ratings) / n,
        "s_plus_share": sum(x >= S_PLUS_RATING for x in ratings) / n,
        "ranks": dict(Counter(str(r["rank"]) for r in results).most_common()),
        "goals_met": statistics.fmean(r["goals_met"] / max(1, r["goals"]) for r in results),
    }
    for key in ("stat_score", "unique_score", "skill_score", "rating_proxy", "skill_pts", "fans"):
        out[key] = _dist([float(r[key]) for r in results])
    for s in STATS:
        out[s] = _dist([float(r["stats"][s]) for r in results])
    out["skills_bought"] = statistics.fmean(len(r["skills_bought"]) for r in results)
    out["songs"] = statistics.fmean(len(r["gc"]["songs"]) for r in results)
    out["great_concerts"] = statistics.fmean(r["gc"]["great_concerts"] for r in results)
    fails: Counter[str] = Counter()
    for r in results:
        if r["failed_goal"]:
            fails[re.sub(r"\s*\([^()]*\)$", "", str(r["failed_goal"]))] += 1
    out["goal_failures"] = dict(fails.most_common())
    for k in sorted(k for k in results[0] if k.startswith("n_")):
        out[k] = statistics.fmean(r[k] for r in results)
    rules: Counter[str] = Counter()
    for r in results:
        rules.update(r["policy"]["rules"])
    out["rules"] = {k: v / n for k, v in rules.most_common(12)}
    return out


def format_summary(s: Mapping[str, Any], title: str = "") -> str:
    lines = [
        f"{title}  n={s['n']}  completed {s['complete']:.0%}  goals met {s['goals_met']:.0%}  "
        f"S+ {s['s_plus_share']:.0%}  S or better {s['s_share']:.0%}".strip()
    ]
    lines.append(f"  {'':12} {'mean':>7} {'p10':>7} {'p50':>7} {'p90':>7}")
    for k in ("rating", "stat_score", "unique_score", "skill_score", *STATS, "skill_pts", "fans", "rating_proxy"):
        v = s[k]
        lines.append(f"  {k:12} {v['mean']:7.0f} {v['p10']:7.0f} {v['p50']:7.0f} {v['p90']:7.0f}")
    lines.append(f"  rating SE {s['rating_se']:.1f} (all careers, goal failures included)")
    lines.append("  ranks: " + "  ".join(f"{k} {v}" for k, v in s["ranks"].items()))
    lines.append(
        f"  per career: skills bought {s['skills_bought']:.1f}  songs {s['songs']:.1f}  "
        f"great concerts {s['great_concerts']:.1f}"
    )
    acts = ("n_train", "n_fail", "n_rest", "n_recreation", "n_infirmary", "n_race", "n_race_wins", "n_race_optional")
    lines.append("  actions: " + "  ".join(f"{k[2:]} {s[k]:.1f}" for k in acts if k in s))
    if s["goal_failures"]:
        lines.append("  goal failures: " + "; ".join(f"{g} x{c}" for g, c in s["goal_failures"].items()))
    lines.append("  rules per career: " + "  ".join(f"{k} {v:.1f}" for k, v in s["rules"].items()))
    return "\n".join(lines)


def compare(a: Sequence[Mapping[str, Any]], b: Sequence[Mapping[str, Any]]) -> dict[str, float]:
    """Paired difference b - a on the same seeds: rating, completion and stat score."""
    if [r["seed"] for r in a] != [r["seed"] for r in b]:
        raise ValueError("compare needs the same seeds on both sides")
    d = [float(y["rating"]) - float(x["rating"]) for x, y in zip(a, b, strict=True)]
    n = len(d)
    return {
        "n": n,
        "rating_diff": statistics.fmean(d),
        "rating_diff_se": statistics.stdev(d) / n**0.5 if n > 1 else 0.0,
        "complete_diff": (sum(bool(y["complete"]) for y in b) - sum(bool(x["complete"]) for x in a)) / n,
        "stat_score_diff": statistics.fmean(
            float(y["stat_score"]) - float(x["stat_score"]) for x, y in zip(a, b, strict=True)
        ),
        "b_better": sum(x > 0 for x in d) / n,
    }


def format_compare(c: Mapping[str, float], a: str, b: str) -> str:
    return (
        f"{b} - {a} on {c['n']:.0f} shared seeds: rating {c['rating_diff']:+.0f} +- {c['rating_diff_se']:.0f} "
        f"(1 s.e.), stat score {c['stat_score_diff']:+.0f}, completed {c['complete_diff']:+.0%}, "
        f"{b} better in {c['b_better']:.0%}"
    )
