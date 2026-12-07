---
date: 2026-12-07
type: plan
status: draft (written plan only: no code, no tuning yet)
item: master prompt 2026-12, R-5 (simulator fidelity), first part
---
# R-5 plan: model Light Hello and Riko Kashimoto's outings in the simulator

Back to [Home](../../../Home.md); change note: [R-5 plan](../../notes/changes/2026-12-07-r5-outings-plan.md). Master prompt item R-5; earlier calibration:
[R7/R8](../../notes/sim-2026-11-22-r7-calibration-r8-speed-screen.md). Rules: [CLAUDE.md](../../../CLAUDE.md) speed and
rank standards. This is a plan for the simulator only. It changes no bot decision and tunes nothing; tuning on the
fixed simulator comes after, each change with its own pass rule.

## The gap

- R7 calibration (11-22): live Stamina and Guts run about 10-20 % above the simulator from turn 24; Guts was still
  about 25 % under after the Power fix.
- The owner's decks carry two friend cards with outings: `[Planned Perfection] Riko Kashimoto` and
  `[From the Ground Up] Light Hello` (`config/sim_live_deck.txt`, `data/trainee_decks.json`).
- What the simulator does today (`umabot/sim/career.py`):
  - `recreation` draws from the generic `M.RECREATION` table (energy and mood only). No friend outing exists.
  - Friend cards give stats only through the generic support event (`_support_event`), on a stat drawn from the
    card's own event shares (`Card.event_stats`, `sim/data.card_event_stats`). That event's strength is UmaAi's flat
    `EVENT_STRENGTH`, not the outing's.
  - Light Hello is otherwise used for the Grand Concert token event (45 %) and her 30 % energy cut.
- What the game does (data/events.json, GameTora Global; `docs/reference/master-mdb-findings.md` C-15/C-17):
  - Light Hello: `outing_max = 5` (R and SSR). Her outing chain is 5 story events (809008005-008, then 830052001
    "At Rainbow Cove", SSR only); the effects in events.json include Speed + Guts 15-20 each plus 20-30 SP
    ("Dawn Under the Waning Moon", "Until It Shines in Full").
  - Riko: her outing-shaped events give energy 20-25, mood +1 and Stamina/Guts 5-15 ("Sing from the Heart",
    "A Change of Pace", "Picture Their Joy", "Confused by Kindness"), plus a chain finish of Stamina 15 + Guts 15 +
    20 SP ("A Priceless Connection").
  - Both lean on Stamina and Guts: the stats the simulator is short on.

## Questions to answer from data first (no code)

1. **How often does the live bot go out with them, and when?** From the run DB (a copy): `recreation` decisions per
   career, by turn, and the event titles logged right after (the event flow's decision rows and the Log tab's text).
   The main PC has 12 finished Grand Concert careers on the 11-17 to 11-21 builds; the laptop's careers aren't on
   this PC.
2. **When do the outings unlock?** Light Hello's first outing and Riko's (bond threshold, or a story event). The
   events' order in master.mdb (`single_mode_story_data`, `show_progress_1`) gives the chain order; the unlock rule
   needs the guides or a live frame (the Recreation screen lists the friend). Write what is known and what is a
   guess.
3. **Which choice the bot takes** in each outing event (the event policy's pick), so the simulator applies those
   effects, not an average.
4. **How much of the live-vs-sim Stamina/Guts gap the outings can explain**: sum the outing events' stat effects over
   the live careers' outings, against the gap at turns 24, 48 and 72. If outings explain under a third of it, say so
   and look elsewhere (the other R-5 gaps: race entry fans, the HP model, `RACE_SCORE_SCALE` per group).

## Build (test-first, after the questions)

1. `sim/data.py`: `friend_outings(card)`: the card's outing chain from data/events.json in chain order, each step's
   effects for the bot's chosen option (the event policy's own pick, not a hand-written table).
2. `sim/career.py`: a friend outing on `recreation` when a deck friend card has outings left and unlocked (rule from
   question 2); the chain step's effects through `apply_effects`; the generic table otherwise. Summer stays as it is.
   The bond side effects and the outings' count go in `self.stat` (`n_outing`), and `runner.py` reports it.
3. The simulator's policy adapter (`sim/adapter.py`) must offer `recreation` the way the live bot decides it; if the
   live bot chooses outings by a rule the adapter doesn't mirror, mirror it (no new decision logic).
4. Tests: a deck with Riko gives her chain's effects in order and stops at `outing_max`; a deck without her is
   unchanged turn for turn (same seed, same log): the paired-seed guarantee for every other deck.
5. The Riko test pinned at 0.899 vs 0.9 (`tests/sim/test_calibrate.py`, failing since M10) is master prompt H5's: find
   which side is right there, not here; don't loosen it.

## Check (pass rule written before the run)

- Re-run the R7 calibration (`sim/calibrate.py`) on the newest live careers, before and after. **Pass**: the Stamina
  and Guts ratios (live / sim median) at turns 24, 48 and 72 move toward 1.0 for the decks that carry the cards, the
  other stats don't move away from 1.0 by more than 2 points, and `fit_score` improves. Hold out the newest career
  (not used to set the unlock rule).
- A paired A/B of the old and new simulator on the standard set (`--trainee five --deck own`, 300+ per trainee) only
  to see how far the simulated ratings move; it accepts or rejects nothing, since the policy is the same on both sides.
- Then (separate items, each with its own pass rule): re-run the deck optimiser, since Riko's value changes (the
  master prompt: "fix before dropping her from decks"), and re-check earlier screens that sat near their line.

## Out of scope

- Any policy weight or config change (tuning comes after the simulator is trusted).
- `sim.choice_events` stays off (R7: it fits live worse).
- Grand Masters (`sim/grand_masters.py`) is another lane's.
