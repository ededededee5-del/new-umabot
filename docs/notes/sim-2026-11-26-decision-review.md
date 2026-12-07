---
date: 2026-11-26
type: sim
change: decision review; scorer.old_bot.project_end (off)
result: C1 rejected at the screen (2026-12-07); C2 not run
---
# Decision review: how the bot chooses, where rating is lost, and two screened candidates

Rules: [CLAUDE.md](../../CLAUDE.md) speed and rank standards. Roadmap: [speed and rank](../superpowers/specs/2026-11-21-speed-and-rank-roadmap.md)
(R8). Earlier screens: [R7/R8](sim-2026-11-22-r7-calibration-r8-speed-screen.md), [R1](sim-2026-11-21-r1-finish-leftovers.md),
[R2](sim-2026-11-21-r2-failure-cutoff.md), [R6](sim-2026-11-22-r6-mood-multiplier.md). Back to [Home](../../Home.md).

## Pass rules (written before the runs)

Evaluation set: the five R7/R8 trainees (Kitasan Black, Grass Wonder, El Condor Pasa, Tosen Jordan, Meisho Doto), each
on her own deck (`tools/sim_ab.py --trainee five --deck own`), `sim.choice_events` off (the calibrated simulator).
Side A = `config.yaml` as shipped (`kb.finish_leftovers` on). Paired seeds.

- **Screen**: seeds 0-149 per trainee (750 paired careers). Goes to the holdout if dP(>= SS) > 0 by at least 2 SE, or
  dP(>= SS) >= 0 and dMean > 0 by at least 2 SE.
- **Holdout**: seeds 5000-5149 per trainee (750 paired careers). Ships (as a candidate for the owner's live check, switch
  still off) only if dP(>= SS) >= 0, dMean > 0 by at least 2 SE, and completion not lower by more than 1 point.

Candidates:
1. **C1 projected-end rating value**: `scorer.old_bot.project_end=true` (pace 0.8). From turn 48, the rating share
   of a stat's value is the rating the gain adds where the stat will end the career, not where it is now.
2. **C2 = C1 + an earlier rating blend**: `project_end=true`, `rank_from_turn` 48 -> 36.

(Results below were added after the runs.)

## Results (2026-12-07)

Run by the rank-lane session of the December master prompt (item H4), on branch `claude/rank-lane-73abbc` at
`ccb6f6e` (the trunk with the `project_end` code). The pass rule above was not changed.

```
python tools/sim_ab.py --trainee five --deck own --seeds 0:150 --jobs 4     --base-set sim.choice_events=false --set sim.choice_events=false     --set scorer.old_bot.project_end=true --set scorer.old_bot.project_pace=0.8
```

### C1 screen (seeds 0-149, 750 paired careers, 3.5 min on 4 jobs)

| Trainee | P(>= SS) A -> B | dP(>= SS) | Mean A -> B | dMean | P(>= SS+) A -> B | Completion |
|---|---|---|---|---|---|---|
| Kitasan Black | 15.3% -> 16.0% | +0.7 +- 1.5 pp | 16,360 -> 16,333 | -28 +- 28 | 0.0% -> 0.0% | +0.0 |
| Grass Wonder | 11.3% -> 13.3% | +2.0 +- 1.8 pp | 16,118 -> 16,099 | -19 +- 39 | 3.3% -> 1.3% | +0.0 |
| El Condor Pasa | 16.7% -> 16.7% | +0.0 +- 2.1 pp | 16,291 -> 16,353 | +61 +- 43 | 1.3% -> 2.0% | +0.0 |
| Tosen Jordan | 6.7% -> 4.7% | -2.0 +- 1.1 pp | 15,574 -> 15,579 | +5 +- 22 | 0.0% -> 0.0% | +0.0 |
| Meisho Doto | 3.3% -> 3.3% | +0.0 +- 0.9 pp | 15,457 -> 15,450 | -7 +- 30 | 0.0% -> 0.0% | +0.0 |
| **Pooled** | **10.7% -> 10.8%** | **+0.1 +- 0.7 pp** | **15,960 -> 15,963** | **+2 +- 15** | 0.9% -> 0.7% | +0.0 |

**C1 fails the screen.** dP(>= SS) is +0.1 pp against an SE of 0.7 (needs 2 SE above 0), and dMean is +2 against an SE
of 15 (needs 2 SE above 0). Projecting a stat to its career end before pricing its rating changes almost nothing in the
calibrated simulator: the paired differences are noise, and no trainee moves by 2 SE either way (Tosen Jordan's
-2.0 +- 1.1 pp is the largest, under 2 SE). The holdout was not run, as the pass rule sends only screen passes there.

### C2

Not run. C2 adds the earlier rating blend (`rank_from_turn` 36), which is on the rejected list (master prompt 18.4:
rating from turn 1 failed the Classic goals in 84 % of old-bot sims); the review only allowed it on top of a passing C1.

### Decision

`scorer.old_bot.project_end` stays off (the shipped default). Rejected: don't retry without a new reason (for example a
simulator that models end-of-career stat caps differently). Added to the rejected list in the master prompt's sense:
*projected-end rating value (C1): +2 +- 15, dP(>= SS) +0.1 +- 0.7 pp, screen.*
