---
date: 2026-11-22
type: sim
change: R6 events.mood_horizon 0 -> 6
---
# R6: mood as a multiplier (simulator A/B)

Part of the [speed and rank roadmap](../superpowers/specs/2026-11-21-speed-and-rank-roadmap.md) (R6). Back to
[Home](../../Home.md).

## Why

An event's mood step is worth a flat 40 rating points today, at turn 5 and at turn 77 alike. In the game a mood step
is about +10% on every training while it lasts. `events.mood_horizon` (off = 0) values a step at
`mood_step_gain (0.1) x mood_turn_rating (200, about a training turn's rating: ~11,000 stat score over ~60 training
turns) x the turns left, up to mood_horizon`. With 6: 120 a step early, falling to 0 at the end.

## Pass rule (written before the run)

Same as R2: paired seeds, both rotation trainees, live deck, dev 0-299 and holdout 1000-1149. Pass: pooled P(rating >=
SS 17,500) higher on dev by more than 2 SE and not lower on holdout; or, with P >= SS level within 2 SE, mean rating
up by more than 2 SE on both; completion not lower by more than 1 pp on either. A candidate only until R7 calibrates
the simulator against live careers. One setting tried (6); no search over it here, so a pass isn't a tuned value.

## Result

`python tools/sim_ab.py --set events.mood_horizon=6 --seeds 0:300 --holdout 1000:1150 --jobs 6`: **exactly 0** on every
line (dev 600 and holdout 300 paired careers: same rating, same P >= SS, every career identical).

**Not testable in this simulator.** A probe of 20 careers found 2 events a career, all settled by overrides, none with
a mood choice: the simulator doesn't play the random events whose mood choices this changes. Neither pass nor reject.
The switch stays off (tested: `tests/policy/test_event_chooser.py`). To judge it, the simulator needs the event pool
with mood effects (data/events.json has them), calibrated against live event counts (R7), or live careers with it on
and the event decisions compared.

**Update, same day:** with the simulator playing the cards' real events ([choice events](sim-2026-11-22-choice-events.md)) the A/B ran: dev -9 +- 7, holdout +25 +- 29, one pick changed per ~33 careers. **Rejected**: no measurable effect.
