# Logic survey 01: the per-turn training decision

Date: 2026-11-12. Scope: how other bots choose each turn between the 5 trainings, Rest, Recreation (outing), Infirmary, and racing for stats. Input to design doc §5.5 (`docs/superpowers/specs/2026-11-12-umabot-design.md`).

## How this was done

- **Read-only.** Every repo under `C:\Users\edede\uma_ref\A` was only read (grep, cat, Read). Nothing was executed, imported, built or changed.
- **Clone detection.** I wrote a small script in the scratchpad, outside `uma_ref`. It hashed every source line longer than 30 characters in every repo and reported pairs where more than 25% of the smaller repo's lines also appear in the other. READMEs and diffs of the policy files confirmed the result.
- **Sub-surveys.** Six read-only sub-surveys did the deep reads. I spot-checked these constants against the source myself, and they matched:
  - AkiraVD: 0.04, 0.35/50 headroom, 0.08/0.01 energy, 0.3/0.15 margins, soft cap.
  - steve1316: the EV gate 2.0/10 and ratio buckets.
  - lhceist41: `GC_POINT_BOOST_PER_POINT = 0.04` and `PURCHASED_SONG_TARGETS`.
  - auto-derby: the speed curve and the `success_rate`/`fail_penalty` form.
  - BlazeUma: the EV line, energy bands and `FailureLoss`.
  - MQA: `rest_ceiling` 54 and the Grand Live constants.
  - Umaplay: `ENERGY_TO_IGNORE_FAILURE = 45`.
  - samsulpanjul: the `min_scores` bug line.
- **Line numbers** in every other quote come from the sub-surveys and were not each re-checked. Treat them as "near this line".
- **Fact and opinion.** Facts are what the code does. Anything marked **Opinion** is my judgement.

Path prefixes used below:

| Prefix | Path |
|---|---|
| `AK\` | `C:\Users\edede\uma_ref\A\AkiraVD__uma-autoplay\` |
| `SP\` | `C:\Users\edede\uma_ref\A\samsulpanjul__umamusume-auto-train\` |
| `ST\` | `C:\Users\edede\uma_ref\A\steve1316__uma-android-automation\android\app\src\main\java\com\steve1316\uma_android_automation\` |
| `STS\` | `C:\Users\edede\uma_ref\A\steve1316__uma-android-automation\android\scoring-shared\src\commonMain\kotlin\com\steve1316\uma_scoring\` |
| `LH\` | `C:\Users\edede\uma_ref\A\lhceist41__uma-auto-plus\android\app\src\main\java\com\steve1316\uma_android_automation\` |
| `ND\` | `C:\Users\edede\uma_ref\A\NateScarlet__auto-derby\auto_derby\` |
| `UP\` | `C:\Users\edede\uma_ref\A\Magody__Umaplay\` |
| `UAT\` | `C:\Users\edede\uma_ref\A\shiokaze__UmamusumeAutoTrainer\` |
| `MQ\` | `C:\Users\edede\uma_ref\A\Mcqueenkel__MQA\` |
| `BZ\` | `C:\Users\edede\uma_ref\A\blaze280599__BlazeUma\src\` |
| `S2\` | `C:\Users\edede\uma_ref\A\ericsliu__st-2\` |
| `UM\` | `C:\Users\edede\uma_ref\A\Kisegami__Uma-Musume-Auto-Train\` |

---

## 1. Clone families (FACT)

The percentage is the share of the smaller repo's long source lines that also appear in the other repo.

| Family / engine | Root | Clones and forks (overlap) | Count as |
|---|---|---|---|
| **samsulpanjul** | samsulpanjul/umamusume-auto-train | frnzwill21/UAT-Lifecycle-Remaster (89%, older samsul despite the name). The old v1 lineage: Kisegami/umamusume-auto-train, shimakazevn (96% with Kisegami), tychesama, isaiah-solo, shiro102, William9469. Asinius (README: "fork of an early iteration of samsulpanjul"). giyuer, Starscream-14 (macros, no training logic). | 1 engine (old v1 and current v2 differ) |
| **AkiraVD** | AkiraVD/uma-autoplay | README: "started as a fork of samsulpanjul". The 62% overlap with Asinius is shared samsul code; they are siblings, and neither derives from the other. | **separate engine**: the decision layer was mostly rewritten |
| **steve1316** | steve1316/uma-android-automation | lhceist41/uma-auto-plus: same package names, 38% of steve's lines, forked from an **older** steve, then heavily extended (Grand Concert). | 2 engines (lhceist41 is counted for its additions) |
| **auto-derby** | NateScarlet/auto-derby | Akegarasu/ok-derby (81%; older fork plus web UI) | 1 engine |
| **Umaplay** | Magody/Umaplay | ivanbarreto/Umaplay (100%; training files byte-identical; adds only a running-style schedule) | 1 engine |
| **UAT (shiokaze)** | shiokaze/UmamusumeAutoTrainer (CN) | cangwulu/UmamusumeAutoTrainer (99%), cangwulu/UmamusumeAutoBreeding (97–98%), Ceilopty (79%), BrayAlter/UAT-Global-Server (84%), TomerGamerTV/UAT-Global-Server (84% with BrayAlter; scorer rewritten), mrhorseshoe/Uma-IT (README says it descends from UAT-Global-Server; it only loops Independent Training) | 2 engines: shiokaze and TomerGamerTV's rewrite |
| **Sweepy (headless, API-fed)** | built from TomerGamerTV via loki-cmyk and KimochiDesu (58–72% overlap with UAT/Tomer) | SweepTosher, Symbioticresonation (100% SweepTosher), LaughingMuffin (99%), disreconnected (97%), NhuNTD/Icarus (86%), Mcqueenkel/MQA (88%; the most evolved) | 1 family, with MQA read deepest |
| **BlazeUma** | blaze280599/BlazeUma (C#) | none | separate engine |
| **st-2** | ericsliu/st-2 | none | separate engine |
| **UMAT** | Kisegami/Uma-Musume-Auto-Train | shares 33% with isaiah-solo: an isaiah-style scorer extended per scenario | small separate engine |
| CharlinChen/Uma_AutoTrain | – | ingker1/Uma-AutoRaise (53%, "modified from CharlinChen") | minor |

These have **no training logic**:
- JiYeYaoGuang/MAA-Pretty-Derby is the unmodified *MaaPracticeBoilerplate* template. `agent/my_action.py` only prints `"my_action_111 is running!"`, and `assets/resource/pipeline/my_task.json` is 240 bytes of placeholders.
- ntduc4/umaAI is an empty Go skeleton. Its `main.go` prints "Not implemented anything yet".
- The rest have no training logic either: Linxiren (it relays an external UmaAi engine's output), mrhorseshoe, PongPagong BatiBot, xuzi1023, LabronFox (LLM prompt agent), ChenHuanOwO, ksks2012, sheng1124, Tkay14041, Why-cn, EggsArntMeme, kinecat413112.

These have only trivial rules: fedkwan, zhixuan45, skkwowee, cloddity, tidnaaB.

**Input model matters for porting (FACT):**
- **Read the screen like ours:** AkiraVD, samsulpanjul, steve1316, lhceist41, Umaplay, auto-derby, UAT, st-2 (OCR, plus an optional packet path), UMAT (OCR, or the local `uma_viewer` API at `localhost:8123`, `UM\utils\integrations\umat_api.py:4`).
- **Do not read the screen:**
  - The sweepy line, including MQA and Icarus, reads **exact server JSON** from the game API (SweepTosher `uma_api/client.py`; MQA CLAUDE.md: "talks directly to the live Cygames game API").
  - **BlazeUma reads game memory and injects a DLL.**

  Their inputs (exact bond values, failure rate, gains) are richer than what we can OCR, so their constants assume perfect data. We take ideas and constants only, never their input layers.

---

## 2. Engines

### E1. AkiraVD/uma-autoplay

| | |
|---|---|
| Language | Python |
| Licence | MIT |
| Platform | Steam Global (Linux) |
| Scenarios | URA, Unity Cup, **Grand Concert**; Trackblazer parked in `AK\core\parked\` |

**Turn loop** (`AK\core\execute.py`, `career_lobby()`, around line 1462), in this order:
1. Energy is read.
2. **Infirmary** only if `max_energy - energy >= skip_infirmary_unless_missing_energy` (default 20). It first peeks at the board, and postpones if an Extreme Spirit Burst or Duel! badge is up (2468–2486; `peek_for_opportunity` 375–395).
3. Mood, turn, year and goal are read.
4. **Grand Concert Lessons visit** (2510–2548). If an Energy technique was bought, the board is re-scanned.
5. Race Day.
6. Mood below `minimum_mood` (or `minimum_mood_junior_year`) leads to Recreation. If the infirmary was skipped and debuff severity is above 1, it goes to the infirmary instead. The severity table is `AK\core\state.py:1548`.
7. Scheduled race, but not in Jul/Aug or Pre-Debut.
8. Goal race.
9. Board scan, then `do_something()`, then `should_recreate()`, then train, a deferred infirmary visit, or Rest.

**`do_something()`** (`AK\core\logic.py:1422–1608`) works in order:
1. `filter_by_stat_caps` (675–712) drops a stat at or above `min(config cap, on-screen cap)` (fallback 1200). It keeps the facility if it has a Duel! badge or is the only payer of an urgent Grand Concert performance type.
2. `duel_action` (URA).
3. `gold_push_action` (Grand Concert, Senior H2, fewer than 18 songs).
4. `camp_action`.
5. `summer_prep_action`.
6. `gamble_action`.
7. In Junior, `focus_max_friendships`, falling back to `most_support_card` if the best score is ≤ 1.3. In other years, `rainbow_training`, falling back to `most_support_card`.
8. If the result is Rest, three rescues are tried: an Extreme burst, a safe Wit in camp, then `final_stretch_action` (last 5 turns).
9. `rest_beats_training` can still convert the chosen training into a Rest.

**Scoring terms (verbatim):**
- **Priority multiplier:** `multiplier = 1 + state.PRIORITY_EFFECTS_LIST[get_stat_priority(x[0])] * priority_weight` (108).
  - `PRIORITY_WEIGHTS_LIST={"HEAVY": 0.75,"MEDIUM": 0.5,"LIGHT": 0.25,"NONE": 0}` (91–96).
  - Defaults: `priority_weights [1.25,1.25,1,0,-1]`, `priority_weight "LIGHT"` (`AK\config.template.json:12–23`).
- **`training_score`** (99–129):
  - `base = total_supports`, plus 0.5 per non-max friend, plus 0.5 if there is a hint.
  - `total = base*multiplier*headroom_factor + unity_bonus + gain_score + performance_bonus + wit_energy_bonus`.
- **`rainbow_training`** (606–673):
  - A rainbow is an own-type card at yellow or max.
  - `rainbow_points = total_rainbow_friends + total_supports`, plus 0.5 each for a hint, a non-max friend, and any rainbow. Then the same multipliers and additive terms as above.
  - A facility qualifies only if `failure <= MAX_FAILURE` (or it has an Extreme burst) **and** `rainbow_points >= 2`.
- **Junior friendship:** `green + blue*1.01 + gray*1.02`. Hint bonus `{ "gray": 0.612, "blue": 0.606, "green": 0.6 }` (131–166).
- **Gains read from screen** (digit templates, `AK\core\gains.py:119–135`):
  - `STAT_GAIN_POINTS = 0.04` (187).
  - `SKILL_PT_WEIGHT = 0.5` (189).
  - `BURST_GAIN_MULTIPLIER = 1.5`, `BURST_EX_GAIN_MULTIPLIER = 2.0` (193–194).
  - Each gain is clipped to the stat's remaining headroom, then soft-capped, then priority-weighted, then multiplied by 0.04 (`weighted_stat_points` 319–337).
- **Soft cap** (211–215, 296–317):
  - `STAT_SOFT_CAP = 1200`, `SOFT_CAP_GAIN_MULTIPLIER = 2.0`.
  - The comment says: *"The game halves both the gain and the race effect of any stat past this. Measured over 1353 training reads… median 20 below 1200 and 10 at or above it"*.
  - AkiraVD **doubles** the printed part above 1200, to price the training effort. See conflict C1 in §4.
- **Headroom:** `return HEADROOM_FLOOR + (1.0 - HEADROOM_FLOOR) * min(1.0, room / HEADROOM_FULL)` with `HEADROOM_FULL = 50.0`, `HEADROOM_FLOOR = 0.35` (273–295).
- **Energy value** (754–848):
  - `ENERGY_POINTS_EMPTY = 0.08`, `ENERGY_POINTS_FULL = 0.01`, interpolated linearly by how full the bar is. Gains are clipped to the room left in the bar.
  - `REST_ENERGY_ESTIMATE = 50`.
  - Derivation in the comment at 733–753: about 4 points per turn divided by 50 energy.
- **Training energy costs** (`AK\core\training_cost.py:55–72`): read from master.mdb `single_mode_training_effect` target_type 10, with these fallbacks:

  | Scenario | Spd | Sta | Pow | Guts | Wit |
  |---|---|---|---|---|---|
  | URA | −21 | −19 | −20 | −22 | +5 |
  | Unity / Grand Concert | −19 | −20 | −20 | −20 | +5 |
  | Trackblazer | −19 | −17 | −18 | −20 | +5 |

  - `DEFAULT_COST = 21`. Summer camp costs are deliberately not modelled.
  - The on-screen dimmed energy-bar preview overrides the table when it can be read (execute.py:467).
- **Wit energy:** `WIT_RECOVERY_BASE` (+5 from the table), `WIT_RECOVERY_PER_RAINBOW = 4.75` per MAX-bond Wit card (480–508). The comment cites measured +5.1, +9.3/+9.8 and +14.4.
- **Grand Concert:** `performance_bonus = hits * (4.0 if urgent else 0.75) * headroom_factor` (437–478).
  - `hits` is the number of the facility's Performance chips whose type a song is still short of.
  - "Urgent" means the Lessons board is locked, or a gold push is on (execute.py:437–442).
- **Unity Cup** (393–435):
  - `min(spirit*SPIRIT_GAUGE_POINTS, SPIRIT_BURST_POINTS*0.75)`, dropped in the Finale.
  - Burst bonus `burst*2.0 + burst_ex*3.0`. In Senior it is scaled by `min(1, base_score/STRONG_TRAINING_SCORE)`, with `STRONG_TRAINING_SCORE = 2.0`.
  - An Extreme burst counts as 0% failure.

**Rest, Recreation, Infirmary and race:**
- **Defaults** (`AK\config.template.json:19–25`):

  | Key | Default |
  |---|---|
  | `skip_training_energy` | 25 |
  | `never_rest_energy` | 75 |
  | `skip_infirmary_unless_missing_energy` | 20 |
  | `maximum_failure` | 15 |
  | `minimum_mood` | NORMAL |

- **`rest_beats_training`** (884–962): rest wins if `rest_score > value + energy_value(-spend) + REST_MARGIN`, with `REST_MARGIN = 0.3`. It never fires:
  - above never_rest;
  - with an Extreme burst;
  - in or just before camp;
  - at career end;
  - in Junior;
  - for Wit.
- **`should_recreate`** (1086–1145): an outing is taken if `outing_score >= alternative + 0.15`.
  - `outing_score` uses `MOOD_POINTS = 0.35` per step (0.9 below target), `HINT_POINTS = 0.6`, `BOND_POINTS = 0.02` and `CONDITION_CLEAR_POINTS = 3.0` (767–783).
  - Outing effects are predicted from the friend card's event chain (`AK\core\outings.py:418–452`).
- **`gamble_action`** (964–1058):
  - Applies to non-Wit trainings with `MAX_FAILURE < fail <= 60`, at least 2 own rainbows, and at least 45 printed stat points.
  - `ev = value*(100-fail)/100 + energy_value(-spend)` must beat the best safe alternative ×1.25.
  - Its own comment admits it ignores mood loss and injury risk.
- **`summer_prep_action`** (1216–1242): runs within 2 turns of Early Jul, at energy below 70. It takes a burst, else Wit, else rests if `energy + 50*(turns-1) < 70`.
- **`camp_action`** (1277–1305): if `energy - 21 < skip_training_energy`, take a burst or a rainbow Wit.
- **End of career:** `career_ending` covers Senior Dec and the Finale (1312–1336). On those turns any safe training beats resting.
- **Failure-read shortcut:** if the first facility reads below `MAX_FAILURE - 5`, the remaining facilities are assumed to be 0% (execute.py:475–519).
- **No racing for stats.** `planner.py` is advisory only (logged, not acted on; logic.py:1445–1498).

**Screen reads it needs.** Per facility:
- support icons by type, and friendship colour from **one pixel 66 px below each icon** (state.py:527–570);
- hint icons;
- Unity gauge, burst and burst_ex icons;
- printed gains, including skill points;
- the dimmed energy-cost slice of the bar;
- failure %;
- the Duel! badge;
- Grand Concert Performance chips and "N more" badges.

Global state: stats, on-screen caps, energy and max energy, mood, year, turn, goal text, outing chain, status effects.

**Quality (FACT):**
- About 17 test scripts in `AK\tests\` (planner, rainbow, soft_cap, gain_caps, summer_prep, gamble_board, training_cost, extreme_burst, lessons, career_walk and others).
- **Replay backtest:** `AK\tools\career_replay.py` runs recorded careers through the real `do_something`. Fixtures are in `AK\tests\fixtures\careers\`: 2 Grand Concert, 1 URA, 2 Trackblazer. `AK\docs\backtest.md:159–163` reports 98.3% fidelity on a Grand Concert career.
- Constants carry their derivations (careers 6–14).
- Known gaps (`AK\docs\TODO.md:117–135`): the outing weights are "reasoned rather than measured", and `MAX_GAUGE_FRACTION` is arbitrary.

**Opinion.**
- This is the best Python seed for Grand Concert on Steam Global, closest to our setup.
- Weaknesses:
  - Three incompatible score scales (`training_score`, `rainbow_points`, Junior friendship).
  - Module globals (`_stat_headroom`, `state.*`).
  - A fragile one-pixel bond read.
  - The risky "assume 0% after one low read" shortcut.

### E2. samsulpanjul/umamusume-auto-train (v1.3.151)

| | |
|---|---|
| Language | Python |
| Licence | custom `LICENSE_AND_DISCLAIMER.md`: disclaimer only, **no grant to copy or modify** (§7.2) |
| Platform | Steam Global 1920×1080, plus emulator |

**Order** (`SP\core\skeleton.py`, `career_lobby`):
1. Race Day.
2. Mission race (when prioritised).
3. Scheduled race.
4. Mission race.
5. Goal race.
6. Training scan.
7. `strategy.decide`.
8. Fallback through `available_actions`.

**`Strategy.decide`** (`SP\core\strategies.py:27–94`):
- A **date timeline** picks the template: `max_out_friendships` until Classic Early Jun, then `rainbow_training`. Stat-target sets switch at Classic Early Sep and Senior Early Jul (`SP\config.template.json:378–387`).
- Action sequence `["infirmary","training","recreation","rest","race"]`:
  - Infirmary if severity `>= 2`.
  - Recreation if mood is below GOOD (NORMAL in Junior).
  - Fallbacks: `energy > never_rest_energy (70)` drops rest; `< skip_training_energy (40)` means recreation or rest.
  - Summer prep: Early/Late Jun with `energy < 60` rests.
  - `total_gap < 100 and can_mood_increase` means recreation.

**`evaluate_training_alternatives`** (295–407):
- Wit energy: `wit_raw_energy = 5 + 5×explosions + 5×extreme + rainbow_count*4`, capped at headroom.
- Wit is chosen if `wit_energy_value >= 9 and energy_headroom > wit_energy_value and wit_score_ratio < 1.25`.
- In Junior/Classic Dec and Senior Early Jan, with headroom below 25, it avoids Wit because energy is coming soon.

**Scoring** (`SP\core\trainings.py`):
- **Risk filter:** skip a training if `failure > MAX_FAILURE (5) + additional_rainbows*5 + additional_normal*2`. The first support counts for nothing (390–414). Stat caps default to 1150/900/800/600/900 (417–470).
- **`rainbow_training_score`:** `rainbow_points = rainbows*1.25 + supports*0.20`, +0.5 for any rainbow, +0.5 for a hint, plus hint-hunting 0.5. Combined with `n + 0.15*n*(n-1)` (581–622).
- **`max_out_friendships_score`:** `green + blue*1.05 + gray*1.1 + max*0.2 + yellow*0.2`, hint bonus 0.612/0.606/0.6, `×(1 + (5 - priority_index)*0.025)`, Wit +1 (542–579).
- **Unity:** year adjustment −0.25/0.1/0.35 on gauge fills and explosions (635–668).
- **URA:** Happy Meek ×2 (670–694).

**Screen reads it needs:**
- mood, date, goal text, stats and SP;
- energy and max energy from the bar's pixel length;
- per training: failure %, and per card its type, friendship colour and hint;
- Unity icons;
- gains, for the stat strategies only;
- status effects by OCR.

**Quality (FACT):**
- No tests.
- `SP\server\calculator_helpers.py` is a what-if calculator that runs the real scorers on mock state.
- `readmes\LOGIC.md` is out of date versus the code.
- **Bugs:**
  - The minimum score is always 0: `strategies.py:329` reads `action["min_scores"][0][0]`, but the dict is keyed by function name. So the low-score rest and recreation branches almost never fire.
  - Slow Metabolism is checked on the wrong object (55 vs 189).
  - After a successful fallback, the loop still runs the skip turn (`skeleton.py:363–378`).
  - Unknown stats get the top priority rank.
  - Unity gauge fills are counted twice.

**Fork notes (old v1 lineage).** These are ideas only:
- **Kisegami:** "Wit needs 2 or more supports", and `do_race_when_bad_training` returns `"PRIORITIZE_RACE"`.
- **shiro102:** a tiered failure tolerance by same-type count (`<=5` with 1+, `<=25` with 2+, `<=45` with 3+; `core\logic.py:121–124`).
- **LittleKai:** turn-day-scaled thresholds, and stat cap minus 60/45/30 near the end.
- **isaiah-solo:** an additive score (rainbow 1.0, low-bond other 0.7, hint 0.3).

**Opinion.** Good feature ideas: the support-scaled failure allowance, the timeline-driven config, and summer and Dec energy timing. The implementation is scattered and buggy. Do not use it as the numeric seed the design doc currently implies.

### E3. steve1316/uma-android-automation

| | |
|---|---|
| Language | Kotlin (+ TypeScript UI) |
| Licence | GPL-3.0 |
| Platform | on-device Android, 1080×1920 |
| Scenarios | URA, Unity, Trackblazer, Grand Live (partial) |

**Mode by year** (`ST\bot\Training.kt:952–953, 2469–2475`): Junior uses a friendship scorer (bars `"orange" -> 0.0, "green" -> 1.0, "blue" -> 2.5`). Classic and Senior use the stat-efficiency scorer in the shared module.

**Stat efficiency** (`STS\Scoring.kt:135–191`, `STS\Types.kt`): `gain × ratio × softCap × priority × level × mainStatBonus`.
- **ratio:** set by completion % against breakpoints `[15, 30, 45, 60, 75, 90]`, with multipliers `listOf(5.0, 4.0, 3.0, 2.0, 1.0, 0.5, 0.3)` (Types.kt:146, 187).
- **priority:** `1.0 + 0.5*(n - priorityIndex)`.
- **level:** `1 + f*(level-1)/4`, with f = 0.75/0.25/0.10 for priority ranks 1–3.
- **mainStatBonus:** ×2.0 if the main gain is 30 or more (Wit 15). The comment calls it an "undetected rainbow" heuristic.
- **softCap:** points past 1200 are worth 0.5, and points past the real cap are worth 0 (Scoring.kt:15–21, 75–83).

**Composite** (Scoring.kt:271–337):
- **Weights:** stat 0.6, relationship 0.1, misc 0.3. Without bars: 0.7 / 0 / 0.3.
- **Relationship:** green 1.0, blue 2.5, orange 0, with diminishing returns `1 - fill*0.5`, ×1.3 in Junior.
- **Misc:** `50 + 10*hints`. A "prioritize hints" option returns `10000 + score`.
- **Rainbow:** ×1.5, or ×2.0 when the setting is on.
- **Anticipatory multiplier:** `1 + min(0.6, 0.2*Σfill)` for bars filled above 50%.
- **Hard zeros:** at the cap, or `potential >= cap - 100 - finaleBonus`, with `finaleBonus = remainingFinaleRaces*15`. A rainbow gets a one-time allowance past this.

**Failure gates, in order** (`ST\bot\Training.kt:2066–2205`):
1. **Ceiling:** `maximumFailureChance` defaults to 20. It rises to 30 if risky training is on and the main gain is at least 20. A Wit exemption allows 35. A ready burst lifts it; an Extreme burst sets it to 100.
2. **EV gate**, on by default: skip when `failureChance >= 10 && totalGain < 2.0*failureChance`. Settings `expectedValueGainPerFailPercent` 2.0 and `expectedValueMinFailureChance` 10 (277–284). The comment calls it a "community rule of thumb".
3. **Lone survivor:** if every other training was skipped for risk, energy is below 50, and the survivor has no growing bar, no hint, no rainbow and a main gain below 25, drop it and rest or date instead (`restOverLowValueMinStatGain` 25).

**Failure % sanity checks:**
- `Scoring.kt:348–358` checks the read value against an energy estimate. Wit: `161.4*0.9793^E - 81.4`. Other stats: `(50-E)*2` when E < 50.
- Cross-validation enforces Spd ≤ Sta ≤ Pow ≤ Gut (Training.kt:710–752).

**Unity scorer** (813–924):
- Extreme burst `2000 + 1000*n`.
- Normal burst `800 + 400n`, plus a facility preference.
- Fill `60 + 40n` (+100 in Junior). This is the retuned value.
- Rainbow `Σ 200*0.5^i`.

**URA duel bias:** 1.0 / 1.25 / 1.6.

**Grand Live:** reads the 5 token gains to the log only. The code says: *"a token-bias-toward-needed-techniques pass is future work"* (`ST\bot\campaigns\GrandLiveTraining.kt:18–19`). Lessons use a lexicographic ranker (`GrandLiveLessons.kt:728–755`).

**Stat caps** (Scoring.kt:33–50):

| Scenario | Caps |
|---|---|
| URA | 1400 |
| Unity | 1300, Wit 1800 |
| Trackblazer | 1200, Sta 1900, Wit 1500 |
| Grand Live | Spd 1600, Guts 1500, others 1300 |

**Targets:** per distance (e.g. Medium 1200/800/900/400/600; `BotStateContext.tsx:542–562`), scaled by year 33% / 66% / 100% (`ST\types\Trainee.kt:400–416`).

**Main loop order** (`ST\bot\Campaign.kt:2607–2740`):
1. mandatory race
2. scheduled race
3. maiden race
4. fan / goal requirement
5. pre-summer rest/mood/Wit (off by default)
6. **injury → infirmary**
7. mood below Good → recreation (skipped from day 73)
8. extra race
9. energy floor (off)
10. TRAIN

An empty training map leads to a date or Rest. On the last turn, Wit is forced.

**Quality (FACT):** tests under `...\android\app\src\test\...\bot\`:
- `TrainingScoringTest.kt` (68 tests)
- `LowEnergyPolicyTest.kt` (14)
- `CampaignDecisionTest.kt` (5)
- `FailureChanceValidationTest.kt`
- `GrandLiveLessonPolicyTest.kt` (50)

Also Kotlin↔TypeScript parity fixtures and an in-app scoring sandbox. There is no outcome-based tuning.

**Opinion.**
- The cleanest, best-tested *pure* scoring module; its constants are explicit.
- The 10000 hint override and the ×2 "undetected rainbow" are blunt.
- Bar-colour semantics are inconsistent between the docs and the code (see C3).

### E4. lhceist41/uma-auto-plus (only what differs from steve1316)

| | |
|---|---|
| Language | Kotlin |
| Licence | GPL-3.0 |
| Platform | on-device Android, Global |
| Note | forked from an **older** steve; has no shared module and no EV gate or lone-survivor rule |

**Changed scoring** (`LH\bot\Training.kt`):
- Ratio buckets `<30:5, <50:4, <70:3, <90:2, <110:1, <130:0.5, else 0.3` (808–829).
- Priority `1+0.1*(n-idx)`, applied only within 10 points of the top stat.
- Spark ×2.5 below 600.
- Blue-spark cap headroom +96.
- **Hint rule:** a hinted training wins if it reaches 75% of the best score. The comment says *"Measured on logged careers"* (992–1008).

**Grand Concert training bias**, the key addition (1227–1255; constants 563–581):
- Score ×= `1 + min(ceiling, 0.04 * effectivePoints * proximity)`, with `GC_POINT_BOOST_PER_POINT = 0.04`.
- **effectivePoints** = Σ over point types of `min(gain (12 if unread), headroom, deficit)`.
- **proximity:** ×1.5 within 2 turns of a concert, ×1.25 within 4.
- **ceiling:** 0.6, or 0.8 when behind pace. The comment: *"0.04 x a typical 15 points = +60% … below a real rainbow's 2.0x"*.
- **Armed only when** behind the song floor or the career cadence (`LH\bot\GrandConcertTraining.kt:106–116`).
- **Point caps:** `200 + 50*concertsPassed`.
- **The facility-to-point-type mapping is random each turn** and must be read off the screen (GrandConcertTraining.kt:12–24).
- **Reader sanity limits:** balance 0–999, gains 1–40 (`GrandConcertTrainingReader.kt:28,37`).

**Lessons economy** (`LH\bot\GrandConcertPolicy.kt`):
- `PURCHASED_SONG_TARGETS = listOf(3, 4, 4, 3, 3)` (312). Great-Success floor 3 per concert; 16-song link event; 18-song special finale (14–20).
- Concert turns `24,36,48,60,72` (`GrandConcertScenario.kt:71`).
- **Song score** = mastery weight × compounding + concert bonus × post-activation turns × rainbow rate + deadline bonus − scarcity-weighted cost.
  - Scarcity: Da 0.85, Pa 1.10, Vo 1.30, Vi 1.00, Co 0.85.
- **Energy technique** worth 250 at energy ≤45%, 45 at ≤70%, else 8. This is the lessons-vs-rest link.
- **Reserve** 70 points; stop line 25.
- **Song catalog** from master.mdb: `GrandConcertSongCatalog.kt:61–91`.
- The weights are self-described as a *"tunable hypothesis for run telemetry to correct"* (246).

**Fan policy** (`GrandConcertFanPolicy.kt:28–44`): defer racing in order to train only if `turnsUntilDeadline - 1 - needed >= 0` and concerts are behind pace. Unknown inputs default to racing.

**Quality (FACT):**
- `GrandConcertPolicyTest.kt` (68), `GrandConcertTrainingTest.kt` (26), `GrandConcertFanPolicyTest.kt` (8), `GrandConcertPointDemandTest.kt` (14), `GrandConcertLessonsTest.kt` (36).
- **Shadow advisor** (`docs\SHADOW_ADVISOR.md`): a naive baseline logged beside the real decision, with "no gameplay authority".
- Replay scripts.
- CHANGELOG marks several Grand Concert features "tests only so far".

**Opinion.** The only **screen-based, tested** Grand Concert training logic in the corpus. It is our first scenario, so this is high value.

### E5. NateScarlet/auto-derby (+ Akegarasu/ok-derby)

| | |
|---|---|
| Language | Python |
| Licence | MIT |
| Platform | JP DMM |
| Scenarios | URA, Aoharu, Climax |

**Architecture:** every command has `score(ctx)`; plans (command + item) are sorted and the top one runs (`...\auto_derby\jobs\nurturing.py:92–156`). Candidates come from `ND\single_mode\commands\_from_context.py:22–54`:
- a scheduled race is forced;
- if `target_fan_count > fan_count and max_race_score > 15`, only races are offered;
- otherwise health care, rest, summer rest, outings, and the 5 trainings.

**Training score** (`ND\single_mode\training\training_score.py`):
- **Per-stat value** is `mathtools.integrate(current, gain, curve)`, i.e. stat-aware diminishing returns.
  - SPD curve `(0, 2.0), (300, 1.0), (600, 0.8), (900, 0.7), (1100, 0.5), (1120, 0.1)`, ×1.5 if `ctx.speed < t_now / 24 * 300` (17–30).
  - STA/POW/GUTS curves scale with current speed.
- **Energy:** `vit = clamp(trn.vitality, 0, 1 - ctx.vitality) * ctx.max_vitality * 0.6`, ×1.2–1.5 in Jun–Aug, ×0.3 in year 4. Because of the clamp, a training's energy *cost* scores 0.
- **Other terms:**
  - `skill*0.5`, hint `3`.
  - Partner: friendship below level 4 is interpolated `(0,5),(24,3),(48,2),(72,0)` by turn; NPC `2 + level` (`partner.py:45–64`).
  - Facility-level target ±5.
- **Failure penalty** interpolated 30→60 over turns 0–72.
- **Final formula:** `(spd+sta+pow_+gut+wis+skill+partner+target_level_score+hint)*success_rate + vit - fail_penalty*trn.failure_rate` (131–136).

**Same currency for the non-training actions:**
- **Rest:** a pseudo-training with `vitality = 50/max_vitality` (`commands\rest.py:25–28`).
- **Outing:** mood value interpolated by speed `(0,30),(600,25),(900,20),(1200,15)`, plus 20 per bad condition (`go_out.py:83–133`).
- **Health care:** `15 + turn*10/24`, plus 20 per condition (`health_care.py:24–46`).
- **Race:** fan schedule, consecutive-race penalty `(2,0),(3,5),(4,25),(5,50)`, −10 per aptitude below B (`race\race_score.py`).

**Energy costs:** a table, e.g. SPD `(-21,-22,-23,-25,-27)` by facility level, Wit +5.

**ok-derby:**
- `plugins/avoid_high_failure_rate_trains.py` estimates failure from energy and zeroes the score below 0.7 success.
- Bug: `ctx.date in ((4, 0, 0))` at `health_care.py:45` compares against a flat tuple.

**Quality (FACT):** 26 `*_test.py` files, but policy coverage is only rest/go_out snapshots. CHANGELOG has many "adjust training score" entries (hand-tuned). No simulation.

**Opinion.** The best *architecture* of the Python bots: one score per action, expected value under failure, and diminishing returns per stat. The constants are JP-era and speed-centric. The energy-cost clamp is a flaw we should fix.

### E6. Magody/Umaplay (ivanbarreto identical)

| | |
|---|---|
| Language | Python |
| Licence | **none** |
| Platform | Steam Global, YOLO perception |
| Scenarios | URA, Unity Cup |

**It never reads stat-gain numbers.** The score is a Support Value (SV) built from cards (`UP\core\actions\ura\training_check.py`):
- blue/green bar `+1.0`, rainbow `+1.0` more, orange/max `+0`;
- Director `{"blue":0.25,"green":0.15,"orange":0.10,"yellow":0.00}`;
- Tazuna 1.5 when blue, else 0.15;
- only the single best hint per tile counts (0.75 / 0.5, ×3 if "important");
- `if rainbow_count >= 2: combo_bonus = 0.5`.

**Dynamic risk gate:** the base `MAX_FAILURE = 20` is multiplied by 2.0 at SV≥5, 1.5 at ≥3.5, 1.35 at ≥2.75, 1.25 at ≥2.25 (320–342).

**Failure is not read at high energy:** `ENERGY_TO_IGNORE_FAILURE = 45; if energy >= 45: return 0` (`UP\core\utils\training_check_helpers.py:80`).

**Rule ladder** (`UP\core\actions\ura\training_policy.py`). The first matching rule wins:
1. Undertrain nudge (stat share more than 6% behind the reference).
2. SV ≥ 2.5: train.
3. **Final season:** hint, then a top-3 stat below 600, then the top-3 stat closest to 1200 but under 1170, then Wit. It never rests.
4. Mood below the minimum: recreation.
5. **Summer next turn:** energy 75–96 → Wit; energy ≤70 → rest.
6. SV ≥ 2.0: train.
7. G1.
8. **Director window** (Senior Jan–Mar / Sep–Dec).
9. Wit rainbow.
10. Energy ≤35: recreation or rest.
11. …
12. Mood-up-event avoidance (Jan/Mar).
13. Race at energy ≥68. This is **dead code**: `sv_total >= 0` is always true (line 718).

**Lobby:**
- Infirmary whenever the condition icon shows (except in summer).
- Auto-rest at energy ≤ 24.
- Goal races in the first 8 turns, forced within 5 (`UP\core\actions\lobby.py:1050–1134`).

**Unity Cup:** spirit values (white fill 0.40, blue 0.50, combos), and blue-burst deadlines (×2 / ×3 near the end).

**Quality (FACT):**
- 3 URA policy regression tests (`tests\core\actions\test_training_policy.py`).
- Mermaid policy docs under `docs\ai\policies\`.
- `collect_data_training.py` curates YOLO labels; it is not policy learning.
- Unity bug: `sv_by_tile` is built before the multipliers are applied.

**Opinion.** Useful card heuristics and calendar rules. Blind to gain size, so it can't tell +8 from +25. Treat it as a source of score terms, not a scorer.

### E7. UAT: shiokaze (root) and TomerGamerTV (rewrite)

| | |
|---|---|
| Language | Python |
| Licence | none (cangwulu forks say MIT, but upstream has none) |
| Platform | CN / Global, ADB |

**shiokaze** (`UAT\module\umamusume\script\cultivate_task\ai.py`):
- **Score:** three vectors (attribute, support, level) are each min-max normalised, then weighted by date. Examples: `date<=36: 0.2/0.6/0.2`, `60-64: 1/0/0` (45–73).
- **Attribute target:** `int((E-50)*(d/72)) + 120*(1-d/72)`, with 25% credit above target (204–253).
- **Rest:** `stamina<=48 or (date in {36,60} and stamina<65)`. Medic at `remain_stamina <= 65`.
- **Ignored:** failure rate and mood are not used in the score.

**TomerGamerTV:**
- Scores card counts by period, e.g. `[0.11,0.10,0.12,0.09]` (`cultivate.py:484–490`).
- Failure `×(1-fr/100)`.
- Cap ladder vs `expect_attribute`: >95% ×0, ≥90% ×0.7, and so on.
- Many fallbacks to Wit.

**Opinion.** Min-max normalisation erases magnitude, and failure is ignored. **Skip**, except the per-turn expected-attribute curve as an idea.

### E8. Sweepy line, read deepest at Mcqueenkel/MQA

| | |
|---|---|
| Language | Python |
| Licence | MQA GPL-3.0; the others none |
| Input | **API-fed, headless** |

**SweepTosher** (`...\SweepTosher__umamusume-sweepy\career_bot\scenarios\mant.py`, Trackblazer only):
- bond term `time_decay=(72-turn)/72`;
- stat gain 0.01 per point, with a smooth near-target ladder from 0.70 to 1.0;
- energy `w_energy` 0.006;
- failure `×max(0,1-fr/50)`;
- rest if `vital<=48 or failure>=35 or best<0`;
- summer conserve on turns 35/36/59/60.

**MQA** (`MQ\career_bot\core\training_brain.py`):
- **Score** = base + goal_progress + learned + stamina_push (1375–1385). The base includes:
  - **Rainbow-unlock lookahead** for bond 40–79: `0.12*proximity*time_decay`, capped at 0.24.
  - Explicit rainbow `0.12*n + 0.06*(n-1)`.
  - A "useful stat" gate, so capped stats earn no bond or rainbow value.
  - Hints `w_hint*2.0*(1+0.5*(min(n,4)-1))` before turn 49, then 0.
  - Skill points 0.005 each. The comment claims calibration on "679 career logs … R^2 0.995".
  - Failure `×max(0,(1-f) - failure_cost*f)`, with `failure_cost=1.0`.
  - Wit `×(1+(85-vital)/85*0.25)`.
- **Rest gate:**
  - `eff_rest = min(turn_quality_threshold, max_vital-5, rest_ceiling 54)`, clamped at 498.
  - The board is compared with the **median of the last 8 boards**. A weak board (<0.82×) raises the threshold by 18; a strong one (>1.2×) lowers it by 18. +9 on pre-event bank turns `{33,34,35,57,58,59,71,72,73}`.
  - The comment claims "0.00% failure in all 2,466 observations at vital >= 55".
- **Other rules:**
  - Failure-forced rest at ≥35.
  - Wit instead of rest if Wit failure is below 10, unless the best board is more than 1.5× Wit's gain.
  - Pre-summer mood push on turns 35/36/59/60.
  - Camp all-out (`camp_failure_cap` 40).
- **Grand Live** (`MQ\career_bot\scenarios\grand_live.py`):
  - `GRAND_LIVE_STAT_CAPS = {"speed": 1600, "stamina": 1300, "power": 1300, "guts": 1500, "wiz": 1300}` (46).
  - `CARD_PRESENCE_WEIGHT = 1.5` (220).
  - `SONG_POINT_WEIGHT = 0.03` (255).
  - `SONG_TARGET_BY_CONCERT = {24: 4, 36: 7, 48: 11, 60: 15, 72: 20}` (310).
  - Lessons ranked by reward per performance point.
  - Light Hello dates at energy ≤70 (Classic) / ≤60 (Senior) on a dead board.
- **Unity:** caps `(1300,1300,1300,1300,1800)`; rest whenever failure is 8% or more (with exceptions).
- **Quality:** 924 test functions, `scripts\backtest_score_command.py`, `ai_learn.py`. The "measured" claims carry no data in the repo.

**Other forks:**
- **disreconnected:** items-aware rest bypass; a 374-line unittest.
- **Icarus:** `×(1-f)*(1-0.5f)`; facility-level multipliers by priority; distance target tables, e.g. long `[1200,1000,900,700,900]`.

**Opinion.** The most evolved rest and timing logic in the corpus. Its numbers assume exact API data, so recalibrate them for OCR noise. GPL.

### E9. blaze280599/BlazeUma

| | |
|---|---|
| Language | C# |
| Licence | none |
| Platform | Steam Global, URA only |
| Input | **reads game memory + DLL injection** (do not copy that layer) |

**Common currency:** every option is scored in "one early Speed point", and all actions are ranked together.

**Training** (`BZ\BlazeUma.Advisor\TurnAdvisor.cs:78–82`):
```
double p = command.FailureRate / 100.0;
double score = (1 - p) * (gains + bonds + facility) - p * values.FailureLoss + energy;
```
- `FailureLoss => 5 * AverageStatWeight + Math.Abs(Mood(-1)) + 4` (`ValueModel.cs:566`).

**Stat weights** (`ValueModel.cs:20–23, 333–335`):
- Base `Speed 1.25, Stamina 1.0, Power 1.0, Guts 0.6, Wit 0.5`.
- Per stat: 0 at the cap; `Priority*0.15` once the target is met; otherwise `Priority*(0.25 + 0.5*Math.Min((goal-current)/(goal*toGain), 1.5))`.
- Wit also gets skill-activation value from `1−90/Wit`.

**Other constants:**
- `SkillPointValue = 0.35`, `BondValuePerPartner = 3`, `HintValue = 4`, `FriendshipBond = 80`.
- Specialty chance `(100+SP)/(550+SP)` (482).

**Energy:** marginal value per point (392–394):
- Normal: `[(30, 0.9), (50, 0.6), (70, 0.35), (MaxValue, 0.15)]`.
- 1–2 turns before camp: `[(30, 0.9), (50, 0.7), (70, 0.55), (MaxValue, 0.4)]`.
- A 3-turn lookahead multiplier: camp 1.2, goal race day 0.6, past the end 0.

**Mood:** `0.1*20*min(TurnsLeft,10)*0.5` per level, doubled at mood ≤2.

**Non-training actions:**
- **Rest outcomes:** `(0.25,70),(0.625,50),(0.10,30),(0.025,30,NightOwl)` (TurnAdvisor.cs:223–224).
- **Summer Rest & Recreation:** +40 energy, +1 mood, cures conditions.
- **Infirmary:** cure chance 0.85 × modelled per-turn condition cost.
- **Race:** aptitude below B −50; fan urgency; −8 within 2 turns of a goal race; streak penalty `[0,0,0,0.3,0.5,0.7]`.

**Game data:** URA gains per facility level, e.g. Speed `[11..15]`, cited to uma.guide (421–437).

**Quality (FACT):** about 150 xUnit tests, JSONL turn logs, and a `replay` command.

**Opinion.** The most principled value model in the whole corpus, and the closest match to design doc §5.5's "score every action". Port the formulas, feed them OCR, and re-derive the constants for Grand Concert.

### E10. ericsliu/st-2

| | |
|---|---|
| Language | Python |
| Licence | none |
| Platform | Global ADB, macOS Vision OCR |
| Scenarios | Trackblazer, Unity, URA (yaml) |

**Tile score** (`S2\uma_trainer\decision\scorer.py`, `_score_tile` 322–487), additive:
- stat utility per tier from a runspec yaml;
- `len(cards)*card_stack_per_card*5.0`;
- rainbow +8, gold +4;
- hint ×10; Director +6;
- low-bond cards 50 before the friendship deadline, 6 after;
- priority card 150/80/40/20;
- camp Wit +5/+15/+8;
- a mood multiplier 1.2…0.8;
- **failure −10 per 1%**.

**Rest and outing:** rest below 20 energy (Trackblazer 5); never rest in camp.

**Quality (FACT):** 419 tests and run retros (`data\run14_retro.md`).

**Bug (FACT):** `_get_friendship_deadline` returns `camps[1].start_turn`, which is turn 61, not 36 (529–533).

**Opinion.** Ad-hoc magnitudes. Useful later for Trackblazer data (`shop_manager.py` item table) and the runspec/playbook pattern.

### E11. Kisegami/Uma-Musume-Auto-Train ("UMAT")

| | |
|---|---|
| Language | Python |
| Licence | none |
| Platform | emulator ADB, or the local `uma_viewer` API |

**Scoring** (`UM\core\Grandlive\training_handling.py:680–738`) adds up card points:
- rainbow 1.0, low-bond other 0.7, high-bond other 0.0;
- hint 0.3, friend 0.5;
- profiles per year, with summer overriding Classic/Senior (`UM\utils\training_score_config.py:22–40`).

**Options:**
- "Gambling": +5% allowed failure per 2.0 score (`config.example.json:87–89`).
- An optional score penalty above 1200 (`training_score_adjustments.py`).
- A target of 18 songs by Senior Early Dec (`execute.py:836–845`).

**Grand Concert:** performance tokens are **not** used in the training score.

**Opinion.** Ideas only. Weaker than E4 and E8 for Grand Concert.

### E12. Smaller distinct scorers (ideas only)

- **Miltomo/Shining-BeautifulGirls-Tools** (C#, GPL-3.0, CN URA):
  - Failure is **predicted, not read**, as a cubic in energy: `[1.79597106e+02, -7.02621230, 8.91701854e-02, -3.68706166e-04]` (`src\girl\...\Tools.cs:302–315`).
  - Train anyway if `score > 2 && fail < 5*(score-2)+25`.
- **Sicent-Y/AutoUma-Script-TW** (Python, none): one weight per action, argmax over rest, outing, race, infirmary and the 5 trainings.
  - Rest by energy band: 70+ → −0.3; <30 → +4; +1 before camp.
  - Outing by mood: 5 → −0.3; <3 → +3.
  - Milestone stat targets at turns 24/30/36/40/48/54/60/64 (`main.py:65, 1171–1215`).
- **CharlinChen** (AGPL-3.0): `T.beta = 50*np.exp(-5*self.progress) + np.ones(5)`, i.e. exponential weight by progress toward target (`start.py:250`).
- **Shiroitokon** (MIT): before camp, rest if energy is below 60 two turns out or ≤80 one turn out.
- **LuxPhoenix:** bonded card on its specialty 2.4, unbonded 1, bonded elsewhere 0.6.

---

## 3. Cross-engine comparison (FACT)

| Topic | AkiraVD | steve1316 / lhceist41 | auto-derby | BlazeUma | MQA (API) | samsulpanjul | Umaplay |
|---|---|---|---|---|---|---|---|
| Uses on-screen gains | yes (×0.04) | yes (ratio buckets) | yes (curves) | yes (exact) | yes (exact) | only stat strategies | **no** |
| Failure handling | hard 15%, EV gamble up to 60% | ceiling 20 + EV gate `gain ≥ 2×fail` above 10% | `×success − penalty(30→60)×fail` | `(1−p)·V − p·Loss` | `×(1−2f)` + rest at ≥35 | 5% + 5 per extra rainbow, 2 per extra card | 20% × SV multiplier; not read above 45 energy |
| Energy value | 0.08→0.01 per point by fill | none (gates only) | 0.6/pt of recovery, seasonal | piecewise bands + lookahead | `w_energy` + rest gate | Wit headroom rules | thresholds |
| Rainbow / bond | rainbow ≥2 gate; Junior bond focus | bar colour, rainbow ×1.5–2, anticipatory ×≤1.6 | partner below lvl 4 decays by turn | bond-trainings-brought-forward ×3 | lookahead below 80 bond, time decay | 1.25/rainbow, 0.2/card | +1 per blue/green, +1 rainbow, combo 0.5 |
| Hints | +0.5 | 50+10/hint (or override) / 75%-of-best | +3 | +4 | ×2, gone after turn 49 | +0.5 | one per tile 0.75 |
| Caps / soft cap | min(config, screen); printed >1200 ×2 | >1200 ×0.5; scenario cap table | curve flattens near 1120 | 0 at cap; 0.15× after target | live cap + ladder | static caps | reference targets |
| Summer camp | prep at energy below 70; camp Wit | pre-summer rest (off by default) | energy ×1.5 Jun–Aug | camp premium energy curve | conserve 35/36/59/60, camp all-out | rest Jun at energy below 60 | Wit/rest next-turn rule |
| End of career | safe training beats rest; final stretch | Wit on last turn | energy ×0.3 in year 4 | energy value 0 past end | climax all-out | – | push 600 / 1170 |
| Grand Concert | performance chips bonus, 18-song gold push | (lhceist41) point multiplier + lessons economy | – | – | song targets, card weight | – | – |
| Tests | ~17 + replay | 68+14+5 (+GC ~150) | snapshots | ~150 + replay | 924 + backtest | none | 3 |

---

## 4. Conflicts and game facts to verify (FACT, from code; unverified on our client)

- **C1. Stat gains above 1200.**
  - AkiraVD measured that the *printed* gain halves at 1200 (median 20 → 10), and **doubles** printed points above 1200 to value the training (`AK\core\logic.py:207–215`).
  - steve1316 and lhceist41 give points above 1200 **half** value. UMAT has an optional penalty.
  - If AkiraVD is right, a ×0.5 on printed numbers counts the halving twice.
  - **Check on our own fixture screenshots before choosing.** Design doc §5.5 currently says "smaller value above ~1200".
- **C2. Grand Concert song targets.**
  - lhceist41 buys `[3,4,4,3,3]` per cycle, cumulative 3/7/11/14/17, with 3 as the Great-Success floor and 18 for the special finale.
  - MQA targets cumulative `{24:4, 36:7, 48:11, 60:15, 72:20}`.
  - AkiraVD and UMAT push for 18 by Senior H2 / Early Dec.
  - All agree on concert turns 24/36/48/60/72 and Grand Concert caps Spd 1600 / Sta 1300 / Pow 1300 / Guts 1500 / Wit 1300. Those caps also match our research note.
- **C3. Friendship bar colours.**
  - steve's docs call blue "near-rainbow". lhceist41 says *"blue = furthest from rainbow … orange = rainbow"* (`LH\bot\Training.kt:489`).
  - Both score blue 2.5 > green 1.0 > orange 0. MQA/sweepy treat bond ≥80 as rainbow-able.
  - **Opinion:** lhceist41's order (blue < green < orange ≈ ≥80 < max) matches the game as I understand it. Check it on a screenshot.
- **C4. Grand Concert career length.**
  - lhceist41: `CAREER_END_TURN = 75`, but also "roughly turn 78".
  - steve: Grand Live ends after turn 72.
  - Others: 72 + finale turns 73–78.
  - Read it from master.mdb or the screen.
- **C5. Energy costs.**
  - AkiraVD's per-scenario table at level 1 (Unity/Grand Concert Spd −19) is read from master.mdb `single_mode_training_effect` target_type 10.
  - auto-derby and BlazeUma tables are per facility level for URA (Spd −21…−27).
  - Read master.mdb ourselves.
- **C6. Failure above 45–55 energy.**
  - Umaplay assumes 0% above 45 energy.
  - MQA claims 0% in 2,466 observations at energy ≥55 (API data).
  - steve's energy estimate is `(50−E)*2` for non-Wit.
  - These roughly agree that failure starts below about 50 energy, but debuffs and Wit differ. Keep reading the on-screen value.
- **C7. Summer camp turns.** 37–40 and 61–64 in 1-based 24-turn years (MQA cites master.mdb). These are the Jul/Aug halves of Classic and Senior.

---

## 5. Ranked shortlist (OPINION)

Owner policy: copying is allowed (personal project), with a comment naming the source. Licence is listed so the source comment is complete, and in case the bot is ever shared: GPL and AGPL code would then make our bot GPL. Repos with no licence are all-rights-reserved by default.

| # | What | Port recommendation | Exact files / functions | Why |
|---|---|---|---|---|
| 1 | **AkiraVD value terms + scenario rules** (Python, MIT, Grand Concert, Steam Global) | **Port as-is** (convert globals to parameters): `weighted_stat_points`, `soft_cap_value`*, `headroom_factor`, `stat_cap`, `energy_points`/`energy_value`, `career_ending`, `final_stretch_action`, `summer_prep_action`, `camp_action`, `camp_wit_safe`, and all of `AK\core\training_cost.py`. **Adapt:** `rest_beats_training`, `gamble_action` (off by default), `should_recreate`/`outing_score`/`mood_value`, `performance_bonus` + `filter_by_stat_caps` Grand Concert exception + `gold_push_action`, `unity_bonus`/`best_extreme_burst`. **Unify** `training_score`/`rainbow_training`/`focus_max_friendships` into one scorer. | `AK\core\logic.py` (lines in §E1), `AK\core\training_cost.py:55–80` | Same platform and scenario; constants carry measured derivations; replay-tested. *Settle C1 first. |
| 2 | **lhceist41 Grand Concert training bias + lessons economy** (Kotlin, GPL-3.0) | **Port (translate to Python)**: `calculateGrandConcertPointMultiplier`, `GrandConcertPointContext`/`PointDemand.merge`, `GrandConcertFanPolicy.decide`. **Port the data:** `GrandConcertSongCatalog`, concert turns. **Port the weights as tunable config:** `GrandConcertPolicy` song/technique scoring and spend rules. **Port the test cases** as our brain tests. | `LH\bot\Training.kt:563–581, 1227–1255`; `LH\bot\GrandConcertTraining.kt`; `LH\bot\GrandConcertPolicy.kt`; `LH\bot\GrandConcertSongCatalog.kt:61–91`; `LH\bot\GrandConcertFanPolicy.kt:28–44`; tests in `...\lhceist41__uma-auto-plus\android\app\src\test\...\bot\GrandConcert*Test.kt` | The only screen-based, tested logic linking performance tokens to training. Our first scenario. |
| 3 | **steve1316 failure-gate chain + pure scorer** (Kotlin, GPL-3.0) | **Port as-is:** the EV gate (`gain ≥ 2.0×fail` above 10%), lone-survivor rule, failure cross-validation, energy-based failure sanity check, scenario cap table, finale buffer. **Adapt:** stat-efficiency ratio buckets and relationship score (drop the 10000 hint override; use lhceist41's 75% rule). **Port steve's (retuned)** Unity scorer later. URA duel bias as-is. | `STS\Scoring.kt` (15–21, 33–50, 75–83, 135–358), `STS\Types.kt:146–229`; `ST\bot\Training.kt:278–284, 710–752, 966–967, 1059–1068, 2066–2205`; `ST\bot\campaigns\UraFinale.kt:95–129`; tests `TrainingScoringTest.kt`, `LowEnergyPolicyTest.kt` | Pure, explicit, best-tested gates; they decide train vs rest. |
| 4 | **BlazeUma value model** (C#, no licence) | **Adapt** (formulas + starting constants; no memory/DLL layer): the training EV line, `FailureLoss`, stat-weight formula, energy bands + 3-turn outlook, mood value, rest outcome table, summer R&R, infirmary cure × condition cost, race evaluator penalties. | `BZ\BlazeUma.Advisor\TurnAdvisor.cs:78–82, 185–271`; `BZ\BlazeUma.Advisor\ValueModel.cs:20–30, 63–84, 333–437, 482–497, 566–683`; `RaceEvaluator.cs:59–71` | The best skeleton for §5.5's "every action gets a score" in one currency. URA constants need re-deriving. |
| 5 | **auto-derby action scoring** (Python, MIT) | **Port as-is:** `mathtools.interpolate`/`integrate`. **Adapt:** `training_score.compute` (keep the EV form and per-stat curves; add an energy-*cost* term), `Partner.score` (bond decay by turn), rest/go_out/health_care scores in the same currency. **Ideas only:** `race_score` (fan schedule, consecutive-race penalty). | `ND\single_mode\training\training_score.py:17–136`; `ND\single_mode\training\partner.py:45–64`; `ND\single_mode\commands\{rest,go_out,health_care,_from_context}.py`; `ND\mathtools.py:37–43` | Clean Python, MIT. Diminishing returns per stat by integration is the right tool for the cap/target term. |
| 6 | **MQA rest/timing logic + Grand Live constants** (Python, GPL-3.0, API-fed) | **Adapt:** turn-quality rest gate (median of last 8 boards, ±18, `rest_ceiling` 54), Wit-instead-of-rest with the 1.5× guard, failure-forced rest at ≥35, rainbow-unlock lookahead, useful-stat gating, pre-summer mood push, camp all-out. **Ideas:** `grand_live.py` song targets, card-presence weight, lesson reward-per-point ranking, Light Hello date rule. | `MQ\career_bot\core\training_brain.py:449–695, 1223–1241, 1375–1708, 1788–1920, 2140–2232`; `MQ\career_bot\scenarios\grand_live.py:41–86, 198–480, 642–845` | Most evolved timing rules. Constants assume exact API data, so retune for OCR noise. |
| 7 | **Umaplay card heuristics + calendar rules** (Python, no licence) | **Ideas only:** one hint per tile, rainbow combo, Director/Reporter/PAL cameo values, SV-scaled failure ceiling (as a safety cap), Final-season 600/1170 push, Director windows, mood-up-event avoidance, summer next-turn rule, undertrain nudge. | `UP\core\actions\ura\training_check.py:16–342`; `UP\core\actions\ura\training_policy.py:47–822`; `UP\core\utils\date_uma.py` | Good rules, but it ignores gain size; use them as score terms. |
| 8 | **samsulpanjul ideas** (Python, custom no-grant licence) | **Ideas only:** failure allowance growing with extra supports (+5 per rainbow, +2 per card; or shiro102's tiers), timeline → template → target-set config, Dec/Jan Wit-energy timing, "near targets → raise mood". **Skip** the code (bugs listed in §E2). | `SP\core\trainings.py:390–414`; `SP\core\strategies.py:96–111, 295–407`; `SP\config.template.json:378–412`; `...\shiro102__umamusume-auto-train-emulator\core\logic.py:121–124` | Design doc §5.5 names samsulpanjul as a starting-value source. The values are reasonable, but the code has the min-score bug, so recheck anything taken from it. |
| 9 | **st-2 / UMAT / Sicent-Y / Miltomo** | **Ideas only** (later scenarios / fallbacks): st-2 Trackblazer shop item table and runspec tiers; Miltomo failure polynomial as a fallback when failure OCR fails; Sicent-Y milestone targets. | `S2\uma_trainer\decision\scorer.py:322–533`, `S2\...\shop_manager.py`; `...\Miltomo__Shining-BeautifulGirls-Tools\src\girl\...\Tools.cs:302–315`; `...\Sicent-Y__AutoUma-Script-TW\main.py:65, 1171–1215` | Narrow, useful pieces. |
| 10 | shiokaze / BrayAlter / TomerGamerTV UAT, Kisegami v1 family, MAA-Pretty-Derby, ntduc4/umaAI, macros | **Skip** | – | Superseded, magnitude-blind, empty, or not training logic. |

### Suggested starting shape for §5.5 (OPINION)

Combine BlazeUma's structure, the term values from AkiraVD/auto-derby, and the gates from steve1316:

- **Training score:** `score(train) = (1−p)·[Σ_stat V_stat(gain) + bond + hint + scenario] − p·FailureLoss + E(energy_after) − E(energy_now) + M(mood)`
  - `V_stat` integrates a per-stat marginal curve that falls toward the profile target and the screen cap (auto-derby `integrate` plus AkiraVD headroom).
  - `E` is AkiraVD's 0.08→0.01-per-point curve or BlazeUma's bands.
  - `scenario` is lhceist41's Grand Concert multiplier.
- **Rest, Recreation, Infirmary and Race** are scored in the same units: rest-outcome table, outing chain, cure × condition cost, race fan/SP value.
- **Hard rules before the argmax:**
  - goal races;
  - an infirmary visit for serious conditions;
  - the failure ceiling plus steve's EV gate;
  - summer-prep energy (about 70);
  - the final-turn rule.
- Log every term per turn so the weights can be tuned against replays. AkiraVD `career_replay.py` and BlazeUma `replay` show the pattern.

---

## 6. Notes for whoever ports this (OPINION)

- **Safety.** A sub-survey found `taskkill /F /IM UmamusumePrettyDerby.exe` and `shutdown /s /t 60` in frnzwill21 `core\skeleton.py:148,150`. TomerGamerTV's CHANGELOG claims the original UAT contained "spyware" (unverified). Copy only reviewed functions, never whole modules.
- **Inputs.** The sweepy line, MQA, Icarus, BlazeUma and UMAT's API mode read data we can't read: exact bond numbers and server JSON. When porting their constants, replace exact bond with our bar colour (blue/green/orange/max) and expect OCR noise in failure % and gains.
- **Tests worth copying as fixtures:** steve1316 `TrainingScoringTest.kt` and `LowEnergyPolicyTest.kt`, lhceist41 `GrandConcert*Test.kt`, AkiraVD `tests\test_summer_prep.py`, `test_gamble_board.py` and `test_soft_cap.py`. Their cases can be turned into our "brain tests" (design doc §5.12).
