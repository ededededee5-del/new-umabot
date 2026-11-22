---
date: 2026-11-22
type: sim
change: sim.choice_events (simulator only)
---
# The simulator plays the cards' real events (`sim.choice_events`)

Part of the [speed and rank roadmap](../superpowers/specs/2026-11-21-speed-and-rank-roadmap.md) (R6, R7). Back to
[Home](../../Home.md). Follows the [R6 note](sim-2026-11-22-r6-mood-multiplier.md): the simulator played 2 events a
career, both settled by overrides, so nothing event-related could be tested.

## What changed (simulator only; the bot is untouched)

`CareerConfig.choice_events` (off by default: every earlier result reproduces, tested). On: the support event the
simulator already rolls (UmaAi's rate, 35% a turn) is one of that card's own events from `data/events.json` (the
event database's certain outcomes; stats and skill points times the card's Event Effectiveness, hints to that card's
skills, its bond), and the bot's own event chooser picks the choice, as live. A card with no event in the database
keeps the generic event. Turn it on with `--set sim.choice_events=true` (`tools/sim_ab.py`, `umabot sim`).

Per career with it on (30 careers each, live deck): Maruzensky 28 events, 26 of them card events, 14 with two or more
choices, 4.6 with a mood choice; the chooser takes a choice other than the top one 8.6 times. Kitasan: 25 / 23 / 13 /
3.6 / 8.5.

Not modelled yet: chain events' order and turn timing, and random outcomes (only certain outcomes are applied, as
the chooser sees them). The trainee's own events were added the same day (below).

## Results

**Switch off vs on** (`tools/sim_ab.py --set sim.choice_events=true --seeds 0:300`, same policy both sides):

| Trainee | Mean rating off -> on | P >= SS off -> on | Live, 11-21 soak |
|---|---|---|---|
| Maruzensky (300) | 16,658 -> 14,910 (-1,747 +- 102) | 21.0% -> 0.0% | 15,210 / 15,618 / 17,092 (mean 15,973) |
| Kitasan Black (300) | 15,666 -> 14,001 (-1,665 +- 116) | 2.3% -> 0.0% | 14,566 / 16,149 (mean 15,358) |

With the switch off the simulator is ~300-700 above the live careers; with it on, ~1,000-1,400 below. So the real
card events alone make it **less** realistic: UmaAi's generic event (+20 to a stat and +20 SP, ~25 times a career) was
also standing in for what isn't simulated, above all the trainee's own story events and the outcomes after a branch.
**The switch stays off.** To make it the default: add the trainee's events and the branch outcomes, then calibrate
(R7) against the live careers' run DB on the main PC and keep whichever side fits better.

**R6 with the events on** (`--base-set sim.choice_events=true --set events.mood_horizon=6`, dev 0-299, holdout
1000-1149): dev pooled -9 +- 7 rating, holdout +25 +- 29, P >= SS 0% on both sides (the simulator with events on runs
low). It changes a pick about once in 33 careers. **R6 rejected**: no measurable effect; `events.mood_horizon` stays 0.

## Update: the trainee's own events (same day)

With `choice_events` on, each turn before the finale now also has `trainee_event_prob` (ASSUMPTION 0.15, ~11 a career)
of one of the trainee's own events: her outfit's (`uma_outfit`, the card she is) and her character's (`uma`), each at
most once a career, through the bot's chooser. Pools: Maruzensky 38 events, Kitasan 20.

| Trainee | Simulator off | On, card events only | On, card + trainee events | Live, 11-21 (mean) |
|---|---|---|---|---|
| Maruzensky (300) | 16,658 | 14,910 | **15,626** (-1,031 +- 84 vs off) | 15,973 (3 careers) |
| Kitasan Black (300) | 15,666 | 14,001 | **14,770** (-895 +- 109 vs off) | 15,358 (2 careers) |

Off is ~300-700 above live; on is now ~350-600 below. With five live careers (spread ~±800) the two can't be told
apart from here. P >= SS: off 21% / 2%, on 1% / 0.7%; live 0 of 5 (best 17,092). **Still off**: which side fits is
R7's call on the main PC, with the run DB's stats by turn and the live event counts (`trainee_event_prob` fits there).
Note that R1's +59 was measured with it off.
