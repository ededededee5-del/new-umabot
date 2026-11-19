# Grand Concert career simulator (`umabot/sim/`)

Careers cost TP and a day of wall time each, so the policy can't be tuned on live runs. The simulator plays seeded
Grand Concert careers offline with the **new bot's own decision code** so configs can be compared without the game.

Ported from the owner's old UmaBot (`C:\Users\edede\uma_ref\own\umabot` @ 68f5fb9: `uma_bot/sim/`, `docs/simulator.md`,
`docs/simulator_gc.md`, `tests/test_sim.py`; the owner's own code). The old repo's
`docs/game_knowledge/reference/umasim/*.kt` is AGPL and was not used (the old model's numbers quote it only through
the old docs). It is a model, not the game: compare configs on the same seeds (relative), don't read its numbers as
a prediction of one live career. Every number has a source or is marked **ASSUMPTION** in the code.

## Usage

```
umabot sim --trainee "Gilded Shrine" --careers 200 --seed 1                     # summary
umabot sim --trainee "Gilded Shrine" --careers 200 --set scorer.fail_cost=12      # an override
umabot sim --trainee "Gilded Shrine" --config a.yaml --compare-config b.yaml      # paired compare, same seeds
umabot sim --trainee "Gilded Shrine" --compare-no-skills                          # with vs without skill buying
umabot sim --trainee "Gilded Shrine" --deck "30107:2;30101:0;30016:1;30111:0;30066:3;30052:4" --json out.json
python tools/export_sim_data.py                                                    # refresh data/sim from master.mdb
```

A config is `umabot/policy/scenarios/grand_concert/config.yaml` with overrides: a YAML file of any subset of its
sections, plus `--set key=value` (dotted). Keys under `sim.` set the simulator (`sim.race_scale`, `sim.gc_hello_rate`,
`sim.gc_guest_limit`, `sim.alarm_clocks`, `sim.inherit_stats`, `sim.gain_scale`). `--deck plan|budget` takes the trainee
plan's deck at `--lb`; or six `id-or-name[:lb]` separated by `;`. The summary: rating mean / p10 / p50 / p90 (and its
parts: stat score, unique level, skills), S and S+ shares, ranks, goal completion and which goals failed, stats, skill
points left, fans, actions, and the policy rules that fired per career. Compare prints B - A on the shared seeds with
its standard error.

## Layout

| file | what |
|---|---|
| `umabot/sim/mechanics.py` | formulas and constants, each with its source (old `mechanics.py` + the `knowledge.py` numbers it used) |
| `umabot/sim/deck.py` | support cards from master.mdb effect tables at a limit break (old `deck.py`) |
| `umabot/sim/data.py` | loads the new repo's data (below) |
| `umabot/sim/grand_concert.py` | tokens, songs, techniques, concerts (old `grand_concert.py` on the plugin's GCFacts) |
| `umabot/sim/career.py` | `Career`: turn-by-turn state, seeded RNG, `step(action)`, `result()` (old `career.py`, GC only) |
| `umabot/sim/adapter.py` | sim state -> the live reads; `PolicyPlayer` plays a career with the new policy |
| `umabot/sim/runner.py` | batch runs, configs, summaries, paired compare (old `runner.py`) |
| `tools/export_sim_data.py` | master.mdb (read-only copy) -> `data/sim/*.json` |
| `tests/sim/test_sim.py` | determinism, caps, bounds, formulas, data, adapter round trips, CLI |

## Data

New repo data first; nothing was copied from the old repo's `data/`.

| what | source |
|---|---|
| training gains, failure constants | `docs/reference/game-knowledge/data/training_tables_umasim_JP.csv`, Grand Concert rows (master.mdb values; findings section 2 agrees) |
| songs, techniques, costs, turns, concerts, caps, cadence, fan milestones | `umabot/policy/scenarios/grand_concert/data` (`GCFacts`) |
| trainee aptitudes, style, goals, skills to buy / skip, recommended decks | `data/trainee_plans.json` |
| growth bonus | `data/roster.json` |
| base stats by stars | `data/sim/trainees.json` (master.mdb `card_rarity_data`) |
| support cards (effects by level, unique effect, hint skills) | `data/sim/support_cards.json` (master.mdb `support_card_*`, `single_mode_hint_gain`) |
| race calendar, grades, courses, fans by placing | `data/sim/races.json` (master.mdb `single_mode_program`, `single_mode_fan_count`) |
| rating table, rank thresholds, skill grades | `umabot/policy/value/rating.py`, `umabot/data/skills.py` |

## How the policy plays (`adapter.PolicyPlayer`)

The live deciders get perfect reads in the live flows' order (see the adapter's docstring): race day runs the goal race;
the turn screen opens Lessons when `lessons_due` (the live function) and learns `lesson_pick`'s cards; opens the skill
list when `skills_due` and buys `plan_skills`' set; runs the fan check (`GoalPlanner.needs_fan_check`, `fan_choice`);
then `GrandConcert.gates`, else the five `FacilityRead`s and `TurnDecider.decide`. Choice events go to `EventChooser`.
Before each concert and at the career's end Lessons open again; at the end the skill list opens once.

The simulator decides by itself: the goal race on its day (the race day screen offers nothing else), alarm-clock retries
(none: the new bot has no retry, so a lost goal race ends the career), support events (UmaAi's generic event, no
choice), race outcomes and every random roll.

## Model and assumptions (changes from the old model in bold)

- Start: base stats by the plan's stars plus the deck's initial stats; energy 100; mood normal; **ASSUMPTION** 120
  skill points. Caps are Grand Concert's (Speed 1600, Stamina 1300, Power 1300, Guts 1500, Wit 1300). Past 1200 a gain
  counts half (stored doubled, UmaAi's convention). Inheritance on turns 31 and 55: **ASSUMPTION** +28 Speed and
  Stamina, +8 the rest (`sim.inherit_stats`). Spark cap raises are not modelled.
- Cards on facilities, hints, training value, energy, bonds, failure % and failure outcomes: UmaAi / umasim, as the old
  model (see `mechanics.py`). **The training table is Grand Concert's** (lower than URA's). Facility level = 1 + attempts
  / 4 (failures count, old GC model), level 5 in camp.
- **Support card effects** come from master.mdb by type id (**ASSUMPTION** the id -> effect mapping, checked on two
  cards) at the card's max level for its limit break (SSR 30 + 5 x LB; **ASSUMPTION** values between the table's levels
  are interpolated). Conditional unique effects (types 101+) are not modelled.
- Grand Concert: tokens by the archived umasim participant multipliers and primary/second colour odds; caps 200 +50 per
  concert; Light Hello's +20 at 45%; guests (headcount only) 2 + 2 per period up to 8. **Songs, their costs and their
  mastery are master.mdb's** (instant "Speed +22", or "+2 on every later Speed training"); concert bonuses activate at
  the next concert (chain-event bonus not simulated). Techniques by the old LiveStore slot weights, named and priced as
  master.mdb's Basics / Intermediate / Advanced, energy and Group Lesson techniques. Concerts: Great Success at 3 songs
  (free songs count) +10 all stats, else +3; 25 SP per song and 5 per technique; fans per period.
- **Hints are skill hint levels**: a fired hint adds 1 + the card's Hint Levels to one skill that card can teach
  (master.mdb `single_mode_hint_gain`); a Group Lesson adds 1 to a deck card's skill. The skill list sells hinted skills
  at the hint discount (10 / 20 / 30 / 35 / 40%). Skills from events, awakening levels and parents are not modelled, so
  the list is shorter than the game's and points are left over.
- **Rating is the game's**: stat score (shown stats) + unique level x 170 (3 stars and up) + owned skills (grade x
  aptitude multiplier, the best per group; the plan's innate skills count from the start). **Unspent skill points count
  nothing**; `rating_proxy` adds the old model's 2 per point. **Unique level** = stars, +1 at each fan milestone (60k by
  turn 51; 70k and Director Akikawa green by 55; 120k by 71), at most 6.
- Races: auto-derby's score model with the old **ASSUMPTION** scale 1.8 (calibrated on URA careers) and the live policy's
  career Stamina need (`goal_ready.CAREER_STAMINA_NEED`). **Fans are master.mdb's by placing** (x (1 + fan bonus)).
  Optional races are on the list only outside camp, Maiden only before the first win.
- Goals: the plan's single-race and fan goals (other goals are listed but not checked), plus the three finale races,
  **ASSUMPTION** each must be won. A goal race needs its entry fans and (after the debut) a win. Failing a goal ends the
  career; the end Lessons and skill visit still happen (the game shows Career complete).
- Events: UmaAi's random events and generic support event; New Year's (turn 25) and the Shrine visit (49) are choice
  events for the policy; the raffle on 50.

## Calibration (2026-11-14 live career)

Live: [Gilded Shrine to Glory] Kitasan Black, B+ 9,560 (stat score 8,049, residual 1,511), Speed 727, Stamina 1,079,
Power 298, Guts 710, Wit 619, no skills bought, Great Success (4 songs), 400,997 fans, all goals. The live deck is not
recorded, so the plan's decks bracket it (200 careers, seeds 1-200, current policy):

| deck | skills | rating p50 (mean) | stat score p50 | completed | median stats of completed careers (Spd/Sta/Pow/Gut/Wit) |
|---|---|---|---|---|---|
| plan main, LB4 | off | 11,914 (11,228) | 10,408 | 86% | 1173 / 942 / 590 / 682 / 828 |
| plan main, LB4 | on | 13,164 (12,473) | 10,408 | 86% | same |
| plan main, LB0 | off | 3,840 (4,225) | 2,724 | 4% | 852 / 905 / 592 / 638 / 729 |
| plan budget, LB2 | off | 4,721 (7,140) | 3,605 | 40% | 972 / 981 / 577 / 712 / 751 |

The unique + innate part with no skills (the median: unique level 5 = 850, plus the innate skills 606: 1,456) is close
to the live residual 1,511. Everything else is off: with a strong deck the stats are higher than live and spread differently
(live Power 298 came from a policy change merged mid-career); with weaker decks the model fails the 3000 m Kikuka Sho
and the Classic Arima far more than the live career did, which points at the race model (URA-calibrated scale, career
Stamina need) more than at the policy. Use the simulator for paired comparisons; calibrate it (deck, race scale,
gain scale) against logged live careers before trusting absolute numbers.

## Limits

- Grand Concert only; one trainee checked in depth. Perfect reads (reader errors not simulated).
- No uma story or support-card choice events, hidden events, chain events or Light Hello outings; generic events only.
- The skill list holds hinted skills only; no awakening, event or parent skills; no Fast Learner.
- Race luck and the race scale are guesses; re-check a result at another `sim.race_scale` before trusting it.
- Same seeds reproduce a career, but once two configs choose differently they draw different rolls: the paired
  difference is mostly, not only, the policy.

Skill gains come from the vendored uma-skill-tools: [our notes on that copy](../tools/sim/uma-skill-tools/UMABOT.md).
