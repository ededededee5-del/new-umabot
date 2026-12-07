---
date: 2026-12-07
type: sim
change: G3 Grandmasters against Grand Concert
---
# G3: does Grandmasters beat Grand Concert for rating? (simulator, paired seeds)

Phase G of the December master prompt (section 8.2 step 3). Back to [Home](../../Home.md). Data behind it:
[Grandmasters data note](grandmasters-data-2026-12-07.md). Simulator: `umabot/sim/grand_masters.py`; tool:
`tools/sim_gm_vs_gc.py`.

## Pass rule (written before the run, 2026-12-07)

Five trainees (Kitasan Black, Grass Wonder, El Condor Pasa, Tosen Jordan, Meisho Doto), each on her own deck
(`--deck own`), `sim.choice_events` off, Grand Concert's config as shipped. Dev seeds 0:300, holdout 1000:1150
(150), the same seeds on both sides.

Grandmasters "gives a higher P(rating >= SS 17,500)" only if all of these hold:

1. pooled dev: P>=SS(GM) - P>=SS(GC) > 0 by more than 2 paired standard errors;
2. pooled holdout: the same difference > 0 (same sign);
3. the mean rating difference is not negative on dev (the tie-break);
4. completion on Grandmasters is no more than 1 point below Grand Concert's.

Anything else: "no evidence that Grandmasters is better", and Grand Concert stays the default. Either way the owner
decides (master prompt O5) and the simulator is uncalibrated for Grandmasters: no live Grandmasters career exists, so
a pass is a reason for one supervised career, not for switching.

## Results

(filled in after the run)
