---
date: 2026-11-26
type: sim
change: decision review; scorer.old_bot.project_end (off)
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
