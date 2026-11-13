# Logic survey 02: event choices, races, skills

Date: 2026-11-12. Read-only survey of the local copies in `C:\Users\edede\uma_ref`. Nothing there was run, built or changed.
Licences come from `uma_ref\INDEX.json` (checked against the repo's own LICENSE file where it had one). Line numbers are for the copy on disk (the last commit date is given per repo).

How to read this document:
- **Fact:** what the code or data says, with file:line. Short formulas are quoted exactly.
- **Opinion:** marked *Opinion*. These are my judgements about what we should take.

Our design targets this survey checks against: design doc §5.6 (events), §5.7 (races), §5.8 (skills).

---

## 0. Lineage: which repos are copies of others

Shared logic is counted once, under the repo where it started or is most developed.

| Family | Root | Copies / forks seen locally | Evidence |
|---|---|---|---|
| samsulpanjul | `A\samsulpanjul__umamusume-auto-train` (Python, Steam Global, custom disclaimer, **no licence grant**) | `AkiraVD__uma-autoplay` (now far apart), `Asinius__umamusume-auto-train` (TS), `frnzwill21__UAT-Lifecycle-Remaster` (TS), `tychesama__…_ty`, `William9469__…-emulator`, `shiro102__…-emulator`; inspired: `Kisegami__umamusume-auto-train`, `shimakazevn__uma-auto-train-event-helper` | AkiraVD README.md:9; Asinius README.md:3; shiro102 README.md:6; the same `find_best_match` regex `\((?!Year 2\))` in samsulpanjul/AkiraVD/Asinius/frnzwill21/William9469 `events.py` |
| UAT (shiokaze) | `A\shiokaze__UmamusumeAutoTrainer` (CN, no licence) | `BrayAlter__UAT-Global-Server`, `TomerGamerTV__UAT-Global-Server`, `loki-cmyk__umamusume-sweepy`, `KimochiDesu__umamusume-sweepy-kimo`, `Ceilopty__…`, `cangwulu__…` (2 repos) | same `event/manifest.py::calculate_optimal_choice_from_db` in all of them |
| sweepy (API client) | `A\SweepTosher__umamusume-sweepy` ("UAT REHASHED", README) | `disreconnected__…-enhanced`, `LaughingMuffin__muffin-hub-…`, `Symbioticresonation__…-headless` | same `career_bot/` + `uma_api/` tree |
| steve1316 | `A\steve1316__uma-android-automation` (Kotlin, GPL-3.0, last commit 2026-11-10) | `lhceist41__uma-auto-plus` (GPL-3.0, 2026-11-05) | uma-auto-plus README.md:10, :22 |
| Umaplay | `A\Magody__Umaplay` (no licence, 2025-11-26) | `ivanbarreto__Umaplay` (2026-01-27; only 6 files differ in `core/`, plus `style_schedule.py`) | `diff -rq` of `core/` |
| auto-derby | `A\NateScarlet__auto-derby` (MIT, JP DMM) | `Akegarasu__ok-derby` (launcher around it) | ok-derby README.md:4 |
| GameTora-shaped EN event JSON (`UmaName/UmaEvents/EventOptions`, `"Top Option"`…) | `C\akarindt__UmatoMusume` (MIT; its GameTora crawler, `FrmDownload.cs:9-12`, `Assets/*.json`) | `C\Kisegami__Uma-Event-Helper/assets/events` (older subset), `A\Kisegami__umamusume-auto-train/assets/events`, `A\shimakazevn…`, `A\AkiraVD__uma-autoplay/data/events` (largest, adds `CardSlug`) | identical record shape; EventName line counts below |
| JP event DBs | `C\amate__UmaUmaCruise` | `C\RyoLee__UmaCruise-U`, `C\RyoLee__UmaUmaCruise-db-urarawin` (data from UraraWin), `C\Cilda__UmaUmaChecker` (separate JP DB) | READMEs |
| Race / skill optimisers | `D\daftuyda__umamusume_trackblazer_scheduler`, `D\daftuyda__UmaTools` (both web JS, **no licence**) | ported by AkiraVD (`server/race_plan.py:1-6`, "with the author's permission"; `core/skill_score.py:13-21`) and by steve1316 / uma-auto-plus (`MilpSolver.kt:8-9` "mirroring … solver-browser.js"; uma-auto-plus `SkillPlan.kt:427-428` "Port of optimizeGrouped in daftuyda/UmaTools") | comments in the porting files |

Also present, not surveyed: `uma_ref\own\umabot` (it has its own `decide/skills.py` knapsack).

---

## 1. Event choices

### 1.1 Sources

#### AkiraVD/uma-autoplay — Python, MIT, Steam Global (Linux), last commit 2026-10-19
The only bot that scores the on-screen **Choices panel**, which is exactly what our §5.6 step 2 does.

- `core/events.py:99-185` `event_choice()` **order (fact):** (1) URA Happy Meek duel board, decided by its Predictions column (`:114-124`); (2) read the Choices panel (`:131`, opening it with the Effects button if "Always display choice effects" is off, `:32-69`); (3) Grand Concert "Closer Together" lyrics → config option (`:133-141`); (4) a **config override wins over the panel** when the event name matches at ≥0.8 (`:151-164`), because "a chain event is picked to continue the chain rather than for the best immediate effects" (`:126-130`); (5) score the panel (`:172-177`); (6) score the outcome tables (`:180-183`); (7) top option.
- `core/event_effects.py` (184 lines) panel scorer:
  - Branches are averaged, not summed: `return sum(totals) / len(totals)` (`:150-165`). `BRANCH_RE = r"^branch\s*\d*$"` (`:31`).
  - Unnamed stats: `"Previously trained attribute -10"`, `"Random 2 attribute(s) -10"`, `"All attribute…"` are priced at `stats * value * unknown_stat_weight()` with stats = 1 / N / 5 (`:36-37`, `:113-118`). `unknown_stat_weight` = mean of the five stat weights (`:89-92`).
  - Hints: `HINT_RE = r"hint\s*[il]vl\s*([+-])\s*(\d+)"`, `HINT_POINTS = 12.0` per level (`:44-45`; it also accepts the OCR misread "Ivl").
  - Cure: `"randomly cures N bad condition"` → `N * CURE_POINTS`, `CURE_POINTS = 25.0` (`:49-50`).
  - "Unlock recreation with <card>": worth the outing chain's mood×15 + hints×12 + bond×1.2 + stats, **energy deliberately excluded** (`:57`, `:64-87`). This was added because the unlock lost every time to raw stats ("panel scores 94 vs 159", `:52-56`).
  - OCR clean-up: `"- 10"`→`"-10"`, `attributels)`→`attribute(s)` (`:94-105`).
  - Lines it cannot parse score 0 and are logged (`:160-163`).
- `core/event_outcomes.py` (187 lines) the generic line scorer, also used by the panel scorer:
  - `GOOD_CONDITIONS = {"practice perfect": 40, "charming": 30, "fast learner": 30, "hot topic": 15, "shining brightly": 20}`; `BAD_CONDITIONS = {"practice poor": -60, "slacker": -50, "slow metabolism": -40, "gatekept": -30, "migraine": -30, "night owl": -25, "event chain ended": -35, "skin outbreak": -20, "under the weather": -40}` (`:31-39`).
  - Stat weight by priority rank: `1.0 + (len(PRIORITY_STAT) - index) * 0.15` (`:83-90`), so the top of 5 stats = 1.75 and the last = 1.15.
  - Per-unit weights (`:108-136`): stat = stat_weight; `bond` 1.2; `hint` 12.0; `skill point` 1.5; `energy` 2.0; `mood` 15.0; any "…stat…" 4.0; anything else 1.0. A line starting `(random)` counts ×0.5 (`:113`).
  - Event-name match: rapidfuzz `token_sort_ratio`, threshold 0.75 (`:152-163`).
- `tests/test_choices_panel.py:1-80`: fixture frames (simple, branched, no-panel) and checks: branches averaged, a penalty in one of two branches costs half, minus signs kept.
- `server/master_data.py:536-610` `_events_from_mdb()`: event **titles** come from `text_data` category 181 (`TEXT_STORY_TITLE`, `:68`). The owner (trainee / support / scenario) comes from `single_mode_story_data(story_id, card_id, card_chara_id, support_card_id, support_chara_id)`. The option texts are **not** in master.mdb (`core/events.py:81-85`: "the option text lives in the story asset bundles").
- Screen data needed: event title (optional), the Choices panel lines grouped by option, current energy/mood (only through the turn scorer), and the PRIORITY_STAT order.
- Quality signs: pure functions, comments record measured failures, dedicated tests with captured frames, active in Oct 2026. Weak spots: the weights are hand-set; the energy value is a flat 2.0 whatever the current energy (only the turn scorer is energy-aware).

#### steve1316/uma-android-automation — Kotlin, GPL-3.0, Android, last commit 2026-11-10
- `bot/TrainingEvent.kt:494-674` `computeEventSelectionWeights()` on event text from its database (not from a panel). It uses an `else if` chain per line (first match wins):
  - `"can start dating"` +1000; `"event chain ended"` −300; a line containing `"(random)"` −10 (and its content is **not** scored); `"randomly"` +50 (`:517-524`).
  - Energy: `value × multiplier`, multiplier `<30 → 4, <50 → 3, <70 → 2, ≥90 → 0, else 1`; with "prioritize energy" on, `×100` (`:540-556`). `"-5/-20"` style values are summed.
  - Mood: `AWFUL 150, BAD 120, NORMAL 100, GOOD 80, GREAT 0`; a mood loss −150 (`:563-572`).
  - Bond ±20; hint +25; positive status +100 (`:580`; the uma-auto-plus fork still has +25); negative status −25; skill points = raw value (`:573-604`).
  - Stats: raw value + priority bonus `0→50, 1→40, 2→30, 3→20, else 10` (`:606-641`).
- Statuses: `PositiveStatus = Charming, Fast Learner, Practice Perfect, Hot Topic`; `NegativeStatus = Practice Poor, Migraine, Night Owl, Slow Metabolism, Slacker, Skin Outbreak` (`types/Types.kt:224-255`).
- Override order (`:147-235`): special event (hard-coded: New Year's, Shrine Visit and others, with an opt-in "energy-aware swap" to the other option when energy ≤20, `:180-185`) → character|title → support|title → scenario|title → scoring. uma-auto-plus `HOW_IT_WORKS.md:511-523` documents the same order.
- uma-auto-plus adds (`bot/TrainingEvent.kt:213-257`): a `"Randomly either"` option is scored as the **expected** outcome, using the `"or (~70%)"` chance lines; outcomes without a stated chance share the rest; with no stated chances, a plain average.
- Data: `src/data/characters.json` (3013 event keys), `supports.json` (740), `scenarios.json` (EN, scraped; `data_version.json` "2026-11-10").
- Quality: large test suite (`EventEnergyPriorityTest.kt` and others). The `(random)` −10 rule throws away the random line's content; the stat-priority bonus is additive, so it does not scale with the amount.

#### Umaplay (Magody) — Python, no licence, Steam Global + Android, last commit 2025-11-26
- `core/utils/event_processor.py:1319-1364` `pick_for()` order: exact override with chain step (`#s<step>`) → exact override → trainee→"general" alias → fnmatch wildcard patterns → the event's `default_preference` from the DB → per-type default.
- Energy overflow guard (`core/actions/events.py:485-567`): if the preferred option's `max_positive_energy` would push energy over the cap (plus a "pal" over-cap allowance), it switches to a "safe" option, chosen by a reward-category priority `DEFAULT_REWARD_PRIORITY = ["skill_pts", "stats", "hints"]` (`event_processor.py:40`, `:154-177`). The priority and the overflow switch can be set per support (name+attribute+rarity), per trainee and per scenario (`:1286-1317`).
- Data: `datasets/in_game/events.json` (509 KB, structured dicts such as `{"energy": 10, "mood": 1, "bond": 5}`, `"hints": [...]`, `"status": "Practice perfect"`, with `default_preference` and `chain_step`). Event type counts: 975 random, 232 special, 67 chain, 20 date. There is also `event_catalog.json` (1.2 MB, with image hashes for portrait matching).
- Quality: careful matching (text + portrait), but no numeric scoring; the choice comes from preset preferences.

#### UAT family (TomerGamerTV / BrayAlter / sweepy-UAT forks) — Python, no licence, Android Global
- `module/umamusume/script/cultivate_task/event/manifest.py:239-343` `calculate_optimal_choice_from_db()`: `score += value * weights[stat]` over a numeric vector per option. Default weights: `Power 10, Speed 10, Guts 20, Stamina 10, Wisdom 1, Friendship 15, Mood 9999, Max Energy 50, HP 16, Skill 10, Skill Hint 100, Skill Pts 10`; Junior Friendship 35; Senior Friendship 0 and Max Energy 0; mood maxed → Mood 0; `energy > 84` → HP 0; `40 <= energy <= 60` → HP 30 (`:283-316`). Weights can be set per year from config (`:260-266`).
- `:349-390` holds a hard-coded `local_event_database` with invented-looking entries ("RESEARCH_NEEDED", "Pre-calculated optimal choice").
- Data: `resource/umamusume/data/event_data.json` (728 KB, EN names, one numeric stat vector per option).
- Quality: low (Mood 9999 means mood decides everything, placeholder data, web-scraping fallback).

#### samsulpanjul — Python, custom disclaimer (no licence grant), Steam Global, last commit 2026-07-07
- `core/events.py:80-111`: config lookup only (`event_choices: [{character_name, event_name, chosen}]`, `config.template.json:191-199`), match threshold 0.8. Name matching uses weighted Levenshtein with cheap OCR confusions (`l/I/1/|` 0.15, `O/0` 0.15, `S/5 B/8 Z/2 G/6` 0.2, punctuation deletion 0.1; `:19-78`, `:119-150`).
- Special handling: "Happy Meek's Challenge" picks the highest affinity template (`:171-190`, `:248-278`); "A Team at Last" (Unity team name) finds the option by OCR text (`:200-229`); "Acupuncturist" needs a second confirm click (`:240-243`).
- `data/events.json` (choice text + `all_outcomes`) only feeds the web UI's picker.

#### Kisegami/umamusume-auto-train (+ shimakazevn, a copy) — Python, no licence
- `core/execute.py:72-160` `analyze_event_options()`: lexicographic. Find the highest-ranked `Good_choices` substring; skip options with `Bad_choices` unless every option has one; break ties by the count of good matches. `event_priority.json` lists in order: Charming, Fast Learner, Hot Topic, Practice Perfect, "Energy +", "hint +", "Speed +", … ; bad: Practice Poor, Slacker, Slow Metabolism, "Mood -", Gatekept.
- `all_unique_event_outcomes.json`: **273 distinct EN outcome strings** (for example `"Beeline Burst hint +1/+3 or Straightaway Adept hint +1"`, `"3 random stats +6"`). Useful as a vocabulary for parser tests.

#### SweepTosher/sweepy — Python, no licence
It talks to the game server directly (`uma_api/client.py`). The event "logic" is `data/event_outcomes.json` (948 bytes), which maps story id → option → "good"/"bad" (`career_bot/events.py`, 48 lines). *Opinion:* not compatible with a screen-based bot, and a ToS/ban risk. Skip.

#### auto-derby — Python, MIT, JP
`single_mode/event.py:94` picks by image hash with user prompts. Nothing usable for Global.

### 1.2 Event databases on disk (for the fallback table and parser tests)

| Source | Lang | Shape / size | Freshness | Licence | Usable for Global EN? |
|---|---|---|---|---|---|
| `A\AkiraVD…\data\events\` `uma_data.json`, `support_card.json`, `trackblazer.json`, `grand_live.json`, `ura_finale.json` | EN | GameTora shape, `EventOptions` text with `\r\n`; 8002 / 1612 / 62 / 3 / 6 `EventName` lines | Oct 2026 | repo MIT; the data itself is scraped from GameTora | **Yes, the best Python-ready file** |
| `A\steve1316…\src\data\characters.json`, `supports.json`, `scenarios.json` | EN | `{owner: {title: [option texts]}}`, uses `"Randomly either"`, `"----------"`, `"or (~N%)"`; 3013 / 740 keys | **2026-11-10** | GPL-3.0 repo, scraped data | Yes (freshest); GPL on the repo |
| `A\steve1316…\src\data\skills.json` | EN | id, cost, `eval_pt`, condition, `community_tier`, upgrade/downgrade | 2026-11-10 | GPL | Yes (tiers) |
| `A\Magody__Umaplay\datasets\in_game\events.json` | EN | structured dicts + `default_preference`, `chain_step` | Nov 2025 | none | Yes, but older |
| `A\TomerGamerTV…\resource\umamusume\data\event_data.json` | EN | numeric vector per option | Jan 2026 | none | Partly (loses conditions and hints) |
| `C\akarindt__UmatoMusume\Assets\` | EN | GameTora shape (origin of the AkiraVD format); 4188 / 885 lines | Nov 2025 | MIT | Superseded by AkiraVD |
| `C\Kisegami__Uma-Event-Helper\assets\events` | EN | same shape, 2370 / 556 lines | Aug 2025 | none | Superseded |
| `A\Kisegami…\all_unique_event_outcomes.json` | EN | 273 outcome strings | Aug 2025 | none | Test vocabulary only |
| `C\CNA-Bld__cjedb\cjedb.json` | JP | keyed by **storyId** (same id as `single_mode_story_data.story_id`), from GameWith | Mar 2024 | none | No (JP text); the story-id key is the useful idea |
| `C\RyoLee__UmaUmaCruise-db-urarawin` | JP/CN | `Charactor → ☆ → card → Event → Option/Effect`, 4 MB | Apr 2023 | GPL-3.0 | No |
| `C\Cilda__UmaUmaChecker\UmaUmaChecker\Library\Events.json`, `Chara.json` | JP | 1.3 MB + 9.4 MB | Nov 2026 | MIT | No (JP) |

Fact (AkiraVD `core/events.py:81-85`, `server/master_data.py:536-610`): master.mdb has the event titles (text category 181) and who owns each event (`single_mode_story_data`), but not the option effects.

### 1.3 Shortlist: events (ranked)

1. **AkiraVD `core/event_effects.py` (whole file) + `core/event_outcomes.py::score_outcome`, `GOOD_CONDITIONS`, `BAD_CONDITIONS`, `STAT_KEYS`** — **Port recommendation: adapt.** MIT; copy with a source comment. Keep the parser parts as they are (branch split and averaging, unnamed-attribute rule, hint/cure/unlock regexes, OCR clean-up, "unmatched line" logging). Replace the constant weights with calls into our turn scorer's values (stat value toward target and cap, energy value at current energy, mood value at current mood), as §5.6 asks.
2. **AkiraVD `core/events.py::event_choice` ordering** — **adapt** (logic only). It matches §5.6: config override (fuzzy name) → panel → first option. Add their special cases as config overrides or handlers: Happy Meek duel (`core/duel.py`), Acupuncturist confirm, "A Team at Last", Grand Concert lyrics.
3. **uma-auto-plus `TrainingEvent.kt::weighEventOption` / `expectedOutcomeWeight` (:213-257)** — **ideas only** (GPL). Re-implement: weight each branch by its stated `~N%` chance and split the remainder evenly. *Opinion:* only matters if the Global panel prints chances. AkiraVD's fixtures show "Branch 1 / Branch 2" without chances, so a plain average is likely enough. Check this on our own captures.
4. **steve1316 `computeEventSelectionWeights` (:494-674)** — **ideas only** (GPL). Worth taking: the energy value depends on current energy (4/3/2/1/0 multipliers); the mood value is 0 at GREAT; "Event chain ended" carries a large penalty; "can start dating" (outing unlock) carries a large bonus; the special-event list with the ≤20-energy swap. *Opinion:* we get the same effect more cleanly from our energy/mood value functions; the number tables are a sanity check for tuning.
5. **Umaplay energy-overflow guard (`core/actions/events.py:485-567`)** and per-support/per-trainee override keys (name+attribute+rarity, chain step) — **ideas only**. Our scorer should make an energy gain worth 0 above the cap.
6. **Fallback table:** AkiraVD `data/events/*.json` — **port as data** (keep the GameTora attribution), used only when the panel cannot be read. *Opinion:* steve1316's JSON is fresher, but GPL; use it as a cross-check, not as a copy.
7. **Test vocabulary:** Kisegami `all_unique_event_outcomes.json` (273 strings) plus AkiraVD's three fixture cases — **ideas** for our parser unit tests (write our own fixtures from our own captures).
- **Skip:** UAT weights/DB (Mood 9999, placeholder entries), Kisegami lexicographic priority, samsulpanjul (config lookup only), sweepy (API), auto-derby (JP image hashes), all JP DBs.

---

## 2. Races

### 2.1 Sources

#### AkiraVD — MIT
- **master.mdb race calendar** `server/master_data.py:247-303` `_races_from_mdb()`:
  ```sql
  select p.race_instance_id, p.race_permission, p.month, p.half, p.need_fan_count, p.fan_set_id,
         r.grade, cs.race_track_id, cs.distance, cs.ground
  from single_mode_program p
  join race_instance ri on ri.id = p.race_instance_id
  join race r on r.id = ri.race_id
  join race_course_set cs on cs.id = r.course_set
  ```
  Fans for 1st place: `select fan_set_id, fan_count from single_mode_fan_count where "order"=1`. Constants: `PERMISSION_YEARS = {1: Junior, 2: Classic, 3: Classic+Senior, 4: Senior}` (5 = URA finale) (`:39-44`); `GRADES = {100: G1, 200: G2, 300: G3}`, `PLAN_GRADES` adds `400: OP, 700: Pre-OP` (`:46-57`; 800 Maiden and 900 Debut are excluded); `distance_type`: `<=1400 Sprint, <=1800 Mile, <=2400 Medium, else Long` (`:134-141`); `ground == 2` → Dirt; `half == 1` → "Early". Text categories: 28 race name, 29 short name, 35 track, 47 skill, 170 chara, 75 support, 181 story title, 147 factor (`:62-69`). Race Sparks: `succession_factor.factor_type = 5`, named after the race short name, with two aliases (`:75-93`).
- **Race vs train planner** `core/planner.py` (212 lines, pure):
  - `parse_goal()` reads "N fan(s) to go" / "N Result Pts … After N pts" as the **amount still needed** (`:54-99`); "Place … in …" and "Achieved" → no opinion.
  - `slack = opportunities - needed` (`:102-109`); `spare <= 0` → race.
  - `training_is_worth_keeping`: `best / median >= RATIO_WORTH_KEEPING`, `RATIO_WORTH_KEEPING = 1.5` (`:38`, `:112-130`). This replaced an absolute bar that "passed on every single turn" (`:16-21`).
  - `decide()` (`:133-212`): goal checked before energy; energy below the training floor with a goal still open → race instead of rest; units-mismatch guard `opportunities < remaining / 10`.
- **Goal-race fallback** `core/logic.py:1611-1671` `decide_race_for_goal`: skip Pre-Debut; a "Maiden" goal → any race at once; unknown turn → no race; `turn >= 10` turns left → no race; with `prioritize_g1_race`, a G1 goal picks by aptitude. `filter_races_by_aptitude` (`:1673-1693`): `GRADE_SCORE = {"a": 2, "b": 1}`, both surface and distance must be A/B, sort by (score, fans).
- **Lost-race retry (Alarm Clock)** `core/execute.py:2177-2220`: Retry is pressed before Next. `retrying = 0 < MAX_RACE_RETRIES and (named or RACE_RETRIES < MAX_RACE_RETRIES)`; a goal that **names** the race retries without limit ("that race does not come again"). Default `max_race_retries: 1` (`config.template.json:28`). A notification is sent on a lost goal race.
- **3+ consecutive races** `core/execute.py:658-662` (from samsulpanjul): `cancel_consecutive_race: true` → Cancel on the warning. `:2274-2300`: OK on the warning only when this turn's race was **scheduled**; otherwise cancel ("the safe direction to be wrong in").
- **Race-row identification** `core/race_row.py:1-31`: "track + surface + metres + fans gained is unique for every race but one pair" (Junior Late Nov, Akamatsu Sho vs Begonia Sho). Read the whole list before clicking; never click when two rows match.
- **Trackblazer epithet planner** `server/race_plan.py` (545 lines): `MAX_CONSECUTIVE = 3` (thins filler only, `:51-59`, `:401-434`), aptitude floor `"b"` (`:63-64`, `:139-162`), epithets ordered by scarcity first (`:261-279`), and nested epithets share races (`:165-229`). It deliberately does not score races (`:9-31`).
- Quality: strong (pure modules, tests `test_planner.py`, `test_goal_retry.py`, `test_race_row.py`, `test_race_plan.py`, measured comments).

#### samsulpanjul — custom disclaimer, no grant
- `core/strategies.py:410-447` `decide_race_for_goal`: race when the goal text has "fan"/"Maiden"/"Progress" and turns-left ≤ `race_turn_threshold` (default 5, `config.template.json:32`); a "Progress … G1" goal → only G1 that day; "G3" → G3/G2.
- `:227-257` `check_race`: among races on the date, pick the most `fans.gained`. `:259-292`: the configured schedule wins.
- `utils/tools.py:65-79` `check_race_suitability`: `aptitude_order = g f e d c b a s`; surface and distance must be ≥ `minimum_aptitudes` (default b/b, `config.template.json:40-44`).
- `core/actions.py:229-234`: 3+ consecutive warning → Cancel if `cancel_consecutive_race`.
- `core/skeleton.py:149-160`: a lost race with the clock icon → stop and wait for the user.
- Data: `data/races.json` (by year → name → grade/date/terrain/distance/fans).

#### steve1316 + uma-auto-plus — GPL-3.0
- **Smart Race Solver** (`bot/solver/`), a port of daftuyda's Trackblazer solver:
  - `ScoringFunctions.kt:23-45`: base stat `G1 10, G2/G3 8, OP 5, Pre-OP 5`; base SP `G1 35, G2/G3 25, OP 15, Pre-OP 10`.
  - `:100-107`: `gross = statWeight*floor(baseStat*(1+rb)) + spWeight*floor(baseSp*(1+rb))`; `cost = raceCostPct/100 * costBaseline(grade)` (the G2 baseline for graded races); `value = (gross - cost) * raceValue + fans * fanWeight`. `trainValue = 1.0` (`:120-122`).
  - Consecutive penalty on the 3rd+ race, **waived on Late-December turns 24/48/72** (`:162`, `:175-183`); summer penalty (`:192-193`); eligibility: distance and surface aptitude ≥ threshold (default C), OP/Pre-OP off by default (`:210-216`).
  - Default weights `SolverState.kt:95-108`: `hintWeight 8, targetEpithetBonus 25, consecutiveRacePenalty 3, summerPenalty 5, raceBonusPct 50, raceCostPct 100, fanWeight 0, aptitudeThreshold C`.
  - Exact MILP (`MilpSolver.kt:7-24`, ojAlgo; summer turns `37-40, 61-64`, `:27`) or a beam search (`Heuristic.kt:12-17`, width 32, last turn 72).
- **Goal handling** `bot/Racing.kt`: `shouldUseSmartRacing` (`:118-129`) means any fan/trophy/goal-points requirement → standard racing, not the solver. `requirementForcesRacing` (`:147-159`) means a G1-only trophy forces a race only on turns that have a G1. Turn 13 (Junior Early Jul) has no races (`:986-990`). No extra races in summer or during the finals (`:1036-1048`).
- **Retries** `Racing.kt:505-508`: `canRetryRace = raceRetries > 0 && (retryUntilFirst || retriesThisRace < maxRetriesPerRace)`. uma-auto-plus `HOW_IT_WORKS.md:487-499`: the daily free retry is used first, then an Alarm Clock; buying a clock for 10 carats is a policy (`Never` by default); a lost goal race may use the rest of the career's retry budget (3, or 5 in Trackblazer); optional races are never retried.
- **Race selection** (uma-auto-plus `HOW_IT_WORKS.md:477-485`): grade priority G1 > G2 > G3 > OP > Pre-OP; the row's prediction icon tier (none/single/**double** star) is read, and double-star rows are preferred.
- **Trackblazer consecutive rules** (`HOW_IT_WORKS.md:807-819`): at count ≥3 accept only G1–G3; block racing at 0–1% energy; the counter resets on rest / mood recovery, not on training.
- Data: `src/data/races.json` (with `turnNumber`), `character_objectives.json` (scraped per-character mandatory races with turn numbers), `epithets.json`.

#### Umaplay — no licence
- `core/actions/lobby.py:1050-1134`: a "critical" goal (G1 / fans / maiden, fuzzy-matched) races when `turn <= max_critical_turn` (8, `:93`). Before that, it peeks at the best training "sv"; if `best_sv >= RACE_PRECHECK_SV` (`ura 2.5`, `unity_cup 4.0`, `core/settings.py:198-203`), it trains instead, unless within `GOAL_RACE_FORCE_TURNS = 5` (`:206`). The same pre-check can skip a **planned** race (`:1136-1160`).
- `core/actions/race.py:302-320`: a race card is valid only with **≥2 `race_star`**; preference `EX > G1 > G2 > G3 > OP`, topmost on ties. Consecutive-race popup (`:126-150`) follows `ACCEPT_CONSECUTIVE_RACE` (forced on race day). "TRY AGAIN" + alarm-clock "USE" confirmations (`:173-247`).

#### auto-derby — MIT, JP (2021–22 era)
- `single_mode/race/race_score.py:35-136`: `score = fan_score + prop + skill*0.5 + not_winning_score + scenario_score - continuous_race_penalty - fail_penalty - status_penalty`.
  - Reward by estimated finish (`:15-32`): G1 `1st (10 stat, 45 SP), 2–5th (5, 40), else (4, 25)`; G2/G3 `(8,35),(4,30),(3,20)`; OP/Pre-OP `(5,35),(2,20),(0,10)`.
  - Fan score: integrated against an expected-fans curve (`turn 18 → 1000, 30 → 4500, 33 → 6000, 46 → 25000, 50 → 60000, 71 → 120000`) and divided by a speed-based factor; ×3 while below the target fans (`:43-84`).
  - `continuous_race_penalty = interpolate(count, (2,0),(3,5),(4,25),(5,50))` (`:104-112`); `fail_penalty = interpolate(order, (5,0),(6,5),(12,15))`; +10 penalty each for a distance or surface aptitude below B (`:122-126`).
- `running_style_score.py:28-365`: a win estimate. It normalises the trainee's stats (mood rate, +400 "single mode bonus") against expected stat curves by turn and grade, with aptitude multipliers labelled "from master.mdb `race_proper_ground_rate` / `race_proper_distance_rate` / `race_proper_runningstyle_rate`" (`:84-125`: ground `S 1.05 A 1.0 B 0.9 C 0.8 D 0.7 E 0.5 F 0.3 G 0.1`; distance speed `S 1.05 … D 0.6 E 0.4 F 0.2 G 0.1`; style `S 1.1 A 1.0 B 0.85 C 0.75 …`). `race.py:274-300` maps the score to a finish position: `(0,100),(5000, entries*0.5),(6500,5),(7000,3),(9000,2),(10000,1)`.
  - **Bug (fact):** `wis_as_spd` and `wis_as_sta` interpolate `gut`, not `wis` (`running_style_score.py:151-167`).

#### UAT family — no licence
Races are configured by id per period (`module/umamusume/asset/race_data.py:33`, `resource/umamusume/data/race.csv`); no planner. Skip.

#### ericsliu/st-2 — no licence, Global Android (also has a Frida agent and packet path)
`uma_trainer/decision/race_selector.py:435-547` `_score_race`: goal +200; grade value ×3; rival +15; fans `min(fans/2000, 8)`; the race-list colour flag "aptitude OK" (yellow = B+) is a hard block except for goal races; distance A/S +10, B −5, C–G block; dirt banned; after Junior year only graded races. Ideas only.

#### daftuyda/umamusume_trackblazer_scheduler — JS, no licence (reference for both ports)
`solver-browser.js:23-29`: `BASE_REWARD = {G1: {stats:10, sp:35, fans:10000}, G2: {8,25,6000}, G3: {8,25,4500}, OP: {5,15,2400}, Pre-OP: {5,10,1300}}`; defaults `:240-256` (`threshold C, race_bonus_pct 50, hint_weight 8, three_race_penalty_weight 3, race_cost 100, include_op false`).

### 2.2 master.mdb facts relevant to §5.7
- The calendar comes from `single_mode_program` joined to `race_instance` → `race` → `race_course_set` (AkiraVD, above; ericsliu `uma_trainer/knowledge/master_db.py:308-352` is the same join and can filter by `base_program_id`).
- **Goal races per character are in other tables:** `single_mode_route(id, scenario_id, chara_id, race_set_id)` and `single_mode_route_race(id, race_set_id, target_type, sort_id, turn, race_type, condition_type, condition_id, condition_value_1, condition_value_2, determine_race, determine_race_flag[, scenario_group_id])`. Source: the schema in `D\rockisch__umamusu-utils\misc\queries.txt:429-430` and `D\SimpleSandman__UmaMusumeAPI\UmaMusumeAPI\SqlScripts\TableCreation.sql:6214-6230`. **No surveyed bot reads them.** steve1316 scrapes `character_objectives.json` instead. Not checked against the owner's Global master.mdb.
- Rivals: `single_mode_rival(chara_id, turn, race_program_id, …)` (queries.txt:428). Aptitude rates: `race_proper_ground_rate`, `race_proper_distance_rate`, `race_proper_runningstyle_rate` (named in auto-derby).
- Race reward magnitudes **disagree** between sources: G1 1st = +45 SP in auto-derby (`race_score.py:26`) and in steve1316's EN "Victory! (G1)" event text (`characters.json`: "1 random stat +10 / Skill points +45"); the Trackblazer solver uses SP 35. *Opinion:* likely scenario-specific. Read it from the post-race "Victory!" event panel rather than hard-coding it.

### 2.3 Shortlist: races (ranked)

1. **AkiraVD `server/master_data.py::_races_from_mdb`, `distance_type`, `PERMISSION_YEARS`, `GRADES`/`PLAN_GRADES`, `_race_sparks`, text-category constants** — **port as-is** (MIT, with a source comment). Gives the full calendar with fans from master.mdb.
2. **AkiraVD `core/planner.py` (whole file)** — **port as-is**, then wire its "race" / "train" / None into our action scorer as a deadline-pressure term. It is pure, tested and documented with the measurements behind `RATIO_WORTH_KEEPING = 1.5`.
3. **Goal races from `single_mode_route` / `single_mode_route_race`** — **our own code** (no source to port). Verify the columns on the Global mdb first. *Opinion:* this is better than OCR-parsing the goal text for the schedule; keep goal-text parsing (AkiraVD `parse_goal`) for the live "N to go".
4. **AkiraVD retry rule (`core/execute.py:2177-2220`)** — **adapt (logic only)**: unlimited retries for a goal that names the race, a per-career cap otherwise, never retry optional races (uma-auto-plus rule), never buy clocks with carats (our §5.9 rule). Use the daily free retry first (uma-auto-plus doc).
5. **Consecutive-race handling** — **adapt**: AkiraVD's "accept the 3rd race only if it was scheduled/required, else cancel" (`execute.py:2274-2300`), plus steve1316/daftuyda's penalty term (3.0) waived on Late-Dec turns 24/48/72 and the uma-auto-plus rule "at ≥3 consecutive, only G1–G3". The Late-Dec waiver is unverified: check it in game.
6. **Race pick on the list** — **adapt**: AkiraVD `core/race_row.py` identity rule (track+surface+metres+fans, refuse ambiguous rows), plus the **prediction-star gate** (Umaplay ≥2 stars `race.py:302-320`; steve1316 double-star preference) as the on-screen aptitude check. AkiraVD `filter_races_by_aptitude` (A=2, B=1, sort by fans) for G1 goals.
7. **Extra-race value when there is no goal** — **ideas only**: the daftuyda/steve1316 formula `(gross - cost) * raceValue + fans * fanWeight`, with train = +1 tie-break, and auto-derby's `race_score.compute` structure (fans against an expected curve, ×3 below target; consecutive 3→5, 4→25, 5→50). *Opinion:* start with "race only for goals, fans, wanted G1s, Sparks", as §5.7 says, and use these numbers as initial weights in config.
8. **Win estimate** — auto-derby `running_style_score.py` — **ideas only / skip for v1** (JP-era stat curves, the `gut`-for-`wis` bug). The prediction stars on screen give the same information for free.
9. **Trackblazer epithet planning** — AkiraVD `server/race_plan.py` (MIT) or steve1316 MILP (GPL) — **defer** (scenario-specific). If needed, adapt AkiraVD's.
- **Skip:** samsulpanjul race code (no licence; AkiraVD supersedes it), UAT race lists, sweepy `races.py` (API).

---

## 3. Skills

### 3.1 Sources

#### AkiraVD — MIT (condition scorer ported from daftuyda, which has no licence)
- `core/masterdb.py:168-192` `SKILL_QUERY`: `text_data` cat 47 (name) + cat 48 (description) + `skill_data` (`rarity, group_id, group_rate, grade_value, disable_singlemode, float_ability_time_1, precondition_1, condition_1, precondition_2, condition_2`) + `single_mode_skill_need_point.need_skill_point` as `cost`. `inheritable_factor_groups()` (`:216-234`): `select distinct factor_group_id from succession_factor where factor_type = ?` (skill factor), matched against `skill_data.group_id`.
- `core/skill_score.py` (458 lines, pure) — **Team Trials objective**:
  - `GOLD_SV = 12`, `WHITE_SV = 5` (activation value), `GOLD_RARITY = 2` (`:36-38`).
  - `expected_sv = consistency(skill) * sv` is what the knapsack maximises (`:242-251`). The comment notes that maximising value/cost "counts cost twice".
  - Consistency per condition block: `clamp(timing*0.45 + breadth*0.30 + scenario*0.25 - strictness, 0.05, 0.99)` (`:192-196`). Two blocks combine as `1 - Π(1 - min(0.97, s*0.9))`, + up to 0.08 (`:198-216`). Timing table (`:107-125`): `always==1 → 0.98`, last spurt/final corner/last straight `0.88` (random variant `0.76`), `phase==N → 0.76`, random phase/corner/straight `0.62`, `distance_rate` window ≤20% → `0.82`. Penalties for conditions that depend on other runners (`:155-165`): blocked 0.22, surrounded/temptation 0.20, overtake 0.18, `order==1` 0.16, … 
  - `beneficial()`: `grade_value >= 0` drops the debuff "×" skills (`:273-287`; "47 of 577 purchasable").
  - `applicable(skill, style, distance, surface)`: reads `running_style==`, `distance_type==`, `ground_type==` (and `!=`) from the conditions; takes **sets** of distances (`:336-366`).
  - `is_volatile_green`: passive (`ability_time in (-1, 0)`) whose only conditions are track/ground/weather/season/rotation/post/time → excluded (`:53-56`, `:235-240`).
  - `tier_group()`: `group_id` is the unit of choice (gold and white share it) (`:368-390`).
  - `plan()`: exact grouped 0/1 knapsack over integer SP, at most one member per family (`:392-458`). `one_spark` value (=1) for parent farming (`:311-319`).
- `core/skill.py` buy flow facts:
  - Hint discount: "Levels 1-3 take 10% off each and 4-5 take 5% each, so max hint is 40% off; Fast Learner takes another 10% off" (`:24-28`). Mid-career it buys **only at max hint**, plus a tier floor; everything else waits for the end-of-career pass (`:29-32`, `:222-240`).
  - **A gold is sold bundled with its white**: shown price = gold's discounted price + white's price, e.g. "Professor of Curvature 306 = 126 (−30%) + 180 Corner Adept" (`:88-133`). The screen price is used for planning; only values outside 30–500 count as misreads.
  - Skill names are canonicalised against **all** master.mdb names (`CANONICAL_MIN_SCORE = 60`, `CANONICAL_MIN_MARGIN = 5`; ambiguous reads are refused) (`:600-644`).
- `core/skill_tiers.py`: tiers from "game8 Best Skills Tier List, September 2026" (`:22-23`); `TIER_WEIGHT = {SS: 1.5, S: 1.25, A: 1.0, B: 0.75}`, `UNRANKED_WEIGHT = 0.85`, `MIN_BUY_TIER = "A"` (`:33-51`). Categories are derived from mdb conditions, not from the tier page (`:11-15`).
- Config: `skill_pts_check 400`, `skill_distance`, `skill_run_style`, `force_buy_skills`, `always_buy_gold_skill` (`config.template.json:69-77`, `:122-166`).
- Quality: high. Tests `test_skill_score.py`, `test_skill_match.py`, `test_buy_skill.py`. Measured screen prices are recorded in comments.

#### uma-auto-plus — GPL-3.0 (knapsack is a port of daftuyda/UmaTools `optimizeGrouped`)
- `bot/SkillPlan.kt:403-427`: a `KnapsackChoice` is a **prefix of an upgrade chain**; `cost = items.last().price` (the chain's screen price is cumulative), `score = max(evaluationPoints)` ("only the upgraded form activates").
- `:430-508`: grouped DP with required groups (no skip choice); emits per-link increments `item.price - previousChainPrice`. `:511-556`: chains → one group; others → [skip, pick].
- `HOW_IT_WORKS.md:1212-1256`: knapsack for the `careerComplete` checkpoint; greedy / tier strategies earlier, "because at a small budget the dynamic program has nothing to optimise". Adaptive mid-career threshold by account tier: `New 300, Developing 350, Established 600, Endgame 1000` SP. "A purchase is not complete until the confirmation screen is gone."

#### steve1316 — GPL-3.0
- `bot/SkillPlan.kt:96-110` strategies: `DEFAULT` (the user's plan only), `OPTIMIZE_SKILLS` (aptitude-matched, sorted by `community_tier` then `eval_pt/price`), `OPTIMIZE_RANK` (greedy `evaluationPoints / price`, `:276-299`, `:881-948`).
- Leftover drain at career end (`:314`): choose the subset that **minimises the leftover SP**; ties go to the highest eval points; only the blacklist applies.
- `recoveryBoostedRatio`: recovery skills ×1.5 on Medium/Long builds (`:169-201`). `matchesPreference`: a skill passes if it has no commitment on an axis or matches it; running style also matches inferred styles (`:217-233`).
- Data: `src/data/skills.json` (`cost`, `eval_pt`, `condition`, `community_tier`, `upgrade`/`downgrade`).

#### daftuyda/UmaTools — JS, **no licence**, current (2026-11-10)
- `public/js/team-trials-optimizer.js`: `DEFAULT_WEIGHTS` (`:11-21`: `consistentGoldMinConsistency 0.58`, `volatileRaceConditionConsistencyPenalty 0.18`, `minGreenCourseCoverage 0.4`); **Team Trials course profiles** per distance (downhill / uphill / right-handed / non-standard rates and the distance mix, e.g. Medium `{2000: 11, 2200: 5, 2300: 1, 2400: 4}`) and fixed-condition rates (season, weather `1: 0.59, 2: 0.3, 3: 0.1, 4: 0.01`, ground `1: 0.77, …`) (`:33-75`).
- `applyTeamMetrics` (`:945-1060`): `activationRate = trackConditionRate * (wisdomGated ? wisdomRate : 1)`; `expected = skillSV * activationRate` with SV 12/5; "Cost is already handled by the SP budget constraint".
- `wisdomProcModifier(w) = clamp(1 - 90 / w, 0.2, 1)` (default wit 900) (`:1881-1885`). `predictActivationScore`: gold 1200 / white 500 points per activation (`:1891-1904`).
- `public/js/optimizer.js:154-155`: `HINT_DISCOUNTS = {0: 0, 1: 0.1, 2: 0.2, 3: 0.3, 4: 0.35, 5: 0.4}`; Fast Learner `0.1` (`:172-174`); `cost = floor(base * (1 - discount - fastLearner))` (`:405-415`). This agrees with AkiraVD's comment.

#### Umaplay — no licence
- `core/utils/skill_memory.py`: persists seen/bought skills by grade (○/◎), scenario-scoped, stale after 6 h. `core/actions/skills.py:335-343`: allows buying ◎ after ○. Purchases follow a user list with OCR-matching thresholds (`:91-96`, `0.85`). Gates: `SKILL_CHECK_INTERVAL = 3` turns, `MINIMUM_SKILL_PTS = 700` (`core/settings.py:193`, `:208`); buys on race days (`core/actions/ura/agent.py:308`).

#### samsulpanjul / UAT / sweepy — no licence
- samsulpanjul `core/skill.py:22-91`: buy anything in `skill_list` (Levenshtein ≥0.9) when `sp >= skill_pts_check` (400) every `skill_check_turns` (10), optionally before races.
- UAT `cultivate.py:1561-1575`: tiered priority lists + blacklist; `scenario/configs.py:21-27` sets a skill-hint event weight per year.
- sweepy `career_bot/skills.py:253-311`: sort by (priority, −hint level, cost); unlisted skills priority 999.
All three are simple wishlist matchers. Skip.

#### alpha123/uma-skill-tools (and alpha123/uma-tools, kachi-dev/uma-tools fork) — TS, GPL-3.0
A race simulator (`RaceSolver.ts`) and a skill-condition parser (`ConditionParser.ts`, `ActivationConditions.ts`, `ActivationSamplePolicy.ts`) that compute length gained per skill per course (the "Umalator"). **Ideas only** (GPL). For the CM objective, §5.8's plan (exported Umalator data per cup) is the right way to use it.

### 3.2 Shortlist: skills (ranked)

1. **AkiraVD `core/masterdb.py::SKILL_QUERY`, `inheritable_factor_groups`** — **port as-is** (MIT). This is exactly §5.8's mdb input, plus `group_id`/`group_rate` for the gold/white family and `grade_value` for debuffs.
2. **AkiraVD `core/skill_score.py` — `beneficial`, `applicable`, `is_volatile_green`, `tier_group`, `plan` (knapsack), `expected_sv`, `one_spark`** — **port as-is / adapt**. MIT, but its condition-consistency scorer (`timing_score`, `breadth_score`, `scenario_score`, `strictness_penalty`, `consistency`) says it is "ported from" daftuyda's unlicensed optimizer. *Opinion:* port the filters and the knapsack as they are. For the consistency numbers, either ask daftuyda (AkiraVD got permission for the race planner) or re-derive our own. Use it for the **Team Trials** objective (§5.8).
3. **Chain pricing rule** — **adapt** from AkiraVD `core/skill.py::plausible_cost` comments (MIT) + uma-auto-plus `KnapsackChoice` (idea only, GPL). The shown gold price already includes its unbought white, so a family's choices are {skip, white, white+gold at the gold's shown price}, and the value is the max, not the sum. Change AkiraVD's `plan()` to offer chain **prefixes** per group (it currently offers single members).
4. **Hint discount and timing** — **adapt**: `{1: 10%, 2: 20%, 3: 30%, 4: 35%, 5: 40%}`, Fast Learner +10%, `floor` rounding (UmaTools optimizer.js:154-155, :405-415; AkiraVD skill.py:24-37). Mid-career, buy only wishlist skills at max hint or skills needed for the Career's own races; the full knapsack runs at career end (AkiraVD; uma-auto-plus checkpoints). Matches §5.8 "buy mostly near the end".
5. **End-of-career leftover drain** — steve1316 `calculateLeftoverDrainPurchases` — **ideas only** (GPL): after the main plan, choose the subset that leaves the least SP (rating points), excluding blacklisted skills.
6. **Wishlist / tier prior** — AkiraVD `core/skill_tiers.py` (game8 tiers, MIT) and steve1316 `skills.json` `community_tier` (GPL data) — **adapt** AkiraVD's as a multiplier on the knapsack value, with the profile wishlist first (§5.8).
7. **Team Trials activation model** — UmaTools `wisdomProcModifier = clamp(1 - 90/wit, 0.2, 1)`, course profiles, SV 12/5 — **ideas only** (no licence). *Opinion:* worth adding the wit factor to `expected_sv` for non-green skills.
8. **Purchase bookkeeping** — Umaplay `skill_memory.py` (ideas) + uma-auto-plus "only count a buy once the confirm screen is gone and the balance re-reads" (ideas). Needed so a crash or restart does not double-buy.
9. **CM objective** — alpha123 uma-skill-tools — **ideas only**; use the owner's exported Umalator numbers as the value function in the same knapsack.
- **Skip:** samsulpanjul/UAT/sweepy wishlist matchers, steve1316 greedy `OPTIMIZE_RANK` (the knapsack dominates it).

---

## 4. Findings that touch our design doc

- **§5.6 matches AkiraVD's working order** (override → panel → first option). AkiraVD found that chain events need overrides because the panel shows only immediate effects (`core/events.py:126-130`). Our `data/events.json` should hold those (Kitasan Black "Paying it Forward", "Best Foot Forward!", Acupuncturist; examples in AkiraVD `config.template.json:79-102`).
- **§5.7 "race schedule from `single_mode_program`"** is right for the calendar. The per-character **goal** races are in `single_mode_route` / `single_mode_route_race` (schema seen; no bot uses it; verify on Global).
- **§5.7 Skin Outbreak / 3+ races:** both the warning dialog (cancel / OK) and a planning penalty are used in the sources. The Late-Dec exemption (turns 24/48/72) is claimed by the steve1316/daftuyda solvers only. Unverified.
- **§5.8 "Gold skills beat their white versions":** the gold's on-screen price already includes the white (AkiraVD measured six cases). The knapsack must treat a family as one group with cumulative prices, or it will double-count.
- **§5.8 Team Trials:** both AkiraVD and UmaTools value an activation at 12 (gold) / 5 (white) and maximise expected activations within the SP budget. UmaTools also scales by a wit proc rate.
- Conflicting constants to settle on our own runs: G1 race SP (+45 per Victory! text vs 35 in the Trackblazer solver); the positive-condition event weight (steve1316 +100 vs uma-auto-plus +25 vs AkiraVD 15–40 per condition).

## 5. Licence summary for porting

| Repo | Licence | What we may do |
|---|---|---|
| AkiraVD/uma-autoplay | MIT | Copy with a source comment. Caveats: parts inherited from samsulpanjul (no grant; e.g. `find_best_match`, `decide_race_for_goal`, consecutive-cancel) and the daftuyda-derived skill consistency scorer |
| NateScarlet/auto-derby | MIT | Copy with a source comment |
| akarindt/UmatoMusume, Cilda/UmaUmaChecker | MIT | Copy (the event data is scraped from GameTora / JP sources) |
| steve1316, uma-auto-plus, alpha123, kachi-dev, RyoLee db, MQA | GPL-3.0 | Ideas only (unless we choose GPL) |
| samsulpanjul | custom disclaimer, no grant | Ideas only |
| Umaplay, UAT family, sweepy family, Kisegami, daftuyda (UmaTools, scheduler), cjedb, st-2 | none | Ideas only (constants and facts noted, not code) |
