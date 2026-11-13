# Logic survey 04: Unity Cup, Trackblazer, Grand Masters

Date: 2026-11-12. Scope: scenario-specific decision logic, constants and data for three scenario plug-ins (design doc §5.1 `scenarios/`, §5.5 "scenario terms"). Coordinates and input code are out of scope.

## How this was done

- **Read-only.** Every repo under `C:\Users\edede\uma_ref` was only read (grep, cat, Read, `git log`). Nothing there was run, imported, built or changed. Three JSON data files were printed by an inline `python -I` one-liner that only parses JSON (isolated mode, standard library only).
- **Clone families** are the ones found by survey 01 (§1 there). I re-checked only the files that matter here, by `diff` (noted in §1).
- **Line numbers** refer to the copy on disk. The last commit date of each repo is given, because Unity Cup was overhauled on Global on 2026-07-01 (Extreme bursts). Anything older describes the original Aoharu.
- **Fact and opinion.** Facts are what the code or data says, quoted exactly where short. Anything marked **Opinion** is my judgement. **Conflict** marks sources that disagree.

Path prefixes:

| Prefix | Path (under `C:\Users\edede\uma_ref\`) | Licence | Last commit | Input |
|---|---|---|---|---|
| `AK\` | `A\AkiraVD__uma-autoplay\` | MIT | 2026-10-19 | screen, Steam Global 1920×1080 |
| `SP\` | `A\samsulpanjul__umamusume-auto-train\` | custom disclaimer, no copy grant | 2026-07-07 | screen, Steam Global |
| `ST\` | `A\steve1316__uma-android-automation\android\app\src\main\java\com\steve1316\uma_android_automation\` | GPL-3.0 | 2026-11-10 | screen, Android |
| `STS\` | `A\steve1316__uma-android-automation\android\scoring-shared\src\commonMain\kotlin\com\steve1316\uma_scoring\` | GPL-3.0 | same | – |
| `LH\` | `A\lhceist41__uma-auto-plus\android\app\src\main\java\com\steve1316\uma_android_automation\` | GPL-3.0 | 2026-11-05 | screen, Android |
| `ND\` | `A\NateScarlet__auto-derby\auto_derby\` | MIT | 2024-12-27 | screen, DMM JP |
| `UP\` | `A\Magody__Umaplay\` | none | 2025-11-26 | screen (YOLO), Steam Global |
| `UAT\` | `A\shiokaze__UmamusumeAutoTrainer\module\umamusume\` | none | 2025-08-29 | screen, ADB, CN |
| `TG\` | `A\TomerGamerTV__UAT-Global-Server\module\umamusume\` | none | 2026-01-24 | screen, ADB, Global |
| `LK\` | `A\loki-cmyk__umamusume-sweepy\module\umamusume\` | none | 2026-07-17 | screen, ADB |
| `MQ\` | `A\Mcqueenkel__MQA\career_bot\` | GPL-3.0 | 2026-10-31 | **game API** |
| `IC\` | `A\NhuNTD__Umamusume-Icarus\career_bot\` | none | 2026-06-21 | **game API** |
| `UM\` | `A\Kisegami__Uma-Musume-Auto-Train\` | none | 2026-07-27 | Trackblazer "through API Mode" (README) |
| `DT\` | `D\daftuyda__umamusume_trackblazer_scheduler\` | none ("Contact the repository owner", README) | 2026-07-16 | static web tool |
| `MS\` | `D\mee1080__umasim\core\src\commonMain\kotlin\io\github\mee1080\umasim\` | AGPL-3.0 | 2026-11-10 | simulator (JP data) |
| `UA\` | `D\hzyhhzy__UmaAi\` | MIT | 2026-07-29 | simulator/MCTS (CN/JP) |
| `OWN\` | `own\umabot\` | the owner's own code | 2026-11-11 | screen, Steam Global |

---

## 1. Lineage relevant to these scenarios (FACT)

| Family | What I checked | Result |
|---|---|---|
| steve1316 → lhceist41 | `diff` of function names in `Trackblazer.kt` and `UnityCup.kt` | lhceist41 forked an **older** steve. Steve has since added `MegaphoneSelection`, `evaluateRaceSuitability`, retries and decision tracing. lhceist41 added `isInPreSummerCampPrepWindow`, `isRaceCommitmentTurn` and a weighted opponent score. Count both, but steve is the newer base. |
| steve1316 → Icarus | `IC\trackblazer_rules.py` docstring: "the algorithmic part of the Trackblazer policy translated for SweepyCL's native game-state payloads" | Same defaults as steve (energy item threshold 40, reserves 1, charm ≥ 20 %, Artisan hammer min stock G3 3 / G2 2, glow sticks ≥ 20000 fans). Re-tuned: conservation from turn 25 (steve 65), Master hammer reserve 3 (steve 2). Treat as steve, re-tuned for API data. |
| Magody/Umaplay → ivanbarreto/Umaplay | `diff -q` of `core\actions\unity_cup\` | `training_check.py` and `training_policy.py` are byte-identical. Only `agent.py` differs. **Clone.** |
| shiokaze UAT → cangwulu ×2, Ceilopty, BrayAlter, TomerGamerTV | `diff` of `support_card.py` | cangwulu/UmamusumeAutoTrainer and BrayAlter: identical to shiokaze. Ceilopty: two weights changed and NPC score halved. cangwulu/AutoBreeding: rewritten file (line endings or encoding; not inspected). **TomerGamerTV rewrote the Aoharu scorer** (per-facility burst weights). |
| TomerGamerTV → loki-cmyk / KimochiDesu sweepy | `LK\constants\scoring_constants.py` | Same burst weights as Tomer (`0.16, 0.16, 0.16, 0.06, 0.11`), plus **purple (Extreme) bursts** after the overhaul. |
| samsulpanjul | – | The only bot in its family with Unity code (`SP\scenarios\unity.py`). Kisegami/umamusume-auto-train and the other v1 clones have none. |
| AkiraVD | – | Started from samsulpanjul, but the Unity and Trackblazer code is its own. |
| UMAT (Kisegami) | README | Trackblazer runs "through API Mode". Its item rules are ideas only. |

---

## 2. Unity Cup (Aoharu): per source

### 2.1 AkiraVD (MIT, post-overhaul, Steam Global)

**What it does (FACT):**
- Reads three counts per facility, `{"spirit", "burst", "burst_ex"}`, by template-matching three icons in the support column: `AK\core\state.py:826-865` (`check_unity_icons`). Hits closer than 25 px are merged. Thresholds: `SPIRIT_GAUGE_CONFIDENCE = 0.60` (`state.py:732`).
- Scoring, `AK\core\logic.py:393-434` (`unity_bonus`):
  - gauge term: `min(spirit * SPIRIT_GAUGE_POINTS, SPIRIT_BURST_POINTS * MAX_GAUGE_FRACTION)`, dropped in the Finale;
  - burst term: `burst * SPIRIT_BURST_POINTS + burst_ex * SPIRIT_BURST_EX_POINTS`;
  - in Senior (not the Finale) the burst term is scaled by `min(1.0, max(0.0, base_score) / STRONG_TRAINING_SCORE)`. This is "save bursts for already strong trainings" (`_save_bursts`, `logic.py:387-391`).
- Constants:
  - `SPIRIT_GAUGE_POINTS = 1.0`, `SPIRIT_BURST_POINTS = 2.0`, `SPIRIT_BURST_EX_POINTS = 3.0`, `BURST_ENABLED_STATS = []` (`state.py:64-67`, config `unity` block, `config.template.json:110-115`);
  - `MAX_GAUGE_FRACTION = 0.75`, `STRONG_TRAINING_SCORE = 2.0` (`logic.py:170-181`);
  - the stat-gain term is multiplied by `BURST_GAIN_MULTIPLIER = 1.5` or `BURST_EX_GAIN_MULTIPLIER = 2.0` (`logic.py:193-194`, used at `:358-362`).
- The comment at `logic.py:173-182` explains the cap: four charging gauges once scored 4.00 against a ready burst at 2.00, so "charging must never outrank firing".
- **Extreme-burst overrides** (`has_extreme_burst`, `best_extreme_burst`, `logic.py:365-385`). An Extreme burst bypasses:
  - the failure cap (`logic.py:27, 47, 134, 643, 988, 1210`);
  - the low-energy rest (`logic.py:33-37`);
  - "thin board" rests (`:61-65`) and rest-on-weak-board (`:916`);
  - Recreation (`should_recreate`, `:1105`).
- On a debuffed turn, `peek_for_opportunity` (`AK\core\execute.py:375-395`) opens the training screen before going to the Infirmary. If an Extreme burst (or a URA duel) is there, the infirmary waits.
- Team races: the screen flow only, at `AK\core\execute.py:1607-1636`. The only rule is to press the toggling Unity Cup button only while `begin_showdown` is absent (`AK\docs\screen-map.md:584-593`). The opponent is whatever is preselected. There is no opponent scoring.
- `AK\docs\screen-map.md:544-600`: Unity adds an "N turn(s) Until the Unity Cup" box below the goal box. Race day reads `GOAL`, and the year banner is shifted.

**Screen data needed:** per-facility spirit-gauge, ready-burst and Extreme-burst icon counts; the year; the base training score.
**Quality:** live-tested on Global, every constant has a reason written next to it, tests exist (`AK\tests\test_extreme_burst.py`). *Opinion:* the best small, portable Unity scorer. It does not model team rank, facility level from team rank, or opponent choice.

### 2.2 steve1316 (GPL-3, post-overhaul, Android) and lhceist41

**What it does (FACT):**
- Gauge reader: `ST\utils\CustomImageUtils.kt:1251-1301` (`analyzeSpiritExplosionGauges`).
  - It returns `numGaugesCanFill`, `numGaugesReadyToBurst` and `numGaugesReadyToExtremeBurst`.
  - "fillable" means the gauge's bright-blue outline is present (HSV hue 100-120, sat ≥ 185).
  - Templates are matched at 0.80, "at 0.9 they coin-flip".
  - Only hits in the top 55 % of the screen count (`supportColumnMaxYFraction = 0.55`), so the facility buttons' chevron badges are ignored.
- Scoring mode: Junior and Classic use `TrainingScoringMode.UNITY_CUP`. Senior uses the standard scorer plus the Extreme bonus (`ST\bot\campaigns\UnityCupTraining.kt:57-84`).
- `ST\bot\Training.kt:813-924` (`scoreUnityCupTraining`), in order:
  1. `calculateStatEfficiencyScore`;
  2. Extreme: `unityExtremeBurstBaseBonus + count * unityExtremeBurstPerGaugeBonus`;
  3. burst: `unityBurstBaseBonus + n * (unityBurstPerGaugeBonus - unityBurstEnergyPenaltyPerGauge)`, plus facility preferences: SPEED +200; WIT +200; STA/PWR +150 if `currentStat < target * 0.8`; GUTS +100 if ≥ 2 fillable gauges, else −50;
  4. fill: `unityFillBaseBonus + n * (unityFillPerGaugeBonus - unityFillEnergyPenaltyPerGauge)`, plus `juniorEarlyGameFlatBonus` in Junior;
  5. relationship × `relationshipScale`;
  6. rainbow `rainbowPerInstanceBase * decay^i` (after Junior).
- Defaults, `STS\Types.kt:213-229`:
  - `juniorEarlyGameFlatBonus = 100.0`, `relationshipScale = 1.5`;
  - `unityFillBaseBonus = 60.0`, `unityFillPerGaugeBonus = 40.0`;
  - `unityBurstBaseBonus = 800.0`, `unityBurstPerGaugeBonus = 400.0`;
  - `unityExtremeBurstBaseBonus = 2000.0`, `unityExtremeBurstPerGaugeBonus = 1000.0`;
  - both energy penalties `0.0`.
- Failure gate, `Training.kt:981-988` (`burstExemptFailureChance`): an Extreme burst sets the ceiling to 100. A normal burst sets it to `maxOf(base, burstMax)`, where setting `unityCupBurstMaxFailureChance` defaults to 0 (off) (`Training.kt:233`).
- Optional gates:
  - `burstAllowedForStat` (`:1090-1091`): after Junior, bursts count only on the top-3 priority stats;
  - `extremeBurstAllowed` (`:1113`): the Extreme burst needs `mainStatGain >= unityCupExtremeBurstMinStatGain` (default 0).
- Team races, `ST\bot\campaigns\UnityCup.kt`:
  - opponents are tried top to bottom;
  - one is accepted if the confirmation shows **≥ 3 double circles** (`analyzeOpponentRacePrediction`, `:229-238`);
  - otherwise the 2nd allowed opponent is the fallback (`:122-140`);
  - optional `unityCupAvoidEliteTeam` (`:87-88`) "keeps the strengthened Team Zenith (and its '+' sparks) out of the finals";
  - a lost Unity Cup race does not end the career; Try Again is used (`:193-222`).
- lhceist41 variant: `LH\bot\campaigns\UnityCup.kt:49-61, 158-196`. Score = `doubleCircles * 2 + singleCircles`, clamped to 5 slots. A row is accepted if `confidentWinPredictionScore = 6`, else the best score seen is raced. The owner's old bot uses the same rule (see 2.10).

**Screen data needed:** the gauge icons as above; projected stat gains; stat targets; relationship bars; on the team-race confirmation, the per-race prediction marks (◎/○).
**Quality:** large tested codebase, actively maintained. *Opinion:* the constants live on steve's stat-efficiency scale (hundreds), so they cannot be lifted as numbers. The structure is the valuable part: the Extreme > burst > fill order, the Senior switch, and the failure-ceiling exemption. GPL-3.

### 2.3 samsulpanjul (custom licence, post-overhaul, Steam Global)

**What it does (FACT):**
- Reader, `SP\core\state.py:192-210`. It counts `unity_trainings` (white-flame icons) and `unity_gauge_fills` (an unfilled-gauge icon 0-100 px below a training icon), plus spirit and extreme explosion icons.
- `SP\core\trainings.py:635-668` (`unity_training_score`):
  - `year_adjustment`: Junior −0.25, Classic +0.1, Senior/Finale +0.35. Note: `readmes\LOGIC.md:280-310` says −0.35/0/+0.35, so the doc is stale;
  - Finale: `(unity_trainings * 0.2 + unity_gauge_fills) * 0.05`;
  - otherwise: `unity_gauge_fills * (1 - year_adjustment) + unity_trainings * 0.1`;
  - bursts: `spirit_explosions * (1 + year_adjustment) * (1 + priority_adjustment)`;
  - Extreme: `extreme_spirit_explosions * (2 + year_adjustment) * (1 + priority_adjustment)` (divided by `1+|adj|` when the stat priority is negative);
  - added to the training score × `SCENARIO_GIMMICK_WEIGHT` (`config.template.json:77`, default `1.0`; `trainings.py:624-633`).
- Wit energy value counts bursts: `wit_raw_energy += unity_spirit_explosions * 5` and the same for Extreme (`SP\core\strategies.py:336-339`).
- Opponent choice, `SP\scenarios\unity.py:15-27, 77-121`. For each of the three teams it opens the matchup screen and sums affinity icons `affinity_0..3` (scored 0-3) over the races. It takes the first team with score `> UNITY_MINIMUM_MATCHUP_SCORE = 8`, else the best. It stops early if more than 4 `affinity_3`. When an S/S+ "zenith" opponent is shown, it races directly.

**Quality:** simple, readable. *Opinion:* the year-phase idea (fills early, bursts late) matches every guide and is the core of most other scorers. The licence does not grant copying, so take ideas only.

### 2.4 Magody/Umaplay (no licence, **pre-overhaul**, Steam Global; ivanbarreto is a clone)

**What it does (FACT):**
- Support detection by YOLO. Each support has `spirit_color` white/blue and `flame_type` `filling_up`/`exploded` (`UP\core\actions\unity_cup\training_check.py:280-333`).
- Values (defaults, `UP\core\settings.py:112-139`):
  - `whiteSpiritFill 0.4`, `whiteSpiritExploded 0.13`;
  - `whiteComboBase 0.2 + whiteComboPerFill 0.25 * n_fill` when ≥ 2 white are filling; `whiteComboExplodedTiny 0.01`;
  - `blueSpiritEach 0.5`; `blueComboPerExtraFill 0.25 * (n_blue_fill - 1)`;
  - `rainbowCombo 0.5 * (rainbows - 1)` when ≥ 2.
- Hints: 0.50 on blue/green bond cards, 0.25 on orange/max cards; only the best hint counts per tile (`training_check.py:69-70, 250-271`).
- The director (Kashimoto) by bar colour: blue 0.25, green 0.15, orange 0.10, yellow 0 (`:17-23`).
- Risk relax: the failure ceiling is multiplied by 2.0 at SV ≥ 7, 1.65 at > 5.5, 1.5 at > 5, 1.35 at ≥ 4.5, 1.25 at ≥ 3.5, 1.1 at ≥ 2.5 (`:335-349`).
- Policy, `UP\core\actions\unity_cup\training_policy.py:132-292`:
  - `burst_allowed_stats` default `["SPD","STA","PWR","WIT"]` (no Guts). A blue burst on a disallowed or capped stat removes the blue value and **blocks the tile** (`:253-270`);
  - deadline boost: blue × 2.0 within `preSeniorNovEarlyTurns = 4` turns before Senior Early Nov, and × 3.0 in the last `finalSeasonExplodeLastTurns = 2` turns (`:148-156, 285-292`);
  - the rest is the URA ladder with thresholds 3.5 / 2.5 / 2.0 / 1.75 (`:48-51`);
  - `WEAK_TURN_SV` for unity_cup is 1.75 and `RACE_PRECHECK_SV` is 4.0 (`UP\core\settings.py:194-201`).
- Team races: a fixed slot per race, `opponentSelection {"race1": 2, "race2": 1, "race3": 1, "race4": 1, "defaultUnknown": 1}` (`settings.py:132-138`; used at `agent.py:514-544`). The race index comes from the date. Preseason dates are Junior Late Dec, Classic Late Jun, Classic Late Dec, Senior Late Jun (`UP\core\utils\race_index.py:120-125`).

**Quality:** many tunables, pre-overhaul, archived 2026-04-24 per the owner's notes (`OWN\docs\UMABOT_HANDOFF.md:99`). *Opinion:* worth taking: the combo bonus for ≥ 2 white flames, the burst allowlist, and the deadline boost ("spend a held burst before it is lost"). It has no Extreme handling. No licence: ideas only.

### 2.5 shiokaze UAT and TomerGamerTV / loki-cmyk (no licence; CN and Global, screen)

- **shiokaze (FACT):** if a card can still raise its Aoharu gauge (arrow icon present and gauge not full, `UAT\scenario\aoharuhai_scenario.py:111, 157, 214`), the card's score gets `+1` (date ≤ 24), `+0.5` (≤ 48), else `+0.1` (`UAT\script\cultivate_task\support_card.py:14-22`). Opponents come from a fixed per-round config, `preliminaryRoundSelections` (`UAT\scenario\configs.py:27-42`).
- **TomerGamerTV (FACT):**
  - "special training" (gauge raise) is weighted per period (`TG\script\cultivate_task\support_card.py:16-44`). Two default tables in the same repo disagree: `0.095` there vs `[0.15, 0.12, 0.09, 0.07, 0]` in `cultivate.py:503`;
  - spirit-explosion weight per facility `[spd 0.16, sta 0.16, pwr 0.16, guts 0.06, wit 0.11]` (`TG\context.py:61`);
  - a Wit burst counts double when energy is 10-80, and 0 when > 80 or < 10 (`cultivate.py:680-697`);
  - from turn 46 every burst bonus is reduced by `min(30, d - 45)` % (`cultivate.py:699-711`).
- **loki-cmyk sweepy (FACT, post-overhaul):**
  - `DEFAULT_PURPLE_SPIRIT_EXPLOSION = (0.24, 0.24, 0.24, 0.09, 0.165)` = 1.5 × normal (`LK\constants\scoring_constants.py:13-16`);
  - on non-Wit facilities, energy ≥ 90 multiplies burst weights by 1.1 and energy 40-50 by 0.9;
  - a Wit burst at energy 10-80 adds a further `se_w * 1.37`;
  - Wit gauge-raise multipliers are `(1.57, 1.37)` in Junior and Classic (`LK\scenario\aoharuhai\scoring.py:8-114`).
- *Opinion:* the per-facility burst weights (Guts low, Wit mid) and the "Wit burst is an energy tool" rule are good ideas and agree with the owner's research (U11, below). The late-burst decay contradicts AkiraVD, Magody and samsulpanjul, which value bursts more later. It reflects a different belief, not a bug.

### 2.6 auto-derby (MIT, JP original Aoharu, 2024)

- Partner score adds `+7` if the partner is "has_training and soul < 1" (gauge still filling) and `+4` if `has_soul_burst`, before year 4 (`ND\single_mode\training\partner.py:45-64`).
- Team race: it tries opponents 0, 1, 2 in turn. It keeps the first whose confirmation shows **≥ 3 races** predicted ◎ (HONNMEI) or ○ (TAIKOU), else the last one tried (`ND\jobs\nurturing.py:254-281`).
- *Opinion:* simple and old. The opponent rule is the same family as steve's and lhceist41's.

### 2.7 MQA (GPL-3, game API, post-overhaul): ideas and facts only

- FACT, from live captures:
  - team-race turns `{24: 300, 36: 402, 48: 600, 60: 806, 72: 1000}` (turn → race_set_id) (`MQ\scenarios\unity.py:216`);
  - 10-racer formation `(sprint 1, mile 2, medium 3, long 3, dirt 1)`, each distance 1-3 racers (`:222-228`);
  - Unity stat caps `DEFAULT_STAT_CAPS = (1300, 1300, 1300, 1300, 1800)` "per master.mdb single_mode_scenario id 2" (`:44`).
- Phase weights (`:79-83`):
  - early: arrows 1.00, building 0.75, rainbow 1.25, burst 3.0, soul_build 0.70;
  - mid: 1.00, 1.00, 1.50, 3.0, 0.60;
  - end: 0.75, 0.25, 2.00, 3.0, 0.20.
- `_soul_build_score` sums `tier/5` over teammates still building a gauge, where the game reports tiers 1-5 (`:120-136`).
- Rest rule: train only below `unity_failure_max` 8 %. Exceptions: a Wit training with ≥ 2 rainbows after turn 32, or any training with ≥ 2 soul bursts (`:138-160`).
- Opponent: `favorability * 1000 - win_up_rank`, "aggressive" (`:373-390`). That needs API data we cannot see.
- *Opinion:* the turn list and the caps are useful facts. The phase weights are a sensible table to start from. The input model is not ours.

### 2.8 umasim (AGPL-3, JP simulator, original Aoharu)

- FACT, data tables in `MS\scenario\aoharu\AoharuStore.kt`:
  - `aoharuTrainingCharaData` (`:40-76`): the flat bonus a facility gets by **number of Aoharu-icon members** (count 1-5) and for a burst (counts 6 and 7 = linked character). Example, Speed: count 5 → `Status(7, 0, 3, 0, 0, 3, -4)`, burst → `(15, 0, 7, 0, 0, 0, -5)`, linked burst → `(20, 0, 10, ...)`;
  - `aoharuTeamStatusRank` (`:114-123`): rank → stat threshold → **training level**. S 610 → Lv5, A 510 → Lv4, B 420 → Lv3, C 340 → Lv3, D 260 → Lv2, E 200 → Lv2, F 150 → Lv1, G 0 → Lv1. `maxBonus` is 50 from rank B up;
  - `aoharuBurnTeamData` (`:106-112`) and `aoharuTrainingTeamData` (`:78-104`): stat gains for team members.
- The burst bonus adds the burst table on top, and link characters add +1 per stat (`MS\scenario\aoharu\AoharuCalculator.kt:21-42`).
- AI weights, `MS\ai\FactorBasedActionSelector2.kt:283-303`. The default `aoharuFactor(turn, aoharuTrainingCount)` per icon member is:
  - level < 4: 15 / 10 / 5 / 0 for turn ≤ 24 / ≤ 36 / ≤ 48 / later;
  - level == 4 (next train bursts): 10;
  - else: 3 / 2 / 1 / 0.
- Optuna-tuned sets (`:164-258`) give, for example, 10.9 / 12.3 / 13.7 / 9.4 when level < 4, and 7.9 at level 4.
- *Opinion:* the only source whose Aoharu weights were tuned by simulation. It is JP pre-overhaul data and AGPL, so take ideas and verify the tables against Global master.mdb. The rank → level table agrees with the owner's video research (U3, below).

### 2.9 hzyhhzy UmaAi

FACT: the master branch simulates the Mecha scenario (`UA\UmaSimulator\Game\Game.h:42, 114`). It has no Aoharu or Climax code (grep). *Opinion:* skip for these two scenarios.

### 2.10 Owner's old bot (OWN)

- FACT, `OWN\uma_bot\game\knowledge.py:392-411`:
  - `UNITY_TEAM_LEVEL = {"F": 1, "G": 1, "E": 2, "D": 2, "C": 3, "B": 3, "A": 4, "S": 5}`, the same as umasim's table;
  - `unity_turn_value` (uma.guide) = `friendship * (2 if Senior else 1) + unity_support * (0.5 if Senior else 1) + unity_other * 0.5 + hints + wit + bursts * 2`.
- Opponents (`OWN\uma_bot\game\decide\dialogs.py:79-120`): tried top to bottom, accept a score ≥ 6 (◎ 2, ○ 1, △ 0, × −1), else race the best seen.
- `OWN\docs\research\unity_cup.md` holds 28 video-sourced rules (U1-U28) with sources and confidence. Key rules:
  - U11: press a normal burst on sight on a wanted stat; a Wit burst only when energy is the problem;
  - U12: take a large Extreme burst (about +60 on a wanted stat) at once; otherwise save until summer or the main facility at Lv4;
  - U14-U15: pick the top opponent at least 4 times;
  - U18: the elite round needs ≥ 1 Extreme burst;
  - U21: 10+ bursts gives the gold scenario skill;
  - U23: no extra races in Unity.
- Numbers table: Unity bonus cap 50 per training; burst base +22 Spd/Pow/Sta, +21 Guts, +17 Wit; caps 1300 (Wit 1800).

---

## 3. Trackblazer (MANT / Climax): per source

### 3.1 AkiraVD (MIT, Steam Global, played end to end on 2026-09-18, parked 2026-09-21)

**What it does (FACT):** `AK\core\trackblazer.py` (data and arithmetic only, still live):
- `POINTS_BY_GRADE = {"G1": 100, "G2": 80, "G3": 60, "OP": 40, "Pre-OP": 20}` (`:36`), from master.mdb `single_mode_free_win_point`.
- `PLACEMENT_KEPT = {1: 1.0, 2: 0.6, 3: 0.4, 4: 0.2, 5: 0.2}`, `PLACEMENT_KEPT_TAIL = 0.1` (`:57-58`). Confirmed on screen: a G3 paid 60/36/24. "the guides' 0.6/0.3 for 3rd and 4th-5th is definitively wrong" (`:38-56`).
- `BASE_REWARD` stats/SP: G1 10/35, G2 8/25, G3 8/25, OP 5/15, Pre-OP 5/10 (`:76-82`). These came from daftuyda (gametora) with permission, and "Treat them as indicative". Scaled by race bonus with `floor(round(v*(1+bonus), 6))` (`:85-110`).
- `COINS_BY_PLACEMENT = {1: 100, 2: 60, 3: 60, 4: 30, 5: 30}`, tail 0, flat across grades (`:112-117`).
- `TARGETS = {"turf": {"junior": 60, "classic": 300, "senior": 300}, "dirt": {"junior": 30, "classic": 200, "senior": 300}}` (`:121-124`).
- `CLIMAX_VP = {1: 10, 2: 8, 3: 6, 4: 4, 5: 3, 6: 3, 7: 2, 8: 2, 9: 2, 10: 1, 11: 1, 12: 1, 13: 1}` (`:128-129`), checked live.
- `affordable(coins)` returns items "dearest first" because "coins expire with the career" (`:205-213`).

`AK\data\trackblazer_shop.json`:
- 53 items generated from master.mdb `single_mode_free_shop_item` and `_effect`, with costs, effects and hold limit 5;
- `restock_turns: 6`, windows "turns 13-18, 19-24, 25-30 ... 73-78";
- "Restocks ADD to the shelf; the per-row 'N turn(s)' is that item's expiry";
- `win_item_turns: 3`; discounts 10-20 %;
- `Energy Drink MAX EX` is flagged `"trap": true`. See §6.1.

`AK\core\parked\shop_choice.py`, a pure buyer (`plan`, `:218-245`):
- greedy on value per coin, within coins; unknown, trap and zero-value rows are skipped;
- values in stat points (`:38-121`): `FACILITY_LEVEL = 40.0`, `ENERGY_POINT = 1.0`, `MOOD_LEVEL = 8.0`, `MEDIAN_TRAINING_GAIN = 15.0` (measured over 555 trainings), `TRAINING_ENERGY = 21.0`;
- `no_fail` 6/turn, cure 10, gain_condition 6, bond `amount*0.6`, shuffle 3; race and fan bonus are rated low;
- a stat item for a capped stat is worth 0 (`:124-134`);
- **measured megaphone effect** (`:101-121`): +40 % multiplied final gains ×1.4, scaled skill points too, and did not touch energy cost or failure.

`AK\core\parked\shop.py` and `trackblazer_mode.py`, decision parts:
- one shop visit per turn, noted before trying (`shop.py:320-327`);
- skip reading the shelf if coins < cheapest item (`:364-377`);
- use only the flat stat items at purchase and store everything else (`:200-212, 389-391`);
- the scheduled race is handled **before** the shop visit, because the shop on a race turn caused a 302-loop (`trackblazer_mode.py:70-107`).

`AK\core\epithets.py:60-148`: 40 epithets with `VALUE` per stat (+5/+10/+15 to two random stats), `HINTS`, `CHAINED`, and a hand-written `RULES` table (kind, argument, wins) matched against the race list. Names and conditions come from master.mdb text categories 130/131 with `nickname.scenario_id = 4`.

`AK\server\race_plan.py:1-77`: a race-schedule planner modelled on daftuyda but built from master.mdb.
- It commits to epithet targets, reserves those races, then fills the rest in calendar order.
- `MAX_CONSECUTIVE = 3` thins filler only; `DEFAULT_FLOOR = "b"` aptitude; `SPARK_GRADES = ("G1",)`.
- "races are not scored at all", because per-race stat data is not in master.mdb.

`AK\docs\screen-map.md`:
- `:1457-1530`: what the game itself says, lobby HUD "<Year> Result Pts", the Best Umamusume Award;
- `:1784-1830`: shop layout; the shelf shows 7 of 53; names are stat-prefixed;
- `:2098-2210`: race rows carry grade, pts, coins, fans and aptitude chips; "VS RIVAL RACE!" ribbon; Climax race day shows "TS Climax Races Underway"; **Climax races pay no coins** (balance 1,033 before and after).

**Screen data needed:** the Result Pts badge; the coin balance; shop rows (name, cost, turns left); race rows (grade, +pts, +coins, fans, aptitude chips, rival ribbon); the inventory.
**Quality:** the best-measured source; everything is either master.mdb data or a live check. *Opinion:* port the data and arithmetic as-is. The buyer is a good pure function, but its policy (facility level rated highest) disagrees with every guide and with steve. Re-weight it (§5).

### 3.2 steve1316 (GPL-3, Android, the most complete Trackblazer brain)

**What it does (FACT), all in `ST\bot\campaigns\Trackblazer.kt`:**
- **Turn decision** (`decideNextAction`, `:1341-1505`), in order:
  1. Summer (Jul/Aug in Classic and Senior): train if energy > `forceTrainEnergyFloor` (20);
  2. Finale `date.day >= 73`: train;
  3. pinned recreation;
  4. energy ≤ 10 and ≥ 3 consecutive races: a scheduled or goal race still runs; else use a conserved energy item; else rest ("avoid -30 stat penalty");
  5. user-picked race;
  6. smart-solver race;
  7. optional "Irregular Training" (a pre-scan in Classic and later; train instead of race when the main gain ≥ `minIrregularGain` 30);
  8. base logic.
- **Race filter and pick** (`:649-672`, `:826-845`):
  - Junior: only G1/G2/G3;
  - after Junior with ≥ 3 consecutive races: only G1/G2/G3;
  - solver picks bypass the filters;
  - sort by **rival first**, then distance/surface preference match, then grade (G1 = 1 ... Pre-OP = 5).
- **Consecutive races** (`shouldAllowConsecutiveRace`, `:920-1000`):
  - block when energy ≤ 1 and ≥ 3 in a row;
  - allow when `count < limit + 1` (`trackblazerConsecutiveRacesLimit` 3), or when 1 turn is left before a mandatory race, or in **Late December**.
- **Shop** (`buyItems` `:1679-1776`, `getPriorityList` `:1783-1861`). Priority order:
  1. Good-Luck Charm, Master hammer, Artisan hammer, Glow Sticks, Royal Kale Juice, Grilled Carrots, Rich Hand Cream, Miracle Cure;
  2. Scrolls, then Manuals (Spd → Wit);
  3. Vita 65/40/20, Berry and Plain cupcakes;
  4. Empowering, Motivating, ankle weights of the top-3 stats, Coaching, Reset Whistle;
  5. other cures;
  6. Training Applications for the top-3 stats;
  7. Energy Drink MAX / MAX EX;
  8. condition items.
- Hold caps: 5 for most items. Condition items: 1 only if the condition is active or missing. Miracle Cure and Rich Hand Cream: up to 5 ("we will be racing above the consecutive race limit often").
- Shop checks: after G1/G2/G3 races (`trackblazerShopCheckGrades`), every 3rd race (`shopCheckFrequency`).
- **Item use** (`handleInlineUsage`, `:2755-2998`):
  - ankle weight matching the selected training;
  - Charm only if the selected training's failure ≥ 20 % and the gain is not low;
  - energy items at energy ≤ `trackblazerEnergyThreshold` 40, keeping `trackblazerEnergyItemReserve` 1 (lowest tier first);
  - Royal Kale only if energy ≤ 20, or a cupcake is held, or mood is Awful. Then a cupcake is used in the same pass to cancel the −1 mood (keep `trackblazerCupcakeReserve` 1, Plain preferred);
  - mood item if mood ≤ Normal and energy < 70;
  - megaphone only when none is active; skip if mood < Normal and main gain < 15; pick the best tier whose threshold is met (`MegaphoneSelection`, `:92-121`).
- **Race items** (`useRaceItems`, `:2391-2498`):
  - no items before day 13; one hammer per day;
  - "conservation" from day 65 (`raceItemConservationStartDay`, "the turn right after Senior Year Summer");
  - Master hammer on G1/G2; from day 65 only the surplus above `trackblazerMasterHammerFinaleReserve` 2; in the Finale on G1 only, rationed over days 73-75;
  - Artisan from day 65 needs stock ≥ 3 for G3 and ≥ 2 for G2;
  - Master preferred in the Finale, Artisan before;
  - Glow Sticks when fans ≥ 20000, keeping 1 for day 75.
- `ST\types\TrackblazerShopList.kt:139-199`: the item table (price, effect, quick-use flag, category). It lists **"Wit Ankle Weights"**, which the master.mdb lists do not have (§5, Conflicts).

**Screen data needed:** date and day number; energy; mood; conditions; inventory (synced from the Training Items dialog); shop rows and coins; race rows with rival label, fans and grade; consecutive-race count; the selected training's main gain and failure.
**Quality:** very thorough, many settings, unit tests (`TrackblazerMegaphoneTest`, `TrackblazerShopEntryTest`). *Opinion:* this is the rulebook for item **use** and race filtering. Its purchase priority is a flat list, so it buys what it can afford in list order and has no coin budgeting. GPL-3: re-implement the rules, do not paste the code.

**lhceist41 additions (FACT):**
- `isInPreSummerCampPrepWindow` (`LH\bot\campaigns\Trackblazer.kt:1344-1349`): Classic or Senior **June** moves Megaphones, Ankle Weights, Reset Whistles and the Kale + Plain Cupcake pair to the top of the list (`:1255-1267`).
- Energy Drink MAX EX was removed from the buy list because "nothing consumes it" (`:1327-1333`).
- `isRaceCommitmentTurn` (`:798-806`).

### 3.3 auto-derby (MIT, JP MANT, 2024): the most principled item economics

**What it does (FACT):**
- Race score for Climax, `ND\single_mode\race\race_score.py:88-102`:
  - if points are below target, add `grade_point * interpolate(turn % 24, ((1, 0.1), (24, 0.4)))`, so points matter more as the year ends;
  - always add `shop_coin * 0.02`;
  - consecutive-race penalty `interpolate(count, ((2, 0), (3, 5), (4, 25), (5, 50)))` (`:104-112`).
- `target_grade_point()` = `(60, 200, 300, 0)[year - 1]` (`ND\single_mode\context.py:355-358`).
- **Buying** (`ND\jobs\nurturing.py:38-75`): sort shelf items by `exchange_score - expected_exchange_score` and buy while it is positive, within coins and max quantity.
  - `exchange_score` (`ND\single_mode\item\item.py:193-391`) is the item's marginal value. It counts:
    - stat value as a training score;
    - energy × (1.0 → 0.2 over the career);
    - training level `(lv_after - lv_before) * interpolate(t, ((1, 60), (25, 40), (49, 30), (72, 10)))`, × `1.4 ** (target - before)` if below the target level;
    - max energy `× (4 → 0.1)`;
    - the 90th percentile of its effect on recent and current trainings and races;
    - +10 for a race-reward buff > 30 % if none is held;
    - condition values by turn, e.g. Fast Learner `2000*0.1*0.5`, Charming 15 → 0;
    - cure values (only the best one);
    - friendship.
  - It is then discounted by quantity already held (0 → −100 % at max).
  - `expected_exchange_score` (`:393-432`) is the opportunity cost: `price * 0.8`, plus `interpolate(coins, ((0, 10), (150, 0), (500, -0.9*ret)))`, discounted by turn (`0 → -0.9` at turn 73). Rich and late means buy more freely.
- **Using** (`ND\single_mode\item\plan.py:21-101`): for each candidate command, search item combinations within a time budget. An item is used if its effect-score delta on that command ≥ `expected_effect_score` = `original_price * 0.8`, decaying by turn and held quantity (`item.py:151-191`). Order: no-fail and energy first, buffs next. `should_use_directly` (`item.py:434-456`) uses stat and level items at once.
- Rival races: `ND\single_mode\rival_race.py` plus `ND\data\single_mode_rival_races.jsonl` (1401 JP rows: turn, race, character ids).
- Data: `ND\data\single_mode_races.jsonl` has per-race `gradePoints` and `shopCoins` for all 18 places (§6.2); `single_mode_items.jsonl` has 53 items (JP).

**Screen data needed:** the same as steve, plus a training preview good enough to re-score with an item applied (the bot recomputes gains with buffs).
**Quality:** elegant and general. *Opinion:* the best design to copy for "what to buy and when", because it prices every item against what the bot would otherwise do. MIT. It is JP data and 2024, so the numbers need re-tuning.

### 3.4 daftuyda Trackblazer scheduler (no licence; data and solver)

**What it does (FACT):**
- MILP in the browser (GLPK.js) over 75 race windows (`DT\solver-browser.js`).
- `BASE_REWARD` G1 10/35/10000 fans, G2 8/25/6000, G3 8/25/4500, OP 5/15/2400, Pre-OP 5/10/1300 (`:23-29`).
- Defaults (`:232-250`): `race_bonus_pct 50`, `stat_weight 1`, `sp_weight 1`, `hint_weight 8`, `epithet_multiplier 1`, `three_race_penalty_weight 3.0`, `race_cost 100` (% of a G2/G3 race's value, `:291-300`), `threshold 'C'` aptitude.
- `DEFAULT_SUMMER_BLOCKS` are windows 12-14 and 36-39, 60-63 (`:161-167`).
- Late-December windows `23, 47, 71` carry no 3-race penalty (`:669-676`).
- `forced_climax`: the chosen distance or surface must lead every rival type by ≥ 2 races, "The +2 buffer covers the untracked debut race" (`:915-943`). This encodes the belief that the Climax race type follows the type raced most. Unverified (§5).
- Data: `races.json` (402 rows: period, year, name, grade, distance, surface, track, length, fans), `epithets.json`, `debut_races.json` (per-character debut).

*Opinion:* the race and epithet data is the community table AkiraVD imported with permission. Re-derive races from master.mdb (our plan) and use this only to cross-check. The solver idea (an ILP over windows with a streak penalty) is good. No licence, so ask the author before copying.

### 3.5 umasim (AGPL-3, JP simulator)

FACT:
- `MS\scenario\climax\ClimaxStore.kt:16-72`: the JP shop list with prices. It confirms the same 53-item structure, with only **four** ankle weights (Spd/Sta/Pow/Guts).
- `MS\scenario\climax\ClimaxCalculator.kt:32-48`: base race rewards (count, stat, SP) Pre-OP/OP `(1, 5, 20)`, G3/G2 `(1, 8, 25)`, G1 `(1, 10, 35)`, and `hp = -5` relative to normal ("HP:通常-15との差分").
- `MS\ai\ClimaxFactorBasedActionSelector.kt:200-277`: a **scripted per-turn buy plan**, JP names mapped by price:
  - turn 13: Grilled Carrots;
  - turns 25 and 49: Coaching Megaphone;
  - turns 45, 58, 69: Motivating Megaphone + (Good-Luck Charm if HP ≤ 30, else Vita 20 if ≤ 50);
  - turns 47, 60, 71: a Vita by HP (≤ 20 → 65, ≤ 40 → 40, ≤ 50 → 20);
  - summer camp turns 37-40 and 61-64: Reset Whistle if the best non-Wit training scores below expected; else Empowering Megaphone (if none active) + the matching ankle weight + vital;
  - turns 74, 76, 78: Master Cleat Hammer;
  - Plain Cupcake whenever coins > 150 and mood < 2;
  - held items are used at once.
- Race list: a fixed map turn → race (`:154-183`).

*Opinion:* a useful timing skeleton (megaphone just before summer, hammers for the three Climax races), tuned by simulation on JP. AGPL: ideas only.

### 3.6 Owner's old bot (OWN)

- FACT, `OWN\uma_bot\game\knowledge.py:415-460`:
  - `TB_TRAIN_OVER_RACE = 80` (a non-G1 race is skipped only for a training worth ≥ 80 stats with items; G1 needs 100);
  - `TB_SAVE_HAMMERS = 3`; `TB_FINAL_SHOP_COINS = 150` reserved on turns 49-72;
  - `shop_plan()` buys by guide tier, hammers first until 3 are held.
- `OWN\data\trackblazer_shop.json`: master.mdb items with guide tiers 0-4 and the 11 restock windows (13-18 ... 73-78).
- `OWN\docs\research\trackblazer.md`: 43 rules with video sources. The parts that matter most for a plug-in:
  - rule 12: race count target 35-41;
  - rule 13: epithet G1 > rival race > G1 > G2/G3 > OP;
  - rule 18: the 3rd race in a row gives about a 60 % mood drop and 15 % skin outbreak;
  - rule 19: a 4th race only at year end or with Miracle Cure + mood item + Vita held;
  - rules 26-28: summer camp kit; megaphones do not stack with each other but stack with ankle weights;
  - rules 31-36: always-buy and never-buy lists, holding targets, hammer reserve 2-3 into the Climax;
  - rule 42: the Climax is 3 training turns + 3 races, keep ≥ 80 coins (150 safer) for the pre-Climax shop.
- `OWN\docs\guide_strategy.md:19-28`: race every G1/G2/G3 on B+ aptitude from turn 16, break a streak after 3.

### 3.7 API bots and others (ideas only)

- **Icarus**, `IC\trackblazer_rules.py:8-221` (FACT):
  - shop tiers 1-8 (the same order as steve's list);
  - `RACE_ITEM_CONSERVATION_START_TURN = 25` (it says 65 "burned hammers freely ... arriving at the T74/76/78 climax with nothing");
  - `DEFAULT_MASTER_HAMMER_FINALE_RESERVE = 3`; Climax races are turns `(74, 76, 78)`;
  - race selection weights: rival `10000000` > grade `100000` > distance `10000` > surface `5000` > aptitude `100`;
  - `DEFAULT_CHAIN_TRAINING_THRESHOLD = 0.45` (a planned race is broken for training only if the training is clearly strong).
- **Icarus**, `IC\trackblazer_guide.py:6-35`: `race_bonus_target 50`, `target_races_typical 30`, summer camp turns `[37..40, 61..64]`, pre-summer turns `{31..35, 55..59}`, `pre_summer_reserve_coin 120`.
- **UMAT**, `UM\core\Trackblazer\items.py:59-61, 698-781` (FACT): `ts_climax_hammer_reserve_count: 3`. Before the Climax it fills the reserve with Master first, then Artisan, and buys a Master to replace an Artisan. During the Climax it buys a hammer if none is held.
- **MQA** `MQ\scenarios\mant_items.py` (1813 lines, API): not read in depth. Its inputs are server JSON.

---

## 4. Grand Masters

FACT: **no screen-based bot implements Grand Masters.** What exists:

| Source | What | Use |
|---|---|---|
| umasim `MS\scenario\gm\` (GmStatus, GmStore, GmCalculator) + `MS\ai\GmActionSelector.kt` (AGPL-3, JP) | The full scenario model. Three founders (goddesses) Red / Blue / Yellow with wisdom levels 0-5. Knowledge fragments fill an 8-slot table; pairs merge into tier 2 and tier 3 (`GmStatus.kt`, `addKnowledge`). Active wisdom: Red = training level up, Blue = hint frequency up, Yellow = all supports give friendship training (`GmStatus.kt` `trainingLevelUp`/`hintFrequencyUp`/`allFriend`). Wisdom effects per level in `GmStore.kt:19-35`. AI: `targetFounderSetting` = blue first, then yellow, then red (`GmActionSelector.kt:45-54`); activate wisdom when it is waiting (Red not on turns 20-23) (`:369-395`); score knowledge by type factor and founder target (`:454-484`); 7 tuned option sets with per-stat `knowledge*Factor` (`:56-330`). | **Ideas only.** The only real GM decision logic found. Verify every table against Global master.mdb when GM launches. |
| `OWN\docs\research\unity_cup.md` §Grand Masters, rules G1-G6 | Video rules. Blue (Godolphin) first; red (Darley) available every late December; yellow (Byerley) for summer. Slots 1 and 5 decide the top two colours. Blue activation = a hint on every card of the clicked facility. Level the goddesses evenly, end with all at Lv3 and one at Lv4. Caps 1500/1400/1500/1300/1300. | Rules to adapt. They agree with umasim's blue-first order. |
| UmaAi `UA\UmaSimulator\Game\Protocol.h:14-38` (`VenusDataSet`); ericsliu `A\ericsliu__st-2\uma_trainer\perception\carrotjuicer\schema\scenario_data.py:22-50`; Ceilopty `...\ura\gallop\SingleMode\Scenario\VenusDataSet.py` | Packet schemas: `venus_chara_info_array (chara_id, venus_level)`, `spirit_info_array (spirit_id, spirit_num)`, active effects with begin and end turn. | State field names for our own GM state model. No logic. |
| Magody/Umaplay, lhceist41 | Hits are only the "Goddess" epithet or race names. | Skip. |

*Opinion:* when GM reaches Global, build the plug-in from the owner's G1-G6 rules plus umasim's model, then tune it. Nothing is ready to port.

---

## 5. Cross-source facts, conflicts and gaps

**Agreed by at least 2 independent sources (FACT):**

| Fact | Sources |
|---|---|
| Result Pts by grade 100/80/60/40/20; placement 1.0/0.6/0.4/0.2/0.2/0.1 | AK `trackblazer.py:36,57-58`; ND `single_mode_races.jsonl` (e.g. `[60, 36, 24, 12, 12, 6, ...]`); OWN `knowledge.py:416-417` |
| Coins 100/60/60/30/30/0, flat across grades | AK `:116`; ND `shopCoins` on all 340 races; OWN `:431-432` |
| Shop restocks every 6 turns from turn 13; hold limit 5 | AK shop json; OWN shop json `lineups` |
| Megaphones 20 %×4, 40 %×3, 60 %×2 turns at 40/55/70 coins; ankle weights +50 % gain and +20 % energy for 1 turn at 50 | AK, ST, MS, OWN |
| Only four ankle weights (no Wit) | AK master.mdb json; MS `ClimaxStore.kt:65-68`; OWN rule 7 ("there is no Wit ankle weight") |
| Climax = three races, VP 10/8/6/4/3/3/2... | AK `:128`, live check |
| Unity team races at turns 24/36/48/60/72 (Junior Late Dec, Classic Late Jun and Late Dec, Senior Late Jun, final Senior Late Dec) | MQ `unity.py:216`; UP `race_index.py:120-125` |
| Unity facility level from team rank: G/F 1, E/D 2, C/B 3, A 4, S 5 | MS `AoharuStore.kt:114-123`; OWN `knowledge.py:393` |
| Unity stat caps 1300 (Wit 1800) after the July 2026 rebalance | MQ `unity.py:44` (master.mdb); OWN research numbers table |
| An Extreme burst sets failure to 0 and should override rest and failure gates | AK, ST, SP (all post-overhaul) |

**Conflicts:**
1. **Trackblazer targets.**
   - AK and OWN: Classic 300 (turf, confirmed on the How to Play page), dirt 30/200/300.
   - ND: `(60, 200, 300)` for everyone.
   - *Guess:* ND has no surface split and used the dirt or older JP value. Read the target from the HUD or master.mdb per surface.
2. **Race SP for OP/Pre-OP.**
   - AK/DT: OP 15, Pre-OP 10.
   - MS: both 20.
   - ND (general): 1st OP 35.
   - Not in master.mdb (AK `:62-75`). Treat as unknown until measured.
3. **Wit Ankle Weights.** ST `TrackblazerShopList.kt:193` lists it. master.mdb (AK) and the JP shop (MS) do not. *Guess:* steve's entry is wrong; harmless because it is never offered.
4. **Training Applications (+1 facility level, 150 coins).**
   - AK rates them the best value (`FACILITY_LEVEL = 40` stat points).
   - ND values a level at 60 early, falling to 10 late.
   - steve, Icarus and OWN put them near the bottom ("overrated", OWN rule 33).
   - *Opinion:* follow ND's turn-decaying value; that is what explains both camps.
5. **Burst timing.**
   - AK, Magody and samsulpanjul: worth more later (save for strong trainings, or spend before the deadline).
   - TomerGamerTV: decays from turn 46.
   - steve: normal bursts weighted only in Junior/Classic.
   - OWN U11: press a normal burst on sight on a wanted stat; U12: hold a small Extreme burst until summer or main facility Lv4.
   - *Opinion:* use the owner's rule. It is the only one from guides, and AK's `base_score` scaling implements it.
6. **Master hammer reserve for the Climax.** steve 2 (from day 65); Icarus 3 (from turn 25); UMAT 3; OWN 2-3 (hard minimum 2, ≥ 80 coins). Not settled. The owner's open question: does the pre-Climax shop reliably stock hammers?
7. **Climax turn numbering.** MS and IC use turns 74/76/78; AK's shop windows end at 73-78; steve uses `date.day >= 73` and finale days 73-75. *Guess:* steve's `day` counter differs from the 78-turn index. Pin our own index to the 78-turn calendar and test.
8. **Climax race type.** daftuyda forces "plurality + 2" of a distance or surface to choose the Climax type. OWN research rule R9 says "the finale distance follows the races run" (URA). Unverified on Global.

**Gaps (nobody covers):**
- Unity: reading team stat rank per facility, so the facility level is known (OWN plans it, nobody reads it).
- Unity: rearranging the team formation (only MQA, over the API).
- Unity: the elite-team round preconditions.
- Trackblazer: the "Best Umamusume Award" thresholds (AK screen-map `:1478-1482` names it only).
- Trackblazer: Fast Learner hat economics.

---

## 6. Ranked shortlist and port recommendations

Licence key for "port as-is": MIT may be copied with its notice. GPL-3 or AGPL-3 code copied in would put our bot under that licence. Unless the owner accepts that, re-implement from the description. No-licence repos are all rights reserved: ideas only. *Opinion, not legal advice:* plain numbers and game facts are not copyrightable expression.

### 6.1 Unity Cup

| # | Source | Port recommendation | Exact files / functions | Why |
|---|---|---|---|---|
| 1 | AkiraVD | **Port as-is** (MIT, with attribution) | `AK\core\logic.py` `unity_bonus` (:393-434), `_save_bursts` (:387-391), `has_extreme_burst` / `best_extreme_burst` (:365-385), constants :170-194; `AK\core\state.py:64-67`; `AK\core\execute.py` `peek_for_opportunity` (:375-395) | Post-overhaul, Steam Global, explained constants, Extreme overrides wired through rest, failure, recreation and infirmary |
| 2 | steve1316 + lhceist41 | **Adapt** (re-implement; GPL-3) | `ST\bot\Training.kt` `scoreUnityCupTraining` (:813-924), `burstExemptFailureChance` (:981-988), `burstAllowedForStat`/`extremeBurstAllowed` (:1090-1124); `ST\bot\campaigns\UnityCupTraining.kt:57-84`; `LH\bot\campaigns\UnityCup.kt:49-61,158-196` (opponent score ≥ 6) | Priority structure (Extreme > burst > fill, Senior switch, facility preference for bursts, optional top-3 gate); the best opponent rule |
| 3 | Owner's research | **Adapt** (own work) | `OWN\docs\research\unity_cup.md` U1-U28; `OWN\uma_bot\game\knowledge.py:392-411` | Guide-sourced timing rules (burst on sight, Extreme saving, opponent budget, no extra races) |
| 4 | umasim | **Ideas only** (AGPL) | `MS\scenario\aoharu\AoharuStore.kt:40-123` (tables), `MS\ai\FactorBasedActionSelector2.kt:283-303, 409-418` (`aoharuFactor`) | The only simulation-tuned weights by turn and per-member training count; the rank → level table |
| 5 | samsulpanjul | **Ideas only** | `SP\core\trainings.py:635-668`; `SP\scenarios\unity.py:15-27` | Year adjustment (fills early, bursts late); Extreme = 2 + adj; affinity-sum opponent rule |
| 6 | Magody/Umaplay | **Ideas only** | `UP\core\actions\unity_cup\training_check.py:280-333`; `training_policy.py:236-292` | White-flame combo bonus; burst allowlist (no Guts); deadline ×2/×3 so a held burst is not lost |
| 7 | TomerGamerTV / loki-cmyk | **Ideas only** | `TG\context.py:61`; `LK\constants\scoring_constants.py:13-16`; `LK\scenario\aoharuhai\scoring.py:78-105` | Per-facility burst weights; Extreme = 1.5× normal; a Wit burst is an energy tool at 10-80 energy |
| 8 | MQA | **Ideas only** (API) | `MQ\scenarios\unity.py:44, 79-83, 138-160, 216-228` | Phase weights table; turn list; caps; formation shape |
| – | auto-derby, shiokaze, UmaAi | **Skip** (superseded) | `ND\single_mode\training\partner.py:59-63`; `UAT\script\cultivate_task\support_card.py:14-22` | Too simple and pre-overhaul |

*Opinion, suggested plug-in shape:*
- **Scorer:** AK's `unity_bonus` on our training score, with the gauge-fill weight phased by year (SP/MQA/umasim all agree: high in Junior, falling after Classic) and a per-facility burst preference (steve and TG agree: Spd/Wit high, Guts low).
- **Hard rules:** an Extreme burst overrides failure, rest, recreation and infirmary; treat a ready normal burst as "use on sight on a wanted stat".
- **Team race:** score each opponent with lhceist41's rule (◎ 2, ○ 1, accept ≥ 6, else the best seen).
- **Facility levels:** read them from the team rank table.

### 6.2 Trackblazer

| # | Source | Port recommendation | Exact files / functions | Why |
|---|---|---|---|---|
| 1 | AkiraVD data + arithmetic | **Port as-is** (MIT) | `AK\core\trackblazer.py` (whole file: `points_for`, `coins_for`, `target_for`, `climax_vp`, `stats_for`, `skill_points_for`, `catalogue`, `item`, `affordable`); `AK\data\trackblazer_shop.json`; `AK\core\epithets.py` (`VALUE`, `HINTS`, `CHAINED`, `RULES`, `matches`, `satisfied`) | Every number is master.mdb or measured live |
| 2 | AkiraVD planner and buyer | **Adapt** | `AK\server\race_plan.py` (`plan`, `_thin_runs`, `totals`); `AK\core\parked\shop_choice.py` (`plan`, `score_row`, `_effect_value`) | A pure buyer and planner to start from; re-weight the facility level and energy values (Conflict 4) |
| 3 | auto-derby item economics | **Adapt** (MIT) | `ND\single_mode\item\item.py` `exchange_score`/`expected_exchange_score`/`effect_score`/`expected_effect_score` (:94-432); `ND\single_mode\item\plan.py` (`iterate`, `compute`); `ND\jobs\nurturing.py:38-75`; `ND\single_mode\race\race_score.py:88-112` | The only buy/use logic that prices items against the alternative, with turn and coin decay; re-tune for Global |
| 4 | steve1316 item-use and race rules | **Adapt** (re-implement; GPL-3) | `ST\bot\campaigns\Trackblazer.kt` `decideNextAction` (:1341-1505), `evaluateRaceSuitability` (:649-672), sort (:826-845), `shouldAllowConsecutiveRace` (:920-1000), `useRaceItems` (:2391-2498), `handleInlineUsage` (:2755-2998), `MegaphoneSelection` (:92-121) | Charm, Kale + cupcake pairing, megaphone tiers, hammer conservation, glow stick rules, streak exceptions (Late Dec, 1 turn before mandatory) |
| 5 | Owner's research | **Adapt** (own work) | `OWN\docs\research\trackblazer.md` rules 12-43; `OWN\uma_bot\game\knowledge.py:415-460` | Guide numbers: race count 35-41, buy lists, hold targets, Climax coin reserve |
| 6 | lhceist41 | **Ideas only** | `LH\bot\campaigns\Trackblazer.kt:1255-1267, 1327-1349` | June pre-camp shopping window; never buy Energy Drink MAX EX |
| 7 | umasim | **Ideas only** (AGPL) | `MS\ai\ClimaxFactorBasedActionSelector.kt:200-277` | Simulation-tested item timing skeleton (camp kit, whistle reroll rule, hammers on 74/76/78) |
| 8 | daftuyda | **Ideas + data cross-check** (ask the author before copying data) | `DT\solver-browser.js:23-29, 232-250, 669-676, 915-943`; `DT\races.json`, `DT\epithets.json`, `DT\debut_races.json` | ILP schedule with a streak penalty, Late-Dec exemption, Climax-type constraint |
| 9 | Icarus, UMAT | **Ideas only** (API) | `IC\trackblazer_rules.py:84-140`; `UM\core\Trackblazer\items.py:698-781` | Earlier hammer conservation, reserve 3, Master-over-Artisan upgrade, race-pick weight order |
| – | MQA `mant_items.py` | **Skip** (API, not read in depth) | – | – |

*Opinion, suggested plug-in shape:*
1. **Races:** score each race row as auto-derby does (points while under target, rising toward year end; coins × a small weight; streak penalty 3 → 5, 4 → 25, 5 → 50). Add a rival bonus (steve and Icarus sort rival first; the owner values a VS race at about 60 stats) and an epithet bonus from AK `epithets.py`. Use the owner's `TB_TRAIN_OVER_RACE` (80, G1 100) as the train-instead threshold. Hard rules come from steve: streak exceptions, energy ≤ 1 block, no OP in Junior.
2. **Shop:** auto-derby's marginal-value buyer, with the catalogue from AK. Add three guards: a hammer reserve (2 minimum, 3 if affordable), a coin reserve from Senior (OWN 150), and June pre-camp stocking (lhceist41).
3. **Item use:** steve's rule set (§3.2).
4. **Climax:** apply hammers on race turns; climax races give no coins (AK).

### 6.3 Grand Masters

| # | Source | Port recommendation | Files |
|---|---|---|---|
| 1 | Owner's research | **Adapt** | `OWN\docs\research\unity_cup.md` §Grand Masters G1-G6 |
| 2 | umasim | **Ideas only** (AGPL, JP) | `MS\scenario\gm\GmStatus.kt`, `GmStore.kt`, `GmCalculator.kt`; `MS\ai\GmActionSelector.kt:45-54, 369-395, 454-484` |
| 3 | Packet schemas | **Ideas only** (field names) | `UA\UmaSimulator\Game\Protocol.h:14-38`; `A\ericsliu__st-2\uma_trainer\perception\carrotjuicer\schema\scenario_data.py:22-50` |

---

## 7. Data tables we can lift

### 7.1 Trackblazer shop (FACT; from `AK\data\trackblazer_shop.json`, MIT, generated from master.mdb 2026-09-17)

Hold limit 5 for every item. "Cost" is the list price; restocked rows can be 10-20 % off. Item ids are the game's.

| Category | Item (id): cost → effect |
|---|---|
| Stat | Spd/Sta/Pow/Guts/Wit **Notepad** (1001-1005): 10 → +3. **Manual** (1101-1105): 15 → +7. **Scroll** (1201-1205): 30 → +15 |
| Energy | Vita 20 (2001): 35 → +20. Vita 40 (2002): 55 → +40. Vita 65 (2003): 75 → +65. Royal Kale Juice (2101): 70 → +100 energy, mood −1 |
| Max energy | Energy Drink MAX (2201): 30 → max +4, energy +5. Energy Drink MAX EX (2202): 50 → max +8, **flagged trap** |
| Mood | Plain Cupcake (2301): 30 → +1. Berry Sweet Cupcake (2302): 55 → +2 |
| Bond | Yummy Cat Food (3001): 10 → +5 bond, one character (id 9002). Grilled Carrots (3101): 40 → +5 all supports |
| Gain condition | Pretty Mirror (4001) 150 → Charming. Reporter's Binoculars (4002) 150 → Hot Topic. Master Practice Guide (4003) 150 → Practice Perfect. Scholar's Hat (4004) 280 → Fast Learner |
| Cure | 15 each: Fluffy Pillow (Night Owl), Pocket Planner (Slacker), Rich Hand Cream (Skin Outbreak), Smart Scale (Slow Metabolism), Aroma Diffuser (Migraine), Practice Drills DVD (Practice Poor). Miracle Cure (4201): 40 → all six |
| Facility | Spd/Sta/Pow/Guts/Wit **Training Application** (5001-5005): 150 → facility level +1 |
| Utility | Reset Whistle (7001): 20 → shuffle supports |
| Training | Coaching Megaphone (8001) 40 → +20 % for 4 turns. Motivating (8002) 55 → +40 % for 3. Empowering (8003) 70 → +60 % for 2. Spd/Sta/Pow/Guts **Ankle Weights** (9001-9004) 50 → that facility +50 % gain, +20 % energy cost, 1 turn. Good-Luck Charm (10001) 40 → failure 0 % for 1 turn |
| Race | Artisan Cleat Hammer (11001) 25 → race stat gain +20 %. Master Cleat Hammer (11002) 40 → +35 %. Glow Sticks (11003) 15 → fans +50 % |

Shop rules (FACT, AK json): restock windows 13-18, 19-24, ... 73-78. Restocks add rows, and each row shows its own expiry. Items won from races last 3 turns. The shop unlocks after the debut. The live shelf showed 7-10 rows.

**Guide tiers for the same items (OWN `data\trackblazer_shop.json`, own work):**
- tier 1: Manuals, Scrolls, Empowering, Motivating, Master hammer;
- tier 2: Vitas, Kale, cupcakes, Charm, Carrots, Spd/Sta/Pow/Guts ankle weights, Reset Whistle;
- tier 3: Artisan hammer, Miracle Cure, Rich Hand Cream;
- tier 4: Notepads, Coaching, Energy Drink MAX, Training Applications, condition items, other cures;
- tier 0 (never): Energy Drink MAX EX, Glow Sticks, Yummy Cat Food.

### 7.2 Trackblazer race economy (FACT)

| Table | Values | Source |
|---|---|---|
| Result Pts at 1st | G1 100, G2 80, G3 60, OP 40, Pre-OP 20 (lower codes 500-700 pay 20, 800-900 pay 10) | AK `trackblazer.py:27-36` |
| Placement multiplier | 1st 1.0, 2nd 0.6, 3rd 0.4, 4th-5th 0.2, 6th-18th 0.1 | AK `:57-58`; ND race data |
| Coins | 1st 100, 2nd-3rd 60, 4th-5th 30, 6th+ 0; Climax races 0 | AK `:116`, screen-map `:2199-2203` |
| Year targets | turf 60 / 300 / 300; dirt 30 / 200 / 300 | AK `:121-124` (Conflict 1) |
| Climax VP | 10, 8, 6, 4, 3, 3, 2, 2, 2, 1, 1, 1, 1 for places 1-13 | AK `:128-129` |
| Race stat/SP reward | G1 10/35; G2, G3 8/25; OP 5/15; Pre-OP 5/10, × (1 + race bonus) floored | AK `:76-110` (indicative; Conflict 2) |
| Epithets | 40 entries, values, rules, chains, hints | AK `epithets.py:60-148` |
| Race schedule | Use master.mdb `single_mode_program` (design §5.7). Cross-check: `DT\races.json` (402 rows), `DT\debut_races.json` | – |
| Rival races | master.mdb; JP reference `ND\data\single_mode_rival_races.jsonl` (1401 rows) | – |
| Guaranteed energy events | `ENERGY_EVENTS_TRACKBLAZER = {29: 20, 60: 20, 72: 30}` | OWN `knowledge.py:190` (own research, unverified) |

### 7.3 Unity Cup (FACT)

| Table | Values | Source |
|---|---|---|
| Team race turns | 24, 36, 48, 60, 72 | MQ `unity.py:216`; UP `race_index.py:120-125` |
| Team rank → facility level | G/F 1, E/D 2, C/B 3, A 4, S 5; thresholds S 610, A 510, B 420, C 340, D 260, E 200, F 150 (JP) | MS `AoharuStore.kt:114-123`; OWN `knowledge.py:393` |
| Stat caps | 1300 / 1300 / 1300 / 1300 / Wit 1800 | MQ `unity.py:44` |
| Unity bonus by icon count | Per facility and count 1-5, plus burst (6) and linked burst (7) (JP, pre-overhaul) | MS `AoharuStore.kt:40-76` |
| Formation | sprint 1, mile 2, medium 3, long 3, dirt 1; 1-3 per distance | MQ `unity.py:222-228` |

---

## 8. Screen data the plug-ins will need (summary)

- **Unity Cup:**
  - training screen: per facility, the number of white-flame / gauge-filling icons, ready-burst icons and Extreme-burst icons;
  - lobby: the "N turns until the Unity Cup" box; race day reads `GOAL` (AK screen-map `:569-583`);
  - team-race confirmation: per race, prediction marks ◎/○/△/×;
  - optional: team stat ranks per stat (for facility levels; nobody reads this yet).
- **Trackblazer:**
  - lobby: Result Pts badge, Scheduled Race ribbon, VS badge on Races, Shop button presence (it appears only after the debut and vanishes on race days);
  - shop: coin balance and rows (name, cost, turns left; strike-through prices break OCR, so take the charged price from the coin counter, AK json note);
  - Training Items dialog: inventory and counts;
  - race list rows: grade, +pts, +coins, fans, aptitude chips, rival ribbon;
  - Climax: "TS Climax Races Underway" and the ranking badge.
- **Grand Masters:** goddess levels, fragment slots (8), the waiting wisdom colour. To be measured when it launches.
