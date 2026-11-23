---
date: 2026-11-22
type: sim
branch: claude/go-speed-7a3afd
---
# Set up build: the simulator A/B (part 1, task 6)

Owner, 2026-11-22: builds go through the simulator first ([design](../superpowers/specs/2026-11-22-set-up-build-design.md),
[plan](../superpowers/plans/2026-11-22-set-up-build-part1-sim.md)). Back to [Home](../../Home.md).

## Pass rule (written before the run)

Per build: paired seeds, dev 0-299, holdout 1000-1149, the live deck, the store's legacies
(`data/legacies.local.json`). Side A: the best own veteran and the best guest by rank score (Auto-Select's stand-in);
side B: the build's pick (`umabot.legacy.rank.pick_pair`). A build passes when, on dev and not reversed on the holdout:

1. **No harm to rating** (the owner's scores): dP(>= SS 17,500) not below 0 by more than 1 SE, dMean not below 0 by
   more than 2 SE, completion not lower by more than 1 point.
2. **It gets the aptitude:** P(the build's first spark's aptitude >= A at the career's end) higher by at least 2 SE.

Claude's ruling (in the execution ledger): the plan's "dMean > 0 by 2 SE" would reject every build whose target isn't
on the trainee's race plan (a Dirt build for a turf plan can't raise her rating); a build aims at aptitude, so rating is
a no-harm gate and the aptitude is the gain. The owner confirms live.

Builds: **Dirt** on El Condor Pasa (Dirt B), **Late** on Tosen Jordan (Late B), **End** on Gold Ship (End A: a control,
the aptitude gate can't move; the rating gate must hold).

Model caveats: inheritance constants are the reference doc's (1/3/5 %, parents half, one grade a proc, capped at A),
affinity a fixed 100; the calibration (task 5) had 3 resolvable live careers: 0 observed ups vs 1.68 expected, -1.3 SE,
inside the 2 SE rule but weak evidence.

## Results

`tools/sim_ab.py --build <spark> --trainee <card> --deck live --seeds 0:300 --holdout 1000:1150 --jobs 6`. Side A was
own:258 + a guest with 0 stars of each spark; side B the build's pick (a friend's 9-star legacy and the best own
veteran for that spark).

| Build | Rating, dev / holdout | P(target >= A), dev | holdout | Verdict |
|---|---|---|---|---|
| Dirt on El Condor Pasa | +0 +- 0 / +0 +- 0; P>=SS 0.3% both sides | **0.0% -> 60.3%** (+- 2.8) | **0.0% -> 58.7%** (+- 4.0) | passes both gates |
| Late on Tosen Jordan | +1 +- 0 / -2 +- 3; P>=SS unchanged | **0.0% -> 57.3%** (+- 2.9) | **0.0% -> 51.3%** (+- 4.1) | passes both gates |
| End on Gold Ship (control) | +0 / +0 | 100% -> 100% | 100% -> 100% | holds (nothing to gain) |

Completion unchanged in every run. The ratings don't move because neither target is on the trainee's race plan (El
Condor Pasa's goals are turf; Tosen Jordan's plan runs Pace); a raised aptitude matters for the veteran's later use (team
slots), which the simulator doesn't score. **Both builds pass; part 2 (the app page and the career-start picker) may
go ahead, and the owner confirms live.** The simulated rate leans on the model's assumptions (above); the first live
build careers are the real check (`tools/inherit_calibrate.py` again once careers with builds exist, after part 2
resolves borrowed legacies' local ids).
