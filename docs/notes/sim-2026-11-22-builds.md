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

Re-run after the final review's fix (an Inspiration can raise an aptitude A -> S; the first run capped at A).
`tools/sim_ab.py --build <spark> --trainee <card> --deck live --seeds 0:300 --holdout 1000:1150 --jobs 6`. Side A was
own:258 + a guest with 0 stars of each spark; side B the build's pick (a friend's 9-star legacy and the best own
veteran for that spark).

| Build | Mean rating A -> B, dev | holdout | P>=SS A -> B (dev) | P(target >= A), dev | holdout |
|---|---|---|---|---|---|
| Dirt on El Condor Pasa | 14,772 -> 14,772 (+1 +- 1) | 15,015 -> 15,015 (-0 +- 0) | 0.3% -> 0.3% | **0.0% -> 60.3%** (+- 2.8) | **0.0% -> 58.7%** (+- 4.0) |
| Late on Tosen Jordan | 14,858 -> 14,857 (-1 +- 2) | 14,664 -> 14,655 (-9 +- 5) | 0.3% -> 0.3% | **0.0% -> 57.3%** (+- 2.9) | **0.0% -> 51.3%** (+- 4.1) |
| End on Gold Ship (control) | 13,620 -> 13,607 (-14 +- 9) | 13,419 -> 13,418 (-1 +- 1) | 0.0% -> 0.0% | 100% -> 100% | 100% -> 100% |

P>=SS+ 0.0% on every side; completion unchanged except Gold Ship dev -0.3 points.

**Verdict: Dirt and Late pass the proposed rule, pending the owner's ruling on the rule itself** (the plan scored on
P(>= SS) with "dMean > 0 by 2 SE"; the executor proposed no-harm-to-rating plus the aptitude gain, above). Read the
numbers with these limits (final review): the rating gate barely moves because the simulator scores nothing a raised
off-plan aptitude does for the veteran later (team slots); the aptitude gate measures the model's own constants
(1/3/5 %, one grade a proc), which the live calibration could check on only 3 careers (careers with a borrowed legacy
can't be resolved yet). The first live careers with builds are the real check.
