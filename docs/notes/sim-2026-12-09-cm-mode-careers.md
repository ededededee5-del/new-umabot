---
date: 2026-12-09
type: sim
topic: CM-mode careers (CM23 C4)
related: [../research/cm23-advice.md, ../../config/cm/cm23.yaml, decisions.md]
---
# Simulator: CM-mode careers for the CM23 ace (C4), 2026-12-09

Back to [Home](../../Home.md). Code: `umabot/meta/cm/mode.py`, `tools/cm_sim_ab.py`.

## Pass rule (written before the first run)

- **Trainee and deck:** `[Gilded Shrine to Glory] Kitasan Black` (the owner's first CM-mode career, 2026-12-09), the
  live deck (`config/sim_live_deck.txt`). Slot 1 (ace, Front) of `config/cm/cm23.yaml`.
- **Sides:** A = today's rating career; B = the CM-mode career (slot targets, CM skill list, target value all career).
  Paired seeds 0-299; holdout 1000-1149, looked at once, after the training seeds pass.
- **Primary metric:** the CM team picker's own slot score (`umabot.meta.cm.team.score`, lengths: skill gains + surface
  - stat shortfall) of each simulated career. **Pass:** B - A > 0 by more than 3 standard errors on 0-299, and > 0 on
  the holdout.
- **Guards (all must hold):** completion (every goal race met) B >= A - 1 pp; share of careers at or above the slot's
  Stamina floor (570) B >= A - 2 pp.
- Rating is reported, not judged: a CM-mode career is not played for rating.
- If B fails, one retune round on the training seeds only (named in the results), then the holdout decides.

## Results

Command: `python tools/cm_sim_ab.py --seeds 0:300 --holdout 1000:1150 --jobs 4` (live deck, CM23 slot 1). Gains are the
plan's (gain.ts, 2026-12-07); the simulator's own skill-gain calls were off (no Node here), as in every sim note.

**Run 1, the design as written (targets + CM skill list + target value all career), seeds 0-299: FAIL.**

| | A rating career | B CM mode |
|---|---|---|
| CM slot score (L) | -2.96 | -2.75 (B-A +0.21 +- 0.03, +8.0 SE) |
| completion | 99.3 % | 99.3 % |
| Stamina >= 570 | 58.3 % | **52.0 %** (guard: >= 56.3 %) |
| slot-list skills bought | 6.4 | 8.0 |

The score passed, the Stamina guard didn't: the CM target (750) is below the Long plan's (1000), so B trained Stamina
less. The holdout was not run.

**Retune round (training seeds only), Stamina's stat weight in CM mode:**

| B variant | B-A (L) | Stamina >= 570 | completion | mean stats B (Spd/Sta/Pow/Gut/Wit) |
|---|---|---|---|---|
| stamina weight 1.5 | +0.35 +- 0.09 | 81.0 % | 99.7 % | 1290 / 631 / 589 / 537 / 958 |
| **stamina weight 2.0** | **+0.40 +- 0.09** | **96.0 %** | 99.7 % | 1248 / 705 / 570 / 572 / 928 |

Also screened on seeds 0-99 and rejected: Guts and Wit weight 1.0 (-0.36 L), need_weight 3.0 (-0.39 L, Stamina floor
29 %), overflow_weight 0 (+0.18 L, floor 57 %).

**Chosen: Stamina weight 2.0** (`umabot/meta/cm/mode.py` `CM_SCORER`). **Holdout 1000-1149 (looked at once): PASS.**

| | A | B |
|---|---|---|
| CM slot score (L) | -2.97 | -2.55 (B-A **+0.42 +- 0.14**, +3.1 SE) |
| completion | 99.3 % | 99.3 % |
| Stamina >= 570 | 64.0 % | **97.3 %** |
| mean stats | 1320 / 595 / 606 / 512 / 948 | 1247 / 712 / 569 / 577 / 923 |
| rating (not judged) | 15,712 | 15,533 |

## Deck screen (reported, not adopted)

Side B in CM mode with a Power card from the owner's box (`--deck-b`), seeds 0-299, against A (rating, live deck):

| B deck | B-A (L) | mean stats B |
|---|---|---|
| Tanino Gimlet (Power SSR LB4) for Mayano Top Gun | -0.48 +- 0.08 | 1106 / 783 / 606 / 567 / 929 |
| Tanino Gimlet for Vodka | -0.36 +- 0.10 | 1186 / 658 / 672 / 541 / 911 |
| Gimlet for Mayano, Fine Motion (Power SR) for Daiwa | -1.13 +- 0.09 | 1026 / 805 / 713 / 749 wit |

Every swap costs more Speed than it gains Power. Keep the live deck.

## What it means

- CM mode helps a little (+0.4 L) and mostly makes the ace safe on HP (Stamina floor 64 % -> 97 %). It doesn't close
  the main gap: **Power ends near 570-610 against the 1200 line** whatever the weights or the deck; that shortfall
  alone costs ~3 L in the picker's score. The levers left are the legacy (Power and Stamina blue sparks via the Set up
  build) and inherited uniques (Angling and Scheming needs a Seiun Sky parent), not the training policy.
- The simulator isn't calibrated for CM-mode training (it is for rating careers): the owner's live CM-mode career is
  the real check.
