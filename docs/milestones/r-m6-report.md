# M6 report: simulator calibration, tuning, rollouts

Plan: `docs/superpowers/plans/2026-11-15-restart-m6-calibration-tuning-rollouts.md`. Exit: rating >= greedy + a
measurable gain on the simulator benchmark, confirmed by a few live careers.

## 1. Calibration (Tasks 1-3)

`umabot sim-calibrate --career ID ... --trainee "Gilded Shrine" --deck live` compares the run DB's turn reads with
simulated careers turn by turn (fit score = mean |log live / simulated median|; 0 = a perfect match).

| Step | Fit | Notes |
|---|---|---|
| Start (plan deck: five SSR at limit break 4) | 0.290 | stats ran 10-30 % ahead of live after turn 46; 2x the skill points |
| Trainee's own skills for sale, not owned | 0.251 | live bought Early Lead and Long Straightaways at turn 11 |
| The owner's live deck (`config/sim_live_deck.txt`) | 0.260 | Riko Kashimoto 0, Tokai Teio 1, Mayano Top Gun SR 1, Satono Diamond 2, Daiwa Scarlet SR 1, Light Hello 4 (borrowed) |
| Career-start inheritance (+26 Spd, +26 Sta, +5 Gut, +12 Wit) | 0.244 | Global inherits before turn 1 |
| Race scale 1.8 -> 2.4 | 0.238 | goal-race failures 19 % -> 0-2 % (live: none in 3 careers) |
| Legacy-spark and support-event hints (event_hints 8) | | skills bought 8 -> 17 (live 17-21); mean rating 12,156 -> ~13,600 (live 13,591 / 13,720 / 14,984) |

Open: the simulator's Power still runs 25-30 % above live (the training mix matches, so it is a side gain or a reward
source); recovery skills simulate at 0 (no HP model).

## 2. Rollout decider (Task 5): not pursued

`sim.rollouts=N`: each of the scorer's top 3 candidates played to the end with the greedy policy N times. 6 careers x
2 rollouts: -4,934 rating; 12 careers x 8 rollouts: -3,452 +- 1,093, 17 % fewer careers completed. A career's rating
varies by +-1,500-2,000, so a few rollouts can't tell apart actions ~100 points apart, and the noisy picks compound.
The real career is untouched by the rollouts (checked). Recorded and dropped, per the plan's gate.

## 3. Tuning (Task 4)

Coordinate search (scratchpad `tune.py`): each key x0.7 / x1.3 against the current set on 400 paired careers (live
deck), kept when the gain is > 2 SE; stopped by the owner during round 2. Accepted:

| Key | Old | New | Gain when accepted |
|---|---|---|---|
| scorer.sp_rating | 2.0 | 2.6 | +55 +- 25 |
| scorer.old_bot.need_weight | 1.0028 | 1.3036 | +330 +- 79 |
| scorer.old_bot.stat_weight.stamina | 0.9277 | 0.6494 | +127 +- 44 |
| scorer.goal_ready.stamina_weight | 1.3501 | 0.9451 | +265 +- 53 |

Holdout (400 fresh seeds, 5001+): **+877 +- 74 rating** (13,636 -> 14,513), S or better 23 % -> 51 %, careers
completed 98 % -> 100 %. Shipped in f43aaaf.

## 4. Live confirmation (Task 6)

Baseline (pre-tuning, plugin careers): A+ 13,591, A+ 13,720, S 14,984 (mean 14,098).

| Career | Weights | Result |
|---|---|---|
| 2026-11-15 18:10 | old to turn 48, tuned from turn 49 (resumed after the two-bot incident) | S 15,159 |
| 2026-11-15 20:17 | tuned | S 14,603 |
| 2026-11-15 21:36 | tuned | S 14,793 |
| 2026-11-15 23:01 | tuned | S 15,135 |

Four tuned careers, all rank S, average 14,923 (+825 over the baseline mean of 14,098), in line with the simulator's
+877 on a holdout. M6 exit met: a measurable gain on the simulator benchmark, confirmed live.

## 5. Unattended loop additions (2026-11-15/16)

- One live bot at a time (OS lock, a36ecb2); recreation confirm read from the front dialog (ff41c06).
- TP refill with Toughness 30 items (8391390, security-review fixes 47868c5): first live use 2026-11-16 00:31,
  TP 29 -> 59, career started. Open: the item quantity is assumed 1; no real carat-confirm frame (synthetic fixture).

Incident: two driver loops ran two bots on one game for ~10 minutes (turn 49 paused on "banner says power, expected
wit"); `umabot run --live` now holds an OS lock (a36ecb2).

## 6. After M6 (2026-11-16)

- A tuned career failed at turn 47: "Place top 3 in Arima Kinen" needed entry fans ("N fans to go" under the goal)
  and the bot had run 4 races. The bot now reads that line and races for the fans (df1e221). The simulator doesn't
  model entry criteria yet, so tuned weights can't see this cost: add it before the next tuning round.
- Tuning round 2 (from the shipped weights): only `scorer.old_bot.stat_weight.wit` 1.486 -> 1.9318 passed, holdout
  +115 +- 52 (2.2 SE). Held as a candidate (not shipped) so the live careers judge one change at a time.
- A tuned career lost Kikuka Sho (3,200 m) at turn 43: "Low Stamina", Stamina 314. Retried by hand with alarm
  clocks (the day's free one, then one held), 7th / 6th / lost; ended C+ 5,491. The two M6 stamina weights are
  reverted (17db726); sp_rating 2.6 and need_weight 1.30 stay. The simulator under-rates stamina on long goal races:
  calibrate its race model's stamina before tuning stamina again.
- Tuned live record so far: S 15,159 / S 14,603 / S 14,793 / S 15,135 / failed (entry fans, turn 47) / failed
  (Kikuka stamina, C+ 5,491). Two of six failed: the weights alone are not the whole story (fans, stamina).
- The retry (Try Again with an alarm clock) is still manual: the Try Again frame is now a fixture
  (tests/fixtures/dialogs/goal_failed/live-20261116-023533.png); wiring the race flow's goal_retry_hook is next.
- The retry is wired since (97dfe86: Try Again through the carat-checked confirm, alarm clocks only, three at most);
  not yet seen live.
- With the stamina weights reverted: A+ 13,760 (2026-11-16 04:35; Kikuka Sho placed this time). Fixed on the way:
  a TROPHY WON! popup fading in read as a carat dialog for one frame (a carat dialog must now stay 1.5 s, c922361);
  a race day straight after a race or an event kept the last turn's scratch (a stale entry or fan check; edfac8b);
  a weak skill-points read after a scroll (a1bc459).
- The simulator's race calendar was wrong until 5ee4ae5 (race_permission 3/4 swapped, no camp races), and the M6
  calibration and both tuning rounds ran on it. Calibration on the fixed calendar against two careers played with the
  shipped weights (db9e0d76eb4f, 3d1f24c36aa0): fit 0.164 (0.238 before). Power still runs ~35 % above live. The
  tuned weights should be searched again on this calendar before more are shipped.
- Power gap, cause (2026-11-17, cloud, branch claude/sim-power): the support event (UmaAi's generic one) raised a
  uniformly random stat, so a fifth of ~25 events a career (~120 points) went to Power. The live deck has no Power
  card and its cards' events (data/events.json) are ~4 % Power, ~25 % Guts. The event now draws the stat from the
  card's own events. 200 careers, Kitasan, live deck, against the one live frame with all five stats
  (tests/fixtures/screens/career_turn/live-20261116-031741-camp.png, turn 38: 571 / 316 / 194 / 322 / 455, SP 580):
  live / simulated median Speed 0.875 -> 0.857, Stamina 1.039 -> 1.013, Power 0.704 -> 0.829, Guts 1.339 -> 1.263,
  Wit 0.982 -> 0.996, SP 0.746 -> 0.757; fit 0.188 -> 0.145. Final means: Power 617 -> 533, Guts 486 -> 514, Speed
  1264 -> 1266, Stamina 583 -> 595, Wit 1017 -> 1004; rating 14,040 -> 13,844. The Power that remains over live
  tracks Speed (both come from Speed training). Guts still runs ~25 % under (Light Hello / Riko outings are not
  modelled). To check on the PC: `umabot sim-calibrate --career db9e0d76eb4f --career 3d1f24c36aa0 --trainee
  "Gilded Shrine" --deck live` on this branch.
- Side effect to watch: the race model (auto-derby score, `RACE_SCORE_SCALE` 2.4 fitted on Kitasan with the inflated
  Power) now loses more goal races for the weaker owned trainees. Live deck, 20 seeds (9001+) per trainee, goal
  failures before -> after: Long 70 -> 123 of 180 (Kitasan 0 -> 0 of 20; mostly Kikuka Sho and the Japanese Derby),
  Medium 100 -> 127 of 200, Mile 15 -> 31 of 100, Sprint 10 -> 15 of 60. Kitasan stays fitted (200 careers: 1 -> 3
  failures). Whether the others are now too harsh needs their live goal results (the rotation's first Mihono Bourbon,
  Meisho Doto, Vodka, El Condor Pasa, Haru Urara and Sakura Bakushin O careers): if they clear Kikuka / Derby-class
  goals live far more often than ~35-60 %, refit the race scale per trainee group, not Power.

## 7. Re-tune on the fixed calendar (2026-11-20)

The M6 tuning rounds ran on the broken race calendar (section 6). Searched again with `tools/tune_weights.py` (the
scratchpad `tune.py` as a committed tool): Kitasan Black (Gilded Shrine) and Maruzensky (Hot☆Summer Night), the
owner's rotation, live deck, 200 seeds each (20001+), each of 14 keys x0.7 / x1.3, kept at > 2 s.e. pooled paired gain
with no career lost. Stamina keys left out (their M6 cuts lost Kikuka Sho live). Log: `runs/tune-20261120/`.

**Nothing passed: the shipped weights hold on the fixed calendar.** Base mean 16,112 (holdout 16,057, seeds 30001+).
The closest tries were train_energy_weight x1.3 (+64 +- 61), stat_weight.power x0.7 (+64 +- 73, one career fewer
finished) and stat_weight.wit x1.3 (+47 +- 73); the clearest losses were stat_weight.wit x0.7 (-264 +- 76),
stat_weight.speed x1.3 (-239 +- 74) and goal_ready.power_weight x1.3 (-145 +- 57). Three keys changed no career at
all for these two trainees: goal_ready.speed_weight, old_bot.overflow_weight and old_bot.untargeted_weight (their
Speed floors are met and every stat has a target), so tuning them needs other trainees.
