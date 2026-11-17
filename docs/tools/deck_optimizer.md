# Deck optimiser (`tools/deck_optimizer.py`)

Searches six-card Grand Concert decks built from the owner's own support cards for one trainee and ranks them by
simulated career rating. Offline only: it plays `umabot.sim` careers, never the game.

## Running it

```bash
PYTHONPATH=. python tools/deck_optimizer.py --trainee "Gilded Shrine" --careers 300 --jobs 2 --top 5 --json out.json
```

| option | default | meaning |
|---|---|---|
| `--trainee` | (required) | trainee card, a unique part of the name (`"Hot☆Summer"`, `"MB-19890425"`) |
| `--careers` | 200 | careers per finalist; the screening rungs start lower (successive halving) |
| `--seeds` / `--seed` | 1 | first seed of the shared seed list (every deck plays the same seeds) |
| `--jobs` | 1 | simulator processes; at most 2 on the shared PC |
| `--top` | 5 | decks to print (the live deck is always printed too) |
| `--decks` | 32 | heuristic candidates that go to the simulator |
| `--pool` | 14 | owned cards the search may use (more when the per-type picks and the live deck's cards need it) |
| `--swap-rounds` | 2 | greedy one-card-swap rounds after the halving |
| `--borrow` | the plan's borrow | Friends-slot candidates `name-or-id:lb[@level]`, repeatable |
| `--live-deck` | `live` | the deck to compare with: `live` (`config/sim_live_deck.txt`), a deck spec, or `none` |
| `--owned` | `data/owned_supports.json` | the owner's support cards |
| `--json` | none | write the report (pool, candidates, every printed deck with its scores) |

The printed `line` of a deck (in `--json`) is in `umabot sim --deck` form, so a result can be re-checked with
`umabot sim --trainee ... --deck "<line>" --careers 500`.

## What it does

1. **Cards and rules.** A deck is five owned cards at the limit break and level the owner has, plus the Friends slot's
   borrowed card (the plan's borrow, Light Hello LB4 at level 50, for every main trainee). No character twice, no card
   of the trainee's own character (the game's rules; `umabot.sim.data.deck_from` refuses them too). Levels come from
   `data/owned_supports.json`; where `config/sim_live_deck.txt` records a higher level for the same card (Riko 35 and
   Daiwa 35, levelled the evening after the card list was read) the newer one wins.
2. **Heuristic pre-filter.** Each card gets a rough score from its effects at its real level: training effects
   (friendship, training effectiveness, mood, specialty) weighted by the plan's target for the card's stat, stat
   bonuses and starting stats weighted the same way, and the support effects (failure protection, energy cut, race
   bonus, hints ...). The pool is the live deck's cards, the best two more of each type (only cards at half their level cap or more,
   so the owner's many level-1 cards don't crowd out the levelled ones), then the best others. Every legal
   five-card combination from the pool is scored by the card scores minus a type-balance penalty (no card of the plan's
   first priority stat, more than three of one stat type, more than two friend cards); the best `--decks` and the live
   deck go to the simulator.
3. **Successive halving on paired seeds.** All candidates play the same first seeds; the better half plays twice as
   many, and so on until `--top` decks are left, which play all `--careers` seeds. Results are cached per (deck, seed),
   so a deck that goes on only plays the new seeds.
4. **Greedy swaps.** From the winner, every one-card swap from the pool (and every other borrow) is screened the same
   way; the best swap is kept when its paired rating difference to the current deck is above one standard error.
5. **Fresh-seed verification.** The finalists and the live deck play again on fresh seeds (`seed + 100000` on): the
   screening seeds flatter whichever deck won on them. The ranking, the standard errors and the paired difference to the
   live deck are all from the fresh seeds.

Rating is the simulator's career rating (stat score + unique + skills), goal failures included. "Completed" is the
share of careers that reached the end; "goal failures" the share that failed a goal race.

## Results (2026-11-17, `--careers 300 --jobs 2`, other options default)

Commit bde5de4. Ratings are the mean of 300 careers on the fresh seeds 100001-100300 (± 1 s.e.); "vs live" is
the paired difference on those seeds. The full reports (pool, every printed deck, mean stats) are in
`docs/tools/deck_optimizer_runs/`. About 6,000-7,500 careers per trainee, 25-30 minutes at 2 processes on the cloud
box. Every deck uses the borrowed Light Hello LB4@50.

The live deck (`config/sim_live_deck.txt`): Riko Kashimoto LB1@35, Biko Pegasus LB1@35, Mayano Top Gun SR LB1@30,
Satono Diamond LB2@40, Daiwa Scarlet SR LB2@35, borrow Light Hello.

| trainee | best deck found (five owned cards) | rating | completed | live deck | vs live |
|---|---|---|---|---|---|
| [Gilded Shrine to Glory] Kitasan Black | Biko Pegasus, Vodka SR LB3@40, Narita Top Road LB2@40, Daiwa Scarlet, Agnes Tachyon SR LB2@35 | 15,049 ± 78 | 99% | 14,063 ± 50 | +986 ± 92 |
| [Hot☆Summer Night] Maruzensky | Biko Pegasus, Vodka, Kitasan Black LB0@30, Gold City LB0@30, Daiwa Scarlet | 16,946 ± 60 | 100% | 15,014 ± 49 | +1,932 ± 80 |
| [MB-19890425] Mihono Bourbon | Biko Pegasus, Kitasan Black, Daiwa Scarlet, Agnes Tachyon, Mayano Top Gun | 15,162 ± 65 | 100% | 13,219 ± 78 (98%) | +1,943 ± 101 |

What it says:
- **The same two cards leave every best deck: Riko Kashimoto and Satono Diamond.** Of the 15 printed decks (top
  five per trainee) Satono Diamond is in one (Kitasan #2: 15,042 ± 59), Riko in none. Riko is a friend card; the
  simulator plays none of her events or outings (see Caveats), so part of this is the model and not the card.
- **Speed cards come in:** Vodka SR LB3 (in 13 of the 15 printed decks), Kitasan Black SSR for the two trainees who
  may use her, Narita Top Road for Kitasan Black, Gold City for Maruzensky. The best decks hold three speed cards
  and one or two wit cards (Daiwa Scarlet in 13 of 15, Agnes Tachyon SR in 9); the best deck's mean Speed ends 80-120
  higher than the live deck's.
- For Kitasan Black the top four are within 130 of each other (about 1.5 s.e.): any of them is a fair pick in the
  sim. For Maruzensky the top three are within 180 and all contain Vodka, Biko and Daiwa. For Bourbon the first
  deck is 260 ahead of the second; it keeps Mayano Top Gun (mean Stamina 798 against 710-750 for the others).
- The live deck completes every Kitasan and Maruzensky career and 98% of Bourbon's; the best decks are no worse.

Before acting on it: change one card at a time live (Riko out first, which all three trainees agree on; Vodka or, for
Maruzensky and Bourbon, Kitasan Black SSR in) and compare the careers in the run DB with `umabot sim-calibrate`.

The first run of the day (before bde5de4) kept level-1 guts and friend cards in the pool for type coverage and so never
tried Gold City or Nishino Flower (nor Narita Top Road for Maruzensky and Bourbon). Its Kitasan and Bourbon winners were
the same; Maruzensky's best was 16,768 without Gold City, against 16,946 with it.

## Caveats

- **The simulator is a proxy.** It is calibrated on few live careers (`docs/simulator.md`): its absolute ratings
  are higher than live and the stat spread differs. Use the ranking and the paired differences, not the numbers, and
  confirm a deck change on live careers before keeping it.
- **Power runs high in the sim** compared with live careers, so cards that feed Power (and decks that lean on Power
  training) may look better here than they are. The best decks also end with more Power than the live deck (Kitasan
  Black 701 against 612, Maruzensky 752 against 652), so part of their lead may be this bias.
- Card events, hidden events, chain events and Light Hello's outings are not simulated: friend cards (Riko, Light
  Hello) and cards with strong event chains are undervalued, cards whose value is all in training effects are not.
- The best decks trade Stamina for Speed (Kitasan Black, a Long runner: mean Stamina 536 against 597 with the live
  deck). The score is a career rating, not a race result, and the sim's race model is a URA-calibrated
  guess, so it may under-price Stamina for Long trainees.
- Perfect reads, the default Grand Concert policy config, and the URA-calibrated race model; a deck that wins only by
  surviving goal races in the sim should be re-checked at another `sim.race_scale`.
- The heuristic pre-filter can drop a card the sim would like; raise `--pool` / `--decks` to search wider. The greedy
  swap step only moves one card at a time.

## Rerun on the corrected simulator (2026-11-17, `claude/sim-power`)

Support events no longer inflate Power. Reports: `deck_optimizer_runs/2026-11-17-corrected-sim-*.txt`. The best decks
still beat the live deck by +1,340 ± 97 (Kitasan Black), +2,052 ± 87 (Maruzensky) and +2,006 ± 134 (Mihono Bourbon),
and every top deck adds Vodka [An Annoying Supervisor] LB3.

One card at a time: replacing only Satono Diamond with Vodka in the live deck (seeds 11001-11300, 300 careers each):
Kitasan Black +671 ± 93 (goal failures 6 -> 0), Maruzensky +694 ± 76 (1 -> 0), Mihono Bourbon +1,001 ± 122
(12 -> 1). Riko Kashimoto stays: her outings aren't fully modelled, so the sim undervalues her.
