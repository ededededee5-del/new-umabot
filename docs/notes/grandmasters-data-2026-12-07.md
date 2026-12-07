---
date: 2026-12-07
type: research
topic: Grandmasters (Phase G1, G2, G5)
---
# Grandmasters: what master.mdb says, what the references say, and what still needs a live career

Phase G of the December master prompt (section 8). Back to [Home](../../Home.md). Simulator comparison:
[sim note](sim-2026-12-07-grandmasters-vs-gc.md). Knowledge base it is checked against:
[02 scenarios](../reference/game-knowledge/02_scenarios.md),
[knowledge base 6.5](../reference/knowledge-base-2026-11-17/UMAMUSUME_BOT_KNOWLEDGE_BASE.md).

## G1: master.mdb (Global, file dated 2026-12-07, read from a copy, read-only)

Exporter: `tools/export_grand_masters.py` → `umabot/policy/scenarios/grand_masters/data/` (scenario, turns,
goddesses, fragments, races, training). The client calls the scenario **venus** (`single_mode_venus_*` tables);
`single_mode_scenario` id 5, `text_data` 237/5 "Grandmasters".

| Fact | master.mdb | Section 8.1 / knowledge base | Verdict |
|---|---|---|---|
| Caps | 1500 / 1400 / 1500 / 1300 / 1300 | same | agree |
| Calendar | turn set 5: camp 37-40, 61-64; turns 73-77 training, 78 the only final race | "final 5 training turns after SWBC"; no URA finals | agree |
| Year-end races | `single_mode_venus_sprace_data`: race groups 50001/2/3 on turns 24/48/72; group 50004 (the final) programmed Jan late, year 4 | GUR / WBC / SWBC late Dec | agree; the first is named **"Growth Race"** in text_data 32, not "GUR" |
| Race courses | each group has 41 programs over 1200-3600 m, turf and dirt | "distance follows the race type raced most" | consistent (the game picks a program) |
| Lv1 training | Spd 10/Pow 3, Sta 8/Gut 6, Sta 4/Pow 9, Spd 2/Pow 3/Gut 9, Spd 2/Wit 8; all +5 SP; energy -19/-20/-20/-20/+5 | same | agree. Grand Concert differs (Speed 8/4, SP 4) |
| Camp (Lv5) training | Spd 14/Pow 5, Sta 12/Gut 8, Sta 6/Pow 13, Spd 3/Pow 4/Gut 13, Spd 4/Wit 12; energy -25/-26/-26/-26/+5 | umasim's Lv5 rows | agree |
| Goddesses | `single_mode_venus_crystal_group`: chara 9040 Darley Arabian, 9041 Godolphin Barb, 9042 Byerley Turk; levels 1-5 | three goddesses, levels 1-5 | agree |
| Training bonus per level | effect type 2: 5 / 8 / 11 / 13 / 15 (each goddess) | 5/8/11/13/15 %, stacking | agree |
| Darley passive | type 7: 10 / 15 / 18 / 20 / 23 | energy discount 10-23 % | agree |
| Barb passive | types 3 and 4: 20 / 25 / 30 / 33 / 35 | hint rate and after-training event +20-35 | agree |
| Byerley passive | type 8: 10 / 15 / 20 / 23 / 25; type 9: 20 / 40 / 60 / 80 / 90 | support event effect +10-25, chain +20-90 | agree (UmaAi has 50 at Lv3 for the chain: master.mdb says 60) |
| Darley absorb (group 401) | type 12; type 13 (10, 50); type 13 (20, 5); type 14 (6, 35) | +50 energy, Great mood, facilities above Lv5, +35 % race | consistent: (10, 50) = energy +50, (6, 35) = race +35 %; type 12 and (20, 5) inferred as mood and facility level (**inferred**) |
| Barb absorb (411) | type 3 10000, type 4 10000, type 10 (5, 20, 0, 1) | every card hints, plus stats and SP | consistent: hint and event at 100 %; (5, 20) inferred as +5 stats / +20 SP per card (**inferred**; umasim's per-card set is 6/2 stats + 20 SP) |
| Byerley absorb (421) | type 11 | every card trains as friendship | consistent (**inferred** name) |
| Fragments | `single_mode_venus_spirit_group`: 18, goddess x (5 stats + SP, SP = target 30); spirit ids 1-6, 9-14, 17-22 | 3 colours x 6 types | agree |
| Fragment bonus | each fragment's 5 effect groups give +1, +2, +3, +2, +3 of its type (groups x1, x2, x4, x3, x5) | +1 a fragment, crystal +2 same / +3 mixed | consistent: slot 1 the fragment, 2/4 a same-colour crystal (+2), 3/5 a mixed one (+3) (**inferred**) |
| Unused groups 71-75 | type 4 (after-training event) 10 / 15 / 20 / 20 / 25 | nothing in 8.1 | unknown: not referenced by any spirit or crystal row |
| Training plates | `single_mode_venus_training_plate`: 1-5, 6-19, 20+ | nothing | unknown (a display tier, maybe facility points) |
| Year-end race stat rewards | not in master.mdb (the reward sets are account items) | +10/15/20 all, +50/60/70 SP; final +20/+80 | **not checkable** from the data |
| Facility points (12/24/36/48) | not in master.mdb | 2 a training, 1 a matching fragment, 8/4 a year-end race | **not checkable**; UmaAi agrees, umasim uses 5/3/20-60 over 30-point levels |
| Fragment chances | not in master.mdb | doubles on friendship, objective races | **not checkable**; references below |

## G2: reference code (read through GitHub, nothing cloned or run)

`C:\Users\edede\uma_ref` is gone since the 2026-11-24 wipe, so no guard review was needed (nothing was run). Read:

- **mee1080/umasim** @ 38c8759 (AGPL-3.0), `core/src/commonMain/kotlin/io/github/mee1080/umasim/scenario/gm/`
  (GmCalculator, GmStatus, GmStore) and `ai/GmActionSelector.kt`.
- **hzyhhzy/UmaAi** branch `grandMasters` @ 1125dc16 (no licence file on that branch), Game.cpp, GameConstants.cpp.
- **KevinPoteau/UmaGrandMaster** @ b405177 (JS, adapted from UmaAi): no numbers of its own.
- **UmamusumeResponseAnalyzer** @ bfcc761, `Gallop/SingleModeVenus*.cs`: the JP packet schema (G5).

What the simulator takes from them (source comments in `umabot/sim/grand_masters.py`): the double chances (friendship
100 %, Wit 45 % umasim / 40 % UmaAi, rest/outing/optional race 20 %, forced race always 2, never at 7 slots), the
fragment type odds (own stats 0.8), the per-turn colour shuffle (umasim; UmaAi rolls each), the tree bonus applied
before the multiplier, UmaAi's facility points and goddess extras at the year-end races. Where they disagree (Darley's
mood, facility points, the final's reward, Byerley's Lv3 chain) the note in the simulator says which one it uses.
Their planners: umasim absorbs at once except Red held for the turn-24 race, colour priority Blue > Yellow > Red;
UmaAi searches with a neural net. The bot's absorb rule (plugin `policy.py`) is the knowledge base's 6.5 rule.

## G5: packets

No `runs/*/packets.jsonl` is newer than 2026-12-01 (59 recordings, all Grand Concert). `umabot/device/packets/venus.py`
reads the JP schema's `venus_data_set` (goddess levels, the tree's slots, each training's fragment and double, the
active absorb turn) with stop-when-unsure checks, tested on a block built from the schema. It is not wired in.
Needed before it is: one supervised Grandmasters career with `umabot packets listen` running (owner's yes), then
check that Global uses the same names, that `spirit_num` is the slot (1-8, crystals above) and `is_boost` the double,
and map `command_info_array` gains against the screen.

## What only a live career can settle

The year-end and final rewards on Global, facility points per action, fragment colour rules, Darley's mood effect,
whether a trainee goal on turn 24/48/72 still counts, how the year-end race appears on the turn screen, and every
screen in the plugin's `unverified_screens`.
