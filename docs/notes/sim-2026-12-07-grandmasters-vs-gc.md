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

## Results (2026-12-07 to 12-09)

The full run (`python tools/sim_gm_vs_gc.py --trainee five --deck own --seeds 0:300 --holdout 1000:1150 --jobs 4`)
was cut off when the app closed (the PC also ran out of memory with five sessions testing). It finished one trainee:

| Dev, seeds 0:300 | GC | GM | GM - GC |
|---|---|---|---|
| Kitasan Black, mean rating | 16,357 | 14,640 | -1,717 +- 88 |
| P >= SS | 15.7 % | 0.0 % | -15.7 % +- 2.1 % |
| P >= SS+ | 0.3 % | 0.0 % | |
| Completed | 99.7 % | 100.0 % | |

Grandmasters: 8.2 Wisdom levels a career (GameTora: 9-11), 3.85 of 4 year-end races won.

Where the gap comes from (Kitasan, seeds 0:12, same decks):

| | GC | GM |
|---|---|---|
| stat score | 10,300 | 10,418 |
| skill score | 4,676 | 3,206 |
| unique score | 878 | 892 |
| SP left unspent | 23 | 285 |
| skills bought | 24.7 | 17.5 |
| Speed / Stamina / Power / Guts / Wit | 1270 / 587 / 690 / 496 / 944 | 1328 / 561 / 768 / 430 / 850 |

The stats come out equal or better on Grandmasters; the whole gap is skills. Grand Concert's simulator buys hint
lessons with its tokens; the Grandmasters simulator has only the cards' hints and Barb's hint rate, and leaves ~285 SP
unspent because nothing more is hinted. It does not model Grandmasters' other hint sources: Barb's after-training
events (+20-35 % chance), Byerley's chain events, the scenario skill hints (Firm Course Menace at 3/3/3, In Body and
Mind for winning the three year-end races), "Those Who Ran Before" (a rare hint, Lv3 at a level sum of 12), and the
scenario link card.

**Verdict against the pass rule: not met (no evidence that Grandmasters is better).** Rule 1 cannot hold on the one
trainee run (-15.7 points, 7 standard errors), and the other four were not run to the end. But the simulator is
uncalibrated for Grandmasters and missing exactly the part that decides the result (hints), so this is not evidence
that Grandmasters is *worse* either. Grand Concert stays the default.

What would settle it: one supervised Grandmasters career (owner's yes) with `umabot packets listen` running, to count
hints and skill buys per career and the year-end rewards, then add the missing hint sources and rerun this rule.
