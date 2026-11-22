---
date: 2026-11-22
type: sim
branch: claude/go-speed-7a3afd
---
# R7 calibration on the laptop careers, and an R8 screen of the Speed shortfall

Owner, 2026-11-22: "Yes, start both" (the Speed shortfall at turn 24 and the simulator calibration). Rules: CLAUDE.md
speed and rank standards. Roadmap: [speed and rank](../superpowers/specs/2026-11-21-speed-and-rank-roadmap.md) R7, R8.
Back to [Home](../../Home.md).

## R7: the simulator against six live careers

Live: the six laptop careers of 2026-11-22 (Kitasan Black x2, Grass Wonder, El Condor Pasa, Tosen Jordan, Meisho Doto),
all on Deck 3 (`config/sim_live_deck.txt`, checked against the Support Formation frame). Simulated: 100 careers per
trainee on the same deck, seeds 1-100, both event modes.

| Trainee | Live rating | Sim, events off (p50) | Sim, events on (p50) |
|---|---|---|---|
| Kitasan Black (2) | 15,480 | 15,406 | 14,730 |
| Grass Wonder | 15,075 | 14,998 | 13,844 |
| El Condor Pasa | 14,406 | 14,758 | 13,957 |
| Tosen Jordan | 14,460 | 14,847 | 13,544 |
| Meisho Doto | 15,705 | 14,646 | 13,591 |
| **Mean** | **15,025** | **14,931 (-94)** | **13,933 (-1,092)** |

Stat fit (mean \|log live / sim p50\| over the five stats at turns 24, 48, 72): events off 0.098, events on 0.125.
Every live rating is inside the simulator's p10-p90. **Decision: `sim.choice_events` stays off**; the simulator with
its defaults is the calibrated one. Known gaps: live Stamina and Guts run ~10-20% above the simulator from turn 24.

Pitfall found: a script run from outside the repo imports the main checkout's `umabot` (the editable install points at
`E:\temp umabot`, branch m7-dailies). Simulator scripts need `PYTHONPATH` set to the worktree. The earlier A/Bs did.

## The Speed shortfall

Every laptop career was short of the playbook's turn-24 Speed alarm (400): 286-388; and short of Speed and Power at
turns 48 and 58. The simulator shows the same numbers, so it is the policy, not a live misread. From the decision
rows of the six careers (362 training turns): Wit 215, Speed 112, Power 32. Wit was the highest-value candidate 169
times and the only candidate left 46 times. Why it wins:

- `scorer.old_bot.stat_weight`: Wit 1.93 per point against Speed 1.54 (U3, 2026-11-17, kept on mean rating).
- Wit gives +5 energy, Speed costs ~20 (`train_energy_weight` 1.065 values both).
- GC-TRAIN-09 ("Power only as a rainbow") removed Power 254 times.

The playbook's checkpoints are alarms, not targets, and every career completed its goals. The question for R8 is only
whether more Speed raises P(rating >= 17,500).

## R8 screen: pass rule (written before the run)

- Trainees: the five above, Deck 3, `sim.choice_events` off. Paired seeds, side A = config.yaml as shipped.
- **Screen**: seeds 0-149 per trainee (750 paired careers). A candidate goes to the holdout if
  dP(>= SS) > 0 by at least 2 SE, or dP(>= SS) >= 0 and dMean > 0 by at least 2 SE.
- **Holdout**: seeds 5000-5149 per trainee (750 paired careers). It ships only if dP(>= SS) >= 0, dMean > 0 by at
  least 2 SE, and completion is not lower by more than 1 point. Then the owner confirms live.
- Candidates (one change each, `scorer.old_bot` unless noted):
  1. `stat_weight.speed` 1.5371 -> 2.0
  2. `stat_weight.wit` 1.9318 -> 1.486 (its value before U3)
  3. both 1 and 2
  4. `scorer.goal_ready.speed_weight` 2.0 -> 3.0

## Results

Screen, 750 paired careers each (`tools/sim_ab.py --deck live --seeds 0:150`, the five trainees):

| Candidate | P(>= SS) | dP(>= SS) | dMean | Completed | Verdict |
|---|---|---|---|---|---|
| 1. Speed weight 2.0 | 2.1% -> 2.1% | +0.0% +- 0.7 | -23 +- 62 | -0.5% | fails the screen |
| 2. Wit weight 1.486 | 2.1% -> 1.1% | -1.1% +- 0.6 | **-185 +- 54** | -0.4% | fails: worse |
| 3. Both | 2.1% -> 0.8% | -1.3% +- 0.6 | **-166 +- 57** | +0.1% | fails: worse |
| 4. Goal Speed push 3.0 | 2.1% -> 2.1% | +0.0% +- 0.0 | +10 +- 19 | +0.0% | fails the screen |

**Nothing goes to the holdout; nothing ships.** Less Wit is about 3 SE worse: the Wit-heavy training is the better
policy for rating, and the turn-24 Speed alarm is a race-goal alarm, not a rating target (the goals were all met).

## Where the rating is

On Deck 3 the simulator reaches SS in about 2% of careers. The per-trainee decks
([trainee runs](../reference/trainee-runs.md), 100 paired careers each) put these five trainees' own decks +533 to
+1,237 above Deck 3, with P(>= SS) 6-17%:

| Trainee | Deck 3 | Her deck | Diff | P(>= SS), her deck |
|---|---|---|---|---|
| Kitasan Black | 15,825 | 16,359 | +533 +- 133 | 12% |
| Grass Wonder | 15,098 | 16,054 | +957 +- 267 | 17% |
| El Condor Pasa | 15,008 | 16,245 | +1,237 +- 171 | 15% |
| Tosen Jordan | 14,709 | 15,738 | +1,029 +- 165 | 6% |
| Meisho Doto | 14,804 | 15,609 | +805 +- 157 | 6% |

Next: the owner sets up the six named decks in the game; the bot's `career.select_deck` (built, off) then picks each
trainee's deck. That is the largest rank change in reach, ahead of any weight retune.
