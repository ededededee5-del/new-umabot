---
date: 2026-11-21
type: sim
change: R2 scorer.old_bot.failure_cutoff 7 -> 10
---
# R2: failure cutoff 10 (simulator A/B)

Part of the [speed and rank roadmap](../superpowers/specs/2026-11-21-speed-and-rank-roadmap.md) (R2). Back to
[Home](../../Home.md).

## Why

The old UmaBot's simulator gave +2 points of completion with a 10% cutoff; Grand Concert here uses 7% (GC playbook).

## Pass rule (written before the run)

Paired seeds, both rotation trainees, live deck: dev seeds 0-299 (600 careers a side), holdout 1000-1149 (300 a side).
Pass: pooled P(rating >= SS 17,500) higher on dev by more than 2 SE of the paired difference and not lower on holdout;
if P >= SS is level within 2 SE, mean rating up by more than 2 SE on both; completion not lower by more than 1 pp on
either. Anything else: rejected. Until R7 calibrates the simulator against live careers, a pass is a candidate only.

## Result

`python tools/sim_ab.py --set scorer.old_bot.failure_cutoff=10 --seeds 0:300 --holdout 1000:1150 --jobs 6`, 2026-11-22:

| Set | Trainee | P >= SS | Mean rating | Completed |
|---|---|---|---|---|
| dev (300) | Maruzensky | 21.0% -> 21.0% (+0.0 +- 1.1 pp) | 16,658 -> 16,649 (-8 +- 32) | +0 |
| dev (300) | Kitasan Black | 2.3% -> 2.3% (+0.0 pp) | 15,666 -> 15,668 (+3 +- 15) | +0 |
| **dev pooled (600)** | | **11.7% -> 11.7% (+0.0 +- 0.5 pp)** | **16,162 -> 16,159 (-3 +- 18)** | +0 |

**Rejected** on dev: P >= SS level and the mean level, so neither branch of the rule passes. The holdout half didn't
finish (a syntax error in a file the simulator's workers import, made while it ran and since fixed); the rule needed
dev to pass first, so it wasn't rerun. `failure_cutoff` stays 7.
