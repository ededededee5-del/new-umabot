# 05 · Career simulators and planners

Date: 2026-11-12. Read-only survey of local copies in `C:\Users\edede\uma_ref` (untrusted, nothing executed, built or imported) and the owner's old bot (`own\umabot`, read with `git show`). Feeds design §5.5 (turn scoring) and §5.11 (tuning).

Each section keeps **Facts** (what the code or docs say, with file:line) apart from **Assessment** (my opinion). Paths are relative to `C:\Users\edede\uma_ref` unless stated. Abbreviations: UA = `D\hzyhhzy__UmaAi\UmaSimulator`, US = `D\mee1080__umasim\core\src\commonMain\kotlin\io\github\mee1080\umasim`, OB = old UmaBot at `own\umabot`, ref `origin/port/3.3.48-3.3.62`. That ref is a superset of `origin/restore/...`, which lacks `tools/sim_scan_prune.py` and `tools/sim_skill_visits.py`.

## 0. Scenario names, Global vs JP

| Global name | JP / code name | umasim enum | Global start (OB `data/scenarios.json`) |
|---|---|---|---|
| URA Finale | URA | `URA` | 2025-06-26 |
| Unity Cup | Aoharu (アオハル) | `AOHARU` | 2025-11-06 |
| Trackblazer | Climax / Make a New Track (クライマックス) | `CLIMAX` | 2026-03-12 |
| (Brighter Together) Our Grand Concert | Grand Live (グランドライブ) | `GRAND_LIVE` | 2026-07-22 |
| Grand Masters | Grand Masters | `GM` | not on Global yet. OB `docs/game_knowledge/PORTED.md` says "December 2026" |
| JP-only so far | L'Arc, UAF, Cook (Great Food Festival), Mecha, Legend, Mujinto, Onsen, Ramen, Shuntaisai, BC | `LARC`, `UAF`, `COOK`, `MECHA`, `LEGEND`, `MUJINTO`, `ONSEN`, `RAMEN`, `SHUNTAISAI`, `BC` | n/a |

Fact: OB's Grand Concert sim models Light Hello and lessons/songs/performance tokens, i.e. JP Grand Live (OB `docs/simulator_gc.md`).

---

## 1. Sources

### Summary table

| Source | Lang | Licence (INDEX.json) | Career sim? | Scenarios | Planner |
|---|---|---|---|---|---|
| hzyhhzy/UmaAi | C++ | MIT | yes, fast | **Mecha only** on local `master` (JP). README points to a `UAF` branch, not in the local clone | flat Monte Carlo over root actions + handwritten policy / NN rollouts |
| mee1080/umasim | Kotlin MP | **AGPL-3.0** | yes | **15**: URA, Aoharu, Climax, Grand Live, GM, L'Arc, UAF, Cook, Mecha, Legend, Mujinto, Onsen, Ramen, Shuntaisai, BC | per-scenario factor-based greedy selectors; Optuna CMA-ES tuning of their weights |
| old UmaBot `uma_bot/sim` | Python | owner's own (private) | yes | URA, Grand Concert (experimental) | real `Rules.decide` + optional Monte Carlo lookahead; CEM weight tuner with paired seeds and holdout |
| daftuyda/UmaTools | JS | none | no | n/a | rating calculator, skill knapsack optimizer, GL token planner |
| urakagi/uma-clock-emu | JS (Vue) | none | no, **race** emulator | n/a | n/a |
| AkiraVD/uma-autoplay `docs/backtest.md` | Python | MIT | no, **log replay** | Trackblazer, Grand Concert fixtures | replays real logic on recorded boards |
| mikumifa/UmaShow | TS + C++ | none (vendors UmaAi, MIT) | yes (UmaAi subset) | Mecha (`e855d52`) and L'Arc (UmaAi `origin/LArc` `d69b0c8`), CN server | UmaAi MC. Ships **prebuilt .exe/.dll**: do not run |
| alpha123/uma-tools, kachi-dev/uma-tools (Umalator) | TS/JS | GPL-3.0 | race only | `umalator-global` exists | race sim for skill comparison |
| Acrith/uma-it-optimizer `tools/loop/sim` | Python | none | spark/inheritance loop sim, not training | URA / Unity / GC sparks | measured Global spark rates |
| daftuyda/umamusume_trackblazer_scheduler | JS | none | race schedule only | Trackblazer | MILP (GLPK.js) over 75 race windows |
| NhuNTD/Umamusume-Icarus, Mcqueenkel/MQA | Python | none / GPL-3.0 | no | log backtests (training distribution, scorer agreement) | n/a |
| ntduc4/umaAI | Go | none | **empty skeleton** (`internal/sim/sim.go` is 2 lines) | n/a | n/a |

### 1.1 hzyhhzy/UmaAi (C++, MIT)

**Facts**
- One commit locally (`e855d52`, "docs: note project maintenance status"). Only `master`. README: unmaintained since early 2026, "the `UAF` branch is the recommended reference". Score-chasing only ("does not target training characters for race performance").
- Scenario on `master`: **Mecha** (JP). Gears, overdrive, rival Lv and UGE are all in `Game.cpp`. The only friend cards supported are Akikawa/Yayoi and Ryoka. Other friend and group cards throw (`Person.cpp:44`, `Game.cpp:1267`, `Game.cpp:2124`).
- Architecture (README.en.md): simulator, about 5,000 runs/s/thread → handwritten policy → root-level Monte Carlo over all legal actions (3,000–10,000 rollouts each, ~50-point error) → optional policy/value NN trained on search targets (approximate policy iteration). Staged pruning: `searchFactorStage = {0.25,0.25,0.5}`, `searchThreholdStdevStage = {4,4,0}` (UA `Search/Search.cpp:16-17`). An action 4 σ below the best is dropped after each of the first two stages.
- Encoded tables (UA `GameDatabase/GameConstants.cpp`): `TrainingBasicValue[5][5][7]` (Mecha base gains, lines 91-134, cites umasim `MechaStore.kt`), `FailRateBasic[5][5]` (lines 80-87), `FiveStatusFinalScore[2801]` (stat → rating table, lines 192-221), `ScorePtRateDefault = 2.0`, `HintLevelPtRateDefault = 4` (lines 5-6), `EventProb = 0.35`, `EventStrengthDefault = 20` (lines 12-13), stat caps `{2300,2200,1800,1400,1400}` (line 8, Mecha), Mecha gear/Lv tables. Card DB: `db/card/*.json` (61), `db/uma/*` (144), CN/JP data.
- Modelled: card placement odds, rainbow (bond ≥ 80 and own type), hint odds, training gains (lower layer plus scenario upper layer, each capped at 100), failure % and small/big failure, rest/outing/race, friend-card outings and events, random events as a per-turn probability model, rating. **Not modelled:** real event text/choices, skills as such (SP × 2 plus hint level × 4 pt), race outcomes (races always "won", flat reward).
- Alternative objectives exist: `finalScore_mile` (stamina target 900, √stat weights) and `finalScore_sum` (UA `Game/Game.cpp:1452-1490`).
- Handwritten policy (UA `NeuralNet/HandwrittenLogic.cpp`): `statusWeights = 6`, `jibanValue = 12`, `smallFailValue = -150`, `bigFailValue = -500`, `raceBonus = 150` (lines 7-18). `statusSoftFunction` is a quadratic soft penalty near the cap with a "reserve" that shrinks as turns run out (lines 28-33, 66-110). Energy is valued against the energy needed before the end (`calculateMaxVitalEquvalant`).

**Assessment**
- Strongest *planner* design in the set, and the simulator is cleanly separated from policy and search. But the only local scenario is JP-only Mecha, so for Global only the scenario-independent core is reusable (gain formula, failure, placement, hint, bond, rating). Its base numbers mostly cite umasim anyway.
- Several values are openly guessed in comments: the big-failure probability ("概率是瞎猜的", `Game.cpp:1177`), outing 50/50 (`Game.cpp:1161`), races "粗略的近似" (`Game.cpp:1130`). umasim is better sourced for these.
- MIT: code can be ported with attribution.

### 1.2 mee1080/umasim (Kotlin Multiplatform, AGPL-3.0)

**Facts**
- `Scenario` enum with 15 scenarios (US `scenario/Scenario.kt:58+`). Each has `trainingData` (gain tables per facility level), `scenarioEvents`, and a `ScenarioCalculator` hook for scenario layers (US `scenario/*/`). Plus `data/*_memo.md`: hand research notes per scenario (`aoharu_memo.md`, `grand_live_memo.md` (1,031 lines), `grand_masters_memo.md`, …), all JP.
- Core: `simulation2/Calculator.kt` (gains), `ActionPredictor.kt` (failure, rest, outing, race outcome distributions), `SimulationStateUpdater.kt` (state transitions, bond, facility levels), `SimulationEvents.kt` (random/support event model), `Simulator.kt`/`Runner.kt` (one career), `ai/*ActionSelector.kt` (per-scenario greedy factor selectors, e.g. `FactorBasedActionSelector2.Option`: speed/stamina/power 1.0, guts/wit 0.0, skillPt 0.4, hp 0.5, motivation 15, lines 263-304).
- Tuning: `optimize/*.py` drive the `cli` jar with Optuna `CmaEsSampler`, 50,000 careers per trial (`optimize/ramen_optimize.py:9,55`).
- Card model: `data/SupportCard.kt` (base + unique + `SupportCardSpecialUnique` conditional uniques). Card data `data/support_card.txt` (JP). Race module `race/` is ported from uma-clock-emu (README).
- Data is JP: `data/support_card.txt`, `chara.txt`, `race.txt`.

**Assessment**
- The most complete and best-sourced *mechanics* reference, and the only one covering every Global scenario, including Grand Concert (Grand Live), which is our v1 scenario. Where checked against Global master.mdb its tables are right (§2.2).
- The AI is greedy factor scoring. Fine as a rollout policy, not a strong planner.
- **AGPL-3.0**: copying code into a personal, never-distributed, never-served bot creates no obligation in practice. Publishing the bot, or exposing it as a network service, would force AGPL on it. Safer: transcribe numeric tables (facts) with a source comment and reimplement logic in Python, as OB already did.

### 1.3 Old UmaBot `uma_bot/sim` (Python, owner's own)

**Facts** (OB `docs/simulator.md`, `docs/simulator_gc.md`, `uma_bot/sim/*.py`)
- Files: `mechanics.py` (238 lines, every constant cites a source), `career.py` (639, seeded turn state machine), `deck.py`, `adapter.py` (sim state → the bot's own `GameState` frames so the **real `Rules.decide`** plays), `grand_concert.py` (295), `lookahead.py` (94), `runner.py` (process pool), `rank_table.json` (UmaAi `FiveStatusFinalScore`). CLIs `tools/sim_run.py`, `tools/sim_tune.py`, `sim_scan_prune.py`, `sim_skill_visits.py`. Tests `tests/test_sim*.py`.
- Formulas ported from UmaAi (scenario-independent part) and umasim (rest/outing/failure outcomes/race rewards). Race outcomes from NateScarlet/auto-derby `running_style_score` (MIT), with a calibration fudge `RACE_SCORE_SCALE = 1.8` chosen by a sweep against "her real players clear it routinely" (`simulator.md`, table scale 1.0→3% complete … 1.9→87%).
- `--steam` mode hides numbers of facilities not yet raised, as the Steam UI does. Reader errors are **not** simulated.
- Tuner: cross-entropy search, `--pop` candidates on the same `--n` seeds (common random numbers), best quarter kept, winner re-checked on `--holdout` new seeds, paired (`tools/sim_tune.py:1-10`).
- Lessons recorded in `simulator.md`: rating SD across seeds is about 2,000, so use n ≥ 150 per candidate and trust only holdout. The first tune's +632 ± 137 came from dumping stamina/guts into Wit/SP (score-chasing). A process-only re-tune gave +76 ± 121 on holdout, i.e. noise.
- Lookahead (`lookahead.py`): 3 alternative candidates + rest, 6 rollouts each with the rules as rollout policy, shared seeds. Override only if mean gain ≥ 60 **and** ≥ 2 SE of the paired differences.
- GC sim is explicitly "an initial mechanics model, not a calibrated GC career predictor". It lists nine limitations (guest schedule assumed, token colour odds 65/26/3/3/3 from archived umasim vs the EN guide's 60/30/10, Hello rate 45% vs 37.5%, hype proxy, …). Its ratings run far above live: 19,600 simulated vs a live best of 16,146 (`PORTED.md`).

**Assessment**
- The best *template for us*: Python, seeded, plays the real decision code through an adapter, has paired-seed A/B, holdout and a lookahead harness. Its weaknesses: tightly coupled to the old bot's `GameData`/`Rules`/`types`, URA + GC only, uncalibrated GC economy, perfect reads, and race luck/scale are guesses.

### 1.4 daftuyda/UmaTools (JS, no licence)

**Facts**
- A web suite: Skill Optimizer, Rating Calculator, Deck Builder, Stamina Calculator, Grand Live Token Planner, Event OCR (README). No career simulation (only "simulated" as a label in `optimizer.js:4586`; `team-trials-optimizer.js:32` says "not a race simulator").
- Stat → rating table generated in `public/js/rating-shared.js:176-220` ("pre-computed from the umakonga formula": 50-point blocks to 1200, 10-point blocks to 2000, 25-point blocks to 2500). Unique bonus `level × (120 if stars ≤ 2 else 170)` (lines 942-947). Total = stat scores + unique bonus + skill score (lines 1028-1039).

**Assessment**: useful for the **objective function** (a rating proxy that matches the in-game rating, including real skill values from `skills_all.json`), not for simulation. No licence, so reimplement the formula; don't copy the file.

### 1.5 urakagi/uma-clock-emu (JS/Vue, no licence)

**Facts**: race emulator only (`src/components/MixinRaceCore.vue` 1,861 lines, skill data, Champions Meeting and Team Race views). Last commit 2026-03-24. umasim's `race/` module is a port of it.
**Assessment**: relevant to §5.7/§5.8 (skill value for CM), not to career simulation. If we need a race model inside the career sim, the cheap auto-derby score model (as OB used) is enough. Use Umalator (hosted) for skill decisions.

### 1.6 AkiraVD/uma-autoplay `docs/backtest.md` (MIT)

**Facts**
- Recorded careers become `tests/fixtures/careers/*.json`, one record per lobby turn (board as read, energy at decision, action). `tools/career_replay.py` drives the real `core.logic.do_something` with the readers stubbed, in two arms (`base` vs `--override` weights), and prints pick counts, stat points and disagreements.
- Fidelity: 59/60 comparable turns reproduced on a GC career (98.3%). Documented traps: clamped failure reads (64 of 315 reads were a clamp value, not a measurement), a missing energy cap read as an empty tank (fidelity fell from 97% to 39%), and the extractor misclassifying rests.
- Stated limit: "a replay ... never sees the *consequences* of a different choice". Energy-shaped changes are upper bounds only.

**Assessment**: a cheap, honest complement to a simulator. It tests the decision code on real boards (reader quirks included) but can't evaluate multi-turn effects. We should log turns in a shape that makes this replay possible (§5.11 already plans one JSON line per turn).

### 1.7 Others (short)

- **UmaShow** vendors UmaAi's Mecha core and L'Arc branch as C++ source (`C\mikumifa__UmaShow\native\monte-carlo*`, `NOTICE.md`, `UPSTREAM.md`) and builds card data from master.mdb. It's the only local copy of a second UmaAi scenario branch (L'Arc, JP/CN-only). Also contains prebuilt binaries: never run them.
- **Umalator** (alpha123 / kachi-dev uma-tools, GPL-3.0): race sim with a Global build. Design §3 already says use the hosted tool, don't copy.
- **uma-it-optimizer** loop sim: measured Global spark-roll rates (`tools/loop/sim/sim.py:1-30`: white 20% / ◎ 25% / gold 40% × 1.1 per carrier, from 71,166 trials). Useful later for parent planning, not training.
- **trackblazer_scheduler**: MILP race scheduling, a good idea for Trackblazer race planning later.

---

## 2. Formulas and tables for our Python simulator

Notation: stats S/St/P/G/W, SP = skill points, E = energy. Mood m on umasim's −2..+2 scale (UmaAi uses 1..5, 3 = Normal).

### 2.1 Facility levels and turn structure (Facts)
- 78 turns. Summer camp turns 37-40 and 61-64 count as facility level 5 (UA `Game.cpp:1531`; US `Scenario.kt:66` `levelUpTurns = 37..40, 61..64`).
- Level-ups (non-Unity scenarios): +1 level per 4 trainings, max 5. umasim: `if (autoLevelUp && level < 5 && count >= 4)` (US `simulation2/SimulationStateUpdater.kt:462`). UmaAi: `return trainLevelCount[item] / 4;` (UA `Game.cpp:1533`). **Unity Cup has `trainingAutoLevelUp = false`** (US `Scenario.kt:84`): levels come from the team mechanic. GM has 6 levels (US `scenario/gm/GmStore.kt:35-64`).
- Stats above 1200 gain half (UmaAi stores raw doubled values and rounds to even: `t = (t / 2) * 2;`, UA `Game.cpp:685`). Failure losses are not halved (UA comments at `Game.cpp:1180-1191`).

### 2.2 Base gains per facility and level (Facts)

Tuple = (S, St, P, G, W, SP, E). Failure base x0×10 is the same in every scenario checked: **S 520/524/528/532/536, St 507/511/515/519/523, P 516/520/524/528/532, G 532/536/540/544/548, W 320/321/322/323/324** (US `scenario/ura/UraStore.kt:8-32`, the same in the other stores; UA `GameConstants.cpp:80-87`).

**URA Finale** (US `scenario/ura/UraStore.kt:8-32`)

| Lv | Speed | Stamina | Power | Guts | Wit |
|---|---|---|---|---|---|
| 1 | 11,0,6,0,0,4,−21 | 0,10,0,6,0,4,−19 | 0,6,9,0,0,4,−20 | 5,0,5,8,0,4,−22 | 2,0,0,0,10,5,+5 |
| 2 | 12,0,6,0,0,4,−22 | 0,11,0,6,0,4,−20 | 0,6,10,0,0,4,−21 | 5,0,5,9,0,4,−23 | 2,0,0,0,11,5,+5 |
| 3 | 13,0,6,0,0,4,−23 | 0,12,0,6,0,4,−21 | 0,6,11,0,0,4,−22 | 5,0,5,10,0,4,−24 | 2,0,0,0,12,5,+5 |
| 4 | 14,0,7,0,0,4,−25 | 0,13,0,7,0,4,−23 | 0,7,12,0,0,4,−24 | 5,0,5,12,0,4,−26 ⚠ | 3,0,0,0,13,5,+5 |
| 5 | 15,0,8,0,0,4,−27 | 0,14,0,8,0,4,−25 | 0,8,13,0,0,4,−26 | 6,0,5,13,0,4,−28 | 4,0,0,0,14,5,+5 |

⚠ OB's Global `data/scenarios.json` has URA Guts Lv4 = 6,0,5,**11**,0,4,−26. Its Lv 2-4 values come from a "research table", only Lv 1 and 5 from master.mdb. This is the only cell of the four Global tables that disagrees. Check it in master.mdb `single_mode_training_effect`.

**Unity Cup** (US `scenario/aoharu/AoharuStore.kt:126-150`) and **Grand Concert** (US `scenario/live/LiveStore.kt:501-525`): Speed, Stamina, Power and Wit are the same in both scenarios. Guts differs.

| Lv | Speed | Stamina | Power | Guts (Unity) | Guts (GC) | Wit |
|---|---|---|---|---|---|---|
| 1 | 8,0,4,0,0,4,−19 | 0,8,0,6,0,4,−20 | 0,4,9,0,0,4,−20 | 3,0,3,6,0,4,−20 | 2,0,2,7,0,4,−20 | 2,0,0,0,6,5,+5 |
| 2 | 9,0,4,0,0,4,−20 | 0,9,0,6,0,4,−21 | 0,4,10,0,0,4,−21 | 3,0,3,7,0,4,−21 | 2,0,2,8,0,4,−21 | 2,0,0,0,7,5,+5 |
| 3 | 10,0,4,0,0,4,−21 | 0,10,0,6,0,4,−22 | 0,4,11,0,0,4,−22 | 3,0,3,8,0,4,−22 | 2,0,2,9,0,4,−22 | 2,0,0,0,8,5,+5 |
| 4 | 11,0,5,0,0,4,−23 | 0,11,0,7,0,4,−24 | 0,5,12,0,0,4,−24 | 4,0,3,9,0,4,−24 | 3,0,2,10,0,4,−24 | 3,0,0,0,9,5,+5 |
| 5 | 12,0,6,0,0,4,−25 | 0,12,0,8,0,4,−26 | 0,6,13,0,0,4,−26 | 4,0,4,10,0,4,−26 | 3,0,3,11,0,4,−26 | 4,0,0,0,10,5,+5 |

Unity Cup adds Aoharu training bonuses on top, by number of Aoharu-icon members (`aoharuTrainingCharaData`, US `AoharuStore.kt:40+`; e.g. Speed with 5 icons: +7 S, +3 P, +3 SP, −4 E; spirit burst 6/7 rows), plus link-character +1 (US `AoharuCalculator.kt:21-41`).

**Trackblazer** (US `scenario/climax/ClimaxStore.kt:250-274`): SP is 2 on S/St/P/G and 3 on Wit.

| Lv | Speed | Stamina | Power | Guts | Wit |
|---|---|---|---|---|---|
| 1 | 8,0,4,0,0,2,−19 | 0,7,0,3,0,2,−17 | 0,4,6,0,0,2,−18 | 3,0,3,6,0,2,−20 | 2,0,0,0,6,3,+5 |
| 2 | 9,0,4,0,0,2,−20 | 0,8,0,3,0,2,−18 | 0,4,7,0,0,2,−19 | 3,0,3,7,0,2,−21 | 2,0,0,0,7,3,+5 |
| 3 | 10,0,4,0,0,2,−21 | 0,9,0,3,0,2,−19 | 0,4,8,0,0,2,−20 | 3,0,3,8,0,2,−22 | 2,0,0,0,8,3,+5 |
| 4 | 11,0,5,0,0,2,−23 | 0,10,0,4,0,2,−21 | 0,5,9,0,0,2,−22 | 4,0,3,9,0,2,−24 | 3,0,0,0,9,3,+5 |
| 5 | 12,0,6,0,0,2,−25 | 0,11,0,5,0,2,−23 | 0,6,10,0,0,2,−24 | 4,0,4,10,0,2,−26 | 4,0,0,0,10,3,+5 |

Shop items (megaphones and weights) add `status × factor / 100` (US `simulation2/Calculator.kt:394-413`). Races cost an extra −5 E over the normal −15 and give reduced rewards (US `scenario/climax/ClimaxCalculator.kt:32-48`).

**Grand Masters** (JP; Global Dec 2026?): 6 levels, US `scenario/gm/GmStore.kt:35-64`. Speed 10…15 (+P 3,3,3,4,5,6), Stamina 8…13 (+G 6,6,6,7,8,9), Power 9…14 (+St 4,4,4,5,6,7), Guts 9…14 (+S 2,2,2,3,3,4, +P 3,3,3,3,4,5), Wit 8…13 (+S 2,2,2,3,4,5). SP 5 everywhere. E as Unity, with Lv6 = Lv5.

Global check (Fact): every Lv1 and Lv5 cell of URA/Unity/Trackblazer/GC above equals OB's `data/scenarios.json` ("server: global (Steam)", source "master.mdb single_mode_training_effect (levels 1, 5); research table (2-4)"), except the URA Guts Lv4 cell flagged above. OB `PORTED.md`: "master.mdb agreed with this research … on the failure constants."

### 2.3 Training gain formula (Facts)

umasim, per stat (US `simulation2/Calculator.kt:176-208`):
- `base = trainingBase[stat] + Σ card.getBaseBonus(stat)`. Only for stats the facility gives (`if (baseStatus == 0) return 0.0`, line 177).
- `charaBonus = chara growth % / 100` (line 186). SP has no growth bonus.
- `friend = Π over rainbow cards of (100+friend)(100+uniqueFriend)(100+specialUnique)/1e6` (line 187-191; SupportCard.kt:113). Friendship bonuses multiply, base and unique separately.
- `motivationBase = when (motivation) { 3 -> 0.55; else -> motivation / 10.0 }` (line 192-195; 3 = Legend "limit over"). `motivationBonus = 1 + motivationBase × (1 + Σ moodEffect/100)` (196-199).
- `trainingBonus = 1 + (Σ trainingEffectiveness + event + scenario)/100` (200-203).
- `count = 1 + info.member.size * 0.05` (204): **every head on the facility, including guests and NPCs**.
- `val raw = base * charaBonus * friend * motivationBonus * trainingBonus * count * scenarioFactor` (207), then `min(100, raw + 0.0002)`, truncated to int (147-154). Scenario "upper layer" is added by `ScenarioCalculator.calcScenarioStatus`. GC example: per-stat live bonus + `friendTrainingUp` share of (base+bonus), rounded half-up `((value * up) + 50) / 100` (US `scenario/live/LiveCalculator.kt:19-56`).

UmaAi, the same thing in one line (UA `Game.cpp:1645`):
```
double cardMultiplier = (1 + 0.05 * headNum) * (1 + 0.01 * totalXunlian) * (1 + 0.1 * (motivation - 3) * (1 + 0.01 * totalGanjing)) * totalYouqingMultiplier;
```
then `lower = basic × cardMultiplier × (1 + growth%)`, `if (lower > 100) lower = 100;` (1714), upper = `int(lower × scenarioMultiplier) − lower`, capped 100 (1715-1724).

Rainbow (friendship training): card type = facility and bond ≥ 80 (UA `Game.cpp:2120` `return p.friendship >= 80 && trainIdx == p.cardParam.cardType;`; US `SimulationState.kt:248`). Friend/group cards never rainbow in the normal sense (US `SimulationState.kt:255-259`).

### 2.4 Energy cost and Wit recovery (Facts)
- umasim: `baseHp - (baseHp * (supportHpCost + scenarioHpCost) / 100.0).toInt()`. Card energy-cost-down is **additive** across cards (US `Calculator.kt:232-236`). Wit: `baseHp (+5) + Σ wisdomFriendRecovery of rainbow cards` (223-229).
- UmaAi: cost × Π(1 − cut%) (**multiplicative**), `int` truncation (UA `Game.cpp:1634-1640`). The two differ by ≤ 1-2 E with several cost-cut cards. **Open question**: check against on-screen costs.

### 2.5 Failure rate vs energy (Facts)
- umasim (US `simulation2/ActionPredictor.kt:143-152`):
  ```
  val base = (status.hp - 100) * (status.hp * 10 - training.failureRate) / 400.0
  ```
  × Π card `(100−fail%)(100−uniqueFail%)/10000` × scenario factor, `ceil`, clamp 0..99, then + condition modifiers (Practice Poor +2, Practice Perfect −2, … `SimulationState.kt:109-115`). 0 if E ≥ 100.
- UmaAi (UA `Game.cpp:742-761`): `f = (100 - vital) * (x0 - vital) / 40.0;` with x0 = FailRateBasic/10, only when E < x0. Cap 99, × card multiplier, `ceil`. **Algebraically identical** to umasim. (UmaAi's header comment `0.025*(x0-x)^2 + 1.25*(x0-x)`, `GameConstants.h:15`, is *not* what the code computes.)
- Outcomes. umasim (US `ActionPredictor.kt:103-131`): Wit failure = no stat loss (energy as success). Below 30%: trained stat −5, mood −1. **≥ 30%**: trained stat −10, two random stats −10, mood −2, E +10. UmaAi (UA `Game.cpp:1175-1199`, guessed): if rate ≥ 20, big failure with probability = rate (−10 trained, −4 all, mood −3, E +10), else small (−5, mood −1).

### 2.6 Rest, recreation, summer, races (Facts)
- Rest: E +70 / +50 / +30 / +30 & mood −1 with 25/62/10/3 % (US `ActionPredictor.kt:172-176`). UmaAi: 25/57/18 % for 70/50/30 (UA `Game.cpp:1111-1117`).
- Recreation (no friend outing), weights: mood +2 ×10; mood +1 & E +10 ×4; +1 & +20 ×2; +1 & +30 ×1; +1 & +10 ×8 (US `ActionPredictor.kt:183-189`).
- Summer camp rest: E +40, mood +1 (US `ActionPredictor.kt:154-162`; UA `Game.cpp:1146-1149`).
- Races: optional costs E −15; mood −1 when racing 3+ in a row (US `ActionPredictor.kt:203-205`). Rewards (US 213-238): goal G1 = 5 stats +3, SP 45; G2/G3 4 stats +3, SP 35; Debut/Pre-OP/OP 3 stats +3, SP 30; finals turns 74/76/78 5 stats +10 with SP 40/60/80. Optional G1 one stat +10, SP 45; G2/G3 +8, 35; OP/Pre-OP +5, 30. All × (100 + race bonus)/100. Fans `base × U(0.01, 0.0109) × (100 + fanBonus)` (US 248-250). No placing effect in either reference; OB added an assumed placing factor.

### 2.7 Bond and hints (Facts)
- Bond per training: +7 normal cards, +4 friend/group (`val trainingRelation = if (outingType) 4 else 7`, US `data/common.kt:32`; UA `Game.cpp:1238,1243`). Hint event: +5 more (+charm) (US `SimulationState.kt:262-266`). Charm ("Charming ○") +2 per gain (UA `Game.cpp:731`; US `SimulationState.kt:104-107`).
- Hint chance per card per turn. umasim: `0.025 + 0.05 × (1+hintFreq%)(1+uniqueHintFreq%)` (US `data/SupportCard.kt:166`). UmaAi: `0.06 × (1+hintFreq%)` (UA `Game.cpp:318`). **They disagree** (7.5% vs 6% at zero bonus); neither cites a source.
- Card placement: weights 100 per facility, 50 absent, + specialty priority on own type. Friend cards 100 everywhere including absent (UA `Person.cpp:49-51`; US `Calculator.kt:241-276` uses 10000 per facility vs `specialtyRate` on own, 50×(100−x) absent). Max 5 heads per facility (UA `Game.cpp:274-310`).

### 2.8 Random events (Facts)
- umasim (US `simulation2/SimulationEvents.kt:91-209`): a deck-built **event queue** (2 chain events per R/SR card, 3 per SSR, 3 shared "common" events, 2 outside, 6 chara) fired on even turns outside summer/finals, plus 5% per action of "E +30, SP +10". Chain steps give own-stat +10/+15/+20 plus a random rider.
- UmaAi (UA `Game.cpp:1974-2066`): per turn, 35% support event (bond +5, random stat +20, SP +20, mood +1 with `0.4(1−turn/78)`, E +10 50%), 10% all stats +3, 10% E +5, 2% E +30, 2% mood +1, 4% mood −1 from turn 12.
- **Global note**: our design reads event choices and effects from the screen (§5.6), so the sim only needs the *frequency/size* model for unseen events. OB went further and used `events.json` choices for deck events.

### 2.9 Rating objective (Facts)
- UmaAi `finalScore_rank` = Σ `FiveStatusFinalScore[min(stat,cap)]` + 2.0 × SP (UA `Game.cpp:1492-1501`; table `GameConstants.cpp:192-221`).
- UmaTools: stat score blocks as in §1.4, + unique bonus `lvl × (120|170)`, + skill scores (`rating-shared.js:176-220, 942-947, 1028-1039`).

### 2.10 Support card bonuses (Facts)
- Effect channels used by both: friendship (mult.), mood effect (add.), training effectiveness (add.), stat bonus per stat + SP bonus (added to base, only for stats the facility gives), failure protection (mult. complements), energy cost down, Wit friendship recovery, specialty priority, hint level/frequency, initial stats/bond, race/fan bonus, event recovery/effect (US `data/SupportCard.kt:42-101`; UA `SupportCard/CardEffect.cpp:26-90`).
- UmaAi's unique-effect keys (1 friend, 2 mood, 3-7 stat bonus, 8 training, 15 race, 17/18 hint, 19 specialty, 27 failure, 28 energy, 30 SP, 31 Wit recovery) look like master.mdb effect-type ids (my inference, not verified). Both repos carry JP/CN card values. **For Global, build card effects from the local master.mdb** (support card effect and unique-effect tables) rather than from either repo's data files.

---

## 3. Global correctness (Facts vs Assessment)

| Item | Status |
|---|---|
| Base gain tables (URA/Unity/TB/GC) | **Verified** at Lv1/Lv5 against Global master.mdb via OB's data; Lv2-4 match OB's research table except URA Guts Lv4 |
| Failure constants and formula | **Verified** constants (OB PORTED.md). Formula identical in both references and long used by bots |
| Multiplicative gain formula, 5%/head, mood ±10/20%, cap 100 per layer, bond 7/4/+5, rainbow ≥ 80 | Same in both independent-looking references; OB's live estimate formula is based on it. *Assessment*: very likely Global-correct, and cheap to verify because the screen shows gains for the raised facility |
| Energy cost combination (add vs mult) | **Unresolved** (§2.4) |
| Hint rate, failure-outcome odds, rest/outing odds, event rates | Community-measured (umasim) or guessed (UmaAi). Not Global-verified. Calibrate from our logs |
| Race rewards / fans / outcomes | umasim tables; outcomes are modelled by nobody here except OB's auto-derby-based model with a fudge factor |
| Grand Concert economy (token colours, songs, guests, hype) | JP research (umasim `grand_live_memo.md`, `LiveStore.kt`); OB flags several Global differences; OB's GC sim over-predicts live by ~20% |
| Card values | Repos carry JP/CN data. Use Global master.mdb |

---

## 4. Recommendation (Assessment)

1. **Write our own Python simulator.** Don't port a whole codebase. Use:
   - **Old UmaBot `uma_bot/sim` as the skeleton** (owner's code, Python, already has seeded `Career`, adapter-to-real-rules, paired seeds, process pool, CEM tuner with holdout, lookahead). Re-target its adapter to the new bot's `GameState`/decision interface and replace its old-bot `GameData`/`knowledge` dependencies with our master.mdb layer.
   - **umasim as the mechanics reference** for every Global scenario, GC first (`LiveCalculator.kt`, `LiveStore.kt`, `grand_live_memo.md`). Transcribe tables with a `# source: mee1080/umasim <file>:<line> (AGPL-3.0)` comment; reimplement logic rather than translating files wholesale. That keeps us clear if the bot is ever shared.
   - **UmaAi as the planner reference** (MIT, portable with attribution): fast-sim discipline, handwritten value function ideas (soft cap reserve, energy-needed-to-end valuation), and root Monte Carlo with staged elimination.
   - **Global master.mdb** for card effects, races, caps and the training-effect table (and to settle URA Guts Lv4 and Lv2-4 generally).
2. **Same decision code live and in sim.** The sim emits the same state object the screen reader produces, including Steam's "only the raised facility shows numbers" view, and calls the same `decide()`. Optionally inject reader noise (misread %, missing values) taken from our fixture error rates, since OB's sim reads perfectly and so can't value safety rules.
3. **Calibrate from §5.11 run logs, not guides.** Per turn, compare the sim's predicted gains, failure % and energy cost with what the screen showed (exact checks). Compare outcome frequencies (rest rolls, failures, event effects, token colours) with logged results. Compare final-stat and rating distributions with live careers. Record each calibration (date, n, residuals) beside the constants. Add an AkiraVD-style replay harness on logged boards as a second check, which catches reader quirks the sim cannot.
4. **Tuning loop.** Objective = rating proxy (UmaAi/UmaTools stat table + SP or actual skill purchases) **with profile floors** (e.g. stamina per distance, goal completion), so the tuner cannot repeat OB's "dump stamina into Wit" result. Use common random numbers, n ≥ 150 careers per candidate (career SD is about 2,000 rating), CEM or Optuna CMA-ES (as umasim does), judge only on fresh paired holdout seeds with SE, and re-check under alternative calibrations (OB's race-scale check). `autoresearch-agent` (§5.11) can drive this loop: one weight change → sim batch → paired verdict.
5. **Smarter planner later.** Start with OB's flat Monte Carlo lookahead (a few candidates, rules as rollout policy, override only when gain > margin and > 2 SE). UmaAi shows the ceiling: thousands of rollouts per action, staged pruning, and eventually a value net to truncate rollouts. In Python, expect two or more orders of magnitude fewer rollouts than UmaAi's ~5,000 careers/s/thread (my estimate). Budget rollouts (truncate at N turns with a heuristic value, or vectorise), and only search close calls. Full MCTS is not justified until the sim is calibrated: search exploits model errors.
6. **Licence notes.** UmaAi MIT (attribute); umasim AGPL-3.0; Umalator/uma-tools GPL-3.0, MQA GPL-3.0, ResponseAnalyzer GPL-3.0; UmaTools, uma-clock-emu, UmaShow, uma-it-optimizer have no licence (ideas only). Never run UmaShow's bundled binaries.
